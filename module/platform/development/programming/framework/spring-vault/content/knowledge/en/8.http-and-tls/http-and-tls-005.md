# Keystores and Client Certificates When Needed

## 1. When Does a Spring Vault Application Need a Client Certificate?

A Java application using **Spring Vault** usually accesses **HashiCorp Vault** over HTTPS for workload authentication and uses `VaultTemplate` for KV secrets, tokens/leases, Transit encryption, and PKI. In a standard HTTPS connection, **the Vault server presents a certificate** so Java can verify the server's identity. Java needs a **truststore** holding trusted CAs, but does not necessarily need its own client certificate.

Some environments also require **mutual TLS (mTLS)**: both the server and the application prove their identities using X.509 certificates. In that case, Java must have a **client certificate** and its matching **private key**. In Java deployments, these are typically managed as a **keystore**, such as a PKCS#12 (`.p12`) file.

It is important to distinguish three layers:

| Layer | Purpose | Typical Components |
| --- | --- | --- |
| **Server-verifying HTTPS** | Java verifies it is talking to the right trusted Vault/proxy. | Java truststore; checking CA chain and server SAN/hostname. |
| **Client-verifying mTLS** | Vault listener or gateway verifies Java possesses a valid private key. | Client keystore with private key and certificate chain; trusted CA on the server side. |
| **Vault authentication & policy** | Vault determines which token the workload receives and which API paths it can read/write. | Kubernetes, AppRole, token, or Vault certificate auth; policies and tokens/leases. |

**Succeeding at mTLS does not automatically grant Vault access.** Vault still needs an appropriate authentication mechanism and token/policy to authorize APIs such as `/v1/secret/data/...`, Transit, or PKI. Conversely, a valid Vault token cannot get a client past a TLS listener that mandates a client certificate unless Java presents a valid certificate.

## 2. Two-Way Verification Flow

```text
 Java / Spring Vault                       Vault TLS listener or gateway
 ┌───────────────────┐                     ┌─────────────────────────┐
 │ truststore: CA    │                     │ server certificate + key│
 │ keystore: cert+key│                     │ trusted client CA       │
 └───────────────────┘                     └─────────────────────────┘
           │                                           │
           │────────── TLS ClientHello ───────────────►│
           │◄──────── server certificate ──────────────│
           │  Verify CA, validity, SAN/hostname        │
           │◄──────── request client certificate ──────│
           │────────── client certificate ────────────►│
           │────────── prove private key possession ──►│
           │  Server verifies chain, client cert       │
           │◄════════ TLS connection established ══════│
           │────────── HTTP Vault API /v1/... ────────►│
           │                 AuthN + policy at Vault   │
```

This diagram illustrates the logical flow of the TLS handshake; exact message ordering and proof-of-possession steps differ across TLS versions. **The private key is never sent over the network** during the handshake.

In an HTTPS connection with mTLS, the client performs two independent roles:

1. **Server verification:** uses the truststore, checks the CA chain, and checks that **the hostname in the URL** matches a Subject Alternative Name (SAN) on the server certificate.
2. **Client identity proof:** when requested by the server, selects the appropriate certificate in the keystore and uses the private key to prove possession.

A client certificate does not replace Java verifying the server certificate. In systems using two-way TLS, the two sides often have **separate CAs/trust anchors**, even if an organization manages both within the same PKI infrastructure.

## 3. How Do Truststores, Keystores, and Certificate Chains Differ?

### 3.1. What Does a Client Keystore File Contain?

A PKCS#12 keystore for mTLS typically needs at least:

- **Private key entry:** the private key belonging to that exact Java workload; never placed in source code, logs, or public files.
- **Leaf client certificate:** the X.509 certificate holding the matching public key and workload identity issued by the CA.
- **Certificate chain:** any intermediate CA certificates required for the server to build the trust chain.

For example:

```text
vault-client.p12
└── alias: payments-worker
    ├── private key                        [secret]
    └── certificate chain
        ├── leaf: CN=payments-worker       [client certificate]
        └── issuing intermediate CA        [if any]

vault-truststore.p12                       [Java trusts server]
└── alias: vault-server-root
    └── CA used to verify Vault/proxy      [public CA certificate]
```

A **keystore** is for *presenting client identity*; a **truststore** is for *verifying server identity*. Do not simply copy `vault-truststore.p12` and expect Java to present a client certificate: a CA-only truststore usually **has no private key** to participate in mTLS.

A keystore can also hold multiple aliases/client identities. The TLS client must pick the alias compatible with the CAs accepted by the server, signature algorithms, and certificate parameters. For an application needing only one client identity, using a dedicated keystore with **a single private-key entry** reduces the risk of picking the wrong one.

### 3.2. Client Certificate Requirements

The certificate must be issued under the environment's PKI policy. When evaluating a certificate for TLS client authentication, check:

| Attribute | What to Check |
| --- | --- |
| Public/private key | The public key in the certificate matches the workload's private key. |
| Issuer/chain | The server or gateway trusts the issuing CA; the full intermediate chain is supplied. |
| Validity | The certificate has not expired and is past its `notBefore` time; system clocks are synchronized. |
| Extended Key Usage (EKU) | When EKU is present, it must allow **TLS Web Client Authentication** (`clientAuth`). |
| Key Usage | Matches the algorithm and signing requirements for TLS client authentication. |
| Identity | Subject/SAN and identity bindings match the server's or Vault certificate auth's policy. |
| Certificate revocation | Revocation checking via CRL or OCSP depends on the PKI infrastructure and verifier settings. |

Do not use a server certificate simply because it can be exported to PKCS#12. Server certificates are usually issued for `serverAuth`; a certificate used for `clientAuth` must be issued and controlled through workload identity management.

### 3.3. A Client Certificate Is Not a Vault Token

An mTLS certificate proves private-key possession at the **TLS layer**. A **Vault token** is a separate credential managed by Vault, with its own policies and TTL/renewal/revocation lifecycle. When logging in via the **Vault certificate authentication method**, Vault can use the TLS client certificate to issue a **Vault token**, and subsequent KV/Transit/PKI calls are authorized by that token.

Therefore, X.509 certificate validity and Vault token lifetime are **two independent lifecycles**. Rotating the certificate does not automatically renew an active token, and renewing a token does not extend the certificate's expiration date.

## 4. Two Ways to Use mTLS with Vault

### Case A — mTLS Protects Transport, Vault Authenticates Another Way

The environment requires every application connecting to Vault over HTTPS to present a certificate. Java uses its keystore to complete the TLS handshake, then uses another Vault auth method, such as AppRole or Kubernetes authentication, to obtain a token.

```text
Java keystore -> mTLS listener verifies client certificate -> HTTPS succeeds
                                                        │
                                                        ▼
                                         Kubernetes/AppRole login
                                                        │
                                                        ▼
                                         Vault token + policy
                                                        │
                                                        ▼
                                         VaultTemplate calls KV/Transit/PKI
```

Here, **enabling mTLS does not mean you must select `CERT` authentication** in Spring Cloud Vault. The client certificate is merely a transport requirement; Vault authentication is still governed by whichever auth method you chose.

### Case B — Using the Client Certificate to Log In to Vault

Vault has a **certificate authentication method** (`cert`). If that auth method is enabled and configured to bind certificate/CA identities to policies, a client can use the certificate presented during TLS to log in and obtain a token.

Conditions to verify:

1. The listener/gateway actually forwards the TLS client certificate context to Vault in a supported manner.
2. Vault's `cert` auth method is enabled at the appropriate **mount path** and configured with trust/identity constraints for the workload.
3. The client certificate satisfies the auth method's constraints; policies attached to the resulting token restrict access to needed API paths.
4. Spring Vault/Spring Cloud Vault uses the proper certificate authentication mechanism, rather than configuring a keystore alone and assuming login happens automatically.

**Note:** trusting a CA that issues many certificates does not automatically enforce per-workload authorization. If Vault cert auth accepts an entire CA, bind specific certificate identity attributes according to your security design (such as subject or supported SAN/attribute constraints) to avoid granting overly broad access. Exact controls depend on cert auth settings and Vault version.

## 5. Preparing a PKCS#12 Keystore from Issued Certificates

Suppose the PKI team issues three files to the Java workload:

```text
client.crt                # client certificate
client-key.pem            # matching private key (secret)
client-issuing-chain.pem  # intermediate CA chain for the client certificate
```

These are **valid issued inputs**, not files pre-existing in the project. Before using them, verify issuance details, workload identity, `clientAuth` usage, CA chain validity, and private-key file permissions.

### 5.1. Packaging into PKCS#12

With OpenSSL, you can bundle the private key and certificate chain into a keystore:

```bash
openssl pkcs12 -export \
  -inkey client-key.pem \
  -in client.crt \
  -certfile client-issuing-chain.pem \
  -name payments-worker \
  -out vault-client.p12
```

OpenSSL will prompt for a keystore password according to the command's prompt mechanism. **Never hardcode real passwords in source code, documentation, or `-passout` flags that get saved in shell history.** In automated environments, passwords/keys must be distributed through a proper secrets manager with least-privilege file permissions.

In practice, a PKI may deliver a PKCS#12 directly; in that case there is no need to export the private key to PEM only to repackage it. Prefer workflows that minimize moving and copying the private key.

### 5.2. Checking Alias and Entry Type

```bash
keytool -list -v -storetype PKCS12 -keystore vault-client.p12
```

Check:

- The expected alias (e.g., `payments-worker`) is present.
- The `Entry type` for the client identity is **`PrivateKeyEntry`**, not just `trustedCertEntry`.
- The certificate chain and issuer are valid; expiration dates and EKU match expectations.
- No certificates/keys from another workload were accidentally bundled together.

Only inspect certificate metadata from that command; never dump full stdout, `.p12` files, private keys, or passwords into uncontrolled logs or shared systems.

### 5.3. Adding the Server CA Certificate to a Truststore

If Vault or the ingress uses an internal CA not yet trusted by the JVM, prepare a **separate** truststore for server verification:

```bash
keytool -importcert \
  -alias vault-server-root \
  -file vault-server-root-ca.pem \
  -keystore vault-truststore.p12 \
  -storetype PKCS12
```

`vault-server-root-ca.pem` must have its source and fingerprint verified via an independent administrative channel before importing. The server may also need to send the intermediate chain. **Never copy the CA's or Vault server's private key** onto the application host.

If the Vault API sits behind a TLS-terminating ingress, the CA Java must trust is **the CA that signed the ingress's HTTPS certificate**, and the client certificate is checked by the ingress per its mTLS settings. If the ingress uses TLS passthrough, the Vault listener directly receives and verifies the client certificate.

## 6. JSSE Configuration for Direct Spring Vault

When the application uses the default JSSE-based HTTP transport, keystore and truststore settings can be supplied via **JVM system properties**:

```text
-Djavax.net.ssl.keyStore=/etc/vault/tls/vault-client.p12
-Djavax.net.ssl.keyStoreType=PKCS12
-Djavax.net.ssl.keyStorePassword=<keystore-password>

-Djavax.net.ssl.trustStore=/etc/vault/tls/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<truststore-password>
```

Strings in `<...>` are placeholders, **not real password values**. Many environments log Java command lines/process arguments, so design secret injection to avoid exposing passwords. For stronger isolation, build a dedicated `SSLContext` from the keystore/truststore and attach it to a **Vault-only HTTP client** rather than setting JVM-wide properties.

Example creating `VaultTemplate` with a request factory using Java's default HTTPS:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

VaultEndpoint endpoint = new VaultEndpoint();
endpoint.setScheme("https");
endpoint.setHost("vault.example.internal");
endpoint.setPort(8200);

SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(3_000);
requestFactory.setReadTimeout(10_000);

// Example: transport requires mTLS, while Vault authenticates via token.
String token = System.getenv("VAULT_TOKEN");
if (token == null || token.isBlank()) {
    throw new IllegalStateException("VAULT_TOKEN has not been provided");
}
ClientAuthentication authentication = new TokenAuthentication(token);
VaultTemplate vaultTemplate =
        new VaultTemplate(endpoint, authentication, requestFactory);
```

This snippet illustrates **Case A**: the client certificate and private key are used by JSSE during the TLS handshake, while `TokenAuthentication` supplies a separate Vault token. In real systems, tokens are typically obtained and renewed by Kubernetes/AppRole login and a session manager rather than passing a static token from the environment.

Runtime checks to perform:

- `SimpleClientHttpRequestFactory` uses Java's default HTTPS stack; the JVM properties above apply when the request factory/client does not override `SSLContext`.
- HTTP clients with their own SSL context (such as a custom Apache HttpClient) **do not necessarily** read those properties.
- If the keystore holds multiple private-key entries, Java may require explicit **key selection/alias** configuration via an appropriate TLS client setup.
- The truststore is always needed to verify Vault's **hostname/SAN**; a client keystore does not replace that requirement.
- Login, token renewal, or lease renewal tasks may use a different HTTP client than a manually created `VaultTemplate`; inspect all actual call paths.

## 7. Spring Cloud Vault and Certificate Authentication

If your project uses **Spring Cloud Vault** with the SSL and auth auto-configuration supported by your deployed version, you can declare client/server certificate files via the corresponding configuration:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      ssl:
        key-store: "file:/etc/vault/tls/vault-client.p12"
        key-store-password: "${VAULT_CLIENT_KEYSTORE_PASSWORD}"
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: "${VAULT_TRUSTSTORE_PASSWORD}"
```

This is **TLS client configuration**: the keystore supplies the client identity when requested by the TLS server, and the truststore verifies the server. It **does not require** using Vault certificate authentication; the login method can be Kubernetes, AppRole, or another option suited to the application.

When Vault is configured to **log in using the client certificate** (Case B), supported versions of Spring Cloud Vault can use:

```yaml
spring:
  cloud:
    vault:
      authentication: CERT
      uri: "https://vault.example.internal:8200"
      ssl:
        key-store: "file:/etc/vault/tls/vault-client.p12"
        key-store-password: "${VAULT_CLIENT_KEYSTORE_PASSWORD}"
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: "${VAULT_TRUSTSTORE_PASSWORD}"
```

`authentication: CERT` can only work if the **Vault cert auth method is enabled and configured** for the client identity. If the auth method is mounted at a non-default path, configure the authentication path using the **property supported by your Spring Cloud Vault version**.

In particular:

- `spring.cloud.vault.ssl.*` is **Spring Cloud Vault** configuration and has no automatic effect in an app that only includes `spring-vault-core`.
- The client certificate is only presented when requested by the TLS peer and when the transport actually receives the keystore configuration.
- Importing configuration with `spring.config.import: "vault://"` (if used) is the Config Data mechanism; it is not a TLS scheme and does not replace `https://` in `uri`.
- Passwords and private keys must be protected by a secrets manager; never commit `.p12` files containing private keys to Git.

## 8. What Must Be Configured on the Vault or Gateway Side?

### 8.1. Vault Listener Accepting Client Certificates

A Vault TLS listener can be configured to require and verify client certificates. **Illustrative server-side** HCL example:

```hcl
listener "tcp" {
  address                            = "0.0.0.0:8200"
  tls_cert_file                      = "/etc/vault/tls/server-fullchain.pem"
  tls_key_file                       = "/etc/vault/tls/server-key.pem"
  tls_client_ca_file                 = "/etc/vault/tls/trusted-client-ca.pem"
  tls_require_and_verify_client_cert = "true"
}
```

Where:

- `tls_cert_file`/`tls_key_file`: the **server** identity verified by Java over HTTPS.
- `tls_client_ca_file`: the CA the listener uses to verify **client** certificates.
- `tls_require_and_verify_client_cert`: enables mandatory client certificate verification at the TLS layer when enforcing mTLS.

This example covers only the **transport layer**. Vault certificate authentication and policies live in the auth configuration; a listener verifying a certificate does not by itself issue a token with access to secrets. Verify exact listener options and active policies on your **actual Vault version** before deploying.

### 8.2. Reverse Proxy/Ingress Architecture

```text
Java ── mTLS ──► Gateway ── separate TLS/HTTP ──► Vault
      client cert verified          Vault may NOT see
      by the gateway                Java's TLS client cert
```

If the gateway **terminates TLS**, the gateway receives and checks Java's client certificate. The Vault backend normally never sees Java's original TLS client certificate. Consequently:

- If mTLS only protects the **entry point**, the gateway can enforce client certificates while the application continues using Kubernetes/AppRole/token to log into Vault.
- If Vault **cert auth** must verify the client certificate, you need an architecture that preserves certificate context in a way **supported and trusted by Vault**, or TLS passthrough to Vault. Never assume forwarding an arbitrary HTTP header with a certificate is secure or automatically accepted by Vault.
- If the gateway connects to Vault over HTTPS, the gateway must also verify the Vault backend's certificate/SAN per its own configuration.

## 9. Common Errors and How to Distinguish Them

| Symptom | Likely Cause to Check | How to Fix |
| --- | --- | --- |
| `PKIX path building failed` in Java | Java does not trust the **server** certificate's CA or server chain lacks an intermediate. | Inspect Java's truststore, the HTTPS endpoint's CA, and the server chain. |
| `No subject alternative ... matching` | Host in Java's URI does not match the server certificate's SAN. | Fix the hostname or issue a proper server certificate; never disable hostname verification. |
| TLS `certificate_required` / `bad_certificate` | Server requires a client cert, but the client lacks one, cannot use it, or the cert is rejected. | Check client keystore, alias, private key, chain, EKU, and server-accepted CAs. |
| TLS `unknown_ca` from the server | Server/gateway does not trust the CA that issued the client certificate. | Check `tls_client_ca_file` or the gateway's client-trust configuration. |
| Cannot select client certificate | Keystore only has `trustedCertEntry`, wrong alias, or incompatible algorithm. | Verify `PrivateKeyEntry`, chain, key, and key-selection settings. |
| mTLS succeeds, Vault returns `403` | Missing token, expired token, wrong policy, or wrong namespace. | Check Vault authentication/policy; changing the keystore will not fix 403. |
| Vault cert login fails | Auth method not enabled/mounted at wrong path, or cert fails auth constraints. | Check auth mount, identity constraints, and the client cert Vault sees. |
| Java fails while `curl` works | `curl` and Java use different CA stores, certificates, or key selection. | Inspect the SSL context config of the actual Java HTTP client. |
| Only some replicas fail after cert rotation | Truststore/keystore or SSL context not updated uniformly. | Verify rollout, certificates loaded in each Pod, and fresh pools/handshakes. |

A TLS error occurring **before** the Vault API request is sent differs from an HTTP `401/403/404` response returned by Vault after HTTPS succeeds. When debugging, preserve the exception's **root cause** and endpoint details, while never logging tokens, private keys, passwords, or secret responses.

## 10. Inspecting Client Certificates with Tools

### 10.1. Inspect the Certificate Without Exporting the Private Key

If you have the client certificate PEM file:

```bash
openssl x509 -in client.crt -noout -subject -issuer -dates -ext extendedKeyUsage -fingerprint -sha256
```

If using PKCS#12, run `keytool -list -v` as shown in section 5.2 to inspect aliases, entry types, and the chain. Verify the fingerprint/issuance with the identity provider; never infer which workload a certificate belongs to from its filename.

### 10.2. Testing mTLS Against the Vault Endpoint

When separate certificate and private key files are available in a test environment, test connectivity with:

```bash
curl --verbose \
  --cacert vault-server-root-ca.pem \
  --cert client.crt \
  --key client-key.pem \
  "https://vault.example.internal:8200/v1/sys/health"
```

`--cacert` is for **trusting the server**, while `--cert`/`--key` are for **proving client identity**. `/v1/sys/health` may return a status code other than `200` depending on standby/sealed/uninitialized state; distinguish Vault state from TLS errors. A passing `curl` command **does not prove** `VaultTemplate` loaded the right keystore/truststore and picked the right alias.

A deeper check with OpenSSL:

```bash
openssl s_client \
  -connect vault.example.internal:8200 \
  -servername vault.example.internal \
  -verify_hostname vault.example.internal \
  -CAfile vault-server-root-ca.pem \
  -cert client.crt \
  -key client-key.pem \
  -verify_return_error
```

This verifies the server chain and hostname using OpenSSL while presenting the client certificate when requested. Whether the server **accepts the client identity and grants Vault access** must be verified separately. Restrict access to private key files and avoid sending command logs containing sensitive details outside secure boundaries.

### 10.3. Verifying Inside the Java Application Itself

In an environment with real mTLS, call the same endpoint using the application's actual `VaultTemplate`/HTTP client. You can temporarily enable JSSE debugging:

```text
-Djavax.net.debug=ssl,handshake,keymanager,trustmanager
```

Debug output shows client certificate selection and trust chain verification. Handshake logs can be verbose and contain system metadata, so use them only temporarily in controlled environments; never leave them widely enabled in production.

Integration tests should cover:

1. **No client certificate supplied** when the listener enforces mTLS → TLS is rejected.
2. **Valid CA, valid purpose, and unexpired certificate** → TLS handshake completes.
3. **Mismatched private key or keystore missing `PrivateKeyEntry`** → client fails authentication.
4. **Expired certificate / untrusted CA** → listener/gateway rejects client.
5. **TLS succeeds but Vault policy is insufficient** → HTTP authorization fails; categorized properly.
6. **Using Vault cert auth** → login issues a token only when certificate and identity bindings match.
7. **Client certificate rotation** → requests and token/lease renewals continue working as designed after the HTTP client loads new config.

## 11. Client Certificate Rotation, Key Protection, and Operations

Because a keystore holds a **private key**, it requires stricter controls than a CA-only truststore:

- Distribute via a secure secrets/volume mechanism, restrict runtime read permissions, and minimize copies.
- Never commit `.p12`, private-key PEM, or keystore passwords to repositories; consider non-exportable keys or dedicated key storage if required by the environment.
- Issue per-workload certificates with minimal identity, EKU, and privileges; avoid sharing the same private key across services.
- Monitor certificate expiration dates and revocation risks, and plan replacement ahead of expiry.
- Maintain a CA/certificate overlap window where appropriate, synchronizing server trust and all client instances before revoking old certificates.

**Replacing the keystore file on disk does not guarantee the Java HTTP client loads the new private key.** Many `SSLContext` instances and HTTP connection pools cache key material in memory, and an already-open TLS connection can continue to be reused. Verify whether live reload is supported, or recreate the HTTP client/restart the application via a controlled rollout so the new certificate is used in handshakes.

When using Vault certificate auth, rotation plans must also account for **cert auth configuration** and already-issued Vault tokens. Do not confuse remaining token TTL with an expiring certificate: new TLS handshakes can fail even while a previously issued token remains valid.

## 12. Self-Practice Scenarios

**Scenario A — Keystore contains only CAs:** Java already has `vault-truststore.p12`, yet the Vault listener enforces mTLS and returns `certificate_required`. The cause is that Java lacks a client certificate and matching private key to present; importing more CAs into the truststore will not fix this.

**Scenario B — PKCS#12 configured, Vault still returns 403:** The TLS handshake succeeds because the gateway trusts the client certificate, yet Vault denies reading KV. Check the login mechanism, Vault token, policy, and exact KV v1/v2 path; this is a Vault-layer authorization error, not a missing private key.

**Scenario C — `authentication: CERT` behind an ingress:** The gateway terminates mTLS and does not preserve certificate context to Vault. Vault cert auth may not receive the identity needed for login. Design TLS passthrough or a Vault-supported auth architecture; if mTLS only lives at the gateway, choose an appropriate independent Vault auth method.

**Scenario D — Unsynchronized client CA rotation:** Some replicas use certificates signed by the new CA, while the Vault listener only trusts the old CA. New replicas fail the handshake. Update the trusted CA configuration on the listener/gateway, enforce a policy-compliant overlap period, and then migrate all clients.

### Key Takeaway

In Spring Vault, the **truststore verifies Vault**, while the **keystore holds the client certificate and private key so Java can prove its identity when the server enforces mTLS**. Only use Vault certificate authentication if Vault supports it, receives the required certificate identity, and maps it to appropriate policies. Verify that the certificate has a `PrivateKeyEntry`, complete chain, `clientAuth` EKU, valid dates, protected private-key permissions, and rotation reload behavior; then separately verify the TLS handshake, Vault login, and KV/token/lease/Transit/PKI permissions.
