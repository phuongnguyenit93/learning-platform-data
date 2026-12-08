# HTTP image

> **Chapter:** Mixed content  
> **Topic:** HTTP image  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyze the security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and real-world behavior verification.

## Learning objectives

After this lesson, you will be able to:

1. Explain why an image loaded over HTTP inside an HTTPS page is mixed content.
2. Distinguish image mixed content from active content types such as scripts, stylesheets, iframes, and Fetch/XHR.
3. Describe how modern browsers auto-upgrade image URLs from HTTP to HTTPS and what happens when the HTTPS endpoint does not serve the image.
4. Inspect images declared via `img`, `srcset`, `picture`, CSS, and JavaScript.
5. Distinguish browser auto-upgrade, CSP `upgrade-insecure-requests`, and HSTS.
6. Diagnose broken image errors using DevTools and Network.
7. Practice testing mixed content using a local lab with two hostnames and a trusted TLS certificate.

## 1. What is an HTTP image in an HTTPS page?

A web page loaded over HTTPS has an encrypted and authenticated connection channel to the page's origin. However, if the page's HTML references an image over HTTP, the browser must load the image over a connection without TLS:

```html
<!doctype html>
<html lang="vi">
<body>
  <h1>Secure page</h1>
  <img src="http://images.example.test/banner.jpg" alt="Banner">
</body>
</html>
```

Suppose the page is opened at `https://shop.example.test`, while the image is fetched from `http://images.example.test/banner.jpg`. This is a mixed content request: the document is protected by HTTPS, yet one of its resources is requested over HTTP.

HTTP does not guarantee confidentiality or integrity in transit. A party capable of intercepting network traffic can observe the request, alter the image bytes, or swap the image for different content before the browser receives it. Replacing images can cause brand spoofing, altered visual instructions, misinformation, or visitor tracking.

Images typically do not execute JavaScript in the page's context when loaded via `img`, yet they still carry risks regarding privacy, integrity, and what users see. Furthermore, uncontrolled image URLs can be used to track views or leak request metadata.

## 2. How do browsers handle HTTP images?

Previously, images, audio, and video were commonly called **passive/optionally blockable mixed content** because they cannot control the document the way scripts do. That classification does not mean modern browsers always allow loading them over HTTP.

Modern browsers typically **auto-upgrade** image resource requests from HTTP to HTTPS before loading. Example:

```text
Page:          https://shop.example.test
HTML declares: http://images.example.test/banner.jpg
Request upgraded to:
               https://images.example.test/banner.jpg
```

If the image server supports HTTPS and returns a valid resource, the image can display without immediately changing the HTML. If the HTTPS endpoint does not exist, the certificate is invalid, the TLS connection fails, or the HTTPS path does not serve the resource, the browser blocks the request. The browser should not downgrade back to HTTP to load the image.

Detailed behavior may differ by browser, version, request type, and policy configuration. Therefore, test actual requests across your product's browser matrix. The sustainable fix remains switching source URLs to HTTPS and ensuring the image server serves TLS properly.

### 2.1. Images are upgradeable content

Direct image example:

```html
<img src="http://cdn.example.test/product.jpg" alt="Product">
```

Responsive image example:

```html
<picture>
  <source
    media="(min-width: 900px)"
    srcset="http://cdn.example.test/large.webp">
  <img
    src="http://cdn.example.test/small.jpg"
    srcset="http://cdn.example.test/small-2x.jpg 2x"
    alt="Product image">
</picture>
```

The browser picks an appropriate candidate from `src`, `srcset`, or `source` inside `picture`, and then applies mixed-content handling to the chosen URL. Fixing only `src` while forgetting `srcset` can leave some devices still generating HTTP requests.

CSS images must also be checked:

```css
.hero {
  background-image: url("http://cdn.example.test/hero.jpg");
}
```

And images created with JavaScript:

```js
const image = new Image();
image.src = 'http://cdn.example.test/avatar.png';
document.querySelector('#avatar').replaceWith(image);
```

Do not audit only `img` tags in HTML. URLs can be assembled from CSS, component frameworks, API responses, CMS, or code running after page load.

### 2.2. Not all HTTP requests are handled like images

Scripts, stylesheets, iframes, fonts, and Fetch/XHR requests generally belong to the blocked mixed content group. Browsers cannot by default upgrade and permit all active requests the way they do images.

| Resource type | Example | Common behavior on an HTTPS page |
|---|---|---|
| Image | `img src` HTTP | Modern browsers typically auto-upgrade to HTTPS; if HTTPS load fails, request is blocked |
| CSS background image | HTTP url | Treated as an image request and usually upgraded |
| Audio/video | `audio`, `video` HTTP | May be auto-upgraded by browsers; verify per browser |
| JavaScript | `script src` HTTP | Active mixed content, usually blocked |
| Stylesheet | `link rel=stylesheet` HTTP | Usually blocked |
| Font | `font-face` from HTTP | Usually blocked |
| Iframe | `iframe src` HTTP | Usually blocked inside an HTTPS page |
| Fetch/XHR | HTTP `fetch` | Blocked as mixed content |

Therefore, you cannot use the fact that an image still displays to conclude that other HTTP resources are also safe or upgraded in the same way.

## 3. What happens when the HTTPS image endpoint does not work?

The browser can upgrade an HTTP image URL to HTTPS, but it cannot guarantee the target server has valid TLS configured.

Common scenarios:

1. **Not listening on HTTPS:** the host only opens an HTTP port and does not serve TLS on the HTTPS endpoint.
2. **Invalid certificate:** expired certificate, mismatched hostname, incomplete chain, or untrusted CA.
3. **HTTPS path does not exist:** the HTTPS server works, but the image path is only configured on the HTTP virtual host.
4. **Redirect back to HTTP:** the HTTPS endpoint returns a redirect to an HTTP URL; the browser continues applying mixed-content checks and may block the final request.
5. **Misconfigured CDN or reverse proxy:** TLS terminates at the proxy, but origin/path or cache rules produce different responses.
6. **IP literals or special environments:** some browsers have upgrade rules different from normal hostnames; do not rely on auto-upgrade to handle IP URLs.

Do not configure a server to redirect all HTTPS requests back to HTTP just to make images display. That pushes the resource back onto an insecure connection and does not resolve mixed content.

### 3.1. No safe HTTP fallback

If the request `http://cdn.example.test/photo.jpg` is upgraded to `https://cdn.example.test/photo.jpg` and HTTPS returns 404, the browser should not retry the HTTP URL. Such a fallback would defeat the protection goal: an on-path attacker could force the browser onto an unencrypted connection.

The application needs to fix the image source, configure TLS, or move images to another controlled HTTPS CDN. If a resource has no HTTPS version, replace or remove that resource.

### 3.2. Redirects must be checked through to the final URL

Do not inspect only the first URL in HTML. An image may be loaded from an HTTPS endpoint that redirects to HTTP:

```text
https://cdn.example.test/image
  -> 302 Location: http://legacy.example.test/image.jpg
```

The browser must still apply mixed-content checks to the destination URL after the redirect. In DevTools Network, enable Preserve log to inspect the redirect chain and identify which response leads to the error.

## 4. How do browser auto-upgrade, CSP, and HSTS differ?

These three mechanisms are related but not identical:

| Mechanism | Where applied | Effect |
|---|---|---|
| Browser mixed-content auto-upgrade | Browser when handling certain HTTP requests from a secure document | Automatically switches certain image/audio/video requests to HTTPS |
| CSP `upgrade-insecure-requests` | Document with the CSP directive | Instructs the browser to upgrade insecure resource URLs in the document to HTTPS before sending requests |
| HSTS | Browser remembers the host's policy from an HSTS response or preload list | Upgrades navigations and requests to that host from HTTP to HTTPS per HSTS policy |

### 4.1. CSP upgrade-insecure-requests

The server can send:

```http
Content-Security-Policy: upgrade-insecure-requests
```

This directive instructs the browser to upgrade insecure resource URLs in the document to HTTPS. It is useful when gradually migrating a website with many legacy HTTP URLs. However:

- It does not give an HTTP server TLS.
- It does not guarantee that the HTTPS path exists.
- It does not create a safe fallback to HTTP when HTTPS fails.
- It does not replace updating URLs in databases, CMS, templates, and source code.
- It should not be treated as a long-term fix for third-party image sources.

`upgrade-insecure-requests` can also affect other resources, not only images. Before enabling it in production, test every HTTP endpoint used by the application.

### 4.2. CSP img-src

`img-src` controls which image sources are allowed to load:

```http
Content-Security-Policy: img-src 'self' https://cdn.example.test data:
```

This directive is an image source allowlist. It does not automatically upgrade HTTP URLs to HTTPS. For example, `img-src https://cdn.example.test` permits images from the stated HTTPS origin; an HTTP URL does not become HTTPS simply because `img-src` is present.

If a policy has `default-src 'self'` without declaring `img-src`, images use the corresponding fallback. For easier auditing and least privilege, declare `img-src` explicitly based on actual image sources.

### 4.3. HSTS

An HTTPS server can send:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

The browser remembers that the host must be accessed over HTTPS for the duration of `max-age`. `includeSubDomains` extends the policy to subdomains. Only enable `includeSubDomains` when all relevant subdomains are HTTPS-ready.

HSTS is helpful for preventing HTTP connections to a host with the policy, but it has limitations:

- The browser must first receive the policy over a valid HTTPS connection, unless the host is on the preload list.
- HSTS does not fix hardcoded URLs in content and does not replace mixed content testing.
- HSTS on one host does not automatically protect another image host that lacks HSTS.
- HSTS cannot rescue an HTTPS endpoint with a wrong certificate or one that fails to serve the resource.

### 4.4. Do not use block-all-mixed-content as the primary solution

The CSP directive `block-all-mixed-content` used to tell browsers to block mixed content. In modern browsers, this mechanism is obsolete/no longer needed because mixed-content handling and auto-upgrade are built in. Do not rely on this directive instead of fixing URLs, configuring HTTPS, and using current CSP.

## 5. Security risks of HTTP images

Images are not like scripts, yet loading images over HTTP still has significant impacts:

- **Loss of content integrity:** an on-path network interceptor can replace images with fake information, phishing visuals, or misleading content.
- **Loss of privacy:** the image server can receive IP addresses, access timestamps, user-agents, and headers permitted by referrer/browser policies.
- **User tracking:** unique image URLs or query parameters can correlate views with a person or a session.
- **Reduced interface trustworthiness:** logos, prices, QR codes, instructions, or product photos can be altered.
- **Cross-browser differences:** older clients or embedded environments may handle mixed content differently from modern desktop browsers.
- **Harder diagnosis:** images may disappear only in a particular browser, device, or `srcset` variant.

HTTPS protects the channel to the authenticated server; it does not prove that the image itself is business-valid content. Applications still need controls over image sources, upload permissions, and displayable content.

## 6. How to find HTTP images in an application

Check everywhere image URLs may be defined:

### 6.1. HTML and templates

- `img[src]`
- `img[srcset]`
- `source[srcset]` inside `picture`
- `video[poster]`
- `link rel=preload as=image`
- Server-rendered HTML and post-hydration generated HTML

### 6.2. CSS

- `background-image`
- `border-image`
- `list-style-image`
- `content: url(...)`
- `image-set(...)`
- CSS from external libraries or themes

### 6.3. JavaScript and data

- `new Image().src`
- `setAttribute('src', ...)`
- Components receiving URLs from APIs
- CMS storing legacy image URLs
- Theme configurations, email previews, or admin pages
- URLs dynamically concatenated from hostnames and paths

Searching for `http://` strings in the repository is a useful first step, but insufficient. URLs can be assembled from variables, received from the backend, or generated by dependencies. Combine static search with Network traces while running the application.

### 6.4. Watch out for protocol-relative URLs

URLs of the form:

```html
<img src="//cdn.example.test/photo.jpg" alt="Photo">
```

inherit the document's scheme. On an HTTPS page, the browser requests HTTPS; on an HTTP page, it may request HTTP. Thus, protocol-relative URLs are not pinned to HTTPS. For applications requiring HTTPS, use explicit `https://` URLs.

## 7. HTTP image remediation workflow

When an HTTP image is discovered on an HTTPS page:

1. Identify the final image URL in Network, including all redirects.
2. Open the corresponding HTTPS URL directly and verify the certificate, status code, content type, and response body.
3. Update `src`, all `srcset` candidates, CSS URLs, and CMS data to HTTPS.
4. If the image server does not support HTTPS, configure TLS on the CDN/reverse proxy or migrate to an image provider that supports HTTPS.
5. Verify that redirects do not loop back to HTTP or switch to an unexpected hostname.
6. Update CSP `img-src` to allow only necessary image origins.
7. Consider CSP `upgrade-insecure-requests` during the transition period, after checking its impact on all resources.
8. Retest across supported browsers/devices and monitor mixed-content violations.

Do not replace HTTP URLs with HTTPS via find-and-replace without verifying the host/path. Some services use dedicated HTTP hosts, separate ports, or endpoints without TLS support; blindly changing the scheme can break images or point to a different service.

### 7.1. Criteria for verifying images are secure

- URLs in HTML/CSS/API data explicitly use HTTPS.
- The final request in Network uses HTTPS.
- The certificate is valid for the image hostname and the chain is trusted by the browser.
- The response returns the proper image content type and a successful status.
- No final redirect back to HTTP exists.
- `srcset` variants, breakpoints, themes, and lazy-loading are all tested.
- CSP `img-src` allows the exact sources without needing broad wildcards.
- No mixed-content errors remain on critical workflows.

## 8. Practice: HTTP image lab with Node.js

The lab creates an HTTPS page and an image host serving both HTTP and HTTPS. The browser is instructed to load two images over HTTP:

- `auto-ok.svg`: present on both HTTP and HTTPS. Modern browsers will upgrade the image request to HTTPS and display the image.
- `http-only.svg`: present only on HTTP; the HTTPS endpoint returns 404. The browser upgrades the request to HTTPS and then fails, without falling back to HTTP.

For the lab to properly test mixed content, do not use `localhost` as the image hostname. Browsers treat loopback/localhost as a potentially trustworthy source in certain secure-context checks; using two separate `.test` hostnames simulates two distinct origins cleanly.

### Step 1 — Create local hostnames

On Windows, open Notepad as Administrator and add two lines to the file:

```text
C:\Windows\System32\drivers\etc\hosts

127.0.0.1 secure-content.test
127.0.0.1 mixed-image.test
```

Save the hosts file. Both hostnames will point to the local machine while remaining distinct hostnames in the browser.

### Step 2 — Create local certificates

Install and use `mkcert` to create a locally browser-trusted CA:

```sh
mkcert -install
mkcert -cert-file local.pem -key-file local-key.pem secure-content.test mixed-image.test
```

Both certificate/key files need to be in the same directory as the lab file. Do not use these certificates in production.

### Step 3 — Create mixed-content-image-lab.cjs

```js
const http = require('node:http');
const https = require('node:https');
const fs = require('node:fs');

const PAGE_HOST = 'secure-content.test';
const IMAGE_HOST = 'mixed-image.test';

const page = [
  '<!doctype html>',
  '<html lang="vi"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Mixed content image lab</title></head><body>',
  '<h1>HTTP image in HTTPS page</h1>',
  '<p>The first image has an HTTPS endpoint; the second image only has an HTTP endpoint.</p>',
  '<figure>',
  '  <img id="auto-ok" width="240" height="100"',
  '    src="http://mixed-image.test/auto-ok.svg" alt="HTTPS endpoint available">',
  '  <figcaption>HTTP URL upgraded; HTTPS returns image.</figcaption>',
  '</figure>',
  '<figure>',
  '  <img id="http-only" width="240" height="100"',
  '    src="http://mixed-image.test/http-only.svg" alt="HTTPS endpoint missing">',
  '  <figcaption>HTTP has image, but HTTPS returns 404.</figcaption>',
  '</figure>',
  '</body></html>',
].join('\n');

function sendSvg(res, label) {
  const svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="100">',
    '<rect width="100%" height="100%" fill="#d9f3e4"/>',
    '<text x="12" y="55" font-size="18">' + label + '</text>',
    '</svg>',
  ].join('');
  res.writeHead(200, {
    'Content-Type': 'image/svg+xml; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(svg);
}

function pathname(req, scheme) {
  return new URL(req.url, scheme + '://' + req.headers.host).pathname;
}

const httpServer = http.createServer((req, res) => {
  const host = (req.headers.host || '').split(':')[0].toLowerCase();
  const path = pathname(req, 'http');
  console.log('HTTP request:', host, path);

  if (host === IMAGE_HOST &&
      (path === '/auto-ok.svg' || path === '/http-only.svg')) {
    return sendSvg(res, 'HTTP origin response');
  }

  res.writeHead(404);
  res.end('Not found');
});

const tls = {
  key: fs.readFileSync('./local-key.pem'),
  cert: fs.readFileSync('./local.pem'),
};

const httpsServer = https.createServer(tls, (req, res) => {
  const host = (req.headers.host || '').split(':')[0].toLowerCase();
  const path = pathname(req, 'https');
  console.log('HTTPS request:', host, path);

  if (host === PAGE_HOST && path === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Content-Security-Policy':
        "default-src 'self'; img-src 'self' https://" + IMAGE_HOST +
        "; object-src 'none'; base-uri 'none'",
      'X-Content-Type-Options': 'nosniff',
    });
    return res.end(page);
  }

  if (host === IMAGE_HOST && path === '/auto-ok.svg') {
    return sendSvg(res, 'HTTPS upgraded image');
  }

  if (host === IMAGE_HOST && path === '/http-only.svg') {
    res.writeHead(404, { 'Cache-Control': 'no-store' });
    return res.end('No HTTPS version for this image');
  }

  res.writeHead(404);
  res.end('Not found');
});

httpServer.listen(80, '0.0.0.0', () => {
  console.log('HTTP image host listening on port 80');
});

httpsServer.listen(443, '0.0.0.0', () => {
  console.log('HTTPS page/image hosts listening on port 443');
  console.log('Open https://' + PAGE_HOST + '/');
});
```

### Step 4 — Run the lab

Open a terminal with appropriate privileges to bind ports 80 and 443, navigate to the directory containing the certificates and JavaScript file, then run:

```sh
node mixed-content-image-lab.cjs
```

Open the browser at `https://secure-content.test/`. The certificate must be trusted by the browser; if a certificate warning appears, stop and resolve the CA/hostname issue before testing.

### Step 5 — Observe results

Open DevTools → Network, enable Preserve log, and reload the page:

1. `auto-ok.svg` is declared over HTTP, but the actual request must switch to `https://mixed-image.test/auto-ok.svg`; the image displays "HTTPS upgraded image".
2. `http-only.svg` is also upgraded to HTTPS, yet the HTTPS endpoint returns 404 so the image fails to display.
3. The browser should not send an HTTP request as a fallback for the second image. The terminal usually logs requests at the HTTPS server; if an HTTP request appears, check your browser/version and the actual URL.
4. The Console may display auto-upgrade messages or image load errors; exact message text varies by browser.

Expected results:

| Image | Available on HTTP | Available on HTTPS | Result |
|---|---:|---:|---|
| `auto-ok.svg` | Yes | Yes | Browser upgrades and image displays |
| `http-only.svg` | Yes | No | Browser upgrades, HTTPS returns 404, and image fails |

The lab illustrates that browsers can auto-upgrade HTTP images and do not auto-downgrade back when the HTTPS endpoint does not serve the resource.

### Step 6 — Test CSP upgrade-insecure-requests

Add the following directive to the CSP header of the HTTPS page:

```http
Content-Security-Policy: upgrade-insecure-requests; default-src 'self'; img-src 'self' https://mixed-image.test
```

Reload the page and observe Network. HTTP resource URLs in the document are requested to be upgraded to HTTPS per CSP. The `http-only.svg` image still fails because the HTTPS endpoint returns 404; the directive does not create image copies or an HTTP fallback.

After testing, remove the directive if not needed for the lab and keep the policy matching your intended configuration.

## 9. Troubleshooting HTTP image errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Image does not display on HTTPS page | HTTPS endpoint lacks the image or TLS fails | Open the HTTPS URL directly, inspect Network status and certificate |
| Some images display, some are missing | `srcset`, CSS, or CMS uses a different host | Check final request URL and each candidate |
| Image loads on HTTP page but fails on HTTPS page | Mixed content auto-upgrade failed or request blocked | Read Console and check actual scheme in Network |
| Image switches to HTTPS URL then 404s | Server only configured route on HTTP | Configure HTTPS route or replace image source |
| Image redirects to HTTP | CDN/legacy host misconfigured redirect | Enable Preserve log, inspect redirect chain |
| Fails only in older browsers | Version-specific mixed-content behavior | Test browser matrix, update source URLs to HTTPS |
| CSP reports `img-src` violation | Image host not in allowlist | Verify required host and add exact origin |
| Image still loads over HTTP in legacy environment | Browser does not auto-upgrade or environment has exception | Update image source and consider CSP `upgrade-insecure-requests` |

### 9.1. Use Network rather than only inspecting HTML

HTML source may still contain HTTP URLs even when the browser has upgraded the requests. To determine the true status:

- Inspect Request URL in Network.
- Inspect the redirect chain and final response.
- Inspect Initiator to see whether the request came from `img`, CSS, script, or framework.
- Enable Disable cache while testing.
- Check Console to see whether the request was blocked by mixed-content, CSP, or TLS/HTTP errors.
- Repeat across different viewports to trigger different `srcset` candidates.

Do not confuse mixed content errors with CORS errors. Images displayed via `img` generally do not require CORS just to render; CORS only applies when the application needs pixel access via canvas or other cross-origin features. A request can be blocked by mixed content before CORS becomes relevant.

## 10. Checklist for securing images over HTTPS

- [ ] The main page is served over HTTPS with a valid certificate.
- [ ] Every `img[src]` and `srcset` candidate uses HTTPS.
- [ ] URLs in `picture/source`, CSS backgrounds, `image-set`, and JavaScript have been audited.
- [ ] Images from CMS/APIs do not return legacy HTTP URLs.
- [ ] CDN/image host HTTPS endpoints return the right content and status.
- [ ] No final redirects back to HTTP exist.
- [ ] Broad wildcards are not used in CSP `img-src` when only a few hosts are needed.
- [ ] `upgrade-insecure-requests` is only enabled after evaluating all resources.
- [ ] HSTS is only enabled when the host and subdomains are HTTPS-ready.
- [ ] Network has no remaining HTTP image requests on critical workflows.
- [ ] Tested across browsers, devices, breakpoints, and lazy-loaded images.
- [ ] A review process exists for new image URLs when importing content or deploying CDNs.

## 11. Self-check questions

**1.** Why is an HTTP image in an HTTPS page mixed content?  
**Answer:** The document is loaded over HTTPS, yet one of the document's resources is requested over an HTTP connection without TLS.

**2.** How do modern browsers typically handle HTTP images?  
**Answer:** They usually auto-upgrade the request to HTTPS; if the HTTPS endpoint does not work or lacks the resource, the browser blocks the request rather than falling back to HTTP.

**3.** Why can't we conclude an HTTP image is always safe because it doesn't run JavaScript?  
**Answer:** Image content can still be altered, used for tracking, or used to distort information the user sees.

**4.** What additional testing requirements do `srcset` and `picture` introduce?  
**Answer:** Browsers may select different URLs depending on viewport/density; all candidates must be tested, not just `img.src`.

**5.** Does CSP `img-src` automatically upgrade HTTP URLs to HTTPS?  
**Answer:** No. `img-src` restricts image sources; `upgrade-insecure-requests` is what instructs upgrading insecure resource URLs.

**6.** If an HTTP image is upgraded to HTTPS and HTTPS returns 404, should the browser retry HTTP?  
**Answer:** No. An HTTP fallback would defeat integrity and confidentiality protection of the connection.

**7.** How does HSTS differ from browser mixed-content auto-upgrade?  
**Answer:** HSTS remembers the requirement to use HTTPS for a host; mixed-content auto-upgrade handles certain HTTP requests originating from a secure document.

**8.** Why is it necessary to inspect the redirect chain?  
**Answer:** The initial URL may be HTTPS while the server redirects to HTTP, leaving the final request insecure and potentially blocked by the browser.

**9.** Why shouldn't you only search for `http://` strings in HTML source?  
**Answer:** URLs can be in CSS, JavaScript, CMS/APIs, or generated dynamically; Network traces reveal the actual final requests.

**10.** Should you enable `block-all-mixed-content` to solve the problem?  
**Answer:** Do not rely on this obsolete directive; update URLs to HTTPS, configure TLS, and use current CSP.

## Summary

An HTTP image inside an HTTPS page is a form of mixed content. Modern browsers typically auto-upgrade image requests to HTTPS; if the HTTPS endpoint fails to serve the image or TLS fails, the request fails and is not downgraded to HTTP. Audit `img src`, `srcset`, `picture`, CSS, and dynamically generated URLs; verify final requests in Network; configure CDN/TLS properly; and declare CSP `img-src` according to required sources. `upgrade-insecure-requests` and HSTS can assist the transition, but the sustainable approach is to serve all images over HTTPS straight from the data source.
