# Third-Party Cookie Restrictions and Silent Login

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Browser Applications** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and understand authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across many platforms. Its content does not depend on Java, Spring, or Spring Security.

Many web applications historically used hidden iframes to call an OpenID Provider (OP) with `prompt=none`, check the SSO cookie, and obtain a login result without displaying a login page. This approach depends on the browser sending the OP's cookie inside an iframe embedded within another website. That cookie is usually a **third-party cookie**.

Modern browsers may block, restrict, or partition third-party cookies for privacy reasons. Consequently, an iframe may fail to send the OP's SSO cookie even when the user is still logged into the OP if opened directly on the provider's site. As a result, silent authentication fails—typically with `login_required`—or cannot determine the session as the application expects.

`SameSite=None; Secure` is a necessary attribute for cookies to be eligible in certain cross-site contexts, but it does not force browsers to permit third-party cookies. Applications must design login flows that do not depend entirely on third-party cookies.

After this lesson, learners will be able to:

- Explain why iframe-based silent authentication depends on third-party cookies.
- Distinguish cross-site cookies, `SameSite`, cookie blocking, and partitioned storage.
- Identify impacts on `prompt=none`, session checks, and front-channel logout.
- Use top-level redirects with Authorization Code Flow and PKCE as a broadly compatible approach.
- Evaluate Backend for Frontend (BFF), FedCM, and Storage Access API based on browser capabilities.
- Handle silent authentication errors safely, avoiding redirect loops and security downgrades.

## First-Party and Third-Party Contexts

Cookies are bound to a domain/path and security attributes. When a browser sends cookies, the navigation context also matters:

- **First-party context**: the user is directly visiting the website of the domain owning the cookie, e.g., opening `https://identity.example` in the main tab.
- **Third-party context**: content from one site is embedded inside another site, e.g., `https://identity.example` running in an iframe on `https://app.example`.
- **Cross-site request**: a request crossing site boundaries per browser rules. The concept of a site is not identical to origin; scheme and registrable domain affect how browsers evaluate it.

For example, a user logs into `identity.example`, and the OP stores a session cookie on its domain. When the user opens `app.example`, the app embeds an iframe pointing to the OP to check SSO. Inside the iframe, `identity.example`'s cookie is used in a third-party context. The browser may block or partition that cookie.

This differs from a top-level navigation from `app.example` to `identity.example`: when the OP is the directly opened page, the OP's cookie is normally in a first-party context and can be sent according to browser cookie policies.

### Third-Party Cookies Are Not the Same as CORS

These mechanisms solve different problems:

| Mechanism | What Does It Control? | What Does It Not Solve? |
|---|---|---|
| Third-party cookie policy | Whether the browser sends/stores cookies in cross-site embedded contexts | Does not decide whether JavaScript may read responses under CORS. |
| CORS | Whether the browser lets scripts at one origin read responses from another origin per response headers | Does not force the browser to send third-party cookies if privacy policies block them. |
| `SameSite` | Whether cookies are sent in certain same-site/cross-site contexts | Does not override browser cookie blocking or partitioning policies. |

Adding `Access-Control-Allow-Origin` does not fix blocked cookies. Likewise, adding `SameSite=None` does not resolve CORS errors.

## How Does Silent Authentication via Iframe Work?

In OIDC, an RP can send an authorization request with `prompt=none` asking the OP not to show any UI. If the OP can identify the user from an active session and all other conditions are satisfied, the OP can return a result without interaction. If login, consent, or account selection is required, the OP must return an error rather than showing screens when `prompt=none` is requested.

A legacy implementation loads the authorization request inside a hidden iframe:

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant RP as RP app.example
    participant OP as OP identity.example
    U->>RP: Open application
    RP->>U: Create hidden iframe
    U->>OP: iframe loads /authorize?prompt=none
    Note over U,OP: OP needs SSO cookie in third-party context
    OP->>OP: Read OP session and process request
    OP-->>U: Redirect response inside iframe
    U-->>RP: Return result via callback/postMessage
    RP->>RP: Verify state, issuer, and OIDC result
```

If the browser blocks the OP's cookie inside the iframe, the OP cannot recognize an existing session. The `prompt=none` request may return `login_required` even though the user is signed into the OP when opened directly. Some browsers also partition storage by top-level site; an OP iframe inside two different RPs may see two separate cookie/storage jars.

### Other Features Can Also Be Affected

Third-party cookies and iframe storage may be used by:

- Silent authentication or silent token renewal.
- OIDC session management, such as a session status iframe.
- Front-channel logout when the OP needs to load RP pages/iframes.
- Embedded login widgets, embedded content, or consent pages displayed inside iframes.

Therefore, testing a single successful login is insufficient to conclude that session checks or cross-app logout will work across all browsers.

## What Does `SameSite` Help With and What Does It Not?

Cookies carry the `SameSite` attribute to govern when browsers send cookies by site context:

| Value | General Behavior | Example Usage |
|---|---|---|
| `Strict` | Restricts sending cookies on cross-site navigations | Sensitive sessions where external arrivals without cookies are acceptable. |
| `Lax` | Allows cookies on certain safe top-level navigations, restricts in cross-site iframes/subresources | Typical web session cookies needing top-level navigation support. |
| `None` | Allows sending cookies in cross-site contexts per cookie rules | OP cookies needed in cross-site iframes, normally paired with `Secure`. |

Header example:

```http
Set-Cookie: op_session=...; Path=/; Secure; HttpOnly; SameSite=None
```

`SameSite=None; Secure` only states that the cookie is eligible for cross-site contexts according to cookie attributes. Browsers can still block third-party cookies, restrict storage, or apply anti-tracking policies. Thus, never treat changing `SameSite` as a guaranteed fix for silent login.

For an RP's own session cookie, normally use `Secure`, `HttpOnly`, and `SameSite=Lax` or `Strict` depending on navigation flows. If a cross-site cookie is required for a specific design, evaluate additional CSRF risks, browser privacy controls, and session exposure.

## Cookie Partitioning and CHIPS

Some browsers partition cookies/storage by top-level site. Cookies for `identity.example` embedded in `app-a.example` may reside in a different partition from cookies of the same domain embedded in `app-b.example`.

Partitioning limits cross-site user tracking, yet changes assumptions about shared SSO via iframes. An OP session in RP A's partition is not necessarily readable inside an iframe belonging to RP B.

CHIPS (Cookies Having Independent Partitioned State) allows certain cookies marked `Partitioned` to operate inside an isolated partition per top-level site, normally combined with `Secure`:

```http
Set-Cookie: embedded_state=...; Secure; HttpOnly; SameSite=None; Partitioned
```

Partitioned cookies are useful for embedded state that should be isolated per parent site. It is **not** a way to restore a global SSO cookie shared across all RPs: each top-level site has its own partition by design. Support and implementation details vary by browser/version.

Do not mechanically convert OP login cookies or refresh tokens into partitioned cookies. Clearly determine what state a cookie represents, who uses it, and whether it must be shared across RPs.

## More Reliable Alternative: Top-Level Redirect

Instead of relying on a hidden iframe to read the OP cookie in a third-party context, the RP can perform a top-level browser redirect to the Authorization Endpoint. When the OP becomes the directly opened page, the OP cookie is typically handled in a first-party context.

The standard flow for browser apps is Authorization Code Flow with PKCE:

```mermaid
sequenceDiagram
    participant U as Browser
    participant RP as RP app.example
    participant OP as OP identity.example
    U->>RP: Access application
    RP->>RP: Generate state, nonce, code_verifier
    RP->>U: Top-level redirect to OP with code_challenge
    U->>OP: Open Authorization Endpoint
    Note over U,OP: OP is in first-party context; browser can send OP cookie
    OP->>OP: Check SSO session
    alt OP session valid and policy permits
        OP-->>U: Redirect to callback with authorization code
    else Interaction or consent required
        OP->>U: Display login/consent
        U->>OP: Complete interaction
        OP-->>U: Redirect to callback with authorization code
    end
    U->>RP: Send authorization code and state
    RP->>RP: Verify state and browser transaction
    RP->>OP: Exchange code with code_verifier
    OP-->>RP: Token response
    RP->>RP: Verify ID Token and create session
```

If the OP holds an active SSO session and policy allows, the user can return to the RP without re-entering a password. If no session exists or the OP requires consent/re-authentication, the OP displays interaction per policy.

### Protecting the Redirect Flow

- Use Authorization Code Flow; never pass access tokens or ID Tokens directly via the front channel.
- Use PKCE with `S256`; keep `code_verifier` bound to the transaction and single-use.
- Generate random `state`, bind it to the browser session, and verify it on callback.
- With OIDC, generate random `nonce` and verify it in the ID Token.
- Register exact redirect URIs; avoid broad wildcards or open redirects.
- Validate the issuer when supporting multiple OPs to prevent authorization server mix-up.
- Authorization codes must be exchanged over the back channel, and never log codes/verifiers/tokens.
- Verify signature, issuer, audience, expiration, and OIDC claims before establishing the RP session.

A top-level redirect causes a visible page navigation, yet it aligns much better with first-party cookie models and avoids hidden iframe dependencies. Applications can preserve navigation state to return users to their intended page after callback.

## Handling `prompt=none` Errors

`prompt=none` instructs the OP not to display any UI. If interaction is needed, the request cannot complete silent authentication.

Possible OIDC errors:

| Error | General Meaning | Expected RP Behavior |
|---|---|---|
| `login_required` | No suitable user session or OP requires login | Fall back to a top-level interactive authorization request. |
| `interaction_required` | User interaction needed to complete the request | Leave silent mode and present/explain the next step. |
| `consent_required` | New consent needed or current consent does not cover the request | Switch to an interactive consent flow. |
| `account_selection_required` | User needs to select an account | Open an interactive flow allowing account selection. |

RPs must never retry the same `prompt=none` hidden iframe endlessly. If cookies are blocked, retrying the request will not make the browser send cookies. End the silent transaction, verify `state`/correlation properly, and transition to a top-level flow.

If the user cancels or declines login/consent, the RP remains unauthenticated and must not perform actions requiring login. Never treat a stale RP session or client-side data as proof replacing fresh authentication.

## Backend for Frontend (BFF)

For SPAs, one option is a Backend for Frontend. The browser interacts only with a same-site backend using a session cookie; the BFF retains access tokens/refresh tokens and executes OAuth/OIDC requests server-side.

```mermaid
flowchart LR
    B[Browser / SPA] -->|First-party session cookie| F[BFF]
    F -->|Authorization Code + PKCE; client auth if confidential| OP[OP / Authorization Server]
    OP -->|Tokens| F
    F -->|Access token| API[Resource API]
    API --> F
    F --> B
```

Advantages:

- Refresh tokens and client credentials do not need to live in JavaScript/browser storage.
- The browser can rely on a first-party application session cookie.
- The BFF centrally manages refresh, rotation, logout, and token revocation.
- Reduces direct token theft via XSS compared to long-lived storage in `localStorage`.

A BFF does not eliminate all browser risks. Cookies are sent automatically with requests, requiring CSRF protection, `Origin`/`Referer` checks per policy, `SameSite`, anti-CSRF tokens where appropriate, strict CORS, and session rotation. The BFF also becomes a high-value component to harden since it holds tokens and credentials.

Without a BFF, an SPA is a public client: use Authorization Code + PKCE and never embed a client secret. Avoid long-lived tokens in JavaScript-readable storage; prefer keeping tokens in memory when architecture allows, apply CSP, prevent XSS, and use refresh token rotation/sender-constraining when supported by the OP and required by policy.

## FedCM and Storage Access API

Browsers and the web ecosystem provide APIs to support identity federation and storage access under privacy controls.

### Federated Credential Management (FedCM)

FedCM is a browser-mediated API supporting federated login flows between RPs and IdPs. The browser can render account-selection/consent UI by design, reducing reliance on third-party cookies or hidden redirects.

FedCM requires support from the browser, IdP, and RP; APIs, privacy policies, and support levels vary by browser/version. Never assume every OP implements FedCM or every browser supports it identically. It is an option to evaluate within your actual ecosystem, not a universal drop-in replacement for all OIDC flows.

### Storage Access API

The Storage Access API allows embedded content to request browser permission to access first-party storage/cookies in certain third-party contexts. Browsers may require a user gesture, prior interaction history, or user prompts; final decisions rest on browser policy.

This API can assist certain embedded login experiences, yet should never be the sole path for login to succeed. If access is denied or unsupported, the application still needs a top-level redirect flow.

### Choosing an Approach

| Approach | Strengths | Limitations |
|---|---|---|
| Top-level redirect + Authorization Code/PKCE | Broadly compatible with browser models; OP cookies stay in first-party context | Involves page navigation; user may need to interact again. |
| BFF | Tokens kept server-side; browser uses first-party session | Requires backend, CSRF protection, and secure session operations. |
| FedCM | Browser-mediated federation, reduces third-party cookie reliance in supported flows | Requires browser/IdP support; compatibility is not uniform yet. |
| Storage Access API | Allows embedded content to request storage access | May require user gesture/permission; not guaranteed and not a general solution. |
| Hidden iframe `prompt=none` | Navigation-free experience when cookies/session are available | Depends on third-party cookies/storage and easily fails under privacy settings. |

## Logout and Session Management in the Browser

Third-party cookie restrictions can make iframe-based or embedded logout mechanisms less reliable. For instance, an OP may struggle to read cookies inside an iframe during session checks, or browsers may block RP iframes during front-channel logout.

Applications must distinguish:

- **RP logout**: ending the application session, clearing local cookies/sessions and stored tokens.
- **OP logout**: ending the SSO session at the OP per OIDC logout protocols when supported.
- **Token revocation**: revoking refresh/access tokens or grants at the Authorization Server.

Do not assume one operation accomplishes all three. An RP must terminate its local session even if front-channel logout fails due to browser policy. With a BFF, the backend clears server-side tokens and invalidates the session. With an SPA, clear tokens from memory/storage appropriately and end the RP session.

If using Back-Channel Logout, the OP calls the RP's configured backend endpoint directly without relying on the browser sending third-party cookies. The RP still must verify the logout token per OIDC Back-Channel Logout and handle `sid`/`sub` properly. Availability depends on OP and RP support.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Relying solely on hidden iframe `prompt=none` | Silent login fails when OP cookies are blocked/partitioned | Use top-level redirect as primary fallback; never loop iframes indefinitely. |
| Thinking `SameSite=None; Secure` forces browsers to send cookies | Browser privacy controls can still block third-party cookies | Test across browsers/privacy settings; design without third-party cookie reliance. |
| Confusing third-party cookies with CORS | Changing CORS headers leaves cookie errors unresolved | Analyze cookie policy and cross-origin response policy separately. |
| Using CHIPS expecting shared SSO across all RPs | Cookies are partitioned per top-level site | Understand partitioning isolates per parent site; use top-level OP flows for SSO. |
| Repeatedly retrying `prompt=none` after `login_required` | Redirect/iframe loops, higher load, and poor UX | Terminate the silent transaction and transition to an interactive flow. |
| Trusting `postMessage` from any origin | Attackers can forge callbacks or login data | Validate `event.origin`, `event.source`, state, and transaction; allow exact origins only. |
| Storing refresh tokens in `localStorage` uncontrolled | XSS can steal long-lived credentials | Prefer BFF; if SPA keeps tokens, limit lifetimes and protect runtime/storage. |
| Assuming failed logout iframe means session ended | OP or other RP sessions may remain active | Distinguish RP/OP logout and token revocation; use back-channel when supported. |
| Making Storage Access API mandatory | Browser/user denial leaves login stuck | Provide a top-level redirect fallback. |

## End-to-End Example

A project management app `app.example` uses OP `identity.example`. The user has signed into the OP and returns to the app. A legacy implementation creates a hidden iframe to send `prompt=none` whenever checking the session.

1. The browser blocks third-party cookies inside `identity.example`'s iframe.
2. The OP cannot read the SSO cookie, so it returns `login_required` or fails to confirm the session as expected.
3. The RP terminates the current silent transaction, avoids repeating the iframe, and does not treat the user as newly authenticated.
4. The RP creates a new authorization transaction with `state`, `nonce`, and PKCE verifier, performing a top-level redirect to the OP.
5. The OP opens directly in the browser; if the SSO cookie is valid and policy permits, the OP can return an authorization code without prompting for a password. Otherwise, the OP shows login/consent.
6. The RP receives the callback, validates state, exchanges the code on the back channel using the PKCE verifier, and verifies the ID Token.
7. The RP establishes or updates the application session. If using a BFF, tokens are saved backend-side and the browser holds only an `HttpOnly` session cookie.
8. When the user logs out, the RP terminates its local session and executes OP logout/token revocation per policy without relying solely on hidden iframes/front-channel calls.

If the browser/OP ecosystem supports FedCM, the RP can evaluate integrating it as an additional federation option. If experimenting with Storage Access API for embedded flows, always keep top-level redirect as the fallback path.

## Browser Compatibility Testing

Do not test only one browser on a developer workstation. Build a test matrix spanning browsers/versions, private modes, and privacy configurations.

Test cases should include:

- Third-party cookies allowed, blocked, and partitioned.
- User has an OP session, lacks an OP session, or has an expired OP session.
- `prompt=none` succeeding, returning `login_required`, `consent_required`, or `interaction_required`.
- Top-level redirect with OP cookies present and with OP cookies cleared.
- User canceling or declining consent.
- Callback opened in another tab or expired transaction state.
- Refresh token rotation, logout, and revocation across browser close/reopen.
- BFF cookies with `Secure`, `HttpOnly`, `SameSite`, and CSRF protection.
- FedCM/Storage Access API unsupported or declined by the user.
- Front-channel logout blocked while back-channel logout succeeds.

Measure silent auth success rates, interactive login fallback rates, login completion times, callback errors, and logout propagation. Never record cookies, authorization codes, access tokens, or refresh tokens in telemetry.

## Principles to Remember

- Silent authentication via iframe usually needs OP cookies in a third-party context; browsers may block or partition those cookies.
- `SameSite=None; Secure` marks a cookie eligible for cross-site attributes without overriding browser privacy controls.
- Third-party cookie policies differ from CORS; changing CORS does not fix blocked cookies.
- Partitioned cookies/CHIPS isolate state per top-level site; they do not create shared SSO across RPs.
- Top-level redirects with Authorization Code Flow and PKCE provide a broadly compatible fallback; verify state, nonce, issuer, and redirect URIs.
- `prompt=none` must never render interactive UI; upon `login_required` or similar errors, switch to an interactive flow rather than retrying endlessly.
- BFF keeps tokens/credentials server-side and uses first-party session cookies, yet still requires CSRF, session, and XSS protections.
- FedCM and Storage Access API may assist in specific browsers/IdPs, but verify real-world support and always retain a fallback.
- RP logout, OP logout, and token revocation are distinct actions; design logout without relying exclusively on iframes/front-channel calls.
