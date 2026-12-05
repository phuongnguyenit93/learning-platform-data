# Creating Composed Annotations with `@KeySpace`, `@Persistent`, and `@AliasFor`

In Spring Data KeyValue, a keyspace defines a logical group containing entities of the same type or purpose. Normally, an entity class declares its keyspace using the `@KeySpace` annotation:

```java
@KeySpace("customers")
public class Customer {
    // ...
}
```

When multiple entities must follow the same convention, repeating the keyspace name on every class can introduce inconsistencies and make maintenance harder. Spring supports creating **composed annotations** to encapsulate shared metadata. You can create business-domain annotations such as `@CustomerKeyspace` or `@DomainKeyspace` by combining `@KeySpace`, `@Persistent`, and `@AliasFor`.

It is important to understand each annotation's role:

- `@Persistent` is Spring Data Commons metadata indicating that a type is treated as a persistent entity.
- `@KeySpace` is a Spring Data KeyValue annotation to declare the keyspace name for an entity. This annotation is built on Spring Data's persistent metadata.
- `@AliasFor` from Spring Framework links an attribute in a custom annotation to an attribute of a meta-annotation (an annotation placed on the custom annotation), allowing users to supply the value from the outer annotation.

A properly designed composed annotation keeps entity code concise and consistent while still letting Spring Data read keyspace metadata.

## 1. Distinguishing `@Persistent`, `@KeySpace`, and `@AliasFor`

### 1.1. `@Persistent`: Entity Identification Metadata

`@Persistent` belongs to the `org.springframework.data.annotation` package. It is general-purpose metadata in Spring Data used to mark a data type as a persistent entity participating in the mapping system.

`@Persistent` does not select a database, create tables, or store data by itself. It provides metadata to the mapping infrastructure. How that metadata is subsequently interpreted depends on the Spring Data module and the store in use.

### 1.2. `@KeySpace`: KeyValue Data Grouping Metadata

`@KeySpace` belongs to the `org.springframework.data.keyvalue.annotation` package. This annotation associates a keyspace name with an entity. For example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}
```

In the example above, `customers` is the keyspace and `id` is the identifier of each entity. You can view the keyspace and ID pair as the record's logical identifier:

```text
("customers", "cus-001")
("customers", "cus-002")
("orders",    "cus-001")
```

Two entities in two different keyspaces can share the same ID value while remaining in two distinct logical groups. A keyspace is neither an ID nor an ID generation mechanism.

`@KeySpace` is meta-annotated with `@Persistent`. Consequently, when Spring Data reads metadata of an entity carrying `@KeySpace`, it also receives the corresponding persistent information. The keyspace value is linked to persistent metadata via annotation aliasing.

### 1.3. `@AliasFor`: Bridging Composed Annotation Attributes

`@AliasFor` belongs to the `org.springframework.core.annotation` package. It declares that an attribute of an annotation has an alias relationship with another attribute.

When creating a composed annotation, you typically need a public attribute for users to specify the keyspace name. That attribute must be mapped to `KeySpace.value`:

```java
@AliasFor(annotation = KeySpace.class, attribute = "value")
String value() default "";
```

When a user writes `@DomainKeyspace("customers")`, Spring can merge the metadata and interpret the value `customers` as the `value` attribute on `@KeySpace`. As a result, persistent/keyspace metadata is read consistently.

## 2. Creating a Composed Annotation That Configures Keyspace

The example below creates a `@DomainKeyspace` annotation so entities declare their keyspace using a business-domain attribute name:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.core.annotation.AliasFor;
import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace
public @interface DomainKeyspace {

    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String value() default "";
}
```

Key components:

| Component | Meaning |
|---|---|
| `@Target(ElementType.TYPE)` | Allows placing the annotation only on entity types (classes, interfaces, or valid Java type targets) |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains the annotation at runtime so Spring can read metadata via reflection |
| `@Documented` | Includes the annotation in the Javadoc of annotated types |
| `@KeySpace` | Inherits Spring Data's keyspace and persistent metadata |
| `@AliasFor(...)` | Links `DomainKeyspace.value` to `KeySpace.value` |

You can apply the new annotation on an entity:

```java
package com.example.keyvalue.customer;

import org.springframework.data.annotation.Id;
import com.example.keyvalue.annotation.DomainKeyspace;

@DomainKeyspace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

The `Customer` class does not need to repeat `@KeySpace("customers")`. `@DomainKeyspace` supplies that metadata through `@KeySpace` and the declared alias.

If another entity uses the `orders` keyspace, the same annotation can be reused:

```java
@DomainKeyspace("orders")
public class Order {
    // ID and order properties
}
```

This approach fits well when entities share a common annotation convention yet each type still needs its own keyspace.

## 3. Naming the Attribute Expressively Instead of Using `value()`

A custom annotation does not have to use a `value` attribute. You can name it `keyspace` to make the source code easier to read:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.core.annotation.AliasFor;
import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace
public @interface StoreInKeyspace {

    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String keyspace() default "";
}
```

Usage:

```java
@StoreInKeyspace(keyspace = "customers")
public class Customer {
    // ...
}
```

Now readers immediately see that the configured value is the keyspace name. The `keyspace` attribute must still have a type and default value compatible with the meta-attribute it aliases.

Choose a single consistent naming style within a project. If the annotation is primarily used on entities, `@DomainKeyspace("customers")` is concise; if there are multiple configuration attributes, `keyspace = "customers"` is usually easier to read.

## 4. Alias Relationships Among the Three Annotations

The metadata chain can be illustrated as follows:

```mermaid
flowchart TD
    A["@DomainKeyspace(value = 'customers')"]
    B["@KeySpace(value = 'customers')"]
    C["@Persistent(value = 'customers')"]
    D["Spring Data mapping metadata"]
    E["Entity belongs to keyspace customers"]

    A -->|"@AliasFor"| B
    B -->|"alias metadata"| C
    C --> D
    D --> E
```

This is the view at the merged metadata level. The custom annotation aliases to `KeySpace.value`; `@KeySpace` in turn provides the persistent metadata relationship. The application does not need to manually read the annotation via reflection to assign the keyspace name when using Spring Data's corresponding mapping infrastructure.

Keep in mind that `@AliasFor` does not automatically create relationships between any two annotations that happen to share an attribute name. You must explicitly declare the target meta-annotation and target attribute. If you only write `String value()` in a custom annotation without an alias, that value belongs solely to the custom annotation; Spring will not infer it as `KeySpace.value`.

## 5. Do You Need to Place `@Persistent` Directly on the Custom Annotation?

When a custom annotation is meta-annotated with `@KeySpace`, you normally do not need to also place `@Persistent` directly on it. `@KeySpace` already carries Spring Data's persistent metadata.

Recommended example:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@KeySpace
public @interface DomainKeyspace {
    @AliasFor(annotation = KeySpace.class, attribute = "value")
    String value() default "";
}
```

Adding both `@Persistent` and `@KeySpace` to the same annotation can create multiple metadata paths to the same annotation type. It is unnecessary for declaring a keyspace and can make it harder for readers to tell where the value comes from.

If the goal is solely to mark a persistent type with general metadata without declaring a keyspace, you can create a separate composed annotation on `@Persistent`. However, that annotation does not replace `@KeySpace` when the application needs a Spring Data KeyValue keyspace name.

## 6. Using a Composed Annotation That Fixes a Single Keyspace

Some business domains have a fixed keyspace. In that case, there is no need to expose an alias attribute. You can create a specialized annotation:

```java
package com.example.keyvalue.annotation;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.data.keyvalue.annotation.KeySpace;

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@KeySpace("customers")
public @interface CustomerEntity {
}
```

Entity using the annotation:

```java
@CustomerEntity
public class Customer {
    // ...
}
```

With this approach, the keyspace is always `customers`. `@AliasFor` is unnecessary because callers are not meant to override that value. This is a good option when creating a fixed stereotype annotation for a specific entity type.

Comparing the two approaches:

| Approach | Has Alias Attribute? | When Suitable? |
|---|---:|---|
| `@DomainKeyspace("customers")` | Yes | Multiple entities share one annotation but have different keyspaces |
| `@CustomerEntity` | No | The keyspace is fixed for a specific entity type |

Do not create a dedicated fixed annotation for every entity if keyspace names change frequently or there are many entity types. In such cases, a general annotation with an alias is easier to scale.

## 7. Using the Entity with `KeyValueRepository`

A composed annotation only declares metadata for the entity. To operate on data via a repository, you still need to enable the appropriate repository infrastructure. For Map repositories, the configuration can look like this:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue")
public class KeyValueConfiguration {
}
```

Repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Service using the repository:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(String name, String email) {
        Customer customer = new Customer(
                UUID.randomUUID().toString(),
                name,
                email
        );

        return repository.save(customer);
    }
}
```

Processing flow:

1. Spring scans repositories in the configured package.
2. The mapping infrastructure reads `Customer` metadata.
3. `@DomainKeyspace` is merged with `@KeySpace` and `@Persistent`.
4. The keyspace name `customers` is used when the adapter organizes the entity.
5. The entity's ID identifies the record inside that keyspace.

The keyspace name is logical metadata. With the Map adapter, data is kept in an in-memory Map structure inside the JVM. A composed annotation does not create a database, does not create physical tables, does not auto-generate IDs, and does not make data durable after the process stops.

## 8. Reading Merged Metadata in Tests

When developing a composed annotation, verify that Spring sees the expected keyspace value. You can use Spring Framework's merged annotation API to check metadata:

```java
import org.junit.jupiter.api.Test;
import org.springframework.core.annotation.MergedAnnotation;
import org.springframework.core.annotation.MergedAnnotations;
import org.springframework.data.keyvalue.annotation.KeySpace;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DomainKeyspaceAnnotationTest {

    @Test
    void exposesKeySpaceMetadata() {
        MergedAnnotation<KeySpace> annotation =
                MergedAnnotations.from(Customer.class)
                        .get(KeySpace.class);

        assertEquals("customers", annotation.getString("value"));
    }
}
```

This test confirms that `Customer` exposes `KeySpace` metadata with the value `customers` through the composed annotation. It verifies exactly what is needed at the annotation level, independent of data persistence.

If using an older Spring Framework version or if the merged annotation API differs, use the metadata inspection API supported in that version. The project should manage Spring Framework and Spring Data versions according to the same compatibility matrix.

In addition to metadata checks, include repository tests that save and read back the entity to confirm the full mapping and adapter work together. Annotation tests do not replace storage tests.

## 9. Rules and Limitations of `@AliasFor`

When declaring aliases between a custom annotation and a meta-annotation, follow these conditions:

- The alias attribute must have a return type compatible with the target attribute. For example, `String` aliases with `String`.
- The default values of both attributes must be compatible according to Spring `@AliasFor` rules.
- The target annotation name must match the meta-annotation placed on the composed annotation.
- The target attribute name must exist on the meta-annotation.
- The custom annotation must be retained at runtime so Spring can read metadata.
- Keep the meta-annotation structure simple, avoiding unnecessary layers of aliases.

Error example: aliasing the wrong target annotation:

```java
@AliasFor(annotation = Persistent.class, attribute = "keyspace")
String value() default "";
```

If `Persistent` does not have a `keyspace` attribute, the alias configuration is invalid. In the `@DomainKeyspace` example, the correct target attribute is `KeySpace.value`.

Another error is declaring `String keyspace()` while writing `@AliasFor(annotation = KeySpace.class, attribute = "name")` when `KeySpace` does not declare `name`. Spring can detect such errors when parsing annotation metadata; always read the full root cause rather than randomly renaming attributes.

If a composed annotation has multiple attributes aliasing to the same meta-annotation, design the alias relationships according to Spring's rules and avoid letting multiple attributes control the same value without a clear reason.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `@Persistent` creates a keyspace by itself | `@Persistent` marks persistent metadata; `@KeySpace` provides keyspace metadata |
| Simply declaring a `value` attribute makes Spring infer the keyspace | You must use `@AliasFor` to link the composed annotation attribute to the meta-annotation |
| `@AliasFor` creates a database or table | It only describes alias relationships between annotation attributes |
| A composed annotation automatically enables repositories | You still need to configure the corresponding repositories or templates |
| `@KeySpace` generates IDs | IDs must be supplied by an appropriate mechanism; `@Id` only marks the identifier field |
| A keyspace is a physical table name | A keyspace is a logical group; the adapter/backend determines the representation |
| Using the Map adapter makes data durable automatically | The Map adapter stores in JVM memory and data is lost when the process stops |

## 11. When Should You Create a Composed Annotation?

Create a composed annotation when:

- Multiple entities must follow the same metadata convention.
- Keyspace names need to be configured in a clear, centralized style.
- The project wants to use domain terminology instead of infrastructure annotations on every entity.
- Entity marking needs to be standardized across multiple packages or modules.
- You want to adjust metadata representation in one place without editing every entity.

There is no need to create a composed annotation if the project only has one or two entities and `@KeySpace` directly is already clear enough. A composed annotation should also not obscure important rules that make it hard for readers to tell where an entity is stored.

A maintainable convention is to use `@DomainKeyspace` for configurable keyspaces, use a specialized annotation such as `@CustomerEntity` when the keyspace is fixed, and use `@AliasFor` only on attributes that genuinely need to map to meta-annotation metadata.

## 12. Implementation Checklist

Before introducing a custom annotation into a project, confirm:

1. The annotation is placed in a shared package and has a name reflecting its exact meaning.
2. `@Retention(RetentionPolicy.RUNTIME)` is declared.
3. `@Target(ElementType.TYPE)` matches where entities will apply it.
4. The custom annotation is meta-annotated with `@KeySpace`.
5. The configuration attribute is accurately aliased to `KeySpace.value`.
6. `@Persistent` is not redundantly added if `@KeySpace` already provides persistent metadata.
7. Merged annotation tests confirm the expected keyspace value.
8. Repository tests confirm the mapping and adapter save/read entities properly.
9. The actual adapter is identified and where data is stored is understood.
10. Spring Framework and Spring Data version compatibility has been verified.

Composed annotations help standardize entity metadata and reduce repetition in source code. When combining `@KeySpace`, `@Persistent`, and `@AliasFor` properly, an application can name keyspaces in business-domain language while retaining Spring Data's entity discovery capabilities. Always verify merged metadata and repository behavior to ensure the new annotation is actually picked up by the mapping infrastructure.
