# What Centralized Configuration Is and What Problems It Solves

When a Spring Boot system has multiple services and multiple runtime environments, configuration quickly becomes a critical part of operations. Each service needs to know how to connect to databases, call other services, set timeouts, enable features, and adjust logging levels. These values often differ across development, testing, and production environments; some also need to change while the application is running.

Spring Cloud Config provides a way to organize centralized configuration for distributed systems. Config Server reads configuration from a managed source, typically Git, and then serves that configuration over HTTP to Spring Boot applications acting as Config Clients. As a result, development teams can manage configuration by application, profile, and version, track change history, and actively distribute changes to services.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what centralized configuration is, why scattered configuration makes operating multiple services difficult, and which parts of the problem Spring Cloud Config solves.
- Describe the roles of Config Server, Config Client, and the Git configuration repository in the configuration retrieval flow.
- Recognize how to organize shared configuration, application-specific configuration, environment-based profiles, and labels pointing to configuration versions.
- Understand that effective values are formed from multiple configuration sources and that precedence order must be checked when duplicate keys exist.
- Distinguish between fetching configuration at startup and refreshing configuration while the application is running; recognize the roles of Actuator and Spring Cloud Bus.
- State fundamental principles for protecting secrets, controlling access, and safely governing configuration changes.

## 2. Problems When Configuration Is Scattered

Imagine an e-commerce system with three services: `order-service`, `payment-service`, and `inventory-service`. Each service may run in `dev`, `staging`, and `prod` environments. They need configuration groups such as database addresses, dependent service URLs, timeouts, connection limits, log levels, and feature flags.

If configuration only resides in individual source code repositories or is packaged statically into each build, operations teams often encounter the following problems:

| Problem | Consequence when the system has multiple services |
| --- | --- |
| The same value is declared in multiple places | Services easily drift out of sync after a change; missing an update in one place can cause hard-to-trace bugs. |
| Environment configuration is mixed with application configuration | There is a risk of accidentally shipping `dev` addresses, feature flags, or settings into `prod`. |
| Changing configuration requires editing source code or rebuilding | A small operational change can trigger unnecessary build and deployment pipelines. |
| No centralized change history | It is difficult to determine who changed which value, when it changed, and how to restore the previous state. |
| Each team chooses its own way to store and distribute configuration | Access control, review, and incident response processes become inconsistent. |

Configuration variables do not always need centralized management. A small application with simple deployment may only need environment variables or external configuration files. The need grows when multiple applications must share certain values, have multiple environments, require a clear change history, or need controlled update distribution.

## 3. Centralized Configuration and Spring Cloud Config

**Centralized configuration** is a way of storing, organizing, and distributing configuration through a single managed hub. Applications still use configuration values at runtime, but they do not have to locate and maintain an independent copy of every environment configuration themselves.

In the Spring Cloud Config model, there are three main components:

1. **Configuration repository:** the place where configuration files are stored. Git is a commonly used backend because it provides commit history, branches, tags, and review mechanisms.
2. **Spring Cloud Config Server:** a Spring Boot application that provides an HTTP API, reads configuration from the backend, and produces a set of properties matching the application name, profile, and label requested by the client.
3. **Spring Cloud Config Client:** a library integrated into a Spring Boot application. The client determines the application name and profile, connects to Config Server, and then adds the received property sources into the application's configuration environment.

The basic flow can be visualized as follows:

```mermaid
flowchart LR
    Dev[Development and operations team] -->|Commit configuration| Git[(Git configuration repository)]
    Git -->|Read by application, profile, label| Server[Spring Cloud Config Server]
    Server -->|HTTP: Environment and property sources| Order[order-service - Config Client]
    Server -->|HTTP: Environment and property sources| Payment[payment-service - Config Client]
    Server -->|HTTP: Environment and property sources| Inventory[inventory-service - Config Client]
```

Config Server does not need to know the business logic of individual services. It is responsible for locating and providing property sources. The client application still decides how to consume properties via `@Value`, `@ConfigurationProperties`, or standard Spring Boot configuration mechanisms.

An important point is that **centralizing configuration management does not mean every application shares the same set of values**. Each client receives a configuration set based on its application identity, profile, and label.

## 4. Organizing Configuration by Application, Profile, and Label

Spring Cloud Config typically maps the application name and profile to filenames in the configuration repository. For example:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
└── payment-service.yml
```

- `application.yml` contains properties shared across multiple applications.
- `application-prod.yml` contains shared properties when applications run with the `prod` profile.
- `order-service.yml` contains configuration specific to `order-service`.
- `order-service-dev.yml` and `order-service-prod.yml` contain service-specific configuration for each environment.
- `payment-service.yml` contains configuration specific to `payment-service`.

Matching sources are combined by Config Server into an `Environment` returned to the client. If the same key appears in multiple sources, the order of property sources determines the effective value. Therefore, understanding precedence order is an important operational requirement; you should not assume that shared configuration, application-specific configuration, remote configuration, or environment variables always win in every case. The final order also depends on Spring Boot's configuration rules and the override policy configured for the Config Client. When conflicts occur, inspect the property sources and the application's actual resolved values.

**Profile** describes a group of settings corresponding to a runtime context, commonly `dev`, `test`, `staging`, or `prod`. Profiles help keep environment-specific values in the right place, but a profile name itself is not a security mechanism. You should not place secrets in a file simply because the file is named `*-prod.yml`.

**Label** selects the version of the configuration repository that Config Server will read. With a Git backend, a label can point to a branch, tag, or a supported commit. For example, a development environment can follow an actively changing branch, while a production release can be pinned to an approved tag or commit. Version pinning helps reproduce the configuration of a deployment and supports rollback when needed.

## 5. Minimal Architecture Example

Config Server is a Spring Boot application with the `spring-cloud-config-server` dependency added and server functionality enabled:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Example configuration for the server to read a Git repository:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/example/platform-config.git
          default-label: main
```

The repository URI and label in the example must be replaced with the actual values for your system. Credentials for reading a private repository must be supplied through a proper secret management mechanism, not written directly into a shared configuration repository.

The client application adds the `spring-cloud-starter-config` dependency and declares the application name and Config Server address. With Spring Boot's modern Config Data mechanism, the configuration can start as follows:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: dev
  config:
    import: "optional:configserver:http://localhost:8888"
```

At startup, the client uses `order-service` as the application name, the `dev` profile, and calls Config Server at the declared address. Depending on the deployment setup, a label can also be configured to select a specific configuration repository version.

The `optional:` prefix allows the application to continue starting if Config Server is unreachable. This approach is only appropriate when the application has safe default values or fallback configuration sources. If missing remote configuration would cause the application to behave incorrectly, configure startup to fail when required configuration cannot be retrieved and treat Config Server availability as an operational dependency.

Config Server exposes endpoints by application name, profile, and label. For example, a `GET /order-service/dev/main` request asks for the configuration of `order-service`, profile `dev`, at label `main`. Specific APIs must be protected with appropriate authentication, authorization, and network access controls.

## 6. What Does Centralized Configuration Solve?

### Synchronizing Shared Values

A shared property, such as a default log level or connection configuration for a platform service, can be managed in one place. When making a change, operations teams can review a clearly scoped change and identify the affected applications.

### Decoupling Configuration from the Build Lifecycle

An application can be packaged once and receive environment-appropriate configuration at startup. This reduces the need to create separate builds just because a URL, timeout, or environment parameter changes. However, configuration changes still need to be tested and rolled out according to the system's process.

### Tracking and Rolling Back Changes

When the configuration repository uses Git, each change can be tied to a commit, an author, review comments, and an approval workflow. If a change causes an incident, operations teams can identify the previous version and roll back via a controlled Git change or pin clients to a verified label.

### Managing Multiple Environments and Multiple Services

Application names and profiles create a convention-based separation. The payment service can keep its own configuration while shared properties are still reused. This reduces duplication and clarifies the impact scope of each change.

### Supporting Runtime Configuration Updates

Config Client typically fetches configuration at startup. When configuration in Git changes, running applications do not automatically re-read every value by default. Individual instances can be asked to refresh via Spring Boot Actuator and Spring Cloud's refresh mechanism. In multi-instance systems, Spring Cloud Bus can broadcast a refresh event through a broker so connected instances refresh together. Endpoints must be configured and secured, and you must verify how each bean receives new values; not every object in an application updates automatically just because the Git repository has a new commit.

## 7. Fetching Configuration, Refreshing, and Spring Cloud Bus

The configuration lifecycle can be divided into three stages:

1. **At startup:** the client uses its application name, profile, and label to request configuration from Config Server. The received property sources join the application's `Environment` according to configured precedence rules.
2. **When configuration in Git changes:** Config Server can read the new version for the label used by the client. Running instances may still retain the old values until they are refreshed or restarted.
3. **When a refresh command is issued:** a single instance can be refreshed using an appropriate Actuator endpoint, for example `/actuator/refresh`. In a multi-instance system, Spring Cloud Bus supports broadcasting a global event, for example via the `/actuator/busrefresh` endpoint, so connected clients receive the notification and perform a refresh.

Spring Cloud Bus requires a supported messaging infrastructure, such as RabbitMQ or Kafka, along with corresponding connection and security configuration. The bus distributes refresh events; it does not replace the Git repository, Config Server, or change approval processes. Management endpoints must have restricted access because a broad refresh command can affect many services simultaneously.

Some beans need to be recreated or registered with the refresh scope mechanism to properly receive new values. Side effects such as reopening connections, resizing pools, or updating in-use resources must be tested for each configuration type. When hot updates are not required, restarting through a controlled rollout is sometimes more predictable.

## 8. Protecting Secrets and Solution Limitations

Config Server centralizes configuration distribution, so it also becomes a critical point that must be strictly protected. Database URLs, passwords, tokens, signing keys, and credentials must not be placed in Git in plain text. Core principles include:

- Prefer a dedicated secret management system such as Vault or the deployment platform's key/secret management service. Only include references to secrets in configuration if the application can retrieve the secrets through a protected mechanism.
- If using Spring Cloud Config's encryption capability, decryption keys must be managed outside the configuration repository, access must be restricted, and encrypt/decrypt endpoints must be protected. Encrypted values still require rotation procedures and access control.
- Enable TLS for client-to-server connections and server connections to related systems where appropriate; authenticate clients, restrict Git repository read permissions, and restrict who can modify configuration.
- Do not log tokens, passwords, or sensitive values in logs, error messages, or diagnostic data. Inspect configuration contents before committing.
- Separate read, modify, and approval permissions. An application should only receive the configuration it needs.

Spring Cloud Config also does not solve every operational problem on its own. It does not replace service discovery, secret management systems, deployment tools, or infrastructure governance policies. It does not automatically verify that a new value is business-valid, nor does it guarantee that every instance has applied the same version. Operations teams still need testing, status monitoring, and rollback plans.

## 9. Principles for Governing Configuration Changes

To ensure centralized configuration delivers benefits without creating a single point of widespread failure, establish a clear change process:

1. **Standardize structure:** agree on application names, profiles, labels, and file naming conventions; only place shared properties at the common level when multiple applications truly share the same meaning.
2. **Review changes:** use pull requests or an equivalent review mechanism; describe the reason, impact scope, approvers, and rollback plan.
3. **Validate before distribution:** check YAML syntax, data types, required keys, and valid values; run appropriate tests with the new configuration.
4. **Pin versions when reproducibility is needed:** prefer approved tags or commits for deployments requiring stability; record which label each environment is using.
5. **Roll out progressively:** test changes in a lower environment or on a small group of instances first, observe logs, metrics, and business behavior, and only then expand.
6. **Prepare for rollback:** record the previous version, track refresh timestamps, and define how to return instances to a known-good configuration.
7. **Operate Config Server with appropriate reliability:** monitor health, Git connectivity, latency, and configuration fetch errors; consider multiple instances, authentication, and fallback plans when the backend is unavailable.

For high-impact changes such as dependent service URLs, connection limits, or flags that enable/disable business flows, assess the impact before broadcasting a mass refresh event. A syntactically valid commit can still produce unintended behavior when applied across the entire system.

## 10. When Should You Use Spring Cloud Config?

Spring Cloud Config is well suited when a system has multiple Spring Boot applications, multiple environments, or a need for Git-based centralized configuration control. It is especially useful when teams need change history, reviews, configuration version selection, and coordinated refreshes across multiple instances.

If there is only one small application with few changing settings, environment variables and external configuration files may already be sufficient. Adding Config Server also means adding another service to deploy, secure, monitor, and maintain. Choose a solution based on the number of applications, rate of change, audit requirements, and your team's operational capacity.

When adopting it, keep three points in mind: the configuration repository is where versions are managed; Config Server distributes property sources by application, profile, and label; and Config Client consumes and applies them according to Spring Boot's configuration rules. Refresh, security, and change governance must be designed alongside the architecture from the start so that configuration is distributed consistently and remains under control.
