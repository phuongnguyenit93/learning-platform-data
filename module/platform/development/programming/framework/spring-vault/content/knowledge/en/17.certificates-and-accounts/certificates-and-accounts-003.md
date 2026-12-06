# Certificate Role Names and Custom Auth Mounts in Spring Vault

## 1. Context: Why Must You Specify Both the Role and the Mount?

In the **SPRING_VAULT** module, Java applications use `VaultTemplate` to access HashiCorp Vault: reading KV secrets, invoking Transit encryption, requesting certificates via PKI, and calling other APIs based on Vault policies. In the **Certificates and Accounts** chapter, an important authentication method is **TLS client certificate authentication** (commonly called `cert` auth).

Suppose the `orders-service` application has its own X.509 certificate and wants to log in to Vault to obtain a token with read-only access to `secret/data/orders`. The organization operates multiple environments and chooses the authentication mount `cert-apps` instead of the default `cert` mount. Three names must then align:

- **Auth method type**: `cert`, specifying the plugin that authenticates via client certificates.
- **Auth mount path**: `cert-apps`, the actual path of an auth method instance in Vault.
- **Certificate role name**: `orders-service`, the trusted certificate/CA entry and token policy belonging to **that exact mount**.

The login request goes to `POST /v1/auth/cert-apps/login`, carrying the certificate in the TLS session and optionally sending the role name `orders-service` in the JSON body. The login outcome is a **Vault token**, used for subsequent `VaultTemplate` calls.

This lesson helps you:

1. Distinguish **certificate auth role**, **auth mount**, **Vault policy**, **PKI issuance role**, and **X.509 certificate**.
2. Register a role under a custom auth mount and call the correct login endpoint.
3. Configure Spring Vault's `ClientCertificateAuthentication` with `.path(...)` and `.role(...)`, along with key store/trust store setup.
4. Distinguish TLS errors, role mismatches, wrong mounts, tokens missing policies, and expired/revoked certificates.
5. Test configurations with least privilege, without exposing private keys, certificate bundles, or Vault tokens.

**Scope note:** this lesson focuses on the **certificate auth method** and role/mount naming. The PKI secrets engine is explained so it is not confused with the certificate issuance process; it does not replace workload authentication.

## 2. Commonly Confused Terms

| Concept | Example | Where Does It Live? | Purpose |
| --- | --- | --- | --- |
| Auth method type | `cert` | Vault system | Plugin type that verifies TLS client certificates |
| Auth mount path | `cert-apps` | Specific authentication mount | Endpoint prefix `auth/cert-apps/...` |
| Certificate auth role | `orders-service` | `auth/cert-apps/certs/orders-service` | Trusted cert/CA, matching constraints, and policies for issued tokens |
| Vault ACL policy | `orders-kv-read` | Vault policy store | Permits actions on paths such as `secret/data/orders` |
| Certificate/CA | Client certificate, private key, issuer CA | TLS/X.509 | Proves possession of the private key and trust chain |
| PKI secrets engine mount | `pki-workloads` | Secrets engine | Issues/signs/revokes certificates via `pki-workloads/...` |
| PKI issuance role | `orders-client` | `pki-workloads/roles/orders-client` | Defines CN/SAN, TTL, and key usages of issued certificates |

The two roles serve **completely different functions**:

- `auth/cert-apps/certs/orders-service`: decides whether a **presented client certificate** is allowed to **log in to Vault** and receive a token.
- `pki-workloads/roles/orders-client`: decides whether a **certificate issuance or signing request** satisfies PKI issuance policies.

The same word "role" appears across many auth methods (AppRole, Kubernetes, JWT, Azure, AWS...), but you **cannot** take a role name from one backend and use it on another without configuring it there.

### Complete Identifier Example

```text
Auth method type          = cert
Auth mount path           = cert-apps
Certificate auth role     = orders-service
Certificate role config   = auth/cert-apps/certs/orders-service
Certificate login URL     = /v1/auth/cert-apps/login
Vault token policy        = orders-kv-read

PKI secrets mount         = pki-workloads
PKI issuance role         = orders-client
PKI issuance URL          = /v1/pki-workloads/issue/orders-client
KV v2 mount               = secret
KV read URL               = /v1/secret/data/orders
```

**Custom mounts do not change the plugin type**: `vault auth enable -path=cert-apps cert` creates a mount of **type `cert`** at path **`cert-apps`**. It does not create a new auth method of type `cert-apps`.

## 3. Authentication Flow and Certificate Path

```mermaid
sequenceDiagram
    autonumber
    participant Java as orders-service
    participant TLS as Vault TLS listener
    participant Cert as Vault cert auth at cert-apps
    participant Token as SessionManager
    participant KV as Vault KV v2

    Java->>TLS: Connect over HTTPS, present client certificate
    TLS->>TLS: TLS negotiation and verification per configuration
    Java->>Cert: POST /v1/auth/cert-apps/login {"name":"orders-service"}
    Cert->>Cert: Check certificate/CA, role, and constraints
    Cert-->>Token: Vault client token + policies + TTL
    Token-->>Java: Provide Vault token
    Java->>KV: GET /v1/secret/data/orders + X-Vault-Token
    KV-->>Java: Secret or ACL error
    opt Token needs renewal/re-login
        Token->>Cert: Renew Vault token or re-login depending on lifecycle
    end
```

There are **two independent verification layers**:

1. **TLS/X.509 and cert auth**: Does the server trust and receive the client certificate? Does the cert auth role accept that certificate, and do constraints such as SAN/EKU/CRL/OCSP pass?
2. **Vault ACL**: Does the newly issued Vault token have a suitable policy to read `secret/data/orders`, use Transit, or request a PKI certificate?

Presenting a client certificate during TLS setup does not mean the client has already been granted a Vault token. The `auth/cert-apps/login` step is what issues the Vault token. For subsequent Vault requests, the HTTP client configuration may continue presenting the client certificate at the TLS layer; at the Vault API layer, access is evaluated by the Vault token.

## 4. Naming Custom Auth Mounts in Vault

### 4.1. Default Mount and Custom Mount

If an operator runs:

```bash
vault auth enable cert
```

The auth method is mounted at `auth/cert/`. To isolate application or environment scopes:

```bash
# Run by an operator with auth method admin permissions.
vault auth enable -path=cert-apps cert

# Verify the actual mount type and path.
vault auth list
```

Once the `cert-apps/` mount exists, the following paths are valid:

| Operation | API Path at Mount `cert-apps` |
| --- | --- |
| Register CA/leaf certificate and role | `POST /v1/auth/cert-apps/certs/orders-service` |
| Read back role | `GET /v1/auth/cert-apps/certs/orders-service` |
| List certificate roles | `LIST /v1/auth/cert-apps/certs` |
| Log in with client certificate | `POST /v1/auth/cert-apps/login` |

In Vault, the same `cert` type can be mounted multiple times (for example, `cert-apps`, `cert-ops`). Each mount has its own trusted CAs, roles, and policies. A role named `orders-service` in `cert-apps` does not automatically exist in `cert-ops`.

**Do not** construct paths by duplicating prefixes: if the path is `cert-apps`, requests go to `auth/cert-apps/login`, not `auth/auth/cert-apps/login` or `auth/cert-apps/certs/orders-service/login`.

### 4.2. Helpful Naming Conventions

- Name mounts by **management group and authentication scope**, such as `cert-apps`, `cert-partners`, or `cert-admins`. Avoid overly generic names when Vault serves many workload groups.
- Name roles after the workload and trusted certificate set, such as `orders-service` or `billing-client`. Cert role names are often normalized to lowercase; use consistent lowercase/kebab-case.
- Document the mount explicitly in operations docs, secret deployments, Helm values, Spring configs, alerts, and runbooks; changing a mount path means **changing an endpoint**.
- Only create a new mount when there is an administrative reason (separating trust anchors, revocation policies, ownership, or auth role rules); do not create a mount per pod as that increases operational overhead.
- With Vault Enterprise namespaces, paths are resolved within the **exact namespace**; configure matching namespace and auth paths on server and client, without assuming every environment shares the same namespace.

## 5. Configuring a Certificate Role Under That Mount

### 5.1. Sample Policy for the Workload

Suppose the `secret` mount is **KV v2** and the `orders-service` application only needs to read the `orders` key:

```hcl
# orders-kv-read.hcl
path "secret/data/orders" {
  capabilities = ["read"]
}
```

An operator writes the policy into Vault:

```bash
vault policy write orders-kv-read orders-kv-read.hcl
```

The auth role only **attaches policy names**; actual permissions are checked by Vault when each API path is accessed. If the service later calls `transit/encrypt/orders` or `pki-workloads/issue/orders-client`, it must have a policy with appropriate capabilities specifically for that path.

### 5.2. Registering a Trusted Certificate or CA

The `orders-service` role lives under `auth/cert-apps/certs/orders-service`. Example role trusting a dedicated CA that issues certificates for the `orders-service` workload:

```bash
# client-issuing-ca.pem is the CA that verifies CLIENT certificates.
# It is not a private key and not the CA used to verify Vault server TLS.
vault write auth/cert-apps/certs/orders-service \
  certificate=@client-issuing-ca.pem \
  allowed_dns_sans="orders.internal.example" \
  token_policies="orders-kv-read" \
  token_ttl="30m" \
  token_max_ttl="4h"
```

**Example assumptions:** the actual certificate presented to Vault has DNS SAN `orders.internal.example` and is validly signed by the CA above; the client certificate is intended for TLS client authentication (Extended Key Usage `ClientAuth` or `Any`) and is neither expired nor revoked.

| Field | Meaning |
| --- | --- |
| `certificate` | PEM certificate of the trusted CA or specific certificate used to match clients |
| `allowed_dns_sans` | Constrains valid DNS SANs, reducing the risk of other certs from the same CA logging into this role |
| `allowed_common_names` | Optional Common Name constraint; prefer appropriate SANs for DNS identification |
| `required_extensions` | Can constrain extension OIDs for specialized identity designs |
| `token_policies` | List of policies assigned to Vault tokens when the role matches |
| `token_ttl` and `token_max_ttl` | Token lifetime limits at the auth role level, still bounded by Vault/system mount limits |

If you only trust a CA without constraining CN/SAN/extensions, another certificate issued by the same CA can match the role. When certificates share a common CA, design additional constraints or separate CAs/mounts by trust boundary. Never set `allowed_dns_sans=*` or wildcard policies in real environments just to bypass login errors.

**Verify after writing:**

```bash
vault read auth/cert-apps/certs/orders-service
vault list auth/cert-apps/certs
```

Read back the configuration to confirm the certificate/CA, allowed SANs, policies, and TTL match your intent; do not assume a `vault write` exit code of 0 means the configuration is semantically right.

### 5.3. Client Certificate, Trust Store, and Vault Server Certificate

Three TLS artifacts are frequently confused:

| Artifact | Who Holds It? | Role |
| --- | --- | --- |
| **Client certificate + private key** | Java application, in a keystore or secure secret mount | Java proves it possesses the private key matching the certificate presented in TLS |
| **Trusted client CA/certificate** | Vault cert auth role (or relevant TLS listener configuration) | Vault verifies the client certificate when performing cert authentication |
| **Vault server CA certificate** | Java truststore | Java verifies Vault's HTTPS endpoint, preventing server spoofing |

The keystore must contain the **private key** and required certificate chain; a plain `.crt` file is not enough for Java to perform client-auth TLS. Never upload a private key to `auth/cert-apps/certs/orders-service`: the role trusts a public certificate/CA and does not store the application's private key.

The Vault listener must support HTTPS and client certificates (for example `tls_disable=false` and `tls_disable_client_certs=false`). Settings like `tls_require_and_verify_client_cert` or reverse proxy forwarding must be designed around how strictly mTLS is enforced across request types hitting the listener.

### 5.4. Inspecting Certificates with OpenSSL (Without Printing Private Keys)

```bash
# Verify validity dates, Subject, SAN, and EKU of the client certificate:
openssl x509 -in orders-client.pem -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage

# Check that the certificate is signed by the trusted CA:
openssl verify -CAfile client-issuing-ca.pem orders-client.pem
```

`openssl verify` validates the signature and chain; it **does not replace** Vault's role constraints, revocation checks, or policy rules. With multiple intermediate CAs, verify the full real-world chain and configure Vault accordingly.

## 6. Logging In with an Explicit Role Name

### 6.1. CLI with a Custom Auth Mount

Example where the workload has test certificate `orders-client.pem` and private key `orders-client.key`:

```bash
vault login \
  -method=cert \
  -path=cert-apps \
  -ca-cert=vault-server-ca.pem \
  -client-cert=orders-client.pem \
  -client-key=orders-client.key \
  -no-print \
  name=orders-service
```

Understand each parameter:

- `-method=cert`: authentication method type.
- `-path=cert-apps`: mount of that method in Vault.
- `name=orders-service`: **certificate role name**, not necessarily the X.509 CN; the role must still match the actual certificate.
- `-ca-cert=vault-server-ca.pem`: CA for the **client to verify the Vault server**.
- `-client-cert` and `-client-key`: certificate and private key used in the TLS session.
- `-no-print` prevents the CLI from printing the token; a configured token helper may still save the token after login, so use a controlled test machine and clean up afterward.

To confirm the exact login endpoint and inspect only non-sensitive metadata:

```bash
curl --silent --show-error --fail \
  --cacert vault-server-ca.pem \
  --cert orders-client.pem \
  --key orders-client.key \
  --header 'Content-Type: application/json' \
  --request POST \
  --data '{"name":"orders-service"}' \
  'https://vault.example.internal:8200/v1/auth/cert-apps/login' \
  | jq '{policies: .auth.policies, ttl: .auth.lease_duration, renewable: .auth.renewable}'
```

The example avoids printing `.auth.client_token`. During practice, proxies/tracers and HTTP debugging tools must also avoid recording responses containing tokens.

### 6.2. What Happens If You Omit the Role Name?

Vault cert auth can log in **without** sending `name`. In that case, the method tries to find a matching role among the trusted certificate configurations of the **invoked mount**. This can work when roles and certificates are simple, but **you should not rely on Vault picking the intended role** if multiple roles have overlapping CAs/certificates and different policies.

Specifying `name=orders-service` ensures the authentication request is evaluated under one chosen role, avoiding hard-to-debug behavior. However, a role name **does not replace** presenting a valid certificate; an attacker who knows the role name without possessing the trusted private key/certificate still cannot log in.

## 7. Configuring Spring Vault Core with a Custom Role and Auth Mount

### 7.1. `ClientCertificateAuthenticationOptions`

Spring Vault provides:

- `ClientCertificateAuthentication`: performs login using a TLS client certificate and returns a Vault token.
- `ClientCertificateAuthenticationOptions.builder().path(...)`: selects the auth mount.
- `ClientCertificateAuthenticationOptions.builder().role(...)`: selects the certificate role; `role` is **optional**, but should be explicitly set for production workloads.
- `SslConfiguration`: supplies the keystore/truststore to the HTTP client performing TLS.
- `SessionManager`: manages the Vault token after login so `VaultTemplate` can reuse it.

Two lines capture the core of this lesson:

```java
ClientCertificateAuthenticationOptions options =
    ClientCertificateAuthenticationOptions.builder()
        .path("cert-apps")
        .role("orders-service")
        .build();
```

The path passed to `path(...)` is the **mount name `cert-apps`**, not `auth/cert-apps` and without `/login`. Do not pass the role path `auth/cert-apps/certs/orders-service` into `path(...)`.

### 7.2. Self-Contained JavaConfig Example

The following example uses **Spring Vault 4.1.x** APIs (constructor taking `VaultClient`). The application has two JKS files on a dedicated filesystem, and passwords are provided securely via environment variables. When using older Spring Vault versions, check the corresponding constructor (`RestOperations`/`RestClient`) in the Javadoc for your project's exact version.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.ClientCertificateAuthentication;
import org.springframework.vault.authentication.ClientCertificateAuthenticationOptions;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;
import org.springframework.vault.support.SslConfiguration;

@Configuration
public class OrdersVaultConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public SslConfiguration sslConfiguration() {
        // client.jks: private key + certificate chain of orders-service
        // vault-truststore.jks: CA for verifying the Vault server
        return SslConfiguration.create(
            new FileSystemResource("/run/secrets/vault/client.jks"),
            requiredEnv("VAULT_KEYSTORE_PASSWORD").toCharArray(),
            new FileSystemResource("/run/secrets/vault/vault-truststore.jks"),
            requiredEnv("VAULT_TRUSTSTORE_PASSWORD").toCharArray()
        );
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        ClientCertificateAuthenticationOptions options =
            ClientCertificateAuthenticationOptions.builder()
                .path("cert-apps")
                .role("orders-service")
                .build();

        // Spring Vault 4.1+: uses VaultClient
        return new ClientCertificateAuthentication(options, vaultClient());
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
```

**Conditions for the example to work:**

1. The JKS files exist and the JVM has read permissions; the key entry matches the real certificate and the password is correct. If the private key has a separate password/alias, configure `KeyConfiguration` appropriately.
2. The Spring Vault HTTP client actually applies `SslConfiguration`. For setups using `Apache Http Components` for custom SSL, include the compatible HTTP client dependency/BOM version (e.g. Apache HttpClient 5 for Spring Vault 4.x). Do not simply configure a keystore and assume every client backend uses it.
3. The Vault server uses a TLS certificate matching hostname `vault.example.internal` and is trusted by `vault-truststore.jks`.
4. Vault has auth mount `cert-apps` and certificate role `orders-service`, and the certificate matches its constraints.
5. The auth role grants appropriate policies for the APIs `VaultTemplate` actually calls.

File paths and environment variables are illustrative only. For production, use tightly permissioned secret mounts and rotation mechanisms rather than putting keystores/private keys on the classpath or committing them to Git.

### 7.3. Proving `VaultTemplate` Uses the Issued Token

Once authenticated, business code only needs `VaultOperations`:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecrets {

    private final VaultOperations vault;

    public OrdersSecrets(VaultOperations vault) {
        this.vault = vault;
    }

    public void verifyOrdersSecret() {
        // Assumes KV v2 secret, mount 'secret', key 'orders'
        VaultResponse response = vault.read("secret/data/orders");

        if (response == null) {
            throw new IllegalStateException("Secret not found");
        }
        // Do not log the response or Vault token.
    }
}
```

- `ClientCertificateAuthentication.login()` issues a Vault token via `auth/cert-apps/login`.
- `SessionManager` reuses the token and, where applicable, manages renewal/re-login.
- `VaultTemplate` calls `secret/data/orders` and Vault evaluates access against ACL policies.
- Each KV read does not require a new cert login; however, separate TLS connections may still perform TLS handshakes according to client configuration.

**Do not use a certificate auth role name to automatically choose a PKI issuance role**. The two authorization systems are independent.

### 7.4. Spring Cloud Vault Uses Different Properties from Spring Vault Core

If your project uses **Spring Cloud Vault** for ConfigData or bootstrap property sources, you can configure certificate auth via properties. Example for the **Spring Cloud Vault 5.x** line supporting `spring.cloud.vault.ssl.role`:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: CERT
      ssl:
        key-store: file:/run/secrets/vault/client.jks
        key-store-password: ${VAULT_KEYSTORE_PASSWORD}
        key-store-type: JKS
        trust-store: file:/run/secrets/vault/vault-truststore.jks
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
        trust-store-type: JKS
        cert-auth-path: cert-apps
        role: orders-service
```

**Version gate:** Spring Cloud Vault documentation lists `spring.cloud.vault.ssl.role` starting from **5.0**. In older releases lacking this property, do not assume adding `role` to YAML will be honored; either upgrade to a compatible version or configure authentication using a compatible Java extension. `cert-auth-path` belongs under `ssl`, not `spring.cloud.vault.authentication.path`.

Spring Cloud Vault may need to log in **very early during application startup**. When using short-lived certificates, ensure the keystore is mounted and readable before bootstrap runs.

## 8. Distinguishing Certificate Auth Roles from PKI Roles

### 8.1. A PKI Issuance Role Is a Different Object

The Vault PKI secrets engine can dynamically issue X.509 certificates according to role policies. For example, an operator has set up a CA/issuer at secrets mount `pki-workloads` and created a role:

```bash
vault secrets enable -path=pki-workloads pki

# Role illustration only; the PKI engine needs a configured issuer/CA
# before it can issue valid certificates.
vault write pki-workloads/roles/orders-client \
  allowed_domains="internal.example" \
  allow_subdomains=true \
  client_flag=true \
  server_flag=false \
  max_ttl="24h"
```

Now a workload that has **already logged in to Vault via some auth method** and has a policy allowing writes to `pki-workloads/issue/orders-client` can request a certificate:

```bash
vault write pki-workloads/issue/orders-client \
  common_name="orders.internal.example" \
  ttl="1h"
```

The response from `issue` may contain a **private key** alongside the certificate bundle; protect it as a high-sensitivity secret. If you want Vault to only sign a CSR while keeping the private key on the client, use the `sign` endpoint and corresponding CSR workflow.

### 8.2. Calling the Right PKI Mount from Spring Vault

Assuming the application already holds a Vault token with an appropriate policy, Spring Vault can call:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

// Used by a service already authenticated and authorized for PKI issuance.
VaultCertificateRequest request =
    VaultCertificateRequest.create("orders.internal.example");

VaultCertificateResponse certificate =
    vaultOperations.opsForPki("pki-workloads")
        .issueCertificate("orders-client", request);

// Do not log the certificate bundle as it may contain a private key.
```

Here:

- `"pki-workloads"` is the **secrets engine mount** passed to `opsForPki(...)`.
- `"orders-client"` is the **PKI issuance role** passed to `issueCertificate(...)`.
- Neither value is `cert-apps` or `orders-service` from **certificate auth**.

This also highlights a bootstrap problem: if an application can **only** log in to Vault using a certificate it does not yet have, it cannot call Vault PKI to request its first certificate via that same method. You need a trusted initial provisioning path (bootstrap provisioner, Vault Agent, another identity, separate control plane, etc.) before configuring the keystore/cert auth. Afterward, rotation and TLS client updates can be automated.

### 8.3. Quick Reference Table

| Scenario | Correct API/Vault Path | Java Spring Vault |
| --- | --- | --- |
| Use existing certificate to get a Vault token | `auth/cert-apps/login` | `ClientCertificateAuthenticationOptions.path("cert-apps").role("orders-service")` |
| Read certificate auth role configuration | `auth/cert-apps/certs/orders-service` | Admin API call, normally outside business apps |
| Request a new certificate from PKI engine | `pki-workloads/issue/orders-client` | `vault.opsForPki("pki-workloads").issueCertificate("orders-client", request)` |
| Read a KV v2 secret | `secret/data/orders` | `vault.read("secret/data/orders")` or KV API |
| Call Transit encrypt | `transit/encrypt/orders` | `vault.opsForTransit()` when authorized by policy |

## 9. Common Role and Mount Mismatch Scenarios

### 9.1. Choosing the Wrong Mount

Vault is configured with `auth/cert-apps`, but Spring uses `path("cert")`. The client may then:

- Receive a `404` error because `auth/cert/login` does not exist.
- Or log in **to a different cert mount** if Vault also happens to have `auth/cert` enabled, resulting in unexpected roles and policies.

Check `vault auth list`, the namespace identifier, and the path recorded in request audit logs. Do not assume "plugin type `cert` means the mount must be `cert`."

### 9.2. Role Name Mismatch

Spring sends `role("orders-service")`, but Vault only has `auth/cert-apps/certs/orders-prod`, or the certificate matches another role. Vault will reject login for the requested role.

Resolution: read `auth/cert-apps/certs` and the specific role; verify the name, SAN/subject/issuer, and TLS credentials. **Do not remove the `role` option as a workaround** if the intent is to bind the service to a specific identity/policy.

### 9.3. TLS Succeeds but Vault Login Is Rejected

A successful TLS handshake only proves both sides established a connection under TLS rules. Vault cert auth may still reject the login because:

- The certificate is not trusted under that **specific auth mount**.
- The certificate lacks or has the wrong EKU (`ClientAuth` / `Any`).
- CN/SAN/extensions do not match the role.
- The certificate or issuer is expired, revoked, or rejected by CRL/OCSP.
- A proxy/LB terminated TLS without forwarding client certificate info through a mechanism trusted and properly configured in Vault.

Distinguish HTTP errors from `auth/cert-apps/login` from Java/SSL handshake errors.

### 9.4. Login Succeeds but KV/Transit/PKI Returns 403

When a Vault token is issued but `VaultTemplate.read("secret/data/orders")` fails with `403 permission denied`, check:

1. Whether the `orders-service` role attaches the right `token_policies`.
2. Which policies the active Vault token carries; whether the session is holding a stale token.
3. Whether the KV mount is actually KV v2. For KV v2, the policy path is typically `secret/data/orders`, not `secret/orders`.
4. Whether the policy grants `read` on the exact path; Transit/PKI require different capabilities/paths.
5. Whether the request targets the right Vault namespace and mount.

Regenerating a client certificate or renaming a role **does not elevate a Vault token's permissions** if the policy is misconfigured.

## 10. Tokens, Certificates, and Expirations Have Separate Lifecycles

| Object | Example Duration | Operations |
| --- | --- | --- |
| Client X.509 certificate | Valid for hours/days/months depending on PKI | Must be renewed/reissued before `notAfter`, updating TLS key material |
| Vault login token | TTL 30 minutes, max TTL 4 hours | Spring Vault may renew or re-login depending on `SessionManager`, renewability, and auth role |
| TLS connection | Per pool/keep-alive | New connections present the certificate per the current TLS configuration |
| Dynamic secret / PKI certificate lease | Per engine and configuration | Managed with its own lifecycle; not automatically renewed just because the Vault token renews |

For example, suppose the certificate is valid until 18:00 and a Vault token is issued at 17:50 with a 30-minute TTL:

- Requests using the Vault token still depend on token TTL/revocation and ACL policies.
- When Spring Vault has to **re-authenticate** after 18:00, the expired certificate can cause cert login to fail.
- To rotate a certificate inside a keystore, ensure the **HTTP client/SSL context reloads** the new key material. Replacing a file on disk does not guarantee every connection pool or SSL context reloads automatically.
- If a CA or cert role is rotated, plan a trust overlap period and revoke old artifacts cleanly; do not remove the old CA before all workloads receive new certificates.
- Vault supports CRL/OCSP revocation checks as configured on the cert auth method. Monitor revocation update sources and behavior when revocation infrastructure is unavailable.

Managing certificates differs from managing **accounts/passwords** in `userpass`: userpass uses username/password to obtain a token; cert auth relies on a private key and trust chain. Both produce a Vault token, but their credential payloads and mounts differ (`auth/userpass/login/<username>` vs `auth/cert-apps/login`). Never take a `userpass` "username" and pass it to `role(...)` in client certificate auth.

## 11. Layered Diagnostic Checklist

| Symptom | Suspected Layer | Verification Steps |
| --- | --- | --- |
| `javax.net.ssl.SSLHandshakeException` | TLS client/server | Vault server hostname/CA, client key/cert, EKU, listener config, truststore |
| `keyStore password was incorrect` or missing key entry | Java keystore | Check path, type (JKS/PKCS12), password, alias, private key, and read permissions |
| `POST /auth/cert-apps/login` returns 404 | Vault routing | `vault auth list`, namespace, `.path("cert-apps")` |
| Login 400/403 with specified role | Vault cert auth | `auth/cert-apps/certs/orders-service`, CA/leaf, SAN/CN, EKU, CRL/OCSP |
| Login succeeds but wrong policies | Auth role/token | Check `token_policies`, identity alias/mount, safe token lookup |
| KV read 403 after login | Vault ACL | `secret/data/orders` path and capabilities matching KV v2 |
| Works initially, fails after rotation | Certificate/SSL context | Whether new cert was loaded, CA/role changed, or token is still valid |
| Works in one environment, fails in another | Mount/namespace config | Compare `vault auth list`, role names, truststores, and Vault URLs across environments |

**Recommended monitoring:** cert login counts and failures by mount/role, token renewal failures, certificate expiry, TLS handshake errors, policy denials by API path, CRL/OCSP status, and auth mount changes. Vault audit logging helps distinguish `auth/cert-apps/login` from `secret/data/orders`, but never put private keys, Vault tokens, or secret contents into metrics or logs.

## 12. Verifiable Hands-On Labs

### Lab A — Testing Correct and Incorrect Mounts

1. Set up an isolated test Vault and a test client certificate signed by a trusted CA.
2. Mount `cert` at `cert-apps`, create role `orders-service`, and write policy `orders-kv-read` as shown in the examples.
3. Log in via CLI with `-method=cert -path=cert-apps name=orders-service`, inspecting policy/TTL with a token-redacting tool.
4. Switch to `-path=cert` and record the error/different role; restore `cert-apps`.
5. Confirm the auth type remains `cert`, while the endpoint depends on the mount.

**Expected result:** identify three non-interchangeable identities: **type**, **mount**, and **role**.

### Lab B — Testing Roles and Policies

1. Use a certificate whose DNS SAN matches `allowed_dns_sans`: login to role `orders-service` succeeds.
2. Try a nonexistent `name` or a certificate with a mismatched SAN: login is rejected.
3. Restore the valid certificate/role and remove KV read permission in the test policy: login may still succeed while KV returns `403`.
4. Restore the policy; ensure you never use a root token to evaluate workload permissions.

**Expected result:** distinguish **trust/role failures** from **Vault ACL failures**.

### Lab C — Testing Spring Vault and Keystores

1. Package the client key/certificate chain into a properly formatted JKS or PKCS12, placing keystore and truststore in a secure test directory.
2. Configure Spring Vault with `.path("cert-apps")`, `.role("orders-service")`, and `SslConfiguration`.
3. Perform a KV read with `VaultOperations`. Observe in audit logs that cert login and the KV API appear separately.
4. Perform multiple reads using a single shared `VaultTemplate` bean; compare login count against KV read count.
5. Test a keystore missing the private key, a truststore that does not trust the Vault server, and an incorrect auth path; record which layer fails.
6. Revoke/update the test certificate or simulate certificate expiration; observe re-login behavior without affecting production certificates.

**Expected result:** verify Spring Vault binds to the right custom auth mount/role, reuses tokens, and produces diagnosable errors.

### Lab D — PKI Role vs Certificate Auth Role

1. On a test Vault **with a configured CA/issuer**, create PKI secrets mount `pki-workloads` and role `orders-client`.
2. Using a Vault token with an appropriate issue policy, execute `pki-workloads/issue/orders-client`.
3. Inspect the issued certificate bundle while protecting the private key; do not print the raw response.
4. Compare with `auth/cert-apps/login`: endpoints, goals, and returned data differ.
5. If you want to use the new certificate to log in to Vault, configure a cert role trusting the corresponding CA/leaf and load the certificate/key into the TLS client.

**Expected result:** understand why a **PKI role that issues certificates** and a **cert auth role that verifies certificates** are not interchangeable.

## 13. Self-Assessment Questions

1. How do type `cert`, mount `cert-apps`, and role `orders-service` differ?
2. Why does `POST /auth/cert-apps/login` not include the role name in the URL?
3. If `role(...)` is omitted in Spring Vault, how does Vault cert auth handle the request? What risk arises if multiple roles match the certificate?
4. Do `.path("cert-apps")` and `.path("auth/cert-apps")` mean the same thing?
5. How do the Vault server truststore, client keystore, and trusted CA in a cert role differ in purpose?
6. If the TLS handshake succeeds but cert login returns 403, which constraints should you inspect?
7. If cert login succeeds but `secret/data/orders` returns 403, should you check the certificate or the Vault policy first?
8. Can `pki-workloads/issue/orders-client` be called when the application does not yet have a Vault token?
9. When a certificate on disk is rotated, why is it sometimes necessary to reload the TLS client/connection pool?
10. Why does a role bound to a shared CA need SAN/CN/extension constraints and certificate revocation management?

## 14. Key Takeaways and References

- A **cert auth role** is a certificate/CA trust configuration under a **specific auth mount**. The **mount path** determines the login URL; the **role name** selects the configuration record within that mount.
- `ClientCertificateAuthenticationOptions.path("cert-apps").role("orders-service")` binds Spring Vault to the right role/mount. The keystore/truststore must be applied to the HTTP client performing TLS.
- After login, `VaultTemplate` uses a Vault token governed by ACL policies; do not confuse certificate auth with PKI certificate issuance or `userpass` account credentials.
- A PKI role governs **certificate issuance** at a secrets mount; a cert auth role governs **logging in with an existing certificate** at an auth mount.
- Protect private keys, configure minimal TTLs and policies, constrain certificate subjects/SANs, and monitor renewal/rotation and layered authentication errors.

Official documentation to verify APIs by version:

- [Spring Vault — Authentication Methods: TLS Certificate](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — HTTP Client Support and SSL Configuration](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
- [Spring Vault 4.1 — ClientCertificateAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ClientCertificateAuthentication.html)
- [Spring Vault 4.1 — ClientCertificateAuthenticationOptions](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ClientCertificateAuthenticationOptions.html)
- [Spring Cloud Vault — Authentication and cert-auth-path/role](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [HashiCorp Vault — TLS Certificates Auth Method](https://developer.hashicorp.com/vault/docs/auth/cert)
- [HashiCorp Vault — Cert Auth API: role and login](https://developer.hashicorp.com/vault/api-docs/auth/cert)
- [HashiCorp Vault — Authentication Concept and custom mounts](https://developer.hashicorp.com/vault/docs/concepts/auth)
- [HashiCorp Vault — PKI Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/pki/setup)
