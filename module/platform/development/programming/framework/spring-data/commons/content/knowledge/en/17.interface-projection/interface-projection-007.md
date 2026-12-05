# Projection proxies and the value mapping process

In the **Projection interface** chapter of the **SPRING_DATA_COMMONS** module, a repository method can return an interface consisting only of getters, even though the application does not write an implementing class for that interface. Spring Data provides a proxy creation mechanism to connect the interface contract to the source data.

This lesson explains the path of a value from a query result to a getter: where the source data is prepared, how the proxy looks up properties, when type conversion is needed, and why a getter can return null or throw a mapping error. Query details still belong to the store module; do not assume every datastore returns the same intermediate result structure.

## 1. Two kinds of proxies to distinguish

Consider a `Person` domain type mapped in the application, with properties `id`, `firstName`, `lastName`, and `email`. Declare a contact view:

```java
import java.util.Optional;

public interface ContactView {

    Long getId();

    String getFirstName();

    String getLastName();

    Optional<String> getEmail();

    default String getDisplayName() {
        return getFirstName() + " " + getLastName();
    }
}
```

A repository can use that type in a query method, if the store supports it:

```java
import java.util.List;

import org.springframework.data.repository.Repository;

public interface PersonRepository extends Repository<Person, Long> {

    List<ContactView> findByLastName(String lastName);
}
```

In this example there are two distinct roles:

| Object | Which call does it receive? | Responsibility |
| --- | --- | --- |
| Repository proxy | `findByLastName("Nguyen")` | Coordinates execution of the query method |
| Projection proxy | `contact.getFirstName()` | Provides values according to the `ContactView` contract |

Spring Data creates the projection interface proxy at runtime and forwards calls to the target data. This model is described in [Interface-based Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces).

The application works with `ContactView`; there is no need for a developer-written `ContactViewImpl` class. Nor should you cast the result to `Person` to invoke entity behavior: the return type expresses a read view, not an entity-return contract.

## 2. The path from query to getter value

You can visualize the process using the following diagram:

```mermaid
flowchart LR
    A["Query method"] --> B["Result from store"]
    B --> C["Data source for projection"]
    C --> D["ContactView proxy"]
    D -->|"getFirstName()"| E["Read property or key"]
    E --> F["Adapt return type"]
    F --> G["Value for caller"]
```

The diagram separates two stages:

1. **Preparing the result:** the repository and store module execute the query, then prepare data that can serve as the projection source.
2. **Reading through the interface:** when the caller invokes a getter, the proxy handles the call against that source and returns a value matching the declaration.

Not every value has to be copied into fields of a DTO class the moment the proxy is created. In Commons' default proxy mechanism, calls are handled by interceptors with the source attached to the proxy. See [ProxyProjectionFactory](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/projection/ProxyProjectionFactory.java).

A simple getter backed by a map may just be an in-memory key lookup. If the source is an object with lazy properties, reading a property may still depend on the store's persistence context. Therefore, "getter runs later" does not mean "every getter runs a query," nor does it guarantee "getters never perform I/O."

### Projection sources can take different shapes

| Source | How to interpret it |
| --- | --- |
| A domain object or bean | The projection getter reads the corresponding property on the object |
| A `Map<String, Object>` | The property name identifies the key to read |
| An intermediate result adapted by the store module | The store prepares an appropriate structure before creating the projection |

For example, Spring Data JPA typically uses `Tuple` queries to back interface proxies. That is a mechanism of the JPA module, not a requirement that every Spring Data store must provide a `Tuple`. See [Using Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html#projections.jpa).

## 3. Observing the mechanism with `ProjectionFactory`

To separate the proxy mechanism from querying, you can create a projection from an existing map. The public `SpelAwareProxyProjectionFactory` API supports creating a projection from an interface type and a source object. See [SpelAwareProxyProjectionFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/SpelAwareProxyProjectionFactory.html).

The snippet below uses `ContactView` declared earlier, assuming the types reside in the same package and Spring Data Commons is on the dependency classpath:

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.data.projection.ProjectionFactory;
import org.springframework.data.projection.SpelAwareProxyProjectionFactory;

public final class ProjectionMappingDemo {

    public static void main(String[] args) {
        Map<String, Object> values = new HashMap<>();
        values.put("id", 7L);
        values.put("firstName", "Linh");
        values.put("lastName", "Nguyen");
        values.put("email", null);

        ProjectionFactory factory =
                new SpelAwareProxyProjectionFactory();

        ContactView view =
                factory.createProjection(ContactView.class, values);

        System.out.println(view.getId());          // 7
        System.out.println(view.getFirstName());   // Linh
        System.out.println(view.getDisplayName()); // Linh Nguyen
        System.out.println(view.getEmail());       // Optional.empty
    }
}
```

The comments describe expected values from the sample data. This snippet does not open a database connection and does not prove that a repository query selects the right fields.

Tracing the `view.getFirstName()` call:

| Step | Information used | Result in example |
| --- | --- | --- |
| Identify accessor | Getter name `getFirstName` | Property `firstName` |
| Read map source | Key `firstName` | String `"Linh"` |
| Check return type | Getter declares `String` | Type already matches |
| Return to caller | Adapted value | `"Linh"` |

The map-reading mechanism uses the property name to look up the value in the map; see [MapAccessingMethodInterceptor](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/projection/MapAccessingMethodInterceptor.java).

### Comparing with a bean source

If the source is a bean, the accessor call is routed to bean property reading; the default implementation supports field access fallback. See [PropertyAccessingMethodInterceptor](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/projection/PropertyAccessingMethodInterceptor.java).

In both cases, what remains essential is a clear relationship between the getter and the source data. The proxy does not guess that `getFirstName()` should read a completely different property name such as `givenName`.

## 4. Property names, aliases, and missing data

With the plain map source in the example:

| Getter | Property to look up | Corresponding key |
| --- | --- | --- |
| `getId()` | `id` | `"id"` |
| `getFirstName()` | `firstName` | `"firstName"` |
| `getLastName()` | `lastName` | `"lastName"` |
| `getEmail()` | `email` | `"email"` |

If the map only has a `first_name` key and no `firstName` key, do not expect the plain map mechanism to convert snake_case to camelCase automatically. A store module may have its own adaptation step, but that is a separate contract to verify per store and query type.

### Alias example in a JPA query

With a JPA entity named `Person` and the properties listed above, you can select values with explicit aliases:

```java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface JpaContactRepository extends Repository<Person, Long> {

    @Query("""
            select p.id as id,
                   p.firstName as firstName,
                   p.lastName as lastName,
                   p.email as email
            from Person p
            where p.lastName = :lastName
            """)
    List<ContactView> findContactsByLastName(
            @Param("lastName") String lastName);
}
```

This example uses a text block, suitable for Java 17 or later. The expressions are JPQL entity properties; they are not physical column names. The aliases describe the output names used to match the getters.

This is a Spring Data JPA-specific example. For native queries, document queries, or other modules, check their corresponding mapping and alias rules.

### Do not confuse a null value with a missing alias

A map with key `email` mapped to null and a map lacking key `email` altogether both yield `map.get("email") == null`. Therefore, getting `Optional.empty()` from the getter is not enough to conclude the source data truly has no email.

When diagnosing, distinguish between:

- The query selected the right value, and the stored value is null.
- The query selected the wrong alias or did not supply the value.
- The adaptation step between store results and the projection source is misaligned.

A null-safe wrapper does not replace checking the mapping contract.

## 5. Adapting return types and nullable wrappers

After reading the source value, the projection mechanism must reconcile it with the method's return type. If the type already matches, it can be used directly; other cases may require a converter, nested projection, or collection handling. There is no guarantee that every pair of types can be converted. See [ProjectingMethodInterceptor](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/projection/ProjectingMethodInterceptor.java).

An easy-to-control contract keeps types compatible right from the source:

| Expected source value | Appropriate getter in example | Meaning |
| --- | --- | --- |
| `Long` | `Long getId()` | Identifier |
| `String` | `String getFirstName()` | Name |
| `String` or null | `Optional<String> getEmail()` | Optional contact info |
| An address object | `AddressView getAddress()` | Nested view |

Do not rely on type conversion to mask an undefined contract. For example, an aggregate query may return a numeric type different from the numeric type declared on the getter. Determine the actual type per store/provider rather than assuming every number converts safely to `Long`.

### `Optional` on a getter vs. `Optional` on a repository method

The following two declarations handle two different levels of missing data:

```java
// A found person might not have an email.
Optional<String> getEmail();

// The query might not find anyone.
Optional<ContactView> findContactById(Long id);
```

For getters, a non-null source value is represented by a present wrapper; a null source value is represented by an empty wrapper among supported nullable wrappers. See [Nullable Wrappers](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.nullable-wrappers).

If the repository returns `Optional<ContactView>`, a result where the person exists without an email looks like:

```text
Optional containing ContactView
    -> getEmail()
    -> Optional.empty()
```

That is not the "person not found" state.

### Primitive getters require non-null sources

If a property can be missing, a primitive getter such as `long` or `boolean` cannot represent null. Errors can occur when calling the getter if the source violates the contract.

Choose among:

- A mandatory value guaranteed by the source.
- A reference type with a clear null contract.
- A nullable wrapper supported by Spring Data.

Do not substitute a default like 0 just to hide a mapping error. A missing identifier and an identifier equal to 0 are two different states.

## 6. Nested projections: mapping child objects

Extend the example with an address view:

```java
public interface AddressView {

    String getCity();
}
```

```java
public interface ContactWithAddressView extends ContactView {

    AddressView getAddress();
}
```

Put an address source in the map, then create the extended projection. This snippet continues using the `values` and `factory` variables from the example in section 3:

```java
values.put("address", Map.of("city", "Da Nang"));

ContactWithAddressView contact =
        factory.createProjection(
                ContactWithAddressView.class,
                values);

String city = contact.getAddress().getCity();
// Expected value: "Da Nang"
```

The access path has two levels:

```text
ContactWithAddressView.getAddress()
    -> property "address"
    -> address source
    -> AddressView

AddressView.getCity()
    -> property "city" of the address source
    -> "Da Nang"
```

If the child object does not yet satisfy the required interface type, the projection mechanism can create a proxy for the child object. If the value already matches the required type, creating an extra proxy should not be assumed mandatory.

Getters returning collections should also declare an explicit element type, such as `List<AddressView>` when supported by the source and store. The generic type describes how to project each element; a raw `List` loses this information.

### Parent nulls still need to be handled

If `address` is null, do not chain directly:

```java
contact.getAddress().getCity();
```

With a contract allowing a null address, read the value once and handle it explicitly:

```java
AddressView address = contact.getAddress();

String city = address == null
        ? "No address"
        : address.getCity();
```

The fallback string is a display choice in the example, not a value generated by the proxy. If `city` can also be null, the consumer must define handling for it separately.

A nested projection only describes how to view a child object. It does not guarantee the store reads only the `city` field, nor that a lazy association remains accessible outside the persistence context.

## 7. Default methods and SpEL follow different branches

### Default methods compute from existing getters

In `ContactView`, `getDisplayName()` has a Java method body:

```java
default String getDisplayName() {
    return getFirstName() + " " + getLastName();
}
```

When this method is invoked, the proxy executes the default method; inner getter calls continue to be resolved through the projection. No `displayName` key is needed in the example's map.

Therefore, when the display name is wrong, check both inputs `firstName` and `lastName`. Do not immediately conclude the projection lacks a `displayName` property.

### Methods with `@Value` evaluate expressions

Another interface can declare a computed value with SpEL:

```java
import org.springframework.beans.factory.annotation.Value;

public interface ExpressionNameView {

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getDisplayName();
}
```

With a SpEL-capable factory, methods annotated with an expression are routed through the expression evaluation branch. `target` is the source object; methods without expressions fall through to standard accessor handling. See [SpelEvaluatingMethodInterceptor](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/projection/SpelEvaluatingMethodInterceptor.java).

If the expression references a Spring bean, the factory also needs a context capable of resolving that bean. Manually instantiating a factory in an example does not mean all application beans are automatically available to it.

Keep projection computations small and easy to understand. Do not treat a method that has only a declaration—without a source property, a default body, or a supported evaluation mechanism—as something that can run arbitrary logic automatically.

### Closed/open relates to input analysis capability

A projection requiring only known properties can be analyzed to determine which input values must be supplied. A projection using SpEL to access the source arbitrarily does not share this characteristic.

Remember that these are two distinct matters: the factory can create a proxy with computed methods, while whether a store module can optimize a query for that projection is a separate question.

## 8. Metadata, caching, and when errors surface

`ProjectionInformation` provides the projection type, input properties, and closed-projection status. See [ProjectionInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/projection/ProjectionInformation.html).

You can inspect input property names using the public API:

```java
import java.beans.PropertyDescriptor;

List<String> inputs = factory
        .getProjectionInformation(ContactView.class)
        .getInputProperties()
        .stream()
        .map(PropertyDescriptor::getName)
        .sorted()
        .toList();
```

The snippet above requires importing `java.util.List` and uses Java 17 or later for `Stream.toList()`. It reads metadata from the interface, does not read customer data, and does not verify a query's actual aliases.

The factory may cache type metadata and method handling information. Do not infer from this that row values or every getter's results are cached as a snapshot.

### Mutable sources can change read values

With the mutable map source in the example:

```java
String before = view.getFirstName(); // Linh

values.put("firstName", "Mai");

String after = view.getFirstName();  // Mai
```

The getter reads the map source again on the next call, so the lack of setters on the proxy does not make the backing map immutable. This is a direct consequence of how keys are read in the example; do not generalize it into a promise that every store source has the same update behavior.

If you need to freeze data before returning it outward, construct a DTO/record from the getters at the desired moment:

```java
public record ContactSnapshot(
        Long id,
        String firstName,
        String lastName,
        String email) {

    public static ContactSnapshot from(ContactView view) {
        return new ContactSnapshot(
                view.getId(),
                view.getFirstName(),
                view.getLastName(),
                view.getEmail().orElse(null));
    }
}
```

All values in this record are `Long` or `String`, suitable for a snapshot example. Converting to a DTO executes no new query, though it still invokes the active getters; if a getter fails, the DTO mapping step will surface that failure.

### Creating a proxy does not prove every getter is valid

An error can surface at different points in time:

| Moment | Example issue |
| --- | --- |
| Query parsing or execution | Invalid query property, malformed query |
| Adapting store results | Result shape violates contract |
| Proxy creation or metadata analysis | Target type is not an interface for the factory in use, invalid expression |
| Getter invocation | Property unreadable, value cannot be converted to declared type |
| Nested getter invocation or response mapping | Null address, lazy source no longer accessible |

Therefore, merely checking that a list is non-empty or an object is non-null is not enough to validate a projection contract.

## 9. Diagnosing layer by layer

Suppose the UI displays names while emails are always blank. Before editing the interface, inspect the following layers in order:

1. **Query contract:** what type is the query returning and does it select `email`?
2. **Source data:** is `email` actually null or does it contain a value?
3. **Mapping names:** does the property or alias correspond to `email`?
4. **Value type:** is the source value compatible with `String` inside `Optional`?
5. **Consumption:** is the caller reading the right getter and handling the wrapper properly?

Diagnostic guide for common symptoms:

| Symptom | What to check first |
| --- | --- |
| String getter unexpectedly returns null | Key/property/alias and actual data |
| `Optional.empty()` despite source having data | Whether the adapted source has the right name and value |
| Type error when calling a numeric getter | Actual numeric type from the query/provider |
| Default method produces wrong result | Input getters and the Java logic itself |
| SpEL error | Property names in the expression and resolution context |
| Nested getter error | Whether the parent value is null; what the child object's type is |
| Error appears only when building response | Which getter the mapper or serializer invoked at that point |

Do not fix errors by casting the proxy to an entity or adding getters for every entity property. Fixes should address the layer causing the contract mismatch.

Also never use generated proxy class names, numeric suffixes in class names, or `toString()` output as a data contract. For display, mapping, or business comparisons, use the declared getters and identifiers.

## 10. Practice tracing the value path

Use the map example in this lesson to explain and observe the following cases in a project with the appropriate dependencies:

1. Create `ContactView` and read `id`, names, and email; trace the source of each value.
2. Rename key `firstName` to `first_name` in the plain map and identify which layer no longer matches.
3. Compare a present email, a null email, and a missing `email` key; explain the limitation of looking solely at `Optional.empty()`.
4. Add a nested address via a map, read the city, then handle the case where there is no address.
5. Modify the name in the map after creating the proxy; compare re-reading the proxy against a previously created `ContactSnapshot`.
6. Inspect the projection's metadata and distinguish it from the data of a result row.
7. When applying to a real repository, identify what source structure the store module supplies and what alias/type contract the query has.
8. Distinguish errors during query execution from errors that appear only when a getter is invoked.

The examples and commented values in this lesson illustrate the mechanism, not test execution reports. The goal is to trace the chain **query → source → proxy → accessor → value**, while accurately distinguishing Commons' responsibilities from the adaptations performed by each store.
