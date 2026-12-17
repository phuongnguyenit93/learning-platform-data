# Minimizing Collected Claims Under the Data Minimization Principle

In OpenID Connect (OIDC), a claim is an attribute describing the user or authentication context, such as `sub`, `name`, `email`, `locale`, or `auth_time`. Applications often want extra details to personalize the UI, contact users, or support business logic. However, every claim requested, received, stored, and shared increases the amount of personal data the system must protect.

The data minimization principle requires applications to request and process only the claims genuinely needed for a defined purpose. In OAuth 2.0/OIDC, this means choosing appropriate scopes, requesting only necessary claims, selecting the right delivery location (ID token or UserInfo), limiting storage locations and retention periods, and avoiding putting profile data into logs or services that do not need to know it.

This principle applies to web apps, SPAs, mobile apps, and services. OIDC provides mechanisms to request claims, yet applications still have to define the usage purpose, assess necessity, and enforce data protection policies across the entire lifecycle.

## Claims Are Data, Not a Checklist to Collect as Much as Possible

A claim is a name-and-value pair in the OIDC context. For example:

```json
{
  "sub": "user-4821",
  "given_name": "An",
  "email": "an@example.test",
  "email_verified": true,
  "locale": "vi-VN"
}
```

This example only illustrates structure. An application signing a user in to create a session typically needs only the stable identifier `sub` combined with the OP's `iss`. If the UI needs a greeting, the application might need `given_name` or `name`. If a feature genuinely needs to send email notifications, the application might need `email` and must understand the meaning of `email_verified`. Claims such as date of birth, home address, phone number, gender, or avatar should not be requested merely because the OP can supply them.

Before requesting a claim, answer three questions:

1. **What is the specific purpose?** Which feature or security requirement does this claim support?
2. **Is there a lower-data alternative?** Can an internal identifier, a user-entered choice, or a verification result be used instead of collecting the full attribute?
3. **How long does the application need to keep the claim, and who needs access?** If needed only for a one-time display, process it transiently without long-term storage.

If a clear purpose cannot be identified, or the feature still works without the claim, omit that claim from the request.

## OIDC Scopes and the Volume of Requested Claims

In OIDC, the `openid` scope is required to request OIDC authentication. Other standard scopes can request groups of claims:

| Scope | Commonly associated standard claim group | Minimization considerations |
|---|---|---|
| `openid` | `sub` and OIDC authentication result | Required for OIDC; does not automatically request additional personal profile info |
| `profile` | `name`, `given_name`, `family_name`, `middle_name`, `nickname`, `preferred_username`, `profile`, `picture`, `website`, `gender`, `birthdate`, `zoneinfo`, `locale`, `updated_at` | A fairly broad group; request only when a feature needs one or more attributes in this group |
| `email` | `email`, `email_verified` | Request only when email is genuinely needed for contact, display, or business workflows |
| `address` | `address` | Request only if postal address or a related feature is needed |
| `phone` | `phone_number`, `phone_number_verified` | Request only if phone contact or verification is needed |

Scopes are generally a coarse way to request groups of claims. A broad scope like `profile` can cause users to share more attributes than a single feature requires. If only a given name is needed, check whether the OP supports requesting specific claims via the `claims` parameter instead of requesting the entire `profile` group by default.

A scope is a permission request, not a guarantee that every claim in the group will always be returned. The OP may lack an attribute, not support that claim, disallow the client from receiving it, or apply its own consent policy. Applications must handle absent claims without assuming the user provided the data.

## Requesting Specific Claims with the `claims` Parameter

OIDC defines the `claims` parameter so clients can specify exact claims desired in the ID token or UserInfo response. This parameter holds a JSON object, enabling finer-grained data requests than grouped scopes. Support and claim handling policies depend on the OP; clients should inspect provider metadata and documentation.

For example, an application needs only a given name for display and email for sending notifications after user consent:

```json
{
  "id_token": {
    "auth_time": {
      "essential": true
    }
  },
  "userinfo": {
    "given_name": null,
    "email": {
      "essential": false
    }
  }
}
```

In this example:

- `auth_time` is requested in the ID token as an essential claim because the application needs to check authentication freshness in a defined context.
- `given_name` is requested from UserInfo to display the given name.
- `email` is requested optionally; the application must still function if the OP or user does not supply this claim.

The `claims` object is typically encoded when placed into the authorization request. The JSON above represents the pre-encoded payload, not a complete URL. Clients should not write raw requests containing personal info or sensitive values into logs.

The `essential` attribute indicates that the claim is essential to the client for that request. It does not allow the client to force the OP to bypass policy, does not guarantee the claim is always available, and does not replace consent. If an essential claim is not provided, the client must handle it according to functional requirements and policy; for sensitive operations, it may need to halt the operation or ask the user to take another step.

Mark `essential: true` only when genuinely necessary. Marking every claim as essential defeats the purpose of this option and can cause excessive data requests.

## Choosing the Right Place to Receive Claims: ID Token vs. UserInfo

OIDC provides two common places to receive claims:

| Location | Suitable purpose | Minimization principle |
|---|---|---|
| ID token | Claims needed by the client to verify authentication results and establish login context | Keep the ID token compact; request only claims genuinely needed during login or authentication checks |
| UserInfo endpoint | Profile claims fetched separately after the client has an appropriate access token | Call only when a feature needs data; request minimal scopes/claims and do not fetch the entire profile out of habit |

The ID token is authentication evidence intended for the OIDC client, not an aggregated user profile. Core claims such as `iss`, `sub`, `aud`, `exp`, and `iat` play a role in token verification. Do not add email, address, phone number, or profile data to the ID token if the client does not need them to perform authentication functions.

The UserInfo endpoint is called with an access token intended for the corresponding OP/resource. Clients should retrieve claims from UserInfo when a specific need arises, rather than requesting every attribute in the ID token upfront. Per OIDC, the client must verify that the `sub` claim in the UserInfo response matches `sub` in the verified ID token exactly. If they do not match, the client must not merge UserInfo data into the authenticated identity.

Do not read claims from an access token by decoding it yourself. Access tokens are intended for resource servers; if profile data is needed, use the UserInfo endpoint or a documented API. Likewise, never treat claims in an ID token or UserInfo as proof of API access permissions; authorization must still rely on access tokens, scopes, and resource server policies.

## Minimal Authorization Request Example

Suppose a note-taking application only needs to authenticate the user and display their given name. If the OP supports the `claims` parameter, the client can request the OIDC scope and the specific claim:

```text
GET /authorize?
    response_type=code&
    client_id=notes-web&
    redirect_uri=https%3A%2F%2Fnotes.example.test%2Fcallback&
    scope=openid&
    claims=<url-encoded-claims-json>&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<pkce-challenge>&
    code_challenge_method=S256
```

The URL-encoded `claims` object requests `given_name` in UserInfo, if supported and permitted by the OP. The application does not request `email`, `address`, `phone`, or all of `profile` because the note-taking feature does not need those attributes. If the OP does not support specific claim requests, the client may have to use a documented scope or drop the personalization feature; it should not expand scopes without re-evaluating the purpose.

Another example: a payment application requires recent authentication before confirming a payment method change. The application can request `max_age` and `auth_time` because those serve authentication control. The application does not need to request date of birth, address, or avatar to enforce this control.

## Consent Must Be Tied to a Clear Purpose

Consent is the decision to allow a client to receive or use a set of data/permissions under OP policy. The consent UI should help users understand which data the application is requesting and why. The broader the request, the harder it is for users to assess benefits and risks.

Request and consent design should follow these principles:

- Request only scopes and claims serving the active feature.
- Explain the purpose in plain language, rather than merely listing technical names like `profile` or `phone`.
- Separate optional requests from required ones; do not block the entire application if a secondary feature lacks a non-essential claim.
- Request additional data at the exact moment a feature needs it, rather than asking for all data at first sign-in.
- Respect user refusal or revocation of consent; do not repeat prompts in a coercive manner.
- Never treat consent as a license for unlimited collection or indefinite retention. Applications must still comply with privacy policies, processing purposes, and applicable legal requirements.

Consent does not necessarily appear on every login. The OP may remember prior consent, apply organizational policy, or omit an interactive screen in certain flows. Clients must handle partial grants, omitted optional claims, and denials.

## Using a Stable Subject Without Collecting Extra Identifiers

In OIDC, `sub` is the issuer-assigned subject identifier. When linking accounts, applications should use the `iss` and `sub` pair as the issuer-scoped identifier instead of relying on email or display name. Email can change, be reused, or be unverified; display name is not a unique identifier.

If the OP supports pairwise subject identifiers, each client or group of clients in the same sector can receive a different subject for the same user. This limits independent applications from using a single shared identifier to link user activity. Pairwise subjects must be configured properly by sector identifier and client registration; clients do not convert or infer subjects across issuers.

Do not request date of birth, government ID number, phone number, or address just to build an account key if `iss` and `sub` already satisfy linking needs. If business requirements call for verifying additional attributes, clearly define the purpose, assurance level, verification source, and retention period.

## Reducing Data in Storage, Logs, and Auxiliary Services

Data minimization does not end when the OP returns claims. Applications must inspect copies that may be created throughout the lifecycle:

| Location | How to reduce data |
|---|---|
| Login session | Keep only `iss`, `sub`, and needed state; avoid copying the entire ID token or UserInfo into the session |
| Profile database | Store attributes genuinely needed for functionality; define owner, purpose, and retention limit |
| Logs and audits | Never log tokens, full claim sets, emails, or phone numbers; log only event codes and appropriate internal identifiers |
| Analytics and telemetry | Do not send personal claims to analytics tools without clear need and controls |
| Cache | Set short lifetimes, restrict who can access, and delete when data is no longer needed |
| Downstream services | Forward only fields required for the operation; never send the entire UserInfo to every service |
| Backups and test environments | Limit personal data in copies; avoid copying production profiles into dev/test |

If an application only needs to know the user authenticated, store a subject reference instead of storing all claims. If it only needs to verify that an email was verified, store the check outcome and timestamp as needed instead of retaining every profile attribute. Never store long-lived tokens solely to re-read claims later.

Define retention periods based on purpose and applicable policy. When a user revokes permissions or closes an account, evaluate deleting or restricting collected profile data per system workflows. Revoking consent at the OP does not automatically delete every copy of data already stored by the client; the client must have its own data-handling workflow.

## Differences by Application Type

| Application type | How to apply claim minimization |
|---|---|
| Web with backend | Backend holds the session reference and stores only profile attributes needed for functionality; never store full UserInfo in cookies or logs |
| SPA | Request minimal scopes; avoid leaving abundant personal claims for long periods in browser memory, local storage, or analytics tools |
| Mobile | Fetch claims only when the screen/feature needs them; limit long-term profile storage on device and clear cache on logout or when no longer needed |
| Service-to-service | Do not forward all user claims if downstream only needs a subject or a single permission; use tokens and context appropriate for audience, scope, and delegation |

An invoicing service may need only the subject, internal customer ID, and permission to view invoices. It does not need to know the user's avatar, date of birth, or UI language. A notification service may need a verified email but does not need a home address. Separating responsibilities across services reduces the number of places exposed to personal data.

## Claim Review Workflow Before Releasing a Feature

1. Describe the feature and data-processing purpose.
2. List every claim planned for request; note which component uses it and at which step.
3. Remove unnecessary claims or those replaceable by an identifier/lower-data outcome.
4. Pick the narrowest scope and use `claims` to request specific attributes if supported by the OP.
5. Decide which claims belong in the ID token and which only need to be fetched from UserInfo.
6. Define how to handle absent claims, user denial, or lack of OP support.
7. Define storage location, authorized readers, retention period, and deletion method.
8. Audit logs, analytics, caches, backups, and downstream services to eliminate unneeded copies.
9. Re-check when adding features or changing purpose; previously granted permissions do not automatically justify new collection.

## End-to-End Example: Appointment Booking App

An appointment booking application needs sign-in, displaying the user's given name, and sending confirmations by email. The application does not need date of birth, gender, home address, or avatar.

1. The application requests `openid` for authentication and requests `given_name` and `email` if the OP supports specific claim requests.
2. The OP displays the data request per consent policy. The user can decline email if email is optional; the application still allows viewing appointments and asks the user to enter an email address inside the app when confirmation delivery is needed.
3. The client verifies the ID token, uses `iss` and `sub` to link the account, and fetches UserInfo only when profile claims are needed.
4. The client confirms `sub` in UserInfo matches the ID token's subject. The application stores only the given name and verified email if the notification workflow needs it.
5. When calling the scheduling service, the application passes only the internal user ID and needed schedule data; it does not forward the entire claim set.
6. Logs record only the transaction ID and processing outcome, without logging emails, tokens, or full UserInfo. Data is retained for the defined period and deleted when no longer needed.

If the application requested all of `profile`, `email`, `address`, and `phone` at login despite not using them, collected data would exceed feature needs. Minimal design reduces risk if an account, device, log, or auxiliary service is compromised.

## Mistakes to Avoid

- Requesting `profile`, `email`, `address`, and `phone` from a default template without verifying which features need each claim group.
- Putting many personal attributes into the ID token when the client only needs identity verification.
- Calling UserInfo and storing the entire response despite using only one or two fields.
- Using email or display name as the primary identifier key instead of `iss` and `sub`.
- Treating `essential: true` as a right to force the OP to supply claims or bypass consent.
- Assuming every requested claim will always be present; failing to handle missing claims.
- Forwarding the entire UserInfo to logs, analytics, or every downstream service.
- Assuming revoking consent at the OP automatically deletes data previously stored by the application.
- Retaining claims indefinitely or copying production data to test environments without controls.

## Self-Check

1. Why can the `profile` scope be broader than needed for an application that only wants `given_name`?
2. How does the OIDC `claims` parameter help request specific data? Does `essential: true` force the OP to return a claim?
3. When should a claim be placed in the ID token and when should it be fetched from UserInfo?
4. Why should applications use the `iss` and `sub` pair instead of email as the account-linking identifier?
5. Why does revoking consent not automatically delete data previously stored by the client?
6. Name three places outside the ID token/UserInfo response where personal claims may be copied and how to reduce data in each place.

Learners master this lesson when they can explain the purpose of every requested claim, choose appropriate scopes and claim-retrieval locations, handle consent and absent claims, and minimize stored or shared data throughout the entire application lifecycle.
