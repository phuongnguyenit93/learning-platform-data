# Distinguishing Transport TLS from the Cert Auth Method

## 1. Two Security Layers Often Confused in Spring Vault

Java applications using **Spring Vault** access HashiCorp Vault over the HTTP API to read KV secrets, encrypt with Transit, issue PKI certificates, and manage tokens and leases. When an endpoint has the form `https://vault.example.internal:8200`, the connection already uses **TLS**. However, transport-layer TLS and the **Vault certificate authentication method** (`cert`) are not the same feature.

There are three separate questions:

1. **Is the connection secure and talking to the right server?** HTTPS/TLS lets Java verify the server certificate and protects traffic confidentiality and integrity.
2. **Must the client prove its identity at the TLS layer?** If the listener or gateway enforces **mutual TLS (mTLS)**, Java must present a client certificate and prove possession of the private key.
3. **Which workload identity does Vault use to grant access?** A Vault authentication method (such as Kubernetes, AppRole, token, or `cert`) determines how the workload logs in to receive a Vault token; that token carries its own policies and lifecycle.

Therefore, **HTTPS does not mean mTLS**, **mTLS does not mean Vault cert auth**, and **Vault cert auth cannot substitute for a secure TLS connection**.

### Quick Comparison Table

| Concept | Processing Layer | Primary Evidence | Outcome |
| --- | --- | --- | --- |
| Server-verifying HTTPS/TLS | Transport protocol | Vault/ingress certificate chain + SAN hostname | Channel is encrypted and the server is verified. |
| Mutual TLS (mTLS) | Transport protocol | Adds client certificate and private key | Server/gateway verifies the client when required by configuration. |
| Vault `cert` auth method | Vault authentication | Client certificate received by Vault and matched against cert auth config | If login is valid, a **Vault token** is issued. |
| Vault policy | Vault authorization | Policies attached to the token | Governs allowed API paths and operations. |
| Token/lease TTL | Credential lifecycle | Expiration and renew/revoke rules | Controls lifetime of the token or dynamic secret, independent of TLS cert validity. |

For example, a `VaultTemplate` can call Vault over server-verified HTTPS, log in via **Kubernetes authentication**, and read KV secrets successfully **without using a client certificate or the cert auth method**.

## 2. TLS Flow: Verifying the Server Before Sending API Calls

In standard HTTPS, the Vault listener or reverse proxy presents a **server certificate**. Java uses a truststore containing the appropriate CA to build the certificate chain and verify the hostname against the Subject Alternative Name (SAN).

```text
 Java / HTTP client                      Vault or HTTPS gateway
       │                                           │
       ├──────── TLS ClientHello ─────────────────►│
       │◄─────── Server certificate ───────────────┤
       │  Verify CA, validity, SAN/hostname        │
       ├════════ Protected TLS channel ════════════┤
       ├──────── POST /v1/auth/... ───────────────►│
       │◄─────── Vault token (if login valid) ─────┤
       ├──────── GET /v1/secret/... ──────────────►│
```

Key points:

- Java's `truststore` holds CA certificates **trusted to verify the server**. A truststore normally does not contain the application's private key.
- The host in the URI, such as `vault.example.internal`, must match a SAN on the **server certificate** of the TLS termination endpoint. Even with the right CA, a wrong hostname must still be rejected.
- TLS does not determine whether Vault accepts AppRole, Kubernetes JWT, token, or client certificate as the login method.
- An HTTP `403` after TLS completes usually indicates you should inspect the token/policy/namespace or auth rules, not that TLS failed.

If calling through a TLS-terminating ingress, Java must trust **the ingress's certificate**. How the ingress secures its connection to the Vault backend is configured on that separate hop and cannot be inferred merely from client-side HTTPS.

## 3. Mutual TLS: Adding Client Identity at the Transport Layer

With **mTLS**, the server requests a client certificate during the TLS handshake. Java uses a **keystore** containing the client certificate and private key to prove its identity; the server or gateway uses its own CA/trust configuration to verify that certificate.

```text
 Java                                Vault TLS listener
 ┌──────────────────────────┐        ┌──────────────────────────┐
 │ Truststore: server CA    │        │ Server certificate + key │
 │ Keystore: client cert+key│        │ Trusted client CA        │
 └──────────────────────────┘        └──────────────────────────┘
             │                                  │
             │◄────── Server certificate ───────│
             │      Java verifies server        │
             │◄────── CertificateRequest ───────│
             │─────── Client certificate ──────►│
             │   prove private key possession   │
             │         Server verifies client   │
             │◄══════ TLS handshake OK ═════════│
             │─────── HTTP Vault API ──────────►│
```

This diagram illustrates logical steps only; actual messages differ between TLS 1.2 and 1.3. **The private key is never sent** during the handshake. If mTLS is required and Java lacks a valid certificate, the connection may be rejected **before Vault's HTTP API ever receives a request**.

### Distinguishing Keystore and Truststore

| Java Needs | Typical File | Contents | Used For |
| --- | --- | --- | --- |
| Truststore | `vault-truststore.p12` | Trusted CA certificates, no client private key needed | Verifying the **server**. |
| Client keystore | `vault-client.p12` | `PrivateKeyEntry`: private key, client certificate, and chain | Presenting **client** identity when requested by the peer. |

The **Vault listener or gateway** also needs a trust source to verify client certificates. That is a **server-side** trust configuration, not the JVM's truststore.

The client certificate needs valid dates, issuer/chain, `clientAuth` EKU when EKU is present, a compatible key algorithm, and an allowed identity. **Importing a CA into Java's truststore is not enough to enable mTLS**: Java also needs the client certificate and matching private key.

## 4. Vault Cert Auth: Logging In to Obtain a Token

Vault provides an authentication method named **`cert`**. This method takes the client certificate presented over the TLS connection and matches it against certificate/CA settings and identity constraints configured by an administrator on the auth mount.

When login succeeds, Vault returns a **client token** with its corresponding metadata and lifetime. Subsequent requests use that token so Vault can enforce policies:

```text
1. Java connects over HTTPS and presents the client certificate when TLS requests it
                        │
                        ▼
2. POST /v1/auth/cert/login
                        │
                        ▼
3. Vault cert auth validates the certificate and identity rules
                        │
             valid? ────┴──── no → login fails
               │
              yes
               ▼
4. Vault issues a token with configured policies and TTL
                        │
                        ▼
5. VaultTemplate uses the token to call KV / Transit / PKI...
```

**Completing the TLS handshake alone does not perform steps 2–4.** An application can use a client certificate to pass a gateway and still receive `403` from Vault because it lacks a token or sufficient policies.

Conversely, if a deployment chooses `authentication: CERT` but Java cannot deliver a valid client certificate to where Vault reads authentication details, Vault cannot log in using the expected certificate identity.

### Cert Auth Mount Path Differs from TLS Path

Example when the method is enabled at the default path:

```text
Vault endpoint:          https://vault.example.internal:8200
Certificate auth login:  POST /v1/auth/cert/login
KV v2 read:              GET  /v1/secret/data/payments/config
```

`/auth/cert/login` is the **HTTP API path of the auth method**; it is not a certificate file path, not a `keystore`, and must not be appended to `VaultEndpoint`'s base URI. If the method is mounted at a custom path, the login route changes accordingly.

## 5. Three Practical Architecture Patterns

### Pattern A — HTTPS, No Client Certificate Required, Using Kubernetes/AppRole

```text
Java ── TLS: verifies Vault ──► Vault
Java ── Kubernetes/AppRole login ──► Vault token
Java ── VaultTemplate + token ──► KV / Transit / PKI
```

This is a common choice when the deployment platform already provides workload identity. The application must **trust the server CA** and match the hostname; a client keystore is only needed if the listener or network enforces mTLS.

### Pattern B — Mandatory mTLS, Vault Auth Still Uses Kubernetes/AppRole

```text
Java ── client certificate + mTLS ──► Vault listener/gateway
Java ── Kubernetes/AppRole login ──► Vault token
Java ── VaultTemplate + token ──► KV / Transit / PKI
```

In this pattern, the client certificate protects/controls the **HTTPS entry point**. The workload logs into Vault via a **method other than cert**. Therefore, enabling mTLS does not require selecting `CERT` in Spring Cloud Vault.

### Pattern C — mTLS and Vault Cert Auth

```text
Java ── client certificate + TLS ──► Vault listener
Java ── POST /v1/auth/cert/login ──► Vault cert auth
Java ◄──── Vault token + policy ──── Vault
Java ── VaultTemplate + token ──► KV / Transit / PKI
```

This pattern uses the client certificate as the basis for workload authentication **inside Vault**. Beyond TLS configuration, an administrator must enable the `cert` auth method and register/bind the certificate or CA to appropriate identities and policies. Without auth configuration, TLS client verification **cannot issue tokens on its own**.

| Question | Pattern A | Pattern B | Pattern C |
| --- | --- | --- | --- |
| Does Java verify server TLS? | Yes | Yes | Yes |
| Does Java need a client certificate? | No, unless required by endpoint | Yes | Yes |
| Vault auth method | Kubernetes/AppRole or other method | Kubernetes/AppRole or other method | `cert` |
| Does Vault issue a token after login? | Yes | Yes | Yes |
| Are policies still mandatory? | Yes | Yes | Yes |

## 6. Vault-Side Setup: TLS Listener and Cert Auth Are Two Separate Tasks

### 6.1. Configuring Vault's TLS Transport

**Illustrative listener configuration when enforcing mTLS**:

```hcl
listener "tcp" {
  address                            = "0.0.0.0:8200"
  tls_cert_file                      = "/etc/vault/tls/vault-server-fullchain.pem"
  tls_key_file                       = "/etc/vault/tls/vault-server.key"
  tls_client_ca_file                 = "/etc/vault/tls/trusted-client-ca.pem"
  tls_require_and_verify_client_cert = "true"
}
```

These fields serve the following roles:

- `tls_cert_file`, `tls_key_file`: the **server** certificate and private key.
- `tls_client_ca_file`: the CA the listener uses to verify **client** certificates.
- `tls_require_and_verify_client_cert`: requires clients to present a valid certificate when the listener enforces mandatory mTLS.

When mTLS is enabled on a listener, **every client reaching that listener** (e.g., CLI, health probes, agents, other apps) may need an appropriate certificate. Enable it only per architecture requirements and test all clients before rolling out.

**Do not confuse them:** setting `tls_require_and_verify_client_cert` is a **TLS listener** policy, not enabling the `cert` auth method. How Vault requests client certificates when mTLS is not strictly required and other listener options depend on Vault configuration/version; when deploying cert auth, verify the client certificate is actually present on the connection handled by Vault.

### 6.2. Enabling the Auth Method and Configuring Identity

An example of **Vault administrator commands** (assuming a least-privilege `payments-read` policy already exists and `payments-client.crt` has been verified):

```bash
vault auth enable cert

vault write auth/cert/certs/payments-worker \
  display_name="payments-worker" \
  policies="payments-read" \
  certificate=@payments-client.crt
```

The first command enables the auth method at the default `cert/` mount. The second registers an allowed certificate for that auth method and the policies applied upon successful login. Vault may support constraints by CA or certificate attributes, so verify exact identity restrictions, permissions, and options against your **running Vault version**. Never grant broad policies to every certificate issued by a CA.

Illustrative client-side example using the Vault CLI:

```bash
export VAULT_ADDR="https://vault.example.internal:8200"
export VAULT_CACERT="/etc/vault/tls/vault-server-ca.pem"

vault login -method=cert \
  -client-cert="/etc/vault/tls/payments-client.crt" \
  -client-key="/etc/vault/tls/payments-client.key" \
  name="payments-worker"
```

`VAULT_CACERT` only affects how the **Vault CLI verifies the server**; it does not become the truststore for the Java HTTP client. If an administrator mounted cert auth at a non-default path, update the mount/login path accordingly.

**Never use real private keys in documentation, repositories, or logs.** The certificate/key paths in examples are hypothetical paths provisioned to a workload; never fabricate identities and assume Vault has authorized them.

## 7. Spring Vault and Spring Cloud Vault: Configuring the Right Place

### 7.1. TLS Server Authentication Only

With Spring Cloud Vault, an illustrative configuration for TLS connectivity and token-based authentication:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      authentication: TOKEN
      token: "${VAULT_TOKEN}"
      ssl:
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: "${VAULT_TRUSTSTORE_PASSWORD}"
```

This example configures only the **server truststore**; there is no client keystore because the listener does not require a client certificate. `TOKEN` is used only to separate roles: in production, select a workload login method and manage the token lifecycle properly.

### 7.2. mTLS on Transport, Vault Auth via Another Method

In Pattern B, the keystore completes TLS while `authentication` selects a separate login method. Illustrative example:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      authentication: KUBERNETES
      ssl:
        key-store: "file:/etc/vault/tls/vault-client.p12"
        key-store-password: "${VAULT_CLIENT_KEYSTORE_PASSWORD}"
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: "${VAULT_TRUSTSTORE_PASSWORD}"
```

This configuration is **abbreviated to highlight the distinction**; a real project must also configure the role/path/service account token for Kubernetes authentication according to your Spring Cloud Vault version and Vault auth mount. The mTLS keystore does not replace those login properties.

### 7.3. Vault Cert Auth Method

In Pattern C, once Vault cert auth is enabled, an illustrative Spring Cloud Vault configuration is:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      authentication: CERT
      ssl:
        key-store: "file:/etc/vault/tls/vault-client.p12"
        key-store-password: "${VAULT_CLIENT_KEYSTORE_PASSWORD}"
        trust-store: "file:/etc/vault/tls/vault-truststore.p12"
        trust-store-password: "${VAULT_TRUSTSTORE_PASSWORD}"
```

`authentication: CERT` triggers logging into Vault via the certificate auth method. `ssl.key-store` provides the client key material so TLS can present the certificate when requested by the server. **Both** proper TLS/keystore settings **and** proper Vault-side auth method settings are required; setting `authentication: CERT` alone will not make a certificate appear.

The `spring.cloud.vault.*` properties only take effect when the project integrates the matching **Spring Cloud Vault** support. When using **Spring Vault directly**, you construct `VaultEndpoint`, `VaultTemplate`, `ClientAuthentication`, and your HTTP transport explicitly; the client's `SSLContext` must be given both the **client keystore** and **truststore**, and you then select the matching authentication implementation. Do not assume a custom `VaultTemplate` reads `spring.cloud.vault.ssl` from YAML.

Also note: `spring.config.import: "vault://"` (when using Config Data integration) is the syntax to import config from Vault—it is **not a TLS protocol**, cert auth method, or login path.

## 8. Why Can a Gateway Cause Vault Cert Auth to Fail?

Consider this architecture:

```text
Java ── mTLS ──► Ingress (TLS termination) ── HTTPS/HTTP ──► Vault
                    │
                    └── sees Java's client certificate
                                                   │
                                              Vault may
                                              not see the
                                              original cert
```

If the ingress **terminates TLS**, the TLS connection from Java ends at the ingress. Vault behind it normally sees only a new connection from the ingress and **does not automatically receive Java's TLS peer certificate**.

Consequences:

- **Pattern B** still works: the ingress enforces mTLS, and the workload uses Kubernetes/AppRole/token to log into Vault.
- For **Pattern C**, you must ensure Vault cert auth actually receives the client certificate identity through an **architecture/integration supported by Vault**. One option is **TLS passthrough** so Vault terminates TLS directly; other designs require carefully verifying forwarding mechanisms and trust boundaries.
- Never arbitrarily pass a certificate in a client-spoofable HTTP header assuming Vault will treat it as a TLS peer identity.

In both patterns, the endpoint Java calls must present a valid server certificate with the right CA and SAN/hostname. If the ingress terminates HTTPS, Java verifies the ingress; the ingress is responsible for securing its backend connection to Vault per system policy.

## 9. AuthN, AuthZ, and Distinct Certificate/Token Lifecycles

Suppose a client certificate expires in 24 hours, while Vault `cert` login issues a token with a 1-hour TTL:

- **Client certificate** governs whether new TLS handshakes or cert-based logins succeed at check time. Renewing a Vault token does not extend the certificate's validity.
- **Vault token** has its own TTL, renewal, and revocation rules under Vault policies. Replacing or revoking the client certificate **does not automatically** revoke previously issued tokens.
- **Vault policy** still controls permissions to read KV, use Transit, issue PKI, or manage dynamic secrets. A certificate signed by a trusted CA does not grant root permissions.
- **Leases** on dynamic secrets have yet another lifecycle; never substitute TLS certificate expiry for lease duration or renew/revoke timing.

When rotating client certificates, many Java HTTP clients cache `SSLContext` and open TLS connections in memory; swapping `.p12` on disk **does not guarantee** the next call uses the new certificate. Test configuration reload, HTTP client/connection recreation, or controlled application rollouts.

If using `cert` auth, rotating certificates or CAs may require updating Vault's cert auth config **and** the listener/gateway's trusted client CA (if applicable) in sync before the old certificate expires. Monitor both TLS errors and login/token renewal errors.

## 10. Diagnostics: Is the Error in TLS or Cert Auth?

| Symptom | Layer to Inspect | What to Check |
| --- | --- | --- |
| `PKIX path building failed` | Java server TLS verification | Java truststore, server issuer/chain, and CA of the actual HTTPS endpoint. |
| `No subject alternative DNS name matching` | Java hostname verification | Hostname in URI and SANs on the server/ingress certificate. |
| TLS alert `certificate_required` or `bad_certificate` | mTLS handshake | Client keystore, private key entry, client EKU, chain, and server-trusted client CAs. |
| Client certificate not seen by Vault | TLS termination / path | Is a gateway terminating TLS before Vault, and does Vault receive the TLS peer certificate properly? |
| HTTP error on `/v1/auth/cert/login` | Vault cert authentication | Is the auth method enabled, and do mount path and cert/identity constraints match? |
| Login succeeds, KV returns HTTP `403` | Vault authorization | Token, policy on KV path (KV v1/v2), namespace, and token validity. |
| Valid certificate, expired token | Token/session lifecycle | Track token TTL, renewal, re-login; TLS cert validity is a separate timer. |
| CLI cert login works, Java fails | Different TLS/client auth config | Compare CLI `VAULT_CACERT`, `-client-cert`, `-client-key` with Java keystore/truststore and auth implementation. |

When debugging, you can test the **transport layer** with an independent tool:

```bash
curl --verbose \
  --cacert vault-server-ca.pem \
  --cert payments-client.crt \
  --key payments-client.key \
  "https://vault.example.internal:8200/v1/sys/health"
```

`--cacert` verifies the server; `--cert` and `--key` supply the client certificate for mTLS if requested by the peer. The `sys/health` endpoint does not prove cert auth logged in; it can return different status codes when Vault is standby, sealed, or uninitialized.

To test **Vault cert auth**, invoke the actual login API/mount (for example via `vault login -method=cert`) and check the issued token/policies. A successful `curl` call **does not** mean `VaultTemplate` in the JVM loaded the keystore/truststore properly. When needed, enable Java TLS handshake debugging in a controlled environment:

```text
-Djavax.net.debug=ssl,handshake,keymanager,trustmanager
```

Never use `curl -k`, a trust-all Java `TrustManager`, a `HostnameVerifier` accepting any host, or `VAULT_SKIP_VERIFY` as a fix. Those skip endpoint identity verification and can expose Vault tokens, secrets, or private keys over a spoofed channel. When logging, preserve the root cause while **never logging tokens, passwords, private keys, certificate key material, or sensitive request bodies**.

## 11. Layer-by-Layer Integration Testing

Run integration tests with the **exact HTTP client and authentication setup of your Spring Vault application**, because CLI tools and Java may use different CA/client key stores:

| Scenario | Expected Outcome |
| --- | --- |
| HTTPS with valid CA, valid SAN, no mTLS required | TLS succeeds; the chosen Vault auth method can log in. |
| HTTPS with untrusted CA or wrong SAN | TLS connection fails before any request carrying a token reaches the API. |
| Listener requires mTLS, Java lacks client keystore | Handshake is rejected. |
| Listener accepts mTLS, app uses Kubernetes/AppRole | Vault login via Kubernetes/AppRole works without selecting `CERT`. |
| Listener accepts mTLS, cert auth not enabled | TLS can still succeed, while `/auth/cert/login` fails. |
| Cert auth enabled, certificate fails constraints | Vault does not issue a token for that client identity. |
| Cert auth login succeeds, policy lacks KV/Transit/PKI access | Token is issued, but unauthorized requests are rejected by Vault. |
| Gateway terminates mTLS and Vault cannot see client cert | Cert auth cannot rely on the original certificate without a supported mechanism. |
| Client cert/CA rotation | New handshakes, cert logins, token renewals, and KV/Transit/PKI continue working as designed post-rollout. |

Do not stop at an “HTTP 200 from `sys/health`” test: that only proves HTTPS reachability to the endpoint at that level, without verifying Vault login or Vault policies.

## 12. Self-Practice Scenarios

**Scenario A — HTTPS already works smoothly; do we need `authentication: CERT`?** No. If the workload already logs in via Kubernetes auth or AppRole and the listener does not require cert auth, server-verifying TLS works completely fine without `CERT`.

**Scenario B — Mandatory mTLS when AppRole is already in use:** Java needs a client keystore to get past the listener/gateway. After the handshake, AppRole still logs in and obtains a Vault token; there is no need to switch to cert auth just because mTLS is enabled.

**Scenario C — Cert auth enabled on Vault, but only Java's truststore is configured:** Java has the CA to trust the server, but no client private key or certificate. If the TLS connection sends no client certificate, Vault lacks the certificate identity needed for cert login.

**Scenario D — Gateway verified the client, yet Vault cert login fails:** If the gateway terminates mTLS, the Vault backend may not see Java's certificate. Clarify the trust boundary and use TLS passthrough or a Vault-supported integration; never assume an arbitrary HTTP header replaces TLS peer identity.

**Scenario E — Cert login succeeds, but `VaultTemplate` is denied reading secrets:** Check the token, policy, KV v2 path, and namespace. TLS and cert auth only satisfy obtaining a token; per-operation access is controlled by policies.

### Key Takeaway

**TLS** protects the transport and verifies the server. **mTLS** adds server-side verification of a client certificate at the transport layer. **Vault cert auth** is a login method that uses certificate identity to **obtain a Vault token**; after that, the token and its policies govern permissions to use KV, Transit, PKI, or token/lease APIs. When configuring Spring Vault, identify **who terminates TLS**, **whether Java needs a keystore or only a truststore**, **which Vault auth method is in use**, and **which policies are granted**. Those are four distinct questions that each require separate verification.
