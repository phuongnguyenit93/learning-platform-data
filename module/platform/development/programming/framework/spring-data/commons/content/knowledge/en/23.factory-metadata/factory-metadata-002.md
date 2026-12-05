# RepositoryMetadata and RepositoryInformation

A Spring Data repository appears in application code as an interface, but the injected object is typically a proxy created by a repository factory. To connect the interface declaration with the domain type, identifier, CRUD methods, query methods, and custom extension implementations, the framework needs structured information about the repository.

`RepositoryMetadata` and `RepositoryInformation` are two abstractions in Spring Data Commons for that purpose. `RepositoryMetadata` describes the repository's type contract. `RepositoryInformation` extends that contract and adds information related to the backing base implementation class, method classification, and target methods in a factory context.

This lesson focuses on how to read and use these two interfaces to understand repository creation mechanics, diagnose configuration, and build extensions. Metadata does not replace store mapping and does not automatically provide query capabilities that the module in use does not support.

## 1. Two Layers of Information to Distinguish

You can start with two questions:

| Question | Appropriate Abstraction |
| --- | --- |
| Which domain type does this repository interface manage, and what is its ID type? | `RepositoryMetadata` |
| In this factory configuration, which methods belong to the base class, custom implementation, or query mechanism? | `RepositoryInformation` |

Inheritance relationship:

```java
public interface RepositoryInformation extends RepositoryMetadata {
    // Adds information about implementation and methods.
}
```

Therefore, a `RepositoryInformation` instance can also be used wherever only `RepositoryMetadata` is needed:

```java
RepositoryMetadata metadata = repositoryInformation;
```

The reverse direction is not automatically valid. An object created solely to describe the interface does not automatically know the base class and fragments that an actual factory will use.

Do not treat these as two names for the same data set, or force-cast arbitrary metadata to `RepositoryInformation` to extract additional information that was never created.

## 2. Example Repository Used in This Lesson

Suppose `Customer` is a domain type with the following Java properties:

| Property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `email` | `String` | Email |
| `city` | `String` | City |
| `createdAt` | `Instant` | Creation timestamp metadata |

`Customer` mapping must be appropriate for the store. Introspection examples only need Java types; examples using an actual repository bean assume the application has valid mappings and repository configuration.

A generic base interface:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BusinessRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

`@NoRepositoryBean` indicates that this interface is a base contract, not a concrete repository for which an independent bean should be created during normal scanning.

An extension fragment:

```java
import java.util.List;

public interface CustomerSearch {
    List<Customer> searchActiveByCity(String city);
}
```

Concrete repository:

```java
import java.util.List;
import java.util.Optional;

public interface CustomerRepository
        extends BusinessRepository<Customer, Long>, CustomerSearch {

    Optional<Customer> findByEmail(String email);

    List<Customer> findByCity(String city);

    default boolean isSearchTextUsable(String value) {
        return value != null && !value.isBlank();
    }
}
```

The custom method classification below assumes `CustomerSearch` has an implementation discovered and composed into the repository by the factory. Merely adding a fragment interface to `extends` does not automatically create an implementation.

This is an important assumption: the same method signature can be handled differently if the composition or factory configuration differs. Do not rely on the name `searchActiveByCity` alone to conclude that it is definitely a derived query or definitely a custom method.

## 3. RepositoryMetadata Describes the Type Contract

The interface resides in package:

```java
import org.springframework.data.repository.core.RepositoryMetadata;
```

Commonly needed capabilities:

| API | Information Returned |
| --- | --- |
| `getRepositoryInterface()` | The repository interface being described |
| `getDomainType()` | The domain type associated with the repository |
| `getIdType()` | The domain's identifier type in the repository contract |
| `getReturnType(method)` | Framework type information for the method's return type in the repository context |
| `getReturnedDomainClass(method)` | Result class after unwrapping wrapper types per framework rules |
| `getCrudMethods()` | Information about CRUD methods identified by metadata |
| `isReactiveRepository()` | Whether the repository is identified as reactive per metadata |

For `CustomerRepository`, the expected contract values are:

```text
repositoryInterface = CustomerRepository
 domainType         = Customer
 idType             = Long
```

The domain type is inferred through the generic chain:

```text
CustomerRepository
    -> BusinessRepository<Customer, Long>
    -> CrudRepository<Customer, Long>
```

This is why you should not just grab `getGenericInterfaces()[0]` and manually reflectively cast to find the domain type. Intermediate interfaces, multi-level inheritance, and generic type variables can cause manual lookup to be wrong or incomplete.

Metadata also does not prove that `Customer` has a valid mapping, an email index, or is stored in a specific database kind. Those questions belong to store configuration and metadata.

## 4. Obtaining RepositoryMetadata From an Interface

When you only need contract introspection, you can use Commons helper APIs:

```java
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.AbstractRepositoryMetadata;

RepositoryMetadata metadata = AbstractRepositoryMetadata.getMetadata(
        CustomerRepository.class);

System.out.println(metadata.getRepositoryInterface().getName());
System.out.println(metadata.getDomainType().getName());
System.out.println(metadata.getIdType().getName());
```

This operation does not create a full repository bean and does not execute `findByEmail` or a business query. It reads the contract of the provided repository type.

Two declaration forms are worth distinguishing:

- Interfaces extending the `Repository<T, ID>` hierarchy: contract generics are the primary source of information.
- Interfaces using `@RepositoryDefinition`: domain class and ID class are declared via the corresponding annotation.

`AbstractRepositoryMetadata.getMetadata(...)` chooses the appropriate metadata reader for the supported declaration form. Do not assume any arbitrary Java interface is valid to pass here.

You may encounter a class like `DefaultRepositoryMetadata` when exploring the framework, but applications should identify the declaration contract form before choosing an implementation. Using the common API to read metadata avoids assuming all repositories are described with the same direct generic structure.

### What Is Not Available at This Step

The result above is not evidence of:

- The actual base class that a store factory will choose.
- Fragment implementations discovered in the application context.
- Queries having been compiled, validated, or successfully executed.
- Relationship loading, pagination, or projection strategies applied by the store.

If you need repository implementation details, you must read `RepositoryInformation` from the appropriate factory context.

## 5. Method Return Types Differ From the Repository Domain Type

A repository manages `Customer`, yet its methods can return `Optional<Customer>`, a list, a page, a projection, or a scalar value.

Consider the method:

```java
Optional<Customer> findByEmail(String email);
```

There are three different questions:

```java
import java.lang.reflect.Method;

Method method = CustomerRepository.class.getMethod(
        "findByEmail", String.class);

Class<?> rawReturnType = method.getReturnType();
Class<?> repositoryDomainType = metadata.getDomainType();
Class<?> returnedClass = metadata.getReturnedDomainClass(method);
```

In this example:

| Value | Typical Result |
| --- | --- |
| `rawReturnType` | `Optional` |
| `repositoryDomainType` | `Customer` |
| `returnedClass` | `Customer` |

`getReturnType(method)` provides framework type info to handle generics in the repository context. It differs from `Method.getReturnType()`, which only returns a raw `Class<?>`.

For supported wrapper types, the framework can determine the element type instead of treating `List` or `Page` as the domain type. However, do not write a custom rule that unwraps arbitrary generic classes and assume it matches how Spring Data recognizes all return types.

### When a Method Returns a Projection

Example output interface:

```java
public interface CustomerCard {
    String getEmail();
    String getCity();
}
```

A method can declare `List<CustomerCard>` if the query mechanism and store support that projection. The repository's domain type remains `Customer`, while the declared element type for the result is `CustomerCard`.

Therefore, do not use `getReturnedDomainClass(method)` as an alias for `getDomainType()`. With projections or scalars, the two concepts can differ. Type metadata also does not guarantee that projection mapping will succeed on every store.

This is especially useful when building introspection tools: record repository domain, wrapper type, and result type separately rather than collapsing everything into a single "entity" column.

## 6. RepositoryInformation Adds Implementation Details

The interface resides in package:

```java
import org.springframework.data.repository.core.RepositoryInformation;
```

In addition to APIs inherited from `RepositoryMetadata`, key APIs include:

| API | Purpose |
| --- | --- |
| `getRepositoryBaseClass()` | The backing base implementation class of the repository in the described context |
| `isBaseClassMethod(method)` | Whether the method belongs to base class handling |
| `isCustomMethod(method)` | Whether the method is recognized as belonging to a custom implementation |
| `isQueryMethod(method)` | Whether the method is recognized as a query method |
| `getQueryMethods()` | The set of methods recognized for the query mechanism |
| `getTargetClassMethod(method)` | The corresponding target method identified by implementation info |

The term "custom method" in the API does not mean every method written by a developer in the interface. An application-declared `findByEmail` can still be a query method handled by the framework, not a custom implementation method.

Conversely, `searchActiveByCity` can be implemented directly by a fragment. When valid composition recognizes that implementation, it does not need to be interpreted as a derived query just because its name looks like a search clause.

Base class is also a different concept from proxy class. In a typical JPA setup, the base class may be `SimpleJpaRepository`, but an application can swap the base class and other stores have different implementations. Do not hard-code this class name as a universal Spring Data Commons contract.

## 7. Method Classification in the Example

With the validly configured repository and fragment from the beginning, the methods can be interpreted as follows:

| Method | Typical Role in the Example |
| --- | --- |
| `findById` inherited from CrudRepository | CRUD method handled by the base implementation |
| `save` inherited from CrudRepository | CRUD method handled by the base implementation |
| `findByEmail` | Query method handled by the store's query mechanism |
| `findByCity` | Query method handled by the store's query mechanism |
| `searchActiveByCity` | Custom method implemented by the registered fragment |
| `isSearchTextUsable` | Default method with a Java body on the interface |

This table describes the illustrative configuration, not an algorithm for classifying any method solely by name prefix.

You can inspect a specific method:

```java
Method method = CustomerRepository.class.getMethod(
        "findByEmail", String.class);

System.out.println(information.isBaseClassMethod(method));
System.out.println(information.isCustomMethod(method));
System.out.println(information.isQueryMethod(method));
```

With `information` retrieved from the appropriate factory, the answers reflect the metadata the framework built for that repository.

### Cases Requiring Inspection of Actual Context

When redeclaring CRUD methods, adding store-specific query annotations, changing the base class, or having a fragment overlap a base method, do not assume the labels above are always a mutually exclusive partition. Inspect the information and behavior of the exact factory and version in use.

A default method with a Java body does not automatically become a derived query just because it is visible via reflection. If the default body invokes another query method, that inner call can still execute a query; the two levels of handling should not be conflated.

Bridge methods and compiler-generated members are another reason to use the framework's classification APIs rather than counting all `getMethods()` entries and treating each one as a separate business query.

## 8. Obtaining RepositoryInformation From the Factory Bean

In a Spring application, a repository is typically the product of a `FactoryBean`. The normal bean name returns the repository product; the `&` prefix retrieves the factory bean itself.

Example assuming the repository bean is named `customerRepository`:

```java
import org.springframework.beans.factory.BeanFactory;
import org.springframework.data.repository.core.RepositoryInformation;
import org.springframework.data.repository.core.support.RepositoryFactoryInformation;

static RepositoryInformation repositoryInformation(
        BeanFactory beanFactory,
        String repositoryBeanName) {

    Object factoryBean = beanFactory.getBean("&" + repositoryBeanName);

    if (!(factoryBean instanceof RepositoryFactoryInformation<?, ?> factory)) {
        throw new IllegalStateException(
                "Bean does not provide RepositoryFactoryInformation");
    }

    return factory.getRepositoryInformation();
}
```

Usage:

```java
RepositoryInformation information = repositoryInformation(
        beanFactory,
        "customerRepository");

System.out.println(information.getRepositoryInterface().getName());
System.out.println(information.getDomainType().getName());
System.out.println(information.getRepositoryBaseClass().getName());
```

The example uses pattern matching for `instanceof`, assuming Java 17 or later. `beanFactory` is the BeanFactory of the application context containing the repository.

You must use the exact configured bean name. Default naming, aliases, registration style, and multiple repositories can all cause a hard-coded string to break in another application.

Retrieving the factory may trigger associated initialization if the bean is not yet ready. Do not confuse this introspection with a business call reading records, nor assume it is always isolated from every bootstrap, query validation, or store resource preparation step.

### Why Not Call repository.getClass()?

```java
Class<?> runtimeClass = repository.getClass();
```

This value may be a Spring-generated proxy class. It does not by itself tell you the resolved generic domain type, the configured base class, or the fragment composition set.

Do not cast a proxy to a specific base implementation to extract information. Repository contract, proxy class, and target implementation are distinct conceptual layers; `RepositoryInformation` lets you inspect them at the appropriate abstraction level.

## 9. Iterating Query Methods and Finding the Target Method

A simple diagnostic helper:

```java
static void describeRepository(RepositoryInformation information) {
    System.out.println("Interface: "
            + information.getRepositoryInterface().getName());
    System.out.println("Domain: "
            + information.getDomainType().getName());
    System.out.println("ID: "
            + information.getIdType().getName());
    System.out.println("Base: "
            + information.getRepositoryBaseClass().getName());

    information.getQueryMethods().forEach(method -> {
        System.out.println("Query method: " + method.toGenericString());
        System.out.println("Returned class: "
                + information.getReturnedDomainClass(method).getName());
    });
}
```

`getQueryMethods()` is for inspecting methods recognized for the query mechanism. It is not a list of all public proxy methods, nor a list of queries that have executed against data.

This information helps explain why the framework treats a method as a query to process. It does not by itself supply SQL, document pipelines, query plans, or actual invocation counts.

### What Is getTargetClassMethod For?

You can start from a contract CRUD method:

```java
import java.lang.reflect.Method;
import org.springframework.data.repository.CrudRepository;

Method exposed = CrudRepository.class.getMethod(
        "findById", Object.class);

Method target = information.getTargetClassMethod(exposed);

System.out.println(exposed.toGenericString());
System.out.println(target.toGenericString());
```

The reflection parameter is `Object.class` because the ID in `CrudRepository`'s generic signature is type-erased at that reflective method level. Do not pass `Long.class` to look up the original generic method merely because the concrete repository uses a `Long` ID.

The target method helps connect the exposed signature to the implementation method found by the framework. For methods handled by the query mechanism, do not infer that there is always a concrete Java method in the base class containing that query body. Depending on the case, the lookup result may still be the provided method or the corresponding composed method.

Do not use this result to manually call `Method.invoke` as a substitute for full proxy dispatch. Transaction advice, query interceptors, default methods, and fragment composition carry responsibilities that a direct reflective invoke does not recreate.

## 10. Role of Both Abstractions in the Factory Lifecycle

The conceptual steps can be pictured as follows:

```text
Repository interface
    -> reads domain type, ID type, and method contract
    -> RepositoryMetadata

Store configuration + base class + fragments/composition
    -> adds implementation info and method classification
    -> RepositoryInformation

Factory and supporting components
    -> prepares target, query handling, and proxy
    -> repository bean for application use
```

This diagram describes responsibilities; it does not guarantee an immutable internal call order across all versions or store factories.

Interface metadata is a key input so the framework knows which type the repository manages. Implementation info helps the framework identify methods needing query-mechanism handling, base methods, and extensions.

`RepositoryInformation` is not the entire proxy pipeline. It supplies information for other components to work; creating queries, opening transactions, mapping results, and accessing the data store remain the responsibilities of their respective components.

When writing a repository factory or store-level extension, obtain information from the API provided by the extension point. Do not construct a synthetic information object assuming a base class and composition just to feed an observation tool, as it may not reflect the real repository bean.

## 11. Distinguishing From Entity and Store Metadata

The word "metadata" appears at multiple layers in Spring Data:

| Abstraction | Subject Described | Typical Question |
| --- | --- | --- |
| `RepositoryMetadata` | Repository contract | Does the repository manage Customer with ID Long, or another type? |
| `RepositoryInformation` | Repository in implementation context | Which methods are treated as query, custom, or base methods? |
| `EntityInformation` | Info supporting operations on domain objects | How is the ID extracted or is an object detected as new? |
| `PersistentEntity` and related mapping metadata | Mapped domain structure | Which properties are ID, version, or mapped per store? |

`metadata.getIdType()` returns the ID type in the repository contract; it does not read the ID of a `Customer` instance. `metadata.getDomainType()` also does not return a table or collection name.

Similarly, a `createdAt` field may participate in auditing at the mapping and entity lifecycle layer. The two repository interfaces in this lesson do not describe the full auditing configuration or update timestamp values on entities.

A diagnostic tool may need to combine multiple metadata layers, but it should clearly note the source of each piece of information. If you need column names, collection names, ID strategies, or auditing properties, use the module's appropriate mapping API rather than inferring from repository names.

## 12. Practical Troubleshooting Scenarios

### Unexpected Domain Type or ID Type

Read `getRepositoryInterface()`, `getDomainType()`, and `getIdType()` on the concrete repository. Check whether the declared generic contract provides sufficient information.

Raw interfaces or generic base interfaces without concrete type bindings can cause domain resolution to fail or lack the information needed by the factory. Place `@NoRepositoryBean` on appropriate base contracts and use concrete repositories with fully bound types.

Do not fix metadata by overriding an observed value elsewhere; fix the declaration source or repository creation configuration.

### A Method Intended as a Fragment Is Treated as a Query

Verify whether the fragment implementation was actually discovered and composed. Then inspect `isCustomMethod` and `isQueryMethod` in the actual factory's information.

A method given a business name without a matching implementation can be picked up by the query mechanism, causing name-parsing or store query-building errors. Renaming the method just to avoid the error does not solve the missing fragment if the original requirement was executing custom code.

### Unexpected Base Class

Read `getRepositoryBaseClass()` instead of looking at the proxy class name. Check whether the store configuration or base repository class was applied to the intended group of repositories.

An application context can contain multiple repository factories or multiple modules. Do not assume all repositories use the same base implementation merely because they all extend `CrudRepository`.

### Query Method List Differs From getMethods()

This can be normal because CRUD, custom, default, and compiler-generated members do not all belong to the query method group. Compare by role and configuration rather than total public method count.

If an introspection tool needs to display all methods, separate reflective signatures from framework-provided classification. Do not turn an unrecognized method into a query merely because it appears via reflection.

## 13. Reusing and Caching Information in the Right Context

Treat read metadata as read-only information. These two interfaces are not the place to register additional fragments, change domain types, or alter the base class of an active repository.

If you need to cache observation results within a stable application context, the cache key must identify both the repository and its relevant context. Using only the domain class as a key may be insufficient: multiple repositories can manage the same domain while having different interfaces, compositions, or configurations.

A key can be based on the bean name or repository interface combined with the tool's factory/context scope. When the context is recreated or configuration changes, do not reuse stale implementation info as if it still describes the new bean.

Nor should you share a `RepositoryInformation` from one store's factory to impose classification rules on a similar repository in another store. The Commons contract creates a unified access point; it does not erase implementation differences.

## 14. Common Mistakes

| Understanding or Practice | Problem | Adjustment |
| --- | --- | --- |
| Treating RepositoryMetadata and RepositoryInformation as the same level of info | Ignores base class and composition | Separate type contract from implementation info |
| Getting domain from repository.getClass() | Gets proxy class instead of repository contract | Use interface metadata or factory info |
| Manually reading the first generic interface | Fails to fully handle inheritance and type variables | Use Commons metadata APIs |
| Every application-declared method is a custom method | Confuses query methods with custom implementations | Use classification in RepositoryInformation |
| Names starting with find must always be derived queries | Could be base, default, or custom-handled methods | Inspect actual context and method |
| getReturnedDomainClass always equals getDomainType | Projections or scalars have different result types | Record repository domain and result type separately |
| getQueryMethods is a list of executed queries | This is classification info, not execution statistics | Use runtime observability if query counts are needed |
| Fetching bean without & and casting to factory | Fetching the repository product instead | Access the proper factory bean in the right context |
| Having metadata means mappings and all queries are valid | Metadata does not replace store validation | Distinguish contract introspection from bootstrap and execution |
| Caching information solely by domain class | Multiple repositories or factories may differ | Key and scope lifecycle by repository/context |

When you need to understand a repository, start from its interface, domain type, and ID type, then move to the base class and method classification of the actual factory. Reading in these two layers clarifies generic, fragment, and query handling issues while keeping a clean boundary between Commons abstractions and individual store capabilities.
