# Controlling Graph Changes with Dependency Locking

When building a Java project, the build tool does more than download libraries written directly in the build file. It also resolves transitive libraries, picks matching versions, and constructs a complete dependency graph. If version declarations are too flexible or library metadata changes, the same source code can end up with different dependency graphs across builds.

**Dependency locking** controls this issue by recording the exact versions selected during dependency resolution. On subsequent builds, the tool uses the lock state to keep those versions stable for locked configurations.

This lesson explains why dependency graph locking is needed, how Gradle dependency locking works, how to create and update lockfiles in a controlled way, how locking differs from version catalogs and dependency constraints, and what approaches Maven typically uses to manage versions and reduce unexpected drift.

## 1. Why control the dependency graph?

A Java project might declare a direct dependency as follows:

```groovy
dependencies {
    implementation 'com.example:library-client:2.0.0'
}
```

However, `library-client` can depend on many other libraries. The actual dependency graph may look like:

```mermaid
flowchart TD
    A["Application"] --> B["library-client 2.0.0"]
    B --> C["jackson-databind"]
    B --> D["http-client"]
    C --> E["jackson-core"]
    D --> F["commons-logging"]
```

These transitive libraries can have their versions requested in various ways:

- Fixed versions, such as `2.18.3`.
- Version ranges, such as a range of allowed versions.
- Dynamic versions in Gradle, such as `2.+` or `latest.release`.
- Versions managed by a BOM, platform, or constraint.
- Versions requested from multiple dependency branches.

If a dependency uses a dynamic version or version range, a later build may pick a newer version even though source code and build files have not changed. Even when direct dependencies are pinned, transitive dependency metadata or resolution rules can affect the final graph.

A shifting dependency graph can lead to:

- Compilation errors due to changed or removed APIs.
- Runtime errors due to changed behavior or compatibility.
- Different test outcomes than before.
- Differences between developer machines and CI.
- Changes in security vulnerabilities or dependency licenses.
- Difficulty determining the exact versions used to produce a released artifact.

Dependency locking records selected versions so subsequent builds use the same dependency state.

## 2. What is dependency locking?

Dependency locking is a mechanism that records the **specific versions selected by the build tool** for a set of dependency configurations.

Instead of re-resolving every version freely from flexible declarations on every build, the build tool reads lock state and preserves the recorded versions for locked configurations.

For example, the dependency graph initially resolves to:

```text
library-client:2.0.0
jackson-databind:2.18.3
jackson-core:2.18.3
http-client:5.4.1
commons-logging:1.3.4
```

Those versions are saved into a lockfile. On future builds, the tool uses the locked versions in the corresponding configurations.

You can visualize it like this:

```mermaid
flowchart TD
    A["Build script and dependency declarations"] --> B["Resolve dependencies"]
    B --> C["Select versions for dependency graph"]
    C --> D["Write lock state"]
    D --> E["Lockfile committed"]
    E --> F["Subsequent build reads lock state"]
    F --> G["Preserve locked versions"]
```

A lockfile describes the selected version state. It complements the build file rather than replacing it.

The build file still answers: which libraries does the project need and in which configurations? The lockfile answers: for those dependencies, which specific versions did resolution select?

## 3. How does locking differ from pinning versions?

**Pinning a version** means declaring a concrete version directly in the dependency configuration.

Gradle example:

```groovy
dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
```

Maven example:

```xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.16</version>
</dependency>
```

Pinning a version controls the version of the directly declared dependency. However, it does not necessarily lock the versions of all transitive dependencies.

Dependency locking records resolution results for the entire dependency graph of locked configurations. Thus, it preserves versions of transitive libraries even when those libraries are not declared directly in the build file.

| Mechanism | What does it control? | Scope |
|---|---|---|
| Pin version | Requested version in a dependency declaration | Declared dependency |
| BOM / platform | Versions or constraints for a group of dependencies | Dependencies managed by the BOM/platform |
| Dependency constraint | Version rules for a module | Module to which the constraint applies |
| Dependency locking | Versions selected during resolution | Dependencies belonging to locked configurations |
| Dependency verification | Integrity or identity of downloaded artifacts | Verified artifacts |

These mechanisms can be combined. A project can pin direct dependency versions, use a BOM to align an ecosystem, lock the dependency graph, and verify artifact checksums.

## 4. Gradle Dependency Locking

Gradle supports dependency locking for resolvable configurations. When locking is enabled and lock state is generated, Gradle records selected dependency versions for configurations resolved during the lock-writing run.

Lock state is typically stored in the file:

```text
gradle.lockfile
```

In a multi-project build, each project may have its own lockfile depending on configuration and project layout.

### 4.1. Enabling locking for all configurations

In `build.gradle` using Groovy DSL:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

In `build.gradle.kts` using Kotlin DSL:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

This setting tells Gradle to apply dependency locking to all resolvable configurations in the project. If you only want locking enabled for specific configurations, activate it per configuration:

```groovy
configurations.configureEach {
    resolutionStrategy.activateDependencyLocking()
}
```

Choose a scope matching your build structure. For a typical application, locking the configurations used to compile, run, and test controls the dependency graph at key steps.

### 4.2. Creating the lockfile for the first time

After enabling dependency locking, run a build that resolves the configurations to be locked and tell Gradle to write lock state:

```bash
./gradlew build --write-locks
```

On Windows:

```powershell
.\gradlew.bat build --write-locks
```

Gradle executes the requested tasks, resolves dependencies, and writes selected versions to the lockfile for configurations resolved in that run.

An illustrative example of lockfile contents:

```text
# This is a Gradle generated file for dependency locking.
# Manual edits can be overwritten by Gradle.
org.slf4j:slf4j-api:2.0.16=compileClasspath,runtimeClasspath
com.fasterxml.jackson.core:jackson-databind:2.18.3=runtimeClasspath
com.fasterxml.jackson.core:jackson-core:2.18.3=runtimeClasspath
empty=annotationProcessor
```

This is an illustrative example showing the meaning of lock state; exact generated format is managed by Gradle and may vary depending on resolved configurations.

The lockfile is not the place to declare new dependencies manually. Dependencies are still added or removed in the build script; the lockfile is updated via an intentional resolution workflow.

### 4.3. Committing the lockfile to Git

After generating the lockfile, inspect changes and commit it alongside build configuration:

```bash
git status
git diff -- gradle.lockfile
git add build.gradle gradle.lockfile
git commit -m "Add dependency locking"
```

If the project uses Kotlin DSL, add `build.gradle.kts` instead of `build.gradle`. In a multi-project build, check whether lockfiles in subprojects also changed.

Do not commit downloaded dependency caches. The lockfile stores only version state; artifacts are still fetched from repositories as needed and cached locally per machine.

### 4.4. Building with existing lock state

Once the lockfile is committed, team members and CI run the wrapper as usual:

```bash
./gradlew clean build
```

Gradle applies lock state to locked configurations. If dependency configuration changes in a way incompatible with the current lock state, the build can fail rather than silently altering the graph.

This alerts the team when a lockfile update is needed so the change can be reviewed.

## 5. Updating lockfiles in a controlled way

Lockfiles should be updated when the team intentionally changes dependencies or wants to adopt tested newer versions.

Do not blindly regenerate lockfiles on every build. A lockfile change can introduce changes in dependency behavior, APIs, performance, or security.

### 5.1. Updating all lock state

When you want to re-resolve dependencies and write new state for executed configurations:

```bash
./gradlew build --write-locks
```

Then inspect the diff:

```bash
git diff -- gradle.lockfile
```

Check:

- Which dependencies were added or removed.
- Which versions increased or decreased.
- Which transitive dependencies changed.
- Whether any unexpected new dependencies appeared.
- Whether tests and the build still succeed.

Do not accept a large lockfile diff without understanding why each change occurred.

### 5.2. Updating only a specific dependency

Gradle supports updating lock state for specified modules via the `--update-locks` option.

For example:

```bash
./gradlew build --update-locks org.slf4j:slf4j-api
```

This command asks Gradle to update lock state related to the `org.slf4j:slf4j-api` module during the build. Other dependencies continue to be constrained by existing lock state unless resolution relationships require them to change.

For multiple modules:

```bash
./gradlew build --update-locks org.slf4j:slf4j-api,com.fasterxml.jackson.core:jackson-databind
```

The module notation must match the actual group and module name in the dependency graph.

### 5.3. When adding a new dependency

Suppose source code begins using a new library. First declare the dependency in the build script:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

Then run a build with `--write-locks` to resolve and update lock state:

```bash
./gradlew build --write-locks
```

Review both the build script and the lockfile. The new dependency should appear in the right configuration, and the lockfile should reflect the selected versions.

### 5.4. When removing a dependency

When removing a dependency from the build script, related lock state is updated when Gradle re-resolves the configuration and writes locks. Run a build covering the configurations under management, then inspect the diff to confirm the unneeded dependency was removed from lock state.

Do not manually delete lines from the lockfile instead of editing dependency declarations. The build script is the source of truth for requirements; the lockfile is the output of resolution.

## 6. Dynamic versions and locking

Dynamic versions are a common reason a dependency graph changes over time.

For example:

```groovy
dependencies {
    implementation 'org.example:library:2.+'
}
```

The `2.+` declaration allows Gradle to pick a matching version on the 2.x branch. If the repository publishes `2.9` after the build previously used `2.8`, a fresh resolution can pick a different version.

With locking enabled, Gradle preserves the selected version in lock state until the team intentionally updates it.

Even so, dynamic versions can still cause surprises if lock state has not been generated yet or is updated unintentionally. For critical dependencies, prefer explicit versions and use locking as an additional control layer.

Declaration forms to watch closely:

| Declaration style | Meaning |
|---|---|
| `2.8.1` | Specific version |
| `2.+` | Latest matching version in the 2.x line |
| `latest.release` | Latest release provided by the repository |
| Version range | A range of allowed versions |
| Changing module | The same version coordinates may point to content that changes over time, such as some SNAPSHOTs |

Locking preserves the selected version, yet does not guarantee artifact contents at the same version coordinates are immutable. For changing modules or repositories allowing artifact overwrites, add repository rules and dependency verification.

## 7. Locking is not dependency verification

These two mechanisms answer different questions:

- **Dependency locking:** Which version was selected?
- **Dependency verification:** Does the downloaded artifact have the expected trusted content or signature?

For example, a lockfile records:

```text
org.example:library:2.4.0
```

This locks version `2.4.0`. Yet if a repository is untrusted or an artifact at the same coordinates is replaced, locking the version alone is not enough to verify content.

Gradle dependency verification supports checking artifact checksums and signatures. Verification configuration can be generated with:

```bash
./gradlew --write-verification-metadata sha256 help
```

Gradle creates or updates the verification metadata file, typically:

```text
gradle/verification-metadata.xml
```

This file must be reviewed and committed. Do not blindly trust every new checksum without checking its source and reason for changing.

| Mechanism | What does it protect? |
|---|---|
| Dependency locking | Selected versions in the dependency graph |
| Dependency verification | Integrity or signature of artifacts |
| Gradle Wrapper | Gradle version used to run the build |
| Java toolchain | JDK used to compile or run Java tasks as configured |

A well-reproducible build typically combines these control layers.

## 8. A lockfile alone does not make the entire build reproducible

Dependency locking is part of reproducible builds, not the entire solution.

A build can still vary if:

- The Gradle or Maven version changes.
- Build plugins use dynamic versions or are unpinned.
- The JDK or compiler toolchain differs.
- A task reads files outside the repository.
- The build depends on timestamps, randomness, or system state.
- A repository alters an artifact at the same version coordinates.
- Environment variables or user configurations differ.
- Tasks fail to declare inputs/outputs accurately or behave non-deterministically.

To improve reproducibility, combine:

- A Wrapper to fix the build tool version.
- Explicit plugin versions.
- Dependency declarations and lock state.
- Appropriate Java toolchains.
- Trusted repositories and consistent version rules.
- Dependency verification.
- Tasks with well-defined inputs and outputs.
- Documented environment configuration.

The lockfile holds dependency versions, while the remaining factors must be managed separately.

## 9. How does Maven manage dependency versions?

Maven manages dependencies differently from Gradle. Traditional Maven centers on POMs, `dependencyManagement`, BOMs, and dependency mediation rules. These mechanisms control versions, though they are not identical to an automatically generated per-configuration lockfile like Gradle's.

### 9.1. Declaring versions directly

For key dependencies, declare explicit versions in the POM:

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
```

Avoid version ranges or flexible version selectors when reproducible builds are the goal. Explicit direct versions tell readers which release the project intends to use.

### 9.2. Using `dependencyManagement` or a BOM

Across multiple modules, versions can be managed centrally:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
    </dependency>
</dependencies>
```

`dependencyManagement` provides version policy for a dependency when it is declared. It does not add the dependency to the project if `<dependencies>` does not declare it.

A BOM helps keep a group of libraries at compatible versions managed together. This is a common way to prevent modules from selecting diverging versions.

### 9.3. Using the Maven Enforcer Plugin

The Maven Enforcer Plugin can apply rules to detect inconsistent dependency graphs.

Example dependency convergence configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.5.0</version>
            <executions>
                <execution>
                    <id>enforce-dependency-convergence</id>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <dependencyConvergence/>
                        </rules>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The `dependencyConvergence` rule detects cases where the same dependency appears at multiple versions in the graph. Teams can add additional rules such as `requireUpperBoundDeps` or `requirePluginVersions` depending on goals.

Enforcer detects or prevents certain forms of inconsistency. It does not generate a lockfile recording every resolved version the way Gradle dependency locking does.

### 9.4. Inspecting the dependency tree

Use the Maven Dependency Plugin:

```bash
./mvnw dependency:tree
```

Filter for a specific library:

```bash
./mvnw dependency:tree -Dincludes=org.slf4j:slf4j-api
```

You can save the output to review dependency changes across upgrades. However, `dependency:tree` output is an inspection report; it does not automatically become lock state applied by Maven on future builds.

If a project requires a lockfile in the strict sense, choose a tool or workflow explicitly supported by the team, verify compatibility with the Maven version in use, and document how locks are updated. Do not confuse `dependency:tree`, BOMs, or Enforcer with a native lockfile mechanism equivalent to Gradle's.

## 10. Locking in multi-module projects

A multi-module project may have multiple subprojects using some of the same shared libraries. If each module resolves dependencies independently without a unified policy, modules can end up using different versions.

For example:

```mermaid
flowchart TD
    A["root project"] --> B["module-api"]
    A --> C["module-service"]
    A --> D["module-app"]
    B --> E["jackson 2.18.3"]
    C --> F["jackson 2.17.2"]
    D --> G["jackson 2.18.3"]
```

If `module-service` and `module-api` must collaborate at runtime, version mismatches can cause compatibility issues.

Ways to manage this:

- Use a platform or BOM to share version policy.
- Declare dependency constraints in the appropriate location.
- Enable dependency locking for projects needing control.
- Review each project's lockfile after updates.
- Run builds and tests at the root level to verify integration.

Do not assume a lockfile at the root automatically locks every configuration of every subproject. Check the multi-project layout and where Gradle creates lock state.

## 11. Safe dependency update workflow

A controlled update workflow helps the team know why the graph changed and confirms new artifacts work.

```mermaid
flowchart TD
    A["Identify dependency to update"] --> B["Edit version, constraint, or platform"]
    B --> C["Run build with intentional lock update"]
    C --> D["Review build file and lockfile diffs"]
    D --> E["Inspect dependency graph"]
    E --> F["Run tests and build"]
    F --> G{"Results pass?"}
    G -->|No| H["Investigate or revert changes"]
    G -->|Yes| I["Commit changes"]
```

Steps to follow:

1. Identify the reason for upgrading: bug fix, security, feature, or compatibility.
2. Check which dependencies are direct and which are transitive.
3. Update versions or constraints at the appropriate management point.
4. Update the lockfile with an intentional command.
5. Review changed lines in the lockfile.
6. Run tests, integration tests, and artifact builds.
7. Check dependency verification if artifacts or checksums changed.
8. Record the upgrade reason in the pull request or commit.

When a lockfile changes extensively, determine why. The build tool, repository metadata, BOM, or a parent dependency may have altered dependency scope.

## 12. Common errors

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Gradle reports lock state mismatch | Build script requests dependencies differing from lockfile | Intentionally update lock state and review diff |
| New dependency missing from lockfile | Configuration was not resolved during lock write | Run a task that actually resolves the locked configuration with `--write-locks` |
| Build keeps using old version despite newer release | Lockfile is preserving the previously selected version | Intentionally update the dependency with `--update-locks` or `--write-locks` |
| Lockfile changed extensively | Multiple configurations resolved or dependency graph shifted broadly | Inspect diff by module and configuration; identify parent dependency causing change |
| Maven has multiple versions of the same library | Dependency mediation picks by graph and may not converge | Use `dependencyManagement`/BOM and Enforcer |
| Direct dependency pinned yet transitive still shifts | Transitive versions are not controlled | Use constraints, BOMs, or appropriate locking mechanisms |
| Lockfile matches yet downloaded artifact is untrusted | Locking controls versions only, not content integrity | Use dependency verification and trusted repositories |
| Local build passes yet CI differs | CI uses different configuration, JDK, or lockfile | Use wrapper, commit lockfile, and provide consistent CI setup |
| Manual lockfile edits make state invalid | Lockfile is generated data managed by build tool | Modify dependency declarations and let the build tool update lock state |

## 13. Practical guidelines

### Enable locking for key configurations

Lock compile, runtime, and test configurations so critical build steps use the same controlled dependency state.

### Commit lockfiles alongside build configuration

Lockfiles should travel with source code so team members and CI share the same dependency state.

### Update via intentional, scoped changes

Upgrade one library or library group, inspect the diff, and run tests. Avoid updating all dependencies blindly without a clear goal.

### Do not confuse locking with pinning

Pinning makes requested versions explicit. Locking records resolved versions, including transitive dependencies within locked configurations.

### Do not confuse locking with verification

A lockfile does not prove downloaded artifacts have trustworthy contents. Use checksums or signatures to verify artifacts.

### Manage plugins and JDKs separately

The Gradle wrapper fixes the Gradle version; plugin versions and JDKs/toolchains must be managed separately. Do not assume an application's dependency lockfile fixes the entire build environment.

### Inspect the full dependency graph

Transitive dependencies can still carry vulnerabilities or licenses needing review. Locking stabilizes the graph, yet does not replace inventory tracking and security updates.

## 14. Key points to remember

- Dependency locking records versions selected during resolution.
- Gradle stores lock state in `gradle.lockfile`.
- Enable locking via `dependencyLocking.lockAllConfigurations()` or activate per configuration.
- Use `--write-locks` to record state for resolved configurations.
- Use `--update-locks` to selectively update modules being upgraded.
- Lockfiles must be reviewed and committed alongside build configuration.
- Version pinning, BOMs, platforms, constraints, and locking address different concerns.
- Dependency locking does not verify artifact contents; use dependency verification for checksums or signatures.
- Locking does not by itself fix the Gradle wrapper, plugin versions, JDKs, or task behavior.
- Maven typically manages versions with `dependencyManagement`, BOMs, fixed versions, and Enforcer; `dependency:tree` is an inspection tool, not a lockfile.
- Update lockfiles intentionally, inspect the graph, and run tests after changes.

## 15. Self-check

1. Why can the same source code resolve to different dependency graphs at two points in time?
2. What information does dependency locking store?
3. How does version pinning differ from dependency locking?
4. Which configuration enables locking for all configurations in Gradle?
5. What does the `--write-locks` option do?
6. When you only want to update a single dependency, which option can you use?
7. Why should `gradle.lockfile` be committed to Git?
8. How does dependency locking differ from dependency verification?
9. Why is a lockfile insufficient to guarantee the entire build is reproducible?
10. Which issues can Maven address using `dependencyManagement`, BOMs, and Enforcer?
11. Why is `dependency:tree` not equivalent to a lockfile?
12. What should you check when reviewing lockfile changes?

When you can explain how a lockfile preserves dependency versions, update lock state in a controlled manner, and distinguish locking from version management and artifact verification, you have mastered how to control dependency graph changes in a Java build workflow.
