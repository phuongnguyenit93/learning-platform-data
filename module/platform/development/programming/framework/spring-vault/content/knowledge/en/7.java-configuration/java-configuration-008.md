# EnvironmentVaultConfiguration and the vault.* Property Group

In the **SPRING_VAULT** module, a Java application needs to specify the HashiCorp Vault address, the workload authentication mechanism, and TLS configuration before using `VaultTemplate` to read KV secrets or perform Transit encryption, PKI, token, and lease operations. In the **Java Configuration** chapter, writing a subclass of `AbstractVaultConfiguration` and manually implementing `vaultEndpoint()` and `clientAuthentication()` gives full control; however, many applications only need to vary configuration values across environments.

`EnvironmentVaultConfiguration` solves this scenario: it is a built-in configuration class in **Spring Vault** that uses Spring's `Environment` and standard property keys prefixed with **`vault.*`** to construct Vault components. Instead of writing custom Java code for every authentication method, you can provide the endpoint, TLS settings, and credentials via Spring's existing `PropertySource`s.

**Lesson goal:** import `EnvironmentVaultConfiguration`, understand `vault.uri`, `vault.authentication`, `vault.token`, `vault.app-role.*`, `vault.kubernetes.*`, and `vault.ssl.*`; verify with a KV v2 read; know when to fall back to custom Java configuration; and distinguish these keys from **Spring Cloud Vault** properties.

## 1. What Is EnvironmentVaultConfiguration?

`org.springframework.vault.config.EnvironmentVaultConfiguration` is a `@Configuration` class that **extends `AbstractVaultConfiguration`** and implements `ApplicationContextAware`. It reads properties from Spring's `Environment` to determine:

- **Vault endpoint:** the server the application connects to.
- **SSL/TLS:** key store, trust store, store types, enabled protocols, and cipher suites when needed.
- **Authentication:** selecting the method to obtain a Vault token.
- **Auth-method-specific parameters:** an existing token, AppRole RoleID/SecretID, Kubernetes role and ServiceAccount JWT path, or other options supported by the library version.

This class leverages `AbstractVaultConfiguration`'s infrastructure to register `VaultTemplate` and related components. You typically **import the built-in class** rather than subclassing it just to set `vault.uri` or `vault.token`.

~~~mermaid
flowchart LR
    A["Spring Environment<br/>application.yml, env vars,<br/>system properties"] --> B["EnvironmentVaultConfiguration"]
    B --> C["VaultEndpoint<br/>vault.uri"]
    B --> D["ClientAuthentication<br/>vault.authentication + options"]
    B --> E["TLS configuration<br/>vault.ssl.*"]
    C --> F["VaultTemplate + SessionManager"]
    D --> F
    E --> F
    F --> G["KV v2 / Transit / PKI"]
~~~

`Environment` combines multiple property sources according to Spring's precedence rules. For instance, an application might use `application-local.yml` on a developer machine, while production receives values from environment variables or a deployment configuration system. **This does not mean Vault grants permissions based on property names**: Vault policies still govern which API paths a token may access.

### Comparison with Manual Java Configuration

| Approach | What the application declares | Suitable when |
| --- | --- | --- |
| `AbstractVaultConfiguration` | Override `vaultEndpoint()` and `clientAuthentication()`, customize as needed | You want control over client construction or specialized authentication |
| `EnvironmentVaultConfiguration` | `@Import` and `vault.*` keys from `Environment` | Auth method is in the supported list and configuration is standard |
| Manual `@Bean VaultTemplate` | Custom endpoint/client/auth/session design | Specialized HTTP integration or multiple distinct Vault clients |
| Spring Cloud Vault Config | Starter, `spring.cloud.vault.*`, and property source loading mechanism | You want to bind Vault secrets as Spring Cloud application configuration sources |

**Choose only one primary infrastructure source** in your exercises. Importing `EnvironmentVaultConfiguration` alongside another `AbstractVaultConfiguration` subclass and Spring Cloud Vault auto-configuration can cause duplicate beans or cause services to inject the wrong `VaultTemplate`.

## 2. The Most Important vault.* Keys

The following keys are read by **`EnvironmentVaultConfiguration`**, not arbitrary keys invented by this lesson:

| Key | Example | Purpose |
| --- | --- | --- |
| `vault.uri` | `https://vault.internal:8200` | Base URL of the Vault server |
| `vault.authentication` | `TOKEN`, `APPROLE`, `KUBERNETES` | Selects the auth method; defaults to `TOKEN` if unspecified |
| `vault.token` | Value supplied at runtime | Existing token for `TOKEN`; also used in `CUBBYHOLE` cases |
| `vault.ssl.trust-store` | `file:/etc/vault/ca-truststore.jks` | Trust store resource when using a privately managed CA |
| `vault.ssl.trust-store-password` | Injected environment variable | Password to open the trust store if required |
| `vault.ssl.trust-store-type` | `jks` | Trust store type (e.g., JKS; depends on supported APIs/formats) |
| `vault.ssl.key-store` | `file:/etc/vault/client-keystore.jks` | Key store for client certificates when needed |
| `vault.ssl.key-store-password` | Value supplied at runtime | Key store password |
| `vault.ssl.key-store-type` | `jks` | Key store type |
| `vault.ssl.enabled-protocols` | `TLSv1.3,TLSv1.2` | Allowed TLS protocols |
| `vault.ssl.enabled-cipher-suites` | Specific cipher suite names | Restricts cipher suites when required by operational policy |

**Note:** `vault.uri` is the **server** URL, not `/v1/secret/data/...`. In `VaultTemplate`, the mount and secret path are passed at the business operation call site.

`vault.authentication` must be a value recognized by the **running library version**. Common choices in Spring Vault 4.1 include `TOKEN`, `APPROLE`, `AWS_EC2`, `AWS_IAM`, `AZURE`, `CERT`, `CUBBYHOLE`, and `KUBERNETES`. Older releases may also list `APPID`; never copy a value from documentation for another version without verifying it.

### Distinguishing vault.* from VAULT_ADDR/VAULT_TOKEN

The HashiCorp Vault CLI typically reads `VAULT_ADDR` and `VAULT_TOKEN`. However, **`vault.uri` and `vault.token` are the two keys expected by `EnvironmentVaultConfiguration`**. Do not assume `VAULT_ADDR` automatically maps to `vault.uri`.

In Spring Boot, you can map them explicitly:

~~~yaml
vault:
  uri: ${VAULT_ADDR}
  authentication: TOKEN
  token: ${VAULT_TOKEN}
~~~

When Spring Boot loads `application.yml`, `${VAULT_ADDR}` and `${VAULT_TOKEN}` pull values from the runtime environment. This is an **application-declared bridge**, not automatic translation of HashiCorp CLI variable names.

## 3. Importing the Built-In Configuration into a Java Application

For a Spring Boot application, you can place `@Import(EnvironmentVaultConfiguration.class)` directly on the main class:

~~~java
package com.example.vault;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;
import org.springframework.vault.config.EnvironmentVaultConfiguration;

@SpringBootApplication
@Import(EnvironmentVaultConfiguration.class)
public class VaultLearningApplication {

    public static void main(String[] args) {
        SpringApplication.run(VaultLearningApplication.class, args);
    }
}
~~~

That is all the Java code needed to **load the built-in Vault configuration**. Service classes can then inject `VaultTemplate` or the `VaultOperations` interface to call Vault APIs. There is no need to implement `vaultEndpoint()` and `clientAuthentication()` manually.

In a plain Spring Framework application not using Spring Boot's `application.yml` loader, you can register a properties `PropertySource` like this:

~~~java
package com.example.vault;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.PropertySource;
import org.springframework.vault.config.EnvironmentVaultConfiguration;

@Configuration
@PropertySource("classpath:vault.properties")
@Import(EnvironmentVaultConfiguration.class)
public class VaultImportConfiguration {
}
~~~

And the corresponding `vault.properties` file:

~~~properties
vault.uri=https://vault.internal:8200
vault.authentication=TOKEN
vault.token=placeholder-for-local-demo
~~~

The `@PropertySource` pattern is for when **you explicitly use a dedicated properties file**. In Spring Boot, `application.yml` or `application.properties` are already loaded by standard mechanisms, so `@PropertySource` is unnecessary just to load them. Also, standard `@PropertySource` **does not parse YAML** without a custom factory.

Never commit a `vault.properties` file containing real tokens. The demo token above is purely an illustrative string, not an active credential.

### Dependency

The example uses the core Spring Vault library:

~~~xml
<dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
</dependency>
~~~

This dependency omits `<version>` because the example assumes the project manages compatible versions via a BOM or `dependencyManagement`. If not, declare a version compatible with your project's Spring Framework/Spring Boot version. The Java code in this lesson uses Java 17 or later and Spring Boot components.

## 4. Local Token Configuration: Runnable Example

Start with the simplest case to observe the configuration in action. **Static tokens are strictly for labs**, not a production default.

### 4.1. Starting the Vault Dev Server

In the first terminal:

~~~bash
vault server -dev -dev-root-token-id=dev-only-token
~~~

In the second terminal (Bash):

~~~bash
export SPRING_PROFILES_ACTIVE=local
export VAULT_ADDR=http://127.0.0.1:8200
export VAULT_TOKEN=dev-only-token

vault kv put secret/demo/app apiKey=demo-key
vault kv get secret/demo/app
~~~

With PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:VAULT_ADDR = "http://127.0.0.1:8200"
$env:VAULT_TOKEN = "dev-only-token"

vault kv put secret/demo/app apiKey=demo-key
vault kv get secret/demo/app
~~~

A Vault dev server usually mounts `secret` as KV v2; if your practice environment was modified, check with `vault secrets list -detailed`. Creating the secret before starting the application helps distinguish "secret not found" errors from connection initialization errors.

### 4.2. The application-local.yml File

In `src/main/resources/application-local.yml`:

~~~yaml
vault:
  uri: ${VAULT_ADDR:http://127.0.0.1:8200}
  authentication: TOKEN
  token: ${VAULT_TOKEN}
~~~

When the `local` profile is active, Spring Boot loads these `vault.*` keys into `Environment`. `EnvironmentVaultConfiguration` uses them to construct the endpoint and `TokenAuthentication`.

**Why keep the fallback strictly in local?** `http://127.0.0.1:8200` points to a local Vault dev server. Leaving an HTTP fallback active in production could cause a deployment missing `VAULT_ADDR` to silently connect to the wrong target. In staging/production, require an explicit TLS endpoint with verified certificates.

`vault.token: ${VAULT_TOKEN}` requires a token at runtime. When switching to workload-based authentication, **do not leave behind demo tokens** or inadvertently leave `vault.authentication` set to `TOKEN`.

## 5. Reading KV v2 with VaultTemplate Created by EnvironmentVaultConfiguration

Create `DemoSecretReader.java` in a Spring Boot component-scanned package:

~~~java
package com.example.vault;

import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class DemoSecretReader {

    private final VaultOperations vault;

    public DemoSecretReader(VaultOperations vault) {
        this.vault = vault;
    }

    public boolean canReadSampleSecret() {
        VaultResponse response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("demo/app");

        Map<String, Object> data =
                response == null ? null : response.getData();

        return data != null
                && data.get("apiKey") instanceof String apiKey
                && !apiKey.isBlank();
    }
}
~~~

The `VaultTemplate` bean registered by the imported infrastructure implements `VaultOperations`, so the service only needs to inject the interface. `"secret"` is the mount, and `"demo/app"` is the relative path within the mount. Spring Vault constructs a KV v2 HTTP request equivalent to `GET /v1/secret/data/demo/app`; do not include `data/` in the `get(...)` argument.

You can add a verification bean inside `VaultLearningApplication`:

~~~java
@Bean
CommandLineRunner checkVault(DemoSecretReader reader) {
    return args -> {
        if (!reader.canReadSampleSecret()) {
            throw new IllegalStateException(
                    "KV v2 secret does not contain valid sample data");
        }
        System.out.println("Read KV v2 secret via EnvironmentVaultConfiguration successfully");
    };
}
~~~

This snippet is a **method inside the `@SpringBootApplication` class** and requires two imports:

~~~java
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
~~~

Expected output when running with dev Vault and the right token:

~~~text
Read KV v2 secret via EnvironmentVaultConfiguration successfully
~~~

Never log tokens, `apiKey`, or the entire `VaultResponse`. A successful read only verifies connectivity, authentication, policy, and data **at that moment**; it does not prove the token lasts forever or that Vault HA is configured.

## 6. Switching to AppRole Using vault.app-role.* Properties

AppRole suits workloads that can receive a **RoleID** and **SecretID** through a controlled credential distribution channel. Instead of handing a long-lived Vault token to the application, the workload uses these two inputs to **log in and obtain a Vault token**.

### 6.1. AppRole Configuration Keys

| Key | Example | Meaning |
| --- | --- | --- |
| `vault.authentication` | `APPROLE` | Selects AppRole auth |
| `vault.app-role.app-role-path` | `approle` | Auth mount name in Vault; default is usually `approle` |
| `vault.app-role.role-id` | Value provided at runtime | Vault AppRole RoleID |
| `vault.app-role.secret-id` | Value provided at runtime | SecretID when required by the role; optional depending on API |

Example `src/main/resources/application-approle.yml`:

~~~yaml
vault:
  uri: ${VAULT_ADDR}
  authentication: APPROLE
  app-role:
    app-role-path: ${VAULT_APPROLE_PATH:approle}
    role-id: ${VAULT_ROLE_ID}
    secret-id: ${VAULT_SECRET_ID}
~~~

These `VAULT_*` placeholders are **example environment variable conventions**; `EnvironmentVaultConfiguration` reads the resolved values under `vault.app-role.*`. SecretID must be delivered securely—never stored in Git or printed to stdout.

### 6.2. What Must Be Configured on the Vault Side

The application does not create an AppRole from a YAML file. A Vault administrator must enable the auth method, create the role, attach policies, and configure token/SecretID limits.

Logical flow:

~~~mermaid
sequenceDiagram
    participant Deploy as Deployment Platform
    participant App as Java Application
    participant Vault as Vault AppRole
    Deploy-->>App: RoleID and SecretID delivered securely
    App->>Vault: auth/approle/login
    Vault-->>App: Vault token with TTL and policies
    App->>Vault: Read KV v2 using token
    Vault-->>App: Secret or permission error
~~~

If a role is configured **not to require a SecretID**, `vault.app-role.secret-id` may be omitted, provided that complies with your organization's security policy; never disable SecretID just to "fix login errors" when the role genuinely requires it. Consider usage limits, TTLs, response wrapping, and rotation for SecretIDs.

**Key benefit of `EnvironmentVaultConfiguration`:** the Java service in section 5 does not change. You update configuration and ensure the Vault auth backend issues the right token. The service still uses `VaultOperations`.

## 7. Switching to Kubernetes Authentication Using vault.kubernetes.*

When a Java application runs inside Kubernetes, the standard authentication mechanism uses the Pod's **ServiceAccount JWT** to log into Vault. The workload does not need a static Vault token in its configuration files.

### 7.1. Kubernetes Keys

| Key | Example | Role |
| --- | --- | --- |
| `vault.authentication` | `KUBERNETES` | Selects Kubernetes auth |
| `vault.kubernetes.kubernetes-path` | `kubernetes` | Kubernetes auth mount in Vault |
| `vault.kubernetes.role` | `orders-reader` | Vault role bound to the workload |
| `vault.kubernetes.service-account-token-file` | `/var/run/secrets/kubernetes.io/serviceaccount/token` | Path to the JWT file mounted into the Pod |

Example `src/main/resources/application-kubernetes.yml`:

~~~yaml
vault:
  uri: ${VAULT_ADDR}
  authentication: KUBERNETES
  kubernetes:
    kubernetes-path: ${VAULT_K8S_AUTH_PATH:kubernetes}
    role: ${VAULT_K8S_ROLE}
    service-account-token-file: ${VAULT_K8S_JWT_FILE:/var/run/secrets/kubernetes.io/serviceaccount/token}
~~~

Activate the `kubernetes` profile and provide `VAULT_ADDR` as an HTTPS URL whose certificate the Pod trusts. The Vault role must bind the right ServiceAccount, namespace, and—when required—audience/issuer matching the JWT; these **are not created automatically by Java configuration**.

### 7.2. Authentication Flow

~~~mermaid
sequenceDiagram
    participant Pod as Java Pod
    participant K8s as Kubernetes
    participant Vault as Vault Kubernetes Auth
    K8s-->>Pod: Projected ServiceAccount JWT
    Pod->>Vault: auth/kubernetes/login (role, jwt)
    Vault->>Vault: Verify token, namespace, role
    Vault-->>Pod: Vault token
    Pod->>Vault: KV/Transit/PKI per policy
~~~

Typical failures include a missing JWT file, the Pod not mounting the token, a mismatched ServiceAccount, a namespace/role mismatch, or a JWT whose audience Vault rejects. **Changing `vault.uri` cannot fix a misconfigured role**. Even after login succeeds, the issued token still needs a policy permitting reads on the target path.

## 8. Other Authentication Groups and Limits of Property-Based Config

`EnvironmentVaultConfiguration` supports built-in methods depending on the release. Common groups include:

| Auth method | Example keys | Context |
| --- | --- | --- |
| `AWS_EC2` | `vault.aws-ec2.role`, `vault.aws-ec2.aws-ec2-path` | EC2 identity and Vault auth backend |
| `AWS_IAM` | `vault.aws-iam.role` | IAM identity of a workload on AWS |
| `AZURE` | `vault.azure-msi.role`, `vault.azure-msi.azure-path` | Managed identity on Azure |
| `CERT` | SSL key store/client certificate group; no separate auth-specific keys | Client certificate authentication |
| `CUBBYHOLE` | `vault.token` | Cases with an initial token and cubbyhole workflow |
| `APPROLE` | `vault.app-role.role-id`, `vault.app-role.secret-id` | Workloads with a RoleID/SecretID delivery channel |
| `KUBERNETES` | `vault.kubernetes.role`, `vault.kubernetes.service-account-token-file` | Pod/ServiceAccount JWT |

Older releases may mention `APPID`; consult the enum list for your exact library version. **Do not assume any arbitrary Vault auth method is automatically supported via a `vault.authentication` value.** Methods not supported by this class or requiring specialized integration may require extending `AbstractVaultConfiguration` and building `ClientAuthentication` manually.

Likewise, never use interactive user auth methods in place of workload identity just because they are easy to test on a laptop.

## 9. Configuring vault.ssl.* for Secure HTTPS Connections

In staging and production, use HTTPS with hostnames matching the certificate. When Vault uses a private CA or requires mTLS, `EnvironmentVaultConfiguration` provides SSL/TLS properties to supply stores and select protocols.

JKS trust store example:

~~~yaml
vault:
  uri: ${VAULT_ADDR}
  authentication: KUBERNETES
  kubernetes:
    role: ${VAULT_K8S_ROLE}
  ssl:
    trust-store: file:/etc/vault/ca-truststore.jks
    trust-store-type: jks
    trust-store-password: ${VAULT_TRUST_STORE_PASSWORD}
    enabled-protocols: TLSv1.3,TLSv1.2
~~~

The file `/etc/vault/ca-truststore.jks` must exist on the **container or host filesystem where Java runs**. The trust store password is provided by the deployment platform; never commit it to the repository.

If client-certificate authentication is needed, you can add:

~~~yaml
vault:
  authentication: CERT
  ssl:
    key-store: file:/etc/vault/client-keystore.jks
    key-store-type: jks
    key-store-password: ${VAULT_KEY_STORE_PASSWORD}
    trust-store: file:/etc/vault/ca-truststore.jks
    trust-store-type: jks
    trust-store-password: ${VAULT_TRUST_STORE_PASSWORD}
~~~

This is a **YAML snippet illustrating CERT-related properties**; you still need a valid `vault.uri` and matching Vault cert auth backend configuration. `CERT` auth differs from merely **trusting the Vault server's certificate**: one presents a client certificate to authenticate, while the other verifies the server to secure the transport.

Key principles:

1. `vault.ssl.trust-store` establishes trust in the CA/server certificate; it does not grant workload policies.
2. `vault.ssl.key-store` can hold a client private key/certificate and must be carefully protected.
3. `vault.ssl.enabled-protocols`/`enabled-cipher-suites` must align with your Vault infrastructure; misconfiguration breaks the TLS handshake.
4. `vault.uri` must use `https://` to initiate TLS; never enable plaintext HTTP in staging/prod to "fix" certificate errors.
5. You can rely on the standard JVM trust store if the certificate chain is already trusted; not every environment needs custom `vault.ssl.*` properties.
6. The proper property name is **`vault.ssl.trust-store-type`**; some older Javadocs had a typo in the description of this field, so cross-check with the Spring Vault Reference and your exact version's API.

## 10. Distinguishing vault.* from spring.cloud.vault.*

This is a common configuration mistake when a project references both **Spring Vault** and **Spring Cloud Vault**.

| Characteristic | Spring Vault `EnvironmentVaultConfiguration` | Spring Cloud Vault Config |
| --- | --- | --- |
| Endpoint config | `vault.uri` | `spring.cloud.vault.uri` or host/port/scheme |
| Authentication | `vault.authentication` | `spring.cloud.vault.authentication` per starter/version |
| Existing token | `vault.token` | `spring.cloud.vault.token` |
| Activation mechanism | `@Import(EnvironmentVaultConfiguration.class)` | Auto-configuration/starter and Cloud Vault config import |
| Primary purpose | Creates infrastructure for `VaultTemplate` | Loads Vault secrets as configuration property sources and integrates with Boot |
| Lifecycle control | Via the created Spring Vault infrastructure | Via auto-config and lifecycle of the active integration |

**Do not replace `vault.*` with `spring.cloud.vault.*` in the `@Import` example** and assume the two key groups are interchangeable. Likewise, setting `vault.uri` does not ensure Spring Cloud Vault will read it if the starter expects `spring.cloud.vault.uri`.

If the project already uses Spring Cloud Vault and `spring.config.import=vault://`, evaluate carefully before adding `EnvironmentVaultConfiguration`: duplicate `VaultTemplate` beans or two separate auth configurations may arise. If intentionally using both for a specialized reason, define explicit bean names and qualifiers instead of guessing precedence.

## 11. Policies, Tokens/Sessions, and Leases Still Require Separate Design

The `vault.*` properties select the endpoint and authentication method; **they do not grant permissions inside Vault**.

For KV v2 at mount `secret` and path `demo/app`, the minimal read policy is:

~~~hcl
path "secret/data/demo/app" {
  capabilities = ["read"]
}
~~~

Tokens issued via `TOKEN`, AppRole, or Kubernetes auth must carry this policy (or an equivalent policy authorized by an administrator). If a token is valid but lacks permission, requests still fail with `403 permission denied`.

Distinguish the lifecycles:

- **`ClientAuthentication`:** chooses how to log in or supply a token. `EnvironmentVaultConfiguration` instantiates the implementation based on properties.
- **`SessionManager`:** supplies tokens to requests and manages lifecycle per its implementation. Since the environment configuration class extends `AbstractVaultConfiguration`, it uses Spring Vault's session infrastructure; renewable tokens can be managed for renewal when Vault and the auth method permit.
- **Static tokens:** `vault.token` does not automatically turn into a re-login mechanism. Revoked or TTL-expired tokens must be re-provisioned via deployment processes.
- **Secret leases:** dynamic credentials (such as dynamic database secrets) have their own leases; static KV reads do not create a new secret lease on every read. Tracking leases requires `SecretLeaseContainer` or dedicated rotation handling.
- **Transit/PKI:** accessing these engines also uses authentication and Vault policies, though with distinct API paths and resource lifecycles; do not treat `vault.authentication` as permission to call Transit or PKI.

**Production operations:** prefer workload-identity auth, grant least privilege, set sensible TTLs, monitor renewals/revocations, and test temporary Vault unavailability.

## 12. Troubleshooting Configuration and Connectivity Errors

| Symptom | Common cause | How to check |
| --- | --- | --- |
| No `VaultOperations`/`VaultTemplate` bean | `EnvironmentVaultConfiguration` not imported or configuration not loaded by Spring | Verify `@Import` and component scanning |
| Cannot resolve `VAULT_ADDR` | Placeholder in YAML has no value supplied | Inspect the effective `Environment` of the Java process |
| Missing token with `vault.authentication=TOKEN` | `vault.token` absent, broken placeholder, or blank token | Supply the right token at runtime; never default to a root token |
| AppRole login fails | Wrong RoleID/SecretID, expired, or different auth mount | Check `vault.app-role.*` and the actual Vault role |
| Kubernetes login error | Missing/invalid ServiceAccount token file, role/namespace/audience mismatch | Inspect the Pod's JWT and the Vault Kubernetes auth role |
| `SSLHandshakeException` or PKIX | Wrong CA/trust store, hostname, or TLS protocol | Fix `vault.ssl.*` and trust chain; never disable TLS |
| Timeout, connection refused | DNS, port, network, or Vault not running | Check `vault.uri` from inside the right pod/container |
| HTTP 401/403 | Invalid or revoked token, or missing policy | Check auth backend, token status, and request path |
| HTTP 404, null response | Wrong mount/path, `KV_1`/`KV_2` mismatch, or wrong namespace | Verify `secret`, `demo/app`, and KV v2 backend |
| Two `VaultTemplate` beans | Importing `EnvironmentVaultConfiguration` alongside another config | Remove duplicate configuration or use explicit qualifiers |
| Switched profiles yet still hits wrong Vault | Higher-precedence property source overrides URI | Inspect the final `vault.uri` value, not just one YAML file |
| Reads succeed initially then fail | Token expired, revoked, or renew/re-login failed | Inspect session/token lifecycle |

**Never conclude a service has permission just because CLI reads succeed with a root token.** Test with the exact auth role/token used by the Java workload. In logs, record only error types, status codes, and non-sensitive context; avoid printing `vault.token`, JWTs, SecretIDs, or secret values.

### Logical Isolation Order

~~~mermaid
flowchart TD
    A["Vault read failed"] --> B{"Does Spring have VaultTemplate?"}
    B -- "No" --> C["Check @Import and duplicate beans"]
    B -- "Yes" --> D{"HTTP/TLS connection succeeds?"}
    D -- "No" --> E["vault.uri, DNS, network, vault.ssl.*"]
    D -- "Yes" --> F{"Login/token valid?"}
    F -- "No" --> G["vault.authentication and auth-specific keys"]
    F -- "Yes" --> H{"Policy allows path?"}
    H -- "No" --> I["Role, token policy, KV v2 path"]
    H -- "Yes" --> J["Check mount, version, secret data"]
~~~

This diagram guides diagnosis; it is not a rule that a given HTTP status code uniquely pinpoints a single cause.

## 13. Integration Testing and Observability

A unit test mocking `VaultOperations` only verifies Java response-parsing logic; to prove `EnvironmentVaultConfiguration` truly works, load a Spring Context with effective properties against a live Vault instance.

| Test case | What to verify |
| --- | --- |
| `@Import` + local profile | `VaultOperations` is injected and reads KV v2 successfully |
| Missing `vault.uri`/`VAULT_ADDR` | Clear config or connection failure; does not silently fall back to production |
| `vault.authentication=TOKEN`, wrong token | Request rejected by Vault; does not synthesize a fake secret |
| `APPROLE` with valid credentials | Login receives token bound to expected role/policy |
| `APPROLE` wrong or expired SecretID | Login fails observably |
| `KUBERNETES` with valid JWT/role | Workload logs in via the right ServiceAccount |
| `KUBERNETES` wrong namespace/audience | Login is rejected |
| Valid CA trust store | HTTPS connects with hostname verification still enabled |
| Invalid trust store | Handshake fails; never "fixed" by switching to HTTP |
| Valid KV v2 path and policy | Reads valid `apiKey` |
| KV v2 policy missing `read` | Returns permission error; not confused with 404 |
| Token hits TTL or Vault unavailable | Renew/re-login/timeout behavior matches design |
| Spring Cloud Vault present alongside `@Import` | No duplicate configuration or ambiguous beans |

You can use a Vault dev/test container for TOKEN and AppRole tests. Testing Kubernetes auth requires a cluster or test setup capable of verifying JWTs properly, not merely mocking an arbitrary `jwt` string.

For observability, collect Vault call latency, connection/TLS error rates, login failures, HTTP 4xx/5xx counts, and token renewal status. Vault audit logs help investigate identities and policies within authorized boundaries. **Never export tokens, AppRole SecretIDs, JWTs, PKI private keys, Transit key material, or KV contents into logs, traces, or metric labels.**

## 14. Practice Questions

1. How does `EnvironmentVaultConfiguration` differ from `AbstractVaultConfiguration`? When should you use each?
2. What are the roles of `vault.uri`, `vault.authentication`, and `vault.token`? Why must the default `TOKEN` value for `vault.authentication` be controlled?
3. When the CLI has `VAULT_ADDR`, what ensures `EnvironmentVaultConfiguration` reads the right `vault.uri`?
4. Why does Spring Boot normally not require `@PropertySource` to load `application.yml`?
5. For AppRole, list three keys to set besides `vault.uri` and explain the meaning of SecretID.
6. In Kubernetes auth, which file provides the JWT, and why is setting `vault.kubernetes.role` alone insufficient?
7. How do `vault.ssl.trust-store` and `vault.ssl.key-store` differ?
8. If Spring Cloud Vault already uses `spring.cloud.vault.*`, what risks come with also importing `EnvironmentVaultConfiguration`?
9. Can a token with `read` on KV v1 path `secret/demo/app` automatically read KV v2 path `secret/data/demo/app`?
10. If `vault.uri` is correct, why can a request still return 403 or a TLS error?
11. Does reading a static KV secret automatically create a new secret lease per request? Does the token used to read KV have a TTL?
12. How do you test real AppRole/Kubernetes configuration instead of only mocking `ClientAuthentication`?

**Expected outcome:** you can import `EnvironmentVaultConfiguration`, select the right `vault.*` keys for endpoints, TLS, and workload authentication, read KV v2 secrets with `VaultTemplate`, separate Spring Vault configuration from `spring.cloud.vault.*`, and troubleshoot errors across the endpoint/authentication/policy/data layers. This lays the groundwork for expanding SPRING_VAULT to token/lease lifecycles, Transit encryption, PKI, observability, and integration testing.

### Official Documentation

- [Spring Vault Reference: Using EnvironmentVaultConfiguration](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html#vault.core.template.environment)
- [Javadoc: EnvironmentVaultConfiguration (Spring Vault 4.1)](https://docs.spring.io/spring-vault/reference/4.1/api/java/org/springframework/vault/config/EnvironmentVaultConfiguration.html)
- [Spring Vault Reference: Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Cloud Vault Reference: Quick Start](https://docs.spring.io/spring-cloud-vault/reference/5.0/quickstart.html)
