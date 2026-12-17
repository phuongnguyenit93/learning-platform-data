# Minimizing Scopes and Personal Identifying Claims

OAuth 2.0 and OpenID Connect (OIDC) allow clients to receive API access permissions and information about users. Each granted scope or claim can increase the amount of data visible to clients, resource servers, logs, and integrated systems. If an application requests overly broad permissions or includes excessive personal information in tokens, an incident in any component can expose data beyond business needs.

Data minimization means requesting, issuing, using, and retaining only the data necessary for a defined purpose. A scope describes access permissions; a claim describes an attribute of a subject or token context. The two concepts are related but not interchangeable. A broad scope does not mean every claim is necessary, and an issued claim does not grant permission to perform an action.

In the module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, this lesson explains how to select minimal scopes and personal identifying claims, distinguish authentication information from business data, limit identity correlation across applications, and protect data in tokens, UserInfo, and logs. These principles apply to web, mobile, API, and service-to-service architectures, independent of Java, Spring, or Spring Security.

## Why must scopes and claims be minimized?

Every additional piece of data introduces further risk:

- The client may store or share personal information beyond the original purpose.
- Tokens may appear in memory, logs, traces, crash reports, proxies, or support tools.
- Multiple resource servers may see claims they do not need to process a request.
- Applications may correlate the activity of the same user across multiple services.
- Stale data may remain in caches or backups after a user updates their information or withdraws consent.
- Broad permissions amplify the impact when a client, device, or credential is compromised.

For example, a scheduling application only needs to know that an account is signed in and its time zone to display a calendar. If the application requests the full profile, email, phone number, birth date, and home address, it collects more data than needed for its purpose. Just because data can be provided does not mean the application should request it.

Data minimization is not only about reducing fields on the consent screen. It must be applied from authorization request design, claim issuance policy, token profiles, API responses, logging, and retention through to data deletion processes.

## Distinguishing scopes and claims

| Concept | Meaning | Example | Question to answer |
|---|---|---|---|
| Scope | Permission or access boundary requested by and potentially granted to a client | accounts.read, orders.create | What actions does the client need to perform on which API/resource? |
| Claim | Attribute about a subject or context conveyed in a token/UserInfo | sub, email, email_verified, locale | Which attributes does the receiving component need to process the defined purpose? |
| Role | Responsibility group within a business domain | SUPPORT_AGENT, ACCOUNT_OWNER | Which responsibility group does this identity belong to? |
| Policy/permission | Decision allowing an action on a specific resource | The user is allowed to read profiles belonging to their tenant | Is this specific request permitted in the current context? |

A scope is not a list of claims. For example, the scope orders.read allows a client to request reading orders according to policy; it does not mean the access token needs to contain the user's name, email, address, and birth date. The resource server can verify the scope and then look up business data from an authoritative source.

Claims also do not replace authorization. Having a role or tenant claim in a token does not by itself prove that the subject is allowed to access every object belonging to that tenant. The resource server must check permissions on the resource and its current state.

## Selecting minimal scopes

Before adding a scope to an authorization request, determine:

1. Which feature needs to work?
2. Which APIs will be called?
3. Which actions are required: read, create, update, or delete?
4. Which resources and tenants are in scope?
5. Can permissions be split per feature or requested only when the user actually uses that feature?
6. If the user declines an optional scope, can the application continue with basic functionality?

For example, an invoice management application might use:

~~~text
invoices.read
invoices.download
payments.status.read
~~~

If the application does not create payments, do not request payments.create. If it only needs to read payment status, do not request bank account management permissions. Splitting scopes by action helps users and administrators understand the granted permissions.

### Scopes in OpenID Connect

OIDC uses the `openid` scope to request an OIDC authentication flow. Other standard scopes can request groups of claims:

| OIDC Scope | Typically associated claim group | Privacy considerations |
|---|---|---|
| openid | OIDC identity information, including sub in the ID token | Required for OIDC; sub can be a stable identifier within a client/sector |
| profile | Profile claims such as name, family_name, given_name, preferred_username, picture, locale, zoneinfo, updated_at | Can expose name, display name, photo, and profile data not needed for every feature |
| email | email and email_verified | Request only when email contact or verification is needed |
| address | address | Home address is sensitive data; request only when the feature truly needs it |
| phone | phone_number and phone_number_verified | Request only when phone calls, SMS, or phone verification are needed |
| offline_access | May request permission to receive a refresh token for access when the user is not interacting | Not an identifying claim; requires explaining background access needs and token lifecycle |

These scopes are ways to request claim groups under OIDC. The provider may apply consent, policy, client registration, and account permissions to decide which claims are actually issued. Do not assume a scope always guarantees every claim in the group will be returned.

### Incremental authorization

Instead of requesting all scopes on the first sign-in, an application can use incremental authorization:

- Initially request only `openid` and minimal permissions to establish a session.
- When the user opens a feature that requires email, request the `email` scope if supported by the provider and flow.
- When the user connects a payment feature, request the corresponding payment scope.
- If the user declines, keep functionality that does not depend on that permission and explain what is unavailable.

Requesting permissions just in time makes consent easier to understand and avoids granting speculative permissions that the application does not use. When requesting additional scopes, use a valid authorization flow and handle consent according to provider policy; never modify scopes inside an already issued token.

## Selecting personal identifying claims only as needed

OIDC defines many standard claims. Not every application needs all of them.

| Claim | Data represented | When it may be needed |
|---|---|---|
| sub | Subject identifier issued by the issuer | Linking accounts within the designed issuer/client scope |
| name | Full name | Displaying a greeting or profile when a name is needed |
| given_name, family_name | First name and last name | Forms or features that need separate name fields |
| preferred_username | Display username | Only when the product needs a display login name |
| email | Email address | Sending notifications or contacting the user for a clear purpose |
| email_verified | Whether the issuer has verified the email | When policy accepts a verified email as a condition |
| phone_number | Phone number | Phone-based communication or verification features |
| phone_number_verified | Whether the issuer has verified the phone number | When verification status is needed, still considering timing and policy |
| address | Postal address | Shipping, billing, or specific address requirements |
| birthdate | Date of birth | Only when required by business logic or applicable regulations |
| picture | Avatar image URL | Only when the UI actually needs an image |
| locale, zoneinfo | Language or time zone | UI personalization if not obtainable from application settings |

An application often only needs `sub` to identify the subject, and then retrieves business data from its own API when the user is authorized to access it. Email should not be used as a long-term account key because email addresses can change, be reassigned, or remain unverified.

## Using sub instead of email as a linking identifier

In OIDC, the pair issuer (`iss`) and subject (`sub`) identifies a subject within the issuer's context. Applications should link accounts based on the verified issuer and `sub`, rather than assuming email is an immutable identifier.

Example internal linking record:

~~~json
{
  "issuer": "https://identity.example.test/",
  "subject": "opaque-subject-value",
  "local_account_id": "acct_7f31"
}
~~~

Illustrative values are not real identifiers. Verify the issuer and ID token signature before using `sub`. Do not take `sub` from an unverified token or from a client-supplied request parameter.

Email can be used for display or contact, but two accounts should not be automatically merged solely because their emails match. Account linking flows must authenticate control over both accounts and handle cases where email is unverified, changed, or reassigned.

### Pairwise subject identifiers

OIDC allows an OP to issue pairwise subject identifiers so that the same user has different `sub` values across different clients or sectors. This mechanism limits RPs from correlating a user's activity using a shared identifier.

If the same user signs into two applications that do not need to share an identifier, pairwise `sub` ensures each application receives a different value. Linking accounts across applications requires an explicit mechanism authorized by the user and organization, and should not be inferred when two `sub` values differ.

When designing pairwise identifiers, understand the sector identifier and client configuration at the OP. Changing the sector configuration can affect existing account linkages; a migration plan is required if changes occur.

## Placing claims in the right place: ID token, access token, and UserInfo

Each type of data should be sent only to the component that needs it:

| Location | Purpose | Minimization principle |
|---|---|---|
| ID token | Client verifies OIDC authentication result and subject | Request only claims needed by the client; do not use the ID token as a full user profile |
| Access token | Resource server verifies API call permissions | Include only claims needed for authorization/API; avoid unnecessary profile data |
| UserInfo response | OIDC client retrieves user claims via the UserInfo endpoint | Request only needed scopes/claims and call only when there is a purpose |
| Business API response | Returns resource data the user is authorized to view | Return only fields needed for the feature; check permissions per object |
| Internal session | Maintains application session | Store a reference identifier and necessary state; avoid copying all claims into every session |

### Do not use access tokens as user profiles

Access tokens are designed for resource servers to authorize access. They are not general-purpose user profiles. If an API only needs to know the subject and scope, do not add email, phone number, birth date, or address.

With JWT access tokens, the payload is typically Base64URL-encoded and readable by anyone holding the token. A JWS signature protects integrity and origin by key, not payload confidentiality. Use JWE only when needed and appropriately configured; prefer omitting unnecessary personal data from tokens in the first place.

Opaque access tokens do not expose claims in the token string to the client, but the resource server or authorization server may still process related data during introspection and logging. Opaque tokens do not replace data minimization.

### UserInfo is not an endpoint for fetching all data

The UserInfo endpoint returns claims about the authenticated subject. The client must send an appropriate access token to the correct UserInfo endpoint and verify that `sub` in the response matches `sub` in the ID token per OIDC.

Call UserInfo only when the client needs claims not already in the ID token and is authorized to request them. Do not fetch and store the entire profile simply because the endpoint can return it. If only a display name is needed, do not request address, phone number, or birth date.

## Requesting specific claims with the claims parameter

OIDC supports the `claims` parameter in the authorization request so a client can specify exact claims needed in the ID token or UserInfo response, depending on provider support. This can help replace requesting a broad `profile` scope when only a few attributes are needed.

Illustrative example requesting a verified email in the ID token:

~~~json
{
  "id_token": {
    "email": {
      "essential": true
    },
    "email_verified": {
      "essential": true
    }
  }
}
~~~

The `essential` field indicates that the client considers the claim necessary for the declared authentication/authorization purpose in the request. It does not force the OP to release the claim if policy, consent, or available data disallow it. The client must handle cases where the claim is absent or does not meet conditions.

Do not send a `claims` parameter containing arbitrary sensitive requests if the provider does not support it or there is no clear contract. Verify provider capabilities, consent handling, and where claims are returned. The `claims` parameter does not replace selecting minimal scopes, enforcing authorization, and protecting data.

## Consent must be tied to a clear purpose

The consent screen should help users understand what types of data the application will access and why. A description like "allow access to profile" is often too vague if the application is actually requesting email, phone number, and address.

Best practices:

- Group permissions by feature and specific data type.
- Explain the purpose in plain, understandable language.
- Separate permissions required to deliver the feature from optional permissions.
- Allow users to decline optional permissions while still using parts of the feature that do not depend on them.
- Do not use misleading UI patterns to pressure users into granting broad permissions.
- Provide a place to view and revoke connected apps/granted permissions when supported by the system.
- Synchronize consent state with halting data processing according to policy.

OAuth/OIDC consent is one part of the authorization flow. It does not by itself replace legal requirements regarding lawful basis for data processing, privacy notices, retention periods, or data subject rights. Organizations must determine the obligations applicable to each purpose and operating jurisdiction.

## Reducing cross-system user correlation

A stable identifier helps an application maintain accounts, but it can also allow multiple services to correlate the behavior of the same person. Choose an appropriate identifier granularity:

- Use pairwise `sub` when RPs do not need to share a common identifier.
- Do not release email or phone number to every resource server.
- Do not include a global user ID as a default claim in every access token.
- Share tenant or group claims only when the API needs them to enforce policy.
- Use business-domain-scoped internal identifiers when cross-domain correlation is unnecessary.
- Document the purpose and access permissions whenever account linking across services is required.

A pseudonymous identifier can still be personal data if the organization can link it back to an individual. Replacing an email with a random string must not be treated as eliminating all data protection obligations.

## Protecting claims and tokens in logs, traces, and caches

Tokens and claims can appear in many places outside the authorization server:

| Component | Risk | Mitigation |
|---|---|---|
| Access log | Authorization header or query string logged verbatim | Redact tokens, cookies, and authorization codes |
| Application log | Debugging full ID token/UserInfo payloads | Log only event codes and request IDs; avoid logging personal claims |
| Trace/APM | Automatic header/body capture | Disable credential capture and filter sensitive attributes |
| Cache | Stale claims persist after user updates or consent withdrawal | Appropriate TTLs, invalidation, and limiting cached fields |
| Analytics | Email/sub/address sent to analytics systems | Use pseudonymous event IDs and send only necessary attributes |
| Crash report | Memory or request context contains tokens | Scrub sensitive data and restrict report access |
| Support tooling | Support staff view excessive claims | Role-based access, masking, and access auditing |

Do not use access tokens, ID tokens, emails, or phone numbers as correlation IDs. Generate a dedicated random request ID for tracing. When investigating a subject, use an internal identifier with access controls and avoid writing PII directly into general logs.

## Retention, updates, and data deletion

Data minimization includes retention duration. Received claims should not persist indefinitely in caches, databases, or data exports.

For each data category, define:

- Purpose and issuing source.
- Which systems are permitted to store it.
- Retention period or deletion conditions.
- How updates are handled when claims change.
- How withdrawal of consent or account closure is handled.
- Copies in caches, search indexes, analytics, and backups.
- Processes to demonstrate deletion or processing restriction when needed.

Not all profile changes can be reflected immediately in already issued access tokens. Self-contained JWTs are snapshots at issuance time; resource servers may continue seeing old claims until the token expires or is invalidated via a supported mechanism. For frequently changing data, query an authoritative source or use short-lived tokens and state update mechanisms.

When a user withdraws consent, determine which access rights are revoked, which data must stop being processed or be deleted per policy, and which copies must be retained for lawful retention obligations. Revoking a token does not automatically delete data that was previously downloaded.

## Example: scheduling application

A scheduling application needs to:

- Recognize that the user is signed in.
- Display a name or friendly display name if the user permits.
- Read the user's calendar.
- Send reminder emails if the user enables the feature.

A minimal design could be:

1. Use OIDC with the `openid` scope to authenticate the subject.
2. Use `sub` as the internal account linking key alongside the verified issuer.
3. Request the `calendars.read` scope for the calendar API.
4. Request `email` only when the user enables email notifications and the feature needs a contact address.
5. Do not request `address`, `phone`, `birthdate`, or `picture` because the feature does not need them.
6. The access token contains only the audience, scope, and subject needed by the Calendar API; omit email or name if the API does not use them.
7. If a display name is needed, obtain the required claim from ID token/UserInfo per policy without storing the entire profile.
8. When the user turns off email notifications, stop using the email address for that purpose and update consent/data state per policy.
9. Log request IDs and event codes; do not log tokens or email addresses.

This example shows that successful sign-in does not require the application to receive the entire profile. Calendar read permission and contact data are two distinct needs that can be requested and managed separately.

## Common mistakes

- Requesting `profile`, `email`, `address`, and `phone` scopes for every feature even when unnecessary.
- Confusing a scope with a guaranteed list of issued claims.
- Putting email, phone number, or address into access tokens merely for backend convenience.
- Using email as a long-term account key instead of issuer and `sub`.
- Using a global subject identifier across RPs that do not need activity correlation.
- Assuming a signed JWT has an encrypted payload.
- Calling UserInfo and saving every returned claim into the database.
- Assuming that once a user gives consent once, the application can use the data for any future purpose.
- Failing to handle missing, unverified, or changed claims.
- Failing to evict cached claims after consent withdrawal or data updates.
- Writing tokens, emails, or personal claims into logs, traces, or analytics.
- Using the `offline_access` scope as an identifying claim or requesting background access without need.
- Assuming a pseudonymous identifier is no longer personal data.

## Implementation checklist

- [ ] Define a specific purpose before requesting each scope or claim.
- [ ] Separate API access permissions from identity attributes.
- [ ] Select scopes by minimal action/resource; separate read, write, and admin permissions.
- [ ] Use `openid` and only the OIDC scopes/claims genuinely needed.
- [ ] Do not assume a scope guarantees the provider will issue every claim in the group.
- [ ] Use verified issuer and `sub` to link accounts; do not rely solely on email.
- [ ] Consider pairwise subjects to limit user correlation across RPs.
- [ ] Keep access tokens limited to claims needed by resource servers; avoid unnecessary PII.
- [ ] Remember that JWS signing does not mean the payload is encrypted.
- [ ] Call UserInfo and use the `claims` parameter only with a clear purpose and provider support.
- [ ] Design transparent consent, separating required and optional permissions.
- [ ] Redact tokens and personal claims from logs, traces, analytics, and crash reports.
- [ ] Set retention periods, cache TTLs, invalidation, and data deletion workflows.
- [ ] Explicitly handle missing, unverified, stale claims, or withdrawn consent.
- [ ] Test to confirm clients and resource servers do not receive data beyond their intended purpose.

## Self-check

1. How do scopes and claims differ? Why should a scope not be treated as a list of claims?
2. Why might an application only need `openid` and `sub` instead of the entire profile?
3. How does email differ from `sub` when used to link accounts?
4. How do pairwise subject identifiers help limit activity correlation across RPs?
5. Why should an access token not become a general-purpose user profile?
6. What does a JWS signature protect, and what does it not protect regarding the payload?
7. How can the `claims` parameter and UserInfo help reduce released data?
8. Why does consent not replace defining purpose, retention, and data deletion processes?
9. When a user withdraws consent, why must tokens, caches, and stored data all be addressed?
10. Under what circumstances does a pseudonymous identifier still require protection as personal data?

A learner masters this lesson when they can design authorization requests with minimal scopes, select claims by purpose, link accounts safely using issuer/`sub`, restrict cross-application identifiers, and control data from issuance through deletion.
