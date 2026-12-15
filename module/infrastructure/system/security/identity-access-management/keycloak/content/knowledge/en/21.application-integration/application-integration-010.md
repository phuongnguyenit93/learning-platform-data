# Reverse Proxy or API Gateway in Front of the Application

Placing a reverse proxy or API gateway in front of an application can help centralize TLS, routing, authentication, and part of access control. However, merely inserting a proxy into the network path does not automatically protect the application with Keycloak. You must explicitly define what the proxy does, how identity is passed to the backend, and on what basis the backend trusts that result.

This lesson uses a system with `portal.example.org`, a gateway, and an internal application `learning-app`. Keycloak serves the `platform-prod` realm at `identity.example.org`. The principles apply across platforms and languages, independent of Java or Spring.

## 1. Choose the Proxy's Role Before Configuring

Three common patterns must be distinguished:

| Pattern | Role of Proxy/Gateway | Authentication Role of Application |
|---|---|---|
| Routing proxy | Terminates TLS, forwards requests, load balances | Application integrates OIDC or validates tokens itself |
| OIDC login gateway | Acts as OIDC client, logs users in, and manages sessions | Application receives identity via a trust contract or designed token mechanism |
| Bearer API-protecting gateway | Verifies access tokens, checks gateway-level conditions | API continues enforcing delegated controls, especially object-level permissions |

A single product can support multiple roles, yet each route needs explicit behavior. Never describe every `reverse_proxy` configuration as "having SSO."

Also separate two positions: a proxy in front of the application and a proxy in front of Keycloak. They may share infrastructure, but Keycloak's forwarded-headers configuration does not replace authentication integration for `learning-app`.

## 2. Gateway Acting as the OIDC Client

This model is useful when placing a login layer in front of web applications, especially applications capable of trusting an identity interface from a controlled proxy.

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway / OIDC client
    participant K as Keycloak
    participant A as learning-app
    B->>G: Open protected page
    G-->>B: Redirect to Keycloak
    B->>K: Log in or use SSO
    K-->>B: Redirect to gateway callback with code
    B->>G: Callback
    G->>K: Exchange code, authenticate client, and verify transaction
    K-->>G: Tokens per configuration
    G-->>B: Gateway session cookie
    B->>G: Subsequent request with cookie
    G->>G: Check session and access policy
    G->>A: Request with trusted identity context
    A->>A: Check permissions and process business logic
    A-->>B: Result via gateway
```

Because the gateway is a server-side component, it can hold client credentials within a protected boundary. When using a confidential client, credentials still require management and rotation; PKCE can add binding to the code exchange step per integration. The browser only receives an appropriate session cookie and never needs the gateway's client secret.

### 2.1. The Gateway's Keycloak Client

A target configuration may include:

```text
Client ID: portal-gateway
Issuer: https://identity.example.org/realms/platform-prod
Flow: Authorization Code
Callback: https://portal.example.org/oidc/callback
Client authentication: per chosen backend method
PKCE: S256 per integration capability and policy
Post logout redirect: registered portal destination
```

This is a design contract, not a ready-to-paste configuration file for a specific gateway product. Cross-check gateway, OIDC library, and Keycloak versions when deploying.

The Redirect URI must be the callback the gateway actually serves. Do not register a broad wildcard to hide callback errors. `state`, `nonce`, code, and PKCE must be handled properly per protocol; the gateway must also validate issuer and relevant token conditions.

Some products support Keycloak/OIDC natively; others require an auxiliary authentication service. For example, [OAuth2 Proxy](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/) provides OIDC and session configurations, while how it attaches to the proxy depends on deployment topology.

### 2.2. Gateway Session Differs from Keycloak SSO Session

The gateway cookie represents the session between browser and gateway. Keycloak's cookie serves SSO at the identity provider. Clearing one cookie does not automatically terminate all remaining sessions.

If the gateway keeps tokens in a server-side session store, protect that store and restrict access. If using cookies containing signed or encrypted state, accurately understand cookie contents, size, expiration, and key rotation mechanisms. Never assume every gateway stores tokens in the same place.

Session cookies require `Secure`, `HttpOnly`, appropriate domain/path scoping, and `SameSite` compatible with the login flow. `SameSite` does not replace full CSRF defense for cookie-authenticated write operations.

## 3. Gateway Verifying Bearer Tokens for APIs

For APIs accepting access tokens, the gateway can validate tokens without initiating browser login on every request.

```text
Client with access token
    -> Gateway verifies issuer, audience, signature, and expiration
    -> Gateway applies delegated access control
    -> API checks resource, tenant, and business logic
```

The gateway may verify JWTs via JWKS or use introspection per supported mechanisms. Know caching behavior, freshness bounds, and fallback behavior when keys cannot be fetched or dependencies are unreachable.

Successful login at the gateway does not automatically ensure a token fits every backend API. If passing access tokens to `learning-api`, the token must carry the right audience and permissions for that API. Never take an ID Token meant for the gateway as an API access token simply because it holds user info.

For API requests, missing or invalid tokens typically require a structured error response, such as `401`, for the client to handle. Never default to redirecting all API requests to an HTML login page. Authenticated requests lacking sufficient permission must be distinguished from authentication errors, typically via `403` per contract.

If the same domain serves both web pages and APIs, explicitly define which routes use browser sessions and which use bearer tokens. Specifically, never allow an incidental cookie to satisfy or bypass bearer requirements on an endpoint intended to be token-protected.

## 4. Identity Contract Between Gateway and Backend

There are two main ways an application receives identity.

### 4.1. Forwarding the Token for the Backend to Verify

The gateway forwards the appropriate access token to the backend. The backend verifies the token and authorizes per the API contract.

This keeps cryptographic proof at the backend, yet requires controlling where tokens are forwarded. Never forward a bearer token to arbitrary upstreams based on a caller-chosen URL. If the gateway calls multiple services, determine which token suits each audience and delegation model.

The gateway and API must agree on issuer, algorithms, audience, and key rotation handling. When the two layers return different outcomes, investigate the configuration mismatch instead of arbitrarily disabling checks at one layer.

### 4.2. Backend Trusts a Gateway-Generated Assertion or Header Set

For applications designed for a trusted proxy, the gateway can convey identity across an agreed interface. Illustrative example:

```http
GET /courses HTTP/1.1
Host: learning-app.internal
X-Authenticated-Issuer: https://identity.example.org/realms/platform-prod
X-Authenticated-Subject: user-id-7c12
X-Authenticated-Client: portal-gateway
```

These header names are lesson conventions, not OIDC standards or default headers of every gateway.

An unsigned plain header is trustworthy only within a protected transport boundary and from a verified sender. The backend must know the request came from an authorized gateway; merely seeing a header named "Authenticated" proves nothing.

Minimum conditions of this contract include:

- External clients must not be able to preserve or inject identity headers consumed by the backend.
- The gateway strips or overwrites incoming corresponding values and regenerates them from authenticated context.
- The backend accepts connections only from authorized gateways or intermediaries enforcing the same bindings.
- The gateway–backend channel is appropriately protected; use workload-to-workload authentication when required by architecture.
- The backend rejects requests missing or carrying conflicting identity, rather than falling back to a default user.

RFC 9700 requires reverse proxies to sanitize security-relevant headers and protect communication paths to applications; see [TLS Terminating Reverse Proxies](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.13).

If using signed assertions instead of bare headers, the backend must still verify internal issuer, audience, expiration, request bindings, or other designed conditions. Creating a JWT alone does not make the two-party contract complete.

### 4.3. Choosing Stable Identifiers

Prefer the issuer and subject pair for identity recognition per the OIDC model. Email or display name can change and may be unsuitable as a unique account key.

If forwarding groups or roles, establish clear schemas, size limits, and authorization rules. Never allow a caller to add an `X-Roles: admin` header that the backend merges with trusted roles.

Also define rules when a request carries both a bearer token and identity headers pointing to different subjects. Each route should have one designated authoritative identity source rather than arbitrarily picking whichever value is convenient.

## 5. Blocking Bypass Paths Is Part of Authentication

Suppose the gateway requires login, yet `learning-app` is also exposed via another load balancer. If the backend trusts identity headers alone, a caller could hit the secondary endpoint directly and forge headers.

Paths to audit include:

| Access Path | What to Verify |
|---|---|
| Other public domains | Do they enforce the same authentication controls or miss them? |
| Direct backend IP or port | Is access permitted outside the gateway? |
| Ingress, NodePort, or internal services | Can other workloads spoof the gateway? |
| Admin/debug endpoints | Are they publicly routed or using weaker controls? |
| WebSockets, gRPC, or legacy endpoints | Do they pass through equivalent checks? |

"Internal network only" does not automatically mean every caller is trustworthy. A compromised workload or another tenant in the same infrastructure can become a source of forged requests. Designs can combine network constraints, workload identity, and backend token verification depending on requirements.

If an application genuinely requires a direct path for background tasks, that path needs its own authentication mechanism, authorization, and auditing. Never leave it as an unbounded unauthenticated exception.

## 6. Authentication at the Gateway Does Not Replace Business Authorization in the App

The gateway usually sees method, path, identity, and some claims. It can block a route group or require coarse-grained permissions.

Only the application fully knows which tenant owns a document, whether an invoice can still be edited, or whether a record belongs to the user. Responsibilities must be clearly assigned:

| Control | Where Sufficient Context Usually Exists |
|---|---|
| Token has valid issuer and audience | Gateway/API per design |
| User may enter administrative area | Gateway or designated application layer |
| Permitted to view this specific tenant's course | Application or enforcement point with object-level data |
| Permitted to approve an invoice in its current state | Business layer tied to live data |

If using Keycloak Authorization Services as the PDP, the gateway or API can act as the PEP. The enforcement point must query the exact resource/scope and block before side effects. OIDC authentication at the gateway alone does not mean every request has been evaluated by Authorization Services.

Never check permissions on one path and then rewrite to a route with different semantics without assessing impact. Method, final path, resource, and scope must match between decision point and execution point.

## 7. Auxiliary Authentication Services and Subrequests

A proxy can send a subrequest to an authentication service to decide whether the main request proceeds. That service manages Keycloak integration and returns results per the proxy's contract.

For example, NGINX `auth_request` allows when the subrequest returns `2xx`, rejects accordingly on `401` or `403`, and treats other codes as errors. The mechanism is described in [NGINX auth_request documentation](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html).

That does not mean you can point the subrequest straight at Keycloak's login page to complete OIDC. The authorization endpoint typically serves browser navigation and transactions; a full callback, token exchange, and session flow requires a component implementing the protocol properly.

Conceptual gateway flow:

```text
handleProtectedRequest(request):
    route = resolveFinalProtectedRoute(request)
    context = normalizeAndSanitizeTrustedInputs(request)

    result = authenticationService.check(context, route)

    if result is an authentication/authorization denial:
        return responseForThisRoute(result)

    if result is unavailable, malformed or inconsistent:
        stopWithoutCallingProtectedUpstream()

    identity = requireValidatedIdentity(result)
    upstreamRequest = buildRequestFromAllowedFields(request, identity)
    forwardToConfiguredUpstream(upstreamRequest)
```

This is responsibility pseudocode, not configuration to paste directly into NGINX or a specific gateway.

The authentication service must receive the exact method and URI per contract, never trusting a caller-set `X-Original-URI` as the decision source. The gateway must derive these fields from the parsed and normalized request.

If another filter modifies the route after checking, assess the risk of authorization bypass. The [Envoy external authorization](https://www.envoyproxy.io/docs/envoy/v1.36.11/configuration/http/http_filters/ext_authz_filter) documentation explicitly highlights the risk of cached route changes after the authorization step.

## 8. Forwarded Headers, Hostnames, and TLS

A proxy may terminate TLS and open a separate connection to the backend. The application then needs to know the public scheme and hostname to build accurate redirects, callbacks, and cookies.

Headers such as `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-For` must only be trusted along a controlled proxy chain. An edge proxy receiving direct Internet traffic must sanitize or rewrite values per policy; in a chain of multiple trusted proxies, rules must define which portion of the chain is accepted.

Never arbitrarily pick the first address of `X-Forwarded-For` as the user IP if callers can prepend elements. Nor use an unverified `Host` header to build login/logout targets or cookie domains.

If Keycloak also sits behind a proxy, it needs its own hostname and forwarded-headers configuration matching the topology. Keycloak provides `proxy-headers` and trusted-proxy restriction mechanisms depending on version. With TLS passthrough, the proxy cannot modify headers inside encrypted HTTP as it can when terminating TLS. See the [Keycloak reverse proxy guide](https://www.keycloak.org/server/reverseproxy).

The design must account for both TLS legs: client–gateway and gateway–backend. Encrypting the outer leg does not automatically protect internal traffic against eavesdropping or request injection. When using mTLS, verify certificate identity by workload role rather than merely checking "a certificate is present."

## 9. Public Routes, Cookies, CSRF, and Caching

### 9.1. Route Exceptions Must Be Narrow

Callbacks, login start, static assets, or health checks may need different policies than protected pages. List exact exceptions and evaluate whether they can expose data or perform mutations.

Never use a broad regex where `/public/../admin` or differently encoded routes bypass conditions because proxy and backend parse paths differently. Never assume an endpoint named `/health` never exposes sensitive info.

### 9.2. Session Cookies Need CSRF Defense

When browsers automatically send gateway session cookies, backend write operations remain vulnerable to CSRF unless the application has appropriate defenses. `HttpOnly` prevents JavaScript from reading cookies, not browsers from sending cookies with requests triggered by another site.

Combine CSRF tokens, origin checks, and cookie attributes per the application model. An external OIDC login layer does not automatically fix CSRF inside the backend application.

### 9.3. Do Not Cross-Cache User Data

Reverse proxies/CDNs can cache responses. For authenticated content, caching policies must prevent serving one person's pages or data to another.

Never merely add subject to a cache key and assume every response is safe to cache. Data may also depend on tenant, permissions, session state, and other parameters. Responses containing tokens, `Set-Cookie`, or private data need explicit caching rules rather than default public caching.

Caches for authentication/authorization decisions also need explicit lifetimes and permission-change invalidation. An active gateway session does not prove roles or permissions have not been revoked.

## 10. Availability and Error Handling

Multiple gateway replicas must share session stores or cookie keys consistently. If one replica cannot read a session created by another, users may experience random re-logins or redirect loops.

When rotating session keys, design a proper transition; never share keys by baking them into container images or repositories. OIDC client credentials must also be protected across every authorized replica.

Distinguish protocol errors from dependency errors:

| Situation | Behavior to Design |
|---|---|
| No session on a web page | Initiate login via a valid flow |
| Insufficient permissions | Deny clearly, no login loop |
| Keycloak temporarily fails when starting login | Report controlled status, never pass through as authenticated |
| Mandatory permission check fails | Halt protected operation and classify as dependency failure |
| Verified session still valid per contract | Continue only within agreed validity and freshness bounds |

A "fail open when auth service fails" option directly alters security policy. Never enable it to mask deployment errors. If an emergency mode exists, it requires activation conditions, scope, expiration, and auditing as a separate design.

WebSockets or long-lived streams must define when permissions are checked and whether they are re-evaluated. Allowing the handshake does not automatically constitute an indefinite grant for all future operations.

## 11. End-to-End Observability Across Gateway and Application

The gateway should log authentication outcomes, final route, upstream, status codes, latency, and appropriate request/trace IDs. The application should log accepted identity, resource, action, authorization decision, and business outcome.

Maintain correlation between both layers without logging raw bearer tokens, refresh tokens, client secrets, or full session cookies. Caller-supplied fields must be sanitized before logging or being used as trusted correlation IDs.

If the gateway authenticated Alice while the backend logs an action for Bob, that signals a flaw in the identity contract or request path. Successful login logs in Keycloak alone are insufficient to explain every application request.

Distinguish gateway-generated `401/403` responses from upstream errors with the same status codes. Otherwise, an audience failure at the gateway can be mistaken for missing data permissions in the application.

## 12. Boundary Verification Plan

Key deployment verification scenarios include:

1. Access a page while logged out, complete callback, and return to the exact allowed target.
2. Send forged identity headers externally; the gateway strips those values and the backend never receives forged identity.
3. Call the backend's direct IP/port/route bypassing the gateway; requests must not bypass intended enforcement.
4. Send tokens with wrong issuer, audience, algorithm, or expiration; verify rejection point and corresponding logs.
5. Call APIs from non-browser clients; errors do not turn into unexpected HTML redirect chains.
6. Switch tenant or object ID in a request; the application still enforces object-level permissions.
7. Disconnect the auth service or Keycloak; no out-of-policy permissive fallback occurs.
8. Route requests across multiple gateway replicas; sessions and cookies behave consistently.
9. Test rewrites, aliases, methods, encodings, WebSockets, and route exceptions.
10. Log out or revoke permissions; measure how quickly session/token/cache layers reflect the change.

A properly integrated gateway establishes an explainable, verifiable authentication boundary. That boundary must cover every entry path, pass identity via a trusted contract, and coordinate with business authorization in the application. When those three elements are clear, Keycloak can provide centralized identity without causing services to lose their responsibility to protect their own data.