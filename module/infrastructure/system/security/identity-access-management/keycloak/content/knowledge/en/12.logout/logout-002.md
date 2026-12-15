# RP-Initiated Logout and Post-Logout Redirect Conditions

In a system using Keycloak as its centralized identity management platform, the **Sign Out** button must solve two distinct tasks: terminating access within the application and requesting termination of the corresponding centralized login session. Only after that can the browser return to an authorized page of the application.

**RP-Initiated Logout** is the OpenID Connect mechanism that allows an application to proactively request the identity provider to log the user out. This lesson focuses on how to construct this request with Keycloak, the conditions for allowing a post-logout redirect, and how to handle sessions on the application side. The examples use standard HTTP and JavaScript, applicable across many deployment platforms.

## 1. Objectives and Participating Components

After this lesson, learners will be able to:

- Distinguish between local logout, SSO session logout, and post-logout redirect.
- Construct a logout request with `id_token_hint`, `client_id`, `post_logout_redirect_uri`, and `state`.
- Properly configure the allowlist of return addresses in Keycloak.
- Design the post-logout landing page and handle errors without creating a login loop.
- Test logout in multi-application, multi-realm, or multi-tenant systems.

Three main roles:

| Component | Role in the Example |
| --- | --- |
| Relying Party, abbreviated RP | The `learning-web` application, where the user clicks Sign Out |
| OpenID Provider, abbreviated OP | Keycloak at `https://sso.example.test`, realm `training` |
| User Agent | The browser holding session cookies for both the application and Keycloak |

In Keycloak, an RP is typically represented by an **OIDC client** in a realm. A browser may be participating in the same SSO session across multiple clients, such as the learning application, forum, and course administration page.

RP-Initiated Logout belongs to the OIDC protocol. A SAML application uses SAML Single Logout with its corresponding messages and endpoints; do not transfer the OIDC parameters in this lesson into a SAML request.

## 2. Three Outcomes to Verify Separately

### 2.1. The Application Session Has Ended

The application stops accepting the current session cookie, clears credentials held on the browser side, and stops automatic token refresh tasks. For applications with a backend, merely deleting the cookie in the browser is insufficient if the server-side session record remains valid.

If only this step is performed while the SSO session still exists, the next visit to a protected page may send the browser to Keycloak and return in an authenticated state without re-entering a password.

### 2.2. The Corresponding SSO Session at Keycloak Has Ended

Keycloak processes the logout request for the session targeted by the request. This is not a promise that every session of the same account across all devices is deleted. A "sign out of all devices" feature requires separate design and administrative permissions.

Other applications may hold their own sessions. Whether they update their state depends on logout notification integration, session-checking mechanisms, and how they validate tokens. In test design, you must directly observe the state of each critical application.

### 2.3. The Browser Is Returned to the Correct Page

`post_logout_redirect_uri` specifies where the application wants the browser to return after logout. It does not replace clearing the local session and is not an address for Keycloak to call as a webhook.

Example landing page:

```text
https://learn.example.test/auth/logged-out
```

This page should be accessible when the user is not logged in. If it forces authentication immediately on page load, the logout operation may end up triggering a new login flow.

## 3. Obtaining the Logout Endpoint from Discovery

Discovery endpoint of the example realm:

```http
GET /realms/training/.well-known/openid-configuration HTTP/1.1
Host: sso.example.test
```

The application reads the `end_session_endpoint` field. An illustrative excerpt of the response:

```json
{
  "issuer": "https://sso.example.test/realms/training",
  "end_session_endpoint": "https://sso.example.test/realms/training/protocol/openid-connect/logout"
}
```

Use the issuer configured as trusted for the application, then fetch metadata from that issuer. Do not accept an arbitrary issuer or logout endpoint from a user-supplied query string. With Keycloak behind a reverse proxy, the public address, scheme, and path may differ from the internal address of the server process. Discovery helps avoid hardcoding a guessed path. [Keycloak OIDC Endpoints Documentation](https://www.keycloak.org/securing-apps/oidc-layers).

A browser-based logout request must navigate the browser to this endpoint. A silent background `fetch()` call is not equivalent to a full-page navigation: it does not provide the same confirmation experience, cookie handling, and final redirect for the user.

## 4. Parameter Meanings and How They Work Together

| Parameter | Usage in Design |
| --- | --- |
| `id_token_hint` | The ID Token Keycloak issued to this exact client and session being logged out; helps identify context |
| `client_id` | Client identifier; useful when no ID Token remains to be sent |
| `post_logout_redirect_uri` | Return address after logout; must be in the registered list of the identified client |
| `state` | Random value to bind the request with its corresponding return trip |
| `ui_locales` | UI language hint if needed; does not affect redirect permission |

Do not use an access token or refresh token in place of `id_token_hint`. An arbitrary decodable JWT does not mean it is an appropriate ID Token.

If both `client_id` and `id_token_hint` are sent, both values must refer to the same client. `client_id` is a public identifier, not proof of client ownership or proof that the user consented to logout. An invalid ID Token does not become valid merely by adding a matching `client_id`.

The specification recommends using `id_token_hint`; when missing or mismatched with the current session, the OP must perform an appropriate confirmation step. `state` is returned in the redirect so the RP can correlate the transaction. [OpenID Connect RP-Initiated Logout 1.0 Specification](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

### 4.1. Do Not Delete the ID Token Before Preparing the Request

A common implementation mistake is deleting all login state first and then looking for the ID Token to build the logout URL. At that point, the application has lost the data needed to send the hint.

A sensible design sequence:

1. Retrieve the ID Token from the login context currently managed by the application.
2. Create the logout request and transaction data needed upon return.
3. Invalidate the local session, stop token refresh, and remove tokens from application memory.
4. Navigate the browser to Keycloak.

Do not keep an authenticated session alive just to wait for the callback. If the user closes the tab at step 4, the local session still needs to be in a logged-out state.

### 4.2. Do Not Treat `exp` as the Entire Logout Decision

Do not adopt a policy of "if the ID Token is expired, always omit the hint" as a protocol rule. Logout evaluates session context separately; whether a hint is accepted also depends on the issuer, client, session, and OP implementation. Conversely, the application must not assume every old ID Token will be accepted. When testing, include cases for an expired hint, an expired session, and a hint belonging to a different session.

## 5. Conditions for Post-Logout Redirect

In Keycloak, when sending `post_logout_redirect_uri`, at least `client_id` or `id_token_hint` must be sent to identify the client. The return address must match the **Valid Post Logout Redirect URIs** of that client. If a **Logout confirmation** option is available and enabled, Keycloak may display a logged-out page with a continue button instead of automatically redirecting. [Keycloak Server Administration Guide on OIDC Logout](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc-logout).

One way to review a request is to step through each of the following questions:

| Question | Example to Verify |
| --- | --- |
| Did it reach the right realm? | Token was issued by realm `training`; request also goes to this realm |
| Is the client identified? | `learning-web` exists in the target realm |
| Is the hint consistent? | ID Token belongs to `learning-web`, not `forum-web` |
| Was a return address requested? | The `post_logout_redirect_uri` parameter is present with the exact name |
| Is that address allowed? | Matches the specific address registered for logout |
| Is there a confirmation step? | The user still needs to confirm logout or click continue |
| Does the destination page forward further? | The RP must also control redirects after returning |

Do not treat this table as a list of Keycloak internal error codes. It is an investigative sequence to help locate where a specific flow went wrong.

### 5.1. Distinguishing Three Easily Confused Settings

| Setting | Purpose |
| --- | --- |
| Valid Redirect URIs | Controls callback addresses for the login flow |
| Valid Post Logout Redirect URIs | Controls return addresses requested after logout |
| Web Origins | Serves origin/CORS-related access constraints for the client; does not replace the logout allowlist |

The design should explicitly declare the required logout address, even if a specific version or configuration supports reusing another redirect list. Do not change Web Origins to `*` to fix a rejected return address error.

### 5.2. Registering Specific Addresses

For client `learning-web` in realm `training`, configure the following address in the logout field:

```text
https://learn.example.test/auth/logged-out
```

Then the request uses that exact same value. Using an absolute URL, HTTPS, and a stable endpoint is the easiest choice to control.

In this lesson, examples assume the allowlist contains only exact URLs without wildcards:

| Sent Address | Design Assessment |
| --- | --- |
| `https://learn.example.test/auth/logged-out` | Exact chosen address |
| `https://learn.example.test/auth/logged-out/` | Has an extra trailing `/`; do not assume it is the same value |
| `http://learn.example.test/auth/logged-out` | Different scheme and downgrades transport protection |
| `https://learn.example.test:8443/auth/logged-out` | Different port |
| `https://learn.example.test/auth/logged-out?next=/courses` | Has an added query; avoid relying on the server ignoring or normalizing queries |
| `https://other.example.test/auth/logged-out` | Different host |

The OIDC standard requires the return address to match the registered value. Keycloak has matching options depending on configuration and version; to avoid depending on those exceptions, the application should emit a single fixed registered URL. Do not broaden the allowlist just to mask a string-concatenation bug or a wrong scheme at the reverse proxy.

### 5.3. Two Moments Confirmation UI May Appear

Distinguish between:

- **Before terminating the session:** Keycloak asks the user to confirm their intent to log out, often related to a missing suitable hint.
- **After terminating the session:** a configuration may display a page stating logout occurred along with a link/button to continue.

Both cases can cause a user to say "I was not redirected back to the application", but the session states differ. Inspect the page content and session state rather than relying solely on whether an immediate HTTP redirect occurred. Locations, option names, and UI details must be verified against the actual Keycloak version running.

## 6. Complete HTTP Flow

Illustrative request example; the ID Token value has been replaced with a placeholder:

```http
GET /realms/training/protocol/openid-connect/logout?client_id=learning-web&id_token_hint=URL_ENCODED_ID_TOKEN&post_logout_redirect_uri=https%3A%2F%2Flearn.example.test%2Fauth%2Flogged-out&state=RANDOM_VALUE HTTP/1.1
Host: sso.example.test
```

Do not copy placeholders directly into a real environment. `post_logout_redirect_uri` is a URL embedded inside another URL's query string, so it must be encoded exactly once.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Application
    participant KC as Keycloak
    U->>B: Click Sign Out
    B->>RP: Request local logout
    RP->>RP: Prepare hint and state transaction
    RP->>RP: Invalidate local session
    RP-->>B: Redirect to logout endpoint
    B->>KC: Send RP-Initiated Logout request
    opt Intent confirmation required
        KC-->>B: Display confirmation page
        U->>B: Confirm logout
        B->>KC: Continue logout
    end
    KC->>KC: Process session and configured logout notifications
    KC-->>B: Redirect or page with continue button
    B->>RP: GET /auth/logged-out?state=...
    RP->>RP: Validate and consume state
    RP-->>B: Public post-logout page
```

The diagram shows the normal completion case. If the user cancels confirmation, closes the tab, or loses network connectivity, the return trip may not happen. Therefore, the callback must not be the only place where the local session is invalidated.

## 7. JavaScript Example for Safely Building the URL

The example below uses configuration controlled by the application. `endSessionEndpoint` is obtained from the trusted issuer's discovery document; `idToken` is the ID Token currently in memory. The `clearLocalAuthentication()` function is a hook into the application's actual session-cleanup mechanism, not a Keycloak API.

```javascript
async function beginLogout({ endSessionEndpoint, clientId, idToken }) {
  const callbackUrl = 'https://learn.example.test/auth/logged-out';
  const transactionKey = 'learning.logout.transaction';

  const randomBytes = crypto.getRandomValues(new Uint8Array(32));
  const state = Array.from(randomBytes, byte =>
    byte.toString(16).padStart(2, '0')
  ).join('');

  const logoutUrl = new URL(endSessionEndpoint);
  logoutUrl.searchParams.set('client_id', clientId);
  logoutUrl.searchParams.set('post_logout_redirect_uri', callbackUrl);
  logoutUrl.searchParams.set('state', state);

  if (idToken) {
    logoutUrl.searchParams.set('id_token_hint', idToken);
  }

  // Store only transaction data; do not store the ID Token in sessionStorage.
  sessionStorage.setItem(transactionKey, JSON.stringify({
    state,
    expiresAt: Date.now() + 5 * 60 * 1000
  }));

  // Application function: stop refresh and clear authentication data.
  // This function must preserve the logout transaction entry just created.
  await clearLocalAuthentication();

  window.location.assign(logoutUrl.toString());
}
```

`URL` and `URLSearchParams` handle query encoding, helping avoid manual `&` concatenation errors. If clearing the local session fails, the application must notify the user or execute a designed error-handling path; do not display a message saying the entire logout completed when it has not.

`sessionStorage` in the example is used to correlate the transaction within the same tab. This is not a recommendation to store tokens there. For applications with a backend, the logout transaction can be stored on the server with a short-lived transaction cookie separate from the authenticated session cookie. The transaction cookie needs to be configured so it can be sent on the return navigation according to the deployment model.

If using `keycloak-js`, the library provides a logout navigation API:

```javascript
await keycloak.logout({
  redirectUri: 'https://learn.example.test/auth/logged-out'
});
```

The library option name is `redirectUri`; the protocol parameter used for the post-logout destination is `post_logout_redirect_uri`. Do not infer from this option name that you should send the legacy `redirect_uri` parameter to the logout endpoint. Avoid clearing the adapter's tokens yourself before calling its logout API. [Keycloak JavaScript Adapter API Documentation](https://www.keycloak.org/securing-apps/javascript-adapter).

## 8. Designing the Return Endpoint and Validating State

The `/auth/logged-out` page is a public endpoint. It can display "Application session ended" alongside a **Sign in again** button for the user to click intentionally.

The code below illustrates correlating the transaction within the same tab:

```javascript
function consumeLogoutTransaction() {
  const key = 'learning.logout.transaction';
  const raw = sessionStorage.getItem(key);
  const callback = new URL(window.location.href);
  const states = callback.searchParams.getAll('state');

  sessionStorage.removeItem(key);

  let expected = null;
  try {
    expected = raw ? JSON.parse(raw) : null;
  } catch {
    return false;
  }

  const matched = Boolean(
    expected &&
    typeof expected.state === 'string' &&
    Number.isFinite(expected.expiresAt) &&
    expected.expiresAt > Date.now() &&
    states.length === 1 &&
    states[0] === expected.state
  );

  // Clean the transaction parameter from the address bar after processing.
  callback.searchParams.delete('state');
  history.replaceState(null, '', callback.pathname + callback.search);

  return matched;
}
```

If `state` does not match or has expired, do not perform privileged post-logout actions and do not use returned parameters to choose an arbitrary URL. You can show a regular public page with a neutral message. A user opening this page directly should not be told that the system has proven centralized logout succeeded.

`state` binds a navigation round-trip to an RP-created transaction. It is not a certificate that every application has destroyed its session, that all access tokens have been invalidated, or that all federated IdPs have logged out. The return endpoint is also not the place to restore an old login session.

With a backend, the logout-initiating endpoint can be a CSRF-protected internal POST. After preparing the transaction and destroying the application session, the backend returns a redirect to Keycloak for the browser. Never pass `client_secret` via a browser URL, even when the client is confidential.

## 9. Protecting Return Addresses in Multi-Tenant Systems

Suppose there are two tenants:

```text
Tenant A: https://tenant-a.example.test/auth/logged-out
Tenant B: https://tenant-b.example.test/auth/logged-out
```

The application should obtain the tenant, realm, client, and callback from the trusted configuration context of the session being logged out. A configuration record can group them as a unit:

```json
{
  "tenant": "tenant-a",
  "issuer": "https://sso.example.test/realms/tenant-a",
  "clientId": "learning-web",
  "postLogoutRedirectUri": "https://tenant-a.example.test/auth/logged-out"
}
```

This is an example of application configuration, not Keycloak's client import format.

The design must guard against the following mistakes:

- Using an ID Token from realm A while sending logout to realm B.
- Picking the right `client_id` but using a callback belonging to a different application or tenant.
- Constructing the callback from `Host` or forwarded headers not controlled by a trusted proxy.
- Registering an overly broad wildcard that includes hosts no longer managed by the organization.
- Allowing the post-logout landing page to forward onward to `next=https://...` without validation.

If you need to remember where the user should go after logout, store an option code or validated internal path inside the RP's transaction. There is no need to expand registered callbacks to hundreds of arbitrary URLs. For example, the callback stays `/auth/logged-out`, while the RP only allows the continue button to go to `/` or `/catalog`.

## 10. Tokens, Other Applications, and Federated IdPs

Logout must be tested alongside the API authentication mechanism. An API verifying JWTs offline may continue accepting an unexpired access token if it does not check session state or another revocation mechanism. Redirecting the browser to a logged-out page does not automatically change how that API verifies tokens.

For systems requiring rapid access termination, the design team must explicitly define acceptable latency, token lifetime, and an appropriate state-checking mechanism. Do not conclude "logout is broken" merely from one API request using an old token without checking the API's verification policy.

Similarly, if Keycloak acts as a broker to another IdP, the ability to terminate the upstream session depends on the federation protocol and configuration. A new login without a password prompt may be caused by an existing upstream session, even when the previous Keycloak session ended. Observe the layers separately instead of widening the redirect allowlist to fix a session issue.

This lesson does not replace front-channel or back-channel logout configuration for other RPs. Those mechanisms address propagating notifications and terminating sessions at related applications; they have their own integration points and operating conditions.

## 11. Diagnosing Common Situations

| Symptom | Causes to Check | Remedy |
| --- | --- | --- |
| Keycloak rejects redirect | Missing both hint and client; wrong client or callback | Check actual query string and the allowlist of the right client |
| Address looks identical but still fails | Mismatched scheme, port, trailing `/`, path, or encoding | Compare the once-decoded URL against the configured value |
| Does not auto-return, but page says logged out | Post-logout notice page is enabled | Check confirmation settings and the continue button |
| User has to confirm | Missing suitable hint or session context requires confirmation | Preserve the right ID Token when preparing the request; do not bypass via custom params |
| Immediately sent to login page right after logout | Callback or layout automatically runs a mandatory login flow | Use a public page and log in only when the user acts |
| Logged out only in the current application | Only cleared RP session or never reached the right Keycloak endpoint | Trace full-page navigation and the SSO session |
| Other applications still show the user | Separate session not updated or cached UI data | Check logout notifications and test a protected request |
| Breaks after reverse proxy changes | Discovery or public URL has wrong scheme/host | Check hostname/proxy settings and public metadata values |
| Callback has mismatched state | Wrong tab, transaction cleared, or callback called directly | Do not treat as a completed valid transaction; keep application unauthenticated |

When investigating, record the realm, client, error type, timestamp, and internal transaction ID if any. Avoid logging raw logout URLs into access logs or analytics systems because the URL may contain an ID Token. ID Tokens may also contain personal information. Consider log filters, referrer policy, and using form POST per library/OP capabilities where appropriate for the deployment model.

Do not paste real tokens into public tickets or screenshots for illustration. Use redacted data while preserving the parameter structure needed for diagnosis.

## 12. Hands-On Exercise and Test Matrix

### 12.1. Setup

Use a test environment with realm `training`, client `learning-web`, application at `https://learn.example.test`, and public callback `/auth/logged-out`.

1. Register the exact logout callback URL on the client.
2. Log into the application via OIDC and store the ID Token using the application's secure mechanism.
3. Click Sign Out; observe the application clearing its session before navigating away.
4. Inspect the request to Keycloak using browser network tools.
5. Complete the confirmation step if any and inspect the return page.
6. Reopen a protected application resource with a fresh request.
7. Re-check the SSO session and a second application if available.

Do not use an old page still appearing when pressing Back as the sole proof. Content may come from history or cache. Test a new operation requiring authentication, and inspect how the application caches sensitive data.

### 12.2. Required Cases

| Case | Variant | What to Verify |
| --- | --- | --- |
| A | Valid hint, right client, registered callback | Flow completes; state matches; RP is no longer authenticated |
| B | Client and callback only | Client is identified; appropriate confirmation is handled before continuing |
| C | Callback present but missing hint and client | Does not redirect to an arbitrary URL |
| D | Hint belongs to a different client than `client_id` | Does not ignore the mismatch to redirect |
| E | Callback outside allowlist | Browser is not redirected to an out-of-scope host |
| F | Expired hint or expired session | Record exact version behavior; RP does not restore old session |
| G | User cancels confirmation or closes tab | Local session was handled as designed; no callback assumed |
| H | Callback has forged or replayed state | Transaction is not accepted multiple times |
| I | Post-logout notice page enabled | User can proceed to a validated URL |
| J | Two applications sharing SSO | Independently verify sessions and protected access at each application |
| K | User logged in via upstream IdP | Distinguish the Keycloak session from the upstream session |
| L | Tenant A tries to use Tenant B's callback | Do not mix realm, client, and return address configurations |

Test results should record the Keycloak version, relevant client configuration, browser path, and before/after session states. This information helps distinguish redirect misconfiguration, version-specific confirmation behavior, and session synchronization bugs across applications.

## 13. Key Principles to Remember

- Build the logout request from the exact realm, client, and session context currently in use.
- Prepare the hint and transaction before deleting local credentials.
- Use a fixed, registered `post_logout_redirect_uri`; never take arbitrary URLs from user input.
- Use `state` to correlate the return trip and consume the transaction once.
- Keep the post-logout page public to avoid automatically restarting login.
- Evaluate the RP session, SSO session, upstream session, and API token usability separately.

A reliable logout flow has a clear starting point in the application, strict return-destination configuration in Keycloak, and verifiable session-termination behavior across every participating component.