# SessionRepositoryCustomizer and Changing Repository Configuration

Spring Session provides `SessionRepository` to store and load sessions via a data store such as Redis or JDBC. When using Spring Boot, the repository is usually created automatically from dependencies and application configuration. For JDBC, Spring Boot can create `JdbcIndexedSessionRepository`, connect that repository to a `DataSource`, and pass it to `SessionRepositoryFilter` so that a Servlet application continues to use `HttpSession`.

In many applications, the built-in configuration properties are sufficient. When you need to adjust a repository detail using the Java API, `SessionRepositoryCustomizer` is the extension point designed for that purpose. It lets you customize the repository auto-configured by Spring Boot before the repository is used to handle sessions. This approach is useful when you need to change a specialized setting that external configuration does not cover, while still preserving Spring Boot's auto-configuration mechanism.

## 1. SessionRepository and the Repository's Place in the Application

`SessionRepository` is the abstraction responsible for creating, finding, saving, and deleting sessions. Servlet applications usually do not call the repository directly; `SessionRepositoryFilter` integrates the repository with the `HttpSession` API.

With Spring Session JDBC, `JdbcIndexedSessionRepository` stores session information and session attributes in relational tables. Spring instances can access the same database together to share sessions. The repository requires a suitable `DataSource` and a schema compatible with the Spring Session version.

High-level flow:

~~~mermaid
flowchart TD
    A["application.yml / environment configuration"] --> B["Spring Boot auto-configuration"]
    C["DataSource and JdbcOperations"] --> B
    B --> D["JdbcIndexedSessionRepository"]
    E["SessionRepositoryCustomizer<JdbcIndexedSessionRepository>"] --> D
    D --> F["SessionRepositoryFilter"]
    F --> G["Controller / Service using HttpSession"]
    D --> H[("Database<br/>SPRING_SESSION and session attributes")]
~~~

`SessionRepositoryCustomizer` acts on an already created repository. It does not replace the `DataSource`, does not change the Servlet filter, does not create the schema itself, and does not configure cookies. Each part has its own responsibility:

- `DataSource` defines the connection, pool, and database access information.
- Migration or schema initialization manages the table structure.
- `SessionRepositoryCustomizer` adjusts the behavior or properties of the repository.
- `SessionRepositoryFilter` connects the repository to `HttpSession`.
- `CookieSerializer` determines how the session ID is sent to the browser.

Separating these responsibilities helps avoid putting every change into a single customizer.

## 2. What Is SessionRepositoryCustomizer?

`SessionRepositoryCustomizer<T>` is a Spring Boot extension point for a session repository. `T` is the type of repository being customized. When the application uses JDBC, the concrete type is usually `JdbcIndexedSessionRepository`.

A customizer bean can be declared as follows:

~~~java
import org.springframework.boot.autoconfigure.session.SessionRepositoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;

@Configuration
class JdbcSessionRepositoryConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository>
            jdbcSessionRepositoryCustomizer() {
        return repository -> {
            // Adjust the repository here.
        };
    }
}
~~~

Spring Boot finds customizer beans whose type is compatible with the repository that auto-configuration is creating and calls `customize(repository)` during repository configuration. After customization, the repository is used by the Spring Session mechanism.

The generic type is very important. A customizer for `JdbcIndexedSessionRepository` only applies when the application actually uses the corresponding JDBC repository. If the application switches to Redis, a JDBC customizer is not the place to configure `RedisIndexedSessionRepository`.

Do not create a second JDBC repository yourself inside the customizer. Modify the instance passed in. Creating an additional repository can cause the application to have competing beans, the filter to use the wrong instance, or instances to write sessions to different places.

## 3. When to Use Application Properties, When to Use a Customizer?

Spring Boot already provides many properties to configure Spring Session JDBC. You should use properties for static values that can be managed per environment and do not require Java logic.

Example:

~~~yaml
spring:
  session:
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: APP_SESSION
      cleanup-cron: "0 * * * * *"
      flush-mode: on-save
      save-mode: on-set-attribute
~~~

Specific properties may vary by Spring Boot version. Verify the property names and enum values supported by your project's version.

`SessionRepositoryCustomizer` is suitable when:

- You need to call a repository API that is not exposed through a standard property.
- You need to install a specialized component, such as an `IndexResolver` or a `ConversionService` already configured by the application.
- You need to apply conditional Java logic based on the environment or injected beans.
- You need to configure a detail of the JDBC implementation that auto-configuration does not have a corresponding property for.

If the requirement calls for changing the fundamental storage mechanism, query logic, or repository contract, a customizer may not be enough. In that case, consider implementing a custom `SessionRepository` or using a specialized extension point of the implementation.

| Requirement | Approach |
| --- | --- |
| Set the default session timeout | `spring.session.timeout` |
| Change the session table name via configuration | Property `spring.session.jdbc.table-name` if supported by the version |
| Set static flush mode and save mode | JDBC properties if supported by the version |
| Install a custom `IndexResolver` | `SessionRepositoryCustomizer` |
| Install a specialized `ConversionService` | Customizer if supported by the repository API |
| Change the entire storage or transaction mechanism | Evaluate a custom repository implementation |

Avoid configuring the same property in multiple places without clear rules. When both a property and a customizer set the same value, the result depends on the configuration order of the Spring Boot version. Choose one primary configuration source for each property and inspect the actual repository after startup.

## 4. Example: Customizing JdbcIndexedSessionRepository

The following example changes the table name, selects the flush and save modes, and sets the expired session cleanup schedule. These properties can also be configured via Spring Boot properties in supported versions; the customizer illustrates how to operate directly on the repository.

~~~java
import org.springframework.boot.autoconfigure.session.SessionRepositoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;

@Configuration
class JdbcSessionRepositoryConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository>
            jdbcSessionRepositoryCustomizer() {
        return repository -> {
            repository.setTableName("APP_SESSION");
            repository.setFlushMode(FlushMode.ON_SAVE);
            repository.setSaveMode(SaveMode.ON_SET_ATTRIBUTE);
            repository.setCleanupCron("0 * * * * *");
        };
    }
}
~~~

Meaning:

- `setTableName` configures the base table name used by the repository. The actual schema must have the corresponding tables and columns following Spring Session JDBC conventions.
- `FlushMode.ON_SAVE` batches changes and writes them when the session save operation completes at the end of the request lifecycle. This typically reduces the number of writes compared to saving immediately after every change.
- `SaveMode.ON_SET_ATTRIBUTE` limits change tracking primarily to attributes that are explicitly set. This option can reduce save operations, but the application must update attributes properly through the session API.
- `setCleanupCron` schedules the task that cleans up expired sessions. Choose a frequency appropriate for the number of sessions and database load.

The setters and enums should be checked against the Spring Session version in use. Do not assume every Spring Boot or Spring Session version has the exact same API. If a method does not exist in your project's dependencies, check the corresponding API and choose a supported property or extension point.

## 5. Changing the Table Name and JDBC Schema

By default, Spring Session JDBC uses the session tables provided in the library's schema, usually consisting of a table storing session metadata and a table storing session attributes. When renaming the table, the database schema must be updated in sync.

For example, if the repository is configured to use `APP_SESSION`, the migration must create the corresponding table structure and attributes table according to the Spring Session version's convention. Do not rename only one table while leaving the other unchanged. The repository's internal SQL statements need to find the right tables, primary keys, columns, and data types.

In production, you should manage the schema with Flyway, Liquibase, or an equivalent migration process:

1. Create a migration based on the sample schema of the exact Spring Session version.
2. Rename the tables and constraints according to the organization's naming conventions.
3. Deploy the migration before or in an order compatible with the application.
4. Configure the repository to point to the new table/schema name.
5. Test creating, reading, updating, deleting, and cleaning up expired sessions.

Do not enable automatic schema initialization in production if a migration process already manages the schema. The runtime account should only have the permissions needed to operate on the session tables; the migration account may need separate DDL privileges.

If the database uses a separate schema, separate catalog, or special table naming rules, verify how the repository and library version support schema configuration. Do not concatenate schema names directly from user input or uncontrolled values.

## 6. Customizing IndexResolver

`JdbcIndexedSessionRepository` supports indexing to look up sessions by principal name. This is useful when you need to find a user's sessions, for example to manage concurrent session limits or revoke sessions per user.

The repository uses `IndexResolver` to determine index values from a session. In cases where the application stores identity in a custom structure, a custom resolver may be needed. For example, the application might store a normalized principal attribute and want the repository to index by that attribute.

The sample code below shows the shape of a custom resolver:

~~~java
import java.util.Collections;
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.IndexResolver;
import org.springframework.session.Session;

class ApplicationPrincipalIndexResolver implements IndexResolver<Session> {

    @Override
    public Map<String, String> resolveIndexesFor(Session session) {
        Object principal = session.getAttribute("APP_PRINCIPAL_NAME");
        if (principal == null) {
            return Collections.emptyMap();
        }

        return Map.of(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principal.toString()
        );
    }
}
~~~

You can attach the resolver to the repository using a customizer if the version provides the corresponding setter:

~~~java
@Bean
SessionRepositoryCustomizer<JdbcIndexedSessionRepository>
        principalIndexCustomizer() {
    return repository ->
        repository.setIndexResolver(new ApplicationPrincipalIndexResolver());
}
~~~

This is an example for cases where the application manages the principal attribute itself. If using Spring Security with the default configuration, the default resolver may already know how to find the principal in `SecurityContext`. Replacing the default resolver without preserving that logic can cause session lookup by username to stop working.

A resolver must return stable index values, contain no secret data, and use the same normalization across all instances. Do not use unnormalized emails or usernames if the system treats case differences or aliases as equivalent. Changing the indexing logic may prevent older sessions from being found by index until they are updated or expire.

## 7. Customizing Session Attribute Conversion

The JDBC repository must convert session attributes from Java objects to a storable format and vice versa. Spring Session uses a conversion/serialization mechanism appropriate for the repository's version and configuration.

In some situations, an application needs a specialized `ConversionService` or support for custom data types. You can configure the conversion component and attach it to the repository using the API provided by the version in use. Before doing so, determine:

- Which data types are actually stored in the session.
- How the current serializer or converter handles those types.
- Whether previously written data can be read by the new converter.
- Whether all running instances have the same conversion configuration.
- Whether the data remains compatible across a rolling deployment.

Do not swap the converter while old session data still exists without a migration plan. For example, if the old converter wrote a type as a string and the new converter expects a JSON object, the repository cannot automatically infer how to convert it. You may need to wait for old sessions to expire, use a new namespace, or write a migration that reads the old format and writes the new format.

Prefer storing small DTOs with stable structures that are easy to convert. Avoid storing framework objects, ORM entities, connections, or large object graphs in the session.

## 8. How Do FlushMode and SaveMode Affect Performance?

`FlushMode` determines when session changes are written to the repository. `SaveMode` determines the scope of session attributes that are saved. These two settings affect the number of SQL statements, the amount of data written, and how changes are observed.

| Setting | Characteristics | When to consider |
| --- | --- | --- |
| FlushMode.ON_SAVE | Writes changes when the session is saved at the end of processing | Suitable for most regular requests |
| FlushMode.IMMEDIATE | Pushes changes to the repository earlier | When changes must be visible immediately, accepting extra I/O operations |
| SaveMode.ON_SET_ATTRIBUTE | Saves attributes set through the session API | When the application updates attributes explicitly |
| SaveMode.ON_GET_ATTRIBUTE | Also tracks accessed attributes per the supported policy | When changes arising from reads need to be saved |
| SaveMode.ALWAYS | Saves session attributes more broadly | When simplicity is prioritized and more writes are acceptable |

The exact names and behavior of the enums depend on the version. Check the API documentation and test against a real repository before making changes. Do not choose `IMMEDIATE` or `ALWAYS` just because they seem safer; they can increase write counts and database load.

With `ON_SET_ATTRIBUTE`, avoid mutating a mutable object retrieved from the session directly without calling `setAttribute` again. For example:

~~~java
CartState cart = (CartState) session.getAttribute("cart");
cart.add(product);
session.setAttribute("cart", cart);
~~~

Calling `setAttribute` after modifying the object helps the repository recognize that the attribute needs to be saved under the corresponding save mode. If you only mutate the object in place without setting the attribute again, the change may not be saved as expected depending on the `SaveMode`.

## 9. Customizing the Expired Session Cleanup Schedule

Sessions that expire due to inactivity may not be physically deleted from the table at the exact moment of timeout. A JDBC repository typically has a scheduled task that cleans up expired records. The cleanup schedule affects table size and query cost.

When adjusting the cleanup cron:

- Choose a frequency sufficient so that expired data does not accumulate for too long.
- Avoid running too frequently if the table is large and the database is under load.
- Monitor execution time, number of deleted rows, and lock contention.
- Check indexes on the columns used to find expired records according to the version's schema.
- Ensure multiple instances do not create unintended competing cleanup schedules.

If every instance starts the scheduler, understand the coordination mechanism of the Spring Session version in use. Do not create an additional cleanup job on the same table if the repository already manages cleanup, unless work distribution and duplicate-execution prevention have been explicitly designed.

## 10. Multiple Customizers and Application Order

An application can declare multiple `SessionRepositoryCustomizer` beans of the same repository type. If multiple customizers modify the same property, the invocation order can affect the final value.

For example, you should not have two independent beans setting `tableName` to two different values. That makes configuration unpredictable and error-prone when deploying across environments.

If multiple customizers are truly needed:

- Clearly divide responsibilities, with each bean adjusting one group of settings.
- Use Spring's ordering mechanisms such as `@Order` or `Ordered` when the Boot version supports that ordering.
- Avoid relying on the default bean order.
- Test the final values on the created repository.
- Document profile-conditional configurations clearly if environments differ.

A single centralized customizer is usually easier to read than many small beans modifying the same repository. Do not put secrets, passwords, or connection credentials inside a customizer; those belong in `DataSource` configuration and secret management.

## 11. Is a Customizer Invoked When the Application Declares Its Own Repository?

`SessionRepositoryCustomizer` is designed to customize the repository created by Spring Boot auto-configuration. If the application declares its own `SessionRepository` bean and causes auto-configuration to back off, the customizer may not be applied as expected.

When creating the repository manually, the application is responsible for full configuration:

- `DataSource` or `JdbcOperations`.
- Required transaction manager.
- Table/schema name and schema migration.
- Flush mode, save mode, timeout, and cleanup.
- Index resolver and conversion/serialization.
- Registering the repository with `SessionRepositoryFilter`.

Do not simultaneously create a new repository manually and expect a customizer to automatically locate the right bean if the application has multiple repositories. Check the auto-configuration conditions and the actual bean injected into the filter.

If the goal is simply to change a supported property, keeping auto-configuration and using properties/customizers is usually simpler than creating the entire repository manually.

## 12. Testing Customized Repository Configuration

Testing should verify both the configuration and the behavior. Checking only that the customizer bean exists does not prove that the repository received the settings.

An integration test suite can include:

1. Starting the application with a dedicated test profile and test database.
2. Verifying that the created repository is `JdbcIndexedSessionRepository`.
3. Creating a session, setting attributes, and saving via the repository.
4. Reloading the session by ID and verifying the data is accurate.
5. Checking that data is written to the configured table/schema.
6. If using a custom index resolver, verifying session lookup by principal.
7. Verifying save/flush mode by observing that changes are written with the expected behavior.
8. Testing cleanup using a session with a short timeout in the test environment.
9. Starting two instances sharing the same database and verifying both can read the same session.
10. If using a custom converter, verifying that data written by the previous version can be read.

Do not use a production database for testing. Create a separate schema for tests and clean up data after each run. For testing cron-based cleanup, invoke the supported mechanism in tests or wait for a bounded condition; do not rely on a short sleep and assume the scheduler has run.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Customizer is not invoked | Repository is not auto-configured by Spring Boot or generic type does not match | Check the repository bean and customizer type |
| Application fails to start due to missing method | Repository API differs across versions | Check the Spring Session/Boot version against the actual API |
| SQL error after changing table name | Schema has not been migrated in sync | Check all tables, columns, keys, and table names |
| Cannot find session by principal | `IndexResolver` does not store the right index or old data lacks the index | Check the resolver, principal attribute, and old sessions |
| Attribute changed but not saved | `SaveMode` and mutable object update pattern are incompatible | Call `setAttribute` or adjust `SaveMode` after testing |
| Database load increased after customization | `FlushMode`/`SaveMode` or cleanup runs too frequently | Measure SQL statement count, latency, and cleanup frequency |
| One instance can read, another errors | Instances have different customizers, schemas, or converters | Synchronize artifacts and configuration across the cluster |

When investigating, check the actual repository used by the filter, the configuration after customizers run, the database schema, and the SQL logs. Avoid drawing conclusions from the YAML file alone because final values can be overridden by profiles, environment variables, or other customizers.

## 14. Production Adoption Checklist

- [ ] Identify the JDBC repository and the Spring Boot/Spring Session versions in use.
- [ ] Check standard properties before writing a customizer.
- [ ] Declare the customizer with the exact generic type.
- [ ] Change only the properties that are genuinely needed.
- [ ] Synchronize schema migrations with the table name and repository structure.
- [ ] Test session creation, reading, updating, deleting, and cleanup.
- [ ] Test multiple instances sharing the same database.
- [ ] Test serializer/converter compatibility when sessions persist across a rolling deployment.
- [ ] Synchronize the customizer, schema, and configuration across all replicas.
- [ ] Monitor SQL latency, connection pool, session count, and cleanup duration.

`SessionRepositoryCustomizer` is how Spring Boot lets you adjust an auto-configured session repository via the Java API. For JDBC, it helps fine-tune `JdbcIndexedSessionRepository` while keeping the standard configuration flow. Prefer properties for routine settings, use customizers for specialized extension points, and only implement a custom repository when requirements exceed built-in customization capabilities. Schema, serializer, indexes, and configuration must remain consistent across instances so sessions are read and written reliably.
