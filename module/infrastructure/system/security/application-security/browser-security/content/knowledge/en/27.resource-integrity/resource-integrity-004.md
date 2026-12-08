# Hash verification

> **Chapter:** Resource integrity  
> **Lesson:** Hash verification — verifying external resource integrity with Subresource Integrity (SRI)  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyze security boundaries between browser, origin, cookie, and web application to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, clickjacking with CSP, Trusted Types, security headers, and verify actual behavior.

## Learning objectives

After this lesson, you will be able to:

1. Explain hash verification and the purpose of Subresource Integrity (SRI).
2. Distinguish resource hashes from digital signatures, TLS, and publisher authentication.
3. Read integrity metadata syntax and the SHA-256, SHA-384, and SHA-512 algorithms.
4. Generate hashes from the exact bytes of a file and place them in the `integrity` attribute.
5. Apply SRI to scripts and stylesheets, including resources loaded from CDNs.
6. Explain why cross-origin resources require valid CORS responses for the browser to verify SRI.
7. Understand how browsers process multiple hashes, invalid hashes, redirects, and changed resource content.
8. Integrate hashes into the build/release pipeline and update them in sync when upgrading dependency versions.
9. Inspect SRI with DevTools and reproduce hash mismatch errors locally.
10. Recognize SRI's limits and combine it with CSP, HTTPS, dependency controls, and HTML protection.

## 1. What is hash verification?

**Hash verification** is the act of computing a digest from data and comparing it against an expected digest stored or distributed through a trusted channel. If the data changes, the digest typically changes as well, helping detect content that no longer matches the approved version.

On the web, **Subresource Integrity (SRI)** allows page authors to declare the expected hash of an external resource, such as JavaScript or CSS. The browser downloads the resource, computes the hash over the received content, and compares it against the metadata in the HTML. If no valid digest matches, the browser does not use that resource.

Example:

```html
<script
  src="https://cdn.example.net/lib/4.2.1/lib.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
></script>
```

`sha384-BASE64_DIGEST` is only a placeholder in the example. When deploying, replace it with the Base64 digest generated from the exact released file.

SRI is particularly useful when loading libraries from a CDN or a host different from the application. If content on the CDN is modified unexpectedly, the hash in the HTML serves as the reference value for the browser to detect the discrepancy.

### 1.1. When does the browser verify?

Basic flow:

```mermaid
sequenceDiagram
    participant H as HTML document
    participant B as Browser
    participant R as Resource host
    H->>B: URL + integrity metadata
    B->>R: Fetch script / stylesheet
    R-->>B: Resource response
    B->>B: Compute digest from response body
    B->>B: Compare against integrity metadata
    alt Valid matching digest exists
        B->>B: Allow resource usage
    else No valid matching digest
        B->>B: Block resource and log error
    end
```

For scripts, the browser must complete integrity verification before executing the content. For stylesheets, the browser verifies before applying the stylesheet. Thus, code or CSS that fails the hash check will not be used under the SRI mechanism.

### 1.2. What scenarios does SRI protect against?

SRI helps detect cases where the downloaded resource differs from what the page specified, for example:

- A CDN is compromised and returns a modified JavaScript file.
- A library version on an external host has its content replaced while keeping the same URL.
- A cache or resource distribution system serves the wrong artifact.
- A dependency is modified outside the approved release process.
- An unintended change occurs in the CSS or JavaScript file publishing pipeline.

A critical precondition is that **the HTML containing the integrity metadata must be protected**. If an attacker can alter both the HTML and the integrity attribute, they can swap both the resource and the expected hash. Therefore, SRI is a protection layer for resources, not a substitute for HTTPS, application origin security, CSP, or release process controls.

## 2. Hashes, digests, and integrity metadata

A hash function takes data of arbitrary length and produces a fixed-length digest. SRI uses digests represented in the metadata of the `integrity` attribute.

Structural example:

```text
sha384-<Base64 digest>
```

The metadata consists of:

- Algorithm name: `sha256`, `sha384`, or `sha512`.
- A hyphen separator.
- Base64-encoded digest.

Digests in SRI use Base64, not the hex strings commonly seen in some hashing commands.

### 2.1. Algorithms used in SRI

| Algorithm | Digest length | Notes |
|---|---:|---|
| SHA-256 | 256 bits | Widely supported; strong enough for general integrity verification |
| SHA-384 | 384 bits | Common choice in SRI examples |
| SHA-512 | 512 bits | Longer digest, also supported in SRI |

Do not use MD5 or SHA-1 as integrity metadata. They are not suitable choices for integrity verification today.

### 2.2. Hashing is not encryption

A hash function does not encrypt data and does not use a secret key:

- You cannot decrypt a digest to recover the original content.
- The same input bytes with the same algorithm produce the same digest.
- A small change in input bytes usually produces a very different digest.
- A digest does not tell you who created the file or who is authorized to publish it.

SRI uses hashes to compare content. It is not a digital signature and does not authenticate the identity of the provider.

### 2.3. Hashing is not a digital signature

| Mechanism | What is verified | Authenticates publisher? |
|---|---|---|
| Raw hash | Whether content matches a reference digest | No, if the digest is unprotected |
| SRI | Whether the resource matches the hash declared in HTML | Does not automatically authenticate publisher |
| Digital signature | Data was signed by a private key corresponding to a trusted public key and is unaltered | Yes, if trust chain/keys are verified properly |
| TLS | Connection to an authenticated endpoint is encrypted and integrity-protected | Authenticates endpoint via certificate |

An SRI digest is only trustworthy when the HTML containing it is delivered through a trusted channel and process. If the HTML is altered, the hash value can be altered too.

## 3. The integrity attribute in HTML

SRI is declared using the `integrity` attribute on supported elements, most commonly `script` and `link rel="stylesheet"`.

### 3.1. External scripts

Example:

```html
<script
  src="/assets/app-v4.2.1.min.js"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_DIGEST"
></script>
```

When the resource is downloaded, the browser computes the digest and compares it against the metadata. If the file changes by even a single byte, the digest generally no longer matches and the browser blocks execution.

SRI applies to external script resources. Do not use this attribute to check inline script content:

```html
<script>
  console.log('inline code');
</script>
```

For inline scripts, CSP hash sources or nonces are the appropriate mechanisms to control execution; SRI does not replace CSP.

### 3.2. External stylesheets

Example:

```html
<link
  rel="stylesheet"
  href="https://cdn.example.net/ui/4.2.1/theme.min.css"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_DIGEST"
  crossorigin="anonymous"
>

```

If the stylesheet returns content that does not match the hash, the browser does not apply that stylesheet. This may leave the UI unstyled, but prevents unapproved CSS versions from being used silently.

### 3.3. Same-origin and cross-origin resources

For same-origin resources, the browser can verify SRI directly without needing CORS.

For cross-origin resources, the browser needs a valid CORS response in order to use the response during integrity verification. Therefore, cross-origin SRI usually accompanies the `crossorigin` attribute, and the resource server must allow the page's origin.

Do not confuse the two conditions:

- SRI checks whether the resource content matches the expected hash.
- CORS determines whether the browser is permitted to use the cross-origin response in CORS mode.

Having CORS does not mean the content is integrity-verified; having a hash does not mean the browser is allowed to read a cross-origin response if CORS is invalid.

## 4. CORS when verifying cross-origin resources

When a page loads a script or stylesheet from another origin, the browser needs to know whether the response is allowed to be used in CORS mode. With cross-origin SRI, the resource server must return appropriate CORS headers; otherwise, the browser cannot complete the required verification.

### 4.1. HTML configuration

Example loading a script from a CDN:

```html
<script
  src="https://cdn.example.net/lib/4.2.1/lib.min.js"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_DIGEST"
  crossorigin="anonymous"
></script>
```

`crossorigin="anonymous"` requests the resource in CORS mode without sending cross-origin credentials. This is the usual choice for public CDN libraries.

### 4.2. Resource server configuration

The CDN can return:

```http
Access-Control-Allow-Origin: *
```

Or allow only a specific origin:

```http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
```

If the server returns a specific origin per request, `Vary: Origin` helps caches distinguish responses by the Origin value. Never arbitrarily reflect any Origin value without an allowlist.

For public resources, `Access-Control-Allow-Origin: *` is typically suitable when requests do not carry credentials. If the response uses credentials, wildcard is invalid.

### 4.3. When to use use-credentials?

`crossorigin="use-credentials"` requests CORS mode with credentials. A cross-origin response then needs:

```http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` for credentialed responses. Only use credentials when the resource truly requires cookies or HTTP authentication; public JavaScript libraries rarely need them.

Remember: SRI is not a cookie authentication mechanism, and CORS does not replace hash verification. Each mechanism addresses a different part of the request.

### 4.4. Module scripts and CORS

Module scripts are loaded via CORS. When a module or its dependencies reside on another origin, the server must configure CORS accordingly. If using SRI on the entry module, valid CORS responses are still required.

With a module graph, do not assume the entry module's hash automatically covers every imported module. Check how the bundler/build pipeline publishes the graph, or generate versioned bundle artifacts with clear integrity metadata for directly loaded resources.

## 5. How does the browser handle multiple hashes?

The `integrity` attribute can contain multiple metadata entries separated by whitespace.

Illustrative example:

```html
<script
  src="/assets/library.min.js"
  integrity="sha256-SHA256_BASE64 sha384-SHA384_BASE64 sha512-SHA512_BASE64"
></script>
```

When multiple algorithms are present, the browser chooses the strongest algorithm group present in the metadata and compares against digests in that group. With multiple digests of the same strongest algorithm level, matching just one digest is sufficient for verification.

The strength ordering is typically evaluated as:

```text
sha512 > sha384 > sha256
```

For example, if the metadata contains both SHA-256 and SHA-512, the browser uses SHA-512 to decide. A matching SHA-256 digest will not rescue a case where the strongest SHA-512 digest fails to match.

### 5.1. Why can multiple hashes be useful?

Multiple digests with the same algorithm can allow any one of several contents to be accepted, though it is important to understand that this expands the set of valid contents.

Multiple algorithms are sometimes used during compatibility transitions. However, do not add a weaker hash as a fallback expecting the browser to use it when the stronger hash fails. Generate metadata intentionally, keep only digests genuinely needed, and manage them in the build pipeline.

### 5.2. What happens if the hash is wrong?

If no valid digest matches the resource:

- The browser blocks the script before execution.
- The browser does not apply the invalid stylesheet.
- The Console logs an integrity mismatch message.
- The Network panel may still show the resource request returned successfully, because the failure occurs at the verification step after receiving the response.

HTTP 200 does not prove SRI succeeded. Both the Console and resource behavior must be checked.

## 6. Generating hashes from the exact file

Hashes must be computed on the **bytes of the actual artifact being released**. Do not type digests by hand, do not hash the URL, and do not compute them over content altered after the build.

### 6.1. Using Node.js

Example script to generate integrity metadata:

```js
const fs = require('node:fs');
const crypto = require('node:crypto');

const filePath = process.argv[2];
const algorithm = process.argv[3] || 'sha384';

if (!filePath) {
  throw new Error('Usage: node sri-hash.js <file> [sha256|sha384|sha512]');
}

if (!['sha256', 'sha384', 'sha512'].includes(algorithm)) {
  throw new Error('Unsupported SRI hash algorithm');
}

const fileBytes = fs.readFileSync(filePath);
const digest = crypto
  .createHash(algorithm)
  .update(fileBytes)
  .digest('base64');

process.stdout.write(algorithm + '-' + digest + '\n');
```

Run:

```bash
node sri-hash.js dist/vendor.min.js sha384
```

Output has the form:

```text
sha384-BASE64_DIGEST_FROM_REAL_FILE
```

Copy the entire output token into the `integrity` attribute. The script reads the file as raw bytes without decoding to text and re-encoding; this avoids inadvertently changing newlines or encoding before hashing.

### 6.2. Using OpenSSL

In environments with OpenSSL:

```bash
openssl dgst -sha384 -binary dist/vendor.min.js | openssl base64 -A
```

The command output is only the Base64 digest. Prepend the `sha384-` prefix to form the integrity metadata.

Do not copy hex output from `Get-FileHash` or `sha256sum` directly into an SRI attribute; SRI requires a Base64 digest.

### 6.3. Hash the final artifact

A build process might include:

1. Installing dependencies per the lockfile.
2. Building/minifying/bundling.
3. Producing the final artifact.
4. Computing SRI on that artifact.
5. Generating HTML/manifest containing URL, version, and integrity metadata.
6. Publishing artifact and HTML in sync.
7. Testing the actual response from the CDN/origin.

If you compute the hash before minifying or compressing content during the build step, the digest will not match the final artifact.

HTTP gzip/Brotli is transport content encoding; the browser decodes the response before processing the resource content. The hash must match the bytes of the resource file after build transformations, not the compressed bytes on the wire.

### 6.4. Example HTML with build-generated hash

```html
<script
  src="/assets/vendor.4.2.1.min.js"
  integrity="sha384-PASTE_DIGEST_GENERATED_BY_BUILD"
></script>
```

Filenames with version/hash in the URL simplify caching and rollbacks. SRI still adds distinct value: if the same URL returns content different from the pinned artifact, the browser detects the mismatch.

## 7. Managing dependency and CDN changes

SRI only works smoothly when HTML and artifacts are released consistently.

### 7.1. Pin versions instead of floating URLs

Use specific versioned URLs:

```html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-EXPECTED_DIGEST"
  crossorigin="anonymous"
></script>
```

Avoid URLs like `/library/latest/library.min.js` if the provider can replace content without changing the URL. Versioned URLs make it clear exactly which artifact is being requested.

### 7.2. Update the hash when upgrading versions

Dependency upgrade workflow:

1. Choose the new version and inspect release notes.
2. Download or build the exact versioned artifact.
3. Generate the hash from the final file.
4. Update the URL and integrity metadata in the same change.
5. Test in a staging browser.
6. Release HTML and resources in an order ensuring there is no window pointing to an unavailable artifact.
7. Monitor for integrity mismatch errors after deployment.

If you change only the URL while keeping the old hash, the browser will block the resource. If you change only the hash while the URL still points to old content, the browser may block it as well. Both values must be managed as a pair.

### 7.3. Do not auto-update hashes from unverified sources

An automated bot that downloads a new file and writes its hash into HTML without review can turn a compromised dependency into accepted content.

The pipeline should verify the release source, lockfile, package checksum/signature if available, review changes, and produce reproducible artifacts. SRI protects the browser from discrepancies between HTML and resources; it does not replace dependency verification processes.

## 8. Dynamically loading scripts with SRI

Some applications create script elements via JavaScript instead of declaring them directly in HTML. Integrity metadata can be attached before adding the element to the document:

```js
function loadPinnedScript(src, integrity) {
  const script = document.createElement('script');

  script.integrity = integrity;
  script.crossOrigin = 'anonymous';
  script.src = src;

  script.addEventListener('load', () => {
    console.log('Script loaded and passed integrity check');
  });

  script.addEventListener('error', () => {
    console.error('Failed to load script or integrity/CORS check failed');
  });

  document.head.append(script);
}

loadPinnedScript(
  'https://cdn.example.net/lib/4.2.1/lib.min.js',
  'sha384-REPLACE_WITH_REAL_BASE64_DIGEST'
);
```

This example is only suitable when the URL and hash are application-controlled values. If a URL comes from user data, validate the URL with a parser and allowlist origin/path before creating the script. Never let a user supply both URL and hash and treat them as a trusted script source.

### 8.1. Set attributes before appending

Configure `integrity`, `crossOrigin`, and related attributes before inserting the element into the DOM. Once the element is attached to the document, the browser can start fetching immediately.

Do not append the script and update integrity metadata afterward; the request may already have begun without the intended metadata.

### 8.2. Modules and dependency graphs

For module scripts, the integrity attribute on the module element helps verify the directly referenced module resource. Imported child modules trigger separate fetches; do not assume a single digest on the entry module automatically verifies every file in the graph.

You can reduce complexity by bundling dependencies into co-released artifacts, pinning versions, and generating integrity metadata for each directly loaded resource. If using import maps or integrity mechanisms for module graphs, verify browser support and exact build outputs.

## 9. Combining SRI with CSP

CSP and SRI complement each other:

- CSP controls which sources and types of scripts/styles a document may load or execute.
- SRI checks whether a resource's content matches an expected digest.
- HTTPS protects transport to the endpoint.
- Dependency and release controls protect artifact selection, building, and publishing.

Example policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'none'
```

The policy permits loading scripts from the CDN host. The integrity attribute on the script element further pins the specific content of the downloaded file.

If CSP disallows the host, SRI cannot override CSP's decision. If CSP allows the host but the hash does not match, the browser still blocks the resource due to SRI.

### 9.1. SRI is not a replacement for CSP hashes on inline scripts

Inline script example:

```html
<script>
  initializeApplication();
</script>
```

You cannot add an integrity attribute to an inline script to verify it. Use a CSP nonce or appropriate hash source to control inline scripts.

CSP hash sources and SRI both use hashes, but serve different contexts:

| Mechanism | Target checked |
|---|---|
| SRI integrity metadata | Content of externally fetched resources |
| CSP hash source | Inline script/style content permitted to execute/apply under policy |

Do not confuse the two hash types or take an SRI token and assume it has been properly added to CSP.

## 10. SRI and response variations

The hash must match the resource content that the browser actually receives to use. A single URL can return different content depending on time, CDN region, cookies, or request headers; this is why immutable artifacts should be published.

### 10.1. CDN rewrites or content optimization

Some CDNs may minify, rewrite, insert banners, change newlines, or generate file variants based on configuration. These byte changes can cause hashes to mismatch even when the code looks functionally equivalent.

When using SRI:

- Disable automatic content-modification features if they alter pinned artifacts.
- Verify files after the final build/minification steps.
- Inspect the actual response body through production/staging endpoints.
- Do not hash a local copy and assume the CDN always serves those exact bytes.

Standard gzip/Brotli transport compression is decoded by the browser before checking content. What must match is the resource artifact after build transformations, not the compressed bytes on the wire.

### 10.2. Redirects and final URLs

A resource can redirect from an initial URL to another URL. The browser verifies the final fetched content against integrity metadata; redirects can also trigger CORS requirements at the destination origin.

Inspect the redirect chain, final hostname, and CORS headers of the final response. For critical dependencies, use stable versioned URLs and avoid unnecessary redirects.

### 10.3. Caching and versioning

SRI does not replace a caching strategy. Use URLs containing versions or content hashes for long-lived caching of immutable artifacts. When an artifact changes, create a new URL and new integrity metadata.

If the same URL is reused for different content, caches and rollouts can create situations where some users receive new HTML with old resources, or vice versa. Release in a safe order and retain old artifacts while old HTML can still be served.

## 11. Security limitations and assumptions of SRI

SRI verifies a specific resource. It is not a code sandbox and does not turn a dangerous dependency into a safe one.

### 11.1. SRI does not protect the HTML containing the hash

If an attacker can modify the HTML document, they can:

- Change the script URL.
- Change the integrity metadata.
- Insert new inline scripts.
- Remove the integrity attribute.
- Alter application logic to load different resources.

Therefore, you must protect the application origin, TLS, deployment server, templates, and HTML generation pipeline.

### 11.2. SRI does not evaluate code behavior

A malicious file still passes SRI if its digest was approved and placed in the HTML. A hash only answers "does the content match the pinned version," not "is the content safe."

Dependency reviews, publishing source verification, lockfiles, vulnerability scanning, code reviews, and publish permission controls remain necessary.

### 11.3. SRI does not automatically verify child dependencies

If a pinned script loads additional scripts by creating dynamic elements, or a module imports other files, the digest on the initial resource does not automatically guarantee the content of child resources.

Pin each directly loaded resource where possible, bundle dependencies, restrict sources with CSP, and audit the dependency graph.

### 11.4. SRI does not replace HTTPS or CORS

- HTTPS protects the connection and authenticates the endpoint.
- CORS permits the browser to use cross-origin responses per server policy.
- SRI checks whether response content matches the digest.
- CSP restricts resource sources and script/style behavior.

If the endpoint is spoofed or CORS is invalid, SRI does not make that response permissible to use.

### 11.5. SRI does not apply to all content types

SRI is mainly used for external scripts and stylesheets via supported HTML elements. It is not a general-purpose attribute to verify arbitrary fetch responses, JSON APIs, images, or arbitrary content.

For data loaded with fetch, an application can compute and compare hashes itself, but must design its own verification workflow, including protecting the expected digest and handling responses. Do not treat custom-written code as native browser SRI.

## 12. Troubleshooting: why does an integrity check fail?

When the Console reports an integrity mismatch or a resource fails to load, check in order:

1. **Digest format:** does metadata match algorithm-hyphen-Base64?
2. **Input file:** was the hash computed from the exact post-build/minification file?
3. **Algorithm:** is the algorithm among SHA-256/384/512?
4. **Multiple hashes:** is a stronger hash wrong while a weaker hash matches?
5. **URL/version:** does the URL point to the exact expected artifact?
6. **CDN transformation:** does the CDN minify, rewrite, or serve another variant?
7. **Redirect:** does the final response come from a different host or file?
8. **CORS:** does a cross-origin resource have an appropriate ACAO?
9. **Credentials:** is `use-credentials` used while the server returns wildcard or lacks ACAC?
10. **CSP:** is `script-src` or `style-src` blocking the host?
11. **Cache/deploy:** were HTML and resources released out of sync?
12. **Console/Network:** is the error an integrity mismatch, CORS, CSP, DNS/TLS, or HTTP status?

Do not fix by removing the integrity attribute or changing the hash to a value taken directly from the suspect response. Verify the source artifact through an approved release, and only then generate a new hash.

## 13. Practice A — Generate a hash and pin a local script

Use a separate lab directory and a harmless JavaScript file you create yourself.

### Step 1: Create the resource

Create `app.js`:

```js
document.documentElement.dataset.sriDemo = 'loaded';
console.log('SRI demo script loaded');
```

### Step 2: Generate the digest

Use the Node.js script from section 6 to generate SHA-384:

```bash
node sri-hash.js app.js sha384
```

Copy the entire output token.

### Step 3: Create the HTML page

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>SRI local demo</title>
</head>
<body>
  <h1>Subresource Integrity demo</h1>
  <script
    src="./app.js"
    integrity="sha384-PASTE_REAL_DIGEST_HERE"
  ></script>
</body>
</html>
```

Replace the placeholder with the real token just generated. Serve the directory via a simple local HTTP server instead of opening via `file://` so DevTools and fetch behavior are easy to observe.

### Expected outcome

- The browser loads `app.js`.
- The Console displays the script's message.
- The HTML element has the attribute `data-sri-demo="loaded"`.
- No integrity mismatch errors occur.

## 14. Practice B — Intentionally trigger a hash mismatch

1. Keep the HTML and integrity metadata unchanged.
2. Change one character in `app.js` and save the file.
3. Reload the page with cache disabled in DevTools.
4. Observe the Console.
5. Verify the script does not execute and the `data-sri-demo` attribute is not created.
6. Restore the original file or recompute the hash from an approved artifact.

This lab proves the browser checks resource bytes. Changing even a single character is enough to alter the digest.

## 15. Practice C — SRI with cross-origin CDN and CORS

Run on staging or two local hosts on different ports that you control.

### Step 1: Create two origins

- Application origin serving HTML, e.g., `http://localhost:3000`.
- Resource origin serving JavaScript, e.g., `http://localhost:4000`.

Two different ports create two different origins.

### Step 2: Allow CORS on the resource server

The JavaScript response from port 4000 returns:

```http
Access-Control-Allow-Origin: http://localhost:3000
Vary: Origin
```

### Step 3: Load script with SRI

```html
<script
  src="http://localhost:4000/app.js"
  integrity="sha384-PASTE_REAL_DIGEST_HERE"
  crossorigin="anonymous"
></script>
```

1. Generate the hash from the exact app.js file served on port 4000.
2. Open the page on port 3000.
3. Verify the script runs when both CORS and the hash are valid.
4. Remove the Access-Control-Allow-Origin header and reload.
5. Observe the browser reporting a CORS error and not using the script.
6. Restore the CORS header, modify one byte in the file, and verify the integrity mismatch error.

These two separate tests show that CORS and SRI are independent requirements.

## 16. Practice D — Dynamically load a script with integrity

Use the local file hashed in lab A:

```js
const script = document.createElement('script');
script.integrity = 'sha384-PASTE_REAL_DIGEST_HERE';
script.src = './app.js';

script.addEventListener('load', () => {
  console.log('Dynamic script loaded');
});

script.addEventListener('error', () => {
  console.error('Dynamic script blocked or failed');
});

document.head.append(script);
```

1. Set integrity before appending.
2. Reload the page and verify the script runs.
3. Change one byte in the file, keeping the old hash.
4. Reload and verify the error event fires.
5. If using a cross-origin resource, add `script.crossOrigin = 'anonymous'` and configure CORS on the server.

## 17. Hash verification review checklist

| Item | Question to answer |
|---|---|
| Resource | Which resources need to be pinned with SRI? |
| Artifact | Was the hash generated from the final file after build/minification? |
| Algorithm | Are SHA-256, SHA-384, or SHA-512 used? |
| Encoding | Is the digest Base64-encoded in the proper format? |
| HTML | Is integrity metadata in HTML protected via HTTPS and deployment controls? |
| Cross-origin | Do out-of-origin scripts/stylesheets have an appropriate `crossorigin`? |
| CORS | Does the resource server have accurate ACAO and Vary when needed? |
| Credentials | Is `use-credentials` truly needed? Are CORS headers appropriate? |
| Version | Are dependency URLs pinned to immutable versions? |
| CDN | Does the CDN alter bytes after the hash is generated? |
| Dynamic load | Do dynamically created scripts receive integrity and crossorigin before appending? |
| Module graph | Are child modules managed individually in build/release? |
| CSP | Does CSP restrict script/style sources independently of SRI? |
| Cache | Are HTML and artifacts released in sync, retaining old versions appropriately? |
| Verification | Have valid hash, invalid hash, missing CORS, and Console/Network been tested? |
| Operations | Are there processes for review, rollback, and hash regeneration on dependency upgrades? |

## 18. Self-check questions

**1.** What is Subresource Integrity used for?  
**Answer:** The browser compares the hash of a downloaded script/stylesheet against declared integrity metadata to detect mismatched content.

**2.** Does SRI use hex or Base64 digests?  
**Answer:** SRI uses Base64 digests after the algorithm name and a hyphen.

**3.** Which algorithms are commonly used in SRI?  
**Answer:** SHA-256, SHA-384, and SHA-512.

**4.** Is SRI a digital signature?  
**Answer:** No. SRI verifies that content matches a digest in HTML; it does not inherently authenticate publisher identity.

**5.** Why must HTML containing integrity metadata be protected?  
**Answer:** If an attacker can edit HTML, they can change both the URL and the expected hash to accept a different resource.

**6.** Why does cross-origin SRI require CORS?  
**Answer:** The browser needs a valid CORS response to verify and use a cross-origin resource under the SRI mechanism.

**7.** What does `crossorigin="anonymous"` mean?  
**Answer:** It requests a CORS fetch without sending cross-origin credentials; the server can permit public resources via wildcard ACAO.

**8.** If both SHA-256 and SHA-512 are present, which group does the browser select?  
**Answer:** The browser uses the strongest algorithm present in the metadata, which in this example is SHA-512.

**9.** Will the hash still match if only a single whitespace character changes in the file?  
**Answer:** Usually no. SRI verifies resource bytes, so byte changes typically alter the digest.

**10.** Does SRI protect inline scripts?  
**Answer:** No. Use CSP nonces or hash sources to control inline scripts.

**11.** Does SRI automatically protect every dependency subsequently loaded by a script?  
**Answer:** No. Separately loaded child resources must have their own integrity management or be bundled into a pinned artifact.

**12.** Why shouldn't you automatically pull a hash from a suspect CDN and update the HTML?  
**Answer:** Doing so could approve modified content; hashes must be generated from verified and reviewed source artifacts.

## Key takeaways

**SRI tells the browser exactly which script or stylesheet content is permitted to be used.** The browser computes a digest from the received resource and compares it against Base64-encoded SHA-256/384/512 metadata in HTML. A wrong hash causes the resource to be blocked before the script runs or the stylesheet is applied.

For cross-origin resources, valid CORS must be configured and `crossorigin="anonymous"` is typically used. Hashes must be generated from the final post-build artifact, then updated in sync with URLs and HTML during release. SRI does not authenticate the publisher, does not protect the HTML containing the hash, does not check whether code is safe, and does not automatically cover child dependencies. Combine SRI with HTTPS, CSP, lockfiles, dependency reviews, trusted release pipelines, and testing on target browsers.
