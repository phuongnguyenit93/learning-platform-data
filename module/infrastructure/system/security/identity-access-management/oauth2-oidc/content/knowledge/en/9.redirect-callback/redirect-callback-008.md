# Reverse Proxies, Host Headers, and Public URLs

OAuth 2.0/OpenID Connect (OIDC) applications often run behind a reverse proxy, load balancer, API gateway, or ingress controller. Users access the application using a public URL such as `https://app.example.com`, while the proxy forwards requests to the application server over an internal network. If the application does not accurately understand its external URL, it can generate incorrect redirect URIs, cause callback mismatches against registered URIs, emit HTTP links instead of HTTPS, or mistakenly trust a client-supplied host.

In OAuth, the redirect URI is part of the security boundary. The authorization server forwards authorization codes or errors only to a registered and validated URI. The application must know its exact public URL while trusting host, scheme, and client address information only when forwarded by proxies inside the trust boundary. Headers like `Host`, `Forwarded`, and `X-Forwarded-*` do not become trustworthy merely by appearing in a request.

## 1. How a Reverse Proxy Alters the Application's View of URLs

A reverse proxy receives requests from the Internet and forwards them to backend applications. On the user side, the URL might be:

```text
https://login.example.com/identity/oauth/callback
```

However, the connection from proxy to application may use internal HTTP and a different port:

```text
http://identity-service:8080/oauth/callback
```

The application sees this internal connection and can misinfer the scheme, host, or port if it relies solely on the connected socket. Consequently, it might build a redirect URI such as `http://identity-service:8080/oauth/callback`, whereas the authorization server only registered `https://login.example.com/identity/oauth/callback`.

| URL Component | What the User Sees | What the Application May See Without Proxy Handling |
|---|---|---|
| Scheme | `https` | `http` because the proxy connects internally over HTTP. |
| Host | `login.example.com` | `identity-service` or an internal hostname. |
| Port | Default `443` | `8080` or another internal port. |
| Path | `/identity/oauth/callback` | `/oauth/callback` if the proxy strips a prefix. |
| Client address | User's IP | Reverse proxy's IP. |

The application must reconstruct the public URL from trusted configuration or forwarded information verified and overwritten by the proxy. It should never infer the public URL from headers that a client can supply arbitrarily.

## 2. Host Header and Forwarded Headers

HTTP requests usually include a `Host` header specifying the host and port the client intends to reach. In HTTP/1.1, this header is a key request component; in HTTP/2 and HTTP/3, equivalent information is represented by the `:authority` pseudo-header. Applications may use the host to construct absolute URLs, email links, redirects, callbacks, or tenant checks.

Reverse proxies can forward external URL metadata via headers:

| Header | Common Meaning | Example |
|---|---|---|
| `Forwarded` | Standardized header per RFC 7239, able to carry `for`, `by`, `host`, and `proto`. | `Forwarded: for=203.0.113.10;proto=https;host="login.example.com"` |
| `X-Forwarded-For` | Client IP address or proxy chain per common convention. | `X-Forwarded-For: 203.0.113.10` |
| `X-Forwarded-Host` | Host used by the client outside the proxy. | `X-Forwarded-Host: login.example.com` |
| `X-Forwarded-Proto` | External scheme. | `X-Forwarded-Proto: https` |
| `X-Forwarded-Port` | External port. | `X-Forwarded-Port: 443` |
| `X-Forwarded-Prefix` | Public path prefix if the proxy rewrites paths. | `X-Forwarded-Prefix: /identity` |

`Forwarded` is standardized in RFC 7239; `X-Forwarded-*` headers are widespread conventions rather than a uniformly standardized HTTP header suite. Naming and interpretation can differ across proxies and platforms. The application must know exactly which headers the proxy sets, whether it appends or overwrites them, and how the framework or app server interprets them.

### Why Forwarded Headers Are Not Inherently Trustworthy

An Internet client can arbitrarily send `X-Forwarded-Host: attacker.example` or `X-Forwarded-Proto: https` in a request. If the proxy passes client-sent headers verbatim to the application, the application may mistakenly trust attacker-controlled data. Even when headers are added by proxies, a multi-proxy chain may contain multiple values; picking the wrong element or miscounting hops also yields wrong results.

The trust boundary lies at the managed proxy. The edge proxy must strip or overwrite untrusted forwarded headers from the Internet, then set values itself based on the connection it observes. The application processes forwarded headers only when requests arrive from proxies in an allowlist or a controlled internal network. Never enable trusting all proxies on an application directly reachable from the Internet.

## 3. Public URLs and Redirect URIs Must Be Stable

The public URL is the address external users and systems use to reach the application. In OAuth/OIDC, this URL commonly appears in:

- `redirect_uri` of authorization requests and token requests.
- Callback URL used by the authorization server to return a code or error.
- `post_logout_redirect_uri` in OIDC logout flows.
- Issuer URL in systems acting as an authorization server/OpenID Provider.
- Verification links, email links, or application-generated absolute URLs.

The client must use the exact registered redirect URI. In the Authorization Code Flow, the `redirect_uri` value in the token request must match the URI used in the authorization request per OAuth rules. The authorization server must match the URI against client registration; the application must not alter host, scheme, port, or path based on an arbitrary header.

For example, if the registered callback is:

```text
https://login.example.com/identity/oauth/callback
```

then the application must generate and send this exact URI at every relevant step. Never let a request arriving over `http://identity-service:8080` cause the application to generate a different callback. Nor should it accept callbacks whose host is dictated by an unvalidated query parameter, `Host`, or `X-Forwarded-Host`.

### Explicit Public URL Configuration

For systems with a fixed public hostname, the simplest and most controllable approach is configuring the external base URL in deployment configuration:

```yaml
public_url:
  origin: https://login.example.com
  base_path: /identity
oauth:
  redirect_uri: https://login.example.com/identity/oauth/callback
```

This is an illustrative config, not a standard schema. Field names and usage depend on the application. Values should be managed per deployment environment, reviewed upon DNS or proxy changes, and never pulled directly from untrusted requests. If multiple hostnames or tenants exist, map each allowed hostname to its corresponding public URL configuration.

Do not use `Host` to build `redirect_uri` dynamically and send it to the authorization server unless that host has been verified. Static configuration or an exact allowlist is usually easier to audit than dynamic URL inference.

## 4. Proxy Path Rewrites, Prefixes, and Ports

A proxy may publish an application under a path prefix—for example, users visit `/identity/oauth/callback` while the proxy forwards to `/oauth/callback`. If the application is unaware of the public prefix, it may generate internal links missing `/identity`, or produce a callback mismatching the registered URI.

Two common design options exist:

1. **Preserve paths:** the proxy forwards the full public path intact to the application. This reduces the application's need to reconstruct prefixes.
2. **Rewrite paths:** the proxy adds or strips a prefix. The application must then be configured with an explicit base path/public prefix or receive a forwarded prefix from a trusted proxy.

Avoid configuring prefixes simultaneously at both the proxy and the application without clearly assigning responsibility; this easily creates duplicated URLs like `/identity/identity/oauth/callback`. Verify paths on both public requests and proxy-forwarded backend requests.

Ports must also be handled consistently. HTTPS defaults to port 443 and HTTP defaults to port 80; if the public service runs on a non-standard port, absolute URLs must reflect that port. Do not infer the public port from the backend port when the proxy terminates TLS on a different port.

## 5. Secure Reverse Proxy Configuration

A secure edge proxy must ensure the following conditions:

- **Accept only permitted hostnames:** configure explicit virtual hosts/server names and reject unknown hosts rather than routing every host to the same application.
- **Strip or overwrite client-sent forwarded headers:** never pass untrusted `Forwarded` or `X-Forwarded-*` headers through verbatim. The edge proxy sets fresh values from actual connection metadata.
- **Allow backend requests only from trusted proxies:** use private networks, firewalls, security groups, or proxy-to-backend authentication where appropriate. If the backend is directly reachable from the Internet, attackers can bypass proxy header policies.
- **Set the public scheme accurately:** if TLS terminates at the proxy, the proxy must pass external HTTPS metadata reliably; the application trusts that metadata only from allowed proxies.
- **Bound proxy hops:** if multiple proxy tiers exist, define explicitly which tier is trusted and how values in the chain are selected. Never trust the entire `X-Forwarded-For` or `Forwarded` chain without a policy.
- **Protect paths and methods:** forward only needed callback routes; do not rewrite or route callbacks to unintended endpoints.
- **Keep sensitive data out of logs:** proxy access logs may record query strings containing authorization codes or state. Configure logging to strip or mask sensitive parameters.

Illustrative Nginx configuration example:

```nginx
server {
    listen 443 ssl;
    server_name login.example.com;

    location /identity/ {
        proxy_pass http://identity_service/;

        # Overwrite with host/scheme determined at the edge proxy.
        proxy_set_header Host login.example.com;
        proxy_set_header X-Forwarded-Host login.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Set client IP strictly per controlled proxy chain.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

This is not a complete configuration for every environment. Adjust `proxy_pass`, TLS, path rewrites, upstream proxy IPs, and log policies according to real infrastructure. If Nginx sits behind another load balancer, `$remote_addr` will be the load balancer's IP; use a real-IP module only when trusted proxies are explicitly declared. Never enable trusting IPs from all sources.

## 6. Host-Header Poisoning and Related Attacks

Host-header poisoning occurs when an application uses a request-supplied host without validation. An attacker can send:

```http
GET /login HTTP/1.1
Host: attacker.example
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: http
```

If the application uses these values to construct absolute URLs, it can generate links or redirects pointing to the attacker's domain. In authentication systems, this can lead to several consequences:

- **Password reset/verification poisoning:** emails contain verification or password reset links pointing to a spoofed domain.
- **OAuth redirect/callback confusion:** the application generates a redirect URI based on the wrong host, causing mismatches or sending responses to unintended destinations if the authorization server has overly broad settings.
- **Open redirect:** the application uses a request-supplied host or redirect URL without allowlisting, sending users to a spoofed page.
- **Cache poisoning:** a proxy or cache stores content generated for a malicious host and serves it to other users.
- **Cookie/domain confusion:** an incorrect host may cause the application to set unexpected cookie domains or URLs, depending on implementation.

Defenses:

1. Allowlist public hostnames and reject invalid hosts at both the edge proxy and the application.
2. Use static public URL configuration whenever possible; with multiple domains, explicitly map domains to registered tenants/configurations.
3. Trust forwarded headers only from proxies with controlled addresses or identities; the edge proxy overwrites client-sent headers.
4. Never construct `redirect_uri`, email links, or absolute URLs from unverified `Host`/`X-Forwarded-Host`.
5. For post-login/post-logout redirects, allow only registered URIs or internal paths per allowlist; reject unexpected schemes, hosts, or ports.
6. Ensure logs and cache keys account for host properly; avoid caching authentication content under an untrusted host.

## 7. TLS Termination, HTTPS, and Session Cookies

Many architectures terminate TLS at the reverse proxy and forward HTTP over an internal network. This can be acceptable if the network between proxy and backend is protected per the threat model, yet the application must still know that external requests use HTTPS so it creates secure redirects and cookies.

If the application thinks requests are HTTP, it may emit `http://` redirect URIs or omit the `Secure` cookie flag. Network attackers can exploit downgrades or data leaks if other controls do not block them. The proxy must pass the external scheme reliably, and the application must trust that value only from configured proxies. Enable HSTS on public hostnames where appropriate and redirect HTTP to HTTPS at the edge.

Application session cookies generally require:

- `Secure`: transmitted only over HTTPS.
- `HttpOnly`: prevents JavaScript from reading the cookie directly.
- `SameSite`: choose `Lax`, `Strict`, or `None` based on navigation flows and cross-site needs; if using `None`, the cookie must have `Secure` per modern browser requirements.
- `Path` and `Domain`: restrict cookie scope to the application; avoid overly broad domains unless subdomain sharing is required.

OAuth callback flows may use `query` response mode or `form_post`, and SameSite policy affects whether session cookies are sent in the callback. Designs must be tested with real browsers and the active response mode. Never weaken global cookie policies simply to work around an unanalyzed callback issue.

## 8. Testing Public URL and Proxy Configuration

Test both the URL accessed by users and the request forwarded by the proxy to the backend. A baseline test suite:

| Scenario | Expected Result |
|---|---|
| Valid host `login.example.com`, HTTPS | Application builds public URLs with correct hostname and scheme. |
| Host not in allowlist | Proxy or application rejects request. |
| Client sends `X-Forwarded-Host: attacker.example` | Edge proxy overwrites/strips; application ignores malicious value. |
| Client sends `X-Forwarded-Proto: http` over external HTTPS | Proxy resets to `https`; application emits HTTPS redirects. |
| Proxy terminates TLS and calls backend via HTTP | Callbacks and absolute URLs still use public HTTPS. |
| Proxy rewrites `/identity` to `/` | Public URL retains exact prefix; callback matches registered URI. |
| Request traverses multiple proxies | Application picks right hop per trust configuration, never trusting arbitrary chains. |
| Callback route called directly on backend | Network policy blocks direct access or application rejects untrusted source. |
| Host or forwarded header missing/duplicated/malformed | Application rejects or uses static public URL config without guessing. |

OAuth testing should further confirm that authorization requests and token requests use the same registered redirect URI, the authorization server rejects arbitrary URIs, and callbacks are not altered by path rewrites. Inspect proxy access logs, application logs, tracing, and monitoring systems to ensure authorization codes, tokens, and sensitive data are not recorded.

## 9. Deployment Checklist

Before deploying an OAuth 2.0/OIDC application behind a reverse proxy to production, confirm:

1. Public origin (scheme, host, port) and base path are explicitly configured for each environment.
2. Redirect URIs are registered accurately and never constructed from unverified Host or forwarded headers.
3. Edge proxy accepts only valid hostnames, strips/overwrites client forwarded headers, and sets trusted forwarding info.
4. Backend accepts requests only from trusted proxies or enforces equivalent source authentication.
5. Application processes forwarded headers only when requests arrive from allowlisted proxies; hop count and header precedence are explicitly configured.
6. HTTPS scheme, public port, and path prefix remain accurate across TLS termination and rewrites.
7. Callback routes and `post_logout_redirect_uri` are constrained by registration/allowlist; no open redirects exist.
8. Session cookies carry `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` attributes aligned with the architecture.
9. Proxy, application, tracing, and analytics logs do not record authorization codes, access tokens, refresh tokens, or sensitive query data.
10. Unknown hosts, spoofed forwarded headers, multi-proxy hops, TLS termination, path rewrites, and direct backend calls have been tested.

Reverse proxies can alter how an application perceives scheme, host, port, and path. In OAuth 2.0/OIDC, those values govern public URLs and redirect URIs, so they must come from trusted configuration and clear proxy boundaries. When proxies overwrite headers properly, backends trust only permitted proxies, and applications use controlled public URLs, callbacks remain reliable and risks of host-header poisoning, open redirects, and credential leakage are reduced.
