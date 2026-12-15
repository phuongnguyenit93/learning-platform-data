# What Is OpenID Connect

## 1. OIDC Adds User Identification Capabilities to OAuth

**OpenID Connect**, abbreviated **OIDC**, is a user identification protocol built on top of OAuth 2.0. OIDC allows an application to verify a user's identity based on authentication performed by an identity provider, while also receiving permitted profile information.

For example, a project management portal allows employees to choose "Sign in with company account". The user authenticates at the company identity system. The project portal receives the result via OIDC, verifies that result, and then links it to the user's account in the application.

The application does not need to receive the company password in this sign-in flow. Nevertheless, the application remains responsible for validating the evidence, managing sessions, and deciding access rights to its own features and data.

The key distinction is that OIDC standardizes how an application receives and processes authentication results. It is not merely an ad-hoc convention like "call a profile API and take the email as the signed-in user". The OpenID Foundation describes OIDC as an identity layer on top of OAuth 2.0, enabling clients to verify the identity of the user based on authentication performed by an Authorization Server. [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).

## 2. OAuth 2.0 and OIDC Answer Different Questions

OAuth 2.0 provides an authorization framework for a client to access protected resources. OIDC uses that foundation to add a user authentication transaction with a well-defined result.

| Aspect | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Focus | Which resources a client may access under granted permissions | Client identifies a user based on OP authentication |
| Prominent result artifact | Access token | ID Token, along with related OAuth artifacts depending on the flow |
| Result consumer | Resource Server receiving the access token | RP verifying the ID Token |
| Example | Application is allowed to read a calendar within granted scope | Application knows which identity just signed in |
| Business authorization | Still requires policies at the resource | Still requires policies at the application and resource |

A pure OAuth flow does not automatically become OIDC just because an access token is formatted as a JWT or contains a `sub` field. That token may have been issued for an API, not as proof of sign-in for a client.

Conversely, OIDC does not replace all of OAuth. An application can use OIDC to sign in and use the received access token to call UserInfo or an API within its granted permissions. Each artifact's purpose must be distinguished rather than calling all of them "login tokens".

## 3. Participating Parties

### 3.1. End-User

The End-User is the human being authenticated who wants to use the application. They may be an employee, customer, or partner user, depending on the identity management model.

Having an account at an identity provider does not mean that person is allowed to join every application that trusts that provider. Organizational scope, tenant, and eligibility conditions still need to be controlled.

### 3.2. OpenID Provider — OP

The OP is the party providing OIDC functionality, performing or relying on user authentication and issuing ID Tokens. In a general federation context, the OP fulfills the role of an identity provider — IdP.

OIDC does not mandate that all users authenticate with the same method. The OP may use passwords, passwordless methods, MFA, or other supported mechanisms according to policy. Therefore, merely knowing "signed in with OIDC" is not enough to conclude that MFA or a specific assurance level was just satisfied.

### 3.3. Relying Party — RP

The RP is the application that uses OIDC to identify the user. In protocol terms, the RP is also an OAuth client. It initiates the request, processes the response, verifies the ID Token, and manages the application's account and session.

A backend-equipped web application, a mobile app, and an SPA can all participate in OIDC, but their ability to keep secrets, how they store state, and their token protection models differ. Do not copy a single client design verbatim across all application types.

### 3.4. Resource Server

The Resource Server is the API that receives access tokens to decide whether operations on resources are allowed. It may belong to the same product as the RP or be a different service.

For example, the project portal is the RP when signing in a user; the tasks API is the Resource Server when receiving an access token to read tasks. Both roles must apply their own proper evidence and validation rules.

## 4. What Is an ID Token?

An **ID Token** is an artifact carrying claims about the authentication event and the user's identity, intended for the client to identify that user. In OIDC, it is formatted as a JWT and protected as defined in the protocol and active configuration.

An illustrative ID Token payload might be:

```json
{
  "iss": "https://login.company.example",
  "sub": "opaque-subject-4261",
  "aud": "project-portal-client",
  "iat": 1800000000,
  "exp": 1800000300,
  "nonce": "transaction-specific-example"
}
```

This is only illustrative payload data, not a complete token usable for sign-in. The timestamps are example values in seconds since the Unix epoch; the illustrative nonce string is not a pattern for random values used in practice.

The fields in the example express different questions:

- `iss`: which party issued the result?
- `sub`: which subject was identified by the issuer?
- `aud`: which client is the result intended for?
- `iat`: when was the token issued?
- `exp`: until when is the token no longer accepted under expiration conditions?
- `nonce`: is the result bound to the value the RP sent for the corresponding transaction?

Additional claims may appear depending on the request and configuration. Do not assume every ID Token contains an email, name, department, or role. A valid ID Token also does not by itself assert that the user is an active employee or has application administrator rights.

Being able to read JSON does not mean the token has been verified. Base64url decoding only reveals the contents; the data is not yet trustworthy before completing the relevant protocol and cryptographic checks.

## 5. Distinguishing Three Types of Tokens

| Artifact | What is it used for? | Where is it sent? | What should it not be confused with? |
|---|---|---|---|
| ID Token | Provides user identification result to the RP | The designated client in the OIDC context | Do not use as a ticket to call any API |
| Access token | Grants access to resources under granted permissions | Appropriate Resource Server, such as UserInfo or business API | Do not assume by default it is proof of client sign-in |
| Refresh token | Requests a new access token under Authorization Server conditions | Token endpoint | Do not send to a business API to access data |

Not every transaction includes a refresh token. Its issuance and use depend on the client type, granted permissions, and provider policy.

An access token can be an opaque string or a JWT depending on the system. A client should not rely on parsing the access token payload itself as an identity contract if the protocol does not specify that.

For example, an ID Token with audience `project-portal-client` serves the project portal. The tasks API should not accept it in place of an access token intended for the API. Even if both tokens are signed by the same issuer, they still have different purposes and acceptance conditions.

A refresh token also does not prove the user has just re-authenticated. Obtaining a new token may merely rely on a previously granted authorization; the time a token is issued must be distinguished from the time the user actually authenticated.

## 6. Scopes, Claims, and UserInfo

### 6.1. The `openid` Scope

In an OIDC request, the `openid` scope indicates that the client is requesting OpenID Connect behavior. An illustrative request might use:

```text
scope=openid profile email
```

`profile` and `email` are scopes used to request the corresponding groups of profile information. They are not application roles: requesting the `email` scope does not grant permission to read a mailbox, and the `profile` scope does not grant permission to edit HR profiles.

An application should request only the information it needs. A portal that only needs to identify a subject does not necessarily need an address, phone number, or date of birth.

### 6.2. Claims Are Not Always Returned in Full

A **Claim** is a piece of information asserted by the issuer about the subject or context. Display name and email are profile claims; issuer, subject, and timestamps are parts that serve identification or protocol processing.

The information actually returned depends on the request, available data, policy, and sharing consent. Do not design an application assuming that sending `profile email` guarantees every desired field will be present or always immediately up to date.

If an attribute is a mandatory condition to use the application, define the authoritative source and how to handle missing data. Do not fill in high-privilege defaults or merge accounts just to bypass missing data.

### 6.3. UserInfo

UserInfo is a protected endpoint that allows a client to retrieve permitted user information using an appropriate access token. It is not a directory API that allows picking any arbitrary person by email.

When using UserInfo results alongside an ID Token, the client must verify that `sub` matches the subject in the ID Token before using those attributes. Requesting a scope also does not guarantee that every requested claim will be returned. [OpenID Connect Core — UserInfo Response](https://openid.net/specs/openid-connect-core-1_0.html#UserInfoResponse).

For example, do not take an email from a UserInfo response of another transaction and attach it to the identity that just signed in merely because both responses are validly formatted.

## 7. A Sign-In Flow with Authorization Code and PKCE

Consider a web application with a backend. A design may use the Authorization Code Flow with PKCE to protect code exchange. The main steps include:

1. The RP initiates the transaction, stores context, and generates the required protective values.
2. The browser is redirected to the OP's authorization endpoint with the OIDC request.
3. The OP authenticates the user or evaluates an existing session, while applying relevant policies and sharing consent.
4. The OP returns an authorization code to the registered redirect URI, along with transaction response parameters.
5. The RP verifies that the response belongs to a pending transaction and the right provider.
6. The backend exchanges the code at the token endpoint, using PKCE and an appropriate client authentication mechanism if applicable.
7. The RP verifies the ID Token, fetches UserInfo if needed, and then maps the identity.
8. If the account is eligible, the RP creates an application session and enforces authorization during use.

```mermaid
sequenceDiagram
    participant U as Browser
    participant R as RP Backend
    participant O as OpenID Provider
    U->>R: Start sign-in
    R->>R: Store transaction context
    R-->>U: Redirect to authorization endpoint
    U->>O: OIDC request
    O->>O: Authenticate and apply policy
    O-->>U: Redirect back to RP with code
    U->>R: Response at callback
    R->>R: Validate transaction
    R->>O: Exchange code at token endpoint
    O-->>R: ID Token and related tokens
    R->>R: Verify, map, and check account
    R-->>U: Establish application session
```

Some parameters that may appear in an illustrative request:

```text
response_type=code
client_id=project-portal-client
redirect_uri=https://portal.company.example/oidc/callback
scope=openid profile
state=<transaction-bound-value>
nonce=<transaction-specific-value>
code_challenge=<value-computed-from-verifier>
code_challenge_method=S256
```

This is a parameter list for reading comprehension, not an encoded URL or implementation code. `state`, `nonce`, and PKCE have related roles but do not fully replace one another; protections must fit the client model and be properly handled by the library.

RFC 9700 provides guidance against CSRF, authorization code abuse, and redirect flow issues. Public clients must use PKCE within the specified scope; PKCE is also recommended for confidential clients. Having a secret on the backend is not a reason to skip transaction checks. [RFC 9700 — Authorization Code Grant](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

## 8. What the RP Needs to Verify

An RP should not hand-roll a JWT parser and call it OIDC login. Use a protocol-supporting library and properly configure the issuer, client, keys, algorithms, and transaction bindings.

In a typical signed ID Token configuration, representative checks include integrity, expected issuer, audience containing the exact `client_id`, valid timestamps, and matching nonce if sent. Additional claims or authentication context requirements must be handled according to the active profile and policy. This is guidance, not a replacement for the full standard rules. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

For example, an ID Token issued by the right OP but intended for the HR application is not a valid sign-in result for the project portal. A valid signature does not eliminate the requirement to check the audience.

The RP also needs to protect the callback receiver, restrict post-login redirect paths, and not reuse a completed transaction to create a new session from the same response. When multiple OPs exist, it must know which OP was selected for the transaction, rather than choosing an exchange endpoint from untrusted data.

If a mandatory check fails, do not proceed to create a session using the parsed claims. Operators need to see an appropriate reason to troubleshoot, but tokens, cookies, and client secrets should not be logged in full.

## 9. From OIDC Identity to Application Account

### 9.1. Use Identifiers in the Right Context

Applications typically maintain a link between the federated identity and an internal account:

```text
(issuer, subject) → localAccountId

(https://login.company.example, opaque-subject-4261)
    → account-60382
```

Do not drop the issuer and treat the subject string as a global identifier. Different providers can use the same string for two different subjects. Some identifier issuance modes may also provide different values for the same user across clients, so do not automatically equate `sub` across all applications.

Email and display name are profile data that can change. They should not be the sole evidence to automatically link into an existing account that holds permissions or data. Adding a new sign-in method requires a process proving control or authoritative administration.

### 9.2. Check Onboarding Eligibility and Authorization

After identifying the subject, the RP needs to check whether the internal account is active, whether the user belongs to an accepted organization, and whether they have been granted access to the application. An account that authenticates validly at the OP can still be rejected by the application.

If accounts are created on first sign-in, clearly define creation conditions and default permissions. Do not turn every user of a public OP or every tenant of a platform into an implicit member of an enterprise application.

Group or role claims are only inputs when accepted under a specific policy. Do not let an `admin` value from an unauthorized source automatically map to internal administrative privileges. APIs and features must still check permissions on resources on every request.

## 10. Discovery, Client Registration, and Keys

An OP can provide metadata so clients learn the issuer, authorization endpoint, token endpoint, key source, and supported capabilities. Discovery reduces configuring each address individually, but it does not replace the application's trust decision.

The RP needs to start from an allowed issuer or trust establishment mechanism. Do not automatically fetch and trust configuration from an arbitrary URL supplied by a user or an unverified token.

Client registration defines the application, redirect URIs, and related mechanisms. `client_id` is an identifier, not a secret. If a client secret or private key is used for client authentication, it must be stored in an appropriate place; code running in a browser cannot hold a shared secret the way a backend can.

The public key used for verification is not the private key used for signing. The RP needs the ability to receive updates when the OP rotates keys, manage caching, and handle errors. Do not skip verification when encountering an unknown `kid` or when keys cannot be fetched; and do not trust arbitrary key URLs appearing inside a token.

Test and production environments should have distinct configurations to avoid accidentally accepting the wrong results. For multi-tenant applications, the decision to accept an issuer or organization must accompany tenant-scoped mapping and authorization rules.

## 11. OIDC, SSO, and Session Lifecycle

OIDC can help implement SSO. When a user opens a second application, the OP can use an existing valid session to provide a result for that application without requiring credentials to be re-entered. The second application still has its own transaction and verification step.

OIDC does not mean every application shares a single cookie or that every session expires together. The session at the OP, the session at the RP, and token lifetimes must be understood and managed separately.

If an application requires fresh authentication for a sensitive operation, it must request and evaluate appropriate evidence of freshness or context. A newly issued token does not by itself prove a fresh user authentication just occurred. Similarly, do not assume a universal MFA scope always carries the same meaning across every OP.

Signing out of an application also does not automatically end all sessions at the OP and other applications. Coordinated sign-out requires protocol capabilities, configuration, and corresponding handling; do not merely delete one cookie and declare the user signed out everywhere.

When a user leaves the company or loses access, the application also needs to handle accounts, assignments, sessions, and other access paths. OIDC serves federated sign-in; it does not replace provisioning, deprovisioning, reconciliation, and permission auditing.

## 12. Misconceptions to Avoid

**Having an OAuth access token means we know for sure who is signing in?**

Do not infer that. A dedicated identification protocol and purpose-built evidence are required. OIDC provides that part with an explicit processing contract, rather than relying only on token shape.

**Can an ID Token be sent to any API because it is signed?**

No. It is intended for the client in the authentication context. An API needs the token type and acceptance conditions appropriate for its Resource Server role.

**Does sending the `email` scope guarantee always receiving an email?**

No. Actual information also depends on available data and sharing policies. Applications must intentionally handle missing attributes and not use email as the sole basis for linking sensitive accounts.

**If a user authenticates successfully at the OP, must the application grant access?**

No. The RP still decides onboarding eligibility, account status, and permissions. Authentication and authorization are separate steps.

**Is using a JWT library equivalent to completing OIDC integration?**

Not yet. Protocol requests and responses, transactions, trust configuration, token validation, account linking, and sessions all need handling. A JWT library may be one component, but it does not represent the entire flow.

OIDC creates a consistent way for applications to rely on an OP's authentication result. Its value is preserved when applications properly distinguish token types, validate transactions accurately, and connect the authenticated identity to their own access policies.
