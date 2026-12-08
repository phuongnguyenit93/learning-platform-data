# Subresource Integrity: verifying script and stylesheet content before use

> **Chapter:** Resource integrity  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between browser, origin, cookie, and web application to understand Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, clickjacking with CSP, Trusted Types, security headers, and verify actual behavior.

**Subresource Integrity (SRI)** allows a website to declare in advance the exact content that a browser must receive from an external resource. The application provides a cryptographic digest in the **integrity** attribute. The browser downloads the resource, recomputes the hash over the received content, and only executes the script or applies the stylesheet when the digest matches.

SRI is especially useful when loading JavaScript or CSS libraries from a CDN. If the CDN is compromised, a file is replaced, or content is modified unexpectedly, the browser detects the mismatch and refuses to use the resource. SRI therefore acts as a browser-side software supply chain protection layer.

SRI does not authenticate the entire website, does not replace HTTPS/CSP/CORS, and does not automatically protect dependencies that a script subsequently loads at runtime. The hash value must be generated from the exact final released file, reviewed alongside dependency changes, and updated in sync with the versioned URL.

## Learning objectives

After this lesson, learners can:

1. Explain how SRI protects external resources by comparing content against a declared hash.
2. Use SHA-256, SHA-384, or SHA-512 to generate integrity metadata.
3. Attach the integrity attribute to scripts and stylesheets.
4. Understand why cross-origin resources with SRI must use CORS and usually require crossorigin="anonymous".
5. Distinguish the roles of SRI, CORS, CSP, HTTPS, and package lockfiles.
6. Understand how the browser selects the strongest hash algorithm and handles multiple hashes.
7. Identify risks when a CDN minifies, rewrites, or alters content.
8. Use the Fetch API integrity option to verify fetched responses.
9. Understand the limits of SRI with module graphs, dynamically loaded scripts, and transitive dependencies.
10. Deploy Integrity-Policy in Report-Only mode when target browsers support it.
11. Practice generating hashes and observing the browser reject scripts with modified content.

## 1. What risk does SRI solve?

### 1.1 Trusting a CDN does not mean trusting all content the CDN returns

A website often loads libraries from external services:

~~~html
<script src="https://cdn.example.net/library.js"></script>
<link rel="stylesheet" href="https://cdn.example.net/theme.css">
~~~

This reduces load on the application server and takes advantage of CDN caching. However, the browser will use whatever content the CDN returns at request time.

If an attacker gains administrative access to the CDN, compromises a provider account, modifies object storage, or alters responses via an intermediary system, the file can contain malicious code. A third-party script running in the application's document usually has very broad privileges: it can read the DOM, manipulate the UI, and send requests with the page's permissions.

SRI lets the application explicitly state: "Only use this file if the bytes received match the version approved by this release."

### 1.2 The browser checks before executing or applying

Basic flow:

~~~text
HTML document
    |
    | src + integrity metadata
    v
Browser downloads resource
    |
    v
Compute SHA-256 / SHA-384 / SHA-512
    |
    v
Compare digest against integrity metadata
    |
    +---- Match ----> Execute script / apply stylesheet
    |
    +---- Mismatch -> Reject resource, raise network error
~~~

For scripts, the browser verifies before execution. For stylesheets, the browser verifies before applying. When the hash does not match, the resource is rejected and an integrity check failed message typically appears in the DevTools Console.

SRI checks the downloaded content. It does not check whether the file is safe in terms of logic. If the development team intentionally includes a malicious library in a release and updates the corresponding hash, SRI still confirms the exact declared bytes.

### 1.3 HTTPS and SRI solve two different risks

HTTPS/TLS authenticates the server and protects the connection from eavesdropping or tampering in transit. SRI verifies that the resource content matches the digest declared by the page.

| Mechanism | What is protected |
|---|---|
| HTTPS/TLS | Connection to the server, confidentiality and integrity of transmitted data |
| SRI | Exact content of a resource with integrity metadata |
| CORS | Permission to share cross-origin responses with scripts/requestors |
| CSP | Sources and types of resources allowed to load/execute |
| Dependency lockfile | Dependency versions selected during install/build |

SRI should be delivered over a trusted HTTPS page. If HTML and hashes are sent over HTTP, an attacker on the network path can modify both the resource and the hash, defeating the verification.

## 2. Integrity metadata and hash algorithms

### 2.1 Structure of a digest

An integrity value has the form:

~~~text
<algorithm>-<base64-digest>
~~~

Structural example:

~~~html
<script
  src="https://cdn.example.net/library.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

Currently standardized SRI algorithms:

| Algorithm | Digest length | Notes |
|---|---:|---|
| SHA-256 | 256 bits | Valid, but weaker than the other two options |
| SHA-384 | 384 bits | Good practical baseline choice |
| SHA-512 | 512 bits | Stronger than SHA-384, longer digest |

Do not use MD5 or SHA-1 for SRI. These algorithms are no longer suitable for cryptographic integrity verification.

### 2.2 The browser selects the strongest algorithm present in metadata

An attribute can contain multiple hashes, separated by whitespace:

~~~html
<script
  src="https://cdn.example.net/library.js"
  integrity="
    sha256-SHA256_DIGEST
    sha384-SHA384_DIGEST
    sha512-SHA512_DIGEST"
  crossorigin="anonymous"></script>
~~~

The browser selects the group of hashes using the strongest algorithm it supports in the metadata. According to the current order:

~~~text
SHA-256 < SHA-384 < SHA-512
~~~

If SHA-512 is present, a modern browser will check the SHA-512 digests and ignore the SHA-256/SHA-384 digests in the same metadata. Therefore, you cannot rely on the browser automatically falling back to SHA-384 when SHA-512 is present but does not match.

Multiple digests of the same strongest algorithm can be provided to accept any one of several approved payloads, for example when a CDN has two valid versions during a rollout phase. The browser accepts the resource if the content matches at least one digest in the strongest algorithm group.

### 2.3 A hash is a fingerprint of bytes, not of a filename

Two identical URLs can return different content over time. Conversely, two different URLs can return the same content and the same digest.

SRI does not verify:

- Whether the package name or filename is correct.
- Whether the version specified in the URL is trustworthy.
- Whether the source code is of good quality.
- Whether the package author has good intentions.
- Whether the dependency has logic vulnerabilities.

It only verifies whether the received content matches the digest declared by the application.

### 2.4 Why prefer SHA-384?

SHA-384 is widely supported and offers appropriate strength for SRI. SHA-512 is also a valid choice. Standardize the algorithm in the build pipeline so hashes are generated reproducibly and easy to review.

If declaring multiple algorithms to support older browsers, understand the strongest-algorithm selection rule. Do not add fake digests or digests from another file into the same attribute.

## 3. Using SRI with scripts and stylesheets

### 3.1 Scripts from a CDN

Example:

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="anonymous"
  defer></script>
~~~

Key parts:

- **src:** URL of the resource.
- **integrity:** hash of the accepted version's content.
- **crossorigin="anonymous":** requests a cross-origin fetch using CORS without sending cross-origin credentials.
- **defer:** controls script execution timing; not part of SRI.

Do not copy placeholder strings into production. Generate the digest from the exact released file.

### 3.2 Stylesheets from a CDN

SRI also applies to stylesheets:

~~~html
<link
  rel="stylesheet"
  href="https://cdn.example.net/theme-4.2.1.min.css"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="anonymous">
~~~

The browser only applies the stylesheet when the content matches. If the CDN changes whitespace, re-minifies, alters comments, or modifies a CSS rule, the digest may differ and the stylesheet will be rejected.

### 3.3 Preload and modulepreload

Link elements with rel="preload" or rel="modulepreload" can also carry integrity metadata:

~~~html
<link
  rel="preload"
  href="/assets/app.js"
  as="script"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="anonymous">

<link
  rel="modulepreload"
  href="/assets/feature.js"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="anonymous">
~~~

When both a preload and a consuming element exist, ensure the URL, request mode, credentials mode, and integrity metadata are consistent so the browser can reuse the request/cache properly.

### 3.4 Same-origin resources

For same-origin resources:

~~~html
<script
  src="/assets/app.8f31c.js"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  defer></script>
~~~

Same-origin requests do not require CORS for SRI to work. The crossorigin attribute is generally only needed when the resource is loaded cross-origin; for module scripts, the module loading mechanism inherently uses CORS.

### 3.5 Do not attach SRI to URLs whose content changes continuously

A URL such as:

~~~text
https://api.example.net/user/profile
~~~

usually returns data that varies per user or over time. It is not suitable for a fixed digest in HTML. SRI targets static, versioned resources with deterministic content such as JavaScript libraries or stylesheets.

If you want to verify a specific fetch response, you can use the Fetch API integrity option, which is covered later.

## 4. SRI and CORS with cross-origin resources

### 4.1 Why is CORS needed?

When using SRI for cross-origin resources, the browser requires CORS. If a resource were loaded in no-cors mode, an attacker could try multiple digests and observe load/error events to infer the content of a cross-origin response that SOP forbids reading.

Therefore, cross-origin SRI requires the resource provider to confirm content sharing via appropriate CORS response headers.

For example, a CDN allowing any origin to load a public resource:

~~~http
Access-Control-Allow-Origin: *
~~~

### 4.2 crossorigin="anonymous"

Full example:

~~~html
<script
  src="https://cdn.example.net/library.js"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="anonymous"></script>
~~~

The crossorigin attribute switches the request into CORS mode. With the value anonymous, the browser does not send cross-origin credentials. The CDN can return:

~~~http
Access-Control-Allow-Origin: *
Content-Type: text/javascript
~~~

If the resource is only allowed for a specific website, the server can return that specific origin instead of a wildcard and add Vary: Origin when the response varies by the Origin request header.

### 4.3 crossorigin="use-credentials"

If the resource truly requires cross-origin cookies or credentials:

~~~html
<script
  src="https://private-cdn.example.net/app.js"
  integrity="sha384-REPLACE_WITH_REAL_DIGEST"
  crossorigin="use-credentials"></script>
~~~

The server must return a specific origin and allow credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use Access-Control-Allow-Origin: * with credentialed CORS. For public JavaScript libraries, prefer anonymous so requests do not depend on user cookies.

### 4.4 Valid CORS with an invalid SRI is still blocked

CORS and SRI are two distinct checks:

1. CORS determines whether a cross-origin request is permitted to share the response under CORS rules.
2. SRI compares the response bytes against the declared digest.

A resource with valid CORS but a wrong hash is still rejected. Conversely, if the digest is right but CORS fails, the browser cannot complete the integrity-protected cross-origin request either.

### 4.5 Checking CDN CORS responses

When encountering an SRI error with a CDN, check:

- Is the request in CORS mode?
- Does the markup have the appropriate crossorigin attribute?
- Does the response include Access-Control-Allow-Origin?
- Does a specific origin match the exact scheme/host/port?
- If using credentials, does the response include Access-Control-Allow-Credentials: true?
- Does a redirect route the request through another origin?
- Does the CDN return different content depending on headers, cookies, or user agent?

Do not use no-cors to bypass CORS errors. Cross-origin SRI requires CORS to protect both integrity and privacy.

## 5. Generating accurate SRI hashes

### 5.1 Computing the hash with OpenSSL

For the final JavaScript file:

~~~bash
openssl dgst -sha384 -binary library.min.js | openssl base64 -A
~~~

The output is a Base64 digest. Prepend the prefix:

~~~text
sha384-<BASE64_OUTPUT>
~~~

Then place the complete string into the integrity attribute.

Do not hash the URL, filename, or pre-build source content. Hash the exact file the browser will receive.

### 5.2 Computing the hash with Node.js

Create a file sri-hash.mjs:

~~~js
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const files = process.argv.slice(2);

if (files.length === 0) {
  console.error('Usage: node sri-hash.mjs <file> [file...]');
  process.exit(1);
}

for (const file of files) {
  const bytes = readFileSync(file);
  const digest = createHash('sha384')
    .update(bytes)
    .digest('base64');

  console.log(file + ': sha384-' + digest);
}
~~~

Run:

~~~bash
node sri-hash.mjs dist/vendor.min.js dist/vendor.min.css
~~~

Node reads bytes directly from the file and computes SHA-384. This approach fits well into build scripts or CI pipelines.

### 5.3 Compute the hash after the final build step

A pipeline typically includes:

~~~text
Source code
   |
   v
Dependency install (lockfile)
   |
   v
Build / bundle / minify
   |
   v
Post-process / optimize
   |
   v
Final artifact
   |
   v
Generate SRI digest
   |
   v
Write digest into HTML / manifest
   |
   v
Deploy immutable asset + document
~~~

If the hash is generated before minification, application-level content compression, or post-processing, the digest will not match the final file. Compute the hash after the last step that alters content.

### 5.4 Even small changes alter the hash

The digest will differ if bytes change, even when the JavaScript/CSS behaves identically:

- The minifier changes spacing or line breaks.
- The build tool adds a banner or source marker.
- Comments are added or removed.
- CSS property ordering changes.
- The CDN rewrites URLs or optimizes CSS.
- The library version is upgraded.
- Encoding or newlines in the artifact change.

Therefore, do not take a hash from a "similar" file version. Always derive it from the exact release artifact.

### 5.5 CDNs and proxies should not transform pinned resources

If a CDN or proxy automatically minifies, rewrites, or injects content into a file after the digest is generated, the browser will reject the resource.

There are two ways to manage this:

- Serve the exact canonical artifact that was hashed, disabling automatic content transformations.
- If the content genuinely changes, generate a new digest and update the metadata alongside the release.

You can use Cache-Control: no-transform on the resource response to signal to intermediaries not to transform the representation. This is a hint to proxies; you still need to verify actual CDN settings.

## 6. Version and dependency management

### 6.1 Pin the URL and hash together

A solid integration uses a fixed versioned URL:

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-REAL_DIGEST_FOR_4_2_1"
  crossorigin="anonymous"></script>
~~~

When upgrading to 4.2.2, update the URL and digest together in a single reviewed change. Avoid unversioned URLs whose content changes over time, such as latest.js, if the provider does not guarantee immutable content.

### 6.2 SRI and lockfiles do not replace each other

| Tool | Stage | Role |
|---|---|---|
| package-lock.json / pnpm-lock.yaml / yarn.lock | Dependency install and build | Records package resolution/versions |
| SRI | Browser resource loading | Verifies bytes of embedded resources |
| HTTPS | Transport | Protects the connection and authenticates the server |
| CSP | Browser loading/execution | Restricts allowed resource sources and types |

A lockfile does not automatically generate integrity attributes for CDN scripts in HTML. Likewise, SRI does not replace lockfiles during package builds.

### 6.3 Review digest changes like dependency changes

When a hash changes, ask:

- Did the URL/version change?
- Was the artifact retrieved from the official source?
- What do the source diff or release notes say?
- Did the build output change due to the toolchain?
- Did the CDN transform the content?
- Was the hash change reviewed alongside the code?

Do not automatically accept a new hash just because CI reports that the old hash no longer matches. A hash mismatch can be a legitimate build change, but it can also indicate unexpected content modification.

### 6.4 Fallback resources must be pinned independently

If the CDN fails to load or has a hash mismatch, the application may select an approved fallback from its own origin. The fallback also needs appropriate version pinning and integrity metadata. Never fall back to an arbitrary URL or drop integrity just to "make the page work."

## 7. SRI with the Fetch API

### 7.1 The fetch() integrity option

The Fetch API supports the integrity property in RequestInit:

~~~js
const response = await fetch('/assets/catalog.json', {
  integrity: 'sha384-REPLACE_WITH_REAL_DIGEST',
  cache: 'no-cache'
});

if (!response.ok) {
  throw new Error('HTTP status: ' + response.status);
}

const catalog = await response.json();
~~~

The browser computes the resource hash during fetch and rejects the request with a network error if the digest does not match. The integrity value uses the same algorithm-prefix and Base64 digest format.

### 7.2 Cross-origin fetch still requires CORS

Example:

~~~js
const response = await fetch('https://api.example.net/public-config.json', {
  mode: 'cors',
  credentials: 'omit',
  integrity: 'sha384-REPLACE_WITH_REAL_DIGEST'
});
~~~

The API server must allow CORS. SRI does not bypass CORS and does not make a no-cors response readable.

Fetch integrity fits responses with fixed content, such as a public manifest or versioned configuration file. It does not fit session-personalized JSON because each user may receive different bytes.

### 7.3 Integrity is not a digital signature for dynamic data

If an API returns changing data, the digest must be trusted from an independent channel to be meaningful. You cannot take the hash of a response from that response itself and treat it as origin verification.

SRI is typically used with digests placed inside HTML or build artifacts delivered through a trusted channel.

## 8. Protection boundaries of SRI

### 8.1 It does not protect the HTML document containing the hash

If an attacker controls the HTML document or release pipeline, they can change the URL, integrity metadata, and script together. SRI protects the resource relative to the metadata received by the browser; it does not verify the origin of the metadata itself.

Therefore, you must protect the application origin, TLS, deployment permissions, CI/CD, and review workflows.

### 8.2 It does not automatically check all transitive dependencies

A script that passes SRI can load additional scripts by dynamically creating script elements. The initial script's hash does not automatically verify the content of every script loaded afterward.

Similarly, integrity metadata on an entry module should not be treated as a recursive hash for the entire module graph. Each resource dependency needs an appropriate integrity mechanism or control via the build/deployment strategy. With modulepreload, integrity can be declared for preloaded module resources.

### 8.3 It does not replace CSP

SRI verifies the bytes of a specific resource. CSP restricts which sources and types of scripts are allowed to run.

Example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
~~~

CSP allows scripts from the CDN but does not guarantee the CDN returns the right version. SRI pins the script's content. Use both when appropriate:

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-REAL_DIGEST"
  crossorigin="anonymous"></script>
~~~

### 8.4 It does not replace HTTPS

If a page is delivered over HTTP, an attacker on the network path can alter both the HTML and the integrity metadata. Only serve SRI from a secure context and always use HTTPS for both documents and resources.

### 8.5 It does not guarantee code is benign

A file with a valid digest can contain vulnerabilities, malicious behavior, or problematic dependencies from the time of release. SRI only proves the bytes match the metadata, not that the code is high quality or safe.

### 8.6 It can cause availability loss

When a CDN updates content while keeping the same URL, the old digest no longer matches. The browser refuses to load the resource. This is the correct protective behavior, but it can break UI functionality.

Use versioned URLs, immutable caching, release workflows that update hashes, and resource load error monitoring.

### 8.7 Scope of supported elements

SRI metadata in HTML is currently supported for:

- Script elements.
- Link elements with rel stylesheet.
- Link elements with rel preload.
- Link elements with rel modulepreload.

Do not assume integrity can be attached to every HTML resource type such as img, iframe, video, or audio. For Fetch API requests, use RequestInit.integrity where appropriate and supported by the browser.

## 9. Integrity-Policy and Report-Only

### 9.1 From per-resource declarations to mandatory policy

Traditional SRI requires developers to manually add integrity to each script/link. A large page can miss a newly added script, especially when loaded by a tag manager or another library.

The **Integrity-Policy** and **Integrity-Policy-Report-Only** headers are defined in SRI-2, currently a W3C Working Draft published on 20-03-2026 and not yet a final Recommendation. They allow a document to set policy-level requirements for destinations such as script and style:

- Integrity-Policy can block requests for selected destinations if the request lacks integrity metadata or does not use an appropriate CORS/same-origin mode.
- Integrity-Policy-Report-Only records violations without blocking requests solely due to the experimental policy.
- Reporting endpoints can receive violation reports via the Reporting API.

This is a new feature and support may vary across browsers and versions. Check target browser compatibility and use Report-Only before enabling enforcement.

### 9.2 Declaring Reporting-Endpoints

Example endpoint configuration:

~~~http
Reporting-Endpoints: sri="https://app.example.com/reports/integrity"
~~~

### 9.3 Enabling Report-Only

~~~http
Integrity-Policy-Report-Only: blocked-destinations=(script style), endpoints=(sri)
~~~

Supporting browsers can report script/style requests that fail to meet the integrity policy. The endpoint must be configured and monitored; reports are client-submitted data, so limit payload size and rate, and avoid rendering raw report data as HTML.

### 9.4 Switching to enforcement

After resolving legitimate violations:

~~~http
Integrity-Policy: blocked-destinations=(script style), endpoints=(sri)
~~~

This policy helps require that scripts/styles have integrity metadata and an appropriate request mode. It does not generate digests on behalf of developers and does not verify that a chosen hash is a good hash. The browser still uses the request's SRI metadata to verify bytes.

Do not roll out the new header across all traffic without confirming browser support and fallback behavior. Maintain a compatibility path for browsers that do not support policy headers.

### 9.5 Observing reports in JavaScript

In browsers supporting ReportingObserver:

~~~js
if ('ReportingObserver' in window) {
  const observer = new ReportingObserver((reports) => {
    for (const report of reports) {
      if (report.type === 'integrity-violation') {
        console.log('Integrity violation:', report.body);
      }
    }
  }, {
    types: ['integrity-violation'],
    buffered: true
  });

  observer.observe();
}
~~~

ReportingObserver is a supplementary observation tool. Reports sent to the endpoint still need server-side handling; do not rely solely on a JavaScript observer for production monitoring.

## 10. SRI implementation workflow in a project

### 10.1 Inventory external resources

Find all resources:

- Scripts from CDNs.
- Stylesheets from CDNs.
- External preload/modulepreload links.
- Analytics scripts, tag managers, or SDKs.
- Resources created dynamically at runtime.
- Dependencies embedded via templates or CMS.

Categorize by owner, URL, version, request mode, credential needs, and CORS support.

### 10.2 Select suitable resources

Prioritize SRI for files that:

- Have a fixed version.
- Have content that is stable across users.
- Can have digests generated in the build/release pipeline.
- Are served with CORS support if cross-origin.
- Are not transformed by the CDN after the digest is generated.

Do not attempt to pin files whose content varies per user or personalized responses.

### 10.3 Generate hashes in build/CI

After the final build step:

1. Compute SHA-384 for the artifact.
2. Write the digest into the HTML/manifest.
3. Verify the URL and hash belong to the same version.
4. Check the CDN CORS response.
5. Verify the file is not transformed after the hashing step.
6. Review dependency and digest changes.
7. Deploy assets and HTML consistently.

### 10.4 Pre-release testing

Test these cases:

- Correct hash: script/style loads successfully.
- Hash wrong by one character: browser rejects.
- Resource bytes modified: browser rejects.
- Missing CORS header on cross-origin: browser rejects.
- CDN redirects to another host: CORS and SRI must still be valid on the final response.
- Browser without Integrity-Policy support: individual SRI attributes are still handled per standard SRI support.

### 10.5 Post-release monitoring

Monitor:

- Console integrity check failed errors.
- CORS errors.
- Script/style resource load errors.
- CDN deployments or cache purges.
- Digest mismatches by browser and version.
- Integrity-Policy reports if deployed.
- Dependency updates and build pipeline changes.

Do not automatically remove integrity when an error occurs. Identify the actual resource, compare the artifact and digest, check CORS/redirects, and only then release a new hash.

## 11. Practice: generating hashes and verifying CDN scripts with Node.js

The lab creates two origins by port: the HTML page on localhost:3000 and the resource server on localhost:3001. Different ports mean different origins. The resource server sends CORS headers so the browser can verify cross-origin SRI.

The lab uses HTTP localhost to simplify running locally. In production, deliver HTML and resources over HTTPS; SRI metadata must be protected by a secure context.

### 11.1 Create the directory structure

~~~text
sri-lab/
  server.mjs
  sri-hash.mjs
  public/
    index.html
    app.js
    theme.css
~~~

File public/app.js:

~~~js
document.querySelector('#status').textContent =
  'Script passed Subresource Integrity check.';
~~~

File public/theme.css (used in the stylesheet test section):

~~~css
body {
  font-family: sans-serif;
  background: #f4f6f8;
}
~~~

### 11.2 Create public/index.html

Replace the placeholder with the digest generated in the next step:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>SRI lab</title>
</head>
<body>
  <h1>Subresource Integrity lab</h1>
  <p id="status">Script has not run yet.</p>

  <script
    src="http://localhost:3001/app.js"
    integrity="sha384-REPLACE_WITH_REAL_DIGEST"
    crossorigin="anonymous"
    defer></script>
</body>
</html>
~~~

### 11.3 Create sri-hash.mjs

~~~js
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const file = process.argv[2] || './public/app.js';
const bytes = readFileSync(file);
const digest = createHash('sha384')
  .update(bytes)
  .digest('base64');

console.log('sha384-' + digest);
~~~

Run from the sri-lab directory:

~~~bash
node sri-hash.mjs public/app.js
~~~

Copy the entire output into the integrity attribute in index.html. Do not add extra quotes or characters to the digest.

### 11.4 Create server.mjs

~~~js
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';

const page = createServer((req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });

  res.end(readFileSync('./public/index.html'));
});

const resource = createServer((req, res) => {
  const files = {
    '/app.js': {
      type: 'text/javascript; charset=utf-8',
      path: './public/app.js'
    },
    '/theme.css': {
      type: 'text/css; charset=utf-8',
      path: './public/theme.css'
    }
  };
  const file = files[req.url];

  if (!file) {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': file.type,
    'Access-Control-Allow-Origin': '*',
    'Cache-Control': 'no-store'
  });

  res.end(readFileSync(file.path));
});

page.listen(3000, 'localhost', () => {
  console.log('Page:     http://localhost:3000');
});

resource.listen(3001, 'localhost', () => {
  console.log('Resources: http://localhost:3001/app.js and /theme.css');
});
~~~

### 11.5 Run the lab

~~~bash
node server.mjs
~~~

Open:

~~~text
http://localhost:3000
~~~

Expected result: the status line changes to "Script passed Subresource Integrity check.".

In DevTools → Network, verify:

- Document loads from port 3000.
- Script loads from port 3001.
- Script request uses CORS because crossorigin="anonymous" is present.
- Script response has Access-Control-Allow-Origin: *.
- Console reports no integrity mismatch.

### 11.6 Test content modification

Keep the hash in index.html unchanged, edit public/app.js:

~~~js
document.querySelector('#status').textContent =
  'Content was modified after the hash was generated.';
~~~

Reload the page. The browser must reject the script and the status line remains "Script has not run yet.". The Console displays an integrity check error.

Restore app.js to its original content or rerun sri-hash.mjs and update the digest. When the new digest matches the new bytes, the script can run again.

### 11.7 Test removing the CORS header

In server.mjs, temporarily remove:

~~~http
Access-Control-Allow-Origin: *
~~~

Reload the page. Even with the correct digest, the cross-origin request fails the CORS check so SRI cannot be used. Restore the header after testing.

### 11.8 Test stylesheets

Create stylesheet public/theme.css, compute its hash by passing that file to sri-hash.mjs, then add:

~~~html
<link
  rel="stylesheet"
  href="http://localhost:3001/theme.css"
  integrity="sha384-REPLACE_WITH_CSS_DIGEST"
  crossorigin="anonymous">
~~~

The resource server needs to return Content-Type: text/css and an appropriate Access-Control-Allow-Origin. Modify a CSS rule after generating the hash and reload to observe the stylesheet being rejected.

After the lab, stop both servers.

## 12. Diagnosing SRI errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Console reports Failed to find a valid digest | Hash does not match downloaded bytes | Regenerate hash from final artifact and verify URL/version |
| CDN script blocked despite valid hash | Missing crossorigin or invalid CORS response | Use CORS mode and check Access-Control-Allow-Origin |
| Stylesheet not applied | Wrong digest or failed CORS request | Check hash, response headers, and redirects |
| Hash fails only on production | CDN/proxy minifies or rewrites the file | Disable transforms or generate hash from canonical production artifact |
| Resource breaks after each deploy | Unversioned URL or mutable CDN content | Pin URL/version and update hash per release |
| Added SHA-512 but browser still reports mismatch | SHA-512 digest is wrong; browser picks strongest algorithm | Compute valid SHA-512 or remove wrong digest; do not expect fallback |
| Cross-origin resource fails with no-cors | Cross-origin SRI requires CORS | Add crossorigin and configure CORS on resource server |
| Main script passes SRI but secondary script modified | SRI does not recurse through dynamically loaded dependencies | Pin/control each dependency and use CSP |
| Entry module passes SRI but imported module modified | Entry integrity does not automatically pin entire module graph | Control module dependencies, use modulepreload integrity where appropriate |
| API fetch integrity fails | Response bytes changed or digest from wrong artifact | Compute digest of exact response representation and check CORS |
| Integrity-Policy blocks new script | Script lacks integrity or request lacks CORS/same-origin mode | Add metadata, fix CORS, or adjust rollout policy |
| Report-Only logs violations while script still runs | This is expected behavior | Resolve reports before switching to enforcement when ready |

## 13. Self-check questions

**Question 1.** What does SRI verify?

**Answer:** The browser computes the hash of the received resource content and compares it against the digest declared by the document. If they do not match, the browser refuses to execute the script or apply the stylesheet.

**Question 2.** Which algorithms are used in SRI?

**Answer:** SHA-256, SHA-384, and SHA-512. SHA-384 is a good practical baseline; do not use MD5 or SHA-1.

**Question 3.** Why does cross-origin SRI require CORS?

**Answer:** CORS ensures the resource provider explicitly shares the response with the requesting origin. Otherwise, an attacker could use hash success/failure to infer cross-origin content.

**Question 4.** What does crossorigin="anonymous" mean?

**Answer:** It requests CORS mode without sending cross-origin credentials. The resource server still needs an appropriate Access-Control-Allow-Origin header.

**Question 5.** How does the browser handle multiple hashes with different algorithms?

**Answer:** The browser selects the group of digests belonging to the strongest algorithm it supports in the metadata. Within that group, only one digest needs to match.

**Question 6.** If a CDN changes a single space in a CSS file, can SRI fail?

**Answer:** Yes. The digest is computed over bytes; changing content even without changing CSS semantics changes the hash.

**Question 7.** Does SRI protect every script dynamically loaded by the main library?

**Answer:** No. The main resource's hash does not automatically verify transitive dependencies. Each resource or build/deployment graph must be controlled.

**Question 8.** Does SRI replace CSP?

**Answer:** No. SRI pins resource bytes; CSP restricts which sources and types of resources are allowed to load/execute. The two mechanisms complement each other.

**Question 9.** Can the Fetch API use SRI?

**Answer:** Yes. RequestInit.integrity allows the browser to verify a fetch response using a digest. Cross-origin requests must still satisfy CORS.

**Question 10.** How does Integrity-Policy differ from the integrity attribute?

**Answer:** The integrity attribute pins the content of an individual resource. Integrity-Policy sets a document-level requirement to block or report script/style requests missing integrity metadata or not using an appropriate request mode; check browser support.

## 14. Subresource Integrity deployment checklist

Before releasing resources with SRI, check:

1. **Resource inventory:** identify external scripts, stylesheets, preloads, and modulepreloads.
2. **Version pinning:** use stable URLs/versions; avoid endpoints returning unpredictably changing content.
3. **Digest:** prefer SHA-384 or SHA-512; never use MD5/SHA-1.
4. **Build timing:** compute hashes after build, minification, and all content transformations.
5. **Exact artifact:** the digest must belong to the exact file the browser receives.
6. **CORS:** cross-origin resources have appropriate crossorigin and valid ACAO.
7. **Credentials:** prefer anonymous; if using use-credentials, require specific origin and ACAC true.
8. **CDN transform:** disable uncontrolled rewrites/minification or regenerate hashes after transforms.
9. **Dependency graph:** evaluate dynamically loaded scripts, module imports, and transitive dependencies.
10. **CSP:** combine narrow script-src/style-src policies with SRI.
11. **HTTPS:** serve documents and resources over HTTPS; protect integrity metadata in HTML.
12. **Release review:** review URL, version, and hash together as a dependency change.
13. **Report-only:** use Integrity-Policy-Report-Only if target browsers support it.
14. **Enforcement:** only enable Integrity-Policy after resolving violations and checking compatibility.
15. **Monitoring:** track hash mismatches, CORS failures, and resource load errors.
16. **Recovery:** fall back only to approved, independently pinned resources.

**Remember:** SRI turns the expected content of a script or stylesheet into a digest that the browser can verify. Generate hashes from the final artifact, use CORS for cross-origin resources, pin URLs by version, and review every digest change. Combine SRI with HTTPS, CSP, lockfiles, and release processes to reduce supply-chain attack risk.

## References

- [W3C — Subresource Integrity](https://www.w3.org/TR/sri/)
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Subresource_Integrity)
- [MDN — integrity HTML attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/integrity)
- [MDN — crossorigin attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/crossorigin)
- [MDN — RequestInit.integrity](https://developer.mozilla.org/en-US/docs/Web/API/RequestInit)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html)
