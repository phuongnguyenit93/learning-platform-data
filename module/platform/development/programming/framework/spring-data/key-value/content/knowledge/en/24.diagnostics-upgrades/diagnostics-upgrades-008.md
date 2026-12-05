# Dependency Analysis to Find Spring Data Version Conflicts

When a Spring Data KeyValue application runs into repository initialization errors or runtime class linkage errors, the cause may lie in the **dependency graph**: multiple Spring Data modules are pulled in with incompatible versions. Modules such as Spring Data Commons and Spring Data KeyValue are released together in a release train; mixing versions from different release trains can cause one module to call an API that the other module does not provide.

The reliable way to resolve this is to inspect the dependency graph and runtime classpath first, identify which dependency introduces the conflicting version, and then align the entire Spring Data group using Spring Boot dependency management or the appropriate Spring Data BOM. Only add an exclusion or force an individual version after understanding the dependency path and verifying compatibility.

## Objectives

After this lesson, you will be able to:

- Read a dependency tree to find the resolved Spring Data versions.
- Distinguish directly declared dependencies from transitive dependencies.
- Use Maven effective POM, dependency tree, and Gradle `dependencyInsight`.
- Understand the role of the Spring Boot BOM and Spring Data BOM.
- Recognize errors commonly tied to binary conflicts such as `NoSuchMethodError`, `NoClassDefFoundError`, and `AbstractMethodError`.
- Distinguish dependency errors from repository configuration or component scanning errors.
- Fix conflicts at the root cause and re-verify both compile and runtime classpaths.
- Upgrade Spring Data KeyValue together as a compatible version group.

## 1. Why Can Spring Data Modules Conflict?

A Spring Data KeyValue application may depend on several modules:

- Spring Data KeyValue provides `KeyValueTemplate`, `KeyValueOperations`, and adapter abstractions.
- Spring Data Commons provides `Repository`, `CrudRepository`, `Pageable`, mapping infrastructure, and query derivation.
- Other Spring Data modules may be pulled in by starters or integration libraries.
- Spring Framework provides the container, bean lifecycle, conversion, and foundational APIs.
- Spring Boot dependency management may manage the corresponding Spring Framework and Spring Data versions.

Modules within the same ecosystem call each other's APIs. If compiled against one version while loading a different version at runtime, a method or class required by bytecode may no longer exist.

Conceptual example:

~~~mermaid
flowchart TD
    A["Application"] --> B["spring-data-keyvalue"]
    A --> C["Another starter / module"]
    B --> D["spring-data-commons version A"]
    C --> E["spring-data-commons version B"]
    D --> F["Repository / Mapping API"]
    E --> F
    F --> G["Resolved runtime classpath"]
~~~

Maven and Gradle have different resolution rules. Maven typically picks the dependency closest to the project; at equal depth, declaration order can decide. Gradle typically picks the higher version among competing versions, unless a platform, constraint, strict version, or resolution rule specifies otherwise. Therefore, read why the build tool selected a version rather than looking only at the version written in one dependency declaration.

### Direct and Transitive Dependencies

| Type | Meaning | Example |
|---|---|---|
| Direct dependency | Declared directly in the application's build file | Application declares `spring-data-keyvalue` |
| Transitive dependency | Pulled in by another dependency | Another module pulls in `spring-data-commons` |
| Dependency management | Governs the version used when a dependency omits a version or when versions are managed | Spring Boot BOM |
| Constraint / resolution rule | Rules influencing version selection | Gradle constraint or Maven `dependencyManagement` |

Do not look solely at the lines inside the `dependencies` block. A module that does not appear directly can still end up on the runtime classpath via transitive dependencies.

## 2. Identify Baseline Versions Before Fixing

Start by identifying:

1. Spring Boot version (if the application uses Boot).
2. Managed Spring Framework version.
3. Spring Data release train version selected by dependency management.
4. Actual resolved versions of `spring-data-commons` and `spring-data-keyvalue`.
5. Whether any other Spring Data module is pulling in a different version.

Spring Data releases multiple modules together in a release train. Modules from the same release train are tested and managed as a compatible group. Prefer letting dependency management select Spring Data modules in lockstep instead of pinning versions per artifact manually.

### Spring Boot Application

When using Spring Boot, the Boot BOM is normally the primary version management source. It selects a set of Spring Framework and Spring Data versions compatible with that Boot version.

If the project uses the Spring Boot parent or Boot's dependency management plugin, avoid adding individual versions to specific Spring Data modules unless there is a verified compatibility reason.

### Non-Spring Boot Application

If the application manages Spring Data directly, you can import the Spring Data BOM to align Spring Data modules to the same release train. At the same time, manage Spring Framework and foundational libraries according to the corresponding compatibility matrix.

Do not grab a random version from an artifact page and pin it individually on `spring-data-keyvalue` while leaving `spring-data-commons` on a different release train.

## 3. Reading the Dependency Tree with Maven

The Maven Dependency Plugin can display the dependency graph Maven resolves for the project.

### Showing Spring Data Dependencies

~~~bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:*
~~~

The output shows which module pulls each artifact in and which version was selected. Depending on the plugin version, the output may contain `omitted for conflict` lines indicating dependencies dropped during mediation.

Illustrative example:

~~~text
com.example:catalog:jar
+- org.springframework.data:spring-data-keyvalue:jar:4.x
|  \- org.springframework.data:spring-data-commons:jar:4.x
\- com.example:legacy-integration:jar
   \- org.springframework.data:spring-data-commons:jar:3.x
      (omitted for conflict with 4.x)
~~~

The version numbers in the example only illustrate two diverging branches. Do not use them as upgrade recommendations.

### Viewing the Full Dependency Tree

~~~bash
mvn dependency:tree -Dverbose
~~~

If the output is too long, filter by the `groupId` or `artifactId` under investigation:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:spring-data-commons
mvn dependency:tree -Dverbose -Dincludes=org.springframework.data:spring-data-keyvalue
~~~

### Viewing the Effective POM

The dependency tree shows the resolved graph. The effective POM lets you inspect inherited and merged configurations, including the parent POM, `dependencyManagement`, and active profiles:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Look for:

- `dependencyManagement` entries for `org.springframework.data`.
- Version of `spring-data-commons`.
- Version of `spring-data-keyvalue`.
- Parent or imported BOMs managing the versions.
- Whether any profile overrides dependency management.

### Viewing the Runtime Classpath

You can export the runtime classpath to inspect the exact artifacts the application uses when running:

~~~bash
mvn dependency:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-classpath.txt
~~~

Compare compile and runtime when errors only occur at runtime or during packaging. Build tools can resolve different dependencies across scopes.

## 4. Reading the Dependency Graph with Gradle

Gradle has two particularly useful commands:

### Viewing the Entire runtimeClasspath

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

On Windows PowerShell, you can run:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

Look for lines containing `spring-data-commons`, `spring-data-keyvalue`, and related Spring Data modules. Gradle displays the selected version and may annotate versions upgraded by conflict resolution or constraints.

### Using dependencyInsight to Trace Where a Dependency Is Pulled From

~~~bash
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
~~~

Inspect KeyValue specifically:

~~~bash
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
~~~

`dependencyInsight` shows:

- Which dependencies request the artifact.
- The transitive path leading to the artifact.
- Requested versions.
- Final selected version.
- Constraints, platforms, or rules influencing resolution.

### Checking compileClasspath

If compilation succeeds while runtime fails, compare the two configurations:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Dependencies may be declared with different scopes or configurations. Do not assume successful compilation proves the runtime classpath is compatible.

## 5. Recognizing Errors Caused by Version Mismatches

Several errors commonly occur when bytecode was compiled against a different API than the one present at runtime.

| Error | Common Meaning | Investigation Direction |
|---|---|---|
| `NoSuchMethodError` | Class was loaded, but the method required by the caller does not exist on the runtime class | Compare versions of the class declaring the method and the module calling it |
| `NoClassDefFoundError` | JVM could not load a needed class at runtime; may be due to missing dependency or earlier initialization failure | Check `runtimeClasspath` and the root cause |
| `ClassNotFoundException` | Code uses dynamic class loading by name and cannot find the class | Check classpath, optional dependencies, and classloader |
| `AbstractMethodError` | Runtime implementation does not provide an abstract method required by the caller | Check whether interface and implementation differ in binary version |
| `IncompatibleClassChangeError` | Class/interface structure changed incompatibly with compiled bytecode | Check the API module and implementation module |
| `BeanCreationException` | Spring could not create a bean; this is a wrapper whose cause may lie deep in the cause chain | Read the entire nested cause chain before concluding |

### NoSuchMethodError

Log example:

~~~text
java.lang.NoSuchMethodError:
  'some.Type some.Library.someMethod(...)'
~~~

This usually means the code calling the method was compiled against an API that the current runtime class lacks. Determine:

1. Which artifact owns the class containing the method?
2. Which artifact is loaded at runtime?
3. Is that artifact the exact version the caller was compiled against?
4. Which dependency pulled in the runtime version?

Fix the dependency graph properly and then clean/rebuild. Clearing IDE caches alone does not fix versions resolved by the build tool.

### NoClassDefFoundError

This can happen when a dependency is missing in runtime scope, was accidentally excluded, or a class failed to initialize on first access and the JVM reports an error on subsequent access. Check the first `Caused by` line and the exact class name.

If the error is `Could not initialize class`, find the initial initialization exception. Blindly adding an artifact back may not resolve the underlying cause.

### BeanCreationException Is Not Always a Dependency Conflict

Examples:

- Repository package was not scanned.
- Missing `KeyValueTemplate` bean.
- Multiple beans of the same type without a qualifier.
- Query method references a nonexistent property.
- Adapter is incompatible with `QueryEngine`.
- Binary dependency incompatibility.

Read the nested cause. If the root cause is `NoSuchMethodError`, investigate the classpath. If it is `NoSuchBeanDefinitionException`, check bean configuration and component/repository scanning first.

## 6. Aligning Versions with the Spring Boot BOM

In a Spring Boot application, use the dependency management provided by Boot to keep versions aligned.

Maven example importing the Boot BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

If the project already uses `spring-boot-starter-parent`, re-importing the same BOM is usually unnecessary. Keep a single consistent source of version management.

In Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${springBootVersion}"
    )

    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

If using the Spring Boot Gradle plugin and dependency management plugin, the configuration can follow how your project already manages the BOM. There is no need to declare a duplicate `platform` if the plugin already supplies the corresponding dependency management.

## 7. Aligning Versions with the Spring Data BOM

Non-Spring Boot applications can use the Spring Data BOM to manage Spring Data modules from the same release train.

Maven:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Gradle:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.data:spring-data-bom:${springDataRelease}"
    )

    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

The Spring Data BOM aligns the Spring Data modules managed by that BOM. It does not replace managing Spring Framework, logging, JSON, or other foundational dependencies that live outside the BOM.

Do not import multiple BOMs with conflicting versions simultaneously and expect declaration order to solve everything. Decide which BOM is the primary management source and inspect the effective POM or `dependencyInsight` after making changes.

## 8. Why You Should Not Pin Individual Versions per Module

A configuration like the following can produce incompatible combinations:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
        <version>${keyvalue.version}</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
        <version>${commons.version}</version>
    </dependency>
</dependencies>
~~~

If the two properties point to different release trains, the build may still compile while failing at runtime or during repository startup.

Best practices:

- Prefer BOM-managed versions.
- Avoid separate versions for `spring-data-commons` and `spring-data-keyvalue` without a clear reason.
- If an override is unavoidable, check the compatibility matrix and release notes.
- Re-resolve the dependency graph after every change.
- Verify the runtime classpath, not just compilation.

## 9. Exclusions and Forced Versions: Use Only with Justification

### Maven Exclusion

An exclusion removes a transitive dependency from a specific branch:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-integration</artifactId>
    <version>${legacy.version}</version>
    <exclusions>
        <exclusion>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-commons</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Exclude a dependency only after ensuring the application or another BOM provides a compatible replacement version. An exclusion does not make an old library compatible with a newer API; it only alters the graph.

### Gradle Constraint

Constraints can express a version required by the application:

~~~groovy
dependencies {
    constraints {
        implementation("org.springframework.data:spring-data-commons") {
            version {
                require(springDataCommonsVersion)
            }
            because("Align Spring Data modules through the selected release train")
        }
    }
}
~~~

`springDataCommonsVersion` must belong to a release train compatible with the remaining Spring Data modules. Constraints should be used only when the application has a specific reason to require a version; in most cases, using the right platform/BOM is easier to control than pinning individual artifacts.

### When to Use Force

Gradle can force versions via resolution strategies, but forcing can mask conflicts and introduce runtime mismatches. Use it only once you know which library needs a specific version and have tested compatibility. Document the reason and plan to remove the rule once the originating dependency is upgraded.

## 10. Investigation and Conflict Resolution Workflow

You can apply the following sequential workflow:

~~~mermaid
flowchart TD
    A["Record error and class/method"] --> B["Identify artifact owning the class"]
    B --> C["Inspect dependency tree / dependencyInsight"]
    C --> D["Find branch pulling another version"]
    D --> E["Check BOM and dependency management"]
    E --> F["Align release train"]
    F --> G["Re-resolve compile + runtime"]
    G --> H{"Still failing?"}
    H -->|"Yes"| I["Check nested cause and classloader"]
    I --> C
    H -->|"No"| J["Run tests and package application"]
~~~

Step-by-step details:

1. **Preserve the full stack trace.** Record the class, method, module, and first nested cause.
2. **Identify the artifact.** Determine whether the class belongs to `spring-data-commons`, `spring-data-keyvalue`, or Spring Framework.
3. **Print the dependency graph.** Use Maven `dependency:tree` or Gradle `dependencyInsight`.
4. **Locate the dependency introducing the version.** Distinguish direct dependencies from transitive paths.
5. **Inspect the BOM.** Check parent POM, imported BOMs, platforms, constraints, and profiles.
6. **Choose one source of version management.** Align the Spring Data group to a compatible release train.
7. **Fix the root cause.** Upgrade the outdated dependency, remove unnecessary dependencies, or adjust the BOM; use exclusions only when you understand the impact.
8. **Re-resolve.** Inspect `compileClasspath` and `runtimeClasspath`.
9. **Run tests.** Execute unit tests, repository integration tests, and package the application.
10. **Verify the runnable artifact.** If the error only appears on deployment, verify the classpath inside the executable JAR/container or target runtime environment.

## 11. Verification After Upgrading Spring Data KeyValue

After aligning versions, verify both the build and runtime behavior:

| Check | What to Verify |
|---|---|
| Compile | Source is compatible with the new API |
| Dependency graph | No Spring Data module unintentionally outside the release train |
| Runtime classpath | Artifacts are loaded at the right versions |
| Application context | Repository proxies and `KeyValueTemplate` initialize successfully |
| Entity mapping | `@Id` and `@KeySpace` are recognized |
| CRUD | `insert`, `find`, `update`, `delete` work properly |
| Derived queries | `QueryCreator` and `QueryEngine` are compatible |
| Adapter | Map or custom adapter satisfies the contract |
| Tests | Unit and integration tests pass |
| Packaging | Executable JAR/container contains the resolved dependencies |

### Checking Dependency Convergence

You can use the Maven Enforcer `dependencyConvergence` rule to detect multiple versions of the same dependency in the graph. However, convergence is only a signal; valid dependency graphs can intentionally rely on version mediation. Read the report and identify which modules actually need alignment.

In Gradle, `dependencyInsight` per artifact and dependency locking help observe and reproduce resolution results. Locking pins the chosen outcome, but does not by itself prove those versions are API-compatible.

## 12. Distinguishing Dependency Errors from Application Configuration Errors

Not every Spring Data error is caused by a version conflict.

| Symptom | First Possibility to Check |
|---|---|
| `NoSuchMethodError` in a Spring Data package | Binary version incompatibility |
| `NoClassDefFoundError` for a Spring Data class | Missing dependency, accidental exclusion, or wrong runtime classpath |
| `NoSuchBeanDefinitionException` for a repository | Repository scan or repository infrastructure |
| `KeyValueTemplate` not found | Bean configuration or template reference |
| Repository query creation failed due to property | Property name, domain metadata, or query derivation |
| `UnsupportedOperationException` when querying | Capabilities of `QueryCreator`/`QueryEngine`/adapter |
| `ClassCastException` when reading entity | Mapping, serialization, or data types |
| `BeanCreationException` with nested `LinkageError` | Dependency mismatch may be the root cause |
| `BeanCreationException` with nested configuration error | Check bean configuration and initialization order |

Reading the deepest cause is valuable, yet also inspect the entire cause chain so you do not miss an initial exception masked by a subsequent initialization failure.

## 13. Common Mistakes

**Checking only directly declared dependencies.** Transitive dependencies can pull in conflicting versions. Inspect the full tree.

**Running only compile.** `compileClasspath` can differ from `runtimeClasspath`. Check both when errors happen at runtime.

**Upgrading `spring-data-keyvalue` alone.** This module may require APIs from `spring-data-commons` of the same release train. Prefer the BOM.

**Importing both Boot BOM and Spring Data BOM with arbitrary versions.** Two management sources can push modules into incompatible combinations. Choose one primary source suited to your platform.

**Adding exclusions without checking other branches.** An exclusion can drop classes needed by another module. Re-inspect the graph after changes.

**Using force to mask conflicts.** Forcing a version can let the build pass while breaking at runtime. Find the originating dependency and align the group properly.

**Clearing caches before checking the graph.** Caches are rarely the cause when the build tool is consistently resolving an incompatible version. Print the dependency graph first.

**Confusing `BeanCreationException` with the root cause.** Read nested causes to separate linkage errors from Spring configuration issues.

**Updating versions without running integration tests.** Compilation does not prove repository proxies, mapping, `KeyValueTemplate`, or adapters work properly.

## 14. Self-Check

1. Why should Spring Data Commons and Spring Data KeyValue be aligned to the same release train?
2. How does a transitive dependency differ from a direct dependency?
3. What does Maven `dependency:tree` help find?
4. What additional information does Gradle `dependencyInsight` provide?
5. What role does the Spring Boot BOM play in version management?
6. When should a non-Boot application consider the Spring Data BOM?
7. What issue does `NoSuchMethodError` usually indicate?
8. Why does successful compilation not guarantee a compatible runtime classpath?
9. How does an exclusion differ in purpose from forcing a version?
10. After fixing the dependency graph, what should be checked besides compilation?

**Answer hints:** modules in the same release train are managed compatibly; transitive dependencies are pulled in by other modules; `dependency:tree` shows the graph and version mediation; `dependencyInsight` shows paths and reasons for version selection; the Boot BOM aligns Spring Framework and Spring Data; the Spring Data BOM aligns Spring Data modules when self-managed; `NoSuchMethodError` is a binary linkage mismatch; runtime classpath can differ from compile; exclusions prune a branch while force overrides the selected version; verify runtime, context, repositories, mapping, queries, and adapters.

## References

- [Spring Data documentation](https://docs.spring.io/spring-data/): documentation on modules and release trains.
- [Spring Boot dependency management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): managing dependencies with Maven and Gradle.
- [Maven dependency mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): mediation, `dependencyManagement`, and transitive dependencies.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/): `dependency:tree` and `build-classpath`.
- [Gradle dependency management](https://docs.gradle.org/current/userguide/dependency_management.html): resolution, constraints, and platforms.
- [Gradle viewing dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.

## Conclusion

Analyzing the dependency graph is the first step when Spring Data KeyValue encounters class linkage or initialization errors due to version mismatches. Identify the actual versions of `spring-data-commons` and `spring-data-keyvalue`, locate the transitive dependency pulling in a conflicting version, and align the modules via the Spring Boot BOM or the appropriate Spring Data BOM. After fixing, verify both compile and runtime classpaths, inspect nested causes, and run integration tests to confirm repository proxies, `KeyValueTemplate`, mapping, and adapters still work properly.
