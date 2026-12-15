# JavaScript asset review

## Lesson objectives

After this lesson, you can discover and inventory JavaScript assets delivered by web applications, distinguish first-party and third-party code, review bundles and source maps, identify endpoints, configurations, and sensitive data flows, and evaluate risks arising from browser-side logic. You will also learn how to perform reviews within approved scope, verify findings safely, document evidence, and route results to owners for remediation.

## 1. What is a JavaScript asset?

A **JavaScript asset** is a JavaScript file or component loaded, executed, or used by an application. Assets may be hosted on the organization's servers, CDNs, static storage, or third-party vendor platforms.

A web application can deliver many types of JavaScript assets:

- **Entry bundle:** the main bundle loaded by the page to initialize the application.
- **Lazy-loaded chunk:** bundles loaded only when the user opens a specific page or feature.
- **Vendor bundle:** code for frameworks, libraries, and third-party dependencies.
- **Third-party script:** analytics, customer support, advertising, payment, consent management, or other integration scripts.
- **Worker script:** service workers, web workers, and shared workers.
- **Internal modules and packages:** modules distributed separately or shared across multiple applications.
- **Source map:** files mapping bundled or minified code back to original sources and positions.
- **Runtime configuration:** JavaScript or JSON files containing environment configurations loaded at application startup.

These files may reside on multiple hostnames and load through various flows. Viewing only the initial HTML is usually insufficient to find all assets: applications may load additional chunks upon navigation, load scripts conditionally, or register service workers to control resources on subsequent visits.

Browser-side JavaScript can generally be downloaded and inspected by users. Therefore, any data packaged into client code must be treated as observable by users. Obfuscation, minification, or hiding a value inside a bundle does not make that value a secret.

## 2. Why review JavaScript assets?

JavaScript represents a significant share of an application's logic and interaction flows. Reviews help uncover uninventoried assets, legacy features still delivered, unneeded endpoints, improper configurations, or flawed client-side security assumptions.

Common risk categories include:

- **Sensitive information exposure:** privileged API keys, tokens, credentials, private endpoints, or internal data accidentally bundled.
- **System structure exposure:** hostnames, routes, service names, admin paths, feature flags, or environment details revealing architecture and functional scope.
- **Client-only authorization controls:** buttons or routes hidden by role while server-side APIs fail to enforce matching permissions.
- **Unsafe DOM handling:** untrusted data inserted into HTML or code-execution APIs, potentially creating DOM-based XSS risks.
- **Unsafe cross-window communication:** `postMessage` handlers failing to properly validate origin or message structure.
- **Improper session and token handling:** sensitive tokens stored where JavaScript can read them, or session info sent to third-party scripts.
- **Risky dependencies:** outdated libraries, packages of unclear origin, compromised versions, or unmaintained dependencies.
- **Unintended public source maps:** exposing filenames, module structures, comments, internal paths, and sometimes embedded source code.
- **Overly broad third-party integrations:** external scripts running in page context and accessing whatever content the page permits.
- **Weak protective configuration:** missing Content Security Policy (CSP), improper SRI usage, or permitting script sources more broadly than needed.

JavaScript review does not replace API testing, server configuration inspection, or threat modeling. It provides evidence of what the browser receives and how the client interacts with the system, helping identify items requiring server-side verification.

## 3. Distinguishing first-party and third-party code

**First-party JavaScript** is code owned and controlled by the organization or product team. It may be served from the application's domain or a dedicated CDN. **Third-party JavaScript** is code developed or distributed by external vendors, such as analytics, chat, video, payment, or tag management tools.

| Type | Example | Accountability to determine |
|---|---|---|
| First-party bundle | `app.js`, `main.[hash].js` | Application team owning code, build, and release |
| First-party chunk | `admin.[hash].js`, `checkout.[hash].js` | Feature team owning routes and associated permissions |
| Vendor bundle | Shared framework or library bundle | Build/platform team managing dependencies and versions |
| Third-party script | Analytics, chat, payment widget | Integration owner, vendor, and shared data scope |
| Service worker | `service-worker.js` or per-app worker | App/platform team managing lifecycle and caching |
| Runtime config | `config.js`, `runtime-config.json` | Operations team confirming values safe for publication |

Distinguishing by hostname is a starting point, not complete proof of ownership. A CDN may serve first-party code; an organizational subdomain may be vendor-managed. Combine hostnames with repositories, pipelines, integration contracts, service catalogs, and accountable teams.

Third-party scripts warrant separate examination because, when executing in the page, they often have access to the DOM and part of the data the page handles. Vendor reputation does not eliminate the need to restrict data, control versions, monitor changes, and maintain a plan to disable the script.

## 4. Defining controlled review scope

Before collecting or analyzing, clearly define systems authorized for inspection. Scope should cover:

- Approved domains, subdomains, hostnames, applications, and environments.
- Routes or features to observe, e.g., login page, dashboard, checkout, and admin areas.
- CDN hostnames or script providers permitted to be inspected as part of the application.
- Permitted operation types: observing resource loads, fetching public files, static analysis, and read-only configuration checks.
- Rate limits, timeframes, test accounts, and handling of potentially sensitive data.
- Third-party systems or domains outside active testing scope.

Do not expand scanning to external domains merely because JavaScript references them. For vendor-owned assets, record the URL, integration role, and data sent to them; active testing requires separate scope and authorization.

A clear allowlist prevents confusion between application assets and external assets. If an unknown hostname or script is discovered, record the referring source and escalate to the owner for verification before taking further actions.

## 5. Discovering JavaScript assets

### 5.1. Starting from HTML and the browser

Observe in-scope pages to record `script` tags, module preloads, preloads, import maps, and resources loaded after app startup. Browser Developer Tools reveal requests, URLs, resource types, initiators, statuses, sizes, and load timings.

Inspect multiple application states, not just the landing page:

- Login page and public pages.
- Primary routes after logging in with provisioned test accounts.
- Features loading modules on user interaction, such as opening dashboards or forms.
- Registered service workers and initialized workers.
- Feature flag states or environment configs if loaded separately.

Do not submit real data or perform impactful business actions just to discover bundles. Prefer test accounts and synthetic data; avoid payment operations, data deletion, or live configuration changes unless part of the testing plan.

### 5.2. Supplementary discovery sources

| Source | Collectible information | Limitations |
|---|---|---|
| HTML and response headers | Script URLs, preloads, CSP, cache policies | Reflects only observed responses and routes |
| Browser Network panel | Bundles, chunks, workers, initiators, request headers | Must exercise functional flows to load dynamic chunks |
| Build manifests | Bundle names, hashes, entry points, and chunk relationships | May require internal-only access |
| Source maps | Source names, modules, and code mappings | May be unpublished or mismatch the running version |
| CDN/static hosting inventory | Stored files and distribution configs | May contain stale files no longer referenced |
| Repositories and pipelines | Bundle sources, dependencies, and build configs | Must reconcile against actual served artifacts |
| Service worker caches | Cached resources and update rules | Cached content may differ from current server resources |
| Tag managers or integration catalogs | Vendor scripts loaded by configuration | Configuration may vary by consent or runtime conditions |

Combining browser observations with manifests and repositories helps distinguish files actively served from files lingering only in repos or old builds. Do not treat a file's presence on a CDN as proof it is in use; record discovery method and verification status.

### 5.3. Normalizing and identifying assets

For each JavaScript asset, record:

| Field | Purpose |
|---|---|
| Asset ID | Stable internal identifier |
| URL and hostname | Location from which the resource loads |
| Type | Entry bundle, chunk, worker, vendor, third-party, or runtime config |
| First/third-party | Ownership and management accountability |
| App, route, and environment | Usage context |
| Initiator | HTML, module, another script, or worker that initiated the request |
| Content hash | Identifies content collected at inspection time |
| Size and timestamp | Supports comparison and change detection |
| Source map | Present/absent, URL, and access status |
| Owner | Team accountable for code or integration |
| Dependency/version | Identifiable components and versions |
| Related data or privileges | Tokens, user data, APIs, or functions used |
| Evidence/source | Request, manifest, repository, or verification source |

Content hashes detect when bundles change even if URLs remain identical. Even when URLs embed content hashes in filenames, record actual content hashes where possible, as naming conventions do not guarantee content wasn't replaced.

## 6. Reviewing source maps and bundled code

Source maps help developer tools map minified or bundled code back to source filenames and locations. They are useful for debugging, yet unintended public release can expose module structures, variable names, comments, build paths, and source code the organization did not intend to publish.

When reviewing source maps:

- Determine whether bundles reference source maps via `sourceMappingURL` comments.
- Check response headers or hosting configs to see if map files are publicly accessible.
- Check whether maps contain `sourcesContent` or only position and filename metadata.
- Look for absolute paths, internal project names, comments, or unnecessary build metadata.
- Reconcile maps with the exact served bundle and version.
- Have the owner decide whether to publish maps, restrict access, or store maps privately in an error-monitoring system.

Source maps are not inherently vulnerabilities. Some organizations intentionally publish source maps for debugging or client code transparency. The question to evaluate is whether contents exceed intended disclosure, contain secrets, or facilitate reaching improperly protected functions.

If public access is unneeded, store source maps in private error-tracking systems and configure builds not to publish maps to public CDNs. Even when source maps are hidden, delivered JavaScript can still be downloaded and analyzed; therefore, do not rely on hiding maps as a secret-protection measure.

## 7. Finding configurations, endpoints, and sensitive data

Bundles often contain API URLs, hostnames, routes, feature flags, and client configs. Some information is public and necessary for app operation; other values may expose internal configurations or unintended access.

Items to review:

- Referenced API base URLs, hostnames, and endpoints.
- Admin routes, test routes, and legacy functions.
- Feature flags, debug modes, verbose logging, and environment settings.
- Bucket names, storage paths, tenant identifiers, or internal services.
- Accidentally bundled tokens, API keys, client secrets, private keys, or credentials.
- Sample data, test accounts, or personal information left in bundles.
- Analytics configs, tag managers, and lists of data recipients.

**Not every string resembling an API key is a secret.** A public client identifier or key used solely to identify an application may be designed to be public. Verify documentation and actual permissions of the value with the owner. If an apparently sensitive value is found, record its location and minimal evidence; do not use it to call APIs, attempt data access, or probe permissions without separate authorization.

Do not copy raw tokens, private keys, or personal data into reports. Mask most of the value, and record credential type, file, location, hash, or controlled evidence reference. If a secret is confirmed exposed, coordinate with the owner to revoke/rotate it and determine usage scope.

## 8. Reviewing client-side security logic

Browser-side JavaScript can improve UX and reduce unnecessary trips, yet the client runs in a user-controlled environment. Users can modify state, tamper with requests, or call endpoints directly. Consequently, critical security decisions must be enforced on the server side.

### 8.1. Authentication and authorization

Check how the application determines login state, handles session expiration, logs out, and redirects. Observe whether the client hides features by role, and verify that server-side APIs also check permissions on every action and resource.

Signals to review:

- Logic like `isAdmin` or `canEdit` existing solely in the bundle and acting as the only protection mechanism.
- Client sending user-controlled `userId`, `tenantId`, `role`, or `ownerId` without server binding to authenticated identity.
- Sensitive endpoints hidden only from client menus or routes.
- Tokens carrying broader scopes than required or lifetimes exceeding policy.
- Session details written to logs, analytics, or messages sent to external scripts.

When encountering a signal, record the related request and endpoint so the owner can inspect server-side enforcement. Do not conclude an authorization flaw solely from variable names or UI conditions.

### 8.2. Token storage and transmission

Review where the client stores access tokens, refresh tokens, and session info. `localStorage` and `sessionStorage` are readable by JavaScript on the same origin; thus, if XSS occurs, data stored there can be accessed. Cookies with `HttpOnly` cannot be read directly by JavaScript, yet still require `Secure`, `SameSite`, proper CSRF design, and server-side session controls.

No single storage choice fits all architectures. Evaluate the threat model, refresh mechanics, token lifetimes, scopes, revocation, XSS/CSRF risks, and application requirements. Avoid logging tokens to the console, analytics, URLs, query strings, or outbound error telemetry.

### 8.3. DOM and untrusted content handling

APIs such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, or dynamic code-generation functions need review when data can be influenced by users, URLs, APIs, or external sources. If data only needs plain-text display, prefer `textContent` or rendering mechanisms with proper escaping.

Example rendering untrusted data as plain text:

```javascript
const message = response.message;
document.querySelector("#status").textContent = message;
```

If the application must render formatted HTML, use a maintained sanitization library, configure an explicit allowlist, and test by context. Sanitization must match insertion context; a string safe inside HTML body text is not necessarily safe inside attributes, URLs, CSS, or JavaScript.

### 8.4. `postMessage` and cross-window communication

When using `window.postMessage`, the receiver must validate `event.origin` against an allowlist of permitted origins, validate structure and data types, and only then act. Do not accept any origin or use message data directly to alter sensitive state.

Example validating origin and data types before processing:

```javascript
const allowedOrigin = "https://portal.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;
  if (!event.data || event.data.type !== "resize") return;
  if (typeof event.data.height !== "number") return;

  updateEmbeddedFrameHeight(event.data.height);
});
```

This is an illustrative example. Applications must identify exact expected origins, restrict schemas, and verify action permissions; do not use wildcards if messages can trigger sensitive actions.

### 8.5. Navigation, URLs, and redirects

Review how the client handles `location`, query parameters, redirect URLs, and API-supplied links. Redirecting to user-controlled URLs can introduce open redirect risks or send users to spoofing pages. When redirects are necessary, validate destinations against an allowlist or use internal route identifiers instead of trusting arbitrary URLs.

## 9. Reviewing dependencies and third-party scripts

JavaScript dependencies may enter via package managers, bundle builds, or scripts loaded directly from vendors. Reconcile bundles against lockfiles, manifests, and SBOMs where available to identify packages, versions, and distribution sources.

Questions to ask:

- Is the dependency maintained and still receiving patches?
- Are versions pinned or locked via a lockfile?
- Do packages originate from the proper registry and namespace?
- Are there duplicate, unused, or test-only dependencies?
- Are third-party scripts loaded from expected sources and versions?
- Is Subresource Integrity (SRI) used where appropriate for external scripts or stylesheets?
- Does CSP restrict script sources to actual operational needs?
- What data types is the vendor permitted to access, and has that purpose been approved?

SRI helps browsers verify external resource contents match declared hashes. It suits resources with stable contents; for frequently changing scripts, a controlled hash-update and release workflow is required. SRI does not replace vendor assessments or control over data accessible to the script.

CSP is a mitigation layer that restricts script sources and certain execution behaviors. CSP must be designed, tested, and monitored via reports; overly broad policies or unnecessary `unsafe-inline`/`unsafe-eval` reduce effectiveness. CSP also does not fix server-side authorization flaws.

## 10. Service workers and caching

Service workers can intercept requests, cache resources, and process events while the page is closed. They can retain old JavaScript versions or keep serving cached assets after the server releases updates.

During review, determine:

- From which path and scope the service worker is registered.
- Which resources are cached and under what strategy.
- How new versions are detected, new workers activated, and old caches purged.
- Whether sensitive data or user-specific responses are cached.
- How the application handles logout, session revocation, and permission changes while content remains cached.
- Whether an emergency update path exists if a worker or bundle is misreleased.

Caches must not expose personal data or authorized responses to other users. Inspect cache headers, worker caching logic, and how the server classifies responses. When updating service workers, test version transitions so subsets of users do not unexpectedly keep running stale code.

## 11. Controlled review workflow

A practical workflow can proceed through these steps:

### Step 1: Confirm scope and rules of engagement

Document domains, routes, environments, test accounts, third-party hostnames permitted for observation, request limits, and handled data types. Identify contacts when sensitive assets or content are discovered.

### Step 2: Discover and build inventory

Observe HTML, Network panel, manifests, service workers, and route-loaded resources. Record URL, asset type, hostname, initiator, hash, expected owner, and observation timestamp. Mark unattributed assets for verification.

### Step 3: Collect in-scope copies

Download necessary public bundles and source maps within approved limits. Store hashes, URLs, and collection timestamps. Do not upload bundles containing sensitive data to public repositories or unapproved external analysis tools.

### Step 4: Static analysis

Read minified or beautified code to locate configs, endpoints, dependencies, token handling, DOM sinks, `postMessage`, redirects, debug code, and source maps. Use search hits as leads to inspect context; matching function names or strings do not by themselves prove vulnerabilities.

### Step 5: Reconcile with configs and origins

Compare bundles against repositories, lockfiles, manifests, build outputs, and CSP/SRI configs. Identify differences between currently served artifacts and intended releases. Tie each finding to its asset, owner, environment, and function.

### Step 6: Safe verification

Prioritize verification via configs, source code, test accounts, and synthetic data. For issues requiring runtime checks, use read-only operations and agreed test cases. Do not exploit endpoints, use discovered secrets, access others' data, or alter live state without explicit approval.

### Step 7: Report and track

Record evidence, impact, certainty, scope, owner, recommendations, and retest steps. Route findings to accountable teams, track until fixed, and verify new bundles have propagated to distribution points.

```mermaid
flowchart TD
    A[Approve scope] --> B[Discover JS assets]
    B --> C[Inventory and hashes]
    C --> D[Review bundles / source maps / dependencies]
    D --> E[Reconcile server and configs]
    E --> F[Safe verification]
    F --> G[Evidence and owner]
    G --> H[Remediate and release]
    H --> I[Retest distributed assets]
```

## 12. Assessing and documenting findings

A good finding needs sufficient detail for developers to reproduce and fix without guessing. This structure can be used:

| Field | Content |
|---|---|
| Finding ID | Finding identifier |
| Asset | URL, hash, bundle type, and environment |
| Location | File, module, function, or source map position |
| Observation | What was observed, neutrally described |
| Security impact | Data, privileges, or functions potentially affected |
| Validation | Verification method, test accounts, and limits used |
| Confidence | Confirmed, indicative, or needs owner verification |
| Owner | Team accountable for code or integration |
| Recommendation | Required change and proper control placement |
| Retest | New bundle/hash and post-remediation check |

Clearly separate observations from conclusions. For example, "the bundle contains URL `/admin/reports`" is an observation; "regular users can access admin reports" is a conclusion only after verifying server-side permissions. Likewise, an API-key-like string requires owner verification before classifying as an exposed credential.

Prioritization should consider reachability, data, privileges, impact, exploitability, and bundle distribution scope. A flaw in a shared bundle loaded across all pages may carry broader impact than one in a narrowly scoped route.

## 13. Comprehensive example: reviewing customer portal JavaScript

Suppose a customer portal has a main bundle, an admin chunk, an analytics script, a support widget, a service worker, and backend APIs.

During a controlled review, the team records:

| Observation | Question to verify | Handling direction |
|---|---|---|
| Public bundle source map is accessible | Does it contain `sourcesContent`, comments, or unintended internal paths? | Confirm publication policy; move maps to private debug store if needed |
| Bundle contains `/admin/reports` route | Does the server enforce roles and permissions on each report? | Inspect server authorization and test with test accounts |
| Runtime config contains API base URL | Does the hostname match environment and expose internal endpoints? | Normalize config and remove values unneeded publicly |
| Third-party analytics script | What data is sent and does it contain session info or personal data? | Restrict data fields, consent, and script sources |
| API data inserted into `innerHTML` | Is data contextually sanitized before rendering? | Use text rendering or a maintained sanitizer |
| Service worker caches responses | Are personal responses or post-logout data cached? | Review cache policy, purge caches, and handle sessions |

The team does not conclude vulnerabilities solely from the presence of routes, source maps, or libraries. Each item is tied to an asset, evidence, and owner; runtime checks use test accounts, synthetic data, and read-only operations. Post-remediation, the team re-verifies bundle hashes, distribution configs, and behavior in the approved environment.

## 14. Monitoring JavaScript asset changes

JavaScript assets change frequently with every release, dependency update, tag manager change, or vendor swap. Maintain inventory updates to spot unexpected changes.

Events to monitor:

- New bundles or chunks added, removed, or changing hashes.
- New scripts loaded from uncataloged hostnames.
- Source maps becoming public or changing access status.
- Changing dependencies or library versions.
- Changes to CSP, SRI, import maps, or runtime configs.
- Third-party scripts added or vendors switched.
- Changes to service workers, cache scopes, or update rules.
- Changes to endpoints, hostnames, or data sent to third parties.
- Debug modes or sensitive feature flags appearing in production.

Manifests, bundle hashes, script lists, and CSPs can be automatically compared across releases. Alerts should separate approved changes from un-ticketed or unowned changes. A changed hash does not by itself prove compromise; it is a signal to reconcile against releases and build sources.

Trackable metrics include:

- Number of active JavaScript assets without an owner.
- Number of unapproved new script hostnames.
- Percentage of production bundles with traceable hashes and build sources.
- Number of source maps public outside policy.
- Number of outdated dependencies or unresolved security advisories.
- Number of confirmed secret or sensitive data findings in bundles.
- Percentage of third-party scripts with documented purpose, owner, and data scope.
- Time from anomalous bundle change to verification.

## 15. Common misconceptions

- **"Minified JavaScript is unreadable."** Minification obscures readability yet does not protect secrets; bundles can still be downloaded and analyzed.
- **"No source map means it cannot be reviewed."** Bundled code can still be inspected, though tracing back to source is harder.
- **"Hidden routes cannot be called by users."** The client is not an authorization boundary. Servers must enforce permissions on every request.
- **"Every API key in a bundle is a secret."** Distinguish public identifiers from privileged credentials; owners must verify actual permissions.
- **"Scripts from reputable vendors need no review."** Third-party scripts running in-page can access the DOM and data the page handles.
- **"CSP solves all JavaScript risks."** CSP is a mitigation layer; it does not replace safe DOM handling, server authorization controls, or dependency management.
- **"A hashed URL proves content is safe."** Hashes identify content; they do not prove content is bug-free or benign.
- **"One crawl is enough."** Dynamic chunks, varied routes, consent states, and service workers change the loaded asset set.
- **"Finding an endpoint proves a vulnerability."** Server-side permissions, data, and behavior must be verified before concluding.

## 16. JavaScript asset review checklist

- [ ] Scope of domains, routes, environments, and operational limits is approved?
- [ ] Entry bundles, dynamic chunks, vendor bundles, workers, and runtime configs are discovered?
- [ ] Each asset has URL, hostname, type, hash, initiator, environment, and owner?
- [ ] First-party and third-party code are distinguished using verifiable ownership sources?
- [ ] Source maps are evaluated against publication policy and actual contents?
- [ ] Endpoints, hostnames, debug configs, feature flags, and sensitive data are reviewed?
- [ ] All critical authorization decisions are verified to be enforced server-side?
- [ ] Token storage, logging, analytics, and data sent to external scripts are reviewed?
- [ ] DOM sinks, `postMessage`, redirects, and URL handling are checked?
- [ ] Dependencies, versions, lockfiles, SRI, and CSP are reconciled?
- [ ] Service workers and caches cannot retain unexpected personal data or stale code?
- [ ] Findings have clear evidence, certainty level, owner, and recommendations?
- [ ] Verification used test accounts/data and respected scope limits?
- [ ] Post-remediation bundles, hashes, and relevant distribution points were re-checked?

## Conclusion

JavaScript asset review clarifies what an application delivers to the browser, which services client code connects to, and how data, sessions, and permissions are handled in the interface. Through controlled discovery, inventorying by URL and hash, reviewing bundles, source maps, dependencies, third-party scripts, and DOM logic, and verifying security decisions server-side, teams can uncover missed assets, reduce data exposure risks, and track changes across the web application's attack surface.
