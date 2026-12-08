# Integrity failure: diagnosing and resolving failed resource integrity checks

## 1. What is an integrity failure?

A web page typically loads JavaScript, CSS, fonts, and other resources from the application, CDNs, or external providers. If a resource's content changes unexpectedly, the browser may receive code different from the version the application tested and approved.

An **integrity failure** occurs when the integrity verification mechanism cannot confirm that the received resource matches the expected content. With Subresource Integrity (SRI), the browser computes the resource's digest and compares it against the hash declared in the HTML. If no valid digest matches, the browser blocks using that resource.

For example, a page declares a CDN script with `integrity="sha384-..."`. The CDN content changes, a cache serves a different build, or deployment updates the file while forgetting to update the hash in HTML. The browser detects the digest mismatch and refuses to execute the script.

This can signal a security incident, such as tampering with a CDN or delivery path. It can also stem from routine release issues: stale hashes, stale caches, changed minifier output, unsynchronized assets across edges, or misconfigured CORS.

Never disable SRI or strip the `integrity` attribute just to make the page load again. Identify the exact resource, actual response, and hash source before updating metadata.

In the browser security module, integrity failures relate to SRI, CORS, CSP, CDNs, TLS, caching, and frontend release pipelines. This lesson focuses on how browsers handle errors, distinguishing digest errors from resource loading errors, and safely recovering the application.

After this lesson, you will be able to:

- Explain how browsers check SRI and block mismatched resources.
- Distinguish integrity mismatch, CORS failure, network failure, and invalid metadata.
- Generate SHA-384 hashes from exact released artifacts.
- Configure `integrity` and `crossorigin` for cross-origin scripts/styles.
- Diagnose errors with DevTools, curl, and OpenSSL.
- Implement controlled fallbacks and handle out-of-sync caches/deployments.
- Design CI/CD pipelines to update assets and integrity metadata consistently.

## 2. Why verify resource integrity?

HTTPS protects data in transit and authenticates servers via certificates. However, a page may intentionally load scripts from a CDN or third-party provider. If a CDN account is hijacked, a public bucket is overwritten, or a vendor pipeline publishes the wrong file, the browser can still fetch TLS-valid content from the right hostname while the content is no longer what the application approved.

SRI allows the page to bind a resource to specific content using a cryptographic hash. When the hash is stored in trusted HTML, the browser can detect files differing from the approved copy.

Example:

```html
<script
  src="https://cdn.example.net/libs/widget-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

If the response body does not match the declared digest, the browser does not execute that script.

### 2.1 What does SRI protect?

SRI is suitable for verifying certain resources statically referenced from HTML, especially:

- External JavaScript via the `script` element.
- Stylesheets via the `link` element with `rel="stylesheet"`.
- Fetch API calls using the `integrity` option, when supported by the browser and appropriate for the request.

SRI helps detect resources altered relative to a pinned hash. It is especially helpful when loading libraries from CDNs or third-party hosts.

### 2.2 What does SRI NOT protect?

SRI does not:

- Verify whether the HTML containing the `integrity` attribute is trustworthy.
- Stop an attacker from altering both HTML and hashes if they control the page.
- Replace TLS, CSP, CORS, authentication, or authorization.
- Prove a pinned library is functionally safe.
- Automatically check every dynamically loaded script or internal application dependency.
- Guarantee resource availability; a right hash does not prevent network failures or CDN outages.

If an attacker controls the HTML, they can change the URL and digest simultaneously. Therefore, HTML, release pipelines, CDN admin privileges, and integrity metadata sources must be protected.

## 3. How does the browser check SRI?

At a high level, the browser performs these steps:

1. Reads the URL and `integrity` value from the `script` or `link` element.
2. Executes the request in the appropriate mode, including CORS checks when the resource resides on another origin.
3. Receives the response and computes the digest over the resource content.
4. Compares the actual digest against declared metadata.
5. If a valid matching digest exists, continues processing the script/style per other browser policies.
6. If no valid matching digest exists, refuses to execute the script or apply the stylesheet.

Illustrative flow:

```text
HTML has URL + integrity hash
             │
             ▼
Browser downloads resource
             │
             ▼
Can response be read/verified?
        ┌────┴─────┐
        │          │
       Yes         No
        │          │
        ▼          ▼
Compute actual  CORS / network /
digest          response failure
        │
        ▼
Compare with pinned hash
        │
   ┌────┴─────┐
   │          │
 Match     Mismatch
   │          │
   ▼          ▼
Allow       Block script/style
processing  and report error
```

SRI is a verification step before the browser uses resource content. It does not replace other policies like CSP `script-src` or `style-src`; the resource must also satisfy those policies.

### 3.1 What content is hashed?

The hash must be generated from the exact resource content the browser receives after the response is decoded for transport encoding. Generate the hash from the final artifact after build, bundling, minification, and distribution system transformations.

Do not generate hashes from original source files if the server actually serves a bundled or transformed file. A CDN may optimize JavaScript/CSS or return different content depending on configuration; if final content bytes change, the digest changes too.

### 3.2 Metadata must use a supported algorithm

SRI uses digests formatted as `algorithm-base64digest`. Common algorithms are:

| Algorithm | Prefix example | Recommendation |
| --- | --- | --- |
| SHA-256 | `sha256-` | Widely supported, though stronger algorithms should be preferred when suitable. |
| SHA-384 | `sha384-` | Common choice balancing support and strength. |
| SHA-512 | `sha512-` | Strong, though digest is longer. |

Do not use SHA-1 for new SRI. When metadata contains multiple digests, the browser prioritizes the strongest algorithm group it supports; if the strongest group contains multiple digests, one digest in that group must match. Therefore, do not list hashes of multiple different content versions expecting the browser to pick any arbitrary version.

## 4. Common types of integrity failures

Not every script loading error is a hash mismatch. Classify the failure before acting.

| Failure type | Symptoms | Common causes |
| --- | --- | --- |
| Digest mismatch | Console reports no valid digest found in `integrity` | File on CDN differs from pinned content; HTML uses stale hash. |
| Invalid metadata | Malformed hash or unsupported algorithm | Wrong prefix, truncated Base64, spacing/quote error, or unsupported algorithm. |
| CORS failure | Console/Network reports CORS; response disallowed | Resource server fails to return appropriate `Access-Control-Allow-Origin`. |
| Network failure | DNS, TLS, timeout, 404, 5xx, or offline | Resource cannot be downloaded or endpoint errors out. |
| Cache out of sync | Only some users/edges experience errors | New HTML paired with old assets, or old HTML paired with new assets. |
| Build/CDN transform | Hash changes after publishing | Minifier, optimizer, or CDN alters content after hash generation. |
| Wrong URL/redirect | Final resource differs from expected asset | CDN alias, redirect, or version config points to wrong file. |

### 4.1 A digest mismatch does not prove an attack

If a file is legitimately updated while HTML still retains the old hash, the browser still blocks the resource. This is expected behavior: the browser cannot independently know whether the change was approved by the development team.

Cross-check the hash in HTML against the artifact in the release manifest and the actual response. If you cannot explain why content changed, treat it as an integrity incident until provenance is verified.

### 4.2 CORS failures differ from digest mismatches

For cross-origin resources, the browser needs a valid CORS response so SRI can inspect it. If the server does not grant CORS permission, the browser cannot use the response as required and the resource load fails. Changing the hash will not fix a CORS error.

### 4.3 Network failures are not integrity mismatches

If a CDN returns 404, hits a TLS error, or times out, the browser has no valid response body to compare digests against. Modifying `integrity` in this case only masks the real root cause.

## 5. Configuring SRI for scripts and stylesheets

The `integrity` attribute contains one or more digest metadata entries. Script example:

```html
<script
  src="https://cdn.example.net/libs/widget-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
  defer></script>
```

Stylesheet example:

```html
<link
  rel="stylesheet"
  href="https://cdn.example.net/css/site-4.2.1.min.css"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
```

Replace `BASE64_DIGEST` with the digest generated from the exact artifact. Never copy example strings into production.

### 5.1 SRI for same-origin resources

For same-origin resources, the browser can download and check the digest without opening CORS to another origin. Example:

```html
<script
  src="/assets/app.8c2f1.js"
  integrity="sha384-BASE64_DIGEST"
  defer></script>
```

You still must keep the hash synced with the released file. Same-origin does not mean content cannot change due to broken deployments, stale caches, or server compromise.

### 5.2 SRI for cross-origin resources requires CORS

When using SRI with cross-origin resources, the request must run in CORS mode and the resource server must permit the page's origin. The `crossorigin` attribute on `script` or `link` sets the proper CORS mode.

Omitting `crossorigin` on a cross-origin script normally causes a `no-cors` request. An opaque response does not satisfy the CORS check needed for SRI, so the browser cannot accept the resource that way. For public CDNs, declare `crossorigin="anonymous"` and configure CORS on the server.

For public resources not needing cross-origin cookies:

```html
<script
  src="https://cdn.example.net/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

The CDN server can return:

```http
Access-Control-Allow-Origin: *
```

Wildcard works for public resources without credentials. If restricting to specific origins, the server can return the exact application origin and manage `Vary: Origin` when responses vary by request origin.

### 5.3 anonymous and use-credentials

| Value | Credentials mode | When to use |
| --- | --- | --- |
| `crossorigin="anonymous"` | `same-origin`: credentials may be sent same-origin, not cross-origin. | Standard choice for public libraries/CDNs. |
| `crossorigin="use-credentials"` | `include`: can send credentials cross-origin. | Only when the resource genuinely needs cross-origin cookies or HTTP authentication. |

With `use-credentials`, the server must return a specific origin for `Access-Control-Allow-Origin`, never `*`, and must include:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not enable credentials just to fix CORS. Sending cross-origin cookies expands data exposure and depends on cookie policies like SameSite.

### 5.4 CORS does not replace SRI

CORS answers which origins may read a response. SRI answers whether the received content matches a pinned digest.

- Successful CORS does not prove a script is safe or the right version.
- A valid SRI hash does not automatically grant CORS permission to a cross-origin response.
- Both mechanisms operate together when an application loads integrity-pinned cross-origin resources.

## 6. Generating hashes from released artifacts

Digests must be generated from the final file uploaded to the CDN/server, after the build finishes. A straightforward process:

1. Build and minify the resource.
2. Run optimization/transformation steps matching production.
3. Identify the exact final file to be uploaded.
4. Generate the Base64-encoded SHA-384 digest.
5. Insert the digest into HTML or an auto-generated manifest.
6. Re-verify the response the browser actually receives.

### 6.1 Using OpenSSL

For `widget.min.js`:

```bash
openssl dgst -sha384 -binary widget.min.js | openssl base64 -A
```

The command returns a Base64 string. Prepend `sha384-` to form the SRI value:

```text
sha384-BASE64_OUTPUT_FROM_OPENSSL
```

Do not use the default hex output from `openssl dgst` as the `integrity` value; SRI requires a Base64 digest.

### 6.2 Using Node.js

Metadata can be generated in a build script:

```javascript
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

const bytes = await readFile("dist/widget.min.js");
const digest = createHash("sha384")
  .update(bytes)
  .digest("base64");

console.log("sha384-" + digest);
```

This is an example generating a digest for a local file. The build pipeline must ensure `dist/widget.min.js` is the exact artifact to be published and no subsequent step alters its content after hashing.

### 6.3 Hashes must match the exact version

Example:

| Artifact | Digest | HTML reference |
| --- | --- | --- |
| `widget-4.2.1.min.js` | SHA-384 of 4.2.1 file | Pins 4.2.1 hash |
| `widget-4.2.2.min.js` | SHA-384 of 4.2.2 file | Pins 4.2.2 hash |

Never update content at a versioned URL without updating the corresponding HTML and integrity metadata. Prefer filenames with versions or content hashes so each URL represents immutable content.

## 7. Troubleshooting with DevTools

DevTools helps determine what the browser fetched and why it rejected a resource.

### 7.1 Inspecting the Console

Open DevTools → Console and look for messages related to:

- Failed to find a valid digest in the `integrity` attribute.
- Cross-origin resource sharing (CORS) blocked.
- Failed to load resource, status 404 or 5xx.
- Certificate/TLS error, DNS failure, or timeout.
- Content Security Policy blocked script/style.

Exact messages vary by browser. Use the Console to classify the failure, then inspect the specific request in Network.

### 7.2 Inspecting Network

1. Open DevTools → Network.
2. Enable Preserve log if the page redirects or navigates.
3. Reload the page and filter by JS or CSS.
4. Select the failing request and inspect Request URL, Status, Initiator, and Response Headers.
5. Check whether the response redirected to an unexpected URL.
6. Open the Response/Preview tab if the browser allows viewing content.
7. Compare content, the hash in HTML, and the release artifact.

If a request is blocked before the response can be read due to CORS, the Network panel and Console usually indicate a CORS error. Do not assume a digest mismatch solely because a script failed to execute.

### 7.3 Inspecting attributes in Elements

Select the `script` or `link` element and confirm:

- `src` or `href` has the right versioned URL.
- `integrity` has the algorithm prefix and full Base64 string.
- `crossorigin` matches the credentials mode.
- No duplicate script with the same URL lacks integrity due to dynamic code injection.

Inspect both the initial HTML response and the DOM after JavaScript runs; a framework or loader might dynamically insert additional resource elements at runtime.

## 8. Independent verification with curl and OpenSSL

You can download an asset to recompute its digest:

```bash
curl -fsSL https://cdn.example.net/libs/widget-4.2.1.min.js -o widget.min.js
openssl dgst -sha384 -binary widget.min.js | openssl base64 -A
```

Compare the output against the hash in HTML. If they differ:

1. Confirm the URL and final redirect.
2. Compare the downloaded file against the release artifact.
3. Check whether the CDN minifies, rewrites, or optimizes responses.
4. Check whether caches and edge nodes serve identical content.
5. Check whether browser requests receive the same representation as curl.

curl does not enforce CORS or SRI. It helps retrieve the response and compare hashes, yet final results must be verified in a browser with the exact request mode and response headers.

### 8.1 Don't hash the wrong file

Common discrepancies:

- Hashing a source file while publishing a minified bundle.
- Hashing before the pipeline injects banners/version/build metadata.
- Hashing a local file while the CDN returns a different copy due to URL or cache.
- Copying a hash from a previous release.
- Pasting a hex digest instead of Base64.
- Adding whitespace or truncating Base64 characters when rendering HTML.

## 9. Fallback when a resource is blocked

When SRI fails, the browser does not automatically locate a replacement. If high availability is required, an approved fallback with its own integrity hash can be prepared.

Simple loader example:

```javascript
function loadPinnedScript(src, integrity) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.integrity = integrity;
    script.crossOrigin = "anonymous";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Pinned script failed"));
    document.head.append(script);
  });
}

async function loadWidget() {
  try {
    await loadPinnedScript(
      "https://cdn-a.example.net/widget-4.2.1.js",
      "sha384-PRIMARY_DIGEST"
    );
  } catch {
    await loadPinnedScript(
      "https://cdn-b.example.net/widget-4.2.1.js",
      "sha384-BACKUP_DIGEST"
    );
  }
}
```

Both digests must be generated and approved independently for the exact artifact at each URL. If both CDNs serve identical content bytes, the digests may match; if content differs, only use the verified digest for each copy.

### 9.1 Fallbacks are still subject to CSP and CORS

A fallback must still obey:

- CSP `script-src` must allow the backup source per the page's policy.
- The backup CDN's CORS response must match `crossorigin`.
- The backup script must have its own integrity metadata.
- The loader must never accept arbitrary URLs from query strings, messages, or untrusted data.
- Retry counts must be capped to prevent infinite loading loops.

Never build a fallback by removing `integrity`, calling `eval()`, or injecting HTML from unverified sources.

### 9.2 Do not hide incidents with fallbacks

If a primary asset unexpectedly mismatches, log the event, preserving the URL, timestamp, digest, and response for investigation. Fallbacks can maintain functionality, but should never erase evidence or suppress alerts about modified CDNs/assets.

## 10. Updating resources without causing integrity failures

SRI binds HTML to specific content bytes. Therefore, HTML and asset releases must be deployed consistently.

A typical safe order:

1. Build new assets with versioned or content-hashed URLs.
2. Compute digests from the final artifacts.
3. Upload new assets to all distribution locations.
4. Verify the new URLs return the exact content and CORS headers.
5. Release HTML referencing the new URLs and digests.
6. Retain old assets long enough for cached old HTML to continue working.
7. After the transition window, clean up old assets per retention policy.

If new HTML is released before new assets reach all CDN edges, users can hit 404s or mismatches. If old assets are overwritten at unversioned URLs, cached old HTML can suffer mismatches.

### 10.1 HTML caching and asset caching

Design separate caching policies:

- HTML typically needs revalidation or short cache lifetimes to update rapidly.
- Assets with content hashes in filenames can be cached long-term and immutable.
- Old versioned assets must be retained long enough for clients holding old HTML.
- Service workers must update cache versions atomically to avoid mixing new HTML with old assets.

### 10.2 Release manifest

The build pipeline should generate a manifest linking:

| Field | Example |
| --- | --- |
| Asset URL | `/assets/app.8c2f1.js` |
| Version/build ID | `release-2026.11.22.3` |
| Algorithm | `sha384` |
| Digest | Base64 digest |
| File size | Byte count of artifact |
| Build artifact checksum | Checksum used for pipeline verification |

The manifest helps reviewers confirm which artifact and release a hash in HTML originated from.

## 11. SRI, CSP, and related defense layers

SRI and Content Security Policy (CSP) answer two different questions:

| Mechanism | Controls |
| --- | --- |
| CSP `script-src` / `style-src` | Which sources may supply scripts or stylesheets; can restrict by origin, nonce, or hash depending on content type. |
| SRI `integrity` | Whether external resource content matches the pinned digest. |
| CORS | Which origins may use cross-origin responses based on request mode. |
| TLS | Whether the connection to the endpoint is encrypted and authenticated via certificate. |

Example CSP allowing scripts only from the application and CDN:

```http
Content-Security-Policy: script-src 'self' https://cdn.example.net
```

Then SRI pins the exact file from the CDN:

```html
<script
  src="https://cdn.example.net/widget-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

CSP permits the CDN source, while SRI verifies the content bytes of the specific resource. If CSP blocks the source, the request may be blocked before SRI even applies. If CSP permits it yet the digest is wrong, SRI still blocks the resource.

### 11.1 SRI does not verify inline scripts

SRI is designed for externally loaded resources through supported mechanisms. For inline scripts, use CSP nonces or CSP hashes per the proper deployment model. Do not put an `integrity` attribute on an inline script expecting it to pin inline content.

### 11.2 Subsequently loaded dependencies

Pinning an entry script should not be understood as automatically pinning every resource that script subsequently loads. For instance, a loader might create more script elements or import dependencies from another URL. Inventory the dependency graph, apply integrity metadata to suitable resources, and restrict sources via CSP.

## 12. Testing integrity failures in a lab

Run on a test page and assets you control. The goal is to observe the browser blocking a file when the digest mismatches.

### 12.1 Create a small JavaScript file

Create `integrity-demo.js`:

```javascript
console.log("Trusted demo asset loaded");
document.documentElement.dataset.integrityDemo = "loaded";
```

Compute the file's SHA-384:

```bash
openssl dgst -sha384 -binary integrity-demo.js | openssl base64 -A
```

Copy the Base64 result and prepend `sha384-`.

### 12.2 Embed the file with a valid hash

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>SRI test</title>
  </head>
  <body>
    <script
      src="/integrity-demo.js"
      integrity="sha384-PASTE_REAL_DIGEST_HERE"></script>
  </body>
</html>
```

When the hash matches, the Console logs the message and `document.documentElement.dataset.integrityDemo` has the value `loaded`.

### 12.3 Modify one byte in the file

Edit the JavaScript content, for example changing the log string to `Modified asset loaded`, while keeping the hash in HTML unchanged. Reload the page.

Expected outcome:

- The browser downloads the response.
- The actual digest does not match the hash metadata.
- The script does not execute.
- The Console logs an SRI error.
- The `integrityDemo` dataset attribute is not set to `loaded`.

Do not test by removing `integrity`; that removes the very check being observed.

### 12.4 Test CORS for a mock CDN

If you run the page and asset on different ports, they are two distinct origins. For a cross-origin script with SRI, configure the asset server to return valid CORS headers and add `crossorigin="anonymous"` to the element.

Try removing the CORS header to observe the request blocked due to CORS. Then restore CORS while keeping an invalid hash to distinguish a CORS failure from a digest mismatch.

### 12.5 Check error events

You can listen for events:

```javascript
const script = document.querySelector("#vendor-script");

script.addEventListener("load", () => {
  console.log("Script loaded and passed resource checks");
});

script.addEventListener("error", () => {
  console.error("Script resource failed to load or validate");
});
```

The `error` event alone does not definitively tell you the cause was a digest mismatch. Combine with Console and Network to classify CORS, network, CSP, and SRI errors.

## 13. Handling an integrity failure as an incident

If a production resource unexpectedly mismatches without an approved release, preserve evidence before remediating.

Response procedure:

1. Record the URL, hostname, timestamp, browser, request ID if available, and Console message.
2. Save the `integrity` value in the HTML currently being served.
3. Download and save the asset response through the failing delivery path.
4. Compute the response digest and compare against the trusted release artifact.
5. Check the CDN, storage buckets, deployment accounts, pipelines, and change history.
6. Determine whether the change was a legitimate release, cache inconsistency, or unapproved content.
7. If tampering is suspected, isolate or revoke the asset, audit access permissions, and rotate credentials/keys per the incident process.
8. Only release a new hash once the content has been reviewed and approved.

Never update the hash merely because a new digest is currently served by the CDN. Doing so can turn a malicious modification into trusted content.

### 13.1 Preserving evidence

Retain:

- The HTML response containing the URL and integrity metadata.
- The actual asset response and computed digest.
- Response headers, redirect chains, and cache headers.
- Timestamps, CDN edge/region, and request identifiers.
- Build artifacts, release manifests, and deployment history.

If the resource contains sensitive data or customer information, handle saved copies per internal data protection policies.

### 13.2 Once a legitimate release is confirmed

If the asset changed due to a valid release, generate a new digest from the approved artifact, publish new HTML with a versioned URL, verify CORS and SRI on staging, and deploy in order—uploading assets first and HTML second.

If the change is unexplained or its provenance cannot be determined, do not update the hash to silence the alert.

## 14. Automating checks in CI/CD

The pipeline should generate integrity metadata from build artifacts and re-verify before deployment.

Recommended steps:

1. Build assets once and store immutable artifacts.
2. Generate digests from the exact files in the artifact.
3. Generate HTML or a manifest referencing the digests.
4. Validate URLs, algorithms, and Base64 formatting.
5. Re-download assets from staging/CDN and compute digests again.
6. Compare downloaded digests against the manifest.
7. Verify CORS headers for cross-origin assets.
8. Run browser tests confirming scripts/styles are accepted.
9. Deploy assets first, HTML second.
10. Retain old assets during the cache transition period.

### 14.1 Verifying manifests with Node.js

Example script checking a file and generating SRI:

```javascript
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

async function sriFor(path) {
  const bytes = await readFile(path);
  const digest = createHash("sha384")
    .update(bytes)
    .digest("base64");
  return "sha384-" + digest;
}

const integrity = await sriFor("dist/widget.min.js");
console.log(integrity);
```

In a real pipeline, write the output to a manifest with a version/build ID and use the exact same artifact for uploading. Never rebuild files between hashing and publishing because the output may differ.

### 14.2 Post-deployment checks

After deploying to staging:

- Fetch the asset's public URL.
- Compute the digest from the received response.
- Compare against the digest in the manifest.
- Verify `Access-Control-Allow-Origin` when the asset is cross-origin.
- Open the page in a browser and check Console/Network.
- Test cold cache and warm cache, as well as edge/regions if using a CDN.

A unit test for a hash-generation function is insufficient to detect a CDN serving the wrong file. You must verify the artifact after it travels the full delivery path.

## 15. Common deployment mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Hashing before minification | Digest does not match production file. | Compute hashes after all transformation steps. |
| Overwriting old asset URLs | Cached HTML holds hashes that no longer match. | Use versioned/content-hashed URLs. |
| Forgetting `crossorigin` for CDNs | CORS/SRI cannot verify cross-origin responses. | Use `crossorigin="anonymous"` and configure CORS. |
| CDN missing CORS headers | Browser blocks request before using resource. | Configure proper ACAO on CDN/origin. |
| Using `Access-Control-Allow-Origin: *` with credentials | CORS rejects wildcard for credentialed responses. | Return specific origin and ACAC true if credentials are truly needed. |
| Pasting hex digests | Metadata does not conform to SRI format. | Use Base64 digests. |
| Updating hash to silence strange mismatches | May inadvertently trust modified assets. | Verify artifact/release before pinning new hash. |
| Fallback without hash | Backup becomes an unverified loading path. | Pin separate integrity for backups. |
| Testing only with curl | Misses browser CORS/SRI enforcement. | Run browser tests on staging. |
| Deleting old assets too early | Cached old HTML or service workers hit load errors. | Retain assets for cache transition/retention period. |

## 16. Resolution and prevention checklist

- [ ] Identify the exact failing URL and resource type.
- [ ] Distinguish digest mismatch from CORS, CSP, TLS, and network failures.
- [ ] Save served HTML along with integrity metadata.
- [ ] Download and save the asset response for comparison.
- [ ] Compare against artifacts and manifests from the approved release.
- [ ] Generate Base64 SHA-384 or SHA-512 from the final artifact.
- [ ] Set appropriate `crossorigin` for cross-origin resources.
- [ ] CDN server returns CORS headers matching the credentials mode.
- [ ] CSP still restricts required script/style sources.
- [ ] Fallbacks have independent integrity and restricted sources.
- [ ] Never drop integrity as a temporary fix.
- [ ] Asset URLs are versioned or content-hashed.
- [ ] Upload assets before releasing new HTML.
- [ ] Retain old assets long enough for old HTML/caches.
- [ ] CI/CD verifies digests both before and after publishing.
- [ ] Browser tests confirm scripts/styles are blocked on wrong digests.

## 17. Self-check questions

1. What does SRI check before the browser uses a script or stylesheet?
2. Why does HTTPS not automatically detect when a CDN library's content is replaced?
3. How does the browser handle a script when the digest does not match?
4. How does an integrity mismatch differ from a CORS failure or network failure?
5. Why must hashes be generated from the final artifact after build?
6. Why does cross-origin SRI require CORS and the `crossorigin` attribute?
7. How do `anonymous` and `use-credentials` differ in credentials mode?
8. Why does successful CORS not prove script content is trustworthy?
9. Why shouldn't you update a new hash before verifying the asset?
10. Why do fallbacks also need integrity metadata?
11. How do you deploy HTML and assets without creating cache mismatches?
12. What evidence should be preserved when an integrity failure occurs in production?

## 18. Summary

An integrity failure occurs when the browser cannot verify resource content against a pinned hash or cannot download/inspect the response under required policies. With SRI, the browser blocks script execution or stylesheet application when a digest is invalid. Distinguish digest errors from CORS, CSP, TLS, network, and cache issues before fixing.

Generate Base64 SHA-384/SHA-512 hashes from the final post-build artifact, place metadata into `integrity`, and use `crossorigin="anonymous"` for most public CDN resources. If cross-origin credentials are needed, configure CORS with a specific origin and `Access-Control-Allow-Credentials: true`. SRI complements CSP and TLS; it does not replace protecting HTML or verifying releases.

When encountering an unexpected mismatch, save the response and metadata, compare against the approved artifact, and only then decide to update the hash. In CI/CD, generate manifests automatically, verify digests post-publish, deploy assets before HTML, and retain old versions during cache transitions. Never delete the integrity attribute or pin an unverified digest just to get the page working again.
