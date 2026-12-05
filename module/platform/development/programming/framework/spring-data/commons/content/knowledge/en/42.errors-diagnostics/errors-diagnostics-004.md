# Unable to resolve generic domain type or ID type

When creating a repository, Spring Data needs to know which domain type that repository manages and which identifier type it accepts. Having intermediate interfaces that still hold `T` or `ID` is normal in shared designs, but the interface instantiated as a concrete repository bean must provide suitable metadata. If the inheritance chain loses type information, or if a generic template is instantiated directly as a bean, errors can appear right during repository initialization.

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, this lesson explains how to trace domain and ID types through generics, identify declarations that lose type information, and fix the right layer. This metadata is the foundation for `Repository`, CRUD, derived queries, QBE, projections, and repository extensions; it does not replace store-specific mapping requirements.

## 1. The two type parameters have distinct roles

Basic repository declaration:

```java
Repository<T, ID>
```

Where:

- `T` is the domain or aggregate type managed by the repository.
- `ID` is the identifier type used by the repository contract.

For example:

```java
import org.springframework.data.repository.CrudRepository;

import java.util.UUID;

public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {
}
```

In this example, `Customer` is the application domain class and its identifier is designed as `UUID`. The framework can trace from `CustomerRepository` to `Repository<Customer, UUID>` to determine those two types.

Generic variable names do not determine roles. An interface can name them `ENTITY`, `KEY` or `E`, `K`; what matters is that they are passed in the right positions to `Repository<T, ID>`.

The [repository interface definition](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html) documentation describes the requirement for a repository to bind to a domain class and ID type, along with how to create shared base interfaces.

### 1.1. There are two separate checks

```text
Step A: which types does metadata infer?
    domain = Customer
    ID = UUID
                |
                v
Step B: does the store manage Customer and the corresponding ID mapping?
```

Step A succeeding does not guarantee Step B succeeds. A repository may clearly resolve the domain as a DTO not managed by JPA; in that case, the error is not caused by an unbound generic parameter.

Conversely, adding an entity annotation to a class will not fix an inheritance branch that has already dropped all type information.

## 2. First error to check: generic template created as a bean

A shared base repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

If this base lies within the discovery scope and is treated as a repository to be created directly, the framework does not yet have a concrete `Customer` or `Order` to bind to `T`.

The proper way to express intent is to mark it as not being a standalone repository bean:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

The final repository binds the types:

```java
import java.util.UUID;

public interface CustomerRepository
        extends BaseRepository<Customer, UUID> {
}
```

`@NoRepositoryBean` excludes the template interface from having a repository instance created directly; it does not remove inherited functionality from concrete repositories. See [NoRepositoryBean API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/NoRepositoryBean.html).

### 2.1. What this annotation does not do

It does not:

- Automatically choose `Customer` for `T` on child repositories.
- Automatically infer the ID from field names or repository names.
- Turn `Object` into a mapped entity.
- Fix a raw type declaration.
- Make a store support arbitrary other repository types.

If `@NoRepositoryBean` is placed on the repository that actually needs injection, that bean may not be created. Making an initialization error disappear while causing a missing-bean error does not mean metadata was fixed properly.

## 3. Information loss due to raw types

### 3.1. Concrete repository uses raw CrudRepository

```java
// Wrong example: missing domain and ID.
public interface BrokenCustomerRepository extends CrudRepository {
}
```

Java may allow compilation with a raw-type warning, but the signature above no longer says the repository manages `Customer` with `UUID`.

You must declare it completely:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {
}
```

Do not use `@SuppressWarnings("rawtypes")` as a way to fix a repository. That annotation only suppresses compiler warnings; it does not restore metadata.

### 3.2. Child repository has type arguments, but the intermediate bridge is broken

A harder-to-spot error:

```java
@NoRepositoryBean
public interface BrokenBaseRepository<T, ID>
        extends CrudRepository {
}

public interface CustomerRepository
        extends BrokenBaseRepository<Customer, UUID> {
}
```

Looking at the final repository, both `Customer` and `UUID` appear. However, the two type variables of `BrokenBaseRepository` are not forwarded to `CrudRepository`; the path reaching `Repository` remains raw.

The fix belongs on the intermediate interface:

```java
@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Do not inspect only the final `extends` line. Trace through every intermediate interface all the way to the root `Repository`.

## 4. Final repository still has an unbound type variable

### 4.1. Fixing the domain while leaving ID open

```java
@NoRepositoryBean
public interface CustomerTemplate<ID>
        extends CrudRepository<Customer, ID> {
}
```

The interface above can be a valid template. However, an interface scanned for bean creation like the following still has not chosen a concrete ID:

```java
// If created as a bean directly, ID is still a type variable.
public interface IncompleteCustomerRepository<ID>
        extends CustomerTemplate<ID> {
}
```

You need a concrete repository:

```java
public interface CustomerRepository
        extends CustomerTemplate<UUID> {
}
```

If `IncompleteCustomerRepository` is also meant only as an intermediate layer, mark it with `@NoRepositoryBean` and proceed to create a final interface with an explicit ID.

### 4.2. Type bounds do not replace concrete business types

For example, `ID extends Serializable` only places a Java bound on permitted ID types. It does not specify whether `Customer`'s ID is `UUID` or `Long`.

Similarly, `T extends BaseEntity` does not automatically pick the subclass a concrete repository should manage. Depending on the introspection mechanism and version, unbound information may be represented by the bound, `Object`, unresolved metadata, or a metadata error. Do not write diagnostic logic based solely on assuming every missing-type case must yield `null`.

### 4.3. Fixing ID in an intermediate layer is valid

A valid multi-level structure:

```java
@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}

@NoRepositoryBean
public interface UuidRepository<T>
        extends BaseRepository<T, UUID> {
}

public interface CustomerRepository
        extends UuidRepository<Customer> {
}
```

You can trace the substitutions:

```text
CustomerRepository
    -> UuidRepository<Customer>
    -> BaseRepository<Customer, UUID>
    -> CrudRepository<Customer, UUID>
    -> Repository<Customer, UUID>
```

Each layer preserves the link between its type variables and the parent interface's type parameters. Neither template interface is instantiated directly as a bean.

## 5. Type arguments resolve, but in the wrong positions

Not every generic error is missing information. Some declarations are fully resolved, yet resolved backward.

Example of a base interface intentionally placing ID before domain:

```java
@NoRepositoryBean
public interface IdFirstRepository<ID, T>
        extends CrudRepository<T, ID> {
}
```

Correct usage:

```java
public interface CustomerRepository
        extends IdFirstRepository<UUID, Customer> {
}
```

If written mistakenly as:

```java
public interface BrokenCustomerRepository
        extends IdFirstRepository<Customer, UUID> {
}
```

then substitution leads to:

```text
domain = UUID
ID     = Customer
```

This is wrong metadata relative to business intent, though not necessarily unresolvable metadata. The store may then report that `UUID` is not a managed domain, or raise another error depending on the module.

When inspecting, write down the full names of both classes rather than seeing "two non-Object classes" and concluding it is valid.

### 5.1. Explicit ID that does not match the mapping

```java
public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

If `Customer`'s persistence ID is designed as `UUID`, declaring `String` needs to be double-checked. Some access paths perform conversion, but conversion does not replace defining a consistent ID contract.

For composite IDs, the repository type must match the store's identifier model, such as a properly mapped key class. Do not assume ID is always `Long` just because another CRUD example used `Long`.

## 6. Method-level types do not replace repository root types

### 6.1. Method-level generics have a different scope

Any interface can declare:

```java
public interface LookupService {

    <T, ID> Optional<T> lookup(ID id);
}
```

These `T` and `ID` variables belong to each method invocation. They do not automatically supply `Repository<Customer, UUID>` metadata for a raw or improperly defined repository.

Similarly, a list of methods named `findById`, `save`, or `findAll` does not automatically satisfy all Spring Data repository declaration requirements.

### 6.2. Projections are not a new domain root

For example, a valid repository can manage `Customer` and return a view:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, UUID> {

    List<CustomerNameView> findByActiveTrue();
}
```

`CustomerNameView` is the query result type. The root domain remains `Customer`, and the ID remains `UUID`.

If you change the first type argument of `CrudRepository` to a DTO just to get a smaller response, the framework may resolve that DTO, yet the store will not manage it as an entity. This is typically a mix-up between domain type and read model type, not a reason to add mapping annotations randomly to every DTO.

### 6.3. Additional executors do not provide full ID metadata on their own

`QueryByExampleExecutor<T>` or `QuerydslPredicateExecutor<T>` expresses a querying capability and has no ID parameter like `Repository<T, ID>`.

If you want a CRUD repository with QBE, the structure can be:

```java
public interface CustomerRepository
        extends CrudRepository<Customer, UUID>,
                QueryByExampleExecutor<Customer> {
}
```

This snippet uses `QueryByExampleExecutor` from `org.springframework.data.repository.query`. The specific store must still support that capability.

Do not assume adding an executor alone fully declares a domain/ID repository under all discovery mechanisms.

## 7. When not extending `Repository`: explicit metadata

Spring Data provides `@RepositoryDefinition` to specify domain and ID for interfaces that do not extend the standard repository interfaces.

```java
import org.springframework.data.repository.RepositoryDefinition;

import java.util.Optional;
import java.util.UUID;

@RepositoryDefinition(domainClass = Customer.class, idClass = UUID.class)
public interface ExplicitCustomerRepository {

    Optional<Customer> findById(UUID id);

    <S extends Customer> S save(S entity);
}
```

`domainClass` and `idClass` play the roles corresponding to `T` and `ID` of a repository. This is an intentional declaration style described in [RepositoryDefinition API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/RepositoryDefinition.html), not an annotation to paper over broken generic inheritance chains.

The interface must still lie within the appropriate repository discovery scope and be handled by the store's factory. Declared methods must have implementations or valid query semantics.

The examples in this lesson represent separate options; you do not need to create every illustrative repository managing `Customer` simultaneously in one application.

## 8. Inspect inferred types with support APIs

### 8.1. Using `ResolvableType` from the declared interface

```java
import org.springframework.core.ResolvableType;
import org.springframework.data.repository.Repository;

ResolvableType root = ResolvableType
        .forClass(CustomerRepository.class)
        .as(Repository.class);

Class<?> domain = root.getGeneric(0).resolve();
Class<?> id = root.getGeneric(1).resolve();

System.out.println("Repository type: " + root);
System.out.println("Domain: " + domain);
System.out.println("ID: " + id);
System.out.println("Unresolvable generics: "
        + root.hasUnresolvableGenerics());
```

For the valid inheritance example, the expected domain is `Customer` and the ID is `UUID`. This result is a type-structure check and does not require opening a database connection.

`ResolvableType` lets you traverse generics and supertypes; see [ResolvableType API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ResolvableType.html).

Apply this approach with the right target:

- Use the final repository interface that needs a bean created.
- Do not take an arbitrary parent interface and expect it to know every subclass's substitution.
- For the `@RepositoryDefinition` option without extending `Repository`, do not expect `.as(Repository.class)` to reflect metadata from the annotation.
- A resolvable type can still be the wrong type for business logic or unmanaged by the store.

### 8.2. Using Spring Data's metadata

```java
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.AbstractRepositoryMetadata;

RepositoryMetadata metadata = AbstractRepositoryMetadata.getMetadata(
        CustomerRepository.class);

System.out.println(metadata.getRepositoryInterface().getName());
System.out.println(metadata.getDomainType().getName());
System.out.println(metadata.getIdType().getName());
```

This metadata factory lets you observe repository information according to Spring Data's mechanism. It can also raise an error if the declaration fails metadata requirements. The [RepositoryMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html) API describes the domain type, ID type, and repository interface; [AbstractRepositoryMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/AbstractRepositoryMetadata.html) provides the corresponding metadata factory method.

Do not patch the framework to return `Object.class` just to get past an error. The store factory still needs the real domain for mapping, queries, and CRUD.

### 8.3. Do not arbitrarily introspect runtime proxy classes

A repository bean is typically a proxy. `repository.getClass()` can be a dynamically generated proxy class rather than the source interface you want to inspect.

Taking the first generic interface of a proxy class by fixed index is also error-prone: a proxy may implement multiple infrastructure interfaces. Start from the registered repository interface or metadata supplied by the infrastructure.

### 8.4. A small structural test

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CustomerRepositoryMetadataTest {

    @Test
    void declaresExpectedDomainAndId() {
        RepositoryMetadata metadata = AbstractRepositoryMetadata.getMetadata(
                CustomerRepository.class);

        assertEquals(Customer.class, metadata.getDomainType());
        assertEquals(UUID.class, metadata.getIdType());
    }
}
```

This test uses the same metadata and `UUID` imports as the previous example. It is useful when a project has multiple base repository layers or changes how generics are passed. It does not replace an integration test that initializes the store's real repository.

## 9. Distinguish from errors in the next layer

Outer messages may all appear as bean creation errors. Locate the named repository and the deeper cause rather than concluding from the word "BeanCreation" alone.

| Symptom | Question to check first |
| --- | --- |
| Cannot determine domain or ID when building metadata | Was a template scanned, raw type used, type variable left unbound, or generic forwarding broken? |
| Domain inferred as `Object`, a bound, or an unintended type | At which layer was information lost, or were arguments swapped? |
| Metadata resolves `Customer` properly, but store does not manage `Customer` | Are mapping, entity scanning, class imports, and persistence unit correct? |
| Metadata resolves `UUID` as the domain | Were parameters swapped on an intermediate interface? |
| Repository bean not found | Was the interface excluded from discovery, outside scope, or mistakenly marked with `NoRepositoryBean`? |
| Cannot identify module owning the repository | Are multiple store factories present without a way to distinguish modules? |
| Property not found in query name | Domain is resolved, so are the property name or query path wrong? |
| ID type error when calling a method | Are the argument value, ID contract, and conversion compatible? |

There is no need to alter the database schema or data to solve a metadata error that occurs before the repository even knows which domain it manages.

### 9.1. Importing the wrong class with the same name

A project might have a domain `Customer`, a DTO `Customer`, and a generated class in another package. All of them can show the same simple name in the IDE.

Logging the full name via `getName()` confirms which class was actually passed. If generics already point to the wrong `Customer`, adding entity scan for the right `Customer` package will not rewrite the wrongly declared type parameter.

### 9.2. Multiple modules do not make generics vanish

When multiple repository factories exist, Spring Data can use a stricter configuration mode to determine which storage technology a repository belongs to. A repository that already resolves `Customer` and `UUID` fully may still not be clearly distinguished among modules.

If the repository is intended for JPA, a declaration like `JpaRepository<Customer, UUID>` and suitable configuration scope help express module intent. For other stores, use that module's corresponding mechanism.

This is a question of store binding, distinct from `T` and `ID` still being unbound. Do not switch every repository to JPA just to make a discovery error temporarily disappear when the application actually uses another store.

## 10. Do not explain every error with type erasure

Java has type erasure, yet much generic information in class and interface declarations is still preserved in signature metadata for reflection tools and frameworks to analyze.

Therefore, the framework can trace:

```text
CustomerRepository -> BaseRepository<Customer, UUID>
```

without instantiating a sample `Customer` or querying the database to guess types.

The difference is between:

- Type parameters present in the declaration chain that can be substituted clearly.
- Information discarded by raw types or left unbound on the target interface.

If the source looks right yet the running artifact yields different metadata, only then check the actual loaded class, dependency version, generated bytecode, or whether packaging tools preserve the necessary signature attributes. Do not use this hypothesis in place of checking the very common `extends CrudRepository<T, ID>`.

Do not assume reflection on an arbitrary generic object can recover all type arguments of every variable at every call site. Choose the right interface or implementation context whose signature needs analysis.

## 11. Ordered diagnostic workflow

1. Identify the exact repository interface the infrastructure is creating.
2. Determine whether that interface is a shared template or a concrete repository.
3. If it is a template, check `@NoRepositoryBean` with the right import and placement.
4. Trace the full inheritance path to `Repository<T, ID>`, looking for raw types and broken links.
5. Substitute type variables by hand to find the final domain and ID.
6. Verify the result with metadata or `ResolvableType` when needed.
7. Compare full class names against the domain and ID intended by business logic.
8. Only once generics are right, move on to mapping, module binding, queries, and store configuration.
9. Confirm the concrete repository is created and performs a meaningful operation in a suitable integration test.

A useful diagnostic note can be as concise as:

```text
Failing repository: CustomerRepository
Role: concrete repository
Inheritance path: CustomerRepository -> UuidRepository -> BaseRepository
Expected domain: Customer
Expected ID: UUID
Point of type loss: BaseRepository extends raw CrudRepository
Structural fix: pass <T, ID> through to the parent interface
Next verification: metadata matches, then initialize the store repository
```

There is no need to widen types to `Object`, annotate every class, or turn off discovery across an entire package just to treat symptoms. A properly structured generic repository makes clear which interface is only a template, which interface is a concrete bean, and which substitutions lead to the domain and ID the store actually needs to manage.
