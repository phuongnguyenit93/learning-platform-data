# Separating Configuration Between Local Development, Testing, and Deployment

## 1. Practice Objectives

In a Java application using **Spring Vault**, the exact same **VaultTemplate** call can read KV v2, use Transit encryption, or request PKI certificates across multiple environments. However, the Vault address, workload authentication method, authorization policies, mounts, and TLS trust setup normally differ across **local development**, **integration testing**, and **real deployment**. If those values get mixed together, a test run might read real secrets, a production app might fall back to a dev root token, or a build artifact might end up embedding sensitive credentials.

This lesson belongs to the **Practice Environment** chapter and focuses on designing configuration boundaries so you can switch environments without changing business code. The core questions are **who is running the application, which Vault it connects to, what permissions it receives, and where trust configuration comes from**.

By the end of this lesson, learners will be able to:

1. Build a configuration matrix for local development, test/CI, staging, and production.
2. Distinguish **non-sensitive configuration**, **login credentials**, and **Vault-managed secret values**.
3. Separate Spring Boot profiles, environment variables, and workload-based credential delivery without hardcoding tokens.
4. Configure the right endpoint, KV v2 mount, logical key, CA/truststore, and policies for each environment.
5. Isolate Vault for integration tests, verifying permissions and token/lease lifecycles.
6. Establish safeguards that prevent applications or pipelines from accidentally connecting to the wrong Vault and execute controlled rollouts/rollbacks.

**Safety scope:** All example addresses and values are mock data. Fixed root tokens, Vault dev mode, and HTTP are strictly for local/CI labs. Never store tokens, AppRole secret IDs, private keys, or real data inside repository YAML files, JARs, logs, or screenshots.

## 2. Three Layers to Separate

When talking about "Vault configuration," distinguish three layers:

| Layer | Examples | Where it should be managed |
| --- | --- | --- |
| **Connection and routing configuration** | Vault URL, KV v2 mount, logical key, timeouts, auth method name, truststore location | Spring profiles, environment variables, deployment manifests |
| **Workload authentication credentials** | Short-lived client token, AppRole secret ID, Kubernetes service account JWT, mTLS client certificate if used | Deployment platform, identity provider, secure credential delivery channel |
| **Sensitive business data** | DB passwords, API keys, sensitive settings, encryption keys held by Transit | Vault secrets engines, with dedicated policies and lifecycles |

For example, **VAULT_ADDR** is a service address, not inherently secret; **VAULT_TOKEN** is a credential and must be protected. **database.password** read from KV is sensitive business data and should never be fetched ahead of time and written back into **application-prod.yml** in the repository.

Recommended flow diagram:

~~~mermaid
flowchart TB
    Code["Single Java codebase<br/>Spring Vault / VaultTemplate"]
    Local["local profile<br/>Vault dev 127.0.0.1"]
    CI["it profile<br/>Ephemeral Vault container"]
    Stage["staging profile<br/>Vault staging HTTPS"]
    Prod["prod profile<br/>Vault production HTTPS"]
    Code --> Local
    Code --> CI
    Code --> Stage
    Code --> Prod
    Local --> LAuth["Restricted lab token"]
    CI --> IAuth["Short-lived test credential"]
    Stage --> SAuth["Staging identity + staging policy"]
    Prod --> PAuth["Workload identity + production policy"]
~~~

The code handling **KV v2**, **Transit**, **PKI**, and error outcomes can stay identical; environmental differences belong to connection settings, identity, permissions, and the resources that identity is allowed to touch.

## 3. Matrix for Local, Testing, and Deployment

### 3.1. Choosing Boundaries by Environment

| Property | Personal machine (**local**) | Integration/CI (**it**) | Staging | Production (**prod**) |
| --- | --- | --- | --- | --- |
| Vault server | Local Docker dev Vault | Ephemeral Vault container per test run | Non-dev staging Vault | Non-dev production Vault |
| Example address | **http://127.0.0.1:8200** | Host + random port assigned by test container | **https://vault-stg.example.invalid** | **https://vault-prod.example.invalid** |
| KV v2 mount | **lab-kv/** | **ci-kv/** | **apps-kv/** in staging Vault | **apps-kv/** in production Vault |
| Logical key | **apps/orders/config** | **apps/orders/config** | **apps/orders/config** | **apps/orders/config** |
| Authentication | Restricted test token; can practice AppRole | Fresh test token/role per suite | Suitable AppRole/Kubernetes/JWT/cloud auth | Dedicated provisioned workload identity |
| Policy | Least privilege for demo app | Dedicated test policy | Staging policy | Production policy |
| TLS | HTTP on loopback only | May use HTTP in isolated container; test TLS separately when needed | HTTPS, CA and SAN verified | HTTPS, CA and SAN verified |
| Data | Mock values, easy to re-seed | Synthetic data, recreated via bootstrap | Dedicated staging secrets | Real managed and rotated secrets |
| Lifecycle | Recreated freely per exercise | Created and cleaned up automatically per test run | Operated with change control | HA, backup/restore, audit, alerting |
| Result on bad credential | Fail with guidance to issue lab token | Test fails with clear cause | Fail closed; notify ops | Fail closed; never fall back to local |

**example.invalid** is a placeholder domain, not a live server. In real deployments, replace it with internal DNS and a certificate carrying matching SANs. The table above uses two separate Vault servers for staging and production; having the same mount name **apps-kv/** does not mean they share data when located on separate clusters.

### 3.2. Isolation by Cluster, Namespace, or Mount

Common isolation strategies:

- **Dedicated Vault clusters:** production and staging run independent Vault backends; clear operational boundary, suited where strong isolation is required.
- **Vault namespaces**, if supported by your edition/version and infrastructure: separate paths and administration by namespace; remember to include the namespace in client configuration.
- **Separate mounts and policies within one Vault:** convenient for experimenting with **lab-kv/** and **ci-kv/**, yet they share the same underlying infrastructure boundary; never assume this equals separate-cluster isolation.

Do not assume prefixing a logical key with **prod/** is enough to protect data. Real boundaries depend on mounts, Vault namespaces/clusters, identities, and policies. Even more importantly, tests must have **no production credentials or network routes** unless strictly justified.

### 3.3. Keeping Logical Keys Stable, Separating Targets via Config

A test-friendly design keeps the logical key **apps/orders/config** constant across environments while selecting mount/cluster from configuration:

~~~text
local:   http://127.0.0.1:8200    + lab-kv  + apps/orders/config
it:      testcontainer:random-port + ci-kv   + apps/orders/config
stage:   https://vault-stg...      + apps-kv + apps/orders/config
prod:    https://vault-prod...     + apps-kv + apps/orders/config
~~~

In KV v2, the CLI command:

~~~bash
vault kv get -mount=lab-kv apps/orders/config
~~~

maps to the API **GET /v1/lab-kv/data/apps/orders/config**. If CI uses mount **ci-kv/**, the endpoint becomes **/v1/ci-kv/data/apps/orders/config**. The CI token's policy must also point to **ci-kv/data/**. Spring Vault does not rewrite policies automatically when a profile swaps the mount name.

## 4. Structuring Spring Boot Files

To avoid stuffing every environment into one file, organize resources as:

~~~text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-it.yml
├── application-staging.yml
└── application-prod.yml
src/test/
└── ... test bootstrap and assertions ...
~~~

**application.yml** holds shared non-sensitive defaults; profile files contain only needed overrides. The **it** profile convention is an optional project-defined name. The examples below use a custom **training.vault** namespace that the application binds into its client; **these are not properties automatically read by Spring Vault**.

### 4.1. `application.yml`: Shared Conventions

~~~yaml
spring:
  application:
    name: orders-api

training:
  vault:
    config-key: apps/orders/config
    connect-timeout: 3s
    read-timeout: 5s
~~~

Keep the logical key stable and set timeouts according to observability needs and wait budgets. Never put real tokens or passwords here. **connect-timeout** and **read-timeout** are also custom keys here: for them to take effect, you must wire them into Spring Vault's HTTP client in Java configuration—merely declaring YAML keys does not configure timeouts automatically.

### 4.2. `application-local.yml`: Personal Vault

~~~yaml
training:
  vault:
    uri: ${APP_VAULT_URI:http://127.0.0.1:8200}
    mount: lab-kv
    auth-kind: token
~~~

Run locally with **SPRING_PROFILES_ACTIVE=local** or the corresponding profile flag. A default loopback address is convenient for learning. The credential for reading KV lives in the **APP_VAULT_TOKEN** environment variable, not in YAML. The root token is for bootstrapping; the local app must use a policy-restricted token.

### 4.3. `application-it.yml`: Test Container Supplied by the Suite

~~~yaml
training:
  vault:
    uri: ${APP_VAULT_URI}
    mount: ci-kv
    auth-kind: token
~~~

**No default address** for the integration profile: the test framework must launch a temporary Vault, retrieve the **exact mapped host/port**, and supply **APP_VAULT_URI** and a test token. Do not fall back to **http://127.0.0.1:8200**, because CI could accidentally connect to a local Vault left running on a shared runner.

### 4.4. `application-staging.yml`

~~~yaml
training:
  vault:
    uri: ${APP_VAULT_URI}
    mount: apps-kv
    auth-kind: workload
    expected-environment: staging
~~~

### 4.5. `application-prod.yml`

~~~yaml
training:
  vault:
    uri: ${APP_VAULT_URI}
    mount: apps-kv
    auth-kind: workload
    expected-environment: production
~~~

Both deployment profiles **require** the deployment platform to supply the URI and perform workload authentication. Neither template hardcodes **APP_VAULT_TOKEN** or an AppRole secret ID. **auth-kind** and **expected-environment** here are application-level metadata used to select adapters and run startup checks: they provide no security value unless your program reads and enforces them.

A proper deployment setup should ensure:

- **APP_VAULT_URI** is managed by the deployment environment and matches the TLS hostname.
- Credentials come from the workload identity system, never from build artifacts.
- Vault policies restrict access to only required mounts and endpoints.
- Java has a truststore containing the appropriate CA, validates SANs, and never disables TLS checks.
- Missing environment variables or auth configuration cause startup to fail with a clear message.

### 4.6. Profile Activation and Override Precedence

On a personal machine:

~~~bash
# Bash / zsh: use a test token issued by the lab Vault
export SPRING_PROFILES_ACTIVE=local
export APP_VAULT_TOKEN="<local-read-only-token>"
./gradlew bootRun
~~~

On PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:APP_VAULT_TOKEN = "<local-read-only-token>"
./gradlew.bat bootRun
~~~

The Gradle commands only illustrate how a **learner** runs an app with the Spring Boot Gradle plugin; if your project uses Maven or lacks a Gradle wrapper, use your project's build tool. None of the commands here represent commands executed in a documentation build environment.

Spring Boot merges configuration from many sources; profile-specific files, environment variables, and launch arguments follow the externalized configuration precedence rules of your Spring Boot version. Therefore, **inspect effective values** rather than reading one YAML file and assuming the outcome. Avoid setting the same key across too many layers without clear ownership.

Never set **spring.profiles.active** inside a profile-specific file to activate itself. Profiles should be chosen from the runtime environment, test annotations, or controlled deployment config. For production, block combining **local** and **prod** profiles if doing so could produce inconsistent configuration.

## 5. Separating Vault Connectivity from Secret Retrieval

An application should maintain clear boundaries between:

1. **Environment adapter**: builds the Vault client with the current environment's endpoint, TLS trust, and authentication.
2. **Domain adapter/repository**: calls KV/Transit/PKI on configured mounts and keys.
3. **Business code**: consumes validated data without knowing URLs, tokens, or auth mount names.

Example separation of responsibilities:

~~~mermaid
flowchart TB
    P["Spring profile + deployment config"] --> C["Vault client configuration"]
    Id["Workload identity / test token"] --> C
    TLS["CA trust / HTTPS"] --> C
    C --> T["VaultTemplate"]
    T --> KV["KV v2 reader<br/>mount + logical key"]
    T --> TR["Transit adapter<br/>encrypt/decrypt policy"]
    T --> PKI["PKI adapter<br/>issue role + renewal plan"]
    KV --> Service["Orders service"]
    TR --> Service
    PKI --> Service
~~~

Avoid letting every service assemble **https://.../v1/...** URLs, read raw environment variables, and store tokens on its own. If each layer knows about root tokens or picks endpoints independently, promoting from staging to production easily introduces configuration drift. **VaultTemplate** should receive a consistent authentication/session manager; domain adapters only need the relevant operations and mounts.

This also lets you swap local token auth for AppRole/Kubernetes/JWT in deployment without touching the code that reads **apps/orders/config**. Policies and roles remain governed by Vault and are never automatically widened based on the active Spring profile name.

## 6. Configuring Spring Vault Core per Environment

### 6.1. Local and Integration-Test Adapter

With compatible **org.springframework.vault:spring-vault-core** and **Spring Boot** dependencies, you can define a **VaultTemplate** exclusively for the **local** or **it** profile. In those two profiles, a dedicated token is passed via the **APP_VAULT_TOKEN** environment variable:

~~~java
import java.net.URI;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration
@Profile({"local", "it"})
public class LabVaultClientConfiguration {

    @Bean
    VaultTemplate vaultTemplate(
            @Value("${training.vault.uri}") String vaultUri) {

        String token = System.getenv("APP_VAULT_TOKEN");
        if (token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "APP_VAULT_TOKEN must be supplied for local/it");
        }
        if (vaultUri == null || vaultUri.isBlank()) {
            throw new IllegalStateException(
                    "training.vault.uri must be configured");
        }

        return new VaultTemplate(
                VaultEndpoint.from(URI.create(vaultUri)),
                new TokenAuthentication(token));
    }
}
~~~

This explicitly connects **training.vault.uri** from YAML to Spring Vault Core. The class is scoped with **@Profile({"local", "it"})**, so there is no fallback to a lab token when production is active. For deployments, provide **a separate `VaultTemplate` bean** using workload authentication and a proper TLS HTTP client; do not copy this class and rename the profile to prod.

For long-running applications, direct **TokenAuthentication** is only a basic illustration. Tokens have TTLs, can be revoked, and may require renewal or re-login. **Spring Vault SessionManager** and a **ClientAuthentication** matching your chosen auth method are responsible for designing the session lifecycle.

### 6.2. Environment-Agnostic Secret Reader Adapter

Business-facing adapters can read mount/key from configuration and use the injected `VaultTemplate`:

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Component
public class OrdersConfigReader {
    private final VaultTemplate vaultTemplate;
    private final String mount;
    private final String key;

    public OrdersConfigReader(
            VaultTemplate vaultTemplate,
            @Value("${training.vault.mount}") String mount,
            @Value("${training.vault.config-key}") String key) {
        this.vaultTemplate = vaultTemplate;
        this.mount = mount;
        this.key = key;
    }

    public Map<String, Object> load() {
        Versioned<Map<String, Object>> result = vaultTemplate
                .opsForVersionedKeyValue(mount)
                .get(key);
        if (result == null || result.getData() == null) {
            throw new IllegalStateException("Vault config was not found");
        }
        // Returns data for downstream logic; do not write data to logs.
        return result.getData();
    }
}
~~~

Locally, the class reads **lab-kv/data/apps/orders/config**; in CI, if the **it** profile specifies **ci-kv**, the call reads **ci-kv/data/apps/orders/config**. The key name does not change and business code never needs to know what token is in use.

If an application uses only **Spring Vault Core**, **spring.cloud.vault.*** properties do not automatically configure Spring Vault Core, and **training.vault.*** properties do not create beans on their own. **Spring Cloud Vault** is a separate integration that can automatically load properties from Vault when its starter and corresponding configuration are added (such as **spring.config.import=vault://** on supported versions). Pick one primary configuration mechanism per role, check the documentation for your Spring Cloud Vault version, and avoid having both manual `VaultTemplate` KV reads and property imports accidentally reading the same keys with unclear precedence.

### 6.3. Staging/Production Adapter Needs Workload Authentication

In deployment environments, how **ClientAuthentication** is constructed varies by platform:

| Runtime environment | Suitable method to consider | Input credential | Lifecycle notes |
| --- | --- | --- | --- |
| VM or workload without another identity provider | **AppRole** | Securely delivered **role_id** and **secret_id** | Secret ID has TTL/use limits; needs re-issuance workflow |
| Kubernetes | **Kubernetes auth** or suitable JWT auth | Pod service account token / JWT | Watch audience, rotation, role binding, and auth mount |
| AWS/Azure/GCP | Cloud platform auth method | Workload identity / metadata / signed proof | Avoid static access keys when workload identity suffices |
| Mock test suite | Short-lived token | Fresh token from test fixture | Tear down token and container when suite finishes |

AppRole, Kubernetes, and cloud auth all share the same ultimate goal: **obtaining a client token with appropriate policies**. Keep **data read**, **Transit encrypt/decrypt**, and **PKI issue** policies independent of the authentication method; changing the auth method does not automatically grant extra permissions.

Never implement fallback logic like "if AppRole/Kubernetes login fails, use the lab root token"—that is a security design flaw. Missing credentials, CA failures, or failed logins must be reported accurately, retried within bounds when appropriate, and block the app from serving secret-dependent features until authentication succeeds.

## 7. Bootstrapping KV v2 and Policies per Environment

### 7.1. Seeding Local Data with Lab Admin Privileges

On a local dev Vault containing only mock data, an administrator can create mounts and secrets via the Vault CLI:

~~~bash
# Initialize only when mount does not exist; do not re-run enable.
vault secrets enable -path=lab-kv kv-v2

vault kv put -mount=lab-kv apps/orders/config \
  app_name=orders-api \
  jdbc_url=jdbc:postgresql://127.0.0.1:5432/orders_lab \
  db_password=demo-only

vault kv get -mount=lab-kv apps/orders/config
~~~

These sample commands assume the Vault CLI already has **VAULT_ADDR** and lab admin privileges; if the CLI runs inside Docker, prefix with **docker compose exec** accordingly. Never pass real secrets in the CLI because commands can end up in shell history or logs. With KV v2, **kv put** adds a new version if the key already exists.

Read-only policy for **orders-api** locally:

~~~hcl
path "lab-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

CI policy must target its **dedicated mount**:

~~~hcl
path "ci-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

Production policy on the production Vault:

~~~hcl
path "apps-kv/data/apps/orders/config" {
  capabilities = ["read"]
}
~~~

**Do not use mount-wide wildcards just to silence a 403 error.** For instance, do not grant **path "apps-kv/*"** to every app, because KV v2 separates data endpoints, metadata, version deletion, and administrative actions. Policies must grant exact capabilities (e.g., **read** on **data/**; **list** on **metadata/** only if listing is needed).

### 7.2. Transit and PKI Also Need Environment Boundaries

When an application uses Transit encryption or PKI, define **mounts** and **roles/keys** per environment. For example:

| Capability | Local | CI | Production |
| --- | --- | --- | --- |
| Transit encrypt | **lab-transit/encrypt/orders** | **ci-transit/encrypt/orders** | **transit/encrypt/orders** |
| Transit decrypt | Grant only to components needing decryption | Test with dedicated policy to verify denial | Policy independent from encrypt |
| PKI issue | **lab-pki/issue/lab-server** | **ci-pki/issue/test-server** | **pki/issue/orders-service** |

These mounts, keys, and roles are **design conventions**—they do not exist automatically. Administrators must create the engines, keys, or PKI roles before testing; PKI roles restrict domains and TTLs, while policies grant permission to call the **issue/** endpoint. Avoid sharing production CAs and PKI private keys with tests, and never copy real ciphertexts/credentials into mock fixtures where they could be mistaken for fake data.

With Transit, keys are managed inside Vault; identical key names on two separate Vaults do **not** imply identical key material. Ciphertext encrypted in staging normally cannot be decrypted in production; therefore encrypted data, key management, and backups must be planned together during migrations.

### 7.3. Test Data Setup Permissions Must Differ from App Permissions

A CI run typically has two phases:

1. **Bootstrap:** uses elevated privileges *inside the test Vault container* to enable mounts, create policies, write mock data, and issue the test token.
2. **Execute:** the application under test uses the policy-restricted token to verify both allowed and denied operations.

Do not run every test under the bootstrap/root token; doing so makes negative tests (e.g., Orders cannot read Billing or cannot call Transit decrypt) meaningless. The bootstrap token is a fixture-setup tool, not a business-runtime credential.

## 8. Isolating Integration Tests with Testcontainers

### 8.1. Why Not Reuse a Developer's Local Vault?

If tests hardcode **http://127.0.0.1:8200**:

- On a developer's laptop, a test might pass only because a secret happened to remain from manual tinkering.
- On CI, no Vault may be listening on port 8200 at all.
- Two parallel suites can overwrite each other's KV v2 versions.
- If a profile/URL is misconfigured, tests risk hitting a shared Vault instance.

**Testcontainers** or an ephemeral pipeline-owned Vault container solves reproducibility. Each suite gets isolated state, creates mounts/secrets/policies before initializing the Spring Vault client, and tears down the container afterward.

### 8.2. Lifecycle of a Test Run

~~~mermaid
flowchart LR
    Start["Test suite starts"] --> New["Create dev Vault container<br/>dynamic port"]
    New --> Init["Bootstrap ci-kv<br/>data and policies"]
    Init --> Token["Issue test token<br/>read-only"]
    Token --> Config["Inject endpoint<br/>and test identity"]
    Config --> Tests["VaultTemplate read<br/>verify 403/404/TTL"]
    Tests --> Stop["Clean up container<br/>and credentials"]
~~~

Java sketch specifically illustrating **starting the container and injecting the dynamic endpoint into the Spring test context**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.vault.VaultContainer;

@Testcontainers
@SpringBootTest
@ActiveProfiles("it")
class OrdersVaultIntegrationTest {

    @Container
    static final VaultContainer<?> vault =
            new VaultContainer<>("hashicorp/vault:1.19.0")
                    .withVaultToken("ci-bootstrap-only");

    @DynamicPropertySource
    static void vaultEndpoint(DynamicPropertyRegistry registry) {
        registry.add("training.vault.uri",
                () -> "http://" + vault.getHost() + ":"
                        + vault.getMappedPort(8200));
    }

    @Test
    void readsOrdersConfig() {
        // Call OrdersConfigReader bean and assert fixture data.
        // Requires bootstrapping ci-kv and test token before client use.
    }
}
~~~

This is a **structural skeleton**, not a standalone runnable test yet: you must add **Testcontainers Vault + JUnit Jupiter** dependencies, bootstrap data/policies, supply the test token to the client, and implement assertions. Bootstrapping must happen **before Spring creates the `VaultTemplate` bean and runs tests** (for example, via container init commands supported by your Testcontainers version or a fixture step prior to context startup). Do not blindly rely on **@BeforeAll** if beans created during Spring context startup already call Vault beforehand.

The code in section 6 reads the token from the **APP_VAULT_TOKEN** environment variable. In CI, supply this variable **before the application/test process starts**, or use an **it**-scoped **@TestConfiguration** to provide **ClientAuthentication** from the fixture-issued token. **@DynamicPropertySource** only configures the endpoint if your app reads that property; it does not create tokens or set OS process environment variables.

When testing TLS, replace the HTTP container with a test Vault configured with its own certificate/CA, and inject the matching HTTPS address and truststore. Never disable certificate verification just to get a green test.

### 8.3. Essential Test Matrix

| Test case | Scenario | Expected outcome |
| --- | --- | --- |
| Read KV v2 | Token with read on **ci-kv/data/apps/orders/config** | Returns synthetic data |
| Deny KV write | Read token attempts put | **403**, version does not increment |
| Key isolation | Orders token reads Billing | **403** |
| Missing key | Read non-existent logical key | Null/404 handling consistent with API/client |
| Transit | Encrypt token calls encrypt only, not decrypt | Succeeds/denied strictly per policy |
| PKI | Request valid and invalid common names | Enforces role/TTL |
| Token lifecycle | Token expires or is revoked | Request rejected or session recovers per design |
| Connection loss | Stop test Vault container | Timeout/connection error clearly categorized |
| TLS | Wrong CA or wrong hostname | Handshake rejected |
| Misconfigured profile | Run `it` profile without test endpoint | Fails fast on startup, no local fallback |

Never hardcode test ordering dependencies. When running tests in parallel, use separate containers/namespaces or ensure fixture data cannot be mutated by other suites.

## 9. TLS, Secret Delivery, and Credential Lifecycles per Profile

### 9.1. Local/CI TLS Settings Must Never Become Production Config

Locally, HTTP may be used **strictly on loopback** to simplify exercises. In staging/production, Java clients must verify the server certificate against a trusted CA and validate SANs against the hostname:

| Component | Local/CI lab | Staging/production |
| --- | --- | --- |
| URL | **http://127.0.0.1:8200** or isolated container endpoint | **https://vault-...** |
| CA | Unused over HTTP; optional test CA for TLS testing | Managed CA distributed over a trusted channel |
| JVM truststore | Depends on TLS exercise | PKCS#12/JVM trust store or HTTP client SSLContext config |
| Hostname verification | Absent over HTTP | Mandatory DNS/IP SAN check |
| Token | Short-lived lab token | Token from workload-identity auth method |

Example JVM launched with a dedicated truststore:

~~~text
-Djavax.net.ssl.trustStore=/etc/app/trust/vault-ca.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Supply the truststore password securely when required at runtime. Never put passwords into committed scripts or logs. If the application uses an HTTP client configured with a **custom SSLContext**, load the CA/trust manager into that client; the two system properties above only affect components using default JSSE trust managers.

**VAULT_CACERT** typically configures the **Vault CLI**. It does not automatically make the JVM or Spring Vault's HTTP client trust the CA. Never fix **PKIX path building failed** by disabling certificate verification; fix the trust source, SAN, hostname, or certificate chain.

### 9.2. Supplying Credentials Through the Runtime Environment

In deployments, never write:

~~~yaml
# Wrong: anti-pattern example; never use with real credentials.
training:
  vault:
    token: root-or-long-lived-token
    approle-secret-id: hardcoded-secret-id
~~~

Instead, deployment config supplies non-sensitive **paths, role names, or identity references**, while tokens/secret IDs are obtained through platform mechanisms. For example, in Kubernetes, bind the workload's service account to a Vault Kubernetes auth role and scope that role's permissions inside Vault. If using AppRole on VMs, protect the **secret_id** delivery channel and plan re-issuance upon expiration or use-limit exhaustion.

For runtimes where environment variables must carry credentials, restrict who can inspect process environments, CI configs, pod specs, and logs. Never dump full **env** or Spring Environment in debug endpoints; disable or lock down actuator endpoints that could expose configuration.

### 9.3. Distinguishing Tokens, Leases, and KV Data

- **Client token** scopes a Vault session; tokens have TTLs, may be renewed if permitted, and can be revoked.
- **AppRole secret ID** is a login input with its own TTL and use-count limit; it is not a client token.
- **Dynamic secret lease** from engines like database carries a TTL/lease ID and may support renew/revoke; its lifecycle differs from the client token.
- **KV v2 version** is a static secret revision; it is not a TTL or dynamic lease.
- **Transit encryption key** inside Vault has its own governance/rotation lifecycle; rotating a token does not alter previously stored ciphertext.
- **PKI certificate validity** has its own expiration window; typically a new certificate must be issued rather than assuming `lease renew` extends it.

Therefore, when promoting from staging to production, examine **both auth tokens and issued secrets**, not just the Vault URL. If a workload needs automatic session renewal, design a **SessionManager** for Spring Vault and test renewal/re-login failures. A 15-minute lab token only suffices for quick verification; never use the same manual token pattern for long-lived services.

## 10. Guardrails Against Connecting to the Wrong Environment

### 10.1. Validating at Startup

A **fail-closed** strategy validates configuration before serving traffic:

1. Profile **prod** must have an HTTPS endpoint; the host must be in the allowed production Vault service list.
2. Profile **staging** must never point to production Vault or a local URI.
3. Profile **it** must receive a dynamic endpoint from the test harness; no fallback to host port 8200.
4. **auth-kind** matches the workload type and available credentials; no fallback to a root token.
5. **mount** matches the environment; when sharing a cluster, also check **Vault namespace** and policies.
6. Certificate chain and SAN are valid; disallow disabling TLS verification on deployment profiles.
7. If a secret is missing or the token lacks permission, fail with masked context and never probe alternative mounts automatically.

Illustrative pseudocode for startup configuration validation:

~~~java
void validateVaultSettings(
        String profile, URI vaultUri, String mount) {
    if (profile.equals("prod")) {
        if (!"https".equalsIgnoreCase(vaultUri.getScheme())) {
            throw new IllegalStateException(
                    "Production Vault endpoint must use HTTPS");
        }
        if (!vaultUri.getHost().equals("vault-prod.example.invalid")) {
            throw new IllegalStateException(
                    "Unexpected production Vault endpoint");
        }
        if (!"apps-kv".equals(mount)) {
            throw new IllegalStateException(
                    "Unexpected production KV mount");
        }
    }
}
~~~

This is **illustrative principle code**, not a complete validation suite. Replace the production host with a value controlled by operations; validate URI, port, scheme, namespace, trust, auth config, and active profile combinations. Avoid substring matching on hostnames, which can accidentally accept lookalike domains.

Do not rely on **profile names** as the sole security boundary: Vault policies, workload identities, networking, ACLs, namespaces/clusters, and credential governance are the real enforcement layers. Startup checks merely catch misconfigurations early.

### 10.2. Keep Secret Values Out of Logs and Health Endpoints

For observability, safely log:

- Profile name and configured **environment label**, never tokens.
- Business role (**orders-api**, **orders-worker**) and operation type (**KV read**, **Transit encrypt**, **PKI issue**).
- Categorized failure state: connection, TLS, Vault sealed, authentication, policy, missing key.
- Latency, error rates, retry count, and correlation IDs containing no sensitive data.

Never log raw Vault responses, plaintext, passwords, private keys, client tokens, AppRole secret IDs, or certificate bundles containing private keys. Application health endpoints should report **readiness** based on actual service needs without exposing Vault state or active configuration. If Vault becomes sealed or unreachable, decide whether the app should pause readiness or continue serving Vault-independent features.

### 10.3. Negative Permission Checks Before Release

A passing KV read test is **not enough** to prove least privilege. At minimum, confirm:

~~~text
orders-api:
  GET  <mount>/data/apps/orders/config   -> allowed
  POST <mount>/data/apps/orders/config   -> denied
  GET  <mount>/data/apps/billing/config  -> denied
  POST <transit>/decrypt/orders          -> denied
  POST <pki>/issue/another-role          -> denied
~~~

For KV v2, data read policy is **path ".../data/..."**, while **list** or metadata read applies to **".../metadata/..."**. Never grant permissions on the entire mount just to avoid 403 errors when unsure which endpoint is called. Whenever a negative test unexpectedly passes, verify whether the token is a root token or carries cumulative policies broader than intended.

## 11. Promotion Workflow from Local to Deployment

| Stage | Deliverables | Exit criteria before advancing |
| --- | --- | --- |
| **Local** | Dev Vault, mock seed data, restricted token, `VaultTemplate` check | Reads KV v2 accurately; unauthorized writes blocked |
| **Integration/CI** | Ephemeral Vault, `ci-kv` mount, seeded fixtures, fresh test token, fault tests | Tests do not rely on developer machine; no prod URL/token used |
| **Staging** | Non-dev Vault, TLS, workload auth, staging policies, Transit/PKI tests | Tested with same workload identity and TLS model as target deployment |
| **Production readiness** | Verify DNS/TLS, mounts, roles, permissions, backups, audit, monitoring | Zero secrets in artifacts; permissions and failover verified as required |
| **Rollout** | Deploy prod config; confirm login, KV read, health, latency, alerts | No unexpected TLS/403 errors; metrics within thresholds |
| **Rollback** | Restore prior app/config version per runbook | No overly broad shared credentials or arbitrary deletion of secrets/versions |

**Separate code builds from environment deployments:** A single artifact can run across environments via externalized config, while pinning library versions, dependent resources, and test policies. If staging policies/mounts diverge too far from production, a "green staging" run may fail to surface real operational risks.

### 11.1. Managing Changes to Mounts, Keys, or Roles

When changing a mount or logical key in production:

1. Create the new mount/key/role/policy (if needed) under proper Vault governance and backups.
2. Verify the workload identity has the necessary permissions without temporarily granting **root**.
3. Update mount/key settings in deployment config and run matching verification tests.
4. Roll out incrementally while monitoring 403/404 errors, TLS, latency, and related operations.
5. Only revoke old permissions or clean up old secrets after confirming no workloads remain dependent and rollback plans no longer need them.

With Transit and PKI, changing keys or CAs can affect ciphertexts, private keys, certificate chains, and decryption of older data. Never treat changing a **mount name** or **PKI role** like changing a harmless YAML string.

### 11.2. A Classic Misconfiguration

Suppose a deployment runs with the **prod** profile yet still carries:

~~~yaml
training:
  vault:
    uri: http://127.0.0.1:8200
    mount: lab-kv
~~~

In Kubernetes, **127.0.0.1** points to the application container itself, likely causing **connection refused**. Worse, if another container or sidecar happens to listen on loopback, the app might hit the wrong service. Startup and network checks must catch this configuration before serving traffic.

Another scenario: the production URL is right, yet the JVM truststore holds the lab CA; requests fail immediately at TLS with **PKIX**. Swapping tokens or widening policies will not fix that error. Conversely, when TLS succeeds yet the policy grants **lab-kv/data/...** while production uses **apps-kv/data/...**, Vault returns **403** due to the policy path mismatch.

## 12. Troubleshooting Matrix

| Symptom | Suspected layer | How to check without leaking secrets |
| --- | --- | --- |
| Property **training.vault.uri** not found | Spring profile / environment variables | Active profile, property name, override source |
| Java calls right URI but cannot connect | DNS, service discovery, port, network policy | DNS/port, health endpoint, timeout |
| **PKIX path building failed** | JVM truststore lacks the right CA | Alias, CA fingerprint, truststore path |
| Certificate hostname mismatch | URI does not match SAN | Certificate SAN vs. actual hostname |
| **Vault sealed / 503** | Vault server state | Vault health/status, unseal/auto-unseal process |
| **403** on login | Auth method, workload identity, AppRole secret ID/JWT | Role binding, auth mount, TTL/use count |
| **403** on KV get | Token policy, wrong mount/data path | Policy **data/**, token policies, namespace |
| **404** or null on KV | Unseeded secret, wrong key/version, KV v1/v2 mix-up | CLI with right mount, metadata/version |
| Passes locally, fails in CI | Test depends on personal data or fixed URI | Container fixture, bootstrap order, dynamic port |
| Passes in staging, fails in prod | Different auth role, TLS CA, policy, mount, or key | Compare environment matrix and effective config |
| Token expires after long uptime | Missing renew/re-login or credential re-issuance | Token TTL, session manager, auth provider |
| Transit/PKI fails while KV still reads | Separate mount/role/policy or engine constraints | Transit key, PKI role, endpoint capability |

Distinguish **Spring config errors**, **TLS/network errors**, **Vault unavailability**, **auth/token errors**, and **secrets engine policy errors**. Bounded retries help transient network glitches, whereas infinite retries never fix a **403** policy error, a wrong CA, or a missing logical key.

## 13. Practice Exercises

### Exercise 1 — Completing the Environment Matrix

For **orders-api**, build a table for `local`, `it`, `staging`, and `prod` covering **Spring profile**, **Vault URI**, **KV v2 mount**, **logical key**, **auth method**, **credential source**, **TLS/CA**, and **policy**. Classify which values may live in Git and which must be supplied only at runtime.

### Exercise 2 — Creating Two Unshared Mounts

On a local dev Vault, create **lab-kv/** and **ci-kv/**, both as KV v2. Write **apps/orders/config** in both with different **app_name** values. Verify via CLI that each mount returns its own data, then configure **training.vault.mount** per profile so `VaultTemplate` reads the right one.

### Exercise 3 — Negative Policy Testing

Create a token with **read** only on **ci-kv/data/apps/orders/config**. Prove the token cannot read **lab-kv/data/apps/orders/config**, cannot write **ci-kv/data/apps/orders/config**, and cannot read Billing keys. Explain why identical logical keys do not imply identical permissions.

### Exercise 4 — Failing Fast on Missing Config

Run the **it** profile without providing a test URI and verify the app fails fast. Intentionally configure the **prod** profile with HTTP or a local URI in your startup validation tests and confirm it is rejected. You do not need to connect to a real production Vault for this test.

### Exercise 5 — TLS and Workload Authentication

Design how to provide the CA truststore and auth method to a Java pod in staging. Explain the differences between the CLI's **VAULT_CACERT** setting and the JVM truststore, between Kubernetes/JWT auth and AppRole secret IDs, and how expired tokens are handled.

### Exercise 6 — Transit and PKI Across Environments

List everything that must change when a worker encrypting via Transit in staging moves to production: **URL**, **auth role**, **policy**, **Transit mount/key**, ability to decrypt old ciphertexts, and key protection. Propose how to verify **encrypt** permission without granting **decrypt**. Repeat the analysis for a PKI issue role and CA.

## 14. Completion Checklist

- [ ] Profiles exist for **local**, **it**, **staging**, and **prod** with proper connection values and no real credentials.
- [ ] **training.vault.*** properties are explicitly bound to `VaultTemplate`/HTTP client; never assume custom properties take effect automatically.
- [ ] Local uses mock data and a restricted token; the root token is used only for bootstrapping.
- [ ] CI runs against an ephemeral Vault with dedicated mounts/secrets/policies, dynamic endpoints, and per-run test tokens.
- [ ] Staging/production use **HTTPS**, CA/SAN validation, and workload-based authentication.
- [ ] KV v2 data paths and metadata paths are kept distinct; least-privilege policies match exact mounts and logical keys.
- [ ] Transit encryption, PKI roles, TTLs/leases, and rotation requirements are addressed per environment.
- [ ] Deployment profiles cannot fall back to localhost, lab root tokens, or test mounts.
- [ ] Missing env vars, wrong CAs, missing permissions, sealed Vault, and expired tokens have tests or handling plans.
- [ ] Rollout/rollback plans require neither baking secrets into artifacts nor granting overly broad permissions.

**Expected outcome:** The exact same Java codebase can use `VaultTemplate` locally, in tests, and in deployment through **environment-specific configuration, identities, and policies**. Boundaries are verified on both the client and Vault sides, preventing accidental secret cross-access, safeguarding credential lifecycles, and keeping KV, Transit, and PKI examples safely reproducible.
