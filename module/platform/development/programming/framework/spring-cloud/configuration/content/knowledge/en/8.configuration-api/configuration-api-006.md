# Placeholders and Value Resolution in Returned Content

In a Spring Cloud Config repository, one property can reference another instead of repeating a fixed value. For example, a service URL can be built from a scheme, hostname, and port declared elsewhere. Spring uses placeholders to represent this reference, typically in the form ${property.name} or ${property.name:defaultValue}.

When a Config Client fetches configuration from Config Server, the returned content may still contain placeholder strings. The client-side Spring Environment resolves these references based on the property sources available to the application. Therefore, it is important to understand which values are returned by the server, which are substituted on the client, which source supplies the referenced value, and how precedence order affects the final result.

This lesson covers placeholder syntax, the resolution flow in Spring Cloud Config, combining shared and specific configuration, using default values, detecting unresolved or circular references, and verifying the actual values used by the application.

After this lesson, you will be able to:

- Read and write placeholders in YAML or Properties.
- Explain the difference between raw values in the Config Server response and values resolved by Spring.
- Identify which property source can supply the value for a placeholder.
- Use placeholders to reuse shared configuration and override by profile or service.
- Handle default values, nested placeholders, missing references, and circular references.
- Verify final values using Spring Environment, Actuator, and application tests.

## 1. What Is a Placeholder?

A placeholder is an expression placed inside a configuration value to reference another property. Spring typically uses the syntax:

~~~text
${property.name}
~~~

For example, a file can declare hostname and port separately, then construct a URL from those two properties:

~~~yaml
inventory:
  host: inventory.internal
  port: 8443
  base-url: https://${inventory.host}:${inventory.port}
~~~

The <code>inventory.base-url</code> property has a value computed from two other properties. When Spring resolves the placeholder, the result can be:

~~~text
https://inventory.internal:8443
~~~

Benefits of this approach:

- Avoids repeating the same hostname or port in multiple places.
- Allows changing a single source value and letting dependent properties use the new value.
- Allows using shared configuration as defaults and overriding at the application or profile scope.
- Makes relationships between properties explicit instead of storing many pre-concatenated strings.

A placeholder is a reference evaluated when Spring reads and resolves configuration. It is not interpolation syntax of Git, a YAML parser, or the shell. A syntactically valid YAML file does not mean every placeholder inside it has been resolved.

## 2. Basic Syntax and Default Values

### Required References

~~~yaml
orders:
  inventory:
    base-url: https://${inventory.host}:${inventory.port}
~~~

Here, Spring needs to find both <code>inventory.host</code> and <code>inventory.port</code>. If a value does not exist and has no default, resolution can fail when the property is accessed or bound, depending on where and when it is used.

### References with Default Values

You can provide a default value after a colon:

~~~yaml
orders:
  inventory:
    base-url: ${inventory.base-url:http://localhost:8082}
~~~

If <code>inventory.base-url</code> is not found, Spring uses the default value <code>http://localhost:8082</code>.

General syntax:

~~~text
${property.name:defaultValue}
~~~

The default value is only used when the referenced key cannot be resolved according to placeholder rules. It does not replace business validation. For example, using localhost as a default for production can cause a service to connect to the wrong destination. For required or sensitive properties, it is usually better to let a missing value fail clearly rather than providing an unsafe default.

If the default value contains a colon, such as a URL with a scheme, Spring still parses the default part according to placeholder syntax. Put the expression inside a quoted YAML string when the content contains special characters:

~~~yaml
inventory:
  base-url: "${inventory.base-url:https://inventory.internal:8443}"
~~~

Quoting helps YAML parse the string unambiguously. It does not change Spring's placeholder resolution mechanism.

## 3. What Does Config Server Return and Where Are Placeholders Resolved?

Separate the flow into two stages.

1. **Config Server reads and returns property sources.** The server reads the repository, determines application/profile/label, and builds the Environment response containing property sources. Values from the repository may still be strings containing placeholders.
2. **Config Client loads property sources into Spring Environment.** When the application reads properties through Spring mechanisms such as <code>Environment</code>, <code>@Value</code>, or configuration binding, Spring can resolve placeholders against the client's Environment.

For example, the repository contains:

~~~yaml
# application.yml
platform:
  inventory:
    host: inventory.internal
    port: 8443
~~~

~~~yaml
# orders-service.yml
orders:
  inventory:
    base-url: https://${platform.inventory.host}:${platform.inventory.port}
~~~

The <code>orders-service</code> client requests configuration from Config Server. The response may contain the raw value:

~~~text
orders.inventory.base-url =
https://${platform.inventory.host}:${platform.inventory.port}
~~~

After the property sources are loaded into Spring Environment, the application can resolve it to:

~~~text
https://inventory.internal:8443
~~~

It is crucial that the referenced value is present in the Environment at resolution time. If the shared property source is not loaded, or another source alters the referenced value, the result can differ from expectations.

### Do Not Conflate the Server's Environment with the Client's Environment

A placeholder stored in the repository should not be assumed to automatically pull environment variables from the Config Server process. For example:

~~~yaml
orders:
  inventory:
    base-url: ${INVENTORY_BASE_URL}
~~~

When a Spring Boot application loads property sources, Spring looks up the corresponding property in the client's Environment. If the environment variable exists only on the Config Server machine and not in the client's environment, the client cannot rely on that variable as if it were its own local variable.

If you want a value supplied to the application, provide it via a property source the client receives or via an environment variable/secret mount on the client process itself. Do not rely on Config Server happening to have an environment variable with the same name.

### Non-Spring Consumers

If another system calls Config Server's REST endpoint and reads the JSON directly, it may see unsubstituted placeholder strings. That system needs an equivalent resolution mechanism or must receive pre-processed configuration under an explicit contract. Do not assume every HTTP consumer automatically behaves like a Spring Config Client.

## 4. Placeholders Referencing Between Shared and Specific Configuration

A common organization pattern is declaring baseline values in <code>application.yml</code> and using placeholders in each service's file.

Example:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── inventory-service.yml
~~~

Shared configuration:

~~~yaml
# application.yml
platform:
  inventory:
    host: inventory.internal
    port: 8082
~~~

Order-specific configuration:

~~~yaml
# orders-service.yml
orders:
  inventory:
    base-url: http://${platform.inventory.host}:${platform.inventory.port}
    connect-timeout: 1s
~~~

With the production profile, host/port can be changed in the profile-specific shared file:

~~~yaml
# application-prod.yml
platform:
  inventory:
    host: inventory.prod.internal
    port: 8443
~~~

The <code>orders-service</code> client running with profile <code>prod</code> receives the matching property sources. When placeholders are resolved in the Environment, the URL can become:

~~~text
http://inventory.prod.internal:8443
~~~

If HTTPS is desired, declare the appropriate scheme in the URL property or make scheme a separate property. For example:

~~~yaml
platform:
  inventory:
    scheme: https
    host: inventory.prod.internal
    port: 8443
~~~

~~~yaml
orders:
  inventory:
    base-url: ${platform.inventory.scheme}://${platform.inventory.host}:${platform.inventory.port}
~~~

Separating scheme, host, and port is helpful when multiple services share an endpoint. However, do not split every string into too many tiny properties if they always change together and have no reuse need. Good design clarifies ownership scope and the unit of change for each value.

## 5. Precedence Order and Sources Providing Placeholder Values

Placeholders are looked up across Spring Environment property sources. A higher-precedence source can supply the referenced value even when the placeholder is declared in configuration from Config Server.

For example, Config Server returns:

~~~yaml
platform:
  inventory:
    host: inventory.internal
orders:
  inventory:
    base-url: http://${platform.inventory.host}:8082
~~~

However, the client's runtime environment has the variable:

~~~text
PLATFORM_INVENTORY_HOST=inventory-canary.internal
~~~

If the client environment variable has higher precedence than the remote property source under the current configuration order, the placeholder can resolve to:

~~~text
http://inventory-canary.internal:8082
~~~

Therefore, distinguish:

- **Source containing the placeholder:** where the expression to resolve is declared.
- **Source providing the referenced value:** where the key named in the expression resides.
- **Final value:** the result after Spring resolves it in the Environment.

Precedence between Config Server and local sources depends on how Config Data is loaded and the configured override policy. Properties such as <code>spring.cloud.config.allowOverride</code>, <code>spring.cloud.config.overrideNone</code>, and <code>spring.cloud.config.overrideSystemProperties</code> can affect how local sources are allowed to override remote sources. Verify against the Spring Cloud version in use.

When the result is unexpected, inspect where the referenced value comes from rather than only checking the file containing the placeholder. A stale environment variable can cause a URL to point to a different system even though the Git repository was updated properly.

## 6. Nested Placeholders and Multi-Step References

A placeholder can reference a property that itself contains another placeholder.

Example:

~~~yaml
platform:
  inventory:
    scheme: https
    host: inventory.internal
    port: 8443
    base-url: ${platform.inventory.scheme}://${platform.inventory.host}:${platform.inventory.port}

orders:
  inventory:
    endpoint: ${platform.inventory.base-url}
~~~

The final result for <code>orders.inventory.endpoint</code> can be:

~~~text
https://inventory.internal:8443
~~~

Spring supports resolving nested placeholders in standard configuration mechanisms. However, deeper reference chains are harder to understand and trace. Limit nesting depth and use property names that clearly describe their meaning.

Avoid creating circular dependency chains:

~~~yaml
service:
  first: ${service.second}
  second: ${service.first}
~~~

These two properties depend on each other and have no base value to resolve. Depending on how they are accessed and the resolution mechanism, the result may be a circular reference error or an unresolved placeholder. Design a one-way reference graph rooted in concrete values.

A maintainable rule of thumb:

- Base values such as host, port, and scheme are declared in one place.
- Composite values such as base URL reference base values.
- Service business properties reference the base URL.
- Never let a base property depend back on a service's business property.

## 7. Missing Placeholders, Defaults, and Resolution Errors

When a placeholder cannot find its referenced key, behavior depends on whether the expression has a default value and how the application uses the property.

Example without default:

~~~yaml
orders:
  inventory:
    base-url: http://${platform.inventory.host}:8082
~~~

If <code>platform.inventory.host</code> does not exist, Spring can report an error when resolving the property. The error may surface during bean creation, <code>@ConfigurationProperties</code> binding, or when calling <code>Environment.getProperty</code> with placeholder resolution enabled.

Example with default:

~~~yaml
orders:
  inventory:
    base-url: http://${platform.inventory.host:localhost}:8082
~~~

If host is not found, Spring uses <code>localhost</code>. This is useful for development configuration but can be dangerous if production accidentally falls back to the default value.

Choose defaults according to purpose:

| Property Type | Recommended Handling |
|---|---|
| Required service host in production | Do not use a localhost default; validation must fail when missing |
| Log level | Can use a safe default |
| Fixed internal port in development | Can have an explicit dev default |
| Secret, token, or password | Do not use dummy strings as defaults to mask missing secrets |
| Optional feature flag | Set a safe default and document disabled behavior |

Do not add defaults solely to force the application to start at any cost. Defaults can turn easily caught deployment errors into silent operational bugs.

## 8. Placeholders and Other Configuration Mechanisms

Several mechanisms can appear together in a configuration repository while serving different purposes.

| Mechanism | Example | Purpose |
|---|---|---|
| Spring placeholder | <code>${platform.host}</code> | Reference another property in Environment |
| Placeholder with default | <code>${platform.host:localhost}</code> | Use a fallback value when the key is absent |
| Environment variable | <code>PLATFORM_HOST</code> | Supply a value from the process environment |
| Config Server overrides | <code>spring.cloud.config.server.overrides</code> | Add default/override properties from the server side per Config Server policy |
| Config Server encrypted value | <code>{cipher}...</code> | Represent an encrypted value requiring decryption by Config Server's mechanism |

In particular, <code>{cipher}</code> is not a <code>${...}</code> placeholder. It is a marker for encrypted values in Spring Cloud Config's encryption/decryption mechanism. You cannot substitute an encryption key by creating a property with a matching name, nor should you use placeholders as a substitute for secret management.

Similarly, <code>spring.cloud.config.server.overrides</code> is a mechanism for providing properties from Config Server according to its rules. It is not merely placeholder syntax. When using overrides and placeholders together, inspect the property sources received by the client and confirm the final value.

## 9. Using Placeholders with @Value and @ConfigurationProperties

### With @Value

Resolved properties can be injected into beans:

~~~java
@Component
public class InventoryClient {

    private final String baseUrl;

    public InventoryClient(
            @Value("${orders.inventory.base-url}") String baseUrl) {
        this.baseUrl = baseUrl;
    }
}
~~~

<code>@Value</code> uses Spring placeholders to look up values in Environment. If the property does not exist or a placeholder inside the value cannot be resolved, bean creation can fail.

### With @ConfigurationProperties

For structured configuration groups, prefer <code>@ConfigurationProperties</code>:

~~~yaml
orders:
  inventory:
    base-url: https://${platform.inventory.host}:${platform.inventory.port}
    connect-timeout: 2s
~~~

~~~java
@ConfigurationProperties(prefix = "orders.inventory")
@Validated
public class InventoryProperties {

    @NotBlank
    private String baseUrl;

    @NotNull
    private Duration connectTimeout;

    // getters and setters
}
~~~

Spring Boot's binder processes configuration and placeholders through the Environment mechanism. It can be combined with Bean Validation to catch missing or invalid values. Ensure the validation dependency is present and register the properties class with <code>@ConfigurationPropertiesScan</code> or <code>@EnableConfigurationProperties</code> depending on your application.

If you need to inspect bound values, log select non-sensitive properties or write tests for the configuration bean. Do not log tokens, passwords, URLs with credentials, or resolved secret contents.

## 10. Inspecting Raw Content and Resolved Values

When debugging, know which layer you are observing.

### Viewing What Config Server Returns

Call the endpoint:

~~~http
GET http://config.internal:8888/orders-service/prod/release-2026.11
~~~

The JSON response contains the property source list and values from the repository. A value may still appear in the form:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "propertySources": [
    {
      "name": "orders-service-prod.yml",
      "source": {
        "orders.inventory.base-url": "https://${platform.inventory.host}:8443"
      }
    }
  ]
}
~~~

This is the raw content returned by the server. It is useful for confirming the original file and value found by Config Server.

### Viewing Values on the Client Side

If Spring Boot Actuator is configured and secured, the <code>/actuator/env</code> endpoint can show the property sources and property values in Environment. The <code>/actuator/configprops</code> endpoint helps inspect configuration groups bound into beans.

These endpoints can expose internal configuration and sensitive information. Open them only to authorized operators, configure appropriate masking, and do not expose them over untrusted networks.

Another verification method is writing an integration test that initializes a Spring Context with Config Client or simulated property sources. Tests should verify:

- Placeholder values resolve properly.
- Referenced values come from the expected source.
- Different profiles produce different values when needed.
- Validation fails when required values are missing.
- Local environment variables or arguments do not override unexpectedly.

Do not directly compare the JSON response against the final bean value and immediately conclude there is a bug. Those two artifacts belong to different stages: the response may contain raw placeholders, while Environment/beans hold resolved values.

## 11. Common Mistakes When Using Placeholders

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Value remains literal ${...} string | Consumer reads raw response or resolution was not invoked | Check whether JSON is read directly or Spring Environment is used |
| Placeholder cannot find key | Referenced property source not loaded or wrong key name | Check key in Environment and server response |
| URL points to old host | Environment variable or higher-precedence source overrides it | Check which source supplies the referenced value |
| Default value used in production | Referenced key is missing but fallback exists | Check profile, label, and validation |
| Different instances get different results | Inconsistent environment variables, profiles, or local sources | Compare Environment across instances |
| Error during bean creation | Missing required placeholder or circular reference | Read the root cause in the exception |
| Config Server response unexpected | Wrong application/profile/label or repository/search path | Check the request and propertySources |

Several root causes to distinguish:

- **Wrong key name:** <code>platform.inventory.hostname</code> differs from <code>platform.inventory.host</code>.
- **Wrong scope:** the value is declared in a service-specific file of another service.
- **Wrong profile:** the client does not load the profile file containing the referenced value.
- **Wrong label:** the client reads an older Git version that does not yet have the new property.
- **Local override:** an environment variable or runtime argument supplies a different value.
- **Wrong consumer:** the program reads raw JSON without running Spring's placeholder mechanism.

## 12. Workflow for Designing and Handling Placeholders

When adding a placeholder, follow this order:

1. **Choose the source key:** identify the base property such as host, port, scheme, or timeout.
2. **Choose the scope:** place the key in shared, profile-specific, or service-specific configuration based on actual ownership.
3. **Declare the reference:** use a clear, namespaced key name and avoid circular dependencies.
4. **Decide on fallbacks:** only add defaults when that value is safe for the target environment.
5. **Verify source and precedence:** confirm the property source containing the referenced value is not unintentionally overridden.
6. **Test binding:** confirm the value in Environment and configuration beans matches expectations.
7. **Verify post-release:** compare instances, profiles, and labels when running multiple replicas.

When a placeholder fails to resolve, start from the specific failing expression. Identify the key name it references, then search for that key in the server's property sources and the client's Environment. If the server response lacks the key, check the repository, profile, and label. If the response has the key but the client cannot see it, check Config Data loading and precedence order. If Environment has the key yet the bean is still wrong, check binding, data types, and bean lifecycle.

## 13. Complete Example: Configuring Service URLs by Environment

Repository:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
~~~

Shared configuration:

~~~yaml
# application.yml
platform:
  inventory:
    scheme: http
    host: inventory-service
    port: 8082
~~~

Shared production configuration:

~~~yaml
# application-prod.yml
platform:
  inventory:
    scheme: https
    host: inventory.prod.internal
    port: 8443
~~~

Order-specific configuration:

~~~yaml
# orders-service.yml
orders:
  inventory:
    base-url: ${platform.inventory.scheme}://${platform.inventory.host}:${platform.inventory.port}
    connect-timeout: 2s
~~~

Client declaration:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config.internal:8888"
  cloud:
    config:
      label: release-2026.11
~~~

When the client fetches configuration, Config Server returns the property sources matching <code>orders-service</code>, profile <code>prod</code>, and the release label. The raw value of <code>orders.inventory.base-url</code> may still be a placeholder expression. When Spring resolves it in Environment, the keys <code>platform.inventory.scheme</code>, <code>platform.inventory.host</code>, and <code>platform.inventory.port</code> are retrieved from the matching sources. Expected final value:

~~~text
https://inventory.prod.internal:8443
~~~

If the application runs with profile <code>dev</code>, shared values in <code>application.yml</code> can yield the URL:

~~~text
http://inventory-service:8082
~~~

If an environment variable on the client overrides <code>PLATFORM_INVENTORY_HOST</code>, the URL can use the host supplied by the environment variable, depending on precedence order. Therefore, for production deployments, the pipeline must ensure profiles, labels, and environment variables are controlled consistently.

## 14. Placeholder Usage Checklist

- [ ] Placeholders have clear, consistent, namespaced key names.
- [ ] Property sources containing referenced values are loaded under the active profile/label.
- [ ] Confirmed that placeholders are resolved in the client-side Spring Environment.
- [ ] Do not rely on environment variables existing only on Config Server to supply values to clients.
- [ ] Default values are safe and appropriate for the environment; required properties have validation.
- [ ] No circular reference chains or overly deep nesting that is hard to trace.
- [ ] Checked precedence order and the sources supplying referenced values.
- [ ] Distinguished raw Config Server responses from values resolved by Spring.
- [ ] Non-Spring consumers have explicit contracts for handling placeholders.
- [ ] Resolved secrets or sensitive values are not logged.
- [ ] Tested outcomes across every supported profile and label.

Placeholders help centralized configuration avoid repeating baseline values and express relationships between properties. For stable results, know what content Config Server returns, which Environment Config Client resolves in, which property source supplies the referenced value, and which source holds precedence. When these relationships are clearly designed and tested, configuration can be reused while keeping the right values for every service and environment.
