# Roles of Config Server, Config Client, and Configuration Repository

In a system consisting of multiple Spring Boot applications, each application typically needs environment-specific configuration such as `dev`, `test`, `staging`, or `prod`. If configuration is copied manually into each application, updates easily become inconsistent, hard to trace, and difficult to roll back when an incident occurs. Spring Cloud Config solves this problem by separating configuration from individual applications, centralizing storage and distribution through Config Server.

The architecture has three main components: the **configuration repository** stores configuration versions, the **Config Server** reads and serves configuration over HTTP, and the **Config Client** requests and loads configuration into the application's Spring `Environment`. Clients typically fetch configuration at startup; when runtime updates are needed, the system can trigger a refresh or broadcast events via Spring Cloud Bus. Therefore, understanding the exact responsibilities and boundaries of each component is foundational to managing centralized configuration safely and consistently.

## 1. Overall Architecture Overview

```mermaid
flowchart LR
    Dev[Development / Operations Team] -->|Commit, review, merge| Git[(Git Configuration Repository)]
    Git -->|Read configuration| CS[Spring Cloud Config Server]
    App1[Config Client: order-service] -->|HTTP: application, profile, label| CS
    App2[Config Client: catalog-service] -->|HTTP: application, profile, label| CS
    App3[Config Client: payment-service] -->|HTTP: application, profile, label| CS
    CS -->|Environment and PropertySources| App1
    CS -->|Environment and PropertySources| App2
    CS -->|Environment and PropertySources| App3
    Bus[Spring Cloud Bus / Message Broker] -. Refresh event .-> App1
    Bus -. Refresh event .-> App2
    Bus -. Refresh event .-> App3
```

Each component has a clear responsibility:

| Component | Responsibility | What Needs to Be Managed |
|---|---|---|
| Configuration repository | Store configuration files and change history | Access permissions, branches/tags, reviews, secret control, and rollbacks |
| Config Server | Locate, merge, and serve configuration by application, profile, and label | Repository connections, client authentication, high availability, caching/refresh, and endpoint protection |
| Config Client | Request configuration and load properties into the Spring `Environment` | Application name, profiles, label, timing of configuration retrieval, and how changes are applied |
| Spring Cloud Bus (optional) | Distribute events such as refresh to participating instances on the bus | Message broker, event publish/subscribe permissions, and tracking outcomes on clients |

Config Server does not automatically push every change in Git to all applications. By default, clients read configuration at startup; runtime updates require a re-read or a refresh mechanism. Bus helps distribute refresh events, but each client must still be able to retrieve the configuration and have beans that support receiving new values.

## 2. Configuration Repository: Storing Versions and Organizing Data

Spring Cloud Config supports multiple backend types through `EnvironmentRepository` implementations. Common options include:

- **Git:** suitable when version control, change reviews, commit history, branches, and tags are needed. This is a common choice for non-secret configuration.
- **Vault:** suitable when centralized secret management, access policies, and credential lifecycle management are required.
- **JDBC:** stores configuration in a database when the organization needs to manage data under that model.
- **Native:** reads files from the filesystem or classpath, often useful for development environments or simple deployments.

In the example below, Git is the primary source. A repository can be organized into shared configuration and application-specific configuration:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── order-service.yml
├── order-service-prod.yml
├── catalog-service.yml
└── payment-service-prod.yml
```

Meaning of the filenames:

- `application.yml` contains values shared across applications.
- `application-prod.yml` contains shared values for the `prod` profile.
- `order-service.yml` contains values specific to `order-service`, applied across profiles unless overridden by more specific configuration.
- `order-service-prod.yml` contains values specific to `order-service` in the `prod` profile.

`search-paths` can be used to organize files into subdirectories, such as separating by service group or environment. Regardless of how files are organized, filenames and profile conventions must remain consistent so operators can determine which application receives which configuration.

### 2.1. Shared Configuration and Application-Specific Configuration

Suppose multiple applications share a default timeout, while `payment-service` needs a custom timeout. You can put the default value in `application.yml` and the specific value in `payment-service.yml`:

```yaml
# application.yml
http-client:
  connect-timeout-ms: 1000
  read-timeout-ms: 3000
```

```yaml
# payment-service.yml
http-client:
  read-timeout-ms: 5000
```

An application can inherit shared values and receive specific values through Config Server's property source merging mechanism. When multiple files define the same key, the order of property sources determines the effective value. Do not guess the order in a complex repository; inspect the Config Server response to see which sources are returned and verify the actual value at the client.

### 2.2. Git Labels Identify Configuration Versions

A label tells Config Server which Git ref to read configuration from. Depending on how it is organized, that ref can be a branch, a tag, or a commit. For example:

- `main`: the integration configuration branch.
- `release-2026.11`: a tag or branch associated with a release.
- A commit ID: pins an application to a specific configuration version if the deployment process requires immutability.

Labels help environments or application groups select the right configuration version. For instance, a test environment might track an integration branch, while production only uses reviewed tags. Teams must agree on how labels are created and moved to avoid an application accidentally reading configuration from an unintended branch.

## 3. Config Server: Reading the Repository and Serving Configuration

Config Server is a Spring Boot application with server functionality enabled via `@EnableConfigServer`. It receives HTTP requests from clients, uses the configured backend to retrieve data, and returns an `Environment` containing `PropertySource` entries.

Example startup class:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Declaring a Git backend in Config Server's `application.yml`:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
```

This is an illustrative configuration; the actual repository must exist and Config Server must have read access. If the repository is private, provide credentials via a secret manager or the deployment environment's security mechanism. Never write plaintext access tokens directly into committed configuration files.

Some important properties:

- `uri`: the Git repository address.
- `default-label`: the default label when the client does not specify one.
- `clone-on-start`: instructs the server to clone the repository on startup so access or repository configuration errors are detected early.
- `search-paths`: directories where Config Server searches for configuration files.

### 3.1. Config Server HTTP Interface

A common endpoint format is:

```text
/{application}/{profile}/{label}
```

Where:

- `application` is usually taken from the client's `spring.application.name`.
- `profile` is one or more profiles active on the client, for example `prod`.
- `label` is the Git ref to read, for example `main` or `release-2026.11`.

Example query for `order-service`, profile `prod`, label `main`:

```bash
curl http://localhost:8888/order-service/prod/main
```

Config Server returns Environment-structured data, including the application name, profiles, label, and list of property sources. You can use this endpoint to inspect which sources the server returns before investigating on the client side.

Config Server also provides file-format representations, for example:

```text
http://localhost:8888/order-service-prod.yml
```

These endpoints are useful diagnostic tools, but they must be protected because responses may contain internal configuration or sensitive data. Do not expose them to end users or public networks.

### 3.2. Config Server in a Multi-Instance Environment

In production, Config Server should be deployed with high availability if multiple applications depend on it at startup. You can run multiple instances behind a load balancer. Each instance needs read access to the same configuration source, an appropriate TLS trust chain, and consistent authentication policies.

With a Git backend, each Config Server instance may maintain a working clone of the repository. You need to verify how clones are synchronized, update timing, and behavior when Git is temporarily unreachable. One instance serving stale configuration while another has updated can create an inconsistent state; therefore, observability and verification of the served configuration version are required.

If applications cannot start when Config Server is unavailable, design redundancy and deploy the server appropriately for the criticality of the services. Configuring `optional:configserver:` on the client allows startup to continue when remote configuration cannot be fetched, but this is only safe when the application has complete default values or fallback sources. For mandatory configuration, fail fast rather than running with missing settings.

## 4. Config Client: Receiving and Loading Configuration into Spring

Config Client is the integration inside each Spring Boot application. The client sends the application name, profiles, and label to Config Server, then loads the received properties into the `Environment`. Beans can read these values via `@Value`, `@ConfigurationProperties`, or other Spring configuration mechanisms.

With Spring Boot 2.4 and later, the Config Data API is the standard way to declare this. Example `application.yml` for `order-service`:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026.11
```

If Config Server is optional in the running environment, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

`optional:` allows the application to continue loading configuration when Config Server is unavailable. Ensure that fallback values are sufficient for the application to operate safely. If no fallback configuration exists, omit `optional:` so the application stops starting when mandatory configuration cannot be retrieved.

Older Spring Cloud Config projects may use the bootstrap context with `bootstrap.yml` and the bootstrap starter. Do not mix the two configuration styles from scattered examples; choose the mechanism appropriate for the Spring Boot and Spring Cloud versions managed by your project.

### 4.1. Three Configuration Routing Attributes

The client must accurately specify three pieces of information:

| Attribute | Example | Meaning |
|---|---|---|
| Application | `order-service` | Selects shared configuration and application-specific configuration |
| Profile | `prod` | Selects values by environment or behavior group |
| Label | `release-2026.11` | Selects the version in the configuration repository |

If `spring.application.name` is wrong, the client may receive another application's configuration or only shared configuration. If the profile is incorrect, environment-specific values may be missing. If the label is wrong, the client may read an outdated or unapproved configuration version.

When an application uses multiple profiles, Config Client sends the list of active profiles. Config Server can combine configuration for those profiles; the precedence order and effective values should be checked in the Environment response and inside the application.

## 5. Precedence Order and Effective Values

Config Server can return multiple `PropertySource` entries: shared configuration, profile-specific shared configuration, application configuration, and application-profile-specific configuration. On the client side, these sources are added to the Spring `Environment`, where property source order determines the final value when multiple sources declare the same key.

For example, a key `feature.checkout-enabled` might appear in multiple places:

```yaml
# application.yml in the Config Repository
feature:
  checkout-enabled: false
```

```yaml
# order-service-prod.yml in the Config Repository
feature:
  checkout-enabled: true
```

```yaml
# client's local application.yml
feature:
  checkout-enabled: false
```

Do not look at a single file and assume it is the value the application is using. Inspect the `PropertySource` list returned by Config Server, the precedence order in the client's `Environment`, and other configuration sources such as environment variables, JVM system properties, command-line arguments, or default values in code.

By default, properties from Config Server have high precedence and not every local value can override them. If an organization wants to allow local configuration to override remote properties, the appropriate override policy must be configured in the remote configuration source. Common properties include:

- `spring.cloud.config.allowOverride=true`: enables applying the override policy to remote properties.
- `spring.cloud.config.overrideNone=true`: allows local property sources to override remote configuration.
- `spring.cloud.config.overrideSystemProperties=false`: restricts remote overrides so that system properties, environment variables, and command-line arguments can override them, while local configuration files do not automatically take precedence.

Override control properties must be placed in the remote configuration according to the documentation of the Spring Cloud Config version in use; placing them on the client may not produce the intended effect. Do not enable overrides indiscriminately: an environment variable inadvertently holding a stale value can cause instances to behave differently even when reading the same Git label.

## 6. Configuration Lifecycle: Startup, Refresh, and Bus

The Config Client/Server architecture distributes configuration data, while the timing of when changes take effect depends on the application's lifecycle.

**At startup:** the client reads configuration from Config Server, builds the `Environment`, and Spring instantiates and binds beans. This is the baseline mechanism and is usually appropriate for infrastructure settings read once.

**When refreshing a single client:** the client re-reads configuration and updates the `Environment`. Beans managed with `@RefreshScope` can be recreated on next use; eligible configuration beans can be rebound. A regular singleton holding injected values does not automatically change just because the `Environment` changed. Resources such as server sockets, connection pools, or library clients may require a restart or dedicated reconfiguration.

**When using Spring Cloud Bus:** a refresh event is broadcast through a message broker so multiple instances receive it together. Bus helps synchronize refresh signals across many applications, but it does not guarantee every bean supports hot updates. Monitor which clients received the event and verify behavior after refresh.

For example, refresh endpoints are typically exposed via Spring Boot Actuator and Spring Cloud Context. The `refresh` endpoint targets a single client; the `busrefresh` endpoint broadcasts an event to clients participating on the Bus. Expose only necessary endpoints and protect them with authentication, authorization, and network restrictions. For changes read only at startup or code changes, restart or redeploy according to the component's lifecycle.

## 7. Securing Config Server and Configuration Secrets

Config Server becomes a centralized access point to many internal configurations. If poorly protected, someone with access to the server could read endpoints for multiple applications and environments. Apply the following layers of defense:

1. **Transport security:** use HTTPS/TLS between clients and Config Server; verify certificates and configure proper trust settings.
2. **Authentication and authorization:** restrict who can read configuration, who can administer the server, and who can invoke Actuator endpoints. Never leave management endpoints publicly exposed.
3. **Securing the Git repository:** grant Config Server least-privilege read access, manage credentials outside the repository, and require reviews for production configuration changes.
4. **Secret management:** never commit plaintext passwords, tokens, private keys, or credentials. Use Vault or an appropriate secret manager; if using Spring Cloud Config encryption, protect the encryption keys and decryption workflow.
5. **Logging and diagnostics control:** avoid writing secret values into logs, responses, or dashboards; expose only information operators need.

Separating regular configuration from secrets allows the Git repository to be reviewed and version-controlled without exposing credentials. Config Server itself must also be treated as a critical security component, as it has access to configuration data across the entire system.

## 8. Controlled Configuration Change Workflow

A configuration change should go through a traceable workflow:

1. **Identify scope:** select the application, profile, and label to change; identify which instances will receive the configuration.
2. **Edit the right source:** update the shared file or application file in the repository; avoid duplicating the same value across multiple places when shared configuration inheritance can be used.
3. **Review and validate:** check YAML/properties syntax, duplicate keys, sensitive values, impact on shared applications, and override policies.
4. **Release a version:** merge into an approved branch or create an approved tag; record the commit/label used for each environment.
5. **Distribute and apply:** Config Server reads the new version; clients fetch updated configuration on startup or upon receiving a refresh event. If the change requires a restart/redeploy, execute it using an appropriate deployment strategy.
6. **Verify:** inspect the Environment endpoint, client status, refresh logs, and business behavior. Do not rely solely on the commit succeeding.
7. **Rollback:** revert to a known-good commit or label, then trigger clients to reload configuration or restart depending on the type of change.

For production configuration, use branches or tags with a clear approval workflow, restrict write permissions, and keep an audit trail of who made changes. Pinning a deployment to a specific label makes it possible to trace the exact configuration version in use during an incident.

## 9. End-to-End Flow Example

Suppose there are two applications, `order-service` and `catalog-service`. Both use shared configuration for logging and tracing, while each application has its own external service endpoint. The production environment uses profile `prod` and label `release-2026.11`.

In Git, the operations team stores shared configuration in `application.yml`, environment configuration in `application-prod.yml`, and service-specific configuration in `order-service-prod.yml` or `catalog-service-prod.yml`. Config Server is configured to read the repository and serve on port `8888`.

When `order-service` starts up, the client sends a request equivalent to:

```text
application = order-service
profile     = prod
label       = release-2026.11
```

Config Server locates the matching property sources, combines shared and specific configuration, and returns an Environment. The client loads the properties into the Spring `Environment`; configuration beans read the values appropriate for the application.

Later, the operations team needs to change an external service endpoint. They update the appropriate file, review the change, and create a new label. If the bean using the endpoint supports safe refresh, the client can reload configuration after a refresh. If the endpoint was used to initialize an HTTP client that does not support dynamic changes, the client must be recreated or the application restarted. Other instances do not automatically pick up the new value just because Git has a new commit; they must reload configuration according to the deployed mechanism.

If the change causes an error, the operations team switches back to the previous label and triggers clients to reload configuration. Because Git stores change history and labels identify versions, recovering a known-working configuration is much more controllable than editing individual instances directly.

## 10. Common Pitfalls When Designing the Architecture

- **Client receives wrong configuration:** check `spring.application.name`, active profiles, label, and file structure in the repository.
- **Config Server cannot read Git:** check URI, credentials, repository permissions, TLS, DNS, and network reachability from the server.
- **Config Server instances return different data:** check clone update timing, caching, labels, and Git connectivity on each instance.
- **Effective value differs from the Git file:** check property source precedence, override policies, environment variables, JVM properties, and command-line arguments.
- **Configuration committed but application does not change:** confirm the client restarted or received a refresh; check whether the bean supports rebinding/recreation.
- **One client affects multiple applications:** review keys placed in `application.yml`; only put values in shared configuration that truly share the same meaning and lifecycle.
- **Secret exposure via endpoints or repository:** review access permissions, logs, responses, Git credentials, and secret manager usage.

A solid Config architecture ensures three things: a configuration source with clear history and change workflow, a Config Server that distributes the right configuration set by application/profile/label, and a Config Client that applies values according to an appropriate lifecycle. Combined with controlled refresh, Spring Cloud Bus when multi-instance synchronization is needed, and secret protection mechanisms, the system can manage configuration centrally while remaining traceable and recoverable during incidents.
