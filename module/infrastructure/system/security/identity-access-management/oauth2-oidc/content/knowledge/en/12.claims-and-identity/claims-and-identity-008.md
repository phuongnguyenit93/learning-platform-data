# Renaming, Changing Email, and Deleting an Account at the Provider

In OpenID Connect (OIDC), the OpenID Provider (OP) authenticates the user and provides claims describing the identity to the application (Relying Party, RP). Some claims reflect mutable profile attributes, such as display name or email. Other claims serve to identify the subject within the issuer scope, especially **sub**. When a user changes their name, changes their email, or deletes their account at the OP, the RP needs to understand which attributes change, how to recognize the same subject, and how to synchronize its account state.

Crucially, email and name are not durable identifiers. An RP should not use email as an account key or automatically merge two accounts just because they share the same email. OIDC provides **iss** and **sub** to identify the subject per issuer; meanwhile, propagating profile changes, revoking sessions, deleting data, and deprovisioning across applications depend on the provider's capabilities and the organization's integration policies.

## 1. Profile Claims and Subject Identification

OIDC ID tokens and the UserInfo endpoint can provide claims about the user. Common claims include:

| Claim | Meaning | Mutable? | How the RP should use it |
|---|---|---|---|
| **iss** | Issuer that issued the ID token. | Typically fixed per configured OP/tenant. | Combine with sub to define the identifier namespace. |
| **sub** | Subject identifier assigned by the OP within the issuer scope. | Per OIDC, must be stable and never reassigned to another subject within the issuer scope. | Use as the external account-linking key, together with iss. |
| **name** | Full name or display name per claim convention. | Yes. | Profile display; do not use as an account key. |
| **given_name** | Given name. | Yes. | Display or personalization. |
| **family_name** | Family name. | Yes. | Display or personalization. |
| **preferred_username** | Preferred login or username published by the OP. | Yes. | Use only as a label or sign-in info if the provider contract permits; never assume it is immutable. |
| **email** | Email address published by the OP. | Yes. | Use for contact or display per policy; never assume it is a unique, immutable identifier. |
| **email_verified** | OP indicates the email was verified per its process. | Can change along with email and verification status. | Evaluate email status at the time the claim was issued. |
| **phone_number** | Phone number. | Yes. | Use for contact if provided and properly justified. |
| **picture** | Profile picture URL. | Yes. | Use as a display image; never treat the URL as identity proof. |

**sub** is a subject identifier, not a username or email. The RP should store the **(iss, sub)** pair as the reference key to the external identity. The same sub at two different issuers represents two different identities. If the OP uses pairwise subject identifiers, the same person may receive different sub values across different clients/sectors; the RP must adhere to the identifier scope committed by the provider.

Profile claims can change over time. An ID token is a snapshot of claims at the time the token was issued. An old ID token does not automatically update when a user edits their profile at the OP. An RP wanting to display fresh data needs to fetch new claims through a provider-supported flow, such as the UserInfo endpoint or an authenticated synchronization event.

## 2. User Changes Name at the Provider

A name change is typically a profile attribute update, not the creation of a new subject. If a user updates their display name, the OP may return a new **name**, **given_name**, or **family_name** in a subsequently issued ID token or in the next UserInfo response.

The RP should handle a name change as a profile data update attached to the same (iss, sub) pair:

1. Receive new claims from a verified ID token or a valid UserInfo response.
2. Verify the issuer and subject; update only the profile of the account linked to that (iss, sub) pair.
3. Update the name fields permitted for synchronization under the RP's policy.
4. Keep change history if business or audit requirements need to know prior display names.
5. Never change the internal account key solely because the name changed.

Names can collide across many people and can be edited freely. Therefore, never use name, given_name, family_name, or preferred_username as proof to merge accounts. If an application has a legal name requiring verification, there must be a separate authoritative source and verification process; ordinary name claims do not by themselves prove legal identity.

## 3. User Changes Email at the Provider

Email is a contact attribute that can change, be reused, or be unverified. When a user changes their email at the OP, the provider may require verifying the new address before setting email_verified to true. The RP should distinguish at least three scenarios:

- The email changed and was verified by the provider.
- The email changed but has not been verified.
- The provider does not supply the email claim or does not allow the RP to read it.

The RP should use email only for purposes permitted by the user and organization. If email is used to send critical notifications, require an appropriate verification status. If email is used as a local login name, the RP must have procedures for handling duplicates, address changes, and verifying control of the new email.

### Safe Email Update Flow

1. The OP authenticates the user under an appropriate policy before allowing an email change; sensitive operations may require re-authentication or MFA.
2. The OP verifies control of the new email according to the provider's process.
3. The OP updates the email claim and email_verified status based on the verification result.
4. The RP receives new claims from a verified OIDC source linked to the exact (iss, sub) pair.
5. The RP updates the contact email or profile info, handles conflicts per its own rules, and notifies about the change if needed.
6. If the new email is already attached to another RP account, halt any automatic process and require a verified account-linking/recovery workflow.

Never automatically transfer ownership of an RP account to whoever holds a new email based solely on the email string. Someone else may acquire an old email address, or a provider may allow email changes. The external identifier remains (iss, sub) if the OP preserves the subject.

### Meaning and Limits of email_verified

**email_verified: true** indicates the OP asserts that the corresponding email address was verified according to the OP's process. This claim does not mean the email is an immutable identifier, does not guarantee the user still controls the mailbox forever, and does not replace dedicated verification controls the RP needs for high-risk transactions.

The RP should treat email and email_verified as point-in-time state when the claim was issued. When an email changes, the RP must ingest the new data and stop treating the old email as a verified address for new contact purposes.

## 4. What Does Deleting an Account at the Provider Mean?

When a user deletes an account at the OP, the provider may disable the login account, delete or hide the profile, revoke sessions and tokens, or retain certain data under legal/operational policies. Exact handling varies across providers.

OIDC Core standardizes authentication and claim exchange, but does not define a mandatory universal event sent to every RP when a user deletes an account at the OP. Therefore, an RP cannot assume that deletion at the provider automatically deletes local accounts, business data, sessions, or tokens in the RP's system.

The RP needs an explicit account lifecycle workflow. This workflow can receive signals from provider-specific webhooks/events, SCIM or an identity governance system, support notifications, or periodic reconciliation. Every mechanism must authenticate the source and prevent duplicate processing; never trust an account deletion request solely because it contains an email or user ID.

### States to Distinguish

| State at the provider | Possible meaning | Action to consider at the RP |
|---|---|---|
| Account locked/suspended | The user is temporarily prevented from signing in. | Pause new sign-ins; consider invalidating active sessions based on risk level. |
| Consent revoked | The client is no longer allowed to use certain granted permissions. | Stop using revoked permissions; handle access/refresh tokens via revocation mechanisms and policy. |
| Login session terminated | The OP session or SSO session was closed. | Synchronize logout if the integration supports it; do not assume all RP sessions terminate automatically. |
| Account deleted | The identity at the OP is no longer active or is undergoing deletion. | Deprovision the linked account, revoke local sessions/tokens, and apply data policies. |
| Account restored | The provider allows restoration within a grace period. | Reactivate only after verifying the exact subject and organizational policy. |

Account lock, consent revocation, logout, and account deletion are distinct events. Do not collapse them into a single inactive flag without preserving the reason and timestamp, because subsequent actions may differ.

## 5. Synchronizing Changes Between OP and RP

An integration can update profiles when the user signs in again, by calling the UserInfo endpoint, by receiving events from the provider, or through scheduled reconciliation. No single approach fits every provider; the RP must define the authoritative data source for each attribute and acceptable synchronization latency.

| Sync method | When appropriate | Control points |
|---|---|---|
| Update at sign-in | Name/email changes do not require immediate synchronization. | ID token must be verified; old tokens do not reflect new changes. |
| UserInfo endpoint | The RP needs fresh claims after obtaining a valid access token. | Send access token over TLS; verify sub in UserInfo matches sub of the verified ID token. |
| Provider webhook or event | Changes must be received near real-time. | Verify sender signature/origin, prevent replay, process idempotently, and control event ordering. |
| SCIM or identity governance system | Organization needs to provision/deprovision accounts across multiple apps. | Authenticate API, authorize access, audit, and handle retries/conflicts. |
| Periodic reconciliation | Provider lacks events or drift detection is needed. | Restrict access rights, track last sync, and handle accounts that no longer exist. |

### Using UserInfo to Update Claims

The UserInfo endpoint accepts an access token and returns user claims per granted scopes/permissions. When the RP receives a UserInfo response, it must check that the sub claim matches sub in the verified ID token of the same session exactly. If they do not match, the RP must discard the response because it may be receiving data for a different subject.

Never use a UserInfo response that is not bound to the current session and token to update a profile. The access token must be intended for the right OP/resource, and the connection must use TLS. The RP requests and stores only the claims it needs.

### Change Events and Replay Protection

If a provider sends events for email changes, account locks, or account deletions, the RP must verify that the event originates from a trusted source using signatures, mTLS, API credentials, or whatever mechanism the integration contract specifies. Events should carry a unique identifier, timestamp, and appropriate subject/issuer so the RP can prevent duplicate processing.

The RP should design handlers to be idempotent: receiving the same event again must not produce unintended side effects. If events arrive out of order, the RP must apply deterministic versioning or timestamp rules and never allow an older event to reactivate a deleted account.

## 6. Session and Token Management After Identity Changes

Changing a name or email does not typically require terminating a session. However, changing a recovery email, altering security details, suspected compromise, or deleting an account may require re-authentication, session revocation, or token blocking.

Upon receiving a verified account deletion/lock event, the RP should evaluate:

- Which application sessions are active and whether they must terminate immediately.
- Which refresh tokens can still mint new access tokens.
- Whether current access tokens are opaque or JWTs and how resource servers detect revocation.
- Whether APIs check current account or session status for sensitive operations.
- Whether downstream services hold stale permission or profile caches that need invalidation.

Opaque access tokens can generally be invalidated centrally if resource servers introspect current status. Self-contained JWTs can continue passing signature validation until expiration unless APIs perform additional status checks. Therefore, when rapid deprovisioning is needed, organizations can combine refresh token revocation, access token revocation/introspection, short token lifetimes, denylists, or account-status checks at APIs.

Logging out of the OP does not necessarily mean logging out of every RP; similarly, deleting an account at the OP does not automatically delete sessions and data across every application. Concrete logout/deprovision contracts between systems are required.

## 7. Deleting Accounts and Data at the RP

When receiving an account deletion request from a provider or user, the RP must determine which data to delete and which data must be retained under legal, accounting, safety, or audit obligations. Deleting a login identity does not necessarily mean every business record is immediately erased.

A deprovisioning workflow may include:

1. Verify the request and the associated (iss, sub) subject.
2. Mark the RP account as deprovisioning or disallow new logins.
3. Revoke local sessions, refresh tokens, and RP-managed credentials; emit signals to related services.
4. Block API access based on account status, even if old access tokens have not yet expired.
5. Handle personal data per policy: delete, anonymize, or retain legally mandated portions.
6. Remove links to the provider and other accounts/applications per verified procedures.
7. Log the minimal necessary audit event without retaining extra sensitive data beyond legitimate purposes.
8. Complete deprovisioning with mechanisms for retries, partial failures, or valid restoration requests.

Do not delete the (iss, sub) link record before completing revocation and audit steps if doing so causes the system to lose track of which tokens or sessions belong to the account. A minimal tombstone containing no unnecessary profile data can be retained to prevent an old account from being unintentionally recreated.

## 8. Account Linking and Takeover Risks

A common scenario occurs when a user changes their email at the provider and then signs in to the RP with the new email. If the RP looks up accounts solely by email, the application may mistakenly attach the new identity to an old account or someone else's account.

Safety principles:

- Link external identities using (iss, sub), not email or name.
- If an RP account needs to link an additional provider, require the signed-in user to re-authenticate and explicitly confirm the action.
- Verify control of both the current RP account and the new provider identity commensurate with risk.
- Never automatically merge accounts solely because emails match, even when email_verified is true, unless a reviewed and explicitly confirmed linking policy exists.
- If sub changes due to tenant migration, pairwise sector change, or provider migration, treat it as a dedicated migration/linking workflow with evidence, rather than inferring from email.
- Log audit events for linking, unlinking, email changes, and deprovisioning.

Example: RP account A is linked to iss=https://login.example.net and sub=U-100. The user changes their email from old@example.net to new@example.net; the provider keeps sub=U-100. The RP updates the email on the same account A. Later, another person acquires old@example.net and signs in with sub=U-900; the RP must create or link an account via a new flow, never hand account A to that person.

## 9. Privacy and Claim Minimization

Name, email, phone number, photo, and profile attributes are personal data. An RP should request only the scopes and claims needed for actual functionality, explain the collection purpose, limit retention time, and control internal access.

Recommended practices:

- Do not request profile or email if the application does not need those claims.
- Do not copy the entire UserInfo response into every downstream system.
- Separate linking identifiers from profile data; use the RP's internal ID for business relationships.
- Limit logging of emails and personal claims; mask or strip unnecessary data from logs/traces.
- When an email changes, update where it is used per purpose; do not let stale copies persist indefinitely in caches and secondary systems.
- When an account is deleted, execute deletion/anonymization per policy and record which portions must be retained.

sub can also be sensitive identifying data. Do not expose subject identifiers in URLs, uncontrolled logs, or widely shared documents. If using pairwise subjects, do not attempt to correlate different values to one user without a provider- and user-authorized linking mechanism.

## 10. End-to-End Integration Example

An organization uses the OP https://id.example.net for a task management application. When an employee signs in, the RP verifies the ID token, extracts the (iss, sub) pair, and creates an internal account. The RP fetches name and email under approved scopes.

A few months later, the employee changes their name and email at the OP. At the next sign-in, the RP receives a new verified ID token and calls UserInfo with a valid access token. The RP confirms that sub in UserInfo matches the ID token, then updates name and email on the existing internal account. The (iss, sub) linking key remains unchanged.

Later, the employee requests account deletion at the provider. The OP emits a signed deprovision event per the integration contract. The RP verifies the source, prevents duplicate processing, and locates the exact account using issuer/subject. The RP blocks new logins, revokes sessions and refresh tokens, updates status at the API, and processes data per retention policy. Downstream services receive corresponding events to invalidate caches and permissions. If a service is temporarily unavailable, the event is retried; a tombstone prevents the account from being recreated when old callbacks or tokens arrive.

This example shows that renaming/changing email is typically an attribute update for the same subject, whereas account deletion is a deprovisioning workflow affecting sessions, tokens, permissions, and data across multiple systems.

## 11. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using email as the account key | Email changes or email reuse can confuse subjects. | Use (iss, sub) as the external identity linking key. |
| Using name or preferred_username as a stable identifier | Name changes can create a new account or overwrite the wrong one. | Use these claims only for display per contract. |
| Trusting an old ID token to reflect the current profile | RP keeps stale name/email. | Obtain fresh claims via verified tokens/UserInfo/events. |
| Treating email_verified as permanent proof | An old email may no longer belong to the user. | Treat verification status as point-in-time and handle email changes. |
| Auto-merging accounts on matching email | Can lead to account takeover or data exposure. | Require re-authentication and controlled account linking. |
| Assuming deletion at OP deletes at RP | Local sessions, tokens, and data remain active. | Build event/deprovision workflows and reconciliation. |
| Deleting only the profile while keeping refresh tokens | Tokens can continue generating access permissions. | Revoke credentials, terminate sessions, and update API status. |
| Trusting unauthenticated webhooks | Attackers can lock or delete other users' accounts. | Verify sender signature/origin, prevent replay, and audit. |
| Non-idempotent event handling | Retries can repeat effects or reactivate an account. | Use event IDs, versions, and idempotent handlers. |
| Storing all unnecessary claims | Increases data exposure risk and violates minimization principles. | Request/store only claims serving functionality. |

## 12. Principles to Remember

1. name, email, and preferred_username are mutable attributes; never use them as durable identifier keys.
2. Use the (iss, sub) pair to link an RP account to a subject at the provider; understand public/pairwise subject scopes.
3. An ID token is a snapshot of claims at issuance time; to get fresh data, fetch from a verified OIDC/provider source.
4. When using UserInfo, sub must match sub of the verified ID token in the same context exactly.
5. email_verified is the OP's assertion of email verification status at claim issuance time; it does not make email an immutable identifier.
6. OIDC does not define a mandatory universal account-deletion event delivered to every RP; lifecycle/deprovisioning mechanisms are needed per integration contract.
7. Account deletion must handle sessions, refresh/access tokens, API permissions, data, and downstream systems per policy.
8. Never automatically merge accounts by email; linking a new provider requires controlled authentication and confirmation.
9. Request, synchronize, and store only necessary claims; protect profile data in logs, caches, and auxiliary systems.

When designing an OIDC integration, separate subject identification from profile attributes, define the authoritative data source for each claim, and explicitly specify how the RP detects name changes, email changes, account locks, or account deletions at the provider. Doing so ensures profile updates do not break account links and deprovisioning terminates access across the entire system under the agreed policy.
