# Optional Dependencies and Module-Specific Feature Limits

Writing a repository in Kotlin does not mean the application supports coroutines. Adding a coroutines library likewise does not turn a blocking repository into non-blocking data access. A feature only works when the language, dependencies, Spring infrastructure, storage module, and driver all support that execution path together.

In Spring Data Commons, many abstractions are designed for reuse across data stores. However, Commons does not supply a query engine, driver, or transaction manager on behalf of every store. Optional dependencies allow the library to serve many application types without forcing every user to pull in the entire Kotlin and coroutine ecosystem.

This lesson belongs to the **Kotlin and Coroutines** chapter, module **SPRING_DATA_COMMONS**. It focuses on selecting the right Repository, CRUD, query, and metadata abstractions for Kotlin, while recognizing limits when using pagination, projections, auditing, or repository extensions across individual stores.

## 1. Reading the Concept of Optional Dependencies Correctly

### 1.1. Optional to the Library, Required for the Feature

A Java application using standard repositories does not necessarily need the coroutine runtime. Therefore, a shared library may avoid pulling in all coroutine dependencies as mandatory for every application.

However, when an application actively uses `suspend`, `Flow`, and coroutine repositories, the dependencies needed for that integration path become requirements of the application.

This can be expressed as:

```text
Not using Kotlin/coroutine features
    -> May not need dependencies dedicated to those features

Using Kotlin/coroutine features
    -> Must have sufficient dependencies, compatible versions, and supporting store
```

Do not interpret "optional" as "same behavior with or without it." Missing libraries can prevent an integration from activating, or cause errors when Spring creates repositories, reads metadata, or invokes a specific method.

### 1.2. Producer Dependencies Differ from Consumer Dependencies

In Maven, when library A declares dependency B as optional, application C depending on A generally does not receive B transitively through that link. If C needs features relying on B, C must ensure B is present via its own declaration or another valid dependency path.

```text
Application C --> Library A -- optional --> Library B

C should not assume B is already present to use features of A that rely on B.
```

Putting `<optional>true</optional>` on a dependency inside an application is also not a runtime feature toggle for that application itself. Its primary meaning governs how that dependency propagates to consumers of the artifact.

Similarly, a dependency present only in test scope or omitted from runtime packaging can allow tests to pass while the deployed application misses classes.

### 1.3. Seeing a Class Is Not Proof of Full Feature Support

Having the `CoroutineCrudRepository` interface on the classpath does not prove the repository factory of the store in use will create a suitable implementation.

Having the `Flow` class likewise does not prove a query returning `Flow<Entity>` is supported by a specific module across all query forms.

Verify the entire chain:

```text
Compatible Kotlin code and compiler
              |
              v
Kotlin runtime, metadata, and reflection when needed
              |
              v
Coroutine runtime and required bridges
              |
              v
Spring Framework and Spring Data Commons integration
              |
              v
Store module, repository factory, and query engine
              |
              v
Driver and actual capabilities of the data store
```

## 2. Dependency Groups to Distinguish

### 2.1. Kotlin Standard Library

Common artifact:

```text
org.jetbrains.kotlin:kotlin-stdlib
```

The standard library provides Kotlin's core runtime components and foundational APIs. It is not the coroutine engine and does not contain full high-level reflection capabilities.

A project written in Kotlin needs suitable compiler/build configuration in addition to runtime dependencies. Adding `kotlin-stdlib` to a project compiling only Java does not automatically create a Kotlin compilation step.

### 2.2. Kotlin Reflection

Artifact:

```text
org.jetbrains.kotlin:kotlin-reflect
```

Spring and Spring Data may require Kotlin-specific information to handle constructors, parameters, properties, and nullability in supported integrations.

`kotlin-reflect` is a runtime dependency tied to those capabilities. It is not a compiler plugin and does not automatically make Kotlin classes inheritable.

Do not assume pure Java reflection supplies the exact same Kotlin metadata semantics. When using Kotlin with Spring Data, include reflection in your configuration per the requirements of the version set and features in use.

### 2.3. Coroutines Core

Artifact:

```text
org.jetbrains.kotlinx:kotlinx-coroutines-core
```

This library provides the coroutine model, scopes, cancellation, and Kotlin `Flow` along with many related primitives.

However, having coroutines core alone does not mean all adapters from Reactive Streams or Reactor to coroutines are present.

### 2.4. Reactive Streams Bridge

Artifact:

```text
org.jetbrains.kotlinx:kotlinx-coroutines-reactive
```

This integration module supports converting between coroutines/Flow and Reactive Streams publishers via the provided APIs.

It is not a reactive driver for MongoDB, R2DBC, or any other store. A language bridge does not replace the data access layer.

### 2.5. Reactor Bridge

Artifact:

```text
org.jetbrains.kotlinx:kotlinx-coroutines-reactor
```

This library provides dedicated Reactor integration, such as extensions for awaiting `Mono` results and coroutine builders for Reactor types, per the APIs of the version in use.

For Spring Data's coroutine repository integration path built on reactive/Reactor infrastructure, ensure the full set of coroutines core, reactive, and reactor dependencies required by the version. Do not assume core alone is sufficient just because the compiler recognizes `Flow`.

### 2.6. Responsibility Matrix

| Component | Provides | Does Not Automatically Provide |
| --- | --- | --- |
| Kotlin compiler/build plugin | Compiles Kotlin code | Store implementations |
| `kotlin-stdlib` | Core Kotlin runtime and APIs | Reactive drivers |
| `kotlin-reflect` | Kotlin-specific reflection | Opening final classes or creating transactions |
| `kotlinx-coroutines-core` | Coroutines and Flow | All Spring/Reactor adapters |
| `kotlinx-coroutines-reactive` | Reactive Streams integration | Store query engine |
| `kotlinx-coroutines-reactor` | Reactor/coroutine integration | Turning blocking JPA into non-blocking |
| Spring Data Commons | Shared repository abstractions and integrations | Identical capabilities across every data store |
| Store module and driver | Corresponding mapping, query execution, and I/O | Features outside the module's contract |

## 3. A Dependency Configuration Must Make Its Assumptions Explicit

The example below chooses **Spring Data MongoDB reactive** as the store and uses Kotlin coroutines. This is an illustrative Spring Boot-style configuration, not a mandatory list for every module.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-mongodb-reactive</artifactId>
    </dependency>

    <dependency>
        <groupId>org.jetbrains.kotlin</groupId>
        <artifactId>kotlin-stdlib</artifactId>
    </dependency>

    <dependency>
        <groupId>org.jetbrains.kotlin</groupId>
        <artifactId>kotlin-reflect</artifactId>
    </dependency>

    <dependency>
        <groupId>org.jetbrains.kotlinx</groupId>
        <artifactId>kotlinx-coroutines-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.jetbrains.kotlinx</groupId>
        <artifactId>kotlinx-coroutines-reactive</artifactId>
    </dependency>

    <dependency>
        <groupId>org.jetbrains.kotlinx</groupId>
        <artifactId>kotlinx-coroutines-reactor</artifactId>
    </dependency>
</dependencies>
```

Assumptions of this XML snippet:

1. The project uses a parent/BOM or dependency management mechanism governing compatible versions in the example.
2. The Kotlin compiler and compilation step are configured separately.
3. The application already configures MongoDB connectivity and appropriate repository discovery.
4. No override or exclusion strips a required component.

This is not a complete `pom.xml`. Without proper dependency management, never omit versions expecting the build tool to automatically select the right library set.

Starters may pull in multiple transitive components. Explicitly listing feature dependencies in the example declares the application's needs; it does not mean every application must repeat all dependencies already managed by a starter.

For R2DBC, select the R2DBC starter/module and the corresponding database's R2DBC driver. A JDBC driver does not automatically substitute for an R2DBC driver. With standard JPA or Spring Data JDBC, evaluate their blocking paths rather than swapping the starter name while keeping all reactive coroutine assumptions intact.