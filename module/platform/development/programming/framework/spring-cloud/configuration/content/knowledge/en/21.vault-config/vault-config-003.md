# KV v1, KV v2, and Context Mapping by Application and Profile

Spring Cloud Config Server can retrieve configuration from HashiCorp Vault via the Vault Key/Value (KV) secrets engine. Instead of storing all values in Git, operations teams can place secrets by application and profile inside Vault. Config Server uses the request's application name, profile, and label to look up the right contexts, then aggregates the values into an Environment for the Config Client.

Vault KV has two common versions. KV v1 stores a single current value at each path and does not maintain version history. KV v2 stores secret versions, supports metadata, soft delete, and write controls such as Check-And-Set. Spring Cloud Config needs to know whether a mount uses KV v1 or KV v2 in order to call the right API. `kv-version` selects the engine version; Config Server's label can select a secret version in KV v2. These two concepts serve different roles.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the data model and API paths of Vault KV v1 versus KV v2.
- Configure the Vault backend in Spring Cloud Config Server.
- Map application name, profile, default key, and profile separator to secret paths.
- Understand how Config Server combines application-specific configuration with shared configuration.
- Use labels to select secret versions when supported by the backend.
- Grant Vault read permissions by path and Config Server workload identity.
- Inspect the Environment response and troubleshoot errors when contexts or profiles do not match.

## 1. What Is Vault KV?

The KV (Key/Value) secrets engine stores a set of key-value pairs at a path. For example, the context of `catalog-service` might contain:

```yaml
spring:
  datasource:
    username: catalog_app
    password: ${vault-managed-value}
catalog:
  search:
    timeout: 2s
```

In Vault, values are typically written as JSON key/value pairs. CLI example:

```bash
vault kv put secret/catalog-service,prod \
  spring.datasource.username=catalog_app \
  catalog.search.timeout=2s
```

`secret` is the mount path of the KV engine. `catalog-service,prod` is the context path following the default profile separator convention in the example. Vault does not require the mount name to be `secret`; the engine can be mounted under another name.

Vault KV stores static data. It is suitable for application passwords, API keys, and sensitive configuration managed by operations teams. If you need short-lived credentials with leases and automatic revocation, evaluate dynamic secrets engines such as Database or PKI; KV does not automatically issue leases per value.

## 2. Differences Between KV v1 and KV v2

KV v1 and KV v2 have different storage models and APIs:

| Feature | KV v1 | KV v2 |
|---|---|---|
| Version history | No built-in version history | Maintains a version for each secret write. |
| Data API path | `/v1/{mount}/{path}` | `/v1/{mount}/data/{path}` |
| Metadata API | No version metadata like KV v2 | `/v1/{mount}/metadata/{path}` |
| Data deletion | Deletes the value at the path | Supports per-version soft delete, undelete, and destroy. |
| Check-And-Set | No built-in CAS | Can require CAS to prevent accidental overwrites. |
| Retention | No version retention | Supports `max_versions` and version deletion policies. |

KV v2 inserts a `data` layer in the API path and stores version metadata separately. However, when using the Vault CLI, operators still work with logical paths such as `secret/catalog-service,prod`; the CLI automatically calls the appropriate `data` API. Spring Cloud Config also handles API differences based on the `kv-version` setting.

### Illustrative API Paths

With mount `secret` and context `catalog-service,prod`:

```text
KV v1: GET /v1/secret/catalog-service,prod
KV v2: GET /v1/secret/data/catalog-service,prod
```

When configuring Config Server, set `backend: secret` and `kv-version: 2`. Do not manually add `/data` to `backend`; that is an API path segment handled automatically by the Vault client based on the engine version.

## 3. Configuring the Vault Backend in Config Server

Spring Cloud Config Server includes a Vault Environment Repository. Example configuration for a Vault KV v2 mount:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.internal.example
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          profile-separator: ','
          kv-version: 2
          authentication: TOKEN
          token: ${CONFIG_SERVER_VAULT_TOKEN}
```

Key properties:

| Property | Role |
|---|---|
| `host`, `port`, `scheme` | Vault API address and connection protocol. Production should use HTTPS. |
| `backend` | Mount name of the KV engine, e.g., `secret`. |
| `default-key` | Shared context name when there is no application-specific value; defaults to `application`. |
| `profile-separator` | Character joining the application name and profile in the path; defaults to a comma. |
| `kv-version` | KV engine version, `1` or `2`. |
| `authentication` | Authentication mechanism between Config Server and Vault. |
| `token` | Vault token if using the TOKEN method. |

`CONFIG_SERVER_VAULT_TOKEN` must be supplied from a secret manager or workload platform. Do not put real tokens in Git, Dockerfiles, container images, or committed configuration files. Property names and available authentication methods may vary by release train; verify against your Spring Cloud Config version before deploying.

## 4. Mapping Application Name and Profile to Context Paths

A Config Client typically declares its application name via `spring.application.name`. For example:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:https://config.internal.example"
```

When the client requests configuration for the `prod` profile, Config Server uses the application name and profile to look up the corresponding contexts in Vault. With `backend: secret`, `default-key: application`, and `profile-separator: ','`, the logical paths typically take the form:

```text
secret/catalog-service,prod
secret/catalog-service
secret/application,prod
secret/application
```

Meaning:

- `secret/catalog-service,prod`: configuration specific to `catalog-service` for the `prod` profile.
- `secret/catalog-service`: default configuration specific to the application.
- `secret/application,prod`: shared configuration for the `prod` profile.
- `secret/application`: default shared configuration.

These paths illustrate the Vault backend's mapping convention. Config Server can create multiple `PropertySource` instances from the discovered contexts. When the same key appears in multiple contexts, inspect the order of `propertySources` in the Environment response of your running version to confirm which value has the highest precedence.

## 5. default-key and Shared Configuration

`default-key` specifies the shared context name instead of the application name. The default value is usually `application`. If you set:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          default-key: platform
```

then the shared context will use `platform`, for example:

```text
secret/platform
secret/platform,prod
```

This allows the platform team to maintain shared defaults without duplicating them across every application. Only change `default-key` after aligning path conventions with the Vault administration team and clients.

A common layout:

| Context | Appropriate content |
|---|---|
| `secret/application` | Default configuration shared across all applications. |
| `secret/application,prod` | Shared values for applications in production. |
| `secret/catalog-service` | Default configuration specific to Catalog. |
| `secret/catalog-service,prod` | Configuration specific to Catalog in production. |

Do not put every secret into the shared context if not all workloads need them. Shared configuration should hold genuinely shared values; application-specific secrets should reside in dedicated paths so policies can restrict read access.

## 6. profile-separator and Naming Conventions

`profile-separator` defines the character joining the application name and the profile. The default is a comma. For example:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          profile-separator: '-'
```

With a hyphen separator, Catalog's production context can be mapped to:

```text
secret/catalog-service-prod
secret/application-prod
```

The separator must be consistent between Config Server and the path conventions in Vault. If you change the separator after data already exists, Config Server will look up paths using the new rule; old secrets may no longer be found.

Avoid application or profile names containing characters that make paths hard to read, ambiguous, or incompatible with policies. Use short, stable, lowercase names and keep the same convention across `spring.application.name`, deployment profiles, Vault paths, and policies.

## 7. Multiple Profiles and Precedence

An application can run with multiple profiles, such as `prod,observability`. Config Client sends the list of profiles to Config Server. The Vault backend uses the application and profiles to locate the corresponding contexts; how profiles are joined depends on `profile-separator` and the backend version.

Do not assume a single context will represent all profiles. Inspect the actual paths queried and `profiles`/`propertySources` in the Environment response. If a key is defined in both a shared context and a specific context, the final result depends on the order of repository sources returned by Config Server.

Illustrative example values:

| Context | `catalog.search.timeout` |
|---|---|
| `secret/application` | `5s` |
| `secret/application,prod` | `4s` |
| `secret/catalog-service` | `3s` |
| `secret/catalog-service,prod` | `2s` |

The desired behavior is usually for the application/profile-specific value (`2s`) to override the shared default (`5s`). Confirm the actual source order via the Environment API rather than relying solely on the row order in an illustrative table. When a sensitive key appears in multiple places, remove unnecessary duplicates to reduce confusion and override risks.

## 8. KV v1: Storing a Single Current Value per Path

KV v1 is suited for simple systems that need to read secrets by path and do not require version history from Vault. Example writing a secret:

```bash
vault secrets enable -path=secret kv

vault kv put secret/catalog-service,prod \
  spring.datasource.username=catalog_app \
  spring.datasource.password='replace-with-secret-from-secure-input'
```

In KV v1, each path stores a single current key/value map. When updating a path, the data written at that path replaces its content according to write semantics; if existing keys need to be preserved, read and resend the full map to retain.

KV v1 provides no built-in version history. If a password is overwritten by mistake or a key is deleted, recovery depends on backups or an external versioning system. Separate backup, audit, and restore-testing processes are required.

## 9. KV v2: Versions, Metadata, and CAS

KV v2 is suited when secret history, version-based rollback, and write controls are needed. Enable the engine:

```bash
vault secrets enable -path=secret kv-v2
```

Write a new version:

```bash
vault kv put secret/catalog-service,prod \
  spring.datasource.username=catalog_app \
  spring.datasource.password='replace-with-secret-from-secure-input'
```

Each write creates a new version. You can inspect metadata/versions with the appropriate Vault CLI command, for example:

```bash
vault kv metadata get secret/catalog-service,prod
```

KV v2 supports Check-And-Set (CAS) to prevent a writer from overwriting data if the current version is no longer the version the writer expects. For example:

```bash
vault kv put -cas=3 secret/catalog-service,prod \
  spring.datasource.username=catalog_app
```

CAS helps detect concurrent updates, but the writer must still send the full data to retain according to write command semantics. Do not treat CAS as an authorization mechanism; policies still govern who can read, create, update, delete, or destroy.

KV v2 can soft-delete a version, undelete a soft-deleted version, or permanently destroy a version. The `vault kv delete` command normally soft-deletes the latest version; `vault kv destroy` removes the contents of the specified version. Deleting the metadata path can remove the entire version history, so it requires very tight permissions.

## 10. Labels and KV v2 Versions

The Config Server REST endpoint has the form:

```text
/{application}/{profile}[/{label}]
```

With Vault KV v2, a label can be used to select a secret version instead of always reading the latest version. Example request:

```bash
curl https://config.internal.example/catalog-service/prod/3
```

In the example, label `3` indicates the secret version to read as supported by the Vault backend. You must use a label matching versions that exist across the paths the request accesses. Do not confuse a Vault KV v2 label with a Git branch or tag; they are different concepts.

KV v1 has no built-in version history, so it cannot provide version semantics like KV v2. If an application needs configuration rollback by label, use KV v2 or a well-designed external versioning mechanism.

In production, record the application, profile, label, and Vault version released. When a rollback is needed, point requests back to a verified version or publish a new secret version containing the restored data, depending on policy and backend capabilities.

## 11. Configuring Config Server with KV v1 and KV v2

Only the KV version in the `kv-version` property differs; connection properties and context mapping follow the same convention.

KV v1:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.internal.example
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          profile-separator: ','
          kv-version: 1
          authentication: TOKEN
          token: ${CONFIG_SERVER_VAULT_TOKEN}
```

KV v2:

```yaml
spring:
  cloud:
    config:
      server:
        vault:
          host: vault.internal.example
          port: 8200
          scheme: https
          backend: secret
          default-key: application
          profile-separator: ','
          kv-version: 2
          authentication: TOKEN
          token: ${CONFIG_SERVER_VAULT_TOKEN}
```

Do not set `kv-version: 2` if the actual mount runs KV v1. When mismatched, Config Server calls the wrong API path and may receive a 404 or response format error. Confirm the engine type at the mount path before enabling the backend.

## 12. Authenticating Config Server to Vault

Config Server is the workload accessing Vault. The token or credentials used for Vault must belong to Config Server, not the Config Client. Clients only call Config Server; Config Server reads secrets according to its granted policy.

Commonly used authentication methods depending on version and environment:

| Method | Use Case | Notes |
|---|---|---|
| Token | Small environments or integrations with a pre-issued token | Token needs a TTL, narrow policy, and rotation. |
| AppRole | Server workloads authenticating with Role ID/Secret ID | Secret ID must be provisioned securely, with optional time/usage limits. |
| Kubernetes auth | Config Server running inside Kubernetes | Uses the service account identity and matching Vault role/policy. |
| Cloud IAM auth | Workloads running on clouds with a Vault-supported identity provider | Prefer workload identity over static keys when available. |

Do not copy tokens to Config Clients, do not store tokens in Git, and do not use a root token for applications. Provision a separate identity for each Config Server environment so permissions can be revoked independently.

## 13. Vault Policies by Application and Profile

Policies must allow Config Server to read only the required paths. Illustrative example for a KV v1 mount `secret`:

```hcl
path "secret/catalog-service*" {
  capabilities = ["read"]
}

path "secret/application*" {
  capabilities = ["read"]
}
```

With KV v2, the API data path includes the `data` segment:

```hcl
path "secret/data/catalog-service*" {
  capabilities = ["read"]
}

path "secret/data/application*" {
  capabilities = ["read"]
}
```

This is an illustrative policy for a Config Server that needs to read Catalog configuration and the shared context. In real environments, narrow wildcards to actual paths and profiles. If the backend or feature in use needs access to the metadata endpoint, grant minimal metadata permissions per the corresponding Vault documentation; do not grant `list`, `create`, `update`, `delete`, or `sudo` if the workload only needs read access.

Note: Vault policies evaluate API paths, not the logical paths shown in CLI commands. With KV v2, reading data requires permissions on `secret/data/...`; metadata permissions use a different path. Test policies using Config Server's token before deploying.

## 14. TLS, Namespaces, and Environment Isolation

Config Server's connection to Vault must be protected with TLS. Config Server must verify Vault's certificate and hostname; do not disable SSL validation in production to work around CA errors.

If using Vault Enterprise, a namespace can be configured so requests target the proper tenant/namespace. Namespaces do not replace policies; workloads still need policies to read paths within that namespace.

Separating mounts or namespaces by environment helps reduce the blast radius:

```text
secret-dev/...
secret-test/...
secret-prod/...
```

Or use separate namespaces and policies for dev, test, and production. Do not reuse the same token with read access across all environments for every Config Server instance. If a test application is compromised, its identity must not be able to read production secrets.

## 15. Inspecting the Environment Response and Mapped Paths

After configuring the Vault backend, call Config Server's Environment endpoint:

```bash
curl -H "Accept: application/json" \
  https://config.internal.example/catalog-service/prod
```

Check the `name`, `profiles`, `label`, `version`, and `propertySources` fields. Each `propertySource.name` helps identify the context or path that contributed data; `source` contains the returned keys.

Verification steps:

1. Confirm `spring.application.name` matches the application path in Vault.
2. Confirm active profiles and the profile separator.
3. Confirm `backend` points to the right mount path and `kv-version` matches the engine.
4. Check that Config Server has read permissions on the application-specific and default-key paths.
5. Check the label/version if the request specifies a label.
6. Read the order of `propertySources` and confirm duplicate keys take the expected precedence.
7. Check whether the Config Client has any local source overriding values from Config Server.

Do not dump the entire `source` into logs because the response may contain passwords, tokens, or internal endpoints. When troubleshooting, log only path names, profiles, labels, versions, and the specific key names under investigation; mask sensitive values.

## 16. Common Errors When Mapping Vault Contexts

| Symptom | Possible Cause | Resolution |
|---|---|---|
| 404 or secret not found | Wrong backend mount, application, profile, or separator | Compare logical paths in Vault with the request's application/profile. |
| API path error when using KV v2 | `kv-version` does not match mount or `/data` was added to backend | Set backend to the mount path and `kv-version: 2`. |
| 403 permission denied | Token lacks read permission on the API path | Check `secret/data/...` policy for KV v2 or `secret/...` for KV v1. |
| Shared config present but app-specific config missing | Wrong application name or app-specific path not created | Check `spring.application.name` and the `catalog-service,...` context. |
| Value from another profile wins | Separator, active profiles, or PropertySource order not as expected | Check profiles and `propertySources` in the response. |
| Label cannot be read | KV v1 has no versions or KV v2 version does not exist | Confirm engine version and secret version at the path. |
| Config Server cannot authenticate | Expired token, wrong AppRole/Kubernetes role, or mismatched namespace | Check auth method, identity, and Vault audit logs. |
| TLS handshake error | Invalid CA/hostname/certificate | Configure proper trust; do not disable certificate validation. |

Check in order: TLS connection → Vault authentication → policy → mount/engine version → application/profile path → label/version → property source precedence. This sequence separates connectivity issues from context-mapping issues.

## 17. Managing the Secret Lifecycle and Rollbacks

With KV v2, version history supports inspecting and restoring earlier values. However, rolling back a secret does not automatically guarantee a safe application rollback. An older password may already have been revoked in the database; an older token may have expired or been revoked.

A release workflow should include:

1. Review secret changes and identify affected application/profile paths.
2. Write the new version in Vault and retain appropriate metadata.
3. Verify Config Server reads the new version via an Environment request.
4. Trigger client refreshes following the planned rollout/canary schedule.
5. Monitor health, database/API connectivity, and authentication errors.
6. If rollback is necessary, verify the previous secret version is still valid on target systems before re-selecting it.
7. Record the version, changer, and deployment timestamp without logging plaintext.

Set `max_versions` and retention appropriately to keep enough history without retaining sensitive data longer than policy allows. Restrict `destroy` and metadata deletion permissions because these operations are difficult or impossible to recover from.

## 18. Key Takeaways

- Vault KV v1 stores a single current value at a path; KV v2 provides version history, metadata, soft delete, and CAS.
- With KV v2, the API data path contains a `/data/` segment; Config Server configuration still uses the mount path in `backend` and sets `kv-version: 2`.
- Config Server maps application, profile, `default-key`, and `profile-separator` to Vault context paths.
- `default-key` is usually `application`, used for shared configuration; application-specific paths hold service-specific configuration.
- Labels can select secret versions with KV v2; do not confuse these labels with Git branches/tags.
- Config Server is the workload authenticating to Vault; Config Clients do not need to hold Vault tokens.
- Policies must grant read permissions on the exact API paths: KV v1 and KV v2 have different paths.
- Verify actual `propertySources`, versions, and paths before refreshing clients.
- Protect Vault with TLS, workload identities, least-privilege policies, auditing, and rotation/rollback procedures.

When organizing Vault contexts by application and profile, a single Config Server can distribute both service-specific and shared configuration without forcing applications to know Vault's internal structure. Choosing the right KV version, separator, policies, and labels makes secret retrieval predictable, auditable, and rollback-capable per release.

## References

- [Spring Cloud Config – Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [HashiCorp Vault – KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault – KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault – Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
