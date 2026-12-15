# Tokens through reverse proxies

A client calls an API with `Authorization: Bearer <access-token>`, yet requests rarely **go straight to the Java application**. They may pass through a CDN, WAF, load balancer, reverse proxy, Kubernetes ingress, or API gateway. These components can terminate TLS, rewrite paths, manipulate headers, validate tokens, log traffic, cache responses, or route requests. Every step affects **token confidentiality, verifiability, and trust boundaries**.

For example: a browser calls `https://api.example.com/orders` with a valid access token. If the proxy strips `Authorization`, the resource server receives an unauthenticated request and returns `401`. If the proxy logs raw headers, a still-valid Bearer token can be stolen and replayed. If the API trusts a client-supplied `X-User-Id: admin`, an attacker can impersonate a user even while the issuer still mints JWTs securely.

In the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains how to transport JWT and opaque tokens across reverse proxies in OAuth 2.0/OpenID Connect (OIDC), protect access/refresh tokens and cookies, verify issuer–audience–scope, handle TLS, forwarded headers, logging/caching, and sender-constrained tokens (DPoP/mTLS).

> **Principle:** A reverse proxy is a **security boundary**, not merely an HTTP forwarding device. Client-supplied headers do not become proof of identity on their own; tokens are trusted only after full verification by an authorized component.

## 1. Where does a reverse proxy sit in the token's path?

A **reverse proxy** accepts connections on behalf of backend servers and forwards requests to the appropriate upstream. Production deployments often involve multiple hops:

~~~mermaid
flowchart LR
    C["Browser / mobile / service client"] -->|"HTTPS + Bearer access token"| E["CDN / WAF / edge"]
    E -->|"Trusted channel"| P["Reverse proxy / ingress"]
    P -->|"Trusted channel"| G["API gateway (if present)"]
    G -->|"Token or identity assertion"| A["Java resource server"]
    A -->|"Permission check"| DB["Data"]
    AS["Authorization server / OP"] -->|"JWKS / introspection"| A
~~~

These hops may be combined into one product or deployed separately. **Do not assume every hop shares the same level of trust**: internal ingresses, third-party CDNs, and API gateways have different access levels, logging behavior, and verification capabilities.

| Component | Responsibility | Misconfiguration Risk |
| --- | --- | --- |
| **Client** | Obtains/stores credentials and sends to the right API | Sends Bearer to wrong domain, places token in URL |
| **CDN/WAF/edge** | Terminates edge connections, filters and protects requests | Logs tokens, caches private data |
| **Proxy/ingress** | Forwards proper headers, host, scheme, and routes | Strips `Authorization`, allows spoofed forwarded headers, exposes tokens on internal HTTP |
| **API gateway** | May validate tokens and enforce shared policies | Trusts JWTs with wrong audience, emits unprotected identity headers |
| **Resource server** | Authenticates credentials and enforces resource permissions | Trusts spoofed `X-User-Id`, skips scope/tenant/ownership checks |
| **Authorization server** | Issues, inspects, revokes tokens, publishes JWKS | Issues wrong audience/scope, weakly protects refresh tokens |

### 1.1. Path of each token type

- **Access token:** intended for the **resource server**, typically sent via `Authorization: Bearer ...`; may be JWT or opaque.
- **ID token:** intended for the **OIDC client** to verify a user authentication event; never substitutes for an access token at an API.
- **Refresh token:** sent to the **authorization server/token endpoint** to obtain new tokens; never forwarded to business APIs.
- **Session cookie:** automatically sent by browsers according to domain/path/`SameSite`; typically used by web apps/BFFs with dedicated CSRF requirements.
- **DPoP proof:** accompanies a DPoP-bound access token and is verified against HTTP method, URI, token hash, and sender key.

Proxies must never "convert the purpose" of a token merely by swapping headers. Each credential has **distinct audiences, verification rules, and lifecycles**.

## 2. Forwarding Bearer tokens per protocol

RFC 6750 specifies the standard way to carry an access token in an HTTP request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

When a proxy forwards the token intact, the resource server must:

1. **JWT:** verify signature/JWS algorithm allowlist, trusted issuer keys, `iss`, `aud`, `exp`, `nbf`, token type/profile, and contract claims.
2. **Opaque token:** introspect/lookup over a trusted channel to check `active`, audience, scope, principal, and state.
3. **Authorization:** verify scope, tenant, membership, ownership, and policy on the actual record.

### 2.1. What proxies must preserve or normalize

| Property | Requirement | Why? |
| --- | --- | --- |
| `Authorization` | Preserve per contract without altering or moving to URL | Resource server needs the original credential for validation |
| HTTP method | Do not arbitrarily change `GET/POST/PUT/DELETE` | Endpoint policies, DPoP `htm`, and HTTP semantics |
| External scheme/host/path | Reconstruct only from trusted sources | Redirect URIs, absolute URLs, DPoP `htu` |
| `Cookie` | Forward only when the route actually requires it | Reduces session exposure and header bloat |
| Trace/request ID | Can be injected by trusted systems | For diagnostics, never as a credential |
| Request body | Do not mutate arbitrarily | Business integrity and request protection |

Nginx and similar proxies forward many HTTP headers by default, yet middleware, auth filters, ingress plugins, or custom policies can strip or alter `Authorization`. **Test along the actual request path**, not only by calling the API directly.

### 2.2. Never put access tokens in the query string

~~~text
DO NOT DO THIS:
GET /orders?access_token=<secret> HTTP/1.1

DO THIS INSTEAD:
GET /orders HTTP/1.1
Authorization: Bearer <secret>
~~~

URLs can appear in browser history, proxy access logs, referers, analytics, and cache keys. RFC 6750 mentions URI queries only while warning of their risks; modern applications should **prefer the Authorization header over HTTPS**. Never use redirects to pass credentials to untrusted origins.

## 3. TLS termination and securing every hop

Proxies commonly terminate TLS at the edge and forward requests upstream:

~~~text
Model A:
Client -- HTTPS --> Proxy -- internal HTTP --> Java API

Model B:
Client -- HTTPS --> Proxy -- HTTPS/mTLS --> Java API
~~~

In Model A, `Authorization` travels in plaintext **across the internal hop**. A Kubernetes cluster network or private subnet **does not guarantee** freedom from eavesdropping or tampering. With a Bearer token, any captured copy can be replayed before `exp` or before revocation takes effect.

| Model | Advantage | Caveat |
| --- | --- | --- |
| TLS to edge, internal HTTP | Simple | Must accept internal plaintext risk per threat model; strict network controls required |
| TLS re-encryption to backend | Protects tokens on the next hop | Verify upstream certificate, CA, SNI, and hostname |
| mTLS between proxy and backend | Encryption + mutual authentication | Does not replace user auth, token validation, or resource authorization |
| TLS passthrough | Backend directly sees original client TLS | Proxy loses some L7 inspection features; useful when raw client cert is needed |

**Recommendation:** protect inter-component links per your threat model, ideally using TLS/mTLS or an equivalent channel. Never disable upstream certificate verification just to work around a deployment snag.

### 3.1. HTTPS does not create API permissions

TLS proves the connection reached an accepted server/certificate; it does not prove the caller holds `orders.write`. The API must still verify credentials, issuer, audience, scope, and data permissions.

### 3.2. Proxies can read secrets

At a TLS termination point, the proxy can inspect Bearer tokens and cookies. Restrict who can enable packet capture, debug traces, request dumps, APM instrumentation, access/error logs, and backups. "Internet HTTPS" cannot protect tokens from a compromised proxy.

## 4. Two authentication patterns behind reverse proxies

### 4.1. Proxy forwards the token; resource server validates it

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant P as Reverse proxy
    participant API as Java resource server
    participant AS as Authorization server
    C->>P: HTTPS + Authorization Bearer AT
    P->>API: Forward AT over protected channel
    API->>AS: JWKS or introspection per config
    AS-->>API: Trusted keys/metadata
    API->>API: Validate token, scope, tenant, ownership
    API-->>P: 200 / 401 / 403
    P-->>C: Response
~~~

**Advantage:** every API enforces its own exact audience and policy without trusting self-asserted identity headers. **Trade-off:** the original bearer token travels further inside the network, requiring transport/log protection and proper JWKS/introspection caching and revocation handling.

### 4.2. Gateway validates and issues an identity assertion

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API gateway
    participant B as Backend
    C->>G: Bearer access token
    G->>G: Validate cryptography, issuer/audience, policy
    G->>G: Strip caller-supplied identity headers
    G->>B: Signed assertion / protected identity over mTLS
    B->>B: Verify source/assertion + business authorization
    B-->>G: Response
    G-->>C: Response
~~~

Pattern B is secure **only when**:

1. The backend **cannot be called directly** by an attacker to bypass the gateway.
2. The gateway **strips/overwrites** `X-User-Id`, `X-Roles`, `X-Tenant-Id`, `X-Authenticated-User`, and any caller-supplied identity headers.
3. The assertion has an authenticatable issuer, integrity protection, explicit audience/recipient, short lifetime, and contract-compliant claims; or uses a strongly authenticated gateway–backend connection with strict policy.
4. The backend verifies the **source and assertion**, rather than trusting a header merely because its name starts with `X-`.
5. The backend still checks scope, tenant, ownership, resource state, and business rules.

**A gateway verifying a token does not make every downstream header trustworthy.** Token exchange, identity assertions, and pass-through are distinct contracts; never turn an ID token into an access token by rewriting `aud`.

## 5. When `Authorization` disappears along a hop

The client sends Bearer, yet the Java backend receives:

~~~http
GET /api/orders HTTP/1.1
Host: orders.internal.example
Accept: application/json
~~~

When the backend returns `401`, diagnose in order:

1. Did the client send `Authorization` to the right **API origin**, or was it only a CORS preflight?
2. Does a CDN/WAF/edge policy strip `Authorization` or redirect to another host?
3. Did the reverse proxy overwrite the header to empty, misroute rewrites, or use `auth_request` in a way that alters credentials?
4. Did the API gateway **intentionally** validate and drop the header while the backend is still configured to require Bearer?
5. Does the backend have the right Bearer token resolver and Spring Security filter chain?
6. Did an upstream hop reject or truncate headers due to size limits before reaching Java?

**Never "fix" this by disabling authentication filters.** Measure header presence and **byte length** across hops in a test environment without logging real tokens.

### 5.1. CORS preflight differs from Bearer requests

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

Preflight requests normally **do not carry access tokens**. Proxies and Spring must handle `OPTIONS` and CORS headers per origin/method/header policy before the browser sends the real request. **CORS is not an authentication mechanism** and does not protect APIs from non-browser clients; the API must still validate the Bearer token.

### 5.2. Caller-supplied identity headers are not proof

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
X-User-Id: admin
X-Role: super-admin
~~~

If the backend uses these headers to construct `Authentication`, an attacker can impersonate anyone. **Trust only** verified Bearer tokens or identity assertions from a trusted source; if a gateway generates headers, strip client values and block bypass paths.

## 6. How much should `Forwarded` and `X-Forwarded-*` be trusted?

An internal backend may not know the public scheme or host. A proxy can attach:

~~~http
Forwarded: for=192.0.2.45;proto=https;host=api.example.com
X-Forwarded-For: 192.0.2.45
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
~~~

The `Forwarded` header is defined in **RFC 7239**; `X-Forwarded-*` are implementation conventions. **Clients can also forge all of these headers.**

| Header | Purpose | Risk if Trusting Client Input |
| --- | --- | --- |
| `Forwarded` | Carries `for`, `proto`, `host` across hops | Trusting fabricated hop chains |
| `X-Forwarded-For` | Client/proxy IP chain | Bypassing IP allowlists/rate limits if parsed loosely |
| `X-Forwarded-Proto` | Public scheme | Wrong redirect schemes or insecure cookie flags |
| `X-Forwarded-Host` | Public host | Host-header injection, callback/password-reset poisoning |
| `X-Forwarded-Port` | Public port | Generating wrong absolute URLs or loosening routing |

### 6.1. Required trust boundaries

1. Define a list of **trusted proxies/hops** by IP range or authenticated connection.
2. At the outermost edge you control, **strip untrusted forwarded headers** and set fresh metadata from the actual connection.
3. If an upstream CDN is trusted, process the proxy chain strictly per trusted hops; never blindly take the first element of `X-Forwarded-For` without checking provenance.
4. Restrict allowed **public hosts and schemes** when building redirect URIs, OIDC callbacks, or verifying DPoP.
5. Enable forwarded header support on the backend **only when proxy connections are controlled**; block direct Internet access.

**Nginx note:** `$proxy_add_x_forwarded_for` appends `$remote_addr` to any existing `X-Forwarded-For` header. If clients can supply spoofed IPs in the incoming header, the result retains those spoofed IPs. At the first trusted edge, overwrite untrusted values or enforce a clear trusted-hop policy.

### 6.2. Impact on OAuth redirects

An application behind a proxy may need `redirect_uri=https://app.example.com/login/oauth2/code/provider` while seeing `http://internal:8080` locally. Never fix this by allowing wildcard redirect URIs at the authorization server or trusting arbitrary `X-Forwarded-Host` headers. Configure a **pinned public origin**, exact redirect URIs, and proper forwarding trust.

## 7. Nginx example forwarding Bearer tokens

The snippet below illustrates a **first-trusted-edge HTTPS reverse proxy** forwarding requests to a Java API over HTTPS. Paths, certificates, and upstreams are placeholders; **this is not a complete production configuration**.

~~~nginx
upstream orders_backend {
    server orders.internal.example:8443;
}

server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-key.pem;

    location /api/ {
        proxy_pass https://orders_backend;

        # Fixed public host matching the registered virtual host.
        proxy_set_header Host api.example.com;
        proxy_set_header X-Forwarded-Host api.example.com;
        proxy_set_header X-Forwarded-Proto https;

        # First trusted edge: do not append caller-supplied XFF.
        # If an upstream CDN exists, a different trusted-hop policy is needed.
        proxy_set_header X-Forwarded-For $remote_addr;

        # Forward credential intact; never move it into the URL.
        proxy_set_header Authorization $http_authorization;

        # Verify backend TLS, including CA/SNI/hostname.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/upstream-ca.pem;

        # If proxy_cache is enabled elsewhere, never cache
        # requests carrying Authorization or Cookie.
        proxy_cache_bypass $http_authorization $http_cookie;
        proxy_no_cache     $http_authorization $http_cookie;
    }
}
~~~

### 7.1. Limitations of this example

- `proxy_set_header Authorization $http_authorization` **only forwards the header**; it does not verify signatures, issuer, or scope.
- `proxy_ssl_verify on` requires the right CA, matching SNI/hostname, and valid certificates; never disable it due to a bad cert.
- `X-Forwarded-For $remote_addr` at the first trusted edge avoids **copying caller-supplied IPs**. If a CDN sits in front, `$remote_addr` will be the CDN IP, requiring `real_ip` configured strictly for verified CDN ranges.
- Fixed `Host`, `X-Forwarded-Host`, and `X-Forwarded-Proto` suit a single public endpoint. For multiple valid hosts, use explicit mappings/allowlists.
- Other proxy headers or custom identity headers may still pass through; if the backend relies on them, **strip/overwrite them at the edge** per trust contract.
- `proxy_cache_bypass` and `proxy_no_cache` do not replace `Cache-Control`, cache keys, or CDN rules at other hops.
- Logging, TLS policy, rate limits, max header sizes, timeouts, route integrity, and DPoP/mTLS handling require separate configuration and testing.

If a Bearer API route does not use cookies, **consider stripping `Cookie`** to minimize session exposure. Never strip cookies on BFF/session routes that need them for sessions, CSRF, or login flows.

## 8. Java/Spring Security behind a reverse proxy

In **Spring Boot 3 / Spring Security 6**, the application may need to interpret forwarded headers to construct public URLs:

~~~yaml
# Enable only when the backend receives traffic via a trusted proxy that strips spoofed headers.
server:
  forward-headers-strategy: framework

spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com
~~~

`forward-headers-strategy: framework` does not validate proxy IPs or connections by itself. **Never enable it and expose the backend directly to the Internet.** `native` or container-specific settings have their own trusted proxy rules; verify actual behavior on Tomcat, Jetty, or your ingress.

### 8.1. Resource server must validate JWTs independently

Example `JwtDecoder` verifying issuer, audience, and timestamps against trusted keys, combined with `SCOPE_` authorities:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {
    private static final String ISSUER = "https://auth.example.com";
    private static final String AUDIENCE =
        "https://api.example.com/orders";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://auth.example.com/.well-known/jwks.json")
            .build();

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null &&
                    jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Wrong audience", null)
            );
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audience
        ));
        return decoder;
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))
            .build();
    }
}
~~~

**Do not treat this as a complete production config:** you must still enforce algorithm and key policies, token type/profile, required claims, tenant/ownership checks, revocation, and CSRF if ambient credentials are used. Never weaken validation in the Java API to work around a proxy bug.

### 8.2. Opaque tokens through the same reverse proxy

For opaque access tokens, the proxy forwards `Authorization` the same way, while the API uses token introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: <secret-from-protected-configuration>
~~~

In real projects, secrets must come from a **secret manager or protected configuration**, never committed in plaintext to a repo. Introspection requires TLS and API authentication to the AS; the resource server must still check audience, scope, principal, `active` status, and resource permissions.

## 9. Never use `X-Forwarded-For` as user or tenant authorization

`X-Forwarded-For` helps with rate limiting or incident analysis, yet **an IP address is not a user identity**. `X-Forwarded-Host` helps reconstruct URLs, yet it does not prove organizational permissions.

Example:

~~~http
GET /api/tenants/globex/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token-for-acme>
X-Forwarded-For: 10.0.0.1
X-User-Id: admin
~~~

The API must reject the request if the token was not issued for Globex or the user does not own order 42. Data queries must bind the tenant from a **verified source**:

~~~sql
SELECT *
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id;
~~~

`:verified_tenant_id` must never come from `X-Tenant-Id` or the client's URL and be treated as authorization. Mismatches must be rejected, even if the Bearer token has a valid signature.

## 10. DPoP through a proxy: methods and URLs may be rewritten

**DPoP (RFC 9449)** binds an access token to a public/private key pair using a **per-request proof JWT**. Illustrative payload:

~~~json
{
  "htm": "GET",
  "htu": "https://api.example.com/orders/123",
  "iat": 1800000000,
  "jti": "unique-proof-id-001",
  "ath": "<base64url-sha256-of-access-token>"
}
~~~

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-proof-jwt>
~~~

A proxy might receive the public URL `https://api.example.com/orders/123` and rewrite it internally to `http://orders:8080/internal/orders/123`. If the DPoP verifier compares `htu` against the **internal URL**, valid proofs fail. If the verifier trusts a spoofed `X-Forwarded-Host` from the client, an attacker can manipulate the verification context.

**Proper design:**

1. Define **where DPoP is verified**: trusted gateway or resource server.
2. Use a **normalized and trusted external request URI** for `htu` and the actual method for `htm`, following RFC 9449 URI matching rules.
3. Verify the DPoP proof signature, `iat`, unused `jti`, `ath` matching the access token, and server-issued nonce if required.
4. Match the proof's key thumbprint against the access token's `cnf.jkt` or trusted confirmation claim.
5. Never fall back to **plain Bearer** when a DPoP-bound token lacks a proof or fails sender binding.

**Access-token JWT signature verification and DPoP proof verification are separate checks.** Forwarding the `DPoP` header through a proxy does not prevent replay by itself; a replay cache and proper key-binding checks are required.

## 11. mTLS-bound tokens across TLS termination

With an **mTLS-bound access token (RFC 8705)**, the token may bind to the client certificate thumbprint, such as `cnf["x5t#S256"]`. The resource server must verify that the matching client certificate was authenticated.

If client TLS terminates at the gateway, the backend **does not directly see the original certificate**. A header like:

~~~http
X-SSL-Client-Cert: <certificate-information>
~~~

**is untrustworthy if internet callers can send it themselves**. The gateway must strip spoofed headers, verify the client cert itself, and forward the result over a trusted channel or signed identity assertion. The backend must verify the source/assertion. **mTLS between gateway and backend** only authenticates the gateway–backend link; it does not prove an end-user client holds a valid certificate-bound token.

Service meshes may inject `X-Forwarded-Client-Cert` or similar metadata: know **which hop sets it, which hop strips it, and who is trusted**, never treating a header name as authorization.

## 12. BFFs, cookies, and refresh tokens through proxies

With a **Backend for Frontend (BFF)**, the browser typically receives no OAuth access/refresh tokens. It sends only a **session cookie** to the BFF; the BFF stores OAuth credentials server-side and calls APIs.

~~~http
GET /dashboard/orders HTTP/1.1
Host: app.example.com
Cookie: __Host-app-session=<opaque-session-id>
~~~

~~~http
Set-Cookie: __Host-app-session=<random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The proxy must respect cookie flags, public scheme, and routing; **never strip `Secure` just because proxy → backend uses internal HTTP**.

**`HttpOnly` does not prevent CSRF on its own**: the browser still sends cookies on matching requests. Enforce proper `SameSite` policies, CSRF tokens/Origin checks for state-changing operations, session rotation/fixation protection, and object authorization.

**Refresh tokens belong at the AS token endpoint**, not business APIs. The BFF or OAuth client must protect refresh tokens and rotation/revocation flows separately; proxies must route `/oauth2/token`, `/userinfo`, and business endpoints according to clear trust boundaries.

## 13. Caching, redirects, and logging across hops

### 13.1. Never shared-cache private responses

If a CDN caches User A's `GET /orders` and serves it to User B, data has leaked even though both tokens were valid. For personal or sensitive data:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
~~~

`private` bars shared caches from storing responses; `no-store` bars storage altogether. **Verify actual CDN/proxy behavior**; never assume `Authorization` automatically disables caching in every custom cache. Where caching is strictly required, cache keys and policies must isolate user/tenant/resource under dedicated security review.

### 13.2. Redirects and Bearer tokens

A proxy or backend might return a redirect from `api.example.com` to another host. HTTP clients handle `Authorization` differently on redirects; some strip it cross-origin while custom clients may keep sending it.

- Avoid unnecessary redirects on credential-bearing routes.
- Never forward `Authorization` to untrusted origins; configure clients to restrict redirects.
- Never build `Location` headers from uncontrolled `Host` or `X-Forwarded-Host` values.
- For mutating requests, respect `301/302/307/308` semantics and enforce idempotency on retries.

### 13.3. Redact logs, tracing, and APM

**Never log raw** `Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, refresh tokens, authorization codes, or client secrets in access/error logs, tracing spans, WAF samples, or exception dumps.

Safer operational event:

~~~json
{
  "request_id": "req-18ac",
  "route": "/api/orders",
  "status": 401,
  "auth_error": "invalid_token",
  "issuer_alias": "auth-primary",
  "authorization_present": true,
  "authorization_header_bytes": 1640,
  "proxy_hop": "ingress"
}
~~~

Values above are illustrative. If correlation across the same token is needed, use an **HMAC fingerprint with a dedicated protected audit key** or policy-compliant identifier—never log raw tokens or prefixes of tokens. Configure redaction **at every hop**, including CDN, WAF, and ingress.

## 14. Header size limits and transport errors

JWTs packed with excessive `groups`/`roles` can grow to multiple KiB. Combined `Authorization`, cookies, and trace headers can exceed a hop's limit **before reaching the Java API**.

| Response / Signal | Distinction to Make |
| --- | --- |
| `431 Request Header Fields Too Large` | A single header or total headers exceeded proxy/server threshold |
| `400 Bad Request` | May indicate syntax or header size error, depending on implementation |
| `414 URI Too Long` | URL too long, potentially from embedding tokens in query strings |
| `401 Unauthorized` | Credential missing, invalid, or rejected |
| `403 Forbidden` | Credential authenticated successfully, yet lacks permission |
| `502/503` | Upstream, TLS, routing, or availability failure |

**There is no universal header limit across all devices.** HTTP/2 and HTTP/3 compress headers (HPACK/QPACK) yet still enforce uncompressed header-list limits. Check **per-header and aggregate limits** across every hop. Prefer trimming bloated claims, using concise tokens, and adopting BFF/opaque tokens before simply raising proxy limits indiscriminately.

## 15. When gateway and backend disagree on validation

The gateway may accept a token's signature while the API returns `401` for wrong `aud`, or `403` for missing scope/ownership. Never jump to the conclusion that the proxy "corrupted the token."

| Gateway | Backend | Likely Cause |
| --- | --- | --- |
| Pass-through | `401` | Token missing/invalid/expired or header was dropped |
| Accepted JWT signature | `401` | Gateway lacked issuer/audience/type validation |
| Verified token | `403` | Business scope/tenant/ownership requirements unmet |
| DPoP verified at one hop | `401` at another hop | Public URL differs from internally rewritten URL |
| Emitted identity header | Backend rejects | Missing trusted-source assertion or mTLS |
| Proxy returns `431` | No application log | Headers rejected before reaching API |

Investigation order:

1. Propagate a request ID across hops and pinpoint the **first hop** returning an error.
2. Classify the failure: transport vs. authentication vs. authorization.
3. Record **presence/absence of `Authorization` and byte length**; never log the token.
4. Inspect filtered metadata: issuer alias, audience match, algorithm/signature status, expiry, and token type.
5. Audit forwarded/identity header sanitization and any proxy-bypass routes.
6. Check backend scope, tenant, and ownership checks; retest along the **real production route**.

Never fix errors by disabling the JWT decoder, dropping `aud` checks, disabling CSRF carelessly, or trusting `X-User-Id`.

## 16. Real-world scenarios

**Scenario A — Client holds a token, yet backend always returns 401.** A proxy sets `Authorization` to an empty string. The API receives no Bearer token.

**Analysis:** credential transport bug, not an RSA key issue. Inspect each hop with non-secret header-presence/length checks and restore forwarding per contract.

**Scenario B — Valid JWT, yet API B returns 401.** The access token has `aud=orders-api`, and the gateway routes the request to `payments-api`.

**Analysis:** Payments API rightly rejects the wrong audience. Fix gateway routing or AS scope/resource configuration; never remove `aud` checks.

**Scenario C — Password-reset URL points to an attacker domain.** Proxy/backend trusts client-supplied `X-Forwarded-Host` to build links.

**Analysis:** Host-header injection. Pin canonical origins, strip spoofed forwarding headers, and test redirect/URL generation.

**Scenario D — DPoP proof fails despite valid keys.** Gateway rewrites `/orders/123` to `/internal/orders/123`, and the API checks `htu` against the internal URL.

**Analysis:** Supply a trusted external URI per RFC 9449; never fix this by removing `htu` validation.

**Scenario E — Tenant Acme's admin reads Globex's data.** Gateway validates the access token, yet the backend trusts `X-Tenant-Id` and looks up orders by ID alone.

**Analysis:** Missing object authorization and header trust failure. The backend must match the record's owning tenant against the verified token/assertion tenant.

**Scenario F — JWT appears in WAF logs.** WAF sampling saves full request headers on blocked requests.

**Analysis:** The WAF has become a credential exposure source; implement redaction, restrict log access and retention, revoke affected tokens/grants, and investigate replay.

## 17. Integration test suite

| Test Case | Expected Outcome |
| --- | --- |
| Valid Bearer token traverses all hops | API receives proper credential and enforces permissions |
| A proxy strips `Authorization` | `401`, pinpointing the failing hop |
| JWT with wrong signature/algorithm/issuer/audience/`exp` | API rejects |
| ID token sent in place of access token | API rejects wrong type/audience |
| Opaque token with `active=false` | Rejected via introspection |
| Refresh token sent to business API | Not accepted as an access token |
| Caller spoofs `X-User-Id: admin` | Proxy strips; backend grants no privilege |
| Caller spoofs `X-Forwarded-Host` | Does not alter public URLs or redirects |
| Caller spoofs `X-Forwarded-For` | Does not bypass IP-based policy |
| Calling backend directly on its port | Blocked or still enforces full authentication |
| Invalid/untrusted upstream certificate | Proxy does not skip TLS verification |
| CDN caching enabled while two users call same path | No private response leakage |
| Headers exceed hop size limit | Proper transport error returned without logging token |
| Browser sends CORS `OPTIONS` without token | Preflight succeeds properly |
| DPoP proof with public URI while proxy rewrites path | `htu` matched against trusted external URL |
| DPoP-bound access token sent as plain Bearer | Rejected for missing sender binding |
| mTLS-bound token with spoofed cert header | Rejected |
| Valid scope token targeting another tenant | API denies per resource policy |
| Redirect to host outside allowlist | Bearer not forwarded to that host |
| BFF session cookie across TLS termination | `Secure`, CSRF, and sessions work properly |
| Logs/tracing across all hops | Zero raw credentials |

Run **integration tests through real proxies or production-equivalent configs**. Mocking `JwtDecoder` in a Java unit test does not prove your ingress forwards tokens, sanitizes headers, or verifies upstream TLS.

## 18. Mistakes to avoid

| Misconception | Why is it wrong? | Right Approach |
| --- | --- | --- |
| "HTTPS on the public Internet is enough." | Internal HTTP can expose Bearer tokens | Protect every hop per threat model |
| "If the proxy can reach the backend, the user is valid." | Connectivity does not prove user/role | Validate tokens/assertions and resource policy |
| "`X-Forwarded-For` is definitely the user's IP." | Can be spoofed or misparsed | Trusted-hop policy and header stripping |
| "If `X-User-Id` came from the proxy, trust it." | Callers can inject it unless stripped and bypass blocked | Verify source/assertion |
| "Gateway verified the signature, so skip `aud`." | Tokens for another API still have valid signatures | Enforce issuer/audience/type |
| "`HttpOnly` cookies make POST safe." | Browsers still attach cookies automatically | Enforce CSRF protection and authorization |
| "DPoP only needs signature verification." | Proofs must also match method/URL/token/nonce | Verify `htu`, `htm`, `ath`, `jti`, and binding |
| "Enabling forwarded header support is automatically safe." | Frameworks do not automatically verify proxies | Trust only controlled hops |
| "A valid JWT lets shared caches store all responses." | Leaks data across users/tenants | Isolate caches or use `private`/`no-store` |
| "Raising header limits fixes all 401 errors." | 401 may indicate invalid tokens or stripped credentials | Classify error and trace the hop |

## 19. Production checklist

1. **Map the full path:** client → CDN/WAF → proxy → gateway → API; document trust, TLS, and responsibilities per hop.
2. **Classify credentials:** access tokens, ID tokens, refresh tokens, session cookies, DPoP proofs, and mTLS certs have distinct purposes.
3. **Secure TLS:** verify upstream CA/SNI/hostname, enforce network segmentation, and restrict proxy admin privileges.
4. **Forward `Authorization` cleanly:** never drop/alter or move to URLs; if the gateway terminates auth, issue trusted assertions.
5. **Sanitize forwarded/identity headers:** `Forwarded`, `X-Forwarded-*`, `X-User-Id`, `X-Roles`, cert headers; block direct bypasses.
6. **Pin public origins and OAuth redirects:** prevent Host injection and callback poisoning.
7. **Preserve token validation:** algorithms/keys, `iss`, `aud`, `exp`, `nbf`, type/profile, or opaque `active`.
8. **Preserve resource authorization:** scope, tenant, membership, ownership, business state, and revocation policy.
9. **Validate DPoP/mTLS bindings:** obtain external URIs/certificates from trusted sources.
10. **Protect cookies and CSRF** for BFFs/sessions; never forward refresh tokens to resource APIs.
11. **Redact logs and control caching:** never store credentials, never shared-cache private data; secure traces/metrics.
12. **Set operational bounds:** header limits, timeouts, rate limits, JWKS/introspection caching.
13. **Test the real production path:** CORS, header loss/spoofing, 401/403/431, upstream TLS, redirects, and DPoP rewrites.
14. **Prepare leak response:** revoke affected tokens/grants/sessions, audit log sinks, and contain replay.

## 20. References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport, errors, and credential leak risks.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, authentication, redirects, and status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): response caching and `Cache-Control`.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): `Forwarded`, `for`, `proto`, `host`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, `htu`/`htm`, replay, and sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating OAuth risks and protecting tokens.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder`, issuer, and claims.
- [Spring Boot — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/reference/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): forwarded headers when deployed behind proxies.
- [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): HTTP header security practices.

**Key takeaway:** **Tokens passing through a reverse proxy remain credentials that must be protected and verified at trust boundaries.** Keep `Authorization` compliant with the contract, secure every hop with TLS or an appropriate channel, trust forwarded/identity headers only from controlled proxies, prevent token exposure in logs/caches/redirects, and validate DPoP/mTLS in the right context. Whether the gateway or the API validates the token, the final access decision must enforce **issuer, audience, timestamps, scope, tenant, and resource permissions**.
