# Reviewing Third-Party Scripts and Sources

Third-party scripts are JavaScript code loaded from external vendors, CDNs, tag managers, analytics, chat widgets, A/B testing platforms, or other external services. When embedded directly into a page, the script typically executes within the application page's JavaScript context. It can read the DOM accessible to the current user, observe form inputs, alter the UI, and send requests from the browser. Therefore, adding an external script also means granting partial execution privileges to the provider of that code.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Content Security Policy** chapter and focuses on reviewing third-party script sources and the resource origins a page trusts. The goal is to know precisely what code is loaded, who owns it, what permissions it requires, how to verify its contents, and how to limit impact if a source is altered or compromised. CSP helps govern script sources and certain connections/resources; it does not turn third-party scripts into isolated code. You must combine inventorying, supply chain review, integrity pinning, narrow policies, testing, and a revocation process.

## 1. Why Do Third-Party Scripts Need Review?

An external script can be added to an application with just one `<script>` tag or a short loader snippet. Yet when the browser downloads and executes that script, the code can run with the privileges of the embedding page:

- Read and modify DOM content accessible to JavaScript.
- Read form values, page content, and data held in JavaScript memory.
- Attach event listeners to observe user interactions.
- Send requests to origins permitted by the browser and CSP.
- Call application APIs using the current session according to browser cookie/credential rules.
- Load additional scripts or modules if loader logic allows it.
- Modify links, forms, displayed content, or navigation flows.

HttpOnly cookies cannot be read directly via JavaScript, yet a script running in the page can still issue same-origin requests to which the browser automatically attaches cookies per credential policies. Therefore, never place long-lived secrets in the frontend and do not treat HttpOnly as a way to isolate third-party scripts.

Risk does not come only from malicious intent by a vendor. A script source may have its admin account compromised, suffer build-pipeline tampering, experience CDN content alteration, fall victim to dependency poisoning, or accidentally ship buggy code. If an application automatically loads the latest version from a stable URL, content can change without any edits to the application's source code.

## 2. Building a Complete Inventory of Script Sources

A team cannot review sources it does not know exist. Start with a multi-layer inventory:

- HTML templates and shared layouts.
- JavaScript entry points, module imports, and dynamic imports.
- Tag managers and containers capable of injecting scripts after page load.
- Analytics, marketing pixels, chat, support widgets, consent managers, and A/B testing tools.
- CDNs, script hosts, font/widget providers, and embedded SDKs.
- Packages bundled from npm or other package managers.
- Scripts added by plugins, CMSs, extensions, or tenant configuration.
- Inline scripts, event handlers, and scripts created via DOM APIs.
- Web workers, service workers, and scripts inside iframes if relevant to content flows.

Combine inspections of source repositories, dependency manifests/lockfiles, build artifacts, HTML responses, and browser network activity. Browser DevTools helps uncover dynamically loaded scripts that `grep` in source code misses. Check login, checkout, upload, admin, preview, and error pages as well; different pages may load different sources.

### 2.1. Inventory Template

| Field | Details to Record |
|---|---|
| Script/source | Vendor name, package, or capability. |
| URL/host | Specific origin, path, and version loaded. |
| Internal owner | Team responsible for business and technical ownership. |
| Business purpose | Why the script is needed and which pages use it. |
| Data access | Which DOM elements, forms, or data the script can see. |
| Network access | Which APIs, endpoints, and origins the script needs to contact. |
| Loading method | Static script, tag manager, dynamic import, bundle, or iframe. |
| Version/integrity | Version pin, SRI hash, package lock, or provenance. |
| CSP directives | `script-src`, `connect-src`, `img-src`, `frame-src`, and related directives. |
| Update process | Who approves updates, cadence, and rollback procedure. |
| Review date | Last review date and next scheduled review date. |
| Risk/decision | Residual risk, mitigations, and risk-accepting owner. |

Do not record only a domain name. One host may serve multiple products, tenants, or distinct content; identify the exact URL, package/version, and update mechanism. Any source lacking an owner or business purpose should be considered for removal.

## 3. Evaluating the Privileges a Script Actually Receives

A third-party script embedded directly via a `<script>` tag does not run in a separate sandbox. It executes within the document's realm and can typically access the DOM, unprotected storage, global JavaScript objects, and APIs exposed by the page. A CSP host allowlist only decides which sources are permitted to load scripts; it does not restrict a script from an allowed source to reading only part of the DOM.

Before approving, answer:

1. Is the script loaded on every page or only on routes needing the feature?
2. Does it run on pages containing personal data, payments, profiles, or admin controls?
3. Which fields, forms, or DOM nodes does it read?
4. Which origins does it send data to, and for what purpose?
5. Does it dynamically load additional scripts, workers, or iframes?
6. Does it write to cookies, `localStorage`, `sessionStorage`, or `IndexedDB`?
7. Can it alter form actions, links, navigation, or security-critical content?
8. Can it be replaced with a server-to-server API, an internal library, or a sandboxed iframe?

An analytics script placed on a login page might observe usernames or login state if deployed carelessly. A chat widget on an admin page can see data currently viewed by an operator. Scoping scripts to the exact routes and moments needed reduces exposed data.

## 4. Verifying the Vendor and Supply Chain

Reviewing does not stop at identifying the domain. Assess the vendor and how code is released:

- Does the vendor have a clear legal identity, support channels, and a security disclosure process?
- Is there documentation on collected data, purpose, retention, and subprocessors?
- Is there a commitment to notify customers upon incidents or script changes?
- Do tag manager/CDN admin accounts enforce MFA, RBAC, and auditing?
- Who has permission to publish scripts and modify production containers?
- Are versioned releases, changelogs, checksums, signatures, or provenance provided?
- Is the package actively maintained with security advisories and a support policy?
- Can versions be pinned and rolled back quickly?
- Is there an incident procedure if the vendor domain or account is compromised?

For bundled packages, inspect transitive dependencies, package lifecycle scripts, lockfiles, source registries, and build pipelines. Use lockfiles for reproducible builds; SBOMs and provenance help trace which packages entered an artifact. They do not prove code is safe on their own, but they enable rapid tracing and response when advisories or package compromises occur.

Do not install a package just because its name resembles a popular package. Verify package name, maintainer, repository, release history, and registry source; watch out for typosquatting, dependency confusion, and package takeovers.

## 5. Version Pinning and Subresource Integrity

When loading static scripts from a CDN, avoid referencing URLs whose content changes unpredictably, such as `latest` or unversioned paths. Pinning a specific version makes updates a reviewable change. For supported static resources, Subresource Integrity (SRI) lets the browser verify that downloaded content matches a declared hash.

Example:

~~~html
<script
  src="https://cdn.vendor.example/widget/4.2.1/widget.min.js"
  integrity="sha384-REPLACE_WITH_VERIFIED_BASE64_DIGEST"
  crossorigin="anonymous"></script>
~~~

The digest in the example is a placeholder. During implementation, compute the hash from the exact artifact obtained via a trusted release channel, verify the version, and store the hash in source control. Do not simply compute a hash from a file just downloaded from an untrusted URL and treat that as independent verification.

For cross-origin resources, the script-serving server must return appropriate CORS headers for the browser to perform SRI verification; `crossorigin="anonymous"` is typically used here. If CORS configuration or the digest mismatches, the browser blocks the resource. Test this in staging before release.

### 5.1. What Does SRI Protect Against and What Does It Not?

SRI is well suited for versioned static files with stable content. It detects when a CDN or network path returns bytes differing from the pinned digest. However, SRI does not:

- Review the logic of the pinned script; malicious code can still be hashed and mistakenly approved.
- Automatically protect scripts dynamically loaded by another script if those resources lack appropriate integrity policies.
- Protect APIs or data that a legitimate script is permitted to access.
- Replace CSP, authorization, or supply chain controls.
- Handle frequent updates if the team lacks a workflow for updating digests.

When a vendor releases a patch, the version and hash must be updated via pull request/review, tested, and released in a controlled manner. Never strip the `integrity` attribute merely to work around a script loading error; doing so removes a verification layer without addressing the root cause.

### 5.2. Is Self-Hosting Always Safer?

Self-hosting a reviewed, pinned script reduces runtime reliance on a vendor's CDN and improves control over caching and integrity. However, it shifts responsibility for security updates, provenance, and patching onto the application operations team. Copying a file once and never updating it can leave vulnerable versions in production longer.

Deciding whether to self-host or load from a vendor should weigh:

- Ability to verify artifacts and apply timely updates.
- Privacy, network egress, and data residency requirements.
- Release cadence and testing processes.
- Cache invalidation and rollback mechanisms.
- Risk that a vendor could alter content at runtime.

Whichever option is chosen, the version, origin, and owner must be clear.

## 6. Using CSP to Restrict Script Sources

CSP is delivered via an HTTP response header and enforced by the browser. The `script-src` directive controls script sources; `script-src-elem` applies to script elements; `script-src-attr` controls inline event handlers in supporting browsers. When specialized directives are omitted, `script-src` or `default-src` acts as fallback per CSP rules.

Illustrative policy example:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  script-src 'self' https://static.vendor.example;
  script-src-attr 'none';
  connect-src 'self' https://api.example;
  img-src 'self' data: https://images.vendor.example;
  frame-src https://player.vendor.example;
  frame-ancestors 'self';
  form-action 'self'
~~~

This example must be tailored to your application. Add only the hosts truly needed for each resource type; do not add a domain to `script-src` just because the application uses images or APIs from that domain. `connect-src`, `img-src`, and `frame-src` serve different purposes. Avoid broad wildcards such as `https:` or `*.example` to skip source inventorying.

### 6.1. A Host Allowlist Is Not a Sandbox

When a host is allowed in `script-src`, the browser can load scripts from that host under the policy. If the host serves diverse content or permits user-controlled uploads, trusting the entire host significantly widens the scope. A specific path can narrow the policy, but you must understand how browsers handle host-source path matching, redirects, and implementation differences.

Prefer sources with stable hosts/paths that serve only controlled artifacts. Avoid allowing shared domains where multiple tenants can publish arbitrary scripts. Do not assume CORS blocks embedded scripts: CORS and CSP are different mechanisms; CORS primarily governs response reading in certain contexts, whereas `<script>` elements load cross-origin resources under separate rules.

## 7. Nonces, Hashes, and `strict-dynamic`

Nonces and hashes can restrict which inline scripts are allowed to run:

- A nonce is a cryptographic random value generated per response; the matching value appears in the CSP header and on application-controlled script elements.
- A hash permits specific inline content whose digest matches the policy.
- `strict-dynamic` in CSP3 allows trust from a nonce/hash-trusted script to propagate to scripts it creates or loads per directive rules.

Example policy with nonce:

~~~http
Content-Security-Policy:
  script-src 'nonce-{RANDOM_PER_RESPONSE}' 'strict-dynamic' 'self' https://static.vendor.example;
  object-src 'none';
  base-uri 'self';
  script-src-attr 'none'
~~~

The placeholder must be replaced with a fresh, unpredictable nonce per response. Never use a static nonce in source code or share one value across all users. Attach nonces only to application-controlled scripts; never grant nonces to user-submitted markup or scripts.

When browsers support CSP3 `strict-dynamic`, host/source expressions such as `'self'` and host allowlists may be ignored for script loads governed by trust propagation; they primarily act as fallbacks for older browsers. Therefore, understand compatibility behavior and test on target browsers. A loader trusted via nonce can load subsequent scripts; if that loader accepts URLs from untrusted input, trust propagation can widen into a dangerous code-loading path.

Do not add `strict-dynamic` just to shorten a policy. Review loaders, URL selection, and all dynamic script creation; prefer mapping from logical keys to fixed URLs. If dynamic loaders are not needed, keep the policy simpler.

## 8. Reviewing Tag Managers and Dynamic Loaders

Tag managers can add or modify scripts without deploying the application. This is a channel for changing production code and requires governance equivalent to software releases:

- Only a small group has permission to publish containers.
- Enable MFA, environment-scoped permissions, and revoke unused accounts.
- Enable audit/version history and require review before publishing.
- Separate staging and production containers.
- Restrict custom HTML tags and arbitrary scripts.
- Maintain a register of tags, triggers, variables, and vendor destinations.
- Audit who can alter triggers so scripts run on sensitive pages.
- Establish container rollback procedures and incident playbooks for account compromise.

For custom dynamic loaders, inspect every input producing script URLs: API responses, configuration endpoints, query parameters, data attributes, `localStorage`, or remote manifests. Never allow a server to return an arbitrary URL that a loader passes straight into `document.createElement("script")`. Use an allowlist of logical keys mapped to fixed URLs; validate schemas and manifest signatures/versions if the architecture requires remote updates.

## 9. Scoping Script Loading by Route

Do not load every third-party script on every page. A script needed only on a customer support page should not load on login, checkout, or admin pages without clear justification.

Measures:

- Import SDKs only within the component or route that needs them.
- Do not place every script in the global layout if only one feature uses it.
- Suppress scripts prior to user consent if required by consent policies.
- Do not load marketing/analytics scripts on forms or pages holding sensitive data without approved justification.
- Use server-side integrations when code does not need to execute in the browser.
- Isolate admin apps or sensitive areas from unnecessary tag managers.

Lazy loading reduces load times and page scope, but does not create a sandbox. Once loaded, the script still holds document privileges. Verify loading timing, consent conditions, and whether a script could load before policies or consent state are ready.

## 10. Distinguishing Directly Embedded Scripts from Iframes

If a widget must run vendor-controlled code, an iframe on a separate origin can provide a stronger isolation boundary than directly embedding a script. Sandboxed iframes allow granting selective capabilities; `frame-src` restricts frame sources and `frame-ancestors` restricts which sites can embed the current page.

When using iframes:

- Use a separate origin that does not share cookies or credentials with the main application.
- Enable `sandbox` with least privilege; add `allow-scripts`, `allow-forms`, or other capabilities only when needed.
- Do not combine `allow-scripts` and `allow-same-origin` carelessly; this combination can severely weaken isolation when the frame shares an origin with the parent.
- Use `postMessage` with strict checks on `event.origin`, `event.source`, and message schemas.
- Do not pass tokens, profile data, or broad privileges into frames unless necessary.
- Set a dedicated CSP for the frame's content.

Iframes are not a silver bullet. Granting too many sandbox flags or passing sensitive data over `postMessage` can defeat the boundary. However, for independent third-party UI widgets, a separate-origin iframe is generally easier to govern than handing main-page DOM privileges directly to a script.

## 11. Controlling Related Resource Sources

Third-party scripts can load or communicate with many resource types. Review each directive individually instead of focusing solely on `script-src`:

| Resource / Activity | Typically Related CSP Directives | Review Question |
|---|---|---|
| Script elements and modules | `script-src`, `script-src-elem` | Are source/version and integrity verified? |
| Inline event handlers | `script-src`, `script-src-attr` | Can they be removed and `script-src-attr 'none'` enforced? |
| Fetch/XHR/WebSocket | `connect-src` | To which endpoints does the script send data? |
| Images/pixels | `img-src` | Are there tracking pixels or data-receiving endpoints? |
| Iframes | `frame-src` | Does frame content have a separate origin and sandbox? |
| Form submission | `form-action` | To which targets could a script alter a form action? |
| Workers | `worker-src` | Are there worker/`blob:` URLs or external workers? |
| Fonts/styles | `font-src`, `style-src` | Are external sources needed and can they be narrowed? |
| Object/embed | `object-src` | Can it be set to `'none'`? |

CSP is not complete data-loss prevention. An authorized script can still exfiltrate data through channels permitted by the policy; certain navigations or resource requests can also act as side channels. Therefore, minimize the data visible to scripts, govern origins and APIs, conduct privacy reviews, and use CSP as part of defense in depth.

## 12. Dependencies and Bundled Application Scripts

Not all third-party code is loaded from a CDN at runtime. Packages may be bundled directly into JavaScript artifacts. CSP usually only sees the bundle loaded from the application's origin and does not distinguish internal code from third-party packages inside it.

Therefore, review the build supply chain:

1. Inspect package manifests and lockfiles.
2. Verify package names, registries, maintainers, and repositories.
3. Audit direct/transitive dependencies and advisories.
4. Generate an SBOM for release artifacts.
5. Review package install scripts and build-time plugins.
6. Pin versions and reproduce builds from lockfiles.
7. Verify provenance/signatures where the ecosystem provides them.
8. Scan artifacts and review diffs when dependencies are upgraded.
9. Remove unused packages and unnecessary duplicate dependencies.

If a package loads runtime scripts from a separate URL, manage that URL as a third-party source. If a package is bundled, manage it via dependency inventory, lockfiles, SBOM, and the release process; do not expect CSP host allowlists to distinguish package code inside a bundle.

## 13. Source Maps, Debug Artifacts, and Release Information

Source maps aid debugging but can expose source code, build paths, module names, and internal structure if unintentionally made public. Check:

- Do production bundles publish source maps publicly?
- Do source maps include `sourcesContent` or internal source files?
- Should source maps be uploaded privately to error monitoring with restricted access instead?
- Are tokens, internal URLs, or build paths exposed in source maps?
- Does the CDN serve debug builds or unapproved files?

Source maps do not themselves create XSS and are not secrets if the source code is already public; the risk is exposing internal information or logic not meant to be public. Do not delete source maps mechanically if the system relies on them for debugging; manage access permissions, storage location, and retention appropriately.

## 14. CSP Report-Only and Monitoring Source Changes

Before enforcing a new policy, `Content-Security-Policy-Report-Only` can be deployed to observe which resources would be blocked. Report-Only does not block scripts; it only helps assess impact and detect uninventoried sources.

Process:

1. Enable a report-only policy with the intended narrow sources.
2. Collect violation reports long enough to cover real usage flows.
3. Classify legitimate sources, deprecated sources, unfamiliar sources, and sources added by dynamic loaders.
4. Verify the owner and business purpose of each source.
5. Remove redundant sources or tighten the policy.
6. Test in staging and switch to enforcing.
7. Monitor post-deployment reports and update the inventory upon approved changes.

The report endpoint requires rate limiting, size limits, and access controls. Reports may contain URLs, paths, or user-related details; do not store them indefinitely and do not expose raw reports to unauthorized users. Never add a host to the allowlist just to silence reports; investigate why the script was requested first.

## 15. Review Process Before Adding or Updating a Script

Any third-party script change should follow a workflow akin to production dependency changes:

1. **Request:** state the feature, owner, target pages, and why an internal solution is not used.
2. **Inventory:** record vendor, URL, version, package, loading method, and any sub-sources.
3. **Data review:** identify DOM, forms, APIs, and data the script can observe and transmit.
4. **Vendor review:** inspect security, privacy, publish permissions, release history, and incident notification terms.
5. **Technical review:** examine code/SDK, dependencies, dynamic loaders, redirects, workers, and iframes.
6. **CSP/SRI:** define required directives, version pinning, and integrity strategy.
7. **Isolation:** evaluate route scoping, separate origins, iframe sandboxing, or server-side integration.
8. **Testing:** verify CSP, SRI, network calls, browser behavior, consent, and behavior when the script is blocked.
9. **Approval:** record reviewer, owner, residual risks, and next review date.
10. **Deployment:** roll out with rollback capability, monitoring errors and CSP violations.

Never approve a script merely because the vendor is well-known or used by another team. Page context, displayed data, and privileges granted to the script can differ.

## 16. Responding When a Third-Party Source Is Compromised

If a vendor account, CDN, package, or tag manager is suspected of compromise:

- Pause or remove the affected source from pages via controlled release/configuration.
- Tighten CSP to block the untrusted host or loading path; remember to check dynamic loaders and caches.
- Roll back to a verified artifact/version, never to a build of unknown provenance.
- Purge CDN/service worker caches if they might retain the altered script.
- Identify affected routes, time windows, and user groups that loaded the script.
- Inspect network telemetry, CSP reports, application logs, and anomalous API calls.
- Assess which data the script could access; evaluate credential/session exposure per the threat model.
- Revoke or rotate secrets if there is evidence of exposure; never embed new secrets in the frontend.
- Coordinate with the vendor, incident response, privacy/legal, and issue notifications per applicable obligations.
- Preserve evidence and timelines in an access-restricted incident system.

Simply deleting a `<script>` tag from a template may be insufficient if a tag manager, service worker, cache, or another loader still loads it. Verify actual network requests after containment.

## 17. Testing Third-Party Scripts and CSP

Testing should verify both policy and runtime behavior:

| Category | Test Case | Expected Result |
|---|---|---|
| Inventory | Open key routes and flows, observe network script requests | Every source has an owner and purpose; unknown sources are investigated. |
| CSP allowlist | Script from a disallowed host | Browser blocks it under the enforcing policy. |
| CSP directives | Scripts, images, frames, and connections from distinct sources | Only the corresponding directive permits the exact required source. |
| SRI | Artifact matching digest and modified artifact | Matching artifact loads; integrity-mismatched artifact is blocked. |
| CORS/SRI | Cross-origin script missing appropriate CORS response | Browser rejects the SRI resource as expected. |
| Nonce | Valid nonce, missing nonce, old nonce, or static nonce | Only scripts with valid per-response nonces are allowed. |
| Dynamic loader | Loader receives unknown key or unlisted URL | Does not create a script element for the disallowed source. |
| Tag manager | User without publish rights tries modifying container | Denied; change attempt is audited. |
| Route scope | Script needed on only one page | Does not load on login, payment, or admin unless approved. |
| Iframe isolation | Widget attempts to access parent DOM/cookies or send wrong-origin messages | Sandbox/origin boundary prevents action; parent rejects invalid messages. |
| Consent | Tracking script before and after consent state | Loads only per policy and consent state. |
| Network egress | Script sends requests to a disallowed origin | CSP blocks under governed directives; telemetry records it. |
| Dependency update | Upgrade package/version and update lockfile | SBOM, scans, tests, and review are updated. |
| Report-Only | New source appears in violation reports | Assigned to owner for investigation; reports bounded and protected. |
| Incident drill | Block compromised source and purge caches | No further requests load that source on tested routes. |

Test on target browsers and environments with production-like proxies/CDNs. CSP Report-Only does not prove a resource was blocked; verify the enforcing policy. Nor does the Network tab replace build-artifact inventorying, because packages may already be bundled.

## 18. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Reviewing only domains, not scripts/versions | Unknown how actual artifacts or content changed. | Pin versions, inventory URLs, and verify artifacts. |
| Allowing wildcard CDNs or shared hosts | Trusting too much content on the same origin. | Use narrow sources, stable hosts/paths, and SRI when suitable. |
| Thinking CSP host allowlist sandboxes scripts | Scripts still run with document privileges. | Minimize data exposure; use separate-origin iframes when isolation is needed. |
| Using `latest`/unversioned URLs | Content can change outside application releases. | Pin versions and maintain an update workflow. |
| Trusting SRI to replace code review | Malicious code can be mistakenly pinned; dynamic loaders can fetch other code. | Combine provenance, review, CSP, and SRI. |
| Removing SRI when digests fail | Loses integrity protection without finding root cause. | Verify artifact/version and update digest via review. |
| Granting broad tag manager publish rights | One account can inject production code across many pages. | MFA, RBAC, auditing, approval, and rollback. |
| Loading vendor scripts on all routes | Expands exposed data and privileges. | Load only on required routes. |
| Using a static nonce | Attackers can reuse known nonces. | Generate random nonces per response. |
| Using `strict-dynamic` without reviewing loaders | Trusted scripts can load arbitrary additional sources. | Restrict loader URLs with an allowlist and test. |
| Relying solely on CSP Report-Only | Report-Only does not block resources. | Transition to enforcing after triage and testing. |
| Forgetting bundled scripts | CSP does not reveal which packages sit inside a bundle. | Review lockfiles, SBOMs, and build pipelines. |

## 19. Design and Review Checklist

1. Are all static, dynamic, inline, tag-manager, and bundled script sources inventoried?
2. Does every source have a business purpose, owner, version, URL, and review date?
3. Does the script truly need to run in the main document, or can a server-side integration or sandboxed iframe be used?
4. Have the DOM, forms, storage, and sensitive data accessible to the script been identified?
5. Do vendors, publish accounts, registries, CDNs, and build pipelines have security controls and auditing?
6. Are versions pinned, with artifact provenance and SRI where applicable?
7. Do CSP `script-src`/`script-src-elem` have narrow sources, and is `script-src-attr` restricted?
8. Are `connect-src`, `img-src`, `frame-src`, `worker-src`, and `form-action` reviewed individually?
9. Are nonces random per response; if `strict-dynamic` is used, are loaders secure and compatibility-tested?
10. Does the tag manager enforce MFA, RBAC, staging, approvals, auditing, and rollback?
11. Are scripts loaded only on required routes and in compliance with consent policies?
12. Are dependency inventories, lockfiles, SBOMs, and source maps properly managed?
13. Do CSP Report-Only and enforcing tests cover critical browsers and routes?
14. Is there a procedure to remove sources, purge caches, investigate, and rotate credentials if a source is compromised?
15. Is there an owner and periodic review schedule for every third-party script?

Reviewing third-party scripts means governing the supply chain and execution privileges in the browser. Know precisely which scripts load, who owns them, what data they see, and where they can send data. Pin versions, verify artifacts with SRI where appropriate, restrict sources with CSP, narrow route scope, and use separate-origin iframes for widgets needing isolation. CSP does not sandbox permitted scripts; therefore, inventorying, vendor reviews, update controls, runtime testing, and revocation procedures must be maintained throughout the integration lifecycle.
