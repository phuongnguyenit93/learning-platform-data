# Diagnosing Redirects with Wrong Scheme, Host, or Credential Forwarding in REST APIs

When calling a REST API, a client may receive a `301`, `302`, `303`, `307`, or `308` response with a `Location` header pointing to another URI. Problems arise when the target URI uses **`http` instead of `https`**, points to an **internal hostname or wrong domain**, triggers a **redirect loop**, or causes **authentication tokens/cookies to stop being sent as expected**. These symptoms often surface only after deploying a Java/Spring application behind an API gateway, reverse proxy, or load balancer.

This lesson belongs to the **Troubleshooting** chapter of module **INTEGRATION_API_REST**. It ties together **resources, URIs, HTTP methods and status codes, OpenAPI contracts, authentication, authorization, and error handling** into an investigation workflow usable with Spring Boot/Spring MVC or equivalent stacks.

## 1. Understanding Redirect Responses Properly

A redirect response typically contains a `3xx` status code and a `Location` header:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/v2/orders/42
Cache-Control: private, no-store
```

`Location` specifies the target URI, which may be **absolute** (`https://api.example.com/v2/orders/42`) or **relative** (`/v2/orders/42`). For relative URIs, the client resolves them against the original request URI. `Location` **does not imply** that the HTTP method, body, `Authorization` header, and cookies will all be resent unchanged.

| Code | Meaning | Effect when client follows |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently. | Some clients may change `POST` to `GET` when following. May be cached. |
| `302 Found` | Resource temporarily at another URI. | Some clients may change `POST` to `GET`. |
| `303 See Other` | Fetch the result at another URI; often used after state-changing calls. | Client issues `GET` or `HEAD` at the new URI regardless of original method, per HTTP rules. |
| `307 Temporary Redirect` | Temporary redirect preserving request semantics. | **Does not change the method** on auto-redirect; request body may be resent. |
| `308 Permanent Redirect` | Permanent redirect preserving request semantics. | **Does not change the method**; may be cached. |

For instance, after `POST /api/orders`, the service can return **`201 Created`** with `Location: /api/orders/42` describing the created resource **without asking the client to follow a redirect**. If a workflow wants the client to retrieve a result view via `GET`, it may use **`303 See Other`**. Never arbitrarily swap these codes for `307`/`308`, because `POST` will be preserved and re-sent to the new URI.

**Key takeaway:** `3xx` is part of the HTTP contract. The status code determines how methods are handled; the target URI determines scheme/host; and client/browser policies determine whether credentials travel on the follow-up request.

## 2. Why Scheme/Host Goes Wrong Behind a Reverse Proxy

In a typical architecture:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway (HTTPS)
    participant A as Spring service (internal HTTP)
    C->>P: GET https://api.example.com/api/orders/42
    P->>A: GET http://orders-service:8080/api/orders/42
    Note over A: Unaware of external scheme/host
    A-->>P: 302 Location: http://orders-service:8080/login
    P-->>C: 302 Location: http://orders-service:8080/login
    Note over C: Redirects with wrong scheme and leaks internal hostname
```

The client sees **`https://api.example.com`**, whereas the backend behind the proxy sees **`http://orders-service:8080`**. If Spring builds `Location` from the inbound request URL without handling forwarded headers properly, it emits an internal host or `http` scheme.

Common root causes:

- **TLS termination:** the gateway terminates HTTPS and forwards internal HTTP. The app sees `http` without external scheme metadata.
- **Wrong `Host` or forwarded host:** the proxy forwards the upstream hostname, rewrites wrongly, or omits valid `X-Forwarded-Host` / `Forwarded` headers.
- **Multiple proxy layers:** ingress, load balancer, and API gateway append or overwrite headers inconsistently; values can also be spoofed without a clear trust boundary.
- **Hardcoded domains:** `baseUrl`, callback URLs, login paths, or service discovery values mistakenly point to `localhost`, staging hosts, or internal hosts.
- **Two layers both enforcing HTTPS or canonical host:** proxy requires HTTPS while the app still thinks traffic is HTTP, causing a redirect loop.
- **Cached redirects:** `301`/`308` or intermediate caches keep serving stale `Location` headers after domain/config changes.

Relevant headers:

```http
Host: api.example.com
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
```

`Forwarded` is standardized by RFC 7239; `X-Forwarded-*` are widespread proxy conventions. Systems may use either depending on deployment standards. **Treat these headers as trustworthy only when sanitized and overwritten by trusted proxies**, never simply because a client sent them.

## 3. Symptoms and Isolation Guide

| Symptom | First cause to check | Evidence to look for |
| --- | --- | --- |
| HTTPS request gets `Location: http://...` | App unaware of external scheme or wrong base URL. | `Location` and `X-Forwarded-Proto` / `Forwarded` from gateway → service. |
| `Location` points to `localhost`, `orders-service`, pod name, or staging host | Internal host leaked into URI builder; bad Host/Forwarded/base URL. | Inbound URL at each hop, canonical host config, runtime properties. |
| Browser reports "too many redirects" | Two layers enforce conflicting HTTP↔HTTPS or canonical-host rules. | Repeating `Location` loop across a few URIs. |
| API returns `302 Location: /login` instead of JSON `401` | Web-session security entry point applied to API chain. | Security chain config, response `Content-Type`, final login page. |
| Initial request had Bearer token; post-redirect gets `401` | Client strips `Authorization` across different hosts/origins, or wrong token audience. | Post-redirect host, SDK redirect policy, token-free access logs. |
| Cookies disappear after redirect | `Domain` / `Path` / `Secure` / `SameSite` / credential policy mismatch. | `Set-Cookie`, post-redirect request cookies, DevTools Issues tab. |
| `curl` succeeds while browser fails CORS/mixed content | Redirect crosses origins, hits insecure HTTP, or lacks CORS headers. | Network tab, `Origin`, `OPTIONS` preflight, and response headers. |
| Following `301`/`302` turns `POST` into `GET` | Client auto-redirect behavior. | Actual HTTP method at each hop; inspect both first and last request. |

Never jump to "Spring bug" solely because Spring emitted the final response. Gateways, CDNs, WAFs, identity providers, and HTTP clients can also generate or alter redirects.

## 4. Step-by-Step Diagnostic Workflow

### Step 1 — Capture the Exact Initial Response

Reproduce against the failing public URI while **first disabling automatic redirect following** so you observe the exact `3xx` code and `Location`:

```bash
# Call GET; curl does not follow redirects unless --location is passed.
curl --silent --show-error --dump-header - --output /dev/null \
  "https://api.example.com/api/orders/42"

# Print full request/response details of the first hop.
curl --verbose "https://api.example.com/api/orders/42"
```

Record request method, URI, status, `Location`, `Cache-Control`, `Set-Cookie`, `WWW-Authenticate` if present, and trace ID. `curl -I` sends **`HEAD`**, so never substitute it for `GET` when analyzing GET-specific behavior. When inspecting verbose logs, **redact tokens, cookies, and personal data** before sharing.

### Step 2 — Observe the Entire Redirect Chain Under Control

```bash
# Use only on safe, non-mutating GET endpoints.
curl --verbose --location --max-redirs 5 \
  "https://api.example.com/api/orders/42"
```

For every hop, record `(status, method, scheme, host, path, Location)`. Watch for `https → http`, `api.example.com → internal-host`, `/api/... → /login`, or `A → B → A`.

For `POST`, `PATCH`, and `DELETE`, never auto-follow redirects against production data. `307`/`308` preserve the method and may resend the body to another URI; test in a staging/test environment with dummy data and verify idempotency where applicable.

### Step 3 — Compare Responses Across Each Layer

Compare public gateway responses with gateway and application access logs using the same correlation ID. If `3xx` originates at the gateway with no application log hit, inspect gateway routing/redirect rules. If the app emitted a wrong `Location`, inspect URI construction, forwarded headers, and base URL configs.

Compare **external Host**, **external scheme**, **post-proxy Host/URI**, **forwarded headers received by the service**, **emitted `3xx` status**, and **returned `Location`**. Across multiple proxies, verify append vs. overwrite behavior per hop—never assume the last header value is automatically valid.

### Step 4 — Verify Whether the Redirect Is Part of the API Contract

Inspect OpenAPI, route mappings, API gateway rules, and authentication configs. Redirecting a deprecated endpoint to a new URI needs an explicit reason and status code. Redirecting to an HTML login page may be right for a web UI while violating a JSON API contract expecting `401`/`403`. Also check whether clients actually support `3xx` as the API intends.

### Step 5 — Fix According to Root Cause

- **Wrong scheme/host from proxy:** fix `Host`/forwarded headers at the proxy, configure Spring forwarded-header handling, and enforce trust boundaries.
- **Hardcoded base URL:** inject environment-specific public base URLs or use relative `Location` for same-origin redirects.
- **HTTP ↔ HTTPS loop:** assign HTTPS redirection to one authoritative layer and ensure the backend sees the true public scheme.
- **Broken credential forwarding:** serve on the same origin when feasible; specify per-domain/client credential rules without leaking secrets to untrusted hosts.
- **Wrong redirect after `POST`:** pick `201 + Location`, `303`, or `307`/`308` matching the exact client action intended.

## 5. Configuring Spring Boot Behind a Gateway

In Spring Boot 3 / Spring MVC, one option is enabling forwarded header support at the framework layer:

```properties
# application.properties — use ONLY when the ingress proxy reliably
# strips/overwrites untrusted client-sent Forwarded/X-Forwarded-* headers.
server.forward-headers-strategy=framework
```

In this mode, Spring uses mechanisms such as `ForwardedHeaderFilter` to resolve external scheme, host, and port when constructing URIs and redirects. Some stacks/containers support native handling (`server.forward-headers-strategy=native`); choose according to infrastructure and how proxies emit headers. **Avoid having multiple layers independently infer scheme/host from conflicting sources.**

Example Nginx TLS-terminating proxy config (trimmed to illustrate key headers; production requires complete TLS, upstream, and routing configs):

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # ssl_certificate / ssl_certificate_key managed separately.

    location /api/ {
        proxy_pass http://orders_service;
        proxy_set_header Host              api.example.com;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  api.example.com;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header Forwarded         "";
    }
}
```

This example targets a fixed public host: the proxy sets `Host` and `X-Forwarded-Host` to the verified hostname and clears inbound `Forwarded` so Spring cannot prefer a stale value over `X-Forwarded-*`. Gateways should reject unsupported public hosts; multi-domain setups must validate hosts against an allowlist before forwarding. Production deployments must sanitize **all forwarded headers capable of influencing URIs or client IPs** at the trust boundary, handle multi-hop chains, and block direct untrusted client access to the backend service. **Never trust forwarded headers on direct Internet traffic**, or an attacker can send `X-Forwarded-Host: attacker.example` to make the app emit dangerous `Location` headers.

### Building New Resource URIs in Spring MVC

Controller example returning `201 Created` and `Location` derived from the external request URI:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    @PostMapping
    ResponseEntity<Void> createOrder() {
        // Simulated ID; real apps obtain IDs from service/persistence.
        long id = 42L;
        URI location = ServletUriComponentsBuilder
                .fromCurrentRequestUri()
                .path("/{id}")
                .buildAndExpand(id)
                .toUri();

        return ResponseEntity.created(location).build();
    }
}
```

When the reverse proxy reliably supplies external scheme and host, the expected response is:

```http
HTTP/1.1 201 Created
Location: https://api.example.com/api/orders/42
```

When redirecting strictly **within the same origin**, a relative `Location` avoids deriving hosts from untrusted inputs:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/api/legacy-orders/{id}")
ResponseEntity<Void> redirectOldOrder(@PathVariable long id) {
    // Example: only GET redirects to the new URI.
    return ResponseEntity.status(HttpStatus.PERMANENT_REDIRECT)
            .location(URI.create("/api/orders/" + id))
            .build();
}
```

These are two **independent snippets**; the second method must reside in an appropriately annotated controller in a real project. When redirecting to another host, validate the target host against an allowlist or trusted configuration rather than building `Location` from unchecked query parameters.

## 6. Avoiding Credential Leaks or Drops on Redirects

### `Authorization: Bearer ...`

`Authorization` is sensitive. When redirected from `https://api.example.com` to `https://other.example.com`, HTTP clients and SDKs normally **drop this header** to avoid leaking tokens to another host, yielding `401` at the new endpoint. Never assume "the gateway stripped the token" before checking target domains and the client's redirect policy.

Never fix this by enabling **unconditional credential forwarding across all redirects** (such as cURL's `--location-trusted` equivalent) or manually copying Bearer tokens across arbitrary hosts. If a workflow must call another service, prefer having the client call the known, controlled endpoint directly, or use an authorization/token flow scoped to the proper audience and origin.

Never place access tokens, session IDs, or secrets in `Location` query strings: URIs leak into browser history, access logs, and telemetry systems.

### Cookies, Sessions, and Browsers

Browsers select cookies by `Domain`, `Path`, `Secure`, `SameSite`, and request context. A host-only cookie for `api.example.com` is **not automatically sent** to `login.example.com`. `Secure` cookies travel only over secure connections per browser rules; redirecting to `http` breaks sessions and creates exposure risks.

In `fetch`, `credentials` mode controls whether browsers send cookies/credentials; cross-origin requests must also satisfy matching CORS policies. Never widen `Domain=.example.com` or set `SameSite=None` just to "fix" a `401` without verifying the login flow and security boundary.

### Redirect to Login Page vs. 401 Status?

A JSON API using Bearer tokens should report unauthenticated calls with **`401 Unauthorized`** (with an appropriate `WWW-Authenticate` challenge), or **`403 Forbidden`** when authenticated without permission. Redirecting users to a login page belongs to browser/web app flows and must be separated explicitly. If Spring Security returns `302 /login` for API requests, fix the security filter chain and authentication entry point rather than catching HTML responses on the client.

### Open Redirect and Header Injection

Code like this is dangerous:

```java
// DO NOT USE: target taken directly from user input.
return ResponseEntity.status(302)
        .location(URI.create(request.getParameter("next")))
        .build();
```

An attacker can pass `next=https://attacker.example/collect`, redirecting clients off the trusted domain. Allow only validated **internal relative paths**, or strictly validate scheme, host, and port against an allowlist when external redirects are mandatory; block CRLF/header injection, and never let client-supplied hosts dictate `Location`. Also check for cached `301`/`308` redirects before updating policies.

## 7. Regression Testing with MockMvc and HTTP Clients

### Testing `Location` Generation from Forwarded Headers

Example using JUnit 5 and Spring Test. This verifies public URI construction in the Spring MVC filter, **not gateway trust configuration**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class OrderControllerRedirectTest {

    @Test
    void locationUsesPublicHttpsHost() throws Exception {
        MockMvc mvc = MockMvcBuilders.standaloneSetup(new OrderController())
                .addFilters(new ForwardedHeaderFilter())
                .build();

        mvc.perform(post("/api/orders")
                        .header("X-Forwarded-Proto", "https")
                        .header("X-Forwarded-Host", "api.example.com")
                        .header("X-Forwarded-Port", "443"))
                .andExpect(status().isCreated())
                .andExpect(header().string(
                        HttpHeaders.LOCATION,
                        "https://api.example.com/api/orders/42"));
    }
}
```

Against a real gateway, add integration tests verifying that: (1) clients cannot spoof `Host`/`Forwarded` to force `Location` outside the allowlist, (2) every valid redirect uses HTTPS and the public host, (3) zero redirect loops exist, and (4) Bearer tokens are never forwarded to arbitrary hosts.

### Behavior-Based Test Matrix

| Case | Expectation |
| --- | --- |
| `GET` over public HTTPS with same-origin redirect | `Location` preserves public HTTPS/host; target is reachable. |
| `POST` creating a resource | Follows contract, e.g., `201` + valid `Location`; never creates duplicate orders from unintended redirects. |
| Legacy URL moving via `308` | Client preserves method; redirect URI is accurate and documented. |
| API call without token | Returns `401`/`WWW-Authenticate` for Bearer auth, not an off-contract HTML `302` login redirect. |
| `Location` points to untrusted host | Client does not auto-forward Bearer tokens/cookies; server blocks open redirects. |
| Spoofed `X-Forwarded-Host` from Internet | Proxy strips/overwrites it; attackers cannot control `Location`. |
| HTTP ↔ HTTPS or host A ↔ B | Zero redirect loops; bounded hop count per client policy. |
| Browser calling cross-origin API | Does not break on CORS preflight, mixed content, or unexpected credential rules. |

## 8. Practice Scenario with Solution

**Context:** Frontend calls `GET https://api.example.com/api/orders/42` and receives:

```http
HTTP/1.1 302 Found
Location: http://orders-service:8080/login
```

Meanwhile, ingress terminates TLS; the service runs HTTP on port 8080, and Spring Security uses a session-based login configuration.

**Analysis:** There are at least **two independent bugs**: (1) the redirect URI picked up the internal scheme/host or a misconfigured base URL; (2) the API is redirecting to a login page instead of returning `401` per the API client's contract. If a browser follows the redirect, it hits mixed-content blocks or an unreachable internal hostname, and credentials may be dropped.

**Remediation:** Identify the layer emitting `302`, fix the API's authentication entry point to match its auth contract, configure the proxy to normalize forwarded headers, and configure Spring to honor them **only from trusted upstreams**. Re-test with and without tokens via the public URL, checking `Location` (if any redirect remains), HTTP status, CORS, and correlated logs by trace ID. Ensure integration tests block host spoofing and redirect loops.

## 9. Quick Investigation Checklist

- [ ] Recorded request method, public URI, `3xx` code, and `Location` at **every hop**.
- [ ] Checked whether `301`/`302`/`303` alters the method and `307`/`308` preserves the body as designed.
- [ ] Compared external HTTPS/Host against internal requests and `Forwarded`/`X-Forwarded-*`.
- [ ] Identified which component emitted the redirect: CDN, gateway, Spring MVC, or security/OIDC.
- [ ] Verified base URLs, canonical hosts, TLS termination, proxy rewrites, `301`/`308` caches, and redirect loops.
- [ ] Checked post-redirect origin along with `Authorization`, cookies, `SameSite`, and CORS rules.
- [ ] Verified forwarded-header trust boundaries so clients cannot spoof target hosts.
- [ ] Updated OpenAPI, `3xx` responses, auth configs, and integration tests if the contract changed.
- [ ] Re-verified under the public domain and HTTPS with both real clients and Spring tests.

## References

- [RFC 9110 — HTTP Semantics: Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4).
- [RFC 9110 — HTTP Semantics: Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2).
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239).
- [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).
