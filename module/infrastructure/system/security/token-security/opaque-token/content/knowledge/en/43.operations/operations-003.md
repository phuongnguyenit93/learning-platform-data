# Certificate Management

## 1. Overview: how do certificates relate to opaque access tokens?

In OAuth 2.0, an **opaque access token** is a string from which the Resource Server (RS) cannot read claims in a public format like JWT on its own. The RS usually sends the token to the **Authorization Server (AS)** via introspection (RFC 7662) to verify `active`, scope, audience, expiration, and required metadata. The transport between the client, RS, and AS must be protected, while higher-security deployments may use **mutual TLS (mTLS)** and **certificate-bound access tokens** (RFC 8705).

Therefore, certificate management is the work of **PKI lifecycle operations**: issuance, private key storage, trust verification, distribution, renewal, key rotation, revocation, monitoring, and incident recovery. An expired certificate can cause all introspection to fail, even if the token is still active in the AS. An mTLS certificate that is replaced without changing the certificate-bound token can cause requests to be rejected even though the token is still valid.

### 1.1. Lesson context

The **Certificate Management** lesson belongs to the **Operations** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module's goal is to understand OAuth 2.0 opaque access tokens, distinguish them from JWTs, validate via introspection, scope/audience/expiry/revocation/caching, and fault tolerance. This lesson focuses on the **certificate and key lifecycle** serving those flows, without confusing PKI with the token lifecycle.

### 1.2. A production scenario

~~~text
Users -> [TLS] -> API Gateway -> Orders Resource Server
                                  |
                                  | [TLS or mTLS]
                                  v
                          Authorization Server
                         /oauth2/introspect
                         /oauth2/revoke

Partners -> [mTLS] -> Payments Resource Server
                     (cert-bound opaque token)
~~~

Suppose the AS server TLS certificate expires at 02:00. Orders RS cannot establish TLS to the AS, leading to `introspection unavailable`. On a cache miss, the RS must **fail closed** and must not treat the token as active simply because of a certificate error. If Payments issues a token bound to client certificate C1, and the client switches to C2 while still using the C1 token, the RS must reject it because the thumbprint does not match.

### 1.3. Learning outcomes

After the lesson, learners can:

1. Distinguish server TLS certificates, client mTLS certificates, CA trust anchors, and token confirmation metadata.
2. Configure certificate chain/hostname verification properly and protect private keys with an appropriate truststore/keystore.
3. Explain mTLS client authentication with the AS versus mTLS proof-of-possession when calling the RS.
4. Check `cnf["x5t#S256"]` of an opaque token via introspection per RFC 8705.
5. Build inventory, expiry alerts, key/certificate rotation, CA rollover, and rollback without creating fail-open.
6. Operate ingress/proxy/service mesh without trusting client-supplied certificate headers.
7. Measure TLS/mTLS incidents to distinguish certificate errors from inactive tokens, missing scope, or AS outage.
8. Write tests/runbooks and a certificate operations checklist for production.

## 2. Four types of trust material to manage separately

| Component | Private key holder | Verifying party | Purpose |
| --- | --- | --- | --- |
| **AS HTTPS server certificate** | AS/authorized reverse proxy | RS OAuth client, admin console, other clients | Authenticate AS endpoint, protect introspection/revocation traffic |
| **RS HTTPS server certificate** | RS/gateway/ingress | API client, browser/workloads | Protect client→RS Bearer token, API response |
| **mTLS client certificate** | OAuth client or RS workload | AS at introspection/token endpoint, or RS at protected resource | Authenticate client and/or prove key possession |
| **CA root/intermediate trust material** | CA operator holds signing key, clients hold public cert | TLS verifiers | Build chain-of-trust; not a per-service private key |

In addition, a deployment may use JWT signing keys, DPoP keys, event-signing keys, or encryption keys. They **are not automatically X.509 TLS certificates** and should not be managed as the same material.

### 2.1. Certificates differ from private keys

An X.509 certificate contains a public key, subject/SAN, issuer, validity, serial number, extensions, and a CA signature. The corresponding **private key** proves possession of the key. The public certificate can usually be shared according to policy; the private key must be protected and not placed in Git, logs, container images, or chat/tickets.

~~~text
AS certificate (public) -- presented to RS during TLS handshake
AS private key         -- used by AS TLS endpoint; never sent to RS
CA trust anchor        -- installed/approved at RS to validate server chain

RS mTLS client certificate -- presented to AS when AS requests client auth
RS mTLS private key         -- signs TLS handshake proof, remains with RS
~~~

### 2.2. Truststores differ from keystores

- **Keystore**: usually contains a private key + certificate chain for the identity that the workload **owns**; for example PKCS#12 or JKS depending on the runtime.
- **Truststore**: usually contains public CA certificates/anchors or explicitly trusted certificates used to **verify peers**.
- **PKCS#12**: standard container supported by Java; can contain both keys and certificates, but keystore/truststore roles remain distinct.
- **Secret manager/HSM/KMS**: systems that manage, protect, or perform crypto using keys; TLS key integration capability depends on the provider.
- **Trust-on-first-use (TOFU)** and `trustAll` do not replace proper CA validation for OAuth token traffic.

A valid mTLS certificate **does not automatically prove that the OAuth token has a valid scope/audience**.

### 2.3. Mapping trust boundaries

~~~mermaid
flowchart LR
    C[OAuth client] -->|Bearer token via HTTPS| G[Trusted API Gateway]
    G -->|Protected downstream channel| R[Resource Server]
    R -->|TLS with AS hostname validation| A[Authorization Server]
    A --> D[(Authoritative Token Store)]
    C -->|Optional mTLS certificate| G
    A -->|RFC 7662 metadata| R
    R --> P[Authorization policy]
~~~

Each arrow requires an entity that verifies peer identity, a trust policy, and behavior when verification is not possible. Do not treat the internal network as trusted by default.

### 2.4. "What fails, what breaks?" table

| Incident | Direct result | Does not mean |
| --- | --- | --- |
| AS HTTPS certificate expired | RS should not trust TLS session with AS | User token was revoked |
| RS HTTPS cert expired | OAuth client cannot connect to RS securely | AS token store is down |
| RS mTLS client cert rejected by AS | AS caller authentication failed | User access token is inactive |
| Client certificate mismatch with bound token | RS rejects proof-of-possession | Access token expired |
| CA root missing in truststore | Peer chain cannot be verified | Certificate is definitely under attack |
| TLS hostname mismatch | TLS peer identity violates contract | Hostname verification can be disabled |
| Opaque token `active:false` | Token not active for caller/context | TLS certificate expired |
| Token active but missing scope | Authorization deny | mTLS handshake wrong |

## 3. HTTPS for introspection and revocation: not just "having TLS"

### 3.1. Introspection flow

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-test-credential>
Content-Type: application/x-www-form-urlencoded

token=synthetic-opaque-access-token
~~~

The AS client (usually the RS itself) needs to protect the **raw opaque Bearer token in the request body** and the RS caller credentials in `Authorization`. Use TLS with proper peer verification; do not send to an endpoint determined by client headers/user input.

### 3.2. Server certificate verification

The TLS client needs to check at least:

1. The certificate chain connects to a trusted root/approved intermediate per policy.
2. The certificate is within its validity interval with an accurate clock.
3. The peer hostname matches the SAN DNS/IP of the URL actually being called.
4. Signature/key algorithms and EKU match the TLS stack policy.
5. The peer certificate does not violate constraints/policies of the trust configuration.
6. Certificate revocation status is handled per PKI policy/threat model, without assuming the library handles everything on its own.
7. Redirect/failover does not send tokens/Basic credentials to an untrusted origin.

**Hostname verification differs from CA chain validation.** A certificate signed by a trusted CA whose SAN is `evil.example.com` is not valid for `auth.example.com`.

### 3.3. Why trust-all must not be used

Wrong:

~~~java
// Anti-pattern: do not use in production or security integration tests.
TrustManager[] trustAll = { /* accepts every peer certificate */ };
HostnameVerifier alwaysTrue = (hostname, session) -> true;
~~~

This allows a MITM to impersonate the AS, steal tokens/RS caller secrets, or return `{"active":true}` for any token. When a production TLS certificate fails, the right solution is to restore the certificate/chain/CA and roll out the truststore safely, **not downgrade verification**.

### 3.4. TLS policy

Choose TLS versions/cipher suites appropriate to the current platform state and organizational standards (usually TLS 1.2/1.3 with modern cryptography). Avoid deprecated protocols/ciphers, compression/insecure renegotiation, and weak signature/key profiles. Use maintained client libraries, and do not write your own TLS implementation.

### 3.5. Redirects and egress

The introspection HTTP client should not follow redirects to a third-party site carrying Basic headers/form tokens. Configure fixed trusted AS endpoint(s), hostname verification, egress allowlisting, and do not pass raw tokens in query strings. A proxy returning 200 login HTML is also **not** considered introspection `active:true`.

### 3.6. Error milestones to audit

When a TLS handshake fails, log structurally:

~~~json
{
  "event": "oauth.introspection.transport_failure",
  "resource_server": "orders-api",
  "as_id": "commerce-as",
  "failure_class": "TLS_HOSTNAME_MISMATCH",
  "server_identity": "auth.example.com",
  "request_id": "req-test-100",
  "result": "VERIFICATION_UNAVAILABLE"
}
~~~

This is an example event; do not log raw tokens, Basic secrets, keystore passwords, full PEM private keys, or stack traces carrying the request body. **VERIFICATION_UNAVAILABLE does not equal REVOKED.**

## 4. OAuth 2.0 mTLS client authentication differs from Bearer tokens

### 4.1. What is mTLS?

In mutual TLS, not only does the client verify the server certificate; the server also requests and verifies the **client certificate** during the TLS handshake. The client proves possession of the corresponding private key via the TLS mechanism. For OAuth 2.0, RFC 8705 standardizes mTLS client authentication and certificate-bound access tokens.

There are two important contexts:

- **RS or OAuth client → AS**: calling the token/introspection/revocation endpoint using a registered OAuth client credential; the client cert can be used as the client authentication method per AS configuration.
- **OAuth client → RS**: presenting a client cert at a TLS endpoint trusted by the RS, which can prove ownership bound to the access token's `cnf.x5t#S256`.

A workload may use **different certificates** for these two paths. Do not assume the certificate the RS uses to introspect the AS is the same certificate the user/client presents to the RS.

### 4.2. Two OAuth mTLS methods in RFC 8705

- `tls_client_auth`: the AS verifies the certificate chain and matches registered subject DN/SAN constraints against OAuth client metadata. Metadata may include `tls_client_auth_subject_dn` or SAN DNS/URI/IP/email profiles.
- `self_signed_tls_client_auth`: a self-signed certificate/public key is registered via an appropriate mechanism; this does **not** mean disabling TLS server validation globally or accepting every self-signed peer.

Registration method, key identifier, certificate presentation, and trust anchors depend on the AS/profile. Do not just inspect an `X-Client-Cert` header and let client authentication pass.

### 4.3. AS metadata and mTLS endpoint aliases

RFC 8705 allows `mtls_endpoint_aliases` metadata to define dedicated mTLS endpoints. Clients must use the exact registered AS endpoint, exact hostname, and trust; do not arbitrarily replace hostname/port and bypass TLS validation.

~~~json
{
  "issuer": "https://auth.example.com",
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.com/oauth2/token",
    "revocation_endpoint": "https://mtls.auth.example.com/oauth2/revoke",
    "introspection_endpoint": "https://mtls.auth.example.com/oauth2/introspect"
  }
}
~~~

This is illustrative metadata; do not assume every AS publishes these three aliases.

### 4.4. Client authentication ≠ authorization

A successful AS TLS handshake identifying `client_id=orders-rs` is only **client authentication**. The AS still has to verify whether that client **is authorized to introspect a specific token/audience**. An RS calling introspection with a valid cert for Payments may be rejected if the token is only for Orders.

### 4.5. Scope, audience, and time remain mandatory

A valid cert also does not fix `active:false`, an expired token, wrong `aud`, or missing `scope`. Certificate authentication only solves part of the threat model and does not replace OAuth token policy.

### 4.6. Do not share private keys across workloads

If Orders, Payments, and Reports share the same client private key/certificate for "configuration convenience," compromising one pod can allow impersonating every workload. Use per-client/per-service identity, registration, CA policy, and corresponding key rotation; mTLS does not provide isolation if everyone shares one identity.

## 5. Certificate-bound opaque access tokens per RFC 8705

### 5.1. Why are sender-constrained tokens needed?

A **pure Bearer** opaque access token can be used by an attacker if the token string is leaked, as long as the token is still valid and has no additional binding. With a **certificate-bound token**, the AS binds the token to the certificate of the party permitted to use it. The RS only accepts a request when the token is valid **and** the TLS client has proved possession of the private key of that exact certificate.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client with cert C1
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Request token under authorized AS policy
    AS-->>C: Opaque token T1 bound to certificate C1
    C->>RS: HTTPS/mTLS request with T1 and cert C1
    RS->>AS: Introspect T1 with RS caller credentials
    AS-->>RS: active=true, cnf.x5t#S256=thumbprint(C1)
    RS->>RS: Verify TLS peer cert thumbprint and token metadata
    RS-->>C: Authorized response if all checks pass
~~~

**Two separate things:** the AS may issue a token under a grant and binding configuration; the RS verifies the token via introspection while enforcing the certificate presented on the *protected resource request*. A token being certificate-bound does not mean the AS must use that exact certificate to authenticate the OAuth client at every endpoint; follow the exact AS registration/profile.

### 5.2. Confirmation metadata in introspection

An RFC 7662 response may carry the `cnf` extension per RFC 8705:

~~~json
{
  "active": true,
  "client_id": "partner-app",
  "sub": "partner-service",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "vH3ExampleSyntheticCertThumbprint"
  }
}
~~~

The `x5t#S256` value in the example is a **placeholder**, not a valid thumbprint for cryptographic comparison. In practice, this is the Base64URL (no padding) of the SHA-256 hash over the **DER encoding of the entire X.509 leaf certificate**, not a hash of only the public key/SPKI, CA chain, subject string, or serial number.

### 5.3. What must the RS verify?

At minimum:

1. The request to the protected resource goes through a TLS endpoint that has verified the **actual client certificate**, per the trust contract.
2. The RS has evidence that the peer actually possesses the certificate's private key (TLS handshake), not just a header injected by an attacker.
3. The RS introspects opaque T1 through a trusted AS and receives `active:true`.
4. The AS response has the required `cnf["x5t#S256"]` and valid data type per profile.
5. The RS computes SHA-256/DER of the leaf certificate of the **caller to the resource endpoint**, and compares it for an exact match with the expected thumbprint.
6. The RS checks issuer, audience, scope, expiration/not-before, and authorization rules.
7. Only when all conditions pass is a principal created/allowed; token state caching must not skip the certificate check on each request.

**Critically important:** the certificate the RS uses to connect **to the AS introspection endpoint** is the RS caller's certificate; it is not the certificate to compare against `cnf.x5t#S256` of the token presented by the user/partner to the RS.

### 5.4. Formula

Let `C` be the leaf X.509 certificate presented in the mTLS protected resource request:

\[
\operatorname{thumbprint}(C)=
\operatorname{BASE64URL\_NO\_PAD}\big(
\operatorname{SHA256}(\operatorname{DER}(C))
\big).
\]

The RS only accepts when:

\[
\text{validToken}(T)\land
\text{validCertificate}(C)\land
\bigl[\operatorname{thumbprint}(C)=\operatorname{cnf}_{T}(\text{x5t\#S256})\bigr]
\land\text{policyAllows}(T,\text{request}).
\]

Do not treat thumbprint equality as sufficient if TLS certificate validation/ownership has not occurred.

### 5.5. Java helper to compute x5t#S256

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Base64;

public final class CertificateThumbprints {
    private CertificateThumbprints() {}

    public static String sha256DerBase64Url(X509Certificate peer)
            throws Exception {
        byte[] der = peer.getEncoded(); // Full leaf cert DER, not SPKI.
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(der);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
~~~

This is a helper that computes a public certificate fingerprint; it **does not verify TLS peer, chain, hostname, EKU, or token by itself**. In practice, the helper needs to be wired to the authenticated TLS client certificate provided by the trusted ingress/container and fail closed when evidence is missing.

### 5.6. Common mistakes

| Wrong | Why dangerous | Better |
| --- | --- | --- |
| Check only `active:true` | Drops sender constraint | Verify `cnf.x5t#S256` on every request |
| Compare thumbprint of AS HTTPS cert | Wrong peer identity | Compare leaf cert of OAuth client to RS |
| Compare public key/SPKI fingerprint | Not RFC 8705 certificate thumbprint | SHA-256 of entire DER cert |
| Compare only certificate serial | Not globally unique, wrong binding | SHA-256 of DER cert |
| Read certificate from public header | Client can spoof | Trusted TLS container/gateway-authenticated metadata |
| `cnf` present but parser ignores it | Easily downgrades to Bearer | Reject unsupported binding profile |
| Certificate matches but token expired | Drops time policy | Enforce `exp` and all token rules |
| Cache `active:true` and skip mTLS on next request | Allows using stolen token | Enforce proof on every request |

### 5.7. Rotating a certificate changes token binding

**Replacing leaf certificate C1 with C2 usually changes `x5t#S256`**, even when C2 uses the same public/private key but is reissued (DER bytes differ). Tokens bound to C1 **do not automatically transfer** to C2. A new token bound to C2 must be issued, and client/RS changes must follow a controlled rollout.

Do not modify the `cnf` response from the AS locally or allow "arbitrary" C1/C2 thumbprints at the RS. Tokens may only be bound according to confirmation metadata issued by the AS and approved policy.

## 6. TLS termination at gateway/service mesh: who actually sees the client certificate?

### 6.1. Direct mTLS at the RS

~~~text
Partner --TLS with client cert C1--> Payments RS TLS listener
                                  |
                                  -> peer certificate C1 from verified TLS
                                  -> introspection T1 gives cnf(C1)
                                  -> compare C1 thumbprint and authorize
~~~

In this model, the RS/TLS runtime directly accesses the verified peer certificate; trust chain/identity and token proof can be verified at the RS.

### 6.2. TLS termination at the gateway

~~~text
Partner --mTLS cert C1--> API Gateway --mTLS cert G1--> Payments RS
                              |
                              -> verified C1 at gateway
                              -> secure assertion of C1 identity/thumbprint
                                  to Payments RS
~~~

**Payments RS may only see gateway cert G1**, not the original partner cert C1. If the RS compares G1 against `cnf(C1)` it will reject valid requests; more dangerously, if it just trusts an `X-Client-Cert` header sent by the partner, an attacker can impersonate the binding.

### 6.3. Requirements for certificate forwarding

If the design chooses for the gateway to enforce proof or pass assertions to the RS, it needs:

- The gateway **itself verifies** the TLS client chain/ownership and AS token binding at an authoritative policy enforcement point; or securely passes certificate evidence for the RS to verify.
- Strip/overwrite incoming headers carrying certificates/thumbprints from external clients.
- Allow only authenticated gateways to call the RS; use mTLS/internal network policy and separate authorization.
- Transmit the certificate/thumbprint via an authenticated mechanism with integrity/audience/freshness protection, preventing replay/spoofing.
- Bind the assertion to the request/token/method/path per the architecture, otherwise mix-ups between requests can occur.
- The RS must not treat a missing proof assertion as "mTLS not needed"; fail closed on routes requiring certificate binding.
- Have integration tests with forged request headers and gateway bypass paths.

A plain HTTP header on an internal LAN **is not trust evidence by itself**. A service mesh sidecar certificate is the proxy's workload identity, not the original end-user/partner certificate.

### 6.4. Which model to choose?

| Model | Advantages | Risks/costs |
| --- | --- | --- |
| RS direct mTLS | Clear certificate boundary | RS manages listener/cert/trust, load balancer complexity |
| Gateway enforces full token+cert | Centralized checks | Gateway must enforce properly; RS trusts delegated auth context |
| Gateway verifies cert, RS verifies token binding | Separation of responsibility | Secure authenticated context propagation, no spoof |
| Service mesh mTLS only between pods | Workload isolation | **Does not** prove caller outside the mesh holds certificate C1 |

Authority over "who verifies what" must be documented clearly in security architecture, tests, and operations ownership.

### 6.5. Redirect/SNI and hostname

With AS HTTPS/mTLS, SNI/URL hostname, truststore, and registered endpoint alias must be consistent. Switching from `auth.example.com` to `mtls.auth.example.com` requires verifying the exact SAN of the **new** certificate, not disabling hostname verification when using an endpoint alias.

## 7. PKI, certificate chain, keystore, and truststore

### 7.1. Certificate chain

A TLS peer may send:

~~~text
Leaf certificate: auth.example.com
  -> Intermediate CA: Org Issuing CA 2026
  -> Root CA: Org Root CA
~~~

The verifier must have the trusted root/anchor per policy, check chain constraints and hostname. Servers usually send leaf+intermediates, not necessarily the root. **Having the root in the truststore while missing an intermediate on the TLS path** can still cause validation to fail depending on the client/path building.

### 7.2. X.509 attributes to verify

| Attribute | Operational meaning |
| --- | --- |
| `Subject Alternative Name (SAN)` | DNS/IP/URI identity; HTTPS hostname match |
| `Not Before / Not After` | Validity period, requires accurate clock |
| `Issuer` | Issuing CA/intermediate |
| `Serial Number` | Identifier in CA domain, supports CRL |
| `Subject DN` | Identity metadata; do not rely on CN alone |
| `Key Usage / Extended Key Usage` | serverAuth/clientAuth per profile |
| `Basic Constraints` | CA vs end-entity certificate |
| `Certificate Policies` | CA/enterprise trust policy constraints |
| `Signature Algorithm` | Matches crypto baseline |
| `SPKI / Public key algorithm` | RSA/ECDSA/... per TLS stack/client compatibility |
| `Authority/Subject Key Identifier` | Assists chain building |
| `CRL Distribution Points / AIA` | Means to retrieve status/chain per PKI |

**Check RFC 5280/TLS verifier using standard libraries**, do not verify the chain manually by comparing Subject/Issuer strings.

### 7.3. PKCS#12 on Java

Example key alias inventory using keytool (only in authorized environments):

~~~bash
keytool -list -v \
  -keystore /secure/certs/rs-client.p12 \
  -storetype PKCS12
~~~

Do not put passwords on the command line or in console history; note that keytool can prompt for the password. Certificate chain/public details may be emitted to logs, though data classification still applies. **Do not export private keys as text** to send via tickets/Slack.

### 7.4. Inspecting public certificates with OpenSSL

~~~bash
openssl x509 -in as-server-cert.pem -noout -text
openssl x509 -in as-server-cert.pem -noout -dates
openssl x509 -in as-server-cert.pem -noout -fingerprint -sha256
~~~

OpenSSL fingerprints are displayed as hex with colons; `cnf.x5t#S256` needs Base64URL of the hash over the DER certificate, **do not copy the displayed hex string directly**.

An endpoint check:

~~~bash
openssl s_client -connect auth.example.com:443 \
  -servername auth.example.com \
  -showcerts -verify_return_error
~~~

Run with the proper trusted CA options and approved network/port. Output showing the chain and verify status **does not replace full client app behavior**; an end-to-end Spring HTTP client test with the actual truststore/SNI is required. Do not paste secrets or real tokens into commands.

### 7.5. Private key storage

- PKCS#12/JKS files only when filesystem permissions/volume encryption/secret rotation are appropriate.
- KMS/HSM/Vault/PKCS#11 if risk/throughput/vendor integration supports it.
- Do not embed private keys in container images, Git, plaintext Helm values, or application.yml.
- Separate keys for AS server, RS caller, partner client, and event signing.
- Audit key access/usage if the platform supports it.
- Do not use dev self-signed certificates as a trust-all production baseline.

### 7.6. Java truststore configuration is part of the TLS client

A JVM may use the default truststore, a custom application truststore, or the trust manager of a separate HTTP client. Creating `truststore.p12` **does not mean** Spring RestClient/WebClient is using it. You need to identify the TLS stack actually calling AS introspection (JDK HttpClient, Apache HttpClient, Reactor Netty, ingress proxy...) and verify the runtime trust context with an integration test.

## 8. Certificate inventory: prerequisite of operations

### 8.1. Do not start from the expiration date

An inventory needs to show:

- **Owner**: team responsible for issuance/rotation/incidents.
- **Role**: AS HTTPS, RS HTTPS, AS caller mTLS, client→RS binding, CA root/intermediate.
- **Identity**: SAN/registered OAuth client ID, issuer, tenant/environment.
- **Location**: load balancer, ingress, gateway, Kubernetes secret, Java keystore, HSM.
- **Private key custodian**: key rotation/access control location, without recording the key value.
- **Trust dependencies**: who uses this certificate/CA to connect.
- **Validity**: notBefore/notAfter, expected renewal lead time.
- **Binding**: whether tokens are bound to leaf `x5t#S256`; max lifetime.
- **Rotation**: automation/manual steps, reload mechanism, rollback plan.
- **SLO**: alert, service-level availability, change owner.
- **Audit**: approved CSR/certificate issuance, deploy, validation evidence.

### 8.2. Illustrative sanitized inventory record

~~~yaml
certificate_id: cert-orders-rs-caller-prod
environment: production
purpose: oauth2-introspection-mtls-client
owner_team: identity-platform
service: orders-api
oauth_client_registration: orders-rs
issuer_id: commerce-as
certificate_subject_san: spiffe://company.example/orders/production
key_reference: vault-path-id-not-a-secret
store_type: PKCS12-or-PKCS11
trust_profile: commerce-as-client-auth
not_before: "2030-03-01T00:00:00Z"
not_after: "2030-06-01T00:00:00Z"
renewal_lead_days: 30
reload_capability: tested-restart-required
bound_access_tokens: false
rotation_runbook: approved-runbook-id
last_rotation_change: change-12345
~~~

All values are synthetic. Do not commit production key paths/passwords if that is sensitive information requiring restriction; internal inventories must also have RBAC and retention. The SAN in the example is chosen for illustration and must match real AS registration/trust policy.

### 8.3. Reverse dependency mapping

Changing an AS server cert can affect:

~~~text
Commerce AS TLS certificate
 -> Orders RS introspection HTTP client trust
 -> Payments RS token/introspection/revocation client
 -> Partner service token endpoint client
 -> AS monitoring/checks and gateway routing
~~~

Changing an mTLS client cert can affect AS registration; changing a leaf cert bound to access tokens can affect **all tokens bound to C1**. The inventory must represent dependencies before rollout.

### 8.4. Managing by environment tier

- Dev/test: separate CA/test certs, do not share production private keys.
- Staging: close to production policy to test rotation/expiry/failure, synthetic data.
- Production: issuance/rotation with approvals, canary/observability/rollback.
- Disaster recovery: trust roots/keystores/secret stores and revocation state backed up/restored under control.

Do not use "staging accepts any certificate" as a template for production.

### 8.5. Lifecycle diagram

~~~mermaid
flowchart TD
    I[Inventory and risk profile] --> K[Generate/protect private key]
    K --> C[CSR and issuer policy]
    C --> A[Issue X.509 certificate]
    A --> V[Validate SAN chain EKU and registration]
    V --> D[Deploy key and trust changes]
    D --> O[Monitor expiry failures and usage]
    O --> R{Rotate needed?}
    R -->|Renewal / policy| N[Stage new cert/key and overlap]
    R -->|Compromise| X[Contain, revoke and rotate]
    N --> T[Test TLS, mTLS and bound tokens]
    T --> P[Cut over and retire old safely]
    P --> O
    X --> T
~~~

A certificate "not yet expired" **does not guarantee** that the private key has not been leaked, the CA has not lost trust, the SAN is correct, or the AS registration still accepts it.

## 9. Controlled certificate issuance and onboarding

### 9.1. Define identity before generating a CSR

Before issuing a certificate, answer:

1. Is the certificate for **server TLS** or **client mTLS**?
2. Is the identity a DNS SAN, URI SAN, IP SAN, or subject DN per which registration/policy?
3. Will a public CA, internal PKI, or controlled self-signed profile validate the identity?
4. Who creates/holds the private key? Is the key exportable or HSM-managed?
5. Which crypto baseline do the algorithm, key size/curve, signature, EKU/KeyUsage, and validity meet?
6. Are there tokens bound to `x5t#S256` of the leaf certificate?
7. Which RS/AS clients need to trust the issuer root/intermediate?
8. Where are issuance, renewal, and revocation approved and audited?

Do not use an arbitrary CN as a DNS name and assume the hostname verifier will accept it. Modern stacks require a valid SAN.

### 9.2. Issuance workflow

~~~text
Identity and OAuth registration approved
 -> Custodian generates/protects private key
 -> CSR contains public key and approved identity fields
 -> CA validates authorization/policy and issues certificate
 -> Verify SAN, chain, EKU, validity and algorithm
 -> Associate certificate with OAuth client registration if needed
 -> Install key/chain via secret platform
 -> Update trust anchors and peers as required
 -> Run TLS/mTLS/OAuth integration checks
 -> Record issuance and deployment evidence
~~~

A CSR must not grant a workload the right to request another service's SAN. The CA issuer/controller must enforce allowed identities, preventing an app from unauthorizedly requesting a cert for `auth.example.com` or `payments-rs`.

### 9.3. Synchronized mTLS registration

Example:

~~~text
OAuth client_id      = orders-rs
Client auth method   = tls_client_auth
Allowed URI SAN      = spiffe://corp.example/orders/prod
Allowed issuing CA   = Org Workload CA
Caller authorization = introspect Orders tokens only
~~~

A certificate from the right CA whose SAN is Payments does not become Orders just because the TLS handshake succeeds. The AS must verify registered identity and caller authorization.

### 9.4. Enrollment differs from token authorization

Issuing the right certificate for an OAuth client only guarantees one method of client authentication; the AS still has to check whether the client has permission to introspect/token/revoke per resource/scope/policy. The RS still checks the OAuth access token and business ACL.

### 9.5. Post-deployment validation

- TLS handshake matches hostname/SNI and trust chain.
- AS recognizes the correct OAuth client ID with the mTLS caller cert.
- Invalid/unregistered certificates are rejected.
- Introspection response `active:true/false` is classified properly.
- AS HTTP 401 due to caller cert is not reported as user token revoked.
- Valid certificate-bound token with C1 is accepted by the RS; using a different C2 is rejected.
- Logs/metrics do not contain PEM private keys, raw tokens, or credentials.

### 9.6. Issuance audit

~~~json
{
  "event_type": "CERTIFICATE_ISSUED",
  "certificate_ref": "certref:orders-prod-2030-07",
  "purpose": "OAUTH_MTLS_CLIENT_AUTH",
  "service": "orders-api",
  "issuer_policy": "workload-ca-v4",
  "key_custodian": "managed-secret-platform",
  "change_id": "CHG-1007",
  "result": "VALIDATED"
}
~~~

The event is illustrative and contains no private key/password. Public certificate identity/serial may still be metadata requiring restricted access if it exposes topology.

## 10. Monitoring certificate expiry and proactive renewal

### 10.1. Must measure full chains and all endpoints

Track:

- AS HTTPS server leaf on public/internal endpoints.
- RS/gateway HTTPS server leaf.
- RS/OAuth client certificates used for AS token/introspection/revoke.
- End-user/partner mTLS client certs used at the RS.
- Internal CA root/intermediate validity.
- Truststore versions of each RS, AS, gateway, and sidecar.
- OAuth client registration SAN/DN constraints.
- Still-active tokens bound to a soon-to-expire leaf C1.

Monitoring only the public load balancer certificate while ignoring internal AS certs causes silent outages.

### 10.2. Sample alert schedule

Milestones are **examples for writing a runbook**, not mandatory rules:

| Time remaining | Action |
| --- | --- |
| 60 days | Inventory, contact owner, validate dependencies |
| 30 days | Issue new cert/approve change |
| 14 days | Canary trust/registration/rollback rehearsal |
| 7 days | Escalate if not yet deployed |
| 3 days | High-priority on-call |
| 1 day | Critical alert/prevention |
| Expired | Security incident; fail closed, restore trusted cert |

For short-lived certificates (hours/days), thresholds must be based on lifetime/automation cadence; do not apply a 60-day schedule mechanically.

### 10.3. Secret updated but TLS listener still old

A Kubernetes Secret containing C2 **does not prove** the JVM/ingress is using C2. Measure separately:

~~~text
cert_inventory_not_after
cert_secret_version_deployed
tls_handshake_served_leaf_fingerprint
tls_handshake_served_not_after
tls_client_identity_selected
trust_bundle_generation_applied
last_successful_oauth_introspection
~~~

If the runtime requires restarting/recreating the SSLContext, Secret rotation alone is not enough.

### 10.4. Suggested metrics

~~~text
tls_certificate_seconds_until_expiry{service,role,region}
tls_certificate_rotation_success_total{service,role}
tls_handshake_failures_total{service,reason,peer_class}
tls_peer_identity_rejections_total{service,reason}
oauth_mtls_client_auth_failures_total{as,caller_class}
oauth_cert_bound_token_rejections_total{rs,reason}
tls_trust_bundle_generation{service,region}
~~~

These are metrics **instrumented by the deployment**, not all provided by default by Spring. Labels should be low-cardinality and not contain raw tokens/PEMs, subject PII, or per-request fingerprints.

### 10.5. Two layers of health probes

- **TLS-only:** verifies the served certificate, hostname/SNI, chain, expiry, and trust.
- **OAuth integration:** synthetic, low-privilege client/token tests fresh AS introspection and RS semantics.

A green TLS probe does not prove OAuth client registration is still right; an OAuth probe cache HIT can mask an AS TLS outage. Test a fresh backchannel when the goal is to prove the AS is still operational.

### 10.6. Clocks and escalations

Certificate validity depends on time. If a pod clock drifts, a certificate may falsely appear "not yet valid" or "expired." Fix time synchronization; do not widen acceptance to allow expired certs. The inventory must have an owner, on-call, and fallback contacts. An AS server cert outage can impact multiple RSs; an Orders mTLS cert may only affect one caller.

## 11. Rotating AS/RS HTTPS server certificates and CA trust

### 11.1. Planned leaf renewal when CA does not change

Scenario: AS `auth.example.com` leaf C1 is expiring soon, CA is still trusted:

~~~text
T-30d: Generate separate key K2 and issue C2 with approved SAN.
T-14d: Validate chain, EKU, validity and SNI in staging/canary.
T-7d : Update AS listener/ingress secret via controlled rollout.
T-6d : Check all regions serving C2 and RS introspection succeeds.
T-2d : Verify C1 no longer in use, retire under approved procedure.
T0   : C1 expires; no trusted client still needs C1.
~~~

A successful browser test does not prove other RS JVMs/truststores trust the C2 chain. Must verify from every region/runtime and check the certificate actually being served.

### 11.2. New Intermediate CA

Servers usually send the leaf and required intermediates; the root is usually in the client truststore. If C2's issuer is a new intermediate, the chain can fail even if the root CA is still trusted when the server omits the chain. Check the exact served chain; do not fix with trust-all.

### 11.3. Root/CA rollover: trust-first

~~~text
Stage A: Distribute CA_new to authorized RS/client truststores.
Stage B: Verify CA_old+CA_new anchors loaded in all regions.
Stage C: Deploy server C2 issued by CA_new to AS endpoints.
Stage D: Canary fresh introspection/token calls from each RS runtime.
Stage E: Remove CA_old only when no dependencies remain.
~~~

Deploying C2 before RS trusts CA_new causes an outage; removing CA_old too early breaks clients still using C1. **Trust overlap has an end date and limited scope**. If CA_old is compromised, do not continue trusting CA_old just to maintain availability.

### 11.4. Public CA and internal PKI

- Public AS certificates have a public trust chain; JVM truststores/chains/hostnames must still be monitored.
- Internal PKI requires distributing roots/intermediates/trust policy to services and disaster recovery.
- Leaf certificate pinning can cause C2 renewal to fail even if the CA is trusted. If pinning is a security requirement, backup pins and rollover must be prepared in advance; do not disable hostname verification to bypass the error.

### 11.5. Roll back HTTPS cert only when C1 is trustworthy

Rollback is possible when C1 is not expired, revoked, or compromised; clients still trust C1 and the change is approved. If C1's private key is leaked or the CA is compromised, **do not roll back C1**. Recover with a new certificate/key and contain the incident.

### 11.6. Renewal does not automatically revoke tokens

Changing the AS HTTPS cert does not necessarily change token state. If the RS cannot establish TLS to the AS due to a failed rotation, the token state is **verification unavailable**, do not default to `active:false` and do not fail-open.

## 12. Rotating mTLS client certificates used with the AS

### 12.1. Dependencies to synchronize

If `orders-rs` uses C1 to authenticate when calling AS introspection:

~~~text
Orders workload K1/C1
  -> AS mTLS client authentication registration
  -> AS endpoint trust and caller authorization policy
  -> Spring HTTP client SSLContext and connection pool
  -> Orders pods, regions and secret reload
~~~

Must coordinate PKI, AS client registration, service owners, and SRE.

### 12.2. Planned overlap C1→C2

1. Generate key K2 and issue C2 per registered client identity constraints.
2. Verify the AS accepts C2; if supported, allow controlled dual-cert overlap.
3. Canary an Orders instance using C2 to establish a **fresh mTLS handshake** to the AS.
4. Verify the AS authenticates the OAuth caller properly and allows introspecting the right resource.
5. Roll out C2 by region/pod, reloading SSLContext/connection pool properly for the runtime.
6. Monitor the client certificate actually selected, TLS handshakes, and AS caller auth.
7. Once all pods use C2, remove C1 within the approved retirement window.
8. Revoke/retire the C1 key per PKI policy, recording audit and owner approval.

**Not every AS supports two simultaneous certificates for a single client registration.** When not supported, blue-green client registrations, parallel identities, or approved downtime are required. Do not assume zero-downtime rotation.

### 12.3. TLS pool may still use C1

Changing a Kubernetes Secret/PKCS#12 file does not force active TLS sessions to switch certificates. You need to:

- Verify HTTP client hot-reload capability.
- Gracefully close/recreate connections during cutover.
- Do not kill requests currently mutating a payment without idempotency.
- Track C1 usage from AS TLS/caller audit.
- Test canary after rotation, not just Kubernetes rollout ready.

### 12.4. AS 401 due to caller certificate is not user token revoked

If the AS rejects Orders' cert, on a cache miss the RS must fail closed. Classify as `AS_MTLS_CLIENT_AUTH_FAILED` or `TLS_HANDSHAKE_FAILURE`, alert the right cert owner, and do not turn the error into a user `invalid_token` or a refresh/login storm.

### 12.5. Emergency private-key compromise

If K1 is exposed, a long planned overlap is dangerous:

~~~text
Contain access to compromised K1.
Block/revoke C1 client registration or trust per policy.
Deploy K2/C2 through approved emergency recovery.
Fail closed dependent operations until mTLS trust restored.
Investigate caller impersonation and impacted grants.
Revoke related tokens/refresh credentials when threat model requires.
~~~

Do not enable Basic auth fallback by default or trust-all to recover from an mTLS incident. Do not roll back to the compromised key K1.

## 13. Rotating certificates bound to access tokens: transitioning both certificate and token

### 13.1. Active C1/T1 pair

~~~text
T1 is bound to x5t#S256 = thumbprint(C1).
Client presents C1 via mTLS to Payments RS.
Payments introspects T1 and checks cnf(C1).
~~~

If the client switches to C2 but still sends T1, `cnf(T1)` is still C1. The RS must reject it, even if T1 is `active:true`. C2 using the same private/public key as C1 but reissued by the CA can still have different DER bytes, so x5t#S256 differs.

### 13.2. Planned dual-pair migration

~~~text
1. AS registration and issuance policy supports certificate C2.
2. Client provisions K2/C2; temporarily retains trusted C1/T1.
3. Client obtains NEW opaque access token T2 bound to C2.
4. AS introspection of T2 has cnf.x5t#S256 = thumbprint(C2).
5. Client tests the pair (C2,T2) at Payments RS.
6. Canary traffic switches paired credential/token C1/T1 -> C2/T2.
7. Verify all RS enforce sender binding with correct AS metadata.
8. Revoke T1 and retire C1 according to approved overlap policy.
~~~

You must transition the **matching token–certificate pair**. Do not allow C2 to be used in place of C1 for T1 by modifying local `cnf` at the RS or skipping the proof check.

### 13.3. Track four validity milestones

- `t_exp_T1`: token T1 expires.
- `t_exp_C1`: certificate C1 expires.
- `t_cutover`: all clients have switched to C2/T2.
- `t_revoke_T1`: AS determines T1 is inactive and RS has received the information via cache/invalidation.

Planned overlap is only appropriate when K1 is not compromised, the cert/token are still valid, and policy accepts it. Do not extend T1 via stale positive cache past `exp`.

### 13.4. On compromise, handle the token as well

If K1 is exposed and the attacker also obtained T1, sender-binding is no longer a barrier. Security plan:

1. Contain the compromised K1 identity.
2. Disable C1 at trust/registration per policy.
3. Revoke T1 and affected tokens/grants, if risk assessment requires.
4. Invalidate RS positive caches, measure propagation and coverage.
5. Issue C2/T2 in a trusted recovery flow.
6. Monitor abuse/caller cert mismatch events without logging tokens/keys.
7. Do not use a stale principal to fail-open when the AS is unavailable.

### 13.5. Migration options and limitations

| Option | When suitable | Trade-off |
| --- | --- | --- |
| C1/T1 and C2/T2 overlap | Planned rotation without compromise | Temporary duplicate trusted credentials |
| Blue-green client registration | AS does not allow multiple certificates | Multiple IDs, scope/audience migration |
| Immediate C2/T2 cutover | Compromise/high risk | Availability impact, requires containment |
| Short token TTL, proactive reissue | Automated certificate churn | Increased AS issuance load |
| Accept C2 for T1 outside AS contract | **Not suitable** | Breaks sender-binding |

### 13.6. Distinguishing HTTPS cert, bound token, JWT, and DPoP

- **AS HTTPS server certificate rollover**: protects transport; does not automatically change token state/claims.
- **mTLS-bound opaque token rollover**: new leaf cert requires an access token with matching `cnf.x5t#S256`.
- **DPoP key rollover**: token `cnf.jkt` uses JWK thumbprint, not certificate DER hash.
- **JWT signing key/JWKS rollover**: `kid`/signature verification, different from opaque remote introspection.

Do not take a JWKS runbook and assume you have handled OAuth mTLS certificate rotation.

## 14. Certificate revocation (PKI) differs from OAuth token revocation

### 14.1. Two mechanisms answer two different questions

- **PKI certificate revocation**: the CA or trust policy indicates an X.509 certificate is no longer trustworthy (e.g., private key compromised, identity decommissioned). Channels include CRL, OCSP, truststore updates, or policy-specific deny lists.
- **OAuth token revocation**: the AS changes token/grant state per RFC 7009; RS calling RFC 7662 introspection can see `active:false`, or use reliable signals/cache invalidation.

A revoked certificate **does not automatically prove the opaque token in the AS is `active:false`**. Conversely, the AS revoking a token **does not necessarily revoke the X.509 certificate** shared across multiple tokens/workloads.

### 14.2. Comparison table

| Question | PKI/trust layer | OAuth token layer |
| --- | --- | --- |
| Who is the source of truth? | CA, enrollment/registration, and verifier trust policy | AS authoritative token/grant state |
| Subject | X.509 certificate/key identity | Access/refresh token, grant |
| Identifier | Serial+issuer, cert fingerprint, SAN | TokenRef/grantRef, issuer, client/sub |
| State | Validity, trust chain, revoked/denied | active/inactive, scope/aud/exp |
| API/verification | TLS validation, CRL/OCSP/trust policy | RFC 7009 revoke, RFC 7662 introspection |
| Cache/propagation | OCSP/CRL TTL, truststore rollout | AS replica state, positive introspection cache |
| Incident | Peer identity untrusted | Token cannot be used/access |
| What must be done after compromise? | Invalidate cert identity/key | Revoke affected tokens when policy requires |

### 14.3. CRL and OCSP are not always checked by default

TLS clients may verify certificate validity/chain **without** querying online OCSP/CRL in every environment, due to libraries, truststores, and policies. Need to determine:

- Does the verifier support and have revocation checking enabled?
- Are CRL Distribution Points/AIA reachable from the workload?
- What are OCSP responder availability, caching, and `nextUpdate`/stapling profile?
- Is the reaction on responder timeout fail-open or fail-closed per risk?
- If a root CA or intermediate is compromised, how is distribution/trust removal managed?
- Does monitoring prove revoked certs are rejected at the **TLS enforcement point**?

Do not assume "CA marked revoked" means every RS/Gateway knows immediately.

### 14.4. Certificate compromise response

When C1's private key is exposed:

~~~text
1. Contain access to C1 private key.
2. Revoke/deny cert identity via PKI/AS registration/trust policy.
3. Activate clean K2/C2 identity with verified enrollment.
4. Identify token grants bound to C1.
5. Revoke affected OAuth tokens/grants where policy requires.
6. Invalidate RS token decision caches and verify propagation.
7. Audit caller and sender-binding misuse, including stale requests.
8. Restore services only with valid trust/authorization evidence.
~~~

**If you only revoke the certificate while token T1 remains active in the AS**, a misconfigured RS that fails to enforce binding or still trusts stale identity could let T1 be used. Defense in depth requires both PKI and OAuth controls when compromise affects both.

### 14.5. Cases where all tokens should not be revoked

Normally replacing the AS server HTTPS leaf cert does not mean all access tokens need to be revoked. Orders' mTLS caller certificate for introspecting the AS also does not automatically mean end-user tokens at Orders are revoked. Only revoke tokens/grants when risk/security policy actually relates to credential compromise or grant state.

### 14.6. Certificate expiry vs token `exp`

- `notAfter(C1)` limits the time the certificate should be trusted per PKI policy.
- `exp(T1)` limits token validity and introspection cache lifetime per OAuth.
- For certificate-bound tokens, a request must satisfy both certificate validity/binding **and** token metadata; do not use "token still valid" to skip the certificate check.
- Time skew can affect both; fix time sync rather than extending acceptance for expired certs/tokens.

## 15. Automating certificate lifecycle: from issuance to live reload

### 15.1. Automation pipeline needs multiple steps

~~~text
Inventory and owner
  -> policy-approved identity enrollment
  -> private key generation in trusted environment
  -> certificate issuance and chain validation
  -> secret/versioned artifact storage
  -> test trust bundle + OAuth registration
  -> staged deployment and live reload
  -> fresh TLS/mTLS handshake probes
  -> integration introspection and bound-token probes
  -> monitoring + rollback decision
  -> retire previous identity/key under policy
~~~

Automation that only calls the CA to issue a cert without updating OAuth registration or reloading the Java SSLContext **is not yet a complete rotation**.

### 15.2. Kubernetes cert-manager example

~~~yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: commerce-as-tls
  namespace: identity
spec:
  secretName: commerce-as-tls-secret
  issuerRef:
    name: org-internal-issuer
    kind: ClusterIssuer
  dnsNames:
    - auth.internal.example
  privateKey:
    rotationPolicy: Always
~~~

This is an illustrative manifest; do not run it without verifying the issuer controller, CA policies, permissions, cert-manager version, and secret location. This profile represents a **server TLS cert**; an mTLS client cert requires different certificate usages/SAN registration. Do not copy secrets containing private keys across namespaces for reuse.

### 15.3. Limitations with Kubernetes Secrets

A Kubernetes Secret is usually an object containing base64-encoded data; **base64 is not encryption**. Least-privilege RBAC, encryption-at-rest, secret manager integration, and access auditing are needed. Mount key files only for legitimate workloads; do not leave them readable by debug/sidecar containers by default.

### 15.4. cert-manager, Vault, SPIFFE/SPIRE, ACME

Different tools have different roles:

| Tool/type | Suitable for | What still must be verified |
| --- | --- | --- |
| ACME/public CA automation | Public HTTPS leaf lifecycle | Hostname/SAN/chain/production rollout |
| Internal CA/Vault PKI | Internal workload cert issuance | Enrollment identity, policies/rotation |
| cert-manager | Kubernetes certificate resources/secrets | Pod reload, AS OAuth client registration |
| SPIFFE/SPIRE | Short-lived workload X.509-SVID identity | Service auth rules, audience and token binding |
| Service mesh certificate rotation | Pod-to-pod workload mTLS | Original client→RS certificate identity |
| HSM/KMS/PKCS#11 | Key custody/signing operations | Runtime TLS client provider support |

Do not automatically assume a SPIFFE workload cert is always the OAuth end-client's cert. Mesh mTLS establishes **workload identity between workloads**, and does not automatically guarantee OAuth `cnf` binding of an incoming user request.

### 15.5. Reloading TLS and connection pools

A proper rotation must prove:

- The certificate/chain is deployed.
- The process creates a new SSLContext or the TLS listener reloads (if supported).
- HTTP client connection pools create handshakes using C2.
- Previous C1 usage drops to 0 per inventory.
- The trust CA bundle is loaded into the JVM/sidecar.
- AS client registration recognizes the right caller.
- Fresh token request/introspection and protected-resource bound-token tests succeed.

**File changed ≠ runtime reloaded ≠ OAuth integration healthy.**

### 15.6. Short-lived certificates and automation failure

If cert lifetime is only a few hours, frequent automatic renewal reduces key exposure time but makes **availability depend on the renewal controller**. You must monitor controller/CA uptime, failed renewals, clock skew, quotas, API limits, secret reload, and fallbacks before cert expiry.

### 15.7. Bounded automatic rollback

Auto rollback due to health check failure is only safe when C1 is still trustworthy. If C1 is compromised/revoked, rollback is forbidden. Health gates should distinguish:

- AS TLS outage due to a deployment bug.
- AS mTLS caller registration mismatch.
- Bound-token mismatch after client rotation.
- CA compromise/PKI trust incident.

Each type has different rollback/recovery. "Roll everything back to yesterday" is not always safe when a credential is exposed.

### 15.8. Certificate issuance/quota storms

A rolling restart of 10,000 pods simultaneously requesting certs can overload the CA. Use jitter, bounded retries, per-identity issuance limits, readiness gating, and phased rollout. Do not create `trustAll` to bypass an issuance outage; protected operations can be paused/failed closed for missing certs.

## 16. Spring Boot and Java: configuring TLS/mTLS on the right HTTP client

### 16.1. Opaque Resource Server config does not automatically configure mTLS

A Spring Boot Servlet Resource Server might configure:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://mtls.auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

This is a **bearer/Basic introspection config sample**: using `client-id/client-secret` does not mean the HTTP client is presenting an mTLS certificate. For an AS requiring `tls_client_auth`, separate HTTP client/protocol integration supported by your Spring Security version is required; do not default to Basic secrets if the AS has not registered Basic.

### 16.2. What do SSL bundles do?

Example Spring Boot SSL bundle (properties support/version must be verified in the project):

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        as-mtls:
          key:
            alias: orders-client
          keystore:
            location: file:/var/run/secrets/orders-client.p12
            password: ${ORDERS_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/var/run/secrets/orders-as-trust.p12
            password: ${ORDERS_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

This is a **bundle definition**, not proof that opaque introspection auto-configuration has selected the `as-mtls` bundle. You must wire the bundle to the **actual HTTP client used by `OpaqueTokenIntrospector`** and verify the TLS handshake. Passwords must come from the environment/secret manager; do not commit YAML containing real secrets.

### 16.3. Java SSLContext from PKCS#12 identity and truststore

Standalone SSLContext creation example (Java 17+):

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class ClientTlsContextFactory {

    public static SSLContext fromPkcs12(
            Path identityPath,
            char[] identityStorePassword,
            char[] privateKeyPassword,
            Path trustPath,
            char[] trustStorePassword) throws Exception {

        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(identityPath)) {
            identity.load(input, identityStorePassword);
        }
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, privateKeyPassword);

        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(trustPath)) {
            trust.load(input, trustStorePassword);
        }
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(),
                     tmf.getTrustManagers(),
                     new SecureRandom());
        return context;
    }
}
~~~

**Limitations:** This snippet creates an `SSLContext`, not yet a Spring HTTP client. You must configure the TLS client to use the context with **hostname verification/SNI still enabled**. The truststore should only contain approved anchors. Input passwords are provided by the secret system; the caller should clear sensitive `char[]` arrays after use if lifecycle permits. HSM/PKCS#11 differs in API/provider. Do not put PKCS#12 files/passwords into the repo.

### 16.4. Attaching the context to an HTTP client

An illustrative JDK HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
    .sslContext(mtlsSslContext)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

This client must be linked with the Spring `RestOperations`/`RestClient`/`WebClient` that the **real remote introspector** uses, matching the Spring version. If you only create an `HttpClient` bean while the introspector keeps using the default RestTemplate, mTLS **is not applied**.

The HTTP request must also follow RFC 7662: `POST application/x-www-form-urlencoded`, `token` parameter, the registered AS caller authentication method, and proper JSON parsing of `active`. Do not send OAuth credentials via URL/query string.

### 16.5. Setting timeouts and retry budgets

A client must have:

- Connect timeout, TLS handshake/response deadline.
- Bounded overall introspection budget.
- Do not retry certificate mismatch/untrusted CA/expired cert by skipping validation.
- Bounded AS 429/5xx retries with jitter when policy allows.
- Certificate expiration alerts **before** an outage.
- An OPEN circuit breaker must not create a new principal on a cache miss.

Timeout numbers need to be measured against AS p95/p99/network RTT per SLO; do not copy a magic number as a global rule.

### 16.6. Client certificate selection

A PKCS#12 keystore can contain multiple aliases. Do not assume the HTTP client chooses `orders-client` if the KeyManager configuration does not bind the alias. Check AS logs/handshake presented leaf fingerprint during canary, especially while K1/C1 and K2/C2 overlap.

### 16.7. Spring OpaqueTokenIntrospector does not implicitly have HTTP request context

The interface is typically:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

It only receives the raw token and **does not automatically receive the client certificate of the incoming protected-resource TLS request**. Therefore, checking `cnf.x5t#S256` against the request certificate must live in a **request-aware security component** or a trusted gateway enforcer with access to the verified peer TLS identity. Do not alter the interface to `introspect(String token, String xClientCertHeader)` and then trust the client header.

### 16.8. Helper to verify confirmation thumbprint

Suppose a component receives the verified TLS peer leaf certificate from the servlet container:

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.Map;

public final class CertificateBindingPolicy {
    private CertificateBindingPolicy() {}

    public static boolean matches(
            X509Certificate verifiedPeerLeaf,
            Map<String, Object> introspectionCnf)
            throws Exception {

        if (verifiedPeerLeaf == null || introspectionCnf == null) {
            return false;
        }
        Object expectedValue = introspectionCnf.get("x5t#S256");
        if (!(expectedValue instanceof String expectedBase64Url)) {
            return false;
        }

        byte[] expected;
        try {
            expected = Base64.getUrlDecoder().decode(expectedBase64Url);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (expected.length != 32) {
            return false; // SHA-256 digest must be 32 bytes.
        }
        byte[] actual = MessageDigest.getInstance("SHA-256")
            .digest(verifiedPeerLeaf.getEncoded());

        return MessageDigest.isEqual(expected, actual);
    }
}
~~~

**Prerequisites:** `verifiedPeerLeaf` is actually the leaf certificate confirmed by peer TLS validation/ownership in the incoming client→RS request. The function does not check chain/EKU/hostname/registered client, nor does it introspect the token; those checks must be enforced at trusted TLS/OAuth boundaries. `MessageDigest.isEqual` supports byte comparison without using `String.equals` for secret-sensitive decisions. A `false` result must deny the sender-bound token.

### 16.9. Obtaining the certificate via the Servlet container

Some Jakarta Servlet containers provide the verified TLS peer certificate chain via a request attribute such as `jakarta.servlet.request.X509Certificate`. You must verify container/version/config, trust manager, and whether TLS is direct, rather than using the attribute blindly when requests traverse an untrusted proxy. If a gateway terminates TLS, a trusted delegated certificate assertion or enforcement at the gateway as in section 6 is needed.

### 16.10. Test classes must prove both positive and negative paths

~~~text
Valid T1 bound to C1 + actual mTLS C1 -> allowed if scope/ACL pass.
T1 bound C1 + mTLS C2 -> denied.
T1 bound C1 + no peer certificate -> denied.
T1 active + missing cnf when bound profile requires -> denied.
T1 inactive + valid C1 -> denied.
T1 expired + valid C1 -> denied.
T1 wrong audience + valid C1 -> denied.
T1 cache HIT + missing mTLS proof -> denied.
AS caller mTLS C_rs rejected -> verification unavailable.
~~~

Do not test only with `@WithMockUser` or a pre-populated mock principal and claim mTLS handshake is tested; an HTTPS/mTLS integration test at the actual gateway/container/HTTP client boundary is required.

## 17. Protecting private keys, certificate material, and trust policy

### 17.1. Threat model of certificate operations

- mTLS private key copied from Kubernetes Secret, mount, container image, or logs.
- An OAuth client uses a cert not belonging to its registration identity.
- CA issues an unauthorized SAN due to an enrollment policy flaw.
- A fake AS certificate is trusted because the RS is configured with trust-all.
- Gateway forwards a client-forged `X-Client-Cert`.
- Certificate rotation leaves tokens bound to C1 while the client presents C2.
- Truststore drift causes Region A to trust CA_new while Region B still uses CA_old.
- On-call disables hostname verification to "restore" introspection.
- Debug command exports private key into a ticket/CI logs.
- Expiry alert only checks the file while runtime still serves the old cert.

### 17.2. Private key custody

1. Generate keys in a trusted environment; non-exportable/HSM if risk requires.
2. Least-privilege workload access, no shared accounts/keys across services.
3. Do not put into Git, artifacts, container images, chat, email, or CI output.
4. Secret store encryption, access audit, rotation, restricted mounts.
5. Backup/recovery only when policy permits and with equivalent protection.
6. Secure decommission/zeroization where feasible when no longer used.
7. Do not allow every sidecar/dev operator to read secret volumes by default.
8. Separate keys by AS/RS/service/env/region/issuer risk profile.

### 17.3. Certificates have public keys, yet metadata remains sensitive

A public X.509 certificate is not a private key, but SAN/subject/serial/topology can expose internal information. Restrict inventory queries and forensic exports; do not use full subject DN/per-request fingerprints as metric labels.

### 17.4. Certificate Transparency and internal PKI

Certificate Transparency for public TLS certificates can help detect anomalous issuance in the CA/browser ecosystem. Internal PKI/workload certs do not necessarily fall under that scope; rely on dedicated enrollment/CA audits.

### 17.5. Role-based RBAC

| Role | Appropriate permissions | Should not have |
| --- | --- | --- |
| PKI issuer operator | Issue/revoke approved identities | Raw OAuth tokens |
| Workload runtime | Use scoped private key | Export keys of other workloads |
| AS client registration admin | Configure client subject/SAN auth policy | Wildcard introspection grants |
| SRE | Monitoring, rollout, sanitized audit | Read private keys by default |
| Security incident responder | Restricted key/cert/operation references | Disable TLS validation |
| Developer | Synthetic certs/test CA | Production PKCS#12 secrets |
| Auditor | Approved read-only issuance evidence | Actual private key material |

### 17.6. Sample key compromise event

~~~json
{
  "event_type": "CERTIFICATE_PRIVATE_KEY_SUSPECTED_COMPROMISED",
  "certificate_ref": "certref:orders-rs-caller",
  "affected_service": "orders-api",
  "incident_ref": "INC-123",
  "containment_state": "OLD_REGISTRATION_DISABLED",
  "new_generation": "K2-C2",
  "related_oauth_action": "ASSESS_BOUND_TOKENS_AND_GRANTS",
  "evidence_ref": "restricted-audit-record"
}
~~~

The event is illustrative data. A "revoked" log does not prove TLS/RS has stopped accepting the old cert; actual enforcement must be verified.

## 18. Classifying TLS/mTLS and OAuth errors

### 18.1. Three states of token verification

~~~text
VERIFIED_ACTIVE           = trustworthy active token evidence.
VERIFIED_INACTIVE         = AS returned active=false for caller/context.
VERIFICATION_UNAVAILABLE  = RS cannot obtain reliable token decision.
~~~

TLS trust, hostname, or caller-cert errors when introspecting the AS put the token into the **verification unavailable** state, not revoked. An incoming client certificate mismatch with a bound token is a **sender proof failure**, and does not automatically make the AS token inactive.

### 18.2. Error matrix

| Symptom | Possible root | Security outcome | Action |
| --- | --- | --- | --- |
| Java PKIX path building failed | CA/intermediate missing | Fail introspection | Fix chain/truststore |
| TLS leaf certificate expired | `notAfter` reached | Fail handshake | Trusted cert renewal |
| TLS cert not yet valid | clock skew/issuance | Fail handshake | Fix clock/cert |
| TLS hostname mismatch | SAN does not match AS URL | Fail handshake | Correct URI/cert/SNI |
| mTLS client cert rejected | AS registration/EKU/trust | Fail caller authentication | Check subject/SAN/CA |
| AS HTTP 401 invalid_client | RS caller secret/cert wrong | Token status unknown | Repair client identity |
| AS HTTP 403 caller forbidden | Insufficient introspection authority | No trusted token result | Repair AS caller grants |
| AS HTTP 429/5xx/timeout | Rate/availability fault | Status unknown | Bounded retry/fail closed |
| AS HTTP 200 active=false | Negative token decision | Reject token | Do not infer exact revoke reason |
| AS HTTP 200 active=true wrong aud | Wrong resource target | Reject token for RS | Fix token issuance |
| Valid token missing write scope | Insufficient authority | 403 according to API contract | Correct grant |
| `cnf.x5t#S256` mismatch | Client cert C2 vs bound C1 | Reject request | Recover matched cert/token pair |
| No client cert on bound-token request | Proof missing | Reject | Enforce mTLS |
| `X-Client-Cert` spoof | Untrusted header | Reject | Fix gateway enforcement |
| TLS OK but AS returns HTML 200 | Wrong endpoint/proxy | Protocol error | Fix AS route |
| Token active but tenant ACL fails | Business authorization | Deny | Fix ACL, not certificate |

### 18.3. Upstream AS HTTP status must not be blindly forwarded to the user API

An HTTP 401 due to a wrong RS mTLS caller **does not mean** the user access token is invalid. The API can return 503 dependency unavailable per contract and custom Spring Security error mapping. Frameworks can map exceptions differently; test the actual filter chain, entry point, and failure handler.

### 18.4. Do not downgrade on certificate error

Wrong:

~~~java
if (tlsException) {
    return previousUserPrincipal; // fail-open: unsafe
}
~~~

Other mistakes: `trustAll`, always-true hostname verifier, mTLS→Basic fallback outside registration, skipping `cnf`, using cached principals past `exp`. The right approach is to restore trustworthy cert/CA/registration and fail closed when there is no verified token decision still within hard TTL per policy.

### 18.5. Valid mTLS does not make an invalid token valid

A valid certificate does not compensate for an expired, inactive, wrong-audience, or missing-scope token. An active token does not compensate for a revoked/mismatched TLS client cert. Test both directions.

## 19. Observability and audit for certificate lifecycle

### 19.1. Certificate operations dashboard

Should display:

- Inventory count by role/environment/owner/region.
- Served/presented certificate generation at AS, RS, gateway, mTLS callers.
- Minimum `seconds_until_expiry` of critical certs.
- Issuance/renewal failures, pending changes, and key custody alerts.
- TLS handshake failures by normalized error class.
- AS mTLS caller-auth rejection rate by service registration.
- Certificate-bound token mismatch/missing proof by RS.
- Trust bundle version drift and applied generations across pods.
- Introspection active/inactive/unavailable distinguishing TLS errors.
- Positive cache hard TTL, AS availability, and token revocation SLO.
- Fresh TLS + OAuth synthetic probe health.

### 19.2. Audit event taxonomy

| Event | Source | Meaning |
| --- | --- | --- |
| `CERTIFICATE_ENROLLED` | PKI | CSR/identity approved |
| `CERTIFICATE_ISSUED` | CA | Cert issued per policy |
| `CERTIFICATE_DEPLOYED` | Secret platform | New artifact stored |
| `CERTIFICATE_RUNTIME_LOADED` | Service/gateway | Process loaded new generation |
| `CA_TRUST_ANCHOR_ADDED` | Trust deployment | New CA trust applied |
| `OAUTH_MTLS_REGISTRATION_UPDATED` | AS registry | Approved SAN/client policy changed |
| `MTLS_HANDSHAKE_REJECTED` | AS/RS TLS boundary | Peer certificate failure |
| `CERT_BOUND_TOKEN_MISMATCH` | RS | cnf and peer cert mismatch |
| `CERT_ROTATION_CANARY_PASSED` | Test/SRE | Verified new path succeeded |
| `CERT_ROTATION_ROLLED_BACK` | Operator | Approved safe rollback |
| `CERTIFICATE_REVOKED` | PKI | PKI certificate status change |
| `OAUTH_TOKEN_REVOKED` | AS | Separate token state change |
| `EXPIRED_CERTIFICATE_IN_USE` | Monitor | Production still presents expired cert |

A `CERTIFICATE_DEPLOYED` does not prove SSLContext loaded; `CERTIFICATE_REVOKED` does not prove the OAuth token is inactive; `CERT_BOUND_TOKEN_MISMATCH` does not automatically conclude an attacker stole the token.

### 19.3. Audit envelope

~~~json
{
  "event_type": "CERTIFICATE_RUNTIME_LOADED",
  "event_id": "evt-cert-104",
  "service": "orders-api",
  "environment": "production",
  "region": "region-a",
  "certificate_ref": "certref:orders-rs-C2",
  "generation": "C2",
  "purpose": "OAUTH_MTLS_AS_CALLER",
  "trust_bundle_generation": "ca-bundle-v7",
  "change_id": "CHG-106",
  "observed_at": "2030-04-01T10:10:00Z",
  "result": "LOADED"
}
~~~

IDs/times are synthetic. Do not record private keys, keystore passwords, raw Bearer tokens, or complete introspection responses. CertificateRef/subject can be topology-sensitive and require RBAC.

### 19.4. Correlation example for diagnosis

~~~text
07:00 AS deploys C2 issued by CA_new.
07:03 Orders Region A introspection healthy.
07:04 Orders Region B introspection TLS PKIX failure.
07:05 Region B trust bundle still ca-bundle-v6.
07:06 Alert: CA_TRUST_DRIFT and INTROSPECTION_UNAVAILABLE.
~~~

Do not lump this error into "token revoked"; metrics per region, trust bundle version, and AS caller registration are needed.

### 19.5. Log/trace redaction

Do not log:

~~~text
Authorization: Bearer <raw token>
Authorization: Basic <RS credentials>
PKCS12 password / private key
DPoP proof payload
Full introspection response with PII
~~~

Public certificate fingerprint/SAN is not a private key but may be restricted topology data. Do not use per-request fingerprint/serial or full subject DN as Prometheus metric labels; cardinality spikes and exposes identity.

### 19.6. Proving the actual cert is served/presented

Probe actual endpoint DNS/SNI, region/backend, and actual HTTP client truststore. For mTLS caller certs, AS-side handshake/caller audit or controlled integration probes must confirm certificate C2 is presented. Checking only Secret file paths or pod readiness is not enough.

### 19.7. SLO for both availability and security

Example conditions set by the organization:

- No critical certificate expires while being served.
- Cert renew/rotate completes before expiry and lead time meets rollout needs.
- Eligible RSs trust CA_new before AS switches chain.
- Token binding check is not silently downgraded.
- No untrusted certificate accepted; AS outage fails closed.
- Key compromise containment/token revocation has verification per incident severity.
- Recovery time is measured until **OAuth integration verified**, not just certificate file deployed.

### 19.8. Audit-of-audit

Changes to CA trust, AS registration, and key rotation should have a verified actor, approval, change/ticket ID, affected services, pre/post validation, and rollback decision. The audit store must be tamper-evident/access-controlled per policy; do not turn it into a place to store credentials for debugging.

## 20. Multi-tenant, multi-RS, and multi-region considerations

### 20.1. One AS for multiple Resource Servers

~~~text
Commerce AS:
  orders-rs caller C_orders -> introspect Orders tokens
  payments-rs caller C_pay  -> introspect Payments tokens
  reports-rs caller C_rep   -> introspect Reports tokens
~~~

Use separate OAuth client registrations and mTLS identities when possible. If C_orders is exposed, an attacker must not be able to use it to introspect Payments tokens if AS caller authorization separates resources/audiences properly.

### 20.2. Shared CA does not create shared permission

An internal CA may issue certs for Orders and Payments. Chaining to the same CA does not turn an Orders identity into Payments. The AS must verify subject/SAN/client registration and caller privileges, not choose "CA trusted => global introspection."

### 20.3. Multi-tenant routing

A SaaS RS with multiple trusted AS issuers may need per-issuer HTTPS endpoints, CA trust bundles, mTLS caller registrations, and expected audiences. Do not pick an AS endpoint/cert alias based on an opaque string prefix or an untrusted `X-Tenant-ID` header. Use trusted routing/issuer policy.

### 20.4. Drift example

~~~text
AS Region A serves C2 issued by CA_new.
AS Region B still serves C1 issued by CA_old.
Orders Region A trusts CA_old and CA_new.
Orders Region B trusts only CA_old.
~~~

The result is intermittent request failures depending on routing; often misdiagnosed as "flaky AS." Probe from each region and compare served cert/trust generation.

### 20.5. Disaster recovery trust bootstrap

Old backups may contain expired/revoked C1 or lack CA_new. Recovery readiness must reconcile secret versions, AS registrations, new trust anchors, token revocation state, and RS caches. Do not automatically use trust-all to bring pods up healthy.

### 20.6. Service mesh differs from original caller

mTLS between the gateway and Payments pod proves `gateway-workload` identity, not partner cert C1 to which `cnf.x5t#S256` binds. The RS/gateway must have an explicit trusted enforcement contract and not replace C1 with mesh sidecar cert G1.

### 20.7. Cross-tenant audit privacy

SAN, tokenRef, and AS OAuth client registration can contain tenant identity. Tenant B must not read A's inventory/forensic sessions. Aggregate metrics by service/region/risk; restrict forensics by case/tenant authorization.

### 20.8. Assessing all 6 layers on compromise

1. PKI CA/certificate trust/deny state.
2. AS token/grant revocation state.
3. AS read-replica/caller-specific introspection freshness.
4. RS cached positive TTL/invalidation/replay protection.
5. Incoming mTLS verified peer certificate and cnf comparison.
6. Business in-flight request/transaction timing.

A green metric at the PKI layer does not prove token/grant, cache, and business enforcement are safe.

## 21. Case study: certificate management at Commerce AS, Orders, and Payments

### 21.1. Synthetic context

~~~text
Commerce Authorization Server:
  issuer: https://auth.example.com
  introspection endpoint: https://mtls.auth.example.com/oauth2/introspect
  server certificate: AS-C1 issued by CA_old
  client auth method for Orders: tls_client_auth
  token store: opaque access tokens, revocation state

Orders Resource Server:
  client ID for AS introspection: orders-rs
  caller certificate: ORD-C1, SAN=orders-rs
  expected aud: https://api.example.com/orders
  TLS trust bundle: CA_old + CA_new during rollover

Payments Resource Server:
  expected aud: https://api.example.com/payments
  accepts partner mTLS requests at controlled TLS edge
  validates certificate-bound tokens via cnf.x5t#S256
  partner certificate: PARTNER-C1, planned PARTNER-C2
~~~

All service names, certificates, times, and tokens in the case study are **synthetic**.

### A. AS leaf HTTPS certificate expires

AS-C1 expires; Orders connects for introspection and is rejected by TLS validation. The user token may still be active in the AS, but the RS cannot verify it; cache misses **fail closed**, alert `TLS_PEER_CERT_EXPIRED`. Do not report the user token as revoked or accept unconditionally.

### B. AS renews C2 but Region B lacks the new CA

Region A already trusts CA_new; Region B still only has CA_old. AS Region B deploys C2 before the trust rollout, leading to TLS errors on only some requests. Fix via trust-first migration and verify live CA bundle generation; do not use `trustAll`.

### C. Orders RS mTLS caller certificate expires

The AS HTTPS server certificate is still good; however, ORD-C1 used to authenticate Orders at the AS has expired. Orders token introspection encounters a TLS handshake or AS caller authentication failure, which does not mean user tokens are invalid. SRE rotates ORD-C2, checks AS registration, and canaries fresh introspection.

### D. ORD-C2 has a SAN different from registration

The CA issues a validly signed cert, but the SAN is `orders-staging` instead of `orders-prod`. AS `tls_client_auth` must reject it even though the chain is trusted. Registration may only be modified according to approved identity, not widened to a SAN wildcard for a quick fix.

### E. Wrong AS mTLS endpoint alias hostname selected

Orders replaces `https://mtls.auth.example.com` with `https://auth.example.com`, yet the AS profile requires the mTLS alias. Either the client certificate is not requested or SAN/SNI mismatches. Fix per AS metadata; do not disable hostname checking.

### F. Partner sends bound token T1 with certificate PARTNER-C1

AS introspection of T1 returns `active:true`, `aud=Payments`, `scope=payments.read`, and `cnf.x5t#S256=thumbprint(PARTNER-C1)`. Payments edge verifies C1; RS verifies binding/time/scope/ACL and may allow. Test both token and certificate.

### G. Partner rotates to C2 while still using T1

PARTNER-C2 is PKI-valid, but T1 is still bound to C1; Payments rejects the certificate mismatch even though T1 is `active:true`. The client needs to obtain token T2 bound to C2, rather than asking the RS to let T1 through by dropping the `cnf` check.

### H. C2 keeps the same private key yet the fingerprint still differs

The CA reissues a new certificate with new validity/serial while the public key is unchanged. The DER certificate changes, so `x5t#S256` also changes. If the client assumes the same key is enough, requests fail binding. Test the leaf DER thumbprint, not the SPKI hash.

### I. Positive cache HIT but request does not present an mTLS certificate

Payments has cached T1 `active:true`. A new request uses T1 without presenting C1; the token must still be rejected. Cached verified token state does not replace per-request sender proof.

### J. Gateway receives attacker-supplied `X-Client-Cert`

An attacker sends a forged header containing PARTNER-C1's PEM without the private key. The gateway must strip/overwrite the header and only trust the verified TLS peer. The RS/gateway must not allow access based on unauthenticated certificate text.

### K. Mesh sidecar certificate mistaken for partner cert

The Payments JVM only sees the gateway sidecar's mTLS certificate G1. If the RS compares G1 against `cnf(C1)`, legitimate requests are rejected; if the RS skips the check, a stolen T1 can be used. Design clear delegated trusted proof and include bypass tests.

### L. CA revokes PARTNER-C1 while AS still returns `active:true` for T1

PKI revocation and OAuth token revocation are independent. If RS enforcement is proper, the revoked cert must be rejected at the TLS/trust boundary. To reduce risk, the AS may need to revoke T1 per policy and invalidate RS caches. Do not treat a CRL update as proof of an inactive token state.

### M. AS revokes T1 while certificate PARTNER-C1 remains valid

The partner has a valid TLS mTLS identity, but token T1 is `active:false`. Payments does not grant authentication; a valid certificate does not "resurrect" a revoked token. A new token may be issued only if OAuth grant/authorization permits.

### N. OCSP responder unavailable

The certificate chain and validity may be correct, yet the OCSP responder times out. Behavior must follow explicit PKI revocation-checking policy; do not assume the framework is enforcing online OCSP. For high-risk partners, the organization may choose to fail closed or use CRL/stapling/restricted trust mechanisms whose risks have been evaluated.

### O. AS HTTP 401 `invalid_client` after rotation

Orders sends ORD-C2, yet the AS registration only allows ORD-C1. Update AS client registration/trust per change control rather than telling users to refresh tokens, because the credential error is the RS caller's. Audit caller-identity mismatches; do not log private keys.

### P. AS HTTP 403 caller forbidden

ORD-C2 is authenticated, yet the AS forbids introspecting a Payments token. This is RS→AS caller authorization, not a user lacking scope at the Orders API. Preserve resource isolation and alert on incorrect audience/client registration.

### Q. TLS timeout due to overloaded AS proxy

The RS does not know whether the token is active/inactive if there is no valid unexpired verified cache. Fail closed on cache misses, bounded retries for temporary network faults; do not parse opaque token text to fabricate a principal.

### R. TLS certificate renewed yet HTTP client still uses old pool

The Kubernetes Secret has C2; the active SSLContext/connection pool still uses ORD-C1. AS audit shows C1 usage remains; graceful connection recreation/hot reload, canary verification of presented identity, and C1 cutoff once no connections still need it are required.

### S. Staging certificate placed into production

PKCS#12 contains a test CA/cert for `orders-staging`; the production AS rejects it. Do not import the staging CA globally into the production truststore to fix the error; fix secret distribution and environment release gates.

### T. ORD-C1 private key exposed in build artifact

This is a credential compromise incident. Rotate/disable ORD-C1 at the AS, issue K2/C2 through a trusted flow, audit anomalous introspection/revocation calls, investigate artifact access, and consider affected tokens/grants. Do not extend a planned C1/C2 overlap.

### U. Client has token T2 bound to C2 while gateway routes to old RS

The old RS version does not yet enforce `cnf`, and may accept a stolen bound token as a plain Bearer token. Rollout must require enforcing binding **before** issuing new live tokens, testing all API paths, and no-downgrade on rollback.

### V. Certificate renewal storm

10,000 pods simultaneously request certs from the internal CA after a deploy, triggering rate limits. Bounded jitter/retries, staggered renewals, CA capacity/cert-manager health, and readiness gating must be deployed; do not use "accept any certificate" to reduce load.

### W. External partner uses a different cert from the same trusted CA

PARTNER-C3 is from the same CA but has a different SAN. A valid TLS chain does not confer PARTNER-C1's permissions; AS/RS policy must match identity or x5t exactly. Do not merely verify the issuer CA and then allow every partner token.

### X. Disaster recovery restores an old truststore

The recovery region starts with CA_old-only and an expired ORD-C1 PKCS#12. Reconcile PKI/AS registrations/secret generation, do not mark pods ready until healthy fresh introspection succeeds, and do not restore revoked token caches.

### Y. Audit logs contain raw opaque tokens

While debugging a TLS handshake, an engineer enables an HTTP body logger, exposing introspection `token=...`. Redact logs, investigate access, revoke compromised tokens per policy, and disable sensitive debug tracing. Do not keep logging tokens for forensic convenience.

### Z. Close the incident only with end-to-end evidence

The incident may only be closed after certificates/keys/trust are right across all affected regions, AS client registration matches, introspection works, bound token C2/T2 is validated, the old compromised identity is blocked, positive cache/RS token revocation is handled, and logs leak no secrets. A "cert-manager Certificate Ready=True" **is not sufficient** as recovery evidence.

### 21.2. Summary of conclusions not to confuse

| Observation | Appropriate conclusion |
| --- | --- |
| AS HTTPS server certificate expired | AS TLS verification unavailable |
| AS caller mTLS certificate rejected | RS client authentication error |
| Incoming partner cert mismatches `cnf` | Sender-binding failed |
| Certificate from same CA | Chain potentially trusted, not automatic identity |
| AS returns `active:false` | Token invalid/inactive in AS caller context |
| AS returns `active:true` | Token state positive; still check scope/aud/time/cert proof |
| cert-manager Secret updated | New cert artifact exists, not necessarily runtime loaded |
| New certificate C2 reuses old key | DER cert/thumbprint may differ, old token not rebound |
| CA revoked cert C1 | PKI status change, not automatic OAuth token revocation |
| OAuth revoked token T1 | AS token state change, not automatic PKI cert revocation |
| Gateway forwarded certificate header | Only trusted if actual verified edge and protected channel |
| Cache HIT active token | Still requires per-request sender proof and hard TTL |

## 22. Test matrix for certificate operations and opaque tokens

Each test must verify **TLS peer/trust decision**, **AS OAuth client authentication**, **introspection token state**, **RS sender-binding/authorization**, and **no unauthorized business side effects**. Cases are divided into unit, HTTPS integration, AS staging, broker/PKI sandbox, and chaos/security tiers — not every case must run on every pull request.

| ID | Group | Input / fault | Expectation |
| --- | --- | --- | --- |
| C001 | Inventory | AS cert missing owner | Inventory/CI gate fails |
| C002 | Inventory | RS mTLS cert has no expiry | Gate fails, assign owner |
| C003 | Inventory | Ambiguous certificate role | Do not merge AS server and RS client |
| C004 | Inventory | Key path appears in public docs | Sanitized inventory |
| C005 | Inventory | One shared private key for 3 RS callers | Design review flags blast radius |
| C006 | Inventory | Certificate C1 expired yet still served | Critical alert |
| C007 | Inventory | Secret contains C2 while runtime serves C1 | Detect generation mismatch |
| C008 | Inventory | Unexpected client cert alias selected | Detect via AS handshake |
| C009 | Inventory | Region B trust version old | Drift alert |
| C010 | Inventory | Missing AS client registration owner | Cannot approve unsafe rotation |
| C011 | Inventory | Backup contains revoked C1 | Restore blocked or reconciled |
| C012 | Inventory | CA intermediate expires earlier than leaf | Alert chain dependency |
| C013 | TLS server | AS chain valid, SAN correct | Fresh HTTPS introspection succeeds |
| C014 | TLS server | AS certificate expired | TLS reject, no principal on cache miss |
| C015 | TLS server | AS certificate not yet valid | TLS reject, check clock/issuance |
| C016 | TLS server | Missing intermediate | Chain verification fails, alert |
| C017 | TLS server | CA not trusted | TLS reject, no trust-all fallback |
| C018 | TLS server | SAN belongs to another hostname | Hostname validation rejects |
| C019 | TLS server | Correct CA, wrong SAN | Reject |
| C020 | TLS server | Redirect to unknown AS origin | No raw token/Basic forwarding |
| C021 | TLS server | Proxy responds 200 HTML login | Schema error, no active principal |
| C022 | TLS server | Endpoint SNI mismatch | Reject, fix routing |
| C023 | TLS server | Unsupported weak TLS settings | Reject by crypto baseline |
| C024 | TLS server | Legitimate C2 renewal same CA | Success across RS regions |
| C025 | TLS server | C2 signed by CA_new before RS trusts it | Canary catches outage |
| C026 | TLS server | CA_old removed before old endpoints retire | Regression catches trust failure |
| C027 | TLS server | New C2 served by only half backends | Drift/partial rollout detected |
| C028 | TLS server | Leaf pinning blocks valid renewal | Planned pin rollover required |
| C029 | AS mTLS | Registered ORD-C1 accepted | Correct OAuth caller identity |
| C030 | AS mTLS | Client certificate absent | AS rejects caller requiring mTLS |
| C031 | AS mTLS | Certificate belongs to Payments | Orders registration rejects |
| C032 | AS mTLS | Wrong SAN but same CA | Reject identity |
| C033 | AS mTLS | Certificate expired | Reject client authentication |
| C034 | AS mTLS | Client cert signature invalid | Reject |
| C035 | AS mTLS | Client certificate chain untrusted | Reject |
| C036 | AS mTLS | Registered self-signed auth mode | Accept only registered identity |
| C037 | AS mTLS | Unregistered self-signed cert | Reject, never trust-all |
| C038 | AS mTLS | AS registration dual cert C1/C2 planned | Both only during approved overlap |
| C039 | AS mTLS | AS supports only one cert | Blue-green/migration tested |
| C040 | AS mTLS | C2 loaded yet SSLContext keeps C1 | Detect/refresh pool |
| C041 | AS mTLS | Client cert identity wrong alias | AS rejects, observability identifies |
| C042 | AS mTLS | AS introspection 401 invalid_client | RS fail closed, not user revoked |
| C043 | AS mTLS | AS introspection 403 caller denied | RS fail closed, not missing user scope |
| C044 | AS mTLS | Orders caller introspects Payments token | AS caller visibility policy |
| C045 | AS mTLS | Caller cert compromised and disabled | Old identity cannot introspect |
| C046 | Binding | AS issues T1 bound to C1 | Introspection contains exact cnf thumbprint |
| C047 | Binding | T1 with verified incoming C1 | Accept if token/policy valid |
| C048 | Binding | T1 with verified incoming C2 | Reject x5t mismatch |
| C049 | Binding | T1 with no incoming client cert | Reject |
| C050 | Binding | T1 with untrusted client certificate | Reject at TLS/proof boundary |
| C051 | Binding | T1 with cert from same CA but other SAN | Reject wrong bound certificate |
| C052 | Binding | C2 renewed same key, different DER | Reject old T1, new T2 needed |
| C053 | Binding | Thumbprint computed on SPKI not cert | Test detects wrong algorithm |
| C054 | Binding | Hex digest instead of Base64URL | Reject wrong representation |
| C055 | Binding | cnf string malformed/base64 invalid | Reject |
| C056 | Binding | cnf missing for required bound profile | Reject, no Bearer downgrade |
| C057 | Binding | cnf.x5t#S256 empty | Reject |
| C058 | Binding | cnf.x5t#S256 wrong type | Reject |
| C059 | Binding | cnf.x5t#S256 decodes !=32 bytes | Reject |
| C060 | Binding | active=false + correct C1 | Token still rejected |
| C061 | Binding | expired T1 + correct C1 | Token rejected |
| C062 | Binding | wrong audience + correct C1 | Token rejected |
| C063 | Binding | insufficient scope + correct C1 | Protected action denied |
| C064 | Binding | cache HIT active, missing C1 proof | Reject |
| C065 | Binding | mTLS accepted but tenant ACL fails | Deny business access |
| C066 | Rotation | AS server leaf C1→C2 same CA | Validate all RS endpoints |
| C067 | Rotation | CA_old + CA_new overlap | Verify trust before cutover |
| C068 | Rotation | CA_old removed prematurely | Detect outage |
| C069 | Rotation | AS mTLS C1→C2 canary | Fresh handshake uses C2 |
| C070 | Rotation | Active TLS sessions stay on C1 | Pool recreation and audit |
| C071 | Rotation | Partner C2 but token T1 bound C1 | Deny |
| C072 | Rotation | Partner C2 with new token T2 bound C2 | Accept |
| C073 | Rotation | C1/T1 and C2/T2 planned overlap | Correct pair routing |
| C074 | Rotation | Legacy RS doesn't enforce cnf | Release gate fails |
| C075 | Rotation | C1 compromised, rollback proposed | Rollback blocked |
| C076 | Rotation | Certificate Secret rotated only | Check runtime selected cert |
| C077 | Rotation | Issuer alias changes SAN/SNI | Revalidate endpoint hostname |
| C078 | Rotation | Cert expires while pod offline | Reconcile before readiness |
| C079 | AS errors | AS HTTP 200 active=false | Inactive token decision |
| C080 | AS errors | AS HTTP 200 active=true | Token still needs policy and cert check |
| C081 | AS errors | AS HTTP 200 active="true" | Malformed response, no principal |
| C082 | AS errors | AS HTTP 401 caller credential failure | Verification unavailable |
| C083 | AS errors | AS HTTP 403 caller policy | Verification unavailable |
| C084 | AS errors | AS HTTP 429 | Bounded retry/backoff |
| C085 | AS errors | AS HTTP 500/503/504 | Fail closed cache miss |
| C086 | AS errors | DNS/connect timeout | Fail closed |
| C087 | AS errors | TLS hostname error | No automatic retry without fix |
| C088 | AS errors | AS outage but valid positive cache | Only approved bounded TTL |
| C089 | Cache | Positive T1 TTL exceeds exp | Test fails |
| C090 | Cache | Positive T1 used in other RS audience | Reject context |
| C091 | Cache | AS revokes T1, RS cache stale | Measured SLO/invalidation |
| C092 | Cache | Certificate C1 revoked yet T1 cache positive | Sender proof still checked |
| C093 | Cache | DPoP-bound token proof missing | Deny even with cached active |
| C094 | Cache | Old active loader after revoked event | No stale resurrection |
| C095 | Cache | Cache miss after AS TLS outage | Fail closed |
| C096 | Cache | Error AS 401 negative cached as revoked | Test fails |
| C097 | Observability | Expiry alert sent yet owner missing | Escalation policy fails |
| C098 | Observability | Secret C2 vs runtime C1 | Generation drift alert |
| C099 | Observability | CA trust version differs by region | Detect before outage |
| C100 | Observability | mTLS cert mismatch counter | Correct reason class |
| C101 | Observability | AS caller 401 mislabeled token revoke | Test fails |
| C102 | Observability | Raw token in TLS debug log | Redaction test fails |
| C103 | Observability | PKCS#12 password in exception | Redaction test fails |
| C104 | Observability | Per-token fingerprint as metric label | Privacy/cardinality test fails |
| C105 | Gateway | Attacker supplies X-Client-Cert | Header stripped, spoof denied |
| C106 | Gateway | Ingress bypass direct-to-RS | No unchecked bound-token path |
| C107 | Gateway | Gateway verified C1, mesh presents G1 | Trusted delegated proof only |
| C108 | Gateway | Signed delegated assertion replayed | Reject stale/mismatched context |
| C109 | Gateway | Gateway loses peer cert during failover | Bound route fails closed |
| C110 | Multi-RS | Orders cert used as Payments AS caller | Deny |
| C111 | Multi-RS | One issuer has same sub as another | Identity namespace separate |
| C112 | Multi-RS | Staging CA mounted in production | Reject configuration |
| C113 | Multi-RS | AS Region A serves C2/B C1 | Probe detects drift |
| C114 | Multi-RS | RS Region B missing CA_new | Canary blocks AS rollout |
| C115 | Multi-RS | DR restores revoked keystore C1 | Readiness denied/reconciled |
| C116 | Crypto | Compromised C1 key reported | PKI and OAuth incident workflows triggered |
| C117 | Crypto | CRL/OCSP status unavailable | Explicit PKI policy used |
| C118 | Crypto | Self-signed cert unregistered | Reject, no trust-all |
| C119 | Side effect | TLS/cnf proof fails before payment charge | No DB/payment/event mutation |
| C120 | Control | Healthy C2/T2 succeeds after rotation | Positive control rules out blanket deny |

### 22.1. Positive controls and negative controls side by side

~~~text
AS TLS healthy + valid RS caller + active T1 + matching C1
  => authorized API can succeed.

AS TLS expired or caller identity invalid
  => no verified principal for cache miss.

AS active token T1 + mismatching incoming C2
  => request denied by sender-binding policy.

AS healthy + active token + missing scope
  => request denied by authorization, not certificate error.
~~~

A suite that only checks `403` when every POST is blocked by CSRF can falsely report PASS for scope/cnf tests. A suite that only checks `SSLHandshakeException` without a valid handshake path can also be useless. **Always have a real success baseline.**

### 22.2. Testing tiers

| Tier | What to check |
| --- | --- |
| Unit | DER SHA-256/Base64URL thumbprint, parser schema, invalid cases |
| Java TLS integration | Truststore, hostname, client cert selection, expiry |
| Spring HTTP integration | Actual introspector HTTP client mTLS + Bearer filter |
| Gateway integration | Verified peer cert vs forged forwarded header |
| AS staging | OAuth mTLS registration, caller authorization, cnf metadata |
| PKI sandbox | CA trust rollover, CRL/OCSP policy, compromised cert |
| Multi-region staging | Trust/secret drift, live reload, ingress routing |
| Chaos/performance | CA outage, 429, cert rotation storm, pool reuse |
| Security regression | No fail-open, no plaintext secret leakage, no cross-tenant access |

### 22.3. Checking business side effects

For Payments refund/Orders create/Reports export, every request rejected due to invalid certificate/proof/token must verify:

~~~text
no payment charge/refund committed
no order created
no queue event/export job emitted
no signed URL issued
no tenant data leaked
no credential in logs/traces
~~~

When testing deadlines/timeouts, watch for in-flight requests that already passed the authentication gate and policy revalidation-before-commit for sensitive actions. An HTTP error response **does not prove by itself** that side effects did not occur.

### 22.4. Mock AS does not replace TLS integration

A `@MockBean OpaqueTokenIntrospector` can test Spring authorization quickly but skips the HTTP TLS handshake. Similarly, WireMock using localhost HTTP can test RFC 7662 form/AS errors yet **does not test certificate trust/mTLS**. To prove rotation, use an HTTPS test server with a test CA, actual SSLContext, and an AS registration test realm; do not use production tokens/keys.

### 22.5. Release gates against downgrade

A change that drops the certificate binding validator, accepts untrusted `X-Client-Cert` headers, switches the TLS trust manager to trust-all, or drops the audience check **must make tests fail**. If tests stay green, they are not protecting the security invariant.

## 23. Incident runbook: TLS, mTLS, CA, and certificate-bound tokens

### 23.1. Trigger conditions

- Introspection TLS handshake errors spike across multiple RSs.
- Critical-path certificate expired/not-yet-valid, SAN mismatch.
- AS rejects newly rotated mTLS OAuth client caller.
- Bound-token mismatches spike after partner certificate rotation.
- CA/root truststore drift across regions/pods.
- Private key or PKCS#12 password exposed in logs/artifacts.
- Gateway allows certificate header spoofing or enforcer bypass.
- PKI revoked certificate yet still accepted at the TLS edge.
- Certificate renewal controller fails close to expiry.
- Disaster recovery restores a revoked identity.
- Unsafe trust-all/hostname bypass detected.

### 23.2. Triage in order

~~~text
1. Classify path: client->RS, RS->AS, AS caller auth, or token binding?
2. Identify service, endpoint, hostname/SNI, region, gateway and caller.
3. Capture sanitized error class, never raw token/private key.
4. Compare inventory vs actual served/presented cert generations.
5. Check SAN, chain, issuer, CA trust, validity and time sync.
6. Verify AS OAuth client registration and mTLS endpoint alias.
7. If bound token: compare trusted peer leaf digest vs AS cnf.
8. Check RFC7662 response active/scope/aud/exp separately.
9. Inspect cache hard TTL, revocation/invalidation and AS replicas.
10. Determine blast radius: all RS, one caller, region or tenant.
11. Contain high-risk operations, keep verification fail closed.
12. Repair certificate/CA/registration with approved change.
13. Canary TLS + OAuth integration and negative proofs.
14. Roll out gradually, verify no trust-all fallback.
15. Monitor handshake, caller auth, token binding and cache freshness.
16. Document incident, key/token remediation and preventive tests.
~~~

### 23.3. Selecting an owner

| Symptom | First owner | Investigate |
| --- | --- | --- |
| AS server certificate expired | AS ingress/identity | Served chain, renewal controller |
| Only Orders caller 401 | Orders + AS client registry | Client cert selected, registration |
| Region B PKIX only | Platform + RS owner | Trust bundle generation |
| Payments token binding mismatch | Gateway/client/AS | C1 vs cnf, paired rotation |
| Public RS TLS expired | API gateway operations | SAN/SNI, backend listeners |
| Shared CA compromised | Security/PKI incident | Scope trust, clean CA |
| OCSP/CRL unavailable | PKI/network/security policy | Actual revocation behavior |
| Certificate Ready but OAuth fails | Runtime owner | SSLContext/pool reload |
| Raw key exposed | Incident response | Containment and rotation |
| AS 5xx while TLS healthy | AS availability | Token DB/service, not certificate |
| Token inactive while TLS healthy | OAuth grant owner | Revocation/expiry/audience |

### 23.4. Do not mix error types

~~~text
javax.net.ssl.SSLHandshakeException
caused by certificate_unknown or PKIX path errors
~~~

The exception class is not enough to prove the token was revoked. You need to know peer role, handshake, AS HTTP response, and token policy. An AS HTTP 401 may be a wrong RS caller certificate, not an invalid user token.

### 23.5. Appropriate containment

- Pause refunds/privileged exports if sender binding is not yet enforced.
- Fail closed cache misses when the AS is unreachable.
- Use positive cache still within hard TTL **only when** approved outage policy permits, while still verifying sender proof on every request.
- Remove compromised client cert registration/trust identity.
- Revoke affected token/grant families and invalidate positive caches.
- Roll forward to clean K2/C2, canarying region by region.
- Isolate AS replicas/regions with stale trust or token state.
- Drain old connections after planned rotation respecting idempotency.

### 23.6. Actions not to take

- `trustAllCertificates=true`, always-true hostname verifier.
- Accepting every unregistered self-signed cert.
- Letting Bearer tokens pass when mTLS proof is missing.
- Dropping `cnf.x5t#S256` validation because the client just switched to C2.
- Returning `active:true` when introspection TLS fails.
- Rolling back a compromised/revoked/expired private key.
- Printing raw tokens, RS secrets, or PKCS#12 passwords into incident tickets.
- Using another RS's OAuth client credential outside AS policy.
- Importing the entire staging CA into the prod truststore.
- Skipping scope/audience/tenant ACLs just because the TLS handshake succeeded.

### 23.7. Rollback decision tree

~~~text
Was old C1 key compromised, expired or revoked?
  YES -> rollback forbidden; forward-fix to clean identity.
  NO  -> Are dependent clients still trusting C1?
            YES -> temporary approved rollback may be possible.
            NO  -> repair trust bundles or controlled recovery.
~~~

After rollback, verify fresh TLS and mTLS OAuth calls, C1 usage, and remaining lifetime. Do not claim restored just because the Kubernetes Deployment is ready.

### 23.8. Emergency CA compromise

1. Security/PKI identifies affected root/intermediate and related certificates.
2. Block issuance by the compromised CA and investigate identity spoofing risk.
3. Prepare clean CA_new and trusted enrollment policies.
4. If CA_old must be removed immediately, accept an intentional controlled fail-closed outage.
5. Issue new leaf/client certs, update AS OAuth registration, and RS trust/gateway.
6. Issue bound tokens T2/C2 and revoke affected tokens/grants.
7. Test actual mTLS handshake + introspection + cnf across RS regions.
8. Audit compromised key access, token theft, and revoked state/propagation.

If a compromised root remains in the truststore, revoking one leaf does not prevent an attacker from using another leaf issued by the abused root.

### 23.9. Recovery evidence

- Live AS/RS served/presented cert generation correct in every region.
- Trust bundle actually loaded into the runtime.
- Fresh TLS and mTLS handshakes succeed without relying on old C1 sessions.
- AS OAuth client registration recognizes the exact K2/C2 identity.
- Fresh synthetic active/inactive introspection semantics.
- Bound token T2/C2 positive, T1/C2 negative.
- No unauthorized DB/payment/queue mutations when proof fails.
- TLS/mTLS failure rate at baseline, no unsafe fallback.
- Compromised cert/token revocation evidence, cache invalidation meeting policy.
- Logs/traces leak no private keys, tokens, or RS caller secrets.

### 23.10. API client communication

For a TLS/AS dependency outage, clients should receive a contract-safe external message such as "authentication service temporarily unavailable"; do not expose CA, PKCS#12, key compromise details, or raw claims. For token-bound mismatches after rotation, integration owners need to obtain a **new token bound to the new cert**, not retry the T1/C2 pair indefinitely.

### 23.11. Postmortem questions

- Was the incident in the AS HTTPS server, AS mTLS caller, or client→RS binding?
- Was trust-first CA rollout/canary sufficient?
- Did the certificate Secret update trigger SSLContext/pool reload?
- In which regions/pods did trust bundle drift occur?
- Was any forged certificate header or gateway bypass accepted?
- Through which CI/log/ticket/sidecar was a private key exposed?
- Did AS registration check SAN/subject and caller privileges?
- Was T1 bound to C1 properly replaced by T2/C2?
- Was there a silent Bearer fallback or stale cached principal past exp?
- Did any protected business action run after an authn/sender-proof failure?
- Which tests were missing and which owner will fix them in which release?

## 24. Production checklist for certificate management

### 24.1. Inventory, issuance, and private keys

1. **Ownership:** Does every certificate on the critical path have an owner/on-call?
2. **Purpose:** Are AS HTTPS, RS HTTPS, client mTLS, and CA categorized separately?
3. **Identity:** Do SAN/subject/DN match AS OAuth registration?
4. **Issuer policy:** Does the CA disallow self-issuing unauthorized identities?
5. **Environment:** Are dev/staging/prod trusts/keys separated?
6. **Private key:** Does it stay out of Git/containers/logs/tickets/CI?
7. **Key custody:** Is secret manager/HSM/PKCS#12 access audited?
8. **Crypto baseline:** Do algorithm/key size/signature follow policy?
9. **EKU/KU:** Do serverAuth/clientAuth match the certificate role?
10. **Validity:** Are leaf/CA chain NotBefore/NotAfter checked?
11. **Dependencies:** Does the inventory map AS/RS/partners/regions/bound tokens?
12. **AS registration:** Are `tls_client_auth` SAN/subject constraints and permissions right?
13. **Approval:** Do CSR/cert issuance/changes have signed-off tickets?
14. **Audit:** Do key issuance/rotation/decommission events have reliable records?

### 24.2. TLS, SNI, hostname, and truststore

15. **Transport:** Do AS introspection/revoke/token use HTTPS with peer validation?
16. **Hostname:** Does SAN match the actual URI/SNI hostname?
17. **Chain:** Are leaf+intermediates complete and is root the right trust anchor?
18. **No trust-all:** Are there no accept-any-cert TrustManagers?
19. **No hostname bypass:** Are there no always-true HostnameVerifiers?
20. **Redirect:** Are raw tokens/credentials prevented from forwarding to untrusted origins?
21. **Endpoint aliases:** Do AS mTLS aliases/configs match registered endpoints?
22. **Trust bundle:** Is CA_new loaded before the AS switches the server chain?
23. **Java stack:** Does the introspector actually use the configured SSLContext?
24. **Protocols:** Are weak TLS/ciphers disabled per baseline?
25. **PKI revocation:** Is the CRL/OCSP/trust deny strategy verified?
26. **Clock:** Does time synchronization prevent false not-yet-valid/expired errors?
27. **Live probe:** Is the served cert checked at every region/backend?
28. **CA rollover:** Are intermediates or old JDK clients not overlooked?
29. **Trust isolation:** Are staging roots excluded from production?
30. **Certificate pinning:** If used, is pin rollover designed in advance?

### 24.3. OAuth mTLS caller authentication

31. **Client identities:** Do Orders/Payments/Reports avoid unnecessary private key reuse?
32. **Registration:** Does the AS verify registered SAN/DN/client ID?
33. **Self-signed method:** Are only enrolled certs accepted per contract?
34. **Caller privileges:** Is AS introspection authorization scoped by audience?
35. **Client alias:** Does Java KeyManager select the right cert?
36. **Hot reload:** Do new SSLContext/connection pools actually use C2?
37. **No cert:** Does the AS reject callers when mTLS is required?
38. **Wrong cert:** Are untrusted/wrong-SAN certs rejected by the AS?
39. **AS 401:** Is it not misclassified as user token revoked?
40. **AS 403:** Is it not confused with missing user scope?
41. **AS outage:** Do cache misses fail closed with bounded timeouts/retries?
42. **No downgrade:** Is Basic fallback avoided unless AS registration permits it?

### 24.4. Certificate-bound opaque tokens

43. **RFC 8705:** Does AS introspection include `cnf.x5t#S256` when the token is bound?
44. **DER:** Is it SHA-256 of the full X.509 leaf DER, not SPKI?
45. **Encoding:** Is it Base64URL-no-padding and a 32-byte decoded digest?
46. **Correct peer:** Is the client→RS certificate compared, not RS→AS?
47. **Verified TLS:** Does the certificate come from an authenticated TLS boundary?
48. **No header trust:** Are untrusted incoming `X-Client-Cert` headers stripped?
49. **No missing proof:** Is a bound token missing a client cert rejected?
50. **Cache HIT:** Is mTLS proof checked on every request?
51. **No cnf downgrade:** Is missing/malformed `cnf` for a required bound profile rejected?
52. **Issuer:** Does the token issuer match the resource/trust context?
53. **Audience:** Is expected `aud` an exact match?
54. **Scope:** Are OAuth authority and business actions checked?
55. **Time:** Are `exp/nbf` validity checks proper?
56. **Tenant ACL:** Does cert match not replace owner/tenant authorization?
57. **Pair migration:** Is C1/T1→C2/T2 coordinated?
58. **Reissued cert:** Does a new leaf with the same public key still have a different fingerprint?
59. **Compromise:** Are PKI cert blocking and OAuth revocation coordinated?
60. **No stale token:** Does positive caching not extend past token `exp`?

### 24.5. Rotation, automation, and DR

61. **Expiry alerts:** Does renewal lead time fit cert lifetime?
62. **CA trust-first:** Does CA_new reach clients before server C2 rollout?
63. **Canary:** Do fresh AS HTTPS/introspection + mTLS tests use the right stack?
64. **Multi-region:** Are all eligible regions rolled out and tested?
65. **Runtime proof:** Is C2 served/presented, not just Secret changed?
66. **Rollout approval:** Are owner/change ticket and monitoring in place?
67. **Safe rollback:** Is rollback to expired/revoked/compromised C1 blocked?
68. **Retirement:** Are old cert/CA/trust/registration removed in the proper window?
69. **Bound token:** Is new token T2 issued/used with C2?
70. **CA outage:** Are renewal controller retries bounded and staggered?
71. **DR:** Are trust bundles/secrets/AS registrations and token state restored?
72. **Clock:** Are expired certificates not accepted via excessive tolerance?
73. **PKCS#12:** Are keystore/truststore versions and passwords unexposed?
74. **Cert-manager:** Does Secret rotation cause actual pods to reload or restart?

### 24.6. Observability, testing, and incidents

75. **Metrics:** Are expiry, TLS errors, and issuer/caller reasons distinguished?
76. **Caller auth:** Are AS 401/403 observable per RS client/region?
77. **Bound mismatch:** Are sender-proof denials separated from inactive tokens?
78. **Redaction:** Are raw tokens/private keys/passwords kept out of logs/traces?
79. **Metric labels:** Are per-token/cert PII and high cardinality avoided?
80. **Audit:** Are issuance, rotation, PKI revoke, and OAuth revoke separate event types?
81. **Tests:** Are positive T1/C1 and negative T1/C2 verified?
82. **Tests:** Is a forged forwarded client-cert header rejected?
83. **Tests:** Does an expired/untrusted AS caller cert lead to fail closed?
84. **Tests:** Is regional CA root rollout drift detected?
85. **Tests:** Does a token cache HIT still require sender proof and hard TTL?
86. **Tests:** Are protected business side effects prevented when authn fails?
87. **AS staging:** Are client registration/AS cnf metadata contract-tested?
88. **Incident:** Do leaks/CA compromise/renewal failures have runbooks?
89. **Escalation:** Do critical cert expiry alerts reach the right owner?
90. **Regression gate:** Does removing hostname/cnf checks fail integration tests?
91. **Secure export:** Is forensic certificate query/log access audited?
92. **Recovery:** Are fresh TLS + OAuth checks run before closing an incident?

### 24.7. Maturity levels

| Level | Evidence |
| --- | --- |
| Insufficient | Certificate files exist without inventory or expiry monitoring |
| Basic | HTTPS chain/hostname/private key and leaf renewal are proper |
| Intermediate | mTLS caller registration, canary rotation, and owner/runbook |
| Good | Paired bound-token rotation, trust-first CA rollover, no-downgrade tests |
| Operational | Multi-region drift, automated lifecycle, incident response, and security gates |

The table is educational maturity guidance, not PKI compliance certification.

## 25. Lab: certificate rotation and verifying opaque token binding

### 25.1. Lab objective

Build an **isolated test environment** comprising:

- Test CA_OLD and CA_NEW, certs AS-C1/AS-C2 for HTTPS introspection.
- OAuth client `orders-rs` with ORD-C1/ORD-C2 for mTLS authentication to the AS test realm.
- Partner with PARTNER-C1/PARTNER-C2 used at the Payments protected resource.
- AS mock/test realm responding with RFC 7662 opaque token metadata, including `cnf.x5t#S256`.
- Payments RS (or trusted gateway) actually verifying the TLS peer certificate and token binding.
- TLS truststores/keystores with clear versions, without using trust-all.
- Synthetic test tokens T1 bound to PARTNER-C1, T2 bound to PARTNER-C2.

**Do not use production certificates, private keys, OAuth tokens, or endpoints.** The lab only verifies invariants; this document does not execute tests or deploy applications.

### 25.2. Synthetic fixtures

~~~text
AS HTTPS old cert:     AS-C1, SAN=auth.test.local, issued by CA_OLD
AS HTTPS new cert:     AS-C2, SAN=auth.test.local, issued by CA_NEW
Orders AS caller old:  ORD-C1, SAN=orders-rs, correct AS client registration
Orders AS caller new:  ORD-C2, SAN=orders-rs, registered before cutover
Partner old cert:      PARTNER-C1
Partner new cert:      PARTNER-C2
T1 opaque token:       active=true, aud=Payments, cnf(PARTNER-C1)
T2 opaque token:       active=true, aud=Payments, cnf(PARTNER-C2)
T_invalid:             active=false
Trust bundle A:        CA_OLD only
Trust bundle B:        CA_OLD and CA_NEW
Trust bundle C:        CA_NEW only
~~~

To compare thumbprints, test code must compute the SHA-256 hash over the **DER bytes** of the actual PARTNER-C1/C2, not type a random synthetic string into `cnf` and expect a cryptographic match.

### 25.3. Basic integration test steps

~~~text
1. Load AS-C1 under CA_OLD, configure Orders trust bundle A.
2. Prove Orders fresh HTTPS introspection with valid RS caller ORD-C1.
3. Prove T1 + PARTNER-C1 request to Payments succeeds if scope/ACL pass.
4. Prove T1 + PARTNER-C2 fails x5t certificate binding.
5. Prove T_invalid + PARTNER-C1 fails token authentication.
6. Prove T1 + PARTNER-C1 but wrong audience fails token policy.
7. Stage CA_NEW into Orders trust bundle B and verify runtime reload.
8. Rotate AS leaf AS-C1 to AS-C2, keep hostname SAN correct.
9. Verify Orders can still fresh-introspect, now against AS-C2.
10. Stage ORD-C2 at AS client registration, canary fresh mTLS handshake.
11. Recreate Orders TLS connection pool, verify ORD-C2 actually presented.
12. Issue T2 bound PARTNER-C2, then test T2+C2 succeeds.
13. Switch partner traffic to T2+C2; old T1+C1 only in approved window.
14. Revoke T1 and retire PARTNER-C1; verify deny across RS paths.
15. Remove CA_OLD only after no AS/RS dependencies remain.
16. Verify metrics/audit show served and presented cert generations.
~~~

A step `new Kubernetes Secret created` does not equal `Orders presented ORD-C2 during TLS handshake`. The lab must observe actual endpoints.

### 25.4. Mandatory negative tests

| Test | Expected |
| --- | --- |
| AS-C2 served before Orders trusts CA_NEW | TLS rejects AS, no fail-open |
| ORD-C2 has wrong SAN despite trusted CA | AS rejects client auth |
| PARTNER-C2 certificate + token T1 bound to C1 | Payments denies |
| Client presents no cert yet uses bound T1 | Payments denies |
| Client sends `X-Client-Cert: PARTNER-C1` without mTLS | Gateway/RS denies |
| PARTNER-C1 PKI-revoked while token T1 active | TLS/trust rejects, OAuth policy assessed |
| T1 revoked at AS while C1 trusted | Token-level deny |
| T2 active yet missing payments.write | 403, no payment side effect |
| AS HTTP 401 caller auth failure | Verification unavailable, not revoked user token |
| AS network/TLS outage + cache miss | Fail closed |
| C1 compromised and rollback requested | Rollback forbidden |
| AS-C2 valid yet wrong hostname | TLS hostname check rejects |
| Only region A trusts CA_NEW | Drift detected, rollout gate fails |
| Client cert selected from wrong PKCS#12 alias | Handshake/AS registration rejects |
| Cache active T1 hit without incoming client proof | Reject |

### 25.5. Checking results from three perspectives

**AS TLS/caller side:**

~~~text
actual server leaf = AS-C2
accepted OAuth caller = orders-rs using ORD-C2
token introspection T2 = active true, cnf(PARTNER-C2)
token introspection T1 after revoke = active false
~~~

**Payments inbound/resource side:**

~~~text
trusted incoming TLS peer leaf = PARTNER-C2
raw token = T2 (never logged)
token binding thumbprint = SHA256 DER PARTNER-C2
expected audience = Payments
required scope and tenant ACL = satisfied
~~~

**Operations side:**

~~~text
certificate inventory generation = C2
renewal/rotation change approved and auditable
runtime trust CA_NEW applied in all eligible regions
AS client registration and live handshake agree
no old C1 usage after approved deadline
no raw token/key material in logs or CI
~~~

### 25.6. Lab evaluation

| Criterion | Pass when |
| --- | --- |
| Certificate identity | SAN/chain/validity/registration can be verified |
| Client authentication | ORD-C1 and ORD-C2 use AS mTLS per profile |
| Token binding | T1/C1 and T2/C2 accepted; T1/C2 denied |
| Token policy | active, aud, scope, exp, and business ACL enforced |
| Trust-first rollover | CA_NEW distributed before AS-C2 |
| Runtime reload | Served/presented C2 observable, not just file update |
| Fail-closed | Unknown AS state/cert proof creates no principal |
| Security regression | Removing hostname/cnf checks causes negative tests to fail |
| Privacy | Tokens/private keys/passwords stay out of telemetry |
| Recovery | Owner/runbook/rollback guard and evidence complete |

### 25.7. Self-assessment questions

- Do the AS HTTPS certificate and the cert used for OAuth `tls_client_auth` share the same trust boundary?
- Which cert should the RS compare `cnf.x5t#S256` against when a protected resource is called?
- Why does a reissued cert with the same private key still require a new token?
- If TLS terminates at the gateway, is a forwarded client-cert header sufficient?
- When the AS TLS certificate is expired, is the token definitely revoked?
- Does a CRL/OCSP-revoked cert automatically make `active:false` at the AS?
- If AS client cert C2 is already in a Secret, what proves the TLS pool is using it?
- Should Root CA_new be rolled out before or after server C2?
- When C1 is compromised, is rolling back to C1 allowed for recovery?
- Why must the RS positive cache still verify the sender certificate on every request?

## 26. Conclusion: certificates are part of the OAuth trust boundary

In an opaque access token system, certificates play two major operational roles: **protecting transport and TLS/mTLS identity**, and potentially **binding tokens to client certificates**. Therefore, the certificate lifecycle must be designed alongside token introspection, scope/audience/expiration, revocation, and resilience — yet they must not be equated.

Key takeaways:

1. **Distinguish identities properly:** AS HTTPS server cert, RS HTTPS server cert, OAuth mTLS caller cert, and the certificate bound into a token each have their own owner/trust boundary.
2. **Do not skip TLS peer validation:** Chain, hostname/SAN, validity, crypto baseline, and registered client identity must be enforced; never use trust-all to fix an outage.
3. **Understand RFC 8705 properly:** `cnf.x5t#S256` is the SHA-256 of the DER leaf client cert on the protected resource request, unpadded Base64URL; the RS must check it against the authenticated peer.
4. **Introspection does not automatically check the incoming caller's mTLS:** `OpaqueTokenIntrospector.introspect(String)` does not provide request TLS context; request-aware RS/gateway enforcement is needed.
5. **Server cert renewal differs from token-bound rotation:** AS HTTPS C1→C2 usually does not require reissuing opaque tokens; partner C1→C2 requires issuing T2 bound to C2 if T1 was bound to C1.
6. **CA rollover requires trust-first:** Distribute CA_new and verify loaded trust bundles before server/AS endpoint cutover.
7. **Private key compromise requires handling both PKI and OAuth when related:** Certificate revocation and RFC 7009 token revocation are two different states/propagations.
8. **Secret updated is not runtime loaded:** Monitor actual presented certs, SSLContext, connection pools, ingress/SNI, regions, and canary OAuth backchannels.
9. **Resilience is not fail-open:** AS TLS outage/RS mTLS auth error leaves token state unknown; on a cache miss with no verified evidence, deny.
10. **Security assurance requires negative tests:** C1/T1 positive, C2/T1 negative, missing cert, spoofed header, wrong audience, expired token, trust drift, no side effects.
11. **Operations require owners and evidence:** Inventory, expiry alerts, renewal automation, approvals, audits, runbooks, CA compromise recovery, and protected secret storage.
12. **Manage lifecycles by matching credential/token pairs:** Do not roll back a compromised identity and do not drop `cnf` to fix a mismatch after rotation.

A safe decision flow:

~~~text
API request with opaque token T and client certificate C
  -> Verify TLS peer/certificate and trusted gateway boundary
  -> Introspect T through trusted AS TLS or approved bounded cache
  -> Require active=true + issuer/audience/exp/scope policy
  -> If T is certificate-bound, verify cnf.x5t#S256 == hash(DER(C))
  -> Enforce tenant/object/business authorization
  -> Allow only when all checks pass
  -> Else deny/fail closed and emit sanitized observable error
~~~

**Core question:** *Which certificate is actually being presented at the enforcement point, who verified it, which identity did the AS bind the opaque token to, and does the rotation process preserve all of those guarantees?*

## Standards and references

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client registration, endpoint aliases, and `cnf.x5t#S256` binding.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, token metadata, caller authentication, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): AS token revocation protocol, distinct from PKI certificate revocation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, token/client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token risks and HTTP error semantics.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constrained tokens, token leakage risks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): JWK-bound tokens, distinguished from certificate-bound mTLS.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate validation, extensions, CRL.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 protocol and authentication.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): current TLS operational security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, certificate material, and configuration.
- [Spring Framework — HTTP Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): client request factories and TLS integration.
- [cert-manager — Certificate Resource](https://cert-manager.io/docs/usage/certificate/): Kubernetes certificate lifecycle management.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identities and certificate-based authentication.
- [OpenJDK — X509Certificate API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/X509Certificate.html): DER encoding and certificate access.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS deployment and validation practices.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/secret custody and access.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive-data exclusion and event logging.