# Hash source

> **Chapter:** Advanced CSP  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

In Content Security Policy (CSP), **hash source** allows the browser to execute an inline script block or apply an inline style block when its content matches a hash value declared in the policy. Instead of allowing all inline code or having to generate a separate nonce for every response, the application can allowlist exact static blocks that have been reviewed and included in the build.

Hash source is useful when inline content is stable, controlled in source code, and needs to work with a strict CSP. However, a hash is not a secret, does not authenticate users, and does not replace output encoding, DOM sink controls, or code review. If an attacker can re-inject the exact allowlisted code snippet, the browser can still accept it. It is important to understand what hashes protect, how to compute exact content bytes, and the cases requiring `'unsafe-hashes'`.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain hash source in CSP and the supported hash algorithms.
2. Compute hashes for inline `<script>` and `<style>` blocks from their exact content.
3. Distinguish hash source from nonce source and Subresource Integrity (SRI).
4. Understand why whitespace, line breaks, or build steps can cause hash mismatches.
5. Identify situations that require `'unsafe-hashes'` for event handlers and style attributes.
6. Build hash policies following the principle of least privilege.
7. Integrate hash generation into build/release pipelines and run regression tests.
8. Diagnose CSP violations when hashes mismatch or policies are overridden.

## 2. What is hash source?

Hash source is a source expression in CSP of the form:

```text
'sha256-BASE64_DIGEST'
'sha384-BASE64_DIGEST'
'sha512-BASE64_DIGEST'
```

The browser computes the digest of the corresponding inline content and compares it against the hashes in the policy. If the algorithm and digest match, that block can be allowed under the applicable directive.

Example policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-HASH_CUA_SCRIPT'; style-src 'self' 'sha256-HASH_CUA_STYLE'; object-src 'none'; base-uri 'none'
```

In this example:

- `script-src` contains the hash for an inline script block.
- `style-src` contains the hash for an inline style block.
- `'self'` allows same-origin script/style resources under their respective directives.
- `object-src 'none'` and `base-uri 'none'` are other CSP layers, not part of the hashing algorithm.

`HASH_CUA_SCRIPT` and `HASH_CUA_STYLE` are placeholders only, not valid digests. When deploying, they must be replaced with Base64 digests computed from actual content.

Standard CSP hash source algorithms include SHA-256, SHA-384, and SHA-512. Do not use SHA-1. The digest uses **standard Base64**, not hexadecimal and not Base64URL.

## 3. Hashes for inline `<script>` blocks

Suppose a page has a static inline script:

```html
<script>
  console.log("Application initialized");
</script>
```

The hash is computed over the **script content inside the element**, excluding the opening `<script>` and closing `</script>` tags. The content must be taken from the final HTML that the server sends to the browser, after templates, minifiers, or build tools have processed it.

The policy will contain a source expression such as:

```http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_DIGEST'
```

The browser only allows inline script blocks whose content matches the digest. If the script changes, the old hash no longer matches and the browser blocks the block.

### 3.1 Hash is not the hash of the entire HTML file

Do not compute the hash over the entire HTML document or include both `<script>` tags. Extract the exact script block content. If a page has three different inline script blocks, each block needs its corresponding hash, unless their content is identical and produces the same digest.

Do not confuse hash source with a hash of a URL or JavaScript filename. For external scripts, there is a specific rule involving `integrity` and SRI in section 9.

## 4. Computing exact hashes

Hashing operates on bytes. Changing even a single byte in the input content changes the digest drastically. Easily overlooked differences include:

- Leading/trailing whitespace.
- LF (`\n`) vs. CRLF (`\r\n`) line endings.
- Tabs and number of spaces.
- Uppercase/lowercase characters.
- Single/double quotes and backslashes.
- Unicode characters and byte encoding.
- Content after template rendering, minification, or transformation.

Compute the hash from the **final published content**, not from the code snippet in the editor prior to build steps.

### 4.1 Computing with Node.js

Create a file `inline-script.js` containing only the exact content between the `<script>` tags in the final HTML, excluding the two HTML tags:

```js
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");

const exactContent = readFileSync("inline-script.js");
const digest = createHash("sha256").update(exactContent).digest("base64");

console.log(`'sha256-${digest}'`);
```

Reading the file as a Buffer preserves exact bytes, including newlines and encoding. Do not read it as a string and automatically normalize line endings before hashing if the goal is to match the HTML response.

### 4.2 Computing with OpenSSL

With a file containing the exact block content:

```bash
openssl dgst -sha256 -binary inline-script.js | openssl base64 -A
```

The Base64 output is inserted into the source expression:

```text
'sha256-BASE64_RESULT'
```

`-sha384` or `-sha512` can be used if the policy and build process choose the corresponding algorithm. Use the same algorithm when computing the digest and declaring the prefix.

### 4.3 Verifying bytes before release

If a hash mismatches, save the actual HTML response from Network and extract the block content from that response. Compare its bytes with the file used to generate the hash. Do not just eyeball two code snippets in the editor because template engines, CDNs, minifiers, or middleware may alter the output.

## 5. Whitespace and build steps can change the hash

For example, the two blocks below look nearly identical, but their content differs:

```html
<script>initializeApp();</script>
```

```html
<script>
  initializeApp();
</script>
```

The content between the tags differs in newlines and whitespace, so the hashes may differ. Minifiers can strip whitespace; formatters can add newlines; template engines can insert indentation. The hash must match the content after those transformations.

The workflow should be:

1. Render or build HTML according to production configuration.
2. Extract the final inline blocks.
3. Compute hashes over the published content.
4. Generate the CSP header alongside the HTML artifact.
5. Test the response behind any proxy/CDN to confirm content is not transformed further.

Do not manually edit hashes in headers after every code change. Let the build pipeline generate and update the policy from the same content source.

## 6. Hashes for inline `<style>` blocks

Hash source also applies to inline style elements:

```html
<style>
  .notice {
    color: #2457a7;
    font-weight: 600;
  }
</style>
```

The policy can include:

```http
Content-Security-Policy: style-src 'self' 'sha256-BASE64_DIGEST'
```

The hash is computed over the content of the style block, excluding the `<style>` tags. If the CSS is reformatted or dynamic content changes, the hash must be regenerated. For some static inline blocks, hashes can be easier to manage than nonces because a fresh nonce is not needed per response.

If the application uses `style-src-elem`, the hash for style elements must be placed in the directive that applies to style elements. If the granular directive is absent, the browser falls back to `style-src` and then `default-src` per CSP rules.

## 7. Hash source does not automatically allow style attributes or event handlers

A common misconception is assuming that adding a hash to `script-src` allows any inline JavaScript, or adding a hash to `style-src` allows any `style="..."`. This is incorrect.

Example:

```html
<button onclick="saveDraft()">Save</button>
<div style="color: #2457a7">Notice</div>
```

These cases are **inline attributes**, not script/style elements. To allow specific attributes by hash, CSP requires the `'unsafe-hashes'` keyword together with the appropriate hash in the corresponding directive.

## 8. `'unsafe-hashes'` for event handlers and style attributes

`'unsafe-hashes'` allows the browser to apply hash sources to certain inline event handlers or style attributes. This is an exception that requires careful consideration because it expands hash scope beyond `<script>`/`<style>` elements.

### 8.1 Event handler attributes

Legacy HTML example:

```html
<button onclick="saveDraft()">Save</button>
```

With CSP Level 3, a specific handler can be allowed with a policy like:

```http
Content-Security-Policy: script-src 'self'; script-src-attr 'unsafe-hashes' 'sha256-HASH_OF_HANDLER'
```

The hash is computed over the handler content as interpreted by the browser from the attribute, such as `saveDraft()`; do not hash the entire button HTML string or the attribute name. If `script-src-attr` is not declared, `script-src` is the fallback for inline handlers.

### 8.2 Style attributes

Example:

```html
<div style="color: #2457a7">Notice</div>
```

The policy can use:

```http
Content-Security-Policy: style-src 'self'; style-src-attr 'unsafe-hashes' 'sha256-HASH_OF_STYLE_ATTRIBUTE'
```

The hash is computed over the style attribute value, excluding the `style` name and HTML quotes. If `style-src-attr` is absent, the browser falls back to `style-src`.

### 8.3 Why does `'unsafe-hashes'` increase risk?

Hashes are public values in the CSP header. If a handler is allowlisted by hash, an attacker can try injecting the exact same handler content into another attribute they control. The browser does not know which block/attribute is the "original"; it only compares content against allowed hashes.

Therefore:

- Only use `'unsafe-hashes'` for a few legacy cases where truly needed.
- Keep allowlisted handlers short and free of unintended sensitive privileges.
- Do not use hashes to allow generic handlers or handlers that accept untrusted data.
- Prefer migrating inline event handlers to `addEventListener`.
- Prefer migrating style attributes to classes and stylesheets.

## 9. Hash source and Subresource Integrity (SRI)

Both CSP hash source and **Subresource Integrity (SRI)** use digests, but they serve different purposes and appear in different places.

| Mechanism | Where declared | Purpose |
| --- | --- | --- |
| CSP hash source for inline blocks | CSP header, e.g., `script-src 'sha384-...'` | Allow specific inline content by hash |
| SRI | `integrity` attribute on `<script>` or `<link>` | Browser verifies downloaded resource content matches expected digest |
| CSP hash source for external scripts | CSP header paired with matching `integrity` on the element per CSP Level 3 | Allow external script based on resource hash metadata |

Example external script with SRI:

```html
<script
  src="https://cdn.example.com/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
```

SRI checks the bytes of the downloaded JavaScript file. For CSP to allow an external script via hash source, CSP Level 3 can match the hash in `integrity` against hashes listed in `script-src`. If the resource is cross-origin, SRI also requires a response that satisfies appropriate CORS rules; `crossorigin="anonymous"` with a suitable `Access-Control-Allow-Origin` header is commonly used.

SRI does not replace CSP: SRI verifies the integrity of a specific resource, while CSP restricts which sources/behaviors the browser permits. A CSP hash for an inline block also does not automatically provide verification for external files if the corresponding integrity rule is missing.

## 10. How does hash source differ from nonce source?

| Criterion | Hash source | Nonce source |
| --- | --- | --- |
| Based on | Exact content of the block | Matching nonce value between header and element |
| Suitable for | Static, stable inline code | Inline code that changes or is rendered dynamically per response |
| Value | Can be computed at build time | Must be generated randomly for every response |
| HTML caching | Easier to cache if content and policy are stable | Must ensure header/HTML nonces belong to the same response and are not improperly reused |
| When content changes | Must recompute hash | No need to change nonce logic just because code changes, though nonce must still be random per response |
| Secrecy | Hash is not secret | Nonce must be unpredictable and not leaked before response is sent |

Choose hashes when inline blocks are static and the build pipeline can maintain exact digests. Choose nonces when inline content is dynamically generated or many blocks vary per response. Both approaches can be combined in the same policy if there is a clear reason.

Do not use a fixed nonce as a fake hash. Nonces must be freshly generated via CSPRNG for every HTML response. Hashes do not need to be secret; safety comes from allowlisting only reviewed content and keeping other blocks unable to execute.

## 11. Hashes are not secret signatures and do not prevent all HTML injection

A hash source is not a secret token. Anyone receiving the response can read the CSP header and see the allowed digests. A hash only proves the candidate content matches a declared digest; it does not prove DOM location or markup author intent.

If an attacker can inject markup and copy the exact content of an allowlisted inline script, the browser can accept the block with the matching hash. Therefore:

- Do not allowlist a generic script capable of dangerous actions based on untrusted DOM data.
- Keep inline blocks small, static, and low-privilege.
- Do not use hash source instead of output encoding or sanitizers.
- Fix DOM XSS at source/sink; consider Trusted Types to control injection sinks.
- CSP still needs `object-src`, `base-uri`, `frame-ancestors`, `connect-src`, and other directives according to the threat model.

Hash source also does not automatically allow `eval()` or `Function()`. String execution privileges are controlled by separate rules, such as `'unsafe-eval'`; do not add them just to resolve CSP errors.

## 12. Fallbacks and applicable directives

Hashes must be placed in the directive corresponding to the content type:

| Content | Preferred directive | Fallback when missing |
| --- | --- | --- |
| Inline `<script>` block | `script-src-elem` if declared; otherwise `script-src` | `default-src` |
| Inline event handler | `script-src-attr` if declared; otherwise `script-src` | `default-src` |
| Inline `<style>` block | `style-src-elem` if declared; otherwise `style-src` | `default-src` |
| `style` attribute | `style-src-attr` if declared; otherwise `style-src` | `default-src` |

Example split policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; script-src-elem 'self' 'sha256-HASH_SCRIPT'; script-src-attr 'none'; style-src 'self'; style-src-elem 'self' 'sha256-HASH_STYLE'; style-src-attr 'none'
```

This policy allows specific blocks by hash in elements while blocking inline event handlers and style attributes. More specific directives can change how `script-src`/`style-src` are applied; inspect the complete policy and target browser support.

## 13. Generating hashes in the build pipeline

Hash sources are easiest to maintain when generated automatically from the exact artifact the system releases. A basic pipeline:

1. Build and render HTML using production configuration.
2. Identify approved inline script/style blocks.
3. Extract exact content after all transform/minify steps.
4. Compute SHA-256/384/512 and encode in standard Base64.
5. Generate the CSP header from the generated list of hashes.
6. Test the HTML response and header in a production-like environment.
7. Release HTML and CSP in the same version.
8. When inline content changes, the build automatically recomputes hashes and updates the policy.

Do not maintain hash lists manually in multiple places. Avoid situations where templates are updated but the gateway's CSP header still uses old hashes. Store a build/artifact manifest to track which hash corresponds to which block and version.

### 13.1 Cache and CDN

With hash source, policies are generally stable if inline content is stable. However, a CDN or reverse proxy might minify HTML, inject scripts/styles, or alter whitespace after hashes are generated. In that case, the browser sees content differing from the digest and blocks the block.

If infrastructure performs HTML rewriting, you must:

- Compute hashes after the final rewrite step; or disable rewriting for HTML with hash policies.
- Ensure HTML and CSP headers are cached/invalidated together.
- Never serve one version of HTML with another version's CSP.
- Test the final response through the CDN, not just from the origin server.

## 14. Practical policy examples

### 14.1 Allowing only a single static inline script

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-HASH_INLINE_SCRIPT'; object-src 'none'; base-uri 'none'
```

Suitable when an application has a single static bootstrap script that needs to be inline. Other inline scripts without a matching hash will be blocked.

### 14.2 Allowing a static style block and blocking style attributes

```http
Content-Security-Policy: default-src 'self'; style-src 'self' 'sha256-HASH_STYLE_BLOCK'; style-src-attr 'none'
```

The style block is allowed by hash; style attributes are blocked. A separate `style-src-elem` may be needed if the policy uses Level 3 directives.

### 14.3 Policy for inline blocks and external scripts with SRI

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha384-HASH_EXTERNAL_SCRIPT' 'sha256-HASH_INLINE_BOOTSTRAP'; object-src 'none'; base-uri 'none'
```

External scripts require `integrity` matching the CSP-allowed hash per browser support rules; the inline bootstrap needs content matching its corresponding hash. If using a cross-origin CDN, verify SRI/CORS and actual responses.

`HASH_*` values are placeholders. Do not copy these policies verbatim into production before generating digests, verifying resource sources, and testing thoroughly.

## 15. Debugging hash mismatches

When the browser reports a CSP violation, check in order:

1. Identify the violated directive: `script-src`, `script-src-elem`, `script-src-attr`, `style-src`, `style-src-elem`, or `style-src-attr`.
2. Identify the content type: inline element, event handler, style attribute, or external resource.
3. Inspect the actual CSP headers in Network; multiple policies may be enforced simultaneously.
4. Extract exact content from the HTML response, not from the pre-render source template.
5. Check whitespace, line endings, encoding, and transforms/minification.
6. Recompute the digest with the correct algorithm and standard Base64.
7. If it is an attribute, confirm the policy has `'unsafe-hashes'` and the hash is in the right directive.
8. If it is an external script, check `integrity`, CSP hash source, and CORS/SRI if cross-origin.
9. Check whether proxies/CDNs add CSP headers or modify HTML.
10. Add regression tests so the build catches hash drift before release.

A page can receive multiple CSP headers. The browser enforces all policies simultaneously, so one header allowing a hash cannot relax another policy blocking inline code. Inspect all headers, including those added at the gateway/CDN.

## 16. Report-Only and safe rollout

Before enforcing a hash policy, you can use `Content-Security-Policy-Report-Only` to observe existing inline blocks and determine which blocks truly need to remain.

Example:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'sha256-HASH_INLINE_SCRIPT'; style-src 'self' 'sha256-HASH_STYLE'; report-to csp-endpoint
```

Report-Only does not block content; it reports violations according to the reporting configuration. If the response also has another enforcing CSP header, that enforcing policy still blocks as usual.

Rollout process:

1. Collect inline scripts/styles running on critical flows.
2. Classify static blocks, dynamic blocks, event handlers, and style attributes.
3. Move inline handlers to `addEventListener` and style attributes to classes where possible.
4. Generate hashes for static blocks that genuinely need to stay.
5. Inspect reports in staging and an appropriate production cohort.
6. Resolve legitimate violations; do not automatically add hashes for every block without review.
7. Switch the policy to enforcement and monitor UI/functional errors.

Do not put a report endpoint into a policy without protecting it from spam and untrusted data. CSP reports can contain URLs and details about blocked resources; restrict storage and access permissions according to data policy.

## 17. Lab verification in a lab environment

Perform this on a local page or lab application you manage. Use benign scripts/styles and dummy data; do not test on external websites.

### Test A — Hash for inline script

Create a page with a static inline script that logs a message to Console. Extract the exact script block content, compute SHA-256 with Node.js or OpenSSL, and add the digest to `script-src`.

**Expected:** The block matching the hash executes; if you change a single character or whitespace while keeping the old hash, the browser raises a violation and blocks the block.

### Test B — Hash for inline style

Create a static `<style>` block, compute the block content hash, and add it to `style-src` or `style-src-elem` per the policy.

**Expected:** The style block matching the hash is applied. When CSS is reformatted or a new line is added, the old digest no longer matches.

### Test C — Event handler and `'unsafe-hashes'`

In the lab, create a button with a benign handler. Compare a hash-only policy against a policy with `'unsafe-hashes'` and the hash in `script-src-attr`.

**Expected:** A hash alone does not authorize inline event handlers; a policy with `'unsafe-hashes'` and the matching digest can allow the specific handler in supporting browsers. Afterward, migrate the handler to `addEventListener` and remove the exception.

### Test D — Comparing CSP hash with SRI

Create a static JavaScript file and attach `integrity` to the script tag. Try modifying a byte of the file after computing the digest; observe SRI. Then test a CSP hash policy for an external script with corresponding integrity.

**Expected:** SRI checks the downloaded resource content; CSP decides whether the script is allowed by policy. For cross-origin CDNs, proper CORS configuration is required for SRI.

### Test E — Build output and caching

Have a build tool format/minify HTML after the hash is computed. Compare digests before/after and check in the browser. Then adjust the pipeline so hashes are generated from the final artifact.

**Expected:** Hashes from untransformed source may not match the published HTML. Generating hashes after the final step and caching HTML/headers under the same version eliminates discrepancies.

## 18. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Hashing the whole HTML file or including `<script>` tags | CSP matches the block content, not the full document | Hash only the exact content inside the element |
| Computing hash from pre-minification source | Final HTML has different bytes | Compute from the artifact after build/transform |
| Using hex instead of Base64 | CSP source expressions require Base64 digests | Use standard Base64 |
| Using Base64URL | Alphabet/format differs from standard Base64 digests | Use standard Base64 |
| Assuming hashes ignore whitespace | Content changes change the digest | Keep output deterministic and generate hashes automatically |
| Adding hash to `script-src` to allow `onclick` | Event handlers require `'unsafe-hashes'` rules | Refactor handlers or use a scoped exception |
| Adding hash to `style-src` to allow any style attribute | Style attributes have separate directives/conditions | Use `style-src-attr` and `'unsafe-hashes'` only if truly necessary |
| Confusing CSP hash with SRI | One is an authorization policy, the other verifies resource integrity | Use the right mechanism and combine when needed |
| Treating hashes as secrets | CSP headers are public | Do not rely on digest secrecy |
| Allowlisting overly generic script blocks | Attackers may try re-injecting the exact allowed block | Keep blocks small, static, low-privilege, and fix HTML injection |
| Header hash and HTML from different versions | Browser blocks block due to mismatch | Release and cache synchronously with the same artifact |
| Adding multiple CSP headers without checking | Policies are enforced simultaneously | Inspect headers from app, proxy, and CDN |

## 19. Hash source review checklist

- [ ] Hashes are only used for static, reviewed, genuinely necessary inline blocks.
- [ ] Digests use SHA-256, SHA-384, or SHA-512 with standard Base64.
- [ ] Hashes are computed over the exact content of the block, excluding outer tags.
- [ ] Whitespace, newlines, encoding, and minification/build steps are accounted for.
- [ ] Hashes are generated automatically from the final artifact.
- [ ] Hashes for `<script>` are placed in the appropriate script directive.
- [ ] Hashes for `<style>` are placed in the appropriate style directive.
- [ ] Event handlers/style attributes are allowed only when `'unsafe-hashes'` and its scope are clearly understood.
- [ ] Removing inline event handlers and style attributes via refactoring is prioritized.
- [ ] External scripts use SRI `integrity` when byte verification is needed; CSP policies are also checked separately.
- [ ] Hashes are never treated as secrets or proof of authentication.
- [ ] Allowlisted inline blocks are small, static, and have no dangerous behavior driven by untrusted data.
- [ ] HTML and CSP headers are released/cached together.
- [ ] Multiple CSP headers, Report-Only, and enforcement have been tested on target browsers.
- [ ] Regression tests exist to catch hash mismatches before release.

## 20. Self-check questions

1. What format does a hash source take in CSP and which algorithms are supported?
2. When hashing an inline `<script>`, which part of the HTML is included in the digest?
3. Why can newlines or minification steps cause a hash mismatch?
4. How does a hash for a `<style>` block differ from a hash for a `style` attribute?
5. In what situation is `'unsafe-hashes'` required and why does it expand the allowed scope?
6. How do CSP hash source and SRI differ in goal and declaration location?
7. Why is a hash not a secret and why does it not by itself stop an attacker from re-injecting an allowlisted block?
8. When is hash source more suitable than nonce, and vice versa?
9. If a policy allows a hash yet the browser still blocks it, what factors should be checked?
10. How can a build pipeline ensure HTML and the CSP header always share the same hashes?

## 21. Key takeaway

Hash source allows a specific inline script or style when its content digest matches a hash in the CSP. Hashes must be computed over the exact content the browser receives, using SHA-256/384/512 and standard Base64. Whitespace, line endings, Unicode, and build/minification steps all alter the digest.

Hashes for `<script>`/`<style>` elements differ from hashes for event handlers or style attributes; attributes require `'unsafe-hashes'` and should be refactored when possible. CSP hashes also differ from SRI: CSP decides execution permission by policy, while SRI verifies downloaded resource content. **Generate hashes from the final artifact, allowlist small reviewed blocks, synchronize HTML with the CSP header, and continue defending against XSS at source/sink.**
