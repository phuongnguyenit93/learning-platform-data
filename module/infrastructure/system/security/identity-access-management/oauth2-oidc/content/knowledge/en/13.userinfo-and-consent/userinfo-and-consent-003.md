# Claims Returned Based on Scopes and Provider Policy

In OpenID Connect (OIDC), a client can request groups of claims using `scope` and request individual specific claims using the `claims` parameter. However, a requested claim does not guarantee that the claim will be granted or appear in the response. The OpenID Provider (OP) decides which data to release based on client registration, user consent, organizational policy, data verification status, authentication level, tenant, and data availability.

Therefore, three stages must be distinguished: **requested** is the data the client asks for; **granted** is the scope of permissions the OP approves; **returned** is the claims actually present in the ID token or UserInfo response. The client must handle cases where the provider grants only partial permissions or omits certain claims, while requesting only the data needed for the feature. This principle applies to websites, SPAs, mobile apps, desktop apps, and services integrating with OIDC, independent of language or framework.

## 1. OIDC Scopes Request Claim Groups

In OIDC, the client sends scopes in the Authentication Request. The `openid` scope is required to request OIDC authentication. Other standard scopes represent user claim groups:

| Scope | Commonly associated claim group | Example claims |
|---|---|---|
| `openid` | OIDC authentication and ID token issuance. | `iss`, `sub`, `aud`, `exp`, `iat` along with other authentication claims per flow. |
| `profile` | Basic profile information. | `name`, `given_name`, `family_name`, `preferred_username`, `picture`, `locale`, `zoneinfo`, `updated_at`. |
| `email` | Email address and verification status. | `email`, `email_verified`. |
| `address` | Postal address. | `address` (an object-typed claim). |
| `phone` | Phone number and verification status. | `phone_number`, `phone_number_verified`. |

Scope names are case-sensitive strings and are usually space-delimited. The meanings of standard OIDC scopes are defined in OIDC Core; custom scopes are agreed upon between the OP and integrating systems. One must not assume that a custom scope like `employee` or `admin` has the same meaning across different providers.

Not all scopes represent profile claim groups. For instance, `offline_access` relates to requesting offline access and issuing a refresh token per policy, not a group of user profile claims. API scopes such as `orders.read` or `payments.write` are also resource access permissions, not OIDC claim requests.

### Scopes do not guarantee claims will be returned

When a client requests `email`, the OP may approve the scope yet omit `email` if the account has no email address or policy prohibits releasing it. The OP may also return `email` with `email_verified` set to `false` if the address has not been verified. Requesting `profile` does not mean every profile claim must be present; the user might not have provided a profile picture, birthdate, or display name.

The client must inspect the actual data from the ID token or UserInfo response and check which claims are present. Do not fabricate defaults like `email_verified=true`, do not infer an email from a username, and do not treat the presence of a scope in the request as proof that the data was granted.

## 2. Requested, Granted, and Returned Are Three Distinct States

These three states appear at different points in time:

| State | Meaning | Source of information |
|---|---|---|
| Requested | What permissions or data the client asks for. | The `scope` and `claims` parameters in the Authentication Request. |
| Granted | What scope the OP approves after applying registration, consent, and policies. | Authorization/token response, grant status, or consent according to the OP's mechanism. |
| Returned | Which claims are actually issued to the client. | Verified ID token and/or valid UserInfo response. |

For example, an application requests:

```text
scope=openid profile email
```

The user agrees to share basic profile information, but denies email permission or the OP disallows releasing an unverified email. The token response may reflect only a subset of the granted scopes; the UserInfo response may contain only `sub`, `name`, and `preferred_username`. The application must continue operating with the actual data or prompt the user to supplement the information through an appropriate flow.

Under OAuth 2.0, if the granted scope differs from the requested scope, the authorization server must inform the client of the actual scope in the token response. If the granted scope is identical to the requested scope, the `scope` field in the token response may be omitted per RFC 6749 rules. Therefore, a client should not interpret an omitted `scope` field as having no permissions; it must interpret it according to the original request and applicable specification. Even when a scope is granted, whether a specific claim appears must still be determined from the token or UserInfo response.

Do not confuse scopes in an access token with the list of returned claims. Scopes represent the scope of granted permissions; claims are data about the subject. The two pieces of information are related, not identical.

## 3. OpenID Provider Policies Determine Released Claims

The OP is responsible for enforcing data release policies. The exact same `scope=openid profile email` request can produce different responses across different OPs or between two users at the same OP.

Common influencing factors:

- **Client registration:** what type of client is registered, whether it is allowed to request that claim group, and whether its redirect URI and integration purpose are approved.
- **User consent:** which data the user agreed to share, whether they denied a permission group, or whether they previously revoked consent.
- **Organizational policy:** administrators can restrict claims by tenant, user group, internal app, or data regulations.
- **Data availability:** whether the profile has a corresponding value, and whether the data is still valid and up to date.
- **Verification status:** whether the email or phone number has been verified by the OP according to its process.
- **Authentication level and risk:** the OP may require re-authentication or a higher level of assurance before releasing sensitive claims.
- **Processing basis and purpose:** legal policies, contracts, geographic region, or intended use may restrict shareable data.
- **Privacy and subject type:** the OP may use pairwise subjects or limit claims to reduce cross-client user correlation.

The OP may release claims in the ID token, the UserInfo response, or both depending on specification, configuration, and purpose. A claim missing from the ID token does not necessarily mean the client cannot get it from UserInfo; conversely, the client must not assume a claim is guaranteed in UserInfo merely because the scope was requested.

## 4. Requesting Specific Claims with the `claims` Parameter

Scopes request groups of claims. When specific individual claims are needed, OIDC defines the `claims` parameter so the client can describe desired claims in the ID token or UserInfo. This parameter carries JSON encoded in the Authentication Request.

Example requesting claims in UserInfo:

```json
{
  "userinfo": {
    "email": {
      "essential": true
    },
    "email_verified": {
      "essential": true
    },
    "name": null
  }
}
```

The example above expresses that the client wants to receive email, email verification status, and name in UserInfo. The `essential: true` property indicates that the claim is important to the request; it does not force the OP to fabricate nonexistent data or bypass security policies. The OP may return the claim if available and permitted, or be unable to satisfy the request under its data/policies.

A request can place claims under `id_token`:

```json
{
  "id_token": {
    "auth_time": {
      "essential": true
    },
    "acr": {
      "values": ["urn:example:loa:2"]
    }
  }
}
```

This example requests authentication timestamp information and a specific authentication context. These are claims about the authentication event/level, not profile data. The client must still verify the ID token and evaluate the claims as agreed with the OP.

`claims` does not replace `scope`, consent, or token checks. Requesting a specific claim does not itself grant API access permissions and does not guarantee the OP will return the data. Clients should only request genuinely needed claims and must handle cases where claims are not released.

## 5. Consent Is the Decision to Share Permissions and Data

Consent is the mechanism for a user or authorized party to approve a client accessing certain permissions or data. In OIDC, the OP may display a consent screen after user authentication, stating the application name, the requested data groups or permissions, and the purpose of sharing.

For example, a consent screen might state:

- The "Work Calendar" app wants to view your name and profile picture (`profile`).
- The app wants to read your email address (`email`).
- The app requests offline access (`offline_access`) to sync while you do not have the app open.

Users must understand what data the application receives and why it needs that data. Consent descriptions should use clear language, avoid bundling unrelated purposes into a confusing permission, and avoid pressuring users into approving unnecessary permissions.

Not every authorization request is required to display a consent screen. The OP may skip displaying it again if the user previously approved it, the client is a first-party application, the organization enforces admin consent, or OP policy allows it. Conversely, the OP may require fresh consent when scopes increase, policies change, or an older grant is no longer valid.

Consent is also not synonymous with user authentication. Authentication answers "who is logging in"; consent answers "is sharing the requested permissions/data approved". Consent does not replace the resource server's authorization policy and does not mean the client is allowed to access all user data.

### Consent can be limited or changed

The OP may grant only a subset of scopes, reject the request, or require administrator approval. Users can revoke grants in their account management page. When consent is revoked, the OP may stop issuing new tokens for that grant or prompt for consent again; already-issued tokens must be handled according to the system's revocation policy and lifetimes.

The client should have a clear flow for when a user denies or grants only partial permissions: inform the user which features cannot be used, allow continuing with features that do not require those permissions, and only re-request when there is a legitimate need. Do not automatically loop authorization requests to coerce the user into agreeing.

## 6. The UserInfo Endpoint Returns Actually Permitted Claims

The UserInfo endpoint is an OIDC protected resource. The client sends an access token to this endpoint to obtain claims about the subject. Requests commonly use HTTP GET with a bearer token in the header:

```http
GET /userinfo HTTP/1.1
Host: id.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

Example response:

```json
{
  "sub": "user-2481",
  "name": "Nguyen An",
  "email": "an@example.com",
  "email_verified": false
}
```

These values are illustrative data only. The `sub` claim must be present in the UserInfo response and identifies the subject. If the client received an ID token, `sub` in UserInfo must match `sub` in the ID token exactly; if they do not match, the client must reject the response. The client must not attach profile data to the current session merely because an email or display name matches.

The OP only returns claims permitted by scope, the `claims` request, consent, and policies. Some claims may be absent even though the client requested them. Some claims may change over time; a UserInfo call made later may reflect a more recent profile than claims in an earlier-issued ID token.

The client must send the access token over TLS, avoid putting the token in the query string, and avoid logging the token. Do not send an ID token to UserInfo instead of an access token. If UserInfo returns an error due to an expired token or insufficient permissions, the client handles it according to the access token lifecycle and authorization policy; never skip the `sub` check.

## 7. Understanding Common Claims and Verification Status

Certain claims carry special meaning when applications use profile data:

| Claim | Meaning | Safe handling |
|---|---|---|
| `sub` | Subject identifier within the issuer scope. | Use the `iss` + `sub` pair as the external identifier; match `sub` between ID token and UserInfo. |
| `email` | Email address provided by the OP. | Use only for permitted purposes; do not treat as an immutable account identifier. |
| `email_verified` | The OP asserts the email was verified under the OP's process. | Trust only after verifying the token/response; interpret according to the OP's verification policy. |
| `phone_number` | Phone number provided by the OP. | Do not assume verified if `phone_number_verified` is missing or false. |
| `phone_number_verified` | Phone number verification status according to the OP. | Do not infer from the mere presence of `phone_number`. |
| `address` | Object-typed address claim, which may contain component fields. | Request only needed fields; handle missing fields and formatting per specification. |
| `updated_at` | Time profile information was updated according to the OP. | Use to understand data freshness; do not treat as authentication time. |
| `locale`, `zoneinfo` | User-declared/OP-provided language or time zone. | Use for display; do not use as a basis for access permissions. |

`email_verified: true` is an assertion by the OP based on its verification process; it does not itself prove that the email is a unique identifier, immutable, or eligible for automatic account merging. Applications with high assurance requirements need to evaluate the issuer source, verification policy, and account-linking process rather than relying on a single claim.

Claims may be absent because the user did not provide them, the OP does not support them, consent has not been given, policy forbids them, or the data does not meet criteria. Applications must distinguish "claim absent," "claim has value false," and "claim has empty value" according to schema; do not collapse these cases into the same value.

## 8. Designing Clients When Providers Return Partial Claims or Scopes

The client needs to determine which claims are required for each feature and which claims merely enhance the experience. For example:

| Feature | Required data | When the provider does not return it |
|---|---|---|
| Display welcome name | `name` or `given_name` | Use a user-entered name or a generic greeting; do not block login. |
| Send email notifications | `email` and appropriate verification policy | Ask the user to enter/verify an email via a separate flow if needed. |
| Transactions needing contact confirmation | `phone_number` and `phone_number_verified=true` per policy | Require phone number verification before proceeding. |
| Display profile picture | `picture` | Use a default image or omit it. |
| Process shipping address | Required components of `address` | Ask the user to enter an address in the app; do not assume OP addresses are always complete. |

Before requesting a new scope or claim, check whether the feature genuinely needs that data or can collect it directly from the user with separate consent. If additional permissions are needed, explain the purpose, initiate an appropriate authorization request, and handle the case where the user declines.

For web apps with a backend/BFF, the backend typically holds the access token and calls UserInfo, then forwards only needed fields to the UI. SPAs and mobile apps need to minimize token storage, avoid logging sensitive claims, and avoid sending entire profiles to analytics. Background services should only use claims needed for approved processing purposes; do not copy the entire profile into a datastore just because the OP returned it.

## 9. Risks, Privacy, and Checklist

Common mistakes:

- **Treating requested scopes as guaranteed returned claims:** leads to failures when the provider grants only partial scopes or lacks data. Always inspect actual tokens and UserInfo.
- **Treating consent as unlimited permission grant:** consent applies only to the approved scope and relevant policies. APIs must still validate access tokens, audience, scopes, and business permissions.
- **Requesting too many scopes:** confuses users and increases data exposure if a token or application is compromised. Apply least privilege.
- **Using `claims` as a way to bypass provider policies:** requesting specific claims does not force the OP to release them. Handle missing claims.
- **Treating `email_verified` as an immutable identifier:** this is a verification assertion by the OP, not a replacement for `iss` + `sub`.
- **Not comparing `sub` between ID token and UserInfo:** can attach another subject's data to the current session. Reject on mismatch.
- **Logging or sending full UserInfo to analytics:** exposes personal data. Store only necessary fields and mask sensitive data.
- **Not handling denied/revoked consent:** the application might keep relying on an assumption that old permissions remain active. Update grant state and handle authorization errors.

Before deploying, confirm:

1. The client requests only the OIDC scopes and API scopes necessary for actual features.
2. Standard OIDC scopes, custom API scopes, and `offline_access` are clearly distinguished.
3. If specific claims are requested, the `claims` parameter is properly formatted and not treated as a guarantee that the provider will return them.
4. The consent interface clearly explains which data/permissions the application receives and why they are needed.
5. The client handles cases where the OP denies or grants only a subset of scopes.
6. The application checks actual claims in the ID token/UserInfo; it does not fabricate verification values or assume fields are always present.
7. `sub` in UserInfo matches `sub` in the verified ID token.
8. `email_verified` and `phone_number_verified` are interpreted per OP policy, not used as global identifier keys.
9. The access token is sent over TLS in the Authorization header; it does not appear in URLs or logs.
10. Profile data is minimized, with controls on storage/sharing and a process for handling consent changes or revocations.

Scopes indicate the groups of permissions or claims a client requests; the `claims` parameter indicates specific desired claims; consent and OP policies decide what data is approved; the ID token and UserInfo reveal which claims are actually released. When a client cleanly separates these steps, the application can safely handle missing data, respect user choices, and reduce unnecessary personal data collection.
