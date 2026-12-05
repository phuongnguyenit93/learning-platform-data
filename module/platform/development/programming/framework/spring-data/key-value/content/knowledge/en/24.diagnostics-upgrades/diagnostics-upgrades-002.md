# Missing or Duplicate KeyValueOperations Beans and Wrong keyValueTemplateRef

When an application has one or more Spring Data KeyValue configurations, repositories must be wired to the right `KeyValueOperations` bean (typically a `KeyValueTemplate`). Three common errors are missing a template bean, having multiple beans of the same type so injection by type is ambiguous, or a repository referencing the wrong name via `keyValueTemplateRef`.

The key distinction is that **injection by type** and **reference by bean name** are two different mechanisms. Constructor injection taking `KeyValueOperations` normally requires a single matching candidate by type; whereas `@EnableMapRepositories(keyValueTemplateRef = "...")` explicitly specifies the bean name that the repository infrastructure must use. `@Primary` can resolve some injection-by-type cases, but it will not fix a misspelled `keyValueTemplateRef` or one pointing to the wrong bean.

## KeyValueOperations and KeyValueTemplate

`KeyValueOperations` is the interface providing operations such as read, write, delete, search, and retrieving the mapping context. `KeyValueTemplate` is the common implementation, coordinating those operations down to `KeyValueAdapter`.

A minimal configuration has one adapter and one template:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog.repository")
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

The method name `keyValueTemplate` becomes the default bean name because no other name is declared in `@Bean`. `@EnableMapRepositories` defaults to referencing the template by the conventional name `keyValueTemplate`; `keyValueTemplateRef` can be declared when the bean uses a different name or when the application has multiple templates.

The return type of the factory method is declared as `KeyValueOperations`, while the actual object is `KeyValueTemplate`. This is the appropriate declaration when consuming components only need the interface. You can declare the return type as `KeyValueTemplate` if the application needs implementation-specific APIs, though you should not depend on the implementation when the interface suffices.

## Distinguishing Two Ways Spring Resolves Beans

| Mechanism | Example | How Spring Resolves It |
|---|---|---|
| Injection by type | Constructor receiving `KeyValueOperations` | Bean type, then qualifier, primary, and candidate selection rules |
| Injection by qualifier | `@Qualifier("catalogKeyValueTemplate")` | Bean matching the specified qualifier/name |
| Repository template reference | `keyValueTemplateRef = "catalogKeyValueTemplate"` | Bean name referenced by repository configuration |
| Default name | `@Bean keyValueTemplate(...)` | Method name `keyValueTemplate` |

`keyValueTemplateRef` must point to a bean implementing `KeyValueOperations`. Do not pass the name of `KeyValueAdapter` to this attribute: the adapter is an underlying dependency of the template, not repository operations.

## Missing KeyValueOperations Bean Error

If Spring needs a `KeyValueOperations` bean but the application context has no matching bean, startup may fail with `NoSuchBeanDefinitionException` or a wrapping `BeanCreationException`. Common causes include:

- No `KeyValueTemplate` or `KeyValueOperations` bean is declared.
- The configuration class declaring the bean is not component-scanned.
- `@EnableMapRepositories` is in a package that is not imported/scanned.
- The bean name specified in `keyValueTemplateRef` does not exist.
- The factory method is excluded from the application context by a profile or condition.
- The template bean is declared in a test configuration, but the test does not import that configuration.

Check in order:

1. Confirm the repository configuration is loaded.
2. Confirm a bean implementing `KeyValueOperations` exists.
3. Check the actual bean name, typically derived from the `@Bean` method name.
4. Compare the bean name against `keyValueTemplateRef`.
5. Check that the template is created with the expected adapter.

Do not fix this by creating an extra default template if the application already has the right template whose configuration simply wasn't loaded. First determine which bean should own that repository.

## Multiple KeyValueOperations Beans of the Same Type

Multiple templates can be a valid design, for example catalog using one adapter and session using another. The error occurs when an injection point by type does not specify a candidate:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(KeyValueOperations operations) {
        this.operations = operations;
    }
}
~~~

If the context has `catalogKeyValueTemplate` and `sessionKeyValueTemplate`, Spring may report `NoUniqueBeanDefinitionException` because multiple beans match the `KeyValueOperations` type.

The preferred solution is to specify the bean via a qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(
            @Qualifier("catalogKeyValueTemplate")
            KeyValueOperations operations
    ) {
        this.operations = operations;
    }
}
~~~

`@Qualifier` clarifies the class's dependency and avoids relying on which bean is marked primary. If the application has a commonly used default template, it can be marked with `@Primary`; however, services that require a different store should still use an explicit qualifier.

## Role and Limits of @Primary

`@Primary` marks a preferred bean when Spring has to choose among multiple candidates of the same type during autowiring. Example:

~~~java
@Bean
@Primary
KeyValueOperations keyValueTemplate(
        @Qualifier("defaultKeyValueAdapter") KeyValueAdapter adapter
) {
    return new KeyValueTemplate(adapter);
}
~~~

When a constructor only takes `KeyValueOperations` without a qualifier, the primary template can be chosen. However, `@Primary` does not change the bean name and does not override the `keyValueTemplateRef` value. If a repository declares:

~~~java
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
~~~

the repository still looks up the bean named `catalogKeyValueTemplate`, even if another bean is marked `@Primary`. If the ref name does not exist, you must fix the ref or declare the matching bean name; adding `@Primary` will not solve it.

## Wrong keyValueTemplateRef

`keyValueTemplateRef` is an attribute of `@EnableMapRepositories`, used to specify the `KeyValueOperations` bean that repositories in the scan scope will use. Example:

~~~java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
public class CatalogRepositoryConfiguration {
}
~~~

Common configuration mistakes:

| Configuration | Possible Consequence |
|---|---|
| Misspelled ref | Referenced bean cannot be found when creating repository |
| Ref points to adapter name | Bean exists but does not have type `KeyValueOperations` |
| Ref points to another domain's template | Repository runs on an unintended adapter/store or mapping context |
| Omitting ref when bean is not named `keyValueTemplate` | Repository looks for the default name and fails to find it |
| Two repository configurations scan the same package | Repository may be registered repeatedly or have overlapping configuration |

When the ref points to a valid template for the wrong store, the application may start successfully. The error only surfaces when reads fail to find data, writes go to another store, or keyspaces resolve differently than expected. This is more dangerous than a startup failure because it can look like lost data.

## Intentionally Configuring Multiple Templates

If the application genuinely needs two storage areas, name beans clearly and specify the ref for each repository package. For example, catalog and session using two independent Map adapters:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
class CatalogKeyValueConfiguration {

    @Bean
    KeyValueAdapter catalogKeyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean("catalogKeyValueTemplate")
    KeyValueOperations catalogKeyValueTemplate(
            @Qualifier("catalogKeyValueAdapter") KeyValueAdapter adapter
    ) {
        return new KeyValueTemplate(adapter);
    }
}

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.session.repository",
        keyValueTemplateRef = "sessionKeyValueTemplate"
)
class SessionKeyValueConfiguration {

    @Bean
    KeyValueAdapter sessionKeyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean("sessionKeyValueTemplate")
    KeyValueOperations sessionKeyValueTemplate(
            @Qualifier("sessionKeyValueAdapter") KeyValueAdapter adapter
    ) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

The two configurations must scan separate repository packages. Adapter bean names are also explicitly qualified to avoid constructor injection picking the wrong adapter when multiple `KeyValueAdapter` beans exist. If two repository groups need to share the same store and the same mapping context, they can share one template rather than creating two separate stores.

The Map adapter in the example holds data in the process's memory. Two separately created adapters will have two separate Map regions, will not automatically synchronize with each other, and will not persist across restarts. This configuration only illustrates how to route repositories to templates; the actual backend should be chosen according to durability and data-sharing requirements.

## Inspecting Bean Names and Types in ApplicationContext

When diagnosing, inspect both the names and types of the beans:

~~~java
import java.util.Map;

import org.springframework.context.ApplicationContext;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class KeyValueBeanDiagnostics {

    public void inspectKeyValueBeans(ApplicationContext context) {
        Map<String, KeyValueOperations> templates =
                context.getBeansOfType(KeyValueOperations.class);

        templates.forEach((name, operations) ->
                System.out.println(
                        "KeyValueOperations bean=" + name
                                + ", implementation=" + operations.getClass().getName()
                )
        );
    }
}
~~~

The output helps determine:

- No beans: the configuration creating the template has not been loaded.
- Exactly one bean: check whether that bean uses the right adapter.
- Multiple beans: determine which service needs a qualifier and which repository needs a separate ref.
- Bean name differs from ref: fix `keyValueTemplateRef` or rename the bean to follow the convention.

In production environments, do not print sensitive information or entity data; only bean names, implementation classes, and necessary configuration metadata are needed.

## Distinguishing Duplicate Bean Names from Multiple Beans of the Same Type

These two situations produce different errors:

| Situation | Example | Common Error |
|---|---|---|
| Multiple beans of same type, different names | `catalogKeyValueTemplate`, `sessionKeyValueTemplate` | `NoUniqueBeanDefinitionException` if injection lacks qualifier/primary |
| Multiple definitions with same bean name | Two configurations both registering `keyValueTemplate` | May encounter `BeanDefinitionOverrideException` when overriding is disabled |
| Ref to nonexistent bean name | `keyValueTemplateRef = "catalogTemplate"` while bean has a different name | Bean/reference resolution error when creating repository |
| Ref to bean of wrong type | Name points to `KeyValueAdapter` | Type error when repository infrastructure expects operations |

Do not rename beans wholesale to fix ambiguous injection errors. First decide whether the application needs one template or multiple templates; then define names, qualifiers, and repository references according to their roles.

## Symptom-Based Diagnostic Workflow

~~~mermaid
flowchart TD
    A["ApplicationContext fails to start or repository uses wrong store"] --> B{"KeyValueOperations bean exists?"}
    B -->|No| C["Check configuration scan, @Bean, and profile"]
    B -->|Yes| D{"Multiple beans of same type?"}
    D -->|Yes| E["Add @Qualifier to injection; set @Primary if default is needed"]
    D -->|No| F{"Does keyValueTemplateRef match bean name?"}
    E --> F
    F -->|No| G["Fix ref or bean name; ref must point to KeyValueOperations"]
    F -->|Yes| H{"Template uses right adapter/store?"}
    H -->|No| I["Fix template dependency and check mapping context"]
    H -->|Yes| J["Test repository read/write by domain and keyspace"]
~~~

Follow step by step:

1. Read the root exception inside `BeanCreationException`; identify which bean is being created and which dependency is missing/ambiguous.
2. List `KeyValueOperations` beans by name and implementation type.
3. Read the `keyValueTemplateRef` value on the relevant repository configuration.
4. Check which adapter and which mapping context the template was created from.
5. Check whether package scans overlap or a repository is registered by multiple configurations.
6. Run an integration test that writes and reads back an entity using the repository under investigation.

## Testing Repository Configuration

You should have application context or integration tests to verify wiring:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class KeyValueConfigurationTest {

    @Autowired
    private ApplicationContext context;

    @Autowired
    @Qualifier("catalogKeyValueTemplate")
    private KeyValueOperations catalogOperations;

    @Test
    void namedTemplateExistsAndIsSelected() {
        Object namedBean = context.getBean("catalogKeyValueTemplate");

        assertNotNull(namedBean);
        assertSame(namedBean, catalogOperations);
    }
}
~~~

The test above confirms that the bean name and qualifier point to the same object. You should add an integration test through the repository to verify that the repository registrar actually uses the referenced template:

1. Save an entity through the catalog repository.
2. Read the entity back using the same repository and verify its contents.
3. If there is a separate session store, save a session entity and verify it does not appear in the catalog store.
4. Confirm the repository package is not registered twice.
5. Start a context with a wrong ref configuration in a negative test to verify the error is caught early.

Do not only check that the context starts successfully. If the ref points to a valid template with the wrong adapter, the context can still start; only repository read/write tests catch misrouting.

## Checklist Before Upgrading or Adding an Adapter

- Each repository package is clearly managed by one repository configuration.
- Every `keyValueTemplateRef` points to an existing bean name.
- The referenced bean implements `KeyValueOperations`.
- Every injection by type has a single candidate, a qualifier, or an intentional `@Primary`.
- Each template's adapter dependency is properly qualified if multiple adapters exist.
- No two configurations accidentally register duplicate bean names.
- Repository package scans do not overlap.
- The mapping context and keyspace resolver match the domain.
- Integration tests prove the repository reads/writes the right store.
- `@Primary` is not confused with fixing an explicit bean reference.

## Conclusion

`KeyValueOperations` bean errors should be diagnosed by separately checking **bean name**, **bean type**, and **the adapter the template uses**. Injection by type can become ambiguous when multiple templates exist; use `@Qualifier` for dependencies requiring a specific store and `@Primary` only for an intentional default choice. Repositories use `keyValueTemplateRef` to select a bean by name, so the ref must point directly to a bean implementing `KeyValueOperations`. When multiple stores exist, separate package scans, name beans clearly, and test repositories reading/writing the right adapter.
