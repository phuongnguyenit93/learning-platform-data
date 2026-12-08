# Integrity attribute

> **Chapter:** Resource integrity  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

Web pages commonly load JavaScript and CSS from a CDN or another origin to leverage caching, reduce server load, and use third-party libraries. However, when an application trusts a resource URL, the content at that URL can still change due to CDN compromise, compromised publishing accounts, deployment errors, or tampering along the delivery path.

**Subresource Integrity (SRI)** allows a page to declare the expected digest of a resource using the HTML `integrity` attribute. The browser downloads the resource, computes a hash over the received content, and compares it with the metadata. If no valid hash matches, the browser refuses to use that resource. This mechanism helps detect JavaScript/CSS content that has changed relative to the version approved by the application.

SRI verifies resource content; it does not verify the identity or trustworthiness of the provider. If the application updates both the file and the hash without review, or an attacker can modify the HTML containing the `integrity` attribute, SRI cannot protect the application from that change on its own. SRI must be combined with TLS, CSP, dependency management, build/release workflows, and HTML protection.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain SRI and how the browser verifies resource content.
2. Use the `integrity` attribute on scripts and stylesheets.
3. Generate Base64-encoded SHA-256, SHA-384, or SHA-512 digests.
4. Understand why a minor byte change causes a hash mismatch.
5. Combine SRI with `crossorigin` and CORS when loading cross-origin resources.
6. Distinguish SRI from CSP hash sources, CORS, and CORP.
7. Manage hashes when upgrading libraries, switching CDNs, or building assets.
8. Apply SRI to dynamically created resources in the proper order.
9. Test integrity failures and troubleshoot issues in the browser.

## 2. What problem does SRI solve?

Suppose a page loads a library from a CDN:

```html
<script src="https://cdn.example.net/library/4.2.1/library.min.js"></script>
```

The application assumes this URL always returns the exact content of version `4.2.1`. However, if the file on the CDN is replaced, the browser may still execute the new content because the CDN URL and TLS certificate remain valid. HTTPS protects the connection to the CDN; it does not prove that the file content matches the version the application reviewed.

SRI adds a digest to the HTML:

```html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

The browser compares the downloaded content against the digest. If the content differs, the script is not executed. For stylesheets, the browser does not apply a stylesheet with an integrity mismatch.

SRI is particularly useful for static, clearly versioned assets that do not change outside the release process. It creates a binding between approved HTML and the exact bytes of the resource being used.

## 3. How the browser checks `integrity`

High-level processing flow:

```mermaid
flowchart TD
    A["HTML declares URL and integrity"] --> B["Browser creates resource request"]
    B --> C["Receive response; check CORS if needed"]
    C --> D["Compute digest over resource content"]
    D --> E{"Does digest match metadata?"}
    E -->|"Yes"| F["Allow resource usage"]
    E -->|"No"| G["Reject execution/application"]
```

The browser uses the algorithm specified in the integrity metadata to compute the digest and compare it against the actual content. For cross-origin resources, the CORS check must succeed before SRI can be used as required by the browser.

If the hash does not match, the request may still appear in Network with a successfully downloaded response, but the browser refuses to execute the script or apply the stylesheet. Therefore, HTTP status `200` does not prove SRI succeeded; you must inspect the Console and resource execution state.

## 4. Structure of integrity metadata

The `integrity` value consists of one or more hash expressions, separated by whitespace:

```text
sha256-BASE64_DIGEST
sha384-BASE64_DIGEST
sha512-BASE64_DIGEST
```

Example:

```html
<script
  src="https://cdn.example.net/app/4.2.1/app.min.js"
  integrity="sha384-abc123BASE64DIGEST"
  crossorigin="anonymous"></script>
```

The string in the example is a placeholder, not a real digest. The digest must be generated from the exact file the browser will download. SRI uses standard Base64 for digests, not hexadecimal strings or Base64URL.

The algorithms used in SRI are SHA-256, SHA-384, and SHA-512. Do not use MD5 or SHA-1. SHA-384 is typically a balanced choice between metadata length and security strength; SHA-512 is also valid if supported by your pipeline and tooling.

## 5. Generating hashes with Node.js

Generate the digest from the bytes of the final file, after build and minification are complete:

```js
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");

const fileBytes = readFileSync("dist/library.min.js");
const digest = createHash("sha384")
  .update(fileBytes)
  .digest("base64");

console.log(`sha384-${digest}`);
```

`readFileSync` returns a Buffer, preserving the raw bytes. Do not trim, normalize newlines, or decode/re-encode the file before computing the hash. Any transformation step after generating the hash can cause the digest not to match the released resource.

To use SHA-256 or SHA-512, change the algorithm name in `createHash` and the prefix accordingly. The prefix must match the algorithm used to compute the digest.

## 6. Generating hashes with OpenSSL

For a built file:

```bash
openssl dgst -sha384 -binary dist/library.min.js | openssl base64 -A
```

Combine the result into metadata:

```text
sha384-BASE64_RESULT
```

Example generating SHA-256:

```bash
openssl dgst -sha256 -binary dist/styles.min.css | openssl base64 -A
```

Do not take the hex output from `openssl dgst -sha384 file` and paste it directly into `integrity`; the browser requires a Base64 digest in SRI format. Use `-binary` and then convert to Base64 as shown in the example.

## 7. Using SRI for external JavaScript

Example script from a CDN:

```html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

When the browser downloads the script, it checks the digest before execution. If the CDN returns content different from the file used to generate the hash, the script is rejected.

Best practices:

- Use fixed versioned URLs rather than aliases that always point to the latest release.
- Generate hashes from reviewed and released artifacts.
- Record file origin, version, digest, and generation steps in a build manifest or dependency record.
- Update the URL and hash together in a single reviewed change.
- Verify the CDN does not alter content via minification or rewriting after the hash is generated.

SRI does not make an arbitrary URL trustworthy. If `src` is taken directly from user input, an attacker can still control the request or cause load failures; allowlist URLs/hosts and use an application-controlled resource manifest.

## 8. Using SRI for stylesheets

SRI also applies to external stylesheets:

```html
<link
  rel="stylesheet"
  href="https://cdn.example.net/ui/3.8.0/ui.min.css"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
```

If the CSS on the CDN is modified, the browser does not apply that stylesheet. The UI may lack styling even though the response downloads successfully.

Also review dependencies referenced by the stylesheet. `integrity` on a CSS file verifies the bytes of that CSS file itself; it does not automatically create a hash manifest for every image, font, or stylesheet referenced via `url(...)` or `@import`. Each resource must be controlled with its own appropriate mechanism.

## 9. Cross-origin SRI requires CORS

When a script or stylesheet resides on another origin, SRI requires the resource to be fetched via a CORS-enabled request and the response to pass the CORS check. Therefore, the markup typically needs the `crossorigin` attribute:

```html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

The CDN can return:

```http
Access-Control-Allow-Origin: *
```

For public assets that do not need credentials, `crossorigin="anonymous"` and `Access-Control-Allow-Origin: *` is a common configuration. The server can also return a specific origin, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If the server reflects origins based on an allowlist, `Vary: Origin` helps caches distinguish responses by request origin. Never reflect arbitrary `Origin` values unconditionally.

## 10. `crossorigin="anonymous"` and `use-credentials`

The `crossorigin` attribute controls the CORS settings attribute and how credentials are sent:

| Value | Credential sending behavior | Required CORS response |
| --- | --- | --- |
| `anonymous` | Does not send cross-origin credentials; same-origin requests still send credentials per same-origin rules | `Access-Control-Allow-Origin: *` or matching specific origin |
| `use-credentials` | Allows sending credentials cross-origin as well | Specific origin and `Access-Control-Allow-Credentials: true` |

Example credentialed response:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Origin: *` cannot be used for CORS responses with credentials. For public JavaScript/CSS libraries, prefer `anonymous`; static assets rarely need to be fetched with user cookies. If `use-credentials` must be used, evaluate it carefully because the CDN/resource server will receive credentials with the request and requires strict CORS configuration.

## 11. CORS and SRI are two distinct checks

For cross-origin resources, two independent questions are asked:

1. **CORS:** Does the server allow requests from the page's origin in CORS mode?
2. **SRI:** Does the response content match the digest declared by the page?

| Case | Outcome |
| --- | --- |
| CORS fails | The browser does not allow the resource to be used as required by cross-origin SRI |
| CORS succeeds, hash matches | The resource can be used if other policies also permit |
| CORS succeeds, hash fails | The browser refuses to execute the script / apply the stylesheet |
| Hash matches but CSP blocks host | The resource is still blocked by CSP |

SRI does not replace CORS. CORS does not verify that content is the expected version. A response allowed to be read by CORS can still contain a modified file; SRI helps detect that modification.

## 12. SRI and CSP work together

CSP and SRI have complementary roles:

- CSP `script-src`/`style-src` restricts which resource sources the page may load.
- SRI `integrity` verifies the content of the resource loaded from that URL.
- CORS permits cross-origin requests that meet access conditions.
- TLS protects the integrity and confidentiality of the connection to the server.

Example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
```

```html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

CSP allows loading scripts from the specified CDN; SRI checks the specific content. If the CDN is compromised and returns a different file, SRI can block that file. If CSP does not allow the CDN, the resource is blocked even if the hash is right.

Do not relax `script-src` to a wildcard just because SRI is present. URLs and origins still need to be restricted to reduce request surface and avoid unnecessary dependencies.

## 13. How SRI differs from CSP hash sources

Both mechanisms use SHA digests, but they apply in different places:

| Criterion | SRI | CSP hash source |
| --- | --- | --- |
| Where declared | `integrity` attribute on supported elements/APIs | CSP response header |
| Common use case | External script or stylesheet files | Inline `<script>`/`<style>` blocks; also rules for external scripts when combined with integrity metadata per CSP |
| Hashed data | Bytes of the downloaded resource content | Inline block content or related metadata per CSP rules |
| Purpose | Verify downloaded resource matches expected content | Allow content conforming to the CSP policy |

Inline script example:

```html
<script>
  initializeApplication();
</script>
```

An inline block has no external resource URL on which to attach SRI `integrity`. To permit a specific inline script, use a CSP nonce or hash source under `script-src`/`script-src-elem`. Do not confuse the two hash types just because both use SHA-384.

## 14. SRI does not automatically protect the entire dependency graph

A resource protected by SRI can load additional resources. For example:

- CSS uses `@import` or `url(...)` to load CSS/fonts/images.
- JavaScript creates additional `<script>` tags.
- A library loads plugins or workers by URL.
- A module imports other modules along a dependency graph.

The root resource's hash only verifies the content of the resource carrying the integrity attribute. Do not assume one hash on an initial script tag pins every resource that code subsequently downloads. For every critical dependency, use version pinning, integrity metadata, or a browser-supported delivery mechanism; and restrict sources with CSP.

If a library loads plugins from URLs returned by a server, verify the integrity and trustworthiness of the manifest/response controlling plugin loading as well. SRI on the root file does not make external configuration data trustworthy.

## 15. SRI for dynamically created resources

If the application must create a script element via JavaScript, assign `integrity` and `crossOrigin` **before** appending the element to the DOM so the browser uses them for the request:

```js
const script = document.createElement("script");
script.src = "https://cdn.example.net/library/4.2.1/library.min.js";
script.integrity = "sha384-BASE64_DIGEST";
script.crossOrigin = "anonymous";

document.head.append(script);
```

Do not append the script and then set `integrity`; the request may already have started. Never take both the URL and the hash from the same untrusted input and assume SRI solves the problem. The URL must be chosen from a trusted manifest/allowlist, and the hash must come from a reviewed artifact.

For dynamic stylesheets, a `link` element can be created similarly:

```js
const link = document.createElement("link");
link.rel = "stylesheet";
link.href = "https://cdn.example.net/ui/3.8.0/ui.min.css";
link.integrity = "sha384-BASE64_DIGEST";
link.crossOrigin = "anonymous";

document.head.append(link);
```

Handle `load`/`error` events and UI state when a resource is rejected. Never automatically fall back to the same URL without `integrity`, as that disables the protection policy.

## 16. Multiple hashes in the same attribute

`integrity` can contain multiple hash expressions, for example:

```html
<script
  src="https://cdn.example.net/library.min.js"
  integrity="sha256-HASH_256 sha384-HASH_384"
  crossorigin="anonymous"></script>
```

When multiple algorithms are present, the browser prioritizes the group of hashes using the strongest algorithm it supports. The resource must match at least one hash in that strongest group. Thus, if SHA-512 is present and the SHA-512 digest is wrong, a valid SHA-384 in the same attribute will not necessarily save the request: the browser is verifying against the stronger algorithm.

Usually only a single SHA-384 digest is needed per artifact. Multiple digests are only useful when there is a clear compatibility reason or migration workflow. Do not add older, weaker hashes hoping the browser will pick an easier match.

## 17. Updating dependencies and regenerating hashes

When upgrading a library, the file content usually changes and the digest must be regenerated. The release process should:

1. Select a specific dependency version.
2. Download or build the artifact from a verified source.
3. Review changes and verify the publishing source.
4. Compute the hash from the bytes of the final artifact.
5. Update the URL, version, and `integrity` in the same commit.
6. Verify the CDN response and CORS headers.
7. Run integration tests to confirm the browser accepts the right resource.
8. Monitor for integrity errors after release.

Do not automatically update hashes from a live serving URL without verifying the content. If an attacker already replaced the file on the CDN before the pipeline computed the hash, the pipeline could legitimize malicious content. Digests must be bound to verified artifacts from a trusted build/release process.

## 18. Caching, CDNs, and changing content

SRI works best with versioned and immutable resources. URLs such as `/latest.js` or `/bundle.js` whose content changes over time easily cause mismatches when older HTML still caches an older hash.

Common errors:

- The CDN minifies or rewrites JavaScript/CSS after the hash is generated.
- A versioned URL is overwritten with new content.
- HTML and assets are cached/invalidated out of sync.
- Staging and production environments use different artifacts while sharing a hash.
- The CDN returns an HTML error page instead of the JavaScript/CSS file.
- A redirect leads to a final resource with unexpected bytes.

Solutions:

- Use versioned/content-addressed URLs and immutable caching.
- Never overwrite released files; publish a new URL when content changes.
- Compute hashes after all build/minification steps.
- Release HTML and the integrity manifest with the same version.
- Check the final response content served through the CDN, not just local files.
- Alert when browsers report integrity mismatches.

## 19. CORP and SRI

Cross-Origin-Resource-Policy (CORP) and SRI also answer two different questions:

- CORP indicates which sites/origins a resource server allows to embed the resource in certain no-CORS requests.
- SRI verifies whether the resource content bytes match the digest required by the page.

CORP `cross-origin` does not prove a file is the right version. Conversely, a valid SRI hash does not automatically pass COEP/CORP or CORS checks. When an application enables COEP, cross-origin resources must satisfy the embedder policy requirements; SRI does not replace that opt-in.

## 20. Troubleshooting integrity errors

When SRI fails, browsers typically log an error in the Console and refuse to execute the script or apply the stylesheet. Possible causes include:

- The hash was generated from a different file version.
- The file was altered by a CDN, minifier, or deployment process.
- HTML contains an old hash while the asset was updated.
- The URL redirects to a different file.
- CORS failed for a cross-origin resource.
- The response is an error page or content other than the expected asset.
- The `integrity` attribute is malformed or the digest is not valid Base64.

Investigation steps:

1. Open DevTools → Network, locate the resource request, and inspect the final URL/redirects.
2. Check the response status, content type, and response body.
3. Inspect the Console to distinguish integrity mismatches from CORS/CSP failures.
4. Retrieve the exact versioned artifact from the build manifest.
5. Recompute the digest over the artifact bytes and compare with the HTML.
6. Check whether the response from the CDN matches the released artifact.
7. Verify `crossorigin` and `Access-Control-Allow-Origin` if the resource is cross-origin.
8. Release synchronized HTML/hash/assets once the root cause is identified.

Do not resolve the issue by immediately removing `integrity` in production. If a rollback is needed, restore a verified HTML-and-asset pair along with its valid digest.

## 21. Common mistakes

| Mistake | Why it is a problem | How to fix |
| --- | --- | --- |
| Copying a hash from another version | File bytes do not match | Compute the hash from the exact release artifact |
| Using SHA-1/MD5 | Algorithms unsuitable for SRI | Use SHA-256/384/512 |
| Pasting a hex digest | Invalid metadata format | Use a standard Base64 digest |
| Forgetting `crossorigin` for a CDN | CORS-enabled request is not set up properly | Use `crossorigin="anonymous"` and CORS headers |
| CDN does not return ACAO | Cross-origin SRI fails CORS | Configure CORS on the resource server |
| Using `use-credentials` with ACAO `*` | Credentialed CORS forbids wildcard | Use specific origin and ACAC true, or switch to anonymous |
| Using `latest` URLs | Content can change without HTML changing | Pin version and publish immutable URLs |
| Hashing before minification | Post-build bytes differ from hashed bytes | Compute from the final artifact |
| Pinning only the root file and trusting all dependencies | Child dependencies are not automatically pinned by that hash | Control individual resources and sources with CSP |
| Creating script then assigning integrity | Request may have already started | Assign `src`, `integrity`, `crossOrigin` before appending |
| Automatically falling back without integrity on error | May download and execute unverified files | Stop loading, log error, and roll back to a verified artifact |
| Assuming SRI replaces CSP/TLS | Each mechanism has a distinct goal | Combine CSP, TLS, CORS, and SRI |

## 22. Lab verification exercises

Perform these on a local page or lab domain you control, using harmless libraries and test CSS files. Do not modify third-party CDNs or websites.

### Lab A — Generate and use a hash for a script

1. Create `hello.js` with harmless content, such as `console.log("SRI lab");`.
2. Compute SHA-384 using Node.js or OpenSSL.
3. Serve the file over lab HTTPS and create a `<script>` tag with the corresponding `integrity`.
4. Load the page and observe the Console.
5. Change one character in the file while keeping the old hash.

**Expected:** The file with the matching digest executes; the modified file is rejected by the browser even though the server still returns a successful response.

### Lab B — SRI for stylesheets

Create `theme.css`, compute SHA-384, and attach `integrity` to `<link rel="stylesheet">`. Change a CSS value while keeping the old hash.

**Expected:** The matching stylesheet is applied; the mismatched stylesheet is not applied. Observe the Console and computed styles.

### Lab C — Cross-origin CORS

1. Serve the asset from a second lab origin.
2. Use `crossorigin="anonymous"` and `integrity` on the parent page.
3. Test when the asset server lacks `Access-Control-Allow-Origin`.
4. Add ACAO `*` for the public lab asset and reload.

**Expected:** A cross-origin request that fails CORS cannot complete SRI; once CORS is valid, the browser proceeds to verify the hash. Intentionally modify the file to observe an integrity mismatch independent of CORS.

### Lab D — Hash out of sync with build

Compute a hash for a file before minification, then serve the minified version. Compare against the hash generated from the post-minification artifact.

**Expected:** The hash from the pre-transform file does not match the final output; the hash from the released artifact matches.

### Lab E — SRI on dynamically created scripts

Create a script element, assigning `src`, `integrity`, and `crossOrigin` before appending. Then test appending first and assigning integrity afterward in a separate variant.

**Expected:** Configuring before appending gives the browser the required metadata right when the request starts. Do not rely on setting integrity after the request has already launched.

## 23. `integrity` review checklist

- [ ] The resource is a static/versioned asset with a controlled release source.
- [ ] The digest uses SHA-256, SHA-384, or SHA-512 in standard Base64.
- [ ] The hash is generated from the bytes of the final artifact after build/minification.
- [ ] The URL and hash are updated together in a single reviewed change.
- [ ] Mutable aliases like `latest` are not used for assets that must be pinned.
- [ ] Cross-origin scripts/stylesheets use the appropriate CORS mode and `crossorigin`.
- [ ] The resource server returns the proper `Access-Control-Allow-Origin`; credentialed CORS does not use wildcard.
- [ ] CSP still restricts allowed hosts rather than opening wildcards just because SRI is present.
- [ ] Each critical dependency is evaluated individually; the root hash is not assumed to pin the entire graph.
- [ ] Dynamic scripts have `integrity`/`crossOrigin` set before appending.
- [ ] There is no automatic fallback that drops integrity when verification fails.
- [ ] HTML, assets, manifest, and CDN caches are released in sync.
- [ ] Tests cover hash mismatch, CORS failure, and CSP blocking.
- [ ] A rollback procedure exists to restore a verified artifact and its matching hash.

## 24. Self-check questions

1. What does SRI verify, and how does the browser handle a resource when the hash does not match?
2. Why is HTTPS to a CDN insufficient to prove the file content matches the reviewed version?
3. How is integrity metadata structured, and which algorithms are supported?
4. Why must the hash be computed on the artifact after the final build/minification step?
5. Why do cross-origin resources require CORS when using SRI?
6. How does `crossorigin="anonymous"` differ from `use-credentials`?
7. What different problems do CORS, CORP, CSP hash sources, and SRI solve?
8. Why does a hash on a CSS file not automatically verify every font/image referenced by that CSS?
9. When multiple hash algorithms appear in a single attribute, which group does the browser select to verify?
10. When a CDN returns HTTP 200 but the script does not run, what causes should be checked?

## 25. Key takeaways

The `integrity` attribute uses Subresource Integrity so the browser verifies whether the bytes of a script or stylesheet match a digest approved by the application. Use SHA-256/384/512 with standard Base64 and generate hashes from the final artifact. If content changes, the browser refuses to execute the script or apply the stylesheet even if the response returns HTTP 200.

For cross-origin resources, a CORS-enabled request and matching CORS response are required; `crossorigin="anonymous"` is the common choice for public assets. SRI differs from CSP hash sources, CORS, and CORP; each mechanism has a distinct purpose. **Pin versions, review artifacts, generate hashes in the build pipeline, restrict sources with CSP, and release HTML/assets in sync so SRI becomes a reliable part of the resource supply chain.**
