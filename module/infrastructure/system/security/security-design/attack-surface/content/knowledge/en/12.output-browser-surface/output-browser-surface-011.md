# CSP policy: Content Security Policy for the Browser

**Content Security Policy (CSP)** is a security mechanism enforced by the browser according to a policy delivered alongside HTTP responses from a website. CSP lets an application declare which sources are permitted to supply scripts, styles, images, fonts, network connections, frames, and other resources. An appropriate policy can reduce the impact of certain client-side injection bugs—particularly cross-site scripting (XSS)—while restricting loading content from unexpected sources.

Within attack surface management, CSP is part of the output and browser surface. A web page may receive untrusted data, build HTML, load third-party scripts, call APIs, open frames, or spawn workers. Each source and capability adds an execution or data-exchange path in the browser. CSP helps narrow permitted paths, though it does not replace output encoding, DOM controls, authentication, authorization, or API security.

A valuable policy must reflect the resources the application genuinely uses, be deployed consistently across pages and environments, include a violation-reporting mechanism, and be verified after every frontend change. An overly broad policy creates a false sense of security while doing little to curb malicious code; an overly strict policy can break legitimate functionality. Build policies from a resource inventory, test in report-only mode, resolve violations, and then enforce.

## How Does CSP Work?

The server sends CSP in an HTTP response header. The browser reads the policy and enforces rules when the page loads resources or performs certain actions. For example, the `script-src` directive defines allowed script sources; `img-src` defines image sources; `connect-src` restricts connections such as fetch, XMLHttpRequest, WebSocket, and EventSource.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{RANDOM_VALUE}'; style-src 'self' 'nonce-{RANDOM_VALUE}'; img-src 'self' data:; connect-src 'self' https://api.example.com
~~~

`{RANDOM_VALUE}` is only an illustrative placeholder. Applications using nonces must generate an unpredictable random value per response and place the identical value in both the CSP header and permitted inline script/style tags of that response.

When the browser encounters a resource or action violating the policy, it can block it and emit a violation report if corresponding reporting is configured. CSP is not a server-side content filter: the browser is where most rules are enforced. Clients that do not support CSP or non-browser environments may not enforce the policy; the backend must still protect data and operations.

### Headers and Meta Elements

Send CSP via HTTP response headers because this is the complete deployment method and takes effect early in document processing. An HTML meta element can be used for certain directives, but it has limitations: for instance, `frame-ancestors`, `sandbox`, and report-only mode are not fully supported via meta tags. Meta CSP also does not protect content already processed before the browser encounters that element.

Do not rely on meta CSP as the primary mechanism for web applications. Configure the header at the web server, reverse proxy, CDN, or application layer responsible for returning responses, then verify actual headers across each page type.

## Which Risks Does CSP Mitigate?

CSP is most useful as an additional defense layer for situations where unwanted content might appear on a page:

- Restricts script sources the browser is allowed to load and execute.
- Blocks inline scripts and event handlers not permitted by policy; nonces/hashes can authorize specific inline scripts, whereas event-handler attributes should be eliminated or handled via specifically configured hash mechanisms.
- Restricts `eval()` and string-to-code mechanisms unless `unsafe-eval` is permitted.
- Blocks legacy plugin content via `object-src 'none'`.
- Restricts where the page can send data using `connect-src`.
- Restricts other websites from embedding the page using `frame-ancestors`, assisting clickjacking defense.
- Restricts form submission targets and document base URLs via `form-action` and `base-uri`.
- Requests upgrading certain HTTP resource URLs to HTTPS via `upgrade-insecure-requests`.

CSP can reduce the impact of certain XSS bugs, yet does not prove a page is free of XSS. If an application allows malicious scripts to run from an already allowlisted origin, or has a nonce-authorized script handling data unsafely, CSP may still fail to stop dangerous behavior. Continue applying context-aware output encoding, avoiding DOM injection, cleaning HTML when user-generated HTML is genuinely required, and controlling dependencies.

## Commonly Used Directives

Directives define the controlled resource type or action. Source values can be special keywords, schemes, hostnames, URLs, or nonces/hashes per CSP syntax.

| Directive | Scope | Example purpose |
|---|---|---|
| `default-src` | Default source for certain resource-loading directives when specific directives are omitted | Use `'self'` as an initial default |
| `script-src` | Scripts and certain script execution mechanisms | Permit only same-origin scripts, nonces, or approved hashes |
| `script-src-elem` | Script elements | Specific rules for script tags |
| `script-src-attr` | Inline event attributes such as `onclick` | Usually set to `'none'` to disallow inline event handlers |
| `style-src` | Stylesheets and styles | Restrict external CSS and authorized inline styles |
| `style-src-elem` / `style-src-attr` | Style/link tags and style attributes | Separate stylesheet controls from style attributes |
| `img-src` | Images | Permit only application origin and required image CDNs |
| `font-src` | Fonts | Restrict font sources |
| `connect-src` | fetch, XHR, WebSocket, EventSource, sendBeacon, and certain connection APIs | Permit only verified API and telemetry endpoints; declare WebSocket schemes/hosts like `wss:` when needed |
| `frame-src` | Sources of content embedded inside frames on the page | Permit only required IdPs or embedded content |
| `frame-ancestors` | Pages permitted to embed the current page | Use `'none'` or a parent page allowlist |
| `object-src` | Plugin content such as object/embed | Typically set to `'none'` |
| `base-uri` | Base URL set by the base element | Use `'self'` or `'none'` |
| `form-action` | Form data submission targets | Restrict form submissions to permitted origins |
| `worker-src` | Web Workers, Shared Workers, and Service Workers | Restrict worker script sources |
| `manifest-src` | Web app manifest | Restrict manifest sources |
| `media-src` | Audio and video | Restrict media sources |
| `child-src` | Certain child browsing contexts and workers in legacy compatibility models | Use only when legacy support is needed; prefer specific directives |
| `upgrade-insecure-requests` | Instructs the browser to upgrade certain HTTP document requests to HTTPS | Aids migrating legacy resources to HTTPS |
| `sandbox` | Applies sandbox-style restrictions to the document | Use only after assessing functional impact |
| `report-to` | Endpoint group receiving violation reports | Paired with Reporting-Endpoints configuration |
| `report-uri` | Legacy URI receiving violation reports | Can be retained for compatibility with clients lacking report-to support |

`default-src` does not cover every CSP rule. Directives such as `base-uri`, `form-action`, `frame-ancestors`, and `sandbox` must be declared explicitly. Do not assume setting `default-src 'self'` automatically locks down every page action.

### Source Expressions

Common source values:

- `'self'`: same origin as the document.
- `'none'`: no sources permitted within that directive's scope.
- `https:`: permits HTTPS sources by scheme; broader in scope than allowing a specific hostname.
- `https://static.example.com`: permits the specified host over that scheme.
- `*.example.com`: permits multiple subdomains and requires careful trust-scope evaluation.
- `'nonce-...'`: permits scripts/styles whose nonce matches the policy value.
- `'sha256-...'`, `'sha384-...'`, or `'sha512-...'`: permits inline content whose hash matches exactly.

Avoid broad wildcards, scheme sources like `https:`, or allowlisting numerous domains with unclear ownership without specific justification. Every permitted origin can become part of the page content's trust boundary.

## Nonces, Hashes, and strict-dynamic for Scripts

Scripts represent one of the highest-impact capabilities in the browser surface. If a policy allows arbitrary inline scripts or scripts from many hosts, an injection flaw can easily escalate into code execution within the application's origin. Modern CSPs typically aim for script nonces or hashes, restricting arbitrary inline scripts and controlling dynamic script loading.

### Nonce

A nonce is a server-generated random value for a response. The CSP header contains a source expression such as `'nonce-<value>'`; valid script tags carry a `nonce` attribute with the identical value.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'nonce-abc123-random' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'self'
~~~

~~~html
<script nonce="abc123-random">
  initializeApplication();
</script>
~~~

The value in the example only illustrates format; never use a fixed nonce like this in real environments. Nonces must:

- Be generated by a sufficiently strong cryptographic random source.
- Be freshly generated for each appropriate HTML response.
- Be unpredictable and never reused across responses.
- Be placed in the header and exclusively on trusted script/style tags.
- Never leak via logs, analytics, or improper caching.

If HTML containing a nonce is shared-cached long-term, the nonce can be reused or fall out of sync with the response. Design caching and response generation to work alongside nonces; never solve caching issues by putting a static nonce in templates.

### Hash

A hash authorizes a specific inline script or style block based on exact content. The server computes the hash using a CSP-supported algorithm and embeds the value in the policy. Whenever script content changes, the hash must be updated too. Hashes suit stable inline blocks, but require build and release pipelines to avoid drift.

Hashes verify exact content, not the safety of data processed by the script. If an authorized script contains a DOM XSS bug, untrusted data sources can still cause dangerous behavior.

### strict-dynamic

`'strict-dynamic'` permits browsers supporting modern CSP to propagate trust from a nonce- or hash-authorized script to scripts dynamically loaded by that trusted script. This mechanism can reduce reliance on host allowlists for scripts, though it also means the root script must be written carefully: if it derives script URLs from untrusted data, it may inadvertently load unexpected code.

When using strict-dynamic:

- Grant nonces/hashes only to bootstrap scripts or genuinely trusted scripts.
- Audit all dynamic script loading logic and any data determining script URLs.
- Understand fallback behavior on older browsers; sources like `'self'` may be kept for compatibility, but should not be relied on as the primary control in browsers supporting strict-dynamic.
- Test across the browsers supported by the application.

Do not use `'unsafe-inline'` or `'unsafe-eval'` just to make policy deployment easy. If a legacy library requires them, identify the component, assess impact, and plan replacement or scope restriction.

## Inline Scripts, Event Handlers, and eval

Inline scripts, event attributes such as `onclick`, and string-evaluating APIs like `eval()` blur the line between trusted code and data. Strict CSPs normally block these execution paths unless explicitly granted a nonce/hash or specific exception.

Recommendations:

- Move event logic from HTML attributes into JavaScript modules or managed listeners.
- Keep scripts separated from user-generated content.
- Avoid constructing JavaScript code from strings.
- Avoid `eval()`, `new Function()`, or libraries relying on them if alternatives exist.
- Use template engines with auto-escaping and context-aware output encoding.
- Audit widgets, tag managers, and third-party libraries capable of injecting scripts.

If static inline scripts are unavoidable, prefer nonces or hashes rather than enabling `'unsafe-inline'` for the entire page. For event-handler attributes, hashes require specific configuration and carry limitations; eliminating inline handlers is usually the better option.

## Controlling Frames, Forms, Objects, and Base URLs

These directives protect distinct browser behaviors:

- `frame-ancestors` controls which websites may embed the current page. Use `'none'` when embedding is unneeded, or specify exact permitted origins. This serves as a clickjacking defense layer.
- `frame-src` controls sources the current page is allowed to load inside iframes. It does not share the same meaning as frame-ancestors.
- `form-action` restricts where the page's forms can submit data; permit only necessary origins.
- `object-src 'none'` blocks legacy unnecessary plugin content.
- `base-uri` restricts the base URL a base element may set, helping reduce unintended alterations to relative URL resolution.

Do not use `frame-src` in place of `frame-ancestors`. A page can forbid embedding other sites while still being embeddable by external websites if frame-ancestors or an equivalent control is missing.

## Connections, External Resources, and Third Parties

Modern websites may load CDN assets, call APIs, connect to analytics, open WebSockets, load fonts, images, video, or embed authentication services. Every origin added to CSP becomes part of the trust surface.

Inventory sources by function:

| Source | Typical related directives | Things to verify |
|---|---|---|
| Business APIs | `connect-src` | Host, protocol, environment, and transmitted data |
| JavaScript CDN | `script-src` | Owner, version, integrity, and update mechanism |
| CSS/font CDN | `style-src`, `font-src` | Genuine necessity and domain scope |
| Uploaded images | `img-src` | Storage host, user-controlled URLs, and data exposure risk |
| Identity provider | `frame-src`, `connect-src`, `form-action` depending on flow | Callbacks, iframes, endpoints, and response modes |
| Analytics/telemetry | `connect-src`, sometimes `script-src` | Collected data, access rights, and receiving endpoints |
| Web Workers | `worker-src` | Worker scripts, blob URLs if any, and how workers handle data |
| Media | `media-src` | Stream sources, CDNs, and cross-origin policies |

Do not add a vendor's entire domain when only one specific host is required. Many third-party platforms host varied subdomains for distinct purposes; broad allowlists can permit content from unnecessary areas. For third-party scripts, consider Subresource Integrity (SRI) where appropriate, version pinning, and change evaluation workflows.

## Report-Only Mode and Violation Report Collection

Before enforcing a new policy, send the `Content-Security-Policy-Report-Only` header. The browser evaluates the policy and emits violation reports without blocking resources solely due to report-only violations. This uncovers legitimate sources missed in the inventory.

Example:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_VALUE}'; object-src 'none'; base-uri 'self'; report-uri /csp-report
~~~

In environments supporting the Reporting API, endpoints can be declared via the `Reporting-Endpoints` header and referenced using the `report-to` directive in CSP. Illustrative example:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; report-to csp-endpoint; report-uri /csp-report
~~~

`report-uri` is a legacy mechanism yet remains useful for compatibility with some clients; `report-to` relies on the Reporting API. Verify actual browser and report-collector support.

CSP reports can contain URLs, directives, document locations, and partial request context. Ensure you:

- Limit report payload size and ingestion rate.
- Filter sensitive data in URLs or query strings.
- Do not treat reports as conclusive proof of an attack; extensions, browsers, and misconfigurations also generate noise.
- Track recurring violation clusters and correlate with application releases.
- Protect reporting endpoints from spam and avoid returning internal details.
- Do not add report endpoints to script allowlists just to make reporting work.

Report-only mode does not verify active blocking protection. After addressing legitimate violations, transition to an enforced header and continue monitoring.

## Building a Least-Privilege Policy

No single CSP fits every application. Policies must stem from the actual resource inventory and flows. A simple website can start from the following baseline and adapt per verified requirements:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; style-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; img-src 'self' data:; font-src 'self'; connect-src 'self' https://api.example.com; frame-src https://login.example-idp.com; worker-src 'self'; manifest-src 'self'; upgrade-insecure-requests
~~~

This is a structural example, not a copy-paste configuration for every site. If the application does not use data URLs for images, omit `data:`; if it does not embed an IdP in frames, omit the corresponding frame-src; if it uses CDNs, add the exact hosts and directives. Nonces must be generated dynamically per response and match valid tags. If inline scripts/styles are unused, nonces for those directives may be unnecessary.

Principles when authoring policies:

1. Start with `default-src 'self'` and declare critical directives explicitly rather than relying on fallback for everything.
2. Set `object-src 'none'` and an explicit `base-uri`.
3. Use `frame-ancestors` to define who may embed the page.
4. Use nonces/hashes for valid inline scripts and avoid `'unsafe-inline'`.
5. Avoid `'unsafe-eval'`; replace libraries or configurations requiring eval where possible.
6. Restrict script, connect, image, font, frame, and worker directives to genuinely needed sources.
7. Audit wildcards, scheme sources, and third-party subdomains.
8. Add reporting, test in report-only mode, and resolve false positives prior to enforcement.

## Common CSP Implementation Pitfalls

| Pitfall | Consequence | Remediation direction |
|---|---|---|
| `default-src *` or broad wildcards | Permits many unnecessary sources | Use per-directive allowlists with specific hosts |
| `script-src 'unsafe-inline'` | Permits many inline scripts, weakening XSS mitigation | Use nonces/hashes and eliminate inline handlers |
| `script-src 'unsafe-eval'` | Permits mechanisms evaluating strings as code | Replace libraries or settings relying on eval |
| Setting only `default-src` | Misses directives lacking fallback from default-src | Declare base-uri, form-action, frame-ancestors, and needed directives explicitly |
| Using `frame-src` but forgetting `frame-ancestors` | Fails to control who can embed the current page | Declare frame-ancestors or corresponding anti-framing policies |
| Static or reused nonces | Values can be predicted or replayed | Generate a fresh nonce per response |
| Improperly caching HTML with nonces | Nonces are reused or headers mismatch content | Design cache-aware nonces or avoid caching HTML in ways that reuse nonces |
| Overly broad third-party domain allowlist | Trusts unneeded content from the domain | Select specific hosts, pin versions, and evaluate vendors |
| Staying in report-only indefinitely | Policy never actually blocks violating resources | Define criteria and a plan to transition to enforce |
| Failing to monitor reports | Violations and drift go unnoticed | Collect, triage, alert, and tie to releases |
| Unintended multiple CSP headers | Policies apply simultaneously and can block legitimate content | Inspect headers from app, proxy, and CDN; consolidate configuration |
| Assuming CSP replaces output encoding | Untrusted data can still cause XSS on paths not blocked by CSP | Maintain encoding, sanitization, and DOM controls |

If a response contains multiple CSP policies, the browser enforces all of them; additional policies can only tighten restrictions rather than simply overriding prior policies. Therefore, check final headers after all proxy/CDN layers and prevent multiple components from independently injecting uncoordinated policies.

## Trusted Types and Reducing DOM XSS

Trusted Types is a supplementary mechanism on certain browsers that helps control passing strings into sensitive DOM injection sinks. CSP can require Trusted Types for scripts via the directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

The application must create controlled Trusted Types policies and refactor DOM sink call sites to avoid arbitrary strings. Trusted Types does not replace output encoding or sanitization; it helps detect and restrict paths passing untrusted data into dangerous DOM APIs. Check browser support and library compatibility before enforcing across all users.

## Designing a CSP Inventory

Each application or page group should maintain a CSP record detailing which policy is emitted and which sources are trusted.

| Field | Information to record |
|---|---|
| CSP policy ID | Policy identifier |
| Application / environment | Application, hostname, and environment |
| Delivery method | HTTP response header, CDN, reverse proxy, or framework |
| Policy mode | Enforce or Report-Only |
| Directives | Active directives and source values |
| Script strategy | Nonce, hash, strict-dynamic, external allowlist, and rationale |
| Third-party origins | Host, purpose, owner, and dependencies |
| Frame policy | frame-src and frame-ancestors |
| Reporting | Endpoint, report-to/report-uri, retention, and recipients |
| Browser support | Target browsers/versions and compatibility constraints |
| Exceptions | Exceptions, rationale, scope, and review expiration date |
| Owner | Accountable frontend, platform, and security teams |
| Evidence | Response headers, tests, reports, and verification date |

Do not include sensitive data, tokens, or URLs containing personal info in the inventory. For each third-party source, record purpose and accountable owner so it can be removed when no longer needed.

## CSP Deployment and Verification Process

### 1. Define Page Scope and Environments

List hostnames, applications, page groups, environments, and client types in scope. Identify public pages, login pages, admin pages, embedded pages, SPAs, and dynamic routes. Check whether headers are emitted by the application, web server, proxy, or CDN.

### 2. Inventory Resources and Browser Flows

Collect scripts, styles, images, fonts, frames, workers, API connections, media, manifests, and third-party sources. Use build configs, source code, browser developer tools, logs, and functional tests to verify actual sources. Distinguish necessary resources from legacy or unused ones.

### 3. Build a Minimal Policy

Define directives explicitly per resource category. Choose nonces/hashes for valid inline scripts, restrict external hosts, and configure frame, form, and base URL rules. Do not add broad sources just to clear warnings without confirming functional necessity.

### 4. Enable Report-Only

Deploy the candidate policy as Content-Security-Policy-Report-Only. Collect reports across primary flows, supported browsers, and representative environments. Record violations stemming from legitimate features, misconfigurations, and anomalies.

### 5. Analyze and Resolve Violations

Correlate reports with pages, releases, directives, and sources. Verify the owner of each origin. Fix the application or policy under least privilege; resist quickly adding wildcards or unsafe-inline. Remove unneeded scripts and dependencies.

### 6. Roll Out Enforce in Phases

Start with high-confidence page groups or environments, monitoring frontend errors and login, payment, upload, frame, and API flows. Expand scope afterward. Maintain a rollback plan if a policy breaks critical functionality, while ensuring any exceptions carry owners and expiration dates.

### 7. Continuous Testing and Monitoring

Verify actual response headers, inline scripts, resource loads, frames, forms, API connections, and violation reports. Track resource source changes across releases. Inspect error pages, redirects, login pages, and responses generated by CDNs or proxies.

### 8. Update Inventory and Manage Exceptions

Record enforced policies, allowed sources, exceptions, owners, evidence, and verification dates. Whenever changing CDNs, IdPs, analytics, frontend frameworks, or script vendors, review CSP alongside the change. Remove unused sources and close expired exceptions.

## Example: CSP for a Customer Portal

A customer portal runs a same-origin frontend application, an API at api.example.com, an external IdP, a font CDN, and a help page embedded in an iframe. The team builds an inventory and determines:

| Resource | Required source | Directive |
|---|---|---|
| Application HTML, scripts, and styles | Same origin; select inline bootstrap scripts with nonce | default-src, script-src, style-src |
| Business API | https://api.example.com | connect-src |
| IdP login | Verified IdP host | frame-src, connect-src, or form-action per flow |
| Font CDN | Specific font host | font-src |
| Embedded help page | Approved help host | frame-src |
| Other sites embedding customer portal | Disallowed | frame-ancestors 'none' |
| Legacy object plugins | Unneeded | object-src 'none' |

The team deploys the policy in Report-Only mode, observes key pages, and discovers an old library loading scripts from a retired host. They replace the library and remove that source from the policy. After verifying login, APIs, fonts, frames, and business flows, the team switches the policy to enforce and continues monitoring reports.

This example shows CSP should derive from verified resource sources. Do not allowlist an entire IdP or CDN domain if only specific hosts are used.

## Scoped CSP Testing

Testing must occur on approved applications and environments using test accounts and non-sensitive data. Cases to verify include:

- HTML responses carry accurate CSP headers across primary routes, login pages, redirects, and error pages.
- Policy does not inadvertently contain broad wildcards, `'unsafe-inline'`, or `'unsafe-eval'` without justification.
- Nonces rotate per response and match authorized script/style tags.
- Inline scripts/styles lacking valid nonces/hashes are blocked by browsers when enforced.
- External scripts load exclusively from approved sources.
- `connect-src` permits required APIs and blocks off-list connections.
- `frame-ancestors` reflects embedding policy; `frame-src` reflects frame sources the page may load.
- `form-action` and `base-uri` are properly constrained.
- Workers, images, fonts, media, and manifests load from intended sources.
- Violation reports are received, triaged, and free of sensitive data exposure.
- No conflicting CSP headers are added by proxies, CDNs, or frameworks.
- Core functionality operates properly across target browsers.

Do not test by injecting malicious scripts into production environments or user data. Use test pages, fixtures, and test automation to verify browsers block disallowed resources.

## Monitoring Changes to CSP and the Browser Surface

The browser surface changes when the frontend adds libraries, integrates analytics, switches CDNs, adds iframes, opens API connections, or alters script-loading approaches. Review CSP when:

- Adding or removing scripts, stylesheets, fonts, images, frames, or workers.
- Changing API hosts, WebSockets, telemetry, or upload endpoints.
- Adding IdPs, payment widgets, analytics, or third-party support tools.
- Switching from static scripts to dynamically loaded scripts or changing bundlers.
- Changing nonce/hash mechanisms, caches, reverse proxies, or CDNs.
- Changing domains, subdomains, environments, or embedding policies.
- Detecting new CSP violations, unfamiliar sources, or unusual shifts in reports.

Embed CSP reviews into code reviews and release checklists. Track permitted origin counts, third-party script source counts, violations per directive, overdue exceptions, percentage of pages with enforced CSP, and resolution time for unowned sources. Metrics must be interpreted alongside page types and release changes; high report volume may reflect a new policy or browser extensions rather than an attack.

## Common Misconceptions

- **CSP completely eliminates XSS.** CSP is a supplementary defense layer; output encoding, sanitization, and DOM controls remain essential.
- **default-src applies to every directive.** Directives such as frame-ancestors, base-uri, and form-action must be declared explicitly.
- **frame-src and frame-ancestors are identical.** One controls frame sources loaded by the page; the other controls websites allowed to embed the current page.
- **Having a nonce means the script is always safe.** A nonce only authorizes a specific script; a nonce-authorized script can still contain injection flaws.
- **Nonces can be static to simplify caching.** Nonces must be unpredictable and freshly generated per response; caching must be designed accordingly.
- **Host allowlists suffice for scripts.** Permitted hosts may serve dynamic scripts, JSONP, or mutable content; evaluate sources and loading methods.
- **Report-Only already protects users.** This mode only reports; it does not block violations.
- **Adding a new CSP header overrides old policies.** Multiple policies apply concurrently and can only tighten restrictions.
- **CSP replaces SRI and dependency reviews.** CSP restricts origins; SRI verifies specific asset contents; dependency management remains necessary.
- **CSP in meta tags equals response headers.** Meta tags have directive and timing limitations; response headers are the primary delivery method.
- **CSP reports always indicate an attack.** Violations can stem from legitimate features, extensions, or misconfigurations; triage before concluding.

## Self-Check

1. How is CSP enforced by browsers and why should it be sent via HTTP response headers?
2. Distinguish between default-src, script-src, connect-src, frame-src, and frame-ancestors.
3. How do nonces and hashes differ? When must a new nonce be generated?
4. How does strict-dynamic change how browsers evaluate script sources?
5. Why is Report-Only useful prior to enforcing, and what are its limitations?
6. CSP reduces XSS risk, yet which controls does it not replace?
7. Why is it necessary to inventory third-party sources and verify CSP after every release?

## Conclusion

A CSP policy restricts resource sources and certain actions the browser is permitted to take, thereby shrinking part of the client-side attack surface and limiting the impact of certain injection bugs. Effective policies declare directives explicitly, use nonces/hashes for appropriate scripts, constrain external origins, protect frame/form/base URLs, and collect reports. Phased rollout from Report-Only to enforce helps uncover legitimate sources and reduce functional disruption. CSP must still pair with output encoding, DOM controls, dependency management, and server-side permission checks; maintaining inventories and release reviews keeps policies aligned with the actual browser surface.
