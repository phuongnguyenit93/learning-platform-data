# Cache invalidation, corrupted caches, and when to refresh

Incremental builds save time by skipping work that need not rerun or reusing previously generated results. Yet caching helps only when the build tool accurately determines which data changed and which results remain valid. When a cache is stale, corrupted, or created from an incomplete input/output contract, builds can use wrong results, fail with confusing errors, or behave differently between developer machines and CI.

When encountering cache-related issues, first identify **which cache layer is involved**. Build tools may keep task state, task results, downloaded dependencies, repository metadata, compiler state, or distributions of the build tool itself. These layers have different refresh mechanisms. Deleting all caches wastes download time and fails to fix root causes if a task omits an input declaration or a dependency was published improperly.

## 1. Common cache types and states

In a Java project using Maven or Gradle, the word "cache" can refer to several distinct mechanisms.

| Storage layer | Contents | Examples | Common issues |
|---|---|---|---|
| Task up-to-date state | Input/output comparison for tasks in the current build | Gradle marking a task UP-TO-DATE | Missing output or undeclared input |
| Build cache | Reusable task results | Gradle local/remote build cache | Wrong cache key, stale cached output, or corrupted entry |
| Dependency cache | Resolved dependency artifacts and metadata | JARs downloaded from Maven Central or internal repositories | Stale artifact, unrefreshed metadata, truncated download |
| Maven local repository | Artifacts downloaded or installed via install | The .m2/repository directory | Stale snapshot, bad local file, or misinstalled artifact |
| Gradle dependency metadata cache | Module info, versions, and resolution results | Gradle user home caches | Dynamic versions or changing modules not yet rechecked |
| Wrapper distribution cache | Maven/Gradle distributions downloaded by the wrapper | Gradle wrapper distributions | Incomplete download or incompatible version |
| Daemon/process state | Running build process state | Gradle daemon | Process holding old state or unexpected environment |

Not all items above are caches in the same sense. For example, Gradle marks tasks UP-TO-DATE based on outputs in the workspace; the build cache can restore outputs from another build; the dependency cache stores libraries for resolution; and the daemon is a long-lived process. Diagnostics must separate them.

## 2. Distinguishing cache invalidation, stale caches, and corrupted caches

These three states exhibit different symptoms.

### 2.1. Valid cache invalidation

A cache is invalidated when an input affecting results changes or outputs no longer exist. The build tool detects that old results cannot be reused and reruns the task or re-resolves dependencies.

Examples:

- Editing a Java file.
- Changing an input resource.
- Changing compiler options.
- Changing dependency versions.
- Changing a configuration parameter declared as an input.
- Deleting a task's output file.
- Changing a task's implementation or classpath.

This is desired behavior. There is no need to delete caches simply because the build tool decides to rerun a task.

### 2.2. Stale caches

A stale cache occurs when data changed elsewhere yet the build tool does not know or has not rechecked. Examples:

- A SNAPSHOT was republished under the same coordinates.
- A dynamic version like 1.+ gained a newer version yet metadata was not refreshed.
- A config file read by a task was not declared as an input.
- A repository updated an artifact yet the machine still uses cached metadata under its update policy.
- An internal dependency was overwritten under the same release version.

A stale cache is not necessarily corrupted at the file level. It can contain completely readable data that no longer reflects the state the user expects.

### 2.3. Corrupted caches

A cache is corrupted when stored data is unreadable or fails to match expected formats/values. Causes can include:

- A process terminated mid-write.
- A full disk or I/O errors.
- Truncated file downloads.
- Multiple processes operating on a shared location without support.
- Security software or file-sync tools interfering.
- A remote cache storing wrong contents.
- An artifact replaced such that metadata/checksums no longer match.

Symptoms can include ZIP/JAR extraction errors, checksum mismatches, metadata parse errors, file read errors, or builds failing only on one specific machine.

### 2.4. Quick identification table

| Symptom | Likely cause | First check |
|---|---|---|
| Task reruns after editing source | Valid cache/task state invalidation | Check changed inputs |
| Task reports UP-TO-DATE even though expected output changed | Undeclared input or broken task model | Check task inputs/outputs |
| Task reports FROM-CACHE yet output is wrong | Cache key missing an input or bad cache entry | Disable build cache once and check task declarations |
| Only one dependency resolves to an old version | Dependency metadata/artifact cache | Check coordinates, version, repository, and refresh policy |
| Downloaded JAR cannot be opened | Artifact download cache or repository artifact is damaged | Verify checksum and re-download the right artifact |
| Offline build fails | Dependency not yet in cache | Check offline mode and required dependencies |
| Build fails on one machine, passes on another | Differing local cache, JDK, daemon, or environment | Compare wrapper, JDK, logs, and cache layers |

## 3. When should a cache be invalidated?

Caching is safe only when the build tool can verify old results came from the same inputs. A task should rerun whenever any data affecting outputs changes.

### 3.1. Input file changes

If a task reads schema files, templates, or resources, editing those files must cause the task to rerun. In Gradle, files must be declared with appropriate input file properties or file collections.

Conceptual example:

~~~kotlin
abstract class GenerateClient : DefaultTask() {
    @get:InputFile
    abstract val schemaFile: RegularFileProperty

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty
}
~~~

When contents or path-sensitivity properties of the schema change, Gradle can recompute task state/cache keys.

### 3.2. Property or option changes

Compiler version, target release, locale, package name, feature toggle flags, or generator arguments can all affect outputs. They must be declared as inputs if the task depends on them.

### 3.3. Implementation or classpath changes

Changing task code, plugin implementations, or classpaths used to run the task can alter results. Gradle incorporates task implementation/classpath into up-to-date checks and cache keys depending on the task type.

### 3.4. Outputs deleted or modified

If output files no longer exist, the task needs to rerun. If outputs are manually modified, Gradle can detect outputs no longer match prior state and rerun. However, never directly edit files owned by a task.

### 3.5. Dependency graph changes

If versions or transitive dependencies change, compile/runtime classpaths can change and tasks depending on those classpaths must re-execute. For dynamic versions or snapshots, understand when the build tool checks repositories for updated metadata.

## 4. Wrong cache hits caused by incomplete input declarations

This is a primary cause of stale results in custom tasks. The build tool can compute cache keys only from inputs the task describes.

Example of a bad task:

~~~kotlin
tasks.register("generateBuildInfo") {
    doLast {
        val environmentName = System.getenv("DEPLOY_ENV") ?: "local"
        file("build/generated/environment.txt").writeText(environmentName)
    }
}
~~~

The task reads the DEPLOY_ENV environment variable without declaring it as an input. If the value changes from staging to production, the build tool may not detect the change and retain old outputs.

A better task type models this value explicitly:

~~~kotlin
abstract class GenerateBuildInfo : DefaultTask() {
    @get:Input
    abstract val environmentName: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText(environmentName.get())
    }
}
~~~

Then supply the value through explicit build configuration. For values sourced from environment variables, read them at the configuration boundary and pass them into properties; avoid letting task actions read out-of-contract state.

Likewise, if a task reads files outside the project, system properties, current time, network data, or generator versions without declaring them, caches can return results that are no longer valid.

## 5. Gradle: UP-TO-DATE tasks and the build cache

Gradle has at least two mechanisms that are commonly confused:

1. **Up-to-date checking:** checks whether outputs in the current workspace remain valid relative to inputs.
2. **Build cache:** if a task needs to run yet has a matching cache key, Gradle can fetch stored outputs from local or remote build caches.

Common statuses:

| Status | Meaning |
|---|---|
| SUCCESS | Task executed successfully |
| UP-TO-DATE | Inputs/outputs did not change compared to the previous workspace run |
| FROM-CACHE | Outputs were restored from the build cache |
| NO-SOURCE | No matching sources/inputs to process |
| SKIPPED | Task was skipped due to a condition or configuration |
| FAILED | Task executed and encountered an error |

An UP-TO-DATE task does not mean outputs came from a remote cache. A FROM-CACHE task indicates Gradle found a matching cached result and restored outputs.

### 5.1. Enabling or disabling the build cache

The build cache can be enabled via command line:

~~~bash
./gradlew build --build-cache
~~~

Or configured in gradle.properties:

~~~properties
org.gradle.caching=true
~~~

Disable caching for a single run:

~~~bash
./gradlew build --no-build-cache
~~~

Disabling the cache does not delete the dependency cache. It tells the build not to use the build cache to restore task results. Workspace up-to-date checking remains a separate mechanism; if you need to force tasks to execute, consider adding --rerun-tasks.

### 5.2. Forcing tasks to rerun

~~~bash
./gradlew build --rerun-tasks --no-build-cache
~~~

This command is useful for diagnosing when suspecting stale task outputs or the build cache returning wrong results. --rerun-tasks bypasses up-to-date checks; --no-build-cache prevents restoring task outputs from the build cache in that run.

Do not use these two flags for everyday builds because they forfeit incremental/cache benefits. They are diagnostic tools for comparing behavior.

### 5.3. Does clean delete the build cache?

~~~bash
./gradlew clean build
~~~

The clean task deletes project build outputs, typically the build directory. It does not delete the entire Gradle build cache or dependency cache in Gradle user home. After clean, tasks may:

- re-execute from scratch;
- restore outputs from the build cache if caching is enabled and matching entries exist.

Therefore, a clean build does not necessarily mean every task re-executed. If you want to test execution without task caching, run:

~~~bash
./gradlew clean build --no-build-cache
~~~

If you need to force every task to execute, add --rerun-tasks. Use the minimal intervention needed to test a specific hypothesis.

## 6. Gradle: refreshing the dependency cache

The dependency cache holds downloaded artifacts and resolution metadata. When suspecting stale dependencies or metadata, Gradle provides --refresh-dependencies.

~~~bash
./gradlew build --refresh-dependencies
~~~

This option asks Gradle to refresh dependency resolution state and check repositories according to Gradle's mechanisms. It does not simply wipe the whole cache and re-download every file. If artifacts are determined unchanged, Gradle can reuse cached content.

### 6.1. When should it be used?

- Dynamic versions such as 1.+ need rechecking.
- Changing modules or SNAPSHOTs may have been republished.
- Repository metadata may have updated.
- A dependency was just published yet the machine has not resolved the new version.
- Suspecting dependency cache metadata does not reflect repository state.

### 6.2. When will it not solve the issue?

--refresh-dependencies does not fix:

- Wrong dependency coordinates.
- Wrong or unreachable repository URLs.
- Missing or expired credentials.
- Unpublished artifacts.
- Immutable release versions pointing to wrong content on a repository.
- Custom tasks missing input declarations.
- Task outputs generated wrongly due to implementation bugs.

If a release version was overwritten under the same coordinates, fix repository and versioning policies. Do not rely on refreshing to turn a mutable release into a trustworthy dependency.

### 6.3. Inspecting which dependencies were selected

List dependencies of the runtime classpath:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect why a version was chosen:

~~~bash
./gradlew dependencyInsight --dependency catalog-core --configuration runtimeClasspath
~~~

These two commands help distinguish which version the build tool resolved from the version the build author expected.

## 7. Gradle: offline mode and missing cache data

Gradle can run offline:

~~~bash
./gradlew build --offline
~~~

In this mode, Gradle makes no network calls to download dependencies. Builds succeed only if required artifacts/metadata are already in cache and resolvable from local state.

If an offline build reports missing dependencies, that does not necessarily mean the cache is corrupted. The dependency may never have been downloaded on that machine or a new configuration may not yet have been resolved.

When new dependencies must be downloaded, rerun online and check repositories/credentials. Do not use offline mode to check whether a newly published artifact exists.

## 8. Gradle: remote build cache

A remote build cache lets multiple workspaces or CI runners share outputs of tasks with matching cache keys. It can save substantial time in large builds, provided cache keys are complete and cache servers are trustworthy.

A remote cache configuration can be placed in settings.gradle.kts:

~~~kotlin
buildCache {
    local {
        isEnabled = true
    }
    remote<HttpBuildCache> {
        url = uri("https://build-cache.example.com/cache/")
        isEnabled = true
        isPush = false
    }
}
~~~

The example illustrates an endpoint; credentials and access permissions must follow real infrastructure. Typically trusted CI has cache write permission while developers or check jobs are read-only. This split reduces the risk of an untrusted build writing wrong outputs into a shared cache.

### 8.1. Cache keys must represent all inputs

If a task produces a JAR based on:

- source files;
- resource files;
- compiler arguments;
- JDK/compiler;
- dependency classpath;
- project version;
- build-time properties;

all factors affecting the result must be accounted for in task inputs or toolchain/plugin configuration.

If DEPLOY_ENV changes the output without being in the cache key, a runner may pull outputs built for a different environment.

### 8.2. A remote cache is not the source of truth for dependencies

The build cache stores task outputs. Dependency repositories store dependency artifacts by coordinates/versions. The two systems serve different purposes.

Disabling the build cache does not refresh dependencies. Refreshing dependencies does not clear task output caches. When diagnosing, pick the right flag for the right layer.

### 8.3. Cache poisoning and write permissions

A remote cache can serve outputs to many builds. If an untrusted job has write access, it can inject wrong outputs into the shared cache. You should:

- restrict cache write permissions to trusted builders;
- partition caches by trust boundary if needed;
- avoid caching outputs containing secrets;
- protect endpoints and credentials;
- record cache sources in logs when investigating anomalies.

Do not use a remote cache as long-term storage for release artifacts or a substitute for package repositories.

## 9. Maven: local repository and dependency caching

Maven typically stores downloaded artifacts and artifacts installed via the install goal in its local repository, defaulting to:

~~~text
~/.m2/repository
~~~

On Windows, the corresponding directory usually sits under the user profile at .m2/repository. Location can be changed via Maven configuration.

The local repository serves two related roles:

- storing dependencies/plugins downloaded from remote repositories for reuse;
- storing project artifacts installed via mvn install.

It is not a team-wide shared remote repository. An artifact existing only on a developer's machine may not exist on CI.

### 9.1. Maven update policy

Maven controls when repositories are checked for updates via update policies. For snapshots, policies can be:

- always;
- daily;
- interval:X;
- never.

The default policy typically checks snapshots on a daily interval. Consequently, newly published snapshots may not be downloaded immediately on the next build if metadata still lies within the cache window.

Release versions are expected to be immutable. If an already-published release version has its contents replaced, that is a repository/versioning issue, and refreshing should not be treated as a long-term solution.

### 9.2. Forcing Maven to check for new snapshots

~~~bash
./mvnw -U verify
~~~

The -U option forces Maven to check for missing releases and updated snapshots on remote repositories. It is useful when fresh snapshots or refreshed metadata are needed under repository policies.

It does not mean Maven re-downloads every release dependency on every run. If release coordinates are already resolved and artifacts are treated as immutable, Maven can still use the local repository.

### 9.3. Maven offline mode

~~~bash
./mvnw -o verify
~~~

Offline mode prevents Maven from contacting remote repositories. Builds succeed only if all required plugins and dependencies already exist in the local repository.

If an offline build fails due to unresolved artifacts, run online and check repositories. Do not delete the local repository when the goal is simply downloading one missing dependency.

## 10. Maven: selectively refreshing or deleting local artifacts

When suspecting a specific artifact in the local repository is corrupted, target that exact artifact rather than deleting all of .m2.

### 10.1. Using the Maven Dependency Plugin

You can use the purge-local-repository goal of the Maven Dependency Plugin to remove selected dependencies from the local repository and re-resolve them:

~~~bash
./mvnw dependency:purge-local-repository -DmanualInclude=com.example:catalog-core -DreResolve=true
~~~

Depending on the plugin version and configured parameters, you may need to specify the plugin version or explicit purge scope. Check the goal's help if needed:

~~~bash
./mvnw dependency:help -Ddetail=true -Dgoal=purge-local-repository
~~~

Do not purge all dependencies if only one artifact is defective. Deleting many dependencies forces subsequent builds to re-download large amounts of data.

### 10.2. Deleting a specific version directory once identified

Another approach is stopping running builds and deleting just the version directory of the corrupted artifact in the local repository, then running Maven online to re-download it.

Before deleting:

1. verify exact groupId/artifactId/version;
2. inspect the corresponding path in the local repository;
3. ensure no other builds are currently accessing the files;
4. delete only the affected version directory;
5. rerun the resolve/build command and watch artifact download logs.

Do not delete the entire .m2/repository directory as a knee-jerk reaction. It holds dependencies, plugins, and metadata that can take a long time to re-download.

### 10.3. Maven clean does not delete the local repository

~~~bash
./mvnw clean
~~~

The clean goal deletes project outputs, usually target. It does not delete dependencies downloaded into the local repository. If the issue is a stale dependency JAR, clean will not refresh that JAR.

## 11. Snapshots and changing dependencies require dedicated policies

Snapshots are designed for development and can be updated under the same SNAPSHOT-suffixed version. Therefore, metadata caching and update policies directly govern when users see new builds.

### 11.1. Maven SNAPSHOTs

Example:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>catalog-core</artifactId>
    <version>1.5.0-SNAPSHOT</version>
</dependency>
~~~

When needing the newest snapshot:

~~~bash
./mvnw -U verify
~~~

If stale content is still received, check:

- was the snapshot actually published successfully?
- which repository is the project resolving from?
- does the repository allow snapshots?
- does the update policy allow rechecking?
- is local metadata still cached within the policy window?
- is a mirror or repository manager proxying to a different endpoint?

### 11.2. Gradle changing modules

Gradle can mark snapshot/changing dependencies:

~~~kotlin
dependencies {
    implementation("com.example:catalog-core:1.5.0-SNAPSHOT") {
        isChanging = true
    }
}
~~~

You can configure how long changing modules are cached:

~~~kotlin
configurations.all {
    resolutionStrategy.cacheChangingModulesFor(0, "seconds")
}
~~~

Setting zero seconds helps in certain development workflows requiring frequent rechecking, though it increases repository traffic and can slow builds down. Do not apply it globally across every environment without consideration.

### 11.3. Do not use snapshots as a release contract

Snapshots fit integrating unreleased changes. Release builds should use explicit, immutable, verifiable versions. If a consumer must test a new snapshot, record the version, repository, and resolution time so others can reproduce it.

## 12. Distinguishing dependency refresh from task reruns

The commands below affect different layers:

| Command | Primary effect | What it does not do |
|---|---|---|
| Gradle clean | Deletes project build outputs | Does not delete the entire dependency cache |
| Gradle --rerun-tasks | Bypasses up-to-date checks and forces tasks to execute | Does not automatically refresh dependency metadata |
| Gradle --no-build-cache | Disables restoring task outputs from the build cache | Does not delete the dependency cache |
| Gradle --refresh-dependencies | Refreshes dependency resolution / rechecks repositories | Does not fix tasks missing input declarations |
| Gradle --offline | Disables network access | Does not download new dependencies |
| Maven clean | Deletes project target/outputs | Does not delete the local repository |
| Maven -U | Checks for missing releases and updated snapshots on remotes | Does not delete the entire local repository |
| Maven -o | Runs offline | Does not download new artifacts |
| Maven purge-local-repository | Deletes local dependencies within configured goal scope | Does not fix bad repositories or POMs |

Never use one refresh command for every kind of problem. Identify whether task outputs or dependency artifacts are stale.

## 13. Layer-by-layer diagnostic workflow

When a build yields stale results or reports cache-related errors, follow this procedure.

### Step 1: Record the symptoms

Record:

- exact build command;
- failing task/phase;
- task statuses such as UP-TO-DATE, FROM-CACHE, or FAILED;
- relevant dependency coordinates/versions;
- environment, wrapper, and JDK;
- whether the build succeeds on another machine or CI.

Do not delete caches before gathering information. Deleting upfront destroys evidence of the initial state.

### Step 2: Identify the cache layer

Ask:

- Are workspace task outputs stale?
- Does Gradle report FROM-CACHE or UP-TO-DATE?
- Which dependency version resolved?
- Are downloaded artifacts readable with matching checksums?
- Is only one machine failing or all environments?
- Does the error occur in offline mode?

### Step 3: Inspect inputs and the dependency graph

In Gradle, inspect dependency reports and task logs. In Maven, inspect the dependency tree, effective POM, and repository logs. Check selected versions, repository URLs, and scopes/configurations.

If a custom task uses undeclared inputs, fix the task contract before refreshing caches. Otherwise, the next cache entry can still return wrong results.

### Step 4: Bypass exactly one layer at a time

Examples:

- suspecting task output cache: run Gradle with --rerun-tasks --no-build-cache;
- suspecting dependency metadata: run Gradle with --refresh-dependencies;
- suspecting Maven snapshot: run Maven with -U;
- suspecting corrupted local artifact: purge exact coordinates/version or delete exact version directory after verification;
- suspecting stale workspace outputs: run clean then rebuild.

Change one factor at a time so you know which action altered the result.

### Step 5: Compare results

If the build succeeds after bypassing cache:

- check whether the new artifact differs in content;
- identify which cache layer had an impact;
- investigate why the build tool thought old results remained valid;
- look for omitted inputs or unrefreshed repository metadata.

If the build still fails, the root cause may not be caching. Check source code, configuration, dependencies, permissions, repositories, or plugins.

### Step 6: Fix the root cause

Examples:

- fully declare input properties/files;
- use immutable dependency versions;
- fix repository URLs or credentials;
- fix plugin configuration;
- eliminate two tasks writing to the same output;
- fix improperly published artifacts;
- upgrade a plugin if a caching bug in that version was confirmed.

### Step 7: Re-verify in a clean workspace

Run the build from a clean state, observe task states, and verify output artifacts are accurate. If reproducibility is required, build independently in another workspace and compare checksums.

## 14. Practical scenarios

### 14.1. Gradle task reports UP-TO-DATE yet output needs to change

Likely cause: the task reads an environment variable or external file without declaring it as an input.

Resolution:

1. run --rerun-tasks to confirm the task action generates new output;
2. check whether the output differs from the old result;
3. promote that variable/file into a task input;
4. rerun normally to verify Gradle detects changes.

Merely passing --rerun-tasks every time leaves the broken input declaration in place.

### 14.2. Gradle task reports FROM-CACHE yet result is wrong

Likely causes:

- cache key misses an input;
- task implementation is non-deterministic;
- remote cache was written by an untrusted builder;
- another task overwrote outputs after restoration.

Resolution:

1. run once with --rerun-tasks --no-build-cache;
2. compare outputs;
3. inspect task annotations and inputs/outputs;
4. check remote cache permissions and build logs;
5. fix the task/cache policy before re-enabling.

Do not merely delete the local cache if the remote cache still holds the bad entry and keeps serving it.

### 14.3. Gradle resolves an old SNAPSHOT

Likely cause: changing module metadata is cached within a time window.

Resolution:

1. confirm the new snapshot was published;
2. confirm the right repository is configured;
3. mark the dependency changing if appropriate;
4. run --refresh-dependencies;
5. check runtime/compile dependency insight to confirm the selected version/metadata.

### 14.4. Maven still uses an old SNAPSHOT

Likely cause: update policy interval has not elapsed or a repository is serving stale metadata.

Resolution:

1. confirm the snapshot was published;
2. check snapshot repositories and mirrors;
3. run ./mvnw -U verify;
4. inspect resolution logs and metadata in the local repository;
5. purge only the specific coordinates if a local entry is confirmed defective.

### 14.5. Build fails extracting a dependency JAR

Likely cause: truncated download or corrupted cache entry; possibly the artifact on the remote repository was published broken.

Resolution:

1. record coordinates and version;
2. verify checksum against a trusted source if available;
3. inspect the artifact on the remote repository;
4. refresh or purge just the local artifact;
5. re-download and test opening the JAR;
6. if the remote file is also broken, request publishing a fix under a new version per repository policy.

### 14.6. Only CI fails while developer machines pass

Do not immediately conclude CI's cache is corrupted. Compare:

- JDK/toolchain and wrapper;
- environment variables;
- repositories/mirrors and credentials;
- whether remote caching is enabled;
- task states and cache hits;
- filesystem, permissions, and OS;
- dependency lock/verification state.

If the build fails only when using the remote cache, rerun the job with --no-build-cache and compare. If it still fails, the cause may lie in the CI environment or dependencies rather than the build cache.

## 15. When should caches be refreshed?

Refresh when you have a specific hypothesis and target the appropriate data layer.

| Situation | Appropriate action |
|---|---|
| Source changes and task reruns | No refresh needed; this is normal invalidation |
| Task output looks stale despite changed inputs | Check input declarations; temporarily bypass up-to-date/build cache |
| Gradle build cache returns wrong outputs | Bypass cache, check key/task and remote cache producer |
| Gradle needs to recheck snapshot/dynamic dependency versions | --refresh-dependencies |
| Maven needs to update snapshots | -U |
| Maven/Gradle offline build reports missing dependency | Run online and resolve required dependencies |
| A local JAR is corrupted | Delete/purge exact artifact version and re-download |
| Maven target outputs are stale | mvn clean |
| Gradle build outputs are stale | gradle clean |
| Daemon holds abnormal state | Try stopping the daemon and rerunning |
| Repository serves bad artifact | Fix/republish under a new version; local refresh is insufficient |

Do not refresh caches simply because a build is slow or tasks are marked UP-TO-DATE. Cache hits and incremental skips are desired behaviors when inputs/outputs are valid.

## 16. When should you not delete all caches?

Deleting all caches can force the next build to re-download hundreds or thousands of dependencies, plugins, and distributions. It can also obscure root causes without fixing configuration.

Avoid wiping all of:

- Gradle user home caches;
- Maven local repository;
- shared remote build caches;
- wrapper distribution caches;
- caches for every project on the machine.

Consider broad deletion only when:

- widespread cache store corruption has been confirmed;
- read/write failures affect many entries;
- the tool or vendor explicitly instructs doing so for a known issue;
- data can be re-downloaded and time/network costs are acceptable;
- build processes using the cache have been stopped.

Even when deletion is needed, scope it to the specific project, module, version, or cache store. Never delete a shared remote cache simply because one workspace has a problem.

## 17. Daemon and wrapper are not the dependency cache

### 17.1. Gradle daemon

The Gradle daemon is a long-lived process that reduces build startup costs. It holds process state and may use its own JVM/environment. When suspecting the daemon holds abnormal state, stop it:

~~~bash
./gradlew --stop
~~~

Then rerun the build. This command stops matching Gradle daemons; it does not delete the dependency cache or build cache.

If errors persist after stopping the daemon, check tasks, dependencies, and environment rather than repeatedly stopping the daemon.

### 17.2. Wrapper distribution

The Maven/Gradle Wrapper downloads build tool distributions into a dedicated cache. If a download is corrupted or the wrong version is configured, the wrapper may fail to start. This is a wrapper distribution issue, not an application dependency JAR issue.

Check wrapper configuration, distribution URL, configured checksums, and network access. Refresh only the specific distribution once confirmed defective.

### 17.3. Gradle daemon JVM and toolchain JVM

The JDK running the Gradle daemon can differ from the toolchain JDK used to compile. When comparing builds, record both. Changing JAVA_HOME can affect a new daemon without necessarily changing a toolchain explicitly declared in the build.

## 18. Caching and security

Caches can contain internal artifacts, generated files, metadata, or task results. When using a remote cache, treat it as part of build infrastructure with access controls and trust boundaries.

Principles:

- only trusted builders may write to shared caches;
- separate read/write permissions by team and pipeline;
- do not cache outputs containing secrets or sensitive data;
- protect endpoints, tokens, and transport;
- do not treat caches as official release artifact storage;
- inspect cache sources when outputs look anomalous;
- preserve provenance to trace which build produced an output.

If resource filtering embeds credentials into an output, a remote build cache can store that very file. Strip secrets from artifacts/build outputs rather than relying solely on restricting cache readers.

## 19. Refresh command matrix for Maven and Gradle

| Goal | Gradle | Maven |
|---|---|---|
| Delete project outputs | ./gradlew clean | ./mvnw clean |
| Force tasks to rerun | ./gradlew build --rerun-tasks | No general flag equivalent across all plugins; use clean or invoke specific goals |
| Disable build cache | ./gradlew build --no-build-cache | Maven core has no built-in equivalent task output build cache by default |
| Refresh dependency resolution | ./gradlew build --refresh-dependencies | ./mvnw -U verify, especially for snapshots/metadata |
| Run offline | ./gradlew build --offline | ./mvnw -o verify |
| View dependency graph | ./gradlew dependencies --configuration runtimeClasspath | ./mvnw dependency:tree |
| View version selection reason | ./gradlew dependencyInsight ... | dependency:tree, effective POM, and relevant dependency plugins |
| Stop daemon | ./gradlew --stop | Maven typically has no default daemon in standard wrapper runs |
| Selectively clear local dependency | Refresh resolution or handle exact cache entry per Gradle guidance | dependency:purge-local-repository or delete exact coordinates/version |

Maven has no built-in default task-output build cache equivalent to Gradle Build Cache. Maven can use plugin incremental behavior, the local repository, and external cache solutions, though you must distinguish them during diagnosis.

## 20. Cache troubleshooting checklist

When encountering a cache issue, ask:

1. Which task or dependency resolution step failed?
2. Is the task UP-TO-DATE, FROM-CACHE, or genuinely FAILED?
3. Which dependency version was selected?
4. Which inputs changed since the last known-good build?
5. Does the task read undeclared files, environment variables, or network data?
6. Is the local artifact readable and does its checksum match?
7. Does the repository already have the new version/metadata?
8. Is the build running in offline mode?
9. Does the failing machine differ in JDK, wrapper, OS, or credentials?
10. Does bypassing the right cache layer make the error disappear?
11. Could the remote cache contain a bad entry or one written by an untrusted builder?
12. Did you fix the root cause or merely force the build to rerun?

A good workflow preserves logs before refreshing, touches only the relevant cache layer, and verifies results after fixing.

## 21. Practice exercises

### Exercise 1 — Observe Gradle UP-TO-DATE

Create a Gradle Java project and run the build twice. Observe which tasks are marked UP-TO-DATE. Edit one Java file and rerun; note which tasks had to re-execute.

### Exercise 2 — Distinguish UP-TO-DATE and FROM-CACHE

Enable the Gradle build cache, build the project, then delete project outputs with clean and rebuild. Observe which tasks can be restored FROM-CACHE. Rerun with --no-build-cache to compare.

### Exercise 3 — Simulate an omitted input declaration

Create a task that reads an external property without declaring it as an input. Run the task with value A, change to B, and rerun. Observe task status and output. Then declare the property as @Input and re-verify.

### Exercise 4 — Refresh a Gradle dependency

In a test environment, use a snapshot/changing module dependency. Publish an updated version via your test workflow, observe the cache before and after --refresh-dependencies. Use dependencyInsight to confirm the resolved version/module.

### Exercise 5 — Refresh a Maven snapshot

Create a SNAPSHOT dependency in a test repository. Resolve once, publish a new build, then run Maven normally and with -U. Record the difference in when the update appears.

### Exercise 6 — Distinguish clean from purging dependencies

Run Maven clean or Gradle clean, then rebuild in offline mode. Observe that dependencies can still be used from local cache. Then purge just one test dependency and observe an online build re-downloading that artifact.

### Exercise 7 — Analyze a corrupted cached artifact

In an isolated test environment, identify a local artifact whose checksum fails to match a trusted source. Purge just its coordinates/version, re-resolve, and confirm the new file opens/reads cleanly. Do not modify caches of active production projects.

### Exercise 8 — Audit remote build cache trust

Diagram the builders that have read/write access to the remote cache. Identify which jobs can write outputs consumed by trusted release builds. Propose write-permission boundaries and how to record cache sources.

## 22. Self-check questions

1. How does an UP-TO-DATE task differ from a FROM-CACHE task?
2. When does valid cache invalidation occur?
3. How does a stale cache differ from a corrupted cache?
4. Why can a custom task missing an input declaration return stale outputs?
5. How does --rerun-tasks differ from --no-build-cache?
6. Does Gradle clean delete the dependency cache?
7. What does --refresh-dependencies do and not do?
8. When should --offline be used?
9. What effect does Maven -U have on snapshots and missing releases?
10. Does Maven clean delete the local repository?
11. Why should you avoid deleting all of ~/.m2/repository or Gradle user home for every error?
12. How do you selectively handle a corrupted local JAR?
13. Why can an overwritten release version not be solved solely by refreshing?
14. How must remote build cache write permissions be controlled?
15. How do you distinguish a dependency cache bug from a task output cache bug?

Once you distinguish task state, build caches, and dependency caches, you can choose the right refresh operation rather than wiping data wholesale. More importantly, fix the input/output contract, versioning, or repository policy causing bad caches. When the root cause is resolved, incremental builds will be both fast and trustworthy.
