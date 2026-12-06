# Rotating Input Certificates and When Re-Authentication Is Required

## 1. Context: Which Certificate Is Being Replaced?

In the **Certificates and Accounts** chapter of the **SPRING_VAULT** module, Java applications use Spring Vault to connect to HashiCorp Vault via `VaultTemplate`. A common authentication model for machines or workloads is **TLS certificate authentication**: the application presents an X.509 certificate and proves possession of the corresponding private key during the TLS session; Vault validates the certificate against the `cert` auth method configuration and issues a **Vault client token**. Subsequent KV, Transit, or PKI requests are authorized by this Vault token.

When replacing a certificate, the critical question is not merely "has the new certificate file appeared?" but also **is the JVM's TLS client actually using the new certificate, does the Vault role already trust the new certificate, and does the old Vault session need to re-authenticate?**

First, identify the exact type of certificate:

| Certificate / Artifact | Role | What Does a Change Affect? | Is Vault Re-Login Required? |
|---|---|---|---|
| Application **client certificate + private key** for calling Vault `auth/cert/login` | Proves workload identity when authenticating to Vault via TLS certificate auth | TLS handshake, Vault's certificate identification, Vault token renewal under certificate binding | **Yes when switching to the new identity/certificate**: a session must be created using the new certificate; the old token may remain alive temporarily, but renewal may be rejected. |
| **CA/truststore** for the application to verify Vault's *server* TLS certificate | Verifies the remote endpoint is genuinely Vault | TLS handshake and HTTPS connection to Vault | **Not by default**; update the truststore/SSLContext and connections. Re-login only if the Vault token session has expired or needs to be proactively rotated. |
| **Certificate issued by Vault PKI** for HTTPS/mTLS between the application and another system | Identity or encryption for the target service | TLS client/server of **the system using that certificate** | **Not by default**; PKI certificate rotation and Vault authentication are separate mechanisms, unless that same certificate is used to authenticate to Vault. |
| **Vault client token** obtained after cert login | Used to call KV, Transit, PKI according to policy | TTL, renewal, revocation, and Vault ACLs | The token may `renew` or require re-login depending on state; replacing a certificate file does not automatically issue a new token. |

In this lesson, **"input certificate"** primarily refers to the **client certificate + private key used to authenticate to Vault**; CA/truststore and Vault PKI cases are contrasted to prevent applying the wrong procedure.

## 2. Relationship Between TLS Certificates and Vault Sessions

For the `cert` auth method, there are **two related but independent** verification layers:

1. **TLS handshake:** the application must trust Vault's server certificate; when requested by Vault, the application can send its client certificate and prove private key possession. The certificate must be unexpired and have an appropriate purpose, typically Extended Key Usage `ClientAuth`.
2. **Vault auth login:** the client calls `POST /v1/auth/cert/login` over the TLS connection carrying the client certificate. Vault matches the certificate chain and role constraints (e.g. SAN, CA, CRL/OCSP); on success, Vault returns a **Vault client token**, lifetime, policies, and renewability.

Thereafter, `VaultTemplate` requests use the session's token:

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant T as TLS Client / KeyStore
    participant V as Vault cert auth
    participant S as Vault KV / Transit / PKI
    A->>T: Initialize SSLContext from client cert A
    T->>V: TLS handshake, present cert A
    A->>V: POST /v1/auth/cert/login
    V-->>A: Vault token V1 + TTL + policy
    A->>S: VaultTemplate request with token V1
    S-->>A: Result per ACL
    Note over A,T: Replace client cert A with B on disk
    Note over A,V: V1 does not automatically become B's token
    A->>T: Create a new TLS client actually using cert B
    T->>V: TLS handshake, cert B
    A->>V: POST /v1/auth/cert/login using B
    V-->>A: Vault token V2
    A->>S: Subsequent requests use V2
~~~

**There is no rule that "replacing a certificate immediately expires the old token."** Token V1 issued by Vault has its own TTL and revocation state. Even after certificate A expires or is replaced, V1 may continue to be accepted for token-authenticated requests until its TTL expires or Vault revokes it; renewal may undergo additional certificate identity checks. Therefore, when V1's access must be terminated immediately, administrators must **revoke the corresponding token/token tree** rather than merely replacing the certificate.

### Certificate Binding During Renewal

Vault's `cert` auth method has a `disable_binding` setting (default `false`). By default, when renewing a token from certificate authentication, Vault may require the identity of the currently presented TLS certificate to match the identity from the initial login. If you switch from cert A to cert B, **renewal of token V1 may be rejected by Vault**, even if B was issued by the same CA and is allowed to log in.

The operational solution is to **perform a fresh login with B**, obtain token V2, and switch the application to V2. Do not set `disable_binding=true` just to avoid re-authenticating, as that weakens the identity binding designed into cert auth.

## 3. When Is Re-Authentication Required?

| Event | Action Required | When to Re-Authenticate |
|---|---|---|
| Replace **client certificate A → B** and B is the new credential for Vault auth | Load B into the active TLS client, close old connections as needed, verify Vault role accepts B | **During the cutover**, before retiring A; do not wait for token V1 to expire. |
| Replace only Vault's **server TLS certificate**, CA remains trusted | Verify chain/SAN and open a new TLS connection | Re-login is not required if V1 is still valid. |
| Replace **CA/truststore** verifying Vault server | Load new trust anchors into JVM TLS client; verify new TLS connection | Does not automatically re-login; only login anew if the token needs re-issuance or the session is invalid. |
| Vault token still valid, `renew-self` succeeds with current credential | Session manager keeps using the token | Re-login not yet needed. |
| Vault token nears max TTL, is non-renewable, is revoked, or renewal fails due to binding | Session manager needs another token from the auth method | Re-login using an **active certificate trusted by Vault**. |
| Pod/process restarts and session token was only in memory | Construct new TLS client and SessionManager on boot | Re-login when the application first needs a Vault token. |
| Client certificate revoked due to private key compromise | Stop using old cert/key, update Vault cert role/CRL/OCSP per procedure, and revoke affected tokens | Re-login with replacement certificate **after** the new credential is authorized. Do not keep old tokens. |
| Issue certificate from Vault PKI for mTLS on another upstream | Re-issue/reload certificate on the upstream client or server | No Vault re-login needed, unless the credential used for Vault auth itself was changed. |

> **Core rule:** There are two distinct tasks: **(1) switching the TLS client to certificate B** and **(2) switching the Vault session to a token issued via B**. Succeeding at one does not prove the other has completed.

## 4. Configuring Certificates So Vault Accepts Login

Suppose Vault's `cert` auth method is mounted at `auth/cert`, and role `payments-client` grants policy `payments-kv-read`. The Java application has certificate A with DNS SAN `payments.internal`, signed by a CA dedicated to client authentication.

An example Vault configuration **for lab environments or after administrative approval**:

~~~bash
# Enable the auth method if not already present in the test environment:
vault auth enable cert

# Register the CA and constrain the DNS SAN to the workload:
vault write auth/cert/certs/payments-client \
  certificate=@client-auth-ca.pem \
  allowed_dns_sans=payments.internal \
  token_policies=payments-kv-read \
  token_ttl=20m \
  token_max_ttl=1h
~~~

The command above assumes client certificates A and B are both signed by this CA and share the SAN `payments.internal`. If the Vault role pins a specific certificate (self-signed or exact certificate), you must register/update the trust configuration so **B is accepted before disabling A**. When rotating the issuing CA itself, prepare an overlap window accepting both old and new CAs using an appropriate role/trust mechanism and verify login with each credential.

Never use a broad shared CA without appropriate name/extension constraints: any certificate signed by the trusted CA that satisfies the role conditions can receive the corresponding policies. The Vault policy `payments-kv-read` must also follow least privilege, for example:

~~~hcl
path "kv-app/data/payments/config" {
  capabilities = ["read"]
}
~~~

Vault `cert` auth requires the TLS listener configuration to allow client certificates (not disabling client cert processing). If sitting behind a load balancer/reverse proxy that terminates TLS, clearly understand how Vault receives and verifies the certificate identity forwarded by the proxy; **never trust headers sent directly by Internet clients**.

## 5. Spring Cloud Vault: Keystore, Truststore, and Session Lifecycle

For a Spring Boot application using Spring Cloud Vault, a reference configuration is:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: CERT
      ssl:
        key-store: file:/run/secrets/vault-client/client-auth.p12
        key-store-type: PKCS12
        key-store-password: ${VAULT_CLIENT_KEYSTORE_PASSWORD}
        trust-store: file:/run/secrets/vault-client/vault-trust.p12
        trust-store-type: PKCS12
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
        cert-auth-path: cert
        role: payments-client
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 10s
          expiry-threshold: 20s
~~~

**Version note:** `spring.cloud.vault.ssl.role` selects the cert auth role at login and is available in recent Spring Cloud Vault releases (in the 5.x line); if running another version, check the property appendix for your exact release. Versions without `role` typically let Vault match the certificate against roles automatically. The `ssl.*` properties here apply to **Spring Cloud Vault's connection to Vault**, not Spring Boot's HTTP server `server.ssl.*`.

Components:

| Setting | Purpose |
|---|---|
| `authentication: CERT` | Selects Vault authentication via TLS client certificate. |
| `ssl.key-store` | Location of **client certificate + private key**; must not contain only a public certificate. |
| `ssl.trust-store` | CA/certificate used to **trust Vault's HTTPS server**; distinct from the key-store. |
| `ssl.cert-auth-path` | Auth method mount path, e.g. `cert` corresponding to `auth/cert/login`. |
| `ssl.role` (if supported by version) | Selects a specific cert auth role at login, e.g. `payments-client`. |
| `session.lifecycle.enabled` | Allows Spring Cloud Vault to manage Vault token renewal/re-login instead of keeping a static token. |
| `refresh-before-expiry`, `expiry-threshold` | Adjusts when TTL refresh triggers and the threshold before considering a token nearly expired. |

In Spring Vault Core, configuration via `AbstractVaultConfiguration` can construct `ClientCertificateAuthentication` from `ClientCertificateAuthenticationOptions`; the HTTP client/SSLContext must still be configured with the client certificate and truststore. With Spring Cloud Vault auto-configuration, avoid creating a competing `SessionManager` bean unless there is a clear reason.

**Most critical point during rotation:** `file:/run/.../client-auth.p12` is only a path. The JVM/HTTP client may have read the KeyStore and built `SSLContext`/**KeyManager** at startup. **Replacing the file on the filesystem does not prove SSLContext is using the new file.** Do not assume Spring Cloud Vault hot-reloads private keys, client certificates, truststores, and all connection pools just because a Secret volume changed.

## 6. A Java Example Reading a Secret via VaultTemplate

The following service reads a KV v2 key to illustrate application behavior **after login**. Spring Cloud Vault provides `VaultTemplate` and the session manager; business code does not invoke cert login directly:

~~~java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;

@Service
public class PaymentSettingsReader {

    private final VaultTemplate vaultTemplate;

    public PaymentSettingsReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public Map<String, Object> load() {
        var kv = vaultTemplate.opsForVersionedKeyValue("kv-app");
        var response = kv.get("payments/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Expected KV v2 secret is unavailable");
        }
        return response.getData();
    }
}
~~~

The example above does not perform certificate rotation directly. To verify that **certificate B is actually used for a new login**, inspect the TLS client and session lifecycle at the configuration layer, then use a `VaultTemplate` request like the one above to verify KV permissions and access. Reading KV successfully using a still-valid token V1 is **not sufficient** to conclude the certificate cutover is complete.

## 7. Zero-Downtime Input Certificate Rotation Procedure

Suppose you want to transition from certificate **A** to **B** across multiple running Pods. Deployment procedure:

1. **Inventory:** identify the Vault hostname, TLS termination, auth mount, cert role, Vault policy, application identity, KeyStore/truststore locations, each Deployment, and Vault token TTL. Distinguish the client-auth certificate from PKI certificates issued for downstream services.
2. **Prepare B:** issue a cert with matching private key, valid dates, EKU for client authentication, and SANs/extensions accepted by the Vault role. Do not reuse private key A if your policy requires rotating the key as well.
3. **Make Vault trust B first:** if using a pinned cert or a new CA, update the role/chain/trust configuration so B can log in. Even with a CA-based role and the same CA, double-check `allowed_dns_sans`, CN/URI, and revocation policy.
4. **Test B independently:** use a canary workload or test environment with TLS client B to call `auth/cert/login` and read an authorized path. Do not treat Vault accepting a cert in the TLS handshake as proof that the auth role grants the right policies.
5. **Distribute atomically:** create the new PKCS12 KeyStore and mount the Secret/file safely, avoiding partial writes or overly broad read permissions on private key files. Never commit keys or passwords to Git.
6. **Refresh the TLS client:** if the application **lacks a designed and tested hot-reload mechanism**, perform a **rolling restart** of Pods so Spring builds a fresh HTTP client/SSLContext from file B and logs in anew. If dynamic reload exists, swap KeyManager/TrustManager/SSLContext per the HTTP client contract, close or recreate pooled TLS connections, and establish a new session using B.
7. **Switch sessions to B:** verify a successful `auth/cert/login` using B; token V2 must have the expected roles/policies. Every Pod must use the new session rather than continuing on token V1 from cert A.
8. **Retire A:** once all replicas operate using B, remove A from distribution and update CRL/OCSP or the role as appropriate. If policy requires revoking old access immediately, **revoke old Vault tokens** and evaluate any related dynamic leases.
9. **Monitor and wrap up:** check TLS error rates, login/renew metrics, `VaultTemplate` KV reads, restarts, and readiness. Record certificate serial/fingerprint, deployment timestamp, and outcome; never log private keys or Vault tokens.

~~~mermaid
flowchart TD
    A[Prepare cert B and private key] --> B[Register trust and role for B in Vault]
    B --> C[Canary login with B]
    C --> D{Token and expected policies issued?}
    D -- No --> E[Check CA, SAN, EKU, TLS, role, CRL]
    E --> C
    D -- Yes --> F[Deliver KeyStore B to Pods]
    F --> G[Reload SSLContext + session or rolling restart]
    G --> H[Pod logs in anew with B, receives V2]
    H --> I{All replicas read secrets successfully?}
    I -- No --> J[Keep A during overlap, troubleshoot error]
    J --> G
    I -- Yes --> K[Stop trusting A, handle old tokens/leases]
    K --> L[Monitor and close rotation window]
~~~

### Why Is a Rolling Restart Often More Reliable?

On Kubernetes, updating a mounted `Secret` volume eventually updates the file on disk, but **does not automatically rebuild the JVM TLS client**. When using a Secret via environment variables, Pods must also restart to pick up new values. In Spring Cloud Vault without a proven custom hot-reload mechanism, rolling Pods creates **a fresh TLS client + a fresh Vault session** at startup, which is much easier to verify.

Example operation on a **test Deployment** after the Secret is updated:

~~~bash
kubectl -n payments rollout restart deployment/payments-api
kubectl -n payments rollout status deployment/payments-api
kubectl -n payments get pods -l app=payments-api
~~~

In production, configure `maxUnavailable`/`maxSurge`, readiness probes, and Vault dependencies appropriately to preserve availability. Never pass KeyStore passwords on the command line or in rollout logs.

## 8. Inspecting a Certificate Before Deploying to the Application

To inspect standard fields of a **public** certificate (without printing the private key):

~~~bash
openssl x509 -in client-B.pem -noout \
  -subject -issuer -dates -serial -fingerprint -sha256

openssl x509 -in client-B.pem -noout -text
~~~

Verify `NotBefore`/`NotAfter`, DNS/URI SANs, `Extended Key Usage: TLS Web Client Authentication`, certificate chain, and serial. Cross-check cert B against the Vault role policy. The `-text` output can contain identity details and extensions, so run it only in authorized operational environments; do not copy the full output into public logs.

If the KeyStore is PKCS12:

~~~bash
# Illustrative lab keystore creation only; never put real private keys in repos.
openssl pkcs12 -export \
  -in client-B.pem \
  -inkey client-B.key \
  -certfile client-chain.pem \
  -name vault-client \
  -out client-auth-B.p12

# Command prompts interactively for password; do not pass passwords via argv.
keytool -list -v -storetype PKCS12 -keystore client-auth-B.p12
~~~

Verify the KeyStore contains a **PrivateKeyEntry** (not only `trustedCertEntry`), the alias selected by KeyManager matches, the chain is complete, and the deployment password matches. A PKCS12 containing a public certificate without a private key **cannot prove client identity during a TLS handshake**.

Test login from an isolated environment:

~~~bash
# Vault returns client_token in the response; do not send this output
# to shared logs or commit it to storage systems.
curl --request POST \
  --cacert vault-server-ca.pem \
  --cert client-B.pem \
  --key client-B.key \
  --header "Content-Type: application/json" \
  --data '{"name":"payments-client"}' \
  "$VAULT_ADDR/v1/auth/cert/login"
~~~

`--cacert` here verifies **Vault's server TLS certificate**; `--cert`/`--key` are the **client credentials** to log in to Vault. Inspect the returned Vault token only in a protected lab environment; avoid capturing responses containing tokens in terminal history, build artifacts, or public dashboards. In real operations, use a redacting test helper to output only status, role, and policies.

## 9. Role of LifecycleAwareSessionManager

Spring Vault provides `LifecycleAwareSessionManager` to manage `LoginToken` after authentication login:

- **Renew**: while the token is renewable and has not hit its lifetime limit, the session manager can renew it, usually **without logging in again**.
- **Re-login**: when the session token can no longer be used (TTL hits limit, non-renewable token, revoked, or renewal fails), the session manager calls `ClientAuthentication` to obtain a new token.
- **Shutdown**: the lifecycle manager can revoke `LoginToken` instances it manages upon session closure; if a Pod is killed abruptly, revocation is not guaranteed to run.

Do not rely on `LifecycleAwareSessionManager` to decide when to **switch TLS certificate A → B**. It manages the **Vault token**, and does not automatically watch KeyStore file changes, build a new `SSLContext`, close old sockets, and switch immediately to a new identity.

If zero-restart hot-reload is required, design and test a synchronized TLS client + session recreation mechanism. Do not assume changing one configuration field or calling `renew` will force a login using cert B. Before discarding the old token, consider the impact on secret leases: Vault may revoke leases tied to a token when that token is revoked or expires. If using dynamic secrets, implement dedicated renewal/re-issuance handling such as `SecretLeaseContainer` or application lifecycle credential refresh.

## 10. Common Errors and Diagnostics

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| `SSLHandshakeException`, `bad_certificate`, or `certificate_unknown` | Certificate B missing EKU, mismatched private key, client cert not sent, wrong trust/chain, misconfigured TLS termination | Inspect handshake in test env, KeyStore entry, client and server certs, truststore, and Vault TLS listener. |
| `PKIX path building failed` | JVM does not trust Vault server's TLS certificate chain | Update **truststore**/SSLContext; do not mistakenly edit the cert auth role. |
| `auth/cert/login` returns `400/403` | Cert handshake succeeded but failed CA, SAN/role, CRL/OCSP, or auth path check | Compare Vault config `auth/cert/certs/<role>` with permitted logs/audits. |
| Certificate B is on disk, yet login still shows identity A | JVM/HTTP connection pool/KeyManager is still using the old SSLContext | Rolling restart or tested TLS client reload mechanism; inspect serial/fingerprint from Vault audit. |
| V1 renewal fails right after switching cert A → B | Certificate binding retains identity from initial login, token max TTL reached, or token revoked | Perform a fresh login with B and use V2; do not disable binding to mask errors. |
| `VaultTemplate` KV read succeeds even though B cannot log in | Application is still using valid V1 | Verify a login event for **B** and new token/session, not just a single successful read request. |
| After restart, all Pods fail to log in | Role does not trust B yet, wrong KeyStore/password, secret volume not ready, or Vault outage | Pause rollout, keep healthy A replicas if safe, and restore trust/config. |
| `403 permission denied` at `kv-app/data/...` after successful login | Token V2 lacks policy or KV v2 path is wrong | Compare policy/role/token metadata; do not blindly retry login like a network error. |
| Cert A revoked, yet token V1 still works | Certificate revocation and Vault token revocation are two separate mechanisms | Locate and revoke related tokens per procedure; tune TTLs to bound exposure windows. |

Authentication, authorization, and network errors can appear together after a rollout. When diagnosing, explicitly isolate the **phase**: TLS handshake → `auth/cert/login` → Vault token renew → `VaultTemplate` request. Never log private keys, passwords, `X-Vault-Token` headers, or raw login bodies.

## 11. Monitoring and Integration Testing

Use a lab Vault, self-issued test client certificates A/B, a path-restricted auth role, and a Spring Boot app with `VaultTemplate`. At minimum, verify:

| Test Case | Execution | Expected Result |
|---|---|---|
| Initial login | App starts with KeyStore containing A | Vault cert login returns token V1; reads authorized KV v2 path. |
| B accepted by Vault | Issue B with matching CA/SAN; log in independently before updating app | B obtains token with expected role/policies, no extra privileges. |
| File replacement while running | Replace PKCS12 file on volume **without reloading SSLContext** | Do not assume app uses B; TLS/login inspection proves it may still use A. |
| Rolling restart with B | Update Secret/volume then restart canary/Pod | New Pod logs in via B and `VaultTemplate` reads KV. |
| Renewal under binding | Obtain token V1 with A, swap TLS credential to B, and attempt renewal under default config | Observe binding can cause V1 renewal to fail; login with B succeeds and issues V2. |
| Expired/untrusted certificate | Use expired test cert, wrong SAN, or unregistered CA | Login/handshake rejected at the appropriate layer; no token issued. |
| Vault server CA rotation | Switch server certificate to a new CA in lab | App needs a new truststore; client cert auth role is not where server trust is fixed. |
| KV permissions after login | Modify test role policy to drop `read` | Login may still succeed, while KV returns `403`; distinguish ACL errors from certificate errors. |
| Revoke V1 when retiring A | Revoke old token via admin procedure in lab | Requests using V1 are denied; V2 flow keeps working. |

A Java integration test for **reading a secret after login** (which does not by itself verify rotation) can be written as:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultTemplate;

@SpringBootTest
class VaultCertificateAuthenticationIT {

    @Autowired VaultTemplate vaultTemplate;

    @Test
    void readsKvAfterCertificateLogin() {
        var kv = vaultTemplate.opsForVersionedKeyValue("kv-app");
        var secret = kv.get("payments/config");
        assertNotNull(secret, "Lab KV secret must exist and be readable");
    }
}
~~~

This test requires a configured Vault server and cert auth role; without a proper server/KeyStore, it fails at setup. For **rotation** testing, test orchestration must recreate the HTTP client and session, execute login B, and observe the role and identity from redacted audit/metadata; you cannot simply mock `VaultTemplate` or assert a single KV read using V1.

### Suggested Production Metrics / Alerts

- Expiration timestamps of client certificates A/B, days remaining, count of replicas running the new certificate (using only serial/fingerprint within authorized monitoring bounds).
- Success/failure rates for TLS handshakes, `auth/cert/login`, `auth/token/renew-self`, and KV/Transit/PKI requests.
- Unexpected re-login counts, aggregated Vault token TTLs, post-login `403` errors, and Vault latency.
- Pod readiness, restart rate, or rollout failures. Do not tie liveness directly to Vault uptime to avoid cascading restarts during transient Vault disruptions.
- Audit trail of actor/role/cert serial alongside the A → B transition time, **without** attaching tokens, private keys, or raw secrets to metric labels.

## 12. Checklist Before Declaring Certificate Rotation Complete

- [ ] Identify accurately whether client auth cert, Vault server CA, or downstream PKI cert is being rotated.
- [ ] Certificate B is valid, has a matching private key, proper EKU/SAN, and a valid chain.
- [ ] Vault cert auth role trusts certificate B, constrains identity, and attaches a least-privilege policy.
- [ ] New keystore/truststore is distributed securely and the JVM TLS client **actually reloads** it.
- [ ] An `auth/cert/login` session using B has succeeded; token V2 carries expected policies/TTL.
- [ ] `VaultTemplate` performs required operations **using V2** on every replica.
- [ ] Tokens/leases tied to session A are handled per operational and security requirements.
- [ ] Certificate A is removed or revoked **after** B runs stably; do not extend the overlap window unnecessarily.
- [ ] Error metrics, audits, readiness, and alerts are checked throughout the actual rotation window.

## 13. Summary

In SPRING_VAULT, rotating an input certificate used for Vault `cert` authentication requires **Vault trusting the new certificate**, **Spring Vault using the new KeyStore/TLS context**, and **the application establishing a new Vault session with that certificate**. The Vault token retains an independent lifecycle: it can renew while valid, or require re-login when hitting limits, being revoked, or failing certificate binding. Rotating the server truststore or another system's PKI certificate follows a separate mechanism and does not inherently require re-authenticating to Vault.

In Java/Kubernetes systems, the reliable workflow is to prepare B, verify login with B, rolling-restart Pods lacking verified TLS hot-reload, confirm receipt of token V2 and secret reads, and finally retire A and handle old tokens/leases. Separating the TLS layer, certificate layer, and Vault session layer prevents both outages and lingering access gaps after rotation.

## References

- HashiCorp Vault — [TLS Certificate Auth Method](https://developer.hashicorp.com/vault/docs/auth/cert).
- HashiCorp Vault — [TLS Certificate Auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/cert), including `auth/cert/login` and `disable_binding`.
- Spring Cloud Vault — [TLS Certificate Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html).
- Spring Cloud Vault — [Common application properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html).
- Spring Vault — [Authentication methods and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- Spring Vault — [Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
- Spring Cloud Vault — [SSL Bundles](https://docs.spring.io/spring-cloud-vault/reference/ssl-bundles.html), for Vault-managed PKI certificates consumed by applications.
