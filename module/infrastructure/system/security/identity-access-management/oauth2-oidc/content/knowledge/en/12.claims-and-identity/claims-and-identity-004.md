# Email, email_verified, and Limits of Using Email as an Account Key

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Claims and Identity** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

In OpenID Connect (OIDC), `email` is the claim containing the End-User's email address; `email_verified` indicates whether the OpenID Provider (OP) has performed a verification step for control of that address according to the OIDC definition. These two claims are useful for communication and certain account workflows, but email addresses can change, be reassigned to someone else, or appear across multiple systems with different normalization rules. Therefore, email is not a durable account identifier key.

OIDC provides user identification via the **`iss` + `sub`** pair: the issuer identifies the OP issuing the claims, and the subject identifies the user within that issuer's scope. Applications should map this pair to their own immutable internal account ID. Email is a contact attribute or login handle depending on product policy; it should not be used as a primary key or to automatically merge accounts just because two identities share the same email.

After this lesson, learners can:

- Explain the meaning and limitations of `email` and `email_verified` in OIDC.
- Distinguish an OP-verified email from user identity and access permissions.
- Use `iss` + `sub` to identify an OIDC account stably within the proper issuer scope.
- Design external account linking without automatically merging by email.
- Establish safe rules for updating, normalizing, signing in, and recovering accounts using email.
- Handle cases where claims are missing, `email_verified=false`, or an email changes or is reused.

## The `email` and `email_verified` Claims in OIDC

OIDC defines `email` and `email_verified` as Standard Claims of the End-User.

- **`email`**: the user's email address, commonly used for communication or display. The claim may be absent if the OP does not have the data, does not share it based on scope/consent, or OP policy does not allow it.
- **`email_verified`**: a Boolean value indicating whether the OP has taken affirmative steps to verify that the user controlled the email address at the time of verification. `true` means the OP verified it according to its process; `false` means the OP has not verified that address.

Clients typically request the `email` scope in the authorization request to ask for email claims:

```text
scope=openid profile email
```

Scope is only a request for a data range. Sending `email` does not guarantee the OP will return both claims; consent, available data, and OP policy still determine the outcome. The claims may appear in the ID Token or UserInfo response depending on the provider and issuance method.

Example ID Token payload after signature and security claims have been verified:

```json
{
  "iss": "https://identity.example",
  "sub": "00u8f2a1b9c7",
  "aud": "project-web-client",
  "exp": 1893456000,
  "iat": 1893452400,
  "email": "mai@example.net",
  "email_verified": true
}
```

This is illustrative data. An application must not simply decode the JWT and trust `email_verified`; it must verify the ID Token per OIDC before using any claim.

### Exact Meaning of `email_verified=true`

`email_verified=true` is an assertion by the OP that the OP performed steps to verify control of the email address at the time of verification. The verification method may be sending a confirmation link or code, or another process managed by the OP.

This claim **does not guarantee** that:

- The user still controls the mailbox at the moment the application processes the request.
- The email address is unique across the entire Internet or unique across all OPs.
- The email is a legal identity, real name, or proof of a specific person.
- The email account has not been compromised.
- The email will not be reclaimed by the provider or reassigned to someone else in the future.
- The user has permission to access a specific tenant, organization, document, or resource.

Therefore, `email_verified=true` is a signal about an email attribute supplied by a trusted issuer, not a general identity certificate and not an authorization decision.

### How Do `false` and a Missing Claim Differ?

| State | Safe interpretation |
|---|---|
| `email_verified: true` | The OP asserts it has verified control of the email according to its process. |
| `email_verified: false` | The OP indicates the email has not been verified. Do not use this email as the basis for workflows requiring a verified email. |
| `email_verified` absent | No verification assertion is in the response. Do not infer `true` or `false`; treat the status as unknown/unproven. |
| `email` absent | No email address is available to use. Do not fill it in from an untrusted source or infer it from `sub`. |

Applications must clearly distinguish "unverified" from "verified". If a feature requires a verified email, accept only `true` from a verified ID Token/UserInfo and from an issuer trusted under policy. Never convert a missing value to `true` just to avoid interrupting the user experience.

## Why Is Email Not a Durable Account Key?

Email was designed for communication and mail routing. It was not designed to serve as an immutable account identifier across systems.

### Email Can Change

Users can change their email address due to changes in employment, provider, domain name, family status, or privacy needs. The OP can update the `email` claim while keeping `sub` unchanged. If an application uses email as its primary key, an email change can cause the account to be treated as a new user, break data links, or create duplicate records for the same person.

### Email Can Be Reused

An email provider or organization can reclaim a former user's address and assign it to someone else. If the application treats matching emails as the same account, the new recipient may be mistakenly attached to the previous person's data, history, or permissions.

For example: employee A leaves the company; the work email account `linh@company.example` is reclaimed and later assigned to employee B. If the application system uses email as a unique key and automatically recognizes B as A, B could gain unintended access to A's documents or history.

### Email Is Not Unique Across Issuers

Two different OPs can issue the same email string for two different accounts. An email `mai@example.net` at OP A does not prove that an account with the same email at OP B is the same identity. Even within a single OP, how aliases, email domains, and reassignment policies are managed depends on the provider.

### Email Normalization Is Not Trivial

Systems often want to normalize emails for lookup or uniqueness constraints, but over-normalization can merge two distinct addresses:

- The domain part is case-insensitive per DNS rules, whereas the local-part may formally be case-sensitive; providers typically have their own policies.
- Some providers treat dots or `+tag` suffixes as aliases; this rule does not apply universally across all domains.
- Internationalized addresses, Unicode, and IDNs can have multiple representations; use appropriate normalization libraries and rules.
- Do not strip dots, drop `+tag`, or convert every string into a single canonical form without knowing the domain's policy.

If a product requires a unique email for sign-in, define a documented, consistent normalization rule aligned with supported address policies. Use email as a mutable login handle, not as an internal account ID.

## OIDC Identification: Using `iss` and `sub`

OIDC provides two core claims for identifying a subject:

- **`iss` (issuer)**: identifies the OP that issued the ID Token. The RP must verify that the issuer matches the trusted configured/discovered issuer exactly.
- **`sub` (subject)**: the End-User identifier assigned by the issuer. Within the issuer scope, this value is a unique identifier and must not be reused for another End-User per OIDC.

Because `sub` is meaningful only within the scope of the issuer, the external identification key should be the `(iss, sub)` pair, not `sub` alone or `email` alone.

Example data model:

```text
ExternalIdentity
  issuer       = https://identity.example
  subject      = 00u8f2a1b9c7
  account_id   = acct_7b23d1

Account
  account_id   = acct_7b23d1
  display_name = Mai Nguyen
  email        = mai@example.net
```

`account_id` is generated and managed by the application. The external identity record maps the issuer/subject pair to the internal account. Email can be updated without changing the account ID or the external identity key.

### Public Subject and Pairwise Subject

An OP may issue public subjects or pairwise subjects:

- **Public subject**: the same user can have the same `sub` across multiple clients of the same OP.
- **Pairwise subject**: the OP issues different `sub` values per sector/client group to limit RPs from linking user activity with one another.

Because pairwise subjects can differ between clients, an application must not assume that two different `sub` values at two clients or two OPs belong to the same person. Linking requires an explicit proof process and user consent.

### `sub` Must Also Be Used in the Right Context

An RP only trusts `sub` after verifying the ID Token: signature, issuer, audience, expiration, nonce, and relevant OIDC conditions. Never accept `sub` from a query parameter, form field, or browser-supplied header and treat it as an authenticated identity.

If the application calls the UserInfo Endpoint, the UserInfo response must contain a `sub` matching `sub` in the verified ID Token. If they do not match, the RP must refuse to combine the data because the response may belong to a different subject.

## Designing Secure Account Linking

Account linking is the process of attaching an identity from an external OP to an existing internal account. Never auto-link solely because email claims match, even when `email_verified=true`.

A secure linking flow may include:

1. The user is already signed in to the internal account to be linked.
2. The application requires re-authentication or confirmation steps commensurate with the risk level.
3. The user explicitly selects the external OP/account to link.
4. The application runs an OIDC Authorization Code Flow with dedicated PKCE, state, and nonce.
5. The RP fully verifies the ID Token, extracts the `(iss, sub)` pair, and checks that this pair is not already attached to another account.
6. The application clearly displays the identity/issuer to be linked and asks the user to confirm.
7. Saves the external identity to the current account with a unique constraint on `(issuer, subject)`.
8. Logs an audit event and notifies the user per security policy.

If the external identity is already attached to another account, do not automatically transfer or merge data. A controlled account recovery/merge workflow is required, verifying ownership of both accounts and resolving data conflicts.

### Risk Scenario When Auto-Linking by Email

Suppose an application already has an internal account `mai@example.net`. An attacker signs in with another OP that can issue the same email because its email verification process is untrustworthy or the email was reassigned. If the application auto-links by email, the attacker's identity can be attached to the real user's account.

Even when the OP is trusted and `email_verified=true`, auto-linking still requires policy evaluation: which issuers are allowed, which domains the email belongs to, how the provider guarantees address lifecycle, and whether the user proves ownership of the current internal account. The `(iss, sub)` pair combined with an explicit linking workflow prevents matching emails from causing mis-merged identities.

## Using Email in Sign-In and Account Recovery

Email remains useful as a sign-in handle or contact channel if the product defines appropriate policies. Separate three roles:

| Role | Safe usage |
|---|---|
| Internal account identifier | Use an immutable internal account ID. Do not use email as the primary key. |
| Sign-in handle | Email may be used as a login handle if uniqueness/normalization, update, and verification rules are clearly defined. |
| Contact/recovery channel | Use a verified email per policy, while adding risk controls and change notifications. |

### When a User Changes Email

An email change workflow should verify the new address before making it the primary contact address. For high-risk changes, require re-authentication, send notifications to the old address, apply a waiting period, or add confirmation steps. Never automatically change the internal account ID or external identity links solely because the `email` claim changed.

### When Using Email for Account Recovery

Email can serve as a recovery channel, but a mailbox can be compromised. Do not treat `email_verified=true` as a guarantee that the email is still safe at recovery time. Recovery workflows should use single-use tokens, short lifetimes, rate limits, post-change notifications, and heightened checks for privileged accounts or anomalous behavior.

Never send passwords or access tokens via email. Recovery links must have high entropy, be bound to the exact account and purpose, and be single-use; avoid letting tokens appear in logs or analytics.

## Email Claims from ID Token and UserInfo

An RP can receive email in the ID Token or call the UserInfo Endpoint using an access token with appropriate permissions. Regardless of source, the data must be verified in the proper context:

- For ID Token: verify signature, `iss`, `aud`, expiration, nonce, and OIDC conditions before reading claims.
- For UserInfo: send the access token to the trusted issuer's UserInfo Endpoint over HTTPS; verify the response per the applicable profile and confirm `sub` matches the ID Token.
- Never mix email claims from two different issuers or two different subjects just because the email strings match.
- If email changes between the ID Token and UserInfo or across logins, treat it as an attribute update requiring policy, not as an automatic change of account ownership.

Example UserInfo response:

```json
{
  "sub": "00u8f2a1b9c7",
  "email": "mai@example.net",
  "email_verified": true
}
```

If the verified ID Token has `sub=00u8f2a1b9c7` but UserInfo returns a different `sub`, the RP must not use the email in that response to update the current account.

## Common Design Mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| Using email as primary key | Email changes or email reassignment can break links or misassign data | Use an internal account ID; store external identities via `(iss, sub)`. |
| Auto-linking accounts solely because emails match | Attackers can hijack or mis-link accounts | Require explicit user-initiated linking, re-authentication, and two-sided verification per policy. |
| Treating `email_verified=true` as legal identity | Misassigning trust level to a contact address | Understand the claim properly: the OP verified email control at verification time. |
| Treating a missing claim as `true` | Unverified emails get used for sensitive functions | Distinguish true, false, and absent; require true when policy demands it. |
| Using `sub` alone without storing `iss` | Two issuers can issue the same subject string | Store the issuer/subject pair and verify the issuer. |
| Merging UserInfo solely by email | Data could come from a different subject | Verify UserInfo `sub` matches ID Token `sub`. |
| Over-normalizing emails | Two distinct addresses can be collapsed into one | Use explicit normalization rules; do not apply provider-specific alias rules across all domains. |
| Using email domain as proof of membership | Email domains may not reflect current organizational permissions | Verify membership via directory/IdP or a trusted governance process. |
| Using email as the sole authentication factor for recovery | A compromised mailbox can lead to account takeover | Add recovery controls, rate limits, step-up authentication, and change notifications. |

## End-to-End Example

A project management application allows sign-in via two OPs: an organizational OP and a personal OP. Internal accounts are created with their own `account_id`.

1. The user signs in via the organizational OP. The RP verifies the ID Token and receives `iss=https://login.company.example`, `sub=emp-8421`, `email=mai@company.example`, `email_verified=true`.
2. The RP looks up the external identity by the `(iss, sub)` pair. If it already exists, the RP loads the corresponding internal account; if not, the application executes the account creation/linking workflow per policy.
3. The user changes their work email to a new address. The OP updates the email claim while keeping the subject. The RP updates the contact attribute after applying the verification workflow, while the account ID and external identity remain unchanged.
4. The user later signs in via the personal OP using the same email. Even though the email matches and the provider returns `email_verified=true`, the RP does not auto-link. The user must sign in to the current account, explicitly select linking, and complete verification.
5. The RP verifies that the new `(iss, sub)` pair is not attached to another account, then stores the link and writes an audit event.

If the personal OP returns `email_verified` as missing or `false`, the RP does not treat the email as verified. If UserInfo returns a `sub` different from the ID Token, the RP rejects the response. These rules keep identity stable even while email addresses change.

## Key Principles to Remember

- `email` is a mutable contact attribute; `email_verified` is the OP's assertion that it verified email control at verification time.
- `email_verified=true` does not prove legal identity, current mailbox control, global uniqueness, or resource access permissions.
- Both `email_verified=false` and a missing claim fail a policy requiring a verified email; never default missing to true.
- Use the `(iss, sub)` pair as the external OIDC identity recognition key; map it to an immutable internal account ID.
- Never automatically merge or link accounts solely because emails match, even when the email is marked verified.
- Normalize emails under clear policies; do not apply one provider's alias rules to every domain.
- Verify the ID Token/UserInfo before using claims; UserInfo `sub` must match ID Token `sub`.
- When an email changes or is used for recovery, apply verification, risk controls, and appropriate notifications; never let email determine business permissions.
