# Strong Authentication Evidence Is Different from Profile Information

In OpenID Connect (OIDC), clients often receive multiple claims about a user such as `sub`, `name`, `email`, `email_verified`, `phone_number`, `phone_number_verified`, `auth_time`, `acr`, and `amr`. These claims do not all represent the same kind of evidence. Some describe profile or contact attributes; others indicate which method the provider used to authenticate the user, at what time, or at what level of assurance. Therefore, **strong authentication evidence is different from profile information**.

Name, avatar, email, or phone number can help display and contact the user, but by themselves they do not prove the user just controlled a strong authenticator. Conversely, the fact that a user just completed multi-factor authentication or phishing-resistant authentication does not automatically prove that their legal name, address, or job title is accurate. The two groups of information answer two different questions and must be handled for their separate purposes.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, it is necessary to clearly distinguish authentication results, profile attributes, attribute verification, and identity assurance. This prevents clients from turning a profile claim into login proof, prevents inferring permissions from email or phone number, and ensures step-up authentication is requested only when an action truly requires it. The principles apply generally to web, SPA, mobile, and services, independent of Java, Spring, or any specific framework.

## Distinguishing Four Foundational Concepts

The concepts below are often conflated into one when designing sign-in:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Authentication** | Has the interacting person proved control of an authenticator bound to the account? | Entering a password, using a passkey, confirming with a security key, completing MFA. |
| **Profile information** | What attributes describe the user? | Display name, avatar, language, time zone, contact email. |
| **Attribute verification** | Has the provider checked a specific attribute via some process? | `email_verified=true` or `phone_number_verified=true` per provider rules. |
| **Identity assurance / proofing** | To what extent has the organization verified a real-world person or legal identity? | Checking identity documents, remote verification, verifying authoritative records under a defined process. |

Authentication typically occurs every time a user signs in or re-authenticates. Attribute verification may occur once or be repeated when information changes. Identity proofing may take place during account onboarding or trust-level upgrades. These processes can relate to one another, but they do not substitute for each other.

For example, a user signs in successfully using a passkey. That provides strong evidence that they control the authenticator registered to the account. It does not by itself prove that the person's legal name matches `name` in the profile, that they own the business listed in `organization`, or that they hold the declared job title. Those attributes require separate verification sources and policies.

## What Is Strong Authentication Evidence?

An authenticator is a means or secret controlled by the user to prove account identity in an authentication transaction. Its strength depends on how the authenticator is created, enrolled, protected, used, and recovered—not solely on the method's name.

Common categories of authentication factors:

- **Something you know:** password, PIN, or memorized secret.
- **Something you have:** device, security key, smart card, or code-generating authenticator.
- **Something you are:** biometric characteristic such as fingerprint or face, typically used by a device to unlock a local authenticator.

MFA requires evidence from at least two independent factors per policy. Two steps both relying on knowledge—such as a password and a security question—do not constitute two independent factors. Similarly, entering a PIN to unlock a passkey on the same device does not necessarily mean the application received two separate factors; how the provider classifies methods must be defined by an authentication profile.

Some methods generally provide higher protection when properly implemented:

| Method | Characteristics and limitations |
| --- | --- |
| Single password | Easy to deploy, but vulnerable to phishing, credential stuffing, reuse, and breach exposure. |
| Password + TOTP | Adds possession of a time-based code generator; still susceptible to phishing or real-time code relay during validity window. |
| Push approval | Convenient, but carries risks of push fatigue, request confusion, or accidental approval; requires number matching and context info if supported. |
| FIDO2/WebAuthn security key | Can provide phishing-resistant authentication by binding credentials to origin/RP ID; assurance level still depends on enrollment, authentication, and recovery. |
| Passkey | Based on public-key cryptography, may sync across devices or stay device-bound depending on type; requires understanding sync, recovery, and platform account protection policies. |
| Smart card or certificate | Can provide strong cryptographic authentication; requires managing key, device, PIN, certificate, and revocation lifecycles. |

Do not label a method "strong" based solely on its name. For example, TOTP is better than a password alone in many contexts but can still be phished; passkeys are phishing-resistant, yet a weak account recovery workflow can lower overall assurance. Policies must evaluate enrollment, authenticator binding, recovery, device, and session together.

## Profile Information Is Not Authentication Evidence

Profile information is used to personalize the experience, contact users, or display identity. Fields such as `name`, `preferred_username`, `picture`, `locale`, `zoneinfo`, `profile`, `website`, and `updated_at` describe account attributes. They do not indicate whether the user just signed in with a password, passkey, or MFA.

Examples of false inferences:

- A populated `email` does not prove the user currently controls that mailbox.
- `email_verified=true` indicates the provider marked the email as verified under its process; it does not prove the user used MFA in the current sign-in.
- `phone_number_verified=true` does not prove the phone number is a legal identity or cannot be SIM-swapped, hijacked, or reassigned to someone else.
- `name` or `preferred_username` does not prove a legal name, civil identity, or authority to represent an organization.
- `picture` and `website` are not proof of ownership of an account, brand, or website without a separate verification process.
- A custom `role` claim issued by a provider should not be trusted as a business permission without a clear contract, data source, and policy.

A valid signature on an ID token proves that the token was signed by the corresponding key and its contents have not changed since signing. It does not turn every profile attribute into independent truth verified by a third party. The client must understand what the issuer is asserting, based on what process, and whether the claim is fit for the intended use.

## OIDC Claims Must Be Read with Exact Semantics

OIDC Core defines standard claims, though not every claim appears in every ID token. Some claims are returned when the client requests the corresponding scope, and some appear conditionally or per provider policy.

| Claim | Information category | Meaning and limitations |
| --- | --- | --- |
| `iss` | Issuing source | Issuer that issued the ID token. Client verifies this value against a trusted issuer. |
| `sub` | Subject identifier | Stable identifier within the issuer scope per OIDC rules; does not inherently carry legal name meaning. |
| `aud` | Intended audience | Client ID permitted to receive the ID token; not a profile attribute or API permission. |
| `auth_time` | Authentication event | Timestamp when the user was authenticated; used to evaluate freshness when policy requires it. |
| `acr` | Authentication context/level | Authentication level or class per the convention/profile of the provider and integrator. Meaning must be agreed upon before using for sensitive decisions. |
| `amr` | Authentication methods | List of methods recorded by the provider for the transaction, per the applied semantics and profile. |
| `name` | Profile | Display name supplied by the provider; not by default a verified legal name. |
| `preferred_username` | Profile | Friendly username; mutable and should not be used as a unique identifier key. |
| `email` | Contact | Email address supplied by the provider; may change or be unverified. |
| `email_verified` | Attribute verification | Boolean indicating the provider verified the email per its process; does not represent MFA or identity proofing. |
| `phone_number` | Contact | Phone number supplied by the provider in specified format; may change. |
| `phone_number_verified` | Attribute verification | Indicates the provider verified phone number control per its process; does not guarantee long-term ownership. |
| `updated_at` | Profile | Timestamp when profile info was updated; not the authentication time. |
| `birthdate`, `address`, `gender` | Profile | Personal attributes; source and verification level depend on provider. |

### `auth_time`: When Did Authentication Take Place?

`auth_time` indicates the time at which the user was authenticated. It helps the client distinguish a reused SSO session from a fresh authentication. For example, a user signs in to the provider in the morning; hours later they open another application and the provider uses the still-valid SSO session to fulfill the authorization request. A new token may be issued without the user re-entering an authenticator.

If the client needs authentication close to the time of an action, it can request `max_age` in the authorization request. When supported by the provider and the requirement is met, the client inspects `auth_time` in the ID token to confirm the authentication is recent enough. Never assume a newly issued token means the user just authenticated; token issuance time (`iat`) and authentication time (`auth_time`) are two distinct concepts.

### `acr`: Authentication Level/Context

`acr` stands for Authentication Context Class Reference. Its value is meaningful only when the client and provider share the same profile or convention. A string like `urn:example:loa:2` does not carry a universal assurance level without documentation defining enrollment, factors, phishing resistance, recovery, and session lifetime requirements.

The client can send `acr_values` to request one or more authentication contexts. This is a request, not proof that the provider fulfilled it. After token exchange, the client must inspect the actual `acr` against policy. If the provider returns a lower value or omits the required claim, the application must deny the sensitive action or require another authentication step.

### `amr`: Which Methods Were Used?

`amr` stands for Authentication Methods References. Providers may issue values such as `pwd`, `otp`, `mfa`, or profile-specific values. However, never assume all providers use the same set of values or the same classification. For instance, one provider might use `otp` for TOTP, while another uses it for a different kind of code.

If an application needs to make decisions based on `amr`, both parties must agree on meaning, trustworthiness, timing, and issuance conditions. Never simply check whether the `amr` array contains the string `mfa` and conclude with certainty that phishing-resistant authentication or a specific assurance level was achieved.

## `email_verified` Is Not Synonymous with Strong Authentication

The OIDC `email` scope can request the email and `email_verified` claims. When `email_verified` is `true`, the provider asserts that the email was verified under its process. Verification methods may include sending a link or code to the mailbox and requiring the user to confirm.

This is generally useful for:

- Knowing the email address passed the provider's verification process at some point.
- Sending notifications or recovery links under an appropriate policy.
- Supporting account-linking workflows if additional checks and anti-hijacking rules are in place.

However, one cannot infer that:

- The user used MFA during the current sign-in.
- The email belongs to a specific legal individual or represents an organization.
- The mailbox will remain under the same user's control forever.
- The email is an immutable identifier key or can be used to automatically merge accounts.
- The user has permission to access an API, tenant, or record just because the email belongs to a company domain.

Emails can be changed, reassigned, compromised, or shared. If email is used as an account recovery factor, the recovery process must assess risk and must not lower authentication requirements for sensitive actions.

## Attribute Verification and Identity Proofing

Attribute verification answers a specific question about one piece of data: has the email been confirmed, has the phone number been checked via a process, has the address been verified? Identity proofing is broader: the organization checks whether a person is who they claim to be, potentially using documents, authoritative data sources, biometric matching, or in-person/remote verification.

There is no single standard OIDC claim that proves an entire identity proofing process across all providers. Some systems issue custom claims or use `acr` to indicate a proofing profile. During integration, you must know:

1. Which attributes were verified: email, phone number, address, date of birth, or legal identity.
2. Who performed the verification: the OpenID Provider, the owning organization, a third party, or an authoritative data source.
3. Method and timing of verification: email confirmation, document check, in-person comparison, or record check.
4. Assurance level and limitations: under what circumstances it can be spoofed, altered, expired, or require re-verification.
5. Which claims represent the result and how the client verifies source, issuer, audience, expiration, and semantics.

If business logic requires verifying legal identity or representative capacity, do not rely on `name`, `email_verified`, or `phone_number_verified` alone. Use a proofing workflow and evidence approved for that purpose.

## Separating Authentication Strength from Profile Trustworthiness

One can picture a system maintaining two independent evaluation axes:

<table>
  <thead>
    <tr><th></th><th>Unverified profile</th><th>Process-verified profile</th></tr>
  </thead>
  <tbody>
    <tr><th>Basic authentication</th><td>Password sign-in, self-asserted profile</td><td>Basic sign-in, previously verified email or attributes</td></tr>
    <tr><th>Strong authentication</th><td>Passkey/MFA, but profile info has not undergone proofing</td><td>Passkey/MFA and separately verified attributes/identity</td></tr>
  </tbody>
</table>

For example, an account may have strong authentication while its profile has not undergone proofing—suitable for accessing routine personal services, yet insufficient for transactions requiring legal identity. Conversely, a person whose profile was verified at account opening but is using an old SSO session does not mean a large funds transfer was recently authenticated.

This two-axis model avoids two mistakes: using profile information to elevate authentication level, or using strong authentication to assert that all profile data is accurate.

## Requesting Step-Up Authentication Based on Risk

Applications do not necessarily require the highest authentication level for every operation. Actions can be classified by impact and require corresponding evidence:

| Action | Evidence that may be required | Reason |
| --- | --- | --- |
| Viewing name and avatar | Valid login session per normal policy | Low risk; does not modify critical data. |
| Changing contact email | Re-authentication or verifying the new email via contact channel | Changing info can affect recovery and notifications. |
| Changing recovery phone number | Strong authentication, verifying the new number, and possibly a waiting period | Reduces risk of account takeover via recovery channel change. |
| Viewing sensitive financial data | Sufficiently fresh session, appropriate authentication level, and access policy | Reduces risk of stale session abuse. |
| Transferring funds or changing beneficiaries | Step-up authentication, transaction checks, and anti-fraud policy | Action with major financial impact. |
| Granting administrative privileges | Strong authentication, role-based proofing/approval, and governance workflow | Permissions with broad blast radius. |

OIDC provides parameters to request context-based authentication, such as `max_age`, `prompt`, and `acr_values`. The client must check the results in the ID token, especially `auth_time` and `acr` if policy requires them. Sending the request does not prove the provider satisfied it.

Abbreviated authorization request example:

```http
GET /authorize?
  response_type=code&
  client_id=payments-portal&
  scope=openid%20profile&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  state=OPAQUE_RANDOM_STATE&
  nonce=OPAQUE_RANDOM_NONCE&
  max_age=300&
  acr_values=urn%3Aexample%3Aloa%3Astrong
```

`max_age=300` asks the provider to authenticate the user within the specified timeframe per OIDC rules. `acr_values` requests an authentication context as defined by the illustrative profile. The client must verify actual `auth_time` and `acr`, rather than relying only on the request having been sent successfully.

## Never Infer Access Permissions from Profile Claims

OIDC authenticates the user and supplies claims. OAuth 2.0 grants resource access permissions per grant, scope, audience, and policy. Profile claims are not an authorization policy.

For example, a user has:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-82a1",
  "aud": "staff-portal",
  "email": "admin@example.com",
  "email_verified": true,
  "name": "Lan Nguyen"
}
```

One cannot conclude the user is an administrator just because the email has the prefix `admin` or belongs to the `example.com` domain. The API must verify the access token intended for the API and check roles/entitlements from a trusted authorization source. If roles are placed in custom claims, you must define which issuer has authority to issue them, their lifetime, update mechanism, and which audiences are allowed to use them.

Similarly, `phone_number_verified=true` does not automatically grant permission to alter balances or confirm transactions. A verified contact attribute does not replace scopes, per-resource permissions, or business approval steps.

## Protecting Identity and Profile Data

Profile information may contain personal data. Clients should request and store only claims needed for defined purposes.

- Request minimal scopes; do not request `profile`, `email`, `address`, or `phone` if the feature does not need them.
- Distinguish claims in the ID token from data retrieved from the UserInfo endpoint; the UserInfo response must have `sub` matching the verified ID token.
- Verify signature, issuer, audience, expiration, and nonce of the ID token before trusting claims.
- Do not treat profile claims as immutable data; you may need to refresh them from an authoritative source and handle attribute changes.
- Avoid writing emails, phone numbers, addresses, or full tokens to logs unless there is a need and adequate protection.
- Do not use `email` as the sole account-linking key; prefer the `(iss, sub)` pair per OIDC.
- Restrict which people and services can read sensitive attributes; apply appropriate retention limits and deletion processes.
- When a provider changes claims or semantics, update versioned mappings and test before using them for security decisions.

## Practical Example: Updating Profile Info and Transferring Funds

A digital banking application uses OIDC for login. A user holds an ID token containing `email_verified=true`, `phone_number_verified=true`, and an `auth_time` from several hours earlier. The user wants to change their notification phone number and transfer a large sum of money.

**Changing phone number:** the application does not treat the previously verified old number as proof that the user currently still controls that number. It requires re-authentication per policy, verifies the new number through a dedicated workflow, and applies a waiting period or notifies the old channel if risk is high. Once complete, the system updates the profile and verification status of the new number.

**Transferring funds:** the application evaluates authentication freshness via `auth_time` and actual authentication level via `acr`/`amr` agreed with the provider. If the session is too old or fails policy, the application requires step-up authentication. Thereafter, the API still checks the access token, audience, scopes, transaction limits, account permissions, and anti-fraud controls. Verified email/phone numbers do not substitute for these checks.

```mermaid
flowchart TD
    A[User submits sensitive request] --> B[Check session and verified ID token]
    B --> C[Evaluate auth_time and acr/amr per profile]
    C --> D{Meets level and freshness?}
    D -- No --> E[Require step-up authentication]
    E --> F[Verify new authentication result]
    D -- Yes --> F
    F --> G[API verifies access token, audience, and scope]
    G --> H[Check resource permissions and business policy]
    H --> I{Allowed?}
    I -- Yes --> J[Execute action]
    I -- No --> K[Deny and log security event]
```

## Easily Confused Scenarios

| Scenario | Correct conclusion |
| --- | --- |
| User has `email_verified=true` | Provider verified email per its process; does not prove MFA or legal identity. |
| User has `phone_number_verified=true` | Phone number was verified by the provider per its process; does not guarantee long-term control or strong authentication. |
| ID token has `amr` containing `pwd` | Provider recorded password method per defined semantics; not MFA. |
| ID token has `amr` containing `mfa` | Can only be interpreted per the agreed profile/provider; does not automatically prove phishing-resistant authentication. |
| ID token has `acr` | Read value per profile; do not infer assurance level from undocumented names or sequence numbers. |
| Fresh `iat` but old `auth_time` | Token was just issued, yet user authentication may have occurred earlier. |
| Name and email match internal profile | This is a matching signal, not standalone proof of account control or legal identity. |
| User just used a passkey | Provides authenticator-based authentication evidence; does not prove all profile attributes are verified. |
| User underwent proofing earlier | Profile may hold proofing assurance, yet the current action still needs a sufficiently fresh session and authentication per policy. |

## Common Design Mistakes

- **Treating verified email as strong authentication.** `email_verified` speaks to the email attribute, not MFA or current login method.
- **Treating a verified phone number as legal identity.** Phone number control can change and does not prove real-world identity.
- **Using name or username as an account key.** These attributes can change or collide; use `(iss, sub)` to link OIDC identities.
- **Treating `iat` as the time the user authenticated.** `iat` is token issuance time; use `auth_time` when authentication freshness is needed.
- **Trusting `acr`/`amr` without a shared profile.** Values depend on the provider; agree on meanings and assurance levels before using them in policy.
- **Treating sending `acr_values` as having achieved step-up.** That is only a request; verify the result in the token and reject the action if unmet.
- **Inferring roles from email or domain.** Authorization must rely on trusted role/entitlement sources and API policies.
- **Using strong authentication in place of identity proofing.** Passkey/MFA proves control of an authenticator, not legal name or representative capacity.
- **Using old identity proofing in place of fresh authentication.** A proofed profile does not prove the current operator is the account owner if a session is hijacked.
- **Requesting and storing too many claims.** Collect only necessary attributes, with clear purpose and appropriate retention periods.

When designing OIDC, clearly identify which claims describe a profile, which confirm an attribute was checked, which reflect authentication events and context, and which workflows prove real-world identity. Use `auth_time`, `acr`, and `amr` per an agreed profile to evaluate authentication; use profile claims for their proper purposes; and let APIs decide permissions based on access tokens and resource policies. This separation prevents systems from over-inferring from profile data and applies the right level of assurance to each action.
