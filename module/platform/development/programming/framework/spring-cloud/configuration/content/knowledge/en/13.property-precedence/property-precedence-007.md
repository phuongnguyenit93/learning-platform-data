# Explaining a Value by Its Origin Instead of Guessing by Filename

When a Spring Boot property exists in multiple files or configuration sources, looking at filenames is not enough to know which value the application is using. Config Server can combine shared configuration with profile-specific and application-specific configuration; Config Client then merges remote property sources with local configuration, environment variables, and launch arguments. A property can be overridden across several layers before being bound into a bean.

To explain a value accurately, trace from the request the client sends to Config Server, through the property sources returned by the server, the precedence order in the Spring `Environment`, and the final value used by the application. Origin information tells you which file, environment variable, or source supplied the property; checking binding confirms whether the bean actually received that value.

This lesson walks through evidence-based tracing. You will learn how to distinguish filenames from the actual winning source, read Config Server responses, inspect `PropertySource` entries and origins, detect runtime overrides, and investigate cases where `Environment` is right yet a bean still holds a different value.

After this lesson, you can:

- Explain why a configuration filename does not prove the effective value.
- Identify the exact application, profile, and label requested by Config Client.
- Read the `propertySources` list in a Config Server response.
- Trace precedence order and origin of a key in the Spring `Environment`.
- Distinguish the value in `Environment` from the value bound into a bean.
- Analyze overrides from environment variables, JVM options, and command-line arguments.
- Use Actuator, logs, and tests to prove which source supplied a value.

## 1. Why Can't You Guess the Source from a Filename?

A Git repository often contains files like:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
~~~

From the names, we know their intended scopes differ:

- <code>application.yml</code>: shared default configuration.
- <code>application-prod.yml</code>: shared configuration when the <code>prod</code> profile is requested.
- <code>orders-service.yml</code>: configuration specific to the <code>orders-service</code> application.
- <code>orders-service-prod.yml</code>: configuration specific to the <code>prod</code> profile of that application.

These names help Config Server locate and organize configuration sources. They are not sufficient to conclude the final value a bean uses, because:

1. The client may send a different application name or profile than expected.
2. The label may point to a different commit than the one the investigator is viewing.
3. Config Server may use multiple search paths or multiple backends.
4. A single key may appear in multiple property sources.
5. Config Client may receive override values from local sources.
6. Environment variables or command-line arguments may alter the value after remote configuration loads.
7. A bean may have default values, conversion logic, or custom reassignment logic.

Thus, the answer "this value comes from <code>orders-service-prod.yml</code>" is only valid once you verify it is the source providing the effective value. A file may contain a key that gets overridden by another source; a file may lack a key while the application still receives a value from a shared source or the runtime environment.

## 2. Tracing Flow from Request to Effective Value

The process can be divided into four stages:

~~~mermaid
flowchart TD
    A["Config Client starts up"] --> B["Actual Application / Profile / Label"]
    B --> C["Config Server handles request"]
    C --> D["Environment and propertySources list"]
    D --> E["Config Client loads into Spring Environment"]
    E --> F["PropertySource order and override sources"]
    F --> G["Placeholder / type conversion / binding"]
    G --> H["Bean value and application behavior"]
    H --> I["Cross-check origin, logs, and tests"]
~~~

Each stage answers a question:

| Stage | Question to Verify | Evidence |
|---|---|---|
| Request | Which configuration did the client request? | Client logs, application/profile/label, URL |
| Config Server | Which sources did the server find? | HTTP response, <code>propertySources</code>, version/ref |
| Spring Environment | Which source wins on overlapping keys? | <code>PropertySource</code> order, Actuator <code>env</code>, origin |
| Binding and usage | Which value did the bean actually receive? | Actuator <code>configprops</code>, debugger, integration test |

Do not skip the first stage. If the client is sending <code>orders-service/staging/main</code>, reading <code>orders-service-prod.yml</code> on a release branch will not explain the current response.

## 3. Verify Application, Profile, and Label First

Config Server typically receives requests in the form:

~~~http
GET /{application}/{profile}/{label}
~~~

Example:

~~~http
GET https://config.internal/orders-service/prod/release-2026.11
~~~

Each of the three components has a distinct meaning:

| Component | Common Source | What to Verify |
|---|---|---|
| Application | <code>spring.application.name</code> | Is it the right service name and does it match repository conventions? |
| Profile | <code>spring.profiles.active</code> and activated profiles | Does it match the profile expected by the deployment pipeline? |
| Label | <code>spring.cloud.config.label</code> or server default label | Which branch, tag, or commit does it point to? |

### Application name

If <code>spring.application.name</code> is wrong, Config Server may fail to find the intended application-specific file. If <code>application.yml</code> still exists, the request may receive shared configuration and return HTTP 200. Therefore, a successful connection does not prove the application name is right.

### Profile

Profiles can be supplied from configuration files, environment variables, or launch arguments. In an application, multiple profiles can be active simultaneously. Check the actual profile list in startup logs and in the Config Server response rather than assuming from a single file's expected values.

### Label

The label determines the version of the configuration source. Two people opening <code>orders-service-prod.yml</code> on two different commits can see different values. During investigation, record the label and version/commit actually served by Config Server if provided in response metadata.

Do not start by opening a file by name and inferring the request. Start with the actual request, then cross-check the repository.

## 4. Reading the Environment Returned by Config Server

Call the endpoint with the exact application, profile, and label:

~~~bash
curl -i "https://config.internal/orders-service/prod/release-2026.11"
~~~

A Config Server response typically includes fields such as:

- <code>name</code>: requested application.
- <code>profiles</code>: processed profiles.
- <code>label</code>: requested or resolved label.
- <code>version</code>: Git version if supplied by the backend.
- <code>propertySources</code>: property sources assembled by the server.

Illustrative example:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "orders-service-prod.yml",
      "source": {
        "orders.http.read-timeout": "7s"
      }
    },
    {
      "name": "application-prod.yml",
      "source": {
        "orders.http.read-timeout": "5s"
      }
    },
    {
      "name": "application.yml",
      "source": {
        "orders.http.read-timeout": "3s"
      }
    }
  ]
}
~~~

This is an illustrative response to explain how to read it, not a fixed order for all setups. In a real response, observe the order of <code>propertySources</code> returned by the server and verify the backend, composite order, search paths, and rules of the version in use.

The <code>propertySources[].name</code> field identifies the source the server included in the `Environment`. <code>source</code> shows the raw keys and values from that source. This response is stronger evidence than merely opening a Git file because it reflects what the server resolved for that specific request.

However, the Config Server response does not show every source that may be added on the client side. Environment variables, command-line arguments, system properties, and local files may still join the `Environment` after the client loads remote data.

## 5. PropertySource Order: Finding the Actual Winning Source

The Spring <code>Environment</code> holds <code>PropertySource</code> entries in precedence order. When querying a key, the highest-precedence source containing that key supplies the returned value. Subsequent sources may still contain the same key without being the winning source.

For example, the same key <code>orders.http.read-timeout</code> appears in three sources:

| Property source | Value | Role |
|---|---:|---|
| Shared configuration | <code>3s</code> | Base value |
| Production profile configuration | <code>5s</code> | Environment override |
| Orders production-specific configuration | <code>7s</code> | Service-specific value |

If the actual source order places service-specific configuration ahead of shared configuration, the value may be <code>7s</code>. However, do not conclude solely from filenames. Read the property source order in the response and `Environment`.

### Source Layers That May Participate

A Spring Boot application can have multiple types of sources:

- Property sources from Config Server.
- Local <code>application.yml</code> or <code>application.properties</code>.
- Local profile-specific configuration files.
- Process environment variables.
- JVM system properties (<code>-D...</code>).
- <code>SPRING_APPLICATION_JSON</code>.
- Command-line arguments (<code>--property=value</code>).
- Default values in code or bean constructors.

The exact order depends on the Spring Boot version, whether Config Data API or bootstrap is used, how imports are declared, and Spring Cloud Config override settings. Properties such as <code>spring.cloud.config.allowOverride</code>, <code>spring.cloud.config.overrideNone</code>, and <code>spring.cloud.config.overrideSystemProperties</code> can affect how local sources are allowed to override remote configuration. Do not add these flags by guesswork; check the exact version and the configuration source where they must be declared.

### Example with Command-Line Override

Suppose Config Server returns:

~~~yaml
orders:
  http:
    read-timeout: 7s
~~~

But the process is launched with:

~~~bash
java -jar orders-service.jar --orders.http.read-timeout=9s
~~~

Command-line arguments typically have high precedence in Spring Boot. If placed ahead of the Config Server source in the `Environment`, the application uses <code>9s</code>. The fact that Git still contains <code>7s</code> does not mean Config Server returned the wrong value; the winning source was provided at runtime.

## 6. Distinguish Three Things: Declared Value, Environment Value, and Bean Value

When explaining a configuration, clarify which layer you are referring to.

**Declared value** is the content inside a file or secret store. For example, Git has <code>read-timeout: 7s</code>.

**Environment value** is the result Spring returns after evaluating property sources and placeholders. For example, <code>Environment.getProperty("orders.http.read-timeout")</code> returns <code>9s</code>.

**Bean value** is the value bound or assigned to an application object. A bean might receive <code>9s</code>, or it might convert it, apply a default, or have application logic modify it afterward.

Example table:

| Layer | Value | How to Verify |
|---|---|---|
| Git | <code>7s</code> | Inspect exact repository, label, and commit |
| Config Server response | <code>7s</code> | Read <code>propertySources[].source</code> |
| Spring Environment | <code>9s</code> | Actuator <code>env</code> or <code>Environment.getProperty</code> |
| Bean properties | <code>Duration.ofSeconds(9)</code> | Actuator <code>configprops</code>, debugger, or test |
| Runtime behavior | Actual HTTP client timeout | Inspect library/client configuration and telemetry |

If `Environment` returns <code>9s</code> but the bean keeps <code>7s</code>, check binding and bean lifecycle. If the bean received <code>9s</code> yet the HTTP client still times out after <code>7s</code>, the library may be configured elsewhere or the client may have been constructed before a refresh.

## 7. Using Actuator env to Trace Origin

Spring Boot Actuator provides the <code>env</code> endpoint to inspect property sources and details about a property in the `Environment`. When enabled, the overview endpoint is:

~~~http
GET /actuator/env
~~~

You can query a specific key:

~~~http
GET /actuator/env/orders.http.read-timeout
~~~

The response can show:

- Current value in `Environment`.
- Name of the property source supplying the value.
- Other sources containing the same key.
- Origin metadata, such as the resource file and line position if the source provides it.

Illustrative example:

~~~json
{
  "property": {
    "source": "commandLineArgs",
    "value": "9s",
    "origin": "commandLineArgs"
  },
  "activeProfiles": ["prod"]
}
~~~

Another response might point to an origin from a file:

~~~text
Config resource 'class path resource [application-prod.yml]'
via location 'optional:classpath:/'
- 12:18
~~~

Detailed formatting depends on the Spring Boot version and property source type. Certain sources such as environment variables or custom sources may lack line positions like YAML files.

### Enabling Endpoints in a Controlled Way

Example configuration exposing only needed endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,env,configprops
~~~

These endpoints can reveal hostnames, internal structure, and sensitive information. In production, secure them with authentication/authorization, network restrictions, and masking configuration. Grant value-viewing permissions only to people who truly need them. Never expose <code>/actuator/env</code> to the public Internet, and never paste responses containing secrets into tickets or shared logs.

Depending on the Spring Boot version, you can configure the value display policy for the <code>env</code> endpoint, such as showing values only when the caller is authenticated. Check your version's documentation and choose the most restrictive policy that meets operational needs.

## 8. Using configprops to Confirm Bound Values

The <code>env</code> endpoint shows values in `Environment`. The <code>configprops</code> endpoint lets you inspect beans bound via <code>@ConfigurationProperties</code>.

For example, the application has:

~~~java
@ConfigurationProperties(prefix = "orders.http")
@Validated
public class OrdersHttpProperties {

    @NotNull
    private Duration readTimeout;

    // getters and setters
}
~~~

After registering the properties class, the bean can receive values from `Environment`. The endpoint:

~~~http
GET /actuator/configprops
~~~

can display prefixes, beans, and bound properties. Use this endpoint to answer "what value does the configuration bean currently hold?" instead of looking only at the Config Server response.

If `Environment` and the bean differ, check:

- Whether the prefix or property name matches.
- Whether data types and conversion succeeded.
- Whether the bean has a default field value or constructor parameter.
- Whether multiple beans share the prefix with different configurations.
- Whether the bean was created before the property source was refreshed.
- Whether code has setters, post-processors, or custom reassignment logic.

Not every bean in an application is managed via <code>@ConfigurationProperties</code>. For <code>@Value</code>, constructor configuration, or libraries creating their own clients, inspect the exact place receiving the value.

## 9. Inspecting with Spring Environment in Code

When you need internal diagnostics or integration tests, you can query `Environment` directly:

~~~java
@Component
public class ConfigDiagnostics {

    private final Environment environment;

    public ConfigDiagnostics(Environment environment) {
        this.environment = environment;
    }

    public String readTimeout() {
        return environment.getProperty("orders.http.read-timeout");
    }
}
~~~

To see which sources contain a key, iterate through property sources in order:

~~~java
for (PropertySource<?> propertySource : environment.getPropertySources()) {
    Object value = propertySource.getProperty("orders.http.read-timeout");

    if (value != null) {
        System.out.println(
            propertySource.getName() + " -> " + value
        );
    }
}
~~~

This example is for testing/diagnostics. Do not print all configuration values in production, because property sources can contain passwords, tokens, or URLs with credentials. With a <code>CompositePropertySource</code>, iterate further into child sources to see the specific underlying source. When origin metadata is needed, use the appropriate Spring Boot origin API if the property source supports it; not every source provides an origin.

In tests, verify both the effective value and the expected source. For instance, if production requires the value from Config Server, the test should not just assert <code>read-timeout == 7s</code>, but also check which source supplied <code>7s</code> and ensure no test command-line argument or environment variable overrode it unintentionally.

## 10. Tracing an Example End to End

Suppose <code>orders-service</code> has three files in Git:

~~~yaml
# application.yml
orders:
  http:
    read-timeout: 3s
~~~

~~~yaml
# application-prod.yml
orders:
  http:
    read-timeout: 5s
~~~

~~~yaml
# orders-service-prod.yml
orders:
  http:
    read-timeout: 7s
~~~

The production client declares:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-2026.11
~~~

Meanwhile, the pipeline launches the application with:

~~~bash
java -jar orders-service.jar --orders.http.read-timeout=9s
~~~

Verification steps:

1. Client logs confirm the application is <code>orders-service</code> and the profile is <code>prod</code>.
2. Request/response confirms label <code>release-2026.11</code> and the Git version served by the server.
3. The Config Server response shows the property sources containing key <code>orders.http.read-timeout</code>.
4. Check the order of <code>propertySources</code> to see which remote source takes precedence when multiple overlapping keys exist.
5. Inspect <code>/actuator/env/orders.http.read-timeout</code> on the client. If the origin is <code>commandLineArgs</code>, the effective value is <code>9s</code>.
6. Check <code>/actuator/configprops</code> or the bean in a debugger to confirm <code>OrdersHttpProperties.readTimeout</code> bound to 9 seconds.
7. If the HTTP client still uses 7 seconds, inspect where the client is initialized and whether it is recreated after configuration changes.

An evidence-backed conclusion would state: Git holds base and profile/service values; Config Server returned the property sources corresponding to the request; the command line provided a higher-precedence value in `Environment`; and the bean bound that runtime value. This explanation identifies both the source and the mechanism instead of attributing the outcome to whichever filename looks most specific.

## 11. Composite Repositories and Multiple Backends

When Config Server uses a composite repository, a property may appear from multiple backends, such as Git and Vault. Backend ordering and failure policies affect the property sources returned by the server.

In this case, additionally record:

- Configured backends and their <code>order</code> or list order.
- Which backend supplies the property source containing the key.
- Whether the label applies to every backend in the composite.
- Whether one failing backend fails the entire request or yields a partial `Environment`.
- Whether the secret backend returns a key with the same name as Git.

Do not deduce the winning source solely from backend type. Inspect the `Environment` response and actual property source order. For secrets, carefully check origin and access permissions; never copy secret values into diagnostic output.

If two backends provide the same key, decide clearly whether that is an intentional override or a design mistake. Properties with the same name but different meanings should be separated into distinct namespaces to avoid confusing dependence on backend order.

## 12. Placeholders and Default Values Also Affect Origin

A value can be constructed from a placeholder rather than declared directly:

~~~yaml
orders:
  inventory:
    base-url: "https://${platform.inventory.host}:8443"
~~~

When tracing <code>orders.inventory.base-url</code>, locate both:

1. The property source containing the placeholder expression.
2. The property source supplying <code>platform.inventory.host</code>.

If the host is overridden by a client-side environment variable, the final URL can use that host even though the expression is declared in Git. If the placeholder has a default such as <code>${platform.inventory.host:localhost}</code>, the application can fall back to <code>localhost</code> when the key is missing. The origin of the URL property may point to the file containing the expression while the referenced value comes from a different source.

Therefore, a resolved property can depend on multiple sources. When reporting an incident, identify both the source containing the placeholder and the source supplying each referenced part.

## 13. Common Diagnostic Mistakes

| Premature Conclusion | Why It Lacks Sufficient Evidence | How to Verify |
|---|---|---|
| "The value is in the profile file, so it is winning" | Another source may have higher precedence | Read `propertySources` and origin |
| "Config Server returned 200, so config is right" | Application/profile may be wrong or required keys may be missing | Check the request and individual properties |
| "Git changed, so the app is using the new value" | Client may use an old label or has not refreshed/restarted | Check label, version, and `Environment` |
| "Actuator env is right, so the bean must be right" | Binding or code logic may change the value | Check `configprops` and the bean |
| "An environment variable exists, so it always wins" | Source order depends on configuration and version | Inspect actual `Environment` |
| "A property source name with a filename is the full origin" | Source names do not always include line positions or per-key provenance | Inspect origin metadata if available |
| "One replica behaves this way, so all replicas match" | Runtime env, profile, label, cache, or server may differ | Compare across instances |

## 14. A Repeatable Tracing Workflow

When asked "why is the application using this value?", follow this sequence:

1. **Record the exact key:** use the canonical name, e.g., <code>orders.http.read-timeout</code>.
2. **Verify the request:** application, profile, label, URL, and Config Client mode.
3. **Read the server response:** which property sources contain the key and which server version/ref was served.
4. **Inspect Environment:** current value, list of sources, and origin.
5. **Look for runtime overrides:** environment variables, system properties, JSON, command line, and local sources.
6. **Check binding:** <code>@ConfigurationProperties</code>, <code>@Value</code>, defaults, and conversions.
7. **Check consumers:** which bean or library actually uses the value.
8. **Compare replicas:** with multiple instances, check the same key on each instance.
9. **Document the conclusion:** state the value, winning property source, origin, and override mechanism.
10. **Fix at the right source:** update the owning source; avoid adding yet another override just to mask symptoms.

A strong conclusion takes the form: "<code>orders.http.read-timeout</code> is currently <code>9s</code>; the value in Config Server is <code>7s</code> in the service's property source; <code>/actuator/env</code> shows <code>commandLineArgs</code> supplied the winning value; bean <code>OrdersHttpProperties</code> bound <code>9s</code>." This answer is verifiable and directs the team to fix the right place.

## 15. Checklist for Explaining a Value's Origin

- [ ] Recorded the exact canonical property name.
- [ ] Verified the actual application name, profile, and label.
- [ ] Identified the version/ref of the Config Server response.
- [ ] Read all <code>propertySources</code> containing the key.
- [ ] Checked precedence order rather than guessing from filenames.
- [ ] Checked local sources, environment variables, system properties, and command line.
- [ ] Checked origin metadata if supported by the property source.
- [ ] Confirmed the value bound into the bean.
- [ ] Checked placeholders, defaults, and code logic that could alter the result.
- [ ] Compared replicas if runtime discrepancies exist.
- [ ] Secured Actuator and avoided exposing secrets in logs or reports.
- [ ] Conclusion clearly states the effective value, winning source, and evidence.

In Spring Cloud Config, filenames help organize and locate configuration, whereas actual provenance must be proven from the request, property sources, `Environment` order, and binding. Tracing through those layers lets a team explain any value with evidence, pinpoint exact override points, and fix configuration at the responsible source.
