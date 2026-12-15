# Application-Initiated Actions and Re-Authentication Requirements

An application integrated with Keycloak commonly offers buttons such as **Change Password**, **Set Up OTP**, or **Manage Sign-In Methods**. The application needs to send the user to the exact feature on the identity platform, then bring them back without collecting credentials itself or rebuilding account-management UIs.

**Application-Initiated Actions**, abbreviated **AIA**, serves that journey. However, sending a user to an action and proving the user just authenticated strongly enough are two distinct requirements. Relying solely on the browser returning can let an application allow a sensitive operation even though the user cancelled the action, switched accounts, or was only identified via an old SSO session.

This lesson belongs to the **Registration and Recovery** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Content focuses on protocols and security design shared across web apps, mobile devices, and backends, independent of Java or Spring.

## 1. What problem does AIA solve?

AIA lets a client request an action on Keycloak through the OIDC login journey. Keycloak's specific parameter is `kc_action`, for example `kc_action=UPDATE_PASSWORD`. The user may already have an active SSO session beforehand. This mechanism is for OIDC clients, not a shared extension across both OIDC and SAML. [Keycloak AIA Guide](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

Business example:

1. The user is on the security page of a learning platform.
2. They click **Change Password**.
3. The application starts an authorization request including the corresponding action parameter.
4. Keycloak runs the authentication flow and related policies.
5. The user completes or cancels the action.
6. The browser returns to the client's callback.
7. The client processes the response and updates the UI based on the actual outcome.

AIA keeps credential management inside the identity domain. New passwords, OTP codes, and security-key operations never pass through forms built by the business application.

It also avoids an error-prone pattern: an app asking for the user's password and forwarding it to the Admin API to update credentials. An ordinary business client does not need realm-wide admin privileges just to offer a **Change Password** button.

## 2. Distinguish AIA from similar mechanisms

| Mechanism | Who initiates? | Primary goal | Key takeaway |
|---|---|---|---|
| Required action applied to account | Administrator, policy, or account state | Fulfill missing prerequisites | Can appear even if app did not request AIA |
| AIA | Client via user's browser | Launch a supported action within OIDC flow | Client must handle cancellation or unmet conditions |
| Account Console | User enters self-service account area | Manage profile and credentials | Fits when broad account management features are needed |
| Action email | Authorized admin or support workflow | Send a link to perform action | Has action-token lifecycle and link-protection needs |
| Pure re-authentication | Client or security policy | Obtain sufficiently fresh authentication proof | Does not necessarily require performing a required action |
| Step-up authentication | Context- or operation-based policy | Reach a higher assurance level | Not identical to re-logging in with the same factor |

If you only need the user to re-authenticate before changing a payout account, opening a password-change action is unnecessary. Conversely, if the user wants to change their password, obtaining a fresh ID token does not prove the password actually changed.

Nor is AIA a new authorization permission. A user completing an action still needs permission to perform the business function in the target application.

## 3. Flow mechanics and trust boundaries

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant K as Keycloak
    participant I as External IdP if any
    U->>A: Select security feature
    A->>A: Create OIDC transaction and store request
    A->>K: Authorization request + kc_action
    K->>K: Run browser flow and check session
    opt External IdP auth needed
        K->>I: Forward request per configuration
        I-->>K: Authentication result
    end
    K->>U: Prompt re-authentication or perform action
    U->>K: Complete or cancel
    K-->>A: Redirect to callback
    A->>K: Exchange authorization code per protocol
    K-->>A: Token response
    A->>A: Verify transaction, tokens, and business rules
    A-->>U: Display outcome appropriately
```

There are three boundaries to protect:

- **Application → Keycloak:** does the request target the right client, realm, action, and callback?
- **Keycloak → Application:** does the response belong to a transaction the application initiated?
- **Application → Business API:** is the obtained proof sufficient to permit the pending operation?

The browser is a transport medium, not a trustworthy policy source. Users or browser-tampering tools can modify URL parameters. Therefore, the application must store the initial request in a protected transaction and verify the outcome upon return.

## 4. Prepare the realm and client

Before exposing an AIA button, verify these conditions in a test environment:

1. The action exists in the deployed Keycloak version and supports the intended initiation method.
2. The action is enabled for the relevant realm.
3. The client is configured appropriately for OIDC Authorization Code flow.
4. The callback is in the allowed redirect URIs list.
5. The authentication flow handles local users, IdP users, and relevant MFA policies.
6. The application handles cancellation, errors, and account switches.

You do not need to set an action as default for all users just to invoke it via AIA. **Enabled**, **applied by default**, and **requested by client** are distinct states.

Maintain an application-side allowlist of permitted actions. For example, a screen supporting only password changes must not read an arbitrary action name from a query parameter and pass it straight into the authorization request. Parameterized or high-impact actions need dedicated workflows; never derive action names and formats from display labels.

For products needing full profile, credential, IdP linking, and session management, the Account Console can reduce application maintenance. AIA fits when a specific journey with a clean return path is needed.

## 5. Build an AIA request

### 5.1. Authorization request structure

The example below shows a password-change request structure. Lines are wrapped for readability; in practice, this is one properly encoded URL built by an OIDC library:

```text
https://id.example.com/realms/learning/protocol/openid-connect/auth
  ?client_id=learning-web
  &response_type=code
  &scope=openid
  &redirect_uri=https%3A%2F%2Flearn.example.com%2Foidc%2Fcallback
  &state=<random-value-bound-to-transaction>
  &nonce=<random-value-bound-to-transaction>
  &code_challenge=<S256-of-code-verifier>
  &code_challenge_method=S256
  &kc_action=UPDATE_PASSWORD
  &max_age=120
```

`max_age=120` expresses the authentication age limit the client requires for this journey. It does not mean "the token lives 120 seconds." Token lifetime and authentication freshness are separate quantities.

Use a proper OIDC library to manage transactions, PKCE, nonces, code exchange, and token validation. Never construct URLs by concatenating unvalidated inputs. Issuer and authorization endpoint addresses must come from trusted config or allowed issuer discovery.

Authorization Code flow must be defended against code theft or injection; PKCE and binding the transaction to the browser are key safeguards. Callbacks also need proper CSRF protection. [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

Never send users straight to internal `login-actions` paths copied from an address bar. Those URLs depend on Keycloak transaction state; integration entry points must use supported protocol endpoints.

### 5.2. Example with the Keycloak JavaScript adapter

This snippet assumes the adapter is initialized with valid client settings and Authorization Code flow with PKCE:

```javascript
async function openPasswordChange(keycloak) {
  await keycloak.login({
    action: "UPDATE_PASSWORD",
    maxAge: 120,
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

The adapter option names are `action` and `maxAge`; the corresponding protocol parameters are `kc_action` and `max_age`. This call triggers a redirect, not an API call returning confirmation that the password changed. Outcomes must be handled after the browser returns and the adapter finishes processing the callback. [Keycloak JavaScript adapter docs](https://www.keycloak.org/securing-apps/javascript-adapter).

Mobile apps should use platform-appropriate system browser authorization. Never embed a webview capable of reading credentials just to make the journey look like a web app.

## 6. Re-authentication requirements: session age differs from auth age

A session can remain open for hours while sensitive operations demand the user authenticated within the last few minutes. Three timestamps are commonly confused:

| Quantity | Meaning | Does it prove the user just authenticated? |
|---|---|---|
| App session creation or renewal time | Session lifecycle inside application | Not by itself |
| Token `iat` | Token issuance time | No; fresh tokens can rely on old authentication |
| `auth_time` | Time of authentication asserted by issuer | Data for assessing freshness once token is validated |

Refresh tokens can mint new access tokens without user interaction. Thus, "just refreshed token" does not mean "just re-entered authentication factors."

### 6.1. `max_age` and `prompt=login`

`max_age` caps elapsed time since active authentication per OIDC. When `max_age` is requested, the ID token must contain `auth_time`. `prompt=login` instructs the provider to perform fresh authentication; `max_age=0` carries equivalent meaning regarding active re-authentication. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Options include:

- Allow authentication within the past two minutes: use `max_age=120` and verify freshness on return.
- Require fresh authentication for every journey: use appropriate policy alongside `max_age=0` or `prompt=login`.
- Silently check session only: serves a different purpose, failing to satisfy mandatory interactive journeys.

With `max_age=0`, authentication cannot complete and return to the client in literally zero elapsed time. Applications must compare auth time against transaction start time, allowing latency and clock skew tolerances; never write a naive check requiring `now - auth_time <= 0`.

If business rules allow only a very narrow authentication window, verification policies must define explicit bounds and tolerances. Clocks across the app, Keycloak, and supporting infrastructure must be synchronized.

### 6.2. Action policies still apply

Keycloak enforces an authentication age limit for AIA and may have action-specific settings. Password-change actions also obey password-related auth age policies. A client's `max_age` must never relax stricter server-side requirements. [Re-authentication in AIA](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

Never rely on a default remembered from another environment. For each sensitive action, document effective settings and test cases where authentication is fresh enough, stale, and requires re-interaction. When upgrading Keycloak, verify behavior on the deployed release.

## 7. Re-authentication does not automatically mean MFA

If the user re-authenticates with a password, the application only gains fresh proof under that flow. Requiring "recently authenticated with two factors" needs both adequate **freshness** and **assurance level**.

A conceptual policy for deleting a sign-in method could require:

```text
exact user holding active application session
AND authorized to manage own sign-in methods
AND authentication proof sufficiently fresh
AND assurance level meets operation policy
```

For step-up, the client can request an authentication context agreed with the realm. Never assume `acr=2` universally means MFA across all systems. Meanings and mappings among `acr`, flows, and assurance levels must be explicitly defined, then checked via claims in validated tokens.

Registering OTP also does not mean the user just logged in with OTP. A credential-creation action answers "does the account now possess this method?"; the authentication flow answers "which methods were used during this authentication."

Avoid recovery deadlocks: if a user loses their second factor, forcing them to authenticate with that lost factor before re-enrolling solves nothing. Recovery paths need alternative verification rules commensurate with risk.

## 8. Handle callbacks and action outcomes

### 8.1. Callback is not proof of completion

An AIA response can carry the action name and status. For example, user cancellation can produce `kc_action_status=cancelled`. These parameters support Keycloak's result handling; they are not signed claims inside the ID token. Process them only within the context of a valid transaction. [Keycloak AIA Guide](https://www.keycloak.org/docs/latest/server_admin/#_application_initiated_actions).

All of these inferences are unsafe:

```text
Callback URL contains success → permit sensitive operation
No error visible → user changed password
Requested CONFIGURE_TOTP → account definitely has OTP
Fresh token issued → user just used MFA
```

URL parameters can be edited or stripped. When credential state is a hard prerequisite, check a trustworthy data source or enforce the condition inside the server flow/policy itself. Never push Admin API privileges down to browsers just to inspect credentials.

### 8.2. Application-side processing model

The pseudocode below outlines decision order; function names are not built-in Keycloak APIs:

```text
transaction = load_transaction_from_session_bound_state()
verify_transaction_unexpired_and_unused()

result = oidc_library_handle_callback_and_validate_tokens()

if result is error:
    close_transaction_with_failure()
    do_not_proceed_with_sensitive_operation()

verify_issuer_and_subject_match_expected_account()
verify_auth_time_against_stored_policy()
verify_assurance_level_if_operation_requires()

if action_cancelled:
    record_cancellation_and_return_to_appropriate_screen()

if required_conditions_not_proven:
    do_not_mark_completed()

mark_transaction_processed()
display_outcome_matching_verified_evidence()
```

The OIDC library must validate tokens against trusted configuration: issuer, audience, expiration, nonce, and signature or protocol-appropriate response verification. Never simply Base64-decode and read claims.

For re-authentication of an already logged-in account, match **issuer and subject** against the original session identity. Email or display name are insufficient identity keys. If the user switches accounts mid-journey, the application must enforce an explicit policy instead of treating it as re-authentication of the prior account.

### 8.3. Never use a browser flag as a blanket pass

Suppose an application stores `reauthenticated=true` in local storage and an API trusts that flag. An attacker can modify it freely. Re-authentication results must bind to state or proof verifiable by the API enforcement point.

A backend model may store transactions containing user, app session, pending operation, start time, required freshness, assurance level, and result expiration. If using short-lived tokens instead of server state, protect their integrity and verify exact scope.

For single-use sensitive operations, proof should not become an all-day "re-authenticated for everything" pass. Decide explicitly whether reuse is allowed and within what scope.

## 9. SSO sessions and external IdPs

When Keycloak federates to an IdP, app sessions, Keycloak sessions, and IdP sessions can coexist simultaneously. Clearing or refreshing one layer does not automatically dictate every other layer's state.

Example: a user clicks Change Password in a learning service while their account authenticates via a corporate IdP. Two separate questions arise:

1. Is the password actually managed in Keycloak or in the IdP?
2. How far are re-authentication requests propagated and enforced?

If credentials belong to the IdP, opening a local password-change action conflicts with the account model. Route the user to the authoritative source's credential management or clearly explain operation scope.

Do not assume an IdP redirect means the user re-entered credentials. The IdP may reuse its own SSO session. Inspect re-auth forwarding configuration, broker protocols, claim semantics, and actual provider behavior.

For SAML clients, do not append `kc_action` to a SAML request expecting OIDC-like AIA behavior. If account management is needed, design a supported flow such as the Account Console or an appropriate OIDC component. SAML re-authentication requirements must be evaluated within SAML mechanisms and corresponding flows.

## 10. Illustrative scenario: require OTP before opening admin features

Suppose an instructor receives a course-admin role. The app wants them to set up OTP and authenticate strongly before entering the admin console.

A flawed design:

```text
user clicks Set Up OTP
→ client sends kc_action=CONFIGURE_TOTP
→ browser returns
→ app sets mfaEnabled=true
→ admin API accepts
```

This flow ignores cancellation, request tampering, account swaps, and actual credential status. It also confuses OTP enrollment with authenticating via OTP.

A sounder design:

1. API still enforces admin privileges and authentication policy.
2. When credential enrollment is needed, the app launches the proper AIA flow.
3. Upon return, the app verifies OIDC response, account match, and action outcome.
4. Credential requirements are enforced or verified via trustworthy mechanisms.
5. Upon entering admin features, authentication flows and enforcement checks ensure required assurance levels.
6. Users who cancel are returned to an understandable state and can continue using features without that prerequisite.

Do not repeatedly auto-relaunch the action if the user just cancelled. Display the unmet requirement alongside an explicit retry button to prevent redirect loops.

## 11. Key test cases

| Scenario | Result to verify |
|---|---|
| No SSO session | User authenticates before performing action |
| Session auth still fresh enough | No redundant interactive prompts beyond policy |
| Session older than limit | Re-authentication occurs with proper freshness proof |
| New token obtained via refresh | Not mistaken for fresh interactive authentication |
| User cancels action | Does not report completion or unlock sensitive rights |
| `kc_action` stripped from request | App does not assume the action ran |
| Outcome query parameter tampered | Fails backend business checks |
| User switches to another account | Outcome never binds to previous session's account |
| Replayed callback | Already-used transaction is rejected |
| `auth_time` missing, wrong type, or stale | Freshness requirement fails |
| Auth via IdP with SSO | Re-authentication verified end-to-end across layers |
| Has OTP enrolled but did not use OTP now | Credential presence not confused with MFA proof |
| Multiple tabs start journeys concurrently | No cross-contamination of state, nonce, or results |
| User loses second factor | Valid recovery exists without circular lockouts |
| Wrong client/realm/action | Controlled failure, never redirects to arbitrary endpoints |

For `max_age=0`, test real transit times and allowed clock skew. For credential-management actions, inspect credential state before and after using appropriately authorized tools in a test environment.

When logging, record internal transaction IDs, client, action, and outcome category. Avoid logging authorization codes, tokens, passwords, OTPs, or full callback URLs. During debugging, those secrets pose far greater risk than diagnostic value.

## 12. Design exercise

Design three journeys for a Keycloak-backed learning platform:

- A local user changing their password from the security page.
- A corporate-IdP user needing to manage sign-in methods.
- An administrator required to re-authenticate before a sensitive change.

For each journey, specify who manages the credential, whether AIA is needed, which actions are permitted, required freshness, assurance level, account-matching logic, and what evidence APIs require to allow the operation.

Then simulate four edge cases: action cancellation, URL tampering, account switching, and a fresh token minted from old authentication. A solid design continues distinguishing journey started, authentication succeeded, action completed, and business requirements met—never collapsing all four into a single boolean flag.