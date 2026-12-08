# Passive mixed content — detecting and handling HTTP resources in HTTPS pages

> **Chapter:** Mixed content  
> **Objective:** Understand passive mixed content (also known as optionally blockable mixed content); identify images, audio, and video loaded over HTTP in HTTPS pages; analyze integrity, privacy, and tracking risks; distinguish browser auto-upgrade mechanisms from CSP `upgrade-insecure-requests` and HSTS; fix URLs, CMS, and CDN configurations, and verify in DevTools.

## 1. What is passive mixed content?

An HTTPS page is loaded over an encrypted connection, yet the page may reference resources over HTTP. When an insecure resource is loaded inside a secure document, the browser must handle it according to **mixed content** rules.

**Passive mixed content** refers to the group of resources that do not directly create a script execution environment in the document in the usual way, primarily consisting of:

- Images via `img`, `picture`, `srcset`, or CSS background images.
- Audio via `audio` and `source`.
- Video via `video`, `source`, and certain poster resources.

The legacy term in the specification is **optionally blockable mixed content**. This name reflects the historical period when browsers could allow certain passive content to load even if it arrived over HTTP. Modern browsers typically auto-upgrade HTTP image, audio, and video requests to HTTPS; if the resource cannot be loaded securely, the browser may block the request.

Example:

```html
<!-- Document is loaded over HTTPS, while the image uses HTTP. -->
<img src="http://cdn.example.net/banner.jpg" alt="Banner">
```

If the page is opened at `https://shop.example.com`, the HTTP image request in the example above is mixed content. The browser may attempt to load `https://cdn.example.net/banner.jpg` instead of the HTTP URL. If the HTTPS endpoint does not exist or lacks a valid certificate, the image will not display.

## 2. Why is it called passive?

Images, audio, and video are normally not executed by the browser as JavaScript inside the document. Therefore, the direct risk differs from that of insecure scripts or stylesheets.

However, "passive" does not mean harmless. The resource can still affect what users see or hear, and the request still generates a network interaction:

- Images can be replaced with forged content, wrong instructions, or misleading visuals.
- Audio/video can be altered, disrupted, or have its content replaced.
- The resource server can observe the IP address, request timestamp, user agent, and referrer information that the browser permits sending.
- A party capable of modifying HTTP traffic in transit can alter the response before the browser displays it.
- The presence or load timing of a resource can create a side-channel signal in certain cross-site leak scenarios.

Passive mixed content generally does not allow an attacker to run JavaScript in the page's origin merely by replacing image content. Nevertheless, an attacker can still impact interface integrity and user privacy.

## 3. Examples of passive mixed content

### Images in HTML

```html
<img src="http://images.example.net/products/item-42.png" alt="Product">
```

### Responsive images via srcset

```html
<img
  src="https://images.example.net/photo-640.jpg"
  srcset="
    http://images.example.net/photo-640.jpg 640w,
    http://images.example.net/photo-1280.jpg 1280w
  "
  sizes="100vw"
  alt="Illustration"
>
```

Fixing only the `src` attribute is insufficient if `srcset` still contains HTTP URLs. The browser may select a candidate from `srcset` based on viewport size and pixel density.

### CSS background images

```css
.hero {
  background-image: url("http://cdn.example.net/hero.jpg");
}
```

Resources can be referenced indirectly from stylesheets. When auditing mixed content, search URLs in CSS, CSS modules, inline styles, and CMS-generated content.

### Audio and video

```html
<audio controls src="http://media.example.net/intro.mp3"></audio>

<video controls poster="http://media.example.net/poster.jpg">
  <source src="http://media.example.net/demo.mp4" type="video/mp4">
</video>
```

In this example, the audio source, video source, and poster must all be checked. Do not assume the browser will successfully upgrade every URL.

## 4. How do browsers handle passive mixed content?

Modern browsers typically **auto-upgrade** HTTP image, audio, and video requests referenced in an HTTPS page to HTTPS before loading. This is mixed content handling behavior, independent of whether the application declares CSP `upgrade-insecure-requests`.

General flow:

1. The document is loaded over HTTPS.
2. The browser detects an auto-upgradeable resource referenced over HTTP.
3. The browser attempts to request the same host/path over HTTPS.
4. If the HTTPS resource loads and passes other checks, the browser uses the response.
5. If HTTPS is unavailable or fails, the browser may block the resource and log an error in DevTools.

Example:

```text
URL in markup:
http://cdn.example.net/images/logo.png

URL browser attempts after upgrade:
https://cdn.example.net/images/logo.png
```

### IP address cases

Some browsers do not auto-upgrade HTTP URLs whose host is an IP literal in the same way as hostnames; this type of mixed content may be blocked. Do not rely on auto-upgrade to fix IP URLs. Serve resources via an HTTPS hostname with a valid certificate.

### Behavior may vary across browsers

Rules and DevTools messages may vary across browser engines and versions. When working on a real application, verify the final request in Network and test on browsers within the product's support matrix.

## 5. How passive mixed content differs from active mixed content

Browsers differentiate resource types because their impact levels differ:

| Group | Examples | Common handling |
| --- | --- | --- |
| Passive/optionally blockable | Images, audio, video | Modern browsers typically try upgrading HTTP to HTTPS; if it cannot be loaded securely, it is blocked |
| Active/blockable | Scripts, stylesheets, iframes, fetch/XHR, fonts, workers, objects, and certain other connections | Usually blocked when loaded over HTTP from an HTTPS document |

Active mixed content can execute code, alter the DOM, or interfere with page behavior. Therefore, browsers block this group more strictly.

Examples of active mixed content:

```html
<!-- Script over HTTP: browsers typically block. -->
<script src="http://cdn.example.net/app.js"></script>

<!-- Stylesheet over HTTP: browsers typically block. -->
<link rel="stylesheet" href="http://cdn.example.net/site.css">

<!-- Iframe over HTTP: browsers typically block. -->
<iframe src="http://legacy.example.net/"></iframe>
```

Do not classify resources solely by file extension. The same format can have different semantics depending on how it is embedded. For example, an SVG used as an image in `img` differs from an SVG document embedded via `object` or opened as a document.

## 6. Content integrity risks

When a resource is loaded over HTTP, the connection provides no TLS protection for that request. A party can alter the content in transit if it holds a suitable network position or controls intermediate infrastructure.

Examples:

- Promotional banners replaced with fake announcements.
- Product images replaced with different images to cause confusion.
- Video posters replaced with phishing visuals.
- Audio/video content altered or degraded for the user experience.

Browser auto-upgrade helps reduce risk by trying HTTPS, but it is only effective if the destination server actually supports HTTPS and the response is properly protected. If the HTTPS endpoint does not exist, the application can lose the resource rather than safely falling back to HTTP.

Do not fix this by re-allowing HTTP. Deploy HTTPS on the host serving the resource, update the URL, and verify the certificate.

## 7. Privacy and tracking risks

External resource requests can disclose metadata to the receiving server:

- Public IP address or proxy/VPN IP.
- Access timing and frequency.
- User-Agent or client hints depending on the browser.
- `Referer` header according to `Referrer-Policy` and request context.
- Certain cookies or credentials if cookie policy, `SameSite`, `Secure`, and request context allow.

Not every cross-site request sends session cookies. Browsers enforce cookie attributes and privacy protections; third-party cookie behavior also varies across browsers. However, omitting cookies does not eliminate all metadata leakage.

If a tracking image is embedded from an HTTP server, the recipient can still observe the request when the browser sends it. HTTPS protects the payload transmitted between the browser and the destination server, but does not prevent the destination server itself from logging the request. To reduce tracking, review resource sources, `Referrer-Policy`, proxy/privacy controls, and whether third-party resources truly need to be loaded.

## 8. Why should passive content still be treated as a security issue?

An image does not execute JavaScript in the document, yet it can still influence user decisions. Forged images on payment pages, support banners, or UI buttons can mislead users into following malicious instructions.

Additionally, an HTTP request from an HTTPS page still creates a connection unprotected by TLS. The browser cannot verify the integrity of the response over that connection.

Consequently, passive mixed content should not be dismissed as a cosmetic warning. It indicates that a secure page depends on a resource over an insecure transport.

## 9. The proper fix: serve every resource over HTTPS

The best remediation is to eliminate HTTP URLs from HTTPS documents:

```html
<!-- Before -->
<img src="http://cdn.example.net/banner.jpg" alt="Banner">

<!-- After -->
<img src="https://cdn.example.net/banner.jpg" alt="Banner">
```

Audit all places where URLs are generated:

- Server-side templates.
- Frontend components and configuration data.
- `src`, `srcset`, `poster`, `source`.
- CSS `url()` and built CSS files.
- CMS, rich text, article content, and widgets.
- Databases storing resource URLs.
- Emails/templates reused in webviews.
- CDNs, object storage, and API-generated URLs.

If URLs are stored in a database or CMS, fix the data source or use a controlled transformation layer. Do not update only one template while legacy records still hold HTTP URLs.

## 10. Use relative URLs or absolute HTTPS URLs?

Two commonly safe approaches:

```html
<!-- Absolute HTTPS URL -->
<img src="https://cdn.example.net/logo.png" alt="Logo">

<!-- Same-origin relative URL -->
<img src="/assets/logo.png" alt="Logo">
```

Same-origin relative URLs inherit the document's scheme. If the document is served over HTTPS, the resource is loaded over HTTPS.

Protocol-relative URLs:

```html
<img src="//cdn.example.net/logo.png" alt="Logo">
```

are resolved against the document's current scheme. On an HTTPS page they typically resolve to HTTPS, whereas on an HTTP page they remain HTTP. In HTTPS-only systems, explicit HTTPS URLs or same-origin relative URLs are usually easier to audit.

Do not use relative URLs for a cross-origin CDN if the base URL or `<base>` might change unexpectedly. Verify URLs after browser resolution.

## 11. CSP upgrade-insecure-requests

Content Security Policy provides the directive:

```http
Content-Security-Policy: upgrade-insecure-requests
```

This directive instructs the browser to upgrade insecure resource URLs in the document to a secure scheme before making the request. It is useful when migrating legacy applications that still have many HTTP URLs in markup, CSS, or data.

Example:

```http
Content-Security-Policy: default-src 'self'; upgrade-insecure-requests
```

If the page contains:

```html
<img src="http://cdn.example.net/photo.jpg" alt="Photo">
```

the browser will try loading the HTTPS version of the URL according to the directive. If the HTTPS endpoint is unsupported, the resource may fail.

### upgrade-insecure-requests is not a substitute for fixing the source

This directive aids migration but has limitations:

- It does not create an HTTPS endpoint if the server does not yet support it.
- It does not fix URLs stored in a database/CMS.
- It does not guarantee the destination host's certificate is valid.
- It can break legacy integrations if the host only supports HTTP.
- It does not replace auditing and fixing URLs in source/configuration.

Use it as a migration support layer, monitor failing resources, and fix the underlying URLs.

## 12. How does upgrade-insecure-requests differ from HSTS?

Both mechanisms can cause HTTP requests to switch to HTTPS, but their scopes and purposes differ:

| Mechanism | Scope | Who declares it? |
| --- | --- | --- |
| CSP `upgrade-insecure-requests` | Insecure URLs referenced by the document applying the policy | Document owner |
| HSTS | Hosts with recorded HSTS; browser upgrades navigations/requests to that host per policy | The host's server via HTTPS response |

HSTS example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS only applies to the host that sent the policy and its subdomains if `includeSubDomains` is present. It does not automatically protect an external CDN outside the HSTS scope.

`upgrade-insecure-requests` can upgrade URLs of other hosts referenced by the document; HSTS can continue protecting destination hosts on subsequent visits. The two mechanisms complement each other but do not replace ensuring every host supports HTTPS.

## 13. Is block-all-mixed-content still needed?

Legacy directive:

```http
Content-Security-Policy: block-all-mixed-content
```

used to instruct browsers to block mixed content instead of allowing certain passive content types. In modern browsers, blockable mixed content is already blocked and passive/optionally blockable content is typically auto-upgraded to HTTPS; this directive is obsolete/no longer needed for new policies.

Do not rely on `block-all-mixed-content` as a substitute for fixing URLs. If an HTTP resource has no HTTPS counterpart, modern browsers may still fail to load it after auto-upgrading.

## 14. Combining CSP and HSTS during migration

An HTML response may declare:

```http
Content-Security-Policy: default-src 'self'; upgrade-insecure-requests; object-src 'none'; base-uri 'self'
Strict-Transport-Security: max-age=31536000
X-Content-Type-Options: nosniff
```

This is only an example; an actual CSP needs script, style, image, font, API, and frame sources tailored to the application.

Roadmap:

1. Ensure the main document is served over HTTPS.
2. Inventory HTTP resources across HTML, CSS, CMS, APIs, and databases.
3. Enable `upgrade-insecure-requests` in staging or a monitored rollout.
4. Monitor resources failing after upgrade, especially CDNs and legacy media hosts.
5. Migrate source URLs to HTTPS or replace providers that do not support HTTPS.
6. Enable/maintain HSTS for application-managed hosts after verifying HTTPS.
7. Eliminate HTTP URLs and keep CSP upgrade as an additional defense layer if appropriate.

Do not enable HSTS `includeSubDomains` or preload just to address mixed content without first verifying all subdomains.

## 15. Finding passive mixed content in source code

Searching for `http://` strings is a starting point, but it is not enough because URLs may be dynamically concatenated or live in external data.

Areas to inspect:

- HTML: `src`, `srcset`, `poster`, `source`.
- CSS: `url(...)`, `@import`, font-face, and background images.
- JavaScript: URLs dynamically generated from config/API.
- CMS/rich text: articles, banners, profiles, and marketing content.
- Database: legacy image/media URLs.
- CDN: rewrites, redirects, and final response URLs.
- Service Worker: caches or responses generated from legacy URLs.

Repository search example:

```powershell
rg -n -i "http://" src public styles
```

This is only a static string search. Once found, determine whether the URL is actually used on an HTTPS page and whether the resource belongs to the passive or active group.

### Auditing URLs in a CMS

For CMS-managed content:

1. Export the list of resource URLs in use.
2. Categorize by host, scheme, file type, and owner.
3. Verify HTTPS endpoints and certificates.
4. Update URLs in rollbackable batches.
5. Verify rendered content after updating.
6. Add validation so new content does not store non-compliant HTTP URLs.

Do not blindly replace every `http://` string with `https://`. Plain-text URLs, external links, code sample data, or endpoints without HTTPS may exist. Classify by purpose and check the destination host.

## 16. Configuring CDNs and media servers

If resources are served from a CDN, verify:

- Whether the CDN has HTTPS on the hostname in use.
- That the certificate covers the exact hostname.
- That the origin server supports HTTPS or the CDN has a secure origin connection.
- That HTTP → HTTPS redirects do not create loops.
- That signed or tokenized URLs remain valid after changing the scheme.
- That `srcset`, CSS, and CMS metadata have been updated.
- That CDN cache has been purged or TTL expired after changing URLs/responses.

Do not use HTTP for media resources merely because the origin server does not yet support HTTPS. Move the resources to an HTTPS-capable CDN/host, or upgrade the origin before publishing new URLs.

## 17. Commonly overlooked cases

| Location | Example | How to check |
| --- | --- | --- |
| `srcset` | High-resolution image candidate uses HTTP | Check all candidates, not just `src` |
| CSS background | `url(http://...)` | Audit CSS source and build files |
| Video poster | `poster="http://..."` | Check both poster and media source |
| CMS content | Article images store HTTP URLs | Check database and rendered content |
| API response | Backend returns HTTP image URLs | Fix URL generator or source data |
| Redirect | HTTPS URL redirects down to HTTP | Inspect redirect chain in Network |
| SVG | SVG embedded as image vs document/object | Identify embedding context and execution capability |
| WebView/in-app browser | Browser engine or policy differs from desktop | Test on real clients |
| Service Worker | Caches old responses or URLs | Inspect cache storage and worker version |

Redirects from HTTPS down to HTTP can still create mixed content or be blocked by the browser. Fix redirects on the server instead of relying on browser auto-upgrade.

## 18. Testing passive mixed content with DevTools

Perform this in a lab/staging application you control, using non-sensitive test resources.

### Step 1 — Create an HTTPS page with an HTTP image

```html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Passive mixed content lab</title>
  <img
    src="http://cdn.example.test/lab-image.png"
    alt="Test image"
  >
</html>
```

Serve the document over HTTPS and the test image over HTTP on a lab hostname.

### Step 2 — Observe Console and Network

1. Open DevTools → Console.
2. Reload the page.
3. Look for mixed content warnings or auto-upgrade messages.
4. Open Network and inspect the actual request URL.
5. Verify whether the browser tried HTTPS or blocked the resource.

Exact messages depend on the browser and version.

### Step 3 — Fix the source URL

Switch the image to a verified HTTPS URL. Reload and verify the request no longer triggers mixed content.

### Step 4 — Test upgrade-insecure-requests

Add CSP `upgrade-insecure-requests` in the lab. Keep the HTTP URL in markup and observe the browser upgrading the request. Then test an HTTP-only host to see that the resource can fail.

### Step 5 — Test media types

Test `srcset` images, CSS backgrounds, audio, video sources, and posters. Record the original URL, final URL, status, and Console messages.

### Step 6 — Check redirects and CDN

Observe the resource's redirect chain. Verify that no step reverts to HTTP and that the CDN returns a valid certificate/response.

## 19. Troubleshooting common issues

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Image does not display on HTTPS page | Browser upgraded HTTP to HTTPS but host does not serve HTTPS | Enable HTTPS on the host or move URL to an HTTPS CDN |
| Main image works but responsive image fails | A candidate in `srcset` still uses HTTP | Update all candidates |
| Background image triggers warning | HTTP URL is in CSS or dynamically loaded CSS | Audit CSS source and build output |
| Audio/video does not play | URL was upgraded but HTTPS endpoint is missing or certificate is invalid | Check Network, TLS, and media URL |
| CSP upgrade does not fix resource | Host does not support HTTPS or redirect is misconfigured | Fix server/URL; do not revert to HTTP |
| Resource only fails in some browsers | Differences in mixed content handling or support | Test target browsers, use explicit HTTPS URLs |
| Template updated but mixed content persists | URL remains in CMS, API, database, or cache | Trace initiator, fix data source, and purge cache |
| HTTPS URL still blocked | CSP source policy, certificate, CORP/CORS, or other network error | Read specific error in Console/Network |
| Fails only through CDN | Edge cache or redirect still holds legacy URL | Check final response and invalidation |

## 20. Checklist for defending against passive mixed content

- Use HTTPS for the document and all images, audio, video, posters, srcset, and CSS images.
- Do not rely on browser auto-upgrade as a long-term fix.
- Check both static URLs and URLs generated from APIs/CMS/databases.
- Verify that CDNs/media hosts have HTTPS and valid certificates.
- Verify redirect chains do not transition resources back to HTTP.
- Use `upgrade-insecure-requests` as a migration support layer where appropriate.
- Do not rely on `block-all-mixed-content` for modern browsers; this directive is obsolete.
- Distinguish passive mixed content from active mixed content and mixed downloads.
- Set an appropriate `Referrer-Policy` to minimize outbound URL information leakage.
- Review tracking and third-party resources; load only truly necessary sources.
- Check `srcset`, CSS, posters, media sources, SVGs, and CMS content.
- Test Console/Network on target browsers and WebViews.
- Maintain HTTPS across all application-managed hosts and subdomains; enable HSTS on a separate rollout track.

## 21. Self-check questions

1. What is passive mixed content and why was it also called optionally blockable?
2. Why do images not run JavaScript directly yet still pose a security risk?
3. How do modern browsers typically handle HTTP images/audio/video on an HTTPS page?
4. Why might an HTTP URL pointing to an IP literal not be auto-upgraded like a hostname?
5. How does passive mixed content differ from active mixed content in risk severity?
6. Why is it necessary to audit `srcset`, CSS backgrounds, and posters as well?
7. How does `upgrade-insecure-requests` differ from HSTS in scope?
8. Why is `block-all-mixed-content` no longer the primary solution?
9. What role do CORP/CORS play once an HTTPS resource has been loaded?
10. What should you inspect in DevTools when images/media fail to display?

**Key takeaway:** Passive mixed content consists of images, audio, or video referenced over HTTP by an HTTPS page. Modern browsers typically attempt to upgrade these requests to HTTPS and block them if they cannot be loaded securely, but auto-upgrade does not replace fixing the source URLs. Audit HTML, srcset, CSS, CMS, APIs, and CDNs; serve every resource over HTTPS; use `upgrade-insecure-requests` as a migration layer; and inspect the final request in DevTools.
