# Stable Identifiers, Pairwise Identifiers, and User Linkability

JWTs typically carry a `sub` claim to indicate which subject the token represents. If every application receives the same stable identifier for a user, they can correlate that person's activities across multiple services even when there is no business need to share identity. A **pairwise subject identifier** reduces this direct linkability by issuing a distinct identifier for each predefined group of clients. However, changing `sub` does not automatically protect privacy if the token still contains an email address, phone number, name, customer ID, or other matchable attributes.

This lesson belongs to the **Data and Privacy** chapter of the **Security - JSON Web Token (JWT)** module. The content applies to identifier design and data protection in JWT systems generally. The pairwise subject section follows OpenID Connect (OIDC); plain JWT does not itself define a pairwise identifier mechanism.

## 1. Objectives and Principle

After studying this lesson, readers will be able to:

1. Explain the role of `sub` and the uniqueness scope of an identifier within an issuer.
2. Distinguish public subject identifiers, pairwise subject identifiers, session IDs, and token IDs.
3. Describe how OIDC uses sector identifiers to group clients when generating pairwise subjects.
4. Assess user linkability across multiple issuers, clients, tenants, and services.
5. Design stable, opaque identifiers that do not depend on email or username.
6. Identify other claims that can reveal identity or negate the benefits of pairwise subjects.
7. Design account linking, migration, rotation, and privacy testing.

**Principle:** An identifier should be stable within the exact scope needed, yet never shared more broadly than the business requirement justifies. Each recipient should only be able to recognize and link users within its authorized trust boundary.

## 2. What Does `sub` Represent in a JWT?

The `sub` (Subject) claim identifies the principal that is the subject of the JWT. The subject may be a user, service account, workload, or another entity depending on the token profile.

According to RFC 7519:

- `sub` is a case-sensitive string.
- Its value is defined by the issuer.
- When used, the value must be locally unique within the issuer's context or globally unique.
- In multi-issuer systems, recipients typically combine `iss` and `sub` to identify the principal.

Therefore, an identifier should be understood as the pair:

~~~text
subject_key = (issuer, subject)
~~~

Never assume `sub` is unique across the entire Internet or across all identity providers. Two different issuers can both issue `sub` equal to `user-123` for two completely different people.

Example:

~~~json
{
  "iss": "https://identity-a.example.test/",
  "sub": "user-123",
  "aud": "orders-api"
}
~~~

And:

~~~json
{
  "iss": "https://identity-b.example.test/",
  "sub": "user-123",
  "aud": "orders-api"
}
~~~

The two tokens above do not necessarily represent the same person. The resource server must verify the issuer and apply the appropriate identifier namespace.

## 3. Stable Identifiers vs. Mutable Identifiers

A stable identifier allows systems to recognize the same subject across multiple token issuances. Mutable identifiers are typically used for profile or contact information.

| Value | Stability | Should It Be Used as `sub`? |
| --- | --- | --- |
| Email | Can change; can be reassigned to someone else | Not recommended |
| Username | Can change; can be reused | Not recommended |
| Phone number | Can change or be recycled by carriers | Not recommended |
| Display name | Can change and is not unique | No |
| Random internal ID, never reused | Can be stable | Possible, if scope and privacy fit |
| Pairwise opaque identifier | Stable within a sector | Suitable for OIDC pairwise subjects |
| Session ID | Stable only within one session | Do not substitute for subject |
| JWT `jti` | Identifies a single token | Do not substitute for subject |

Email or username can be useful for UI display and contact, but should not serve as the primary identifier key in authorization, account linking, or long-lived data. If a user changes their email, resource ownership must not shift to a different subject.

### 3.1. Never Reuse an Issued Subject

A subject identifier previously assigned to one person must not be reused for another person after an account is deleted. If reused, historical data, audit records, consent, or access permissions could be erroneously attributed to the new subject.

With OIDC, `sub` is required to be unique and never reassigned to another End-User within the issuer scope. Systems should maintain this rule even after an account is closed or anonymized.

## 4. Public Subject Identifiers and Linkability

OIDC defines two common subject identifier types:

- **Public subject identifier:** the same user receives the same `sub` when signing in to different clients of the same OpenID Provider.
- **Pairwise subject identifier:** the same user receives different subjects across different sector identifiers.

### 4.1. Public Subject

Example:

| Client | Received Subject |
| --- | --- |
| `calendar.example.test` | `u-8f31` |
| `drive.example.test` | `u-8f31` |
| `shop.example.test` | `u-8f31` |

These clients can recognize that all three accounts correspond to the same person simply by comparing `sub`, if they can exchange data.

Public subjects may be appropriate when:

- Clients belong to the same organization and have a clear business need to recognize the same user.
- Users expect a unified profile across those services.
- Privacy policies and notices permit such data linking.

Risk arises when independent parties can correlate data in ways users do not expect.

### 4.2. Pairwise Subject

A pairwise subject assigns a distinct value per sector:

| Sector / Client Group | Received Subject |
| --- | --- |
| Sector A | `p-2b91` |
| Sector B | `p-7d04` |
| Sector C | `p-a631` |

Clients in the same sector can receive the same subject to support a unified experience within a group of applications. Clients in different sectors cannot link the user solely by comparing `sub`.

A pairwise subject is a pseudonymous identifier, not anonymous data. The Identity Provider can still map those subjects back to the same internal account.

## 5. Sector Identifiers in OpenID Connect

In OIDC, pairwise subjects are generated per **Sector Identifier**. A sector defines the group of clients permitted to receive the same pairwise subject for an End-User.

According to OIDC Core, the Sector Identifier is typically derived from the host of the registered redirect URIs. When clients need to group multiple redirect URIs or multiple hosts into the same sector, `sector_identifier_uri` may be used per the specification's rules.

A `sector_identifier_uri` points to a JSON document over HTTPS containing the list of corresponding redirect URIs. When used, the host of this URI determines the Sector Identifier; the OpenID Provider validates registered URIs against the list in that document per OIDC Core.

Conceptual example:

~~~text
Client A:
  redirect_uri = https://app-a.example.test/callback

Client B:
  redirect_uri = https://app-b.example.test/callback

If using separate hosts as sectors:
  Sector A = app-a.example.test
  Sector B = app-b.example.test

If both clients are configured with the same valid sector_identifier_uri:
  Both can belong to the same sector per OIDC policy.
~~~

### 5.1. A Sector Is Not a Tenant or an Origin

A sector is an OIDC concept defining pairwise subject scope. It does not automatically mean:

- A tenant in a SaaS system.
- The origin of any API.
- A legal entity.
- A user group.
- A permission boundary.

Organizations must configure sectors based on identity-sharing purpose. Do not bundle multiple clients into the same sector merely because they share an identity provider or belong to the same product suite.

### 5.2. When Should Clients Share a Sector?

Clients may share a sector when they:

- Belong to an application group with a legitimate business reason to recognize the same user.
- Share trusted governance and administrative ownership.
- Have appropriate data-sharing policies and user notices.
- Have procedures for when a client leaves the group or changes ownership.

If two applications are independent with no need to link users, use separate sectors to minimize correlation.

## 6. How Pairwise Identifiers Are Generated

OIDC requires an OpenID Provider to generate stable pairwise subjects per End-User and Sector Identifier. The specification defines the outcome and client grouping rules, without mandating a single derivation algorithm across all providers.

An implementation must ensure pairwise identifiers are:

- Stable for the same End-User within the same sector across the committed lifecycle.
- Distinct across sectors, with negligible collision probability.
- Non-revealing so clients cannot directly infer internal user IDs or emails.
- Non-reversible by brute-forcing common inputs without the secret or mapping table.
- Never reused for another user.
- Consistently retrievable across restarts, backup/restore, or multi-instance deployments.

### 6.1. Mapping Table

An easily controllable approach is storing a mapping:

~~~text
(internal_subject_id, sector_id) -> pairwise_subject_id
~~~

Example:

| Internal Subject | Sector | Pairwise Subject |
| --- | --- | --- |
| `acct-1007` | `sector-a` | `p-2b91` |
| `acct-1007` | `sector-b` | `p-7d04` |
| `acct-2044` | `sector-a` | `p-6c20` |

Advantages:

- Easy to preserve stable identifiers when changing algorithms or secrets.
- Enforces unique constraints and prevents reuse.
- Supports migration, account linking, and auditing.

In return, the provider must protect the mapping store as sensitive identity data because it can correlate multiple pseudonyms to one individual.

### 6.2. Keyed Function Derivation

A system may consider deriving a pseudonym from the internal subject and sector via a keyed cryptographic function:

~~~text
pairwise_subject =
    BASE64URL(HMAC-SHA-256(secret, internal_subject || separator || sector_id))
~~~

This is merely an illustrative design pattern, not a mandatory OIDC algorithm. If used:

- The secret must remain confidential and separate from JWT signing keys.
- Inputs must have unambiguous encoding and separation.
- Include versioning for the secret/algorithm.
- Maintain a plan for secret rotation or compromise.
- Ensure output is sufficiently long and not truncated to collision-prone lengths.
- Never use plain hashes of email, username, or predictable user IDs.

Keyed derivation can reduce the need to store direct mappings, but secret rotation can alter every subject. A mapping table or migration layer may still be necessary to maintain compatibility.

### 6.3. Do Not Use Email Hashes as Pairwise Subjects

Emails have low entropy and frequently appear in other data sources. If `sub` is computed as SHA-256(email), a recipient can test a dictionary of common emails to recover the address. Adding a public salt does not fully eliminate guessing risks when inputs are predictable.

Pairwise identifiers must be generated from non-public internal identifiers with proper cryptographic protection, or from provider-managed random mappings.

## 7. Putting `sub` in ID Tokens and UserInfo

In OIDC, the ID Token contains `sub` so the client can identify the End-User within the issuer's scope. The UserInfo response also returns `sub` and must match the subject in the ID Token per OIDC rules.

Example of two clients in two different sectors:

**Client in Sector A**

~~~json
{
  "iss": "https://id.example.test/",
  "aud": "client-a",
  "sub": "pairwise-2b91",
  "iat": 1794820000,
  "exp": 1794823600
}
~~~

**Client in Sector B**

~~~json
{
  "iss": "https://id.example.test/",
  "aud": "client-b",
  "sub": "pairwise-7d04",
  "iat": 1794820100,
  "exp": 1794823700
}
~~~

The issuer is identical, yet `sub` differs. Client A should not have an API to unilaterally translate `pairwise-2b91` into `pairwise-7d04` without an authorized account-linking workflow.

Do not assume every JWT in a system must use pairwise subjects. Access tokens, ID Tokens, service tokens, and internal tokens may have distinct token profiles. Clearly define the target recipients and purpose of each token.

## 8. `sub` Is Not `jti`, `sid`, or `client_id`

Identifiers in JWT/OIDC serve distinct purposes:

| Value | Identifies | Typical Scope |
| --- | --- | --- |
| `sub` | The subject represented by the token | Issuer and subject policy |
| `jti` | A specific JWT | Per token; usable for replay detection/denylists |
| `sid` | An OIDC login session | Session per issuer and logout/session policy |
| `client_id` / `aud` | Client or resource server receiving the token | Client/resource context |
| `iss` | Token issuer | Subject namespace and trust |
| `sector identifier` | Client group sharing a pairwise subject | OIDC pairwise scope |

Do not use `jti` as a user identifier because every token issuance can generate a different `jti`. Do not use `sid` as a long-term account identifier because one person can have multiple sessions. Do not use `client_id` as a subject.

## 9. User Linkability

Linkability is the ability to determine that two records, events, or accounts in different contexts belong to the same subject.

Linking can occur:

- Between two applications using the same identity provider.
- Across multiple tenants in a SaaS platform.
- Across tokens issued at different times.
- Between login data and analytics data.
- Across multiple organizations via shared data.
- Across devices or sessions of the same user.

Linkability is not inherently bad. Systems may need linking to provide a unified account, detect fraud, or satisfy audit requirements. Risk arises when linking exceeds permitted purpose, consent, or authorized access.

### 9.1. Direct Linkability

Two parties observe the same stable identifier, such as a public `sub` or internal customer ID. A simple string comparison suffices to recognize the same subject.

### 9.2. Indirect Linkability

Even when `sub` differs, parties can still correlate records via:

- Email address or phone number.
- Name, birth date, address, or rare profile attributes.
- Customer ID, employee ID, or external account ID.
- Avatar image or stable profile URL.
- Overly specific permission groups or organizational attributes.
- Login timestamps, behaviors, and usage patterns.
- IP addresses, device identifiers, or browser fingerprints from other systems.

Pairwise subjects only reduce one direct linking channel. They do not create anonymity and do not prevent collaborating parties from joining other data.

## 10. Other Claims That Can Expose Linkability

When designing a token profile, evaluate all claims, not just `sub`.

| Claim/Data | Linking Risk | Mitigation |
| --- | --- | --- |
| `email`, `email_verified` | Email is often a shared identifier across many services | Issue only when the client has appropriate scope and purpose; consider email relay/aliases |
| `phone_number` | Phone numbers are widely reused across platforms | Do not issue by default; restrict by consent/scope |
| `name`, `preferred_username` | Can be matched across applications | Share only when needed for user experience |
| `birthdate`, `address` | Combined attributes can uniquely identify individuals | Data minimization and reduced granularity |
| `employee_id`, `customer_id` | Stable codes can join records across systems | Use separate identifiers per audience/sector |
| `groups`, `roles`, `organization` | Can reveal internal relationships or org structure | Issue only permissions needed by the resource |
| `sid` | Can link activities within the same session | Scope per client/sector; do not use as user ID |
| `jti` | Can correlate the same token across logs or telemetry | Do not reuse; restrict sharing and logging |
| `auth_time`, `acr`, `amr` | Reveals authentication timing/level | Issue only when the client needs it |
| Custom claims | May contain internal codes or other identifiers | Review schemas and privacy impact before issuing |

Do not include a user's full profile in every access token. Resource servers only need claims serving authorization and specific business logic.

## 11. Data Minimization in JWTs

Signed JWTs (JWS) generally protect only integrity and origin; the Base64url payload is unencrypted and readable by any token holder. Therefore, every issued claim must be treated as readable by clients, resource servers, proxies, or logs with token access.

A minimal token might look like:

~~~json
{
  "iss": "https://id.example.test/",
  "sub": "pairwise-2b91",
  "aud": "orders-api",
  "exp": 1794823600,
  "scope": "orders:read"
}
~~~

There is no need to include email, birth date, address, or full group membership lists if the API does not use them.

When JWT contents must remain confidential from token holders, consider JWE or opaque tokens/introspection per threat model. Encryption does not eliminate linkability among parties authorized to decrypt, nor does it replace data minimization.

## 12. Choosing Identifiers by Audience and Purpose

An identifier should be generated for a specific usage scope:

| Use Case | Appropriate Identifier |
| --- | --- |
| OIDC client needing to recognize an End-User | Public or pairwise `sub` per policy |
| API needing to distinguish users within an issuer | `(iss, sub)` pair or verified internal mapping |
| Resource server needing to identify a workload | Subject/service principal per workload trust domain |
| Specific token needing replay protection | `jti` |
| Login session management | Dedicated session identifier such as `sid` per profile |
| Multi-product analytics | Dedicated pseudonymous analytics ID with proper consent/purpose |
| Data warehouse needing data consolidation | Mapping through a controlled identity service with authorization and auditing |

Do not issue one global user ID to every client merely for easy database joins. When data consolidation is required, perform it in a controlled intermediary service rather than embedding a global identifier in every JWT.

## 13. Account Linking Across Pairwise Subjects

A user may sign in to two applications in two sectors and receive two different `sub` values. If an organization needs to link those two accounts, an explicit, intentional workflow is required.

Do not:

- Allow a client to submit two subjects and ask the server to merge them unilaterally.
- Merge accounts solely because emails match.
- Rely on heuristics using name, phone number, or birth date.
- Allow one client to read another client's subject mappings.
- Expose a global user ID lookup API without authorization and auditing.

A secure account-linking workflow should:

1. Authenticate the user with both accounts or use a sufficiently strong verification method covering both.
2. Clearly inform the user which accounts/services will be linked and for what purpose.
3. Require explicit confirmation, especially when linking expands data sharing.
4. Store mappings in an access-controlled identity service.
5. Record an audit event detailing who, when, and under what consent/purpose.
6. Provide a way to unlink and handle shared permissions/data.

Matching emails may serve as a supporting signal, not conclusive proof for automatic account merging. An email may be unverified, shared, or reassigned.

## 14. Cross-Issuer Identity Linking

Two issuers may issue different subjects for the same person. No universal rule allows a resource server to automatically infer that those two subjects are equivalent.

When federation or account linking is required:

- Verify the signature, issuer, audience, and token profile of each issuer.
- Use a linking workflow authorized by the user or administrator.
- Store mappings between issuer-subject pairs in a trust service.
- Never use raw `sub` as a global key.
- Evaluate assurance levels, email verification status, and authentication methods of each issuer.
- Maintain a process for when an issuer changes subjects or discontinues service.

Never trust an issuer merely because its domain resembles another issuer's. Trust must be grounded in governed federation configuration.

## 15. Changing Sectors, Clients, and Redirect URIs

Changing sector configuration can alter the pairwise subjects clients receive. This change impacts account mappings and historical data.

Before making changes:

1. Inventory clients currently using the old sector.
2. Identify which clients must continue sharing subjects.
3. Evaluate changing hosts or `sector_identifier_uri`.
4. Identify account mappings that could break if subjects change.
5. Notify clients according to compatibility-change procedures.
6. Design a controlled migration with a transition window.

Do not arbitrarily merge or split sectors in production without impact assessment. If a client receives a new subject, its backend may treat the user as brand new and create duplicate accounts.

## 16. Identifier Rotation and Migration

Pairwise subjects typically require long-term stability so clients can associate data. Consequently, changing derivation algorithms, secrets, or mapping stores must be managed as an identity data migration.

Options:

### 16.1. Preserve Existing Mappings

If using a mapping table, preserve previously issued pairwise subjects and generate new mappings only for new subject/sector pairs. This typically minimizes client disruption.

### 16.2. Versioned Derivation

If using keyed derivation, store the secret/algorithm version and support resolving prior mappings during a transition period. Never silently rotate the secret and issue new subjects to all users at once.

### 16.3. Forced Re-Linking

If prior mappings were compromised or cannot be maintained, users may have to re-link accounts. The process requires identity verification, user notification, and auditing; never auto-assign accounts by email.

### 16.4. Account Deletion Handling

When deleting an account:

- Stop issuing new tokens for the subject.
- Revoke sessions/grants per policy.
- Delete or retain mappings according to legal requirements and retention purpose.
- Never reuse the old pairwise subject for another person.
- If audit records must be retained, minimize or pseudonymize them per policy.

## 17. Pairwise Identifiers and Multi-Tenant SaaS

In SaaS, one person may belong to multiple tenants. A single global `sub` shared across all tenants simplifies operations, but enables tenants to correlate the same user's activities.

Options include:

- **Tenant-scoped subject:** each tenant gets its own identifier.
- **Organization-scoped subject:** multiple apps within one organization share an identifier under an approved purpose.
- **Global subject:** used only with clear business justification and disclosed linking rules.

Do not confuse SaaS tenant-scoped identifiers with OIDC pairwise subjects. They share similar ideas, but require separate definitions of namespace, lifecycle, issuer, and API contracts.

Example identifier table:

~~~text
issuer_id | tenant_id | internal_subject | external_subject
----------|-----------|------------------|----------------
idp-main  | tenant-a  | acct-1007        | ta-p-2b91
idp-main  | tenant-b  | acct-1007        | tb-p-7d04
idp-main  | tenant-c  | acct-1007        | tc-p-a631
~~~

This mapping must be tightly protected because it links distinct pseudonyms back to the same internal subject.

## 18. Risks of Using Stable Identifiers in Analytics and Logging

Putting `sub` in every log, trace, and analytics event can create a cross-service behavioral correlation repository.

Distinguish:

- Security auditing needs an identifier to investigate incidents.
- Product analytics needs to measure behavior within a product scope.
- Billing needs an account/contract identifier.
- Support needs to locate the right account upon request.

These systems do not necessarily need the same identifier. Separate pseudonymous IDs can be created per purpose, access level, and retention period.

Controls:

- Log subjects only with clear purpose and access control.
- Pseudonymize identifiers for analytics when direct identity is unnecessary.
- Never use raw `sub`, email, or phone as metric labels.
- Restrict retention and export permissions.
- Audit lookups mapping pairwise IDs back to internal accounts.
- Avoid sending global IDs in third-party telemetry when unnecessary.

Pseudonymization still involves linkable data if the organization retains the mapping or can re-identify via other data. Never treat pseudonyms as anonymous data.

## 19. Testing Privacy and Linkability

Testing must verify not only token validity, but also that identifiers are issued within the right scope.

| Test Case | Expected Result |
| --- | --- |
| Same user, same issuer, same sector | Pairwise `sub` remains stable across logins per policy. |
| Same user, two different sectors | Different `sub` values. |
| Two clients in the same sector | Receive the same pairwise `sub` if OIDC config specifies so. |
| Two different users in the same sector | Different `sub` values, no collisions. |
| Same `sub` from different issuers | Treated as distinct namespaces. |
| User changes email | `sub` does not change solely because email changed. |
| Account deleted, then someone registers with the old email | Old subject is never reused for the new user. |
| Token has pairwise `sub` alongside email/global ID | Privacy review flags remaining linkability channel. |
| Client attempts to query mapping for another sector | Rejected without linking authorization. |
| Sector/redirect URI changes | Controlled migration; no silent duplicate account creation. |
| Derivation secret rotated | Subject stability/migration follows policy; no unexpected changes. |
| UserInfo returns a different `sub` than ID Token | Detected and rejected per OIDC validation. |

### 19.1. Practical Linkability Testing

Generate two sets of tokens for the same user across different clients/sectors, then check:

- Using only `iss` and `sub`, can the two parties link the user?
- If `sub` is removed, are the remaining claims sufficient to identify the user?
- Does any custom claim carry the same internal ID?
- Is any stable URL/avatar/device ID shared?
- Do logs or analytics share a common join key?
- Can a client call any endpoint to discover global account mappings?

Results should be evaluated against all data each party can actually access, not solely sample JWT payloads.

## 20. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Mitigation |
| --- | --- | --- |
| Using email as `sub` | Emails change, can be reassigned, and link easily | Use opaque immutable subjects |
| Using global `sub` for all clients | Clients can compare and correlate users | Use pairwise subjects per sector when linkability must be reduced |
| Assuming pairwise `sub` creates anonymity | Other claims or external data still link users | Data minimization and end-to-end privacy review |
| Using plain hash(email) as pairwise ID | Vulnerable to dictionary attacks | Random mappings or secure keyed derivation |
| Using `jti` as user identifier | Every token can have a different ID | Distinguish token ID from subject ID |
| Using bare `sub` across multiple issuers | Collisions or wrong-user attribution | Use `(iss, sub)` |
| Merging sectors arbitrarily | Clients can correlate users beyond purpose | Govern sectors along trust boundaries |
| Auto-linking accounts by email | Account takeover or erroneous merging | Authenticate both accounts and require confirmation |
| Rotating subjects silently | Clients create duplicate accounts or lose history | Migration and compatibility plan |
| Logging global subjects everywhere | Creates cross-service behavioral graphs | Purpose-scoped pseudonymous IDs and access controls |
| Including extensive profile claims in every JWT | Increases data exposure and linkability | Minimal issuance per audience/scope |

## 21. Identifier Design Checklist

**Subject semantics**

- [ ] Define the subject for each token profile.
- [ ] Use `(iss, sub)` as the recognition namespace, never bare `sub` globally.
- [ ] Keep subjects stable and independent of mutable emails/usernames.
- [ ] Never reuse issued subjects for another person.
- [ ] Distinguish `sub`, `jti`, `sid`, `client_id`, and tenant ID.

**Pairwise subjects**

- [ ] Clearly define which clients belong to the same sector and why.
- [ ] Use pairwise subjects when reducing cross-client linkability is a privacy requirement.
- [ ] Understand `sector_identifier_uri` and sector rules per OIDC Core.
- [ ] Keep pairwise IDs stable within a sector and distinct across sectors.
- [ ] Never use plain hashes of emails or predictable identifiers.
- [ ] Protect mapping/derivation secrets and maintain a migration plan.

**Data minimization and linking**

- [ ] Issue only claims needed for the audience/purpose.
- [ ] Evaluate email, phone, name, organization, `sid`, and custom claims as linking channels.
- [ ] Account linking requires authentication and explicit authorization.
- [ ] Cross-issuer mappings reside in a controlled identity service.
- [ ] Provide mechanisms for unlinking, revocation, and auditing.

**Operations and privacy**

- [ ] Subject migrations and sector changes are tested.
- [ ] UserInfo `sub` matches ID Token per OIDC.
- [ ] Logs/analytics use purpose-scoped identifiers and retention.
- [ ] Mappings between pairwise IDs and internal IDs are protected.
- [ ] Tests verify users cannot be linked via unnecessary claims.

## 22. Standard References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): semantics of `sub`, `iss`, `aud`, and registered claims.
- [OpenID Connect Core 1.0 — Subject Identifier Types](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes): public and pairwise subject identifiers.
- [OpenID Connect Core 1.0 — Sector Identifier](https://openid.net/specs/openid-connect-core-1_0.html#SectorIdentifier): sector identifiers and `sector_identifier_uri`.
- [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): ID Token requirements and validation.
- [OpenID Connect Core 1.0 — UserInfo](https://openid.net/specs/openid-connect-core-1_0.html#UserInfo): subject consistency between ID Token and UserInfo.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): public key thumbprints; useful for identifier/key references, though not a replacement for subject identifiers.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): managing privacy risks and linkable data.

**Takeaway:** `sub` is an identifier within the issuer's namespace; use `(iss, sub)` when recognizing principals. Public subjects make cross-client linking straightforward within an issuer; pairwise subjects limit direct linking by sector. Pairwise identifiers do not create anonymity if tokens still carry email, phone, global IDs, or matchable attributes. Sound design requires data minimization, controlled account linking, and a non-reuse identifier lifecycle.
