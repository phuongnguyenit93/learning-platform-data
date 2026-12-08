# Mixed content blocking

**Mixed content** occurs when a page is loaded securely over **HTTPS** yet requests resources or content over unencrypted **HTTP**. For example, an application's HTTPS page loads JavaScript from a CDN over HTTP, loads images over HTTP, or calls an API using fetch to an HTTP endpoint. The main page's connection is protected, while part of its content travels over an unencrypted connection and can be read or modified by an on-path third party.

Modern browsers actively **block mixed content capable of executing or altering page behavior**. Certain content types such as images, audio, and video may be automatically upgraded from HTTP to HTTPS; if the HTTPS endpoint does not work, the browser will block loading. These mechanisms protect the integrity of an HTTPS page, but cannot automatically fix an HTTP endpoint that lacks HTTPS.

This lesson belongs to the **Mixed content** chapter in the **Browser Security** (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`) module. It analyzes the boundaries between the browser, origin, cookies, and web applications, focusing on mixed content classification, how browsers block/upgrade requests, CSP `upgrade-insecure-requests`, HSTS, and verification using DevTools.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain mixed content and the risks when an HTTPS page loads HTTP content.
2. Distinguish **blockable mixed content** from content that can be automatically upgraded (upgradable/optionally blockable).
3. Identify scripts, stylesheets, iframes, fonts, fetch/XHR, WebSockets, and media across handling groups.
4. Explain browser auto-upgrading of images/audio/video and what happens when the HTTPS endpoint does not exist.
5. Analyze the impact of redirects from HTTPS to HTTP.
6. Configure CSP `upgrade-insecure-requests` and understand its limitations.
7. Distinguish `upgrade-insecure-requests`, HSTS, and the legacy directive `block-all-mixed-content`.
8. Distinguish mixed content from insecure form submission, insecure navigation, and mixed downloads.
9. Use DevTools and a Node.js lab with an HTTPS page and an HTTP resource server to test browser behavior.

## 2. How does mixed content arise?

HTTPS protects data between the browser and the server using TLS. The browser verifies the server certificate and encrypts data in transit. However, HTTPS on the main page does not automatically make every subrequest secure.

Example:

~~~html
<!-- Page is loaded over HTTPS -->
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/banner.png" alt="Banner">
<iframe src="http://legacy.example.net/widget"></iframe>
~~~

If an attacker can intercept the HTTP connection of a subresource, they can replace the returned content. With JavaScript, modified code can run in the origin context of the HTTPS page and possess the privileges corresponding to that page. With stylesheets, an attacker can alter the UI, overlay buttons, or fabricate content. With iframes, the browser can display an insecure document inside a secure page.

### 2.1. Request flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as HTTPS app
    participant H as HTTP resource host
    U->>B: Open HTTPS page
    B->>S: GET / (TLS)
    S-->>B: HTTPS HTML with HTTP resource URLs
    B->>B: Classify mixed content
    alt Blockable content
        B-->>U: Block HTTP request
    else Upgradable content
        B->>B: Upgrade URL from http to https
        B->>H: GET resource over HTTPS
        alt HTTPS endpoint works
            H-->>B: Resource over TLS
        else HTTPS endpoint fails
            B-->>U: Resource load fails
        end
    end
~~~

The main page can still render even if some resources are blocked. Therefore, users may only see blank images, non-functioning widgets, or missing UI sections; the Console and Network panels reveal the root cause.

### 2.2. What can an attacker do?

- Modify JavaScript loaded over HTTP to execute code in the HTTPS page.
- Replace stylesheets to spoof buttons, forms, or payment information.
- Replace images/logos with phishing content.
- Modify unencrypted API responses to falsify displayed data.
- Tamper with iframe or third-party widget content.
- Observe unencrypted HTTP request data and responses.

For active resources such as scripts, the risk is especially high: once loaded and executed, the script can operate with the privileges of the containing page. Do not treat an HTTP script as "just a static file."

## 3. Two groups of mixed content in browsers

Older documentation typically calls the two groups **active mixed content** and **passive mixed content**. In modern classification, common terms are **blockable mixed content** and **upgradable/optionally blockable content**. Browsers may update handling according to standards and risk levels; the following tables describe common behavior in modern browsers.

### 3.1. Blockable mixed content

These are resource types capable of executing code, changing page behavior, or creating another document context. Browsers typically block them when an HTTPS page requests them over HTTP.

| Resource type | Example | Common handling |
| --- | --- | --- |
| JavaScript | `script src` over HTTP | Block |
| Stylesheet | `link rel=stylesheet` over HTTP | Block |
| Iframe/frame | `iframe src` over HTTP | Block |
| Fetch/XHR | `fetch` or `XMLHttpRequest` to HTTP | Block before CORS can allow reading |
| Font | `@font-face` loading fonts over HTTP | Block |
| Worker | Worker script over HTTP | Block |
| Object/embed | Plugin or object content over HTTP | Block |
| Unencrypted WebSocket | `ws://` from an HTTPS page | Browser blocks; use `wss://` |

Do not try to "allow" these requests by relaxing CORS. CORS does not turn an HTTP connection into TLS and does not override mixed content blocking.

### 3.2. Upgradable content

Certain resource types less likely to execute code directly are typically upgraded automatically by browsers from HTTP to HTTPS before loading.

| Resource type | Example | Common handling |
| --- | --- | --- |
| Image | `img src` over HTTP | Auto-upgrade |
| CSS image | `background-image` with HTTP URL | Usually upgraded |
| Audio | `audio src` over HTTP | Auto-upgrade |
| Video | `video src` over HTTP | Auto-upgrade |

If the resource has an HTTPS version and that endpoint works, the browser loads the HTTPS version. If HTTPS is unavailable, the TLS connection fails and the resource does not display. The browser should not silently fall back to HTTP because that would reintroduce mixed content risk.

Certain edge cases—for example, URLs using IP literals or hosts the browser considers potentially trustworthy such as loopback/localhost—have special rules. Do not use local environment exceptions to conclude that HTTP resources in production are safe.

### 3.3. Do not let the name "passive" underestimate the risk

Images do not execute JavaScript in normal contexts, yet they can still:

- Spoof logos, QR codes, notices, or monetary amounts.
- Track users via requests to external servers.
- Leak metadata about the page being visited.
- Distort content or workflows that users rely on to make decisions.

Therefore, upgradable does not mean "safe to keep using HTTP." It is merely how browsers mitigate risk while applications are migrating.

## 4. What happens when a browser blocks or upgrades?

### 4.1. Blockable request is blocked

Example:

~~~html
<script src="http://cdn.example.net/app.js"></script>
<link rel="stylesheet" href="http://cdn.example.net/site.css">
<iframe src="http://legacy.example.net/embed"></iframe>
~~~

The HTTPS page still renders, but the browser blocks the HTTP resources. JavaScript does not run, CSS is not applied, and the iframe is not displayed. The Console usually shows a Mixed Content message indicating that the insecure URL was blocked.

### 4.2. Upgradable request is upgraded

Example:

~~~html
<img src="http://images.example.net/logo.png" alt="Logo">
~~~

The browser can rewrite the request to:

~~~text
https://images.example.net/logo.png
~~~

If the HTTPS endpoint returns a valid image, the image displays. If the endpoint only serves HTTP, the browser reports an image load failure after upgrading. Fix the source URL or configure an actual HTTPS endpoint.

### 4.3. Redirects from HTTPS to HTTP

An initial URL may look secure:

~~~text
https://cdn.example.net/library.js
~~~

yet the server returns a redirect to:

~~~http
Location: http://legacy.example.net/library.js
~~~

The browser evaluates the final destination and request type. If the redirect chain leads the resource back to HTTP, the request can be blocked as mixed content. Therefore, when debugging, inspect the entire redirect chain in the Network panel, not only the initial URL written in HTML.

Do not use HTTP redirects as a "compatibility" mechanism for HTTPS URLs. Fix CDN, proxy, or endpoint configurations so the loading chain always ends in HTTPS.

## 5. Mixed content is not the same as every HTTP navigation

Mixed content primarily refers to requests from a secure-context document to insecure resources. Certain cases involve HTTP but have separate handling mechanisms.

| Case | Typical mixed subresource? | Handling |
| --- | --- | --- |
| HTTPS page loads HTTP script | Yes | Block |
| HTTPS page loads HTTP image | Yes | Usually auto-upgrade; block if HTTPS fails |
| HTTPS page calls HTTP fetch/XHR | Yes | Block |
| User clicks a link from HTTPS to HTTP | Not typical subresource mixed content | Insecure navigation/downgrade; migrate link to HTTPS |
| HTTPS form submits data to HTTP action | Form downgrade flow, with its own risks | Do not send sensitive data; browser may warn, do not rely on warnings as a control |
| HTTPS page downloads a file over HTTP | Insecure/mixed download, handled separately | Browser may warn or block depending on file type and version |
| HTTPS page connects to `ws://` | Insecure WebSocket connection | Use `wss://` |

### 5.1. Form submission to HTTP

Example:

~~~html
<form action="http://legacy.example.net/submit" method="post">
  <input name="email">
  <button type="submit">Submit</button>
</form>
~~~

The page is loaded over HTTPS, yet form data is sent to HTTP. This is a **dangerous downgrade**: data can be read or altered in transit. Warning/blocking behavior depends on the browser and context; do not rely on the browser to protect the data.

Point `action` to an HTTPS endpoint, check server-side redirects, and never send passwords, tokens, or personal data over HTTP.

### 5.2. Insecure downloads

An HTTPS page may link to a file downloaded over HTTP. This is an insecure download risk and should not be conflated with script/image mixed subresource classification. Modern browsers may warn or block certain file types, especially executables. Serve files over HTTPS and configure appropriate `Content-Disposition`/`Content-Type` headers.

### 5.3. Top-level navigation

A user clicking an HTTP link does not mean the browser is loading an HTTP subresource into the HTTPS document. It is a navigation to an insecure page. Even though it does not share the same mixed content blocking mechanism, applications should still use HTTPS for all links, redirects, and callbacks.

## 6. CSP upgrade-insecure-requests

**upgrade-insecure-requests** is a CSP directive instructing the browser to upgrade insecure URLs initiated by the document from HTTP to HTTPS before issuing requests.

Response header example:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

If the HTML contains:

~~~html
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/logo.png" alt="Logo">
~~~

the browser will attempt to load the corresponding URLs over HTTPS. This directive is helpful when an application has many legacy URLs and needs a transitional step while updating templates, CMS, or database records.

### 6.1. What this directive does

- Rewrites insecure request URLs to HTTPS before loading.
- Helps reduce mixed content from leftover HTTP URLs in HTML/CSS.
- Applies to requests initiated by the document within the CSP scope.
- Can assist migration when all content cannot be updated immediately.

### 6.2. What this directive does not do

- Does not create TLS certificates for HTTP servers.
- Does not guarantee that the upgraded host/port actually serves HTTPS.
- Does not fix misconfigured redirects on CDNs or servers.
- Does not make third-party HTTP endpoints trustworthy.
- Does not replace fixing URLs in code, templates, databases, and configuration.
- Is not a substitute for HTTPS on user-clicked navigation or form submissions.

If the HTTPS endpoint does not exist, the upgraded request fails. The browser should not fall back to HTTP. Therefore, enable the directive only after verifying the relevant hosts and ports.

### 6.3. Example combined policy

~~~http
Content-Security-Policy: default-src 'self'; upgrade-insecure-requests; object-src 'none'; base-uri 'self'
~~~

Other directives still need to be designed for the application. `upgrade-insecure-requests` is not a resource source allowlist and does not replace `script-src`, `img-src`, `connect-src`, or other CSP directives.

### 6.4. Meta tag

CSP can be declared via a meta tag for certain directives, but response header configuration is preferred for early and consistent enforcement. If using meta:

~~~html
<meta http-equiv="Content-Security-Policy" content="upgrade-insecure-requests">
~~~

The meta tag must appear before elements that initiate requests. For production applications, configure the HTTP response header on the server, reverse proxy, or CDN.

## 7. block-all-mixed-content is obsolete

Previously, some websites used:

~~~http
Content-Security-Policy: block-all-mixed-content
~~~

This directive instructed the browser to block all mixed content, including types that could previously load. However, modern browsers already automatically block dangerous types and upgrade upgradable types by default. `block-all-mixed-content` is obsolete and no longer needs to be added to modern CSPs.

Do not use it as a way to "enable protection" instead of:

- Fixing all HTTP URLs to HTTPS.
- Configuring `upgrade-insecure-requests` when migration requires it.
- Auditing third-party resources and redirect chains.
- Monitoring Mixed Content in DevTools.

## 8. How does HSTS differ from upgrade-insecure-requests?

**HTTP Strict Transport Security (HSTS)** is a response header instructing the browser to access that host only over HTTPS for the declared duration.

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

| Criterion | CSP upgrade-insecure-requests | HSTS |
| --- | --- | --- |
| Scope | Insecure requests initiated by the document applying the CSP | Host that sent HSTS, and subdomain scope if `includeSubDomains` is present |
| Goal | Upgrade HTTP URLs in page content/requests to HTTPS | Force browser to access the host over HTTPS |
| Configuration | CSP directive in the document's response | `Strict-Transport-Security` HTTP response header from the host over HTTPS |
| Subdomains | Depends on upgraded URLs and resources requested by the page | Can apply to subdomains via `includeSubDomains` |
| Broken HTTPS endpoint | Upgraded request fails | Browser does not fall back to HTTP while HSTS is active |
| Interchangeable? | No | No |

HSTS should be deployed when the host and scoped subdomains are HTTPS-ready. `includeSubDomains` can affect legacy services; inventory before enabling. Preload is a separate mechanism with its own requirements and registration process, not merely adding a directive to a header.

`upgrade-insecure-requests` handles HTTP URLs requested by the page; HSTS remembers the HTTPS policy for the host. Both can be used together, provided the scope and impact of each mechanism are understood.

## 9. How to fix mixed content in applications

### 9.1. Fix source URLs to HTTPS

Before:

~~~html
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/logo.png" alt="Logo">
~~~

After:

~~~html
<script src="https://cdn.example.net/app.js"></script>
<img src="https://images.example.net/logo.png" alt="Logo">
~~~

Only change the scheme when the endpoint actually supports HTTPS and has a valid certificate. Do not blindly replace `http` with `https` if the host or port does not serve TLS.

### 9.2. Use relative URLs when resources are same-origin

If resources are served from the application itself:

~~~html
<script src="/assets/app.js"></script>
<link rel="stylesheet" href="/assets/site.css">
~~~

Relative URLs inherit the scheme of the current page. When the page runs over HTTPS, the browser requests resources over HTTPS.

Avoid protocol-relative URLs like `//cdn.example.net/app.js` if the policy and endpoint are unclear. They inherit the current scheme, yet still depend on an external host and can obscure resource origins during code review.

### 9.3. Fix CSS and JavaScript that dynamically generate URLs

Also search for URLs in:

- CSS `url(http://...)`, `@import`.
- JavaScript assigning `img.src`, `script.src`, `iframe.src`.
- Fetch/XHR/WebSocket.
- Runtime config, CMS, databases, and feature flags.
- URLs generated from API responses or environment variables.

Do not only search for `http://` in HTML templates. A URL can be constructed at runtime or returned via an API.

### 9.4. Fix endpoints and redirects

If a host only supports HTTP:

1. Configure a valid TLS certificate for the host.
2. Enable an HTTPS listener on the proper host/port.
3. Migrate CDN, reverse proxy, and origin routing to HTTPS.
4. Fix redirects so they do not return to HTTP.
5. Update URLs in the application and stored data.
6. Check caches and service workers to purge legacy URLs.

If a third party does not yet support HTTPS, do not embed that HTTP resource into an HTTPS page. Request an HTTPS endpoint, switch providers, or design a controlled server-side proxy with its own risk assessment.

## 10. Checking mixed content in DevTools

### 10.1. Console

Open DevTools → Console and reload the page. The browser typically displays a message containing:

- The HTTPS page URL.
- The requested HTTP resource URL.
- The type of content blocked or auto-upgraded.
- The reason loading failed if the HTTPS endpoint did not respond properly.

Do not look only at the first error line. A single resource can redirect across multiple hosts or be generated by another script.

### 10.2. Network

In DevTools → Network:

1. Enable Preserve log if the page redirects.
2. Reload the page.
3. Filter by `blocked`, `mixed`, `http`, or resource type.
4. Inspect Request URL, Status, Initiator, and redirect chain.
5. For upgraded images, check whether the final URL is HTTPS.
6. For blocked requests, identify the source in the Initiator or call stack.

A request may appear as `blocked:mixed-content` or an equivalent message depending on the browser. Auto-upgraded requests may appear under HTTPS and then fail due to TLS/connection issues; distinguish mixed content errors from certificate or endpoint errors.

### 10.3. Security panel and headers

Check:

- Is the main page loaded over HTTPS?
- Is the TLS certificate valid?
- Does the response include CSP `upgrade-insecure-requests`?
- Does the host have HSTS?
- Do subresources redirect back to HTTP?
- Does any endpoint use a custom HTTP port?

## 11. Practice: reproducing mixed content with Node.js

This lab uses **Node.js 18 or newer** and `mkcert` to create locally trusted certificates. Use two `.test` hostnames so the browser does not treat them as loopback/localhost, avoiding localhost secure-context exceptions that would skew results.

The lab creates:

- `https://app.test:8443`: main HTTPS page.
- `http://assets.test:8080`: insecure HTTP resources.
- `https://assets.test:8443`: valid HTTPS endpoint for comparing the fix.

The test page has three modes:

| Route | Behavior |
| --- | --- |
| `/default` | HTTPS page requests script, image, and fetch over HTTP |
| `/upgrade` | Same content, but with CSP `upgrade-insecure-requests` |
| `/fixed` | Uses the resource server's actual HTTPS URLs |

### 11.1. Prepare hostnames and certificates

Add the following line to your OS hosts file (administrator privileges required):

~~~text
127.0.0.1 app.test assets.test
~~~

Install `mkcert` following your OS instructions, then run in the lab directory:

~~~bash
mkcert -install
mkcert -cert-file cert.pem -key-file key.pem app.test assets.test
~~~

`mkcert -install` adds the local CA to the machine's trust store. Only use these certificates for testing environments. Do not use or distribute the lab's private key in production.

### 11.2. Create mixed-content-lab.mjs

~~~js
import { createServer as createHttpServer } from 'node:http';
import { createServer as createHttpsServer } from 'node:https';
import { readFileSync } from 'node:fs';

const tls = {
  cert: readFileSync('./cert.pem'),
  key: readFileSync('./key.pem'),
};

function page(assetBase) {
  return [
    '<!doctype html>',
    '<html lang="vi"><head><meta charset="utf-8">',
    '<title>Mixed content lab</title></head><body>',
    '<h1>Mixed content blocking</h1>',
    '<p>Image: <img id="probe-image" alt="Test image resource"></p>',
    '<p id="script-status">Script has not run.</p>',
    '<p id="fetch-status">Fetch has not completed.</p>',
    '<p><a href="/default">Default</a> | ',
    '<a href="/upgrade">upgrade-insecure-requests</a> | ',
    '<a href="/fixed">HTTPS URLs</a></p>',
    '<script src="' + assetBase + '/blocked.js"></script>',
    '<script>',
    "document.querySelector('#probe-image').src = " +
      "JSON_ASSET_IMAGE_PLACEHOLDER;",
    'fetch(JSON_ASSET_DATA_PLACEHOLDER)',
    "  .then((response) => response.json())",
    "  .then((data) => { document.querySelector('#fetch-status').textContent = data.message; })",
    "  .catch(() => { document.querySelector('#fetch-status').textContent = 'Fetch failed or blocked by browser.'; });",
    '</script>',
    '</body></html>',
  ].join('\n')
    .replace('JSON_ASSET_IMAGE_PLACEHOLDER', JSON.stringify(assetBase + '/image.svg'))
    .replace('JSON_ASSET_DATA_PLACEHOLDER', JSON.stringify(assetBase + '/data.json'));
}

function assetResponse(req, res) {
  const path = new URL(req.url, 'https://assets.test:8443').pathname;
  const headers = {
    'Cache-Control': 'no-store',
    'Access-Control-Allow-Origin': 'https://app.test:8443',
  };

  if (path === '/image.svg') {
    res.writeHead(200, {
      ...headers,
      'Content-Type': 'image/svg+xml; charset=utf-8',
    });
    res.end(
      '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="80">' +
      '<rect width="100%" height="100%" fill="#d9f0dc"/>' +
      '<text x="12" y="48" font-size="22">HTTPS image loaded</text></svg>'
    );
    return;
  }

  if (path === '/blocked.js') {
    res.writeHead(200, {
      ...headers,
      'Content-Type': 'text/javascript; charset=utf-8',
    });
    res.end(
      "document.querySelector('#script-status').textContent =" +
      "'External script loaded over HTTPS';"
    );
    return;
  }

  if (path === '/data.json') {
    res.writeHead(200, {
      ...headers,
      'Content-Type': 'application/json; charset=utf-8',
    });
    res.end(JSON.stringify({ message: 'HTTPS fetch succeeded.' }));
    return;
  }

  res.writeHead(404);
  res.end('Not found');
}

createHttpServer((req, res) => {
  assetResponse(req, res);
}).listen(8080, () => {
  console.log('HTTP assets: http://assets.test:8080');
});

createHttpsServer(tls, (req, res) => {
  const url = new URL(req.url, 'https://app.test:8443');

  if (url.pathname === '/image.svg' ||
      url.pathname === '/blocked.js' ||
      url.pathname === '/data.json') {
    assetResponse(req, res);
    return;
  }

  const route = ['/', '/default'].includes(url.pathname)
    ? 'default'
    : url.pathname.slice(1);

  if (!['default', 'upgrade', 'fixed'].includes(route)) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const assetBase = route === 'fixed'
    ? 'https://assets.test:8443'
    : 'http://assets.test:8080';

  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  };

  if (route === 'upgrade') {
    headers['Content-Security-Policy'] = 'upgrade-insecure-requests';
  }

  res.writeHead(200, headers);
  res.end(page(assetBase));
}).listen(8443, () => {
  console.log('HTTPS app: https://app.test:8443');
  console.log('HTTPS assets: https://assets.test:8443');
});
~~~

The HTTPS server serves both the app page and the HTTPS resources based on hostname/port. The HTTP server only serves resources on port 8080. When the browser upgrades a URL with port 8080 to HTTPS, there is no TLS listener on that port so the request will fail; this is how the lab demonstrates that auto-upgrade does not create an HTTPS endpoint on behalf of the server.

### 11.3. Run the lab

~~~bash
node mixed-content-lab.mjs
~~~

Open `https://app.test:8443/default`:

1. The browser loads the main page over HTTPS.
2. The script from `http://assets.test:8080/blocked.js` is blocked as blockable mixed content.
3. The HTTP image may be automatically upgraded to `https://assets.test:8080/image.svg`; because port 8080 has no TLS listener, the image fails to load.
4. The HTTP fetch is blocked as mixed content before CORS can allow JavaScript to read the response.
5. Open DevTools → Console and Network to inspect each request.

### 11.4. Test upgrade-insecure-requests

Open `https://app.test:8443/upgrade`.

The response contains:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

HTTP URLs initiated by the page are upgraded before loading. In the lab, they still fail because TLS is not served on port 8080. This is the expected result: the directive upgrades URLs; it does not fix server configuration.

### 11.5. Test fixed HTTPS URLs

Open `https://app.test:8443/fixed`.

The page uses `https://assets.test:8443`:

- The HTTPS image loads.
- The HTTPS script runs and updates the status.
- The HTTPS fetch succeeds because the resource server returns an appropriate `Access-Control-Allow-Origin`.

This shows that the sustainable fix is to provide a genuine HTTPS endpoint and update URLs in the application. CSP upgrade can assist migration, but does not replace fixing the endpoint.

### 11.6. Lab limitations

- The lab requires `mkcert` and hosts file edits; certificates are for local development only.
- The lab uses custom ports to illustrate that upgraded URLs can fail when no HTTPS listener exists on the corresponding port.
- Auto-upgrade results and Console messages may differ across browsers/versions.
- Do not use `localhost` or loopback addresses for HTTP resource URLs in the primary test because browsers may treat them as potentially trustworthy.
- Do not put real accounts, cookies, or data into the lab.

## 12. Project mixed content remediation checklist

1. **Identify source pages:** check all HTTPS routes and relevant response headers.
2. **Locate HTTP URLs:** search HTML, CSS, JavaScript, databases, CMS, configs, API responses, and redirects.
3. **Classify resources:** script/style/iframe/fetch/font/worker/WebSocket vs image/audio/video.
4. **Inspect redirects:** trace the final URL and actual port.
5. **Fix endpoints:** ensure hosts and ports serve HTTPS with valid certificates.
6. **Update URLs:** use HTTPS or relative URLs for same-origin resources.
7. **Use CSP migration intentionally:** consider `upgrade-insecure-requests` after inventorying endpoints.
8. **Do not rely on obsolete directives:** do not use `block-all-mixed-content` as the primary defense.
9. **Distinguish other risks:** HTTP forms, insecure navigation, and mixed downloads must be reviewed separately.
10. **Check CORS:** only after requests pass mixed content/TLS; CORS does not make HTTP secure.
11. **Check HSTS:** deploy per host/subdomain scope that is HTTPS-ready.
12. **Test in browsers:** inspect Console, Network, Initiator, redirect chains, and TLS errors.
13. **Monitor after deploy:** check error pages, stale caches, service workers, and third-party-provided resources.

## 13. Pitfalls to avoid

| Misconception | Correct understanding |
| --- | --- |
| "The main page is HTTPS so all resources are safe." | HTTP resources can still be read or modified in transit. |
| "Browsers block all mixed content identically." | Scripts/styles/iframes/fetch are usually blocked; images/audio/video may be auto-upgraded. |
| "If an image is auto-upgraded, the HTTP endpoint is safe." | The browser tries HTTPS; if the HTTPS endpoint does not exist, the image will fail. |
| "If CORS allows it, mixed content loads." | Mixed content blocking occurs independently; CORS does not turn HTTP into HTTPS. |
| "`upgrade-insecure-requests` creates TLS for the server." | The directive only rewrites URLs; the server must actually serve HTTPS. |
| "`block-all-mixed-content` is the modern protection." | The directive is obsolete; modern browsers block/upgrade automatically by classification. |
| "A URL starting with HTTPS definitely has no mixed content." | The server may redirect to HTTP; inspect the redirect chain. |
| "Clicked HTTP links are the same category as HTTP scripts." | Top-level navigation, form downgrades, and insecure downloads have separate mechanisms. |
| "`localhost` works over HTTP, so production will too." | Loopback may be treated as potentially trustworthy; do not generalize this exception. |
| "Only searching HTML for `http://` is enough." | URLs can reside in CSS, JavaScript, API responses, databases, CMS, or redirects. |
| "HSTS and `upgrade-insecure-requests` are interchangeable." | HSTS applies per host; the CSP directive upgrades requests initiated by the document. |

## 14. Self-assessment questions

**Question 1.** What is mixed content?

**Suggested answer:** It is when an HTTPS document loads insecure resources or content over HTTP, leaving part of the page unprotected by TLS.

**Question 2.** Why are HTTP scripts typically blocked while HTTP images may be upgraded?

**Suggested answer:** Scripts can execute code within the page's origin, posing high risk; images belong to content types whose URLs browsers can auto-upgrade to HTTPS under upgradable content rules.

**Question 3.** What happens if an HTTP image is upgraded to HTTPS but the server does not support TLS?

**Suggested answer:** The HTTPS request fails and the image does not load; the browser does not fall back to HTTP to avoid mixed content.

**Question 4.** What problem does `upgrade-insecure-requests` solve and what are its limits?

**Suggested answer:** It rewrites HTTP URLs in requests initiated by the document to HTTPS; it does not create certificates or fix endpoints that lack TLS support.

**Question 5.** Why does CORS not replace mixed content blocking?

**Suggested answer:** CORS determines whether JavaScript may read a cross-origin response; mixed content controls whether a secure document may load an insecure resource.

**Question 6.** How does HSTS differ from CSP `upgrade-insecure-requests`?

**Suggested answer:** HSTS remembers the HTTPS requirement for a host; the CSP directive upgrades insecure URLs in requests initiated by the document applying the policy.

**Question 7.** Why is it necessary to inspect the redirect chain when debugging mixed content?

**Suggested answer:** The initial URL may be HTTPS while the server redirects to HTTP; the browser evaluates the final destination and may block the request.

## References

- W3C — [Mixed Content](https://www.w3.org/TR/mixed-content/).
- MDN — [Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).
- MDN — [Content-Security-Policy: upgrade-insecure-requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/upgrade-insecure-requests).
- MDN — [Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security).
- OWASP — [Transport Layer Protection Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Protection_Cheat_Sheet.html).
- Chrome for Developers — [Mixed content](https://developer.chrome.com/blog/mixed-content/).
