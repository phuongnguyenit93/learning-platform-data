# The Impl Postfix Convention and Discovery Scope

Repository fragments let you add a group of custom behaviors to a repository via a separate interface and implementation. For Spring Data to compose the right implementation into the repository proxy, two questions must be clear: which interface the implementation class is named after, and where the repository infrastructure can discover that class.

The default `Impl` postfix is a convention of the implementation lookup mechanism, not a Java annotation or keyword. A class whose name ends with `Impl` does not automatically become a repository fragment if it lacks an interface contract, sits outside the appropriate discovery scope, or is not composed into the repository.

This lesson focuses on the common mechanism in Spring Data Commons and uses Spring Data JPA to illustrate concrete configuration. Configuration scope, bean creation, and data access tools must always be checked against the module for your actual store.

## 1. Three components that must be wired properly

A fragment typically has three parts:

```java
public interface CustomerSearch {
    List<Customer> findActiveCustomers(int maxResults);
}
```

```java
public class CustomerSearchImpl implements CustomerSearch {
    // Implements findActiveCustomers(...).
}
```

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long>, CustomerSearch {
}
```

Here:

| Component | Responsibility |
| --- | --- |
| `CustomerSearch` | Declares the fragment contract |
| `CustomerSearchImpl` | Implements the custom contract |
| `CustomerRepository` | Combines the store repository with the desired fragment |

When calling `customerRepository.findActiveCustomers(...)`, the call goes through the repository proxy and is routed to the composed fragment implementation.

`CustomerSearchImpl` only needs to implement `CustomerSearch`; it does not need to implement the entire `CustomerRepository` or rewrite the CRUD methods of `JpaRepository`.

```text
Service
   |
   v
CustomerRepository proxy
   |
   +--> CRUD and queries provided by the JPA module
   |
   +--> CustomerSearch
           |
           v
        CustomerSearchImpl
```

The diagram describes behavior composition, not that the application has to create the repository proxy manually.

## 2. The postfix is tied to the fragment interface name

Under the default convention, the implementation name is formed from the fragment interface name plus the `Impl` postfix:

```text
CustomerSearch         + Impl -> CustomerSearchImpl
CustomerStatistics     + Impl -> CustomerStatisticsImpl
CustomerSearchFragment + Impl -> CustomerSearchFragmentImpl
```

The word `Fragment` in an interface name is merely part of the name chosen by the developer. It is not a segment that Spring Data automatically strips when deriving the implementation name.

For example, if the repository declares:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long>, CustomerSearchFragment {
}
```

then the conventional name is `CustomerSearchFragmentImpl`, not `CustomerSearchImpl`.

### Distinguishing from repository-based naming

Some codebases may use a class like `CustomerRepositoryImpl` following the custom implementation model tied to the repository name. That historical mechanism may be recognized by certain configurations, but it should not be used to derive the name for a dedicated fragment.

If the custom contract is named `CustomerSearch`, the clear choice under the fragment model is:

```java
CustomerSearchImpl implements CustomerSearch
```

Having both a repository-named class and a fragment-named class at the same time can make it hard for readers to tell which implementation is being composed. Keep a consistent organization and check the configuration used by the module.

### Match both the name and the type

Not only must the class name match, the implementation class must also implement the exact interface and method signature:

```java
@Override
public List<Customer> findActiveCustomers(int maxResults) {
    // ...
}
```

`@Override` helps the compiler catch signature mismatches. It does not help Spring Data locate an implementation outside the discovery scope or replace the naming convention.

## 3. A controllable package layout

The simplest layout is placing the repository, fragment interface, and implementation in the same package:

```text
com.example.customer
├── domain
│   └── Customer
├── repository
│   ├── CustomerRepository
│   ├── CustomerSearch
│   └── CustomerSearchImpl
└── config
    └── CustomerRepositoriesConfiguration
```

With repository configuration targeting the `com.example.customer.repository` package, this layout makes the relationship among the three components clear and avoids relying on assumptions about packages outside the search area.

In common layouts, the implementation can also be placed in a suitable subpackage, for example:

```text
com.example.customer.repository.CustomerSearch
com.example.customer.repository.impl.CustomerSearchImpl
```

The key requirement is that the implementation resides in an area where the lookup mechanism of the repository and fragment under consideration can find it. There is no rule that Spring Data scans the entire classpath for any class named `CustomerSearchImpl`.

If you move the fragment alone to a shared package while leaving the implementation in another branch, do not assume the discovery scope stays the same. You must check the module's lookup mechanism, repository configuration, and actual fragment registration.

## 4. Distinguishing three types of scanning scopes

In a Spring application, multiple scanning mechanisms can coexist. They do not share the same purpose.

| Mechanism | What does it look for? | What does it NOT guarantee? |
| --- | --- | --- |
| Repository scanning | Repository interfaces belonging to the configured module | That every custom implementation in every package will be found |
| Fragment implementation lookup | Implementation candidates according to the contract and conventions of the repository infrastructure | That every component with the same method name is composed as a fragment |
| Component scanning | Application beans via stereotypes and Spring configuration | That any arbitrary bean will be attached to the right repository |

With JPA, you also need to distinguish entity scanning. Recognizing an entity does not mean the repository and fragment have been discovered; creating a repository does not automatically validate every entity mapping either.

### Example JPA repository scope configuration

```java
package com.example.customer.config;

import com.example.customer.repository.CustomerRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(basePackageClasses = CustomerRepository.class)
public class CustomerRepositoriesConfiguration {
}
```

`basePackageClasses` uses the package of the referenced class as the anchor for repository scanning, avoiding a hand-typed package name string. It does not mean only `CustomerRepository` is considered, and it is not entity scan configuration.

The example only illustrates the repository part; persistence unit, datasource, entity mapping, and transaction manager must be configured appropriately by the application.

### Why adding `@Component` does not necessarily fix a fragment error

A class can be created as a Spring bean while the repository still does not know which fragment to compose that bean into. Conversely, an implementation found by the repository infrastructure via convention does not require `@Component` just to be auto-detected.

Therefore, when a fragment fails to work, check all of the following together:

1. Does the repository extend the fragment interface?
2. Does the implementation have the right name and type?
3. Can the implementation lookup see the candidate?
4. If using a pre-registered bean, do the bean name and registration method match the composition mechanism?

Do not broaden component scanning across the entire application as a blanket fix for implementation discovery errors.

## 5. Complete JPA example following the default convention

### 5.1. Minimal data model

```java
package com.example.customer.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String displayName;
    private boolean active;

    protected Customer() {
    }

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public boolean isActive() { return active; }
}
```

The example assumes a JPA stack using the Jakarta namespace and focuses on read queries. A stack using another persistence namespace must use the corresponding API set.

### 5.2. Fragment interface

```java
package com.example.customer.repository;

import java.util.List;

import com.example.customer.domain.Customer;

public interface CustomerSearch {
    List<Customer> findActiveCustomers(int maxResults);
}
```

### 5.3. Properly named implementation

```java
package com.example.customer.repository;

import java.util.List;

import com.example.customer.domain.Customer;
import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

public class CustomerSearchImpl implements CustomerSearch {

    private final EntityManager entityManager;

    public CustomerSearchImpl(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public List<Customer> findActiveCustomers(int maxResults) {
        if (maxResults < 1 || maxResults > 100) {
            throw new IllegalArgumentException(
                "maxResults must be between 1 and 100"
            );
        }

        return entityManager.createQuery(
                "select c from Customer c "
                    + "where c.active = true order by c.id",
                Customer.class
            )
            .setMaxResults(maxResults)
            .getResultList();
    }
}
```

Spring creates the implementation as a bean so it can supply dependencies via constructor injection. The example assumes a suitable `EntityManager` is available to inject. When using multiple persistence units, you must select the right manager via application configuration rather than relying on the fragment class name to infer the data source.

The transaction annotation expresses the read scope of the method in the example. Its concrete effect depends on JPA's transaction infrastructure; the `Impl` postfix does not create a transaction or make the method read-only by itself.

### 5.4. Repository composing the fragment

```java
package com.example.customer.repository;

import com.example.customer.domain.Customer;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>, CustomerSearch {
}
```

In a service with `CustomerRepository repository` injected:

```java
List<Customer> customers = repository.findActiveCustomers(20);
```

The service calls through the repository without having to instantiate `CustomerSearchImpl` itself. In this model, CRUD methods are still provided by the JPA repository implementation, while the custom method is routed to the fragment.

If the implementation is missing or composition fails, the custom method may not be recognized as intended; depending on the module, the infrastructure may proceed to evaluate it under another query mechanism and then report an error. Do not rely on a single message string to conclude the root cause.

## 6. Changing the default postfix

Some modules allow configuring the implementation postfix on the repository-enabling annotation. With Spring Data JPA, for example:

```java
@Configuration
@EnableJpaRepositories(
    basePackageClasses = CustomerRepository.class,
    repositoryImplementationPostfix = "Adapter"
)
public class CustomerRepositoriesConfiguration {
}
```

With that configuration, the derived name for the `CustomerSearch` fragment is:

```java
public class CustomerSearchAdapter implements CustomerSearch {
    // Implements the methods of CustomerSearch.
}
```

The new convention applies to the group of repositories under that configuration, not as a per-method rename. `CustomerSearchImpl` is no longer the implementation name automatically derived from the chosen postfix.

When changing the postfix, you must also review:

- Names of implementation classes within the configuration scope.
- Bean names if registered or referenced explicitly.
- Other repository configurations coexisting in the application.
- Modules or libraries supplying fragments to that repository group.

Do not assume another store's configuration annotation has the exact same set of attributes. The fragment abstraction belongs to Commons, while the concrete configuration declaration must follow the module in use.

The postfix is case-sensitive following Java class names. `Impl`, `impl`, and `Adapter` are not three equivalent spellings.

## 7. Bean names and multiple candidates

For a standard `CustomerSearchImpl` class, the default bean name is typically:

```text
customerSearchImpl
```

This is the bean name, distinct from the fully qualified class name:

```text
com.example.customer.repository.CustomerSearchImpl
```

If there are multiple classes with the same simple name across packages visible to lookup, merely saying "this class has the right name" is not enough. The infrastructure may use the bean name to resolve candidates according to its rules; if it still cannot identify a unique one, composition may fail.

Example to avoid within the same discovery area:

```text
com.example.customer.repository.jpa.CustomerSearchImpl
com.example.customer.repository.archive.CustomerSearchImpl
```

Do not rely on file order, dependency order, or whichever class happens to be found first to select an implementation. A more controllable approach is to keep only one matching candidate in the lookup area, separate configuration scopes cleanly, or register the implementation via an explicit mechanism supported by the module.

Renaming a bean via a stereotype does not automatically change the class naming convention or discovery scope either. If you intentionally use a bean name for resolution, keep it consistent with the name the repository infrastructure expects.

## 8. Registering an implementation bean explicitly

If you need control over how the implementation is created, you can register a bean with the name expected by the repository lookup mechanism. With the default layout in the example, the usual name is `customerSearchImpl`:

```java
package com.example.customer.config;

import com.example.customer.repository.CustomerSearchImpl;
import jakarta.persistence.EntityManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomerFragmentConfiguration {

    @Bean(name = "customerSearchImpl")
    public CustomerSearchImpl customerSearchImpl(EntityManager entityManager) {
        return new CustomerSearchImpl(entityManager);
    }
}
```

This configuration must actually be loaded by the application context. When the implementation bean is registered with the right name and matches the lookup contract, the repository infrastructure can use the existing bean instead of creating another implementation instance.

In the example, the class still resides in a clear package layout and still implements `CustomerSearch`. Declaring the bean makes its creation explicit; it does not replace the requirement that the repository extend the fragment.

Do not both register an explicit bean and create another bean for the same implementation via an uncontrolled mechanism. If you change the postfix to `Adapter`, you must re-evaluate the class name and bean name required by the new configuration.

For implementations located outside the auto-discovery scope, you must use the fragment registration and composition approach supported by the module and version. Do not assume that any `@Bean` in any package, merely by having the same method, will be picked up by a repository as a fragment.

## 9. Packages, modules, and JAR dependencies are not the same concept

Lookup scope is typically based on packages and repository infrastructure metadata, not merely on the source directory boundaries of a build module.

An implementation inside a dependency JAR is not automatically excluded just because it is not in the application's own sources. Conversely, being present in a JAR on the classpath does not automatically cause it to be composed into every repository using the corresponding interface.

Example:

```text
Module customer-data:
  com.example.customer.repository.CustomerRepository
  com.example.customer.repository.CustomerSearch

Module shared-query:
  com.example.shared.query.CustomerSearchImpl
```

In this layout, do not assume the implementation in `com.example.shared.query` will be auto-detected just because both modules are dependencies of the application. Right name and classpath presence are only part of the conditions.

If you want to distribute shared fragments, clearly determine:

1. Which module owns the interface and the implementation.
2. Which packages participate in lookup.
3. How the repository module registers or receives fragments from dependencies.
4. Which backend dependencies the implementation requires.
5. How to avoid multiple implementations with overlapping contracts in the same application.

Some module and version combinations provide an extended fragment registration mechanism for libraries. When using that mechanism, follow the corresponding configuration contract rather than relying on broadening component scan as a general workaround.

## 10. Distinguishing successful discovery from correct execution behavior

A fragment can be found and instantiated yet still use the wrong dependency or contain an incorrect query. Separate the layers of the problem:

| Stage | Question to answer |
| --- | --- |
| Repository discovery | Does the repository interface belong to the module configuration under inspection? |
| Fragment recognition | Does the repository extend the right custom contract? |
| Implementation lookup | Do the name, postfix, and lookup scope match? |
| Bean creation | Can the implementation's dependencies be supplied properly? |
| Call composition | Are calls on the repository routed to the right fragment? |
| Business execution | Do the query, transaction, and data scope match requirements? |

The `Impl` postfix relates to only one part of that chain. It does not select the datasource by itself, does not guarantee access permissions, and does not turn JPA code into code usable for MongoDB.

If the same fragment interface has implementations for multiple stores, separate configuration and scope clearly. Allowing multiple different backend classes to match one convention inside a broad discovery area can cause ambiguity or unintended composition.

You should also avoid injecting the main repository into the fragment and calling back into the same fragment method. If the call loops back to the same proxy and is routed back to the implementation, it can create a cycle. Fragment dependencies should serve to execute its responsibility rather than relying on the `Impl` name to expect another repository behind it.

## 11. Diagnosing common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Custom method is parsed as a derived query | Fragment is not composed or lacks a matching implementation | Check extends, fragment name, postfix, and discovery scope |
| `CustomerRepositoryImpl` does not provide the expected behavior of `CustomerSearch` | Mixing repository-based convention with the fragment model | Consistently use contract and implementation named after the fragment |
| Added `@Component` but repository still fails | Bean existing does not equate to proper composition | Check lookup, bean name, and interfaces extended by the repository |
| Changed postfix and implementation is no longer found | Class name or bean name still uses the old postfix | Synchronize configuration and derived names |
| Multiple implementations with the same name | Overlapping discovery areas or dependencies containing duplicate candidates | Narrow scope, separate configurations, or register an explicit choice |
| Cannot supply `EntityManager` | Dependency injection or persistence unit configuration is unsuitable | Check the manager required by the implementation, not just the class name |
| Repository found but entity not recognized | Confusing repository scan with entity mapping | Check JPA entity configuration and persistence unit |
| Works in one app but fails when packaged as a library | Assuming package lookup stays the same | Clarify how fragments are distributed and registered across dependencies |
| Fragment is called but hits the wrong backend | Multi-store configuration or unclear dependencies | Separate repository regions and supply the right infrastructure to the implementation |
| Infinite recursive calls | Fragment calls back into the same method on the repository proxy | Fix dependency direction and the fragment's execution path |

Do not start by mass-renaming classes or expanding every package scan. Identify whether the fault lies in discovery, bean creation, method composition, or execution, and fix that exact stage.

## 12. Self-practice scenarios

On a module with JPA already configured, you can compare each case in turn:

| Scenario | What to observe |
| --- | --- |
| Fragment and implementation in the same package, default postfix | Repository can call methods provided by `CustomerSearchImpl` |
| Repository does not extend `CustomerSearch` | Having a separate implementation is not enough to expose methods via the repository interface |
| Rename interface to `CustomerSearchFragment` | Conventional implementation name must reflect the new interface name |
| Move implementation to a package outside the discovery scope | Do not assume it is still discovered merely because the classpath contains the class |
| Change postfix to `Adapter` | Implementation name and bean registration match the new configuration |
| Two candidates with the same simple name | Do not rely on classpath order to decide the implementation |
| Register bean with the right name in a loaded configuration | Distinguish bean management from fragment contract composition |
| Use multiple persistence units | Implementation receives the right data access infrastructure per configuration |

When designing a fragment, keep the relationship among interface, implementation name, and lookup area clear enough for readers to trace. Placing them in the same package with the default postfix is an easily controllable starting point; customizing the postfix, distributing via libraries, or using multiple stores all require corresponding configuration rather than relying on a class whose name ends in `Impl`.