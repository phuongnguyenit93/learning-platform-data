# Redirect_uri_mismatch and URLs behind a proxy

The **redirect_uri_mismatch** error occurs when the authorization server rejects the `redirect_uri` value in an authorization request. A common cause is that the URI sent by the client differs from the registered URI: wrong scheme, host, port, path, trailing slash, query, or encoding. In deployments behind a reverse proxy or load balancer, the application may see an internal address such as `http://oauth-app:8080` while users access a public URL such as `https://portal.example.com`. If the application builds the callback from the internal request or trusts arbitrary proxy headers, the outgoing URI will not match the registration.

`redirect_uri` is the callback address of the OAuth/OIDC client. The authorization server delivers the authorization response to this URI after the user authenticates or grants consent. The URI must belong to the client registration and is validated before issuing a response. For the Authorization Code Flow, if the client includes `redirect_uri` in the authorization request, the token request exchanging the code must also include the exact same value per OAuth rules. Therefore, inspect the authorization request, registration, and token request together.

The proper solution is to establish a **canonical public callback URL** per environment, register that exact URL at the authorization server, configure the reverse proxy to route the path properly, and configure the application to trust public URL metadata only from trusted proxies. Do not construct callbacks from arbitrary `Host` or forwarded headers sent by clients.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson explains how to diagnose redirect URI mismatches for web, mobile, and reverse-proxied applications. The scope is general OAuth/OIDC, independent of Java, Spring, or Spring Security.

## What is `redirect_uri` and where is it used?

In the Authorization Code Flow, the client sends an authorization request to the authorization endpoint. The request includes parameters such as `response_type=code`, `client_id`, `scope`, `state`, and `redirect_uri`. After processing the request, the authorization server redirects the response back to the client's registered callback URI.

Example authorization request:

~~~http
GET /authorize?response_type=code&client_id=web-portal&redirect_uri=https%3A%2F%2Fportal.example.com%2Foauth2%2Fcallback&scope=openid%20profile&state=RANDOM_STATE HTTP/1.1
Host: login.example.com
~~~

After the user authenticates, the authorization server redirects the browser to the callback:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oauth2/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
~~~

`redirect_uri` is not an arbitrary post-login landing page URL. It is a fixed client endpoint dedicated to receiving the authorization response. If the product needs to navigate users to `/orders` or `/settings` after login, store that internal destination inside the protected transaction/state and validate it against a separate allowlist. Do not turn the callback redirect parameter into an open redirect.

### Values that must align

| Component | Example value | Requirement |
| --- | --- | --- |
| Client registration | `web-portal` | Registration must belong to the right authorization server/issuer. |
| Registered redirect URI | `https://portal.example.com/oauth2/callback` | Callback URI registered for the client. |
| Authorization request | `redirect_uri=https://portal.example.com/oauth2/callback` | Value must match the registration. |
| Token request | `redirect_uri=https://portal.example.com/oauth2/callback` | If sent in the authorization request, the exact same value must be used when exchanging the code. |
| Reverse proxy route | `/oauth2/callback` | The public route must forward correctly to the internal callback handler. |
| Callback handler | `/oauth2/callback` | The application must receive the response at the published route. |

Not every external URL has to match the internal address the application process listens on. A reverse proxy can translate between the public URL and internal address. What matters is that the client sends the registered public URI, and the proxy routes that URI to the right handler.

## Redirect URI matching rules

OAuth 2.0 requires the authorization server to compare the redirect URI against the registered value. When a full URI is registered, RFC 6749 specifies simple string comparison. Many providers enforce exact full-URI matching. Therefore, do not rely on the assumption that the server will normalize syntactically equivalent URIs.

For example, the following URIs are distinct strings:

| Registered URI | Client-sent URI | Difference |
| --- | --- | --- |
| `https://portal.example.com/oauth2/callback` | `http://portal.example.com/oauth2/callback` | HTTP vs. HTTPS scheme. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com:443/oauth2/callback` | Explicit vs. implicit port. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/oauth2/callback/` | Trailing slash. |
| `https://portal.example.com/oauth2/callback` | `https://www.portal.example.com/oauth2/callback` | Different host. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/signin/callback` | Different path. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/OAuth2/callback` | Path case difference. |
| `https://portal.example.com/oauth2/callback` | `https://portal.example.com/oauth2/callback?tenant=acme` | Different query component. |

Scheme and host have case-insensitive rules at the URI syntax level, yet OAuth registration can apply simple string comparison when full URIs are registered. To avoid relying on provider-specific normalization, use the exact same canonical string in both registration and requests.

### Subtle details that cause mismatches

- **Scheme:** production public callbacks typically require HTTPS. An application behind TLS termination may see internal HTTP.
- **Host:** `portal.example.com`, `www.portal.example.com`, and internal hostnames are distinct values.
- **Port:** `:443`, `:8443`, or an omitted port may not be treated identically by providers.
- **Path:** a proxy may add/strip prefixes or rewrite the path.
- **Trailing slash:** `/callback` and `/callback/` are different.
- **Query:** any query component in a redirect URI must remain stable and be properly registered if used.
- **Encoding:** the URI is encoded when placed inside the authorization request query string. Parse the outer query layer exactly once before comparing the redirect URI; do not repeatedly decode or arbitrarily re-encode.
- **Fragment:** redirect URIs must not contain a fragment per OAuth rules.
- **Whitespace:** leading/trailing spaces or newlines from copy/paste configuration make values differ.

For example, suppose the actual URI value is:

~~~text
https://portal.example.com/oauth2/callback?tenant=acme
~~~

When passing it as the `redirect_uri` query parameter, `%` and reserved characters inside the URI must be encoded in the outer query layer. Do not compare the raw request URL string against registration before extracting and decoding the parameter layer properly. Conversely, do not decode multiple times: `%252F` becomes `%2F` after one parse; decoding again turns it into `/`, altering the URI.

## Common failures behind a reverse proxy

A typical architecture:

~~~text
Browser
  |
  | https://portal.example.com/oauth2/login
  v
Public load balancer / reverse proxy
  |
  | http://oauth-app:8080/oauth2/login
  v
Application
~~~

TLS terminates at the proxy. The connection from the proxy to the application uses HTTP inside the internal network. If the application infers the scheme from the backend connection, it may construct the callback as:

~~~text
http://oauth-app:8080/oauth2/callback
~~~

Meanwhile, the authorization server only has this registered:

~~~text
https://portal.example.com/oauth2/callback
~~~

The two values differ, so the authorization server rejects the request. This is one of the most common causes of mismatch after placing an application behind a load balancer or ingress.

### Common proxy headers

Proxies can pass original URL metadata through headers such as:

- `Forwarded` per RFC 7239, e.g., `Forwarded: proto=https;host=portal.example.com`.
- `X-Forwarded-Proto` indicating the external scheme.
- `X-Forwarded-Host` indicating the external host.
- `X-Forwarded-Port` indicating the external port.
- `X-Forwarded-Prefix` as a common extension header describing a path prefix added or stripped by the proxy.

`X-Forwarded-*` headers are deployment conventions and not every detail is uniformly standardized. Applications must trust these headers only when requests arrive from a proxy configured as a trusted proxy.

### Do not trust forwarded headers from the Internet

An attacker can send a direct request with spoofed headers:

~~~http
GET /login HTTP/1.1
Host: internal-app
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
X-Forwarded-Port: 443
~~~

If the application trusts these headers from any source, it may construct a callback pointing to an attacker-controlled host. Depending on the implementation, this can cause redirect URI mismatch, host-header poisoning, open redirect, or sending authorization responses to an unintended destination.

Edge proxies must strip or overwrite externally supplied forwarded headers and then set canonical values for the public request. Applications must process forwarded headers only from proxy addresses listed in their trust configuration. Across multiple proxy hops, define explicitly which hop is trusted and how values are selected from header chains; never blindly pick the first or last element.

## Constructing public URLs properly

There are two common ways for an application to determine its public callback URI.

### Approach 1: configure a fixed callback URI

For applications with a stable hostname and callback path, configure the full URI per environment:

~~~text
OAUTH_REDIRECT_URI=https://portal.example.com/oauth2/callback
~~~

When building authorization requests and token requests, the client uses this exact value. This is the easiest approach to control and depends least on request headers.

Use separate configurations per environment:

| Environment | Public redirect URI |
| --- | --- |
| Development | `https://portal-dev.example.net/oauth2/callback` |
| Staging | `https://portal-staging.example.net/oauth2/callback` |
| Production | `https://portal.example.com/oauth2/callback` |

Each environment should have a distinct client registration or explicit URI allowlist. Avoid leaving development callbacks in production registrations unless specifically required and governed by policy.

### Approach 2: construct the URI from proxy-validated request metadata

Some systems require multiple hostnames or tenant-specific domains. In that case, the application may construct the external URL from the request context, but only after:

1. The request arrives from a trusted proxy.
2. The proxy has stripped client-supplied forwarded headers.
3. The proxy overwrites scheme, host, port, and prefix with validated/allowlisted public metadata.
4. The application trusts forwarded headers only from configured proxies.
5. The host is checked against domains provisioned for the tenant/client.
6. The resulting URI is checked against the registered redirect URI list before sending it to the authorization server.

If tenants have custom domains, use a controlled mapping:

~~~text
tenant-acme -> https://login.acme.example/oauth2/callback
tenant-beta -> https://sso.beta.example/oauth2/callback
~~~

Never take an arbitrary hostname from `Host` or `X-Forwarded-Host` and append a callback path. If the host is not in the allowlist, reject it or fall back to the tenant's canonical provisioned domain.

## Illustrative reverse proxy configuration

Suppose the public hostname is `portal.example.com`, TLS terminates at the proxy, and the application listens internally on port 8080. The proxy needs to pass the canonical external URL to the application and route callbacks to the right handler.

Illustrative Nginx-style configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name portal.example.com;

    location / {
        proxy_pass http://oauth_app;

        # Set the configured public host for this virtual host.
        proxy_set_header Host portal.example.com;
        proxy_set_header X-Forwarded-Host portal.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Overwrite client-sent headers; add hop info only per policy.
        proxy_set_header Forwarded "proto=https;host=portal.example.com";
    }
}
~~~

This is a simplified snippet illustrating the principle, not a complete production configuration. Add appropriate TLS settings, upstream health checks, timeouts, security headers, and network policies. If supporting multiple domains, each virtual host must specify its own valid public host; do not substitute static values with unvalidated arbitrary headers.

On the application side:

- Enable forwarded header processing only for requests from trusted proxies.
- Restrict trusted proxies by IP/network or infrastructure identity mechanism.
- Disallow direct Internet access to the application listener when the design requires all traffic to pass through the proxy.
- Do not use `X-Forwarded-For` to establish trust for `X-Forwarded-Host` without understanding the proxy chain.
- Prefer a fixed public base URL whenever possible; use request-derived URLs only when strictly necessary.
- If the proxy rewrites prefixes, configure routes/prefixes explicitly so external callbacks reach the right handler.

### Proxy stripping path prefixes

Another common scenario:

~~~text
Public URL:  https://portal.example.com/auth/oauth2/callback
Internal:    http://oauth-app:8080/oauth2/callback
~~~

The proxy strips `/auth` before forwarding the request. If the application builds the URI from its internal path, it may send `/oauth2/callback` instead of `/auth/oauth2/callback`. The authorization server compares against the public registration and reports a mismatch.

Align on one of two approaches:

- Configure the application with the external callback URI containing the `/auth/oauth2/callback` prefix, while the proxy maps that URI to the internal `/oauth2/callback` handler.
- Pass the external prefix to the application through configuration or trusted proxy headers so it constructs the exact public URL.

Do not change the registration to an internal URL just to silence the error. Browsers cannot reach internal hostnames, and publishing internal addresses can leak network topology.

## Registering redirect URIs at the authorization server

Client registration is the source of truth for permitted callback URIs. Register URIs according to client type and provider rules.

Illustrative registration:

~~~text
Client ID: web-portal
Redirect URI:
  https://portal.example.com/oauth2/callback
Post-logout redirect URI:
  https://portal.example.com/logout/callback
~~~

`redirect_uri` and `post_logout_redirect_uri` serve distinct purposes. OIDC RP-Initiated Logout has separate registration and validation rules for post-logout redirects. Do not reuse OAuth callbacks as arbitrary logout URLs or allow logout redirects to unregistered domains.

### Avoid wildcards and overly broad redirect URIs

Do not register overly broad patterns such as:

~~~text
https://*.example.com/*
https://portal.example.com/*
https://portal.example.com/callback?next=*
~~~

Wildcards can allow a hijacked subdomain or an unsafe route to receive authorization responses. Register specific callback URIs per client and environment. If a provider supports multiple URIs, add only those genuinely required.

A callback endpoint should not forward an authorization response to a URL specified by `next`, `return_to`, or `redirect` query parameters. If post-login navigation is needed, handle the internal destination after the transaction completes and validate it against an allowlist.

## `redirect_uri` in the token request must match the authorization request

For the Authorization Code Grant, if `redirect_uri` was sent in the authorization request, the client must send the matching value in the token request, and both values must be identical per protocol requirements. The authorization server verifies which redirect URI the code was issued for.

Example authorization request:

~~~text
redirect_uri=https://portal.example.com/oauth2/callback
~~~

Token request:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=web-portal&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fportal.example.com%2Foauth2%2Fcallback&
code_verifier=ORIGINAL_VERIFIER
~~~

If the authorization request used a URI with a trailing slash while the token request omitted the slash, token exchange can fail even though the authorization server accepted the authorization request. Therefore, persist the actual redirect URI in the transaction alongside `state` and `verifier`; do not reconstruct it from the incoming callback request.

## Special scenarios

### TLS termination at load balancer

Public browsers connect via HTTPS to the load balancer; the load balancer forwards HTTP to the application. The application sees HTTP and may generate a callback with the wrong scheme. Configure a fixed public URL or trusted forwarded proto; ensure the proxy overwrites headers and the application trusts only the proxy.

### Multiple proxies in a chain

For example, CDN → ingress → service mesh → application. Each hop may add forwarded headers. Define which edge proxy sets the public host/proto, which internal proxies may append metadata, and ensure the application reads the right values. If an untrusted proxy can inject headers, an attacker could influence the constructed external URL.

### Custom tenant hostnames

A SaaS platform may support `acme.example.com` and `beta.example.net`. Never infer the tenant solely from the `Host` header. Look up the host in a verified tenant domain registry and retrieve the callback URI provisioned for that tenant/client. If the domain is unverified or disabled, do not initiate the OAuth flow.

### Dynamic ports in native app loopback redirects

RFC 8252 permits native apps to use loopback IP redirect URIs with dynamic ports in appropriate cases so the app can bind a local listener on an ephemeral port. This is a rule-bound exception for native app loopback redirects—not a reason to use wildcard ports for web callbacks or arbitrary custom URIs. Clients must follow provider/profile rules and use the appropriate loopback IP literal such as `127.0.0.1` or `[::1]` per platform.

### `form_post` response mode

Some OIDC providers deliver authorization responses via HTTP POST (`form_post`) rather than redirect query parameters. The callback URI must still be registered properly; the reverse proxy/WAF must permit the HTTP method and body size. If the proxy only forwards GET or blocks POST, the URI may match while the callback still fails after the authorization server responds. Distinguish a mismatch at the authorization request step from routing/method errors at the callback step.

## Ordered diagnostic workflow

When encountering `redirect_uri_mismatch`, do not randomly tweak headers one by one. Gather values at each boundary and compare them in order.

### Step 1: verify issuer and client registration

- Confirm the request hits the intended authorization server/issuer.
- Confirm `client_id` belongs to the right environment and issuer.
- Open the corresponding registration and retrieve the registered redirect URI list.
- Confirm the registration was updated in the right tenant/project/environment.

A redirect URI might be registered in staging while the production client targets a different issuer or client registration.

### Step 2: inspect the actual `redirect_uri` in the authorization request

Use browser developer tools or filtered diagnostic logs to inspect the `redirect_uri` parameter sent to the authorization endpoint. Parse the query string exactly once, extract the parameter value, and compare it against registration.

Do not paste full callback URLs or authorization requests containing `code`/`state` into public tickets. Record only the sanitized redirect URI value; strip authorization codes, states, nonces, verifiers, cookies, and tokens.

### Step 3: compare component by component

Place the two values side by side:

~~~text
Registered:
https://portal.example.com/auth/oauth2/callback

Sent:
https://portal.example.com/oauth2/callback
~~~

In this example, the public path prefix `/auth` was lost. Inspect scheme, host, port, path, trailing slash, query, and encoding. Do not eyeball URIs containing Unicode characters or percent-encoding; use a URI parser and compare strings after parsing the query parameter once.

### Step 4: inspect the proxy and the URL seen by the application

Check:

- Do public requests to the proxy use the expected HTTPS scheme and hostname?
- Does the proxy overwrite forwarded headers or preserve client-supplied values?
- Does the application receive requests from a trusted proxy?
- What scheme/host/port/path does the application use to build the callback?
- Is a prefix stripped or added at the proxy?
- Does a second proxy overwrite `Forwarded` or `X-Forwarded-*`?
- Is the hostname canonically redirected between `www` and non-`www`?

If the application has a configured public base URL, verify it matches the registration and current deployment.

### Step 5: inspect the token request

If the authorization request succeeded but code exchange fails, compare `redirect_uri` in the token request against the value from the authorization transaction. Ensure the client uses the initially stored value rather than rebuilding it from the callback request.

If the authorization server returns `invalid_grant` instead of `redirect_uri_mismatch`, the code may be expired/used, the client/redirect URI may not match, or the PKCE verifier may be wrong. Read the provider's error semantics and check the right step; do not assume every token exchange failure is a proxy issue.

### Step 6: inspect callback routing after the authorization server accepts the request

If the request is accepted but the browser fails to reach the right handler, check:

- Does the proxy route forward the callback path to the right service?
- Are HTTP GET/POST methods supported per the response mode?
- Does a WAF block queries/bodies containing `code`, `state`, or `error`?
- Does a redirect between `www` and non-`www` strip query parameters?
- Does authentication middleware on the callback handler require login before receiving the response?
- Does the application share transaction/state across multiple instances?

This is a callback delivery failure, distinct from the authorization server rejecting the URI at the authorization request step.

## Symptom and cause table

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Error appears only after enabling HTTPS | App constructs `http://` due to TLS termination | Compare public scheme with URI sent to AS; check trusted forwarded proto. |
| Host in request is an internal service name | App uses internal `Host` from upstream | Check public base URL and forwarded host. |
| Error occurs for only one tenant | Tenant domain/issuer/registration mapping wrong | Check tenant registry and that tenant's client registration. |
| Error occurs only in production | Environment config differs from staging | Compare configured callback URI, client ID, and issuer. |
| Error appears after adding a path prefix | Proxy rewrites path or app is unaware of prefix | Compare public path and internal route. |
| Fails only with trailing slash | Registration and app differ on trailing slash | Compare full strings. |
| Authorization succeeds but token exchange fails | Token request uses different redirect URI or invalid code/PKCE | Inspect transaction record and redacted token request. |
| Authorization server accepts, but callback returns 404 | Proxy does not route callback or path stripped incorrectly | Check ingress routes and application access logs. |
| POST callback returns 405 | `form_post` blocked by proxy/WAF/app | Check response mode and method routing. |
| Host changes based on untrusted requests | Improper Host/forwarded header trust | Verify proxy strips and overwrites headers. |
| Login fails only when accessed via alias domain | Unregistered alias or canonical host redirect | Check domain mapping and redirect URI for the alias. |

## Safe diagnostic logging

Logs should help identify the wrong URI without storing credentials.

Recommended to log:

- Authorization transaction correlation ID.
- Issuer alias and client ID.
- Configured redirect URI selected (if policy permits logging it).
- Actual redirect URI sent, after stripping sensitive query data.
- Host/proto/port resolved by the application and its source (configured vs. trusted proxy).
- Proxy route/prefix or deployment version.
- Component-level mismatch reason: scheme, host, port, path, query, or registration.
- Timestamp and environment.

Do not log:

- Authorization codes.
- Access tokens, refresh tokens, or ID tokens.
- PKCE verifiers.
- Cookies/session IDs.
- Client secrets or client assertions.
- Full callback URLs containing `code`/`state`.
- Token endpoint request bodies containing credentials.

If exact comparison is needed, log a fingerprint/hash of the URI normalized under internal rules while keeping the raw URI in access-controlled configuration. However, do not pre-normalize before comparing with the provider; hashing serves only safe correlation, not exact matching rules.

## Pseudocode for safe callback resolution

Illustrative pseudocode prioritizing fixed public callback configuration and using request-derived URLs only when the host is verified:

~~~text
function resolve_redirect_uri(request, transaction):
    client_config = load_client_config(transaction.issuer, transaction.client_id)

    if client_config.redirect_uri_is_fixed:
        return client_config.registered_redirect_uri

    require(request.remote_address in trusted_proxy_networks)

    external_scheme = trusted_forwarded_proto(request)
    external_host = trusted_forwarded_host(request)
    external_port = trusted_forwarded_port(request)
    external_prefix = trusted_forwarded_prefix(request)

    require(external_scheme == "https")
    require(host_is_provisioned_for_tenant(
        external_host,
        transaction.tenant_id
    ))

    candidate = build_callback_uri(
        external_scheme,
        external_host,
        external_port,
        external_prefix,
        client_config.callback_path
    )

    require(candidate in client_config.registered_redirect_uris)
    return candidate
~~~

This is illustrative logic. `trusted_forwarded_*` must read headers only from authenticated proxies; edge proxies must overwrite headers from the Internet. Unless dynamic hostnames are strictly necessary, a fixed callback in client configuration is typically safer and easier to operate.

## Test scenarios

| Test case | Expected result |
| --- | --- |
| Public HTTPS, upstream HTTP | Client still sends the registered public HTTPS callback. |
| Client directly sends spoofed `X-Forwarded-Host` | Application ignores it because request is not from a trusted proxy or proxy overwrote it. |
| Host not in tenant domain registry | Authorization request is not initiated with that host. |
| Proxy strips prefix | Public redirect URI still includes registered prefix and callback routes properly. |
| Trailing slash difference | Tests catch mismatch before request emission or registration is intentionally aligned. |
| Token request rebuilds URI from callback | Test fails; client must use the URI stored in the transaction. |
| Authorization response uses `form_post` | Proxy and callback handler accept POST on the route if configured for that response mode. |
| Callback accessed via `www` alias | Alias has explicit registration or canonicalization occurs before starting flow. |
| Callback query contains `code`/`state` | Logs do not record sensitive values. |
| Host header poisoning | Cannot force callback generation toward attacker domain. |
| Two tenants with custom domains | Each domain maps only to that tenant's provisioned URI. |
| Development callback used in production | Registration/configuration enforces separation and rejects wrong-environment URI. |

## Implementation checklist

| Area | Question to confirm |
| --- | --- |
| Registration | Is the full redirect URI registered for the right issuer, client, and environment? |
| Exact match | Do scheme, host, port, path, trailing slash, and query match consistently? |
| Public URL | Does the callback use the public URL instead of an internal hostname/port? |
| TLS termination | Does the app recognize external HTTPS via configuration or a trusted proxy? |
| Forwarded headers | Does the proxy strip/overwrite client headers and does the app trust only designated proxies? |
| Host validation | Is the host allowlisted or mapped to a provisioned tenant? |
| Path prefix | Are external prefixes and internal routes mapped consistently? |
| Token request | Is the redirect URI during code exchange taken from the original transaction? |
| Client/issuer | Do the client ID and registration belong to the right issuer/environment? |
| Native app | Do loopback/custom schemes follow the native app profile without broad wildcards? |
| Response mode | Do proxy/WAF rules support the callback method and body for the response mode? |
| Open redirect | Does the callback avoid forwarding to arbitrary URLs after login? |
| Logging | Are codes, tokens, verifiers, cookies, and states excluded from logs? |
| Testing | Are public URLs, spoofed proxy headers, prefix rewrites, host aliases, and token exchange tested? |

## Common misconfigurations

- **Using internal URLs as redirect URIs.** Register and send the public callback URL; let the proxy route to the internal handler.
- **Building callbacks from internal HTTP connections.** Use a fixed public base URL or forwarded metadata from a trusted proxy.
- **Trusting any `X-Forwarded-Host`/`Proto`.** Edge proxies must overwrite external headers and applications must trust only configured proxies.
- **Registering overly broad wildcards.** Use explicit callback URIs per client/environment.
- **Mismatched trailing slashes or path prefixes.** Align registration, app config, and proxy routes.
- **Using arbitrary `Host` headers to pick tenants/issuers.** Validate hosts against a verified tenant domain registry.
- **Using a different URI when exchanging the authorization code.** Persist and reuse the exact transaction redirect URI.
- **Confusing `redirect_uri` with the post-login landing page.** The callback is a fixed endpoint; return paths must be validated separately.
- **Changing registration to match a proxy-broken URL.** Fix the public URL source and routing; never publish internal hostnames.
- **Ignoring response mode.** Ensure proxies/WAFs allow GET or POST per configuration.
- **Logging full callback URLs.** Exclude codes, states, and credentials from logs.

`redirect_uri_mismatch` should be diagnosed by comparing the actual callback value against the registration of the right issuer and client. Behind a reverse proxy, separate the public URL seen by browsers and the authorization server from the internal URL the application listens on. Using a stable public callback configuration, trusting forwarded headers only from authenticated proxies, validating hosts/tenants against allowlists, and reusing the exact URI in the token request resolve most mismatch issues without weakening redirect boundaries.
