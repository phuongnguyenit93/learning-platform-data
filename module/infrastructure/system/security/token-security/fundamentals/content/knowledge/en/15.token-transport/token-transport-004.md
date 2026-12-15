# TLS and certificate validation

## 1. Why is certificate validation part of token security?

In the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, access tokens and refresh tokens are credentials that can grant authentication or authorization in OAuth 2.0/OpenID Connect (OIDC). A bearer access token may be JWT or opaque, yet the critical shared property is: **any party holding the token can present it for access within its granted scope and lifetime**, unless the token is sender-constrained.

Suppose the `sales-dashboard` application sends:

~~~http
GET /v1/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
~~~

If the connection to `orders.example.test` is intercepted by a man-in-the-middle (MITM) attacker, the bearer token can be stolen **before the resource server checks a single claim**. If the application uses HTTPS yet **fails to validate the server certificate properly**, an attacker can present an untrusted certificate and intercept or tamper with traffic. Encrypting the channel alone is not enough: the client must also know **it is encrypting traffic to the right server**.

In the **Token transport** chapter, **TLS and certificate validation** focuses on:

1. What TLS protects and what TLS **does not** solve.
2. Validating certificate chains against trust anchors, hostname/SAN, validity periods, key usage/purposes, and revocation status.
3. Securing connections for **client → authorization server**, **client → resource server**, **resource server → introspection/JWKS**, and hops across gateways/service meshes.
4. Distinguishing **HTTPS server authentication** from **mutual TLS (mTLS)** and certificate-bound access tokens per RFC 8705.
5. Configuring Java/Spring Security safely while avoiding `trust-all` and disabled hostname verification.
6. Operating certificate rotation, negative testing, and incident response without opening token theft/replay vulnerabilities.

> **Principle:** Use proper TLS versions and configurations, verify peer identity via certificate validation and hostname verification, and send tokens only to trusted endpoints. After TLS, **still validate the access token and enforce authorization at the API**.

## 2. Three goals of TLS in token-based systems

TLS (Transport Layer Security) protects a connection between properly configured endpoints.

| Property | What does TLS provide? | If missing or misconfigured |
| --- | --- | --- |
| **Confidentiality** | Encrypts access tokens, refresh tokens, client secrets, authorization codes, and responses in transit | Network observers can read credentials |
| **Integrity** | Detects unauthorized modification of TLS records | Requests/responses can be injected or tampered with |
| **Peer authentication** | Client can verify the server certificate; mTLS lets the server verify the client certificate | Attackers can impersonate token, introspection, or API endpoints |
| **Fresh session keys** | Modern handshakes establish ephemeral session keys for the connection | Weakened session security if legacy settings are used |

TLS **does not by itself**:

- Validate `iss`, `aud`, `exp`, `nbf`, scopes, JWS signatures, opaque token state, or order access permissions.
- Prevent XSS from stealing tokens in the browser, logs recording raw `Authorization` headers, or backend compromise.
- Make a bearer token un-replayable **after it has been stolen at an endpoint**.
- Prove who end-user Alice is unless the application has an appropriate authentication/authorization mechanism; a server's TLS certificate authenticates the peer/endpoint, not the user's OAuth principal.
- Automatically protect traffic **beyond the TLS termination point** if a proxy forwards plaintext HTTP to the backend.

### 2.1. Distinguishing TLS, JWT signatures, and token binding

These three protection layers answer three different questions:

~~~text
TLS server authentication:
    Am I talking to the real auth.example.test / orders.example.test?

JWT signature + claims validation:
    Was this token issued by a trusted issuer, untampered,
    unexpired, and intended for orders-api?

Sender-constrained token (DPoP or mTLS-bound):
    Did the sender prove possession of the key/certificate
    to which the access token is bound?
~~~

**A validly signed JWT does not replace TLS**: a JWT can still be intercepted over plaintext transit or over a TLS connection to a spoofed endpoint if the client skips certificate validation. **Proper TLS does not replace JWT validation**: tokens with the wrong audience, expired timestamps, or revoked status must still be rejected.

### 2.2. A token's path in real-world architectures

~~~mermaid
flowchart LR
    B["Browser / Mobile Client"] -->|"HTTPS + cert validation"| AS["Authorization Server"]
    B -->|"HTTPS + cert validation"| GW["API Gateway"]
    GW -->|"Internal TLS/mTLS per policy"| RS["orders-api"]
    RS -->|"HTTPS + cert validation"| INT["Introspection endpoint"]
    RS -->|"HTTPS + cert validation"| JWKS["Trusted JWKS endpoint"]
    RS -->|"Internal TLS/mTLS if used"| DB["Backend service"]
~~~

Each arrow is **a separate connection that must be evaluated individually**. The client validating the gateway's certificate does not prove the gateway secured its connection to `orders-api`. Likewise, the RS fetching JWKS over valid TLS does not prove **the keys inside the JWKS** belong to a permitted issuer if the JWKS URL came from an unverified JWT.

## 3. Where do the TLS handshake and certificate validation occur?

When a client connects to `https://auth.example.test/oauth2/token`, the TLS library typically:

1. Resolves the endpoint and establishes TCP (or a supported transport such as QUIC for HTTP/3).
2. Negotiates the TLS version, cipher suite, and required handshake parameters.
3. Receives the server certificate and trust-chain materials.
4. **Validates the certificate against trust configuration**: chain, trust anchor, hostname, validity dates, key usage/EKU, algorithms, and revocation policy if enabled.
5. Verifies that the server proves possession of the corresponding private key during the handshake.
6. Only after the handshake succeeds does it exchange HTTP requests/responses carrying credentials.

Example OAuth token request flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant S as auth.example.test
    C->>S: TLS ClientHello (SNI: auth.example.test)
    S-->>C: TLS handshake + certificate chain
    C->>C: Validate trust chain, SAN hostname, dates, policy
    alt Valid cert
        C->>S: Complete secure handshake
        C->>S: POST /oauth2/token (credentials inside TLS)
        S-->>C: Access token / refresh token inside TLS
    else Invalid cert
        C--xS: Abort connection, DO NOT send credentials
    end
~~~

TLS 1.2 and TLS 1.3 handshake details differ; the diagram illustrates the security boundary rather than an exact wire transcript. SNI (*Server Name Indication*) helps the server select a certificate when hosting multiple domains, yet **SNI is not the result of hostname verification**. The client must still match the received certificate against the requested endpoint identity.

## 4. Certificate chains and trust anchors

A TLS server certificate is normally issued by a CA (*Certificate Authority*); the client validates the trust path using PKIX rules up to an approved **trust anchor**.

Example chain:

~~~text
Trust anchor: Company Root CA (inside an authorized truststore)
             ↓
Intermediate CA: Company Issuing CA
             ↓
Leaf certificate: auth.example.test
~~~

During validation, distinguish:

| Component | Role | What to avoid |
| --- | --- | --- |
| **Leaf certificate** | Identifies the server and its public key | Trusting arbitrary self-signed leaf certificates sent by a peer |
| **Intermediate CA** | Signs the leaf, chaining up to the trust anchor | Skipping chain validation or letting arbitrary intermediates act as roots |
| **Root/trust anchor** | Client-configured root of trust | Downloading a root CA from an untrusted server and adding it to the truststore |
| **Truststore** | Set of CAs/certificates trusted by the application | Sharing an overly broad truststore across sensitive systems without control |

A TLS peer may omit intermediate certificates from its chain; many clients will fail if they cannot build the path from available sources. That is an issue to fix in **server certificate deployment** (serving full intermediates) or verified trust configuration, never a reason to disable certificate verification.

### 4.1. Public CAs vs. private enterprise CAs

- For public endpoints with certificates issued by trusted public CAs, Java can use the **default truststore** shipped with the runtime/OS per configuration.
- For internal endpoints using a **private CA**, add only the governed enterprise trust anchor to the required truststore.
- For dev/test environments, test CAs may be used **and trusted only in test environments**; never import test CAs or TLS bypasses into production.
- When both public CAs and internal CAs must be trusted, design truststores deliberately; never overwrite the system-wide `cacerts` indiscriminately.

**Certificate pinning** may be used when warranted by the threat model, though it is not a universal substitute for PKIX/hostname validation. Poorly designed pinning can easily break connectivity during rotation; pinning SPKI/public keys requires backup pins, key rollover plans, and secure configuration distribution. Never pin a single leaf certificate in a mobile app without a rotation lifecycle.

### 4.2. Trust anchors differ from JWT signing keys

In an OAuth system:

- The **TLS truststore** establishes trust in TLS certificate authorities/peers when connecting to `https://auth.example.test`.
- The issuer's **JWKS** holds public keys that the resource server uses to verify the JWS signature of **JWT access tokens**.

Never confuse these two key sets. An HTTPS endpoint with a valid public-CA certificate **does not mean** the JWKS served there is authorized to verify tokens for any issuer. Conversely, a JWT signed with a trusted `kid` **does not validate a TLS connection with a mismatched hostname**. JWKS sources must come from trusted issuer/administrative metadata; never fetch an untrusted `jku` from a JWT to dynamically build trust.

## 5. Hostname verification: SAN matters more than CN

The client must verify that the server certificate matches the **hostname of the URL it intends to contact**. In modern HTTPS certificates, hostnames are listed in the **Subject Alternative Name (SAN)** extension, such as:

~~~text
X509v3 Subject Alternative Name:
    DNS:auth.example.test
    DNS:login.example.test
~~~

Key points to remember:

1. `https://auth.example.test` requires a certificate containing `DNS:auth.example.test` or a wildcard SAN matching hostname verifier rules.
2. `https://api.example.test` **must not** accept a certificate issued solely for `auth.example.test`, even if both belong to the same company.
3. When connecting by IP literal such as `https://192.0.2.10`, verification requires an appropriate **IP address** SAN; `DNS:192.0.2.10` cannot be treated as equivalent by default.
4. `CN` (Common Name) is a legacy identity mechanism; never rely on CN fallback as a modern security policy when SAN is absent.
5. A wildcard like `*.example.test` does not automatically cover `example.test` or multi-level subdomains; follow standard library matching rules rather than writing custom `endsWith()` matchers.

Examples:

| Client Target URL | SAN on Leaf Certificate | Expected Outcome |
| --- | --- | --- |
| `https://auth.example.test` | `DNS:auth.example.test` | Hostname matches (still subject to remaining checks) |
| `https://orders.example.test` | `DNS:auth.example.test` | Reject |
| `https://a.example.test` | `DNS:*.example.test` | May match single label per verifier rules |
| `https://deep.a.example.test` | `DNS:*.example.test` | Does not match single-label wildcard |
| `https://192.0.2.10` | `DNS:auth.example.test` | IP mismatch |
| `https://192.0.2.10` | `IP:192.0.2.10` | May match IP; still requires chain validation |

If a server returns the wrong certificate due to missing SNI or reverse proxy misconfiguration, **fix the certificate, SNI, or hostname**. Never disable hostname verification or "temporarily" downgrade to HTTP so the token endpoint works.

### 5.1. Target URLs must be pinned and approved

Checking only the final certificate is not enough: OAuth clients and RSs must know they are calling **the right endpoint** before opening a connection. Example:

~~~text
Token endpoint:        https://auth.example.test/oauth2/token
Revocation endpoint:   https://auth.example.test/oauth2/revoke
Introspection:         https://auth.example.test/oauth2/introspect
JWKS URI:              https://auth.example.test/oauth2/jwks
Resource API:          https://orders.example.test/
~~~

These are illustrative endpoints. In production, configuration must come from **trusted issuer metadata or administrative configuration** and be consistently enforced, never from arbitrary URLs in incoming requests or unverified JWTs. Even with HTTPS and a valid cert, an attacker-controlled URL like `https://attacker.example.test/collect` can hold a valid certificate **for the attacker's own domain** and still harvest tokens if the application sends credentials there.

## 6. Certificate validity, algorithms, EKU, and revocation

Certificate validation goes beyond checking the domain name:

| Check | Purpose | On Failure |
| --- | --- | --- |
| **Validity period** (`notBefore`/`notAfter`) | Is the certificate active and not expired? | Reject |
| **Signature/path validation** | Does the chain have valid signatures leading to a valid trust anchor? | Reject |
| **Basic Constraints** | Is a CA certificate permitted to act as a CA? | Reject invalid chain role |
| **Key Usage / Extended Key Usage** | Is the leaf valid for TLS server/client authentication? | Reject per PKIX/TLS policy |
| **Algorithms/key strength** | Do signatures, keys, and ciphers meet modern policy? | Reject weak or prohibited algorithms |
| **Name constraints/policy** | Does the chain satisfy name/CA constraints where applied? | Reject |
| **Certificate revocation** | Was the certificate revoked by the CA before `notAfter`? | Apply designed CRL/OCSP and fail-mode policy |

### 6.1. Certificate expiration differs from token expiration

An expired server certificate does not alter a JWT's `exp`; conversely, an expired JWT does not invalidate a TLS certificate. They are two separate lifecycles:

~~~text
TLS certificate notAfter: governs ability to authenticate the TLS endpoint
JWT exp:                  governs acceptance lifetime of the JWT
Refresh token expiry:     governs ability to request new access tokens
Client secret expiry:     governs OAuth client authentication
~~~

If the AS certificate expires, the OAuth client **must stop sending credentials over the unverifiable connection**, even if token issuance is interrupted. If the resource API certificate is valid while the JWT is expired, the API must still reject the JWT.

### 6.2. CRL, OCSP, and limits of revocation checking

Certificate revocation may be implemented via CRL, OCSP, or OCSP stapling depending on PKI, TLS stack capabilities, and organizational policy. However:

- **Do not assume every JVM or browser checks revocation identically.** Configuration, caching, network reachability, and fail-open vs. fail-closed behavior vary.
- OCSP/CRL responders can become unreachable; policies must balance the threat model against availability requirements.
- Stapling enables the server to deliver status responses, yet the client must **actually verify** them per policy; server delivery alone does not guarantee safety.
- A revoked certificate does not automatically revoke all bearer tokens at the AS; those are separate state systems.

For sensitive channels like the token endpoint, revocation policy may be stricter than for ordinary connections, while measuring operational impact. Never write a custom `TrustManager` that swallows all errors just because OCSP/CRL timed out.

## 7. TLS versions, cipher suites, and 0-RTT replay

Do not rely on TLS 1.0/1.1 or legacy cipher suites to transport bearer tokens. For new designs, **prefer TLS 1.3**, and allow **TLS 1.2 with modern cipher suites** only when compatibility is required by platform and organizational policy.

| Property | Approach |
| --- | --- |
| TLS version | Enable TLS 1.3; support TLS 1.2 only when needed; disable legacy versions |
| Cipher suites | Prefer AEAD and forward secrecy per modern TLS stack defaults; eliminate weak suites and banned algorithms |
| Certificate key/signature | RSA/ECDSA with sizes and algorithms compliant with PKI policy; avoid weak keys/signatures |
| Handshake errors | Reject connections that fail policy negotiation; never fall back to HTTP |
| Session resumption | Usable per TLS stack, without bypassing endpoint identity verification |
| TLS 1.3 early data (0-RTT) | **Do not process token/grant-changing requests from replayable early data** unless safe anti-replay protections exist |

### 7.1. Why is 0-RTT notable for token endpoints?

TLS 1.3 supports sending **early data (0-RTT)** during certain session resumption flows to reduce latency, yet this data carries **application-layer replay risks** per RFC 8446 and RFC 8470. Under certain conditions, an attacker can cause an early-data request to be processed multiple times.

For:

- `POST /oauth2/token` exchanging an authorization code or refresh token.
- `POST /oauth2/revoke` altering grant/token state.
- Other token-issuing, token-exchange, or security-state-changing endpoints.

...configure the system **not to accept or process early data lacking anti-replay guarantees**; the server or proxy can reject early data and instruct the client to retry after the full handshake per protocol rules. Even for state-reading requests, evaluate side effects and leakage individually rather than assuming "GET is always safe."

**TLS 1.3 does not automatically make requests idempotent.** Authorization codes remain single-use, refresh token rotation must still be atomic, and the AS must protect against replay **even without 0-RTT**. Blocking 0-RTT removes an extra replay vector rather than replacing grant logic.

### 7.2. HTTP/2, HTTP/3, and stream multiplexing

HTTP/2 and HTTP/3 can carry many requests over a single secure connection, yet each HTTP request still requires independent authorization. Never assume that because a connection is TLS-authenticated, every request on that connection shares the same OAuth user or scope. Gateways using connection pooling or HTTP/2 multiplexing must isolate bearer tokens and principals **per request**, not per socket.

## 8. TLS termination at reverse proxies, API Gateways, and service meshes

In production, HTTPS commonly terminates at an ingress or reverse proxy before traffic reaches internal services:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS; verify api.example.test"| G["Ingress / Gateway"]
    G -->|"Internal mTLS or TLS"| S["orders-api"]
    S -->|"Internal mTLS or TLS"| D["Domain backend"]
    G -.->|"If using internal HTTP: plaintext risk"| R["Acceptable only on isolated networks if threat model permits"]
~~~

Once the gateway decrypts HTTPS, the inner request (including the `Authorization` header) exists in plaintext **in gateway memory**. If the gateway then forwards plaintext HTTP to the backend, tokens can be observed on the internal network or from a compromised sidecar/host.

### 8.1. End-to-end TLS vs. hop-by-hop TLS

Two common approaches:

1. **TLS passthrough:** the gateway forwards TLS traffic without decrypting it, and the backend directly presents its server certificate/completes TLS; the gateway has limited visibility into HTTP headers.
2. **TLS termination + re-encryption:** the gateway terminates client TLS and **establishes a new TLS/mTLS connection** to the backend, enforcing separate trust and hostname/service identity policies for that hop.

In both models, each hop has a **distinct trust boundary**. Never equate "the user sees a padlock in the browser" with "every link between gateway, service, database, and AS is encrypted."

### 8.2. When using service mesh mTLS

A service mesh can:

- Issue workload identities and short-lived certificates to services.
- Enforce mTLS between sidecars/proxies.
- Authenticate peer workloads and enforce east–west traffic policies.

However, the application must still authorize OAuth tokens by `iss`, `aud`, `scope`, and user/tenant/ACL as appropriate. **Workload mTLS proves service identity**; it does not represent Alice's permissions in an access token. Mesh policies alone also cannot stop a network-authorized service from using a token with the wrong audience.

If a sidecar terminates mTLS in front of an application and passes identity in an internal header, that header must be generated by a trusted component and impossible for external clients to spoof. Never rely on `X-Client-Cert` or `X-User` supplied by a client request to grant permissions.

### 8.3. Forwarded headers and spoofing

After TLS termination, a backend may see `http://internal-service` even though the external client used HTTPS. Some frameworks use `Forwarded` or `X-Forwarded-Proto` to construct URLs, redirects, OAuth callbacks, and Secure cookie flags.

Danger arises when a client injects:

~~~http
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example.test
~~~

and the backend trusts it blindly. The gateway must **strip/overwrite forwarding headers sent by untrusted clients**, and the backend must trust only an explicit proxy chain allowlist. In OAuth/OIDC, `redirect_uri` must be strictly validated against registered values at the AS, never assembled from untrusted headers.

### 8.4. Never log bearer headers at TLS termination points

Gateways and APMs frequently log URLs, headers, bodies, and errors. Because TLS is decrypted at the gateway, tokens can easily enter logs:

~~~text
UNSAFE: Authorization: Bearer eyJhbGciOi...
UNSAFE: POST /oauth2/token body=refresh_token=...
~~~

Redact `Authorization`, `Cookie`, `Set-Cookie`, `client_secret`, `code`, `code_verifier`, `access_token`, `refresh_token`, client assertions, and other credentials at **every** hop. TLS cannot protect a token after software writes it to a log file.

## 9. OAuth endpoints: which connections must be protected?

| Connection | Credentials / Sensitive Data | Primary Requirements |
| --- | --- | --- |
| Browser/client → **authorization endpoint** | Authorization code, session cookie, state, PKCE challenge, user login | HTTPS and origin/redirect validation; protect cookies/sessions |
| Client → **token endpoint** | Authorization code, PKCE verifier, client credentials, refresh token; token response | Mandatory TLS + cert validation, trusted endpoint, no body logging |
| Client → **resource server** | Bearer access token, business data | HTTPS, exact host, JWT/introspection + audience/scope/ACL |
| RS → **JWKS endpoint** | Public keys for JWT verification | HTTPS + cert validation; issuer/JWKS source pinning; cache/rotation |
| RS → **introspection endpoint** | Access token to introspect and RS client credentials | HTTPS + cert validation, RS authentication, fail closed |
| Client → **revocation endpoint** | Refresh/access tokens and client authentication | HTTPS + cert validation; no token leakage in URL/logs |
| RP ↔ **OIDC provider** | Discovery, authorization response, ID token, logout notifications | Trusted metadata, HTTPS, separate token/signature/issuer/audience checks |
| AS ↔ **storage/HSM/KMS** | Grant/token state, signing operations, key/secret material | Protected channel and architectural identity; never leak private keys |

### 9.1. A token endpoint with a valid certificate but the wrong URL is still dangerous

Suppose an application reads a token URL from user input:

~~~text
Configured destination = userInput.tokenEndpoint
User supplies           = https://lookalike-auth.example/collect
TLS cert                = valid for lookalike-auth.example
~~~

TLS may be **completely valid for the attacker's hostname**, yet the application still sends refresh tokens or client secrets **to the wrong endpoint**. Pin approved AS/token endpoints per issuer/tenant/client registration; prevent SSRF and never let an attacker dictate the token destination.

The same applies to `jku`/`x5u` in unverified JOSE headers: an HTTPS URL with a valid certificate **does not prove** the keys hosted at that URL are authorized to verify tokens for the issuer trusted by the resource server.

### 9.2. Redirects and HTTP downgrades

When sending `Authorization: Bearer ...`, clients **should not automatically follow redirects to other hosts with credentials attached**. Even when HTTP libraries strip `Authorization` on cross-origin redirects, applications should configure explicit redirect policies:

- Never allow redirects from HTTPS to HTTP carrying tokens.
- Never forward bearer tokens, refresh tokens, or client secrets to untrusted origins or hosts.
- Token endpoints should use fixed URLs and **never auto-follow redirects** elsewhere while sending credentials.
- If a system changes hostnames, update metadata/endpoints and trust configuration cleanly instead of relying on credential-bearing redirects.

Never put access tokens in query strings to "avoid losing the Authorization header" during redirects. URLs can be recorded in browser history, reverse proxies, analytics, `Referer`, and elsewhere.

### 9.3. HSTS, Secure cookies, and browsers

**HTTP Strict Transport Security (HSTS)** instructs browsers to use HTTPS exclusively for a configured origin after receiving the header securely; HSTS **does not replace certificate validation** and does not automatically give Java HTTP clients browser-equivalent policies.

For browser sessions/cookies:

- Set `Secure` so cookies are not sent over HTTP.
- Set `HttpOnly` when cookies do not need to be read by JavaScript.
- Configure `SameSite` and CSRF defenses properly because cookies can be sent automatically.
- Mitigate XSS, risky browser storage of tokens, and misconfigured CORS.

**Session cookies are a different credential from bearer headers**, even though both can be stolen. Switching to cookies solves nothing if the application skips CSRF defense, session expiration, and resource-level authorization.

## 10. Server-authenticated TLS and mutual TLS are not the same

In standard HTTPS, the **client verifies the server's certificate**. In **mutual TLS (mTLS)**, the server also requests and verifies the **client's certificate**, which can serve as the basis for workload or client identity.

~~~mermaid
flowchart LR
    A["OAuth Client"] -->|"Server-auth TLS: client verifies server certificate"| B["Authorization/Resource Server"]
    C["OAuth Client with private key + cert"] -->|"mTLS: both sides verify peer certificate"| D["Authorization/Resource Server"]
    D --> E["Token binding/policy must be checked separately"]
~~~

| Type | Server Authenticated? | Client Authenticated by Cert? | Token Automatically Sender-Constrained? |
| --- | --- | --- | --- |
| Standard TLS | Yes, if client validates cert properly | Not required | **No** |
| mTLS between client and AS | Yes | Yes, if AS validates client cert | **Not necessarily**; depends on token issuance profile/binding |
| mTLS between client and RS | Yes | Yes, if RS validates client cert | **Not necessarily**; must verify access token ↔ cert binding |
| Service mesh mTLS | Peer identity between workloads if configured properly | At mesh/proxy layer | Does not automatically bind OAuth token to end-user/client cert |

### 10.1. mTLS client authentication at the token endpoint

RFC 8705 specifies mutual TLS usage for OAuth 2.0, including client authentication and certificate-bound access tokens. When an AS uses mTLS client authentication, it must verify the client certificate under the registered method/profile (PKI-based or self-signed client certificate method per RFC), along with client identity and policy.

Merely "receiving a certificate from the client" is not enough: the server must verify proof of private key possession in the mTLS handshake, validate the chain or registered certificate identifier, and map it to the exact OAuth client. **Never** trust an arbitrary `client_cert` header/body value instead of the verified TLS peer certificate at the trust boundary.

### 10.2. Certificate-bound access tokens under RFC 8705

The AS may issue an access token bound to the client's certificate. In a JWT access token, the profile can represent this binding in the `cnf` claim:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "service-inventory",
  "aud": ["inventory-api"],
  "scope": "inventory.read",
  "exp": 1795400300,
  "cnf": {
    "x5t#S256": "<base64url-encoded-certificate-thumbprint>"
  }
}
~~~

`x5t#S256` in the example is the Base64url-encoded SHA-256 thumbprint of the DER-encoded client certificate per profile; it is **not** an arbitrary header value sent by the client.

When the RS receives a certificate-bound access token:

1. Validate the JWT access token or opaque introspection from the trusted issuer/AS; check `aud`, `exp`, scope, and permissions.
2. Verify the mTLS connection and the **actual client certificate presented** over that trusted connection.
3. Compute the certificate thumbprint / read binding metadata per profile and match it against the access token's `cnf`.
4. Reject if the token is valid yet the client sends no certificate or presents a **different** certificate from the bound one.

Such a token cannot be replayed merely by copying the bearer string unless the attacker also possesses the matching private key and certificate. However, **the token still requires proper TTL and audience validation**; a legitimate client holding the key must not be able to use a token issued for API A at API B.

### 10.3. When TLS termination breaks binding

If an ingress terminates mTLS, the backend does not directly observe the peer certificate. Some architectures pass identity or certificate fingerprints via internal headers, which are trustworthy only when:

- The ingress **actually verified the mTLS client certificate**, rather than accepting a self-asserted PEM.
- The header is generated by the ingress and **overwrites** any same-named header from the client.
- The ingress → backend connection has strong authentication/integrity (e.g., mTLS), and the backend trusts only approved ingresses.
- The backend can verify that the forwarded certificate identity belongs to **the exact request and exact token binding**.

Never allow an external HTTP client to send:

~~~http
X-Client-Cert-Thumbprint: <arbitrary-value>
~~~

and accept that header to "satisfy" `cnf`. That is a critical trust-boundary vulnerability.

### 10.4. Comparison with DPoP

DPoP (RFC 9449) uses an HTTP-layer signed proof to demonstrate possession of a private key bound to the access token. **DPoP does not require mTLS**, yet it still requires TLS server authentication when sending tokens to the AS/RS and verifying `htu`, `htm`, `iat`, `jti`/nonce, `ath`, and key binding per profile.

| Mechanism | Binds Token To | Proof Location | Key Dependencies |
| --- | --- | --- | --- |
| Standard bearer token | No sender binding | Token presentation only | Leaked token can be copied/replayed |
| mTLS certificate-bound | Client certificate / private key | TLS handshake | TLS termination and cert binding must align |
| DPoP-bound token | DPoP proof public key | DPoP HTTP header / JWS proof | RS/AS must enforce replay protection and request binding |

TLS, mTLS, and DPoP must not be conflated into "turning on HTTPS equals proof-of-possession." HTTPS with a valid server certificate **is only the baseline requirement** for safely transporting credentials.

## 11. Java/Spring: using certificate validation safely

In Java, most applications rely on the JVM truststore and default TLS implementation to verify HTTPS servers. The safe approach is to **preserve default verification**, configure valid trust anchors and endpoints, and add proper mTLS policies if required. **Never implement an `X509TrustManager` that accepts all certificates or a `HostnameVerifier` that always returns `true`.**

### 11.1. Java HttpClient: HTTPS connections with the default truststore

Java 17+ example fetching JWKS from a governed endpoint:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class TrustedJwksClient {

    public static String fetchJwks() throws Exception {
        URI jwksUri =
                URI.create("https://auth.example.test/oauth2/jwks");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(jwksUri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Trusted JWKS endpoint is unavailable");
        }
        return response.body();
    }
}
~~~

**Security highlights of this example:**

- The URL `https://auth.example.test/oauth2/jwks` is pinned in configuration, **not** taken from a `jku` field in an unverified JWT.
- `java.net.http.HttpClient` uses the runtime's default TLS/HTTPS certificate validation, including endpoint identification checks in standard mode, as long as the application does not override it with an insecure TLS configuration.
- Automatic redirects are disabled so a response from a trusted endpoint cannot silently redirect the client elsewhere.
- Connect and request timeouts prevent hanging indefinitely.

**Fetching JWKS over valid HTTPS is not enough by itself:** the resource server must still bind JWKS to the right issuer and algorithm policy, handle caching/rotation, `kid`, signature validation, `iss`, `aud`, `exp`, and scope. In practice, use a framework-supported JWT/JWK decoder rather than writing a custom JWS verifier.

### 11.2. Spring Security Resource Server with a trusted issuer

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

When `issuer-uri` is configured, Spring Security can use issuer metadata to locate JWKS through framework-supported mechanisms. Discovery/JWKS requests act as a **TLS client** and must validate the server certificate. If the AS uses a private CA, configure an appropriate truststore rather than installing `trust-all`.

**Note:** Configuring `issuer-uri` does not automatically enforce audience checks. The resource server must also validate the API's expected `aud`, timestamps, scope, and business permissions. In multi-issuer systems, permit only registered/controlled issuers; never let an unverified `iss` trigger calls to an unauthorized URL.

### 11.3. Spring RestClient with a hardened JDK HttpClient

Example using Spring Framework 6.1+:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class OrdersApiClientFactory {

    public static RestClient create() {
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory requestFactory =
                new JdkClientHttpRequestFactory(httpClient);

        return RestClient.builder()
                .baseUrl("https://orders.example.test")
                .requestFactory(requestFactory)
                .build();
    }
}
~~~

Usage:

~~~java
String response = ordersClient.get()
        .uri("/v1/orders")
        .headers(h -> h.setBearerAuth(validatedAccessToken))
        .retrieve()
        .body(String.class);
~~~

The `validatedAccessToken` variable holds a credential retrieved and managed safely by a token manager, **never a hardcoded string**; the client must ensure the token targets `orders-api` with the proper scope. Because `setBearerAuth` transmits the token on the request, never let callers alter `baseUrl` to an arbitrary host or forward tokens across cross-origin redirects. Always verify behavior for your specific Spring and HTTP client versions, as request factories and frameworks differ in timeout and redirect defaults.

### 11.4. Custom truststore for private CAs

For internal environments using an enterprise CA, create a PKCS#12 truststore containing only the CAs the application is authorized to trust. Illustrative Java code:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class EnterpriseTls {

    public static SSLContext create(
            Path truststorePath,
            char[] truststorePassword) throws Exception {

        KeyStore trustedCAs = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(truststorePath)) {
            trustedCAs.load(in, truststorePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustedCAs);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), null);
        return context;
    }
}
~~~

Configuration:

~~~java
SSLContext context = EnterpriseTls.create(
        Path.of("/secure/config/company-truststore.p12"),
        truststorePasswordFromSecretManager);

HttpClient client = HttpClient.newBuilder()
        .sslContext(context)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(5))
        .build();
~~~

This builds a **server-auth TLS client** with a dedicated truststore. No code disables trust chain verification. Hostname verification must still be preserved by the HTTPS client: **never** set system properties that disable endpoint identification or configure `SSLParameters` to turn off hostname verification. Paths, passwords, and CAs used here must be provisioned via protected configuration or a secret manager.

**Important operational detail:** Passing a custom truststore to `TrustManagerFactory` means trusted CAs may include **only** those inside that truststore instead of automatically merging with default public CAs. If the application must call public endpoints as well, design separate truststores/HTTP clients per endpoint group rather than dumping every CA into one overly broad store.

### 11.5. Adding a client certificate for mTLS (without disabling server verification)

An mTLS client needs both a **client private key + certificate chain** to present to the server and a **truststore** to verify the server. Example:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTlsFactory {

    public static SSLContext create(
            Path clientIdentityP12,
            char[] clientKeyPassword,
            Path serverTruststoreP12,
            char[] truststorePassword) throws Exception {

        KeyStore clientIdentity = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(clientIdentityP12)) {
            clientIdentity.load(in, clientKeyPassword);
        }
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientIdentity, clientKeyPassword);

        KeyStore trustedServers = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(serverTruststoreP12)) {
            trustedServers.load(in, truststorePassword);
        }
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustedServers);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
                kmf.getKeyManagers(),
                tmf.getTrustManagers(),
                null);
        return context;
    }
}
~~~

Use this `SSLContext` with an HTTPS client enforcing standard hostname verification. Client private keys/certificates must be provisioned by managed PKI/workload identity and never committed to repositories. Passwords for private keys and truststores must come from a secret manager or equivalent mechanism, with strict file read permissions on PKCS#12 files.

If an mTLS client certificate is reissued while a token is still valid, **certificate-bound access tokens may need to be reissued**, because the thumbprint binds to the old certificate. Coordinate certificate rotation with token refresh/re-issuance; never allow the verifier to skip matching `cnf` simply because the certificate rotated.

### 11.6. Anti-patterns to eliminate in code review

~~~java
// DO NOT DEPLOY: security anti-pattern illustration
HostnameVerifier unsafe = (hostname, session) -> true;
// Or an X509TrustManager with an empty checkServerTrusted(...) method.
// Or setting global properties to disable HTTPS hostname verification.
~~~

These are **patterns to detect and remove**, not usable sample code. Both "trust all certificates" and "accept any hostname" disable core parts of TLS authentication. If a self-signed test certificate fails, import the test CA cleanly into a **test-only** truststore and issue certs with valid SANs—never add "temporary" bypasses that leak into production.

## 12. Inspecting connections with CLI tools without leaking tokens

Command-line tools help diagnose chains, SANs, and TLS handshakes before attempting to send credentials. Use test endpoints and never paste real bearer tokens into terminal history or support tickets.

### 12.1. OpenSSL to inspect hostname and chain

~~~bash
openssl s_client \
  -connect auth.example.test:443 \
  -servername auth.example.test \
  -verify_hostname auth.example.test \
  -verify_return_error
~~~

If using a private CA, supply the approved CA bundle:

~~~bash
openssl s_client \
  -connect auth.example.test:443 \
  -servername auth.example.test \
  -verify_hostname auth.example.test \
  -verify_return_error \
  -CAfile company-root-ca.pem
~~~

Note: without proper verification flags, `openssl s_client` may still establish a connection **even when certificate validation fails** for debugging convenience. Hence "it connected" does not mean the certificate is valid. Check the verification output, SANs, chain, and retest in the **actual Java runtime**, since OpenSSL and JSSE can use different truststores and policies.

### 12.2. curl verifying an endpoint with the right CA

~~~bash
curl --cacert company-root-ca.pem \
  --fail-with-body \
  --max-time 10 \
  https://auth.example.test/.well-known/openid-configuration
~~~

Use discovery URLs only if they belong to an approved issuer. Never use `curl -k`/`--insecure` to send client secrets, RTs, or access tokens over a connection with certificate validation disabled. If `curl` succeeds while Java fails, inspect CA stores, hostname verification, proxies, SNI, TLS versions, and the deployment environment—**never immediately conclude Java has a security bug**.

### 12.3. Inspecting a truststore without exporting private keys

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore company-truststore.p12
~~~

`keytool` will prompt for a password. Never pass passwords directly on the command line where they enter shell history or process listings. When inspecting leaf certificates, you can examine SANs, validity, and issuer without exporting secrets; private keys must remain protected.

### 12.4. Expected verification outcomes

1. Certificate is within `notBefore`–`notAfter` and chains up to the right trust anchor.
2. SAN contains the exact hostname of **the URL the application calls**.
3. Client negotiated a policy-compliant TLS version and cipher suite.
4. No HTTP downgrade or unexpected redirect to another host occurred.
5. The proxy/backend chain is protected as designed, not just the outer hop.
6. No raw tokens appear in command history, logs, or diagnostic output.

## 13. Operating certificate rotation and PKI incidents

Certificates and CAs have lifecycles independent of OAuth access/refresh tokens. A JWT-issuing system may run the same AS for years while TLS leaf certificates rotate every few months under PKI policy.

### 13.1. Normal rotation planning

1. Monitor `notAfter` and alert early before expiration; maintain an inventory across AS, JWKS, introspection, revocation, gateways, and service meshes.
2. Issue new certificates with **proper SANs, EKUs, chains, and algorithms** for each endpoint.
3. When rotating intermediate or root CAs, distribute the new trust anchor **via governed administrative channels** before switching servers to the new chain, allowing an overlap period if policy permits.
4. Deploy new certs/chains and private keys safely; avoid leaking private keys in logs, artifacts, or container image layers.
5. Verify certificate validation from **actual clients** (Java runtime, service mesh, mobile, proxies) before and after cutover.
6. Retiring/removing old certs and trust anchors on schedule; never keep expired or legacy CAs indefinitely "just to avoid errors."

### 13.2. Root CA compromise differs from leaf expiration

For routine leaf certificate expiration, renew and deploy a new certificate. If a **leaf or CA private key is compromised**, revoke certificates, rotate keys, update truststores, audit logs, and initiate incident response. During any suspected MITM window, assume **credentials may have been exposed**, including RTs, client secrets, and bearer ATs; token rotation/revocation must be handled separately, because fixing a TLS cert **does not invalidate stolen token copies**.

If an internal CA is compromised, merely reissuing leaf certs from **that same CA** is insufficient; trust anchors and full-chain trust must be re-evaluated. Replacing a CA may also impact mTLS workloads and TLS-bound tokens, requiring coordination across AS, RS, service mesh, and clients.

### 13.3. Never "fail open" when a certificate expires

When an AS certificate expires or has a hostname mismatch, clients must **stop sending tokens/secrets** and emit credential-free operational alerts. Never deploy a `trust-all` exception in a failing production environment as a "temporary workaround." To maintain availability, fail over to a pre-approved backup endpoint/certificate with matching trust, issuer, and redirect policies.

### 13.4. Safe observability

Monitor:

- Expiration dates, issuing CA, public certificate fingerprints (never private keys), chain health, and hostname coverage.
- Rates of TLS handshake failures, unknown CAs, expired certificates, name mismatches, and protocol/cipher negotiation failures.
- Counts of TLS/mTLS client-auth failures per workload/service, without putting raw tokens into metric labels.
- Trusted JWKS fetch error rates, introspection timeouts, and token endpoint failures, separating TLS errors from invalid-token errors.
- Readiness of certificate rotation automation, secret delivery, and truststore reloads.

When certificate validation fails, log a **non-sensitive reason code** alongside endpoint ID and correlation ID. Never log full HTTP headers, RTs, token responses, client private keys, or truststore passwords while debugging.

## 14. Diagnosing the right error layer: TLS vs. OAuth token validation

When a call to `orders-api` or `/oauth2/token` fails, determine whether the request completed the TLS handshake first. Not every failure is `401 invalid_token`.

| Symptom | Typical Error Layer | Correct Remediation |
| --- | --- | --- |
| `SSLHandshakeException: PKIX path building failed` | Cannot build chain to a trusted CA | Verify cert chain, intermediates, and environment truststore |
| `No subject alternative DNS name matching ...` | Certificate SAN does not match hostname | Issue/deploy cert with matching SAN; check URL/SNI |
| Certificate expired / not yet valid | Outside validity window or clock skew | Renew cert and sync clocks; never disable validation |
| Handshake fails to negotiate common protocol/cipher | TLS policy/version/cipher mismatch | Align TLS 1.2/1.3 settings on both sides |
| mTLS client certificate required/unknown | Server requires client cert, client lacks one or cert is untrusted | Verify client identity, cert chain, EKU, and AS registration |
| HTTP `401` with `invalid_token` | HTTP reached RS; access token is invalid | Check issuer, audience, signature/introspection, expiry, profile |
| HTTP `403` with `insufficient_scope` | Token may be valid, yet lacks required permission | Request proper scopes or fix policy; never disable TLS |
| HTTP `429` or `5xx` at token endpoint | Quota or AS/proxy outage beyond TLS | Follow retry/grant policy; never blindly retry single-use credentials |
| JWKS fetch error | Cannot fetch keys from trusted endpoint | Check truststore, hostname, network, and JWKS cache/rotation |
| Introspection timeout/TLS failure | RS cannot verify opaque token | Fail closed; never default to `active:true` |

### 14.1. "Our cert looks fine" may not be enough

If an operator opens `https://auth.example.test` on a laptop and the browser shows a secure padlock, a Java Pod in production might still reject the endpoint:

- Laptop and Pod may use **different truststores**.
- The Pod may run an older Java runtime, lack intermediates/private roots, or route through different DNS/proxies.
- A load balancer may route to **one node** that missed certificate deployment.
- The Java URL may use an IP or alias differing from the hostname tested in the browser.
- An mTLS ingress/server may demand a client certificate while the browser only tested server authentication.

Always test from the **exact target environment and HTTP/TLS client library**. Never accept an empty `TrustManager` or global trust-all flag as a "quick fix."

### 14.2. Never turn TLS errors into insecure fallback paths

Certificate validation failures must never cause an application to automatically:

1. Retry over `http://...` with the same tokens/secrets.
2. Forward credentials to another host via an unapproved server redirect.
3. Download a CA certificate from the failing URL and add it to the truststore.
4. Disable hostname verification just for the "problematic endpoint."
5. Treat an opaque token as `active:true` or a JWT as valid merely because JWKS/introspection is unreachable.

**Fail closed** means denying access whenever trusted authentication proof is unavailable. The system may return an appropriate operational error rather than 401 when the AS is unreachable, yet it must never equate a TLS failure with successful authentication.

## 15. Negative and integration test suite for TLS/certificates

Set up a test environment with dedicated CAs and certificates. Each test should observe **handshake outcomes, whether credentials were transmitted, which HTTP requests reached the backend, and token state**—not merely exception types. Never disable TLS verification in production to simulate an attacker.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | HTTPS endpoint with valid chain, SAN, and validity dates | Connection succeeds; HTTP request proceeds |
| T02 | Self-signed leaf cert absent from truststore | TLS client rejects before sending token |
| T03 | Missing/unbuildable intermediate CA not held by client | TLS client rejects; fix chain instead of trust-all |
| T04 | Disallowed Root CA | Reject; never auto-import server-supplied CA |
| T05 | Cert has `DNS:auth.example.test` only while URL is `orders.example.test` | Reject hostname mismatch |
| T06 | URL uses IP while cert only has DNS SAN | Reject when matching IP SAN is missing |
| T07 | Wildcard `*.example.test` used for `deep.api.example.test` | Reject per hostname verifier |
| T08 | Certificate past `notAfter` | TLS handshake/certificate validation fails |
| T09 | Certificate prior to `notBefore` | Reject |
| T10 | Cert EKU/key usage invalid for server auth | Reject per PKIX/TLS policy |
| T11 | Chain uses policy-prohibited weak algorithm/key | Reject |
| T12 | Revoked cert with revocation checking enabled and reliable data | Reject per revocation policy |
| T13 | OCSP/CRL responder unavailable | Matches designed fail-mode; never trust-all |
| T14 | Non-overlapping TLS version/cipher | Connection fails; no HTTP fallback |
| T15 | Proxy returns wrong cert due to SNI or unrotated node | Caught by hostname/chain check; no credentials sent |
| T16 | `POST /oauth2/token` sent over HTTP or HTTPS downgrade | Blocked by client/policy; no RT/client secret sent |
| T17 | Token endpoint returns 302 to unknown host | Never automatically send tokens/credentials to unknown host |
| T18 | JWKS URL from attacker `jku` has a valid TLS cert | Not fetched because key source is untrusted |
| T19 | OAuth metadata `token_endpoint` advertised by unapproved issuer | Do not trust URL automatically; reject per trust policy |
| T20 | Gateway TLS is valid while gateway → backend uses policy-violating HTTP | Caught in configuration/internal testing |
| T21 | Client spoofs `X-Forwarded-Proto` or `X-Client-Cert` | Ingress strips/overwrites; backend ignores spoofed headers |
| T22 | mTLS client missing certificate on mandatory endpoint | Reject client authentication |
| T23 | mTLS client presents cert outside allowed CA/identity | Reject |
| T24 | Valid mTLS cert while access token `cnf` binds a different cert | RS rejects token |
| T25 | Client owns valid cert yet token `aud` targets another API | RS rejects on audience |
| T26 | Validly signed DPoP token/proof against spoofed HTTPS server cert | Client rejects TLS peer and sends no credentials |
| T27 | TLS 1.3 early-data request capable of mutating grants at `/token` | Endpoint refuses replayable early data per policy |
| T28 | Gateway accidentally enables `Authorization` header logging | Redaction tests confirm zero token leakage |
| T29 | New private CA deployed to truststore before leaf rotation | Connections remain valid across planned rotation overlap |
| T30 | Legacy private CA removed per policy | Untrusted certs/chains are rejected |
| T31 | New AS cert deployed while old JWT signing key and token remain valid | Do not confuse TLS cert rotation with JWT token/key revocation |
| T32 | Introspection TLS failure | RS denies access for unverified opaque tokens |

### 15.1. Negative tests must pair with positive tests

If every request fails because of broken DNS or routing, a "wrong-hostname cert is rejected" case proves nothing about hostname verification. To test properly:

1. A **valid cert chain with matching SAN** must connect successfully.
2. The same chain/issuer with a **mismatched SAN** must be rejected.
3. The same SAN under a CA **absent from the truststore** must be rejected.
4. Adding the right CA via trusted configuration makes valid requests succeed **without disabling verification**.
5. The client receiving the response must still validate issuer, token profile, scope, and audience at the OAuth layer; TLS success does not guarantee valid tokens.

Use mock AS/RS/certs in the test harness to simulate scenarios; never run live MITM tests with production credentials. For mTLS binding tests, issue separate certificates to Client A and Client B, and present an access token bound to A over a connection presenting B's certificate to confirm rejection.

### 15.2. Test every hop

In architectures with ingress, gateways, mesh sidecars, and multiple APIs, verify:

- Client → gateway: certificate for the public hostname.
- Gateway → backend: internal certificate identity, trust anchors, and re-encryption.
- Resource server → AS: TLS when fetching discovery/JWKS/introspection.
- AS → HSM/KMS/database: connections per infrastructure policy.
- Native/mobile apps → AS: platform truststores/PKI and certificate rotation handling.

Testing solely with a laptop browser is insufficient to verify that TLS on **machine-to-machine connections** protects RTs and client secrets.

## 16. Four analytical scenarios

### Scenario A: Developer disables certificate verification to call an internal AS

A Java app calls `https://auth.internal.example.test/oauth2/token` and hits `PKIX path building failed` because the internal CA is missing from the container's truststore. A developer adds an accept-all `TrustManager` and deploys it to staging, then production.

**Issue:** Anyone able to hijack DNS/proxies or intercept traffic can impersonate the endpoint and harvest client secrets/RTs, even though the URL still starts with `https://`.

**Remediation:** Issue a cert with the right SAN hostname, deploy the complete chain, distribute the private CA trust anchor through governed processes, and verify in the real Java runtime. Remove all trust-all code and add negative tests for untrusted CAs and mismatched SANs.

### Scenario B: Gateway uses HTTPS, yet backend sees tokens over HTTP

Users call `https://orders.example.test`. The gateway terminates TLS and forwards plaintext HTTP over the Pod network to `orders-service`. A component on the internal network sniffs traffic, steals `Authorization: Bearer ...`, and replays the token.

**Issue:** TLS only protected the client–gateway leg. The internal network boundary may be insufficiently secure under the threat model.

**Remediation:** Enforce TLS/mTLS between gateway and backend or an equivalent verified safeguard; manage workload identities, block spoofed forwarding headers, and keep validating issuer/audience/scope/ACL, TTLs, and revocation at the RS.

### Scenario C: Valid HTTPS endpoint controlled by an attacker

An unverified JWT contains `jku=https://attacker.example.test/jwks.json`. The resource server fetches JWKS from that URL because the HTTPS cert is valid, and uses the attacker's key to "verify" the token.

**Issue:** Certificate validation authenticated **`attacker.example.test`**, not authority to sign tokens for `https://auth.example.test`. This is **trust source confusion**, not a TLS failure.

**Remediation:** Bind JWKS exclusively to approved issuers, fetch metadata over trusted channels, and reject arbitrary URLs from tokens. After verifying signatures, still validate `iss`, `aud`, `exp`, and permissions.

### Scenario D: mTLS cert rotated while token remains bound to old cert

Service `inventory-worker` holds an access token containing `cnf.x5t#S256` for its old client certificate. PKI rotates the certificate and private key; the service keeps using the old access token while presenting the new cert to `inventory-api`.

**Issue:** The TLS handshake succeeds with the new cert, yet the token binding mismatches; the RS must reject the old token. Skipping `cnf` validation to "recover the service" breaks sender constraint enforcement.

**Remediation:** Coordinate certificate rotation with access-token re-issuance, key caches by binding identity, wait out old cert/context lifecycles per policy or revoke appropriately, and never revert to bearer semantics when certs rotate.

## 17. Deployment checklist and self-check questions

### 17.1. Pre-production checklist

1. **Endpoint pinning:** Are AS, token/introspection/revocation, JWKS, and API endpoints sourced from trusted config/issuers rather than unvalidated input?
2. **HTTPS across all hops:** Are credentials protected across client → gateway → service → AS, including internal links per threat model?
3. **TLS policy:** Are modern TLS 1.3/1.2 settings and ciphers/keys enforced, with HTTP downgrades blocked?
4. **Trust anchors:** Do Java/client runtimes use approved public/private CAs with strict dev/test/prod separation?
5. **Certificate validation:** Are chains, SAN hostnames, validity periods, EKU/key usage, algorithms, and revocation checked per policy?
6. **Zero bypasses:** Is the codebase/config free of `trust-all`, `HostnameVerifier=true`, `curl -k` in production flows, or validation-disabling flags?
7. **Proxy/service mesh:** Are TLS termination/re-encryption and forwarding headers governed, with spoofed client headers stripped?
8. **OAuth token policy:** After TLS succeeds, do APIs still validate JWT/JWKS or opaque introspection, issuer, audience, scope, expiry, and ACLs?
9. **mTLS binding:** If using certificate-bound access tokens, do AS/RS verify the certificate and `cnf`, even when an ingress terminates mTLS?
10. **Redirects/0-RTT:** Are credentials blocked from cross-host redirects and HTTP downgrades; do token-changing endpoints refuse replayable early data?
11. **Rotation and incidents:** Are expiration alerts, controlled trust-anchor overlap, and key/CA compromise plus exposed-token playbooks in place?
12. **Testing/observability:** Do tests cover wrong SAN/CA/expired certs, gateway-backend hops, AS/JWKS/introspection, mTLS mismatches, and token redaction?

### 17.2. Self-check questions

**1. HTTPS connects successfully, yet the client skips hostname checking. Are tokens safe in transit?**

Not adequately. A valid certificate for **a different name** can be presented on a misdirected connection if hostname verification is disabled; clients must validate both the certificate chain **and** the expected hostname/SAN.

**2. If a JWT is validly signed, can the access token be sent over HTTP?**

No. A signature protects integrity and issuer authenticity; it does not hide the token from network eavesdroppers. A copied bearer token can be replayed while still valid.

**3. If a JWKS URL uses HTTPS with a valid certificate, can all public keys inside it be trusted?**

No. JWKS must belong to an **approved issuer** with securely established trust configuration. HTTPS only authenticates the target endpoint; it never authorizes an attacker-chosen URL to serve trusted JWT signing keys.

**4. The API Gateway uses HTTPS, yet sends the `Authorization` header over HTTP to the backend. Is the token guaranteed to be protected?**

No. Protection is hop-by-hop. Internal hops must be evaluated and secured using TLS/mTLS or equivalent safeguards.

**5. Is a valid mTLS client certificate enough to let a client use any access token?**

No. For certificate-bound tokens, the RS must verify that `cnf` matches the presented certificate, while also verifying issuer, audience, expiry, scope, and business permissions.

**6. Does rotating the server's TLS certificate immediately invalidate every JWT issued by that server?**

No. TLS certificates and JWT signing keys/claims have separate lifecycles. JWTs expire or get revoked according to their own `exp`/revocation/trust policies.

**7. Is TLS 1.3 0-RTT safe by default for a POST exchanging a refresh token?**

No. Early data carries replay risks; token-changing endpoints must enforce policies rejecting replayable data or protect strictly per protocol, in addition to single-use/rotation logic.

**8. The AS uses a private CA and the Java app reports a PKIX path failure. What is the right solution?**

Verify the chain, SAN, and CA, and configure a governed dedicated truststore; never create an `X509TrustManager` that skips validation.

## Referenced standards

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 and handshake/early-data properties.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): versions, ciphers, and policies for secure TLS usage.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): PKIX certification paths and certificate/CRL validation.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): service identity verification, SAN, and modern hostname matching rules.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470): handling replay risks when using TLS early data with HTTP.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/client/RS and requirements to protect token endpoints/credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token transport, token disclosure risks, and TLS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security BCP.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth and certificate thumbprint `cnf`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens via DPoP.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): JWT validation and opaque token state.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, truststores/keystores, and TLS in Java.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer/JWKS configuration and JWT validation.

**Key takeaway:** **TLS protects the channel and certificate validation verifies the endpoint the application is talking to**, while JWT/introspection checks the token and authorization decides access rights. A system running HTTPS that accepts all certificates, disables hostname verification, loads JWKS from untrusted URLs, or leaves internal hops unprotected can still leak bearer and refresh tokens. Secure design requires **standards-compliant TLS + chain/SAN validation + trusted endpoint/JWKS sources + token/claims validation + secret and certificate rotation management**, and when using mTLS-bound tokens, validating the binding between the token and the **actual client certificate** on a verified connection.
