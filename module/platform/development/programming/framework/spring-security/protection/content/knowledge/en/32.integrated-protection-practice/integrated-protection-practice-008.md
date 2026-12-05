# Deploying HTTPS Behind a Reverse Proxy and Verifying HSTS

## 1. Practice Context

In a Spring Security system, browsers typically connect via HTTPS to a **reverse proxy** (Nginx, ingress, load balancer, or CDN), while the Spring Boot application runs HTTP on an internal network. This is valid when TLS terminates at a trusted edge, yet it creates a critical boundary: **the browser is using HTTPS while the Java application sees an HTTP connection**.

If that boundary is mishandled, the app may generate `http://` redirect URLs, omit required cookie attributes, or fail to emit `Strict-Transport-Security` (HSTS) because Spring Security does not recognize the request as secure. Testing only with `MockMvc` or inspecting an Nginx config is insufficient to prove browsers actually received and cached HSTS.

This exercise belongs to the **Integrated Practice** chapter of `SPRING_SECURITY_HTTP_PROTECTION`. Learners will deploy an HTTPS flow while keeping Spring Security HTTP defenses intact, inspect proxied requests, and verify HSTS enforcement in a real browser. Examples use Nginx and Spring Boot Servlet; a dedicated section covers WebFlux/Reactive.

### Expected Outcomes

After completing this practice, learners should be able to demonstrate:

1. The browser connects to `https://app.example.com` with **valid TLS and certificate**.
2. An initial `http://app.example.com` request receives an explicit redirect to HTTPS when the browser has not cached HSTS yet.
3. The reverse proxy passes the exact **external scheme/host/port** to Spring Security via controlled forwarded headers.
4. Actual HTTPS responses carry **one consistent HSTS policy**, such as `Strict-Transport-Security: max-age=300` during testing.
5. Once HSTS is cached, subsequent HTTP visits upgrade to HTTPS inside the browser **before sending an HTTP request over the wire**, for the duration of the policy.
6. Login, logout, session cookies, CSRF, other security headers, and proxied requests continue working properly.

**Scope:** This guide is an adaptable lab template, not a complete production configuration covering every CA, DNS, firewall, CDN, or TLS policy. Hostnames, certificate paths, and endpoints are illustrative; replace them with provisioned values from your test environment.

## 2. Understanding HTTPS, Redirects, and HSTS Correctly

HTTPS encrypts and authenticates transport using TLS. HSTS is a **browser-remembered policy** delivered over a valid HTTPS response: for a specified duration, the browser automatically uses HTTPS on subsequent visits to that host even when the user types `http://`.

Typical flow:

```mermaid
sequenceDiagram
    participant B as Fresh browser
    participant N as Nginx (TLS edge)
    participant S as Spring Security
    B->>N: GET http://app.example.com/login
    N-->>B: 308 Location: https://app.example.com/login
    B->>N: TLS handshake + GET https://app.example.com/login
    N->>S: Internal HTTP + X-Forwarded-Proto: https
    S-->>N: 200 + Strict-Transport-Security: max-age=300
    N-->>B: 200 HTTPS + Strict-Transport-Security
    Note over B: Remember HSTS for app.example.com
    B->>B: Next visit: rewrite http:// to https:// before connecting
    B->>N: TLS handshake + GET https://app.example.com/account
```

### Redirects and HSTS Act at Two Different Moments

| Mechanism | When It Acts | Key Distinction |
| --- | --- | --- |
| HTTP → HTTPS redirect (301/302/307/308) | After the server **receives** an HTTP request | Does not stop an active MitM from tampering with the first HTTP response. |
| Cached HSTS | Before the browser sends a new request | Upgrades to HTTPS client-side; avoids sending plain HTTP over the network. |
| HSTS preload | Before the very first connection, if listed in browser preload lists | Requires strict long-term HTTPS commitment for the domain and all subdomains; slow to undo. |
| `Secure` cookie flag | When the browser decides whether to attach a cookie to a request | An independent defense; does not replace redirects or HSTS. |

Syntax examples:

```http
Strict-Transport-Security: max-age=300
Strict-Transport-Security: max-age=31536000; includeSubDomains
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

These are **three distinct options**—never emit all three at once. `max-age` is measured in **seconds** (e.g., `300` is 5 minutes, `31536000` is roughly one year). `includeSubDomains` extends enforcement to every subdomain of the issuing host; `preload` signals eligibility for the preload process, and **merely adding `preload` does not enroll the domain in browser lists**.

Browsers accept HSTS only over a **trusted HTTPS connection**; headers sent over HTTP are ignored. HSTS applies to **hostnames**, not IP addresses. When a certificate error occurs on an HSTS-protected host, browsers generally disallow clicking through the warning.

**Important limits:** HSTS does not encrypt the internal HTTP hop from proxy to Spring, does not replace certificate validation, does not prevent CSRF/XSS, and does not replace `CSP`, `SameSite`, or authorization. It governs whether the browser chooses HTTPS when connecting to the host.

## 3. Lab Design and Deciding Who Owns HSTS

### 3.1. Assumed Architecture

| Component | Sample Value | Constraints |
| --- | --- | --- |
| Public hostname | `app.example.com` | DNS points cleanly to the reverse proxy. |
| Client → Nginx | HTTPS port `443` | Certificate SAN includes `app.example.com`, unexpired, signed by a browser-trusted CA. |
| HTTP → HTTPS | HTTP port `80` → 308 redirect | Keep only if initial HTTP access must be supported; never rely on HTTP to deliver HSTS. |
| Nginx → Spring Boot | `http://127.0.0.1:8080` | Reachable only from the local proxy in the lab; **never expose port 8080 publicly**. |
| Application | Spring Boot + Spring Security | Form login or public HTML endpoint `/login` used to verify HSTS. |
| Trial HSTS | `max-age=300`, `includeSubDomains` off | Limits blast radius during lab testing; not the final production value. |

In this lab, **Spring Security owns the HSTS header**; Nginx handles TLS termination, redirects, and forwarding metadata. Afterward, Section 9 shows the alternative where the **proxy/CDN owns HSTS** when operationally preferable.

Never let both Spring and the proxy emit two HSTS headers with conflicting policies. Browsers may handle duplicate headers differently from what operators assume; designate a single owner layer and inspect the final response.

### 3.2. Prerequisites

- Permission to configure DNS, HTTPS ports, certificates, and Nginx in the test environment.
- Spring Boot running on port 8080 on a trusted network, protected by Spring Security Servlet **or** Reactive.
- `curl` and a browser with DevTools; Playwright only if automating checks.
- Access to reverse proxy and application logs without copying passwords, session cookies, or tokens into reports.
- A test domain with valid TLS. Using an untrusted self-signed certificate **does not prove** browsers accept HSTS under production conditions.

When Nginx and Spring run on separate machines, replace `127.0.0.1:8080` with the controlled internal backend address. If Nginx runs in a separate container, `127.0.0.1` refers to **the Nginx container itself**, not Spring; use the private network service name and lock down the backend port.

## 4. Configuring Nginx as an HTTPS Reverse Proxy

Assume certificates and private keys are installed at the lab paths. Example server blocks:

```nginx
# Initial HTTP: redirect only to the known HTTPS hostname.
server {
    listen 80;
    server_name app.example.com;
    return 308 https://app.example.com$request_uri;
}

# Public HTTPS reverse proxy.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        # Canonical public host/scheme/port.
        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # In a single-proxy setup, do not preserve client-supplied X-Forwarded-For.
        proxy_set_header X-Forwarded-For $remote_addr;

        # Strip unverified scheme/prefix headers from the client.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Forwarded-Ssl "";
    }
}
```

**Rationale for each decision:**

1. `listen 80` redirects strictly to the fixed expected hostname, avoiding building redirects from an untrusted `Host` header.
2. `listen 443 ssl` and `ssl_certificate`/`ssl_certificate_key` serve TLS for the public domain. Protect private key permissions and maintain certificate renewal.
3. `proxy_pass` uses internal HTTP **only when this hop sits inside a trusted network zone**. Across untrusted networks, use HTTPS/mTLS to the backend per deployment model.
4. `X-Forwarded-Proto: https` tells Spring the client used HTTPS, **provided** the app trusts only this proxy. `X-Forwarded-Host` and `X-Forwarded-Port` keep URLs/redirects aligned to the public origin.
5. Forwarded values are **overwritten at the trusted edge**. Never pass raw client `Forwarded` or `X-Forwarded-Proto` through; otherwise clients can spoof secure state or hosts.
6. No `add_header Strict-Transport-Security ...` appears here because this lab designates **Spring Security as the HSTS emitter**.

In a CDN → Nginx → Spring topology, **do not copy the snippet above verbatim** if Nginx is no longer the outer TLS terminator. When the CDN terminates HTTPS and forwards HTTP to Nginx, Nginx's `$scheme` is `http`; configure the forwarded-header chain from the **trusted proxy**, scrub client headers, and pass only the verified public scheme. Never hardcode `https` on a port directly reachable via public HTTP.

### 4.1. Validate Nginx Configuration Before Reloading

In an environment you manage, test syntax before reloading:

```bash
nginx -t
nginx -s reload
```

These commands are **illustrative** operational steps not executed here. In production with service managers or Kubernetes ingress, roll out via your standard mechanism and verify rollout health, TLS connectivity, and access logs.

If a domain fails to match `server_name` or multiple virtual hosts exist, check default-server ordering and reject unknown hosts. Behind a WAF/CDN, verify that layer's policies too because the final response may differ from origin Nginx settings.

## 5. Teaching Spring Boot to Recognize Edge HTTPS Accurately

### 5.1. Why Forwarded Headers Determine Whether HSTS Appears

In Servlet, Spring Security emits HSTS only when the request is considered secure, e.g., `request.isSecure() == true`. When TLS terminates at Nginx and Spring receives internal HTTP, `isSecure()` defaults to `false`.

Spring Boot provides forwarded-header handling to restore external scheme/host/port behind a proxy:

```properties
# Example for Spring Boot 3.x/4.0 using Spring Framework forwarded header handling
server.forward-headers-strategy=framework
```

In newer Spring Boot references, the property path may appear as:

```properties
# Format described in newer Spring Boot documentation:
server.request.header.forwarded.strategy=framework
```

**Use only the property matching your project's Spring Boot version**—never set both assuming they stack. Spring Boot 3.5/4.0 documentation uses `server.forward-headers-strategy` with values like `NATIVE`/`FRAMEWORK`; newer docs describe `server.request.header.forwarded.strategy` with `web-server`/`framework`. When using `native`/`web-server`, verify container behavior (Tomcat, Jetty, Netty, etc.) against your real proxy network. Spring Framework provides `ForwardedHeaderFilter` for Servlet and `ForwardedHeaderTransformer` for Reactive.

**Mandatory trust boundary:** enable forwarded-header processing only when the ingress/proxy strips or overwrites untrusted `Forwarded` and `X-Forwarded-*` headers. Also block direct Internet access to the backend port; a Spring property alone cannot make client-supplied headers trustworthy.

### 5.2. Configuring Spring Security Servlet to Own HSTS

Java DSL example for a `SecurityFilterChain` using form login, default CSRF, and short-lived trial HSTS:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HttpProtectionConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(300)
                    .includeSubDomains(false)
                    .preload(false)));

        return http.build();
    }
}
```

When the request is recognized as HTTPS, expected response:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=300
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
...
```

This example keeps all default security headers intact. Depending on version and app, cache, content-type, frame-options, and other headers accompany it; **never use `headers().disable()`** just to configure HSTS. Verify by routing requests through the real filter chain and public HTTPS domain.

If the app defines **multiple `SecurityFilterChain` beans**, check which chain matches the request. A public or login route handled by another chain may emit different HSTS or none at all. Error pages generated by a proxy/CDN also bypass Spring's filter chain.

### 5.3. Reactive WebFlux Variant

WebFlux uses `ServerHttpSecurity` and Reactive header writers with different HSTS method names:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHttpProtectionConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofSeconds(300))
                    .includeSubdomains(false)
                    .preload(false)))
            .build();
    }
}
```

Never use Servlet's `HttpSecurity`, `HttpServletRequest`, or `ForwardedHeaderFilter` in a pure WebFlux app. In WebFlux, inspect the `ServerHttpRequest` scheme after `ForwardedHeaderTransformer` or native handling runs, then verify final proxied headers just like Servlet.

## 6. Verify Functional Flows Before Verifying HSTS

### 6.1. TLS and Redirects on the Public Hostname

From a test host with access to the public domain:

```bash
# Initial HTTP request: expect a redirect to HTTPS.
curl --silent --show-error --dump-header - --output /dev/null \
  http://app.example.com/login

# HTTPS request: curl must verify the certificate cleanly.
curl --silent --show-error --dump-header - --output /dev/null \
  https://app.example.com/login

# Follow all responses along the redirect chain.
curl --silent --show-error --location --dump-header - --output /dev/null \
  http://app.example.com/login
```

The initial HTTP call should return `308 Permanent Redirect` with `Location: https://app.example.com/login`. HSTS **is not needed** on HTTP responses; if present, browsers ignore it anyway.

On the HTTPS call, confirm a valid certificate, the final URL matches the target domain, no redirect loops occur, and Spring's HSTS header appears. Never use `curl -k`/`--insecure` as TLS verification evidence. Note that `curl` proves the server emits HSTS, **not that a browser has cached and enforced it**.

To inspect certificate/TLS details with OpenSSL:

```bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -verify_return_error
```

Inspect the certificate chain, hostname/SANs, trusted CA, expiration date, and negotiated TLS protocol. This observes the TLS handshake; exact hostname validation depends on OpenSSL flags and version, so combine it with browser and `curl` checks.

### 6.2. Inspect Headers on the Exact Response

Expected output when hitting HTTPS directly:

```http
GET /login HTTP/1.1
Host: app.example.com

HTTP/1.1 200 OK
Strict-Transport-Security: max-age=300
Content-Type: text/html;charset=UTF-8
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

If a request returns `302`, `401`, `403`, or a gateway error, inspect **headers on that exact response**. Do not look solely at the final post-redirect login page assuming every hop carried HSTS.

For login/logout, also verify cookies carry appropriate `Secure`/`HttpOnly`/`SameSite` flags, form submissions carry valid CSRF tokens, and `Location` redirects preserve HTTPS. Seeing HSTS does not prove session/cookie safety if those fail.

## 7. Verifying HSTS in a Real Browser

### 7.1. First Visit and Subsequent Visits

Use a fresh browser profile or test environment with no saved HSTS for the domain:

1. Open DevTools → **Network** and enable **Preserve log**.
2. Navigate to `http://app.example.com/login`. Without cached HSTS/preload, the browser should hit the HTTP → HTTPS redirect. Click each entry to inspect status and `Location`.
3. On the final HTTPS response, confirm `Strict-Transport-Security: max-age=300` in **Response Headers**. Also inspect the **Security** tab to confirm valid TLS/certificate.
4. Open a new tab and type `http://app.example.com/login` again before `max-age` expires.
5. Verify the browser upgrades to HTTPS. Browsers may show **307 Internal Redirect** or an internal HSTS note in DevTools depending on engine and version.
6. To prove HTTP traffic **no longer crosses the network** once HSTS is cached, check the proxy's port-80 access log during the second visit or use packet capture in the test lab.

**Caution:** a test asserting only that the final URL starts with `https://` can **pass even if HSTS is broken**, because Nginx still issues a 308 redirect. Gather proof that the browser chose HTTPS before sending an HTTP request, or recorded the HSTS entry.

Browsers already enforcing HSTS via preload, a parent domain with `includeSubDomains`, or a previously visited profile do not represent a "first visit." Document the profile state, domain, and cache/HSTS state in your test report.

### 7.2. Different Tabs, Logout, and Subdomains

HSTS is scoped per host, not per user or session. Logging out, closing a tab, or clearing session cookies **does not clear HSTS by default**. All tabs in the same browser profile share the stored HSTS policy.

When using `includeSubDomains`, test real subdomains with valid HTTPS and certificates—not just the apex/primary hostname. A legacy HTTP-only server at `legacy.app.example.com` becomes unreachable over HTTP once `app.example.com` is cached with `includeSubDomains`. Audit every subdomain before enabling it.

### 7.3. HSTS, Browser Cache, and Service Workers

If the browser serves HTML from cache, you may be reading a stale response. In DevTools, distinguish **network responses**, **disk/memory cache**, and **Service Workers**. Never assume a newly deployed policy reached users just because code shipped. Test with a clean profile or cache/Service Worker bypass during measurement, then re-test normal mode to confirm offline features still work.

Sending `max-age=0` over **valid HTTPS** clears dynamic HSTS for that issuing host once received. However, it does not clear HSTS inherited from an active parent domain with `includeSubDomains`, and **does not immediately remove** a domain from browser preload lists. That is why staged HSTS rollouts matter.

## 8. Testing at the Spring Security Layer

### 8.1. Servlet: Confirm Spring Emits the Header on Secure Requests

With Spring Boot Test, `MockMvc`, and `spring-security-test` wired to the app:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HstsServletTest {

    @Autowired
    MockMvc mvc;

    @Test
    void secureRequestGetsHsts() throws Exception {
        mvc.perform(get("/login").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security", "max-age=300"));
    }

    @Test
    void insecureRequestDoesNotGetHsts() throws Exception {
        mvc.perform(get("/login").secure(false))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist("Strict-Transport-Security"));
    }
}
```

This test assumes `/login` is served by `formLogin` with security filters integrated into `MockMvc`. If the app customizes the login URL or uses another chain, adjust endpoints and expectations accordingly.

`secure(true)` merely simulates a request already treated as HTTPS. It does not traverse Nginx or verify safe forwarded headers. When local tests pass yet live browsers lack HSTS, look at **the proxy chain, scheme detection, filter chain selection, or edge-generated responses**.

### 8.2. Reactive: Verify Response with WebTestClient

For WebFlux, assert against an HTTPS URI using `WebTestClient` wired with Spring Security:

```java
// Inside a test class that initialized WebTestClient client with WebFlux Security:
client.get()
    .uri("https://app.example.com/login")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Strict-Transport-Security", "max-age=300");
```

How `WebTestClient` simulates URIs/schemes depends on how the server, controller, and test context are bound; verify against your actual client and endpoint. Even if passing, still test separately through the reverse proxy.

### 8.3. Playwright: Verify Final Headers in the Browser

TypeScript example for a deployed environment with a valid certificate:

```typescript
import { test, expect } from "@playwright/test";

const BASE = "https://app.example.com";

test("HTML through proxy receives a single HSTS policy", async ({ page }) => {
  const response = await page.goto(BASE + "/login", {
    waitUntil: "domcontentloaded",
  });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);

  const hsts = await response!.headerValues("strict-transport-security");
  expect(hsts).toHaveLength(1);
  expect(hsts[0]).toBe("max-age=300");

  expect(await page.evaluate(() => window.isSecureContext)).toBe(true);
  expect(new URL(page.url()).protocol).toBe("https:");
});

test("HTTP visit ends at HTTPS", async ({ page }) => {
  await page.goto("http://app.example.com/login");
  await expect(page).toHaveURL(/^https:\/\/app\.example\.com\/login/);
});
```

Playwright's `response.headerValues(...)` catches duplicate HSTS headers when exposed by the browser. The second test proves only **the final HTTPS destination**; pair it with Network/proxy log checks from Section 7 to distinguish browser HSTS upgrades from server HTTP redirects.

To test the real reverse proxy, never intercept Playwright routes with a mock HTTP handler in place of the live server. If tests use cookies/login, use synthetic test accounts and protect `storageState`, HAR, or trace files because they contain session tokens.

## 9. Alternative: Let Nginx/CDN Own HSTS

In architectures hosting multiple apps under one TLS edge, operations may prefer Nginx or the CDN to emit HSTS consistently—including on proxy-generated error pages. Example Nginx HTTPS block:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;
    # ssl_certificate, ssl_certificate_key, and other TLS settings...

    # One HSTS policy at the edge, including error responses.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        # proxy_set_header directives same as Section 4.

        # Do not forward Spring's HSTS to avoid duplicates.
        proxy_hide_header Strict-Transport-Security;
    }
}
```

This is an **alternative variant** to Section 4, not a second `server` block to add alongside it for the same hostname. Operations can also disable HSTS specifically in Spring Security while keeping all other security headers intact:

```java
// Servlet, inside existing HttpSecurity configuration:
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts.disable()));
```

Never disable all headers via `headers.disable()` for this purpose. In Reactive, disable HSTS specifically using `ServerHttpSecurity`'s matching customizer.

**Nginx-specific caveat:** `add_header ... always` emits headers across statuses including 4xx/5xx. In many Nginx versions, defining `add_header` inside a `location` block suppresses `add_header` inheritance from the outer `server` block (newer versions offer `add_header_inherit`). Inspect the live config and test 200, 302, 403, 404, and 502 responses—never assume HSTS appears on every route solely because a server-level `add_header` exists.

If a CDN/WAF generates responses before requests reach Nginx, Nginx headers **will not appear** on those responses. If the CDN owns HSTS, configure it at the CDN and measure against the public hostname. Never let multiple layers emit differing HSTS values and guess override order.

## 10. Diagnosing Deployment Failures

| Symptom | Hypothesis to Check | Resolution |
| --- | --- | --- |
| HTTPS works, but Spring omits HSTS | Backend sees HTTP because forwarded headers aren't trusted or the header writer chain didn't run. | Inspect proxy-set `X-Forwarded-Proto`, version-matched Boot config, `request.isSecure()`, and matched `SecurityFilterChain`. |
| HSTS appears only when hitting backend directly | Proxy/CDN strips or alters the header, or serves a cached stale response. | Compare origin vs. public edge responses; check header and cache rules. |
| Page loops HTTP ↔ HTTPS | Backend redirects to HTTP due to wrong scheme, or proxy adds duplicate redirects. | Inspect `Location` at every hop, forwarded host/proto/port, and canonical URLs. |
| `Location` redirects to an unknown host | Untrusted `Host`/`X-Forwarded-Host` or arbitrary host rewriting. | Allowlist hosts and overwrite forwarded headers at ingress; never build redirects from client values. |
| Session cookie vanishes after login | Mismatched `Secure`/`Domain`/`Path`/`SameSite`, proxy rewriting cookies, or bad HTTPS detection. | Inspect `Set-Cookie` in Network and stored browser cookies; check callbacks and CSRF. |
| HTTP carries HSTS, yet browser stays on HTTP | HSTS over HTTP is ignored; browser has not received an HTTPS policy. | Emit HSTS on valid HTTPS responses with a trusted certificate. |
| Multiple differing HSTS headers | Spring, Nginx, and CDN are all emitting HSTS. | Pick a single owner and verify `headerValues`/Network across all responses. |
| 502 error page lacks HSTS | Only Spring emits HSTS; proxy generated the error before calling backend. | Define edge error-response policy; if edge owns HSTS, use `always` and verify inheritance. |
| Legacy site breaks after enabling `includeSubDomains` | HTTP-only subdomain or invalid TLS certificate. | Audit all subdomains before expanding; migrate them to HTTPS or adjust strategy pre-rollout. |
| Browser still forces HTTPS after removing header | Cached HSTS remains active until `max-age` expires, or preload/parent governs it. | Send `max-age=0` over HTTPS for the host if appropriate, check parent/preload, and plan rollback ahead of time. |
| `curl` passes, but browser fails | Browser uses stale cache/HSTS, mixed content, cookie policy, or CSP differences. | Test with a clean browser profile, DevTools Network/Security, and inspect live behavior. |
| Header missing only on specific URLs | Route hits a different `SecurityFilterChain`, proxy location, CDN cache, or error page. | Build a path/status matrix and verify the owner at each tier. |

### Testing Forwarded-Header Security

In an authorized test environment, send spoofed headers from the client:

```bash
# Proxy must overwrite/strip client-supplied X-Forwarded-Proto.
curl --silent --show-error --dump-header - --output /dev/null \
  --header "X-Forwarded-Proto: http" \
  https://app.example.com/login
```

With Section 4's Nginx config, the proxy sends the verified public `https` value upstream, so HSTS and redirects ignore the spoofed client header. Also test `Forwarded`, `X-Forwarded-Host`, and related variants if accepted by the ingress. Never expose the backend port to the Internet just to run this test.

In multi-proxy chains, trusting all `X-Forwarded-*` headers by default is unsafe: define every trusted hop, how each tier normalizes headers, and enforce matching network rules.

## 11. Strategy for Rolling Out HSTS to Production

HSTS can lock users out of an application if HTTPS or certificates break. Roll out incrementally based on operational maturity:

| Stage | Sample Header on HTTPS | Prerequisites Before Expanding Scope |
| --- | --- | --- |
| Lab / limited trial | `max-age=300` | Valid certificate, working routes/redirects/cookies, browser caches HSTS. |
| Pilot | `max-age=86400` | Monitoring for TLS, redirects, key endpoints, and operations. |
| Stable single-host | `max-age=31536000` | Proven HTTPS uptime, certificate renewal, outage runbooks, auxiliary URL checks. |
| Expand to subdomains | `max-age=31536000; includeSubDomains` | Complete subdomain inventory serving valid HTTPS. |
| Consider preload | `max-age=63072000; includeSubDomains; preload` | Meets current criteria at `https://hstspreload.org/` with long-term approval. |

These milestones illustrate a phased path, not rigid fixed waiting periods. Once `max-age` increases, browsers that received it continue enforcing HTTPS until expiry even if you remove the header. For preload, removal depends on browser release cycles and can take a long time.

**Subdomains still need independent HSTS:** a browser may visit `login.example.com` directly before ever seeing HSTS on `example.com`. Never assume an apex domain header protects users before they load that domain (unless legitimately preloaded).

Operations plans should cover certificate expiry alerts, auto-renewal, TLS availability, redirect checks, HSTS header logging, browser error monitoring, CDN invalidation, and designated rollback owners. HSTS never replaces certificate renewal or HTTPS uptime.

## 12. Practice Acceptance Matrix

| ID | Action | Passing Result | Tool / Observation |
| --- | --- | --- | --- |
| T01 | Visit `https://app.example.com/login` | Valid TLS, zero certificate warnings | Browser Security tab, `curl` without `-k` |
| T02 | Request `http://app.example.com/login` with no cached HSTS | Receives 308 redirect to canonical HTTPS host | `curl`, fresh DevTools profile |
| T03 | Request HTTPS via proxy and inspect response | Exact `max-age=300` HSTS on document | Network Response Headers |
| T04 | Inspect HTTP response | HTTP HSTS not treated as valid; redirect works | `curl -D -` |
| T05 | Second HTTP visit from HSTS-primed browser | Browser upgrades to HTTPS before sending HTTP, within `max-age` | DevTools and port-80 proxy logs |
| T06 | Test login/logout/CSRF | Session authenticates, valid POSTs pass, HTTPS redirects, proper cookies | Browser Network/Application tabs |
| T07 | Spoof `X-Forwarded-Proto` from client | Proxy prevents client from altering backend-trusted scheme | Send test header over public HTTPS |
| T08 | Inspect 200, 302, 403, 404, 502 responses | Header policy matches generating tier | DevTools, edge logs |
| T09 | Test incognito / clean profiles | Consistent behavior; distinguishes server redirect from HSTS upgrade | Multi-engine browser tests |
| T10 | If `includeSubDomains` enabled | Every target subdomain serves valid HTTPS/cert | Inventory, DNS, TLS checks |
| T11 | If behind CDN | Cache hit/miss and POPs neither drop nor duplicate HSTS | Compare Network vs. edge |
| T12 | App-level Servlet/Reactive tests | HSTS emitted only on requests treated as secure | `MockMvc` / `WebTestClient` |

**Acceptance criteria:** gather evidence across **three places**: app-level tests, responses through the public reverse proxy, and live browser behavior. Final evidence must prove valid HTTPS, browser receipt of HSTS, zero cross-tier conflicts, and intact core authentication flows.

## 13. Extension Exercises

### Exercise A — Debugging HSTS Lost Behind a Proxy

A team has passing `MockMvc` tests with `secure(true)`, yet `https://app.example.com/login` returns no HSTS header. Build an evidence chain:

1. Did the HTML response traverse the expected Spring Security chain?
2. What does the backend observe for `request.isSecure()` behind the proxy?
3. Who emits forwarded headers, and can clients tamper with them?
4. Did Spring Security or the CDN accidentally disable or overwrite HSTS?
5. After fixing, did a real browser record HSTS?

Answers must identify **the exact root cause**, not just say "add HSTS in Nginx."

### Exercise B — Two Tiers Emit Conflicting HSTS

Spring emits `max-age=300`, while the CDN emits `max-age=31536000; includeSubDomains`. Design a single-owner policy, inspect delivered header fields, audit subdomains, and outline a rollout plan before adopting the long-lived policy.

### Exercise C — Migrating from Servlet to WebFlux

Preserve the HTTPS goal while replacing Servlet filters with `SecurityWebFilterChain` and Reactive forwarded-header handling. Write two tests: one testing the Reactive application response, and one testing a browser behind the proxy. Explain why testing `ServerHttpSecurity` alone does not verify real TLS, cookies, or redirects.

## 14. Key Takeaways

1. **HTTPS is the foundation; HSTS is browser-side policy memory.** HTTP redirects cannot protect first-hop plaintext connections, and HSTS takes effect only when delivered over valid HTTPS.
2. **Reverse proxies are a trust boundary.** Normalize scheme/host/port at the ingress, restrict direct backend access, and prevent clients from spoofing forwarded headers.
3. **Pick one owner for HSTS.** Spring Security can emit HSTS on secure requests, or Nginx/CDN can emit it at the edge including on error pages. Avoid unmanaged duplicate policies.
4. **End-to-end verification is mandatory.** `MockMvc`/`WebTestClient`, `curl`, and DevTools/Playwright provide complementary evidence; none replaces the others completely.
5. **Roll out HSTS against an inventoried scope.** Start with a short `max-age` in the lab, then expand once HTTPS, certificates, subdomains, and operations are solid.

### References

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring HSTS via `HttpSecurity`, default headers, and secure requests.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): HSTS with `ServerHttpSecurity` and `Duration`.
- [Spring Boot 3.5 — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): `server.forward-headers-strategy` and forwarded-header options.
- [Spring Boot — Embedded Web Servers (current docs)](https://docs.spring.io/spring-boot/how-to/webserver.html): forwarded-header options in newer releases; verify against your running version.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS caching, HTTPS requirement, `includeSubDomains`, `max-age=0`, and preload.
- [MDN — TLS configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/TLS): HTTPS setup and operational guidance.
- [Nginx — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header ... always`, inheritance rules, and edge headers.
- [Playwright — Response API](https://playwright.dev/docs/api/class-response): `headerValue`, `headerValues`, and verifying browser responses.
- [HSTS Preload](https://hstspreload.org/): preload eligibility criteria and submission workflow to review before rollout.
