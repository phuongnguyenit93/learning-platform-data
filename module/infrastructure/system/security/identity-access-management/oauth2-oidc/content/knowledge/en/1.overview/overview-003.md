# Why Not to Share User Passwords with Third-Party Applications

## Lesson Objectives

After this lesson, learners will be able to explain why an application should not ask for the password of an account belonging to another service; distinguish signing in from granting data access permissions; describe how OAuth 2.0 and OpenID Connect (OIDC) enable users to grant access without disclosing passwords; and identify what to check when connecting a third-party application.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. This module builds identity security and access management knowledge: distinguishing OAuth 2.0 for authorization from OIDC for authentication, exploring authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh and revocation, as well as defenses when implementing for web, mobile, and services. The concepts in this lesson apply at the system and protocol level, independent of any specific programming language or framework.

## Scenario: An Application Wants to Read Data from Your Account

Imagine you use a scheduling application to view events in an online calendar. The application asks you to enter the email address and password of your calendar account into a form provided by the application itself.

When you do that, you have handed over your login credentials to another party. The application might store the password, write it to logs, send it to another server, or expose it if the system is compromised. You also cannot easily restrict the application to reading only the calendar: if the password grants access to email, files, or other personal information, the application could gain broader access than initially needed.

A safer design is for the application to redirect you to the official sign-in page of the account provider. You authenticate directly there. After you review and approve the requested permissions, the provider sends back to the application an authorization code or token with a defined scope and purpose. The application receives the permissions it needs without receiving your password.

This is the core idea of delegated authorization: the resource owner allows an application to perform certain limited actions on their behalf, while keeping primary credentials under the control of the identity provider.

## Why Sharing Passwords Creates Risks

### 1. Passwords Grant Overly Broad Permissions

Passwords are typically used to unlock an entire account, not designed to represent a narrow permission like “read-only event list”. When a third party holds the password, the permissions that party can exercise are typically close to those of the user themselves within the account.

For example, an application only needs to read a calendar but is given the password to an account that also holds email and file storage. If the application or its servers are compromised, attackers can attempt to access other data the account permits. Restricting permissions to actual needs becomes difficult.

### 2. Passwords Can Be Stored or Spread

A third-party application might store passwords in a database, configuration files, error logs, incident tracking systems, or backups. Employees or other services in the system might also inadvertently access that data. A vulnerability in the third-party application can therefore expose the credentials of the primary account.

Even if developers claim they do not store passwords, users typically have no independent way to verify the entire data path. Having to trust another party to handle a primary password securely significantly expands the trust boundary.

### 3. Passwords Are Hard to Revoke Per Application

Suppose you stop using the scheduling application. If the application previously knew your password, you might have to change the password on your primary account to ensure the application cannot continue using the old credentials. Changing the password affects other devices and applications, and you may still need to check and terminate existing signed-in sessions.

With permissions granted individually to each application, you can revoke the scheduling application's permissions from the provider's connection management page. Other applications can continue operating under their own permissions. Token and session revocation capabilities depend on how the provider implements them, but a per-application grant model creates clearer control points.

### 4. Passwords Weaken Authentication Mechanisms

When third-party applications collect passwords, users struggle to tell whether they are entering their password on the legitimate sign-in page or a spoofed page. This is a pattern that can be exploited in phishing attacks.

Sharing passwords can also complicate mechanisms such as multi-factor authentication (MFA), passkeys, anomalous sign-in detection, and device-based sign-in policies. The identity provider no longer retains full control over the point where users enter credentials if third parties build their own sign-in forms.

### 5. Passwords May Be Reused Across Multiple Services

Some users reuse passwords across multiple sites. If a third-party application leaks a password, attackers can attempt to use those same credentials on other services. This is the risk of credential stuffing. A primary account's password can therefore cause consequences extending beyond a single integration.

## How Do OAuth 2.0 and OpenID Connect Solve the Problem?

OAuth 2.0 is an authorization framework. It allows a client application (client) to receive limited access to protected resources, typically via an access token. OAuth 2.0 itself is not a user authentication protocol and does not define that an access token always indicates the user's identity.

OpenID Connect builds on OAuth 2.0 to add an authentication layer. When a client needs to know who the signed-in user is, OIDC can provide an ID token containing claims about the authentication session and subject. Therefore:

- **OAuth 2.0 answers:** what is the application allowed to do with resources?
- **OpenID Connect answers:** who is the authenticated user, in the context of which client?

The two purposes are related but not interchangeable. An access token should not be used as proof of identity for the client, nor should an ID token be sent to an API as if it were an access token.

### Participating Components

| Component | Role |
|---|---|
| Resource owner | The user who owns the data or has the authority to decide on granting permissions. |
| Client | The application wanting to access resources on behalf of the user. |
| Authorization server | The server that authenticates the user, processes authorization requests, and issues codes or tokens. In an OIDC system, this is typically the OpenID Provider (OP). |
| Resource server | The API or service that stores resources and verifies access tokens before allowing access. |
| User agent | The browser or interactive agent the user uses to sign in and approve permissions. |

In practice, the authorization server and resource server may be operated by the same provider or be separate systems.

## Typical Connection Flow: Authorization Code with PKCE

For modern web applications and mobile applications, a common choice is the Authorization Code Flow combined with Proof Key for Code Exchange (PKCE). This flow enables the client to obtain tokens without collecting the user's password. PKCE is especially important for public clients, such as mobile applications or applications running in a browser, where a client secret cannot be reliably kept secret.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Application (Client)
    participant AS as Authorization Server / OP
    participant API as Resource Server
    U->>C: Choose to connect account
    C->>C: Generate code_verifier and code_challenge
    C->>AS: Redirect authorize request, scope, state, code_challenge
    AS->>U: Display official sign-in page
    U->>AS: Authenticate (may use MFA/passkey)
    AS->>U: Display requested permissions (consent)
    U->>AS: Approve or deny
    AS->>C: Redirect to redirect_uri with authorization code and state
    C->>AS: Exchange code with code_verifier at token endpoint
    AS->>C: Return access token and, when using OIDC, ID token
    C->>API: Call API using access token
    API->>C: Return allowed data
```

Key steps:

1. **Client initiates the request.** The application generates a random `code_verifier` of sufficient length according to the PKCE specification, then computes `code_challenge` (usually using the `S256` method). The application also generates an unpredictable `state` value to bind the response to the initiated request.
2. **User is redirected to the authorization server.** The request typically includes `client_id`, `redirect_uri`, `response_type=code`, `scope`, `state`, and PKCE parameters. If using OIDC, the request includes the `openid` scope and usually `nonce`.
3. **User signs in at the provider.** Passwords, passkeys, or other authentication factors are entered on the provider's trusted page. The client does not receive these credentials.
4. **User reviews and decides on consent.** The authorization server may display the application name and requested permissions, such as reading the calendar or viewing profile information. The user can approve or deny according to the provider's policy.
5. **Authorization server returns an authorization code.** The browser is redirected to the registered `redirect_uri` with the authorization code and `state`. The client must check that `state` matches the initial request. The authorization code has a short lifetime, is single-use, and is bound to the client and redirect URI according to protocol rules.
6. **Client exchanges the code for tokens.** The client sends the authorization code and `code_verifier` to the token endpoint. The authorization server verifies PKCE: the verifier must match the challenge received in the first step. This makes it difficult for an attacker who only intercepts the authorization code to exchange it for tokens on their own.
7. **Client uses the granted permissions.** The client sends the access token to the resource server as required by the API. The resource server verifies the token and checks permissions before returning data.

In OIDC, `nonce` is generated by the client and sent in the authentication request. The client needs to check the nonce in the ID token to bind the token to the initial sign-in request and reduce the risk of replaying tokens in the wrong context. `state` and `nonce` serve related but different purposes: `state` binds the OAuth response to the browser transaction; `nonce` binds the ID token to the OIDC request.

## Scopes and Tokens: Limited Permissions Instead of Passwords

### Scopes Express Permission Boundaries

`scope` indicates what types of permissions the client is requesting. Illustrative example:

```text
openid profile calendar.read
```

In this example, `openid` requests an OIDC flow; `profile` requests certain profile information as defined by the provider; `calendar.read` is an example scope defined by the calendar API to read calendar data. Specific scope names and meanings depend on the system.

Clients should request the minimum permissions needed for the feature being provided. If only displaying events is needed, the application should not request permission to modify or delete the calendar. The provider may grant fewer permissions than initially requested, so the client and API must properly handle the permissions actually granted.

### Distinguishing Access Tokens and ID Tokens

| Token | Purpose | Primary consumer | Points to note |
|---|---|---|---|
| Access token | Allows calling the resource server within the granted scope. | Client sends to API; API verifies token. | Audience must match the API; permissions and expiration must be verified. Can be an opaque token or JWT. |
| ID token | Carries information about the user authentication result for the client in OIDC. | Client receives and verifies. | `aud` must include the client ID; verify signature, issuer, expiration, and nonce when present. Do not use an ID token instead of an access token to call APIs. |
| Refresh token | Allows the client to request a new access token per authorization server policy. | Client sends to the token endpoint. | Usually has a longer lifecycle than access tokens; needs strict protection, can apply rotation and reuse detection. |

Access tokens are typically bearer tokens: anyone who obtains the token can attempt to use it within the scope and lifetime permitted by the token, unless the system applies a sender-constrained mechanism. Therefore, tokens are also sensitive data. OAuth does not eliminate the need to protect secrets; it replaces sharing primary account passwords with issuing and managing limited authorization credentials.

## Consent, Sessions, and Revoking Permissions

Consent is the user's decision allowing a client to access certain resources or perform certain actions. The consent interface should clearly state which application is requesting which permissions, the intended purpose, and the level of access. Users should be able to deny if the requested permissions exceed the features they want to use.

After being granted permissions, the client can maintain its own session so the user can continue using the application. The client's sign-in session, the sign-in session at the identity provider, and token lifetimes are distinct concepts. Signing out of an application does not necessarily end the session at the provider; conversely, ending the session at the provider does not guarantee that all sessions or tokens at other services are immediately invalidated. Systems must clearly define sign-out and single logout behaviors if supported.

When a user disconnects an application, the provider may support revoking grants or tokens through the account management interface or revocation endpoint. Clients also need to delete stored tokens when the user disconnects or signs out according to application policy. With refresh token rotation, each refresh may issue a new refresh token and invalidate the old one; detecting that an old token was reused can result in revoking the entire related token family.

Revoking permissions prevents continued use of authorization credentials via the provider's mechanisms, but cannot automatically delete data the application already read or copied previously. Users still need to review the application's data retention and deletion policies.

## Important Safeguards

- **Only enter login credentials on trusted authentication pages.** Check the domain name and HTTPS connection. Be wary of applications asking you to enter the password of another service directly into their own form.
- **Use the Authorization Code Flow with PKCE.** Do not rely on flows passing user passwords to applications. The Resource Owner Password Credentials grant (often called the password grant) is unsuitable for modern sign-in design and is not recommended for new systems.
- **Validate redirect URIs strictly.** The authorization server only sends responses to matching registered URIs; clients must not use redirect URIs supplied arbitrarily from untrusted input.
- **Verify `state`, PKCE, and `nonce`.** Verify `state` when receiving the response; complete code exchange with the right verifier; verify `nonce` in the ID token when using OIDC.
- **Verify tokens in the right context.** For JWTs, verify the signature using trusted keys, `iss`, `aud`, `exp`, and required claims. Only accept explicitly configured algorithms and issuers. For opaque tokens, the resource server can use introspection or a verification mechanism provided by the authorization server. Do not just decode a JWT and trust its claims.
- **Protect tokens in storage and transit.** Use HTTPS; avoid placing tokens in URLs, logs, error messages, or analytics data. Store tokens in locations suited to the platform and threat model. On the web, session cookies should be designed with appropriate protective attributes such as `Secure`, `HttpOnly`, and `SameSite`; avoid storing long-lived tokens where untrusted JavaScript can read them. On mobile, use OS-provided secure storage when appropriate.
- **Limit permissions and lifetimes.** Request minimal scopes, set reasonable access token lifetimes, manage refresh tokens carefully, and revoke when there are signs of compromise or when the user disconnects.
- **Protect the client and sessions.** Use CSRF defenses suited to the application model, manage cookies and sessions securely, rotate client credentials when needed, and do not embed client secrets in mobile apps or public browser-executed code.
- **Monitor and respond.** Record grant, refresh, and revocation events at an appropriate level without logging tokens or passwords. Detect anomalous token usage and maintain procedures for revocation, notification, and investigation.

## Applying by Application Type

| Application type | Common implementation approach | Points to note |
|---|---|---|
| Web with backend | Backend orchestrates the Authorization Code Flow; browser is redirected to the authorization server; backend exchanges the code and manages sessions. | Protect session cookies, CSRF, redirect URIs, and tokens on the server side. Do not place sensitive tokens in URLs or logs. |
| Single-page application (SPA) | Uses Authorization Code Flow with PKCE via the browser. | Browser-side code is a public client; cannot keep a client secret safe. Reduce the chance of tokens being stolen by malicious JavaScript by limiting storage locations and lifetimes. |
| Mobile application | Uses the system browser for sign-in and Authorization Code Flow with PKCE. | Avoid collecting passwords in custom-built login screens or untrusted embedded webviews. Register and validate application redirect URIs carefully. |
| Background service-to-service | When no direct user is involved, the client credentials model may be used if suited to the trust relationship and API policy. | These are permissions of the application/service, not permissions delegated on behalf of a user. Protect workload credentials and limit audience and scopes. |

OAuth 2.0 provides multiple grant types for different contexts. Do not choose a flow just because it is easy to implement; evaluate the client type, user presence, ability to protect secrets, and current security guidance from the provider. For user sign-in in web and mobile, the Authorization Code Flow with PKCE is the standard choice.

## Example: Connecting a Calendar-Reading Application

Suppose Calendar App A only needs to display upcoming events from Account B.

**Risky approach:** A displays a form asking for B's email and password. A receives the password and can sign in as the user, and the user cannot easily know what A has stored or what other data A might access.

**OAuth 2.0/OIDC approach:** A redirects the user to provider B. The user signs in on B's page, reviews the calendar read permission request, and approves. A receives an authorization code, exchanges the code with PKCE to obtain an access token with the calendar read scope; if OIDC authentication is needed, A also receives and verifies an ID token. When calling the calendar API, A sends the access token. The user can go to B's connected apps management section to revoke A's permissions.

As a result, A has the permissions to serve the granted feature without knowing B's password. If A is compromised, the blast radius from the token can be constrained by scope, audience, and expiration. The user also has a separate connection grant to manage and revoke.

## Common Misconceptions

**“Having an access token means the application knows for sure who the user is.”** Incorrect. Access tokens are intended for the resource server and may not contain user identity in a way the client can rely upon. When user authentication is needed, use OIDC and verify the ID token per the rules.

**“Using OAuth means there are no more secrets to protect.”** Incorrect. Authorization codes, access tokens, refresh tokens, session cookies, and client keys all need to be protected. OAuth changes how permissions are granted and limited; it does not make tokens harmless.

**“Once the user clicks agree, the application can request any permission.”** Incorrect. Consent must be tied to specific scopes, and applications should only request necessary permissions. Users need sufficiently clear information to make decisions.

**“Revoking permissions will delete data the application has already retrieved.”** Incorrect. Revocation can prevent future access using the grant or token, but data copied previously needs to be handled under separate data retention and deletion policies.

**“Just checking the JWT signature is enough.”** Incorrect. A valid signature does not mean the token is intended for the right API or the right client. Issuer, audience, expiration, allowed algorithms, and claims must be checked according to the usage context.

## Self-Check

1. Why does entering an email account password into a third-party calendar app create greater risk than granting a read-only calendar scope?
2. How do OAuth 2.0 and OpenID Connect differ in their objectives? When does a client need an ID token?
3. How does PKCE protect the authorization code exchange step?
4. Why should an access token not be treated as proof of identity authentication for the client?
5. When a user revokes an application's permissions, what can stop, and what does not automatically disappear?

When evaluating an integration, check whether users are redirected to the right provider to sign in, which scopes the application requests, whether the flow has PKCE and full response verification, how tokens are protected, and where users can view or revoke granted permissions. If an application asks you to hand over your password for another service directly to it, stop and verify with the service provider before proceeding.
