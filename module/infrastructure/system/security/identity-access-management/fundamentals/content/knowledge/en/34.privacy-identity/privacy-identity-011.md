# Pseudonymous Identifiers — Pseudonyms in IAM

## 1. Recognizing the Same Subject Without Releasing Direct Identity

A **pseudonymous identifier** is a code used to reference a subject instead of directly identifying attributes such as email, phone number, or an employee ID meaningful outside the system. This code lets an application recognize interactions belonging to the same account within a defined scope without necessarily knowing the person's real-world identity.

For example, a learning platform may receive the subject `learner-pseudo-82` instead of a corporate email address. The application uses that code to attach learning progress and results to a local account. The identity provider can still know the corresponding source account, while the learning platform does not need to receive everything in the HR profile.

Codes in this lesson are readable illustrative labels; they do not reflect the length or randomness quality required in production implementations.

A good pseudonymous identifier reduces shared information and cross-system activity correlation. Effectiveness depends on how the code is issued, stability scope, mapping access permissions, and other attributes released alongside that code.

## 2. Pseudonymous Identifiers Do Not Equal Anonymity or Access Rights

### 2.1. Distinguishing the Concepts

| Concept | Example | Key Point |
|---|---|---|
| Direct identifier | Work email or national ID number | Can identify or contact the person from the value itself |
| Internal identifier | `user-1042` in a directory | May not read as a name yet still links directly to internal profile |
| Pseudonymous identifier | Code issued to reference a subject within a specific scope | Can still be mapped or linked back to a person |
| Anonymous data | Data no longer permitting individual identification in the evaluated context | Not achieved merely by renaming or replacing email with a code |
| Authentication secret | Password, private key, or valid bearer token | Used to prove or exercise authority per authentication mechanism |

A random UUID can serve as a pseudonymous identifier, yet choosing a UUID does not automatically create anonymity. If the same code appears in every system, parties can use it to join activities. If anyone can query the code-to-email table, the benefit of hiding direct identity drops sharply.

### 2.2. Knowing a Code Is Not Proof of Account Ownership

A pseudonymous identifier is a reference, not a credential. A caller knowing `learner-pseudo-82` does not automatically have permission to read that account's learning progress. APIs must still authenticate the caller and check permissions for the exact object, tenant, and action.

An unpredictable path does not replace access control. Even randomly generated codes can appear in browser history, logs, or shared links. Designs must remain secure when the object code is no longer secret.

## 3. Choosing the Identifier's Stability Scope

### 3.1. One Global Code vs. Multiple Scoped Codes

Suppose a user accesses three applications: a learning portal, a support system, and a benefits application. Two issuance approaches differ as follows:

| Recipient | One Shared Code | Codes Separated by Recipient Scope |
|---|---|---|
| Learning portal | `subject-global-27` | `learning-subject-82` |
| Support system | `subject-global-27` | `support-subject-46` |
| Benefits app | `subject-global-27` | `benefits-subject-91` |

A shared code simplifies linking accounts, yet creates a direct join key across all three applications. Scoped codes limit joining via the identifier itself. Each application can still recognize returning users within its own scope.

Separating scopes must serve a clear purpose. A group of applications may genuinely need to share an identity to run a unified feature. In that case, define which group links, who authorizes it, and which parties stay outside scope. Do not widen a linking group merely because applications share one IdP.

### 3.2. Stable per Account or per Session?

An application retaining learning history needs to recognize the same account across multiple logins. Changing identifiers on every session without proper linking can cause the app to create new accounts, lose history, or misassign data.

Conversely, a transaction that only checks a one-time condition may not need a long-term stable identifier. Distinguish account identifiers, session IDs, correlation IDs, and transaction IDs. Do not use one long-lived code everywhere just because it makes lookups convenient.

Stability scope should be written into the contract: within which issuer the code is unique, which tenant, which application or recipient group, whether it persists across email changes, and what happens when the account is deleted. These are part of data design, not merely string formatting choices.

## 4. Pairwise Subject Identifiers in OIDC

### 4.1. `sub` Must Be Interpreted Within Issuer Scope

In OIDC, `sub` is the subject identifier issued by an OpenID Provider to a client. Applications must handle this identifier within the namespace of a verified issuer. Two different issuers can emit the same `sub` string without referring to the same person.

A local account linking model might store:

```json
{
  "issuer": "https://idp.example.test",
  "subject": "subject-for-learning-82",
  "local_account_ref": "local-learner-17"
}
```

This is illustrative linking data, not a complete token. Having `issuer` and `subject` strings submitted by a client is insufficient for trust. They must be extracted from an authentication result validated properly per protocol, including conditions such as issuer, audience, integrity, and expiration.

Do not use email as an automatic fallback when `sub` changes. Emails can change, be reassigned, or exist at multiple providers. Connecting two accounts requires a linking workflow and appropriate evidence, avoiding turning an identifier change into account takeover.

### 4.2. Pairwise by Sector Identifier

OIDC distinguishes `public` and `pairwise` subject types. With pairwise, computing `sub` is bound to a **Sector Identifier**. Therefore, do not assume each `client_id` always gets a distinct `sub` value: multiple clients sharing a sector can receive the same value for a subject.

Sector is an OIDC configuration concept, not to be equated with tenant, API hostname, or deployment environment. If using a custom partitioning scheme outside OIDC, define that scheme explicitly rather than calling arbitrary scopes an OIDC sector.

OpenID Connect Core describes requirements for pairwise algorithms and determining sectors, including using `sector_identifier_uri` in corresponding configurations. In real pairwise setup, follow the provider's and specification's mechanisms rather than merely concatenating `client_id` onto a value and treating it as compliant. [OpenID Connect Core 1.0 — Pairwise Identifier Algorithm](https://openid.net/specs/openid-connect-core-1_0.html#PairwiseAlg).

## 5. Two Common Approaches to Creating Pseudonymous Identifiers

### 5.1. Generating Random Codes and Storing Mappings

The system can generate a code from a cryptographically suitable random source and store a mapping between internal account, scope, and issued code. When the same account returns within the same scope, the system returns the stored code instead of generating a new one.

```text
Internal account + defined scope
    → look up existing mapping
    → exists: reuse code
    → missing: generate code, store mapping with uniqueness constraint
    → issue code to right recipient
```

Concurrency must be handled so two initial requests do not create two different mappings for the same account and scope. Storage needs uniqueness constraints per contract and safe create-or-read handling under contention.

Codes must be sufficiently unpredictable, have a large enough space to control collision risk, and carry no personal data in their structure. Uniqueness constraints at storage plus collision handling remain necessary; do not rely solely on assuming collisions can never happen.

The advantage of this approach is managing mappings independently of profile attribute changes. Changing email does not necessarily change the code. In return, the mapping becomes critical data needing protection, backup, and accurate restore; losing mappings can disconnect users from their old application accounts.

### 5.2. Scoped Keyed Derivation

Another approach is keyed derivation, such as HMAC over inputs including a stable internal identifier and scope. A conceptual model might look like:

```text
context = EncodeFields(
    purpose = "iam-subject",
    environment,
    tenant_namespace,
    recipient_scope,
    internal_subject_id
)

pseudonym = Base64Url(HMAC-SHA-256(K_version, context))
```

This is pseudocode explaining design components, not instructions to roll a custom replacement for an existing OIDC mechanism. `EncodeFields` needs an unambiguous format separating fields cleanly; naive string concatenation can let two distinct tuples produce identical inputs. Scopes in this example must be determined by an authoritative component, never allowing callers to arbitrarily choose another party's tenant or scope.

Key `K_version` must be managed as a secret. Never place keys in source code, public config, or logs. Keys used for this purpose need proper separation from other purposes; tagging an input with a purpose label does not replace key management.

HMAC is deterministic: the same key and input yield the same output. Thus, using the same scope across all recipients still creates linkable identifiers. If the key leaks or an arbitrary API lets callers look up any person's pseudonym, protection against matching degrades as well.

### 5.3. Why Plain Email Hashing Is Insufficient

A design like `SHA-256(email)` has two obvious flaws. First, emails are often guessable or obtainable from other lists and then hashed to match. Second, the same email yields the same result everywhere using the same calculation, allowing data joining across applications.

Adding a public salt alters computation conditions yet does not stop someone holding the salt from testing candidate emails. Distinguish salts from secret keys and accurately assess matching feasibility. Changing email also changes the output, which can sever account linkage if that hash serves as a long-term key.

Do not invent custom cryptographic schemes or prepend a secret string to a hash as an ad-hoc replacement for analyzed mechanisms. For real systems, prefer built-in platform capabilities and standard libraries alongside evaluations of scope, key lifecycle, and mappings.

## 6. Protecting Mappings and Limiting Linkability

### 6.1. Mappings Are Identifying Data

Suppose a service keeps the following table:

| Scope | Issued Pseudonym | Source Account |
|---|---|---|
| learning | `learning-subject-82` | `internal-account-27` |
| support | `support-subject-46` | `internal-account-27` |
| benefits | `benefits-subject-91` | `internal-account-27` |

Any party authorized to read this full table can tie all three codes to the same account. Therefore, mapping tables are not secondary data free for unrestricted export. Restrict reads, reverse lookups, exports, and technical support usage.

Application business data can be separated from centralized mapping info. An application reading its own code does not imply permission to look up codes across all other applications. Support tasks needing to re-identify subjects require appropriate purpose, authorization, and audit trails.

In federated architectures with proxies, do not assume the origin IdP always sees every final recipient. Identify which components issue codes per hop and which retain the ability to link codes. Privacy boundaries depend on the entire mapping architecture, not just the final `sub` format.

### 6.2. Separate Identifiers Yet Attributes Can Still Link

Two applications receiving different codes yet the same email, phone number, and date of birth can still match the user. Issuing pairwise identifiers in that case limits only one join path, not all join paths.

NIST SP 800-63C-4 notes that accompanying identifying attributes can allow relying parties to correlate subjects even when they receive distinct pairwise pseudonymous identifiers. Accordingly, pseudonyms must accompany removing unnecessary attributes and controlling data usage. [NIST SP 800-63C-4 — Pairwise Pseudonymous Identifiers](https://pages.nist.gov/800-63-4/sp800-63c.html#pairwise-pseudonymous-identifiers-ppi).

IP addresses, transaction timestamps, behavioral patterns, and user-entered data can also create links outside identifiers. Do not promise "impossible to track" solely because two code strings differ.

## 7. Managing Lifecycle Without Breaking Account Linking

### 7.1. Never Reissue Codes to Another Person

When an employee leaves, their account's code must not be transferred to a newcomer just because the corporate email or job role is reused. If applications tie history and permissions to the old code, reissuing it can give the newcomer the predecessor's data or permissions.

Systems must define the account's own stable source identifier and rules for recreated accounts. A new profile with the same name or contact address does not automatically mean the same former subject. Restoring or reattaching history requires an explicit decision.

### 7.2. Key Rotation and Scope Changes

With derived identifiers, changing keys or scope inputs can alter issued codes. With stored mappings, changing sector configuration or migrating issuers may also require a re-linking plan at recipients.

Before changing, inventory applications using the code as a key, live sessions or tokens, historical data, and recovery workflows. If migration is needed, protect transition mappings and bound their duration and authorized subjects. An old-to-new bridge table can restore linkability that code changes aimed to restrict.

Rotation must not be handled by letting users sign in and automatically create fresh accounts every time codes change. Nor should merges happen silently by email to paper over migration errors. Use an authenticated account transition mechanism with verifiable outcomes.

### 7.3. Deletion, Retention, and Restoration

Mappings, logs, and business data can have distinct purposes and lifecycles. Define when links remain needed, when code issuance stops, and how copies in caches, exports, or backups are handled.

Deleting a mapping does not automatically render all application data anonymous. Recipients may have stored emails, profile fields, or other links. Conversely, unplanned mapping deletion can lock legitimate account owners out of their history or prevent investigations from completing.

Backup restoration procedures must preserve current namespaces and links. Never accidentally restore stale mappings and issue the same code to two different accounts. With derived schemes, backing up and restoring key material must follow system key management, avoiding ad-hoc secret copies for operational convenience.

## 8. Design Scenario for an SSO-Linked Learning Service

Suppose an enterprise uses one IdP for a learning portal and a benefits application. The learning portal needs to store long-term progress, while the two applications have no need to join user behavior together.

A design could proceed in this sequence:

1. Identify the stable account identifier source at the IdP and tenant boundaries.
2. Configure code issuance scope for the learning portal distinct from the benefits app using provider-supported mechanisms.
3. Have the learning portal link local accounts using verified issuer and subject instead of using email as sole key.
4. Release only display name or attributes genuinely needed for the portal's features.
5. Keep linking mappings in appropriately authorized storage and do not expose other applications' codes to the learning portal.
6. Pre-define workflows for email changes, offboarding, rehires, and IdP configuration changes.

The desired outcome is that users still see accurate history when returning, while the learning app receives no global identifier or unneeded profiles. Operators can still investigate via authorized workflows without giving every support staffer the ability to correlate all activity between both applications.

A mistake to avoid is configuring pairwise identifiers while still releasing email, employee ID, and all groups to both applications. Those attributes recreate a shared join key, reducing the benefit of separating identifiers.

## 9. Self-Check

**Does replacing email with a UUID turn all data anonymous?**

No. A UUID can still link to profiles, mappings, or behavior. Evaluate both usage scope and auxiliary data.

**Do two OIDC clients always receive different `sub` values when using pairwise?**

Do not assume so. Check Sector Identifier and actual provider configuration; multiple clients in the same sector can receive the same value.

**Can unpredictable pseudonymous identifiers replace API permission checks?**

No. Identifiers only reference subjects or objects. Authentication and permission checks must still run when accessing resources.

**Why shouldn't long-lived codes be derived directly from email?**

Emails can be guessed, changed, or reassigned. Unkeyed hashes can also be matched against candidate lists and produce identical values across systems.

**What must a design ensure besides generating an opaque-looking string?**

Codes must have clear scope and lifecycle, preserve accurate account links, avoid reassignment to wrong subjects, and protect mappings plus accompanying attributes. Then pseudonymous identifiers help reduce identity sharing while maintaining grounded authentication, authorization, and auditing.
