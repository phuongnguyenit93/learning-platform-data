# Client authentication methods

In OAuth 2.0, **client authentication** is the process by which the **authorization server (AS) verifies the identity of an OAuth client application** at an endpoint requiring client authentication, typically the **token endpoint**. It answers the question: *"Which application is requesting a token, and can it prove it is the registered client?"* This is a **different** question from whether a user is logged in or which records an access token is allowed to read.

For example, a Java service `billing-worker` needs to call the Orders API without an interactive user. The service sends `grant_type=client_credentials` to the AS and authenticates using `client_secret_basic`, a JWT assertion signed with a private key, or mTLS. If the AS accepts it, it issues an **access token representing the application/service principal**. The Orders API must still verify that the token has the right issuer, audience, expiration, and scope; **an authenticated client does not automatically become an administrator of every tenant**.

In the **Client credentials** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the **"Client authentication methods"** lesson covers `client_secret_basic`, `client_secret_post`, `client_secret_jwt`, `private_key_jwt`, mTLS, the `none` case for public clients, and their relationships to OAuth 2.0/OIDC, JWT/opaque access tokens, refresh tokens, scope/audience, storage, revocation, and protection against token theft/replay.

> **Principle:** Client authentication verifies the **OAuth client to the AS**; user authentication verifies the **user**; access-token validation verifies the **token to the RS**; authorization checks **permissions on data**. None of these mechanisms automatically replaces the other three.

## 1. Where client authentication sits in OAuth 2.0

| Role | Responsibility | Key distinction |
| --- | --- | --- |
| **Resource owner** | Entity owning or controlling access to resources; typically a user | May authenticate at the AS/OP in delegated grants |
| **Client** | Application requesting and using tokens | Must prove client identity if it is a confidential client and the endpoint requires it |
| **Authorization server (AS)** | Authenticates clients, validates grants/policies, issues/revokes tokens | Does not grant permissions solely based on a declared `client_id` |
| **Resource server (RS)** | API receiving access tokens | Validates the token and checks access permissions per resource |

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Java service / OAuth client
    participant AS as Authorization server
    participant RS as Orders API
    C->>AS: POST /token grant_type=client_credentials
    Note over C,AS: client_secret_basic / private_key_jwt / mTLS
    AS->>AS: Validate client, method, grant, scopes, audience
    AS-->>C: JWT or opaque access token
    C->>RS: GET /orders + Authorization Bearer token
    RS->>RS: Validate iss, aud, exp, scope, tenant, ownership
    RS-->>C: 200 / 401 / 403
~~~

In this flow there are **two distinct credential exchanges**:

1. **Client → AS:** client secret, JWT assertion, or mTLS certificate proves client identity and is sent only to the appropriate AS endpoint.
2. **Client → RS:** access token issued by the AS; the RS does not accept the client secret as proof of API authorization unless a distinct protocol is explicitly designed for it.

The AS can issue either a **JWT or an opaque access token** regardless of whether the client authenticated using Basic, a JWT assertion, or mTLS. The word "JWT" in `private_key_jwt` **does not mean the access token must be a JWT**.

## 2. Client authentication differs from user authentication, PKCE, and authorization

| Question | Common proof | Verifying party |
| --- | --- | --- |
| **Which OAuth client is requesting a token?** | Shared secret, signed assertion, client certificate | AS |
| **Which user logged in, and at what assurance level?** | Passkey/MFA, OP session, `auth_time`, `acr` | AS/OP and OIDC client per profile |
| **Which access token is presented at the API?** | Bearer JWT or opaque token; sender proof if bound | RS |
| **Is reading/writing this object permitted?** | Scope, principal type, tenant, membership, ownership | RS/business layer |

With **`grant_type=client_credentials`**, there is no user directly approving or logging in during the transaction. The token typically represents an **application/service principal** per contract with the AS, **not a user-delegated token**. A `sub` in an app-only JWT must be interpreted per the **issuer's profile**, not assumed by default to be a user ID.

With the **Authorization Code Flow**, a confidential client may authenticate at the token endpoint **in addition** to proving the PKCE `code_verifier` and user authentication at the OP. **PKCE protects exchanging the authorization code**; it does not authenticate the shared secret/private key registered by the client.

## 3. Public and confidential clients

A **confidential client** can protect credentials on a server or in a trusted operating environment (e.g., Java backend/BFF). A **public client** such as a JavaScript SPA or a native app installed on a user's device **cannot keep a client secret confidential merely by hardcoding it in source/binary**.

| Type | Example | Typical method |
| --- | --- | --- |
| Confidential backend | Java service, BFF, batch worker | Basic, JWT assertion, or mTLS |
| Public SPA | JavaScript in browser | `none` + Authorization Code + PKCE |
| Public native client | Mobile/desktop app | `none` + PKCE and redirect per native profile |
| Workload with PKI/KMS | Service with protected private key | `private_key_jwt` or mTLS |

**`client_id` is a public identifier, not proof of possession**. An HTTP request merely containing `client_id=billing-worker` does not prove the sender is `billing-worker`.

### 3.1. Method is selected from client registration

A client may be registered as:

~~~json
{
  "client_id": "billing-worker",
  "token_endpoint_auth_method": "private_key_jwt"
}
~~~

AS metadata may publish:

~~~json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth2/token",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "client_secret_post",
    "private_key_jwt",
    "tls_client_auth"
  ]
}
~~~

This is an **example**; not every AS supports all methods. **The fact that an AS supports a method does not mean any client is allowed to use it**. Client registration, issuer metadata, and grant policy must align. AS URLs must come from trusted configuration/discovery, not from unverified input or arbitrary JWT headers.

## 4. Overview table of client authentication methods

| Method | Proof | Characteristics | Use case |
| --- | --- | --- | --- |
| **`client_secret_basic`** | Client ID/secret in HTTP Basic header | Broad compatibility; shared secret | Backend confidential client |
| **`client_secret_post`** | Client ID/secret in form body | Prone to body logging; less recommended | Only when AS/client cannot use Basic |
| **`client_secret_jwt`** | JWT assertion signed with shared secret | JWT has audience, expiration; MAC signing | Supported AS/OIDC profile |
| **`private_key_jwt`** | JWT assertion signed with private key | AS uses registered public key; no shared secret | Java workload using KMS/HSM |
| **`tls_client_auth`** | Authentication via X.509 client certificate over mTLS | Certificate identity + PKI trust | Service-to-service with PKI |
| **`self_signed_tls_client_auth`** | Registered self-signed certificate | Mapped to public cert/key per registration | Workload with certificate pinning |
| **`none`** | No client secret authentication | Public client; still requires PKCE/grant controls | SPA/native code flow |

An AS may support other extensions; confirm the **exact registered method** and key/revocation policy. Do not switch methods just because an SDK offers a convenient config flag.

## 5. `client_secret_basic`: HTTP Basic at the token endpoint

Per **RFC 6749 §2.3.1**, a confidential client can send client ID/secret via HTTP Basic:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
~~~

The Basic header **authenticates the client to the AS**. Afterward, when calling the API, the client must use the **access token**:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

**Do not send the Basic client secret to the Orders API**, and do not use an access token in place of a client secret at the token endpoint unless a specialized client authentication mechanism is supported by the AS.

### 5.1. Proper OAuth 2.0 encoding

RFC 6749 requires form-encoding the client ID and secret according to `application/x-www-form-urlencoded`, then placing them as Basic username/password:

~~~text
username = formEncode(clientId)
password = formEncode(clientSecret)

Authorization: Basic BASE64(ASCII(username + ":" + password))
~~~

If the secret contains `:`, `+`, spaces, `%`, or special characters, skipping the form-encode step can cause the AS to misinterpret it. The Base64 string is only **representational encoding**, not secret protection: any proxy/attacker able to read the header can decode it to obtain the client credential.

### 5.2. Pros and cons

**Pros:** simple, widely supported by libraries, few extra components. **Cons:** the shared secret is typically reused across many token requests; if leaked, an attacker can request new tokens until the secret is rotated/revoked. Use HTTPS, verify the AS's TLS certificate/host, use a secret manager, and apply redaction at every hop.

### 5.3. Client secret vs access token

The client secret enables the **AS to identify a confidential client**. The access token carries permissions for the **RS to decide how to handle an API request**. A token with `scope=orders.read` may be restricted strictly to the Orders API; the client secret does not automatically grant audiences or scopes.

## 6. `client_secret_post`: secret in the form body

Some AS implementations allow:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials
&client_id=billing-worker
&client_secret=<secret>
&scope=orders.read
~~~

Line breaks in the body above are for readability; real requests must be properly URL-encoded. RFC 6749 **recommends against** placing client credentials in the body unless the client cannot use HTTP Basic.

- **HTTPS does not eliminate the risk of request body logging** at ingress/WAF/APM or in exception reports.
- **Do not send secrets in the query string**, browser JS, or mobile binaries.
- **Do not send two methods in the same request**, such as a Basic header **and** `client_secret` in the body: RFC 6749 specifies that a client must not use more than one authentication method in each request.
- If a client is registered for `client_secret_basic`, do not switch to Post without updating the contract.

## 7. JWT client assertions: `client_secret_jwt` and `private_key_jwt`

Instead of putting a shared secret into Basic/form, the client can generate a **short-lived JWT assertion** to prove possession of a registered key/secret. **RFC 7523** describes the JWT profile for OAuth 2.0 client authentication; OIDC defines the common method names.

| Property | `client_secret_jwt` | `private_key_jwt` |
| --- | --- | --- |
| Typical signing algorithm | Symmetric MAC, e.g., HS256 per policy | Asymmetric signature, e.g., RS256/ES256 |
| Who holds the secret/private key? | Both client and AS know the shared secret | **Client holds private key**, AS holds public key |
| Validation | MAC using the client's registered secret | JWS signature using the client's registered key |
| Rotation | Change shared secret on both sides | Rotate key pair and public-key registration/JWKS |
| Risk if compromised | Attacker signs new assertions using secret | Attacker signs new assertions using private key |

**A JWT client assertion is not a JWT access token**: it is meant for the AS's token endpoint and has a different issuer/audience than the issued JWT access token.

### 7.1. JWT client assertion payload

~~~json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "unique-client-assertion-id"
}
~~~

The protected JWS header when using a private key may be:

~~~json
{
  "alg": "RS256",
  "kid": "billing-key-2026-11",
  "typ": "JWT"
}
~~~

In JWT client authentication:

1. `iss` and `sub` identify the **client being authenticated** per RFC/profile.
2. `aud` must identify the **intended authorization server**; the token endpoint URL may be accepted by the AS, though the exact value follows the issuer contract.
3. `exp` must be validated; `iat`, `nbf`, `jti` per profile/policy.
4. `kid` only helps select a key **within the registered client's key set**; it cannot be used to trust another client's key.
5. The AS must **allowlist algorithms** matching the method/registration, rejecting `alg=none`, algorithm confusion, and untrusted `jku` URLs.

**Note:** `iss=billing-worker` in a client assertion differs from `iss=https://auth.example.com` in an access token. Do not mix validators between the two token profiles.

### 7.2. HTTP request with JWT client assertion

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials
&scope=orders.read
&client_id=billing-worker
&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<signed-jwt-assertion>
~~~

The form lines above are for readability; in practice, send a single `application/x-www-form-urlencoded` body. `client_id` in the request depends on the method/issuer contract, though the assertion must still be bound to the right client. **Do not also send Basic/`client_secret_post`** alongside a JWT assertion.

### 7.3. The AS must validate the JWT assertion

- Look up the exact client registration and allowed method.
- Verify the signature/MAC using the **key bound to that specific client**.
- Validate `iss`, `sub`, `aud`, `exp`, and time/nonce claims per profile.
- Use `jti` with a replay cache if the profile/AS policy requires assertion replay prevention.
- Verify the client is permitted the requested grant/scope/resource.
- Reject assertions that are validly signed but have the wrong audience, are expired, belong to a disabled client, or use a revoked key.

**`private_key_jwt` improves secret distribution** because the AS only needs the public key, yet the private key can still be stolen from the workload. KMS/HSM, least-privilege signing, and rotation remain necessary.

## 8. Preventing JWT assertion replay

A validly signed assertion can be copied from logs and replayed before `exp`. A short TTL **reduces the window** rather than automatically providing one-time semantics.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate client
    participant AS as Authorization server
    participant X as Attacker
    C->>AS: client_assertion A, jti=J1
    AS->>AS: Verify signature, audience, exp, J1 unused
    AS-->>C: Access token
    X->>AS: Replay assertion A, jti=J1
    AS->>AS: Replay cache sees J1 already used
    AS-->>X: Reject per anti-replay policy
~~~

If the AS specifies that **assertions are single-use**, it must check `jti` via **atomic insert-if-absent** and a TTL covering the validity window and clock skew. Multiple AS instances must use shared replay state or an equivalent constraint; an in-memory set per node can be bypassed when requests hit another node.

~~~text
key = client_id + assertion_jti + namespace/profile
if atomic_insert_if_absent(key, expires_at):
    continue validation already passed
else:
    reject replay
~~~

**Do not confuse** client assertion replay with refresh-token rotation reuse or DPoP proof replay. They have different proofs and verification points.

## 9. mTLS: `tls_client_auth` and `self_signed_tls_client_auth`

**RFC 8705** defines OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens. With **`tls_client_auth`**, the client proves possession of the **X.509 client certificate's private key** during the TLS handshake; the AS checks the certificate chain/PKI and matches the certificate identity against the client registration.

~~~mermaid
flowchart LR
    C["Java workload\nprivate key + client certificate"] -->|"mTLS handshake"| AS["Authorization server"]
    AS --> REG["Client registration:\nsubject DN / SAN / trust policy"]
    AS --> TOKEN["Grant + scope + access token"]
~~~

| Method | Verification method |
| --- | --- |
| **`tls_client_auth`** | Certificate is checked against PKI/trust chain and registered subject DN/SAN identity |
| **`self_signed_tls_client_auth`** | Self-signed client certificate is directly trusted in the AS client metadata |

**Having any valid certificate is not enough**: the AS must bind the cert public key/identity to the **right client**. Never trust `X-Client-Cert` or `X-Forwarded-Client-Cert` self-asserted by an Internet caller when TLS terminates at a proxy.

### 9.1. mTLS client auth differs from certificate-bound access tokens

A certificate-bound token may contain `cnf` confirmation metadata:

~~~json
{
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
~~~

- **mTLS client authentication:** AS authenticates the client when **requesting a token**.
- **mTLS-bound access token:** RS verifies the access token is presented by the party possessing the **corresponding client certificate**.

Using mTLS at the token endpoint **does not automatically turn the access token into a sender-constrained token**. If the AS issues a plain Bearer access token, a stolen copy of the token can still be replayed. Certificate-bound access tokens require both AS/RS support and proper verification.

## 10. Public client `none` and PKCE

A public SPA/native app may be registered as:

~~~json
{
  "client_id": "orders-spa",
  "token_endpoint_auth_method": "none"
}
~~~

`none` means **no client secret authentication**, not "the AS skips validating authorization code/grant." With **Authorization Code + PKCE**, the AS still verifies:

1. Registered client ID and redirect URI.
2. Authorization code is unexpired, unused, and belongs to the right client.
3. `code_verifier` matches the S256 `code_challenge` bound to the code.
4. Client-side state/callback checks, issuer, and AS policy.

**PKCE is not a confidential client authentication method**; it binds exchanging the code to the initiating transaction.

### 10.1. Can a public SPA use the client credentials grant?

**RFC 6749 §4.4 states that the client credentials grant must only be used by confidential clients.** Do not embed `client_secret` in an SPA/native app to request service-level access tokens. When the browser needs user permissions, use Authorization Code + PKCE; when background service access is needed, place the confidential workload client on the backend.

### 10.2. Distinguishing user password and OAuth client secret

A user password/passkey/MFA proves a user to the OP/AS, while a client secret/private key/certificate proves an application to the AS. A client secret does not represent a "user admin password" and does not allow logging in arbitrarily as a user.

## 11. Client credentials grant and service principal

Suppose a Java service requests an access token using Basic client authentication:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <billing-worker-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders.read
~~~

Sample response:

~~~json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Per **RFC 6749**, the AS **SHOULD NOT** issue a refresh token for a client credentials grant. When the access token expires, the confidential client typically **re-authenticates at the token endpoint** to obtain a new access token. Do not default to long-lived refresh tokens for service-to-service just because the client runs continuously.

### 11.1. App-only is not user-delegated

A client credentials token typically represents an **application/service principal**, not a logged-in user:

- Do not allow an app-only request to call an endpoint requiring user-delegated authorization without a dedicated policy.
- Do not assume `sub` is always a user; it depends on the issuer's token profile.
- If a worker runs for tenant Acme, there must be a **service-to-tenant grant** or policy binding the tenant to the service identity; do not trust a caller-supplied `X-Tenant-Id`.
- Audit logs must clearly record the **client/application identity** and, when appropriate, workload or grant context.

### 11.2. Requested scope differs from granted permission

A client may request:

~~~text
scope=orders.read
resource=https://api.example.com/orders
~~~

The `resource` parameter is from **RFC 8707** when supported by the AS. The AS must verify client registration, grant, resource, and scope policies before issuing a token. **Successful client authentication does not allow arbitrarily choosing any audience or scope.**

An access token meant for the Orders API must be rejected by the **Payments API** even if issued by the same AS. The resource server verifies the token and permissions independently, rather than trusting simply because the AS authenticated `billing-worker`.

## 12. Java 17: calling the token endpoint with `client_secret_basic`

The following example uses **Java's standard `HttpClient`** with a fixed HTTPS endpoint. The client ID/secret are retrieved from protected backend configuration; in production, prefer a secret manager or workload identity instead of plaintext in source code.

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class ClientCredentialsTokenClient {
    private static final URI TOKEN_ENDPOINT =
        URI.create("https://auth.example.com/oauth2/token");

    private ClientCredentialsTokenClient() {}

    private static String formEncode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    public static String requestTokenResponse() throws Exception {
        String clientId = System.getenv("OAUTH_CLIENT_ID");
        String clientSecret = System.getenv("OAUTH_CLIENT_SECRET");

        if (clientId == null || clientId.isBlank()
                || clientSecret == null || clientSecret.isBlank()) {
            throw new IllegalStateException("OAuth client is not configured");
        }

        // RFC 6749 2.3.1: form-encode before creating Basic.
        String pair = formEncode(clientId) + ":" + formEncode(clientSecret);
        String basic = "Basic " + Base64.getEncoder()
            .encodeToString(pair.getBytes(StandardCharsets.US_ASCII));

        String body = "grant_type=client_credentials"
            + "&scope=" + formEncode("orders.read");

        HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(TOKEN_ENDPOINT)
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .header("Authorization", basic)
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .build();

        HttpResponse<String> response =
            http.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            // Do not put client secret/token/error body into logs.
            throw new IllegalStateException(
                "Token endpoint returned status " + response.statusCode());
        }

        // Trusted backend caller must parse JSON and protect the token.
        return response.body();
    }
}
~~~

**Limitations of the example:**

1. Illustrates **`client_secret_basic`** only; the AS must allow this method for the registered client.
2. Uses the JVM's default TLS verification; do not create a trust-all SSL context or disable hostname verification.
3. The token endpoint is a fixed URI from trusted issuer configuration, **not** taken from client input, JWT `jku`, or arbitrary redirects.
4. Response JSON is not yet parsed: production code must validate `access_token`, `token_type`, `expires_in`, `scope`/resource, schema, and payload limits.
5. The response body and Basic header are **sensitive data**; do not log them, return them to the browser, or place them in URLs.
6. Environment variables are a simple illustration; process/debug/container tooling can still expose them. Use a secret manager/KMS and least privilege whenever possible.
7. JVM `String`/garbage collection does not guarantee immediate zeroing of secret bytes; minimize copies and never distribute heap dumps.
8. Do not retry infinitely when the AS errors; use timeouts/backoff/circuit breakers and do not forward credentials across cross-origin redirects.

### 12.1. After obtaining the access token

Only after backend code parses and verifies the token response against the contract:

~~~java
// TokenResponse is an application-defined parsed/validated object.
String accessToken = tokenResponse.accessToken();

HttpRequest apiRequest = HttpRequest.newBuilder(
        URI.create("https://api.example.com/orders"))
    .header("Authorization", "Bearer " + accessToken)
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

This snippet is **illustrative**, not a standalone Java class. Never use the client secret in API requests. Avoid sending a bearer token to arbitrary URLs (SSRF/token exfiltration); API endpoints must be allowlisted.

## 13. Spring Security OAuth2 Client: registration-based configuration

With **Spring Boot 3 / Spring Security 6**, an example confidential client using the client credentials grant:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          billing-worker:
            provider: internal-as
            client-id: billing-worker
            client-secret: <injected-secret-placeholder>
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope: orders.read
        provider:
          internal-as:
            token-uri: https://auth.example.com/oauth2/token
~~~

**Never write real client secrets into Git.** `client-authentication-method` must match the registration at the AS. For real products, inject secrets from a protected source and configure HTTPS/certificate validation, timeouts, and appropriate token caching.

Spring Security provides an **OAuth2 Authorized Client Manager** to obtain/manage access tokens by grant. However, token storage, client principal configuration, caching, and rotation depend on the version/application; do not assume a single YAML property suffices for full `private_key_jwt` or mTLS support if the HTTP client, signer/keystore, and AS are not configured.

### 13.1. Backend jobs do not use fake user sessions

The client credentials grant should use a **workload/service principal** as the identity when permitted by the AS and client manager. Do not borrow a user's session to hold a service token, and do not share a single token across users/tenants when policies differ. The token cache should distinguish client registration, resource/audience, scope, and tenant/grant if needed.

### 13.2. Least privilege per workload

~~~text
billing-worker:
    orders.read

settlement-worker:
    payments.write

Do not combine into a single super-admin credential for every service.
~~~

Each service or critical job group should have an independently auditable and revocable identity/grant, rather than sharing one broad client secret just to reduce the number of registrations.

## 14. Secrets, private keys, certificates: protection and rotation

**Client authentication is only as strong as the protection of that credential.** A compromised client secret/private key allows an attacker to request **new access tokens**, potentially prolonging an incident far beyond the exposure of a single short-lived Bearer token.

### 14.1. Common leakage paths

- Source code, Git history, container images, CI/CD logs, or build artifacts.
- Shell history, process arguments, debug commands containing secrets.
- Reverse proxies/WAFs/APMs capturing `Authorization`, body `client_secret`, or `client_assertion`.
- Tracing spans, exception dumps, heap dumps, support tickets, chat, and screenshots.
- Overly permissive Kubernetes secrets/RBAC, backup copies, and poor secret manager permissions.
- Client secrets hardcoded into SPAs/mobile binaries or configs downloaded by browsers.

**A signed JWT assertion is still a temporary credential**: anyone holding an unexpired copy can attempt to replay it. Do not log raw assertions simply because they are signed with a private key.

### 14.2. Choosing where to store

| Type | Reasonable storage location | Controls |
| --- | --- | --- |
| Shared client secret | Secret manager/protected backend configuration | Least privilege, access logs, rotation |
| Private key JWT | KMS/HSM or protected keystore | Signing permissions, auditing, public-key registration |
| mTLS private key | Protected keystore/certificate manager | Cert lifecycle, PKI chain, non-exportability when available |
| Public JWKS | Trusted registry/JWKS tied to client | Algorithm allowlist, key mapping, rotation |
| Access token | Backend token cache/store with TTL | Do not log, do not misuse audience, revoke when needed |

A secret manager/PKI does not protect tokens if a service is allowed to sign/request **overly broad** tokens. Minimizing scopes and restricting grants/audiences are essential parts of defense-in-depth.

### 14.3. Controlled rotation process

1. Generate a new secret/key/certificate from a trusted source.
2. Register the new key with the AS; if supported, allow a **short overlap window** for zero-downtime migration.
3. Deploy the client using the new credential, testing both the token endpoint and APIs.
4. Monitor `invalid_client`, key alias, cert expiry, and success rates without leaking secrets.
5. Revoke the old credential; delete unnecessary copies.
6. If a credential is compromised, evaluate already-issued access tokens/grants and early revocation options.

**Rotating a client secret does not automatically expire already-issued JWT access tokens.** AS/RS token revocation/introspection/denylist/token lifetime policies are required to limit impact.

## 15. Reverse proxies, mTLS, and trusted headers

A proxy may terminate TLS and forward the HTTP request to the AS:

~~~text
Client --mTLS--> Gateway --TLS/mTLS--> Authorization server

If the AS only sees the gateway's certificate:
  which certificate proves the original OAuth client?
~~~

If the gateway terminates TLS, the AS typically **does not directly see the original client certificate**. Never rely on `X-SSL-Client-Cert` or `X-Forwarded-Client-Cert` self-asserted by Internet callers.

A valid architecture must define **where client certificate authentication occurs**, strip/overwrite headers from untrusted callers, protect the gateway → AS channel/assertion, and **block gateway bypass**. Test actual certificate mapping rather than assuming trust simply because mTLS runs between two internal hops.

### 15.1. Basic/JWT assertions also face proxy risks

The component terminating TLS can see the client secret/`client_assertion`. Redaction is needed at the CDN, ingress, WAF, API gateway, APM, and debug middleware — not only in Java application logs.

### 15.2. Do not send credentials when the token endpoint redirects

The HTTP client must use a **fixed trusted token endpoint** and control redirects, especially cross-origin. A `302` to an attacker host must never turn into forwarding a Basic secret or JWT assertion to that host.

## 16. Is DPoP a client authentication method?

**DPoP (RFC 9449)** uses a per-HTTP-request proof JWT to prove the sender holds a private key and can bind the access token to that public key. DPoP includes claims such as `htm`, `htu`, `iat`, `jti`, and `ath` when applicable.

**DPoP does not automatically replace** `client_secret_basic`, `private_key_jwt`, or `tls_client_auth`. For example, a public SPA can register method `none` yet use DPoP-bound tokens; a confidential client can use **private-key JWT for the AS to identify the client** and DPoP for token/request binding.

| Protection | Verifying party | Purpose |
| --- | --- | --- |
| Basic/JWT/mTLS client authentication | AS token endpoint | Client identity |
| PKCE | AS token endpoint | Authorization code binding |
| DPoP proof/token binding | AS/RS per profile | Sender proof and token replay resistance |
| JWT/opaque access token validation | RS | Issuer, audience, time, scope, active |
| Object authorization | RS/business service | Tenant/owner/action permission |

**An access token with a `jti` is normally used across many legitimate API requests**; a replayed DPoP proof with the same `jti` should be rejected within the appropriate window. Do not equate the two types of tokens/proofs.

## 17. Choosing a method by threat model

| Criterion | Basic shared secret | JWT client assertion | mTLS |
| --- | --- | --- | --- |
| Initial complexity | Low | Medium: signer/JWKS | Higher: PKI/network/certs |
| Root credential | Shared secret | Shared secret or private key | Private key + certificate |
| Short lifetime for sent proof | Secret is reused | JWT assertion has `exp` | TLS handshake/cert validity |
| Request copy replay detection | Not via Basic header | Needs `jti`/replay policy | Proof of possession at TLS |
| Rotation | Shared secret | Signing key/secret + JWKS/registration | Cert/key + PKI mapping |
| Access token bound by default? | No | No | No; requires separate certificate-bound policy |
| Suitable for | Small backends with secret manager | Workloads using KMS/HSM | Systems with standardized mTLS/PKI |

**There is no "best" method for every environment.** Consider: whether the AS supports and allows the method, where credentials live, service/tenant count, rotation, audit, compliance, PKI/KMS capability, TLS proxy topology, and token replay risk.

In infrastructure with a secure KMS signer, `private_key_jwt` reduces sharing symmetric secrets. In systems with stable workload PKI, mTLS is advantageous. `client_secret_basic` can still be secure if TLS, secret managers, least privilege, and rotation are implemented properly.

## 18. Issued access tokens still require RS validation

Suppose `billing-worker` authenticates to the AS using private-key JWT, and the AS issues an **illustrative** access token:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "service-billing-worker",
  "client_id": "billing-worker",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "at-service-001"
}
~~~

The resource server must check:

1. **Token source:** JWS signature/alg/key and `iss` for JWT; or introspection/`active` for opaque tokens.
2. **Audience:** the token must be intended for the specific API receiving the request.
3. **Time/type:** `exp`, `nbf`, token type, principal type.
4. **Scope:** `orders.read` must not allow an endpoint requiring `orders.write`.
5. **Organizational permissions:** which tenants the workload is allowed to access per trusted grant/policy.
6. **Object ownership:** read only data belonging to the authorized tenant/grant.
7. **Sender constraint** if DPoP/mTLS-bound, without downgrading to plain bearer.

Database query example:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
~~~

The `:authorized_tenant_id` value comes from **trusted token/grant policy**, not from a self-asserted `X-Tenant-Id` request header.

### 18.1. `401` vs `403`

- **401 Unauthorized:** the API cannot confirm a valid access token, e.g., missing/invalid signature/expired/wrong audience.
- **403 Forbidden:** the token is authenticated, but scope/tenant/ownership/role is insufficient.
- **`invalid_client` at the token endpoint:** the AS could not authenticate the OAuth client; it does **not** mean a user lacks a role.
- **`unauthorized_client`:** the client is not allowed to use the grant/method per AS registration.
- **`invalid_scope`:** the requested scope is invalid/not granted; switching to a stronger client auth method does not automatically widen scope.

## 19. Error table and security responses

| Scenario | Desired outcome |
| --- | --- |
| Client omits auth when endpoint requires it | AS rejects with `invalid_client` |
| Wrong/rotated Basic secret | AS rejects, no fallback allowed |
| Client registered for Basic sends Post | AS rejects if method is not allowed |
| Sending Basic alongside Post/JWT assertion | AS rejects due to multiple auth methods |
| JWT assertion `alg=none` or invalid signature | AS rejects |
| JWT assertion wrong `aud`, `iss`, `sub`, or past `exp` | AS rejects |
| JWT `kid` collides with another client | Do not use another client's key |
| JWT assertion `jti` replayed | Rejected per AS replay policy |
| mTLS certificate wrong SAN/DN/registration | AS rejects |
| Proxy spoofs `X-Client-Cert` | Not accepted as mTLS proof |
| Public SPA uses client credentials with embedded secret | Reject/redesign architecture |
| Valid client requests disallowed grant/scope | Do not grant permissions beyond registration |
| Client secret revoked while JWT AT still unexpired | Check token revocation/denylist policy |
| AS timeout or cross-origin redirect | Do not fail open, do not leak credentials |

**Do not debug by logging raw secrets.** You can log client alias, method, issuer alias, controlled key ID, status/error category, request ID, and latency. Separate token-request logs from user/RS access logs.

## 20. Common implementation mistakes

### 20.1. "`client_id` authenticates the client"

**False.** The ID is public; only confidential client authentication per registration proves authorization to use the secret/key/certificate.

### 20.2. "PKCE replaces the client secret"

**False.** PKCE protects authorization code exchange; it does not replace confidential client authentication.

### 20.3. "HTTPS prevents `client_secret_post` from ever leaking"

**False.** HTTPS protects transport; proxies, application logs, and APM can still record the body.

### 20.4. "A validly signed JWT assertion gets every scope"

**False.** The AS still checks grant/scope/audience; the RS still checks the token and object policy.

### 20.5. "Any JWT `kid` is enough to select the key"

**False.** The key must be registered and bound to the right client; never let arbitrary `jku` act as a trust source.

### 20.6. "Using mTLS with the AS prevents Bearer token replay"

**False.** Certificate-bound access tokens and RS sender-binding checks are needed if the goal is preventing token copy replay.

### 20.7. "An SPA with a hardcoded secret can do service-to-service"

**False.** Secrets in public clients cannot be genuinely protected; use a backend workload client or Code+PKCE under a user grant.

### 20.8. "Rotating the secret immediately invalidates old access tokens"

**False.** Already-issued access tokens may remain valid until `exp`; revocation/introspection/denylist is required depending on policy.

### 20.9. "Grouping all services into one super-admin client"

**Risky.** Hard to restrict permissions, audit, isolate compromises, and rotate. Separate identities by workload and permission needs.

## 21. Mandatory test suite

| Test case | Expectation |
| --- | --- |
| Basic valid ID/secret | AS authenticates and checks grant/scope |
| Basic secret containing `:`, `+`, `%`, spaces | Accurate form encoding |
| Basic wrong/expired | Reject `invalid_client` |
| Basic and Post in the same request | Reject multiple auth methods |
| Client registered for Basic uses Post | Reject per registration policy |
| Public client attempts client credentials with hardcoded secret | Do not issue service credential |
| `private_key_jwt` validly signed with registered key | AS checks all JWT claims |
| JWT assertion wrong `iss`/`sub` | Reject |
| JWT assertion wrong `aud` | Reject even if signature is valid |
| JWT assertion expired or future `nbf` when policy applies | Reject |
| JWT assertion `alg=none` | Reject |
| HS256–RS256 key confusion | Reject algorithm/key mismatch |
| JWT assertion `kid` colliding with another client | Do not mix key sets |
| JWT assertion with same `jti` resent | Reject if anti-replay is enforced |
| Two AS nodes receive same assertion | Consistent replay state/atomicity |
| mTLS certificate wrong client registration | Reject |
| mTLS certificate expired/invalid trust chain | Reject |
| Caller self-asserts `X-Client-Cert` | Not authenticated |
| Valid client uses disallowed grant | `unauthorized_client` |
| Valid client requests scope beyond permissions | AS rejects/limits, does not over-grant |
| App-only token calls endpoint requiring user delegation | RS rejects by principal type |
| Token for Orders API calls Payments API | RS rejects `aud` |
| App-only token reads ungranted tenant | RS rejects object authorization |
| Rotate/revoke client credential | Test impact on issued tokens and revocation policy |
| Client secret/JWT assertion appears in logs | Security test fails |
| Token endpoint redirects to another host | Do not send Basic/JWT assertion to unknown host |
| Key/secret rotation with overlap | New key works, old key stops per plan |
| AS outage | Backoff/circuit breaker, do not fail open |
| DPoP/mTLS-bound token missing proof/cert at RS | RS rejects |

### 21.1. Test layers

- **Unit:** Basic form encoding, JWT client assertion claims, algorithm/key mapping.
- **Authorization-server integration:** each registered method and missing/invalid credential cases.
- **TLS/proxy:** certificate mapping, trusted headers, upstream verification, redaction.
- **RS/token:** JWT or opaque validation, audience/scope, and revocation.
- **Business:** principal type, tenant, ownership, never treating app-only as a user.
- **Operations:** rotation, AS outage, multi-instance JWT assertion replay cache.

Use **test credentials/tokens only**. Never paste production secrets into test fixtures, CI logs, screenshots, issue trackers, or chat.

## 22. Production checklist

1. **Identify client type:** public SPA/native vs confidential Java/BFF/workload.
2. **Explicitly register method:** Basic/Post/JWT/mTLS/`none` matching the AS and client registration.
3. **Never mix identities:** client auth, user auth, token validation, and resource authorization are separate steps.
4. **Secret/key management:** secret manager/KMS/HSM/PKI, rotation, least privilege, and logging redaction.
5. **Use trusted AS endpoints:** HTTPS/TLS verification, trusted metadata, never forward credentials on unknown redirects.
6. **Protocol correctness:** Basic form encoding, Post only when required; one method per request.
7. **JWT assertions:** `iss/sub/aud/exp`, signed by the right client key, algorithm allowlist, `jti` anti-replay when required by policy.
8. **mTLS:** certificate mapping, chain/SAN/DN policy, or registered self-signed cert; never trust arbitrary proxy headers.
9. **PKCE/DPoP are not interchangeable:** PKCE prevents code interception; DPoP/tls-bound tokens prevent token replay per profile.
10. **Proper client credentials grant:** use confidential workloads, app-only principals, and least-privilege scopes/audience.
11. **Do not assume refresh tokens:** client credentials typically request new ATs via client authentication; monitor expiration/revocation.
12. **Independent API checks:** `iss`, `aud`, `exp`, scope, tenant, and object permissions, JWT/opaque validation.
13. **Incident plan:** revoke client secret/key, related tokens/grants, and handle unexpired access tokens.
14. **Negative and multi-node testing:** wrong method, JWT replay, algorithm confusion, cert mismatch, proxy spoofing, AS outage.

## 23. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client authentication (§2.3), confidential/public clients, and client credentials grant (§4.4).
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertion, `iss`, `sub`, `aud`, `exp`, and validation.
- [RFC 7521 — Assertion Framework for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7521): assertion framework for client authentication.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): `tls_client_auth`, self-signed certificate method, and access token binding.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `token_endpoint`, `token_endpoint_auth_methods_supported`, and discovery.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): token endpoint authentication, `client_secret_jwt`, `private_key_jwt`, and ID tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth client security, PKCE, token theft, and refresh token replay.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier` and `code_challenge`, distinct from client authentication.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof replay.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting opaque/JWT tokens at the RS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking grants/tokens, distinct from rotating client credentials.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): client registration, client credentials grant, and authorized-client management in Java.

**Key takeaway:** **Client authentication methods determine how an OAuth client proves its identity to the authorization server.** `client_secret_basic/post` use a shared secret, `client_secret_jwt/private_key_jwt` use signed JWT assertions, mTLS uses a client certificate, while public clients (`none`) have no secret and must rely on grant controls such as PKCE. **The client credentials grant represents an application/service principal, not automatically a user.** Even after the AS authenticates the client and issues an access token, the RS must still verify the issuer, audience, expiration, scope, tenant, object authorization, and necessary anti-replay mechanisms.
