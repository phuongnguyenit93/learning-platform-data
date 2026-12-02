# Inspecting the Generated POM Instead of Only Looking at Input Build Configuration

A Maven project can build successfully yet still publish a POM unsuitable for consumers. The source POM may inherit from a parent, use properties and profiles, or be flattened by a plugin before publishing. Therefore, the contents of `pom.xml` edited by developers are not necessarily identical to the POM Maven installs into the local repository or uploads to Maven Central.

In the **Publication POM** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, inspecting the generated POM helps confirm that coordinates, dependencies, scopes, project metadata, and references all match the release. The goal is to inspect the **actual POM file that will be distributed**, rather than only reading the input build configuration.

## 1. Distinguishing Source POM, Effective POM, and Publication POM

In a Maven project, three concepts are easily confused:

| Concept | How it is formed | What is it used for? | Guaranteed to be the published file? |
| --- | --- | --- | --- |
| **Source POM** (`pom.xml`) | File managed by the development team in the source repository. | Declares project, inheritance, properties, profiles, dependencies, plugins, and build config. | Not guaranteed; plugins may transform the POM before install/deploy. |
| **Effective POM** | Maven model after merging the current POM, parent, super POM, properties, and active profiles. | Explains the actual Maven configuration applied to the current run. | Not by default; it is the effective model for building, not always the distributed POM. |
| **Publication POM** | POM file attached to the artifact installed/deployed or included in the release bundle. | Used by Maven and consuming tools to read coordinates, dependencies, and library metadata. | Yes; this is the file to inspect directly before and after publishing. |

For example, a source POM might only declare:

```xml
<parent>
    <groupId>dev.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>5.0.0</version>
</parent>

<artifactId>retry-client</artifactId>

<properties>
    <revision>1.6.0</revision>
</properties>
```

The `groupId` field and potentially version configuration are inherited or interpolated from parent/properties. Someone reading only the source POM may not see the complete final model.

**Key takeaway:** the effective POM is useful for understanding what configuration a Maven build will use; the publication POM determines what dependencies and metadata consumers receive. Inspect both because they answer different questions.

## 2. Generating and Reading the Effective POM

The Maven Help Plugin can export the effective POM to a file for inspection. In the project directory, run:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

If the release uses a `release` profile, activate the corresponding profile when generating the effective POM:

```bash
mvn -Prelease help:effective-pom -Doutput=target/effective-pom-release.xml
```

You can inspect which profiles are active:

```bash
mvn help:active-profiles
```

And list all profiles declared in the project:

```bash
mvn help:all-profiles
```

The effective POM output reflects the profiles actually activated in that run. A profile can be activated via `-P`, properties, JDK, operating system, or `settings.xml`. A profile that only activates on the publisher's machine can cause configuration to differ from CI or consumers' machines; document the environment and activation method clearly.

When you need to know a single specific value, use the Maven Help Plugin to evaluate an expression:

```bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
```

These commands help confirm the coordinates Maven understands in the current run. They do not replace opening the actual publication POM.

### What the Effective POM Helps Catch

- `groupId` and `version` inherited from a parent or derived from properties.
- Dependencies added via profiles, parent, or dependency management.
- Plugin versions and build configurations actually in effect.
- Properties that have been interpolated or still remain as placeholders.
- Repository/profile configurations that could make builds on the publisher's machine differ from CI.

The effective POM often contains extensive build-oriented configuration such as plugins, reporting, and profiles. Do not blindly use the entire file as the release POM. The publication POM should reflect the dependency model and metadata needed by library users while avoiding machine-specific build config.

## 3. Finding the Exact POM Maven Will Distribute

The file to inspect is the POM attached to the artifact at the install/deploy step or placed inside the release file set. How to locate it depends on the workflow:

- After `mvn install`, inspect the POM installed in the local repository by GAV.
- If the project uses Flatten Maven Plugin, inspect the flattened file generated by the plugin and how the plugin replaces the POM for install/deploy phases.
- If using staging or Central Portal, inspect the POM inside the outgoing bundle.
- After releasing, download the POM using the Maven Repository Layout URL to verify the actual content consumers receive.

Example GAV:

```text
dev.acme:retry-client:1.6.0
```

Default local repository path on Unix-like systems:

```text
~/.m2/repository/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

On Windows, the default path typically starts from:

```text
%USERPROFILE%\.m2\repository\dev\acme\retry-client\1.6.0\retry-client-1.6.0.pom
```

You can find the POM by GAV in the local repository after running `mvn install`. However, the local repository may already hold an old version from a previous build; ensure the latest install actually created/updated the artifact rather than reading a stale cached copy.

For Maven Central, the POM URL has the form:

```text
https://repo.maven.apache.org/maven2/dev/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

This is an illustrative URL for a fictional GAV. Before release, inspect the POM in staging/bundle; after release, download it from the public repository to verify distributed content.

### Watch Out for Flatten Maven Plugin

Some projects use `flatten-maven-plugin` to generate a POM that strips or transforms elements unneeded by consumers, such as inheritance info or internal build configuration. In that case, the POM used for install/deploy may be the flattened file instead of the source POM.

When using this plugin:

1. Read the plugin configuration, including execution timing, mode, and retained elements.
2. Run the release lifecycle in the exact expected profile/environment.
3. Open the generated flattened POM.
4. Inspect the POM in the local repository or staging to verify the right file was distributed.
5. Do not manually edit the generated file as a long-term fix; update the source POM or plugin configuration and rebuild.

Not every Maven project needs to flatten its POM. If the parent POM is publicly published and consumers can resolve it, retaining the parent relationship can be valid. What matters is that the publication POM enables consumers to resolve all necessary information in supported environments.

## 4. Checking Coordinates, Inheritance, and Property Interpolation

The publication POM must accurately identify the artifact. Cross-check these fields:

| Field | Must verify |
| --- | --- |
| `groupId` | Matches the organization's verified namespace and expected coordinates. |
| `artifactId` | Matches the artifact name consumers declare. |
| `version` | Fixed release version, with no `-SNAPSHOT` suffix when publishing to Maven Central releases. |
| `packaging` | Matches the released product, e.g., `jar` or `pom`. |
| `name`, `description`, `url` | Accurately describe the project and provide useful information for consumers. |

For projects using CI-friendly versions such as `revision`, the source POM may declare:

```xml
<properties>
    <revision>1.6.0</revision>
</properties>

<version>${revision}</version>
```

The actual value must be resolved properly during build/release. If the publication POM still leaves a placeholder consumers cannot resolve, dependency downloads may fail or produce wrong coordinates.

Some projects use a parent to declare shared versions. If the publication POM continues referencing that parent, consumers must be able to download it from configured repositories. The `relativePath` field in a POM only helps Maven locate the parent in the current project's filesystem; it cannot substitute for publishing the parent POM so external users can resolve it.

**Verify both coordinates and parent relationships:** do not check only `project.version` from the build run. Inspect `<parent>` in the distributed POM, the parent artifact's location, and parent resolution in an independent consumer.

## 5. Checking Dependencies, Scopes, and Dependency Management

This is the part that affects library users most directly. The publication POM must accurately describe the dependencies consumers need for compile and runtime.

Example POM:

```xml
<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>retry-api</artifactId>
        <version>1.2.0</version>
        <scope>compile</scope>
    </dependency>

    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>retry-engine</artifactId>
        <version>2.1.0</version>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

In a library's publication POM:

- `compile` dependencies are typically needed on the consumer's compile and runtime classpaths.
- `runtime` dependencies are needed at runtime, but not for compiling the consumer's direct API usage.
- `test` dependencies belong only to the published project's own tests and should not propagate to consumers.
- `provided` dependencies indicate the runtime environment is expected to supply them; use them consistently with the library's deployment contract.
- `optional` dependencies are not propagated automatically like regular mandatory dependencies; documentation should clearly state when an optional feature requires users to declare them additionally.

If a dependency required for the public API is mistakenly set to `runtime` or `optional`, consumers may hit compile errors or missing classes at runtime. If test dependencies are placed in `compile`, users will have to resolve unnecessary libraries.

### Dependency Management and BOMs

`dependencyManagement` in a POM manages default versions/scopes for dependencies when they are declared. It does not mean every dependency listed in `dependencyManagement` automatically becomes a runtime dependency of the library.

Example of a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.acme</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>5.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Consumers import the BOM in `dependencyManagement` to share managed versions. If your release relies on a BOM, confirm that BOM has been published and consumers can download it. Avoid letting the publication POM reference an internal BOM existing only on a local machine or private company repository.

### Exclusions and Optional

A POM may declare exclusions to exclude a transitive dependency. Verify they are genuinely necessary and do not accidentally drop a runtime class the library requires. An exclusion affects only a specific dependency path, not a command to remove a dependency across every branch of the entire tree.

When the source POM uses profiles to add dependencies, inspect the effective POM in the exact release profile and the actually published POM. A dependency present only in a dev profile may be absent in release; conversely, a release profile may unexpectedly add an internal dependency.

## 6. Checking Project Metadata and Information That Should Not Be Published

The publication POM is a public document describing the artifact. Fields typically needing verification include:

- Project name, description, and URL.
- Accurate project license.
- Developer and SCM matching the source repository.
- Dependencies and dependency management needed by consumers.
- Issue management or organization info if used by the project and safe to disclose publicly.

Example metadata snippet:

```xml
<name>Retry Client</name>
<description>Client library for retry-aware operations</description>
<url>https://example.org/retry-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<scm>
    <connection>scm:git:https://example.org/acme/retry-client.git</connection>
    <url>https://example.org/acme/retry-client</url>
</scm>
```

These values are examples only; do not copy them if they do not reflect the project's actual license or repository.

Specifically audit fields and elements that might carry private environment information:

| Content | How to handle in a public POM |
| --- | --- |
| Internal repository URLs in `<repositories>` | Remove or replace with an appropriate public repository; consumers should not depend on inaccessible repos. |
| Credentials, passwords, tokens | Never put in the POM. Maven credentials belong in user or CI settings/secret stores. |
| Personal machine paths | Remove from metadata, plugin configs, or published properties. |
| Staging/private URLs | Do not leave as mandatory dependency sources for consumers. |
| Wrong or unintentionally private SCM info | Fix or omit per the project's disclosure policy. |
| Release/build-only profiles | Do not let unnecessary internal configuration leak into consumer POMs. |

`distributionManagement` typically configures where the project publishes artifacts. It is not dependency information consumers need to download the library from Maven Central. Do not embed usernames/passwords in this field; publishing credentials must be supplied via Maven settings or protected CI secrets. Inspect the publication POM to see exactly what configuration was retained.

## 7. Comparing the Publication POM Against Input Build Configuration

A systematic way to verify is creating a comparison checklist. The two POMs do not need to match line by line; **consumer-facing semantics** must be preserved.

| Item | Reference source | Expected result in publication POM |
| --- | --- | --- |
| GAV | Source POM, parent, and CI release properties | Exact coordinates, fixed release version. |
| Packaging | Project config and actual artifact | Matches artifact type; do not declare JAR if publishing only a POM/BOM. |
| Parent | Source POM and parent-publishing repository | Parent is resolvable or necessary content has been flattened. |
| Properties | Effective POM and publication POM | Placeholders resolved properly; no unexpected environment values remain. |
| Dependencies | Effective POM and actual API/runtime | Required dependencies present with accurate version/scope/optional/exclusions. |
| Dependency management | BOM/parent and version policy | BOM/parent are public and resolvable by consumers. |
| License/SCM/developer | Actual project metadata | Accurate, with no sample placeholder values remaining. |
| Repositories | Source POM, profiles, and effective model | Does not rely on unintended internal/staging repositories. |
| Build plugins/config | Effective POM and published POM | Retains only content needed by consumers; does not leak build-machine config. |

A publication POM being smaller than the source POM is normal if a flatten plugin strips build-only configuration. Conversely, the publication POM may contain inherited or interpolated dependencies not visible in the source file. What matters is being able to explain the differences and confirming the final result.

### Do Not Confuse Effective POM with Consumer POM

The effective POM may contain compiler, surefire, javadoc, signing plugins, and build configurations. Consumers do not need to run the library's publishing plugins to use the dependency. Therefore:

- Use the effective POM to understand the applied Maven configuration.
- Use the POM in the local repository/staging/public repository to inspect the distributed data.
- Use an independent consumer project to confirm Maven actually resolves and uses the published artifact.

## 8. Testing the POM in an Independent Consumer

The publication POM is only truly verified when another project can consume it. Create a consumer outside the library's reactor and use the release GAV, without `systemPath` or source module references.

Example dependency:

```xml
<dependency>
    <groupId>dev.acme</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
```

In the consumer project, run:

```bash
mvn -B -ntp dependency:tree -Dincludes=dev.acme:retry-client
mvn -B -ntp clean verify
```

To prevent pre-installed artifacts from masking publishing errors, run in an independent CI environment with an empty local repository and explicit settings. Example:

```bash
mvn -B -ntp \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  clean verify
```

Here `settings-clean.xml` is minimal and contains no internal mirrors/repositories; the consumer declares no extra private repositories. On Windows shells, use a single-line command:

```text
mvn -B -ntp -s settings-clean.xml -gs settings-clean.xml -Dmaven.repo.local=.m2-isolated clean verify
```

Results to confirm:

1. The POM with the exact GAV downloads from the expected repository.
2. Transitive dependencies in the POM resolve without pointing to internal artifacts.
3. The consumer compiles against the API and tests invoke representative functionality.
4. The dependency tree reflects the expected versions and scopes.
5. No manually installed JARs or files from the publisher's workspace are needed.

If the build fails, categorize the error before fixing: wrong coordinates in POM, undownloadable parent/BOM, missing dependency, version conflict, unsynced artifact, or differently configured network/repository environment.

## 9. Integrating POM Inspection into CI/CD

A release workflow can be organized in this order:

```mermaid
flowchart TD
    A[Checkout source and choose release version] --> B[Activate release profile]
    B --> C[Generate Effective POM]
    C --> D[Build and produce artifact]
    D --> E[Collect POM to be published]
    E --> F[Verify GAV, parent, dependencies, and metadata]
    F --> G{POM meets requirements?}
    G -- No --> H[Fix source/plugin/profile and rebuild]
    G -- Yes --> I[Consumer smoke test on clean repository]
    I --> J{Consumer resolves and passes tests?}
    J -- No --> H
    J -- Yes --> K[Sign the exact final bundle]
    K --> L[Upload to staging/release]
    L --> M[Re-read public POM and verify]
```

In CI, retain a consistent set of evidence:

- Source commit and release version.
- Profile, JDK, Maven, and build parameters.
- Effective POM for investigation.
- Actual POM inside the bundle/staging.
- List of resolved dependencies and consumer test results.
- Artifact checksums before signing and verification results after downloading from the target repository.

If using a plugin that generates a flattened POM, the inspection step must read the **actual flattened file**, not just the effective POM. If using Central Portal, inspect the POM file inside the upload bundle and download the POM from Maven Central after release. Do not conclude a release succeeded merely because the upload command exited without error.

## 10. Hands-On Exercise: Detecting a Broken Publication POM

A project has a source POM:

```xml
<parent>
    <groupId>dev.acme</groupId>
    <artifactId>company-parent</artifactId>
    <version>4.2.0</version>
</parent>

<artifactId>report-client</artifactId>

<properties>
    <revision>2.5.0</revision>
</properties>

<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>report-api</artifactId>
        <version>1.4.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Yet the POM inside the release bundle contains:

```xml
<groupId>dev.acme</groupId>
<artifactId>report-client</artifactId>
<version>2.5.0</version>

<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.internal.example/snapshots</url>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>dev.acme</groupId>
        <artifactId>report-api</artifactId>
        <version>1.4.0</version>
        <scope>compile</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
```

**Questions:**

1. Do the GAV coordinates in the publication POM match the source POM and release version?
2. What problem does the JUnit dependency cause for consumers?
3. Is the `company-snapshots` repository appropriate in a public library POM?
4. Which files should be inspected to understand why the POM was transformed?
5. What test proves the fixed POM works from an external environment?

**Solution guide:**

1. GAV `dev.acme:report-client:2.5.0` matches the parent/group and revision property as shown, though you must still verify the actual version in the release build run.
2. JUnit is only for the published project's tests. Putting it in `compile` scope forces consumers to download an unnecessary dependency and can cause conflicts.
3. A public POM should not require consumers to access an internal snapshot repository. Inspect which profile or plugin added this repository and strip private config from the publication POM.
4. Compare the source POM, effective POM in the release profile, Flatten Maven Plugin configuration (if any), and the POM inside the bundle. Identify the exact step that changed the scope or added the repository.
5. Create an independent consumer with an empty local repository, configure only Maven Central, declare the release GAV, run dependency tree, and run tests invoking the real API. The result must not depend on any company repository or manually installed artifacts.

## 11. Pre-Release POM Acceptance Criteria

| Item | Acceptance condition |
| --- | --- |
| GAV and packaging | Matches namespace, artifact, release version, and package type. |
| Parent/properties | Parent is resolvable or handled properly; versions/properties leave no broken placeholders. |
| Dependencies | Accurate compile/runtime/provided/optional/exclusions; no test dependencies leaked to consumers. |
| BOM/dependency management | Required BOMs and parents are published and accessible. |
| Project metadata | License, SCM, developer, name, description, and URL are accurate. |
| Repositories | No unintended staging/snapshot/internal URLs in the public POM. |
| Credentials | No tokens, passwords, private keys, or paths containing secrets. |
| Actual POM | Inspected the exact file inside the bundle/staging or local repository after the release lifecycle. |
| Consumer | A project outside the reactor resolves dependencies and runs tests from the expected repository. |
| Evidence | Saved effective POM, publication POM, logs, GAV, checksums, and consumer test results. |

A good publication POM is the library's consumption contract. It accurately describes the artifact, dependencies, and project info so Maven can resolve the library in another environment. By inspecting the source POM, effective POM, and especially the actual distributed POM, the release team can catch discrepancies before a release becomes users' dependencies.
