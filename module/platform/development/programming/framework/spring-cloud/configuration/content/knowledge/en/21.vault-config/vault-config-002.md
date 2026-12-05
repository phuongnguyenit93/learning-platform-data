# Loading Secrets with spring.config.import=vault://

Spring Cloud Vault enables a Spring Boot application to load secrets from HashiCorp Vault as a configuration source in the Spring Environment. With the Config Data API, the application declares `spring.config.import: "vault://"`; Spring Cloud Vault connects to Vault, reads the configured contexts by application and profile, and feeds the key/value pairs into Spring Boot's binding process.

The key point of this integration is that the Config Client connects directly to Vault to fetch secrets. This is Spring Cloud Vault's own configuration-loading path, different from configuring Spring Cloud Config Server to use Vault as a backend. Vault can be used alongside Config Server, but you must clearly separate which data comes from Config Server and which secret data comes directly from Vault, and verify precedence order when both sources define the same key.

## 1. Secret-Loading Flow with the Config Data API

When the application starts up, Spring Boot reads the Config Data locations. The `vault://` location instructs Spring Cloud Vault to create property sources from Vault:

~~~mermaid
flowchart LR
    A[Spring Boot startup] --> B[spring.config.import=vault://]
    B --> C[Spring Cloud Vault]
    C --> D[Authenticate to Vault]
    D --> E[Read KV contexts]
    E --> F[Spring Environment]
    F --> G[ConfigurationProperties / Value]
~~~

Basic flow:

1. The application determines the Vault URI, authentication method, backend, and contexts to read.
2. Spring Cloud Vault authenticates to Vault using a token or workload identity.
3. Vault checks the identity's policy and returns only the secrets it is permitted to read.
4. Spring Cloud Vault reads the contexts matching the application and profile.
5. The property sources are added to the Spring Environment.
6. Spring Boot binds properties to beans or allows the application to read them via the Environment.

Values are not re-encrypted by Config Server in this flow. Vault is where secrets are stored and access-controlled; Spring Cloud Vault is the component that retrieves secrets into the application process.

## 2. Adding the Spring Cloud Vault Dependency

With Maven, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-vault-config</artifactId>
</dependency>
~~~

The project must manage Spring Boot and Spring Cloud versions using compatible BOMs. This starter provides the Vault Config Data integration and the components required to read secrets. If the application also uses Config Server, keep the corresponding Config Client dependency as well.

For example, an application that retrieves standard configuration from Config Server while loading secrets directly from Vault can declare:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-vault-config</artifactId>
    </dependency>
</dependencies>
~~~

Do not mix standalone starter versions manually. Use the Spring Cloud release train compatible with your application's Spring Boot version.

## 3. Declaring vault:// in application.yml

Example of an application named orders-service reading secrets from Vault KV version 2:

~~~yaml
spring:
  application:
    name: orders-service

  profiles:
    active: prod

  config:
    import: "vault://"

  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: TOKEN
      token: ${VAULT_TOKEN}
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        default-context: application
        application-name: orders-service
        profile-separator: "_"
~~~

Meaning of the properties:

| Property | Meaning |
|---|---|
| spring.config.import | Registers Vault as a Config Data location |
| spring.cloud.vault.uri | Address of the Vault server; should use HTTPS outside local environments |
| spring.cloud.vault.authentication | Authentication method |
| spring.cloud.vault.token | Token issued to the application; for example, read from an environment variable |
| spring.cloud.vault.kv.enabled | Enables the KV secrets engine integration |
| spring.cloud.vault.kv.backend | Mount name of the KV engine, e.g., secret |
| spring.cloud.vault.kv.backend-version | Version of the KV engine, e.g., 2 |
| spring.cloud.vault.kv.default-context | Shared context, usually application |
| spring.cloud.vault.kv.application-name | Application-specific context |
| spring.cloud.vault.kv.profile-separator | Character joining the context name and profile; e.g., using an underscore |

`application-name` is set explicitly so that the Vault path does not depend on whether the runtime application name is changed in another environment. In simple setups, this value can be kept aligned with `spring.application.name`.

Do not put real tokens into application.yml, the Config Repository, or container images. The `${VAULT_TOKEN}` placeholder only reads the value supplied at runtime; the environment variable itself must also be protected by the platform's secret management.

## 4. Organizing KV by Application and Profile

Spring Cloud Vault can read shared contexts and application/profile-specific contexts. With the example configuration:

- Backend: secret
- Default context: application
- Application name: orders-service
- Active profile: prod
- Profile separator: underscore

Commonly used logical contexts take the form:

| Scope | Logical path in the KV mount |
|---|---|
| Shared configuration | application |
| Shared configuration for prod | application_prod |
| Configuration specific to orders-service | orders-service |
| Configuration specific to orders-service for prod | orders-service_prod |

With KV v2 mounted at secret, the Vault API stores data under an endpoint containing a data segment, such as `secret/data/orders-service`. However, when using the Vault CLI, the logical path typically does not need `data` added manually because the CLI and Spring Cloud Vault handle KV v2 API details.

Example writing data with the Vault CLI:

~~~bash
vault kv put -mount=secret application \
  platform.banner="Internal services"

vault kv put -mount=secret orders-service \
  secrets.database.username="orders_app"

vault kv put -mount=secret orders-service_prod \
  secrets.database.password="replace-with-secret-value"
~~~

These are illustrative sample data; do not use sample passwords in real environments. Key names can use dots to represent hierarchical Spring properties. Key naming conventions must be aligned between secret administrators and application source code.

Spring Cloud Vault builds property sources across the shared context, application, and profile. Precedence among contexts should be verified against the actual Environment of the version in use; do not infer it solely from the order secrets were written into Vault.

## 5. Reading Secrets in the Application

Once the Vault property source is loaded, the application can bind secrets using `@ConfigurationProperties`. For example:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "secrets.database")
public record DatabaseSecretProperties(
        String username,
        String password) {
}
~~~

Register the properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Then inject them into the DataSource configuration or the component that needs them:

~~~java
import javax.sql.DataSource;

import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DatabaseConfiguration {

    @Bean
    DataSource dataSource(DatabaseSecretProperties secrets) {
        return DataSourceBuilder.create()
                .username(secrets.username())
                .password(secrets.password())
                .build();
    }
}
~~~

The example above illustrates binding, not a complete production DataSource configuration. In real applications, use Spring Boot DataSource auto-configuration or properly configure a connection pool instead of manually building a simple DataSource as shown in the example.

You can also use `@Value`:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class PartnerService {

    private final String apiToken;

    public PartnerService(
            @Value("${partner.api-token}") String apiToken) {
        this.apiToken = apiToken;
    }
}
~~~

Only read secrets in the components that actually need them. Avoid creating an aggregate object containing all application secrets and passing it broadly throughout the system.

## 6. Authenticating to Vault

The application must authenticate before reading secrets. Choose an authentication method based on the runtime environment:

| Environment | Suitable method | Notes |
|---|---|---|
| Local development | Short-TTL token issued individually to a developer | Do not use a root token or production token |
| Kubernetes | Kubernetes auth | Vault verifies the service account token and the workload's role |
| VM or workload with cloud identity | AWS IAM, Azure, or GCP auth depending on platform | Use workload identity instead of static secrets whenever possible |
| CI/CD or deployment systems | AppRole or an approved workload identity mechanism | Roles and secret IDs must be scoped, rotated, and protected |

### 6.1. Token for Development Environments

Example token configuration:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.dev.internal:8200
      authentication: TOKEN
      token: ${VAULT_TOKEN}
~~~

The token must have a policy granting read-only access to the exact paths needed. Do not use a token with Vault-wide administrative privileges. Do not pass tokens via command line arguments if there is a risk of exposure in the process list or shell history.

### 6.2. Kubernetes Authentication

In Kubernetes, applications typically use a service account identity to authenticate with Vault. Conceptual configuration:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
~~~

Vault must be configured with the Kubernetes auth method, reviewer role, and a policy bound to the corresponding service account/namespace. Applications should not bake long-lived tokens into container images. Spring Cloud Vault uses the service account token according to the configuration and the default or specified path for the version in use.

## 7. Policies Restricting Read Permissions

A Vault policy determines which paths a workload can read. With a KV v2 mount named secret, the API data path contains the data segment. Example HCL policy restricting read permissions to the required contexts:

~~~hcl
path "secret/data/application" {
  capabilities = ["read"]
}

path "secret/data/application_prod" {
  capabilities = ["read"]
}

path "secret/data/orders-service" {
  capabilities = ["read"]
}

path "secret/data/orders-service_prod" {
  capabilities = ["read"]
}
~~~

Attach this policy to the role or token of orders-service according to the authentication mechanism in use. If the application does not need to read shared configuration, remove the corresponding application paths. If using KV v1, policy paths differ because KV v2's data segment is absent; do not copy a KV v2 policy to a KV v1 mount without adjusting it.

Do not grant list or read permissions across the entire mount just to get the application running. Grant only the exact paths needed and verify the policy using a test identity with the same role as the workload.

## 8. KV v1 and KV v2

KV v1 and KV v2 have different API paths and versioning capabilities:

| Characteristic | KV v1 | KV v2 |
|---|---|---|
| Data | Key/value pairs at path | Versioned data with metadata |
| API data path | Mount/path | Mount/data/path |
| API metadata path | No version metadata like KV v2 | Mount/metadata/path |
| Version recovery | Usually requires separate backups | Can read previous versions per engine policy |
| Spring Cloud Vault setting | backend-version: 1 | backend-version: 2 |

KV v2 is useful when version history and data recovery are required. However, versioning does not replace backups, auditing, or approval workflows. Read access to data and metadata APIs should be considered separately based on application needs.

If the backend is mounted as KV v2 but the application declares backend-version as 1, requests may hit the wrong endpoint and fail. Confirm the actual mount using Vault administration tools and configure Spring Cloud Vault to match the engine version.

## 9. Combining Vault with Config Server

An application can load non-sensitive configuration from Spring Cloud Config Server and secrets from Vault. For example:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import:
      - "configserver:https://config-server.internal"
      - "vault://"
  cloud:
    vault:
      uri: https://vault.internal:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-service
      kv:
        enabled: true
        backend: secret
        backend-version: 2
        default-context: application
        application-name: orders-service
~~~

In this model:

- Config Server provides centrally managed service configuration such as timeouts, feature policies, and non-secret endpoints.
- Vault provides database passwords, API tokens, private integration secrets, and credentials requiring access control.
- The client has two independent connections: one to Config Server and one to Vault.

Property source ordering when using multiple Config Data imports must be checked in the application. Avoid defining the same key in both Config Server and Vault unless intentional. If overlap is unavoidable, document which source is authoritative and verify the effective value using the Spring Environment.

This is the model where the client reads directly from Vault. If you want Config Server in the middle exposing Vault as a backend to multiple clients, that is a different deployment pattern using Config Server's Vault backend configuration; do not conflate the two mechanisms simply because both use Vault.

## 10. Vault Unreachable: fail-fast or optional?

When declaring:

~~~yaml
spring:
  config:
    import: "vault://"
~~~

Vault is a mandatory configuration source. If connecting, authenticating, or reading the required paths fails, startup can fail. This is usually the right choice when secrets are required for the application to operate safely.

If a development environment has a safe fallback and tolerates running when Vault is temporarily unavailable, you can use:

~~~yaml
spring:
  config:
    import: "optional:vault://"
~~~

Do not use optional just to mask authentication or policy errors. If a database password is required but fails to load, the application should fail startup rather than running with an empty string, sample credentials, or weak configuration.

You can distinguish the following situations:

- Cannot connect to Vault: check DNS, network, TLS, and Vault health.
- Authentication failed: check auth method, role, token, and TTL.
- Permission denied: check policies and KV v1/v2 paths.
- Secret not found: check backend mount, context, application name, and profile.
- Bound value has wrong type: check key names, format, and application-side validation.

## 11. Verifying That Secrets Were Loaded

There is no need to print secret values to the console to verify integration. You can verify at multiple layers:

1. Check startup logs to confirm the Vault Config Data location was processed.
2. Confirm Vault audit logs show requests from the right workload identity.
3. Use a non-sensitive property in a test context to verify paths and profiles.
4. Verify configuration beans bound and passed validation.
5. Verify the application can connect to the database or service requiring the secret.
6. Verify policies by attempting to read an out-of-scope path and confirming denial.

Example bean check without printing the password:

~~~java
import org.springframework.stereotype.Component;

@Component
public class SecretReadiness {

    private final DatabaseSecretProperties properties;

    public SecretReadiness(DatabaseSecretProperties properties) {
        this.properties = properties;
    }

    public boolean hasRequiredCredentials() {
        return properties.username() != null
                && !properties.username().isBlank()
                && properties.password() != null
                && !properties.password().isBlank();
    }
}
~~~

Only expose an appropriate readiness status; do not return secrets or secret lengths from public endpoints. Better yet, check actual connectivity to target systems via a safely designed health indicator.

The Actuator env endpoint can display property source names and values depending on configuration. If used for diagnostics, restrict access, keep value masking enabled, and do not enable plaintext display in production. Once loaded into the Environment, secrets remain sensitive data in process memory.

## 12. Leases and Dynamic Secrets

KV usually stores static secrets per context. Vault also has secrets engines that generate dynamic credentials, such as the database secrets engine. Dynamic credentials typically have a lease duration and can be renewed or revoked along the lease lifecycle.

Do not treat every value read through Vault KV as a dynamic secret. KV versioning and lease renewal are two distinct mechanisms:

- KV v2 stores multiple versions of a secret, but values generally persist until updated or deleted according to policy.
- Dynamic secrets are generated per request, have a TTL/lease, and can expire or be revoked.

If an application uses dynamic database credentials, you must verify that Spring Cloud Vault has the corresponding module and configuration for that secrets engine, and determine how the connection pool handles credential renewal or replacement. Simply obtaining credentials at startup is not enough to prove the pool will automatically rotate passwords when the lease expires.

## 13. Protecting Secrets After Loading

Vault controls secret reads on the server side, but once the client receives secrets, the application must protect the data in memory and in transit:

- Use HTTPS and verify Vault certificates.
- Issue a separate identity per workload; never share administrative tokens.
- Restrict policies to the application, profile, and paths genuinely required.
- Do not log secrets or include them in exception messages, tracing tags, or metric labels.
- Protect Actuator env/configprops and similar diagnostic endpoints.
- Do not pass secrets via command line arguments if they could be captured in the process list or shell history.
- Restrict read permissions on environment variables and the container filesystem.
- Do not write secrets into heap dumps or diagnostic bundles with broad access.
- Maintain procedures for credential rotation and handling compromised tokens/secrets.

If both Config Server and Vault are used, do not put secrets into Git just so Config Server can distribute them. Keep secrets in Vault and let clients with their own identities read the appropriate paths. If secrets must be proxied through an intermediary service, design per-client authorization and auditing.

## 14. Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| vault:// not recognized | Missing spring-cloud-starter-vault-config or incompatible BOM | Check dependencies and Spring Cloud version |
| Cannot connect to Vault | Wrong URI, DNS, port, TLS, or network policy | Check from the exact container/host running the application |
| 401 from Vault | Expired token or wrong auth method | Check authentication, role, and TTL |
| 403 permission denied | Policy does not allow reading the path | Compare KV logical path with the API path in the policy |
| Property not found | Wrong backend, default context, application name, or profile separator | Check KV config and paths in Vault |
| KV v2 returns path error | Wrong backend-version declared or policy missing data segment | Confirm mount version and policy paths |
| Client reads wrong secret context | Application/profile names not as expected | Check spring.application.name, active profiles, and property sources |
| Secret overridden by local value | Duplicate key between Vault and another Config Data source | Check Environment and import order |
| App starts despite missing secret | Using optional:vault:// or an unsafe default | Identify mandatory secrets and startup validation |
| Dynamic credentials expired | Lease renewal not handled or pool does not swap credentials | Check lease lifecycle and secrets engine integration |

## 15. Production Rollout Workflow

1. Choose KV v1 or KV v2 and confirm the mount path.
2. Standardize default context, application name, profile separator, and naming conventions.
3. Create policies granting read access only to the paths the application needs.
4. Configure an auth method based on workload identity; avoid long-lived static tokens.
5. Configure the Vault URI with HTTPS and deploy the trust chain.
6. Add spring-cloud-starter-vault-config and import vault://.
7. Write secrets into shared or application/profile-specific contexts.
8. Bind secrets using ConfigurationProperties and validation.
9. Verify startup, audit logs, target system connectivity, and denial of out-of-scope access.
10. Secure Actuator endpoints and logs; establish rotation and revocation procedures.

## 16. Operational Checklist

- [ ] Spring Cloud Vault dependency is compatible with Spring Boot/Spring Cloud.
- [ ] spring.config.import uses vault:// or optional:vault:// per an explicit policy.
- [ ] Vault URI uses HTTPS and certificates are verified.
- [ ] Authentication uses an appropriate workload identity.
- [ ] No root tokens or production credentials exist in source code.
- [ ] KV backend and backend-version match the actual mount.
- [ ] Application name, default context, and profile separator are standardized.
- [ ] Policies only allow reading the required paths.
- [ ] Mandatory secrets are validated at startup.
- [ ] Secrets are not logged or exposed via Actuator.
- [ ] Property sources and bound values were verified without printing plaintext.
- [ ] Rotation, revocation, and lease-handling plans exist if using dynamic secrets.

`spring.config.import=vault://` brings Vault into Spring Boot's configuration loading pipeline. When the backend, application/profile contexts, authentication, and policies are properly configured, applications can fetch secrets directly from Vault and bind them into the components that need them. For safe operations, keep secrets out of Git, scope permissions per workload, verify values without exposing plaintext, and manage the lifecycle of KV secrets separately from leased dynamic credentials.
