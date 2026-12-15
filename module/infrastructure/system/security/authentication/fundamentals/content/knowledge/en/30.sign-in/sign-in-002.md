# Login identifier

## 1. What is a login identifier?

A **login identifier** is the value a user provides so the system can locate the right account during sign-in. An identifier may be a username, email address, phone number, employee ID, customer ID, or an organization-issued identifier. Only after locating the account does the system verify the user with a credential such as a password, passkey, security key, certificate, or another authentication method.

The identifier answers the question **“which account are we looking up?”**; the credential answers the question **“has the person signing in proven control over that account?”**. The two concepts often appear side by side on a login screen, yet they serve distinct security roles.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the login identifier is the entry point of the authentication flow. Identifier design affects account lookup, privacy, account linking, account recovery, anti-enumeration, and identity lifecycle management. A memorable identifier makes sign-in convenient, but you must avoid treating an email address or phone number as an immutable internal identifier.

After this lesson, learners can:

- Distinguish between login identifier, internal subject ID, username, and credential.
- Choose identifiers suited to the application type and user base.
- Design uniqueness, namespaces, and tenant scoping.
- Normalize emails, phone numbers, and Unicode consistently.
- Handle identifier changes, verification, reuse, and revocation.
- Design account lookup without disclosing whether an account exists.
- Protect account linking, recovery, and migration workflows.
- Test collisions, enumeration, normalization, and edge cases.

## 2. How do identifier, subject, and credential differ?

An identity system typically maintains multiple values associated with the same user. Do not treat all of them as having the same meaning.

| Concept | Role | Example |
| --- | --- | --- |
| **Login identifier** | Value entered by the user to look up an account | username, email, phone number |
| **Internal subject ID** | Stable key used by the system to reference a principal | System-issued UUID or random ID |
| **Display name** | Name shown in the UI | Full name or nickname |
| **Credential** | Proof used to authenticate control | Password, passkey, security key |
| **Contact attribute** | Communication channel usable for notifications or recovery | Email, phone number |
| **Federated subject** | Subject identifier scoped to an issuer | Issuer and subject pair from OIDC |

For example, a user signs in with an email address, while the database should reference the account by a stable internal subject ID. If the user changes their email, the subject ID does not need to change; orders, permissions, audit records, and sessions remain linked to the same principal.

An email address can act as both a login identifier and a contact attribute, yet these two roles require separate states. An email entered by the user is not necessarily verified; an email verified today may change ownership or lose control later. Do not use an email value as a permanent linking key across systems without an explicit identity contract.

### 2.1. An identifier is not an authentication secret

Usernames, emails, and phone numbers are meant for identification or lookup. They should not be treated as passwords or authentication factors. Knowing someone's email does not grant permission to sign into their account.

Similarly, an internal subject ID might appear in logs or internal URLs depending on design, but it must never serve as a credential. Allowing sign-in merely by knowing a user ID is a critical authentication flaw.

### 2.2. One person can have multiple identifiers

An account can support a username and an email, multiple verified emails, or multiple contact methods per policy. These identifiers must point to the same principal while maintaining clear uniqueness and lifecycle rules.

For example:

- Username used for daily sign-in.
- Email used for sign-in or receiving notifications.
- Phone number used for recovery if policy permits.
- Employee ID used in internal systems.
- Federated subject used to link with an IdP.

Do not assume every identifier has the same trust level or can be used for every purpose.

## 3. Choosing a login identifier type

Identifier selection depends on the user audience, account operations, sensitivity level, and support capabilities.

| Identifier type | Advantages | Limitations and risks |
| --- | --- | --- |
| **Username** | Stable per account, requires no separate contact channel | Users may forget it; requires handling uniqueness and renaming |
| **Email** | Memorable, convenient for contact and recovery | Can change owners, have mailbox takeover, aliases, or differing normalization |
| **Phone number** | Convenient on mobile and for OTP | Can be recycled, ported, SIM-swapped, or shared |
| **Employee/customer ID** | Suitable in organizations with an authoritative issuer | Should not leak internal info; needs namespace and reissuance process |
| **Opaque account handle** | Unpredictable and stable if well managed | Hard to memorize; does not provide authentication itself |
| **Federated identifier** | Enables sign-in via an IdP | Unique only within the issuer; may change per IdP configuration |

### 3.1. Username

Usernames work well when an application wants a login name chosen by the user or issued by an organization. Determine:

- Is the username case-sensitive or case-insensitive?
- Are spaces, Unicode characters, or dots allowed?
- Can the username be changed after creation?
- Can a used username be reissued after account closure?
- Are there reserved words like admin, support, root, or system names?
- Is uniqueness enforced globally or per tenant?

Do not make the username identical to the display name and assume users will never change it. Display names can duplicate and need not be unique; login usernames usually require stricter rules.

### 3.2. Email

Email can be convenient for login, but an email address is not an immutable human identifier. A mailbox can be transferred, compromised, shared, renamed, or reclaimed by a provider.

Distinguish between:
- User-declared email.
- Email with verified control.
- Email actively used as a login identifier.
- Email used for notifications.
- Recovery email verified per policy.

A verified email should not automatically be assumed permanently secure. When changing an email, verify the new address and apply appropriate notifications/step-up. Do not automatically merge two accounts solely because they declare the same email.

### 3.3. Phone number

If using phone numbers as identifiers, store and process them in a consistent international format, typically E.164 when appropriate. For example, a Vietnamese phone number must be normalized with its country code rather than comparing input strings in multiple ad-hoc formats.

Phone numbers can be recycled to someone else or have control transferred. Therefore:
- Verify the new number before using it as an identifier or recovery channel.
- Enforce sufficiently strong authentication for number change flows.
- Do not treat SMS OTP as legal proof of identity.
- Apply cooling-off delays or extra checks on high-risk number changes.
- Account for shared phone numbers within families or organizations.

### 3.4. Federated identifier

In OIDC, a subject identifier must be understood within the scope of its issuer. The **iss + sub** pair is the stable identifier per the OpenID Provider contract; never use `sub` alone without `issuer` because two different issuers can emit the same `sub` value.

The email claim in an ID token is not always unique or immutable. If using email to suggest linking, verify `email_verified` per contract and still require a secure account-linking flow. Do not use email as the sole unique key in place of the issuer/subject pair.

## 4. Internal subject ID: the stable principal key

A common design issues a random internal subject ID that carries no business meaning and does not change when username/email/phone changes.

Conceptual model:

~~~text
Principal
  subject_id: 8b3d... (opaque stable ID)
  status: active

LoginIdentifiers
  - type: username
    value: minh.nguyen
    verified: not_applicable
  - type: email
    value: minh@example.test
    verified: true
  - type: phone
    value: +84901234567
    verified: true
~~~

This is a conceptual model. In real systems, identifiers can be stored in a separate table to support multiple values, statuses, history, uniqueness, and lookups.

Benefits of an internal subject ID:

- Data relationships do not break when users change email or username.
- Audit logs can reference a stable principal.
- Multiple login identifiers can be linked to one account.
- Controlled account merge/split is easier to manage.
- Avoids exposing emails or phone numbers as primary keys across many tables.
- Decouples internal identity from external identifiers.

Do not rely on unpredictable sequential numbers as a security mechanism. Opaque IDs reduce guessability and information leakage, yet authorization must still verify permissions on every object.

## 5. Uniqueness and namespaces

An identifier needs rules defining its scope of uniqueness. “Email must be unique” could mean globally unique across the system, unique within a tenant, or unique within an account type.

For example:

| Model | Rule | Use case |
| --- | --- | --- |
| Global uniqueness | One identifier belongs to at most one account system-wide | Consumer service sharing one identity store |
| Tenant-scoped uniqueness | Identifier only needs to be unique within a tenant | Multi-tenant SaaS where each org manages its own users |
| Issuer-scoped uniqueness | Identifier unique within an issuer | Federated identity |
| Type-scoped uniqueness | Username and email have separate namespaces | Systems allowing the same string in different identifier types |

### 5.1. Tenant-scoped identifiers

In a multi-tenant system, the same email may legitimately exist in two different organizations. For instance, one person has an employee account at Company A and a customer account at Company B. If the system needs to isolate the two principals, uniqueness can be defined per tenant.

However, the tenant ID must come from an authenticated and trusted context. Do not let a client pass an arbitrary tenant and look up identifiers in that tenant without authorization checks. Prevent tenant confusion and verify issuer/audience/organization binding.

### 5.2. Registration race conditions

Checking that an identifier does not exist before inserting is insufficient if two concurrent requests attempt to register the same value. Both may read “not found” before either writes.

Use database unique constraints or atomic transactional operations to guarantee uniqueness. Applications must handle conflicts explicitly rather than relying on frontend checks.

### 5.3. Reserved and prohibited identifiers

It may be necessary to block confusing or impersonating names such as support, security, administrator, brand names, or system names. Rules must be clear with an exception process for officially provisioned administrative accounts.

Avoid arbitrary blocklists that prevent legitimate users from choosing their own names. Distinguish between names implying false ownership, system names, and ordinary words.

## 6. Normalizing identifiers before lookup

If registration and sign-in apply different normalization rules, users may fail to find their accounts or two distinct values may collide into one.

Normalization rules should be defined per identifier type rather than using one generic function for all types.

### 6.1. Email normalization

Outer whitespace can be trimmed and domains normalized per appropriate hostname/IDN rules. However, be cautious with the local-part before the `@`:

- Case-sensitivity rules for the local-part depend on the receiving mail system; do not arbitrarily lowercase all emails assuming every provider behaves identically.
- Dots or plus-addressing in certain providers are not universal email rules.
- Do not strip `+tag` suffixes or dots to merge addresses without a contract with the provider.
- Do not apply a transformation that merges two distinct mailboxes into one account.

If the product decides to compare emails case-insensitively, define it explicitly, apply it consistently, and resolve collisions before rollout. Keep the user-supplied value for display or audit when needed while storing the canonical lookup value separately.

### 6.2. Phone normalization

Phone numbers must be parsed with country/region context and converted to canonical form prior to lookup. Do not simply strip all non-digit characters and concatenate, because local numbers, country codes, and extensions follow distinct rules.

Conceptual example:

~~~text
Input: 0901 234 567
Region: VN
Canonical form: +84901234567
~~~

The application must define how to handle local formats, missing country codes, extensions, invalid numbers, and unverified numbers. Do not guess the region if users may enter international numbers.

### 6.3. Unicode and usernames

Unicode usernames can contain characters with multiple equivalent representations or visually similar glyphs. For instance, accented letters can be represented as precomposed characters or base characters plus combining marks. Some Latin, Cyrillic, and Greek characters look nearly identical despite having different code points.

Principles:
- Define the permitted character set and normalization rules.
- Consider NFC for canonical equivalence when appropriate for the product.
- Do not blindly apply NFKC if it alters semantics or merges unintended characters.
- Detect or restrict confusables in sensitive identifiers.
- Display identifiers in ways that help users spot unusual characters.
- Apply the same rules across registration, login, identifier change, and recovery.
- Do not automatically transliterate all Unicode characters to ASCII if the product supports international languages.

Normalization must be designed as part of the data contract. Changing normalization algorithms after accounts already exist can introduce collisions; test beforehand and prepare a migration plan.

## 7. Lookup flow during sign-in

A typical login flow can:

1. Receive the identifier from the form or client.
2. Validate input size, encoding, and format.
3. Resolve tenant/issuer context from a trusted source.
4. Normalize the identifier according to the selected type.
5. Look up the principal and identifier status.
6. If the account has multiple methods, select the appropriate authentication flow.
7. Verify the credential.
8. Apply MFA, risk policy, and authentication context.
9. Issue a session/token after successful authentication.
10. Write a safe audit event.

~~~mermaid
flowchart TD
    A[User enters identifier] --> B[Validate size and format]
    B --> C[Resolve tenant / issuer context]
    C --> D[Normalize by identifier type]
    D --> E[Lookup principal]
    E --> F{Valid account and identifier?}
    F -- No --> G[Generic response, do not disclose status]
    F -- Yes --> H[Select credential / authentication flow]
    H --> I[Verify credential]
    I --> J{Authentication passed?}
    J -- No --> K[Rate limit, audit, and safe response]
    J -- Yes --> L[MFA / risk / step-up if policy requires]
    L --> M[Create session or token]
~~~

Lookup only identifies a candidate principal. Never create a session or disclose account information before the credential is verified. If the identifier does not exist, is locked, or the credential is wrong, external responses should avoid exposing information that enables account enumeration.

### 7.1. Multiple identifiers on one form

If a form accepts either username or email, the backend must disambiguate the identifier type clearly without creating ambiguous behavior. You can use a single “username or email” field with a rule-based parser, or require the user to choose the identifier type.

Do not probe multiple namespaces indiscriminately without bounds, where one string could resolve to different accounts depending on tenant or identifier type. If a value could be one person's username and another person's email, define precedence rules or design namespaces to eliminate ambiguity.

### 7.2. Preventing account enumeration

Account enumeration occurs when an attacker determines whether an account exists via responses from login, registration, recovery, or identifier-change endpoints.

Avoid:
- Returning “email does not exist” while returning a different message for wrong password.
- Distinctly different response times between existing and non-existing accounts.
- APIs returning status codes, error codes, or metadata that reveal account status.
- Recovery forms directly confirming whether an email has an account.
- Sending externally observable differing notifications without mitigation.

Use generic responses such as “If the information matches an account, we will send further instructions.” Internally, still record specific reason codes for operations. Rate limiting and monitoring should apply by IP, device/risk context, and suitably hashed or protected identifier.

Do not artificially slow down every request drastically just to mask timing; balance UX, anti-automation, and consistent behavior.

## 8. Identifier lifecycle

Identifiers have their own lifecycle distinct from the internal subject and credentials.

States may include:

- **Pending:** newly declared but unverified.
- **Verified:** completed an appropriate verification workflow.
- **Active:** permitted for sign-in or contact per policy.
- **Suspended:** temporarily halted due to risk or dispute.
- **Retired:** no longer used for current purposes.
- **Revoked:** withdrawn due to error, compromise, or administrative reason.

Not every system needs all states, but you must separate unverified values from values permitted for recovery or sign-in.

### 8.1. Changing an identifier

When changing an email, phone, or username:

1. Reauthenticate the requester commensurate with risk.
2. Check that the new identifier is not already assigned to another principal in the corresponding namespace.
3. Verify control of the new identifier if it is an email/phone.
4. Notify the old channel per policy.
5. Update the new identifier in a safe transaction.
6. Revoke or mark the old identifier as retired.
7. Update recovery, federation mappings, and dependent systems.
8. Record audit events and monitor for takeover signs.

Do not move an identifier to active status merely because the user entered it. If verification fails, keep it pending or cancel the request.

### 8.2. Reuse and cooling-off periods

An old email or phone number can be reused by someone else. If the system reserves old identifiers forever, new users may be unable to register; if reissued immediately, the new user could receive recovery emails for the old account.

Policy may enforce a cooling-off period before reissuance, send notifications to old channels, and unlink identifiers from closed accounts. Duration depends on identifier type, legal rules, and takeover risk. Do not use a single fixed duration for all data types.

For usernames, reissuance may cause someone else to receive old notifications or links. Consider keeping old usernames reserved or disallowing reissuance when confusion risk is high.

### 8.3. Closed or deleted accounts

Account deletion does not necessarily mean every identifier is freed immediately. Consider:
- Are there data retention or audit obligations?
- Can the identifier be used to restore a deleted account?
- Is there a risk of a new person receiving old communications?
- Is a tombstone needed to prevent re-creation or account confusion?
- Does deletion affect federated links and active sessions?

Retain only the minimum data required by retention policy; do not keep sensitive identifiers indefinitely purely as a vague precaution.

## 9. Identifiers in account recovery

Recovery often starts with an email, phone number, or username. Yet knowing an identifier does not prove the requester is the account owner.

A recovery flow must:
- Not disclose whether an account exists.
- Send challenges to verified channels or require appropriate proof.
- Evaluate channel freshness and trust level.
- Require backup credentials/MFA when risk is high.
- Notify existing channels when identifiers/recovery settings change.
- Revoke sessions/tokens on signs of takeover.
- Provide a review process for users who lost access to old identifiers.

Do not allow an email or phone number just added within a suspicious session to serve as the sole proof for immediate recovery. An attacker holding a hijacked session could add a new channel and use it to take over the account permanently.

### 9.1. An identifier is not a recovery secret

Do not use questions like “what is your email?” or “what is your phone number?” as authentication proof. These are identification/lookup data, not strong secrets. Security questions based on easily guessed or discoverable personal details should likewise never be the sole recovery factor.

### 9.2. Notifications and post-recovery protections

After changing an identifier or completing recovery, it may be necessary to:
- Notify both old and new channels.
- Destroy old or risky sessions.
- Revoke refresh tokens and suspected compromised credentials.
- Place temporary restrictions on subsequent changes or sensitive transactions.
- Allow users to report unauthorized changes.
- Audit events and provide support workflows.

## 10. Account linking and federated login

Account linking connects an internal account with an identity from an IdP or another login method. Do not automatically link solely because two accounts share the same display email.

With OIDC:
- Verify ID token signature, issuer, audience, expiry, and nonce.
- Use the `issuer + subject` pair as the federated identity key per profile.
- Only use the email claim if policy permits and verify `email_verified` per issuer.
- Require the user already signed into the current account to confirm linking.
- If linking another account, require independent authentication on both sides.
- Protect against replay and CSRF during linking.
- Audit events and allow viewing and unlinking per policy.

For example: an internal account already has email `minh@example.test`. A user signs in via an IdP returning the same email. If the system merges automatically, an attacker could exploit a weak IdP or unverified email to take over the account. Require an explicit authenticated linking flow and issuer/subject verification.

### 10.1. One identifier across multiple issuers

Two IdPs can emit the same email or the same `sub` value. Never omit `issuer` from the linking key. The issuer/subject pair separates identity namespaces.

If an IdP changes `sub` or migrates from pairwise subjects to public subjects, coordinate migration per provider contract. Never infer that matching emails mean the federated identity belongs to the same principal.

## 11. Identifier migration

When changing a login identifier scheme—such as migrating from username to email or adding phone login—avoid locking out accounts or introducing collisions.

A migration process can:

1. Define old and new namespaces.
2. Analyze collisions under the new normalization rules.
3. Determine verification sources for the new identifier.
4. Keep the internal subject ID stable.
5. Add the new identifier in pending status.
6. Verify and activate per principal.
7. Maintain sign-in via the old identifier during the transition if policy permits.
8. Notify and assist users experiencing collisions.
9. Retire the old identifier upon completion.
10. Audit changes and monitor login failures.

Do not batch-convert emails/usernames via lowercase or Unicode normalization without checking collisions beforehand. Migrations need backups, rollback plans, and testing on sanitized data.

## 12. Secure storage and lookup

A data model can separate the principal from its identifiers:

~~~sql
CREATE TABLE principal (
  subject_id UUID PRIMARY KEY,
  status VARCHAR(20) NOT NULL
);

CREATE TABLE login_identifier (
  identifier_id UUID PRIMARY KEY,
  subject_id UUID NOT NULL REFERENCES principal(subject_id),
  identifier_type VARCHAR(20) NOT NULL,
  namespace_id VARCHAR(100) NOT NULL,
  canonical_value VARCHAR(320) NOT NULL,
  display_value VARCHAR(320),
  status VARCHAR(20) NOT NULL,
  verified_at TIMESTAMP NULL,
  created_at TIMESTAMP NOT NULL,
  UNIQUE (identifier_type, namespace_id, canonical_value)
);
~~~

This is an illustrative schema; data types, lengths, indexes, collations, encryption, and constraints must be adapted to your database and actual identifier rules.

Notes:
- The unique constraint must apply to the canonical value within the namespace.
- Do not store passwords in the identifier table; passwords require a dedicated credential store/format with proper password hashing.
- Restrict read permissions on identifiers, especially email/phone.
- Use encryption or tokenization when at-rest protection is needed.
- Lookup indexes must not expose data in dashboards or query logs.
- Audit identifier changes without logging credentials or tokens.
- Consider a keyed hash/HMAC lookup index if the threat model requires it; plain hashes of emails/phones can be dictionary-attacked.
- Use transactions to update identifiers and verified status consistently.

Never use MD5/SHA-1 or plain fast hashes to “protect” emails/phones. The value space of emails/phones is predictable; unkeyed hashes can still be guessed. If using a keyed index, the HMAC key must be protected with a rotation/migration plan.

## 13. Rate limiting and anti-identifier-probing

Login endpoints can be abused to test batches of emails, usernames, or phone numbers to discover accounts or prepare credential stuffing.

Controls can include:
- Rate limiting by IP, candidate account, device/session, and network reputation.
- Distributed tracking so attackers cannot evade limits by rotating IPs continuously.
- Limiting password/OTP attempts separately from lookup.
- Progressive delays or additional risk-based challenges.
- Generic error responses that do not disclose account state.
- Password spraying and credential stuffing detection.
- Alerts when one identifier is tried from many sources or many identifiers from one source.
- Avoiding permanent account lockout solely based on external attempt counts, preventing denial of service.

When rate-limiting by identifier, use a protected representation or keyed hash in telemetry instead of logging raw emails/phones. Ensure keys and log data have restricted access.

### 13.1. Do not turn identifier lookup into an oracle

An endpoint checking “is this email registered?” can be abused to harvest user lists. If the product requires availability checks during registration, rate-limit it, avoid returning profile data, and consider controlled responses.

For enterprise systems, revealing whether an employee ID has an account can also be sensitive information. Never assume identifiers are public information.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using email as permanent primary key | Email changes break data relationships | Use a stable internal subject ID |
| Treating email/phone as a credential | Someone knowing the identifier may be mistaken as authenticated | Verify credentials separately |
| Auto-linking by email | Account takeover via unverified email or weak IdP | Two-sided authenticated linking flow and issuer/subject |
| Lowercasing all emails without policy | May merge distinct mailboxes | Define canonicalization and resolve collisions |
| Stripping email +tags/dots | Merges addresses outside provider rules | Do not apply provider-specific rules globally |
| Allowing visually identical Unicode strings | Username impersonation | Normalization, confusable detection, and clear display |
| Missing namespace/tenant scoping | Collisions or accessing wrong principal | Scoped unique constraints |
| Non-atomic check-then-insert | Two accounts receive the same identifier | Database unique constraints/transactions |
| Reporting “account does not exist” | Account enumeration | Generic responses and rate limits |
| Treating verified phone number as permanent | New owner of recycled number can recover old account | Lifecycle, revalidation, and notifications |
| Using identifier as recovery secret | Attacker only needs public info | Independent recovery proof and step-up |
| Reissuing identifier immediately after deletion | New user receives old links or recovery | Cooling-off/tombstone per policy |
| Using `sub` without `issuer` | Mixes subjects across multiple IdPs | Key by `issuer + subject` |
| Logging raw identifiers everywhere | Leaks personal data and account lists | Masking, access controls, and retention |

## 15. Example: login design for a multi-tenant service

A SaaS service serves multiple companies. Users can sign in with their work email, yet the same email may be invited into multiple tenants with different roles.

A possible design:

1. User enters email.
2. System validates format and normalizes per email policy.
3. System resolves the tenant via controlled invitation, organization selection, or domain discovery; never trust an arbitrary client-supplied tenant ID.
4. System looks up the principal by namespace/tenant and identifier.
5. If the tenant is not yet resolved, present an organization selection flow without leaking unauthorized tenant lists.
6. User authenticates via passkey/password or the tenant-configured IdP.
7. Backend checks principal membership, tenant status, and permissions.
8. Session is bound to the verified subject ID and tenant context.
9. If the user changes email, update the login identifier while preserving subject and membership.
10. If a tenant revokes access, invalidate membership/sessions per policy.

In this architecture, email is solely a lookup input. Tenant access comes from verified membership and server-side authorization.

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Login UI
    participant I as Identity Service
    participant T as Tenant Directory
    participant A as Authenticator
    U->>W: Enter email
    W->>I: Login identifier
    I->>I: Normalize per policy
    I->>T: Resolve trusted tenant context
    T-->>I: Namespace and membership candidates
    I->>A: Initiate authentication for matched principal
    A-->>I: Credential verification result
    I->>I: Check status and policy
    I-->>W: Session bound to subject + tenant
~~~

## 16. Login identifier review checklist

| Question | Sign of good design |
| --- | --- |
| Are identifier and credential separated? | Identifier only looks up; credential authenticates |
| Is there a stable internal subject ID? | Changing email/username does not alter principal key |
| Is the identifier type appropriate? | Clear rationale for username, email, phone, or federated subject |
| Is uniqueness clearly namespaced? | Global, tenant, or issuer scope defined |
| Is normalization specified? | Same rules across register/login/change/recovery |
| Are emails handled cautiously? | No arbitrary merging of +tags, dots, or local-part |
| Are phones normalized? | Region and E.164 handled explicitly |
| Is Unicode controlled? | Normalization and confusable policy tested |
| Do identifiers have states? | Pending, verified, active, suspended, retired |
| Are identifier changes secure? | Reauth, verify new value, notify old channel, audit |
| Is there a reuse policy? | Cooling-off/reservation and account deletion addressed |
| Does recovery avoid relying solely on identifiers? | Independent proof and risk controls present |
| Is account linking verified? | Issuer + subject and linking flow protected |
| Is lookup anti-enumeration? | Errors and timing controlled; rate-limited |
| Does the database enforce uniqueness? | Unique constraints and atomic transactions |
| Are logs protected? | Masked or keyed representations, bounded retention |
| Is tenant context trusted? | Membership and scope checked at backend |
| Is there a migration plan? | Collision analysis, rollback, and user support |

### Self-check scenarios

**Scenario 1:** A user changes their login email. Should email replace the primary key of every table?

**Answer:** No. Use a stable internal subject ID; email is merely a mutable identifier.

**Scenario 2:** Two users share the same email returned from two different issuers. Are they the same federated identity?

**Answer:** Cannot be concluded from email alone. Use the `issuer + subject` pair and an authenticated account-linking process.

**Scenario 3:** Someone enters an email into a recovery form. The system returns “email does not exist”. What is the risk?

**Answer:** Attackers can use the endpoint to harvest account lists. Use generic responses, rate limits, and internal auditing.

**Scenario 4:** One email provider ignores plus signs in addresses, so the system strips everything after the plus sign before lookup. Is this safe?

**Answer:** No. That is not a universal rule across all mailboxes. Apply provider-specific rules only under an explicit contract; never merge emails arbitrarily.

**Scenario 5:** A user verified a phone number two years ago. Can that number be used as the sole recovery factor today?

**Answer:** Not automatically. The number may have been recycled or compromised. Evaluate freshness, revalidate, and combine proofs per policy.

**Scenario 6:** A Unicode username contains a character visually identical to a Latin letter but from another alphabet. How should the system handle it?

**Answer:** Enforce a clear Unicode/confusable policy, warn or restrict confusing characters, and keep rules consistent between registration and login.

## 17. Key takeaways

**A login identifier helps the system locate a principal; it does not prove the person signing in controls the account.** Emails, phone numbers, usernames, and federated subjects have distinct properties and lifecycles. Use a stable internal subject ID to link data, define namespaces/tenants clearly, and separate declared status from verified status.

A secure design requires consistent normalization, intentional Unicode and collision handling, database-enforced uniqueness, lifecycle rules for identifier changes/reuse, protected recovery and account linking, and anti-enumeration responses. Identifiers should only be used within their defined purpose; credentials and authorization must still be verified independently on every access flow.
