# Configuring Plugins and Pinning Verified Versions

When releasing a JVM library to Maven Central with Maven, the build outcome depends on many plugins: compiling source code, running tests, building source JARs, generating Javadoc, signing artifacts, and submitting publications to Central. If Maven is left to pick plugin versions automatically or each module declares a different version, the exact same source code can produce different results between a developer's machine and CI.

Therefore, projects must **explicitly declare which plugins are used, pin specific versions, and verify the configuration set before releasing**. Pinning versions enables reproducible builds, aids troubleshooting, and reduces the risk of unintended changes when plugins are updated.

## 1. Which Steps Do Maven Plugins Participate In?

Maven orchestrates the build process through lifecycles and plugins. Each plugin provides one or more goals; goals are invoked directly or bound to a phase in the lifecycle.

| Task group | Common plugin | Purpose |
| --- | --- | --- |
| Compilation | maven-compiler-plugin | Compile Java targeting the specified release/JDK |
| Unit testing | maven-surefire-plugin | Run unit tests in the test phase |
| Integration testing | maven-failsafe-plugin | Run integration tests in integration-test and verify phases |
| Packaging | maven-jar-plugin | Create the main JAR |
| Source code | maven-source-plugin | Create the source JAR with the sources classifier |
| API documentation | maven-javadoc-plugin | Generate Javadoc and build the Javadoc JAR |
| Artifact signing | maven-gpg-plugin | Create OpenPGP signatures for artifacts |
| Central publishing | central-publishing-maven-plugin | Package and submit publications to Central Portal |
| Build governance | maven-enforcer-plugin | Enforce rules on Maven/JDK/plugins/dependencies |

This list covers common groups and does not mean every project must declare all of them. Add only plugins serving actual library requirements; every added plugin is part of the toolchain requiring maintenance.

### Plugins and Dependencies Are Different Things

- **Dependencies** are libraries used by the application or library code being built.
- **Build plugins** are Maven tools used to execute build, test, packaging, or publishing tasks.

Plugins are declared in the build/plugins or build/pluginManagement section of the POM. Application dependencies are declared in dependencies or dependencyManagement. Never put Maven plugins into dependencies merely to pin plugin versions.

## 2. Distinguishing pluginManagement and plugins

These two sections serve different purposes:

| POM section | Role |
| --- | --- |
| build/pluginManagement/plugins | Stores default configurations and versions for modules to use when the plugin is declared/applied |
| build/plugins | Declares plugins actually used in the current build |

Example parent POM in a multi-module project:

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

Child modules can declare plugins to inherit the managed configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Versions 3.13.0 and 3.5.2 here are **illustrative pinned values in the example**, not claims that they are the latest versions or compatible with every JDK. Before using them in a real project, check compatibility, release notes, and organizational plugin policies.

For a single-module project, versions and configurations can be declared directly in build/plugins. For multi-module projects, centralizing management in the parent POM keeps modules on the same version set and reduces drift.

**Note:** pluginManagement is not a place to assume every optional plugin will run automatically. Plugins such as source or Javadoc must be declared/bound into the appropriate lifecycle so their goals execute.

## 3. Pinning Plugin Versions Using POM Properties

Placing versions in properties enables centralized management and easier review during upgrades:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <maven-compiler-plugin.version>3.13.0</maven-compiler-plugin.version>
    <maven-surefire-plugin.version>3.5.2</maven-surefire-plugin.version>
    <maven-source-plugin.version>3.3.1</maven-source-plugin.version>
    <maven-javadoc-plugin.version>3.11.2</maven-javadoc-plugin.version>
</properties>
~~~

Plugins in pluginManagement or build/plugins can reference the corresponding property inside their version tag. For example, the compiler plugin uses maven-compiler-plugin.version instead of repeating version numbers across multiple modules. When upgrading, the team only needs to review the change in one place.

Never use dynamic values like LATEST, RELEASE, or version ranges for build plugins in release workflows.

### Pinning Versions Does Not Mean Keeping Old Versions Forever

Pinning versions creates controlled change: builds continue using approved versions until the team intentionally upgrades. The team must still monitor security patches, compatibility bugs, and JDK support; if a plugin has issues, upgrade to a new verified version.

An explicit version in the POM is only **one part of reproducibility**. Maven runtime, JDK, OS configuration, plugin dependencies, and repository sources can also influence outputs. Therefore, manage the Maven Wrapper, JDK/toolchains, and dependency/plugin resolution per project policy.

## 4. Choosing Plugin Versions Based on Evidence

Do not pick a version solely because it has the highest number or because an old tutorial used it. For each plugin, verify:

1. **Publishing source:** was the plugin published by the official organization/maintainers?
2. **JDK compatibility:** does the plugin run on the JDK used on developer machines and CI?
3. **Maven compatibility:** what minimum Maven version does the plugin require?
4. **Release notes:** does the new version change configuration, default behavior, or migration requirements?
5. **Security and maintenance:** are there vulnerability advisories, known bugs, or recommended replacement versions?
6. **Integration capability:** does the plugin work properly with other plugins, the Maven lifecycle, and the project's Central Portal flow?
7. **Reproducibility:** does the same configuration build in a clean CI environment and developer machines matching the published baseline?

### Verification Sources

- Official plugin documentation pages and release notes.
- Plugin metadata/versions on Maven Central.
- Maven/JDK compatibility requirements stated in release documentation.
- Test builds on the JDK/Maven Wrapper actually used by the project.
- Inspecting the effective POM to confirm the final Maven-selected versions.

Do not treat search results showing a latestVersion field as an automatic recommendation. The latest version may require a newer JDK or introduce behavioral changes incompatible with the library's baseline.

### Documenting Verified Versions

A short tracking table can record:

| Plugin | Pinned version | Tested JDK/Maven | Result | Approver / team |
| --- | --- | --- | --- | --- |
| maven-compiler-plugin | 3.13.0 (example) | JDK 17, pinned Maven Wrapper | Build/test succeeded in test config | Build team |
| maven-source-plugin | 3.3.1 (example) | Same build environment | Source JAR contains expected source set | Build team |
| maven-javadoc-plugin | 3.11.2 (example) | Same build environment | Javadoc generated cleanly with no fatal errors | API team |
| central-publishing-maven-plugin | Project-approved version | Test release environment | Publication staging created and verified | Release team |

Illustrative values are not test results for any specific repository. When applying, replace them with versions verified by your team and archive the environment along with test outcomes.

## 5. Configuring Plugins for Library Builds

The following example illustrates pinning compiler, test, source, and Javadoc plugins. Project metadata is abbreviated to focus on plugins:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.11.2</version>
                <configuration>
                    <doclint>all</doclint>
                    <failOnError>true</failOnError>
                </configuration>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The versions in this example are illustrative values for pinning syntax. Before using them in a real project, verify them against current JDK, Maven Wrapper, and build requirements. Never copy a set of version numbers into production without running tests.

### Why Is the Compiler release Setting Important?

The maven.compiler.release property defines the target Java API and bytecode that the library commits to supporting. It differs from the JDK running Maven. For instance, building on JDK 21 while setting release 17 can produce an artifact targeting Java 17, provided the compiler plugin and toolchains are configured properly.

Do not confuse maven.compiler.release with the version of maven-compiler-plugin. One value controls the source compilation target; the other selects the build tool version.

## 6. Configuring the Maven Central Publishing Plugin

Central Publishing Maven Plugin is used to submit publications to Central Portal. Example configuration in a POM:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_VERIFIED_CENTRAL_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

Replace YOUR_VERIFIED_CENTRAL_PLUGIN_VERSION with a plugin version verified and pinned in the project. Never leave this placeholder in a release POM. publishingServerId must match the server ID in Maven settings.xml; user token details belong in settings, not in the POM.

Abbreviated settings.xml example:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>INJECT_TOKEN_USERNAME_AT_RUNTIME</username>
            <password>INJECT_TOKEN_PASSWORD_AT_RUNTIME</password>
        </server>
    </servers>
</settings>
~~~

Both placeholders are replaced with the user token in the runtime environment. Never commit settings containing tokens to Git.

### Separating Publishing Plugins From Build Plugins

Compiler, Surefire, Source, and Javadoc handle producing and checking content. Central Publishing Plugin handles submitting the publication. GPG Plugin handles signing. Separating roles helps teams pinpoint which phase failed and makes release configurations easier to audit.

A successful publish configuration does not prove artifacts have valid sources/Javadoc or valid signatures. Conversely, successful building and signing do not prove Central namespaces, metadata, or credentials are configured properly.

### Controlling Publish Timing

Before enabling automatic publishing, the team should decide whether a staging review step is needed. Initially, keeping an upload/submission workflow allows an owner to inspect the bundle and status before finalizing publishing. Enable automatic completion only after testing the flow, permissions, and response procedures thoroughly.

Goal names, configurations, and behaviors of the Central plugin may change across versions. Always follow the official documentation for the exact pinned version; never copy a configuration snippet from another version assuming parameters remain identical.

## 7. Binding Plugins to the Right Maven Lifecycle Phases

The standard Maven lifecycle has these common phases:

~~~text
validate
   |
compile
   |
test
   |
package
   |
verify
   |
install
   |
deploy
~~~

Meaning:

| Phase | Purpose |
| --- | --- |
| validate | Validate project structure and input metadata |
| compile | Compile main source code |
| test | Run unit tests |
| package | Package the JAR or primary artifact type |
| verify | Run configured supplementary verification checks |
| install | Install artifacts into the build machine's local repository |
| deploy | Push artifacts to the configured target repository |

A goal bound to a phase executes when Maven runs the lifecycle up to that phase. For example, source/Javadoc plugins bind to package to produce supplementary artifacts before verify; signing plugins can bind to verify per project setup; the Central plugin integrates with deploy per version instructions.

Never bind every goal arbitrarily to the same phase. Maintain a logical order: build artifacts first, inspect contents, sign final artifacts, and only then submit the publication. If signing occurs before artifacts are modified or replaced, signatures will no longer match.

## 8. Verifying Plugin Versions and Configurations

After pinning versions, inspect the effective POM and actual outputs.

### 8.1. Viewing the Effective POM

Run:

~~~bash
mvn help:effective-pom
~~~

The effective POM shows the final configuration after Maven merges the current POM, parent POM, properties, profiles, and plugin management. Check:

- Every critical plugin has an explicit version.
- Compiler release configuration matches the baseline.
- Source/Javadoc plugins have the desired executions and phases.
- Signing and Central Publishing plugins reference the right configurations.
- No profile overrides versions or disables checks unexpectedly.

You can write the output to a file for review:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

The effective POM is a build diagnostic output, not a file to publish alongside the library.

### 8.2. Inspecting Plugin Details

Maven Help Plugin can describe goals and parameters:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Ddetail
~~~

Specify an explicit plugin version when checking a pinned version. Consult the corresponding plugin documentation to confirm parameters and goals remain supported.

### 8.3. Verifying Builds in a Clean Environment

Run the Maven Wrapper pinned by the project:

~~~bash
./mvnw --version
./mvnw clean verify
~~~

On Windows you can use mvnw.cmd. Outputs must confirm:

1. Maven Wrapper uses the exact designated Maven version.
2. JDK matches the baseline.
3. Compilation and tests succeed.
4. Main JAR, source JAR, and Javadoc JAR are produced if required by the publication.
5. Javadoc has no fatal errors.
6. Signatures are generated and verified per policy.
7. Publication/staging contains the exact POM and artifacts.

Do not use -X on public CI without controlling credential logging. Debug logs can expose environment details or sensitive paths.

## 9. Pinning Maven Wrapper and the Build Environment

Even pinned plugins can yield different outputs if build machines use different Maven or JDK versions. Projects should use Maven Wrapper to standardize the Maven runtime:

~~~text
.mvn/
└── wrapper/
    ├── maven-wrapper.properties
    └── maven-wrapper.jar
mvnw
mvnw.cmd
~~~

In maven-wrapper.properties, pin a specific distribution, for example:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionSha256Sum=REPLACE_WITH_VERIFIED_SHA256
~~~

Maven 3.9.9 here is an example of an explicitly specified version, not a recommendation as the current version for all projects. Replace it with a tested and pinned Maven version. The SHA-256 value must come from a trusted release source and be independently cross-checked; never leave placeholders in final release configs.

The JDK must also be managed via toolchains, immutable-tagged CI images, or an organizationally standardized provisioning mechanism. Never rely on whatever random default JDK sits on a runner.

### Plugin Dependencies Can Also Affect Builds

A Maven plugin can pull in its own libraries. Pinning a plugin version does not necessarily lock all transitive dependencies of that plugin. For tighter control:

- Use trusted repositories and managed mirrors.
- Track plugin release notes and dependencies.
- Use dependency/plugin verification mechanisms aligned with organizational policy.
- Prevent build plugins from downloading from arbitrary unapproved sources.
- Retain build environment details and plugin versions in release logs.

## 10. Automatically Checking Unpinned Plugin Versions

Maven Enforcer Plugin can enforce rules requiring plugin versions. Example configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>YOUR_VERIFIED_ENFORCER_VERSION</version>
    <executions>
        <execution>
            <id>enforce-build-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requirePluginVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Replace YOUR_VERIFIED_ENFORCER_VERSION with an explicit tested version. The requirePluginVersions rule detects plugins lacking explicit versions per Enforcer policy. For projects with default lifecycle plugins or parent-provided plugins, inspect the effective POM and handle legitimate exceptions rather than suppressing warnings wholesale.

Additional rules such as minimum Maven/JDK requirements or banning dynamic dependency versions can be added depending on Enforcer version and organizational policy. Place rules in validate so configuration errors are caught early, before building or publishing.

## 11. Controlled Plugin Upgrade Workflow

When a plugin must be upgraded, proceed in order:

1. Identify the upgrade reason: security patch, bug fix, new JDK requirement, or needed feature.
2. Read release notes of the target version and intermediate versions for breaking changes.
3. Check Maven/JDK requirements and parameters used in the POM.
4. Update the exact property or pluginManagement entry; avoid changing multiple unrelated plugins together.
5. Run a clean build, tests, Javadoc, and inspect artifacts.
6. View the effective POM to confirm the new version applies to the right modules.
7. Test publication into a staging/test repository environment if the change affects signing or publishing.
8. Review diffs and record rationale, results, and approvers.

Never upgrade plugin versions directly on a release branch without testing. If a plugin upgrade alters filenames, metadata, classifiers, or signatures, re-verify the entire bundle.

### Example Version Change

Before:

~~~xml
<maven-javadoc-plugin.version>3.11.2</maven-javadoc-plugin.version>
~~~

After:

~~~xml
<maven-javadoc-plugin.version>NEW_VERIFIED_VERSION</maven-javadoc-plugin.version>
~~~

NEW_VERIFIED_VERSION is only a placeholder in the example. In real commits, replace it with an explicit verified version; never leave placeholders or version ranges in release configurations.

## 12. Common Issues and Remediation

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Maven warns plugin version missing | Plugin unpinned or not inheriting configuration from parent | Add explicit version in build/plugins or pluginManagement and inspect effective POM |
| New plugin behaves differently locally vs. CI | Different Maven/JDK or profiles | Use Maven Wrapper, standardize JDK/toolchains, and compare effective POMs |
| PluginManagement has config yet goal does not run | Plugin not declared/bound to the right lifecycle | Add plugin to build/plugins or configure execution in the right phase |
| Source/Javadoc JAR missing | Plugin not activated or wrong execution/phase | Check build/plugins, goals, and package phase |
| Javadoc plugin fails after JDK upgrade | Doclint or JDK API changes | Read errors, update comments/links, and check plugin compatibility |
| CI publish fails while build succeeds | Central plugin, server ID, or credentials misconfigured | Check publishingServerId, settings.xml, and user token |
| Artifacts created yet signatures missing | GPG plugin did not run or key not loaded | Check execution/phase, GPG agent, and signature verification step |
| One module uses a different plugin version | Parent lacks central management or child overrides it | Inspect effective POM per module and remove unintended overrides |
| Enforcer reports plugin lacks version | Default lifecycle plugin or optional plugin unmanaged | Inspect inherited plugins, declare versions, and configure justified exceptions |
| Plugin upgrade alters output | Plugin changed defaults or archive structure | Compare old/new publications, inspect POM, JAR, classifiers, and signatures |

When failures occur, inspect sequentially **Maven/JDK → effective POM → plugin versions → lifecycle executions → artifact outputs → signing → publishing**. Never resolve issues by stripping out verification steps just to make the pipeline pass.

## 13. Practice Exercises

### Exercise 1: pluginManagement or plugins?

A parent POM declares maven-source-plugin in pluginManagement. A child module runs mvn package yet no source JAR is produced.

**Question:** What must be checked?

**Answer:** pluginManagement stores configuration/management rules; verify the plugin is declared/applied and has an execution binding goal jar-no-fork to the package phase. Inspect the child module's effective POM to confirm the plugin and execution are active.

### Exercise 2: Why Not Use LATEST?

A team member suggests setting a plugin version to LATEST so Maven automatically picks the newest release.

**Question:** Why is this unsuitable for releases?

**Answer:** Build outcomes can shift over time or as repository metadata changes. Pinning an explicit verified version keeps builds stable and enables deliberate review during upgrades.

### Exercise 3: Compiler Plugin and Java Release

A POM pins maven-compiler-plugin at version 3.13.0 and sets maven.compiler.release to 17.

**Question:** Do these two values describe the same thing?

**Answer:** No. 3.13.0 is the version of the compiler plugin tool; 17 is the target Java release/API/bytecode the project targets.

### Exercise 4: CI Uses a Different Maven Than Local

A developer machine uses Maven 3.9.x, while CI uses a preinstalled Maven of unknown version. Builds yield different results even though the POM pins plugins.

**Question:** What additional control is needed?

**Answer:** Pin the Maven runtime with Maven Wrapper, verify the JDK/toolchain, and configure CI to run the wrapper. Record build environment details for comparison.

### Exercise 5: Central Plugin Fails Authentication

The publish plugin references publishingServerId as central, yet settings.xml only declares server ID maven-central.

**Question:** Where should this be fixed?

**Answer:** Synchronize the ID between publishingServerId and settings.xml, for instance using central in both. Keep the user token in settings/secret store, never in the POM.

### Exercise 6: Upgrading the Javadoc Plugin

After upgrading the Javadoc plugin, the build starts failing because comments lack @param tags and API links are invalid.

**Question:** Should doclint be disabled immediately?

**Answer:** No, do not disable it immediately. Read the error messages, fix documentation and links, and verify classpath/JDK compatibility. Adjust check rules only with a justified, reviewed exception.

A maintainable Maven configuration requires **pinning explicit plugin versions, verifying compatibility, and confirming effective POMs and outputs for every release**. When the Maven Wrapper, JDK, build plugins, signing plugins, and the Central plugin are managed consistently, JVM library releases become reproducible, easy to investigate, and resilient against unexpected changes.
