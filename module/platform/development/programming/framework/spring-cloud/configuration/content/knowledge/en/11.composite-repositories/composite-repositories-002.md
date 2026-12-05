# Declaring the Composite Profile and Repository List

## 1. What Problem Does a Composite Repository Solve?

Spring Cloud Config Server typically reads configuration from a single backend, such as a Git repository. When a system needs to combine multiple sources—for example, platform configuration in Git, team-specific configuration in another Git repository, and secrets fetched from Vault—a composite environment repository can be used.

A composite repository calls multiple `EnvironmentRepository` instances, combines the property sources they return, and provides a single `Environment` to the Config Client. The client still sends a single request by application, profile, and label; Config Server uses that same request to fetch data from the member sources.

For example, a platform can organize configuration as:

- A shared repository holding timeouts, logging, and internal library settings.
- An orders team repository holding properties specific to `order-service`.
- A secret backend holding sensitive data that the application is permitted to use.

Instead of forcing every value into one store, a composite repository lets you merge sources into a single configuration result. However, merging sources also increases complexity around precedence order, availability, access permissions, and label compatibility. These factors must be designed before going to production.

## 2. Distinguishing the Server Composite Profile from Client Profiles

The name `composite` is easily confused with an application's `dev`, `test`, or `prod` profiles. These are two concepts on opposite sides:

| Concept | Where Is It Configured? | Purpose |
|---|---|---|
| Config Server profile `composite` | Config Server runtime Environment, usually via `spring.profiles.active` | Activates the composite environment repository and the list of member backends. |
| Config Client profile `dev`, `staging`, `prod` | Client application, usually via `spring.profiles.active` | Selects the configuration set by environment or application run mode. |
| Config Client label | Client request or client configuration | Selects the revision/label supported by the backends. |

For example, Config Server can run with the `composite` profile, while a client requests application `order-service`, profile `prod`, and label `release-2026-11`.

`composite` is not a client environment name and does not replace the `prod` profile. It controls how Config Server merges repository sources. Member backends still receive the request's application/profile/label information to locate matching data.

## 3. Declaring the Composite Profile and Repository List

To enable the composite environment repository, activate the `composite` profile on Config Server and declare the list under `spring.cloud.config.server.composite`.

Example merging two Git repositories:

```yaml
spring:
  application:
    name: config-server
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
            default-label: main
            search-paths:
              - common
          - type: git
            uri: https://git.example.com/teams/orders-config.git
            default-label: main
            search-paths:
              - '{application}'
```

In this example:

- `spring.profiles.active: composite` activates the composite mechanism on the server.
- `spring.cloud.config.server.composite` is the list of sources to merge.
- `type: git` selects the Git environment repository for each entry.
- `uri` identifies the source repository for that entry.
- `default-label` specifies the default label for the corresponding Git repository.
- `search-paths` restricts the directories where the Git backend searches for files.

Each entry has its own configuration according to its backend type. For instance, Git uses `uri`, `default-label`, and `search-paths`; another backend like Vault or CredHub has its own set of connection and authentication properties. Do not copy Git properties to another backend if that backend does not support them.

URI values and credentials should be passed via environment variables or a secret manager. For private repositories, each Git backend requires appropriate credentials and least-privilege read access.

## 4. Processing Flow of a Composite Request

```mermaid
sequenceDiagram
    participant C as Config Client
    participant S as Config Server
    participant R1 as Repository 1: Shared Git
    participant R2 as Repository 2: Orders Git

    C->>S: GET /order-service/prod/release-2026-11
    S->>R1: findOne(application, profile, label)
    R1-->>S: Property sources from shared configuration
    S->>R2: findOne(application, profile, label)
    R2-->>S: Property sources for order-service
    S-->>C: Environment containing merged property sources
```

Each member backend is asked to look up configuration for the same application/profile/label. Config Server then merges the property sources into a response. The client receives a consolidated `Environment`; the client does not need to know which repository each key came from in order to bind properties, though the property source details in the response are useful for inspection and investigation.

If one source is unreachable, the composite result may be incomplete. Behavior on failure is controlled by the `fail-on-composite-error` policy, covered in a later section.

## 5. Repository Order Determines Precedence

The order of entries in the composite list matters. Under Spring Cloud Config's composite rules, a repository declared earlier has higher precedence than a repository declared later when the same key appears in multiple sources.

Example:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/platform/shared-config.git
          - type: git
            uri: https://git.example.com/teams/orders-config.git
```

Suppose both repositories contain the key `platform.http.read-timeout`:

| Source | Value |
|---|---|
| First repository: `shared-config` | `8s` |
| Second repository: `orders-config` | `12s` |

With the order above, the value from the first repository has higher precedence. If you want team-specific configuration to override shared defaults, place the team repository before the shared repository:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/teams/orders-config.git
          - type: git
            uri: https://git.example.com/platform/shared-config.git
```

Do not rely solely on YAML order to guess the final value. Call the endpoint, inspect the returned property source list, and verify the value that the Config Client actually binds. Other Spring Boot client configuration sources such as environment variables, JVM system properties, and command-line arguments can still affect the final value in the client's `Environment`.

## 6. Declaring Different Backend Types

Composite is not limited to Git. You can combine any `EnvironmentRepository` types supported by your Spring Cloud Config version, such as Git, SVN, Vault, or CredHub.

Example configuration skeleton combining Git with Vault:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: ${CONFIG_GIT_URI}
            default-label: main
          - type: vault
            host: ${VAULT_HOST}
            port: ${VAULT_PORT:8200}
            scheme: https
            backend: secret
            profile-separator: '/'
```

This is an illustrative skeleton showing how to place multiple backend types in the list. Vault connection properties, authentication method, mount path, KV version, and secret layout must match your actual Vault setup as well as your Spring Cloud Config version. Do not use the example verbatim without verifying the backend properties for your deployed release train.

One common organization is keeping non-sensitive values in Git and secrets in Vault. When merging two sources, clearly define which keys belong to which source. If the same key appears in both Git and Vault, composite order decides which source takes precedence. Avoid putting a secret in Git solely as a fallback value.

## 7. How Composite Differs from Pattern-Routed Git Repositories

Spring Cloud Config supports multiple Git repositories within a single Git backend via `spring.cloud.config.server.git.repos`. This mechanism is different from a composite repository.

| Criterion | Pattern-based Git `repos` | Composite repository |
|---|---|---|
| Goal | Select the repository matching an application/profile pattern. | Merge results from multiple repositories into one Environment. |
| Scope | Usually routes a request to the matching repository. | Multiple member sources are queried for the same request. |
| Configuration sources | Git repositories managed within the same Git backend. | Can include multiple EnvironmentRepository types. |
| Best fit | Each service or team has its own configuration store. | A client needs shared platform configuration plus additional sources. |
| Primary risk | Pattern selects the wrong repository or no matching repository. | Key conflicts, one source failure breaking the whole request, cross-scope data exposure. |

For example, if `order-service` only needs to read `orders-config` and `payment-service` only needs to read `payments-config`, pattern-based Git routing is usually a better fit. If every client needs shared platform configuration plus another source, composite may fit.

Do not use composite as an authorization mechanism. If every request is merged with a repository containing secrets belonging only to `payment-service`, you must prove that other clients cannot receive that property source. When per-application isolation is required, use repository routing and proper authorization instead of distributing every source to every client.

## 8. Handling Failure of a Member Repository

By default, if a member repository in a composite fails, the entire request may fail. This behavior fits when every source is required to produce a valid configuration.

You can configure:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

When set to `false`, Config Server can ignore errors from a member repository and continue using the remaining sources. Consider carefully before using this:

- If the repository holds default values or non-essential configuration, accepting a partial response can be useful.
- If the repository holds secrets, service endpoints, or mandatory safety limits, ignoring its failure can cause clients to start with incomplete or unsafe configuration.
- Clients may still receive a successful HTTP response even when an important source failed to load; therefore, clear metrics, logs, and alerts for failing repositories are necessary.
- Required keys should be checked on the client using validation, such as `@Validated` with `@ConfigurationProperties`.

In production, choose a policy based on how critical each source is. For configuration vital to safe service operation, fail-fast is usually easier to detect than continuing with partial configuration.

## 9. Labels and Profiles Must Be Compatible Across Sources

The client sends one application, profile, and label for a composite request. Each member backend must handle that request in the way supported by its backend.

With multiple Git repositories, ensure the repositories have branches/tags/commits matching the label the client requests. For example, if the client requests `release-2026-11`, both the shared repository and the team repository need a corresponding label or a clear per-backend label policy. Do not assume a branch existing in one repository also exists in another.

With non-Git backends, the meaning of a label may differ or be handled by a distinct mechanism. Check that backend type's documentation and test the endpoint with realistic application/profile/label combinations. If a backend does not support the same label semantics, design an appropriate version distribution strategy before adding it to a composite.

Client profiles such as `dev` or `prod` are also used to look up data in member backends. Standardize profile names and file/secret structures across sources. If one repository uses `production` while another uses `prod`, the merged result may miss part of the configuration in a way that is hard to notice without inspecting property sources.

## 10. Security and Scope of Merged Data

Composite can expand the scope of data a client receives. If a repository holds configuration intended for only one application but is placed in a shared composite list, other requests can also query that repository with their corresponding application/profile.

Apply the following principles:

- Only include in a composite sources that clients within that scope are permitted to read.
- Separate secret sources per application/team or use an authorization mechanism to prevent clients from reading unauthorized data.
- Provision dedicated credentials with least-privilege read permissions for each backend.
- Protect Config Server with HTTPS, authentication, and authorization; do not treat the application name sent by a client as proof of identity.
- Do not write secret contents from composite responses into logs or traces.
- Monitor errors and latency per repository to detect failing or slow sources.
- Manage encryption keys, tokens, and backend connection details outside the configuration Git repository.

In particular, composite is a property-source combination mechanism, not a security filter. Splitting repositories into multiple list entries does not automatically restrict which client receives which entry.

## 11. Verifying Composite Results

Config Server exposes endpoints of the form:

```text
GET /{application}/{profile}/{label}
```

Example:

```text
GET https://config.example.internal/order-service/prod/release-2026-11
```

The `Environment` response helps confirm that sources were merged. When inspecting, pay attention to:

1. Whether `name`, `profiles`, and `label` match the request.
2. Whether property sources appear from each expected repository.
3. Whether property source order reflects the intended precedence order.
4. Whether an overlapping key resolves to the final value expected by policy.
5. Whether any repository failed or was skipped due to `fail-on-composite-error`.
6. Whether any sensitive data from an out-of-scope source is present for the client.

Next, run the Config Client and inspect the values bound to `@ConfigurationProperties` or `Environment`. The Config Server response shows the remote property sources; the final value on the client is also influenced by Spring Boot's other configuration sources.

Do not expose diagnostic endpoints or configuration responses to unauthorized users. If you need to share investigation output, mask secrets and tokens.

## 12. Common Errors

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Config Server does not activate composite | `composite` profile is not active or composite config was not loaded. | Check runtime profiles and server configuration. |
| Only receives configuration from one source | Malformed composite list, unsupported backend type, or `composite` profile inactive. | Inspect each list entry and startup logs. |
| Value overridden by another repository | List order does not match precedence policy. | Place the higher-precedence source earlier and inspect property sources. |
| Request fails even though one repository works | A member backend failed; by default composite may fail the whole request. | Check URI, credentials, permissions, label, and `fail-on-composite-error`. |
| Part of config is missing yet request succeeds | Repository errors are being ignored or a backend could not find the file/profile. | Check per-backend logs/metrics and required-key validation on the client. |
| Label is valid in one repository but missing in another | Git repositories do not share the same branch/tag/commit. | Synchronize labels or choose a compatible versioning policy across all sources. |
| Client receives out-of-scope secrets | Composite includes a sensitive repository in a shared source list. | Separate sources by application, enforce authorization, and never serve secrets to unauthorized clients. |

When investigating, check in order: the server's runtime profile, list structure, each backend, application/profile/label, property source order, and error policy. Avoid modifying multiple repositories at once before identifying which source caused the issue.

## 13. Hands-on Exercise

### Step 1: Create two Git repositories

Create a `shared-config` repository containing `application.yml` and an `orders-config` repository containing `order-service-prod.yml`. Use the same `main` branch in both repositories.

**Expected outcome:** both sources have independent contents and can be read by Config Server.

### Step 2: Enable the composite profile

Activate `spring.profiles.active: composite`, declare two `type: git` entries under `spring.cloud.config.server.composite`, and configure the URI for each source.

**Expected outcome:** Config Server starts with a composite environment repository.

### Step 3: Inspect property sources

Call the `order-service/prod/main` endpoint, confirm property sources from both repositories, and check a shared key.

**Expected outcome:** understand precedence order and how overlapping key values are selected.

### Step 4: Reverse the repository order

Swap the order of the two composite entries, call the endpoint again, and compare the overlapping key's value.

**Expected outcome:** observe how list order affects precedence.

### Step 5: Test a single-source failure

In a test environment, make one repository unreachable. Observe the default behavior, then try `fail-on-composite-error: false` and identify which property sources remain.

**Expected outcome:** understand the trade-off between fail-fast and partial configuration responses.

### Step 6: Review permissions and labels

Verify that each repository has the label requested by the client, uses read-only credentials, and contains no out-of-scope secrets. Try requesting an application outside the orders group.

**Expected outcome:** verify label compatibility and the permitted scope of merged data.

## 14. Self-Check

1. What problem does a composite environment repository solve?
2. Why is the Config Server `composite` profile different from a client's `prod` profile?
3. How is the `spring.cloud.config.server.composite` list declared?
4. How does repository order affect property source precedence?
5. How does composite differ from pattern-based `spring.cloud.config.server.git.repos`?
6. How does `fail-on-composite-error` affect behavior when a member backend fails?
7. Why is it necessary to check labels across all member Git repositories?
8. Why can composite not be treated as a data authorization mechanism?
9. What should you inspect in the `Environment` response to verify the merge result?

Upon completing this exercise, you can enable the composite profile on Config Server, declare a backend list, control precedence order, and handle failures as well as security scope when multiple configuration sources are merged into a single Environment.

## References

- [Spring Cloud Config – Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html): composite environment repository and combining multiple backends.
- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): configuring Git repositories, labels, search paths, and backend properties.
