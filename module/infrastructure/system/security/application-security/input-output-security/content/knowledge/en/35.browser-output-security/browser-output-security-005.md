# Referrers and source maps can leak data

Browsers send substantial metadata when loading pages, navigating, or fetching resources. Two frequently overlooked sources of leakage are **referrers** and **source maps**. A referrer can inform a destination website or third-party service which page led the user to the current request; if the source URL contains sensitive query parameters, part of that information may be transmitted externally. Source maps help debug bundled/minified JavaScript, but publicly exposed map files can reveal original source code, project structure, filenames, comments, and internal information the development team never intended to publish.

**Referrers and source maps can leak data** is an issue that must be addressed across URL design, HTTP response headers, frontend builds, and release pipelines. Choose an appropriate `Referrer-Policy`, avoid placing secrets in URLs, audit every request sent to external origins, and manage source maps as internal artifacts. Never rely on JavaScript minification or the absence of a direct link to a `.map` file to conclude that content is protected.

## 1. What is a referrer and what data can be sent?

When a browser performs navigation or requests a resource, it may send the HTTP `Referer` request header to indicate the URL of the document that initiated the request. The header name is spelled `Referer` due to HTTP history; the controlling policy is called `Referrer-Policy`.

Referrers can appear in:

- Navigation requests from one page to another.
- Requests to load images, scripts, stylesheets, fonts, or other resources.
- Cross-origin or same-origin `fetch()`/XHR requests, depending on policy and API.
- Requests initiated by links, forms, or embedded content.
- `document.referrer` in the target document, reflecting the referrer provided by the browser to that page.

The referrer value is normally the source document's URL, though browsers strip userinfo and fragments before sending. A fragment starting with `#` is not sent in `Referer`; however, the path and query string may be sent depending on policy. Consequently, URLs like `/reset?token=...` or `/account?email=...` can leak data if subsequent requests send the full URL as the referrer.

### 1.1. Where can referrers go?

Referrers are not sent only back to the application's own server. When a page loads images, scripts, analytics, fonts, or links from another domain, the browser may send the referrer to that domain. Recipients can record the source URL in access logs, analytics, or their observability systems.

For example, an internal page has the URL:

```text
https://app.example.test/invite/accept?invite_token=SECRET_VALUE
```

If the page loads a resource from `https://analytics.vendor.test`, a policy that permits sending the full URL cross-origin can cause the query string to appear in the `Referer` of the request to the vendor. Even though fragments are not sent, query parameters can still leak.

### 1.2. Do not put secrets in URLs

The most important control is never using URLs to carry passwords, access tokens, session secrets, high-privilege reset tokens, or unnecessary personal data. URLs can end up in browser history, bookmarks, screenshots, analytics, server logs, proxy logs, and referrers.

For account reset or verification flows where a token must appear in a URL for the user to open a link, design the token to be single-use, short-lived, scoped to a narrow audience/action, without broad privileges, and immediately exchanged for server-side state upon verification. After processing, redirect the user to a clean URL without the token, and set a strict referrer policy on sensitive pages.

## 2. `Referrer-Policy` controls referrer transmission

`Referrer-Policy` specifies how much source URL information the browser is allowed to send in requests initiated from a document. Servers can set the policy via HTTP response headers; HTML can also set it via a `meta` tag or the `referrerpolicy` attribute on certain elements/APIs.

Common policies:

| Policy | Same-origin | Cross-origin | HTTPS to HTTP |
|---|---|---|---|
| `no-referrer` | Not sent | Not sent | Not sent |
| `same-origin` | Sends full URL (excluding fragment/userinfo) | Not sent | Not sent |
| `origin` | Sends origin only | Sends origin only | Still sends origin |
| `strict-origin` | Sends origin only | Sends origin only | Not sent |
| `origin-when-cross-origin` | Sends full URL | Sends origin only | Sends origin only |
| `strict-origin-when-cross-origin` | Sends full URL | Sends origin only | Not sent |
| `no-referrer-when-downgrade` | Sends full URL | Sends full URL | Not sent |
| `unsafe-url` | Sends full URL | Sends full URL | Sends full URL |

In modern browsers, `strict-origin-when-cross-origin` is a common default when a website does not specify another policy. However, do not rely on an implicit default: browsers, embedded WebViews, request contexts, and configurations can differ. Set the policy explicitly according to the application's privacy requirements.

### 2.1. Choosing a policy based on sensitivity

- `no-referrer`: suitable when no request should ever receive source page information.
- `same-origin`: retains detailed referrers within the same origin while sending nothing to other origins.
- `strict-origin-when-cross-origin`: sends the full URL for same-origin requests, sends only the origin for cross-origin requests, and sends nothing on HTTPS-to-HTTP downgrades. This is a common balanced choice.
- `strict-origin`: sends only the origin even on same-origin requests; useful when avoiding path/query exposure even internally.
- Avoid `unsafe-url` for applications with URLs containing identifiers or sensitive queries, as it can send full URLs to external origins and on downgrades.

If the application has pages with tokens in queries, admin pages, personal data, or URLs containing sensitive search terms, consider `no-referrer` or `same-origin` on those routes while removing secrets from URLs altogether.

### 2.2. Setting the policy via HTTP response headers

Setting the policy at the server/CDN is generally the easiest way to manage and enforce it consistently across documents:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For sensitive pages that must avoid sending referrers:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`Cache-Control: no-store` is an example for responses with sensitive content; it does not replace `Referrer-Policy` and does not erase data already stored elsewhere. Configure the header at the reverse proxy, web server, or framework response middleware so every HTML response path applies it, including error responses or redirects where appropriate.

### 2.3. Setting the policy via HTML meta

If response headers cannot be configured, it can be placed in the document `head` before elements that load resources:

```html
<meta name="referrer" content="strict-origin-when-cross-origin">
```

HTTP response headers are generally a better place to manage policy because the browser receives them before parsing HTML. Do not allow a third-party script or late markup to decide the policy for the whole page.

### 2.4. Overriding per link or request

Certain elements support the `referrerpolicy` attribute; for example:

```html
<a href="https://partner.example.test/help"
   referrerpolicy="no-referrer">
  Open partner documentation
</a>
```

With the Fetch API:

```ts
const response = await fetch('https://api.partner.example.test/status', {
  method: 'GET',
  referrerPolicy: 'no-referrer'
});
```

The attribute/API value applies only to that specific request. It does not replace the overall policy for other requests initiated by the document. Verify browser support and element/API behavior before relying on overrides.

### 2.5. `rel="noreferrer"` for links

If a link does not need to send a referrer, you can use:

```html
<a href="https://external.example.test/" rel="noreferrer">
  Open external website
</a>
```

`noreferrer` instructs the browser not to send a referrer for that navigation. When opening links in a new tab, also evaluate opener behavior; modern browsers provide `noopener` protection in many `target="_blank"` cases, though explicitly declaring `rel="noopener noreferrer"` expresses compatibility intent clearly.

## 3. Referrers, redirects, and third-party resources

The source page's policy affects referrers sent in requests initiated by that page. Therefore, review not only navigation links but also third-party resources.

### 3.1. Analytics, pixels, and external scripts

Analytics scripts, advertising pixels, fonts, image beacons, or third-party widgets can receive referrers. If they run on pages with sensitive paths/queries, URLs can be transmitted to providers. Audit the list of third-party origins, identify which resources are genuinely needed, and apply a sufficiently strict policy.

Do not assume a third-party script receives data only through its JavaScript API. The browser may send automatic requests with `Referer`, applicable cookies, and other network metadata. CSP can restrict where resources are loaded from, but it does not replace minimizing data in referrers.

### 3.2. Redirects do not automatically erase sensitive data

Redirecting from a URL containing a token to a clean URL may shorten how long the token appears in the address bar, but the initial request, logs, browser history, or observability systems may already have recorded the original URL. If the redirect response or an intermediate page loads resources, control the referrer policy at every step.

A better design is verifying the token immediately at the endpoint, invalidating the token after use, establishing a secure session/state, and transitioning to a secret-free URL. Do not rely on a single redirect to scrub everywhere the URL may have been recorded.

### 3.3. Referrer is not a CSRF token

The `Referer` and `Origin` headers can be used as signals in certain request checks, but they are not authentication secrets. Non-browser clients can forge headers; proxies may strip them; privacy policies may truncate or omit them. Do not use `Referer` as the sole proof for authentication, authorization, or CSRF defense.

## 4. What is a source map?

Frontend builds commonly bundle, transpile, tree-shake, and minify JavaScript/CSS so browsers load them faster. A source map is a metadata file mapping positions in built files back to original source files and positions, enabling debuggers to display original code while running a production bundle.

A JavaScript bundle may include a directive pointing to its source map:

```js
//# sourceMappingURL=app.8f31c2.js.map
```

A `.map` file is typically JSON containing fields such as `version`, `file`, `sourceRoot`, `sources`, `names`, and `mappings`; depending on build tools, it may also include `sourcesContent` containing the original source file contents.

### 4.1. What can a source map reveal?

A publicly accessible source map can expose:

- Original source code prior to minification/transpilation, including function names, variable names, and module structure.
- Internal comments, TODOs, feature flags, endpoints, or business logic not intended for public disclosure.
- Directory paths, repository names, package names, and workspace structure from `sources`/`sourceRoot`.
- Source file contents when `sourcesContent` is embedded.
- Symbol names or metadata that help attackers understand how the application works and locate weaknesses.

A source map does not create secrets on its own if the bundle contains no secrets; however, if source code or the bundle already contains API keys, tokens, or credentials, those values were already extractable from client artifacts. Never view hiding `.map` files as a way to protect secrets in the frontend.

### 4.2. `sourcesContent` and source paths

`sourcesContent` can hold the original contents of each source file. If this field is present in a public map, visitors can read the source without repository access. Even when `sourcesContent` is absent, `sources` and `mappings` still disclose filenames, module layout, and code locations.

Paths inside source maps can include usernames, build machine paths, project names, or monorepo layouts. Use stable, relative build paths without personal information or developer machine absolute paths. This reduces metadata leakage; it does not replace keeping source maps private.

### 4.3. Minification is not a security control

Minification/obfuscation makes code harder to read, but it does not prevent users from downloading and analyzing JavaScript. All logic, endpoints, public configuration, and data inside a bundle must be treated as public. Authorization and permission checks must live on the server.

If source maps are public, attackers can reconstruct the source more easily. Even without source maps, bundles can still be reverse-engineered. Never place private keys, client secrets, database credentials, or data the user is not authorized to see in frontend code.

## 5. Managing source maps in production

Source maps are very useful for debugging and error monitoring, so they do not necessarily have to be removed from the entire workflow. The safe approach is generating maps in the build pipeline, uploading them to an access-controlled observability system, and not publishing maps as public static assets unless there is a product reason.

### 5.1. Separate upload for error monitoring

A common workflow:

1. Build bundles and source maps from the same commit/build ID.
2. Upload maps to error monitoring or a private artifact store via an authenticated pipeline.
3. Attach release/version/debug IDs so the system maps stack traces to the exact bundle.
4. Do not copy `.map` files into public deployment directories or public CDNs.
5. Enforce role-based access control, audit downloads, and configure appropriate retention.
6. Test the production bundle and CDN to ensure maps cannot be fetched anonymously.

When production debugging is needed, the monitoring system can symbolicate stack traces using the privately uploaded maps. Browser users do not need permission to download source maps for the application to run normally.

### 5.2. Hidden source maps do not equal private source maps

Some build tools offer a hidden source map mode: `.map` files are still generated, while the bundle omits the `sourceMappingURL` comment pointing to them. This only removes the automatic reference inside the bundle; if `.map` files are still copied to a public directory or CDN, anyone who knows or guesses the URL can access them.

Therefore, enforce both checks:

- Public bundles do not contain `sourceMappingURL` comments if policy requires hiding maps.
- Deployed artifacts do not include `.map` files on public origins/CDNs.

Do not rely on hard-to-guess URLs, hashed filenames, or `robots.txt` to protect map files. If a source map has been exposed publicly, treat it as a disclosure and follow the appropriate incident process.

### 5.3. When source maps must be public

Some products intentionally publish source maps for community or debugging support. In those cases:

- Review source maps as part of the public release.
- Strip `sourcesContent` if full source distribution is not desired, recognizing that `mappings`/paths still expose metadata.
- Ensure source maps contain no secrets, private endpoints, or internal comments.
- Use stable `sources` paths free of usernames, build hosts, or sensitive paths.
- Ensure the published code is genuinely approved for public release with no licensing/IP restrictions.

Disabling `sourcesContent` does not render a source map harmless; mappings can still aid in reconstructing code structure. Decide on publication based on the threat model and product requirements.

## 6. Controls in the build and deploy pipeline

Source map management should be enforced automatically rather than relying solely on manual release checklists.

### 6.1. Separating public and private artifacts

Maintain two artifact groups:

| Artifact | Storage location | Access control |
|---|---|---|
| Public HTML/CSS/JS | CDN or static web origin | Application users |
| Production source maps | Error monitoring or private artifact store | Authorized developers/SREs |
| Source archive/repository | Source control/build artifact store | Role-authorized teams |
| Build manifest/SBOM | Release/security tooling systems | Operations and security teams per policy |

Do not let a deploy step sync the entire build directory to a public bucket if that directory contains `.map` files, debug dumps, or internal metadata files. Use an allowlist of artifacts permitted for publication.

### 6.2. Checking `sourceMappingURL` and map files

In CI/CD, verify:

- Whether public bundles contain `sourceMappingURL` comments.
- Whether `.map` files appear in public directories or manifests.
- Whether the CDN/origin serves `.map` files to anonymous requests.
- Whether source maps include `sourcesContent` and whether its contents are approved for distribution.
- Whether `sources`/`sourceRoot` contain absolute paths, usernames, hostnames, or internal project names.
- Whether bundles and source maps share the exact commit/release ID to prevent symbolication mismatches.

A filesystem check only verifies artifacts in the build directory; test actual URLs on the live deployment because CDNs can retain stale files or origins may have rewrite rules.

### 6.3. Do not put secrets in frontend artifacts

Framework environment variables with public prefixes are typically inlined into bundles at build time. Any value embedded in HTML/JS/CSS or source maps can be downloaded by users. Variable names like `SECRET`, `PRIVATE`, or `INTERNAL` provide no protection if the pipeline still embeds their values into client bundles.

Keep secrets in server-side configuration or a secret manager. The frontend should receive only minimal public configuration such as a public API base URL or public analytics ID by design. If a secret is accidentally published, rotate/revoke it; deleting source maps does not revoke an exposed secret.

## 7. Combining Referrer-Policy with CSP and other headers

`Referrer-Policy` governs URL data sent in referrers. Content Security Policy (CSP) restricts sources for scripts, styles, images, connections, and other resources. The two mechanisms complement one another:

- `Referrer-Policy` limits source information sent in the `Referer` header.
- CSP `script-src`, `img-src`, `connect-src`, and related directives limit where the browser can load from or send requests to.
- `Cache-Control` helps control caching of sensitive content, though it does not erase referrers already sent.
- `Permissions-Policy` and other headers address distinct capabilities and do not replace referrer policy.

Example response headers may include:

```http
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self' https://api.example.test
X-Content-Type-Options: nosniff
```

This is only a baseline example; actual CSP must match the application's resources, nonces/hashes, and required integrations. Do not copy this policy without verifying all scripts, APIs, and assets in use.

## 8. Testing referrer and source map leaks

Testing must cover both browser requests and deployed artifacts. A unit test checking header presence is insufficient to prove browsers do not transmit sensitive URLs.

### 8.1. Referrer test matrix

| Scenario | Policy/condition | Expected result |
|---|---|---|
| Same-origin navigation | `strict-origin-when-cross-origin` | Referrer includes full source URL without fragment/userinfo |
| Cross-origin navigation | `strict-origin-when-cross-origin` | Only origin is sent, no path/query |
| HTTPS to HTTP | `strict-origin-when-cross-origin` | No referrer sent |
| Sensitive page | `no-referrer` | No `Referer` header on initiated requests |
| Individual link | `rel="noreferrer"` | That navigation sends no referrer |
| Individual Fetch | `referrerPolicy: 'no-referrer'` | Fetch request sends no referrer |
| Third-party asset | Page with sensitive query | Vendor does not receive full path/query per policy |
| Redirect chain | Initial URL has token | Token does not appear on subsequent requests; token was consumed/revoked |

In browser automation, construct a source page with test paths/queries, trigger requests to another origin controlled by a test server, and inspect the `Referer` header on the receiving server. Never use real tokens or personal data in tests.

### 8.2. Source map test matrix

| Check | Expected result |
|---|---|
| Search `sourceMappingURL` in public JS | Absent if production policy requires hidden maps |
| List public deploy artifacts | No `.map` files if maps must remain private |
| Request `.map` URL directly on CDN/origin | Inaccessible without authorization |
| Inspect `sourcesContent` | Contains no source disallowed from public exposure |
| Inspect `sources` and `sourceRoot` | Leaks no absolute paths, usernames, or internal workspaces |
| Secret scanning on bundles and maps | No credentials/private keys/tokens; any exposed secret must be rotated |
| Error monitoring symbolication | Stack traces map to the matching release/build ID via private maps |
| Cache/CDN | No stale public maps remain after deployment or purge |

### 8.3. Example CI check for source maps

Shell pseudocode:

```sh
# Ensure public bundles do not reference source maps.
if grep -R -n 'sourceMappingURL=' dist/assets; then
  echo 'Unexpected sourceMappingURL in public assets' >&2
  exit 1
fi

# Ensure the public deploy directory contains no source maps.
if find dist/public -type f -name '*.map' | grep -q .; then
  echo 'Source maps must not be deployed publicly' >&2
  exit 1
fi
```

The paths `dist/assets` and `dist/public` are examples and must be replaced with the actual build output. If policy allows public maps, replace the prohibition check with review/secret scanning of map contents. Add post-deploy HTTP smoke tests against the CDN to catch stale artifacts or routing rules that leave maps accessible.

## 9. Common implementation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using `unsafe-url` site-wide | Full URLs can reach external origins and downgrades | Choose a strict policy like `strict-origin-when-cross-origin` or `no-referrer` per route |
| Putting tokens in query strings | Tokens enter history, logs, and referrers | Use single-use, short-lived token flows; scrub URL after verification |
| Relying solely on browser defaults | Policy may vary across environments/browsers | Set `Referrer-Policy` explicitly |
| Assuming fragments are sent in `Referer` | Misjudging what leaks | Remember browsers strip fragments/userinfo; still protect queries/paths |
| Hiding only the `sourceMappingURL` comment | `.map` files remain publicly reachable via direct URL | Do not deploy maps to public origins/CDNs |
| Disabling `sourcesContent` and assuming maps are safe | Mappings and source paths still disclose metadata | Keep maps private or review thoroughly if public |
| Minifying to protect source code | Bundles can still be reverse-engineered | Never place secrets or authorization logic on the client |
| Uploading maps to error monitoring while leaving maps in public deploy | Users can still download maps from the CDN | Separate artifacts and verify deployments |
| Checking only the build folder | CDNs may retain old map files | Run post-deploy URL smoke tests and purge cache |
| Not rotating secrets after disclosure | Exposed credentials remain usable | Revoke/rotate and investigate access scope |

## 10. Implementation checklist

- [ ] Do not place passwords, tokens, session secrets, or sensitive personal data in URLs.
- [ ] Set `Referrer-Policy` explicitly in HTTP response headers.
- [ ] Select policies per route; consider `no-referrer` or `same-origin` for sensitive pages.
- [ ] Do not use `unsafe-url` without an evaluated justification.
- [ ] Control referrers on individual links and Fetch requests when needed.
- [ ] Audit third-party scripts, analytics, pixels, fonts, and resource requests.
- [ ] Do not use `Referer` as a credential or sole proof of authorization/CSRF.
- [ ] Generate source maps during builds, but store them in a private artifact store/error monitoring if not meant to be public.
- [ ] Do not deploy `.map` files to public origins/CDNs; hidden source maps are only part of the control.
- [ ] Audit `sourceMappingURL`, `sourcesContent`, `sources`, and `sourceRoot`.
- [ ] Never embed secrets in frontend bundles; rotate/revoke if already published.
- [ ] Restrict access, audit usage, and set retention for private source maps.
- [ ] Run CI artifact checks and post-deploy smoke tests for `.map` URLs.
- [ ] Run browser tests verifying actual referrers across same-origin, cross-origin, downgrades, and redirects.
- [ ] Combine CSP, cache policies, and build/deploy controls per threat model.

Referrers and source maps represent two distinct leakage paths: referrers can transmit source URL paths/queries via browser requests, while source maps can expose source code and build metadata. Minimize sensitive data in URLs, set an appropriate `Referrer-Policy`, audit third-party requests, and keep production source maps in controlled private storage. Minification, hidden `sourceMappingURL` comments, or deleting a file from a build folder are not enough; verify deployed artifacts and live URLs after deployment.
