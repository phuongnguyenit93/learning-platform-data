# Comparing Environment Variables, System Properties, and Command-Line Arguments

A Spring Boot property can be declared in a configuration file, an OS environment variable, a Java system property, or a command-line argument. When the same key appears in multiple sources, Spring Boot selects a value according to the precedence order of its `PropertySource` entries. Understanding this order helps determine why a running service uses a timeout, port, or profile different from the value in the configuration repository.

Among the three sources commonly used in deployment, the precedence order from lowest to highest is: **environment variables → Java system properties → Spring Boot command-line arguments**. A higher-precedence source overrides the same key from a lower-precedence source. This is one part of Spring Boot's complete order; other sources such as `SPRING_APPLICATION_JSON`, test properties, or default configuration can also participate.

## 1. How Do the Three Configuration Sources Differ?

| Source | How It Is Provided | Example | Typical Scope |
|---|---|---|---|
| Environment variable | Set in the process environment before launch | `ORDERS_TIMEOUT=4s` | Containers, Kubernetes, hosts, pipelines |
| Java system property | Passed to the JVM with the `-D` option | `-Dorders.timeout=5s` | A single JVM run or configured in a service wrapper |
| Command-line argument | Passed to the application via options starting with `--` | `--orders.timeout=750ms` | Temporary override when running or testing |

All three approaches ultimately place values into the Spring `Environment`, but they are created at different stages and layers:

- Environment variables belong to the operating system or the process execution environment. The JVM reads them from the environment at startup.
- Java system properties belong to the JVM and are accessed via `System.getProperties()`. `-D` options are processed by the JVM before the Spring Boot application starts.
- `--key=value` arguments are parsed by Spring Boot from the application arguments and added to the `Environment` by default.

Do not confuse `-Dorders.timeout=5s` with `--orders.timeout=5s`. Both can appear on the same command line, but one is a JVM option while the other is an application property handled by Spring Boot.

## 2. Precedence Order in Spring Boot

Spring Boot has a defined `PropertySource` order. Sources evaluated later can override sources evaluated earlier. For the three sources covered here, the order is:

1. OS environment variables.
2. Java system properties.
3. Spring Boot command-line arguments.

Therefore:

```text
application.yml / Config Data
        |
        v
OS environment variables
        |
        v
Java system properties (-D)
        |
        v
Spring Boot command-line options (--key=value)
        |
        v
Effective value in Environment
```

This diagram focuses on common deployment sources. In the current full order, Config Data (including configuration files and imported data) is evaluated before environment variables; `SPRING_APPLICATION_JSON` sits after servlet/JNDI parameters and before command-line arguments; test-specific sources can have even higher precedence. Therefore, do not use this simplified diagram to deduce every complex scenario.

For example, `application-prod.yml` declares:

```yaml
orders:
  timeout: 2s
```

The process simultaneously receives these values:

```text
ORDERS_TIMEOUT=4s
-Dorders.timeout=5s
--orders.timeout=750ms
```

The final value in the Spring `Environment` is `750ms`, because command-line arguments have higher precedence than system properties and environment variables. If `--orders.timeout` is omitted, the effective value becomes `5s`. If `-Dorders.timeout` is also omitted, the value becomes `4s`. If none of the three sources provide the key, the application uses the value from Config Data or the defined default.

## 3. Naming Environment Variables Correctly

Spring property names typically use canonical lowercase dot-separated form, such as `orders.timeout` or `spring.application.name`. Environment variable names are constrained by OS naming rules, so Spring Boot supports relaxed binding through these steps:

1. Replace dots (`.`) with underscores (`_`).
2. Remove hyphens (`-`).
3. Convert the entire name to uppercase.

Examples:

| Property Name | Environment Variable Name |
|---|---|
| `server.port` | `SERVER_PORT` |
| `spring.application.name` | `SPRING_APPLICATION_NAME` |
| `orders.timeout` | `ORDERS_TIMEOUT` |
| `spring.main.log-startup-info` | `SPRING_MAIN_LOGSTARTUPINFO` |
| `my.service[0].other` | `MY_SERVICE_0_OTHER` |

Note that hyphens are removed rather than replaced with underscores. For example, `spring.main.log-startup-info` becomes `SPRING_MAIN_LOGSTARTUPINFO`, not `SPRING_MAIN_LOG_STARTUP_INFO`.

On Linux, you can set a variable for a single invocation:

```bash
ORDERS_TIMEOUT=4s java -jar order-service.jar
```

Or export it in the current shell:

```bash
export ORDERS_TIMEOUT=4s
java -jar order-service.jar
```

In PowerShell:

```powershell
$env:ORDERS_TIMEOUT = '4s'
java -jar order-service.jar
```

A variable set in PowerShell only applies to child processes launched from that session and their subsequent child processes. To change the environment for a Windows Service, set the variable in the service configuration or appropriate system environment and restart the service.

### Environment Variables for Lists and Maps

For list properties, element indices are placed between underscores. For example:

```text
my.service[0].other
```

maps to:

```text
MY_SERVICE_0_OTHER
```

When binding environment variables to a `Map`, Spring Boot lowercases the variable name before constructing the Map key. For example, `MY_PROPS_VALUES_KEY=value` creates key `key` in the `values` map. The value on the right side of `=` preserves its letter case.

## 4. Passing Java System Properties with `-D`

Java system properties use the property name directly, preserving dots and hyphens. Place `-D` before `-jar` or before the main class name so the JVM recognizes the option:

```bash
java -Dorders.timeout=5s -Dserver.port=9090 \
  -jar order-service.jar
```

In this example:

- `orders.timeout` has a system property value of `5s`.
- `server.port` has a system property value of `9090`.
- These values can override environment variables and Config Data with the same name.

The position of `-D` matters. The following command does not set a Java system property:

```bash
java -jar order-service.jar -Dorders.timeout=5s
```

Everything after `-jar order-service.jar` is passed to the application as program arguments. Spring Boot does not treat `-Dorders.timeout=5s` as a JVM system property. If you want to set a Spring property via application arguments, use the syntax `--orders.timeout=5s`.

System properties can also be set in startup scripts, service wrappers, or platform JVM settings. Because system properties apply to a single JVM, they are often useful when multiple applications run on one machine and each JVM needs different values.

## 5. Overriding with Spring Boot Command-Line Arguments

By default, `SpringApplication` converts option arguments starting with `--` into properties in the Spring `Environment`:

```bash
java -jar order-service.jar \
  --orders.timeout=750ms \
  --server.port=9100
```

Command-line arguments have higher precedence than system properties and environment variables. They are suitable for one-off runs, quick testing, or diagnosing a single instance.

Non-option arguments, such as `repair-index`, can still be read by the application via `ApplicationArguments`, but they do not automatically become named properties in the `Environment`.

Spring Boot allows disabling the inclusion of command-line options in the `Environment` with:

```java
SpringApplication application = new SpringApplication(OrderServiceApplication.class);
application.setAddCommandLineProperties(false);
application.run(args);
```

Use this setting only when the application intentionally disallows command-line arguments from overriding configuration. When disabled, `--key=value` options no longer participate in default property precedence; the application can still inspect them via the arguments API if designed to do so.

## 6. Complete Example with Spring Cloud Config Client

Suppose Config Server returns configuration from Git for `order-service` and the `prod` profile:

```yaml
# order-service-prod.yml in the configuration repository
orders:
  timeout: 2s
  retry-limit: 3

server:
  port: 8080
```

The Config Client declares the remote source:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

In the deployment environment, the team sets environment variables:

```text
ORDERS_TIMEOUT=4s
SERVER_PORT=8081
```

The service wrapper adds a JVM system property:

```bash
java -Dorders.timeout=5s -jar order-service.jar
```

If an operator needs to run an instance for verification, they add an argument:

```bash
java -Dorders.timeout=5s -jar order-service.jar \
  --orders.timeout=750ms
```

Result:

| Property | Config Server | Environment | System property | Command line | Effective Value |
|---|---:|---:|---:|---:|---:|
| `orders.timeout` | `2s` | `4s` | `5s` | `750ms` | `750ms` |
| `orders.retry-limit` | `3` | Absent | Absent | Absent | `3` |
| `server.port` | `8080` | `8081` | Absent | Absent | `8081` |

When the command-line argument is removed, `orders.timeout` reverts to `5s`. When the system property is also removed, it reverts to `4s`. When the environment variable is removed as well, the `2s` value from Config Server is used. This lets you inspect each override layer without modifying the configuration repository.

With a Spring Cloud Config Client using Config Data import (`spring.config.import=configserver:...`), remote configuration is loaded during Config Data processing. Under Spring Boot's order, environment variables, system properties, and command-line options are evaluated after Config Data and can therefore override remote values. A composite repository only determines the ordering within the configuration portion returned by Config Server.

If the project still uses the legacy Config First Bootstrap mechanism (`bootstrap.yml` or `spring-cloud-starter-bootstrap`), note Spring Cloud's specific rules: remote property sources have higher precedence than local property sources by default and disallow client-side overrides. To allow local system properties, environment variables, and command-line arguments to override, the remote property source must declare `spring.cloud.config.allow-override=true`. When enabled, `spring.cloud.config.override-system-properties` defaults to `true`; if set to `false`, system properties, environment variables, and command-line arguments can still override remote values, while local config files cannot. If you want all local property sources to be able to override, set `spring.cloud.config.override-none=true`. These flags must be placed in the remote configuration; declaring them locally does not grant override permission to the client.

Therefore, before applying precedence examples, confirm whether the Config Client is using Config Data import or legacy bootstrap. The two configuration loading mechanisms follow different rules for placing remote property sources.

## 7. Other Sources That Can Alter the Outcome

The order of the three sources in this lesson is only part of the complete precedence hierarchy. When an effective value is unexpected, also check:

- `SPRING_APPLICATION_JSON` or `spring.application.json`: supplies a JSON block of properties. In the current order, the JSON source is evaluated after system properties but before command-line options.
- Test properties such as `@SpringBootTest(properties=...)`, `@DynamicPropertySource`, and `@TestPropertySource`: can override deployment sources during tests.
- `SpringApplication.setDefaultProperties`: supplies low-precedence default values.
- `@PropertySource`: adds property sources when the context refreshes; some early-read properties such as `logging.*` and `spring.main.*` may not be suitable to configure this way.
- Other Config Data files, profile-specific files, and `spring.config.import`: import order and file locations can affect values before environment/JVM/command-line sources are applied.
- `spring.cloud.config.server.overrides`: a Config Server-side property; if configured, the override values are included in the configuration source the server returns to the client.

Do not confuse `SPRING_APPLICATION_JSON` with ordinary environment variables. The JSON payload is a separate property source with its own precedence rule. Similarly, test properties can cause a test to see a different value than the actual running application.

## 8. Verifying the Active Value

When the application receives an unexpected value, check starting from the specific property key and the name of the source providing it.

### Using Spring Boot Actuator

If Actuator is installed and the `env` endpoint is exposed in a controlled manner, you can query a property:

```bash
curl -sS http://localhost:8080/actuator/env/orders.timeout
```

This endpoint can show the resolved value and the property source supplying it. The property source list reveals which environment variables, system properties, command-line arguments, or Config Data entries contain the same key. The `configprops` endpoint is useful for inspecting values bound into `@ConfigurationProperties` beans.

Expose diagnostic endpoints only on administrative networks or to authorized identities. Keep sanitization in place for passwords, tokens, and sensitive values; never enable displaying all values in production just to track down a single configuration issue.

### Inspecting System Properties in Java

You can read a JVM system property directly:

```java
String timeout = System.getProperty("orders.timeout");
```

This code only reads the system property. It does not return the final Spring `Environment` value if the winning value came from an environment variable, Config Data, or the command line. To read the resolved value, use `Environment`:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
class TimeoutReporter {

    TimeoutReporter(Environment environment) {
        String timeout = environment.getProperty("orders.timeout");
        // Uses the value resolved by Spring according to PropertySource order.
    }
}
```

In real applications, bind structured configuration with `@ConfigurationProperties` and verify values after binding. Avoid scattering `System.getenv()` or `System.getProperty()` calls across business logic, as that bypasses Spring Boot's merging and type conversion mechanisms.

## 9. Common Mistakes When Comparing the Three Sources

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Environment variable does not override file | Variable name does not follow relaxed binding rules or the process did not receive it | Check dots, hyphens, uppercase letters, and the environment of the target process |
| System property has no effect | `-D` placed after `-jar` or after the main class name | Move `-Dkey=value` before `-jar` |
| Command-line argument does not override | Used `-Dkey=value` instead of `--key=value`, or the app disabled command-line property sources | Use `--key=value` and check `setAddCommandLineProperties` |
| Config Server returns a different value than the client uses | Client-side env/JVM/CLI source overrides remote configuration | Inspect `/actuator/env` on the specific instance |
| Running in the IDE differs from running as a service | IDE, shell, container, or service has different environments and launch arguments | Compare the actual launch configuration of each environment |
| Tests see a different value than production | Test property sources have high precedence | Check `@SpringBootTest`, `@DynamicPropertySource`, `@TestPropertySource` |
| Bound value differs from Environment value | Wrong prefix, conversion, validation, default, or bean retains an old value | Check `env`, `configprops`, and the configuration class |

An important rule: always check the environment of the exact running process. A variable set in your current terminal does not automatically change the environment of an already-running service. Likewise, modifying JVM options requires restarting the JVM to take effect.

## 10. Operational Conventions to Avoid Unintended Overrides

- Put sensible default values in Config Data or remote configuration so environments can start using shared conventions.
- Use environment variables for environment-dependent values such as hostnames, ports, or platform-provided limits.
- Use system properties when configuring settings specific to a single JVM or service wrapper.
- Use `--key=value` arguments for one-off runs, testing, or intentional actions; document them if kept long-term in deployment manifests.
- Avoid declaring the same key across multiple layers without a reason; if you do, document which source is allowed to override.
- Never pass passwords or tokens on the command line, as they can appear in process lists, logs, or shell history; use a secret manager and platform secret injection mechanisms.
- Verify the effective value and its source on the exact instance before concluding Config Server returned the wrong data.
- After investigating, remove temporary overrides so the instance returns to configuration managed by the standard workflow.

## 11. Rules to Remember

- Among the three sources compared, environment variables have the lowest precedence, system properties come next, and `--key=value` command-line options have the highest precedence.
- Environment variables use uppercase names, replacing `.` with `_` and removing `-`.
- Java system properties use `-Dkey=value` before `-jar`.
- Spring Boot command-line arguments use `--key=value`; this property source can be disabled with `setAddCommandLineProperties(false)`.
- Configuration from Spring Cloud Config acts as Config Data on the client side and can still be overridden by higher-precedence sources.
- `System.getProperty()` only reads JVM system properties; `Environment.getProperty()` reads the value resolved by Spring.
- Use Actuator `env` and `configprops` to inspect sources and bound values while keeping diagnostic endpoints protected.
- Do not pass secrets via the command line; prefer platform secret management mechanisms.
- If using legacy Config First Bootstrap, check `allow-override`, `override-system-properties`, and `override-none` in the remote property source before assuming local overrides are allowed.

When explaining why a property has a specific value, start from the property key, list the sources declaring that key, and apply Spring Boot's precedence order. For environment variables, system properties, and command-line arguments, the rule is clear: sources applied later can override earlier ones. Inspecting `Environment` on the exact running process reveals which value the application is actually using.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Binding From Environment Variables](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.relaxed-binding.environment-variables)
- [Spring Cloud Config Client — Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Context — Overriding Remote Properties](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#overriding-the-values-of-remote-properties)
- [Spring Cloud Config — Property Overrides](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/property-overrides.html)
