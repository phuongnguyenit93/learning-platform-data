# Deleting Old Outputs: Purpose and Limits of the Clean Operation

In the Java build lifecycle, outputs are generated across many stages: sources are compiled into class files, resources are processed, tests generate reports, and classes and resources are packaged into a JAR or another artifact. These files are typically stored under each Gradle project's build directory. When rebuilding, Gradle can reuse existing outputs if it determines they remain valid.

The `clean` operation addresses a specific need: deleting build outputs so the next run recreates them. This is useful when verifying a build from a clean output state, removing stale files that cause noise during investigation, or preparing a workspace before producing a new artifact.

However, `clean` is not a "reset the entire machine" button. It does not delete all caches, downloaded dependencies, external project state, or every file a script has ever written. Understanding the exact scope of this operation helps prevent data loss, avoid unnecessary build time, and more importantly, avoid using `clean` to mask bugs in task declarations.

## 1. What Does `clean` Do in Gradle?

With Gradle, the `clean` task is typically provided by the Base Plugin and deletes the project's build directory. The Java plugin applies the foundational plugins needed to provide this lifecycle task. The default build directory is usually `build/` inside the project directory, though a project can configure a different location for its build directory.

For example, a Java project may have the layout:

~~~text
orders-service/
├── src/
│   ├── main/
│   └── test/
├── build.gradle
├── gradle.properties
└── build/
    ├── classes/
    ├── generated/
    ├── resources/
    ├── reports/
    ├── test-results/
    ├── libs/
    └── tmp/
~~~

After running:

~~~bash
./gradlew :orders-service:clean
~~~

Gradle deletes the `orders-service` project's build directory according to current configuration. Files generated in previous builds—such as class files, processed resources, test reports, and JARs inside that directory—will be removed. The next run will have to recreate the needed outputs.

With Windows PowerShell, the Gradle Wrapper can be invoked as follows:

~~~powershell
.\gradlew.bat :orders-service:clean
~~~

Paths and task paths in the examples are illustrative only. Use the actual project path and wrapper of the repository you are working in.

### 1.1. `clean` Deletes Outputs, Not Sources

The purpose of the build directory is to hold files that can be regenerated from sources, configurations, and dependencies. Therefore, source code and team-managed input data should reside in separate locations, such as:

- `src/main/java`: main Java source code.
- `src/test/java`: test source code.
- `src/main/resources`: project-managed resources.
- `build.gradle` or `build.gradle.kts`: project build logic.
- Schema, template, or source configuration files managed in the repository.

These files do not belong to the default outputs meant to be deleted by `clean`. If a project places source files or human-managed data inside the build directory, that configuration creates a risk of data loss on clean. Keep source inputs and generated outputs in separate areas.

### 1.2. Why Delete Old Outputs?

Gradle can skip tasks when outputs are deemed up-to-date. This is desirable behavior in normal builds because work need not be repeated when inputs have not changed and tasks accurately describe their inputs/outputs.

However, in certain situations, leftover outputs can make root-cause analysis difficult:

- A custom task created files without declaring complete inputs.
- An external script copied files into the build directory.
- A task previously used an old output path, and build logic was subsequently changed.
- A code generation step aborted midway and left partial files behind.
- An old artifact remained in the output directory, leading users to mistake it for a new artifact.
- A failure only manifests when building from a clean state, not when reusing outputs from a prior run.

Deleting outputs and rebuilding helps test whether results depend on previous build directory state.

## 2. Scope of the `clean` Task

Do not infer deletion scope solely from the task name. Gradle is a multi-project system; each project can have its own build directory and tasks. You need to know which tasks are actually selected by a command.

For example:

~~~bash
# Select the clean task of project orders-service
./gradlew :orders-service:clean

# Preview which clean tasks are selected when invoked from root
./gradlew clean --dry-run
~~~

A full task path explicitly scopes the target project. When running a task selector without a project path, Gradle may select identically named tasks across matching projects in the build. Read the `--dry-run` output or task list to confirm exactly which projects will be cleaned.

In a multi-project build, directories may include:

~~~text
repository/
├── build/
├── module-a/
│   └── build/
├── module-b/
│   └── build/
└── module-c/
    └── build/
~~~

Each project can have its own build directory. Deleting one module's outputs does not automatically mean every output across the repository has been removed. Conversely, a task selector might pick up multiple clean tasks if the build is configured that way. When important data spans multiple projects, verify task scope before executing.

### 2.1. The Build Directory Can Be Reconfigured

By default, Gradle usually uses the `build` directory inside the project. However, build logic can change this location, for example to place outputs into a shared directory or a dedicated area for CI.

Because the clean task operates on the configured build directory, do not assume it always deletes one fixed path. If a project alters `layout.buildDirectory`, determine its actual value and inspect the task graph.

A custom task can also write outputs outside the build directory, such as:

- A generated source directory configured at another location.
- A file written to the repository root directory.
- Artifacts copied to a distribution directory.
- Files created in the operating system's temp directory.
- Outputs written to an external volume or storage.

These files may not be deleted by the default clean task. If they are outputs belonging to the build pipeline, their lifecycle must be declared and managed explicitly. Do not expand the clean task into an arbitrary broad deletion just to "wipe everything clean."

## 3. Things `clean` Usually Does Not Delete

A common misconception is that running `clean` deletes everything Gradle has ever used. In reality, the clean task primarily handles the project's build directory. Many caches and other states lie outside that scope.

| Component | Common location | Does the default `clean` task delete it? |
|---|---|---|
| Compiled classes and processed resources | Project `build/` | Yes, if inside the cleaned build directory |
| JAR/WAR in output directory | Project `build/libs/` or configured output inside build directory | Yes, if part of that build directory |
| Test reports and test results | Project `build/reports/`, `build/test-results/` | Yes, if inside that build directory |
| Gradle project cache | Project `.gradle/` | No |
| Gradle User Home caches | Typically `~/.gradle/caches/` or `GRADLE_USER_HOME` location | No |
| Gradle Wrapper distributions | Typically inside Gradle User Home | No |
| Source code and configuration files | `src/`, build scripts, and other source files | No |
| Docker images, containers, and volumes | Docker daemon/storage | No |
| External databases or services | Separate systems | No |
| Custom outputs outside build directory | Paths chosen by build logic or scripts | No, unless the clean task is explicitly configured to handle them |

### 3.1. Gradle User Home and Dependency Cache

When Gradle downloads plugins or Maven libraries, artifacts and metadata are typically stored in Gradle User Home. On many machines, this directory is `~/.gradle`; it can be changed via the `GRADLE_USER_HOME` environment variable.

Running `clean` does not delete downloaded dependencies. This is intentional: deleting project outputs does not require re-downloading all libraries. As a result, a clean build can still use the dependency cache to save time and bandwidth.

To investigate dependency resolution issues, distinguish the clean task from operations targeting the dependency cache. For example, `--refresh-dependencies` asks Gradle to re-verify dependency states according to its resolution mechanism. This is a different option from deleting the build directory and should not be appended mechanically to every clean.

### 3.2. Gradle Project Cache and Daemon

Gradle may store project state in the `.gradle/` directory inside the project and use the Gradle Daemon to speed up runs. The `clean` task does not stop the daemon or wipe all Gradle state.

If investigating a specific issue related to the daemon or project cache, use diagnostic measures appropriate to the symptoms and Gradle documentation. Deleting all caches or stopping the daemon is not a default step for resolving every build error.

### 3.3. External Tools and Runtime Environment

A project may use Docker Compose, databases, message brokers, files downloaded from other systems, or a locally running service. Those resources do not live inside Gradle's build directory.

Running `clean` does not delete containers, volumes, database records, or external data files. This is critical when a build or test pipeline has side effects on external environments. Manage the lifecycle of those resources with tools and commands properly scoped to them.

## 4. What Does `clean build` Mean?

The phrase "clean build" is commonly used to refer to deleting old outputs and then running the build again. For example:

~~~bash
./gradlew clean build
~~~

Within a single Gradle invocation, selected tasks and their dependencies are placed into the task graph. The clean task runs before tasks that depend on it according to graph order. However, in a multi-project build, verify which clean tasks were selected and which projects are in scope.

A clean build is useful in cases such as:

- Checking whether the project can regenerate outputs from sources and configuration.
- Investigating errors potentially caused by stale outputs or build directory state.
- Verifying changes in code generation or resource processing tasks.
- Regenerating artifacts before an important verification or packaging step.
- Checking whether a CI workspace depends on unmanaged outputs.

A clean build is a useful test, yet it is not full proof that the build is reproducible across all environments. It may still use the dependency cache, build cache, installed toolchains, environment variables, or external services.

### 4.1. Clean Build Is Not Synonymous with Cold Build

At least three concepts should be distinguished:

- **Clean build:** deletes build outputs via the clean task and then runs the build.
- **Build without build cache:** disables reusing outputs from the Gradle build cache in that invocation.
- **Cold environment build:** runs in a fresh or isolated environment, with minimal local state and explicitly defined inputs.

After `clean build`, Gradle can still restore outputs from the build cache if tasks are cacheable and caching is enabled. The dependency cache can also still be used. Therefore, "having run clean" does not mean "every task re-executed from scratch" or "every dependency was re-downloaded."

When needing to check build cache reuse, compare against an invocation with `--no-build-cache`:

~~~bash
./gradlew clean build --no-build-cache
~~~

If you need to force tasks to re-run and bypass up-to-date checks, consider `--rerun-tasks`. This flag alters task execution behavior and can make builds slower; use it only when the investigation calls for it. Check task outcomes in the log to confirm what actually ran.

Do not combine all of these flags into a standard command for every situation. Each flag tests a different aspect; overusing them can alter the very build conditions you are trying to observe.

## 5. How Does `clean` Differ from Other Operations?

Several commands may seem similar yet act on different layers of state.

| Operation | Primary purpose | Typical scope |
|---|---|---|
| `clean` | Delete project build outputs | Build directory |
| `build` | Run the build lifecycle | Configured verification and assembly tasks |
| `assemble` | Produce artifacts | Packaging tasks |
| `check` | Run verification steps | Tests and wired verification tasks |
| `--no-build-cache` | Disable Gradle build cache for the invocation | How task outputs are reused |
| `--rerun-tasks` | Force tasks to re-run, bypassing up-to-date checks | Task execution decisions |
| `--refresh-dependencies` | Re-verify dependency resolution | Dependency metadata/artifact resolution |
| `gradle --stop` | Stop the Gradle Daemon | Relevant Gradle daemons |
| Deleting `.gradle/` or Gradle User Home | Delete broader Gradle state/caches | Project cache or shared cache |
| Rebuild in IDE | Depends on how the IDE integrates builds | May call Gradle tasks or use its own mechanism |

Do not use these operations interchangeably. If the issue is a stale class file in the build directory, clean may be appropriate. If the issue is a resolved dependency version, investigate dependencies. If the issue is the daemon, inspect the daemon. If the issue lies in a test database, manage the test database separately.

## 6. Limits of Clean When Diagnosing Build Errors

A clean build may make an error disappear, but that does not mean the root cause was fixed.

For example, a custom task reads a configuration file without declaring that file as an input. When the file changes, Gradle may consider the task still up-to-date and keep stale outputs. Running clean deletes the outputs; the task is forced to regenerate them and the result appears correct.

If the team merely adds clean to every build command, they may mask broken input/output declarations. Builds will repeatedly redo work, lose incremental build benefits, and still harbor the underlying task bug.

Another example is a script copying files into the build directory without associating them with any task. Clean deletes the files, but on the next run the script creates them again. Without knowing the script is the source of the files, an investigator can spend a long time hunting for the cause.

When clean makes an error vanish, continue investigating:

1. Identify which task produced the relevant files.
2. Find all actual inputs that the task reads.
3. Compare those inputs against the inputs declared to Gradle.
4. Check output paths and task dependencies.
5. Determine whether any script or external tool writes into the same directory.
6. Re-run under the same conditions to confirm the root cause is fixed.

Clean is a tool for diagnosing output state. It does not replace fixing the task contract or addressing the source of incorrect files.

## 7. Costs and Risks of Cleaning Too Frequently

Deleting outputs before every build carries several costs:

- The compiler must recompile sources instead of reusing up-to-date outputs.
- Resource processing and file generation steps must re-run.
- Test classes and dependent outputs must be regenerated.
- Packaging must recreate artifacts.
- Builds can take significantly longer in multi-module projects.
- Old reports are deleted, losing needed evidence if not yet saved.
- Files mistakenly placed in the build directory can be deleted even if they are not reproducible outputs.

The build cache can reduce some of this cost if task outputs can be restored. Nevertheless, constant cleaning still discards workspace outputs and can cause extra I/O or cache restoration overhead.

In daily development, incremental builds are usually the efficient choice. Clean should be used with a specific purpose: verifying from a clean state, investigating stale outputs, or preparing the environment as required by a pipeline.

### 7.1. Be Careful with Data That Needs to Be Kept

A build directory can contain test reports, logs, or intermediate files useful for investigation. Before running clean after a failed build, save necessary reports and logs.

If a custom task writes user-edited files into the build directory, that indicates an inappropriate output design. Clean can delete those files. Move human-managed data out of the build directory or adjust the output location according to an explicit contract.

## 8. Using Clean in Multi-Module Projects

In a multi-project build, each subproject can have its own outputs. For example:

~~~text
repository/
├── build/
├── service-a/
│   └── build/
├── service-b/
│   └── build/
└── shared-library/
    └── build/
~~~

If you only want to delete outputs of `service-a`, use the specific task path:

~~~bash
./gradlew :service-a:clean
~~~

If you want to inspect which clean tasks will be selected when running from root:

~~~bash
./gradlew clean --dry-run
~~~

Then review the task graph output to see which projects are affected. Do not assume a root command deletes only one build directory or certainly deletes every build directory without checking build configuration.

Some repositories may define custom aggregate tasks at root or have custom build logic altering task relationships. Task paths, project structure, and applied plugins dictate actual scope.

## 9. Using Clean in CI

CI typically creates a fresh workspace per job, yet not every system uses a completely fresh workspace. Some runners reuse working directories or mount caches across runs.

If a workspace is already clean and contains no stale build outputs, running clean may add little value. If a runner reuses workspaces, clean can help remove leftover project outputs before building. Even then, distinguish project build outputs from caches that CI intentionally preserves.

A good CI configuration should clearly define:

- Whether workspaces are freshly created or reused.
- Which build directories are retained across jobs.
- Where the Gradle build cache is enabled.
- How the dependency cache is shared.
- Which artifacts and reports must be uploaded after the job finishes.
- How reports are preserved when a build fails.

Do not wipe CI caches periodically simply to get a "clean" build. The dependency cache and build cache are separate optimization mechanisms; if cache correctness needs testing, design a targeted comparative run and record conditions.

## 10. A Controlled Clean Workflow

When needing to verify from a clean output state, follow this workflow.

### Step 1: Identify the Project and Outputs to Clean

Check the project path, build directory, and corresponding clean task. In a multi-project build, clarify whether only one module or multiple modules need cleaning.

### Step 2: Preserve Necessary Evidence

If the previous build failed, save logs, test reports, or diagnostic files before deleting the build directory. Do not delete outputs and only then realize failure reports are gone.

### Step 3: Check the Task Graph

Use a dry run to see which tasks are selected:

~~~bash
./gradlew :orders-service:clean --dry-run
~~~

Dry run only allows observing task selection; it does not perform deletion.

### Step 4: Run Clean and Build

~~~bash
./gradlew :orders-service:clean :orders-service:build
~~~

Use the exact task paths and lifecycle suited to the module. For a library, the artifact may be produced by `jar`; for a Spring Boot application, confirm `bootJar` executes per configuration.

### Step 5: Inspect the Results

Verify task outcomes, test reports, and artifacts. Check that the artifact was produced in this run, has the right structure, and belongs to the right project. If comparing with a prior build, store checksums and metadata from both runs.

### Step 6: Investigate If Clean Changed the Outcome

If the build only succeeded after clean, locate the task with stale outputs or undeclared inputs. Fix the root cause, then re-run an incremental build to verify the task updates properly when inputs change.

## 11. Example: Code Generation Task Missing an Input

Suppose a task generates Java files from a schema:

~~~text
src/main/schema/order.json
        |
        v
generateOrderModel
        |
        v
build/generated/sources/order/Order.java
        |
        v
compileJava
~~~

If the code generation task does not declare the schema as an input, Gradle may fail to notice when the schema changes. Then:

1. The first build generates Order.java.
2. A developer edits order.json.
3. Gradle sees no change in declared inputs and may retain the stale output.
4. The build proceeds with sources generated from the old schema.
5. Running clean wipes the build directory, forcing the generator task to re-run and produce new sources.

The result after clean may be right, but the root bug is that the task did not declare full inputs. The fix is to model the schema as a task input and the generated source files as outputs. Then Gradle can evaluate task state accurately without needing clean every time.

This example shows why clean is valuable for uncovering stale output state, while also showing why clean should not become a permanent workaround.

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Clean deletes all Gradle caches | Clean primarily deletes the project's build directory |
| Clean deletes downloaded dependencies | Dependency caches typically live in Gradle User Home and remain preserved |
| Clean guarantees every task re-runs from scratch | The build cache or other task mechanisms may still reuse outputs |
| Clean fixes build errors | Clean only deletes outputs; bugs in source, configuration, or task logic remain |
| Clean is always needed before building | Incremental builds are normal behavior; clean is needed only for specific purposes |
| Root clean certainly deletes only the root build | Task selectors and task graphs can select multiple projects; verify first |
| Any file inside a build directory is safe to delete | A project may have mistakenly placed human-managed data there |
| Clean deletes test containers or databases | External resources must be managed separately |
| Build success after clean proves a reproducible build | Inputs, environment, and result comparisons must be controlled at the required level |

## 13. Checklist Before and After Running Clean

Before running:

- [ ] Clearly identify the reason clean is needed.
- [ ] Identify the project path and task scope.
- [ ] Know the project's actual build directory.
- [ ] Check whether any data or reports need to be preserved.
- [ ] Confirm source inputs do not reside inside the build directory.
- [ ] Identify whether custom outputs outside the build directory need separate handling.

After running:

- [ ] The clean task executed on the intended project(s).
- [ ] The subsequent build recreated required outputs.
- [ ] Test and verification tasks ran or have an explainable skip status.
- [ ] The new artifact is accurately identified, without mistaking an old file elsewhere.
- [ ] If outcomes changed after clean, investigate the input/output cause rather than keeping clean as a workaround.
- [ ] Required reports and artifacts have been preserved per project policy.

## Conclusion

Gradle's `clean` task deletes build outputs within the configured build directory of a project. It is useful when outputs need regeneration, a clean state needs verification, or errors potentially tied to stale files are investigated. By default, it does not delete sources, the dependency cache, Gradle User Home, the daemon, or external resources.

Nor does clean prove every task re-executed, guarantee reproducible builds, or fix bugs in input/output declarations. When used purposefully, with verified scope and inspected task outcomes afterward, clean is a valuable tool in the build lifecycle. When used in place of fixing root causes, it merely slows down the workflow and can conceal problems that need resolution.
