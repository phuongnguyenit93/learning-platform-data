# Using mybatis.configuration or config-location

The MyBatis Spring Boot starter allows declaring MyBatis settings directly in `application.yml` via `mybatis.configuration`, or loading a MyBatis XML configuration file via `mybatis.config-location`. Both aim to configure `SqlSessionFactory`, but they are mutually exclusive alternatives for the core configuration.

Choosing one source clearly helps avoid startup errors and prevents the same settings from being scattered across YAML, XML, profiles, and Java code. This lesson explains how to use each option, which properties must still be set separately, and how to inspect the final configuration actually used by the application.

## 1. Four Configuration Parts Often Confused

| Part | Purpose |
|---|---|
| `spring.datasource` | Database connection configuration via Spring Boot infrastructure |
| `mybatis.configuration` | Binds core MyBatis settings from Spring Boot properties |
| `mybatis.config-location` | Points to the MyBatis XML configuration file |
| `mybatis.mapper-locations` | Points to mapper XML resources containing SQL and result mappings |

An example may use datasource, mapper locations, and one of the two core settings sources simultaneously:

```text
application.yml
  |
  +-- spring.datasource --------------------> DataSource
  |
  +-- mybatis.mapper-locations -------------> Mapper XML
  |
  +-- mybatis.configuration ----------------+
  |                                         |
  |       or                                v
  |                                  SqlSessionFactory
  +-- mybatis.config-location -> XML --------+
```

`config-location` is not the path to `application.yml` and is not a mapper XML. A MyBatis configuration file has `<configuration>` as its root element; a mapper XML has `<mapper>` as its root element.

## 2. Prerequisites

Examples assume the application uses a MyBatis Spring Boot starter compatible with the project's Java and Spring Boot versions, has an appropriate JDBC driver, and has a working datasource.

If the application creates `SqlSessionFactory` manually via Java configuration, do not assume every `mybatis.*` property will still be applied automatically to that factory. Once auto-configuration yields to a manual bean, the bean creation code is responsible for loading necessary settings.

This lesson focuses on the standard path where the starter creates the factory. With multiple datasources/factories, determine the configuration source for each factory rather than assuming one global property group describes all of them.

## 3. Option One: Declaring mybatis.configuration in YAML

Example `src/main/resources/application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

Two core settings here:

- `map-underscore-to-camel-case=true`: allows mapping column names such as `display_name` to property `displayName` in eligible auto-mapping cases.
- `default-statement-timeout=30`: default statement timeout in seconds, applied as supported by JDBC infrastructure and the driver.

Do not nest an extra `settings` layer under `configuration`:

```yaml
# Not the property structure to use.
mybatis:
  configuration:
    settings:
      map-underscore-to-camel-case: true
```

In YAML, core settings sit directly under `configuration`. The `<settings>` structure belongs to the MyBatis XML file, not the corresponding YAML structure.

### 3.1. Writing in application.properties

If the project uses properties:

```properties
mybatis.mapper-locations=classpath*:mybatis/mapper/**/*.xml
mybatis.configuration.map-underscore-to-camel-case=true
mybatis.configuration.default-statement-timeout=30
```

Stick to the format your project uses. Do not create both YAML and properties files just to declare the same settings.

### 3.2. Advantages

This approach is convenient when there are not many settings and the application wants to manage them using Spring Boot's configuration, profiles, and property sources.

Property names in YAML typically use kebab case. That follows Spring Boot's property binding conventions, whereas setting names in MyBatis XML use camel case.

### 3.3. What This Configuration Does Not Do Automatically

Enabling underscore-to-camel-case mapping does not resolve every column-to-property relationship. If columns have completely different names, results have nested object graphs, or special constructor mapping is required, column aliases or an appropriate `resultMap` are still needed.

Statement timeout is also not a timeout for the entire HTTP request, the entire transaction, or arbitrary Java code. Time limits must be distinguished by layer.

## 4. Option Two: Using mybatis.config-location

Example resource layout:

```text
src/main/resources/
  application.yml
  mybatis/
    mybatis-config.xml
    mapper/
      CustomerMapper.xml
```

`application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}

mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

`mybatis/mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
        <setting name="defaultStatementTimeout" value="30"/>
    </settings>
</configuration>
```

This matches the previous YAML example for the two core settings. `mapper-locations` is still set separately to load mapper XMLs according to the application's directory structure.

### 4.1. Why Still Use mapper-locations?

`mybatis-config.xml` can contain a `<mappers>` section, but it does not have to when the starter already receives mapper resources via `mapper-locations`.

Choose one clear way to load mappers, avoiding registering the same resources through multiple paths that are hard to trace. The example keeps settings in the XML config and keeps the mapper resource list in Spring Boot properties.

### 4.2. Do Not Use environments to Replace Spring DataSource

In Spring integration, the datasource is passed into the factory by Spring infrastructure. Do not copy a standalone MyBatis configuration containing `<environments>` and a separate datasource expecting it to replace `spring.datasource`.

Let Spring manage the datasource and transaction manager, while MyBatis XML focuses on settings, aliases, handlers, or configuration structures suited to the application.

### 4.3. When Is XML Useful?

- The project already maintains an existing MyBatis config file.
- The configuration has many sections and the team prefers managing them in MyBatis XML structure.
- Multiple environments need to share a version-controlled configuration resource.

Switching to XML is not mandatory simply because the application starts having many mappers. Mapper count and choice of settings source are related but distinct decisions.

## 5. Do Not Configure Both Core Sources Simultaneously

The following configuration causes a conflict:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration:
    map-underscore-to-camel-case: true
```

In standard integration, `SqlSessionFactoryBean` does not accept both a pre-supplied `Configuration` object and a `configLocation` resource as two competing sources. The starter may bind `configuration` and pass it to the factory, causing the setup above to be rejected at initialization.

Do not treat this as an "XML as base, YAML overrides a few settings" relationship. If YAML should be the primary source, remove `config-location`; if XML should be primary, move core settings into XML and remove the corresponding `mybatis.configuration` block.

### 5.1. Unlike Valid Coexisting Properties

The following configuration does not conflict merely because multiple `mybatis` properties appear:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  type-aliases-package: com.example.shop.persistence.model
```

`mapper-locations` and `type-aliases-package` are separate integration inputs. They are not a competing core configuration object replacing XML the way `mybatis.configuration` does.

Still, avoid declaring the same aliases or mappers in both XML and separate properties if doing so causes overrides or duplicate loading. A configuration that is valid in input types can still be hard to maintain if multiple places own the same definition.

## 6. Distinguishing Commonly Used Properties

| Property | Where it sits | Role |
|---|---|---|
| `map-underscore-to-camel-case` | `mybatis.configuration` | MyBatis auto-mapping setting |
| `default-statement-timeout` | `mybatis.configuration` | Default statement timeout, in seconds |
| `default-fetch-size` | `mybatis.configuration` | Fetch size hint as supported by driver |
| `local-cache-scope` | `mybatis.configuration` | Local cache scope, e.g. `SESSION` or `STATEMENT` |
| `cache-enabled` | `mybatis.configuration` | Enables second-level cache infrastructure |
| `mapper-locations` | Directly under `mybatis` | Locates mapper XML resources |
| `type-aliases-package` | Directly under `mybatis` | Scans models to register aliases |
| `type-handlers-package` | Directly under `mybatis` | Scans TypeHandlers |
| `config-location` | Directly under `mybatis` | MyBatis XML configuration resource |
| `executor-type` | Directly under `mybatis` | Selects executor type for starter-created template |

Some settings are related but live at different layers. For example, `defaultExecutorType` in core configuration and the executor type selection for `SqlSessionTemplate` both relate to execution mode, yet you should not declare conflicting values and rely on guesses about precedence.

Fetch size does not cap the number of SQL rows returned and does not replace pagination. `cache-enabled=true` also does not create second-level caches for every namespace automatically; mappers still need appropriate cache declarations.

## 7. XML Names Differ from YAML Names

Conversion examples:

| YAML under mybatis.configuration | Setting name in XML |
|---|---|
| `map-underscore-to-camel-case` | `mapUnderscoreToCamelCase` |
| `default-statement-timeout` | `defaultStatementTimeout` |
| `default-fetch-size` | `defaultFetchSize` |
| `local-cache-scope` | `localCacheScope` |
| `cache-enabled` | `cacheEnabled` |

Local cache scope example:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

Corresponding XML, used in the `config-location` approach:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

These are two mutually exclusive alternatives. Do not put both in the application just to show they hold the same value.

## 8. configuration-properties Are Input Variables, Not settings

Another easily confused property is `mybatis.configuration-properties`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    schemaName: app_catalog
```

These are variable properties usable during MyBatis configuration processing, not an equivalent structure to `mybatis.configuration`.

Example of a mapper configured to use a controlled schema name:

```xml
<select id="countCustomers" resultType="long">
    SELECT COUNT(*)
    FROM ${schemaName}.customer_account
</select>
```

`${schemaName}` is text substitution from configuration, not a JDBC parameter like `#{...}`. Only use controlled configuration values from an allowed set. Never place arbitrary request data into this schema name position.

Because `configuration-properties` acts as variables, appearing alongside `config-location` does not carry the same conflict meaning as `configuration` paired with `config-location`.

Also distinguish where a placeholder is resolved: Spring Boot has property substitution inside `application.yml`, while MyBatis processes configuration/XML variables in its own context. Do not assume every placeholder in every file is interpreted identically by both systems.

## 9. Example Verifying display_name Mapping

Suppose model `Customer` has properties `id`, `displayName`, a default constructor, and appropriate getters/setters.

Mapper:

```java
package com.example.shop.persistence.mapper;

import com.example.shop.persistence.model.Customer;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Mapper XML loaded by `mapper-locations`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.shop.persistence.mapper.CustomerMapper">
    <select id="findById"
            resultType="com.example.shop.persistence.model.Customer">
        SELECT id, display_name
        FROM customer_account
        WHERE id = #{id}
    </select>
</mapper>
```

With `mapUnderscoreToCamelCase=true` genuinely applied, `display_name` can be mapped to `displayName` under auto-mapping rules. You can verify this with a known row of data.

If `displayName` is still `null`, check:

1. Does the active factory have that setting?
2. Is the mapper loaded into the right factory?
3. Are the column name, data, and property name accurate?
4. Does any `resultMap`, alias, or plugin alter the mapping path?

Do not look at a YAML line and assume the setting reached the factory, especially when the application has manual Java configuration.

## 10. Profiles Can Accidentally Combine Both Approaches

A common mistake:

`application.yml`:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

`application-prod.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

When profile `prod` is active, properties are merged from multiple sources. Adding `config-location` does not automatically erase the `configuration` branch from the shared file. The result can be both coexisting and the factory failing to initialize.

### 10.1. Separating Shared Settings from the Core Source

A clearer organization:

`application.yml` contains only shared settings:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

`application-dev.yml`:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

`application-prod.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

This only works if the two profiles are never active simultaneously and the project genuinely wants two different sources. It is usually easier to maintain the same configuration style across environments, changing only values that must differ.

Command-line arguments or external configuration sources can also supply `config-location` while YAML still holds `configuration`. On conflict, inspect all effective property sources, not just one file open in the IDE.

## 11. Classpath Paths and External Files

Example of a resource packaged with the application:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

The file must actually reside inside the artifact at the corresponding classpath location. A path pointing to `src/main/resources` on a developer machine is not a valid runtime path when running from a JAR.

If an external file is needed via Spring's resource mechanism, you can configure a file resource, for example on Windows:

```yaml
mybatis:
  config-location: file:C:/app/config/mybatis-config.xml
```

The actual path must suit the target host and be provisioned according to the project's deployment process. With external files, version control and access permissions must be managed so the runtime does not silently use a config unknown to the development team.

`config-location` targets one primary MyBatis configuration, not a glob gathering multiple independent configuration files. If multiple groups need different settings, design separate factories rather than passing multiple config XMLs in a pattern like mapper locations.

## 12. Java Configuration and Customizers

An application may have beans customizing MyBatis configuration, such as the starter's `ConfigurationCustomizer`. In that case, you must know which factory creation path the customizer belongs to and in which branch it is applied.

Do not assume a `ConfigurationCustomizer` meant for Java-constructed configuration will always modify a configuration loaded from `config-location`. In the XML branch, creation and loading differ; use customization mechanisms supported by your starter and check the final values.

If declaring the factory completely manually:

```java
@Bean
public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    // The application must pass required settings and mappers.
    return factoryBean;
}
```

This snippet does not automatically inherit all settings from `mybatis.configuration` merely because those properties remain in YAML. Either let the starter manage the factory and use the right customization hook, or pass settings explicitly in code; avoid a half-manual, half-automatic state with unclear ownership.

With multiple factories, each factory can have its own configuration style, though keeping consistent conventions and clear configuration source names helps readability.

## 13. Inspecting the Final Configuration

A direct check on the factory is more useful than only reading configuration files:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

assertTrue(configuration.isMapUnderscoreToCamelCase());
assertEquals(Integer.valueOf(30), configuration.getDefaultStatementTimeout());
assertTrue(configuration.hasStatement(
        "com.example.shop.persistence.mapper.CustomerMapper.findById"));
```

Assertions are from JUnit Jupiter and expectations match the examples in this lesson. With multiple factories, inject or select the right factory via qualifier.

A Spring Boot test can activate the profile to verify:

```java
@SpringBootTest
@ActiveProfiles("dev")
class MyBatisSettingsTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void appliesExpectedSettings() {
        org.apache.ibatis.session.Configuration configuration =
                sqlSessionFactory.getConfiguration();

        assertTrue(configuration.isMapUnderscoreToCamelCase());
        assertEquals(
                Integer.valueOf(30),
                configuration.getDefaultStatementTimeout());
    }
}
```

Corresponding imports for Spring Boot Test, Spring Test, Spring injection, MyBatis, and JUnit are needed. The test also needs a properly configured test datasource.

Follow up with a query on fixed data to confirm mapping. When verifying timeout, an integration test tailored to the driver/database is needed, not just metadata assertions. Having the right configuration value does not prove every driver enforces timeouts identically.

## 14. Migrating from YAML to XML or Vice Versa

A controllable migration sequence:

1. List current core settings and their effective values.
2. Translate them to the new source's syntax.
3. Keep mapper, alias, and handler loading clear; avoid duplicate registration.
4. Remove the old core source from all relevant profiles and property sources.
5. Start the application under all supported profiles.
6. Verify values on the factory and run representative queries/tests.

When moving from YAML to XML, do not just add `config-location` and leave `configuration` behind. When moving from XML to YAML, do not drop `mapper-locations` if mappers still reside in a separate folder that needs loading.

## 15. Common Errors

| Symptom | What to check |
|---|---|
| Error disallowing `configuration` with `configLocation` | Both sources are active together, possibly via profile merge or external config |
| Configuration resource not found | Wrong `config-location`, file missing from artifact, or external file does not exist |
| XML reports wrong root element | Mapper XML mistakenly pointed to by `config-location` |
| Mapper bean exists but statement is missing | `mapper-locations`, namespace/ID, or active factory is wrong |
| Setting in XML not picked up | Wrong camel case name or setting unsupported in current version |
| YAML does not produce expected behavior | Wrong property placement, extra `settings` structure, or manual factory |
| Values differ across environments | Profile, CLI args, or external property source overriding/merging config |
| Alias or statement defined twice | Multiple sources registering the same definition |

When an error occurs creating `sqlSessionFactory`, read the deepest root cause in the exception chain. The outer message may only state that the bean could not be created, while the actual cause is invalid XML, a missing resource, or competing configuration sources.

## 16. Rules to Apply

Use `mybatis.configuration` when declaring settings through Spring Boot properties; use `mybatis.config-location` when XML should be the core configuration source. Keep mapper locations, datasource, and integration components in their proper roles.

What matters is clear single ownership for each setting and verification on the running factory. When profiles, Java configuration, and packaged resources follow that rule together, changing MyBatis configuration becomes predictable and far less prone to deployment surprises.