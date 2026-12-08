# HSTS: Forcing Browsers to Use HTTPS for a Hostname

HTTP Strict Transport Security (HSTS) is a mechanism for a website to inform browsers that they must access that hostname over HTTPS for a specified period. Once a browser has recorded a valid HSTS policy, it automatically upgrades subsequent HTTP navigations to HTTPS before sending a network request. This reduces the risk of users experiencing connection downgrades or SSL stripping attacks when visiting a known website.

HSTS is declared via the **Strict-Transport-Security** response header. The header is accepted by the browser only from a response received over a valid HTTPS connection. An HTTP-to-HTTPS redirect remains useful, yet a redirect takes effect only after the first HTTP request reaches the server; previously cached HSTS can upgrade the request directly inside the browser.

This lesson belongs to the **HSTS and TLS** chapter, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and real-world behavior verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how HSTS reduces HTTP downgrade risks.
2. Identify the conditions under which a browser accepts **Strict-Transport-Security**.
3. Configure and explain **max-age** and **includeSubDomains**.
4. Distinguish HSTS learned from responses from HSTS preloaded in browsers.
5. Understand the protection gap on the first visit.
6. Roll out HSTS in phases and perform controlled rollbacks.
7. Verify headers, TLS, and upgrade behavior using DevTools.
8. Identify what HSTS does not replace: TLS certificate validation, redirects, `Secure` cookies, CSP, CORS, and CSRF protection.

## 2. Risks Mitigated by HSTS

A website may serve both HTTP and HTTPS. If a user types a hostname or clicks a link starting with HTTP, the browser may send an HTTP request before the server returns a redirect to HTTPS.

An attacker capable of intercepting network traffic can capture the initial HTTP request, keep the user on an unencrypted connection, or alter redirect content. This type of downgrade is commonly known as **SSL stripping**. Cookies lacking the `Secure` attribute or sensitive data sent over HTTP can be exposed or tampered with.

HSTS tells the browser that the hostname must be used over HTTPS. Once the policy is recorded, the browser automatically upgrades HTTP navigations before sending requests to the server.

```mermaid
flowchart TD
    A["User enters http://shop.example.com"] --> B{"Does the browser already have HSTS<br/>for this hostname?"}
    B -->|Yes| C["Upgrade URL to HTTPS<br/>before sending request"]
    B -->|No| D["Send HTTP request"]
    D --> E["Server may redirect to HTTPS"]
    E --> F["Browser receives HTTPS response<br/>and learns HSTS if header is valid"]
    C --> G["TLS connection to website"]
    F --> G
```

HSTS protects subsequent visits after the browser has learned the policy. If the hostname has no stored HSTS state and is not on the preload list, the initial HTTP request can still be intercepted before the server sends a redirect or header.

## 3. The Strict-Transport-Security Header

An HTTPS response can send:

```http
Strict-Transport-Security: max-age=31536000
```

This header instructs the browser to remember the HSTS policy for the hostname for 31,536,000 seconds, equivalent to one year, starting from when the response is received.

Key directives:

| Directive | Meaning |
| --- | --- |
| **max-age** | Required. Duration in seconds for which the browser remembers HSTS for the hostname. |
| **includeSubDomains** | Optional. Extends the policy from the current hostname down to its child hostnames. |
| **preload** | Keyword outside the standard HSTS response mechanism for auto-populating preload lists; commonly used as a signal when submitting a hostname to a preload program. |

Example of a one-year policy for the current hostname:

```http
Strict-Transport-Security: max-age=31536000
```

Example of a two-year policy for the current hostname and all subdomains:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains
```

Do not enable a long duration or **includeSubDomains** merely because it is a common configuration. You must verify that all hostnames within the affected scope operate reliably over HTTPS.

### HSTS Is Accepted Only from HTTPS Responses

Browsers process an HSTS header only when received over a secure connection that passed TLS certificate verification. If a server sends:

```http
Strict-Transport-Security: max-age=31536000
```

on a plain HTTP response, the browser ignores that header. An attacker on the path cannot inject a forged HSTS header over HTTP to impose a policy on the hostname.

Therefore, deploy HTTPS and valid certificates first, then emit HSTS on HTTPS responses.

### HSTS Is Bound to Hostnames, Not Paths

HSTS is cached per hostname. It does not apply only to a path such as `/login`, nor can it be scoped to a specific path. Once a hostname has a policy, HTTP URLs to that hostname are upgraded regardless of path.

A policy does not automatically cover parent or sibling hostnames. For example, HSTS learned from **app.example.com** does not automatically apply to **example.com** or **api.example.com**; to cover subdomains beneath a hostname, **includeSubDomains** is needed on the appropriate parent hostname itself.

## 4. How Does the Browser Upgrade URLs?

When an HSTS policy is active for a hostname:

1. The browser determines that the hostname has direct HSTS state or is covered by an **includeSubDomains** policy from a parent hostname.
2. If the URL uses the HTTP scheme, the browser replaces the scheme with HTTPS before sending the request.
3. If the URL specifies the default HTTP port 80, the browser switches it to the default HTTPS port 443.
4. Non-default ports are handled according to the browser's HSTS rules; do not assume every custom port is rewritten to 443.
5. The browser performs the TLS handshake and verifies the certificate like a normal HTTPS connection.

HSTS does not bypass certificate verification. If the certificate is expired, mismatches the hostname, or has an untrusted chain, the browser may block access. For hostnames protected by HSTS, users generally cannot click through certificate warnings in the usual way.

### How HSTS and Redirects Differ

| HSTS | HTTP Redirect |
| --- | --- |
| Browser upgrades the URL before sending an HTTP request once the policy is known. | Server receives the request first and then returns a redirect response. |
| Policy is cached in the browser for a duration. | Redirects are processed per response; a redirect itself creates no HSTS state. |
| Reduces SSL stripping risk after the policy is learned. | First HTTP visit can still be intercepted before the redirect. |
| Learned from a valid HTTPS response or preload list. | Can be sent by an HTTP or HTTPS server. |

Websites should still redirect HTTP to HTTPS to handle browsers without HSTS state, legacy URLs, and clients that do not support HSTS. HSTS and redirects complement each other.

## 5. `max-age`: Policy Caching Duration

**max-age** is a duration in seconds. When a hostname sends a new valid HSTS header, the expiration timer resets from the time the browser receives the response.

| Value | Approximate Duration | Usage |
| --- | --- | --- |
| **max-age=300** | 5 minutes | Initial testing in staging or on a test hostname. |
| **max-age=86400** | 1 day | Early rollout stage. |
| **max-age=604800** | 7 days | Expansion stage after verification. |
| **max-age=2592000** | 30 days | Stabilization stage. |
| **max-age=31536000** | 1 year | Long-term policy once all HTTPS access paths are stable. |
| **max-age=63072000** | 2 years | Long duration often used when meeting preload requirements. |

These milestones are rollout examples, not mandatory requirements. Choose durations based on your operational readiness for certificates, DNS, subdomains, and infrastructure.

### What Is `max-age=0` Used For?

An HTTPS response with:

```http
Strict-Transport-Security: max-age=0
```

instructs the browser to delete the stored dynamic HSTS policy for the hostname sending the header. This is how a policy is revoked during rollback.

However:

- The **max-age=0** header must be received over valid HTTPS.
- It deletes the hostname's direct policy; an **includeSubDomains** policy learned from a parent hostname can still cover this hostname.
- Built-in entries in the browser's preload list are not removed merely by sending a **max-age=0** response.
- Browsers may have cached the policy across multiple profiles or devices; rolling back on one browser does not clear state elsewhere.

Therefore, before enabling long-duration HSTS, prepare a rollback plan and understand parent/child policy scoping.

## 6. `includeSubDomains`: Extending to Child Hostnames

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

If the response comes from **example.com**, the browser applies HSTS to **example.com** and subdomains such as:

- **www.example.com**
- **app.example.com**
- **api.example.com**
- **legacy.example.com**

Child hostnames do not need to send the same header to be covered by the parent's policy while the parent policy remains active.

### Risks of Enabling `includeSubDomains` Too Early

An organization may have legacy or lightly managed subdomains:

- Hostnames serving HTTP only.
- Legacy appliances or applications without TLS.
- Subdomains using expired certificates or weak TLS configurations.
- DNS pointing to third-party services without HTTPS support.
- Staging/dev hostnames accessed over HTTP.
- Inactive subdomains still used by an old integration.

When the parent enables **includeSubDomains**, browsers may upgrade requests to those hostnames to HTTPS, preventing users from falling back to normal HTTP while the policy remains valid.

### Parent and Child Scope

If **app.example.com** sends **includeSubDomains**, that policy covers hostnames under **app.example.com**, such as **admin.app.example.com**. It does not cover **example.com**, **api.example.com**, or other siblings.

If **example.com** sends **includeSubDomains**, the policy can cover every child hostname in the domain tree. This is an organization-level domain decision and requires inventorying all subdomains.

### `max-age=0` on a Child Does Not Override a Parent Policy

Suppose **example.com** has an **includeSubDomains** policy while **legacy.example.com** returns **max-age=0**. The child's header can remove a policy stored directly for **legacy.example.com**, yet the browser can still enforce **example.com**'s policy onto the child. To exclude a hostname from scope, you must change the parent policy and wait for the old policy to expire or update; setting **max-age=0** on the child alone cannot override it.

## 7. HSTS Preload and the First-Visit Gap

Standard HSTS is learned by the browser only after receiving a valid HTTPS response. Before that, a first-time user typing **http://example.com** can still send an HTTP request.

**HSTS preload** mitigates this gap by placing the hostname in an HSTS list built into the browser. The browser knows to upgrade to HTTPS from the very first visit, before receiving any response from the website.

### Preload Is Not a Self-Activating Directive

The **preload** token in the header does not automatically make browsers add the hostname to their preload lists. It typically signals the owner's intent to submit the hostname to the preload program. Inclusion requires meeting program criteria, submitting for review, and shipping in browser releases.

A header commonly used when preparing for preloading:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Before submitting, check the preload program's current criteria as requirements and procedures may change. Requirements typically include a long duration, **includeSubDomains**, valid HTTPS across all subdomains, and HTTP-to-HTTPS redirects.

### Operational Cost of Preloading

Preloading can make reverting a subdomain back to HTTP much harder. Once a hostname ships in browser releases, changing the server header does not immediately remove the entry from browsers that already carry that list. Removing a preloaded domain requires a removal process and waiting for browser list updates.

Never register for preload solely to raise a security audit score. First verify the entire domain tree, certificates, third-party services, legacy environments, and long-term operational processes.

## 8. TLS Remains the Foundation of HSTS

HSTS only forces the browser to use HTTPS. It does not create TLS itself, issue certificates, or fix weak TLS configurations.

Before deploying HSTS, ensure:

- Valid certificates for every hostname within policy scope.
- SANs matching the hostnames users access.
- Certificate chains trusted by browsers.
- Automated certificate renewal and expiration monitoring.
- TLS configurations enabling only protocols/ciphers appropriate for target browsers.
- HTTP redirected to HTTPS on all supported routes.
- CDNs, load balancers, reverse proxies, and origin servers emitting headers accurately.

### HSTS Does Not Protect When TLS Is Misconfigured

If a certificate is misissued, a private key leaks, or an HTTPS endpoint is compromised, HSTS cannot fix those issues on its own. Browsers still depend on certificate verification and TLS security.

If a certificate is invalid, HSTS causes the browser to refuse the connection instead of letting users proceed over HTTP. This is intentional fail-closed behavior.

## 9. HSTS Behind a Reverse Proxy or Load Balancer

In common architectures, TLS terminates at a CDN, load balancer, or reverse proxy, and internal requests to the application may use HTTP. If the application relies solely on the internal connection scheme to decide whether to emit HSTS, the header may be omitted.

Example:

```text
Browser --HTTPS--> Load balancer --internal HTTP--> Application
```

Configure HSTS at the edge or ensure the application receives external scheme information from a trusted proxy. Never trust an arbitrary **X-Forwarded-Proto** header sent by a client if the proxy has not stripped and overwritten that header.

### Inspecting the Final Response

What matters is that the actual response reaching the browser includes:

```http
Strict-Transport-Security: max-age=31536000
```

Also verify:

- The main page and authentication routes.
- HTTPS redirect responses.
- Error responses served over HTTPS.
- Subdomains covered by **includeSubDomains**.
- Responses through CDNs and across deployment regions.

A header present in framework configuration but missing from the Network response means the browser has not received that policy.

## 10. HSTS, Secure Cookies, and Other Mechanisms

HSTS and `Secure` cookies both relate to HTTPS, yet they solve different problems:

| Mechanism | Role |
| --- | --- |
| HSTS | Instructs the browser to upgrade HTTP visits to a known hostname to HTTPS. |
| **Secure** cookie | Sends the cookie only over a secure channel per cookie rules. |
| **HttpOnly** cookie | Prevents JavaScript from reading the cookie via `document.cookie`. |
| **SameSite** cookie | Controls certain cases of cookie transmission in cross-site contexts. |
| TLS | Encrypts and authenticates the transport channel between client and server. |
| HTTP redirect | Redirects HTTP requests to an HTTPS URL at the server layer. |
| CSP | Restricts resource sources and certain document behaviors. |
| CSRF token / origin checks | Protects state-changing endpoints against forged requests according to the application model. |

A session cookie should carry appropriate attributes, for example:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Secure** remains necessary even when HSTS is enabled. HSTS may not yet be learned on a new browser, may not cover out-of-scope hostnames, or may be ignored by unsupported clients. `Secure` cookies provide an additional boundary limiting credential transmission over HTTP.

HSTS does not stop XSS from reading data in the DOM, does not replace CSRF protection, and does not govern whether cross-origin JavaScript can read responses.

## 11. Phased HSTS Deployment

Never start immediately with a two-year duration and **includeSubDomains** on a large, uninventoried domain. A prudent roadmap:

### Phase 1: HTTPS Inventory

- List the primary hostname and every subdomain in use.
- Verify DNS, certificates, redirects, and resources on each hostname.
- Identify legacy hosts, staging, appliances, or third-party integrations.
- Check whether legacy HTTP flows are still in use.

### Phase 2: Emit Short-Lived HSTS on Stable Hostnames

Example:

```http
Strict-Transport-Security: max-age=300
```

Observe browser behavior and logs. Test on a dedicated staging hostname before applying to production domains.

### Phase 3: Increase `max-age`

After confirming zero errors, increase the duration step-by-step—for example one day, one week, one month, then one year. Each increase needs sufficient observation time to catch old clients, low-traffic hostnames, or certificate renewal issues.

### Phase 4: Consider `includeSubDomains`

Enable only after every child hostname to be covered consistently supports HTTPS. Confirm infrequently used subdomains, third-party services, mail/webmail hostnames, or specialized appliances if users open them in browsers.

### Phase 5: Consider Preloading

Submit only when the domain tree is stable, current preload criteria are satisfied, and the organization accepts the removal timeline and cost. Assign clear ownership for certificates, DNS, new subdomains, and architectural changes.

## 12. Lab: Verifying HSTS in the Browser

Practice on a test hostname you control with HTTPS and a valid certificate. Use a dedicated domain or staging; avoid enabling long-duration HSTS on a production domain just for testing.

### 12.1. Inspect the Response Header

Serve an HTTPS page with:

```http
Strict-Transport-Security: max-age=300
```

Open DevTools → **Network**, load the page, and select the document request. Check whether Response Headers include **Strict-Transport-Security**. Confirm the response actually used HTTPS with a valid certificate.

### 12.2. Observe the Browser Upgrading HTTP

After the browser receives the HSTS policy, enter the HTTP URL of the same hostname:

```text
http://hsts-lab.example.test/
```

Watch the address bar switch to HTTPS. In Network, the request occurs over HTTPS; there does not necessarily have to be an HTTP request followed by a 301 because the browser upgrades before sending.

If the browser does not yet have the policy, the initial HTTP request can be sent and the server returns a redirect. Use a fresh test hostname or a clean browser profile to distinguish the two cases.

### 12.3. Test `includeSubDomains`

On the HTTPS response of the parent hostname **example.test**, test:

```http
Strict-Transport-Security: max-age=300; includeSubDomains
```

After the browser receives the policy, visit **http://child.example.test**. If the child has DNS and valid HTTPS, the browser upgrades the request. The child hostname must have TLS prepared before running the test.

Retry with a policy omitting **includeSubDomains** to observe that the child is not covered by the parent's policy alone.

### 12.4. Test `max-age=0`

On an HTTPS response of the hostname that learned the policy, send:

```http
Strict-Transport-Security: max-age=0
```

Then use a test browser profile to verify the dynamic policy was deleted for that hostname. If a parent hostname still has **includeSubDomains**, the child can still be upgraded due to the parent policy.

### 12.5. Test TLS Failure

In an isolated test environment, use a hostname with an invalid certificate to observe the browser refusing the connection while an HSTS policy is active. Never alter certificates or TLS configuration on production to simulate failures.

### 12.6. Evidence to Capture

| Evidence | What to Confirm |
| --- | --- |
| HTTPS response | HSTS header is sent from a valid HTTPS response. |
| Browser navigation | HTTP URLs are upgraded before network requests are sent once the policy is learned. |
| First visit | Profiles/hostnames without a cached policy can still send the initial HTTP request if not preloaded. |
| Subdomain | **includeSubDomains** covers child hostnames within the exact intended scope. |
| `max-age=0` | Hostname's dynamic policy is cleared over HTTPS; parent/preload policies are evaluated separately. |
| TLS error | Browser refuses to proceed over HTTP when HSTS applies and TLS validation fails. |

## 13. Common Deployment Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending HSTS over HTTP expecting browsers to cache it | Browser ignores the header | Emit HSTS from a valid HTTPS response. |
| Enabling **includeSubDomains** without inventorying | Legacy subdomains may become unreachable | Inventory the entire domain tree and roll out incrementally. |
| Increasing `max-age` too fast | Hard to roll back if a route/subdomain is not ready | Start short, monitor, then increase gradually. |
| Thinking redirects replace HSTS | First HTTP visit can still be intercepted | Use redirects alongside HSTS; consider preloading. |
| Thinking the **preload** token puts the domain into browsers | Domain is not guaranteed to be on the preload list | Complete the submission process and verify list status. |
| Using **max-age=0** on a child to escape a parent policy | Parent's **includeSubDomains** policy still applies | Adjust the parent policy and wait for expiration/update. |
| Checking only application configuration | Proxy/CDN may strip the header | Verify the final response in DevTools/Network. |
| Forgetting `Secure` cookies | Cookies may still be sent over HTTP if the browser lacks HSTS or hostname is out of scope | Set `Secure` on sensitive cookies. |
| Submitting to preload while subdomains are unready | Many users can be locked out of HTTP-only hostnames | Preload only after checking the entire domain tree and removal workflow. |

## 14. Production Checklist

| Item | Review Question | Expected Result |
| --- | --- | --- |
| HTTPS | Do all hostnames in scope have valid TLS? | Certificates have matching SANs, valid chains, and auto-renewal. |
| Redirect | Does HTTP redirect to HTTPS on all routes? | No sensitive endpoints remain served over HTTP. |
| Header | Is HSTS on the final HTTPS response? | Network confirms **Strict-Transport-Security**. |
| `max-age` | Was the duration increased incrementally? | Selected according to stability level and rollback plan. |
| Subdomains | Have all child hostnames been inventoried? | **includeSubDomains** enabled only when full scope is ready. |
| Preload | Does the domain truly meet criteria and accept removal costs? | Submitted only after review and checking current criteria. |
| Proxy/CDN | Is the header stripped or overwritten at the edge? | Verified on responses reaching browsers across routes/regions. |
| Cookies | Do session cookies have `Secure` and proper attributes? | Do not rely on HSTS to replace `Secure`. |
| TLS operations | Are expiry, chain, and hostname monitored? | Alerts and renewal workflows are tested. |
| Rollback | Are `max-age=0`, parent policies, and preload understood? | Recovery plan exists per hostname and browser state. |
| Compatibility | Do target clients/browsers support HSTS? | Real-world checks performed and legacy clients handled. |

## 15. Self-Check Questions

1. How does HSTS prevent SSL stripping after the browser has learned the policy?
2. Why do browsers accept HSTS headers only from valid HTTPS responses?
3. How is **max-age** calculated, and what effect does **max-age=0** have?
4. Which hostnames does **includeSubDomains** apply to? Does it cover parents or siblings?
5. Why does **max-age=0** on a child not override a parent's **includeSubDomains** policy?
6. Does HSTS protect the very first HTTP request? How does preloading address that gap?
7. Does the **preload** token in the header automatically put the hostname into browser preload lists?
8. Why do **includeSubDomains** and preload require inventorying the entire domain tree?
9. How does HSTS differ from HTTPS redirects and `Secure` cookies?
10. How do you verify that HSTS is delivered in the final response through a CDN/reverse proxy and that the browser actually upgrades URLs?

**Completion criterion:** learners can explain the HSTS mechanism and its protection limits, configure **max-age**/**includeSubDomains** according to an inventoried scope, distinguish dynamic HSTS state from preloading, deploy and roll back in stages, and verify via DevTools that browsers upgrade HTTP and refuse invalid TLS connections when the policy applies.
