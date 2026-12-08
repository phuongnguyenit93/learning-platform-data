# Version Conflicts and the Role of Selection Policies

A Java application typically depends on many libraries. Each library may in turn depend on other libraries, and different dependency branches may request different versions of the same module. This is a **version conflict**. The build tool must decide which version goes onto the classpath, or stop the build if no suitable selection can be found.

A **version selection policy** defines how a project handles these situations. A sound policy makes builds predictable, prevents a newly added dependency from inadvertently altering runtime behavior, maintains compatibility across modules, and aids troubleshooting. A weak policy can allow a build to succeed while the application fails with `NoSuchMethodError`, `ClassNotFoundException`, linkage errors, or differing behavior between developer machines and CI.

## 1. How do version conflicts arise?

Suppose an application directly depends on `library-a` and `library-b`. Both depend on `common-core`, but request different versions:

```text
application
├── library-a:2.0
│   └── common-core:1.4
└── library-b:3.0
    └── common-core:2.1
```

When the build constructs the runtime classpath, typically only one version of the same `common-core` module is selected within a configuration. The build tool needs a rule to reconcile the `1.4` and `2.1` requests.

Conflicts can arise from several sources:

- Two direct dependencies declare different versions of the same module.
- Two transitive dependencies pull in different versions.
- A plugin adds a library to the build or test classpath.
- A platform/BOM applies a constraint differing from a directly requested version.
- A library changes its dependencies in a newer release, altering the application's dependency graph.
- A dependency uses a dynamic version such as `1.+`, `latest.release`, or a version range.

Not every version difference creates a conflict. Two differently named modules can coexist at their own versions. A conflict occurs when the tool must choose among multiple requests for the same module or when multiple modules provide the same capability that the graph cannot select simultaneously.

## 2. Why is a selection policy needed?

Without a defined policy, outcomes can depend on the build tool's default rules, repository metadata, or rules scattered throughout build scripts. That creates several risks.

**API compatibility:** a newer version may remove or alter a method called by another dependency. Compilation may succeed if the affected code path is not compiled directly, yet linkage errors arise at runtime.

**Behavioral compatibility:** a library version may preserve its API while changing defaults, data serialization, algorithms, or error handling.

**Security:** an older version may contain known vulnerabilities; a newer version may fix vulnerabilities while also introducing incompatible changes.

**Reproducibility:** dynamic versions or changing repository metadata can cause the same build file to resolve to different versions at two points in time.

**Consistency:** modules within the same product may use different versions of a library family, leading to unpredictable errors when exchanging objects or data.

Therefore, version selection is not simply picking the largest number. It requires balancing compatibility, security, long-term support, upgradability, and build stability.

## 3. How Gradle resolves version conflicts by default

Gradle resolves dependencies separately per configuration, such as `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath`. Different configurations can have different dependency graphs and selection outcomes.

In a typical version conflict for the same module, Gradle defaults to selecting the highest version among the requested versions, taking applicable version constraints and rules into account. This is the default conflict resolution policy.

For example:

```groovy
dependencies {
    implementation 'org.example:common-core:1.4'
    implementation 'org.example:common-core:2.1'
}
```

With standard requests like the above, Gradle selects `org.example:common-core:2.1` for the corresponding configuration. It does not place both `1.4` and `2.1` of the same module onto that classpath simultaneously.

The transitive case works similarly:

```text
app
├── library-a:2.0
│   └── common-core:1.4
└── library-b:3.0
    └── common-core:2.1
```

Without stronger constraints or rules, Gradle typically selects the higher version, `2.1`.

### 3.1. Selecting the highest version does not mean the safest

The highest-version selection rule is a graph resolution mechanism, not an assessment of API or behavioral compatibility. Gradle does not inherently know whether `library-a` is actually compatible with `common-core:2.1`.

For example, `library-a:2.0` may only have been tested with `common-core:1.x`. If `2.1` removes a method that `library-a` calls, the application can fail at runtime. In that case, the build resolved the conflict according to default rules, yet the product's compatibility policy remains unsatisfied.

Consequently, after a version is selected, review:

- The library's release notes and compatibility notes.
- The version range supported by the vendor.
- Tests for the application and dependent modules.
- Compatibility between the compile classpath and runtime classpath.
- Security patches and version support lifetimes.

## 4. Distinguishing version requests, constraints, and resolution rules

In Gradle, the following concepts serve distinct roles:

| Concept | Role |
|---|---|
| Version request | The version or version range requested by a dependency declaration. |
| Dependency constraint | Places limits or preferences on a module's version; a constraint alone does not add the dependency to the graph. |
| Platform/BOM | Provides a set of dependency constraints so modules use consistent versions. |
| Resolution strategy/rule | Customizes how Gradle selects components during graph resolution. |
| Dependency lock | Records resolved versions so subsequent builds use the same result according to lock state. |
| Dependency verification | Checks downloaded artifacts against configured checksums or signatures; not a version selection mechanism. |

A dependency declares a needed library; a constraint guides that library's version; a platform groups multiple constraints; a resolution rule intervenes in the selection process; a lock preserves an approved result. Verification adds integrity and provenance checks for artifacts.

## 5. Using dependency constraints to guide versions

Constraints allow describing acceptable or desired versions without necessarily adding the module as a direct dependency.

Groovy DSL example:

```groovy
dependencies {
    implementation 'org.example:library-a:2.0'

    constraints {
        implementation('org.example:common-core:2.1') {
            because 'Modules in the application have been tested against common-core 2.1'
        }
    }
}
```

The `common-core:2.1` constraint participates in selection when that module appears in the graph. If no dependency pulls `common-core` into the graph, this constraint does not add it to the classpath by itself.

### 5.1. Rich version constraints

Gradle supports rich version declarations with varying levels of requirement:

- `require`: requires a version or version range; other requests can cause the result to be upgraded within an appropriate scope.
- `prefer`: states a desired version when no stronger requirement exists.
- `strictly`: strictly limits the result to a version or version range; if constraints cannot be satisfied simultaneously, resolution may fail.
- `reject`: excludes a version or version range from the acceptable set.

For example:

```groovy
dependencies {
    implementation('org.example:common-core') {
        version {
            strictly '[2.1, 2.3['
            prefer '2.2'
            reject '2.1.1'
        }
    }
}
```

In this example, the strict range accepts versions from `2.1` up to (but excluding) `2.3`, prefers `2.2`, and rejects `2.1.1`. Version range syntax uses square brackets or parentheses/reversed brackets to express inclusive or exclusive bounds.

Constraints can be declared separately:

```groovy
dependencies {
    constraints {
        implementation('org.example:common-core') {
            version {
                strictly '2.2'
            }
            because 'This version has been verified compatible in the product'
        }
    }
}
```

`strictly` is helpful when the product permits only a specific version or range. However, a strict constraint can fail the build when another dependency requests a version outside the range. That is a conflict signal to address rather than something to relax automatically before understanding why.

### 5.2. `prefer` is not version pinning

`prefer` expresses a desired choice, not a guarantee that the version will always be used. A stronger requirement or constraint can cause Gradle to choose another version. If the goal is a hard lock, consider `strictly` or dependency locking rather than treating `prefer` as a pin command.

## 6. Managing versions with platforms and BOMs

When multiple modules use a group of libraries with coupled versions, declaring individual constraints separately becomes hard to maintain. Platforms help centralize version policy.

In Gradle, a platform typically provides dependency constraints. The Java ecosystem also uses BOMs (Bills of Materials) to publish recommended or mutually compatible library versions.

Example importing a BOM:

```groovy
dependencies {
    implementation platform('org.example:example-bom:5.0.0')

    implementation 'org.example:client-core'
    implementation 'org.example:client-http'
    testImplementation 'org.example:client-test'
}
```

When the BOM defines constraints for those modules, Gradle can use the BOM-managed versions without repeating the version on each dependency. A BOM does not necessarily cover every module; if a module is not managed by the BOM, you must declare a version or another constraint.

### 6.1. `platform` and `enforcedPlatform`

`platform(...)` brings the platform's constraints into the graph under standard rules. Those constraints participate in version resolution alongside other requests.

`enforcedPlatform(...)` applies the platform's versions more forcefully and can affect consumers of a library if exported via dependency metadata. This can be useful for an application needing a fixed set of versions, but use caution in shared libraries because it can impose choices on consuming projects.

For example:

```groovy
dependencies {
    implementation enforcedPlatform('org.example:example-bom:5.0.0')
}
```

Do not use `enforcedPlatform` merely to "ensure build stability" without evaluating its impact on other dependencies. For libraries, a regular platform or well-designed dependency constraints are usually more flexible.

### 6.2. Creating an internal platform

A team can create a Gradle project using the `java-platform` plugin to manage aligned versions across an organization:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'org.example:common-core:2.2.0'
        api 'org.example:logging-api:4.1.0'
        api 'org.example:json-codec:3.5.0'
    }
}
```

Application projects can import this platform:

```groovy
dependencies {
    implementation platform(project(':dependency-platform'))
    implementation 'org.example:common-core'
    implementation 'org.example:logging-api'
}
```

An internal platform lets you change version policy in one place and clarifies the set of libraries verified together. When upgrading versions, the team can run tests for modules using the platform before releasing a new platform version.

## 7. Using `force` and resolution rules in a controlled way

Gradle provides resolution strategies to intervene in dependency selection. These mechanisms carry significant power, yet can obscure the cause of conflicts or override metadata published by libraries.

### 7.1. `force`

You can force a configuration to use a specific version:

```groovy
configurations.configureEach {
    resolutionStrategy.force 'org.example:common-core:2.2.0'
}
```

`force` can be useful as a temporary measure when applying a patch or dealing with a dependency whose metadata has not been updated. However, it can override selections expected by other dependencies. A passing build does not guarantee the forced version is compatible with every consumer.

If using `force`, document the reason, configuration scope, owner, and removal criteria. Prefer constraints or platforms so the policy remains clearly visible in dependency metadata.

### 7.2. `eachDependency`

`eachDependency` lets you alter the requested version during resolution:

```groovy
configurations.configureEach {
    resolutionStrategy.eachDependency { details ->
        if (details.requested.group == 'org.example' &&
            details.requested.name == 'common-core') {
            details.useVersion '2.2.0'
            details.because 'Align common-core per platform policy'
        }
    }
}
```

A rule may apply more broadly than intended if its condition is not tight enough. Check the exact group, module, and configuration, and use `because` to explain the decision.

### 7.3. Component selection rules

Component selection rules allow rejecting a version during selection, such as rejecting releases with unacceptable statuses or known-bad releases.

```groovy
configurations.configureEach {
    resolutionStrategy.componentSelection {
        all { selection ->
            if (selection.candidate.version == '2.1.1') {
                selection.reject('This version has a confirmed bug')
            }
        }
    }
}
```

This is a simple rule example. In practice, you may need to inspect component metadata, status schemes, or repository information. The broader a rule is, the higher the risk of preventing valid versions from being selected; limit it by module and document the reason.

### 7.4. Module replacement and dependency substitution

Sometimes a conflict is not between two versions of the same module, but occurs because a new module replaces an old module or because a team wants to substitute an external dependency with an internal project.

Gradle provides module replacement and dependency substitution APIs. They let you express that an old module has been replaced by another, or redirect a dependency request to a different component. This is a decision about component identity in the graph, not merely picking a higher version number.

For example, substitution in build logic can redirect a module to a project:

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.example:common-core')
            using project(':common-core')
    }
}
```

When using substitution, ensure the substitute project provides the right API and variants for consumers. Otherwise, the build may fail at compile or runtime even though the graph selected the component according to the rule.

## 8. Capability conflicts and version alignment

Not every conflict is a version conflict on the same module. Two modules with different coordinates can both declare that they provide the same capability. For example, two implementations of the same logging backend may both provide a "logging backend" capability. If both appear together, Gradle may report a capability conflict.

Capabilities describe the functionality a component provides. When components conflict on capability, choose the appropriate implementation or configure metadata to express replacement relationships.

Another concern is version alignment. Multiple modules belonging to the same library or release train may need to share the same version. For example, `client-core`, `client-json`, and `client-http` are released under a single version. If the graph selects mismatched versions among these modules, compatibility errors can occur.

A platform/BOM is a common way to align modules in the same release train. Gradle also supports dependency constraints and alignment through metadata/rules to ensure related modules are selected within the same version group.

Do not force all modules to have the same version number simply because they share digits, as they may belong to different release trains. Alignment must be based on compatibility relationships defined by the vendor or organization.

## 9. Dependency locking to keep resolution results stable

Constraints define acceptable or preferred versions. Dependency locking records the actual resolved versions for configurations where locking is enabled. These two tools complement each other.

Enable dependency locking:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then run a resolution task covering the configurations to be locked and ask Gradle to write lock state:

```bash
./gradlew dependencies --write-locks
```

Gradle creates or updates lockfiles for the resolved configurations. Lock state should be committed alongside source code so subsequent builds use the recorded versions.

When intentionally upgrading a dependency, the team can re-run with `--update-locks` for the target module:

```bash
./gradlew dependencies --update-locks org.example:common-core
```

After updating, inspect the lockfile diff, run tests, and review changes before committing. Do not automatically regenerate the entire lockfile on every routine build, as doing so defeats the purpose of controlling dependency changes.

Dependency locking is especially helpful when using dynamic versions or version ranges, though it does not replace a sound version policy. It preserves resolved results; the team still needs to decide when and why versions are allowed to upgrade.

## 10. Dynamic versions and metadata caching

Gradle supports dynamic version declarations, for example:

```groovy
dependencies {
    implementation 'org.example:common-core:2.+'
}
```

Gradle locates a matching version according to repository metadata. When a new release is published, the same build file may resolve to a different version after the cache expires or is refreshed. This is useful in some experimental workflows, but can make builds less reproducible.

You can adjust dynamic version cache durations:

```groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
}
```

For changing modules—such as snapshots or modules whose contents change under the same version—Gradle also has a separate cache setting:

```groovy
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor 5, 'minutes'
}
```

Shortening cache durations causes Gradle to check metadata more frequently and can increase repository traffic. Longer cache durations keep builds fast and stable over a window of time, though they can delay picking up updates. Policies should reflect team goals and repository types.

When you need to check for fresh metadata, you can run:

```bash
./gradlew build --refresh-dependencies
```

This command tells Gradle to refresh the dependency cache. It does not upgrade dependencies if declarations or constraints disallow it, nor does it replace dependency locking.

## 11. How Maven and Ant handle conflicts

Version selection policies differ across build tools. When migrating projects or reading legacy builds, do not assume Gradle and Maven pick the same version solely because they share the same dependency declarations.

### 11.1. Maven dependency mediation

Maven uses dependency mediation to pick a single version when multiple dependency branches request the same artifact. The standard rule is **nearest definition**: the version found at the shallower depth from the root project takes precedence. If two versions are at the same depth, declaration order in the POM can decide the selection.

For example:

```text
application
├── library-a
│   └── common-core:1.4       (depth 2)
└── library-b
    └── helper
        └── common-core:2.1   (depth 3)
```

In this example, Maven may select `common-core:1.4` because it is closer to the root project, even though `2.1` has a higher version number. This differs from Gradle's default conflict resolution, which generally chooses the highest version among normal requests.

Maven can manage versions centrally through `dependencyManagement`:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>common-core</artifactId>
      <version>2.2.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`dependencyManagement` defines a default version for a dependency when the module is declared; it does not add the dependency to the project by itself. Maven also supports importing BOMs with `type` set to `pom` and `scope` set to `import` to share a version management set.

### 11.2. Enforcer and convergence checks in Maven

The Maven Enforcer Plugin provides rules like `dependencyConvergence` to detect cases where dependency branches request different versions. This rule helps teams catch inconsistent graphs rather than silently accepting mediation results.

Illustrative configuration example:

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

This rule can fail the build when multiple versions are detected in the graph. The team must then manage versions via `dependencyManagement`, BOMs, exclusions, or appropriate dependency upgrades.

### 11.3. Ant and manual classpaths

Ant lacks a standard dependency resolution model like Maven or Gradle. Projects typically download JARs, place them in a `lib` directory, and construct classpaths via `path`, `fileset`, or properties.

For example:

```xml
<path id="application.classpath">
  <fileset dir="lib">
    <include name="*.jar"/>
  </fileset>
</path>
```

If the `lib` directory contains multiple JARs providing classes with the same name, the outcome can depend on classpath order and how the classloader looks up classes. Build maintainers must manually decide which JARs to keep, remove old versions, and inspect the dependency graph with supplementary tools if necessary.

## 12. Tools for observing and investigating selected versions

Do not guess actual versions from `dependencies` lines in a build script. Inspect the resolution result of the specific configuration.

### 12.1. Viewing the dependency tree

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

This command prints the dependency tree of `runtimeClasspath`. You can substitute `compileClasspath`, `testRuntimeClasspath`, or the configuration you need to investigate.

### 12.2. Finding why a module was selected

```bash
./gradlew dependencyInsight \
  --dependency common-core \
  --configuration runtimeClasspath
```

`dependencyInsight` shows which branches request the module, which versions were replaced, and the selection reasons. This is typically the most helpful command when an unexpected version appears.

On Windows PowerShell, you can write it on one line:

```powershell
.\gradlew.bat dependencyInsight --dependency common-core --configuration runtimeClasspath
```

### 12.3. Failing on conflicts instead of automatically selecting the highest version

In some projects, teams want the build to stop when the same module is requested at multiple versions. You can enable:

```groovy
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

Gradle will then report a conflict error for the team to handle through constraints, platforms, or dependency updates. This fits projects seeking tight control, though it can immediately fail existing builds that previously resolved graphs automatically. Adopt it deliberately and prepare to resolve pre-existing conflicts.

### 12.4. Corresponding Maven commands

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:common-core
```

The `dependency:tree` command lets you view dependency paths and versions in the Maven graph. It can be paired with the Enforcer Plugin to verify convergence or version policies.

## 13. Building a version selection policy for a project

A practical policy should be defined at the project or organization level rather than relying on individual developers adding `force` whenever a build breaks.

### 13.1. Choosing version management sources

You can use one or a combination of the following mechanisms:

- **Version catalog:** centralizes aliases and version declarations to keep build scripts readable. A catalog does not replace dependency constraints or locking by itself.
- **Platform/BOM:** manages related versions and alignment across modules.
- **Dependency constraints:** sets limits, preferred versions, or strict versions for modules.
- **Dependency locking:** records approved resolution results.
- **Resolution rules:** handles intentional exceptions such as module replacements or rejecting problematic versions.

Do not confuse a version catalog with a lockfile. A catalog describes versions declared by build authors; a lockfile records the actual versions resolved for configurations with locking enabled.

### 13.2. Upgrade rules

The team should agree on:

1. Who can propose and approve dependency upgrades?
2. Should single versions or an entire platform/BOM be upgraded?
3. Which release notes, compatibility matrices, and security advisories must be reviewed?
4. Which tests must run before updating lockfiles?
5. Is testing needed on the lowest Java runtime supported by the product?
6. If a regression is found, which version should be rolled back to and how?

Upgrading dependencies should be a reviewed change accompanied by a lockfile diff and test results. Avoid letting CI resolve new dynamic versions on its own and produce different results without reviewed changes in the repository.

### 13.3. Handling security vulnerabilities

When a scanner reports a vulnerable dependency, identify the module and version actually present in the runtime graph, not just directly declared versions. Transitive dependencies can bring vulnerable versions into the application.

A remediation workflow should include:

- Identifying affected configurations and artifacts containing the module.
- Using `dependencyInsight` or `dependency:tree` to find the branches pulling the module into the graph.
- Identifying a patched version and the compatibility range of consumers.
- Updating the direct dependency, platform/BOM, or constraint in the appropriate place.
- Running tests, verifying runtime behavior, and updating lock state if dependency locking is in use.
- Recording the rationale and tracking exceptions if immediate upgrading is not possible.

Do not force the newest version solely based on version number. The patched version must be compatible with dependent libraries and the runtime supported by the product.

## 14. Example: standardizing a transitive dependency

Suppose `library-a` and `library-b` pull in two different versions of `common-core`. The team has tested version `2.2.0` across the entire application and wants to use that same version.

A configuration can use an internal platform:

```groovy
dependencies {
    implementation platform(project(':dependency-platform'))
    implementation 'org.example:library-a:2.0'
    implementation 'org.example:library-b:3.0'
    implementation 'org.example:common-core'
}
```

In the `dependency-platform` project:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api('org.example:common-core:2.2.0') {
            because 'Confirmed compatible with library-a and library-b'
        }
    }
}
```

Next, the team can inspect resolution:

```bash
./gradlew dependencyInsight \
  --dependency common-core \
  --configuration runtimeClasspath
```

If `2.2.0` is selected, continue testing the application and inspect metadata of consuming dependencies. A platform unifies selection, yet does not prove compatibility. If a library supports only `1.x`, the new constraint can expose an incompatibility, requiring upgrading that library or choosing another version that satisfies all requirements.

## 15. Key takeaways

- Version conflicts occur when multiple branches request different versions of the same module or when components conflict on capabilities.
- Gradle defaults to selecting the highest version in ordinary module conflicts; that does not prove the newest version is compatible with every consumer.
- Dependency constraints participate in selection without adding dependencies to the graph on their own.
- `prefer`, `require`, `strictly`, and `reject` express different levels of constraint; choose the exact intended semantics rather than using them interchangeably.
- Platforms/BOMs help manage and align groups of dependencies with coupled versions.
- `force` and resolution rules are powerful intervention tools; limit their scope, document the reason, and test thoroughly.
- Dependency locking preserves approved resolution results; dependency verification checks artifact integrity and solves a different problem.
- Maven typically uses nearest definition in dependency mediation; Ant typically requires manual classpath management.
- `dependencies`, `dependencyInsight`, and `mvn dependency:tree` reveal the actual graph instead of guessing from build files.
- Selection policies must balance compatibility, security, reproducibility, and a reviewed upgrade workflow.

A version selection policy turns conflict resolution from an implicit tool decision into readable, controllable, and verifiable rules. When a project combines constraints, platforms/BOMs, locking, and dependency analysis tools for their intended purposes, the team can upgrade libraries more safely, detect conflicts early, and maintain consistent classpaths across developer workstations, CI, and production runtime environments.
