# CDN security: protecting web resources distributed via CDN

## Learning objectives

After this lesson, learners will be able to:

1. Explain the role of a Content Delivery Network (CDN) and trust boundaries when loading third-party resources into a web page.
2. Identify risks from CDN compromise, compromised provider accounts, DNS, cache poisoning, and mutable resource URLs.
3. Use Subresource Integrity (SRI) so the browser verifies script and stylesheet content before applying it.
4. Configure version pinning, integrity hashes, crossorigin, and CORS appropriately for cross-origin resources.
5. Combine CDN allowlists with Content Security Policy (CSP), TLS, pipeline controls, and dependency governance.
6. Distinguish SRI from CORS, CSP, TLS, and iframe sandboxing mechanisms.
7. Test CDN assets using Chrome DevTools, curl, and incident procedures when hashes do not match.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web application to understand Same-Origin Policy, CORS, and isolation mechanisms; while practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior. CDN security applies those principles to resources distributed from external networks or providers.

## 1. What does a CDN do and why does it relate to security?

A Content Delivery Network (CDN) is a network of servers distributing content from points of presence close to users. Websites often use CDNs to serve:

- JavaScript and CSS.
- Fonts, images, videos, and static files.
- Shared frontend libraries.
- Downloadable files and cached content.
- APIs or dynamic content in certain architectures.

Example of a page loading a library from a CDN:

```html
<script src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"></script>
<link
  rel="stylesheet"
  href="https://cdn.example.net/libs/ui/4.2.1/ui.min.css">
```

CDNs reduce latency and load on the origin server. However, when a page embeds JavaScript from a CDN, the website is trusting the provider, path, version, and release process of that resource.

### Trust boundary of third-party scripts

A crucial point: JavaScript downloaded from a CDN and executed in a document typically runs with the privileges of the embedding page. Having the file reside on another origin does not place the script in an isolated sandbox.

A third-party script can, depending on page and browser permissions:

- Read and modify the page DOM.
- Read data displayed in the UI and unprotected values.
- Read cookies without the HttpOnly attribute.
- Access localStorage/sessionStorage of the embedding origin.
- Send requests to APIs that the page is allowed to call.
- Attach event listeners and alter UI behavior.

Cookies with HttpOnly still cannot be read directly by JavaScript, but a malicious script can perform actions within the user's session using the page's JavaScript privileges. Therefore, bringing a script from a CDN into a page grants that script nearly the same trust level as first-party code.

### Threat model: compromised CDN or delivery path

| Threat | Example | Impact |
| --- | --- | --- |
| CDN account compromise | Attacker hijacks provider admin account or API token | Alters file content, redirects, or distribution config |
| Publisher compromise | Library package/release account is compromised | A new version containing malicious code is published |
| Mutable URL | Page references latest or an unpinned branch | Content changes without HTML changing |
| DNS or routing compromise | Users are routed to a different endpoint | Fake resources may be distributed |
| Cache poisoning | Cache stores wrong response due to cache key or unseparated requests | Malicious or cross-tenant content is served |
| Build pipeline compromise | Pipeline gets injected with an artifact-modifying step | Malicious file is released alongside a new hash |
| Third-party script abuse | Analytics/tag manager script is abused | Harvests data or alters the DOM |

A CDN does not automatically make resources safe. You must verify the content, publishing source, and privileges of loaded code.

## 2. Defense layers when using a CDN

No single header solves all risks. A practical configuration typically combines:

| Defense layer | Question addressed |
| --- | --- |
| HTTPS/TLS | Is the connection to the CDN encrypted and the server authenticated? |
| Version pinning | Does the website reference the exact reviewed version? |
| Subresource Integrity (SRI) | Do downloaded bytes match the approved hash? |
| CORS | Is the browser permitted to perform a CORS fetch for the cross-origin resource? |
| CSP | From which sources is the page allowed to load scripts/styles? |
| Cache policy | Does the CDN cache the right content and right tenant? |
| Supply-chain governance | Who has permission to publish, update, and approve dependencies? |
| Monitoring/incident response | Can unexpected changes be detected and rolled back? |

SRI protects the integrity of certain resources loaded by the browser through HTML elements. It does not verify the full behavior of a script, does not protect the original HTML from being modified, and does not replace dependency governance.

## 3. Version pinning: referencing fixed versions

Do not use URLs whose content can change over time:

```html
<!-- Risky: URL points to a changing version -->
<script src="https://cdn.example.net/libs/ui/latest/ui.min.js"></script>
<script src="https://cdn.example.net/libs/ui/main/ui.min.js"></script>
```

Prefer URLs with a specific version:

```html
<script src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"></script>
```

Version pinning helps:

- Clearly identify the artifact being used.
- Avoid unexpected updates when the publisher replaces the file at the old URL.
- Make build reproduction and incident investigation easier.
- Combine with SRI so the browser verifies bytes.

However, a fixed version does not automatically prove that version is safe. A release compromised from the outset can still be pinned. Review changelogs, publishing sources, signatures/provenance if available, and test results before upgrading versions.

### Content-addressed URLs

Some systems publish files with names containing content hashes, for example:

```text
assets/app.8c7f1a2d.min.js
assets/vendor.4a5d9e10.min.css
```

Content-addressed filenames support long-lived caching and reduce version mix-ups. A hash in the filename does not replace SRI: the browser does not automatically compare content against a hash in the URL path without integrity metadata.

## 4. What is Subresource Integrity (SRI)?

Subresource Integrity (SRI) allows a page to declare a cryptographic hash of the expected content. The browser downloads the resource, computes the hash over the received content, and compares it against the value in the integrity attribute.

If the content does not match, the browser refuses to use the resource and logs an error in the Console.

Example:

```html
<script
  src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"
  integrity="sha384-BASE64_HASH_FROM_REVIEWED_FILE"
  crossorigin="anonymous"></script>
```

The illustrative value BASE64_HASH_FROM_REVIEWED_FILE must be replaced with the real hash of the exact file. Never copy placeholders into production.

### What does SRI check?

SRI verifies whether the referenced resource content matches the declared digest. If a CDN, cache, or network path returns a different version, the browser detects the mismatch and blocks the resource.

```text
HTML declares hash of ui.min.js version 4.2.1
                     |
                     v
Browser downloads bytes from CDN
                     |
                     v
Browser computes SHA-384
                     |
            +--------+--------+
            |                 |
       Hash matches       Mismatch
            |                 |
            v                 v
      Use resource      Block resource
```

### What does SRI NOT verify?

SRI does not prove:

- That the code was reviewed for logic or is free of backdoors.
- That the publisher is trustworthy.
- That the pinned version has no vulnerabilities.
- That the original HTML and integrity attribute were not modified by an attacker.
- That every script or resource subsequently loaded by the script is safe.
- That requests sent from the page are not abused.

If an attacker gains write access to the HTML origin, they can alter both the URL and the integrity hash. Therefore, protecting the origin, build pipeline, and publishing permissions remains critical.

### Which resources commonly support SRI?

SRI is commonly used with:

- External scripts loaded via script elements.
- External stylesheets loaded via link rel="stylesheet".

Do not assume integrity can be added to all resource types such as images, videos, fetch, or arbitrary JavaScript-initiated requests. For other resource types, use controls suited to the API and platform.

## 5. Generating integrity hashes

Hashes must be generated from the exact artifact to be released. Do not generate hashes from reformatted files, from another version, or from responses of unverified origin.

### Using OpenSSL

For SHA-384:

```bash
openssl dgst -sha384 -binary ui.min.js | openssl base64 -A
```

Prepend the sha384- prefix to the Base64 output:

```text
sha384-<BASE64_OUTPUT>
```

SHA-256 or SHA-512 may be used; SHA-384 is commonly used in SRI examples. Do not use weak hashes or custom algorithms.

### Generating hashes for verified downloaded files

A sound workflow:

1. Obtain the artifact from an official release or an organization-trusted registry.
2. Verify the version, signatures/provenance, and checksums provided by the publisher if available.
3. Store the artifact in the build workspace.
4. Compute the SRI hash from that exact file.
5. Review changes in HTML and the dependency manifest.
6. Release the HTML and assets together in a tested release.

Do not take the hash from the same CDN under suspicion and treat it as an independent verification source. If an attacker controls the CDN and content, they can supply both a malicious file and its hash.

### SRI and byte changes

If resource content changes at all, the hash may no longer match:

- The publisher updates the file at the old URL.
- The CDN minifies or rewrites JavaScript/CSS.
- The pipeline adds banners, license comments, or modifies whitespace.
- An optimization plugin alters the stylesheet.
- An endpoint returns different content depending on user-agent or request.

SRI verifies the actual content, without knowing that two files are logically equivalent. Pin artifacts and avoid content transformations after hash generation.

## 6. SRI for cross-origin resources: CORS is required

When using SRI with resources from another origin, the browser must perform a CORS-enabled request and the CDN must allow the page's origin to load the resource. In HTML, declare crossorigin="anonymous" for public resources:

```html
<script
  src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"
  integrity="sha384-BASE64_HASH"
  crossorigin="anonymous"></script>

<link
  rel="stylesheet"
  href="https://cdn.example.net/libs/ui/4.2.1/ui.min.css"
  integrity="sha384-BASE64_HASH"
  crossorigin="anonymous">
```

The CDN must return appropriate CORS response headers. For public assets not needing cookies:

```http
Access-Control-Allow-Origin: *
```

Or the CDN can return the exact allowed origin:

```http
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
```

Credentials do not need to be enabled for public libraries. crossorigin="anonymous" does not send cross-origin credentials per anonymous CORS mode. If the resource genuinely requires cookies/credentials, CORS must be configured strictly with a specific origin and re-evaluated since public resources should rarely depend on user sessions.

### CORS does not sandbox scripts

CORS in this context permits the browser to fetch in CORS mode and provide a valid response for SRI verification. It does not turn JavaScript into code running inside a CDN sandbox.

Once the script is accepted and executed, it still runs in the embedding document's context. Therefore:

- Do not load a script from a source merely because that CDN returns Access-Control-Allow-Origin: *.
- Do not treat CORS as a script behavior control mechanism.
- Combine exact versions, SRI, CSP, and dependency reviews.

### Common error when crossorigin is missing

If cross-origin SRI is declared but the CDN does not allow CORS, the browser may block the resource and report a CORS or integrity error in the Console. Check all of the following:

1. The element's crossorigin attribute.
2. The Access-Control-Allow-Origin response header.
3. The redirect chain and final response.
4. Whether the URL actually points to the right file.
5. Whether the hash was generated from the exact bytes.

## 7. CSP and SRI work together

CSP and SRI answer two different questions:

| Mechanism | Controls |
| --- | --- |
| CSP script-src | From which sources and under what policy the page may load or execute scripts |
| SRI integrity | Whether the downloaded script/stylesheet content matches the declared hash |
| CORS | Whether the browser is permitted to perform a CORS fetch for a cross-origin resource |
| TLS | Whether the connection to the server is encrypted and authenticated |

Example CSP policy permitting a CDN:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.net; style-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
```

This host allowlist policy limits script/style sources, yet if the CDN host is compromised, a malicious file on that same host still satisfies the host allowlist. SRI adds content verification on each element carrying integrity.

### Do not allow an entire CDN ecosystem if only one file is needed

The policy:

```http
Content-Security-Policy: script-src https:
```

allows scripts from a vast number of HTTPS hosts. If the application only uses a specific CDN, narrow the source list. Similarly, do not add wildcard hosts or domains of every marketing service just so one script works.

### CSP does not replace SRI

A CSP host allowlist generally does not bind file bytes. If a file on a CDN is modified while still served from an allowed host, host-based CSP may still permit it. SRI verifies content against the pinned hash.

Conversely, SRI does not replace CSP: it does not restrict all script sources a page can load, does not protect inline scripts, and does not govern all dynamic loading.

## 8. Example of CDN integration with SRI

### Scripts and stylesheets

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>CDN integrity demo</title>

  <link
    rel="stylesheet"
    href="https://cdn.example.net/libs/ui/4.2.1/ui.min.css"
    integrity="sha384-REPLACE_WITH_REVIEWED_CSS_HASH"
    crossorigin="anonymous">
</head>
<body>
  <main id="app"></main>

  <script
    src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"
    integrity="sha384-REPLACE_WITH_REVIEWED_JS_HASH"
    crossorigin="anonymous"
    defer></script>
</body>
</html>
```

Replace both illustrative hash values with digests of the exact CSS and JS files. Never share one hash between two different files.

### Controlled fallback

If the CDN is unavailable or fails integrity verification, the browser does not automatically find a safe replacement. If the product requires a fallback, a locally built and tested copy can be prepared:

```html
<script>
  function loadLocalFallback() {
    const fallback = document.createElement("script");
    fallback.src = "/assets/ui-4.2.1.min.js";
    fallback.integrity = "sha384-REVIEWED_LOCAL_HASH";
    fallback.crossOrigin = "anonymous";
    document.head.append(fallback);
  }
</script>

<script
  src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"
  integrity="sha384-REVIEWED_CDN_HASH"
  crossorigin="anonymous"
  defer></script>

<script>
  const primary = document.querySelector(
    'script[src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"]'
  );
  primary.addEventListener("error", loadLocalFallback, { once: true });
</script>
```

This example only illustrates the fallback mechanism. In real applications, avoid inline scripts if CSP forbids inline; move logic to a first-party file or use an appropriate nonce/hash. The local fallback must be an independently reviewed artifact with its own integrity and deployed with the release. Never fall back to a latest URL or an unverified secondary CDN.

## 9. CDN caching and distribution configuration

SRI protects the browser from using bytes that mismatch the hash, yet the CDN still needs proper cache configuration to avoid data leaks or serving wrong content.

### Cache keys

Cache keys can depend on hostname, path, query string, headers, or cookies. If a cache key configuration omits a factor that alters content, the CDN may serve one request's response to another request.

Risk examples:

- An API returns personal data, yet the CDN caches by URL while ignoring cookies/sessions.
- A multi-tenant endpoint shares a cache across tenants.
- Query parameters change content yet are excluded from the cache key.
- The Host header is not properly separated.

Mitigations:

- Do not cache personal/sensitive responses like public assets.
- Use Cache-Control: private, no-store for data that must not be shared via public caches when appropriate.
- Design cache keys around the exact factors determining the representation.
- Test CDN behavior with requests containing cookies, authorization, and queries.
- Run separate tests per tenant and per hostname.

### Immutable caching for versioned assets

For static assets with versioned or content-addressed URLs:

```http
Cache-Control: public, max-age=31536000, immutable
```

This fits well when content at the URL never changes. On a new release, create a new URL instead of overwriting the old file. If a file must change at the same URL, purge caches and update integrity metadata in sync; publishing a new URL/version is better.

### Protecting CDN administrative access

- Enable MFA on administrative accounts.
- Apply least-privilege roles/permissions for users who can purge or publish.
- Separate DNS, origin, and CDN permissions where possible.
- Scope API tokens by permission, expiration, and environment.
- Rotate tokens when staff leave the team or after an incident.
- Enable audit logging for DNS, cache rule, origin, and deployment changes.
- Block direct origin access if the architecture mandates traffic only via the CDN.
- Protect origin credentials and never embed secrets in the frontend.

### Cache purging and rollback

Cache purging does not replace a release process. Determine:

- Which URLs are affected.
- How long edge caches, regional caches, and browsers may retain content.
- Whether the new file has a different version/hash.
- Whether HTML already points to the new URL and integrity.
- Whether you can roll back to a previously reviewed artifact.

For immutable assets, publishing a new URL and updating HTML is generally safer than overwriting an old URL.

## 10. Supply chain governance for CDN dependencies

CDN dependencies should be managed like source code dependencies:

### Inventory

Record information for each resource:

| Field | Content to record |
| --- | --- |
| URL | Full URL and origin |
| Package | Library name and publisher |
| Version | Pinned version |
| Hash | SRI digest and algorithm |
| Owner | Responsible team |
| Purpose | Reason the resource is needed |
| Data access | Data/DOM/APIs the script can access |
| CSP | Directive permitting the source |
| Review date | Assessment date and upgrade schedule |
| Removal plan | How to remove the dependency during an incident |

### Update reviews

When upgrading versions:

1. Read release notes and security advisories.
2. Verify package name, publisher, and release source.
3. Review diffs or artifact provenance when possible.
4. Recompute the SRI hash from the verified artifact.
5. Run functional and security tests.
6. Update the URL, integrity, and dependency inventory in the same pull request.
7. Deploy to staging, verify Network/Console, and only then promote to production.

Never automatically update hashes whenever the CDN returns different content. Doing so could legitimize an unreviewed change.

### Minimizing third-party scripts

Every script added to a page extends a vendor's privileges. Therefore:

- Remove unused scripts.
- Restrict tag managers and marketing scripts with broad access.
- Never load script URLs controlled by users or query parameters.
- Avoid JSONP or dynamic script loading without clear justification and controls.
- Prefer self-hosting critical dependencies if the organization can operate them securely.
- Use sandboxed iframes for genuinely untrusted integrations instead of granting direct script access to the document.

## 11. SRI limits with dynamic loading and dependency trees

SRI on a script element verifies the content of the resource loaded by that element. It does not automatically verify every resource that code subsequently loads or generates:

- Scripts inserting additional script elements.
- Dynamic imports or module dependencies.
- Workers/service workers.
- Fetch API calls retrieving JavaScript or configuration.
- Code generated from strings.

For a dependency tree, manage each source and integrity mechanism according to how the browser loads that resource. Do not assume one hash on an entrypoint script covers the entire dependency graph.

### Module scripts

Example:

```html
<script
  type="module"
  src="/assets/app.8c7f1a2d.js"
  integrity="sha384-REVIEWED_MODULE_HASH"
  crossorigin="anonymous"></script>
```

Integrity here applies to the referenced module resource. Subsequently imported module dependencies need separate management depending on module loading capabilities and integrity mechanisms; do not treat the entry module's hash as covering every file in the graph.

### SRI does not protect inline code

SRI is not a hashing mechanism for inline scripts in HTML. To manage inline scripts, use CSP nonces or appropriate hash sources; better yet, minimize inline code and extract logic into manageable files.

## 12. Testing CDN security with Chrome DevTools

Conduct tests in staging or a lab page you control. Use a test resource with a fixed version and a hash computed from a reviewed file.

### Step 1 — Inspect the request

1. Open DevTools → Network.
2. Enable Disable cache while DevTools is open.
3. Reload the page.
4. Select the CDN script or stylesheet request.
5. Inspect Request URL, status, redirects, response headers, and initiator.
6. Confirm the response came from the expected hostname/version.

### Step 2 — Check CORS

For cross-origin resources with SRI:

1. Confirm the element has crossorigin="anonymous".
2. Check whether the response has an appropriate Access-Control-Allow-Origin.
3. If the CDN redirects, check CORS on the final response and required steps in the chain.
4. Observe the Console to distinguish CORS errors from integrity mismatches.

### Step 3 — Test integrity mismatch in the lab

In a test environment, change one character in the hash:

```html
<script
  src="https://cdn.example.net/libs/ui/4.2.1/ui.min.js"
  integrity="sha384-INTENTIONALLY_WRONG_HASH"
  crossorigin="anonymous"></script>
```

The browser must refuse to execute the resource and log an integrity error in the Console. Restore the valid hash after the experiment.

### Step 4 — Test file modification at an old URL

In a CDN sandbox:

1. Load the versioned asset and record its hash.
2. Modify the bytes at the test URL.
3. Purge cache so requests receive the new representation.
4. Reload the page still using the old integrity hash.
5. Confirm the browser blocks the resource due to mismatch.

Never perform overwrite tests on a production CDN.

### Step 5 — Check CSP

Temporarily remove the CDN hostname from script-src in staging. Confirm the browser blocks the script under CSP even when the integrity hash is right. Restore the policy after testing.

### Test matrix

| Test case | Condition | Expected outcome |
| --- | --- | --- |
| Valid version and hash | Fixed URL, valid hash, valid CORS | Resource is used |
| Wrong hash | Content mismatches integrity | Browser blocks resource |
| CDN lacks ACAO | Cross-origin SRI, invalid CORS | Browser blocks fetch/resource |
| Missing crossorigin | Cross-origin SRI lacks proper CORS mode | May be blocked; check Console and element configuration |
| CSP disallows host | Valid hash but script-src omits source | Browser blocks under CSP |
| latest URL changes content | Content changes while hash remains unchanged | SRI mismatch and blocked |
| Script compromised before hashing | Hash generated from malicious artifact | SRI still accepts; failure is in trust source/review |
| HTML origin compromised | Attacker alters both URL and integrity | SRI alone cannot protect |
| Script loads other dependencies | Valid entry script but unmanaged dependencies | Dependencies must be controlled individually |

## 13. Incident response when a CDN asset is suspected

When an anomalous CDN script/stylesheet or integrity mismatch is detected:

1. Identify the affected URL, version, hash, browser, timestamp, and user group.
2. Temporarily stop loading the resource if possible; remove the element or block the source via CSP per incident response procedures.
3. Compare the bytes currently served by the CDN against the reviewed artifact in the repository/build store.
4. Inspect audit logs for CDN accounts, DNS, cache rules, API tokens, and release pipelines.
5. Revoke/rotate exposed credentials; lock suspicious publish or purge permissions.
6. Purge relevant caches once a safe artifact is confirmed.
7. Republish a new URL/version and an integrity hash computed from the verified artifact.
8. Inspect the HTML origin, build pipeline, and other dependencies sharing the same trust source.
9. Monitor the browser Console, CSP reports, and telemetry to confirm the incident is resolved.

Do not simply update the hash to clear the error. An integrity mismatch may be the only signal showing the CDN is serving content different from the approved version.

### When should you self-host?

Prefer self-hosting or removing the dependency if:

- The provider lacks trustworthy security and incident notification processes.
- URLs cannot be version-pinned or content changes frequently.
- CORS required for SRI is unsupported.
- The script has overly broad privileges relative to its functional value.
- The organization needs tighter control over releases, retention, or availability.

Self-hosting is not automatically secure: your own origin server, pipeline, file write permissions, and caches still need protection.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using latest or mutable branch URLs | Content changes without review | Pin version or use content-addressed URLs |
| Not using SRI for critical CDN scripts | Byte modifications go undetected | Generate integrity hashes from reviewed artifacts |
| Pulling hash from a suspect CDN | Hash may validate the malicious file itself | Verify artifact from an independent source |
| Assuming SRI proves code is safe | Malicious code released with a matching hash still passes | Review publisher, release, and logic |
| Forgetting crossorigin with cross-origin SRI | CORS fetch may fail | Use crossorigin anonymous and configure ACAO |
| Thinking CORS sandboxes scripts | Script still runs in the page's context | Trust only reviewed scripts; use sandboxed iframes for untrusted content |
| Relying only on CSP host allowlists | Modified files on an allowed host may still be permitted | Combine SRI and CSP |
| Thinking entrypoint hash covers all dependencies | Dynamic imports/other resources may go unchecked | Inventory and manage each dependency |
| Auto-updating integrity on hash mismatch | May accept unreviewed code | Investigate, verify artifact, then update |
| Caching personal responses like public assets | Data leakage across users/tenants | Separate cache policies and configure proper cache keys |
| Granting CDN publish rights to too many people | Increases account compromise risk | MFA, least privilege, and audit logs |
| Falling back to unpinned URLs | Fallback may load unverified code | Use a reviewed local artifact with its own hash |

## 15. Reinforcement questions

**Question 1.** Why can a script from a CDN access the DOM of the page embedding it?

**Answer:** The script executes in the JavaScript realm of the embedding document. The origin of the file's URL does not create an isolated sandbox for the code.

**Question 2.** What problem does SRI solve?

**Answer:** The browser compares the hash of downloaded content against a declared digest. If bytes change, the browser blocks using the resource.

**Question 3.** Why does cross-origin SRI require CORS?

**Answer:** The browser must perform a CORS-enabled request to verify cross-origin resources. Elements need proper crossorigin configuration and the CDN must return valid Access-Control-Allow-Origin.

**Question 4.** Does SRI protect when an attacker modifies both the HTML and the integrity hash?

**Answer:** No. If the HTML origin is controlled, an attacker can change both URL and hash. Origin, pipeline, and publishing permissions must be protected.

**Question 5.** Does CSP allowing cdn.example.net replace SRI?

**Answer:** No. A CSP host allowlist controls allowed loading sources; it does not necessarily lock file bytes. SRI adds content verification.

**Question 6.** If an entry script has a valid SRI, are all of its dynamic imports verified automatically?

**Answer:** Do not assume so. SRI on an element verifies the resource loaded by that element; subsequent dependencies and resources must be managed via appropriate mechanisms.

**Question 7.** When an integrity mismatch occurs, should you recompute the hash from the CDN response and update the HTML immediately?

**Answer:** No. Verify the artifact from a trusted publishing source, investigate the change, and only update the hash after review.

## 16. Summary

CDNs distribute resources quickly and reliably, but embedding a script from a CDN grants that script execution privileges in the page's context. Pin versions, govern publishers and pipelines, use HTTPS, restrict sources with CSP, and use SRI so the browser verifies script/stylesheet bytes.

For cross-origin resources with SRI, configure CORS and crossorigin="anonymous" appropriately; remember that CORS does not sandbox scripts. SRI does not verify code logic, does not protect a compromised HTML origin, and does not automatically cover the entire dependency tree. Combine inventory, release reviews, cache policies, least-privilege CDN access, DevTools testing, and incident response to maintain resource integrity.

## References

1. [W3C — Subresource Integrity](https://www.w3.org/TR/SRI/): integrity metadata specification, hash algorithms, and resource verification.
2. [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): SRI syntax, CORS, and script/stylesheet examples.
3. [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS request and response headers.
4. [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): restricting script sources and execution.
5. [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html): managing third-party JavaScript risks.
6. [OWASP — Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html): controlling dependencies and release pipelines.
