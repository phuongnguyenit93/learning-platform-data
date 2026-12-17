# Identifying Users by Issuer-Subject

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, an application may accept sign-ins from multiple OpenID Providers (OPs), such as individual organizations' identity providers, an enterprise identity provider, and a provider for personal user accounts. The application needs a stable identifier key to know which internal account the current sign-in corresponds to. With OpenID Connect (OIDC), this key is the **issuer-subject pair `(iss, sub)`** in a verified ID token.

The issuer (`iss`) indicates which issuer minted the ID token; the subject (`sub`) is the principal identifier assigned by that issuer. Together, these two values identify a subject within that issuer's scope. Never use `sub`, email, username, or display name alone as a global identifier key. Two different issuers can assign the exact same `sub` string to two different people; a single person may also have an email that changes or overlaps across systems.

In a multi-tenant system, separate three concepts: **external identity**, identified by `(iss, sub)`; **internal user**, the application's business account; and **tenant membership**, indicating which organizations the user may join and with what permissions. Successful authentication confirms an identity from an issuer, but it does not automatically grant access to every tenant. The application must map the identity to an internal user and then separately evaluate membership and authorization policies.

This topic falls within OAuth 2.0 security for authorization and OpenID Connect for authentication, including authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, sessions, consent, refresh, and revocation across web, mobile, and services. This is cross-platform protocol and architectural knowledge; it does not depend on Java, Spring, or Spring Security.

## 1. Why Is the Issuer-Subject Pair Needed?

Suppose two organizations use two different OPs:

| Issuer | Subject | Meaning |
|---|---|---|
| https://id.northwind.example | user-1042 | A user at Northwind |
| https://login.contoso.example | user-1042 | A different user at Contoso |

If the application stores only `sub=user-1042`, the two identities will be collapsed into one. The `(iss, sub)` pair distinguishes them.

OIDC defines `sub` as an issuer-assigned subject identifier that is locally unique within the issuer's scope and never reassigned by that issuer to another subject. Therefore, the application's identifier key must combine both issuer and subject:

~~~text
external_identity_key = (issuer, subject)
~~~

This pair identifies the OIDC subject relative to the issuer and the subject identifier type received by the client. It is not a password, not an email, and does not itself represent tenant access permissions.

## 2. Role of the `iss` and `sub` Claims in an ID Token

An ID token is a JWT following the OIDC profile. Illustrative payload:

~~~json
{
  "iss": "https://id.northwind.example",
  "sub": "00u8x7m2p4",
  "aud": "mobile-client-42",
  "exp": 1790000000,
  "iat": 1789996400,
  "nonce": "transaction-nonce"
}
~~~

- `iss`: issuer identifier of the OP that issued the token.
- `sub`: subject identifier assigned by the issuer.
- `aud`: audience, typically containing the OIDC client's `client_id`.
- `exp`: token expiration timestamp.
- `iat`: timestamp when the token was issued.
- `nonce`: value binding the ID token to the authentication request when the client sent a `nonce`.

The application may use `iss` and `sub` as identity data only after successfully verifying the ID token. Base64URL-decoding to read the payload does not verify the signature and does not establish a trustworthy identity.

## 3. Verifying the ID Token Before Creating an Identity

Before mapping the user, the OIDC client must verify the ID token per OIDC Core and the issuer configuration:

1. Verify the signature using the issuer's trusted key and an allowed algorithm.
2. Match `iss` exactly against the issuer selected for the transaction.
3. Verify that `aud` contains the application's `client_id`.
4. Verify `azp` when required by OIDC rules, especially when multiple audiences are present.
5. Verify `exp`, `iat`, and time claims per policy.
6. Verify that `nonce` matches the value stored by the client for the authentication request if the request included a `nonce`.
7. Apply additional flow-specific checks, such as `auth_time` when `max_age` is used.

Only after all mandatory checks succeed should the application use the `(iss, sub)` pair to look up the external identity. If the token has the wrong issuer, audience, or `nonce`, sign-in must be rejected; never fall back to matching by email.

## 4. Do Not Use Email or Username as the Identifier Key

Email and username are profile attributes, not durable OIDC identifier keys:

- Users can change emails when switching companies or changing names.
- Emails can be reassigned to new employees after former employees leave an organization.
- Two issuers can assign the same email to two different identities.
- An issuer may not guarantee that an email is verified or unique.
- Usernames may be unique only within a single tenant or a single system.
- The `email` claim may not be provided in every flow or scope.

Even when `email_verified=true`, that reflects only the issuer's email verification status under its own policy at issuance time. It does not prove that two accounts across two issuers belong to the same person, nor is it sufficient to automatically merge internal accounts.

Emails may be stored for display, contact, or search per policy. However, the login binding key must still rely on issuer-subject or a verified account linking workflow.

## 5. Distinguishing External Identity, Internal User, and Tenant Membership

A multi-tenant model should separate external identity data from business accounts and permissions:

| Entity | Purpose | Example |
|---|---|---|
| External identity | Records an OP-issued identity | `iss=https://id.northwind.example`, `sub=00u8x7m2p4` |
| Internal user | User account inside the application | `user_id=usr_8391` |
| Tenant | Organization or data space | `tenant_id=northwind` |
| Tenant membership | Links a user to a tenant along with status/permissions | `usr_8391` is a member of `northwind` |
| Role/permission | Business permissions within the tenant scope | `invoice-reader` at `northwind` |

One internal user can link to multiple external identities if the product supports multiple sign-in methods. One internal user can also be a member of multiple tenants. These two relationships must be managed independently.

Never extract `tenant_id` from `sub` or infer a tenant solely from an email domain. Tenant membership must be granted through provisioning, invitations, federation mappings, or verified administration.

## 6. Recommended Data Model

A conceptual schema:

~~~sql
CREATE TABLE external_identity (
  identity_id       VARCHAR(64) PRIMARY KEY,
  issuer            TEXT NOT NULL,
  subject           TEXT NOT NULL,
  internal_user_id  VARCHAR(64) NOT NULL,
  created_at        TIMESTAMP NOT NULL,
  last_login_at     TIMESTAMP,
  UNIQUE (issuer, subject)
);

CREATE TABLE tenant_membership (
  tenant_id         VARCHAR(64) NOT NULL,
  internal_user_id  VARCHAR(64) NOT NULL,
  status            VARCHAR(24) NOT NULL,
  created_at        TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, internal_user_id)
);
~~~

The crucial element is the unique constraint on `(issuer, subject)`. It prevents two concurrent sign-in requests from creating two different mappings for the same external identity.

In larger systems, you can add an issuer registry, tenant-specific federation configurations, audit history, and role assignment tables. Do not store access tokens or refresh tokens in the `external_identity` table as if they were identifiers. Tokens have different lifecycles and purposes than identity mappings.

## 7. One Issuer Serving Multiple Tenants

One OP can authenticate users belonging to multiple organizations. In that case, the same issuer may assign different subjects to users; the application needs to determine tenant membership after identifying the user.

Example:

~~~text
Issuer: https://login.enterprise.example
Subject: 8f29a1
Internal user: usr-8391

Memberships:
- tenant-northwind: active
- tenant-contoso: invited
- tenant-fabrikam: revoked
~~~

Successful authentication only resolves `usr-8391`. The application must still verify whether the requested tenant has an active membership. A revoked membership must not be reinstated simply because the user signed in successfully again.

If the same OP manages multiple organizations and the token contains an organization/tenant claim, use that claim only when the issuer has a clear trust contract, the claim is verified, and the mapping is configured. Never trust a `tenant_id` query parameter sent directly by a browser or mobile client.

## 8. Dedicated Issuer per Tenant

Another model gives each organization its own OP:

~~~mermaid
flowchart TD
    U[User] --> C[OIDC client]
    C --> R{Select configured issuer}
    R --> A[OP Northwind]
    R --> B[OP Contoso]
    A --> V[Validate ID token]
    B --> V
    V --> K[Lookup via iss + sub pair]
    K --> M[Internal user]
    M --> T[Check tenant membership]
    T --> P[Authorization policy]
~~~

The `(iss, sub)` pair keeps identities distinct even if OPs emit the same subject string. The application must manage an issuer registry, client registrations, discovery metadata, and JWKS keys per issuer.

Never accept an arbitrary issuer entered by a user and automatically trust it. Onboarding a new issuer requires verifying the domain/organization, configuring redirect URIs, client registration, policies, and a revocation workflow.

## 9. Safe Issuer Selection in a Multi-Issuer Environment

If the application supports multiple issuers, select the issuer before verifying the ID token using a trusted source, for example:

- A tenant selected by the user in the application that already has an issuer mapping.
- A sign-in domain looked up via a governed directory, used solely as a routing hint.
- A pre-configured client/organization in the deployment.
- A verified discovery/federation registry.

Never read `iss` from an unverified ID token and use that URL to automatically download a discovery document or JWKS. That creates an inverted trust loop and opens the door to SSRF or issuer injection.

After selecting an issuer from the allowlist, the client fetches metadata/JWKS from trusted endpoints and then verifies that the `iss` claim in the ID token matches the selected issuer exactly. For authorization responses from multiple ASs, use issuer identification per RFC 9207 when supported or dedicated redirect URIs per issuer.

## 10. Exact Issuer Matching

An issuer identifier is a security-sensitive identifier value. Issuer comparison must follow the configured value and OIDC rules without arbitrarily normalizing strings to "help" them match.

Do not automatically:

- Lowercase the issuer.
- Strip trailing `/` characters from the URL.
- Switch HTTP to HTTPS or vice versa.
- Decode/re-encode the path.
- Strip ports or add default ports.
- Follow redirects to another issuer and treat it as the same issuer.

For example, if the expected configuration is `https://id.example.com/tenant-a`, the `iss` claim must match that exact issuer identifier. Another issuer differing only in path or slash must still be treated as a different value unless explicit configuration and standard metadata specify otherwise.

## 11. Subject Is an Opaque Identifier

Applications must treat `sub` as an opaque identifier string assigned by the issuer. Do not parse internal structure, and do not infer email, tenant, or user type from a subject prefix.

Do not:

- Truncate or trim `sub` before storing.
- Convert `sub` to lowercase.
- Cast `sub` to a number when the issuer provides a string.
- Split `sub` by hyphens or special characters.
- Reconstruct `sub` from an email or username.
- Compare `sub` across two issuers while ignoring the issuer.

Store the exact verified `sub` value verbatim. If display text is needed, use appropriate profile claims; never use `sub` as a display name.

## 12. Public Subjects and Pairwise Subjects

OIDC supports two types of subject identifiers:

- **Public subject:** the same subject value may be used across clients of the same issuer per OP configuration.
- **Pairwise subject:** the OP generates different subjects per sector to limit relying parties from correlating the same user's activity.

With pairwise subjects, the same person can receive different `sub` values at two different clients or sectors. This enhances privacy, meaning applications cannot compare `sub` values across clients to conclude they represent the same person.

If multiple clients need to share the same pairwise subject, the OP can use a sector identifier per OIDC. Changing sectors/client registrations can change the `sub` seen by the RP; clear migration and account linking plans are needed.

Whether public or pairwise, applications still use the `(iss, sub)` pair within the proper client/sector context to recognize external identities.

## 13. UserInfo Must Match the Subject in the ID Token

The OIDC UserInfo endpoint returns claims about the End-User when the client sends an appropriate access token. If the client uses UserInfo to retrieve profile details, the `sub` claim in the UserInfo response must match the `sub` of the verified ID token exactly.

If they do not match, the client must not use that response as the profile for the currently signing-in user. Mismatches can indicate misconfiguration, swapped tokens, or responses not belonging to the authenticating subject.

Do not use email from UserInfo as a substitute for verifying the subject. UserInfo is a profile source per OIDC, whereas subject identification must remain bound to the ID token and issuer.

## 14. Access Tokens Are Not Implicit Login Proof for an RP

Access tokens are intended for resource servers; ID tokens are intended for OIDC clients to confirm authentication results. Do not use an access token to create a UI login session simply by reading `sub` while skipping OIDC ID token validation.

Some access tokens may contain `sub`, but semantics depend on the token profile and resource server. With Client Credentials, the subject may represent a workload/client rather than a human user. APIs must understand access token profiles and evaluate authorization per their purpose.

For user login into an RP, use a verified ID token per OIDC. For APIs, use an access token targeting the right audience. Never swap the roles of these two tokens.

## 15. Mapping External Identity to Internal User

After verifying the ID token, the application performs a lookup:

~~~text
issuer  = verified_id_token.iss
subject = verified_id_token.sub

identity = find_external_identity(issuer, subject)

if identity exists:
    user = load_internal_user(identity.internal_user_id)
else:
    start_account_provisioning_or_linking_policy()
~~~

If a mapping exists, retrieve the internal user via the identity. If no mapping exists, the application must apply its onboarding policy:

- Create a new user if the tenant allows JIT provisioning and the issuer is trusted.
- Require an invitation or administrator approval.
- Require account linking if the user already has an internal account.
- Reject if self-registration is not allowed for that issuer/tenant.

Do not automatically grant administrative privileges or active membership merely because the issuer authenticated the user successfully. Provisioning and authorization are separate decisions.

## 16. Secure Account Linking

Account linking attaches an additional external identity to an existing internal user. For example, a user signed in with a personal account wants to link their enterprise account.

A secure workflow:

1. The user is already authenticated into their existing internal account.
2. The application requires re-authentication if the operation is sensitive or the session is stale.
3. The user initiates an OIDC flow for the second configured issuer.
4. The application uses fresh `state`, `nonce`, and PKCE for the flow.
5. Fully verify the ID token from the second issuer.
6. Display the issuer/organization and the identity about to be linked.
7. The user explicitly confirms.
8. Create the `(iss, sub) -> internal_user_id` mapping inside a transaction enforced by a unique constraint.
9. Record an audit event detailing the actor, user, issuer, and timestamp.
10. If the identity is already linked to another user, halt and handle via a verified recovery workflow.

Never let users link accounts simply by typing an email or subject. Control over both the internal account and the external identity must be proven within the same trusted workflow.

## 17. Never Auto-Link Solely Because Emails Match

Dangerous scenario: a user already has a local account with `alex@example.com`, and later signs in via another issuer that also returns that email. If the system automatically connects the two identities, an attacker can exploit recycled emails, aliases, or weak verification setups to take over the account.

Even when both emails match and both report `email_verified=true`, merging still requires an explicit policy. You can require the user to sign into the existing account, re-authenticate with a linked method, or rely on an administrator verifying per organizational procedures.

If an email changes, the external identity `(iss, sub)` can still remain unchanged. Therefore, email should not be the key used to locate and replace identity mappings.

## 18. Handling Tenant Context After Identifying the User

After mapping the external identity to an internal user, the application determines the tenant context for the request:

1. Identify the tenant the user is requesting access to.
2. Verify that the tenant exists and is active.
3. Look up the internal user's membership in that tenant.
4. Check membership status: `active`, `invited`, `suspended`, or `revoked`.
5. Load tenant-scoped roles/permissions.
6. Create an application session or authorization context bound to the approved tenant.
7. Re-verify permissions on each resource/action at the API.

~~~mermaid
flowchart TD
    A[Verified ID token] --> B[Read issuer and subject]
    B --> C[Lookup external identity]
    C --> D[Internal user]
    D --> E[Select tenant context]
    E --> F{Membership active?}
    F -- No --> X[Deny tenant access]
    F -- Yes --> G[Load roles and policies]
    G --> H[Authorization on resource/action]
    H --> I[Allow or deny]
~~~

Never use an email domain as the final decision for a tenant. Domains can serve as routing hints toward an issuer or organization, but membership must be checked against trusted server-side data.

## 19. One User with Multiple Tenant Memberships

One internal user may work for multiple organizations. Upon sign-in, the application may prompt for tenant selection or use a previously selected tenant context.

Every request must carry an explicit tenant context and verify the corresponding membership. Never allow clients to swap `tenant_id` in the URL or header to access data without checking membership.

When a user switches tenants:

- Load memberships and roles for the new tenant.
- Invalidate or replace caches containing the previous tenant.
- Do not reuse authorization decisions from the previous tenant.
- Attach the tenant context to audit logs and request tracing.
- Re-check resource ownership and tenant boundaries.
- Handle session/refresh policies if the tenant switch changes privileges.

The external identity identifies who signed in; membership determines which tenants the user may enter; authorization policies determine which actions are permitted.

## 20. When Issuer or Subject Changes

An issuer may be replaced when an organization migrates identity providers, changes domains, or consolidates systems. A subject may also change due to pairwise sector changes or OP-side migrations.

Do not automatically assume a new identity is the same user merely because the email matches the old identity. A controlled migration requires:

1. Verifying the new issuer and trust configuration.
2. Authenticating the user via the old identity if still available, or using a controlled recovery workflow.
3. Authenticating the new identity via a separate OIDC flow.
4. Confirming the link between the two identities.
5. Writing the new mapping in a transaction while preserving audit history.
6. Determining when to disable the old identity.
7. Reviewing memberships, roles, sessions, and issued tokens.
8. Having a rollback plan if a mapping is incorrect.

Never overwrite `issuer` or `subject` on an existing record without preserving history and verifying control of the new identity.

## 21. Handling Revoked Issuers or Untrusted Tenants

If an organization terminates its relationship with an OP, the application must be able to stop accepting that issuer without confusing other external identities.

Steps may include:

- Marking the issuer integration as disabled.
- Rejecting new authentication transactions from that issuer.
- Terminating application sessions per policy.
- Revoking associated refresh tokens/grants if managed by the system.
- Disabling tenant memberships if the organizational relationship ends.
- Retaining audits and identity mappings per retention policy.
- Performing account recovery or migration if users must transition to a new issuer.

Disabling one issuer does not mean deleting the internal user or all of their memberships in other tenants. The impact scope must follow the specific identity relationships and policies.

## 22. Protecting Identity Mappings and Auditing

The `(iss, sub)` mapping table is critical security data. If an attacker modifies mappings, they can attach their external identity to someone else's internal account.

Controls:

- Only dedicated services with specific privileges may create/delete identity mappings.
- Use unique constraints and transactions to prevent race conditions.
- Audit linking, unlinking, issuer migrations, and account recovery.
- Require re-authentication or approval for sensitive operations.
- Never allow clients to write `internal_user_id`, `issuer`, or `subject` directly.
- Encrypt or restrict read access to identity data per privacy policy.
- Establish detection for duplicate mappings or anomalous changes.
- Never write raw tokens into audit logs.

Audit events should contain the internal user reference, issuer alias, protected subject reference, acting actor, timestamp, and outcome. Limit exposing raw subject identifiers in public logs because they can correlate user activity within an issuer/client scope.

## 23. Common Identification Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Using `sub` alone | Subject collision across issuers | Key by `(iss, sub)` |
| Using email as primary key | Account takeover when email changes/reassigns | Email is a profile attribute; use verified account linking |
| Trusting unverified `iss` for discovery | Issuer injection or SSRF | Select issuer from allowlist first |
| Arbitrary issuer normalization | Wrongly merges two issuers | Exact issuer identifier matching |
| Lowercasing subjects | Two distinct subjects get merged | Store `sub` verbatim as an opaque string |
| Auto-linking by email | Account takeover | Prove control over both identities |
| Using access tokens as ID tokens | Confused audience and semantics | Verify ID token for RP; access token for RS |
| Treating login success as tenant access | Unauthorized tenant access | Check membership and authorization separately |
| Ignoring pairwise subjects | Failure to link clients/sectors properly | Manage identities per issuer and sector context |
| Missing unique constraint | Race conditions create duplicate mappings | Transactions and unique indexes |

## 24. Test Suite for Multi-Issuer Identities

Test cases should include:

| Scenario | Expected Result |
|---|---|
| Two issuers issue the same `sub` string | Two distinct external identities created |
| Same `iss` and `sub` signs in again | Resolves to the same internal user |
| Email changes while issuer-subject pair stays constant | Still identifies the correct user |
| Same email across two issuers | No automatic merge |
| ID token with wrong `iss` | Sign-in rejected |
| ID token with wrong `aud` or `nonce` | Sign-in rejected |
| Subjects differing only in casing | Do not auto-normalize to merge |
| Issuer not in allowlist | Rejected before trusting metadata/tokens |
| Valid login user with revoked membership | Denied entry to tenant |
| Concurrent requests creating an identity mapping | Unique constraint allows only one mapping |
| Different pairwise subjects across two sectors | Do not assume same subject |
| Account linking to an identity already bound to another user | Halt and require verified recovery |

In addition to unit tests, run integration tests covering multiple OPs, multiple tenants, account linking, session switching, and issuer revocation workflows.

## 25. Checklist for Implementing Issuer-Subject in Multi-Tenant Systems

- [ ] Fully verify ID tokens before using identity claims.
- [ ] Use the `(iss, sub)` pair as the external identity key.
- [ ] Match issuer exactly against the configured issuer.
- [ ] Store `sub` intact as an opaque string.
- [ ] Never use email, username, or display name as an identifier key.
- [ ] Never use an unverified `iss` claim for automatic issuer/JWKS discovery.
- [ ] Multi-issuer setups maintain separate allowlists, metadata, and JWKS trust.
- [ ] Enforce a unique constraint on the issuer-subject pair.
- [ ] Separate external identity, internal user, tenant, and tenant membership.
- [ ] Do not auto-grant memberships or roles solely because login succeeded.
- [ ] Account linking proves control over both the current and new identities.
- [ ] Never auto-merge by email, even when `email_verified=true`.
- [ ] Understand public vs. pairwise subjects and sector identifiers.
- [ ] Verify UserInfo `sub` matches ID token `sub`.
- [ ] Distinguish ID tokens for OIDC clients from access tokens for resource servers.
- [ ] Tenant context and authorization are verified server-side on every request.
- [ ] Maintain procedures for issuer/subject migration, unlinking, and revocation.
- [ ] Protect identity mappings with transactions, audits, and restricted access.
- [ ] Include negative tests for wrong issuer, colliding subjects, revoked memberships, and account linking conflicts.

## 26. Key Points to Remember

- OIDC identifies End-Users via `(iss, sub)`, not `sub` alone.
- `iss` identifies the issuing source; `sub` is an opaque identifier assigned by the issuer.
- Use claims only after the ID token's signature, issuer, audience, expiration, and required `nonce` are verified.
- Email/username are mutable profile attributes; do not use them as primary identity keys.
- External identity, internal user, and tenant membership are three distinct entities.
- Successful login does not automatically grant tenant membership or API permissions.
- Multi-issuer setups require an issuer allowlist and separate metadata/JWKS trust; never perform discovery from unverified issuers.
- Pairwise subjects can differ across clients/sectors; never compare subjects outside the proper context.
- Account linking requires proving control over both identities, not merely matching emails.
- Access tokens are for resource servers; ID tokens are for OIDC clients.
- Issuer-subject mappings are sensitive data requiring unique constraints, auditing, transactions, and migration workflows.

When building multi-tenant sign-in, identify users via the verified `(issuer, subject)` pair, map that pair to an internal user through a unique relationship, and evaluate tenant membership separately. This separation prevents mis-merging users across issuers, preserves links when emails change, and stops a valid login from turning into out-of-scope tenant access.
