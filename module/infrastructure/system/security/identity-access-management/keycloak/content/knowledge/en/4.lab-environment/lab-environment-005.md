# Initializing a Minimal User and Client

To start testing sign-in via Keycloak, at least two objects are needed: a user who can authenticate and a client permitted to initiate the sign-in flow. The user describes the principal signing in; the client describes the application requesting Keycloak to issue identity assertions or tokens. Creating both does not yet mean a business API is authorized, but it provides the foundation to test the first flow.

This lab uses a dedicated lab realm, a regular user, and a public client using the OpenID Connect Authorization Code Flow with PKCE. This setup is well-suited for observing the flow of a browser-based application, independent of application-side language or framework.

## 1. Expected outcomes and lab values

Assume the environment already has Keycloak, a test realm, and an HTTPS origin for the application:

| Property | Example value |
| --- | --- |
| Keycloak Base URL | `https://id.auth-lab.test:8443` |
| Realm | `learning-lab` |
| Issuer | `https://id.auth-lab.test:8443/realms/learning-lab` |
| Username | `learner01` |
| Client ID | `lab-web` |
| Protocol | OpenID Connect |
| Client type | Public, holds no client secret |
| Application origin | `https://app.auth-lab.test:3443` |
| Redirect URI | `https://app.auth-lab.test:3443/callback` |

If the environment uses different names or ports, update them consistently in both Keycloak and the application. An HTML page must be served at the application origin, and the `/callback` route must be reachable by the browser. The callback route can temporarily serve a blank HTML page to observe the protocol, provided it does not redirect externally or log sensitive query parameters in full.

The browser must trust the HTTPS certificates of the origins. The application page used during the PKCE check needs to run in a secure context to access the browser's cryptographic APIs.

```mermaid
flowchart LR
    U[User learner01]
    C[Public client lab-web]
    K[Realm learning-lab]
    CB[Redirect URI /callback]
    U -->|Uses| C
    C -->|Sign-in request + PKCE| K
    U -->|Authenticates| K
    K -->|Authorization code via browser| CB
    CB -->|Exchange code with code_verifier| K
```

## 2. Step 1: Confirm the right realm is being managed

Sign in to the Admin Console using the admin profile, then select `learning-lab`. Re-check the realm selector before creating the user and before creating the client.

Do not create this lesson's application objects inside `master`. A platform administrator account can manage the lab realm by virtue of granted permissions, but application users do not need to become administrators in order to sign in.

If `learner01` or `lab-web` already exists, verify whether they belong to your active exercise. You can reuse a lab object whose configuration is known, or choose different names and update all examples accordingly. Do not overwrite the configuration of an application whose owner is unclear.

## 3. Step 2: Create a minimal user

In `learning-lab`'s user management section:

1. Create a new user with username `learner01`.
2. Enable the user so sign-in is allowed.
3. Fill in a display name or synthetic email if the lab needs to inspect those attributes.
4. Save the user and reopen details to verify the correct realm.

You can use a synthetic email like `learner01@example.test` if email delivery is not being tested yet. This address is not a real mailbox for receiving verification or password reset emails.

### 3.1. Set a credential

Open the user's credentials section and set an initial password dedicated to the lab. Never use a password from a real personal account.

If marked as temporary, the user will be required to complete a password change step on first sign-in. This is expected required-action behavior, not an Authorization Code Flow error.

| Choice | Expected behavior |
| --- | --- |
| Temporary password | First sign-in prompts for a password update |
| Non-temporary password in isolated lab | Can proceed immediately if no other required action exists |
| No credential set or user disabled | Cannot complete password-based authentication |
| Email verification required without working mail service | Flow may stop at a step that cannot be completed |

For initial practice, keep track of the required actions list and prepare conditions to complete them. Do not grant admin permissions, service accounts, or broad roles to the user just to bypass a credential error.

### 3.2. No custom roles needed yet

This lesson tests that a user can sign in and the client receives tokens. API access permissions should be designed later with audience, scopes, roles, and resource policies.

A user or realm may already have default roles provided by Keycloak configuration. That does not mean the user holds business permissions such as reading invoices or approving records. Do not add a role named `admin` as a default lab step.

## 4. Step 3: Create an OpenID Connect client

In the realm's client management section:

1. Select create client.
2. Select the OpenID Connect protocol.
3. Enter Client ID `lab-web`.
4. Set a display name if desired, such as `Lab Web Application`.
5. Proceed to configure client capabilities and addresses.

Client ID is the application identifier within the realm, not a secret. Name or description helps operators read the configuration, but does not replace Client ID in requests.

### 4.1. Configure required capabilities

Field names may vary across UI versions. Ensure the following properties:

| Capability | Value for `lab-web` | Purpose |
| --- | --- | --- |
| Client authentication | Off | Browser applications cannot keep a client secret confidential |
| Standard Flow | On | Enables Authorization Code Flow |
| Implicit Flow | Off | Avoids flows returning tokens directly in the authorization response |
| Direct Access Grants | Off | Avoids feeding user passwords directly into the application to exchange for tokens |
| Service accounts / Client Credentials | Not used for this client | User flows differ from service identities |
| PKCE | Require `S256` via client setting or supported policy | Binds code exchange to the party that initiated the request |

A public client still requires redirect URI control, PKCE, and OIDC checks. Lacking a client secret matches the capabilities of a browser environment; it is not a reason to skip protocol checks.

Never embed a client secret into JavaScript and switch the client to a confidential type. Any value sent to the browser can be observed by users or code running in the browser.

If an application design uses a backend that holds a secret, that is a different client configuration that must be selected and tested separately. Do not turn on every flow simultaneously just to make any example run.

## 5. Step 4: Declare exact redirect URI and origin

Configure addresses for the client:

```text
Valid Redirect URI:
https://app.auth-lab.test:3443/callback

Web Origin:
https://app.auth-lab.test:3443
```

You may set Root URL or Home URL if required by the UI or needed by the architecture, but they do not replace the allowed redirect URI list.

### 5.1. Redirect URI protects the authorization code delivery path

Keycloak redirects the authorization code back to the redirect URI after authentication completes. The allowlist must match addresses the application actually controls.

Do not use broad wildcards to bypass redirect errors. In particular, never allow domains or paths that do not belong to the application just so a test tool works.

The following values can be treated as distinct addresses and must be matched accurately:

```text
https://app.auth-lab.test:3443/callback
https://app.auth-lab.test:3443/callback/
http://app.auth-lab.test:3443/callback
https://localhost:3443/callback
```

The client must send the same matching `redirect_uri` when exchanging the authorization code for tokens.

### 5.2. Web Origin serves browser access rules

An origin consists of scheme, hostname, and port. In the example, it does not contain `/callback`.

Web Origins govern how Keycloak handles supported cross-origin requests, such as token requests from a browser application. It does not replace redirect URIs and does not automatically permit business APIs at another origin.

A separate API still requires its own CORS and authentication configuration if the architecture calls it directly from the browser. Nor is CORS a user authorization mechanism.

### 5.3. Save and re-read the configuration

After saving, reopen `lab-web` and verify:

- The client is enabled.
- Client authentication is off for the browser example.
- Standard Flow is on.
- PKCE requires `S256`.
- Redirect URI and Web Origin are not confused with Keycloak's port.
- No wildcards or unused flows were enabled as a workaround for an error.

## 6. Step 5: Verify metadata before signing in

Open the discovery URL:

```text
https://id.auth-lab.test:8443/realms/learning-lab/.well-known/openid-configuration
```

Confirm the issuer and endpoints belong to the right realm. For example:

```text
issuer:
https://id.auth-lab.test:8443/realms/learning-lab

authorization_endpoint:
https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth

token_endpoint:
https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token
```

If you see `/realms/master`, fix the URL or lab configuration variable before continuing. Do not change API policy to accept any issuer just to hide selecting the wrong realm.

## 7. Step 6: Observe an Authorization Code Flow with PKCE

You can use the application's OIDC library or an HTTP client supporting Authorization Code and PKCE. When using a tool, its redirect URI must match a registered URI; a tool's custom callback does not automatically match the application's `/callback`.

The JavaScript snippets below are a manual way to observe the protocol on a lab origin under your control. They construct the request, check `state`, and exchange the code to confirm Keycloak issues tokens. They do not constitute a full ID token validator and are not production-ready login code.

### 7.1. Create a transaction and redirect to Keycloak

Open a page at `https://app.auth-lab.test:3443` using the user profile. In the JavaScript environment of the lab page itself, run:

```javascript
const b64url = (bytes) =>
  btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");

const randomValue = () =>
  b64url(crypto.getRandomValues(new Uint8Array(32)));

const verifier = randomValue();
const challengeBytes = await crypto.subtle.digest(
  "SHA-256",
  new TextEncoder().encode(verifier)
);

const transaction = {
  state: randomValue(),
  nonce: randomValue(),
  verifier,
  redirectUri: "https://app.auth-lab.test:3443/callback"
};

sessionStorage.setItem("lab.oauth.transaction", JSON.stringify(transaction));

const authorize = new URL(
  "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/auth"
);
authorize.search = new URLSearchParams({
  client_id: "lab-web",
  response_type: "code",
  redirect_uri: transaction.redirectUri,
  scope: "openid",
  state: transaction.state,
  nonce: transaction.nonce,
  code_challenge: b64url(new Uint8Array(challengeBytes)),
  code_challenge_method: "S256"
}).toString();

location.assign(authorize.toString());
```

The browser redirects to Keycloak. Sign in as `learner01`, complete any password change or required action if prompted, and watch the browser return to `/callback`.

The values serve different purposes:

- `state` binds the response to the transaction created by the client.
- `code_verifier` is the temporary secret used during the code-exchange step.
- `code_challenge` is the derived value sent in the authorization request.
- `nonce` binds and validates the ID token in OIDC; a full OIDC library must verify it according to the flow.

Do not copy raw authorization codes or verifiers into shared logs. They serve only the current transaction and are not fixed configuration values.

### 7.2. Verify state and exchange the code

On the callback page at the same origin, inspect the query carrying Keycloak's response. The next test snippet can run in an isolated block:

```javascript
{
  const callback = new URL(location.href);
  const saved = sessionStorage.getItem("lab.oauth.transaction");
  if (!saved) throw new Error("No pending lab transaction");

  const tx = JSON.parse(saved);
  if (callback.searchParams.get("state") !== tx.state) {
    throw new Error("State mismatch; aborting response handling");
  }
  if (callback.searchParams.has("error")) {
    throw new Error("Keycloak returned an authorization error; inspect error code safely");
  }

  const code = callback.searchParams.get("code");
  if (!code) throw new Error("Missing authorization code");

  history.replaceState({}, "", location.pathname);
  sessionStorage.removeItem("lab.oauth.transaction");

  const response = await fetch(
    "https://id.auth-lab.test:8443/realms/learning-lab/protocol/openid-connect/token",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code",
        client_id: "lab-web",
        redirect_uri: tx.redirectUri,
        code,
        code_verifier: tx.verifier
      })
    }
  );

  if (!response.ok) {
    throw new Error(`Token endpoint returned HTTP ${response.status}`);
  }

  const tokens = await response.json();
  globalThis.labTokens = tokens;
  console.table({
    token_type: tokens.token_type,
    expires_in: tokens.expires_in,
    has_access_token: Boolean(tokens.access_token),
    has_id_token: Boolean(tokens.id_token)
  });
}
```

The tokens are held in an in-memory page variable for lab observation; the snippet does not print raw tokens and does not store them in local storage. After inspection, reload the page or clear the variable as appropriate for the lab session.

An authorization code can only be used within its transaction and according to the server's validity limits. If a code has already been exchanged or a transaction fails, start a fresh flow rather than repeatedly resending the same code.

### 7.3. Limitations of the manual test

Receiving a token response over HTTPS confirms that the lab's token issuance works. For an application to actually consider a user signed in, the OIDC implementation must validate the ID token per protocol, including signature, issuer, audience, expiration, nonce, and related conditions.

In real applications, use a suitable, maintained OIDC library to manage transactions, callbacks, token verification, and sessions. Never turn decoding a JWT payload into an authentication decision.

The access token also needs to be validated separately by the resource server. An ID token must not be used in place of an access token to call APIs.

## 8. What does not need to be enabled in a minimal setup

An understandable configuration includes only capabilities with a testing purpose.

| Feature | When to add? |
| --- | --- |
| Business roles and groups | Once an authorization model is defined |
| Dedicated API audience | When integrating a resource server and token contract |
| Service account | When a machine-to-machine process calls with a service identity |
| Client secret | When the client type actually has the ability to hold and use secrets |
| SAML | When the application uses the SAML protocol |
| Custom MFA | After testing the basic flow and having an appropriate recovery plan |
| Token exchange or multi-service delegation | When specific requirements and policies call for it |

For example, enabling Client Credentials does not help a public client sign users in. Creating a scope with the same name as an API also does not automatically give access tokens the right audience and permissions for that API.

## 9. Diagnosing user and client errors

| Symptom | What to check first |
| --- | --- |
| Client not found or invalid client | Client ID, realm in endpoint, and client status |
| Redirect URI rejected | Scheme, hostname, port, path, and saved allowlist |
| Flow requests client secret | Client authentication setting or tool using the wrong client type |
| Token request reports PKCE error | Transaction verifier, `S256`, challenge, and client requirement |
| Token request blocked by CORS in browser | Whether Web Origin matches the exact calling page origin |
| Sign-in completes then stops at password-change page | Temporary password or pending required action |
| User cannot sign in | Realm containing user, enabled status, credential, and temporary policy lockout |
| Token request reports invalid code | Code already used, expired, different redirect URI, or wrong transaction |
| `crypto.subtle` unavailable in browser environment | Secure context, HTTPS, and browser support |
| Callback page fails to open | Listener, application route, TLS, and registered URL |

Do not fix errors by turning on every flow, using wildcard redirects, or granting broad admin roles. Fix the exact mismatch and run a fresh transaction.

If using logs to investigate, record error codes, timestamps, and appropriate correlation IDs. Keep passwords, authorization codes, verifiers, cookies, and raw tokens out of shared logs.

## 10. Test a few cases that must be rejected

Beyond the happy path, you can perform controlled negative tests:

- Use a redirect URI not on the list: Keycloak must reject it per policy.
- Exchange a code with a different verifier: the token request must fail.
- Use a client ID that does not exist in the realm: the request must not be processed as a valid client.
- Disable the lab user and try a new login flow: the user must not authenticate as when enabled.
- Send a transaction without a matching state back to the callback: the client must stop processing the response.

Perform these only against lab objects under your control, avoiding bursts of failed logins that would let brute-force protection interfere with observation. After testing, restore the intended state for the next lesson.

## 11. Completion criteria

The lab passes when:

- `learner01` exists in the test realm, is enabled, and has a working credential.
- The user's required actions are understood and completed as designed.
- `lab-web` is an OIDC public client with Standard Flow and PKCE `S256`.
- Redirect URI and Web Origin are restricted to exact lab addresses.
- No client secret is embedded in browser code.
- A successful authorization code flow and token response can be observed.
- It is understood that ID token validation and API access token verification are subsequent responsibilities.

These two minimal objects establish a clear path: a user authenticates in the right realm, a client initiates the right protocol, and Keycloak issues tokens according to the selected configuration. From that foundation, subsequent lessons can add roles, groups, audiences, and access policies while still distinguishing sign-in errors from authorization errors.