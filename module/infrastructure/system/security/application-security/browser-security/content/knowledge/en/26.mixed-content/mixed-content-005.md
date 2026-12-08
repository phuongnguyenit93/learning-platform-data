# HTTP script: why browsers block insecure scripts on HTTPS pages

An HTTPS page is protected by TLS when the browser exchanges data with the server. If that page loads JavaScript from an HTTP URL, the script content can be modified in transit by an intermediary. When the script executes, it runs in the context of the embedding page and can read data, send requests, or modify the UI with the privileges of that page.

This is a form of mixed content. Modern browsers treat scripts loaded over HTTP as active content capable of altering page behavior, so they block this request when the parent page is loaded over HTTPS. Configuring CORS, SRI, or the `crossorigin` attribute does not turn an HTTP URL into a secure connection.

This lesson focuses on HTTP scripts referenced from HTTPS pages, common script loading paths, how browsers handle redirects, and how to fix the issue in real-world applications.

## Learning objectives

After this lesson, you will be able to:

- Explain mixed content and why HTTP scripts are blocked on HTTPS pages.
- Distinguish blockable mixed content from upgradable mixed content.
- Identify HTTP scripts in HTML, JavaScript, modules, workers, and third-party libraries.
- Understand how redirects can turn an initially HTTPS URL into an insecure HTTP request.
- Distinguish the roles of HTTPS, CSP, CORS, SRI, and HSTS.
- Use `upgrade-insecure-requests` during migration.
- Fix script loading sources and verify results using DevTools.
- Design a verification process to prevent HTTP URLs from returning in builds.

## 1. What is mixed content?

Mixed content occurs when a document is loaded over a secure connection, typically HTTPS, yet requests a resource over an insecure connection such as HTTP.

For example, a user opens:

~~~text
https://shop.example.test
~~~

Yet the page contains:

~~~html
<script src="http://cdn.example.test/app.js"></script>
~~~

The main document is protected by TLS, while the JavaScript is requested over HTTP. An attacker capable of intercepting network traffic can alter the contents of `app.js` before the browser receives it. If the modified script executes, it can run with the privileges of the `shop.example.test` page.

### 1.1 Why are scripts high risk?

Scripts are not merely display data. JavaScript loaded into a page can:

- Read or modify any DOM accessible to scripts.
- Read data in the application's JavaScript memory.
- Send requests to the server and perform actions permitted for the current user.
- Alter forms, buttons, or displayed content.
- Read data not protected from JavaScript, even when that data originates from a legitimate API.
- Attach listeners to observe user interactions.

A directly embedded third-party script typically runs in the embedding page's environment. The Same-Origin Policy does not isolate script code simply because the JavaScript file was loaded from a different hostname. Therefore, both the script's loading source and the trustworthiness of the provider matter.

### 1.2 HTTP and HTTPS differ at the transport layer

HTTP sends requests and responses without encryption, without authenticating the server via TLS, and without ensuring data integrity in transit.

HTTPS uses TLS to protect the connection between the browser and the server. The browser verifies the certificate against a trust chain and hostname, then encrypts transmitted data.

TLS does not prove that a vendor's JavaScript code is benign from a business logic standpoint. It protects the transport channel and authenticates the endpoint by certificate; the application must still decide whether to trust the script provider.

## 2. Why are HTTP scripts blocked?

Browsers classify certain resources loaded from an HTTPS page by their potential security impact.

Scripts are executable content capable of changing page behavior. Consequently, requesting a script over HTTP is treated as blockable mixed content.

Example:

~~~html
<!-- Parent page is loaded over HTTPS -->
<script src="http://static.example.test/app.js"></script>
~~~

The browser blocks this request before the HTTP JavaScript is executed. Users typically see a Mixed Content error in the Console and the request marked as blocked in Network.

The fact that the main page still renders does not mean all resources loaded successfully. CSS, images, or static content may display while a critical script is blocked, leaving the application missing functionality or failing to initialize.

### 2.1 Blockable and upgradable mixed content

Mixed resources are broadly divided into two general groups:

| Group | Behavior | Common examples |
|---|---|---|
| Blockable mixed content | Browser blocks the insecure request | Scripts, stylesheets, iframes, fetch/XHR, workers, and many executable content types |
| Upgradable mixed content | Browser may auto-upgrade HTTP URLs to HTTPS before loading | Certain image, audio, and video resources |

Exact lists and implementation details may change by standard and browser. The key point for this lesson is that scripts belong to the blockable group. Browsers should not automatically allow an HTTP script to run merely because the resource looks harmless.

### 2.2 Not every page with an HTTP URL is mixed content

Consider the loading context:

- HTTP page loads HTTP script: not mixed content because the parent document was not loaded over HTTPS either. The page is still insecure.
- HTTPS page loads HTTP script: mixed content, and the script is blocked.
- HTTPS page loads HTTPS script: not mixed content; still verify the script source and CSP.
- HTTPS page loads resources from `http://localhost` or loopback: certain loopback addresses are treated by browsers as potentially trustworthy for secure-context purposes. This is an exception for local development, not a reason to use HTTP for deployed servers.

Do not pick an arbitrary internal IP address and assume it receives the localhost exception. Test on the exact hostnames and browsers your application supports.

## 3. How HTTP scripts enter a page

An HTTP URL does not necessarily appear directly in an HTML file. It can come from configuration, JavaScript code, packages, or third-party scripts.

### 3.1 Script tags in HTML

This is the easiest case to spot:

~~~html
<script src="http://cdn.example.test/library.js"></script>
~~~

When the page is served over HTTPS, the browser blocks this script.

Fix the URL to HTTPS after verifying the server supports TLS:

~~~html
<script src="https://cdn.example.test/library.js"></script>
~~~

Do not just swap the URL string to make the error disappear. Check the hostname, certificate, redirects, and actual resource content.

### 3.2 Scripts created via JavaScript

An application may create a script element after the user opens a feature:

~~~js
const script = document.createElement("script");
script.src = "http://cdn.example.test/chart.js";
document.head.append(script);
~~~

This loading path is still subject to mixed content rules. Creating the element via JavaScript does not bypass browser checks.

Also search for places where `src` is assigned dynamically:

~~~js
script.src = config.libraryUrl;
script.setAttribute("src", config.libraryUrl);
~~~

If `config.libraryUrl` comes from an API, CMS, remote config, or environment variable, inspect that data source rather than only searching for `http://` strings in HTML.

### 3.3 JavaScript modules and dynamic imports

Module scripts can be declared in HTML:

~~~html
<script type="module" src="http://cdn.example.test/main.js"></script>
~~~

Or loaded dynamically:

~~~js
const module = await import("http://cdn.example.test/feature.js");
~~~

Module requests must still comply with mixed content policy. Module scripts also have dedicated CORS rules when loaded cross-origin; CORS does not make an HTTP request secure.

Migrate modules to HTTPS and configure CORS on the server if cross-origin modules need to be permitted under CORS mode.

### 3.4 Workers and importScripts

Workers run in a separate JavaScript environment, yet the script initializing the worker must still be loaded securely and adhere to the Worker API's origin constraints.

Improper example:

~~~js
const worker = new Worker("http://app.example.test/workers/search.js");
~~~

An HTTPS page cannot use this HTTP URL to initialize a worker securely. Serve the worker over same-origin HTTPS as required by the API:

~~~js
const worker = new Worker("/workers/search.js");
~~~

In classic workers, `importScripts()` can also load additional scripts. Dependent URLs inside workers must be audited so they do not issue insecure requests or exceed application policy.

Service Workers require a secure context. On deployed websites, register Service Workers over HTTPS; the localhost exception is only for local development under browser secure-context rules.

### 3.5 Third-party scripts, tag managers, and widgets

A third-party script can inject additional scripts. Example:

~~~js
const loader = document.createElement("script");
loader.src = "http://legacy-vendor.example.test/widget.js";
document.head.append(loader);
~~~

If the initial script is loaded over HTTPS but subsequently constructs an HTTP URL, the second request is still mixed content and gets blocked.

Sources to audit:

- Tag managers and analytics.
- Payment or login SDKs.
- Chat and customer support widgets.
- Charting, editor, and document-viewer libraries.
- Advertising or measurement scripts.
- Remote configuration and CMS systems storing script URLs.

A script loaded over HTTPS can still be the source introducing HTTP URLs into the page. Inspect the entire loading chain, not just the first script tag.

## 4. HTTPS-to-HTTP redirects can still be blocked

A subtle bug occurs when a URL in code has the HTTPS scheme, yet the server redirects to HTTP.

~~~text
HTTPS page
    |
    | GET https://cdn.example.test/app.js
    v
CDN server
    |
    | 302 Location: http://legacy.example.test/app.js
    v
HTTP target
    |
    X Browser blocks mixed content
~~~

Starting with an HTTPS URL does not guarantee the final response stays on HTTPS. The browser inspects the request and subsequent navigation steps; if the final script resource is fetched over HTTP, the insecure request will be blocked.

Inspect in Network:

- Initial Request URL.
- Status codes `301`, `302`, `307`, or `308`.
- `Location` header.
- Final URL.
- Which server issued the redirect.
- Whether the redirect points to an unexpected hostname or scheme.

Fix the redirect on the origin server so the final destination is HTTPS. If the vendor only supports HTTP, replace or remove that integration.

Do not rely on the browser following redirects to turn an HTTP endpoint into a secure one.

## 5. Mixed content and other security mechanisms

Web security mechanisms answer different questions. None can be used to bypass loading scripts over HTTP.

| Mechanism | Question addressed | Does it make an HTTP script secure? |
|---|---|---|
| HTTPS/TLS | Is the connection to the server encrypted and authenticated? | Not indirectly; the resource must actually be loaded over valid HTTPS |
| Mixed Content blocking | Is an HTTPS page requesting an insecure resource? | Blocks the HTTP script request |
| CORS | Which origins are allowed to read a cross-origin response in CORS mode? | No |
| SRI | Does the downloaded content match the expected hash? | No |
| CSP `script-src` | Which script sources are permitted to load or execute? | No |
| HSTS | Should the browser automatically upgrade HTTP requests for a known hostname to HTTPS? | Can help upgrade URLs for HSTS-enabled hosts, but does not replace fixing URLs |
| Trusted Types | What data is allowed to enter certain DOM sinks? | No |

### 5.1 CORS does not bypass mixed content

CORS controls response access across origins. For example, cross-origin module scripts require the server to return appropriate CORS headers.

However, CORS does not upgrade HTTP to HTTPS. If an HTTPS page requests a script over HTTP, the browser can block the request at the mixed content layer before CORS becomes a deciding factor.

Adding `Access-Control-Allow-Origin: *` on an HTTP server is not a fix for mixed content.

### 5.2 SRI does not replace HTTPS

Subresource Integrity (SRI) lets the browser verify that downloaded content matches an expected hash:

~~~html
<script
  src="https://cdn.example.test/library-4.2.0.min.js"
  integrity="sha384-BASE64_HASH_GENERATED_FROM_FILE"
  crossorigin="anonymous"></script>
~~~

SRI can detect content altered relative to the pinned hash. However:

- SRI does not turn an HTTP request into HTTPS.
- SRI does not replace script source control.
- Hashes must be generated and updated from trusted artifacts.
- Dynamic or changing-version scripts require an appropriate hash management process.

First establish a valid HTTPS transport. Then apply SRI where appropriate to verify content integrity.

### 5.3 CSP script-src does not allow bypassing mixed content

CSP `script-src` restricts the script sources a page is allowed to load:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.test
~~~

This directive helps limit script origins. However, if the page still contains an HTTP URL, the browser can block that request due to mixed content even if another CSP configuration inadvertently permits that source.

Do not add the HTTP scheme to an allowlist just to make an application run. Use HTTPS and a minimal source list.

## 6. Upgrading URLs with CSP upgrade-insecure-requests

While migrating legacy applications, many HTTP URLs may still remain in HTML, CSS, JavaScript, or CMS data. CSP provides the `upgrade-insecure-requests` directive to instruct the browser to upgrade insecure URLs to HTTPS before loading.

Example:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

Pages can combine this directive with other policies:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.test; upgrade-insecure-requests
~~~

When the browser processes an eligible HTTP resource URL, it will attempt to load it over HTTPS. Example:

~~~text
http://cdn.example.test/app.js
          |
          | upgrade-insecure-requests
          v
https://cdn.example.test/app.js
~~~

### 6.1 Conditions for a successful upgrade

The directive only helps if the HTTPS endpoint actually works:

- The hostname has a valid TLS certificate.
- The server serves the right resource over HTTPS.
- Paths and virtual host configurations match.
- Subsequent redirects do not revert to HTTP.
- CSP `script-src` allows the HTTPS source after upgrading.
- The server does not depend on cookies or configurations that only work over HTTP.

If the server does not support HTTPS or has an invalid certificate, the upgraded request fails. The directive cannot create TLS for a server that lacks TLS.

### 6.2 The directive does not replace fixing source code

`upgrade-insecure-requests` is a transitional support layer that reduces legacy URL breakage. Update source URLs in:

- HTML templates.
- JavaScript and modules.
- Build configurations.
- Remote configuration.
- CMS and databases.
- Tag managers and vendor dashboards.
- Redirects on CDNs or reverse proxies.

Once source URLs are fixed, the application is easier to reason about and less dependent on browser upgrade behavior.

### 6.3 Report-Only does not perform upgrades

Do not use `Content-Security-Policy-Report-Only` expecting HTTP URLs to be upgraded to HTTPS. Report-Only mode reports CSP violations against a trial policy; it does not enforce `upgrade-insecure-requests` behavior.

If you want actual upgrading, the directive must be in the enforcing CSP header. Before enabling it, verify that the HTTPS endpoints for the URLs to be upgraded are ready.

## 7. HSTS can assist, but does not replace fixing URLs

HTTP Strict Transport Security (HSTS) lets a server instruct the browser to always use HTTPS for a declared hostname:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

If a hostname has an active HSTS policy, the browser can upgrade HTTP requests to that hostname to HTTPS before sending them over the network.

HSTS is helpful when:

- The hostname already fully supports HTTPS.
- The application needs to prevent HTTP access to deployed hostnames.
- A reliable TLS certificate deployment and renewal pipeline is in place.

HSTS does not solve all mixed content:

- It does not help third-party hostnames without HSTS.
- It does not fix URLs in source code or configuration.
- It does not guarantee vendor redirects will not revert to HTTP.
- It does not replace CSP `upgrade-insecure-requests`.
- `includeSubDomains` can affect all subdomains, so enable it only when every subdomain is HTTPS-ready.

HSTS is typically set from HTTPS responses. For new websites, deploy HTTPS and verify all subdomains before considering `includeSubDomains` or preload.

## 8. How to fix HTTP script errors

### 8.1 Verify the HTTPS endpoint

Before changing URLs, test opening the HTTPS endpoint directly in a browser or inspect the response with an HTTP tool:

~~~bash
curl -I https://cdn.example.test/app.js
~~~

Check:

- Whether the TLS handshake and certificate are valid.
- Whether the response returns the expected resource.
- Whether there are redirects.
- Whether `Content-Type` is appropriate for JavaScript.
- Whether the server returns an error due to host or path configuration.

Do not use certificate-skipping flags like `-k` to conclude an HTTPS endpoint is ready. An unverified certificate is a bug that must be fixed.

### 8.2 Replace URLs in HTML and source code

Replace:

~~~html
<script src="http://cdn.example.test/app.js"></script>
~~~

With:

~~~html
<script src="https://cdn.example.test/app.js"></script>
~~~

For dynamically created scripts:

~~~js
const script = document.createElement("script");
script.src = "https://cdn.example.test/app.js";
script.async = true;
document.head.append(script);
~~~

If URLs are read from configuration, fix the underlying configuration and verify cached or published data.

### 8.3 Prefer same-origin URLs when possible

If the application already bundles the library in its own artifacts, serve it from the same origin:

~~~html
<script src="/assets/app.8f2a.js"></script>
~~~

Relative paths on the page's origin use HTTPS when the page is loaded over HTTPS. This approach reduces dependence on external hostnames, though you still need to control the build pipeline, distribution, and artifact integrity.

### 8.4 Handling providers that only support HTTP

If a provider lacks a valid HTTPS endpoint:

1. Contact the provider to confirm TLS support and the official endpoint.
2. Find an alternative SDK or provider that supports HTTPS.
3. If appropriate, package an audited version of the library and distribute it through your organization's HTTPS pipeline.
4. If the script does not need to run in the main page context, consider integrating it via an iframe on a separate origin with `sandbox` and a validated message protocol.
5. If no safe option exists, remove that feature or integration.

Do not use an arbitrary public HTTP proxy to "wrap" an insecure script. A proxy must be controlled, verify sources, manage versions, and serve over HTTPS; if a proxy merely forwards arbitrary content, supply-chain risk remains.

## 9. Auditing script sources in an application

A mixed content error can originate across multiple application layers. Trace along the data flow:

~~~text
HTML / config / API / CMS
          |
          v
   Script loader or module
          |
          v
   Construct script / worker URL
          |
          v
      HTTP or HTTPS?
          |
          v
   Redirects and final response
          |
          v
    Mixed content check
          |
      +---+---+
      |       |
    HTTPS    HTTP
      |       |
   CSP/CORS   Blocked
   and load
~~~

Locations to search in code:

~~~js
script.src = value;
script.setAttribute("src", value);
new Worker(value);
import(value);
importScripts(value);
~~~

These are investigation points. Each API has its own origin, CORS, and resource-loading rules; do not conclude that all APIs behave as the same kind of sink.

Search for legacy URL strings in source and build artifacts. For example, with ripgrep:

~~~bash
rg -n --hidden "http://" src public config
~~~

Then categorize the results:

- Resource URLs actually loaded by the page.
- URLs in documentation or non-executing examples.
- URLs used only for internal backends.
- Redirect URLs or remote config.
- Test URLs that only appear in development environments.

Do not automatically replace every `http://` string. Documentation URLs, test callbacks, or non-resource data may exist. Evaluate each case before editing.

## 10. Testing with DevTools

### 10.1 Console

Open the HTTPS page, launch DevTools, and inspect the Console. When the browser blocks mixed content, the message typically states:

- The parent page's HTTPS origin.
- The requested HTTP URL.
- The blocked resource type, e.g., script.
- The reason the browser did not load the insecure content.

Read the exact URL to trace back to the script tag, module loader, or library generating the request.

### 10.2 Network

In Network:

1. Enable Preserve log to retain requests across redirects.
2. Reload the page.
3. Filter by JS or search for the script's hostname.
4. Inspect blocked requests or error statuses.
5. Open Initiator to find the code creating the request.
6. Inspect the redirect chain and final URL.
7. Verify the HTTPS script loads successfully after fixing.

If the initial URL is HTTPS but the final destination is HTTP, trace each `Location` response.

### 10.3 Security panel

If DevTools has a Security panel, check the connection status of the page and related resources. The panel can help uncover certificate, TLS, or mixed-content issues.

Displayed details vary by browser and version. Console and Network remain the places to inspect specific requests.

### 10.4 Confirm the script actually loaded

After fixing, do not rely solely on the Console error disappearing. Verify:

- The script request uses HTTPS.
- The TLS certificate is valid.
- The response has the right content.
- The script does not redirect to HTTP.
- CSP permits the script.
- The application initializes the corresponding functionality successfully.

## 11. Example CSP configuration for an HTTPS page

A baseline configuration might restrict scripts to same-origin and an approved CDN while upgrading legacy HTTP URLs:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.test; upgrade-insecure-requests; object-src 'none'; base-uri 'self'
~~~

Explanation:

- `default-src 'self'`: by default, only allow same-origin resources unless a specific directive overrides it.
- `script-src 'self' https://cdn.example.test`: restrict script sources.
- `upgrade-insecure-requests`: instruct upgrading insecure URLs to HTTPS.
- `object-src 'none'`: block object-style plugin content.
- `base-uri 'self'`: restrict the base URL that a `base` tag can set.

This is only an illustrative example. A real CSP must reflect inline scripts, nonces/hashes, workers, APIs, and resources your application uses. Do not copy the header verbatim without testing.

The `block-all-mixed-content` directive is obsolete in modern browsers because blockable mixed content is already blocked. Do not add this directive as a primary protection mechanism.

## 12. Special scenarios

### 12.1 Protocol-relative URLs

URLs starting with two slashes:

~~~html
<script src="//cdn.example.test/app.js"></script>
~~~

These URLs inherit the current page's scheme. On an HTTPS page, they typically resolve to HTTPS; on an HTTP page, they resolve to HTTP.

This syntax does not guarantee that the server supports HTTPS. If the endpoint does not serve HTTPS, the request can fail. In new applications, prefer explicit HTTPS URLs or same-origin URLs for easier review.

### 12.2 URLs generated from APIs or CMS

If the server returns:

~~~json
{
  "scriptUrl": "http://cdn.example.test/widget.js"
}
~~~

fixing only the frontend may not suffice. You must fix the underlying configuration data, run data migrations, and update admin interfaces that could produce that URL.

On the frontend, accept only approved schemes and origins. Do not use URLs from an API to load arbitrary scripts.

### 12.3 CDN redirects

CDNs can return redirects based on region, version, or cache settings. Check responses in the production environment because local or staging environments may take different routes.

If a CDN has multiple hostnames, identify which hostname serves the final resource and include the exact HTTPS hostname in CSP.

### 12.4 localhost during development

Browsers treat `localhost` and loopback addresses as potentially trustworthy under certain secure-context rules. Consequently, some HTTP requests to loopback may not be classified the same way as HTTP requests to external servers.

This helps local development tooling run, but should not guide production design. Test staging and production with real hostnames, real TLS, and real redirect configurations.

### 12.5 Insecure WebSockets

An HTTPS page using `ws://` to open a WebSocket connection can encounter mixed-content blocking. Use `wss://` to protect the connection. While this is a real-time connection request rather than a script file, the same principle applies: a secure page should not downgrade its transport channel to HTTP.

## 13. Common implementation mistakes

### 13.1 Only fixing script tags in HTML

Script loaders or tag managers can keep generating HTTP URLs. Audit the initiator and the entire loading chain.

### 13.2 Thinking CORS solves mixed content

CORS does not upgrade schemes and does not bypass mixed-content blocking. An HTTPS endpoint is required.

### 13.3 Thinking SRI allows loading HTTP scripts

SRI checks the content hash; it does not make HTTP transport secure. The browser still blocks mixed content.

### 13.4 Using upgrade-insecure-requests without checking endpoints

If the host lacks valid HTTPS, the upgraded request fails. Verify TLS and responses before enabling the directive.

### 13.5 Ignoring redirects

A source URL may be HTTPS, yet a final redirect to HTTP can still be blocked. Enable Preserve log and inspect the full redirect chain.

### 13.6 Testing only locally

Localhost has certain secure-context exceptions, and CDN/redirect configs differ from production. Test in an HTTPS environment with real hostnames.

### 13.7 Adding HTTP to the CSP allowlist

Permitting HTTP sources in `script-src` does not make them safe. Use HTTPS and a minimal origin allowlist.

### 13.8 Believing scripts from a cross-origin CDN are isolated by SOP

Directly embedded scripts typically run with the privileges of the embedding page. Treat script providers as part of the page's trusted computing base.

## 14. Hands-on exercises

Perform these on two lab servers you control. Do not use malicious scripts or external endpoints.

### Exercise 1: Observe an HTTP script being blocked

Create an HTTPS page and place an HTTP script URL in the HTML. Open Console and Network. Record the mixed content message and identify the blocked request.

### Exercise 2: Fix the URL to HTTPS

Configure the same script on an HTTPS endpoint with a valid certificate. Update the URL and reload the page. Confirm the request succeeds, does not redirect to HTTP, and the script executes.

### Exercise 3: Test redirects

Have a lab HTTPS endpoint return a redirect to a lab HTTP endpoint. Embed the initial HTTPS URL in the page. Enable Preserve log and observe the final request getting blocked. Fix the redirect so the final destination uses HTTPS.

### Exercise 4: Test upgrade-insecure-requests

Set an enforcing CSP:

~~~http
Content-Security-Policy: upgrade-insecure-requests; script-src 'self' https://cdn.example.test
~~~

Leave an HTTP script URL pointing to a lab host that already has HTTPS. Confirm the browser tries the HTTPS URL. Then test a host without HTTPS and record the connection failure.

### Exercise 5: Distinguish CORS and mixed content

Use a cross-origin module script on an HTTP endpoint. Try adding `Access-Control-Allow-Origin` to the response. Observe that the request is still blocked by mixed content. Then switch the endpoint to HTTPS with proper CORS configured to compare.

### Exercise 6: Audit a script loader

Create a loader that reads a URL from JSON config. Intentionally set an HTTP URL, locate where the request originates using Initiator, and fix the config/validator to accept only HTTPS and approved origins.

## 15. HTTP script review checklist

- [ ] Deployed pages are served over HTTPS with valid certificates.
- [ ] No HTTP `script src` exists in HTML or templates.
- [ ] Dynamically created scripts use only HTTPS URLs or same-origin paths.
- [ ] Module scripts and dynamic imports do not use HTTP URLs.
- [ ] Workers and worker dependency scripts are served securely.
- [ ] Tag managers, analytics, SDKs, and third-party widgets do not issue HTTP requests.
- [ ] Redirect chains have been checked through to the final URL.
- [ ] CSP `script-src` permits only necessary script sources.
- [ ] `upgrade-insecure-requests` has been considered during migration.
- [ ] Not relying on `block-all-mixed-content` as the primary defense.
- [ ] Not using CORS or SRI to substitute for HTTPS.
- [ ] CDN endpoints have TLS and valid certificates.
- [ ] HSTS is deployed according to a plan aligned with hostnames/subdomains.
- [ ] Console, Network, and Initiator have been checked in the deployment environment.
- [ ] Build/config checks exist to detect new HTTP URLs.

## 16. Self-check questions

**1. What is mixed content?**

It is a situation where a document loaded over HTTPS requests a resource over an insecure connection such as HTTP.

**2. Why are HTTP scripts blocked?**

Because scripts can execute code with the page's privileges. If loaded over HTTP, their content can be altered in transit.

**3. Do scripts belong to blockable or upgradable mixed content?**

Scripts belong to blockable mixed content. Browsers block the HTTP request rather than automatically treating the script as safe.

**4. Does CORS bypass mixed-content blocking?**

No. CORS controls cross-origin response access; it does not convert HTTP into HTTPS.

**5. Does SRI allow loading HTTP scripts?**

No. SRI verifies content hashes and does not replace TLS or mixed-content policy.

**6. Is an HTTPS URL that redirects to HTTP safe?**

No. The final destination is still HTTP and the script request can be blocked. Fix the redirect to preserve HTTPS.

**7. What does `upgrade-insecure-requests` do?**

It instructs the browser to upgrade insecure URLs to HTTPS before loading. The endpoint must support valid HTTPS for the request to succeed.

**8. Does Report-Only enforce `upgrade-insecure-requests`?**

No. Report-Only only reports against a trial policy; it does not perform URL upgrading.

**9. What exception might `localhost` have?**

Certain hostnames and loopback addresses are treated as potentially trustworthy for secure contexts. This is a local development exception, not applicable generally to production servers.

**10. How do you verify that mixed content is fixed?**

Check Console and Network, confirm the final script request uses HTTPS with a valid certificate and no redirect to HTTP, and verify application functionality works.

## Key takeaway

HTTPS pages must load scripts over HTTPS. HTTP scripts are blockable mixed content because code can alter page behavior and access page data. CORS, SRI, and CSP `script-src` have their own roles but do not replace TLS. Fix source URLs and redirects, use `upgrade-insecure-requests` when migrating, and verify the entire request chain in DevTools.

## References

- [MDN: Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content)
- [W3C: Mixed Content](https://www.w3.org/TR/mixed-content/)
- [MDN: Content-Security-Policy upgrade-insecure-requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/upgrade-insecure-requests)
- [MDN: Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
