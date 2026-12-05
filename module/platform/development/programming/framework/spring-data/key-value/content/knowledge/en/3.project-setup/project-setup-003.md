# Managing Versions with Spring Boot BOM or Spring Data BOM

In the **SPRING_DATA_KEY_VALUE** module, applications work with Spring Data KeyValue through entities, keyspaces, `KeyValueTemplate`, and repositories. For these APIs to function reliably, the related Spring libraries must have compatible versions. When a project uses multiple Spring Data modules, declaring individual versions for each dependency can easily result in modules belonging to different release trains.

A BOM (Bill of Materials) solves centralized version management. Instead of attaching a version to every dependency, the project imports a BOM to receive a managed set of versions, and then declares only the libraries it actually needs. For Spring Boot applications, the standard choice is the **Spring Boot BOM**. For applications using Spring Data without relying on Spring Boot for dependency management, you can use the **Spring Data BOM**.

## 1. What Does a BOM Manage?

A BOM is a Maven POM with a `dependencyManagement` section that describes library versions. When a project imports a BOM, dependencies managed by that BOM can be declared without specifying a version in each place.

For example, instead of declaring separate versions for each module:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
        <version>...</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
        <version>...</version>
    </dependency>
</dependencies>
```

You import a BOM and omit the version from the BOM-managed dependencies. As a result, Spring Data modules can be kept on the same release train instead of accidentally mixing different versions.

One point to remember: a BOM **manages versions**; it does not automatically add every library to the classpath. The project still has to declare `spring-data-keyvalue` or the modules it uses in `dependencies`.

## 2. Distinguishing Spring Boot BOM and Spring Data BOM

### Spring Boot BOM

The Spring Boot BOM has the Maven coordinates:

```text
org.springframework.boot:spring-boot-dependencies
```

This BOM manages a broad set of dependencies commonly used by Spring Boot applications, including Spring Framework, Spring Data modules, and many other integration libraries. The version set is curated to work together with that Spring Boot release.

Therefore, if your project is a Spring Boot application, using the Spring Boot BOM is usually the simplest and most consistent approach. Your project receives a version set compatible with the selected Spring Boot version instead of having to manually match Spring Framework, Spring Data, and related libraries.

### Spring Data BOM

The Spring Data BOM has the Maven coordinates:

```text
org.springframework.data:spring-data-bom
```

This BOM manages versions of modules in the Spring Data ecosystem along the same release train, including `spring-data-keyvalue`. It is suitable when building standalone Spring Data applications or libraries—for example, applications that do not use Spring Boot as their dependency management foundation.

The Spring Data BOM focuses on Spring Data modules. The project still needs to manage Spring Framework, logging, JSON, and libraries outside the scope of this BOM using an appropriate mechanism.

| Scenario | Recommended BOM | Reason |
|---|---|---|
| Spring Boot application using Spring Data KeyValue | Spring Boot BOM | Receives a version set tested and managed together by Spring Boot |
| Non-Spring Boot application using multiple Spring Data modules | Spring Data BOM | Keeps Spring Data modules on the same release train |
| Multi-module Maven project sharing a Spring Boot foundation | Import Spring Boot BOM in the parent POM | Child modules share a single version management source |
| Standalone library needing Spring Data integration | Spring Data BOM, along with management for remaining dependencies | Avoids forcing library consumers onto a specific Spring Boot release |

Do not import both BOMs simultaneously just because a project uses both Spring Boot and Spring Data. The Spring Boot BOM already manages Spring Data versions aligned with the Boot release. If you intentionally override Spring Data versions with a different release train, you must verify compatibility and understand which dependencies will be selected.

## 3. Configuring with Maven

### Using the Spring Boot Parent

If the project can inherit from `spring-boot-starter-parent`, this parent already provides dependency management based on the Spring Boot BOM along with many default Spring Boot Maven configurations.

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

Replace `3.x.y` with the specific Spring Boot version selected for your project. Because the parent already manages dependency versions, the `spring-data-keyvalue` declaration does not need a `version` element.

### Importing the Spring Boot BOM When Another Parent Is Used

An enterprise project may have to inherit from an internal parent POM. Maven allows only one direct parent, but the project can still import the Spring Boot BOM in `dependencyManagement`:

```xml
<properties>
    <spring-boot.version>3.x.y</spring-boot.version>
</properties>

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
```

Replace `3.x.y` with the specific Spring Boot version. Importing the BOM lets the project use Spring Boot's dependency management while keeping its internal parent. However, it does not automatically add the build plugin configurations provided by `spring-boot-starter-parent`; if needed, the project must declare those configurations separately.

### Using the Spring Data BOM in Projects Not Based on Spring Boot

For standalone Spring Data applications, import the Spring Data BOM:

```xml
<properties>
    <spring-data.release>202x.x.x</spring-data.release>
</properties>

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
```

Replace `202x.x.x` with an actual Spring Data release train version that is compatible with your project's foundational dependencies. Do not put a Spring Boot version number into `spring-data.release`: the two release systems have separate versioning conventions.

### Placing the BOM in the Parent POM for Multi-Module Projects

If multiple Maven modules share a dependency set, place `dependencyManagement` in the parent POM inherited by the child modules. The parent POM can be an internal parent that imports either the Spring Boot BOM or the Spring Data BOM. Child modules declare only the dependencies they actually use:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

This lets you update versions in a single place and reduces the risk of each module picking a different release train. Distinguish `dependencyManagement` from `dependencies`: the former manages default versions, while the latter actually adds libraries to the module.

## 4. Configuring with Gradle

Gradle can consume a Maven BOM via a platform dependency. This approach does not require adding a dependency management plugin.

### Using the Spring Boot BOM

```groovy
dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:3.x.y")

    implementation "org.springframework.data:spring-data-keyvalue"
}
```

`platform(...)` brings dependency constraints from the Spring Boot BOM into dependency resolution. Replace `3.x.y` with the Spring Boot version your project uses.

### Using the Spring Data BOM

```groovy
dependencies {
    implementation platform("org.springframework.data:spring-data-bom:202x.x.x")

    implementation "org.springframework.data:spring-data-keyvalue"
}
```

Replace `202x.x.x` with the appropriate Spring Data release train. The project must still manage the Spring Framework version and dependencies outside the Spring Data BOM separately.

Gradle also supports `enforcedPlatform(...)`, but this mechanism enforces platform versions more aggressively and can affect dependency resolution for transitive components. For typical setups, prefer `platform(...)`; only use `enforcedPlatform(...)` when you genuinely want to force a version set and understand its impact.

If the project uses the Spring Boot Gradle plugin together with the `io.spring.dependency-management` plugin, you can import the Spring Boot BOM inside a `dependencyManagement` block instead of using a native platform. Choose one consistent management mechanism across the project and avoid repeating version declarations in multiple places.

## 5. Choosing Compatible Versions

Selecting a BOM is the first step; the specific version must fit the application's platform. When choosing, check:

1. **Java version:** Spring Boot and Spring Data release trains have their own minimum Java requirements. Your project's JDK version must satisfy the requirements of the entire stack.
2. **Active Spring Boot version:** If the project runs on Spring Boot, prefer the Spring Data version managed by the Spring Boot BOM. Do not upgrade `spring-data-keyvalue` on its own just because a newer version exists.
3. **Spring Data modules:** If you also use Spring Data Commons or other modules, keep them on the same release train through the appropriate BOM.
4. **Spring Framework and core libraries:** When not using the Spring Boot BOM, verify compatibility between Spring Framework, related libraries, and the selected Spring Data release train.
5. **Release documentation:** Consult the official compatibility matrix, upgrade requirements, and release notes before changing versions.

For example, a Spring Boot project using Boot's BOM should not add a manual version to `spring-data-keyvalue` to pull a release from a different train. Overriding it can cause the KeyValue module and Spring Data Commons to diverge, or cause the Spring Data stack to stop matching the Spring Framework version managed by Boot.

## 6. Verifying Dependencies After Configuration

After adding a BOM, confirm that the build actually selects the intended versions. Do not rely solely on reading the configuration file, because dependencies may also be declared transitively by other modules.

With Maven, inspect the dependency tree for Spring Data modules:

```bash
mvn dependency:tree -Dincludes=org.springframework.data
```

To inspect the effective POM after parent inheritance and BOM imports:

```bash
mvn help:effective-pom
```

With Gradle, inspect the resolved dependency:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-keyvalue \
  --configuration runtimeClasspath
```

Or list all runtime dependencies:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check the output to be sure `spring-data-keyvalue` and related Spring Data modules use versions from the chosen release train. If a dependency resolves to an unexpected version, inspect the dependency path and conflict resolution rules to find what brought that version in.

## 7. Common Version Management Mistakes

| Mistake | Possible Consequence | How to Fix |
|---|---|---|
| Manually declaring versions for individual Spring Data modules | Modules drift across release trains | Use a single shared BOM for management |
| Using a Spring Data BOM incompatible with the current Spring Boot version | Spring Data and Spring Framework stacks may be incompatible | Prefer the Spring Boot BOM in Boot applications |
| Assuming importing a BOM automatically adds dependencies | Missing classes at compile or runtime | Declare required dependencies in `dependencies` |
| Using a Spring Boot version as the Spring Data BOM version | BOM not found or wrong release selected | Choose a version following Spring Data release train conventions |
| Importing multiple BOMs managing the same artifact without checking precedence | Final resolved version differs from expectations | Use one primary management source and check effective POM / dependency insight |
| Checking only the compile classpath | Errors may only appear at runtime | Check runtime dependencies as well and run appropriate tests |

Version mismatch issues can manifest as dependency resolution failures, `NoSuchMethodError`, `NoClassDefFoundError`, or incompatible runtime behavior. When encountering errors, inspect the dependency tree before adding arbitrary version overrides.

## 8. Recommended Workflow for a Spring Data KeyValue Project

When initializing a project, follow this sequence:

1. Determine whether the project uses Spring Boot or standalone Spring Data.
2. Choose the Spring Boot BOM for Boot applications; choose the Spring Data BOM when managing Spring Data modules without Boot's BOM.
3. Lock the BOM version according to Java requirements and the platform's compatibility matrix.
4. Declare `org.springframework.data:spring-data-keyvalue` without a version if the BOM manages that artifact.
5. For multi-module projects, place dependency management in the parent POM or shared platform configuration so modules inherit it.
6. Inspect the dependency tree or dependency insight to confirm the resolved versions.

For example, a Spring Boot application practicing `KeyValueTemplate` and repositories can use the Spring Boot BOM to manage the entire stack, and then declare `spring-data-keyvalue` as a regular dependency. A standalone library using Spring Data KeyValue can import the Spring Data BOM to keep Spring Data modules aligned while managing Spring Framework and other libraries itself.

Centralized version management allows controlled upgrades and reduces errors caused by incompatible modules. The BOM provides the default version set; the dependency tree and build checks confirm that version set is actually used by the application.
