# Combining Git for Regular Config with a Secret Store

In a Spring Cloud Config system, regular operational configuration and secret information have different lifecycles. Values such as timeouts, retries, feature flags, or service addresses usually need to be reviewed alongside source code and can be managed in Git. Database passwords, API tokens, private keys, and credentials need to be stored in a secret management system with access control, rotation, and auditing.

Spring Cloud Config Server supports a composite Environment Repository to aggregate configuration from multiple backends in a single request. You can use Git for regular configuration and Vault for secrets. The Config Client still calls a single Config Server; the server is responsible for reading each source, combining property sources, and returning an Environment to the application.

This lesson explains how to organize Git and Vault, configure a composite repository, manage precedence order, grant secret read permissions, inspect responses, and operate changes. Examples use HashiCorp Vault with the KV secrets engine; exact configuration details must match your deployed Spring Cloud release train.

## 1. Git Combined with Vault Architecture

A baseline architecture has three components:

- **Git repository** stores non-sensitive configuration, reviewed via pull requests with commit history.
- **Vault** stores secrets, enforcing policies to restrict the paths and operations Config Server is allowed to read.
- **Config Server** connects to both Git and Vault, merges results by application/profile, and serves the Environment to the Config Client.

Data flow:

```mermaid
flowchart LR
    G[Git repository<br/>timeout, retry, feature flags] -->|Git backend| C[Config Server<br/>Composite Environment Repository]
    V[Vault KV<br/>passwords, API tokens] -->|Vault backend| C
    C -->|HTTP Environment| O[orders-service<br/>Config Client]
    C -->|HTTP Environment| P[payment-service<br/>Config Client]
    R[Review / release process] --> G
    S[Secret rotation / policy] --> V
```

The client does not need to know whether a secret comes from Vault or regular configuration comes from Git. The client only knows Config Server and receives the combined property sources. This gives applications a unified integration point, while access to each backend is managed server-side.

Config Server becomes a critical security boundary: any client permitted to fetch configuration can receive secrets within the application/profile scope returned by the server. Therefore, client authentication and scoping secrets strictly to the right application are mandatory.

## 2. Classifying Data Before Placing It in a Backend

Before configuring a composite repository, agree on which data belongs in Git and which belongs in Vault.

| Data | Appropriate Store | Example |
| --- | --- | --- |
| Timeouts, retries, pool sizes | Git | `orders.http.read-timeout: 10s` |
| Non-sensitive feature flags | Git | `orders.new-checkout-enabled: true` |
| Internal endpoint addresses without credentials | Git | `payment.provider-url` |
| Database passwords | Vault | `orders.db.password` |
| API tokens, client secrets | Vault | `payment.provider.api-key` |
| Private keys or sensitive credentials | Vault or secret manager | Signing keys, access tokens |

Never put secrets in Git simply because the file resides in a private repository. Git history can retain old values after a file is deleted; repository clones, forks, artifacts, and CI logs can also keep traces. Once a secret has been committed, treat it as compromised, revoke or rotate the secret, and purge history according to your organization's security process.

Conversely, there is no need to move every property into Vault. Non-sensitive values reviewed alongside code are usually easier to govern in Git. Separating by sensitivity and lifecycle reduces Vault permissions while keeping regular configuration changes inside familiar review workflows.

## 3. Organizing the Git Repository for Regular Configuration

Example repository:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

The file `orders-service-prod.yml` may contain:

```yaml
orders:
  http:
    connect-timeout: 2s
    read-timeout: 10s
  retry:
    max-attempts: 4
  database:
    url: jdbc:postgresql://orders-db.internal:5432/orders
    username: orders_app
```

The file only stores the URL and username if those values are not classified as secrets under organizational policy. The password is not written here; it will be fetched from Vault.

The file `payment-service-prod.yml` may contain:

```yaml
payment:
  provider:
    base-url: https://payments.example.internal
    connect-timeout: 3s
    read-timeout: 8s
```

Naming files by application and profile helps Config Server select the right configuration slice. Shared files such as `application.yml` can hold defaults used across multiple applications. Specific files should only override properties that genuinely differ.

## 4. Organizing Secrets in Vault

With the Vault KV secrets engine, you can organize secrets by application and profile. For example, using a mount named `secret`:

```text
secret/
├── application/
│   └── prod
├── orders-service/
│   └── prod
└── payment-service/
    └── prod
```

Shared secrets can be placed under the application path; service-specific secrets go under the corresponding service path. With KV version 2, data is stored by version and can be read back from the engine's history depending on policies and retention settings.

Example writing secrets for the orders service via Vault CLI:

```bash
vault kv put secret/orders-service/prod \
  db-password='replace-with-managed-secret' \
  reporting-api-token='replace-with-managed-token'
```

Example for the payment service:

```bash
vault kv put secret/payment-service/prod \
  provider-api-key='replace-with-managed-secret'
```

The strings above are illustrative placeholders only; never place real secrets directly into shell history, documentation, or chat. In real environments, use secure secret input mechanisms, platform secret injection, or an approved credential management workflow.

If KV v2 is enabled, confirm that the `secret` mount is actually configured at version 2. Writing with `vault kv put` still uses the logical path `secret/orders-service/prod`; Vault automatically maps it to the internal KV v2 API path.

## 5. Configuring the Composite Repository in Config Server

The Config Server application needs dependencies for Config Server and the Vault backend matching the Spring Cloud version in use. Typically the project needs `spring-cloud-config-server` and a compatible Spring Vault library (for example, `spring-vault-core`). Rely on the release train's dependency management instead of picking independent library versions manually.

An illustrative configuration:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        composite:
          - type: vault
            host: vault
            port: 8200
            scheme: http
            backend: secret
            default-key: application
            profile-separator: /
            kv-version: 2
            authentication: TOKEN
            token: ${VAULT_TOKEN}
            order: 1
          - type: git
            uri: https://git.example.com/platform/config-repo.git
            default-label: main
            clone-on-start: true
            order: 2
        fail-on-composite-error: true
```

This configuration illustrates a composite repository consisting of Vault and Git:

- `type: vault` selects the Vault Environment Repository.
- `host`, `port`, and `scheme` specify the Vault address Config Server connects to.
- `backend: secret` is the KV mount name.
- `default-key: application` specifies the default key used for shared configuration in Vault.
- `profile-separator` defines how application and profile are separated in the Vault path.
- `kv-version: 2` declares the KV engine version.
- `authentication: TOKEN` uses token authentication in this example.
- `token` comes from an environment variable; never commit the token value.
- `order` specifies repository precedence.
- `fail-on-composite-error: true` keeps fail-on-error behavior when a member repository is unreachable.

Exact structure and property names should be cross-checked against your Spring Cloud Config version. If configuring composite via profile-specific YAML or environment variables, verify that settings bind to the intended repository and do not accidentally activate an extra standalone backend outside composite.

In the example, Vault has `order: 1` and Git has `order: 2`, so secrets from Vault take higher priority if both sources supply the same key. Even so, the best design is avoiding having two backends own the same key. Clear key naming and scope separation reduce reliance on precedence.

## 6. How Config Server Combines Sources

When a Config Client requests:

```text
/orders-service/prod/main
```

Config Server passes the same application/profile context to the member repositories. The Git backend reads the revision selected by the label; the Vault backend reads secret paths matching the application/profile. Results are placed into the Environment as separate property sources.

Abbreviated example response:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "main",
  "propertySources": [
    {
      "name": "vault:secret/orders-service/prod",
      "source": {
        "orders.db.password": "********",
        "orders.reporting-api-token": "********"
      }
    },
    {
      "name": "git:https://git.example.com/platform/config-repo.git/orders-service-prod.yml",
      "source": {
        "orders.http.read-timeout": "10s",
        "orders.retry.max-attempts": 4,
        "orders.database.url": "jdbc:postgresql://orders-db.internal:5432/orders",
        "orders.database.username": "orders_app"
      }
    }
  ]
}
```

This is a structural illustration, not a verbatim response or a guarantee that property source names look identical across every version. Actual secret values may appear in the response if the client is authorized to receive them; do not rely on the masking asterisks in the example to assume Config Server automatically hides all secrets.

Understand the three selection layers:

1. Application and profile determine which configuration the backends search for.
2. Label selects the Git revision; Vault has no equivalent Git branch/tag in the same request.
3. Repository order determines precedence when sources provide the same key.

The Config Server label does not pin a Vault version. When using KV v2, Vault has its own versioning mechanism; to reproduce a deployment exactly, record both the Git revision and the Vault secret version or related metadata.

## 7. Property Naming and Binding in Config Client

Once the composite Environment is returned, Config Client consumes the keys like normal configuration. For example, the client can bind the database group:

```java
@ConfigurationProperties(prefix = "orders.database")
public record OrdersDatabaseProperties(
        String url,
        String username,
        String password) {
}
```

Register the configuration properties class with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Config Client only needs to know about Config Server:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

The application does not need a Vault token installed solely to fetch configuration through Config Server. Credentials to read Vault are kept on Config Server. This reduces the number of places needing direct Vault access, but it also means Config Server must strictly control which client is allowed to receive which property sources.

Do not expose `password` through application endpoints, logs, exceptions, or unnecessary Actuator endpoints. Do not log the entire `OrdersDatabaseProperties` object for debugging. Use the value only in the component that needs to connect to the database and keep it in memory within the minimal scope.

## 8. Granting Least-Privilege Vault Permissions

Config Server needs read permission for secrets of the applications it serves. Do not use a long-lived root token or a token with full Vault admin permissions.

Example KV v2 policy granting read access only to required data paths:

```hcl
path "secret/data/application/*" {
  capabilities = ["read"]
}

path "secret/data/orders-service/*" {
  capabilities = ["read"]
}

path "secret/data/payment-service/*" {
  capabilities = ["read"]
}
```

Actual policies must be tailored to path layout, KV version, shared secrets, and authentication method. If Config Server only serves a single application group, do not grant read access to the entire mount. If teams need strict isolation, consider separate mounts or identities.

Common authentication methods:

- **Token**: easy to use in a lab, though tokens must be protected with restricted TTLs and policies.
- **AppRole**: suitable for certain server workloads; manage RoleID and SecretID securely.
- **Kubernetes auth**: suitable when Config Server runs in Kubernetes and can authenticate via service account.
- **Cloud auth**: uses cloud platform identity if supported by Vault and the deployment environment.

Never embed tokens into Dockerfiles, image layers, Git, or YAML files committed to a repository. Use your deployment platform's secret store to inject environment variables or mount credentials at runtime. Issue separate tokens per environment and rotate them on personnel changes, incidents, or end-of-life.

## 9. When a Member Repository Fails

A composite repository must access multiple backends to build an Environment. If one backend is unavailable, the result may be missing part of the configuration.

By default, `fail-on-composite-error` is enabled so a request fails if a member repository errors. This is appropriate when secrets are mandatory: Config Server should not return configuration that looks complete while missing a password or token.

It is possible to configure not failing the entire request when one member repository fails, but that can cause applications to receive an incomplete Environment. For systems requiring secrets, do not enable error-ignoring mode purely to boost availability without a safe fallback plan.

| Incident | Risk If Returning Partial Config | Action |
| --- | --- | --- |
| Vault temporarily unreachable | Client lacks password/token and may fail startup or use wrong values | Keep fail-fast; check Vault health and credentials |
| Git unreachable | Client lacks latest timeouts, retries, or endpoints | Check Git network, credentials, and revision |
| Vault policy overly restricted | Certain paths return permission denied | Inspect policy and audit logs |
| Key duplicated between Git and Vault | Value is overridden by higher-priority source | Separate ownership or adjust order with testing |
| Secret path does not exist | Required property is not supplied | Verify application/profile/path and validation |

If an organization decides to allow composite to return partial results, clearly define which backends are allowed to be absent, how applications handle missing data, and how to monitor it. Never treat a successful HTTP response as proof that every required secret is present; validate configuration on the client.

## 10. Inspecting the Composite Environment

Call Config Server's endpoint with application, profile, and label:

```bash
curl http://localhost:8888/orders-service/prod/main
```

Check:

- Whether `name` and `profiles` match the expected application/profile.
- Whether `label` and Git revision match the configuration release to deploy.
- Whether property sources from both Vault and Git are present.
- Whether regular keys come from Git and secret keys come from Vault as designed.
- Whether property source order matches the precedence policy.

Do not save responses containing secrets into shared files, tickets, or CI artifacts. If you inspect via script, print only metadata, property source names, and key presence; do not print secret values.

You can use Actuator `health` to monitor server and dependency status if corresponding health indicators are configured. The `env` and `configprops` endpoints can help client-side diagnostics but risk exposing sensitive data. Expose them only on management networks with proper authentication, authorization, and sanitization.

## 11. Rotating Secrets and Refreshing Applications

When a secret needs to change—such as a database password nearing expiration—the workflow should include these steps:

1. Create the new credential in the target system or database.
2. Write the new value to the right path in Vault.
3. Confirm Config Server reads the new secret from Vault.
4. Trigger a client refresh or perform a planned instance rollout.
5. Confirm instances connect successfully using the new credential.
6. Revoke the old credential once all workloads have switched over.

When using Vault KV v2, each write can create a new version. Record the metadata/version of the applied secret for auditing and rollback. Secret rollback must consider the target system's state; restoring an old value in Vault does not help if the old credential has already been revoked.

Config Server does not automatically push new secrets to running clients just because Vault has a new version. You can use the client's refresh endpoint or Spring Cloud Bus to broadcast events to multiple instances. Beans holding secrets must have a lifecycle compatible with refresh; connection pools or client SDKs may need to recreate connections. Test actual behavior and watch for authentication errors after rotation.

For passwords managed in a database, consider a dual-credential transition strategy or overlap window to avoid downtime. Updating the secret and updating the services consuming that secret are two operations that must be coordinated.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Config Server fails to start with composite | Wrong type, missing backend dependency, or configuration failed to bind | Check dependencies and startup logs |
| Git has config but response omits it | Wrong URI, label, profile, or Git permissions | Call the standalone Git endpoint in a test environment and inspect server logs |
| Secret does not appear | Wrong Vault mount/path, profile separator, or policy | Confirm KV version, path, and token policy |
| Vault returns permission denied | Token lacks read permission for the corresponding KV v2 path | Check `secret/data/...` policy paths and auth method |
| One source overrides another | Incorrect order or duplicate key | Inspect property source order and adjust ownership/order |
| Request fails when Vault pauses | Composite fail-fast | Restore Vault; only change fail policy after designing fallback |
| Client does not pick up new secret | Not refreshed or bean does not support refresh | Emit refresh event and verify each instance |
| Secret leaked in logs | Logging full Environment or configuration beans | Remove value logging and restrict diagnostic endpoints |

## 13. Principles for Operating Git and Vault Together

- Keep regular configuration in Git with reviews, commits, and release tags.
- Keep passwords, tokens, and private keys in Vault or a secret manager.
- Use a composite repository so Config Server aggregates data for the same application/profile.
- Set a clear precedence order; avoid managing the same key in both Git and Vault.
- Keep `fail-on-composite-error` enabled when missing secrets could cause incorrect or unsafe application behavior.
- Keep Vault credentials in Config Server's runtime and grant least-privilege read policies.
- Record both the Git revision and Vault secret version when you need to reproduce a deployment.
- Protect Config Server because it concentrates both configuration and secrets.
- Rotate secrets through a coordinated process across Vault, target systems, and clients.
- Verify every instance has refreshed or rolled out successfully before revoking old credentials.

A composite repository separates the lifecycles of regular configuration and secrets while maintaining a single unified access point for applications. Git provides review and revision history for configuration changes; Vault manages sensitive data with dedicated policies and versioning; Config Server handles aggregation, precedence, and scoped distribution. When access control, backend failures, and refresh workflows are properly managed, multiple Spring Boot applications can receive consistent configuration while secrets remain under specialized governance.
