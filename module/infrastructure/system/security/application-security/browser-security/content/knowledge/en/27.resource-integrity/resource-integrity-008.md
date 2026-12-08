# SRI deployment

> **Chapter:** Resource integrity  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

Subresource Integrity (SRI) is only effective when hashes are bound to verified artifacts and released in sync with HTML. In a real application, JavaScript/CSS can pass through package managers, bundlers, CDNs, reverse proxies, caches, service workers, and dynamic loading mechanisms. If any step alters content after the hash is generated, the browser will reject the resource; if an automated pipeline blindly trusts unreviewed content and updates the hash to match it, SRI can legitimize malicious resources.

**SRI deployment** is the process of integrating integrity metadata into the build and release chain: inventorying resources, pinning versions, generating hashes from the final artifact, configuring CORS for CDNs, releasing HTML alongside manifests, testing in browsers, and preparing rollbacks. SRI protects the bytes of resources carrying `integrity`; it does not replace protecting HTML, restricting loading sources with CSP, or dependency governance.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify which resources should be protected by SRI in an application.
2. Pin versions and choose trusted artifact publishing sources for assets.
3. Generate digests from the final artifact after build/minification.
4. Integrate `integrity` into HTML, templates, and build manifests.
5. Configure CORS for cross-origin assets on CDNs.
6. Distinguish runtime SRI from the `integrity` field in package manager lockfiles.
7. Manage dynamic resources, modules, and dependency graphs.
8. Synchronize HTML, assets, CDN caches, and service workers in a release.
9. Automate SRI checks in CI and handle mismatches.
10. Deploy updates, monitor, and roll back without dropping integrity protection.

## 2. Goal of SRI in the release pipeline

SRI creates a binding between an approved HTML document and the content of the resource that document loads. Example:

```html
<script
  src="https://cdn.example.net/vendor/chart/5.4.0/chart.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

The browser downloads the file, computes the digest per the declared algorithm, and compares against metadata. If content mismatches, the browser does not execute the script. For stylesheets, the browser does not apply CSS that fails integrity verification.

In deployment, the critical questions are: **which artifact was this digest generated from, who approved that artifact, and did any step modify bytes after the digest was generated?** Without answers to those three questions, the `integrity` attribute is just a hash string lacking a trustworthy process behind it.

## 3. What does SRI protect and what does it not protect?

| SRI helps protect | SRI does not protect on its own |
| --- | --- |
| Scripts or stylesheets whose content differs from an approved digest | The HTML document containing URLs and hashes |
| CDN assets whose bytes were altered outside the release process | Build/release pipelines that automatically accept malicious artifacts |
| CDN errors serving the wrong file version | Any dependencies subsequently loaded by the script/CSS |
| Certain unexpected changes along the asset delivery path | Logic safety of approved libraries |
| Static resources pinned by digest | APIs, JSON, runtime data, or user content |

If an attacker can edit HTML, they can change both the URL and `integrity` to point to a different resource. Therefore, HTML must be protected via HTTPS, deployment controls, CSP, and appropriate application security controls. SRI does not replace dependency reviews, package provenance verification, or protecting publishing accounts.

## 4. Inventorying resources before enabling SRI

Build an inventory from final rendered HTML, server templates, bundler manifests, and dynamic resource loading code. Classify at minimum:

| Group | Examples | Decision |
| --- | --- | --- |
| Fixed third-party scripts | Versioned analytics or charting libraries | Prioritize SRI if URL/content is stable and CDN supports CORS |
| CDN stylesheets | CSS frameworks or icon sets | Use SRI when files are static and versioned |
| Same-origin assets | Application-built bundles | Can use SRI; weigh benefits against release complexity |
| Dynamically loaded scripts | Plugins or SDKs added via JavaScript | Require trusted URL/hash manifest and setting metadata before request |
| Module graphs | Entry modules and child imports | Verify how each dependency is pinned; entrypoint hash does not implicitly pin the whole graph |
| Runtime content | JSON APIs, user HTML, dynamic configs | SRI is not the right mechanism; use schemas, auth, validation, and corresponding controls |

For each resource, record URL, owner, version, artifact source, hash, request mode, CORS response, CSP directive, and where HTML is generated. Do not look only for static `<script>` tags: frameworks, tag managers, and dependencies can insert elements at runtime.

## 5. Selecting suitable resources to pin

SRI works best with files whose content is immutable per version. Select assets with:

- Explicit versions in the URL or content-addressed filenames.
- Artifacts downloadable/buildable from verified sources.
- Content not rewritten by CDNs or proxies after release.
- An owner responsible for updates and incident handling.
- CORS configured if the asset resides on another origin.

Avoid URLs like `/latest.js`, `/current.css`, or aliases always pointing to the newest release. If content at the same URL changes, cached HTML may retain an old hash and browsers will block the new resource.

Not every resource needs SRI. Prioritize scripts and stylesheets with significant impact on the application, particularly third-party dependencies. Do not add metadata to a resource if the pipeline cannot reliably maintain its hash.

## 6. Version pinning and artifact source control

For CDN dependencies, use specific versions:

```html
<!-- URL with fixed version -->
<script src="https://cdn.example.net/vendor/library/4.2.1/library.min.js"></script>
```

For dependencies installed via a package manager:

- Pin exact versions or use intentional ranges.
- Commit lockfiles and review dependency changes.
- Verify package registries, publishers, and tarball sources per organizational processes.
- Run appropriate vulnerability and license checks.
- Build from locked dependency trees in controlled CI environments.

SRI does not prove a package is safe; it only proves the runtime asset matches the digest placed in HTML. A malicious package that gets approved and built into a bundle still has a valid hash. Therefore, source and package change reviews must happen before the hashing step.

## 7. Generating hashes after the final build step

Digests must be computed from the bytes of the artifact the browser receives after decoding content-encoding. Steps such as transpilation, bundling, minification, tree-shaking, banner injection, license comment removal, or CDN rewriting can alter content.

Proper workflow:

1. Install dependencies from the lockfile.
2. Build in CI using release configuration.
3. Run checks and review artifacts.
4. Run the final minification/transformation step.
5. Compute SHA-256, SHA-384, or SHA-512 on the output file.
6. Generate the manifest and HTML/templates containing `integrity`.
7. Publish the exact hashed artifact.

Node.js example:

```js
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");

function sriFor(path) {
  const bytes = readFileSync(path);
  const digest = createHash("sha384").update(bytes).digest("base64");
  return `sha384-${digest}`;
}

console.log(sriFor("dist/assets/vendor.min.js"));
```

OpenSSL example:

```bash
openssl dgst -sha384 -binary dist/assets/vendor.min.js | openssl base64 -A
```

Do not compute hashes from pre-bundling source and apply them to minified files. Also never grab a hash from a live CDN response without comparing against a verified artifact; the CDN may already be serving modified content.

## 8. Generating an integrity manifest in the build

A build can output a manifest mapping asset names to URLs and digests:

```json
{
  "vendorChart": {
    "url": "https://cdn.example.net/vendor/chart/5.4.0/chart.min.js",
    "integrity": "sha384-BASE64_DIGEST",
    "crossorigin": "anonymous"
  },
  "appStyles": {
    "url": "/assets/app.8f31c2.css",
    "integrity": "sha384-ANOTHER_BASE64_DIGEST"
  }
}
```

The digests in the example are placeholders. Manifests should be generated automatically from built artifacts and versioned alongside the release. Server templates or frontend bootstraps should only read released manifests; never dynamically recompute hashes from user-supplied URLs.

Manifests help:

- Avoid updating URLs and hashes in multiple places.
- Keep HTML synchronized with asset versions.
- Produce dependency and provenance reports.
- Validate integrity metadata before deployment.
- Support rolling back to a release with a complete manifest.

Do not place secrets or tokens in manifests; URLs and digests are visible to users in HTML anyway.

## 9. Attaching SRI to static scripts

When rendering HTML, place URL, integrity, and crossorigin on the same element:

```html
<script
  src="https://cdn.example.net/vendor/chart/5.4.0/chart.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"
  defer></script>
```

`defer` controls execution timing of classic scripts; it does not affect how SRI verifies content. Attributes can appear in different orders in HTML, but all must be present when the browser processes the request.

For same-origin scripts, CORS is not needed for SRI the way cross-origin resources require it. For cross-origin CDNs, use `crossorigin="anonymous"` for public assets and configure appropriate CORS responses.

## 10. Attaching SRI to stylesheets

Example CSS on a CDN:

```html
<link
  rel="stylesheet"
  href="https://cdn.example.net/ui/3.8.0/ui.min.css"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
```

If the digest is wrong, the browser does not apply the stylesheet. Users may see an unstyled layout; monitoring is needed to distinguish SRI errors from slow CSS loads, network errors, or CSP blocks.

The hash only verifies the CSS file carrying `integrity`. If CSS references fonts, background images, or `@import`, those resources must be managed individually via URLs/versions/CORS/CSP and appropriate integrity mechanisms if supported.

## 11. CORS for cross-origin CDN assets

SRI with cross-origin resources requires a CORS-enabled request and the response must pass the CORS check. For public assets not needing cookies, the standard configuration is:

```html
<script
  src="https://cdn.example.net/vendor/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

Response from the CDN:

```http
Access-Control-Allow-Origin: *
```

If the CDN only permits a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Never arbitrarily reflect the request `Origin`. If responses require credentials, a specific origin and `Access-Control-Allow-Credentials: true` must be used; wildcard `*` cannot be used for credentialed CORS. Public JavaScript/CSS assets rarely need credentials, making `anonymous` the simpler choice.

## 12. Distinguishing runtime SRI from lockfile integrity

Package managers may record an `integrity` field in lockfiles to verify package tarballs during dependency installation. For example, npm lockfiles store digests of package tarballs. This mechanism operates at package installation time in the build environment.

SRI in HTML operates at browser runtime:

| Criterion | Lockfile integrity | Browser SRI |
| --- | --- | --- |
| Timing | When package manager downloads/installs package | When browser downloads script/stylesheet |
| Metadata | Lockfile/package manager | HTML `integrity` or supported APIs |
| Verified content | Package archive/tarball per package manager format | Bytes of resource response |
| Actor | npm/yarn/pnpm or corresponding tool | Browser |
| Interchangeable? | No | No |

Lockfiles help ensure CI installs the exact locked package archive; they do not automatically generate `integrity` for `<script>` tags in HTML. Conversely, runtime SRI does not replace lockfiles or package supply-chain checks.

## 13. Loading dynamic resources

If the application creates script elements via JavaScript, pull the URL and hash from a trusted manifest and assign metadata before appending:

```js
const asset = buildManifest.vendorChart;
const script = document.createElement("script");

script.src = asset.url;
script.integrity = asset.integrity;
script.crossOrigin = asset.crossorigin;
script.async = true;

script.addEventListener("error", () => {
  showAssetLoadError("Could not load verified chart library.");
});

document.head.append(script);
```

Never append the element first and set `integrity` afterward; the browser may have already initiated the request. Never take URLs and hashes from two untrusted sources and combine them. Validate manifest schemas, host/path allowlists, and versions before creating elements.

Never automatically retry by stripping `integrity` when a request fails. On a hash mismatch, the safe action is to halt using the asset, report the error in a controlled manner, and restore a verified artifact.

## 14. Module scripts and dependency graphs

Module scripts can import other modules:

```html
<script type="module" src="/assets/main.js"></script>
```

Attaching `integrity` to the entrypoint only verifies the resource carrying that metadata; do not assume a single hash automatically pins every separately imported module or the entire dependency graph. Module loading also uses CORS and module fetch rules.

Deployment options:

- Bundle critical dependencies into a verified artifact and attach SRI to the bundle.
- Use versioned URLs and manage integrity metadata per resource per browser/tooling support.
- If using import maps or integrity metadata mechanisms for module graphs, verify browser support and exact behavior before relying on them.
- Restrict hosts via CSP `script-src` and prevent module imports from arbitrary URLs.

Test both the entrypoint and child module requests in Network. Do not infer the entire graph is safe merely because the entrypoint passes SRI.

## 15. Preload and early resource loading

Some resources can be preloaded so the browser fetches them early. When using `link rel="preload"` for resources with SRI, integrity metadata and CORS mode must align with how the resource is consumed:

```html
<link
  rel="preload"
  as="script"
  href="https://cdn.example.net/vendor/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
```

Then the script uses the exact same URL, integrity, and CORS mode. If preload and the consuming request differ in mode or URL, the browser may fail to reuse the preloaded response and issue a duplicate request.

Only preload resources genuinely needed; preloading too many assets increases bandwidth contention and can hurt performance. Check Network to confirm the browser reuses the preloaded response.

## 16. Combining SRI with CSP

CSP and SRI protect two different parts of the loading process:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
```

```html
<script
  src="https://cdn.example.net/vendor/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

CSP restricts which script sources may be loaded; SRI checks specific file content. Both must succeed: a CSP-allowed host with a wrong hash is still blocked by SRI; a right hash on a CSP-blocked host is still never loaded.

Do not relax `script-src` to `*` just because SRI was added. An explicit host allowlist still reduces the request surface and limits URLs an altered HTML page could point to.

## 17. CDNs, caching, and immutable releases

SRI operates reliably when assets are immutable. Release models should use:

- URLs containing versions or content hashes.
- Long caches for immutable assets, e.g., `Cache-Control: public, max-age=31536000, immutable` when appropriate.
- Never overwriting content at an already-published URL.
- HTML/manifests updated together with the release.
- CDNs not minifying, injecting banners, or rewriting assets after hashes are generated.
- Planned cache purging/invalidation for HTML, without deleting old assets while cached HTML still references them.

Example:

```text
Release A:
  /assets/app.81ac2f.js  -> hash A
  /index.html            -> integrity A

Release B:
  /assets/app.95bd73.js  -> hash B
  /index.html            -> integrity B
```

Retain Release A assets while older HTML may remain cached or open in active tabs. When new HTML is released, it references Release B's URL and hash. This reduces errors caused by out-of-sync HTML and assets.

## 18. Service workers and runtime caches

Service workers can intercept requests and return responses from Cache Storage or the network. SRI still verifies the response body received by the browser for resources carrying integrity; if a service worker returns mismatched bytes, the browser can reject the resource.

When deploying SRI alongside service workers:

- Cache assets by immutable URL/version.
- Never overwrite a cache entry with different content at the same URL.
- Update the cache manifest alongside the HTML release.
- Retain old assets long enough for clients running previous releases.
- Test offline mode, worker updates, activation, and rollbacks.
- Never treat the service worker as an independent hash source if the worker/HTML itself can be altered.

If a worker is compromised or HTML is modified, an attacker can change URLs/hashes at the document layer. SRI does not automatically protect the service worker script or HTML unless they are protected by appropriate dedicated mechanisms.

## 19. Updating dependencies and rotating hashes

When upgrading libraries, URLs and digests must change together:

1. Select the new version and review release notes/changelogs.
2. Update dependencies and the lockfile.
3. Build artifacts in CI.
4. Run tests and inspect artifacts.
5. Recompute digests from the final output.
6. Update manifests/templates containing URLs and integrity.
7. Publish new assets before or simultaneously with the HTML referencing them.
8. Verify CDN responses and browser runtime.
9. Retain old artifacts during the transition window.

Do not update hashes by fetching the current CDN URL and automatically accepting the new digest. If the CDN was modified, doing so allowlists unverified content. Hashes must come from verified artifacts in a trusted pipeline.

## 20. CI/CD: automated pre-release verification

The pipeline can verify that every asset needing pinning has valid metadata:

- Manifest is not missing URLs or integrity values.
- Algorithm prefix is SHA-256/384/512.
- Digest is properly formatted Base64 with expected length.
- Hash recomputed from artifact matches manifest.
- URL belongs to allowed hosts/paths.
- Cross-origin assets have valid CORS headers.
- Rendered production HTML contains the same URL/hash as the manifest.
- No critical scripts/stylesheets are added dynamically without integrity per project policy.
- No fallback code automatically strips integrity on error.

Example hash check in Node.js:

```js
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");

const bytes = readFileSync("dist/assets/vendor.min.js");
const actual = `sha384-${createHash("sha384").update(bytes).digest("base64")}`;
const expected = buildManifest.vendor.integrity;

assert.equal(actual, expected, "SRI metadata does not match release artifact");
```

This example checks one artifact. Real systems should iterate through the manifest to verify all pinned assets, while also checking final rendered HTML. Never compute hashes from a production URL as the sole source of truth.

## 21. Runtime testing and monitoring

In the browser, verify:

1. Network requests hit the right URL and version.
2. Response bodies are the right assets, not HTML error pages or unexpected redirects.
3. Console has no integrity, CORS, or CSP errors.
4. Scripts execute and stylesheets apply as expected.
5. CDN responses include appropriate CORS headers.
6. Preload and consuming requests share consistent URL/CORS mode/integrity.
7. Caches and service workers return the right artifacts across reloads/offline states.

Errors can be monitored via browser tests, telemetry, and application error reporting. Do not log sensitive data in telemetry. An SRI mismatch can indicate out-of-sync deployments, CDN bugs, or supply chain incidents; classify and investigate rather than automatically ignoring.

## 22. Rolling back on SRI mismatch

When browsers reject a resource:

- Keep integrity enforcement enabled; do not delete the attribute for a "quick recovery."
- Identify the release, URL, digest, and actual response.
- Compare the CDN asset against the artifact in the build manifest.
- If the asset is broken, restore a verified asset at the old versioned URL or publish a new release with a valid hash.
- Publish matching HTML/manifest; maintain compatibility with cached old HTML.
- Inspect CDN caches, service workers, and clients still holding the previous release.
- If compromise is suspected, halt releases, revoke related dependencies/credentials, and follow incident procedures.

Never reuse the same versioned URL for different content. Immutable URLs make rollbacks and investigations easier.

## 23. Common deployment errors

| Error | Consequence | Resolution |
| --- | --- | --- |
| Hashing before minification | Digest mismatches released file | Compute hash after final transformation step |
| CDN rewrites content | Browser rejects asset | Disable rewriting or hash the exact final served artifact |
| Using `latest` URLs | HTML and assets can drift out of sync | Pin versioned/content-hashed URLs |
| Updating asset but forgetting HTML | Old hash mismatches new file | Release HTML/manifest in the same deployment |
| CDN CORS missing ACAO | Cross-origin SRI fails | Configure CORS for public assets |
| Using `use-credentials` unnecessarily | Increases credential exposure and CORS setup | Prefer `anonymous` for public assets |
| Hashing from live CDN without verification | May allowlist modified files | Hash from reviewed build artifacts |
| Pinning only entrypoint module | Separately imported dependencies may remain unpinned | Control module graph or bundle by design |
| Service worker caches old file | Client receives asset mismatched with HTML | Version caches and synchronize release lifecycles |
| Fallback drops integrity on error | Unverified file can execute | Halt loading, report error, and roll back safely |
| Deleting old assets immediately on deploy | Cached HTML/old tabs break | Retain old assets during transition window |
| Confusing lockfile integrity with HTML SRI | Browser lacks runtime protection | Deploy both package verification and SRI where needed |

## 24. Lab verification exercises

Only use assets and lab CDNs/domains under your control. Use harmless scripts, and never attempt to alter third-party website resources.

### Lab A — Generate hash from final artifact

1. Create `hello.js` and build/minify it into `dist/hello.min.js`.
2. Compute SHA-384 with Node.js or OpenSSL.
3. Put the URL and `integrity` into the lab page.
4. Load the page and observe the script running.
5. Change one byte of the file while keeping the old hash.

**Expected:** The original artifact runs; the modified artifact is rejected by the browser. An HTTP success status does not mean SRI succeeded.

### Lab B — CDN CORS

1. Serve the lab script on a second origin.
2. Attach `integrity` and `crossorigin="anonymous"`.
3. Remove `Access-Control-Allow-Origin` from the lab CDN response.
4. Add an appropriate ACAO and reload.

**Expected:** CORS failure and integrity mismatch are separate errors; once CORS succeeds, the browser still verifies the digest.

### Lab C — Release manifest

Generate a manifest from two versioned assets. Write a small CI step that recomputes digests from files in `dist` and compares them against the manifest. Intentionally alter the manifest or artifact to make the test fail.

**Expected:** CI halts the release when hashes mismatch; do not auto-update hashes to mask mismatches.

### Lab D — Old/new release caching

Release A, then Release B with a different asset URL. Keep HTML A open in one browser tab and load HTML B in a new tab.

**Expected:** Both releases still reference their corresponding asset/hash; Asset A is not overwritten by Content B.

### Lab E — Dynamically loaded scripts

Create a script element from the manifest, setting `src`, `integrity`, and `crossOrigin` before appending. Try modifying the hash in the manifest or using a URL outside the allowlist.

**Expected:** Invalid hashes are blocked by the browser; non-allowlisted URLs are rejected by the application before creating the request.

## 25. SRI deployment review checklist

- [ ] Inventoried scripts, stylesheets, and dynamically created resources.
- [ ] Dependencies have explicit versions and verified artifact provenance.
- [ ] Hashes are generated from the final post-build/minification artifact.
- [ ] Digests use SHA-256/384/512 and standard Base64.
- [ ] URLs and hashes are managed together via manifests/releases.
- [ ] Cross-origin CDN assets use proper CORS mode and valid ACAO.
- [ ] Public assets prefer `crossorigin="anonymous"`; credentialed CORS is used only when justified.
- [ ] CSP restricts allowed hosts independently of SRI.
- [ ] Module/dependency graphs are evaluated; entrypoint hashes are not assumed to pin the entire graph.
- [ ] Dynamic scripts/links receive integrity before appending.
- [ ] Preload metadata matches consuming requests.
- [ ] CDNs do not rewrite assets after hashes are generated.
- [ ] HTML, manifests, assets, and service worker caches are versioned in sync.
- [ ] CI verifies digests of artifacts and final HTML content.
- [ ] Browser integration tests cover hash mismatch, CORS, and CSP.
- [ ] No automatic fallbacks strip integrity.
- [ ] Rollbacks preserve verified HTML/asset/hash pairs.
- [ ] Owners monitor dependencies, CDNs, and integrity errors post-release.

## 26. Self-check questions

1. Why does SRI deployment require a process to generate hashes from reviewed artifacts?
2. Which build steps can change a digest?
3. Why are versioned URLs better than `latest` aliases when using SRI?
4. What CORS conditions do cross-origin resources require?
5. How does lockfile integrity differ from browser SRI?
6. Why doesn't an entrypoint hash implicitly pin every module dependency?
7. How must HTML, manifests, and CDN caches be released in sync?
8. How can a service worker affect serving the right asset version?
9. Why shouldn't you automatically drop `integrity` when a resource load fails?
10. When the browser returns an integrity error, which artifacts/responses should be compared?

## 27. Key takeaways

SRI deployment does not stop at adding an `integrity` attribute to HTML. You must inventory resources, pin versions, verify dependency sources, generate digests from final artifacts, manage manifests, configure CORS for CDNs, and release HTML/assets in sync. Lockfile integrity protects package installation; browser SRI protects resources loaded at runtime.

Automate hash checks in CI, use immutable URLs, test module/dynamic resources, synchronize caches/service workers, and prepare rollbacks to verified artifacts. On an integrity mismatch, investigate the CDN, build, and release; never strip the attribute to let unverified files execute. **SRI is only trustworthy when hashes, HTML, and artifacts all originate from a controlled release process.**
