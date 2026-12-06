# PCF and Platform-Issued Certificate-Based Application Identity

## 1. The Problem: Cloud Foundry Apps Authenticating to Vault

A Spring Boot service may run on **Pivotal Cloud Foundry (PCF)**, also commonly referred to in modern systems as Cloud Foundry or Tanzu Application Service. The service needs to read database passwords from HashiCorp Vault via Spring Vault (`VaultTemplate`), without being pre-provisioned with a **Vault root token**, a long-lived token, or a shared username/password pair.

PCF provides an **instance identity** mechanism: the runtime environment can issue each application instance an X.509 certificate and corresponding private key. Vault provides a **Cloud Foundry (CF) auth method**, enabling the application to prove possession of the instance's private key, verify app identity against Cloud Foundry, and receive a **policy-scoped Vault token**.

> Naming distinction: in Spring Cloud Vault's configuration interface, the authentication method is `PCF`; Vault's auth method is enabled under the name **`cf`** (e.g., endpoint `auth/cf/login`). The mount name can be customized by administrators.

After this lesson, you will be able to:

1. Explain how a platform-issued instance certificate differs from a TLS server certificate and a Vault token.
2. Describe how Vault verifies the signature, CA, application/space/organization identity, role constraints, and signing time.
3. Configure policies and CF auth roles following **least privilege**.
4. Apply `spring.cloud.vault.authentication: PCF` or `PcfAuthentication` in a Java application.
5. Verify the token issuance flow, KV v2 secret read permissions, denial behavior, and common operational errors.

This lesson belongs to the **Cloud Authentication** chapter of the **SPRING_VAULT** module: the focus is on giving Java applications a trusted workload identity to use `VaultTemplate`, unlocking KV secrets, token/lease lifecycles, Transit encryption, PKI, monitoring, and integration testing.

## 2. Four Actors and Three Credential Types

| Component | Role | Data Held |
| --- | --- | --- |
| **Cloud Foundry platform** | Manages application instances, issues instance identities, maintains app metadata | Identity CA (protected), instance certificate/private key |
| **Java application** | Proves it runs under an instance identity, calls Vault | Paths `CF_INSTANCE_CERT`, `CF_INSTANCE_KEY`; Vault token after login |
| **Vault CF auth method** | Verifies certificate and signature, checks CF API and role, issues token | Trusted CA list, CF API config, role bindings |
| **Vault secrets engine** | Enforces token permissions across KV/Transit/PKI | Secrets and Vault ACL policies |

Identify each credential accurately:

- **Instance certificate**: X.509 certificate carrying the application instance identity issued by the CF environment; not a Vault token.
- **Instance private key**: corresponding private key used to sign a request proving possession; never sent to Vault in plaintext or logged.
- **Vault token**: issued by Vault **after** successful authentication, carrying policies and lifecycle metadata; used by Spring Vault when calling secrets engines.
- **CF API credentials for Vault**: administrative credentials configured so Vault can verify application/space/organization state via the CF API; these are never embedded in the Java application.

Two environment variables are supplied by the platform to the instance when instance identity is enabled:

~~~text
CF_INSTANCE_CERT=/platform/provided/path/instance.crt
CF_INSTANCE_KEY=/platform/provided/path/instance.key
~~~

**These are file paths**, not PEM contents embedded in environment variable strings. Exact paths depend on the foundation. Before running Spring Vault, verify the platform actually supplies the files, the application process has read permissions, and the key matches the certificate. Never point these two variables at self-signed certificates expecting Vault to accept them.

### How Does PCF Instance Identity Differ from mTLS?

In CF auth, the application generates **a signature over a login request** using the instance private key. Vault verifies the signature and certificate through its auth plugin. This **differs from merely presenting a client certificate during a TLS handshake**; although both use X.509, the verification mechanism, endpoint, and authorization outcome are different.

The application → Vault channel still requires **trusted HTTPS/TLS** in real environments. The instance certificate does not replace Vault's TLS server certificate.

## 3. Login Flow Using Platform Identity

~~~mermaid
sequenceDiagram
    participant CF as Cloud Foundry
    participant APP as Spring Boot workload
    participant AUTH as Vault CF auth
    participant API as Cloud Foundry API
    participant KV as Vault KV v2
    CF-->>APP: CF_INSTANCE_CERT + CF_INSTANCE_KEY (paths)
    APP->>APP: Assemble role, certificate, signing time
    APP->>APP: Sign request with instance private key
    APP->>AUTH: POST /v1/auth/cf/login
    AUTH->>AUTH: Verify signature, timestamp, CA chain, role constraints
    AUTH->>API: Verify application, space, organization
    API-->>AUTH: Metadata and state
    alt Valid
        AUTH-->>APP: Vault token with policies/TTL
        APP->>KV: GET /v1/secret/data/apps/payment (Vault token)
        KV-->>APP: Secret if permitted by policy
    else Invalid
        AUTH-->>APP: Authentication error, no token issued
    end
~~~

Per Vault CF auth documentation, the logical sequence is:

1. The application reads the certificate **contents** from `CF_INSTANCE_CERT`, the requested **role** name, and the current signing timestamp.
2. The application creates an **RSA-PSS/SHA-256** signature using the private key at `CF_INSTANCE_KEY` in the request format expected by the plugin.
3. Vault receives `role`, `cf_instance_cert`, `signing_time`, and `signature` via `POST /v1/auth/cf/login`.
4. Vault verifies that the signing time lies within the allowed window, the certificate chains to a trusted CA, the signature matches the certificate's key, and role bindings are satisfied.
5. Vault queries the CF API to confirm the associated application, space, and organization remain valid; optional source IP constraints may also apply per role configuration.
6. Vault issues a token with the role's policies and TTL. From here on, requests to KV/Transit/PKI pass through the **token's ACLs**.

Under default settings described in the CF auth docs, the signing time window permits roughly **300 seconds in the past and 60 seconds in the future**; these thresholds are configurable. Therefore, **clock synchronization** between instances and Vault is an operational requirement, alongside CA/certificate rotation.

Crucial point: certificate proof answers *who is this workload?*, whereas **Vault role + ACL policy** answers *what is this workload allowed to do?*. A valid certificate does not automatically grant read access across all of Vault.

## 4. Policies and Roles: Granting Access to the Right Application

Suppose `payment-api` runs in a CF foundation and only needs to read a KV v2 secret at mount `secret` and key `apps/payment`. The ACL must use the **actual API path**:

~~~hcl
path "secret/data/apps/payment" {
  capabilities = ["read"]
}
~~~

For KV v2, `secret/data/apps/payment` permits reading secret content; it does not grant `create`, `update`, metadata `list`, or any permissions on Transit or PKI.

### Tight CF Role Configuration

Role `payment-pcf` binds the instance using three UUIDs looked up from the CF API:

- **Application ID** of `payment-api`.
- **Space ID** where the app runs.
- **Organization ID** owning the space.

You can bind instance IDs too, though a `cf push` can assign new instance IDs, making that constraint unsuitable for frequently redeployed services. Conversely, **leaving all `bound_*` constraints empty** allows any workload holding a CA-signed certificate to log in under that role, widening privilege risk.

Rule of thumb: dedicate one role per workload group sharing identical access requirements, bind at least application/space/organization per governance policy, and attach policies containing only the capabilities actually needed.

## 5. Preparing a Practice Environment

**This lab requires a real Cloud Foundry/PCF foundation or sandbox with instance identity certificates.** Running Vault `-dev` standalone on a laptop **cannot issue valid CF instance certificates** or fully simulate Vault verifying against the CF API.

Prerequisites:

1. A CF foundation capable of issuing instance certificates and private keys, with the application able to read `CF_INSTANCE_CERT` and `CF_INSTANCE_KEY`.
2. A test Vault server with the CF auth method/plugin available and reachable by the application over HTTPS.
3. A Vault admin account permitted to configure auth methods, policies, and Vault roles.
4. The CF instance identity service's CA (public certificate), CF API URL, CF API account for Vault, and trusted CA certificate if the CF API uses an internal CA.
5. Application, space, and organization UUIDs retrieved from the **foundation's CF API/CLI**. Never enter display names in place of UUIDs.
6. KV v2 mount `secret/` and test secret `apps/payment`, prepared ahead of time by an operator.

All UUIDs, URLs, and file paths in the sample commands below are **parameters you must obtain from your test environment**. Never deploy directly to a production foundation without verifying objects and permissions.

## 6. Vault Administrator Enabling CF Auth

### 6.1. Writing a Minimal Policy

Logged in to Vault with appropriate admin permissions, create the policy:

~~~bash
vault policy write payment-secret-read - <<'HCL'
path "secret/data/apps/payment" {
  capabilities = ["read"]
}
HCL
~~~

If the KV mount is named something other than `secret`, adjust the ACL path to match the actual mount; Spring Vault must use the same mount too.

### 6.2. Enabling and Configuring the Auth Method

~~~bash
# Enable only if auth/cf is not already in use.
vault auth enable -path=cf cf
~~~

Once the administrator has the instance identity CA certificate and CF API credentials, configure:

~~~bash
# Variables must be supplied from a trusted config/secret management system.
# Never write real passwords directly into documentation or commit them to Git.
vault write auth/cf/config \
  identity_ca_certificates=@/secure/config/cf-instance-ca.crt \
  cf_api_addr="$CF_API_URL" \
  cf_username="$CF_API_USERNAME" \
  cf_password="$CF_API_PASSWORD" \
  cf_api_trusted_certificates=@/secure/config/cf-api-ca.crt
~~~

`cf_api_trusted_certificates` verifies TLS for the **CF API** when using a private CA; this is distinct from `identity_ca_certificates`, which verifies **CF instance certificates**. If the CF API uses a system-trusted CA, follow your foundation's TLS trust guidelines.

The command above illustrates minimal configuration; **password arguments passed on the command line may still appear in shell history or process argument lists**, depending on the environment. In real deployments, use your organization's secure credential provisioning process (automation and secret management systems), controlling logs, operator privileges, and credential lifecycles. Never leak sensitive config values in CI logs.

### 6.3. Creating a Role Bound to the Application Identity

~~~bash
# CF_APP_GUID, CF_SPACE_GUID, and CF_ORG_GUID must be real UUIDs.
vault write auth/cf/roles/payment-pcf \
  bound_application_ids="$CF_APP_GUID" \
  bound_space_ids="$CF_SPACE_GUID" \
  bound_organization_ids="$CF_ORG_GUID" \
  policies="payment-secret-read" \
  token_ttl="30m" \
  token_max_ttl="1h"
~~~

Meaning:

| Field | Role |
| --- | --- |
| `bound_application_ids` | Accepts identities belonging only to the specified application |
| `bound_space_ids` | Restricts to the selected CF space |
| `bound_organization_ids` | Restricts to the selected CF organization |
| `policies` | Assigns ACLs when Vault issues the token |
| `token_ttl`, `token_max_ttl` | Controls token lifetime per role and Vault limits |

Avoid accidentally creating an overly permissive role by leaving all `bound_*` fields blank. If you change the auth mount from `cf` to another name, update all administrative/login paths and client configurations consistently.

### 6.4. Operator Verification

~~~bash
vault auth list
vault read auth/cf/roles/payment-pcf
vault policy read payment-secret-read
~~~

Confirm exact UUIDs, policies, and TTLs. An operator being able to **read a policy** does not prove the app authenticates successfully; the next step must run **inside a CF application instance** provisioned with real certificates.

## 7. Authenticating from Inside the CF Instance

Inside the `payment-api` container, the platform injects the certificate path variables. Verify **only existence and read permissions**, without printing the private key:

~~~bash
test -n "$CF_INSTANCE_CERT" && test -r "$CF_INSTANCE_CERT"
test -n "$CF_INSTANCE_KEY" && test -r "$CF_INSTANCE_KEY"
~~~

Using a Vault CLI that supports the CF auth method over a trusted Vault connection:

~~~bash
export VAULT_ADDR="https://vault.example.internal:8200"

# If using an admin shell with VAULT_TOKEN set, clear it
# before verifying the application's own permissions.
unset VAULT_TOKEN

# Run only inside a CF instance matching the role identity.
vault login -method=cf role=payment-pcf
~~~

The CLI constructs the signature from the instance certificate/private key; learners **do not need to manually craft signatures** or send the private key to Vault. Protect the login output: Vault CLI can print the token, so never capture raw output in CI logs or share screenshots. If using a token helper, confirm the active token is the newly issued CF token rather than an inherited root token from the shell.

After logging in, verify using the newly issued token:

~~~bash
vault token lookup
vault token capabilities secret/data/apps/payment
vault kv get -mount=secret apps/payment
~~~

Observations to expect:

- The token carries **policy** `payment-secret-read` (optionally alongside `default` per config), with TTL matching the role.
- Capabilities on `secret/data/apps/payment` include `read`.
- `vault kv get -mount=secret apps/payment` succeeds if the secret exists and policy is right.
- This token does not automatically gain write/update access or read access to unrelated secrets.

Never use a root token to test workload permissions; root tokens bypass standard ACL restrictions.

## 8. Spring Cloud Vault: Automatically Using PCF Identity

For Spring Boot apps using Spring Cloud Vault, a concise configuration typically looks like:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: PCF
      pcf:
        role: payment-pcf
        pcf-path: cf
~~~

Where:

- `authentication: PCF` instructs the client to use CF-provided instance certificates to log in to Vault.
- `pcf.role` must match the **CF role** name configured in Vault.
- `pcf.pcf-path` is the auth mount name, set to `cf` if the operator enabled `auth/cf`.
- When certificate/key paths are omitted, the client uses `CF_INSTANCE_CERT` and `CF_INSTANCE_KEY` from the environment.

You can specify explicit paths if the foundation requires it:

~~~yaml
spring:
  cloud:
    vault:
      authentication: PCF
      pcf:
        role: payment-pcf
        pcf-path: cf
        instance-certificate: /etc/cf-instance-credentials/instance.crt
        instance-key: /etc/cf-instance-credentials/instance.key
~~~

The `/etc/...` paths above are examples only; do not substitute them if the real platform provides different paths. Outside PCF environments, those certificate variables will not exist and `PCF` authentication will not work.

**Library dependencies:** beyond Spring Cloud Vault matching your Spring Boot version, PCF authentication requires BouncyCastle for RSA-PSS signing. Choose the BouncyCastle artifact and version compatible with your app's Spring Vault/JDK (per your BOM and version docs). Missing this library typically causes errors during signature generation or login.

Spring Cloud Vault manages authentication/sessions according to configuration and supplies Vault beans to the app; inspect token lifecycle behavior for your exact library version, especially for long-running apps, token expiration, or instance certificate rotation.

## 9. Using Spring Vault and VaultTemplate in Java

### 9.1. Configuring ClientAuthentication Directly

If an application configures **Spring Vault Core** directly, `PcfAuthentication` and `PcfAuthenticationOptions` connect to the same auth method:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.PcfAuthentication;
import org.springframework.vault.authentication.PcfAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class PcfVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.example.internal:8200")
        );
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        PcfAuthenticationOptions options =
            PcfAuthenticationOptions.builder()
                .role("payment-pcf")
                .path("cf")
                .build();

        return new PcfAuthentication(options, vaultClient());
    }
}
~~~

The sample above illustrates Spring Vault's components; configure the URI from environment/application properties and set an environment-appropriate TLS truststore in real projects. `PcfAuthenticationOptions` resolves the certificate and private key from the two CF variables by default; it never forwards end-user tokens to Vault.

**Choose one integration approach per project:** use Spring Cloud Vault auto-configuration **or** manually configure beans via Spring Vault Core per your architecture, avoiding conflicting Vault client/session configurations.

### 9.2. Reading a KV v2 Secret

Once `VaultTemplate` is configured with the corresponding authentication/session manager, the Java service reads secrets using the exact mount and key:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentCredentialService {

    private final VaultKeyValueOperations kv;

    public PaymentCredentialService(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue(
            "secret",
            VaultKeyValueOperationsSupport.KeyValueBackend.KV_2
        );
    }

    public String loadProviderEndpoint() {
        VaultResponse response = kv.get("apps/payment");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                "Payment secret does not exist"
            );
        }

        Object endpoint = response.getData().get("endpoint");
        if (!(endpoint instanceof String value) || value.isBlank()) {
            throw new IllegalStateException(
                "Payment endpoint missing or invalid"
            );
        }
        return value;
    }
}
~~~

Here `kv.get("apps/payment")` executes under the **CF workload's token**, while Vault enforces the `read` policy on API path `secret/data/apps/payment`. `VaultKeyValueOperations` for KV v2 handles the `data/` path segment rather than requiring callers to prepend it in Java.

When using real passwords, never return values from public endpoints and never log `VaultResponse`, tokens, certificates, or private keys. The code reads the `endpoint` field for easy observation; the sample secret must contain this field beforehand, for example written by an operator on a dev/test mount:

~~~bash
vault kv put -mount=secret apps/payment \
  endpoint="https://payment-sandbox.example.test" \
  api_key="DUMMY_ONLY"
~~~

The write command is executed by an operator with test data admin permissions; the workload reads under a scoped policy.

## 10. Two-Layer Testing: CF Authentication and Vault Authorization

Design tests clearly separating **authentication** (receiving a token) and **authorization** (using the token).

| Scenario | `auth/cf/login` | Read `secret/data/apps/payment` | Meaning |
| --- | --- | --- | --- |
| Valid CA cert, valid signature, role UUIDs match | Succeeds, receives token | Succeeds if token has `read` | Standard flow |
| Certificate not signed by trusted CA | Rejected | No new token | Blocks forged identity |
| Private key does not match certificate | Rejected | No new token | Invalid signature |
| Signature too old or excessive clock skew | Rejected | No new token | Blocks stale/replay requests |
| App belongs to a different space/org than role binding | Rejected | No new token | Identity binding enforcement |
| Valid login, token lacks KV `read` | Succeeds | Rejected by Vault (usually HTTP 403) | Authentication vs. authorization |
| Valid login, has `read` but lacks `update` | Succeeds | Read succeeds; write rejected by Vault | Least privilege |
| Valid token revoked or expired | Needs re-login | Old requests fail | Token lifecycle |

Use real identities in a CF sandbox to verify runnable cases. For invalid cert/key cases, use dedicated security test fixtures or isolated test instances; never copy private keys from running production instances.

### Read and Write-Denial Check on Dev/Test Vault

After **successfully logging in via CF auth**:

~~~bash
# Application token only, never root.
vault token capabilities secret/data/apps/payment
vault kv get -mount=secret apps/payment

# Lab uses a dedicated key; write must be rejected per read-only policy.
vault kv put -mount=secret apps/payment \
  endpoint="https://should-not-change.example.test"
~~~

Expected results:

- `capabilities` includes `read`, without `create`/`update`.
- `get` succeeds if the key exists.
- `put` is rejected; the secret and version remain unchanged after the failed request.

**Never declare success just because login returned a token.** If a role attaches the wrong policy, CF login may succeed while `VaultTemplate` KV reads return `403`. Conversely, a `403` at `auth/cf/login` requires diagnosing authentication before checking secret ACLs.

## 11. Operations: Expiration, Rotation, and Monitoring

### Token Lifecycle Is Independent of Certificate Lifecycle

Instance certificates have lifetimes and can be rotated by the platform. **Vault tokens** also have their own TTL, renewability, revocation policies, and role limits. An already-issued token can continue working until it expires even if the instance certificate rotates; issuing a new token requires a fresh authentication using a valid identity.

Long-running applications must use a verified session/renewal or re-authentication mechanism matching the running Spring Vault version. Never assume rotating the certificate immediately replaces the Vault token. If the app also uses dynamic secrets, each secret's lease must be tracked separately.

### CA Rotation and CA Key Risk

CF auth trusts instance certificates signed by the **configured identity CA**. When a CA approaches expiration or rotates, Vault may need to trust both the old and new CAs during a transition window per administrative procedures. CA trust failures can break logins across many workloads at once.

**Protecting the CF identity CA private key is foundational.** HashiCorp documentation notes that certain privileged roles in CF can retrieve the CA private key; if compromised, an attacker can mint fake certificates satisfying the role. Strictly control access to certificate-issuing systems, auditing, and CA lifecycles.

### Operational Signals to Monitor

- Login success/failure rates at `auth/cf/login` by workload/role (without logging tokens).
- Latency or network errors when Vault calls the **CF API**, CF API CA trust, and server certificates.
- Clock skew errors, expired certificates, or untrusted CA chains.
- `403` errors on KV/Transit/PKI after receiving a Vault token, indicating policy/path mismatches.
- Token renewal/re-auth counts, revocations, and dynamic secret lease states (if used).
- Vault audit logs per organizational policy, correlation IDs, and metrics scrubbed of credentials/secrets.

## 12. Layer-by-Layer Troubleshooting

| Symptom | Check Point | Remediation |
| --- | --- | --- |
| `CF_INSTANCE_CERT` or `CF_INSTANCE_KEY` not found | Platform/app | Verify instance identity feature, env vars, and file read permissions |
| Certificate exists, yet Java fails generating RSA-PSS signature | Spring Vault client | Check key matches cert, `PcfAuthenticationOptions` config, and BouncyCastle dependency |
| Login rejected due to signer/CA | Vault CF auth | Verify cert chain against identity CA, key, and trusted CA config; never disable verification |
| Login rejected due to role mismatch | Vault role + CF API | Compare live app/space/org UUIDs against `bound_*` |
| Login fails after `cf push` | CF identity/role | Check instance ID or metadata changes; avoid unnecessary instance ID bindings |
| Login fails through proxy | IP checking | Check IP vs. cert/network path; consider `disable_ip_matching` **only** after security review |
| `x509: certificate signed by unknown authority` calling CF API | CF API TLS | Configure `cf_api_trusted_certificates` properly; never disable TLS verification |
| Login fails due to signing time | Clock/signature window | Sync NTP, inspect signing time window limits |
| Login succeeds, yet `kv.get` receives 403 | KV v2 ACL policy | Inspect token policies and path `secret/data/apps/payment` |
| KV GET returns 404 or missing field | Secret/data | Verify mount, key, version, and fields in secret (not a missing-permission error) |
| Re-login fails after rotation | CA/client session | Verify new CA is trusted by Vault and new instance cert/key are readable |
| Token expired, revoked, or non-renewable | Session/token | Inspect TTL, role, and session auto-renewal or re-authentication behavior |

**Never fix errors by giving the app a root token**, removing UUID bindings, disabling TLS, or printing private keys/tokens to logs. Those mask symptoms while dangerously expanding access.

## 13. Scenario Questions and Exercises

**Scenario 1:** Two CF applications share one space, and only one should read `secret/data/apps/payment`. If the role only binds the space, what prevents the second app from logging in under that role? You must add `bound_application_ids` and review ACLs.

**Scenario 2:** Vault accepts the login, yet `VaultTemplate` throws 403 when reading the secret. Identify the issued token, inspect its attached policies, and compare the **KV v2 API path** against the ACL. Never conclude the certificate is wrong solely from a KV 403 error.

**Scenario 3:** After the platform rotates the identity CA, applications across the board fail to obtain new tokens. Establish a check sequence: CA trusted in Vault, newly issued instance certificates, certificate validity/CA chain, and connectivity to the CF API.

**Scenario 4:** An operations team wants to reuse the PCF token for end users logging into a website. Why does that violate the security model? The PCF token represents the **workload**, not individual users. APIs must still authenticate and authorize end users with dedicated user-auth mechanisms.

**Scenario 5:** A service moves from reading KV to calling Transit encryption and requesting PKI certificates. Does the CF role need to change? You can keep the workload authentication method, while **ACL policies must add the exact Transit/PKI API paths/capabilities**, enforcing least privilege and appropriate TTLs/leases.

## 14. Completion Criteria

You have completed this lesson when you can demonstrate all of the following:

1. Describe how **CF instance certificate + private key** produce identity proof, and why the Vault token appears only **after Vault CF auth succeeds**.
2. Explain the four login fields `role`, `cf_instance_cert`, `signing_time`, and `signature`, along with the roles of the CA, CF API, and UUID role bounds.
3. Write a read-only KV v2 policy and configure a role restricted to application/space/org.
4. Configure Spring Cloud Vault `PCF` authentication or Spring Vault Core `PcfAuthentication`, accessing secrets via `VaultTemplate`.
5. Verify a valid login, a rejected login, an authorized KV operation, and a denied KV operation.
6. Explain why TLS, CAs, private keys, token TTLs, and re-authentication must be managed in operations.

**Reference resources to consult by deployed version:**

- HashiCorp: [Cloud Foundry (CF) auth method](https://developer.hashicorp.com/vault/docs/auth/cf).
- HashiCorp: [Cloud Foundry auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/cf).
- Spring Vault: [Authentication — PCF](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Cloud Vault: [Authentication methods — Pivotal Cloud Foundry](https://docs.spring.io/spring-cloud-vault/reference/authentication.html).

The foundation of this lesson is **trusting PCF-managed identity, verifying cryptographic proof, and scoping rights via Vault roles/policies**. That pattern lets Java services receive secret access tailored to the workload and run KV, Transit, PKI, or leased-secret workflows without embedding long-lived Vault tokens in source code.
