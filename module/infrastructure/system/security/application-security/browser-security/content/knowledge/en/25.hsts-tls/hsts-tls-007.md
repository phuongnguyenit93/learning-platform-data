# Downgrade Attacks

> **Chapter:** HSTS and TLS  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

A **downgrade attack** is an attack that forces a connection or communication session to use a weaker level of protection than what the client and server are capable of supporting. In web applications, two scenarios must be distinguished: an attacker interferes with the transition from HTTP to HTTPS so the user remains on an unencrypted connection (*SSL stripping/HTTPS downgrade*), or interferes with TLS negotiation so the client and server drop down to a weaker protocol version or cipher suite (*TLS protocol/cipher downgrade*).

An HTTP-to-HTTPS redirect is necessary but insufficient to protect the first visit. If the browser starts with `http://`, an on-path network attacker can intercept the request before the server sends a redirect. **HTTP Strict Transport Security (HSTS)** lets the browser remember that a host must be accessed only over HTTPS and automatically upgrades HTTP navigations before sending a network request. To protect the very first visit, a domain can be added to the browser HSTS preload list after meeting eligibility criteria and accepting the operational consequences.

HSTS protects the HTTP/HTTPS path on the browser side; TLS configuration protects the handshake and connection encryption. These two layers complement each other and do not replace valid certificates, certificate verification, modern TLS configuration, secure cookies, or content controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish SSL stripping from TLS protocol/cipher downgrades.
2. Explain why HTTP redirects do not protect the initial visit over HTTP.
3. Describe HSTS and how the browser upgrades requests to HTTPS automatically.
4. Configure `Strict-Transport-Security` with `max-age`, `includeSubDomains`, and `preload`.
5. Understand first-visit limitations and the role of HSTS preload.
6. Explain how TLS downgrades occur and modern anti-downgrade mechanisms.
7. Combine HSTS with TLS version/cipher policies, redirects, cookies, and mixed-content controls.
8. Deploy HSTS safely through reverse proxies/CDNs and verify actual responses.
9. Test HSTS behavior in a test-domain environment.

## 2. What Is a Downgrade Attack?

In a secure connection, client and server agree on an appropriate protocol, cryptographic algorithms, and security properties. A downgrade attack attempts to make one side accept a weaker choice, typically by tampering with negotiation messages or causing the client to initiate using an insecure protocol.

An attacker's goals may include:

- Making the user visit the unencrypted HTTP version of a website.
- Observing or modifying request/response contents while the connection is unprotected.
- Exposing cookies or application data sent over HTTP if cookies lack `Secure`.
- Exploiting legacy TLS, weak ciphers, or unsafe fallback behavior.
- Weakening server authentication if users bypass certificate warnings or clients are misconfigured.

A downgrade does not necessarily mean an attacker can break a modern TLS session. In many cases, the attacker merely needs to prevent the browser from using HTTPS from the start or exploit legacy configurations that still allow weak protocols.

## 3. SSL Stripping: Downgrading from HTTPS to HTTP

A website often supports both HTTP and HTTPS. When a user types a domain or clicks an `http://example.com` link, the browser sends an HTTP request first. The server might return:

```http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/
```

If an attacker controls the network path before the redirect reaches the browser, they can intercept the HTTP request and prevent the browser from receiving the redirect. One SSL stripping variant keeps the browser communicating over HTTP with the attacker while the attacker communicates over HTTPS with the real server. The browser displays an HTTP page, leaving the user without end-to-end encryption to the website.

Flow diagram:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Attacker on network
    participant S as Website
    B->>A: HTTP request to example.com
    A->>S: HTTPS request to real website
    S-->>A: HTTPS response
    A-->>B: Content over HTTP
    Note over B,A: Browser has no direct TLS with the website
```

The attacker can read or modify traffic exchanged between the browser and themselves. TLS on the attacker → server segment does not protect the browser → attacker segment. This is why a website relying solely on HTTP-to-HTTPS redirects still leaves a first-visit gap.

## 4. Why Are Redirects Not Enough?

A redirect applies only after the browser sends a request to the initial URL. If the initial URL is HTTP, that first request has already crossed an unencrypted network.

A redirect such as:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/login
```

helps the browser switch to HTTPS once it receives the genuine response. However, it cannot protect the preceding HTTP request from an attacker capable of intercepting or replacing the response.

Sources of initial HTTP visits include:

- Users typing a domain without a scheme.
- Links in emails, messages, or other websites written as `http://`.
- Old bookmarks.
- Redirects from another domain.
- Application resources or scripts generating HTTP URLs.
- A subdomain not consistently configured for HTTPS.

HSTS closes this gap once the browser knows the host's policy: the browser rewrites HTTP URLs to HTTPS before sending a network request. HSTS preload extends protection so the browser knows the policy even before the first visit.

## 5. How Does HSTS Work?

HSTS is a policy sent by the website via an HTTP response header:

```http
Strict-Transport-Security: max-age=31536000
```

The browser accepts and stores an HSTS policy only when the header is received over a valid HTTPS connection. HSTS headers received over HTTP are not used to create a policy, because an attacker on an HTTP path could inject or modify the header.

Once the browser has stored a policy for the host, a navigation to `http://host` is upgraded internally to HTTPS before any HTTP request hits the network. The user no longer relies on receiving an HTTP redirect from the server.

Example:

```text
User enters: http://app.example.com/account
                 |
                 v
Browser looks up cached HSTS policy
                 |
                 v
Browser rewrites to: https://app.example.com/account
                 |
                 v
TLS handshake and HTTPS request
```

If the TLS certificate is invalid, the browser shows a security error, and HSTS prevents users from easily bypassing the warning in the usual way. This stops an attacker from using an invalid certificate to impersonate the website while the user clicks through.

## 6. Components of the HSTS Header

The header has primary directives:

| Directive | Meaning | Notes |
| --- | --- | --- |
| `max-age` | Duration in seconds for which the browser caches the policy | Required; `0` requests deletion of stored policy for the host when received over HTTPS |
| `includeSubDomains` | Applies the host's policy to its subdomains | Enable only when every subdomain that needs access supports HTTPS |
| `preload` | Signal expressing intent to join the preload list | Add only when the domain meets preload program criteria; the directive alone does not insert the domain into browser lists |

Long-term policy example:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains
```

Example including the preload signal:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Two years (`63072000` seconds) is a common value in preload requirements, yet long durations and `includeSubDomains` should not be enabled before verifying the entire infrastructure. Start with a shorter duration in testing or rollout phases if uncertain.

## 7. `max-age`: How Long the Browser Remembers the Policy

`max-age` is the number of seconds the browser continues enforcing HSTS after receiving the header over HTTPS. Example:

```http
Strict-Transport-Security: max-age=86400
```

The browser remembers the policy for one day. When the host sends another header with a new `max-age` over HTTPS, the duration updates to the new value.

Common rollout durations:

| Stage | Example `max-age` | Goal |
| --- | ---: | --- |
| Initial check | `300` or `3600` | Verify redirects, certificates, and subdomains over a short window |
| Extended trial | `86400` | Observe one day of real-world operation |
| Steady-state operation | `31536000` | Cache policy for one year |
| Common preload requirement | `63072000` | Two years, alongside related preload requirements |

These are rollout suggestions, not universal mandates. When `max-age` is large, if a subdomain was overlooked or a certificate expires, users can be blocked from access until the policy expires or is updated over HTTPS.

Set `max-age=0` in an HTTPS response to instruct the browser to delete the stored HSTS policy for the current host. You cannot rely on an HTTP response to clear the policy because browsers reject HSTS headers from insecure connections. Clearing a parent host's policy also does not necessarily clear independent policies cached by subdomains.

## 8. `includeSubDomains`: Scope of Impact

When a response from `example.com` sends:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

the browser applies that policy to `example.com` and its subdomains. For example:

- `www.example.com`
- `api.example.com`
- `legacy.example.com`
- `tenant.example.com`

This can break subdomains that do not yet support HTTPS, are internal HTTP-only, use invalid certificates, or are operated by another team.

Before enabling `includeSubDomains`, inventory:

- All active DNS records and subdomains.
- Subdomains controlled by partners, tenants, or users.
- Legacy services, staging sites, test environments, and device endpoints.
- Certificates, renewals, redirects, and TLS configurations for each host.
- Non-website services sharing the same domain namespace.

If you do not yet control all subdomains, deploy HSTS individually per host or defer `includeSubDomains`. Do not enable it solely because the main domain has HTTPS.

## 9. HSTS Preload and First-Visit Protection

Dynamic HSTS takes effect only after the browser receives a policy over HTTPS. **HSTS preload** resolves the first-visit gap by placing the domain into an HSTS list distributed with browsers. Browsers know beforehand that the domain must use HTTPS, even if the user has never visited it.

To qualify for a preload program, domains typically must satisfy strict criteria, such as:

- Having a valid HTTPS certificate and serving HTTPS on relevant hosts.
- Redirecting HTTP to HTTPS.
- HSTS with a sufficiently long `max-age` per current program requirements.
- Including `includeSubDomains`.
- Including the `preload` directive in the header.
- Ensuring required subdomains meet program criteria.

Exact criteria can vary across preload programs and browsers. Adding `preload` to the header **does not automatically** update the list in all browsers. The domain must be submitted, checked, and accepted through the preload list process; the list is then bundled into browser releases.

Preloading enhances first-visit protection but makes withdrawing from the list slow and complex. Browsers must ship new releases to update the list; users may still run older browsers or un-updated environments. Treat preloading as a long-term operational commitment, not a checkbox.

## 10. Limitations of HSTS

HSTS is very useful, yet it does not solve everything:

- Does not protect the first visit if the domain is not preloaded and the browser has not learned the policy.
- Does not protect against lookalike/spoofed domains such as `examp1e.com`.
- Does not fix invalid certificates or protect against every CA incident; it enforces stricter browser TLS verification.
- Does not stop XSS from executing within an HTTPS origin.
- Does not replace CSP, CSRF tokens, `Secure`/`HttpOnly`/`SameSite` cookies, or authorization.
- Does not automatically protect non-browser client applications unless those clients implement HSTS.
- Does not protect a subdomain outside policy scope unless the parent policy has `includeSubDomains` or the subdomain emits its own policy.
- Does not protect resources loaded from another domain lacking its own HSTS policy.

HSTS protects how the browser connects to the host over HTTPS. Applications still need to manage TLS certificates, server configurations, sessions, and data at other layers.

## 11. TLS Protocol Downgrade

The TLS handshake is where client and server negotiate the TLS version, cipher suite, and connection parameters. If the server still allows legacy versions or the client uses a weak fallback mechanism, a network attacker may try to force the connection to use a lower level of protection.

Historical risks include:

- SSL 2.0/3.0 and legacy TLS versions with known weaknesses.
- Weak cipher suites or deprecated algorithms.
- Clients automatically retrying with a lower version after a handshake failure without proper anti-downgrade protections.
- Legacy middleboxes or proxies interfering with the handshake and stripping required extensions.

Modern TLS includes anti-downgrade mechanisms in the handshake. TLS 1.3 also embeds a downgrade sentinel inside `ServerHello.random` when a server selects TLS 1.2 or lower under certain conditions, allowing modern clients to detect certain forced version-downgrade attempts. `TLS_FALLBACK_SCSV` was also designed to prevent attacker-forced fallback retries down to a lower version than the server supports.

These mechanisms do not replace proper server configuration. If a server explicitly permits legacy TLS or weak ciphers, compatible legacy clients can still connect using those weak choices.

## 12. Defending Against TLS Downgrades

Servers should:

1. Enable only TLS versions accepted under current baselines, typically TLS 1.2 and TLS 1.3.
2. Disable SSLv2, SSLv3, TLS 1.0, and TLS 1.1.
3. Choose modern cipher suites, removing weak or deprecated algorithms.
4. Use valid certificates, complete certificate chains, and automated renewal workflows.
5. Avoid configuring fallbacks to legacy protocols merely to accommodate unmaintained clients.
6. Keep TLS libraries, reverse proxies, load balancers, and operating systems updated.
7. Test the configuration from the Internet against the actual endpoint, not just on the application server.

Clients must verify certificates, hostnames, and chain trust; never disable certificate validation to "fix" connection errors. When a TLS handshake fails, investigate the root cause rather than blindly downgrading versions.

## 13. HSTS and TLS Downgrade Defenses Complement Each Other

| Issue | Primary Defense Layer | Example |
| --- | --- | --- |
| Browser starts on HTTP | HSTS / preload | Upgrades URL before sending request |
| HTTP endpoint still accessed directly | HTTPS redirect and HSTS | Moves legitimate traffic to HTTPS |
| Server accepts obsolete TLS | TLS version policy | Allow TLS 1.2/1.3 per baseline |
| Client forced into fallback | TLS downgrade protections | `TLS_FALLBACK_SCSV` and downgrade sentinels |
| Session cookie sent over HTTP | `Secure` cookie and HTTPS-only | Browser sends `Secure` cookies only over secure transport |
| HTTP content embedded on HTTPS page | Mixed content controls / CSP | Fix resource URLs, use HTTPS |

Do not use HSTS to compensate for weak server TLS; likewise, do not use TLS 1.3 to excuse a website that still lets browsers submit login requests over HTTP.

## 14. Cookies and Session Data

Authentication cookies should carry the `Secure` attribute so browsers transmit them only over secure channels. Example:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes serve distinct purposes:

- `Secure`: restricts cookie transmission over insecure connections.
- `HttpOnly`: prevents JavaScript from reading cookies via `document.cookie`.
- `SameSite`: controls cookie transmission across certain cross-site contexts, helping mitigate CSRF.
- `Path`/`Domain`: defines cookie scope.

HSTS and `Secure` complement each other. HSTS helps browsers upgrade HTTP navigations to known hosts; `Secure` protects cookies from being sent over HTTP. Do not omit `Secure` just because HSTS is enabled, since out-of-scope clients or subdomains/hosts may remain.

Never place session tokens in URLs. URLs can appear in browser history, logs, analytics, `Referer` headers, or observability systems. Use properly scoped cookies or other secure credential mechanisms.

## 15. Mixed Content and HTTP URLs

An HTTPS page can inadvertently reference HTTP resources:

```html
<img src="http://cdn.example.net/banner.png" alt="Banner">
<script src="http://cdn.example.net/app.js"></script>
```

Modern browsers block many types of active mixed content and may auto-upgrade or block certain passive content types under specific rules. However, applications should not rely on automatic browser behavior to repair URLs.

Mitigations:

- Switch all assets, APIs, form actions, and internal links to HTTPS.
- Use CSP `upgrade-insecure-requests` during migration if appropriate, while still fixing source URLs.
- Use `block-all-mixed-content` only when compatibility with older browsers is still required; this directive has become largely unnecessary in modern browsers.
- Inspect redirect chains and final resource URLs.
- Monitor Console and Network for lingering HTTP requests.

`upgrade-insecure-requests` is a CSP directive upgrading insecure resource requests within a document; it is not equivalent to HSTS and does not replace top-level navigation upgrades or a host's HSTS policy.

## 16. Redirects and TLS Termination at Proxies/CDNs

In production systems, TLS often terminates at a load balancer, reverse proxy, or CDN, which then forwards requests to application servers over an internal network. HSTS must be sent on the HTTPS responses that browsers receive.

Common pitfalls:

- The application server sees only internal HTTP and fails to generate correct redirects/headers.
- Proxies fail to forward or overwrite `Strict-Transport-Security`.
- The header is attached only to `200` responses, missing login pages or other status responses.
- Redirect loops caused by the application failing to recognize the external scheme.
- CDNs caching HTML/headers inconsistently.
- A subdomain sharing a wildcard certificate with incomplete renewal or routing.

Designate a single primary layer responsible for redirects and the HSTS header. If a proxy is the TLS termination point, configure trusted proxy/scheme forwarding accurately and trust headers only from controlled proxies; never trust `X-Forwarded-Proto` sent arbitrarily by external clients.

## 17. Server Configuration Examples

### 17.1 Nginx

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 308 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    # TLS certificate/key and TLS version policy configured separately.
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://application_backend;
    }
}
```

This illustrates a host where HTTPS has been verified to work. Add `includeSubDomains` only after all subdomains in scope are ready. Check `add_header` inheritance inside `location` blocks so the header is not lost when per-location headers are defined.

### 17.2 Express Behind a Reverse Proxy

```js
app.set("trust proxy", 1); // Appropriate only when exactly one trusted proxy sits in front of the app.

app.use((req, res, next) => {
  if (req.secure) {
    res.setHeader(
      "Strict-Transport-Security",
      "max-age=31536000"
    );
  }
  next();
});
```

The `trust proxy` setting must match the actual topology; never trust proxies blindly when clients can forge headers. Many architectures should place HSTS at the ingress/proxy rather than inside application middleware so error responses and redirects carry the header consistently.

### 17.3 Stage Before Enabling `includeSubDomains`

You can start with:

```http
Strict-Transport-Security: max-age=300
```

After verifying certificates, redirects, subdomains, and operations, gradually increase `max-age`. Enable `includeSubDomains` or preloading only when clear inventories and owners exist for the entire scope.

## 18. Verifying TLS and HSTS Configuration

Verify in the browser:

1. Open DevTools → Network and confirm the HTTPS response contains `Strict-Transport-Security`.
2. Visit the host over HTTP after the browser has learned the policy; verify the URL upgrades before an HTTP request is sent.
3. Check the certificate, hostname, expiry, and chain trust.
4. Check all subdomains if `includeSubDomains` is enabled.
5. Check Console/Network for mixed content and redirect loops.
6. Test popups, APIs, callbacks, CDN resources, and login endpoints.

Inspect response headers from the terminal:

```bash
curl -sSI https://app.example.com/
```

This command reveals HTTPS headers, though `curl` does not necessarily share HSTS state with browsers and does not prove a browser saved the policy. Verify behavior in a real browser. To inspect the HTTP redirect:

```bash
curl -sSI http://app.example.com/
```

The expected result is a redirect to HTTPS. However, a successful redirect still does not prove first-visit protection; you must confirm HSTS was learned or the domain is preloaded.

## 19. HSTS State, Clearing Policies, and Recovery

Browsers store HSTS state per host and expiration time. When a server changes its policy, browsers pick up the change only upon successfully connecting over HTTPS and receiving the new header.

If a host encounters an HSTS-related incident, it can send:

```http
Strict-Transport-Security: max-age=0
```

on a valid HTTPS response for that host to request deletion of the stored host policy. This is not an instant rollback button for all clients: browsers must reach HTTPS to receive the header, and offline clients or users who do not revisit retain the old state until expiration. If the domain is on the preload list, removal requires a separate process and browser updates.

Therefore, before raising `max-age` long-term or enabling preloading, prepare:

- Certificate renewal and expiry alerts.
- DNS/subdomain ownership inventory.
- Recovery procedures for broken HTTPS endpoints.
- Communication channels with subdomain/partner owners.
- A preload removal plan if submitted.

## 20. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying only on HTTP 301/308 to HTTPS | Initial HTTP request can still be intercepted | Use HSTS; consider preload for first-visit protection |
| Sending HSTS over HTTP | Browser ignores the header | Send over valid HTTPS responses |
| Enabling `includeSubDomains` too early | Unready subdomains without HTTPS are locked out | Inventory and verify all subdomains first |
| Adding `preload` without submitting/acceptance | Browsers do not necessarily know the policy on first visit | Complete the official preload process and verify status |
| Using a long `max-age` during initial testing | Hard to roll back if infrastructure is unready | Roll out incrementally and monitor |
| Permitting TLS 1.0/1.1 or legacy SSL | Creates downgrade/legacy protocol exploitation opportunities | Enable only modern TLS versions per baseline |
| Disabling certificate validation on clients | Allows MITM with invalid certificates | Fix trust chain/hostname/renewal; never skip checks |
| Relying on HSTS instead of `Secure` cookies | Cookies may still travel over out-of-scope hosts/channels | Set `Secure` on sensitive cookies |
| Leaving HTTP URLs in assets/forms | Mixed content or insecure requests remain | Fix URLs, check CSP and Network |
| Proxy omits HSTS on error responses | Some responses lack the policy | Place header at proper ingress and verify `always` |
| Trusting `X-Forwarded-Proto` from any client | Attackers can spoof scheme if proxy trust is misconfigured | Trust only proxies you actually control |

## 21. Lab Verification Exercises

Use only test domains you control, valid lab certificates, and dummy data. Never perform MITM or downgrade testing on public networks, external websites, or devices belonging to others.

### Exercise A — Redirects Do Not Equal HSTS

1. Create a lab host supporting both HTTP and HTTPS.
2. Configure HTTP-to-HTTPS redirect without sending HSTS yet.
3. Use a fresh browser profile to visit the lab host's `http://` URL.
4. Observe Network to see the initial HTTP request and redirect.
5. Add HSTS to the HTTPS response and revisit over HTTPS so the browser learns the policy.
6. Navigate to HTTP in the same profile and observe the URL upgrading automatically.

**Expected:** Before learning HSTS, the browser sends an HTTP request and receives a redirect. After learning HSTS, the browser upgrades before sending any HTTP request.

### Exercise B — `max-age` and Policy Updates

In the lab, set `max-age=300`, visit over HTTPS, then change the header to `max-age=0`. Revisit over HTTPS and attempt an HTTP navigation.

**Expected:** The browser updates/clears the policy upon receiving the new header over HTTPS. HSTS cannot be cleared via an HTTP response.

### Exercise C — `includeSubDomains`

Create two lab hosts such as `example.test` and `legacy.example.test`, ensuring both have valid HTTPS before testing. Send HSTS `includeSubDomains` from the parent host and navigate to the subdomain over HTTP.

**Expected:** The browser applies the parent host's policy to the subdomain. Repeat in the lab with a subdomain not yet HTTPS-ready to observe the operational risk; never do this on production domains.

### Exercise D — Mixed Content

Create a lab HTTPS page referencing an HTTP image or script on a lab server. Observe Console/Network, then switch the URL to HTTPS and test `upgrade-insecure-requests` in CSP if appropriate.

**Expected:** The browser may block or upgrade mixed content resources depending on resource type and policy. Fixing the source URL remains the required solution.

### Exercise E — TLS Version Policy

On a private lab TLS server, configure it to allow only TLS 1.2/1.3 and test the handshake using an approved TLS testing tool. Confirm clients cannot connect using disabled versions.

**Expected:** The server rejects legacy TLS versions; the application continues working with supported clients. Never enable weak protocols to test on production endpoints.

## 22. HSTS and TLS Downgrade Review Checklist

- [ ] All login routes and sensitive data paths use HTTPS.
- [ ] HTTP-to-HTTPS redirects exist, without treating them as the sole first-visit defense.
- [ ] HSTS is sent on valid HTTPS responses.
- [ ] `max-age` is increased in stages with a rollback plan.
- [ ] `includeSubDomains` is enabled only after inventorying and verifying all subdomains.
- [ ] Preload is registered only when criteria are met and a long-term operational owner exists.
- [ ] Certificates have valid hostnames, chains, and dates; renewal is monitored.
- [ ] Servers enable only modern TLS versions/cipher suites per baseline.
- [ ] No unintended automatic fallback to legacy TLS exists.
- [ ] Session cookies include `Secure`, along with appropriate `HttpOnly`/`SameSite`.
- [ ] No HTTP URLs remain in forms, APIs, scripts, stylesheets, or embedded resources.
- [ ] Proxies/CDNs emit HSTS consistently on final responses.
- [ ] `X-Forwarded-Proto` is trusted only from controlled proxies.
- [ ] HSTS state has been tested on both a fresh browser profile and one with a cached policy.
- [ ] Procedures exist for broken subdomains/certificates and preload removal.

## 23. Self-Check Questions

1. How does SSL stripping differ from TLS protocol downgrade?
2. Why does an HTTP-to-HTTPS redirect still expose the initial request?
3. What does a browser do when a host has an HSTS policy and the user navigates to HTTP?
4. Why do browsers accept HSTS headers only from HTTPS responses?
5. What does `max-age=0` do, and what condition is required for the browser to receive the change?
6. What incidents can `includeSubDomains` cause for legacy subdomains?
7. How does HSTS preload solve the first-visit problem and why is it hard to roll back?
8. Does HSTS protect against spoofed domains or XSS?
9. What scenarios do `TLS_FALLBACK_SCSV` and downgrade sentinels defend against?
10. Why is the `Secure` cookie attribute still necessary when HSTS is enabled?
11. How does `upgrade-insecure-requests` differ from HSTS?
12. What must be checked when TLS terminates at a CDN/reverse proxy?

## 24. Key Takeaways

Downgrade attacks force connections to use weaker protections, commonly in two forms: SSL stripping keeps browsers on HTTP, and TLS downgrades force handshakes down to weak versions/ciphers. HTTP → HTTPS redirects do not protect the initial request. HSTS lets browsers remember that a host must be accessed only over HTTPS and upgrade URLs before sending requests; preloading can protect even the first visit, but requires a long-term operational commitment.

Send HSTS on HTTPS responses, increase `max-age` gradually, enable `includeSubDomains` only when every subdomain is ready, and register for preload only after verifying eligibility. At the same time, disable legacy TLS, use valid certificates, set `Secure` cookies, fix mixed content, and verify headers at proxies/CDNs. **HSTS protects the browser's decision to use HTTPS; TLS configuration protects the handshake; both must be deployed alongside other application security layers.**
