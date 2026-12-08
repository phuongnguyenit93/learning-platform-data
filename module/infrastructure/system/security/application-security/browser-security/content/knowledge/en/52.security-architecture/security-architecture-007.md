# Client-side trust

Client-side trust is how we determine which data, state, and actions inside a browser can be trusted, to what degree, and within what scope. A web application runs on a device controlled by the user: users can open DevTools, modify JavaScript, alter the DOM, call APIs directly, replay requests, or edit storage data. Extensions, third-party scripts, and website content can also affect the page.

Therefore, all data arriving from the browser must be treated as untrusted input when the server uses it to make access control decisions or modify data. The UI can hide buttons, validate forms, and display status to improve user experience; final security decisions must be verified by an authoritative server component.

In the browser security module, this topic connects directly with origins, the Same-Origin Policy, CORS, cookies, XSS, CSRF, CSP, Trusted Types, service workers, and extensions. Understanding trust boundaries helps avoid two common mistakes: believing client-side code cannot be tampered with, or assuming same-origin means all data from the page is trustworthy.

## Trust model of a web application

A web application typically spans multiple zones with different privileges and responsibilities:

~~~mermaid
flowchart LR
    U[User and device] --> B[Browser]
    E[Extensions / third-party scripts] --> B
    B -->|HTTPS request| S[Application server]
    S --> A[Authentication and authorization]
    A --> D[(Database / internal services)]
    B -->|HTML, CSS, JavaScript| UI[DOM and UI]
    UI -->|Data and actions| B
~~~

- **User and device:** users control their device, browser profile, DevTools, and installed extensions. Devices may also be affected by malware or endpoint management software.
- **Browser:** enforces Same-Origin Policy, CORS, CSP, cookie rules, and sandboxing mechanisms by design. Browsers establish useful boundaries, yet do not turn page data into trusted data.
- **Application JavaScript and DOM:** frontend code can validate inputs and state to assist the UI. Users can modify code, call other functions, or bypass those checks.
- **Extensions and third-party scripts:** may carry different privileges from the page, or be loaded into the page per configuration. Treat them as components with distinct risks.
- **Server:** authenticates identity, verifies permissions, validates data, and decides whether operations are allowed.
- **Database and internal services:** receive only operations already validated at the server layer; never depend on flags sent up by the browser.

This model does not mean browsers are wholly untrusted in every aspect. Browsers enforce their security policies, yet applications cannot assume users cannot alter client-side state. Define boundaries precisely: what the browser guarantees, what the server must verify, and what is merely UI convenience.

## Principle: the client can request, the server decides

Clients can send requests such as "view invoice", "update profile", "create transaction", or "delete account". The server must independently establish who the caller is, whether they have permission to perform that action on the specific resource, and whether the data is valid.

Insecure example: the frontend sends `isAdmin` and the server trusts that value.

~~~javascript
// Insecure: the client self-declares its own privileges.
await fetch('/api/users/123/delete', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ isAdmin: true })
});
~~~

Users can alter the request to `isAdmin: true`, invoke the API with curl, or send requests from another script. The server must never use this field to grant privileges.

Proper design derives identity from verified credentials, loads permissions from an authoritative source, and verifies permissions against the resource:

~~~javascript
app.delete('/api/users/:userId', requireAuthenticatedUser, async (req, res) => {
  const target = await users.findById(req.params.userId);
  if (!target) return res.sendStatus(404);

  const canDelete = await authorization.can(
    req.user,
    'user:delete',
    target
  );

  if (!canDelete) return res.sendStatus(403);

  await users.delete(target.id);
  return res.sendStatus(204);
});
~~~

`requireAuthenticatedUser`, `users`, and `authorization` are hypothetical application components. The key point is that the route itself verifies identity and permissions on the target object before mutating data. Never use a client-supplied ID to infer user access permission; IDs only identify the resource to check.

Every sensitive API requires server-side authorization, even if the corresponding button is shown only to administrators. Hiding buttons makes the UI cleaner, yet never stops users from calling the endpoint directly.

## What the client can and cannot prove

| Client-side component | Suitable for | Must not be used as sole proof for |
|---|---|---|
| Show/hide buttons by role | Adjusting UI display | API or resource access permission |
| Form validation | Fast feedback for users | Valid or safe data on the server |
| `localStorage` / `sessionStorage` | Storing preferences and non-sensitive state | Roles, prices, ownership, long-lived tokens, or approved status |
| JavaScript route guards | Navigation and UX | Actual access control |
| Browser JWT decoding | Reading claims for UI display | Valid signature, unexpired token, or server-confirmed permissions |
| CORS | Restricting cross-origin JavaScript from reading responses | Authentication, authorization, or blocking all cross-site requests |
| CSP | Reducing certain content load/execution paths | Replacing output encoding or server-side permission checks |
| HTTPS | Protecting data in transit and authenticating server via TLS | Proving the client or device is uncompromised |

Client-side measures remain valuable. They reduce accidental errors, improve UX, curb certain payloads, and shrink attack surfaces. What must be avoided is promoting a convenience check into a security boundary.

## Origin, Same-Origin Policy, and page boundaries

An origin is defined by the tuple of scheme, host, and port. Two URLs share the same origin only when all three components match. For instance, `https://app.example.com` and `https://api.example.com` have different origins even though they may share a site; `http://app.example.com` and `https://app.example.com` also have different origins.

The Same-Origin Policy restricts how a document or script interacts with resources on another origin. CORS lets a server declare certain origins allowed to read cross-origin responses. These mechanisms protect boundaries between websites, yet do not certify that data generated by the page itself is safe.

For example, an application might read `displayName` from the DOM. That value could originate from user input, a third-party script, or an extension. The page and API sharing an origin does not prove the value was validated. The server must still validate data against schema and usage context.

### CORS is not authorization

Suppose an API returns `Access-Control-Allow-Origin: https://app.example.com`. That permits JavaScript from the specified origin to read responses per CORS policy. It does not mean requests can originate only from that origin, nor does it mean the user is authenticated or authorized for the resource.

The server must verify credentials, permissions, and data on every request. In particular, CORS does not replace CSRF protection for endpoints using auto-attached cookies. A cross-site request can still produce side effects even when the attacking page's JavaScript cannot read the response.

## Data from the client is untrusted data

Client-side data sources to inspect include:

- Query strings, path parameters, fragments, and user-controlled URLs.
- Form fields, contenteditable elements, file metadata, and clipboard data.
- DOM attributes, text nodes, datasets, and values inserted by other scripts.
- `postMessage`, extension messaging, BroadcastChannel, and event payloads.
- `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and service worker caches.
- API responses, including same-origin APIs, if original data was supplied by users or external systems.
- Data from analytics, tag managers, widgets, CDNs, and third-party scripts.

The server must validate type, length, value range, inter-field relationships, and object permissions. The frontend should also validate for early feedback, yet the server must repeat checks because the client can be bypassed.

Not all data needs special characters stripped. Validation determines whether data conforms to business rules; encoding handles data safely in output contexts; sanitization is appropriate only when the product needs to accept a constrained subset of HTML or markup. Conflating these three tasks easily introduces vulnerabilities.

## DOM and client-side trust

JavaScript can modify the DOM in many ways. Dangerous sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`, and script URLs can turn untrusted data into HTML or executable code.

When rendering plain text, use text APIs:

~~~javascript
const output = document.querySelector('#message');
output.textContent = userSuppliedMessage;
~~~

Do not insert untrusted data into HTML via string concatenation:

~~~javascript
// Insecure if userSuppliedMessage contains markup or event attributes.
output.innerHTML = `<p>${userSuppliedMessage}</p>`;
~~~

If rich text must be displayed, use a maintained sanitizer with an explicit allowlist configuration and test it in context. CSP and Trusted Types can add defense layers: CSP restricts script sources and execution behaviors; Trusted Types helps govern certain DOM sinks. Neither replaces handling data properly right at sources and sinks.

### Third-party scripts and extensions

Third-party scripts running in a page typically inherit the page's JavaScript privileges and can read the DOM accessible to the page. If scripts are granted broad permissions or loaded dynamically from broad sources, a vendor change can impact the application. Restrict scripts, vet vendors, use Subresource Integrity when appropriate, and avoid granting unnecessary privileges.

Extensions can hold their own permissions through manifests and browser APIs. A content script in an isolated world does not share JavaScript variables with the page, yet still operates on the shared DOM. DOM data read by an extension can still be controlled by the page. Never put sensitive data into the DOM assuming only trusted extensions can read it.

## Client-side storage is not a trusted store

`localStorage`, `sessionStorage`, IndexedDB, and Cache Storage reside on the user's device. They can be edited via DevTools, read by same-origin scripts with access, cleared by the user, or tampered with by extensions and malware.

Never store values used to grant privileges such as:

- `isAdmin`, `isPaid`, `canDelete`, or client-assigned roles.
- Product prices, balances, limits, payment statuses, or approval statuses used for server decisions.
- Long-lived secrets, private keys, or passwords in readable form.
- Session identifiers or long-lived refresh tokens in JavaScript storage when safer architectures exist.

You may store UI preferences, themes, filters, onboarding state, or non-sensitive data caches. When reading them back, the application must still handle tampered or corrupted data; never inject storage contents straight into HTML.

### Role in storage example

~~~javascript
// Used only for UI display; not access control.
const displayRole = localStorage.getItem('displayRole');
adminMenu.hidden = displayRole !== 'admin';
~~~

Even if a user edits `displayRole` to `admin`, admin APIs must continue returning `403` when the authenticated identity lacks permission. The frontend should derive display roles from authenticated responses to keep UI consistent, while the server still checks permissions for every action and resource.

## Tokens, cookies, and sessions

Applications typically use session cookies or tokens to bind requests to identities. Storing and transmitting credentials requires balancing XSS resistance, CSRF protection, revocation capability, and user experience.

### Session cookies

Session cookies should generally carry appropriate attributes:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`Secure` requires sending the cookie over secure connections; `HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`; `SameSite` restricts certain cross-site cookie-sending contexts. The `__Host-` prefix requires Secure, Path `/`, and no Domain in browsers supporting this rule.

`HttpOnly` cookies reduce direct theft of session cookies via JavaScript, yet XSS can still perform actions within the user's session by sending requests from the page. Therefore, XSS prevention, CSRF protection, permission checks, and verification of sensitive actions remain necessary.

### Client-side tokens

Never treat browser-side JWT decoding as proof of a valid token. Decoding only reads the payload; the server or resource server must verify signature, issuer, audience, expiration, algorithm, and required claims against trusted configuration. Never trust roles or permissions merely because they appear in a client-supplied JWT if the token has not been verified.

When using access tokens, restrict lifetimes and scopes, protect transport channels, avoid logging tokens or placing them in URLs, and maintain revocation/rotation plans. For web applications, the Backend for Frontend (BFF) pattern can hold access/refresh tokens server-side and use protected session cookies to keep tokens out of JavaScript. BFFs still require CSRF protection and server-side authorization.

## CSRF and browser-initiated requests

Browsers can automatically attach matching cookies to requests. Consequently, another website can attempt to make the browser send requests to an authenticated application. This is the foundation of CSRF.

Defense layers may include:

- `SameSite` cookies selected appropriately for application flows.
- Session-bound CSRF tokens or an equivalent request verification mechanism.
- Server-side `Origin` and, when needed, `Referer` checks for state-changing operations.
- Fetch Metadata such as `Sec-Fetch-Site` as supplemental context signals.
- Never using GET for data-modifying operations.
- Re-authenticating the user or requiring additional confirmation for high-impact actions.

Do not rely on CORS as the sole CSRF defense. Requests can be sent even when another page's JavaScript cannot read the response. The server must check tokens, context, and permissions before modifying data.

## `postMessage` and cross-origin communication

`window.postMessage` enables browsing contexts to exchange data. Because messages can come from another frame or window, the receiver must verify origin, source, and schema before processing.

Example sending a message with a concrete target:

~~~javascript
const partnerWindow = document.querySelector('#partner-frame').contentWindow;
partnerWindow.postMessage(
  { type: 'REQUEST_STATUS', requestId: 'req-42' },
  'https://partner.example.com'
);
~~~

Example receiving a message:

~~~javascript
window.addEventListener('message', (event) => {
  if (event.origin !== 'https://partner.example.com') return;
  if (event.source !== partnerWindow) return;

  const message = event.data;
  if (!message || typeof message !== 'object') return;
  if (message.type !== 'STATUS_RESULT') return;
  if (typeof message.requestId !== 'string') return;
  if (typeof message.status !== 'string') return;

  renderStatusAsText(message.status);
});
~~~

Origin must be compared exactly; never use `endsWith('example.com')` or substring checks. Schemas must bound length and value ranges; structurally valid data can still carry malicious content. If a message triggers a sensitive action, the server must still authenticate and authorize the corresponding request when received.

Never use `'*'` as `targetOrigin` when sending sensitive data. For sandboxed iframes with opaque origins, verification approaches differ; design around the supported sandbox config and protocol rather than bypassing checks just to make messages pass.

## APIs and server-side permissions

A secure API never relies on UI state. Every request should pass through these steps:

1. Authenticate credentials and establish identity.
2. Verify session, token, issuer/audience/expiry, or corresponding login state.
3. Validate inputs against schema, type, length, and value range.
4. Load the resource from an authoritative data source.
5. Check permissions on the exact action and exact resource.
6. Execute the operation consistently under least privilege.
7. Record appropriate audit events without logging secrets or excess data.

For instance, `POST /api/orders/123/refund` must not be allowed merely because the frontend shows a Refund button. The server must verify the user has permission to refund order `123`, whether the order's state permits refunding, whether the amount and currency are valid, whether the action was already processed, and whether extra confirmation is required.

This also prevents IDOR/BOLA: do not merely check that the user is logged in, verify they have permission on the specified object. Never trust `ownerId` or `tenantId` sent by the client; retrieve ownership from server data or compare against authenticated identity.

## Testing client-side trust boundaries

Testing must demonstrate that client tampering cannot bypass server controls and untrusted data never becomes executable code.

| Test | Action | Expected result |
|---|---|---|
| Edit role in storage | Change `displayRole` or `isAdmin` in DevTools | UI may change; sensitive APIs still reject if server has not granted permission |
| Direct API call | Send request with curl or DevTools bypassing UI | Server authenticates and authorizes just like normal requests |
| Swap object ID | Change resource ID to another user's object | Server returns non-disclosing result and blocks unauthorized operation |
| Alter price/amount | Modify amount, price, or discount in request | Server recalculates from authoritative data and enforces business rules |
| Tamper form | Bypass JavaScript validation, send wrong types or out-of-range fields | Server rejects invalid data |
| DOM injection | Supply benign markup to fixtures and inspect sinks | Content rendered as text or handled by sanitizer; no script execution |
| Spoofed message | Send `postMessage` from another origin or invalid schema | Handler ignores or rejects message |
| CSRF | Craft cross-site request in test environment | Server rejects state-changing action lacking valid CSRF protection |
| CORS | Attempt to read response from disallowed origin | Browser denies JavaScript read; server still enforces permissions and side effects |
| Cleared storage | Clear local storage/cache or open fresh profile | App recovers state safely from server or prompts re-authentication |

Test in authorized environments using synthetic accounts and data. Never attempt to tamper with data or call APIs on other users' accounts without approved testing scope.

### Playwright authorization testing example

The example below assumes a standard logged-in user and an admin API protected on the server:

~~~javascript
import { test, expect } from '@playwright/test';

test('client-side role changes do not grant server privileges', async ({ page }) => {
  await loginAsStandardUser(page);
  await page.goto('/account');

  await page.evaluate(() => {
    localStorage.setItem('displayRole', 'admin');
  });

  const response = await page.request.delete('/api/users/target-user');
  expect(response.status()).toBe(403);
});
~~~

`loginAsStandardUser` is an application test helper. In real systems, use test fixtures and standard-privilege test accounts; the API must identify the corresponding session and return `403` when the user lacks permission. This test proves server authorization does not depend on roles stored in local storage. Separate tests for authorized users are needed to confirm permitted functionality still works.

## Architectural patterns that minimize trust in the client

Several architectural patterns keep sensitive decisions on the server:

- **Backend for Frontend (BFF):** browser talks to a same-origin backend; BFF manages tokens server-side and enforces authorization before calling internal services.
- **Protected session cookies:** use Secure, HttpOnly, and appropriate SameSite cookies; add CSRF protection for state-changing requests.
- **Controlled server-side rendering:** server injects only data the user is authorized to view into HTML; never treat rendered data as secret from XSS or extensions.
- **Object-level API authorization:** verify permissions per resource and action, not just broad roles.
- **Action allowlists:** client sends structured business intent; server maps to permitted operations rather than accepting arbitrary function names, URLs, or commands.
- **Auditing and rate limiting:** log sensitive actions, detect abuse, and throttle requests per identity/resource.

No architecture eliminates client risks completely. XSS can act within the user's session; extensions can observe pages; devices can carry malware. Therefore, require re-authentication for critical actions, shorten credential lifetimes, alert on unusual activity, and maintain session revocation capability.

## Common misconceptions

| Misconception | Reality |
|---|---|
| Users cannot edit production JavaScript | Users can alter runtime, DOM, requests, and storage with standard tools |
| Hiding admin buttons is enough | APIs must verify permissions on the server for every action |
| Data in localStorage belongs to the app | Data lives on the user's device and can be modified by users or same-origin scripts |
| CORS protects APIs from all other websites | CORS mainly governs JavaScript response reads; requests and side effects need separate defenses |
| Successful JWT decode means valid token | Decoding does not verify signature, issuer, audience, expiry, or permissions |
| HttpOnly eliminates XSS impact | XSS can still perform actions inside the session even without reading cookies via JavaScript |
| Same-origin means trustworthy data | Data from DOM, storage, APIs, or users can still be untrusted |
| CSP replaces output encoding | CSP is a supplemental defense layer; contextual encoding/sanitization remains essential |
| Client validation blocks bad requests | Users can bypass JavaScript; the server must revalidate |

## Client-side trust design checklist

- [ ] Mapped data entering the browser from URLs, DOM, storage, APIs, messages, and third-party scripts.
- [ ] Client-side state or roles are never used as authorization grounds.
- [ ] All sensitive APIs enforce authentication and authorization on the server.
- [ ] Server checks permissions on specific objects to prevent IDOR/BOLA.
- [ ] Server validates schema, value ranges, and business constraints on every request.
- [ ] Untrusted values are contextually encoded or sanitized properly before rendering.
- [ ] Dangerous DOM sinks minimized; CSP and Trusted Types used as supplemental layers.
- [ ] Client storage holds no long-lived secrets or privilege-granting data.
- [ ] Cookies have `Secure`, `HttpOnly`, `SameSite`, and appropriate scope.
- [ ] Tokens are verified server-side; never rely on browser-side decoding.
- [ ] CSRF protection applied to cookie-based state-changing requests.
- [ ] `postMessage` validates exact origin, source, and schema; no wildcards for sensitive data.
- [ ] CORS configured for required origins only and never treated as authorization.
- [ ] Extensions, third-party scripts, and service workers evaluated for distinct privileges and boundaries.
- [ ] Tests cover storage/role tampering, direct API calls, object ID swapping, DOM injection, and cross-site requests.
- [ ] Auditing, rate limiting, session revocation, and extra verification implemented for high-risk actions.

## Self-check questions

1. Why must the server check permissions even when the frontend hides the admin button?
2. How does CORS differ from authorization and CSRF protection?
3. Which types of data in the browser must be treated as untrusted input?
4. Why do HttpOnly cookies still not eliminate the impact of XSS?
5. Why does decoding a JWT in the browser not prove the token is valid?
6. When receiving `postMessage`, which properties must be checked before processing?
7. How can a test prove that authorization truly lives on the server?

Client-side trust is about setting accurate expectations for the browser and frontend code. Use the client to assist user experience, perform early data checks, and reduce attack surfaces; keep authentication, authorization, and business decisions on the server. When designed around this boundary, tampering with JavaScript, storage, or requests cannot grant privileges the server never issued.
