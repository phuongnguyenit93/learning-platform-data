# Packaging Shared Fragments Outside the Scan Package by Supported Version

## 1. Problem: the fragment is on the classpath, yet the repository is not composed

In Spring Data Commons, repositories can be built by combining interfaces and implementation pieces called **repository fragments**. This organization lets a single repository use store-provided CRUD or derived queries alongside application-defined custom behaviors.

When developing inside a single application, the fragment interface and implementation usually sit near the package containing the repository. When moving shared functionality into a JAR, however, the implementation may reside outside the repository configuration's implementation discovery scope.

Example:

```text
shared-search.jar
└── com.acme.shared.search
    ├── ExternalSearch
    ├── DefaultExternalSearch
    └── ExternalSearchGateway

shop-application
└── com.shop
    ├── ShopApplication
    ├── domain.Product
    └── persistence.ProductRepository
```

The application configures repositories only in `com.shop.persistence`. Adding `shared-search.jar` to the classpath does not automatically guarantee that `DefaultExternalSearch` becomes part of `ProductRepository`.

The goal of this lesson is to package the contract, implementation, and registration metadata so a fragment can be reused across multiple applications. The registration approach must match the actual Spring Data version running at runtime.

## 2. Distinguishing three discovery mechanisms

| Mechanism | What is located or registered | Significance for fragments |
| --- | --- | --- |
| Spring component scanning | Beans marked or declared in the application context | Helps create beans and resolve dependencies; do not treat this as proof the repository has composed the fragment |
| Per-module Spring Data repository scanning | Repository interfaces and implementation candidates per module rules | Determines which repositories are created and supports convention-based implementation discovery |
| Fragment registration via `META-INF/spring.factories` when supported by version | Maps a fragment interface to an implementation class | Allows a library to publish an implementation even when its package lies outside normal discovery scope |

These two facts are distinct:

1. The application context contains a `DefaultExternalSearch` bean.
2. The `ProductRepository` proxy has been composed with that implementation.

A successfully injected dependency does not prove the fragment method has been wired into the repository proxy. You must invoke that method through the repository itself to verify.

You also need to distinguish **a fragment dedicated to a group of repositories** from **a base repository class**. Fragments fit when repositories opt into a capability by extending the corresponding interface. Changing the base class alters the foundation of all repositories under that configuration and usually depends on the module, such as JPA or MongoDB.

## 3. Choosing a mechanism based on the actual version

### 3.1. Check Spring Data Commons, not just the Spring Boot label

Spring Boot usually manages Spring Data dependencies through a compatible bill of materials. However, an application may override individual dependencies or use a different release train.

Before applying out-of-package registration, determine:

- The actual resolved version of Spring Data Commons.
- The version of the repository-creating module, such as Spring Data JPA or Spring Data MongoDB.
- Whether the repository customization documentation for that exact version branch describes fragment registration via `META-INF/spring.factories`.
- Whether the application's dependency set aligns with the BOM or release train in use.

Do not cite documentation from the latest branch as proof that an application running an older version supports the same mechanism. Having `SpringFactoriesLoader` in Spring Framework is not enough either: the repository infrastructure of the version in use must actually consume this fragment mapping.

### 3.2. Selection matrix

| Version situation | Implementation approach |
| --- | --- |
| Confirmed support for fragment registration via `spring.factories` | Package the interface → implementation mapping inside the shared JAR |
| Supports convention-based fragments, but lacks out-of-package mapping | Create a thin bridge fragment inside the discovered application package |
| Support status not yet verified | Inspect resolved dependencies and run a minimal integration test before choosing |
| Commons and storage module versions are mismatched | Align dependencies first; do not fix by arbitrarily broadening package scans |

The `spring.factories` examples below target versions confirmed to support that mechanism. The bridge section provides an adaptation path for versions that support the fragment model without this registration route.

If the library is published for multiple application lines, explicitly state the verified Spring Data versions and maintain a corresponding sample application. Simply writing "supports Spring Boot" is insufficient to express compatibility requirements.

## 4. Designing a shared fragment

The following example adds search via an external indexing system. The fragment explicitly takes the result type so it does not have to rely on repository metadata APIs that may vary across versions.

### 4.1. Fragment interface

Illustrative file `ExternalSearch.java`:

```java
package com.acme.shared.search;

import java.util.List;

public interface ExternalSearch<T> {

    List<T> searchExternal(
            Class<T> resultType,
            String phrase,
            int maxResults);
}
```

This interface does not extend `Repository`. It describes a capability for repositories to opt into.

A fragment containing only business methods like this does not need `@NoRepositoryBean`. That annotation is useful when designing an intermediate interface in the Spring Data repository hierarchy to prevent creating a repository directly from that intermediate interface.

### 4.2. Contract connecting to the external system

Illustrative file `ExternalSearchGateway.java`:

```java
package com.acme.shared.search;

import java.util.List;

public interface ExternalSearchGateway {

    <T> List<T> search(
            Class<T> resultType,
            String phrase,
            int maxResults);
}
```

The gateway hides client details, access protocols, index names, and result mapping. The application supplies a bean implementing the gateway for the real system.

This is the boundary between shared behavior and concrete infrastructure. A fragment library should not assume every application has `EntityManager`, `MongoTemplate`, or the same transaction mechanism.

### 4.3. Implementation

Illustrative file `DefaultExternalSearch.java`:

```java
package com.acme.shared.search;

import java.util.List;
import java.util.Objects;

public class DefaultExternalSearch<T> implements ExternalSearch<T> {

    private final ExternalSearchGateway gateway;

    public DefaultExternalSearch(ExternalSearchGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    @Override
    public List<T> searchExternal(
            Class<T> resultType,
            String phrase,
            int maxResults) {

        Objects.requireNonNull(resultType, "resultType");

        if (phrase == null || phrase.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "phrase must not be blank");
        }

        if (maxResults < 1 || maxResults > 100) {
            throw new IllegalArgumentException(
                    "maxResults must be between 1 and 100");
        }

        return gateway.search(
                resultType,
                phrase.trim(),
                maxResults);
    }
}
```

The implementation uses constructor injection. In a supported mapping setup, Spring Data infrastructure locates the implementation and integrates bean creation with the Spring container; the `ExternalSearchGateway` dependency still must be provided by the application.

Do not add `@Component` hoping repositories will automatically pick up the fragment. The example chooses registration via JAR metadata and does not rely on stereotype scanning of the library package.

The class above does not store `Class<T>` in a field mutated on each call. This avoids tying repository-specific state to a shared instance. If adding a cache or stateful client, evaluate thread safety and bean lifecycle carefully.

## 5. Registering the implementation from a JAR outside the scan package

### 5.1. Registration resource contents

In the library project, create the resource:

```text
src/main/resources/META-INF/spring.factories
```

Contents:

```properties
com.acme.shared.search.ExternalSearch=com.acme.shared.search.DefaultExternalSearch
```

In this fragment registration mechanism:

- **Key** is the fully qualified name, including package, of the fragment interface.
- **Value** is the fully qualified name, including package, of the implementation class.
- Do not include generic type parameters such as `<T>` in the key or value.
- Do not set the key to individual application repository names.
- Resource path and filename must be exact, including uppercase in `META-INF`.

The mapping binds to the shared contract, so the library does not need advance knowledge of `ProductRepository`, `CustomerRepository`, or consumer application packages.

### 5.2. Packaged artifact layout

The resulting JAR should have an equivalent structure:

```text
shared-search.jar
├── META-INF/
│   └── spring.factories
└── com/acme/shared/search/
    ├── ExternalSearch.class
    ├── DefaultExternalSearch.class
    └── ExternalSearchGateway.class
```

If using a shaded JAR or merging multiple libraries, verify the packaging step preserves and merges `spring.factories` resources properly. Two libraries containing a resource at the same path may be handled by packaging tools in a way that drops part of the registrations.

When multiple JARs advertise implementations for the same fragment interface, do not rely on classpath order to select behavior. Clarify the implementation selection policy, split contracts, or use an explicitly configured bridge.

### 5.3. Distinct from auto-configuration registration

Do not replace the mapping above with:

```properties
org.springframework.boot.autoconfigure.EnableAutoConfiguration=...
```

That is a different kind of registration; it does not mean "compose this implementation into this fragment interface."

Similarly, Spring Boot's `AutoConfiguration.imports` resource for auto-configuration does not directly replace fragment mapping. A library may need both mechanisms for two separate purposes:

- Fragment metadata helps the repository infrastructure locate the implementation.
- Auto-configuration or application configuration can provide the gateway, client, and supporting beans.

Auto-configuration syntax and requirements must be chosen according to the corresponding Spring Boot version, independently of confirming fragment support.

## 6. Using the fragment in an application

This section illustrates integration with Spring Data JPA. JPA is simply the repository-creating module in the example; the composition mechanism is shared via Spring Data Commons.

### 6.1. Configuring the repository package

```java
package com.shop;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(basePackages = "com.shop.persistence")
public class JpaRepositoryConfiguration {
}
```

The application also needs normal JPA configuration, including entities, datasource, and an appropriate transaction manager. The example does not show full JPA bootstrap.

In a Spring Boot application that already auto-configures the right repository package, manual configuration is usually unnecessary just to use a fragment. The declaration above makes package boundaries clear in the lesson.

### 6.2. Repository opting into the fragment

Assume `Product` is a valid JPA entity with a `Long` key:

```java
package com.shop.persistence;

import com.acme.shared.search.ExternalSearch;
import com.shop.domain.Product;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long>,
                ExternalSearch<Product> {
}
```

The decisive point is that `ProductRepository` extends `ExternalSearch<Product>`.

Merely adding the dependency containing the fragment without extending the interface does not give the repository that search contract.

### 6.3. Supplying the implementation's dependency

The snippet below is a stub gateway for test configuration, not a production search client:

```java
package com.shop;

import com.acme.shared.search.ExternalSearchGateway;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Collections;
import java.util.List;

@Configuration
public class SearchStubConfiguration {

    @Bean
    public ExternalSearchGateway externalSearchGateway() {
        return new ExternalSearchGateway() {
            @Override
            public <T> List<T> search(
                    Class<T> resultType,
                    String phrase,
                    int maxResults) {
                return Collections.emptyList();
            }
        };
    }
}
```

In production deployment, replace the stub gateway with an adapter calling the indexing system. If there are multiple gateway beans, design explicit selection via appropriate configuration rather than expecting the framework to guess which client belongs to the fragment.

### 6.4. Calling through the repository

```java
List<Product> matches = productRepository.searchExternal(
        Product.class,
        "spring data",
        20);
```

Expected execution flow:

```text
ProductRepository proxy
    → ExternalSearch fragment
    → DefaultExternalSearch
    → ExternalSearchGateway bean
    → search system or stub gateway
```

Other CRUD methods and derived queries continue to be handled by the corresponding parts of the repository. You do not need to create `ProductRepositoryImpl` just to forward a method that already lives in a properly registered fragment.

## 7. Bridge approach for versions without mapping support

If the version in use supports convention-based repository fragments but does not yet support out-of-package implementation registration via `spring.factories`, you can keep the shared library and create a bridge inside the application package.

### 7.1. Application bridge interface

```java
package com.shop.persistence;

import com.acme.shared.search.ExternalSearch;
import com.shop.domain.Product;

public interface ProductSearchFragment extends ExternalSearch<Product> {
}
```

### 7.2. Bridge implementation inside the discovery scope

```java
package com.shop.persistence;

import com.acme.shared.search.DefaultExternalSearch;
import com.acme.shared.search.ExternalSearchGateway;
import com.shop.domain.Product;

public class ProductSearchFragmentImpl
        extends DefaultExternalSearch<Product>
        implements ProductSearchFragment {

    public ProductSearchFragmentImpl(ExternalSearchGateway gateway) {
        super(gateway);
    }
}
```

The bridge does not duplicate search handling. It extends the library's implementation and provides a class in a location that the application's repository configuration can discover by convention.

The name `ProductSearchFragmentImpl` combines the fragment interface name `ProductSearchFragment` with the default `Impl` postfix. If the application configures a different postfix, the implementation name must follow that configuration.

### 7.3. Repository extending the bridge

```java
package com.shop.persistence;

import com.shop.domain.Product;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long>,
                ProductSearchFragment {
}
```

This is an alternative configuration to directly extending `ExternalSearch<Product>` in the earlier section. Choose one clear composition path for the application and avoid registering multiple competing implementations for the same contract at the same time.

The bridge is also helpful when an application needs to customize the constructor or choose a specific gateway. In return, each application maintains a small adapter class.

Do not fall back to the repository-wide implementation naming convention if your version already supports per-fragment composition and a bridge solves the requirement.

## 8. Keeping boundaries between Commons and individual data stores

Putting code into a shared JAR does not automatically make behavior compatible with every data store.

| Aspect | Shareable at contract level | What to verify per data store |
| --- | --- | --- |
| Fragment interface and argument validation | Yes | Whether method names conflict with other fragments |
| External search client via gateway | Possibly | Domain type mapping, indexing, access permissions, and execution model |
| `EntityManager`, JPQL, JPA Criteria | Not a store-neutral Commons abstraction | Applies only to corresponding JPA applications |
| `MongoTemplate` or MongoDB-specific queries | Not a store-neutral Commons abstraction | Applies only to corresponding MongoDB configurations |
| Transactions and index synchronization | Not automatically provided by composition | Transaction manager, index update timing, and error handling |
| Reactive APIs | Requires its own compatible contract and implementation | Client must support reactive execution; avoid blocking calls on unsuitable threads |

For example, `ExternalSearch<T>` returning `List<T>` is a synchronous API. Do not compose it into a reactive repository and assume the call has become non-blocking.

Likewise, an external search fragment does not automatically turn results into entities managed by a JPA persistence context. If that behavior is needed, the adapter or application layer must define how entities are reloaded and account for the extra query cost.

### Pagination and sorting require a dedicated contract

Adding `Pageable` or returning `Page<T>` does not automatically make an external search engine support offsets, sorting, or total counts.

If extending the fragment to support these abstractions, specify clearly:

- Whether the backend supports offset pagination, cursors, or search-after.
- Which sort properties are valid and how they map to index field names.
- Whether total hit counts are exact, approximate, or unavailable.
- Whether ordering remains stable across pages when data changes.

`Slice<T>` can be used when you only need to know whether a next page exists and the backend can satisfy that contract. Do not fabricate a `Page<T>` with fake totals just to match a return type.

## 9. Metadata and generic scope

The name `ExternalSearch<Product>` lets the compiler type-check call sites. However, a Java instance of `DefaultExternalSearch<T>` does not automatically possess `Product.class` merely from the `T` symbol.

That is why the example passes `Class<T>` explicitly:

```java
productRepository.searchExternal(Product.class, "spring", 10);
```

An alternative design can obtain the domain type from repository metadata during method execution. When choosing that design, verify the metadata API of your exact version, prerequisites for enabling metadata delivery, and the lifecycle of the invocation context. Do not assume metadata is always available merely because the fragment is registered.

Pitfalls to avoid:

- Deriving the domain type by parsing the repository name.
- Storing the domain type of the most recent call in a static variable.
- Sharing "current repository" state across threads.
- Treating an interface's generic type as an automatic runtime index-routing mechanism.

If you need mappings like `Product.class → products-v2`, place the mapping inside the gateway or an explicit configuration component. Do not implicitly derive collection, table, or index names when each storage system follows different rules.

## 10. Minimum verification when integrating the library

The goal of verification is to prove the real repository invokes the right implementation from a JAR outside the scan package.

A useful integration scenario includes:

1. Booting the application context with the actual dependency set used by the application.
2. Scanning repositories only within the application package.
3. Loading the library containing `ExternalSearch`, its implementation, and registration resources.
4. Providing a fake gateway that records the arguments received.
5. Retrieving `ProductRepository` from the context and calling `searchExternal`.
6. Verifying the gateway received `Product.class`, the trimmed phrase, and the result limit.
7. Exercising a basic CRUD operation to detect unintended side effects on repository configuration.

Do not test solely with `new DefaultExternalSearch<>(gateway)`. That verifies implementation logic, but does not test JAR resources, discovery mechanisms, or proxy composition.

For libraries supporting multiple Spring Data release lines, run the corresponding scenario against every advertised version set. Also test the packaged artifact, because running tests directly against source classes can hide missing resources when building the JAR.

If the application uses AOT or native images, add verification for that packaging format according to the capabilities of your version. Do not extrapolate from a normal JVM run to conclude every distribution format works.

## 11. Diagnosing common errors

| Symptom | Cause to inspect | How to resolve |
| --- | --- | --- |
| Repository initialization fails; framework tries to parse fragment method as a query | Fragment implementation was not composed; query creation error is just one possible symptom | Check extended interface, mapping, version support, and discovery scope |
| Fragment interface is on classpath, yet method does not work | JAR has the API but lacks the implementation or registration resource | Inspect actual packaged artifact contents |
| Mapping is valid, yet older version ignores it | Repository infrastructure does not support this registration route | Use an appropriate bridge or upgrade dependencies after verifying compatibility |
| Fails to create implementation due to missing dependency | Missing `ExternalSearchGateway` bean | Provide the gateway in the application context |
| Multiple gateway beans exist | Constructor injection lacks a unique choice | Clarify bean selection configuration for the implementation |
| Works in IDE but fails with deployed JAR | Resource dropped or overwritten during packaging | Inspect final JAR and how `spring.factories` files are merged |
| Calls enter an unintended implementation | Duplicate contract registration or multiple discovery paths coexisting | Choose one clear composition config and verify with real calls |
| CRUD works, yet fragment method fails | Base repository was created while the fragment has its own issue | Inspect fragment composition and dependencies separately |
| Works on JPA, fails when switched to another data store | Implementation has JPA-specific dependencies | Split adapters per store or constrain the library's supported scope |

Adding a broad `@ComponentScan` over all of `com.acme` may make certain beans appear, yet it can also pull in unwanted configurations. When investigating errors, identify whether a dependency bean is missing or a fragment mapping is missing, and fix that exact point.

## 12. Practice exercise

### Requirements

Extract external search functionality into a `shared-search` library and use it in two repositories: `ProductRepository` and `CustomerRepository`.

The library contains:

- `ExternalSearch<T>`.
- `ExternalSearchGateway`.
- `DefaultExternalSearch<T>`.
- Registration resources for supported versions.

The application contains:

- Two domain types and two corresponding repositories.
- A stub gateway to observe calls.
- Repository configuration pointing only to the application package.

### Steps

1. Determine the actual Spring Data version set and select the registration route.
2. If using mapping, have both repositories extend `ExternalSearch` with their respective domain types.
3. Call search through each repository and record the domain type received by the gateway.
4. Test a whitespace string and a limit of `0`; verify input validation fails before the gateway is invoked.
5. In a test variant, omit the registration resource from the artifact and observe the composition failure.
6. On version lines requiring a bridge, create the bridge interface and implementation inside the application package while keeping shared logic intact.
7. Inspect the final artifact to confirm all required classes and resources are present.

### Completion criteria

- Repositories invoke search behavior through the proxy.
- The shared implementation does not need to live in the application's repository package.
- The registration approach matches the verified version set.
- Repositories pass the right domain type and use no shared mutable state to remember the current repository.
- The library clearly documents required dependencies, the gateway to provide, and supported data store scope.
- Existing CRUD, derived queries, projections, or repository auditing behaviors are not implicitly replaced by the new fragment.

A fragment outside the scan package is an intentional extension mechanism: the contract is selected via interface, the implementation is located via an appropriate registration route, and dependencies are resolved inside the Spring container. A shared library is complete only when all three pieces are packaged together and verified against the target version set.