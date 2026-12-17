# Login and Consent at the Authorization Server

In OAuth 2.0 and OpenID Connect (OIDC), the **authorization server (AS)** is where authorization requests are processed. For flows involving a user, the browser is redirected to the AS so the user can authenticate, review requested permissions, and decide whether to consent. After validating the request and applying policies, the AS returns an authorization code or an error notification to the application.

Two operations often occur within the same interface yet serve distinct purposes:

- **Authentication:** the AS verifies who is signing in, such as via password, passkey, multi-factor authentication (MFA), or an existing SSO session.
- **Consent:** the user reviews which data or actions the application wants to access or perform, then approves or denies according to the AS's policies.

OAuth 2.0 focuses on delegating resource access. OIDC adds an identity authentication requirement via the `openid` scope and ID token output. Consequently, OAuth consent does not by itself prove identity to the client; OIDC login supplies authentication evidence for the client to verify the user. Both can use the authorization endpoint and the Authorization Code Flow.

## 1. What Role Does the Authorization Server Play?

The AS manages authorization requests, authenticates clients when required, verifies or coordinates user verification, enforces policies, records consent, and issues authorization grants/tokens. In OIDC, the AS also acts as the **OpenID Provider (OP)** when providing authentication and issuing ID tokens.

Typical participants include:

- **Resource Owner:** the user or principal authorized to decide whether to grant access to resources.
- **Client:** the application requesting permissions, such as a learning portal or mobile app.
- **Authorization Server:** processes authorization requests, login, consent, and issues codes/tokens.
- **Resource Server:** the API protecting data and checking access tokens before handling requests.
- **User-Agent:** usually a browser; renders the AS login/consent screens and executes redirects.

Client applications should not collect IdP account passwords directly and submit them to the AS. The browser redirects the user to the AS's authentication domain; the AS is responsible for displaying the login interface and handling credentials. This keeps user passwords away from clients and lets applications leverage SSO sessions, MFA, and centralized authentication policies.

The AS is also not necessarily the system enforcing every business permission. The AS decides whether to issue a grant/token based on the client, user, and policy. The resource server must still validate tokens, scopes, and permissions on individual resources when APIs are called.

## 2. Starting at the Authorization Endpoint

The authorization endpoint is the entry point of the interactive flow. The client sends the user to this endpoint via an authorization request. For the Authorization Code Flow, the request typically contains the following parameters:

| Parameter | Role |
|---|---|
| `response_type=code` | Requests the AS to return an authorization code via redirect |
| `client_id` | Identifies the registered client |
| `redirect_uri` | Destination to which the AS is permitted to redirect the browser after processing |
| `scope` | Permissions the client requests; OIDC requires `openid` |
| `state` | Client-generated value linking the callback to the initial transaction and preventing CSRF |
| `nonce` | OIDC value binding the ID token to the authentication request |
| `code_challenge` | PKCE challenge derived from `code_verifier` |
| `code_challenge_method=S256` | Specifies challenge computation via SHA-256 and Base64URL |

An illustrative authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20courses.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

The example uses placeholder values, not real endpoints or credentials. In practice, the client constructs the URL using an appropriate library/protocol implementation and redirects the browser over HTTPS.

### AS Validates the Request Before Rendering Login

The AS should not immediately display a login form for every incoming request. First, the AS must validate properties verifiable without user interaction:

1. Does `client_id` exist, is it active, and is it permitted to use the authorization endpoint?
2. Are `response_type` and the grant/flow registered for the client?
3. Does `redirect_uri` strictly match a registered and permitted URI for the client?
4. Are the requested scopes valid, permitted, and aligned with the resource/audience?
5. Are the PKCE challenge and method well-formed, and is the method accepted?
6. Are OIDC parameters such as `nonce`, `prompt`, `max_age`, or authentication requirements valid?
7. Does the request contain conflicting parameters, duplicates, or policy limit violations?

Never send a code or error to an unverified `redirect_uri`. If the URI is wrong or mismatched, the AS must halt processing and refuse to redirect to an arbitrary address supplied by the request. This is a critical defense against stealing authorization codes via open redirects.

## 3. User Authentication at the AS

Once the request is valid, the AS determines whether the user already has an active login session and whether additional authentication is required. The login page belongs to the AS/OP's trust domain. Methods may include passwords, passkeys, security keys, OTP, device-based authentication, or MFA; the OAuth/OIDC protocols do not mandate a single login method.

### Existing Sessions and SSO

If the browser already holds a valid session at the AS, the user might not need to re-enter credentials. The AS checks session expiration, assurance level, and session policy, then proceeds with the request. This is the mechanism that commonly creates an SSO experience across multiple clients trusting the same IdP.

The session at the AS is separate from the client application's session. The client receives only the OIDC/OAuth outcome after the AS processes the request; the application can then establish its own local session. Signing out of one application does not necessarily clear the IdP session or sessions in other applications.

### Requesting Fresh Login or Stronger Authentication

OIDC provides parameters enabling clients to request specific interaction/authentication behaviors from the AS:

- `prompt=login`: asks the AS to display a login step instead of relying solely on the current session, subject to OP capability and policy.
- `prompt=none`: requests processing with no user interface displayed. If login or consent is required and cannot complete silently, the OP returns an error such as `login_required` or `consent_required`.
- `prompt=consent`: asks to display consent per the OP's rules.
- `prompt=select_account`: prompts the user to select an account if supported by the OP.
- `max_age`: requires the most recent user authentication to be no older than the specified interval; the client can inspect `auth_time` in the ID token.
- `acr_values`: hints at the desired authentication assurance level or context; exact meaning depends on the OP and agreed policies.
- `login_hint`: hints at the account to improve UX; not proof of authentication and must not bypass verification.

These parameters do not force the OP to bypass security policies. If a requirement cannot be satisfied, the OP may return an error or require additional interaction. The client must handle errors per the protocol and never assume `prompt=none` authenticated the user.

### Step-Up Authentication

An application may allow a user to view ordinary data after standard login, yet require stronger authentication before changing payment details or granting admin roles. In such cases, the client can request `max_age`, `acr_values`, or suitable OIDC parameters; the AS evaluates the current session and prompts for MFA/passkey or another method if needed.

The application must verify the returned authentication result per the agreed contract, such as checking `auth_time`, `acr`, or `amr` when supported by the provider. Never assume a sensitive operation has strong authentication simply because the user logged in earlier.

## 4. Consent: What Is the User Agreeing To?

Consent is the user's decision to allow a client to access specified data or perform specified actions within the described scope. The AS may display a consent screen after authentication, though not every request requires showing one.

The AS may skip re-prompting if:

- The user previously consented for the same client and corresponding scopes, and that consent remains valid.
- The client is an organization-pre-approved internal/first-party application per policy.
- Permissions are granted via administrative policy or organizational agreement without requiring interactive consent at that time.
- The request asks for no new permissions and the provider permits continuing based on stored grants.

Conversely, the AS may need to show consent when the client requests new scopes, changes purpose, escalates access, or when policy requires user reconfirmation. Whether to display consent must be governed by explainable policy rather than merely application name or UI convenience.

### A Clear Consent Screen

Consent should help the user understand at least:

- Which application is requesting permissions? Name, publisher, and identifying details must match the verified client registration.
- What does the application want to do? Express in concrete actions and data, not just raw technical scope strings.
- Which permissions are read-only, and which permit creating/modifying/deleting or accessing sensitive data?
- In what scope do the permissions apply, such as personal profile, course list, or the entire organizational account?
- How long do permissions persist or where can they be revoked, if the system has corresponding duration/revocation policies?
- Can the user deny and safely return to the application?

Illustrative phrasing examples:

| Technical Scope | User-Friendly Consent Phrasing |
|---|---|
| `profile.read` | View your name and basic profile information |
| `courses.read` | View the list of courses your account is permitted to access |
| `files.read` | Read files you have chosen to share with the application |
| `files.write` | Create or update files within the granted scope |
| `payments.manage` | Perform payment management actions; must explain permitted operations concretely |

Scope names are examples only. The provider and API must define actual meanings, resources, and corresponding permissions. Avoid vague scopes like `full_access` when finer-grained permissions are possible.

### Consent Does Not Mean the API Skips Authorization Checks

Consent is one part of the authorization decision at the AS. The resource server must still verify the access token and check permissions for each request, each resource, and each action. For instance, a user might consent to an app reading courses, yet the API must still verify whether the user belongs to that specific class.

Consent also cannot override organizational policies, data protection laws, or administrative privileges. The AS can deny scopes even if the user tries to grant them; the resource server can deny operations if the user lacks rights on a specific object.

## 5. Workflow from Login to Consent and Returning the Authorization Code

After the AS validates the client and request, the interactive flow typically follows this sequence:

1. The AS validates the request and redirect URI.
2. The AS determines user session state; if required, shows login and performs MFA/step-up.
3. The AS identifies the client, scopes, and existing grants; checks prior consent or authorization policy.
4. If required, the AS displays consent for the user to approve or deny.
5. The AS enforces additional policies, such as narrowing scopes, requiring administrator approval, or rejecting the client.
6. If approved, the AS generates a short-lived, single-use authorization code bound to the client, redirect URI, and PKCE challenge.
7. The AS redirects the browser back to the redirect URI with the code and original `state`.
8. The client verifies state and exchanges the code at the token endpoint over the back-channel.
9. With OIDC, the client verifies the ID token and establishes an application session; the access token is used for appropriate APIs.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>U: Redirect authorization request
    U->>AS: client_id, redirect_uri, scope, state, PKCE, nonce
    AS->>AS: Validate client, redirect URI, and parameters
    AS->>U: Display login if needed
    U->>AS: Authenticate / MFA
    AS->>AS: Evaluate session and authentication policy
    AS->>AS: Check existing consent/grant
    opt New consent or reconfirmation required
        AS->>U: Display application and requested permissions
        U->>AS: Approve or deny
    end
    AS->>AS: Grant or deny authorization grant
    AS->>U: Redirect with code + state or error + state
    U->>C: Callback
    C->>C: Verify state
    C->>AS: Exchange code + code_verifier at token endpoint
    AS-->>C: ID token + access token (possibly refresh token)
    C->>C: Verify ID token and establish session
    C->>API: Send access token
    API->>API: Verify token and resource permissions
    API-->>C: API result
```

Login and consent may be skipped in some requests if a session/grant already exists and policy allows. However, the AS must still validate the client, redirect URI, scopes, and grant conditions. Skipping interactive screens does not mean skipping protocol checks.

## 6. Approval, Denial, and Error Responses

If the user approves and all other conditions are valid, the AS redirects to the callback with an authorization code and state. The client checks state and exchanges the code for tokens. The AS may grant fewer scopes than requested; the client must read the actual granted scopes in the token response and never assume all requested permissions were approved.

If the user denies, the AS may return an `access_denied` error along with state to the verified redirect URI. The client must notify the user appropriately and not attempt to exchange a code. If a request cannot complete due to a missing session or consent, OIDC may return errors such as `login_required` or `consent_required` when `prompt=none` is used.

Common errors:

| Error | Common Meaning | Client Handling |
|---|---|---|
| `invalid_request` | Missing or malformed parameter | Check the request and client configuration |
| `unauthorized_client` | Client is not permitted to use the response type/grant | Check client registration and AS policy |
| `invalid_scope` | Requested scope is invalid or disallowed | Adjust scopes to match API contract and provider |
| `access_denied` | User or policy denied the request | Display declined status; do not automatically retry to pressure approval |
| `login_required` | No suitable login session when non-interactive mode was requested | Initiate an interactive flow if appropriate |
| `consent_required` | Consent needed but request disallowed showing UI | Start an interactive request or request consent per policy |
| `interaction_required` | Additional user interaction required to complete | Switch to an interactive flow and explain to the user |

Error messages may vary by flow and provider. The client should not expose internal AS details or sensitive data; it should log a correlation ID and sanitized error code to aid investigation.

## 7. Stored Consent, Incremental Permissions, and Revocation

The AS may persist consent so users do not have to reconfirm the same permissions on every sign-in. Stored grants must be bound to the specific user, client, scopes/resources, and policy. If a client requests new permissions, the AS may display only the additional permissions rather than re-prompting for everything.

### Incremental Authorization

Applications should request permissions as features require them. For example, when a user merely signs in and views a profile, the app requests profile scopes. When the user selects an export-documents feature, the app requests file-read scopes. This minimizes upfront privileges and makes consent clearer.

Incremental authorization should avoid surprising or repeatedly interrupting users. The application should explain why permissions are needed before redirecting to the AS and request only necessary scopes. If the user denies additional permissions, the feature requiring them must stop or fall back to an unprivileged mode if available.

### Viewing and Revoking Consent

Users should have a way to see which applications hold permissions and revoke permissions no longer needed. When consent is revoked, the AS can stop issuing new tokens under that grant and revoke associated refresh tokens per policy. Previously issued access tokens may remain valid until expiration if resource servers validate JWTs locally without online status checks.

Therefore, revocation UIs should explain the effect, and systems must plan for remaining active tokens: short access token lifetimes, introspection, denylists, or appropriate revocation mechanisms. Revoking consent, logging out of an app, logging out of the IdP, and revoking tokens are related yet distinct actions.

## 8. Protecting Login and Consent Pages

Login and consent pages are high-value targets because they govern who is authenticated and which permissions are granted. The AS must secure both the protocol and the UI experience.

### Protocol and Redirect Protections

- Accept only strictly registered redirect URIs; never redirect arbitrarily based on user-supplied parameters.
- Use HTTPS for the authorization endpoint, callback, and token endpoint.
- Require Authorization Code + PKCE with `S256`; codes must be short-lived, single-use, and bound to the client/redirect URI.
- Clients generate and verify `state`; OIDC clients use `nonce` and verify ID tokens.
- Verify the selected issuer/AS when supporting multiple providers; prevent response mix-ups across authorization servers.
- Never pass access tokens, refresh tokens, client secrets, or PKCE verifiers over the front-channel.
- Rate-limit retries and prevent replay; reject stale callbacks or already-used codes.

### Login Interface Protections

- Clearly display the verified IdP domain and branding; avoid UI designs that blur client pages with IdP pages.
- Use session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` flags; rotate session IDs after authentication or privilege escalation.
- Protect forms and sensitive actions from CSRF; apply CSP and anti-clickjacking policies such as `frame-ancestors`.
- Restrict third-party scripts on login and callback pages; exclude tokens/codes from analytics.
- Avoid leaking whether an account exists in login error messages.
- Support strong authentication and secure account recovery; do not undermine MFA through weaker support channels.

### Protecting Consent Against Phishing and Over-Privilege

- Verify client name, publisher, and icon from the client registration; never let clients freely spoof misleading branding.
- Translate scopes into concrete actions/data, separating read from write permissions.
- Show appropriate warnings for sensitive permissions or broad scopes.
- Avoid prominent approval buttons paired with hidden or obstructed deny options; avoid deceptive urgency messages.
- Allow users to cancel and return to the app; record consent and timestamps per policy.
- Enforce least privilege and organizational policies even when the user clicks approve.

## 9. Special Cases During AS Interaction

### User Already Signed In via SSO

If the user already has an IdP session, the AS can process the authorization request without asking for credentials again. The AS must still validate the client, scopes, consent, assurance level, and session expiration. If the application requests a fresh login or stronger authentication, the AS may require re-interaction.

### User Has Multiple Accounts

A user may have both a personal account and an organizational account on the same provider. Where needed, the client can send `prompt=select_account` or `login_hint` to assist account selection. `login_hint` is only a hint; the AS must still authenticate. Applications should store identity links by issuer and subject rather than automatically merging accounts solely by matching email.

### Existing Consent When Scopes Increase

If a client was previously granted `profile.read` and now requests `files.write`, the AS must evaluate the new permissions. It may re-prompt consent for the added scopes or reject if the client is unauthorized. Clients should not infer that prior consent covers all future scopes.

### Non-Interactive Requests

An application can use `prompt=none` to check silently whether the current session/consent suffices without showing UI. If insufficient, the AS returns an appropriate error. The client should transition to an interactive flow when the user is active and the operation permits; avoid looping `prompt=none` continuously.

### Resources Requiring Administrator Approval

Some organizational permissions can only be approved by an administrator. An end user might sign in successfully, yet the AS still denies the scopes or reports that admin approval is required. The client must display an appropriate status and never equate successful login with granted resource access.

## 10. End-to-End Example: Learning Portal Signing In with an Organizational Account

Suppose a learning portal is an OIDC client, the organization's IdP is the OP/AS, and the courses API is the resource server.

1. A learner opens the portal and clicks "Sign in with organizational account." The client generates state, nonce, and PKCE verifier/challenge.
2. The browser redirects to the authorization endpoint with `response_type=code`, `scope=openid profile courses.read`, the registered redirect URI, and transaction-protection parameters.
3. The AS validates the client and redirect URI. If the learner has a valid SSO session, the AS may proceed; otherwise, it presents login and may require MFA.
4. The AS checks existing consent. If the learner has not granted course-read permission and policy requires consent, the AS shows the application and requested permissions.
5. The learner approves. The AS generates an authorization code bound to the client, redirect URI, and PKCE challenge.
6. The AS redirects to the callback with the code and state. The client verifies state and sends the code and verifier to the token endpoint.
7. The client receives the ID token and access token, verifies the ID token, and creates a learning portal session.
8. When opening the course list, the portal uses the access token to call the API. The API verifies the token, scopes, and the learner's permissions for each course.
9. When the learner uses a new feature requiring extra permissions, the portal initiates a new authorization request with the relevant scopes, and the AS may prompt for incremental consent.

In this workflow, the AS authenticates the learner and manages consent; the client verifies the OIDC result and creates its own session; the API enforces permissions on data. Success in one step does not replace the responsibilities of the remaining components.

## 11. Common Design Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Application collects IdP passwords itself | Increases credential exposure, loses centralized SSO/MFA benefits | Redirect users to the AS authorization endpoint |
| Failing to strictly validate `redirect_uri` | Codes can be sent to unintended endpoints | Allow only registered URIs and check before redirecting |
| Treating login as consent to all permissions | Client may obtain excessive privileges | Separate authentication from consent and enforce scopes/policy |
| Showing unexplained technical scopes | Users do not understand what data/actions they are granting | Use concrete permission descriptions, separating read/write |
| Always skipping consent | Users cannot tell which apps hold permissions | Skip only under first-party/pre-approved policies or valid grants |
| Requesting overly broad scopes upfront | Expands impact if tokens leak and clutters consent | Use incremental authorization and least privilege |
| Trusting `login_hint` as verified identity | Can attach the wrong account | Use only as a hint; verify outcomes returned by the AS |
| Treating `prompt=none` errors as success | App creates a session without valid authentication | Handle `login_required`, `consent_required`, and `interaction_required` |
| Omitting state/nonce checks | Vulnerable to CSRF, login CSRF, or ID token replay | Generate distinct values and verify per transaction |
| Using ID tokens to call APIs | Confuses token audience and purpose | APIs must accept only suitable access tokens |
| Treating consent as final authorization | API may expose resources not belonging to the user | Resource server enforces scopes and object-level permissions |

## 12. Checklist When Integrating with an Authorization Server

- Does the client registration have the right client type, redirect URIs, response types, grants, and authentication method?
- Does the authorization request include `state`, PKCE `S256`, and `nonce` when using OIDC?
- Does the AS authenticate users through its own trusted interface and domain?
- Are SSO session, MFA, step-up, `prompt`, and `max_age` policies properly understood?
- Does consent clearly state the client, publisher, scopes, data, and requested actions?
- Are consent-skip rules restricted to appropriate grants/policies?
- Can users deny, review, and revoke consent?
- Does the callback verify state, code, and errors; is the code exchanged once with the verifier?
- Is the ID token fully verified; is the access token sent to the right API and audience?
- Do the AS session and application session have distinct lifetimes, logout flows, and revocation designs?
- Do logs strip codes, tokens, cookies, secrets, and credentials?
- Have denied consent, expired sessions, MFA, `prompt=none`, new scopes, and provider errors been tested?

## 13. Standards Worth Referencing

- **OAuth 2.0 – RFC 6749:** authorization endpoint, resource owner authorization, and Authorization Code Grant.
- **OpenID Connect Core 1.0:** authentication request, `prompt`, `max_age`, `nonce`, ID token, and login validation.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** security recommendations for authorization requests, redirects, codes, and tokens.
- **Proof Key for Code Exchange – RFC 7636:** PKCE protection for authorization codes.
- **OAuth 2.0 Authorization Server Metadata – RFC 8414:** metadata and endpoints of authorization servers.

UI details, consent policies, MFA methods, grant lifetimes, and revocation mechanics depend on the provider and organizational regulations. When implementing, verify the AS documentation, align scope semantics with APIs, and test approval, denial, existing SSO sessions, re-authentication requirements, and uncompletable consent scenarios.
