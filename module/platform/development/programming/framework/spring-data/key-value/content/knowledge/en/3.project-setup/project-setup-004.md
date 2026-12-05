# Distinguishing spring-data-keyvalue from a Specific Data Store Starter

When initializing an application using Spring Data KeyValue, you need to clearly determine whether you need the **KeyValue abstraction infrastructure** or a **connection to a specific data store**. These two needs are related, but they are not the same kind of dependency. The `spring-data-keyvalue` library provides the common API and infrastructure for working with key–value data; a Spring Boot starter for a specific data store bundles the dependencies and integration configuration required for that backend.

In the **SPRING_DATA_KEY_VALUE** module, you will learn entities, keyspaces, `KeyValueTemplate`, repositories, adapters, and how to store data using `Map`. Therefore, the dependency selection step should help you understand which abstraction layer the application uses, which backend actually stores the data, and which parts of the configuration Spring Boot handles automatically.

## 1. Two Dependency Types Solving Two Different Problems

### 1.1. `spring-data-keyvalue` Is a Spring Data Library

`spring-data-keyvalue` is an artifact in the Spring Data ecosystem. It provides the foundational components for the key–value model, such as:

- `KeyValueTemplate` and APIs for manipulating data through the KeyValue abstraction.
- The `KeyValueAdapter` contract to bridge the abstraction with a specific storage mechanism.
- Mapping metadata for domain objects, identifiers, and keyspaces.
- Repository infrastructure and query support components according to the adapter's capabilities.
- A `Map`-based adapter, useful for in-memory exercises and testing.

This artifact is a Java library added to the application's classpath. By itself, it does not install a Redis server, does not create a remote storage service, and does not decide where data is persisted. When using the Map adapter, data resides in the application process's memory; when using another backend, the corresponding adapter and integration components are required.

The library's Maven dependency coordinates are:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

With Gradle:

```groovy
dependencies {
    implementation("org.springframework.data:spring-data-keyvalue")
}
```

These examples assume the project already has a compatible version management mechanism, such as Spring Boot dependency management or the Spring Data BOM. If the project is standalone and does not use a BOM, declare a compatible version instead of leaving the dependency unversioned.

### 1.2. A Spring Boot Starter Is a Dependency Bundle for a Storage Technology

A Spring Boot starter is a convenience dependency that bundles the libraries commonly needed when integrating a technology. A backend-specific starter typically brings onto the classpath the corresponding Spring Data module, required driver or client, and related dependencies. When the corresponding Spring Boot auto-configuration is present, Boot can create connection beans and default configurations based on the classpath and application configuration.

For example, if the application needs Redis, the commonly used dependency is `spring-boot-starter-data-redis`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

With Gradle:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

This starter brings Spring Data Redis and the necessary client components into the application according to the Spring Boot version in use. It targets Redis integration; it is not an alias for `spring-data-keyvalue`.

The starter also does not provide a running Redis server on its own. The application still requires a reachable Redis instance, along with connection settings appropriate for the environment.

## 2. Relationship Between Artifacts, Spring Data Modules, and Starters

The three layers can be distinguished as follows:

| Component | Example | Primary Responsibility |
|---|---|---|
| Common infrastructure library | `spring-data-keyvalue` | Provides the KeyValue abstraction, template, metadata, adapter contract, and related repository infrastructure. |
| Backend-specific Spring Data module | `spring-data-redis` | Integrates Spring Data abstractions with Redis and provides Redis-specific APIs. |
| Backend-specific Spring Boot starter | `spring-boot-starter-data-redis` | Bundles dependencies for Redis integration and connects with Spring Boot auto-configuration. |

A starter typically pulls in the corresponding Spring Data module as a transitive dependency. A backend module may also depend on shared Spring Data modules. Therefore, when adding a starter, you may already have `spring-data-keyvalue` in the dependency graph without needing to add another copy with an arbitrary version.

This relationship does not mean every starter uses KeyValue. Each starter serves a specific technology and data model. For instance, the JPA starter targets relational databases; the MongoDB starter targets document databases; the Redis starter targets Redis. Choose based on the backend and APIs the application actually uses.

## 3. Choosing Dependencies Based on Application Goals

| Goal | Dependency to Consider | Reason |
|---|---|---|
| Learn the KeyValue abstraction or build Map-based examples | `org.springframework.data:spring-data-keyvalue` | Needs the KeyValue APIs and infrastructure; no external storage service is required for Map examples. |
| Use Redis as a backend in a Spring Boot application | `org.springframework.boot:spring-boot-starter-data-redis` | Needs Spring Data Redis, a client, and Boot configuration integration for Redis. |
| Integrate a backend that has its own Spring Data module and starter | The Spring Boot starter corresponding to that backend | Needs the data module, driver/client, and auto-configuration for the chosen technology. |
| Build a custom adapter for a key–value store | `spring-data-keyvalue` plus backend dependencies or custom adapter code | Needs the shared contract and infrastructure, while providing the backend communication implementation. |
| Work with Redis using Redis-specific APIs only | Redis starter and Spring Data Redis APIs | Uses Redis-tailored APIs, such as the Redis module's template or repositories. |

There is no single generic starter that replaces all backend starters. Starters must be tied to a specific storage technology because each backend has different drivers, connection mechanisms, configuration properties, and capabilities.

### 3.1. When Only the KeyValue Library and Map Are Needed

In lessons or isolated tests, the Map adapter lets you observe storage by keyspace and key without installing an external service. In this case, the `spring-data-keyvalue` dependency is the right starting point.

Example Map repository configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

The package must point to where the application's repositories are declared. Exact configuration depends on the Spring Data version and how the application context is initialized.

The Map adapter keeps data in application memory. Data can be lost when the process stops or restarts; therefore, do not treat the default Map adapter as a durable production storage solution.

### 3.2. When Redis Is Needed as the Backend

If the application needs data stored in Redis, add Spring Boot's Redis starter. The starter places the Redis integration components on the classpath; you then configure the host, port, credentials, and options appropriate for the environment.

Spring Data Redis provides Redis-specific APIs while also supporting the key–value repository model. Choose the API according to your needs: use the Redis template when you need control over Redis data types and commands; use repositories when you want to access domain objects through the repository abstraction. Common Spring Data KeyValue APIs may appear in the dependency graph through the backend module, but the Redis backend still determines the actual storage, querying, and consistency characteristics.

For example, an application can include the Redis starter in `pom.xml` and declare connection settings in the Spring Boot configuration file. Exact property names must be checked against the Spring Boot version your project uses; do not copy configuration from another version without verifying.

## 4. Managing Compatible Versions

Spring Boot manages many dependencies through dependency management. If a project uses the Spring Boot parent or imports `spring-boot-dependencies`, you normally do not need to specify separate versions for starters and Boot-managed Spring Data libraries.

Maven example when the project already uses the Spring Boot parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${spring-boot.version}</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <!-- Add only when the application actually uses Redis. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
```

This is an example illustrating how to declare dependencies; `${spring-boot.version}` must be replaced with the Spring Boot version chosen for your project. If the application only uses Redis and does not work directly with `spring-data-keyvalue` APIs, start with the Redis starter and check the dependency graph before adding a direct declaration.

With Gradle when Spring Boot dependency management is applied:

```groovy
dependencies {
    implementation("org.springframework.data:spring-data-keyvalue")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

If you are not using Spring Boot dependency management, use the Spring Data BOM or manage Spring Data versions under the same release train. Avoid manually pairing a newer `spring-data-keyvalue` version with an older backend module, because Spring Data modules are released and tested as compatible version sets.

Some practical rules:

- Prefer versions managed by Spring Boot or the Spring Data BOM.
- Do not set manual versions for individual Spring Data modules if a BOM already manages them.
- Do not add `spring-data-commons`, `spring-data-keyvalue`, or a backend module at mismatched versions just to work around a compile error without understanding the cause.
- When upgrading Spring Boot, review any version overrides and transitive dependencies added earlier.
- Declare a library your source code depends on directly only when you need to make the compile dependency explicit; still let the BOM manage the version.

## 5. Inspecting the Dependency Graph

After adding dependencies, verify which modules are actually brought into the application and which versions are selected. This is especially useful when a starter already pulls `spring-data-keyvalue` in transitively.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.data:spring-data-keyvalue
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-keyvalue \
  --configuration runtimeClasspath
```

The output helps you answer:

1. Is `spring-data-keyvalue` on the classpath?
2. Is it declared directly or pulled in by another dependency?
3. Which version was selected after dependency resolution?
4. Is any dependency requesting a different version that causes a conflict?

If the dependency does not appear, check the build configuration, scope, or configuration being queried. If there are multiple dependency paths, identify which component requests each version and use a BOM or dependency constraints to resolve them consistently.

## 6. Common Misconceptions

**Treating `spring-data-keyvalue` as a starter.** It is a Spring Data library. It does not by itself imply that a specific backend has been configured and is ready to connect.

**Assuming adding the KeyValue library creates a Redis server.** A dependency only adds library code to the application. Redis is a separate service that must be deployed and reachable.

**Adding the Redis starter while expecting it to behave like the Map adapter.** Redis is a separate backend with its own connection configuration and storage semantics. Using Redis does not mean the application is using Map.

**Adding both the core library and a starter and pinning two different versions.** The starter may already pull in the core module transitively. Check the dependency graph and let the BOM manage compatible versions.

**Assuming all starters provide the same API.** Starters integrate specific technologies. The APIs and capabilities of Redis, MongoDB, or another backend cannot be inferred merely from the shared "Spring Data" name.

**Using the Map adapter as a durable store.** Map is suited for learning and in-memory experimentation. Data is not guaranteed to survive after the process terminates by default.

## 7. Workflow for Choosing Dependencies in a New Project

Follow this sequence before starting to write repositories or services:

1. **Identify the storage goal.** Do you only want to learn the KeyValue API with Map, or do you need a standalone backend such as Redis?
2. **Choose the appropriate abstraction.** If you need template and repositories following the KeyValue model, identify the Spring Data KeyValue APIs your source code will use.
3. **Select the module or starter by backend.** If using Redis in Spring Boot, add the Redis starter. For another backend, choose the corresponding starter and module.
4. **Verify dependency management.** Confirm the project uses a compatible Spring Boot BOM or Spring Data BOM.
5. **Inspect the dependency graph.** Determine whether `spring-data-keyvalue` is already pulled in and which version was selected.
6. **Configure the backend and verify connectivity.** For external services, verify endpoints, credentials, and reachability; for Map, verify the adapter and repositories initialize.
7. **Verify storage characteristics.** Determine whether data is durable, what the query limitations are, and how the application behaves on restart.

## 8. Reinforcement Exercises

**Exercise 1 — Map Only:** Create a small application with a `Product` entity, configure a Map repository, and perform save, find, update, and delete operations. List the direct dependencies and explain why the Redis starter is not needed.

**Exercise 2 — Switching to Redis:** Add the Redis starter, configure a connection to a Redis instance, and observe how Spring Data Redis and `spring-data-keyvalue` appear in the dependency graph. Distinguish beans created by auto-configuration from repositories declared by the application.

**Exercise 3 — Comparing Dependencies:** Record the libraries pulled in under both the Map and Redis configurations. Explain which components belong to Spring Data KeyValue, which belong to the Redis module, which belong to Spring Boot, and which are the client/driver.

**Exercise 4 — Checking Versions:** Intentionally inspect the dependency tree when a version override is present, identify the conflicting path, and then return the configuration to a BOM-managed version set.

After these exercises, you should be able to explain why `spring-data-keyvalue` and `spring-boot-starter-data-redis` have different roles, when each dependency should be declared, and how to verify the actual versions used by the build. This is the basis for setting up a Spring Data KeyValue project aligned with your storage goals and avoiding confusion between abstraction, backend, and Spring Boot auto-configuration.
