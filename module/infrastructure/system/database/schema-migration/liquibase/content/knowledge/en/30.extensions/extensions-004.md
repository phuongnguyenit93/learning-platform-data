# Extension Packaging, Classpath, and Dependency Management

## 1. Why Can an Extension Work on a Developer Machine Yet Fail on Deployment?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. They practice verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a project uses a Liquibase extension, adding the dependency to source code is only part of the job. The extension must be present in the exact process executing Liquibase, visible to the classloader, compatible with Liquibase core/JDK/DBMS, and bundled with all transitive dependencies.

A common scenario: a developer runs migrations successfully inside an IDE because the extension JAR is on the project classpath. When running the CLI on a build machine, Liquibase reports it cannot find the change type or service. In Spring Boot, the application may start up but migration fails because the extension was declared in a test-only scope and is absent at runtime. A JAR packaged via shading may strip `META-INF/services` files, preventing Liquibase from discovering the implementation even though the class itself is inside the archive.

These errors rarely stem from the SQL inside changesets. They arise from packaging and classpath boundaries:

- The extension is not declared in the right dependency configuration.
- The extension exists on the project compile classpath but not on the Liquibase CLI/Maven/Gradle plugin classpath.
- Runtime uses a different Liquibase core version than the one the extension was compiled against.
- Transitive dependencies conflict or are excluded from the artifact.
- Service descriptor files are missing or overwritten when merging JARs.
- SQL/changelog resources inside the extension JAR cannot be located by `ResourceAccessor`.
- The production container or JAR does not match the tested artifact.
- The extension works in tests because the test classpath is broader than the runtime classpath.

**Extension packaging** ensures extension code and required resources are distributed properly. **Classpath** is the set of locations where a process looks for classes and resources. **Dependency management** controls versions, scopes, provenance, and compatibility of every library loaded into the Liquibase process.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish official extensions, directly referenced custom changes, and extensions implementing a Liquibase SPI.
2. Identify which process actually executes Liquibase and which classpath that process uses.
3. Package extensions across Spring Boot, Maven, Gradle, and the Liquibase CLI.
4. Audit transitive dependencies, Liquibase core versions, JDBC drivers, and Java runtimes.
5. Preserve `META-INF/services` when building fat JARs/shaded JARs.
6. Package and load changelog/SQL resources from the classpath or an extension JAR.
7. Diagnose `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, and service discovery failures.
8. Establish artifact testing, dependency security checks, and extension upgrade procedures.

## 2. What Is an Extension in Liquibase's Architecture?

Liquibase provides a core feature set plus an extension mechanism to add capabilities for project needs. An extension can add change types, DBMS support, SQL generation, schema snapshotting, changelog parsing, preconditions, or third-party integrations.

An extension is typically one or more JARs containing:

- Classes implementing an API or SPI supported by Liquibase.
- Metadata enabling Liquibase to discover implementations, if the extension uses service discovery.
- Runtime dependencies needed by extension classes.
- Bundled resources such as SQL templates, changelogs, schema definitions, or config files.
- Version, license, and build metadata.

Not everything called an "extension" is loaded the same way. Identify the integration type before choosing how to package it.

### 2.1. Common Extension Types

| Type | Role | How It Is Used |
|---|---|---|
| Official / community extension | Adds DBMS support, change types, or integrations | Add the corresponding artifact to the Liquibase classpath |
| Custom change | Packages project-specific change logic | Changelog references custom change class or extension-provided syntax |
| Custom precondition | Checks specialized conditions before a changeset | Changelog invokes the registered/referenced precondition |
| SQL generator / change implementation | Translates change models into DBMS-specific SQL | Liquibase discovers implementations via SPI |
| Database / snapshot / parser extension | Adds DBMS recognition, schema inspection, or changelog parsing | Loaded inside the Liquibase process |
| Integration extension | Connects Liquibase with another framework or tool | Depends on integration classloader and lifecycle |

### 2.2. Distinguishing Custom Changes from SPI Extensions

A custom change can be referenced directly from a changelog by its fully qualified class name. In that case, the class and its dependencies must exist on the runtime classpath when Liquibase parses the changelog. Registering that class as a global service is not strictly required.

An extension implementing a Liquibase SPI must follow the discovery mechanism of that specific API/version. Liquibase uses a service locator system to find implementations provided on the classpath. Service metadata is typically placed in `META-INF/services`, with descriptor filenames and contents matching the SPI contract.

In Liquibase's codebase, this central mechanism is commonly referred to as `ServiceLocator`. The interface name to register and how implementations are prioritized/discovered depend on the specific SPI; always consult the exact version's API and examples rather than guessing descriptor filenames from implementation class names.

These two models are not arbitrarily interchangeable. If the changelog references a class directly, verify class loadability. If Liquibase must auto-discover an extension, verify the descriptor, interface, and discovery rules for your active version.

### 2.3. Do Not Build Custom Extensions When Standard Solutions Exist

Before authoring a custom extension, check built-in change types, official extensions, and conditional DBMS SQL. Self-authored extensions add long-term responsibility for API compatibility, multi-DBMS testing, security, and upgrade support. Extend only when requirements genuinely demand behavior that Liquibase or existing extensions cannot fulfill.

## 3. Classpath: Place the Extension in the Right Process

A system may involve several migration-related processes:

- Liquibase CLI invoked directly.
- Maven Liquibase plugin.
- Gradle Liquibase plugin.
- A Spring Boot application running Liquibase on startup.
- A standalone migration job in CI/CD or Kubernetes.
- Integration tests initializing Liquibase inside a test JVM.

Each process has its own classpath. Adding an extension dependency to the main project does not guarantee every plugin or CLI process can see that JAR.

```mermaid
flowchart TD
    A["Source code + changelog"] --> B["Build dependency graph"]
    B --> C["Application artifact"]
    B --> D["Maven/Gradle plugin runtime"]
    B --> E["Liquibase CLI classpath"]
    C --> F["Spring Boot JVM"]
    D --> G["Build JVM/plugin classloader"]
    E --> H["CLI JVM"]
    F --> I["Liquibase + extension + JDBC driver"]
    G --> J["Liquibase + extension + JDBC driver"]
    H --> K["Liquibase + extension + JDBC driver"]
```

Pinpoint exactly which node executes the migration. If production uses a dedicated migration job, the extension must be in the job artifact/runtime; it does not necessarily belong in the application runtime. If Spring Boot auto-runs Liquibase, the extension must be on the application's runtime classpath.

### 3.1. Compile Classpath vs. Runtime Classpath

- **Compile classpath:** libraries required to compile source code.
- **Runtime classpath:** libraries actually loaded by the JVM at runtime.
- **Test classpath:** may include dependencies meant solely for testing.
- **Plugin classpath:** libraries loaded by a build plugin or tool independently of the application.

An extension may compile cleanly yet fail at runtime if declared only in compile/test scope. Conversely, declaring a runtime dependency may suffice when source code does not reference extension classes directly and only Liquibase discovers them at runtime.

### 3.2. JDBC Drivers Also Belong in the Right Classpath

An extension may depend on a driver or DBMS-specific library. The Liquibase process must be able to load the JDBC driver matching the JDBC URL. Having the driver in the application runtime does not guarantee the CLI or Maven plugin also has that driver.

When diagnosing failures, inspect three components separately: Liquibase core, the extension, and the JDBC driver. Do not lump every class-loading error into "missing extension."

## 4. Structure of an Extension JAR

A typical extension JAR may contain:

```text
liquibase-acme-extension.jar
├── META-INF/
│   ├── MANIFEST.MF
│   ├── services/
│   │   └── <fully qualified SPI interface name>
│   └── maven/
│       └── ...
├── com/
│   └── acme/
│       └── liquibase/
│           ├── AcmeChange.class
│           ├── AcmePrecondition.class
│           └── ...
└── liquibase/
    └── acme/
        ├── sql/
        └── templates/
```

The service descriptor name in this diagram is a placeholder. Obtain the exact interface name your extension implements from the corresponding Liquibase docs/API; never guess `META-INF/services` filenames.

### 4.1. Service Descriptors

For service-discovery SPIs, the descriptor filename is typically the fully qualified name of the interface/service. Its content lists one or more implementation classes, one per line.

Structural illustration (not a descriptor for a specific SPI):

```text
META-INF/services/<fully.qualified.spi.Interface>
com.acme.liquibase.AcmeImplementation
```

Checks to perform:

- Descriptor filename matches the interface exactly.
- Implementation name is fully qualified with exact package.
- Class is accessible and provides the constructor/contract required by the SPI.
- Descriptor resides at the exact path with exact casing.
- All needed implementations survive packaging.
- No stale descriptors point to relocated or deleted classes.

### 4.2. Inspecting JAR Contents

Use the JDK tool to list archive contents:

```bash
jar tf liquibase-acme-extension.jar
```

Filter for classes and metadata:

```bash
jar tf liquibase-acme-extension.jar | grep -E 'META-INF/services|com/acme/liquibase'
```

On Windows, PowerShell can filter `jar tf` output; exact shell commands vary by environment. What matters is inspecting the **final distributed JAR**, not merely the `build/classes` directory.

## 5. Packaging Extensions with Maven

If the extension is used in a Spring Boot application, declare the dependency in the runtime scope required by the app. The coordinates below illustrate an internal artifact:

```xml
<properties>
    <liquibase.version>4.x.y</liquibase.version>
    <acme.liquibase.extension.version>1.4.0</acme.liquibase.extension.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>liquibase-acme-extension</artifactId>
        <version>1.4.0</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

If source code directly references extension classes, the dependency must appear on the compile classpath; select a scope matching your design. If only Liquibase loads implementations at runtime, `runtime` scope may suffice for the app, but verify against your build/test setup.

### 5.1. The Maven Liquibase Plugin Has Its Own Classpath

When running migrations via the Maven plugin, application dependencies and plugin dependencies may be loaded by separate classloaders. Depending on plugin version, declare the extension inside the plugin's own `<dependencies>` section:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.liquibase</groupId>
            <artifactId>liquibase-maven-plugin</artifactId>
            <version>4.x.y</version>
            <dependencies>
                <dependency>
                    <groupId>com.acme</groupId>
                    <artifactId>liquibase-acme-extension</artifactId>
                    <version>1.4.0</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
```

Check documentation for your exact Maven plugin version. Never assume project dependencies automatically appear on the plugin classpath. Also ensure the Liquibase core loaded by the plugin is compatible with the extension.

### 5.2. Inspecting the Dependency Tree

```bash
mvn dependency:tree
```

Filter by library group when needed:

```bash
mvn dependency:tree -Dincludes=org.liquibase,com.acme
```

The project dependency tree does not necessarily reflect the plugin realm. Inspect Maven/plugin resolution logs and plugin configuration when errors appear only during Liquibase goals.

## 6. Packaging Extensions with Gradle

For a Spring Boot app, declare the extension in the appropriate runtime configuration:

```kotlin
dependencies {
    runtimeOnly("com.acme:liquibase-acme-extension:1.4.0")
}
```

If source code directly uses extension classes, use a configuration present on the compile classpath, such as `implementation`.

### 6.1. Gradle Liquibase Plugin

Some Gradle Liquibase plugins use a dedicated configuration like `liquibaseRuntime` to supply Liquibase core, JDBC drivers, and extensions to the plugin process:

```kotlin
dependencies {
    liquibaseRuntime("org.liquibase:liquibase-core:4.x.y")
    liquibaseRuntime("org.postgresql:postgresql:42.x.y")
    liquibaseRuntime("com.acme:liquibase-acme-extension:1.4.0")
}
```

Exact configuration depends on your Gradle plugin and version. Consult the plugin's documentation instead of copying configurations from another plugin.

### 6.2. Inspecting Each Configuration

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration liquibaseRuntime
```

If the `liquibaseRuntime` configuration does not exist, the project may use a different plugin or lack the plugin declaration. Check the plugin ID and its documentation before editing build files.

## 7. Supplying Extensions to the Liquibase CLI

The Liquibase CLI runs outside the application's classpath. Extension JARs and required dependencies must be supplied to the CLI as supported by your Liquibase version.

Illustrative example using the `classpath` option:

```bash
liquibase \
  --classpath="lib/liquibase-acme-extension.jar;lib/postgresql.jar" \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://db-host:5432/orders" \
  --username=migration_user \
  validate
```

Classpath separators depend on the OS: Windows typically uses semicolons; Linux/macOS typically use colons. Exact CLI syntax and library locations depend on version and installation method. Check `liquibase --help`, installation config, and actual classpath logs.

### 7.1. Classpath vs. Search Path

Classpath lets the JVM find classes and may include JARs containing resources. Liquibase's search path locates changelogs or resources through Liquibase's resource mechanism. The two concepts are related but distinct.

- Extension class not found: check classpath and service discovery.
- SQL file/changelog not found: check resource path, `relativeToChangelogFile`, `ResourceAccessor`, and search path.
- JDBC driver not found: check the driver JAR and the process's classloader.

Do not add a changelog directory to classpath and assume the extension JAR has been loaded.

## 8. Packaging Extensions in Spring Boot

When Spring Boot runs Liquibase itself, the extension must exist in the application runtime. With Maven/Gradle, runtime dependencies are packaged into the executable archive per build settings.

A Spring Boot executable JAR typically looks roughly like:

```text
application.jar
├── BOOT-INF/
│   ├── classes/
│   │   └── application.yml
│   └── lib/
│       ├── liquibase-core-<version>.jar
│       ├── liquibase-acme-extension-1.4.0.jar
│       └── postgresql-<version>.jar
└── org/springframework/boot/loader/...
```

Exact layout and names depend on Spring Boot version and archive format. Nested JARs inside `BOOT-INF/lib` are handled by the Spring Boot loader; you do not usually need to unpack every dependency into a flat JAR.

### 8.1. Inspecting the Executable JAR

```bash
jar tf application.jar
```

Confirm the extension JAR appears inside the archive and was not dropped by scope or packaging rules. For layered container images, verify the layer containing dependencies is copied into the final image.

### 8.2. Extensions Needed Only in a Migration Job

If the application does not run Liquibase itself and migrations execute via a separate job, you can keep the extension inside the migration artifact/job runtime instead of every service runtime. This reduces unnecessary dependencies and privileges in request-serving apps.

Whichever model you choose, application code and changelogs must remain compatible with schemas created by the extension. Never let a migration job run a new extension version while the application release was built/tested against different behavior without a compatibility review.

## 9. Directly Referenced Custom Changes

A custom change can be invoked from a changelog by class name. The example below illustrates calling a Java class implementing Liquibase's custom task contract; verify exact API signatures against your project's Liquibase version.

```yaml
databaseChangeLog:
  - changeSet:
      id: 900-rebuild-search-catalog
      author: search-team
      changes:
        - customChange:
            class: com.acme.liquibase.RebuildSearchCatalog
            param:
              - name: schemaName
                value: app
              - name: tableName
                value: products
```

`com.acme.liquibase.RebuildSearchCatalog` and all required dependencies must be on the runtime classpath. Referencing a class by fully qualified name in a changelog does not automatically add the JAR to the application.

A custom task in Liquibase APIs can implement the `CustomTaskChange` contract (related custom change APIs reside in Liquibase's custom-change package). This contract defines lifecycle methods for setup, execution, resource access, and confirmation messages. Exact method signatures vary across API versions; compile and test the extension against the exact Liquibase core loaded at runtime. Never compile against one version and package alongside a different core version.

### 9.1. Responsibilities of a Custom Change

- Validate parameters in `setUp` or the appropriate lifecycle hook.
- Verify supported databases/DBMS engines.
- Handle transactions and exceptions per the contract.
- Never store credentials or secrets in changelog parameters.
- Respect `ResourceAccessor` when reading files.
- Provide a clear confirmation message for operational logs.
- Implement rollback logic if genuinely reversible.
- Test against a real database and representative data.

### 9.2. When Is a Custom Change Inappropriate?

If a change is merely DDL/DML expressible with standard change types or plain SQL, a custom change can hurt readability, SQL reviewability, and portability. Custom code also increases classloading, dependency, and API compatibility risk. Use it only when algorithmic or integration benefits clearly justify the cost.

## 10. Resources Inside an Extension JAR

An extension may package SQL templates, changelog fragments, schema files, or other resources. Resources must be read through a classloader/`ResourceAccessor`-compatible mechanism; never assume every resource exists as a filesystem path.

Illustrative layout:

```text
liquibase-acme-extension.jar
├── com/acme/liquibase/AcmeChange.class
└── liquibase/acme/sql/
    ├── rebuild-search-index.sql
    └── normalize-code.sql
```

Common mistakes:

- Code using absolute paths from a developer's machine.
- Placing resources outside `src/main/resources`.
- Files present in source builds but omitted from published JARs.
- Case mismatches on Linux.
- Relative paths computed from changelogs differing from assumptions.
- Resources residing inside nested JARs while code uses filesystem-only `File` APIs.
- Encoding or line-ending differences altering SQL parsing.

### 10.1. Reading Resources via Abstraction

When writing extensions, prefer the Liquibase resource API provided to the extension rather than constructing `File` objects from classpath paths. A resource may live inside a directory, JAR, classloader, or custom `ResourceAccessor`.

If Liquibase passes a `ResourceAccessor` to your custom change, use it to open resources per contract. Close streams properly, read only needed resources, and never assume paths are `file:` URLs.

### 10.2. Testing Resources After Packaging

Tests run from an IDE may read files from `build/resources` or `target/classes` while the published artifact lacks them. Inspect the final JAR with `jar tf` and run an integration test using the packaged JAR itself.

## 11. Managing Liquibase Core and Extension Versions

Extensions are compiled against a specific set of APIs. When runtime loads a different Liquibase core version, errors can occur:

- `NoSuchMethodError`: a method called by the extension does not exist in the running core.
- `NoClassDefFoundError`: a dependent class is absent at runtime.
- `ClassNotFoundException`: a requested class cannot be located by the classloader.
- `AbstractMethodError`: an implementation is incompatible with the runtime interface/API.
- `ServiceConfigurationError`: an invalid service descriptor or implementation.
- Cast/class-identity errors: same class name loaded by two different classloaders.

### 11.1. Compatibility Matrix

Before selecting an extension version, document:

| Component | Must Confirm |
|---|---|
| Liquibase core | API version required by the extension |
| Extension | Version compatible with core |
| Java runtime | Minimum/compatible Java version |
| Spring Boot | Version managing Liquibase and lifecycle |
| Maven/Gradle plugin | Plugin version and classloader behavior |
| JDBC driver | Version supporting target DBMS/JDK |
| DBMS | Database version and SQL capabilities |
| Transitive dependencies | Shared library versions, avoiding conflicts |

Do not look only at directly declared versions. Dependency management in Spring Boot, Maven BOMs, Gradle platforms, or plugins can resolve a different core version than the extension expects.

### 11.2. Avoiding Multiple Copies of Liquibase Core

If an extension transitively pulls in a different Liquibase core version, dependency resolution may pick one version on the project classpath while the plugin/CLI uses another. This causes failures that appear only in specific execution modes.

Use dependency management/BOMs or align versions strictly with your compatibility matrix. Only exclude transitive dependencies after verifying exactly what replaces them and re-testing.

### 11.3. Upgrading in Pairs

When upgrading Liquibase core, check extension release notes and compatibility matrices. Upgrade in a test branch, run validation, `update-sql`, integration tests, and migrations on a representative database. Never upgrade core alone in production only to discover the extension does not support the new API.

## 12. Transitive Dependencies and Dependency Scopes

An extension may rely on JSON libraries, parsers, HTTP clients, logging, JDBC, or DBMS SDKs. Those dependencies must also be present and compatible.

### 12.1. Dependency Scopes

| Scope / Configuration | Typical Effect | Notes |
|---|---|---|
| Maven `compile` | Present at compile and runtime | Use when source code needs extension classes |
| Maven `runtime` | Present at runtime, not used to compile source | Fits when Liquibase loads extension only at runtime |
| Maven `test` | Test-only | Insufficient for production migrations |
| Maven `provided` | Assumes runtime supplies it | Must prove runtime actually provides it |
| Gradle `implementation` | Present at compile/runtime | Fits when code references classes directly |
| Gradle `runtimeOnly` | Runtime only | Fits discovery/runtime loading |
| Gradle `testImplementation` | Test-only | Does not ship extension to production runtime |
| Gradle `liquibaseRuntime` | Plugin-specific runtime in matching plugins | Does not automatically supply application runtime |

Exact scopes depend on how Liquibase is launched. The same extension may need to be declared in two places if a project runs both the Maven plugin in CI and Liquibase inside Spring Boot.

### 12.2. Dependency Mediation

If two libraries require the same dependency at different versions, Maven/Gradle picks one per resolution rules. The chosen version may be incompatible with the extension.

Inspect dependency trees and constraints. Never blindly bump to a "latest" version just to silence a class error; verify API compatibility across the whole dependency graph.

### 12.3. Optional Dependencies

An extension may declare certain integration dependencies as optional. If a specific feature relies on that optional library, the runtime must declare it explicitly. Read extension metadata and docs to see which features require extra artifacts.

## 13. Fat JARs, Shaded JARs, and Service Descriptors

When bundling multiple dependencies into one archive, shading tools must handle duplicate resource paths. This is especially critical for SPIs.

Two JARs may both contain:

`META-INF/services/<interface>`

If packaging keeps only one file, another extension's descriptor gets overwritten. Implementation classes remain in the archive, yet Liquibase fails to discover the service.

### 13.1. Maven Shade Plugin

When using Maven Shade Plugin, configure a transformer to merge service descriptors instead of keeping just one. Illustrative example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.x.y</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation=
                      "org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is an illustrative configuration; verify plugin version, other transformers, and final archive contents. Never copy configuration without verifying service files were actually merged.

### 13.2. Gradle Shadow Plugin

With Gradle Shadow Plugin, merging service files is commonly enabled via `mergeServiceFiles()`:

```kotlin
tasks.shadowJar {
    mergeServiceFiles()
}
```

Exact syntax depends on the Shadow plugin version. After building, open the JAR and verify descriptors list all required implementations.

### 13.3. Relocation Can Break Discovery

Shading relocation renames class packages. If service descriptors still point to old names, or frameworks resolve class names via reflection/changelogs, runtime may fail to load implementations. If relocation is unavoidable, update descriptors and all class name references per tool rules.

Do not shade Liquibase core or extensions without a clear justification. Spring Boot executable JARs natively support nested dependency JARs; flattening every library into one JAR is usually unnecessary.

## 14. Distinguishing Application, Plugin, and CLI Classloaders

"The JAR is there, why isn't the class found?" usually indicates checking the wrong classloader.

- Spring Boot's loader loads dependencies from nested JARs.
- Maven plugin realms can be isolated from the project classpath.
- Gradle plugins have their own runtime configurations.
- The CLI uses classpaths from its installation or command-line flags.
- Test runners may use a different classloader than application startup.

### 14.1. Diagnosing by Execution Environment

| Execution Environment | What to Check |
|---|---|
| IDE | Run configuration and module dependencies |
| Maven plugin | Plugin `<dependencies>`, plugin version, plugin realm |
| Gradle plugin | `liquibaseRuntime`, plugin ID/version |
| Liquibase CLI | CLI installation, `--classpath`, driver and extension JARs |
| Spring Boot | Runtime dependencies, executable JAR/image |
| Integration test | Whether test runtime masks missing production dependencies |
| Kubernetes job | Image digest, layers, and actual entrypoint command |

### 14.2. Never Use a Personal Machine's Classpath as Production Proof

A developer workstation may have JARs sitting in a Liquibase install folder, environment variables, or IDE caches. CI runners and production containers will not necessarily have them. Every required dependency must be declared, versioned, and packaged reproducibly.

## 15. Verifying Artifacts and Dependencies Before Release

A quality gate should inspect the real artifact, not just the source tree.

### 15.1. Inspecting the Dependency Graph

Maven:

```bash
mvn dependency:tree -Dincludes=org.liquibase,com.acme
```

Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

For plugin runtimes, check the plugin's dedicated configuration/realm. Look for warning signs:

- Multiple versions of `liquibase-core`.
- Incompatible extension versions.
- Accidentally excluded dependencies.
- Dependencies scoped only to `test`.
- Missing JDBC driver in the migration process.
- Optional libraries needed by a feature but left undeclared.

### 15.2. Inspecting Archive Contents

```bash
jar tf liquibase-acme-extension.jar
jar tf application.jar
```

Verify classes, `META-INF/services`, SQL resources, and nested extension JARs inside executable JARs. For containers, confirm the image was built from the exact artifact digest.

### 15.3. Running Tests in a Production-Equivalent Runtime

Execute the following:

1. Use the same JDK and Liquibase version.
2. Use the same launch mode: CLI, plugin, or Spring Boot.
3. Use the same extension and JDBC driver versions.
4. Run `validate`.
5. Run `status` and `update-sql` against a test database.
6. Run migration integration tests.
7. Verify schema, data, and `DATABASECHANGELOG`.
8. Restart or run a second `update` if required by the workflow.
9. Archive artifact digests and dependency reports.

Never run destructive test migrations in production merely to verify the classpath. Use test/staging databases with representative data and recovery plans.

## 16. Integrating Extensions with Changelogs

When an extension supplies a change type or custom change, changelogs must use the exact syntax published by that extension. Check the extension version, XML namespace/schema, or YAML/JSON representation it supports.

Illustrative changelog invoking a custom change by class name:

```yaml
databaseChangeLog:
  - changeSet:
      id: 1000-rebuild-search-index
      author: search-team
      changes:
        - customChange:
            class: com.acme.liquibase.RebuildSearchCatalog
            param:
              - name: schemaName
                value: app
```

Do not confuse example syntax with a built-in Liquibase change type. Extensions may define their own syntax or require XML namespaces/schemas. Always consult documentation for the exact packaged extension version.

### 16.1. Changelogs and Extensions Must Share the Same Revision

If a changelog references a new class while the extension artifact is older, runtime may report missing classes or methods. If the extension is upgraded while the changelog passes old parameters, validation/setup can fail.

Tie changelog revision and extension version together in the same release manifest. In CI, check whether changelog changes require an extension bump.

### 16.2. Portability

An extension may support only one DBMS or specific database versions. If a system deploys across multiple DBMS engines:

- Declare explicit DBMS filters where appropriate.
- Test separately on every engine.
- Inspect generated SQL per engine.
- Never assume a change type has identical semantics across all DBMS engines.
- Provide fallbacks or separate changesets where the extension does not support a target.

## 17. Security and Extension Provenance

Extensions execute inside a process holding database migration credentials. An untrusted JAR can execute code with the process's privileges, read environment variables/secrets accessible to the process, or alter schemas/data unexpectedly.

Therefore:

- Obtain extensions only from internal repositories or trusted official releases.
- Pin exact versions; avoid dynamic versions like `latest` or unconstrained ranges.
- Verify checksums/signatures and provenance per organizational policy.
- Scan transitive dependencies for vulnerabilities and licenses.
- Generate an SBOM for migration artifacts.
- Review source/release notes when extensions execute SQL or access files/network.
- Never place secrets in changelogs, service descriptors, or manifests.
- Use a least-privilege database migration account.
- Separate application runtime accounts from migration accounts where architecture allows.
- Treat extension upgrades as production-impacting changes.

Never load arbitrary JARs from user-writable directories onto the migration process classpath. The classpath is a code-execution boundary, not merely a library folder.

## 18. Common Errors and Troubleshooting

| Symptom | Possible Cause | Diagnostic Step |
|---|---|---|
| Custom change unrecognized | JAR missing from runtime classpath or wrong class name in changelog | Check dependencies and fully qualified class name |
| SPI implementation not discovered | Missing/incorrect `META-INF/services` | Inspect JAR, descriptor filename, and interface |
| `ClassNotFoundException` | Missing extension or dependency | Check classpath of the exact executing process |
| `NoClassDefFoundError` | Class existed at compile time but runtime dependency missing or static init failed | Inspect root cause and dependency graph |
| `NoSuchMethodError` | Incompatible Liquibase core/extension versions | Compare runtime vs. compile API versions |
| `ServiceConfigurationError` | Invalid descriptor or implementation | Verify class name, constructor, and service contract |
| Works in IDE, fails in CLI | IDE has dependency that CLI lacks | Check CLI `--classpath` and installation |
| Maven plugin misses extension | Dependency only on project classpath | Declare inside plugin `<dependencies>` with matching version |
| Gradle task fails class loading | Missing dependency in `liquibaseRuntime` | Check plugin configuration |
| Spring Boot startup fails | Extension in `test`/`provided` scope only | Check `runtimeClasspath` and executable JAR |
| Shaded JAR loses extension | Service descriptor overwritten | Merge service files and inspect final archive |
| SQL resource not found | Wrong resource path or `ResourceAccessor` usage | Check JAR contents and resource loading code |
| Fails only in production | Image/artifact/JDK/config differs from test | Compare artifact digests, classpath, and runtime |
| Works on one DBMS, fails on another | Extension unsupported or generates different SQL | Check DBMS compatibility and generated SQL |

### 18.1. Diagnostic Sequence

1. Identify the exact process running Liquibase.
2. Record Liquibase core, extension, JDK, plugin, and JDBC driver versions.
3. Confirm the extension JAR is on the runtime classpath.
4. Inspect transitive dependencies and classloaders.
5. Inspect `META-INF/services` if the extension uses SPI.
6. Check changelog/resource paths.
7. Run validation and SQL preview on a test database.
8. Read full logs, especially the root cause of class-loading failures.
9. Compare a working artifact against the production artifact.
10. Only modify dependencies/packaging after identifying the missing or conflicting component.

Never fix a `NoSuchMethodError` by dropping a random JAR into a `lib` directory. That can introduce a second core version and make classloader behavior even less predictable.

## 19. Practical Example: Extension Works in Tests but Is Missing from Migration Job

**Context:** A project uses custom change `com.acme.liquibase.RebuildSearchCatalog`. Integration tests pass because the extension is on the test runtime classpath. The production pipeline runs Liquibase CLI inside a separate container and fails with class not found.

### 19.1. Identify the Two Runtimes

- Tests run inside the Gradle/Maven test JVM, which has test dependencies.
- Production runs inside the CLI container, which has its own classpath.
- Source code and changelogs are identical, but the class-loading environments differ.

Do not edit changesets before inspecting the artifact.

### 19.2. Inspect Dependencies

Check the dependency tree and see which configuration declares the extension. If it is only under `testImplementation`, that explains why tests pass while the CLI cannot find the class.

### 19.3. Package the Migration Runtime

Include the extension JAR and required dependencies inside the migration image, then configure the CLI classpath matching the Liquibase version. Ensure Liquibase core and the JDBC driver are compatible.

Illustrative command:

```bash
liquibase \
  --classpath="/opt/migration/lib/liquibase-acme-extension.jar;/opt/migration/lib/postgresql.jar" \
  --changelog-file=/opt/migration/changelog/db.changelog-master.yaml \
  --url="$DATABASE_JDBC_URL" \
  --username=migration_user \
  validate
```

Adjust the classpath separator for the operating system. Never embed passwords directly in commands or image layers.

### 19.4. Verification

1. Build the new image from pinned dependencies.
2. Verify the JAR is inside the image with complete service descriptors/resources.
3. Run `validate` inside the image itself.
4. Run `update-sql` against a test database.
5. Execute an integration migration on a production-compatible DBMS.
6. Verify objects/data and `DATABASECHANGELOG`.
7. Record the artifact digest, extension version, and Liquibase version in the release record.

Only after the migration job runtime is verified should the production pipeline be permitted to use that image.

## 20. Packaging and Dependency Management Checklist

### Design

- [ ] Identified whether it is an official extension, custom change, or SPI implementation.
- [ ] Identified which process actually executes Liquibase.
- [ ] Selected the right classpath: app runtime, CLI, Maven/Gradle plugin, or migration job.
- [ ] Confirmed the extension is genuinely needed and no standard alternative exists.

### Versions and Dependencies

- [ ] Liquibase core is compatible with the extension.
- [ ] Java runtime is compatible.
- [ ] JDBC driver is present in the executing process.
- [ ] No conflicting transitive dependencies.
- [ ] Scope/configuration includes the extension in production runtime.
- [ ] Versions are pinned from trusted sources.
- [ ] Plugin runtime verified separately from project runtime.

### Packaging

- [ ] Extension classes are inside the JAR.
- [ ] `META-INF/services` is accurate if using SPI.
- [ ] Service descriptors are merged when shading.
- [ ] Relocation does not break class names.
- [ ] SQL/changelog resources are inside the archive.
- [ ] Spring Boot executable JAR or container image includes all dependencies.
- [ ] Inspected the final artifact, not merely source/build directories.

### Testing and Operations

- [ ] Tested using the exact runtime used in production.
- [ ] `validate`, `status`, and `update-sql` pass on a test database.
- [ ] Integration tests pass on target DBMS/versions.
- [ ] Verified history, schema, and data after migration.
- [ ] Logs, dependency reports, and artifact digests are archived.
- [ ] Extension scanned for vulnerabilities/licenses with SBOM generated.
- [ ] Migration user follows least privilege.
- [ ] Upgrade/rollback/forward-fix plan exists for incompatible extensions.

## 21. Self-Check Questions

1. Why can an extension exist on the compile classpath yet still be missing when Liquibase runs?
2. How does discovery of a directly referenced custom change differ from an SPI extension?
3. Does the Maven plugin process necessarily use the project's dependency classpath?
4. Which separate runtime configuration do Gradle Liquibase plugins commonly require?
5. When Spring Boot runs Liquibase automatically, which scope must the extension belong to?
6. What role does `META-INF/services` play?
7. Why can a shaded JAR lose an extension even when the implementation class is still present?
8. How do classpath and Liquibase search path differ?
9. What kind of compatibility issue does `NoSuchMethodError` usually suggest?
10. Why inspect transitive dependencies rather than only directly declared versions?
11. When should an extension move from the application runtime into a dedicated migration job?
12. Why must an extension JAR be treated as executable code with database privileges?
13. What should be inspected inside an executable JAR or container image?
14. Why are IDE tests insufficient to prove a production migration job has all required dependencies?

## 22. Key Takeaways

- An extension must be on the classpath of the exact process executing Liquibase.
- Compile, test, application runtime, and plugin runtime are separate classpaths.
- Official extensions, directly referenced custom changes, and SPI implementations use different discovery mechanisms.
- SPI extensions require contract-compliant service metadata; check `META-INF/services` in the final JAR.
- Maven/Gradle plugins may require declaring extensions inside plugin-specific runtimes.
- Spring Boot auto-run requires extensions on the executable JAR's runtime classpath.
- Liquibase CLI requires extensions and JDBC drivers supplied per CLI configuration.
- Classpath locates classes; search path/`ResourceAccessor` locates changelogs and SQL resources.
- Keep Liquibase core, extension, JDK, plugin, driver, and DBMS versions compatible.
- Shading must merge service descriptors; relocation can break reflection and discovery.
- Inspect dependency trees, archive contents, and final images prior to release.
- Extensions are executable code inside migration processes; pin versions, scan for security issues, and apply least privilege.
- Test with the exact production artifact/runtime, not just IDE or test classpaths.
- Record extension version, Liquibase version, and artifact digest for traceability.

**Conclusion:** Successful extension packaging goes far beyond adding a JAR to a repository. The extension must be loaded by the right classloader, include all dependencies and resources, remain compatible with Liquibase/JDK/DBMS, and preserve discovery metadata through packaging. By verifying the dependency graph, service descriptors, executable artifact, and migration runtime as a unified unit, teams catch errors early that otherwise surface only in CLI, plugins, Spring Boot, or production containers—keeping migrations consistent across environments.
