# Intermediate Outputs, Final Artifacts, and Verification Reports

A Java build process creates many kinds of outputs at different points in time. Some files exist only to serve the next step of the build, some files are products delivered to users or downstream systems, and some files record evidence of how verification steps executed. Lumping everything together as "build files" makes it hard for a team to know which files to keep, which can be regenerated, which are allowed to be released, and which must be preserved for failure investigation.

In Gradle, these outputs usually live under each project's **build/** directory. However, exact locations and file names depend on plugins, tasks, configuration, and module type. What matters is understanding the role of each output, its relationship to the task that created it, and how to verify it before use.

This lesson distinguishes three primary categories:

1. **Intermediate outputs:** files produced during the build to feed one or more subsequent tasks.
2. **Final artifacts:** packaged products intended to be executed, distributed, archived, or passed to a deployment step.
3. **Verification reports:** data showing how the build, tests, and checks performed.

All three categories may sit inside **build/**, yet they have different purposes and retention policies.

## 1. Looking at the Full Output Lifecycle

A typical Java build can be visualized as follows:

~~~mermaid
flowchart TD
    A["Source code and configuration"] --> B["Intermediate outputs"]
    B --> C["Final artifacts"]
    A --> D["Verification steps"]
    B --> D
    C --> E["Artifact inspection"]
    D --> F["Verification reports"]
    E --> F
    C --> G["Archive or release"]
    F --> H["CI archives reports and evidence"]
~~~

For example, when building a Java application:

- Source code is compiled into `.class` files.
- Resources are copied or processed into an output directory.
- Auto-generated source code may be compiled alongside handwritten source code.
- Test sources are compiled into test classes.
- Tests execute and produce reports.
- Required classes and resources are packaged into a JAR.
- The JAR is checked for structure, metadata, or checksums.
- CI may archive the JAR and reports per run.

The output of one task can become the input to another task. For instance, the compilation task produces class files; the packaging task uses class files and resources to build a JAR. Therefore, an intermediate file remains crucial to build correctness even though it is not the released product.

## 2. What Are Intermediate Outputs?

Intermediate outputs are files or directories generated to support downstream steps in the build. They can generally be regenerated from source code, configuration, dependencies, and toolchains.

In a Gradle Java project, common examples include:

| Intermediate output | Typical task or phase creating it | Purpose |
|---|---|---|
| Generated source files | Compilation, code generators, or annotation processors | Provide additional sources for compilation |
| Compiled classes | `compileJava` | Convert Java sources into class files |
| Processed resources | `processResources` | Copy or filter resources |
| Test classes | `compileTestJava` | Produce classes for testing |
| Test working/output files | `test` or custom tasks | Support test execution and checks |
| Temporary files | Custom tasks or packaging tools | Scratch data during a processing step |
| Transformed dependency artifacts | Dependency transforms | Prepare dependencies for specific usage |

Under a common default layout, part of the output may appear as follows:

~~~text
orders-service/
└── build/
    ├── classes/
    │   └── java/
    │       ├── main/
    │       └── test/
    ├── generated/
    │   └── sources/
    ├── resources/
    │   └── main/
    └── tmp/
~~~

This diagram is illustrative. Plugins or project build logic may use different paths, create extra directories, or omit certain directories if the corresponding tasks did not run.

### 2.1. Generated Sources and Compiled Classes

Some projects automatically generate source code from schemas, annotation processors, OpenAPI specifications, or configuration data. Generated sources usually live in the build directory rather than developer-managed source directories.

Examples:

- An annotation processor generates classes supporting dependency injection or mapping.
- A task generates Java models from a schema.
- A task generates sources from a metadata file.
- Gradle compiles sources declared in the source set.

Auto-generated sources are the output of one task and can serve as input to `compileJava`. Never edit generated files directly to fix a bug, because the next build may regenerate and overwrite your changes. Fix the original source, schema, configuration, or the task responsible for generating the files.

Class files in **build/classes/java/main** are also intermediate outputs. They are consumed by tests, packaging, or other tasks. Normally, teams do not commit `.class` files to Git because they can be regenerated from source and the appropriate toolchain.

### 2.2. Processed Resources

Resources in **src/main/resources** may be copied or transformed before being placed on the classpath and in the JAR. For example, the build might substitute placeholders with configuration values or generate a resource file from a template.

Distinguish between:

- Source resource: the file maintained by the team.
- Processed resource: the result generated by the build.
- Resource inside the artifact: the actual content packaged for the application to use.

These three can share the same name while differing in content. When an application runs with the wrong configuration, inspecting the source file is not always enough; check the processed resource or the actual contents inside the JAR.

### 2.3. Test Classes and Temporary Data

Test code is typically compiled separately from production code. Gradle's Java plugin organizes `main` and `test` source sets; other plugins may add integration tests or custom source sets.

Test outputs, temporary files, test logs, or data generated by tests can be useful when diagnosing failures. However, they are not automatically release artifacts. Identify which files are meaningful outputs, which are transient state, and which contain sensitive data.

### 2.4. Why Must Intermediate Outputs Be Accurately Declared?

Gradle uses its task input/output model to decide whether a task needs to execute again. If a task reads a file without declaring that file as an input, Gradle may fail to detect that the data changed. When that happens, stale outputs may be improperly reused.

For custom tasks, use appropriate properties and annotations such as:

- `@Input` for scalar input values.
- `@InputFile` or `@InputFiles` for input files.
- `@OutputFile` or `@OutputDirectory` for outputs.
- Specialized property types such as `RegularFileProperty` and `DirectoryProperty` when authoring tasks with the Gradle API.

Illustrative example:

~~~groovy
abstract class GenerateVersionFile extends DefaultTask {
    @Input
    abstract Property<String> getVersion()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = 'version=' + version.get() + '\n'
    }
}
~~~

This example demonstrates the idea of declaring an input value and an output file. A real task must also be registered, configured, and wired to tasks that consume the file. When the input changes, Gradle can determine that the output needs to be updated according to the declared contract.

Accurate declarations allow incremental builds and the build cache to work reliably. They also help readers understand which file is generated from which data.

## 3. What Are Final Artifacts?

A final artifact is a packaged build product intended to move on to a subsequent usage stage. Depending on the module type, an artifact may be:

- A Java library JAR.
- An executable Spring Boot application JAR.
- A WAR if the application is packaged for a corresponding deployment model.
- A ZIP or TAR containing a distribution.
- A bundle containing binaries and configuration files for runtime.
- A container image or deployment package built by an appropriate pipeline.

An artifact does not have to be a single file. A distribution may include JARs, startup scripts, sample configuration files, and accompanying libraries. A container deployment pipeline may produce an image along with associated metadata.

What matters is that an artifact must have a clear identity and purpose: which project it belongs to, which source revision it was built from, which environment it targets, and which task produced it.

### 3.1. Plain JARs and Executable JARs

With the Java plugin, the `jar` task packages the main source set's outputs into a JAR. With the Spring Boot Gradle plugin, the `bootJar` task can produce an executable JAR containing the application and its runtime dependencies structured for the Spring Boot Loader.

Example of a typical executable Spring Boot JAR layout:

~~~text
orders-service.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
├── BOOT-INF/
│   ├── classes/
│   └── lib/
└── ...
~~~

A plain library JAR may place package classes and resources directly at the root level alongside metadata in `META-INF/`. Thus, two files both ending in `.jar` do not necessarily serve the same purpose or run the same way.

Do not infer an artifact's type from its filename alone. Check the task that produced it, the packaging configuration, and its internal structure.

### 3.2. Final Artifacts Must Be Tied to the Right Inputs

A file named `orders-service.jar` is not enough proof that it is the artifact for the commit under inspection. The file could be left over from a previous build or copied from another directory.

To identify an artifact properly, associate it with details such as:

- The project/module that produced the artifact.
- The source revision or commit.
- The application version.
- The Gradle task and configuration that created the artifact.
- Dependency resolution or lock state.
- The JDK/toolchain and build environment when relevant.
- The file checksum after creation.

This information helps prevent accidentally releasing a stale artifact, the wrong module, or the wrong variant.

### 3.3. Do Not Use Wildcards Instead of Explicitly Identifying Artifacts

A command like:

~~~bash
cp build/libs/*.jar release/
~~~

can copy multiple files if the directory contains a main JAR, secondary JARs, classified JARs, or outputs from a prior build. The outcome depends on directory contents at execution time.

When saving artifacts, identify the specific output from the project's task or configuration. In Gradle build logic, obtain the archive output from the task provider rather than concatenating paths manually or globbing with wildcards. In CI, save the exact file built and verified in that very run.

## 4. What Are Verification Reports?

Verification reports record evidence of the outcomes of validation steps. They help answer the questions: what did the build check, on which inputs did it run, and what were the results?

Common types of reports:

| Report or evidence | Contents | What it is used for |
|---|---|---|
| HTML test report | Summary of tests, status, errors, and stack traces | Developers inspecting and investigating tests |
| XML test results | Machine-readable test outcomes | CI, dashboards, and analytics tools |
| Coverage report | Extent of code executed by tests | Understanding test coverage scope |
| Static analysis report | Rule violations or code issues | Static quality evaluation |
| Dependency report | Dependency graph and selected versions | Investigating conflicts or dependency changes |
| Build log | Tasks, messages, and errors during the build | Reproduction and diagnosis |
| Checksum file | Hash of an artifact | Detecting unexpected file modifications |
| Build scan or build metadata | Task timeline, environment, dependencies, and performance | Deeper build analysis |

Reports are typically task outputs, yet they are not runtime artifacts. For example, a test report is not packaged inside an executable JAR for the application to run. It serves developers, CI, or quality assurance processes.

### 4.1. Test Reports

With Gradle's Java plugin, the `test` task typically generates an HTML report and XML results under the project's build directory. Common default paths are:

~~~text
build/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
└── test-results/
    └── test/
        ├── TEST-*.xml
        └── ...
~~~

Paths can vary depending on configuration or plugins. HTML is suited for human readers; XML is suited for CI and other automated tools.

When tests fail, the report can indicate:

- Which test class or test method failed.
- Expected assertion values versus actual values.
- Exceptions and stack traces.
- Which tests passed, failed, or were skipped.
- Total execution time.

Do not look solely at the `BUILD FAILED` line to conclude the cause. Identify the failing task, open the test report, and find the root error. If the build stopped before the test task ran, there may be no new test report; that is very different from tests having run and passed.

### 4.2. Coverage and Static Analysis

A coverage report shows which parts of the code were executed by tests according to the coverage tool in use. High coverage does not by itself prove that tests have good assertions or cover all business scenarios. It is a supplementary perspective, not an absolute certification of quality.

Static analysis reports may record formatting errors, coding rule violations, bug patterns, or potential security issues depending on the tool. These tasks are often attached to the project's verification lifecycle. Reports should be read alongside rule configurations and severity levels; a warning does not automatically carry the same meaning as a build-failing error.

### 4.3. Dependency and Build Reports

A dependency report shows resolved direct and transitive dependencies. It is helpful when:

- A library changes version unexpectedly.
- A version conflict occurs.
- A dependency is pulled in by a plugin or another module.
- Discrepancies between two environments need explanation.

A build scan or similar metadata can provide a task timeline, cache outcomes, dependency resolution, and environment details. If data is uploaded to an external service, follow your organization's data-sharing policy.

### 4.4. Checksums and Integrity Evidence

A checksum is a hash value computed from file contents, such as SHA-256. It helps confirm that two copies share identical contents when the hash is compared against a trusted reference value.

~~~bash
sha256sum build/libs/orders-service.jar
~~~

In PowerShell:

~~~powershell
Get-FileHash .\build\libs\orders-service.jar -Algorithm SHA256
~~~

A checksum does not by itself prove who built a file or that the file came from a trusted pipeline. If an attacker can replace both the artifact and the checksum file, the two will still match. For stronger provenance verification, pipelines can add signatures, provenance metadata, or attestations according to the organization's release system.

## 5. Relationships Among Intermediate Outputs, Artifacts, and Reports

The three output groups compare as follows:

| Characteristic | Intermediate outputs | Final artifacts | Verification reports |
|---|---|---|---|
| Purpose | Feed data to downstream tasks | Distribute or run the product | Prove and explain check results |
| Examples | Generated sources, class files, processed resources | JAR, WAR, ZIP, container image | Test reports, coverage, static analysis, logs |
| Consumer | Next task in the build graph | Runtime, users, deployment systems | Developers, CI, reviewers, auditors |
| Regenerable? | Generally yes, from inputs and tasks | Generally yes, if inputs and environment are controlled | Generally yes, when re-running verification steps |
| Should it be released? | Usually no | Yes, if verification conditions pass | Retained per CI policy; not bundled into runtime artifacts unless intentional |
| Storage policy | Can typically be deleted and regenerated | Retained per release lifecycle | Retained long enough for investigation and auditing |

There are cases where boundaries are not absolute. For example, a JSON file produced by a task may be an intermediate output in one step yet become an input artifact for another pipeline. An SBOM report may be released alongside an artifact because it describes software components. What decides the classification is the usage contract: who consumes the file, for what purpose, and what retention rules apply.

## 6. How Does Gradle Manage Output Categories?

Gradle models work using tasks. Each task can declare inputs, outputs, and dependencies. The build graph connects tasks so Gradle knows the required execution order.

With the Java plugin, common tasks include:

| Task | Role |
|---|---|
| `compileJava` | Compiles main Java sources |
| `processResources` | Processes main resources |
| `classes` | Aggregates steps producing main outputs |
| `compileTestJava` | Compiles test sources |
| `processTestResources` | Processes test resources |
| `test` | Runs tests and generates test results/reports |
| `jar` | Packages main outputs into a JAR |
| `check` | Aggregates configured verification steps |
| `assemble` | Aggregates artifact-creation steps |
| `build` | Lifecycle task combining verification and assembly |

Actual tasks depend on applied plugins and configuration. The Spring Boot plugin may add `bootJar`; other plugins may add tasks for integration tests, coverage, static analysis, or distributions.

In the Java plugin, `build` typically depends on `check` and `assemble`. This enables a single lifecycle command to both run verification and build artifacts. Still, inspect the project's actual task graph rather than assuming every repository shares the same configuration.

### 6.1. Useful Observation Commands

List a project's tasks:

~~~bash
./gradlew :orders-service:tasks --all
~~~

Preview the planned task graph without executing actions:

~~~bash
./gradlew :orders-service:build --dry-run
~~~

Run a build and gather extra details for diagnosis:

~~~bash
./gradlew :orders-service:build --info --stacktrace
~~~

Inspect dependencies on the runtime classpath:

~~~bash
./gradlew :orders-service:dependencies --configuration runtimeClasspath
~~~

These commands help verify tasks and dependencies before concluding which outputs will be generated. The `--dry-run` flag only prints planned tasks; it does not produce artifacts or prove the build succeeds.

### 6.2. Inspecting Actual Artifacts

After building, you can list files in the output directory:

~~~powershell
Get-ChildItem -LiteralPath .\module\orders-service\build\libs -File
~~~

The path above is an example; adjust it to your project's actual location. Then inspect the JAR structure:

~~~bash
jar tf path/to/orders-service.jar
~~~

You can read the manifest:

~~~bash
unzip -p path/to/orders-service.jar META-INF/MANIFEST.MF
~~~

For an executable Spring Boot JAR, check for `BOOT-INF/classes` and `BOOT-INF/lib` if the packaging configuration is expected to produce that layout. For a library JAR, verify the packages, classes, and resources intended for consumers.

Do not merely check whether a file exists. Verify that it was created by the right task, belongs to the right module, and contains the right contents for its intended use.

## 7. The `build`, `assemble`, and `check` Lifecycle Tasks

Three lifecycle tasks often cause confusion:

- **`assemble`** focuses on creating artifacts.
- **`check`** focuses on verification steps.
- **`build`** typically combines both `check` and `assemble`.

Examples:

~~~bash
./gradlew :orders-service:assemble
./gradlew :orders-service:check
./gradlew :orders-service:build
~~~

If you run only `assemble`, you cannot conclude that tests and verification steps passed. If you run only `check`, the final deliverable artifact may not yet exist. `build` is generally the more comprehensive entry point, though results still depend on which tasks are attached to the lifecycle.

A task can have outcomes such as:

- **SUCCESS:** the task executed and completed.
- **UP-TO-DATE:** Gradle determined that existing outputs already match declared inputs.
- **FROM-CACHE:** Gradle restored outputs from the build cache.
- **SKIPPED:** the task did not execute due to conditions or configuration.
- **NO-SOURCE:** there were no matching sources for the task to process.
- **FAILED:** the task failed.

`UP-TO-DATE` and `FROM-CACHE` are valid outcomes in an optimized build; they do not mean the task re-ran during this invocation. When reading results, understand whether a task actually executed or reused outputs, and confirm that the corresponding outputs remain the right ones to use.

## 8. Verifying Artifacts with a Reproducible Process

A verification workflow should move from build scope to artifact contents and test evidence.

### Step 1: Record Inputs

Record the commit, project path, JDK/toolchain, Gradle Wrapper, build parameters, and influential configuration variables. Never log secret values.

~~~bash
git rev-parse --short HEAD
java -version
./gradlew --version
~~~

### Step 2: Run the Right Lifecycle Task

For example, on an application module with a `bootJar` task:

~~~bash
./gradlew :orders-service:clean :orders-service:build
~~~

If you specifically need to verify an executable JAR, confirm `bootJar` is in the task graph or invoke that task per the project's configuration. For a library, the packaging task may be `jar`.

`clean` deletes the project's build outputs and is useful when verifying from a clean state. You do not need to run `clean` before every daily build; incremental builds are a normal part of Gradle.

### Step 3: Review Verification Results

Open test reports, static analysis reports, or coverage reports if those tasks were configured and executed. Check which tests passed, failed, or were skipped. If the build stopped before the test step, record that no new test results exist rather than treating it as a pass.

### Step 4: Inspect the Artifact

Identify the exact output file and verify its size, structure, manifest, and required resources. If the artifact is runnable, perform a smoke test in an appropriate test environment. A smoke test checks only basic behavior; it does not replace a full test suite.

### Step 5: Compute Checksums and Store Metadata

If integrity checks or build-to-build comparisons are needed, generate checksums and store them alongside commit info, tool versions, and artifact paths. If release provenance must be proven, use the pipeline's signing or provenance mechanism.

### Step 6: Archive Evidence

Store artifacts and reports under the same run or release identifier. When failures occur, preserve logs and test reports even when publishing does not happen. Others must be able to trace which report belongs to which build and artifact.

## 9. Handling Mid-Build Failures

Not every build produces all three output groups. If `compileJava` fails, there may be no new class outputs. If compilation succeeds yet tests fail, class files may exist and test reports may describe the failure. If packaging fails, some intermediate outputs may remain while the final artifact may be missing or incomplete.

Therefore, distinguish among:

- **Generated output:** a file exists in the build directory.
- **Valid output:** the file accurately reflects inputs and the task completed per its contract.
- **Accepted artifact:** a product that has passed required verification criteria to move forward.
- **Released artifact:** a file delivered to a distribution destination per the release process.

A file existing on disk does not equal a valid artifact. If a packaging task fails, never grab a similarly named file from the output directory and assume it is the new result. Verify its timestamp, task outcome, checksum, and association with the current run.

In CI, configure jobs to archive test reports and logs even when the build job fails, while running artifact publishing only after mandatory checks pass. This preserves diagnostic evidence without releasing unverified products.

## 10. Storing and Cleaning Outputs Properly

Not every file in `build/` needs long-term retention. Appropriate policies depend on purpose:

| Output type | Typical policy |
|---|---|
| Class files, generated temporary files | Can be deleted and regenerated by the build |
| Intermediate processed resources | Kept in the workspace as needed; typically not released |
| Local test reports | Kept long enough for developer investigation |
| CI test/verification reports | Retained according to CI retention policies |
| Release artifacts | Retained according to release lifecycle and distribution policy |
| Checksums, signatures, provenance | Stored alongside artifacts or in a trusted release system |
| Logs potentially containing sensitive info | Restricted access permissions and retention window |

Key practices:

- Do not commit `build/` unless the repository intentionally tracks those files.
- Do not delete intermediate outputs while other tasks are using them.
- Do not substitute outputs from a previous run for current results without verification.
- Do not delete failure reports before collecting necessary evidence.
- Do not store reports and artifacts in the same location without identifiers or distinguishing conventions.
- Apply retention policies suited to storage capacity, investigation needs, and audit requirements.

`clean` generally deletes a project's build directory. It is helpful for regenerating outputs from scratch, yet running it at the wrong time can erase reports or files needed for diagnosis. Before cleaning a failed build, save any necessary evidence.

## 11. Artifacts and Reports in CI/CD

CI/CD pipelines should clearly separate product creation from product verification. A pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A["Checkout source"] --> B["Build intermediate outputs"]
    B --> C["Run tests and checks"]
    C --> D{"Verification passed?"}
    D -->|No| E["Archive logs and reports"]
    D -->|Yes| F["Package final artifact"]
    F --> G["Inspect and calculate checksum"]
    G --> H["Archive artifact and metadata"]
    H --> I["Publish or deploy"]
~~~

Some pipelines package artifacts before or while running tests because the task graph allows those steps within a single lifecycle. Regardless of organization, release gating must rely on defined verification results.

CI should store outputs in a traceable manner:

- Artifacts linked to a commit or pipeline run.
- Test reports linked to the same run.
- Logs and environment metadata.
- Checksums or signatures if required by the workflow.
- Explicit verification status.

If the build fails, the pipeline should still retain generated logs and reports. If the build passes, the artifact is archived and proceeds conditionally to publishing. This prevents confusing "a file was created" with "the file is cleared for release."

## 12. Common Misconceptions

| Misconception | Reality to understand |
|---|---|
| Every file in `build/` is a release artifact | Most may be intermediate outputs or reports |
| An existing JAR means the build succeeded | The JAR could be stale, from the wrong module, or incomplete |
| `BUILD SUCCESSFUL` proves the app runs properly | It only reflects that tasks in the build invocation completed as configured |
| No `test` output in logs means tests passed | Tests may not have run or may have been skipped |
| Test reports are part of the executable JAR | Reports normally live separately for verification purposes |
| Checksums prove an artifact's origin | Checksums only compare contents against a reference; origin requires additional evidence |
| You can delete all `build/` files right after a failure | Reports and logs may be needed for investigation |
| `assemble` and `check` serve the same purpose | One builds artifacts, the other runs verification |
| Wildcards always pick the right latest artifact | They can match multiple files or stale files |

## 13. Comprehensive Example for a Java Module

Suppose project `orders-service` applies the Java plugin and the Spring Boot plugin. A build might produce:

~~~text
module/orders-service/build/
├── classes/
│   └── java/
│       ├── main/
│       └── test/
├── generated/
│   └── sources/
├── resources/
│   └── main/
├── reports/
│   └── tests/
│       └── test/
│           └── index.html
├── test-results/
│   └── test/
│       └── TEST-*.xml
└── libs/
    ├── orders-service.jar
    └── orders-service-boot.jar
~~~

File names in this example are illustrative; actual outputs depend on archive name, version, classifier, and task configuration. A project also does not necessarily produce both JARs simultaneously.

When inspecting the results, a developer can classify:

- `classes/`, `generated/`, `resources/`: intermediate outputs.
- The JAR chosen for running or distribution: final artifact.
- `reports/tests/` and `test-results/`: verification reports.

Then inspect the right JAR for the intended purpose. If the module is a Spring Boot application, the executable JAR is typically the output of `bootJar`. If the module is a library, the JAR from `jar` is typically the product delivered to consumers. Do not grab both or name them generically without clear distinguishing conventions.

## 14. Checklist for Identifying and Using Outputs

After completing a build, confirm:

- [ ] You know which task produces each key intermediate output.
- [ ] You know which files are developer-maintained sources and which are auto-generated outputs.
- [ ] Custom tasks accurately declare their inputs and outputs.
- [ ] The right final artifact is identified based on module type and intended use.
- [ ] The artifact is linked to the right project, source revision, and build run.
- [ ] Artifact structure or contents have been checked as required.
- [ ] Test and verification reports belong to the exact build run.
- [ ] `PASS`, `FAILED`, `SKIPPED`, `UP-TO-DATE`, and `FROM-CACHE` statuses are properly distinguished.
- [ ] When a build fails, required logs and reports are saved before cleaning outputs.
- [ ] Artifacts are published only after verification criteria pass.
- [ ] Checksums, signatures, or provenance are stored if required by the release workflow.
- [ ] Appropriate retention policies exist for intermediate outputs, reports, and release artifacts.

## Conclusion

Intermediate outputs, final artifacts, and verification reports are all created during the build process, yet they serve distinct purposes. Intermediate outputs enable downstream tasks to perform their work; final artifacts are products meant to be executed or distributed; verification reports record evidence of quality and check outcomes.

By accurately distinguishing these three categories, development teams know which files can be regenerated, which must be inspected before release, and which must be preserved for investigation. Gradle provides the task graph and input/output model to manage output-producing steps; CI archives artifacts and reports per run. Combining these two parts with clear identification, verification, and storage rules makes build results easier to verify and trace.
