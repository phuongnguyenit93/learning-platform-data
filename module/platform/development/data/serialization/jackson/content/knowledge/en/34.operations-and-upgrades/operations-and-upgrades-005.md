# Inventorying Dependencies and Detecting Version Conflicts

Jackson typically appears in Java applications across multiple artifacts: core parser/generator, databind, annotations, modules for Java Time or Kotlin, and dataformat modules such as YAML or XML. These dependencies may be declared directly in the project or pulled in transitively by Spring Boot, frameworks, message broker libraries, SDKs, and third-party libraries. Consequently, glancing at a single `jackson-databind` line in a build file is not enough to know which versions are active at runtime.

Dependency inventorying is the process of determining **which Jackson artifacts are actually present on each classpath, which versions are selected, which dependencies bring them in, and whether those versions are mutually compatible**. Detecting conflicts requires looking across compile, runtime, and test classpaths; direct and transitive dependencies; and both the graph resolved by the build tool and the JARs actually packaged and loaded at runtime.

A stable management approach uses a unified version-management source—typically the Jackson BOM or Spring Boot dependency management—avoids pinning individual artifacts piecemeal, inspects the dependency graph using Maven/Gradle tooling, and verifies the actual runtime. Upgrades are then executed as controlled changes followed by integration testing and vulnerability scanning on the resolved artifacts.

## 1. Why Does Jackson Have Multiple Dependencies?

Jackson is split into multiple parts so applications only include the capabilities they need:

| Artifact or Group | Role |
|---|---|
| `jackson-core` | Streaming API: `JsonFactory`, `JsonParser`, `JsonGenerator`, and tokens |
| `jackson-annotations` | Annotations such as `JsonProperty`, `JsonCreator`, `JsonTypeInfo`, `JsonInclude` |
| `jackson-databind` | Data Binding and Tree Model: `ObjectMapper`, `JsonNode`, serializers/deserializers |
| `jackson-datatype-jsr310` | Support for `java.time` types such as `Instant`, `LocalDate`, `OffsetDateTime` |
| `jackson-datatype-jdk8` | Support for JDK 8 types such as `Optional` |
| `jackson-module-parameter-names` | Uses constructor parameter names when appropriate |
| `jackson-module-kotlin` | Support for Kotlin data classes and related semantics |
| `jackson-dataformat-yaml` | Reading/writing YAML via YAML factory/parser |
| `jackson-dataformat-xml` | Reading/writing XML |
| Other modules | Support for specialized formats or data types |

A Spring Boot application may declare only `starter-web`, yet the dependency graph still contains Jackson because the starter or framework pulls it in. Another application may declare `jackson-databind` directly and add the YAML module. Both need an inventory of the final graph.

Not every artifact with "Jackson" in its name shares the same release cycle or is managed by the same BOM. The Jackson BOM manages artifacts within the ecosystem listed in that release's BOM; third-party modules may use independent versioning. When inventorying, record artifact, `groupId`, version, scope/configuration, and dependency source rather than grouping only by library name.

## 2. Distinguishing Direct and Transitive Dependencies

Direct dependencies are declared by the project in its build file. Transitive dependencies are pulled in by another dependency.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

`jackson-dataformat-yaml` can pull in required Jackson dependencies and the YAML parser. A Spring Boot starter or other library can also introduce `jackson-databind` into the graph without the project declaring it directly.

Illustrative graph:

~~~text
application
├── spring-boot-starter-web
│   └── spring-boot-starter-json
│       └── jackson-databind
│           ├── jackson-core
│           └── jackson-annotations
├── jackson-dataformat-yaml
│   ├── jackson-core
│   └── YAML parser dependency
└── partner-sdk
    └── jackson-databind (transitive request for another version)
~~~

This diagram illustrates possible relationships; the actual graph must be extracted from the project. Two branches may request different versions, and the build tool applies mediation/resolution rules to select one version per module. A successful build does not prove every artifact was selected from the right release train.

### 2.1. Why Direct Declarations Do Not Reveal the Full Runtime

A single `jackson-databind` declaration does not tell you:

- Which `jackson-core` and `jackson-annotations` versions were resolved.
- Where the Java Time or YAML module came from.
- Whether an SDK requests a different version.
- Whether test runtime adds extra modules or different versions.
- Whether packaging plugins shade or copy other JARs into the output.
- Whether the container/server supplies libraries outside the application.

Always inspect the resolved dependency tree and runtime classpath.

## 3. What Does the Jackson BOM Solve?

The Jackson BOM (Bill of Materials) is a POM that manages versions across Jackson artifacts. By importing the BOM, a project can declare dependencies without repeating versions on each artifact. The BOM provides a set of versions released together under a matching release train.

Maven example:

~~~xml
<properties>
    <jackson.version>JACKSON_BOM_VERSION</jackson.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>JACKSON_BOM_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-yaml</artifactId>
    </dependency>
</dependencies>
~~~

`JACKSON_BOM_VERSION` is a placeholder; replace it with the chosen version verified as compatible with the project's framework. Do not copy the placeholder literally into a POM. In real projects, a property can be used inside `dependencyManagement` to avoid repeating the version in multiple places.

With the BOM imported, managed Jackson dependencies can omit versions at each declaration. When upgrading the release train, change one version-management point instead of editing multiple artifacts by hand.

### 3.1. The BOM Does Not Add Dependencies Automatically

A BOM manages versions; it does not mean every module listed in the BOM automatically appears on the classpath. The project still declares the artifacts it needs or receives them via another dependency.

For instance, importing the BOM does not automatically add the YAML module. To read YAML, the project still needs the `jackson-dataformat-yaml` dependency (directly or via an appropriate dependency).

### 3.2. Do Not Mix Individual Versions Outside the BOM Without Reason

Conflict-prone pattern:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>VERSION_A</version>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-core</artifactId>
    <version>VERSION_B</version>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-annotations</artifactId>
    <version>VERSION_C</version>
</dependency>
~~~

Core artifacts need a compatible version set. Some mismatched combinations may run in certain flows yet fail on another code path—for example with `NoSuchMethodError`, `NoSuchFieldError`, or linkage errors when a serializer/deserializer calls an API missing in another artifact.

Prefer the BOM. Override a single artifact individually only for a documented technical reason, with a clear understanding of the compatibility matrix and runtime test coverage.

## 4. When Using Spring Boot, Who Manages Jackson Versions?

Spring Boot has its own dependency management and typically manages Jackson versions compatible with Boot's release line. If a project uses the Spring Boot parent POM or Boot's dependency management/BOM, Jackson versions are usually already managed.

In that situation, do not pin an arbitrary version for `jackson-databind` alone just to patch a CVE. Changing one artifact can knock `jackson-databind`, `jackson-core`, `jackson-annotations`, and other modules out of sync or outside the Boot-tested version set.

Common options:

1. Upgrade Spring Boot patch/minor to a release that includes the patched Jackson set, if available.
2. Use the dependency-version override mechanism supported by that Spring Boot release, applied consistently and tested.
3. If managing the Jackson BOM directly is necessary, clearly establish precedence between Boot BOM and Jackson BOM, then inspect the effective POM or final dependency graph.

Do not assume BOM import precedence behaves identically across all Maven/Gradle configurations. Inspect the actual selected versions rather than reading only declaration files.

### 4.1. Avoid Creating a New `ObjectMapper` to Fix Dependency Issues

If an error stems from dependency versions, instantiating `new ObjectMapper()` does not fix the classpath. Every mapper in the same classloader still uses the loaded Jackson classes. Fix the dependency graph and runtime packaging first.

## 5. Inventorying with Maven

Maven provides the `dependency:tree` goal to display the dependency graph. Filter by group/artifact to focus on Jackson:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=com.fasterxml.jackson.core:*
~~~

You can check additional module groups:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=com.fasterxml.jackson.core:*,com.fasterxml.jackson.datatype:*,com.fasterxml.jackson.dataformat:*
~~~

The `-Dverbose` flag displays conflicted/omitted nodes in many cases, revealing dependency paths requesting different versions from the selected one.

To locate a single artifact:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=com.fasterxml.jackson.core:jackson-databind
~~~

To view the POM after parent, profiles, and dependency management are applied:

~~~bash
mvn help:effective-pom
~~~

The effective POM helps determine which versions/properties/BOMs are actually participating in management. In multi-module projects, run commands on the appropriate module or root and inspect the graph of the module producing the deployable artifact.

### 5.1. Reading Dependency Tree Output

Illustrative output:

~~~text
com.example:orders-service
+- org.springframework.boot:spring-boot-starter-json
|  \- com.fasterxml.jackson.core:jackson-databind:jar:2.x.y:compile
|     +- com.fasterxml.jackson.core:jackson-annotations:jar:2.x.y:compile
|     \- com.fasterxml.jackson.core:jackson-core:jar:2.x.y:compile
\- com.vendor:partner-sdk
   \- (com.fasterxml.jackson.core:jackson-databind:jar:2.a.b:compile - omitted for conflict)
~~~

In this example, the partner SDK requested a different version, but Maven selected a version based on mediation and dependency management. Check whether the selected version is compatible with the SDK and other Jackson modules. Do not see `omitted for conflict` and assume everything is safely resolved.

### 5.2. Checking Scopes

Maven has scopes such as `compile`, `provided`, `runtime`, and `test`. Check the right scope because:

- A `test`-scoped dependency may let tests pass while production misses the module.
- A `provided` dependency may come from the container, and the server runtime may supply a different version.
- A `runtime` dependency may not appear on the compile classpath yet is required at runtime.
- A module may have different build profiles between CI and local machines.

Check the deployed module, active profiles, and test/runtime dependency graphs.

## 6. Inventorying with Gradle

Gradle provides the `dependencies` task to inspect graphs by configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Filter the output for Jackson or use `dependencyInsight` to see why a version was chosen:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Check other artifacts:

~~~bash
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-annotations --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-dataformat-yaml --configuration runtimeClasspath
~~~

Gradle configurations can include `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath`. Select the right configuration for the question at hand. A version present on the test runtime classpath is not guaranteed to be in the production runtime.

### 6.1. Reading `dependencyInsight`

`dependencyInsight` explains which paths requested a dependency and why Gradle picked the final version—such as conflict resolution, constraints, or platforms. It is essential for tracing an unexpected version back to the library pulling it in.

Do not inspect `dependencies` only on the root project in multi-project builds. Each module can have its own configurations and dependency graph. Inspect the module that builds the executable/fat JAR or is actually deployed.

## 7. Managing the Jackson BOM in Gradle

Without dependency management from Spring Boot or another platform, Gradle can import the Jackson BOM using `platform`:

~~~kotlin
val jacksonVersion = "JACKSON_BOM_VERSION"

dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
~~~

`JACKSON_BOM_VERSION` is a placeholder and must be replaced with an approved real version. Do not pin individual artifacts if the BOM already manages them.

If using the Spring Boot Gradle plugin or dependency management plugin, Boot may already provide platform/dependency constraints. Avoid adding a second platform without verifying ordering and precedence. Use `dependencyInsight` to confirm the result.

### 7.1. `platform` vs. `enforcedPlatform`

`platform(...)` contributes dependency constraints from the BOM to resolution. `enforcedPlatform(...)` applies stronger constraints and can force consumers to use the specified versions even when another dependency requests something else.

Do not use `enforcedPlatform` as a quick fix without understanding its impact on dependent modules or library consumers. For independently deployable applications, regular `platform` usually suffices; if enforcement is needed, document the reason and check the entire graph.

### 7.2. Version Catalogs Do Not Replace Resolution Inspection

Gradle version catalogs (`libs.versions.toml`) centralize aliases and declared versions. However, transitive dependencies can still request other versions; platforms, constraints, and conflict resolution still determine the final version. Version catalogs do not replace `dependencyInsight`.

## 8. How Maven and Gradle Resolve Conflicts Differently

Do not assume both build tools pick the same version just because the POM and Gradle build look similar.

| Aspect | Maven | Gradle |
|---|---|---|
| View graph | `dependency:tree` | `dependencies` |
| Trace version origin | Tree with dependency paths and omitted nodes | `dependencyInsight` |
| Version set management | `dependencyManagement` and imported BOM | `platform`, constraints, or dependency management |
| Default mediation rule | Typically nearest dependency in graph, unless controlled by `dependencyManagement` | Typically highest version requested, factoring in constraints/platforms/rules |
| Convergence control | Maven Enforcer `dependencyConvergence` | Constraints, platforms, resolution rules, and dependency locking |
| Classpaths to check | Scope/profile/module | Configuration/module |

Because resolution rules differ, building the same source with both tools can yield different runtime graphs. If a repository supports both Maven and Gradle, check both build paths as the project actually releases.

## 9. Signs of a Jackson Version Conflict

Several runtime errors can suggest an inconsistent classpath:

| Error | Possible Meaning |
|---|---|
| `NoSuchMethodError` | Code invokes a method missing in the loaded class; often an API mismatch |
| `NoSuchFieldError` | Field expected at compile time is absent at runtime |
| `AbstractMethodError` | Runtime implementation does not match expected API/abstract method |
| `NoClassDefFoundError` | Required class is missing or could not be initialized/loaded at runtime |
| `ClassNotFoundException` | Classloader could not locate the requested class |
| `LinkageError` | Class-level linking conflict or incompatibility |
| `InvalidDefinitionException` | May be an invalid model/configuration; do not assume version conflict by default |
| `JsonMappingException` | Data mapping error; inspect input/model before blaming dependencies |

Linkage errors often arise when code is compiled against one API while runtime loads a different artifact. However, not every Jackson exception is a version conflict. `InvalidDefinitionException` or `MismatchedInputException` commonly stem from DTOs, annotations, inputs, or configuration. Use stack traces and dependency graphs to identify the cause.

### 9.1. Why Can a Build Succeed While the Application Fails at Runtime?

Compile classpath and runtime classpath are not guaranteed to match. A dependency might be `provided`, excluded from packaging, or overridden by the container. A fat JAR might contain a different version than the IDE uses. An application server may have separate classloaders or shared Jackson libraries.

Thus, a successful build confirms only that the build step resolved against the build classpath; it does not prove the deployed artifact loads the right classes.

## 10. Checking Which Classes Are Actually Loaded at Runtime

When suspecting a version mismatch, print the JAR source of a class:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

public final class JacksonRuntimeInfo {
    private JacksonRuntimeInfo() {
    }

    public static void print() {
        var codeSource = ObjectMapper.class
                .getProtectionDomain()
                .getCodeSource();

        System.out.println("ObjectMapper loaded from: "
                + (codeSource == null ? "unknown" : codeSource.getLocation()));

        Package jacksonPackage = ObjectMapper.class.getPackage();
        System.out.println("Implementation version: "
                + jacksonPackage.getImplementationVersion());
    }
}
~~~

`getImplementationVersion()` may return `null` if the manifest lacks metadata. `CodeSource` may also be unavailable in some classloader/module environments. This is an investigative signal, not a substitute for a dependency report.

JVM class-loading logs can be used when needed:

~~~bash
java -Xlog:class+load=info -jar application.jar
~~~

On older Java runtimes, `-verbose:class` may help. Logs can be very large, so filter lines containing `com.fasterxml.jackson` when analyzing.

If `ObjectMapper` comes from a different JAR than the graph predicts, inspect packaging, container shared libraries, shading/relocation, plugin runtimes, and classloader ordering.

## 11. Inspecting Packaged Artifacts

The build tool's dependency graph is not the full story if packaging involves copy/shade/overlay steps.

Places to inspect:

- `BOOT-INF/lib` in a Spring Boot executable JAR.
- `WEB-INF/lib` in a WAR.
- Application server `lib` directories.
- JARs added by a Docker image or startup script.
- Libraries shaded/relocated into another JAR.
- Libraries supplied by the container or platform runtime.

For executable JARs, list archive contents to see which Jackson artifacts are actually packaged. For WARs or container images, check the final output and base image. Never draw runtime conclusions solely from the IDE classpath.

If multiple JARs contain `com/fasterxml/jackson/databind/ObjectMapper.class`, determine which classloader loads which copy. A shaded JAR might not be named `jackson-databind`, so searching by filename is insufficient; inspect JAR contents when needed.

## 12. Distinguishing Version Conflicts from Duplicate Classes

Two related but distinct situations:

- **Version conflict in the dependency graph:** multiple dependencies request different versions of the same module; the build tool picks one version.
- **Duplicate classes at runtime:** two different JARs both contain a class with the same fully qualified name, due to packaging, improper shading, or separate classloaders.

Dependency resolution can converge a Maven coordinate to one version yet still fail to guarantee no duplicate class exists from another artifact or manually copied JAR.

For hard-to-reproduce bugs, inspect both the graph and package contents. If running in a container, check both application libraries and server-provided libraries.

## 13. Checking Compatibility Across Jackson Groups

When inventorying, do not compare only `jackson-databind`. Check related components:

- `jackson-core` and `jackson-annotations` must be compatible with `jackson-databind`.
- `jackson-dataformat-*` modules typically align closely with the core/databind of the corresponding release train.
- `jackson-datatype-*` and `jackson-module-*` need versions matching the Jackson line they support.
- Third-party modules may support only a specific Jackson version range.
- The YAML module also depends on the YAML parser and that parser's API/behavior.
- Spring Boot/Spring Framework may have compatibility assumptions for the Jackson major version.

The Jackson BOM helps align BOM-managed artifacts. However, a BOM does not automatically guarantee that third-party modules, frameworks, plugins, or transitive parsers are compatible. Read module metadata/POMs and version support docs where available.

### 13.1. Do Not Just Compare Version Strings

Versions can carry different suffixes, qualifiers, patches, or majors. Never infer compatibility simply because two version strings look close. Consult the release train, BOM, dependency metadata, and migration guide for the exact module.

### 13.2. Do Not Mix Jackson 2.x and 3.x on the Same Binding Path

A major upgrade can change packages, artifact coordinates, APIs, Java requirements, and framework integrations. Do not simply bump the version number on one dependency while leaving the rest on another major. Choose a unified migration path, read the official migration guide, and upgrade modules/frameworks together according to the compatibility matrix.

If a project relies on a library not yet supporting the new major, evaluate upgrading that library, maintaining a boundary adapter, or deferring migration. Do not force a dependency via a constraint just to get a green build if runtime/API contracts are incompatible.

## 14. Tracing Dependencies That Pull Unwanted Versions

When `dependencyInsight` or `dependency:tree` shows an unwanted version, trace each path:

1. Identify the actual artifact and version.
2. See which dependencies request that version.
3. Inspect direct project dependencies and transitive dependencies.
4. Check parent POMs, imported BOMs, Gradle platforms, and constraints.
5. Check whether plugins or convention plugins add dependencies.
6. Check which profiles, variants, and configurations are being resolved.
7. Check whether exclusions or resolution rules alter the graph.

For example, an SDK may pull an older `jackson-databind`. If the project has a BOM, the graph may select the BOM version. That alone does not prove the SDK is compatible; check SDK documentation or run integration tests against the selected version.

Do not fix this blindly by adding a direct dependency. Doing so might alter the selected version while hiding the conflict source and creating future upgrade debt.

## 15. Using Maven Enforcer to Detect Non-Convergent Graphs

The Maven Enforcer Plugin has a `dependencyConvergence` rule to detect multiple versions of the same dependency in the graph. Example configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>ENFORCER_PLUGIN_VERSION</version>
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
~~~

The plugin version should be managed in the project's parent/build plugin management; the placeholder in the example must be replaced with a chosen version.

This rule catches conflicts project-wide, not just Jackson. Before enabling it in fail-build mode, inspect intentional differences and resolve them using appropriate BOMs/constraints/exclusions. Do not add broad suppressions to ignore all dependency mismatches.

Another rule like `requireUpperBoundDeps` can detect situations where a resolved version is lower than one requested in the graph, though it does not replace compatibility checks. Highest version does not automatically mean most compatible version.

## 16. Using Gradle Constraints and Dependency Locking

Gradle supports platforms/BOMs, dependency constraints, and resolution strategies. For projects needing a consistent Jackson release train, prefer a unified platform declaration instead of forcing individual modules with scattered rules.

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion"))
}
~~~

If a specific constraint is required, document the reason and scope:

~~~kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly(jacksonVersion)
            }
            because("Keep databind aligned with the approved Jackson BOM")
        }
    }
}
~~~

The constraint example only illustrates the technique; if a BOM already manages the artifact, do not repeat constraints per module. A strict constraint can fail resolution when another dependency demands an incompatible version, which is generally preferable to silently picking a version, though it must be handled intentionally.

Dependency locking pins resolved versions so subsequent builds produce repeatable results. Locking does not replace choosing safe versions: if a lockfile holds an old version, proactively update the lock when an upgrade is approved.

## 17. Exclusions: Use Only When You Understand the Dependency Path

Maven and Gradle allow excluding a transitive dependency along a specific dependency path. This helps when a library pulls an unneeded module or when a version conflict is resolved via a shared BOM.

Maven exclusion example:

~~~xml
<dependency>
    <groupId>com.vendor</groupId>
    <artifactId>partner-sdk</artifactId>
    <exclusions>
        <exclusion>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

After excluding, the project must supply a compatible dependency if the SDK actually needs it. Exclusions can cause missing classes at runtime if you misunderstand the dependency path.

Do not apply global exclusions to hide all Jackson dependencies. Identify the artifact, entry path, and version policy first; after editing, re-run the dependency tree to verify the graph.

## 18. Inventorying Modules by Usage Need

Do not add every Jackson module "just in case". Every module increases the dependency graph, maintenance surface, and risk of conflicts.

A helpful inventory table:

| Module | Needed? | Used by? | Dependency Source | Resolved Version |
|---|---|---|---|---|
| `jackson-databind` | Yes/No | DTO binding, Tree Model | Direct/starter | From graph |
| `jackson-core` | Yes/No | Parser/generator | Usually transitive | From graph |
| `jackson-annotations` | Yes/No | Annotations | Usually transitive | From graph |
| `jackson-datatype-jsr310` | Yes/No | `java.time` | Direct/module bean | From graph |
| `jackson-module-kotlin` | Yes/No | Kotlin models | Direct/starter | From graph |
| `jackson-dataformat-yaml` | Yes/No | YAML import/export | Direct | From graph |
| `jackson-dataformat-xml` | Yes/No | XML integration | Direct | From graph |
| Third-party module | Yes/No | Specific types/domains | SDK/framework | Per module metadata |

Verify whether a module is actually used in production, tests, or build tooling. If a module serves only tests, scope it to `test` appropriately; if production code uses classes from a module, it must be present at runtime.

## 19. Checking Security Advisories and Dependency Vulnerabilities

Jackson, YAML parsers, and transitive dependencies may receive security patches. Version inventorying is not only about catching linkage errors; it also identifies unsupported versions or applicable advisories.

Workflow should include:

- Scanning resolved dependencies, not just direct declarations.
- Checking advisories by affected `groupId`, `artifactId`, and version.
- Distinguishing runtime dependencies from test-only ones if the scanner reports scope.
- Reading exploitation conditions: code paths, polymorphic typing config, input trust boundaries, and classpaths can affect risk severity.
- Preferring patches in supported release lines or upgrading the framework/BOM when necessary.
- Re-scanning the final artifact after changing versions.

Do not assume an application is unaffected simply because it does not invoke a method directly; a transitive library might call Jackson on the application's behalf. Conversely, do not assume a CVE is definitely exploitable without checking applicability conditions. Use official advisories and scanning tools as inputs for assessment.

### 19.1. SBOMs Show What Was Actually Released

A Software Bill of Materials (SBOM) lists components inside an artifact. SBOMs can be generated in CycloneDX or SPDX format using plugins/tools suited to your build pipeline.

Generate SBOMs from the released artifact or resolved dependency graph, not just declaration files. This tells operations exactly which Jackson and YAML parser versions are deployed and aids triage when new advisories appear.

## 20. Checking Runtime Classpath and Packaging in CI

A helpful pipeline can execute:

~~~text
Resolve dependencies
       |
       v
Inspect Jackson dependency graph
       |
       v
Enforce convergence / approved platform
       |
       v
Compile and run unit tests
       |
       v
Run Spring integration tests
       |
       v
Build executable artifact
       |
       v
Inspect packaged libraries / generate SBOM
       |
       v
Scan vulnerabilities
       |
       v
Publish artifact with dependency metadata
~~~

Not every project needs every step in the same job. However, dependency graphs, integration tests, and vulnerability scans should run on the exact profile/variant being released.

In multi-module builds, check the actually deployed modules and shared modules. With Docker, scan the image or image SBOM as base images and runtime libraries can also add components outside the Maven/Gradle graph.

## 21. Upgrading Jackson Step by Step

A version change should follow a clear plan:

1. **Record current state:** export dependency tree/insight for runtime and test.
2. **Identify version owner:** Spring Boot BOM, Jackson BOM, parent POM, Gradle platform, or version catalog.
3. **Define upgrade goal:** security patch, bug fix, Java/framework compatibility, or major migration.
4. **Read release notes/migration guide:** review API changes, behavior changes, and Java requirements.
5. **Align the artifact set:** core, annotations, databind, and related modules.
6. **Check transitive dependencies:** verify SDKs, frameworks, and third-party modules support the target version.
7. **Update dependency management:** update the single version-management point; avoid piecemeal pinning.
8. **Re-resolve the graph:** confirm no unexpected versions or mixed major modules.
9. **Run tests:** unit, serialization contract, Spring MVC, YAML/XML if used, security, and integration.
10. **Build final artifact:** inspect actual JAR/WAR/container.
11. **Run vulnerability/SBOM scan:** confirm the release contains the right versions.
12. **Deploy with monitoring:** watch logs for linkage errors, mapping errors, latency, and parsing failures after upgrading.

Patch/minor upgrades within the same release line usually carry fewer contract changes than a major migration, yet still need testing. Major migrations require a dedicated workstream because they can change packages/APIs, Java baselines, or framework integrations.

## 22. Tests to Run After Aligning Versions

Depending on which features the project uses, the test suite may cover:

- Reading/writing DTOs with constructors, records, builders, and generic types.
- `java.time`, `Optional`, Kotlin, or custom modules.
- Naming strategies, inclusion, mix-ins, and custom serializers/deserializers.
- Polymorphic deserialization with allowlists and unfamiliar type IDs.
- Nulls, missing fields, coercion, and unknown properties.
- YAML/XML if format modules are used.
- Duplicate-key detection and parser constraints if enabled.
- Spring MVC `MockMvc` to verify message converters.
- `RestTemplate`/`WebClient`/custom message converters or codecs.
- Runtime smoke tests on the executable JAR/container.
- Concurrency tests if custom serializers/deserializers hold state.

A test that only checks `new ObjectMapper().writeValueAsString()` does not represent the Spring-managed production mapper. Use real configurations and integration points.

## 23. Anti-Patterns When Resolving Dependency Conflicts

### 23.1. Pinning Only `jackson-databind` and Ignoring Core

This can create a mismatch between databind and core/annotations. Use a unified BOM or platform.

### 23.2. Adding the Jackson BOM Without Checking the Boot BOM

This can unintentionally override framework version management. Inspect the effective POM/Gradle graph after adding it.

### 23.3. Inspecting Only the Compile Classpath

Runtime or test runtime classpaths may differ. Inspect the configuration actually deployed.

### 23.4. Believing a Green Build Means Runtime Compatibility

Packaging, classloaders, containers, and shaded JARs can alter which classes are loaded. Inspect packaged artifacts and run smoke tests.

### 23.5. Excluding Transitive Dependencies Wholesale

This can cause missing classes or break SDK compatibility. Exclude along specific dependency paths for documented reasons and re-resolve the graph.

### 23.6. Picking the Latest Version Without Reading Compatibility

A module's latest version may require a new Jackson/framework major. Select versions according to BOMs, release notes, and compatibility matrices.

### 23.7. Suppressing All Dependency Convergence Warnings

This hides real conflicts. Suppress only understood and documented exceptions.

### 23.8. Scanning Only Direct Dependencies

Advisories may stem from transitive artifacts. Scan the resolved graph or SBOM of the released artifact.

### 23.9. Upgrading Dependencies Without Testing Integrations

A mapper in a service can differ from the mapper in an HTTP converter or message codec. Test every boundary that uses Jackson.

### 23.10. Mixing Jackson Major Versions

This can cause package/API mismatches and linkage errors. Choose a unified migration path; do not mix 2.x and 3.x on the same binding path.

## 24. Dependency Inventory Report Template

A concise yet useful report should include these columns:

| Field | Content |
|---|---|
| Application module | Module producing the deployed JAR/WAR/image |
| Build tool | Maven or Gradle and version |
| Framework | Spring Boot/Spring Framework version if applicable |
| Jackson BOM owner | Boot BOM, Jackson BOM, or other platform |
| Artifact | `groupId` and `artifactId` |
| Requested versions | Versions requested by dependencies |
| Selected version | Final version on the configuration |
| Dependency path | Direct/transitive dependency bringing the artifact in |
| Scope/configuration | `compile`/`runtime`/`test`/`provided` or Gradle configuration |
| Runtime location | JAR inside artifact/container or code source |
| Advisory status | Scan result and assessed impact |
| Action | Keep, align, deliberately exclude, or upgrade |

Illustrative table example:

| Artifact | Selected Version | Pulled By | Notes |
|---|---|---|---|
| `jackson-databind` | `RESOLVED_VERSION` | Spring starter, SDK | Check BOM owner |
| `jackson-core` | `RESOLVED_VERSION` | databind/dataformat | Must be compatible with databind |
| `jackson-annotations` | `RESOLVED_VERSION` | databind/module | Check version alignment |
| `jackson-datatype-jsr310` | `RESOLVED_VERSION` | Application | Check date/time tests |
| `jackson-dataformat-yaml` | `RESOLVED_VERSION` | Config import | Check transitive YAML parser |

`RESOLVED_VERSION` values are placeholders for actual outputs; never fill in versions by guessing.

## 25. Inventory and Conflict-Detection Checklist

Before concluding Jackson dependencies are stable, answer:

- Have `jackson-core`, `jackson-annotations`, `jackson-databind`, and active modules been listed?
- Have direct dependencies and all transitive paths been identified?
- Have resolved versions on the runtime classpath been inspected?
- Have test classpaths and release profiles/variants been checked?
- Is there a clear Jackson BOM or platform as the version-management source?
- If using Spring Boot, has Boot BOM ownership of Jackson been verified?
- Are there any piecemeal version pins drifting from the BOM?
- Are dataformat/datatype modules compatible with the release train?
- Do third-party modules support the selected Jackson version?
- Are there duplicate classes, shaded JARs, or server-provided libraries?
- Which JAR does runtime actually load `ObjectMapper` from?
- Are appropriate convergence/constraint/locking rules enabled in CI?
- Have advisories been scanned against the resolved dependency graph or released SBOM?
- After upgrading, have serialization, deserialization, and integration tests been run?

## 26. Conclusion

Jackson inventorying must rely on the resolved dependency graph and actual running artifacts, not solely on lines declared in build files. Jackson spans multiple related artifacts such as core, annotations, databind, datatype, modules, and dataformats; these can be pulled in by Spring Boot, SDKs, or transitive libraries. Use the Jackson BOM or Spring Boot dependency management to maintain a consistent release train, then use Maven `dependency:tree`/effective POM or Gradle `dependencies`/`dependencyInsight` to trace selected versions.

When mismatches appear, identify the dependency path, scope/configuration, BOM owner, runtime classloader, and packaged JAR contents before fixing. Avoid piecemeal pinning, broad exclusions, or upgrading one artifact alone without checking the rest. Add dependency convergence, locking, and vulnerability/SBOM scans to your workflow as appropriate; when upgrading, align the entire artifact set, read migration guides, run tests at the actual Spring/HTTP/message boundaries, and verify the final artifact. This workflow catches version conflicts early, prevents deployment-only linkage errors, and keeps Jackson dependencies controllable across operations, security patches, and future upgrades.
