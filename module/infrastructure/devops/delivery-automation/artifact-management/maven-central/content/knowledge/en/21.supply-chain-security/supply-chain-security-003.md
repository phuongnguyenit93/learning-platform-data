# Managing Selected Versions and Avoiding Unexpected Dependency Changes

A JVM library does not depend solely on the libraries declared directly in its POM or build.gradle.kts. Maven and Gradle also resolve transitive dependencies, BOMs, build plugins, plugin dependencies, and metadata from repositories. If a build uses dynamic versions, SNAPSHOTs, or uncontrolled repositories, the exact same commit can receive different dependencies across different runs.

Version management is part of software supply chain security. Teams need to know **which dependencies are selected, which rule determined each version, which repository supplied the artifact, and how downloaded bytes are verified**. Pinning versions controls selection; lockfiles or dependency verification fix and verify resolution results; and controlled update workflows keep dependencies from freezing on outdated versions.

## 1. Sources That Change the Dependency Graph

A build can change even when the source code does not:

| Source of change | Example | Risk |
| --- | --- | --- |
| Dynamic versions | 1.+, latest.release, LATEST | The next build may select a different version |
| Version ranges | [1.2,2.0) | Result depends on metadata and currently available versions |
| SNAPSHOTs | 2.4.0-SNAPSHOT | The same coordinates can point to new content |
| Transitive dependencies | Library A pulls in B and C | Selected versions can change when the graph shifts |
| BOM or parent POM | BOM is upgraded or profiles change | Multiple dependencies can change versions simultaneously |
| Build plugins | Compiler, test, packaging, signing plugins | Artifact-producing tools or build rules change |
| Repositories | Adding a new repository or changing order | Artifacts may be fetched from an unintended source |
| Toolchain | JDK, Maven/Gradle Wrapper, or different plugins | Bytecode, generated files, and build outputs may differ |

For example, an application declares library A at a fixed version. If A has a dependency B with a version range, the final dependency graph can still change. Therefore, pinning only direct dependencies is not enough to control the entire graph.

## 2. Distinguishing Fixed Versions, Dynamic Versions, and SNAPSHOTs

| Declaration style | Example | Characteristics |
| --- | --- | --- |
| Explicit version | 2.4.1 | Specifies one clear requested version |
| Version range | [2.4,3.0) | Allows the resolver to choose a version within a range |
| Dynamic selector | 2.+ or latest.release | Allows the resolver to look up a matching version at build time |
| SNAPSHOT | 2.5.0-SNAPSHOT | Development build that can be updated under the same coordinates |

For releases, declare explicit versions and avoid version ranges/dynamic selectors. Do not use SNAPSHOTs for production dependencies or for reproducible release builds. Reserve SNAPSHOTs for development and controlled testing workflows.

An explicit version alone still does not lock the entire build outcome: transitive dependencies, plugins, profiles, repository metadata, and toolchains can still affect it. Version pinning must be combined with BOMs, dependency locking, graph inspection, and artifact verification.

## 3. Managing Direct Dependencies with Maven

Maven allows declaring versions directly in dependencies or centralizing versions in dependencyManagement. In multi-module projects, a parent POM typically manages versions so child modules use the same selections.

Example:

~~~xml
<properties>
    <jackson.version>2.18.2</jackson.version>
    <junit.version>5.11.4</junit.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Child modules declare dependencies without repeating versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The versions 2.18.2 and 5.11.4 only illustrate syntax. When applying this, choose versions tested by the team against the JDK and other dependencies.

dependencyManagement manages the version/scope/metadata of a dependency when that dependency is declared in the current POM or an inheriting child POM. It does not automatically add dependencies to the classpath and is not a mechanism that locks the entire dependency graph of every pulled-in library.

### Do Not Use Properties for Dynamic Versions

Properties help centralize version management, yet the property's value must still be an approved explicit version. Do not put values like 2.+ or LATEST into a property and treat it as pinned.

## 4. Using a BOM to Manage a Compatible Set of Versions

A BOM (Bill of Materials) is a POM with pom packaging that uses dependencyManagement to publish a set of versions selected together. Applications can import a BOM instead of choosing versions individually for each library in an ecosystem.

Example BOM import:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

After importing, modules can declare Jackson dependencies without repeating versions. A BOM helps modules use a synchronously maintained set of versions.

When choosing a BOM:

1. Use a BOM from a project/vendor with clear provenance.
2. Pin an explicit BOM version.
3. Read release notes and compatibility matrices before upgrading.
4. Inspect the actual dependency graph after importing.
5. Avoid having multiple BOMs manage the same dependency without understanding ordering and precedence rules.

Importing a BOM does not mean the entire graph is immutable. Transitive dependencies outside the BOM's scope still require control. Parent POMs and BOMs are also two different mechanisms: parent uses POM inheritance; a BOM is imported inside dependencyManagement to manage dependency versions.

## 5. Controlling Transitive Dependencies in Maven

Maven resolves multiple versions of the same artifact via dependency mediation, where the nearest definition rule can determine the selected version. This can cause the final version to differ from what a transitive dependency declared.

Inspect the graph:

~~~bash
./mvnw dependency:tree -Dverbose
~~~

Inspect the effective POM after combining parent, properties, profiles, and dependencyManagement:

~~~bash
./mvnw help:effective-pom -Doutput=effective-pom.xml
~~~

If a transitive dependency needs to be locked to an approved version, it can be managed in the parent POM's/BOM's dependencyManagement. Do so only after checking compatibility; forcing a newer version does not guarantee API compatibility with the library pulling in that dependency.

### Using Maven Enforcer to Detect Conflicts

The Maven Enforcer Plugin can enforce dependency control rules:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>enforce-dependency-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                    <requireUpperBoundDeps/>
                    <requireReleaseDeps/>
                    <requirePluginVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

The rules serve different purposes:

- dependencyConvergence detects cases where the graph pulls in multiple different versions of the same dependency.
- requireUpperBoundDeps detects when the selected version is lower than the highest version requested in the graph.
- requireReleaseDeps forbids SNAPSHOT dependencies in the checked configuration.
- requirePluginVersions requires build plugins to have explicit versions according to Enforcer policy.

Plugin version 3.5.0 is only an example. Pin a version verified in the project. Some rules may flag legitimate conflicts caused by backward compatibility or specific setups; resolve them via dependencyManagement, justified exclusions, or dependency graph adjustments rather than disabling Enforcer entirely just to make the pipeline green.

## 6. Pinning Maven Plugin Versions Separately From Dependencies

Build plugins are also supply chain dependencies. Maven plugins can download their own libraries and affect compilation, testing, archiving, signing, or publishing.

Manage plugin versions in build/pluginManagement:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Plugins must still be declared/applied in build/plugins or activated by the appropriate configuration. pluginManagement manages default versions/configurations; it does not mean every optional plugin will automatically run.

Control plugins in settings/build as well:

- Pin the Maven Wrapper version and verify the distribution checksum.
- Pin versions of compiler, test, source, Javadoc, signing, enforcer, and publishing plugins.
- Review plugin transitive dependencies and release notes.
- Do not use dynamic plugin versions.
- Inspect the effective POM to find inherited or overridden plugin versions.

## 7. Managing Versions with a Gradle Version Catalog

A Gradle Version Catalog centralizes coordinates and versions in gradle/libs.versions.toml:

~~~toml
[versions]
jackson = "2.18.2"
junit = "5.11.4"

[libraries]
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind", version.ref = "jackson" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

In build.gradle.kts:

~~~kotlin
dependencies {
    implementation(libs.jackson.databind)
    testImplementation(libs.junit.jupiter)
}
~~~

Catalogs enable consistent aliases across multiple modules and reduce duplication of coordinates/versions. However, a catalog is not a lockfile: it does not record the full transitive dependency resolution result and does not replace dependency locking or verification metadata.

Plugin versions can be managed in the same catalog:

~~~toml
[plugins]
spotless = { id = "com.diffplug.spotless", version = "6.25.0" }
~~~

The versions in the examples only illustrate syntax. Check actual plugin versions, Gradle/JDK compatibility, and release notes before pinning.

## 8. Using Gradle Constraints and Platforms

When you need to constrain a transitive dependency version or enforce a stricter rule than a catalog provides, Gradle supports dependency constraints:

~~~kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("2.18.2")
            }
            because("Use the version reviewed for this release")
        }
    }
}
~~~

strictly sets a strict version bound. If another dependency requires a version incompatible with this constraint, Gradle can fail resolution instead of silently selecting an out-of-policy version.

A BOM can be imported:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.18.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

platform brings constraints from the BOM into the graph. enforcedPlatform forces versions more aggressively and can affect consumers when a library is published; use it only when truly necessary and when its consequences are understood. For public libraries, appropriately scoped platform or constraints are usually preferred over unintentionally imposing versions on consuming applications.

## 9. Enabling Gradle Dependency Locking

A Version Catalog defines desired versions, whereas dependency locking records the actual versions selected by Gradle for locked configurations.

In the build.gradle.kts of each project to lock:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

In multi-project builds, apply this configuration to the projects that need locking, for example via a convention plugin or an allprojects configuration fitting the build structure.

Generate/update lock state with an intentional build:

~~~bash
./gradlew --write-locks build
~~~

Gradle generates a gradle.lockfile for projects/configurations whose dependencies were resolved. Commit lockfiles to source control. During normal builds, Gradle uses locked versions; when the dependency graph changes, update lockfiles in a reviewed change.

Key points to remember:

- Lockfiles reflect the resolved dependency graph for locked configurations.
- Unresolved configurations may not yet have entries.
- Changing a version catalog or BOM does not automatically replace the lockfile review process.
- When upgrading dependencies, update lockfiles intentionally and inspect the diff.
- If the project uses multiple subprojects, check the lock state of every project.

## 10. Verifying Artifacts with Gradle Dependency Verification

Gradle provides dependency verification to check whether downloaded artifacts match trusted checksums or signatures. Metadata resides in gradle/verification-metadata.xml.

You can initialize metadata with:

~~~bash
./gradlew --write-verification-metadata sha256 build
~~~

This command collects metadata for dependencies resolved during that run. Afterward, review verification-metadata.xml and commit the file to source control.

### Trust-on-First-Use Must Be Reviewed

Do not blindly accept checksums just generated from the same repository the build is checking. If the repository or transport path was compromised on the first download, recorded checksums could lock in a malicious artifact by mistake.

To establish trustworthy metadata:

1. Generate metadata in a clean environment from approved repository sources.
2. Cross-check checksums against independent sources or verified artifacts.
3. For PGP signatures, verify public key fingerprints through a trusted channel.
4. Review new, changed, or removed entries in verification-metadata.xml.
5. Run CI builds with verification enabled to catch mismatched artifacts.

Checksums confirm that bytes match the stored digest; they do not by themselves prove who created the artifact. Signatures confirm the artifact was signed by the corresponding key; that key's fingerprint must be verified before trusting the signer.

## 11. Controlling Repositories and Dependency Download Sources

Even fixed versions can be at risk if artifacts are fetched from untrusted repositories. Projects should:

- Configure only Maven Central and approved internal repositories.
- Use a centralized repository manager/proxy if organizational policy requires it.
- Restrict mavenLocal in release builds because local contents may differ from public repositories.
- Never add unfamiliar repositories merely as a quick fix for resolution errors.
- Separate repositories for dependencies from repositories for build plugins.
- Use content filters/exclusive repositories in Gradle when a group must come from a single source.
- Check mirrors, profiles, and settings.xml on CI; personal machine configuration must never be a hidden requirement for build success.

### Maven Mirror

Organizations can configure a mirror in settings.xml to force Maven to fetch dependencies from an approved repository manager:

~~~xml
<mirrors>
    <mirror>
        <id>approved-repository-manager</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/maven-proxy/</url>
    </mirror>
</mirrors>
~~~

The URL is an example. The repository manager needs appropriate proxy, caching, namespace control, and audit policies. Do not use mirrorOf * if that endpoint does not actually proxy the needed repositories or is not operated reliably.

### Gradle Repository Allowlist

Gradle can restrict which modules/groups a repository is permitted to supply:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.org/maven-proxy/")
        content {
            includeGroupByRegex("org\\.example(\\..*)?")
        }
    }
    mavenCentral()
}
~~~

The regex is only an example for the org.example namespace. Repository order and content filter design must be consistent across modules; do not allow an internal group to be accidentally fetched from an inappropriate public repository.

## 12. Inspecting the Dependency Graph in CI

CI should inspect the dependency graph rather than only running compilation:

### Maven

~~~bash
./mvnw -B -ntp dependency:tree -Dverbose
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
./mvnw -B -ntp verify
~~~

Inspect selected versions, omitted dependencies, active profiles, and final plugin versions. Enforcer should run in validate to catch dependency conflicts or disallowed SNAPSHOT versions per policy.

### Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew check
~~~

dependencies displays the graph of a configuration; dependencyInsight explains why a version was chosen and which rules influenced the selection. Run these commands in CI when updating dependencies or when the graph changes unexpectedly.

### Storing Build Evidence

A release record can store:

- Git tag and commit SHA.
- Maven/Gradle Wrapper version and JDK.
- Effective POM or Gradle lockfiles.
- Dependency verification metadata.
- Dependency tree or resolved dependency report.
- SBOM in the organization's format and policy.
- Versions of build/signing/publishing plugins.
- Checksums of published artifacts.

There is no need to publish these internal files as Maven artifacts unless required; store them in the CI artifact store or an access-controlled release record.

## 13. Controlled Dependency Updates

Pinning versions does not mean freezing them forever. Old dependencies can contain known vulnerabilities or lose compatibility with newer JDKs. Teams should maintain an update cadence and review process:

1. Monitor security advisories, CVEs, and maintainer announcements.
2. Create a pull request updating a single dependency or a clearly scoped BOM.
3. Read release notes, migration guides, and compatibility requirements.
4. Update the version catalog/dependencyManagement/pluginManagement.
5. Update Gradle lockfiles and verification metadata when needed.
6. Run tests, dependency convergence, vulnerability scans, and inspect the SBOM diff.
7. Review checksums/signatures of new artifacts from trusted sources.
8. Merge after checks pass; document the rationale and approved version.

Automation bots can open version-upgrade PRs, but production dependency changes should not be auto-merged solely based on a newer version number. Compatibility evidence, security checks, and review are still necessary.

### Upgrading by Compatible Group

A BOM can manage many related modules. When upgrading a BOM, the graph can shift broadly. Review the dependency tree/SBOM diff and run integration tests before releasing. Avoid updating multiple unrelated ecosystems in one large PR because it becomes hard to pinpoint which change caused a failure.

## 14. Common Issues and How to Handle Them

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Two builds select different versions | Dynamic selector, range, or SNAPSHOT | Switch to explicit versions, update lockfiles, and inspect metadata |
| Direct dependency pinned yet transitive still changes | Transitive dependencies unmanaged or graph shifted | Inspect dependency tree/insight, manage versions with BOM/constraints, and lock |
| Maven reports dependency convergence | Multiple branches require different versions | Inspect the dependency tree, choose a compatible version, and manage it in dependencyManagement |
| Enforcer reports requireUpperBoundDeps | Selected version is lower than a request in the graph | Check the branch requesting a higher version, update the BOM, or exclude conflicting dependencies with justification |
| Gradle lockfile changes unexpectedly | New dependency resolved or configuration unlocked | Inspect lockfile diff, dependencyInsight, and apply locking to needed configurations |
| Gradle reports checksum mismatch | Downloaded artifact differs from trusted metadata | Stop the build, check repository/proxy and artifact; do not update checksums to bypass the error |
| PGP verification invalid | Bad signature or untrusted fingerprint | Verify public key/fingerprint via an independent channel and inspect the artifact |
| Plugin version changes even though dependencies do not | Plugin unpinned or pluginManagement overridden | Pin plugin version and inspect effective POM/settings pluginManagement |
| Local build succeeds but CI fails | Differences in local cache, mavenLocal, profiles, or settings | Compare toolchains, active profiles, repositories, and run CI from a clean environment |
| Unable to download dependency after tightening repositories | Content filter/mirror does not allow the required group | Check allowlist and repository mapping; add only approved sources |
| Upgrading BOM breaks many tests | BOM changed a compatible version set | Inspect graph diff, release notes, and upgrade on a plan with integration tests |
| Version pinned yet artifact source is untrusted | Uncontrolled repository or replaced artifact | Use approved repositories, checksum/signature verification, and provenance audits |

Never resolve checksum/signature mismatches by deleting verification metadata or disabling rules in CI. First determine which artifact was downloaded, where it came from, and why it differs from approved evidence.

## 15. Release Version Management Checklist

- [ ] Direct dependencies use explicit versions or pinned BOMs.
- [ ] No dynamic selectors, version ranges, or out-of-policy SNAPSHOTs exist.
- [ ] Transitive dependencies have been inspected with dependency tree/insight.
- [ ] Maven dependencyManagement/BOM is centrally managed.
- [ ] Maven build plugins have explicit versions in pluginManagement.
- [ ] Gradle Version Catalog has explicit versions.
- [ ] Gradle dependency locking is enabled and lockfiles are committed.
- [ ] Gradle verification metadata is reviewed and committed.
- [ ] PGP fingerprints are verified via trusted sources.
- [ ] Repositories/mirrors/plugin repositories are on the allowlist.
- [ ] Maven Wrapper/Gradle Wrapper and JDK are pinned.
- [ ] Enforcer or CI rules detect conflicts and disallowed SNAPSHOTs.
- [ ] Dependency update PRs include tests, security review, and SBOM/graph diffs.
- [ ] Release records store commit, toolchain, resolved graph, and artifact checksums.

## 16. Practice Exercises

### Exercise 1: Dynamic Version in Release

A POM declares a dependency version as 3.+. Today's build picks 3.4.1, and next week's picks 3.5.0 without any source code changes.

**Question:** Why does this happen and how should it be fixed?

**Answer:** 3.+ is a dynamic version, so the resolver can pick a different version when repository metadata changes. Pin an explicit verified version, inspect the dependency graph, and update via reviewed PRs.

### Exercise 2: Conflicting Transitive Dependencies

Library A pulls in jackson-core 2.17.x, while library B pulls in jackson-core 2.18.x. Maven picks one version via dependency mediation.

**Question:** How do you identify and control the final version?

**Answer:** Run dependency:tree -Dverbose to inspect branches and omitted versions. Select a compatible version, manage it via dependencyManagement/BOM, and use Enforcer dependencyConvergence to detect conflicts in future builds.

### Exercise 3: A Catalog Is Not a Lockfile

A Gradle project has libs.versions.toml pinning jackson-databind 2.18.2, yet the dependency graph still changes after another library is upgraded.

**Question:** Why is a Version Catalog insufficient?

**Answer:** A catalog centralizes declared versions; it does not store the full transitive dependency resolution result. Enable dependency locking, generate and commit gradle.lockfile, and inspect the graph with dependencyInsight.

### Exercise 4: Checksum Generated on First Download

A developer runs Gradle to generate verification-metadata.xml from artifacts just downloaded from a repository. No step compares checksums against an independent source.

**Question:** Can the metadata be trusted immediately?

**Answer:** Not yet. That is trust-on-first-use; if the artifact or repository was compromised, the recorded checksums could inadvertently confirm malicious content. Cross-check digests or PGP fingerprints via trusted sources and review metadata before committing.

### Exercise 5: Upgrading a BOM

A PR upgrading a BOM changes versions of ten dependencies and several integration tests fail.

**Question:** How should this be handled?

**Answer:** Review the dependency graph/SBOM diff and BOM release notes, identify affected modules, check compatibility, and fix integration tests or configuration. Do not bypass all checks just to accept the new BOM.

### Exercise 6: Unpinned Plugin

All application dependencies have explicit versions, yet the Maven compiler plugin does not declare a version.

**Question:** Can the supply chain still fluctuate?

**Answer:** Yes. Build plugins are also external tools and can change behavior or their own dependencies. Pin plugins in pluginManagement, inspect the effective POM, and use Enforcer requirePluginVersions.

### Exercise 7: Unapproved Repository

A build adds an unfamiliar repository in order to download an internal dependency that shares a groupId with a public artifact.

**Question:** What risks must be evaluated?

**Answer:** There is a risk of dependency confusion or fetching artifacts from an unowned source. Verify the namespace, restrict groups via repository content filters/exclusive repositories, use an approved repository manager, and verify artifact provenance.

Secure dependency management requires combining **explicit versions, transitive dependency mediation rules, lock/verification metadata, controlled repositories, and reviewed updates**. When CI retains the dependency graph and verification evidence alongside releases, teams can explain exactly which components built each artifact and detect unexpected changes early.

## Official References

- [Apache Maven: Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency mediation, dependencyManagement, and versions.
- [Apache Maven: POM Reference](https://maven.apache.org/pom.html) — properties, dependencyManagement, pluginManagement, and profiles.
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/) — dependency convergence and build control rules.
- [Gradle: Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — centralized alias/version declarations.
- [Gradle: Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — locking resolved versions.
- [Gradle: Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — artifact checksums and signatures.
- [Gradle: Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html) — version constraints and rich versions.

The versions in these examples only illustrate configuration syntax and are not a list of latest versions or recommendations for every project. Check compatibility, release notes, and advisories before choosing versions for release.
