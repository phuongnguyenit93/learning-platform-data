# Keystore Containing the Client Certificate and Private Key

When a Java application connects to HashiCorp Vault over HTTPS, the **client keystore** can hold a private key and X.509 certificate pair to prove the application's identity during the TLS handshake. This is an essential component if the application uses **TLS certificate authentication** (`cert` auth method) to obtain a Vault token. Spring Vault provides `VaultTemplate`, `ClientCertificateAuthentication`, and SSL configuration to connect to Vault in this scenario.

This lesson belongs to the **Certificates and Accounts** chapter of the `SPRING_VAULT` module. The goal is to understand what a keystore contains, create and inspect a keystore, distinguish it from a truststore, configure it properly for Spring Cloud Vault or Spring Vault Core, and operate safely when a certificate expires or is rotated. After authentication, the Vault token must still comply with **authorization policies** for KV secrets, token/lease lifecycles, Transit encryption, and PKI.

## 1. What Components Does a Keystore Contain?

An X.509 certificate is **public** data attesting to the subject, issuer, public key, validity period, and extensions such as Key Usage/Extended Key Usage. A corresponding **private key** resides in protected client storage and is used to perform cryptographic operations proving key possession during the TLS handshake.

A keystore is a storage structure that can hold one or more entries:

| Entry in Java KeyStore | Contents | Role in Spring Vault |
| --- | --- | --- |
| `PrivateKeyEntry` | **Private key** and certificate chain: leaf certificate + intermediate(s), sometimes with root | Provides the application's TLS identity when Vault requests a client certificate |
| `trustedCertEntry` | Trusted certificate, **contains no private key** | Typically used in a truststore to trust the CA that issued the server certificate |
| Alias | Name to select an entry, e.g. `vault-client` | Helps the KeyManager choose the appropriate key/certificate pair |
| Store password | Password to open/protect the keystore | Should not be hardcoded in Git or container images |
| Key password | Password protecting a private key entry if the format/provider supports separating them | May need to be configured separately from the store password |

**Core distinction:** having only `client.crt` or `ca.crt` is not enough for a client to prove its identity via mTLS. You need both the **private key matching the public key in the leaf certificate** and a TLS client that actually loads this entry. Conversely, a truststore is used to verify the **Vault server certificate**, so it only needs trusted CA/public certificates.

```mermaid
flowchart LR
    A["client.p12<br/>PrivateKeyEntry: vault-client<br/>Private key + client certificate chain"] --> B["TLS client KeyManager"]
    C["truststore.p12<br/>trustedCertEntry: vault-server-ca"] --> D["TLS client TrustManager"]
    B --> E["HTTPS to Vault"]
    D --> E
    E --> F["POST /v1/auth/cert/login"]
    F --> G["Vault token"]
    G --> H["VaultTemplate: KV / Transit / PKI"]
```

`client.p12` and `truststore.p12` can be two separate files. Separating them helps manage file permissions and update CA chains or client certificates independently, even though Java KeyStore technically allows holding both private keys and trusted certificates in the same file.

## 2. Common Formats: PKCS#12, JKS, and PEM

| Format | Common Extensions | Notes |
| --- | --- | --- |
| **PKCS#12** | `.p12`, `.pfx` | Recommended choice for modern Java applications; can bundle private key, leaf cert, and certificate chain |
| **JKS** | `.jks` | Traditional Java keystore format; still works if supported by configuration and JDK |
| **PEM** | `.pem`, `.crt`, `.key` | Represents certificates/private keys as text blocks; can be imported into PKCS#12 or used directly if the version/client library supports it |

A PEM file with `-----BEGIN CERTIFICATE-----` blocks contains only certificates. A private key file has headers such as `-----BEGIN PRIVATE KEY-----` or `-----BEGIN ENCRYPTED PRIVATE KEY-----`. Do not store unencrypted private keys in source repositories and do not print key file contents to logs.

For a keystore used for certificate authentication, check at least: **presence of a `PrivateKeyEntry`**, certificate chain with the correct issuer, unexpired leaf certificate, matching private key, appropriate Extended Key Usage (typically `TLS Web Client Authentication`), and properly configured alias and key password. If the entry is only a `trustedCertEntry`, the TLS client cannot present that key/certificate pair as its own identity.

## 3. Creating `client.p12` from an Issued Certificate and Key

Suppose the PKI team provides:

- `client.crt`: application certificate with `Extended Key Usage: clientAuth`;
- `client.key`: private key from the exact key pair matching `client.crt`;
- `intermediate-ca.pem`: one or more intermediate CA certificates to complete the chain;
- `vault-server-ca.pem`: trusted CA to verify Vault's HTTPS server (may differ from the CA that issued the client certificate).

Run the following commands only with **test materials/keys** or authorized keys, in a directory with restricted access permissions. `openssl` will prompt for the PKCS#12 export password:

```bash
openssl pkcs12 -export \
  -inkey client.key \
  -in client.crt \
  -certfile intermediate-ca.pem \
  -name vault-client \
  -out client.p12
```

Example using `keytool` to inspect the entry type:

```bash
keytool -list -v \
  -keystore client.p12 \
  -storetype PKCS12 \
  -alias vault-client
```

Expected output includes:

```text
Alias name: vault-client
Entry type: PrivateKeyEntry
Certificate chain length: 2
Owner: CN=orders-api
Issuer: CN=Example Issuing CA
...
ExtendedKeyUsages: clientAuth
```

This is **illustrative output**: actual chain length and extension contents depend on the certificate. If `keytool` reports `trustedCertEntry`, you may have imported only `client.crt` without the private key. If you encounter `UnrecoverableKeyException` or `bad decrypt`, check the store/key passwords and input format before assuming the Vault server is at fault.

You can verify the certificate and CA chain without printing the private key:

```bash
openssl x509 -in client.crt -noout -subject -issuer -dates -ext extendedKeyUsage
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem client.crt
```

`root-ca.pem` in the second command must be the actual root that issued the client chain; do not substitute `vault-server-ca.pem` if they belong to two different PKIs. Being able to verify the chain on a development machine also does not guarantee that the **Vault cert auth role** already trusts that CA.

### Creating a Truststore for the Vault Server

For Java to verify Vault's HTTPS certificate when the CA is not in the JDK's default truststore:

```bash
keytool -importcert \
  -alias vault-server-ca \
  -file vault-server-ca.pem \
  -keystore truststore.p12 \
  -storetype PKCS12
```

The `keytool` command prompts for a password and asks to confirm trusting the certificate. Only accept a CA verified by an administrator through a trusted channel. A truststore does not require a private key. If the Vault server uses a certificate from a public CA already trusted by the JDK, a separate truststore may not be necessary.

## 4. Certificate Authentication Flow with Vault

Two things happen at **two layers**:

1. **TLS transport:** Java presents the client certificate and proves possession of the private key; at the same time, Java verifies Vault's HTTPS certificate using the truststore.
2. **Vault `cert` auth method:** the application calls `POST /v1/auth/cert/login`; Vault matches the client certificate against configured certificates/CAs, subject/SAN/extension constraints, and roles, then issues a **Vault client token** if valid.

```mermaid
sequenceDiagram
    participant App as Spring Vault app
    participant TLS as Vault TLS listener
    participant Auth as Vault cert auth backend
    participant KV as Vault KV v2
    App->>TLS: TLS handshake: present client certificate
    TLS-->>App: TLS session established if cert is valid at transport layer
    App->>Auth: POST /v1/auth/cert/login (optional name)
    Auth->>Auth: Check certificate role, CA/leaf, subject/SAN
    Auth-->>App: auth.client_token + policies + TTL
    App->>KV: GET /v1/secret/data/payments, X-Vault-Token
    KV-->>App: secret if policy permits
```

For `cert` auth, the client must use HTTPS and the Vault listener must allow client certificates (`tls_disable=false`, `tls_disable_client_certs=false`). The TLS listener can be configured to **request a client certificate only when available**; not every configuration enforces client certificates for all endpoints. Do not blindly set `tls_require_and_verify_client_cert=true` if other applications use non-certificate auth methods.

Vault must have the `cert` backend role configured separately; having a keystore and establishing TLS from Java does not automatically grant permission to read secrets.

Illustrative example for a Vault administrator in a test environment:

```bash
vault auth enable cert

# Option 1: trust a specific client certificate
vault write auth/cert/certs/orders-api \
  display_name=orders-api \
  policies=orders-read \
  certificate=@client.crt \
  ttl=1h
```

If you want to authorize a **chain of certificates signed by a CA**, configure the role with the appropriate CA and constrain client certificate attributes (such as `allowed_common_names`, `allowed_dns_sans`, `allowed_uri_sans`) per workload identity. Avoid trusting all client certificates issued by a shared CA without additional constraints.

Example minimal Vault policy for a KV v2 secret:

```hcl
path "secret/data/payments" {
  capabilities = ["read"]
}
```

Note that `auth/cert/certs/orders-api` is the **role/certificate name** used to log in; `orders-read` is the **policy** attached to the Vault token; `vault-client` is the **alias in PKCS#12**. These are three names at three different layers and do not have to match.

## 5. Configuring Spring Cloud Vault with PKCS#12

Example for Spring Boot using a Spring Cloud Vault version that supports `spring.config.import` and `spring.cloud.vault.ssl.*` properties:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: CERT
      ssl:
        key-store: file:/run/secrets/vault/client.p12
        key-store-type: PKCS12
        key-store-password: ${VAULT_KEYSTORE_PASSWORD}
        trust-store: file:/run/secrets/vault/truststore.p12
        trust-store-type: PKCS12
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
        cert-auth-path: cert
```

Here, `authentication: CERT` selects Vault TLS certificate auth; `key-store` loads the private key and certificate chain; `trust-store` verifies the Vault HTTPS server; `cert-auth-path: cert` corresponds to the `auth/cert` mount on the Vault server. The `file:` path assumes certificates are mounted via a secret volume. `VAULT_KEYSTORE_PASSWORD` and `VAULT_TRUSTSTORE_PASSWORD` must be supplied securely at runtime, avoiding Git, image layers, or logs.

**Depending on the Spring Cloud Vault version**, `spring.cloud.vault.ssl.role` may be used to select a cert role; this property was introduced in the **Spring Cloud Vault 5.0** line. Do not add a property just because you saw it in newer documentation if your project uses an older version. If no role is specified, Vault cert auth may attempt to match the certificate against trusted roles according to backend rules. To configure a role accurately in older branches, check your library version or use Spring Vault Core's `ClientCertificateAuthentication` configuration.

Different HTTP client implementations support Spring Cloud Vault SSL configuration in different ways; the Spring Vault documentation recommends using Apache HttpComponents compatible with your client version to apply `SslConfiguration`. If `key-store` is configured yet the TLS handshake still does not send a certificate, identify the **actual HTTP client and SSL factory** in use rather than only checking property binding.

If an application needs a client certificate for mTLS while **authenticating to Vault via AppRole/Kubernetes/AWS**, it can still configure a keystore at the transport layer; in that case, `authentication` is the actual method rather than `CERT`. A keystore and a Vault auth method are not the same concept.

## 6. Using Spring Vault Core Directly

For applications that construct `VaultTemplate` themselves, the starting point is `org.springframework.vault.support.SslConfiguration`. Example creating an SSL configuration:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.vault.support.SslConfiguration;

SslConfiguration ssl = SslConfiguration.create(
    new FileSystemResource("/run/secrets/vault/client.p12"),
    System.getenv("VAULT_KEYSTORE_PASSWORD").toCharArray(),
    new FileSystemResource("/run/secrets/vault/truststore.p12"),
    System.getenv("VAULT_TRUSTSTORE_PASSWORD").toCharArray()
);
```

The snippet above **creates an SSL configuration**; it does not automatically configure `VaultTemplate`. The application must use a `ClientHttpRequestFactory`/HTTP client that supports that keystore and truststore when constructing the client to connect to Vault. How the factory is created depends on the Spring Vault, Spring Framework, and HTTP client versions on the classpath; consult the `ClientHttpRequestFactoryFactory` Javadoc or the SSL mechanism for your version. Without this step, instantiating `SslConfiguration` will not make the certificate appear in the TLS handshake.

When you need to specify a **key password** or **alias**:

```java
import org.springframework.vault.support.SslConfiguration;
import org.springframework.vault.support.SslConfiguration.KeyConfiguration;
import org.springframework.core.io.FileSystemResource;

SslConfiguration ssl = SslConfiguration.forKeyStore(
    new FileSystemResource("/run/secrets/vault/client.p12"),
    System.getenv("VAULT_KEYSTORE_PASSWORD").toCharArray(),
    KeyConfiguration.of(
        System.getenv("VAULT_KEY_PASSWORD").toCharArray(),
        "vault-client"
    )
);
```

This configures **only the keystore**, so you still need to supply a truststore or rely on appropriate default trust anchors to verify the Vault server. Depending on your setup, the alias can matter when the same file holds multiple `PrivateKeyEntry` items.

Spring Vault Core provides a dedicated authentication client:

```java
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.ClientCertificateAuthentication;
import org.springframework.vault.authentication.ClientCertificateAuthenticationOptions;

// Example inside a configuration class extending AbstractVaultConfiguration
@Override
public ClientAuthentication clientAuthentication() {
    ClientCertificateAuthenticationOptions options =
        ClientCertificateAuthenticationOptions.builder()
            .path("cert")
            .role("orders-api")
            .build();

    return new ClientCertificateAuthentication(options, vaultClient());
}
```

The `vaultClient()` pattern applies to **Spring Vault 4.1+**; older branches have constructors based on `RestOperations` or `RestClient`. More important than constructor names: the client used for login must **have the SSL keystore configured beforehand**, and `SessionManager` must use this `ClientAuthentication` to obtain/maintain the Vault token for `VaultTemplate`.

## 7. Inspecting Keystore Contents Directly in Java

You do not need to connect to Vault to verify whether a keystore contains a **private key entry** with the expected alias:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.X509Certificate;

public class ClientKeystoreInspector {
    public static void main(String[] args) throws Exception {
        char[] storePassword =
            System.getenv("VAULT_KEYSTORE_PASSWORD").toCharArray();
        char[] keyPassword =
            System.getenv("VAULT_KEY_PASSWORD").toCharArray();

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(
                Path.of("/run/secrets/vault/client.p12"))) {
            store.load(in, storePassword);
        }

        String alias = "vault-client";
        KeyStore.Entry entry = store.getEntry(
            alias, new KeyStore.PasswordProtection(keyPassword));

        if (!(entry instanceof KeyStore.PrivateKeyEntry privateKeyEntry)) {
            throw new IllegalStateException(
                "Alias does not contain a client private key");
        }

        X509Certificate certificate =
            (X509Certificate) privateKeyEntry.getCertificate();
        certificate.checkValidity();

        // Display only public metadata; never print the private key.
        System.out.println("Subject: " + certificate.getSubjectX500Principal());
        System.out.println("Issuer: " + certificate.getIssuerX500Principal());
        System.out.println("Chain length: "
                + privateKeyEntry.getCertificateChain().length);
    }
}
```

The example requires **Java 17+** and both environment variables to be set. With typical PKCS#12 files, the key password may match the store password; if there is no separate password, set `VAULT_KEY_PASSWORD` to the store password via your secret manager. `certificate.checkValidity()` only checks validity dates and **does not verify the CA chain, Vault hostname, or Vault auth role**. Those checks must happen in TLS/trust validation and Vault integration tests.

## 8. Connection to Vault PKI and Certificate Lifecycle

The Vault PKI secrets engine can **issue** X.509 client certificates when a PKI role permits it. There are two flows for managing private keys:

| Issuance Approach | Where Is the Private Key Generated? | Operational Implications |
| --- | --- | --- |
| Application or provisioning system creates a CSR and sends it to Vault PKI for signing | On the client/provisioner side | The private key never leaves its origin, providing stronger secret control |
| Call Vault PKI's issue API to generate both key and certificate | Vault generates the key and returns the private key in the response when using this mode | Requires a secure transport and storage path; never log payloads containing private keys |

In both cases, before using **certificate authentication**, you need a valid `PrivateKeyEntry` in the keystore and the Vault cert auth backend trusting the corresponding leaf/CA. A **PKI issue role** used to sign certificates and a **cert auth role** used to log in to Vault are two separate configurations.

A certificate may expire while an already-issued Vault token still has remaining TTL. Conversely, a Vault token may expire and require re-authentication while the certificate is still valid. In addition:

- **Keystore rotation:** update `client.p12` and related configuration; verify that the HTTP client/SSLContext picks up the new certificate. Simply replacing the file under a mounted volume does not guarantee every Java client reloads automatically.
- **Cert auth role rotation:** verify CA trust, issuer, subject/SAN, role binding, and ACLs before switching to the new certificate; plan an overlapping validity window to avoid downtime.
- **Certificate revocation:** update the revocation source compatible with Vault cert auth and PKI processes; when immediate access reduction is needed, revoke active Vault tokens according to operational procedures.
- **Token/lease lifecycle:** use Spring Vault's session/token lifecycle to handle TTL/renewal; this flow is independent of X.509 expiration.
- **Transit and KV/PKI:** a certificate is merely a way to obtain a Vault token; token policies continue to govern `read`, `update`, `create`, or `delete` permissions on each endpoint.

For organizations with certificates issued by multiple CAs, track the issuing source, serial number, expiry date, and intermediate CA rotation schedule. Do not share one client keystore across all applications when workloads and access permissions need to be separated.

## 9. Testing and Common Troubleshooting

### Three Levels of Testing

| Level | What Is Verified? | Tools / Ideas |
| --- | --- | --- |
| Static check | PKCS#12 exists, correct alias, `PrivateKeyEntry`, certificate within validity period | `keytool`, `openssl`, Java `KeyStore` |
| HTTP/TLS test | Client presents cert, server chain verified, SSLContext selects right alias | Test HTTPS server requiring client certificates; WireMock/MockWebServer with TLS config |
| Vault integration test | `cert` auth actually issues a Vault token, policies allow/deny expected paths, works across rotation | Test Vault instance with TLS listener, cert auth mount and role; Spring Vault/`VaultTemplate` |

**You cannot verify private key presentation merely by mocking `ClientAuthentication.login()`**. The hard part lies in the TLS handshake, so you need at least one HTTPS test against a server requesting a client cert or a test Vault configured with corresponding TLS.

A solid integration test follows these steps:

1. Use a test CA to generate a leaf certificate with EKU `clientAuth`, package `client.p12`, and create a truststore with the test server CA.
2. Start a test Vault with a TLS listener accepting client certificates and a cert auth role bound to the proper leaf/CA.
3. Connect over HTTPS, log in with `ClientCertificateAuthentication`, and obtain a Vault token.
4. Verify `VaultTemplate` can read `secret/data/payments` per policy and is denied on other paths.
5. Repeat with a wrong alias, a keystore missing the private key, an expired certificate, an untrusted client CA, and a wrong server truststore.
6. Clean up Vault roles, tokens, and all test certificates after the test.

### Issue Isolation Table

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| `UnrecoverableKeyException` / `keystore password was incorrect` | Wrong store/key password, wrong keystore type, corrupted file | `keytool -list -storetype PKCS12`, check alias/password |
| TLS `bad_certificate` or `certificate_required` | Client did not send certificate, missing private key entry, invalid CA, or TLS listener requires client cert | Check `PrivateKeyEntry`, cert chain, KeyManager, and listener |
| `PKIX path building failed` | Client cannot verify the **Vault server** chain | Truststore, server CA/hostname/certificate chain |
| `No subject alternative names matching` | Vault server certificate does not match URL hostname | Server certificate SAN and `spring.cloud.vault.uri` |
| TLS succeeds but `POST /auth/cert/login` returns `403` | Vault cert role does not match leaf/CA/subject/SAN or wrong auth path | Vault auth mount, role, allowed names, certificate validity |
| Vault login OK but KV read returns `403` | Vault token lacks capability or uses wrong KV v1/v2 path | Token policies, KV mount/path `secret/data/...` |
| New certificate mounted but app still sends old certificate | SSLContext/HTTP client has not reloaded the keystore | Reload/restart strategy and new alias/cert fingerprint |

During investigation, enable enough logging to see **handshake timing, selected alias, error codes, and Vault auth path**, without printing passwords, private keys, session secrets, or Vault tokens. Scoped SSL debugging can be used in test environments; avoid emitting full traces to production log systems.

## 10. Hands-On Exercise

**Scenario:** a Java service named `orders-api` needs to access the KV v2 secret `secret/data/payments` using Vault TLS certificate authentication. The PKI team provides `client.crt`, `client.key`, `intermediate-ca.pem`, and the Vault server CA.

1. Create `client.p12` with alias `vault-client` and `truststore.p12` containing the Vault HTTPS server CA; explain how the two files differ.
2. Use `keytool` to confirm `PrivateKeyEntry` and certificate chain; use `openssl` to check validity dates, EKU, and issuer.
3. Configure Spring Cloud Vault with `authentication: CERT`, paths to both keystores, type `PKCS12`, and passwords from environment variables.
4. Configure a test Vault cert auth role `orders-api` assigning policy `orders-read`; verify login via `/v1/auth/cert/login` and then read the expected secret.
5. Try removing the private key from the keystore, using a wrong truststore, and assigning an insufficient policy; distinguish TLS errors, cert auth errors, and Vault policy errors.
6. Replace the client certificate before expiration; verify that the HTTP client presents the new certificate, the old certificate is revoked per process, and Vault tokens are managed with proper TTL.

**Completion criteria:** clearly understand `PrivateKeyEntry` vs `trustedCertEntry`, create a PKCS#12 with private key and client certificate, configure SSL and certificate authentication at the proper layers, protect secrets, and test both positive and negative cases across TLS/Vault auth/Vault policy.

## References

- Spring Vault — [Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html), TLS certificate authentication section.
- Spring Vault — [HTTP Client Support and SSL Configuration](https://docs.spring.io/spring-vault/reference/vault/client-support.html).
- Spring Cloud Vault — [Authentication Methods](https://docs.spring.io/spring-cloud-vault/reference/authentication.html), TLS certificate authentication section.
- Spring Cloud Vault — [Common Application Properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html).
- HashiCorp Vault — [TLS Certificates Auth Method](https://developer.hashicorp.com/vault/docs/auth/cert), and [Cert Auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/cert).
