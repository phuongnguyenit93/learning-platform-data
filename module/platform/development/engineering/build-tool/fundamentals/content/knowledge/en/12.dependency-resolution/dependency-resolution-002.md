# Reading the Dependency Tree and Tracing the Path to a Library

A Java application typically uses many external libraries. You may declare only a few direct dependencies in a build script or `pom.xml`, yet when the build tool resolves them, it also fetches the libraries those dependencies require. As a result, the actual classpath can contain dozens or hundreds of modules that you never declared directly.

When a library appears in an application, the critical question is not just "is this library on the classpath?" but also "which dependency brought it in?". The dependency tree reveals direct and transitive relationships. From that tree, you can trace the path from the project to a specific library, understand why it was selected, identify its version and scope/configuration, and decide how to handle it if the library is unwanted or causes a conflict.

For example, a build script declares only `web-client`, but the dependency tree may look like this:

```text
my-app
└── web-client
    ├── http-core
    │   └── logging-api
    └── json-support
        └── logging-api
```

`logging-api` is a transitive dependency. There are two paths leading to the same module. The build tool resolves those requests and selects an appropriate version according to the tool's rules, configuration, and dependency metadata.

## 1. Direct dependencies and transitive dependencies

A **direct dependency** is a library explicitly declared by the project in its build script or POM. Gradle example:

```groovy
dependencies {
    implementation 'com.example:web-client:2.4.0'
}
```

Maven example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>web-client</artifactId>
    <version>2.4.0</version>
</dependency>
```

When `web-client` depends on `http-core` and `json-support`, those libraries can be brought into the graph without the project declaring each one individually. They are transitive dependencies of `my-app`.

```text
my-app
└── web-client:2.4.0                 (direct)
    ├── http-core:5.1.0              (transitive)
    │   └── logging-api:1.3.0        (transitive)
    └── json-support:3.2.0           (transitive)
        └── logging-api:1.2.0        (transitive)
```

The diagram above depicts the versions requested on each branch. It does not assert that both versions of `logging-api` end up on the runtime classpath. The build tool must resolve the conflict between those requests and usually selects a single version for the same module within a configuration.

### Why should you read transitive dependencies?

Transitive dependencies can affect:

- **Classpath:** which classes and resources are available to the application at compile time or runtime.
- **Artifact size:** which libraries are packaged with the application if the project's packaging format bundles dependencies.
- **Compatibility:** two libraries may request different API versions of the same module.
- **Security:** an indirect library may contain a vulnerable version.
- **Build time:** a larger graph can increase dependency resolution, download, and processing time.
- **Reproducibility:** changes in metadata or selected versions can alter the classpath even when project source code has not changed.

Do not promote every transitive dependency to a direct dependency just because you see it in the tree. Declare a dependency directly when your project's source code genuinely uses that library's API or when the project needs to control its version under an explicit policy.

## 2. What does a dependency tree represent?

A dependency tree is a hierarchical presentation of part of a dependency graph. Each branch indicates which dependency requests the next dependency.

For example:

```text
application
├── framework-web:4.2
│   ├── framework-core:4.2
│   │   └── logging-api:2.0
│   └── json-adapter:1.8
│       └── json-core:3.1
└── metrics-client:2.5
    └── logging-api:1.7 -> 2.0
```

Reading from top to bottom:

1. `application` declares `framework-web:4.2` and `metrics-client:2.5`.
2. `framework-web` requires `framework-core` and `json-adapter`.
3. `framework-core` requires `logging-api:2.0`.
4. `metrics-client` requests `logging-api:1.7`, but the final graph selects `2.0` for that module. The arrow in the diagram illustrates version replacement; actual display formatting depends on the build tool.

A dependency tree can show:

- Which root dependency brings a module into the graph.
- Direct or transitive paths leading to the module.
- Declared/requested versions and selected versions.
- The scope or configuration to which the dependency belongs.
- Certain version selection reasons, such as conflict resolution, constraints, rules, or platforms.
- Which dependencies are excluded, omitted, or outside the inspected configuration, depending on report verbosity.

### A dependency tree is not a list of every JAR on the machine

Results depend on the project, configuration, repositories, environment attributes, and active resolution rules. A library may appear in `runtimeClasspath` but not in `testRuntimeClasspath` of another module; a library may be required in tests but absent from production runtime.

Therefore, when investigating an error, inspect the exact configuration used by the failing task. Do not conclude that a library is "not in the project" merely because it does not appear in a different dependency tree.

## 3. Reading the dependency tree with Gradle

Gradle provides the `dependencies` task to print the dependency graph of a project configuration.

### Viewing configurations and dependencies

In a Gradle project with the Java plugin, run:

```shell
./gradlew dependencies
```

On Windows:

```powershell
.\gradlew.bat dependencies
```

This command prints dependency reports across viewable configurations. Multi-module projects can have many configurations, so long output is normal.

To limit output to commonly used configurations:

```shell
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

On Windows:

```powershell
.\gradlew.bat dependencies --configuration compileClasspath
.\gradlew.bat dependencies --configuration runtimeClasspath
```

These two configurations answer two different questions:

- `compileClasspath`: dependencies required to compile the `main` source set.
- `runtimeClasspath`: dependencies required to run the `main` source set.

For instance, a library needed only during compilation may appear in `compileClasspath` without appearing in `runtimeClasspath`, depending on how the dependency is declared and the plugin model.

### Viewing dependencies of a module in a multi-project build

If a build has modules `app`, `domain`, and `infra`, specify the project:

```shell
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :domain:dependencies --configuration compileClasspath
```

On Windows:

```powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
```

The `:app:dependencies` path targets the task in the `app` project. Omitting the project path may display dependencies of the current project or root project, depending on the working directory and how the wrapper is invoked.

### Recognizing notation in Gradle reports

Gradle uses notations to denote dependency status. Common forms include:

| Display format | Interpretation |
|---|---|
| `group:module:1.2` | The module resolved to version `1.2`. |
| `1.1 -> 1.2` | Version `1.1` was requested, but version `1.2` was selected. |
| `(*)` | A branch already shown earlier in the report is omitted to avoid repetition. |
| `(c)` | A constraint shown in the graph. |
| `FAILED` | The dependency could not be resolved or encountered a resolution error. |

Exact notation may vary by dependency type and Gradle version. When you need the exact reason a version was chosen, use `dependencyInsight` rather than relying solely on arrows in the tree.

## 4. Using `dependencyInsight` to find the path to a library in Gradle

`dependencies` gives you an overview. Once you know the name of the library to investigate, the `dependencyInsight` task answers deeper questions: where is this module requested from, and why was the final version selected?

For example, finding `logging-api` in the project's runtime classpath:

```shell
./gradlew dependencyInsight --dependency logging-api --configuration runtimeClasspath
```

On Windows:

```powershell
.\gradlew.bat dependencyInsight --dependency logging-api --configuration runtimeClasspath
```

In a multi-project build:

```shell
./gradlew :app:dependencyInsight --dependency logging-api --configuration runtimeClasspath
```

`--dependency` accepts a string to filter for the target module. You can use the module name or part of a matching identifier. `--configuration` specifies which graph to inspect. If you omit the appropriate configuration, the task may not find the dependency or may report on a graph unrelated to the issue.

### Reading `dependencyInsight` output

Abbreviated illustrative example:

```text
logging-api:2.0
  Variant runtime:
    Selection reasons:
      - By conflict resolution: between versions 1.7 and 2.0

logging-api:1.7 -> 2.0
\--- metrics-client:2.5
     \--- runtimeClasspath

logging-api:2.0
\--- framework-core:4.2
     \--- framework-web:4.2
          \--- runtimeClasspath
```

This is an illustrative formatting example. Key points to note:

- `logging-api:2.0` is the version selected in the inspected configuration.
- `1.7 -> 2.0` shows that one branch requested `1.7`, yet resolution resulted in `2.0`.
- Indented lines show paths from root dependencies to the searched module.
- `Selection reasons` explains the rules or factors that caused Gradle to pick that version.

When multiple paths exist, record all relevant root dependencies. A module can be introduced into the graph through multiple libraries; removing just one branch may not make the module disappear.

### Tracing the path from project to library

Suppose the output indicates:

```text
com.example:logging-api:2.0
\--- com.example:framework-core:4.2
     \--- com.example:framework-web:4.2
          \--- runtimeClasspath
```

You can interpret this as:

1. The project has dependency `framework-web` in `runtimeClasspath`.
2. `framework-web` requires `framework-core`.
3. `framework-core` requires `logging-api`.
4. Therefore, `logging-api` is brought into the application via the path `framework-web -> framework-core -> logging-api`.

If there is another path through `metrics-client`, record that path separately. This provides the basis for deciding whether to update the root library, declare the version directly, add a constraint, or exclude a dependency.

## 5. Reading the dependency tree with Maven

The Maven Dependency Plugin provides the `dependency:tree` goal to print the project's dependency tree.

Run:

```shell
mvn dependency:tree
```

Illustrative output:

```text
com.example:my-app:jar:1.0.0
+- com.example:web-client:jar:2.4.0:compile
|  +- com.example:http-core:jar:5.1.0:compile
|  |  \- com.example:logging-api:jar:2.0:compile
|  \- com.example:json-support:jar:3.2.0:compile
|     \- com.example:logging-api:jar:1.7:compile (omitted for conflict with 2.0)
\- com.example:metrics-client:jar:2.5.0:runtime
```

The format above illustrates how Maven represents `groupId`, `artifactId`, `type`, `version`, and `scope`. Real trees can be longer and depend on the Maven Dependency Plugin version.

### Filtering the tree by library

To search specifically for `logging-api`, use `includes`:

```shell
mvn dependency:tree -Dincludes=com.example:logging-api
```

You can filter by group or artifact. For example:

```shell
mvn dependency:tree -Dincludes=com.example:*
mvn dependency:tree -Dincludes=*:logging-api
```

The Dependency Plugin's include pattern supports dependency coordinate components; specific syntax can extend to type, classifier, and version. When filtering, use the module's exact `groupId` and `artifactId`.

### Showing dependencies omitted due to conflict

Maven normally condenses the tree and hides dependencies omitted from the final result. Add `-Dverbose` to view omitted nodes and their reasons:

```shell
mvn dependency:tree -Dverbose
```

Combined with a filter:

```shell
mvn dependency:tree -Dverbose -Dincludes=com.example:logging-api
```

The `omitted for conflict` note helps you see which version a branch requested and which version was selected according to Maven's mediation rules.

### Restricting by scope

The Maven dependency tree can be filtered by scope:

```shell
mvn dependency:tree -Dscope=runtime
mvn dependency:tree -Dscope=test
```

Maven scopes such as `compile`, `provided`, `runtime`, `test`, `system`, and `import` have different dependency propagation rules. Reading the tree under the right scope helps determine whether a library is present at compile time, runtime, or only during testing.

## 6. How to trace a path in Maven

Suppose the abbreviated dependency tree is:

```text
com.example:my-app:jar:1.0.0
\- com.example:reporting:jar:3.0:compile
   \- com.example:chart-engine:jar:2.1:compile
      \- org.example:xml-parser:jar:4.0:compile
```

The path to `xml-parser` is:

```text
my-app
  -> reporting:3.0
  -> chart-engine:2.1
  -> xml-parser:4.0
```

To investigate:

1. Run `mvn dependency:tree -Dincludes=org.example:xml-parser`.
2. If you need to see omitted branches, add `-Dverbose`.
3. Note the project's direct dependency at the top of each branch.
4. Read the scope to see whether the path belongs to compile, runtime, or test.
5. Open the parent dependency's POM in the repository or corresponding source to inspect the declaration that introduced the library.

The dependency tree is usually sufficient to find paths. If you need to see the dependencies declared in the effective POM after parent inheritance, profiles, and dependency management, you can use:

```shell
mvn help:effective-pom
```

The effective POM helps you understand the Maven configuration after inheritance and interpolation are applied. It does not replace the dependency tree: the POM shows declared configuration, whereas the dependency tree shows the resolved graph.

## 7. Understanding requested versions and selected versions

A module may be requested by multiple dependencies at different versions. For example:

```text
web-framework -> logging-api:1.7
metrics-client -> logging-api:2.0
my-app        -> logging-api:1.5
```

The dependency graph needs a resolution outcome for the `logging-api` module in the configuration under examination. Gradle and Maven select versions differently.

### Gradle: conflict resolution and selection reasons

Under default rules, when dependencies request multiple versions of the same module, Gradle generally selects the highest version according to its version comparison rules. Constraints, rich versions, platforms, resolution rules, or component metadata can influence the outcome.

For example, `dependencyInsight` may show:

```text
logging-api:2.0
Selection reasons:
  - By conflict resolution: between versions 1.7 and 2.0
```

This shows that Gradle saw at least two version requests and selected `2.0` via conflict resolution. Do not rely solely on the "higher version" rule if the project has custom constraints or rules; read the selection reasons in the report.

### Maven: nearest definition

Maven typically uses the *nearest definition* rule: the dependency appearing at shallower depth from the project takes precedence. If two dependencies are at the same depth, declaration order in the POM can determine which dependency is chosen.

For example:

```text
my-app
├── library-a
│   └── common-util:1.4
└── library-b
    └── helper
        └── common-util:2.0
```

`common-util:1.4` is at depth two, while `common-util:2.0` is at depth three. By nearest definition, Maven picks `1.4`. This is an important difference from how Gradle resolves version conflicts by default.

If two branches both request `common-util` at equal depth, the order of dependency declarations in the POM can affect the result. To control versions explicitly, use `dependencyManagement` or declare the dependency directly in accordance with project policy.

### Do not confuse dependency management with dependency declarations

In Maven, the `dependencyManagement` section manages versions and certain attributes for dependencies when they are declared. Simply placing a dependency in `dependencyManagement` does not automatically add it to the classpath.

For example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>common-util</artifactId>
            <version>2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A module is used only when there is a dependency declaration in `<dependencies>` in the project or propagated from a parent dependency. `dependencyManagement` supplies the version rule for that declaration.

Gradle also has dependency constraints and platforms for centralized version management. Constraints influence version selection when a module is requested; a constraint by itself does not necessarily add the module to the graph.

## 8. From dependency tree to fix decision

After locating the path, clarify your goal before changing dependencies. Common approaches include:

- Upgrading the version of the direct dependency that brought the older library into the graph.
- Declaring the dependency directly if the project's source code uses that library's API.
- Adding a constraint or centralized version management to align versions.
- Excluding a transitive dependency when it is genuinely unnecessary and an appropriate alternative exists.
- Choosing a compatible version of the parent library if it does not support the newer version.
- Updating the plugin/platform/BOM managing a group of dependencies.

Do not add a `force` or exclusion solely to make the tree look cleaner. Changing resolution can leave a parent library incompatible with the newly selected version. After making adjustments, run relevant tests and inspect the updated dependency tree to confirm the result.

## 9. Excluding transitive dependencies in Gradle

If a specific dependency does not need a certain transitive module, Gradle allows declaring an exclusion on the dependency:

```groovy
dependencies {
    implementation('com.example:legacy-client:1.8.0') {
        exclude group: 'org.example', module: 'old-logging-bridge'
    }
}
```

An exclusion on this dependency removes the module from the declared branch. If another dependency also pulls `old-logging-bridge` into the graph, the module can still appear via that other branch. Therefore, after adding an exclusion, run `dependencies` or `dependencyInsight` again to confirm the module has disappeared from the configuration.

Do not exclude a library simply because you do not see it imported directly. A parent dependency may need it at runtime or use reflection/service loading. Read the parent library's documentation and verify actual functionality before removing it.

## 10. Excluding transitive dependencies in Maven

In Maven, an exclusion is declared inside the parent dependency:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.8.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example</groupId>
            <artifactId>old-logging-bridge</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The exclusion applies to the declared dependency branch. If another dependency pulls the same module into the graph, it may still remain in the tree. Run again:

```shell
mvn dependency:tree -Dincludes=org.example:old-logging-bridge -Dverbose
```

to check whether any other paths remain.

If the application needs a replacement library, declare the replacement dependency explicitly and ensure API compatibility. An exclusion only removes a branch; it does not provide replacement functionality on its own.

## 11. Distinguishing scopes and configurations during investigation

A library may be present on one classpath yet absent from another. This is why it is necessary to pick the right scope/configuration when reading the tree.

### Common Gradle configurations

With the Java plugin, familiar configurations include:

| Configuration | Purpose |
|---|---|
| `compileClasspath` | Dependencies needed when compiling main source code. |
| `runtimeClasspath` | Dependencies needed when running the main application. |
| `testCompileClasspath` | Dependencies needed when compiling test code. |
| `testRuntimeClasspath` | Dependencies needed when running tests. |
| `annotationProcessor` | Annotation processors used when compiling the main source set. |

These configurations are created by the Java plugin and related plugins. Projects may add custom configurations or use framework plugins with different models.

For example, a test framework library is usually declared with `testImplementation`, so it does not appear in the main application's `runtimeClasspath`. Searching for it in that configuration may yield empty results even though the library is used when running tests.

### Common Maven scopes

| Scope | General meaning |
|---|---|
| `compile` | Default; present on compile classpath and typically propagated transitively. |
| `provided` | Needed for compile and test, but expected to be provided by the runtime environment. |
| `runtime` | Not needed on the current project's compile classpath, but needed at runtime. |
| `test` | Used only for test compilation/execution; not propagated like regular runtime dependencies. |
| `system` | References a JAR via local path; generally non-portable and discouraged. |
| `import` | Used in `dependencyManagement` to import a BOM with `pom` packaging. |

Scopes have dependency propagation rules determined by the relationship between parent and consuming projects. When reading the tree, pay attention to the scope on each branch rather than only the module name.

## 12. Finding the origin of a vulnerable or unwanted library

When a security tool flags a problematic library, the report typically provides coordinates such as `group:artifact:version`. Use those exact coordinates to query the dependency graph.

For example, with Gradle:

```shell
./gradlew :app:dependencyInsight \
  --dependency vulnerable-library \
  --configuration runtimeClasspath
```

With Maven:

```shell
mvn dependency:tree -Dverbose -Dincludes=org.example:vulnerable-library
```

Investigation workflow:

1. Confirm the reported coordinates and version.
2. Identify the affected module and configuration/scope.
3. Find every path from direct dependencies to the problematic module.
4. Identify the version requested on each branch and the final selected version.
5. Identify root dependencies that can be upgraded or configured via version management.
6. Choose the least disruptive fix: upgrading the parent library, applying a constraint/BOM, or adding an intentional exclusion.
7. Re-run dependency reports and required tests.
8. Document the final version, dependency source, and verification evidence confirming the issue is resolved.

A library can appear in multiple configurations or multiple modules. Do not fix only one module if the security report indicates multiple artifacts share the same transitive dependency.

## 13. Exporting dependency reports for sharing or archiving

When investigating on CI or sharing details with teammates, you can save the dependency tree to a file.

PowerShell:

```powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath |
    Out-File -Encoding utf8 runtime-dependencies.txt
```

Linux/macOS:

```shell
./gradlew :app:dependencies --configuration runtimeClasspath \
  > runtime-dependencies.txt
```

Maven:

```shell
mvn dependency:tree -Dverbose > dependency-tree.txt
```

Note that dependency reports can contain internal module names, repository names, or information about system structure. Share them only in accordance with project policy. Never include credentials or tokens in commands or reports.

With Maven, you can export the tree in other formats if supported by the plugin version in use, such as JSON or DOT. View goal help for exact parameters:

```shell
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-dependency-plugin -Dgoal=tree -Ddetail
```

## 14. A practical workflow for tracing a dependency

When you need to know where a library comes from, proceed step by step:

1. **Identify the module:** in which module did the error or report occur?
2. **Identify the classpath:** compile, runtime, test, or a custom configuration?
3. **Obtain the library coordinates:** group, artifact, and version from logs or reports.
4. **Print the overview tree:** use Gradle `dependencies` or Maven `dependency:tree`.
5. **Filter for the target library:** use Gradle `dependencyInsight` or Maven `-Dincludes`.
6. **Trace back each branch:** find the first direct dependency that introduced the library into the graph.
7. **Read version selection reasons:** inspect conflicts, constraints, platforms, nearest definition, or selection reasons.
8. **Choose a resolution action:** upgrade the parent dependency, manage the version, add a direct dependency, or exclude when appropriate.
9. **Regenerate the report:** verify the graph after the change.
10. **Verify behavior:** run compilation, tests, and relevant runtime checks.

For example, if `xml-parser:4.0` appears in the application without being declared directly, `dependencyInsight` may point to the path `reporting -> chart-engine -> xml-parser`. You can check whether a newer version of `reporting` removes the old dependency or upgrades the parser to a supported version. If you need to remove the branch, confirm that `chart-engine` does not require that parser at runtime before adding an exclusion.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| A dependency not declared in the build script cannot be on the classpath | Transitive dependencies can be introduced by direct libraries. |
| The dependency tree shows only what the project declares | It shows the resolved graph for the inspected configuration/scope, including transitive dependencies. |
| A library appearing twice means two JARs of the same version are on the classpath | Two branches may request the same module; the build tool typically resolves to one version for the corresponding graph. |
| Running any dependency tree is enough to explain an error | You must pick the right module and compile/runtime/test configuration or Maven scope. |
| The requested version is always the selected version | Conflict resolution, constraints, platforms, or Maven mediation may choose a different version. |
| Gradle and Maven always resolve conflicting versions by the same rule | Gradle defaults to selecting the highest version; Maven typically uses nearest definition. |
| Excluding on one branch deletes the module from the entire graph | Another branch may still bring the module in. |
| Putting a version in Maven `dependencyManagement` adds the library to the classpath | `dependencyManagement` manages versions for declared dependencies; it does not add dependencies by itself. |
| `compileClasspath` and `runtimeClasspath` are identical | The two configurations serve different purposes and can contain different sets of dependencies. |
| Upgrading a direct version always fixes a transitive dependency | Parent libraries, constraints, or resolution rules may still take effect; verify the graph after changes. |

## 16. Hands-on exercise

Practice on a Java project that has at least two direct dependencies and one transitive dependency:

1. Run `./gradlew dependencies --configuration runtimeClasspath` or `mvn dependency:tree` to inspect the overview tree.
2. Pick a library not declared directly in the build script/POM and find the branch introducing it into the graph.
3. With Gradle, run `dependencyInsight --dependency <module> --configuration runtimeClasspath`. With Maven, use `dependency:tree -Dincludes=<groupId>:<artifactId> -Dverbose`.
4. Record every path leading to the library, the version requested on each branch, and the selected version.
5. Find a module requested at two different versions. Compare Gradle's and Maven's version selection rules.
6. Inspect the same library in the compile classpath and runtime classpath. Explain why the results may differ.
7. Add an exclusion in a test example. Re-run the tree and check whether the module is still introduced via another branch.
8. In Maven, add a version to `dependencyManagement` and verify that it does not appear automatically without a dependency declaration.
9. Try upgrading the direct dependency that introduced an older library into the graph. Re-check the selected version and run tests.
10. Save the dependency tree to a file and document the dependency path so another team member can reproduce the result.

After this exercise, you should be able to read direct and transitive relationships, select the right configuration or scope, trace every path leading to a library, explain why a version was chosen, and confirm that a dependency change has taken effect. This is a foundational skill for handling library conflicts, investigating security vulnerabilities, and controlling the classpath in Java projects.
