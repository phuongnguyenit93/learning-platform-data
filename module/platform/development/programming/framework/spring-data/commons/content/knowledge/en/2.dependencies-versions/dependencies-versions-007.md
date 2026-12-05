# Managing Optional Dependencies for Reactive, Querydsl, Web, and Kotlin

Spring Data Commons provides many shared abstractions, yet an application does not necessarily use all of its integration branches. A synchronous Java application might not need coroutines; a background job might not need web support; a repository using derived queries might not need Querydsl.

Managing optional dependencies means identifying which features are actually required, which components supply them, which dependencies must be present at build time or runtime, and which source manages their versions. An API appearing in Commons does not automatically turn every store module into an implementation of that API.

This lesson belongs to the **Dependencies and Versions** chapter and focuses on four integration groups: reactive, Querydsl, web, and Kotlin. The configuration snippets illustrate individual needs; versions must be managed according to the project's actual dependency set and modules.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish optional features from dependencies that become mandatory once that feature is chosen.
- Distinguish Maven `optional`, dependency scopes, and Gradle configuration-based declarations.
- Identify the roles of Reactor, reactive store modules, and drivers.
- Separate Querydsl runtime dependencies from annotation processors used to generate query types.
- Identify what Spring Data web support provides and what the application must configure separately.
- Choose base Kotlin, reflection, and coroutine dependencies according to actual needs.
- Recognize errors caused by missing dependencies, wrong classpaths, code generation, or missing store support.

## 2. "Optional" Has Several Different Meanings

### 2.1. Optional for Consumers Who Do Not Use the Feature

An application using only synchronous repositories does not need to add Reactor merely because Commons contains reactive APIs. An application that does not serve HTTP does not need to add a web stack merely to use `PageRequest` or `Sort` in a service.

However, once an application uses a public API with types such as `Mono`, Querydsl's `Predicate`, or `Flow`, the library defining that type must be present on the relevant classpaths. For the chosen feature, this dependency is no longer something you can arbitrarily omit.

### 2.2. Optional Dependencies in Library Metadata

In Maven, `<optional>true</optional>` expresses that a dependency is not propagated transitively to consuming projects by default as an ordinary dependency would be. It does not mean that dependency is unnecessary when the corresponding feature is used.

The following example may appear in a library providing Reactor integration. It assumes the library's dependency management already supplies an appropriate Reactor version:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-core</artifactId>
    <optional>true</optional>
</dependency>
```

The library still needs Reactor to compile the code using Reactor. A consuming application wanting to use that integration must include the needed dependency in its own configuration.

If the library's public API returns `Mono<Customer>`, an application consuming that API must also see the `Mono` type. Marking the dependency optional does not hide a dependency exposed in the method signature.

### 2.3. Compile-Only Dependencies Are a Different Choice

| Mechanism | Primary meaning | What must not be inferred |
| --- | --- | --- |
| Maven `optional` | Restricts transitive propagation of the dependency to consumers | That the feature still runs when the library is missing at runtime |
| Maven `provided` | Compiles against the dependency, expecting the runtime environment to supply it | That every deployment environment automatically supplies that dependency |
| Gradle `implementation` | Dependency participates in implementation and runtime per configuration rules | That the version is automatically compatible with the entire system |
| Gradle `api` | In the Java Library model, the dependency is also exposed to API consumers | That merely having the type means a corresponding implementation exists |
| Gradle `compileOnly` | Dependency is on the compile classpath, not added to runtime by default | Complete equivalence with Maven `optional` |
| Annotation processor or code generator | Runs during build to generate code or metadata | Replaces API/runtime dependencies used by the generated code |
| Test dependency | Serves testing under a test scope or configuration | That the packaged application also includes that dependency |

In particular, do not use `compileOnly` to make a dependency "look optional" if runtime code always uses it directly. Successful compilation may simply delay the failure until runtime.

## 3. Map Out Features Before Adding Libraries

| Feature group | Commonly involved components | What to decide upfront |
| --- | --- | --- |
| Reactive | Reactive APIs in Commons, Reactor or related reactive types, reactive store module, driver | Does the store have a suitable reactive access path? |
| Querydsl | Querydsl API, store integration, generated Q-types, and code-generation tool | Which Querydsl module, processor, and namespace are needed? |
| Web | Spring MVC or WebFlux, argument-binding support, optionally HATEOAS or Querydsl web binding | Which web features are needed, and on which stack? |
| Kotlin | Kotlin standard library, reflection when needed, compiler/plugins; coroutines if used | Just writing Kotlin, or also using coroutine repositories? |

Each branch has three independent conditions:

1. **Dependencies present:** required classes appear on the right classpaths.
2. **Implementation and support present:** the chosen module implements that feature.
3. **Configuration present:** the application enables, maps, and wires components properly.

Missing any one of the three can keep the feature from working. Do not react to every failure by adding an arbitrary JAR whose name resembles the missing API.

## 4. Reactive: Data Types Do Not Replace a Data-Access Path

### 4.1. Component Layers to Distinguish

In a Spring Data application using Reactor, you may encounter:

- Reactive repository abstractions from Spring Data Commons.
- Reactor types such as `Mono` and `Flux`.
- A store module supporting reactive repositories.
- A matching reactive driver and data-access mechanism.
- WebFlux if the application also needs an HTTP layer on that model.

Reactor supplies reactive data types and operators; Reactor does not itself provide MongoDB persistence, SQL access, or repository support for arbitrary stores.

Similarly, `ReactiveCrudRepository` is a repository contract. To create a bean executing that contract, the application needs a supporting store module, mappings, and corresponding configuration.

### 4.2. Choose Dependencies by Usage Path

For a Boot application needing reactive MongoDB repositories, a Maven declaration might be:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-mongodb-reactive</artifactId>
</dependency>
```

This assumes Boot dependency management is already configured. The starter brings in the dependency set serving that integration path; inspect the dependency graph to confirm actual components and versions.

If the application is a data-processing worker serving no HTTP endpoints, do not add a web starter just to have reactive repositories. If the application needs WebFlux endpoints, the web layer is an additional choice with its own configuration.

For relational data, distinguish the synchronous JPA/JDBC approach from reactive access supported by a suitable module such as R2DBC. Adding Reactor alongside JPA does not make JPA a non-blocking persistence API.

### 4.3. Wrapping Synchronous Code Does Not Create a Reactive Driver

Consider the following idea:

```java
Mono<Customer> result = Mono.fromCallable(
        () -> blockingRepository.findById(id).orElseThrow());
```

This remains a synchronous repository operation placed inside a publisher. When executed, it can still block threads. To use this adaptation intentionally, the application must manage schedulers and resources properly; it is not equivalent to replacing the persistence layer with a reactive driver.

Changing a service return type to `Mono` also does not prove that transactions, context propagation, and auditing have properly transitioned to the reactive model.

### 4.4. Inspect the Execution Context as Well

If the application uses auditor/principal auditing in a reactive flow, an auditor-providing mechanism suited to that flow is needed. Do not assume that reading a user via a synchronous thread-local works unchanged across every reactive pipeline.

If using reactive transactions, reactive-compatible transaction support and a matching transaction manager must be present. Presence of a transaction annotation is not enough to conclude every invoked publisher executes within the desired transaction boundary.

## 5. Querydsl: Separating API, Store Integration, and Generated Code

### 5.1. What Does Querydsl Serve?

Querydsl allows expressing queries using Java types instead of plain string concatenation. In common usage with a domain model, the build generates Q-types, such as `QCustomer`, containing typed property paths.

Several Spring Data modules integrate Querydsl via abstractions such as `QuerydslPredicateExecutor`. Commons provides the shared contracts and related infrastructure, while actual support depends on the store module and version.

Do not assume every repository can simply add `QuerydslPredicateExecutor` and execute every Querydsl query operation.

### 5.2. Three Dependency Groups to Manage Separately

| Group | Role | Example contents |
| --- | --- | --- |
| Query API and library | Provides types used by application code, integration, and generated code | `Predicate`, typed property paths, and technology-specific Querydsl API |
| Store integration | Translates predicates and repository calls into appropriate queries | Querydsl implementation supported by the Spring Data module |
| Code generation | Generates Q-types from domain source models | Annotation processor, build config, and generated sources directory |

For JPA, commonly examined artifacts include `querydsl-jpa` and `querydsl-apt`, along with related APIs. Specific artifacts, namespaces, classifiers, and processors must match the Querydsl line, JPA line, and build tool in use.

Do not copy a processor configuration verbatim from another project when your project uses a different namespace or platform generation. A processor written for one annotation model does not automatically recognize all others.

### 5.3. Why Is `QCustomer` Still Missing Even When Dependencies Are Present?

`QCustomer` is usually not a class downloaded from the Commons dependency. It is generated from the project's own `Customer` model.

If the compiler reports `QCustomer` cannot be found, check:

1. Is the processor declared in the proper annotation-processing configuration?
2. Does the processor support the model's annotations and namespace?
3. Is the target model located in a source set or module visible to the processor?
4. Did the build actually execute the code-generation step?
5. Are generated sources included in the compilation step that needs them?
6. Do the IDE and CI agree on how code generation runs?

Adding only the Querydsl runtime library does not guarantee the processor runs automatically. Conversely, having only the processor does not guarantee runtime has the classes required by generated Q-code or store integration.

### 5.4. Example of Query Code Intent

Suppose the store module supports Querydsl integration, the repository includes `QuerydslPredicateExecutor<Customer>`, and the build generated `QCustomer` with a boolean `active` property:

```java
QCustomer customer = QCustomer.customer;

Iterable<Customer> activeCustomers =
        customerRepository.findAll(customer.active.isTrue());
```

This snippet shows a predicate built from a Q-type. It does not replace store mapping configuration, indexes, or integration dependencies.

When modifying the domain model, Q-types must be regenerated. If stale Q-code exists only on one developer's machine, the IDE may work while a clean CI build fails. Hence, the build process itself must generate required outputs from committed source and configuration.

### 5.5. Querydsl with Kotlin Requires Checking the Entire Generation Chain

If domain source models are written in Kotlin, Java annotation processors do not by default process Kotlin code directly in the same way as Java. Choose an appropriate mechanism, such as configuring kapt when the processor and project support that approach.

Do not treat kapt and KSP as two names for the same tool. KSP requires a processor or integration compatible with KSP. Check the capabilities of the chosen code generator before altering build configuration.

## 6. Web: Separating Pagination Types from HTTP Integration

### 6.1. Using `Pageable` Does Not Require Web Support

`Pageable`, `PageRequest`, `Page`, `Slice`, and `Sort` can be used directly in services or background jobs. They do not require the application to expose HTTP endpoints.

Web support is an additional adaptation layer. For example, an argument resolver can turn HTTP parameters such as `page`, `size`, and `sort` into a `Pageable` or `Sort` for a controller.

```text
HTTP parameters
    |
    v
Web stack argument resolver
    |
    v
Pageable / Sort
    |
    v
Service or repository supporting the corresponding operation
```

Having `Pageable` on the classpath does not prove the web stack has registered a resolver to construct it from requests.

### 6.2. Choose Spring MVC or WebFlux Correctly

A Spring MVC controller and a WebFlux handler operate on different infrastructure. Use configuration and resolver mechanisms matching the application's stack, modules, and version.

In Spring MVC integration, you may encounter `@EnableSpringDataWebSupport` to enable Spring Data web support. In Boot applications, part of the configuration may be supplied via auto-configuration when relevant conditions are satisfied.

Determine whether the application relies on auto-configuration or explicit configuration before manually adding annotations or resolvers. Re-registering components can alter or duplicate default configuration. For WebFlux, separately verify its corresponding support mechanism; do not assume an MVC setup applies verbatim to the reactive web stack.

### 6.3. Example Controller Receiving Pagination

Suppose an MVC application has configured the argument resolver, the repository supports the query, and a `CustomerSummary` projection type exists:

```java
@GetMapping("/customers")
public Page<CustomerSummary> list(Pageable pageable) {
    return customerRepository.findByActiveTrue(pageable);
}
```

A request might mean:

```text
GET /customers?page=0&size=20&sort=email,asc
```

Parameter names and page numbering must be checked against actual configuration. Binding support does not define the entire application API contract on its own.

You must decide page-size limits, allowed sort fields, and invalid-input handling. This protects API consistency and prevents clients from coupling to arbitrary persistence properties.

When returning paginated results over HTTP, choose an intentional response shape—such as an application DTO or a representation mechanism supported by the library version. Do not treat every JSON detail of an internal implementation such as `PageImpl` as an immutable contract across upgrades.

### 6.4. Spring Data Web Support Is Not Spring Data REST

Web support can provide type conversion and argument binding. Spring Data REST is a separate integration path that exposes repositories as HTTP resources using its own mechanisms.

Merely adding Commons and enabling web support does not generate full CRUD endpoints for every repository. Likewise, do not pull Spring Data REST into an application just to accept `Pageable` in a custom controller you wrote yourself.

If you need HATEOAS links and resource representations, that is an additional requirement needing appropriate dependencies and configuration. Do not add an entire web-extension suite when the application only needs lightweight argument binding.

### 6.5. Domain Conversion and Querydsl Web Binding Are Optional Extensions

Some web configurations support converting ID values into domain objects or binding requests into Querydsl predicates. These capabilities depend on specific support conditions and configuration.

Distinguish clearly:

- Converting an ID into an object does not automatically perform authorization checks on that object.
- Binding a request into a predicate does not automatically restrict which fields a client is allowed to search.
- Having Querydsl on the classpath does not prove the store module can execute every predicate generated by the web layer.

If a feature needs only a few fixed business filters, an input DTO and explicit criteria-mapping logic can produce a clearer contract. If using Querydsl binding, configure property allowlists and binding rules strictly according to needs.

## 7. Kotlin: Separating Language, Reflection, and Coroutines

### 7.1. Basic Kotlin Does Not Mean Reactive

An application written in Kotlin can still use synchronous repositories. There is no need to add coroutines or WebFlux just because source files end in `.kt`.

Components commonly needing attention are:

| Component | Role |
| --- | --- |
| Kotlin compiler and build plugin | Compiles Kotlin code, manages language options and JVM target |
| Kotlin standard library | Provides Kotlin runtime types and utilities |
| `kotlin-reflect` | Provides Kotlin reflection for introspection mechanisms that need it |
| Framework-oriented plugins | Supports requirements such as opening classes or generating constructors where needed |
| Coroutine libraries | Provides `Flow`, coroutines, and reactive integration when used |

In Kotlin setups where Spring Data uses reflection to inspect constructors, properties, or type metadata, `kotlin-reflect` must be provided as required by the active integration line. Having the Kotlin compiler does not mean runtime includes the reflection library.

Plugins serving Spring or JPA solve specific requirements. Do not apply a JPA configuration verbatim to every store type just because everything is written in Kotlin.

### 7.2. Constructors, Nullability, and Mapping Remain the Store's Job

Kotlin supports expressing nullable properties, default values, and immutable models. Spring Data includes mechanisms supporting Kotlin models, yet object instantiation and mapping still depend on metadata and the store module.

When using a `data class` or constructors with default values, test how missing fields, `null` values, IDs, and auditing fields are mapped. Do not assume every Kotlin constructor behaves identically across all stores.

Declaring a non-null property also does not fix `null` values already sitting in the datastore. Source model constraints must align with actual data and corresponding mapping rules.

### 7.3. Coroutine Repositories Require an Additional Integration Layer

Abstractions such as `CoroutineCrudRepository` allow expressing operations with `suspend` and coroutine types. They require a module with matching support; changing the interface does not automatically create coroutine data-access paths for every store.

Example declaration, assuming the module supports coroutine repositories and corresponding derived queries:

```kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CustomerRepository : CoroutineCrudRepository<Customer, String> {
    suspend fun findByEmail(email: String): Customer?

    fun findByActiveTrue(): Flow<Customer>
}
```

Here:

- `suspend` is a property of the Kotlin method, not proof that an arbitrary driver is non-blocking.
- `Flow` comes from the coroutines library.
- Execution and reactive-data integration require the module's corresponding components.
- The `Customer?` type expresses the possibility of not finding a match in the Kotlin contract.

### 7.4. Coroutine Dependencies as Needed

Commonly involved artifacts include:

- `org.jetbrains.kotlinx:kotlinx-coroutines-core` for coroutines and `Flow`.
- `org.jetbrains.kotlinx:kotlinx-coroutines-reactor` when integrating coroutines with Reactor.
- `org.jetbrains.kotlin:kotlin-reflect` for Kotlin reflection required by configuration.

In a project that already has proper dependency management, the Maven declarations might be:

```xml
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
    <artifactId>kotlinx-coroutines-reactor</artifactId>
</dependency>
```

This is not an entire Kotlin build. You still need the compiler/plugin, standard library, and data modules as required. Inspect the dependency graph to see what starters or other dependencies already provide, and verify versions for components outside the active management scope.

Kotlin plugin versions, Kotlin runtime libraries, coroutines, and JVM target are related, yet do not share a single version number across all of them. Cross-check the integration set's requirements rather than copying one value to every artifact.

## 8. Managing Versions by Responsibility Group

If the application uses Spring Boot, Boot's dependency management is a sensible starting point for dependencies within its managed scope. Without Boot, identify corresponding management sources for Spring Data and supplemental ecosystems.

The Spring Data BOM is not a promise that every version of Reactor, Querydsl, Kotlin compiler, coroutines, web stack, and code-generation tools has already been configured for your project. Inspect the effective managed contents of the exact set in use.

| Group | What to cross-check together |
| --- | --- |
| Spring Data | Commons, store module, feature support scope |
| Reactive | Reactor, related reactive libraries, reactive module, and driver |
| Querydsl | API/runtime, store-specific module, processor, classifier, or namespace |
| Web | Spring Framework web stack, resolvers, HATEOAS or REST integration if used |
| Kotlin | Compiler/plugin, standard library, reflection, coroutines, and JVM target |

Pay special attention to versions of build plugins and annotation processors. Runtime library dependency management does not always apply automatically to plugin or processor configurations in the same way. Explicitly specifying version sources at each place helps prevent two different versions from entering build and runtime.

## 9. Designing a Library with Optional Integrations

When building a library using Commons, optionality should be reflected in code structure as well, not only in the build file.

One possible organization is:

```text
Core component
    +-- shared contracts needed by all consumers

Reactive integration
    +-- APIs and config specific to Reactor/reactive

Web integration
    +-- web resolvers or adapters

Querydsl integration
    +-- binding or predicate utilities
```

You can split into separate artifacts when dependency boundaries deliver practical value. If kept in a single artifact, ensure code for unused branches is not initialized or loaded in a way that requires the optional dependencies.

In Boot integration libraries, conditions such as `@ConditionalOnClass` can help register configuration only when matching dependencies are present. However, how conditions are placed and how types are referenced in configuration must follow the framework's processing rules. Adding an annotation alone does not guarantee every class-loading path is safe when a library is absent.

The published contract must also be clear: if a public API always returns `Mono`, it is already a Reactor-dependent API. Do not describe that API as reactive-independent merely because the dependency is marked optional in Maven.

## 10. Choosing Dependency Sets for Specific Applications

### Case A: Synchronous Java Job, No HTTP

A job reads customers page by page and writes processing results. Use a synchronous store module along with needed `Pageable`, `PageRequest`, or `Sort` types.

Do not bring in a web stack just to build pagination requests. Do not add Querydsl if derived queries or existing query methods already meet requirements. Do not add Kotlin or coroutines when no related code or APIs exist.

### Case B: Reactive MongoDB Service with an HTTP API

Requires MongoDB's reactive data path, reactive types, and an appropriate HTTP layer such as WebFlux if the design selects that stack.

Separately verify pagination or filter binding on the web stack. Do not assume reactive repositories automatically create argument resolvers for every controller.

### Case C: JPA Application with Dynamic Filtering via Querydsl

Requires the appropriate JPA store module, related Querydsl libraries, and processor configuration generating Q-types from entities. If exposing filters over HTTP, web binding is an additional choice.

A clean build must generate the required Q-types on its own. Running in an IDE with stale Q-classes is not enough to confirm build configuration is complete.

### Case D: Kotlin Application Using Synchronous Repositories

Requires the Kotlin build chain, runtime, and reflection according to mapping needs. Coroutines are not needed just to call a synchronous repository from Kotlin code.

If later migrating to coroutine repositories, re-evaluate the store module, coroutine dependencies, reactive bridges, and context propagation. This is an execution-path change, not merely adding the `suspend` keyword.

## 11. Workflow for Adding an Optional Dependency Group

1. **Describe the needed feature.** For example, "controller receives `Pageable` from requests" is more concrete than "add web support."
2. **Identify API and implementation.** Specify which library defines the types, which module executes them, and which store supports them.
3. **Separate by lifecycle phase.** Separate compiler/plugins, processors, compile API, runtime, and tests.
4. **Choose the version-management source.** Use the coordinated set; document any components outside management scope.
5. **Declare the minimum sufficient for the feature.** Check transitive dependencies before adding unnecessary duplicate declarations.
6. **Inspect the resolved dependency graph.** Verify runtime, processor, and framework dependencies were not skewed unexpectedly.
7. **Test the exact execution path.** Invoke the repository, test HTTP binding, generate Q-types, or run coroutines for the added feature.
8. **Keep optionality meaningful.** For libraries, also test the case where dependencies of unused integration branches are absent.

For example, testing Querydsl should include a clean build and executing a query against an appropriate store. Testing web support should send requests verifying resolvers and page-limit rules. Merely checking that the application context starts may miss these paths.

## 12. Diagnosing Missing Dependencies by Symptom

| Symptom | What to investigate first |
| --- | --- |
| `Mono` or `Flux` not found at compile time | Whether Reactor is on the compile classpath of the module containing the code |
| Runtime missing reactive classes despite compiling | Scope/configuration, library optional dependencies, and runtime package |
| Reactive repository fails to be created | Whether the store module supports it, scan scope, and repository config |
| `QCustomer` not found | Processor, namespace, source set, generation step, and generated sources |
| Q-types exist yet Querydsl classes missing at runtime | API/runtime dependencies needed by generated code or store integration |
| Controller fails to bind `Pageable` | Web stack, argument resolvers, auto-configuration, and explicit configuration |
| Web support added yet no CRUD endpoints appear | Whether web argument binding was confused with Spring Data REST |
| Kotlin model introspection error | Kotlin runtime/reflection, constructors, and mapping metadata |
| `Flow` or coroutine bridge class not found | `coroutines-core` and bridge dependencies needed for the active integration path |
| `NoSuchMethodError` after adding a feature | Actual runtime dependency versions compared with the managed set |

A symptom does not uniquely pinpoint a single root cause. Read the entire error chain and actual classpath before changing versions or adding dependencies. If the error stems from a module not supporting a capability, adding a library that defines the types will not necessarily resolve it.

## 13. Self-Check Exercises

### Question 1

A service has no HTTP endpoints yet uses `PageRequest` to read data page by page. Does it strictly require Spring MVC?

**Answer hint:** No. Creating pagination descriptors in code does not require web argument binding. Add the web layer only when concrete web requirements exist.

### Question 2

A library marks Reactor as Maven optional and exposes a method returning `Mono<Customer>`. Can an application using that method omit Reactor?

**Answer hint:** No. Optional limits transitive propagation; it does not remove the Reactor type from the API contract. Consumers need the appropriate dependencies to compile and run that integration path.

### Question 3

Querydsl libraries were added, yet a clean build still reports `QCustomer` is missing. What should be checked?

**Answer hint:** Check the annotation processor, matching namespace or classifier, model source location, code-generation config, and inclusion of generated sources in compilation. Runtime dependencies do not replace the Q-type generation step.

### Question 4

Does adding `reactor-core` alongside JPA repositories make all persistence operations non-blocking?

**Answer hint:** No. A data-access path and driver supporting that model are required. Wrapping a synchronous call in a publisher retains the blocking nature of the underlying operation.

### Question 5

Must an application written in Kotlin use coroutine repositories?

**Answer hint:** No. Kotlin can use synchronous repositories. Coroutines are a separate choice requiring matching abstractions, dependencies, and store support.

### Question 6

A project manages Commons and the store module via a BOM. Can we assume versions of the Kotlin plugin and Querydsl processor are automatically chosen correctly as well?

**Answer hint:** No. Inspect the active management scope and how the build tool supplies versions for each plugin, processor, or runtime dependency.

### Question 7

What proves an integration part is genuinely optional for consumers who do not use it?

**Answer hint:** Core APIs, published dependencies, and configuration startup do not force pulling in or loading classes of that integration part. At the same time, documentation must state clearly which dependencies to add when a consumer intentionally enables the feature.
