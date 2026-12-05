# Scope of Using Commons Directly in a Library or Application

Spring Data Commons is the shared foundation for many Spring Data modules. You can directly use certain types such as `Pageable`, `Sort`, `Page`, `Slice`, or repository contracts without requiring the application to use JPA or MongoDB.

However, having the `spring-data-commons` dependency does not mean the application already has a complete persistence mechanism. Using Commons directly also affects a library's public API, the dependencies consumers must receive, and how versions are managed.

This lesson belongs to the **Dependencies and Versions** chapter of the **SPRING_DATA_COMMONS** module. The goal is to properly determine the scope of using Commons in a library or application, distinguish direct dependencies from transitive dependencies, and choose the right declaration scope.

## 1. "Direct Use" Has Two Aspects

Two questions that are often conflated must be separated:

1. **Does the source code invoke or expose Commons APIs?**
2. **Does the module's build declare a direct Commons dependency?**

For example, an application using a JPA starter can compile code referencing `Pageable` because Commons is already on the classpath via a transitive dependency. The source code uses the Commons API directly, even though the build has not declared a direct dependency edge to Commons.

Conversely, adding Commons to the build without using any of its APIs provides no automatic value to the application.

| Concept | Meaning |
| --- | --- |
| Direct dependency | The module declares that artifact in its own dependency configuration |
| Transitive dependency | The artifact is pulled in through another dependency's dependencies |
| Implementation-used dependency | Internal code needs the dependency, yet the public contract may not mention it |
| Dependency exposed in public API | Types from the dependency appear in parameters, return types, supertypes, or other public contracts |
| Dependency scope | Rules governing how a dependency is present at compile, test, runtime, and how it is exposed to consumers |

The Commons artifact is:

```text
org.springframework.data:spring-data-commons
```

You should not infer usage scope merely from seeing this artifact in a library list. You must inspect the source code, public APIs, and published dependencies.

## 2. What Can Be Used When Depending Only on Commons

Commons contains shared abstractions and infrastructure. Several groups can be referenced independently of a store module:

| API group | Examples of direct usage | What does not appear automatically |
| --- | --- | --- |
| Pagination and sorting | Creating `PageRequest`, passing `Pageable`, describing `Sort` | Database querying or automatic list sorting |
| Paginated results | Using `Page`, `Slice` as contracts or constructing matching results | Accurate total element count if the implementation does not compute it |
| Repository | Declaring `Repository`, `CrudRepository`, or intermediate interfaces | A repository bean capable of executing CRUD |
| Query by Example | Creating `Example`, configuring `ExampleMatcher` | An automatic search engine across arbitrary data sources |
| Auditing | Referencing annotations and contracts such as `AuditorAware` | Populating created-by/modified-by without an integrated auditing mechanism |
| Mapping and metadata | Building tools or integrations on metadata abstractions | Complete mapping for an arbitrary datastore |
| Projection | Using supporting mechanisms to build a read layer | Automatically generating optimal queries for all data sources |

The common thread is that **describing a request or providing infrastructure is not equivalent to executing the request against a datastore**.

A library can use `Pageable` as a contract for reading from a remote service or self-managed data. The library's implementation must itself translate that request into operations understood by the data source.

## 3. When an Application Only Needs Commons Utility APIs

Suppose an application calls an external catalog service. That service accepts a page number, page size, and sort criteria. The development team wants to use Spring Data's pagination types in the integration layer.

The application can construct the request:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
    0,
    20,
    Sort.by("name").ascending()
);
```

This code sits inside an application method. It builds an object describing the request:

- The first page has index `0` following `PageRequest`'s convention.
- The page size is 20.
- The desired ordering is ascending by the `name` property.

No repository or database is called in this snippet. An adapter must map `name` to criteria accepted by the external service, convert page numbering if conventions differ, and send the actual request.

If the data source only supports cursors, do not promise jumping to an arbitrary page number just because the contract carries a page number. The contract should accurately reflect the source's real capabilities.

In this scenario, depending directly on Commons can be appropriate if the application already accepts those types. Adding the entire JPA starter just to use `PageRequest` pulls in a suite of capabilities that do not serve the stated need.

## 4. When an Application Uses a Specific Store Module

A JPA application typically has the following conceptual dependency relationship:

```mermaid
flowchart LR
    A["Application"] --> B["Spring Data JPA starter or module"]
    B --> C["Spring Data Commons"]
    B --> D["JPA data-access infrastructure"]
```

For MongoDB, the integration branch is replaced with the corresponding module and client. Commons usually arrives via transitive dependencies.

Two decisions must be distinguished:

- **Choosing the storage capability set:** use the module or starter matching the actual technology.
- **Declaring dependencies used by source code:** consider a direct dependency if the module actively uses Commons APIs.

A direct dependency can clarify the module's responsibilities and reduce implicit reliance on transitive structure. This is a build-organization choice, not a requirement for Commons-using code to compile when the transitive classpath already supplies it cleanly.

Declaring Commons directly should not include an arbitrary custom version that skews the managed Spring Data set. If the project already uses proper dependency management, let the version follow that set.

Under standard dependency resolution, having two paths to the same artifact does not mean downloading two JAR copies just because two edges exist in the graph. What matters is the final selected version and the actual classpath.

**Do not replace the JPA or MongoDB module with Commons just because both provide familiar interface names.** Commons does not replace repository factories, query implementations, mappings, and store integration from a specific module.

## 5. When a Library Exposes Commons Types in Its API

Suppose a shared library exposes a catalog-reading contract:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CatalogReader {

    Page<CatalogItem> search(
        CatalogFilter filter,
        Pageable pageable
    );
}
```

`CatalogItem` and `CatalogFilter` are types defined by the library. The other two types belong to Commons.

This design can make sense when the library intentionally integrates into the Spring Data ecosystem. However, it creates concrete consequences:

1. Consumers need Commons types on their compile classpath to work fully with the contract.
2. The Commons version becomes part of the library's compatibility requirements.
3. Even an application not using Spring Data must accept this dependency if it wants to use the API.
4. Changing the return type from `Page` to another type can be a breaking public API change.
5. The `Page` contract requires implementations to supply appropriate total-count information, not merely a list of results.

A dependency does not appear only via an `import` inside a method body. It can also be exposed through:

- A parent interface extended by a public interface.
- Generic bounds or element types inside return types.
- Annotations on the public API that integrators need to read.
- Published constructors and exception types.

For example, a public interface extending `CrudRepository` also exposes a dependency on Commons, even without redeclaring CRUD signatures.

## 6. When a Library Wants to Keep Its API Independent of Commons

If a library needs to serve diverse types of applications, it can define its own contract:

```java
public record CatalogPageRequest(
    int page,
    int size
) {
    public CatalogPageRequest {
        if (page < 0) {
            throw new IllegalArgumentException("Page must be non-negative");
        }

        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Page size must be between 1 and 100"
            );
        }
    }
}
```

```java
import java.util.List;

public record CatalogSlice<T>(
    List<T> items,
    boolean hasNext
) {
    public CatalogSlice {
        items = List.copyOf(items);
    }
}
```

```java
public interface CatalogReader {

    CatalogSlice<CatalogItem> search(
        CatalogFilter filter,
        CatalogPageRequest request
    );
}
```

These snippets illustrate a Java contract using records. The limit of 100 is a library choice in this example, not a Commons limitation. The result contract commits only to a list and whether a next slice exists, avoiding the assumption that the data source knows total counts.

A Spring Data adapter can convert `CatalogPageRequest` to `Pageable` and convert a `Slice` result back into `CatalogSlice`.

The library structure can be split by responsibility:

```text
catalog-core
  APIs and data types owned by the library

catalog-spring-data
  Adapters, mappings, and Spring Data Commons dependency

application
  Chooses the appropriate adapter and store module
```

This is an illustrative layout, not directories you need to create to study this lesson.

The benefit of splitting is that the core part does not force every user to pull in Commons. In return, the development team must maintain its own data types, mappings, and consistency validations.

There is no need to clone all of `Pageable`, `Sort`, and `Page` if the library is strictly meant to serve Spring Data applications. The level of independence should deliver clear value to consumers.

## 7. Maven Declarations: Regular Dependencies and Dependency Management

### 7.1. Direct Dependency in a Project with Managed Versions

If the Commons version is already provided by dependency management, the dependency entry can be:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-commons</artifactId>
</dependency>
```

Omitting `scope` means using Maven's default `compile` scope. The dependency is present at compile time and runtime, and is typically propagated to consumers according to Maven's transitive dependency rules.

The snippet above is not a standalone POM: if no dependency management provides the version, a valid version must be supplied according to the project's management approach.

### 7.2. Importing the BOM When a Project Actively Manages the Spring Data Set

A project not using another version-management mechanism can import the Spring Data BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`spring-data-bom.version` is a property the project must define with a chosen and compatibility-verified BOM version. This is not a version name pre-selected for you by the lesson.

Keep in mind:

- Importing the BOM manages versions; it does not automatically add Commons to the classpath.
- An actual dependency declaration is still required if the module uses Commons.
- The BOM version and the Commons artifact version do not necessarily share the same value string.
- Modules within the same Spring Data release set do not necessarily share identical artifact version numbers.

If the application already lets Spring Boot manage the version set, importing an additional BOM can introduce overlaps or overrides. Maintain one clear version-deciding mechanism instead of stitching snippets from multiple examples.

### 7.3. Do Not Confuse `optional` or `provided` with "Interface-Only API"

| Maven declaration | Relevant meaning | When to be cautious |
| --- | --- | --- |
| `compile` | Present at compile and runtime; propagated per transitive rules | Normal choice when a library truly requires Commons |
| `runtime` | Does not supply the dependency for compiling the module's own main code | Unsuitable if main code imports Commons types with no other provider |
| `provided` | Compiles against the dependency but expects the runtime environment to supply it | An arbitrary Java application or container does not automatically guarantee Commons |
| `optional=true` | Current module can still use the dependency, yet consumers do not receive it along that transitive path | Consumers must explicitly add the dependency if using integrations requiring Commons |
| `test` | Serves test code | Does not fulfill Commons usage in main code |

A library returning `Page<T>` is not automatically suited for `optional=true` just because `Page` is an interface. Consumers still need that class/interface to compile, link, or run related code paths.

## 8. Gradle Declarations: Distinguishing `api` and `implementation`

With Gradle `java-library`, choosing between `api` and `implementation` should be based on the public contract.

The following illustrative example assumes the Commons version is already managed via a platform or equivalent mechanism:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("org.springframework.data:spring-data-commons")
}
```

Using `api` is appropriate when Commons types appear in the public API—for instance, `CatalogReader` taking `Pageable` and returning `Page`. Consumers need visibility into the dependency to compile against that contract.

If Commons is used only inside an adapter while the public API uses the library's own types:

```kotlin
dependencies {
    implementation("org.springframework.data:spring-data-commons")
}
```

`implementation` avoids exposing the dependency as part of the consumer's compile API under the `java-library` model. It does not mean the dependency vanishes at runtime. The library's implementation can still need Commons when running.

If the project uses the Spring Data BOM via a platform, the configuration approach is:

```kotlin
val springDataBomVersion: String by project

dependencies {
    implementation(
        platform(
            "org.springframework.data:spring-data-bom:$springDataBomVersion"
        )
    )

    implementation("org.springframework.data:spring-data-commons")
}
```

The `springDataBomVersion` property must be supplied by the project. This example covers the case where Commons is an internal dependency; if Commons appears in the public API, adjust the API declaration and how version management is published for the library.

This lesson does not pick a specific version number. The Maven and Gradle snippets illustrate respective build tools, not a requirement to use both simultaneously.

### Why Is `compileOnly` Usually Insufficient?

`PageRequest` is a class that must be loaded when calls construct objects at execution time. Even when exposing only interfaces such as `Pageable`, consumers and related code paths may still require those classes.

Therefore, `compileOnly` makes sense only when an explicit environment contract guarantees the dependency is supplied where needed. Do not choose it merely to slim down the published dependency list.

## 9. Adding Commons Alone Is Not Enough for a Working Repository

Consider a library exposing:

```java
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {
}
```

The interface compiling cleanly proves only that the needed types exist on the compile classpath. It does not prove the application can inject and invoke the repository.

To have an executable repository, the application needs the appropriate pieces, typically including:

1. A datastore module, such as JPA or MongoDB.
2. Underlying data-access technology and connection configuration.
3. Valid mapping for `Customer` and its identifier.
4. Repository registration infrastructure for the right module and scan scope.
5. Additional configuration for enabled capabilities.

A library containing a repository interface must also specify what integrating applications need to do. Packages inside a dependency JAR are not automatically scanned as desired under every application setup.

If multiple repository modules are present, a generic interface with ambiguous mapping can cause difficulty determining the owning module. This is an integration concern, not solved by adding Commons a second time.

### Annotations Have Similar Limits

- `@CreatedDate` and `@LastModifiedDate` do not enable auditing automatically.
- `AuditorAware` does not automatically know the application's user identity.
- Commons metadata does not automatically map every Java type into every store.
- ID annotations used in Spring Data do not implicitly replace identifier annotations required by JPA.

When using an annotation or contract, know which component reads it and which component executes the intended behavior.

## 10. Managing Versions When Publishing a Library That Uses Commons

### 10.1. Identify the Compatibility Set

Do not evaluate the Commons version in isolation. The set to inspect may include:

- Minimum Java version.
- Relevant Spring Framework release line.
- Spring Data Commons.
- Specific Spring Data module if the library integrates with that module.
- Version set managed by Spring Boot, if consumers use Spring Boot.

Not every library depends on all components above. This checklist helps define what must be tested within the actual integration scope.

A library using only `Pageable` has a different dependency footprint than a library building repository factories or touching mapping metadata. The deeper the integration, the more cautious you must be regarding infrastructure changes.

### 10.2. Compile Version Is Not a Guarantee for Every Runtime

A library may compile against one version, while a consuming application selects another version through dependency management or conflict resolution.

Errors such as `NoClassDefFoundError`, `NoSuchMethodError`, or other linkage errors can appear when runtime lacks a class or lacks an API referenced by compiled bytecode. Do not conclude the root cause solely from the error name; inspect class loading paths and actual versions.

A library should document the Java baseline and integration range it has been tested against. Do not promise compatibility with every Commons version merely because you use a few stably named interfaces.

### 10.3. Do Not Arbitrarily Force Versions onto Applications

The consuming application is usually where the final dependency graph is decided. The BOM a library uses to build itself does not guarantee every application will share an identical runtime graph.

When publishing, ensure dependency metadata accurately reflects the library's needs. If Commons belongs to the API, consumers must receive proper dependency metadata. If it is only an optional integration, provide clean packaging and clear guidance so the rest remains usable under the promised contract.

Do not upgrade Commons individually to obtain a new API and assume the existing JPA or MongoDB module will remain compatible. Evaluate the managed version set and each component's requirements.

## 11. Pitfalls and How to Spot Them

| Choice | Why it goes wrong | How to reconsider |
| --- | --- | --- |
| Adding a store starter just to use `Sort` | Pulls in many components that do not serve the need | Check whether a direct Commons dependency suffices |
| Replacing a store starter with Commons to reduce dependencies | Loses repository execution integration | Keep the module matching the datastore |
| Using `implementation` while returning `Page` in a Gradle library's public API | Commons types still leak through the contract; consumers need compile visibility | Use `api` or change the contract to avoid exposing those types |
| Marking Commons `optional` just because only interfaces are used | Consumers may lack needed types | Publish the dependency according to actual usage requirements |
| Using `provided` because the app "runs in Spring" | Spring does not guarantee the environment supplies every module | Identify explicitly who provides the JAR and at which stage |
| Pinning a custom Commons version different from the BOM | Can break the compatible set | Review the version-management mechanism and resolved graph |
| Exposing `Page` when the source only knows whether more data exists | The contract promises more data than the implementation can provide | Use `Slice` or a suitable custom result type |
| Using QBE and expecting automatic data search | Criteria are described, yet no execution engine exists | Add the appropriate query module or implementation |
| Placing auditing annotations in a library and treating it as complete | Activation and lifecycle integration are missing | Specify the consuming application's configuration responsibilities |

## 12. Decision Workflow for a Direct Commons Dependency

Before adding the dependency, answer in order:

1. **Which APIs do I need?** Specify whether you need `Pageable`, repository contracts, auditing, or metadata infrastructure.
2. **Who executes the behavior?** If only creating descriptor objects, Commons may suffice; if CRUD on a datastore is needed, corresponding integration is required.
3. **Does the API appear in the public contract?** The answer determines what dependencies consumers need at compile time.
4. **Is the library intentionally targeting users outside Spring Data?** If yes, consider a custom contract or an adapter module.
5. **Who provides the dependency at runtime?** Do not rely on the assumption "having Spring means having Commons."
6. **Who manages the version?** Identify the active BOM, dependency management, or platform.
7. **Does published metadata accurately reflect the contract?** Distinguish API dependencies, implementation dependencies, and optional integrations.

When auditing a real project, inspect the final resolved dependencies and the metadata consumers receive. Initial declaration files express intent; they do not always reflect the full actual classpath.

## 13. Self-Check Scenarios

### Scenario A: Library Only Forwards Pagination Requests

A library makes HTTP calls to an external service, uses `PageRequest` internally, yet its public API accepts only the library's own `CatalogPageRequest`.

**Reasoned choice:** Commons can be an `implementation` dependency. There is no need to add the JPA module if there is no JPA requirement. The library must still map the external service's pagination conventions and requires Commons at runtime for the code path instantiating `PageRequest`.

### Scenario B: Library Exposes `Pageable` and `Page`

Consumers must implement an interface accepting `Pageable` and returning `Page<CatalogItem>`.

**Reasoned choice:** Commons is part of the API dependencies. With Gradle `java-library`, `api` is more appropriate than `implementation` for this dependency. With Maven, a regular `compile` dependency conveys that requirement transitively.

The library must define compatible versions and the semantics of total counts in `Page` results.

### Scenario C: Application Needs to Persist JPA Entities

The team adds only `spring-data-commons`, declares `CrudRepository`, and expects a bean ready for injection.

**What is missing:** the JPA integration module, JPA access technology, entity mapping, connection configuration, and proper repository registration. The Commons dependency does not supply these pieces itself.

### Scenario D: Application Already Has Versions Managed by Spring Boot

The team wants to declare Commons directly because source code uses `Slice`, yet plans to attach a version copied from another example.

**Reasoned choice:** declaring it directly can clarify the dependency, yet you should use the version provided by the active management set unless a tested override decision exists. There is no need to pick a new version independently just because the dependency becomes direct.

## 14. Key Takeaways

Spring Data Commons can be used directly in a library or application when its abstractions are needed. That scope covers constructing and passing shared contracts; persistence capabilities still require the corresponding store module or executing implementation.

Dependency decisions must weigh three facets simultaneously: **what the source code uses, what the public API promises, and what runtime supplies**. From there, choose the appropriate scope or configuration, manage versions within a compatible set, and publish accurate requirements to consumers.
