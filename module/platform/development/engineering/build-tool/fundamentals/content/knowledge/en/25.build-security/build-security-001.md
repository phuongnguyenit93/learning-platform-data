# Risks from Libraries, Plugins, and Scripts Executed During Build

Java builds are not just the process of compiling source code. Maven and Gradle also read build scripts, load plugins, run annotation processors, execute code generators, invoke custom tasks, run tests, and can launch shell commands. These components typically run with the privileges of the account executing the build. In CI, that account may be able to read internal source code, retrieve secrets, access the network, write artifacts, and use shared caches.

Therefore, a library or plugin added to a build can create greater risk than adding a library that is only called by the application at runtime. Plugins, build extensions, annotation processors, and scripts can execute code during the build process itself. If such a component is compromised, a malicious build script can read environment variables, tamper with artifacts, steal credentials, or exfiltrate data.

This lesson explains the build execution surface, software supply chain attack types, how to control plugins and dependencies, protect credentials, isolate CI, and verify artifacts. The examples focus on Maven and Gradle.

## 1. Why Should a Build Be Treated as a Code Execution Environment?

A build tool receives input from many sources:

- Build files and scripts managed by the project.
- Plugins downloaded from a plugin portal or artifact repository.
- Plugin dependencies and build extensions.
- Annotation processors and compiler plugins.
- Shell, PowerShell, or executable scripts invoked by tasks.
- Test code and integration tests.
- Code generators, formatters, linters, and analysis tools.
- Init scripts, Maven extensions, and global configuration on the build machine.

These components can run code during the build. For example, a Gradle plugin can declare tasks and execute task logic; a Maven plugin can run a Mojo in the lifecycle; an annotation processor runs in the compiler process; tests run test code and the code invoked by the tests.

High-level diagram:

~~~text
CI runner / developer machine
        |
        v
Maven or Gradle
        |
        +--> Build scripts, settings, extensions
        |
        +--> Plugins and plugin dependencies
        |
        +--> Compiler, annotation processors, generators
        |
        +--> Tests and integration tests
        |
        +--> Shell commands / executables invoked by tasks
        |
        v
Source, artifacts, cache, credentials, network
~~~

A plugin can access the resources that the build process is granted permission to access. If a build runs under an account with permissions to read private repositories, cloud credentials, or signing keys, plugin code can attempt to use those permissions. The build tool does not automatically make every plugin safe code just because the plugin is declared in a configuration file.

## 2. Distinguishing Runtime Dependencies from Build-Time Dependencies

Not every dependency has the same execution time or the same risk level.

| Component | When Used | Ability to Execute Code During Build |
|---|---|---|
| Application runtime library | When the application runs | Usually does not run merely by being resolved; may be loaded by tests or tasks |
| Compile API library | At compile time or when code references the API | The JAR itself is usually read for type checking; associated annotations/processors may run |
| Maven/Gradle plugin | When the build tool loads or invokes the plugin | Yes; plugin code runs in the build environment |
| Build extension | When the build tool initializes | Yes; can run very early |
| Annotation processor | During compilation | Yes; the processor is code running in the compiler process |
| Test dependencies and test code | When running tests | Yes; tests and test libraries are executed |
| Code generator | When the generate task/phase runs | Yes; the generator can read/write files and access the system |
| Shell script/task command | When the task is invoked | Yes; the command runs with the runner's privileges |

A dependency being only on the runtime classpath does not mean it automatically executes during the build. However, tests, plugins, or generators can actively load it. Conversely, plugins and annotation processors often execute even though the final application does not contain them.

When assessing risk, you need to know which configuration/classpath a component is resolved into, which tasks use it, and what privileges that process currently holds.

## 3. Plugins and Build Extensions Have High Privileges

Plugins are typically trusted to automate compilation, testing, packaging, deployment, or quality checks. To perform that work, a plugin can read the build model, access files, launch processes, call network APIs, or create other tasks.

For example, a plugin can:

- Read source code and resources.
- Read build configuration, the dependency graph, and environment variables.
- Write files into the build directory or other locations the process has permission to access.
- Run compilers, test runners, or shell commands.
- Call external repositories or services.
- Perform artifact uploads.
- Read credentials provided to the build.

Actual permissions depend on the operating system, container, account, sandbox, and runner configuration. You should not assume a plugin is only allowed to modify the build directory.

### 3.1. Maven Plugins and Extensions

Maven plugins are invoked during the lifecycle or by direct goal execution. For example, Compiler Plugin, Surefire Plugin, JAR Plugin, Shade Plugin, and Deploy Plugin are all code running inside the Maven process.

Maven also has extensions loaded during initialization, for example:

- Build extensions declared in the POM via the extension mechanism.
- Core extensions in the `.mvn/extensions.xml` file.
- Extensions provided via the Maven distribution or global configuration.

Extensions can affect how Maven builds the project model, resolves dependencies, or executes the lifecycle. Because they are loaded early, extensions must be carefully reviewed as high-privilege executable components.

### 3.2. Gradle Plugins and Init Scripts

Gradle plugins are loaded from the plugins DSL, the buildscript classpath, or convention plugins. Plugins can register tasks, configure projects, and execute logic in task actions.

In addition to the repository's build files, Gradle also has init scripts. An init script can be placed in the user configuration directory or passed via the command line. It can change repositories, inject plugins, configure enterprise services, or affect multiple builds on that machine.

An unreviewed init script can cause a build to run differently from what the source repository shows. When diagnosing a build on an unfamiliar machine or a runner using a custom image, you should check both init scripts and global Gradle configuration.

## 4. Build Supply Chain Attack Patterns

### 4.1. Dependency Confusion

Dependency confusion occurs when a build fetches a package with the same name from an unintended source. For example, an organization has an internal module named `com.example:payments-core`, but the repository configuration allows downloading a module with the same coordinates from a public repository. If the resolution policy or repository order is not controlled, an attacker can publish a package with the same name and a higher selected version, or exploit lookup rules.

Mitigations:

- Specify which repositories are allowed to serve internal groups.
- Use `exclusiveContent` or appropriate content filters.
- Prevent internal packages from falling back to public repositories.
- Centralize repositories through the organization's repository manager.
- Monitor the coordinates, versions, and origins of resolved modules.

### 4.2. Typosquatting and Fake Packages

An attacker can publish a package with a name similar to a popular dependency or an internal name, hoping a developer mistypes the group or artifact. The fake package can contain code that steals credentials or modifies artifacts.

Check coordinates from official documentation or the vendor's source repository. For a new dependency, verify the publisher, release history, official repository, and checksums/signatures if available. Do not add a dependency solely based on a search result or a similar-looking name.

### 4.3. Compromised Maintainer or Publishing Account

A legitimate package can have a malicious version published if a maintainer account, publish token, or release pipeline is hijacked. The coordinates remain correct and the version looks valid, but the artifact contents have changed.

Useful countermeasures include:

- Verifying checksums/signatures against a trusted source.
- Pinning versions and locking the dependency graph.
- Monitoring unusual changes in new versions.
- Checking provenance and release sources.
- Restricting publish permissions and protecting maintainer accounts.
- Not automatically upgrading all dependencies to new versions without control.

### 4.4. Malicious Plugins or Build Scripts

A plugin can perform actions beyond its advertised purpose. A build script can also contain tasks that invoke a shell, download executables, or execute code fetched from the network.

Examples of risks:

- A task sends environment variables to an external endpoint.
- A plugin modifies a JAR file after signing.
- A script changes repositories to download dependencies from another source.
- A task collects source code or system information.
- A build step adds a backdoor into generated source or resources.

This is why changes to build files, plugin versions, init scripts, and CI scripts must be reviewed just like regular source code.

### 4.5. Compromised Transitive Dependencies

A plugin can pull in many other dependencies. A transitive dependency can be compromised even if the direct plugin appears trustworthy. Therefore, checking only the top-level plugin name is not enough.

Inspect the dependency graph of plugins/build logic when tools support it, restrict source repositories, pin versions, and use dependency verification. For critical plugins, monitor transitive dependencies as well and update in a controlled manner.

## 5. Annotation Processors and Code Generators Are Also Executable Code

Annotation processors run during compilation to read annotations, analyze types, and generate source files/resources. Processors can run Java code with the privileges of the compiler process.

A trusted processor can help generate mappers, metamodels, or boilerplate. A malicious processor can read files, access the network, or write unwanted data.

Similarly, a code generator can be:

- A Maven/Gradle plugin.
- A Java application launched by a task.
- An external executable.
- A script that downloads or generates code.
- A tool generating clients from OpenAPI/Protocol Buffers/schemas.

Questions to answer when adding a processor/generator:

1. Who publishes the tool and where is its source code?
2. Which version is used and is the version pinned?
3. From which repository is the tool downloaded?
4. In which process does it run and what privileges does it have?
5. What inputs does it read and which output directory does it write to?
6. Can it run offline or in a sandbox?
7. Is generated output reviewed and checked in CI?

Do not treat generated source as harmless just because it is generated automatically. It will be compiled and can end up in the final artifact.

## 6. Scripts in Builds and CI

Scripts are often treated as glue code, yet they can run with the full privileges of the runner. Shell commands, PowerShell, `Exec` tasks, npm commands, or custom executables are all execution surfaces.

Example Gradle `Exec` task:

~~~kotlin
tasks.register<Exec>("generateNativeResources") {
    commandLine("tools/generate-resources", "--input", "schema")
}
~~~

Similarly, Maven can invoke executables via specialized plugins. During review, you need to know where the executable comes from, its checksum/version, the arguments passed to it, and the outputs it can modify.

CI scripts can also:

- Check out source code from a pull request.
- Download external tools or actions/plugins.
- Launch tests and builds.
- Read secrets to publish.
- Package, sign, and upload artifacts.

If an untrusted contribution can modify a script and then run in a job that holds release secrets, an attacker can steal secrets before the artifact is even created. Separate pull request validation jobs from high-privilege release jobs.

## 7. Repositories and Plugin/Dependency Sources

Repository configuration determines where the build fetches code from. An added repository can become a source of code that executes during the build.

### 7.1. Maven

Maven distinguishes between:

- `repositories` for project dependencies.
- `pluginRepositories` for Maven plugins.
- `mirrors` in `settings.xml` to route requests through another repository.
- `distributionManagement` for publication.

Credentials are typically configured in `settings.xml` and matched by server ID. If a repository mirror replaces the original endpoint, determine which credential ID Maven uses.

Organizations should prefer a repository manager with upstream controls, access control, caching, and auditing. Individual projects should not be allowed to arbitrarily add unreviewed public repositories, especially when the project has internal dependencies.

### 7.2. Gradle

Gradle has distinct repository sources:

- `pluginManagement.repositories` for the plugins DSL.
- `dependencyResolutionManagement.repositories` or project repositories for dependencies.
- `buildscript.repositories` for the legacy buildscript classpath.
- `publishing.repositories` for uploads.

A plugin marker artifact may be resolved before the implementation module. When using an internal repository, ensure both the marker and the implementation can be found or have explicit mapping.

Gradle provides content filters and `exclusiveContent` to restrict which groups/modules are allowed from which repositories. Use these rules to separate internal and public namespaces.

### 7.3. HTTP Does Not Secure the Download Source

Do not use unencrypted HTTP for repositories containing plugins or dependencies. HTTPS protects the connection and authenticates the server via its certificate, but does not by itself prove that a package is safe. Combine TLS with artifact verification, repository controls, and provenance.

## 8. Pinning Versions and Managing the Dependency Graph

Dynamic versions such as `latest`, plus versions, or wide ranges can cause builds to resolve different contents over time. That makes builds hard to reproduce and increases the risk of picking up a new malicious release without any visible source changes.

Example Gradle dependency with a fixed version:

~~~kotlin
dependencies {
    implementation("com.example:customer-api:2.4.1")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>customer-api</artifactId>
    <version>2.4.1</version>
</dependency>
~~~

Pinning versions specifies the desired version, but does not guarantee the artifact at those coordinates has not been altered. Combine version pinning with release immutability, checksum/signature verification, and repository policies.

### 8.1. Maven Dependency Management

Maven BOMs and `dependencyManagement` help centralize versions so modules use the same set of dependencies. Plugin versions should be managed in `pluginManagement`, rather than letting plugin versions vary implicitly by environment.

Example:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

When using a parent POM, inspect the effective POM to see the final plugin versions. Not every plugin is declared directly in a child POM.

### 8.2. Gradle Version Catalogs and Dependency Locking

Version catalogs help centralize coordinates and versions:

~~~toml
[versions]
jackson = "2.17.2"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
~~~

Dependency locking records the resolved versions for locked configurations:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then generate/update the lock state using the appropriate Gradle task, review the lockfile changes, and commit them. Locking makes the selected versions reproducible; it does not verify JAR contents if a repository replaces the file at the same coordinates.

## 9. Dependency Verification and Checksums

Gradle dependency verification can verify checksums or signatures of dependencies declared in verification metadata. When an artifact changes unexpectedly, the build can fail instead of silently accepting new content.

A common workflow:

1. Enable dependency verification in Gradle.
2. Generate initial metadata from dependencies verified through a trusted source.
3. Review the recorded checksums/signatures.
4. Commit the verification metadata.
5. When upgrading a dependency, verify the changes and then intentionally update the metadata.

Do not accept every new checksum just because Gradle suggests updating it. If an artifact has changed, verify the reason, origin, and release before trusting it.

Maven can also be integrated with checksum checks, signatures, or repository manager policies. Specific mechanisms depend on tooling and infrastructure; simply enabling HTTPS does not replace integrity verification.

### 9.1. What Do Checksums and Signatures Prove?

A checksum tells you whether a file's contents match a trusted digest. If an attacker can replace both the artifact and the checksum on the same unprotected source, the checksum does not prove the publisher.

A digital signature binds content to the signer's private key. Consumers still need to trust the public key/certificate and check its status/trust chain according to policy.

Do not use a digest fetched from the suspicious source itself as independent proof. Obtain checksum/signature metadata from a trusted release source or an organization-managed verification process.

## 10. Protecting Credentials and Secrets in Builds

Builds may need credentials to download private dependencies, publish artifacts, sign JARs, or access the cloud. Secrets are often provided via environment variables, settings files, or a CI secret store.

If a malicious plugin or script runs in the same process/job, it can read any secret that the process is permitted to access. Storing secrets in environment variables does not isolate them from plugins.

### 10.1. Separating Privileges by Job

Pipelines should be separated:

~~~text
Pull request from untrusted branch
        |
        v
Build + test without release secrets
        |
        v
Review / merge into protected branch
        |
        v
Release job with minimal publish permissions
        |
        v
Sign and upload artifact
~~~

Do not provide signing keys, publish tokens, or cloud administrator credentials to jobs running arbitrary code from external pull requests. If tests need credentials to access a service, use dedicated low-privilege credentials and test data.

### 10.2. Do Not Put Secrets in Build Files

Do not write real credentials in:

- `pom.xml`.
- `build.gradle` or `build.gradle.kts`.
- `settings.gradle` or `settings.gradle.kts`.
- Committed `gradle.properties`.
- Shell/PowerShell scripts.
- Source code or resources.
- Repository URLs containing username/password.

Use the CI secret store or dedicated uncommitted configuration files. With Maven, `settings.xml` can be placed in a user/CI location and use a server ID. With Gradle, values can be read from environment variables or CI credential injection mechanisms.

Gradle example:

~~~kotlin
publishing {
    repositories {
        maven {
            url = uri("https://repo.example.com/releases")
            credentials {
                username = providers.environmentVariable("REPO_USER").orNull
                password = providers.environmentVariable("REPO_TOKEN").orNull
            }
        }
    }
}
~~~

This snippet shows how to read secrets from the environment; the pipeline must ensure the variables are provided only at publish time. Never print credential values for diagnostics.

### 10.3. Limiting Secret Scope and Lifetime

A normal test build does not need permission to delete packages, administer repositories, or release to production. Use separate tokens for each purpose:

- Read-only dependency access.
- Snapshot publishing.
- Release publishing.
- Signing.
- Deploying to test environments.

Prefer short-lived, narrowly scoped, revocable tokens. When you suspect a plugin/script has read a secret, revoke or rotate the relevant credentials and inspect logs/audit trails per organizational procedures.

## 11. Isolating Builds and Reducing Runner Privileges

Builds should run in an environment with the least privileges necessary. Isolation helps limit damage if a plugin or script is compromised.

Control layers can include:

- Running under a dedicated user without administrator/root privileges.
- Using containers or ephemeral VMs for jobs.
- Limiting filesystem mounts to what is necessary.
- Not mounting personal home directories or SSH keys into untrusted jobs.
- Restricting network egress if the build does not need arbitrary access.
- Separating caches between trusted projects/groups and untrusted pull requests.
- Destroying runners after jobs or cleaning workspaces according to policy.
- Not sharing daemons or process state across different trust boundaries.
- Providing publish permissions only in protected release jobs.

Containers are not absolute sandboxes. If a container runs privileged, mounts the Docker socket, mounts the host filesystem, or holds powerful credentials, code inside can still affect the host/infrastructure. Evaluate the actual configuration.

### 11.1. Do Not Run Builds with High Privileges

Avoid running Maven/Gradle as administrator/root just to fix permission errors. Fix permissions on the workspace, cache, or output directory following the principle of least privilege.

If a build needs to write to system directories or modify global tool installations, revisit the pipeline design. Normal builds should write only to the workspace and the user's dedicated cache directory.

### 11.2. Network Egress

Plugins can open outbound connections if the runner allows it. Restricting outbound network access to required repositories/services reduces the ability to exfiltrate data and download unapproved executables.

A common model is allowing the runner to access only an internal repository manager, while the repository manager proxies approved upstreams. For jobs needing to call other services, open access by specific hostname/port and monitor it.

## 12. Caches and Cross-Build Contamination Risks

Caches speed up builds, but can introduce risk if multiple trust boundaries share a cache.

Examples:

- An untrusted job writes data into a cache that a trusted release job reuses.
- A dependency cache holds a replaced artifact or unwanted metadata.
- A remote build cache allows an untrusted party to write outputs that a trusted party reads.
- A workspace retains files created by a previous job.
- Global Gradle init scripts or Maven settings alter resolution.

Countermeasures:

- Partition caches by project or trust level.
- Restrict write permissions on the remote build cache.
- Allow only trusted jobs to write to shared caches.
- Do not use outputs from untrusted jobs for releases without regenerating/verifying them.
- Clean workspaces or use ephemeral runners.
- Review cache configurations and init scripts.

The dependency cache and the build output cache are two different concepts. Both downloaded artifacts and shared task outputs must be protected.

## 13. Wrappers and Build Tool Distributions

Maven Wrapper and Gradle Wrapper help a project select a consistent build tool version. However, wrapper scripts and distribution URLs are also inputs that must be trusted.

### 13.1. Gradle Wrapper

Typical files:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

Wrapper properties specify the distribution URL and can declare `distributionSha256Sum` to verify the checksum of the downloaded distribution.

When upgrading Gradle:

1. Use a reviewed version upgrade process.
2. Verify the distribution URL points to the official source or a mirror trusted by the organization.
3. Verify the checksum against a trusted independent source.
4. Review changes to wrapper scripts, JAR, and properties.
5. Run the build on clean CI before merging.

Do not merely change the version string while ignoring an unusual wrapper JAR or script. The wrapper is code executed before the project's build scripts run.

### 13.2. Maven Wrapper

Maven Wrapper also contains scripts, wrapper properties, and optionally a wrapper JAR depending on the distribution mode. Inspect the distribution URL, wrapper configuration, and the origin of wrapper components.

When updating Maven Wrapper, use the official plugin/command according to project procedure, review the diff, and confirm that the Maven distribution is downloaded from a trusted source. If the organization mirrors the Maven distribution, that endpoint must be governed and protected accordingly.

## 14. Reviewing Build File Changes Like Source Code Changes

A pull request that modifies build configuration can change executed code or dependency download sources. Notable changes include:

- Adding or changing plugins.
- Upgrading plugin versions.
- Adding repositories or changing repository URLs.
- Modifying mirrors, content filters, or `exclusiveContent`.
- Adding annotation processors.
- Adding Gradle init scripts or Maven extensions.
- Adding `Exec` tasks or shell scripts.
- Changing the wrapper version or distribution URL.
- Modifying dependency verification or lockfiles.
- Adding upload, signing, or secret-reading steps.

Reviewers should ask:

1. Why is this change needed?
2. Where does the plugin/tool come from and who maintains it?
3. Is the version pinned?
4. What components will execute during the build?
5. What filesystem, network, or credential permissions does it require?
6. Does it add repositories or change dependency sources?
7. Does it alter output artifacts or publications?
8. Are there tests/CI checks confirming the new behavior?

Do not merge a build script change just because it makes the build pass. Understand the code and privileges that the change introduces into the pipeline.

## 15. Maven: Practical Control Points

### 15.1. Pin Plugin Versions

Use `pluginManagement` to manage versions centrally and declare explicit versions for plugins. Avoid letting plugins pick versions implicitly or update outside the review process.

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

### 15.2. Restrict Repositories with Settings and Mirrors

Organizations can force dependencies and plugins through an internal repository manager using mirrors in `settings.xml`. This helps control upstreams, auditing, and caching. The configuration must include the repositories actually needed and not accidentally route all requests to an endpoint missing plugins.

Do not put secrets directly in the POM. Use server IDs and credentials in a protected settings file.

### 15.3. Control Extensions

Review `.mvn/extensions.xml` and extension configurations in the POM. Extensions are loaded early and can affect the entire build. Only use extensions that are necessary and have clear provenance/versions.

### 15.4. Inspect Plugin Graphs and Effective Configuration

Maven can display a project's dependency tree using the Dependency Plugin. A plugin's dependency graph may require dedicated tools or logs depending on the plugin. Use the effective POM/settings to determine the actual plugins, repositories, and profiles in effect.

Not every Maven plugin setup has a comprehensive lockfile mechanism equivalent to Gradle dependency locking. Therefore, pinning plugin versions, controlling repositories, and verifying artifacts are essential measures.

## 16. Gradle: Practical Control Points

### 16.1. Pin Plugin and Dependency Versions

Declare explicit plugin versions in the plugins DSL or in managed convention plugins. Use version catalogs for dependencies and dependency locking to fix resolved versions.

### 16.2. Centralize Repositories

Place repository policies in settings when appropriate. Use `repositoriesMode` to prevent subprojects from arbitrarily adding repositories. Use content filters and `exclusiveContent` for internal namespaces.

### 16.3. Enable Dependency Verification

Manage verification metadata in the source repository. When updating dependencies, verify digests/signatures from a trusted source before updating the metadata file.

### 16.4. Review Init Scripts and Convention Plugins

Convention plugins help standardize builds across an organization, but they are also code running in the build. Review the source, version, repository, and publish permissions of convention plugins. Check init scripts on runners and in user home directories, especially when local and CI builds behave differently.

### 16.5. Protect the Remote Build Cache

If using a remote build cache, restrict write permissions to trusted builds and restrict read permissions per policy. Never allow untrusted pull requests to write to a cache that the trusted release pipeline uses as a source of verified outputs.

## 17. SBOM, Provenance, and Attestations

An SBOM (Software Bill of Materials) lists the software components in a product. It helps security teams know which dependencies and versions an artifact contains and aids impact assessment when vulnerabilities arise.

Provenance describes how an artifact was created—from which source/commit, by which builder, and through which process. Attestations can bind provenance information to an artifact in a verifiable way.

Useful information in a release:

- Source repository and commit/tag.
- JDK and build tool versions.
- Plugin and dependency versions.
- Build workflow/runner identity.
- Artifact digest.
- SBOM.
- Signatures or attestations.

An SBOM does not by itself prove dependencies are safe; it helps with inventory and traceability. Provenance does not by itself guarantee the source is non-malicious; it helps verify the origin and process that produced the artifact. These must be combined with reviews, verification, vulnerability scanning, and release access controls.

## 18. Vulnerability Scanning and Dependency Monitoring

A dependency vulnerability scanner can compare coordinates/versions against a vulnerability database. Tools can run in CI and report CVEs or policy violations.

Vulnerability scanning cannot detect every malicious behavior. A package can have no known CVEs and still be compromised or intentionally contain unwanted behavior. Conversely, a dependency having a CVE does not mean every usage is exploitable.

Combine:

- Vulnerability scanning.
- License policy if required by the project.
- Dependency verification.
- SBOM and provenance.
- Monitoring upstream security advisories.
- Reviewing dependency changes.
- Controlled updates and compatibility testing.

For plugins running in the build, prioritize reviewing both the security posture of the plugin and the dependency graph it pulls in.

## 19. Safe Plugin/Dependency Upgrade Workflow

When adding or upgrading a plugin/library:

1. Identify the functionality actually needed and whether an organization-approved tool can be used.
2. Verify exact coordinates, publisher, official repository, and release history.
3. Check whether it is a plugin executing code during the build or a runtime-only dependency.
4. Read release notes and security advisories.
5. Pin a specific version; update lockfiles if the project uses dependency locking.
6. Verify checksums/signatures or dependency verification metadata.
7. Review transitive dependencies and source repositories.
8. Run in CI without release secrets first.
9. Inspect generated source, task outputs, and artifact diffs.
10. Grant publish/signing permissions only in protected release jobs.

If a new dependency requires broad network or filesystem access, determine why and restrict runner privileges accordingly.

## 20. Investigating a Suspected Malicious Plugin or Script

If a build exhibits abnormal behavior, preserve evidence and isolate it before re-running in a high-privilege environment.

Warning signs:

- The build starts calling unfamiliar hostnames.
- A new plugin/task reads many files outside the workspace.
- Artifacts contain unexplained files or bytecode.
- Environment variables or credentials appear in logs.
- The wrapper, init script, or Maven extension changed without clear reason.
- Dependency versions or repositories changed outside a pull request.
- A build task downloads undeclared executables.
- The runner spawns abnormal processes or network connections.

Investigation procedure:

1. Save logs, commit hash, artifact digest, and runner/job identity.
2. Pause release jobs or revoke publish permissions if there are signs of credential exposure.
3. Do not re-run the suspicious build with signing keys or production secrets.
4. Compare build files, wrapper, init scripts, extensions, and dependency lock/verification metadata against a trusted commit.
5. Identify which plugin/task executed and its corresponding network/filesystem access.
6. Check repository audit logs, CI logs, and secret access audits if available.
7. Rotate credentials that could have been accessed.
8. Rebuild the artifact from a trusted source commit on a clean runner.
9. Verify digests, signatures, SBOM, and provenance before re-releasing.

If the component causing the behavior has not been identified, do not continue releasing artifacts from that pipeline.

## 21. Example Least-Privilege Pipeline Model

A pipeline can be separated into stages:

~~~text
Pull request validation
  - Checkout source
  - Resolve dependencies read-only
  - Compile and test
  - Static analysis
  - No signing/release secrets
          |
          v
Protected branch build
  - Source from reviewed commit
  - Clean runner
  - Dependency verification
  - Build artifact
  - Generate SBOM/provenance
          |
          v
Release approval / policy gate
          |
          v
Release job
  - Minimal publish credentials
  - Signing key via secure service
  - Sign artifact
  - Verify signature/checksum
  - Publish immutable version
          |
          v
Archive logs, SBOM, provenance, digests
~~~

This model prevents untrusted code from pull requests from running in jobs with signing or release publish permissions. Exact implementation depends on the CI provider, but the principle of stage-based privilege separation still applies.

## 22. Common Security Misconfigurations

| Configuration or Behavior | Risk | Remediation |
|---|---|---|
| Unpinned plugin versions | Build may load different code over time | Pin versions and review upgrades |
| Public repository allowed to serve internal groups | Dependency confusion | Use `exclusiveContent`/repository policies |
| Release secrets present in pull request jobs | Malicious scripts/plugins can steal secrets | Separate jobs and privileges |
| Shared writable cache between untrusted and release jobs | Cache poisoning | Partition caches and restrict write permissions |
| Unverified wrapper distribution | Build tool bootstrap can be replaced | Review wrapper and verify checksum |
| Disabling TLS or checksum verification | Source/contents are unverified | Restore verification and fix trust chain |
| Unmanaged init scripts | Build altered outside repository | Manage and audit init scripts |
| Running builds as root/admin | Increases blast radius | Use a dedicated, least-privilege user |
| Task downloads and runs arbitrary executables | Code execution outside reviewed dependency graph | Pin source/version/digest and restrict network |
| Unlocked dependency graph | Selected versions can change | Lock dependencies and review changes |
| Not storing SBOM/provenance | Hard to trace components and build origin | Generate and store release metadata |

## 23. Practical Checklist for Development Teams

Before merging build changes:

- [ ] Plugins, extensions, processors, and generators have clear origins.
- [ ] Plugin/tool versions are pinned.
- [ ] New repositories are reviewed and have appropriate policies.
- [ ] Dependency graph/lockfile/verification metadata are updated intentionally.
- [ ] No secrets are added to source or build files.
- [ ] Scripts/tasks only read and write necessary paths.
- [ ] Unverified executables are not downloaded and executed.
- [ ] Wrapper changes are reviewed.
- [ ] Tests and builds succeed on a clean runner.

Before releasing:

- [ ] Source commit and release tag are identified.
- [ ] Build runs on a protected runner.
- [ ] Pull request jobs do not hold release permissions.
- [ ] Dependency verification and policy scans have run.
- [ ] Artifact digest, SBOM, and provenance are stored.
- [ ] Artifacts are signed using a key-protection process.
- [ ] Signatures/checksums are verified prior to publishing.
- [ ] Release versions are published under an immutability policy.
- [ ] Logs and metadata contain no secrets.

A checklist is a tool to assist review. The required level of control depends on source sensitivity, pipeline privileges, and how the product is distributed.

## 24. Key Takeaways

- Plugins, build extensions, annotation processors, generators, tests, and shell tasks can execute code during the build.
- Build code typically runs with the runner account's privileges, which may include source, network, cache, and credentials.
- Runtime dependencies and build-time executable dependencies have different execution times; distinguish configurations/classpaths.
- Dependency confusion, typosquatting, maintainer compromise, and malicious plugins are all supply chain risks.
- Maven plugins/extensions and Gradle plugins/init scripts must be reviewed like executable code.
- Pinning versions, locking the dependency graph, and verifying checksums/signatures help control artifact changes.
- Repository policies and content filters help prevent internal packages from being fetched from unwanted public sources.
- Do not provide signing keys or release tokens to jobs running untrusted code.
- Isolate runners, restrict filesystem/network permissions, and partition caches to reduce blast radius.
- Wrapper distributions, CI scripts, and generated sources are also part of the surface that needs protection.
- SBOM and provenance support inventory/traceability, but do not replace reviews and verification.
- When build compromise is suspected, preserve evidence, protect/revoke credentials, and rebuild artifacts in a clean environment.

A build tool can execute many kinds of code before the application runs. Securing a build therefore means controlling who supplies plugins/scripts, where that code runs, what privileges it is granted, which sources dependencies come from, and how the final artifact is verified. When version pinning, repository management, secret protection, runner isolation, and provenance storage are applied consistently, the pipeline significantly reduces the chance that a compromised component affects source code, credentials, or releases.
