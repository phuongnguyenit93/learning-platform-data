# EnvironmentRepository and the Server-Side Environment Model

Spring Cloud Config Server provides centralized configuration for multiple Spring Boot applications. To serve a request, the server must determine which application is asking, which profiles are active, which label is selected, and which configuration repository to read. The two core components responsible for this work are **`EnvironmentRepository`** and the **`Environment`** model.

`EnvironmentRepository` is the abstraction that retrieves configuration from backends such as Git, the filesystem, or multiple combined sources. `Environment` is the standardized result returned by Config Server to the client, containing request metadata and a list of `PropertySource` entries. Understanding both components helps you organize repositories, predict precedence order, and systematically diagnose misconfigurations.

## 1. Position of EnvironmentRepository in the Architecture

Config Server sits between client applications and configuration repositories. A client sends a request by application name, profile, and label. The server passes the request to the appropriate repository, builds an `Environment` object, and returns the result over HTTP.

```mermaid
flowchart LR
    C[Spring Boot Client] -->|application / profile / label| API[Config Server HTTP API]
    API --> ER[EnvironmentRepository]
    ER --> G[(Git repository)]
    ER --> N[(Native file system)]
    ER --> M[Composite repositories]
    G --> ENV[Environment]
    N --> ENV
    M --> ENV
    ENV -->|PropertySources + metadata| API
    API -->|HTTP response| C
```

The flow can be broken down into steps:

1. The client determines `spring.application.name`, active profiles, and the label to use.
2. The client calls Config Server, typically via the `/{application}/{profile}/{label}` endpoint.
3. The server-side controller passes those three parameters to `EnvironmentRepository`.
4. The repository reads matching configuration documents from the backend and converts them into property sources.
5. Config Server assembles the property sources into an `Environment`, attaches metadata such as label and source version if available, and returns the response.
6. The client receives the remote property sources and loads them into the application's `Environment` so Spring Boot can bind properties.

`EnvironmentRepository` decouples configuration retrieval from the HTTP protocol. Config Server can swap Git for the filesystem or a composite repository while keeping the same response model for clients.

## 2. What Is EnvironmentRepository?

`EnvironmentRepository` is the server-side abstraction used to locate configuration by three parameters:

```java
public interface EnvironmentRepository {
    Environment findOne(String application, String profile, String label);
}
```

This is a simplified signature showing the primary responsibility of the abstraction. `application` is the name of the application to configure, `profile` is the requested set of profiles, and `label` identifies the configuration version or branch in backends that support labels.

Repository implementations determine how requests map to data:

| Repository Type | Backend | Use Case |
|---|---|---|
| Git repository | Remote Git repository or local clone | Manage configuration with commits, branches, tags, and change reviews. |
| Native repository | Directory on the filesystem or classpath | Local development, testing, or environments where configuration is supplied as files. |
| Composite repository | Multiple different repositories | Combine multiple sources, e.g., shared configuration from Git and specific configuration from another store. |
| Specialized repository | Supported or custom-integrated database or secret/configuration store | Organizations that already operate their own configuration storage system. |

The client does not need to know whether the repository reads from Git or the filesystem. The client only needs the Config Server address and the application, profile, and label to request.

## 3. Server-Side Environment Model

`Environment` is the object representing the configuration set Config Server found for a request. This model contains metadata and a list of `PropertySource` items.

| Field | Meaning |
|---|---|
| `name` | Requested application name, typically matching the client's `spring.application.name`. |
| `profiles` | Profiles the server used to look up configuration. |
| `label` | Requested or repository-used label, such as a branch name, tag, or version. |
| `version` | Version information of the configuration source; with Git this is often a commit ID. |
| `state` | State metadata provided by the repository or backend when supported. |
| `propertySources` | List of property sources, each with a name and a map containing keys and values. |

For example, client `orders-service` requests profile `prod` at label `main`. Config Server might return a JSON response similar to:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "4f31a8c2d7e9",
  "state": "",
  "propertySources": [
    {
      "name": ".../orders-service-prod.yml",
      "source": {
        "server.port": 8081,
        "app.payment.enabled": true
      }
    },
    {
      "name": ".../orders-service.yml",
      "source": {
        "app.payment.enabled": false,
        "app.timeout": "3s"
      }
    },
    {
      "name": ".../application.yml",
      "source": {
        "app.region": "ap-southeast-1",
        "app.timeout": "5s"
      }
    }
  ]
}
```

This is an illustrative response structure; actual source names, commit IDs, and values depend on the backend. A `PropertySource` has two important parts:

- `name` indicates which document or source the data came from, which is useful when investigating an overridden value.
- `source` contains the configuration key-value pairs the client can use.

The `propertySources` list is ordered. Sources are returned in the precedence order provided by Config Server; a source appearing earlier has higher precedence when keys overlap within that source set. Therefore, never look only at a key's value while ignoring the name and position of the property source containing it.

The server-side `Environment` is a configuration description for one specific request. It is not a single shared `Environment` object shared directly across all clients. Each client receives its own response according to the requested application, profile, and label, then integrates that data into its local `Environment`.

## 4. Application, Profile, and Label Determine Selected Documents

The three input parameters of `findOne` define the search scope.

**Application** is usually taken from `spring.application.name`. Config Server uses this name to locate application-specific files. If a client does not set an appropriate name, the server may match only shared documents or fail to find application-specific documents.

**Profile** indicates the runtime environment, such as `dev`, `test`, or `prod`. A profile can trigger specialized documents. For example, for `orders-service` and profile `prod`, the Git backend might contain:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
```

`application.yml` provides shared configuration; `orders-service.yml` adds default configuration for the application; files with the `prod` suffix provide profile-specific configuration. The repository and Config Server combine the matching documents into property sources according to backend rules and configured precedence order.

**Label** identifies the configuration version. With Git, a label is usually a branch, tag, or commit. For example, `main` can point to configuration under development, while a release tag can preserve approved configuration for a deployment. Specifying labels explicitly helps clients and deployment environments request the exact configuration set.

The primary endpoint has the form:

```text
/{application}/{profile}/{label}
```

For example:

```text
http://localhost:8888/orders-service/prod/main
```

Config Server also supports endpoints returning configuration in formats like YAML or properties. When full metadata and source ordering need to be diagnosed, the JSON Environment endpoint is a convenient inspection point.

## 5. Configuring Git EnvironmentRepository

Git is a popular backend because every configuration change has commit history, can be reviewed, and allows selecting versions again. A minimal Config Server can be declared as follows:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Declare the repository in Config Server's `application.yml`:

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
          search-paths:
            - '{application}'
          clone-on-start: true
```

The properties serve the following roles:

- `uri` points to the Git repository containing configuration files.
- `default-label` specifies the label used when a request does not provide its own label. Explicit declaration avoids relying on default branch names or differences across versions.
- `search-paths` specifies directories to search inside the repository. The `{application}` placeholder enables organizing configuration per application.
- `clone-on-start` instructs Config Server to clone the repository on startup so Git access errors are detected earlier.

Config Server can clone the repository to a local working directory and update data according to operational configuration. The Git access account needs least-privilege read permissions. For private repositories, credentials must be supplied via the deployment environment's security mechanism; never write tokens or passwords directly into committed configuration files.

`version` in the Environment response helps link configuration output to a specific Git commit. When reproducible deployments are required, record the label and commit ID used in that deployment. Branches can move as new commits arrive, whereas fixed tags or commit IDs identify versions more accurately.

## 6. Native and Composite EnvironmentRepository

### Native repository

The Native repository reads files from the filesystem or classpath. This is useful during development, testing Config Server, or when the deployment platform already provides configuration files at a controlled path.

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:./config-repo
```

The `native` profile activates the filesystem backend. `search-locations` specifies where to look for configuration files. The `file:` path clarifies that configuration comes from the filesystem; ensure the Config Server process has read access to the correct directory when running in containers or on servers.

The Native repository fits certain deployments but does not inherently provide change history, reviews, or commit selection like Git. If using the filesystem as the primary source, the organization needs its own process to manage versions and distribute files consistently.

### Composite repository

A Composite repository combines multiple `EnvironmentRepository` backends into a single Environment result. For example, an organization can pull shared configuration from Git and supplement an application group's configuration from another repository.

```yaml
spring:
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
          - type: git
            uri: https://git.example.com/platform/team-config.git
            default-label: main
```

The declaration order of repositories in a composite affects precedence when multiple sources provide the same key. Under composite rules, an earlier repository has higher precedence than a later repository. Design this order deliberately and inspect the Environment response to confirm the intended value wins when keys overlap.

Component repositories also need clear error handling. If a required source is unreachable, Config Server must surface an error so operators notice that the returned configuration may be incomplete. Do not treat a response missing property sources as successful if the system requires all sources to be available.

## 7. Reading and Inspecting the Returned Environment

Once Config Server is running on port `8888`, you can send a request with `curl`:

```bash
curl http://localhost:8888/orders-service/prod/main
```

When reading the response, check sequentially:

1. Does `name` match the application name the client is using?
2. Does `profiles` contain the required profiles?
3. Does `label` match the deployed branch, tag, or commit?
4. Does `version` match the expected configuration source version?
5. Does `propertySources` contain the expected files, and is their order aligned with the precedence policy?
6. Do critical keys have the right values in the highest-precedence source?

For example, if `app.timeout` has an unexpected value, search for this key across each item in `propertySources`, note the source name, and determine which source appears first. This usually reveals whether the issue lies in a profile file, a shared file, composite ordering, or the requested label.

Some common situations:

| Symptom | Causes to Check |
|---|---|
| Expected property source missing | Incorrect `application`, profile, label, or `search-paths`; file not present in the selected Git version. |
| Value overridden | Multiple sources contain the same key; check property source order and repository order in composite. |
| Configuration differs between two requests | Label is a changing branch, repository was recently updated, or Config Server instances have different backend states. |
| Cannot access repository | Issue with URI, read permissions, credentials, TLS certificates, or network connectivity. |
| Environment lacks expected version metadata | Backend may not provide `version` or `state`; check what the active repository supports. |

## 8. Securing and Operating Repositories Safely

Config Server can return many kinds of sensitive configuration, so the Environment endpoint must be protected like a critical internal API. Enable appropriate authentication and authorization, use TLS in transit, restrict network access to the server, and grant least-privilege read access to Git or backend accounts.

Never commit plaintext passwords, access tokens, private keys, or shared secrets to the configuration repository. Use a secret manager or the deployment platform's secret provisioning mechanism. If the organization uses Spring Cloud Config encryption, protect encryption keys, restrict access to encrypt/decrypt endpoints, and avoid letting secrets appear in logs.

The configuration repository should follow a change workflow similar to application source code: review, validation, approval, and history retention. For critical changes, use fixed tags or commits to trace the deployed configuration set. Updating Git changes the data Config Server can read; it does not automatically ensure every running client has received the new configuration. Clients still require an appropriate configuration reload and refresh workflow.

## 9. Distinguishing Server-Side Environment from Client-Side Environment

Two concepts share the same name but serve two different stages:

| Aspect | Config Server-Side Environment | Spring Boot Client-Side Environment |
|---|---|---|
| Role | Describes the repository retrieval result for one request. | The collection of property sources the application uses at runtime. |
| Data source | Git, filesystem, or composite repository. | Remote configuration along with local files, environment variables, JVM properties, and other sources. |
| Contents | Request metadata and the list of property sources found by the server. | Property sources integrated into the application's configuration context. |
| Scope | A single application/profile/label request. | A specific Spring Boot process. |
| Verification goal | Server finds the right files and returns sources in the right order. | Client selects the right final value after applying its precedence order. |

Therefore, a valid Environment response from the server is a necessary condition, not sufficient by itself to conclude the application is using the right value. The client can still pick up values from higher-precedence sources or apply Spring Cloud Config override policies. When troubleshooting incidents, inspect both the server response and the property sources inside the client application.

## 10. Summary

- `EnvironmentRepository` takes application, profile, and label to retrieve configuration from a backend.
- `Environment` is the standardized result containing metadata such as `name`, `profiles`, `label`, `version`, `state`, and a list of `propertySources`.
- Each `PropertySource` has a source name and a key/value map; source ordering determines precedence when keys overlap.
- Git suits versioned configuration with history; Native reads files from filesystem/classpath; Composite combines multiple repositories in precedence order.
- Application, profile, and label must be defined consistently across client, Config Server, and repository.
- The Environment response traces server-side configuration; client-side Environment must also be inspected to verify the value the application actually uses.
- Protect endpoints, backend credentials, and configuration secrets; govern changes with reviews, versioning, and clear refresh procedures.
