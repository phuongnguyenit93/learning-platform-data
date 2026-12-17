# UserInfo Endpoint and Suitable Access Tokens

## Lesson Objectives

After this lesson, learners can explain the UserInfo endpoint in OpenID Connect (OIDC), locate the endpoint from trusted provider configuration, call the endpoint using a suitable access token, understand how scopes affect the returned claims, verify that the `sub` claim matches the ID token, and handle errors without exposing tokens or personal data.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, explore authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses applied to web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## What Is the UserInfo Endpoint?

The UserInfo endpoint is a protected resource provided by an OpenID Provider (OP) under OIDC. A client calls this endpoint with a valid **access token** to retrieve claims about the authenticated user. These claims may include name, email, profile picture, locale, or other profile attributes that the provider is permitted to share.

The UserInfo endpoint separates retrieving profile information from the ID token. The ID token is proof of authentication intended for the OIDC client; UserInfo is a separate endpoint protected by an access token. A client should only call UserInfo when additional claims are needed for a specific feature, rather than calling it by default after every login.

| Component | Role | Usage |
|---|---|---|
| Authorization endpoint | Receives authorization requests and handles login/consent interaction. | The user agent is redirected here. |
| Token endpoint | Exchanges an authorization code or suitable grant for tokens. | The client sends a request over HTTPS to receive an access token and possibly an ID token/refresh token. |
| UserInfo endpoint | Returns user claims according to granted permissions. | The client sends the access token in the `Authorization` header. |
| Business Resource API | Provides application resources such as invoices, calendars, or customer profiles. | The client sends the access token issued for the API, and the API checks business permissions. |

The UserInfo endpoint is neither a token endpoint nor a business API of the application. It returns data about the OIDC subject according to the granted scope and does not itself grant permission to read or modify business resources.

## Discovering the UserInfo Endpoint from Trusted Metadata

A client needs to obtain the UserInfo endpoint address from the OIDC configuration of a trusted issuer, typically via OpenID Provider Configuration (Discovery). The metadata contains the `userinfo_endpoint` field holding the URL of the endpoint.

Example of a portion of Discovery metadata:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/jwks"
}
```

The URLs above are illustrative data only. The client needs to:

1. Start from an explicitly configured or registered issuer, and never take an arbitrary issuer from untrusted input.
2. Fetch metadata from the corresponding Discovery endpoint and verify that the `issuer` field matches the expected issuer exactly.
3. Read `userinfo_endpoint` from the verified metadata and require HTTPS in deployment environments.
4. Store the endpoint together with the configuration of the matching issuer/client to avoid using the wrong endpoint across providers.
5. Update metadata and keys through a controlled process; do not let data from another issuer overwrite the current configuration.

Do not construct the UserInfo URL manually by guessing a path such as `/userinfo` if metadata already provides the endpoint. Also do not accept the UserInfo URL from user-controlled parameters, as doing so can lead to SSRF or sending the access token to an attacker's server.

## Which Access Token Is Suitable for Calling UserInfo?

The client must send an **access token issued for the OIDC transaction** and accepted by the OP at the UserInfo endpoint. In an OIDC request, the authorization request must include the `openid` scope; additional scopes such as `profile` and `email` specify the groups of profile claims the client wants to access.

An access token may be a JWT or an opaque token. The client must not assume it can decode or self-verify every access token. The OP is responsible for checking the token at the UserInfo endpoint using its own mechanism, such as looking up token status, verifying signatures, or checking token constraints.

Points to distinguish:

- **Access token:** used to call the UserInfo endpoint or a resource server matching the token and granted permissions.
- **ID token:** used by the client to verify the OIDC authentication result; do not send an ID token in place of an access token to UserInfo.
- **Refresh token:** used at the token endpoint to request a new access token; do not send it to UserInfo.
- **Authorization code:** a temporary code to exchange for tokens; not used to call UserInfo or APIs.

If a provider binds an access token to a specific resource or audience, the client must use the exact token issued for the UserInfo resource according to the provider's configuration. Do not forward a business API token to UserInfo or vice versa when the two resources have separate bindings.

## Scopes Determine Which Claims May Be Returned

Scopes are the permissions or claim groups that a client requests. With OIDC, `openid` is the required scope to request OIDC authentication; common profile scopes include:

| Scope | Claim group that may be returned | Examples |
|---|---|---|
| `openid` | Subject identification claim and OIDC authentication information. | `sub` and identity-related claims. |
| `profile` | Standard profile claims. | `name`, `given_name`, `family_name`, `picture`, `locale`, `preferred_username`. |
| `email` | Email claims. | `email`, `email_verified`. |
| `address` | Address claim following the OIDC structure. | `address`. |
| `phone` | Phone number claims. | `phone_number`, `phone_number_verified`. |

Requesting a scope does not guarantee that the provider will return every claim in that group. The data might not exist, the user might not consent to share it, or the provider might have restrictive policies. The client must handle missing claims intentionally and request only the scopes it needs.

Example authorization request:

```text
response_type=code
client_id=calendar-client
scope=openid profile email
```

This request indicates that the client wants to perform OIDC and needs profile/email claims. It does not itself grant calendar access. If the client also needs to call a calendar API, it needs appropriate API scopes according to the contract with the authorization server and resource server.

## Flow for Calling the UserInfo Endpoint

```mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    C->>OP: Authorization request with openid and required scopes
    OP-->>C: Authorization response
    C->>OP: Exchange code at token endpoint
    OP-->>C: Access token and ID token
    C->>C: Verify ID token
    C->>UI: GET UserInfo with Bearer access token
    UI->>OP: Check access token and permissions
    UI-->>C: UserInfo claims, including sub
    C->>C: Match UserInfo sub with ID token sub
    C-->>C: Use verified claims as intended
```

Typical workflow:

1. The client executes the Authorization Code Flow (with PKCE depending on the client type) and requests the appropriate OIDC scopes.
2. The client receives tokens at the token endpoint. When using OIDC, the client verifies the ID token before trusting authentication claims.
3. When additional profile information is needed, the client retrieves `userinfo_endpoint` from the metadata of the trusted issuer.
4. The client sends the access token in the `Authorization` header to that endpoint over HTTPS.
5. The OP checks the access token and determines which claims the client is permitted to receive.
6. The UserInfo endpoint returns a response containing the claims, among which `sub` is a required claim.
7. The client confirms that `sub` in UserInfo matches `sub` in the verified ID token exactly.
8. The client uses only the claims appropriate for the declared purpose and retains data according to privacy policy.

The client does not need to call UserInfo if the ID token already contains all required claims and there is no need to fetch updated data. If it does call UserInfo, matching `sub` is a mandatory step to ensure the response belongs to the same subject as the current authentication session.

## Sending the Access Token in the Authorization Header

With a bearer access token, the common way is to send the token in the `Authorization` header:

```http
GET /userinfo HTTP/1.1
Host: identity.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
```

The example above uses a placeholder token. The OIDC UserInfo endpoint supports HTTP GET and POST; using GET with a Bearer header is usually easier to observe and implement. If using POST, the client must still follow the method and format supported by the endpoint while sending the token via the specified bearer mechanism.

Principles:

- Only send tokens over HTTPS.
- Do not put access tokens in query strings, URLs, fragments, or log contents.
- Do not send tokens in cookies or custom headers if the provider requires the standard Bearer mechanism.
- Do not send ID tokens or refresh tokens to UserInfo.
- Do not send tokens to an endpoint provided by untrusted input.
- Do not automatically retry indefinitely when a token is rejected.

A bearer token is a credential of the token holder. If the token is leaked, someone else can use it within its granted scope and lifetime. Therefore, tokens must be protected across the client, proxies, observability systems, and logs.

## Example UserInfo Response

A JSON response might look like the following:

```json
{
  "sub": "user-82a1",
  "name": "Trần Minh Anh",
  "given_name": "Minh Anh",
  "email": "minhanh@example.net",
  "email_verified": true,
  "picture": "https://identity.example.com/photos/user-82a1"
}
```

This is illustrative data, not a fixed structure for all providers. The `sub` claim must be present in the UserInfo response. Other claims only appear when the provider has the data, the scope/claims request permits them, and sharing policies satisfy the request.

The client needs to distinguish:

- `sub` identifies the subject within the scope of the issuer.
- `name` and `picture` are primarily for display purposes.
- `email` is a contact address; it should not be used in place of a stable identifier.
- `email_verified` indicates the email verification status reported by the provider; it must be checked separately if the business logic requires a verified email.

If the response lacks `email` or `picture`, it should not be treated as an authentication error if the feature does not require those claims. If the response lacks `sub`, is malformed, or `sub` does not match the ID token, the client must reject using the response for the current session.

## Checking `sub` Between UserInfo and the ID Token

OIDC requires the UserInfo response to contain the `sub` claim. The client must confirm that this value is identical to `sub` in the verified ID token. This check binds the UserInfo data to the exact subject of the authentication session.

Example:

```text
Verified ID token:
  iss = https://identity.example.com
  sub = user-82a1

UserInfo response:
  sub = user-82a1

Result: same subject, safe to continue checking and using claims.
```

Mismatch case:

```text
ID token sub = user-82a1
UserInfo sub = user-993b

Result: reject the UserInfo response for the current session.
```

Do not automatically link two accounts based on having the same email or same name when `sub` does not match. A mismatch may indicate a token from the wrong issuer, a misused token, a configuration error, or a security issue that needs investigation.

## UserInfo Responses as JSON or JWT

The UserInfo response is typically JSON. OIDC also allows the OP to configure responses that are signed and/or encrypted according to algorithms negotiated in metadata and client registration.

- If the response is plain JSON over TLS, the client checks the structure, `sub`, and binding with the ID token per OIDC.
- If the provider returns UserInfo as a signed JWT, the client must verify the signature and related conditions using the trusted issuer's keys before using claims.
- If the response is encrypted, the client must process it according to the registered/negotiated algorithms and keys; do not decrypt using arbitrary configuration.

The client must not assume UserInfo is always a JWT or always separately signed. Rely on metadata and client/provider configuration. Regardless of format, `sub` must still be checked to match the verified ID token.

## Error Handling When Calling UserInfo

The UserInfo endpoint may reject a request if the access token is invalid, expired, revoked, lacks the required scope, or was not issued for that endpoint.

| Situation | Possible meaning | Handling approach |
|---|---|---|
| `401 Unauthorized` | Missing token, expired token, invalid token, or unaccepted token. | Inspect the response; if the token expired and a refresh token is still valid, refresh per policy and retry once in a controlled manner. |
| `403 Forbidden` | Token is recognized but has insufficient permissions or is denied by policy. | Do not loop refreshes indefinitely; check scope/consent and request new permissions via the authorization flow if needed. |
| `invalid_token` | Bearer token is invalid under the endpoint's protection mechanism. | Do not use that token; handle refresh or require re-login depending on state. |
| `insufficient_scope` | Permissions in the access token do not satisfy the requirement. | Only request additional scopes if there is a business need and appropriate consent. |
| Network error or `5xx` | Endpoint or connection is temporarily experiencing issues. | Retry with limits, backoff, and jitter; do not log the token. |
| Response missing `sub` or `sub` mismatch | Response does not satisfy OIDC identity binding. | Reject the response, do not attach claims to the session, and log a security event safely. |

Specific HTTP status codes and error details may depend on the provider. The client should follow the endpoint contract and not guess the cause solely from the status code. Do not silently downgrade scopes, skip the `sub` check, or accept an error response as valid data.

## UserInfo and Consent

Calling UserInfo must stay within the scope of permissions granted by the user and permitted by the provider. The client should request minimal scopes:

- Only need OIDC identification: request `openid`.
- Need name or profile picture: consider `profile`.
- Need email: request `email` and check `email_verified` if the business logic needs a verified email.
- Need address or phone number: only request `address` or `phone` when the feature genuinely requires them.

Do not request all scopes for the convenience of possible future development. Consent must help the user understand what data the application needs and for what purpose it will be used. If new permissions are needed, the client performs an appropriate authorization request; a refresh token does not automatically expand granted scopes.

The application also needs to show users how to disconnect or revoke permissions. When a user revokes consent, the client stops using related tokens, deletes data/credentials according to policy, and calls the revocation endpoint if supported by the provider.

## Protecting Data Received from UserInfo

UserInfo may contain personal data. After receiving the response, the application must protect transit, memory, storage, and how the data is used.

- Request only claims needed for the current feature.
- Only call endpoints obtained from metadata of a trusted issuer.
- Verify TLS and do not follow arbitrary redirects when sending bearer tokens.
- Do not write access tokens, full responses, or unnecessary personal data into logs/telemetry.
- Restrict read access to profile data within the application and limit retention duration.
- Contextually encode data when displaying it; do not inject claims directly into HTML.
- Do not use profile claims as the basis for granting business permissions without an authoritative source and policy.
- When data updates are needed, clearly define when to call UserInfo and how to handle stale data; do not assume claims in a session are always up to date.

For web applications with a backend, the backend typically calls UserInfo and sends only the required fields to the browser through the application session. For SPAs or mobile apps, if the client calls directly, the access token must be protected in the runtime environment and the ability of malware or third-party scripts to access the token must be restricted.

## Example: Calendar Application Retrieving Profile Information

A calendar application needs to log the user in and display their name and email in the corner of the screen. The client runs the Authorization Code Flow with PKCE, requesting `scope=openid profile email`. After exchanging the code, the client verifies the ID token and obtains `userinfo_endpoint` from the issuer's metadata.

When profile information needs to be displayed, the client sends the access token to the UserInfo endpoint over HTTPS. The provider checks the token and returns `sub`, `name`, `email`, and `email_verified` if data and permissions allow. The client matches `sub` against the verified ID token, then stores only the name and email needed for the current session.

The application does not send the ID token to UserInfo, does not use email as the account key, and does not use `profile` to grant permission to read/edit calendars. If the user does not grant `email`, the application can still operate using the OIDC identifier and display the name if that claim is provided.

## Common Misconceptions

**"The UserInfo endpoint accepts an ID token."** Incorrect. UserInfo is protected by an access token. The ID token is for the client to verify the authentication result.

**"Access tokens are always JWTs so the client can decode them to get the profile."** Incorrect. Access tokens can be opaque; clients should use the UserInfo endpoint per OIDC instead of assuming token format.

**"Requesting `profile` guarantees receiving every profile claim."** Incorrect. The provider may lack data or not share certain claims. Clients need to handle missing claims.

**"As long as UserInfo returns an email, email can be used as the identifier."** Incorrect. Use `(iss, sub)` to link the subject; email addresses can change or be reused.

**"If UserInfo returns data, there is no need to match the subject."** Incorrect. The client must check that `sub` in UserInfo matches `sub` of the verified ID token.

**"Having an access token allows calling every provider API."** Incorrect. Tokens have specific scopes and constraints; UserInfo and business APIs may require different tokens/resources/scopes.

## Checklist Before Calling UserInfo

- Has the issuer been configured and verified from a trusted source?
- Was `userinfo_endpoint` obtained from the metadata of the right issuer?
- Does the endpoint use HTTPS?
- Was the access token issued from an OIDC transaction with the `openid` scope and accepted by the endpoint?
- Is the token sent in the `Authorization: Bearer` header?
- Does the client avoid sending ID tokens, refresh tokens, or authorization codes to UserInfo?
- Are scopes minimal for the required claims?
- Does the response contain `sub` and does `sub` match the verified ID token?
- If the response is a signed/encrypted JWT, does the client process it according to metadata and registered configuration?
- Are token errors, insufficient scope errors, and network errors handled separately without infinite retries?
- Are tokens and personal claims excluded from URLs, logs, and telemetry?
- Does the application limit stored data and have a way to handle consent/revocation?

## Self-Check

1. How does the UserInfo endpoint differ from the token endpoint and a business resource API?
2. Why must a client use an access token instead of an ID token when calling UserInfo?
3. Where does a client find `userinfo_endpoint` and what must it verify before calling?
4. How do the `openid`, `profile`, and `email` scopes affect claim requests?
5. Why must the `sub` claim in UserInfo match `sub` in the verified ID token?
6. How does an opaque access token differ from a JWT and why should a client not assume its format?
7. If UserInfo returns `403` due to insufficient scope, how should the client handle it?
8. What measures help protect access tokens and personal data when calling UserInfo?

When integrating UserInfo, obtain the endpoint from a trusted issuer's metadata, send an appropriate access token over HTTPS, request the right scopes, and verify that `sub` matches the verified ID token. Only use claims necessary for the declared purpose, protect tokens and profile data throughout their entire lifecycle, and respect user consent and permission revocation.
