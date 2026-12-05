# Foundational Knowledge and Learning Path from Local to Distributed Configuration

## 1. Big Picture Overview

`SPRING_CLOUD_CONFIGURATION` focuses on organizing configuration for multiple Spring Boot applications using Spring Cloud Config Server and Spring Cloud Config Client. The goal is to move shared configuration and service-specific configuration into a version-controlled source, and then distribute them to applications according to their runtime environment.

When an application is small, configuration typically lives in its own `application.yml` or `application.properties`. That approach is straightforward and fits well when there is only one service. As a system grows to many services, environments, and operations teams, configuration becomes part of the architecture: you need to know which value applies to which service, environment, and configuration version; who is allowed to make changes; how changes are propagated to running processes; and how to roll back when an incident occurs.

Spring Cloud Config handles that management and distribution layer. Config Server reads configuration from a backend such as Git and serves it over HTTP. Each application's Config Client contacts the server to retrieve configuration during startup. Profiles select configuration groups by environment or runtime purpose; labels select a branch, tag, or specific version of the configuration source.

Config Server does not automatically make every change safe. The system still needs rules for precedence order, secret protection, access control, change validation, refresh, and rollback. These aspects are part of operational design, not afterthoughts left until after adding the library.

## 2. Why Move from Local Configuration to Centralized Configuration?

Suppose a system has three applications—`order-service`, `payment-service`, and `inventory-service`—all running in `dev`, `staging`, and `prod` environments. Each application needs database addresses, timeout durations, log levels, and several feature flags.

If each application keeps all of its configuration locally, the development team must update multiple places when a shared value changes. Deployments can accidentally use different values. A minor change such as increasing a timeout can also force repackaging and redeploying multiple applications, even though their source code has not changed.

A centralized configuration repository helps:

- Manage shared configuration and application-specific configuration in one unified workflow.
- Track change history with Git, knowing who changed what and being able to revert to a previous commit.
- Separate configuration by environment using profiles while selecting configuration versions using labels.
- Distribute configuration over the network to many applications without manually copying configuration files.
- Integrate Git's review, automated checks, and authorization workflows with software release processes.

Centralized configuration also introduces a new dependency: applications need access to Config Server at startup or when refreshing configuration. Therefore, availability, authentication, network connectivity, and behavior when the server is unreachable must be designed intentionally.

## 3. Components and Responsibilities

| Component | Responsibility |
|---|---|
| Config repository | Stores configuration files, change history, and Git branches or tags. |
| Config Server | Reads configuration from the backend, combines sources by application/profile/label, and exposes results over HTTP. |
| Config Client | Requests configuration from Config Server and places received values into the application's Spring `Environment`. |
| Profile | Selects the matching configuration group, usually corresponding to `dev`, `staging`, `prod`, or a runtime mode. |
| Label | Selects the version of the configuration repository, typically a branch name, tag, or commit supported by the backend. |
| Actuator | Exposes management endpoints such as health and refresh when configured and protected appropriately. |
| Spring Cloud Bus | Broadcasts events through a message broker so multiple Config Clients can receive configuration refresh commands. |

Basic flow diagram:

```mermaid
flowchart LR
    G[Git config repository] -->|clone / fetch| S[Spring Cloud Config Server]
    C1[order-service<br/>Config Client] -->|HTTP: app / profile / label| S
    C2[payment-service<br/>Config Client] -->|HTTP: app / profile / label| S
    C3[inventory-service<br/>Config Client] -->|HTTP: app / profile / label| S
    S -->|Environment + property sources| C1
    S -->|Environment + property sources| C2
    S -->|Environment + property sources| C3
```

Config Server does not need to know the business logic of individual services. It receives configuration-identifying parameters, queries the backend, and returns property sources. Config Client is responsible for loading those property sources into the application's configuration environment.

## 4. How Is Configuration Located and Distributed?

A configuration request is typically identified by three pieces of information:

- **Application**: the application name, usually taken from `spring.application.name`.
- **Profile**: the active profile, usually taken from `spring.profiles.active`.
- **Label**: the version of the configuration repository that the client wants to read.

For example, `order-service` running with profile `staging` and label `release-2026-11` requests configuration matching that triplet. Config Server uses these values to locate files in the repository and build an `Environment` consisting of multiple property sources.

### 4.1. Organizing Files in Git

A simple repository can be organized as follows:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── payment-service.yml
├── payment-service-dev.yml
└── payment-service-prod.yml
```

Common meanings:

- `application.yml`: default values shared across applications.
- `application-dev.yml`: shared values when the `dev` profile is selected.
- `order-service.yml`: default configuration specific to `order-service`.
- `order-service-prod.yml`: configuration specific to `order-service` when running with the `prod` profile.

Filenames must match the application and profile requested by the client. The repository can be split into subdirectories with `search-paths` configured on Config Server. As the number of applications or environments grows, standardize naming conventions and directory structure to avoid files with overlapping meanings or hard-to-find settings.

Example `application.yml` file:

```yaml
logging:
  level:
    root: INFO

spring:
  jackson:
    default-property-inclusion: non_null
```

Example `order-service-dev.yml` file:

```yaml
server:
  port: 8081

orders:
  reservation-timeout: 5s
  allow-test-payments: true
```

These examples only illustrate structure. Real connection values, passwords, tokens, and encryption keys should not be written directly into ordinary configuration files in Git.

### 4.2. Profiles and Labels Solve Two Different Questions

A profile answers the question: **in which mode or environment is the application running?** An application can use profiles such as `dev`, `test`, `staging`, or `prod`. Profiles can be combined if the configuration design allows, though activation order must be controlled to avoid unintended overrides.

A label answers the question: **which version of the configuration repository is the application reading?** With a Git backend, a label is usually a branch, tag, or commit. Using a development branch allows configuration to keep evolving; using a fixed tag or commit lets a release reference a reproducible configuration version.

For example, `order-service` can run with profile `prod` and read label `release-2026-11`. Another service might use the same profile but a different label during an experiment. Do not assume that the `prod` profile automatically points to an immutable Git version; profile and label are two independent choices.

## 5. Setting Up Config Server and Config Client

The examples below use modern Spring Boot Config Data syntax. Spring Boot and Spring Cloud versions must be chosen according to the compatibility matrix of the corresponding Spring Cloud release train. Declare the Spring Cloud BOM in dependency management so Spring Cloud modules align on the same version line; avoid mixing incompatible library versions manually.

### 5.1. Config Server

Add the `spring-cloud-config-server` dependency, then enable the Config Server role on the application class:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Minimal configuration for a Git backend can look like this:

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
          uri: ${CONFIG_REPO_URI}
          default-label: main
          clone-on-start: true
```

`CONFIG_REPO_URI` is supplied by the deployment environment, such as an environment variable or secret store. If the repository is private, Git credentials must be provided through the environment's security mechanism. Do not commit tokens or passwords into the configuration repository or Config Server's source code.

`clone-on-start: true` instructs the server to attempt cloning the repository at startup, so URI or permission errors can be detected early. In real deployments, add health checks, proper logging, timeouts, retry policies, and multi-instance setups if high availability is required.

### 5.2. Config Client

Each application needs the `spring-cloud-starter-config` dependency. With Config Data, a client can declare:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main
```

At startup, the client uses name `order-service`, profile `dev`, and label `main` to request configuration. In deployed environments, the Config Server address and profile should be passed using configuration appropriate for that environment.

If you want the application to be able to start when Config Server is temporarily unavailable while still having local fallback configuration, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

The `optional:` keyword allows skipping the Config Server configuration source when configuration cannot be retrieved. This only makes sense if local configuration is safe enough for the application to operate. For services requiring mandatory centralized configuration, leave the import non-optional so the application halts startup when essential configuration cannot be fetched. This decision should be made per service based on availability and safety requirements.

Older Spring Cloud Config projects may use the bootstrap mechanism with `bootstrap.yml` and the bootstrap starter. That belongs to the previous configuration generation. With Spring Boot supporting Config Data, `spring.config.import` is the standard declaration. Do not mix the two mechanisms arbitrarily; check the documentation for the exact Spring Boot/Spring Cloud version pair in use.

### 5.3. Inspecting Configuration Endpoints

With the server running on port `8888`, you can inspect a configuration set using an endpoint of the form:

```text
GET http://localhost:8888/order-service/dev/main
```

This endpoint returns an `Environment` describing the application, profile, label, and discovered property sources. This is a useful way to verify whether Config Server finds the right repository, files, profile, and label before investigating on the application side.

When a client does not receive expected values, check in sequence: application name, active profile, label, Git backend search paths, repository read permissions, and endpoint output. Checking systematically separates configuration routing errors from application-side property reading or override errors.

## 6. Precedence Order and Determining the Final Value

A property can appear in many places: shared configuration, profile-specific configuration, application-specific configuration, local files, environment variables, or command-line arguments. The value the application uses depends on the order of property sources in Spring's `Environment`.

Two precedence layers must be distinguished.

### 6.1. Precedence When Merging Files in the Config Repository

At the repository layer, configuration is typically organized from general to specific:

| Scope | Example | Purpose |
|---|---|---|
| Shared, default | `application.yml` | Default values for many applications. |
| Shared by profile | `application-prod.yml` | Shared values when running the `prod` profile. |
| Application-specific | `order-service.yml` | Default values solely for `order-service`. |
| Application- and profile-specific | `order-service-prod.yml` | Specific values for `order-service` in `prod`. |

Exact merging rules also depend on the backend, search paths, and Spring Cloud Config version. When the same key appears in multiple files, do not infer solely from filenames; inspect the property source order returned by the endpoint and verify on the actual running version. If multiple profiles are active, profile order can also change the outcome; profiles processed later typically have the opportunity to override earlier ones.

### 6.2. Precedence Among Application Property Sources

Once configuration from the server is loaded, it becomes part of Spring's `Environment`. Spring Boot has its own property source precedence order. Command-line arguments, JVM system properties, and environment variables normally take precedence over regular configuration files. Config Data import placement and Config Server override settings also affect whether remote configuration can be overridden by local configuration.

Therefore, do not apply a simplistic statement such as "Git configuration always wins" or "local files always win" across every project. Determine precedence in the specific context:

1. Confirm the application, profile, and label the client actually sends.
2. Inspect the property sources Config Server returns and their order.
3. Identify the placement of `spring.config.import` and which local configuration files are loaded.
4. Check environment variables, JVM system properties, and command-line arguments in the deployment environment.
5. Check settings such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, or `spring.cloud.config.overrideSystemProperties` if the system uses them. These flags must be configured intentionally in the right place per the documentation of the version in use.

Actuator can help inspect `Environment` and bound properties, but endpoints that display configuration can expose sensitive data. Enable and access them only through authenticated management channels with restricted permissions and appropriate sanitization. Do not dump full outputs containing secrets into logs or public tickets.

## 7. Refreshing Configuration While the Application Is Running

Config Client fetches configuration during startup. If a file in Git changes afterward, the running process does not automatically know the repository has a new commit. A refresh mechanism is needed for the application to re-read or apply new values.

### 7.1. Refreshing a Single Application

Spring Boot Actuator exposes a refresh endpoint when the application has the appropriate dependencies and configuration. Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

After updating configuration in Git and ensuring Config Server sees the new version, send a `POST` request to the client's `/actuator/refresh` to trigger a refresh. Beans that need to be recreated via the refresh mechanism can use `@RefreshScope`:

```java
@Component
@RefreshScope
public class CheckoutPolicy {
    @Value("${checkout.reservation-timeout:10s}")
    private Duration reservationTimeout;

    public Duration reservationTimeout() {
        return reservationTimeout;
    }
}
```

`@RefreshScope` creates a proxy and allows the bean to be reinitialized when the refresh scope is refreshed. Not all state inside an application updates safely on its own. Objects holding connections, caches, threads, or internal state may require custom update logic or a restart. Test the behavior of each configuration category before treating refresh as a complete replacement for restarts.

Management endpoints like `/actuator/refresh` can alter service behavior. Do not expose this endpoint on the internet without authentication and authorization. Expose only the specific endpoints needed; do not enable all Actuator endpoints out of habit.

### 7.2. Spring Cloud Bus for Multiple Applications

If there are dozens or hundreds of Config Clients, calling refresh on each instance individually becomes hard to operate. Spring Cloud Bus lets you broadcast an event via a message broker so connected instances receive the notification and perform a refresh.

Overall architecture:

```mermaid
flowchart LR
    O[Operator / deployment pipeline] -->|POST busrefresh| C[Config Server or a Bus-enabled instance]
    C --> B[(RabbitMQ or Kafka)]
    B --> A[order-service instances]
    B --> P[payment-service instances]
    B --> I[inventory-service instances]
```

Applications participating in the Bus need the corresponding dependency—for example `spring-cloud-starter-bus-amqp` for RabbitMQ or `spring-cloud-starter-bus-kafka` for Kafka—along with broker connection configuration. When the Bus endpoint is enabled and secured, a `POST /actuator/busrefresh` request can broadcast a refresh event to applications on the Bus. The ability to target a specific service or group of instances depends on destination configuration and the version in use.

The Bus distributes the refresh signal, but it does not replace Git and Config Server. The repository remains the configuration source; Config Server still serves the content; the Bus only notifies clients that they need to refresh. Monitor the broker, handle disconnected clients, avoid broadcasting unnecessary repeated events, and verify that every instance applied the desired version.

## 8. Protecting Secrets and Controlling Access

Configuration often contains sensitive data such as database passwords, tokens, API keys, and certificates. Putting configuration into Git improves change management, yet also increases the blast radius if access permissions are compromised. The configuration repository must be treated as a sensitive asset.

Core principles:

- Do not commit plain-text secrets to the repository, even a private repository.
- Prefer a secret manager or dedicated secret management system to issue and rotate secrets.
- If using Spring Cloud Config's encryption mechanism, encrypted values can be stored with the `{cipher}` prefix for the server to decrypt according to key configuration. Encryption keys must be managed outside Git, with restricted access, rotation plans, and secure backups.
- Use HTTPS for client-server connections and protect Config Server endpoints with appropriate authentication and authorization; consider mTLS when network security requirements demand it.
- Restrict repository read permissions following least privilege. Separate permission to read configuration from permission to modify configuration.
- Do not let debug or Actuator endpoints leak secrets; inspect logs, traces, and error messages to avoid recording sensitive values.

Encrypting values in Git does not solve the entire secret problem. Anyone with access to decryption keys or endpoints returning configuration can still read plain-text values. Manage key lifecycles, service account permissions, access audits, and incident response procedures for suspected leaks.

## 9. Configuration Change Governance

A single configuration commit can affect multiple services without changing any source code. Therefore, configuration change workflows need controls commensurate with their impact.

A practical workflow may include:

1. **Create reviewable changes**: update the right application/profile file, and describe the reason and impact scope in the pull request.
2. **Automated checks**: validate YAML syntax, schema, data types, required keys, and naming conventions; scan for accidentally committed secrets.
3. **Ownership-based reviews**: require approval from service or environment owners impacted by the change.
4. **Controlled release**: use appropriate branches or tags; verify in lower environments first before promoting to production.
5. **Post-release monitoring**: watch startup errors, connection errors, logs, metrics, and instance refresh status.
6. **Traceable rollback**: revert the commit or switch back to a known-good label; record the cause and impact of the rollback.

For production environments, fixed tags or commits usually make it possible to reproduce a release's configuration accurately. If a moving branch is used, understand that the same label name can point to different content over time. Deployment pipelines should record the actual configuration commit that was used.

Do not bundle all configuration changes into a single huge commit that is hard to review. Split changes by service or purpose, write clear commit messages, and plan rollouts. For potentially disruptive changes such as changing a database address, changing schemas, or lowering timeouts, coordinate release ordering between configuration and application versions.

## 10. Operations and Common Failures

Config Server becomes an important infrastructure service. When designing deployments, consider:

- **Availability**: multiple instances, health checks, load balancing, and recovery plans when Git or the network has issues.
- **Startup**: decide whether clients must fail fast or are permitted to use local configuration when the server is unavailable.
- **Latency and retries**: configure timeouts, bounded retries, and backoff; prevent many clients from retrying simultaneously and overloading the server.
- **Access control**: authenticate clients, secure the server and broker, and restrict management endpoints.
- **Observability**: monitor Git read failures, response times, refresh events, active labels/commits, and configuration binding errors.
- **Reproducibility**: record the profile, label, and configuration commit associated with each deployment.

| Symptom | Causes to check |
|---|---|
| Client cannot connect to Config Server | URL, DNS, port, TLS, firewall, authentication, or Config Server not ready yet. |
| Server returns empty configuration or missing keys | `spring.application.name`, profile, label, filenames, search paths, or Git read permissions. |
| Final value differs from the expected file | Another property source has higher precedence, extra profiles are active, or environment variables/CLI arguments are overriding it. |
| Git change does not appear on the client | Server has not seen the new commit, client has not refreshed, label still points to an old version, or bean does not support refresh. |
| Only some instances receive new configuration | Instances lost Bus connection, wrong broker or destination, refresh failed, or instances use different labels. |
| Application fails to start after changing configuration | Wrong value type, missing required key, undecryptable secret, or dependent service unavailable. |

When investigating, compare three layers: contents in Git, the `Environment` returned by Config Server, and the values the application actually uses. Comparing these three layers isolates errors faster than editing multiple files at once.

## 11. Recommended Learning and Practice Sequence

Learn step by step so you always understand where a configuration value comes from and how it reaches the application.

### Step 1: Understand Spring Boot Local Configuration

Build a small Spring Boot application using `application.yml`, `dev` and `prod` profiles, and `@Value` or `@ConfigurationProperties`. Try setting the same key in the common file, profile file, and environment variable to observe how Spring Boot picks a value.

**Expected outcome:** able to explain `Environment`, property sources, profiles, and how to inspect bound values.

### Step 2: Create a Git Configuration Repository

Create a separate repository containing `application.yml`, `application-dev.yml`, and files named after a service. Change a value, commit, and compare history. Practice using branches and tags to understand how labels tie to configuration versions.

**Expected outcome:** able to organize shared configuration, service-specific configuration, and environment-specific configuration.

### Step 3: Stand Up Config Server

Add the Config Server dependency, enable `@EnableConfigServer`, point the Git backend to the test repository, and call endpoints by application/profile/label. Test cases where a label or file does not exist as well.

**Expected outcome:** understand which files the server looks up and which property sources it returns.

### Step 4: Connect One or More Config Clients

Add Config Client, declare `spring.application.name` and `spring.config.import`, then run two applications with different names or profiles. Observe how they receive shared and service-specific configuration.

**Expected outcome:** able to explain the startup flow and the roles of application, profile, and label.

### Step 5: Experiment with Precedence Order

Place the same key in `application.yml`, a profile file, an application file, an environment variable, and a command-line argument. Change import placement or override settings in a test environment to observe the results.

**Expected outcome:** able to locate the source producing the final value and explain why that source won.

### Step 6: Refresh Configuration

Change a value in Git, confirm the server picks up the new commit, call refresh on a client, and verify the bean updates. Then add Bus and a broker to broadcast events to multiple instances.

**Expected outcome:** able to distinguish startup configuration fetch, local refresh, and Bus-based refresh.

### Step 7: Security and Release Governance

Enable authentication, HTTPS in appropriate environments, restrict Actuator endpoints, test a secret manager or encryption mechanism, and set up pull requests with automated checks. Practice releasing with fixed labels and rolling back to a previous configuration version.

**Expected outcome:** able to describe a safe, auditable, and recoverable configuration change workflow.

## 12. Self-Check for Understanding

After completing the overview section, answer these questions for yourself:

1. What roles do Config Server, Config Client, and the Git repository play?
2. At which step of configuration retrieval are `spring.application.name`, active profiles, and label used?
3. When should `optional:configserver:` be used and when should an application fail fast?
4. Why can you not conclude that local files always override—or are always overridden by—remote configuration?
5. Does a change in Git automatically update beans in a running application? Which mechanisms are needed?
6. How does Spring Cloud Bus differ from Config Server and Config Client?
7. Why does encrypting values in Git still require key management and endpoint access control?
8. How can you determine the exact configuration version a deployment is using?

If you can answer these questions and complete the hands-on steps, you have the foundation to dive deeper into Git backend configuration, profiles/labels, property source precedence, refresh, Bus, security, and operating Spring Cloud Config in multi-service systems.
