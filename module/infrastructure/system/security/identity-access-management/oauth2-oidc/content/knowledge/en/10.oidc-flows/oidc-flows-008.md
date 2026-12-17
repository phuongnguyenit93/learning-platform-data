# Prompt, max_age, and Re-authentication Requests

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, OpenID Connect (OIDC) allows clients to pass additional requirements regarding how the OpenID Provider (OP) interacts with the user and the freshness of authentication. Two common parameters are **prompt** and **max_age**. `prompt` guides interactive behavior such as re-login, account selection, or requesting consent. `max_age` sets a time limit since the user's most recent authentication.

These parameters help applications coordinate their own login sessions with the SSO session at the OP. They are useful when a user opens an already logged-in app, performs a sensitive operation, or needs identity reconfirmation. However, requesting re-authentication does not itself determine the strength of the authentication method; the application must still verify the OIDC result and enforce business policy.

OAuth 2.0 is an authorization framework, whereas OIDC adds an identity authentication layer. `prompt` and `max_age` are OIDC Authentication Request parameters. This lesson applies generally to web applications, SPAs, mobile apps, and services, independent of Java or Spring Security.

## 1. Two Distinct Questions: Which Interaction and Is Authentication Fresh Enough?

When a user logs into an application, the application typically creates a local session (relying-party session). Simultaneously, the OP may maintain its own SSO session. When the user reopens the application, the application may still have a local session even if authentication at the OP occurred long ago.

Two questions must be addressed:

- **How does the application want the OP to interact?** Should it show a login screen, prompt for consent, or let the user select an account? This is the group of requirements supported by `prompt`.
- **When did the most recent authentication take place?** Will the application accept an authentication from several hours ago, or does it need the user authenticated within a shorter window? That is the purpose of `max_age`.

For example, a user logged into an employee portal in the morning. In the afternoon, they want to view routine personal info; the application may accept the current session. Yet when changing payroll bank details or approving a high-risk transaction, the application can require re-authentication within the last few minutes.

`prompt` controls the interactive experience at the OP. `max_age` sets a condition on authentication freshness. Both must be bound to the transaction record so the client knows what was requested and can verify the corresponding result.

## 2. What Is prompt?

`prompt` is a parameter in the OIDC Authentication Request used to instruct the OP on whether user interaction is required and what type of interaction is desired. A `prompt` value is not proof of authentication; the OP still decides based on existing sessions, policy, account state, and its capabilities.

Common standard values:

| Value | Meaning | Use Case |
|---|---|---|
| login | Asks the OP to prompt the user to re-authenticate | Before sensitive actions or when reconfirming the account |
| none | Requests processing without displaying interactive UI | Checking whether the current SSO session can satisfy the request |
| consent | Asks the OP to display or process consent per policy | When the user needs to review and decide on granting permissions |
| select_account | Asks the user to choose an account | When the user has multiple accounts at the same OP |

`prompt` may contain one or more space-separated values per OIDC rules. However, **none must not be combined with other prompt values**. For example, `prompt=none login` is an invalid request per OIDC rules.

Not every OP supports every interactive capability to the same extent. Clients must rely on standards and published provider capabilities, handle errors when the OP cannot comply, and never assume `prompt` produces identical screens or behavior across all providers.

## 3. prompt=login: Requesting Re-authentication

`prompt=login` asks the OP to perform a re-authentication workflow instead of merely relying on an existing SSO session. The user may have to re-enter credentials, complete MFA, or perform verification steps per OP policy.

Example:

~~~text
response_type=code
client_id=employee-portal
redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback
scope=openid%20profile
prompt=login
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

The client must still use state, PKCE, and nonce per the flow. `prompt=login` does not eliminate the need for callback validation or ID token verification.

Applications may use `prompt=login` when:

- The user accesses account management pages or modifies security settings.
- The user performs actions with financial impact or sensitive data access.
- Policy requires re-verification before changing email, phone number, or recovery details.
- The user explicitly chooses to sign in again or switch accounts.

Understand the exact limitation: `prompt=login` asks the OP to re-authenticate, yet it does not itself guarantee a specific authentication method. The OP might apply password, passkey, MFA, or another method per policy. If business logic demands higher assurance, the client needs an appropriate assurance request and must verify what the provider returns, rather than relying solely on having sent `prompt=login`.

## 4. prompt=none: Checking Session Without Displaying UI

`prompt=none` asks the OP to process the Authentication Request without displaying any interactive UI to the user. The OP can only return a result if the current session and policy suffice to complete the request without asking the user.

Example:

~~~text
response_type=code
client_id=employee-portal
redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback
scope=openid
prompt=none
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
~~~

If the OP has an appropriate SSO session, requires no additional consent, and policy permits, the request may complete without showing UI. If user login, account selection, or consent is needed, the OP must not unilaterally display screens during a `prompt=none` request; instead, the OP returns an appropriate error.

Common errors:

- **login_required:** the user lacks an appropriate authenticated session or the session does not meet requirements.
- **interaction_required:** an interaction is needed that `prompt=none` prohibits.
- **consent_required:** user consent is needed before proceeding.
- **account_selection_required:** the user needs to choose an account.

Clients should treat these errors as predictable business outcomes, not system errors to retry endlessly. Upon receiving `login_required` or `interaction_required`, the application may transition to a normal interactive flow depending on UX and policy.

Silent authentication does not mean bypassing authentication. It only asks the OP not to display UI if it can complete using current state and policy. The client must still verify state, nonce, issuer, audience, signature, and ID token claims.

## 5. prompt=consent and prompt=select_account

### prompt=consent

`prompt=consent` asks the OP to handle consent interaction. This is useful when the application needs the user to review requested permissions or the provider needs to record a new decision per policy.

For instance, a user previously granted `calendar.read`, yet now the application needs `calendar.write`. The client can send a request with the new scope and `prompt=consent` if policy/provider supports it. The OP will run the consent workflow and may grant only a subset of scopes.

`prompt=consent` does not guarantee all scopes are granted. The client must read the actual granted scopes, handle user denials, and never permit functionality beyond granted permissions.

### prompt=select_account

`prompt=select_account` asks the OP to let the user pick an account when multiple accounts are available. This is helpful on shared devices, browsers with multiple active sessions, or apps supporting account switching.

Clients should not automatically pick an account based on email or display name without user confirmation. After the OP returns a result, the client must still verify issuer and subject. If the same email appears at two issuers, that is not proof that the two accounts belong to the same person.

## 6. max_age: Limiting Authentication Freshness

`max_age` is an OIDC parameter expressing the maximum allowable time in seconds elapsed since the user was last actively authenticated. The value is a non-negative integer.

Example:

~~~text
max_age=600
~~~

This value asks the OP to ensure the most recent authentication is no older than 600 seconds (10 minutes). If the last authentication exceeds the limit, the OP must require the user to re-authenticate to satisfy the request. If `max_age=0`, the OP must perform fresh active authentication rather than relying on a prior authentication.

`max_age` fits when application policy depends on authentication recency:

- Reconfirming identity before modifying account details.
- Requiring recent authentication before approval actions.
- Reducing the risk that a stale SSO session is used for high-risk actions.
- Enforcing different authentication recency thresholds based on feature sensitivity.

`max_age` is not the lifetime of the access token, ID token, or application session. It refers strictly to the time since user authentication at the OP. A token can be freshly issued right now while resting on an old login session if no `max_age` requirement or re-authentication policy is enforced.

## 7. auth_time: Claim Indicating When Authentication Occurred

When a client sends `max_age` in an OIDC Authentication Request, the returned ID token must include the **auth_time** claim. This claim is the time when the user was last authenticated, represented as a NumericDate (seconds since the Unix epoch).

Illustrative payload example:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "employee-482",
  "aud": "employee-portal",
  "iat": 1800000900,
  "auth_time": 1800000300,
  "exp": 1800004500,
  "nonce": "transaction-specific-value"
}
~~~

In the example:

- `iat` is when the ID token was issued.
- `auth_time` is when the user was authenticated.
- `exp` is when the ID token expires.

`iat` and `auth_time` are not the same. A fresh token can be issued at 10:15 while the user's active authentication occurred at 09:40. If an application only looks at `iat`, it can mistakenly conclude the user just authenticated.

After verifying the signature and basic claims, the client must inspect `auth_time` when the request specified `max_age`:

1. Confirm the ID token was issued by the expected issuer.
2. Confirm `aud` contains `client_id` and other OIDC claims are valid.
3. Confirm `nonce` matches the transaction record.
4. Read `auth_time` and verify the claim exists when `max_age` was sent.
5. Compute authentication age using a trusted system clock.
6. Confirm authentication age does not exceed `max_age`, allowing small clock skew per policy.
7. Reject the result if `auth_time` is missing, unreasonably in the future, or too old.

Clients should not rely on a browser-controlled clock as the sole time source for security policy. Backend web apps should use a synchronized system clock; SPAs/mobile apps should defer to server-side policy for sensitive actions whenever possible.

## 8. Distinguishing prompt=login and max_age=0

Both approaches can lead to re-authentication yet express different intents:

| Criterion | prompt=login | max_age=0 |
|---|---|---|
| Meaning | Asks the OP to perform an interactive re-login | Requires the most recent authentication to be current, rejecting stale authentications |
| Request Type | Guidance on interactive behavior | Constraint on authentication freshness |
| Claims to Check | Verify ID token; check claims per policy | ID token must include `auth_time`; client checks freshness |
| Typical Purpose | User chooses to sign in again | Policy requires fresh active authentication for a transaction |

Clients can use `prompt=login` when wanting the OP to prompt for re-login. If policy needs verification of when authentication occurred, `max_age` lets the client verify `auth_time` in the ID token. `max_age=0` expresses a strict freshness condition; `prompt=login` expresses an interaction request.

If business logic requires both interactive re-login and checking the authentication timestamp, the client can send both `prompt=login` and an appropriate `max_age` value, provided the provider supports them and the request is valid. Never combine `prompt=none` with `prompt=login`, `consent`, or `select_account`.

## 9. max_age, Session Lifetime, and Token Lifetime Are Three Separate Concepts

Systems frequently confuse the age of an authentication event with the age of a token or application session.

| Concept | Meaning | Controlled By |
|---|---|---|
| Authentication age | Time elapsed since user authentication at the OP | `max_age` and `auth_time` claim |
| ID/access token lifetime | Period during which a token is accepted | `exp`, `nbf`, and token policy |
| RP session lifetime | Lifetime of the login session at the application | Application session policy |
| OP SSO session lifetime | Lifetime of the SSO session at the identity provider | OP session policy |

For example, a user authenticates at 09:00. The OP issues an ID token at 09:01 with `exp` at 10:01. The application creates a local session valid until 17:00. By 15:00, the application session may still be active, yet the authentication age is six hours. If an operation requires `max_age=300`, the application must initiate a new OIDC transaction and inspect `auth_time`; a still-valid local session cookie does not satisfy this requirement.

Conversely, an access token may expire after a few minutes while the OP SSO session remains valid. The client can obtain a new token or run an authorization request without requiring the user to re-enter credentials, if policy and `prompt`/`max_age` parameters allow.

## 10. Step-Up Authentication and Authentication Assurance Level

Step-up authentication means requiring a higher authentication level before a sensitive action. For example, a user logged in with a basic method yet needs to complete MFA or a stronger method to approve a transaction.

`max_age` only bounds authentication recency; it does not assert that the user used MFA, a passkey, or a specific method. `prompt=login` does not automatically guarantee a strong authentication method either. To request an assurance level, systems can use **acr_values** if supported by the OP and agreed in policy. The client then inspects the **acr** claim in the ID token per business requirements. Some systems may also provide method info via the **amr** claim, yet clients should only rely on claims and semantics committed to by the provider.

Illustrative request example:

~~~text
scope=openid
prompt=login
max_age=300
acr_values=urn:example:assurance:high
~~~

The ACR value above is purely an example. There is no universal ACR string guaranteeing the same MFA level across all providers. Organizations must agree on assurance semantics with the OP, verify support, and validate returned results.

After step-up succeeds, the application can update the latest authentication timestamp or verified assurance level in the session. If the user moves to another sensitive action after some time, the application must re-evaluate policy rather than treating one step-up as valid indefinitely.

## 11. Silent Authentication and Browser Limitations

`prompt=none` is often used to check whether the user has a valid SSO session at the OP without showing UI. Some applications used hidden iframes to run silent authentication and periodically check login status.

However, modern browsers may restrict third-party cookies or cross-site storage. If the OP sits on a different origin, an iframe might not send the SSO cookie; `prompt=none` then returns `login_required` even while the user remains logged in within another tab or context.

Practical principles:

- Do not rely on silent authentication via iframe as the sole source of truth for session validity.
- Handle `login_required` and `interaction_required` as normal outcomes when silent completion fails.
- Use Authorization Code + PKCE for interactive clients and registered callbacks.
- Consider a BFF or top-level navigation when a more reliable interactive flow is needed.
- Avoid continuous polling that overloads the OP or creates login loops.
- Do not infer that a user is logged in solely from UI state or a cookie on another domain.

Silent authentication does not skip security checks. Even without displaying UI, the client must verify state, nonce, issuer, audience, expiration, and tokens per standard.

## 12. Handling Errors When the OP Cannot Fulfill the Request

When using `prompt` or `max_age`, the client must handle cases where the OP cannot fulfill the request. Common OIDC errors:

| Error | Common Meaning | How Application Handles It |
|---|---|---|
| login_required | No session or user needs to log in | Transition to interactive flow if policy allows |
| interaction_required | User interaction is needed | Show appropriate login/consent flow |
| consent_required | User needs to grant consent | Explain permissions and prompt for consent |
| account_selection_required | Account selection is needed | Let user select an account |
| invalid_request | Invalid request, e.g., invalid prompt combination | Log configuration error and fix request |

The client must verify state even when the authorization response is an error. Do not associate a received error with a transaction if state does not match. Do not infinitely auto-retry the same `prompt=none` request; doing so can trigger callback loops or unnecessary load.

If `max_age` is unsupported by the provider or the provider cannot satisfy the requested authentication level, the application must decide per policy: block the sensitive action, ask the user to use a different flow, or inform the user that the provider does not meet the requirement. Never silently drop `max_age` and proceed with the transaction as if fresh authentication occurred.

## 13. Applying to Web, SPA, and Mobile

### Web Backend

The backend can store transaction records and sessions server-side. When re-authentication is needed, the backend builds a new authorization request with `prompt` or `max_age`, stores state and nonce, and redirects the browser to the OP. The callback is matched to the transaction, the ID token is verified, and `auth_time` is checked before permitting sensitive actions.

Local session cookies must be managed separately. After step-up succeeds, the backend can store the latest authentication timestamp and verified assurance in the session with a short lifetime.

### SPA

An SPA can initiate an authorization request using Authorization Code + PKCE. Transaction state, nonce, and related data must be stored per transaction, not in global variables. Since XSS can affect JavaScript data, sensitive operations should be enforced at the backend/API; do not rely solely on a UI flag indicating step-up occurred.

If the application uses a BFF, the backend can retain the transaction record and verify `auth_time` before allowing APIs to execute actions. A BFF also centralizes token and session management.

### Mobile

Mobile apps typically use the system browser for OIDC. When re-authentication is needed, the app opens a new authorization request with `prompt=login` or an appropriate `max_age`, using fresh state, nonce, and PKCE. The callback is bound to the transaction, and the app must verify the ID token before updating authentication state.

Do not assume that an open app or unlocked device means the OP session is still fresh enough. If an operation requires recent authentication, the app must enforce `auth_time` and service-side policy.

### Services

A service-to-service client using `client_credentials` typically has no end user to prompt or re-authenticate via OIDC. If a service acts on behalf of a user, the system needs a delegated authorization model and must define which component is responsible for prompting the user to step up. Do not send `prompt` or `max_age` as if they were mandatory parameters of every OAuth client credentials request.

## 14. End-to-End Example: Re-authenticating Before Modifying an Account

An employee logs into the internal portal at 08:30. The portal creates an application session and the user works normally. At 14:00, the user opens the page to change their payroll bank account details. Policy requires the most recent authentication to be no older than five minutes and requires re-authentication.

The backend initiates a new OIDC Authentication Request with `scope=openid`, `prompt=login`, `max_age=300`, state, nonce, and PKCE. The OP prompts the user to re-authenticate per policy. Upon callback, the backend looks up the transaction by state, exchanges the code using the transaction's verifier, verifies the ID token, and checks `auth_time`. If `auth_time` falls within the allowed limit, the backend records step-up in the session with a short lifetime and continues the change workflow. If `auth_time` is missing or too old, the backend rejects the operation and asks for re-authentication.

If business rules also require MFA, the backend must request the appropriate assurance via a mechanism supported by the OP and verify the agreed assurance claim. `prompt=login` and `max_age=300` alone do not prove MFA was completed.

## 15. Implementation Checklist

Before using `prompt` or `max_age`, confirm:

- [ ] It is clear whether the goal is re-interaction, account selection, consent, or silent session check.
- [ ] `prompt` uses only supported OIDC values; `none` is never combined with other prompt values.
- [ ] `max_age` is a non-negative integer of seconds appropriate to action sensitivity.
- [ ] If sending `max_age`, the client requires and checks the `auth_time` claim in the ID token.
- [ ] `iat` is never confused with `auth_time`.
- [ ] The ID token is verified for signature, issuer, audience, expiration, and nonce before trusting claims.
- [ ] State and transaction records are checked even when the callback returns an error.
- [ ] `login_required`, `interaction_required`, `consent_required`, and `account_selection_required` are handled explicitly.
- [ ] If MFA or specific assurance is required, an ACR policy is in place and the `acr` claim is verified; do not rely solely on `prompt` or `max_age`.
- [ ] Application sessions, OP sessions, token lifetimes, and authentication age are managed separately.
- [ ] Silent authentication is not the sole source of session checks; an interactive fallback path exists.
- [ ] Sensitive operations enforce policy at the backend/API, not just in the UI.

## 16. Key Takeaways

- `prompt` controls the requested OP interaction style; `max_age` limits authentication freshness.
- `prompt=login` asks the OP to re-authenticate; `prompt=none` requests UI-free processing and may return an error if interaction is required.
- `prompt=consent` and `prompt=select_account` relate to consent and account selection respectively.
- `none` must never be combined with other `prompt` values.
- `max_age` is measured in seconds; `max_age=0` requires fresh active authentication.
- When a request includes `max_age`, the ID token must contain `auth_time`; clients must inspect this claim instead of looking only at `iat`.
- Authentication age, token lifetime, RP session, and OP SSO session are separate concepts.
- `prompt` and `max_age` do not themselves guarantee MFA or an assurance level; use an appropriate ACR policy and verify results.
- `prompt=none` does not guarantee silent authentication will always succeed, especially when browsers restrict third-party cookies.
- Every outcome still requires verifying state, nonce, issuer, audience, signature, and business policy.

When designing re-authentication requirements, determine which actions need recent authentication, what elapsed window is acceptable, how the OP should interact, and which claims the application will inspect in the ID token. Clearly separating `prompt`, `max_age`, and `auth_time` helps applications enforce consistent authentication policies across web, SPA, and mobile.
