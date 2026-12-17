# Testing Client Routes and Production Bundles

Single-page applications (SPAs) typically navigate between screens using a client-side router. When users open a URL directly, reload a page, or follow a deep link, the web server must serve the application properly and the router must handle the route correctly. At the same time, JavaScript, CSS, and assets are built into a production bundle and shipped to the browser. These routes and bundles are part of the attack surface: they can receive untrusted data from paths, queries, fragments, public configuration, and APIs, and they can inadvertently expose source code, secret keys, or internal details.

Testing only in a development environment is insufficient. Dev servers typically include route fallbacks, source maps, verbose errors, and configurations that differ from production. Production bundles may be minified, chunk-split, lazy-loaded, or served from a CDN with different base paths and caching. You must test the exact artifact that will be released, how the server serves routes, and actual browser behavior.

This lesson falls under DOM security and input/output data control. The goal is to test client routes, direct navigation, access control, URL parameters, DOM sinks, and production bundles to detect injection, information disclosure, and insecure deployment configurations.

## Learning outcomes

After this lesson, developers will be able to:

- Distinguish client-side route matching from server-side access control.
- Test direct navigation, reloads, non-existent routes, and parameterized routes.
- Validate path parameters, query parameters, and redirect targets before use.
- Ensure route data never enters dangerous DOM sinks.
- Verify route fallbacks do not expose files or mistakenly return HTML for APIs.
- Test production bundles, dynamic chunks, asset paths, and environment configurations.
- Detect secrets, source maps, and debug information bundled or published unintentionally.
- Verify CSP, security headers, MIME types, caching, and asset integrity.
- Create smoke tests and security tests running against production artifacts in CI/CD.

## 1. What are client-side routes and where does the security boundary lie?

In an SPA, the router runs in the browser and maps URLs to components or views. Example:

| URL | Route | Data to validate |
|---|---|---|
| `/profile` | Profile page | Current identity |
| `/orders/12345` | Order details | `orderId` and read permission for the order |
| `/search?q=security` | Search results | Query string |
| `/admin/users` | Admin page | Role and admin privileges |
| `/invite/AbC123` | Accept invitation | Token/identifier and invitation state |

The router handles navigation and renders the appropriate UI. Client-side route guards can hide pages or redirect users to a login screen, but they are not a reliable authorization boundary. Users can call APIs directly, modify JavaScript, alter state, or bypass component guards.

Rules:

- Client route guards serve UX and reduce invalid navigation.
- Server/API must enforce authentication and authorization for all data operations.
- The server must never rely on admin routes being hidden on the client.
- A valid ID in a path does not prove the caller is authorized to access the resource.
- Never ship sensitive data in bundles under the assumption that a route guard will hide it.

### 1.1 Example of why a route guard is insufficient

A client route may check roles before rendering:

~~~ts
function AdminRoute() {
  const user = useCurrentUser();

  if (!user) return <Navigate to="/login" replace />;
  if (!user.roles.includes("admin")) return <Navigate to="/forbidden" replace />;

  return <AdminDashboard />;
}
~~~

This is a UI control. The endpoint fetching the user list must still enforce permissions on the server:

~~~ts
app.get("/api/admin/users", requireAuthenticatedUser, requireAdmin, listUsers);
~~~

If the API trusts only the client route guard, a user can call the endpoint with an HTTP client without ever opening the admin page.

## 2. Testing direct navigation and reloads

An SPA may work when navigating via internal links yet fail when a user pastes a URL into the address bar or reloads on a sub-route. Both paths must be tested.

For valid routes:

1. Open the sub-route URL directly in a new tab.
2. Reload while on the sub-route.
3. Open a link from an email or external application.
4. Navigate to the route via the client router.
5. Move back and forward using browser history.
6. Open URLs containing query strings or fragments.
7. Test when the session has expired or the user has logged out.

Web servers serving SPAs typically need to fall back to the entry document for known frontend routes. However, fallback must be configured in a controlled way:

- Valid frontend routes may return `index.html` for the router to handle.
- API paths must return API responses, never `index.html`.
- Non-existent asset paths must return `404`, not SPA HTML with status `200`.
- Sensitive files or paths outside the public directory must never be served.
- Requests with inappropriate HTTP methods must not silently turn into application pages.

If every URL falls back to `index.html`, asset or API errors can be masked. The client receives HTML where JSON or JavaScript is expected, making failures hard to diagnose and creating discrepancies between environments.

### 2.1 Fallback verification table

| Request | Expected outcome |
|---|---|
| `GET /profile` | Returns SPA entry document |
| `GET /orders/12345` | Returns entry document; router handles route |
| `GET /assets/app.hash.js` | Returns JavaScript with correct MIME type |
| `GET /assets/missing.js` | `404`, does not return `index.html` |
| `GET /api/orders/12345` | Returns JSON/API status, no HTML fallback |
| `GET /unknown-frontend-route` | Application 404 page or architecture-appropriate status |
| `POST /profile` | Does not automatically return entry document as if the operation succeeded |
| `GET /.env` or `/server-config` | Internal files must not be served |

Status codes and fallback design depend on the hosting stack, but frontend routes, APIs, and static assets must be clearly separated.

## 3. Testing non-existent routes and routing errors

Non-existent routes require deterministic behavior. They should not render an arbitrary component, return default data, or continue using previous route parameters.

Test:

- Paths matching no route.
- Paths closely resembling valid routes.
- Paths containing double slashes or dots.
- Paths with percent-encoded characters.
- Paths with Unicode or control characters.
- Paths with oversized segments.
- Routes with missing or extra parameters.
- Route changes during browser back/forward navigation.

Ensure 404 routes do not leak stack traces, internal component names, directory structures, environment variables, or cached data from a previous user.

If a non-existent route calls an API to look up a resource, the server must return `404`/`403` per policy and never return the contents of another resource.

## 4. Validating path parameters and query parameters

Every URL parameter can be modified by the user. Never use route parameters directly as trusted IDs.

Example route with `orderId`:

~~~ts
const orderId = route.params.orderId;
const order = await api.getOrder(orderId);
~~~

Before calling the API, validate format and limits:

~~~ts
function parseOrderId(raw: unknown): string {
  if (
    typeof raw !== "string" ||
    !/^[A-Z0-9]{8,20}$/.test(raw)
  ) {
    throw new Error("Invalid order identifier");
  }

  return raw;
}
~~~

The server must still verify the caller has permission to read the order. Client validation primarily improves UX and reduces malformed requests; it does not replace server validation.

For query parameters:

- Define which fields are allowed.
- Limit lengths and value counts.
- Explicitly handle repeated fields, such as multiple `sort` or `filter` values.
- Validate types, value ranges, and enums.
- Never use query parameters as arbitrary property names, function names, or expressions.
- Never reflect queries into HTML via `innerHTML`.
- Never put tokens or sensitive information in URLs.

### 4.1 Repeated parameters and parser differentials

A URL can contain the same query key multiple times:

~~~text
/search?role=user&role=admin
~~~

One library may select the first value, another the last value, or return an array. If client and server interpret them differently, validation on one side may not match behavior on the other.

For sensitive parameters:

- Specify whether repeated keys are allowed.
- Use APIs that read all values and reject when more than the allowed count is present.
- Align interpretation across gateway, server, and client.
- Never use query parameters as the source of truth for permissions or tenants.

## 5. Open redirects via routes and return URLs

Login, checkout, or email verification flows often include parameters like `returnTo`, `next`, `redirect`, or `continue`. If the application navigates to a user-controlled URL without validation, an attacker can abuse a trusted domain to redirect users to a phishing site.

Do not use directly:

~~~ts
navigate(searchParams.get("returnTo") ?? "/");
~~~

Instead, restrict targets to known internal routes:

~~~ts
const allowedDestinations = new Set([
  "/dashboard",
  "/profile",
  "/orders"
]);

function safeReturnPath(raw: string | null): string {
  if (!raw) return "/dashboard";

  const url = new URL(raw, window.location.origin);

  if (url.origin !== window.location.origin) {
    return "/dashboard";
  }

  const allowed = [...allowedDestinations].some(
    (path) => url.pathname === path || url.pathname.startsWith(path + "/")
  );

  return allowed ? url.pathname + url.search + url.hash : "/dashboard";
}
~~~

This is an example of an internal route allowlist. In production, avoid overly broad route prefix matches, inspect encoded paths, and check routes with side effects. Prefer application-defined route names or identifiers over arbitrary URLs.

## 6. Route data must not enter dangerous DOM sinks

Route parameters, query strings, and fragments are often used in headings, breadcrumbs, error notices, or search content. These values remain untrusted.

Unsafe example:

~~~ts
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result-title")!.innerHTML =
  "Results for: " + query;
~~~

Use `textContent`:

~~~ts
const query = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#result-title")!.textContent =
  "Results for: " + query;
~~~

In frameworks, use default interpolation or text bindings. Never pass route data into:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write`.
- `eval`, `Function`, or string-based timers.
- Event handler names.
- Arbitrarily concatenated CSS strings or selectors.
- Unvalidated resource URLs.

If a route genuinely carries rich text, process it with an allowlist-based HTML sanitizer before passing it to an HTML sink. Do not use route validation as a substitute for content sanitization.

## 7. Testing route access control

Create a route matrix by role and session state:

| State | Public routes | User routes | Admin routes |
|---|---|---|---|
| Unauthenticated | Allow | Redirect to login or `401` per UX | Redirect to login or `401` |
| Standard user | Allow | Permitted resources only | `403` or forbidden page |
| Administrator | Allow | Per policy | Allow per permissions |
| Expired session | Allow | Require re-authentication | Require re-authentication |
| Locked account | Per public policy | Deny | Deny |
| Tenant A user | Allow | Cannot access Tenant B data | Only per granted permissions and scope |

Test both UI and API:

- Do route guards redirect appropriately?
- Does the API reject unauthorized access?
- Can a user edit an ID in the URL to read another user's resource?
- Is any sensitive data fetched before the guard executes?
- Does cache or state retain previous session data after logout?
- Does the back button display cached data after permissions are revoked?

Do not check only that the admin component fails to render. Inspect network requests and responses to confirm the server actually rejects them.

## 8. Testing production builds, not just the dev server

Development builds can differ from production in:

- Minification and tree shaking.
- Chunk splitting and lazy loading.
- Environment variables substituted at build time.
- Base paths and public asset paths.
- Source maps and debug metadata.
- CSP compatibility.
- Compression and caching.
- Error handling and logging.
- Module preloading and dynamic imports.

The test workflow should build in true production mode, then serve the artifact directory using a server configured close to production. Do not rely solely on running the dev server or testing components in mocked environments.

General workflow example:

~~~sh
npm ci
npm run build
npm run preview
~~~

Exact commands depend on the framework and package scripts. CI should use a lockfile, pinned runtime versions, and managed build environment variables. Never print secrets to logs to debug builds.

### 8.1 Inspecting the actual artifacts

After building, verify:

- Entry HTML references the correct hashed assets.
- JavaScript and CSS chunks exist.
- Dynamic imports load from the correct paths.
- No assets return `404`.
- MIME types are accurate for JS, CSS, fonts, images, and JSON.
- Base paths are accurate when deployed under a subpath or CDN.
- No dev server URLs or `localhost` endpoints are bundled.
- No debug banners, test accounts, or fixtures remain in the bundle.
- The bundle contains no secrets or private configurations.
- Source maps are published only per policy.

Bundle minification or obfuscation is not a security mechanism. Anything sent to the browser can be downloaded and analyzed by users.

## 9. Secrets and public configuration in bundles

Environment variables substituted into frontend code during the build can appear verbatim in the JavaScript bundle. Frameworks typically use prefix conventions to distinguish variables permitted for public exposure from server-only variables. Prefix names vary by tool; consult the documentation for the bundler in use.

Never put in frontend bundles:

- Private API keys.
- Database passwords or connection strings.
- Signing secrets.
- Admin tokens or service credentials.
- High-privilege private endpoints.
- CI/CD credentials.
- Secrets used for server-side encryption or verification.

Genuinely public values such as a public API base URL, public client ID, or feature flags are not secrets, but they must still be checked to ensure they do not leak internal endpoints or unnecessary operational details.

Rules:

- Secrets must only be read and used on the server or in a secret manager.
- Clients receive only the minimum data needed for the UI.
- Never rely on minification to hide credentials.
- Never embed secrets in source code, build arguments, or bundled config files.
- Run secret scanning across both source and build artifacts.
- If a secret has appeared in a bundle or source map, treat it as compromised and perform rotation/revocation.

## 10. Source maps and debug information

Source maps map minified bundles back to original source code. They are useful for debugging, yet can expose:

- File names and directory structures.
- Variable names, comments, and internal logic.
- Repository paths or build environment details.
- Code segments absent from the minified bundle.
- Debug information or build metadata.

Source maps do not necessarily contain secrets, but they must be managed as artifacts capable of disclosing source code.

Options:

- Do not publish source maps publicly if unnecessary.
- Upload source maps to private error monitoring with restricted access.
- Configure the bundler not to emit public `sourceMappingURL` comments in bundles if source maps are kept private.
- Verify the server/CDN does not serve `.map` files unintentionally.
- If public release is mandatory, audit contents and strip sensitive metadata first.
- Define retention and access controls for uploaded source maps.

Test by directly requesting source map URLs, searching for `sourceMappingURL` in bundles, and inspecting the build manifest. Do not rely solely on `.map` files not showing up on the page.

## 11. Testing dynamic chunks and asset paths

Applications may split code into multiple chunks loaded per route. A route working only after the user has loaded the main page is insufficient proof that the production bundle is sound.

Test:

- Opening a route using a lazy-loaded component directly.
- Navigating to the route for the first time after logging in.
- Reloading on a lazy route.
- Reloading after deploying a new version while the browser still caches old HTML.
- Verifying chunk paths when the app runs under a subpath.
- Verifying CDN prefixes and asset base URLs.
- Simulating chunk `404`s or network failures.
- Confirming chunk load errors do not leak stack traces or sensitive data.

Filename hashes aid cache busting but do not automatically guarantee deployment integrity. HTML, manifests, and chunks must be deployed atomically. Use atomic or versioned deployment processes to avoid new HTML referencing unreleased chunks.

### 11.1 Do not fall back asset 404s to HTML

If the SPA fallback server returns `index.html` for a missing JS chunk, the browser may report confusing MIME type or syntax errors. More importantly, deployment failures are hidden.

Static asset routes must return the exact file or `404`. Never apply frontend fallback to asset directories, source maps, or APIs.

## 12. Verifying production security headers

Routes and bundles must be served with appropriate headers. Depending on architecture, check:

| Header / policy | Purpose |
|---|---|
| `Content-Security-Policy` | Restricts script, style, image, font, connect, and other resource sources |
| `X-Content-Type-Options: nosniff` | Prevents browsers from MIME-sniffing outside the declared type |
| `Strict-Transport-Security` | Forces browsers to use HTTPS once an appropriate policy is established |
| `Referrer-Policy` | Limits referrer information sent to other origins |
| `Permissions-Policy` | Restricts specific browser features |
| `Cache-Control` | Prevents caching sensitive data or controls asset caching |
| `Cross-Origin-Resource-Policy` | Controls certain ways resources can be loaded cross-origin where appropriate |

CSP must align with the framework and build setup. Do not add `unsafe-inline` or `unsafe-eval` simply to make the bundle run. Use nonces or hashes by design if inline scripts/styles are needed. Test CSP on a production-like host and monitor violation reports.

For hashed static assets, long-term `immutable` caching is usually appropriate. HTML entry documents and personal data require different cache policies. Never cache responses containing user information in shared caches without secure isolation.

## 13. Auditing dependencies and bundle contents

Production bundles contain both application code and dependencies. Vulnerabilities can stem from libraries, plugins, or tampered packages.

Before release:

- Install dependencies using a lockfile and verify integrity.
- Run dependency audits/SCA per organizational policy.
- Inspect new packages, unmaintained packages, and packages with build-script permissions.
- Generate an SBOM if required by the release process.
- Scan artifacts for secrets, private keys, tokens, and internal endpoints.
- Audit dangerous APIs such as `eval`, `Function`, `innerHTML`, and `document.write` inside the bundle.
- Confirm debug/test code is not bundled.
- Verify licenses and artifact provenance per project process.

Tree shaking can remove unused code, but it is not a guarantee that all sensitive code has disappeared. Never place authorization logic or secrets on the frontend expecting the bundler to strip them from the release build.

## 14. Automated browser testing

Browser automation verifies route and asset behavior in a production-like environment. Playwright example:

~~~ts
import { test, expect } from "@playwright/test";

test("direct navigation to a client route works", async ({ page }) => {
  const response = await page.goto("/orders/ABCD1234");

  expect(response?.status()).toBe(200);
  await expect(page.getByRole("heading", { name: /order/i })).toBeVisible();
});

test("unknown route shows a not-found state", async ({ page }) => {
  await page.goto("/route-that-does-not-exist");

  await expect(page.getByRole("heading", { name: /not found/i })).toBeVisible();
});

test("route query is rendered as text", async ({ page }) => {
  await page.goto("/search?q=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E");

  await expect(page.locator("#search-query")).toContainText("<img");
  await expect(page.locator("#search-query img")).toHaveCount(0);
});
~~~

These are illustrative examples; selectors and page states must match the application. Route query tests must inspect the DOM after browser parsing rather than only checking text in the HTML response.

You can capture responses and requests to detect asset failures:

~~~ts
test("production route loads its assets without 404", async ({ page }) => {
  const failedAssets: string[] = [];

  page.on("response", (response) => {
    const type = response.request().resourceType();

    if (
      ["script", "stylesheet", "font", "image"].includes(type) &&
      response.status() >= 400
    ) {
      failedAssets.push(response.url());
    }
  });

  await page.goto("/profile");
  await page.waitForLoadState("networkidle");

  expect(failedAssets).toEqual([]);
});
~~~

In CI, run tests against the exact built production artifact rather than rebuilding a different version between testing and release.

## 15. Route and bundle test matrix

| Category | Test case | Expected outcome |
|---|---|---|
| Direct navigation | Open sub-route URL directly | SPA loads and router handles correctly |
| Reload | Reload sub-route | No false `404` or wrong asset returned |
| Unknown route | Non-existent path | 404 page, no debug disclosure |
| API separation | Non-existent API path | JSON/API `404`, does not return `index.html` |
| Asset fallback | Missing chunk | Proper `404`, does not return HTML |
| Route auth | Unauthenticated user opens private route | UX prompts login; API denies |
| Authorization | Standard user opens admin route | Server returns `403` or denies |
| IDOR | Alter ID in route | Cannot read another user's resource |
| Open redirect | `returnTo` points to external domain | Rejected or falls back internally |
| XSS | Query contains markup | Rendered as text, creates no nodes |
| Lazy chunk | Open lazy-loaded route | Chunk loads properly from base path |
| Secret scan | Scan bundle and source maps | No secret credentials present |
| Source map | Request `.map` file | Not publicly exposed outside policy |
| CSP | Load script/asset outside allowlist | Browser blocks and reports properly |
| MIME | Load JS/CSS/font | Proper `Content-Type`, `nosniff` enforced |
| Cache | HTML and assets after deploy | No mismatched old/new chunk references |
| Dependency | Scan packages and artifacts | No vulnerabilities exceeding policy thresholds |

## 16. Common implementation mistakes

- **Treating route guards as authorization:** APIs can still be called directly.
- **Testing only internal navigation:** misses direct navigation and reloads.
- **Falling back all requests to `index.html`:** masks API and asset `404` errors.
- **Failing to validate route/query parameters:** data can enter sinks or cause invalid queries.
- **Using arbitrary `returnTo`:** creates open redirects.
- **Assuming an ID in the route implies access rights:** requires server-side authorization.
- **Testing only dev builds:** misses production differences.
- **Putting secrets in frontend variables:** values get baked into the bundle.
- **Thinking minification hides code:** bundles can still be downloaded and analyzed.
- **Publishing source maps without control:** leaks source code and metadata.
- **Failing to test lazy chunks:** routes can fail post-deployment or under subpaths.
- **Caching HTML and assets with the same policy:** can cause stale chunks or leak user data.
- **Overly broad CSP:** wildcards, `unsafe-inline`, or `unsafe-eval` weaken protection.
- **Not scanning dependencies/artifacts:** third-party code can introduce dangerous sinks into the bundle.
- **Testing a different bundle than the released one:** CI results do not represent the real artifact.

## 17. Pre-release checklist

- [ ] Client route guards serve UX only; server/API enforces permissions independently.
- [ ] Direct navigation, reload, and browser history work properly.
- [ ] Non-existent routes return an explicit 404 state.
- [ ] APIs, frontend routes, and static assets have separate fallback rules.
- [ ] Path/query parameters are validated against schemas and bounds.
- [ ] Repeated query keys are handled consistently.
- [ ] `returnTo`/redirects permit only predefined internal routes.
- [ ] Route data is rendered only via text bindings or safe sinks.
- [ ] No sensitive data is loaded before authorization completes.
- [ ] Production builds use a lockfile and managed environment variables.
- [ ] Tests run against the exact artifact being released.
- [ ] Base paths, CDN paths, and dynamic chunks are tested.
- [ ] No secrets, tokens, private keys, or internal endpoints exist in the bundle.
- [ ] Source maps are kept private or published per approved policy.
- [ ] Bundles contain no debug/test code or unintended dangerous sinks.
- [ ] Dependencies and artifacts are scanned; provenance/integrity are controlled.
- [ ] CSP and security headers are verified on a production-like host.
- [ ] MIME types, `nosniff`, HSTS, `Referrer-Policy`, and `Cache-Control` are appropriate.
- [ ] HTML entry and hashed assets have a synchronized cache/deploy strategy.
- [ ] Browser tests verify the DOM, network requests, route auth, and asset errors.
- [ ] Asset/API `404`s never fall back to SPA HTML.

## Conclusion

Testing client routes and production bundles must confirm both how the browser navigates and what is actually shipped. Direct navigation, reloads, 404 routes, query parameters, open redirects, and access control all require testing; route guards never replace server-side authorization. For bundles, scan the exact production artifact for secrets, source maps, debug code, risky dependencies, and dangerous DOM sinks. Verify dynamic chunks, base paths, CSP, MIME types, caching, and route fallbacks in a production-like environment. When CI tests the exact artifact that will be released, development teams catch routing defects, injections, and information leaks early before users receive the build.
