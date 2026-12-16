# Controlling Transitive Dependencies in a Multi-Module Build Graph

## 1. Why Must Transitive Dependencies Be Controlled?

In a multi-module project, a module may not declare a library directly yet still receive it through another dependency:

~~~text
:application
  -> :shared-kernel
      -> spring-data-jpa
          -> hibernate-core
              -> jakarta.persistence
~~~

If the application receives Spring Data/Hibernate on its compile classpath, a use case can import the framework even though the application's build file has no such declaration. This is **transitive dependency leakage**: a library enters a module through one or more intermediate edges in the build graph.

Consequences:
- Inner modules can compile against framework APIs they should not know about.
- Version conflicts across dependency branches.
- Runtime classpath contains unnecessary or incompatible libraries.
- The build changes unexpectedly when the dependency graph is re-resolved.
- Security vulnerabilities enter through indirect libraries without the team noticing.

This lesson belongs to the **Architecture Testing** chapter of Clean Architecture. After this lesson, learners can read a dependency graph, trace the path pulling a library into a module, restrict exported APIs, align/lock versions, and block unauthorized dependencies in CI.

## 2. Distinguishing Project Dependencies from External Dependencies

A build graph has two main node types:

- **Project/module dependency:** a module inside the repository, such as `:application -> :domain`.
- **External dependency:** a library resolved from a repository, such as `org.springframework:spring-context`.

Each edge also has a configuration/scope:
- Compile API: a dependency required by consumers when a module's public API exposes that type.
- Implementation: a module-internal dependency.
- Runtime: required at runtime but not needed to compile consumer sources.
- Test: only needed for test sources/test runtime.

~~~mermaid
flowchart TD
    APP[":application"] --> DOMAIN[":domain"]
    APP --> SHARED[":shared-kernel"]
    SHARED --> SPRING["spring-context"]
    SHARED --> JPA["spring-data-jpa"]
    JPA --> HIB["hibernate-core"]
    HIB --> API["jakarta.persistence"]
    BOOT[":bootstrap"] --> APP
    BOOT --> REST[":adapter-rest"]
    BOOT --> SQL[":adapter-sql"]
    SQL --> JPA
~~~

If `:shared-kernel` is only supposed to hold value objects and domain types yet declares Spring Data, every module depending on it can receive unnecessary dependencies. Always inspect the full path, not just the build file of the affected module.

## 3. Desired Graph Under Clean Architecture

A typical module structure has the following dependency direction:

~~~text
:domain
:application          -> :domain
:adapter-rest         -> :application, :domain
:adapter-persistence  -> :application, :domain
:adapter-payment      -> :application, :domain
:bootstrap            -> modules needed for wiring
~~~

Principles:
- `domain` does not pull in ORMs, web frameworks, messaging clients, or database drivers.
- `application` depends only on domain and abstractions/ports it owns.
- Adapters are allowed to pull in their corresponding drivers/frameworks.
- `bootstrap` is the outermost module and can see implementations for wiring.
- Shared modules must stay small, have clear ownership, and not become a dumping ground for convenience dependencies.

Distinguish **source dependencies** from **resolved dependencies**. A module may only import an interface from application, yet the runtime graph can still pull in many adapter libraries via an unnecessary transitive dependency.

## 4. Tracing Paths with Gradle

Gradle provides two key commands:

~~~bash
./gradlew :application:dependencies --configuration compileClasspath
./gradlew :application:dependencyInsight --dependency spring-data-jpa --configuration compileClasspath
~~~

- `dependencies` displays the resolved dependency tree for a configuration.
- `dependencyInsight` explains why a module appears, which path pulls it in, and which version is selected.

Check both compile and runtime:

~~~bash
./gradlew :application:dependencies --configuration compileClasspath
./gradlew :application:dependencies --configuration runtimeClasspath
./gradlew :application:dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
~~~

Abbreviated sample output:

~~~text
:application:compileClasspath
+--- project :shared-kernel
|    \--- org.springframework.data:spring-data-jpa:3.4.1
|         \--- org.hibernate.orm:hibernate-core:6.6.4.Final
\--- project :domain
~~~

The path shows that Spring Data comes from `:shared-kernel`. Fixing the source module causing the leakage is usually better than adding exclusions in every consumer.

## 5. Using `api` and `implementation` Properly in Gradle

With the `java-library` plugin, these two configurations have distinct meanings:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api(project(":domain"))
    implementation("com.fasterxml.jackson.core:jackson-databind:<approved-version>")
}
~~~

- `api` exposes the dependency on the consumer's compile classpath because the module's public API requires that type.
- `implementation` keeps the dependency internal to the module's compile classpath; consumers do not receive it as a compile dependency.
- `implementation` can still appear on the application's runtime classpath.

For example, if an application public method returns `CourseId` from domain, application may need `api(project(":domain"))` so consumers can compile. If application only uses Jackson internally, do not export Jackson with `api`.

Do not turn every `implementation` into `api` to "fix compile errors." That widens the API surface and spreads transitive dependencies across modules.

## 6. Centralizing Versions and Handling Version Conflicts

Two branches may request different versions of the same library:

~~~text
:adapter-rest -> jackson-databind 2.17.x
:adapter-payment -> sdk-payment -> jackson-databind 2.15.x
~~~

Gradle typically picks a version via conflict resolution, but the chosen version does not automatically prove compatibility with every consumer. Use a platform/BOM or dependency constraints to define allowed versions:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<approved-version>"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

Constraints can be declared in a dependency management module:

~~~kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("<approved-version>")
            }
            because("Adapters need the same tested Jackson line")
        }
    }
}
~~~

Use `strictly` when you genuinely want the build to fail if a branch requests a version outside the allowed range. For libraries with an official BOM, prefer the vendor's BOM rather than manually pinning unrelated artifacts.

Do not force a version merely to make the dependency tree look uniform. Run compatibility tests and check release notes when upgrading or downgrading versions.

## 7. Exclusions Only Remove a Dependency on One Edge

Gradle lets you exclude a transitive dependency from a single declaration:

~~~kotlin
dependencies {
    implementation("com.acme:legacy-client:<version>") {
        exclude(
            group = "org.slf4j",
            module = "slf4j-simple"
        )
    }
}
~~~

An exclusion removes the dependency from that branch; if another dependency still pulls the same module in, the library can continue appearing in the graph.

Maven has a similar mechanism:

~~~xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>legacy-client</artifactId>
  <version>${spring.version}</version>
  <exclusions>
    <exclusion>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Before excluding, determine whether the removed library is used by another dependency at runtime. Mistaken exclusions can cause `NoClassDefFoundError` or `NoSuchMethodError`. After making changes, re-resolve the graph and run integration tests on the real runtime classpath.

## 8. Managing Dependencies in Maven

Maven can inspect paths using:

~~~bash
mvn -pl application -am dependency:tree
mvn -pl application dependency:tree -Dincludes=org.springframework.data:spring-data-jpa
~~~

`dependencyManagement` manages versions/scopes for dependencies when a module declares them; it does not automatically add dependencies to the module.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>${spring.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

To block unauthorized transitive dependencies, Maven Enforcer provides the `bannedDependencies` rule:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>${maven.enforcer.version}</version>
  <executions>
    <execution>
      <id>ban-framework-from-domain</id>
      <goals><goal>enforce</goal></goals>
      <configuration>
        <rules>
          <bannedDependencies>
            <searchTransitive>true</searchTransitive>
            <excludes>
              <exclude>org.springframework.data:spring-data-jpa</exclude>
              <exclude>org.hibernate.orm:hibernate-core</exclude>
            </excludes>
          </bannedDependencies>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

Place appropriate rules in the `domain` and `application` modules; do not apply the same allow/deny list to the persistence adapter that actually needs an ORM. Enforcer inspects the resolved Maven dependency graph and does not replace class/package dependency tests.

## 9. Automatically Blocking Transitive Dependencies with Gradle

You can add a verification task for inner-layer modules. For example, in `application/build.gradle.kts`:

~~~kotlin
import org.gradle.api.artifacts.component.ModuleComponentIdentifier

val forbiddenModules = setOf(
    "org.springframework.data:spring-data-jpa",
    "org.hibernate.orm:hibernate-core"
)

tasks.register("verifyInnerLayerDependencies") {
    doLast {
        listOf("compileClasspath", "runtimeClasspath").forEach configurationLoop@ { name ->
            val configuration = configurations.findByName(name)
                ?: return@configurationLoop
            configuration.incoming.resolutionResult.allComponents.forEach componentLoop@ { component ->
                val module = component.id as? ModuleComponentIdentifier
                    ?: return@componentLoop
                val coordinate = module.group + ":" + module.module

                if (coordinate in forbiddenModules) {
                    throw GradleException(
                        "Forbidden transitive dependency in :application: " +
                            coordinate + " via " + name
                    )
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn("verifyInnerLayerDependencies")
}
~~~

The task traverses all resolved components, catching indirect dependencies in compile/runtime classpaths as well. Declare this task only in modules that need protection and adjust the list according to actual policy. If the project uses custom configurations, add them to the list being checked.

In large projects, you can package the rule into a shared convention plugin so every inner module applies it consistently. Do not keep the forbidden list in an isolated file and forget to apply the plugin to modules.

## 10. Locking the Graph for Reproducible Builds

Version ranges or dynamic versions such as `1.+` allow the graph to change over time without editing source files. Dependency locking records the resolved versions so subsequent builds use the same selection.

Gradle:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Generate/update lock state when intentionally upgrading dependencies:

~~~bash
./gradlew :application:test --write-locks
git diff
~~~

Review lockfiles alongside build script changes. Lockfiles make versions reproducible, though they do not by themselves prove artifacts are trustworthy or vulnerability-free. Combine with dependency verification/checksums and vulnerability scanning per your organization's pipeline.

With Maven, use fixed versions, centrally managed BOMs, and Enforcer convergence rules; pick an appropriate lock/flatten tool if your organization requires an immutable graph. Avoid dynamic versions for production dependencies.

## 11. Testing the Build Graph and Source Graph at Different Layers

Good dependency verification spans multiple layers:

| Check | Tool/location | What it proves |
| --- | --- | --- |
| Transitive dependency path | Gradle dependencies / Maven dependency:tree | Who pulls the library in and which version is selected |
| Forbidden dependencies | Gradle verification task / Maven Enforcer | Build fails when a module receives an unauthorized dependency |
| Source code dependencies | ArchUnit | Classes/packages do not import layers or frameworks in the wrong direction |
| Module compile boundary | JPMS, Gradle/Maven module graph | Modules cannot declare or compile unauthorized dependencies |
| Runtime integration | Integration tests | Runtime classpath and wiring work properly |

For example, Enforcer/Gradle can prove `domain` does not transitively receive Hibernate; ArchUnit checks that domain classes do not import `jakarta.persistence`; integration tests verify that the persistence adapter still initializes properly with Hibernate in the right module.

Do not replace dependency graph tests with ArchUnit: ArchUnit inspects bytecode dependencies of compiled classes, not the full resolved graph, versions, classifiers, or runtime variants.

## 12. Process When a Module Receives an Unwanted Dependency

When an inner module unexpectedly has a framework on its classpath:

1. Run `dependencyInsight` or `dependency:tree` to find the entry path.
2. Identify which repository module owns the first direct dependency.
3. Check whether the declaration uses `api`, `implementation`, `compileOnly`, or which Maven scope.
4. Move the dependency to an adapter module if the framework only serves infrastructure.
5. If the dependency is genuinely needed, revisit ownership of the abstraction and public API.
6. Use exclusions only when the dependency is unnecessary at runtime and not required by another branch.
7. Check version convergence, lockfiles, and vulnerability reports.
8. Run dependency verification, architecture tests, and unit/integration tests.

Example: `application` needs the `EnrollmentRepository` interface. That interface should be defined in application. `adapter-persistence` depends on application to implement the interface and declares Spring Data/Hibernate there. Do not move Spring Data into application just because the repository implementation sits in the wrong module.

## 13. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Reading only direct dependencies | Misses frameworks entering via intermediate modules | Inspect the resolved graph |
| Exporting every dependency with `api` | Consumers receive unnecessary compile dependencies | Use `implementation` by default |
| Using a shared module to bundle every library | Inner layers become polluted with frameworks | Keep shared kernel small with minimal dependencies |
| Excluding dependencies without runtime checks | Missing classes/methods at runtime | Resolve graph and run integration tests |
| Pinning versions across multiple modules | Version drift | BOM/platform/central constraints |
| Using dynamic versions | Builds change unexpectedly | Fixed versions and dependency locking |
| Running dependency tree only manually | Regressions slip into CI | Enforcer/verification tasks |
| Using ArchUnit instead of dependency analysis | Misses versions/variants/runtime graph | Combine build graph and bytecode rules |

Review checklist:
- Does any inner module receive a framework/driver via transitive dependencies?
- Which module starts the dependency path?
- Is the dependency needed at compile, runtime, or test time?
- Does the public API truly expose the dependency's types to justify `api`?
- Are version conflicts resolved intentionally via BOMs/constraints?
- Do exclusions cause missing runtime dependencies?
- Does the build lock versions and verify artifacts?
- Do rules blocking transitive dependencies run in CI?
- Do ArchUnit and module boundaries protect source dependencies?
- Do integration tests confirm runtime wiring after graph changes?

## 14. Summary

The build graph is the executable enforcement of module architecture. A dependency can enter an inner layer through multiple intermediate edges even when that module does not declare it directly. Therefore, you must inspect the **resolved transitive graph**, not only the dependency list in the build file.

In Clean Architecture, keep domain/application lightweight and independent; place frameworks/drivers in adapters; use `api` only when public contracts must export types; use BOMs/constraints to align versions; verify exclusions; lock dependencies; and automatically block forbidden modules in CI.

**The Dependency Rule must hold in both the source graph and the build graph.** Architecture tests verify class dependencies; Gradle/Maven verify modules, versions, and transitive dependencies; integration tests confirm the application still runs properly once the graph is controlled.
