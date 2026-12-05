# Precedence Order and Handling Overlapping Method Signatures

When a repository composes multiple fragments, two fragments may declare the same method. A fragment may also declare a method overlapping with a built-in API such as `save(...)`. Two separate questions then arise: does Java allow the repository interface to inherit those declarations, and if so, which implementation will Spring Data invoke?

This lesson belongs to the **Repository fragments** chapter of **Spring Data Commons**. The focus is on repository composition and resolving overlapping methods. Specific storage APIs, transactions, and query behaviors still depend on the module in use, such as Spring Data JPA or Spring Data MongoDB.

After this lesson, you will be able to predict which fragment is invoked, distinguish compilation conflicts from implementation selection conflicts, and design repositories so that changing interface order does not accidentally alter business behavior.

## 1. A repository is a collection of execution parts

A Spring Data repository can combine:

- **The base implementation** provided by the storage module, handling the core repository operations supported by that module.
- **Infrastructure-provided extensions**, often referred to in the documentation as repository aspects; one example is Querydsl support when the module and configuration enable it.
- **Custom fragments** defined by the application, consisting of an interface describing the contract and an implementation executing that contract.

For example, an interface can compose multiple fragments as follows:

```java
public interface ProductRepository
        extends CrudRepository<Product, Long>,
                AdministrativeLabel,
                CustomerLabel {
}
```

This is not a Java class directly inheriting from three implementation classes. Spring Data builds a repository proxy and composes the execution components behind that proxy.

For methods belonging to fragment composition, composition order matters. Do not treat the interface list in `extends` merely as source code formatting.

## 2. Precedence rules to remember

For validly declared custom fragments whose implementations are found by Spring Data:

1. Custom fragments are added to the composition in the order declared on the repository.
2. If multiple custom fragments provide a matching method, the fragment appearing earlier takes precedence.
3. Custom fragments take higher precedence than the base implementation and repository aspects. Because of this, a fragment can replace a built-in method such as `save(...)`.

| Scenario | Predicted outcome |
| --- | --- |
| Only one custom fragment provides the method | The method is routed to that fragment |
| Two custom fragments provide the method | The fragment appearing earlier in declaration order takes precedence |
| Custom fragment overlaps with the base implementation | The custom fragment takes precedence |
| Custom fragment overlaps with a repository aspect | The custom fragment takes precedence |
| Two declarations are incompatible under Java rules | A valid interface cannot be compiled for Spring Data to process |

The table above does not establish a general ordering across every kind of infrastructure component. What matters in this lesson is custom fragment precedence and the ordering among custom fragments.

These rules also do not mean every call through the proxy goes into the same selector. For instance, default methods on interfaces have their own execution mechanics. The fragment precedence examples below use abstract method declarations backed by fragment implementations.

## 3. Distinguishing two layers of conflicts

### 3.1. Java layer: is the declaration valid?

At the Java level, a method signature involves its name and parameter types, along with the rules governing generic methods. Changing only the return type does not create a new overload.

Invalid example:

```java
interface TextLookup {
    String lookup(Long id);
}

interface NumericLookup {
    Integer lookup(Long id);
}

// Does not compile: same lookup(Long) but incompatible return types.
interface BrokenRepository extends TextLookup, NumericLookup {
}
```

Putting `TextLookup` first does not make this example valid. Fragment precedence rules can only apply after the Java code satisfies inheritance rules.

Conversely, two interfaces both declaring `String labelFor(Long id)` can be inherited together. Java sees compatible contracts; Spring Data is then responsible for choosing which implementation fulfills that contract.

Points to distinguish:

- **Covariant return types:** one return type may specialize the other if Java rules permit it, though that still does not make it an overload.
- **Generics and type erasure:** `accept(List<String>)` and `accept(List<Long>)` do not form two valid overloads because both erase to `accept(List)`.
- **Default methods:** inheriting two default methods with no valid precedence relationship under Java rules can force the subinterface to declare how to resolve the conflict. Do not rely on fragment ordering to fix that error.
- **Parameter names:** renaming `id` to `productId` does not change the signature.

### 3.2. Spring Data layer: which implementation is called?

Suppose both fragments declare:

```java
String labelFor(Long id);
```

If a repository extends both fragments and Spring Data has recognized both implementations, the call `repository.labelFor(7L)` must be routed to one implementation. At this point, fragment declaration order is the deciding factor.

Do not assume Spring Data picks an implementation based on alphabetical bean name order, a more descriptive class name, or the `id` value passed in.

## 4. Example: two fragments providing product labels

Assume the application already has a `Product` entity and repository configuration appropriate for its data store. The example focuses only on the types involved in composition. Each public type is placed in its own Java file; the types reside in an appropriate package so fragment discovery recognizes them.

### 4.1. Declaring two compatible contracts

```java
public interface AdministrativeLabel {
    String labelFor(Long id);
}
```

```java
public interface CustomerLabel {
    String labelFor(Long id);
}
```

Both contracts share the same signature and return type, so they can appear together on one repository.

### 4.2. Creating an implementation for each fragment

```java
public class AdministrativeLabelImpl implements AdministrativeLabel {

    @Override
    public String labelFor(Long id) {
        return "admin:" + id;
    }
}
```

```java
public class CustomerLabelImpl implements CustomerLabel {

    @Override
    public String labelFor(Long id) {
        return "customer:" + id;
    }
}
```

The class names use the `Impl` postfix, the default convention for locating fragment implementations. If the application changes the postfix or registers implementations explicitly, follow that application's actual configuration.

### 4.3. Placing the administrative fragment first

```java
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, Long>,
                AdministrativeLabel,
                CustomerLabel {
}
```

When composition is properly set up:

```java
String label = productRepository.labelFor(7L);
// label is "admin:7"
```

Here `Repository` is used as a marker because the example does not need CRUD. Having two fragments on the repository does not expose two separate methods for the caller to pick from: on the caller side there is still only one `labelFor(Long)`.

### 4.4. Changing fragment order

If you change that same repository to:

```java
public interface ProductRepository
        extends Repository<Product, Long>,
                CustomerLabel,
                AdministrativeLabel {
}
```

then the same call is routed to `CustomerLabelImpl`, producing `"customer:7"`.

This is a behavior change even though the method name, parameters, and return type all remain unchanged. Therefore, reordering interfaces in `extends` can be a business behavior change and should be reviewed accordingly.

### 4.5. Casting does not create a different call path

With a repository where `AdministrativeLabel` comes first, do not write:

```java
CustomerLabel labels = productRepository;
String label = labels.labelFor(7L);
```

and expect to reliably receive `"customer:7"`. Casting or assigning to a superinterface is not a mechanism for selecting an implementation for overlapping signatures in composition. The object is still the same repository proxy, and calls remain subject to the proxy's method dispatch rules.

If the application needs to invoke both behaviors, design two differently named methods or two separate collaborators.

## 5. Precedence is not a fallback chain

Suppose the first fragment validates data and throws an exception:

```java
@Override
public String labelFor(Long id) {
    if (id == null) {
        throw new IllegalArgumentException("id must not be null");
    }
    return "admin:" + id;
}
```

Spring Data does not catch this exception and automatically call `CustomerLabelImpl.labelFor(...)`. Likewise, returning `null` does not mean handing execution over to the next fragment.

Composition order selects an implementation. It does not automatically mean any of the following:

- Call every fragment and merge results.
- Try the first fragment, and if it fails, try the next.
- Wrap the later fragment with logic from the earlier fragment.
- Choose a fragment based on user permissions or input data.

If business logic requires a processing chain, write that chain explicitly in a service or an orchestrating fragment. For instance, a service checks access permissions and then calls the administrative or customer collaborator accordingly. That way, selection conditions can be read, tested, and changed independently of interface order.

## 6. Overriding a CRUD method with a fragment

An application may want to check conditions before saving an entity. Spring Data supports using a custom fragment to replace the corresponding base method.

The commonly used generic contract for `save` is:

```java
public interface CustomizedSave<T> {
    <S extends T> S save(S entity);
}
```

The repository composes this contract with CRUD:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                CustomizedSave<Product> {
}
```

Even though `CrudRepository` is listed first, the custom fragment still has higher precedence than the base implementation. Do not mechanically apply "whichever interface comes first wins" to the entire list; the ordering rule in the earlier section describes custom fragments competing with one another.

Keeping `<S extends T> S save(S entity)` ensures the fragment contract aligns with the generic CRUD API. Do not arbitrarily replace it with `Object save(Object entity)` or a declaration that creates conflicts after type erasure.

### 6.1. A real persistence path is needed

A fragment replacing `save` must fulfill everything required by its contract. It does not automatically invoke the base method after finishing.

One way to express dependency boundaries is with a dedicated collaborator:

```java
public interface EntityWriter<T> {
    <S extends T> S persist(S entity);
}
```

```java
import java.util.Objects;

public class CustomizedSaveImpl<T> implements CustomizedSave<T> {

    private final EntityWriter<T> writer;

    public CustomizedSaveImpl(EntityWriter<T> writer) {
        this.writer = writer;
    }

    @Override
    public <S extends T> S save(S entity) {
        Objects.requireNonNull(entity, "entity must not be null");
        return writer.persist(entity);
    }
}
```

`EntityWriter` here is an application-defined illustrative abstraction, not a built-in Spring Data Commons API. The application must provide an appropriate bean and write implementation tailored to the store in use. If multiple writers exist, dependency injection configuration must clearly specify which writer belongs to the fragment; merely copying the interfaces above does not create a persistence path.

The real implementation must account for the storage module's rules: how new entities are detected, insert vs. update, return values, transactions, callbacks, and auditing. Those rules cannot be inferred solely from Commons' precedence mechanism.

### 6.2. Do not call back into the repository itself to "fall through to the base layer"

A dangerous design is injecting `ProductRepository` into `CustomizedSaveImpl` and calling:

```java
// Not how to call the base implementation:
return productRepository.save(entity);
```

A call going back into the same repository proxy can route right back to the very fragment handling `save`, causing recursion. Depending on wiring, injecting the repository backward can also cause a circular dependency during bean initialization.

If you need to extend the base implementation across many repositories, look at the storage module's custom base repository mechanism, such as configuring `repositoryBaseClass` in modules that support it. If you need a specialized operation, use a collaborator or store-specific API inside the fragment. Both approaches require a clear delegation path; fragment ordering provides no "call next implementation" command.

### 6.3. Overriding one method does not cover all write operations

Replacing `save(...)` does not mean every other write method will pass through that check. For example, do not assume the base implementation's `saveAll(...)` calls back through the proxy to reach your custom `save(...)`.

If a rule must apply across all write paths, list the APIs that need coverage and choose the appropriate implementation layer. For entity auditing or callbacks, inspect the actual capabilities and corresponding configuration of your storage module.

## 7. Finding implementations and selecting methods are two different tasks

Two groups of issues are easily confused:

| Issue category | Example | Appropriate handling |
| --- | --- | --- |
| Implementation discovery or registration | Fragment is not recognized due to wrong name or discovery scope | Check postfix convention, package, and repository configuration |
| Multiple candidates for the same fragment | Multiple implementation classes or beans could be selected at startup | Clarify bean names or register implementations via supported configuration |
| Multiple composed fragments provide the same method | Two fragments both declare `labelFor(Long)` | Inspect declaration order or redesign the API |
| Incompatible Java declarations | Same signature with incompatible return types | Fix the method contract so the code compiles |

Do not use `@Primary` or `@Order` as a mechanism to change method resolution order among already-composed fragments. Those annotations serve roles in other Spring contexts; they do not replace the composition rules under discussion.

Similarly, renaming an implementation class to `AFirstImpl` does not put it at the top of composition. Implementation names relate primarily to locating and registering fragments, whereas the order of recognized fragments is tied to the repository declaration.

Do not attach `@Query` merely to choose between two custom fragments with overlapping methods. Clarify the fragment contracts and composition first; annotated query capabilities depend on the storage module and the corresponding query execution path.

## 8. Designing to reduce dependence on order

### 8.1. Two distinct business meanings: use two names

If both the administrative label and customer label need to be usable, design clearer contracts:

```java
public interface AdministrativeLabel {
    String administrativeLabelFor(Long id);
}

public interface CustomerLabel {
    String customerLabelFor(Long id);
}
```

Callers select the intended meaning directly:

```java
String internal = productRepository.administrativeLabelFor(7L);
String external = productRepository.customerLabelFor(7L);
```

The repository now exposes two distinct capabilities. Reordering the two interfaces does not alter selection between them because they no longer compete for the same method.

### 8.2. Same contract, multiple strategies: compose the needed strategy

If two implementations are alternative ways to fulfill the same contract, each repository should receive its desired strategy via explicit configuration or composition. There is no need to pile every strategy into the same repository and rely on order to shadow the rest.

For example, a repository for one context composes only the customer label fragment; a repository for the administrative context uses the other fragment. The exact split depends on application architecture, but the choice should be intentional.

### 8.3. Intentionally replacing a base method: document the contract clearly

If signature overlap is intentional, such as replacing `save`, document:

- Input preconditions and exceptions that may be thrown.
- The actual data persistence path used.
- Return values and behavior for new or existing entities.
- Related methods covered, such as whether `saveAll` is also handled.
- Limits by repository type and storage module.

This helps maintainers distinguish an intentional customization from two fragments accidentally sharing the same name.

## 9. Verifying at the actual repository proxy level

A unit test directly instantiating `new AdministrativeLabelImpl()` only verifies that class's logic. It does not verify that Spring Data found the fragments, composed them in the right order, and dispatched calls as intended.

With the example where `AdministrativeLabel` comes first, you need a test using a real repository proxy under appropriate configuration. The snippet below illustrates what to assert in a Spring Boot project with domain and store configured:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class ProductRepositoryCompositionTest {

    @Autowired
    ProductRepository repository;

    @Test
    void usesAdministrativeFragmentForDuplicateMethod() {
        assertEquals("admin:7", repository.labelFor(7L));
    }
}
```

This is an example of testing composition in an application environment, not a standalone test needing only Spring Data Commons. The project must include dependencies and configuration for the actual storage module. You can use an appropriate test slice instead of `@SpringBootTest` if that slice loads the repository and fragments under test.

When verifying an overlapping-signature case, confirm meaningful behaviors:

1. The repository initializes successfully and fragments are recognized.
2. Calls through the repository proxy reach the prioritized fragment.
3. Later fragments are not invoked as an implicit fallback.
4. If the order is intentionally changed, behavioral expectations are updated accordingly.
5. If overriding CRUD, data operations and return contracts remain valid for the module in use.

There is no need to test ordering by inspecting bean names or startup log order. Those signals do not prove which implementation handles calls through the proxy.

## 10. Diagnosing when results differ from expectations

Work from the error closest to the contract instead of repeatedly shuffling interface order:

1. **Does the code compile?** If the error involves return types, generics, or default methods, resolve Java rules first.
2. **Does the repository initialize?** If not, inspect fragment implementations, naming conventions, and dependency injection. Do not assume Spring Data recognized a method as custom just because an interface declared it.
3. **Do the methods truly share the same contract?** Compare names, parameter types, generics, and return type compatibility. `labelFor(Long)` and `labelFor(String)` are two distinct overloads.
4. **Which custom fragments provide the method together?** Read the declaration order on the repository, including when inherited through intermediate interfaces. With complex intermediate hierarchies, flatten a minimal case to verify instead of guessing from class names.
5. **Are you confusing overriding with delegating?** The prioritized fragment does not automatically call the base implementation or the next fragment.
6. **Does the call pass through the proxy?** Calling an implementation directly or calling internally within an object may bypass the dispatch path under inspection.
7. **Does the expectation belong to the storage module's capabilities?** Commons provides abstraction and composition; it does not turn every store into JPA or make all persistence behaviors uniform.

For example, if you expected `"customer:7"` but received `"admin:7"`, first check whether `AdministrativeLabel` appears before `CustomerLabel`. If you expected two different labels depending on which superinterface a reference was cast to, the issue lies in contract design: you need two method names or two separate collaborators.

## 11. Self-practice exercises

Using a Spring Data application with a configured data store, create two fragments with the same `String labelFor(Long id)` method as in the example:

1. Place the administrative fragment first and verify the `"admin:7"` result through the repository proxy.
2. Swap the order so the customer fragment comes first and verify the `"customer:7"` result.
3. Have the earlier fragment throw an exception when `id` is `null`; observe that the later fragment does not automatically take over.
4. Rename the two contracts to `administrativeLabelFor` and `customerLabelFor`; confirm callers can choose both behaviors explicitly.
5. If trying to override `save`, specify the exact persistence path and test `saveAll` separately; do not infer that one customization covers every write API.

The target outcome is being able to explain all three decision layers: **which contracts Java permits**, **which fragment Spring Data selects**, and **how the selected implementation executes the data operation**. Understanding these three layers lets you use repository fragments intentionally and prevents interface ordering from becoming an accidental business rule.