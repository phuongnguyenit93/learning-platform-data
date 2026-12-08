# Reviewing Changes in Profiles, Reactor, and Install/Deploy Behavior When Upgrading Maven

## 1. Why Can a Maven Upgrade Change Results Without Any Java Code Edits?

Suppose a multi-module project previously built fine with Maven 3.9 and a set of 3.x plugins. After moving the Maven runtime, Maven Wrapper, or plugins to a newer line, the team observes three symptoms:

1. A pipeline passing `-Pci,legacy` previously only warned when profile `legacy` did not exist; the newer Maven fails instead of ignoring it.
2. A reactor resume command no longer selects the same modules as before, or `-pl`, `-am`, `-rf` yields a different module set; a module that once needed `mvn install` to find a sibling dependency can now be resolved within the reactor.
3. JARs/POMs that previously appeared early in `~/.m2/repository` or a remote Maven repository are no longer installed/deployed at the exact moment an external script outside Maven expects.

These are not Java compiler bugs. They belong to the **build model**: active profiles alter the effective POM and subproject set; the reactor schedules ordering and project selection; lifecycle goals `install` and `deploy` produce side effects on repositories.

> **When upgrading Maven, do not just ask "Did it report `BUILD SUCCESS`?"—compare active profiles, the set of built modules, reactor ordering/graph, and when artifacts were installed/deployed.** For release pipelines, a critical requirement is also never publishing any artifact from an inadequately verified build.

This lesson belongs to **Maven Upgrades — Build Tool Maven**. It focuses on the review process from **Maven 3.9.x** to the **Maven 4.0.x line (RC or stable selected by your actual environment)**, and applies equally to Maven 3 upgrades or Maven Install/Deploy Plugin upgrades. Apache's "Starting with Maven 4" guide recommends three steps: prepare on Maven 3.9, test Maven 4 with minimal changes, and only then adopt POM 4.1.0 features. **Do not assume every Maven 4 behavior applies to a project solely because the Maven CLI binary changed**: plugin versions, POM model, profile activation, and invocation flags all play a role.

### Learning Objectives

After this lesson, you will be able to:

- Build a baseline and comparison matrix across Maven/JDK/plugin versions.
- Use `help:active-profiles` and `help:effective-pom` to verify active profiles.
- Understand Maven 4 rejecting unknown profiles and the `-P?optional-id` syntax.
- Identify risks of `activeByDefault`, settings profiles, and property/JDK/OS/file activation.
- Verify module sets when a root POM has a profile adding `<modules>`, and distinguish `<modules>` from `<subprojects>`.
- Use `-pl`, `-am`, `-amd`, `-rf`, and Maven 4 `--resume`/`-r` properly.
- Distinguish `mvn verify`, `mvn install`, and `mvn deploy`, avoiding `install` just to make a reactor build.
- Understand `installAtEnd` and `deployAtEnd`: differences between 3.x plugins and Maven 4-compatible plugins, plus the non-atomic limits of deploy.
- Recognize why prematurely installed/deployed JARs/POMs skew CI, caching, and partial releases.
- Run a multi-module **Java 17/JUnit 5** Maven lab containing a profile that changes output and a profile that changes the module set.
- Safely verify deploy behavior using a local `file://` mock repository, **without production credentials**.
- Write an evidence-based migration and rollback checklist instead of guessing.

## 2. Distinguish Four Types of "Upgrades"

### 2.1. Maven Runtime

For example, using Maven Wrapper or an external binary to move from Maven 3.9.x to Maven 4.0.x. A new Maven runtime can alter:
- model validation, errors/warnings;
- profile CLI semantics;
- reactor graph and resume behavior;
- default lifecycle bindings and scheduling;
- exposed root directory properties;
- Maven Resolver version/transport defaults.

**Maven 4 requires JDK 17 to run**, per the migration guide. Maven 3.9 can also run on Java 17, so prepare your environment by moving the JDK to 17 while still on Maven 3.

### 2.2. Plugin Versions

Maven Install Plugin 3.x vs 4.x and Deploy Plugin 3.x vs 4.x are **different plugin versions**, even under the same `mvn install`/`mvn deploy` commands. Many parameters are defined in the plugin descriptor with version-specific defaults.

Examples documented by Apache:
- **Install Plugin 3.2.0:** `installAtEnd` defaults to `false`.
- **Deploy Plugin 3.2.0:** `deployAtEnd` defaults to `false`.
- **Maven 4 migration targeting Maven 4-compatible plugin versions:** both defaults shift toward `true`.

Therefore, **do not claim every invocation under Maven 4 has `true` by default** if the project still pins 3.x plugins or overrides the config. Verify the actual goal descriptor, plugin version, and effective parameters of the **real command**.

### 2.3. POM Model 4.0.0 vs 4.1.0

Maven 4 still builds many projects using `<modelVersion>4.0.0</modelVersion>`. POM model 4.1.0 offers new capabilities such as `root="true"`, `<subprojects>`, optional profile declarations, BOM packaging, and model/version improvements.

**Safe migration:** keep model 4.0.0 during the Maven 3/Maven 4 compatibility phase, resolve warnings, and test CI before switching to 4.1.0 once Maven 3 support is retired. Switching to POM 4.1.0 prematurely prevents Maven 3 from processing the project.

### 2.4. Settings, Wrapper, and Environment

A new Maven installation might inadvertently:
- read a different `settings.xml`;
- use a different local repository;
- change `JAVA_HOME` or Toolchains;
- change mirrors/proxies or credentials;
- execute on a different runner/Linux/Windows image;
- pull different plugin versions from a newer Super POM.

**Do not blame Maven Core for every difference when evidence shows CI runtime/settings or plugin versions changed at the same time.**

## 3. Baseline: Collect Evidence Before Editing POMs

### 3.1. Test Matrix

A migration table can start like this:

| Case | Maven | JDK | POM Model | Install/Deploy Plugins | Purpose |
| --- | --- | --- | --- | --- | --- |
| A — baseline | Verified Maven 3.9.x | 17 | 4.0.0 | Pinned 3.x | Measure existing behavior |
| B — compatibility | Chosen Maven 4 | 17 | 4.0.0 | Keep compatible 3.x plugins | Isolate Core changes |
| C — plugin migration | Chosen Maven 4 | 17 | 4.0.0 | Suitable 4.x plugin versions | Isolate plugin default changes |
| D — POM modernization | Chosen Maven 4 | 17+ | 4.1.0 | Verified plugins | Trial new features |

Do not make all four changes in a single commit. When Case B fails, separating versions pinpoints Maven Core/profile/reactor issues. If Case B passes while Case C fails, focus on plugin compatibility/defaults.

### 3.2. Record Exact Versions

```bash
mvn -version
java -version
```

If using Maven Wrapper:

```bash
./mvnw -version
```

On Windows:

```powershell
.\mvnw.cmd -version
```

`mvn -version` and `./mvnw -version` can differ; **CI must run the exact binary/Wrapper declared in the matrix**. Record version, Java home, OS, locale/encoding, runner image, and Maven distribution checksums when policy requires.

### 3.3. Inspect Active Profiles

Using Maven Help Plugin:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:active-profiles
mvn -B -ntp -Pci-strict org.apache.maven.plugins:maven-help-plugin:3.5.1:active-profiles
```

This reports active profiles per project in the reactor. Do not assume reading the root POM suffices: a child may define its own profiles or activate settings profiles differently.

Inspect effective POM with a profile:

```bash
mvn -B -ntp -Pci-strict -pl :app \
  org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom \
  -Doutput=target/effective-app.xml
```

`\` at the end of a line is **POSIX shell** line continuation; in PowerShell, write on a single line or use PowerShell's backtick continuation. `target/effective-app.xml` is a local analysis file. With multiple modules, remember each module has its own effective POM; compare XML after profiles/inheritance rather than comparing raw POMs.

### 3.4. Artifacts and Facts to Preserve

In the baseline record or CI artifacts:
- `mvn -version` and profile list;
- reactor project order/total module count;
- checksums/names of main and attached JARs/POMs;
- compilation/test counts and skipped test status;
- Install/Deploy plugin versions;
- local repository path and newly installed contents;
- remote repository target (use a sandbox when testing);
- command flags (`-P`, `-pl`, `-am`, `-rf`, `-T`);
- warnings from model validation and plugin executions.

When rolling back, you need to know whether a change came from the Maven binary, plugin version, settings, POM model, or dependency source. Never store deploy tokens/SSH secrets in logs.

## 4. Profile Activation During Maven Upgrades

### 4.1. Profile Sources

Maven reads profiles from:
- project or parent `pom.xml`;
- user settings `~/.m2/settings.xml`;
- global Maven settings inside the installed Maven distribution.

Profiles can be activated via `-P`, `<activeProfiles>` in settings, `activeByDefault`, or JDK/OS/property/file conditions.

**Profiles are not inherited verbatim as objects:** Maven Model Builder processes active profiles early, and **only resulting effects** like properties/plugins are inherited into child POMs. Implicit activation of a profile is evaluated in the context of the POM declaring it, not simply by matching profile names across modules.

### 4.2. Maven 4 Rejects Non-Existent Profiles

This is a frequent breaking change in CI scripts. Example:

```bash
mvn -B -ntp -Pci-strict,legacy verify
```

If the project/repo has no `legacy` profile:
- Maven 3 typically warns and continues with the profiles found.
- Maven 4 **rejects** activating/deactivating unresolvable profiles and fails the build.

If a profile is genuinely **optional** in an execution environment, Maven 4 offers:

```bash
mvn -B -ntp '-Pci-strict,?legacy' verify
```

The `?` prefix marks **only that profile name** as optional. Do not assume this Maven 4 syntax works identically in Maven 3; handle conditionals separately in a CI matrix if Maven 3 support continues.

**Recommendation:** never attach `?` to mandatory profiles like `release-sign` or `security-check` just to keep builds green. Missing a critical profile must fail. The optional marker fits optional environment helper profiles, never disabling security gates.

### 4.3. `activeByDefault` Can Deactivate Unexpectedly

```xml
<profiles>
    <profile>
        <id>development-defaults</id>
        <activation>
            <activeByDefault>true</activeByDefault>
        </activation>
        <properties>
            <demo.mode>base</demo.mode>
        </properties>
    </profile>
</profiles>
```

When another profile **in the same POM** is activated, `activeByDefault` profiles typically deactivate. Thus a new command adding `-Pci-strict` can cause default values to vanish if the project placed baseline settings inside `activeByDefault`.

Safer approach:
- Put baseline values needed by every build in `<properties>` outside profiles.
- Override inside profiles only what genuinely differs.
- Use `help:active-profiles` and `help:effective-pom` to compare before/after upgrades.
- Never treat `activeByDefault` as "permanently enabled".

### 4.4. Settings Profiles and CI

A settings fragment:

```xml
<settings>
    <activeProfiles>
        <activeProfile>corporate-mirror</activeProfile>
    </activeProfiles>
</settings>
```

can make repository/mirror/credential behavior differ between developer machines and CI. **This is only an illustrative fragment**, not a complete settings file and contains no secrets.

When auditing config:
- Record the exact settings file used (`-s ci-settings.xml` if passed).
- Confirm profile IDs/activation.
- Inspect repository/mirror IDs, local repository, and `pluginRepositories`.
- Do not infer from a property set in a settings profile that a project POM profile with the same ID was activated as you assumed.

### 4.5. Property, OS, JDK, and File Activation

A profile can use:

```xml
<activation>
    <property>
        <name>enable.audit</name>
        <value>true</value>
    </property>
</activation>
```

and be activated via:

```bash
mvn -Denable.audit=true verify
```

When upgrading JVM/OS/CI, `<jdk>` or `<os>` profile activations can flip without any POM edits. Similarly, file-existence conditions depend on the working directory/filesystem.

Maven 4 POM model 4.1.0 also introduces new `<condition>` activation expressions; **do not copy them into a 4.0.0 POM needing Maven 3 compatibility**. Check target version docs and run a matrix to verify new profile conditions do not trigger in the wrong environment.

### 4.6. Profile Ordering and Property Conflicts

When multiple active profiles in the same POM define the same property, declaration order can decide the resulting value under Maven Model Builder rules. Never build sensitive business logic on property collisions across profiles.

To minimize risk:
- Assign clear ownership to each important property.
- Use distinct profile IDs with clear purposes across environments.
- Pass explicit `-P` flags in CI.
- Compare each module's effective POM rather than guessing from CLI flag order.
- Use Enforcer or validate effective properties in CI before publishing.

## 5. Reactor: A Maven Upgrade Can Change the Built Module Set

### 5.1. What Is the Reactor?

The Reactor collects subprojects/modules, determines execution order, and runs lifecycles across selected projects. It evaluates instantiated relationships such as:
- project dependencies from one module to another;
- parent relationships;
- plugin/module relationships;
- build extensions;
- declared `<modules>` order when no other constraints apply.

`dependencyManagement` alone does not create a reactor dependency edge; for project B to build after A because B uses A, B's POM must declare a real dependency on A.

### 5.2. Separate Two Operations

**Collect/discover:** Maven determines which modules exist and belong to the reactor.

**Select:** Maven decides which modules run for a given CLI invocation based on current directory, `-f`, `-pl`, `-am`, `-amd`, `-rf`, and profile modules.

A profile adding a module at root changes **collection**; `-pl :app` then changes **selection**. If a new pipeline introduces or drops a profile, it may omit modules even though both Maven versions report `BUILD SUCCESS`.

### 5.3. Important Reactor Flags

| Flag | Purpose | Upgrade Risk |
| --- | --- | --- |
| `-pl :app` | Select project by `artifactId` | May select only `app`, missing upstream artifacts |
| `-pl :app -am` | Select `app` and upstream reactor dependencies | Generally safer than building one module in isolation |
| `-pl :api -amd` | Select `api` and downstream dependents | Good for checking API change ripple into `app` |
| `-rf :app` | Resume from `app` in reactor order | Maven 3 may lack uninstalled upstream artifacts |
| `--resume` / `-r` (Maven 4) | Resume previous failed reactor state | Do not assume present on Maven 3 |
| `-N` | Non-recursive; selected project only | Does not verify the full multi-module build |
| `-ff` | Fail fast, stop at first failure | Easy to measure, hides independent failures |
| `-fae` | Fail at end, build modules independent of failure | Never use as a publish condition |
| `-fn` | Fail never, can return exit code 0 despite failures | Strictly forbidden for release gates |

Test CLI commands from **root** with explicit `-pl` selectors. Never compare wall-clock time alone if one version actually built fewer modules.

### 5.4. Maven 4 Improves Resume

Maven 3 has a well-known limitation: after `app` fails, the suggested `-rf :app` can fail immediately because an upstream dependency (`api`) was built earlier without `install`, and resuming skips rebuilding `api`. Maven 4 improves `--also-make`/resume handling in many cases and adds `--resume` (`-r`), aware of previously succeeded subprojects when resuming.

However:
- `-rf :app` still means **resume from a reactor point** and can omit upstream modules depending on selection.
- Maven 4 resume relies on valid build state; it does not replace verifying source/inputs in a fresh CI container.
- A safe Maven 3 workaround is typically `mvn -pl :app -am verify` instead of installing all upstream artifacts into the global local repo.
- `-rf` and `-r` **are not always equivalent**; do not blindly string-replace in CI scripts without integration tests.

### 5.5. Maven 4 Root/Subprojects and Model 4.1.0

In Maven 3/POM model 4.0.0:

```xml
<modules>
    <module>api</module>
    <module>app</module>
</modules>
```

In Maven 4 POM model 4.1.0, the syntax is:

```xml
<subprojects>
    <subproject>api</subproject>
    <subproject>app</subproject>
</subprojects>
```

**These are two fragments from two different model versions**; do not swap them automatically in a Maven 3-compatible lab. Maven 4 still supports `<modules>`, though it is marked deprecated in model 4.1.0 and may be removed in the future.

Root directory can be marked by `.mvn` or `root="true"` (in POM model 4.1.0). Maven 4 also improves subproject detection when invoked from a subdirectory and behaves differently regarding module auto-discovery for certain POM 4.1.0 layouts. Check the **actual** reactor summary rather than inferring from the directory tree.

### 5.6. Concurrent Builder

Maven 4 introduces a tree-shaped lifecycle representation with finer-grained phase scheduling, plus an opt-in concurrent builder (e.g., `-b concurrent` per docs). Do not assume every Maven 4 build runs concurrently by default in all scenarios.

When testing this builder:
- verify multi-module ordering and plugin thread safety;
- avoid shared output directories;
- compare test reports, attached artifacts, and install/deploy side effects;
- isolate it from profile and default experiments.

If a pipeline yields different results under the concurrent builder, investigate plugin races/shared state rather than blaming a Maven 4 bug.

## 6. `install` and `deploy`: How Do They Differ from `verify`?

### 6.1. Three Commands, Three Scopes of Impact

| Command | Primary Effect | Side Effects |
| --- | --- | --- |
| `mvn clean verify` | Compile/test/package and verify lifecycle | Creates `target`, does not install/publish by default |
| `mvn clean install` | Verify then install project artifacts into **local Maven repository** | Modifies `~/.m2/repository` (or configured repo) |
| `mvn clean deploy` | Verify, install, and deploy per active lifecycle/bindings | Can upload remote artifacts and update metadata |

In Maven 3's default lifecycle, `deploy` follows `install`. Maven 4 uses a lifecycle tree supporting ways to perform deploy without traditional sequential install, yet **compatibility defaults** aim to preserve compatibility for Maven 3 projects.

Therefore, audits must **observe the actual plugin goals executed**, rather than assuming "Maven 4 deploy never runs install". For routine builds, Apache Maven recommends **`mvn verify` over `mvn clean install`**: the reactor resolves sibling dependencies directly, avoiding unnecessary writes to the local repository.

### 6.2. `installAtEnd` and `deployAtEnd`

**`installAtEnd`** belongs to Maven Install Plugin; **`deployAtEnd`** belongs to Maven Deploy Plugin.

Both flags answer the same question: "Apply repository side effects immediately as each module reaches that lifecycle phase, or defer until the end of the batch?"

- When `installAtEnd=false`, each project can be installed into the local repository during its own install phase. If a later module fails, earlier modules are already installed.
- When `installAtEnd=true`, install requests are deferred, reducing the chance of leaving artifacts from an incomplete reactor build in the local repo.
- When `deployAtEnd=false`, each project can upload early; a later failure leaves a partial release remotely.
- When `deployAtEnd=true`, deploy requests are queued and sent once participating deploy executions reach the batch point, reducing partial publishes prior to earlier module failures.

### 6.3. Default Matrix to Verify

| Environment / Plugin | `installAtEnd` | `deployAtEnd` | Meaning |
| --- | --- | --- | --- |
| Maven Install Plugin 3.2.0 & Deploy Plugin 3.2.0 | `false` default | `false` default | Per-module side effects unless overridden |
| Newer Maven 4 / plugin line per migration guide | `true` default | `true` default | Deferred by default |
| POM/CLI explicitly sets `true`/`false` | Per effective config | Per effective config | Explicit policy can override default |

**Key point:** defaults are tied to the **executed plugin implementation and version**. Maven Core can also supply updated default bindings for matching major plugins. Do not compare Maven 3 and Maven 4 while inadvertently running two different plugin versions without recording them.

### 6.4. Deferred Deploy Is Not an Atomic Transaction

**`deployAtEnd=true` does not guarantee all-or-nothing.** Per Deploy Plugin documentation:
- A batch targeting multiple repositories may still deploy sequentially; a mid-batch failure leaves earlier uploaded artifacts behind.
- Some modules without a deploy execution bound may run after the batch flush and still fail.
- A module configured with `deployAtEnd=false` can upload early and cannot be "retracted" by deferring other modules.
- Registries enforce immutable release policies; a partial upload may be impossible to roll back or redeploy under the same version.

**Serious releases need staging/promotion, repository policies, idempotency, and a manual recovery runbook.** Never report "atomic deploy" merely because Maven has an at-end flag.

### 6.5. Local Install Pollution

`mvn install` places artifacts in the local Maven repository. In CI/dev:
- a run failing later can leave installed artifacts from earlier modules behind;
- subsequent builds can resolve them even when current source or branch differs;
- a Maven 3 resume test can "accidentally succeed" thanks to stale local repo artifacts, hiding missing dependency build edges.

To audit:
- use isolated local repos when needed;
- check timestamps when paths appear;
- do not wipe global `~/.m2` just to get a clean environment;
- use `mvn verify` for regular CI;
- use `install` only when artifacts must be consumed outside the reactor or to test publish steps.

## 7. Java 17/JUnit 5 Lab: Real Profiles and Reactor

The lab contains a parent aggregator, an `api` library, an `app` application depending on `api`, and a `report` module present only when profile `with-report` is enabled. Profile `ci-strict` alters a property filtered into a resource. As a result:
- `ci-strict` changes **Java output**;
- `with-report` changes the **module set**;
- `-pl/-am/-amd` changes the **executed module subset**;
- `installAtEnd/deployAtEnd` can be tested safely in a sandbox repository.

### 7.1. Directory Tree

```text
maven-upgrade-review-lab/
├── pom.xml
├── api/
│   ├── pom.xml
│   └── src/main/java/dev/example/upgrade/ApiMarker.java
├── app/
│   ├── pom.xml
│   ├── src/main/java/dev/example/upgrade/AppMain.java
│   ├── src/main/resources/review.properties
│   └── src/test/java/dev/example/upgrade/AppMainTest.java
└── report/
    └── pom.xml
```

This layout uses **POM model 4.0.0** for testing on both Maven 3 and Maven 4. Do not convert to `<subprojects>` while still running Maven 3.

### 7.2. Complete Root `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>maven-upgrade-review-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>
    <name>Maven Upgrade Review Lab</name>

    <modules>
        <module>api</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.mode>base</demo.mode>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-install-plugin</artifactId>
                    <version>3.2.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-deploy-plugin</artifactId>
                    <version>3.2.0</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>

    <profiles>
        <profile>
            <id>ci-strict</id>
            <properties>
                <demo.mode>strict</demo.mode>
            </properties>
        </profile>
        <profile>
            <id>with-report</id>
            <modules>
                <module>report</module>
            </modules>
        </profile>
    </profiles>
</project>
```

Deliberate design choices:
- Root uses `pom` packaging, serving as both aggregator and parent.
- `api` and `app` are always present; `report` is collected only when `with-report` is active.
- `ci-strict` does **not** add modules; it switches `demo.mode` from `base` to `strict`.
- The base value lives in `<properties>` **outside** profiles, so it will not disappear due to `activeByDefault`.
- Compiler/Resources/Surefire/JAR versions are pinned, reducing Super POM variance across Maven versions.
- Install/Deploy Plugins **3.2.0** are pinned: in the lab, both at-end flags default to `false` per 3.x docs unless explicitly passed/configured.
- Uses `pluginManagement` to govern default lifecycle plugin versions; it does not bind arbitrary extra goals.
- No `distributionManagement` pointing to production. Deploy experiments use `altDeploymentRepository` pointing to a local folder.
- `1.0.0-SNAPSHOT` is a lab version; never use it as a real immutable release example.

### 7.3. Complete `api/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-upgrade-review-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>api</artifactId>
    <packaging>jar</packaging>
</project>
```

`api` has no external dependencies. It builds before `app` because `app` declares a dependency on `api`, not merely because `api` appears first in `<modules>`.

### 7.4. `api/src/main/java/dev/example/upgrade/ApiMarker.java`

```java
package dev.example.upgrade;

public final class ApiMarker {

    private ApiMarker() {
    }

    public static int value() {
        return 42;
    }
}
```

Valid Java 17 class creating a real dependency edge in the reactor. No network, randomness, or non-JDK dependencies.

### 7.5. Complete `app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-upgrade-review-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>api</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>
    </build>
</project>
```

`app` depends on `api` at the same GAV version, creating a real reactor edge. JUnit is test scope only. Resource filtering is enabled so `review.properties` resolves `demo.mode`, demonstrating profile activation altering output.

### 7.6. `app/src/main/resources/review.properties`

```properties
demo.mode=${demo.mode}
```

Maven Resources Plugin filters this property during `process-resources`. Do not use `System.getenv()` to read the mode: the goal is testing profiles/effective POM, not environment variables. When the profile is inactive, the resource contains `demo.mode=base`; when active, `demo.mode=strict`.

### 7.7. `app/src/main/java/dev/example/upgrade/AppMain.java`

```java
package dev.example.upgrade;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class AppMain {

    private AppMain() {
    }

    public static String mode() {
        try (InputStream input =
                     AppMain.class.getClassLoader()
                             .getResourceAsStream("review.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing review.properties");
            }
            Properties properties = new Properties();
            properties.load(
                    new InputStreamReader(input, StandardCharsets.UTF_8));

            String mode = properties.getProperty("demo.mode");
            if (mode == null || mode.isBlank()) {
                throw new IllegalStateException(
                        "Missing demo.mode");
            }
            return mode.strip();
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }
    }

    public static String message() {
        return "value=" + ApiMarker.value() + ";mode=" + mode();
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Depends only on Java 17 and `ApiMarker`. The resource is loaded from the classpath; if filtering/config breaks, the method sees a different/missing value. `Properties.load(Reader)` with UTF-8 handles Unicode cleanly.

### 7.8. `app/src/test/java/dev/example/upgrade/AppMainTest.java`

```java
package dev.example.upgrade;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class AppMainTest {

    @Test
    void apiValueStaysStable() {
        assertEquals(42, ApiMarker.value());
    }

    @Test
    void recognizedModeFromResource() {
        assertTrue(Set.of("base", "strict").contains(AppMain.mode()));
    }

    @Test
    void messageCombinesApiAndProfile() {
        assertEquals(
                "value=42;mode=" + AppMain.mode(),
                AppMain.message());
    }
}
```

Three tests ensure a stable API, a resource filtered into a recognized mode, and the application combining them properly. Accepting both `base` and `strict` is **intentional** because the exercise toggles profiles to compare outputs. In production CI, assert the exact mode expected by release policy so an unintended profile cannot slip through.

### 7.9. Complete `report/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.example</groupId>
        <artifactId>maven-upgrade-review-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>report</artifactId>
    <packaging>pom</packaging>
</project>
```

`report` declares no Java sources or tests. Its purpose is demonstrating that a profile can change the project set collected by the reactor. This module still has a POM artifact, so full-reactor `install`/`deploy` affects it; never assume a "codeless" module is "not published".

## 8. Running the Lab and Verifying Stdout

### 8.1. Build Without Profiles, Without Install

From root `maven-upgrade-review-lab`:

```bash
mvn -version
mvn -B -ntp clean verify
```

Maven is expected to build `root`, `api`, and `app`. Inside `app`, Surefire runs 3 tests:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a **log summary**, not full console output. Root and `api` have no JUnit tests, so do not multiply 3 across every module.

On Linux/macOS, run:

```bash
java -cp "api/target/classes:app/target/classes" dev.example.upgrade.AppMain
```

**Exact stdout:**

```text
value=42;mode=base
```

On Windows PowerShell/CMD, the classpath separator is a semicolon:

```powershell
java -cp "api/target/classes;app/target/classes" dev.example.upgrade.AppMain
```

Stdout remains `value=42;mode=base`.

### 8.2. Enable Profile `ci-strict`

```bash
mvn -B -ntp -Pci-strict clean verify
```

After building, the same `java -cp` command for your OS prints:

```text
value=42;mode=strict
```

When disabling the profile and rerunning `clean verify`, output returns to `base`. This proves **profile activation alters artifact/resource output**, even though no Java source file changed.

If output does not change:
- check `help:active-profiles` and effective POM;
- check `app/target/classes/review.properties`;
- ensure `app` uses the right parent POM;
- verify `java` runs against freshly built `target/classes`, not a stale JAR in `~/.m2`;
- check whether CI settings have another profile overriding the property.

### 8.3. Enable Profile `with-report`

```bash
mvn -B -ntp -Pwith-report clean verify
```

The Maven Reactor Summary must now include project `report` (`pom` packaging) alongside root/`api`/`app`. The project count in the summary increases **by one**, even though `report` compiles no Java.

Without the profile, `report` **is not in root's active `<modules>` set**. Do not confuse the `report/` directory existing on disk with Maven building it by default in POM model 4.0.0.

### 8.4. Enable Both Profiles Simultaneously

```bash
mvn -B -ntp -Pci-strict,with-report clean verify
```

Expectations:
- Module set includes root, `api`, `app`, and `report`.
- Application output is `value=42;mode=strict`.
- `app` runs all 3 tests.
- No local install or remote deploy occurs because only `verify` ran.

This is a vital test: **each profile can affect a different part of the build model**, and profile interactions must be tested rather than testing one flag in isolation.

## 9. Testing Module Selection with Reactor Flags

### 9.1. Only `app`, While Still Building Upstream

```bash
mvn -B -ntp -pl :app -am clean verify
```

At root, `-pl :app` selects `app` by `artifactId`; `-am` pulls required reactor dependencies, specifically `api`. Parent/aggregator projects are included per the real reactor graph. This is far safer than building `app` alone and relying on an old `api` JAR in the local repo.

### 9.2. API Changed: Test Downstream `app`

```bash
mvn -B -ntp -pl :api -amd verify
```

`-amd` selects `api` and reactor projects depending on it, so `app` is included. In a large codebase, this verifies the impact of an API change without building unrelated modules.

### 9.3. Resume in Maven 3

After a failure in `app`:

```bash
mvn -B -ntp -rf :app verify
```

can fail because `api` was not installed and is absent from the resumed reactor selection; in the previous build `api` passed, yet `verify` did not write its JAR to the local repository. Do not "fix" this immediately with `mvn install` across all modules; instead use:

```bash
mvn -B -ntp -pl :app -am verify
```

This keeps upstream modules in the same reactor, avoiding reliance on stale local artifacts.

### 9.4. Resume in Maven 4

Maven 4 adds:

```bash
mvn -B -ntp --resume verify
```

or:

```bash
mvn -B -ntp -r verify
```

in the context of **a previously failed reactor with saved state**. This illustrates Maven 4 CLI, **not the first command to run in a fresh checkout without a failed build**. Behavior can vary by builder and Maven version; test in your target environment.

**Do not equate `-r` with `-rf`**. `--resume-from :app` pins a specific starting module, whereas `--resume` uses saved prior failure state.

### 9.5. Non-Recursive Does Not Verify the Whole Reactor

```bash
mvn -B -ntp -N validate
```

checks only the root project in non-recursive mode. Using this as a migration gate leaves Java modules, test resources, active profile modules, and full-reactor install/deploy behavior untested.

## 10. Testing `installAtEnd` with Isolated Repositories

### 10.1. Why Isolate the Local Repository?

`mvn install` writes artifacts to the local repo. To compare `installAtEnd=false` vs `true` without polluting user `~/.m2/repository`, use dedicated local repositories inside the lab folder. They will download dependencies/plugins fresh, so network access is required on the first run.

Linux/macOS, from root:

```bash
mvn -B -ntp -Dmaven.repo.local=./.m2-install-immediate \
  -DinstallAtEnd=false clean install
```

Then:

```bash
mvn -B -ntp -Dmaven.repo.local=./.m2-install-deferred \
  -DinstallAtEnd=true clean install
```

Both runs are expected to report **BUILD SUCCESS** because the lab project has no errors and Install Plugin 3.2.0 supports `installAtEnd`. Artifacts appear under the Maven repository layout:

```text
.m2-install-deferred/dev/example/maven-upgrade-review-lab/1.0.0-SNAPSHOT/...
.m2-install-deferred/dev/example/api/1.0.0-SNAPSHOT/...
.m2-install-deferred/dev/example/app/1.0.0-SNAPSHOT/...
```

Exact snapshot filenames/metadata depend on Maven plugin/version. Verify the presence of POM/JAR artifacts **without hardcoding timestamped snapshot filenames**.

### 10.2. Create a Controlled Test Failure in Sandbox

To observe the difference when `app` fails:
1. On a **copy of the demo** (never on a real project), temporarily edit `AppMainTest.apiValueStaysStable()` to `assertEquals(41, ApiMarker.value())`. This is an intentional test failure.
2. Use **two isolated local repositories containing no demo artifacts yet**.
3. Run `mvn ... -DinstallAtEnd=false clean install` and record which artifacts were installed before the `app` test failed.
4. Run `mvn ... -DinstallAtEnd=true clean install` using the other local repo.
5. Inspect `dev/example` inside each repo to see which modules have artifacts.
6. Revert the assertion to **42**, run `verify`, and confirm the build is green.

**Expected logic:**
- Immediate install may already install `parent`/`api` before `app` fails, even though the reactor build failed.
- Deferred install reduces partial artifacts prior to failure, because install requests wait until the end flush point.
- Report only what logs and repository state **actually** show; differences can depend on plugin version, execution bindings, and module ordering.

Do not treat `installAtEnd=true` as a database transaction. It controls when Maven Install Plugin writes local artifacts, not rolling back external build side effects.

### 10.3. Windows PowerShell

Write as a single-line command (avoiding Bash backslash continuation):

```powershell
mvn -B -ntp "-Dmaven.repo.local=./.m2-install-deferred" "-DinstallAtEnd=true" clean install
```

Inspect the repository inside the project:

```powershell
Get-ChildItem -Path .m2-install-deferred/dev/example -Recurse -File
```

Never run `Remove-Item -Recurse` on `$HOME/.m2` to reset the environment; using a clearly named demo directory suffices.

## 11. Safely Testing `deployAtEnd` with a `file://` Repository

### 11.1. Never Use a Real Registry to Test Failures

An unsandboxed `mvn deploy` can publish real artifacts, cause version conflicts, or leave a partial release. In this lesson, use only a local `file://` repository. **Never configure secrets or production `distributionManagement` in a lab project.**

Maven Deploy Plugin 3.2.0 supports `altDeploymentRepository` with the format:

```text
repositoryId::repositoryUrl
```

Do not use the historical 2.x format `id::layout::url`; Deploy Plugin 3.x uses `id::url`.

### 11.2. Linux/macOS — Preview Repository

From lab root, create a non-production directory:

```bash
mkdir -p /tmp/maven-upgrade-preview-repo
mvn -B -ntp -DaltDeploymentRepository=preview::file:///tmp/maven-upgrade-preview-repo \
  -DdeployAtEnd=true clean deploy
```

This is a **local demo** using the Maven Deploy Plugin pinned in the root POM. It creates POM/JAR/snapshot metadata under the preview folder without uploading to the Internet. `file:///tmp/...` is an absolute Unix URI; never copy this URL verbatim to Windows or production.

After building:

```bash
find /tmp/maven-upgrade-preview-repo -type f
```

Expect artifacts under `dev/example` for modules participating in the reactor. Because the version is `SNAPSHOT`, Deploy Plugin may write timestamped snapshot metadata. **Do not hardcode exact filenames when Maven/metadata varies.**

### 11.3. Windows PowerShell — Preview Repository

Create a writable directory first:

```powershell
New-Item -ItemType Directory -Force -Path "C:\Temp\maven-upgrade-preview-repo"
mvn -B -ntp '-DaltDeploymentRepository=preview::file:///C:/Temp/maven-upgrade-preview-repo' '-DdeployAtEnd=true' clean deploy
```

The URI uses forward slashes `/` and drive `C:`. Do not include unencoded spaces in the URL. Afterward:

```powershell
Get-ChildItem -Path "C:\Temp\maven-upgrade-preview-repo" -Recurse -File
```

If `file://` transport is unsupported due to runtime/custom extensions/permissions, treat that as a sandbox transport issue—**never switch to production Nexus/Maven Central as a workaround**.

### 11.4. Comparing `false` vs `true` in Sandbox

To compare semantics on Maven 3/plugin 3.x:

```bash
mvn -B -ntp -DaltDeploymentRepository=preview::file:///tmp/maven-upgrade-immediate \
  -DdeployAtEnd=false clean deploy
```

and a separate run targeting another directory:

```bash
mvn -B -ntp -DaltDeploymentRepository=preview::file:///tmp/maven-upgrade-deferred \
  -DdeployAtEnd=true clean deploy
```

When both succeed, final artifacts may look similar. **The primary difference is upload timing when a later module fails.** To observe this, introduce an intentional JUnit failure as in Section 10.2 on a **demo copy** and compare folder contents/logs; then restore the code and run `verify`.

### 11.5. Remember the Limits of `at-end`

Even with `deployAtEnd=true`, if a remote batch fails mid-upload, partial artifacts can remain. For production registries:
- check staging/close/release state;
- verify which GAVs already exist;
- never auto-retry an immutable release GAV;
- have a process to publish a new version or roll back staging promotion per repository policy;
- store build provenance and approved tags.

**Deferred deploy reduces partial publication risk prior to reactor errors; it does not make deployment an atomic transaction.**

## 12. Maven 4: Related Changes Not to Combine Arbitrarily

### 12.1. Model Configuration Strictly Validated by Maven 4

Maven 3.9 may log warnings on duplicate plugin declarations. Maven 4 can fail on invalid configs such as declaring a plugin with the same `groupId:artifactId` twice.

Before upgrading:
- clear Maven 3 warnings;
- pin plugin versions;
- compare effective POMs;
- enable `--fail-on-severity WARN` in Maven 4 only when ready to turn warnings into failures.

### 12.2. Directory Properties Changed

The migration guide notes legacy properties such as `executionRootDirectory` and `multiModuleProjectDirectory` are deprecated or removed. Maven 4 provides public properties `project.rootDirectory`, `session.topDirectory`, and `session.rootDirectory`.

When scripts/plugins/profiles reference root paths:
- locate exact usages of old properties;
- verify how the new Maven detects root (`.mvn` or appropriate `root` attribute);
- do not replace text in a model 4.0.0 POM with Maven 4-only properties while Maven 3 builds remain required;
- test from both root and subdirectories;
- test `-f` and CI working directories.

### 12.3. `pre-`/`post-` Lifecycle Phases Changed

Maven 4 introduces `before:integration-test` and `after:integration-test` replacing traditional `pre-integration-test`/`post-integration-test` names, with aliases/deprecations varying by version.

If the project binds starting/stopping test databases/containers to pre/post phases:
- read lifecycle migration docs;
- verify Failsafe/integration-test ordering;
- do not rename phases prematurely while Maven 3 support remains;
- maintain tests proving service setup/teardown executes in exact order;
- never let deployment begin before integration tests/after-phase checks complete.

### 12.4. Super POM/Default Plugin Versions

Maven 4 changes Super POM and default plugin bindings. Projects not pinning plugin versions may run different compiler/resources/install/deploy implementations when the operator only intended to swap the Maven binary.

Inspect:
- `mvn help:effective-pom`;
- `mvn help:describe -Dplugin=... -Dgoal=... -Ddetail`;
- build logs and reactor summary.

Pinning plugin versions isolates Core behavior from plugin behavior. **Do not upgrade every plugin to 4.x while Maven 3 compatibility is still needed**: some 4.x plugins require Maven 4.

### 12.5. Maven 4 Model 4.1.0 Is Not the First Step

Features like the `root` attribute, `<subprojects>`, automatic versioning, and optional profile declarations belong in the modernization phase, **after** compatibility builds succeed. If enabling 4.1.0:
- create a separate migration branch;
- stop invoking Maven 3 on the source POM;
- verify published Consumer POMs remain compatible with Maven 3 consumers per Maven 4's mechanism;
- audit auto-discovery: did extra subprojects appear?
- check root detection from subfolders;
- compare dependencies, BOM/parent coordinates, and reactor output.

## 13. Reviewing CI/CD and Release Workflows

### 13.1. PR Pipelines Should Not Install/Deploy

A PR verifying unreviewed code should run:

```bash
mvn -B -ntp clean verify
```

with `-P`/`-pl` matching the project matrix. Never grant Maven remote deploy tokens to PRs, and never use `-DskipTests` as a default gate. Security-related profiles must actually exist; Maven 4's unknown-profile failure catches typos, though it does not replace security checks.

### 13.2. Separate Release Pipelines from Verification

A sound sequence:
1. Check out an approved protected tag/commit.
2. Use verified Maven Wrapper/JDK/plugin versions.
3. Confirm active profiles and reactor module list match the release baseline.
4. Run full unit/integration tests (`verify` or equivalent quality gates).
5. Verify parent/child versions and artifact metadata.
6. Select publish mode per **approved plugin version and at-end policy**.
7. Use a staging repository or registry supporting validation/promotion.
8. Publish only with credentials scoped to that registry/job; attach provenance/signatures per policy.
9. Record exact modules/artifacts published and handle partial publications if failures occur.

### 13.3. Why Can `mvn deploy` in CI Be Riskier Than `mvn verify`?

`deploy` has side effects beyond the workspace. A plugin version or profile change can:
- include a `report` module that was never meant to be published;
- omit `app` because an activation condition stopped matching;
- publish a snapshot instead of a release;
- switch repository ID/URL via `distributionManagement`/profiles;
- run an unintended deploy goal with `deployAtEnd=false`;
- accidentally pass tokens into PR pipelines.

**Never rely on a single `BUILD SUCCESS` line to prove the published artifact set is right.** Audit remote registry/staging inventory, GAVs, and checksums post-publish.

### 13.4. Exact Scope of Commands

- `verify` validates artifacts per the Maven lifecycle.
- `install` writes to the local repo and can mask reactor/resume errors.
- `deploy` writes to a remote repo or `file://` target.
- `-P` selects profiles, potentially changing dependencies/plugins/modules/repos.
- `-pl/-am/-amd` selects the project graph.
- `-rf/-r` involves resuming, not guaranteeing dependencies were installed.
- `-T`/concurrent builder can change log/goal interleaving.
- `-s settings.xml` can change mirrors/repositories/credentials.
- `-Dmaven.repo.local` changes the local repository, useful for checking pollution.

When auditing, save **the entire command line**, not only `mvn -version`.

## 14. Symptom and Cause Table

| Post-Upgrade Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| Maven 4 fails `-Plegacy` | Profile does not exist | Fix name; if truly optional, use `-P?legacy` |
| `activeByDefault` profile vanishes | Another profile in same POM activated | Move base properties outside profiles |
| CI and local pick different repos | Different settings profiles/mirrors/JDK | Compare effective settings/active profiles |
| Output stays `base` despite `-Pci-strict` | Profile inactive or filtering wrong | `active-profiles`, effective POM, target resource |
| Profile enabled yet `report` missing | `with-report` inactive or selector filtered | Check reactor summary, `-P`, and `-pl` |
| Build omits `app` despite `verify` pass | Selected only `-pl :api` without `-amd` | Check reactor selection |
| `app` cannot resolve `api` under `-pl :app` | Missing upstream build or local artifact | Try `-pl :app -am verify` |
| Maven 3 `-rf :app` fails on second run | Upstream artifact uninstalled | Use `-am` or rebuild upstream |
| Maven 4 `-r` does nothing | No saved failed reactor state | Create failure scenario and use right builder |
| Module order changes | Changed dependency edges/profile modules | Check actual POM dependencies and reactor logs |
| Maven 4 builds differently from subdir | Improved subproject collection/root detection | Check root, `-f`, active model |
| Maven 4 reports duplicate plugin | POM config previously warned | Merge plugin declarations |
| Maven 4 fails on old directory property | Deprecated/removed property | Use public root props once dropping Maven 3 |
| Integration tests skip/misorder phase | pre/post lifecycle migration | Check bindings and logs |
| Install doesn't write JAR right after `api` | `installAtEnd=true` | Check plugin defaults/flags and end batch |
| Local repo gets artifacts on failed build | `installAtEnd=false` or earlier install | Isolated repo and log timing |
| Remote receives only some modules | `deployAtEnd=false` or partial batch | Check registry state; staging/provenance |
| `deployAtEnd=true` still partial | Non-atomic batch, trailing modules | Never claim whole-batch rollback |
| Maven 4 + plugin 3 still installs per-module | Plugin 3.x defaults `false`/pinned | Verify actual plugin version/parameter |
| Publish slows/times out after upgrade | More modules, new transport, repo | Check count/URL/timeout/runtime |
| Install plugin reports incomplete artifact | Packaging emits no main artifact | Fix packaging/attach valid artifact |
| Deploy 401/403 | Wrong credential/server ID/repository ACL | Check settings and `distributionManagement` |
| Deploy 409 | GAV exists or immutable policy | Don't retry blindly; inspect remote state |
| Invalid deploy format | `id::layout::url` leftover from plugin 2.x | Use `id::url` with plugin 3/4 |
| Build passes with `-fn` despite module failure | Fail-never exit policy | Never use for release gates |
| Maven 4 uses unexpected plugin version | New Super POM/defaults | Pin plugin versions |
| File repo missing JARs | Deploy did not run, wrong URI/path | Check `file://` URL and plugin logs |
| Resume picks up stale JAR | Local repo polluted by earlier install | Use isolated repo and `-am` |
| SNAPSHOT metadata differs across modules | Different version/metadata policies | Check effective versions, timestamps/registry |
| Maven 4 `-b concurrent` exposes race | Non-thread-safe plugin goals | Disable concurrent, fix plugin state |

## 15. Ordered Investigation Procedure

**Step 1 — Preserve evidence:** Save logs, Maven/JDK/plugin versions, effective profiles, reactor summary, command line, and repository state. Do not wipe caches or overwrite release artifacts.

**Step 2 — Compare one axis at a time:** Keep POM model 4.0.0 and 3.x plugins when testing the Maven runtime; then upgrade plugins; finally inspect POM 4.1.0.

**Step 3 — Check profiles:** Run `help:active-profiles` and `help:effective-pom`. Check missing profiles, `activeByDefault`, root/child/settings, OS/JDK/file conditions.

**Step 4 — Check reactor:** Compare module sets with/without `with-report`, `-pl :app -am`, `-pl :api -amd`; inspect selection and ordering differences.

**Step 5 — Check lifecycle:** Observe `verify/install/deploy` goals and when install/deploy requests flush. Compare explicit config vs plugin defaults.

**Step 6 — Check local repository:** Use `-Dmaven.repo.local=./.m2-sandbox` in the lab to check whether artifacts appear before the whole reactor passes.

**Step 7 — Check mock remote:** Run `deploy` to a `file://` repository, never production; compare immediate vs deferred in separate folders.

**Step 8 — Check release safety:** Review profiles/repository policies, tag approvals, artifact GAVs, attached artifacts, checksums, and staging status; ensure partial failures have a runbook.

**Step 9 — Record regression tests:** Write a CI matrix so future Maven upgrades continuously verify active profiles, reactor inventory, and at-end behavior.

## 16. Practice Exercises

**1.** Why is `mvn -version` insufficient to reproduce a post-upgrade bug? Because settings, profiles, plugin versions, JDK, POM model, and flags also shape the build.

**2.** What happens when Maven 4 runs `-Punknown` and cannot find the profile? **Fails**; if truly optional, use `-P?unknown`.

**3.** Is `-P?release-sign` safe just to skip a missing profile? **No**, release signing is mandatory; missing it must fail.

**4.** Does an `activeByDefault` profile disappear when `ci-strict` in the same POM is activated? That is **intended behavior**; move base values outside profiles.

**5.** Do children inherit parent profiles as raw objects? **No**; effects of active profiles can be inherited, while implicit activation is evaluated locally.

**6.** What does enabling `with-report` change? **The reactor's module set**, adding `report` (`pom` packaging).

**7.** What does enabling `ci-strict` change? **Property/resource output**, shifting mode from `base` to `strict`.

**8.** Without profiles, what is `AppMain` stdout? **`value=42;mode=base`**.

**9.** With `ci-strict`, what is `AppMain` stdout? **`value=42;mode=strict`**.

**10.** How does `-pl :app -am` differ from `-pl :app`? It includes upstream reactor dependencies so `app` can build alongside `api`.

**11.** When is `-pl :api -amd` appropriate? When testing downstream modules affected by an API change.

**12.** Why can Maven 3 `-rf :app` fail even though `api` just passed? Because `api` is omitted from the resumed reactor and was not installed into the local repo.

**13.** Is Maven 4 `-r` identical to `-rf :app`? **No**; one resumes saved prior failure state, while the other resumes from a named module.

**14.** Why should `mvn verify` normally be the default CI build? Because it avoids writing artifacts to local/remote repos while the reactor still resolves sibling modules.

**15.** What is Install Plugin 3.2.0's default `installAtEnd`? **`false`** unless overridden.

**16.** What is Deploy Plugin 3.2.0's default `deployAtEnd`? **`false`** unless overridden.

**17.** Per the Maven 4 migration guide, what do those two defaults move toward? **`true`** in the corresponding Maven 4-compatible plugin versions.

**18.** If running Maven 4 while the project still pins Install Plugin 3.2.0, is at-end guaranteed `true`? **No**; verify actual plugin defaults/config.

**19.** Does `deployAtEnd=true` guarantee an atomic publish across the whole reactor? **No**; batches can be partial, and trailing modules can execute after flush.

**20.** Why never test errors by running `mvn deploy` against production Maven Central? Because uploads have irreversible or hard-to-undo side effects.

**21.** What is the current `altDeploymentRepository` format? **`id::url`** for Deploy Plugin 3/4, without layout in the middle.

**22.** Why is `-fn` dangerous in release CI? It can return exit code 0 even when a module fails.

**23.** Can model `4.1.0` be used to build again with Maven 3? **No**; migrate only after the compatibility phase.

**24.** Is changing `<modules>` to `<subprojects>` inside a model 4.0.0 POM valid? **No**; `<subprojects>` is a model 4.1.0 feature.

**25.** Why can `-Pwith-report` cause publishing an extra POM artifact? Because `report` (`pom` packaging) participates in `install`/`deploy` lifecycles.

**26.** When Maven 4 fails due to a duplicate plugin declaration, should you disable validation? **No**; fix the POM by merging plugin declarations.

**27.** Why can upgrading to Maven 4 alter plugin defaults? Because Super POM/core bindings/plugin versions may differ; pin versions.

**28.** What must be saved after testing a `file://` deploy? GAV names, artifact paths, upload statuses, flush timing, and any errors/partials.

## 17. Go/No-Go Decision Checklist for Upgrading Maven

### Before Migration

- [ ] Maven 3.9.x/JDK 17 baseline locked with logs and checksums.
- [ ] Maven Wrapper/CI image/`JAVA_HOME` verified.
- [ ] Key Maven plugins have explicit pinned versions.
- [ ] No duplicate plugins or major malformed POM warnings left.
- [ ] Default, CI, release, and settings profiles inventoried.
- [ ] Active profiles and each module's effective POM recorded.
- [ ] Reactor summary and project selections recorded for every key `-P`.
- [ ] Non-secret snapshots of local/remote artifact states captured for audit.
- [ ] `verify` and unit/integration tests pass fully prior to publishing.

### Profiles and Reactor

- [ ] No `-P` points unintentionally to a missing profile.
- [ ] Optional `-P?x` used only for genuinely optional flags, never hiding security gates.
- [ ] Base configs not placed inside `activeByDefault` where they can silently deactivate.
- [ ] Settings/OS/JDK/file activations checked across CI and developer machines.
- [ ] Profile modules appear/disappear as expected.
- [ ] `-pl/-am/-amd` selects all required upstream/downstream modules.
- [ ] Resume commands tested when a later module fails.
- [ ] `-N` never used to claim whole-reactor QA.
- [ ] `-fn` never used as a publish condition.
- [ ] If using Maven 4 concurrent builder, plugin thread safety verified.

### Install/Deploy

- [ ] `mvn verify`, `install`, and `deploy` accurately distinguished.
- [ ] Actual Install/Deploy Plugin versions confirmed.
- [ ] `installAtEnd`/`deployAtEnd` explicitly fixed or aligned with the exact plugin version default.
- [ ] Immediate vs deferred local repo compared using isolated caches.
- [ ] `file://` deploy and failure scenario tested in sandbox.
- [ ] `deployAtEnd=true` never described as an atomic transaction.
- [ ] POM-only/attached artifacts included in artifact inventory.
- [ ] Publisher secrets absent from PR pipelines.
- [ ] Repository ID, URL, settings server ID, and ACLs cross-checked.
- [ ] Staging/promotion/partial-deploy recovery in place; never retry immutable GAVs blindly.
- [ ] Release job verifies protected source/tag, versions, and test gates.
- [ ] Maven 4-only POM 4.1.0 kept out of the Maven 3 compatibility phase.

### Outcomes

- [ ] Same source/flags produce expected active profiles and reactor inventory.
- [ ] `base`/`strict` Java outputs match in both lab cases.
- [ ] Test count is 3 in `app`; tests are not skipped.
- [ ] Artifacts from install/deploy match expected GAVs and module scopes.
- [ ] No publishing before all release gates pass.
- [ ] Breaking-change risks have assigned owners and rollback paths.
- [ ] CI matrix runs the exact intended Maven binary per case.
- [ ] Plugin/CLI/model migrations split into small commits.
- [ ] Evidence report ready for go/no-go review before production upgrade.

## 18. Conclusion

When upgrading Maven, three areas prone to cascading differences are **profiles**, **reactor**, and **install/deploy side effects**. Profiles govern the effective POM, dependencies, and sometimes the module set itself. The reactor governs which projects build, their order, and resume behavior. Install/Deploy Plugins govern when artifacts leave the workspace for local or remote repositories.

To avoid hard-to-trace failures, **lock down the Maven 3.9 baseline**, test Maven 4 with POM 4.0.0 and pinned plugin versions, verify every profile/module/phase, and only then upgrade plugins or model 4.1.0. Use `mvn verify` as the default build, check `installAtEnd`/`deployAtEnd` by **plugin version**, and never treat an at-end flag as an atomic publishing guarantee. Every change must be backed by logs, reactor summaries, effective POMs, artifact inventories, and sandbox deploys before applying to real releases.

### Official Documentation

- [Apache Maven — Starting with Maven 4: migration guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4)
- [Apache Maven — What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Working with Multiple Subprojects (Maven 4)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — Install Plugin 3.2.0 install:install](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html)
- [Apache Maven — Deploy Plugin 3.2.0 deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Apache Maven — Install Plugin 4.x install:install](https://maven.apache.org/plugins/maven-install-plugin-4.x/install-mojo.html)
- [Apache Maven — Deploy Plugin 4.x deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin-4.x/deploy-mojo.html)
- [Apache Maven — Introduction to Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
