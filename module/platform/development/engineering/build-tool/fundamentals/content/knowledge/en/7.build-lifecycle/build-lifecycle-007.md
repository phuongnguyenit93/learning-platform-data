# Attaching Custom Tasks to the Right Stage

A Java project often requires work beyond the build tool's default tasks. For example, a project may need to generate code from schemas, check internal rules, validate configuration, build documentation, prepare artifacts, or collect reports after testing.

When adding a custom task, what matters is determining **when that task needs to run and which tasks need to consume its results**. If generating code, the task must finish before the compiler reads the generated code. If checking quality, the task should join the `check` flow. If creating an extra distributable artifact, it typically belongs to the `assemble` flow. If generating reports after tests, it can be attached to the test task via a finalizer mechanism.

In Gradle, there is no fixed set of phases directly equivalent to Maven. Gradle organizes builds using build processing stages and a task graph. Thus, attaching a custom task in the right place is primarily about declaring inter-task relationships and choosing the right lifecycle task as the integration point.

## 1. Distinguishing Gradle Phases from Lifecycle Tasks

Gradle has three major phases in the lifecycle of a build invocation:

1. **Initialization:** identifies the build, reads settings, and determines participating projects.
2. **Configuration:** evaluates build scripts, registers/configures tasks, builds the project model, and determines the task graph to execute.
3. **Execution:** executes task actions according to the resolved task graph.

General flow:

```text
./gradlew build
       |
       v
Initialization
  - reads settings.gradle
  - identifies projects
       |
       v
Configuration
  - reads build.gradle
  - registers and configures tasks
  - builds the task graph
       |
       v
Execution
  - runs dependency tasks
  - executes task actions
  - produces outputs
```

These three phases describe how Gradle processes a build run. They are not phases that build script authors can arbitrarily hook tasks into by naming something like `compile-phase` or `package-phase`.

In addition, the Java plugin provides lifecycle tasks such as `classes`, `test`, `check`, `assemble`, and `build`. These are aggregate tasks within the task graph. They serve as convenient integration points for hooking custom tasks into the development workflow.

| Concept | Role | Example |
|---|---|---|
| Build lifecycle phase | Phase in which Gradle processes a build invocation | Initialization, Configuration, Execution |
| Task | A unit of work | `compileJava`, `generateSources`, `check` |
| Lifecycle task | Aggregate task representing a group of work | `check`, `assemble`, `build` |
| Task action | Executable logic of a task | `@TaskAction`, `doLast` |
| Task dependency | Relationship ensuring one task runs before another | `compileJava.dependsOn(generateSources)` |

Do not confuse a task's `group`, such as `verification` or `build`, with an execution phase. `group` and `description` mainly categorize and display tasks in task listings; they do not establish ordering or dependencies by themselves.

## 2. Identifying the Integration Point by Task Purpose

Before registering a task, identify what category of work the custom task performs.

| Purpose | Typically suitable integration point | Reason |
|---|---|---|
| Generating Java sources needed for compilation | `compileJava` or corresponding source set/compile task | The compiler must see the generated sources |
| Generating resources for the application | `processResources` or input of the resource processing task | Resources must be processed before packaging |
| Checking sources, configuration, or project rules | `check` | This is the Java plugin's aggregate verification flow |
| Creating extra artifacts for distribution | `assemble` | This is the aggregate flow for project artifacts |
| Running specialized tests | `check` or an appropriate test task | Brings tests into the standard verification flow |
| Producing reports after a specific task | `finalizedBy` on that task | The report is scheduled after the finalized task |
| Publishing or deploying to external systems | A dedicated release task, typically invoked explicitly | Avoids unintended side effects during ordinary builds |

This is a guide for picking integration points, not a rigid rule for every plugin. Base decisions on actual inputs/outputs and the task's contract.

## 3. Using `tasks.register` to Register Custom Tasks

Gradle recommends registering tasks lazily with `tasks.register(...)`. This returns a `TaskProvider`, allowing Gradle to defer creating and configuring the task until it is actually needed.

Example task checking an internal rule:

```groovy
tasks.register('verifyModuleMetadata') {
    group = 'verification'
    description = 'Validates module metadata before verification completes.'

    doLast {
        println 'Validating module metadata'
        // Perform actual checks here.
    }
}
```

In this example:

- `verifyModuleMetadata` is the task name users can invoke.
- `group` makes the task appear under the appropriate category when listing tasks.
- `description` describes the task's purpose.
- `doLast` adds a task action that runs during the execution phase.

Registering a task does not mean it automatically runs in every build. It runs only when requested directly or pulled into the task graph via a dependency, finalizer, or another appropriate relationship.

It can be invoked directly:

```bash
./gradlew verifyModuleMetadata
```

Or wired into a lifecycle task so users do not have to remember to invoke it separately.

## 4. Attaching Verification Tasks to `check`

The Java plugin provides the `check` task as the aggregation point for verification work such as tests and other quality checks. If a custom task verifies project sources, metadata, configuration, or rules, it should usually be attached to `check`.

```groovy
plugins {
    id 'java'
}

def verifyModuleMetadata = tasks.register('verifyModuleMetadata') {
    group = 'verification'
    description = 'Validates module metadata.'

    doLast {
        println 'Module metadata is valid'
    }
}

tasks.named('check') {
    dependsOn(verifyModuleMetadata)
}
```

When running:

```bash
./gradlew check
```

Gradle places `verifyModuleMetadata` into the task graph and runs it as part of the verification flow. If the verification task fails, `check` cannot succeed either.

This integration point fits when the check result serves as a quality criterion for the project. Do not attach tasks with heavy side effects or secret requirements to `check` if ordinary builds and CI runs should not execute them.

## 5. Attaching Artifact-Creation Tasks to `assemble`

The `assemble` task aggregates tasks that create project artifacts. If a plugin or project builds an additional distribution bundle, archive, or artifact that must be created alongside standard build outputs, the task can be wired into `assemble`.

```groovy
def packageAdditionalDocs = tasks.register('packageAdditionalDocs') {
    group = 'build'
    description = 'Packages additional project documentation.'

    doLast {
        println 'Packaging additional documentation'
    }
}

tasks.named('assemble') {
    dependsOn(packageAdditionalDocs)
}
```

When running:

```bash
./gradlew assemble
```

the additional task is pulled into the graph. If the task produces a real artifact, declare explicit output files or output directories so Gradle can manage up-to-date state and the build cache.

`assemble` is not the right place for every post-compile operation. If a task needs specific class files, wire it to the corresponding class-producing task or pass an output provider. Attach to `assemble` only if its goal is genuinely to produce an artifact belonging to the assembly flow.

## 6. Attaching Tasks to `build`

In the Java plugin, `build` is a high-level aggregate task, typically encompassing both verification (`check`) and artifact creation (`assemble`). If a task only makes sense once the whole build pipeline finishes, it can be wired to `build`, though the task's purpose should be weighed carefully.

For example:

```groovy
def validateDistribution = tasks.register('validateDistribution') {
    group = 'verification'
    description = 'Validates the assembled distribution.'

    doLast {
        println 'Distribution validation completed'
    }
}

tasks.named('build') {
    dependsOn(validateDistribution)
}
```

If `validateDistribution` needs an artifact created by `assemble`, declare the dependency or corresponding inputs/outputs explicitly:

```groovy
tasks.named('validateDistribution') {
    dependsOn(tasks.named('assemble'))
}
```

In practice, tasks can be wired via artifact providers rather than `dependsOn` alone. Data-driven wiring lets Gradle know exactly which files are produced and consumed.

Do not attach every custom task to `build` just so it runs automatically. `build` is a common CI entry point and may be invoked frequently by developers. Tasks that download external data, publish artifacts, deploy, or send external notifications should usually remain standalone tasks invoked deliberately.

## 7. Attaching Code-Generation Tasks Before Compilation

If a task generates Java sources that `compileJava` needs to read, the generation task must run before compilation. A direct dependency can be declared:

```groovy
plugins {
    id 'java'
}

def generatedSourcesDir = layout.buildDirectory.dir(
    'generated/sources/custom/main'
)

def generateCustomSources = tasks.register('generateCustomSources') {
    group = 'build'
    description = 'Generates Java sources required by compilation.'
    outputs.dir(generatedSourcesDir)

    doLast {
        def outputFile = generatedSourcesDir.get()
            .file('com/example/generated/BuildInfo.java')
            .asFile

        outputFile.parentFile.mkdirs()
        outputFile.text = '''package com.example.generated;

public final class BuildInfo {
    public static final String VALUE = "generated";

    private BuildInfo() {
    }
}
'''
    }
}

sourceSets {
    main {
        java.srcDir(generatedSourcesDir)
    }
}

tasks.named('compileJava') {
    dependsOn(generateCustomSources)
}
```

Execution flow:

```text
generateCustomSources
          |
          v
      compileJava
          |
          v
        classes
          |
          v
          jar
```

Key points:

- Outputs are placed beneath `build/`, where they can be regenerated.
- `outputs.dir(...)` declares the generator's output.
- The generated source directory is added to the Java source set.
- `compileJava` depends on the generator, so the compiler never runs before sources are generated.

In a real task, declare all generator inputs such as schemas, templates, or configuration. If using a custom task type, declare properties with `@Input`, `@InputFile`, `@InputDirectory`, `@OutputDirectory`, and appropriate types.

With multiple source sets, such as `main` and `test`, connect each generator to its matching compile task. Do not connect `generateTestSources` to `compileJava` if its output is meant for `compileTestJava`.

## 8. Attaching Resource-Processing Tasks in the Right Place

If a task generates resources that the application must package, ensure those resources are generated before `processResources` reads them.

Illustrative configuration:

```groovy
def generatedResourcesDir = layout.buildDirectory.dir(
    'generated/resources/main'
)

def generateBuildProperties = tasks.register('generateBuildProperties') {
    outputs.dir(generatedResourcesDir)

    doLast {
        def propertiesFile = generatedResourcesDir.get()
            .file('build-info.properties')
            .asFile

        propertiesFile.parentFile.mkdirs()
        propertiesFile.text = 'build.source=generated\n'
    }
}

sourceSets {
    main {
        resources.srcDir(generatedResourcesDir)
    }
}

tasks.named('processResources') {
    dependsOn(generateBuildProperties)
}
```

Processing flow:

```text
generateBuildProperties
           |
           v
     processResources
           |
           v
   build/resources/main
           |
           v
          jar
```

If a task's output is passed directly as an input to another task via a provider, Gradle can infer the dependency from the data relationship. Either way, ensure generated resources are registered in the source set or as an input to the processing task.

## 9. Attaching Reporting Tasks After Testing

Some work must run after a specific task, such as generating an extra report after tests or collecting result data. In that case, `finalizedBy` can be used:

```groovy
def writeAdditionalTestReport = tasks.register('writeAdditionalTestReport') {
    group = 'verification'
    description = 'Writes an additional test report.'

    doLast {
        println 'Writing additional test report'
    }
}

tasks.named('test') {
    finalizedBy(writeAdditionalTestReport)
}
```

When `test` is selected, the finalizer is pulled into the graph and scheduled after `test`. This works well for reporting or cleanup directly tied to the test task.

If the report is a mandatory requirement for `check` to succeed, consider modeling a separate verification task and attaching it to `check`. `finalizedBy` is intended for finalization; it does not replace a prerequisite that must finish before a main task.

## 10. Using Plugin Callbacks When a Task Depends on Another Plugin

A custom plugin might be applied to a project before or after the Java plugin. If a plugin needs to configure `check`, `compileJava`, or `jar`, do not assume those tasks already exist at the moment the build script is read.

You can wait for the target plugin to be applied using `pluginManager.withPlugin(...)`:

```groovy
pluginManager.withPlugin('java') {
    def verifyMetadata = tasks.register('verifyMetadata') {
        group = 'verification'
        doLast {
            println 'Metadata verified'
        }
    }

    tasks.named('check') {
        dependsOn(verifyMetadata)
    }
}
```

The callback executes when the `java` plugin is applied. Inside the callback, you can register tasks and configure lifecycle tasks provided by the Java plugin.

When writing a build script with:

```groovy
plugins {
    id 'java'
}
```

the Java plugin is applied within that build script. However, in convention plugins or plugins reused across many projects, the `withPlugin` callback makes the plugin dependency explicit and avoids assumptions about application order.

### 10.1. Configuring Tasks by Type with `withType` and `configureEach`

When configuring multiple tasks of the same type, use `withType(...).configureEach(...)`:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

This configures Java compilation tasks, including tasks registered later by plugins. `configureEach` supports lazy configuration, avoiding forcing Gradle to eagerly create every task just to apply configuration.

Do not use `withType` to attach a generator meant strictly for `main` onto every compile task if doing so causes test or other source sets to run the generator unnecessarily. Scope to the exact source set and task.

## 11. Do Not Use `afterEvaluate` to Substitute for Task Dependencies

An older common pattern was waiting until the end of the configuration phase, looking up tasks, and adding dependencies:

```groovy
afterEvaluate {
    tasks.compileJava.dependsOn('generateSources')
}
```

This approach is usually unnecessary. It depends on project evaluation timing, can make builds unpredictable, and causes issues with lazy configuration or the configuration cache.

Prefer direct configuration using providers:

```groovy
def generateSources = tasks.register('generateSources') {
    doLast {
        println 'Generating sources'
    }
}

tasks.named('compileJava') {
    dependsOn(generateSources)
}
```

If a task belongs to a conditionally applied plugin, use `pluginManager.withPlugin(...)`. If a task may be registered later by another plugin, use provider APIs and appropriate callbacks rather than forcing the entire project to evaluate first.

## 12. Avoid Attaching Work at the Wrong Execution Time

Some APIs may feel convenient yet are unsuitable for declaring dependencies:

```groovy
gradle.taskGraph.whenReady {
    // Do not add task dependencies here.
}
```

`taskGraph.whenReady` is invoked after the task graph has already been determined. This is not the right place to add new tasks or modify dependencies, because the graph must be finalized before the execution phase.

Similarly, do not perform file-generation work directly in the body of the build script:

```groovy
// Do not create outputs directly during the configuration phase.
file('build/generated/value.txt').text = 'generated'
```

Instead, place file-creation logic inside a task action and declare outputs:

```groovy
tasks.register('generateValue') {
    def outputFile = layout.buildDirectory.file('generated/value.txt')
    outputs.file(outputFile)

    doLast {
        def target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.text = 'generated'
    }
}
```

That way, the file is created only when the task executes. Gradle can also manage outputs according to declared inputs/outputs.

## 13. Choosing a Lifecycle Task or Wiring Directly to a Specific Task?

The two integration approaches serve two distinct purposes.

**Wire to a specific task** when the task needs an input produced at that step. For example:

```groovy
tasks.named('compileJava') {
    dependsOn(tasks.named('generateSources'))
}
```

This expresses that the compiler needs generated sources.

**Wire to a lifecycle task** when the task is part of an aggregate target. For example:

```groovy
tasks.named('check') {
    dependsOn(tasks.named('verifyModuleMetadata'))
}
```

This expresses that metadata checking belongs to the verification flow.

Do not wire every task to `build` to resolve concrete dependencies. If the compiler needs generated sources, wire directly to the compile task or the compiler's inputs/outputs. If a check needs to run when `check` is invoked, wire it to `check`. This structure ensures the task graph accurately reflects actual work relationships.

## 14. Maven: Binding Goals to Lifecycle Phases

Maven uses a more explicit lifecycle-and-phase model. Plugins provide goals; goals can be bound to a phase in `pom.xml`.

Common phases of the default lifecycle:

| Phase | General purpose |
|---|---|
| `validate` | Validate the project and required information |
| `generate-sources` | Generate main source code |
| `process-sources` | Process source code before compile |
| `generate-resources` | Generate resources |
| `process-resources` | Process and copy resources |
| `compile` | Compile main source code |
| `test` | Run tests |
| `package` | Package artifact |
| `verify` | Verify artifact and verification rules |
| `install` | Install artifact into the local repository |
| `deploy` | Deploy artifact to the target repository |

Example configuring a plugin goal to run in the `generate-sources` phase:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.example</groupId>
      <artifactId>example-codegen-maven-plugin</artifactId>
      <version>1.0.0</version>
      <executions>
        <execution>
          <id>generate-api-sources</id>
          <phase>generate-sources</phase>
          <goals>
            <goal>generate</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

The group, artifact, version, and goal names above merely illustrate configuration structure; replace them with an actual plugin providing the corresponding goal. When running:

```bash
mvn compile
```

Maven traverses phases preceding `compile`, so the goal bound to `generate-sources` runs before compilation.

In Gradle, do not search for an equivalent phase name and attach tasks to it. Model the same requirement with a task graph—for instance `compileJava.dependsOn(generateSources)`—and register outputs in the source set.

## 15. Comparing Task Integration in Gradle and Maven

| Need | Gradle | Maven |
|---|---|---|
| Generate code before compile | Dependency of `compileJava` or matching compile task | Bind goal to `generate-sources` |
| Generate resources before packaging | Wire generator to `processResources` and source set | Bind goal to `generate-resources` or `process-resources` depending on purpose |
| Quality checks | Wire task to `check` | Bind goal to appropriate phase such as `verify` |
| Produce extra artifacts | Wire task to `assemble` or appropriate artifact model | Bind goal to `package` or appropriate phase |
| Generate report after task | Can use `finalizedBy` or separate verification task | Plugins typically bind goal to a phase after the task needing reporting |
| Ordering between tasks | Dependencies and ordering in task graph | Phase order and plugin execution order |

Both build tools share the goal of orchestrating work, yet their configuration models differ. Do not carry over Maven phase thinking unchanged into Gradle without redefining dependencies and outputs.

## 16. Observing Where a Task Is Attached

### 16.1. Listing Tasks

```bash
./gradlew tasks --all
```

This command helps confirm whether a task is registered and view its task group. `group` affects only display; to know whether the task runs alongside `build`, `check`, or `assemble`, inspect dependencies or the task graph.

### 16.2. Inspecting the Task Graph with `--dry-run`

```bash
./gradlew check --dry-run
./gradlew assemble --dry-run
./gradlew build --dry-run
```

You can compare the three graphs to see which flow includes the custom task. `--dry-run` prints scheduled tasks without executing task actions.

### 16.3. Inspecting Execution Logs

```bash
./gradlew build --info
```

Logs reveal whether a task executed, was skipped, or was marked `UP-TO-DATE`. If a task appears in the graph yet does not run its action because outputs remain valid, that may be normal incremental build behavior.

### 16.4. Locating Where Dependencies Are Declared

When a task does not run as expected, search for configurations such as:

```groovy
dependsOn(...)
mustRunAfter(...)
shouldRunAfter(...)
finalizedBy(...)
```

Also check input/output provider connections, plugin callbacks, and task registrations. A plugin can wire tasks itself without an explicit `dependsOn` line in the project's build script.

## 17. Common Mistakes When Integrating Tasks

| Symptom | Common cause | How to fix |
|---|---|---|
| Custom task does not run when calling `build` | Task was registered yet never wired into the graph | Wire into `check`, `assemble`, `build`, or an appropriate specific task |
| Generator runs after compiler | Missing dependency or output/input connection | Wire generator to compile task or pass output provider |
| Task runs on every build unnecessarily | Wired into too broad a lifecycle task or work performed directly during configuration phase | Choose a narrower integration point and move logic into a task action |
| Task cannot find `check` or `compileJava` | Java plugin not yet applied or wrong task path | Use `pluginManager.withPlugin('java')` and `tasks.named(...)` |
| Task creates outputs yet Gradle misses changes | Missing input/output declarations | Use appropriate properties and annotations |
| Using `afterEvaluate` to add dependencies causes unpredictability | Too-late configuration depending on evaluation order | Use providers, `tasks.named`, `configureEach`, or plugin callbacks |
| `taskGraph.whenReady` unsuitable for wiring tasks | Graph is already finalized | Declare dependencies during the configuration phase |
| Publish/deploy runs when only building | Side-effect task wired into `build` | Keep release tasks separate and require explicit invocation |
| Task runs twice or creates duplicate outputs | Multiple tasks responsible for one output or mis-modeled dependencies | Separate outputs and establish a single owner per piece of work |

## 18. Workflow for Choosing the Right Integration Stage

When writing a custom task, walk through these questions:

1. **What does the task produce or consume?** Identify files, directories, artifacts, data, or conditions used by the task.
2. **Which work must the task precede?** If the compiler needs sources, wire to the compile task; if the resource processor needs files, wire to `processResources`.
3. **Which aggregate flow does the task belong to?** Verification, artifact creation, or overall build correspond to `check`, `assemble`, or `build`.
4. **Must the task run after a specific task?** For reporting or cleanup, consider `finalizedBy`; if only needing order when both are selected, use an ordering constraint.
5. **Has the plugin providing the lifecycle task been applied?** Use `pluginManager.withPlugin` if the plugin can be applied conditionally or in arbitrary order.
6. **Are inputs/outputs declared?** This forms the basis for inferred ordering, up-to-date checks, and caching.
7. **Does the task have external side effects?** Publishing, deploying, or sending notifications should be invoked intentionally, not run automatically on every `build`.
8. **Is the task graph right?** Use `--dry-run` and logs to verify the task appears at the intended point.

## 19. Conclusion

In Gradle, attaching a custom task to the right stage means placing it in the right part of the task graph. Wire code-generation tasks to the compile task needing that code, resource-processing tasks to `processResources`, verification tasks to `check`, and artifact-creation tasks to `assemble` as appropriate. Use `finalizedBy` for work that must run after a specific task, and keep publishing/deployment operations as deliberately invoked tasks.

Gradle has Initialization, Configuration, and Execution phases, yet does not use phase binding the way Maven does. Register tasks lazily, declare inputs/outputs and dependencies explicitly, use plugin callbacks when needed, and verify the task graph. A proper integration point ensures the build performs work at the right time, avoids redundant runs, and preserves incremental builds, caching, and parallel execution.
