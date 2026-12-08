# Strict-Transport-Security (HSTS): Forcing Browsers to Use HTTPS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain HSTS and how browsers remember an HTTPS-only connection policy for a hostname.
2. Configure the `Strict-Transport-Security` header with an appropriate `max-age`.
3. Evaluate the impact of `includeSubDomains` and prerequisites before enabling it on a parent domain.
4. Distinguish HSTS from HTTP-to-HTTPS redirects, CSP `upgrade-insecure-requests`, and the `Secure` cookie attribute.
5. Understand the limitation of HSTS on the first visit and the role of HSTS preloading.
6. Deploy HSTS behind TLS termination on Nginx, Node.js/Express, and Spring Security.
7. Verify headers, HTTP upgrade behavior, and rollback scenarios using browser DevTools.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms, while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. HSTS is a security header that instructs browsers to remember that a hostname must only be accessed via HTTPS, reducing the risk of SSL stripping and unintended HTTP connections.

## 1. What problem does HSTS solve?

A website may support both HTTP and HTTPS. If a user types an address without a scheme or clicks an HTTP link, the browser might start with an unencrypted request:

```text
User
   |
   | http://shop.example.test
   v
Browser ---- HTTP request ----> Server
   |
   +---- observable or modifiable in transit
```

An on-path attacker can attempt to keep the connection on HTTP, strip the redirect to HTTPS, or tamper with content before the browser switches to a secure connection. This downgrade technique is commonly known as SSL stripping.

HSTS (HTTP Strict Transport Security) allows the server to send a policy:

```http
Strict-Transport-Security: max-age=31536000
```

After receiving a valid header over an authenticated HTTPS connection, the browser stores the policy per hostname. While the policy remains valid, the browser automatically converts HTTP URLs for that hostname to HTTPS before sending any network request.

```text
User enters http://shop.example.test
                 |
                 v
       Browser checks HSTS state
                 |
                 v
         Upgrades to HTTPS
                 |
                 v
     TLS connection to server
```

HSTS prevents the browser from initiating insecure HTTP connections to a known hostname. It is not a server-returned redirect; the upgrade is performed by the browser prior to sending an HTTP request.

## 2. Strict-Transport-Security syntax

Basic header:

```http
Strict-Transport-Security: max-age=31536000
```

Main directives:

| Directive | Meaning | Notes |
| --- | --- | --- |
| `max-age` | Number of seconds the browser remembers the policy for the hostname | Value `0` clears the stored policy for that hostname |
| `includeSubDomains` | Applies this hostname's policy to all subdomains | Enable only when all accessible subdomains are ready for HTTPS |
| `preload` | Signal used by certain preload programs | Not a core RFC 6797 directive; must meet preload program criteria |

### max-age

`max-age` is measured in seconds, not days or months:

```http
# 1 day
Strict-Transport-Security: max-age=86400

# 1 year commonly used in stable HSTS deployments
Strict-Transport-Security: max-age=31536000

# Clear stored dynamic policy for this hostname
Strict-Transport-Security: max-age=0
```

One year of 365 days:

```text
365 × 24 × 60 × 60 = 31,536,000 seconds
```

When the browser receives a new HSTS header from the same hostname over HTTPS, the new `max-age` replaces the previously stored expiration. If no new header is received, the stored policy stays active until it expires.

### includeSubDomains

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

If sent from `example.test`, the browser applies the HSTS policy to:

```text
example.test
www.example.test
api.example.test
admin.example.test
legacy.example.test
```

This is a broad-impact decision. Before enabling `includeSubDomains`, verify every active subdomain, including legacy systems, webmail services, support pages, admin environments, staging, and third-party-operated hosts.

`includeSubDomains` does not mean every subdomain receives its own independent policy. The browser applies the parent domain's policy to matching child hostnames while the parent policy remains active.

### preload

Common example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

The `preload` token does not automatically add a domain to browser preload lists. It merely signals intent and is one of the requirements a preload program may check. The domain owner must submit a registration, satisfy current eligibility criteria, and wait for the list to ship in browser releases.

Do not enable `preload` just to pass a header scanner check. Adding a domain to a preload list forces every user of browsers containing that list onto HTTPS from their very first visit.

## 3. How do browsers process HSTS?

Simplified flow:

1. Browser visits `https://shop.example.test`.
2. TLS handshake succeeds and the certificate is accepted by the browser.
3. Server returns `Strict-Transport-Security`.
4. Browser records the policy by hostname and `max-age` duration.
5. Next time the user visits `http://shop.example.test`, the browser upgrades the URL to HTTPS before sending the request.
6. If HTTPS has a certificate error, the browser shows a security error and prevents typical user bypasses for HSTS hosts.

### HSTS is only learned over a secure connection

Browsers accept an HSTS header only when received over a secure HTTPS connection with a validated certificate. Headers sent over HTTP are not used to create or alter HSTS state.

This prevents an on-path HTTP attacker from injecting a forged header to delete or alter a website's HSTS policy.

For example, the following header on an HTTP response does not create a policy:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
```

Configure the header on HTTPS responses after TLS is properly established.

### HSTS applies by hostname, not by port

The policy is bound to the hostname, not a single specific port. When the browser upgrades an HTTP URL:

- If the URL uses port 80, the browser replaces it with the default HTTPS port 443.
- If the URL specifies a port other than 80, that port is preserved when switching the scheme; the service on that port must support TLS.

Examples:

| Original URL | URL after HSTS upgrade |
| --- | --- |
| `http://shop.example.test` | `https://shop.example.test` |
| `http://shop.example.test:80/cart` | `https://shop.example.test:443/cart` |
| `http://shop.example.test:8080/health` | `https://shop.example.test:8080/health` |

Therefore, do not assume HSTS rewrites custom HTTP ports to 443. Inventory actual endpoints and ports before enabling the policy.

### HSTS is not a 301/308 redirect

When HSTS applies, the browser upgrades the URL internally before sending an HTTP request. The server never receives an HTTP request to redirect.

In Chrome DevTools, you may see an internal entry like `307 Internal Redirect` or an HSTS-related note. This is browser-executed behavior, not a 307 response from the server.

## 4. What HSTS protects and what it does not

HSTS helps:

- Prevent browsers from initiating HTTP requests to hostnames with an active HSTS policy.
- Reduce SSL stripping risk on subsequent visits after the policy is cached.
- Force browsers to stay on HTTPS after visiting a known hostname.
- Make certificate errors hard-blocking for HSTS hostnames, reducing the chance users click through warnings.

HSTS does not:

- Protect the very first visit if the browser lacks a cached policy and the domain is not preloaded.
- Fix expired certificates, hostname mismatches, or weak TLS configurations.
- Replace HTTP-to-HTTPS redirects for clients that do not enforce HSTS.
- Block XSS, CSRF, SQL injection, or authorization flaws.
- Automatically protect subdomains without `includeSubDomains` or their own policy.
- Force non-browser HTTP clients like `curl`, mobile apps, or server libraries to enforce HSTS like a browser.
- Encrypt application-layer data or replace access control checks.

## 5. HSTS and the first visit

Dynamic HSTS only takes effect after the browser has received and stored the policy over HTTPS. If a user's first visit uses HTTP and the browser has no HSTS state, that initial HTTP request can still happen.

```text
First visit, no policy yet:

Browser ---- HTTP ----> Attacker can intercept
   |
   +---- if redirected properly ----> HTTPS
```

There are two ways to reduce this risk:

1. Distribute HTTPS URLs in emails, links, sitemaps, canonical URLs, and product documentation; redirect HTTP to HTTPS for clients without HSTS.
2. Submit to HSTS preload if the domain meets requirements and the owner accepts the long-term commitment.

### HSTS preload

Browsers can bundle a built-in list of preloaded hostnames. For domains on the list, the browser knows to use HTTPS even if the user has never visited the domain before.

Common requirements of preload programs include:

- The website serves valid HTTPS.
- HTTP redirects to HTTPS.
- HSTS has a minimum `max-age` meeting current program requirements.
- `includeSubDomains` is present.
- The `preload` token is present in the header if required by the program.
- All required subdomains work over HTTPS.

Criteria can evolve. Before submitting, read the preload program's current requirements and verify all hostnames in scope.

### Preload risks

Preloading is a long-term operational decision:

- A legacy HTTP subdomain may become unreachable in browsers with the preload list.
- Partner services hosted on a subdomain might not yet support TLS.
- Removing a domain from the preload list is not instantaneous; it requires a removal workflow and waiting for new browser releases.
- `max-age=0` does not remove entries baked into the browser's preload list.

Only enroll when the operations team controls the domain and subdomains for the long term.

## 6. Safe deployment: phased rollout

Never enable a long `max-age` and `includeSubDomains` on a parent domain before completing an inventory.

### Phase 1 — HTTPS inventory

List:

- The apex domain and all active subdomains.
- Public service ports.
- CDNs, load balancers, and reverse proxies terminating TLS.
- HTTP-to-HTTPS redirects.
- Certificate chains, hostnames, expiration dates, and renewal pipelines.
- Legacy apps, admin portals, support pages, and third-party-managed services.

Check infrequently accessed hostnames as well; an old subdomain used only by a single internal workflow will still be covered by `includeSubDomains`.

### Phase 2 — Enable short-lived HSTS on a single hostname

Once HTTPS is stable, start with a short `max-age`:

```http
Strict-Transport-Security: max-age=300
```

Five minutes is enough to verify behavior in a test environment. Gradually increase the duration once redirects, TLS, and user flows are verified.

### Phase 3 — Increase max-age

Rollout example:

```http
# Short trial
Strict-Transport-Security: max-age=300

# Stabilization phase
Strict-Transport-Security: max-age=86400

# Production once verified
Strict-Transport-Security: max-age=31536000
```

These milestones are operational examples, not a mandatory schedule. Choose durations based on rollback needs and infrastructure confidence.

### Phase 4 — Consider includeSubDomains

Add only after every subdomain has HTTPS and has been tested:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

If a subdomain cannot support HTTPS, address the architecture or domain scoping before enabling the directive on the parent domain.

### Phase 5 — Consider preload

Proceed only after:

1. The domain and all subdomains in scope are HTTPS-ready.
2. HTTP redirects are stable.
3. The certificate lifecycle can be maintained long term.
4. The domain owner accepts the long-term commitment.
5. Current preload submission criteria have been verified.

## 7. Rollback and removing HSTS

If you need to stop a dynamic HSTS policy for a hostname, the server can return over HTTPS:

```http
Strict-Transport-Security: max-age=0
```

A browser receiving this header over HTTPS deletes the stored dynamic policy for that hostname.

Notes:

- Sending `max-age=0` over HTTP does not clear HSTS state.
- Clearing the policy on a parent domain does not necessarily clear a separate policy set by a subdomain itself.
- If the parent previously enabled `includeSubDomains`, the browser may still have the parent policy cached; inspect the exact hostname and state in the browser.
- `max-age=0` does not remove a domain from the preload list bundled with the browser.
- Users may be using different browsers or profiles than the one used for testing.

When rolling back `includeSubDomains`, a safer approach is typically reducing `max-age` or removing `includeSubDomains` on the parent domain over HTTPS, while handling any subdomain-specific HSTS policies and verifying per-hostname state.

## 8. Distinguishing HSTS from other mechanisms

| Mechanism | Where it operates | Role |
| --- | --- | --- |
| HSTS | Browser stores policy per hostname | Automatically upgrades HTTP to HTTPS for known hostnames |
| HTTP-to-HTTPS redirect | Web server/proxy | Redirects clients sending HTTP requests to HTTPS URLs |
| CSP `upgrade-insecure-requests` | Browser processing document resources | Upgrades insecure resource URLs within the document scope |
| Cookie `Secure` | Browser cookie manager | Sends cookies only over secure channels per cookie rules |
| TLS certificate | TLS endpoint/browser | Authenticates server identity and protects transport |
| CSP `frame-ancestors` | Browser ancestor check | Restricts websites permitted to embed the page |

### HSTS and redirects

Redirects remain necessary because:

- Non-browser clients may not implement HSTS.
- First-time browsers without HSTS state still need to be redirected to HTTPS.
- Legacy HTTP links still need to redirect for users and search engines.

HSTS lets policy-aware browsers skip sending the HTTP request. Redirects guide all other clients to the HTTPS endpoint.

### HSTS and CSP upgrade-insecure-requests

`upgrade-insecure-requests` upgrades insecure resource URLs inside a document, such as images or scripts referenced over HTTP. HSTS is a per-hostname policy remembered by the browser and applied to visits to that hostname.

The two mechanisms can work together, but neither replaces the other.

### HSTS and Secure cookies

The `Secure` attribute only governs sending a cookie over secure channels. It does not automatically upgrade HTTP navigations. HSTS ensures the browser uses HTTPS for known hostnames; session cookies should still carry `Secure`, `HttpOnly`, and appropriate `SameSite`.

### HSTS and TLS certificates

HSTS does not make a certificate valid. The server must still use a valid, unexpired certificate matching the hostname with a trusted chain and proper TLS configuration. Once HSTS is active, certificate errors block access rather than letting users easily bypass them.

## 9. Deploying on Nginx

Emit HSTS from the HTTPS `server` block:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/ssl/certs/shop.example.test.pem;
    ssl_certificate_key /etc/ssl/private/shop.example.test.key;

    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://application;
    }
}
```

The HTTP server block only redirects:

```nginx
server {
    listen 80;
    server_name shop.example.test;

    return 301 https://shop.example.test$request_uri;
}
```

Add `includeSubDomains` only after auditing all subdomains:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

Notes:

- Do not emit HSTS on the HTTP `server` block.
- `always` ensures the header appears on HTTPS error responses and redirects where appropriate.
- Check `add_header` inheritance when `location` blocks declare their own headers.
- Avoid having both the CDN and origin emit conflicting HSTS headers.
- If TLS terminates at a load balancer, decide which layer owns the header and trust only properly configured proxies.

## 10. Deploying on Node.js / Express

You can use Helmet to manage HSTS:

```js
import express from "express";
import helmet from "helmet";

const app = express();

app.use(
  helmet.hsts({
    maxAge: 31536000,
    includeSubDomains: false,
    preload: false
  })
);
```

This example starts with `includeSubDomains` and `preload` disabled. Change those options only after inventorying and testing.

If TLS terminates at a reverse proxy, the application must accurately recognize that the original request was HTTPS. Configure `trust proxy` only for genuinely trusted proxy hops/addresses; do not blindly trust forwarded headers from arbitrary Internet clients.

```js
// Use only when the app truly sits behind exactly one trusted proxy.
app.set("trust proxy", 1);
```

Helmet may check the request's secure state before emitting HSTS. Verify the actual response in the browser behind the reverse proxy; never assume the header is sent just because middleware is installed.

## 11. Deploying on Spring Security

Spring Security supports configuring `Strict-Transport-Security` via security headers:

```java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .maxAgeInSeconds(31536000)
        .includeSubDomains(false)
    )
);
```

After auditing all subdomains and confirming HTTPS support:

```java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .maxAgeInSeconds(31536000)
        .includeSubDomains(true)
    )
);
```

Exact configuration APIs may vary by Spring Security version. Check your project's version and verify the header on live HTTPS responses.

Spring Security typically emits HSTS only on requests deemed secure. If TLS termination happens at a proxy, configure forwarded headers and trust boundaries properly so the app recognizes the HTTPS scheme from the trusted proxy. Never trust `X-Forwarded-Proto` from clients that can connect directly.

## 12. Testing HSTS with Chrome DevTools

Test on a staging domain you control with a valid HTTPS certificate. Do not test long `max-age` values or `includeSubDomains` on an uninventoried production domain.

### Step 1 — Verify the HTTPS response header

1. Open `https://shop.example.test`.
2. DevTools → Network.
3. Select the main document.
4. Check Response Headers.
5. Confirm there is exactly one `Strict-Transport-Security` policy with the expected `max-age`.

An HSTS header sent over HTTP is not used by browsers to establish policy.

### Step 2 — Verify HTTP upgrade

1. After the browser has received the HSTS header over HTTPS, open a new tab.
2. Enter `http://shop.example.test`.
3. Observe the address bar switching to HTTPS.
4. In Network, look for indicators of browser internal redirect / HSTS upgrade.
5. Confirm the server did not receive an HTTP request for this visit.

To re-test from a clean state without HSTS, use a dedicated test profile or clear HSTS state using the browser's appropriate tool. Do not clear state for active production domains without understanding the impact.

### Step 3 — Verify includeSubDomains

In staging, set up an HTTPS subdomain like `app.staging.example.test` and another test subdomain. Once the browser has learned the parent policy with `includeSubDomains`, try opening HTTP to the subdomain. Confirm the browser upgrades automatically.

Do not use an HTTP-only production subdomain for this test.

### Step 4 — Verify max-age=0

On the test hostname's HTTPS response, return:

```http
Strict-Transport-Security: max-age=0
```

Reopen the hostname over HTTP and confirm the browser no longer enforces the dynamic policy after receiving the clearing header. If the domain is on a preload list, `max-age=0` does not remove the preloaded entry.

### Step 5 — Verify certificate failure handling

Use a lab hostname with an invalid certificate in an isolated environment. When the browser holds HSTS state, confirm that certificate errors do not offer a normal click-through option. Never intentionally break certificates on a production website.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Header on HTTPS | Valid certificate, positive `max-age` | Browser caches HSTS |
| Header on HTTP | Unencrypted response | Browser ignores HSTS header |
| HTTP after learning HSTS | Hostname has active policy | Browser upgrades to HTTPS before request |
| `includeSubDomains` | Parent policy active | Subdomain upgrades to HTTPS |
| `max-age=0` over HTTPS | Hostname has dynamic policy | Browser clears hostname's dynamic policy |
| Invalid certificate | Hostname has HSTS | Browser blocks on certificate error |
| Non-default HTTP port | URL uses port other than 80 | Scheme changes to HTTPS, port preserved |
| Domain in preload list | Browser includes preload list | HTTPS enforced from first visit |

## 13. Troubleshooting and common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending HSTS over HTTP | Browser ignores the header | Emit header from valid HTTPS responses |
| Enabling `includeSubDomains` too early | Legacy HTTP subdomains become unreachable | Inventory and deploy HTTPS on all subdomains |
| Using a long `max-age` from the start | Rollback is painful if TLS breaks | Increase `max-age` in stages |
| Thinking HSTS replaces redirects | Clients without HSTS can still hit HTTP | Keep HTTP-to-HTTPS redirects |
| Thinking HSTS protects the first visit | SSL stripping remains possible before policy is learned | Use HTTPS links and consider preload |
| Enrolling in preload before ready | Domain/subdomains forced onto HTTPS long term | Evaluate preload criteria and rollback before submitting |
| Thinking `max-age=0` removes preload | Browser still keeps built-in preload entry | Follow the preload program's removal process |
| Thinking `Secure` cookies replace HSTS | HTTP navigations can still occur | Combine `Secure` cookies with HSTS and redirects |
| Failing to check custom ports | HTTPS upgrade may hit a non-TLS port | Inventory ports and endpoints before enabling |
| Trusting forwarded headers from any client | Wrong scheme detection or misconfigured HSTS | Trust only configured proxies |
| Emitting multiple HSTS headers | Unpredictable behavior and hard debugging | Designate one layer to emit the header |

### Browser still sends HTTP even with HSTS configured?

Check:

1. Did the browser receive the header over HTTPS with a valid certificate?
2. Does the header apply to the exact hostname the user is visiting?
3. Is `max-age` greater than 0?
4. Has the policy expired or been cleared by a `max-age=0` response?
5. Is the user in a different browser profile?
6. Does the URL use a custom port and is the HTTPS endpoint working on that port?
7. Is the domain on the tested browser's preload list?

### Website breaks after enabling includeSubDomains?

Identify which subdomain lacks HTTPS or has an invalid certificate. If rollback is needed, send `max-age=0` or remove `includeSubDomains` from the parent domain's HTTPS responses, then check subdomain-specific policies. Users may remain affected until their browsers receive the updated policy.

## 14. Review questions

**Question 1.** Why do browsers reject HSTS headers sent over HTTP?

**Answer:** HTTP connections can be tampered with by an attacker. If browsers trusted HTTP headers, an attacker could clear or alter the HSTS policy. HSTS is only learned from authenticated HTTPS responses.

**Question 2.** Does HSTS automatically protect the very first visit?

**Answer:** No, unless the hostname is already on the preload list or the browser cached the policy from an earlier visit. Use HTTPS URLs and redirects; consider preloading after evaluation.

**Question 3.** Does `includeSubDomains` on `example.test` affect `app.example.test`?

**Answer:** Yes. The browser applies the parent domain's policy to subdomains within scope while the policy remains valid.

**Question 4.** Does sending `max-age=0` over HTTPS remove a domain from the preload list?

**Answer:** No. It clears the dynamic policy learned by the browser; preload entries require a separate removal process and waiting for browser updates.

**Question 5.** Does HSTS replace HTTP-to-HTTPS redirects?

**Answer:** No. Clients that have not yet learned HSTS and non-browser HTTP clients still rely on redirects.

**Question 6.** If an HTTP URL uses port 8080, does HSTS always switch it to port 443?

**Answer:** No. Port 80 is replaced with 443; ports other than 80 are typically preserved when the browser switches the scheme to HTTPS. The service on that port must support TLS.

## 15. Summary

**Strict-Transport-Security (HSTS)** enables browsers to remember that a hostname should only be accessed over HTTPS. The header is effective only when received over a valid HTTPS connection; `max-age` defines the caching duration, while `includeSubDomains` extends the policy to all subdomains.

Roll out starting from controlled hostnames with a short `max-age`, verify TLS/redirects/ports, and gradually increase the duration. Enable `includeSubDomains` only when every subdomain is ready; consider `preload` only when operations accepts the long-term commitment and meets current criteria. HSTS complements redirects, `Secure` cookies, and CSP; it does not replace valid TLS certificates or protections against XSS, CSRF, and broken authorization.

## References

1. [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797): HSTS specification, `max-age`, `includeSubDomains`, and browser behavior.
2. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): Header syntax and deployment.
3. [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): Rollout, preloading, and operational risks.
4. [Chromium — HSTS](https://www.chromium.org/hsts/): How Chromium manages HSTS and preloading.
5. [HSTS Preload](https://hstspreload.org/): Requirements and process for submitting/removing domains from the preload list.
