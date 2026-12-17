# `openid`, `profile`, `email`, and `offline_access` Scopes

## Lesson Objectives

After this lesson, learners can explain what scopes are in OAuth 2.0 and OIDC; distinguish the meanings of `openid`, `profile`, `email`, and `offline_access`; identify which claims may be requested or returned; understand consent and least privilege; and know how to handle safely when a provider does not grant all scopes or claims that the application expects.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module focuses on identity security and access management: distinguishing OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication; exploring authorization code, PKCE, scopes, access tokens, and ID tokens; handling token verification, session management, consent, refresh, and revocation; as well as defenses for web, mobile, and service applications. The content is at the protocol and general security architecture level, independent of any programming language or framework.

## What Does Scope Represent?

In OAuth 2.0, **scope** consists of space-delimited values in the `scope` parameter of an authorization request or token request. Scope describes the permissions that a client requests for resources or actions. The authorization server decides which permissions are granted based on client registration, consent, policies, and system capabilities.

Scope is a permission name defined by the protocol or provider; it is not automatically a list of claims, nor is it a token. For example, `calendar.read` may be a custom scope of a calendar API, while `openid` and `profile` are scopes defined by OIDC. The resource server must check the access token and granted permissions before returning data.

Scopes are commonly passed in an authorization request:

```http
GET /authorize?response_type=code
    &client_id=calendar-web
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20email%20calendar.read
    &state=RANDOM_STATE
    &nonce=RANDOM_NONCE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

This example requests OIDC via `openid`, profile information via `profile`, email address via `email`, and calendar read permission defined by the API via `calendar.read`. The domain names and values in the example are illustrative only. A client should not request all scopes merely because the provider supports them.

Scopes are typically case-sensitive and separated by one or more spaces according to protocol syntax. Clients should use the exact scope names published by the provider or API. A requested scope does not guarantee it will be granted; the server may reject the request, require consent, or grant a smaller set of permissions according to policy.

## `openid` Scope: Requesting OIDC Authentication

`openid` is a special and mandatory scope in an OIDC authentication request. When an authorization request contains this scope, the client is requesting an OpenID Connect flow, in which the authorization server acts as an OpenID Provider (OP) and can issue an ID token after authenticating the user.

Without `openid`, a normal authorization request can still be OAuth 2.0 to request API access permissions, but it is not an OIDC authentication request. Therefore, `openid` is the signal distinguishing an OIDC authentication intent from merely requesting authorization permissions.

The ID token contains authentication claims per OIDC, where `iss` identifies the issuer, `sub` identifies the subject at the issuer, `aud` indicates the client receiving the token, and time claims such as `exp` and `iat` appear. The client must verify the signature and mandatory claims per OIDC before using the ID token. Simply seeing the `openid` scope in the request or response does not replace verifying the ID token.

`sub` is the user identifier within the scope of the issuer. Applications should use the issuer and subject pair to identify external accounts, rather than relying on an email address or display name that may change. Under certain provider configurations, the subject may be a pairwise subject—a value that differs across clients to limit linking the same user's activity across multiple applications.

## `profile` Scope: Requesting Profile Claims

The `profile` scope in OIDC requests access to standard user profile claims. Common claims include:

| Claim | Meaning |
|---|---|
| `name` | User's full display name. |
| `given_name` | First/given name. |
| `family_name` | Last/family name. |
| `middle_name` | Middle name. |
| `nickname` | Casual name or nickname. |
| `preferred_username` | Preferred username for display. |
| `profile` | Profile page URL. |
| `picture` | Avatar/profile picture URL. |
| `website` | User's website URL. |
| `gender` | Gender if the provider has it and the user permits sharing. |
| `birthdate` | Date of birth or partial birth date in OIDC format. |
| `zoneinfo` | Time zone. |
| `locale` | Preferred language and region. |
| `updated_at` | Timestamp when profile information was last updated. |

`profile` does not mean the client is guaranteed to receive every claim in the table. The provider may lack the data, the user may not have provided it or may not agree to share it, and provider policies may restrict certain fields. The client must handle absent claims without treating that as an authentication failure if the claim is optional.

Profile claims are usually less sensitive than passwords but are still personal data. Applications should only request and store fields needed for specific features, explain the purpose of use, and comply with data retention policies.

## `email` Scope: Requesting Email Address and Verification Status

The `email` scope in OIDC requests access to email claims:

| Claim | Meaning |
|---|---|
| `email` | User's email address. |
| `email_verified` | Boolean indicating whether the provider has verified control over the email address per its procedures. |

One must not infer `email_verified=true` solely from the presence of the `email` claim. The application needs to read the boolean value and apply appropriate policies. Even when `email_verified` is `true`, the application still needs to consider the trustworthiness of the issuer, how the provider verifies emails, and business requirements. Email addresses can change or be recycled; email should not be used as a durable account identifier in place of the `iss` and `sub` pair.

For example, a UserInfo response might contain:

```json
{
  "sub": "user-83f1",
  "email": "linh@example.net",
  "email_verified": true
}
```

This is illustrative data only. The client needs to call UserInfo using an access token with appropriate permissions and confirm that `sub` in the response matches `sub` of the verified ID token. A UserInfo response not linked to the current OIDC session must not be used to overwrite user identity.

## `offline_access` Scope: Requesting Access When the User Is Absent

`offline_access` is an OIDC scope used to request offline access capability, typically tied to the authorization server issuing a refresh token so the client can obtain new access tokens when the user is not directly interacting.

This scope is not permission to access a specific type of data. It relates to the ability to continue accessing resources after the initial interactive session ends or the user is absent. Because a refresh token can allow obtaining new access tokens over a long period, granting `offline_access` increases the responsibility to protect tokens and manage grant lifecycles.

Key points to understand clearly:

- The client requests `offline_access` in the OIDC authorization request when long-lived access is needed.
- The OpenID Provider may require explicit consent or apply other conditions per OIDC and its policies. In some cases, the provider requires `prompt=consent` to ensure the user is asked about this permission.
- Requesting the scope does not guarantee the provider will issue a refresh token. The decision also depends on client type, grant, consent, policies, and provider configuration.
- A refresh token only continues an already granted authorization grant. It does not allow the client to expand scopes on its own or automatically authenticate a new user.
- The provider may enforce absolute lifetimes, inactivity timeouts, rotation, sender constraints, or refresh token revocation.

Example OIDC request for offline access:

```text
scope=openid profile email offline_access
```

If an application only needs to display user info during the active login session, `offline_access` may not be needed. Request this scope only when there is a clear feature that needs continued access after the user leaves the application, such as scheduled calendar synchronization that the user has approved.

## Scope and Claim Are Not the Same Concept

Scope is a permission or group of permissions requested by the client; a claim is a data attribute about the subject or authentication session. The relationship between scopes and claims is defined by OIDC for standard scopes, but a scope is not a promise that every corresponding claim will always appear in the ID token or UserInfo.

| Requested scope | Related claims per OIDC | Things to remember |
|---|---|---|
| `openid` | `iss`, `sub`, `aud`, `exp`, `iat`, and other contextual authentication claims | Establishes an OIDC request; the client must verify the ID token. |
| `profile` | `name`, `given_name`, `family_name`, `picture`, `locale`, and other standard profile claims | Claims may be missing if the provider lacks them or does not share data. |
| `email` | `email`, `email_verified` | Read verification status separately; do not use email instead of `iss` + `sub` identifiers. |
| `offline_access` | Does not represent a specific profile claim | Requests offline access capability, typically involving a refresh token; does not guarantee a token will be issued. |

Custom scopes such as `calendar.read`, `files.write`, or `orders.view` are typically defined by the resource server or provider. They represent API access permissions, not standard OIDC claims. Exact names and permission representations depend on the API.

## Where Are Claims Returned?

In OIDC, claims may appear in the ID token or be retrieved from the UserInfo endpoint. Placement depends on the provider and the client's request. One should not assume all requested claims will always reside in the ID token.

- **ID token:** intended for the client to verify the authentication result and receive claims issued in the token. The client must verify signature, issuer, audience, expiration, nonce, and related checks before using claims.
- **UserInfo endpoint:** an OIDC resource returning user information when the client calls it with an access token having appropriate permissions. The client needs to validate the response and match `sub` against the verified ID token.
- **Access token:** used to call resource servers. It is not a user profile document and may be an opaque token. Do not decode an access token and assume claims inside it are an authoritative identity source for the client.

Example decoded ID token to illustrate claim structure:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-83f1",
  "aud": "calendar-web",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "NONCE_FROM_LOGIN_REQUEST",
  "name": "Nguyễn Minh Linh",
  "email": "linh@example.net",
  "email_verified": true
}
```

This is not a valid token for use. Reading a JSON payload does not verify a signature. Clients must use a trusted JOSE/OIDC verification library or workflow, keys from a trusted issuer, and claim validation rules before accepting it.

## Consent: The User Decides Which Data to Share

Consent is the user's decision allowing the client to receive access permissions. When requesting `profile`, `email`, or `offline_access`, the application needs to clearly explain why that data or capability is needed. The provider's consent UI may display the application name, requested permissions, and how the user can approve or deny.

Consent is not unlimited permission. The application must adhere to the actually granted scopes and not infer that the user agreed to permissions absent from the grant. The provider may also have saved prior consent or have a policy of not showing the screen on every login; this does not alter the client's responsibility to request minimal permissions.

If the application needs a new scope, the client usually must initiate a new authorization request for the user to review and grant permissions per policy. Do not use a refresh token to add new permissions. When the user revokes consent or disconnects the application, the client needs to stop using related tokens, delete stored tokens, and call the revocation endpoint if supported by the provider.

## Principle of Least Privilege and Privacy Protection

Each requested scope should map to a specific feature. For example:

| Feature | Scopes that may be needed | Scopes to avoid if unnecessary |
|---|---|---|
| Display user's name after login | `openid profile` | `email` if the app does not need email. |
| Display contact email | `openid email` | `offline_access` if long-term access is not needed. |
| Sync calendar when the user does not have the app open | `openid` plus required calendar API scope; `offline_access` if required by provider and approved by user | Write/modify calendar scopes if only reading is needed. |
| Call data API on a background schedule | Narrow API scope and suitable grant mechanism; `offline_access` when it is user-delegated permission | Unrelated profile scopes such as `profile` or `email`. |

Good practices:

- Request the fewest scopes sufficient to complete the current feature.
- Request `profile` or `email` only when the application genuinely needs the corresponding claims.
- Request `offline_access` only when there is a clear offline task and the user understands the application will continue accessing while they are not interacting.
- Explain the purpose of data collection, retention period, and how to disconnect.
- Do not re-request already granted scopes unnecessarily; avoid conditioning users to approve overly broad permissions.
- Handle missing claims or `email_verified=false` according to business logic; do not fabricate dummy values or treat missing data as successful verification.
- Do not store personal claims longer than necessary and restrict internal access to that data.

## Example: Calendar Management Application

A calendar management application wants to support three features: user sign-in, displaying name and email, and syncing the calendar when the app is closed.

Initially, the application may request:

```text
scope=openid profile email calendar.read offline_access
```

The user logs in at the OpenID Provider and reviews consent. If approved, the provider may issue an ID token, access token, and refresh token per policy. The application verifies the ID token to confirm the OIDC session; reads `name` and `email` claims if issued; uses the access token with the calendar API scope to call the resource server; and stores the refresh token securely to request new access tokens when background sync is needed.

If the provider does not return `email`, the application must not infer an email from the username or an unverified source. If `email_verified` is `false`, the application needs to display an appropriate status or require a separate verification workflow before using the email for sensitive business logic. If the provider does not issue a refresh token, the application must not assume it can continue background sync; it needs to ask the user to log in again when necessary or clearly inform them that the feature is limited.

If later the application only needs to display the name, it should stop requesting `email` and `offline_access` in new authorization grants when no longer needed. When the user disconnects, the application revokes tokens if supported and deletes data/tokens according to published policies.

## Common Misconceptions

**"Having `openid` means receiving all user information."** Incorrect. `openid` establishes the OIDC request and authentication result. Profile claims may require separate scopes and can still be absent.

**"Requesting `profile` guarantees having name, picture, and birthdate."** Incorrect. The provider only returns claims that are available and permitted to be shared per policy. The client needs to handle missing data.

**"Having `email` means the email address is definitely verified."** Incorrect. One must check `email_verified` and the provider's verification policy. Email is also not a durable identifier in place of `iss` and `sub`.

**"`offline_access` is a scope for accessing APIs without an access token."** Incorrect. This scope requests offline access capability, typically involving a refresh token. The client still needs a valid access token when calling a resource API.

**"Once the user agrees once, the app can ask for more permissions later."** Incorrect. New permissions need to be granted through an appropriate authorization and consent flow; refresh tokens do not expand grants.

**"Requested scope always equals granted scope."** Incorrect. The authorization server may reject or grant fewer permissions. The client must check the actual scope and not call functions exceeding granted permissions.

## Self-Check

1. Why is `openid` a mandatory scope when a client wants to perform OIDC authentication?
2. Which claim groups do `profile` and `email` request? Why can a client not assume all claims will be present?
3. How do `email` and `email_verified` differ? Why should email not replace `iss` and `sub` as an account identifier?
4. What does `offline_access` mean, and why does requesting this scope not guarantee a refresh token will be issued?
5. How does scope differ from claim? How are access tokens, ID tokens, and UserInfo used?
6. If the provider grants fewer scopes than requested, how should the client adjust the experience and access permissions?
7. Choose the minimal scopes for an application that only signs in and displays the user's name, needing neither email nor background sync.

When building an authorization request, tie each scope to a concrete need, explain that need to the user, and use only data actually granted by the provider. Verify ID tokens and UserInfo according to OIDC rules, check actual permissions before calling APIs, and treat `offline_access` as a commitment to protect refresh tokens and support permission revocation throughout the application lifecycle.
