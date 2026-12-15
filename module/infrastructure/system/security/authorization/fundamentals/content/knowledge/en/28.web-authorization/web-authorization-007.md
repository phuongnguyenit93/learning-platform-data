# CSRF in Relation to Authorization: When the Browser Sends an Authorized Request with the Wrong Intent

Lan is logged into the admin portal of tenant `T1`. Lan holds `member:invite` permission and her login session is stored in a cookie. In another tab, Lan opens an external page crafted to make her browser send a `POST` request to `T1`'s member-invitation API. If the browser automatically attaches her valid cookie and the server only checks "Lan is logged in, Lan holds the admin role," the action can execute even though **Lan had no intention of inviting that person**.

That is an example of **Cross-Site Request Forgery (CSRF)**: an attacker exploits the browser's **automatic attachment of session-bound credentials or access rights** to a website where the victim is logged in, triggering an unintended request. CSRF does not necessarily forge a password or break a session signature. It causes **an authenticated request to be used for an unintended action**.

The lesson **CSRF in relation to authorization** belongs to the **Web authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We analyze CSRF within the **subject – action – resource – context** model, distinguish authentication from authorization, and apply RBAC/ABAC, tenant/object policies, server-side checks, policy governance, auditing, and access testing.

> **Core message:** Proper RBAC/ABAC checks can still **PERMIT a CSRF request** if the victim legitimately holds permission to act. CSRF defenses add a further question: **did this state-changing request originate from an application-approved flow with appropriate anti-forgery proof?** Both layers must be enforced on the server.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the conditions under which CSRF occurs, the role of **ambient credentials** like session cookies, and why **successful authentication is insufficient**.
2. Distinguish **CSRF**, **XSS**, **CORS**, **clickjacking**, **BOLA/IDOR**, and **Broken Function-Level Authorization (BFLA)**.
3. Select appropriate defenses: **synchronizer CSRF tokens**, **signed double-submit cookies**, **SameSite**, **Origin/Referer validation**, **Fetch Metadata**, and method/content-type policies.
4. Build an anti-CSRF layer **combined** with authorization by action, tenant, resource, and field for web apps.
5. Distinguish APIs using only bearer tokens in the `Authorization` header from APIs accepting browser-attached cookies; identify risks in BFF and OAuth login models.
6. Design attack/defense test suites, logs without leaking tokens, and protections for admin, GraphQL, bulk, upload, and worker endpoints.

## 2. How Does CSRF Occur?

### 2.1. Three Key Conditions

A typical CSRF scenario involves:

1. **The victim holds credentials automatically attached by the browser** when calling the target website, such as a session cookie (within cookie policy bounds).
2. **The target website exposes an endpoint causing side effects** or sensitive behavior that an attacker can trigger via navigation, a form, a browser-permitted request type, or an equivalent path.
3. **The server lacks controls distinguishing legitimate requests from requests triggered by another website.** It treats a valid cookie and the victim's permissions as sufficient.

The attacker does not need to know Lan's cookie value to attempt the request: under the right conditions, **Lan's browser sends the cookie itself**. Today, the `SameSite` attribute and other browser mechanisms block many cross-site request types, yet **never assume they cover all scenarios**.

```mermaid
sequenceDiagram
  participant U as Lan (browser)
  participant A as Attacker-controlled external site
  participant S as SaaS tenant T1
  U->>S: Valid login
  S-->>U: SaaS session cookie
  U->>A: Opens external site
  A-->>U: Content triggers request to SaaS
  Note over U,S: Cookie may auto-attach depending on SameSite and context
  U->>S: State-changing request with session cookie
  S->>S: Authentication = Lan
  S->>S: RBAC = Lan has action permission
  alt Missing CSRF controls
    S-->>U: Side effect occurs against Lan's intent
  else With CSRF controls and authorization
    S-->>U: Blocked if missing valid token/Origin or wrong permissions
  end
```

Note that the diagram illustrates **possibilities** depending on cookie policy and browser behavior, not that every external site can always force cookies to be sent. Evaluate real `SameSite` settings, request types, HTTP methods, and entry paths.

### 2.2. Example Member-Invitation Request

Suppose an API is poorly designed:

```http
POST /tenants/T1/members/invitations HTTP/1.1
Cookie: session=<browser-session>
Content-Type: application/x-www-form-urlencoded

email=unwanted@example.test&role=editor
```

An external site might try to make the browser submit a similar form:

```html
<!-- Illustrative example in a controlled lab environment.
     Whether cookies attach depends on SameSite and browser. -->
<form action="https://app.example.test/tenants/T1/members/invitations"
      method="POST">
  <input type="hidden" name="email" value="unwanted@example.test">
  <input type="hidden" name="role" value="editor">
  <button type="submit">Send Request</button>
</form>
```

If the endpoint accepts this form, the cookie attaches, and the server lacks CSRF checks, it can process the request as a valid action by Lan. The attacker does not need to read the **response** to cause a **side effect**. That is why CORS policies blocking response reads cannot serve as a complete CSRF solution.

### 2.3. Why Can RBAC Still Permit It?

Consider normal policy evaluation:

```text
Authentication: actor = Lan, valid session          -> PASS
RBAC: Lan has tenant_admin in T1                    -> PASS
Action: member:invite                               -> PASS
Tenant: invitation resource belongs to T1           -> PASS

Without verifying request origin/anti-forgery controls:
=> May PERMIT an action outside the user's intent.
```

RBAC is not wrong here: Lan **genuinely holds permission to invite members**. The flaw is the server accepting a **cross-site state-changing request lacking required anti-forgery proof**. Conversely, a valid CSRF token **never** grants `member:invite` to a viewer; the server must still check action, tenant, and target.

## 3. CSRF Compared to Commonly Confused Web Vulnerabilities

| Concept | Root problem | Primary defense |
| --- | --- | --- |
| **CSRF** | Another site causes the browser to use ambient credentials for an unintended request | CSRF token, Origin/Fetch Metadata, SameSite, session policy |
| **XSS** | Unauthorized script runs inside the app's trusted origin | Output encoding, sanitization, CSP, DOM-injection prevention |
| **CORS** | Whether a browser permits another origin's JS to read responses/make certain cross-origin requests | Origin-based resource sharing config; **never replaces CSRF protection** |
| **Clickjacking** | User tricked into clicking on an embedded/obscured UI | CSP `frame-ancestors`, anti-framing, UX safeguards |
| **BOLA/IDOR** | Swapping IDs to access unauthorized objects | Server-side object/tenant checks |
| **BFLA** | Caller invokes an ungranted function/API operation | Server-side per-action permission checks |
| **Session fixation** | Attacker forces victim onto an attacker-controlled session identifier | Rotate session ID post-login, session lifecycle management |

These issues can combine. For instance, CSRF forcing a tenant admin to hit a `role:assign` endpoint that also lacks SoD amplifies the blast radius. XSS executing on the **trusted origin itself** can read CSRF tokens from the DOM and send valid requests; **CSRF tokens do not fix XSS**.

### 3.1. Cross-Origin and Cross-Site Are Not Identical

- **Origin** comprises **scheme + host + port**. `https://app.example.test` and `https://admin.example.test` are two different origins.
- **Site** in modern cookie policies typically depends on **scheme and registrable domain**. Two subdomains on the same domain and scheme can be **same-site yet cross-origin**.
- `SameSite` blocks many **cross-site** requests, yet is not a shield against a compromised or untrusted **same-site, cross-origin** page.

For example, an untrusted page at `https://blog.example.test` may be treated by the browser as same-site with `https://app.example.test`. `SameSite=Strict`/`Lax` cookies may still attach in some same-site contexts. **Exact Origin validation** and CSRF tokens remain valuable, especially when less-trusted subdomains exist.

### 3.2. CSRF Often Needs No Response Reading

Same-Origin Policy may prevent external scripts from reading the SaaS response body, yet requests can still be **sent** under certain conditions: form submissions, navigations, and browser-supported simple requests. When the goal is **changing state**, inability to read the response does not prevent the attack.

### 3.3. Clickjacking and CSRF Require Separate Controls

A dangerous button might be click-hijacked via an iframe, or a form might be submitted cross-site without an iframe. `frame-ancestors 'none'` defends against clickjacking, not cross-site form POSTs. UI-abuse defenses and request-forgery defenses complement rather than replace each other.

## 4. Cookies, Sessions, and Ambient Credentials

### 4.1. Browsers Send Cookies by Scope, Not by User Intent

Browsers govern cookies by domain/path, scheme/Secure, SameSite, and other rules. Whenever a request satisfies browser rules, cookies attach **even if initiated by an external site**.

Illustrative session cookie configuration:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Meaning:

- `Secure`: cookie sent only over an appropriately secure connection.
- `HttpOnly`: JavaScript on the page cannot read the cookie via `document.cookie`, though JS can still trigger requests that attach the cookie automatically.
- `SameSite=Lax`: restricts many cross-site requests, yet still sends cookies in cases like top-level navigations with safe methods per browser rules.
- `__Host-` prefix: requires `Secure`, `Path=/`, and **no `Domain`**, reducing certain cookie/subdomain scoping risks.

This cookie is a **session identifier**, not an authorization policy. When the server receives a valid session cookie, it must still verify principal, action, tenant, object, and CSRF if the request falls under protected scope.

### 4.2. `SameSite=Strict`, `Lax`, and `None`

| Configuration | General meaning | Points to watch |
| --- | --- | --- |
| `SameSite=Strict` | Strongest cross-site cookie restriction among the three | Can disrupt external navigation flows; **same-site cross-origin** remains a risk |
| `SameSite=Lax` | Allows some cross-site top-level navigations on safe methods | Does not replace CSRF checks across all web flows |
| `SameSite=None; Secure` | Allows cross-site cookies subject to browser/third-party cookie policies | Higher CSRF risk without tokens/Origin; requires HTTPS |
| `SameSite` omitted | Browsers may apply varying defaults | Never rely on defaults; compatibility differences and default-Lax behavior exist |

**Important:** Some browsers apply a "Lax-by-default" variant for cookies **omitting** `SameSite`, with temporary exceptions for certain newly created top-level POSTs. Always **declare SameSite explicitly** and **never make it your sole defense**.

### 4.3. Session Cookies vs. `Authorization: Bearer` Headers

```text
Cookie session:
  Browser attaches cookie automatically when request matches cookie rules.
  -> CSRF risk if server accepts requests lacking anti-CSRF controls.

Access token explicitly attached by JS/client to Authorization header:
  External sites do not possess the token to build that header.
  -> Classic CSRF applies less if NO ambient credentials exist.
  -> Still must prevent XSS, token theft, BOLA/BFLA, and broken CORS.

BFF using browser session cookies with bearer tokens kept on server:
  Browser still sends cookies to BFF.
  -> Cookie-authenticated BFF endpoints still need CSRF defense.
```

Never conclude "this API uses bearer tokens so CSRF is impossible" if the same endpoint also accepts cookies, automatic HTTP authentication, mTLS client certs, or exchanges cookies for bearer privileges on the server. Inspect the **actual browser-attached credentials** on every handling path.

### 4.4. HTTP Methods Are Not Proof of Safety

Per HTTP semantics, `GET`, `HEAD`, and safe methods are not meant to cause business state changes. If `GET /users/delete?id=42` actually deletes a user, external sites can trigger it via navigation or embedded resources depending on browser/cookie policy. **Never implement state-changing operations on GET.**

Conversely, `POST` does not automatically provide CSRF protection: HTML forms can send POST with several common `Content-Type` values. `PUT/PATCH/DELETE` or JSON content types can force browser preflight in certain scenarios, yet must never be treated as the sole substitute for CSRF tokens and origin checks.

## 5. Building a Multi-Layered Anti-CSRF Policy

Recommended model:

```text
If request uses browser ambient credentials
and operation has state change or significant risk:

  1. Authenticate session and verify current state.
  2. Verify request origin/Fetch Metadata per policy.
  3. Verify appropriately bound CSRF proof/token.
  4. Validate method, Content-Type, and input schema.
  5. Resolve subject, action, and tenant/resource on server.
  6. Evaluate RBAC/ABAC/ACL and obligations.
  7. Execute only if ALL conditions pass.

If any mandatory CSRF proof is missing => DENY.
If business permission is missing => DENY, even with valid CSRF token.
```

### 5.1. Two Independent Decision Layers

```mermaid
flowchart TD
    R[Cookie-authenticated request to web API] --> A[Valid authenticated session?]
    A -->|No| X[Block]
    A -->|Yes| C[CSRF proof/Origin/Fetch Metadata valid?]
    C -->|No| X
    C -->|Yes| P[Permission: subject action resource context]
    P -->|No| X
    P -->|Yes| E[Validate and execute conditionally]
    E --> L[Audit outcome]
```

A request **with a valid CSRF token** where the actor is only a `viewer` must not invite members. A request **from a valid tenant admin** forged cross-site without CSRF proof must also be blocked. Never combine the two layers with `OR`.

### 5.2. Which Endpoints Need Protection?

| Endpoint type | Risk | Control direction |
| --- | --- | --- |
| Cookie-authenticated POST/PATCH/PUT/DELETE | Data or permission modification | Anti-CSRF + business authorization |
| Invite user, assign role, delete account | Privilege escalation, security settings changes | Anti-CSRF + action/tenant/SoD + MFA/approval if needed |
| Transfer money, change email, reset MFA | High impact even when user holds permission | Anti-CSRF + reauthentication/step-up and dedicated workflow |
| Cookie-based login/logout | Login CSRF, forced logout | Token/Origin, OAuth state, and proper session policy |
| Read-only GET/HEAD | Normally no side effects | Ensure genuinely safe; check read authorization |
| GraphQL mutation via POST | Side effects inside query/mutation | Anti-CSRF on HTTP transport + action policy in resolver |
| Uploads/legacy forms | Cross-site form submission | Anti-CSRF, origin, validation, and upload policy |
| Cookie-free server-to-server webhooks | Not classic browser session riding | Payload signatures/mTLS/service authz; never skip security |

**Never exempt admins from CSRF**: admin accounts typically cause the worst damage when forced into unintended requests. Endpoint exemptions must rely on **reviewed threat models/credential transports**, never convenience.

## 6. Synchronizer CSRF Tokens: Server-Session-Bound Pattern

The **Synchronizer Token Pattern** is a clear choice for applications with **server-stored sessions**. The server generates an unpredictable random value bound to the session, outputs it to legitimate pages, and requires sensitive operations to submit it back in a form field or custom header. External sites **cannot guess the token** and typically cannot read tokens returned via same-origin responses.

### 6.1. Token Lifecycle

1. User logs in; server creates or **regenerates the session identifier** to mitigate session fixation.
2. Server generates a CSPRNG random CSRF token (e.g., 32 bytes) bound to that session.
3. When rendering valid pages/forms, the server embeds the token in a hidden input or meta tag; SPAs/BFFs may serve it from a same-origin endpoint with `Cache-Control: no-store`.
4. POST/PATCH/DELETE requests present the token in `X-CSRF-Token` or an accepted form field.
5. Server retrieves the **expected token from the authenticated session** and compares safely. Missing, mismatched, or wrong-session tokens block **before side effects**.
6. On session expiry/revocation, the token becomes unusable; rotate tokens on session changes or per policy.

```mermaid
sequenceDiagram
  participant B as Same-origin browser
  participant S as Web server
  B->>S: GET /settings (session cookie)
  S->>S: Ensure random CSRF token bound to session
  S-->>B: HTML form containing csrfToken
  B->>S: POST /settings (cookie + csrfToken)
  S->>S: Verify session, Origin, token
  S->>S: Authorize action and resource
  alt All conditions satisfied
    S-->>B: Changes committed
  else Any condition missing
    S-->>B: Blocked, zero side effects
  end
```

### 6.2. Form and AJAX Request Examples

```html
<!-- Server-rendered: csrfToken from session, properly HTML-escaped. -->
<form method="POST" action="/tenants/T1/documents/D42/rename">
  <input type="hidden" name="csrfToken" value="{{csrfToken}}">
  <input type="text" name="title" maxlength="120">
  <button type="submit">Rename</button>
</form>
```

When using JavaScript on a legitimate page, attach the token via a header:

```js
// Runs on trusted origin; readCsrfTokenFromPage() reads the server-provided
// token on the current page, never loaded from another domain.
const csrfToken = readCsrfTokenFromPage();
await fetch("/tenants/T1/documents/D42/rename", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken,
  },
  body: JSON.stringify({ title: "New Plan" }),
});
```

**Both hidden fields and custom headers must be verified on the server.** Custom headers typically prevent plain cross-site forms from replicating the request; however, if server CORS permits arbitrary origins with credentials to read the token-issuing endpoint, that barrier breaks.

### 6.3. TypeScript: Verifying Synchronizer Tokens at the PEP

```ts
// TypeScript/Node pseudocode; req.session is authenticated and stored
// server-side, never JSON sent by the client.
import { randomBytes, timingSafeEqual } from "node:crypto";

type ServerSession = {
  id: string;
  subjectId: string;
  active: boolean;
  csrfToken: string | null;
};

function newCsrfToken(): string {
  return randomBytes(32).toString("base64url");
}

function getOrCreateCsrfToken(session: ServerSession): string {
  if (!session.csrfToken) session.csrfToken = newCsrfToken();
  // Session store must persist changes before token is used.
  return session.csrfToken;
}

function constantTimeTokenEqual(actual: unknown, expected: unknown): boolean {
  if (typeof actual !== "string" || typeof expected !== "string") return false;
  // Example token has 32 random bytes -> 43 unpadded Base64URL chars.
  if (!/^[A-Za-z0-9_-]{43}$/.test(actual) ||
      !/^[A-Za-z0-9_-]{43}$/.test(expected)) return false;
  const a = Buffer.from(actual, "utf8");
  const b = Buffer.from(expected, "utf8");
  return a.length === b.length && timingSafeEqual(a, b);
}

function csrfTokenValid(
  session: ServerSession | null,
  providedToken: unknown,
): boolean {
  return session !== null && session.active &&
    constantTimeTokenEqual(providedToken, session.csrfToken);
}
```

**Example limitations:** the token is a random value held in a **trusted session store**; `getOrCreateCsrfToken()` must never be called to mint a fresh token **right before verifying a failing request**, as that breaks lifecycle logic. Sessions must authenticate beforehand; never create a session/token solely to let a strange request pass checks. When users log out or change user/session IDs, invalidate old tokens per contract.

Constant-time comparison reduces timing side channels on secrets; more important still are **unpredictable CSPRNG tokens, session binding, and preventing external leaks**. A CSRF token **is not** an access token or business permission—keep it out of URLs, access logs, analytics, emails, and external domains.

### 6.4. Rotation and Multiple Tabs

Rotating CSRF tokens on every single request breaks open forms in other tabs and concurrent AJAX calls. A **session-bound** token rotated at login/logout/session changes is practical; for ultra-sensitive actions, consider per-form/per-action tokens or one-time proofs alongside explicit concurrency/idempotency handling.

**Never turn a CSRF token into privilege authentication**: changing passwords, assigning admin roles, disabling MFA, or transferring funds may still require independent step-up MFA, approvals, or transaction signing.

## 7. Double-Submit Cookie: When Not Storing CSRF Tokens Server-Side

In some stateless setups, **double-submit cookies** use two channels: the browser holds a CSRF cookie while legitimate pages send the same value in a header/form. The server verifies equality **alongside signature and session binding** per design.

### 7.1. Why Is "Naive" Double-Submit Risky?

The simple pattern:

```text
csrfCookie == csrfHeader  => ALLOW
```

is unsafe if an attacker can control both values. Under weak cookie/domain configs, an untrusted subdomain can perform **cookie injection**, setting both values to an attacker-chosen token. Checking equality without session binding or cryptographic integrity leaves the control bypassable in those threat models.

### 7.2. Signed, Session-Bound Double Submit

A stronger design:

1. Use a `__Host-` prefixed cookie name to restrict scope/injection where supported.
2. Generate a CSPRNG **nonce** and compute an **HMAC** with a server-only secret, binding the nonce to an **integrity-protected session identifier**.
3. Issue the combined nonce and MAC, e.g., `nonce.mac` (without raw session IDs).
4. Client sends the token back in a header/form alongside the cookie; the server checks equality and **session-bound HMAC** in constant time.
5. Invalidate when the session changes/revokes, or per expiry policy. Key rotation requires an explicit strategy.

```text
nonce = random(32 bytes)
mac = HMAC(serverSecret, lengthPrefixed(sessionId) || nonce)
csrfToken = encode(nonce) + "." + encode(mac)

Request:
  cookie "__Host-csrf" = csrfToken
  header "X-CSRF-Token" = csrfToken

Server:
  verify trusted session
  verify cookie == header
  recompute HMAC using THAT session
  compare MAC in constant time
  -> satisfies CSRF only; still must check authorization
```

This is an **algorithmic description**, not production crypto code. Use audited libraries/frameworks and watch encoding, domain/cookie attributes, key rotation, session binding, and nonce entropy. The CSRF cookie may need JS readability to populate headers, so `HttpOnly` on the **CSRF cookie** depends on design; the **authenticated session cookie** still requires `HttpOnly`. **Same-origin XSS still defeats both synchronizer and double-submit tokens** by issuing valid in-session requests.

### 7.3. Which Pattern to Choose?

| Architecture | Usually preferred choice | Note |
| --- | --- | --- |
| Server-rendered web + session store | **Synchronizer token** | Simple to bind to session |
| SPA/BFF + session store | Synchronizer token via page or same-origin endpoint | Token endpoint must not be cached or cross-origin readable |
| Stateless web session (when suitable) | **Signed, session-bound double submit** | Never use unauthenticated `cookie == header` |
| Bearer-only API, no ambient credentials | Traditional CSRF controls unnecessary for pure bearer calls | Still defend against token theft, XSS, replay, bad CORS |
| Endpoint accepting both cookie and bearer | Enforce policy per **accepted credential mechanism** | Never skip CSRF merely because a bearer header might exist |

## 8. Origin, Referer, and Fetch Metadata: Complementary Defenses

CSRF tokens are a primary control in many web apps. Other browser signals help **block early** and harden against misconfiguration.

### 8.1. Exact Origin Verification

When browsers send the `Origin` header, compare against **pre-configured allowed origins**, e.g., `https://app.example.test`. Never compare by substring check like containing `example.test` or unanchored suffix match, which `evil-example.test` or untrusted subdomains bypass.

```text
Allowed Origin: https://app.example.test

Origin: https://app.example.test       -> potentially valid
Origin: https://evil.example.test      -> not automatically valid
Origin: https://app.example.test.evil  -> invalid
Origin: http://app.example.test        -> invalid against HTTPS origin
Origin: null                           -> requires dedicated policy; usually deny
```

Compare parsed/canonicalized scheme/host/port against a **fixed per-environment config**. Never build expected origins directly from unverified `Host` or `X-Forwarded-Host` headers, which attackers can spoof behind misconfigured reverse proxies.

### 8.2. What If `Origin` Is Absent?

Some browsers/legacy flows omit `Origin` on certain requests. The server may fall back to a valid `Referer` if policy permits, though:

- Absence of both headers **does not mean safe**.
- `Referer` can be stripped or truncated by privacy/referrer policies.
- Native clients and server-to-server callers do not necessarily send browser headers, requiring **separate authentication/authorization transports** rather than global exemptions.
- For sensitive admin/financial/security-setting endpoints, **fail closed** when required provenance signals cannot be verified per contract.

### 8.3. Fetch Metadata Headers

Modern browsers can send headers such as:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

`Sec-Fetch-Site` commonly takes `same-origin`, `same-site`, `cross-site`, or `none`. Policy can **block cross-site requests to unsafe endpoints**, while handling `same-origin` and `none` for valid flows.

**Never treat `same-site` as unconditionally trusted** because same-site subdomains could be compromised; exact Origin checks and CSRF tokens remain necessary. Fetch Metadata headers may also be absent on older clients and never substitute for session/tenant/object authorization.

### 8.4. `Content-Type` and Custom Headers

JSON APIs can accept only `Content-Type: application/json` plus a custom CSRF header. That makes HTML forms unable to submit compatible requests directly, because cross-origin requests with custom headers or non-simple content types normally require CORS preflight.

Still:

1. Legacy endpoints accepting `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` remain form-submittable.
2. Method overrides such as `_method=DELETE` on POST must follow the same policy.
3. Preflight/CORS blocks reading or certain browser requests, not every form/navigation.
4. If CORS permits bad origins with credentials, JS on those origins can interact deeply.
5. Fallback parsers or permissive content-type sniffing can make a JSON API accept unexpected "simple" payloads.

**Strict content types + custom headers are defense in depth, not a replacement for reliable CSRF checks.**

## 9. CORS and SameSite Must Match Web Architecture

### 9.1. An Insecure CORS Configuration

```text
Request Origin: https://attacker.example
Server responds:
  Access-Control-Allow-Origin: https://attacker.example
  Access-Control-Allow-Credentials: true
```

If the server **reflects any arbitrary Origin** while allowing credentials, external JavaScript may be permitted by the browser to read responses and interact with credentialed APIs under applicable cookie policies. Wildcard `*` is also invalid with credentials under CORS rules, yet **banning wildcards is insufficient** if the server reflects arbitrary origins dynamically.

### 9.2. When a Different-Origin Frontend Is Genuinely Needed

An app with frontend `https://console.example.test` and API `https://api.example.test` must define:

- **Exact per-environment Origin allowlists**, without unchecked wildcard suffixes.
- Are `credentials` needed? If not, **disable** credentialed requests.
- Appropriate cookie `SameSite`, `Secure`, `Domain`, and scope. Two same-site subdomains remain **cross-origin**, requiring CORS for JS fetch calls to the API.
- Secure CSRF token issuance to the trusted frontend without allowing other domains to read it.
- Server-side checks on Origin, token/session, and per-operation permissions.

Never use "CORS configured" as a checkbox in place of "CSRF controlled."

### 9.3. Why Do SameSite and CSRF Tokens Coexist?

SameSite is a **browser/cookie policy**; a CSRF token is **application proof verified on the server**. SameSite reduces requests where the browser attaches cookies; tokens let the server reject requests lacking a valid secret even when cookies attach. Origin/Fetch Metadata add independent signals blocking cross-site calls and aiding monitoring.

## 10. TypeScript: Integrating Anti-CSRF and Server Authorization

Example building a **tenant member invitation** endpoint. The client carries a session cookie and holds `tenant_admin` in tenant `T1`. The API must **simultaneously** verify valid CSRF proof and authorize by tenant/role/target.

### 10.1. Anti-CSRF Middleware for Session-Cookie Endpoints

```ts
// Express-like pseudocode. Session is verified/loaded from server store
// prior to this middleware; constantTimeTokenEqual() defined in Section 6.
const TRUSTED_WEB_ORIGIN = "https://app.example.test";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function requestOriginAllowed(req: Request): boolean {
  const origin = req.get("Origin");
  if (origin !== undefined) {
    try {
      return new URL(origin).origin === TRUSTED_WEB_ORIGIN;
    } catch {
      return false;
    }
  }
  // Illustrative policy: accept valid Referer when Origin is absent.
  const referer = req.get("Referer");
  if (!referer) return false;
  try {
    return new URL(referer).origin === TRUSTED_WEB_ORIGIN;
  } catch {
    return false;
  }
}

function browserCsrfGuard(req: Request, res: Response, next: NextFunction) {
  if (!UNSAFE_METHODS.has(req.method)) return next();
  // Never bypass because user is admin or cookie session is "valid".
  const session = req.session as ServerSession | null;
  if (!session?.active || !req.auth?.authenticated ||
      session.subjectId !== req.auth.subjectId) {
    return res.sendStatus(401);
  }

  if (req.get("Sec-Fetch-Site") === "cross-site") {
    return res.sendStatus(403);
  }
  if (!requestOriginAllowed(req)) {
    return res.sendStatus(403);
  }
  const submittedToken = req.get("X-CSRF-Token");
  if (!csrfTokenValid(session, submittedToken)) {
    return res.sendStatus(403);
  }
  return next();
}
```

**This is a strict single-origin web-app policy.** It may intentionally reject POSTs from bookmarks, older browsers/clients, or forms omitting Origin/Referer. If your product needs such flows, **design explicit, tested exceptions** rather than loosening the entire middleware. For HTML forms, `csrfToken` can be read from the body **after safe parsing**, but never let browsers send tokens in URLs.

Furthermore, `Request`/`Response`/`NextFunction`, `req.auth`, and `req.session` require real type declarations/integrations. Apply middleware to all registered **cookie-authenticated routes**; ensure **method overrides** and GraphQL mutations are classified before deciding. Origin configuration must come from **server config**, never directly from client-sent `Host`.

### 10.2. Tenant Admin Permissions Still Require Independent Evaluation

```ts
type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  mfaAtMs: number | null;
}>;

type TenantMembership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("viewer" | "editor" | "tenant_admin")[];
  version: number;
}>;

type InviteRequest = Readonly<{
  targetTenantId: string;
  inviteeEmail: string;
  requestedRole: "viewer" | "editor";
  nowMs: number;
}>;

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function authorizeMemberInvite(
  actor: Actor | null,
  membership: TenantMembership | null,
  request: InviteRequest,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ACTOR");
  }
  if (!membership?.active || membership.userId !== actor.id ||
      membership.tenantId !== request.targetTenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }
  if (!membership.roles.includes("tenant_admin")) {
    return deny("INVITE_PERMISSION_MISSING");
  }
  if (request.requestedRole !== "viewer" &&
      request.requestedRole !== "editor") {
    return deny("ROLE_NOT_DELEGABLE");
  }
  if (!Number.isFinite(request.nowMs) ||
      actor.mfaAtMs === null ||
      !Number.isFinite(actor.mfaAtMs) ||
      actor.mfaAtMs > request.nowMs ||
      request.nowMs - actor.mfaAtMs > 5 * 60_000) {
    return deny("FRESH_MFA_REQUIRED");
  }
  // Email normalization/allowlist, quota, target account state, approval,
  // and other business rules must be verified by the service.
  return { effect: "PERMIT" };
}
```

In this example, a tenant admin cannot assign `tenant_admin` via the standard invitation endpoint; higher role grants require separate policies/approvals. **Fresh MFA also does not replace CSRF proof**: an attacker could force requests right after the victim completed MFA if the server skips CSRF checks.

### 10.3. Execution Route: Must Pass Both Gates

```ts
// Pseudocode. requireCookieSession must run before browserCsrfGuard.
app.post(
  "/tenants/:tenantId/members/invitations",
  requireCookieSession,
  browserCsrfGuard,
  requireJsonContentType,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedActor(req.auth);
      const tenant = await tenants.loadVerified(req.params.tenantId);
      if (!tenant) return res.sendStatus(404);

      const body = parseStrictInvitationBody(req.body);
      // Body includes only allowed email and role; never accept actorId,
      // tenantId, isAdmin, approved, or grantedPermissions from client.
      const membership = await memberships.currentFor(
        actor?.id, tenant.id
      );
      const decision = authorizeMemberInvite(actor, membership, {
        targetTenantId: tenant.id,
        inviteeEmail: body.email,
        requestedRole: body.role,
        nowMs: Date.now(),
      });
      await audit.recordInviteDecision(actor?.id, tenant.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      const result = await invitations.createIfCurrentAndAuthorized({
        actorId: actor!.id,
        tenantId: tenant.id,
        inviteeEmail: body.email,
        role: body.role,
        expectedMembershipVersion: membership!.version,
      });
      if (!result.committed) return res.sendStatus(409);
      return res.status(201).json({ id: result.id });
    } catch (error) {
      reportInvitationOrPolicyFailure(error);
      return res.sendStatus(503);
    }
  }
);
```

This is **integration pseudocode**, not a standalone server. `createIfCurrentAndAuthorized()` must genuinely enforce permissions/membership, tenant/role, and version/approval at commit time per the revocation contract—not merely carry a reassuring name. Mandatory invitation audits should use transactions/outboxes so commits never diverge from logs.

**Sequence to preserve:** session authentication → CSRF proof/Origin → payload validation → actor and tenant verification → RBAC/ABAC → conditional side effect → audit outcome. An RBAC `PERMIT` must never bypass CSRF middleware; a valid CSRF token must never bypass role/tenant checks or field controls.

### 10.4. What If the API Uses Only `Authorization: Bearer`?

For endpoints genuinely **not accepting cookies or browser-attached credentials**, where the frontend explicitly attaches a secret access token to `Authorization: Bearer`, cookie-session CSRF defenses **do not directly apply in the same way**. External attackers lack the token to set that header.

However, verify that the endpoint does not:

- Fall back to accepting **session cookies** when the bearer header is missing.
- Rely on a **BFF cookie** exchanged for a bearer token server-side while skipping CSRF checks.
- Automatically accept other ambient browser credentials.
- Let external origins read tokens from the token-issuing endpoint via overly broad CORS.

Bearer-only APIs still need token hygiene, XSS defense, proper origin/CORS, scope/action/tenant/object authorization, and revocation checks. Distinguishing the **real credential source** matters far more than an "API" vs. "web" label.

## 11. Special Web Flows: Login, OAuth, Logout, GraphQL, and Workers

### 11.1. Login CSRF: Victim Logged Into Another Account

CSRF is not limited to post-login endpoints. With **login CSRF**, an attacker forces a victim to start or complete a login flow tied to an **attacker-controlled account**. The victim may then enter data into an account that is not theirs, causing confusion, data exposure, or misattributed activity.

Differences from session riding:

| Scenario | Existing credential | Forced action |
| --- | --- | --- |
| CSRF on admin endpoint | Victim holds an active admin session cookie | Sends member invitation, changes config, etc. |
| Login CSRF | May lack a valid logged-in session | Forces establishing a session or unintended login callback |
| Logout CSRF | Victim holds an active session | Forces session termination, causing disruption |

Treat session-creating endpoints as **state-changing** even though they modify no business documents. Use token/Origin/session-state protections suited to your login mechanism; never exempt login forms from threat modeling.

### 11.2. OAuth/OIDC Callbacks: Verifying State and Login-Flow Binding

In OAuth authorization code or OpenID Connect flows, the app redirects the user to an Authorization Server and receives a callback. Because callbacks usually arrive via **top-level GET navigation** from another domain, mechanically applying API cross-site POST blockers can break login.

Instead, callbacks require **purpose-built protection**:

1. The application generates an unpredictable `state` value bound to the **corresponding browser login initiation/session** and expected issuer/flow.
2. Upon callback, verify `state` matches and remains valid, rejecting reuse/replay per policy; never accept mere presence of a `state` parameter.
3. Use **PKCE** for authorization code flows per profile and verify `code_verifier` at token exchange; PKCE mitigates authorization-code-specific threats, **without automatically replacing all CSRF/state checks across every design**.
4. For OIDC, validate the ID token's issuer, audience, nonce when required by profile, `exp`, and required claims; defend against multi-issuer mix-up risks.
5. After a successful callback, create/regenerate an independent session and apply standard web app CSRF defenses to subsequent actions.

```text
Application -> Authorization Server:
  authorization request + state + PKCE challenge (+ nonce when needed)

Authorization Server -> Application:
  redirect callback + code + state

Application:
  verify state bound to browser login flow
  verify expected issuer/client/redirect URI
  exchange code with PKCE
  verify tokens per profile
  create session; reject mismatched callbacks
```

**Pedagogical point:** `state` protects **binding the response to an initiation from the same browser flow**, not the user's business permissions on a tenant/resource. A valid OAuth callback does not grant permission to call `member:assign-role`.

### 11.3. Logout CSRF and Safe HTTP Methods

If `GET /logout` mutates session state, cross-site navigation can log a user out unexpectedly depending on cookie policy. Design logout with an **explicit method and CSRF policy**, such as a protected POST for cookie sessions. Also expire/clear cookies with matching scope and revoke the session server-side; deleting browser cookies without invalidating the server session store can be insufficient.

Conversely, a GET endpoint displaying a logout confirmation page **without performing logout** can be a safe navigation; the actual confirmation triggers a valid state-changing request.

### 11.4. GraphQL: Query Strings Do Not Determine Side Effects

GraphQL typically sends queries/mutations via POST JSON bodies, though servers may permit GET in some configs:

```graphql
mutation {
  inviteTenantMember(tenantId: "T1", email: "unwanted@example.test") {
    invitationId
  }
}
```

Middleware attached only to REST admin routes can miss GraphQL. Ensure:

- Anti-CSRF enforcement on the HTTP transport if the endpoint accepts cookie credentials for mutations.
- Never allow mutations or side-effecting actions over GET even if framework defaults allow it.
- Enforce **RBAC/ABAC/object/tenant checks in resolvers/services**—never assume an HTTP request with a valid CSRF token authorizes every mutation inside.
- Govern batching/persisted queries, introspection, and custom transports by the same principles so malicious operations cannot hide inside valid batches.

### 11.5. Uploads, Multipart Forms, and Side-Effecting Files

HTML forms can send `multipart/form-data` without custom headers. If an upload endpoint accepts cookies without CSRF verification, attackers can force actions like creating assets or exhausting resources within browser limits. Require valid form tokens or separated upload flows with matching proof; also check file-creation permissions, tenant, path, file types/sizes, and scanning per policy.

CSRF defense does not replace file content inspection. A form upload carrying a valid CSRF token does not make the file safe or permit writing into arbitrary folders.

### 11.6. WebSockets and Server-Sent Events

WebSocket handshakes can attach ambient cookies/sessions in browser contexts. **WebSockets do not use CORS policies the same way as fetch/XHR**; servers must validate `Origin` at handshake, authenticate sessions, and authorize every subscription/message/tenant/resource. For state-changing WebSocket commands, verify request provenance/sessions or scoped channel tokens—never treat handshake authentication as permanent Permit.

For read-only SSE/streams, CSRF side-effect risk is lower if genuinely read-only, yet **authorization and tenant isolation** remain essential; if subscribing triggers side effects or significant resource usage, evaluate methods and defenses specifically.

### 11.7. Webhooks and Service-to-Service: Never Use CSRF Exemption to Skip Authorization

A webhook from a payment provider does not rely on a victim's browser session and thus is **not a typical cookie-session CSRF scenario**. It may be exempted from CSRF tokens **specifically for that webhook endpoint** when protected by alternative controls: payload signatures, timestamps/anti-replay, mTLS/service tokens, allowlists, and business validation.

Never write `if (path.startsWith("/api")) skipCsrf()` since APIs in that namespace may still accept cookies. And **never allow callbacks/webhooks to perform arbitrary actions** solely because signature verification passed: still map action, tenant, resource, and prevent confused deputies.

### 11.8. Workers Only Process Accepted Requests, Not Permanent Authority

Suppose a web request had a valid CSRF token and permission at `t1` and enqueued a job. At `t2` the user's role is revoked or tenant suspended; at `t3` the worker runs. CSRF proof at `t1` validated only an **initial request condition**, not perpetual job authority.

Workers must verify valid permissions/leases at execution time per revocation contracts, prevent message forgery, and enforce tenant/object policies. Never pass `csrfVerified=true` or `authorized=true` in queue payloads as a final Permit.

## 12. Combining CSRF with Authorization Governance, Tenants, and SoD

### 12.1. Permission-Changing Operations Are High-Value Targets

These endpoints especially require both layers:

| Action | CSRF defense | Additional authorization |
| --- | --- | --- |
| `member:invite` | Token/Origin/session policy | Admin of right tenant, delegable roles, quota |
| `role:assign` | Token/Origin/session policy | Role scope, SSD/SoD, target, and version |
| `policy:publish` | Token/Origin/session policy | Platform role, independent approval, policy version |
| `delegation:create` | Token/Origin/session policy | Source authority, scope/expiry, max depth |
| `support:impersonate` | Token/Origin/session policy | Ticket, consent, approval, actor/target, MFA |
| `tenant:delete` | Token/Origin/session policy | Right role, step-up, confirmation/workflow |
| `payment:approve` | Token/Origin/session policy | SoD, tenant/object, status, limits, MFA |

An action with a valid CSRF token that **violates Static Separation of Duties** must still be blocked. Conversely, a platform admin with matching roles and approvals whose request is forged from an untrusted origin must never execute.

### 12.2. Tenant Context Must Never Come from an External Page

An attacker might submit `tenantId=T2` in the path, form, or hidden input. After authenticating Lan, the server must verify:

1. Does Lan hold an active membership in the requested tenant?
2. Which tenant does the target/resource actually belong to?
3. At which tenant scope is the action granted?
4. Is the CSRF token bound to a valid browser session?
5. Are ABAC/object/SoD policies and remaining obligations satisfied?

A CSRF token **is never proof of tenant membership**. If Lan administers T1 but not T2, a valid CSRF request in Lan's session must still be blocked against T2.

### 12.3. Never Combine Session, CSRF, and Permission Checks with OR

```ts
// WRONG: admin skips CSRF or CSRF token skips RBAC.
if (actor.isAdmin || csrfTokenValid(session, req.get("X-CSRF-Token"))) {
  await performSensitiveAction();
}

// PRINCIPLE: all mandatory conditions combine with AND.
if (!sessionAuthenticated) return deny("UNAUTHENTICATED");
if (!csrfProofValid) return deny("CSRF_PROOF_INVALID");
if (!authorizationPermit) return deny("NOT_AUTHORIZED");
await performSensitiveActionWithCommitGuards();
```

**A CSRF token proves only that the request carried a value bound to a valid session**, not that the human actually read and approved every detail. Defending against phishing, clickjacking, XSS, and high-value transactions can require confirmation steps/transaction signing or re-authentication. Never market anti-CSRF as absolute "user-intent verification."

### 12.4. Revoking Sessions, Roles, and CSRF Tokens

When a user logs out, a session is locked, a tenant membership is revoked, or an admin role is removed, check **current state** at the PEP. A CSRF token may linger in an old tab, yet:

- Session revoked → authentication fails.
- Session valid, admin role revoked → authorization fails.
- Session and role valid, CSRF token wrong/expired → anti-CSRF fails.
- Session and CSRF valid, target changed state/tenant → resource/ABAC or commit guard fails.

Never keep a pre-revocation cached `PERMIT` valid merely because the CSRF token remains valid. Authorization caches must account for actor, action, tenant, resource, role/grant/policy versions, session/assurance, and TTL.

### 12.5. Commit-Time Conditions and Handling Retries

CSRF proof protects requests before entering business logic; it does not prevent races if roles, targets, or policies change post-check. For dangerous operations, repositories must use conditional updates, transactions, and/or authorization fences per consistency rules; audit/outbox must reflect actual commit outcomes.

A valid request retried after a timeout can also duplicate side effects, such as inviting a member twice. Use **idempotency keys** or business uniqueness constraints; a CSRF token is not an idempotency key.

## 13. Auditing, Operations, and Managing CSRF Exemptions

### 13.1. Log Denial Reasons Without Logging Secrets

Illustrative event:

```json
{
  "event": "web.authorization_enforcement",
  "requestId": "req_521",
  "actorId": "usr_lan",
  "action": "member:invite",
  "tenantId": "T1",
  "httpMethod": "POST",
  "requestOrigin": "https://outside.example.test",
  "fetchSite": "cross-site",
  "csrfDecision": "DENY",
  "csrfReason": "ORIGIN_NOT_ALLOWED",
  "businessDecision": "NOT_EVALUATED",
  "enforcement": "NO_INVITATION_CREATED"
}
```

**Never log raw CSRF tokens**, session IDs, cookies, bearer tokens, passwords, MFA codes, or sensitive request payloads. Logs may use pseudonymous identifiers and reason codes, enforcing retention and read-access controls per policy. If blocked at CSRF middleware, the business PDP may **not have run**; audits should reflect that rather than guessing whether RBAC would have permitted.

### 13.2. Monitoring Anomalous Signals

Useful metrics include blocks due to invalid Origin, missing/mismatched tokens, `Sec-Fetch-Site=cross-site` on unsafe routes, mutations sent via GET, form POSTs from strange subdomains, error spikes post-deploy, unexpected SameSite cookie behavior, and new endpoints missing middleware.

Distinguish attack signals from integration/compatibility issues through safe investigation; never immediately disable CSRF protection globally simply because `403` rates rise after a release.

### 13.3. Policy Governance and Architecture Changes

Moving from a bearer-only SPA to a cookie-based BFF **changes the CSRF threat model** even if the frontend looks identical. When adding frontend domains/subdomains, OAuth providers, mobile web views, GraphQL endpoints, or partner integrations, re-review:

- Which credential paths does the browser send automatically?
- Which endpoints genuinely cause side effects?
- Which origins are allowed and controlled?
- How are CSRF tokens issued, stored, and verified?
- Do cookie SameSite and CORS settings align with deployment?
- Do RBAC/ABAC/tenant/field policies still apply to new endpoints?
- Do token/Origin/PIP verification failures **fail closed**?

Exemptions may be needed for OAuth callbacks, webhooks, or health checks; each exemption needs **justification, clear scope, owner review, testing, and compensating verification**. Never have a `skipCsrfForAllApiRoutes=true` switch.

### 13.4. Avoiding CSRF Token Leaks via Caches and Responses

HTML carrying tokens or token-issuing endpoints need appropriate cache policies, typically `Cache-Control: no-store` for session-bound sensitive content; keep tokens out of shared CDN caches, URLs, or responses readable by untrusted origins. While CSRF tokens are not equivalent to passwords, **losing confidentiality/session isolation** degrades or defeats the defense.

## 14. Combined CSRF and Authorization Test Matrix

Test both **request provenance/CSRF** and **business permissions** across principals, tenants, and cookie policies. For every `DENY` request, verify **no data changed, no emails sent, no jobs enqueued, no tokens issued, and no sensitive resources returned**.

| Test case | Scenario | Expected outcome |
| --- | --- | --- |
| Valid same-origin POST | Lan session, right Origin, right token, permitted action | May **PERMIT** after PDP |
| POST missing cookie | Valid CSRF token but no session | **401**, zero side effects |
| POST missing CSRF token | Valid session cookie, admin role | **DENY**, invitation not created |
| POST wrong token | Valid session, guessed CSRF token | **DENY** |
| Another session's token | Token from Bình's session sent with Lan's cookie | **DENY** |
| Stale token post-logout/login | Session rotated, old session token | **DENY** |
| Right token, wrong Origin | Request from external site | **DENY** |
| Origin with forged suffix | `https://app.example.test.evil` | **DENY** |
| Origin scheme mismatch | `http://app.example.test` instead of HTTPS | **DENY** |
| `Origin: null` | Browser sandbox/file context | **DENY** per sensitive policy |
| Origin absent, valid Referer | Policy allows fallback | Verify exact Referer origin and CSRF token |
| Both Origin and Referer absent | Admin POST without provenance proof | **DENY** per strict policy |
| Valid Origin, missing token | Same-origin request lacking proof | **DENY** in multi-layer policy |
| `Sec-Fetch-Site=cross-site` | Cookie-authenticated POST to web API | **DENY** |
| `Sec-Fetch-Site=same-site` | Subdomain on same site, different origin | Do not auto-permit; check Origin and token |
| Missing Fetch Metadata | Older client/browser | Apply Origin/token per compatibility policy; do not auto-permit |
| External site submits HTML form | `application/x-www-form-urlencoded` to legacy route | Blocked without valid CSRF proof |
| Multipart upload form | Logged-in user, request from strange site | No file created when CSRF fails |
| JSON route receives `text/plain` | Permissive fallback parser accepts wrong content type | Reject payload/method violating contract |
| Method override | POST `_method=DELETE` | Enforce anti-CSRF and **delete** action permission |
| Side-effecting GET | GET endpoint deletes account | Test flags design flaw; zero side effects |
| Valid client DELETE | Valid session + CSRF header | Still requires delete permission and object policy |
| Viewer with valid CSRF token | Viewer calls `member:invite` | **DENY** RBAC |
| Forced request on tenant admin | Admin T1 holds `member:invite`, missing CSRF token | **DENY** CSRF |
| Admin T1 invites member to T2 | Valid CSRF token, tenant T2 | **DENY** tenant authorization |
| Role grant exceeding ceiling | Admin T1 with CSRF token tries granting `platform_admin` | **DENY** permission/delegation ceiling |
| SSD violation | Valid CSRF and admin role, assigning conflicting role | **DENY** per SoD |
| Target belongs to another owner | Valid CSRF token, edits another's document | **DENY** BOLA/IDOR |
| Unauthorized field | PATCH contains `ownerId`/`acl` | **DENY** or reject per contract; no mass assignment |
| Session revoked | CSRF token still sits in old tab | Authentication fails, zero side effects |
| Role revoked | Cookie/CSRF valid, admin role removed | Business authorization **DENY** |
| Document archived before commit | PDP Permitted earlier, state changed | Conditional write/fence blocks commit |
| Concurrent duplicate requests | Same CSRF/session token, same invitation | Idempotency/uniqueness handles cleanly |
| Valid multi-tab usage | Tabs A/B use current session token | Does not break spuriously from per-request rotation |
| CSRF token leaked in URL | Form action/query contains token | Test/log scan catches, move to field/header |
| CSRF token in shared cache | Lan's cached page served to Bình | No cross-session token/session misuse or leaks |
| Raw CSRF token in audits | Middleware logs headers/body | Redaction test catches, never log secrets |
| Cookie `SameSite=Lax` | Cross-site top-level GET navigation | Zero side-effecting GETs |
| Cookie `SameSite=None` | Cross-site requests may send cookie | Token/Origin still block bad provenance |
| Cookie without SameSite | Browser applies own defaults | Never rely on defaults; configure explicitly |
| Untrusted subdomain | `blog.example.test` on same site | Exact Origin/token block unauthorized requests |
| Injected double-submit cookie | Attacker controls cookie/header in threat model | Signed session-bound HMAC blocks |
| Signed token swapped across sessions | Valid HMAC for another session | **DENY** on mismatched session binding |
| CORS reflects arbitrary Origin | With `Access-Control-Allow-Credentials:true` | Integration/config test catches flaw |
| CORS preflight rejected | Cross-origin JS blocked from preflight/reading | Do not rely on this alone for simple forms |
| Cookie-based BFF | Browser → BFF → bearer API | BFF still verifies CSRF before acting |
| Bearer-only API | Header attached explicitly by JS/client, no cookie fallback | Avoid mechanistic cookie CSRF; still enforce OAuth scope/ACL |
| API falls back to cookie | Missing bearer header falls back to session cookie | Cookie path must enforce anti-CSRF |
| Login CSRF | Login form/callback unbound to browser flow | Never establish session in wrong context |
| OAuth callback bad state | Callback has code with mismatched state | **DENY** login flow |
| OAuth state replay | Reusing old callback | **DENY** per callback policy |
| Logout GET | External link triggers logout | Never execute logout via safe GET |
| GraphQL mutation | Valid cookie session, missing CSRF token | **DENY** before resolver side effects |
| GraphQL mutation via GET | Framework lets queries run mutations over GET | Never execute mutations |
| GraphQL batch | One read operation, one write operation | Anti-CSRF and authorization for write operation |
| WebSocket handshake from strange origin | Valid cookie session, non-allowlisted Origin | Block handshake/channel |
| State-changing WebSocket message | Earlier handshake valid | Enforce action/tenant/resource and current context |
| Cookie-free webhook | Invalid signature / missing service authz | **DENY** per webhook policy; do not rely on CSRF token |
| Worker gets forged job | Producer sends `csrfVerified=true` | Worker ignores flag; verifies grant/scope |
| PDP/PIP timeout | Valid CSRF token, permissions unverifiable | **Fail closed** |
| CSRF verifier error | Admin actor and RBAC valid, CSRF store fails | **Fail closed**, no member invited |
| Mandatory audit fails | Cannot record audit prior to side effect | Never commit violating contract |

**Unit tests** check session-bound CSRF token verifiers, Origin/Referer parsers, Fetch Metadata policies, tenant/RBAC evaluators, and action mappings. **Integration tests** must send real requests through middleware, session stores, parsers, PIP/PDP, databases/queues, and audits, confirming that even when HTTP returns `403`, **state remains unchanged**.

### 14.1. Pattern for Testing Multi-Layered Defenses

Illustrative pseudocode:

```ts
// Simulated test runner: agent holds tenant T1 admin cookie session.
const adminSession = await testLoginAsTenantAdmin("T1");
const csrf = await testFetchCsrfFromSameOrigin(adminSession);
const initialInvitations = await testReadInvitations("T1");

// 1. CSRF blocked even though admin truly holds member-invite permission.
const forged = await testPostInvitation({
  session: adminSession,
  origin: "https://outside.example.test",
  csrfToken: null,
  tenantId: "T1",
  role: "editor",
});
expect(forged.status).toBe(403);
expect(await testReadInvitations("T1")).toEqual(initialInvitations);

// 2. Valid CSRF still grants no permission on tenant T2.
const crossTenant = await testPostInvitation({
  session: adminSession,
  origin: "https://app.example.test",
  csrfToken: csrf,
  tenantId: "T2",
  role: "editor",
});
expect(crossTenant.status).toBe(403);
expect(await testReadInvitations("T2")).toHaveLength(0);

// 3. Both conditions satisfied -> action can be recorded.
const allowed = await testPostInvitation({
  session: adminSession,
  origin: "https://app.example.test",
  csrfToken: csrf,
  tenantId: "T1",
  role: "viewer",
});
expect(allowed.status).toBe(201);
```

`testLoginAsTenantAdmin` and `testPostInvitation` are **simulated test helpers**, not pre-built APIs. When testing `SameSite` cookies, use browser automation or real browser environments because low-level HTTP test clients **do not enforce SameSite policies like a browser**. Combine unit/integration HTTP tests with browser E2E for browser-dependent assumptions.

### 14.2. Browser and Request-Provenance Testing

A practical browser test should verify:

1. Do session cookies carry proper `Secure`, `HttpOnly`, `SameSite`, and scope?
2. From external origins, does the browser attach cookies on each navigation/form/Fetch type?
3. Does the server block state-changing requests missing proof even when cookies attach?
4. From the right origin, does the app retrieve the session-bound CSRF token and attach it to headers/forms?
5. If a same-site, cross-origin subdomain is attacker-controlled, do exact Origin allowlists/tokens still block?
6. After logout, session rotation, role revocation, or tenant switching, do stale requests fail to cause unauthorized side effects?

Do not test only UI buttons: attackers can submit forms directly or exploit legacy routes bypassing the UI.

## 15. Case Study Exercise

A SaaS administration system has:

- Tenants `T1` and `T2`; Lan is `tenant_admin` in T1 and only `viewer` in T2.
- Sessions authenticate via `__Host-session` cookie (`Secure; HttpOnly; SameSite=Lax`).
- Endpoint `POST /tenants/:tenantId/members/invitations` accepts JSON and requires session-bound `X-CSRF-Token`, trusted `Origin`, and tenant-scoped `member:invite` permission.
- Legacy route `POST /legacy/tenant-invite` accepts `application/x-www-form-urlencoded`, checking only `session.userId` and `session.isAdmin` before sending invitations.
- GraphQL mutation `assignRole` is callable from the browser using the session cookie.

An untrusted page attempts to make Lan's browser send requests to the system.

**Questions:**

1. Why does `SameSite=Lax` reduce risk yet fail to prove the whole system is safe from CSRF?
2. If a request to the new JSON endpoint has a valid session and valid CSRF token targeting `T2`, may the server invite a member?
3. If a request to the new JSON endpoint has T1 admin role yet lacks a CSRF token, what happens?
4. What risks does the legacy route carry when relying on `session.isAdmin`?
5. Can the GraphQL mutation skip CSRF checks simply because REST middleware guards the new route?
6. Does keeping bearer tokens on the BFF backend instead of `localStorage` eliminate CSRF on cookie sessions?
7. Can we quickly fix things by enabling CORS solely for `https://app.example.test` and turning off CSRF tokens?

**Answers:**

1. `SameSite=Lax` limits many cross-site requests, yet navigation/browser edge cases, misconfigurations, side-effecting GET routes, and **same-site cross-origin** pages remain. It is defense in depth; examine every flow.
2. **No.** The CSRF token proves one request-provenance condition, not T2 membership/permissions. Lan is only a viewer in T2, so `member:invite` at T2 must **DENY**.
3. **DENY** before creating any invitation, even though Lan is a T1 admin; RBAC does not replace anti-CSRF.
4. `session.isAdmin` may lack tenant scope, ignore target-role ceilings, and lack CSRF proof. On a form-accepting route, if cookies attach under matching conditions, attackers can trigger side effects. Refactor to share the same PEP and anti-CSRF middleware.
5. **No.** GraphQL is a separate entry point; cookie-session mutations need CSRF defenses and resolvers/services must check matching action/tenant/resource rules.
6. **No.** Keeping bearer tokens on the BFF reduces browser token exposure, yet the browser still automatically sends **cookies to the BFF**. The BFF must verify CSRF before calling APIs on the user's behalf.
7. **No.** CORS mainly regulates cross-origin JS response reading and preflighted requests; HTML forms/navigations are not comprehensively blocked by CORS alone. Both token/provenance policies and business authorization are required.

### Suggested Practice

Inventory every endpoint in an app using **cookie sessions**, classify by **safe/unsafe methods and side effects**, and tabulate: whether CSRF tokens exist, where Origin/Fetch Metadata are checked, where role/tenant/object PDPs execute, and how DB commits are guarded. Pick one legacy form route, add anti-CSRF middleware, canonicalize its action, and write a test proving **an authorized admin's forged request is still DENIED**.

## 16. Key Takeaways

- **CSRF abuses browser-attached ambient credentials**, especially session cookies, to trigger unintended requests. It requires neither stealing the cookie nor breaking authentication.
- **Authentication, anti-CSRF, and authorization are separate conditions.** Valid admin roles do not exempt CSRF; valid CSRF tokens grant no permissions on out-of-scope tenants or objects.
- **Session-bound synchronizer tokens** are a clean pattern for server-session web apps; when using double-submit cookies, prefer **signed, session-bound** designs over plain value equality.
- **SameSite, Origin/Referer, Fetch Metadata, strict methods/content types, and CORS** are supporting layers with distinct scopes and limits. Never treat one layer as a complete substitute for the rest.
- **Cookie-authenticated BFFs/APIs need CSRF defenses**, whereas **truly bearer-only APIs with zero ambient credentials** face a different CSRF threat model; both still require RBAC/ABAC/ACL and tenant checks.
- **OAuth login, logout, GraphQL, WebSockets, uploads, webhooks, and workers** must be analyzed by real credential paths and side effects, never exempted wholesale by route prefix.
- **Enforce on the server and verify actual side effects**: missing CSRF proof or missing permission must block; audits must preserve accurate actor, action, and outcome; role/grant/policy revocations must take effect per defined contracts.

**Conclusion:** A secure application asks not only "who is logged in?" or "what role do they hold?", but also verifies that web requests carry **appropriate anti-forgery proof** and operations hold **proper authority on the right resource**. Whenever any mandatory condition cannot be proven, **deny by default / fail closed** and allow zero unauthorized side effects.
