# Session cookies and persistent cookies

In the chapter **Cookies, tracking, and analytics**, the key question is not only "how long does a cookie live?" but also **what purpose does the cookie serve, whom does it allow to identify the user, which parties is it shared with, and when must the data be deleted?** A short-lived cookie can still be used for tracking; a long-lived cookie can serve a legitimate feature. A privacy assessment must therefore combine lifetime, content, usage, and sharing scope.

This lesson belongs to the **SECURITY_DATA_PROTECTION_PRIVACY** module: protecting personal data across its lifecycle, applying Privacy by Design, data minimization, transparency with users, managing sharing, retention, deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **session cookies** and **persistent cookies** based on HTTP expiration attributes.
2. Explain why *cookie lifetime* differs from *server-side authenticated session lifetime* and *tracking purpose*.
3. Read, design, and delete cookies with `Expires`, `Max-Age`, `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes.
4. Choose appropriate cookie policies for login, "remember me", shopping carts, UI preferences, and analytics.
5. Verify consent (where required), withdrawal capability, authorization, retention periods, and identity-linkage risks across visits.

## 2. What is a cookie?

An **HTTP cookie** is a name–value pair with attributes that a server asks a browser to store via the `Set-Cookie` header (or created via permitted browser-side APIs). When sending conditions are met, the browser attaches the cookie to the `Cookie` header of subsequent HTTP requests.

Example of a simple flow:

```mermaid
sequenceDiagram
    participant U as Browser
    participant S as Server
    U->>S: POST /login
    S-->>U: 200 OK + Set-Cookie: session_id=...; HttpOnly; Secure
    Note over U: Browser stores cookie per attributes
    U->>S: GET /account + Cookie: session_id=...
    S-->>U: 200 OK (verify session on server)
```

A cookie is only a **vehicle for storing and transmitting data**. It can store a session ID, a language preference, or an analytics ID; a cookie by itself does not confirm that a user is authorized to access resources. Authentication, authorization, and session termination must be verified in server-side systems.

### 2.1. What does a cookie contain?

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `__Host-session`: cookie name with the `__Host-` prefix to constrain declared scope when supported and enforced by the browser.
- `RANDOM_OPAQUE_VALUE`: illustrative value; real systems use unpredictable tokens with lifecycle controls.
- `Path=/`: path to which the cookie applies; not a security boundary replacing authorization.
- `Secure`: requires sending over secure connections per the browser's cookie mechanism; does not encrypt cookie contents.
- `HttpOnly`: prevents JavaScript from accessing the value via `document.cookie`; does not prevent the cookie from being sent automatically with HTTP requests.
- `SameSite=Lax`: restricts certain scenarios where the cookie is sent in cross-site requests, helping mitigate some CSRF risks.

The cookie above **has no `Expires` or `Max-Age`**, so it is classified as a session cookie. Details on lifetimes are explained in the following sections.

## 3. Session cookies: tied to the active browser session

A **session cookie** is a cookie without a fixed lifetime declared via `Expires` or `Max-Age`. Under the browser cookie model, it is typically retained until the browser session ends.

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=7Qj_example_random; Path=/; Secure; HttpOnly; SameSite=Lax
```

### Characteristics

- Has no expiration timestamp declared via `Max-Age` or `Expires`.
- Suitable for information needed while the user is using the browser, such as a login session ID or temporary state.
- Typically deleted when the browser session ends, **but do not assume closing a window or restarting the browser guarantees deletion**. Session restore features can retain session cookies.
- May be deleted earlier by the user, browser policies, private mode, resource limits, or anti-tracking mechanisms.
- **Does not automatically become invalid when the user clicks Logout** unless the application destroys the session server-side and deletes the corresponding cookie in the browser.

**Key takeaway:** "session cookie" only describes how the browser stores the cookie. A server can still expire an authenticated session after a few minutes regardless of whether the cookie remains in the browser; conversely, if the server does not enforce session controls, relying on closing the browser to end a login is risky.

## 4. Persistent cookies: declared expiration

A **persistent cookie** has an expiration set via `Max-Age` or `Expires`, so it can persist across multiple browser open/close cycles as long as it has not expired or been deleted early.

```http
Set-Cookie: site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
```

This example sets a maximum lifetime of **2,592,000 seconds = 30 days** for a language cookie. The name and value are illustrative; actual lifetimes must fit the purpose and retention policy.

Alternative form:

```http
Set-Cookie: site_lang=vi; Expires=Wed, 30 Dec 2026 00:00:00 GMT; Path=/; Secure; SameSite=Lax
```

`Max-Age` specifies the number of seconds from when the cookie is set, whereas `Expires` is an absolute expiration timestamp in HTTP date format. If **both** are present and supported by the browser, **`Max-Age` takes precedence**. Clock-skew handling for `Expires` can vary across browsers; prefer `Max-Age` when expressing a duration.

### Characteristics

- Can preserve UI choices across multiple visits or maintain a "remember me" feature, if protected appropriately.
- Expiration in the browser **does not delete** corresponding data stored on the server or at an analytics provider.
- May be deleted **before** its declared expiration by the user, browser, tracking-blocking policies, or private environments.
- Long lifetimes can increase the ability to link multiple visits to build behavioral profiles; risk also depends on the ID, recipients, and processing context.

## 5. Quick comparison

| Criterion | Session cookie | Persistent cookie |
|---|---|---|
| How to identify | No `Expires` and no `Max-Age`. | Has `Expires` or `Max-Age`. |
| Expected lifecycle | Until the browser session ends. | Until the declared expiration time/duration. |
| Can survive browser restart? | **Possibly**, if the browser restores the session. | **Possibly**, if not yet expired or deleted. |
| Common scenarios | Login sessions, temporary workflow state. | Language preference, device memory, "remember me", some forms of analytics. |
| Is it a legally "essential" cookie? | **Cannot be concluded from lifetime alone.** | **Cannot be concluded from lifetime alone.** |
| Prevents user tracking? | **Not inherently.** A session ID can still identify/link behavior within a session. | **Not inherently.** Long-lived IDs often increase linkability. |
| Needs protection against theft? | Yes, especially authentication cookies. | Yes, especially long-lived tokens or linkable IDs. |
| Does deleting in browser delete server data? | No. | No. |

The proper way to classify is based on **lifecycle attributes**; assessing necessity, tracking purpose, consent requirements, and data retention periods must be done **separately**.

## 6. Three commonly confused concepts

### 6.1. Browser session vs. authenticated session

- **Browser session:** a cookie storage lifecycle concept determined by the browser.
- **Authenticated session:** the state in which a user is recognized by the server, typically tied to a session token/ID with an expiration policy.
- **Cookie lifetime:** how long the browser may keep/send the cookie value; it does not solely decide when the server stops trusting that value.

For example: a server sets a session cookie, but the server-side session has a 15-minute idle timeout and an 8-hour absolute limit. The browser may still hold the cookie after 15 minutes, yet new requests must still be rejected once the session expires. These numbers are **illustrative only**, not a mandatory standard for every product.

### 6.2. Cookie persistence vs. tracking persistence

A cookie's ID may disappear after deletion, yet behavior can still be linked via server data, accounts, device IDs, `localStorage`, caches, or other identifying signals. Conversely, a long-lived language preference cookie without personal IDs may pose less risk than a short-lived tracking cookie carrying a stable identifier.

**Do not evaluate privacy solely by deleting or reducing `Max-Age`.** Inspect data across other collection points and recipients.

### 6.3. First-party/third-party vs. session/persistent

- **First-party** and **third-party** describe the site/context relationship between where a cookie is set or sent and the site the user is visiting; one must also distinguish "site" and "origin" models in modern attributes.
- **Session** and **persistent** describe cookie lifetime.

A first-party cookie can still be used for behavioral analytics or advertising; a third-party cookie can also support contextually necessary embedded features. Modern browsers may restrict third-party cookies under their own policies, so storing/sending them cannot be relied upon by default.

## 7. `Set-Cookie` attributes affecting security and privacy

| Attribute | Role | Implementation notes |
|---|---|---|
| `Max-Age=<seconds>` | Limits lifetime in seconds; `Max-Age=0` expires the cookie. | Set the shortest duration sufficient for the purpose; if `Expires` is also present, `Max-Age` takes precedence. |
| `Expires=<HTTP-date>` | Absolute expiration timestamp. | Depends on clock and user-agent handling; does not replace server-side deletion. |
| `Secure` | Restricts sending to secure connections. | Use for authentication cookies and sensitive data; actual HTTPS is still required. |
| `HttpOnly` | Prevents client-side scripts from reading/writing the cookie via `document.cookie`. | Reduces one XSS theft channel; does not stop XSS from sending requests with existing cookies. |
| `SameSite=Strict` | Restricts sending cookies on many requests from cross-site contexts. | Stronger against CSRF in some flows; may affect navigation/login flows. |
| `SameSite=Lax` | Allows certain appropriate top-level navigations while restricting many cross-site requests. | Often a balanced choice; application-appropriate CSRF defenses are still needed. |
| `SameSite=None` | Allows sending cookies in cross-site contexts when permitted by the browser. | Must be paired with `Secure` in modern browsers; does not guarantee bypassing third-party cookie blocking policies. |
| No `Domain` declared | Cookie belongs only to the setting host (host-only). | Generally preferred to limit sharing scope across subdomains. |
| `Domain=example.test` | Expands scope to the domain and eligible subdomains. | Increases exposure to subdomains; do not use to bypass authorization. |
| `Path=/foo` | Restricts the URL paths where the cookie is sent. | Only a matching mechanism; **not** a security boundary. |
| `Partitioned` | Requests storing the cookie in a top-level-site-partitioned jar in supporting implementations. | Requires `Secure`; support and effects vary by browser; does not replace purpose/consent review. |

### 7.1. Cookie name prefixes help prevent weak configurations

For example, the name **`__Host-session`** combines `Secure`, `Path=/`, and **no `Domain`** so the cookie is bound to the host in browsers enforcing prefix rules. This limits certain risks from subdomains.

```http
Set-Cookie: __Host-session=opaque_random; Path=/; Secure; HttpOnly; SameSite=Lax
```

The **`__Secure-`** prefix requires `Secure` when supported by the browser, but lacks the strict host/path constraints of `__Host-`. Do not rely solely on name strings if the client environment does not enforce these rules. Prefixes and security attributes **do not replace** server-side authentication, authorization, and session management.

### 7.2. `SameSite` is not a "consent switch"

`SameSite` partially controls cookie behavior in cross-site contexts to help prevent CSRF and reduce unintended cookie transmission. It **does not** determine whether a cookie is permitted to be set for analytics/advertising. A `SameSite=Strict` cookie can still be used to build a behavioral profile of a user on a single site.

Do not confuse CSRF with XSS: `SameSite` helps with CSRF, `HttpOnly` reduces script-based cookie reading, and `Secure` restricts transport. Full risk control also requires XSS prevention, server-side authentication, anti-CSRF tokens or origin verification where needed, and proper authorization.

## 8. Purpose-driven design scenarios

| Need | Suggested cookie type | Privacy/security design |
|---|---|---|
| Standard login | Session cookie containing an opaque session ID. | Appropriate `Secure`, `HttpOnly`, `SameSite`; server-side time limits, rotate ID on login, and destroy session on logout. |
| "Remember me" option | Persistent cookie, actively chosen. | Prefer a separate device-remembering token, rotate/revoke, reasonable lifetime; never use a password directly or a non-revocable long-lived access token. |
| Unauthenticated shopping cart | Session or persistent per described experience. | Minimize data, avoid storing personal details in cookie value, consider server-side cart retention limits. |
| Language/UI theme | Persistent cookie if needed across visits. | Store low-sensitivity values like `vi`, `en`, `dark`; avoid attaching unnecessary unique IDs. |
| Statistical analytics | Depends on model; may need no cookie or use cookies under applicable conditions. | Prefer aggregate metrics, minimize identifiers; assess legal basis, notice, consent, and retention. |
| Advertising/cross-site tracking | May be persistent or use multiple other techniques. | Strictly assess purpose, third-party sharing, consent requirements, and opt-out rights under applicable law. |
| Fraud prevention | Session or persistent depending on risk and needed linkage. | Document basis, minimize granularity, restrict recipients, retention, and lookup permissions. |

**There is no universal rule that "session cookies are exempt from consent while persistent cookies require consent."** Obligations regarding notice, consent, or processing basis depend on **purpose, necessity, technology type, recipients, and applicable law**, not solely on lifetime.

## 9. HTTP examples: login, remembering choices, and deleting cookies

### 9.1. Logging in with a session cookie

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-session=opaque_random_session_id; Path=/; Secure; HttpOnly; SameSite=Lax

{"login":"ok"}
```

The server stores a corresponding session record, potentially including creation time, idle expiration time, absolute expiration time, and revocation status. Set `HttpOnly` on session cookies so client-side scripts do not need to read authentication tokens.

When a user logs out, **two actions** are needed: (1) destroy/revoke the session on the server; (2) instruct the browser to delete the cookie.

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 9.2. Saving language for the next visit

```http
HTTP/1.1 200 OK
Set-Cookie: site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax
```

Language preferences can be controlled by both server and JavaScript if `HttpOnly` is not used; however, if only the server needs to read it, consider `HttpOnly` to reduce script exposure. Do not use this cookie as a tracking ID. Choose a lifetime matching real needs and disclose it in the appropriate notice.

### 9.3. Deleting a persistent cookie

```http
HTTP/1.1 204 No Content
Set-Cookie: site_lang=; Max-Age=0; Path=/; Secure; SameSite=Lax
```

To delete the exact cookie, send the name and **matching `Domain`/`Path` scope of the original cookie**. For example, if the original cookie had `Domain=example.test`, deletion must match that scope; a host-only cookie and a domain-scoped cookie with the same name can coexist under different constraints. If multiple cookies share the same name with different paths/scopes, handle each scope. `Secure`/`HttpOnly`/`SameSite` are not cookie identification criteria for deletion, though consistent configuration and HTTPS should be used.

**Important:** deleting a cookie in the browser does not automatically delete historical analytics, copies, or records on the server. If withdrawing consent requires stopping processing or deleting data under applicable law, the system must handle the relevant data and vendors separately.

## 10. Privacy when using cookies for analytics and tracking

A cookie can be personal data if its value or linkability with other information allows direct or indirect identification of a person. A long-lived random ID, combined with behavior logs, account info, IP, or partner data, can form a detailed profile.

### 10.1. Data flows to evaluate

```mermaid
flowchart LR
    A["User visits"] --> B["Browser holds cookie"]
    B --> C["Website / app receives cookie"]
    C --> D["Server log / session / analytics"]
    C --> E["SDK or other vendor"]
    D --> F["Retention / analysis / deletion"]
    E --> F
    G["Consent & withdrawal choices"] -.-> B
    G -.-> C
    G -.-> E
```

A Privacy by Design assessment should determine:

- **Purpose:** authentication, cart maintenance, security, statistics, or advertising; avoid reusing the same ID for unrelated purposes.
- **Data:** cookie name, data type, length, identifiability level, lifetime, and linked fields in server logs/analytics.
- **Accessing parties:** browser, website operator, SDK vendor, partners, and data analysts.
- **Basis and transparency:** describe in clear language device storage/reading and data processing; determine when consent must be obtained under applicable rules.
- **User choice:** how to reject before setting non-essential cookies, and how to withdraw or modify choices; choices must have real technical effect.
- **Retention:** cookie TTL, ID retention, log retention, dashboards, derived data, and vendor copies.
- **Impact assessment:** evaluate tracking extent, affected groups, inference risks, and multi-source linkage; conduct a DPIA/impact assessment when required.

### 10.2. Designing a proper consent flow

For example, if an analytics cookie **requires prior consent before use** under applicable rules:

1. Before a valid choice exists, the website does not set/read analytics cookies requiring consent and does not trigger equivalent tracking mechanisms.
2. The UI explains purposes, lifetimes, recipients, and choices at an appropriate level of detail.
3. Only when the user consents does the system activate the SDK and cookie for the approved purpose; record appropriate proof while minimizing data.
4. When the user rejects, do not activate those cookies/SDKs.
5. Upon withdrawal, stop the corresponding activity, delete deletable cookies within control, update the choice, and handle already collected data per legal requirements and applicable policy.

Do not merely hide the banner while continuing to send events with IDs to third parties. Similarly, a consent cookie storing only choice state should contain minimal values; avoid turning it into an unnecessary tracking ID. Remembering a refusal choice may require a dedicated cookie with a clearly explained purpose and lifetime.

### 10.3. Limitations of cookie blocking

Browsers may restrict third-party cookies, partition storage, or purge data under anti-tracking policies. Mechanisms like `Partitioned` help isolate state per top-level site context, but **do not automatically make data anonymous and do not replace privacy obligations**.

Do not shift tracking to fingerprinting, `localStorage`, server IDs, or pixels to evade user choices. Assessments must cover **purpose and data flows**, regardless of the identifier storage technique used.

## 11. Governing cookie lifecycle and server-side data

A minimal operational matrix should include:

| Component | Control question | Evidence examples |
|---|---|---|
| Browser cookies | Do expiration attributes and sending scope match the purpose? | Cookie inventory, DevTools screenshots, automated tests. |
| Server sessions | Can session IDs be revoked? Are there idle and absolute timeouts? | Session store configuration, logout/expiration tests. |
| Logs and telemetry | Are cookie values or `Cookie` headers logged verbatim? | Redaction policy, gateway/APM/collector checks. |
| Consent/preferences | Do rejection and withdrawal appropriately prevent reading/writing? | Network/Storage tests across choice states. |
| Analytics vendors | Can SDKs, recipients, and data deletion requests be controlled? | Data flow diagrams, contracts, collection configs. |
| Data retention | Are there retention limits for session tables, event logs, profiles, backups? | TTL/cleanup jobs, retention policy docs. |
| Subject rights | Is there a way to locate and handle relevant data upon request? | Intake process, scope check, handling outcomes. |
| Product changes | Does adding an SDK or changing `Max-Age` require review? | Configuration history, approval checklist. |

For security, authentication cookie tokens should be unpredictable values, transmitted over HTTPS, narrowly scoped, rotated appropriately on authentication state changes, and revocable. **Persistent "remember me"** should not simply extend the original session ID indefinitely; use a dedicated token mechanism, track device metadata as needed, rotate tokens, support per-device revocation, and handle stolen tokens.

Cookie and server-side timelines must be **meaningfully synchronized**. If a cookie persists for 30 days while the server revokes it after 1 hour, the application must handle the user experience when the token expires; conversely, if the server retains state longer than the cookie, define when unneeded data should be purged.

## 12. Practical testing with DevTools and automated tests

### 12.1. Checking in the browser

With modern DevTools (section names may vary across browsers):

1. Open **Application/Storage → Cookies** to inspect name, value (do not screenshot/expose real tokens), Domain, Path, Expires/Max-Age, Secure, HttpOnly, SameSite, and Partitioned if supported.
2. In **Network**, open responses and inspect `Set-Cookie` headers; note that `HttpOnly` cookies are not visible via `document.cookie`, though they appear in DevTools' cookie management pane.
3. Verify subsequent requests send the `Cookie` header to the **exact** intended host, path, and site context.
4. Close/reopen the browser, enable session restore, and retest; **do not** use closing a single tab as the criterion for determining whether a session cookie has expired.
5. Test logout, server-side expiration, consent changes, analytics rejection, withdrawal, and local data deletion.
6. Re-run in private mode and browsers with tracking-blocking policies; record differences.

**Testing security:** do not copy real session cookie values into documentation, tickets, screenshots, or build logs. Capture only metadata and use dummy or properly masked tokens.

### 12.2. Functional test matrix

| Scenario | Expectation |
|---|---|
| Successful login | Session cookie exists without `Expires`/`Max-Age` if design uses this type; security flags are correct. |
| User clicks Logout | Cookie is instructed to be deleted and server session/token is revoked; replaying old token fails authentication. |
| Session expires due to inactivity | Requests even with the cookie present are rejected by the server / require re-login. |
| User selects "Remember me" | Persistent token appears with proper scope and lifetime, and is revocable; unchecking creates no long-lived token. |
| User changes language | Cookie stores exact value without unnecessary personal IDs; appropriate default behavior after expiration. |
| Analytics not yet consented (when consent is required) | No analytics cookies set/read or equivalent tracking sent. |
| Consent withdrawn | Prevents new collection; handles existing cookies and collected data per policy/regulations. |
| Browser restores session | Server still enforces idle/absolute timeouts, regardless of cookie restoration. |
| Same-name cookies with different `Path`/`Domain` | Properly deletes all managed variants; leaves no stale tokens behind. |
| New SDK added | Inventory cookies/SDKs and data flows; reassess recipients, purpose, and consent. |

### 12.3. Example test with mocked response headers

```javascript
// Illustrative code for HTTP testing: used on mocked response fixtures.
// Real systems must parse Set-Cookie headers per spec and test actual browser behavior.
const sessionHeader =
  "__Host-session=test_opaque; Path=/; Secure; HttpOnly; SameSite=Lax";
const persistentHeader =
  "site_lang=vi; Max-Age=2592000; Path=/; Secure; SameSite=Lax";

function hasAttribute(header, attr) {
  return header.split(";").slice(1)
    .some(part => part.trim().toLowerCase().startsWith(attr.toLowerCase()));
}

const noSessionExpiry =
  !hasAttribute(sessionHeader, "max-age=") &&
  !hasAttribute(sessionHeader, "expires=");
const hasPersistentExpiry =
  hasAttribute(persistentHeader, "max-age=") ||
  hasAttribute(persistentHeader, "expires=");

console.assert(noSessionExpiry);
console.assert(hasPersistentExpiry);
console.assert(hasAttribute(sessionHeader, "httponly"));
console.assert(hasAttribute(sessionHeader, "secure"));
```

This snippet checks only **illustrative header syntax**, and does not confirm that a browser accepts the cookie or sends it in the right context. Integration tests must use real browsers, test domains/paths, HTTPS, and corresponding consent scenarios.

## 13. Common implementation mistakes

| False assumption | Why it is wrong | How to handle |
|---|---|---|
| "Session cookies disappear as soon as a tab closes." | A browser session can span multiple tabs and be restored. | Design independent authentication expiration on the server. |
| "Persistent cookies always survive until `Expires`." | Users or browsers may delete/block them early. | Design fallback mechanisms and avoid hard dependency on cookies. |
| "Having `HttpOnly` eliminates XSS risk." | Malicious scripts can still issue requests in the user's context. | Combine XSS defense, authorization, CSRF protection, and session limits. |
| "Using `SameSite=None` ensures third-party cookies always work." | Browsers can restrict/block them; `None` requires `Secure`. | Test per browser and consider suitable architectures. |
| "Session cookies are inherently essential cookies." | Tracking/marketing purposes still require evaluation. | Classify by purpose, not lifetime. |
| "Deleting a cookie deletes personal data." | Logs and analytics records may still exist. | Manage lifecycle on both server and vendor sides. |
| "`Domain`/`Path` are authorization barriers." | These attributes only control sending/matching scope. | Authenticate and authorize on every API. |
| "Using a hashed ID makes the cookie anonymous." | Hashes can be guessed or linked with other sources. | Assess re-identification, minimization, and retention. |
| "Since cookies were rejected, the tracking SDK can send without cookies." | Data can still be collected via requests/other identifiers. | Control collection activity itself, not just cookie storage. |

## 14. Applied scenarios

### Scenario A — Logging out on a shared computer

A system uses an `HttpOnly` session cookie but does not revoke the session server-side when the user chooses "Logout." Later, the browser has session restore enabled.

**Question:** What is wrong? Where should it be fixed?

**Approach:** Do not rely on the cookie being a session cookie. Logout must destroy or revoke the session ID in the server store, instruct the browser to delete the cookie with the exact scope, prevent reuse of the old token, and test browser session-restore flows.

### Scenario B — Analytics cookie that lives only one hour

A website sets an analytics cookie with `Max-Age=3600` and sends user behavior to an external vendor. The development team concludes consent does not need review because the cookie is very short-lived.

**Question:** Is this conclusion sufficient?

**Approach:** No. Short lifetime does not determine processing basis or necessity. Must examine how the ID is joined with vendor data, whether there is third-party sharing, whether prior consent is required under applicable rules, and how long analytics data is kept after the cookie expires.

### Scenario C — 90-day "Remember me"

An application stores the same access token in a 90-day persistent cookie with no per-device revocation mechanism. A user changes their password, yet the old token remains valid.

**Question:** How should it be redesigned?

**Approach:** Use short sessions and a separate remember-me token that can be revoked, rotated, and scoped per device; bind policy to password changes/log-out-all-sessions; monitor IP/device per security needs; and apply `Secure`, `HttpOnly`, `SameSite`, and appropriate CSRF defenses.

### Scenario D — Withdrawing consent while data keeps flowing

A user withdraws analytics consent. The website deletes the cookie immediately, but the SDK continues sending cookieless events to the vendor.

**Question:** Has consent withdrawal been fully enforced?

**Approach:** It cannot be considered fully enforced if collection flows for the withdrawn purpose remain active. Disable collection by purpose, inspect Network, and manage already collected data and recipients per applicable legal requirements.

## 15. Pre-release checklist

- [ ] Every cookie has its **purpose, owner, scope, and retention period** documented.
- [ ] Login/session cookies have appropriate security flags and contain no plaintext passwords or sensitive data.
- [ ] Authenticated sessions have server-side timeouts/revocation; logout and account state changes are tested.
- [ ] Persistent cookies have the shortest reasonable lifetime and revocation mechanisms if granting long-term access.
- [ ] `Domain`/`Path` are scoped to actual needs, not expanded by default to all subdomains.
- [ ] Cookies serving analytics/tracking are evaluated by purpose, recipients, processing basis, transparency, and consent where applicable.
- [ ] Rejection/withdrawal genuinely stops corresponding tracking flows; server-side data is managed across its lifecycle.
- [ ] Cookie values, tokens, and `Cookie` headers are not leaked into logs, traces, tickets, or reports.
- [ ] Tested on supported browsers, tracking-blocking browsers, and session-restore scenarios.
- [ ] Cookie inventory is updated when adding SDKs, changing lifetimes, or changing usage purposes.

## 16. Core takeaways

A **session cookie** declares no fixed expiration via `Expires`/`Max-Age`; a **persistent cookie** declares an expiration. That is a difference in **browser-side lifecycle**. Login security depends on server-side mechanisms as well, while privacy protection depends on purpose, content, linkability, recipients, user choices, and data lifecycle after the cookie expires.

When creating or modifying a cookie, answer five questions: **Why is it needed? Who can be identified through it? How long does the cookie persist? Where is resulting data kept? What control does the user have?** Clear answers to all five questions form the foundation of Privacy by Design cookie engineering.

### Further reading

- **MDN Web Docs — Set-Cookie:** syntax, attributes, and notes on session/persistent cookies.
- **RFC 6265 — HTTP State Management Mechanism:** foundation of the HTTP cookie mechanism; check updated specifications and target browser behavior when implementing.
- **OWASP Session Management Cheat Sheet:** principles for designing authenticated sessions, protecting session IDs, expiration, and revocation.

Technical references explain how cookies work; obligations regarding notice, consent, and data subject rights must be determined according to **applicable law and specific deployment context**.
