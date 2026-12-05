# Address in import vs. spring.cloud.config.uri

Config Client needs to know the Config Server address before it can fetch remote configuration. In Spring Cloud Config, this address typically appears in two places: a URL written directly in <code>spring.config.import</code> under the Config Data API, or the <code>spring.cloud.config.uri</code> property commonly found in the legacy bootstrap model.

The two declarations are related, but they are not completely interchangeable. <code>spring.config.import</code> is the mechanism that brings Config Server into modern Spring Boot's configuration loading process. <code>spring.cloud.config.uri</code> is the property specifying the server location; it was commonly used in the legacy bootstrap context and can also provide a default URL when the import does not write a specific URL. Understanding the exact role and read timing of each property helps avoid calling Config Server twice, using the wrong address, or starting the application with unexpected configuration.

This lesson explains the difference between the two approaches, URL selection, the effect of optional/mandatory imports, profiles and labels, precedence order, migrating from bootstrap to Config Data API, and diagnosing when the client fails to connect.

After this lesson, you will be able to:

- Distinguish the <code>spring.config.import</code> mechanism from the <code>spring.cloud.config.uri</code> property.
- Identify the appropriate declaration for Config Data API and legacy bootstrap context.
- Understand explicit URLs in import and default URLs from <code>spring.cloud.config.uri</code>.
- Configure application name, profile, label, and optional/mandatory policy.
- Recognize the risks of enabling both configuration loading mechanisms simultaneously.
- Migrate client configuration and verify the actual server address used by the application.

## 1. When Does Config Client Need the Config Server Address?

A Spring Boot application can load configuration from many sources: local YAML files, environment variables, JVM arguments, Config Server, and other sources. To fetch centralized configuration, Config Client must know the server early enough to load remote property sources.

General flow:

~~~mermaid
flowchart TD
    A["Spring Boot starts up"] --> B{"Configuration loading mechanism"}
    B --> C["Config Data API"]
    B --> D["Legacy bootstrap context"]
    C --> E["spring.config.import"]
    E --> F["configserver: address in import or default URL"]
    D --> G["spring.cloud.config.uri"]
    F --> H["Call Config Server"]
    G --> H
    H --> I["Receive Environment / property sources"]
    I --> J["Spring Environment and binding"]
    J --> K["Initialize application beans"]
~~~

The two branches represent two integration approaches across two generations of configuration loading mechanisms:

- **Config Data API:** Spring Boot loads configuration locations through <code>spring.config.import</code>. This is the recommended approach for modern Spring Boot applications using Spring Cloud Config.
- **Bootstrap context:** Spring Cloud creates a bootstrap context before the main application context to fetch remote configuration. In this model, <code>spring.cloud.config.uri</code> is typically declared in <code>bootstrap.yml</code> or <code>bootstrap.properties</code>.

The key point is that the URL must be available before Config Client executes the request. If the property is placed in a file that is only loaded after that point, the client might not see the address or might fall back to the default value.

## 2. spring.config.import: Declaring Config Server as a Configuration Source

The Config Data API was introduced in Spring Boot 2.4. With a compatible Spring Cloud Config version, the client declares Config Server in <code>spring.config.import</code>:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config.internal:8888"
~~~

The <code>configserver:</code> scheme tells Spring that this location is handled by the Config Server Config Data Location Resolver. The URL following it specifies the server address.

The client sends a request matching the application name and profile, typically to an endpoint of the form:

~~~http
GET http://config.internal:8888/orders-service/prod
~~~

If a label is specified, the client also sends the label per Config Client's mechanism:

~~~yaml
spring:
  cloud:
    config:
      label: release-2026.11
~~~

### Mandatory and optional imports

If declared as:

~~~yaml
spring:
  config:
    import: "configserver:http://config.internal:8888"
~~~

the location is mandatory. If the client cannot fetch configuration from the server, configuration loading normally fails and the application does not start.

If declared as:

~~~yaml
spring:
  config:
    import: "optional:configserver:http://config.internal:8888"
~~~

the client can continue starting up when the remote configuration source is unreachable. In that case, the application needs local configuration or safe fallbacks to operate.

The <code>optional:</code> prefix does not mean Config Server is skipped without trying. It only changes how Spring handles a failure to load that location. If a production application needs datasource URLs, internal endpoints, or security policies from Config Server, using optional can cause the application to continue with missing configuration or default values. Choose based on how critical the configuration is.

### Using import without an explicit URL

You can declare:

~~~yaml
spring:
  config:
    import: "configserver:"
~~~

When the location does not specify a URL, Config Client uses the default Config Server address. The common default value is <code>http://localhost:8888</code>. You can set a different default address with <code>spring.cloud.config.uri</code>:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:"
  cloud:
    config:
      uri: https://config.internal
~~~

This separates the two roles: <code>spring.config.import</code> enables loading from Config Server; <code>spring.cloud.config.uri</code> provides the default address for a location without a specific URL.

When a URL is written directly in the import, treat that URL as the address for that location. Do not declare a different explicit URL in the import and expect <code>spring.cloud.config.uri</code> to silently replace it. Avoid configuring two different values because operators will have trouble telling which server the client is calling.

## 3. spring.cloud.config.uri: The Server Address Property

<code>spring.cloud.config.uri</code> specifies the Config Server address or list of addresses used by Config Client. In the legacy bootstrap model, it was commonly placed in <code>bootstrap.yml</code>:

~~~yaml
# bootstrap.yml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: https://config.internal
      label: release-2026.11
~~~

The bootstrap context is loaded before the main application context. As a result, Config Client knows the Config Server address before remote configuration is brought into the application.

In newer Spring Cloud versions, the bootstrap context is no longer enabled by default in all configurations. To use this model, a project usually needs the <code>spring-cloud-starter-bootstrap</code> dependency or must enable bootstrap according to that version's documentation. Simply creating a <code>bootstrap.yml</code> file in a new project does not guarantee the file will be read.

<code>spring.cloud.config.uri</code> is a location property. By itself, it does not replace the mechanism that activates configuration loading. In the bootstrap model, bootstrap infrastructure activates Config Client. In the Config Data API, <code>spring.config.import</code> brings the location into the configuration loading process.

### Where to place the URI?

With bootstrap context, place <code>spring.cloud.config.uri</code> in <code>bootstrap.yml</code> or <code>bootstrap.properties</code>, or pass it via environment variables/system properties available before bootstrap starts.

With Config Data API, there are two common options:

- Write the URL directly in <code>spring.config.import</code> so each location is self-describing.
- Use <code>spring.config.import=configserver:</code> and set the default URL via <code>spring.cloud.config.uri</code>.

If you put <code>spring.cloud.config.uri</code> in <code>application.yml</code> while still using legacy bootstrap, check whether the property is loaded early enough. The main application file may be read after the bootstrap phase; in that case the client cannot use the late-loaded value to make the initial request.

## 4. Direct Comparison of the Two Declarations

| Criterion | <code>spring.config.import</code> | <code>spring.cloud.config.uri</code> |
|---|---|---|
| Role | Declares a Config Server location to participate in config loading | Specifies the Config Server URL |
| Typical mechanism | Config Data API | Legacy bootstrap context; can also serve as the default URL for an import without a URL |
| Typical location | <code>application.yml</code> or early-loaded configuration | <code>bootstrap.yml</code>, environment variables, or startup arguments |
| Triggers loading | Yes, via the <code>configserver:</code> scheme | Does not replace the activation mechanism by itself; requires bootstrap or Config Data import |
| URL declaration | Can be written directly after the scheme | URI property value |
| Optional | Can use the <code>optional:</code> prefix | Uses the fail-fast/optional policy of the active client mechanism |
| Usage guidance | Suitable for new applications using Config Data API | Suitable for legacy bootstrap configs or as the default URL for an empty import |

You can remember it this way:

- <code>spring.config.import</code> answers: **Does Config Server participate in config loading, and what is the specific location?**
- <code>spring.cloud.config.uri</code> answers: **What is the default Config Server URL?**

They can appear together in a Config Data API application when the import omits the URL. When the import already specifies a concrete URL, do not use a different URI as an implicit override.

## 5. How Does the Legacy Bootstrap Context Work?

Before the Config Data API, Spring Cloud Config Client commonly used the bootstrap context. This context initializes early, reads bootstrap configuration, and contacts Config Server before the main application context is created.

Example structure:

~~~text
orders-service/
├── src/main/resources/
│   ├── bootstrap.yml
│   └── application.yml
└── build.gradle
~~~

<code>bootstrap.yml</code>:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: https://config.internal
      label: release-2026.11
      fail-fast: true
~~~

<code>application.yml</code> can contain other local configuration:

~~~yaml
server:
  port: 8081
~~~

In this model, Config Client executes an early request using the application name and the information in the bootstrap context. Remote property sources are added into the configuration environment for the main application context to use.

For bootstrap to work in modern Spring Cloud versions, the project may need the dependency:

~~~groovy
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-config")
    implementation("org.springframework.cloud:spring-cloud-starter-bootstrap")
}
~~~

The exact dependency and how bootstrap is enabled depend on the project's Spring Cloud BOM version. If the project is using an older version where bootstrap is enabled by default, do not blindly add dependencies. Check the dependency tree and version documentation before making changes.

### fail-fast in bootstrap

With bootstrap, you can set:

~~~yaml
spring:
  cloud:
    config:
      fail-fast: true
~~~

When Config Server cannot provide configuration and fail-fast is enabled, the client aborts startup instead of silently continuing. This is a policy specific to the legacy bootstrap model.

Do not confuse <code>spring.cloud.config.fail-fast</code> with the <code>optional:</code> prefix of the Config Data API. The two mechanisms belong to two different configuration loading models. When migrating to Config Data API, explicitly decide between mandatory and optional import and check how retry is configured in that version.

## 6. Modern Configuration with the Config Data API

A modern client configuration can be written in <code>application.yml</code>:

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

This configuration specifies:

- The application name is <code>orders-service</code>.
- The active profile is <code>prod</code>.
- The client loads Config Server at the URL <code>https://config.internal</code>.
- The client requests label <code>release-2026.11</code>.

If the server is mandatory, keep the location without <code>optional:</code>. If the server may be absent in some environments and the client has a safe fallback, you can use:

~~~yaml
spring:
  config:
    import: "optional:configserver:https://config.internal"
~~~

In production environments, if Config Server is the sole source providing connection details or required secrets, use mandatory import and validation to detect missing configuration at startup.

### Avoid setting the URL twice

A confusing configuration:

~~~yaml
spring:
  config:
    import: "configserver:https://config-a.internal"
  cloud:
    config:
      uri: https://config-b.internal
~~~

Here, the import already specifies the location URL as <code>config-a</code>. Do not expect <code>spring.cloud.config.uri</code> to replace the address written directly in the import. Two different values make configuration hard to maintain and cause confusion when diagnosing issues.

If you want to use URI as the default address, write:

~~~yaml
spring:
  config:
    import: "configserver:"
  cloud:
    config:
      uri: https://config.internal
~~~

If you want a simpler configuration, write the URL directly in the import and omit the duplicate URI.

## 7. Application, Profile, and Label Are Not the Server Address

A common mistake is mixing up the server URL with the information identifying which configuration set to fetch.

The properties have distinct roles:

| Property | Purpose | Example |
|---|---|---|
| <code>spring.config.import</code> | Enables Config Server location and may contain the URL | <code>configserver:https://config.internal</code> |
| <code>spring.cloud.config.uri</code> | Config Server address | <code>https://config.internal</code> |
| <code>spring.application.name</code> | Application name | <code>orders-service</code> |
| <code>spring.profiles.active</code> | Active Spring profile | <code>prod</code> |
| <code>spring.cloud.config.label</code> | Configuration branch, tag, or commit | <code>release-2026.11</code> |

Config Server typically resolves requests in the form:

~~~http
GET /{application}/{profile}/{label}
~~~

Example:

~~~http
GET https://config.internal/orders-service/prod/release-2026.11
~~~

The base URL determines where to send the request. Application/profile/label determine which configuration set to fetch from the server. If the server address is right but the application name is wrong, the client can still connect successfully and receive wrong or incomplete configuration.

## 8. Retry, Multiple Servers, and URL Security

### Retrying when the server is temporarily unavailable

A brief network glitch or a Config Server that just started can cause the first request to fail. Spring Cloud Config supports retry with options depending on whether bootstrap or Config Data API is used and on the library version.

With bootstrap, retry is usually configured via <code>spring.cloud.config.retry.*</code> properties and the appropriate retry dependency. With Config Data API, certain options can be passed in the import location using syntax supported by the version.

Do not add infinite retries. Limit the number of attempts, wait intervals, and total startup time. Retry can handle transient failures, but it cannot fix a wrong URL, broken static DNS, or expired credentials.

### Multiple Config Servers

Some systems need multiple Config Server addresses for higher availability. In supported models, <code>spring.cloud.config.uri</code> can accept a comma-separated list of URLs. Failover behavior, attempt order, and switching to the next server depend on the client version and configuration.

Do not assume that multiple URLs automatically imply load balancing or data synchronization. The servers must share the same configuration source, authentication policy, and compatible backend versions. If one server returns an old commit while another has updated, clients can receive inconsistent configuration.

With Config Data API, if multiple locations are needed, declare them using the multi-import syntax supported by your version and inspect property source ordering. Do not copy bootstrap list syntax into import without confirming the version's documentation.

### Do not embed credentials in URLs

Avoid declaring:

~~~yaml
spring:
  config:
    import: "configserver:https://user:password@config.internal"
~~~

Credentials can leak through configuration, logs, exceptions, or diagnostic information. Use Config Client authentication mechanisms, environment variables, or a secret manager to supply credentials. With HTTPS, verify the Config Server certificate; do not disable TLS verification as a temporary workaround.

If the URL is provided via an environment variable, log only the hostname and configuration status during diagnostics; never print tokens or passwords.

## 9. Migrating from Bootstrap URI to Config Data Import

When upgrading an application from legacy bootstrap configuration to Config Data API, migrate in a controlled manner.

Suppose the old configuration is:

~~~yaml
# bootstrap.yml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: https://config.internal
      label: release-2026.11
      fail-fast: true
~~~

The new configuration can be:

~~~yaml
# application.yml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-2026.11
~~~

Migration steps:

1. Identify the Spring Boot and Spring Cloud versions in use; choose versions compatible with the Config Data API.
2. Confirm the <code>spring-cloud-starter-config</code> dependency and remove the bootstrap starter if bootstrap is no longer used for other purposes.
3. Move the URL from <code>spring.cloud.config.uri</code> to an explicit URL in <code>spring.config.import</code> or keep URI as the default URL for an empty import.
4. Move application name, profile, label, and authentication details to sources loaded at the right phase.
5. Choose mandatory or optional import according to production policy.
6. Verify retry and fail-fast under the new mechanism; do not copy legacy properties without confirming.
7. Start the application in a test environment and verify the actual requests, property sources, and bound values.
8. Once confirmed there are no remaining bootstrap dependencies, remove unused bootstrap files or dependencies.

If the application needs a bootstrap context for another integration, do not blindly delete bootstrap. You can continue using bootstrap as designed for the project, but avoid accidentally activating Config Client simultaneously via both bootstrap and Config Data import.

## 10. Common Errors When Declaring the Address

| Symptom | Possible cause | How to check |
|---|---|---|
| Client unexpectedly calls <code>localhost:8888</code> | Import has no URL and no default URI was loaded | Check <code>spring.cloud.config.uri</code> and runtime values |
| <code>spring.cloud.config.uri</code> is present but no requests appear | Bootstrap is not enabled or Config Data import is not declared | Check which configuration loading mechanism is active |
| Client calls the wrong server | URL in import differs from default URI | Check whether the import location has an explicit URL |
| Bootstrap does not read <code>bootstrap.yml</code> | Bootstrap is not enabled or required starter is missing | Check dependencies and bootstrap flags per version |
| Client calls Config Server twice | Both bootstrap and Config Data API activate Config Client | Check starters, imports, and bootstrap settings |
| Application starts even though Config Server errors | Import has <code>optional:</code> or fallback is enabled | Confirm whether this is the intended policy |
| Application stops when Config Server temporarily errors | Mandatory import or fail-fast with unsuitable retry | Check timeout/retry and server readiness |
| Connects successfully but gets wrong configuration | Wrong application, profile, or label | Check request path and property sources |
| TLS handshake fails | Wrong certificate, hostname, or truststore | Check certificate chain and hostname |
| Different replicas receive different values | URI points to servers with different repository states | Compare version/ref across Config Servers |

When debugging, record:

- The active mechanism: Config Data API or bootstrap.
- The URL the client actually calls.
- Application, profile, and label.
- HTTP status and request ID.
- The list of property sources, without printing secret contents.
- The Git version/ref served by the server if available.

Do not draw conclusions from the expected configuration file contents. Inspect startup logs or actual requests to see which URL the client loaded.

## 11. Complete Configuration Examples for Both Models

### Model A: Config Data API with URL in import

~~~yaml
spring:
  application:
    name: inventory-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-2026.11
~~~

This is the clearest option when the application uses the Config Data API. Location and URL are in a single declaration.

### Model B: Config Data API with default URI

~~~yaml
spring:
  application:
    name: inventory-service
  config:
    import: "optional:configserver:"
  cloud:
    config:
      uri: https://config.internal
      label: release-2026.11
~~~

The import enables Config Server and <code>spring.cloud.config.uri</code> provides the default URL. Because of <code>optional:</code>, the application can continue when the remote source cannot be fetched; use only when fallback is safe.

### Model C: Legacy bootstrap context

~~~yaml
# bootstrap.yml
spring:
  application:
    name: inventory-service
  cloud:
    config:
      uri: https://config.internal
      label: release-2026.11
      fail-fast: true
~~~

This model requires bootstrap infrastructure to be enabled and compatible dependencies. Do not add <code>spring.config.import</code> at the same time if the goal is to use bootstrap only.

## 12. Selection and Operations Checklist

- [ ] Determined whether the application uses Config Data API or bootstrap context.
- [ ] If using Config Data API, declared <code>spring.config.import</code> with the <code>configserver:</code> scheme.
- [ ] If the import omits the URL, properly configured <code>spring.cloud.config.uri</code> as the default address.
- [ ] If the import includes an explicit URL, did not declare a different confusing URI.
- [ ] If using bootstrap, enabled bootstrap properly for the Spring Cloud version.
- [ ] Application name, profile, and label match the deployment environment.
- [ ] Selected mandatory or optional import based on configuration criticality.
- [ ] Retry, timeout, and fail-fast are bounded and tested.
- [ ] No username, password, or token embedded in the URL.
- [ ] HTTPS and truststore are configured properly.
- [ ] Did not accidentally activate both bootstrap and Config Data API causing the client to load config twice.
- [ ] Verified the actual URL, property sources, and bound values after startup.
- [ ] Config Server replicas have consistent backend configuration and data versions.

<code>spring.config.import</code> and <code>spring.cloud.config.uri</code> handle two different parts of connecting to Config Server: one declares the location participating in config loading, and the other provides the server address. Choosing the right mechanism for your Spring Boot/Spring Cloud version, declaring the URL clearly in one place, and verifying the actual requests will help Config Client load the right configuration right from startup.
