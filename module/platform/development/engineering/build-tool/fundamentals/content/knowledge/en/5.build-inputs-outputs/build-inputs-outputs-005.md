# The Relationship Between Inputs, Outputs, and Deciding Whether to Re-Run a Step

A build tool does not necessarily have to re-execute every step every time a developer requests a build. If source code, configuration, and related data remain unchanged, the result of a step may still be valid. The build tool can skip that step and continue using previously generated outputs. When inputs change, outputs are missing, or the previous state is no longer trustworthy, the corresponding step must run again.

To understand how this decision works, view each build step as a transformation: it reads a set of inputs, performs work, and produces a set of outputs. The relationship between these two sets, along with dependencies among steps, forms the basis for the build tool to determine which work still needs to be executed.

## 1. A Build Step Is a Transformation from Inputs to Outputs

A build step (a task, goal, or action depending on the tool) performs a specific piece of work. Examples:

- Compiling Java source code into bytecode.
- Copying and processing resources into an output directory.
- Generating Java code from a descriptor file or schema.
- Packaging classes and resources into a JAR file.
- Running tests and generating reports.

A step can be modeled as:

    Inputs  --->  Processing step  --->  Outputs

For a Java compilation step:

    Product.java, Main.java, libraries, compiler options
                       |
                       v
                  javac / compile
                       |
                       v
             Product.class, Main.class

Inputs are any information that affects the result. Outputs are the files or values that the step creates. If an input changes in a way that can affect the result, old outputs may no longer be correct and the step needs to re-run.

For instance, when only a README is modified and no build step reads that README, Java compilation does not need to re-run. When `Product.java` is modified, however, the compilation step that uses that file must be re-evaluated.

## 2. What Do Inputs Include?

Inputs are not limited to source files. All data that can alter a step's result can be an input.

### Source Files and Resources

For a Java compilation step, inputs typically include:

- Java files in source directories.
- Resource files that are processed or packaged.
- Code-generation files, schemas, templates, or data used to produce source code.
- Configuration files read by the step during execution.

If a step processes multiple files in a directory, the input set must reflect additions, deletions, and renames as well. Tracking only a single representative file can cause changes to other files to go undetected.

### Configuration and Parameters

A step may read configuration such as:

- Java version or source language level.
- Compiler options.
- Source code encoding.
- Root package name or destination directory.
- Feature toggle flags.
- Parameters passed to the task.

Suppose the source code does not change, but the language level changes from Java 17 to Java 21. Compilation results can change because the compiler and language rules changed. Thus, configuration that affects the output must also be treated as an input.

### Tools and Execution Environment

The version of the JDK, compiler, plugin, or external program can affect the output. Depending on the build tool, some of this information is tracked automatically; other parts must be declared or pinned in project configuration.

Environmental values such as environment variables, locale, or system properties can also affect the outcome. If a step reads them yet the build tool does not know they are inputs, the tool may mistakenly conclude that old outputs are still usable.

### Outputs of Other Steps

The output of one step can become the input to the next step. For example:

- `.java` files are inputs to the compilation step.
- `.class` files are inputs to the JAR packaging step.
- A JAR file is an input to integration testing or distribution steps.

When the output of an earlier step changes, downstream steps that consume that output may also need to re-run.

## 3. What Are Outputs and Why Must They Be Declared?

Outputs are the results created by a step that other steps may need to use. Outputs are usually files or directories, such as:

- `.class` files in `build/classes`.
- Generated Java source code in `build/generated`.
- JAR files in `build/libs`.
- Processed files in `build/resources`.
- Test reports or analysis results.

Declaring outputs tells the build tool which results belong to a step, lets it check whether those results still exist or have been modified, and determines which data can be reused. If a step creates files without declaring outputs, the tool may lack sufficient information to check state or save and restore results via a build cache.

Outputs should be placed in an appropriate location, usually a dedicated build directory. Never overwrite original source files with generated files or mix build outputs with developer-maintained files. Separating the two kinds of files makes cleaning the build, detecting stale files, and reproducing results much easier.

## 4. How Does a Build Tool Decide to Re-Run?

Different build tools may use different algorithms and tracking granularity, but the general principle is comparing current state against the state recorded from the previous run.

A step usually needs to re-run in any of the following situations:

1. **Never run before or no prior state:** the tool has no basis to confirm existing outputs are valid.
2. **Missing outputs:** files or directories the step is supposed to produce were deleted or never created.
3. **Inputs changed:** source files, resources, configuration, or parameters affecting the outcome changed.
4. **Outputs were modified or no longer match recorded state:** a user or another tool edited, replaced, or corrupted the results.
5. **Dependent step produced new results:** the current step needs to consume updated output from an earlier step.
6. **Environment or execution logic changed:** tool version, task implementation, or a tracked property changed.

If relevant inputs and configuration have not changed, outputs still exist, and their state matches the recorded state, the tool can mark the step as up-to-date and skip execution.

| State | Typical action |
| --- | --- |
| No prior result | Run the step |
| Missing output | Re-run the step to produce output |
| Relevant input changed | Re-run the step |
| Output modified or invalidated | Re-run the step |
| Inputs unchanged, output still valid | Skip the step as up-to-date |
| Matching result exists in build cache | May restore output from cache instead of re-executing |

Not every tool uses the exact same terminology or checks the same set of attributes. Some tools rely heavily on file modification timestamps; others store content snapshots and task metadata. Understand the exact behavior of the tool you use when diagnosing a build.

## 5. Dependency Relationships Between Steps

Build steps typically form a dependency graph. A step can run only after prerequisite steps have finished and its inputs are ready.

Example for a Java application:

    Java source code
          |
          v
       Compile
          |
          v
      .class files
          |
          v
      Package JAR
          |
          v
        JAR file
          |
          v
         Test

Suppose only one Java file is edited. The corresponding compilation step needs to re-run. Because output bytecode may change, the JAR packaging step also needs to update the archive. The test step using the new JAR may also have to re-run.

Conversely, if only a document outside the dependency graph is modified, compilation and packaging steps do not need to re-run. This is the benefit of accurately modeling inputs, outputs, and dependencies.

### Ordering Dependencies vs. Data Dependencies

Two steps may need to run in sequence even when the later step does not read an output file from the earlier step. This is an ordering dependency. For example, an environment check step must finish before running a deployment step.

A data dependency arises when the later step actually reads outputs produced by the earlier step. This is the crucial relationship for change detection: when produced data changes, the step consuming that data may need to re-run.

Declaring an ordering dependency does not necessarily substitute for declaring an input. If the later step reads a specific file, model that file as an input so the tool can check state accurately.

## 6. Example: Compiling Java and Packaging a JAR

Suppose a project has the following files:

    src/main/java/
      com/example/Main.java
      com/example/Product.java
    src/main/resources/
      application.properties

The build pipeline may consist of three steps:

| Step | Inputs | Outputs |
| --- | --- | --- |
| Compile | `.java` files, classpath, compiler options | `.class` files |
| Process resources | Files in `src/main/resources`, processing rules | Resources in output directory |
| Package | `.class` files and processed resources | JAR file |

If only `application.properties` is edited, resource processing needs to re-run and the JAR needs to be updated. Java compilation can be skipped if no compilation inputs changed.

If `Product.java` is edited, compilation needs to re-run. Once bytecode changes, packaging must rebuild the JAR. If tests use that JAR, tests may also have to re-run.

If the JAR in `build/libs` is deleted without editing source code, compilation can remain up-to-date because its `.class` files are still valid. Packaging must re-run because the JAR output is missing.

This example shows that the tool does not need to re-run the entire pipeline merely because one output is missing. It can re-execute just the step responsible for creating that output and any downstream steps that actually depend on the new result.

## 7. Declaring Inputs and Outputs in Gradle

Gradle uses a task model and can inspect input and output state to decide whether a task needs to execute. When writing a custom task, declare the data the task reads and the results it produces.

The following example creates a file containing a version read from `version.txt`:

    tasks.register('generateVersion') {
        inputs.file('version.txt')
        outputs.file(layout.buildDirectory.file('generated/version.txt'))

        doLast {
            def outputFile = layout.buildDirectory.file('generated/version.txt').get().asFile
            outputFile.parentFile.mkdirs()
            outputFile.text = file('version.txt').text.trim()
        }
    }

In this example:

- **inputs.file('version.txt')** declares the file the task reads.
- **outputs.file(...)** declares the file the task produces.
- The output file sits in the build directory so it can be regenerated.
- The **doLast** block performs the work of writing content.

Once the task succeeds, if `version.txt` has not changed and the output file still exists in the state recorded by Gradle, subsequent runs can mark the task **UP-TO-DATE**. If `version.txt` changes or the output file is deleted, the task must execute again.

If the task also reads a configuration property, such as release mode, declare that property as an input:

    tasks.register('generateReleaseInfo') {
        inputs.file('version.txt')
        inputs.property('releaseMode', providers.gradleProperty('releaseMode').orElse('false'))
        outputs.file(layout.buildDirectory.file('generated/release-info.txt'))

        doLast {
            def releaseMode = providers.gradleProperty('releaseMode').getOrElse('false')
            def outputFile = layout.buildDirectory.file('generated/release-info.txt').get().asFile
            outputFile.parentFile.mkdirs()
            outputFile.text = file('version.txt').text.trim() + '\nrelease=' + releaseMode
        }
    }

When `releaseMode` changes, the result can change, so the task must no longer be considered up-to-date. This illustrative example focuses on declaration syntax; in a real project, use the exact same normalized provider for both the input declaration and the execution logic to avoid reading inconsistent values.

For specialized task types such as Java compilation, Gradle plugins already declare appropriate inputs and outputs. Developers should leverage built-in tasks rather than writing custom compilation tasks unless there is a special need.

## 8. Why Do Missing Input Declarations Cause Bugs?

Suppose a task reads both `version.txt` and the `RELEASE_CHANNEL` environment variable, yet declares only `version.txt` as an input.

On the first run, `RELEASE_CHANNEL` is `beta`, and the task produces an output file containing `beta`. Next, the environment variable changes to `production` while `version.txt` remains unchanged. Because Gradle does not know `RELEASE_CHANNEL` affects the result, the task may be marked up-to-date and skipped. The output file still contains `beta` even though the current configuration is `production`.

This is a dependency modeling error: the actual work reads more data than the set of inputs known to the build tool.

Commonly overlooked items include:

- Environment variables or system properties.
- Indirectly read configuration files.
- Schemas or templates used for code generation.
- The version of an external program invoked by the task.
- Arguments passed to scripts.
- Dynamically scanned file lists.

When inputs are under-declared, the tool may skip a step that ought to have re-run. Conversely, declaring overly broad or unstable inputs can cause a task to re-run frequently even when the outcome has not changed.

## 9. Why Do Missing Output Declarations Cause Trouble?

If a task produces a file without declaring it as an output, the build tool may not know which task owns that file. This causes several problems:

- Inability to reliably detect when the output was deleted or altered.
- Difficulty determining which step must re-run to regenerate the file.
- Inability to reuse outputs via the build cache.
- Downstream steps may not be clearly wired to the data-producing step.

Declare all outputs owned by a task, even when it creates multiple files. If a task creates a directory containing generated source code, declare that directory or the appropriate file set. Do not declare an overly broad directory that includes manually edited files, as the tool may treat them as outputs eligible for deletion or replacement.

## 10. How Do Up-to-Date Checks and the Build Cache Differ?

Both mechanisms help avoid redundant work, yet they are not the same.

### Up-to-Date Check

An up-to-date check determines whether a task in the current workspace needs to re-run. If input and output states match the previous run, the task is skipped. In Gradle, the outcome is typically displayed as **UP-TO-DATE**.

For example: you just built the project successfully, changed no files, and run the build again. Tasks whose inputs and outputs are unchanged can be skipped.

### Build Cache

The build cache allows reusing a task's outputs from an earlier build or another machine, provided the task is configured for caching and the input key matches. If a task needs to execute yet a matching entry exists in the cache, Gradle can restore the outputs without re-running the task's work. The outcome is typically displayed as **FROM-CACHE**.

For example: a new team member clones the project and builds for the first time. Their workspace has no local outputs yet, but the build cache may hold corresponding compilation results. If the task is cacheable and inputs match, outputs can be fetched from cache.

| Mechanism | Source of output | When it helps |
| --- | --- | --- |
| Up-to-date | Outputs already present in the current workspace | Repeated builds with no relevant changes |
| Build cache | Outputs stored in a local or remote cache | Different workspaces or builds sharing the same inputs |

A task is marked up-to-date because existing results in the current workspace are still valid. A task is loaded from-cache because matching outputs were restored from cache. Both avoid executing the task, yet their reasons and data sources differ.

## 11. Timestamp Checks vs. Content Checks

Some simpler build tools, such as traditional Make-style workflows, often use file modification times to decide whether inputs are newer than outputs. This approach is fast and straightforward, yet depends on timestamps and how files are updated.

Modern build systems can store snapshots of inputs and outputs, including content hashes, paths, file types, or other attributes. Gradle uses snapshots and task history to perform up-to-date checks. Exact checking behavior also depends on task type and tool version.

Do not assume every tool detects changes in the same way. When a build fails to re-run as expected, consult the tool's documentation and logs to see which attributes it tracks.

## 12. Impact of the `clean` Step

The `clean` command typically deletes generated build outputs in the workspace. For example, in Gradle:

    ./gradlew clean
    ./gradlew build

On Windows, you can use:

    gradlew.bat clean
    gradlew.bat build

After `clean`, local outputs are deleted. Tasks responsible for generating those outputs must run again on the next build. However, if the build cache is enabled and tasks are cacheable, some outputs may still be restored from the cache.

`clean` is useful when you want to clear stale local build state or verify that products can be built from scratch. However, you do not need to run `clean` before every build: doing so discards the ability to reuse valid outputs already sitting in the workspace.

## 13. Diagnosing Unexpected Re-Runs or Skips

When a task re-runs even though you believe inputs did not change, inspect in order:

1. Identify the exact task that re-ran.
2. Check which files, properties, and parameters the task declares as inputs.
3. Check whether any input files were added, deleted, renamed, or modified in content.
4. Check whether outputs were deleted, manually edited, or written to the wrong path.
5. Check whether the JDK version, plugins, compiler, or build configuration changed.
6. Read detailed logs to find out why the task was no longer up-to-date.

With Gradle, you can request more detailed logging:

    ./gradlew compileJava --info

On Windows:

    gradlew.bat compileJava --info

If you need to force a task to re-run to compare outputs, Gradle supports:

    ./gradlew compileJava --rerun-tasks

This flag forces the requested tasks to re-execute, which is helpful for diagnosis. It does not fix missing input or output declarations. After testing, go back and fix the root cause in task configuration if needed.

When a task is skipped even though old results are no longer right, search for inputs that the task actually reads without declaring. Inspect parameters, environment variables, configuration files, and external programs. Once missing declarations are added, changes to those inputs can be tracked properly by the tool.

## 14. Principles for Predictable Builds

A task is easy to manage accurately when it follows these principles:

- **Declare all inputs:** every piece of data affecting the output must be visible to the tool.
- **Declare all outputs:** the tool must know which files or directories the task produces.
- **Keep outputs in the build directory:** generated files must not mix with manually edited source code.
- **Produce deterministic results:** identical inputs and configuration should yield equivalent outputs.
- **Avoid hidden dependencies:** do not rely on undeclared files or environment variables.
- **Express dependencies explicitly:** steps consuming data must depend on the step creating that data.
- **Do not use outputs for manual data storage:** the tool may delete or regenerate outputs whenever needed.

Determinism is especially critical for the build cache. If a task produces different results given identical declared inputs, reusing outputs can yield wrong results. For example, a task that reads current time or network data without declaring those values as inputs cannot be treated as a stable transformation based solely on declared files.

## 15. Comprehensive Example of Re-Run Decisions

Suppose a pipeline has three tasks:

    processResources:
        input: src/main/resources/**
        output: build/resources/**

    compileJava:
        input: src/main/java/**, classpath, compiler options
        output: build/classes/**

    jar:
        input: build/resources/**, build/classes/**
        output: build/libs/app.jar

Outcomes can unfold as follows:

| Change | `processResources` | `compileJava` | `jar` |
| --- | --- | --- | --- |
| No changes | Can be skipped | Can be skipped | Can be skipped |
| Edit a resource file | Re-runs | Can be skipped | Re-runs |
| Edit a Java file | Can be skipped | Re-runs | Re-runs |
| Delete `app.jar` | Can be skipped | Can be skipped | Re-runs |
| Change compiler options | Can be skipped | Re-runs | Re-runs if new bytecode changes packaging inputs |

This table assumes tasks properly declare inputs and outputs, have no extra dependencies, and other outputs remain valid. Actual behavior may vary depending on how plugins and build tools configure tasks.

The key principle to remember is that a build tool decides whether to re-run based on the declared relationships among inputs, outputs, and dependent steps. The more complete and accurate the declarations, the more unnecessary work the tool can skip while keeping build outputs accurate. Under-declaring can cause stale outputs to be reused erroneously; over-declaring can forfeit the benefits of incremental builds.
