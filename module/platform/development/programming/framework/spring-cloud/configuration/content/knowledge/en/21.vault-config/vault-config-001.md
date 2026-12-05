# Distinguishing Direct Spring Cloud Vault from Config Server's Vault Backend

Both Spring Cloud Vault and Spring Cloud Config Server can bring secrets from HashiCorp Vault into the Spring `Environment`, but the two integration approaches have different architectures and trust boundaries. With **direct Spring Cloud Vault**, each Spring Boot application connects to Vault and authenticates using its own identity. With **Config Server's Vault backend**, Config Server connects to Vault, reads secrets on behalf of clients, and distributes property sources through the Config Server API.

This choice determines which applications need access to Vault, where credentials are provisioned, who is responsible for refreshing secrets, how policies are applied per workload, and how failures are handled when Config Server or Vault is unavailable. You should not choose solely based on which configuration has fewer lines of YAML.

## 1. Two Different Architectures

### Direct Spring Cloud Vault

The application includes `spring-cloud-starter-vault-config`, declares `spring.config.import: vault://`, and connects to Vault on its own. Vault authenticates the workload's identity, applies the policy for that application, and returns the secrets. Config Server can still be used for standard configuration from Git, while the secret-fetching flow goes directly from the application to Vault.

```mermaid
flowchart TD
    A[order-service] -->|Config Data import vault://| V[(Vault)]
    B[inventory-service] -->|Config Data import vault://| V
    A -->|configserver:| C[Config Server]
    B -->|configserver:| C
    V --> PA[Policy order-service]
    V --> PB[Policy inventory-service]
```

Each application needs network access to Vault and an appropriate authentication mechanism, such as Kubernetes Auth, AppRole, or cloud IAM. Vault can grant a policy scoped only to the secret paths that the specific application needs to read.

### Config Server's Vault Backend

Config Server has `VaultEnvironmentRepository` and connects to Vault. Config Client only needs to call Config Server to fetch the Environment; the client does not need to connect directly to Vault for this flow.

```mermaid
flowchart TD
    A[order-service] -->|Config Data import configserver:| C[Config Server]
    B[inventory-service] -->|Config Data import configserver:| C
    C -->|Vault identity/token| V[(Vault)]
    V -->|Secret property sources| C
    C -->|Environment response| A
    C -->|Environment response| B
```

In this model, Config Server holds the responsibility for authenticating and reading secrets from Vault. Clients trust Config Server as a configuration distribution source. Vault read permissions are centralized on the server, so you must carefully control which applications are allowed to request which configurations.

## 2. Quick Comparison

| Criterion | Direct Spring Cloud Vault | Config Server's Vault Backend |
|---|---|---|
| Component connecting to Vault | Each application | Config Server |
| Main dependency | `spring-cloud-starter-vault-config` | `spring-cloud-config-server` with Vault backend |
| Source declaration | `spring.config.import: vault://` | Client uses `configserver:`; server configures `spring.cloud.config.server.vault.*` |
| Vault identity | Each workload has its own identity/policy | Config Server's identity or a token forwarded per request |
| Network | Each application needs connectivity to Vault | Config Server needs connectivity to Vault; clients only need Config Server |
| Permission boundary | Can grant very granular policies per application | Requires permission controls at Config Server and scoping the server token |
| Secret backend | KV and other backends supported by Spring Cloud Vault when adding modules | Vault Environment Repository mainly provides property sources from KV |
| Lease/dynamic secret | Has lifecycle integration for supported secret backends; credential lifecycle must be handled in the application | Should not be assumed to have the same lifecycle/rotation behavior as direct Spring Cloud Vault |
| Profile | Used to select context paths in Vault | Used to select the corresponding Vault paths |
| Label | Not a Git label; uses Vault context/path and Vault versioning | Does not use labels by default; can enable `enable-label` to include the label in the path |
| Centralization point | Vault policies and auth are distributed per workload | Config Server becomes an intermediary and a high-value target requiring strong protection |

## 3. Direct Spring Cloud Vault with the Config Data API

With Spring Boot Config Data, the application declares Vault as an imported configuration source. The commonly used dependency is:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-vault-config</artifactId>
</dependency>
```

Example `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: order-service
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        default-context: application
```

In this example, the application is named `order-service`, uses Kubernetes Auth with the corresponding role, and reads KV v2 from the `secret` mount. The login token is generated from the Kubernetes identity according to the Vault configuration; there is no need to place a root token in the configuration file.

`spring.config.import: vault://` is the default location. A contextual location can be used to specify an explicit path:

```yaml
spring:
  config:
    import: "vault:///team/commerce/order-service"
```

A contextual location is mounted as a separate property source. You can combine multiple locations or combine Vault with Config Server, provided that property source ordering and the handling rules when a source is unavailable are clearly designed.

### KV Paths and Profiles

With the default configuration, Spring Cloud Vault uses the application name and profiles to compute context paths. For a KV mount named `secret`, the paths typically look like:

```text
secret/order-service
secret/order-service/production
secret/application
secret/application/production
```

Profile-specific paths can override values from common paths according to Spring Cloud Vault's property source order. The default context name, application name, profiles, and profile separator can be configured via `spring.cloud.vault.kv.*`.

Example KV secrets:

```bash
vault kv put secret/application platform.region=ap-southeast-1
vault kv put secret/order-service checkout.timeout=2s
vault kv put secret/order-service/production checkout.timeout=5s
```

These are example CLI commands; Vault policies must restrict each application to only the paths it is allowed to access. Do not grant read access to all of `secret/*` just to make application startup convenient.

### KV v1 and KV v2

Spring Cloud Vault currently supports KV v1 and KV v2. The `spring.cloud.vault.kv.backend-version` property specifies the mount version. The Config Data API can automatically construct the request path matching the configured backend API.

KV v2 provides versioning for secret data and uses a different API path than KV v1; the KV v2 API inserts a `data/` segment after the mount path. Do not manually prepend `data/` to the context path when the library already handles the backend version. Verify the actual mount and declare the correct `backend-version`.

## 4. Vault Backend in Spring Cloud Config Server

In this model, Config Server uses Vault as an `EnvironmentRepository`. You can enable the Vault backend using the `vault` profile or declare Vault inside a composite repository depending on the architecture.

Example dependency on the Config Server side:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>
```

For authentication mechanisms beyond a simple token or `X-Config-Token`, Config Server needs Spring Vault Core to delegate authentication to Spring Vault:

```xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
```

Example Config Server configuration using a token provided by the deployment environment:

```yaml
spring:
  profiles:
    active: vault
  cloud:
    config:
      server:
        vault:
          host: vault.internal
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          profile-separator: ','
          kv-version: 2
          authentication: TOKEN
          token: ${VAULT_TOKEN}
          skip-ssl-validation: false
```

Config Server has defaults such as host `127.0.0.1`, port `8200`, scheme `http`, backend `secret`, default key `application`, `kv-version` as `1`, and labels disabled by default. In production, explicitly declare the host, HTTPS, backend, and KV version instead of relying on defaults.

The token must be supplied from a secret manager or secure environment injection. Do not commit `VAULT_TOKEN`, do not use a root token, and do not write the token to logs. If using AppRole, Kubernetes Auth, or another method, configure `spring.cloud.config.server.vault.authentication` along with the corresponding Spring Vault properties and add Spring Vault Core as required by your version.

## 5. Config Client Calling Config Server When Vault Is the Backend

Config Client does not need `spring-cloud-starter-vault-config` if it only fetches secrets through Config Server's Vault backend. The client uses Config Client as usual:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
```

Example client-side `application.yml`:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: production
  config:
    import: "configserver:https://config.internal"
```

The client queries Config Server by application, profile, and label. For example:

```text
GET /order-service/production
```

Config Server uses those details to locate the Vault contexts and return property sources in the Environment response. The client does not need to know the server's mount path, KV version, or Vault token.

### Token Passed from the Client via `X-Config-Token`

Config Server's Vault backend supports clients sending a Vault token via the `X-Config-Token` header. Config Server uses that token to read from Vault for that specific request. This approach allows each client to use its own token/policy, but the token must pass through Config Server.

If you use this approach, ensure that:

- Clients only send tokens with least-privilege policies for the exact required paths.
- TLS is enabled from the client to Config Server.
- Reverse proxies, tracing, access logs, and APM do not record the `X-Config-Token` header.
- Config Server does not store or leak the token into logs, events, or responses.
- Tokens have an appropriate TTL and revocation mechanism.

Do not use a single broad-permission Vault token for all clients. In many organizations, a more operationally manageable approach is for Config Server to authenticate using its own workload identity, while restricting read permissions and controlling which applications are allowed to access Config Server.

## 6. Vault Paths, Default Context, and Precedence Order

Config Server's Vault backend can provide multiple property sources by application and profile. For example, with backend `secret` and a comma as the profile separator:

```text
secret/order-service,production
secret/order-service
secret/application,production
secret/application
```

Specific paths are constructed from the application name, profile, default key, and profile separator. Sources specific to an application/profile have higher precedence than shared sources. For example, `secret/order-service,production` can override the same key in `secret/application`.

For direct Spring Cloud Vault, the default context path conventions are typically `secret/{application}` and `secret/{application}/{profile}`, along with the default context. Even though both models support application/profile, do not assume the path conventions are identical: direct integration uses `spring.cloud.vault.kv.*` properties, whereas the Config Server backend uses `spring.cloud.config.server.vault.*` and its own `profile-separator`.

Name paths consistently and avoid repeating the same key across multiple contexts unless necessary. If multiple sources define the same key, document which source is authoritative and verify the property source order through the Environment response.

## 7. Labels Do Not Have the Same Meaning in Both Models

With a Git backend, a label is usually a branch, tag, or commit. Vault is not a Git repository, so a label does not naturally correspond to a Git reference.

For Config Server's Vault backend:

- `enable-label` defaults to `false`; when disabled, the Vault backend does not use the label to look up secrets.
- You can set `enable-label: true` to turn the label into a segment in the Vault path.
- If labels are enabled, you must store all application, profile, and label segments for each context.
- `default-label` defaults to `main` when labels are enabled and no other value is declared.

For example, when labels are enabled, paths can follow the convention:

```text
secret/order-service,production,release-2026-11
secret/order-service,default,release-2026-11
secret/application,production,release-2026-11
secret/application,default,release-2026-11
```

This is a mapping of a label into a path, not a Git checkout. Vault KV v2 has its own version history for secret data; KV v2 versions and Config Server labels are two distinct concepts. You need to clearly decide on release, rollback, and path-storage conventions if you want to use labels.

With direct Spring Cloud Vault, applications typically select a context path and profile; there is no Git label in `vault://`. If version pinning is needed, you must design it based on Vault KV's versioning feature or a specific path/version convention.

## 8. KV v1/v2 Have Different Defaults

A common source of errors when switching between the two models is that the default KV versions differ:

| Integration | Property | Current Documented Default |
|---|---|---|
| Direct Spring Cloud Vault | `spring.cloud.vault.kv.backend-version` | `2` |
| Config Server Vault backend | `spring.cloud.config.server.vault.kv-version` | `1` |

Therefore, the same `secret` mount might work with direct Spring Cloud Vault while Config Server calls the wrong API if `kv-version: 2` is not declared. Always verify the mount in Vault before configuring.

KV v1 stores key-value pairs without KV v2's version history mechanism. KV v2 supports versioning, soft deletes, and metadata; its API path requires the `data/` segment for reading/writing secrets. The client library handles the API details when `backend-version`/`kv-version` is set properly.

## 9. Dynamic Secrets and Lease Lifecycle

Vault does not only store static secrets in KV. Vault also provides secrets engines that generate dynamic credentials, such as database usernames/passwords with a TTL and lease.

Direct Spring Cloud Vault integrates additional backends when the corresponding modules are installed, such as `spring-cloud-vault-config-databases`. Spring Cloud Vault manages the lease lifecycle for supported secrets: renewing leases before expiration and handling revocation on application shutdown according to configuration. However, obtaining new credentials does not automatically mean every connection pool replaces the credentials currently in use. You must design how the DataSource/client is updated, test lease expiration boundaries, and establish safe restart/rotation strategies.

Example of enabling the database backend for an application:

```yaml
spring:
  cloud:
    vault:
      database:
        enabled: true
        role: order-service-readonly
        backend: database
        username-property: spring.datasource.username
        password-property: spring.datasource.password
```

With this setup, Vault can generate credentials for the role and Spring Cloud Vault populates the username/password into the configured property names. You must add the corresponding database backend dependency and grant policies for the right role/path.

Config Server's Vault backend is primarily used as an `EnvironmentRepository` to read KV property sources. You should not assume it provides the same beans, lease renewal, secret rotation lifecycle, and DataSource integration as direct Spring Cloud Vault. If the requirement is dynamic database credentials per workload, direct integration is usually more appropriate; if you still want to route through Config Server, verify the exact capabilities and design any missing lifecycle handling yourself.

## 10. Composite Git + Vault

The two models are not mutually exclusive at the system level. Config Server can combine Git with Vault: Git holds non-sensitive configuration, and Vault holds secrets. Config Client still calls a single Config Server endpoint.

Conceptual example:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.internal/platform/config-repo.git
          - type: vault
            host: vault.internal
            port: 8200
            scheme: https
            backend: secret
            default-key: application
            kv-version: 2
            authentication: TOKEN
            token: ${VAULT_TOKEN}
```

This is a guiding example; the composite structure and property source ordering must match the Spring Cloud Config version in use. If both Git and Vault define the same key, the higher-precedence source according to the composite order determines the value. Avoid duplicating secrets in both Git and Vault.

With composite repositories, `full-key-path` may need to be enabled for the Vault backend when multiple Vault repositories share the same key name to avoid property source name collisions. Inspect the actual response and source order.

The composite model turns Config Server into an intermediary for both Git and Vault. Consequently, access controls on Config Server must be strict enough so that clients cannot request secrets outside their scope.

## 11. Security by Architecture

### When Applications Connect Directly to Vault

- Each workload has its own identity, such as its own Kubernetes ServiceAccount/role or its own AppRole.
- Policies only allow reading the paths for that specific application and environment.
- Never grant a root token or a `read` policy for the entire mount.
- Use TLS and verify Vault certificates.
- Prefer short-lived workload identities over long-lived static tokens.
- Monitor Vault audit logs by entity, role, and path.
- Do not log secrets or expose them via Actuator `env`/`configprops`.

The advantage is that Vault can clearly distinguish which workload reads which secret. In return, each application must be provisioned with permissions, network access, and authentication configuration to Vault.

### When Config Server Connects to Vault

- Use a dedicated identity for Config Server with the narrowest possible policy.
- Protect Config Server with TLS, authentication, and authorization by application/profile.
- Do not let clients arbitrarily request another application name to read another service's secrets.
- If using `X-Config-Token`, protect the header like a credential and do not log it.
- Never use a root token or a token with read permissions over the entire Vault mount.
- Separate Config Servers or backends by trust boundary if application groups have different privilege levels.
- Audit both client requests to Config Server and Config Server requests to Vault.

The risk of the centralized model is that Config Server may have read access to more secrets than any single application. If endpoints do not restrict clients by application/profile, a client could attempt to request configuration belonging to another application. The application name in the URL is not an authorization mechanism.

## 12. Availability and Failure Handling

| Scenario | Direct Vault | Config Server Vault Backend |
|---|---|---|
| Vault unavailable at startup | Each client is affected if Vault is a mandatory import; optional/fail-fast policy determines startup | Config Server fails to retrieve Vault property sources; clients receive errors from Config Server depending on fail-fast and backend behavior |
| One application loses permissions | Only that application is affected if identities/policies are isolated | May affect requests for that application; if the server uses a shared identity, authorization is needed at the Config Server layer |
| Vault credentials expire | Spring Cloud Vault manages tokens/leases according to supported configuration | Config Server must manage tokens/identities and renew/re-authenticate according to the configured method |
| Config Server unavailable | Direct Vault flow can still operate if the client does not depend on Config Server for secrets | Clients cannot retrieve secrets through Config Server |
| Dynamic secrets needed | Has backend integration and lease lifecycle on the client | Backend capabilities must be verified; does not have the same lifecycle by default |
| Multiple replicas | Each workload requires corresponding identity and network access | All Config Server replicas require consistent auth, policy, and Vault connectivity configuration |

You should define an explicit startup policy. Mandatory secrets should not be marked optional if the application cannot operate safely without them. For optional secrets, a fallback must be designed and tested before serving traffic.

## 13. When to Choose Which Model?

Choose **direct Spring Cloud Vault** when:

- Per-workload policies and identities are required.
- Applications need multiple Vault secret engines, dynamic credentials, or lease lifecycles.
- Network and infrastructure allow each application to connect to Vault.
- You want to reduce centralized privilege scope at Config Server.
- The platform team can manage auth/policies for each application.

Choose **Config Server's Vault backend** when:

- The organization wants clients to communicate only with Config Server.
- Strict authorization controls by application/profile are already in place at Config Server.
- You want to combine Git and Vault configuration through a single Environment API.
- Config Server's identity and the scope of secrets it can read can be securely managed.
- Secrets are mainly KV property sources and do not require complex client-side lease lifecycles.

Choose a **hybrid model** when:

- General configuration lives in Git/Config Server.
- Static secrets or centrally controlled secret groups go through the Vault backend.
- Specific workloads that need dynamic credentials or independent lease rotation use direct Spring Cloud Vault.

Do not use both mechanisms to write the same key without defining precedence order. For example, if Config Server returns `spring.datasource.password` from Vault and direct Vault also writes the same key, the final value depends on the property source import order and may vary by profile. Choose a single authoritative source for each secret.

## 14. Implementation Checklist

- [ ] Determined whether applications connect directly to Vault or only through Config Server.
- [ ] Selected the right dependency for the role: `spring-cloud-starter-vault-config` or Config Server Vault backend.
- [ ] Identified the KV mount and version; explicitly declared v1/v2.
- [ ] Defined the path convention for application, default context, and profile.
- [ ] Determined whether labels are used in Config Server's Vault backend.
- [ ] Created least-privilege identities/roles and policies for each workload or Config Server.
- [ ] Enabled TLS and certificate verification; did not enable skip SSL validation in production.
- [ ] Stored no tokens, AppRole secrets, or root credentials in Git.
- [ ] If using `X-Config-Token`, protected the header from logs/tracing/proxies.
- [ ] Config Server authorization prevents clients from reading secrets of other applications.
- [ ] Tested fallback, fail-fast, Vault unavailable, and token/lease expiry scenarios.
- [ ] If using dynamic secrets, designed how connection pools/clients update when credentials change.
- [ ] Verified property source order and avoided duplicate keys between Git/Vault.
- [ ] Verified audit logging and credential revocation capabilities.

## 15. Learning Objectives

After this lesson, learners should be able to:

- Explain the architectural differences between direct Spring Cloud Vault and Config Server's Vault backend.
- Configure `spring.config.import: vault://` and determine application/profile context paths.
- Configure Config Server's Vault backend using `spring.cloud.config.server.vault.*`.
- Distinguish where Vault authentication occurs and where credentials are held in each model.
- Explain KV v1/v2 and why the default versions differ between the two integrations.
- Distinguish Git labels from labels mapped to Vault paths and KV v2 version history.
- Analyze the benefits of per-workload policies versus a centralized identity on Config Server.
- Identify dynamic secret/lease lifecycle requirements and the limitations of each model.
- Choose direct, Config Server backend, or composite based on security and operational boundaries.

**Self-check:** `order-service` needs dynamic database credentials with its own role, while ten other services only need static KV secrets. Propose an architecture for the two groups, describing where Vault authentication happens, which policies/paths should be restricted, dependencies, and how to handle leases/connection pools. If you use Config Server's Vault backend for all eleven services, what risks arise when Config Server uses a single token with permission to read all secrets?

## References

- [Spring Cloud Vault — Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Secret Backends](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Cloud Vault — Quick Start and Authentication](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
- [Spring Cloud Config — Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [Spring Cloud Vault — Lease Lifecycle Management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
