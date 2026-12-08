# Differences in Conflict Resolution Principles Between Maven and Gradle

A Java application typically uses many libraries, and each library can depend on other libraries. When two dependency branches request different versions of the same library, the build tool must decide which version is placed on the classpath. That situation is called a **dependency version conflict**.

Both Maven and Gradle resolve dependency conflicts, but their default principles differ. Maven uses the *nearest definition* mechanism: prioritizing the version declared on the shortest path from the current project; if multiple versions sit at the same depth, declaration order decides. Gradle defaults to selecting the highest version among requested versions for the same module, after applying active constraints and rules.

This difference can cause the same dependency tree to produce different classpaths when switching build tools. To control the outcome, you need to understand how each tool selects versions, how to declare version management rules, and how to read dependency reports to trace causes.

## 1. What is a dependency version conflict?

Suppose the `shop-app` application uses two libraries:

- `reporting-library` depends on `json-core:2.0`.
- `storage-library` depends on `json-core:3.0`.

The application may also directly declare another version of `json-core`. When the build tool resolves the runtime classpath, it must determine which version is used for that module.

```mermaid
flowchart TD
    A["shop-app"] --> B["reporting-library"]
    A --> C["storage-library"]
    A --> D["json-core:1.0"]
    B --> E["json-core:2.0"]
    C --> F["json-core:3.0"]
```

The graph above shows three branches simultaneously requesting different versions of a single library. The build tool must apply its rules to produce a usable dependency graph result.

### 1.1. Why can the same library have multiple versions?

Common causes include:

- Two independent libraries were developed against different dependency versions.
- One library was upgraded, while another's transitive dependency was not upgraded in sync.
- The application directly declares an older version while another library needs a newer version.
- A BOM or dependency constraint manages a version in one scope, while another module declares its own version.
- The dependency graph shifts when adding a new plugin, module, or library.

A transitive dependency is a dependency pulled in through another dependency. A developer might declare only two high-level libraries, yet the final classpath contains dozens of transitive libraries.

### 1.2. Version conflicts differ from missing dependency errors

Two situations must be distinguished:

- **Missing dependency:** a required library is absent from the configuration/classpath, causing resolution failure or compile/runtime class-not-found errors.
- **Version conflict:** multiple dependencies request different versions of the same module/artifact; the build tool must select or reject a version according to its rules.

Successfully selecting one version does not guarantee binary or behavioral compatibility. For instance, a library may have removed a method called by an older dependency. The build still resolves successfully, yet the application may fail with `NoSuchMethodError` at runtime. Therefore, conflict resolution is a classpath management step; verifying compatibility still requires appropriate tests.

## 2. Maven: the Nearest Definition principle

Maven uses dependency mediation to pick a version when the same artifact appears multiple times in the dependency tree. The default rule is known as **nearest definition** — the version with the shortest path from the current project is chosen.

Depth is measured from the project being built:

- Dependencies declared directly by the project are at depth 1.
- Dependencies of a direct dependency are at depth 2.
- Dependencies of that transitive dependency are at depth 3, and so on.

If two versions are at the same depth, Maven picks the version encountered first in declaration order within the POM/respective branch.

### 2.1. Example: a direct version beats a transitive version

Suppose `shop-app` declares:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>json-core</artifactId>
        <version>1.0</version>
    </dependency>

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>reporting-library</artifactId>
        <version>2.0</version>
    </dependency>
</dependencies>
```

Suppose `reporting-library:2.0` has a transitive dependency:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>json-core</artifactId>
    <version>3.0</version>
</dependency>
```

Abbreviated dependency tree:

```text
shop-app
├── json-core:1.0                         (depth 1)
└── reporting-library:2.0
    └── json-core:3.0                     (depth 2)
```

Maven selects `json-core:1.0` because it is closer to the project. Version `3.0` is deeper and is therefore omitted from the mediated classpath.

This can be surprising: the selected version is not necessarily the highest version. If `reporting-library` actually requires an API available only in `json-core:3.0`, the application may fail to compile or run. In that case, the team must manage versions intentionally, check compatibility, and inspect the dependency tree.

### 2.2. Example: two versions at the same depth

Suppose the application declares two direct libraries:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>reporting-library</artifactId>
        <version>2.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>storage-library</artifactId>
        <version>4.0</version>
    </dependency>
</dependencies>
```

Suppose each library depends on `json-core`, with one branch requesting `2.0` and the other requesting `3.0`:

```text
shop-app
├── reporting-library:2.0
│   └── json-core:2.0                 (depth 2)
└── storage-library:4.0
    └── json-core:3.0                 (depth 2)
```

Both versions are at the same depth. Maven selects the version encountered first in dependency declaration order. If you swap the order of those two top-level dependencies in the POM, the mediation result in an equal-depth tie can change.

This is why you should not rely on incidental declaration order to manage shared library versions. When a version needs to be standardized, declare an explicit rule using `dependencyManagement` or a BOM.

### 2.3. `dependencyManagement` controls versions

`dependencyManagement` lets a POM manage the version, scope, type, and certain attributes of dependencies when they are declared in the project or appear transitively. An entry in `dependencyManagement` **does not by itself add the library to the classpath**.

For example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>json-core</artifactId>
            <version>3.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>reporting-library</artifactId>
        <version>2.0</version>
    </dependency>
</dependencies>
```

In this example, `reporting-library` remains the directly declared dependency. Version `json-core:3.0` is managed for the transitive dependency matching the entry in dependency management. If you want to use `json-core` directly in source code, the project still needs to declare it under `<dependencies>`.

If a dependency is declared directly with its own version, that explicit version in the declaration may be used instead of the managed version. Therefore, avoid letting child modules declare arbitrary versions when a parent POM already provides shared management rules.

### 2.4. Parent POMs and BOMs

A parent POM can manage versions for child modules using `dependencyManagement`. A BOM (Bill of Materials) is a POM that centralizes a list of compatible dependency versions. A project can import a BOM using `type` as `pom` and `scope` as `import`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>5.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

After importing the BOM, the project can declare dependencies managed by the BOM without repeating the version on each entry:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>json-core</artifactId>
    </dependency>
</dependencies>
```

A BOM helps modules across the same system use a coordinated set of versions. It does not automatically add every library in the BOM to the classpath; a project receives only the dependencies it actually declares or pulls in through the dependency graph.

### 2.5. Exclusions and scopes affect the dependency tree

Maven allows removing a transitive dependency on a branch using `<exclusions>`:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>reporting-library</artifactId>
    <version>2.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>json-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion applies to the declared dependency branch, rather than deleting an artifact across the entire project regardless of where it was introduced. If another branch still pulls `json-core` in, that dependency can still appear in the graph.

Scopes such as `compile`, `provided`, `runtime`, and `test` affect whether a dependency is propagated transitively and whether it appears on different classpaths. When comparing conflicts, inspect the exact dependency tree and scope of interest, especially when errors occur only at application runtime or during testing.

## 3. Gradle: selecting the highest version by default

Gradle resolves version conflicts by module. When multiple dependencies request different versions of the same module, the default rule is to select the highest usable version, after taking into account constraints and resolution rules applicable to that configuration.

In Gradle, a module is typically identified by `group` and `name`; `version` is the module's version attribute. Metadata from Maven POMs, Gradle Module Metadata, or other repositories can provide additional information about dependencies and variants.

### 3.1. Example: higher transitive dependency version is selected

Suppose `shop-app` has `build.gradle`:

```groovy
dependencies {
    implementation 'com.example:json-core:1.0'
    implementation 'com.example:reporting-library:2.0'
}
```

Suppose `reporting-library:2.0` requests `com.example:json-core:3.0`. When Gradle resolves `runtimeClasspath`, the requests are:

```text
shop-app
├── json-core:1.0
└── reporting-library:2.0
    └── json-core:3.0
```

Gradle defaults to selecting `json-core:3.0`, because it is the higher version among requests for the same module. Dependency depth does not cause the direct version `1.0` to win automatically as under Maven's nearest definition rule.

This can help the application receive bug fixes or newer APIs, yet it can also introduce behavioral changes. "Highest" does not mean "most compatible". If a higher-level library is not yet compatible with the newer version, adjust the dependency or deliberately restrict the version using constraints.

### 3.2. Constraints control version ranges

Gradle supports dependency constraints to specify a version for a module without necessarily adding that module to the dependency graph:

```groovy
dependencies {
    implementation 'com.example:reporting-library:2.0'

    constraints {
        implementation('com.example:json-core') {
            version {
                strictly '2.5'
            }
            because 'The application is validated against json-core 2.5.'
        }
    }
}
```

The `strictly '2.5'` constraint requires a version strictly matching `2.5`. If another dependency requires a version incompatible with the constraint, Gradle can fail resolution instead of silently picking a version that violates the requirement.

A constraint is not an ordinary dependency declaration. If no dependency pulls `json-core` into the graph, a standalone constraint does not cause the library to appear on the classpath.

### 3.3. Distinguishing `require`, `prefer`, `strictly`, and `reject`

Gradle rich version constraints allow expressing intent more clearly:

```groovy
dependencies {
    constraints {
        implementation('com.example:json-core') {
            version {
                require '[2.0, 4.0)'
                prefer '3.1'
                reject '3.0.0-rc1'
            }
        }
    }
}
```

General meanings:

- `require`: defines the minimum or acceptable version or range under version constraint rules.
- `prefer`: states a preferred version when other requirements permit.
- `strictly`: strictly limits allowed versions; if unsatisfiable, resolution fails.
- `reject`: excludes unacceptable versions.

The example above illustrates syntax and intent. When multiple constraints interact, Gradle combines them to find a version satisfying the conditions; `prefer` cannot override a conflicting strict constraint.

### 3.4. Platforms and BOMs in Gradle

Gradle can consume a Maven BOM as a platform to manage related versions:

```groovy
dependencies {
    implementation platform('com.example:platform-bom:5.0')

    implementation 'com.example:json-core'
    implementation 'com.example:xml-core'
}
```

`platform(...)` introduces dependency constraints from the BOM into the graph to coordinate versions. If constraints must be applied in a stronger enforced mode, Gradle provides `enforcedPlatform(...)`; this usage can force versions for related dependencies and affect consumers when a module is published. Use it only when you genuinely want to impose versions as a policy.

A dedicated Gradle platform can be created to manage internal dependencies. This helps multiple modules share a version set instead of declaring scattered versions.

### 3.5. `force` and resolution strategy

Gradle allows forcing a version via resolution strategy:

```groovy
configurations.configureEach {
    resolutionStrategy {
        force 'com.example:json-core:2.5'
    }
}
```

`force` is a blunt measure applied directly to a configuration's resolution. It can quickly resolve a conflict, yet it can also override requirements from other dependencies without clearly expressing the compatibility contract in module metadata.

In long-lived projects, prefer dependency constraints or platforms/BOMs to express shareable and explainable version policies. Reserve `force` for deliberate exceptions with documented reasons and verification tests.

### 3.6. A version catalog does not resolve conflicts by itself

A Gradle Version Catalog (`libs.versions.toml`) centralizes aliases and versions used in declarations:

```toml
[versions]
jsonCore = "3.1.0"

[libraries]
json-core = { module = "com.example:json-core", version.ref = "jsonCore" }
```

Build scripts can reference the corresponding aliases. A version catalog helps avoid repeating coordinate strings and keeps declarations consistent across modules. However, a catalog is not a mechanism that locks the entire dependency graph. Transitive dependencies can still request other versions, and Gradle still applies conflict resolution rules alongside active constraints and rules.

## 4. Direct comparison of Maven and Gradle

| Aspect | Maven | Default Gradle |
|---|---|---|
| Mediation principle | Nearest definition | Selects highest version among matching requests |
| Priority of lower-version direct dependency | Typically beats deeper transitive dependencies | Does not win solely because it is directly declared |
| Equal depth | First declared dependency wins | Chosen by version rules and constraints, not shortest path |
| Centralized version management | `dependencyManagement`, parent POM, BOM | Dependency constraints, platform/BOM, version catalog for declarations |
| Removing transitive dependencies | `<exclusions>` on the branch | `exclude` on the appropriate dependency/configuration |
| Inspecting results | `dependency:tree`, effective POM | `dependencies`, `dependencyInsight` |
| Locking results | Typically manages versions in POM/BOM and checks convergence with plugins | Dependency locking records selected versions per configuration |

Both tools allow customizing outcomes. The comparison table describes common default behavior; when a project uses plugins, rules, constraints, BOMs, or special metadata, actual outcomes must be verified through the build's own reports.

### 4.1. Same dependency tree, different results

Revisit this scenario:

```text
app
├── core:1.0
└── feature:2.0
    └── core:3.0
```

| Tool | Reason | Selected version |
|---|---|---|
| Maven | `core:1.0` at depth 1 is closer than `core:3.0` at depth 2 | `1.0` |
| Gradle | `3.0` is the higher version among satisfiable default requests | `3.0` |

When migrating a project from Maven to Gradle, do not assume the runtime classpath will stay the same merely because declared dependencies in the build files share identical coordinates and versions. Inspect the dependency tree after migrating, especially for foundational libraries such as logging, JSON, HTTP clients, database drivers, and frameworks.

### 4.2. Differences in module/artifact identity

Maven typically identifies an artifact by `groupId`, `artifactId`, `type`, and `classifier` (with `version` specifying the version). Gradle uses module coordinates such as `group:name:version`, alongside a richer variant/capability model when metadata supports it.

Therefore, not every conflict is two versions of the same simple coordinates. Two differently named modules can provide the same capability in Gradle, in which case Gradle may report a capability conflict. That is a different situation from a version conflict on the same module and must be resolved by choosing the appropriate implementation/capability.

## 5. How to check which version Maven selected

Do not guess the selected version by reading a single dependency line in a POM. Inspect the dependency tree after Maven has applied mediation.

### 5.1. `dependency:tree`

Run:

```bash
mvn dependency:tree
```

To filter for a specific dependency:

```bash
mvn dependency:tree -Dincludes=com.example:json-core
```

You can use `-Dverbose` to also show nodes omitted by mediation:

```bash
mvn dependency:tree -Dverbose -Dincludes=com.example:json-core
```

Illustrative output:

```text
com.example:shop-app:jar:1.0
+- com.example:json-core:jar:1.0:compile
\- com.example:reporting-library:jar:2.0:compile
   \- (com.example:json-core:jar:3.0:compile - omitted for conflict with 1.0)
```

In this example, the direct dependency `1.0` is kept; `3.0` is omitted because it conflicted with the mediated version.

### 5.2. Viewing the effective POM

The effective POM includes configurations inherited from parents, profiles, and dependency management after Maven merges them:

```bash
mvn help:effective-pom
```

When you suspect a parent POM or BOM is managing a version, view the effective POM to determine the version actually applied. The effective POM shows merged configuration; the dependency tree remains the right place to inspect paths and mediation outcomes of the dependency graph.

### 5.3. Checking dependency convergence

The Maven Enforcer Plugin has a `dependencyConvergence` rule to detect when the dependency tree contains paths requesting different versions of the same artifact. This rule helps teams proactively handle discrepancies rather than accepting an accidental nearest version.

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

The rule can fail the build when multiple versions are detected, even though Maven could still mediate a classpath. The goal is to compel the team to make explicit version decisions. Depending on the project, you may need to configure exclusions or scope the rule appropriately.

## 6. How to check which version Gradle selected

Gradle provides the `dependencies` task to inspect the dependency tree per configuration and `dependencyInsight` to explain why a version was selected.

### 6.1. Viewing the dependency tree per configuration

For example, viewing the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Viewing the compile classpath:

```bash
./gradlew dependencies --configuration compileClasspath
```

In a multi-module project, you can specify the project path:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
```

Different configurations can resolve different dependency graphs. If an error occurs when running the application, inspect `runtimeClasspath`; if a compile error occurs, inspect `compileClasspath`; if a test error occurs, inspect the relevant test configuration such as `testRuntimeClasspath`.

### 6.2. Using `dependencyInsight`

This command focuses on a single module and explains why its version was selected:

```bash
./gradlew dependencyInsight \
    --dependency json-core \
    --configuration runtimeClasspath
```

On PowerShell, you can write it on one line:

```powershell
.\gradlew.bat dependencyInsight --dependency json-core --configuration runtimeClasspath
```

The output can tell you whether the version was selected by conflict resolution, a constraint, a forced rule, or which dependency paths requested that version. This is typically the first tool to run when a dependency is unexpectedly upgraded or downgraded.

### 6.3. Understanding selection reasons

Gradle can display selection reasons such as:

- `By conflict resolution`: multiple versions were requested and Gradle chose a version by conflict resolution rules.
- `By constraint`: a dependency constraint influenced the outcome.
- `Forced`: the version was forced by a resolution strategy.
- `Selected by rule`: a resolution rule or component selection rule participated in selection.
- `By ancestor`: a dependency constraint/selection from an ancestor in the graph had an effect.

Exact details depend on the Gradle version and metadata type. Read both the requested and selected sections to see which dependency requested which version, rather than looking only at the final version line.

### 6.4. Viewing the dependency graph in a build scan

If your organization permits Gradle Build Scans, the report can provide a more visual view of the dependency graph and selection reasons. Depending on configuration, scans may send build data to an external service; follow your organization's data policies before publishing scans, especially for private repositories or sensitive information.

## 7. Corresponding version management mechanisms

Maven and Gradle both have ways to manage versions centrally, though their structures and semantics are not identical.

| Need | Maven | Gradle |
|---|---|---|
| Managing versions across modules | Parent POM and `dependencyManagement` | Convention plugins, platforms, dependency constraints |
| Importing a version set from a BOM | Importing a BOM inside `dependencyManagement` | `platform(...)` or `enforcedPlatform(...)` |
| Setting a version without adding a dependency | `dependencyManagement` entry | Dependency constraint |
| Removing a transitive dependency on a branch | `<exclusions>` | `exclude group/module` in the dependency declaration |
| Detecting non-convergent versions | Maven Enforcer `dependencyConvergence` | Dependency insight, constraints, and appropriate policies/plugins |
| Recording resolved versions | Explicit versions/BOMs and build management mechanisms | Dependency locking |

### 7.1. Maven: parent POM manages versions for child modules

A parent POM can define:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>json-core</artifactId>
            <version>3.1.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child module inheriting from the parent can declare:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>json-core</artifactId>
    </dependency>
</dependencies>
```

The version is taken from `dependencyManagement`. When multiple modules inherit from the parent, the team has one place to update versions and review impact.

### 7.2. Gradle: platforms or constraints manage versions

In Gradle, a platform module can publish constraints:

```groovy
plugins {
    id 'java-platform'
}

dependencies {
    constraints {
        api 'com.example:json-core:3.1.0'
        api 'com.example:xml-core:2.4.0'
    }
}
```

A project consuming the platform:

```groovy
dependencies {
    implementation platform(project(':dependency-platform'))
    implementation 'com.example:json-core'
    implementation 'com.example:xml-core'
}
```

The platform describes a shared set of versions/constraints. Application modules can declare dependencies without repeating versions. A platform should focus on dependencies that need coordination, backed by an upgrade policy and compatibility testing.

### 7.3. Dependency locking in Gradle

Dependency locking records resolved versions for configurations where locking is enabled. When the graph changes, the build can detect that the lock state no longer matches and require updating the lockfile according to workflow.

Example enabling locking for configurations:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Then create/update lock state using a command suited to the project, such as:

```bash
./gradlew build --write-locks
```

Locking makes builds use the recorded version results, yet does not replace constraint management or compatibility checks. When upgrading dependencies, review lockfile changes alongside source code and test changes.

## 8. Exclusions and dependency substitution: intentional use

When a library pulls in an unwanted dependency, you can remove it from that branch and declare a replacement version at the application level. However, exclusion should not be your first action before knowing whether the higher-level library actually needs that dependency.

### 8.1. Maven exclusion

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>reporting-library</artifactId>
    <version>2.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>json-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Then, if the application needs this dependency, declare a verified version in `dependencyManagement` or as a direct dependency.

### 8.2. Gradle exclusion

```groovy
dependencies {
    implementation('com.example:reporting-library:2.0') {
        exclude group: 'com.example', module: 'json-core'
    }

    implementation 'com.example:json-core:3.1.0'
}
```

An exclusion on a dependency declaration affects that branch. If the module is pulled in via another branch, it can still appear. Re-check `dependencyInsight` after making the change.

### 8.3. When are substitutions or rules needed?

Gradle provides dependency substitution and component metadata rules to replace modules or adjust metadata when needed. These are powerful tools useful when an old module is replaced by a new module or when repository metadata fails to describe relationships accurately. However, global rules can affect many configurations/projects; restrict their scope, document the reason, and test the graph after applying them.

Maven has different mechanisms such as `dependencyManagement`, exclusions, relocation metadata, and dependency management plugins. Do not try to force both build tools into identical syntax; translate the dependency management intent into the corresponding mechanism of the target tool.

## 9. When is selecting the highest version not enough?

Gradle defaults to selecting the higher version to resolve conflicts, yet a higher version may contain breaking changes. Maven's nearest definition can also keep an old version that fails to meet a higher-level library's requirements. Both cases require compatibility decisions based on library contracts.

Factors to examine:

- **Binary compatibility:** do classes and methods compiled against by consumers still exist with compatible signatures?
- **Source compatibility:** does source code still compile against the new API?
- **Behavioral compatibility:** have behavior, defaults, serialization, or error handling changed?
- **Runtime compatibility:** does the library require a different JDK or foundational dependency?
- **Security fixes:** does the older version have vulnerabilities fixed in the newer release?
- **Framework alignment:** is the version part of a set tested together by the framework/BOM?

Do not pick versions based solely on whether a number is larger or smaller. Read release notes/changelogs, verify requirements of consuming dependencies, and run tests against the final classpath.

### 9.1. Example of a runtime error despite successful build resolution

Suppose `reporting-library` was compiled against `json-core:2.x` and calls the method `JsonParser.parseLegacy(...)`. Gradle selects `json-core:3.x` due to the higher version. If `3.x` removed this method, the application might compile in some setups yet fail when that call path executes:

```text
java.lang.NoSuchMethodError:
    com.example.json.JsonParser.parseLegacy(...)
```

This error does not mean Gradle chose wrongly under its rules. It indicates that the resolved dependency graph is incompatible with the consuming library's expectations. You must choose a compatible version set, upgrade `reporting-library`, or adjust constraints/platforms after verification.

### 9.2. Upgrading dependencies as a group

When upgrading a foundational library, you should:

1. Identify every module using it and related transitive dependencies.
2. Check release notes, JDK requirements, and breaking changes.
3. Update the BOM/platform or `dependencyManagement` at the shared management point.
4. Re-resolve the graph across compile, runtime, and test configurations.
5. Run unit tests, integration tests, and relevant compatibility checks.
6. Review lockfiles/effective POMs and dependency reports before releasing.

## 10. Migrating a project from Maven to Gradle or vice versa

When migrating build tools, treat the dependency graph as part of build behavior. Copying dependency declarations is not enough to guarantee an identical classpath.

### 10.1. List resolved dependencies in the old build

With Maven:

```bash
mvn dependency:tree -Dverbose
```

Save direct dependencies, transitive dependencies, selected versions, omitted versions, and scopes. Inspect the effective POM to identify parents/BOMs managing versions.

### 10.2. Resolve the graph in the new build

With Gradle:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Then run `dependencyInsight` for critical libraries. Compare by module/artifact and corresponding configuration, not merely by total JAR count.

### 10.3. Handle differing versions deliberately

If Maven selected a closer version while Gradle selected a higher version, decide which version is appropriate based on compatibility and project policy. Use platforms/constraints/locking in Gradle or `dependencyManagement`/BOMs in Maven to record the decision. Do not add `force` or blanket exclusions merely to make two reports look identical.

### 10.4. Verify runtime classpath and tests

An identical compile classpath does not guarantee an identical runtime classpath. Scope/configuration mappings between Maven and Gradle can differ. Verify dependencies used when running the application, running tests, and in plugin/runtime integrations. Run tests using the new build's wrapper in a clean environment before considering the migration complete.

## 11. Workflow for investigating a version conflict

When encountering an error caused by a dependency conflict, follow this sequence:

1. Identify the conflicting module/artifact by `group`/`name` or `groupId`/`artifactId`.
2. Identify the affected configuration/classpath: compile, runtime, or test.
3. Print the dependency tree of that configuration.
4. Record all requested versions and the dependency paths pulling them in.
5. Identify which default rule or custom rule selected the current version.
6. Check compatibility requirements of consuming libraries.
7. Choose a centralized policy: Maven `dependencyManagement`/BOM or Gradle constraint/platform.
8. Use exclusions, `force`, or substitution only when there is a clear reason.
9. Re-resolve the graph and verify the selected version.
10. Run relevant tests to confirm the new classpath is compatible.

### 11.1. Maven scenario example

The application has a direct dependency `json-core:1.0`, while `reporting-library` requests `json-core:3.0`. The Maven tree shows `1.0` was selected because it sits at a shallower depth. If the application needs version `3.0` and compatibility has been verified, manage the version with `dependencyManagement` or declare the version intentionally directly, then re-verify with `dependency:tree -Dverbose`. If the older library is incompatible with `3.0`, upgrade the consuming library or select a compatible version set rather than merely forcing a version.

### 11.2. Gradle scenario example

The application declares `json-core:1.0`, yet `reporting-library` requests `3.0`. `dependencyInsight` reports `3.0` was selected by conflict resolution. If you want to fix it at `2.5`, add a `strictly '2.5'` constraint only after verifying all consumers are compatible. Re-run `dependencyInsight` to confirm the constraint took effect; if another dependency's requirement cannot be satisfied, resolve the conflict rather than loosening constraints arbitrarily.

## 12. Common misunderstandings

| Misunderstanding | Reality |
|---|---|
| Maven always picks the largest version | Maven defaults to nearest definition; at equal depth, the first declared dependency wins |
| Gradle always picks the direct dependency | Gradle defaults to the highest version per module and constraints, without prioritizing shorter paths |
| `dependencyManagement` automatically adds every library to the classpath | It manages dependency attributes; the project must still declare dependencies or receive them through the graph |
| A Gradle Version Catalog locks the entire graph | A catalog centralizes declared aliases/versions; the transitive graph still needs constraints/locking and resolution |
| Selecting a version means the library is compatible | Successful resolution only shows a graph could be chosen; API/runtime compatibility must be tested |
| An exclusion deletes the artifact from every branch | An exclusion typically applies to the configured dependency path; other branches can still bring the artifact in |
| `force` is the best way to manage versions | `force` can override requirements; platforms/constraints generally express policy more clearly |
| Compile classpath and runtime classpath are always identical | Scopes/configurations can produce different graphs; inspect the exact classpath causing the error |
| Identical dependency declarations in both build tools yield identical results | Mediation rules differ, so selected versions may differ |

## 13. Documenting a project's dependency policy

A multi-module project should have an easy-to-find place to manage key dependencies. In Maven, this is typically a parent POM/BOM and Enforcer rules. In Gradle, this can be a version catalog combined with platforms, constraints, and dependency locking.

Project documentation should state:

- Which foundational libraries are managed centrally.
- Which BOM/platform is the canonical version source.
- How to add new dependencies and when declaring a standalone version is permitted.
- How to inspect the dependency tree and explain selected versions.
- The workflow for handling version conflicts or breaking changes.
- How to update lockfiles/effective POMs and review changes.
- Any exceptions such as `force`, exclusions, or substitutions along with why they exist.

You do not need to force every dependency to a single version if modules or configurations have different requirements and the build tool supports them validly. What matters is that differences are intentionally designed, verified, and explainable.

Both Maven and Gradle resolve dependency conflicts to build a usable classpath, yet their default priorities differ: Maven relies on dependency proximity in the tree, whereas Gradle defaults to picking the highest version among satisfiable requests. Understanding this difference enables developers to predict outcomes when adding libraries, read the right dependency reports, manage versions with BOMs/platforms/constraints, and avoid runtime errors caused by selecting a version that is incompatible with its consumers.
