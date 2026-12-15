# Reverse Proxy, Forwarded Headers, and Trusted Proxy Sources

When Keycloak runs behind a reverse proxy, the connection Keycloak sees often differs from the user's connection: the source address may be the proxy, TLS may have terminated in front, and the internal port may differ from the public port. Forwarded headers pass that information along, but are safe only when Keycloak knows which sources are allowed to declare them.

In the **Production Hardening** chapter, this lesson explains how to design the trust boundary between users, proxies, and Keycloak. The goal is generating correct URLs, validating origins properly, recording meaningful client addresses, and preventing clients from spoofing proxy metadata. The content applies to Keycloak deployments in general, independent of Java or Spring.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish TLS termination, re-encrypt, and TLS passthrough.
- Explain the meaning of `Forwarded` and `X-Forwarded-*`.
- Choose appropriate `proxy-headers`, public hostname, and trusted proxy sources.
- Configure the proxy to overwrite user-supplied headers.
- Analyze chains with multiple proxies, NAT, or ingress layers that alter the source address.
- Verify URLs, origins, client IPs, and the blocking of direct backend access.

The options in this lesson follow Keycloak's current configuration model. When applying them, verify against the exact version in operation. Do not mix options from older guides with the new hostname model without checking the documentation and corresponding `start --help`.

## 2. What Information Changes When Passing Through a Proxy?

Consider a system published at `https://sso.example.net`:

```text
Client 198.51.100.24
    │ HTTPS, host sso.example.net, port 443
    ▼
Reverse proxy 10.20.0.10
    │ HTTP or HTTPS on backend network
    ▼
Keycloak 10.20.0.21
```

Keycloak receives the connection from `10.20.0.10`. If the proxy switches to HTTP, Keycloak also sees an HTTP connection even though the user actually connected over HTTPS. If the Host or prefix is altered, the URL seen from the backend may differ from the public URL.

This information affects:

| Information | Behavior that may be affected |
|---|---|
| `http` or `https` scheme | Returned URLs, origin checks, secure-connection-dependent behavior |
| Hostname and port | Discovery, issuer, endpoints, server-generated links and redirects |
| Path prefix | Static assets, console paths, OIDC/SAML endpoints |
| Client IP | Auditing, investigation, address-based policies or rate limits |
| Direct connection source | Decision on whether to accept proxy-asserted headers |

The login page rendering properly only proves a small portion of the integration. Discovery may still advertise internal URLs; console operations may fail origin checks; login events may log every user under a single ingress IP.

## 3. Choose the TLS Model Before Choosing Headers

| Model | Client → proxy | Proxy → Keycloak | Can proxy modify HTTP headers? |
|---|---|---|---|
| Edge termination | HTTPS | HTTP | Yes |
| Re-encrypt | HTTPS | Dedicated HTTPS to backend | Yes |
| TLS passthrough | TLS forwarded transparently through proxy | Same TLS stream to Keycloak | No |

In re-encrypt, the proxy terminates the client-side TLS session and establishes another TLS session to Keycloak. With passthrough, TLS terminates at Keycloak, so a TCP proxy cannot inject HTTP headers inside. Keycloak guidance instructs not enabling `proxy-headers` for TLS passthrough; PROXY protocol may be used when connection metadata is needed and both sides support it. [Keycloak — TLS termination modes](https://www.keycloak.org/server/reverseproxy#_tls_termination_modes).

### Edge Termination

When the backend uses HTTP, HTTP must be enabled intentionally, such as `http-enabled=true`, and that network segment must be protected. Calling it an internal network is not sufficient by itself to prove content cannot be eavesdropped or tampered with. You must evaluate access by other workloads, other nodes, and devices along the path.

### Re-encrypt

Backend TLS must be verified by the proxy using a trusted CA and matching server name. An encrypted connection where the proxy skips certificate verification does not provide full assurance about the connection target.

The public certificate on the proxy and the backend certificate can differ. The public URL remains `https://sso.example.net`, while the backend certificate can carry an internal name verified by the proxy.

### TLS Passthrough

Do not enable forwarded header processing just to try to obtain client IPs in this mode. Headers present inside the request could have been sent by the client itself. PROXY protocol conveys metadata at the connection level rather than as `Forwarded` HTTP headers, and does not authenticate metadata contents by itself. Listeners accepting PROXY protocol must be restricted to authorized sources.

## 4. Two Header Families and How to Choose

### `Forwarded`

`Forwarded` is standardized in RFC 7239. An illustrative value:

```http
Forwarded: for=198.51.100.24;proto=https;host=sso.example.net
```

Parameters can describe the client address, protocol, and original host. The header also supports representing multiple elements along a proxy chain. This data can be altered or spoofed without proper trust boundaries. [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html).

### `X-Forwarded-*`

Proxies also commonly use a separate group of headers:

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: sso.example.net
X-Forwarded-Port: 443
```

| Header | Common meaning |
|---|---|
| `X-Forwarded-For` | Client address information or address chain |
| `X-Forwarded-Proto` | User-facing scheme |
| `X-Forwarded-Host` | Public hostname, possibly including port depending on proxy config |
| `X-Forwarded-Port` | Public port |
| `X-Forwarded-Prefix` | Public prefix when a rewrite model requires it and it is supported |

In Keycloak, select `proxy-headers=forwarded` or `proxy-headers=xforwarded` according to the header family the proxy actually supplies. With `xforwarded`, `X-Forwarded-Port` takes precedence over a port inside `X-Forwarded-Host`; conflicting values can cause incorrect behavior. [Keycloak — Reverse proxy headers](https://www.keycloak.org/server/reverseproxy).

Do not enable settings mechanically by product name. You need to know the exact policy of the running load balancer/ingress: which headers it sets, whether it overwrites or appends, how it handles multiple values, and whether it preserves client-sent headers.

## 5. Three Conditions to Trust Proxy Information

A design must simultaneously satisfy three conditions:

1. **Authorized connection source:** Keycloak accepts proxy metadata only from managed sources.
2. **Properly constructed metadata:** the proxy does not pass through client assertions verbatim as trusted data.
3. **Protected backend:** users and out-of-scope workloads cannot bypass the proxy to call Keycloak directly.

For example, an external request might contain:

```http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example.invalid
```

If the proxy preserves those values and Keycloak trusts all sources, the client can falsify the recorded address or URL context. This is a trust-boundary flaw even though the request arrived over HTTPS.

### Trusted Proxy Sources

Keycloak has the `proxy-trusted-addresses` option. When proxy header processing is enabled, this option restricts accepted source addresses; if no restriction is configured, proxy headers may be trusted from any source by default. The list must contain the actual proxy addresses connecting to Keycloak. [Keycloak — Trusted proxies](https://www.keycloak.org/server/reverseproxy#_trusted_proxies).

Example:

```text
proxy-headers=xforwarded
proxy-trusted-addresses=10.20.0.10/32
```

The IP in the list is the proxy's peer IP, not the user IP recorded inside `X-Forwarded-For`. Do not add the entire user network to the list to "get the real IP." Nor should you substitute `0.0.0.0/0` just because the source address is unclear.

In containers, Kubernetes, or NATed networks, the peer may be an ingress Pod, node, sidecar, or SNAT device address. You must observe the actual traffic path and network policy rather than blindly copying the load balancer's public IP into the configuration.

### Network Access Controls

A trusted proxy list does not replace firewalls, security groups, or NetworkPolicies. If users can still call the backend directly, they can bypass controls enforced only at the proxy, such as host checks, admin path blocks, or rate limiting.

Restrict access to the exact source, exact port, and exact access path. A very broad cluster CIDR can grant unrelated workloads the ability to act as a trusted header source.

## 6. Public Hostname and Forwarded Headers Solve Two Different Problems

With a stable public address, configuring the full hostname fixes the public URL:

```text
hostname=https://sso.example.net
```

Even when the hostname is already a full URL, proxy headers may still be needed to determine the request's origin. Hostname configuration does not automatically validate client IPs and does not automatically create network boundaries. [Keycloak — Fixed URLs and reverse proxy](https://www.keycloak.org/server/hostname#_using_a_reverse_proxy).

If only the host name is configured, other parts such as scheme or port may be resolved from the request and proxy headers. If URLs are allowed to remain completely dynamic, host data must be guaranteed accurate at every upstream layer; otherwise Host header injection can occur.

A stable public configuration generally requires consistency across:

- The public hostname configured in Keycloak.
- The virtual host accepted by the proxy.
- The client-facing certificate.
- The scheme, host, and port headers supplied by the proxy.
- The issuer and endpoints used by applications.
- Any realm-level frontend URL configuration if in use.

Do not disable hostname validation or origin checks as a quick fix for deployment errors. First identify which piece of data is wrong and which layer produced it.

## 7. Example: Single Proxy with TLS Re-encrypt

Assume:

| Component | Illustrative value |
|---|---|
| Public URL | `https://sso.example.net` |
| Proxy connects to backend from | `10.20.0.10` |
| Keycloak backend | `10.20.0.21:8443` |
| Name verified on backend certificate | `keycloak.internal.example.net` |
| Header family | `X-Forwarded-*` |
| Context path on both sides | `/` |

This example assumes clients connect directly to NGINX without a CDN or HTTP load balancer in front. IPs and paths must be replaced per environment.

### Keycloak Side

```bash
bin/kc.sh start \
  --hostname=https://sso.example.net \
  --https-certificate-file=/run/keycloak-tls/server.crt \
  --https-certificate-key-file=/run/keycloak-tls/server.key \
  --proxy-headers=xforwarded \
  --proxy-trusted-addresses=10.20.0.10/32
```

Database, optimized build, secret, and operational options are configured separately. Firewalls allow only the approved proxy to reach the backend port; do not expose this port publicly.

### NGINX Side

```nginx
upstream keycloak_backend {
    server 10.20.0.21:8443;
}

server {
    listen 443 ssl;
    server_name sso.example.net;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    # Block Hosts other than the example hostname.
    if ($host != "sso.example.net") {
        return 400;
    }

    location / {
        proxy_pass https://keycloak_backend;

        proxy_ssl_server_name on;
        proxy_ssl_name keycloak.internal.example.net;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

        proxy_set_header Host              sso.example.net;
        proxy_set_header X-Forwarded-Host  sso.example.net;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;

        # Do not forward other header families or prefixes from clients.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Real-IP "";
    }
}
```

NGINX allows overwriting headers sent upstream with `proxy_set_header`; an empty string removes that header from the outgoing request. `proxy_ssl_verify` and a trusted CA verify upstream TLS. [NGINX — HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

In this single-proxy topology, `$remote_addr` is used to produce a client IP value from the connection NGINX accepts. Do not use `$http_x_forwarded_for` as a trusted source because that can be client-supplied data.

The sample uses `location /` to illustrate forwarding and header normalization. Before production, add public/admin path policies as needed, TLS management, resource limits, and observability. The snippet does not provide all those controls on its own.

### If Using Edge Termination

Header overwriting remains similar, except upstream is HTTP and Keycloak requires `http-enabled=true`. Drop backend TLS verification only when the architecture intentionally chooses an HTTP backend hop and transport protection has been evaluated. Do not change `X-Forwarded-Proto` to `http` just because the final hop uses HTTP: in the example, the user-facing protocol is still HTTPS.

## 8. Multi-Proxy Chains Require a Clear Contract

Another topology might be:

```text
Client → CDN/WAF → load balancer → ingress → Keycloak
```

Here, the ingress's `$remote_addr` may be the load balancer. Reusing the single-proxy template verbatim would log that hop's IP instead of the user's IP. Yet keeping client-sent chains intact also enables spoofing.

The operations team must agree on:

| Layer | Responsibility |
|---|---|
| External traffic edge | Strip or overwrite untrusted client-sent metadata |
| Intermediate proxy | Accept traffic or metadata only from authorized preceding layers |
| Final proxy | Normalize the header family Keycloak uses per the chosen contract |
| Keycloak | Trust only authorized proxy sources and process the matching header family |
| Backend network | Prevent bypass traffic and prevent other workloads from impersonating the proxy |

You may select a determined client address according to trust rules, or retain a normalized chain if all processing components support it and are verified. There is no "always pick the first address" rule that applies safely to every header chain.

With NGINX, the real IP module has options like `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive` to define sources allowed to provide replacement addresses. Enabling this mechanism alters the meaning of `$remote_addr`; inspect the configuration and retain visibility of the original peer. [NGINX — Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

Source restrictions at Keycloak do not prove the `X-Forwarded-For` chain was sanitized at the CDN. Every hop must uphold its contract. Whenever adding a proxy or changing SNAT, re-run spoofing tests from the edge.

## 9. Path Prefixes Must Match the Rewrite Behavior

Suppose the public URL changes to `https://sso.example.net/auth`. Two models are common:

### Proxy Strips Prefix Before Sending to Backend

```text
Public:  /auth/realms/learning/...
Backend:      /realms/learning/...
```

Keycloak still serves at root, while the public URL needs `/auth`. You can configure a full hostname with the prefix per your version's guide, while enabling appropriate proxy headers and performing consistent rewrites at the proxy.

### Proxy and Backend Share the Same Prefix

```text
Public:  /auth/realms/learning/...
Backend: /auth/realms/learning/...
```

Keycloak serves with `http-relative-path=/auth`; the proxy preserves the corresponding URI. Do not simultaneously strip the prefix as in the previous model.

Test discovery, static assets, login callbacks, account console, admin console if present, and relevant canonical discovery paths. `proxy_pass` rules with or without a URI component can alter NGINX rewriting, so do not just change one hostname variable and assume all paths align. [Keycloak — Different context paths](https://www.keycloak.org/server/reverseproxy#_different_context_path_on_reverse_proxy).

If using `X-Forwarded-Prefix`, the proxy must supply intentional values per a supported model. Do not forward arbitrary prefix values from clients. Avoid mixing static prefix configuration with dynamic rewrites without a clear contract.

## 10. Separating Public, Admin, and Management Access

### Admin Hostname Is Not a Firewall

Configuring `hostname-admin` helps Keycloak generate URLs for a separate admin address. Setting a separate admin name does not automatically prevent the Admin REST API or admin paths from being accessed via other endpoints. Enforce rules at the proxy and network layers for the admin surface per the chosen architecture. [Keycloak — Administration hostname](https://www.keycloak.org/server/hostname).

If a public proxy only serves login and user-facing protocols, open only the verified necessary paths. Do not block too broadly and break login assets, account console, or valid endpoints. The public path list must be reviewed during upgrades or when enabling new features.

### Management Interface

Health and metrics can be served on a separate management interface, defaulting to port `9000` when the corresponding feature is enabled. Do not expose the entire management port publicly just so a load balancer can run health checks. Configure probes and monitoring network access according to required scope. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

The Admin Console and the management interface are two different surfaces. Hiding health endpoints does not automatically restrict admin privileges; creating an admin hostname does not automatically protect metrics.

## 11. Forwarded Headers Are Not User Authentication

Even after resolution, a client IP is not a user identity. NAT, VPNs, mobile networks, and corporate proxies can cause many users to share one IP or one user to change IPs.

Do not arbitrarily use a header like `X-Forwarded-User` to replace OIDC/SAML authentication without a dedicated identity integration design. Enabling `proxy-headers` primarily establishes request context and connection metadata; it does not turn other headers into verified claims.

Similarly, passing a client certificate through an HTTP header is a specialized integration. It requires the proxy to verify the certificate properly and Keycloak to accept data only from a trusted source. Users must not be able to inject a certificate string into a header and be treated as having passed mTLS.

## 12. Pre-Production Verification

Run checks in a test environment or a managed test path. Use the real hostname and certificates rather than skipping TLS verification to mask configuration errors.

### 12.1. Checking Discovery and URLs

```bash
curl --fail --silent --show-error \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Results must use the designed public hostname, scheme, port, and prefix. Also check `Location` headers in redirects and resource URLs loaded through a browser. Neither `10.20.0.21`, backend hostnames, nor unintended `http://` should appear.

### 12.2. Sending Forged Headers Through the Public Proxy

```bash
curl --silent --show-error --dump-header - --output /dev/null \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example.invalid' \
  -H 'X-Forwarded-Port: 81' \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example.invalid' \
  'https://sso.example.net/realms/learning/.well-known/openid-configuration'
```

Forged requests must not alter trusted URLs or recorded addresses per policy. Inspect controlled logs/events and the data Keycloak actually uses. Seeing a successful HTTP status alone does not prove anti-spoofing works properly.

Also test duplicate headers, multi-element values, and forged `X-Forwarded-Prefix` according to test tool capabilities. The proxy must reject invalid data or normalize per defined policy, never letting clients dictate trust context.

### 12.3. Calling the Backend from an Unauthorized Source

From a source outside the managed list, confirm the backend port cannot be reached. If an internal path needs access, verify whether it is a designed path, whether it supplies headers, and whether it can bypass edge controls.

When testing specifically that headers from an untrusted peer are ignored, perform that in a controlled test environment. Never expose the production backend to the Internet just to run tests.

### 12.4. Testing Real Flows

- OIDC login, code exchange, and logout per active flows.
- Login through external identity providers if configured.
- SAML with actual configured URLs and callbacks.
- Account Console and features requiring origin/cookies.
- Dedicated admin path, along with blocking of non-public paths.
- Health/metrics from monitoring systems and confirming they are unreachable publicly.

Finally, re-test across multiple instances to confirm the same policy applies across every node and every path through the load balancer.

## 13. Diagnosing Common Issues

| Symptom | Hypothesis to check | Investigation action |
|---|---|---|
| Redirects to HTTP or internal port | Wrong scheme/port supplied or URLs still dynamic | Compare configured hostname, headers arriving at backend, and response |
| `403` on console operations | Origin does not match public context | Check `proxy-headers`, host, scheme, and port |
| Event IPs all show ingress | Client IP not forwarded or resolved properly | Identify peer, proxy chain, and header contract |
| Client can alter its own recorded IP | Proxy appends untrusted data or trust is too broad | Check from edge, source restrictions, and overwrite behavior |
| Wrong CSS/JavaScript asset paths | Prefix stripped or added twice | Compare public URI, rewrite, and relative path |
| Only some requests have wrong URLs | Proxy/node configs differ or multiple entry points exist | Attach request IDs and compare each path |
| Backend TLS fails | Wrong CA, SAN, SNI, or expired certificate | Inspect upstream verification instead of disabling verify |
| Probe fails after TLS changes | Probe uses wrong management port/scheme/path | Check management config and probe source |

When gathering evidence, avoid logging bearer tokens, authorization codes, session cookies, or sensitive full query strings. Request IDs, peer addresses, normalized metadata, and error codes are usually more useful than a full request dump.

## 14. Decisions to Document

Deployment documentation should clearly describe:

- Where TLS terminates and how the backend verifies certificates.
- Public hostname, port, and prefix for each user/admin path.
- Which IPs/CIDRs the final proxy connects from, including when SNAT or sidecars are involved.
- Which header family is used and which layer is authorized to generate each value.
- How client-sent metadata is stripped and how multi-proxy chains are handled.
- Policies blocking direct backend access, admin paths, and the management interface.
- Anti-spoofing tests and expected results.
- Which infrastructure changes mandate re-verifying the configuration.

A secure reverse proxy requires consistency between HTTP metadata, hostname configuration, and network access controls. When all layers adhere to a verified contract, Keycloak has enough information to process requests properly without trusting arbitrary assertions from clients.