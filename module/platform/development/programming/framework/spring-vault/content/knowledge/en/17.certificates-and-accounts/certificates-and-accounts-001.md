# ClientCertificateAuthentication and the cert Auth Method in Spring Vault

## 1. Objectives and Use Cases

In the **Certificates and Accounts** chapter of **Spring Vault**, a Java application can authenticate with HashiCorp Vault using a **workload X.509 certificate** instead of pre-distributing a Vault token or an AppRole RoleID/SecretID pair. HashiCorp Vault provides **TLS Certificate Authentication**, commonly referred to as the **`cert` auth method**. On the Java side, Spring Vault provides **`ClientCertificateAuthentication`** to log in using the certificate configured in the TLS client.

For example, the `order-service` has a client certificate issued by an internal CA. At deployment time, the platform provides a keystore containing the certificate and private key, along with a truststore to verify the Vault server. The service uses TLS to connect to Vault, calls `auth/cert/login` to obtain a token, and uses `VaultTemplate` to read `KV v2`; the token can later be used with Transit or PKI if allowed by the policy.

After this lesson, you can:

- Distinguish **TLS/mTLS**, **cert authentication**, **Vault tokens**, and **ACL policies**.
- Configure the `cert` auth method with trusted CAs/certificates, identity constraints, and least privilege.
- Prepare a client keystore, server truststore, and configure Spring Vault to use `ClientCertificateAuthentication`.
- Understand the login flow and verify it using the Vault CLI, HTTP API, and Java.
- Handle expired certificates, revocation, certificate rotation, token limits, and TLS errors.
- Design integration tests with positive and negative cases while protecting private keys and sensitive data.

## 2. How Do TLS Certificates Differ from Vault Tokens?

There are **two separate verification layers** (and subsequent auth/authorization steps):

| Layer | Evidence | Verifier | Result |
|---|---|---|---|
| TLS server verification | Vault server certificate and CA chain | Java HTTP client via **truststore** | Confirms the connection reaches a trusted server |
| TLS client certificate verification | Client certificate + proof of **private key** possession | Vault's TLS listener or a trusted proxy tier | Proves the client owns the key for the presented certificate |
| `cert` auth method | Certificate presented over the TLS connection, matching role/CA and constraints | Vault auth backend at `auth/cert/login` | Issues a **Vault token** with TTL and policies |
| Vault authorization | Vault token attached to the request | Vault's token/ACL system | Allows or denies KV reads, Transit encryption, PKI issuance, etc. |

**Key takeaway:** an HTTPS connection with client certificate verification **does not automatically create a Vault token**. To use cert auth, the workload must perform a login via `POST /v1/auth/cert/login`. Vault returns the token in the `auth.client_token` field; subsequent data requests use that token. Spring Vault wires together the login, session management, and `VaultTemplate` so the application does not have to attach token headers manually.

**Keystore ≠ truststore:**

- **Client keystore:** contains the **private key** and certificate (optionally with the intermediate chain) that Java presents during the TLS handshake. This is a secret asset that must be protected.
- **Client truststore:** contains trusted CAs for Java to verify the **Vault server** certificate; usually different from the CA that issues client certificates.
- **`auth/cert/certs/<name>` in Vault:** configuration of the public certificate or CA that **Vault accepts to authenticate the workload**. This is a Vault configuration object/entry, not a Java truststore.

The certificate used for login must be valid per X.509 and have an appropriate usage purpose; for `cert` auth, Vault accepts the Extended Key Usage **`ClientAuth` or `Any`**. A certificate that only has `serverAuth` is not suitable for client authentication.

## 3. How It Works with Spring Vault

```mermaid
sequenceDiagram
    participant App as Java workload
    participant TLS as Vault TLS listener
    participant Cert as cert auth method
    participant ACL as Token and ACL
    App->>TLS: HTTPS TLS handshake and client certificate
    TLS-->>App: TLS established, server and client verified
    App->>Cert: POST /v1/auth/cert/login (optional role)
    Cert->>Cert: Check CA/certificate, SAN/CN, validity, CRL/OCSP
    Cert-->>App: auth.client_token, TTL, policies
    App->>ACL: VaultTemplate.read using Vault token
    ACL-->>App: Data if token has read permission
```

The standard login endpoint is `POST /v1/auth/cert/login`. The request body **does not need to contain the private key or the entire certificate** because the proof is transmitted in the TLS session. You can send `{"name":"java-api"}` so Vault checks specifically against the `java-api` certificate role. If `name` is omitted, Vault may try all configured certificate roles; in applications, you should pin the appropriate role for predictable behavior.

When Spring Vault uses `ClientCertificateAuthentication`, that component is responsible for performing the login. `SessionManager` manages the issued Vault token; `VaultTemplate` uses that token for requests to secret engines.

## 4. Prerequisites Before Enabling cert Auth

The running example uses an **isolated test Vault environment** with placeholder names:

| Component | Illustrative Value |
|---|---|
| Vault | `https://vault.test.internal:8200` |
| Auth mount | `cert` |
| Cert role name | `java-api` |
| Client certificate DNS SAN | `order-service.test.internal` |
| KV v2 mount | `kv-e2e` |
| Test read key | `service/config` |
| Vault policy | `order-kv-read` |

Prerequisites to prepare:

1. The Vault listener has HTTPS enabled and accepts client certificates for cert auth: the listener configuration must have `tls_disable = false` and `tls_disable_client_certs = false`. Depending on the architecture, the TLS listener may require a client certificate immediately at the handshake or only require it during cert login. Verify the configuration against your Vault version and infrastructure.
2. The client has a valid **private key/certificate pair**. The certificate has EKU `clientAuth`, a DNS SAN matching `order-service.test.internal`, a valid CA chain, and is not expired.
3. Vault is configured to trust the client CA/certificate on the **cert role**. The provisioning system must protect the private key.
4. Java can verify the **Vault server** certificate via a truststore and hostname verification. Do not disable TLS verification to bypass lab errors.
5. An administrative machine in the test environment has permissions to enable auth methods, write policies, and configure roles. The Java workload **does not need** these administrative permissions.

If Vault sits behind a reverse proxy or load balancer that terminates TLS, there must be a mechanism to forward the certificate identity that is **trusted and controlled by Vault**, along with the corresponding listener configuration. Never allow clients to send an arbitrary forged header containing a certificate and treat it as authentication proof.

## 5. Setting Up the cert Auth Method and Policy in Vault

### 5.1. Create KV v2 and Policy for the Workload

Run the mount creation commands below only if the test environment **does not already have** those mounts:

```bash
# Use a scoped admin token in the test Vault.
vault auth enable -path=cert cert
vault secrets enable -path=kv-e2e -version=2 kv

vault kv put -mount=kv-e2e service/config feature=enabled
```

Define the policy `order-kv-read.hcl`:

```hcl
path "kv-e2e/data/service/config" {
  capabilities = ["read"]
}
```

```bash
vault policy write order-kv-read order-kv-read.hcl
```

The `data/` path is the HTTP ACL path for **KV v2**, which differs from the user-friendly path used by the `vault kv get` CLI command. This policy allows reading only that single secret. It does **not** allow issuing PKI certificates, decrypting with Transit, listing all keys, or altering certificate roles.

### 5.2. Register the Trusted CA/Certificate in the `java-api` Role

The example uses `client-ca.pem`, which is the **public CA certificate** used to issue certificates for the test workload; this file **does not** contain a private key:

```bash
vault write auth/cert/certs/java-api \
  display_name=java-api \
  certificate=@client-ca.pem \
  allowed_dns_sans="order-service.test.internal" \
  token_policies="order-kv-read" \
  token_ttl="15m" \
  token_max_ttl="1h"
```

When a role contains a CA, the client certificate must be issued by that trusted CA **and** satisfy all constraints, such as the DNS SAN above. Avoid trusting a broad CA without restricting identity: many other workloads issued by the same CA could be accepted if the role is overly permissive.

For a self-signed certificate dedicated to a single client, you can register the **client's own public certificate** instead of a CA. When rotating to a new key/certificate pair, you must update the trusted role if the configuration style does not accept the new certificate.

Useful additional options in the authentication policy include `allowed_common_names`, `allowed_uri_sans`, `allowed_email_sans`, `required_extensions`, `token_bound_cidrs`, `ocsp_enabled`, and CRL mechanisms. Choose constraints matching the **actual** certificate contents, especially preferring SANs over relying on legacy CNs.

You can inspect **role configuration metadata** without printing sensitive credentials:

```bash
vault read auth/cert/certs/java-api
```

Note: `auth/cert/certs/java-api` is a trust configuration in the cert auth backend, not an OS/LDAP account, and does not contain a workload login password.

## 6. Preparing Certificates and TLS Stores for Java

Assume the PKI system has issued the following to the workload:

- `order-client.crt`: X.509 certificate with EKU `clientAuth`.
- `order-client.key`: **private key** matching the client certificate.
- `client-intermediates.pem`: required intermediate CAs (if any).
- `vault-server-ca.pem`: CA to verify the Vault server's HTTPS certificate.

The certificate may be issued by Vault PKI or an enterprise PKI. **PKI issuing certificates** and **cert auth using a certificate to log in** are two separate functions: possessing a client certificate does not grant `pki/issue` permission.

### 6.1. Create a PKCS#12 Keystore for the Client

On a secure workstation, use OpenSSL to package the key and certificate into a password-protected keystore:

```bash
# Illustrative only; OpenSSL will prompt for an export password.
openssl pkcs12 -export \
  -inkey order-client.key \
  -in order-client.crt \
  -certfile client-intermediates.pem \
  -name vault-client \
  -out order-client.p12
```

**Do not commit** `order-client.key`, `order-client.p12`, keystore passwords, or secrets to Git. For containers/Kubernetes, distribute them using secret volumes, identity-based injection, or an appropriate secret management mechanism; restrict file read permissions in the runtime environment.

### 6.2. Create a Truststore to Verify the Vault Server

```bash
# Import the Vault server CA certificate into a dedicated truststore.
keytool -importcert -noprompt \
  -alias vault-server-ca \
  -file vault-server-ca.pem \
  -keystore vault-truststore.p12 \
  -storetype PKCS12
```

A dedicated truststore is only needed if the JVM does not already trust the CA that issued the Vault server certificate. **Do not confuse** `vault-server-ca.pem` with `client-ca.pem`: the first helps Java verify the **server**, while the second helps Vault verify the **client**.

For environments that only use PEM certificates, Spring Vault supports PEM configuration at the SSL layer; this lesson uses PKCS#12 to clearly illustrate the boundary between keystore and truststore.

## 7. Logging In via the Vault CLI and HTTP API

### 7.1. Verify Credentials Before Java Integration

```bash
vault login -method=cert \
  -ca-cert=vault-server-ca.pem \
  -client-cert=order-client.crt \
  -client-key=order-client.key \
  name=java-api
```

- `-ca-cert` is the CA of the **Vault TLS server**.
- `-client-cert` and `-client-key` are the workload's TLS identity.
- `name=java-api` selects the certificate role configured at `auth/cert/certs/java-api`.
- Command success shows that Vault issues a token, but **does not prove** the token has permissions beyond the assigned policies.

The `vault login` command may print or store the token in the CLI environment. Run it only on a protected lab machine; never copy output containing a token into documentation, tickets, or CI logs.

### 7.2. Corresponding HTTP API

```http
POST /v1/auth/cert/login
Content-Type: application/json

{"name": "java-api"}
```

This `curl` example prints only the **HTTP status code**, avoiding leaking the token in output:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out "cert login: HTTP %{http_code}\n" \
  --request POST \
  --cacert vault-server-ca.pem \
  --cert order-client.crt \
  --key order-client.key \
  --header "Content-Type: application/json" \
  --data '{"name":"java-api"}' \
  "https://vault.test.internal:8200/v1/auth/cert/login"
```

Upon successful login, Vault returns an `auth` object containing `client_token`, TTL, the `renewable` flag, and policies. The secret response body is discarded in this example so logs only record the status. In full tests, read the token **in memory** and call an allowed endpoint without printing the token.

If the listener requires a client certificate during the TLS handshake itself, a missing certificate causes the handshake to fail before Vault processes HTTP; if the listener accepts the handshake but the role does not match, `auth/cert/login` is typically rejected by Vault.

## 8. Configuring `ClientCertificateAuthentication` in Spring Vault

The following Java example uses **Spring Vault 4.1** APIs. For projects pinned to another Spring Vault version, consult the Javadoc for that version: 3.x versions use constructors based on `RestOperations`, whereas the 4.1 API prefers `VaultClient`.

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
public class CertificateVaultConfiguration
        extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
                URI.create(required("VAULT_ADDR")));
    }

    @Override
    public SslConfiguration sslConfiguration() {
        return SslConfiguration.create(
                new FileSystemResource(required("VAULT_CLIENT_KEYSTORE")),
                required("VAULT_CLIENT_KEYSTORE_PASSWORD").toCharArray(),
                new FileSystemResource(required("VAULT_SERVER_TRUSTSTORE")),
                required("VAULT_SERVER_TRUSTSTORE_PASSWORD").toCharArray()
        );
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        ClientCertificateAuthenticationOptions options =
                ClientCertificateAuthenticationOptions.builder()
                        .path("cert")
                        .role("java-api")
                        .build();

        // Client TLS is configured by sslConfiguration().
        return new ClientCertificateAuthentication(options, vaultClient());
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
```

Set the environment variables at runtime (do not store passwords in the repository):

| Variable Name | Meaning |
|---|---|
| `VAULT_ADDR` | Vault HTTPS URL, e.g. `https://vault.test.internal:8200` |
| `VAULT_CLIENT_KEYSTORE` | Path to `order-client.p12` containing key and cert |
| `VAULT_CLIENT_KEYSTORE_PASSWORD` | Workload PKCS#12 password |
| `VAULT_SERVER_TRUSTSTORE` | Path to `vault-truststore.p12` |
| `VAULT_SERVER_TRUSTSTORE_PASSWORD` | Truststore password |

`SslConfiguration` only takes effect with a compatible HTTP client. According to the Spring Vault documentation, when using custom SSL configuration for Spring Vault as shown above, you need **Apache HttpComponents on the classpath** and should verify that the actual request factory uses that SSL configuration. Do not assume every HTTP client loads the keystore automatically just because the file exists on disk.

In production environments, you do not necessarily have to pass passwords via environment variables if your platform supports more secure mechanisms (mounted secret files, secret injection, or keystores managed by workload identity). The example uses environment variables to make runtime dependencies explicit.

### 8.1. Using `VaultTemplate` After Login

When `CertificateVaultConfiguration` is registered in the Spring context, the configuration class creates the corresponding `SessionManager` and `VaultTemplate`. Business code only needs `VaultTemplate`:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultServiceConfigReader {

    private final VaultTemplate vaultTemplate;

    public VaultServiceConfigReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    @SuppressWarnings("unchecked")
    public String readFeatureFlag() {
        VaultResponse response = vaultTemplate.read(
                "kv-e2e/data/service/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("KV secret not found");
        }

        // KV v2: payload resides under data.data.
        Object raw = response.getData().get("data");
        if (!(raw instanceof Map<?, ?> values)) {
            throw new IllegalStateException("Unexpected KV v2 response");
        }

        Object flag = values.get("feature");
        if (!(flag instanceof String result)) {
            throw new IllegalStateException("Feature flag missing");
        }
        return result;
    }
}
```

In the example above, the test value is `enabled`. The path `kv-e2e/data/service/config` corresponds to KV v2 and the registered read policy. In a real application, you can use the `opsForVersionedKeyValue` API instead of manually unwrapping the map structure, depending on versioning and data type needs.

**Do not log the entire `VaultResponse`**: returned data may contain passwords, keys, or tokens, even if the sample secret in this lesson is only a configuration flag.

### 8.2. With Spring Cloud Vault

When an application uses **Spring Cloud Vault**, `CERT` authentication can be configured through the library's properties, using the corresponding keystore/truststore and `cert-auth-path`/role. Property names and YAML schemas must match the exact **Spring Cloud Vault version** in the project; do not mix Spring Cloud Vault configuration with the raw JavaConfig API above without determining which bean owns `SessionManager`.

## 9. Authorization Policies and Certificate Management

A deployment should separate responsibilities clearly:

| Principal | Required Permissions | What Should Not Be Granted |
|---|---|---|
| Test Vault admin | Enable auth mount, configure cert role, policy, create KV fixture | Do not use admin tokens inside workloads |
| PKI/CA | Issue, renew, and revoke client certificates | Do not automatically grant read access to all secrets |
| Java workload | Client private key/certificate and token with least-privilege policy | Do not grant `sudo`, `root`, mount admin, or broad cert-issuance permissions |
| Monitoring | Read status and redacted logs | Does not need access to private keys, tokens, or secret payloads |

TLS certificates have a **Not Before/Not After** lifecycle and can be revoked via CRL or OCSP depending on Vault configuration. A Vault token issued after login has its own **TTL/renewability and separate lifecycle**:

- Rotating a client certificate **does not automatically revoke** already-issued Vault tokens.
- Revoking a certificate invalidates **new logins** when revocation checking is configured and enforced appropriately; existing tokens must be handled separately if access must be cut off immediately.
- `LifecycleAwareSessionManager` can renew/re-authenticate tokens according to policy; when replacing a keystore, ensure the **TLS client/SSL context actually reloads the new certificate**. Replacing the `.p12` file on disk does not guarantee a running HTTP client automatically reloads it.
- If a role trusts a shared CA, restrict workload identities via SANs/extensions, certificate issuance policies, and ACL permissions. A broad CA does not mean every workload gets permission to read the same secrets.

Do not confuse **the certificate used to authenticate the workload** with certificates **issued by the Vault PKI engine for clients or other services**. A workload only has permission to call `pki/issue` if its token is granted the corresponding policy; cert auth only solves the login step.

## 10. Common Errors and Diagnostics

| Symptom | Likely Error Location / Cause | How to Check |
|---|---|---|
| `SSLHandshakeException`, `PKIX path building failed` | Java does not trust the **server** certificate's CA | Check truststore, Vault server cert chain, hostname/SAN |
| TLS handshake rejected due to client certificate | Key/cert not loaded, wrong private key, expired, unsuitable EKU, listener requires cert | Check keystore alias, key password, cert chain, TLS listener, and redacted TLS logs |
| `auth/cert/login` returns 4xx | Role mismatch, untrusted CA, wrong SAN/CN, or revoked certificate | Check role `auth/cert/certs/java-api`, SAN names, CRL/OCSP, Vault error message |
| Login succeeds but KV read returns 403 | Token lacks `read` for `kv-e2e/data/service/config` | Check token policies and KV v2 ACL path |
| KV request succeeds even though client cert just expired | Session is still using the already-issued Vault token | Check token lifecycle; force **a new login in tests** to verify the certificate |
| Replaced `.p12` but old certificate is still used | HTTP client/SSLContext is caching key material | Recreate the client/session or use a verified reload mechanism; test a fresh login |
| Login fails after CA rotation | New CA not registered or chain incomplete | Update trusted role, intermediate chain, plan overlap window before removing old CA |
| 5xx, timeout, connection lost | Vault unavailable, gateway or network failure | Monitor health/latency, bounded retries, distinguish infrastructure errors from certificate errors |

Do not conflate a `403` at the **login** step with a `403` when **reading a secret**: the former relates to the certificate and role, while the latter relates to the token's policy. If the `cert` auth method is mounted under a different name, both the CLI command and `options.path(...)` must use that exact mount name.

When monitoring, collect login counts, success/failure rates, processing latency, token re-authentication counts, remaining certificate validity, CRL/OCSP status, and CA rotation timestamps. Never log private keys, Vault tokens, keystore passwords, secret contents, raw HTTP authentication bodies, or `auth.client_token` responses.

## 11. Practicing Controlled Integration Testing

Run tests against a test Vault with independent test certificates and KV v2 keys containing no real secrets. You can use Vault in a container/test namespace; when real TLS is needed, the listener must be fully configured with a server certificate and cert auth. Avoid defaulting to a Vault dev HTTP listener because **cert auth tests require real TLS**.

### 11.1. Positive Scenario

1. Issue a client certificate with DNS SAN `order-service.test.internal` and EKU `ClientAuth` from the test CA registered in `java-api`.
2. Build `order-client.p12` and the Vault server truststore; verify the TLS connection.
3. Run `vault login -method=cert name=java-api` to verify the Vault configuration independently of Java.
4. Start the Spring context with `CertificateVaultConfiguration`. Call `VaultServiceConfigReader.readFeatureFlag()`; expect `enabled`.
5. Verify the login event in the test audit log and the token's policies (via a safe inspection mechanism), without **printing the token**.
6. When the token is renewed or re-authenticated, observe the session behavior according to your actual Spring Vault version.

### 11.2. Negative Scenarios

| Case | Changed Input | Expected Result |
|---|---|---|
| E1 | Omit client private key or use wrong keystore password | Cannot establish TLS client identity / initialize a valid client |
| E2 | Point Java truststore to a CA that did not issue the server cert | TLS server validation fails |
| E3 | Certificate issued by a CA not registered in the cert role | Vault login is rejected |
| E4 | Certificate valid per CA but DNS SAN violates `allowed_dns_sans` | Vault login is rejected |
| E5 | Client cert expired or revoked with revocation checking enabled | Handshake or new login fails depending on configuration |
| E6 | Token issued successfully but policy lacks permission for `data/service/config` | KV read returns an authorization error |
| E7 | Rotate certificate without creating a new client/session | Old certificate/token may still be used; test must not report rotation PASS |
| E8 | Vault returns 5xx or times out | Application classifies it as an infrastructure error and applies bounded retry |

You must **perform a fresh login** when testing an expired or revoked certificate. If you reuse a `VaultTemplate` holding a still-valid old token, a successful KV read does not prove the old certificate is still accepted.

To practice rotation, issue certificate B with the proper SAN, update the keystore, and refresh the HTTP client/SSL context per your deployment mechanism; ensure the new login uses B. Only revoke certificate A after confirming B works and having a plan to handle old tokens according to security requirements.

## 12. Self-Check Knowledge Quiz

**Question 1:** Java has verified the Vault server certificate using the truststore. Does that alone give the application permission to read secrets?

**Answer:** No. That only verifies the **server** in TLS. The workload must also present a client certificate, log in via the `cert` auth method to receive a Vault token, and have a policy for the data path.

**Question 2:** Why can a client certificate issued by an enterprise CA still be rejected by Vault at login?

**Answer:** Vault might not trust that CA in the `cert` role, or the certificate might fail DNS SAN/CN/extension constraints, EKU, validity period, or revocation rules. A shared CA does not replace workload identity constraints.

**Question 3:** Why is replacing the keystore on disk while the application still reads KV successfully not enough to conclude rotation succeeded?

**Answer:** The HTTP client may hold the old SSL context, and `SessionManager` may hold the old token. You need to recreate or refresh the client/session via a deterministic mechanism and **observe a fresh login** with the new certificate.

**Question 4:** If `auth/cert/login` succeeds but `VaultTemplate.read` returns 403, which layer should you inspect?

**Answer:** The token's ACL policies and the KV v2 path (`kv-e2e/data/service/config`). Success at the authentication layer does not grant default access to all secret engines.

## 13. Technical References

- [Spring Vault – Authentication Methods: TLS certificate authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault – `ClientCertificateAuthentication` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/ClientCertificateAuthentication.html)
- [Spring Vault – HTTP Client Support and SSL configuration](https://docs.spring.io/spring-vault/reference/vault/client-support.html)
- [HashiCorp Vault – TLS Certificates auth method](https://developer.hashicorp.com/vault/docs/auth/cert)
- [HashiCorp Vault – TLS Certificate auth method HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/cert)

**Practical conclusion:** `ClientCertificateAuthentication` uses the workload's TLS certificate to **log in to Vault and obtain a token**, after which `VaultTemplate` performs data operations using the authorized token. Security quality depends simultaneously on private key protection, CA and SAN constraints, TLS configuration, token lifecycle, ACLs, and testing fresh logins during certificate rotation.
