# What Makes a Build Correct, Repeatable, and Diagnosable

In a Java project, a build is the process of turning source code, resources, configuration, and dependencies into usable outputs: compiled classes, JARs, test reports, documentation, or other artifacts. A build command ending with exit code `0` is a good sign, yet not enough to conclude the build system is reliable. We also need to know whether outputs match the goal, whether the next run can reproduce the result, and whether failures provide clear evidence to pinpoint the root cause.

These three properties complement one another:

- **Correct:** the build fulfills requirements, uses the right source code and configuration, applies the right dependencies, runs the right verification steps, and produces artifacts with the expected contents and traits.
- **Repeatable:** given the same defined inputs under controlled conditions, the build can be run multiple times and yield equivalent results. If strictly reproducible, generated artifacts must be byte-for-byte identical.
- **Diagnosable:** when a build fails or produces wrong results, logs, the task graph, reports, and environment info are clear enough to isolate the failing step, root cause, and reproduction steps.

A good build needs all three. A build that is correct once but yields different results next time is risky. A build that always passes green yet skips tests or packages the wrong module is also incorrect. A build that reproduces failures reliably yet prints only a generic error message still wastes investigation time.

## 1. A Correct Build Starts with Defining Inputs and Outputs

A build depends on more than `.java` files. Results are typically affected by many inputs:

| Input Group | Examples | Questions to Control |
|---|---|---|
| Source code | `src/main/java`, `src/test/java` | Are we building the right commit and the right module? |
| Resources | `src/main/resources`, configuration files | Which resources are included on the classpath or in the artifact? |
| Build logic | `settings.gradle`, `build.gradle`, convention plugins | Which rules decide tasks and dependencies? |
| Dependencies | Maven libraries, Gradle plugins, project dependencies | Are selected versions deterministic and valid? |
| Toolchain | JDK, Gradle Wrapper, compiler | Is this the exact tool version required by the project? |
| Environment | OS, environment variables, system properties | Are any external values altering the output? |
| Run arguments | tasks, properties, profiles, flags | Does the command execute the intended goal? |

Outputs also need to be defined. For example, `test` succeeding only proves that tests belonging to that task ran and passed under the current configuration. It does not automatically prove that `bootJar` was created, that the JAR contains the right resources, or that other modules also build.

Therefore, before evaluating results, write down the goal clearly:

```text
Inputs: current commit, JDK 21, repository's Gradle Wrapper
Scope: orders-api module
Requirements: compile production code, run unit tests, package executable JAR
Expected outputs: test report and boot JAR of orders-api
Conditions: do not skip tests, do not use uncontrolled dynamic dependencies
```

A specific goal helps choose the right tasks, interpret results accurately, and avoid drawing overly broad conclusions from a narrow build command.

## 2. Criteria of a Correct Build

### 2.1. Select the Right Project and Tasks

In a Gradle multi-project build, task names can appear in multiple projects. Running `test` at root may trigger multiple `test` tasks; running `:orders-api:test` targets a single project explicitly. When needing to build a specific module, use full task paths to avoid scoping mistakes:

```bash
./gradlew :orders-api:clean :orders-api:test :orders-api:bootJar
```

On Windows, the corresponding wrapper can be used:

```powershell
.\gradlew.bat :orders-api:clean :orders-api:test :orders-api:bootJar
```

Not every project has `bootJar`; a library module may only produce a standard JAR. Verify the project type and actual tasks before using an example command.

### 2.2. Do Not Skip Required Verification Steps

A build is only considered correct when it has executed all required steps. For example:

- `compileJava` verifies compilation of production source code.
- `test` runs tests attached to that task.
- `check` usually aggregates quality checks configured by plugins and build logic.
- `jar` or `bootJar` packages the artifact according to module type.

`-x test` excludes the test task from the execution graph. `-DskipTests` or a plugin-specific property can alter testing behavior depending on the project. These options are useful in deliberate workflows, yet their results cannot be used to claim tests passed.

Distinguish three outcomes clearly:

1. **PASS:** the required step ran and completed successfully.
2. **SKIPPED:** the step did not run, due to up-to-date status, task conditions, configuration, or exclusion flags. Understand the reason before drawing conclusions.
3. **FAILED:** the step ran and failed; preserve the original error and related evidence.

### 2.3. Verify the Artifact, Not Just the BUILD SUCCESSFUL Line

After building, check that the artifact actually exists at the expected location, has a reasonable size, and has proper contents. For example, with a JAR:

```bash
jar tf build/libs/orders-api.jar
```

You can inspect the manifest:

```bash
unzip -p build/libs/orders-api.jar META-INF/MANIFEST.MF
```

Actual filenames may include a version or classifier. Do not assume artifact paths without checking task configuration. For a Spring Boot executable JAR, the layout typically contains components like `BOOT-INF/classes` and `BOOT-INF/lib`; standard library JARs have a different layout.

If the requirement is runnability, you can perform a smoke test in a safe environment:

```bash
java -jar build/libs/orders-api.jar
```

A smoke test only confirms a basic startup flow in a test environment; it does not replace unit tests, integration tests, or business behavior checks.

## 3. Repeatable Builds

A single successful run is just one observation. Repeatability requires identifying factors that can alter results and controlling them.

### 3.1. Pin Tool Versions

The Gradle Wrapper (`gradlew`, `gradlew.bat`, and `gradle/wrapper/gradle-wrapper.properties`) ensures all team members use the same Gradle version specified by the project. Invoke the repository's wrapper rather than relying on a globally installed Gradle:

```bash
./gradlew --version
java -version
```

For Java, distinguish the JDK used to run Gradle from the Java toolchain used to compile or run tests. Toolchain configuration requests a specific compiler version, yet the build machine must still be able to provide that toolchain, download it per configuration, or point to a valid installation.

Example toolchain configuration in Gradle:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This is an illustrative example; follow the project's existing configuration. Do not arbitrarily change the JDK just because your local machine has a different version.

### 3.2. Controlled Dependency Management

Dependencies directly affect classpaths and artifacts. A dynamic version declaration like `2.+`, `latest.release`, or a snapshot can resolve to different versions at different times. When high stability is needed, prefer explicit versions and consider Gradle dependency locking:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

After enabling locking, the project must generate and manage lock state according to an agreed workflow. Lockfiles must be updated intentionally when upgrading dependencies; do not delete lockfiles to "fix" a failing build.

Dependency verification can check checksums or signatures of downloaded artifacts. It helps detect unexpected artifact changes, though verification metadata must be set up and maintained properly.

### 3.3. Avoid Hidden Inputs and Non-Deterministic Behavior

A build becomes hard to repeat when results depend on unrecorded machine state, such as:

- Reading files outside the repository without declaring them.
- Relying on personal environment variables or undocumented system properties.
- Using current timestamps, random numbers, or unstable file traversal order to generate content.
- Writing outputs into a shared directory so previous runs affect subsequent runs.
- Downloading unpinned scripts or dependencies during the build.
- Relying on stale caches that hide changed inputs.

Gradle incremental builds and the build cache save time by reusing results when inputs are accurately described. They are not automatic proof that tasks are configured correctly. If a custom task reads an additional file without declaring it as an input, Gradle may still treat the task as up-to-date even though the content to process has changed.

For custom tasks, declare inputs and outputs using appropriate annotations or property APIs, such as `@InputFile`, `@Input`, `@OutputDirectory`. Do not arbitrarily read filesystem or environment state inside an action while bypassing Gradle's input/output model.

### 3.4. Distinguish Repeatable from Reproducible

The two terms are often used closely, yet their requirements differ:

| Property | Meaning | Verification Example |
|---|---|---|
| Repeatable build | Re-running under controlled conditions yields equivalent results | Same tests pass, same dependency list, and same logical contents in the artifact |
| Reproducible artifact | Independent builds produce byte-for-byte identical artifacts | Comparing SHA-256 of two JARs built from the same source and standardized environment |

Artifacts can differ by bytes due to timestamps, archive entry ordering, absolute paths written into metadata, or build info injected into manifests. To achieve reproducible artifacts, those factors must be standardized and verified via hashes. Do not claim a build is reproducible merely because two runs succeeded.

Example comparing checksums on systems with `sha256sum`:

```bash
sha256sum build/libs/orders-api.jar
```

On PowerShell:

```powershell
Get-FileHash .\build\libs\orders-api.jar -Algorithm SHA256
```

Comparison is meaningful when two artifacts are created from the same commit, same configuration, same dependency resolution, and defined environmental conditions. If conditions differ, differing hashes are not enough to conclude a build is non-reproducible.

## 4. Diagnosable Builds

Good diagnosability is the ability to quickly answer four questions: which task failed, at which phase did it fail, was it caused by inputs or execution, and which command reproduces it?

### 4.1. Reading Logs in Order

When Gradle reports a failure, start from:

1. The failing task, e.g., `:orders-api:compileJava` or `:orders-api:test`.
2. The exception type and nearest cause message.
3. The first meaningful `Caused by`, rather than looking only at the final line.
4. Files, classes, dependencies, or configurations mentioned in the stack trace.
5. Whether earlier tasks succeeded or were skipped.

Helpful flags:

```bash
# Display more general info
./gradlew :orders-api:test --info

# Display the error stack trace
./gradlew :orders-api:test --stacktrace

# Combine info and stack trace when needed
./gradlew :orders-api:test --info --stacktrace
```

`--debug` generates very verbose logs and may contain sensitive information from the environment or configuration. Only enable it when truly needed, and inspect contents before sharing logs externally.

### 4.2. Inspecting the Task Graph and Dependencies

If unsure which tasks a command will run, use dry run:

```bash
./gradlew :orders-api:bootJar --dry-run
```

Dry run reveals the planned task graph, yet does not execute tasks and does not prove the artifact can be built. When needing to understand resolved dependencies, you can use:

```bash
./gradlew :orders-api:dependencies --configuration runtimeClasspath
```

To trace why a dependency was chosen:

```bash
./gradlew :orders-api:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

These commands help distinguish errors in source code from errors in the dependency graph, version conflicts, or project configuration.

### 4.3. Using Test Reports and Build Scans Properly

Gradle Test typically generates HTML/XML reports in the project's build directory. Reports show which test class failed, which assertion failed, and the stack trace at test time. When CI saves test reports as artifacts, investigators can inspect results without having to re-run immediately.

A build scan can provide detailed task timelines, dependency resolution, environment, and performance metrics. Publishing a scan may send build data to an external service; use it only per organizational policy and understand what data is shared.

### 4.4. Preserving Reproduction Commands and Context

A useful bug report should record:

- Commit or branch being verified.
- JDK and Gradle Wrapper versions.
- Relevant OS or CI environment.
- Exact command executed, including tasks and properties.
- First failing task and root error message.
- Related test reports, stack traces, or artifacts.
- Whether the build relies on any services, secrets, or environment variables (record only names/sources, never secret values).

Do not send just a screenshot of the `BUILD FAILED` line. Others need enough information to reproduce the exact same situation.

## 5. Practical Workflow to Evaluate a Build

You can apply the following workflow when verifying a change or investigating a build failure.

### Step 1: Confirm the Environment

```bash
git rev-parse --short HEAD
java -version
./gradlew --version
```

Record the commit, JVM, and Gradle version. If the project uses a toolchain, also check the configuration and actual JVM used by tasks.

### Step 2: Determine Scope

Check project paths, module types, and required tasks. If verifying only one module, run tasks with an explicit project path. If the requirement covers the whole repository, use the appropriate repository lifecycle task.

### Step 3: Run the Build with Required Checks

```bash
./gradlew :orders-api:clean :orders-api:check :orders-api:bootJar
```

`clean` is useful when removing stale outputs to verify from a clean state. It is not always needed in daily workflows; incremental builds are a normal part of Gradle. `check` only includes verification tasks wired into the project's lifecycle.

### Step 4: Verify Outputs

Check the exit code, task outcomes, test reports, and artifacts. Confirm the right file was created, for the right project, with the right package type and expected contents. If needed, run a smoke test in a safe environment.

### Step 5: Re-Run to Check Stability

Re-run the same command under equivalent conditions. Observe which tasks are `UP-TO-DATE` or `FROM-CACHE`, which re-execute, and whether results change unexpectedly. If investigating a cache issue, try once with `--no-build-cache` or a clean output state for comparison; explicitly note that this is a test under different conditions.

### Step 6: Save Evidence

Save the command, tool versions, necessary logs, test reports, and artifact checksums if reproducibility is required. Evidence should be sufficient for others to understand the scope of conclusions and reproduce if needed.

## 6. Situations Prone to False Conclusions

| Symptom | Common Hasty Conclusion | Proper Verification |
|---|---|---|
| `BUILD SUCCESSFUL` appears | The entire product has been verified | Inspect task graph, task outcomes, and output requirements |
| `test` is `UP-TO-DATE` | Tests ran again during this execution | Check test reports and the previous run; up-to-date means Gradle reused valid outputs based on declared inputs |
| Build passes on local machine | CI will definitely pass | Compare JDK, OS, environment variables, dependency cache, and dependent services |
| Clearing cache makes the build work | Cache is always the culprit | Look for missing inputs, changed dependencies, or stale state; clearing cache is only a diagnostic step |
| Two builds both pass | The artifact is reproducible | Compare inputs and artifact hashes if byte-for-byte reproducibility is needed |
| No error visible in short logs | There is no underlying error | Open stack traces, test reports, and logs of the first failing task |

An important point: caching does not make a build inherently incorrect. Caching is reliable when tasks describe inputs/outputs accurately and respect that contract. If a task has side effects or relies on hidden state, caching can make bugs harder to notice.

## 7. Example: Analyzing an Unstable Build

Suppose a module sometimes passes and sometimes fails in `processResources`. Logs show that a generated configuration file contains differing timestamp values. Investigation can proceed as follows:

1. Record commit, JDK, Gradle Wrapper, and exact command.
2. Identify the task generating the configuration file and where the timestamp comes from.
3. Check whether the timestamp is required business data or merely build metadata.
4. If actual execution time is unnecessary, replace it with an explicitly passed value or omit variable metadata.
5. Declare complete inputs/outputs for the file-generating task.
6. Run two clean builds with identical inputs, comparing generated files and artifact checksums.
7. If results still differ, inspect archive entry ordering, manifests, and other metadata.

Through this example, we see the three criteria connecting: outputs must match requirements, variable inputs must be controlled for repeatability, and logs/task models must accurately pinpoint where differences arise.

## 8. Evaluation Checklist

Before calling a build reliable, check for yourself:

- [ ] Identified the exact commit, module, tasks, and expected outputs.
- [ ] Used the required Gradle Wrapper and JDK/toolchain.
- [ ] Resolved dependencies and plugins using controllable rules.
- [ ] Required compile, test, check, and packaging steps actually ran, or have clear reasons when skipped.
- [ ] Artifact exists, belongs to the right module, and has the expected structure.
- [ ] No hidden inputs or unrecorded machine state alter results.
- [ ] Custom tasks declare accurate inputs/outputs so incremental builds and caching work properly.
- [ ] Can re-run under the same conditions and obtain equivalent results.
- [ ] If reproducible artifacts are required, standardized metadata and compared checksums.
- [ ] When failures occur, reproduction command, stack trace, test reports, and needed environment info are available.

Not every project needs byte-for-byte reproducibility for every artifact. The required level depends on purpose: local build for development, CI to verify pull requests, or software release pipelines. However, every level needs clear scope, explainable inputs, and sufficient evidence to interpret results.

## Conclusion

A correct build answers **did we create the right thing and verify what needed verifying**. A repeatable build answers **given the same inputs, can we get equivalent results again**. A diagnosable build answers **if the result is wrong, what evidence lets us find the cause and reproduce it**. When designing tasks, managing dependencies, controlling toolchains, and saving reports according to these three criteria, the build becomes a dependable part of the development workflow rather than just a command run until it turns green.
