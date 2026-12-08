# Dependency resource

A **dependency resource** is a resource that a web page needs to load from another component or provider to function, such as a JavaScript library, stylesheet, font, widget, or module distributed via a CDN. These resources extend functionality and let applications reuse code, but also introduce an additional trust boundary: the browser is receiving code or content from a source outside the application.

If a dependency is modified, replaced, or served with the wrong version, the web page can receive content different from what the development team inspected. With JavaScript, third-party code typically runs in the embedding page's origin and can access the DOM, displayed data, and APIs the page is permitted to use. Therefore, managing dependency resources is part of software supply chain security.

One way to protect external static resources is **Subresource Integrity (SRI)**. The application declares the expected hash in the integrity attribute; the browser computes a hash from the downloaded content and only uses the resource when the received bytes match the hash. For cross-origin resources, SRI requires an appropriate CORS request, usually by adding the crossorigin="anonymous" attribute.

This lesson belongs to the **Resource integrity** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). The content analyzes boundaries between the browser, origin, cookies, and web application; focusing on dependency sources, resource integrity, SRI, CORS, CSP, version management, and verifying real-world behavior.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify dependency resources in a web application and explain why each external source is part of the trust boundary.
2. Distinguish dependencies bundled with the application from dependencies loaded directly from a CDN.
3. Explain risks when a CDN, package, publishing account, or build pipeline is compromised.
4. Use SRI to verify bytes of external scripts or stylesheets.
5. Understand the roles of hashes, the integrity attribute, and crossorigin.
6. Distinguish SRI from TLS, CORS, CSP, and package manager lockfiles.
7. Manage versions, dependency updates, and controlled hash changes.
8. Recognize SRI's limits with dynamic scripts, inline content, and frequently changing dependencies.
9. Use a two-origin Node.js lab to observe valid-hash resources running, invalid-hash resources blocked, and CORS errors.

## 2. What is a dependency resource in the browser?

A web application can depend on many resources not contained in its main source code:

| Dependency type | Example | Role |
| --- | --- | --- |
| JavaScript library | Framework, charting, date picker, analytics | Adds functionality running in the page |
| Stylesheet | CSS framework, icon font stylesheet | Formats the UI |
| Font | Web fonts from external providers | Renders typography |
| Widget/iframe | Video, maps, chat, payment widget | Embeds an experience from another service |
| WebAssembly/module | Computation or codec module | Provides additional code execution capability |
| Runtime config/data | Configuration JSON file or manifest | Controls features and endpoints |

Not all resource types are protected by SRI in the same way. SRI is typically applied directly to external scripts and stylesheets via script or link elements with the integrity attribute. For widgets/iframes, evaluate the origin, CSP, sandbox, postMessage, and the embedded document's policies.

### 2.1. Bundled dependencies and CDN-loaded dependencies

**Bundled dependencies** are usually installed during the build process, after which a bundler produces JavaScript/CSS files distributed by the application or its own CDN.

~~~text
package registry
      |
      v
package manager + lockfile
      |
      v
build pipeline
      |
      v
app bundle / static assets
      |
      v
browser
~~~

**Dependencies loaded directly from a CDN** are requested by the browser at runtime:

~~~text
Application HTML
      |
      v
browser loads script/style from external CDN
      |
      v
browser checks policy and integrity
      |
      v
script runs or stylesheet is applied
~~~

The two models carry different risks. Bundling reduces runtime sources but places significant trust in the package registry, dependency tree, and build pipeline. Runtime CDNs allow rapid deployment and shared caching, yet the browser depends directly on the CDN provider's integrity, availability, and configuration.

### 2.2. What privileges does a JavaScript dependency have?

Example:

~~~html
<script src="https://cdn.example.net/library-4.2.1.min.js"></script>
~~~

An external script is downloaded and executed within the environment of the document embedding it. If the page is https://app.example.com, the script generally executes with that page's JavaScript privileges. It can:

- Read or modify the DOM that the page has access to.
- Read data rendered in the page.
- Call APIs using the permissions and credentials permitted to the browser in that context.
- Register event listeners, observe interactions, and alter the UI.
- Load additional scripts or send data to other endpoints.

Never assume a script from a CDN runs inside an isolated sandbox. If a third-party application needs isolation, consider an iframe with a separate origin and sandbox configuration; SRI does not create a sandbox.

## 3. Supply chain risks from dependency resources

A dependency can be compromised at multiple points before the browser receives the file:

~~~mermaid
flowchart TD
    A["Developer selects dependency"] --> B["Package/source repository"]
    B --> C["Maintainer account and publish rights"]
    C --> D["Package registry or CDN"]
    D --> E["Build/deploy pipeline"]
    E --> F["HTML and resource URL"]
    F --> G["Browser loads resource"]
    G --> H["Code executes in the page"]
    X["Attacker compromises account, package, or CDN"] --> C
    X --> D
    X --> E
~~~

Common scenarios:

- **CDN compromise:** a file at a familiar URL is replaced with different content.
- **Account takeover:** an attacker hijacks a maintainer account or CDN management account.
- **Dependency confusion/typosquatting:** a project accidentally installs a package with the same or a similar-looking name.
- **Malicious update:** a new package version contains malicious code or unwanted behavior.
- **Build pipeline compromise:** an artifact is altered after the dependency was checked.
- **Mutable URL:** a URL points to latest or an unpinned branch, causing content to change without HTML changing.
- **Transitive dependency:** a direct package pulls in numerous indirect packages that the development team does not review individually.

An HTTPS URL only protects transport to the server; it does not prove that the content on the server matches the version approved by the application. SRI helps verify content against a hash placed into trusted HTML.

## 4. Subresource Integrity (SRI)

**Subresource Integrity** lets an application declare the expected hash of an external resource. The browser downloads the resource, computes a digest using the declared algorithm, and compares it against the hash in the integrity attribute. If the content mismatches, the browser refuses to use the resource.

Example:

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

BASE64_DIGEST is a placeholder for illustration; in a real application it must be replaced with the digest computed from the exact verified file.

### 4.1. Hashes are computed from resource bytes

SRI checks the actual content received by the browser, not the filename, version string, or URL. A tiny change in the file can cause the hash to stop matching:

- Adding or removing a character.
- Changing whitespace or newlines.
- The CDN serving a different minified build.
- Rebuilding the file with a different dependency or compiler.
- The server returning an error page or different content instead of the expected resource.

Example computing SHA-384 with Node.js:

~~~js
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

const bytes = readFileSync('./library.min.js');
const digest = createHash('sha384').update(bytes).digest('base64');

console.log('sha384-' + digest);
~~~

The result has the form sha384-... and is placed into the integrity attribute. Compute the hash on the exact artifact to be deployed; do not compute it from another copy with the same filename.

### 4.2. Hash algorithms

SRI supports hash metadata using the SHA-256, SHA-384, and SHA-512 algorithms. Use a strong algorithm supported by browsers and follow build/CDN tooling guidance. SHA-384 is commonly seen in SRI examples.

Do not use MD5 or SHA-1 as integrity metadata. Hashes here verify byte integrity, not publisher identity signing.

### 4.3. SRI with stylesheets

SRI can also protect external stylesheets:

~~~html
<link
  rel="stylesheet"
  href="https://cdn.example.net/ui-3.1.0.min.css"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
~~~

If the returned CSS differs from the approved bytes, the browser does not apply the stylesheet. This helps prevent a CDN or delivery path from supplying an unexpected CSS version.

### 4.4. SRI does not evaluate whether code is safe

If the development team computes a hash from a package that already contains malicious code and puts that hash into HTML, the browser will still accept that malicious file. SRI only answers the question:

**"Do the received bytes match the bytes the application declared as expected?"**

It does not answer:

- Does the code do anything dangerous?
- Is the maintainer trustworthy?
- Does the package have known vulnerabilities?
- Was the build pipeline compromised before the hash was generated?
- Is the reviewed version appropriate for the privileges the script will have?

Therefore, SRI must go alongside dependency reviews, version pinning, publish/build controls, and CSP.

## 5. Why does cross-origin SRI require CORS?

When a resource is on the same origin, the browser can read its bytes to check integrity under same-origin rules. For cross-origin resources, the browser requires the response to be shared via CORS to perform the integrity check.

Example:

~~~html
<script
  src="https://cdn.example.net/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

The CDN must return appropriate CORS headers, for example:

~~~http
Access-Control-Allow-Origin: *
~~~

Or restrict to the application origin:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

crossorigin="anonymous" requests the cross-origin resource using CORS mode without sending typical cross-origin credentials. If the CDN does not return a matching Access-Control-Allow-Origin, the browser cannot use that resource under SRI and the request is blocked.

### 5.1. anonymous and use-credentials

| Value | Credential behavior | Typical CORS requirement |
| --- | --- | --- |
| crossorigin="anonymous" | Does not send cross-origin credentials | Access-Control-Allow-Origin: * or specific origin |
| crossorigin="use-credentials" | Allows sending credentials per credential mode | Origin must be specified and response needs Access-Control-Allow-Credentials: true |

For public JavaScript/CSS libraries from a CDN, anonymous should generally be used. Do not use use-credentials just to make a request succeed; only enable it when the dependency genuinely needs credentials and the risk has been evaluated.

### 5.2. CORS does not replace SRI

CORS permits the browser to share a cross-origin response with the calling page. It does not verify whether the content is the approved version.

SRI verifies bytes against a hash. For cross-origin resources, CORS lets the browser obtain a valid response to perform that check. The two mechanisms complement each other:

- CORS: is the browser permitted to use this cross-origin response in this context?
- SRI: do the response bytes match the expected hash?

Do not add Access-Control-Allow-Origin: * to the application server arbitrarily. This header must be configured on the server hosting the dependency and based on actual access requirements.

## 6. How do SRI, TLS, CSP, and package lockfiles differ?

| Mechanism | What does it protect? | What does it NOT protect? |
| --- | --- | --- |
| TLS/HTTPS | Encrypts and authenticates connection to the server | Does not prove the file is the reviewed dependency version |
| SRI | External resource bytes match the declared hash | Does not evaluate code safety or whether the hash came from a trusted source |
| CORS | Permits/blocks sharing cross-origin responses | Does not verify code integrity or safety |
| CSP | Restricts allowed resource sources and behavior types | Does not verify individual file bytes unless using appropriate hashes |
| Lockfile | Pins dependency tree/versions and install metadata per package manager | Does not automatically control all runtime URLs or guarantee a package is benign |
| Review/SBOM | Helps understand dependency provenance and components | Does not directly stop the browser from loading a replaced file |

### 6.1. SRI and CSP

CSP script-src controls which script sources may be loaded/executed. SRI verifies the content of a specific resource. Example:

~~~http
Content-Security-Policy: script-src 'self' https://cdn.example.net; object-src 'none'; base-uri 'self'
~~~

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

The CDN host is allowed by CSP, yet the file must still match SRI. If the file on the CDN is altered, SRI blocks it even though the URL remains on an allowed host.

With CSP using nonces/hashes and strict-dynamic, trust propagation mechanics must be understood separately. SRI can still verify an external resource, yet does not automatically apply to every script dynamically created by a loader. The loader must attach the proper integrity and crossOrigin to each script requiring verification.

### 6.2. SRI and lockfiles

Suppose a project uses a package manager:

~~~bash
npm ci
~~~

package-lock.json pins versions and integrity information of package tarballs per the lockfile. npm ci installs from the lockfile and fits reproducible CI installs.

A lockfile controls dependencies at install/build time. When a bundler builds app.bundle.js and pushes it to a CDN, the browser does not read package-lock to verify that file. If you want the browser to verify external bundles, use SRI in HTML or an equivalent integrity-checking delivery mechanism.

## 7. Pinning versions and managing dependency sources

### 7.1. Avoid mutable URLs

Avoid loading libraries through URLs whose content changes without a name change:

~~~html
<script src="https://cdn.example.net/library/latest.js"></script>
~~~

The latest.js URL can point to new content without HTML changing. An old SRI hash will block the new content, yet without SRI the application could receive an unintended version.

Prefer fixed versioned URLs:

~~~html
<script
  src="https://cdn.example.net/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

Fixed versions make change reviews clear, though version strings do not replace SRI. A provider can still accidentally or intentionally alter content at the same URL.

### 7.2. Dependency update workflow

A dependency update should include these steps:

1. Identify the version and official release source.
2. Read release notes, security advisories, and API changes.
3. Install or download the exact artifact in a controlled build environment.
4. Review code changes and transitive dependencies where appropriate.
5. Recompute the SRI hash from the final artifact.
6. Update the versioned URL and integrity together in one code-reviewed change.
7. Test functionality, CSP, CORS, and browser support.
8. Monitor integrity errors after deployment to detect CDNs/caches serving wrong bytes.

Do not update a hash just to make an SRI error disappear. First verify why the bytes changed and whether the new artifact is approved.

### 7.3. Managing indirect packages

A single direct package can pull in dozens of indirect packages. Therefore:

- Use lockfiles and reproducible installs in CI.
- Review lockfile changes in pull requests.
- Restrict publish permissions and tokens in pipelines.
- Scan for vulnerabilities and monitor dependency advisories.
- Generate SBOMs when product processes require component traceability.
- Remove unused packages and reduce unnecessary build script privileges.

npm audit or similar scanners are helpful signals; a clean result does not prove a package has no malicious code or undisclosed vulnerabilities.

## 8. Self-hosting or using a CDN?

Neither option suits every dependency. Compare based on control, operations, and threat model.

| Criterion | Self-host | External CDN |
| --- | --- | --- |
| Artifact control | App team controls deployed files | Depends on provider and CDN configuration |
| Availability | Depends on app infrastructure | Can benefit from broad distribution network |
| Caching | Must configure cache/CDN yourself | Provider may optimize caching |
| Update source | App release workflow | May receive updates from provider |
| Risks | App's own build/deploy/storage | Provider's CDN/account/publish chain |
| SRI | Useful when files load from another origin or artifact verification is needed | Especially useful for cross-origin scripts/styles |

Self-hosting does not eliminate supply-chain risks in packages and build pipelines. Using a CDN is not inherently insecure; it requires version pinning, SRI, CORS, and proper vendor governance.

## 9. Limitations of SRI

SRI is a useful control layer, but has specific boundaries:

- The integrity attribute applies to browser-supported external resources, most commonly scripts and stylesheets. Not every fetch request, image, or iframe can attach SRI in the same way.
- SRI does not check inline scripts in HTML. For inline scripts, use CSP hashes/nonces and proper content controls.
- SRI does not automatically protect child scripts dynamically loaded by a loader unless the loader attaches integrity to the child scripts.
- SRI does not isolate scripts. A file with a valid hash still receives all privileges the browser grants to scripts on the page.
- SRI does not protect the main HTML from being altered. If an attacker can edit HTML and replace the hash, the browser may accept an attacker-chosen artifact.
- SRI does not prove the publishing source is trustworthy. Hashes must come from a trusted review/build process.
- Resources that vary per request or are personalized are generally unsuitable for static hashes.
- If a CDN makes a valid content change before HTML updates the hash, the application will suffer resource load errors.

## 10. Integrating SRI in HTML and JavaScript

### 10.1. External scripts

~~~html
<script
  src="https://cdn.example.net/library-4.2.1.min.js"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

Include the versioned URL, hash, and CORS mode in the same reviewed change. Never copy a hash from a blog or example unrelated to the exact artifact being used.

### 10.2. External stylesheets

~~~html
<link
  rel="stylesheet"
  href="https://cdn.example.net/ui-3.1.0.min.css"
  integrity="sha384-BASE64_DIGEST"
  crossorigin="anonymous">
~~~

If a stylesheet is blocked due to a mismatch, the UI may lose styling while the page still runs. Monitor both the Console and Network to catch errors instead of only testing JavaScript.

### 10.3. Dynamically created scripts

If the application must load scripts dynamically, set integrity and crossOrigin before adding the element to the DOM:

~~~js
function loadPinnedScript(url, integrity) {
  const script = document.createElement('script');
  script.src = url;
  script.integrity = integrity;
  script.crossOrigin = 'anonymous';

  script.onload = () => {
    console.log('Pinned script loaded');
  };

  script.onerror = () => {
    console.error('Script failed CORS or integrity validation');
  };

  document.head.append(script);
}

loadPinnedScript(
  'https://cdn.example.net/charts-2.8.0.min.js',
  'sha384-BASE64_DIGEST'
);
~~~

Never accept URLs or hashes from user data. Use a fixed registry controlled by the application:

~~~js
const dependencies = Object.freeze({
  charts: {
    url: 'https://cdn.example.net/charts-2.8.0.min.js',
    integrity: 'sha384-BASE64_DIGEST',
  },
});
~~~

The loader should only accept known dependency names and look up the URL/hash from a reviewed registry.

### 10.4. Preload and resource hints

Resource hints like preload can help the browser fetch resources earlier. If preloading a cross-origin script with SRI, crossorigin and integrity settings must be compatible with the actual request to avoid duplicate downloads or mode mismatches. Check the Network panel and browser documentation when optimizing preloads; do not add hints merely to reduce load times.

## 11. Practice: testing SRI with Node.js and two origins

This lab uses **Node.js 18 or higher**, requiring no external packages. Two servers run on two ports:

- http://localhost:3000: application page.
- http://localhost:3001: simulated CDN.

Different ports create two distinct origins. The CDN returns three response types: a file with the valid hash, a file with modified bytes, and a file without CORS enabled. The application page attaches the same expected hash so the browser demonstrates SRI/CORS blocking invalid cases.

### 11.1. Create sri-dependency-lab.mjs

~~~js
import { createServer } from 'node:http';
import { createHash } from 'node:crypto';

const goodScript = Buffer.from(
  "document.querySelector('#good-status').textContent = 'Valid-hash script ran.';"
);

const changedScript = Buffer.from(
  "document.querySelector('#changed-status').textContent = 'Modified content must not run.';"
);

const digest = createHash('sha384').update(goodScript).digest('base64');
const integrity = 'sha384-' + digest;

function appPage() {
  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<title>SRI dependency lab</title></head><body>',
    '<h1>Subresource Integrity</h1>',
    '<p id="good-status">Valid-hash script has not run yet.</p>',
    '<p id="changed-status">Wrong-hash script has not run yet.</p>',
    '<p id="cors-status">No-CORS script has not run yet.</p>',
    '<script src="http://localhost:3001/good.js"',
    ' integrity="' + integrity + '" crossorigin="anonymous"></script>',
    '<script src="http://localhost:3001/changed.js"',
    ' integrity="' + integrity + '" crossorigin="anonymous"></script>',
    '<script src="http://localhost:3001/no-cors.js"',
    ' integrity="' + integrity + '" crossorigin="anonymous"></script>',
    '<p>Hash was generated from the exact bytes of good.js on the lab server.</p>',
    '</body></html>',
  ].join('\n');
}

createServer((req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(appPage());
}).listen(3000, () => {
  console.log('App: http://localhost:3000');
});

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3001').pathname;
  let bytes;
  let enableCors = true;

  if (path === '/good.js') {
    bytes = goodScript;
  } else if (path === '/changed.js') {
    bytes = changedScript;
  } else if (path === '/no-cors.js') {
    bytes = goodScript;
    enableCors = false;
  } else {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const headers = {
    'Content-Type': 'text/javascript; charset=utf-8',
    'Cache-Control': 'no-store',
  };

  if (enableCors) {
    headers['Access-Control-Allow-Origin'] = 'http://localhost:3000';
  }

  res.writeHead(200, headers);
  res.end(bytes);
}).listen(3001, () => {
  console.log('CDN mock: http://localhost:3001');
  console.log('Expected integrity:', integrity);
});
~~~

### 11.2. Run the lab

~~~bash
node sri-dependency-lab.mjs
~~~

Open http://localhost:3000 in the browser.

### 11.3. Expected results

| Resource | CORS | Hash | Result |
| --- | --- | --- | --- |
| /good.js | Permits app origin | Matches | Script runs and updates status line |
| /changed.js | Permits app origin | Mismatches | Browser rejects script due to integrity mismatch |
| /no-cors.js | Missing ACAO | Content has matching hash | Browser rejects because CORS check fails |

Open DevTools → Console and Network:

1. Request /good.js returns 200, has valid ACAO, and the script runs.
2. Request /changed.js has valid CORS but the browser reports integrity mismatch; code does not run.
3. Request /no-cors.js may return 200 in Network yet is blocked by the browser due to CORS; the server returning bytes does not mean the page is allowed to use the resource.

### 11.4. Test content modification

Modify one character in goodScript while keeping the previously generated hash or using an old hash. The browser will reject the file because the bytes no longer match.

In the current lab, the hash is recomputed when the server starts. Therefore, to simulate the CDN being modified after HTML pinned a hash, keep the fixed integrity value printed on the first run, change the bytes of goodScript, and restart. HTML will still carry the old hash while the CDN returns new content.

Do not use dangerous payloads in tests; the lab only modifies text in the DOM.

### 11.5. Lab limitations

- The lab uses HTTP localhost to simplify CORS/SRI; production requires HTTPS for both application and CDN.
- Two different ports create cross-origin requests; CORS is intentionally enabled for the two endpoints.
- The lab does not simulate a real package registry, build pipeline, or production CDN.
- Browsers may display different error messages; inspect both Console and Network.

## 12. Monitoring errors and handling SRI failures

When the browser blocks a dependency:

1. Check the resource URL and version.
2. Verify whether the bytes returned by the CDN match the reviewed artifact.
3. Check the redirect chain and CDN edge caches.
4. Check which file the hash was computed from—after minification/bundling or before.
5. For cross-origin, check crossorigin and Access-Control-Allow-Origin.
6. Verify the response is not an HTML error page or fallback content.
7. Only update the hash after confirming the new artifact is valid and reviewed.

Do not disable SRI or remove the integrity attribute just to recover a page quickly. If a critical dependency is blocked, roll back to a known-good artifact version and hash.

## 13. Dependency resource management checklist

1. **Inventory dependencies:** list scripts, stylesheets, widgets, and external resources.
2. **Assign owners:** know which team is responsible for updating and handling incidents for each dependency.
3. **Pin versions:** use fixed URLs or package versions, avoiding latest and mutable URLs.
4. **Verify sources:** obtain artifacts only from official registries/CDNs and controlled pipelines.
5. **Enable SRI:** add hashes for static external scripts/styles when supported by browsers.
6. **Configure CORS:** for cross-origin SRI, use crossorigin and appropriate CORS responses.
7. **Use CSP:** restrict host/script sources; do not treat host allowlists as integrity verification.
8. **Review hashes:** update version and integrity together in the same reviewed change.
9. **Lock the dependency tree:** commit lockfiles and use reproducible install modes in CI.
10. **Monitor transitive dependencies:** track indirect packages, advisories, and publish permissions.
11. **Protect pipelines:** restrict tokens, deploy permissions, secrets, and CDN write access.
12. **Prepare rollbacks:** retain approved artifacts/hashes to recover if a CDN or release has issues.
13. **Monitor runtime:** track SRI, CORS, CSP, and resource loading errors in real browsers.
14. **Evaluate privileges:** grant third-party scripts only strictly needed integrations; consider separate-origin iframes when isolation is required.

## 14. Pitfalls to avoid

| Pitfall | Accurate understanding |
| --- | --- |
| "HTTPS CDN means the file is definitely right." | TLS protects the connection; SRI checks whether bytes match the approved hash. |
| "CORS allows the script, so the script is safe." | CORS only controls response sharing; it does not verify content or behavior. |
| "A valid hash proves the package is not malicious." | A hash only proves content matches the declared value; the hash source must still be trusted. |
| "SRI sandboxes the script." | The script still runs with the privileges of the page embedding it. |
| "A lockfile protects all runtime URLs." | Lockfiles manage dependencies at install/build time; browser CDN resources need separate controls. |
| "A fixed version URL is enough." | Content at the same URL can still be replaced; SRI verifies bytes. |
| "SRI automatically protects child scripts loaded by a loader." | The loader must attach integrity and CORS mode to each child script requiring verification. |
| "Just change the hash when the browser reports an error." | Verify the artifact, source, and release process before updating the hash. |
| "SRI applies to every resource type." | SRI is common for external scripts and stylesheets; not every fetch/image/iframe supports it the same way. |
| "Self-hosting eliminates supply-chain risk." | Packages, registries, build, and deploy pipelines can still be compromised. |

## 15. Self-assessment questions

**Question 1.** What is a dependency resource?

**Suggested answer:** An external resource or component an application relies on to operate, such as JavaScript, CSS, fonts, or widgets.

**Question 2.** Why is JavaScript loaded from a CDN part of the trust boundary?

**Suggested answer:** The script typically runs in the embedding page's environment and can access the DOM/APIs the page is allowed to use.

**Question 3.** What does SRI verify?

**Suggested answer:** The browser computes a hash from downloaded resource bytes and compares it with the hash in the integrity attribute; on mismatch, it refuses use.

**Question 4.** Why does cross-origin SRI require CORS?

**Suggested answer:** The browser needs the cross-origin response shared via CORS to run the integrity check; typically crossorigin=anonymous and proper ACAO are used.

**Question 5.** How do CORS and SRI differ?

**Suggested answer:** CORS decides whether a cross-origin response can be shared with the page; SRI checks whether bytes match the expected hash.

**Question 6.** Why doesn't a lockfile replace SRI for scripts loaded directly from a CDN?

**Suggested answer:** Lockfiles pin dependencies at install/build time; browsers do not read lockfiles to verify external files at runtime.

**Question 7.** Should you update the hash immediately upon an SRI mismatch?

**Suggested answer:** No. First inspect the CDN, redirects, cache, and new artifact; only update the hash after content is reviewed and approved.

## References

- W3C — [Subresource Integrity](https://www.w3.org/TR/SRI/).
- MDN — [Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity).
- MDN — [HTML script element: integrity and crossorigin](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/script).
- MDN — [HTML link element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/link).
- OWASP — [Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html).
- OWASP — [Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html).
