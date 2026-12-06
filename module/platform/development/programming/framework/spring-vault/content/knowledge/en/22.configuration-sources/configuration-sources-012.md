# Separating Vault Connection Configuration from Vault-Provided Configuration

## 1. Core Problem: You Must Connect Before Reading Configuration

In the **SPRING_VAULT** module, Java applications interact with HashiCorp Vault via `VaultTemplate`, authenticating with workload identities and Vault policies to read KV secrets, obtain dynamic credentials, call Transit encryption, or use PKI. A common step when moving away from hardcoded configs to Vault is putting `application.yml` into Vault. Yet this raises an essential question:

> **Where does the application get Vault's address, authentication method, and TLS settings if those very details live inside Vault?**

This is a **bootstrap dependency loop**. Before accessing any secret in Vault, the application must already know **where Vault is**, **how to connect securely**, **who it is**, and **which paths it is allowed to read**. Information required to establish the connection cannot depend on that very connection not yet established.

This lesson belongs to the **Configuration Sources** chapter, with these goals:

1. Distinguish **Vault connection configuration (bootstrap/connection configuration)** from **business configuration fetched from Vault (Vault-backed application configuration)**.
2. Understand Spring Boot startup ordering, **Spring Cloud Vault ConfigData**, and applications using **Spring Vault core**.
3. Choose appropriate sources for the Vault URI, TLS truststore, auth mount/role, workload credentials, KV contexts, and business data.
4. Avoid circular references, property collisions, secret leaks, precedence errors, and confusing token TTL with the lifetime of read values.
5. Write configurations, policies, and tests that verify each phase without putting root tokens inside the application.

**Scope:** this applies to Spring Vault core and, when automatically bringing secrets into Spring `Environment`, **Spring Cloud Vault**. These are related yet **distinct** capabilities: adding the Spring Vault core dependency does not automatically turn every KV value into a Spring Boot `PropertySource`.

## 2. Two Configuration Groups and One Lifecycle Control Group

| Group | Examples | Appropriate source | When needed |
| --- | --- | --- | --- |
| **A. Connection/bootstrap config** | `spring.cloud.vault.uri`, TLS truststore, `authentication`, `kubernetes.role`, `namespace`, auth mount, timeouts | Packaged `application.yml` (without secrets), deployment env vars, mounted files, platform service identity | **Before** first contact with Vault |
| **B. Vault-provided config** | `orders.remote-api-key`, `orders.remote-url`, DB credentials, partner config, API secrets | KV v1/v2, Database/AWS secrets engines, PKI, and authorized secret backends | **After** Vault connection and permissions exist |
| **C. Operational/lifecycle config** | Token renewal, lease TTL, refresh policy, connection-pool reload, readiness | Spring Vault `SessionManager`, `SecretLeaseContainer`, application code, Vault policies | When **keeping fetched data valid and usable** |

Group C does not replace A or B. For example, `SessionManager` renews the Vault token; it **does not automatically update** the password inside an already-created `HikariDataSource`. `SecretLeaseContainer` manages dynamic leases; it **cannot discover the Vault URI** before bootstrap.

### 2.1. Example classification of a real configuration

| Key/value | Where should it live? | Reason |
| --- | --- | --- |
| `VAULT_URI=https://vault.example.internal:8200` | Deploy/bootstrap source | Cannot be read from Vault before knowing the URI |
| `spring.cloud.vault.authentication=KUBERNETES` | Bootstrap | Must choose auth method before logging in |
| `spring.cloud.vault.kubernetes.role=orders-app` | Bootstrap | Role used in the login request itself |
| Kubernetes service-account JWT | Token file mounted by Kubernetes runtime | Workload identity supplied outside Vault; never commit to source |
| Truststore/CA to verify Vault server | Operator-provisioned mounted file or secure image | Must verify TLS on the very first request |
| `orders.remote-api-key` | KV v2 in Vault | Business secret read only **after login** |
| `orders.remote-url` | Either Vault or deploy config | Decide by ownership and mutability needs, not because it is always secret |
| Dynamic `spring.datasource.password` | Database secrets engine via Spring Cloud Vault or Spring Vault code | Credential has its own lease lifecycle; consumers must update |
| `spring.application.name=orders-service` | Bootstrap | Can affect KV context selection before property sources are built |
| `spring.profiles.active=prod` | Deploy/bootstrap | Profiles determine which sources and contexts load at startup |

**Not every value in Group A is secret.** URI/role/namespace are usually configuration metadata, yet still need protection against unauthorized tampering. Root authentication credentials (JWTs, SecretIds, private keys, static tokens) are sensitive; when needed for login, they must come from a **trusted initial identity channel**, never from a KV path that requires those very credentials to read.

## 3. Bootstrap Sequence: What Comes First, What Comes Later?

```mermaid
sequenceDiagram
    autonumber
    participant Runtime as Runtime/Deployment
    participant Boot as Spring Boot ConfigData
    participant SCV as Spring Cloud Vault
    participant Auth as Vault auth endpoint
    participant KV as Vault KV v2
    participant App as ApplicationContext/Beans

    Runtime->>Boot: VAULT_URI, auth role, CA, service-account token file
    Boot->>Boot: Read application.yml and spring.config.import
    Boot->>SCV: Initialize Vault ConfigData loader
    SCV->>SCV: Build Vault client from bootstrap configuration
    SCV->>Auth: Log in using workload credentials
    Auth-->>SCV: Vault token + policies + TTL
    SCV->>KV: Read application secret contexts
    KV-->>SCV: PropertySources containing business config
    SCV-->>Boot: Register property sources into Environment
    Boot->>App: Create beans and bind properties
    App->>App: Use loaded secrets
```

This sequence describes **Spring Cloud Vault ConfigData**, not a mandatory timeline for every Vault application. With **Spring Vault core** without ConfigData, a `VaultTemplate` bean can be constructed inside `ApplicationContext` and secrets read **when a service explicitly calls the API**, without automatically becoming `Environment` configuration.

### 3.1. The point of no return

If `application.yml` says:

```yaml
spring:
  cloud:
    vault:
      uri: ${company.vault.uri}
  config:
    import: "vault://"
```

and `company.vault.uri` **exists only inside that very Vault's KV**, the loader has no way to know the URI to read KV. Similarly, `spring.cloud.vault.kubernetes.role`, `spring.cloud.vault.ssl.trust-store`, or `spring.cloud.vault.namespace` should never be expected to come from the initial Vault-backed property source.

The solution is to **supply bootstrap values from earlier sources**: deployment environment variables, signed/approved local configuration files, platform ConfigMap/Secret mounts, or runtime-provided automatic identity metadata.

## 4. How Do Spring Vault Core and Spring Cloud Vault Differ?

| Criterion | Spring Vault core | Spring Cloud Vault |
| --- | --- | --- |
| Focus | Client API and Vault operations (`VaultTemplate`, `VaultOperations`, `SessionManager`) | Integrates Vault with Spring Boot configuration, ConfigData/property sources, and backend-specific integrations |
| Address, auth, TLS | `AbstractVaultConfiguration` JavaConfig or custom client components | `spring.cloud.vault.*` properties and bootstrap infrastructure |
| How KV data reaches app | Code calls `opsForKeyValue(...)` or `VaultTemplate.read(...)` | ConfigData loads KV contexts into Spring `PropertySource` entries when enabled |
| Needs `spring.config.import`? | Not a Spring Vault core mechanism | **Yes** with the recommended ConfigData integration |
| When KV is read | Decided by application/bean logic | Usually **very early** when Boot loads config |
| Rotation | Uses client API/lease container wired into consumers by the app | Adds property-source lifecycle per backend/version; does not automatically reload all beans |

Spring Cloud Vault builds upon Spring Vault's capabilities, yet **do not run two independent client/session-manager stacks in parallel** without clear ownership. If a custom `VaultTemplate` uses a different token or namespace, it might succeed on a path where ConfigData fails, or vice versa.

Spring Cloud Vault 3.x+ prefers ConfigData over the classic `bootstrap.yml` mechanism. A bootstrap context can still be enabled via compatibility config/dependencies, yet modern Spring Boot projects should start with `spring.config.import`. Check your actual Spring Boot / Spring Cloud / Spring Vault BOM compatibility.

## 5. Spring Cloud Vault Example: Separating Groups from Deployment Onward

Suppose the `orders-service` service runs on Kubernetes, with Vault auth mount `kubernetes` and KV v2 mounted at `secret`.

### 5.1. Source A: connection configuration from `application.yml` and runtime

The `application.yml` packaged inside the application artifact **contains only connection directives and key names**, never raw Vault tokens or JWTs:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      enabled: true
      uri: ${VAULT_URI}
      connection-timeout: 5000
      read-timeout: 15000
      fail-fast: true
      authentication: KUBERNETES
      kubernetes:
        role: ${VAULT_K8S_ROLE}
        kubernetes-path: kubernetes
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
        default-context: application
```

**Bootstrap values must come from outside Vault:**

```text
Deployment / platform environment:
  VAULT_URI=https://vault.example.internal:8200
  VAULT_K8S_ROLE=orders-app

Mounted workload identity:
  /var/run/secrets/kubernetes.io/serviceaccount/token

Vault TLS trust material:
  Trusted CA/truststore provisioned before the first connection
```

The Kubernetes ServiceAccount JWT is mounted by the platform; never copy that token into public ConfigMaps, Git, application YAML files, or logs. `VAULT_URI` may be non-secret metadata, yet write access must be controlled because changing the URI can redirect credentials/logins to a rogue server.

**TLS:** if Vault uses an internal CA, configure the truststore via `spring.cloud.vault.ssl.trust-store`, `trust-store-password` (if any), and `trust-store-type`, or use a runtime-provisioned truststore/JVM TLS configuration. Ensure your version's Vault HTTP client connector **applies** SSL configuration. Never disable hostname verification or set `VAULT_SKIP_VERIFY=true` to "fix" production errors.

### 5.2. Source B: KV v2 provided by Vault

An operator enabled KV v2 at `secret` and added keys for the service (using test data):

```bash
# Run as a test Vault operator; never use a root token in the app.
vault kv put secret/orders-service \
  orders.remote-url="https://api.example.test" \
  orders.remote-api-key="<TEST_ONLY_SECRET>"

# With default vault:// import, the shared application context is also queried.
# With fail-fast enabled, create this test context to avoid unexpected 404s.
vault kv put secret/application service.mode="configured"

# Logical KV path: secret/orders-service.
# For KV v2, the corresponding API data path is usually secret/data/orders-service.
```

Spring Cloud Vault (with `vault://` and default contexts) selects contexts based on `spring.application.name`, profiles, and `default-context`, such as `secret/orders-service` and `secret/application`; KV v2 includes `data/` in the **HTTP API path**, handled by Spring Cloud Vault per engine version.

The properties `orders.remote-url` and `orders.remote-api-key` enter `Environment` **after Vault login succeeds**. They do not need to appear in `application.yml` and cannot alter how the Vault client itself was constructed.

The Vault policy for the workload should permit only the contexts ConfigData actually reads. Example:

```hcl
path "secret/data/orders-service" {
  capabilities = ["read"]
}

# In the vault:// + fail-fast=true example, the shared application context was created.
path "secret/data/application" {
  capabilities = ["read"]
}
```

The Vault policy here uses **KV v2 API paths**. Never grant broad `secret/*` permissions merely because ConfigData hit `permission denied`; inspect which profiles/contexts are requested and grant least-privilege access to those exact paths.

### 5.3. Consuming values in business beans

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Service;

@Service
public final class OrdersRemoteClientSettings {

    private final String remoteUrl;
    private final String apiKey;

    public OrdersRemoteClientSettings(Environment environment) {
        this.remoteUrl =
            environment.getRequiredProperty("orders.remote-url");
        this.apiKey =
            environment.getRequiredProperty("orders.remote-api-key");
    }

    public String remoteUrl() {
        return remoteUrl;
    }

    // Pass secret only to authorized HTTP clients.
    // Never expose apiKey via HTTP, toString, Actuator, or logging.
    String apiKeyForClient() {
        return apiKey;
    }
}
```

This bean reads from Spring `Environment` **without calling Vault directly**. That works well once Spring Cloud Vault has placed secrets into property sources. Both fields are snapshots taken when the bean is created; **subsequent KV updates in Vault do not automatically change these fields**. Refresh/rebinding requires a dedicated design per secret type and consumer.

For dynamic database credentials, Spring Cloud Vault or `SecretLeaseContainer` can issue credentials and manage leases, yet **already-created connection pools** still need an update/recreate contract when new credentials arrive.

## 6. Choosing KV Contexts Explicitly and Avoiding Accidental Multi-Path Reads

### 6.1. `vault://` and default contexts

`spring.config.import: "vault://"` lets Spring Cloud Vault load enabled backends; KV typically uses application name and profiles. Example:

```text
spring.application.name = orders-service
spring.profiles.active = prod

Logical KV contexts that may be loaded:
  secret/orders-service/prod
  secret/orders-service
  secret/application/prod
  secret/application

For KV v2, corresponding policy data paths include /data/:
  secret/data/orders-service/prod
  secret/data/orders-service
  secret/data/application/prod
  secret/data/application
```

The exact list depends on `spring.cloud.vault.kv.*`, profile separators, configuration, and version. If a service needs no shared contexts, choose **explicit contexts** instead of letting the loader compute all default contexts.

### 6.2. Importing a specific context and prefixing to avoid collisions

Spring Cloud Vault supports `vault:///<context-path>` locations and the `prefix` parameter. If you do not want default contexts (including `application`) loaded, you can **keep the KV backend enabled** while using only contextual imports without adding default `vault://`:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault:///secret/orders-service?prefix=orders."
  cloud:
    vault:
      uri: ${VAULT_URI}
      authentication: KUBERNETES
      kubernetes:
        role: ${VAULT_K8S_ROLE}
```

With a prefixed location, if KV holds key `remote-api-key`, the application property becomes `orders.remote-api-key`. **The prefix is prepended verbatim**; include a trailing dot (`prefix=orders.`) for dot separation. Do not simultaneously store `orders.`-prefixed keys in KV and specify `prefix=orders.`, or you will get `orders.orders.remote-api-key`.

**Boundary:** contextual paths configure **data reading**, whereas `uri`/`authentication` configure **connection**. Both groups may sit in the same physical YAML file, yet they must still resolve from sources ready in proper order without circular dependencies.

### 6.3. Never use prefixes to mask an authorization error

`prefix` only changes **property names exposed to `Environment`**; it does not alter which Vault path the loader reads or Vault policies. If `secret/orders-service` returns `403`, adding `prefix=orders.` will not give the auth role `read` access.

## 7. Property Precedence: Same Name, Multiple Sources

Spring Boot aggregates multiple `PropertySource` entries: packaged config files, environment variables, system properties, command-line arguments, ConfigData imports, and custom sources. When the same key exists in multiple places, the **higher-priority value** in Spring Boot's resolver order wins.

Example:

```text
application.yml:
  orders.remote-url=https://api-default.example.test

Vault KV:
  orders.remote-url=https://api-prod.example.internal

Deployment env:
  ORDERS_REMOTE_URL=https://api-canary.example.internal
```

An application should never assume "Vault always wins" or "application.yml always wins." Command-line arguments, environment variables, and import order all carry distinct priorities. Always verify **which source actually wins** under your Spring Boot version and active profile configuration.

### 7.1. Preventing connection config keys from entering business KV

Applications should not allow the following keys inside business KV contexts:

```text
spring.cloud.vault.uri
spring.cloud.vault.authentication
spring.cloud.vault.namespace
spring.cloud.vault.kubernetes.role
spring.config.import
spring.application.name
spring.profiles.active
```

Even though bootstrap config was already used to build the initial client, a backend returning similar keys causes **confusion in `Environment`, validation errors, or config drift**. Bootstrap-controlling keys are decided during bootstrap, so changing them in a later-loaded property source **does not work as expected**.

Safe design:

1. Use dedicated property namespaces such as `orders.*`, `billing.*`, or `partner.*` for business data.
2. Enforce allowlists/schemas or review policies on KV keys, especially in shared contexts.
3. Restrict KV `create/update` permissions for services that only need `read`.
4. Use `prefix` on contextual locations when importing multiple sources.
5. Inspect property origins at runtime **by source name and origin**, never logging secret values.

### 7.2. Checking the winning source without printing secrets

One technique is iterating `PropertySource` names and checking which source contains the key, **without logging values**. Caution: `containsProperty` may trigger internal resolution depending on implementation; use only in controlled test environments.

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

public final class PropertyOriginDiagnostic {

    public static String firstSourceContaining(
            ConfigurableEnvironment environment,
            String propertyName) {

        for (PropertySource<?> source : environment.getPropertySources()) {
            if (source.containsProperty(propertyName)) {
                return source.getName(); // Source name only; never expose value.
            }
        }
        return "<not-present>";
    }
}
```

Tests can verify `orders.remote-api-key` comes from the expected Vault source. In running production systems, **never enable debug endpoints listing keys/values**, and never log `Environment`, `@ConfigurationProperties`, or HTTP headers carrying Vault tokens. Spring Boot Actuator `env` and `configprops` must be locked down or have value display disabled/restricted.

## 8. Which Bootstrap Configuration Source Should You Choose?

| Source | Good for | Risks / limits |
| --- | --- | --- |
| `application.yml` in artifact | Vault URI templates, timeouts, auth method, non-sensitive role/path names | Never package credentials in Git/artifacts; changing endpoints requires reconfig/redeploy |
| Deployment environment variables | URLs, roles, namespaces, feature flags, paths to credential files | Readable by privileged processes/tools; do not treat env vars as a complete secret manager |
| Kubernetes ServiceAccount token mount | Workload proof for Kubernetes auth | Must be mounted properly with expiration/rotation; never copy into logs/configs |
| Mounted files from Secrets or agents | Truststores, client certs/private keys, AppRole SecretIds delivered securely | Requires file permissions, atomic updates, and lifecycle/reload |
| Cloud identity metadata | AWS/Azure/GCP workload auth without static secrets in the app | Depends on cloud runtime and IAM role/identity; restrict IMDS access |
| Vault Agent sidecar | Agent obtains/rotates tokens and can render files/secrets for the workload | Must clarify who owns login, renewal, token sink, and file updates; avoid overlapping auto-auth |
| Command-line args/JVM properties | Temporary tests or non-sensitive metadata | Observable via process introspection; never pass raw tokens on the command line |

Combine sources following **paths and identity types first; root credentials supplied by the platform; business secrets fetched from Vault**. In production, workload identities like Kubernetes auth or cloud IAM avoid distributing long-lived static Vault tokens.

### 8.1. Truststores must exist from the very beginning

If the Vault server uses a certificate signed by an internal CA, Java must trust that CA **before the very first HTTPS login request**. Storing the truststore only in Vault creates a dependency loop:

```text
To connect to Vault → need truststore
To fetch truststore from Vault → need to connect to Vault
```

Solve this with a truststore/CA provisioned via a controlled image or volume mount; rotate certificates/CAs via an independent workflow. Never disable certificate chain or hostname verification for lack of a truststore.

If using mTLS `cert` auth, the client keystore + private key must also be provisioned **before login**; a Vault PKI role can issue certificates for subsequent renewals, yet cannot solve **initial credential delivery** if the app relies solely on cert auth.

## 9. Spring Vault Core: Configure Connection Yourself, Then Actively Read KV

Not every project uses Spring Cloud Vault. An application depending solely on Spring Vault core can configure endpoint/auth from external sources and invoke Vault operations explicitly when appropriate.

### 9.1. JavaConfig separating bootstrap sources

The example below illustrates Spring Vault core. `TokenAuthentication` is only for **contract simulation** in tests or externally managed token environments; production should use workload auth and `SessionManager` with proper lifecycles.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultCoreConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        String vaultUri = requireBootstrapEnv("VAULT_URI");
        return VaultEndpoint.from(URI.create(vaultUri));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        // DEMO ONLY: tokens must be provisioned securely from outside,
        // never committed to Git or hardcoded in Java.
        return new TokenAuthentication(
            requireBootstrapEnv("VAULT_TOKEN"));
    }

    private static String requireBootstrapEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing bootstrap configuration: " + name);
        }
        return value;
    }
}
```

Here `VaultEndpoint` and `ClientAuthentication` are constructed **from external sources**; `AbstractVaultConfiguration` provides the foundational infrastructure for `VaultTemplate`. This example does not automatically load KV into `Environment`. Never instantiate a new `VaultTemplate` per HTTP request or re-authenticate manually on every secret read.

When using AppRole/Kubernetes/Azure auth, replace `TokenAuthentication` with the corresponding client authentication configured from **bootstrap-sourced credentials**. Never fetch a Vault SecretId from a KV path whose read policy requires that very SecretId to log in.

### 9.2. Service reading KV when data is actually needed

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

@Service
public final class OrdersSecretsRepository {

    public record RemoteSettings(String remoteUrl, String remoteApiKey) {}

    private final VaultKeyValueOperations kv;

    public OrdersSecretsRepository(VaultOperations vault) {
        this.kv = vault.opsForKeyValue(
            "secret",
            VaultKeyValueOperationsSupport.KeyValueBackend.KV_2);
    }

    public RemoteSettings fetchLatest() {
        VaultResponseSupport<RemoteSettings> response =
            kv.get("orders-service", RemoteSettings.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                "Vault KV context orders-service was not found");
        }
        return response.getData();
    }
}
```

This snippet **actively reads** KV v2 under mount `secret` at logical key `orders-service`, then maps the JSON to a Java 17 DTO record. **In the earlier `spring-cloud-vault` example**, KV held dotted keys such as `orders.remote-api-key`. For this DTO to map properly, operators must store **JSON keys `remoteUrl` and `remoteApiKey`** under that path, or use a DTO/mapper matching the real KV structure.

The lesson lies in the boundary: `VaultCoreConfiguration` **knows how to reach Vault**; `OrdersSecretsRepository` **knows what data to fetch and how to map it**. They must never form a circular dependency.

### 9.3. Why shouldn't you read secrets inside Vault configuration constructors?

Broken design:

```java
@Override
public VaultEndpoint vaultEndpoint() {
    String endpoint = vaultTemplate.read("secret/data/vault-endpoint")
        .getData().get("url").toString();
    return VaultEndpoint.from(URI.create(endpoint));
}
```

`vaultTemplate` needs `VaultEndpoint` to be constructed, while `vaultEndpoint()` tries to use `vaultTemplate`. Spring will report a bean circular dependency, initialization failure, or missing endpoint. Even if you built a temporary HTTP client to "pre-read" it, you would still need the Vault URI, auth, and truststore to use it.

The fix is reading `VAULT_URI` from bootstrap. If your organization needs automated Vault endpoint discovery or rotation, use an **independent discovery/cluster address source** or an approved bootstrap mechanism—never store Vault's own address exclusively inside that Vault's KV.

## 10. Precedence When Switching Environments and Profiles

A sound design clearly states **which configuration values are resolved before Vault import runs**:

```text
Deployment manifest / environment:
  SPRING_PROFILES_ACTIVE=prod
  VAULT_URI=https://vault-prod.example.internal:8200
  VAULT_K8S_ROLE=orders-prod

application.yml:
  spring.application.name=orders-service
  spring.config.import=vault://
  spring.cloud.vault.uri=${VAULT_URI}
  spring.cloud.vault.kubernetes.role=${VAULT_K8S_ROLE}

After login:
  KV context for profile prod → orders.remote-api-key, ...
```

Never place `spring.profiles.active` **only inside KV** expecting ConfigData to rewind and load other contexts: Spring Boot determines profiles and import sources very early. When deploying dev/prod, express bootstrap differences via environment/ConfigMap/deployments while business values live in distinct KV contexts and policies.

### 10.1. Separating permissions across environments

Two deployments sharing a service name in different environments must have separate Vault auth roles and policies. Example:

```text
dev:
  VAULT_URI=https://vault-dev.example.internal:8200
  VAULT_K8S_ROLE=orders-dev
  Vault KV: secret/orders-service/dev

prod:
  VAULT_URI=https://vault-prod.example.internal:8200
  VAULT_K8S_ROLE=orders-prod
  Vault KV: secret/orders-service/prod
```

Never rely **solely** on profile names to prevent access to production data. Vault roles and ACL policies are the real boundary; a dev workload identity must never have read access to production contexts even if it guesses the path.

## 11. Handling Startup When Vault or Contexts Fail

Spring Cloud Vault has two distinct mechanisms:

- **`spring.cloud.vault.fail-fast=true`**: halts startup when required Vault data cannot be retrieved, suitable when the app cannot run safely without secrets.
- **`optional:vault://`**: marks a ConfigData import as optional under conditions supported by Spring Cloud Vault; documentation notes `spring.cloud.vault.enabled=false`. Never treat `optional` as a blanket bypass for credential, TLS, or unreachable-Vault errors.

**Easily missed detail:** per the Spring Cloud Vault documentation, **a 404 for a nonexistent context** can be skipped even without `optional:` on the location, unless the matching Vault client **fail-fast** mode is enabled. Therefore, to enforce required secrets, combine fail-fast with **mandatory property checks** via `Environment.getRequiredProperty(...)` or binding validation.

### 11.1. Startup matrix

| Scenario | Target outcome | Diagnosis |
| --- | --- | --- |
| Missing `VAULT_URI` in deployment | Fail before client silently defaults to localhost | Check env/config rendering and deployment |
| Truststore does not trust Vault server | TLS fails; no secrets loaded | Check hostname, CA chain, SSL client settings |
| Kubernetes JWT missing/unreadable | Login fails | Check service-account token mount and permissions |
| Wrong auth mount/role | Vault login 400/403/404 | Check `kubernetes-path`, role, and service account bindings |
| Vault login succeeds yet KV returns 403 | ACL policy path mismatch | Check KV v2 `secret/data/...` and context/profile |
| KV context does not exist | May be skipped without fail-fast | Verify required properties and fail-fast |
| Vault returns 5xx/timeout | Bootstrap cannot retrieve secrets | Fail or bounded retry per SLO |
| KV returns data yet lacks `orders.remote-api-key` | Bean init lacks required data | Binding/validation fails; never run with blank values |
| Dev profile context loaded in prod | Environment configuration bug | Check `spring.profiles.active`, import paths, and auth policies |

A `403` on `auth/kubernetes/login` differs from a `403` reading `secret/data/orders-service`. The first usually involves identity proof/role/namespace bindings; the second involves Vault token policies or backend paths.

### 11.2. Distinguishing "missing property" from "cannot connect to Vault"

Missing properties can happen because:

1. The KV context resolved differently due to profile/application name.
2. KV key spelling or prefix mismatch (e.g., source produces `orders.orders.remote-api-key`).
3. Wrong KV v1/v2 path or disabled backend.
4. Context does not exist (404 skipped).
5. Vault client never loaded property sources because `spring.config.import` was omitted or the app uses plain Spring Vault core.

If Vault itself is unreachable, the problem lies in **bootstrap connection**: URI, TLS, auth, network, or timeouts. Do not debug the class reading `orders.remote-api-key` before confirming Vault login succeeded.

## 12. Runtime Rotation: Vault Connection Remains Valid While Data Goes Stale

Separating A and B is not only important at startup. After Vault returns a KV secret, the application can **hold a snapshot** in `Environment`, `@Value` beans, HTTP clients, or connection pools. When an operator updates a KV version or Vault issues new dynamic credentials, the change **does not automatically propagate** to every consumer.

| Artifact | Who manages its lifetime? | Automatically replaces beans/connections? |
| --- | --- | --- |
| Vault token used by Spring Vault | `SessionManager`, supporting renewal/re-login per implementation | Does not update KV snapshots or `DataSource` |
| KV v2 data | KV version + app-chosen refresh policy | Does not rebind already-initialized beans by default |
| Dynamic database credentials | Vault lease + `SecretLeaseContainer` or property-source lifecycle | Consumer/pool still must apply/recreate |
| PKI certificate | `notBefore`/`notAfter`, issuance/revocation + certificate lifecycle | `SSLContext`/`KeyManager` may need reload |
| Transit ciphertext/key version | Transit engine and encryption/decryption logic | Not a lease cache requiring renewal |

A sound design must answer: **when data in Vault changes, which layer receives the event, which layer validates the new version, which layer applies it to consumers, and when is the old version invalidated?**

Never use Vault token TTL as a measure of `orders.remote-api-key` freshness. Renewing the Vault token does not re-read KV. When a rotation event arrives, you also should not mutate `spring.cloud.vault.uri` in `Environment` expecting existing clients to switch servers automatically.

## 13. Security: Bootstrap Is Minimal Yet Remains an Attack Surface

Moving sensitive data into Vault reduces hardcoding risk, yet **does not eliminate the secure introduction problem**. Applications still need a trustworthy way to prove their initial identity.

### 13.1. Do

- Prefer **workload identities** via Kubernetes, AWS, Azure, or GCP auth over long-lived static Vault tokens.
- Keep `VAULT_URI`, tenant/namespace, auth role, and truststore paths in change-controlled, audited deployments.
- Place root credentials in least-privilege **volumes/identity endpoints**; never log JWTs, SecretIds, passwords, or private keys.
- Restrict outbound network egress so the JVM reaches only approved Vault endpoints; enforce TLS chain and hostname verification.
- Scope Vault ACL policies precisely to each KV context, dynamic secret, Transit, or PKI path; applications must never hold root write permissions.
- In multi-tenant systems, isolate identities, auth roles, namespaces, and secret scopes per requirement; never share a single broad-privilege token.
- Verify `PropertySource` origins and alert on unexpected keys without exposing secret values.
- Protect Actuator `env`/`configprops`, heap dumps, thread dumps, startup logs, ConfigData debug logs, and HTTP wire logs.
- Plan independent rotation for bootstrap credentials (such as root tokens/workload JWTs) and data secrets; test when both change.

### 13.2. Don't

- Store `spring.cloud.vault.token` or real private keys in repositories, images, or command-line arguments.
- Store Vault URI/CA/role solely inside KV of the same Vault the client cannot reach yet.
- Let end users supply `vaultUri`/`authPath` via HTTP to steer connections.
- Dump the entire `Environment` into logs when errors happen.
- Enable `VAULT_SKIP_VERIFY`, skip hostname verification, or fall back to a root token after `403`.
- Use `spring.config.import=optional:vault://` to hide production errors when required secrets are missing.
- Assume every bean picks up KV updates immediately without refresh/recreate.

## 14. Testing Phase by Phase Instead of Just Asserting 200 OK

### 14.1. Unit testing the bootstrap contract

A small configuration helper helps fail early when required bootstrap values are missing:

```java
import java.net.URI;
import java.util.Objects;
import java.util.function.Function;

public record VaultBootstrap(URI uri, String authRole) {

    public VaultBootstrap {
        Objects.requireNonNull(uri, "uri");
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "Vault URI must use HTTPS");
        }
        if (authRole == null || authRole.isBlank()) {
            throw new IllegalArgumentException(
                "Vault authentication role is required");
        }
    }

    public static VaultBootstrap from(
            Function<String, String> environment) {

        String uriValue = environment.apply("VAULT_URI");
        if (uriValue == null || uriValue.isBlank()) {
            throw new IllegalStateException("Missing VAULT_URI");
        }
        return new VaultBootstrap(
            URI.create(uriValue),
            environment.apply("VAULT_K8S_ROLE"));
    }
}
```

This helper is **application-written validation logic**, not a Spring Vault API. Production code also needs hostname allowlist checks, clean null error messages, and truststore setup. Never log URI values if they could contain userinfo/credentials; ideally forbid URIs with `userInfo` or secret query parameters.

Sample JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class VaultBootstrapTest {

    @Test
    void readsConnectionSettingsFromDeploymentOnly() {
        Map<String, String> deploy = Map.of(
            "VAULT_URI", "https://vault.test.internal:8200",
            "VAULT_K8S_ROLE", "orders-test");

        VaultBootstrap bootstrap =
            VaultBootstrap.from(deploy::get);

        assertEquals("orders-test", bootstrap.authRole());
        assertEquals("vault.test.internal",
            bootstrap.uri().getHost());
    }

    @Test
    void rejectsHttpEndpoint() {
        Map<String, String> deploy = Map.of(
            "VAULT_URI", "http://vault.test.internal:8200",
            "VAULT_K8S_ROLE", "orders-test");

        assertThrows(IllegalArgumentException.class,
            () -> VaultBootstrap.from(deploy::get));
    }
}
```

This test verifies **bootstrap-layer constraints**; it does not prove a real Vault server is reachable or that KV policies are right. Never embed real passwords/secrets in assertion failures or snapshot tests.

### 14.2. Component testing property origin and precedence

Use Spring Test `MockEnvironment` or `StandardEnvironment` with simulated `MapPropertySource` instances. Create two sources:

```text
deployment-source:
  spring.cloud.vault.uri=https://vault.test.internal:8200
  spring.cloud.vault.authentication=KUBERNETES

vault-business-source:
  orders.remote-api-key=TEST_ONLY_VALUE
  orders.remote-url=https://example.test
```

Assertions to include:

1. Bootstrap keys come from the approved deployment source.
2. Business keys reside in a separate source with the proper prefix.
3. If the simulated Vault source improperly injects `spring.cloud.vault.uri`, validation/policy tests reject or warn; **never** use that value to initialize the Vault client.
4. When multiple sources share a business key, test expected precedence under your Boot version/import order.
5. Never log business secret values in test reports.

**Caution:** mock `PropertySource` entries only test how Java resolves keys, not real ConfigData bootstrapping order. You still need a Spring Boot + Spring Cloud Vault integration test to confirm real runtime precedence.

### 14.3. Integration testing with a test Vault

Use a test Vault (Testcontainers or dedicated test Vault server) and create an auth role/policy limited to test contexts:

1. Set up KV v2 at `secret` and write `secret/orders-service` with two dummy keys.
2. Supply test workload credentials outside Vault-backed property sources, such as a test-environment Kubernetes auth or a tightly scoped test token created by the fixture. If Testcontainers lacks a real Kubernetes TokenReview, pick a fixture-appropriate auth method; **never claim Kubernetes identity was tested** when it wasn't.
3. Have the app import `vault://` and assert `orders.remote-api-key` is present when beans are created.
4. Change `VAULT_URI` to an invalid address: fail **before** business beans activate.
5. Supply a wrong auth role: Vault login fails; assert the error differs from a missing-property error.
6. Let login succeed while removing `read` from `secret/data/orders-service` in ACL: import fails or mandatory secret key is missing depending on fail-fast.
7. Switch active profiles and Vault contexts: verify the right path is read without cross-environment leakage.
8. Update KV from version 1 to 2: verify startup snapshots do not mutate automatically without a refresh mechanism.
9. Clean up test-scoped tokens/secrets/mounts/containers only; never revoke prefixes on shared Vaults.

### 14.4. Matrix of key test cases

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| B1 | Missing Vault URI with no fallback | Bootstrap fails before loading secrets |
| B2 | Vault URI is HTTP or untrusted TLS | Disallowed in production; TLS error reported |
| B3 | Wrong Kubernetes role/mount | Login fails at the auth layer |
| B4 | Valid login yet KV policy lacks `read` | Business properties fail to load; error classified |
| B5 | KV key collides with `spring.cloud.vault.uri` | Schema/allowlist rejects or warns on misplaced key |
| B6 | KV context returns 404 | Fail-fast/required property per explicit policy |
| B7 | KV key has wrong prefix | Bean fails to bind; test identifies exact key |
| B8 | Distinct dev/prod profiles | Reads exact environment-specific context and policy |
| B9 | Vault unavailable | Bounded timeout/retry or fail-fast; never hangs indefinitely |
| B10 | KV changes after startup | Explicit refresh/recreate policy; do not assume beans auto-reload |
| B11 | Token expires while secret lease still has TTL | Distinguish session token lifecycle from secret lease lifecycle |
| B12 | Run 3 pods simultaneously | Each pod uses its own bootstrap identity rather than sharing one token |

## 15. Runbook: Reading Logs to Identify Which Configuration Layer Failed

```mermaid
flowchart TD
    S[App fails on startup or reading config] --> A{VAULT_URI/auth/TLS present from deployment?}
    A -->|No| B[Fix bootstrap config / identity source]
    A -->|Yes| C{Vault login succeeded?}
    C -->|No| D[Check TLS, network, auth mount, role, token]
    C -->|Yes| E{Authorized Vault context read?}
    E -->|No| F[Check KV mount/version, policy, profile/path]
    E -->|Yes| G{Property name/prefix/precedence right?}
    G -->|No| H[Check ConfigData imports and PropertySource origins]
    G -->|Yes| I{Consumer bound/refreshed data properly?}
    I -->|No| J[Check beans, caches, pools, and rotation]
    I -->|Yes| K[Config loaded and applied cleanly]
```

The runbook should separate **four signal classes**:

- **Bootstrap connection:** DNS/TLS/timeout on the Vault URI.
- **Authentication:** login, token renewal/re-login, auth role/policy.
- **ConfigData/KV:** paths, profiles, missing contexts, prefixes, precedence.
- **Consumer:** property binding, cache lifetime, credential rotation, pool/reload.

Monitoring can define custom metrics such as `vault_login_failures_total`, `vault_config_import_failures_total`, `business_settings_missing_total`, `secret_refresh_age_seconds`, and `secret_consumer_apply_failures_total`. These are **suggested metric names**, not guaranteed built-in metrics in Spring Cloud Vault.

## 16. Scenario Labs

### Lab A — Breaking a bootstrap dependency loop

1. Write a broken config: `spring.cloud.vault.uri=${company.vault.uri}` where `company.vault.uri` exists only in Vault KV.
2. Explain why ConfigData cannot reach Vault the first time.
3. Switch URI to `${VAULT_URI}` from deployment while keeping `orders.remote-api-key` in KV.
4. Restart the test app; confirm Vault login succeeds before the property source appears.
5. Remove `VAULT_URI` and verify early failure.

**Outcome:** clearly state the boundary between configuring the data source and data supplied by that source.

### Lab B — Verifying profiles and policies

1. Create contexts `secret/orders-service/dev` and `secret/orders-service/prod` with test keys.
2. Grant the dev workload read access only to dev and approved shared contexts.
3. Run with `SPRING_PROFILES_ACTIVE=dev` and the dev role: keys load.
4. Try reading the prod profile using the dev role: Vault must deny if policy forbids it.
5. Inspect config import paths and precedence rather than comparing raw values alone.

**Outcome:** understand that profiles select configuration while Vault ACLs enforce authorization boundaries.

### Lab C — Distinguishing runtime snapshots from refresh

1. Start the app with `orders.remote-api-key` version 1 in KV.
2. Verify bean binding succeeds.
3. Update KV to version 2 in Vault.
4. Observe existing beans do not change automatically.
5. Implement refresh/recreate or rolling restart; verify consumers pick up the new value without logging the API key.

**Outcome:** successfully loading a secret does not mean you have managed the lifecycle of its in-memory copies.

### Lab D — Testing Spring Vault core without ConfigData

1. Write `AbstractVaultConfiguration` using test `VAULT_URI`/credentials from external sources.
2. Inject `VaultOperations` and call `opsForKeyValue("secret", KV_2)`.
3. Verify the API read returns a DTO without automatically registering an `Environment` property source.
4. Run the same service with Spring Cloud Vault ConfigData in another test environment and compare.
5. Explain ownership across `SessionManager`, the Vault API, and the property-binding layer.

**Outcome:** distinguish "working with Vault" from "importing Vault as a Spring Boot configuration source."

## 17. Self-Assessment Questions

1. Why should `spring.cloud.vault.uri` never be stored solely inside a KV path that the client needs that URI to read?
2. Name at least five values belonging to **bootstrap connection** and three values belonging to **business config**.
3. How do Spring Vault core and Spring Cloud Vault ConfigData differ when bringing secrets into Spring `Environment`?
4. At which Spring Boot phase must `spring.config.import: "vault://"` be available? Why should it not be fetched from Vault?
5. If Vault login succeeds yet a bean lacks `orders.remote-api-key`, which layers must you inspect?
6. For KV v2, how do logical path `secret/orders-service` and policy path `secret/data/orders-service` relate?
7. When two property sources return the same key, why must you never guess "Vault always has highest priority"?
8. Why can a `@Value` bean still retain an old value after Vault KV has been updated?
9. Does `optional:vault://` guarantee ignoring all login/TLS/Vault 5xx errors?
10. Under what setting can Spring Cloud Vault skip a 404 context? What roles do `fail-fast` and required-property validation play?
11. Why does `spring.profiles.active` belong to bootstrap rather than business secrets?
12. Why must the Vault server's truststore exist before the first HTTPS login request?
13. Why should a Vault root token never be used to work around missing context policy errors?
14. When dynamic DB credentials rotate, is updating the property source alone enough for a pool to open new connections with the new credentials?
15. Which checks prove configuration was **applied in consumers**, not merely read from Vault?

## 18. Implementation Checklist

- [ ] Vault URI, namespace, TLS, auth method/mount/role, and workload identity source are ready **before ConfigData import**.
- [ ] No circular references: no KV data from Vault itself is required to determine how to connect to Vault.
- [ ] Bootstrap config contains no raw tokens/SecretIds/private keys in source code or container images.
- [ ] Workload authentication and Vault ACLs are scoped to the exact identity, KV contexts, and Transit/PKI paths.
- [ ] Clear choice between Spring Vault core and Spring Cloud Vault ConfigData, avoiding two conflicting management stacks.
- [ ] `spring.config.import`, app name, active profiles, and KV backend/context are configured from early sources and verified.
- [ ] Business KV keys have clear namespaces/prefixes/schemas and exclude keys that alter Vault bootstrap.
- [ ] Property source precedence is verified and Actuator/logs are protected against secret exposure.
- [ ] Fail-fast/required-property policy enforced for critical secrets; never use `optional` to mask failures.
- [ ] Timeouts, bounded retries, TLS hostname verification, and alerts for bootstrap/auth/config-data failures.
- [ ] Dedicated refresh/rotation mechanisms for KV snapshots, dynamic credentials, certificates, and consumers.
- [ ] Unit tests for bootstrap contracts, component tests for origin/precedence, and isolated Vault integration tests.
- [ ] Runbook distinguishing connection, auth, property-source, and consumer failures.

## 19. Summary and References

**Separating Vault connection configuration from Vault-provided configuration** is a dependency-ordering and security requirement, not just splitting two YAML files. **Bootstrap sources** tell the app how to reach Vault, trust TLS, and prove workload identity; **Vault** provides business secrets after authentication; **the application** is responsible for using those values safely and refreshing them when needed. Spring Cloud Vault provides ConfigData for early property-source loading; Spring Vault core provides `VaultTemplate` for explicit API operations. Whichever you choose, you must address secure introduction, ACL policies, property precedence, and consumer lifecycles.

Official references for version-specific details:

- [Spring Cloud Vault — Quick Start and connection config](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html)
- [Spring Cloud Vault — ConfigData API, locations, prefixes, and optional](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Authentication methods, Kubernetes auth](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [Spring Cloud Vault — Secret Backends, KV v1/v2 contexts](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html)
- [Spring Cloud Vault — Advanced Topics, Fail Fast, and Namespaces](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
- [Spring Vault — Authentication Methods and secure introduction](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [HashiCorp Vault — Authentication concepts](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — KV Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
