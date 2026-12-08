# Case study: Tokens in localStorage

## Case study objectives

This case study analyzes a simulated incident in a SaaS application using an SPA: access tokens and refresh tokens are stored in `localStorage`. An XSS vulnerability allows a script running in the application origin to read the tokens and exfiltrate them. Learners will trace the causal chain, assess blast radius, select containment measures, redesign the authentication architecture, and build regression tests.

Upon completion, you will be able to:

- Explain why `localStorage` is not a secure vault for bearer tokens.
- Analyze how same-origin XSS reads data stored in Web Storage.
- Distinguish clearing tokens in the browser from revoking tokens on the server.
- Investigate signs of token reuse and determine the scope of affected sessions.
- Compare BFF, `HttpOnly` cookies, and in-memory access tokens.
- Design CSRF protection when migrating to cookie-based authentication.
- Integrate CSP, Trusted Types, dependency controls, and monitoring into defense in depth.
- Write tests verifying tokens are no longer persisted in Web Storage.

## 1. System context

A company provides a SaaS project management application. The frontend is an SPA distributed via CDN at `https://app.example.test`; the API runs at `https://api.example.test`. Users log in via the OAuth/OIDC authorization code flow. After login, the frontend receives an access token and a refresh token and stores both in `localStorage` to preserve login state across reloads and new tabs.

Architecture before the incident:

```mermaid
flowchart LR
  U[Browser / SPA] -->|Authorization code flow| I[Identity Provider]
  I -->|Access + refresh token| U
  U -->|localStorage| LS[(Browser Web Storage)]
  U -->|Bearer access token| API[API Gateway]
  API --> S[Application services]
  S --> DB[(Tenant data)]
  U --> CDN[CDN / static assets]
```

Initial decisions were made for convenience:

- Tokens could be read after reload without server-side session restoration.
- Multiple tabs could retrieve tokens from the same `localStorage`.
- Because the API used `Authorization: Bearer`, the development team assumed CSRF tokens were unnecessary.
- Logout only deleted the two token keys from `localStorage`.
- Access tokens had a 30-minute lifetime; refresh tokens had a 30-day lifetime and were used to mint new access tokens.
- The SPA loaded a third-party analytics library and several dependencies from the frontend pipeline.

The application used the authorization code flow with PKCE for public clients. PKCE protects the authorization code during code exchange, but it does not protect access tokens or refresh tokens once issued and placed into JavaScript/Web Storage. An XSS script executing in the origin can still read existing tokens.

This architecture has a critical trust boundary: any JavaScript executing in origin `app.example.test` can read `localStorage` data for that origin. `localStorage` has no `HttpOnly` attribute; browsers do not distinguish legitimate application scripts from malicious scripts running in the same origin.

## 2. Simulated incident

### 2.1. Symptoms

Support receives a report that a project administrator sees several data export files downloaded that they did not initiate. Security monitoring detects that this account's refresh token was used from a different browser environment around the time the user visited a page containing user-generated content.

Initial investigation shows:

- The victim's account holds read and export permissions within a tenant.
- A `projectDescription` field is rendered as HTML without proper sanitization.
- The payload was persisted in the database and reappeared when the administrator opened the project page.
- A script executing in the page origin could read `localStorage`.
- The refresh token was used to obtain new access tokens after the victim left the page.

This is a simulated scenario using test tokens and dummy data. Never use real tokens or accounts for reproduction.

### 2.2. Timeline

| Timestamp | Event | Evidence |
| --- | --- | --- |
| 09:02 | User opens project page with previously saved description. | Application log records route and request ID; raw description content is not logged. |
| 09:02:15 | Untrusted content enters HTML sink. | Staging reproduction shows markup parsed into DOM nodes. |
| 09:02:16 | Script executes in application origin. | Browser test confirms sentinel script executed. |
| 09:02:17 | Script reads token keys in `localStorage`. | Test fixture proves same-origin keys/values are readable. |
| 09:03 | Token is used from another client. | Identity provider logs refresh event and anomalous client metadata. |
| 09:05 | API receives token-valid export request. | API audit log contains principal, scope, resource, and request ID. |
| 09:14 | User reports unusual activity. | Support ticket and correlation ID. |
| 09:19 | Security on-call identifies potential token compromise. | Correlation of XSS report, refresh event, and export audit. |
| 09:24 | Operations revokes refresh token family and related sessions. | Identity provider confirms revocation; API rejects subsequent refreshes. |
| 09:31 | Affected content route temporarily switched to text rendering. | Frontend/backend hotfix and staging verification. |
| 10:10 | Related sessions assessed for blast radius. | Audit logs, token families, and export jobs reconciled. |

The timeline illustrates correlating events without logging raw tokens. Actual incident timestamps must come from UTC-synchronized logs and may vary across browser, CDN, identity provider, and API.

## 3. Exploitation chain and root cause

### 3.1. XSS opens entry into the origin

The application fetches `projectDescription` from the API and assigns it to `innerHTML`. Content created by project members can contain markup and event handlers. When an authorized user opens the page, the browser parses the content into the DOM and executes scripts/event handlers if policy permits.

Conceptual vulnerable code example:

```js
// Unsafe: user-controlled data is parsed as HTML.
descriptionContainer.innerHTML = project.description;
```

Once untrusted data enters an HTML sink, the browser processes it within the application origin. XSS does not need to bypass the Same-Origin Policy: the script already runs inside the valid origin and can interact with the DOM and same-origin APIs.

### 3.2. Tokens in localStorage are read

The application stored tokens similarly to:

```js
// Legacy design, unsuitable for storing long-lived bearer tokens.
localStorage.setItem("access_token", accessToken);
localStorage.setItem("refresh_token", refreshToken);
```

Same-origin scripts can call `localStorage.getItem()` for these keys. No Web Storage attribute equivalent to `HttpOnly` prevents JavaScript from reading tokens.

In this case, the tokens are bearer credentials: whoever holds the token can use it within its issued audience, scope, and lifetime. While the refresh token remains valid, an attacker can continue obtaining new access tokens after the original access token expires.

No special browser permission is needed to read `localStorage`. Browser extension isolated worlds do not protect websites either; an XSS script in the page world is already in the origin. CORS does not block same-origin scripts from reading Web Storage.

### 3.3. Tokens are reused

Once tokens are exfiltrated, requests to the API look identical to legitimate calls:

```http
GET /api/projects/export HTTP/1.1
Host: api.example.test
Authorization: Bearer [redacted]
Accept: application/json
```

The API validates signature, expiry, audience, and scope, then accepts the request. If the system relies purely on bearer token validity, the server cannot tell whether the sender is the original browser or another client holding a copied token.

Issuing a token to an SPA does not automatically bind it to a device. If sender-constrained tokens are needed, an appropriate mechanism such as DPoP or mTLS must be designed where supported; placing tokens in a different browser storage does not achieve that.

### 3.4. Root cause and contributing factors

**Direct cause:** user-controlled data entered an unsafe HTML sink, resulting in XSS.

**Impact amplifier:** access and refresh tokens were readable from `localStorage`, refresh tokens were long-lived, and there was no rapid token-family detection/revocation mechanism.

**Contributing factors:**

- CSP allowed broad script sources and lacked Trusted Types enforcement.
- No regression tests existed for stored XSS on the project description field.
- Third-party scripts executed inside the page origin and loaded across multiple routes.
- Logout only deleted `localStorage` client-side without revoking refresh tokens at the identity provider.
- Monitoring did not correlate XSS signals with refresh-token reuse and export actions.
- API authorization checked scopes but lacked extra confirmation for sensitive exports.

Do not conclude "`localStorage` caused XSS." XSS is the vulnerability permitting untrusted code to run in the origin. `localStorage` makes tokens easier to extract and reuse, thus amplifying impact. Even without tokens in Web Storage, XSS can still perform actions in the active session or read page-accessible data.

## 4. Security impact

### 4.1. Accounts and data

If a refresh token is compromised, attackers can maintain access well beyond the access token's lifetime. Impact depends on:

- Token scope and audience.
- Principal permissions within the tenant.
- Refresh token lifetime and rotation policy.
- Token/session revocation capabilities.
- Whether APIs check permissions per resource or only broad roles.
- Additional confirmation steps for exports, payments, or security changes.

A token holding only `projects:read` should not permit exporting sensitive data if exports require a dedicated scope. Authorization must be enforced server-side per action and resource.

### 4.2. Blast radius

The response team must identify:

- Accounts that opened the payload-bearing route during the exposure window.
- Token families refreshed from anomalous clients.
- API requests showing token usage from unfamiliar locations/browsers.
- Export files or data accessed or generated.
- Whether other tenants were affected via shared payloads or shared content.
- Third-party scripts/dependencies active on affected routes.

Never rely on IP or user-agent alone to conclude token theft. Users switch networks, use VPNs, or update browsers. Combine token family, timing, request patterns, action audits, and user signals.

### 4.3. What cannot be inferred

- Cannot conclude every user who opened the page lost tokens without evidence of script execution and storage reads.
- Cannot conclude tokens were abused solely because XSS existed.
- Cannot treat the absence of anomalous refresh events as proof that exfiltration did not occur.
- Cannot claim deleting keys from `localStorage` revokes copies already taken by an attacker.
- Cannot claim `HttpOnly` cookies eliminate all impact of XSS.

## 5. Investigation and evidence collection

### 5.1. Browser-side evidence

In staging or a reproduction profile using dummy data, inspect:

- Routes and components rendering untrusted content.
- Sinks like `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or unescaped template renders.
- Console CSP violations and requests initiated by unexpected scripts.
- Unusual outbound network requests to non-allowlisted domains.
- Auth keys currently present in `localStorage`/`sessionStorage`/IndexedDB.
- Actual CSP, Trusted Types, and security headers received by the browser.

Never ask production users to export full `localStorage`, HARs, or heap snapshots. Those artifacts may contain credentials and personal data. If collection is needed, use test accounts or controlled internal forensic procedures and redact data before sharing.

### 5.2. Identity provider evidence

Correlate safe metadata:

- Pseudonymized token family or grant identifier.
- Timestamps of refresh, revocation, and reuse detection.
- Client ID, audience, scope, and grant type.
- Browser/device metadata at necessary granularity.
- Controlled IP/network signals with appropriate retention.
- Rotation outcomes and status of old tokens after new ones are issued.

Never write access tokens or refresh tokens into investigation logs. If correlating specific tokens is necessary, use a token ID or purpose-built one-way fingerprint, never raw tokens.

### 5.3. API and CDN evidence

Correlate:

- Request ID from gateway through application.
- Pseudonymous principal/tenant identifiers.
- Route template, method, status, action class, and resource class.
- Token validation outcome, scope, and authorization decision.
- Export job ID, creation timestamp, and download outcome.
- CDN cache status and response policies for sensitive endpoints.

API logs should record actions taken, not full bodies or `Authorization` headers. Audit data must be sufficient to answer "who did what, on which resource, when, and what was the authorization decision" without creating another credential store.

## 6. Incident containment

The first goal is stopping issuance of new credentials and preventing further use of exposed tokens.

### 6.1. Token and session revocation

Execute according to identity provider capabilities:

1. Revoke affected refresh token families/grants.
2. Revoke sessions or refresh tokens of potentially affected accounts.
3. If access tokens are stateless JWTs, evaluate TTL, introspection, denylists, or session-version checks to address still-valid tokens.
4. Revoke integration/client tokens if impact is widespread.
5. Verify old tokens can no longer refresh or call APIs post-revocation.
6. Force re-authentication once the root cause is resolved.

Merely clearing `localStorage` is insufficient. Attackers may have copied tokens out of the browser. Revocation must occur at the server or authorization server.

### 6.2. Blocking the XSS vector

- Temporarily render the affected field via `textContent` or disable rich-text rendering.
- If rich text is required, use a reviewed sanitizer with element/attribute/protocol allowlists.
- Remove or quarantine persisted payloads; do not patch only one render path.
- Disable implicated third-party scripts/integrations if evidence or high risk warrants it.
- Deploy appropriate CSP enforcement if tested; avoid adding `unsafe-inline` just to preserve features.
- Hunt for the same sink across other routes and components.

### 6.3. Protecting data and prior actions

- Audit export/download logs and determine what data was accessed.
- Revoke active download links or signed URLs if necessary.
- Temporarily pause sensitive exports or require re-authentication/step-up authentication during containment.
- Remediate transactions or data modifications per business and legal procedures.
- Preserve audit logs and redacted evidence.

Never delete logs to "clean up" an incident. Never purge investigation data before preserving required evidence. Notify users or partners according to organizational incident response procedures.

## 7. Authentication architecture remediation options

No single storage model fits every application. Evaluate threat model, topology, SSO requirements, cross-origin APIs, offline needs, and data sensitivity.

### 7.1. Option A: Backend for Frontend (BFF)

The BFF holds access/refresh tokens server-side. The browser retains only an opaque session cookie protected by `HttpOnly`, `Secure`, and appropriate `SameSite`. The SPA calls the same-origin BFF; the BFF authenticates the session and calls downstream APIs using server-side tokens.

```mermaid
flowchart LR
  B[Browser / SPA] -->|HttpOnly session cookie| F[BFF]
  F -->|Server-side access token| API[Resource API]
  F -->|Server-side refresh token| I[Identity Provider]
  API --> D[(Application data)]
```

Advantages:

- OAuth tokens never appear in JavaScript or Web Storage.
- Refresh tokens remain server-side for centralized rotation and revocation.
- Browser holds only a narrowly scoped session cookie.
- The BFF can enforce authorization, rate limiting, and auditing in one place.
- Can reduce direct exposure of multiple API origins to the SPA.

Trade-offs:

- BFF requires session management, scaling, availability, and server-side token storage.
- Automatic cookie transmission introduces CSRF protection requirements.
- Timeouts, logout, session rotation, and multi-tab behavior must be designed.
- Adds a network hop and operational component compared to direct SPA-to-API calls.

For web applications handling sensitive data where the organization controls the backend, a BFF is often a strong choice to keep OAuth tokens out of JavaScript.

### 7.2. Option B: HttpOnly cookie for session/API

Without a separate BFF, the backend can issue an `HttpOnly` session or authentication cookie. For example:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Meaning:

- `Secure`: browser sends the cookie only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`.
- `SameSite=Lax`: reduces cookie transmission in many cross-site contexts; evaluate login/SSO and navigation flows.
- `__Host-`: requires `Secure`, `Path=/`, and no `Domain` attribute in browsers supporting prefixes.
- Cookie value should be an opaque session identifier rather than embedding sensitive data or self-verifiable claims without server checks.

`HttpOnly` reduces cookie theft via JavaScript, but XSS can still issue same-origin requests using browser-attached cookies and read same-origin responses. Therefore, fixing XSS and enforcing authorization remain required.

Cookie-based auth also requires CSRF protection. Do not rely solely on `SameSite=Lax` for all routes and flows. Use appropriate CSRF tokens, enforce `Origin`/Fetch Metadata policies, avoid state changes on GET, and verify authorization server-side.

### 7.3. Option C: In-memory access tokens only

Some SPAs retain short-lived access tokens strictly in memory instead of `localStorage`. After a reload, the app must obtain a fresh token via a protected flow, such as a BFF or suitable silent/session-based renewal.

Advantages:

- Tokens do not persist in Web Storage.
- Reloading or closing tabs discards the in-memory copy depending on design.
- Reduces an attacker's ability to read tokens from storage after the user leaves the page.

Limitations:

- Active XSS can still read JavaScript variables if reachable or call APIs on the app's behalf.
- Tokens can be captured while residing in memory.
- Multi-tab synchronization and refresh flows require explicit design.
- Does not solve CSRF if credentials shift to cookies.

In-memory storage reduces token persistence; it is not an XSS boundary. Do not place long-lived refresh tokens in global objects or IndexedDB assuming they are safe.

### 7.4. Option comparison

| Option | Token directly readable from JavaScript? | CSRF risk | Key considerations |
| --- | --- | --- | --- |
| Access + refresh tokens in `localStorage` | Yes | Generally lower if only explicitly attached via `Authorization` header, but tokens are easily stolen by XSS. | Long persistence, easy exfiltration and reuse. |
| In-memory access token | Potentially, if same-origin script can reach it | Depends on how renewal credentials are sent. | Reduces persistence, though runtime XSS can still abuse it. |
| `HttpOnly` session cookie | Not readable by JavaScript | Yes, because browser attaches cookies automatically. | Requires CSRF tokens, `SameSite`, `Origin`/Fetch Metadata, and server authorization. |
| BFF + `HttpOnly` session cookie | OAuth tokens absent from browser JavaScript | Yes, BFF actions need CSRF protection. | Adds server component while keeping tokens server-side. |

Select the option based on architecture and threat model. In this case, the team chooses a BFF because the app stores sensitive tenant data, the SPA does not need refresh tokens, and the backend is controlled by the organization.

## 8. CSRF design after migrating to cookies

Once the browser automatically sends session cookies, external sites must not be able to force the browser to execute state-changing actions.

Layers to combine:

- Session-bound CSRF tokens verified server-side.
- Exact allowlist `Origin` validation for unsafe methods.
- Fetch Metadata such as `Sec-Fetch-Site` to detect cross-site requests and apply route policies.
- Cookie `SameSite` aligned with product flows.
- No GET/HEAD operations that alter state.
- Server-side authorization and data validation.
- CORS restricted to necessary origins; never treat CORS as CSRF protection.

Example request from SPA to same-origin BFF:

```js
await fetch("/bff/projects/123/export", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ format: "csv" })
});
```

In this example, the CSRF token may be delivered via a bootstrap response or framework-appropriate mechanism. Never put tokens in URLs. Tokens do not replace authorization and do not protect against same-origin XSS; an XSS script can read the token if exposed to JavaScript.

When using synchronizer tokens, bind them to the session and validate server-side. When using signed double-submit cookies, ensure tokens are cryptographically signed and session-bound; never accept requests merely because two client-sent values match.

## 9. XSS defenses and reducing token theft risk

Moving tokens out of `localStorage` lowers impact but does not eliminate XSS. This case requires fixing the direct cause alongside related defense layers.

### 9.1. Safe DOM APIs

When displaying plain text only:

```js
descriptionContainer.textContent = project.description;
```

If the product requires rich text, use a maintained sanitizer configured with allowlists for elements, attributes, and URL schemes. Never write custom regexes to filter HTML. Test SVG, MathML, event handlers, URL protocols, and nested markup against target parsers and browsers.

### 9.2. Strict CSP

An illustrative CSP:

```http
Reporting-Endpoints: csp-endpoint="https://app.example.test/reports/csp"
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-random}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; connect-src 'self' https://api.example.test; report-to csp-endpoint
```

Production policies must be tailored to required resources. Nonces must be random, unpredictable, and bound to a single response. Never cache shared HTML containing nonces in a way that causes unintended nonce reuse. Start with Report-Only during rollout if needed, then transition to enforcement after resolving legitimate violations.

CSP is defense in depth. If malicious script runs via an allowlisted source or exploits an application gadget, CSP may not block it. Never use CSP as a substitute for safe DOM handling.

### 9.3. Trusted Types

On supporting browsers, `require-trusted-types-for 'script'` forces HTML injection sinks to require a `TrustedHTML` object rather than arbitrary strings. Applications should define narrow policies using reviewed sanitizers and avoid permissive default policies allowing any string.

Trusted Types does not sanitize automatically and does not replace eliminating dangerous sinks. Test browser support and maintain safe DOM API fallbacks for unsupported engines.

### 9.4. Third-party scripts and dependencies

- Remove unnecessary third-party scripts from sensitive routes.
- Self-host or pin dependencies where appropriate; review version updates.
- Use Subresource Integrity for static CDN assets when supported by architecture and immutable content.
- Restrict `script-src` to explicit sources.
- Audit permissions and data collected by analytics or tag managers.
- Maintain an incident procedure to rapidly disable vendor scripts.

SRI is unsuitable for highly dynamic scripts and does not replace dependency reviews. Scripts permitted in the origin can still access data accessible to that origin.

## 10. Refresh token rotation and reuse detection

If the architecture still uses refresh tokens, limit the impact of copied tokens:

- Use refresh token rotation: each refresh issues a new token and invalidates the old one per policy.
- Detect reuse of prior tokens and revoke the associated token family or grant.
- Bind tokens to appropriate client, audience, and scope.
- Set lifetimes and inactivity timeouts commensurate with risk.
- Maintain a revocation endpoint/workflow for incidents.
- Monitor anomalous refreshes without logging raw tokens.
- Consider sender-constrained tokens when clients/servers support them and the threat model warrants it.

Rotation does not make token theft harmless. Attackers may use the new token before the legitimate user, triggering reuse signals; systems must handle race conditions, multi-tab sync, and false positives. When a BFF holds refresh tokens server-side, browsers never receive them.

## 11. Phased remediation plan

### Phase 1: Containment

- Revoke potentially compromised token families and sessions.
- Switch affected content rendering to plain text or a verified sanitizer.
- Disable implicated third-party scripts/integrations.
- Temporarily restrict sensitive exports or require step-up authentication as needed.
- Verify old tokens can no longer refresh.

### Phase 2: Eliminate tokens from Web Storage

- Implement a BFF or `HttpOnly` session cookies per approved design.
- Move refresh tokens to server-side storage.
- Remove logic reading/writing `access_token` and `refresh_token` in `localStorage`.
- Handle migration: revoke legacy sessions and prompt users to re-authenticate.
- Purge legacy keys from `localStorage`/`sessionStorage`/IndexedDB via schema migration.
- Test multiple tabs and account switching.

Do not merely delete keys while keeping the old token-issuance flow intact. If the frontend still receives tokens and stores them again on the next refresh, the exposure returns.

### Phase 3: XSS defense in depth

- Remediate all HTML sinks handling untrusted data flows.
- Deploy enforcing CSP with appropriate nonces/hashes.
- Enable Trusted Types where supported and address remaining sinks.
- Minimize third-party scripts and govern dependencies.
- Add sanitizer regression tests for rich text.

### Phase 4: Session and authorization hardening

- Rotate session IDs after login and privilege changes.
- Revoke server sessions on logout, password reset, or account compromise.
- Enforce TTLs, refresh rotation, and reuse detection.
- Enforce scopes/audiences and object-level authorization.
- Add CSRF protection for cookie-authenticated unsafe methods.
- Apply `Cache-Control: no-store` and CDN bypass for personal responses.

### Phase 5: Monitoring and operations

- Alert on spikes in XSS/CSP violations.
- Monitor refresh reuse, token family revocations, and session anomalies.
- Correlate request IDs across identity provider, BFF, API, and export services.
- Ensure logs exclude tokens, cookies, CSRF tokens, and sensitive response bodies.
- Drill token revocation and edge/frontend config rollbacks.

## 12. Regression tests

The regression suite must prove tokens are no longer stored in Web Storage, XSS cannot execute, and new sessions can be revoked.

### 12.1. Tokens not stored in localStorage/sessionStorage

Playwright example checking conventional key names:

```ts
import { test, expect } from "@playwright/test";

test("authentication tokens are not stored in Web Storage", async ({ page }) => {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("case-test-user");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  const storageKeys = await page.evaluate(() => ({
    local: Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i)),
    session: Array.from({ length: sessionStorage.length }, (_, i) => sessionStorage.key(i))
  }));

  const keys = [...storageKeys.local, ...storageKeys.session]
    .filter((key): key is string => typeof key === "string")
    .map((key) => key.toLowerCase());

  expect(keys).not.toContain("access_token");
  expect(keys).not.toContain("refresh_token");
});
```

This tests known key names and is not absolute proof that no credentials exist anywhere. Audit storage-writing code, IndexedDB, Cache Storage, and network responses too. Never print storage values in CI logs.

### 12.2. XSS payload does not execute

```ts
test("stored project description is rendered as text", async ({ page }) => {
  await page.addInitScript(() => {
    (window as any).__xssMarker = false;
  });

  await page.goto("https://app.example.test/projects/test-project");
  const payload = '<img src="/missing" onerror="window.__xssMarker=true">';

  await page.getByLabel("Project description").fill(payload);
  await page.getByRole("button", { name: "Save description" }).click();
  await page.reload();

  const description = page.getByTestId("project-description");
  await expect(description).toHaveText(payload);
  await expect(description.locator("img")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__xssMarker)).toBe(false);
});
```

If the application supports rich text, expected DOM assertions must reflect the designed allowlist rather than forcing all markup into plain text when not intended by product specs. Tests must still prove event handlers and dangerous URLs are stripped.

### 12.3. Session cookie has appropriate attributes

```ts
test("BFF session cookie is HttpOnly and Secure", async ({ page, context }) => {
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("case-test-user");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  const cookies = await context.cookies("https://app.example.test");
  const session = cookies.find((cookie) => cookie.name === "__Host-session");

  expect(session).toBeDefined();
  expect(session?.httpOnly).toBe(true);
  expect(session?.secure).toBe(true);
  expect(session?.path).toBe("/");
  expect(session?.sameSite).toBe("Lax");

  const visibleCookies = await page.evaluate(() => document.cookie);
  expect(visibleCookies).not.toContain("__Host-session=");
});
```

Never print cookie values in test reports. `SameSite` must align with product flows; if `None` is used, require `Secure` and test cross-site behavior explicitly.

### 12.4. Logout revokes server-side session

Tests must:

1. Log in a test user and record the test backend session fixture ID without logging cookies.
2. Invoke logout.
3. Send a follow-up request using the old browser context.
4. Confirm the BFF/API returns 401 or redirects to login per contract.
5. Confirm the server-side refresh token/session has been revoked.
6. Log in a different user in the same profile and verify none of the previous user's data is visible.

Checking only that the cookie disappears does not prove the session was revoked. Use a test endpoint or backend store assertion to confirm server state.

### 12.5. Test matrix

| Scenario | Expected result |
| --- | --- |
| Stored XSS in project description | Payload renders per policy; no scripts/event handlers execute. |
| Token storage inspection | No access/refresh tokens in `localStorage`/`sessionStorage`. |
| IndexedDB/Cache Storage review | No unintended credentials or personal responses persisted. |
| Cookie metadata | Session cookie has proper `HttpOnly`, `Secure`, Path/Domain, and `SameSite`. |
| CSRF form from attacker origin | State-changing request rejected; state unchanged. |
| Same-origin request missing CSRF token | Rejected per contract. |
| Logout | Cookie expired and session/token revoked server-side. |
| Refresh token reuse | Prior token rejected; token family handled per policy. |
| Account switching | User B sees no private cache/storage/state from User A. |
| CSP | Scripts lacking valid nonce/hash are blocked. |
| Trusted Types | Raw strings blocked at protected sinks on supporting browsers. |
| CDN/cache | Personal responses neither stored nor re-served by shared caches. |
| Monitoring | Correlation IDs and action audits present; no credentials in logs. |

## 13. Lessons learned

1. `localStorage` is a convenient per-origin store, not a vault for bearer tokens. Same-origin JavaScript can read everything inside it.
2. XSS and token storage are related yet distinct problems. Fixing storage reduces token theft risk; fixing XSS eliminates untrusted script execution.
3. Deleting tokens in the browser does not revoke exfiltrated copies. Tokens and sessions must be revoked on the server or authorization server.
4. `HttpOnly` cookies prevent JavaScript credential reads, but XSS can still perform actions through the browser's session. XSS defenses and authorization remain essential.
5. Cookie-based authentication requires CSRF protection. Never rely solely on CORS or `SameSite`.
6. A BFF keeps OAuth tokens server-side and reduces browser credential exposure, at the cost of managing server sessions and CSRF.
7. Refresh token rotation, reuse detection, narrow scopes/audiences, and revocation paths limit how long attackers can maintain access.
8. CSP and Trusted Types provide defense in depth; they do not replace safe DOM APIs, sanitizers, and dependency reviews.
9. Monitoring should link XSS signals, token lifecycles, and sensitive actions via request/correlation IDs without logging credentials.
10. Regression tests must verify browser and server behavior, not merely source code or deleted storage keys.

## 14. Discussion questions

1. Why does storing access tokens in `localStorage` amplify the impact of XSS?
2. If only an access token is stolen while the refresh token remains uncompromised, what can an attacker do within TTL and scope limits?
3. If migrating to `HttpOnly` cookies while XSS remains present, what actions can an attacker still execute?
4. Why is CORS not an anti-CSRF mechanism?
5. When moving from Bearer tokens in `Authorization` headers to session cookies, what new tests must be added?
6. Why is clearing `localStorage` after an incident insufficient to complete containment?
7. When is a BFF a better choice than an SPA holding access tokens in memory?
8. How can legitimate token refreshes from VPNs or mobile networks be distinguished from replayed tokens?
9. How can CSP nonces be weakened if a CDN improperly caches HTML and headers?
10. Which logs are sufficient for investigations without storing tokens, cookies, or response bodies?

This case study is complete when you can explain the chain XSS -> reading tokens from Web Storage -> token reuse -> API access; identify server-side containment actions; propose an architecture that minimizes credential exposure; and specify tests proving XSS, CSRF, logout, token revocation, and cache isolation are handled properly.
