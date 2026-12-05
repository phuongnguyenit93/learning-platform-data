# Role of the mapKeyValueTemplate Bean Name and keyValueTemplateRef

In Spring Data KeyValue, `KeyValueTemplate` is the component that provides operations for accessing a key–value store, while `KeyValueAdapter` performs reads and writes against the backend. When enabling Map repositories, Spring Data needs to know which template bean the repositories should use. Two names commonly seen in configuration are `mapKeyValueTemplate` and the `keyValueTemplateRef` attribute of `@EnableMapRepositories`.

`mapKeyValueTemplate` is typically an application-chosen bean name for a `KeyValueTemplate` backed by `MapKeyValueAdapter`. `keyValueTemplateRef` is the attribute declaring the bean name that the repository configuration will reference. These two values must point to the same bean. The name `mapKeyValueTemplate` is not a special name that the framework automatically looks up in every case; it only has effect when a bean is registered under that name and the repository configuration references the exact same name.

## 1. Where Does the Template Bean Sit in the Access Flow?

Repositories provide the API for the business layer. Repository implementations use `KeyValueOperations`, and `KeyValueTemplate` is an implementation of that contract. The template receives a `KeyValueAdapter` to execute storage operations.

With the Map adapter, the relationship among components can be visualized as follows:

```mermaid
flowchart TD
    A[Application service] --> B[Repository proxy]
    B --> C[KeyValueOperations]
    C --> D[mapKeyValueTemplate bean]
    D --> E[MapKeyValueAdapter]
    E --> F[In-memory Map]
```

In Spring configuration, the template bean acts as the bridge between repositories and the adapter. `@EnableMapRepositories` registers the repository infrastructure; `keyValueTemplateRef` tells the infrastructure which template bean to use. Repositories then route operations such as `save`, `findById`, or `deleteById` through the specified template.

## 2. How Is the `mapKeyValueTemplate` Bean Name Created?

Spring registers methods annotated with `@Bean` as beans in the ApplicationContext. If no explicit name is given, the `@Bean` method name becomes the default bean name.

For example:

```java
@Configuration
public class MapKeyValueConfiguration {

    @Bean
    public KeyValueTemplate mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

In this example, the bean name is `mapKeyValueTemplate`, because that is the factory method name. You can declare an explicit name so the bean name does not depend on the method name:

```java
@Bean("mapKeyValueTemplate")
public KeyValueTemplate createMapTemplate() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
```

Both approaches create a bean with the same name. Explicit naming helps the repository configuration pick the right template, especially when the ApplicationContext contains multiple beans implementing `KeyValueOperations` or `KeyValueTemplate`.

## 3. `keyValueTemplateRef` Links Repositories to the Bean

`@EnableMapRepositories` provides the `keyValueTemplateRef` attribute to specify the template bean name that Map repositories will use. When the bean is named `mapKeyValueTemplate`, the configuration must reference that exact name:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "mapKeyValueTemplate"
)
public class MapKeyValueConfiguration {

    @Bean
    public KeyValueTemplate mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

The configuration can be read in two parts:

1. The `mapKeyValueTemplate()` method creates a `KeyValueTemplate` bean using `MapKeyValueAdapter` as its adapter.
2. `keyValueTemplateRef = "mapKeyValueTemplate"` instructs the Map repository infrastructure to retrieve the bean with that exact name to perform storage operations.

The string in `keyValueTemplateRef` is a bean name in the Spring container. It is not a class name, package name, repository method name, or keyspace name. When renaming the bean, update the corresponding reference.

## 4. How Do the Default Name `keyValueTemplate` and Custom Names Differ?

If `keyValueTemplateRef` is not specified, `@EnableMapRepositories` uses the default reference name `keyValueTemplate`. Thus, the following configuration uses the default bean name:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository"
)
public class DefaultMapConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Here, the method name `keyValueTemplate()` creates a bean named `keyValueTemplate`, matching the default reference. If the method is renamed to `mapKeyValueTemplate()` without declaring `keyValueTemplateRef`, repositories still look for the default name `keyValueTemplate`; a bean named `mapKeyValueTemplate` will not be selected automatically just because its type matches.

| Registered Bean Name | Repository Configuration | Binding Result |
|---|---|---|
| `keyValueTemplate` | `keyValueTemplateRef` omitted | Matches default name |
| `mapKeyValueTemplate` | `keyValueTemplateRef = "mapKeyValueTemplate"` | Matches explicit name |
| `mapKeyValueTemplate` | `keyValueTemplateRef` omitted | Does not match default name |
| `keyValueTemplate` | `keyValueTemplateRef = "mapKeyValueTemplate"` | Requested bean name not found |

Bean names are matched strictly against the registered string. Keep casing and spelling consistent across both the bean declaration and the reference attribute.

## 5. What Happens When the Reference Name Does Not Match?

When a repository configuration references a non-existent bean, Spring cannot finish creating the repository infrastructure. The error typically occurs during ApplicationContext initialization, before the application processes business requests.

For example, the configuration has:

```java
@EnableMapRepositories(
        keyValueTemplateRef = "mapKeyValueTemplate"
)
```

but only registers the bean:

```java
@Bean
public KeyValueTemplate keyValueTemplate() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
```

In this case, Spring has a bean named `keyValueTemplate`, while the repository configuration requests a bean named `mapKeyValueTemplate`. The two names are not automatically interchangeable. The fix is to rename the bean or update `keyValueTemplateRef` so both sides agree.

If the bean exists but does not have a type compatible with the template contract required by the repository, initialization can also fail. Therefore, verify both the bean name and its type. Merely renaming a bean to pass lookup is not enough if the bean does not fulfill the `KeyValueOperations`/`KeyValueTemplate` role.

## 6. Using Multiple Templates in the Same ApplicationContext

An application may need multiple repository groups, each tied to its own template and adapter. In such cases, explicit bean names and `keyValueTemplateRef` make the relationship clear.

Example of splitting configurations:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "customerMapTemplate"
)
class CustomerMapRepositoryConfiguration {

    @Bean
    KeyValueTemplate customerMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.session.repository",
        keyValueTemplateRef = "sessionMapTemplate"
)
class SessionMapRepositoryConfiguration {

    @Bean
    KeyValueTemplate sessionMapTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

This example illustrates how to bind each repository region to a separately named bean. When applying this pattern, ensure that each configuration scans the right repository packages, does not let two configurations register the same repository interface, and provides appropriate adapters and metadata for each entity group.

Each call to `new MapKeyValueAdapter()` creates a separate adapter. With the standard Map adapter, each adapter maintains its own Map state. Therefore, two templates using two separate adapters do not automatically share data. If they must share the same data store, configure them to share a suitable adapter or choose a backend with corresponding sharing semantics. Giving beans different names alone does not make two templates share data.

## 7. Distinguishing `keyValueTemplateRef`, `@Qualifier`, and `@Primary`

These three mechanisms solve related problems but are not complete substitutes for one another:

| Mechanism | Purpose | Where Commonly Used |
|---|---|---|
| `keyValueTemplateRef` | Specifies the template bean by name for the Map repository infrastructure | `@EnableMapRepositories` |
| `@Qualifier` | Selects a matching bean by qualifier during dependency injection | Constructor, field, or `@Bean` method parameters |
| `@Primary` | Marks the preferred bean when multiple candidates of the same type exist and an injection point omits a qualifier | Bean declarations in the ApplicationContext |

For example, `@Qualifier` can help a service choose a template when injecting directly:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStorageInspector {

    private final KeyValueOperations operations;

    public CustomerStorageInspector(
            @Qualifier("mapKeyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

Meanwhile, `keyValueTemplateRef` is specific to the repository registrar configuration. Marking `mapKeyValueTemplate` with `@Primary` does not automatically change the bean name string requested by `keyValueTemplateRef`. If this attribute points to a non-existent name, fix the reference name or the bean name itself.

## 8. Configuration Verification Checklist

When a repository fails to initialize or uses the wrong template, check in order:

1. Is the template bean registered in the ApplicationContext?
2. What is the actual bean name? If using the `@Bean` method name, does it match the referenced name?
3. Does `keyValueTemplateRef` point accurately to the intended bean? If this attribute is omitted, does a bean with the default name `keyValueTemplate` exist?
4. Does the referenced bean have type `KeyValueTemplate` or implement the `KeyValueOperations` contract required by repositories?
5. Does the template receive the proper `KeyValueAdapter` and required metadata configuration?
6. Does `basePackages` scan the right repository interfaces, and is it free from duplicate scanning by another configuration?
7. If multiple templates exist, does each repository group point to its intended template and adapter?

A useful practical check is to start the ApplicationContext in a configuration test. Successful startup confirms Spring can create the beans and repository infrastructure; afterward, test a save and read operation to verify the repository uses the right adapter. With the Map adapter, keep in mind in tests that data lives in the adapter's memory and does not represent persistence after process termination.

## 9. Key Takeaways

- `mapKeyValueTemplate` is typically a custom bean name for a `KeyValueTemplate` created with `MapKeyValueAdapter`; this name has no special meaning unless it is registered and referenced.
- `keyValueTemplateRef` on `@EnableMapRepositories` specifies the template bean name that the repository group will use.
- When `keyValueTemplateRef` is omitted, the default name `keyValueTemplate` is used; the bean name must match this value.
- `@Qualifier` helps select a bean on direct injection, while `@Primary` determines the default candidate by type. Neither fixes a misspelled `keyValueTemplateRef`.
- Each template is tied to a specific adapter. Creating two separate `MapKeyValueAdapter` instances typically creates two independent in-memory data regions.
- When there are multiple repository groups, name templates clearly, configure `keyValueTemplateRef` accordingly, and separate package scans to avoid duplicate repository registration.
