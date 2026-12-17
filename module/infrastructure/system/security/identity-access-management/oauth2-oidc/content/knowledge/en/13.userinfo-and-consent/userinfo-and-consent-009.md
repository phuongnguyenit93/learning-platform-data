# Changing Profile Information and Update Strategies

In OpenID Connect (OIDC), the **UserInfo endpoint** provides claims about the end user to the Relying Party (RP) after the user has granted appropriate permissions. The RP calls this endpoint using an access token received from the Authorization Server/OpenID Provider (OP). Profile information such as display name, email, phone number, profile picture, or address can change over time; therefore, the RP needs an appropriate strategy for refreshing, storing, verifying, and updating data.

UserInfo supplements profile data for the application experience. It does not replace ID token verification, is not a source of API authorization, and does not guarantee every claim always reflects the instantaneous latest state of an account. A solid design defines which data to use, when to re-fetch it, how to handle changed or disappearing claims, and how to react when access permissions are revoked.

This topic falls under general OAuth 2.0/OIDC identity and access security. The principles apply to web servers, SPAs, native apps, APIs, and services, independent of Java, Spring, or any specific framework.

## 1. What Does the UserInfo Endpoint Provide?

The UserInfo endpoint is a protected resource advertised by the OP in OIDC Discovery metadata via the `userinfo_endpoint` field. The RP sends an access token in the HTTP Authorization header to request permitted claims.

Example request:

```http
GET /userinfo HTTP/1.1
Host: identity.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
```

Example JSON response:

```json
{
  "sub": "user-8f31a2",
  "name": "Nguyen An",
  "given_name": "An",
  "family_name": "Nguyen",
  "email": "an@example.com",
  "email_verified": true,
  "picture": "https://identity.example.com/avatar/user-8f31a2.png",
  "updated_at": 1796396400
}
```

This is illustrative data. The OP only returns claims that the user permitted, the client requested, and the OP can supply per policy. Some claims may be absent, omitted, or have changing values across calls.

### 1.1. The `sub` claim is a mandatory binding condition

The UserInfo response must contain the `sub` claim. The RP must verify that `sub` in the response matches `sub` in the verified ID token of the same transaction exactly. If they do not match, the RP must reject the entire UserInfo response and not attach those claims to the logged-in account.

This rule is critical for pairwise subjects. The same user can have different `sub` values in different sectors; the RP must use the identifier of the current client/issuer. Do not use email, display name, or phone number as a substitute for the `sub` match.

### 1.2. UserInfo is not a second ID token

The ID token is the OP's assertion of the user authentication result intended for the RP. UserInfo is a resource accessed with an access token to retrieve additional claims. Both sources may contain overlapping claims yet serve different purposes and have different issuance times.

| Component | ID token | UserInfo response |
| --- | --- | --- |
| Purpose | Confirms OIDC authentication result to the client. | Provides permitted profile claims. |
| How received | Token response or authorization response depending on OIDC flow. | Calling the UserInfo endpoint with an access token. |
| Recipient | RP/client; checks `aud` contains `client_id`. | RP holding a valid access token and calling the right OP endpoint. |
| Subject check | Verify signature, `iss`, `aud`, expiration, nonce, and other OIDC rules. | Mandatory `sub` match against verified ID token. |
| Profile freshness | Snapshot of claims at token issuance time. | Can be re-fetched in later calls to get newer information. |

The RP must not skip ID token verification just because UserInfo returns a seemingly valid name or email. Similarly, a UserInfo response does not itself grant access to internal resources; permissions must be checked at the API based on the access token and business policies.

## 2. Claim Groups and Related Scopes

OIDC defines standard scopes for requesting user claim groups. The OP may return claims in the ID token, UserInfo, or both depending on specification, configuration, and policy. Clients must not assume every claim in a group is always present.

| Scope | Commonly associated claims | Usage meaning |
| --- | --- | --- |
| `openid` | `sub` and OIDC authentication claims | Triggers an OIDC request; required scope in the Authentication Request. |
| `profile` | `name`, `given_name`, `family_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at` | Profile and display information. |
| `email` | `email`, `email_verified` | Email address and OP email confirmation status. |
| `phone` | `phone_number`, `phone_number_verified` | Phone number and OP phone confirmation status. |
| `address` | `address` | Postal address following OIDC claim structure. |

A scope is a request for data range, not a guarantee that the data definitely exists or was approved by the user in every configuration. The OP may limit claims based on consent, organizational policy, authentication level, data source, or client permissions.

### 2.1. `email_verified` and `phone_number_verified`

Verification claims represent the verification status according to the OP at the time the claim was provided. For instance, `email_verified: true` indicates the OP executed a verification process for the email address under its policy. It does not guarantee the user will control that address forever.

When an email changes, the application should not assume the new address is verified just because the old account had `email_verified: true`. It must rely on the new value and status from the OP and apply re-verification procedures per policy. Do not use email as an account key or automatically link two accounts solely because they share an email.

### 2.2. `updated_at` is not a change event stream

The `updated_at` claim can indicate when user information was last updated according to the OP. This value is a NumericDate representing seconds since the Unix epoch. It helps recognize whether a profile may have changed since the previous sync.

However, `updated_at` is not a webhook, does not describe which claim changed, and does not guarantee the OP updates this value for every internal change. The RP should not rely solely on it to detect security events such as account lockouts, session revocations, or permission changes. When exact state is needed, use account/session management mechanisms or administrative APIs supported by the OP.

## 3. Why Can Profile Information Change?

User information can change for many reasons:

- Users update their display name, profile picture, language, or time zone themselves.
- Users change their email or phone number and must complete re-verification.
- The organization updates names, departments, employee IDs, or addresses from source systems.
- Accounts are merged, split, change status, or move to another management domain.
- The OP changes data sources, claim-sharing policies, or pairwise subject calculation.
- Users revoke consent or administrators alter client access permissions.

The RP needs to distinguish **profile changes** from **account status or permission changes**. Changing a profile picture usually affects only UI display. Changing an email may affect notifications and account recovery flows. Account deactivation or permission revocation is an event that may require ending sessions, blocking access, or requiring re-authentication.

The UserInfo endpoint primarily provides shareable claims. Do not assume this endpoint always reports that an account has been locked or all sessions revoked. Define the authoritative source of truth for each type of data and state.

## 4. Strategies for Fetching and Updating UserInfo

No single refresh frequency suits all claims. The RP should classify data by volatility, sensitivity, and the impact of stale data.

| Data type | Examples | Typically suitable strategy |
| --- | --- | --- |
| Low-risk display | Profile picture, display name, locale | Fetch at login or when opening profile; short cache if needed for performance. |
| Contact | Email, phone number | Refresh when sending important notifications or before sensitive actions; check verified status. |
| Organizational profile | Department, title, employee ID | Fetch on an agreed sync schedule or through an official provisioning system. |
| Security state | Active account, sessions, access rights | Use dedicated status/authorization mechanisms; do not rely solely on UserInfo cache. |
| Sensitive data | Address or special profile info | Request only when there is a clear purpose; limit storage and retention duration. |

### 4.1. Updating at login time

This is the simplest approach for apps needing profile data only when users log in. After completing OIDC:

1. Fully verify the ID token.
2. Call UserInfo with a suitable access token.
3. Match `sub` with the ID token.
4. Extract only the claims the app actually needs.
5. Update the internal profile copy according to data source policy.
6. Record the sync timestamp and data source to assess freshness.

This approach may leave the app's profile stale until the next login. It fits low-risk display names or profile pictures, but does not fit cases where the app must promptly detect account state or permission changes.

### 4.2. Updating when the user opens a profile or a feature needing the data

The app can call UserInfo when the user opens the profile page, edits info, or performs an action requiring fresh claims. This reduces call volume and refreshes when needed, though latency, OP errors, and expired tokens must be handled.

Do not call UserInfo repeatedly on every API request if data does not need continuous updating. Instead, set an appropriate cache duration and refresh only when cache expires, when the user explicitly refreshes, or when business logic demands.

### 4.3. Periodic synchronization

For apps needing an internal profile copy, periodic or activity-based UserInfo re-fetching can be scheduled. Frequency should reflect data sensitivity, OP API rate limits, and freshness requirements. Avoid aggressive polling if the OP does not support it or there is no real need.

If `updated_at` is available, the RP can use it to recognize a newer snapshot than the previous sync. However, the endpoint must still be called per the agreed strategy; `updated_at` does not push changes to the RP automatically.

### 4.4. Event-driven updates

OIDC Core does not define a universal webhook mechanism for OPs to push all UserInfo changes to RPs. Some providers offer events, webhooks, event streams, or dedicated provisioning APIs. If used:

- Verify message signatures or authentication mechanisms per provider documentation.
- Check issuer, event type, timestamp, and event ID.
- Prevent replay and handle idempotently so duplicate events do not apply multiple updates.
- Never trust event payloads before verifying origin and integrity.
- When needed, call back to the authoritative data source to confirm the new state.
- Maintain periodic reconciliation since events can be delayed or lost.

Webhooks are provider or provisioning system extensions, not default behavior of the UserInfo endpoint.

## 5. Caching and Data Freshness

Caching reduces UserInfo calls and latency, but can cause the app to keep using stale claims after a user updates their profile. Policies must be set per data type.

### 5.1. Choosing TTL by risk

- Profile pictures or display names can use a longer TTL if delayed updates pose no risk.
- Emails and phone numbers should be refreshed before operations relying on contact info or when a change is detected.
- Account status, sessions, and permissions should not rely on long-term profile caches.
- Sensitive claims require short TTLs, restricted readers, and deletion when no longer needed.

There is no universal standard TTL across all OPs. Define the maximum acceptable staleness (freshness objective), then pick an appropriate TTL, sync schedule, and refresh mechanism.

### 5.2. HTTP caching and ETag

If the UserInfo endpoint provides cache headers or an `ETag`, the RP can use conditional requests such as `If-None-Match` to ask whether data has changed. Apply this only when supported by the OP and allowed by HTTP caching policies.

Profile info is tied to an access token and user, so responses must never be placed in a shared cache across users. Respect `Cache-Control` returned by the OP; do not store sensitive data beyond policy. If the OP returns `Cache-Control: no-store`, the RP must obey and not cache the response.

### 5.3. Distinguishing profile cache from permission cache

Do not use a UserInfo snapshot as a long-term authorization cache. A claim like `department` or `role` can change in the source system; if an API relies on a stale copy, a user may retain permissions too long. Access rights should be determined at the Resource Server from access tokens, policy engines, authorization sources, or dedicated status-checking mechanisms.

## 6. Handling Changed, Missing, or No-Longer-Shared Claims

A fresh UserInfo call may return a different value, omit a previously returned claim, or return an error. The RP must define field-by-field update rules instead of applying a blanket rule like "delete every claim missing from the response."

| Situation | Possible interpretation | Recommended action |
| --- | --- | --- |
| Claim has a new value | User or OP updated the profile. | Check source, verification status, and update copy per policy. |
| Claim was previously present, now missing | User revoked consent, scope is gone, OP lacks data, or policy changed. | Do not infer an empty value; determine semantics and mark data as no longer shared if needed. |
| `email_verified` becomes false or disappears | Email may be unverified or OP no longer asserts verification status. | Do not use that email for flows requiring verified email; require re-verification when appropriate. |
| `sub` differs from ID token | Response does not belong to the subject of the current transaction. | Reject the entire response; do not update profile. |
| UserInfo returns `401` or `invalid_token` | Access token expired, wrong audience/scope, or revoked. | Refresh token per policy if allowed; otherwise require re-authentication. |
| UserInfo returns `403` | Client lacks permissions or user no longer permits that data. | Do not retry infinitely; check scope/consent and degrade corresponding features. |
| Endpoint timeout or network error | Cannot determine fresh data. | Retain copy per freshness policy, mark stale, and retry with limits. |
| Account deactivated | May lose access to UserInfo, though there are no universal error semantics across all OPs. | Use account/session status mechanisms published by the OP or organization; block access per policy. |

### 6.1. A disappearing claim does not always mean the value was deleted

A claim missing from a response can happen because the client lost a scope, consent was narrowed, the OP changed sharing policies, or data was unavailable at that moment. The RP needs to distinguish "value deleted at source" from "client is no longer allowed to receive the value."

For personal data, cessation of sharing may require the RP to delete or restrict processing of copies under data obligations and policies. However, deletion actions must rely on agreed semantics, not on assuming every omitted field is a deletion command.

### 6.2. Do not overwrite data from a more authoritative source

In enterprise environments, some attributes may be controlled by HR or an account governance system. If UserInfo returns a `department` different from the HR system, the RP needs to know which source is the source of truth for that attribute. Do not overwrite data managed by an authoritative source with a claim lacking equivalent authority.

Per-attribute metadata can be maintained: source, timestamp received, verification status, associated consent or scope, and sync time. This helps resolve conflicts without mixing data from different sources.

## 7. Email, Phone Number, and Verification Status Changes

Emails and phone numbers are commonly used for contact, account recovery, or sensitive alerts. Therefore, the value and verification status must be managed separately.

Example previous profile:

```json
{
  "email": "an.old@example.com",
  "email_verified": true
}
```

After the user changes email, the OP may return:

```json
{
  "email": "an.new@example.com",
  "email_verified": false
}
```

The RP should neither continue sending sensitive info to the old email nor treat the new email as verified. Depending on business needs, the app can require the OP to finish verification, restrict certain actions, or ask the user to update contact methods.

Principles:

- Store email and `email_verified` status as two related yet distinct attributes.
- Do not use email as the unique identifier key for OIDC accounts; use `(iss, sub)`.
- When email changes, do not automatically transfer data ownership or link accounts solely based on the new email.
- For phone numbers, apply the same rules to `phone_number` and `phone_number_verified`.
- Use only verified contact addresses for operations requiring verification per policy.
- Record when a new claim was received and its source to assist dispute investigation.

## 8. Consent and Changes in Claim Scope

Users can grant, narrow, or revoke consent according to OP policies. When scopes change, UserInfo may return fewer claims. The RP needs to design the experience to explain which features need additional permissions without pressuring the user into granting all permissions.

### 8.1. Initial scopes and additional scopes

For instance, an app initially requests only `openid profile`. When the user turns on email notifications, the app may need `email` if it lacks an appropriate claim. If the user denies, the app can retain features that do not need email.

Do not request `profile`, `email`, `phone`, or `address` merely because those scopes are available. Every claim must have a clear purpose, usage duration, and retention policy.

### 8.2. When consent is revoked

If the user revokes UserInfo access permissions, the RP may receive errors when calling the endpoint or receive responses omitting previous claims. The RP needs to:

1. Stop requesting data that is no longer permitted.
2. Flag claim copies per retention policy and data deletion obligations.
3. Stop using old claims for the revoked purpose if no valid processing basis remains.
4. Explain which features are restricted and re-request consent only when the user actively uses a feature requiring permissions.
5. Handle access tokens/refresh tokens via separate revocation mechanisms; do not assume a UserInfo error means all tokens were revoked.

Consent revocation, token revocation, and login session termination are related yet distinct actions. OP semantics must be determined and each step designed appropriately.

## 9. UserInfo and Provisioning Systems

In organizations, an RP may need account data to create, update, or deactivate internal accounts. UserInfo provides claims for a user within an OIDC context; it is not a full provisioning protocol.

**SCIM (System for Cross-domain Identity Management)** is a separate standard commonly used to exchange identity and group lifecycles between identity governance systems and applications. SCIM can suit creating/updating/deactivating enterprise accounts, while UserInfo serves RPs fetching claims of an authenticated user. The two mechanisms complement rather than replace each other.

| Need | More suitable mechanism |
| --- | --- |
| Get name, email, avatar during an OIDC session | UserInfo endpoint |
| Confirm a user just logged in | Verified ID token |
| Create or deactivate many employee accounts | Provisioning/SCIM or organization-supported admin API |
| Check whether an access token is still active at the Authorization Server | Token introspection or advertised token status mechanism |
| Check resource access permissions | Resource Server and policy engine |

Do not use UserInfo polling to replace a provisioning system when timely employee account updates are required. Also do not use SCIM responses in place of an ID token to verify an OIDC login session.

## 10. Protecting UserInfo Data

UserInfo may contain personal data. The RP must apply the principle of data minimization:

- Request only scopes needed for features currently in use.
- Store only necessary claims; avoid copying the entire UserInfo response into a database without purpose.
- Restrict read access to profile data by role and business need.
- Encrypt sensitive data at rest and in transit; use HTTPS for UserInfo requests.
- Do not log access tokens, raw UserInfo responses, or unnecessary personal data.
- Set retention periods and procedures to delete/update copies when consent changes or purpose ends.
- Avoid using profile claims to make access decisions if those claims are not authoritative authorization sources.
- Validate profile picture or website URLs before rendering; do not fetch arbitrary untrusted URLs from the backend in a way that causes SSRF.

Access tokens should be sent only in the Authorization header to the exact UserInfo endpoint published by the OP. Do not place tokens in query strings. Do not forward UserInfo access tokens to other APIs or origins.

## 11. Example Profile Update Strategy

An enterprise service portal uses OIDC for login. The app needs display name, profile picture, contact email, and department.

| Attribute | Primary source | How updated | Handling on change |
| --- | --- | --- | --- |
| `(iss, sub)` | Verified ID token | Do not substitute email; use to identify OIDC account. | If changed, treat as an identifier/issuer change requiring a separate linking flow. |
| `name` | UserInfo or designated profile system | Fetch at login, refresh when opening profile or cache expires. | Update display name, keep audit per policy. |
| `picture` | UserInfo | Cache URL/reference short-term; refresh on demand. | Update image and avoid backend fetching of untrusted URLs. |
| `email` | UserInfo/OP | Refresh at login or before important contact tasks. | Update address; check `email_verified` before using for purposes needing verification. |
| `department` | HR/SCIM or authoritative org source | Sync on schedule or provisioning events. | Do not overwrite from UserInfo claims if HR is the source of truth. |
| Account status | OP/IdP or governance system | Use status APIs, events, or provisioning flows. | Can terminate sessions/block access per policy; do not rely on UserInfo cache. |

Illustrative flow:

```mermaid
flowchart TD
    A[Complete OIDC login] --> B[Verify ID token]
    B --> C[Call UserInfo with access token]
    C --> D{UserInfo sub matches ID token sub?}
    D -- No --> X[Reject response and log security event]
    D -- Yes --> E[Select needed claims]
    E --> F[Check source and verified status]
    F --> G[Update profile per field policy]
    G --> H[Save sync time and freshness metadata]
    H --> I[Serve application]
    I --> J{Due or refresh event?}
    J -- No --> I
    J -- Yes --> C
```

## 12. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating UserInfo as a second ID token | Skips identity and token context verification. | Verify ID token separately; UserInfo only supplements claims. |
| Not matching `sub` | Can attach another subject's profile to the current session. | Require exact `sub` match against verified ID token. |
| Assuming claims are always present | App breaks when OP lacks data or consent changes. | Handle optional claims and missing states explicitly. |
| Treating `email_verified` as permanent | Uses new or old email for wrong purposes. | Re-read verification status and require re-verification when needed. |
| Using `updated_at` like a webhook | Misses events or assumes all changes are signaled. | Use timestamp as a signal; maintain sync schedules and dedicated status sources. |
| Caching profiles too long | App displays or uses stale data. | Set freshness objectives and TTLs by each claim's risk. |
| Putting UserInfo in a shared cache | Can leak data across users. | Cache per user/context or do not cache; obey Cache-Control. |
| Deleting all missing fields in response | Data loss when consent/scope or OP policy changes. | Distinguish deleted data from data no longer shared. |
| Using UserInfo as the sole authorization source | Old permissions can persist after account or role changes. | Use dedicated authorization and status sources; enforce at Resource Server. |
| Polling too frequently | Increases load, latency, and rate-limit risk. | Pick intervals based on need; use events/provisioning if supported. |
| Using UserInfo instead of SCIM/provisioning | Incomplete account lifecycle management. | Use provisioning protocols for creating, updating, and deactivating accounts. |

## 13. Implementation Checklist

**Fetching and verification**

- [ ] Retrieve `userinfo_endpoint` from a trusted issuer's metadata.
- [ ] Call the endpoint over HTTPS and send the access token in the Authorization header.
- [ ] Do not place access tokens in URLs or logs.
- [ ] Verify the ID token before using authentication claims.
- [ ] Match UserInfo `sub` exactly with ID token `sub`.
- [ ] Handle optional claims, missing scopes, and endpoint errors explicitly.

**Updates and freshness**

- [ ] Define the source of truth for each profile attribute.
- [ ] Choose login-time, on-demand, periodic, or event-based updates appropriately.
- [ ] Use `updated_at` as a time signal, not an event delivery mechanism.
- [ ] Set TTL/freshness objectives based on sensitivity and impact of stale data.
- [ ] Use ETag/conditional requests only when supported by OP and allowed by cache policy.
- [ ] Distinguish deleted claims from claims no longer shared.

**Consent and privacy**

- [ ] Request only scopes/claims needed for features.
- [ ] Treat `email_verified` and `phone_number_verified` as mutable states.
- [ ] Define a policy when consent is narrowed or revoked.
- [ ] Limit storage, read permissions, logging, and sharing of profile data.
- [ ] Use SCIM/provisioning or administrative APIs for account lifecycles when needed.
- [ ] Do not use UserInfo cache in place of session state verification or API authorization.

UserInfo helps RPs retrieve profile information within what the user and OP permit. When profiles change, the RP needs to know which claims can be refreshed, which source is authoritative, how long stale data is acceptable, and what to do when consent is narrowed. Keep `sub` as the subject link, verify email/phone against the freshest status possible, and separate display data from security state and access permissions.
