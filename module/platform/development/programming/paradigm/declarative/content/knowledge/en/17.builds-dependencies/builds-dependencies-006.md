# Declaring Dependencies and the Role of the Version Resolver

An application rarely consists solely of source code written by its own development team. It typically uses libraries for JSON processing, database access, HTTP communication, logging, testing, or framework integration. Those libraries, in turn, may depend on other libraries. If you had to download every JAR file manually, determine classpath order, and track every version by hand, building would quickly become unmanageable.

Tools like Maven and Gradle enable **declarative dependency management**: the project states which libraries it needs, in which scope, and under what version constraints. A dependency resolver reads those declarations and repository metadata, traverses transitive dependencies, resolves version conflicts, and produces the appropriate artifact set for each build configuration.

This is an example of declarative programming. The project describes the required components and resolution constraints; the build tool decides how to locate, select, and assemble them. Developers can still configure resolution rules, without having to write the entire download-and-wiring pipeline manually.

## 1. What Is a Dependency?

A dependency is a component that a project needs to compile, run, test, or perform a build task. Dependencies can be:

- Java libraries packaged as JARs.
- Internal modules within the same system.
- Plugins extending build tool capabilities.
- Annotation processors or code generation tools.
- Frameworks or platforms providing a suite of related libraries.
- Artifacts published to an internal or public repository.

For example, an application might need Jackson to parse JSON and JUnit to run tests. These two dependencies serve different purposes: Jackson is needed when the application runs, whereas JUnit is needed only during testing.

### 1.1. Declaring Dependencies vs. Downloading JAR Files Manually

If you manually download JARs and place them in a `lib` folder, the project must manually manage:

- Which files are required.
- The version of each file.
- Transitive dependencies of each library.
- Conflicts when two libraries require different versions of the same module.
- Classpaths for compile, test, and runtime.
- Updates, integrity checks, and tracking download provenance.

When declaring dependencies with Maven or Gradle, this information is represented in build files and repository metadata. The tool can compute the dependency graph on the developer's behalf.

## 2. Dependency Coordinates and Metadata

To locate a library, the resolver needs an identifier. In the Maven ecosystem, coordinates commonly take the form:

\[
\text{groupId}:\text{artifactId}:\text{version}
\]

Example:

~~~text
org.apache.commons:commons-lang3:3.17.0
~~~

- `groupId` identifies the publishing group or organization.
- `artifactId` identifies the artifact within the group.
- `version` identifies the release version.

In Maven's extended coordinate notation, `packaging` and `classifier` are optional parts following `version`:

~~~text
groupId:artifactId:version:packaging:classifier
~~~

`packaging` indicates the artifact type, such as `jar` or `pom`. `classifier` distinguishes variants published under the same base coordinates, such as artifacts containing sources or Javadoc.

### 2.1. Repositories and Metadata

A repository stores artifacts alongside metadata describing them. A repository can be:

- A local repository on the developer's machine.
- A public repository such as Maven Central.
- An organization's private repository.
- A proxy or caching repository managed by an enterprise.

The resolver does not merely download JARs. It also reads metadata to learn which modules a module depends on, which versions are declared, which classifiers exist, and which variants apply.

In Maven, dependency metadata is typically described by a POM. In Gradle, module metadata can provide rich information about variants, attributes, and capabilities; Gradle can also read Maven POM or Ivy metadata when working with the corresponding repositories.

### 2.2. Artifacts and Modules

A module is a dependency unit identified by coordinates and metadata. An artifact is a concrete downloaded file, such as a JAR or POM. One module can publish multiple distinct artifacts.

Do not equate a dependency with a single JAR file. The resolver operates on modules and metadata first, and then selects the appropriate artifacts for the configuration being resolved.

## 3. Declaring Dependencies in Maven

Maven describes project configuration in `pom.xml`. Direct dependencies are typically placed in the `dependencies` section:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
~~~

This declaration states that the project requires `commons-lang3` version `3.17.0` in the default `compile` scope. Maven searches configured repositories for the artifact and places it on the appropriate classpaths.

A dependency can additionally declare a scope:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
</dependency>
~~~

The `test` scope restricts the dependency to compiling and running tests. It is excluded from the normal runtime classpath of the packaged application.

### 3.1. Direct and Transitive Dependencies

A direct dependency is a module explicitly declared by the project in its build file.

A transitive dependency is a module required by another dependency. The project may not declare it directly, yet the resolver must still include it in the graph if metadata requires it and no exclusion rules block it.

Example:

~~~text
application
  |
  +--> library-a:1.0
  |       |
  |       +--> commons-util:2.1
  |
  +--> library-b:3.0
          |
          +--> json-core:2.0
~~~

The application declares `library-a` and `library-b`. The resolver reads their metadata to discover that `commons-util` and `json-core` must be added.

Transitive dependencies save developers from re-declaring every foundational library. However, they also mean a change in a high-level library can alter the application's dependency graph.

### 3.2. Dependency Tree

You can inspect Maven's dependency graph using:

~~~bash
mvn dependency:tree
~~~

This command helps answer:

- Why does a library appear in the application?
- Which dependency pulled it in?
- Are there multiple paths leading to the same module?
- Which version was selected?
- What is the dependency's scope?

When an application encounters `NoClassDefFoundError`, API conflicts, or unexpected library version upgrades, the dependency tree is a useful starting point.

## 4. Declaring Dependencies in Gradle

Gradle declares dependencies in the `dependencies` block of `build.gradle` or `build.gradle.kts`. Groovy DSL example:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
~~~

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Configurations such as `implementation` and `testImplementation` indicate which classpath a dependency belongs to. They also affect how dependencies are published when the module is consumed by other projects.

### 4.1. Common Configurations

| Configuration | Purpose |
|---|---|
| `implementation` | Dependencies required for the module's implementation |
| `api` | Dependencies part of the library's public API, commonly used with the `java-library` plugin |
| `compileOnly` | Needed during compilation but excluded from the runtime classpath |
| `runtimeOnly` | Needed only at runtime |
| `testImplementation` | Needed when compiling and running test code |
| `testRuntimeOnly` | Needed only when running tests |

Configuration names reflect roles in the Gradle model. Do not put everything in `implementation` merely out of habit; choosing accurately clarifies the module's classpath and public API.

### 4.2. `implementation` and `api`

For a library consumed by other modules, distinguish internal dependencies from dependencies belonging to the public API.

Example:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation("com.example:internal-engine:2.4.0")
    api("com.example:public-model:1.8.0")
}
~~~

`implementation` keeps the dependency on the module's implementation side. `api` indicates a dependency that consumers must see to compile because types from that dependency appear in the library's public API.

Using `api` too broadly exposes implementation details and causes dependency changes to ripple across many consumers. Use `implementation` unless the dependency is genuinely part of the public API.

## 5. Dependency Graphs and Transitive Dependencies

Resolvers represent dependencies as a graph. Nodes are modules or module versions; edges represent dependency relationships.

Example:

~~~text
                    +--> parser:1.4
                    |
application --> web:3.0
                    |
                    +--> logging-api:2.2

application --> reporting:2.1
                    |
                    +--> parser:2.0
~~~

In this example, `parser` is requested along two different paths: `web` requires `1.4` while `reporting` requires `2.0`. The resolver must apply conflict resolution policies to select the appropriate version for the configuration being resolved.

### 5.1. The Graph Is Not Always a Tree

Dependency trees are commonly used to render readable output, but the actual structure can be a graph with multiple paths to the same module. A single module can be requested by many different dependencies.

If each path were treated as an independent copy, the classpath could contain multiple versions of the same library and cause class conflicts. Thus, the resolver needs a policy to choose one version and deduplicate or merge requests for the same module according to the tool's rules.

### 5.2. Why Must Transitive Dependencies Be Monitored?

A new library can:

- Upgrade a foundational module's version.
- Introduce a dependency with a security vulnerability.
- Pull in a library overlapping in functionality with an existing one.
- Alter the runtime classpath.
- Create conflicts with the framework or container in use.

Therefore, when adding or upgrading a direct dependency, review the resulting changes to the transitive graph.

## 6. Role of the Dependency Resolver

A dependency resolver does not simply download versions written in the build file. It performs several steps:

1. Reads dependency declarations and the configurations to resolve.
2. Identifies repositories and locates module metadata.
3. Traverses transitive dependencies.
4. Collects version requirements and constraints.
5. Resolves conflicts or selects appropriate versions.
6. Considers scope, variants, classifiers, or attributes depending on the tool.
7. Selects required artifacts and downloads them.
8. Builds the classpath or input set for build tasks.

This is a generalized model. Maven and Gradle differ in algorithms, metadata models, and configuration representations; resolvers can also cache results and defer downloading artifacts until tasks need them.

### 6.1. Resolvers Work per Configuration

A project does not have just a single flat set of dependencies. It can have:

- Compile classpath.
- Runtime classpath.
- Test compile classpath.
- Test runtime classpath.
- Annotation processor path.
- Plugin or buildscript classpath.

A module may appear at runtime without appearing on the compile classpath, or appear only in tests. Thus, the question "which version is the project using?" must be accompanied by "in which configuration?".

### 6.2. Dependency Resolution Differs from Task Execution

Declaring dependencies describes build inputs. The resolver locates and selects the required components. Afterward, tasks such as `compileJava`, `test`, or `package` consume the resolved artifacts.

Dependency declarations are not a sequential script instructing the tool to download file A, then B, then C. The build engine uses the dependency graph and configurations to determine each task's input set.

## 7. Versions and Version Selectors

A version selector specifies the version or set of versions accepted by the project.

### 7.1. Fixed Versions

Example:

~~~text
com.example:parser:2.4.1
~~~

Fixed versions make results more predictable because the build file specifies the exact desired version. However, if metadata of transitive dependencies or plugins changes, the overall build result can still change unless other components are locked.

### 7.2. Dynamic Versions and Version Ranges

Some tools allow selecting versions via ranges or dynamic patterns. For example, Maven supports version ranges; Gradle supports dynamic version selectors such as `2.+` or `latest.release`.

Illustrative examples:

~~~text
Maven range: [2.1,3.0)
Gradle dynamic selector: 2.+
~~~

These selectors are flexible, but can return different versions on different builds once new releases appear in repositories. That reduces build reproducibility.

Avoid dynamic selectors for production or release builds requiring reproducibility, unless there is a clear policy controlling results and updates.

### 7.3. Semantic Versioning Is Not an Absolute Guarantee

Semantic Versioning typically expresses versions as `MAJOR.MINOR.PATCH`:

- `MAJOR`: changes that may break compatibility.
- `MINOR`: backward-compatible feature additions by convention.
- `PATCH`: backward-compatible bug fixes by convention.

However, not every library follows SemVer strictly, and even when it does, transitive dependencies can cause minor changes to affect application behavior. A resolver cannot substitute for reading release notes, testing, and evaluating compatibility.

## 8. Version Conflicts

Conflicts occur when multiple paths in the dependency graph request different versions of the same module.

Example:

~~~text
application
  +--> service-a
  |      +--> parser:1.4
  |
  +--> service-b
         +--> parser:2.0
~~~

The application needs one `parser` version suitable for the entire configuration being resolved. Version selection depends on the resolver and declared constraints.

### 8.1. Maven: Nearest Definition

Maven uses dependency mediation. Among conflicting version requests, the standard rule picks the nearest dependency in the graph—that is, the path with fewer edges from the root project. If two versions sit at equal depth, the declaration appearing first in the POM can decide.

Example:

~~~text
application
  +--> library-a
  |      +--> parser:1.4
  |
  +--> library-b
         +--> adapter
                +--> parser:2.0
~~~

`parser:1.4` is closer to `application` than `parser:2.0`, so Maven typically chooses `1.4` via nearest definition.

If `parser:2.0` is declared directly in `application`, that direct version is closer and can win over the transitive dependency. `dependencyManagement` can be used to manage versions centrally.

### 8.2. Gradle: Conflict Resolution

Gradle typically resolves conflicts between version requests for the same module by selecting the highest version among satisfiable requests and constraints. However, rich version constraints, strict constraints, platforms, metadata, and custom rules can alter that outcome.

Do not assume Gradle always selects the highest version in every situation. Inspect the actual resolution result for the specific configuration.

### 8.3. High-Level Comparison

| Aspect | Maven | Gradle |
|---|---|---|
| Declaration model | POM XML | Groovy DSL or Kotlin DSL |
| Common conflict handling | Nearest definition; declaration order breaks depth ties | Typically picks the highest version within satisfiable constraints |
| Centralized version management | `dependencyManagement` and BOMs | Constraints and platforms/BOMs |
| Dependency inspection | `dependency:tree` | `dependencies` and `dependencyInsight` |
| Version locking | Uses fixed versions, BOMs, and build/repository controls; no universal built-in lockfile equivalent to Gradle | Has dependency locking to record selected results |

This is an orienting comparison. Both tools have additional rules for scopes, metadata, exclusions, and advanced configuration.

## 9. Centralized Version Management with Maven `dependencyManagement`

When multiple modules share a library, declaring versions in multiple places can create drift. Maven allows centralized version management:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The `dependencyManagement` block manages default metadata for dependencies when declared elsewhere. It does not automatically add `commons-lang3` to the classpath. Modules must still declare the dependency if they actually use it.

Example in the same POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

The dependency declaration omits the version because Maven uses the managed version.

## 10. BOMs and Platforms

A BOM (Bill of Materials) is a POM that aggregates managed versions so multiple dependencies can align on a compatible version set.

Example importing a BOM in Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

After importing the BOM, dependencies covered by that managed version set can omit individual versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

A BOM aligns related libraries to a set of versions tested together. It does not automatically add every dependency listed in the BOM to the application.

In Gradle, you can use `platform`:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.4.0"))
    implementation("org.springframework.boot:spring-boot-starter-web")
}
~~~

A platform supplies version constraints for the modules it manages. Gradle also offers `enforcedPlatform`, which has stronger version-imposition semantics in certain cases; understand its impact on consumers before using it.

## 11. Constraints and Version Policies in Gradle

Gradle lets you declare dependency constraints without adding that module as a direct dependency:

~~~kotlin
dependencies {
    implementation("com.example:service-a:1.0")

    constraints {
        implementation("com.example:parser:2.4.1") {
            because("Modules in the application need the same tested parser line")
        }
    }
}
~~~

The constraint participates in resolution when that module appears in the graph. It does not mean the project always downloads `parser` if no dependency requires that module.

You can declare rich version constraints:

~~~kotlin
dependencies {
    constraints {
        implementation("com.example:parser") {
            version {
                strictly("2.4.1")
            }
        }
    }
}
~~~

`strictly` expresses a strict bound. If other requests are incompatible with it, the resolver can fail the build rather than silently choosing another version.

Options such as `prefer`, `require`, and `strictly` carry distinct meanings. Choose the constraint strength reflecting project policy rather than marking every dependency as strict.

## 12. Dependency Scopes and Classpaths

Not every dependency is needed at every stage. Scopes or configurations specify where a dependency is present.

### 12.1. Maven Scopes

| Scope | Application compile | Application runtime | Test | Notes |
|---|---|---|---|---|
| `compile` | Yes | Yes | Yes | Default; transitive |
| `runtime` | Not needed for main compile | Yes | Yes | Used when needed only at runtime |
| `test` | No | No | Yes | Only for testing |
| `provided` | Yes | No | Yes | Expected to be supplied by the runtime environment |
| `system` | Yes | Not via standard repository management | Yes | Uses local file path; usually avoid |

Maven also has the `import` scope inside `dependencyManagement` to import BOMs. `import` is not an ordinary scope placed on a JAR dependency to add it to an application classpath.

`compile` and `runtime` scopes can propagate transitively to consumers per Maven rules. `test`, `provided`, and `system` are not transitive like ordinary dependencies. `provided` is typically used for APIs supplied by a deployment environment, such as certain servlet APIs in a container. If the actual environment does not supply that library, the application may fail at runtime. `system` requires a local file path via `systemPath`, coupling builds to machine layout, and should usually be replaced by a repository or proper artifact management.

### 12.2. Gradle Configurations

Gradle expresses classpaths through configurations. Example:

~~~kotlin
dependencies {
    implementation("com.example:domain:1.2.0")
    runtimeOnly("org.postgresql:postgresql:42.7.4")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

The application compiles against `implementation` and required API dependencies; the PostgreSQL driver is needed only at runtime; JUnit is needed only for tests. Accurate configuration avoids unnecessarily bundling test tools or internal libraries into runtime artifacts.

## 13. Exclusions and Optional Dependencies

Sometimes a transitive dependency is unsuitable for the application. Maven allows excluding that dependency on the declaration edge:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>old-json-parser</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

An exclusion is scoped to the declared dependency. If `old-json-parser` is also pulled in through another path, it can still appear in the graph.

In Gradle:

~~~kotlin
dependencies {
    implementation("com.example:legacy-client:2.0.0") {
        exclude(group = "com.example", module = "old-json-parser")
    }
}
~~~

Do not exclude a dependency solely to silence a build error. First determine whether the excluded library is needed at runtime and whether a compatible alternative implementation is required.

Some metadata supports declaring optional dependencies. An optional dependency does not automatically mean every consumer receives it; consumers must declare it directly if they use the corresponding functionality. Exact interpretation depends on the metadata format and build tool.

## 14. Application Dependencies vs. Plugin Dependencies

In a Gradle or Maven project, distinguish between:

- Application dependencies: libraries on the compile/runtime/test classpaths.
- Build tool plugins: extend or provide tasks for the build process.
- Plugin dependencies: libraries needed by a plugin itself to function.
- Annotation processors: tools run during compilation to generate code or perform checks.

Gradle example:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.0")
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")
}
~~~

The `java` plugin creates tasks and configurations for a Java project. Jackson is an application dependency. Lombok is placed in `compileOnly` so the compiler recognizes annotations in source code and in `annotationProcessor` so the processor runs during compilation; the application does not need Lombok at runtime.

Do not declare plugins as runtime libraries or put annotation processors in `implementation` when their sole purpose is compile-time processing.

## 15. Dependency Locking and Reproducible Builds

A reproducible build means identical controlled inputs yield consistent results matching the project's goals. Dependencies are a critical part of those inputs.

If a build uses dynamic selectors, mutable repositories, or unpinned plugin versions, two builds from the same source code can resolve different dependency sets.

### 15.1. Gradle Dependency Locking

Gradle supports dependency locking to record selected versions for locked configurations:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then run a build task that resolves the configurations to lock:

~~~bash
./gradlew build --write-locks
~~~

Lock state is written to the project's lockfiles per Gradle's mechanism. These files should be reviewed and committed alongside source code when reproducibility across machines or CI is desired.

Locking records the chosen resolution result; it does not replace version constraints, security checks, or artifact verification. When upgrading dependencies, deliberately update lock state and review the changes.

### 15.2. Maven and Reproducibility

Maven does not provide a universal built-in dependency locking mechanism equivalent to Gradle dependency locking across all projects. Reproducibility can be improved by:

- Declaring fixed versions for direct dependencies.
- Using BOMs or `dependencyManagement` for consistent version management.
- Declaring explicit Maven plugin versions.
- Using the Maven Wrapper to standardize the Maven version.
- Using repositories with stable artifact retention policies.
- Monitoring the dependency tree and controlling updates.
- Using auxiliary plugins or tools if tighter resolution locking is required.

Pinning direct versions does not automatically lock every transitive dependency if metadata or resolver policies can change.

### 15.3. Wrappers and Toolchains

Builds depend on both tool versions and the JDK. The Maven Wrapper and Gradle Wrapper let projects specify the build tool version; Java toolchains describe the JDK needed for compiling or testing.

Gradle example:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

Toolchains help the build select an appropriate JDK as configured. They do not replace dependency control or guarantee identical operating system environments across all machines.

## 16. Observing and Diagnosing Resolution Results

When a build picks an unexpected version, do not guess from the build file. Ask the tool to explain the dependency graph.

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.example:parser
~~~

Gradle:

~~~bash
./gradlew dependencyInsight --dependency parser --configuration runtimeClasspath
~~~

`dependencyInsight` shows where a module is requested from, which version was selected, and the selection reason provided by the resolver.

When diagnosing, check:

- Which direct dependency brings the module in?
- Which transitive paths request different versions?
- Which constraints or BOMs apply?
- Which configuration is being resolved?
- Are there any exclusions or substitutions?
- From which repository was metadata read?

## 17. Security and Dependency Supply Chain Controls

External dependencies are part of the software supply chain. A library can harbor vulnerabilities, malware, incompatible licenses, or substituted artifacts.

Recommended practices:

- Use only trusted repositories and manage repository order explicitly.
- Verify coordinates to avoid lookalike module names or hijacked dependencies.
- Monitor vulnerability advisories and apply tested updates.
- Verify artifact checksums or signatures when supported by the workflow and repositories.
- Generate a Software Bill of Materials (SBOM) to record released components.
- Check licenses against organizational policy.
- Restrict snapshot versions or dynamic selectors in releases.
- Review dependency graph changes during upgrades.

Do not assume popular libraries are automatically safe. The resolver successfully downloading an artifact proves only that it found the artifact according to metadata and repositories; it does not prove the source code is free of vulnerabilities.

### 17.1. Dependency Confusion and Typosquatting

Dependency confusion can occur when a build pulls a similarly named package from an untrusted repository instead of an internal repository. Typosquatting is publishing a package with a name closely resembling a popular library to deceive users.

To reduce risk:

- Clearly separate internal and public repositories.
- Use owned namespaces or `groupId`s.
- Avoid declaring arbitrary repositories inside individual modules.
- Control who is permitted to publish internal artifacts.
- Review new dependencies and their publishing provenance.

## 18. Common Mistakes When Declaring Dependencies

**Declaring dynamic versions in releases.** Builds can resolve different versions on subsequent runs.

**Inspecting only direct dependencies.** Vulnerabilities or conflicts may reside in transitive dependencies.

**Confusing scopes.** A library needed at runtime but declared only as `test` or `compileOnly` can fail at runtime.

**Using `api` instead of `implementation` everywhere.** This leaks internal dependencies across the module API and increases change blast radius.

**Using `force` or strict constraints without understanding impact.** This can force a version incompatible with consumers or other dependencies.

**Excluding without a replacement.** The build may pass while the application fails at runtime due to missing classes or providers.

**Failing to lock plugin versions.** The build tool may run different plugin versions across environments.

**Assuming a passing build means dependencies are secure.** A build only verifies steps that ran; it does not replace vulnerability, license, and provenance checks.

**Not testing the runtime classpath.** Successful compilation does not guarantee the application starts in the deployment environment.

## 19. Dependency Management Workflow

A practical workflow:

1. Identify which module actually needs the library and at which stage.
2. Choose trusted coordinates and repositories.
3. Declare the direct dependency with the appropriate configuration or scope.
4. Inspect metadata and transitive dependencies.
5. Use BOMs, platforms, or `dependencyManagement` to align version groups.
6. Check conflicts using `dependency:tree` or `dependencyInsight`.
7. Add exclusions or constraints only with clear justification.
8. Lock or pin resolution results per reproducibility requirements.
9. Test compile, test, and runtime classpaths.
10. Check vulnerabilities, licenses, and artifact provenance before release.

## 20. Dependency Resolution from a Declarative Perspective

A build file describes:

- Which modules are required.
- Which versions or constraints are acceptable.
- Whether a dependency belongs to compile, runtime, test, or another configuration.
- Which modules require centralized version management.
- Which transitive dependencies should be excluded.
- Which platforms or BOMs supply version policies.

The resolver interprets those declarations alongside repository metadata to build the resolved graph. It can select versions, check constraints, pick variants, and produce classpaths for each task.

Developers do not need to command each JAR download in sequence. Instead, they declare the desired dependency state and resolution policy. Nonetheless, final results must still be observed, tested, and verified for supply chain integrity.

## 21. Conclusion

Declarative dependencies let projects describe required libraries and tools using coordinates, versions, scopes, and configurations. Dependency resolvers read metadata, traverse transitive dependencies, resolve conflicts, and produce the right artifacts for compilation, testing, or runtime.

Both Maven and Gradle support declarative dependency management but differ in scope management and version resolution strategies. Maven typically uses nearest definition and `dependencyManagement`/BOMs; Gradle typically chooses the highest version within satisfiable constraints and supports constraints, platforms, and dependency locking. For reliable builds, inspect the dependency graph, manage versions intentionally, control repositories, and test both classpaths and the security of artifacts brought into the application.
