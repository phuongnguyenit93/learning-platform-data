# Distinguishing configuration-properties from Configuration Settings

In the MyBatis Spring Boot Starter, `mybatis.configuration-properties` and `mybatis.configuration` serve two distinct roles:

- `configuration-properties` provides a `Properties` variable map for MyBatis to substitute placeholders like `${lookupTimeoutSeconds}` inside XML configuration or mapper XML.
- `configuration` directly declares settings of `org.apache.ibatis.session.Configuration`, such as underscore-to-camel-case column mapping, default timeout, and local cache scope.

A variable with the same name as a setting does not automatically become that setting. For example, setting `mapUnderscoreToCamelCase=true` in `configuration-properties` does not turn on camel-case mapping unless something consumes that variable.

Understanding this boundary prevents configurations that are valid YAML yet fail to produce the expected behavior.

## 1. Three Property Groups to View Separately

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml

  configuration-properties:
    productLookupTimeoutSeconds: "8"

  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 20
```

The three groups in this example:

| Property | Role |
|---|---|
| `mapper-locations` | Tells the starter where to find mapper XMLs |
| `configuration-properties.productLookupTimeoutSeconds` | Defines a variable for MyBatis to use when substituting placeholders |
| `configuration.map-underscore-to-camel-case` | Enables an actual MyBatis setting |
| `configuration.default-statement-timeout` | Sets the default statement timeout, in seconds |

`productLookupTimeoutSeconds` is an application-chosen variable name. It only takes effect where consumed, such as in the `timeout` attribute of a SELECT:

```xml
<select id="findById"
        resultType="com.example.catalog.ProductRow"
        timeout="${productLookupTimeoutSeconds}">
    SELECT id, display_name, price
    FROM product
    WHERE id = #{id}
</select>
```

This SELECT receives a timeout of 8 seconds from the variable. A statement without its own timeout can use the 20-second default declared in `configuration`.

The example shows how the two groups can coexist: one configures global behavior, while the other supplies variables referenced elsewhere.

## 2. `Configuration` Is the MyBatis Behavior Settings Object

`org.apache.ibatis.session.Configuration` holds the settings used by the executor, mappers, and mapping engine. The starter converts `mybatis.configuration` into the corresponding settings when building the factory via auto-configuration.

Example:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 15
    local-cache-scope: STATEMENT
```

| Setting | Meaning |
|---|---|
| `map-underscore-to-camel-case` | Supports mapping column names like `display_name` to properties like `displayName` in eligible auto-mapping cases |
| `default-statement-timeout` | Default statement timeout in seconds, subject to driver support and per-statement overrides |
| `local-cache-scope` | Scope for retaining local cache, e.g. `SESSION` or `STATEMENT` |

These are settings whose types and meanings are defined by MyBatis. Do not add a custom business key under `configuration` expecting MyBatis to treat it as an arbitrary variable.

Also distinguish global settings from per-statement overrides. An explicit timeout on a `<select>` can take precedence over the default timeout; an explicit `resultMap` still plays its own role even when camel-case auto-mapping is enabled.

## 3. `configuration-properties` Is Input Data for Variable Substitution

Example:

```yaml
mybatis:
  configuration-properties:
    lookupTimeoutSeconds: "10"
    mapCamelCase: "true"
```

This group supplies key/value pairs to MyBatis's variable mechanism. The resulting value is used as a string during placeholder substitution, after which the consumer can parse it into the required type.

It does not automatically invoke the equivalent of:

```java
configuration.setDefaultStatementTimeout(10);
configuration.setMapUnderscoreToCamelCase(true);
```

For those two variables to configure behavior via XML, an explicit consumer is required:

```xml
<settings>
    <setting name="defaultStatementTimeout"
             value="${lookupTimeoutSeconds}"/>
    <setting name="mapUnderscoreToCamelCase"
             value="${mapCamelCase}"/>
</settings>
```

Without those placeholders, the variables may exist inside `Configuration.getVariables()`, yet leave the corresponding settings unchanged.

This is the core difference between **declaring configuration data** and **applying that data to a setting**.

## 4. Two Ways to Configure Settings Must Be Chosen Clearly

### 4.1. Approach A: Declare Directly via Spring Boot Properties

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 10
    local-cache-scope: SESSION
```

This fits when you want settings inside Spring Boot's configuration system without needing a MyBatis config XML file to hold them.

You do not need to create an intermediate variable just to mirror each setting. You can use Spring placeholders for environment values directly on the setting:

```yaml
mybatis:
  configuration:
    default-statement-timeout: ${MYBATIS_TIMEOUT_SECONDS:10}
```

Here, Spring resolves the environment variable and binds the timeout value. There is no step where MyBatis reads `${MYBATIS_TIMEOUT_SECONDS:10}` inside XML.

### 4.2. Approach B: Use config-location and Variables for MyBatis XML

`application.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration-properties:
    lookupTimeoutSeconds: "10"
    mapCamelCase: "true"
```

File `src/main/resources/mybatis/mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="defaultStatementTimeout"
                 value="${lookupTimeoutSeconds}"/>
        <setting name="mapUnderscoreToCamelCase"
                 value="${mapCamelCase}"/>
    </settings>
</configuration>
```

In this model, the XML decides which variable feeds each setting. `configuration-properties` supplies the values to substitute.

With Spring datasource integration, there is no need to re-declare a manual JDBC environment inside XML just to use `<settings>`. The Spring-integrated factory receives the datasource via application wiring.

## 5. Do Not Declare Both config-location and configuration for the Same Factory

A configuration to avoid:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration:
    map-underscore-to-camel-case: true
```

In standard factory construction, `configLocation` and a directly supplied `Configuration` object are mutually exclusive configuration sources. Using both simultaneously can fail factory initialization rather than merging settings in an order the author expects.

Distinguish valid combinations:

| Combination | Purpose |
|---|---|
| `configuration` + `configuration-properties` | Direct settings, while supplying variables to resources that consume them |
| `config-location` + `configuration-properties` | XML defines settings and references passed-in variables |
| `config-location` + `configuration` | Do not use as two parallel settings sources in a standard factory |

`configuration-properties` is not a `Configuration` object, so it does not create the same conflict with `config-location`.

If deeper Java customization is required, establish one clear primary source and inspect final values on the factory rather than relying on an unspecified override order.

## 6. An Example of "Placed in the Wrong Bucket with No Effect"

An easily misleading configuration:

```yaml
mybatis:
  configuration-properties:
    mapUnderscoreToCamelCase: "true"
```

Suppose a mapper uses `resultType` for a bean with property `displayName` and the SQL returns column `display_name`. The author expects camel-case mapping to turn on automatically, but only defined a variable with that name.

There are two ways to fix this depending on the chosen model.

The direct approach:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Or using XML:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    mapUnderscoreToCamelCase: "true"
```

and in XML:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase"
             value="${mapUnderscoreToCamelCase}"/>
</settings>
```

Naming a variable identically to a setting is valid, yet creates no automatic binding. The placeholder in XML is what creates that binding.

## 7. Same `${...}` Syntax, Different Processors

In one application there are at least three easily confused contexts:

| Location | Processor and meaning |
|---|---|
| `${MYBATIS_TIMEOUT_SECONDS:10}` in `application.yml` | Spring placeholder, capable of reading environment variables and default values per Spring syntax |
| `${lookupTimeoutSeconds}` in a MyBatis XML attribute | MyBatis configuration variable substituted when parsing resources |
| `${columnName}` inside dynamic SQL content | Can be runtime SQL string interpolation if still processed as a dynamic expression |
| `#{id}` in MyBatis SQL | JDBC parameter binding, not direct SQL string interpolation |

Do not assume Spring's default-value syntax is supported identically in every MyBatis XML placeholder. MyBatis has its own parser and variable substitution options.

Example of a clear two-stage resolution:

```yaml
mybatis:
  configuration-properties:
    lookupTimeoutSeconds: ${MYBATIS_TIMEOUT_SECONDS:10}
```

```xml
<select id="findById"
        resultType="com.example.catalog.ProductRow"
        timeout="${lookupTimeoutSeconds}">
    SELECT id, display_name
    FROM product
    WHERE id = #{id}
</select>
```

Sequence:

1. Spring resolves the environment variable or default value `10`.
2. Starter passes the value as property `lookupTimeoutSeconds` to MyBatis.
3. MyBatis substitutes the placeholder in the timeout attribute.
4. On mapper invocation, `id` is bound via `#{id}`.

These steps have different timing and purposes.

## 8. Configuration Variables in SQL Still Require Content Control

Some applications use configuration variables to choose a schema or fixed SQL fragment:

```xml
SELECT id, name FROM ${schemaName}.product WHERE id = #{id}
```

If `schemaName` is substituted from trusted configuration when loading mappers, it becomes part of the SQL. Even so, it does not have the parameter-binding safety of `#{id}`.

Schema names, table names, or column names need a controlled set of allowed values. Never pass request data into a SQL string this way and assume it is safe just because it came from a group named `configuration-properties`.

If a placeholder is not substituted as intended, it can cause parse errors, type conversion errors, or be processed at a different stage depending on where it sits in XML. Validate required variables at startup instead of waiting for a rare SQL path to uncover a missing configuration.

For business values like product IDs, search terms, dates, or quantities, use mapper parameters and `#{...}` with appropriate data types.

## 9. Precedence Among MyBatis Variable Sources

MyBatis XML can declare `<properties>` inline or load them from a resource/URL. When combined with externally passed properties, distinguish variable source precedence from setting precedence.

Under standard MyBatis mechanics, variable precedence increases in this direction:

```text
Properties declared inline inside <properties>
    < properties read from resource or URL
    < properties passed in at configuration build time
```

Example XML:

```xml
<configuration>
    <properties>
        <property name="lookupTimeoutSeconds" value="5"/>
    </properties>

    <settings>
        <setting name="defaultStatementTimeout"
                 value="${lookupTimeoutSeconds}"/>
    </settings>
</configuration>
```

YAML:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    lookupTimeoutSeconds: "12"
```

In standard integration passing properties at build time, the variable from Spring Boot overrides the inline value `5`, so the setting receives `12`.

This is the precedence **of variables**. It does not mean application code can declare `configuration` and `config-location` simultaneously and expect settings to merge by a similar rule.

On the Spring side, there is also its own precedence across config files, profiles, environment variables, and other property sources. The value reaching MyBatis is already the output of that resolution step; inspect both layers when diagnosing.

## 10. Variable Names and Relaxed Binding Are Not the Same Concept

Spring Boot supports writing property names under its binding rules, such as kebab-case for settings. MyBatis, however, substitutes placeholders by the exact variable name provided.

Do not assume the following names are all the same variable:

```text
lookupTimeoutSeconds
lookup-timeout-seconds
LOOKUP_TIMEOUT_SECONDS
```

If YAML provides `lookupTimeoutSeconds`, reference `${lookupTimeoutSeconds}` verbatim in XML.

An environment variable can be mapped by Spring to that variable's value via an explicit placeholder. That differs from MyBatis applying relaxed binding to names inside XML.

Choose meaningful variable names and use them consistently, avoiding names that look almost identical to a setting while serving a different purpose.

## 11. When Creating SqlSessionFactory Manually in Java

YAML properties do not automatically affect every factory created by application code. If auto-configuration backs off because the application declares its own bean, explicitly apply the configuration pieces needed.

Distinguish two calls:

```java
org.mybatis.spring.SqlSessionFactoryBean factoryBean =
    new org.mybatis.spring.SqlSessionFactoryBean();

// Pass configuration variables:
factoryBean.setConfigurationProperties(properties);
```

and:

```java
org.apache.ibatis.session.Configuration configuration =
    new org.apache.ibatis.session.Configuration();
configuration.setMapUnderscoreToCamelCase(true);
configuration.setDefaultStatementTimeout(10);

// Pass the settings object directly:
factoryBean.setConfiguration(configuration);
```

These two APIs correspond to the two roles discussed. A `Properties` object containing key `defaultStatementTimeout` does not automatically invoke the setter on `Configuration`.

If using `setConfigLocation(...)` to load MyBatis XML, do not simultaneously supply a direct `Configuration` under the standard factory model. You may pass `configurationProperties` for the XML to reference variables.

With multiple factories, each factory must receive its own appropriate settings and variables. A global property does not automatically distribute differently by mapper package or datasource.

## 12. How to Inspect Actual Values

Once Spring has created the factory, inspect the effective settings:

```java
org.apache.ibatis.session.Configuration configuration =
    sqlSessionFactory.getConfiguration();

boolean camelCase = configuration.isMapUnderscoreToCamelCase();
Integer timeout = configuration.getDefaultStatementTimeout();
org.apache.ibatis.session.LocalCacheScope scope =
    configuration.getLocalCacheScope();
```

For variables:

```java
java.util.Properties variables = configuration.getVariables();
String lookupTimeout = variables == null
    ? null
    : variables.getProperty("lookupTimeoutSeconds");
```

These two checks do not replace each other. Having variable `lookupTimeoutSeconds=12` does not prove the timeout setting equals `12`; verify which setter or placeholder applied that variable.

An integration test can assert critical settings and execute a mapper against fixture data. For the camel-case example, assert the `displayName` value after reading column `display_name`, not merely that the application starts.

Do not log the entire variables map if it may contain sensitive data. Inspect only the diagnostic values needed.

## 13. Diagnosing Common Errors

| Symptom | Cause to check |
|---|---|
| Set a setting, but behavior did not change | Was it mistakenly placed in `configuration-properties` with nothing consuming the variable? |
| Factory creation error after adding config XML | Are both `config-location` and `configuration` active? |
| Error parsing timeout string to integer | Placeholder was not substituted or variable value is not a valid number |
| A variable is not found | Case mismatch or naming format mismatch between YAML and XML |
| Works in one profile, fails in another | Different configuration sources or environment overrides |
| Property set, but custom factory ignores it | Manual factory code did not apply the corresponding properties/settings |
| Variable exists in `getVariables()`, but setting differs from expectation | Variable was never consumed, or consumer/override differs from expected |
| Mapping works on one statement, fails on another | Separate result map, alias, or mapping config; not solely global settings |

When an error occurs, pinpoint whether it lies in Spring binding, MyBatis variable substitution, XML parsing, or mapper execution. Fixing at the right layer is usually simpler than switching the entire configuration style.

## 14. Organizing Configuration Clearly

For applications not needing a separate MyBatis config XML, use `mybatis.configuration` for standard settings and use `configuration-properties` only when placeholders genuinely require configuration variables.

For applications already using XML as the source of settings, use `config-location` and supply variables from Spring Boot via `configuration-properties`. Keep variable names clear and avoid declaring the same setting in multiple places without a rule.

The boundary to remember is: `configuration-properties` supplies values to reference; `Configuration` holds the final behavior MyBatis executes. When a configuration has no effect, trace the path from input value to actual setting rather than looking only at a key name that seems right.