# Restricting Build Process Privileges and Changes from Untrusted Code

Maven and Gradle execute many kinds of code during a build: build scripts, plugins, extensions, annotation processors, code generators, tests, and shell commands. That code usually runs with the privileges of the account launching the build. If the build process can read the entire home directory, access the Docker socket, use cloud credentials, or write to shared caches, a malicious change in a pull request can abuse those privileges.

Therefore, build security does not rely solely on choosing trusted plugins. You must restrict the privileges of the build process itself and clearly classify the trust level of the source being built. Code from a reviewed branch can run in a pipeline with release permissions per policy; code from forks or unreviewed pull requests must run in a lower-privilege environment, without release secrets and unable to write to resources consumed by trusted release pipelines.

This lesson explains how to apply the principle of least privilege to accounts, filesystems, networks, processes, secrets, caches, and artifacts; how to separate pipelines for untrusted code; and practical configuration points in Maven, Gradle, and CI.

## 1. What Can a Build Process Do?

A build tool is not a passive configuration parser. When a build runs, it can load and execute code from many sources:

- Maven/Gradle plugins and plugin dependencies.
- Maven core extensions, Gradle init scripts, and convention plugins.
- Annotation processors and compiler plugins.
- Build logic in `pom.xml`, `build.gradle`, or `build.gradle.kts`.
- Test code, integration tests, and test frameworks.
- Code generators and external executables.
- Shell, PowerShell, or commands invoked by tasks.
- Wrapper scripts/JARs and build tool distributions.

Executed code typically inherits the privileges of the OS user and parent process. If the runner can read a file, open a network connection, or invoke a program, plugins/scripts running with those same privileges can generally attempt to do the same.

For example, a build job may have permissions over:

| Resource | Typically Needed Privileges | Risk If Granted Too Broadly |
|---|---|---|
| Workspace source | Read; write build outputs | Modifying source, scripts, or artifacts |
| User home | Read specific needed caches/configs | Stealing SSH keys, tokens, settings, and personal data |
| Maven/Gradle cache | Read artifacts; optionally write cache | Poisoning caches trusted by other jobs |
| Network | Access required repositories and services | Exfiltrating source/secrets or downloading arbitrary executables |
| Environment variables | Read build-related variables | Stealing tokens, signing credentials, or cloud keys |
| Docker/container runtime | Usually unnecessary for standard compilation | Can escalate to host privileges if socket is mounted |
| Artifact repository | Read dependencies | Overwriting or publishing unauthorized artifacts |
| Signing service | Sign approved releases | Signing artifacts produced from untrusted code |

Not every build needs all the permissions above. Identify what tasks actually need and grant permissions accordingly.

## 2. Defining the Source Trust Boundary

Not every commit carries the same trust level. A pull request from a reviewed internal branch, a pull request from an external fork, and a commit on a protected release branch require distinct policies.

Common code sources:

| Source | Typical Trust Level | Privilege Handling |
|---|---|---|
| Commit on protected branch | Passed project review and policy | Can run main build; publish permissions still belong in a separate job |
| Pull request from internal branch | Not yet merged/fully reviewed | Run validation with restricted permissions |
| Pull request from external fork | Author and code uncontrolled | No release secrets; isolated runner/cache |
| New dependency/plugin | Third-party code | Review origin, version, checksum, and execution privileges |
| Generated code from external schemas/inputs | Depends on input source and generator | Inspect generator and output before releasing |
| Scripts downloaded from network | Depends on endpoint and downloaded content | Pin source/version/digest; restrict network and execution |

Untrusted code is not limited to `.java` files. A pull request author can modify build files, tests, wrappers, CI workflows, annotation processor configs, or scripts. Such changes can run before the application compiles or before permission checks execute.

### 2.1. Build Files Are Also Code

A pull request can edit:

- `pom.xml`, parent POMs, or `.mvn/extensions.xml`.
- `settings.gradle`, `build.gradle`, or convention plugins.
- `gradlew`, `gradlew.bat`, Gradle Wrapper JAR/properties.
- Maven Wrapper scripts/properties.
- CI workflows and shell/PowerShell scripts.
- Tests or code generators.

Reviewing only application source files is insufficient. Changes to build logic can add plugins, alter repositories, run commands, or read secrets during the build itself.

### 2.2. Tests Can Also Execute Arbitrary Behavior

Test runners load and run test code. A test can spawn processes, access files, open network connections, or read environment variables. Consequently, never grant production secrets to jobs running tests from untrusted pull requests.

Running tests in CI does not make test code safe code. Apply the same trust boundary to tests, plugins, and scripts as to the rest of the source code.

## 3. Principle of Least Privilege

Least privilege means each process, user, or job receives only the minimum privileges needed to complete its task.

Applied to builds:

1. **Account:** run as a dedicated user, never `root`/Administrator unless required.
2. **Filesystem:** mount or grant write access only to required workspace, cache, and output paths.
3. **Network:** allow access only to necessary repositories and services.
4. **Credentials:** grant tokens with minimal scope, just in time, and short lifetimes.
5. **Processes:** restrict spawning privileged processes or accessing container runtimes.
6. **Cache:** never let untrusted jobs write data consumed by trusted release jobs.
7. **Publication:** only protected jobs may sign and publish releases.
8. **Lifetime:** prefer ephemeral runners and wipe state after each job.

Least privilege not only reduces attack surface; it also simplifies investigations because each job has a well-defined resource scope.

## 4. Separating Validation Jobs and Release Jobs

One of the most effective controls is separating pipelines running untrusted code from pipelines holding release privileges.

~~~text
Untrusted pull request / fork
             |
             v
Validation job
  - Ephemeral runner
  - Read-only dependency access
  - No release/signing secrets
  - No writing to caches shared with releases
  - Compile, test, static analysis
             |
             v
Review and merge into protected branch
             |
             v
Protected build
  - Check out reviewed commit
  - Clean runner
  - Build and package artifact
  - Generate SBOM/provenance
             |
             v
Release gate
             |
             v
Separate release job
  - Scoped publish credentials
  - Signing key via protected service
  - Verify digest/signature
  - Publish immutable version
~~~

Validation jobs need enough privileges to compile and test, not permissions to release to production. Release jobs run only from protected commits authorized by policy.

### 4.1. Never Pass Secrets to Jobs Running Untrusted Pull Requests

If build scripts or tests can read a token, a single pull request change suffices to exfiltrate it. Masking secrets in logs does not solve this; code can still read the value inside the process.

For pull requests from forks or untrusted sources:

- Never supply signing keys, release tokens, or high-privilege cloud credentials.
- Use a separate read-only token if private dependency access is required.
- If private dependencies cannot be accessed safely, consider a validation path without those credentials or a controlled dependency mirror/cache.
- Never re-run fork workflows in a secret-bearing context just to turn CI green.
- Never use artifacts or caches produced by untrusted jobs as direct release inputs.

### 4.2. Distinguish Read and Write Permissions

A validation build normally needs only dependency read permissions. Repository write permissions should exist only in publish jobs.

Separate:

- Dependency read tokens.
- Snapshot publish tokens.
- Release publish tokens.
- Artifact signing permissions.
- Application deployment permissions.

Never reuse one all-powerful token across every stage. If a read-only token leaks, the blast radius is far smaller than a token able to write or delete releases.

### 4.3. Pay Attention to Triggers and Workflow Context

Each CI provider has specific rules on which workflows run, which branch supplies the workflow definition, and whether secrets are exposed to pull requests from forks. Read the exact semantics of your CI platform.

Do not assume a branch check at the end of a workflow protects secrets. If untrusted code was already checked out and executed before that condition, secrets may already have been accessed. Enforce trust boundaries at the job/workflow level and runner permissions.

## 5. Restricting OS User Privileges

Builds should run under a dedicated service user, not a developer account holding SSH keys, browser profiles, cloud CLI logins, or machine administrator rights.

Helpful practices:

- Use a dedicated service user for CI runners.
- Never run Maven/Gradle as `root` or Administrator.
- Never mount personal home directories into build containers.
- Do not grant read permissions on directories holding private keys, password managers, or personal tokens.
- Restrict write permissions to workspaces and caches.
- Separate OS users or VMs across jobs of differing trust levels.
- Revoke credentials after jobs complete if using short-lived credentials.

If a build reports permission errors, identify which specific file or directory needs access. Fix ownership/ACLs on the workspace or specific output rather than re-running the whole build with admin privileges.

## 6. Restricting Filesystems and Mounts

A plugin/script can read or modify any file the OS user is permitted to access. Restrict the filesystem visible to the runner.

### 6.1. Isolated Workspaces

Each job should have its own workspace. Never let untrusted pull requests write into source checkouts, outputs, or temp directories reused by later release jobs.

Ephemeral workspaces reduce risks of:

- Malicious files left behind from prior jobs.
- Altered scripts absent from Git diffs.
- Old artifacts mixing with new artifacts.
- Unexpected symlinks or created files.

### 6.2. Do Not Mount the Entire Home Directory

A home directory can hold:

- `~/.ssh/` and private keys.
- `~/.m2/settings.xml` with repository credentials.
- `~/.gradle/gradle.properties` or init scripts.
- Cloud CLI credentials.
- Git credential helpers or tokens.
- Caches and other personal configurations.

If a build container mounts the entire home directory, code inside the container can read those files if permissions allow. Use a dedicated job home/cache and mount only required data.

### 6.3. Be Careful with Symlinks and Output Paths

Generator tasks or scripts can create symlinks or write files to input-controlled paths. If a later high-privilege job copies outputs to sensitive locations, unchecked paths can write outside the workspace.

For generators taking untrusted inputs:

- Restrict output directories.
- Normalize and validate paths prior to writing.
- Never run privileged copy/deploy steps on unverified outputs.
- Avoid mounting sensitive host directories with write access.

## 7. Restricting Network Access

Builds typically need to download plugins and dependencies, yet tasks rarely need unrestricted Internet access.

A runner with broad outbound networking can allow plugins/scripts to:

- Exfiltrate source code or secrets.
- Download and execute unreviewed executables.
- Call cloud APIs or internal services.
- Reach infrastructure metadata endpoints.
- Switch dependency sources mid-build.

Countermeasures:

- Allow access to an approved internal repository manager.
- Restrict outbound hostnames/ports to what is required.
- Use an egress proxy with logging and policies where appropriate.
- Block access to instance metadata services or unnecessary management networks.
- Separate network policies for pull request and release jobs.
- Never allow arbitrary builds to reach the Docker daemon or control plane.

A common pattern:

~~~text
Build runner
    |
    | HTTPS, read-only
    v
Internal repository manager
    |
    | Controlled upstreams
    v
Public artifact repositories
~~~

The repository manager caches and governs upstream sources, reducing how many endpoints runners contact directly. However, the repository manager still needs its own policies, audits, and credential protection.

## 8. Containers and Sandboxes

Containers help package JDKs/build tools and constrain filesystems/networks, yet containers by default are not absolute sandboxes.

### 8.1. Using Containers Properly

A build container should:

- Run non-root.
- Avoid privileged mode unless necessary.
- Not mount the host Docker socket.
- Mount only required workspaces and caches.
- Use images pinned by version/digest.
- Enforce CPU, memory, process, and timeout limits.
- Use a read-only filesystem for toolchain paths where feasible.
- Contain no baked-in secrets in image layers.

Mounting the Docker socket or Docker named pipe lets processes inside the container control the host Docker daemon, which can amount to very high host privileges. Grant that access only to jobs that genuinely need it and have an appropriate trust level.

### 8.2. Ephemeral VMs for Untrusted Code

For pull requests from forks or untrusted plugins, single-use VMs provide stronger isolation boundaries than containers sharing the host kernel. Destroy the VM and temporary caches once the job finishes.

Required isolation depth depends on your threat model and infrastructure. Containers remain valuable, but if a job runs arbitrary code with access to host resources, container packaging alone is insufficient.

### 8.3. Resource Limits

Build scripts can accidentally or intentionally exhaust resources:

- Spawning thousands of processes.
- Running infinite loops.
- Generating massive files.
- Exhausting memory or disk.
- Creating excessive threads.
- Hanging indefinitely on network calls.

CI runners should enforce CPU, memory, disk, process count, and timeout quotas. This limits the impact of bugs or denial-of-service behavior during builds.

## 9. Credentials, Environment Variables, and Signing Keys

Credentials provided to a build process can be read by plugins, tests, or scripts executing under the same privileges. Thus, the safest approach for untrusted jobs is withholding valuable secrets altogether.

### 9.1. Avoid Secrets in Build Files

Never put real credentials in:

- `pom.xml`.
- `build.gradle` or `build.gradle.kts`.
- `settings.gradle` or `settings.gradle.kts`.
- Committed `gradle.properties`.
- Shell/PowerShell scripts.
- Source code, resources, or manifests.
- Repository URLs containing username/password.

Use a CI secret store, protected Maven settings files, or proper credential injection. Remember: once a secret enters the build process environment, plugins/scripts in that process can read it.

### 9.2. Short-Lived, Narrowly Scoped Secrets

Prefer:

- Read-only dependency tokens for validation jobs.
- Short-lived publish tokens used exclusively in release jobs.
- Signing permissions via a signing service rather than mounting private key files onto runners.
- OIDC or workload identity with strict trust conditions when supported by infrastructure.
- Never using personal developer credentials in CI.

OIDC is not automatically secure simply because tokens are short-lived. Trust policies must constrain repository, branch, workflow, environment, and audience per platform. If tokens can be issued to workflows running from forks, the protection boundary fails.

### 9.3. Keep Secrets Out of Logs and Artifacts

Build logs, test reports, diagnostic dumps, and generated files can inadvertently capture environments or credentials. Never print full environments. Never create debug reports containing settings files. Never upload raw workspaces if they hold secret files.

Log masking is only a helper layer; it does not prevent code from reading and sending secrets over the network. Not providing secrets to untrusted jobs remains the primary control.

## 10. Securing Maven in the Build Environment

### 10.1. Maven `settings.xml`

Maven typically reads repository credentials from `settings.xml` under `<servers>`, with IDs matching repositories or mirrors. Keep this file outside the source repository and supply it only to jobs requiring those privileges.

Placeholder configuration example:

~~~xml
<settings>
    <servers>
        <server>
            <id>company-read</id>
            <username>READ_USER</username>
            <password>TOKEN_FROM_SECRET_STORE</password>
        </server>
    </servers>
</settings>
~~~

For pull request jobs, settings should hold only read-only credentials if private dependencies are genuinely needed. Release settings belong in a separate job after source review.

### 10.2. Maven Local Repository

Maven's default local repository usually lives in `~/.m2/repository`. This cache stores downloaded artifacts and can be shared across builds if runners share a user.

Never let untrusted jobs write into a local repository used by trusted release jobs without controls. Configure a dedicated local repository per job:

~~~bash
./mvnw -Dmaven.repo.local=/work/cache/m2-pr-123 clean verify
~~~

The path is an example. CI should allocate separate directories per job or trust class, control access permissions, and clean up at end of lifecycle.

### 10.3. Maven Core Extensions and Wrapper

Review `.mvn/extensions.xml`, POM extensions, and Maven Wrapper scripts/configs. Core extensions can load before the lifecycle starts. Wrapper scripts/JARs are bootstrap code and must be protected in code review.

Do not allow pull requests to alter wrappers or extensions and then run in a job holding release secrets. Validate wrapper changes from pull requests in a secret-free, isolated runner.

### 10.4. Separating `install` and `deploy`

`mvn install` installs artifacts into the local repository; `mvn deploy` uploads to a remote repository. Validation jobs typically only need `package`/`verify` or installing into an isolated local cache. `deploy` permissions belong strictly to release jobs.

## 11. Securing Gradle in the Build Environment

### 11.1. Gradle User Home and Caches

Gradle stores distributions, dependency caches, daemon state, init scripts, and some configurations in Gradle User Home, typically `~/.gradle`.

If multiple jobs share this directory, verify:

- Which jobs have write permission?
- Which jobs have read permission?
- Which init scripts are loaded?
- Is the cache shared across trust boundaries?
- Do daemons remain running after a job?

You can isolate Gradle User Home per job via `GRADLE_USER_HOME`:

~~~bash
GRADLE_USER_HOME=/work/gradle-home-pr-123 ./gradlew --no-daemon clean build
~~~

The example uses Unix-like shell syntax; on Windows, set environment variables per PowerShell/CI syntax. Isolating user home separates caches and init scripts, though it does not replace restricting process privileges.

### 11.2. Gradle Daemon

The Gradle daemon is a long-lived background process reused to speed up builds. Daemons retain state and run under the runner's user. Never share daemons across builds of differing trust levels or different users.

For untrusted jobs, use `--no-daemon` and ephemeral runners. Gradle may still spawn a single-use daemon depending on JVM argument requirements; what matters is that processes are not reused across trust boundaries and runners are destroyed after jobs.

After finishing on long-lived runners, daemons can be stopped with:

~~~bash
./gradlew --stop
~~~

Do not rely on `--stop` as the sole security boundary. Dedicated user homes, process isolation, and runner lifecycles are the primary controls.

### 11.3. Init Scripts and Gradle Properties

Check init scripts in Gradle User Home or passed via the command line. Init scripts can inject repositories, plugins, or alter build behavior outside repository source.

Do not share `gradle.properties` holding credentials or personal init scripts with jobs running untrusted code. Provide separate configuration files by trust level and avoid storing secrets in files readable by other jobs.

### 11.4. Distinguishing Dependency Cache and Build Cache

The dependency cache stores downloaded modules/metadata. The build cache stores task outputs. Both can be tainted if untrusted jobs have write access to shared caches.

Remote build caches should restrict write access. A common model is:

- Untrusted validation jobs read caches only or use isolated caches.
- Protected builds have write access to caches dedicated to protected branches.
- Release jobs consume outputs only from verified sources or build cleanly from scratch.

## 12. Protecting Artifacts and Outputs from Untrusted Jobs

Artifacts generated by pull requests are useful for viewing test reports or downloading previews, but should never automatically become release artifacts.

Risks:

- Artifacts containing executables or backdoors.
- Test reports leaking sensitive data.
- Outputs tampered with by malicious plugins.
- Artifacts colliding in name with release artifacts.
- Downstream jobs unsafely extracting archives into high-privilege workspaces.

Best practices:

- Tag artifacts with commit, job, and trust level.
- Never feed PR artifacts into release inputs.
- Rebuild from protected commits in clean runners.
- Verify digests and provenance before promotion.
- Validate archive contents and paths before extracting.
- Never allow untrusted jobs to write to release buckets/repositories.
- Store preview artifacts in an isolated, expiring area.

### 12.1. Promotion and Rebuilding

A release model can build artifacts from a reviewed commit, verify them, and promote the same artifact digest across environments. If an organization chooses to rebuild at the release stage, the build must use the exact same source commit and a controlled environment.

Never promote an artifact created by an untrusted job just because tests passed. Passing tests do not prove an artifact has no malicious behavior.

## 13. Controlling Repository and Plugin Sources

Build plugins and dependencies are external code. Download sources must be restricted and governed.

### 13.1. Internal Repository Managers

Repository managers can proxy/cache upstreams, enforce permissions, and audit access. Runners need only reach approved internal endpoints rather than numerous public repositories.

However, repository managers must be configured with:

- Appropriate upstream allowlists or policies.
- Internal namespaces blocked from falling back to public repositories.
- Separate read/write permissions.
- Immutable release artifacts.
- Audit logs and retention.
- Metadata/checksum/signature checks per policy.

### 13.2. Maven Repository Policy

Maven uses `repositories`, `pluginRepositories`, `settings.xml` mirrors, and `distributionManagement` for distinct purposes. Inspect mirrors and profiles to ensure plugins/dependencies resolve from approved sources.

Credentials in `servers` must match the exact IDs Maven uses. Never place tokens in POMs or URLs.

### 13.3. Gradle Repository Policy

Gradle has `pluginManagement.repositories`, `dependencyResolutionManagement.repositories`, project repositories, `buildscript.repositories`, and `publishing.repositories`. Use `repositoriesMode`, content filters, and `exclusiveContent` where appropriate to restrict sources for internal groups.

The plugins DSL may resolve plugin markers before implementation modules. When using internal repositories, verify both markers and implementations are served or plugin ID mappings are reviewed.

## 14. Wrappers and Build Tool Bootstrap

Wrappers run prior to many other build steps. If wrapper scripts/JARs or distribution URLs are modified, malicious code can execute right from the start.

### 14.1. Gradle Wrapper

Key files include:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

Verify distribution URLs and `distributionSha256Sum` when configured. When upgrading versions, verify distribution checksums from official/organization-trusted sources and review the entire diff of wrapper files.

### 14.2. Maven Wrapper

Maven Wrapper likewise has bootstrap scripts, properties, and wrapper components depending on distribution mode. Review wrapper changes, distribution URLs, and Maven distribution origins. If the organization uses a mirror, protect the mirror and verify distribution contents per policy.

### 14.3. Do Not Trust a Wrapper Just Because It Is in the Repository

A pull request can modify the wrapper. When running validation for a pull request, the new wrapper is still untrusted code. To test it safely, run on a secret-free runner with no write permissions to release resources.

## 15. Isolating Caches and State Between Jobs

Shared caches represent a critical trust boundary. If untrusted job A writes a cache and trusted job B reads it, job B can ingest data controlled by A.

Principles:

- Partition caches by trust level, project, and branch where needed.
- Never allow fork PRs to write to remote build caches shared with releases.
- Grant read-only cache access to validation jobs where appropriate.
- Allow only trusted jobs to write caches shared with releases.
- Never share Gradle daemons or workspaces across trust boundaries.
- Never copy local Maven repositories from untrusted jobs to releases without verification.
- Enforce retention and cleanup to prevent stale file accumulation.

Cache keys should reflect inputs affecting outputs. However, accurate keys do not solve the problem of an untrusted party having write access to a trusted party's cache. Read/write access control must still be designed separately.

## 16. Limiting Resources and Preventing Build Exhaustion on Runners

Untrusted code can cause overload without accessing any secrets:

- Forking thousands of processes.
- Creating huge files or infinite loops.
- Exhausting heap/native memory.
- Opening excessive sockets.
- Hogging CPU or threads.
- Running non-terminating tests.

Runners should enforce:

- Job timeouts.
- CPU and memory limits.
- Disk quotas.
- Process/thread limits.
- Network timeouts.
- Concurrency limits.
- Post-job cleanup.

Limits should suit realistic Java workloads so valid builds are not killed. For resource-heavy tasks, provide separate profiles with clear limits only for appropriate projects/branches.

## 17. Example Maven Configuration for Validation Jobs

A validation job can use a dedicated local repository and read-only settings. Example:

~~~bash
./mvnw -Dmaven.repo.local=/work/cache/m2-pr-123 clean verify
~~~

CI can supply a separate `settings.xml` via `-s`:

~~~bash
./mvnw -s /run/config/maven-readonly-settings.xml \
  -Dmaven.repo.local=/work/cache/m2-validation \
  -B clean verify
~~~

The settings file should contain only read-only credentials if private dependencies are needed. Never use release settings with deploy permissions in pull request jobs.

For releases, use a separate job checking out a protected commit, settings with scoped publish rights, and a protected signing service. Never reuse workspaces or local repositories writable by untrusted jobs.

## 18. Example Gradle Configuration for Validation Jobs

Gradle can use a dedicated Gradle User Home:

~~~bash
GRADLE_USER_HOME=/work/gradle-home-validation ./gradlew --no-daemon clean build
~~~

In CI, set the environment variable per platform syntax. If read-only repository credentials are required, inject only those variables in the validation job and withhold publish/signing tokens.

Repositories can be restricted in `settings.gradle.kts`:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyPublic"
            url = uri("https://repo.example.com/repository/maven-public/")
        }
    }
}
~~~

This example centralizes dependency repositories. Plugin repositories still need separate configuration in `pluginManagement`. If the build uses global init scripts, inspect and control them inside runner images.

## 19. Securing Remote Services and Cloud Identities

Build jobs sometimes need cloud access to fetch test data, push images, or deploy. Never grant broad roles just to make one task work.

Best practices:

- Use a separate identity per pipeline/job.
- Scope permissions by resource, action, and environment.
- Prefer workload identity/OIDC with strict trust conditions when supported by the platform.
- Avoid storing long-lived cloud keys on runners.
- Never grant untrusted PRs identities with deploy rights.
- Restrict access to cloud VM/container metadata endpoints unless needed.
- Audit token issuance and service access.

If a build requires Docker for integration tests, consider managed test containers/services or dedicated runners. Never automatically mount the host Docker socket into every build job.

## 20. Monitoring Build Process Behavior

Least privilege reduces permissions, yet behavioral visibility remains necessary. Useful signals:

- Which processes are spawned.
- Network destinations and outbound data volume.
- Files read/written outside the workspace.
- Resolved repositories and plugin versions.
- Produced artifacts and their digests.
- Which secrets were granted to the job.
- From which commit/branch/workflow the job ran.

CI logs should capture enough metadata for investigation without logging secrets. Network egress logs, runner audits, repository audits, and artifact provenance help connect events into a timeline.

Not every unusual network connection or file access is malicious; legitimate plugins may download dependencies or write caches. Compare against expected behavior and reviewed changes.

## 21. Procedure When Suspecting Untrusted Code Escalated Privileges

If a pull request build job is found to have read secrets, written to release caches, or accessed unexpected resources:

1. Halt the job and prevent downstream jobs from consuming its outputs.
2. Preserve logs, commit, workflow identity, runner identity, and artifact digests.
3. Revoke/rotate credentials that could have been accessed.
4. Inspect audit logs of repositories, cloud accounts, signing services, and CI.
5. Identify which caches, artifacts, workspaces, or runners may be tainted.
6. Purge or quarantine suspected caches/outputs per incident response procedures.
7. Provision a clean runner and rebuild from a trusted commit.
8. Verify artifact digests, signatures, SBOMs, and provenance.
9. Fix the permission, workflow trigger, or secret scope that exposed the gap.
10. Document root cause and audit similar pipelines.

Never sign or publish an artifact produced in a potentially compromised build until origin and integrity are verified.

## 22. Reference Privilege Model

| Activity | Dependency Read | Shared Cache Write | Signing | Release Publish | Cloud Deploy |
|---|---:|---:|---:|---:|---:|
| Pull request from fork | None or minimal read-only | No | No | No | No |
| Unmerged internal pull request | Read-only | Isolated cache or read-only | No | No | No |
| Protected branch validation | Read-only | Can write protected cache | No | No | No |
| Release build | Read-only | Per policy | Via signing service | Only when approved | Not by default |
| Deploy job | Only required parts | Not needed by default | Not needed by default | Not needed by default | Environment-scoped role |

This table is a design template, not a mandatory matrix. Some projects need special permissions for testing or preview deployments; in those cases, constrain permissions to dedicated resources and short lifetimes.

## 23. Checklist for Pull Request and Release Pipelines

Before running untrusted pull requests:

- [ ] Runners use non-administrative users.
- [ ] Workspaces and caches are isolated from release jobs.
- [ ] No signing keys or release tokens are provided.
- [ ] Dependency credentials, if needed, are read-only.
- [ ] Docker sockets, SSH keys, and personal home directories are not mounted.
- [ ] Network egress is restricted as needed.
- [ ] Wrappers, plugins, and build scripts are treated as untrusted code.
- [ ] Jobs have timeouts and resource quotas.
- [ ] Artifacts/reports are stored in isolated areas bound to commit/job.

Before releasing:

- [ ] Source comes from a reviewed protected commit/tag.
- [ ] Release jobs run on clean runners with separate trust boundaries.
- [ ] Publish and signing credentials are granted only in required jobs.
- [ ] Dependency/plugin versions and repository policies are controlled.
- [ ] Caches/outputs from untrusted jobs are not used as trusted inputs.
- [ ] Artifact digests, SBOMs, and provenance are stored.
- [ ] Signatures/checksums are verified.
- [ ] Artifacts are published under immutable versions.
- [ ] Audit logs contain no secrets.

## 24. Key Takeaways

- Maven/Gradle plugins, build scripts, tests, annotation processors, and shell tasks can run code with the build process's privileges.
- Pull requests can alter build logic and CI workflows, not just application source code.
- Classify sources by trust level: forks, unreviewed pull requests, protected branches, and releases.
- Use dedicated users, ephemeral runners, isolated workspaces, and least-privilege filesystem permissions.
- Restrict network egress and avoid mounting Docker sockets or personal home directories unnecessarily.
- Never supply release/signing secrets to jobs executing untrusted code.
- Separate dependency read, cache write, publish, and deploy credentials.
- Isolate Maven local repositories, Gradle User Homes, daemons, and remote build caches across trust boundaries.
- Review wrapper, init script, extension, plugin, generator, and repository changes.
- Promote artifacts only from verified protected builds; passing tests do not prove an artifact is safe.
- Enforce CPU, memory, disk, process, and time limits to curb malicious or buggy builds.
- Store digests, SBOMs, provenance, and audit metadata for artifact traceability.

Restricting build process privileges limits damage when a plugin, dependency, or pull request change behaves unexpectedly. Separate jobs by trust level, inject credentials just in time with minimal scope, isolate workspaces and caches, constrain filesystems and networks, and permit signing or publishing only in protected release pipelines. When these boundaries are clearly designed, validation builds can compile and test new code without simultaneously holding control over releases or critical infrastructure.
