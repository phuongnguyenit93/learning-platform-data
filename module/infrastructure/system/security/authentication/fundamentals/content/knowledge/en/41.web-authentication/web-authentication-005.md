# Login form — Designing secure and usable web login forms

> **Chapter:** Web Authentication  
> **Topic:** Login form  
> **Scope:** Security Authentication Fundamentals — designing browser-based login forms, handling credentials securely, integrating sessions/MFA/passkeys, preventing CSRF and account enumeration, and protecting privacy and accessibility.

## Learning objectives

After this lesson, you can:

1. Describe the role of a login form in the overall web application authentication flow.
2. Design semantic HTML forms compatible with password managers and browser autofill.
3. Transmit credentials over HTTPS using appropriate methods while keeping secrets out of URLs and logs.
4. Protect login forms against CSRF, XSS, clickjacking, brute force, and account enumeration.
5. Handle login errors, MFA, and step-up without issuing sessions prematurely.
6. Manage session cookies securely after successful authentication.
7. Integrate passkeys or redirect to an identity provider without collecting IdP passwords directly.
8. Ensure forms include proper labels, keyboard navigation, error messages, and assistive technology support.
9. Build test suites covering browsers, servers, sessions, security headers, and error paths.

## 1. Where does a login form fit in the authentication flow?

A **login form** is the web interface where users initiate an authentication workflow. The form typically collects a username/email and password, or initiates another method such as a passkey, security key, one-time code, or federated login.

The form is only one part of the authentication system. Entering valid data into the UI does not prove identity. The server or identity provider must still verify credentials, enforce policy, complete MFA if required, and create a secure session.

A simple flow:

`````````mermaid
flowchart TD
    A["User opens login page"] --> B["Browser loads form over HTTPS"]
    B --> C["User enters credentials or selects passkey"]
    C --> D["Send request to authentication endpoint"]
    D --> E{"Credentials valid?"}
    E -- "No" --> F["Return safe error and apply risk controls"]
    F --> C
    E -- "Yes" --> G{"MFA/step-up required?"}
    G -- "Yes" --> H["Verify additional factor"]
    H --> I{"MFA succeeded?"}
    I -- "No" --> F
    I -- "Yes" --> J["Create new session"]
    G -- "No" --> J
    J --> K["Set secure session cookie"]
    K --> L["Redirect to permitted page"]
`````````

### Participating components

- **Browser:** renders the form, manages autofill, and dispatches requests;
- **Web application:** renders pages, enforces CSRF, and orchestrates the flow;
- **Authentication service:** verifies passwords, passkeys, or other factors;
- **Identity provider:** may handle login via OIDC/SAML;
- **Session store:** stores server-side session state;
- **Risk engine:** evaluates behavior, device, and anomaly signals;
- **Audit pipeline:** logs authentication outcomes without logging secrets.

A form must never decide that a user is authenticated merely because client-side JavaScript returns success. Authentication decisions must be verified by the server and backed by authoritative state.

## 2. Semantic HTML form design

Standard HTML forms are typically well compatible with browsers, password managers, autofill, accessibility tools, and testing frameworks.

### Basic password form example

`````````html
<form method="post" action="/login" autocomplete="on">
  <input type="hidden" name="csrf_token" value="SERVER_GENERATED_TOKEN">

  <div>
    <label for="username">Email or username</label>
    <input
      id="username"
      name="username"
      type="text"
      autocomplete="username"
      autocapitalize="none"
      spellcheck="false"
      required
    >
  </div>

  <div>
    <label for="password">Password</label>
    <input
      id="password"
      name="password"
      type="password"
      autocomplete="current-password"
      required
    >
  </div>

  <button type="submit">Sign in</button>
</form>
`````````

This is a structural example. The CSRF token must be generated and verified on the server—never use placeholder strings in production. The endpoint must operate over HTTPS and handle requests per policy.

### Using appropriate input types and autocomplete

| Field | Suggested HTML | Purpose |
| --- | --- | --- |
| Username/email | `type="text"` or `type="email"` per identifier | Enables browser/password manager username recognition |
| Login password | `type="password"` | Masks characters in the UI |
| Registration/change password | `type="password"` | Uses `autocomplete="new-password"` |
| OTP | `type="text"` or `type="tel"` per UX | Uses `autocomplete="one-time-code"` |
| Submit | `button type="submit"` | Triggers standard form submission |

For usernames, `autocomplete="username"` helps password managers match the right credential. For sign-in passwords, use `autocomplete="current-password"`; when creating or changing passwords, use `autocomplete="new-password"`. OTP inputs can use `autocomplete="one-time-code"` to support autofill on compatible platforms.

Do not arbitrarily set `autocomplete="off"` on login forms. Blocking password managers often pushes users to choose weak passwords, reuse passwords, or store secrets in less secure locations.

### Do not rely solely on placeholders

Every input needs a label accessible to assistive technologies. Placeholders can offer brief hints, yet cannot replace labels because they disappear once a user types and often lack sufficient contrast.

### Do not rely exclusively on JavaScript

Forms should be submittable via standard HTML. JavaScript can enhance UX—such as showing a loading state or lightweight client-side format validation—but the server must still validate all inputs and determine outcomes.

## 3. Transmitting credentials securely

Credentials are sensitive data. How the form transmits data and how the application handles requests directly influence password exposure risk.

### Use HTTPS

- Serve the login page and authentication endpoints exclusively over HTTPS;
- Redirect HTTP to HTTPS before rendering the form;
- Enable HSTS according to the domain rollout plan;
- Use valid certificates and modern TLS configurations;
- Never load login scripts, images, or stylesheets over HTTP;
- Eliminate mixed content.

HTTPS protects data in transit between browser and endpoint, but does not protect passwords if the browser, server, extensions, third-party scripts, or logs are compromised.

### Use POST, never GET

Passwords must never be placed in query strings or URLs. URLs can appear in browser history, proxy logs, referrers, analytics, and screenshots. Use a `POST` body with an appropriate content type.

`POST` does not encrypt data by itself; TLS protects transport. Servers must also avoid logging raw request bodies or `Authorization` headers.

### Never echo passwords

When returning errors, never echo back the username/password or the entire received payload. Never put credentials into:

- URLs or redirect parameters;
- HTML error pages;
- JavaScript console;
- Application logs/APM traces;
- Analytics events;
- Crash reports;
- Automated support tickets.

### Request limits

The server should enforce limits on body size, field count, username/password lengths, and processing time. Length limits should be generous enough for valid long passphrases and Unicode; never silently truncate passwords.

## 4. CSRF and login CSRF

Cross-Site Request Forgery (CSRF) is often discussed for authenticated actions, yet login endpoints can also be targeted.

### What is login CSRF?

An attacker can force a victim's browser to submit a login form using credentials belonging to the attacker. If login succeeds, the victim's browser is attached to the attacker's account. The victim may then upload data, save payment details, or create content inside an account the attacker controls, allowing the attacker to later retrieve that data.

### Controls

- Use synchronizer CSRF tokens or an equivalent mechanism for login transactions;
- Bind the token to session/pre-auth state and verify it server-side;
- Validate `Origin` when present and appropriate;
- Use Fetch Metadata as an additional signal;
- Configure appropriate `SameSite` cookies;
- Do not rely solely on `SameSite` to stop all CSRF;
- Do not allow login endpoints to switch accounts or sessions via arbitrary parameters.

### CSRF tokens

Tokens must be generated from a secure random source, bound to the transaction/session, time-limited, and verified server-side. Never embed static tokens in cached HTML or share a single value across users.

### SameSite

`SameSite=Lax` or `Strict` can reduce certain cross-site cookie requests. However, selection depends on SSO flows, redirects, and product needs. Real browser behavior must be verified alongside appropriate CSRF protections.

## 5. XSS, clickjacking, and protecting the login page

If an attacker executes scripts in the application's origin, they can read user inputs, manipulate the DOM, issue requests, or steal sessions depending on configuration. The login page must be hardened as a high-sensitivity page.

### XSS prevention

- Context-aware output encoding for HTML/attribute/JavaScript contexts;
- Avoid passing untrusted data into `innerHTML`;
- Use template engines with auto-escaping;
- Sanitize HTML content if the product legitimately permits HTML;
- Deploy an appropriate Content Security Policy;
- Restrict third-party scripts on login pages;
- Avoid inline scripts or restrict them with CSP nonces/hashes;
- Keep dependencies updated and manage supply chain security.

### Content Security Policy

A policy can restrict scripts, styles, form destinations, and frame ancestors. Configurations must match the actual application; never copy a sample policy and add `unsafe-inline`/`unsafe-eval` until everything runs.

### Clickjacking

Attackers can embed a login page inside a frame on a deceptive page to trick users into clicking. Use CSP `frame-ancestors` and/or `X-Frame-Options` aligned with embedding requirements. If the app needs to be embedded by a trusted domain, allowlist only that specific domain.

### Minimize scripts on the login page

Do not load analytics, chat widgets, advertising scripts, or unnecessary tag managers on pages collecting passwords. Third-party scripts running with origin privileges can read inputs or tamper with forms.

## 6. Server-side password verification

The browser is not the final authority for password verification. Client-side checks only improve UX; attackers can bypass JavaScript and send requests directly.

### Server-side flow

1. Parse the request and verify CSRF;
2. Normalize the username per identity policy;
3. Look up the account using anti-enumeration controls;
4. Fetch the password hash and metadata from the credential store;
5. Verify using a standard password hashing library;
6. Evaluate rate limits, risk, and account status;
7. If required, prompt for MFA/step-up;
8. Only after all steps pass, create an authenticated session;
9. Record the audit outcome without storing the password.

### Password storage

Never store plaintext passwords or use bare SHA-256. Use a dedicated password hashing function such as Argon2id or an approved platform/policy option, with a unique salt per password and benchmarked cost parameters.

A pepper may serve as an added layer if stored separately from the database in a secret manager/KMS/HSM. Never invent custom cryptographic algorithms.

### Do not trust client-supplied fields

Fields such as `user_id`, `role`, `is_admin`, `authenticated=true`, or `account_status` sent by the browser must never dictate identity or permissions. The server must derive the principal from verified credentials and authorization policy.

## 7. Preventing brute force, spraying, and credential stuffing

Login forms are natural targets for bots and automation. Defenses need multiple dimensions to avoid both missing distributed attacks and locking out legitimate users.

### Multi-dimensional rate limiting

- By account/subject;
- By IP or network;
- By device/session signal;
- By tenant/application;
- Globally across the authentication service;
- By behavior and risk.

Never rely on a single IP threshold because many legitimate users share NAT, VPNs, or mobile networks. Never lock accounts indefinitely just because an outsider sends wrong passwords.

### Progressive delays and adaptive challenges

Increase delays, trigger extra challenges, or require step-up when suspicious patterns emerge. CAPTCHA is only a supplemental layer; accessibility alternatives are needed, and it never replaces MFA or rate limiting.

### Error messages that do not leak accounts

Avoid returning distinct messages for nonexistent usernames, wrong passwords, and restricted accounts if doing so allows enumeration. Public responses can remain generic while internal audits capture exact reason codes.

### Breached-password screening

During password creation or rotation, check whether a password is common or appears in breach corpora. Protect candidate passwords during lookup; never send plaintext to third parties or write them to logs.

## 8. Error messages and form states

Forms must tell users what to do next without disclosing details that aid attackers.

### Message for invalid credentials

A generic message can read:

`````````text
Unable to sign in with the provided credentials. Please check them and try again.
`````````

Do not disclose whether a username exists or whether an account is locked if the caller is unauthenticated and disclosure poses risk.

### Actionable errors

Provide helpful guidance where appropriate:

- Temporary connectivity failure: try again shortly;
- Too many attempts: wait as instructed rather than retrying rapidly;
- MFA required: complete the next verification step;
- Password expired per valid policy: transition into a secure password-change flow;
- Account needs assistance: point to published support channels.

### Error accessibility

- Place errors near the relevant field;
- Use `aria-describedby` to associate inputs with error descriptions;
- Set `aria-invalid` when a field fails validation;
- Provide an easily discoverable error summary on failed submissions;
- Move focus to the error summary or first invalid field by design;
- Never rely solely on red coloring to indicate errors;
- Preserve username input unless clearing is necessary, while always considering clearing passwords after failure;
- Do not automatically clear user input when a network request fails.

### Avoid overly vague errors that hurt usability

Avoiding account state disclosure does not mean refusing to help users. Include a "Forgot password?" link, hints to check keyboard layout or Caps Lock, or alternative sign-in options without confirming whether the account exists.

## 9. MFA and step-up after passwords

If an account requires MFA, a valid password completes only the first step. Never create a fully privileged session before additional factors are verified.

### Pre-authentication state

After a valid password, the server can issue a short-lived pre-authentication state:

- Bound to the specific account and login transaction;
- Short expiry;
- Authorized solely to invoke MFA endpoints;
- Never accepted as an authenticated session;
- Protected by rate limits and attempt caps;
- Consumed once MFA succeeds or expires.

### Illustrative flow

`````````mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web app
    participant A as Auth service
    B->>W: POST username/password + CSRF
    W->>A: Verify password
    A-->>W: Password valid, MFA required
    W-->>B: Pre-auth state + MFA challenge
    B->>W: Submit OTP/passkey approval
    W->>A: Verify second factor
    A-->>W: MFA valid
    W->>W: Rotate session ID, create authenticated session
    W-->>B: Set-Cookie session
`````````

### MFA controls

- Never log OTPs or push approval secrets;
- Limit failed attempts;
- Bind challenges to transactions;
- Never allow approval of unsolicited challenges;
- Include context such as application, location, or action where suitable;
- Mitigate MFA fatigue using prompt throttling and alerts;
- Prefer phishing-resistant methods for sensitive accounts.

## 10. Passkeys and passwordless login

Login forms can support passkeys alongside passwords or operate passwordlessly.

### Passkey flow

1. The browser requests a WebAuthn challenge from the server;
2. The server stores the challenge bound to the login transaction;
3. The browser calls the WebAuthn API;
4. The authenticator performs user verification and signs the assertion;
5. The browser sends the assertion to the server;
6. The server verifies the challenge, origin, RP ID, credential, signature, and transaction state;
7. The server consumes the challenge and creates a new session.

### Never verify in the browser

The browser merely transports the WebAuthn result. The server must verify the signature and all protocol requirements. Never trust a JavaScript flag like `passkeySuccess=true`.

### UX

- Support password manager/passkey autofill;
- Optionally provide a "Sign in with a passkey" button;
- Use conditional mediation/autofill where platform support exists;
- Offer clear guidance when users lack a passkey on the current device;
- Recovery/fallbacks must have commensurate assurance and not weaken the entire system.

### Password fallback

If password fallback remains enabled, it must maintain matching rate limits, password storage, MFA, and recovery policies. A weak fallback becomes a bypass around passkeys.

## 11. Federated login via OIDC/SAML

When an app uses an external or corporate identity provider, the browser should redirect to the IdP's sign-in endpoint. The application should not prompt users to type their IdP password into its own form.

### OpenID Connect

For web applications using Authorization Code Flow:

- Use `state` to bind callbacks to browser transactions;
- Use `nonce` to bind ID tokens to authentication requests;
- Use PKCE to protect authorization codes;
- Verify issuer, audience, signature, expiry, and `nonce`;
- Redirect only to registered URIs;
- Reject duplicate callbacks or mismatched `state`.

### SAML

The SP must check signature, issuer, audience, recipient/destination, time conditions, `InResponseTo` when applicable, and assertion ID replay. Never establish a session simply because the browser posted an unverified XML assertion.

### Account linking

Never auto-link accounts solely on an email claim unless trust policy permits it. Verify stable issuer/subject pairs, verified email semantics, and require reauthentication/consent for sensitive identity linking.

## 12. Session cookies after login

Once authentication and MFA finish, the server creates a new session. Because cookies are bearer credentials, protect them carefully.

### Session fixation

Attackers may try to force victims onto a known session ID. Upon successful login, the server must rotate/regenerate the session ID and never elevate a pre-existing session ID.

### Cookie attributes

Example:

`````````http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
`````````

This is an illustrative example. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute per browser rules; confirm compatibility with real domain/deployment setups.

| Attribute | Purpose |
| --- | --- |
| `Secure` | Send cookie over HTTPS only |
| `HttpOnly` | Prevent direct JavaScript reads |
| `SameSite` | Reduce certain cross-site cookie requests |
| `Path` | Restrict request paths receiving the cookie |
| `Domain` | Omit unless subdomain sharing is required |
| `Max-Age`/`Expires` | Define cookie lifetime |

Cookies should hold random session identifiers—not passwords or full sensitive profiles/permissions. Session state and authorization must be enforced on the server.

### Session lifecycle

- Idle and absolute timeouts;
- Logout revokes server-side sessions;
- Password changes/recovery may revoke other sessions;
- Step-up may rotate the session ID;
- Monitor anomalous sessions;
- Never place session tokens in URLs or logs;
- Apply CSRF protections for data-modifying operations.

## 13. Remember me and trusted devices

"Remember me" extends login persistence for convenience, yet increases the value of stolen credentials.

### Never store passwords

Never store passwords in `localStorage`, cookies, or browser databases for auto-refill. Use dedicated session/persistent tokens managed server-side.

### Persistent sessions

- Random tokens with high entropy;
- Store server-side verifiers/hashes where appropriate;
- Rotate tokens on use;
- Detect token reuse;
- Support per-device revocation;
- Bound lifetime and scope;
- Protect cookies with `Secure`/`HttpOnly`/`SameSite`;
- Let users inspect and revoke devices/sessions.

Never mark a device as permanently trusted merely because it logged in once. Device signals inform risk scoring rather than replacing authentication.

## 14. Post-login redirects

Applications often forward users to their intended destination after login. If return URLs are unchecked, attackers can exploit open redirects to phish users or steal authorization responses.

### Controls

- Prefer storing canonicalized relative paths in server-side transactions;
- If absolute URLs are allowed, enforce an explicit origin allowlist;
- Reject `javascript:`, `data:`, or untrusted schemes;
- Check host, port, path, and encoding after canonicalization;
- Never take redirect targets directly from unverified hidden fields;
- Maintain `state`/correlation binding for login transactions.

### Examples

Accept:

`````````text
/account
/orders?filter=open
`````````

Reject:

`````````text
https://attacker.example/collect
//attacker.example/path
javascript:alert(1)
`````````

Examples are illustrative. URL rules must match your router and deployment; improper canonicalization can allowlist-bypass.

## 15. Accessibility and user experience

A secure login form must work across devices, input methods, and assistive technologies. Poor UX pushes users toward weak passwords, skipping MFA, or circumventing controls.

### UX checklist

- Clear labels for every field;
- Full keyboard operability;
- Visible focus indicators;
- Logical tab order;
- Screen-reader-accessible error summaries and inline errors;
- Never rely on color alone;
- Support zoom and small screens;
- Ensure password managers and autofill work;
- Allow pasting passwords;
- Provide a show/hide password toggle with an accessible name and clear state;
- Never auto-submit before explicit user confirmation;
- Avoid puzzles or unnecessary friction;
- Provide alternatives if CAPTCHAs or biometrics are unsuitable.

### Show/hide password

A password visibility toggle improves usability. It must never modify the input value, send the password to servers, or log values. The button must have `type="button"` to avoid accidentally submitting the form and maintain accessible state attributes.

### Avoid harmful password policies

Permit long passphrases, password managers, pasting, and Unicode per policy. Avoid forcing arbitrary character substitutions or pointless periodic rotations.

## 16. Privacy and data minimization

Login pages commonly process usernames, passwords, IPs, device signals, MFA contexts, and occasionally other personal data. Collect only data needed for authentication, abuse prevention, and auditing.

### Principles

- Never log passwords/OTPs/recovery codes;
- Limit fingerprinting data and retention;
- Never send input fields to analytics;
- Never run session replay/heatmap scripts on credential entry areas;
- Keep unnecessary PII out of error pages;
- Restrict access to audit logs;
- Disclose usage of device/risk signals;
- Protect backups, traces, and support bundles.

### Third-party scripts

Any script executing on the login origin can observe the DOM or inputs. Audit dependencies, enforce version pinning policies, CSP, SRI where suitable, and load only essential components.

## 17. Logging and monitoring login forms

Audits must capture enough detail to detect attacks and investigate incidents without recording raw credentials.

### Suggested events

| Event | Suggested safe fields |
| --- | --- |
| `auth.login.page_viewed` | Request ID, route, coarse client context |
| `auth.login.started` | Interaction ID, subject reference if available, client |
| `auth.login.failed` | Internal reason code, subject reference, source/device reference |
| `auth.login.succeeded` | Subject, method, session reference |
| `auth.mfa.required` | Transaction reference, factor type |
| `auth.mfa.failed/succeeded` | Factor reference, outcome, transaction |
| `auth.passkey.started/completed` | Credential reference, challenge transaction, outcome |
| `auth.session.created` | Session reference, subject, method |
| `auth.session.revoked` | Session reference, reason, actor |
| `auth.rate_limited` | Dimension, policy version, result |

Never log passwords, OTPs, TOTP seeds, private keys, raw assertions, raw access tokens, refresh tokens, cookies, or CSRF tokens.

### Metrics to monitor

- Login success/failure rates;
- Failures by route, client, network, and account cohort;
- MFA challenge completion/failure rates;
- Passkey adoption and fallback rates;
- Rate-limit activations;
- Login successes following sequences of failures;
- Session creation/revocation latency;
- Error response distributions;
- Rates of missing CSRF tokens or anomalous origins;
- Browser compatibility/accessibility issues.

Do not use metrics to automatically lock accounts en masse without analyzing NAT, VPN, mobile networks, and baselines.

## 18. Threat model: common login form flaws

| Risk | How it happens | Control |
| --- | --- | --- |
| Credential interception | Form sent over HTTP or mixed content | HTTPS, HSTS, no HTTP assets |
| Password in URL | Using GET or redirect query parameters | POST body, redaction |
| CSRF/login CSRF | Attacker forces browser to submit login | CSRF tokens, `Origin`/Fetch Metadata, `SameSite` |
| XSS | Malicious script reads passwords or sessions | Output encoding, CSP, dependency controls |
| Clickjacking | Form embedded in deceptive frame | CSP `frame-ancestors`/`X-Frame-Options` |
| Brute force | Trying many passwords | Multi-dimensional rate limits, progressive delays |
| Password spraying | Trying few passwords across many accounts | Detection by subject/source/campaign |
| Credential stuffing | Reusing breached password pairs | Breach screening, MFA/passkeys, detection |
| Account enumeration | Responses reveal account existence | Generic public responses and timing review |
| Session fixation | Reusing pre-login session ID | Rotate session ID after authentication |
| Premature session | Creating full session prior to MFA | Limited, short-lived pre-auth state |
| Open redirect | `returnUrl` points to attacker domain | Relative paths/allowlists and canonicalization |
| Token theft | Tokens stored in URL/`localStorage`/logs | Secure cookies, short lifetimes, rotation/revocation |
| MFA fatigue | Repeated prompts tricking approval | Rate limits, number matching/context, alerts |
| Weak fallback | Password/recovery weaker than passkey | Consistent assurance across all entry paths |
| Third-party scripts | External scripts inspect DOM/inputs | Minimize scripts, CSP, integrity/review |
| Cache leakage | Login page/response improperly cached | Appropriate `Cache-Control`, `no-store` for sensitive content |
| Information leakage | Errors expose stack traces or account state | Response sanitization and request IDs |

## 19. Design scenario: login form for an employee portal

An employee portal uses username/password, TOTP, and session cookies. The login page includes analytics, a remember-password toggle, a redirect parameter, and distinct error messages for nonexistent accounts.

### Flaws in the initial design

1. Form uses `GET`, putting passwords in the URL;
2. Autofill blocked via `autocomplete="off"`;
3. Endpoint lacks CSRF validation;
4. Error messages leak account existence;
5. Rate limiting keys solely on IP;
6. Authenticated session created immediately after password before TOTP finishes;
7. Session ID unchanged after login;
8. `returnUrl` redirected directly;
9. Analytics script executes on password entry page;
10. Cookie lacks `Secure` and `HttpOnly`.

### Redesign

1. Form `POST`s to an HTTPS endpoint with a CSRF token bound to the pre-auth transaction.
2. Use `autocomplete="username"`/`"current-password"` and semantic labels.
3. Remove analytics/session replay scripts from credential inputs.
4. Consistent public error responses while internal audits keep reason codes.
5. Rate limits across account, source, device, tenant, and service with progressive delays.
6. Verify passwords server-side with a dedicated password hashing function.
7. After a valid password, create a short-lived pre-auth state permitting only TOTP verification.
8. After TOTP succeeds, rotate the session ID and create an authenticated session.
9. Set `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only cookies.
10. Validate return paths via relative paths or an allowlist.
11. Apply CSP, `frame-ancestors`, and appropriate cache policies.
12. Record audits without passwords, OTPs, or session cookies.

### Expected outcomes

- Credentials never appear in URLs or logs;
- Password managers and autofill function smoothly;
- Attackers cannot easily exploit login CSRF or enumeration;
- No full session exists prior to MFA;
- Pre-auth sessions cannot be elevated;
- Redirects cannot send users to arbitrary origins;
- Login failures/successes can be investigated via request IDs and audit references.

## 20. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| HTTPS only | Open login over HTTP | Redirects to HTTPS before credential entry |
| HSTS | Inspect response security headers | HSTS matches policy |
| POST method | Submit form | Password does not appear in URL |
| Autocomplete | Inspect username/password fields | Correctly uses `username`/`current-password` |
| Password manager | Test autofill/paste | Works properly |
| Labels | Test with screen reader | Fields have accessible names |
| Keyboard | Navigate solely via keyboard | Flow completes with visible focus |
| Missing CSRF | Submit without token | Server rejects |
| CSRF replay | Submit expired/consumed transaction token | Server rejects per policy |
| Login CSRF | Force browser to submit attacker account | Does not bind victim to attacker's session |
| Origin mismatch | Send request from disallowed origin | Rejected/evaluated per policy |
| XSS payload | Inject payload in username/error context | Script does not execute |
| Clickjacking | Embed login in untrusted frame | Blocked |
| Mixed content | Inspect login assets | No HTTP resources loaded |
| Account enumeration | Compare existing vs. nonexistent accounts | No easily exploitable public difference |
| Brute force | Try repeated passwords | Rate limit/progressive delay activates |
| Distributed attempts | Spread requests across sources | Multi-dimensional detection triggers |
| Password hashes | Inspect credential store | No plaintext or bare fast hashes |
| Password logging | Inspect logs/APM | No candidate passwords recorded |
| MFA required | Enter right password but skip MFA | No authenticated session granted |
| MFA replay | Reuse OTP/challenge | Rejected per one-time policy |
| Session fixation | Hold pre-login session ID and log in | New session ID issued |
| Cookie flags | Inspect `Set-Cookie` | `Secure`, `HttpOnly`, `SameSite` match policy |
| Logout | Log out then reuse cookie | Session revoked |
| Password reset | Reset password | Sessions/tokens handled per policy |
| Passkey challenge | Submit valid assertion | Server verifies challenge/origin/RP ID |
| Passkey replay | Resubmit old assertion | Rejected |
| OIDC state mismatch | Send mismatched callback `state` | Client rejects |
| OIDC nonce mismatch | Mismatched ID token `nonce` | Client rejects |
| Open redirect | Supply `returnUrl` to external domain | Rejected or replaced with safe destination |
| Third-party scripts | Inspect login page requests | No unnecessary scripts loaded |
| Caching | Inspect sensitive responses | Appropriate `Cache-Control` set |
| Error accessibility | Trigger error and test with screen reader | Errors announced clearly |
| Unicode/password length | Use long passphrases/valid Unicode | Not truncated or inconsistently normalized |
| Rate-limit recovery | Probe forgot-password endpoint | Also rate-limited and anti-enumeration |
| Audit redaction | Inspect events | No OTPs, passwords, cookies, or tokens |

Tests must run across real browsers, APIs, session stores, identity providers, and audit pipelines. Unit tests on HTML alone do not prove CSRF, cookie, redirect, or session lifecycle safety in production.

## 21. Login form implementation checklist

- **Transport:** Login page and endpoints strictly HTTPS?
- **HTML:** Form uses `POST`, proper input types, and `autocomplete`?
- **Accessibility:** Labels, keyboard flow, focus, error summary, and screen reader support?
- **Password managers:** Autofill and paste permitted?
- **Credential handling:** Passwords absent from URLs, logs, analytics, or error bodies?
- **CSRF:** Login transactions protected with CSRF tokens and `Origin`/Fetch Metadata policies?
- **XSS:** Output encoding, CSP, and third-party script controls active?
- **Clickjacking:** `frame-ancestors`/`X-Frame-Options` configured?
- **Abuse protection:** Multi-dimensional rate limiting, progressive delays, and detection?
- **Enumeration:** Public responses hide account existence/state?
- **Password storage:** Dedicated password hashing, unique salts, tuned parameters?
- **MFA:** Full session withheld until required factors succeed?
- **Passkeys:** Challenges generated/verified/consumed server-side?
- **Federation:** OIDC/SAML follow protocol without collecting IdP passwords?
- **Sessions:** Session IDs rotated; `Secure`/`HttpOnly`/`SameSite` cookies and revocation?
- **Redirects:** Return paths validated; zero open redirects?
- **Remember me:** No stored passwords; persistent tokens rotate/revoke properly?
- **Privacy:** Minimal collection/logging; login page trims third-party scripts?
- **Cache:** Sensitive responses protected against improper caching?
- **Audit:** Events carry request IDs/reason codes without secrets?
- **Testing:** CSRF, XSS, brute force, MFA, session fixation, redirects, and accessibility verified?

### Self-check questions

1. Why is a login form only the starting interface for authentication rather than proof that a user is authenticated?
2. Why should password fields use `autocomplete="current-password"`?
3. Why is `POST` insufficient if the page does not use HTTPS?
4. How can login CSRF attach a victim to an attacker's account?
5. Why must an authenticated session not be created before MFA finishes?
6. How is session fixation prevented?
7. Why should error messages avoid account enumeration?
8. Why should analytics or session-replay scripts not be loaded on password entry pages?
9. Which parts of a login flow do OIDC `state`, `nonce`, and PKCE protect?
10. Why can a weak password fallback undermine the security value of passkeys?
11. Does a `SameSite` cookie completely replace CSRF tokens?
12. Which tests must run in a real browser rather than HTML unit tests alone?

## Conclusion

**A secure login form combines semantic HTML, HTTPS credential transport, complete server-side verification, and post-authentication session management.** Forms must support password managers, autofill, and accessibility; defend against CSRF/login CSRF, XSS, clickjacking, brute force, and account enumeration; and keep secrets out of URLs, logs, and analytics. When MFA, passkeys, or federation are involved, each transaction must be bound and verified per protocol before issuing a session. Session cookies must be rotated and properly attributed; redirects must be validated; and error responses and audits must provide operational visibility without exposing credentials or account states. Usability and security controls must be engineered together so users can sign in safely across browsers and devices.
