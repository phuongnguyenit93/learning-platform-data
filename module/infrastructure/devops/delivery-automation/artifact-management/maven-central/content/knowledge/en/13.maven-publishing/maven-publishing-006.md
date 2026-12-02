# Creating a Dedicated Release Profile and Inspecting Execution Phases

A Maven project typically has two ways of running: daily builds to compile/test, and release builds to produce full artifacts, sources, Javadoc, signatures, and then send the product to the target repository. If release configuration always runs in every build, developers might need signing keys or publishing credentials just to run unit tests. Conversely, if publishing configuration is not activated at the right time, the pipeline may build a JAR yet miss signatures or skip uploading.

Maven solves configuration selection using **profiles**, while step execution is governed by **lifecycles and phases**. Profiles select plugins, properties, and configurations; lifecycles determine when plugin goals run.

This lesson belongs to the **Publishing with Maven** chapter, focusing on creating a dedicated release configuration, intentionally activating profiles, understanding phases from package through deploy, and verifying what Maven actually executed before publishing a library to Maven Central or a remote Maven repository.

## 1. Distinguishing Profile, Lifecycle, Phase, and Goal

| Concept | Meaning | Example |
|---|---|---|
| **Profile** | A configuration set activatable by ID or condition | `release`, `integration-test` |
| **Lifecycle** | Ordered sequence of tasks executed by Maven | `clean`, `default`, `site` |
| **Phase** | A point in a lifecycle; Maven runs preceding phases in order | `package`, `verify`, `install`, `deploy` |
| **Plugin** | Component providing tasks for Maven | Maven Compiler Plugin, Source Plugin |
| **Goal** | A specific task of a plugin | `compiler:compile`, `source:jar-no-fork`, `gpg:sign` |
| **Plugin execution** | Binding a goal to a phase and configuring parameters | Goal `gpg:sign` runs at phase `verify` |

A profile does not execute tasks by itself. It adds plugin configurations and executions. When the profile is active, executions bound to corresponding phases join the lifecycle.

For example, the `release` profile adds an execution creating the Sources JAR:

~~~xml
<profile>
    <id>release</id>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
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
        </plugins>
    </build>
</profile>
~~~

When running `mvn package -Prelease`, Maven executes the lifecycle up to phase `package` and runs the goal bound to that phase.

### 1.1. A Profile Is Not the Maven Release Plugin

Easily confused terms:

- **Maven profile:** a mechanism for selecting configurations by ID or activation condition.
- **Maven Release Plugin:** supports SCM-based release workflows, typically with goals `release:prepare` and `release:perform`.
- **Central Publishing Maven Plugin:** integrates submitting deployment bundles to Central Publishing Portal.
- **Maven Deploy Plugin:** deploys artifacts to a remote Maven repository per `distributionManagement`.

A project may use these components in the same workflow, yet each has a distinct role. Running `mvn -Prelease` does not create Git tags, increment versions, or upload without a configured publisher.

## 2. Designing an Intentional Release Profile

A release profile typically groups tasks needed only when cutting a release:

- Producing the Sources JAR.
- Producing the Javadoc JAR.
- Signing artifacts.
- Enabling publisher configuration.
- Checking release-specific metadata or properties.

Compilation, unit tests, and basic quality checks should still run in ordinary builds so developers do not need Central tokens or private keys just to verify changes.

Example structure:

~~~xml
<profiles>
    <profile>
        <id>release</id>
        <properties>
            <maven.compiler.release>17</maven.compiler.release>
        </properties>
        <build>
            <plugins>
                <!-- Source, Javadoc, signing, and publisher plugins -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is an illustrative structure. The Java release value must align with the library's published baseline. Never put secrets or credentials into a profile's `properties`.

### 2.1. Activating a Profile by ID

~~~bash
# Ordinary build, release profile disabled
mvn clean verify

# Build through verify with release configuration
mvn clean verify -Prelease

# Run lifecycle through deploy with release configuration
mvn clean deploy -Prelease
~~~

`-Prelease` activates the profile with ID `release`. Multiple profiles can be activated as a comma-separated list if needed, such as `-Prelease,ci`.

For release pipelines, activating profiles explicitly in commands or workflows helps reviewers know which configuration ran. Do not let a release profile auto-activate on every machine due to a generic condition like OS or JDK unless intentionally controlled.

### 2.2. Profiles Can Be Activated by Conditions

Maven supports activation by property, JDK, OS, file, and other conditions. Example:

~~~xml
<profile>
    <id>release</id>
    <activation>
        <property>
            <name>performRelease</name>
            <value>true</value>
        </property>
    </activation>
    <build>
        <!-- Release configuration -->
    </build>
</profile>
~~~

When running `mvn clean deploy -DperformRelease=true`, the profile activates via the property. This works well when pipelines standardize property names, provided the property is never set accidentally in regular build environments.

For critical releases, activation via `-Prelease` is usually clearer and easier to audit. If using property activation, document the condition in build docs and verify which profiles are active.

### 2.3. Be Careful With `activeByDefault`

A profile with `<activeByDefault>true</activeByDefault>` activates whenever no other profile in the same POM is activated. This is handy for default configs, yet should not be used to turn on a release profile on developer machines.

Keep the release profile off until a release command or condition explicitly requests it. This reduces the chance of an ordinary `mvn install` unexpectedly demanding signing keys or upload credentials.

## 3. Understanding Lifecycles and Phases Required for Releases

Maven has three built-in lifecycles:

- `clean`: deletes outputs from previous builds.
- `default`: compiles, tests, packages, installs, and deploys the project.
- `site`: generates site/documentation per configured plugins.

Each lifecycle consists of ordered phases. When invoking a phase, Maven runs all preceding phases within that same lifecycle.

For a typical JAR project, key phases of the default lifecycle include:

| Phase | General purpose |
|---|---|
| `validate` | Validate project and required information |
| `compile` | Compile main source code |
| `test` | Run unit tests |
| `package` | Package the main artifact, typically a JAR |
| `verify` | Run supplementary checks after packaging |
| `install` | Install artifacts into the local repository |
| `deploy` | Deploy artifacts to a remote repository or trigger configured publisher |

~~~mermaid
flowchart TD
    A["validate"] --> B["compile"]
    B --> C["test"]
    C --> D["package"]
    D --> E["verify"]
    E --> F["install"]
    F --> G["deploy"]
~~~

Maven has many intermediate phases, and plugins can bind goals to appropriate phases. The diagram highlights milestones release pipelines typically need to inspect.

### 3.1. `clean` Belongs to a Separate Lifecycle

The command:

~~~bash
mvn clean deploy -Prelease
~~~

executes the `clean` lifecycle up to phase `clean`, and then executes the `default` lifecycle up to `deploy`. `clean` is not a phase preceding `validate` inside the default lifecycle.

This is why `clean` is commonly placed before `verify` or `deploy`: it clears stale outputs so a new build cannot accidentally pick up files from a prior run. In multi-module builds, the clean plugin also handles module outputs per project config.

### 3.2. `verify`, `install`, and `deploy` Are Not Equivalent

| Command | Stopping point | Installs to local repository? | Pushes to remote? |
|---|---|---:|---:|
| `mvn package` | `package` | No | No |
| `mvn verify` | `verify` | No | No |
| `mvn install` | `install` | Yes | No |
| `mvn deploy` | `deploy` | Yes, via prior phases | Yes, if publisher/repository is configured |

`verify` suits checking builds, tests, sources/Javadoc, and signatures without shipping artifacts. `install` is useful for local testing. `deploy` is the milestone distributing to remotes per configured mechanisms.

With Central Publishing Plugin, the plugin integrates into the deploy lifecycle to send the deployment bundle to Central Portal. That does not mean every `mvn deploy` on every project automatically publishes to Central; the plugin must be configured and the right profile active.

## 4. Binding Plugins to Appropriate Phases

Plugin goals can be invoked directly on the command line or bound to lifecycles using `<executions>`. For releases, phase binding ensures pipelines run steps in a consistent order.

| Task | Example goal | Typical bound phase |
|---|---|---|
| Build Sources JAR | `source:jar-no-fork` | `package` |
| Build Javadoc JAR | `javadoc:jar` | `package` |
| Sign artifacts | `gpg:sign` | `verify` |
| Install locally | Maven Install Plugin lifecycle binding | `install` |
| Publish remotely | Deploy/Publisher plugin | `deploy` |

Check the documentation of pinned plugins because default phases, parameters, and behavior can differ across versions. When configuring phases explicitly, ensure artifacts are generated before the signing step needs to process them.

### 4.1. Building the Sources JAR

~~~xml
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
~~~

The goal creates the Sources JAR and attaches it to the project artifact set. When the build reaches `package`, the sources file is created so later phases can install or publish it with the main artifact.

### 4.2. Building the Javadoc JAR

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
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
~~~

The Javadoc JAR must be generated from the same source revision as the main JAR. If Javadoc Plugin reports errors due to docs or JDK, resolve them per project quality policy before releasing.

### 4.3. Signing in the `verify` Phase

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.7</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

When the lifecycle reaches `verify`, the plugin signs artifacts according to configuration and plugin version. How private keys, passphrases, GPG executable, and pinentry are supplied depends on the environment. Never record keys or passphrases in POMs, scripts, or logs.

With signing at `verify`, `mvn clean verify -Prelease` builds and signs artifacts without uploading yet. Running `mvn clean deploy -Prelease` passes through `verify` before reaching `deploy`, so signatures are generated prior to submitting the bundle.

## 5. Example Release Profile for Artifacts

The following POM snippet combines plugins generating sources, Javadoc, and signatures inside one profile. Plugin versions are pinned examples; projects must test them against actual JDK/Maven versions and update per dependency/plugin policies.

~~~xml
<profiles>
    <profile>
        <id>release</id>
        <build>
            <plugins>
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

                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-gpg-plugin</artifactId>
                    <version>3.2.7</version>
                    <executions>
                        <execution>
                            <id>sign-artifacts</id>
                            <phase>verify</phase>
                            <goals>
                                <goal>sign</goal>
                            </goals>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
~~~

With this configuration:

- `mvn clean verify` does not activate the `release` profile, so it runs only the ordinary build.
- `mvn clean verify -Prelease` produces main artifact, sources/Javadoc, runs tests/verify, and signs per configuration, without uploading.
- `mvn clean deploy -Prelease` executes prior phases and proceeds to the configured deploy step.

The snippet above does not yet declare Central Publishing Plugin or a remote repository. Add the right publisher per release target.

## 6. Distinguishing Publishing to a Maven Repository vs. Central Portal

Maven can push artifacts to a remote Maven repository via the traditional Deploy Plugin. Maven Central uses Central Publishing Portal and compatible publishing tooling to receive deployment bundles.

### 6.1. Standard Remote Maven Repository

For Nexus, Artifactory, or a compatible Maven repository, publishers typically configure `distributionManagement`:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://artifacts.example.org/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://artifacts.example.org/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

URLs are examples only. Maven Deploy Plugin selects the target based on version and release/snapshot policies. Credentials come from `settings.xml` via matching server IDs.

When running `mvn deploy`, Maven runs phases before `deploy`, then deploys artifacts to the destination repository. Repositories may enforce their own policies on release immutability, snapshots, write permissions, and metadata.

### 6.2. Maven Central Publishing Portal

For Central, Sonatype's `central-publishing-maven-plugin` can be used. The plugin integrates with the Maven deploy lifecycle to build/submit deployment bundles to Central Publishing Portal per its configuration.

Example plugin configuration inside a release profile:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.9.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <tokenAuth>true</tokenAuth>
        <autoPublish>false</autoPublish>
    </configuration>
</plugin>
~~~

This is an illustrative configuration; verify the plugin version supported by Central and that version's documentation before applying. `publishingServerId` links to the server ID in Maven settings. `autoPublish` determines whether the plugin automatically publishes the deployment after validation passes or leaves it awaiting action/control per the chosen workflow.

`extensions=true` lets the plugin hook into the Maven lifecycle. In real projects, verify the plugin is loaded when the profile is activated and `deploy` is handled by Central Publishing rather than simultaneously sending the same artifact to another unintended endpoint.

Do not configure the Central Portal URL as a standard Maven `<distributionManagement><repository>` if the chosen workflow is Central Publishing Plugin. The plugin has its own mechanism for submitting bundles to Portal.

### 6.3. Credentials in `settings.xml`

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Variable names are examples; real values must come from a CI secret store or environment secret management mechanism. ID `central` must match `publishingServerId`; ID `company-releases` must match `distributionManagement` if an internal repository is used.

Never commit `settings.xml` containing secrets, never pass tokens via command-line arguments that could be logged, and never grant Central tokens to jobs that only compile/test.

## 7. Checking Profiles and Effective POM Before Releasing

When Maven fails to execute goals as expected, determine whether the profile is active and whether the final plugin configuration is right.

~~~bash
# Show active profiles
mvn help:active-profiles -Prelease

# Export effective POM with release profile
mvn help:effective-pom -Prelease -Doutput=target/release-effective-pom.xml

# View actual Maven and JDK
mvn -version

# Build through verify, without remote upload
mvn clean verify -Prelease
~~~

The effective POM shows configuration after parent inheritance and profile activation. Inspect this file to confirm:

- The `release` profile is actually active.
- Plugin versions are pinned.
- Sources/Javadoc goals are bound to appropriate phases.
- The GPG goal runs at the expected phase.
- Central Publishing Plugin has the right server ID and extensions configured.
- No other property or profile overrides release values.

The effective POM is not necessarily the final consumer-facing POM if the project uses a flatten plugin. Nor is it a place to write secrets. Inspect only necessary metadata/configurations and never print credentials to logs.

### 7.1. Verifying Goals Executed

After `mvn clean verify -Prelease`, inspect logs and `target/`:

~~~text
target/
  order-client-2.1.0.jar
  order-client-2.1.0-sources.jar
  order-client-2.1.0-javadoc.jar
  ... signatures if the signing step succeeded
~~~

Check further:

- Logs show source/javadoc plugins ran at expected phases.
- Tests actually executed and passed.
- Signatures exist for artifacts requiring signing.
- No fatal errors or serious warnings were ignored.
- Final POM has exact GAV and dependencies.

Filenames are examples. Depending on plugins and configuration, outputs may reside in `target/` or another staging directory.

### 7.2. Using `help:describe` When Inspecting Goals

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-source-plugin -Dgoal=jar-no-fork -Ddetail
~~~

This command shows parameters and goal details from the resolved plugin. For Central Publishing Plugin or signing plugins, use the plugin/goal coordinates of the pinned version. Never guess parameters from an old example after a plugin changed versions.

## 8. Reading Logs in Phase Order and Distinguishing Errors

Maven logs normally show plugin goals in execution order. When reviewing a release, cross-check logs against the lifecycle instead of looking only for `BUILD SUCCESS`.

High-level expected example when running `mvn clean verify -Prelease`:

~~~text
maven-clean-plugin:clean
maven-resources-plugin:resources
maven-compiler-plugin:compile
maven-surefire-plugin:test
maven-jar-plugin:jar
maven-source-plugin:jar-no-fork
maven-javadoc-plugin:jar
maven-gpg-plugin:sign
BUILD SUCCESS
~~~

Goal names and detailed ordering may vary by plugin, packaging, and configuration. Confirm that compile/test/package steps completed, sources/Javadoc were attached, and signatures were created before the pipeline proceeds to publish.

When running `mvn clean deploy -Prelease`, logs also show phases after `verify`, including install and deploy or the integrated Central Publishing step.

### 8.1. Failures at Different Phases Indicate Different Issues

| Failure point | Example | Investigation path |
|---|---|---|
| `validate` | POM missing version or invalid model | GAV, parent, properties, and profiles |
| `compile` | Java/API incompatibility | Compiler release, JDK, dependencies |
| `test` | Unit test failure | Regression or test environment |
| `package` | JAR/Sources/Javadoc failed to build | Plugins, source roots, Javadoc |
| `verify` | Signing failed or quality gate failed | Key, passphrase, GPG, test/integration checks |
| `install` | Failed to install artifacts into local repository | Filesystem permissions, coordinates, and plugin |
| `deploy` | 401/403, validation, or upload error | Credentials, server ID, namespace, publisher, Portal status |

Do not assume every `deploy` error is a credential error. Central can reject bundles due to POM, signatures, namespace, or metadata; internal repositories can reject due to an already existing release version or write permissions.

## 9. Step-by-Step Safe Release Workflow

### Step 1: Confirm Source Revision and Version

- Check out the exact reviewed commit/tag.
- Verify GAV and release version.
- Ensure the version has no `SNAPSHOT` or placeholder.
- Confirm Java baseline and dependency graph.
- Inspect the consumer-facing POM.

### Step 2: Ordinary Build and Test

~~~bash
mvn clean verify
~~~

This step verifies the baseline build before requiring publishing tokens. CI can run across the published Java runtime matrix.

### Step 3: Run Release Profile Through `verify`

~~~bash
mvn clean verify -Prelease
~~~

Confirm main artifact, sources, Javadoc, signatures, and metadata. Inspect archive contents and effective POM. This is a good checkpoint to catch issues before sending artifacts to a repository.

### Step 4: Publish via the Selected Target

For a compatible Maven repository:

~~~bash
mvn deploy -Prelease
~~~

For Maven Central, the command also typically runs to phase `deploy`, yet the configured Central Publishing Plugin handles submitting the deployment bundle to Portal. Verify the active plugin, server ID, and auto-publish policy before running on a real release.

### Step 5: Monitor Release Status

A successful upload does not guarantee the release is published. Monitor deployment status in Central Publishing Portal, resolve validation errors, and treat the release as ready only after Portal confirms the corresponding status.

### Step 6: Independent Consumer Testing

- Use a clean local repository.
- Create a Maven consumer outside the publisher reactor.
- Declare the exact GAV.
- Run `mvn dependency:tree` and `mvn clean verify`.
- Check transitive dependencies and fetch sources/Javadoc if needed.
- Record commit/tag, GAV, bundle ID, and results.

## 10. Common Mistakes When Creating Profiles and Checking Phases

### Mistake 1: `release` Profile Not Activated

**Symptom:** Main JAR is built yet Sources/Javadoc or signatures do not appear.

**Cause:** Maven command omitted `-Prelease`, misspelled profile ID, or activation condition failed.

**How to check:** `mvn help:active-profiles -Prelease` and `mvn help:effective-pom -Prelease`.

### Mistake 2: Plugin Present in POM Yet Goal Does Not Run

**Symptom:** Plugin config exists yet logs show no corresponding goal.

**Cause:** Plugin declared without proper execution/goal, execution not bound to a phase, or profile containing the plugin is inactive.

**Remediation:** Check `<executions>`, `<phase>`, `<goals>`, and active profiles. If invoking a goal directly, remember it does not automatically run prior lifecycle phases like invoking a phase does.

### Mistake 3: Signing Artifacts Before Sources/Javadoc Are Created

**Symptom:** Main JAR has a signature yet attached artifacts lack signatures.

**Cause:** Signing goal bound too early or plugin did not process attached artifacts as configured.

**Remediation:** Build/attach Sources and Javadoc at `package`, then sign at `verify`; verify each file and signature in practice.

### Mistake 4: `mvn verify` Succeeds Yet No Release Appears on Remote

**Cause:** `verify` stops at the verify phase, without running install/deploy or sending a bundle.

**Remediation:** Run `mvn deploy -Prelease` after checking profile, plugin, and publish privileges.

### Mistake 5: `mvn deploy` Pushes to Wrong Repository

**Cause:** `distributionManagement`, mirror/server ID, or Central plugin is configured inconsistently.

**Remediation:** Distinguish Maven Deploy Plugin from Central Publishing Plugin; check server IDs and endpoints. Never configure two publishers to process the same release unintentionally.

### Mistake 6: Release Build Accidentally Skips Tests

**Cause:** Pipeline passes `-DskipTests` or `-Dmaven.test.skip=true` to shorten builds.

**Remediation:** Release gates should run tests per policy. `skipTests` skips test execution, while `maven.test.skip` can even skip test compilation; never use these flags to mask failures or ship unverified releases.

### Mistake 7: Release Profile Runs on Every Build

**Cause:** Using `activeByDefault` or overly broad activation conditions.

**Remediation:** Activate release profiles only with explicit commands/conditions; never force developers to hold publishing credentials for ordinary builds.

## 11. Practice Exercise: Reading Commands and Predicting Phases

A project has a `release` profile containing:

- Source Plugin creating Sources JAR at `package`.
- Javadoc Plugin creating Javadoc JAR at `package`.
- GPG Plugin signing artifacts at `verify`.
- Central Publishing Plugin configured to integrate with the deploy lifecycle.

Explain the outcome of each command:

1. `mvn clean package`
2. `mvn clean verify -Prelease`
3. `mvn clean install -Prelease`
4. `mvn clean deploy -Prelease`
5. `mvn help:active-profiles -Prelease`
6. `mvn help:effective-pom -Prelease`

**Hints:**

- Command 1 does not enable the release profile; produces the main artifact and does not implicitly produce sources/Javadoc/signatures.
- Command 2 enables the profile and runs through verify; builds/attaches sources/Javadoc and signs artifacts per config, without installing/deploying.
- Command 3 runs through verify and installs into the local repository; does not send to remote.
- Command 4 runs through install and reaches deploy; Central Publishing Plugin processes the bundle if configured and active properly.
- Command 5 shows which profiles are active.
- Command 6 shows the effective configuration after activating the profile, helping verify plugins and executions.

A good practice exercise is running each command on a test project without production credentials, observing logs, listing `target/` contents, and comparing effective POMs. Only after understanding order and outputs should deploy commands enter release pipelines.

A reliable Maven release workflow requires **intentionally activated release profiles and plugins bound to the right phases**. `package` builds artifacts, `verify` checks and can sign them, `install` places builds into the local repository, and `deploy` ships artifacts to the remote target via the configured publisher. Checking active profiles, effective POMs, phase logs, and independent consumers lets the team know exactly what the pipeline did before publishing a library.
