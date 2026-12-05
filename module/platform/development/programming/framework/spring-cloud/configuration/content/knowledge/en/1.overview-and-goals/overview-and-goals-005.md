# Distinguishing Application Configuration, Service Discovery, and Secret Management

In a system composed of multiple Spring Boot applications, services often need to know each other's addresses, how to behave per environment, and credentials to access resources. These pieces of data sometimes appear together in a single YAML file, yet they solve three distinct problems:

- **Application configuration** determines how an application behaves within an environment.
- **Service Discovery** helps an application find the right service and where available instances are currently running.
- **Secret Management** provisions, protects, and rotates sensitive credentials.

Distinguishing these three responsibilities accurately helps you choose the right Spring Cloud component, control access permissions, and modify the system more safely. Within the scope of Spring Cloud Configuration, Spring Cloud Config focuses on application configuration; it can collaborate with Service Discovery and secret management systems, but it does not replace either of them.

## 1. Looking at the Question Each Component Answers

| Responsibility | Question to answer | Common data | Common mechanisms |
|---|---|---|---|
| Application configuration | With what behavior and parameters should the application run? | Timeouts, retry limits, log levels, feature flags, URLs or logical names of dependent services | Spring Boot externalized configuration, Spring Cloud Config |
| Service Discovery | Which instances and addresses does the target service currently have? | Service ID, IP address, port, registration status, instance metadata | Eureka, Consul, Kubernetes Service/DNS, Spring Cloud DiscoveryClient and LoadBalancer |
| Secret Management | How does the application obtain and use credentials? | Passwords, tokens, private keys, certificates, signing or encryption keys | HashiCorp Vault, cloud secret managers, Kubernetes Secrets combined with proper protection policies |

You can remember this via three questions: **configuration** answers "how should it run," **discovery** answers "where to find it," and **secret management** answers "how is it authenticated and who is allowed to retrieve it."

This boundary is based on the purpose and lifecycle of the data, not on which file the data happens to sit in. For example, `http://inventory-service` can be a configuration value describing the logical name to call; the registry is what tracks the actual live instances of that service. A database password may be needed by an application at startup, yet it remains a secret that must be protected under its own policy.

## 2. Application Configuration: Deciding How the Application Behaves

Application configuration consists of parameters that can change per environment or operational need without modifying business logic. For example:

- HTTP ports, log levels, and request size limits.
- Timeouts, retry counts, connection pools, and circuit breaker thresholds.
- Enabling or disabling a feature with a feature flag.
- Logical names of dependent services or addresses of resources with stable endpoints.
- Business parameters such as order limits or reservation hold times.

Spring Boot supports externalized configuration: an application can receive properties from configuration files, environment variables, command-line arguments, and other property sources. As a result, the same artifact can be deployed across development, testing, and production with the right parameter set.

When there are multiple applications, Spring Cloud Config adds a centralized management model. Config Server reads configuration from a backend, typically Git; Config Client retrieves the configuration for its corresponding application, profile, and label. Operations teams can review change history in Git and organize shared configuration alongside service-specific configuration.

Example of a Config Client declaring its application name and Config Server address in `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:http://localhost:8888"
  profiles:
    active: staging
```

With the declaration above, the client is named `order-service`, uses the `staging` profile, and queries Config Server on port `8888`. The `optional:` prefix allows the application to continue starting when Config Server is unavailable; use it only when starting with local fallback configuration is designed and acceptable behavior. If centralized configuration is mandatory for the application to run properly, consider removing `optional:` so connection failures surface immediately at startup.

A configuration repository can be organized by application name and profile, for example:

```text
config-repo/
├── application.yml
├── order-service.yml
├── order-service-staging.yml
├── inventory-service.yml
└── inventory-service-production.yml
```

`application.yml` usually contains shared properties; files named by service and profile hold specialized configuration. How sources are merged and the final precedence order depend on Spring Boot's configuration mechanism, Config Data, and Config Server options. When multiple sources declare the same key, inspect the actual property sources rather than inferring purely from filenames.

In Spring Cloud Config, **profile** selects the configuration group by environment or runtime variant; **label** selects the version of configuration in the backend, typically corresponding to a Git branch, tag, or commit. Thus, profile and label answer two different questions: which runtime case the application needs configuration for, and which configuration version should be retrieved. Do not treat profiles as a security access-control boundary.

Example of a non-sensitive configuration snippet for `order-service`:

```yaml
checkout:
  timeout: 2s
  retry:
    max-attempts: 3

feature:
  new-checkout: false

inventory:
  service-id: inventory-service
```

These properties describe behavior and logical names used by the application. Changing a timeout or feature flag is an application configuration change; changing the instance count or current IP addresses of `inventory-service` belongs to the Service Discovery lifecycle.

## 3. Service Discovery: Finding Where Service Instances Are

In containerized environments or orchestration platforms, an instance's IP address and port can change when a service is redeployed, scaled, or rescheduled to another node. If every dependent application had to store specific IP addresses, configuration would quickly become stale and every instance change could trigger repeated configuration edits.

Service Discovery handles registering and locating services. A service instance registers its details with a registry; clients look up by service name to obtain available instances. A load-balancing component can select a suitable instance for each request.

In the Spring Cloud ecosystem, common choices include:

- **Eureka**: a registry and discovery server commonly used in Spring Cloud systems.
- **Consul**: provides a service registry alongside other capabilities such as health checks and a key/value store.
- **Kubernetes Service and DNS**: provides stable service names within a cluster; many applications do not need an additional Eureka registry if platform mechanisms already meet the requirement.
- **Spring Cloud DiscoveryClient and Spring Cloud LoadBalancer**: application-side abstractions and mechanisms for looking up or selecting instances when integrating with a discovery system.

For example, an application can call a service by the logical name `inventory-service` instead of hard-coding `10.0.4.21:8080`. The discovery client and load balancer coordinate with the registry or DNS mechanism to resolve the actual address. This logical name may be placed in application configuration, while the list of live instances and current addresses is managed by the discovery system.

Not every address needs Service Discovery. An external service endpoint with a stable address can be managed as ordinary configuration. For platform-managed databases, connectivity is typically managed via corresponding infrastructure endpoints and services. Use discovery when the system genuinely needs to locate service instances that change over time.

## 4. Secret Management: Protecting Credentials

Secrets are data whose unauthorized disclosure or use could lead to unauthorized access, spoofing, or loss of system control. For example:

- Database or message broker passwords.
- API tokens, OAuth client secrets, and third-party service credentials.
- Private keys, JWT signing keys, encryption keys, and certificates with private keys.
- Service-to-service credentials or operational account credentials.

These values differ from timeouts or feature flags because they require dedicated security policies: who can read them, for how long, for which workload, how access is audited, and when they must be revoked or rotated.

Do not store plain-text secrets in a configuration Git repository. Git keeps history; deleting a line in a newer commit does not remove the secret from older commits, clones, or backups. If a secret has been committed, assume it may have been exposed: revoke or rotate the credential, clean history per your organization's procedure, and audit where it was copied.

Dedicated secret management systems can store and issue secrets based on workload identity, policies, and leases. For example:

- HashiCorp Vault, including Spring Cloud Vault integration.
- AWS Secrets Manager, Azure Key Vault, or Google Cloud Secret Manager.
- Kubernetes Secrets, when combined with RBAC, encryption at rest, workload permission controls, and appropriate rotation workflows.

Applications should retrieve secrets using a least-privilege runtime identity, avoiding embedding long-lived credentials in source code or images. When supported by the platform, prefer short-lived credentials with automatic rotation. Avoid putting secret values into logs, error messages, management endpoints, or environment inspection pages; access to endpoints like Actuator must also be controlled.

Spring Cloud Config supports encrypting and decrypting properties when Config Server is configured with a suitable key. This mechanism is useful in some architectures, but the encryption key must be protected independently of the repository and access to the decrypt endpoint must be controlled. Encrypting a value in Git does not automatically provide full capabilities such as identity-based issuance, access auditing, revocation, and rotation. For high-risk secrets or those requiring frequent rotation, consider using a dedicated secret manager.

A practical rule is: the configuration repository can hold **references** to secrets or secret names, while the secret values themselves are supplied from an authorized system. If storing encrypted values is necessary, decryption keys must be managed outside the repository with clearly restricted access procedures.

## 5. Three Responsibilities Working Together in One System

Consider `order-service` needing to process orders, call `inventory-service`, and connect to a database. Each component participates in a different part of the process:

```mermaid
flowchart LR
    O[order-service] -->|Fetch timeout, feature flag, service ID| C[Spring Cloud Config Client]
    C -->|Request config by app, profile, label| S[Spring Cloud Config Server]
    S --> G[(Git config repository)]
    O -->|Look up inventory-service| D[Service Discovery]
    D -->|List of available instances| O
    O -->|Request credentials by workload identity| V[Secret Manager]
    V -->|Issue authorized secret| O
```

In this example:

1. Config Server supplies parameters such as timeout, retry, feature flag, and the logical name `inventory-service`.
2. Service Discovery locates the current instances of `inventory-service` so the client calls the right targets and can load-balance.
3. Secret Manager issues the database password or token according to the identity and permissions granted to `order-service`.

The three mechanisms can be deployed independently or integrated together. They may also all participate during application startup, yet fetching configuration successfully does not guarantee the service registry has healthy instances, and looking up a service does not guarantee resource credentials are valid.

## 6. Common Misconceptions and How to Avoid Them

| Misconception | Consequence | How to handle it |
|---|---|---|
| Using Config Server as a registry | Dynamic instance lists get hard-coded in the repository; infrastructure changes require manual config edits | Let Config Server manage application parameters; use discovery or platform DNS to locate instances |
| Storing plain-text passwords in Git | Credentials remain in history, clones, and backups | Use a secret manager; if exposed, revoke and rotate |
| Treating the `production` profile as a security boundary | Anyone who can read the repository can still read data in that profile | Enforce authorization at Git, Config Server, secret manager, and runtime infrastructure |
| Assuming config edits update all instances immediately | Some clients keep old values or only read configuration at startup | Design controlled refreshes, test applicability per bean, and use Spring Cloud Bus when broadcasting to multiple instances |
| Putting instance IPs in configuration files | Addresses become stale after scaling or redeployment | Use stable service names and Service Discovery when appropriate |
| Assuming Config Server encryption solves all secret management | Rotation, audit, revocation, and workload-scoped authorization may still be missing | Evaluate secret lifecycle and integrate a secret manager when needed |

Configuration refresh must also be distinguished from discovery. Spring Cloud Config allows clients to re-fetch configuration; Spring Cloud Bus can broadcast refresh events to multiple instances. However, not every property can be hot-applied safely, and the refresh mechanism does not replace health checks or instance re-registration. Each data type must be updated according to its own lifecycle.

## 7. How to Choose the Right Mechanism

When deciding where to manage a value, ask in order:

1. **Does this value control application behavior?** If yes, it is usually application configuration and can be managed with Spring Boot or Spring Cloud Config.
2. **Does this value describe the address of an instance that can change?** If yes, consider Service Discovery or the platform's DNS/service abstraction. Configuration may hold the logical name, while the registry or platform handles resolving instances.
3. **Does this value allow authentication, signing, or decryption?** If yes, treat it as a secret and manage it via a secret management mechanism with authorization, auditing, and rotation.

| Example | Primary classification | Reason |
|---|---|---|
| `checkout.timeout=2s` | Application configuration | Adjusts request-handling behavior |
| `feature.new-checkout=false` | Application configuration | Enables or disables a feature |
| `inventory-service` | Logical name in configuration; resolved by discovery | The application knows which service to call, while the registry finds specific instances |
| `10.0.4.21:8080` of a transient instance | Service Discovery | Address depends on deployment state and can change |
| `DB_PASSWORD` | Secret | Grants access to the database |
| Token-signing private key | Secret | Can produce signatures trusted by other systems |

A value may need to be referenced from multiple places, but one authoritative source must be designated for it. For example, Config Server can supply `inventory.service-id`, while the registry supplies current instances. The application can receive a secret name from configuration, then use its runtime identity to retrieve the secret value from Vault. This separation keeps each system responsible for its own data and lifecycle.

## 8. Objectives to Achieve After This Lesson

After this lesson, learners should be able to:

- Explain the differences among application configuration, Service Discovery, and secret management using the question each mechanism answers.
- Identify behavioral parameters, logical service names, instance addresses, and credentials in a Spring Boot configuration.
- Describe the roles of Config Server, Config Client, Git, profiles, and labels in centralized configuration management.
- Choose appropriate cases for using Eureka, Consul, or Kubernetes DNS/Services.
- Explain why plain-text credentials should not be stored in Git and why property encryption does not fully replace a secret manager.
- Design a coordinated flow: fetching configuration from Config Server, locating services via discovery, and obtaining secrets from an authorized source.

**Self-check:** If `order-service` needs to change a timeout under high load, update an `inventory-service` instance address after scaling, and rotate a database password, classify each change. Timeout belongs to application configuration; instance belongs to Service Discovery; password belongs to secret management. This classification helps apply changes in the right place, limit blast radius, and enforce appropriate access controls.
