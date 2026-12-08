# Controlled Cache Refresh or Clean After Identifying a Hypothesis

When a Gradle build produces unexpected results, a common reflex is deleting the cache directory or running clean. That sometimes helps, yet it can also destroy evidence, force the next build to re-download many dependencies, or mask the real bug. Before refreshing data, form a **specific hypothesis**: stale outputs in the project are wrong, dependency metadata is outdated, task outputs restored from the build cache are unsuitable, the configuration cache is incompatible, or the daemon holds unwanted state.

Gradle has multiple distinct storage layers. The **clean** command handles only project build outputs per the clean task; **--refresh-dependencies** asks Gradle to re-check dependency state; **--no-build-cache** disables using the build cache for that run; **--no-configuration-cache** disables reusing the configuration cache; **--rerun-tasks** forces tasks to re-execute. These commands are not interchangeable.

The principle of this lesson is: record the failure, select the relevant storage layer, use the smallest operation to test the hypothesis, and then compare results. Only delete a specific cache area manually when there is evidence that area is the cause and Gradle lacks a suitable refresh option.

## 1. Why Form a Hypothesis Before Cleaning or Deleting Cache?

A build failure message can stem from many causes:

- Source or resources changed, yet outputs in the build directory were not updated properly.
- Dependency version or metadata in the repository changed.
- A custom task declared missing inputs or outputs, causing Gradle to misjudge up-to-date status.
- The build cache returned unsuitable task outputs because the task declared wrong inputs.
- The configuration cache cannot be reused after changes to build logic or plugins.
- The Gradle daemon is in a broken state or holding resources.
- The Gradle Wrapper distribution or an artifact transform is corrupted.
- Repositories, credentials, proxies, certificates, or networks are having issues.

Deleting every cache at once makes results hard to interpret. If the build succeeds after wiping everything, you still do not know which storage layer actually caused the error. If the build keeps failing, you may have lost information needed for diagnosis.

A good hypothesis is testable, for example:

- "Dependency metadata in cache may be stale; try refreshing dependencies and check which version and repository get resolved."
- "Outputs in the app project may be leftover; clean only app and rebuild."
- "Task compileJava may be pulling outputs from the build cache; re-run the task with cache disabled to compare."
- "Configuration cache may be involved in the configuration failure; run once with configuration cache disabled."
- "The daemon may hold abnormal JVM state; stop the daemon and re-run the exact same command."

## 2. Distinguishing Gradle's Cache and Output Layers

There is no single cache directory for all Gradle operations. Major layers to distinguish:

| Data layer | Contents | Typical location | When to suspect |
|---|---|---|---|
| Project build output | Compiled classes, processed resources, reports, JARs, and task outputs | `build/` directory in each project | Stale outputs, leftover generated files, verifying a clean build |
| Project-local Gradle state | Internal build state within the workspace | `.gradle/` directory at project root | Investigating local build state or configuration cache |
| Dependency cache | Module metadata, repository info, and downloaded artifacts | Gradle User Home, usually under `caches/modules-2/` | Outdated dependency metadata, artifact cache issues |
| Build cache | Outputs of cacheable tasks | Local Gradle User Home or remote cache | Suspecting task outputs were restored improperly |
| Configuration cache | Saved build configuration results for reuse | Usually in `.gradle/configuration-cache/` of the build | Errors related to configuration cache or build logic |
| Wrapper distribution cache | Gradle distribution downloaded by the Wrapper | Gradle User Home, usually under `wrapper/dists/` | Incomplete download or distribution extraction error |
| Artifact transform cache | Results of transforming artifacts, e.g., instrumenting or unpacking dependencies | Gradle User Home cache | Repeated errors when transforming an artifact |
| Daemon process and logs | Background JVM process and its logs | Running processes; logs in Gradle User Home `/daemon/` | Daemon crash, communication failure, or process state |

**Gradle User Home** defaults to the `.gradle` directory in the user's home directory. It can be overridden via the `GRADLE_USER_HOME` environment variable or corresponding options. Therefore, do not guess cache locations from a default path alone; check the environment configuration of the machine running the build.

## 3. Workflow Before Performing a Refresh Operation

Before running clean or deleting caches, save information that helps reproduce the error:

1. Full Gradle command and working directory.
2. Process exit code.
3. Gradle Wrapper version and active JDK.
4. Failing task path or build phase.
5. `What went wrong` section and related exception chain.
6. Relevant dependencies, configurations, or task inputs.
7. Whether the build runs offline, uses remote cache, proxies, or private repositories.
8. Whether the error reproduces on a clean workspace or another machine.

Start with moderately detailed logs:

~~~bash
./gradlew build --stacktrace --info --console=plain
~~~

If the failure occurs only in one task, run that exact task to keep logs small:

~~~bash
./gradlew :app:compileJava --stacktrace --info --console=plain
~~~

To inspect which tasks are selected without executing actions:

~~~bash
./gradlew :app:build --dry-run --console=plain
~~~

Do not run `clean` before saving logs if you need to compare before-and-after state. When tasks produce generated files or reports useful for investigation, `clean` can delete that very data.

## 4. Choosing an Action by Hypothesis Type

The following table helps pick a properly scoped tool:

| Hypothesis | First action to try | Data affected |
|---|---|---|
| Project outputs are stale or inconsistent | Clean project or appropriate clean task | Project build outputs |
| Dependency metadata or resolution state needs re-checking | `--refresh-dependencies` | Dependency resolution state |
| Task output from build cache may be wrong | `--no-build-cache` with the specific task | Disables reading/writing build cache for that run |
| Task is skipped as up-to-date yet needs re-running to compare | `--rerun-tasks` for the relevant scope | Forces requested tasks to execute |
| Configuration cache may cause the failure | `--no-configuration-cache` | Disables reusing configuration cache for that run |
| Daemon shows abnormal signs | `--stop` then re-run | Stops daemon processes |
| Wrapper distribution shows signs of corruption | Stop Gradle, handle only that version's distribution cache | Downloaded Gradle distribution |
| Custom task gives wrong output after input change | Inspect input/output declarations and task logic | Fix root cause in build logic |

No single action in this table is a universal fix for every error. Choose the exact row matching available evidence.

## 5. Clean: Deleting Project Build Outputs

The **clean** task from the Java plugin and related plugins typically deletes the project's `build` directory. This is the right action when suspecting stale outputs or generated files in the workspace no longer reflect current sources.

Run clean for the whole build and rebuild:

~~~bash
./gradlew clean build
~~~

Clean only one specific project:

~~~bash
./gradlew :app:clean :app:build
~~~

In multi-project builds, you can invoke `clean` by project path. To clean all subprojects, use task selectors appropriate for the build structure or specify the exact project paths to clean.

Clean usually deletes:

- Compiled classes.
- Processed resources.
- JARs or archives produced by the project.
- Test reports and test results inside the build directory.
- Outputs of custom tasks placed inside the build directory.

Clean does not automatically delete:

- Dependency cache in Gradle User Home.
- Local or remote build cache.
- Gradle Wrapper distributions.
- All daemon logs.
- Configuration caches stored outside the build directory.
- Source code or project config files.

This is crucial: **a clean build does not equate to clearing every Gradle cache**. If task outputs are stored in the build cache, Gradle can still restore outputs after `clean`.

### When clean is useful

Clean makes sense when:

- An old generated file persists even after source changed.
- Task outputs were not cleaned properly after configuration changes.
- You need to verify the build recreates artifacts from current sources.
- There are signs outputs in the build directory were edited manually or modified by external tools.

### When clean cannot fix the cause

Clean does not fix:

- Wrong resolved dependency version.
- Unreachable repository.
- Expired credentials.
- Custom task declaring missing inputs.
- Remote build cache holding bad output due to a non-cache-safe task.
- Plugin incompatible with Gradle.
- Standalone configuration cache or daemon issues.

If `clean` temporarily makes the error disappear yet it returns on the next build, inspect task logic and input/output declarations instead of running `clean` endlessly.

## 6. --refresh-dependencies: Refreshing Dependency Resolution State

When suspecting Gradle is using stale dependency metadata or needing to re-check repository artifacts, you can run:

~~~bash
./gradlew build --refresh-dependencies
~~~

This option instructs Gradle to refresh dependency resolution state. Gradle re-checks metadata and artifact status according to caching rules, checksums, and repositories.

Do not assume this option always re-downloads every JAR. If an existing artifact remains valid per metadata and checksums, Gradle can keep using the cached artifact. The goal is verifying dependency state, not wiping all downloaded data.

### When to use

- A dynamic version such as `1.+` or `latest.release` may have a newer release.
- Module metadata in the repository was updated.
- A repository republished metadata or fixed an artifact.
- The build reports a missing dependency even though the repository was updated.
- You need to re-verify dependency state after changing repositories or version constraints.

### When not to use

Do not use dependency refresh to handle compile errors from missing imports, test assertion failures, or stale generated outputs. Those failures are not fixed by refreshing dependency metadata.

If a repository returns 401, 403, timeouts, or certificate errors, refreshing will keep failing until credentials, permissions, proxies, certificates, or networks are fixed.

### Combining with dependencyInsight

Before and after refreshing, inspect which module is selected:

~~~bash
./gradlew :app:dependencyInsight --dependency gson --configuration runtimeClasspath
~~~

Inspect all runtime dependencies:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

Comparing results helps verify the version, dependency path, and selection reason. Do not judge whether dependencies refreshed properly solely by a green build.

## 7. --no-build-cache: Verifying Outputs Loaded from Cache

If you suspect a task is receiving invalid outputs from the build cache, run the relevant task with the build cache disabled:

~~~bash
./gradlew :app:compileJava --no-build-cache --rerun-tasks
~~~

The **--no-build-cache** option disables using the build cache for that run. Combining with **--rerun-tasks** forces the task to execute again instead of relying on local up-to-date status.

Then compare outputs and behavior against a normal run.

If the run without cache produces correct results while the cached run produces wrong results, investigate:

- Does the task declare all its inputs?
- Is any property affecting output omitted?
- Does the task depend on timestamps, environment variables, or files outside the project?
- Does the task write non-deterministic outputs or have side effects?
- Did the task implementation or plugin change without the cache key reflecting it?

Do not wipe the entire build cache immediately. Disabling cache for one run is a lower-impact experiment. Once the hypothesis is confirmed, fix the task or cacheability configuration before deciding to purge or refresh cache entries.

## 8. --rerun-tasks: Forcing Tasks to Re-Execute

The option:

~~~bash
./gradlew build --rerun-tasks
~~~

instructs Gradle to re-run selected tasks rather than skipping them as up-to-date. This is a useful way to check whether current outputs are regenerated properly.

Distinguish:

- **clean** deletes project outputs via the clean task.
- **--rerun-tasks** forces tasks to execute again.
- **--no-build-cache** disables build cache usage for the run.
- **--refresh-dependencies** refreshes dependency resolution.

To check just one task:

~~~bash
./gradlew :app:processResources --rerun-tasks
~~~

To check the task while avoiding outputs from the build cache:

~~~bash
./gradlew :app:processResources --rerun-tasks --no-build-cache
~~~

Do not use `--rerun-tasks` for everyday builds. It forfeits incremental up-to-date checking and can slow builds down considerably.

## 9. --no-configuration-cache: Testing Configuration Cache Separately

The configuration cache stores build configuration results so Gradle can reuse them on subsequent runs. If you suspect an error relates to the configuration cache, try:

~~~bash
./gradlew build --no-configuration-cache
~~~

If the build succeeds with configuration cache disabled, investigate:

- Which plugin or build logic is not yet compatible.
- Does a task access `Project` or the Gradle model at an improper time?
- Do callbacks or closures capture unserializable state?
- Does the build script read changing data outside tracked inputs?
- Which plugin or task does the configuration cache report flag?

Disabling the cache is an isolation test, not proof you should delete the entire `.gradle` directory. Once the error is identified, prefer fixing build logic or upgrading to compatible plugins.

You can re-enable it and inspect related diagnostics:

~~~bash
./gradlew build --configuration-cache --configuration-cache-problems=warn
~~~

Depending on the Gradle version, support levels and warning display may differ. When the configuration cache cannot be reused, read Gradle's messages and reports instead of merely deleting the cache and retrying.

## 10. --stop: Handling the Daemon Without Deleting Cache

If there are signs of a hung daemon, communication error, abnormal JVM state, or background process consuming resources, stop the daemon:

~~~bash
./gradlew --stop
~~~

Then re-run the exact recorded command:

~~~bash
./gradlew build --stacktrace --info --console=plain
~~~

Stopping the daemon does not delete the dependency cache, build cache, or sources. The next run can launch a fresh daemon matching the build's JVM configuration.

If you need to compare a run without reusing a daemon:

~~~bash
./gradlew build --no-daemon
~~~

Depending on JVM configuration, Gradle may still spawn a single-use daemon to satisfy the build's JVM requirements. Therefore, `--no-daemon` is not a command to clear state or caches.

Do not stop the daemon reflexively for every dependency or compile error. Try it only when there is evidence the issue involves the daemon process or to rule out that hypothesis.

## 11. Handling the Wrapper Distribution Cache in a Controlled Way

The Gradle Wrapper downloads the distribution specified in `gradle-wrapper.properties` and stores it in Gradle User Home, usually under `wrapper/dists/`.

If logs show distribution extraction errors, missing distribution files, or an incomplete download, re-downloading that specific distribution version may be necessary.

Before deleting manually:

1. Confirm the error truly lies in the Wrapper distribution, not the build script.
2. Read `distributionUrl` and `distributionSha256Sum` if the project configures checksums.
3. Stop builds and daemons using that distribution.
4. Identify the exact distribution directory matching the failing URL/version.
5. Handle only that directory according to team procedures.
6. Re-run the Wrapper to download and install the distribution.
7. Verify the checksum if declared by the project.

Do not delete the entire `wrapper/dists` directory if only one version is broken. Doing so forces other builds to re-download distributions and can disrupt offline environments.

If the error is simply failing to download the distribution due to a proxy or network issue, deleting the cache directory will not fix connectivity. Fix the proxy, certificates, or network first.

## 12. Manual Dependency Cache Intervention: Only With Evidence

The dependency cache resides in Gradle User Home and can hold metadata/artifacts shared across many builds. Deleting all of `caches/modules-2` can force multiple projects to re-resolve and re-download dependencies.

Before manual deletion, prefer:

~~~bash
./gradlew build --refresh-dependencies
~~~

If there is still evidence a specific artifact is corrupted, identify the module, version, repository, and relevant files from logs or dependency reports. Intervene on the smallest possible scope per your organization's operational procedures.

Keep in mind:

- Do not delete cache while a build is using it.
- Do not guess paths based on a default Gradle User Home if the machine customized it.
- Do not delete shared caches on a CI runner running other jobs.
- Do not delete metadata or artifacts of unrelated modules.
- Record the exact file or directory handled so changes remain explainable.
- If the error recurs, inspect the artifact source and repository instead of repeatedly deleting.

For artifacts pulled from internal repositories, verify checksums, published contents, and access permissions. An improperly published JAR will remain broken after re-downloading.

## 13. Artifact Transform Cache and Transform Errors

Gradle can transform artifacts before placing them on a classpath or into a task—for example, instrumenting, unpacking, or converting formats. Transform results can be cached in Gradle User Home.

If an error occurs during a transform, read logs to identify:

- Input artifact and module coordinates.
- Transform action or plugin performing the transformation.
- JDK and Gradle versions.
- Transform output path.
- Whether the error repeats for the same artifact on another machine.

Refreshing dependencies or re-running the task can help separate broken input artifacts from transform bugs. Do not delete all of Gradle User Home because of one failed transform on one module.

If the transform comes from a plugin, check the plugin version and compatibility with Gradle/JDK. If the input artifact is corrupted, verify checksums or fetch the artifact from a trusted repository.

## 14. Offline Mode Is Not a Refresh

The option:

~~~bash
./gradlew build --offline
~~~

tells Gradle not to access the network to resolve dependencies. Gradle can use only metadata and artifacts already present in the appropriate cache.

Offline mode is useful when:

- Network is temporarily unavailable yet dependencies are already downloaded.
- Confirming the build can run with the current cached dependencies.
- Detecting which dependencies are missing from cache.

If new dependencies have not been downloaded yet or metadata needs refreshing, an offline build can fail. Do not combine offline mode with the goal of refreshing dependencies from repositories, as the two goals contradict each other.

A useful experiment:

1. Run the build online with `--refresh-dependencies` if suspecting metadata.
2. Confirm dependencies resolve.
3. Run offline to verify the build does not rely on network access during that flow.

Offline mode does not clear caches and does not prove cached artifacts are the newest available.

## 15. Combining Actions While Preserving Root-Cause Traceability

You can combine certain options when a hypothesis requires testing multiple layers, yet change as few variables as possible.

Example testing task outputs and build cache:

~~~bash
./gradlew :app:jar --rerun-tasks --no-build-cache
~~~

Testing dependency resolution and rebuilding the project:

~~~bash
./gradlew :app:clean :app:build --refresh-dependencies
~~~

However, the second command simultaneously cleans outputs and refreshes dependencies. If your goal is knowing which layer caused the failure, run two separate tests:

~~~bash
./gradlew :app:clean :app:build
~~~

After saving the result, try:

~~~bash
./gradlew :app:build --refresh-dependencies
~~~

Changing one condition at a time makes results easier to interpret. Only combine multiple options when you have a clear reason and want to verify a specific scenario.

## 16. Be Careful When Deleting the .gradle Directory

In a workspace, `.gradle` normally holds Gradle's internal state for that build. Gradle User Home also has a default `.gradle` directory, yet the two locations have different scopes.

- **Project-local `.gradle/`** belongs to a single build workspace.
- **Gradle User Home `/.gradle/`** is user-level storage that can be shared by many projects.

Do not confuse the two locations or delete a directory just because the names look alike.

If you suspect the project-local configuration cache has an issue, try `--no-configuration-cache` first. If manual deletion is necessary, verify the exact project root and exact cache subdirectory after stopping related builds.

Do not delete project-local `.gradle` arbitrarily if the team uses it to preserve investigation state or while builds are active. Likewise, do not delete Gradle User Home `/.gradle` to fix an error occurring in only one task of one project.

## 17. Examples of Hypothesis-Driven Diagnosis

### Scenario A: Old generated files still appear in the JAR

Hypothesis: stale outputs in the project were not cleaned, or the generate task does not update removed files.

Test step:

~~~bash
./gradlew :app:clean :app:jar
~~~

If the artifact after clean is correct yet the next incremental build contains stale files again, the issue may lie in a custom task: the task does not handle removed inputs or outputs are misdeclared. Fix the task instead of relying on `clean` every time.

### Scenario B: Dependency version is not as expected

Hypothesis: a dynamic version or metadata in the repository changed.

Check the dependency path:

~~~bash
./gradlew :app:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Then request a refresh:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --refresh-dependencies
~~~

Compare selected versions and reasons. If the repository returns auth errors or missing artifacts, fix repositories/credentials rather than deleting caches.

### Scenario C: Task restores wrong output

Hypothesis: the build cache holds unsuitable output or the task does not declare full inputs.

Try:

~~~bash
./gradlew :app:compileJava --rerun-tasks --no-build-cache
~~~

If outputs are right without cache, inspect input/output annotations, task implementation, and environment data affecting output. Fix the root cause before re-enabling cache.

### Scenario D: Build fails when reusing configuration cache

Hypothesis: a plugin or build logic is not yet compatible with configuration cache.

Try:

~~~bash
./gradlew build --no-configuration-cache --stacktrace
~~~

If it succeeds, inspect the configuration cache report and Gradle messages to identify the relevant plugin/task. Disabling cache is only an isolation step.

### Scenario E: Gradle daemon is unresponsive

Hypothesis: the daemon process hung or hit a communication failure.

Try:

~~~bash
./gradlew --stop
./gradlew build --stacktrace --info
~~~

If the error persists, check daemon logs, JDK, memory, and worker processes. Stopping the daemon does not delete the dependency cache.

## 18. Matrix for Selecting Actions by Error Symptom

| Observed symptom | Check first | Controlled experiment |
|---|---|---|
| Old classes or resources remain in output | Task outputs and project build directory | Clean the relevant project/task and rebuild |
| Wrong dependency version | Dependency graph, constraints, repository metadata | `dependencyInsight` then `--refresh-dependencies` |
| Artifact download fails checksum or abnormal metadata | Repository, artifact, and dependency cache | Refresh; verify artifact/checksum; handle only the specific module cache if needed |
| Task appears to reuse wrong cached output | Task inputs/outputs and cacheability | `--rerun-tasks --no-build-cache` |
| Build fails only when using configuration cache | Plugins and configuration cache report | `--no-configuration-cache` |
| Daemon crashes or is unresponsive | Daemon log, JDK, JVM arguments | `--stop` then re-run |
| Wrapper fails to start or distribution corrupted | `gradle-wrapper.properties` and exact version's distribution cache | Stop build, handle the specific distribution, and re-download |
| Dependency missing when offline | Dependency cache and repositories | Run online to download/resolve, then test offline |
| Custom task fails to update output when file deleted | InputChanges and output mapping | Fix `REMOVED` handling; use `clean` only to confirm temporarily |

## 19. Actions to Avoid

- Deleting the entire Gradle User Home to fix a small error in one project.
- Deleting `caches/modules-2` without identifying the dependency or trying refresh.
- Running `clean` repeatedly instead of fixing tasks declaring missing inputs/outputs.
- Using `--refresh-dependencies` to fix compiler errors or test assertions.
- Using `--rerun-tasks` for everyday development builds.
- Deleting the remote build cache without assessing impact on other teams or CI jobs.
- Deleting configuration cache while a build is actively using it.
- Deleting Wrapper distributions when the real issue is a proxy or certificate.
- Running multiple refresh actions simultaneously and then not knowing which change fixed the bug.
- Deleting logs or reports before saving needed diagnostic evidence.

Broad cache deletion can slow down subsequent builds, force CI jobs to re-download dependencies, and disrupt builds sharing the same Gradle User Home. With remote caches, cache mutations can also affect many other machines.

## 20. Controlled Cache Refresh or Clean Workflow

A practical workflow:

**Step 1: Reproduce the error**

Re-run the original command with the same JDK, Gradle Wrapper, working directory, and environment. Save exit code and logs.

**Step 2: Classify the failing phase**

Determine whether the failure occurred at wrapper startup, settings/plugin resolution, dependency resolution, task execution, tests, or runtime.

**Step 3: Write the hypothesis**

Clearly note the suspected data layer and evidence. For example: "Task processResources retains stale output because source files were deleted."

**Step 4: Pick the smallest experiment**

Choose `clean`, refresh dependencies, rerun tasks, disable build cache, disable configuration cache, or stop daemon per the hypothesis.

**Step 5: Change one factor**

Avoid combining clean, refresh, cache deletion, and dependency edits at once unless necessary. Preserve before-and-after logs.

**Step 6: Compare results**

Check exit code, task outcomes, dependency versions, output contents, and new exceptions. Determine whether the hypothesis was supported or refuted.

**Step 7: Fix the root cause**

For example: declare missing inputs, fix repository credentials, update plugins, fix incremental tasks, or adjust dependency constraints.

**Step 8: Re-run the normal build**

After fixing, run the standard build command to verify incremental execution works. Then run a clean build when needed to verify producing artifacts from a clean state.

**Step 9: Verify on CI**

Use an environment and command equivalent to the pipeline. If remote caching is used, test both cache-enabled and cache-disabled verification runs when appropriate.

**Step 10: Record actions taken**

Log the command, specific directory or cache handled, before/after results, and reasoning. This prevents repeating unnecessary broad wipes next time.

## 21. Key Principles to Remember

- Form a hypothesis and save logs before running `clean` or refreshing caches.
- **clean** deletes project build outputs; it does not wipe all of Gradle User Home.
- **--refresh-dependencies** refreshes dependency resolution state; it does not guarantee re-downloading every artifact.
- **--no-build-cache** disables build cache usage for that run; use it to test whether task outputs involve caching.
- **--rerun-tasks** forces task re-execution; it does not replace declaring proper inputs/outputs.
- **--no-configuration-cache** helps isolate configuration cache issues.
- **--stop** stops daemons without deleting dependency or build caches.
- Dependency cache, build cache, configuration cache, Wrapper distribution cache, and project build output are separate layers.
- If a custom task produces wrong output, fix task logic and inputs/outputs rather than repeating `clean`.
- If dependencies fail, verify repositories, credentials, versions, and metadata before deleting caches.
- Only manually remove the smallest identified cache area; stop related builds and avoid impacting shared Gradle User Homes.
- Re-verify incremental builds, clean builds, and CI after handling.

Cache refreshes and `clean` are diagnostic tools with distinct scopes. By identifying the right data layer and running a controlled experiment, you can verify hypotheses without destroying diagnostic evidence or triggering unnecessary re-downloads. Ultimately, the goal is fixing the root cause so builds remain stable in both incremental runs and clean-state builds.
