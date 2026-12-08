# Login form

> **Chapter:** Authentication browser  
> **Lesson:** Login form — designing secure login forms in the browser  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyze security boundaries between browser, origin, cookie, and web application to understand Same-Origin Policy (SOP), CORS, and isolation mechanisms; practice defending against XSS, CSRF, clickjacking with CSP, Trusted Types, security headers, and verify actual behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Design a login form using semantic HTML, HTTPS, and an appropriate submission method.
2. Configure `autocomplete` to support password managers and browser autofill.
3. Distinguish client-side validation from mandatory server-side validation and authentication.
4. Protect forms from CSRF and login CSRF.
5. Handle username/password without leaking credentials via URLs, logs, analytics, or client-side storage.
6. Understand password hashing, rate limiting, credential stuffing, and MFA on the server side.
7. Create secure sessions after login, prevent session fixation, and manage cookies.
8. Handle errors, post-login redirects, and secure logout states.
9. Protect the login page using CSP, security headers, and script source controls.
10. Build an accessible form and test it across browsers/password managers.

## 1. Where does the login form fit in browser authentication?

A login form is the interface for users to provide authentication information to an application. The browser collects input and sends it to the login endpoint; the server verifies credentials, applies authentication policies, and creates a session or returns the result of another authentication protocol.

The form is only part of the workflow. A page with a polished UI, full validation, or a disabled submit button still cannot prove who the user is on its own. The client runs in a user-controlled environment; all submitted data can be modified via DevTools, proxies, or custom programs.

A basic login flow:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Application server
    participant I as Identity store
    U->>B: Open login page over HTTPS
    B->>S: GET /login
    S-->>B: HTML form + CSRF token
    U->>B: Enter username and password
    B->>S: POST /login + credential + CSRF token
    S->>S: Validate request and rate limit
    S->>I: Verify password hash
    I-->>S: Verification result
    alt Valid credentials
        S->>S: Rotate session ID and create session
        S-->>B: Set-Cookie + redirect
        B-->>U: Logged-in page
    else Invalid credentials
        S-->>B: Generic error, no session created
        B-->>U: Display safe error
    end
```

In practice, there may be additional MFA, CAPTCHA/risk checks, email verification, passkeys, or redirects to an identity provider. Those steps do not change the principle: the server is where identity is verified and sessions are issued.

### 1.1. Responsibility boundaries

| Component | Responsibility |
|---|---|
| HTML form | Collect input using appropriate controls and submit the request |
| Browser | Protect transport, manage autofill/password managers, and enforce cookie policies |
| JavaScript | Improve UX, early validation, and UI state |
| Server login endpoint | Verify CSRF, rate limit, verify credentials, and create session |
| Identity store | Store password hashes or registered authentication credentials |
| Session layer | Maintain post-login identity, expiry, and revocation |
| Authorization layer | Decide what the user is allowed to do after login |

Do not use `required`, regex, disabled buttons, or a JavaScript variable like `isLoggedIn` as a security mechanism. Users can bypass all client-side checks.

### 1.2. Authentication differs from authorization

Authentication establishes identity. Authorization decides which resources or actions that identity is allowed to access or perform.

Successful login does not mean the user has admin permissions, can read every profile, or can access every tenant. The server must check authorization on every post-login request and resource.

## 2. Designing a secure HTML form

For traditional login forms, an HTML form can send a `POST` directly to the server. This approach is simple, highly compatible with browsers and password managers, and works even when JavaScript fails or is disabled.

### 2.1. Use POST over HTTPS

Do not send passwords in query strings or URL paths. URLs frequently appear in browser history, proxy logs, server access logs, analytics, screenshots, and observability systems.

Example form structure:

```html
<form id="login-form" method="post" action="/login">
  <input type="hidden" name="csrf_token" value="SERVER_RENDERED_TOKEN">

  <div>
    <label for="username">Email or username</label>
    <input
      id="username"
      name="username"
      type="text"
      autocomplete="username"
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

  <button type="submit">Log in</button>
</form>
<p id="login-status" role="status" aria-live="polite"></p>
```

`SERVER_RENDERED_TOKEN` is only a placeholder. The server must generate a random token bound to the session or active CSRF mechanism and render it safely; do not use a fixed string across all users.

Use `method="post"` because credentials are sensitive data and a login request creates or changes authentication state. HTTPS protects data in transit. POST by itself does not encrypt the content; without HTTPS, credentials can still be eavesdropped on.

### 2.2. Do not send credentials via GET

Insecure example:

```html
<form method="get" action="/login">
  <input name="username">
  <input name="password" type="password">
  <button type="submit">Log in</button>
</form>
```

The request can generate a URL like:

```text
/login?username=alice&password=secret
```

Passwords can be recorded in history, logs, or telemetry. Use POST and ensure logging systems do not record the login body or CSRF token.

### 2.3. Input type and name

- Use `type="password"` so the browser masks characters during input.
- Use `type="text"` or `type="email"` for username depending on account policy.
- Use stable `name` attributes so browsers/password managers recognize the fields.
- Do not use placeholders as replacements for labels.
- Do not use `readonly` or `disabled` to simulate credential protection.
- Do not automatically trim or alter passwords; whitespace may be a valid character if password policy allows it.

`type="email"` helps the browser perform basic format checks, but does not prove the email exists or belongs to the user. The server still needs validation and verification per account policy.

### 2.4. One form, one clear purpose

Keep the login form focused on authentication. If the page includes registration, forgot password, MFA, or social login, use clear actions and navigation. Do not place multiple submit buttons with ambiguous semantics or send the same credentials to multiple endpoints.

If there are multiple submit buttons, set explicit `name`/`value` attributes and ensure the server only processes allowed actions.

## 3. Autocomplete and password managers

Browser autofill and password managers help users choose strong passwords, avoid retyping credentials, and reduce phishing risks from having to memorize many passwords. Do not disable this feature merely to force manual typing.

### 3.1. Appropriate autocomplete values

| Field | Suggested value | Meaning |
|---|---|---|
| Login username/email | `username` | Account identifier used to log in |
| Current password | `current-password` | Password used for the login form |
| New password | `new-password` | Password being created or changed |
| One-time OTP | `one-time-code` | Single-use verification code if supported by the browser |
| Contact email | `email` | Email address |

For example, login uses `autocomplete="username"` and `autocomplete="current-password"`. Password change or registration forms use `new-password` for the new password field.

Do not attach `autocomplete="new-password"` to the current password because it can cause password managers to misinterpret the field's meaning.

### 3.2. Do not mechanically disable autocomplete

`autocomplete="off"` does not guarantee the browser will not autofill passwords. Browsers/password managers may ignore this directive for login credentials for security and UX benefits.

Instead of fighting autofill:

- Use clear labels and `name` attributes.
- Set the proper autocomplete token for the purpose.
- Do not randomize `name` on every render.
- Do not use hidden fields to trick password managers.
- Do not automatically copy passwords to the clipboard.
- Do not read passwords to send to analytics or telemetry.

### 3.3. Support paste and password managers

Do not block pasting in password fields. Blocking paste hinders password managers, forces users to type long passwords, and can encourage them to choose weaker passwords.

Do not require passwords to be manually typeable on a specific keyboard layout. Accept password managers, paste, and Unicode characters according to the published password policy.

### 3.4. Do not store passwords yourself on the client

Do not store passwords in:

- `localStorage` or `sessionStorage`.
- IndexedDB or Cache Storage.
- URLs, fragments, or query strings.
- Cookies created by JavaScript.
- Logs, analytics events, crash reports, or session replays.

Let the browser's password manager manage credentials according to user permissions and settings. The application only sends the password to the authentication endpoint over HTTPS and does not retain it after the request completes.

## 4. Validation: browser assists, server decides

Client-side validation helps users fix errors before submitting. It is not a security boundary because an attacker can disable JavaScript, modify the DOM, or send requests directly.

### 4.1. Use HTML constraint validation

Attributes such as `required`, `type="email"`, `minlength`, and `maxlength` can help the browser display basic errors. Only apply constraints that match account policy.

Example:

```html
<label for="email">Email</label>
<input
  id="email"
  name="username"
  type="email"
  autocomplete="username"
  inputmode="email"
  required
>
```

Do not enforce password constraints on the login form that differ from the rules used when the account was created. If a previously valid password is longer than a new limit, users may get locked out of their accounts.

### 4.2. Do not arbitrarily transform passwords

Do not automatically:

- Trim leading/trailing whitespace.
- Convert uppercase letters to lowercase.
- Normalize Unicode using a different rule than during registration.
- Truncate passwords to an arbitrary short limit.
- Replace or strip unrecognized characters.

Usernames/emails can be normalized according to a consistent identity policy. Passwords must be handled consistently with server-side registration and verification workflows. Do not assume all email systems handle case sensitivity identically.

### 4.3. Server validation is mandatory

The server needs to verify:

1. The request uses a method and content type supported by the endpoint.
2. The body size is within limits.
3. Username/password are present and of the expected data type.
4. Values do not exceed application resource limits.
5. CSRF token and Origin/Referer match policy.
6. Rate limits and risk controls are enforced.
7. Credentials are verified using a secure password verification workflow.

Do not return stack traces or database query information to the browser. Use internal error codes and generic messages for users.

### 4.4. Do not treat the submit button as a security lock

You can disable the button during submission to avoid double submits, but the server still has to handle duplicate requests, retries, and race conditions. If a successful login creates a new session, the server should manage old sessions per policy and avoid inconsistent states.

A client can send multiple parallel requests even while the button is disabled. Rate limiting and idempotent handling where appropriate remain necessary.

## 5. CSRF and login CSRF

CSRF (Cross-Site Request Forgery) occurs when the browser automatically sends requests carrying credentials, such as cookies, to a site where the user is logged in, while the user did not actively initiate that action.

Login endpoints can also be vulnerable to CSRF. This is commonly called **login CSRF**: an attacker causes the victim's browser to submit a login form with an attacker-controlled account. The victim may believe they are in their own account, and then enter information or upload data into the attacker's account.

### 5.1. Why does the login form also need CSRF protection?

A login endpoint typically does not yet have an authenticated session, yet the request still changes browser state: it establishes a login session. An attacker can force the browser to log into a different account owned by the attacker.

Example scenario:

1. The attacker creates an account on the service.
2. The attacker creates a malicious page containing a POST form to the service's login endpoint, pre-filled with the attacker account's username/password.
3. The victim visits the malicious page; the browser submits the form to the service.
4. If the login endpoint has no login CSRF defense, the victim's browser may get logged into the attacker's account.
5. The victim continues using the service and may submit private data into the account controlled by the attacker.

### 5.2. Synchronizer token

For server-rendered forms, the server can generate a random CSRF token bound to a pre-auth session or form state. The token is placed in a hidden field and verified upon receiving POST.

Principles:

- The token must be unpredictable and bound to the appropriate session/context.
- The token is not a password or session ID.
- Do not put the token in the URL.
- Do not record the token in logs or analytics.
- Verify the token on the server before processing login.
- The token must be rendered safely and not shared across all users.

Example hidden field:

```html
<input
  type="hidden"
  name="csrf_token"
  value="TOKEN_GENERATED_FOR_THIS_LOGIN_CONTEXT"
>
```

Token naming and storage/comparison mechanisms depend on the framework. Use maintained CSRF middleware whenever possible; avoid inventing custom token algorithms.

### 5.3. Checking Origin and Referer

For endpoints that only accept requests from browsers, the server can check the exact `Origin` against a scheme/host/port allowlist. If Origin is absent, policy may check `Referer` as a fallback in predefined environments.

Do not use substring checks. Do not accept any origin merely because the header is missing. Explicitly handle `Origin: null`, requests from sandboxed contexts, and non-browser clients.

Origin/Referer validation is an additional defense layer; combine it with CSRF tokens and an appropriate cookie policy.

### 5.4. SameSite cookies help but do not replace CSRF tokens

`SameSite=Lax` or `Strict` can prevent cookies from being sent on certain cross-site requests. However, cookie policies do not replace all CSRF defenses, especially when subdomains, redirect flows, differing browsers, or endpoints with multiple access paths exist.

`SameSite=None` allows cookies to participate in some cross-site contexts when `Secure` is set; if the application needs this configuration, evaluate CSRF more thoroughly.

### 5.5. Login CSRF and pre-auth sessions

One implementation approach is to create a pre-auth session when returning the login form, bind the CSRF token to that session, and rotate to a new session ID after successful authentication.

Flow:

1. Browser GETs the login page over HTTPS.
2. Server creates pre-auth state and token.
3. Server renders the token in the form.
4. Browser POSTs credentials and token.
5. Server verifies token, Origin, and credentials.
6. On successful login, server destroys the pre-auth state and creates a new session ID.

Do not upgrade a pre-auth session to an authenticated session while keeping the same session ID. Rotating the ID helps prevent session fixation.

## 6. Server-side password handling

The browser form should not dictate how passwords are stored. The server needs to verify passwords using a dedicated password hashing algorithm with a unique salt per credential and an appropriate cost factor.

### 6.1. Do not store passwords in plaintext

Do not store plaintext passwords in databases, logs, or configuration files. Do not use ordinary fast hashes such as a single SHA-256 pass for password storage. Fast hashes allow attackers to brute-force passwords at very high speeds if the database is leaked.

Use a password hashing function designed for passwords, such as Argon2id, scrypt, or bcrypt with an appropriate configuration and unique salt. Consider a pepper managed separately from the database if the architecture supports it.

### 6.2. Credential verification

General procedure:

1. Look up the account by the normalized identifier.
2. Retrieve the password hash and stored parameters.
3. Use a trusted library's password verification function to compare the submitted password.
4. Do not compare strings directly against hashes or write custom algorithms.
5. Apply policy when a hash needs rehashing due to outdated parameters.
6. Do not return the password hash to the browser.

For nonexistent usernames, the system can perform a dummy hash verification to reduce noticeable timing differences between existing and nonexistent accounts. This is an additional optimization; generic error messages and rate limits are still necessary.

### 6.3. Password policy and UX

Avoid enforcing complex password rules solely on the login form. The login form needs to accept valid passwords that are already registered. Password policies belong in credential creation/change workflows.

Do not display passwords in error messages. Do not ask users to send passwords via email/chat for "login support". Support staff do not need to know passwords.

### 6.4. Do not log credentials in telemetry

Before recording request logs, analytics, or error reports, strip the login body and sensitive fields. Check all of the following:

- Reverse proxy/access logs.
- APM and distributed tracing.
- Session replay and frontend analytics.
- Error monitoring.
- Debug logs in development.
- Middleware logs when request validation fails.

Redaction must happen before data is sent to storage systems or third parties.

## 7. Preventing brute force and credential stuffing

Attackers may try many passwords for one account (brute force), or use username/password pairs leaked from other services (credential stuffing). The login form is the entry point for these requests; the primary controls must reside on the server and infrastructure.

### 7.1. Multi-dimensional rate limiting

Combine limits by:

- Normalized account identifier.
- IP or network range based on trusted signals.
- Device/session risk signals if justified and compliant with privacy policy.
- Endpoint and overall system traffic.
- Consecutive failures and attempt rate over time.

Limiting by IP alone can affect users sharing NAT. Limiting by account alone can be abused to lock out a victim's account. Use a balanced strategy, monitor false positives, and do not reveal lockout status via error messages.

### 7.2. Do not lock accounts in an easily DoS-able way

Hard-locking an account after a fixed number of failed attempts can allow attackers to intentionally lock other users' accounts. Consider progressive delays, throttling, risk-based challenges, and secure recovery workflows.

Do not require CAPTCHAs for every user upfront if there are no risk signals; progressive challenges can be triggered based on abuse signals and accessibility considerations.

### 7.3. Generic error messages

Messages such as "Email does not exist" and "Incorrect password" can help attackers enumerate accounts. Use a generic message, for example:

```text
Invalid login credentials. Please check and try again.
```

Generic messages need to be applied consistently for nonexistent accounts, wrong passwords, or account states that should not be disclosed. For locked accounts or accounts needing further verification, use a separate support workflow that does not expose status to unauthenticated parties.

### 7.4. MFA and step-up authentication

MFA adds verification factors beyond passwords, such as authenticator apps, security keys, or passkeys. For high-risk actions, step-up authentication can be required.

- Do not treat SMS OTP as the strongest phishing-resistant option.
- Prefer phishing-resistant authentication such as WebAuthn/passkeys when appropriate.
- Do not log OTPs or recovery codes.
- Limit attempt counts and OTP lifetimes.
- Recovery flows must be protected at a level equal to or stronger than the login flow.

## 8. Creating a secure session after login

When credentials are valid, the server needs to create a new session or complete the designed session-issuance workflow. Do not allow an attacker-chosen session ID to remain valid after login.

### 8.1. Prevent session fixation with rotation

Session fixation occurs when an attacker causes a victim to use a session ID known or controlled by the attacker, and waits for the victim to log in so that session becomes authenticated.

When authentication succeeds:

1. Destroy or invalidate the pre-auth session ID.
2. Generate a new session ID using a cryptographic random source.
3. Bind the new session to the verified principal.
4. Update the session cookie with the new ID.
5. Never accept the old ID again as an authenticated session.

If using a session framework, enable session ID regeneration/rotation after login and after significant privilege changes per the framework's guidance.

### 8.2. Session cookies

Example header:

```http
Set-Cookie: __Host-session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Meaning:

- `Secure`: browser only sends the cookie over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`.
- `SameSite=Lax`: reduces the cookie being sent on certain cross-site requests.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain`, helping restrict the cookie to the host.

The session ID should have high entropy and not contain user IDs, emails, or guessable data. The server maintains the session → principal mapping and can revoke sessions upon logout, password change, account lock, or risk detection.

### 8.3. Expiry and rotation

Set both an idle timeout and an absolute lifetime based on the application's sensitivity. Extend the idle timeout only on valid activity; do not keep sessions alive indefinitely just because a tab remains open.

Consider rotating sessions after:

- Successful login.
- Privilege elevation or MFA completion.
- Changes to critical security information.
- Detection of risk changes requiring re-authentication.

Do not bind sessions too rigidly to IP or User-Agent if doing so falsely locks out mobile users; those signals can change and are not proof of identity.

### 8.4. Logout must invalidate the server session

Logout needs to be a state-changing action, typically sent via POST and CSRF-protected. The server destroys the session in the session store, then clears the cookie with matching Path/Domain attributes.

Deleting the cookie in the browser without revoking the session on the server can leave the old session usable if the credential was previously copied.

## 9. Post-login redirects

Applications often want to return users to the page they were visiting before being sent to login. Redirect parameters must not become open redirects.

### 9.1. Open redirect risk

Do not redirect to an arbitrary URL supplied by a query parameter, such as `?returnUrl=https://attacker.invalid`. Attackers can craft links that appear to belong to a legitimate domain but redirect users to a phishing site after login.

### 9.2. Accept only controlled destinations

Safer approaches:

- Accept only relative paths starting with a single `/` and reject `//`, backslashes, or schemes.
- Parse the URL using a standard library and compare its origin with the application origin.
- Or use a server-side identifier mapped to a predefined route.
- Reject URLs containing userinfo or another host.
- Use a fixed fallback if the value is invalid.

For example, checking relative paths on the server needs to handle canonicalization and encoding per the framework; do not rely on simple regexes. If the application needs to redirect to an identity provider, use a registered callback URI allowlist and verify `state`/PKCE per the protocol.

### 9.3. Do not trust return URLs after client-side validation

Hidden fields or JavaScript can be modified. The server must re-verify the redirect target right before sending the redirect response.

## 10. Error handling and login states

Error messages need to help users recover from mistakes without leaking information to attackers.

### 10.1. Generic credential messages

Use a single generic message for nonexistent usernames and wrong passwords. Do not confirm whether an account exists, is active, is locked, or has MFA enrolled to an unauthenticated person.

Example:

```text
Unable to sign in with the provided details. Please check and try again.
```

You do not need to hide every error. Client-side input format errors, CSRF errors, or general recovery instructions can be displayed. However, do not expose sensitive account status before authentication.

### 10.2. Response timing and account enumeration

If nonexistent accounts respond immediately while existing accounts always run password hash verification, an attacker can measure response times to infer an account list.

Use consistent messages, rate limiting, and consider dummy password hash verification for nonexistent identifiers. Do not add excessively large fixed delays that increase DoS risk; evaluate timing with actual measurements.

### 10.3. Keep the form reusable

After an error, preserve the username if appropriate, but do not put the password back into the HTML response or save it in storage. Browsers/password managers can assist with refilling according to user settings.

Do not re-render passwords from the request body. Do not reflect untrusted input into HTML without escaping.

### 10.4. MFA states and challenges

If MFA is required, return a clear next-step state. Do not issue a full-privilege session before MFA is completed. A short-lived pre-auth transaction can be created that only permits verifying the next factor.

Limit challenge lifetime, attempt count, resends, and replays. Once MFA succeeds, rotate to an authenticated session per design.

## 11. Accessibility and user experience

The login form is often the first point where users interact with an application. Good accessibility helps everyone complete the action and reduces input errors.

### 11.1. Labels and error messages

- Every input has a `<label>` linked with `for` and `id`.
- Use `aria-describedby` to associate instructions or errors.
- Set `aria-invalid="true"` when a field is invalid.
- Provide a clear error summary or general notification.
- Use `role="alert"` for errors that need to be announced immediately by screen readers.
- Do not rely on color alone to indicate errors.

Example:

```html
<label for="login-email">Email</label>
<input
  id="login-email"
  name="username"
  type="email"
  autocomplete="username"
  aria-describedby="email-help email-error"
  aria-invalid="true"
  required
>
<p id="email-help">Enter your registered email.</p>
<p id="email-error" role="alert">Please check the email format.</p>
```

Only set `aria-invalid="true"` when the field actually has an error. When the user corrects it, update the state and message accordingly.

### 11.2. Keyboard and focus

The form must work via keyboard:

- Tab moves through fields and buttons in a logical order.
- Enter can submit the form.
- Focus indicators are visible.
- No unintended focus traps.
- After a submission error, move focus to the error summary or the first field with an error per design.

Do not use `outline: none` without providing a clear replacement focus indicator.

### 11.3. Show/hide password button

A show/hide password button can be provided so users can verify what they typed. The button must have `type="button"` so it does not submit the form, have an accessible name, and update its `aria-pressed` state.

Do not send the password to another endpoint when the user toggles visibility. The action only changes the input's `type` attribute on the client.

### 11.4. Do not create UX that forces users to lower security

Do not block paste, do not force short passwords, do not require pointless periodic password changes, and do not hide MFA/recovery notifications. Clearly explain when a session expires or re-authentication is needed, while avoiding directing users to fake forms via untrusted links.

## 12. Security headers for login pages

Login pages handle credentials and are common targets for phishing, clickjacking, and XSS. Configuring security headers helps restrict how the browser loads, embeds, and caches the page.

### 12.1. CSP restricting form targets and scripts

Example starter policy for a same-origin login page:

```http
Content-Security-Policy: default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; upgrade-insecure-requests
```

Key directives:

- `form-action 'self'` restricts where forms can submit.
- `frame-ancestors 'none'` prevents the login page from being embedded in frames if the product does not need embedding.
- `script-src 'self'` restricts script sources; use nonces/hashes if valid inline scripts are needed.
- `base-uri 'self'` prevents injected `<base>` tags from altering relative URLs.
- `object-src 'none'` disables unnecessary object/embed elements.

This is a sample policy. Adjust it to actual assets and architecture; do not add `unsafe-inline` or wildcards just to make errors disappear. Report-Only mode can be deployed first to observe violations before switching to enforcement.

### 12.2. Other helpful headers

Examples of headers commonly considered:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Cache-Control: no-store
X-Frame-Options: DENY
```

- HSTS instructs the browser to use HTTPS for the host during the policy duration; only enable `includeSubDomains` when every subdomain is HTTPS-ready.
- `X-Content-Type-Options: nosniff` reduces MIME-type sniffing by the browser.
- `Referrer-Policy: no-referrer` reduces login page URLs being sent in Referer.
- `Cache-Control: no-store` instructs normal HTTP caches not to store login responses.
- `X-Frame-Options: DENY` is a legacy compatibility layer; `frame-ancestors` in CSP is the modern choice.

Do not blindly copy every header to every route without evaluating impact. HSTS needs a planned rollout; an overly broad policy can render HTTP subdomains inaccessible.

### 12.3. Do not let login responses be cached

Set a no-store policy for the login page, authentication responses, and pages containing personal data. Cache Storage actively managed by the application is a separate mechanism; do not write sensitive responses into the Cache API simply because the header already includes `no-store`.

### 12.4. CORS is not a protection solution for login forms

If the login form is same-origin, enabling CORS for the login endpoint is generally unnecessary. Do not use `Access-Control-Allow-Origin: *` combined with credentials. CORS does not stop another page from submitting a cross-origin HTML form; CSRF tokens, Origin validation, and cookie policies are the required layers.

## 13. JavaScript enhancement without breaking native forms

HTML forms should work when JavaScript is not running. JavaScript can add loading states, error messages, and fetch submissions, but must not turn the client into the authentication decision maker.

### 13.1. Show/hide password button

HTML:

```html
<label for="password">Password</label>
<div>
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >
  <button
    id="toggle-password"
    type="button"
    aria-pressed="false"
    aria-label="Show password"
  >
    Show
  </button>
</div>
```

JavaScript:

```js
const passwordInput = document.querySelector('#password');
const toggleButton = document.querySelector('#toggle-password');

toggleButton?.addEventListener('click', () => {
  const willShow = passwordInput.type === 'password';

  passwordInput.type = willShow ? 'text' : 'password';
  toggleButton.setAttribute('aria-pressed', String(willShow));
  toggleButton.setAttribute(
    'aria-label',
    willShow ? 'Hide password' : 'Show password'
  );
  toggleButton.textContent = willShow ? 'Hide' : 'Show';
});
```

The button must be `type="button"` so clicking it does not submit the form. Do not log the input value and do not send the password elsewhere.

### 13.2. Fetch submission is optional

If the application needs SPA-style login, use an endpoint with a clear contract, send POST over HTTPS, and keep CSRF protection. General example:

```js
const form = document.querySelector('#login-form');
const status = document.querySelector('#login-status');

form?.addEventListener('submit', async (event) => {
  event.preventDefault();

  if (!form.reportValidity()) return;

  const submitButton = form.querySelector('[type="submit"]');
  submitButton.disabled = true;
  status.textContent = 'Authenticating…';

  try {
    const response = await fetch(form.action, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
      },
      body: new FormData(form),
    });

    const result = await response.json();

    if (!response.ok) {
      status.textContent =
        result.message || 'Unable to log in. Please try again.';
      return;
    }

    // The server has created a session cookie via Set-Cookie.
    // The redirect target must be verified by the server and returned safely.
    window.location.assign(result.redirect || '/account');
  } catch {
    status.textContent = 'Unable to connect. Please try again later.';
  } finally {
    submitButton.disabled = false;
  }
});
```

The example assumes the server returns JSON for both success and error, while setting the session cookie via `Set-Cookie`. `HttpOnly` cookies cannot be read by JavaScript and do not need to be read.

If using fetch:

- Keep the CSRF token in the form/header per the mechanism required by the server.
- Do not log FormData, passwords, or responses containing credentials.
- Redirect only to URLs verified by the server.
- Do not display verbatim internal error messages from the server.
- Keep a native form fallback if JavaScript fails to load.

There is no need to switch to fetch just to be "more secure". A native POST form is a good choice for many applications.

### 13.3. Do not store passwords in state or telemetry

If a UI framework uses state to control inputs, keep the value in memory only as long as necessary. Do not put passwords into global stores, Redux devtools, persisted state, analytics, error boundaries, or debug logs. Do not serialize the entire form object into telemetry.

## 14. Forgot password and recovery

The "Forgot password?" link often sits next to the login form, yet it is a separate security workflow. Recovery can allow changing credentials, so it must be strictly protected.

### 14.1. Recovery messages that do not leak accounts

After the user enters an email, use a generic message, such as "If a matching account exists, we will send instructions." Avoid confirming whether the email exists.

### 14.2. Recovery tokens

Password reset tokens need to:

- Be generated by a cryptographic random source.
- Have a short lifetime and be single-use.
- Be bound to the exact account and reset purpose.
- Be stored hashed if the architecture supports it.
- Be invalidated after use or when a new token is requested per policy.
- Not appear in logs, analytics, or referrers.

The password reset page requires HTTPS, CSRF protection appropriate for the flow, an appropriate CSP, and non-cached responses. Do not automatically log the user in simply because password reset succeeded if policy requires re-verification.

### 14.3. After changing a password

Consider revoking existing sessions, notifying the account owner, and requiring re-authentication on other devices. Do not send the new password in emails or logs.

## 15. Testing the login form in the browser

Testing is not just entering the right password. It requires verifying HTML semantics, actual requests, cookies, errors, and browser edge cases.

### 15.1. Checking Network

In DevTools → Network:

1. Submit the form using test credentials.
2. Verify the request is a POST over HTTPS.
3. Check that the password is not in the URL, path, or query string.
4. Check that the CSRF token is sent per the designed mechanism.
5. Verify a successful response sets the session cookie with proper flags.
6. Check that the redirect target and response do not contain credentials.
7. Ensure shared DevTools/logs do not record real passwords.

Do not capture or share HAR files containing real credentials, cookies, or tokens.

### 15.2. Checking cookies and sessions

In DevTools → Application/Storage → Cookies:

- `Secure` is enabled.
- `HttpOnly` is enabled for the session cookie.
- `SameSite` matches the flow.
- The `__Host-` prefix is configured properly if used.
- The cookie has an appropriate expiry.
- The session ID changes after login.
- Logout revokes the session on the server and clears the cookie.

You do not need to view or copy the session cookie value to verify flags.

### 15.3. Checking autofill/password managers

Test:

- Saved accounts and new accounts.
- Autofilling username/password.
- Pasting long passwords and passwords with Unicode characters.
- Forms with errors and resubmitting.
- Different browsers or clean profiles.
- MFA inputs with `autocomplete="one-time-code"` if present.

Do not automatically clear the password field after every error if doing so prevents password managers from assisting users; choose behavior fitting risk and UX.

### 15.4. Checking keyboard and screen reader

Navigate the entire form with Tab/Shift+Tab, submit with Enter, verify labels, focus, error messages, and `aria-invalid` states. Test zoom and small screens so submit buttons or error messages are not obscured.

## 16. Server-side login endpoint processing workflow

A login endpoint should process requests in a clear order. The steps below represent general logic; use maintained authentication/session/CSRF frameworks instead of writing cryptography or session stores yourself.

### 16.1. POST /login processing pipeline

1. Accept only the defined method and content type.
2. Limit body size and reject malformed requests.
3. Verify Origin/Referer per browser endpoint policy.
4. Verify the CSRF token bound to the pre-auth context.
5. Apply rate limiting and risk checks before performing expensive password verification.
6. Normalize the username according to the system's identifier rules.
7. Look up the credential record; if nonexistent, run an appropriate timing branch.
8. Verify the password using a password hashing library.
9. If MFA is required, create a short-lived pre-auth transaction and allow only the MFA step.
10. If all factors succeed, rotate the session ID, create an authenticated session, and set secure cookies.
11. Verify the redirect target on the server.
12. Return a response containing no passwords, hashes, or internal tokens.

Do not process authentication based on client-sent flags such as `isAuthenticated`, `verified`, or `role`.

### 16.2. Logic pseudocode

```text
POST /login
  require HTTPS
  require supported content type and body size
  verify Origin/Referer policy
  verify CSRF token for pre-auth context
  apply rate limit and risk checks

  identifier = normalizeUsername(request.username)
  account = findAccount(identifier)

  if account exists:
      valid = verifyPassword(request.password, account.passwordHash)
  else:
      performDummyPasswordVerification(request.password)
      valid = false

  if not valid:
      return generic login failure

  if account requires MFA:
      create short-lived pre-auth transaction
      return MFA challenge

  revoke or invalidate pre-auth session
  create fresh authenticated session
  set Secure, HttpOnly, SameSite session cookie
  validate redirect target on server
  return success
```

Pseudocode does not replace framework implementations. Password verification, CSRF, rate limiting, session rotation, and cookie serialization functions must use appropriate, tested libraries.

### 16.3. Separating internal errors and audits

The server can internally categorize errors such as CSRF invalid, rate limited, password mismatch, account challenge required, or session store unavailable. However, responses to unauthenticated users should avoid revealing account enumeration and internal details.

Record audit events by category and correlation ID. Do not log passwords, tokens, CSRF values, or raw bodies.

## 17. Lab A — Checking native forms and credential exposure

Use a demo/staging application with test accounts.

1. Open the login page and check whether the form has `method="post"` and an HTTPS action.
2. Submit test credentials.
3. Open Network and verify the password is in the request body, not in the URL.
4. Check that query strings, redirect URLs, and browser history do not contain credentials.
5. Check that reverse proxies, application logs, and APM do not store the body or password.
6. Verify username/password fields have appropriate labels and autocomplete tokens.
7. Try pasting a long password and verify the form does not block paste.

Expected result: credentials are only sent to the authentication endpoint over HTTPS and are not recorded in URLs or telemetry.

## 18. Lab B — Checking CSRF and login CSRF

Perform with two test origins you control and dummy accounts.

1. Create a login page with a pre-auth session and CSRF token.
2. Open a test page on a different origin containing a simulated POST form targeting the login endpoint.
3. Send a request without a CSRF token and verify the server rejects it.
4. Try an invalid token or a token from a different pre-auth session.
5. Try a request with an Origin not in the allowlist.
6. Verify the login endpoint does not log the browser into an attacker-controlled account.
7. Retry from the legitimate form and verify login succeeds.

Do not test on real accounts or websites outside your control. The expected result is that only valid requests with the right token/context are processed.

## 19. Lab C — Checking session fixation and cookie flags

1. Open the login page and verify that a pre-auth context is created (without needing to copy the cookie value).
2. Log in with a test account.
3. Compare the session cookie before and after login in DevTools; the ID must be rotated.
4. Verify the cookie has appropriate `Secure`, `HttpOnly`, `SameSite`, and Path.
5. Log out and verify the server revokes the session.
6. Try reusing the old session in the test environment; the server must reject it.
7. Change the password or revoke sessions from the server and verify revoked sessions are no longer usable.

Do not share cookie values or HAR files containing session IDs.

## 20. Lab D — Checking errors, rate limits, and password managers

1. Try a nonexistent username and a wrong password; compare the messages visible to the user.
2. Check overall response timing to detect noticeable differences that could aid enumeration.
3. Send multiple failed logins in staging and verify rate limiting activates.
4. Verify rate limiting does not hard-lock accounts in a way easily abused by attackers.
5. Test password manager autofill, paste, and OTP autofill if MFA is present.
6. Use a keyboard and screen reader to verify labels, error summary, and focus.
7. Check that logs do not contain passwords, OTPs, CSRF tokens, or recovery tokens.

Do not run brute-force or credential-stuffing tests on production. Use dummy accounts, limit requests, and monitor the staging system.

## 21. Login form review checklist

| Item | Question to answer |
|---|---|
| Transport | Do the login page and endpoint use HTTPS? |
| Method | Are credentials sent via POST instead of in the URL? |
| HTML | Do inputs have clear labels, types, names, and button semantics? |
| Autocomplete | Do username, current password, and OTP have appropriate tokens? |
| Password manager | Do paste and autofill work? |
| Client validation | Is it used to assist UX without being treated as security? |
| Server validation | Are body size, type, identifier, and credentials verified? |
| CSRF | Does the login POST have a token and appropriate Origin/Referer validation? |
| Login CSRF | Is the pre-auth state bound to a token and rotated after login? |
| Password storage | Does the server use Argon2id/scrypt/bcrypt with proper salt and cost? |
| Enumeration | Have generic errors and timing been evaluated? |
| Rate limit | Are limits applied by account, IP, endpoint, and risk? |
| MFA | Do challenges have expiry, replay protection, and attempt limits? |
| Session | Is the session ID rotated after login and privilege elevation? |
| Cookie | Are Secure, HttpOnly, SameSite, Path, and prefix configured properly? |
| Logout | Is the session revoked on the server? |
| Redirect | Is the return URL allowlisted/validated on the server? |
| CSP | Are form-action, script-src, base-uri, and frame-ancestors configured? |
| Cache | Do login/auth responses have appropriate Cache-Control such as no-store? |
| Logging | Are passwords, tokens, OTPs, and sensitive bodies redacted? |
| Accessibility | Do labels, errors, keyboard, focus, and screen readers work? |
| Recovery | Are reset tokens short-lived, one-time, and non-enumerating? |
| Testing | Have CSRF, login CSRF, fixation, rate limits, and password managers been tested? |

## 22. Self-check questions

**1.** Does a login form authenticate the user on its own?  
**Answer:** No. The form only collects and submits credentials; the server verifies identity and creates the session.

**2.** Why should a login form use POST over HTTPS?  
**Answer:** POST avoids putting passwords in the URL; HTTPS protects data in transit. POST alone does not encrypt the body.

**3.** When is `autocomplete="current-password"` used?  
**Answer:** Used for the existing password in a login form.

**4.** Why should pasting not be blocked in password fields?  
**Answer:** Doing so hinders password managers and can push users to choose weaker passwords.

**5.** Can client-side validation replace server-side validation?  
**Answer:** No. Attackers can bypass or alter all client-side checks.

**6.** What is login CSRF?  
**Answer:** An attacker forces the victim's browser to log into an attacker-controlled account by submitting a cross-site login form.

**7.** Why does a login endpoint need CSRF protection even when the user is not logged in yet?  
**Answer:** A login request creates session state in the browser and can be abused to bind the browser to an attacker's account.

**8.** Why rotate the session ID after login?  
**Answer:** So a pre-auth session ID or an ID known to an attacker does not become the authenticated session, preventing session fixation.

**9.** What does an HttpOnly cookie protect?  
**Answer:** Prevents JavaScript from directly reading the cookie via `document.cookie`; it does not stop XSS from sending requests with cookies automatically attached.

**10.** Why should login failure messages be generic?  
**Answer:** Reduces an attacker's ability to enumerate existing accounts, account status, or MFA enrollment.

**11.** Does `Cache-Control: no-store` automatically clear Cache Storage?  
**Answer:** No. The application must manage data written by the Cache API separately.

**12.** Where must post-login redirects be checked?  
**Answer:** On the server immediately before redirecting; do not trust hidden fields or client-validated values.

## Takeaways

**The login form is the credential collection point; the server is where identity is verified and sessions are issued.** Use semantic HTML, POST over HTTPS, accurate autocomplete, and support password managers. Client validation helps UX; the server must still validate requests, CSRF tokens, Origin, credentials, rate limits, and MFA.

Upon successful login, rotate the session ID, set appropriate `Secure`, `HttpOnly`, `SameSite` cookies, and validate the redirect target on the server. Use generic errors to reduce account enumeration, do not store passwords in browser storage or telemetry, do not cache sensitive responses, and revoke sessions on logout. Protect the page with CSP/security headers, keep the form accessible, and test login CSRF, session fixation, autofill, rate limiting, and recovery flows.
