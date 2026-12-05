# Allowed Hosts Based on Deployment Needs

## 1. Why must hostnames be controlled at the Servlet firewall?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, learners work with Spring Security's HTTP and browser defense layers: request checking via `HttpFirewall`, `SecurityFilterChain` routing, authentication, authorization, CSRF, CORS, response security headers, CSP, HSTS, and session management. Each layer guards a different boundary. Hostname control is an important part of the **boundary between the address a client requests and the address an application is permitted to serve**.

For example, a system publishes an application at:

```text
https://app.example.test
```

A valid client sends:

```http
GET /account HTTP/1.1
Host: app.example.test
```

Yet another request may arrive with a different Host:

```http
GET /account HTTP/1.1
Host: attacker.example
```

If the backend accepts an arbitrary client-supplied Host and uses that Host to build **absolute URLs** in password-recovery emails, login redirects, OAuth callbacks, or cache keys, outcomes can go far beyond deployment intent. A hostname containing ordinary characters can still be an **untrusted host**.

`StrictHttpFirewall` on Servlet provides:

```java
void setAllowedHostnames(Predicate<String> allowedHostnames)
```

This adds a hostname acceptance policy at the entrance of `FilterChainProxy`. According to Spring Security Javadoc, **all hostnames are allowed by default**. That does not mean the framework treats every host as safe for every purpose; the application or infrastructure must define a policy whenever deployment requires restricting hosts.

**Key takeaway:** this predicate evaluates `HttpServletRequest.getServerName()` exposed by the Servlet request, **not directly reading and parsing every raw variant of the `Host` header, HTTP/2 `:authority`, or `X-Forwarded-Host`**. The hostname Spring Security sees has already been shaped by the HTTP parser, reverse proxy, and relevant wrappers/filters.

### Learning Outcomes

After this lesson, you can:

1. Explain why a host allowlist reduces risks of Host header poisoning, redirect poisoning, cache poisoning, and tenant confusion.
2. Distinguish `Host`, HTTP/2 `:authority`, `request.getServerName()`, `getServerPort()`, `getScheme()`, and forwarded headers.
3. Understand the default `setAllowedHostnames` and where host checking happens in `StrictHttpFirewall`.
4. Choose hostname policies matching root domains, subdomains, development, staging, production, and internal services.
5. Write exact-match predicates, label-boundary suffix checks, case-insensitive checks where appropriate, and IDN/IPv6 controls without creating bypasses.
6. Recognize why you cannot rely solely on the firewall to verify host, TLS SNI, port, or forwarded-header provenance.
7. Write unit tests and MockMvc tests, test requests through an HTTP server/gateway, and distinguish HTTP parser rejections from `RequestRejectedException`.
8. Integrate host control with CORS, CSRF, HSTS, CSP, sessions, and multi-tenant authorization without conflating responsibilities.
9. Compare with Reactive/WebFlux to use the right firewall API and request abstraction.

## 2. Which boundary does hostname belong to in HTTP?

A public URL may include:

```text
https://app.example.test:8443/portal/admin/reports?format=pdf
│     │                │    │                     │
│     │                │    │                     └─ query
│     │                │    └─ path (may include context path)
│     │                └─ port
│     └─ hostname
└─ scheme
```

Path and hostname answer two different questions:

- **Hostname**: which authority/site is the request targeting? Is this application supposed to serve that host?
- **Path**: which route/resource **inside** the selected application is the request targeting?

A Spring Security `/admin/**` rule typically checks the path inside the application, not the host. Likewise, a hostname allowlist does not know whether a user may view `/admin/reports`.

### 2.1. `Host` in HTTP/1.1

Clients send the `Host` field to indicate the request's host/authority:

```http
GET /api/orders HTTP/1.1
Host: api.example.test:443
```

The Host field may include a port. However, `request.getServerName()` returns the **server name** per the Servlet API; `request.getServerPort()` is a separate value. **Never put `app.example.test:443` in the allowlist assuming it matches `getServerName()`.**

HTTP/1.1 specifies requirements for Host presence and validity. A compliant HTTP server can reject missing, invalid, or conflicting duplicate Host fields **before** the request reaches Java. The HTTP parser layer still needs proper configuration; `StrictHttpFirewall` is not a substitute HTTP/1.1 parser.

### 2.2. `:authority` in HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 use protocol-appropriate pseudo-headers/metadata, where `:authority` represents the authority. The HTTP server or gateway translates that information into the request properties exposed by the Servlet API.

Do not write:

```java
request.getHeader(":authority")
```

and treat it as the standard way to determine host in Servlet. Pseudo-headers are HTTP protocol-layer structures, **not ordinary business headers**. `request.getServerName()` is what `StrictHttpFirewall` inspects when checking allowed hostnames in the corresponding implementation.

### 2.3. Hostname, port, scheme, and TLS SNI differ

| Property | Common source/meaning | Comparison with `setAllowedHostnames` |
| --- | --- | --- |
| `Host` / authority | Host/port requested by client at HTTP layer. | Can influence server name after parsing. |
| `getServerName()` | Server name exposed by the Servlet request. | **Direct input to the predicate** in `StrictHttpFirewall`. |
| `getServerPort()` | Request port in Servlet view. | **Not** an input to this `Predicate<String>`. |
| `getScheme()` | `http`/`https` per Servlet view or wrapper. | Not included in the hostname predicate. |
| TLS SNI | Hostname indicated by client during TLS handshake. | Decided at TLS/ingress layer; firewall does not directly verify SNI. |
| `X-Forwarded-Host` | Header a proxy may use to describe external host. | Affects server name only if infra/framework resolves it before this checkpoint. |
| `Forwarded: host=...` | Standardized field describing forwarded info. | Depends on trusted proxies and wrapper/filter application. |

Never claim `setAllowedHostnames` automatically verifies **Host == SNI**, HTTPS scheme, public port, or Host/Forwarded consistency. Those span multiple layers.

## 3. Why can Host header injection/poisoning be dangerous?

### 3.1. Password-reset link poisoning

A web app builds a password-recovery email by constructing an absolute URL from `request.getServerName()`:

```java
// ANTI-PATTERN: using an unverified request host to build a security link.
String resetLink = request.getScheme() + "://"
    + request.getServerName()
    + "/reset?token=" + token;
```

If the endpoint receives a spoofed host and treats it as the public domain, the link may point to a third-party-controlled domain. Depending on the flow and delivery, this risks leaking tokens or misleading users.

**More reliable solution:** use a server-configured **canonical public base URL** to construct sensitive links. A host allowlist shrinks the risk surface yet should not be the sole source for addresses in security emails.

### 3.2. Open redirects and callback URLs

If an app constructs redirects from an untrusted Host or `X-Forwarded-Host`:

```text
Location: https://attacker.example/login/complete
```

a login, logout, or callback flow can redirect to the wrong domain. For OAuth/OIDC, `redirect_uri` must be verified against client registration/protocol rules; a Host allowlist **does not replace exact redirect URI checking**.

### 3.3. Cache poisoning

A proxy/cache may use Host, scheme, and path to build cache keys. If edge cache keys and origin routing disagree on host, responses for one host can be served under another host or cached under unexpected keys.

Risk increases when responses contain absolute URLs, session-specific content, or tenant-dependent data. Design cache isolation by authority, avoid shared caching for private responses, and test against the real public edge.

### 3.4. Multi-tenant domain confusion

In a multi-tenant platform, these names might point to the same backend:

```text
tenant-a.example.test
tenant-b.example.test
```

A syntactically valid host under `example.test` **does not prove** the principal has access to both tenants. The host allowlist only decides which hosts **may be served**; the application still must:

- Map the hostname to a server-managed tenant record.
- Verify the tenant is active and domain ownership is approved.
- Bind the authenticated principal to the real tenant/resource.
- Prevent cross-tenant cache/session/cookie leakage.
- Guard against tenant switching via headers, paths, tokens, or custom domains.

### 3.5. DNS rebinding and internal host exposure

An internal web app listening only on an internal network yet receiving an unexpected `Host` from another network zone can face risks depending on network/browser/proxy architecture. A host allowlist can serve as **one mitigation layer**, yet does not replace network ACLs, authentication, CSRF/Origin protections, or infrastructure DNS-rebinding defenses.

Never place `localhost` or entire private IP ranges into a production allowlist merely because local tests need them. Internal hosts/IPs can expose a different access surface than public domains.

## 4. How `StrictHttpFirewall#setAllowedHostnames` works in practice

Per current Spring Security Javadoc and source:

```java
public void setAllowedHostnames(
    Predicate<String> allowedHostnames)
```

Default:

```java
// Illustrates the meaning of default:
Predicate<String> allowedHostnames = hostname -> true;
```

In current `StrictHttpFirewall` implementations, the host-checking logic corresponds to:

```java
// Pseudocode close to source, not the full class code.
String serverName = request.getServerName();

if (serverName != null && !allowedHostnames.test(serverName)) {
    throw new RequestRejectedException(
        "The request was rejected because the domain is untrusted");
}
```

Points to remember:

1. **The input is `request.getServerName()`**, not directly `getHeader("Host")`.
2. **`null` is skipped by that specific hostname-check branch** in the corresponding source; do not use this setter as proof that a Host field is mandatory.
3. A hostname outside the allowlist can throw **`RequestRejectedException` as soon as `getFirewalledRequest(...)` runs**, before chain selection.
4. The default predicate allows all hosts — if an allowlist is needed, configure it explicitly.
5. The predicate receives a **hostname String**, without port, scheme, principal, route, or tenant context.
6. Spring Security versions may alter implementation details; consult Javadoc/source for the exact dependency in use.

### 4.1. Processing order in Servlet security

```mermaid
flowchart TD
    A["Client: Host / :authority"] --> B["TLS termination / edge / reverse proxy"]
    B --> C["Servlet container creates HttpServletRequest"]
    C --> D["Optional forwarded-header processing per trust boundary"]
    D --> E["DelegatingFilterProxy → FilterChainProxy"]
    E --> F["StrictHttpFirewall checks HTTP method, path, serverName..."]
    F --> G{"Host accepted by predicate?"}
    G -->|No| R["RequestRejectedException / rejected handler"]
    G -->|Yes| H["FirewalledRequest"]
    H --> I["SecurityFilterChain matchers and filters"]
    I --> J["Authentication / CSRF / authorization"]
    J --> K["Controller / service / resource-level authorization"]
    K --> L["Response headers, CSP, HSTS, session policy"]
    R --> M["Error response per handler/layer"]
```

**Note:** forwarded-header processing is not guaranteed to run before the firewall by default. Ordering and how it alters `getServerName()` depend on Spring Boot config, Servlet filter registration, or native container/proxy support. Always verify the **actual server name inspected by Spring Security at runtime**.

### 4.2. Host checks differ from header-name/value checks

The previous lesson in this chapter covered `setAllowedHeaderNames` and `setAllowedHeaderValues`. Those are predicates over **characters** in headers accessed via the wrapper. The host allowlist checks the **hostname supplied by the Servlet request**.

An ASCII-only host like `attacker.example` passes default header character validation yet fails the host allowlist; those are two separate responsibilities.

### 4.3. Host checks do not replace HTTP parser checks

Missing Host in HTTP/1.1, invalid duplicate Host fields, malformed port syntax, or conflicting HTTP/2 authorities can be rejected by the proxy/container before Spring Security. In particular, the `serverName != null` branch in source proves **the allowed-host predicate alone does not enforce Host header presence**.

## 5. Choose an allowlist per deployment rather than copying another machine's config

Hostname policy must derive from **actual topology**.

| Deployment | Valid public hosts (illustrative) | Considerations |
| --- | --- | --- |
| Local dev | `localhost`, `127.0.0.1` | Use only in dev/test, distinct from production. |
| Staging | `staging.example.test` | Test staging hostname and HTTPS/SNI. |
| Single-domain production | `app.example.test` | Exact-match, aliases, and canonical domain redirects. |
| Multi-service production | `app.example.test`, `api.example.test` | Which service truly serves which host? |
| Dedicated admin | `admin.example.test` | Domain alone is insufficient; also auth/MFA/authorization/network controls. |
| Multi-tenant subdomains | `tenant-a.example.test`, `tenant-b.example.test` | Active tenant registry, domain verification, tenant isolation. |
| Custom domains | `customer-owned.example` | Ownership verification and lifecycle when domains change hands. |
| Backend behind ingress | May see `backend.local` instead of public host | Identify the host Servlet sees per routing/proxy. |
| Blue/green/canary | Canary host may differ | Review aliases and cutover; avoid permanent broad whitelists. |
| Internal health check | `localhost`, pod/service DNS, dedicated health hostname | Restrict by environment, auth/network, and health endpoints. |

**Do not copy the list above directly as production config.** Domain names in examples are illustrative. Compile the list of hosts your backend actually serves at the point `StrictHttpFirewall` reads `getServerName()`.

### 5.1. Root domains and subdomains differ

`example.test` is not the same as `app.example.test`. If an app serves only `app.example.test`, do not allow all subdomains or the root domain "just in case".

For web-login names, `www.example.test` and `example.test` may need alias/redirect handling. Pick **one canonical public URL** and configure redirects from aliases at ingress if possible, rather than letting the app generate arbitrary links from incoming Host headers.

### 5.2. Do not unconditionally mix hosts from different environments in one allowlist

For example, a production service accepting all of:

```text
localhost
127.0.0.1
staging.example.test
app.example.test
*.example.test
```

is hard to audit and can expose internal routes, test hosts, or unverified tenants. Separate allowlists by **environment configuration**, with tests and review on deploy.

### 5.3. Blue/green deployments

During traffic shifts, temporary aliases may be needed. Set an expiration to remove aliases and ensure TLS certificates and ingress routing align. Never leave an open-ended wildcard just because of one past canary deployment.

## 6. Configuring explicit exact-match hosts

The easiest approach to audit is usually an **exact set of hostnames**, compared case-insensitively for DNS names.

Spring Security Servlet 6.x/7.x example:

```java
import java.util.Locale;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class AllowedHostsFirewallConfig {

    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "app.example.test",
        "api.example.test"
    );

    @Bean
    StrictHttpFirewall httpFirewall() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();

        firewall.setAllowedHostnames(host -> {
            if (host == null || host.isBlank()) {
                return false;
            }

            String normalized = host.toLowerCase(Locale.ROOT);
            return ALLOWED_HOSTS.contains(normalized);
        });

        return firewall;
    }
}
```

Key points in this example:

- Hosts are matched against a **fixed server-managed set**.
- DNS hostnames are case-insensitive, so use `Locale.ROOT` rather than user locale.
- Do not use `contains`/`startsWith`/suffixes without label boundaries.
- Do not open `localhost` or staging in production without a real need.
- Only changes host policy, **without relaxing** URL encoded slashes, semicolons, HTTP methods, or header characters.

**Limitation:** the snippet performs simple lowercasing without validating full DNS grammar, IDNA, trailing dots, IPv6, or proxy trust. If your system supports those forms, define and test dedicated canonical-host policies.

### 6.1. Placing the firewall in `WebSecurityCustomizer`

Another configuration approach:

```java
import java.util.Locale;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class AllowedHostsWebCustomizerConfig {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        Set<String> allowed = Set.of("app.example.test");

        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            firewall.setAllowedHostnames(host ->
                host != null
                    && allowed.contains(
                        host.toLowerCase(Locale.ROOT)));

            web.httpFirewall(firewall);
        };
    }
}
```

**Do not enable both firewall configuration classes from sections 6 and 6.1 simultaneously** and guess which bean/customizer wins. Pick **one** unified configuration point per version/project and verify `FilterChainProxy` actually uses that predicate.

### 6.2. Default does not require changing all other rules

Do not write:

```java
// ANTI-PATTERN: a host allowlist does not require relaxing other rules.
firewall.setAllowSemicolon(true);
firewall.setAllowUrlEncodedSlash(true);
firewall.setUnsafeAllowAnyHttpMethod(true);
```

There is no mandatory link between a host allowlist and opening URL normalization/HTTP methods. Relaxing multiple rules together makes it harder to tell which policy actually caused an issue.

### 6.3. Why does the host predicate lack request context?

The signature is `Predicate<String>`, not `BiPredicate<HttpServletRequest, String>`. It carries no principal, route, or request scheme/port. Never use global variables or `ThreadLocal` to "smuggle" tenant IDs into the predicate and create unpredictable behavior.

If a policy depends on tenant, user, path, or client certificates, enforce it at the appropriate layer after host validation, with a clear contract and dedicated tests.

## 7. Hostname comparison: avoid bypass-prone checks

### 7.1. The `endsWith("example.test")` mistake

```java
// ANTI-PATTERN.
return host.endsWith("example.test");
```

This predicate can permit:

```text
notexample.test
attackerexample.test
other-example.test
```

because they end with the same character sequence without a **DNS label boundary**.

If business logic intends to accept a root domain and genuine subdomains, distinguish the root from a dot preceding the suffix.

### 7.2. Label-bounded suffix check

Example **suitable only when all subdomains are within the trusted scope**:

```java
import java.util.Locale;

boolean isUnderApprovedZone(String hostname) {
    if (hostname == null) {
        return false;
    }

    String host = hostname.toLowerCase(Locale.ROOT);

    return host.equals("example.test")
        || host.endsWith(".example.test");
}
```

This **fixes `notexample.test`** yet **does not protect** against subdomain takeover, inactive tenants, or users registering `evil.example.test` under an allowed zone. Suffix checks only verify **name scope**, not that a host is legitimately provisioned.

If you only want registered hosts, **prefer an exact-match registry**. A wildcard is a broad policy choice requiring proof that every hostname under that domain is controlled by the organization and safely served by the app.

### 7.3. The `startsWith("app.")` mistake

`app.attacker.example` also starts with `app.`. You must verify the **full DNS suffix**, not just a friendly prefix. Similarly, `host.contains("example.test")` can match strings outside domains you control.

### 7.4. Trailing dot

In DNS, hostnames can be written in fully qualified form with a trailing dot:

```text
app.example.test
app.example.test.
```

Some systems treat both as the same DNS name, yet browsers, cookie scopes, origin comparisons, TLS validation, and proxy routing can behave differently in practice. Make an **explicit policy decision**:

- **Fail closed** and accept only the canonical form without a trailing dot.
- Or canonicalize under a reviewed contract, then test redirects, cookies, origins, and TLS end-to-end.

Never strip trailing dots across all environments by default, as it can create unexpected aliases.

### 7.5. Port is not part of the predicate's hostname

`Host: app.example.test:8443` does not make `request.getServerName() == "app.example.test:8443"`. Port is exposed separately by Servlet via `getServerPort()` per parser/wrapper.

If policy mandates only public HTTPS port 443, configure the corresponding **listener/ingress/route policy**, checking scheme/port and forwarded trust at the appropriate layer. This `Predicate<String>` cannot verify ports or TLS on its own.

## 8. Internationalized Domain Names (IDN), Unicode, and Punycode

Internationalized domain names can be represented in Unicode at the UI level or **ASCII Compatible Encoding** (A-label, typically prefixed with `xn--`) across DNS/protocols.

Conceptual example:

```text
Unicode display name  → IDNA conversion → A-label xn--...
```

### 8.1. Do not compare Unicode hosts arbitrarily

A Java `String` containing assigned Unicode characters **is not automatically a valid or trusted DNS name**. IDNA encoding has specific rules; confusable characters can mislead users.

If an application needs IDNs, define an **explicitly specified canonicalization policy** and apply it consistently from DNS/certificate registration through ingress, Servlet, and the tenant registry.

### 8.2. Controlled IDN normalization example

An illustrative helper for **DNS hostnames**, not intended for IPv6 literals:

```java
import java.net.IDN;
import java.util.Locale;

String canonicalDnsName(String host) {
    if (host == null || host.isBlank()) {
        throw new IllegalArgumentException("Missing host");
    }

    String ascii = IDN.toASCII(host, IDN.USE_STD3_ASCII_RULES);
    return ascii.toLowerCase(Locale.ROOT);
}
```

**Never apply this helper blindly to every `getServerName()` value.** Separate IPv4/IPv6, check label lengths, empty labels, trailing dots, server-parsed/validated names, and the IDNA profile used by your infrastructure. `java.net.IDN` also has version/profile differences across Unicode/IDNA specs; if your business supports internationalized domains, include test cases from real registries and verify at the edge.

### 8.3. Do not use Unicode normalization to bypass domain ownership

Never accept a name simply because it *looks like* a valid host. Any hostname placed into a production allowlist must pass DNS/domain ownership and valid TLS/ingress provisioning; display names are not proof.

## 9. IPv4, IPv6, localhost, and internal hostnames

A backend may be reached via:

```text
localhost
127.0.0.1
[::1]
service.namespace.svc.cluster.local
app.example.test
```

Be careful: **`getServerName()` may represent IP literals differently depending on the Servlet parser/connector**; in particular, IPv6 uses brackets in URI authorities while server-name APIs may use another representation.

### 9.1. Allow localhost only in the right environment

If a production app serves public web traffic at `app.example.test`, allowing `localhost` publicly is usually unnecessary. If internal health checks use `localhost`, consider:

- Configuring a separate health listener/management port.
- Internal network authentication/ACLs.
- Using an explicitly designated health hostname if appropriate.
- Separating production external policies from test/dev policies.

Never "fix" a failing health check by wildcarding all hosts when you can fix the exact Host sent by the health checker.

### 9.2. IPv6 and brackets

Do not compare raw `Host: [::1]:8080` to `getServerName()` and assume the framework is broken when strings differ; HTTP authorities include brackets/ports, while Servlet requests expose parser-processed fields.

If IP literals are a genuine requirement, write test cases against your exact connector/version and use exact entries matching the real representation. Never write an overly broad regex that accidentally permits malformed authorities.

### 9.3. DNS/IP allowlist does not replace IP source ACLs

Hostname is the **target address** requested; client IP or source network is something else. A host allowlist **does not prove** a request came from the internal network. Use network ACLs/firewalls, mTLS, VPNs, authentication, or proper proxy trust policies when only specific callers may connect.

## 10. Reverse proxy, Ingress, and forwarded headers

Real deployments typically have a topology like:

```text
Browser HTTPS
    |
    v
CDN / WAF / Load Balancer
    |
    v
Ingress / NGINX / Envoy
    |
    v
Spring Boot Servlet application (Tomcat / Jetty / Undertow)
```

Each layer may use a different hostname:

```text
Public Host:        app.example.test
Gateway upstream:   protection-service.internal
Backend serverName: app.example.test   or protection-service.internal
```

Actual outcomes depend on whether the gateway **preserves/overwrites Host**, sets `Forwarded`/`X-Forwarded-Host`, and whether Servlet requests are wrapped by forwarded-header processing.

### 10.1. Host header and `X-Forwarded-Host` differ in trust provenance

A client can send on its own:

```http
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
```

If the backend trusts arbitrary Internet-sent forwarded headers, the host allowlist or URL builders can operate on **untrusted data**. These headers must only be accepted from **trusted proxies**.

Typically, ingress must **strip or overwrite** client-supplied forwarded headers before forwarding into the internal network. Only then can the backend trust headers added by the trusted proxy under a configured contract.

### 10.2. `ForwardedHeaderFilter` and native server support

In Spring Framework Servlet, `ForwardedHeaderFilter` can make request APIs like `getServerName()`, `getServerPort()`, and `getScheme()` reflect forwarded info depending on configuration and filter position.

Spring Boot offers forwarded-header strategies depending on version/deployment; some setups use Spring's filter, while others use native server support like Tomcat's `RemoteIpValve`. Configuration and filter ordering **determine which hostname Spring Security sees**.

Do not assume "`setAllowedHostnames` checks the public host" without verifying:

1. Does the proxy preserve the public Host when calling the backend?
2. Who creates trusted headers, and can clients spoof them?
3. Does forwarded handling run **before or after** `FilterChainProxy`?
4. What does `getServerName()` return at the firewall checkpoint?
5. Do `getServerPort()` and scheme match public HTTPS?
6. Does ingress have any direct-to-backend bypass routes?

### 10.3. Spring Boot configuration example for guidance only

In an application deployed behind a trusted proxy, you might need:

```properties
# Example of a framework-level strategy.
# Enable only when infrastructure enforces a protected forwarded-headers contract.
server.forward-headers-strategy=framework
```

This is not a directive to enable on every project. Some environments use `native` or no forwarded-header processing, and options can differ across Boot versions. If forwarded headers are not sanitized at the edge, enabling processing **increases host/scheme spoofing risk**.

### 10.4. Safely logging public host and backend host

For diagnostics, use a correlation ID and log **escaped/length-capped values** of:

- Host field after parsing, when authorized and needed.
- `request.getServerName()` before/after wrappers at the checkpoint.
- `getServerPort()`/`getScheme()` when needed.
- Selected ingress route or virtual host.
- Origin service identity and HTTP status.
- Provenance of forwarded headers: trusted proxy vs. client request.

Never log `Authorization`, session Cookies, or reset tokens just to debug host errors. Raw Host values can hold untrusted data; logs must escape control chars.

### 10.5. Direct-to-backend access must be controlled

If a public backend can be reached directly, requests can bypass ingress host/SNI/canonical URL checks. **A host allowlist in Spring Security is defense in depth**, not a replacement for firewall/network policies blocking unintended direct paths.

A common mistake: the public gateway forwards only good hosts, yet the backend listens on a network address reachable by any client. Restrict network exposure and verify paths to health/management endpoints.

## 11. NGINX/Ingress example: defining ownership of host validation

This is a conceptual example to understand **the difference between edge and backend**, not a complete production NGINX config:

```nginx
# Illustrative structural example; also configure TLS/certificates,
# upstream, forwarded-header sanitation, and route policies.
server {
    listen 443 ssl;
    server_name app.example.test;

    # ssl_certificate ...;
    # ssl_certificate_key ...;

    location / {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_pass http://127.0.0.1:8080;
    }
}
```

**Do not copy this block verbatim for deployment**: it omits certificate paths, upstream health/retries, request limits, and fallback/default-server handling. In a multi-domain app, hardcoding `app.example.test` is also inappropriate; use routing maps/trusted values matching the matched virtual host.

The example's goal is **preventing clients from dictating the forwarded host** once past the edge. Yet NGINX still needs a virtual-host/default-server rejection policy for unserved Hosts. One `server_name` match does not prove every other server block on the same listener rejects unknown hosts.

### 11.1. Edge and app configs must align

Suppose the edge accepts `app.example.test` while the backend allowlist contains only `backend.internal`. If the gateway preserves the public Host, Spring Security will reject it. If the gateway rewrites Host to `backend.internal`, Spring Security accepts it yet **does not verify the public Host itself**.

Decide explicitly:

- Is the edge the **verifier of public hosts** while the backend trusts a protected upstream identity?
- Or does the backend receive the **proxy-verified public host** and re-check an exact allowlist?
- If custom domains must be supported, which registry generates both ingress routes and backend allowed hosts?
- Who owns adding/removing hostnames?

Never mix the two models hoping defaults work out.

### 11.2. Host allowlist and TLS certificates

A domain having a valid TLS certificate does not prove the backend should serve it, and a domain being in Spring Security's allowlist does not prove a valid TLS certificate was issued for that hostname.

Verify the full chain: DNS ownership → TLS certificate/SNI → ingress virtual host → upstream routing → Servlet `getServerName()` → firewall predicate → app authorization.

## 12. Single-domain, multi-domain, and multi-tenant: choosing the right strategy

### 12.1. Single-domain

If there is only:

```text
app.example.test
```

an exact-match allowlist is usually easiest to audit and test. The public base URL for emails/redirects can also be configured explicitly.

### 12.2. Multiple fixed domains

If the service serves:

```text
app.example.test
api.example.test
partner.example.test
```

use a configured whitelist and test all three domains. For each host, decide:

- Do they share the same authentication/session scope?
- Must cookie domain/path be separated?
- Which CORS origins are authorized?
- Must rate limits/cache keys distinguish hosts?
- Does the HSTS policy apply `includeSubDomains`?

Allowing all three hosts at the firewall **does not mean allowing shared sessions** or cross-origin access among them.

### 12.3. Tenant subdomains

With `{tenant}.example.test`, a suffix check may be considered, yet a **tenant/domain registry** is far better:

```text
tenant-a.example.test -> tenant A, ACTIVE
tenant-b.example.test -> tenant B, ACTIVE
tenant-x.example.test -> tenant X, DISABLED
```

A host matching the suffix yet unregistered or disabled **must not be served as a valid tenant**. The registry needs lifecycle management, ownership verification, and safe caching.

### 12.4. Customer-owned custom domains

Examples:

```text
shop.customer-a.example
portal.customer-b.example
```

The allowlist is only one step. Before adding:

1. Customer proves domain ownership.
2. DNS points to ingress per design.
3. TLS certificate is validly issued/maintained.
4. Domain maps to the right tenant record.
5. Cookie, CORS, CSP, and redirect policies are reviewed for the custom domain.
6. Define revocation when a customer deletes a domain or changes ownership.
7. Prevent domain takeover/accidental re-claim of stale domains.

If using a dynamic predicate reading a registry, address **performance, cache invalidation, failure modes, and transaction consistency**. Avoid slow database or network calls on every request if that harms stability; consider a safely updated precomputed in-memory allowlist that denies by default when reliable data is unavailable.

## 13. Hostname is not proof of tenant authorization

Suppose a user is logged into tenant A yet sends a request to tenant B's host:

```http
GET /reports/42 HTTP/1.1
Host: tenant-b.example.test
Cookie: JSESSIONID=...
```

Even when `tenant-b.example.test` is in the host allowlist, the business service must still verify:

- Which tenant the session/principal belongs to.
- Which tenant owns `report 42`.
- Whether the principal has permission to access that resource.
- Whether cookie scope is shared across subdomains.
- Whether proxy/backend caches are isolated by tenant/host.

Anti-pattern:

```java
// Never treat the Host string as proof of permission for that tenant.
String tenant = request.getServerName().split("\\.")[0];
return repository.findAllForTenant(tenant);
```

Splitting a prefix to determine a tenant may be part of **routing**, not authorization. Hostnames must map through a trusted registry, and permissions must depend on the principal/resource. With custom domains, parsing tenants from prefixes breaks down even further.

### 13.1. Session cookies and subdomain isolation

A cookie with `Domain=.example.test` can be sent to many subdomains in scope, whereas a host-only cookie applies only to the exact host. Choose cookie scope based on architecture/threat model rather than widening `Domain` zone-wide just because the firewall allows multiple subdomains.

`SameSite`, `Secure`, and `HttpOnly` protect different aspects. They **do not replace** tenant/resource checks when requests reach the backend.

## 14. What roles do CORS, CSRF, HSTS, CSP, and security headers play?

### 14.1. Host allowlists and CORS Origin allowlists are not equivalent

Frontend example:

```http
Origin: https://ui.example.test
Host: api.example.test
```

`Host` states **which server the request targets**; `Origin` states the **source of the browser context** on requests carrying Origin. Host allowlists and CORS allowed origins are two distinct policies:

- Host allowlist: is the backend allowed to serve `api.example.test`?
- CORS: is `https://ui.example.test` permitted by the browser to read responses from this API per config?
- Authorization: does the principal have permission to call the API/resource?

A valid `Origin` can still be rejected by CORS; a valid Host **does not enable cross-origin credentials**.

### 14.2. CSRF is not replaced by a host allowlist

CSRF exploits browsers automatically attaching cookies/session credentials to requests. Even when a request targets a valid host, it **can still be a CSRF request**. With session-cookie authentication, preserve CSRF protection on state-changing methods per policy.

Never configure:

```java
// ANTI-PATTERN: a host allowlist does not make CSRF unnecessary.
// http.csrf(csrf -> csrf.disable());
```

Nor should `Origin` or `Referer` be relied on as the sole CSRF defense in all cases when the framework provides a proper CSRF token mechanism.

### 14.3. HSTS protects the scheme on a hostname, not request host validation

`Strict-Transport-Security` instructs browsers to use HTTPS for the recorded hostname. It does not check whether the backend should serve that host. If enabling `includeSubDomains`, verify whether **every subdomain** is HTTPS-ready; do not equate HSTS scope with the firewall host allowlist.

A gateway may emit HSTS, while a Spring Security backend only emits the header when the request is seen as HTTPS. Untrusted host/scheme forwarding can cause wrong HSTS behavior. Therefore trusted forwarded-header configuration and TLS termination must be reviewed together.

### 14.4. CSP and response headers differ from Host validation

CSP, `X-Frame-Options`, `X-Content-Type-Options`, and `Referrer-Policy` are response-side browser protections. They do not make a client-supplied Host trustworthy and do not verify tenants.

When `StrictHttpFirewall` rejects a host before chain selection, the error response may **bypass `HeaderWriterFilter`**. If CSP/HSTS are required on all public error responses, the edge/container also needs matching policies. Avoid emitting conflicting CSP/HSTS across gateway and backend.

### 14.5. Password reset, OAuth redirects, and canonical URLs

Configure a deployment-controlled property:

```properties
# Illustrative: public address controlled by operations.
application.public-base-url=https://app.example.test
```

Use it to build security-sensitive URLs instead of concatenating `getScheme()+getServerName()` from unverified requests. If serving multiple hosts/tenants, look up the **verified domain registry** and pick the matching base URL rather than trusting any `Host` just because it matched a wildcard.

## 15. Unit testing `StrictHttpFirewall` with `MockHttpServletRequest`

To verify the firewall's host predicate, construct mock requests with explicit method, path, and **server name**. `MockHttpServletRequest` does not run an HTTP parser or proxy; direct tests verify **`StrictHttpFirewall`'s contract against request objects**.

### 15.1. Testing defaults, exact allowlists, and untrusted hosts

JUnit 5 / Spring Security Servlet 6.x example:

```java
import java.util.Locale;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AllowedHostFirewallUnitTest {

    private MockHttpServletRequest request(String hostname) {
        var request = new MockHttpServletRequest("GET", "/health");
        request.setServletPath("/health");
        request.setServerName(hostname);
        return request;
    }

    private StrictHttpFirewall allowAppAndApi() {
        var firewall = new StrictHttpFirewall();
        Set<String> allowed = Set.of(
            "app.example.test",
            "api.example.test");

        firewall.setAllowedHostnames(host ->
            host != null
                && allowed.contains(
                    host.toLowerCase(Locale.ROOT)));

        return firewall;
    }

    @Test
    void defaultFirewallDoesNotRestrictHostname() {
        var firewall = new StrictHttpFirewall();
        FirewalledRequest safe = firewall.getFirewalledRequest(
            request("untrusted.example"));

        assertEquals("untrusted.example", safe.getServerName());
        safe.reset();
    }

    @Test
    void acceptsExactApprovedHostname() {
        var firewall = allowAppAndApi();
        FirewalledRequest safe = firewall.getFirewalledRequest(
            request("app.example.test"));

        assertEquals("app.example.test", safe.getServerName());
        safe.reset();
    }

    @Test
    void rejectsUntrustedHostname() {
        var firewall = allowAppAndApi();

        assertThrows(RequestRejectedException.class, () ->
            firewall.getFirewalledRequest(
                request("attacker.example")));
    }

    @Test
    void acceptsCaseVariantOfApprovedDnsName() {
        var firewall = allowAppAndApi();
        FirewalledRequest safe = firewall.getFirewalledRequest(
            request("APP.EXAMPLE.TEST"));

        safe.reset();
    }
}
```

**Test explanation:**

- Default `StrictHttpFirewall` accepts any hostname **with respect to the allowed-hostnames rule alone**, provided the request violates no other rule.
- The custom predicate admits only the two approved hosts.
- Requests outside the allowlist throw `RequestRejectedException` immediately when `getFirewalledRequest(...)` runs.
- DNS host case variants are accepted because the predicate lowercases with `Locale.ROOT`.

Do not treat this example as proof that raw `Host` HTTP headers parse to identical `getServerName()` values in production. The test explicitly calls `setServerName`.

### 15.2. Testing subdomain suffixes to avoid `notexample.test`

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

boolean allowedZone(String hostname) {
    if (hostname == null) {
        return false;
    }
    String h = hostname.toLowerCase(Locale.ROOT);

    return h.equals("example.test")
        || h.endsWith(".example.test");
}

@Test
void suffixRequiresDnsLabelBoundary() {
    assertTrue(allowedZone("example.test"));
    assertTrue(allowedZone("tenant-a.example.test"));

    assertFalse(allowedZone("notexample.test"));
    assertFalse(allowedZone("attackerexample.test"));
    assertFalse(allowedZone("example.test.attacker.example"));
}
```

This is a **helper logic test**, not a claim that wildcards are always safe. If `unknown.example.test` has no registered tenant, the suffix check still returns true. An exact registry allowlist may be preferable to a suffix wildcard.

### 15.3. Testing that Host and port remain separate

```java
@Test
void hostnamePredicateDoesNotReceivePort() {
    var request = request("app.example.test");
    request.setServerPort(8443);

    var firewall = allowAppAndApi();
    var safe = firewall.getFirewalledRequest(request);

    assertEquals("app.example.test", safe.getServerName());
    assertEquals(8443, safe.getServerPort());
    safe.reset();
}
```

This test proves the predicate evaluates **server name**, not a Host string containing `:8443`. When ports have security significance, enforce listener/ingress policies or add a request-context rule at the appropriate layer.

### 15.4. Do not use empty methods in mocks

```java
// Easily causes tests to fail because empty HTTP method is not in default allowlist.
MockHttpServletRequest badSetup = new MockHttpServletRequest();
```

In Spring Test versions, the no-arg constructor can produce a method invalid for `StrictHttpFirewall`. When testing hosts, **always set a valid method and servlet path** so HTTP method errors are not confused with hostname errors.

## 16. MockMvc: testing hosts through Spring Security filters

A sample Spring MVC application:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HealthController {

    @GetMapping("/health")
    String health() {
        return "ok";
    }

    @GetMapping("/admin/reports")
    String reports() {
        return "private";
    }
}
```

Security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class AllowedHostDemoSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

### 16.1. MockMvc test for an allowed host

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AllowedHostMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void approvedServerNameCanReachHealthRoute() throws Exception {
        mvc.perform(get("/health")
                .with(request -> {
                    request.setServerName("app.example.test");
                    return request;
                }))
            .andExpect(status().isOk());
    }
}
```

The test assumes **only one matching host firewall policy is loaded** without competing test configurations. Spring Boot 3.x commonly provides the imports above; for newer versions, verify test auto-config packages.

### 16.2. Why not only set the `Host` header in MockMvc?

`MockHttpServletRequest` is constructed by the test framework, not produced by an HTTP parser. Calling:

```java
mvc.perform(get("/health")
    .header("Host", "attacker.example"));
```

**must not be assumed to update `getServerName()` like a real connector**. Depending on the MockMvc request builder and code path, `serverName` may remain at the mock's default.

When testing `setAllowedHostnames` itself, inspect or set **`serverName`** explicitly. When testing raw Host/parsing, use a real HTTP server.

### 16.3. Testing rejected hosts at the integration layer

A request with `setServerName("attacker.example")` can trigger `RequestRejectedException` from `FilterChainProxy`. Depending on `RequestRejectedHandler`/MockMvc setup, the exception may bubble into the test harness or turn into an error status.

Do not hardcode:

```java
// Not guaranteed to hold across every test context:
// .andExpect(status().isBadRequest())
```

as proof the host rule works. Unit tests with `assertThrows` in section 15 fit **firewall rules**; integration tests fit **handlers, selected security chains, and response statuses** for your real version/deployment.

### 16.4. Allowed hosts still must pass authorization

In the example, an ordinary user cannot read `/admin/reports` merely because the request carries Host `app.example.test`.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

@Test
void approvedHostDoesNotGrantAdminRole() throws Exception {
    mvc.perform(get("/admin/reports")
            .with(request -> {
                request.setServerName("app.example.test");
                return request;
            })
            .with(user("reader").roles("USER")))
        .andExpect(status().isForbidden());
}
```

This method supplements a class with `MockMvc mvc` injected and `spring-security-test`. It underscores that **host allowlists do not replace authentication/authorization**.

## 17. HTTP integration testing through public hostname, proxy, and backend

Because `getServerName()` comes from HTTP parsers/wrappers, test on a **real Servlet HTTP server** and edge when risks involve Host forwarding.

### 17.1. Testing standard host on staging

```bash
# Use only environments you own or are authorized to test.
curl -sS -D - -o /dev/null \
  'https://app.staging.example.test/health'
```

One successful call does not prove the host allowlist is right; also verify **disallowed hosts** are rejected at the intended layer, while sensitive routes still require authorization.

### 17.2. `--resolve` helps test host/certificate routing

If staging has an IP assigned to you, you can use:

```bash
# 203.0.113.10 is an example address from TEST-NET-3.
curl --resolve 'app.staging.example.test:443:203.0.113.10' \
  -sS -D - -o /dev/null \
  'https://app.staging.example.test/health'
```

The command preserves the URL hostname for Host/SNI/TLS verification while targeting a specific IP. It suits testing a specific virtual host on an authorized endpoint. Never use `-k` to skip TLS verification and conclude certificate/hostname validation works.

### 17.3. Testing requests with a different Host

In an **authorized** and controlled environment, test a request with a different Host to verify infrastructure rejects properly:

```bash
curl --http1.1 -sS -D - -o /dev/null \
  'https://app.staging.example.test/health' \
  -H 'Host: unexpected.staging.example.test'
```

**Important:** TLS SNI still reflects the URL's hostname, differing from your overridden Host header. The gateway may reject the mismatch **before the backend**, which may be by design. Do not interpret a lone status as proof `StrictHttpFirewall` ran.

Never send Host spoofing probes to third-party systems or unauthorized production. Use staging with a few targeted cases and avoid sensitive requests.

### 17.4. Comparing public vs. direct backend when authorized

If the backend has an internal listener you are authorized to test, compare:

```bash
# Direct backend only when permitted and matching upstream routing.
curl --http1.1 -sS -D - -o /dev/null \
  'http://127.0.0.1:8080/health' \
  -H 'Host: app.staging.example.test'
```

Interpret results with full context: a local backend sees the public Host directly, whereas public requests via ingress may add forwarded headers or wrap requests differently. Never assume both paths are always equivalent, especially when the gateway handles TLS, mTLS, authentication, or context prefixes.

### 17.5. Identifying the rejecting layer

| Observation | Possibility | Investigation step |
| --- | --- | --- |
| Public `400` without backend request logs | HTTP parser/gateway rejected Host or SNI mismatch. | Check ingress logs and routing. |
| Backend throws `RequestRejectedException` "domain untrusted" | `setAllowedHostnames` predicate rejected `getServerName()`. | Check actual serverName, trusted forwarding, allowlist config. |
| HTTP `404` for secondary Host | Virtual host/default server route does not recognize domain. | Check ingress routing and backend path. |
| HTTP `421 Misdirected Request` | HTTP authority/SNI/connection routing mismatch at some layer. | Inspect HTTP/2/3 server and TLS configuration. |
| HTTP `401`/`403` | Authentication, authorization, or CSRF. | Check principal/CSRF token and security chain. |
| HTTP `301`/`302` to unexpected host | Canonical URL or forwarded host mishandled. | Verify what generated `Location`. |
| CORS error despite allowed Host | Separate Origin/method/credentials policy. | Check preflight and CORS response. |
| CSP/HSTS missing on edge `400` errors | Response created before app header writers. | Identify response-emitting layer. |
| Backend returns URL with attacker domain | Link-building read untrusted host. | Switch to canonical base URL/tenant registry. |

Never treat a specific HTTP status as the **sole proof**. Use correlation IDs, public/inner hosts, and layer handling.

## 18. Pitfalls when testing and upgrading versions

### 18.1. `MockHttpServletRequest.setServerName` differs from raw Host

Mocks set `serverName` directly. Real HTTP servers parse `Host` and can extract ports, reject duplicate Hosts, or normalize authorities. Thus you need **unit tests** for predicates and **HTTP integration tests** for parsers.

### 18.2. Hostnames with uppercase or trailing dots

DNS names are generally case-insensitive, yet trailing dots and IDNs have corner cases. Test the exact approved canonicalization policy, without normalizing further after a host has been accepted.

### 18.3. `X-Forwarded-Host` spoofed by clients

If public ingress fails to sanitize forwarded headers while Spring Boot has forwarded processing enabled, the backend can see `getServerName()` from an untrusted source. Test trusted/untrusted requests on staging to verify the pipeline. Never add external hosts to the allowlist to mask a trust-boundary bug.

### 18.4. Valid Host yet wrong port/scheme

The host predicate sees only the name. `getServerPort()` or `getScheme()` can differ from expectations when TLS terminates at the edge. Enforce scheme/port policies at the listener/ingress or an appropriate rule, rather than writing `"app.example.test:443"` into allowedHostnames.

### 18.5. Valid Host yet wrong tenant

Domain → tenant registries can change during deployments. Implement cache invalidation, TTLs, and tests for disabled/reassigned tenants. Do not rely solely on `endsWith(".example.test")`.

### 18.6. Host aliases causing redirect loops

A gateway redirecting `www.example.test` to `example.test` while the backend redirects back can create a loop. The host allowlist may admit both for compatibility, yet the **canonical URL** must be unified at one layer and tested end-to-end.

### 18.7. Version and filter-ordering differences

Spring Security, Spring Framework, Spring Boot, Tomcat/Jetty/Undertow, and reverse proxies can change behavior after upgrades. Record framework versions, host predicates, forwarded-header strategies, ingress rules, and selected chains to run regressions across environment changes.

## 19. Regression matrix by deployment

| Scenario | Check at firewall | Check outside firewall |
| --- | --- | --- |
| `app.example.test` | Accept exact host. | TLS/certificate, routing, authentication. |
| `APP.EXAMPLE.TEST` | Case-normalization per policy. | SNI/ingress/canonical redirects. |
| `api.example.test` | Accept only if truly deployed. | API authorization/CORS/session. |
| `attacker.example` | Reject. | Edge should also reject unknown virtual hosts. |
| `notexample.test` | Must not suffix-match wrongly. | DNS ownership. |
| `tenant-a.example.test` | Per registry or suffix policy. | Tenant A active, user authorized. |
| `unknown.example.test` | Reject if unregistered. | Ingress must not wildcard-route uncontrolled. |
| `app.example.test.` | Per explicit trailing-dot policy. | Cookies, TLS, redirects. |
| `localhost` in production | Usually excluded from public allowlist. | Internal health/management access. |
| IPv4/IPv6 literals | Per explicit policy. | HTTP parser representation and network ACLs. |
| Host containing port | Name checked separately from port. | Listener/port/scheme policy. |
| SNI differs from Host | Servlet predicate may see only serverName. | TLS termination/edge authority consistency. |
| `X-Forwarded-Host` from client | Never trust/apply directly. | Edge strip/overwrite. |
| Forwarded host from trusted proxy | Depends on strategy/ordering. | Verify actual serverName at firewall. |
| Public HTTPS → HTTP backend | Host policy independent of scheme. | Secure cookies, HSTS, trusted forwarding. |
| `OPTIONS` preflight | Valid Host is insufficient. | CORS Origin/credentials policy. |
| `POST` with cookie session | Valid Host is insufficient. | CSRF token and authorization. |
| `GET /admin` from USER | Valid Host is insufficient. | ADMIN role or resource-level policy. |
| Reset-password URL generation | Valid Host is not the sole base URL. | Canonical public URL/domain registry. |
| CDN cache by host | Host allowlist does not fix cache keys. | Cache isolation and private/no-store. |
| HTTP parser rejects malformed Host | App firewall never ran. | Edge/container logs. |

### 19.1. Negative tests matter more than just seeing `200`

A secure configuration must prove:

- Disallowed hosts never reach sensitive handlers.
- Under-privileged users cannot enter admin routes **even when the Host is permitted**.
- Tenant A cannot read Tenant B's data even though both hosts are in the domain allowlist.
- Spoofed forwarded hosts do not make the backend generate reset links/redirects to foreign domains.
- Requests through the gateway vs. direct backend do not expose unexpected bypass paths.
- Temporary aliases/hosts are cleaned up after deployment.

### 19.2. When should you deny at the edge rather than in Spring Security?

**Prefer blocking unserved hosts as early as possible** at the HTTP server/ingress to reduce requests reaching the backend. Spring Security's allowlist acts as defense in depth, useful when backends host multiple virtual hosts or ingress rules may shift. Yet if the backend does not see the public Host (due to proxy rewrites), **the edge remains the owner of public Host validation**, while the app verifies upstream hostnames per the designed trust model.

## 20. Common design mistakes

### Mistake A — Allowing all hosts because "the backend has authentication"

Authentication does not make Host values trustworthy in reset links, redirects, or cache keys. When serving a single public hostname, exact-match is usually clearer than the allow-all default.

### Mistake B — Using `endsWith("example.test")`

That can admit `notexample.test`. Use exact-match or suffixes with a dot before the boundary, and still use a registry for dynamic tenants.

### Mistake C — Using request Host to build password-reset emails

Use a server-managed canonical base URL or verified tenant domain record. Never build security-sensitive links from an arbitrary Host.

### Mistake D — Trusting `X-Forwarded-Host` from any client

Forwarded headers must be sanitized and trusted only from trusted proxies. A valid-looking hostname in a forwarded header does not prove its source is trusted.

### Mistake E — Only testing raw `Host` headers in MockMvc

The firewall inspects `getServerName()`. If a mock header does not update `serverName`, the test may miss what it meant to prove. Use `setServerName` for unit/MockMvc tests and a real server for on-wire behavior.

### Mistake F — Thinking the predicate checks `https://host:443`

The predicate receives a hostname String. Scheme/port/TLS SNI must be handled separately.

### Mistake G — Allowing all subdomains without managing tenants

Suffix checks can admit unregistered or taken-over hosts. Use a tenant/domain registry with lifecycle and ownership checks.

### Mistake H — Allowing `localhost` in production for health checks

Fix the health probe's Host at ingress, or isolate a management listener/network; do not relax the entire public hostname policy.

### Mistake I — Disabling CSRF because Host is allowlisted

CSRF requests can still target valid hosts. Keep CSRF aligned with the cookie-session model.

### Mistake J — Treating CSP/HSTS as host validation

CSP/HSTS are browser/response policies, not HTTP Host checks in `FilterChainProxy`. Keep each layer on its own duty.

### Mistake K — Treating status `400` as proof Spring Security blocked it

The proxy/container may reject before Java. Distinguish via logs and per-hop tests.

### Mistake L — Attaching multiple conflicting firewall beans or customizers

Pick one owned policy, verify at runtime, and test after upgrades. Avoid scattered copy-pasted configs where one allows and another denies.

## 21. Diagnostic process for a rejected hostname

A practical workflow:

1. **Identify the public URL:** scheme, hostname, port, path, and HTTP version.
2. **Identify TLS/ingress:** certificate/SNI, virtual host, and default-server behavior.
3. **Identify the upstream request:** did the proxy preserve Host or replace it with an internal host?
4. **Identify trusted forwarding:** who created `Forwarded`/`X-Forwarded-Host`, and were client ones stripped?
5. **Observe `request.getServerName()` where Spring Security actually receives it** in a test environment.
6. **Inspect actual `setAllowedHostnames` config:** exact-match, lowercasing, aliases, IDN/trailing-dot/IP policy.
7. **Check `RequestRejectedException`:** was the host rejected at the firewall or did the error come from the parser/edge?
8. **Check the selected security chain** when the host is permitted.
9. **Check CORS/CSRF/auth/resource authorization**, as an allowed host does not mean an allowed request.
10. **Inspect response links, redirects, cookies, CSP/HSTS, and cache keys** to ensure host is never misused.
11. **Apply the smallest fix at the right layer**, add negative tests, and re-run through the public gateway.
12. **Record owner/rollback plan** for every added host or relaxed wildcard.

Never turn on a `host -> true` wildcard to "quick-fix" Host errors before knowing what actual hostname the Servlet request carries.

## 22. Servlet compared to Reactive/WebFlux

The **SPRING_SECURITY_HTTP_PROTECTION** service covers both Servlet and Reactive. However, `StrictHttpFirewall` operates on **`HttpServletRequest`**, not `ServerWebExchange`.

| Component | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Host allowlist | `setAllowedHostnames(Predicate<String>)` | Corresponding API per Reactive implementation/version |
| Host representation | `request.getServerName()` | Reactive URI/headers/connection info per corresponding API |
| Chain | `SecurityFilterChain` / `FilterChainProxy` | `SecurityWebFilterChain` / `WebFilterChainProxy` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Tests | MockMvc, `MockHttpServletRequest`, Servlet server | WebTestClient, Reactive HTTP server |
| Public edge | TLS/ingress/proxy trust still matters | Similarly, never bypass Reactor Netty/Reactive parsers |

Spring Security provides `StrictServerWebExchangeFirewall#setAllowedHostnames(...)` in modern Reactive releases, yet do not copy Servlet `getServerName()`/`MockHttpServletRequest` code into WebFlux. Reactive server requests represent authority/URIs differently; check Javadoc for your exact version and test with `WebTestClient` and a real HTTP server.

### 22.1. Illustrative Reactive example

```java
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

StrictServerWebExchangeFirewall firewall =
    new StrictServerWebExchangeFirewall();

// Default allows all hostnames per the corresponding API.
// Add policy only when fitting deployment and version.
firewall.setAllowedHostnames(host ->
    host != null && host.equalsIgnoreCase("app.example.test"));
```

This snippet **only instantiates/configures the object**, not a complete Spring Security WebFlux application config. Integrate the firewall using the Reactive API supported by your project version and verify behavior at runtime.

## 23. Practice scenarios

### Scenario A — Host header poisoning in email

An app reads `request.getServerName()` to build a reset-password link. A request to the public IP with an unfamiliar Host still gets processed.

**Guidance:** use a canonical public base URL from config; enforce exact-match hosts at ingress/app where appropriate; verify link generation and never log reset tokens.

### Scenario B — Wrong suffix check

Predicate `host.endsWith("example.test")` accepts `notexample.test`.

**Guidance:** use exact-match or check `host.equals("example.test") || host.endsWith(".example.test")`, while still checking domain ownership/tenant registry.

### Scenario C — Gateway rewrites Host

Public URL is `app.example.test`, yet the backend always sees `service.internal` and rejects at the firewall.

**Guidance:** clarify the edge/backend contract: either preserve the edge-verified public Host, or allow the internal upstream host at backend while the edge validates the public domain. Never add a wildcard allowing all hosts.

### Scenario D — Spoofed forwarded header

Client sends `X-Forwarded-Host: attacker.example`, and backend uses the forwarded host to build a redirect.

**Guidance:** strip/overwrite forwarded headers at the trusted edge; configure safe forwarded handling and generate redirects from a trusted canonical source.

### Scenario E — Port 8443

Firewall allowlist has `app.example.test:8443` yet `request.getServerName()` is `app.example.test`.

**Guidance:** hostname and port are separate; fix the allowed hostname and enforce port/HTTPS at ingress or via an appropriate request-context rule.

### Scenario F — Uppercase DNS name

Client uses `APP.EXAMPLE.TEST`, and a case-sensitive exact predicate blocks it despite being the same DNS name.

**Guidance:** compare DNS hostnames case-insensitively with `Locale.ROOT` or `equalsIgnoreCase` against the allowlist. Do not alter case semantics of paths/resources.

### Scenario G — Localhost in production

A health checker uses Host `localhost`; the team opens all hosts to make the probe pass.

**Guidance:** configure the exact probe Host or a separate management listener; never open globally without a genuine policy.

### Scenario H — Tenant B reads Tenant A's file

Both `tenant-a.example.test` and `tenant-b.example.test` are in the allowlist; a principal in B accesses A's resource.

**Guidance:** a host allowlist does not replace object-level authorization. Bind user/tenant/resource and audit cache/session isolation.

### Scenario I — MockMvc spoofed Host fails to trigger rejection

A test uses `.header("Host", "attacker.example")`, yet `getServerName()` in the mock stays at its default.

**Guidance:** set `setServerName` explicitly for unit/MockMvc firewall tests; use a real HTTP server to test Host header parsing.

### Scenario J — TLS SNI differs from Host

An HTTPS request sends SNI `app.example.test` yet Host `other.example.test`.

**Guidance:** the firewall sees only Servlet `serverName`; TLS/edge must handle authority/SNI mismatches properly. Do not assume the host predicate verifies TLS.

### Scenario K — Trailing-dot alias

`app.example.test.` is rejected while `app.example.test` is allowed.

**Guidance:** define an explicit canonicalization policy and test TLS/cookies/redirects; never strip trailing dots blindly everywhere.

### Scenario L — Revoked custom domain

A customer previously registered `shop.customer.example`, later deleted the domain, yet the registry/backend still allows it.

**Guidance:** revoke route/certificate/cache entries/allowlist entries and enforce a domain-ownership lifecycle to prevent stale custom-domain mappings.

### Scenario M — CORS from a valid host

Backend allows `api.example.test`, and browser origin `https://evil.example` is blocked by CORS.

**Guidance:** these are two independent decisions: Host accepted and Origin allowed. Never relax CORS to a wildcard just because the Host is valid.

### Scenario N — Session POST allowed by host yet CSRF 403

`POST /settings` uses Host `app.example.test` and a session cookie, yet lacks a CSRF token.

**Guidance:** a host allowlist does not waive CSRF. Inspect token repository/handler and auth without disabling protection.

### Scenario O — Reset URL uses an old Host alias

After migration, the app still sends emails containing `old.example.test` even though users visit `app.example.test`.

**Guidance:** a public base URL config or tenant domain registry must be the primary source, rather than picking hosts from arbitrary requests or stale aliases.

## 24. Production deployment checklist

1. **Explicitly document which hostname(s) the app is allowed to serve** in each environment.
2. **Remember default `StrictHttpFirewall` allows all hostnames**; do not treat default as host hardening.
3. **Understand `setAllowedHostnames`'s input is `request.getServerName()`**, not a raw Host string with port.
4. **Use exact-match allowlists whenever possible**, avoiding wildcards and suffixes lacking label boundaries.
5. **Never use `contains`/`startsWith`/`endsWith("example.test")`** to check domain membership.
6. **Compare DNS hostnames case-insensitively** under an explicit canonicalization policy.
7. **Define trailing-dot, IDN/Punycode, and IPv4/IPv6 policies** if the system supports them.
8. **Do not confuse port, scheme, and TLS SNI with the hostname predicate**.
9. **Sanitize forwarded headers at trusted proxies**, never trusting `X-Forwarded-Host` from Internet clients.
10. **Verify ordering of forwarded-header processing relative to `FilterChainProxy`**, measuring actual `getServerName()`.
11. **Block unknown virtual hosts at ingress/HTTP server**, using Spring Security's host allowlist as defense in depth.
12. **Do not open localhost/internal DNS in production** just because health checks fail Host checks.
13. **Never construct reset links, OAuth redirects, or callbacks from unverified Hosts**.
14. **Manage custom-domain/tenant registries and lifecycles**; matching a suffix does not guarantee active/owned.
15. **Keep authentication and resource-level authorization** even for approved hostnames.
16. **Control cookie domains, sessions, CSRF, and CORS Origins** independently of host policy.
17. **Verify HSTS/CSP/security headers** at response-emitting layers, including edge errors if required.
18. **Separate predicate unit tests from HTTP parser/ingress tests**; MockMvc Host headers may not change `serverName`.
19. **Test rejected hosts, uppercase, aliases, lookalike subdomains, and SNI mismatches** in authorized environments.
20. **Ensure cache keys are isolated by authority/tenant**, never caching private content as public.
21. **Do not relax URL/HTTP method firewall rules** just to fix host rejections.
22. **Never log credentials, Cookies/sessions, or reset tokens** when debugging Host/forwarding.
23. **Distinguish Servlet and Reactive APIs**, never porting `StrictHttpFirewall` verbatim to WebFlux.
24. **Record owner, allowlist changes, alias expiration dates, tests, and rollback plan**.
25. **Run regressions after every proxy, TLS, container, Spring Boot, or Spring Security change**.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Source — StrictHttpFirewall.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/firewall/StrictHttpFirewall.java)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Framework Reference — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html)
- [Spring Framework API — ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)
- [Spring Security API — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [OWASP — HTTP Host header attacks](https://portswigger.net/web-security/host-header)
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
