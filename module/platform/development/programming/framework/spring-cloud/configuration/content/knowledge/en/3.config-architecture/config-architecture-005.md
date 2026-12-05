# Boundary Between Config Server's Own Configuration and Client-Served Configuration

## 1. Two Different Configuration Scopes

In a system using Spring Cloud Config, two groups of configuration are frequently placed in the wrong location:

1. **Configuration for Config Server itself to operate**: how the server starts, HTTP port, Git connection, search paths, authentication, encryption keys, TLS, logging, and health checks.
2. **Configuration distributed by Config Server to applications**: dependent service addresses, timeouts, log levels, feature flags, business limits, and runtime properties of each Spring Boot client.

Both groups can be written in YAML or properties, and may even contain keys with identical names. However, they belong to two different Spring `Environment` instances and are loaded at different times. Config Server reads its own runtime configuration to know how to provide the service; then it reads backends such as Git to return property sources to requesting clients.

For example, `server.port` in Config Server's deployment configuration file determines the HTTP port Config Server listens on. If `server.port` is placed in `order-service-prod.yml` in the served Git repository, that value is for the `order-service` application when running with the `prod` profile. It does not change Config Server's port.

This is a critical boundary when designing Spring Cloud Config: you must clearly identify **which process reads the configuration**, **which source the configuration is loaded from**, and **which clients can receive the configuration**.

## 2. Config Server Runtime Configuration

Config Server is a Spring Boot application. Like any standard Boot application, it has its own `Environment`, formed from startup configuration sources such as packaged configuration files, external files, environment variables, system properties, and command-line arguments.

This runtime configuration group determines how Config Server operates. Common properties include:

| Group | Examples | Effect on Config Server |
|---|---|---|
| Identity and networking | `spring.application.name`, `server.port`, SSL/TLS | Sets the server application name and configures the HTTP/HTTPS listener. |
| Git backend | `spring.cloud.config.server.git.uri`, `default-label`, `search-paths` | Specifies the repository, default branch, and where to look for configuration files. |
| Backend authentication | Git username/password or private key | Allows the server to read private repositories. |
| Endpoint protection | Spring Security, user/role, TLS | Controls which clients can call configuration endpoints. |
| Encryption and secrets | Keys or keystore used for encryption | Used to decrypt values encrypted with Spring Cloud Config's mechanism. |
| Administration | `management.*`, logging, health check | Supports monitoring and operating the server. |

Example `application.yml` deployed alongside Config Server:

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
          search-paths:
            - configs
          clone-on-start: true

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

In this example, `CONFIG_REPO_URI` is provided by the deployment environment. If Git requires authentication, access credentials must also be provided via a secret store or the platform's secret management mechanism. Never write tokens, passwords, or decryption keys directly into committed files.

Config Server needs to know which repository to read. Therefore, `spring.cloud.config.server.git.uri` is a server runtime property. Config Server uses it to connect to the Git backend; it is not a property every Config Client needs to receive.

`clone-on-start: true` helps catch some connection errors or repository read permission issues early at server startup. `search-paths` specifies directories the server searches inside the repository. These properties directly affect the server's backend operation.

## 3. Configuration Served by Config Server to Clients

The second configuration group is stored in the backend read by Config Server, usually a Git repository. Files here are selected by the client request's application name, profile, and label.

An example structure:

```text
config-repo/
└── configs/
    ├── application.yml
    ├── application-prod.yml
    ├── order-service.yml
    ├── order-service-dev.yml
    ├── order-service-prod.yml
    ├── payment-service.yml
    └── payment-service-prod.yml
```

Meaning of the files:

- `application.yml`: default configuration shared across client applications.
- `application-prod.yml`: shared configuration when clients request the `prod` profile.
- `order-service.yml`: default configuration for `order-service`.
- `order-service-prod.yml`: configuration specific to `order-service` in the `prod` environment.
- `payment-service-prod.yml`: configuration specific to `payment-service` in the `prod` environment.

Example `configs/application.yml`:

```yaml
logging:
  level:
    root: INFO

platform:
  connect-timeout: 3s
  read-timeout: 10s
```

Example `configs/order-service-prod.yml`:

```yaml
server:
  port: 8081

orders:
  reservation-timeout: 8s
  max-items-per-request: 50
```

When `order-service` requests configuration with profile `prod`, the matching property sources are located and returned by Config Server. `server.port` in the file above configures the `order-service` process; it does not control port `8888` of Config Server.

Client files should contain properties governing the behavior of the receiving application. For example: `spring.datasource.*`, `logging.*`, `management.*`, `orders.*`, `payments.*`, or properties bound to `@ConfigurationProperties`. Sensitive values such as database passwords, API tokens, and private keys must be supplied via a secret manager or an encryption mechanism with securely managed keys.

## 4. Same Filename Does Not Mean Same Scope

A common point of confusion is that both the Config Server application and the Git repository can contain a file named `application.yml`.

| File Location | Who Loads the File? | Scope of Impact |
|---|---|---|
| `config-server/src/main/resources/application.yml` or server deployment config file | Spring Boot Config Server at startup | The Config Server process itself. |
| `config-repo/configs/application.yml` | Config Server reads from Git when handling requests | Config Clients matching that shared configuration. |
| `config-repo/configs/order-service-prod.yml` | Config Server reads when a client requests `order-service` with profile `prod` | The `order-service` application in the `prod` profile. |
| `order-service/src/main/resources/application.yml` | Spring Boot Config Client at startup | The `order-service` process itself, including bootstrap values needed before calling Config Server. |

A filename only has meaning within the context where it is loaded. An `application.yml` on Config Server's classpath does not automatically become the shared configuration file the server returns to clients. Conversely, `application.yml` in the Git backend does not automatically become Config Server's runtime configuration.

Similarly, a key name does not determine scope on its own. If `spring.cloud.config.server.git.uri` is placed in the Git repository, Config Server may return that key as a client property. It does not change the Git backend currently used by Config Server. Only a process that loads that property source into its own `Environment` can use the value to configure its behavior.

If a client is itself a Config Server application and loads `spring.cloud.config.server.git.uri` into its runtime, that key can take effect for that dual client/server process. This is a special case requiring intentional design; never put backend administration properties into shared configuration files just because the key names look related.

## 5. Client Bootstrap Configuration Also Belongs to a Separate Boundary

Config Client must know certain information before it can call Config Server. This initial information is usually provided via the deployment environment or the client's local configuration file:

- Application name, usually via `spring.application.name`.
- Profiles to activate, for example `spring.profiles.active`.
- Config Server address declared via `spring.config.import`.
- Label to read, if pinning to a specific version.
- Credentials for the client to access endpoints, if required by the server.

Example local configuration file for `order-service` using Config Data:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:${CONFIG_SERVER_URI}"
  cloud:
    config:
      label: ${CONFIG_LABEL:main}
      username: ${CONFIG_SERVER_USER}
      password: ${CONFIG_SERVER_PASSWORD}
```

The environment variables in the example are supplied by the deployment platform. `CONFIG_SERVER_URI` points to Config Server; `CONFIG_LABEL` selects the configuration version; username/password authenticate the client if the server is protected by the corresponding mechanism.

The client needs this information before fetching remote configuration. Therefore, do not place the server address, client identity, or initial connection details solely inside the very repository the client must connect to in order to read. If bootstrap configuration depends entirely on the result of fetching remote configuration, the client will not have enough information to make the first request.

`optional:configserver:` can be used when the application is permitted to start with local fallback configuration if Config Server is temporarily unavailable. For services that require centralized configuration, keep the import mandatory so retrieval failures are detected immediately at startup. This is a decision about client bootstrap behavior.

Older projects may use `bootstrap.yml` and the bootstrap context. With Spring Boot supporting Config Data, `spring.config.import` is the modern way to declare it. Do not mix the two mechanisms without understanding the Spring Boot and Spring Cloud versions in use.

## 6. Processing Flow from Server Startup to Client Receiving Configuration

```mermaid
sequenceDiagram
    participant S as Config Server
    participant G as Git config repository
    participant C as Config Client

    Note over S: Start Spring Boot server
    S->>S: Load own runtime Environment
    S->>G: Connect to backend using Git URI and credentials
    G-->>S: Repository and configuration revision
    Note over C: Start client
    C->>C: Load bootstrap: application, profile, label, server URI
    C->>S: GET /{application}/{profile}/{label}
    S->>G: Locate matching files
    G-->>S: Contents of configuration files
    S-->>C: Environment containing property sources
    C->>C: Load property sources into client Environment
```

Two loading flows occur on two sides:

1. Config Server loads its own runtime configuration, then uses backend properties to access Git.
2. Config Client loads its own bootstrap configuration, calls the Config Server endpoint, and places remote property sources into the client's `Environment`.

Config Server does not need to load every client's full configuration into its own `Environment`. It only reads backend contents to generate responses for individual requests. This allows the same server to serve many applications and profiles without mixing their runtime configurations into the server process.

## 7. Should Config Server Fetch Its Own Configuration from Config Server?

Normally, Config Server should have an independent, reliable startup configuration source. Essential details for accessing the backend—such as Git URI, credentials, decryption keys, and endpoint security settings—must be available when the server starts.

If Config Server had to call itself to obtain the Git URI required to serve configuration, a circular dependency would arise: the server needs to read configuration to know how to read configuration. If the server has not started or the backend is not connected yet, it cannot fetch the information needed to recover itself.

It is possible to build a model where a Config Server is also a Config Client of another Config Server, but this is a specialized architecture requiring a bootstrap endpoint and an independent source of truth. In that model, you must clearly define which server is the bootstrap source, which server serves business configuration, and how to recover when the upstream source fails. Avoid accidentally creating circular dependencies between Config Servers.

For typical systems, the simplest and most operable approach is to supply Config Server's runtime configuration via deployment files, environment variables, a secret manager, or an infrastructure configuration management system. The Git repository served by Config Server stays focused on client configuration.

## 8. Organizing Repositories and Access Permissions to Preserve Boundaries

Separating files into directories makes them easier to read and manage, but **directory structure does not create a security boundary by itself**. If a client is allowed to call endpoints and Config Server permits requesting any application name, that client could attempt to request another application's configuration. `search-paths` only tells the server where to look for files; do not treat it as an authorization mechanism.

You can apply the following measures:

- Use separate repositories for Config Server operational configuration and client-served configuration. Never place Git credentials, encryption keys, or server protection passwords in the client repository.
- If multiple teams or tenants require isolation, consider separate repositories/backends, separate Config Servers, or an application/profile authorization layer enforced on the server side.
- Grant least-privilege Git read permissions to Config Server's service account; separate repository read access from pull request creation and merge permissions.
- Protect Config Server endpoints with HTTPS and authentication. Design authorization so clients can only read the configuration they are permitted to receive.
- Restrict Actuator endpoint exposure. Endpoints like `env`, `configprops`, or management endpoints can expose configuration values; only expose them on management networks with appropriate permissions.
- Manage secrets through a secret manager or encryption mechanism; keep decryption keys outside the repository with auditing and a rotation plan.
- Record the actual application, profile, label, and Git revision on release to trace distributed configuration.

Spring Cloud Config supports configuring multiple Git repositories by application patterns in appropriate backend setups. You can use this feature to route applications to different repositories. However, repository routing and caller authorization are two separate concerns: you still need to protect endpoints and verify client identity.

## 9. Verifying Boundaries in Practice

When deploying or investigating an incident, verify each layer separately.

| Question | Where to Check | What to Confirm |
|---|---|---|
| Which port does Config Server listen on? | Server runtime configuration and health check | `server.port`, TLS, deployment address. |
| Which repository is the server reading? | Runtime Environment and backend logs | Git URI, default label, search paths, access permissions. |
| Which configuration is the client requesting? | Client startup logs and request endpoint | Application, active profile, label, Config Server URI. |
| Which files does the server return? | Endpoint `/{application}/{profile}/{label}` | List of property sources and corresponding revision. |
| Which value is actually used by the client? | `Environment` and bound beans in the client | Property source order, environment variables, system properties, and command-line arguments. |
| Is there a risk of leaking server configuration? | Repository contents, endpoints, permissions, and logs | Backend credentials, encryption keys, security config, and sensitive data. |

For example, you can call the endpoint with a request containing a specific application, profile, and label:

```text
GET https://config.example.internal/order-service/prod/release-2026-11
```

The endpoint returns an `Environment` with the matching property sources. Call this endpoint only with an authorized account and avoid copying responses containing secrets into logs or tickets. If you need to inspect Config Server's runtime configuration, use protected internal administration tools; do not infer it from responses intended for `order-service`.

## 10. Common Boundary Mistakes

| Incorrect Practice | Consequence | How to Handle |
|---|---|---|
| Putting `spring.cloud.config.server.git.uri` into the client-served Git repository expecting the server to switch backends | The server does not load that key into its runtime just because it sits in the served repository. | Place the Git URI in Config Server's deployment configuration or an independent bootstrap source. |
| Putting Git passwords, encryption keys, or server protection passwords into shared `application.yml` | Secrets may be returned to any client authorized to read configuration. | Move secrets to a secret manager or the server's private secure source. |
| Assuming `application.yml` on Config Server's classpath is distributed to every client | Confuses two independent configuration loading locations. | Inspect files in the backend the server serves and call the endpoint by application/profile/label. |
| Placing `spring.config.import` and the server address only in the remote repository | The client lacks the address to make its initial configuration fetch request. | Supply bootstrap settings from local files, environment variables, or the deployment platform. |
| Assuming `search-paths` prevents clients from reading configuration outside a folder | Creates a false sense of security; file search paths are not authorization. | Protect endpoints, authorize by application, and separate backends when isolation is required. |
| Making Config Server depend on its own endpoint to obtain the Git URI | Can create a circular dependency at startup or recovery. | Keep the server's bootstrap source independent or design a separate upstream Config Server. |
| Exposing the `env` endpoint publicly to inspect configuration values | Can leak secrets and infrastructure details. | Restrict management endpoints, enforce authentication, and allow access only from management networks. |

## 11. Hands-on Exercise to Distinguish Both Scopes

Complete this exercise with one Config Server and one Config Client to verify the boundary directly.

### Step 1: Create dedicated runtime configuration for the server

Put Config Server on port `8888`, declare the Git URI via the `CONFIG_REPO_URI` environment variable, configure the default label and `search-paths`. Start the server and confirm it can read the repository.

**Expected outcome:** be able to explain what each runtime property does and which process loads it.

### Step 2: Create configuration served to clients

In the repository, create `application.yml` with one shared value and `order-service-dev.yml` with one specific value. Do not put Git credentials or server keys in these files.

**Expected outcome:** distinguish server deployment files from files in the Git backend.

### Step 3: Call the endpoint by application/profile/label

Request configuration for `order-service/dev/main` from Config Server. Observe the returned property sources and identify which shared and specific files are used.

**Expected outcome:** explain why the server returns client configuration without altering its own runtime.

### Step 4: Verify identically named keys

Set `server.port` in Config Server's runtime configuration and a different `server.port` value in `order-service`'s configuration file. Restart the server if needed, call the endpoint, and run the client to confirm each value affects the right process.

**Expected outcome:** understand that scope depends on which process loads the property source, not on the key name alone.

### Step 5: Verify bootstrap and security

Put `spring.application.name`, `spring.config.import`, and necessary connection details into the client's initial configuration. Enable Config Server endpoint authentication, verify read permissions, and confirm responses contain no Git credentials or server secrets.

**Expected outcome:** be able to explain what the client needs before its first call and how to keep server secrets out of distributed configuration.

## 12. Self-Check

1. How do the two main configuration groups in Spring Cloud Config differ?
2. At which stage is `spring.cloud.config.server.git.uri` used by Config Server?
3. Why can `server.port` in a Git file configure a client without changing Config Server's port?
4. How do the two `application.yml` files on the server classpath and in the Git repository differ?
5. What information must a client know before calling Config Server for the first time?
6. Why cannot `search-paths` replace an authorization mechanism?
7. What risk arises if Config Server must call itself to obtain Git connection details?
8. Where must you check to ensure server runtime secrets are not distributed to clients?

By answering these questions and completing the exercise, learners can organize Config Server runtime configuration, Config Client distributed configuration, and client bootstrap configuration into clear boundaries that are easy to protect and operate.
