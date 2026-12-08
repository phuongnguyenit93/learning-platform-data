# HSTS Preload List: Protecting HTTPS from the Very First Visit

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the HSTS preload list and distinguish the static preload list from dynamic HSTS state learned by browsers from responses.
2. Describe how preloading closes the protection gap on the first visit.
3. Evaluate a domain against the current requirements of the HSTS preload program.
4. Inventory the root domain, all subdomains, HTTP redirects, and TLS before submitting.
5. Execute the workflow to prepare, submit a request, track status, and verify that a domain is preloaded.
6. Assess benefits, operational costs, and long-term risks before enabling preloading.
7. Plan the removal of a domain from the preload list and understand why rollback is not instantaneous.

> **Context:** The Browser Security module analyzes boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; while practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, and security headers. This lesson focuses on the HSTS preload list: a built-in list of hostnames shipped in browsers so the browser knows to use HTTPS even before receiving the first HSTS response from a website.

## 1. Why Is the HSTS Preload List Needed?

Standard HSTS works after the browser receives the header from a valid HTTPS response:

```text
First visit
Browser  ---------------- HTTP/HTTPS? ----------------> Website
                                  |
                                  v
                     Website returns HSTS over HTTPS
                                  |
                                  v
                       Browser stores HSTS state
                                  |
                                  v
Subsequent visits: HTTP URLs are auto-upgraded to HTTPS by the browser
```

There is a gap on the first visit: the browser does not yet know whether the hostname has an HSTS policy. If the user starts with HTTP, an attacker on the network path can intercept before the browser receives the HSTS header.

The HSTS preload list closes this gap by placing the hostname in a list pre-distributed with the browser:

```text
Browser launches with built-in preload list
                    |
                    v
User opens http://shop.example.com
                    |
                    v
Browser looks up hostname in preload list
                    |
                    v
Hostname already has HSTS beforehand
                    |
                    v
Browser upgrades URL to HTTPS before network request
```

As a result, the browser does not need to wait for the website to send an HSTS header on the first visit.

### How Do Dynamic HSTS and the Preload List Differ?

| Characteristic | Dynamic HSTS | HSTS Preload |
| --- | --- | --- |
| Policy source | `Strict-Transport-Security` header from the website | List of hostnames built into the browser |
| When effective | After the browser receives the header over valid HTTPS | Immediately once the browser has a release containing the hostname |
| Depends on prior visit | Yes, unless state is already cached | No prior visit to the website required |
| Updates | Browser re-learns header and `max-age` | Requires list update process and browser release |
| Removal | Website can send `max-age=0` over HTTPS to clear dynamic state | Requires removal request and waiting for browser list updates |
| Subdomain scope | Per policy and `includeSubDomains` | Per preload entry and the program's `includeSubDomains` requirement |

Preload is not an online lookup service queried on every navigation. The list is bundled into the browser or distributed by the browser vendor according to their update cycle.

### Which Browsers Use the List?

Chrome maintains the HSTS preload list. Several other major browsers maintain lists based on Chrome's list or integrate the data on their own release schedules. Do not assume every browser holds the exact same list version at the same time. Check your product's browser matrix if specific compatibility guarantees are required.

## 2. How Preloading Changes Navigation Behavior

Suppose the domain `shop.example.com` is on the preload list:

1. The user enters `http://shop.example.com/account`.
2. The browser checks the hostname in the preload list.
3. The browser upgrades the scheme to HTTPS before sending an HTTP request.
4. A TLS handshake is performed with `shop.example.com`.
5. If the certificate is valid, the browser proceeds to load the page.
6. If HTTPS is unavailable or the certificate is invalid, the browser blocks the connection under HSTS policy; users do not have the option to bypass the error as with an ordinary HTTP website.

Preloading therefore requires the website to maintain reliable HTTPS across the entire covered hostname scope.

### Preloading Is Not a Server Redirect

When the browser knows the hostname from the preload list, an HTTP request can be upgraded internally before the server receives any request. This is not an HTTP 301/308 returned by the server.

Servers should still configure HTTP-to-HTTPS redirects for clients that do not yet carry the preload entry or do not enforce HSTS. Redirects and preloading serve two complementary purposes:

- Redirects help clients currently using HTTP reach HTTPS.
- Preloading gives browsers an HTTPS policy before sending the first request.

### Subdomain Scope

Preloading under current program requirements covers the submitted domain along with all subdomains and nested subdomains. If the parent domain is preloaded, hostnames such as:

```text
example.com
www.example.com
api.example.com
admin.internal.example.com
legacy.example.com
```

all fall within the scope that must serve HTTPS. A subdomain that is not publicly exposed on the Internet still must be inventoried; being internal-only does not exempt it from the policy scope.

## 3. Is Preloading Always Necessary?

No. HSTS preloading adds protection for the scenario where the browser lacks HSTS state and an active attacker intercepts the first visit. However, preloading also creates a long-term operational commitment and means an HTTPS failure on any subdomain in scope can make that service unreachable.

The official guidance at `hstspreload.org` currently advises caution and notes that HSTS preloading is not recommended as a default choice. Many browsers now automatically upgrade some or most HTTP navigations to HTTPS; preloading primarily adds value when an active attacker causes HTTPS upgrade attempts to fail. The incremental benefit of preloading is therefore smaller than the benefit of deploying dynamic HSTS properly.

Before submitting, answer:

- Does the domain require first-visit protection against an active on-path attacker?
- Can all subdomains, including internal and partner-operated subdomains, serve HTTPS long-term?
- Does the operations team control certificates, DNS, redirects, and infrastructure across the entire scope?
- Can the organization accept a removal timeline spanning multiple browser release cycles?
- Can security goals be met with dynamic HSTS, HTTPS redirects, and other controls without preloading?

If there is no clear need for first-visit protection or you do not yet control every subdomain, deploy dynamic HSTS and redirects first. Do not add the `preload` token merely to copy a sample configuration.

## 4. Current Requirements for Inclusion in the HSTS Preload List

The requirements below are published on the official HSTS preload list submission page. Domain owners should recheck that page before submitting because procedures and criteria can change.

### 1. Valid Certificate

The domain must serve HTTPS with a valid certificate:

- Certificate is unexpired.
- Subject Alternative Name covers the hostname.
- Chain is trusted by browsers.
- TLS endpoint operates reliably.
- Certificate renewal can be sustained long-term.

A valid certificate for the root domain alone does not prove all subdomains have appropriate certificates.

### 2. HTTP Must Redirect to HTTPS on the Same Host if Port 80 Is Served

If the domain listens for HTTP on port 80, HTTP requests must redirect to HTTPS on the same hostname.

Example:

```text
http://example.com/path
        |
        v
https://example.com/path
```

Do not redirect directly to another hostname such as `https://www.example.com` in place of the same-host redirect requirement. An additional redirect from the HTTPS apex to a canonical hostname may occur after establishing the HTTPS connection, yet that HTTPS redirect response must also include the HSTS header per program requirements.

### 3. All Subdomains Must Serve HTTPS

Check:

- The `www` subdomain if a DNS record exists.
- API and admin subdomains.
- Deeply nested subdomains.
- Hostnames used for login, payments, support, or campaigns.
- Internal hostnames accessible only via VPN/private networks.
- Subdomains managed by third-party vendors or SaaS platforms.

Do not inspect only hostnames in the sitemap or linked from the homepage. An old host, vanity URL, or internal system still falls within scope.

### 4. HSTS Header on the Root Domain's HTTPS Response

The base domain's HTTPS response must send a header containing all three components:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

Key requirements:

| Component | Requirement |
| --- | --- |
| `max-age` | At least 31,536,000 seconds, equivalent to one year |
| `includeSubDomains` | Required |
| `preload` | Required for the inclusion request to be considered |

The example above uses the one-year minimum. The official site also shows examples with a longer `max-age`. Do not choose a longer value if the organization is not ready to sustain HTTPS across the full scope long-term.

If the HTTPS apex returns a redirect to another page, that redirect response must still carry the HSTS header. Do not place the header solely on the final landing page.

### Summary Checklist

| Condition | Status |
| --- | --- |
| Root domain certificate valid | Needs verification |
| HTTP port 80 redirects to HTTPS on the same host | Needs verification if port 80 is active |
| Every subdomain and nested subdomain serves HTTPS | Needs verification |
| `www` serves HTTPS if a DNS record exists | Needs verification |
| Internal and third-party subdomains inventoried | Needs verification |
| HSTS header present on the base domain's HTTPS response | Needs verification |
| `max-age` at least 31,536,000 seconds | Needs verification |
| `includeSubDomains` present | Needs verification |
| `preload` present | Needs verification |
| HTTPS redirect response still includes HSTS header | Needs verification if HTTPS redirects exist |

## 5. Inventorying the Entire Domain Before Submission

This is the most critical step. Preloading a domain can force every subdomain and nested subdomain to be accessed over HTTPS. If any hostname in scope lacks valid TLS, users may be unable to reach that hostname in browsers carrying the preload entry.

### Building the Hostname List

Combine multiple information sources:

- DNS zones and active record lists.
- Certificate inventories and Certificate Transparency logs.
- CDN, load balancer, reverse proxy, and ingress configurations.
- Application/cloud account catalogs.
- Host lists maintained by IT, security, and platform teams.
- Integration documentation from third-party vendors.
- Staging, preview, test, and internal system subdomains.

Public DNS enumeration alone cannot guarantee finding every internal hostname. Cross-check with domain owners, infrastructure teams, and application teams.

### Classifying HTTPS Readiness

| Hostname Group | Question to Verify | Action |
| --- | --- | --- |
| Production | Are certificates and redirects stable? | Monitor continuously and track expiry |
| Internal/VPN | Can browsers access it over HTTPS? | Issue appropriate certificates and test from the internal network |
| Third-party/SaaS | Does the vendor support HTTPS on vanity hostnames? | Confirm support, DNS, and TLS |
| Staging/preview | Are any hostnames created dynamically? | Control lifecycle and provision TLS |
| Legacy | Are there HTTP-only hosts? | Migrate, move to another domain, or retire before preloading |
| Unused | Could stale DNS records or old clients remain? | Verify owner, then safely retire |

### Example of When Not to Preload

Suppose `example.com` has:

```text
www.example.com       HTTPS
api.example.com       HTTPS
admin.example.com     HTTPS
campaign.example.com  HTTP managed by a marketing vendor
printer.example.com   HTTP on the internal network
```

As long as `campaign.example.com` or `printer.example.com` remains in use, the parent domain is not ready for preloading under the `includeSubDomains` requirement. Their absence from public user flows does not eliminate the risk.

## 6. Rolling Out HSTS Before Preloading

The official HSTS preload site recommends rolling out HSTS in stages and waiting the full `max-age` duration of each stage before increasing further. Example milestones:

| Stage | Sample Header | Observation Window |
| --- | --- | --- |
| Initial test | `max-age=300; includeSubDomains` | At least 5 minutes |
| Expansion | `max-age=604800; includeSubDomains` | At least 1 week |
| Stabilization | `max-age=2592000; includeSubDomains` | At least 1 month |
| Ready for submission | `max-age=31536000; includeSubDomains; preload` | Sustain long-term |

This is a reference roadmap; start `includeSubDomains` only after verifying every subdomain can support HTTPS. If an issue surfaces during a stage, fix it and re-evaluate before increasing `max-age`.

During each stage:

1. Monitor TLS error rates, redirects, and page loads.
2. Check low-traffic hostnames.
3. Watch for reports from employees and beta users.
4. Verify revenue, conversions, and business flows relying on subdomains.
5. Wait out the entire `max-age` period of the previous stage before advancing to the next stage.

Never start with a one-year `max-age` on day one for an uninventoried domain.

## 7. Workflow for Submitting a Domain to the HSTS Preload List

Once the domain meets the requirements and the organization accepts the long-term risks, the workflow typically involves:

### Step 1 — Prepare the Base Domain

Identify the root/registrable domain to submit per the official form. Do not pick an individual subdomain if the goal is to apply the policy across the entire domain and its subdomains.

### Step 2 — Emit an HSTS Header Meeting Requirements

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

The header must appear on the base domain's HTTPS response. If the HTTPS apex redirects to a canonical host, the redirect response also needs the header.

### Step 3 — Verify HTTP Redirects and All Subdomains

Verify `http://example.com` redirects to `https://example.com` on the same host if port 80 is active. Check HTTPS certificates and responses for `www`, API, admin, internal, and all inventoried hosts.

### Step 4 — Re-read the Official Requirements

Visit the HSTS preload list submission page, read the warnings, and confirm the scope of impact across all subdomains/nested subdomains.

### Step 5 — Submit the Form

Enter the domain in the form and submit the request. A header containing the `preload` token only expresses intent to request inclusion; **merely adding this token does not automatically put the domain onto the preload list**.

### Step 6 — Monitor Status

The submission page may display a pending inclusion status. Check back on the domain over the following weeks and monitor list updates.

### Step 7 — Wait for Browser Updates

New entries are merged into the browser's source/list and distributed through release channels. According to official documentation, it can take several months before an entry reaches the Chrome stable version users are running. Other browsers follow their own integration schedules.

Therefore, distinguish three milestones:

1. The form accepted the submission.
2. The domain was merged into the browser vendor's data source/list.
3. Users updated their browsers to a version containing the entry.

These three milestones do not happen simultaneously.

## 8. Checking Domain and Preload Status

### Checking HTTPS Response Headers

Use `curl` to check whether the server returns the header:

```bash
curl -sS -D - -o /dev/null https://example.com/
```

Look for:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

If the domain has HTTPS redirects:

```bash
curl -sS -D - -o /dev/null -L https://example.com/
```

Inspect every response in the redirect chain, especially the initial HTTPS redirect response. Do not inspect only the header on the final response.

### Checking HTTP Redirects

```bash
curl -sS -D - -o /dev/null http://example.com/
```

If port 80 is active, verify that the status and `Location` preserve the hostname when switching to HTTPS. Example:

```http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/
```

`curl` helps inspect server responses and redirects; by default, `curl` is not a browser HSTS preload client. Never use `curl` output to conclude that browsers already have a preload entry.

### Checking in the Browser

In Chrome, you can use the internal HSTS state page:

```text
chrome://net-internals/#hsts
```

Depending on the browser version, internal tool UIs may change or no longer be available. If the tool is unavailable, use a clean profile, the Network panel, and test HTTP/HTTPS navigation behavior in the target browser version.

### Testing from a Fresh Profile

To verify first-visit protection:

1. Use a fresh test browser profile.
2. Confirm the browser version already includes the preload entry under test.
3. Enter the hostname's HTTP URL.
4. Observe the browser upgrading to HTTPS before sending an HTTP request.
5. Inspect the certificate and HTTPS response.

If you test only in a profile that has previously visited the domain, the browser may be using cached dynamic HSTS state from earlier visits. That does not prove the domain is on the preload list.

## 9. Removing a Domain from the HSTS Preload List

Removing a preloaded domain is much harder than clearing dynamic HSTS state. Once a domain is compiled into browsers, the website cannot remove the static entry merely by changing a header.

### Removing the `preload` Token Does Not Mean Removed

Dropping the `preload` token from the header can make the domain eligible to submit a removal request, but it does not automatically delete the entry from browsers.

General workflow:

1. Keep the website serving HTTPS during the waiting period.
2. Update the header per current removal instructions; the official site notes that removing the `preload` token makes the domain eligible for the removal form.
3. Submit a removal request on the official site.
4. Monitor status and responses.
5. Wait for the list to update in browser source code.
6. Wait for new browser versions to ship the change to users.
7. Check other browsers, as there is no guarantee all vendors update simultaneously.

### Does `max-age=0` Remove Preload?

No. The header:

```http
Strict-Transport-Security: max-age=0
```

sent over HTTPS can clear dynamic HSTS state learned by the browser from the website. It does not remove static entries bundled in the browser's preload list.

### Why Can Removal Take Many Months?

The preload list is committed to source and shipped alongside browser releases. After source updates, users still need to install a browser version carrying the change. The official page warns that this process can take several months and cannot be guaranteed across all browsers.

During that window, the domain and subdomains must continue serving valid HTTPS so users are not locked out.

## 10. Operational Risks of Preloading

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Missing an internal subdomain | VPN users cannot reach HTTP hosts | Inventory DNS, internal apps, and owners before submitting |
| SaaS-managed vanity hostname | Vendor does not support TLS as required | Confirm HTTPS support and test in practice |
| Expired certificate | Browsers block preloaded hostnames | Automate renewal, monitor expiry, and alert |
| Redirect to wrong host | Fails redirect requirement or complicates debugging | Redirect HTTP to HTTPS on the same host first |
| Header missing on HTTPS redirect | May fail submission criteria | Attach HSTS to HTTPS redirect responses |
| Preloading the wrong parent domain | All nested subdomains are impacted | Verify domain scope and confirm owners |
| Urgent rollback needed | Static entry persists on older browsers | Maintain HTTPS and keep a long-term removal plan |
| Out-of-sync browser lists | Behavior varies across browsers/versions | Test browser matrix and track releases |

### Incident Example

A company preloads `example.com` because its main website already runs HTTPS. Later, employees discover:

- `vpn.example.com` runs HTTP only on the internal network.
- `campaign.example.com` is managed by a marketing platform and cannot provision an appropriate certificate.
- `legacy.example.com` is an old app with no operations team.

These hostnames can become unreachable in preloaded browsers. Sending `max-age=0` or removing `includeSubDomains` cannot immediately clear the static entry from browsers. The company must keep serving HTTPS or complete removal and wait for browser updates.

## 11. Server Configuration Examples

### Nginx: Root Domain

```nginx
server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate     /etc/ssl/certs/example.com.pem;
    ssl_certificate_key /etc/ssl/private/example.com.key;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

    location / {
        proxy_pass http://application;
    }
}
```

HTTP listener redirecting on the same host:

```nginx
server {
    listen 80;
    server_name example.com;

    return 301 https://example.com$request_uri;
}
```

If the HTTPS apex redirects to a canonical hostname, that redirect response also needs the HSTS header. Check `add_header` configuration and inheritance across `location` blocks; do not verify only the final page.

### Node.js / Express with Helmet

```js
import express from "express";
import helmet from "helmet";

const app = express();

app.use(
  helmet.hsts({
    maxAge: 31536000,
    includeSubDomains: true,
    preload: true
  })
);
```

This is a header example once a domain has been inventoried and is ready to satisfy preload requirements. Do not enable these options by default for every application or domain.

### Checking Headers Across Multiple Hostnames

```bash
for host in example.com www.example.com api.example.com admin.example.com; do
  echo "=== $host ==="
  curl -sS -D - -o /dev/null "https://$host/"
done
```

The list above is just an example. Replace it with a real inventory, including internal subdomains and vendor-managed subdomains. A `curl` loop does not replace owner sign-off and application flow testing.

## 12. Pre- and Post-Submission Test Matrix

| Test Case | How to Execute | Expected Result |
| --- | --- | --- |
| Root domain certificate | Inspect TLS chain and hostname | Valid certificate |
| HTTP apex | Send request to port 80 | Redirects to HTTPS on the same host if port 80 is active |
| HTTPS apex header | Read response headers | Includes `max-age >= 31536000`, `includeSubDomains`, and `preload` |
| HTTPS redirect | Trace every response in the chain | HTTPS redirect response still includes HSTS |
| `www` | Check DNS and HTTPS | If DNS record exists, hostname serves HTTPS |
| Internal subdomains | Test from internal network/VPN | Valid HTTPS |
| Third-party subdomains | Check certificates and redirects | Vendor reliably supports HTTPS |
| Clean browser profile | Open HTTP in a browser carrying the preload entry | Browser upgrades to HTTPS before request |
| Browser lacking entry | Use an appropriate version/profile | Do not conclude preloaded from dynamic HSTS state alone |
| Removal | Check status and browser version | Consider removed only after browsers receive the new list |

## 13. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Thinking adding `preload` token means preloaded | Domain is not yet on the browser list | Submit the form and track status |
| Checking root domain only | Internal or SaaS subdomains are overlooked | Inventory every nested subdomain |
| Ignoring `www` because nothing links to `www` | If a DNS record exists, `www` is still required | Check DNS and serve HTTPS |
| Redirecting HTTP straight to `www` hostname | Fails same-host redirect requirement | Redirect HTTP to HTTPS on the same hostname |
| Placing HSTS only on the final HTTPS page | HTTPS redirect response lacks the header | Inspect and add header to redirect responses |
| Expecting preload to take effect immediately after submission | Stable browsers may not yet carry the entry | Track pending state, source updates, and browser releases |
| Thinking `max-age=0` removes preload | Static entry remains | Use the removal form and wait for browser updates |
| Assuming all browsers synchronize instantaneously | Users see different behavior per browser/version | Maintain HTTPS and test across a browser matrix |
| Enabling preload by default in templates | Domain owners may not understand the scope | Preload must be an explicit opt-in with clear confirmation |
| Using `curl` alone to prove browser preload | `curl` does not represent browser HSTS state | Verify in target browser profiles and versions |

## 14. Reinforcement Questions

**Question 1.** How does dynamic HSTS differ from the preload list?

**Answer:** Dynamic HSTS is learned by the browser from a website's HTTPS response. The preload list is built into the browser, taking effect before the first visit.

**Question 2.** Is simply adding `preload` to `Strict-Transport-Security` enough for a domain to appear in the Chrome preload list?

**Answer:** No. The header expresses intent; the domain owner must also meet criteria and submit through the official form. Afterwards, you must wait for the list to ship in browsers.

**Question 3.** Why must internal subdomains also be checked?

**Answer:** Preloading with `includeSubDomains` covers all subdomains and nested subdomains in scope, including non-public hostnames. An internal HTTP host can be forced onto HTTPS by browsers and become unreachable.

**Question 4.** What is the minimum `max-age` under current requirements?

**Answer:** At least 31,536,000 seconds, equivalent to one year; `includeSubDomains` and `preload` are also required.

**Question 5.** If the HTTPS apex redirects to `www`, is having the HSTS header on `www` alone sufficient?

**Answer:** No. The apex's HTTPS redirect response must also include the HSTS header per submission requirements.

**Question 6.** Does sending `max-age=0` remove a domain from the preload list?

**Answer:** No. It clears dynamic HSTS state; preload entries require a removal request and browser update rollout time.

**Question 7.** Why should preload not be enabled by default?

**Answer:** Preload extends HTTPS policy to every subdomain, is slow to roll back, and can break unready hostnames. Submit only after inventorying and clearly weighing the incremental benefit.

## 15. Summary

The **HSTS preload list** informs browsers that a hostname must use HTTPS even prior to the first visit. To be eligible for inclusion, a domain needs a valid certificate, same-host HTTP-to-HTTPS redirect if port 80 is active, HTTPS across all subdomains, and an HSTS header on the base domain's HTTPS response with `max-age` of at least one year, `includeSubDomains`, and `preload`.

The `preload` token does not register a domain automatically. Owners must submit the form, track status, and wait for browsers to ship releases containing the entry. Removal is equally slow: `max-age=0` clears only dynamic HSTS state, whereas preload entries require the removal process and browser update time.

Preload is not a default choice. Deploy HSTS and HTTPS redirects first, inventory all domains/subdomains, weigh first-visit protection gains against operational costs, and then decide whether to submit. Once preloaded, sustain HTTPS across the full scope long-term and maintain plans for certificates, subdomains, and removal.

## References

1. [HSTS Preload — Submission Requirements](https://hstspreload.org/): current criteria, submission form, status checking, and removal.
2. [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797): HSTS mechanism, dynamic policy, and browser behavior.
3. [Chromium — HTTP Strict Transport Security](https://www.chromium.org/hsts/): how Chromium manages HSTS and the preload list.
4. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): header syntax and HSTS deployment.
5. [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): rollout, preload, and operational risks.
