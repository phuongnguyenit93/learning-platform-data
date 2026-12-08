# Full Builds, Partial Builds, and Choosing the Right Target to Run

When working on a Java project, we do not always need to run the entire build workflow. Sometimes we only need to compile source code for fast error feedback, sometimes we need to run unit tests, sometimes we need to produce a JAR/WAR, and before integrating or releasing we may need to run all verification steps. Choosing the right target provides sufficiently reliable feedback without spending time on unneeded work.

To choose the right command, distinguish three concepts:

1. **User-requested target:** the phase, task, or target invoked directly, such as `test`, `build`, `package`, or `verify`.
2. **Task execution graph:** the dependent steps that the build tool automatically determines to fulfill that target.
3. **Build scope:** the entire project, a single module, a subset of modules, or part of the work within a module.

Invoking a single task does not mean only a single operation runs. For example, asking Gradle to run `test` typically pulls in the tasks needed to compile application and test code. Similarly, Maven running the `package` phase executes preceding phases in the corresponding lifecycle. Therefore, understand the invoked target and the work it pulls in.

## 1. What Are Full Builds and Partial Builds?

### 1.1. Full Build

A full build runs a target broad enough to verify or produce the project's primary deliverables according to build conventions. With Maven, a commonly used command is `verify`; with Gradle, it is usually `build`. These two commands do not have completely identical meanings, yet both are commonly used to request multiple verification and artifact-creation steps.

A full build may include:

- checking configuration and preparing the environment;
- resolving dependencies;
- compiling application code;
- processing resources;
- compiling test code;
- running unit tests and configured checks;
- packaging artifacts;
- running additional verification steps.

Concrete steps depend on lifecycles, plugins, the task graph, and project configuration. One project may attach code quality checks, integration tests, or security scans to the build target; another project may run them in a separate pipeline.

### 1.2. Partial Build

A partial build requests only a subset of work or a module scope suited to the question at hand. For example:

- compiling only application code;
- running only unit tests;
- creating only a JAR;
- verifying only one module;
- running a source-generation task;
- building only the modified module along with modules it depends on.

Partial builds are useful in the daily development loop because feedback is faster. However, they only confirm what that target actually executes. A successful `compileJava` run does not prove tests pass; passing unit tests does not prove the final artifact is packaged properly; building one module does not necessarily prove the remaining modules remain compatible.

### 1.3. Choosing Scope and Choosing Target Are Two Separate Decisions

You can select the `test` target for the entire project or only for one module. You can also build all modules while running only a specific group of tasks. Ask yourself two questions:

- **What work should run?** Compile, test, package, verify, or publish?
- **Where should it run?** The entire project, a single module, or a group of modules?

For example, "run tests for the `service` module" is a testing target scoped to the `service` module. "Build all modules" is a broad scope, yet still requires specifying the exact target such as `build`, `verify`, or `package`.

## 2. Understanding Lifecycles, Task Graphs, and Targets Before Choosing a Command

Maven, Gradle, and Ant all orchestrate build work, but how targets are invoked differs.

### 2.1. Maven: Lifecycle Phases and Plugin Goals

Maven has lifecycles in which phases execute in order. When a phase is invoked, Maven runs preceding phases in the corresponding lifecycle and executes plugin goals bound to those phases.

For example, the command:

```bash
mvn package
```

does not run just a single packaging operation. Maven traverses the phases preceding `package` in the default lifecycle, such as validate, compile, test, and required processing steps per project configuration. Plugin goals bound to each phase are executed at the corresponding point.

A **phase** is a milestone in the lifecycle. A **plugin goal** is concrete work provided by a plugin. For instance, `maven-compiler-plugin:compile` is a compilation goal; it is normally bound to the `compile` phase. When reading a Maven command, determine whether it invokes a phase or invokes a goal directly.

### 2.2. Gradle: Tasks and the Task Graph

Gradle represents work as tasks. Each task can depend on other tasks. When a user requests a task, Gradle constructs a task graph containing the requested task and the tasks needed to complete it.

For example:

```bash
./gradlew test
```

In a project using the Java plugin, the `test` task typically depends on tasks for compiling application code, processing resources, and compiling required test code. Gradle can skip tasks that are already up-to-date or retrieve results from the build cache when conditions allow.

The task graph is not necessarily a straight chain. Independent tasks can run in parallel. A directly requested task can pull in many dependency tasks, while unrelated tasks may not run.

### 2.3. Ant: Targets and Tasks

Ant uses targets to group work. One target can depend on another target via the `depends` attribute; inside a target are tasks such as `javac`, `copy`, `jar`, or custom tasks.

For example:

```xml
<target name="compile">
    <javac srcdir="src" destdir="build/classes" />
</target>

<target name="package" depends="compile">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
```

Invoking `ant package` runs the `compile` target first because the `package` target declares a dependency. Ant does not impose a standard Java lifecycle like Maven; the author of `build.xml` decides which targets exist and how they relate to one another.

### 2.4. Quick Comparison

| Tool | Commonly invoked unit | How does the tool determine subsequent work? |
|---|---|---|
| Maven | Lifecycle phase or plugin goal | Runs preceding phases in the lifecycle and goals bound to phases |
| Gradle | Task | Builds a task graph from the requested task and dependency relationships |
| Ant | Target | Runs the invoked target along with targets declared in `depends` |

Do not mechanically translate a command from one tool into a similarly named command in another tool. Compare purpose, executed steps, and produced artifacts.

## 3. Choosing the Right Target in Maven

Maven has multiple lifecycles. For typical Java projects, the default lifecycle is the part most frequently used to compile, test, package, verify, install, and deploy. The `clean` lifecycle handles old build outputs; the `site` lifecycle generates project documentation when configured.

### 3.1. Common Phases in the Default Lifecycle

| Phase | Primary purpose | When is it typically chosen? |
|---|---|---|
| `validate` | Check project and basic configuration | Want an early config check or to invoke a validation step |
| `compile` | Compile main source code | Just edited application code and want to catch compile errors |
| `test` | Compile and run configured unit tests | Want to check behavior at the unit level |
| `package` | Package results into an artifact | Want to create a JAR, WAR, or corresponding package |
| `verify` | Run additional verification steps after package | Want to inspect the artifact and checks bound to the lifecycle |
| `install` | Install artifact into the local Maven repository | Want another module or project on the same machine to use the newly built artifact |
| `deploy` | Push artifact to configured remote repository | Want to publish the artifact per release workflow |

Phases preceding the invoked phase in the same lifecycle are executed. For instance, `mvn test` runs required phases before `test`; `mvn verify` traverses preceding phases, including package. Plugin goals bound to those phases also run according to configuration.

### 3.2. `compile`: Fast Feedback on Application Code

```bash
mvn compile
```

Choose this target when you want to know whether main source code compiles. It does not require running unit tests or packaging the final artifact. This is a good choice after a small change in application code, especially when resolving compilation errors.

If changes affect test sources, running only `compile` is insufficient because test code is not necessarily compiled. If you want to verify tests as well, choose `test`.

### 3.3. `test`: Checking Unit Tests

```bash
mvn test
```

The `test` phase typically runs unit tests configured via the Maven Surefire Plugin. Maven executes the prerequisite steps beforehand, including compiling main code and test sources.

Note: integration tests do not automatically run merely by calling `mvn test`. Projects usually configure the Maven Failsafe Plugin to run integration tests in the `integration-test` and `verify` phases. Inspect the project's actual plugins and lifecycle bindings.

### 3.4. `package`: Producing an Artifact

```bash
mvn package
```

Choose this when you need a JAR, WAR, or artifact type defined by the project's packaging/plugins. With the default lifecycle, Maven traverses the phases prior to `package`, which normally include compile and test.

If the project has integration tests configured in phases after `package`, the `package` command has not yet executed those phases. Therefore, before submitting changes or producing an artifact for inspection, `verify` is usually a more comprehensive choice.

### 3.5. `verify`: Verifying the Build Process

```bash
mvn verify
```

This target is generally well-suited for CI when you want to run through verification without installing the artifact into the local repository or publishing it to a remote repository. It executes preceding phases and the plugin goals bound to them. If the project configures Failsafe for integration tests, integration test execution and result checking normally take place before or at `verify`.

`verify` does not guarantee that every conceivable check runs automatically. Code quality checks, security scans, container tests, or deployment checks only run if configured in the lifecycle or invoked separately.

### 3.6. `install` and `deploy`: Distinguishing Building from Publishing

```bash
mvn install
```

`install` runs through preceding phases and then installs the artifact into the local Maven repository, usually under `~/.m2/repository`. This is useful when developing multiple interdependent projects on the same machine.

```bash
mvn deploy
```

`deploy` continues the lifecycle to the step that deploys the artifact to the configured remote repository. This action can affect a shared repository or release workflow, so choose it only when you genuinely intend to publish and have configured the proper repository/credentials.

To simply check code and artifacts before sharing, `install` and `deploy` are usually unnecessary.

### 3.7. `clean`: Deleting Old Build Outputs

```bash
mvn clean
```

`clean` belongs to a separate lifecycle. It typically deletes the `target/` directory created by Maven. This command does not rebuild the project on its own.

Combine clean with another phase:

```bash
mvn clean test
mvn clean package
mvn clean verify
```

Maven performs the clean target and then executes the requested phase in the default lifecycle. `clean verify` is useful when confirming that the build can regenerate outputs from scratch without relying on generated files left over from a prior run.

There is no need to run clean before every build. Normal builds are designed to handle outputs incrementally. Use clean only when verifying a clean build, suspecting stale outputs, changing file generation settings, or clearing a broken build state.

### 3.8. Invoking Plugin Goals Directly

Maven allows invoking goals directly, for example:

```bash
mvn dependency:tree
mvn help:effective-pom
```

These are diagnostic goals. Invoking a goal directly is not the same as requesting a phase of the default lifecycle. A goal can perform its specific task without running all preceding phases. Consult plugin documentation and ensure required inputs are already available.

## 4. Choosing the Right Target in Gradle

Gradle does not have a fixed set of lifecycle phases like Maven. Plugins provide tasks and dependency relationships. With the Java plugin, common tasks include `compileJava`, `processResources`, `classes`, `compileTestJava`, `test`, `jar`, `assemble`, `check`, and `build`.

### 4.1. Common Tasks of the Java Plugin

| Task | Primary purpose | When is it typically chosen? |
|---|---|---|
| `compileJava` | Compile main Java source code | Want a fast check for compile errors |
| `processResources` | Process/copy main resources | When editing resources and needing to verify outputs |
| `classes` | Prepare main outputs, typically including compile and resources | Want to produce main classes without running tests yet |
| `compileTestJava` | Compile test code | Want to verify test sources compile |
| `test` | Run the test task | Want to run configured unit tests |
| `jar` | Create the module's JAR | Want to create a JAR artifact |
| `assemble` | Create the project's artifacts per plugins | Want to package without necessarily running full verification |
| `check` | Run verification tasks wired into the verification lifecycle | Want to run tests and configured checks |
| `build` | Aggregate main build work, typically including `assemble` and `check` | Want a broad build for the module or project |

Specific tasks may differ if the project uses other plugins or defines custom tasks. Use `./gradlew tasks` to view the tasks available in the current project.

### 4.2. `compileJava`: Compiling Only Main Code

```bash
./gradlew compileJava
```

This is a fast option when you just modified main Java code and only need to verify that the compiler accepts the source. The task may pull in other needed work such as dependency resolution, but does not by itself request unit tests to run.

If the project has generated sources wired properly into the compile task, necessary code-generation tasks can also run beforehand. If task dependencies are under-declared, a partial build might fail to produce files needed by the compiler.

### 4.3. `test`: Running the Test Task

```bash
./gradlew test
```

Gradle runs the `test` task along with required tasks in the task graph, typically including main code compilation, resource processing, and test source compilation. The test task uses the test framework/launcher configured in the project.

If the project has multiple test tasks such as `integrationTest`, `functionalTest`, or custom test suites, the `test` task does not necessarily run all of them. Inspect the task graph and plugin configuration to see exactly which tests are invoked.

You can run a subset of tests by class name or pattern when supported by the task:

```bash
./gradlew test --tests "com.example.service.OrderServiceTest"
```

This narrows down how many tests run during the development loop. It does not replace a full run prior to integration.

### 4.4. `jar` and `assemble`: Producing Artifacts

```bash
./gradlew jar
```

Choose `jar` when you only need the JAR produced by the Java plugin. This task typically depends on `classes`, so required main code and resources are prepared beforehand.

```bash
./gradlew assemble
```

`assemble` is a lifecycle task aggregating the project's artifact-creation work. With the Java plugin, it usually depends on `jar`; with other plugins, it may create additional archives or outputs. `assemble` typically does not imply running all tests/verification.

### 4.5. `check`: Running Verification Steps

```bash
./gradlew check
```

`check` is the aggregate task for verification steps wired into the verification lifecycle. With the Java plugin, it usually depends on `test`. Code quality plugins or additional test suites can attach extra tasks to `check`.

The `check` task does not necessarily create distributable artifacts. If both verification and artifacts are needed, use `build` or another appropriate task.

### 4.6. `build`: Commonly Used Aggregate Target

```bash
./gradlew build
```

With the standard Java plugin, `build` typically depends on `assemble` and `check`. Thus, this command both creates artifacts and runs verification steps wired into `check`.

`build` is a sensible choice for a normal full build or in CI. However, the actual contents of `build` depend on plugins and configuration. A separate check task not wired into `check` will not run automatically merely by calling `build`.

### 4.7. `clean`: Deleting Gradle Outputs

```bash
./gradlew clean
```

The `clean` task typically deletes the project's `build/` directory. Like Maven, clean does not run a subsequent build on its own.

```bash
./gradlew clean test
./gradlew clean build
```

Use clean when verifying that the build can regenerate outputs from scratch or when stale outputs are suspect. Normal builds can rely on up-to-date state and caching to save time.

### 4.8. Inspecting the Task Graph Before Running

You can view the task list:

```bash
./gradlew tasks
```

View the requested task and the dependency tasks Gradle plans to execute:

```bash
./gradlew build --dry-run
```

`--dry-run` helps inspect the planned task scope without executing task actions. It is helpful when an aggregate command pulls in many tasks or when understanding why a task runs. Actual output depends on the Gradle version and project.

## 5. Ant: Choosing Targets According to Project-Defined Structure

Ant does not impose standard target names like `compile`, `test`, `package`, or `build`. Projects define their own target names in `build.xml`.

For example:

```xml
<project name="sample" default="build">
    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile">
        <!-- Compile source files -->
    </target>

    <target name="test" depends="compile">
        <!-- Run tests -->
    </target>

    <target name="package" depends="test">
        <!-- Create archive -->
    </target>

    <target name="build" depends="package" />
</project>
```

Commands may be:

```bash
ant compile
ant test
ant package
ant build
ant clean
ant clean build
```

In this example, `ant package` pulls in `test` and `compile`; `ant build` pulls in `package`. However, this is only the convention of the build file being viewed. Another Ant project might define `dist`, `release`, `integration-test`, or other names.

Before invoking Ant, read the project's `default` attribute, list of targets, and `depends` attributes. The command:

```bash
ant -p
```

typically displays descriptions of documented targets in the build file. If a target lacks a description, read `build.xml` to see what it performs.

## 6. Building a Single Module in a Multi-Module Project

In a multi-module project, choosing the right target is not enough; you must choose the right scope. Consider a project with the structure:

```text
shop-platform/
├── pom.xml or settings.gradle.kts
├── common/
├── domain/
├── service/
├── web/
└── integration-tests/
```

`service` may depend on `domain` and `common`; `web` depends on `service`; the integration test module may depend on several other modules.

### 6.1. Maven: Selecting Modules with `-pl`

Run a target in a single module:

```bash
mvn -pl service test
```

`-pl` (projects list) selects modules by path or coordinates matching the reactor projects. However, if the `service` module depends on another internal module not yet installed in the local repository, building only `service` may fail because the internal dependency lacks a corresponding artifact.

To build the modules that the selected module depends on within the same reactor, use `-am` (also make):

```bash
mvn -pl service -am test
```

This command selects `service` along with the modules required to build it. It fits when verifying the module under edit while still using current sources of depended-on internal modules.

To build modules that depend on the selected module, use `-amd` (also make dependents):

```bash
mvn -pl common -amd test
```

This is useful when changing an API in `common` and wanting to build/test modules that consume it. These options can be combined as needed, though you should inspect the reactor selection to understand which modules are included.

Several other options:

```bash
# Select module by relative path
mvn -pl service -am verify

# Explicitly specify module by artifactId when needed
mvn -pl :service -am test

# Resume from a specific module in an appropriate reactor run
mvn -rf :service verify
```

`-rf` (resume from) is typically used to resume a reactor build from a project after fixing an error in that project. It does not substitute for properly identifying module dependencies and artifact states.

### 6.2. Gradle: Selecting Projects by Task Path

Gradle uses project paths to specify modules/subprojects. For example:

```bash
./gradlew :service:test
```

The leading `:` refers to the root project; `service` is the subproject; `test` is that module's task. To build the module:

```bash
./gradlew :service:build
```

Gradle includes required dependent tasks in the task graph. If `service` depends on project `domain`, compilation tasks can pull in needed outputs from the project dependency. However, `:service:build` does not automatically imply running the `build` task of every other project in the build. Inspect the task graph if exact scope must be confirmed.

Run tests in another module:

```bash
./gradlew :web:test
```

List projects in the build:

```bash
./gradlew projects
```

List tasks of a module:

```bash
./gradlew :service:tasks
```

### 6.3. Ant: Targets by Module or Build File

Ant lacks a unified reactor/project path model like Maven or Gradle. A project may use a root build file that invokes child build files via the `ant` task, or have dedicated targets for each module.

Conceptual example:

```xml
<target name="build-common">
    <ant dir="common" target="build" />
</target>

<target name="build-service" depends="build-common">
    <ant dir="service" target="build" />
</target>
```

Inspect the root `build.xml` to see whether targets invoke other modules. Running `ant -f service/build.xml build` directly might bypass root preparation steps if the project requires them.

## 7. Choosing Partial Builds in the Development Loop

A development loop typically consists of editing code, getting feedback, continuing edits, and running broader checks before integration. You can pick targets based on the type of change.

| Recent change | Suitable initial target | Level of confirmation gained |
|---|---|---|
| Edited a main Java class | Compile | Main code compiles |
| Edited test source | Compile test or test | Test sources compile and selected tests run |
| Edited business logic | Test relevant module | Scoped tests run and pass |
| Edited resources or packaging config | Process resources, package, or assemble | Resources/packaging outputs are created per configuration |
| Edited a plugin or build task | Run that task, then run a target consuming its output | Task and downstream wiring work |
| Changed API of a shared module | Build/test that module and dependent modules | Main consumers remain compatible |
| Changed dependencies or plugin versions | Build/test affected scope, then verify broadly | Dependencies/plugins resolve and related steps run |
| Preparing a pull request or integration | Verify or build per team standard | Checks and artifacts configured for the integration target complete |
| Preparing a release | Prescribed release/publish command | Artifact is verified and delivered to target per release workflow |

For example, when editing only a method in the `service` module, you can test that module first. When changing an interface in `common`, check dependent modules as well. When changing a code-generation plugin, run the generation task and compile/test consumers of its output.

## 8. A Partial Build Does Not Mean Skipping Dependencies

A proper partial build limits unrelated work while preserving necessary dependencies. Do not skip a dependent task solely to make a command faster if downstream steps need its output.

For example:

- If `compileJava` needs generated sources, the code-generation task must run before compile.
- If the `service` module needs an artifact from `domain`, the reactor or task graph must provide that module dependency.
- If tests need processed resources, the resource-processing task must be in the graph.
- If packaging needs a generated manifest, the manifest-generation step must complete before package.

Build tools are designed to infer or execute these relationships when configured properly. If a build only succeeds after a developer manually runs another task beforehand, dependencies between steps may be under-declared.

## 9. Incremental Builds, Clean Builds, and the Build Cache

These three concepts are related yet distinct.

### 9.1. Incremental Build

An incremental build is how a build tool avoids repeating work when inputs have not changed and outputs remain valid. For example, if only a single Java file is modified, the tool can recompile only the affected part instead of redoing all work.

Incremental builds rely on the tool recognizing inputs, outputs, and inter-step relationships. A custom task missing input or output declarations can cause incremental builds to behave incorrectly.

### 9.2. Clean Build

A clean build deletes old build outputs and then executes the target again. This checks whether the project can produce results from managed sources and configuration.

For example:

```bash
mvn clean verify
./gradlew clean build
```

Clean builds are usually slower than incremental builds, yet useful prior to integration, when suspecting stale outputs, or when verifying code/resource generation tasks.

### 9.3. Build Cache

A build cache stores results of eligible work so they can be reused when matching inputs are identical. Gradle has a built-in build cache for tasks configured to support it. Other ecosystems have their own caching mechanisms at the dependency, compiler, or CI level, though these should not be treated as the exact same kind of cache.

Caching does not replace the input/output contract. If a task depends on implicit data, the cache may reuse incorrect results. If a task is non-deterministic or has side effects, caching should not be enabled without proper control.

### 9.4. When to Use Each Type?

| Situation | Appropriate run mode |
|---|---|
| Editing code and needing fast feedback | Incremental build on relevant tasks/modules |
| Wanting to check a module alongside internal dependencies | Maven `-pl ... -am` or Gradle project task path |
| Suspecting stale or leftover generated files | Clean then run relevant tasks |
| Before submitting large changes | Run broad verification target per team standard |
| On CI | Typically run broad build/verify and use properly configured cache |
| Before release | Clean build or release pipeline per process, accompanied by artifact verification |

There is no need to use clean reflexively for every command. When incremental builds are well designed, they are the normal path for the development loop.

## 10. Options That Can Alter Build Scope

### 10.1. Maven: Skipping or Selecting Tests

Maven has common options:

```bash
# Skip running tests while still compiling test sources under normal configuration
mvn package -DskipTests

# Skip both compiling test sources and running tests
mvn package -Dmaven.test.skip=true
```

These two options behave differently. They should not be used to hide a test failure in a quality verification pipeline. They are suited to certain special packaging situations, yet why tests were skipped must be noted explicitly.

Tests can be selected by pattern via plugin configuration or parameters supported by Surefire, for example:

```bash
mvn -Dtest=OrderServiceTest test
```

Parameter names and behavior may depend on Surefire/Failsafe and plugin versions. Consult plugin documentation if the project has custom test configuration.

### 10.2. Gradle: Selecting Tests and Excluding Tasks

Run a single test class:

```bash
./gradlew test --tests "com.example.service.OrderServiceTest"
```

Exclude a task from a single invocation:

```bash
./gradlew build -x test
```

`-x` removes the task from the task graph for that run. Using it can cause the `build` result to no longer include checks the team normally expects. If used to produce a temporary artifact, explicitly note that tests have not run and that a full verification run is required before integration.

### 10.3. Continuing After Failures

Gradle has the option:

```bash
./gradlew build --continue
```

This option instructs Gradle to keep running tasks that do not depend on failed tasks, where possible. It is useful for collecting multiple independent failures in a single pass. The build is still considered failed if any task fails.

Maven can use reactor options such as `-fae` (fail at end) or `-fn` (fail never) in certain situations. These options alter how the reactor handles errors across modules; understand the result reporting clearly and do not treat a continued run as a successful build.

## 11. Choosing Targets for Multi-Module Projects

When working with modules, understand dependency direction. If `web` depends on `service`, and `service` depends on `domain`, changes in `domain` can affect all upstream consumers.

A simple diagram:

```mermaid
flowchart TD
    D[common] --> M[domain]
    M --> S[service]
    S --> W[web]
    S --> I[integration-tests]
```

If editing a class in `service`, testing `service` is usually a reasonable starting point. If editing an API in `common`, check `domain`, `service`, `web`, and other consumers that might be affected.

### 11.1. Select the Modified Module

First run a narrow target on the directly modified module. This gives fast feedback and isolates errors.

### 11.2. Add Dependent or Consumer Modules

Once the direct module succeeds, run modules that depend on it. This is especially important when changing public APIs, shared models, serialization configuration, or dependency versions.

### 11.3. Run Full-Reactor or Full-Build Targets

Before integrating, run the broad target prescribed by the team to confirm that modules skipped during narrow runs still work.

Do not build only a child module if it depends on an internal artifact installed long ago in the local repository. Otherwise, the machine might accidentally use an outdated version of the module dependency. Maven `-am` or Gradle's task graph typically helps build from sources of internal projects within the same build.

## 12. Reading a Command Before Running It

A build command usually has the components:

```text
<wrapper or build tool> [project/module selector] [goal/task/target] [options] [properties]
```

Maven example:

```bash
./mvnw -pl service -am verify -DskipTests=false
```

Gradle example:

```bash
./gradlew :service:build --continue --info
```

Ant example:

```bash
ant -f build.xml package -DreleaseVersion=1.2.0
```

Before running, identify:

- whether a wrapper or a global installation is being used;
- which project/module is selected;
- what the primary phase, task, or target is;
- which options alter tests, failure handling, or scope;
- whether the command produces local outputs, installs artifacts, or publishes to shared locations.

In particular, distinguish `install` from `deploy` in Maven, `publish` from `build` in Gradle, and targets with side effects in Ant. A command can create or update artifacts in places used by others.

## 13. Diagnosing When a Partial Build Succeeds Yet a Full Build Fails

This situation is fairly common and does not necessarily mean a task ran incorrectly.

| Symptom | Possible cause | How to handle |
|---|---|---|
| Module compile succeeds but full-project tests fail | Failure lies in tests or another module | Inspect the first failing module and test report |
| Module tests succeed but verify fails | Integration tests, plugin verification, or packaging failed | Identify phases/tasks newly added by the broader target |
| Child module builds locally but CI fails | Local machine has stale artifacts in the local repository | Use reactor/project dependencies and verify with a clean build |
| `build` runs unexpected tasks | Plugins wired extra tasks into the lifecycle or task graph | Check `gradle tasks`, `--dry-run`, Maven effective POM, or debug logs |
| Clean build fails while normal build succeeds | Stale outputs are hiding a missing dependency | Check code generation tasks, resources, and manually created files |
| Building one module does not update consumer modules | Build scope is too narrow | Expand to dependent or consumer modules |
| Build is slow despite editing only one file | Overly broad input declarations, non-incremental tasks, or ineffective cache | Inspect executed tasks, inputs/outputs, and build reports |

A diagnostic workflow:

1. Record the exact command run and selected modules.
2. Identify the first failing task/phase, not just the final message.
3. Compare the task graph or lifecycle executed in the narrow run versus the broad run.
4. Inspect module dependencies and outputs shared across modules.
5. If the failure only appears after clean, locate leftover files or artifacts from prior runs.
6. Fix the root dependency/configuration and re-run both the narrow target and the appropriate broad target.

## 14. Reference Commands by Purpose

| Purpose | Maven | Gradle | Ant |
|---|---|---|---|
| Inspect target info | `mvn help:describe` for specific plugin/goal | `./gradlew tasks` | `ant -p` |
| Compile main code | `mvn compile` | `./gradlew compileJava` | Project-defined compile target |
| Run unit tests | `mvn test` | `./gradlew test` | Project-defined test target |
| Create artifact | `mvn package` | `./gradlew assemble` or `jar` | Project-defined package/dist target |
| Broad verification | `mvn verify` | `./gradlew build` or `check` depending on need | Project-defined verify/build target |
| Delete old outputs | `mvn clean` | `./gradlew clean` | Project-defined clean target |
| Clean then verify | `mvn clean verify` | `./gradlew clean build` | `ant clean build` if build target depends properly |
| Build a module | `mvn -pl module -am verify` | `./gradlew :module:build` | Child target or build file per project configuration |
| Inspect dependencies | `mvn dependency:tree` | `./gradlew dependencies` | Depends on integrated libraries/tasks |

Commands in the table are common examples. For an actual project, verify plugins, tasks, lifecycle bindings, and the repository's CI conventions.

## 15. Rules for Choosing Targets by Required Confidence Level

Targets can be pictured by confirmation scope:

```text
Compile
  └── Confirms source code compiles

Test
  └── Prepares code and runs configured tests

Package / Assemble
  └── Produces artifact from prepared outputs

Verify / Check / Build
  └── Runs multiple checks and produces artifacts per configuration

Clean + Verify / Clean + Build
  └── Regenerates outputs from scratch and runs corresponding check scope

Install / Publish / Deploy
  └── Pushes artifact into a repository or sharing/deployment target
```

This is a generalized view, not an absolute one-to-one equivalence across tools. Maven `verify` and Gradle `build` have different structures; Ant depends entirely on project-defined targets. Inspect which tasks or goals are wired into the project's aggregate targets.

A practical rule of thumb:

- While editing code, run a narrow target sufficient to check the change.
- When modifying dependencies, plugins, module APIs, or build logic, expand scope to affected consumers.
- Before integrating, run the verification target agreed upon by the team.
- Before releasing, use the release pipeline and explicitly verify publish/deploy actions.
- When suspecting stale outputs or non-reproducible builds, run a clean build.

## 16. Practice Exercises

### Exercise 1 — Observing the Maven Lifecycle

In a sample Maven project, sequentially run:

```bash
./mvnw compile
./mvnw test
./mvnw package
./mvnw verify
```

Record the plugin goals and phases appearing in the logs. Identify which steps are added when moving from `compile` to `test`, from `test` to `package`, and from `package` to `verify`.

### Exercise 2 — Observing the Gradle Task Graph

In a Gradle project using the Java plugin, run:

```bash
./gradlew tasks
./gradlew test --dry-run
./gradlew build --dry-run
```

Compare the task graphs of `test` and `build`. Identify which tasks relate to compile, test, assemble, and verification.

### Exercise 3 — Building a Module with Internal Dependencies

In a Maven multi-module project, pick a module that depends on another module. Compare:

```bash
./mvnw -pl service test
./mvnw -pl service -am test
```

Observe the selected reactor projects and explain why `-am` can be necessary when the internal dependency has not yet been installed into the local repository.

### Exercise 4 — Comparing Gradle Task Paths

In a Gradle multi-project build, run:

```bash
./gradlew :service:test --dry-run
./gradlew :service:build --dry-run
```

Inspect the task graph and record which tasks belong to the `service` module, which tasks come from project dependencies, and which tasks are not invoked.

### Exercise 5 — Identifying Ant Targets

Read the `build.xml` of an Ant project. Find the default target, compile, test, package, and clean targets. Draw the `depends` relationships, then predict which targets will run when calling `ant package` before executing it.

### Exercise 6 — Choosing Commands by Scenario

For each scenario, state the appropriate target and scope:

1. Editing a method in the `service` module.
2. Editing a public API in the `common` module.
3. Adding a test-only dependency.
4. Editing a code-generation plugin whose output is compiled.
5. Preparing a pull request.
6. Wanting to verify the build does not rely on stale output files.
7. Wanting to publish an artifact to a remote repository.

After each choice, explain clearly what was verified and what still remains unconfirmed.

## 17. Self-Check Questions

1. How does a full build differ from a partial build in target and scope?
2. Why can invoking a single task cause many other tasks to run?
3. How does a Maven phase differ from a plugin goal?
4. From what information is a Gradle task graph constructed?
5. How does Ant target `depends` control execution order?
6. How do `mvn package` and `mvn verify` differ?
7. What effect does `mvn install` have beyond creating an artifact?
8. What are the purposes of Gradle `assemble`, `check`, and `build`?
9. Why does `compileJava` succeeding not prove that the application has been tested?
10. How do Maven `-pl` and `-am` help narrow a reactor build?
11. What does a Gradle project path such as `:service:test` mean?
12. When should a clean build be used instead of an incremental build?
13. Why should tests not be skipped in verification runs prior to integration?
14. How can you identify an unexpected task pulled into the build graph?
15. Why can building a single module miss errors in consumer modules?

When you can answer these questions, you can select build targets according to the change type and required confidence level. Start with a narrow scope during development, keep necessary dependencies intact, and expand to full builds and clean builds at appropriate verification milestones. Doing so keeps the development workflow fast while maintaining artifact reliability before integration or release.
