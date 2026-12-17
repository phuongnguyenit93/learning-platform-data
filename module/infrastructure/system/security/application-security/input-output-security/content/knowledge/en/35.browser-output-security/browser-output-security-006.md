# Do not render secrets in HTML or client state

The browser is a user-controlled environment. Users can inspect page source, the rendered DOM, responses in the Network panel, JavaScript bundles, source maps, accessible cookies, browser storage, and UI library state. Extensions, third-party scripts, or XSS vulnerabilities can also observe or tamper with data in the page. Therefore, any data sent down to the browser must be treated as data the user can read, copy, and retain.

A common security bug occurs when the server renders the UI properly yet inadvertently places secrets into HTML, hydration data, or client-side state. A secret might not appear directly on screen while still residing in the response body, hidden attributes, JavaScript objects, state stores, or browser caches. Hiding an element with CSS, setting an input to `hidden`, or omitting a field from component rendering does not make data secret.

The core principle is to **send to the browser only the data needed to perform client-side functionality and authorized for disclosure to the current visitor**. Credentials, signing keys, encryption keys, passwords, long-lived tokens, and sensitive internal data must stay on the server. The server should perform privileged operations on the browser's behalf through authenticated and authorized APIs.

## 1. What is a secret and why is the browser not a place to store secrets?

A secret is information whose disclosure could allow others to authenticate, sign or decrypt data, access resources, bypass service limits, or exploit infrastructure. Examples:

- Passwords, password reset tokens, and recovery codes.
- Private keys, JWT signing keys, encryption keys, client secrets, and service account credentials.
- API keys granting data access or paid quotas, especially server-side keys.
- Broadly scoped access tokens, refresh tokens, and session identifiers if stored in locations readable by JavaScript.
- Database connection strings, cloud credentials, webhook secrets, and internal system credentials.
- Personal data, profiles, payment information, or another tenant's content that the current user is not authorized to view.

Some values are designed to be public, such as resource identifiers, UI configuration, public keys used for signature verification, or scoped publishable keys. Not every token-like string is a secret. However, you must verify the privileges and abuse potential of each value before sending it to the browser; never judge based on variable names like `public`, `client`, or `frontend`.

The browser cannot protect a secret that it must read. If JavaScript must retrieve a value from HTML, a bundle, the DOM, a state store, or storage, the user can recover that value using DevTools or code running in the same origin. Encrypting or obfuscating strings inside a bundle also creates no security boundary because the application must be able to decrypt or use the value on the client.

## 2. Places where secrets are commonly rendered or serialized

Secrets can leak across multiple layers of a web application:

| Location | How leakage happens | Required control |
|---|---|---|
| HTML response | Secrets appear in text, comments, hidden inputs, meta tags, or `data-*` attributes. | Render only fields approved for disclosure; inspect response bodies. |
| Server-side rendering | Server components pass whole objects or sensitive props into client components. | Create public DTOs and filter fields before the server/client boundary. |
| Hydration payload | Frameworks serialize props, initial state, or loader data into JSON scripts. | Serialize only UI-needed data; never include credentials in payloads. |
| JavaScript bundle | Build-time environment variables or server config get embedded into bundles. | Use only intentionally public env vars; keep secrets in server runtime. |
| Client state | Redux, Zustand, Context, query cache, or component state holds tokens or sensitive data. | Keep state minimal; never store secrets or over-privileged data. |
| Browser storage | `localStorage`, `sessionStorage`, IndexedDB, or Cache Storage stores tokens. | Avoid storing JavaScript-readable credentials; design server-side sessions and appropriate cookies. |
| URLs and navigation | Tokens or sensitive data appear in query strings, fragments, or redirect URLs. | Use secure auth flows; omit secrets from URLs; control referrers and redirects. |
| Logs and telemetry | Console, analytics, error reporting, or session replay records state and responses. | Filter, mask, and limit collected data; never log credentials. |
| Cache | HTML or JSON containing personal data is cached by a CDN or shared cache. | Set appropriate cache policies, partition cache keys by permissions, or disable caching for sensitive content. |

Checking only the final rendered UI is not enough. You must inspect initial HTML, API responses, hydration data, JavaScript bundles, source maps, browser storage, and relevant telemetry records.

## 3. Server-side rendering and hydration

Server-side rendering (SSR) generates initial HTML on the server and sends it to the browser. Many frameworks also serialize the data needed for the client to hydrate the page and continue interacting. If a server component has access to secrets, passing the raw object across the boundary into a client component can cause secrets to appear in the HTML or hydration payload.

Unsafe example:

~~~text
serverData = {
    user: userRecord,
    billing: billingRecord,
    internalApiToken: serviceToken,
    permissions: internalPermissionObject
}

renderClientPage(props = serverData)
~~~

Even if the component only displays the username, the framework may serialize all props or part of the object passed to the client. Never rely on the current component not reading a sensitive field to assume that field will not be transmitted.

The safe design is creating a dedicated DTO for the browser:

~~~text
publicPageData = {
    displayName: userRecord.displayName,
    avatarUrl: approvedAvatarUrl,
    planLabel: publicPlanLabel
}

renderClientPage(props = publicPageData)
~~~

The DTO must be built from an allowlist of publicly permitted fields. Avoid copying an entire entity and deleting a few sensitive fields, because entities evolve over time and new fields can appear. Separate client types clarify the data boundary.

In frameworks with server components and client components, understand the framework's serialization boundary precisely. Data used only on the server should remain on the server. When the client needs a privileged action, send a request to an authenticated and authorized server endpoint; the endpoint fetches the secret from server configuration and performs the operation on the client's behalf.

## 4. Do not place secrets in HTML in any hidden form

Secrets must not be placed in the following locations under the assumption that users will not see them:

- Hidden inputs or elements hidden via CSS.
- HTML comments or unrendered template content.
- `data-*` attributes, meta tags, or custom attributes.
- Script blocks containing JSON initial state.
- Inline JavaScript, global variables, or configuration attached to `window`.
- URLs, query strings, fragments, or form fields sent to the browser.
- Prefetched, preloaded, or pre-fetched content or responses intended for another component.

Unsafe HTML example:

~~~html
<input type="hidden" id="service-token" value="SERVER_SECRET">
<div data-api-key="SERVER_SECRET"></div>
<!-- internal credential: SERVER_SECRET -->
<script>
  window.initialState = { serviceToken: "SERVER_SECRET" };
</script>
~~~

All values above exist in the response and can be viewed by the user. Changing the input type, adding `display:none` CSS, or moving a secret into a comment does not change that.

HTML should contain only display data or client-side data allowed to be known. If a control value such as a CSRF token is needed, use only the mechanism specified by the framework or security architecture, bound to the appropriate session and limited in purpose. A CSRF token designed for the browser to send back on a specific request is not an API credential for calling arbitrary services; it still must be protected against XSS and not reused for other purposes.

## 5. Client state is not a secret store

Client-side state keeps the UI responsive and shares data between components. However, state can usually be inspected with DevTools, extensions, debugging tools, or same-origin JavaScript. Some libraries also persist state to `localStorage`, IndexedDB, or automatically attach state to error tracking reports.

Do not store the following in client state:

- Private keys, client secrets, server API keys, or service credentials.
- Refresh tokens or long-lived access tokens with broad privileges.
- Passwords, recovery codes, or authentication material.
- Session identifiers designed to be managed strictly server-side.
- Internal objects containing sensitive fields that the component does not need.

State is also not a trustworthy source for authorization decisions. Users can modify state in DevTools or send API requests directly without going through the UI. Hiding an admin button or setting `isAdmin=false` on the client does not replace server-side authorization. The server must authenticate the principal and verify permissions on every operation.

### 5.1 State management and debug tools

State libraries, query caches, and debug tools can store snapshots to assist development. If snapshots contain tokens or sensitive data, they can persist in memory, exported files, logs, or error reports.

- Put into state only the fields components genuinely need.
- Do not dump entire backend responses into stores if responses contain internal data.
- Disable or restrict state persistence for sensitive data.
- Configure DevTools and error reporting to scrub credential fields and sensitive payloads.
- Do not enable debug logging containing request headers, cookies, or response bodies in production.
- Clear state on session lifecycle events such as logout, account switch, or tenant switch, while invalidating the server-side session per policy.

Clearing state on logout reduces leftover data on shared devices, though it does not revoke a secret that was already copied. If a credential is exposed, it must be revoked or rotated on the server.

## 6. Tokens, cookies, and sessions in browser applications

Not every authentication architecture is identical. Choose a session management model suited to the application, while never turning the browser into a holder of long-lived credentials.

### 6.1 Prefer server-managed sessions when appropriate

For traditional web applications or the Backend for Frontend (BFF) pattern, the server can keep access tokens and refresh tokens server-side while the browser holds only a session cookie with appropriate attributes:

- **`HttpOnly`:** page JavaScript cannot read the cookie via `document.cookie`.
- **`Secure`:** the cookie is transmitted only over HTTPS connections.
- **`SameSite`:** reduces automatic cookie transmission in certain cross-site requests; select `Strict`, `Lax`, or `None` based on business flows.
- **`Path` and `Domain`:** scope the cookie to the required application surface.
- **Expiration:** enforce reasonable lifetimes, rotate sessions, and invalidate on logout or security events.

`HttpOnly` cookies reduce cookie theft via JavaScript, though they do not prevent XSS from performing actions on the user's behalf within the active session. Because cookies are automatically attached by the browser, appropriate CSRF protections—such as `Origin` checks, designed CSRF tokens, `SameSite`, and verification of state-changing requests—remain required.

### 6.2 When the browser needs an access token

Some SPAs or applications integrating with an identity provider may need an access token on the client. In those cases:

- Use tokens with minimal audience and scope, short lifetimes, and proper revocation support.
- Never place refresh tokens or client secrets in HTML, bundles, or `localStorage`.
- Carefully evaluate token storage; in-memory storage avoids long-term persistence across sessions but remains readable by XSS.
- Use Authorization Code Flow with PKCE for public clients per the identity provider's guidance.
- Do not treat CORS as a token protection mechanism; CORS does not stop users from reading data the browser legitimately received.
- Maintain a plan for handling compromised tokens, rotation, and revocation.

If the architecture does not require JavaScript to hold access tokens directly, a BFF often narrows where tokens appear. No client-side storage mechanism can be claimed safe against XSS; any token usable by JavaScript can be abused by malicious code in the same origin.

## 7. Embedding secrets in JavaScript bundles and build configuration

Frontend environment variables are typically substituted at build time. Some tools expose only variables with specific prefixes, yet that prefix is merely a convention for bundling data into the build, not a security control.

Dangerous example:

~~~text
PUBLIC_PAYMENT_SECRET = environment.PAYMENT_PRIVATE_KEY
bundleConfig.paymentSecret = PUBLIC_PAYMENT_SECRET
~~~

Once the build completes, the value can appear as a string literal in JavaScript bundles, source maps, or downloaded config files. Minification, obfuscation, or code splitting does not keep that value secret.

Required controls:

1. Separate server configuration and browser configuration into two distinct schemas or sources.
2. Bundle only values verified as public, such as public endpoints or public client identifiers.
3. Never apply prefixes like `PUBLIC`, `VITE_`, `NEXT_PUBLIC_`, or similar to secrets.
4. Scan bundles, source maps, and build artifacts for credential strings before release.
5. Restrict access to source maps if they contain internal details; however, never rely on hiding source maps to protect secrets.
6. Manage secrets in a secret manager or server runtime config, granting least privilege to the processes that need them.

If a key must reside in the browser to call a public API, restrict allowed domains, APIs, quotas, and permissions at the provider. That value must be treated as public with monitoring, abuse limits, and rotation.

## 8. API servers using secrets on the browser's behalf

When the browser needs to interact with an external service requiring private credentials, the server should act as an intermediary. The browser sends an authenticated business request; the server validates input, permissions, and limits, then makes the upstream request using server-stored credentials.

~~~mermaid
flowchart TD
    A[Browser sends business request] --> B[Server authenticates session]
    B --> C[Validate input and check permissions]
    C --> D[Server retrieves credential from secret store]
    D --> E[Server calls upstream with least privilege]
    E --> F[Validate response and filter fields]
    F --> G[Return public DTO to browser]
~~~

For example, the frontend needs to display shipping status from a carrier. Never embed the carrier's API key in JavaScript. The browser calls an application endpoint with the order ID; the server verifies the user is authorized to view that order, calls the carrier with the server-side API key, and returns only the selected status and estimated delivery time.

The intermediary endpoint must not become an arbitrary proxy. It must:

- Authenticate the caller and authorize the specific resource.
- Validate client-supplied identifiers, URLs, or parameters.
- Call only configured hosts and APIs to prevent server-side request forgery.
- Enforce request rate limits, response size limits, timeouts, and retry bounds.
- Never forward authentication headers arbitrarily from client to upstream.
- Filter responses using an allowlist, stripping credentials and internal metadata.
- Log status and correlation IDs without logging secrets.

## 9. Protecting responses, caches, and rendered data

Even when HTML contains no credentials, responses can still hold personal data or business data that others must not view. The server needs explicit caching policies per response type:

- For pages or APIs containing personal data, sessions, or sensitive information, consider `Cache-Control: private, no-store` based on security and UX requirements.
- Never allow CDNs or shared caches to store responses under a shared URL if contents depend on the user or tenant and the cache key is not properly partitioned.
- Never place tokens or sensitive data in URLs, as URLs can appear in browser history, access logs, analytics, and `Referer`.
- When using prefetching, service workers, or Cache Storage, verify which responses are stored and who can read them back.
- On logout or account switch, clear relevant client data and ensure the server stops returning stale session data.
- Set an appropriate `Referrer-Policy` to minimize path or query string leaks to other origins; best practice is omitting secrets from URLs from the start.

`Cache-Control` does not replace authorization. Every data-fetching request still requires authentication and permission checks. A `no-store` response also cannot stop an authorized recipient from taking screenshots or saving copies; the goal is reducing unintended retention and preventing cross-user sharing via intermediary caches.

## 10. Output encoding and XSS controls remain necessary

Not rendering secrets reduces data exposure, yet the application must still handle all data permitted for display according to context. Usernames, error messages, filenames, and upstream content can contain user-controlled characters.

- HTML text must be escaped via template engines or text-setting APIs.
- HTML attributes need proper encoding and attribute names must be application-controlled.
- URLs must be parsed, checked for permitted schemes/hosts per policy, and encoded in attributes when embedded in HTML.
- JavaScript should receive data through safely serialized structures or DOM APIs; avoid string concatenation into scripts.
- JSON responses require standard serializers and accurate `Content-Type`.
- User-generated HTML content requires a dedicated allowlist sanitizer if the product genuinely permits HTML.

Do not use output encoding to try to keep a secret inside HTML. Encoding only protects syntax at the sink; users can still read and decode encoded values. If a value must remain secret, do not send it to the browser.

## 11. Detecting and responding when secrets have been rendered

Preventive controls must be paired with detection. Build checks into CI/CD and selective runtime checks:

- Scan JavaScript bundles, source maps, public config files, and release artifacts with secret-detection tools.
- Test SSR and hydration responses to verify sensitive fields are absent.
- Inspect the DOM, browser storage, and state snapshots across login, logout, tenant-switch, and upstream-error scenarios.
- Test API responses using accounts with different privilege levels to detect cross-user data leaks.
- Audit logs, analytics, session replay, and error reporting for captured credentials.
- Alert when a public endpoint returns internal fields or response sizes spike unusually.

If a secret is found in HTML, bundles, state, or logs:

1. Identify the credential type, privilege scope, exposure window, and affected releases.
2. Revoke or rotate the credential at the issuing system; remove the old secret from active configuration.
3. Audit access logs and anomalous activity across the relevant timeframe.
4. Remove or replace artifacts, caches, source maps, and telemetry records containing the secret where possible.
5. Fix the data flow so the secret no longer crosses the browser boundary.
6. Add regression tests for SSR, hydration, bundles, APIs, and state to prevent recurrence.

Removing a string from the DOM or deploying a new bundle does not revoke a credential already copied by users or third parties. Treat the credential as compromised and rotate it according to incident procedures.

## 12. Review checklist

- [ ] No passwords, private keys, client secrets, server API keys, or refresh tokens appear in HTML responses.
- [ ] SSR passes only allowlisted DTOs into client components.
- [ ] Hydration payloads contain no server objects or unnecessary sensitive fields.
- [ ] JavaScript bundles, source maps, and public configs contain no secrets.
- [ ] Client state and query caches hold only required data; credentials are not persisted.
- [ ] `localStorage`, `sessionStorage`, IndexedDB, and Cache Storage contain no long-lived secrets.
- [ ] Session cookies use appropriate attributes; CSRF is addressed per architecture.
- [ ] The server checks authorization on every request; client state or permission flags are never trusted.
- [ ] Intermediary APIs use server-side credentials, restrict upstreams, and filter responses.
- [ ] Caches and CDNs never share sensitive responses across users or tenants.
- [ ] URLs, logs, analytics, and error reporting do not collect credentials.
- [ ] Automated tests inspect HTML, hydration, bundles, API responses, and state.
- [ ] A revocation/rotation procedure exists when leakage is detected.

The browser must be treated as a public environment with respect to any data it receives. When the server retains credentials, filters data at the server/client boundary, checks permissions on every request, and sends only minimal DTOs, the application reduces the risk of leaking secrets via HTML, JavaScript, hydration, and client state. All data approved for delivery must still be properly encoded for its rendering context.
