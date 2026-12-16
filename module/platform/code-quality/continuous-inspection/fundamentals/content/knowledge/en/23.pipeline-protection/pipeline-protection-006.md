# Controlling Plugin Sources, Scanners, and Dependency Versions

Continuous code quality inspection pipelines do not only run project source code. During builds and analysis, pipelines also download and execute build plugins, scanners, libraries, actions, container images, and many transitive dependencies. Every additional component can affect inspection results, build reproducibility, and software supply-chain security.

If a pipeline downloads plugins from unclear sources, uses floating versions, or fails to verify artifact integrity, an external change outside the repository can alter CI results without a corresponding commit. Worse, malicious artifacts can execute inside the runner with access to source code, tokens, or internal systems.

Therefore, controlling plugin sources, scanners, and dependency versions is part of pipeline protection. Teams must know **where artifacts come from, who publishes them, which versions are used, how artifacts are verified, and how updates are applied when patches arrive**. The goal is creating reproducible, traceable builds while reducing risks from external components.

## 1. Scope of Control in a Pipeline

A Java or polyglot pipeline typically consumes many component types. Catalog them so no download source or update mechanism is overlooked.

| Component | Examples | Risk if uncontrolled |
|---|---|---|
| Build tool | Maven, Gradle | Different versions alter lifecycle or resolution behavior |
| Build plugin | Maven Compiler, Surefire, Checkstyle, JaCoCo, Gradle plugins | Plugins can execute code during builds and produce differing results |
| Scanner/analyzer | SonarScanner, SAST scanner, dependency scanner | Wrong or replaced scanner versions can miss or produce false findings |
| Direct dependency | Libraries declared in POM or Gradle | Bugs, vulnerabilities, or incompatible behavior |
| Transitive dependency | Libraries pulled in by other dependencies | Hidden risk if only direct dependencies are inspected |
| Plugin dependency | Libraries required by build plugins to run | Can affect the build environment even if absent from the runtime application |
| Container image | Images for JDK, build agents, scanners, or test services | Tags can point to different contents over time |
| CI action/task | External actions or reusable workflows | External scripts can access job source, artifacts, and secrets |
| Network-downloaded script | Shell scripts, installers, bootstrap scripts | Contents can change or be injected with malicious code |
| Repository/mirror | Maven repositories, Gradle repositories, package registries | Untrusted sources or uncontrolled fallback configurations |

The catalog must cover both components executing in the pipeline and application dependencies. A plugin that runs only at build time can still read source code, modify files, make network calls, or access runner environment variables; never treat build plugins as harmless components.

## 2. Identifying Trusted Artifact Sources

Download sources determine where the team receives artifacts from and whether it can control who is allowed to publish or replace those artifacts.

Common sources:

- Official ecosystem or vendor repositories.
- Organization-managed internal repositories.
- Platform-managed proxy/cache repositories.
- Authenticated container registries.
- Artifact stores approved and vetted prior to adoption.

### Preferring Managed Sources

In organizations with a repository manager, Maven/Gradle can be configured to access only approved internal repositories. The repository manager acts as an upstream proxy/cache, enforcing allowlist policies, scanning components, and storing source metadata.

Benefits include:

- Centralized control over sources and publish rights.
- Reduced direct reliance on multiple external registries.
- Ability to block unauthorized groups/artifacts or versions.
- Retaining used artifacts to reproduce builds when upstream becomes unavailable.
- Tracking download history, publishers, and metadata for investigation.

A repository manager does not automatically make artifacts safe. Configure tight write permissions, control who can publish, verify upstream sources, and avoid letting untrusted users overwrite released artifacts.

### Do Not Use Arbitrary Sources in Build Files

Do not add unfamiliar repositories just to fetch a missing dependency. Before adding a new source, verify the provider, domain, protocol, authentication policy, publish permissions, and artifact inspection mechanisms. HTTPS URLs protect the transport channel but do not inherently prove the publisher or artifact content is trustworthy.

### Avoiding Unclear Fallback Configurations

If an artifact is absent from an internal repository, tools may continue searching public or other repositories in configuration order. This creates dependency confusion risks or causes the same artifact coordinates to be pulled from different sources.

Teams should:

- Set clear internal repositories and proxy policies.
- Restrict internal namespaces/groups to prevent substitution by identically named packages from public registries.
- Avoid configuring arbitrary repositories from untrusted projects.
- Check resolution logs to see where artifacts are actually downloaded from.
- Allow fallbacks only to approved sources.

## 3. Pinning Versions Instead of Floating Versions

**Version pinning** means declaring specific versions for build tools, plugins, scanners, and critical dependencies. When versions are fixed, the same commit has a higher chance of producing consistent results across runs.

Examples of unstable versions:

```xml
<version>LATEST</version>
```

Or in Gradle:

```kotlin
dependencies {
    implementation("org.example:library:1.+")
}
```

These declarations allow the selected version to change depending on resolution time or repository metadata. A build today can receive a different version than last week's build even though source code is unchanged.

Declare specific evaluated versions instead:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>library</artifactId>
    <version>2.4.1</version>
</dependency>
```

```kotlin
dependencies {
    implementation("org.example:library:2.4.1")
}
```

Examples only illustrate version pinning; actual versions must be chosen from approved sources and checked for compatibility and security.

### Pinning Plugins and Build Extensions Too

Application dependencies are not the only items needing pinning. Build plugins, formatters, scanners, compiler plugins, test runners, and code generators also need explicit versions.

Maven can declare plugin versions in `pom.xml` or a parent POM. Gradle can declare plugin versions in `plugins` or `pluginManagement`. If CI uses a standalone scanner CLI, pin the scanner version or pin the image by digest instead of downloading the latest version on every run.

### Indirect Versions and Transitive Dependencies

Pinning direct dependencies does not necessarily lock the entire dependency graph. A dependency can pull in other libraries with versions selected according to the build tool's mediation or resolution rules.

Inspect the dependency tree/graph, manage constraints, and use appropriate locking/verification mechanisms to know the exact resolved versions. When the dependency graph changes, review lockfile diffs or reports before merging.

## 4. Maven: Managing Plugins, Dependencies, and Wrappers

### Declaring Explicit Plugin Versions

Example in POM:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` centralizes configurations/versions so modules use them consistently; plugins execute only when declared or appropriately bound in the build. Projects must check lifecycles and module inheritance to ensure plugins are actually applied where intended.

### Managing Repositories

Maven distinguishes `repositories` for dependencies and `pluginRepositories` for plugins. Repositories can be configured in the POM or, for shared policies, in `settings.xml`/an organization-managed repository manager.

Example internal repository configuration in POM:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/maven/releases</url>
    </repository>
</repositories>

<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/maven/plugins</url>
    </pluginRepository>
</pluginRepositories>
```

URLs are illustrative placeholders. In production setups, use mirrors/repository managers per organizational policy and avoid embedding credentials in the POM. Verify resolution order and fallback policies so artifacts are not pulled from unexpected sources.

### Pinning the Maven Wrapper Distribution

Repositories should commit the Maven Wrapper and declare a specific distribution in `.mvn/wrapper/maven-wrapper.properties`. Some wrapper versions support `distributionSha256Sum` to verify the checksum of the downloaded distribution.

Example:

```properties
distributionUrl=https://repo.example.org/maven/apache-maven-3.9.9-bin.zip
distributionSha256Sum=REPLACE_WITH_VERIFIED_SHA256
```

Checksums must come from a trusted source and be independently verified before committing to the repository. Do not copy an unverified digest from the same source hosting the file and treat it as proof of a valid publisher.

### Dependency Management and Enforcer

For multi-module projects, `dependencyManagement` in a parent POM can centralize dependency versions. The Maven Enforcer Plugin can check rules such as Maven/JDK versions, dependency convergence, or banning unwanted dependencies. Configure explicit plugin versions and select appropriate rules; Enforcer does not replace inspecting artifact origins and integrity.

## 5. Gradle: Managing Plugins, Repositories, and Dependency Graphs

### Plugin Management

Gradle can centrally manage plugin sources and versions in `settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
        gradlePluginPortal()
    }
    plugins {
        id("com.example.quality") version "1.8.0"
    }
}
```

The example uses hypothetical URLs and plugins. Actual repositories must be approved. If the organization wants to use only internal proxies, configure repository policies to avoid accidentally reaching additional out-of-policy public sources.

### Dependency Repositories

Dependency repositories can be centralized in `dependencyResolutionManagement`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri("https://repo.example.org/maven/public")
        }
    }
}
```

`FAIL_ON_PROJECT_REPOS` mode helps prevent modules from adding their own repositories, if compatible with project structure. Teams must understand Gradle and plugin resolution policies before applying it so valid builds do not break.

### Dependency Locking

Gradle dependency locking records resolved versions for configurations with locking enabled. Example:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After enabling locking, teams can generate/update lock state using the appropriate task, such as running a build with `--write-locks`. Lockfiles help subsequent resolutions reuse locked versions within the managed scope. Commit lockfiles and review diffs when dependencies are updated.

### Dependency Verification

Gradle supports dependency verification metadata to check checksums or signatures of configured artifacts. Metadata can be initialized with a command like:

```bash
./gradlew --write-verification-metadata sha256 help
```

Generating initial metadata does not automatically verify that every artifact is safe. Teams must inspect sources and digests/signatures, review the verification metadata file, and protect it as part of security configuration. When updating valid dependencies, update metadata through a controlled review process.

## 6. Integrity Checks: Checksums and Signatures

Two mechanisms are commonly used to verify artifacts:

- **Checksum/digest:** computes the file's hash and compares it against a trusted reference value to detect altered contents.
- **Digital signature:** verifies that an artifact or metadata was signed by the corresponding key, checking publisher authenticity and integrity when the trust chain is properly established.

Checksums and signatures answer different questions. Checksums are only meaningful when the reference digest comes from a trusted, protected source. If an attacker can replace both the artifact and the checksum file at the same location, checksum comparison cannot protect provenance.

Signatures require verifying the certificate/key, publisher identity, trust chain, and key status. A file with a valid signature signed by an untrusted publisher should still be rejected.

### When Is Verification Needed?

- Maven/Gradle Wrapper distributions.
- Scanner binaries or installers downloaded in CI.
- Container images used as build agents or scanners.
- Internally or externally published artifacts.
- Critical plugins and dependencies per supply-chain policy.

Not every ecosystem offers the same signing mechanism. Use mechanisms supported by vendors and repository managers, combined with source allowlists, version pinning, and provenance tracking.

## 7. Pinning Scanners and Container Images

Scanners are often downloaded or executed in pipelines. If a script always downloads `latest`, a new run can use a different scanner even when the repository has not changed.

You should:

- Choose a scanner version compatible with the server and language.
- Pin the version in pipeline configs or build plugins.
- Verify checksums/signatures if provided by the vendor.
- Track security advisories and version support schedules.
- Update in a controlled manner and test on representative projects.
- Record the scanner version in analysis logs/metadata.

For container images, tags such as `scanner:stable` or `jdk:21` can be updated to point to a new digest. When reproducibility is needed, pin images by digest:

```yaml
image: registry.example.org/ci/java-scanner@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Digests must come from a trusted registry and be verified. Digest pinning increases reproducibility, though it also requires teams to proactively update digests when security patches arrive.

## 8. Managing Transitive Dependencies and SBOMs

Transitive dependencies can pull in libraries developers never declared directly. One small library can bring in many other components, each with its own version, license, and vulnerability history.

Teams should:

1. Export the dependency tree or graph for applications and build plugins.
2. Distinguish compile/runtime/test/build-tool dependencies.
3. Use lockfiles or constraints to control resolved versions.
4. Scan for vulnerabilities and licenses per organizational policy.
5. Generate a Software Bill of Materials (SBOM) when component inventory is required.
6. Store SBOMs bound to released artifacts or releases.
7. Monitor advisories to know which components require upgrades.

An SBOM is an inventory of software components and relationships in a chosen format; it does not prove components are safe. An SBOM is valuable when tied to the exact artifact/revision, generated from a traceable build, and updated when dependencies change.

### Distinguishing Application Dependencies and Build Dependencies

Application dependencies are packaged or used at runtime. Build dependencies include plugins, compiler extensions, tasks, and libraries supporting artifact creation. Both need control because build plugins can execute code in the CI environment with significant privileges.

## 9. Controlling Caches to Avoid Stale or Wrong-Source Artifacts

Caches reduce dependency download times and speed up pipelines, but caches are not the source of truth for versions.

Risks include:

- Caches shared across untrusted branches or projects.
- Stale artifacts persisting after repository or version policy changes.
- Cache keys omitting lockfiles, wrappers, or critical configs.
- A job with write access polluting a cache used by another privileged job.
- Caches containing altered executables or metadata.

Best practices:

- Build cache keys from the build tool, JDK, lockfiles, and impactful configurations.
- Partition caches by trust boundary, project, or runner group when needed.
- Prevent pipelines from untrusted forks from writing to caches used by release pipelines.
- Provide mechanisms to invalidate/refresh caches when poisoning or staleness is suspected.
- Verify dependencies via checksums/signatures even when retrieved from cache if supported by the tool.
- Never store secrets in caches.

If a cache is wiped, the build must be able to re-download artifacts from approved sources and still reproduce configured versions.

## 10. Protecting Credentials and Repository Access Rights

CI often requires tokens to read private repositories, download packages, or publish artifacts. Credentials must be protected as supply-chain access keys.

Principles:

- Store secrets in a secret manager or CI secret mechanism.
- Separate dependency read permissions from artifact publish permissions.
- Use narrowly scoped tokens with appropriate lifetimes.
- Avoid passing credentials via command line where avoidable so they do not leak in process lists or logs.
- Never write secrets into POMs, Gradle scripts, Dockerfiles, or committed configuration files.
- Mask logs and avoid enabling debug flags that might print headers/tokens.
- Rotate credentials and revoke unused tokens.
- Separate permissions between regular PR pipelines and release pipelines.

For Maven, repository credentials are typically placed in `settings.xml` or injected by runner secrets. For Gradle, environment variables or securely provisioned Gradle properties can be used. Do not commit personal `settings.xml`, `gradle.properties` containing secrets, or key files to repositories.

### PRs from Forks or Untrusted Sources

Pipelines executing code supplied by external contributors must not receive publish rights or release secrets. Build scripts and plugins can execute arbitrary code; therefore, separate secretless validation jobs from higher-privilege release jobs. Transfer artifacts across trust boundaries only after verifying origin and contents.

## 11. Controlled Updates of Plugins, Scanners, and Dependencies

Version pinning brings stability, not keeping old versions forever. Components can develop vulnerabilities, reach end-of-support, or become incompatible with new JDKs/servers.

An update process should include:

1. **Monitoring:** receive release notices, security advisories, and end-of-life updates for build tools/plugins/scanners.
2. **Assessment:** identify affected components, severity, usage paths, and fixed versions.
3. **Preparing the change:** update versions, lockfiles, checksum/signature metadata, and container digests in a reviewable PR.
4. **Compatibility check:** verify requirements across JDK, build tools, scanner servers, and related plugins.
5. **Running verification:** clean build, tests, static analysis, coverage, and quality gates on a representative environment.
6. **Supply-chain review:** verify sources, digests/signatures, and dependency graph diffs.
7. **Release:** merge and deploy per standard procedure.
8. **Post-update monitoring:** watch for pipeline errors, new findings, runtime issues, and rollback readiness.

### Prioritizing Security Patches

Not all updates share the same urgency. Prioritize by:

- Advisory severity.
- Whether the component is actually used in build/runtime.
- Exploitability within the project's environment.
- Permissions the plugin/scanner holds in CI.
- Availability of official patches or mitigations.
- Upgrade feasibility and compatibility risk.

If a temporary exception is needed, record owner, rationale, mitigations, and review date. Do not let version pinning become an excuse to ignore confirmed security alerts.

## 12. Tracking Dependency Changes in Pull Requests

A dependency update PR should clearly show what changed and why. Reviewers can inspect:

- Which direct dependencies were added, removed, or upgraded?
- Which transitive dependencies changed alongside them?
- Did any repository or download source change?
- Did plugins/scanners alter build permissions or behavior?
- Are lockfiles and verification metadata updated consistently?
- Are there related advisories or breaking changes?
- Have tests and quality analysis run on the new dependency graph?

Dependency update bots can open PRs automatically, yet teams must still review sources, versions, changelogs, and CI outcomes. Do not auto-merge solely because a version number incremented or a bot reported zero vulnerabilities.

### Using Allowlists and Policies

Organizations can define policies for:

- Permitted repositories.
- Permitted artifact namespaces or groups.
- Minimum/maximum or banned versions.
- Unacceptable licenses.
- Vulnerability severities that must block.
- Permitted plugins/actions/container images.
- Required publish sources and signatures/provenance.

Policies need a clear exception process and should avoid overly broad allowlists. Every exception should have a scope, owner, reason, and expiration.

## 13. Provenance and Build Reproducibility

**Provenance** describes the origin and how an artifact was produced: source revision, build process, builder, dependencies, and related information. Provenance aids investigations when a released artifact has issues or when proving a build came from a trusted pipeline.

To improve reproducibility:

- Record the commit SHA and source working tree state.
- Pin build tools, plugins, scanners, dependencies, and container images.
- Store lockfiles and verification metadata.
- Record JDK, OS/runner image, and impactful environment variables.
- Keep build scripts and pipeline definitions in Git.
- Bind reports, SBOMs, and artifacts to run IDs/release IDs.
- Keep sufficient logs showing executed commands and versions.

Reproducible builds do not depend solely on versions. Timestamps, locales, timezones, file ordering, external dependencies, and randomly generated data can also alter outputs. For builds requiring high reproducibility, control these factors and verify by rebuilding in an independent environment.

## 14. Distinguishing Source Errors, Resolution Errors, and Security Errors

When dependencies or scanners fail to download, classify the cause accurately so you do not treat the wrong root issue.

| Symptom | Possible cause | Verification direction |
|---|---|---|
| Artifact not found | Wrong coordinates/version, repository unsynced, or missing permissions | Check group/artifact/version, repository ID, and access policy |
| Same version, different content | Repository allows overwrites or artifact is non-immutable | Check checksums, repository audit logs, and publish origin |
| Local build differs from CI | Different wrapper/JDK/repository/profile/cache | Compare versions, settings, lockfiles, and dependency graphs |
| Scanner changes version unexpectedly | Uses `latest` or dynamic download script | Pin version and verify download source |
| Checksum mismatch | Artifact altered, faulty mirror, or wrong digest | Halt using artifact, verify source, and investigate repository/cache |
| Signature verification failure | Invalid signature, wrong key, or altered artifact | Check publisher, certificate/key, and release metadata |
| Dependency has vulnerability | Version affected by advisory | Identify dependency path and upgrade/mitigate |
| Pipeline slowed by resolution | Remote source, cache misses, or unstable repository | Check repository manager and cache keys |
| Fork PR can read secrets | Job lacks trust boundary separation | Revoke secrets if needed, fix permissions and pipeline triggers |

Checksum/signature mismatches or suspected artifact substitution must be handled as supply-chain events: halt artifact usage, preserve necessary logs, inspect caches and repositories, verify trusted sources, and only then proceed.

## 15. Example Version-Controlled Pipeline Configuration

Conceptual example:

```yaml
variables:
  JAVA_VERSION: "21"
  MAVEN_WRAPPER_REQUIRED: "true"

stages:
  - verify
  - analyze

verify:
  stage: verify
  image: registry.example.org/ci/maven-jdk@sha256:REPLACE_WITH_VERIFIED_DIGEST
  script:
    - java -version
    - ./mvnw -B -C clean verify
  artifacts:
    when: always
    paths:
      - target/surefire-reports/
      - target/site/jacoco/jacoco.xml

analyze:
  stage: analyze
  needs:
    - verify
  script:
    - ./quality-scanner-pinned-version
  variables:
    QUALITY_TOKEN: $QUALITY_TOKEN
```

This is a structural example, not a complete CI configuration. `image` must use a real verified digest; `quality-scanner-pinned-version` represents a project-pinned command or binary; secret declaration depends on the CI platform. With Maven, `-C` enforces strict checksum checks per Maven's mechanism, but does not replace verifying the publisher, repository, and checksum origin. Check exact checksum behavior for your Maven version and repository.

Do not place real tokens in YAML. `QUALITY_TOKEN` must be supplied from the CI secret store and only to jobs that need it. For untrusted fork PRs, do not provide this token to jobs executing external code.

## 16. Checklist for Protecting Plugin Sources, Scanners, and Dependencies

- [ ] An inventory exists covering build tools, plugins, scanners, direct/transitive dependencies, actions, and container images.
- [ ] Repositories/registries are approved and have assigned owners.
- [ ] Arbitrary repositories or uncontrolled fallbacks are not used.
- [ ] Maven/Gradle Wrappers and build tool versions are pinned.
- [ ] Plugins and scanners have explicit versions compatible with the environment.
- [ ] Dependency versions and dependency graphs are managed with constraints/lockfiles where appropriate.
- [ ] Checksum/signature verification is applied for critical artifacts as supported by the ecosystem.
- [ ] Reference digests come from trusted sources and are reviewed.
- [ ] Container images are pinned by digest when reproducibility is required.
- [ ] Cache keys include critical config files and are separated along trust boundaries.
- [ ] Secrets are stored in CI security mechanisms with least privilege.
- [ ] Pipelines from forks or untrusted sources lack publish rights or release secrets.
- [ ] Dependency scanning, SBOMs, or inventories exist per project needs.
- [ ] Processes exist to track advisories, apply updates, and manage exceptions.
- [ ] Dependency upgrade PRs clearly display diffs, sources, versions, and test outcomes.
- [ ] Builds record commit SHA, tool versions, image digests, and dependency metadata.
- [ ] Procedures exist to handle checksum/signature mismatches or suspected artifact substitution.

## Conclusion

Controlling plugin sources, scanners, and dependency versions keeps pipelines free from unintended changes, reduces external component risks, and produces reproducible results. Teams should use managed sources, pin build tools/plugins/scanners, control transitive dependencies, verify checksums or signatures where appropriate, manage caches and secrets along trust boundaries, and update versions through reviewed workflows. When metadata on source, toolchain, dependencies, and artifacts is stored alongside CI runs, teams can trace why an analysis result was generated, investigate supply-chain incidents, and maintain reliable Quality Gates across commits and releases.
