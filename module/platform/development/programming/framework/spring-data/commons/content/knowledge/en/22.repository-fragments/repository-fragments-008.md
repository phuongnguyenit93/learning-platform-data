# Manual Implementation Wiring and Handling Ambiguous Bean Names

## 1. Context: one fragment, multiple ways to provide an implementation

In the **Repository fragments** chapter of **SPRING_DATA_COMMONS**, a fragment is a contract with an implementation composed into a repository. This mechanism lets you add behaviors that abstractions like `CrudRepository`, derived queries, pagination, or projections cannot express directly.

This lesson focuses on two tasks:

- Manually declaring the implementation bean when you need control over how the fragment is instantiated and which dependencies it receives.
- Identifying which implementation is used when multiple classes share the same name or multiple beans relate to the same contract.

The running example is a product repository with an added text-search operation. Fragment composition belongs to Spring Data's common mechanism. Actual search execution, entity/document mapping, identifier types, and transaction capabilities depend on the storage module in use. You cannot infer that a datastore supports full-text search merely because a repository has a fragment named `ProductSearch`.

After this lesson, you should be able to distinguish three questions: which class is discovered as the implementation, which bean supplies that implementation, and which dependencies are passed into that bean.

## 2. Basic contracts and naming conventions

### 2.1. The repository extends the fragment interface

Assume the application already has a `Product` domain type mapped according to the application's datastore:

```java
package com.example.catalog.repository;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>, ProductSearch {
}
```

The fragment interface only describes the added behavior:

```java
package com.example.catalog.repository;

import java.util.List;

public interface ProductSearch {

    List<ProductSummary> findByText(String text, int limit);
}
```

The search result is a simple DTO:

```java
package com.example.catalog.repository;

public record ProductSummary(Long id, String name) {
}
```

`ProductSummary` in this example is a return type constructed by fragment code or received from an adapter. Declaring this record does not automatically activate the derived-query projection mechanism.

### 2.2. The default postfix is `Impl`

Under default configuration, Spring Data looks for an implementation whose class name is formed from the fragment interface name plus the `Impl` postfix:

| Component | Name in the example | Meaning |
|---|---|---|
| Application repository | `ProductRepository` | Interface used by services |
| Fragment interface | `ProductSearch` | Extension contract |
| Conventional implementation class | `ProductSearchImpl` | Candidate searched for by implementation discovery |
| Conventional default bean name | `productSearchImpl` | Name used to match and reference the implementation |
| Repository bean | `productRepository` | Repository proxy created by Spring Data |

The bean name in the example follows Spring's standard lower-camel-case naming. For class names starting with multiple uppercase letters, do not guess the conversion; use an explicitly declared bean name to avoid confusion.

The examples place the implementation class inside the package tree configured for repository discovery. Putting a properly named class outside the discovery scope does not guarantee it will be composed into the repository.

The name `productSearchImpl` is tied to the **`ProductSearch` fragment**. Do not change it to `productRepositoryImpl` just because the final repository is `ProductRepository`. Naming an implementation directly after the repository is the legacy custom implementation model; do not mix it into a design built on independent fragments.

### 2.3. Two relationships to keep distinct

```text
ProductRepository
  extends CrudRepository<Product, Long>, ProductSearch
                                          |
                                          | compose implementation
                                          v
                               bean productSearchImpl
                                          |
                                          | inject dependency
                                          v
                             bean catalogStoreSearch
```

Selecting `productSearchImpl` is the fragment composition problem. Selecting `catalogStoreSearch` to pass into the constructor is the dependency injection problem. Both problems can surface during the same application startup, yet they are governed by different rules.

## 3. An implementation that can be wired automatically

We place datastore-specific operations behind an application-defined contract:

```java
package com.example.catalog.search;

import com.example.catalog.repository.ProductSummary;
import java.util.List;

public interface CatalogSearchOperations {

    List<ProductSummary> searchByText(String text, int limit);
}
```

`CatalogSearchOperations` is not a built-in Spring Data Commons API. The application must provide a real adapter, such as using the storage module's query tools or a search client. The adapter must clearly define text matching, result limits, and result ordering.

An implementation version with a single dependency can use constructor injection:

```java
package com.example.catalog.repository.fragment;

import com.example.catalog.repository.ProductSearch;
import com.example.catalog.repository.ProductSummary;
import com.example.catalog.search.CatalogSearchOperations;
import java.util.List;

public class ProductSearchImpl implements ProductSearch {

    private final CatalogSearchOperations operations;

    public ProductSearchImpl(CatalogSearchOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<ProductSummary> findByText(String text, int limit) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text must not be blank");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }
        return operations.searchByText(text.strip(), limit);
    }
}
```

The class sits under `com.example.catalog.repository`, matching the repository package under consideration. When discovered and registered by the repository implementation mechanism, it is a container-managed bean and can receive dependencies via constructor injection. A single constructor does not need `@Autowired`.

Adding `@Component` is not required just for Spring Data to recognize a conventionally named implementation within the discovery scope. Letting the container component-scan and having Spring Data discover custom implementations are related, but they are not the exact same operation.

This automatic setup is usually sufficient when dependencies are already beans and dependency selection is unambiguous. Manual bean declaration becomes useful when the application needs to pass extra parameters, select a specific adapter, or control object creation.

## 4. Manual wiring using a properly named bean

### 4.1. Adjusting the implementation to accept configuration

Suppose the search limit needs to be passed when creating the object. In this variant, replace the implementation class from the previous section with the following; do not keep two definitions with the same fully qualified class name at the same time:

```java
package com.example.catalog.repository.fragment;

import com.example.catalog.repository.ProductSearch;
import com.example.catalog.repository.ProductSummary;
import com.example.catalog.search.CatalogSearchOperations;
import java.util.List;
import java.util.Objects;

public class ProductSearchImpl implements ProductSearch {

    private final CatalogSearchOperations operations;
    private final int maxLimit;

    public ProductSearchImpl(
            CatalogSearchOperations operations,
            int maxLimit) {
        if (maxLimit < 1) {
            throw new IllegalArgumentException("maxLimit must be positive");
        }
        this.operations = Objects.requireNonNull(operations);
        this.maxLimit = maxLimit;
    }

    @Override
    public List<ProductSummary> findByText(String text, int limit) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text must not be blank");
        }
        if (limit < 1 || limit > maxLimit) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and " + maxLimit);
        }
        return operations.searchByText(text.strip(), limit);
    }
}
```

`maxLimit` is an object configuration parameter. Do not expect the container to automatically know which integer to inject if you have not declared how to supply that value.

### 4.2. Registering the `productSearchImpl` bean

```java
package com.example.catalog.config;

import com.example.catalog.repository.fragment.ProductSearchImpl;
import com.example.catalog.search.CatalogSearchOperations;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogFragmentConfiguration {

    @Bean(name = "productSearchImpl")
    public ProductSearchImpl productSearchImpl(
            @Qualifier("catalogStoreSearch")
            CatalogSearchOperations operations) {
        return new ProductSearchImpl(operations, 100);
    }
}
```

In this configuration:

1. The application has a `CatalogSearchOperations` bean named `catalogStoreSearch`, already registered by the storage adapter.
2. The configuration is loaded into the application context.
3. The `ProductSearchImpl` class still lies within repository implementation discovery scope.
4. The bean name `productSearchImpl` matches the convention for the `ProductSearch` fragment.
5. Spring Data infrastructure references the pre-declared bean by that name instead of creating a separate corresponding implementation itself.

The example section does not implement `catalogStoreSearch`, because that adapter requires code and configuration for a real datastore. When applying this, you must supply that bean; simply copying the configuration above will not produce an application capable of querying data.

Here `@Qualifier("catalogStoreSearch")` selects the dependency passed into the factory method. Meanwhile `@Bean(name = "productSearchImpl")` specifies the implementation bean name for fragment composition. The two annotations solve two distinct tasks.

Calling `new ProductSearchImpl(...)` inside a `@Bean` method is a valid way to create a bean: the returned object is container-managed. If a service calls `new` itself and uses the object outside the container, that object does not automatically become the repository's fragment.

### 4.3. What manual wiring does not do on its own

Declaring a `@Bean` does not replace the conditions for repository composition:

- The repository still needs to extend the `ProductSearch` interface.
- The implementation must fulfill that contract properly.
- Repository and implementation discovery configuration must match.
- The storage module and domain mapping must be fully configured.

The right bean name is part of configuration, not a generic mechanism to register any arbitrary fragment solely by name. This lesson keeps the implementation class following convention and within discovery scope; do not rely on assuming that placing an arbitrary bean named `productSearchImpl` is enough for the infrastructure to locate the fragment.

Annotations that enable repositories belong to specific storage modules. For example, `@EnableJpaRepositories` belongs to Spring Data JPA, while `@EnableMongoRepositories` belongs to Spring Data MongoDB. There is no universal `@EnableJpaRepositories` annotation across all store types in Commons.

### 4.4. The `@Bean` method name matters

If `name` is omitted, the default bean name is the method name:

```java
@Bean
public ProductSearchImpl productSearchImpl(
        @Qualifier("catalogStoreSearch")
        CatalogSearchOperations operations) {
    return new ProductSearchImpl(operations, 100);
}
```

The bean is still named `productSearchImpl`. Conversely, the following method creates a bean named `customSearch`:

```java
@Bean
public ProductSearchImpl customSearch(
        @Qualifier("catalogStoreSearch")
        CatalogSearchOperations operations) {
    return new ProductSearchImpl(operations, 100);
}
```

The `customSearch` bean is not automatically used in place of the conventional implementation just because it also implements `ProductSearch`. Depending on discovery configuration, the infrastructure may register another implementation under the expected name; instantiating that other implementation may also fail because an unsupplied constructor parameter is missing.

If you want a different method name, keep the bean name explicit:

```java
@Bean(name = "productSearchImpl")
public ProductSearchImpl createConfiguredSearchFragment(
        @Qualifier("catalogStoreSearch")
        CatalogSearchOperations operations) {
    return new ProductSearchImpl(operations, 100);
}
```

The methods above are mutually exclusive alternatives. Keep only one bean definition named `productSearchImpl` in the running configuration.

## 5. Ambiguity when multiple packages contain the same implementation class name

### 5.1. A common scenario

A system experiments with two search strategies:

```text
com.example.catalog.repository.impl.local.ProductSearchImpl
com.example.catalog.repository.impl.remote.ProductSearchImpl
```

Both classes implement `ProductSearch`, both have the simple name `ProductSearchImpl`, and both lie within the scope reachable by discovery.

To Java these are two distinct classes because their fully qualified class names differ. Yet differing packages are not enough to determine which class should be composed into the fragment. There is no contract stating that Spring Data prefers the alphabetically earlier package, the file compiled first, or the implementation written earlier.

If both resolve to the bean name `productSearchImpl`, the system lacks a unique choice. Depending on registration phase and scanning setup, the application may fail with an ambiguous implementation discovery error or a bean name conflict from component scanning.

### 5.2. Spring Data matches bean names

To illustrate the rule, examine the following two abbreviated declarations. Constructors and execution methods are omitted; this is a declaration sketch, not two complete Java classes:

```java
// File in package impl.local
package com.example.catalog.repository.impl.local;

public class ProductSearchImpl implements ProductSearch {
    // Constructor and findByText(...).
}
```

```java
// File in package impl.remote
package com.example.catalog.repository.impl.remote;

import org.springframework.stereotype.Component;

@Component("remoteProductSearchImpl")
public class ProductSearchImpl implements ProductSearch {
    // Constructor and findByText(...).
}
```

Under the default convention, the expected name for the `ProductSearch` fragment is `productSearchImpl`:

| Candidate | Bean name by declaration/convention | Matches expected name? |
|---|---|---|
| Class in `impl.local` | `productSearchImpl` | Yes |
| Class in `impl.remote` | `remoteProductSearchImpl` | No |

When both candidates are discovered, the bean name identifies the local implementation. Having both implement `ProductSearch` does not cause both to be composed together to handle one method.

Adding `remote` in `remoteProductSearchImpl` does not grant any special priority. It is simply a name different from the conventional name being matched.

### 5.3. Selecting the remote implementation with an explicit name

If you want remote to be the composed implementation, one configuration option is reserving the conventional name for remote and renaming local:

```java
// Abbreviated declaration in package impl.local
@Component("localProductSearchImpl")
public class ProductSearchImpl implements ProductSearch {
    // Constructor and findByText(...).
}
```

```java
// Abbreviated declaration in package impl.remote
@Component("productSearchImpl")
public class ProductSearchImpl implements ProductSearch {
    // Constructor and findByText(...).
}
```

Then the remote candidate has the matching name `productSearchImpl`. The classes still need imports for `ProductSearch` and `Component` and complete constructors/methods in real code.

This approach uses component names to distinguish candidates. It is an alternative configuration to the manual `@Bean` example; do not stack a second `@Bean("productSearchImpl")` into the same context.

If one strategy does not need to exist in the running application, narrowing the discovery package or separating configurations by profile is usually easier to operate than keeping multiple candidates and disambiguating by name.

### 5.4. Avoid relying on bean overriding

Enabling bean definition overriding can cause a later definition to replace an earlier one. This does not express a clear business choice and can mask configuration errors.

Produce a deterministic outcome: either only one valid implementation exists in that scope, or only one candidate matches the expected name. If using profiles, ensure the active profile set cannot allow two definitions named `productSearchImpl` to coexist.

## 6. `@Primary` and `@Qualifier`: use at the right layer

### 6.1. `@Primary` does not replace the fragment selection contract

`@Primary` assists bean selection when the container resolves a dependency by type. Fragment implementation lookup relies on discovery conventions and bean name matching; do not use `@Primary` as a fix for two classes both matching the implementation name.

For instance, marking one of two `ProductSearchImpl` classes as primary does not explain to the repository infrastructure why it should pick that class during fragment lookup. Fix the bean name or candidate scope instead.

### 6.2. `@Qualifier` on a factory method selects dependencies

Suppose the context has two adapters:

```text
catalogStoreSearch  -> CatalogSearchOperations
catalogIndexSearch  -> CatalogSearchOperations
```

The parameter below can be ambiguous because both beans satisfy the type:

```java
@Bean(name = "productSearchImpl")
public ProductSearchImpl productSearchImpl(
        CatalogSearchOperations operations) {
    return new ProductSearchImpl(operations, 100);
}
```

Putting a qualifier on the parameter resolves the exact selection point:

```java
@Bean(name = "productSearchImpl")
public ProductSearchImpl productSearchImpl(
        @Qualifier("catalogIndexSearch")
        CatalogSearchOperations operations) {
    return new ProductSearchImpl(operations, 100);
}
```

The fragment name remains `productSearchImpl`; only the internal adapter changes to `catalogIndexSearch`. If one adapter is the application-wide default, `@Primary` can fit at this dependency layer, though you should evaluate its impact on other injection points.

Putting `@Qualifier` on a service receiving `ProductRepository` does not change how the fragment inside the repository was composed at startup. The service selects a repository bean; it does not reconfigure that bean's composition.

### 6.3. Quick diagnostic table

| Symptom | Question to check | How to handle |
|---|---|---|
| Two `ProductSearchImpl` classes exist in two packages | How many candidates sit within discovery scope? | Narrow scope or make bean names clearly distinct |
| Two definitions share the name `productSearchImpl` | Is the name declared via component, `@Bean`, or both? | Keep one intentional definition |
| Cannot select `CatalogSearchOperations` | Does constructor/factory method see multiple beans of the same type? | Use qualifier or primary appropriately for the dependency |
| Bean `customSearch` exists but repository ignores it | Does the bean name match the fragment convention? | Declare `productSearchImpl` and maintain valid discovery conditions |
| Framework tries to derive `findByText` as a query | Was the fragment recognized and composed? | Check extended interface, class name, postfix, and package first |
| Repository does not appear in context | Is the datastore's repository infrastructure enabled? | Check storage module configuration and repository scope |

Do not draw conclusions from a single exception name. A repository creation error may wrap a fragment creation error, which in turn wraps an adapter creation error. Trace the root cause down to the specific failing bean or constructor.

## 7. When changing the implementation postfix

The default `Impl` postfix can be changed via the specific module's repository configuration. An example specific to an application using Spring Data JPA:

```java
package com.example.catalog.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackages = "com.example.catalog.repository",
        repositoryImplementationPostfix = "Custom")
public class CatalogJpaRepositoryConfiguration {
}
```

After this change, the corresponding names for fragments within this configuration scope are:

| Component | Default | When postfix is `Custom` |
|---|---|---|
| Fragment interface | `ProductSearch` | `ProductSearch` |
| Conventional class | `ProductSearchImpl` | `ProductSearchCustom` |
| Conventional bean name | `productSearchImpl` | `productSearchCustom` |

`ProductSearchCustom` must actually implement `ProductSearch`. If wiring manually, update the bean name accordingly and return the new implementation. Changing only the configuration annotation while keeping old names makes the conventions inconsistent.

The `@EnableJpaRepositories` example requires the JPA module; do not copy it into a MongoDB or other module application merely to use the postfix attribute. Apply the equivalent configuration provided by the module in use.

Changing the postfix can affect other fragments within the same configuration scope. When you only need to pick a different dependency, adjusting a factory method is usually narrower and clearer than changing the convention across a whole group of repositories.

## 8. Functional limits and implementation lifecycle

### 8.1. A fragment does not automatically gain every base repository behavior

Composing `ProductSearch` into `ProductRepository` does not turn `findByText` into a derived query, nor does it automatically supply pagination, auditing, or transactions for the search algorithm.

- If adding `Pageable`, the implementation must apply limits, offsets, and sorting according to backend capabilities; if returning `Page`, you must define how totals are computed appropriately.
- If projections are needed, you must determine how the fragment creates or maps results.
- If the fragment writes data using a separate client, check whether that write path passes through the module's auditing mechanism.
- If transactions are needed, configure a transaction manager, transaction boundaries, and proxy mechanics matching the storage module. Do not assume custom methods automatically inherit all transaction settings of built-in CRUD methods.

For this example, the operation only accepts `limit`; it is not yet a pagination API and does not return a total record count.

### 8.2. Beans are typically shared across multiple calls

Under the default scope, the implementation is a singleton. One fragment interface may be used by multiple repositories, so the implementation should not store transient per-request state in fields:

```java
// Do not use this field to store the parameter of the current call.
private String currentText;
```

Keep search parameters in local variables and ensure dependencies are safe to use when multiple threads call concurrently. The two fields `operations` and `maxLimit` in the example are stable dependencies/configuration; they do not store per-request progress.

### 8.3. Bean names are not business roles

The name `productSearchImpl` is a composition configuration detail. Regular services should inject `ProductRepository` and call through the repository contract, rather than depending directly on the implementation bean name.

Looking up an implementation by name is useful when inspecting configuration or writing integration tests. If a service repeatedly needs to choose between fragment implementations by name, reconsider the design: per-request strategy selection usually fits a dedicated orchestrating abstraction better than changing the composition of a singleton repository.

## 9. Checklist when the application picks the wrong implementation

### Step 1: write down the expected names explicitly

For the default example:

```text
fragment interface : ProductSearch
implementation     : ProductSearchImpl
bean name          : productSearchImpl
```

Read the active repository configuration to verify the postfix, rather than guessing from class names in source.

### Step 2: verify contract and discovery scope

Confirm `ProductRepository` extends `ProductSearch`, the implementation implements that exact interface, and it sits in the right scope. If multiple repository configurations exist, determine which configuration manages this repository.

In applications with multiple Spring Data modules, keeping repository package boundaries clear also prevents confusing which storage module is responsible for creating the proxy.

### Step 3: list the declared names for each candidate

For every matching class, inspect names from `@Component`, names from `@Bean`, aliases if any, and the configuration/profile creating the bean. Specifically watch for cases where one class is both registered by component scanning and instantiated again by a factory method.

Do not resolve this by adding yet another bean with the same name. First determine which existing definition is the intended one.

### Step 4: check the selected bean's dependencies

Once the fragment name is right, check whether the constructor or factory method has any ambiguous or missing dependencies. Having two `CatalogSearchOperations` beans is a different error from having two `ProductSearchImpl` candidates.

If adjusting qualifiers, place them at the exact injection point experiencing ambiguity, such as the `operations` parameter of the `@Bean` method.

### Step 5: confirm both configuration and behavior

In an integration test with a context, you can check that the expected bean exists:

```java
ProductSearch fragment = context.getBean(
        "productSearchImpl", ProductSearch.class);
```

The snippet above only confirms a bean with the right name and contract exists. It does not prove the repository proxy is calling that bean.

You must also invoke through the repository:

```java
ProductRepository repository = context.getBean(ProductRepository.class);

var result = repository.findByText("spring", 5);
```

In tests, use a fake or spy adapter to record calls and return deterministic results. Verify the call through the repository reaches the right adapter, receives `"spring"` and limit `5`, and returns the expected result. If there are local/remote strategies, each adapter should have its own distinguishing test signal.

When looking up beans by the `ProductSearch` type, note that the repository proxy can satisfy that type as well because `ProductRepository` extends the fragment. A bean lookup by type does not automatically return only the raw implementation; inspect by name and verify behavior through the repository.

Essential checks for wiring changes include: the context initializes, the implementation has the right name, its dependency is the expected adapter, and repository calls actually route through the fragment.

## 10. Guided practice exercises

### Exercise 1: moving from auto-wiring to manual wiring

Start with a working repository and a `ProductSearchImpl` whose constructor only accepts `CatalogSearchOperations`.

1. Add the `maxLimit` parameter as in Section 4.
2. Declare exactly one `productSearchImpl` bean, passing `maxLimit = 20` and a named adapter.
3. Call `findByText("spring", 5)` through `ProductRepository`; verify the adapter receives limit `5`.
4. Call with limit `21`; verify an input error is raised and the adapter does not perform a search.

The goal is to prove the manually configured bean is composed into the repository and that the constructor parameter actually affects behavior.

### Exercise 2: creating and resolving ambiguous candidates

Use two implementations with the same simple name `ProductSearchImpl` in two packages both within discovery scope. Fully implement the same contract, having fake adapters return distinguishable data.

1. Observe startup behavior when there is no unique choice; note the candidates or bean names in the failure reason.
2. Name the local bean `localProductSearchImpl` and the remote bean `productSearchImpl`.
3. Call via the repository and confirm results come from remote.
4. Rename so local owns `productSearchImpl`; confirm behavior switches to local.

Do not use bean overriding to make the exercise pass. The result should demonstrate the link between the expected name and the selected implementation.

### Exercise 3: distinguishing fragment ambiguity from dependency ambiguity

Keep a single `ProductSearchImpl` class, then create two `CatalogSearchOperations` beans. Leave the factory method parameter without a qualifier and observe the dependency selection error. Then add `@Qualifier` for the intended adapter.

Takeaway: having a single fragment implementation candidate still does not guarantee all of its dependencies resolve uniquely.

## 11. Key takeaways

- Fragment design starts with an extension interface, an implementation class, and a repository extending that interface.
- The default convention in the example is `ProductSearch` → `ProductSearchImpl` → `productSearchImpl`.
- Manual wiring declares the bean under the name expected by the infrastructure while preserving valid discovery and composition conditions.
- When multiple matching implementations appear, bean names disambiguate them; separate packages or adding `@Primary` does not replace explicit fragment selection configuration.
- Qualifiers on constructors or factory methods select the implementation's dependencies.
- Changing the implementation postfix must keep class names, bean names, and storage module configuration synchronized.
- Final verification must go through the repository proxy to prove the right implementation and right adapter are being used.