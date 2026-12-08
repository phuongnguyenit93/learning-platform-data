# Constraints, Force, and Exclusion: Choosing the Right Measure

When multiple libraries request the same module at different versions, the build tool must resolve the conflict to construct appropriate compile and runtime classpaths. In doing so, you will often encounter three commonly mentioned measures: **dependency constraint**, **force**, and **exclusion**.

These three measures solve three different problems. A constraint expresses which versions are acceptable or preferred if the module appears in the dependency graph. Force imposes a specific version onto the version selection process. An exclusion removes a transitive dependency from a single branch of the graph. Using the wrong measure can mask conflicts, cause missing classes at runtime, or prevent a security patch from taking effect.

## 1. Starting from the dependency graph

Suppose an application declares two direct libraries:

```text
Application
├── library-a:2.0
│   └── common-utils:1.4
└── library-b:3.0
    └── common-utils:1.8
```

Both libraries require the `common-utils` module, yet one branch requests version `1.4` and the other requests `1.8`. Placing both versions of the same module onto a standard classpath can produce unpredictable behavior or compatibility errors. Therefore, the build tool must select one version according to resolution rules.

A dependency graph can also contain multiple paths to the same module. A directly declared dependency can pull in many transitive dependencies, which in turn request further modules.

```mermaid
flowchart TD
    APP["Application"] --> A["library-a:2.0"]
    APP --> B["library-b:3.0"]
    A --> C14["common-utils:1.4"]
    B --> C18["common-utils:1.8"]
    C14 -. "same module, different version" .-> RES["Selected version"]
    C18 -. "same module, different version" .-> RES
```

Before modifying configuration, identify:

- Which module is in conflict?
- Which direct dependencies bring that module into the graph?
- Which version does each branch request?
- Is that module actually needed at runtime?
- Is the newer version compatible with the libraries in use?

Do not begin by adding a `force` or exclusion line before knowing which dependencies cause the conflict.

## 2. Distinguishing the three measures

| Measure | Effect | When to use? | Primary risk |
|---|---|---|---|
| Constraint | Sets rules or bounds for a version if the module is introduced into the graph. | When managing shared versions, setting minimum/maximum bounds, preferring, or rejecting versions. | An overly tight constraint can fail resolution or rule out a needed version. |
| Force | Forces resolution to use the specified version within the applied configuration scope. | When an urgent, deliberate measure is needed to unify a module across an entire configuration. | Can bypass requirements of other dependencies and cause runtime compatibility failures. |
| Exclusion | Removes a module from a specified dependency branch. | When a dependency pulls in an unnecessary, incompatible library, or one that must be provided another way. | Can cause missing classes or resources; the module still appears if another branch brings it into the graph. |

A practical rule is to choose the measure by root cause: if the issue is **versioning**, consider a constraint or platform; if you genuinely need to impose a single version, then consider `force`; if the issue is that the **module should not be present**, consider exclusion after confirming no code needs it.

## 3. Constraints in Gradle

A Gradle dependency constraint states a condition on a module's version. A constraint does not add that module to the dependency graph by itself. It takes effect only when another dependency brings the corresponding module into the graph.

For example, the project wants to manage `common-utils` at version `1.8`:

```groovy
dependencies {
    constraints {
        implementation('org.example:common-utils') {
            version {
                strictly '1.8'
            }
            because 'Modules in the application have been tested against common-utils 1.8'
        }
    }
}
```

If no dependency requests `org.example:common-utils`, this constraint does not cause Gradle to download that module. When the module appears via another dependency branch, the constraint participates in deciding the selected version.

### 3.1. A constraint is not a dependency

The following two declarations have different meanings:

```groovy
dependencies {
    // Adds the module to the dependency graph.
    implementation 'org.example:common-utils:1.8'

    // Sets a rule for the module only if it is introduced into the graph.
    constraints {
        implementation('org.example:common-utils') {
            version {
                strictly '1.8'
            }
        }
    }
}
```

An `implementation` declaration adds a direct dependency. A `constraints` block does not add a dependency; it only controls version selection when the module is requested elsewhere. This distinction matters when using constraints to manage versions across multiple modules without wanting every module to declare a direct dependency.

### 3.2. `require`, `strictly`, `prefer`, and `reject`

Gradle supports rich version constraints to express different levels of requirement.

| Attribute | Meaning | How to interpret |
|---|---|---|
| `require` | Required version or version range. | Acts as a minimum requirement under resolution rules; conflicts can cause Gradle to select a higher version. |
| `strictly` | Strict bound on acceptable versions. | Versions outside the bound are rejected; if no valid choice remains, resolution fails. |
| `prefer` | Preferred version when no stronger requirement applies. | A soft choice that can be overridden by other requirements. |
| `reject` | List of unacceptable versions or version ranges. | Used to exclude versions known to be problematic. |

For example:

```groovy
dependencies {
    constraints {
        implementation('org.example:common-utils') {
            version {
                require '[1.7, 2.0)'
                prefer '1.8.2'
                reject '1.7.4', '1.8.0'
            }
            because 'Use only the 1.x line and avoid known buggy releases'
        }
    }
}
```

In this example, the project accepts versions from `1.7` up to (excluding) `2.0`, prefers `1.8.2`, and rejects `1.7.4` and `1.8.0`. If the dependency graph and other requests prevent selecting an eligible version, Gradle can report a resolution error. `prefer` does not make a version mandatory.

An example using `strictly`:

```groovy
dependencies {
    constraints {
        implementation('org.example:common-utils') {
            version {
                strictly '1.8.2'
            }
            because 'This version has been verified compatible in the system'
        }
    }
}
```

`strictly '1.8.2'` requires that exact version. If another dependency requests a version incompatible with the strict constraint, Gradle will not silently pick a version outside the bound; resolution can fail so you address the conflict.

### 3.3. Direct constraints and shared constraints

When multiple projects need to share the same set of versions, constraints can be managed in a convention plugin, a platform, or shared dependency constraints. This reduces version duplication across build scripts.

Example of a constraint placed in a project:

```kotlin
dependencies {
    constraints {
        implementation("org.example:common-utils") {
            version {
                strictly("1.8.2")
            }
            because("Align on the tested version")
        }
    }
}
```

Across multiple projects, a Gradle platform or Maven BOM is usually a clearer way to express a shared version set. A platform can bundle constraints and be imported or consumed across projects. Choose a management approach matching the sharing scope rather than copying the same constraint into every module.

## 4. Forcing a version in Gradle

Force is a measure that imposes a version for a module within configurations where the resolution strategy applies. For example:

```groovy
configurations.configureEach {
    resolutionStrategy.force 'org.example:common-utils:1.8.2'
}
```

When the `org.example:common-utils` module appears in matching configurations, Gradle is forced to choose `1.8.2` per the force rule. This can be helpful for quickly fixing a dependency graph that selects a buggy version or when an organization must apply an urgent patch immediately.

### 4.1. Broad-scope force

The snippet above applies `force` to configured configurations. If you want to affect only a specific configuration, narrow the scope:

```groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.force 'org.example:common-utils:1.8.2'
}
```

Narrowing the scope avoids unintentionally altering compile, test, or other configurations. However, verify that runtime and compile do not end up selecting two incompatible versions when the module's API is used at compile time.

### 4.2. Why you should not use `force` as the first choice

`force` can override selections produced by the dependency graph and other constraints. For instance, `library-a` is compatible only with `common-utils:1.4`, whereas `library-b` needs a new API in `1.8`. Forcing `1.8` can make `library-a` fail at runtime; forcing `1.4` can cause `library-b` to fail to find a method.

`force` does not modify dependent libraries' code and does not prove the forced version is compatible. Therefore:

- Only force after clearly identifying the target module and version to impose.
- Document the reason in the build script or dependency management documentation.
- Run tests across all affected components, especially integration tests.
- Track upstream issues and remove `force` once dependencies are properly upgraded.
- Avoid global `force` merely to make a resolution error disappear.

### 4.3. Strict constraint or `force`?

If the goal is to express a version rule that can be checked and communicated to consumers, a constraint is usually more appropriate. `strictly` states the acceptable bound; if the graph cannot satisfy it, the build fails clearly.

`force` is an overriding resolution directive. It can be useful for temporary workarounds, yet it expresses rationale and compatibility expectations less clearly than an explicitly modeled constraint.

Do not treat `force` as a general replacement for dependency management or platforms. For multi-module projects, consider constraints/platforms to manage versions under a long-term policy.

## 5. Exclusions in Gradle

An exclusion removes a transitive dependency from the declared branch. Suppose an application uses `legacy-client`, and that library pulls in a logging implementation the application does not want to use:

```text
Application
└── legacy-client
    └── logging-implementation
```

If the project already has another logging implementation and you have confirmed `legacy-client` does not need that module, you can exclude it on the dependency edge:

```groovy
dependencies {
    implementation('org.example:legacy-client:2.3.0') {
        exclude group: 'org.example.logging', module: 'logging-implementation'
    }
}
```

This exclusion states that when resolving the branch through `legacy-client`, `logging-implementation` must not be brought into the graph via that branch.

### 5.1. Exclusions attach to a dependency edge

Gradle exclusions attach to a dependency declaration. If another dependency also pulls the same module into the graph without a corresponding exclusion, that module can still appear.

For example:

```text
Application
├── legacy-client
│   └── logging-implementation  (excluded on this branch)
└── metrics-client
    └── logging-implementation  (still requested)
```

In this situation, removing the module from the `legacy-client` branch does not eliminate the request coming from `metrics-client`. Inspect the entire dependency graph before concluding that an exclusion removed the module from the runtime classpath.

### 5.2. Excluding across multiple dependencies

If multiple direct dependencies pull the same module into the graph and none of those branches need it, apply exclusions on the relevant branches or configure an exclusion at the configuration scope after evaluating the impact.

```groovy
dependencies {
    implementation('org.example:legacy-client:2.3.0') {
        exclude group: 'org.example.logging', module: 'logging-implementation'
    }

    implementation('org.example:metrics-client:4.1.0') {
        exclude group: 'org.example.logging', module: 'logging-implementation'
    }
}
```

Repeat exclusions only after confirming the module is unnecessary on each branch. If a dependency actually needs those classes at runtime, removing it can cause `NoClassDefFoundError`, `ClassNotFoundException`, or other initialization failures.

### 5.3. Excluding all transitive dependencies

Gradle offers the `transitive = false` option on a dependency:

```groovy
dependencies {
    implementation('org.example:standalone-client:2.0.0') {
        transitive = false
    }
}
```

This option prevents all transitive dependencies of `standalone-client` from entering the graph via that dependency edge. It is broader than excluding a single module and can cause many required libraries to go missing.

Use `transitive = false` only when you are actively managing all dependencies the library requires yourself—for example, when a specialized packaging setup provides them another way. When only one module is unwanted, a targeted exclusion is clearer and has narrower impact.

### 5.4. Exclusion is not a way to fix version conflicts

If two branches need the same module at different versions, excluding one branch may leave only one request in the graph, yet that is usually a workaround that dodges the problem. It is valid only if the excluded branch genuinely does not need the module or the module is supplied by another mechanism.

If both libraries need the module's API, address the conflict using constraints, a platform, upgrading parent dependencies, or choosing a compatible library set. Do not remove dependencies simply to make the dependency tree look neater.

## 6. Corresponding expressions in Maven

Maven has mechanisms with similar goals, though its syntax and resolution model differ from Gradle. In particular, Maven does not have a universal `force` configuration directly equivalent to Gradle's `resolutionStrategy.force`.

### 6.1. Managing versions with `dependencyManagement`

In Maven, `dependencyManagement` allows centralized management of versions and dependency metadata. It does not automatically add dependencies to the project; a dependency must still be declared in `<dependencies>` or introduced into the graph by another dependency.

Example in a parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>common-utils</artifactId>
            <version>1.8.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child module can declare the dependency without repeating the version:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>common-utils</artifactId>
    </dependency>
</dependencies>
```

The version managed by the parent is applied to that dependency if the child does not declare a different version. Dependency management can also influence versions of transitive dependencies within the project scope under Maven's rules.

If a direct dependency explicitly declares a version, that direct version can override the managed version. Therefore, for consistent management, check both child-module declarations and the parent/BOM.

### 6.2. Using a BOM to manage a version set

A BOM (Bill of Materials) is a POM with `pom` packaging that uses `dependencyManagement` to publish a compatible set of versions. A project can import a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>5.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Afterward, modules declare dependencies belonging to the BOM without repeating versions everywhere. BOMs fit well when multiple libraries are released and tested as a compatible suite.

A BOM is a set-level version management mechanism. It does not automatically add every dependency listed in the BOM to the project; needed dependencies must still be declared.

### 6.3. Maven dependency mediation

When the dependency graph contains multiple versions of the same artifact, Maven applies dependency mediation. The core rule is **nearest definition**: the definition at the depth closest to the project is chosen. If multiple versions are at the same depth, the definition appearing first in declarations is chosen.

For example:

```text
Application
├── library-a
│   └── common-utils:1.4
└── library-b
    └── common-utils:1.8
```

Both versions are at the same depth; dependency order in the POM can affect selection under mediation rules. This is why declaration order should not be relied upon as a long-term version management policy. `dependencyManagement` or a BOM expresses intent far more clearly.

The Maven Enforcer Plugin can enforce dependency conflict checks per project policy. For example, the `dependencyConvergence` rule requires the dependency graph to converge to a single version for each dependency; `requireUpperBoundDeps` checks that the selected version is not lower than versions requested in the graph according to the rule's criteria. These rules help catch issues, though they do not fix API incompatibilities between libraries on their own.

### 6.4. Exclusions in Maven

Maven declares exclusions inside the dependency from which the transitive module is pulled:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>legacy-client</artifactId>
        <version>2.3.0</version>
        <exclusions>
            <exclusion>
                <groupId>org.example.logging</groupId>
                <artifactId>logging-implementation</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
```

This exclusion removes the specified dependency from `legacy-client`'s dependency branch. If another dependency also introduces that module into the graph, inspect that branch and apply an appropriate exclusion if the module is genuinely unnecessary.

Maven exclusions are tied to the path through the declared dependency. They are not commands to delete the module everywhere across the entire repository or every project in the build.

### 6.5. Does Maven have version forcing?

Maven does not provide a general `force` keyword analogous to Gradle's `resolutionStrategy.force`. To control versions, teams typically use:

- `dependencyManagement` in a parent POM or BOM to manage versions.
- Direct version declarations when the dependency is a component the project actively uses.
- Maven's dependency mediation rules to understand how versions are selected during graph conflicts.
- Maven Enforcer Plugin to verify convergence, restrict versions, or ban dependencies per policy.

Placing a version in `dependencyManagement` is an intentional way to manage versions, though you must understand how versions are inherited and how direct dependencies declare versions. Enforcer can fail the build when the graph violates policy; it does not turn Maven into an identical `force` mechanism like Gradle.

## 7. Choosing a measure by scenario

### Scenario A: wanting to upgrade a transitive dependency to a patched release

Suppose a direct library pulls in `common-utils:1.4`, yet that version has a security vulnerability and `1.8.2` has been confirmed by the vendor to fix it.

The order of action should be:

1. Check whether a newer release of the direct library already upgrades the transitive dependency.
2. If not, check whether `common-utils:1.8.2` is compatible with the direct library.
3. Use a constraint or platform to manage the approved version.
4. Run tests and verify runtime behavior to confirm API/behavioral compatibility.
5. If urgent remediation is needed and constraints are insufficient for resolution, consider a `force` with clear scope and expiration.

Do not exclude `common-utils` if the direct library still needs it to run. Exclusion removes the module from that branch; it does not replace it with a patched release.

### Scenario B: a dependency pulls in an unwanted logging implementation

If the application has chosen a different logging backend and the dependent library does not need the pulled-in implementation, an exclusion may be appropriate. Afterward, verify that the required logging API and backend remain on the runtime classpath.

If you only want to change the logging backend version, manage the version instead of removing the module. If you want to swap implementations, identify the API the library uses and configure a compatible replacement implementation.

### Scenario C: multiple modules across an organization must use the same version

This is a shared version management problem. Use Gradle platforms/constraints or Maven BOMs/parent `dependencyManagement`. Do not copy `force` rules into multiple build scripts, as policy becomes fragmented and hard to maintain.

### Scenario D: the dependency graph still contains a module despite an exclusion

Check other branches bringing the module into the graph. Excluding on one branch does not guarantee the module disappears from all branches. Use `dependencyInsight` or `dependency:tree` to locate the remaining paths.

### Scenario E: the build fails because a strict constraint is unsatisfiable

This can be a useful signal: the graph currently has no version satisfying the policy. Inspect which dependency requests a version outside the bound, then upgrade the parent dependency, adjust the constraint with justification, or pick a compatible set of libraries. Do not relax a constraint just to make the build pass without understanding why.

## 8. Quick decision table

| Question | Measure to consider first | Reason |
|---|---|---|
| Want to manage shared versions across multiple projects? | Platform/BOM or constraints | Expresses centralized version policy. |
| Want to reject a version known to be buggy? | `reject` or `strictly` constraint | Explicitly states which versions must not be chosen. |
| Want to prefer a version while still allowing other valid requests? | `prefer` constraint | It is a soft preference. |
| Need to force a specific version in Gradle for an urgent fix? | Scoped `resolutionStrategy.force` | Imposes version selection; requires compatibility testing. |
| Is a transitive dependency genuinely unnecessary? | Specific exclusion | Removes only the target module on the offending branch. |
| Need none of a library's transitive dependencies? | `transitive = false`, only if managing the rest manually | Disables all transitive dependencies for that edge. |
| Need to manage transitive dependency versions in Maven? | `dependencyManagement` or BOM | Maven uses management metadata to steer versions. |
| Want to detect non-convergent versions in Maven? | Enforcer `dependencyConvergence` | Validates the graph against policy. |

## 9. Common pitfalls when using constraints, force, and exclusions

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Constraint does not cause dependency to appear | Constraints do not add dependencies to the graph on their own. | Declare a direct dependency where the module is actually needed. |
| `prefer` constraint is not chosen | A stronger requirement or another resolution rule exists. | Inspect the graph and use `strictly` only when backed by mandatory policy. |
| Strict constraint fails the build | Dependencies request versions outside the allowed bound. | Find the conflicting branch and select a compatible version set. |
| `force` causes runtime failures | Forced version is incompatible with a parent dependency. | Upgrade the parent dependency, test APIs, or remove `force`. |
| Exclusion fails to remove module | Another dependency branch still requests the module. | Find all paths in the dependency graph. |
| Exclusion causes missing classes | Library code genuinely needs the removed dependency. | Restore the dependency or provide a compatible replacement implementation. |
| `transitive = false` causes many missing libraries | All transitive dependencies on that branch were disabled. | Use targeted exclusions or declare all remaining required dependencies. |
| Maven still uses a different version than intended | Direct dependencies, parent, BOM, or mediation determines the version. | Inspect effective POM and dependency tree; adjust dependency management deliberately. |

An important point: the dependency tree shows graph structure and resolution outcomes, yet does not prove every version is behaviorally compatible. After changing a version, run actual application tests.

## 10. Diagnosing the dependency graph in Gradle

Before adding resolution rules, inspect which modules are being requested and why.

### 10.1. Viewing all dependencies of a configuration

```bash
# Dependencies used when compiling main code
./gradlew dependencies --configuration compileClasspath

# Dependencies used when running the application
./gradlew dependencies --configuration runtimeClasspath

# Dependencies used when running tests
./gradlew dependencies --configuration testRuntimeClasspath
```

Compare compile and runtime classpaths to see whether a module appears only at runtime or also participates in compilation.

### 10.2. Finding why a version was selected

```bash
./gradlew dependencyInsight \
    --dependency common-utils \
    --configuration runtimeClasspath
```

`dependencyInsight` helps identify which dependencies request the module, which version was selected, and related resolution reasons. This is the command to run before adding a new `force` or constraint.

### 10.3. Verifying an exclusion

After adding an exclusion, re-run:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

If the module still appears, locate remaining paths with `dependencyInsight`. If the module disappears yet the application fails at runtime, inspect which library calls the removed module's API and whether a compatible replacement implementation exists.

## 11. Diagnosing the dependency graph in Maven

The Maven Dependency Plugin provides `dependency:tree` to inspect the dependency graph:

```bash
./mvnw dependency:tree
```

You can filter by artifact:

```bash
./mvnw dependency:tree -Dincludes=org.example:common-utils
```

Depending on the plugin version, `-Dverbose` can also display dependencies omitted by conflict mediation:

```bash
./mvnw dependency:tree -Dverbose
```

To inspect merged dependency management configuration from parents and BOMs:

```bash
./mvnw help:effective-pom
```

If the project uses the Maven Enforcer Plugin, check which rule is failing the build. `dependencyConvergence` detects multiple versions of the same dependency; `requireUpperBoundDeps` detects when a selected version is lower than a version requested in the graph according to the rule's criteria.

After editing the POM, re-run the dependency tree to confirm the selected version and excluded branches match intent. Finally, run `test` and `verify` to check application behavior.

## 12. Controlled conflict resolution workflow

When encountering a conflict, follow a repeatable workflow:

1. **Reproduce and record.** Save the build command, affected configuration, and resolution message.
2. **Inspect the graph.** Use Gradle `dependencyInsight` or Maven `dependency:tree` to find all paths.
3. **Identify the root cause.** Distinguish incompatible versions, redundant dependencies, mis-scoped declarations, or unexpected repository metadata.
4. **Prefer fixing at parent dependencies.** Upgrading a direct library to a release that updates its transitive dependency is usually more sustainable than forcing or excluding at the application level.
5. **Pick the right rule.** Use constraints/platforms/BOMs for version management; `force` when deliberate imposition is needed; exclusions when the module does not need to be present.
6. **Verify classpaths.** Confirm compile, runtime, and test configurations contain the right dependencies.
7. **Run relevant tests.** Unit tests, integration tests, and packaging checks must cover affected components.
8. **Document the rationale.** Use `because` in Gradle constraints, comments in POMs, or dependency policy docs so maintainers understand the decision.
9. **Review periodically.** Remove temporary `force` or exclusions once parent dependencies are upgraded or upstream publishes a compatible release.

## 13. Combined example in Gradle

Suppose an application uses two libraries and wants to control `common-utils` at version `1.8.2`. At the same time, the application has chosen its own logging backend, so it needs to exclude an unwanted implementation from the `legacy-client` branch.

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:library-a:2.0.0'

    implementation('org.example:legacy-client:2.3.0') {
        exclude group: 'org.example.logging', module: 'logging-implementation'
    }

    constraints {
        implementation('org.example:common-utils') {
            version {
                strictly '1.8.2'
            }
            because 'Align on version tested with direct libraries'
        }
    }
}
```

After configuring, inspect the graph:

```bash
./gradlew dependencyInsight --dependency common-utils --configuration runtimeClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
```

If resolution fails because a dependency requests a version incompatible with `strictly`, do not immediately switch to `force`. Inspect which dependency requests the other version and confirm whether `1.8.2` is truly compatible with it. If not, upgrade the parent library or pick another version set.

## 14. Combined example in Maven

In a parent POM, manage shared versions using `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>common-utils</artifactId>
            <version>1.8.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In the consuming module:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>library-a</artifactId>
        <version>2.0.0</version>
    </dependency>

    <dependency>
        <groupId>org.example</groupId>
        <artifactId>legacy-client</artifactId>
        <version>2.3.0</version>
        <exclusions>
            <exclusion>
                <groupId>org.example.logging</groupId>
                <artifactId>logging-implementation</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
```

Then inspect the actual versions:

```bash
./mvnw dependency:tree -Dverbose
./mvnw help:effective-pom
./mvnw clean verify
```

If a child module declares a direct version differing from `dependencyManagement`, inspect and remove the duplicate declaration if centralized parent management is desired. The exclusion applies only to the `legacy-client` branch; if the logging module still appears via another branch, investigate that branch.

## 15. Common misconceptions

### "A constraint will add the dependency to the project"

No. A constraint affects the version only when the module is already requested by another dependency or declared directly.

### "`prefer` is the same as `strictly`"

No. `prefer` is a soft choice. `strictly` restricts acceptable versions and can fail resolution if the graph cannot satisfy the condition.

### "Force is always safe because the build picked a version"

A build succeeding at the resolution step proves only that Gradle selected a version according to its rules. It does not prove every library in the graph is compatible with that version at runtime.

### "Exclude once and the module disappears from the entire graph"

No. Another dependency may pull the same module in via a different path. Inspect the entire graph after adding an exclusion.

### "Exclusion is how you remove an old version to use a new version"

An exclusion removes a module from a branch; it does not directly request a new version. To manage versions, use constraints, platforms/BOMs, or `dependencyManagement`.

### "Maven `dependencyManagement` automatically adds every managed dependency"

No. It manages dependency metadata, especially versions and attributes; the project must still declare needed dependencies.

### "Maven has a `force` command identical to Gradle"

Maven uses `dependencyManagement`, BOMs, and dependency mediation. You can enforce version policies via configuration and Enforcer rules, but there is no universal mechanism identical to `resolutionStrategy.force`.

## 16. Hands-on: handling a dependency conflict

In a Java Gradle project with the Gradle Wrapper, perform the following:

1. Add two direct libraries whose dependency graphs both request a transitive module at different versions, or use a sample project with an existing conflict.
2. Run `./gradlew dependencies --configuration runtimeClasspath` to view the graph.
3. Run `dependencyInsight` on the conflicting module to identify branches and requested versions.
4. Try adding a constraint with `prefer` and observe how Gradle selects the version.
5. Replace it with `strictly` using a version confirmed compatible; observe both successful and failing resolution cases.
6. Try `force` in a specific configuration; run tests to verify behavior after imposing the version.
7. Add an exclusion for a transitive module confirmed unnecessary; check whether the module still appears via another branch.
8. Run `clean test` and `build` after every meaningful change.

With Maven, create a dependency graph with a conflict, inspect `dependency:tree -Dverbose`, manage the version with `dependencyManagement`, test an exclusion on a dependency edge, and re-check the graph. If the project has the Enforcer Plugin, try `dependencyConvergence` to observe how the build catches non-convergent versions.

After practicing, ask yourself:

- How does a constraint differ from a direct dependency?
- What levels of requirement do `require`, `strictly`, `prefer`, and `reject` express?
- Why can `force` allow a build to pass resolution yet fail at runtime?
- What does an edge-scoped exclusion mean when a module appears along two paths?
- When is `transitive = false` too broad compared to excluding a single module?
- What problems do Maven `dependencyManagement` and BOMs solve?
- Why is Maven dependency mediation not equivalent to Gradle's `force` command?

## 17. Conclusion

Constraints, force, and exclusions are distinct tools for controlling the dependency graph. Constraints describe version policy and are usually the right choice for long-term version management. Force imposes a version within resolution scope, useful when deliberate intervention is required, though it demands careful compatibility testing. Exclusions remove a transitive dependency from a specific branch when that module is genuinely unnecessary.

In Gradle, consider rich version constraints, platforms, and BOMs before resorting to `resolutionStrategy.force`; use targeted exclusions before considering disabling all transitive dependencies. In Maven, use `dependencyManagement` or BOMs to manage versions, understand nearest-definition mediation, and declare exclusions on the appropriate dependency edge. Always inspect the dependency graph after changes and run tests on compile/runtime paths to verify resolution decisions match your application's needs.
