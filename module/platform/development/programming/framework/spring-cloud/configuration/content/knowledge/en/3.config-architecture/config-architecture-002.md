# Configuration Loading Flow from Repository to Spring Environment

In a Spring Cloud Config architecture, configuration for multiple Spring Boot applications is managed centrally in a repository, usually Git. Config Server reads the requested configuration version and serves it over HTTP. Config Client receives the property sources from the server and adds them to the Spring Environment so Spring Boot can use them when creating beans and starting the application.

Understanding this flow helps pinpoint exactly where a value comes from, why a profile or label changes the result, and why editing a file in Git does not necessarily mean running applications immediately receive the new configuration. This article covers the path from Git to Environment, how Config Server selects sources, how Config Client loads the data, and what to check in operations.

## 1. Components Along the Configuration Path

A typical architecture has four components:

1. **Git repository** stores shared configuration files and files specific to each application and profile.
2. **Spring Cloud Config Server** reads the repository, resolves the requested application, profile, and label, and returns an Environment over HTTP.
3. **Spring Cloud Config Client** calls Config Server during Spring Boot's configuration loading phase and receives the property sources.
4. **Spring Environment** holds the merged property sources in precedence order. Spring Boot uses the Environment to bind `@ConfigurationProperties`, resolve placeholders, and configure beans.

Overall flow:

```mermaid
flowchart LR
    G[Git repository<br/>YAML / properties] -->|fetch label, read files| S[Config Server]
    C[Config Client<br/>application name, profile, label] -->|HTTP request| S
    S -->|Environment JSON<br/>propertySources| C
    C -->|import property sources| E[Spring Environment]
    L[Local config, env vars,<br/>system properties, command line] --> E
    E --> B[Configuration binding<br/>and bean initialization]
    B --> A[Spring Boot application]
```

Git does not push configuration directly to individual beans. Config Server acts as an intermediary providing a set of property sources; Config Client loads that set into the Environment; application components read values from the Environment or from bound configuration beans.

## 2. Organizing the Git Configuration Repository

Config Server can read a repository containing shared configuration and application-named configuration. For example:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-dev.yml
├── orders-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

Meaning of the filenames:

| File | Scope |
| --- | --- |
| `application.yml` | Default values that can be shared across multiple applications |
| `application-prod.yml` | Shared values when running with the `prod` profile |
| `orders-service.yml` | Configuration specific to the `orders-service` application |
| `orders-service-dev.yml` | Configuration specific to `orders-service` when using the `dev` profile |
| `orders-service-prod.yml` | Configuration specific to `orders-service` when using the `prod` profile |

You can think of configuration as layered from shared scope to more specific scope. For example, `application.yml` sets a default timeout across services; `orders-service.yml` sets a custom timeout for orders; `orders-service-prod.yml` adjusts the timeout for production.

This is a scope-based organization, not a guarantee that every value is always overridden in the exact order listed in the table. Config Server returns an ordered list of property sources; Spring Environment applies the precedence rules of those sources. The exact order also depends on the application, active profiles, backend, server configuration, and Spring Boot/Spring Cloud versions.

Set a stable application name with `spring.application.name`, avoiding unintended changes to the application name across environments. This name is used by Config Server to select the corresponding application files.

## 3. How Does Config Server Read the Repository?

Config Server needs to know the Git repository location and how to retrieve its contents. A simple configuration for a Git backend looks like this:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

The Config Server application also needs `@EnableConfigServer` enabled:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

At startup or when handling requests, Config Server's Git backend fetches the repository into a local clone and reads contents at the selected label. A label is usually a branch or tag name; the Git backend can also accept a specific commit. The `default-label` property defines the default label if the client does not send one.

`clone-on-start: true` instructs the server to clone the repository immediately at startup. This surfaces URI errors or Git permission issues early instead of waiting for the first request. In real environments, Git credentials must be provided via secrets or the deployment environment's credential management mechanism. Do not commit tokens or private keys into the configuration repository itself.

Config Server also supports other backends and composite repository configurations. When using multiple repositories or multiple backends, the source combination order must be clearly defined and tested; do not assume files with overlapping keys will merge as desired automatically.

## 4. Application, Profile, and Label Identify the Configuration Set

A request to Config Server is identified by three pieces of information:

- **Application**: the application name, usually taken from `spring.application.name`.
- **Profile**: the active environment or configuration group, such as `dev`, `staging`, `prod`.
- **Label**: the version in the repository, usually a branch, tag, or commit.

Config Server exposes an endpoint of the form:

```text
/{application}/{profile}/{label}
```

For example:

```text
http://localhost:8888/orders-service/prod/main
```

This request asks for configuration for the `orders-service` application, `prod` profile, from the `main` label. You can call the endpoint with a browser or curl to inspect the result Config Server returns:

```bash
curl http://localhost:8888/orders-service/prod/main
```

The result is a JSON Environment object. The payload typically includes fields such as:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": "https://git.example.com/platform/config-repo.git/orders-service-prod.yml",
      "source": {
        "orders.http.read-timeout": "10s"
      }
    }
  ]
}
```

This is a condensed example to illustrate the structure, not a fixed response for every repository. The `version` field can indicate which Git revision was used. `propertySources` contains the property sources and the data in each source. When diagnosing issues, inspect `name`, `source`, and the order of elements rather than looking at only one final value.

Profiles are selected on the client side, for example `spring.profiles.active=prod`. The label can be specified via `spring.cloud.config.label`. For deployments requiring exact reproducibility, pin the label to an approved tag or commit. A branch like `main` can change over time; two startups at different times may receive different contents even though application and profile remain unchanged.

## 5. Config Client Requests and Loads Configuration

With modern Spring Boot, the standard integration method is Config Data import. A client application can declare:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  cloud:
    config:
      label: main
  config:
    import: "configserver:http://localhost:8888"
```

The key values needed before calling the server are the application name, the profiles to use, the label if pinning a version, and the Config Server address. These allow Config Client to construct the proper request right during the configuration loading phase.

When the application starts, the process proceeds roughly in this sequence:

1. Spring Boot reads required initial settings from local configuration, environment variables, or startup arguments.
2. Config Data recognizes imports with the `configserver:` scheme and calls Config Server.
3. Config Client sends application, profile, and label to the corresponding endpoint.
4. Config Server accesses the repository, selects files, and builds the Environment response.
5. Config Client converts the property sources in the response into property sources in the Spring Environment.
6. Spring Boot continues processing configuration, binding property groups, and initializing beans.

You can use the `optional:` prefix if the application is allowed to start when Config Server is unreachable:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

Use optional mode only when the application has safe defaults or a clear way to operate without remote configuration. If an endpoint, credentials, or resource limit is mandatory, ignoring connection errors can cause the application to start with inappropriate settings. When Config Server is a required dependency, configure the application to fail clearly when configuration cannot be retrieved, while considering appropriate retries and timeouts.

In older projects using the bootstrap context, Config Client configuration may differ. Do not mix legacy bootstrap instructions with Config Data import without checking compatible Spring Boot and Spring Cloud versions.

## 6. Property Sources Enter the Spring Environment

Spring Environment is where the application looks up properties. It contains multiple PropertySources, for example:

- Configuration imported from Config Server.
- Local `application.yml` and profile-specific files in the application.
- Process environment variables.
- Java system properties.
- Command-line arguments.

When multiple sources declare the same key, the higher-precedence source determines the value returned by a lookup. Therefore, two steps must be distinguished:

1. **Config Server composes the response**: selects files and orders property sources based on application, profile, label, and backend configuration.
2. **Spring Boot composes the client Environment**: places remote property sources alongside other configuration sources into the Environment according to Config Data and Spring Boot precedence rules.

For example, Git might contain:

```yaml
# application.yml in the configuration repository
orders:
  http:
    read-timeout: 5s
```

And an application-specific file contains:

```yaml
# orders-service-prod.yml in the configuration repository
orders:
  http:
    read-timeout: 10s
```

If both sources are returned, the order of property sources determines the effective value. When the final value at the client still differs, check client-side sources as well, such as environment variables or command-line arguments.

Remote property sources from Config Server normally take precedence under Spring Cloud Config's default policy. The mechanism allowing client-side overrides has control flags such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties`. These flags have specific rules and must be configured according to the version in use; they cannot simply be toggled arbitrarily on the client to alter the policy sent by the server. Choose a consistent policy: which sources are allowed to override, in which situations, and which team is responsible for approval.

Once the Environment has the data, application code can read it directly using `Environment`:

```java
@Component
public class OrderRuntimeInfo {
    private final Environment environment;

    public OrderRuntimeInfo(Environment environment) {
        this.environment = environment;
    }

    public Duration readTimeout() {
        return environment.getProperty(
                "orders.http.read-timeout",
                Duration.class,
                Duration.ofSeconds(5));
    }
}
```

For structured configuration groups, bind using `@ConfigurationProperties` to group related keys, convert types, and validate data:

```java
@ConfigurationProperties(prefix = "orders.http")
public record OrderHttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
```

Thus, Environment is the unified configuration data source; configuration beans provide typed and structured access. Binding happens after the necessary configuration sources have been loaded.

## 7. From Git Commit to the Value Used by the Application

A practical example helps clarify each step. A development team wants to change the order service's read timeout from 5 seconds to 10 seconds.

1. The maintainer edits `orders-service-prod.yml` in the configuration repository.
2. The change is reviewed and merged into the agreed branch or tag.
3. Config Server reads the corresponding revision when handling requests for `orders-service/prod/{label}`.
4. Config Client calls the endpoint with application, profile, and label.
5. Config Server returns an Environment whose property source contains `orders.http.read-timeout=10s`.
6. Config Client loads the remote source into the Spring Environment.
7. Configuration beans or components reading the Environment receive the value according to the active precedence order.

If an application is starting up fresh, it fetches configuration during the Config Data loading phase. If the application is already running, a new Git commit does not automatically alter the current Environment. A clearly configured refresh cycle is required for the client to re-request configuration and apply the change. Therefore, you must distinguish between **the repository having a new revision**, **Config Server being able to return the new revision**, and **each instance having loaded the new revision**.

## 8. Refreshing When Configuration in Git Changes

Config Server does not push every Git change to all clients by default. A new request can fetch the new revision, but running instances keep their previously loaded Environment until an update mechanism runs.

Common implementation approaches:

- Call a protected refresh endpoint on each Config Client to refresh the Environment and refresh-capable components.
- Use Spring Cloud Bus to broadcast a refresh event to multiple instances via a message broker.
- Use a webhook or Config Monitor to notify when the repository receives a new commit, then trigger refresh according to the designed mechanism.

For a single instance, the refresh endpoint is typically provided by Spring Boot Actuator and Spring Cloud Context. For multiple instances, Bus helps distribute the event so clients perform the refresh together. Verify dependencies, exposed endpoints, authentication, authorization, and bean design before using it.

Not every Java object changes state automatically just because the Environment has been refreshed. Beans using `@RefreshScope` have a lifecycle that recreates them on refresh; other components need an appropriate update or reinitialization mechanism. For high-impact changes, test on a subset of instances, verify actual values and metrics, and only then expand the rollout.

## 9. Controlling Errors During Configuration Loading

Centralized configuration becomes a startup dependency, so you must decide clearly how the application behaves when a step in the chain fails.

| Issue | What to Check | Remediation |
| --- | --- | --- |
| Config Server cannot connect to Git | URI, DNS, TLS, credentials, and repository read permissions | Check server logs and Git access permissions |
| Config Client cannot connect to Config Server | URL, port, network policy, TLS, and authentication | Check health endpoint and client logs |
| Wrong configuration set returned | application, profile, label, and filenames | Call the Environment endpoint directly to inspect the response |
| Stale revision received | Requested branch/tag, cache, or Git clone | Verify the label and revision the server is using |
| Runtime value differs from server response | Client-side property sources and precedence order | Check Environment, environment variables, and command-line arguments |
| Binding fails | Unconvertible value or validation violation | Read binding error and fix data at the source |
| Some instances not updated | Refresh event not delivered or bean does not support refresh | Check each instance and Bus status |

For systematic diagnosis, trace from client back to server:

1. Record the actual application name, profile, and label of the instance.
2. Call the Config Server endpoint with those exact three values.
3. Inspect the revision and list of property sources in the response.
4. Inspect the client's Environment to find which source is winning.
5. Check configuration beans after binding and look for validation errors.
6. If a refresh was just triggered, confirm each instance processed the event and is using the new value.

Actuator provides endpoints such as `env` and `configprops` to inspect property sources and configuration beans. These endpoints can expose sensitive information; expose them only as needed, enable authentication and authorization, and control which sensitive data is displayed.

## 10. Securing Transport and Configuration Lifecycle

Both the Git repository and Config Server sit on the path delivering configuration to applications, so both must be protected. Use HTTPS or a secured transport channel between client and server; authenticate clients as required; restrict access to the repository and Config Server endpoints. Separate read permissions from change permissions.

Never store plaintext secrets in Git. Use a secret manager or a securely operated encryption mechanism; protect decryption keys and avoid putting secrets into logs, diagnostic responses, or error messages. Shared configuration also requires review because a change in `application.yml` can affect many applications at once.

Treat each configuration revision as part of a deployment version. Record the label or commit used, the approver, rollout timestamp, and post-deployment outcome. When an error occurs, you can revert to a confirmed-good revision, then refresh or redeploy according to process. Do not rely on a continuously changing branch as the sole proof of which exact configuration an instance is running; observe the revision Config Server returned and the state of each client.

## 11. Principles to Maintain When Designing the Configuration Flow

- Set `spring.application.name` clearly and consistently across environments.
- Use profiles to describe runtime environments; use labels to identify configuration versions.
- Keep shared configuration at the application-agnostic scope and only override at the application or profile level with good reason.
- Define the precedence policy between remote property sources and local sources; verify with the actual Environment.
- Decide explicitly whether Config Server is a mandatory or optional dependency before choosing error-handling behavior.
- Never assume a Git commit automatically updates running instances; design refresh and verify the results.
- Protect the repository, Config Server, management endpoints, and secret data.
- Track which configuration revision each instance has loaded to support traceability and rollback.

By understanding the path from the Git repository through Config Server and Config Client to the Spring Environment, development teams can trace any configuration value from its origin to where it is used. Application, profile, and label determine the returned dataset; property sources and precedence determine the effective value; refresh determines when running instances pick up changes. This is the foundation for distributing centralized configuration consistently across multiple Spring Boot applications.
