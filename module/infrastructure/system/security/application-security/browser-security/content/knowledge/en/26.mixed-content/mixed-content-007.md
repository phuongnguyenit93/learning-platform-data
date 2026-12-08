# Upgrade insecure requests: upgrading HTTP requests in HTTPS pages

An HTTPS page may still contain resource URLs starting with HTTP: images from legacy CDNs, third-party scripts, stylesheets, fonts, videos, or API requests. When a secure document loads resources over an unencrypted connection, the browser may warn, auto-upgrade certain resource types, or block the request. This situation is called **mixed content**.

The CSP directive **upgrade-insecure-requests** helps migrate applications that still contain HTTP URLs by instructing the browser to upgrade insecure requests initiated by the document to HTTPS before sending them. This allows applications to gradually fix URLs in source code and resource configurations. This directive does not provide HTTPS to destination servers, does not replace HSTS, and does not guarantee all user navigations are upgraded.

This lesson belongs to the **Mixed content** chapter, within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyze security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and real-world behavior verification.

## 1. Learning objectives

After this lesson, learners can:

1. Explain mixed content and the risks when an HTTPS page loads HTTP resources.
2. Distinguish content types that are typically blocked from those browsers can auto-upgrade.
3. Describe how CSP **upgrade-insecure-requests** rewrites URLs before requests are sent.
4. Configure the directive in HTTP response headers and understand its limitations.
5. Distinguish `upgrade-insecure-requests` from HSTS, HTTPS redirects, and CORS.
6. Identify why resources still fail after URLs have been upgraded to HTTPS.
7. Use DevTools to locate mixed content in HTML, CSS, JavaScript, and dependencies.
8. Plan the migration of HTTP URLs to HTTPS and remove transitional directives when no longer needed.

## 2. What is mixed content?

Mixed content appears when a document is loaded over HTTPS yet requests a resource or performs an operation over unencrypted HTTP. The main page is protected by TLS, while part of its content travels over a connection that can be read or modified in transit.

Example:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Mixed content demo</title>
  <link rel="stylesheet" href="http://assets.example.test/site.css">
</head>
<body>
  <h1>HTTPS Page</h1>
  <img src="http://images.example.test/banner.png" alt="Banner">
  <script src="http://scripts.example.test/app.js"></script>
</body>
</html>
```

If the document is loaded from HTTPS, the HTTP URLs in the example create mixed content. Depending on resource type and browser behavior, the request may be auto-upgraded or blocked.

### Why is mixed content dangerous?

- **Loss of integrity:** an on-path attacker can alter HTTP content before the browser receives it.
- **Loss of confidentiality:** data sent to HTTP endpoints can be observed.
- **XSS and page takeover:** tampered scripts or stylesheets can alter the DOM, inject code, or steal data accessible to the page's JavaScript.
- **Spoofed UI:** images, fonts, or media content can be replaced to deceive users.
- **Request leakage:** URLs, query strings, or data sent over HTTP may be exposed depending on the request.

A page with an HTTPS padlock icon does not guarantee that all resources used by the page are protected. Both the main document and subrequests must be checked.

## 3. How do browsers classify mixed content?

Historically, mixed content was divided into active/blockable and passive/optionally blockable. Naming and behavior have evolved across standards and browser versions. The practical model today should be understood as two groups:

| Common group | Examples | Typical behavior |
| --- | --- | --- |
| Active content that can alter how the page works | Scripts, stylesheets, iframes, fetch/XHR, fonts, objects, and certain workers/resources | Typically blocked when the request remains HTTP from an HTTPS page. |
| Content that can be automatically upgraded | Certain images, audio, and video | Modern browsers typically try switching HTTP URLs to HTTPS; if the HTTPS endpoint fails, the resource may be blocked or fail to display. |

This is a general summary. Exact lists and behaviors may vary by browser engine, element type, request mode, and page policy. Do not use the fact that an image currently auto-upgrades in a browser to conclude that all HTTP requests are safe.

### Active content

Scripts and stylesheets can directly affect the page. If an HTTP script is altered by an attacker, it can run with the HTTPS page's privileges if the browser accepts it. Therefore, browsers block such active content by default.

Requests like `fetch`/`XHR` to HTTP can also be blocked as mixed content. If a request is upgraded to HTTPS, the target server must still support HTTPS and satisfy CORS when JavaScript makes cross-origin calls.

### Images, audio, and video

Certain passive resource types are auto-upgraded by browsers from HTTP to HTTPS. If the server lacks a valid HTTPS endpoint, the upgraded request fails; the browser should not fall back to HTTP just to display the resource.

Do not rely on this auto-upgrade mechanism as a migration strategy. Fix URLs in the application and check actual responses.

### Top-level navigation is a separate case

A user clicking an HTTP link on an HTTPS page to open another website is a top-level navigation, unlike a page silently loading an HTTP subresource. The browser may allow that navigation and show a warning that the destination page is insecure. HSTS on the target hostname or an HTTPS server redirect can handle upgrading it.

Do not treat mixed-content protection as a guarantee that every user link, form, or navigation automatically switches to HTTPS.

## 4. How does CSP upgrade-insecure-requests work?

The **upgrade-insecure-requests** directive instructs the browser to upgrade insecure URLs initiated by the document to their secure version before sending requests. For resource URLs using HTTP, the browser attempts HTTPS for the same hostname/path according to the directive's upgrade rules.

Response header example:

```http
Content-Security-Policy: upgrade-insecure-requests
```

A page has:

```html
<img src="http://images.example.test/banner.png" alt="Banner">
<script src="http://scripts.example.test/app.js"></script>
```

The browser will attempt to load the resources over the corresponding HTTPS URLs. The URLs in markup do not have to be rewritten in the HTML file or on the server; upgrading occurs during the browser's request processing.

### Upgrading before sending the request

Crucially, the browser upgrades the URL before making the insecure request. This differs from relying on server redirects:

```mermaid
flowchart TD
    A["HTTPS page has HTTP resource URLs"] --> B{"Has CSP upgrade-insecure-requests?"}
    B -->|Yes| C["Browser switches request to HTTPS"]
    B -->|No| D["Browser applies mixed-content rules"]
    C --> E["TLS connection to target host"]
    D --> F["Auto-upgrade some types or block request"]
    E --> G["Resource loads if HTTPS works"]
    E --> H["TLS / 404 / CORS / server error"]
    F --> I["Console and Network record results"]
    G --> I
    H --> I
```

With an upgraded HTTP URL, the browser does not need to send an initial HTTP request and wait for a redirect. This avoids exposing resource requests over HTTP before the server gets a chance to redirect.

### Example combined with a CSP policy

This directive can be combined with other directives:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://scripts.example.com; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; upgrade-insecure-requests; object-src 'none'; base-uri 'none'
```

**upgrade-insecure-requests** is a standalone directive without a source list. It does not replace **default-src**, **script-src**, **img-src**, **connect-src**, or other source-restricting directives.

### Do not declare hosts in the directive

Do not write:

```http
Content-Security-Policy: upgrade-insecure-requests https://cdn.example.com
```

The directive does not accept a host list. If you need to restrict permitted hosts, use the appropriate directives such as **script-src**, **img-src**, **font-src**, or **connect-src**.

## 5. What happens if the HTTPS endpoint does not work?

`upgrade-insecure-requests` only changes the request scheme; it does not:

- Install a certificate on the target server.
- Create an HTTPS listener or open a TLS port.
- Fix expired certificates, mismatched hostnames, or untrusted chains.
- Move resources to another CDN host.
- Automatically create an HTTPS route if the server only serves HTTP.
- Fix an API's CORS policy.

For example, the URL:

```text
http://legacy-assets.example.test/app.js
```

may be upgraded by the browser to:

```text
https://legacy-assets.example.test/app.js
```

If the host does not serve HTTPS, the request will fail. The browser should not automatically fall back to HTTP because that would defeat the protection goal. Users may see certificate, connection, or resource load failed errors.

### The HTTPS endpoint must serve the right content

Even when the TLS handshake succeeds, the resource can still fail because:

- The HTTPS server returns 404 or 403 for the old path.
- The CDN lacks the file on the corresponding HTTPS hostname.
- An HTTPS redirect leads to another host lacking a valid certificate.
- The API returns incompatible CORS headers.
- CSP **script-src**, **img-src**, or **connect-src** blocks the source after upgrading.
- Authentication or cookie behavior changes when scheme/host/port changes.

Therefore, inspect the final outcome in Network rather than merely seeing the URL change to HTTPS.

## 6. Relative URLs, protocol-relative URLs, and dynamically constructed URLs

Not all URLs are written directly as `http://...` in HTML. Mixed content can originate from many places.

### Absolute URLs

```html
<img src="http://images.example.test/logo.png" alt="Logo">
```

This case is easy to find with text search.

### Protocol-relative URLs

```html
<script src="//cdn.example.test/app.js"></script>
```

URLs starting with `//` inherit the document's scheme. If the page is HTTPS, the request uses HTTPS; this is not a way to force HTTP. However, explicit HTTPS absolute URLs are usually clearer and avoid depending on the page's scheme.

### CSS and imports

Mixed content can reside inside stylesheets:

```css
.hero {
  background-image: url("http://images.example.test/hero.png");
}

@import url("http://styles.example.test/legacy.css");
```

Check inline CSS, imported CSS files, font-face rules, and CSS generated by libraries.

### URLs constructed in JavaScript

```js
const imageUrl = 'http://images.example.test/' + imageName;
image.src = imageUrl;
```

Searching for `http://` in a repository will not catch every URL concatenated from variables or fetched from APIs. Inspect configuration data, CMS, databases, and responses from URL-providing endpoints.

### srcset, poster, and easily overlooked attributes

Also audit:

- **srcset** and **picture/source**.
- **video.poster**, **audio.src**, **video.src**, and **source**.
- **iframe.src**, **object.data**, **embed.src**.
- **link.href**, **script.src**, **form.action**.
- CSS **url()** and **@import**.
- URLs in manifests, worker/module loaders, and library configs.

Not all of these attributes are treated identically by the mixed-content algorithm. Verify each request in a browser rather than inferring solely from the attribute name.

## 7. How does upgrade-insecure-requests differ from HSTS?

Both mechanisms can be used together, yet their scopes and policy storage differ:

| Feature | CSP upgrade-insecure-requests | HSTS |
| --- | --- | --- |
| Where declared | Document's CSP | Hostname's HSTS response header |
| Scope | Insecure requests initiated by the document applying the policy | Visits to the hostname that learned the policy, including navigations and resource requests per HSTS rules |
| State persistence | Not a long-term per-hostname HSTS policy; applies when the document has the CSP | Browser stores the policy per hostname for `max-age` duration |
| First visit | Takes effect when the browser receives the document with the CSP | Not yet protected on first visit unless preloaded and already known by the browser |
| Subdomains | Depends on URLs/requests in the document and CSP | Can cover subdomains via `includeSubDomains` |
| Purpose | Assist migrating HTTP URLs in page content | Force the hostname to use HTTPS while the policy is active |

### Use both when appropriate

HSTS is a foundational measure to protect a hostname from being accessed over HTTP once the browser knows the policy. **upgrade-insecure-requests** helps handle HTTP URLs remaining in HTML, CSS, JavaScript, or data used by the page.

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: upgrade-insecure-requests; default-src 'self'
```

Only use **includeSubDomains** when all child hostnames within scope are HTTPS-ready.

## 8. Upgrade-insecure-requests vs redirects and mixed-content auto-upgrade

### Compared to HTTP redirects

Redirects require the browser to send a request to the initial URL before the server can return **301**, **302**, **307**, or **308**. If the initial URL is HTTP and the request is blocked by the browser as mixed content, the server may never receive the request to redirect.

With **upgrade-insecure-requests**, the browser rewrites the URL before sending the request. Thus the target HTTPS server needs to serve the resource directly at the upgraded URL.

### Compared to image/media auto-upgrade

Modern browsers may auto-upgrade certain types of images, audio, or video from HTTP to HTTPS even when the page does not declare **upgrade-insecure-requests**. The CSP directive applies upgrading more broadly to insecure requests initiated by the document per the directive's rules.

Do not rely on browser-only auto-upgrade as a compatibility configuration. Declaring CSP explicitly and removing HTTP URLs from source code is easier to govern.

### Do not confuse with block-all-mixed-content

**block-all-mixed-content** is an older directive that used to require blocking mixed content instead of auto-upgrading certain types. In modern browsers, mixed-content blocking and auto-upgrade are already built into default behavior; this directive is obsolete and should not be used as the primary strategy.

**upgrade-insecure-requests** and **block-all-mixed-content** have different goals. Do not declare both expecting to simultaneously upgrade and block the same request. Choose the appropriate policy and verify browser behavior.

## 9. Limitations of upgrade-insecure-requests

This directive is useful for migration, but is not a replacement for fixing URLs and server configurations.

### Does not create HTTPS for third parties

If a page uses a script from a service that only supports HTTP, the browser may upgrade the URL to HTTPS, yet the request will fail. Request HTTPS support from the vendor, switch services, or remove the dependency.

### Does not automatically fix navigations to HTTP websites

A link clicked by a user to leave the page for another HTTP website is a top-level navigation. Do not rely on **upgrade-insecure-requests** to ensure every destination website is upgraded. HSTS on the target hostname, HTTPS URLs in content, and target server redirects are the appropriate mechanisms.

### Does not replace CSP source directives

If a policy has:

```http
Content-Security-Policy: default-src 'self'; upgrade-insecure-requests
```

requests upgraded to HTTPS must still satisfy **default-src** or the corresponding specific directive. Changing the scheme does not automatically permit cross-origin sources.

### Does not replace CORS

A `fetch()` call to a cross-origin API can be upgraded from HTTP to HTTPS and still be blocked by CORS if the API does not allow the page's origin to read the response. Inspect **Access-Control-Allow-Origin**, credentials, and preflights as a separate concern.

### Does not fix URL data in the database

The browser can upgrade requests at runtime while old URLs remain in the CMS, database, configuration, or saved HTML. That perpetuates dependence on the directive. Fix the source data and inspect workflows creating new content.

### Does not replace TLS validation

If the HTTPS endpoint has a wrong certificate or TLS error, the browser will not establish a successful secure connection. Do not downgrade back to HTTP to avoid errors; fix the certificate and endpoint configuration.

## 10. Deploying CSP upgrade-insecure-requests

CSP should be sent via an HTTP response header:

```http
Content-Security-Policy: upgrade-insecure-requests
```

In production, combine it with the existing policy rather than accidentally overwriting another CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.com; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; upgrade-insecure-requests; object-src 'none'; base-uri 'none'
```

If the server sends multiple CSP headers, the browser enforces the policies concurrently. Do not arbitrarily add a new header thinking it will override the old policy. Merge and review existing policies.

### Meta element

Some CSP directives can be declared via a `<meta>` element, but HTTP response headers are the preferred deployment method. For **upgrade-insecure-requests**, configure the header on document responses so the policy applies early and consistently. A meta tag only takes effect from the point the browser parses it; requests occurring prior to that point are not retroactively protected.

### Report-Only is not the way to test this directive

**upgrade-insecure-requests** has no effect in **Content-Security-Policy-Report-Only**. Therefore, you cannot just add the directive to Report-Only expecting the browser to upgrade URLs or emit corresponding upgrade reports.

To prepare for migration, use URL inventorying, Console, Network, CSP violation reporting applicable to other directives, and staging. After confirming HTTPS endpoints work, enable the enforcing directive in a test environment and then production.

## 11. HTTP-to-HTTPS migration workflow

A safe roadmap should combine inventorying, fixing source URLs, and using CSP as a transitional layer.

### Step 1: build a URL inventory

Find HTTP URLs across:

- HTML templates and components.
- Built CSS, Sass/Less, and dependency stylesheets.
- JavaScript, runtime configurations, and module loaders.
- CMS, databases, and user- or editor-created content.
- API responses, manifests, and CDN configurations.
- Redirects, iframes, and third-party integrations.

Initial repository search:

```bash
rg -n -i "http://" src public assets
```

This is only a preliminary scan. URLs can be dynamically concatenated, encoded, generated from databases, or inside built bundles. Check runtime and Network as well.

### Step 2: verify HTTPS endpoints

For each host, verify:

- DNS points to the right service.
- TLS certificate is valid and SAN matches the hostname.
- Resource path exists over HTTPS.
- Redirects do not revert to HTTP.
- CDN serves the right content type and cache behavior.
- API has a suitable CORS policy if cross-origin.
- Authentication and cookies work properly after switching schemes.

### Step 3: fix URLs at the source

Replace HTTP URLs with explicit HTTPS in templates, CSS, JavaScript, and databases. For same-origin URLs, consider relative URLs where appropriate. For external CDNs/APIs, use verified HTTPS hostnames.

Do not bulk-replace `http://` with `https://` without checking hosts and paths; some services may not yet support HTTPS or may use HTTP URLs with distinct meanings in data.

### Step 4: enable upgrade-insecure-requests in staging

Send the CSP header and test all features. Watch for certificate errors, 404s, CORS, CSP source restrictions, and incompatible dependencies.

### Step 5: enable in production and monitor

Once staging is stable, roll out on appropriate routes. Monitor Console, Network, frontend error monitoring, and relevant CSP reports. Identify owners of failing resources and fix them at the source.

### Step 6: eliminate remaining HTTP URLs

Once the inventory contains no HTTP URLs needing transitional support, remove the directive if migration needs are over. Maintain explicit HTTPS URLs, HSTS, and appropriate CSP source directives. If keeping the directive, document the rationale and owner so it does not become a permanent mask for bugs.

## 12. Practice: observing upgrade-insecure-requests

Practice on an HTTPS page and test hostnames you control. Use dummy data. Do not alter headers or attempt loading HTTP resources from third-party websites.

### 12.1. Prepare two endpoints

Prepare:

- An HTTPS page, e.g. **https://secure-lab.example.test/page.html**.
- A test resource host supporting HTTP and HTTPS, e.g. **assets-lab.example.test**.

The resource host must have a valid certificate for HTTPS so the upgrade test succeeds. To test failure cases, use a separate host without HTTPS or with an invalid certificate. Avoid using `localhost`/loopback if the browser treats it as potentially trustworthy and applies mixed-content exceptions.

### 12.2. Create a page with HTTP resources

Test page content:

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Upgrade insecure requests lab</title>
<h1>Mixed content lab</h1>
<img src="http://assets-lab.example.test/banner.png" alt="Lab image">
<script src="http://assets-lab.example.test/lab.js"></script>
<script>
  fetch('http://assets-lab.example.test/api/demo')
    .then((response) => response.text())
    .then((text) => console.log('API:', text))
    .catch((error) => console.error('Fetch failed:', error));
</script>
</html>
```

Replace example domains with your actual test hosts. Do not use scripts that perform sensitive actions.

### 12.3. Observe before enabling the directive

Serve the page over HTTPS without **upgrade-insecure-requests**. Open DevTools → **Network**, enable **Preserve log** and **Disable cache**, and reload the page.

Observe:

- HTTP script/fetch may be blocked by the browser as mixed content.
- The image may be auto-upgraded by the browser to HTTPS under modern behavior.
- Console displays mixed content warnings or errors.
- Blocked requests may not appear as sent HTTP requests on the server.

Record the request URL, initiator, and reason the browser blocked or upgraded it.

### 12.4. Enable upgrade-insecure-requests

On the page's HTTPS response, add:

```http
Content-Security-Policy: upgrade-insecure-requests
```

Reload. Observe HTTP URLs initiated by the document being tried over HTTPS. If the destination server supports TLS and the corresponding path, resources can load successfully. If the server lacks HTTPS, the upgraded request fails and should not fall back to HTTP.

### 12.5. Check APIs and CORS

For cross-origin fetch, verify the API returns appropriate CORS headers for the page's HTTPS origin. A request may have been upgraded to HTTPS yet still fail due to CORS. Check Console to distinguish mixed-content/TLS failures from CORS failures.

### 12.6. Check dynamic URLs and CSS

Add an image created via JavaScript and a background image in CSS using HTTP URLs. Enable the directive and inspect Network to confirm requests originating at runtime are also handled per policy.

### 12.7. Check navigation boundaries

Place a link to a test HTTP website and click to open it. Observe that this is top-level navigation; do not rely on **upgrade-insecure-requests** to guarantee the destination website is upgraded. Check HSTS or HTTPS redirects on the destination host itself.

### 12.8. Evidence to collect

| Evidence | What to confirm |
| --- | --- |
| Response header | The HTTPS page receives a CSP containing **upgrade-insecure-requests**. |
| Network URL | HTTP resource requests are attempted over HTTPS after enabling the directive. |
| Endpoint TLS | The target host serves resources over HTTPS with a valid certificate. |
| Failed upgrade | Hosts without HTTPS or with TLS errors cause resources to fail, without falling back to HTTP. |
| CORS | Cross-origin fetch was upgraded yet still requires valid CORS. |
| Dynamic URL/CSS | Requests created from JavaScript/CSS are also inspected in Network. |
| Top-level navigation | Outbound links are not treated as protected by the directive like subresources. |

## 13. Common errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Script still fails to load | HTTPS endpoint does not exist or certificate error | Open HTTPS URL directly and inspect Network/TLS error. |
| Images disappear after enabling directive | Browser upgrades URL but HTTPS server returns 404/403 | Check path, host, content type, and redirects. |
| Fetch still fails after upgrade | CORS does not allow the page's origin to read the response | Check ACAO, credentials, and preflight. |
| CSP still blocks request | Source list in **img-src**, **script-src**, or **connect-src** disallows the host | Fix the relevant source directive; do not broaden all of **default-src**. |
| Some URLs remain HTTP | URLs are dynamically concatenated or loaded from database/CMS | Check runtime, API responses, and stored data. |
| Thinking directive upgrades every link | Confusing subresource requests with top-level navigation | Inspect links and HSTS/redirects on the destination host. |
| Header has no effect | CSP header overwritten by proxy or sent on wrong response | Verify final document response in Network. |
| Using Report-Only to test upgrading | Directive has no effect in Report-Only | Test enforcement in controlled staging. |
| Turning on and leaving permanently | Old HTTP URLs remain, masking dependency bugs | Fix URLs at the source and set criteria for removing the directive. |

## 14. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Inventory | Searched for HTTP URLs in HTML, CSS, JS, CMS, and APIs? | List of hosts/paths and owners exists. |
| HTTPS endpoints | Does each host have a valid TLS certificate and route? | HTTPS loads expected resources with no HTTP redirects. |
| CSP header | Is the directive present on the right document responses? | Network confirms the policy is received by browsers. |
| Source policy | Do upgraded requests satisfy CSP source directives? | **script-src**, **img-src**, **connect-src** declared as needed. |
| CORS | Do cross-origin APIs allow the HTTPS origin to read responses? | Valid CORS and credential policies. |
| Redirects | Does any redirect chain revert to HTTP? | Redirect chains use only HTTPS. |
| Dynamic URLs | Do CMS/API/runtime still generate HTTP URLs? | Source data fixed or validated. |
| Third parties | Do CDNs/widgets reliably support HTTPS? | Vendor commitment and testing verified. |
| HSTS | Do hostnames have appropriate HSTS? | HSTS deployed independently per hostname scope. |
| Report-Only | Are the directive's limits in Report-Only understood? | Do not rely on Report-Only to upgrade requests. |
| Monitoring | Are mixed-content, TLS, CORS, and CSP errors tracked? | Errors categorized by root cause. |
| Cleanup | When to remove the transitional directive? | HTTP URLs eliminated from source code and data. |

## 15. Self-check questions

1. What is mixed content, and why can an HTTPS page still be affected by HTTP resources?
2. Why is an HTTP script more dangerous than a replaced HTTP image?
3. How do modern browsers typically handle HTTP images/audio/video differently from HTTP scripts and fetch?
4. At what stage does **upgrade-insecure-requests** alter a request?
5. If the destination server does not support HTTPS, does the browser fall back to HTTP? Why?
6. Why is an HTTP-to-HTTPS redirect not equivalent to upgrading the URL before sending the request?
7. How does **upgrade-insecure-requests** differ from HSTS in scope and policy persistence?
8. Why can a request already upgraded to HTTPS still fail due to CSP or CORS?
9. Why shouldn't Report-Only be used to test the upgrading effect of this directive?
10. How do you find HTTP URLs originating from CSS, JavaScript, CMS, and APIs rather than just searching strings in HTML?

**Completion criteria:** learners can explain mixed content and browser behavior, enable CSP **upgrade-insecure-requests** properly, verify requests are upgraded before sending, distinguish TLS errors from CSP/CORS, understand limitations regarding top-level navigation and HSTS, and plan the elimination of HTTP URLs from application code and data.
