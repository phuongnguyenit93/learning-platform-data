# Building on a Clean CI Runner and Handling Missing Inputs

A build that succeeds on a developer's machine does not prove the project can build in CI. Personal machines often already have JDKs, dependency caches, local configuration files, environment variables, and pre-installed tools. A clean CI runner typically starts from a fresh workspace, checks out the specified source revision, and executes build steps according to the pipeline. Inputs that the project accidentally borrowed from a personal machine will no longer be available.

Therefore, builds in CI must explicitly describe all inputs: source code, build wrapper, JDK/toolchain, dependencies, configuration, credentials, external tools, integration services, and required resources. When an input is missing, the pipeline should detect it early, report accurately what is missing, and guide how to supply it safely.

This lesson explains how to organize builds on a clean CI runner, how to classify inputs, how to handle missing configuration or dependencies, how to control caches and external services, and how to diagnose errors that appear only in CI.

~~~text
Source revision
      |
      v
Fresh CI workspace
      |
      v
Checkout + toolchain
      |
      v
Validate required inputs
      |
      v
Resolve dependencies
      |
      v
Compile + test + package
      |
      v
Verify outputs + reports
      |
      v
Publish artifacts / next pipeline stage
~~~

A reliable CI job must be able to explain where it gets its inputs, which tools it uses, which outputs it produces, and at which step it fails when conditions are not met.

## 1. What Does a Clean CI Runner Mean?

A CI runner is the environment executing the pipeline. Depending on the system, a runner may be an ephemeral virtual machine, a container, a physical machine, or a reused self-hosted agent.

A **clean runner** typically means the job starts in a fresh workspace without relying on leftover outputs from a previous run. However, a clean workspace does not necessarily mean the entire machine or cache is new. A runner may use an image with pre-installed JDK, Docker, Maven, Gradle, or restored dependency caches.

Distinguish between:

| Concept | Meaning |
|---|---|
| Fresh checkout | Source is checked out into a new working directory or cleaned per CI policy. |
| Clean build | Previous build outputs in the project are deleted or not reused. |
| Cold dependency cache | Dependency cache lacks required artifacts and must download them from repositories. |
| Build cache disabled | Build does not restore task outputs from a build cache. |
| Ephemeral runner | Environment created for a job and destroyed upon completion. |
| Self-hosted runner | Organization-managed machine that may retain caches, configurations, or files across jobs if not properly cleaned. |

A job with a fresh checkout that uses a dependency cache can still be valid. A job running on a self-hosted runner can also create a clean workspace. What matters is defining which state is retained and which state must be recreated.

### Why Can Local and CI Builds Differ?

A developer machine may already have:

- Installed a suitable JDK even though the project does not explicitly declare the version.
- Manually installed an internal artifact into the local Maven repository.
- Had a `.env` file or uncommitted configuration.
- Run a generator to produce source files even though the generation task was not declared.
- Had a running Docker image or database container.
- Used a proxy, VPN, or credentials configured outside the repository.
- Had environment variables that the pipeline does not set.
- Run from a different working directory than the CI directory.
- Used a different operating system or CPU architecture.

CI exposes these hidden dependencies. When you fix the actual source of inputs, both local and CI builds become easier to reproduce.

## 2. Classifying Inputs of a Java Build

Before troubleshooting failures, classify the inputs a build needs.

| Input Group | Examples | Source |
|---|---|---|
| Source | Java, resources, build scripts, wrapper | Git checkout |
| Toolchain | JDK, Gradle, Maven, compiler | Runner image, wrapper, toolchain |
| Dependency | JARs, plugins, BOMs, parent POMs | Maven/Gradle repositories |
| Build configuration | Profiles, properties, feature flags | Repository or pipeline variables |
| Secret/credential | Tokens, passwords, signing keys | CI secret store or identity |
| External tool | Docker, Node.js, protoc, native compiler | Runner image or setup step |
| External service | Database, message broker, API | Service container or test environment |
| Runtime configuration | Port, endpoint, profile, resource limit | Deployment environment |
| Generated input | Sources generated from schemas, OpenAPI, protobuf | Generator task/plugin |
| Artifact output | JAR, WAR, test reports, checksums | Workspace or artifact storage |

A build must not rely on undocumented files or tools that exist only on personal machines. If an input is mandatory, the pipeline must check and clearly report when it is missing. If an input can be generated automatically, the build must declare the task or step to generate it.

## 3. Checking Out the Exact Source Revision

CI must know exactly which source revision is being built. Pipelines typically check out the commit associated with a push, pull request, tag, or release.

In logs, record the commit SHA:

~~~shell
git rev-parse HEAD
git status --short
~~~

The commit SHA enables exact source traceability. Branch names are insufficient for long-term reproduction because branches can move.

### Shallow Checkouts and Git History

Some pipelines use shallow clones to reduce checkout time. This is usually sufficient for compiling/testing, but can fail if build scripts derive versions from Git tags, count commits, read history, or use SCM-based versioning plugins.

If the build needs tags or full history, configure an appropriate checkout depth. Do not assume every CI checkout has the complete Git history.

### Submodules and Git LFS

If the repository uses Git submodules, the pipeline must initialize and check out the exact submodule commits. If using Git LFS, the runner must fetch actual file contents rather than only checking out pointers.

A build can fail because schemas, binaries, or resources managed outside the main Git tree were not downloaded. Explicitly document those components in the checkout process.

### Pull Requests from Forks

Pipelines for pull requests coming from forks may not be granted secrets from the upstream repository. This is a credential protection policy. If the build needs private dependencies or artifact signing, design pull request verification jobs not to require secrets, or use a separate approval workflow for sensitive actions.

Never attempt to bypass CI secret restrictions by committing credentials into the repository or printing them to logs.

## 4. Using Gradle Wrapper and Maven Wrapper

Builds should invoke the wrapper committed in the repository rather than relying on a globally installed build tool version on the runner.

Gradle:

~~~shell
./gradlew --version
./gradlew clean test
~~~

Windows:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean test
~~~

Maven:

~~~shell
./mvnw --version
./mvnw --batch-mode clean verify
~~~

Windows:

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd --batch-mode clean verify
~~~

The wrapper selects the Gradle/Maven version per project configuration. It does not automatically pin the JDK, plugins, dependency repositories, environment variables, or external tools.

### Checking Wrappers in the Repository

With Gradle, check the wrapper scripts, wrapper JAR, and `gradle-wrapper.properties`. On Linux, the `gradlew` script needs the executable bit and proper line endings.

With Maven, check `mvnw`, `mvnw.cmd`, and configuration in `.mvn/wrapper`. The wrapper must download the exact distribution from the declared URL.

If the runner lacks network access to download the wrapper distribution, the bootstrap step will fail before the build begins. In network-restricted environments, configure mirrors or distribute tools according to internal policy.

### Recording Actual Versions

In CI logs, record:

~~~shell
java -version
./gradlew --version
~~~

Or with Maven:

~~~shell
java -version
./mvnw --version
~~~

This information helps distinguish JDK issues from build tool issues. Do not record only the target Java version in the POM/build script while ignoring the actual JDK running the build.

## 5. Providing JDKs and Toolchains Properly

A clean runner needs a JDK appropriate for the build. The JDK can be provided via the runner image, a CI setup action/task, or a configured toolchain resolver.

Distinguish three versions:

1. JDK used to run Gradle/Maven.
2. JDK/compiler toolchain used to compile source code.
3. Java runtime used to run the artifact or container image.

These versions may differ if the project intentionally configures them. They must be compatible with plugins and target bytecode/APIs.

### Gradle Toolchain

Example:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

This declaration tells Gradle to use Java 21 for supported Java tasks. The runner must have a matching toolchain or a configured resolver to download it. Do not assume Gradle auto-downloads JDKs in every CI environment.

### Maven Compiler Release

Example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Release 17 specifies the target API and bytecode level. It does not automatically install JDK 17 on the runner. The machine running Maven still needs a JDK compatible with Maven, the compiler plugin, and configured toolchains.

### Missing JDKs Must Be Detected Early

If the build requires Java 21 while the runner only has Java 17, the pipeline should stop at the toolchain verification step with a clear message. Do not let the failure appear late as a confusing compiler error.

You can add a version check step before running the build. However, checks must respect toolchain policy: if the build uses a Gradle toolchain different from the shell's JDK, verify both.

## 6. Dependencies Must Resolve from Declared Repositories

Local machines may have pre-downloaded dependencies. A clean runner must fetch dependencies from repositories configured by the project.

Common sources:

- Maven Central or other public repositories.
- Internal Maven/Gradle repositories.
- Organization-managed proxy/cache repositories.
- Artifacts published by an upstream pipeline.
- Dependencies built within the same multi-project build.

### Never Manually Install Dependencies on a Runner

If a project needs an internal JAR that has not yet been published, manually installing it into the runner's local repository creates a hidden dependency. Other jobs or runners lacking that artifact will fail.

Proper solutions typically include:

- Publishing the artifact to an internal repository before the consuming project uses it.
- Using project dependencies if modules belong to the same build.
- Using composite builds or an appropriate build orchestration mechanism.
- Declaring repositories and dependencies explicitly.

### Maven Local Repository

By default, Maven uses a local repository in the home directory, typically `~/.m2/repository`. On a fresh runner, this repository may be empty.

You can run Maven with an isolated repository:

~~~shell
./mvnw -Dmaven.repo.local=/tmp/m2-ci clean verify
~~~

The example path is for Linux runners. On Windows, choose an appropriate temporary directory. A separate local repository is useful for testing cold dependency resolution and avoiding reliance on shared caches.

### Gradle Dependency Cache

Gradle stores its dependency cache in Gradle User Home. You can use a separate directory in CI to confirm dependencies re-download cleanly:

~~~shell
GRADLE_USER_HOME=/tmp/gradle-ci-clean ./gradlew clean build
~~~

On PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP 'gradle-ci-clean'
.\gradlew.bat clean build
~~~

The first run will be slower because it must download the distribution, plugins, and dependencies. This is useful for verifying buildability on a runner with no cache.

## 7. CI Caching: Speeding Up Without Hiding Inputs

Caches reduce time spent downloading dependencies and executing builds. However, caches must never become a secret prerequisite for a build to succeed.

Distinguish between:

- **Dependency cache:** stores downloaded artifacts and metadata.
- **Build cache:** stores reusable task outputs.
- **Workspace cache:** preserves files in the working directory between jobs.
- **Tool cache:** stores installed JDK, Gradle, Maven, or tools.

### Cache Keys Should Reflect Inputs

Dependency caches should be keyed by factors that can alter what needs to be downloaded, such as:

- OS/architecture when caches include platform-dependent components.
- Gradle/Maven Wrapper version.
- Dependency lock files.
- Build scripts and repository configurations.
- JDK/toolchain when cache contents depend on the environment.

Do not use an overly generic cache key that causes incompatible branches or configurations to share state.

### Cache Misses Must Still Build

A useful rule: if the cache is absent, the pipeline must still be able to download and produce every needed input from declared sources.

If a cache is treated as the sole place holding an unpublished internal JAR, the pipeline is no longer self-contained. Publish that artifact or build it as a traceable upstream step.

### When Should Cold Cache Be Tested?

You do not need to disable caching on every build. You can create a scheduled job or release job that tests:

- Fresh workspace.
- Empty dependency cache.
- Build cache disabled.
- Dependencies downloaded from configured repositories.
- Artifacts and test reports generated completely.

A cold-cache job catches errors masked by everyday cached builds.

### Never Arbitrarily Wipe Global Caches

On self-hosted runners, wiping the entire cache can disrupt other jobs or destroy shared data. Use a separate cache namespace or a new cache key for testing. Only clear caches according to runner administration policies.

## 8. Handling Private Repositories and Credentials

A build may require credentials to download dependencies, access plugin repositories, or publish artifacts. Fresh runners generally lack credentials from developer machines.

Credentials should be supplied via a CI secret store, workload identity, or an organization-approved credential mechanism.

### Gradle

Credentials can be read from environment variables or Gradle properties supplied outside the repository. Example:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.example.com/maven')
        credentials {
            username = providers.environmentVariable('REPO_USER').orNull
            password = providers.environmentVariable('REPO_TOKEN').orNull
        }
    }
}
~~~

This example illustrates reading values from the environment. Production builds should handle missing credentials explicitly and never print secret values to logs.

### Maven

Maven typically configures server credentials in `settings.xml`. The `id` value must match the repository `id` used by the POM or profile.

~~~xml
<settings>
    <servers>
        <server>
            <id>company-releases</id>
            <username>...</username>
            <password>...</password>
        </server>
    </servers>
</settings>
~~~

The ellipses are placeholders filled by the environment's secret mechanism; never commit real passwords into the repository. CI can generate a temporary `settings.xml` from the secret store or use the artifact manager's secure configuration mechanism.

### Never Put Secrets in Docker Layers or Logs

Avoid:

- Hardcoding tokens in `build.gradle` or `pom.xml`.
- Passing passwords as arguments that might appear in logs.
- Echoing the entire environment.
- Copying a `settings.xml` containing credentials into an image.
- Leaving secrets inside artifact files or test reports.

If a Docker build needs to download private dependencies, use the builder's build secret mechanism or build the artifact in a prior CI step and copy the artifact into the image. Secrets should exist only during the needed step and never become an image layer.

### Missing Credentials Must Be Reported Clearly

Error messages should state which credential needs configuring and which repository needs access, without printing the credential value. Example:

~~~text
Missing required CI secret REPO_TOKEN for repository company-releases.
Configure the secret in the CI project settings and rerun the job.
~~~

This message states the secret name and remediation without exposing sensitive content.

## 9. Environment Variables and Pipeline Configuration

Builds may need properties to select profiles, versions, features, or endpoints.

Example Gradle property:

~~~shell
./gradlew build -PreleaseVersion=2.4.0
~~~

Example Maven property:

~~~shell
./mvnw -Drevision=2.4.0 clean verify
~~~

Do not leave required values existing only in one developer's terminal profile. Pipelines must declare them explicitly.

### Required Values and Default Values

Classify configuration:

| Type | Examples | Behavior When Missing |
|---|---|---|
| Required | Repository token, schema input | Fail early with a clear message |
| Optional | Log verbosity, local report detail | Use a safe default |
| Environment-specific | API endpoint, database host | Read from environment configuration |
| Secret | Password, signing key | Read from secret store, never log |
| Derived | Version from Git tag or commit | Compute automatically from source metadata |

Do not set a fake default for a mandatory value. For example, if a database URL is missing and the build defaults to `localhost`, tests might accidentally connect to the wrong service or fail with confusing errors.

### Validating Configuration Before Use

You can add a validation step in the build or pipeline. Java example:

~~~java
String repositoryToken = System.getenv("REPO_TOKEN");
if (repositoryToken == null || repositoryToken.isBlank()) {
    throw new IllegalStateException(
        "Missing required environment variable REPO_TOKEN"
    );
}
~~~

In build scripts, use the corresponding providers/APIs and validate before the task requiring that value executes. Do not read secrets too early if configuration caching might persist sensitive values into build state.

### Avoid Logging the Entire Environment

Do not run `env`, `printenv`, or `Get-ChildItem Env:` in CI if outputs may contain secrets. When diagnosing, print only pre-selected variable names and whether they are set, never their values.

## 10. Automatically Generated Inputs

A build may require source files generated from:

- OpenAPI/Swagger schemas.
- Protocol Buffers.
- Avro schemas.
- Annotation processors.
- SQL migration metadata.
- Custom code generators.
- Templates or configuration files generated by the pipeline.

If a developer machine previously ran the generator, output files might remain in the build directory. A clean CI runner lacks those files, so the compiler reports missing classes or packages.

### Declaring Generator Tasks Properly

With Gradle, generator tasks should declare inputs and outputs, and compile tasks must consume outputs via source sets or provider/task dependencies.

Conceptual example:

~~~groovy
def generatedDir = layout.buildDirectory.dir('generated/sources/schema')

tasks.register('generateSchemaSources') {
    inputs.dir(layout.projectDirectory.dir('src/schema'))
    outputs.dir(generatedDir)

    doLast {
        def output = generatedDir.get().asFile
        output.mkdirs()
        // Invoke generator and write sources to output
    }
}

sourceSets {
    main {
        java.srcDir(generatedDir)
    }
}

tasks.named('compileJava') {
    dependsOn tasks.named('generateSchemaSources')
}
~~~

This example illustrates dependency structure; in real builds, use dedicated task types and output providers instead of merely creating directories in `doLast`. Generators should be declared as versioned tools/dependencies.

### Do Not Rely on Leftover Generated Files

If generated source is a build output, it should be regenerated from managed inputs. If generated files are committed as official source, there must be a process to update and check consistency. Never allow the same file to be edited manually and overwritten by a generator without rules.

### Maven Generated Sources

Maven plugins that generate sources must bind to an appropriate phase prior to the compiler goal. Plugin configuration and versions must be committed. CI must run the lifecycle far enough for the generator goal to execute before compilation.

If invoking an isolated goal directly instead of a lifecycle, earlier phases may not run. Use standard lifecycle commands or declare appropriate goal executions.

## 11. External Tools and Native Dependencies

Not every input is a Java dependency. Builds may invoke:

- Docker CLI or container builders.
- Node.js/npm to build frontends.
- `protoc` or schema compilers.
- C/C++ compilers for JNI/native libraries.
- Git or versioning tools.
- CLIs to upload artifacts or sign releases.

Developer machines may already have them installed, whereas fresh CI runners do not.

Build documentation should list:

- Tool name.
- Minimum or supported version.
- How to install on runners.
- How to verify the version.
- Which tasks use the tool.
- Whether a pinned container/tool image can be used.

Example checking Docker:

~~~shell
docker version
docker build --version
~~~

Example checking Node:

~~~shell
node --version
npm --version
~~~

If a tool is not required for every build, separate tasks or pipeline stages so Java unit tests do not fail simply because a tool needed only for frontend releases is not installed.

### Native Dependencies and Architecture

Some JARs bundle native libraries or download binaries by OS/CPU. A Linux x86_64 runner cannot use binaries built for Windows or ARM64. Identify platform classifiers, ABIs, and architectures in the dependency graph.

Do not use a single native artifact across all environments unless supported by the provider. For native builds, a CI matrix by OS and architecture may be necessary.

## 12. External Services Needed for Integration Tests

Integration tests may require databases, message brokers, caches, HTTP mock servers, or other services. Local machines might already be running Docker Compose or shared services; clean CI does not have them.

There are three common approaches:

1. Use service containers provided by CI.
2. Start dependencies via Docker Compose or Testcontainers inside the job.
3. Connect to a separately managed test environment.

### Service Containers

A pipeline can start PostgreSQL or Redis as a service for the job. Specify the hostname, port, database name, username, and password used by tests.

Do not assume a service is ready immediately after the container process is created. Add health checks or readiness polling before running tests.

### Testcontainers

Testcontainers can spin up dependency containers during tests. The runner needs Docker or a compatible container runtime, daemon access permissions, and proper networking. If CI runs inside a container, Docker socket or remote daemon settings must be explicitly managed.

### Waiting for Service Readiness

A simple approach is retrying connections within a bounded timeframe. Do not use a short fixed sleep and assume the service is ready. Check health/readiness with an explicit timeout.

~~~text
deadline = current time + 60 seconds
repeat:
    try connect to database
    if connection succeeds:
        continue build
    wait briefly
until deadline
fail with clear service/host diagnostic
~~~

On timeout, report the hostname/service and check status without printing credentials.

### Test Data

CI jobs should create reproducible test data and clean up afterward. Avoid sharing databases/schemas between parallel jobs if tests can delete or mutate each other's data.

## 13. Network, Proxy, and Repository Availability

Clean builds usually need to download wrapper distributions, plugins, and dependencies. Therefore, networking is a build input.

Failures can be caused by:

- DNS failing to resolve the repository host.
- Unconfigured proxy.
- Missing TLS certificates or CA trust.
- Private repository unreachable from the runner.
- Rate limits or repository outages.
- Firewall/network policies blocking connections.
- Overly short timeouts or large artifacts.
- Inconsistent repository metadata.

### Distinguishing Network Errors from Dependency Errors

If logs say an artifact does not exist, coordinates may be wrong or the repository lacks the artifact. If logs show timeouts, DNS, or TLS handshake errors, the issue may lie in networking/credentials/certificates.

Do not change dependency versions just because a single download timed out. Identify the first error in the log and confirm repository availability per organizational policy.

### Bounded Retries

Retries can handle transient network glitches, but never retry infinitely or mask authentication/404 errors. Only retry recoverable errors, cap retry counts and wait intervals, and exit with a clear message.

### Proxies and Certificates

Runners in corporate networks may need proxies and custom CA certificates. Proxy configuration should be supplied via the CI environment. Never disable TLS verification as a "quick fix" for certificate errors; install the proper trust chain or configure an organization-managed mirror.

## 14. Paths, Working Directory, and File Permissions

A local build may rely on the current working directory, whereas CI invokes commands from a different directory.

In Gradle, use the Project Layout API or project directory for project-owned files. In Maven, use the corresponding `basedir`/`build` directory properties. When tasks spawn external processes, set the working directory explicitly if commands use relative paths.

### Paths and Whitespace

CI workspaces may reside in paths with spaces or special characters. Shell scripts must quote path variables properly. Avoid concatenating Windows/Linux path separators manually; use Java or build tool file/path APIs.

### Execution Permissions

On Linux, wrappers or scripts need the executable bit. A common failure is a script working on Windows while Linux CI reports `permission denied`. Check Git file modes and line endings.

### Case Sensitivity

Linux filesystems are typically case-sensitive. Java imports or resource paths with mismatched casing might run on Windows yet fail on Linux runners. Always match exact filenames in the repository.

### Temporary Files and Home Directories

Do not write mandatory outputs into the runner's home directory if those files are not persisted or transferred to other jobs. Use the workspace or a clearly defined temporary directory. If multiple jobs need the same file, publish it as an artifact or pass it via CI outputs.

## 15. Designing an Input Validation Step

A good pipeline checks required inputs before running time-consuming tasks.

Example shell check for environment variables and config files:

~~~shell
set -eu

if [ -z "$REPO_TOKEN" ]; then
  echo "Missing required secret REPO_TOKEN"
  exit 1
fi

if [ ! -f config/build-settings.yml ]; then
  echo "Missing required file: config/build-settings.yml"
  exit 1
fi

java -version
./gradlew --version
~~~

The syntax above is for POSIX shells. For PowerShell or CI YAML, use corresponding check syntax.

Never print the value of `REPO_TOKEN`. Checking variable presence suffices for the prerequisite step; repository authentication is still verified during dependency resolution.

### Validating by Category

Validation can be divided into steps:

1. Source revision and working tree.
2. JDK/build wrapper.
3. Dependency repositories and credentials.
4. Required files/configuration.
5. External tools.
6. External services.
7. Output directories and permissions.

When a step fails, the message should state the input category, how to supply it, and where to view logs. Avoid returning a generic error like "Build failed" when missing JDKs or secrets can be pinpointed.

### Fail Fast Without Over-Checking

Only check conditions genuinely needed by the current pipeline or stage. For example, unit tests do not need the production database, so do not require production DB credentials in the unit test job. Only integration tests require corresponding test services.

Splitting pipelines into stages gives each job a smaller input set and least-privilege access.

## 16. Pipelines Should Separate Build, Test, and Publish

A pipeline can be organized into stages:

~~~text
Checkout
   |
   v
Validate toolchain and inputs
   |
   v
Compile
   |
   v
Unit tests
   |
   v
Package JAR/WAR
   |
   v
Integration tests
   |
   v
Archive reports and artifacts
   |
   v
Publish artifact / build image
~~~

Not every project requires separate stages. However, splitting stages pays off when inputs, permissions, or resources differ.

For example:

- Compile/unit tests may require no secrets.
- Integration tests require a test database.
- Publishing requires credentials to write to an artifact repository.
- Deploying requires deployment permissions and environment secrets.
- Image scanning requires the image artifact and scanner.

Do not grant all secrets to every job. Grant permissions only in the stage that needs them.

### Transferring Artifacts Between Jobs

If job A builds a JAR and job B builds an image, job B must receive the exact JAR from job A via artifact storage or CI file transfer. Do not assume workspaces are shared between two jobs.

When downloading artifacts, verify version, filename, and checksum. Do not rebuild from source in job B if the goal is packaging the exact artifact tested in job A.

## 17. Saving Test Reports and Artifacts Even When Builds Fail

A failed pipeline still needs to retain evidence for investigation.

Outputs that typically need saving:

- Gradle test reports and test result XML.
- Maven Surefire/Failsafe reports.
- JAR/WAR if packaging completed.
- Build logs.
- Dependency tree or lock state when needed.
- Checksums and source revision metadata.
- Container image scan reports.

CI configuration should allow report uploads in an always-run step or failure handler. Uploading artifacts only on success causes test reports to vanish precisely when needed most.

Not all output files need long-term retention. Choose appropriate retention and avoid uploading files containing secrets, sensitive test data, or personal information.

## 18. Building on a Clean Runner While Using Caches Safely

A practical model uses a clean workspace, controlled wrapper/toolchain, and restorable dependency caches. This preserves speed while avoiding reliance on stale project outputs.

To confirm builds do not depend on caches:

1. Run a cold-cache job on a schedule.
2. Build from a fresh source checkout.
3. Use the committed wrapper.
4. Download dependencies from declared repositories.
5. Run tests and produce artifacts.
6. Compare the dependency graph and results against cached jobs.

If a cold-cache job fails due to a missing internal artifact, publish the artifact upstream or fix the dependency declaration. Do not work around it by trying to preserve an untraceable cache.

## 19. Diagnosing CI-Only Failures

Start from the first failing step, not just the final "BUILD FAILED" line.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Wrapper fails to download | Network, proxy, distribution URL, or certificate | Check wrapper properties, DNS, TLS, and access permissions |
| Wrong Java version | Wrong runner image or `JAVA_HOME` | Print `java -version` and wrapper version |
| Dependency not found | Repository lacks artifact or wrong coordinates | Check dependency declarations and repositories |
| Unauthorized downloading dependency | Missing or wrong secret/server credentials | Check secret presence and repository ID, without printing secrets |
| Generated class missing | Generator did not run or output not wired into compile | Check task graph, source sets, and task dependencies |
| Config file missing | Uncommitted local file or not supplied by pipeline | Check source tree and required-input validation |
| Permission denied | Script lacks executable bit or directory permission | Check file mode and runner user |
| Test timeout | Service not ready, low resources, or too tight timeout | Check health checks, logs, and resource usage |
| Fails only on Linux | Case sensitivity, line endings, shell, or native dependencies | Check filenames, scripts, and architecture |
| Artifact not created | Task/phase did not run or output path differs | Check command, task/goal, and output directory |
| Downstream job misses artifact | Workspaces not shared across jobs | Explicitly upload/download artifacts |
| Build succeeds only with cache | Unmanaged dependency or generated output | Run cold-cache and identify missing input |
| Container fails to start | Image missing runtime, command, or config | Check image, entrypoint, environment, and logs |

### Reading Logs in Order

A final error like "compilation failed" may be a consequence of earlier dependency resolution or generated source failures. Find the first error with a clear cause, check which task/goal was running, and check what inputs it needed.

If logs are truncated, save the full log as an artifact or increase CI output limits per policy. Never inject credentials into logs when enabling debug mode.

## 20. Generic Shell Pipeline Example

The example below illustrates core steps on a Linux runner. Exact CI YAML syntax differs across systems, yet task order can stay the same.

~~~shell
set -eu

echo "Source revision:"
git rev-parse HEAD

echo "Java toolchain:"
java -version

echo "Build wrapper:"
./gradlew --version

if [ -z "$REPO_TOKEN" ]; then
  echo "Missing required CI secret REPO_TOKEN"
  exit 1
fi

if [ ! -f config/build-settings.yml ]; then
  echo "Missing required file config/build-settings.yml"
  exit 1
fi

./gradlew --no-daemon clean test jar

mkdir -p ci-output
cp build/libs/*.jar ci-output/
sha256sum ci-output/*.jar > ci-output/SHA256SUMS
~~~

This example assumes the project has a committed config file, a private repository requiring `REPO_TOKEN`, and JARs produced in `build/libs`. If your project lacks those requirements, omit the corresponding checks. Real pipelines should provide secrets to the dependency resolution step and save test reports/artifacts using the CI platform's mechanisms.

### Maven Equivalent

~~~shell
set -eu

git rev-parse HEAD
java -version
./mvnw --version

if [ -z "$REPO_TOKEN" ]; then
  echo "Missing required CI secret REPO_TOKEN"
  exit 1
fi

./mvnw --batch-mode clean verify

mkdir -p ci-output
cp target/*.jar ci-output/
sha256sum ci-output/*.jar > ci-output/SHA256SUMS
~~~

The Maven example is also illustrative. If the project produces WARs, multiple artifacts, or submodule outputs, adjust paths. If the token is used by Maven `settings.xml`, the pipeline must generate/supply settings through a secure secret mechanism before running the wrapper.

## 21. Avoid Workarounds for Missing Inputs That Cause Later Bugs

When a build fails due to missing inputs, there are tempting quick fixes that erode pipeline reliability:

- Committing passwords or tokens so runners can access repositories.
- Creating fake config files with production or invalid values.
- Disabling tests to turn the pipeline green.
- Using dynamic dependency versions to dodge missing-artifact errors.
- Relying on unmanaged self-hosted runner caches.
- Manually installing JARs into the runner's local repository.
- Disabling TLS verification when repository certificates fail.
- Skipping generated sources or reusing stale output files.
- Giving every job access to all secrets.
- Retrying infinitely when a dependency repository does not exist or credentials are wrong.

The right fix is identifying the input category, who owns it, how its source is controlled, and which job genuinely needs it. If an input cannot be provided in the current environment, the pipeline should fail with a clear message.

## 22. Designing Self-Describing Builds

A CI-friendly project should have documentation and build logic showing:

- JDK/toolchain version.
- Gradle/Maven Wrapper version.
- Dependency repositories and authentication methods.
- Required environment variables and config files.
- Required external tools/services.
- Standard build/test/package commands.
- Locations of artifacts and test reports.
- How generated sources are built.
- How to run a cold-cache build.
- OS/architecture differences.

Build scripts should also declare task inputs/outputs and avoid depending on current working directories, personal home files, or unmanaged state.

### Actionable Error Messages

A good message answers three questions:

1. Which input is missing?
2. Where is that input provided?
3. Once provided, which step needs to be re-run?

Example:

~~~text
Missing required environment variable ARTIFACT_REPO_TOKEN.
Add this secret to the CI environment for the dependency-resolution job.
The value is intentionally not printed.
~~~

The message contains no secret and points directly to where configuration belongs. This helps operators resolve issues quickly without reading the entire build script.

## 23. Checklist for a Java Build on a Clean CI Runner

### Source and Checkout

- [ ] Pipeline checks out the exact commit SHA.
- [ ] Submodules/LFS are fetched if used by the project.
- [ ] Does not rely on unmanaged local files.
- [ ] Working directory and source revision are recorded.

### Toolchain

- [ ] Appropriate JDK is installed or selected.
- [ ] Gradle/Maven Wrapper is present in the repository and executable.
- [ ] Compiler/runtime toolchains are defined.
- [ ] External tool versions are recorded.

### Dependencies and Configuration

- [ ] Dependencies are declared and fetched from defined repositories.
- [ ] Private repositories have securely supplied credentials.
- [ ] Does not rely on manually installed artifacts in local repositories.
- [ ] Required environment variables are validated.
- [ ] Required configuration files have a clear source.
- [ ] Secrets are not printed to logs or packaged into artifacts/images.

### Tests and Services

- [ ] Unit tests run in an appropriate job.
- [ ] Integration services are started and readiness is checked.
- [ ] Test data is isolated across parallel jobs.
- [ ] Timeouts and retries are bounded.
- [ ] Test reports are saved when builds fail.

### Outputs and Traceability

- [ ] Artifacts are created in expected locations.
- [ ] Artifacts are linked to commit/version.
- [ ] Checksums or metadata are saved when needed.
- [ ] Downstream jobs explicitly download artifacts.
- [ ] Cold-cache builds can complete.
- [ ] Logs contain no sensitive information.

## 24. Practice Exercise

Practice on a Java project using Gradle or Maven:

1. Identify the commit SHA and run a local build using the wrapper.
2. Create a CI job with a fresh workspace and check out the same commit.
3. Select the required JDK, logging the Java version and wrapper version.
4. Run the build with an isolated dependency cache or cold cache.
5. Confirm all dependencies download from declared repositories.
6. Temporarily omit a required environment variable in a test run and observe the error message.
7. Supply that variable via the secret store, re-run, and confirm its value does not appear in logs.
8. Create an uncommitted local config file, determine why CI lacks it, and decide whether to commit a template file or generate it in the pipeline.
9. If the project has generators, verify source generation tasks are wired into the compile graph.
10. If the project has integration tests, start service dependencies and verify readiness before running tests.
11. Save test reports, JAR/WAR, and checksums as job artifacts.
12. Create a downstream job that downloads the artifact and verifies its checksum instead of rebuilding.
13. Run a scheduled cold-cache build and document remaining environmental dependencies.
14. Update README/onboarding so a new team member can reproduce the workflow.

After this exercise, you should be able to distinguish a clean workspace from a cold cache, know which parts of the toolchain wrappers control, identify sources for dependencies/secrets/configurations, and diagnose missing-input failures by stage. You should also be able to structure pipelines where each job receives only the inputs and access permissions it needs.

## 25. Completion Criteria for a Build on a Clean CI Runner

A build can be considered complete when:

1. Source revision is identified and properly checked out.
2. Runner meets JDK, build wrapper, and external tool requirements.
3. Required inputs are supplied from managed sources.
4. Dependencies resolve from declared repositories.
5. No local files or untraceable caches are prerequisites for build success.
6. Build and mandatory tests complete.
7. Artifacts and reports are created, stored, and traceable.
8. Secrets are not leaked in logs or outputs.
9. Downstream jobs receive the exact artifacts produced.
10. Any remaining missing inputs or manual steps are documented.

If a build fails, record the commit, runner image/OS, JDK, wrapper version, command, first failing step, and missing inputs. A well-described CI failure provides valuable data for improving the build. The goal is for the pipeline to reproduce results from source and declared inputs without relying on private state on any developer's machine.
