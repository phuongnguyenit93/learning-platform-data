# Protecting TLS in transit

## Learning objectives

After this lesson, you will be able to:

- Explain why **Transport Layer Security (TLS)** is a mandatory protection layer when transmitting **access tokens, refresh tokens, authorization codes**, and OAuth 2.0 credentials.
- Understand the **confidentiality, integrity, and server authentication** provided by TLS, and distinguish them from JWT signatures, API authorization, and token confidentiality after reaching the destination.
- Describe which connections require HTTPS/TLS in the **client – Authorization Server – Resource Server** flow, including when an **API gateway, reverse proxy, load balancer**, or service mesh is present.
- Recognize dangerous errors such as sending Bearer tokens over HTTP, disabling certificate/hostname verification, redirecting down to HTTP, leaking tokens in URLs, and misconfiguring TLS termination.
- Distinguish **one-way TLS** from **mutual TLS (mTLS)** and understand when certificate-bound access tokens help reduce the risk of token copying.
- Design TLS testing and operational checklists tailored to Java systems and token-protected APIs.

## 1. Why must tokens be protected while traversing the network?

A **Bearer access token** generally operates on the principle that any party holding the token value can attempt to send it to the Resource Server. The API will check the issuer, audience, scope, lifetime, state, and resource permissions, yet **a still-valid token copy** remains valuable to an attacker.

Suppose a client sends:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
~~~

If the request is sent as unencrypted HTTP over a network an attacker can observe, the value in the **Authorization header** can be read or copied. A stolen bearer token can be reused on other requests until it expires, is revoked, or is stopped by sender-binding/business controls.

**TLS** creates a protected channel between the endpoints of a connection. With HTTPS, HTTP runs over a TLS channel. When TLS is properly established and verified:

- **Confidentiality:** passive network eavesdroppers cannot read HTTP contents, including Bearer tokens and responses, merely by inspecting packets.
- **Integrity:** an in-path attacker cannot silently modify HTTP requests/responses within the protected channel without detection by the protocol.
- **Authentication:** the client verifies it is connecting to a server whose identity matches the requested hostname and a trusted certificate chain.

> **Core point:** TLS protects **tokens in transit over a verified connection**. TLS does not verify business permissions, does not expire tokens, and does not prevent token copies from being stolen from browsers, logs, or destination servers.

## 2. Where does TLS fit in OAuth 2.0/OIDC?

A typical system consists of:

- **Client**: web app, native app, backend service, or worker.
- **Authorization Server (AS)**: issues tokens and processes authorization codes/refresh tokens.
- **Resource Server (RS)**: receives access tokens to protect APIs.
- **Identity Provider/OpenID Provider** in an OIDC context: provides appropriate authentication endpoints and claims.

Connections that can carry sensitive data:

| Flow | Sensitive data that may traverse | Protection requirement |
| --- | --- | --- |
| Browser ↔ Authorization endpoint | Session cookies, login state, authorization code in redirects, OIDC parameters. | HTTPS/TLS with correct hostname, secure cookies, redirect validation. |
| Client → Token endpoint | Authorization code, PKCE code_verifier, client authentication, refresh token. | **Mandatory TLS**, server certificate validation, never log request bodies containing secrets. |
| Client → Resource Server | **Access token** in Authorization header and business data. | **HTTPS/TLS**, verify target host/API, prevent token leaks in proxies/logs. |
| RS → Introspection endpoint | Token being queried, RS authentication credentials, and status result. | TLS, authenticate the right endpoint and enforce access policy. |
| Client → Revocation endpoint | Refresh/access token to revoke, client authentication if applicable. | TLS and restricted log data. |
| Service → Service | Access token, user context, sensitive API responses. | TLS or mTLS for relevant hops, plus audience and policy checks. |

Simple diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: HTTPS /authorize and /token
    Note over C,AS: TLS protects code, verifier, client credentials, RT
    AS-->>C: Access token / refresh token per policy
    C->>RS: HTTPS + Authorization: Bearer AT
    Note over C,RS: TLS protects AT on the connection
    RS->>RS: Verify token, audience, scope, resource permissions
    RS-->>C: HTTPS + business response
~~~

**An authorization code is not an access token**, and **refresh tokens must not be sent to business APIs**. Though differing in purpose, both remain sensitive credentials in transit and require TLS protection.

Real deployments may introduce proxies, CDNs, or gateways. In those cases, the single-connection diagram expands into **multiple TLS hops**.

## 3. What does a truly secure HTTPS connection require?

When a client connects to:

~~~text
https://identity.example.test/oauth2/token
~~~

starting the URL with **https://** is only the first step. Client and server must complete a valid TLS handshake, including verifying critical properties.

### 3.1 Certificate chain validation

The server presents its certificate and proof of possession of the corresponding private key. The client validates the certificate chain against a configured **trust store** or trust policy.

If the certificate is self-signed, outside a trusted CA, or has an incomplete/misconfigured chain, the client should **reject the connection** unless a trust anchor has been securely installed through a dedicated governance process.

Never create an **all-trusting TrustManager** just to "fix SSL errors." Doing so means the client can no longer confirm whether it connected to the real Authorization Server or an attacker's server.

### 3.2 Server hostname verification

Even when a certificate belongs to a trusted CA, it must still match the **target hostname** per naming rules.

For example:

~~~text
Intended endpoint: identity.example.test
Certificate valid only for: unrelated.example.test
Conclusion: reject due to hostname mismatch
~~~

Disabling hostname verification enables an attacker to use a valid certificate for **another domain** to deceive the client.

### 3.3 Appropriate protocols and cipher suites

Systems should use modern TLS versions and algorithm configurations supported by the platform. In new systems, **TLS 1.3** is usually preferred; **TLS 1.2** remains usable when properly configured. Never rely on obsolete SSL or legacy TLS versions failing the organization's security baseline.

What matters is not just writing "supports TLS 1.3" in documentation, but ensuring:

- Services never negotiate down to prohibited protocols/ciphers.
- Certificates and private keys are managed properly.
- Clients and servers verify required TLS session properties.
- TLS libraries/runtimes stay patched for security updates.

### 3.4 Reaching the right trusted endpoint

TLS can protect a connection to **an attacker-controlled host** if that host holds a valid certificate for its own domain. Therefore, beyond certificate checks, the client must ensure **token endpoint and Resource Server URLs come from trusted configuration/issuer metadata**, not an arbitrary URL parameter supplied by users or external data.

TLS verifies **"connected to this exact hostname"**; application logic must verify **"this host is the AS/RS authorized to receive credentials."**

## 4. Common HTTPS/TLS failure modes

| Error | Dangerous outcome | Mitigation |
| --- | --- | --- |
| Sending access tokens over **http://**. | Network observers can read tokens and data. | Send bearer tokens only to trusted HTTPS URLs. |
| Disabling certificate validation. | Client can connect to spoofed servers in MITM attacks. | Use a secure trust store, never "trust all." |
| Disabling hostname verification. | Certificates for unrelated hosts are accepted. | Enable and keep hostname/SAN verification active. |
| Redirecting HTTPS down to HTTP with Authorization header. | Credentials may be sent over an unencrypted channel. | Block downgrades and inspect redirects before forwarding credentials. |
| Tokens in URL queries. | Tokens can enter browser history, access logs, Referer, or analytics. | Prefer Authorization header; keep tokens out of URLs. |
| TLS only at the public gateway, unencrypted internal HTTP hop. | Tokens can be read on the network between gateway and backend if untrusted. | Protect every required hop with TLS/mTLS or an assessed equivalent secure channel. |
| Valid server verification, wrong AS. | Secrets/RTs are sent to an endpoint outside the intended issuer. | Validate issuer, discovery metadata, and trusted destination allowlists. |
| Expired certificate, client "temporarily ignores." | Disabling checks tends to persist and breaks the trust model. | Fix certificate lifecycle management and set expiry alerts. |

**There is no "we used HTTPS once so subsequent steps are safe."** Every independent connection to an API, proxy, or service must enforce its corresponding trust boundary.

## 5. Unencrypted HTTP: example of a bearer token incident

Suppose a mobile app calls the Orders API as follows:

~~~http
GET http://orders.example.test/api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_AT
~~~

This is an **anti-pattern for analysis**, not a request to deploy.

On the same public Wi-Fi network, an attacker capable of observing traffic can read the bearer token in HTTP and attempt to reuse it from another device.

Even if the access token is a validly signed JWT, the signature **does not protect token confidentiality**. It helps the RS detect unauthorized JWT modification; it does not stop an attacker from **copying the valid token verbatim**.

A short-lived access token narrows the abuse window, but does not make HTTP safe. Establishing TLS transport is a **preventive control before the token is sent**, not a remediation after exposure.

### Why is an HTTP → HTTPS redirect not enough?

Suppose the client sends a Bearer token in the very first request to **http://** and the server responds:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://orders.example.test/api/orders/123
~~~

The credential **already traveled over HTTP in the first request**, before the client received the redirect. Thus, having the server redirect to HTTPS **does not undo the token's exposure on that first hop**.

Clients must be configured to use HTTPS **from the start**, never sending bearer tokens to an HTTP address in hopes that a redirect will handle security.

## 6. Placing the Bearer token properly in HTTP requests

Per RFC 6750, Bearer access tokens are normally sent via the **Authorization request header**:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
Accept: application/json
~~~

When the corresponding URL is **https://orders.example.test/api/orders/123**, headers and HTTP contents are protected inside the TLS channel between the TLS endpoints.

### Never place tokens in URLs

A query-parameter transport option exists in RFC 6750 for special legacy situations, but is **not recommended** due to leakage risks. In modern designs, avoid:

~~~text
NOT RECOMMENDED:
https://orders.example.test/api/orders?access_token=EXAMPLE_ACCESS_TOKEN
~~~

Even though the URL above uses HTTPS, the query string can appear in:

- Browser history or memory.
- Reverse proxy, gateway, load balancer, or APM logs.
- Analytics reports and error-tracking systems.
- URLs copied, shared, or bookmarked by users.
- Certain Referer contexts or URL-forwarding systems.

**TLS protects transport; it does not scrub tokens from URLs saved by systems receiving the request.**

### Avoid arbitrary Referer, cookies, or custom headers

If the app uses session cookies instead of explicitly sending Authorization headers, cookies must have proper configurations such as **Secure, HttpOnly, SameSite**, alongside CSRF/XSS defenses matching the session model. A **Secure cookie** prevents transmitting cookies over unprotected HTTP under applicable rules, yet does not replace full authentication and authorization.

If an API uses the Authorization header, rely on the standard Bearer profile; avoid inventing ad-hoc token rules across custom headers that gateways cannot govern consistently.

## 7. What does HTTPS/TLS protect, and what does it not?

| Threat | How much does TLS address? | Supplementary controls |
| --- | --- | --- |
| Eavesdropping Bearer tokens in transit | **Yes**, when using a valid, verified TLS connection. | Block HTTP; protect every hop. |
| MITM altering responses/API requests on the same channel | **Yes**, TLS integrity prevents silent tampering. | Verify exact endpoints, keep TLS stacks updated. |
| Sending tokens to a spoofed server with mismatched hostname/cert | **Yes**, if certificate/hostname verification is active. | Trusted endpoint lists, anti-phishing/discovery validation. |
| Token read from localStorage via XSS | **No**. | XSS defenses, CSP, BFF when appropriate, minimize token privileges. |
| Token logged verbatim in gateway access logs | **No**. | Redaction, restrict log access, never store bearer tokens. |
| Destination TLS server is compromised | **No**. | Least privilege, secrets management, intrusion detection, revocation. |
| JWT with bad signature or wrong issuer | **No**. | RS verifies signature, issuer, audience, profile. |
| Validly signed token with overly broad scope | **No**. | Least privilege and per-resource policy. |
| Expired access token or revoked RT | **No**. | Verify exp/nbf, introspection, revocation, session state. |
| Copy of bearer token used over a separate HTTPS connection | **Not prevented automatically**. | Sender-constrained tokens, TTLs, revocation, monitoring. |

### TLS and JWT signatures are two different layers

- **TLS** protects requests/responses **while moving across a connection**.
- **JWS/JWT signature** protects the integrity/authenticity of the **token contents** under the issuer's key; JWS payloads are normally readable.
- **JWE** can encrypt token contents in suitable models/profiles, but never replaces HTTPS.
- **Authorization policy** determines specific operational permissions; it cannot be inferred from TLS or JWT signatures.

When a JWT is protected by TLS, both controls work together: TLS limits network copying of the token, while the JWT signature lets the RS verify the issuer and integrity. Still, the token requires checking **audience, scope, lifetime, and active permissions**.

## 8. TLS termination at the API Gateway: the trust boundary shifts

Many systems do not let clients establish direct TLS connections to Java services. TLS may terminate at a **CDN, ingress controller, reverse proxy, or API gateway**, which then forwards requests to backends.

Example:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / TLS A"| G["API Gateway"]
    G -->|"HTTPS or mTLS / TLS B"| S["Orders Service"]
    S -->|"mTLS / TLS C if needed"| DB["Internal Service"]
~~~

Connections A, B, and C must each be evaluated independently.

### 8.1 TLS termination does not mean end-to-end encryption

At the gateway, HTTP requests may be decrypted for routing, rate limiting, access token validation, or injecting tracing headers. Thus:

1. The gateway can **see the Bearer token in plaintext** once TLS A terminates.
2. If the gateway forwards requests to the backend over unencrypted HTTP, the Bearer token travels in plaintext across the internal network.
3. If the gateway logs all headers, tokens leak into logs even though all external connections used HTTPS.

Treat the gateway as a **component inside the trust boundary**, restricting operational/log access and protecting internal hops.

### 8.2 Internal networks are not automatically trusted

"The backend runs inside a VPC/Kubernetes, so internal HTTP is safe enough" is an assumption that must be analyzed under a threat model, not accepted by default.

In environments with multi-team workloads, compromised nodes, intermediate proxies, overlay networks, or multi-tenancy, an attacker may gain a position to observe internal traffic. If a hop carries tokens/credentials, **TLS/mTLS between gateway and backend** is typically appropriate.

Even with network policies/firewalls, TLS adds confidentiality and network-level endpoint authentication. Network segmentation and TLS address different layers.

### 8.3 How should backends trust headers from a gateway?

A gateway may attach internal headers such as:

~~~text
X-Authenticated-Subject: user-42
X-Forwarded-Proto: https
~~~

Backends **must not trust those headers from direct Internet requests**. If a backend relies on gateway context:

- Block external clients from reaching the backend directly.
- The gateway must strip/overwrite headers that clients could inject.
- The gateway → backend channel must be authenticated/protected per architecture.
- Establish a clear contract for which headers are routing metadata vs. verified identity.
- If the backend verifies access tokens itself, it must still check issuer, audience, scope, and resource permissions.

In particular, **`X-Forwarded-Proto: https` does not prove the client's connection is genuinely secure** if the header can be spoofed. Applications should accept forwarded metadata only from explicitly configured trusted proxies.

## 9. mTLS: authenticating both ends of the connection

**One-way TLS** typically lets the client authenticate the server's identity. **Mutual TLS (mTLS)** adds a requirement for the server to request and verify the client's certificate during the TLS handshake.

In service-to-service communication, mTLS can help:

- Authenticate one workload or service connecting to another by certificate identity.
- Protect data in transit between services.
- Reduce service spoofing risks on internal networks when certificate policies are operated properly.

However, **connection-level mTLS** and **mTLS-bound access tokens** are not synonymous.

### mTLS-bound access tokens in OAuth 2.0

RFC 8705 defines mTLS mechanisms in OAuth 2.0, including client authentication at the AS and **certificate-bound access tokens** in appropriate profiles.

Example of the intent:

~~~text
AS issues an access token to client A, bound to certificate C_A.

API request:
    Access token = AT_A
    TLS client certificate = C_A
    => RS validates token-certificate binding successfully (if other checks pass).

Attacker copies only AT_A without C_A's private key:
    TLS client certificate mismatches / cannot prove possession of key.
    => RS rejects if sender binding is properly enforced.
~~~

Crucially, **the Resource Server must actually verify the binding between the token and the client certificate**, not merely enable TLS. Having mTLS on one connection segment without enforcing token binding allows a copied bearer token to still work over another path.

In gateway-mediated architectures, design who sees the client certificate, who verifies the binding, and whether authentication context passed to backends is trustworthy. Never assume a backend can treat an Internet-supplied client certificate header as proof of mTLS.

### Does DPoP replace TLS?

**DPoP** (RFC 9449) is an application-layer proof-of-possession mechanism that binds tokens to a client key and request under the proper profile. DPoP **does not replace TLS**: proofs and tokens still must traverse a secure HTTPS channel, and the RS must verify the proof, timestamp, method/URI, token binding, and replay defenses per specification.

Both mTLS and DPoP have limits if the **key-holding environment itself** is compromised. They reduce the abuse of **copied token strings alone**, without guaranteeing immunity to all attacks.

## 10. HTTPS and OIDC login: avoiding credential leaks in redirects

The Authorization Code + PKCE flow uses several types of data:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Authorization Server
    participant C as Client backend
    participant R as Resource Server

    B->>A: HTTPS /authorize
    A-->>B: HTTPS redirect with authorization code and state
    B->>C: HTTPS /callback?code=...&state=...
    C->>A: HTTPS POST /token with code, verifier, and proper client auth
    A-->>C: Access token (+ refresh/ID token when issued)
    C->>R: HTTPS API call with access token
    R-->>C: HTTPS response
~~~

The diagram illustrates a **confidential client/BFF** whose backend exchanges the code. For SPA/native public clients, code receipt/exchange differs slightly yet still requires HTTPS/TLS at the relevant endpoints.

### Never place access tokens in fragments or arbitrary URLs

In modern designs, the **Authorization Code flow** is generally preferred over flows that return access tokens directly through the user agent. Authorization codes are also sensitive and require:

- Registered redirect URIs matched strictly per protocol rules.
- PKCE (typically S256) to bind code exchange.
- Validating **state** to bind responses to initial requests, preventing session mix-up/CSRF in context.
- HTTPS on web callbacks per profile; loopback redirect exceptions for native apps must follow dedicated standards and never be generalized to permit HTTP on the Internet.
- Eliminating or minimizing storage of codes in logs, Referer, and telemetry.

If an **OIDC ID token** is received, the client must validate it per OIDC; it cannot be used as an access token at a Resource Server. TLS protects ID token transit without replacing checks for **iss, aud, exp, nonce**, and related conditions.

### HSTS and HTTPS-only

**HTTP Strict Transport Security (HSTS)** instructs browsers aware of the policy to access a host solely via HTTPS within its validity window. HSTS helps prevent web downgrades, but:

- Does not replace certificate validation.
- Does not force arbitrary API clients to obey HSTS unless the client implements it.
- Does not remediate a request carrying a token that already traveled over HTTP before the browser learned the policy, absent a bootstrap mechanism like proper preloading.
- Does not replace configuring endpoint URLs as HTTPS from the start.

For backend/mobile clients, enforce an **HTTPS-only policy directly in code/configuration**, rather than relying on browsers or redirects.

## 11. Java: calling token endpoints and APIs over HTTPS

For Java applications, **`java.net.http.HttpClient`** supports HTTPS using the Java runtime's TLS configuration. The example below illustrates a client sending a refresh request over HTTPS. The snippet **does not implement OAuth itself**, contains no real credentials, and shows only basic connection handling.

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SafeTokenTransportExample {

    static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    static HttpResponse<String> refreshAccessToken(
            URI tokenEndpoint,
            String refreshToken) throws Exception {

        if (!"https".equalsIgnoreCase(tokenEndpoint.getScheme())) {
            throw new IllegalArgumentException("Token endpoint must use HTTPS");
        }
        if (!"identity.example.test".equalsIgnoreCase(tokenEndpoint.getHost())) {
            throw new IllegalArgumentException("Unexpected token endpoint host");
        }

        String body =
                "grant_type=refresh_token&refresh_token=" + encode(refreshToken);

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private SafeTokenTransportExample() {}
}
~~~

**Limitations and guidance:**

- The host **identity.example.test** is a dummy host serving as an **illustrative allowlist**. In production implementations, match URLs/issuers/token endpoints against trusted discovery metadata rather than arbitrary domain comparisons.
- The example **omits client authentication**, DPoP proofs, rotation, sensitive response parsing, and secret stores. Add these according to client type and AS profile.
- Java HTTPS defaults must retain **trust chain and hostname verification**; never construct an SSLContext/TrustManager that bypasses certificates to work around connection errors.
- **`followRedirects(NEVER)`** is a defensive choice to prevent automatically forwarding credentials to another endpoint. If valid redirects exist in a workflow, evaluate and handle them explicitly instead of automatically forwarding token-bearing requests.
- **Never log the body**, refreshToken value, or token response contents. Real apps must parse responses, update RTs consistently, and keep credentials in protected storage.
- If the client uses mTLS, `private_key_jwt`, or `client_secret_basic`, add profile-compliant client authentication and protect keys/secrets.
- The timeout values are operational examples, not OAuth standards.

### API requests must also use HTTPS

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

static HttpRequest buildApiRequest(URI apiUri, String accessToken) {
    if (!"https".equalsIgnoreCase(apiUri.getScheme())) {
        throw new IllegalArgumentException("API URI must use HTTPS");
    }
    if (!"orders.example.test".equalsIgnoreCase(apiUri.getHost())) {
        throw new IllegalArgumentException("Unexpected API host");
    }

    return HttpRequest.newBuilder(apiUri)
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();
}
~~~

This illustrates **blocking HTTP and wrong hosts before sending a token**. Production implementations must ensure full `HttpRequest`/Authorization headers are never written to debug logs, and `HttpClient` uses default or securely configured TLS validators.

## 12. Certificate pinning: should mobile apps apply it?

**Certificate/public-key pinning** adds a trust constraint for a specific server or set of keys/certificates, reducing risk if a trusted CA mis-issues a certificate. However, it introduces operational overhead:

- Changing server certificates or keys can break older app versions.
- Requires backup pins, rotation strategies, monitoring, and recovery plans.
- Pinning does not cure XSS, malware, or client-side token theft.
- If misimplemented, pinning can lock users out of logging in or refreshing tokens during certificate incidents.

Therefore, pinning is not a universal default requirement. Consider it based on your threat model, app update velocity, and key governance. **Never use pinning to replace standard certificate/hostname validation.**

## 13. Certificate and key lifecycle issues

TLS degrades if certificates/secrets are configured once and forgotten.

Operational responsibilities:

| Item | Requirement |
| --- | --- |
| **Certificate issuance** | Accurate hostnames/SANs, proper CA or trust anchor, certificate not blocklisted by policy. |
| **Expiration** | Monitor expiry dates, automate renewal where feasible, configure advance alerts. |
| **TLS private keys** | Restrict access, protect on gateways/servers, keep out of images and repositories. |
| **Renewal/rotation** | Test and provide safe transition periods to avoid downtime if clients do not trust new keys/certs. |
| **Client trust stores** | Keep trusted CA lists updated; never add arbitrary trust anchors from external input. |
| **Test environments** | Use internal CAs properly, never enable "trust all" and let it leak into production. |
| **TLS library/runtime** | Apply security patches, remove weak TLS/ciphers, and monitor TLS handshake errors. |
| **mTLS identity** | Manage client certificate lifecycles, identity-based authorization policies, and certificate-bound token validation if used. |

**TLS certificates and JWT signing keys can be separate key sets.** TLS certificates authenticate the server at the transport layer; JWT signing keys verify the token issuer. Never assume rotating TLS keys revokes JWTs, or that rotating JWT keys fixes TLS configuration.

## 14. Risk model: theft, replay, and defense in depth

An exposed bearer token can still be used over **another HTTPS connection**, because HTTPS only protects the transport channel of each individual request.

~~~text
10:00  AS issues an AT valid for 15 minutes.
10:01  Client sends AT over valid HTTPS to Orders API.
10:02  A debug log at the gateway writes the raw Authorization header.
10:03  Someone with log read access extracts the AT.
10:04  Attacker uses AT over HTTPS from their own machine.
10:05  RS verifies signature/exp and may accept if no other limits exist.
~~~

In this example, **TLS worked properly on the wire**, yet the token was stolen from logs. Additional controls to evaluate:

1. **Never log tokens:** redact Authorization headers, refresh tokens, authorization codes, client secrets, and token responses.
2. **Narrow audience and scope:** an exposed token can only attempt actions within the smallest possible footprint.
3. **Appropriate lifetimes:** short-lived access tokens reduce the abuse window.
4. **Revocation/state checks:** ability to block tokens before `exp` based on risk requirements.
5. **Sender-constrained access tokens:** DPoP/mTLS-bound tokens when compatible with the client model.
6. **Current permissions:** RS still checks permissions per resource and tenant.
7. **Anomaly monitoring:** tokens used on wrong audiences, abnormal API behavior, high authentication error rates, or anomalous device/session patterns per privacy policy.
8. **Incident response:** revoke tokens/sessions, lock affected clients, rotate secrets, and investigate leak sources.

**TLS reduces the chance of tokens being intercepted in transit; it does not turn bearer tokens into proof-of-possession tokens.**

## 15. Testing TLS for token-based systems

Test both **positive** cases (valid connections succeed) and **negative** cases (insecure connections are rejected).

| Scenario | Expected outcome |
| --- | --- |
| Client calls AS token endpoint over HTTPS with valid cert and hostname. | TLS handshake succeeds; grant proceeds under OAuth evaluation. |
| Client configured with **http://** for token endpoint. | Blocked **before sending** refresh token/client credentials. |
| Client configured with **http://** for Orders API. | Blocked before attaching/sending Authorization header. |
| Server certificate not in trusted store. | Client rejects TLS handshake, does not send token. |
| Certificate from trusted CA but hostname mismatch. | Client rejects, hostname verification remains enabled. |
| Expired certificate. | Client rejects and raises operational alert; trust-all is never enabled. |
| Proxy returns redirect down to HTTP or to another host. | Client does not automatically forward Authorization header/refresh token. |
| TLS terminates at gateway, backend hop unencrypted. | Flag as risk and enforce protected channel per threat model; do not assume internal networks are safe. |
| Internet client spoofs **X-Forwarded-Proto: https**. | Gateway/backend ignore forged header as security proof. |
| Access token placed in query string. | Checks/lints/tests warn or block per policy; never put tokens in URLs. |
| Gateway access log captures request Authorization. | Token is redacted; no real bearer strings in logs/telemetry. |
| Public client embeds static secret and uses HTTPS. | HTTPS does not make embedded secrets trustworthy; enforce proper public client model. |
| mTLS-bound access token paired with wrong certificate. | RS rejects per certificate binding. |
| DPoP-bound access token missing proof or invalid proof. | RS rejects per DPoP profile. |
| Validly signed JWT with **aud** for another API. | RS rejects despite valid TLS and signature. |
| Expired or policy-revoked access token. | RS rejects per time/state rules; TLS does not make a token valid. |

### Checking connections from the command line

Example using curl to inspect TLS on an endpoint **without credentials**:

~~~bash
curl --verbose https://identity.example.test/.well-known/openid-configuration
~~~

Depending on infrastructure, discovery URLs vary. This check shows whether the connection establishes HTTPS and whether the certificate is verified by the tooling environment.

**Never use certificate-skipping flags as a long-term fix.** Never pass refresh tokens or client secrets directly as command-line arguments where they risk entering shell history or leaking via process listings. For live credential testing, use secure tooling/workflows and avoid keeping tokens in test logs.

## 16. End-to-end scenario: Gateway and Orders Service

Suppose a Java application has:

~~~text
Browser / SPA
    |
    | HTTPS
    v
API Gateway (TLS termination, JWT validation)
    |
    | mTLS
    v
Orders Service (Java)
    |
    | TLS/mTLS per profile
    v
Policy/Identity Service
~~~

System requirements:

- Users log in through the Authorization Server using Authorization Code + PKCE.
- Clients send Bearer access tokens only to the gateway's HTTPS URL.
- The gateway validates tokens and forwards authentication context to the Orders Service over a protected hop, or the Orders Service validates tokens itself per contract.
- The Orders Service verifies **orders:read** permission on specific orders and tenants.
- If introspection is needed, the RS → AS path also uses TLS and authenticates the endpoint.
- Refresh tokens are sent only to the AS's **token endpoint**, never to the Orders API.

### A configuration incident

The operations team accidentally switches gateway → Orders Service from **mTLS** to **HTTP** to save CPU overhead. Meanwhile, the gateway forwards the raw Authorization header and the Orders Service runs on a network shared with many workloads.

Even though client → gateway uses full HTTPS, **the internal hop is now unencrypted**. If a compromised workload can observe internal traffic, bearer tokens and sensitive data risk exposure.

Remediation:

1. Restore the TLS/mTLS channel or an assessed and approved equivalent transport control per the threat model.
2. Audit ingress/egress configuration to ensure no path bypasses the gateway.
3. Inspect logs, telemetry, packet captures, or debug tools to ensure no tokens were saved.
4. Assess which tokens may have been exposed; revoke/constrain per the incident procedure.
5. Verify audience, scope, and permissions at the Orders Service to limit damage if tokens were copied.
6. Add tests/alerts preventing insecure internal hop configurations from returning.

**Lesson:** Secure transport is a **chain of trusted connections**; protection solely at the public edge does not automatically secure downstream hops.

## 17. Common misconceptions

**"JWTs are signed, so HTTPS is unnecessary."** False. A JWT signature does not hide payloads or stop others from copying the Bearer token; HTTPS protects tokens in transit.

**"A token in the Authorization header is automatically encrypted."** False if the connection is HTTP. Headers are protected only inside a properly established TLS channel.

**"Having an HTTPS certificate is enough."** Insufficient. Clients must verify the trust chain/hostname and trust the right endpoint. TLS does not prevent leaks in logs or on destination servers.

**"The internal network is safe, so gateway → backend needs no protection."** Not by default. Run a threat model and analyze every hop carrying credentials.

**"An HTTP redirect to HTTPS protects the token."** Not if the token already appeared in the initial HTTP request.

**"mTLS at the gateway means the access token is sender-constrained."** Not automatically. The Resource Server must verify the token's binding to the client certificate per profile if that is the goal.

**"DPoP lets us drop HTTPS."** No. Application-layer proof-of-possession never replaces a secure TLS channel.

**"CORS/HSTS/Secure cookies solve all token security."** These mechanisms address different concerns; you still need token verification, sessions, CSRF/XSS defenses, audience, scope, and permissions.

**"Stolen tokens are unusable because attackers must connect over HTTPS."** HTTPS does not know whether a sender is the rightful owner of a Bearer token. Use sender-constraining or other controls if you want to restrict copied-token usage.

## 18. Self-assessment exercises

**Scenario A.** A mobile app sends a Bearer token over **http://api.example.test**, and the server returns a 301 redirect to HTTPS. Is the token protected?

**Hint:** No. The first request carrying the token already traveled over HTTP. Use HTTPS from the start and block all credential-bearing requests over HTTP.

**Scenario B.** A backend uses HTTPS with a server but disables hostname verification so it can connect using a staging certificate. Is this safe?

**Hint:** No. A valid certificate for another host does not prove the intended target host. Issue a certificate with the right hostname or configure trust stores/DNS properly.

**Scenario C.** A gateway accepts HTTPS and forwards access tokens to the backend over internal HTTP. The engineering team calls the entire flow "HTTPS end-to-end." Is that accurate?

**Hint:** No. TLS terminated at the gateway. Examine the new gateway → backend connection and protect that hop separately.

**Scenario D.** An API uses only Bearer tokens, accessed over HTTPS. An attacker extracts a token from gateway logs and calls the API over HTTPS from their own machine. Will HTTPS stop them?

**Hint:** Not automatically. Keep tokens out of logs, shorten lifetimes, revoke, narrow scope/audience, and consider DPoP/mTLS-bound access tokens.

**Scenario E.** A Resource Server uses mTLS yet does not check whether the access token is bound to the current client certificate. Are token copies completely safe?

**Hint:** No. mTLS authenticates the channel/client per configuration; if the goal is sender-constrained tokens, enforce the token-to-certificate binding.

## 19. Checklist for protecting TLS in transit

Before deploying or auditing a token security system:

1. **All credential-bearing paths:** Have you inventoried every connection carrying access tokens, refresh tokens, codes, code_verifiers, client secrets, and sensitive responses?
2. **HTTPS-only:** Are all AS/RS/token/introspection/revocation endpoints called over secure HTTPS? Is HTTP blocked before sending credentials?
3. **Certificate/hostname validation:** Are proper trust stores and hostname checks active? Do any trust-all or hostname-bypass configs remain?
4. **TLS baseline:** Are protocols/ciphers appropriately restricted, runtimes patched, and TLS errors monitored?
5. **Endpoint trust:** Do URLs come from trusted configuration or issuer discovery, rather than arbitrary caller-supplied URLs?
6. **Redirects:** Are Authorization headers, refresh tokens, and client secrets blocked from forwarding to other hosts or HTTP on redirect?
7. **TLS termination:** Have you identified every proxy/gateway/CDN that sees plaintext tokens and who operates them?
8. **Internal hops:** Do gateway → backend and service → service use protected channels per the threat model?
9. **Trusted headers:** Are spoofed headers from the Internet stripped, trusting only identified proxies?
10. **Storage/logging:** Are tokens absent from URLs, access logs, tracing, telemetry, crash dumps, and body logs?
11. **Sender binding:** When using mTLS-bound tokens/DPoP, do AS and RS enforce binding per profile?
12. **Token authorization:** Even with secure TLS, does the RS still verify issuer, audience, exp/nbf, scope, state, and per-resource permissions?
13. **Certificate lifecycle:** Do certificates/keys have renewal, rotation, alerting, and testing before expiration?
14. **Incidents:** Can you detect TLS misconfigurations, revoke suspected leaked tokens, and assess blast radius promptly?
15. **Testing:** Do negative tests cover HTTP, wrong certificates, mismatched hostnames, HTTP downgrades, log leaks, wrong audiences, and missing sender proofs?

## Conclusion

**TLS is an indispensable transport-layer protection when using Bearer tokens.** Properly configured HTTPS encrypts HTTP contents, verifies integrity, and authenticates the server receiving credentials. Every connection that may carry tokens — from clients to AS/RS, through API gateways, and between services — must be evaluated individually; TLS on one hop never automatically secures the next hop.

However, **TLS does not turn Bearer tokens into proof of client-only possession**. Tokens can still leak at endpoints, in logs, in browsers, or in compromised environments. Secure OAuth 2.0/OIDC design combines TLS with **client authentication, PKCE, narrow audiences and scopes, token lifetimes, revocation, secure storage, sender-constraining when appropriate**, and live permission checks at the Resource Server.

### References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage, Section 5: Security Considerations](https://www.rfc-editor.org/rfc/rfc6750#section-5)
- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 1.6: TLS Version](https://www.rfc-editor.org/rfc/rfc6749#section-1.6)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325)
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
