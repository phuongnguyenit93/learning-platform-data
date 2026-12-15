# Identity attribute

> **Chapter:** Identity  
> **Topic:** Identity attribute

An **identity attribute** is a piece of data describing a **subject** (*subject/principal*) within an identity system: display name, email address, phone number, employee ID, department, account status, registered authentication methods, or attributes of a device/service. Attributes may be self-asserted by the subject, issued by the system, verified by an authoritative party, or derived from other data. **Not all attributes are equally accurate, immutable, unique, or trustworthy.**

In authentication systems, understanding identity attributes answers: "Which **subject** is authenticating?", "To what extent has this email been verified?", "Can attributes returned by an Identity Provider (IdP) be trusted?", "Are attributes sufficient to grant permissions?", and "What happens when a phone number changes owners or a user transfers organizations?". This lesson builds a data model and trust-boundary discipline for using identity attributes safely alongside credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **identity**, **identifier**, **attribute**, **credential**, **claim**, and **authorization**.
2. Classify attributes by semantics, stability, issuing source, sensitivity, and verification level.
3. Model attributes with **value + source + verification state + timestamp + scope**.
4. Design the lifecycle for adding, reading, updating, verifying, revoking, and deleting attributes.
5. Identify risks of attribute spoofing, account takeover, tenant confusion, reassigned email, stale claims, and improper account linking.
6. Use attributes safely across login, SSO, tokens, permission checks, and account recovery.

## 2. Identity is not synonymous with a data field

**Identity** is the set of information and relationships used to recognize a subject in a context. A subject may be a person, service account, application, device, or workload. **Identifier** is a value used to reference the subject within a defined scope. **Identity attribute** describes characteristics of the subject.

For example, a learner profile might include:

| Field | Role | Key consideration |
| --- | --- | --- |
| **`user_id = usr_8f2`** | Platform-issued internal identifier | Should be stable, never reused; unique within designed scope |
| **`display_name = Minh Anh`** | Presentation attribute | Can collide, change, or be self-asserted; never use as account key |
| **`email = minhanh@example.org`** | Contact attribute, sometimes used for login | Can change owners; must remain separate from internal ID |
| **`email_verified = true`** | Email verification status | Only reflects a verification workflow at a point in time |
| **`school_id = school-72`** | Organizational relationship | Source must be trusted, scoped, and current |
| **`role = teacher`** | Attribute usable in authorization | Never trust client-sent values; still enforce API permissions |
| **`account_status = active`** | Account status | Updated by the identity management component |

One person may have multiple accounts across systems; one account may have multiple emails, credentials, and sessions; two accounts may share a name or have used the same email at different times. **One email does not always correspond uniquely to one person or one account.**

### 2.1. Six concepts to keep separate

| Concept | Question answered | Example |
| --- | --- | --- |
| **Identity** | How does the system represent the subject? | Learner profile in a school tenant |
| **Identifier** | Which exact subject is referenced? | Internal user ID, IdP `issuer + subject` pair |
| **Attribute** | What traits does the subject have? | Email, department, status |
| **Credential / authenticator** | How does the subject prove control of the identity? | Password, passkey, private key, TOTP |
| **Claim / assertion** | What is a party asserting about the subject? | Email verified according to an IdP's statement |
| **Authorization** | What may the subject do with this resource? | Grade assignments in an assigned class |

A **claim** is typically how attributes travel across systems; it is trustworthy only after verifying the issuer, issuance method, scope, and **authority over that specific attribute**. **Authentication** verifies evidence of identity control; it **does not automatically** prove every profile attribute is accurate or grant all permissions.

## 3. Classifying identity attributes

A single attribute may belong to multiple categories simultaneously. Classification clarifies who may update it, what verification is required, and how it can be used.

### 3.1. By function

| Category | Examples | Usage |
| --- | --- | --- |
| **Identifying** | Internal user ID, IdP subject, employee ID | Record linkage and account mapping |
| **Descriptive** | Display name, avatar, language | UI personalization |
| **Contact** | Email, phone, mailing address | Notifications, contact, recovery |
| **Organizational/relational** | Tenant, department, class | Policy scoping |
| **Status** | Active, suspended, deprovisioned | Restricting login and operations |
| **Security/authentication** | Registered MFA, last re-auth time | Step-up and credential changes |
| **Permissions/entitlements** | Roles, groups, entitlements | Input to authorization decisions |
| **Device/workload** | Device ID, service account, certificate subject | Device/service identity |

### 3.2. By provenance and trust level

- **Self-asserted:** entered by the user, e.g., display name or unverified email. Suitable for display, insufficient for critical decisions.
- **System-issued:** issued/managed by the system, e.g., internal user ID, account status.
- **Verified:** passed a check for **one specific attribute**; e.g., mailbox control at email verification time.
- **Federated:** passed from an IdP, HR, or partner system via OIDC/SAML/SCIM or other integration; requires verifying source and source authority.
- **Derived:** computed from other data, e.g., "of age" derived from date of birth; requires understanding source data, formula, and timestamp.

A "verified" attribute does not imply absolute certainty. Interpreting it requires knowing **who verified it, what was verified, how, when, and for what purpose**. The same value typed by a user versus issued by an authoritative HR system carries different trust levels.

### 3.3. By stability and uniqueness

| Attribute | Real-world behavior | Suitable as long-term account key? |
| --- | --- | --- |
| Internal opaque ID | Designed immutable, never reused | **Yes**, within issuing system scope |
| IdP `issuer + subject` pair | Scoped to issuer and subject policy | **Yes**, given explicit stability/non-reassignment contract |
| Email | Can change, be shared, revoked, or reassigned | **No** |
| Phone number | Can port carriers, change, or be reassigned | **No** |
| Display name | Easily collides, easily changed | **No** |
| Employee ID | May be reused depending on organization | Only if identifier policy guarantees non-reuse |
| IP, user-agent | Volatile, shared, partially spoofable | **No**; contextual signal only |

OIDC may issue **pairwise subject identifiers** that differ per client/sector. Do not assume two different subjects are always two different people, or that matching subjects from two issuers represent the same person. When linking accounts, typically use the **`issuer + subject`** pair, adding tenant when architecture requires.

## 4. Modeling attributes as contextual assertions

Small systems may store email, phone, and name directly on a profile. However, when attributes govern login, recovery, access control, or auditing, storing bare strings and booleans is rarely enough.

### 4.1. Illustrative data model

~~~json
{
  "subject_id": "usr_8f2",
  "tenant_id": "tenant_school_72",
  "attribute": "email",
  "value": "minhanh@example.org",
  "source": {
    "type": "self_asserted",
    "id": "user_profile"
  },
  "verification": {
    "status": "verified",
    "method": "email_link",
    "verified_at": "2026-05-10T09:00:00Z"
  },
  "updated_at": "2026-05-10T09:00:00Z",
  "purpose": ["notification", "account_recovery"]
}
~~~

This is an **illustrative model**, not a standard protocol format. The `verification` field only states that **control of the email address** was checked; it does not prove legal name, organizational account ownership, or MFA level. The `purpose` field expresses policy-allowed uses, not automatic evidence.

Large systems may add expiration timestamps, version numbers, observation time, verification transaction IDs, updating actor, authoritative source, retention policy, and revocation history. Not everything needs to sit in one table.

### 4.2. Five dimensions to check before use

1. **Value:** what is the current value, and does it match expected type/format?
2. **Provenance:** which source provided it, and does that source have authority over this data type?
3. **Verification:** what was proven, and when?
4. **Scope:** which subject, issuer, tenant, system, and workflow does the attribute belong to?
5. **Freshness:** is the data still valid and recent enough for the current decision?

Example: a school's IdP returning `department = IT` can be used to display the department. Yet if that IdP lacks authority to grant **platform administrator** rights, the application must not infer an admin role. Even if the department was accurate yesterday, the employee may have transferred today.

## 5. Lifecycle of registering and verifying an attribute

Tracking an email attribute:

~~~mermaid
stateDiagram-v2
    [*] --> Unverified: User declares value
    Unverified --> Pending: Send verification challenge
    Pending --> Verified: Prove email control
    Pending --> Unverified: Expired or canceled
    Verified --> ChangePending: Request email change
    ChangePending --> Verified: Verify new address
    ChangePending --> Verified: Cancel change, keep old email
    Verified --> Invalidated: Revoked / no longer trusted
    Invalidated --> Pending: Re-verify
~~~

The diagram shows **attribute state**, distinct from account state and session state. An account may operate with an unverified email if policy permits, yet that email should not serve as a trusted recovery channel.

Typical registration flow:

1. Issue a stable **internal subject ID**, separate from email and phone number.
2. Receive attribute from client; validate type, length, encoding, and business constraints.
3. Record source as self-asserted and status as **unverified** until proven.
4. Generate a random, single-use, short-lived challenge bound to **account + specific attribute value + `verify_email` purpose**.
5. Upon challenge completion, server checks validity, unused status, and match with current pending value before updating status/`verified_at`.
6. Log security event without logging tokens or verification links; on email change, **never carry over the old `verified` status** to the new email.

Distinguish two statements:

- "This person controlled email A at verification time" — can be supported by email verification.
- "This person is an employee of School A authorized to manage classes" — requires an authoritative organizational source and separate permission checks.

### 5.1. Identity proofing differs from email verification

When business rules require legal identity or organizational standing, checking email is insufficient. **Identity proofing** may verify documents, organizational data, or evidence per applicable policies and regulations. Results must specify **which attribute** was verified, source, method, timestamp, and limits. Do not collapse everything into `"verified = true"` and assume birth date, employee status, payment eligibility, and credentials carry equal trust.

## 6. Identity keys and identity linking

A common mistake is **equating accounts via a mutable attribute**. This frequently causes *account mis-linking* in SSO, social login, or account-merging features.

Design priorities:

- Use **internal `user_id`** as the durable key; never use email as the user table's primary key.
- With OIDC, store **`issuer + sub`**, adding tenant/scope where needed; never use `sub` alone as a global key.
- Define a dedicated relation **external identity → internal user ID**; one user can link multiple IdPs.
- Never auto-merge two accounts merely because emails match, even when both sides declare **`email_verified = true`**.
- Establish policies for when an IdP changes issuer, alters subject issuance, or a user switches tenants or leaves an organization.

Mapping example:

~~~text
Internal user: usr_8f2
Linked identity A:
    issuer: https://idp.school-a.example
    subject: 73cf...
    tenant: school-a
Linked identity B:
    issuer: https://accounts.partner.example
    subject: a842...
    tenant: partner-program
~~~

Do not infer two identity links belong to the same person just because emails match. Safe linking starts from a **sufficiently trusted internal session**, requires re-authentication when appropriate, executes the authentication flow with the new IdP, validates the assertion, and confirms the change. Adding/removing an identity link is a security-sensitive action because it alters entry paths into the account.

### 6.1. Emails and phone numbers can change owners

**Emails** can be renamed, have domain ownership transferred, be revoked, shared, or reassigned. Rules for case sensitivity, Unicode, aliases, dots, and `+tag` suffixes depend on the mail provider. Never blindly apply "strip dots" or "drop everything after `+`" across all domains. Search normalization rules must be explicitly designed without erasing distinctions in original values.

**Phone numbers** can be ported, SIM-swapped, or reassigned. An OTP received today only proves channel control right now, not permanent ownership of an account created years ago.

**Display names** can collide or contain visually confusable Unicode characters. Admin UIs should display internal IDs, tenants, or additional verification info to avoid approving the wrong person.

## 7. Claims in OIDC, SAML, and tokens

With Single Sign-On (SSO), a Relying Party (RP) receives **claims/assertions** from an issuer. These are structured statements; verify both protocol and source authority before acting on them.

### 7.1. Illustrative ID token

~~~json
{
  "iss": "https://login.school-a.example",
  "sub": "idp-subject-417",
  "aud": "learning-web-client",
  "exp": 1790000300,
  "iat": 1790000000,
  "email": "teacher@example.org",
  "email_verified": true,
  "name": "Giảng viên A"
}
~~~

This JSON payload is illustrative only, **not proof of a verified token**. The RP must validate signature, trusted issuer, valid client audience, expiration, and flow-specific OIDC constraints (nonce when required). With Authorization Code, protect the callback using `state`, PKCE, and exact redirect URIs. `email`/`name` claims remain IdP-asserted data requiring clear agreements before use in critical workflows.

| Claim | Meaning | Safe check/usage |
| --- | --- | --- |
| **`iss`** | Issuer | Must match trusted issuer |
| **`sub`** | Subject ID at issuer | Map together with `iss` and proper scope |
| **`aud`** | Token recipient | RP must be an allowed audience |
| **`exp / iat`** | Expiration/issued at | Check time bounds; do not confuse with email verification timestamp |
| **`email`** | IdP-asserted email | Contact attribute per policy |
| **`email_verified`** | Assertion that IdP verified email | Does not prove legal identity or role |
| **`name`** | Display name | Neither an identifier key nor a basis for granting permissions |

OAuth 2.0 access tokens target **resource servers** within appropriate audience/scope; do not use an access token as an ID token to infer client login. Conversely, APIs must not accept ID tokens as access tokens. A validly signed JWT can still hold stale claims or come from an issuer lacking authority over roles. **Signature validity alone does not prove every claim is authoritative for every workflow.**

### 7.2. Trust boundaries

~~~mermaid
flowchart LR
    U["User"] -->|"Credential"| I["IdP"]
    I -->|"ID token / assertion"| R["Relying Party"]
    R -->|"Verify issuer, signature, audience..."| M["Identity mapping"]
    M -->|"Issuer + subject + tenant"| D[("Internal profile")]
    D -->|"Provenance-tracked attributes"| A["Authorization Policy"]
    C["Client self-sends role / email"] -.->|"Untrusted"| R
~~~

The RP must know which attributes the IdP is authorized to assert. Never accept client-sent `role`, `tenant_id`, or `email_verified` and write them straight into the identity store. Never grant membership in tenant B simply because tenant A's IdP emitted a similarly named claim.

### 7.3. Claims can be stale even when a token is unexpired

An IdP issues a JWT at 08:55 with role `admin`; at 09:00 the user's permissions are revoked. If the JWT expires at 10:00 and the API only reads the claim, that person can continue operating. This is an **attribute freshness problem**, not necessarily a signature bug.

Mitigation options: shorten TTLs, query current permissions for sensitive operations, use introspection/revocation, check permission version counters in the data store, or consume deprovisioning events to invalidate sessions/tokens. Choose based on revocation latency requirements and risk level.

## 8. Attributes during credential authentication

Identity attributes typically serve three roles:

1. **Account lookup:** user enters email/username, server resolves internal user ID, then checks credentials belonging to that subject. A login name **is not yet authentication evidence**.
2. **Authentication method metadata:** MFA/passkey enrollment state, last re-authentication timestamp, trusted device status. These attributes must be managed by the authentication service.
3. **Contextual signals:** IP, device, approximate location, credential change history support risk scoring/step-up. Never treat these signals as absolute proof of identity.

### 8.1. With passkeys and WebAuthn

During passkey registration, the system maps **credential ID + public key → internal subject ID**. At authentication, the server sends a fresh challenge and validates RP ID/origin, challenge, signature, and user verification flags per policy. Success proves use of the private key corresponding to a credential registered in that context.

Email/display name can assist account selection, yet cannot replace binding the credential to the subject. Changing an email must never move a passkey to another account. Adding or removing passkeys requires appropriate re-authentication because it changes who can control the account.

### 8.2. With certificates and workload identity

X.509 certificates can carry identifying attributes in Subject/SAN, such as DNS names or workload URIs. mTLS verifies the certificate and proof of private key possession, then maps the expected identifier to a workload and enforces permission policies.

A `CN` value resembling a service name is insufficient to grant access if the trust chain, SAN, key usage, expiration, or issuance policy is invalid. Never trust any CA by default. When a workload is renamed or retired, update mapping attributes and revoke associated credentials.

### 8.3. With MFA and recovery channels

**`phone_verified = true`** only reflects a phone-check workflow per policy; it does not mean the subject currently holds a phishing-resistant MFA authenticator. A newly changed and verified email is also not necessarily sufficient to reset all credentials. Recovery channels are often **alternate entry paths** into an account; changing them should be protected with step-up authentication, alerts, and risk controls.

## 9. Attributes and authorization

**Attribute-Based Access Control (ABAC)** makes decisions using attributes of the subject, resource, action, and environment. This is how identity attributes are **consumed** for authorization, distinct from authentication.

~~~text
Permit(
  subject = usr_417,
  action = "grade_submission",
  resource = submission_99
) iff
  account.status == ACTIVE
  and membership.tenant_id == resource.tenant_id
  and membership.role == TEACHER
  and resource.course_id in subject.assigned_course_ids
~~~

`membership`/`role`/`course` values must originate from an **authoritative source**, never from a client request body. Even an authenticated instructor with role `TEACHER` may grade only **assigned classes**.

### 9.1. Separating three attribute layers

| Layer | Examples | Management approach |
| --- | --- | --- |
| **Durable identity attributes** | Name, email, linked IdP, account status | Stored with provenance/status and lifecycle |
| **Session/authentication context** | `auth_time`, method just used, assurance level, session ID | Tied to authentication event and session lifetime |
| **Dynamic authorization context** | Current role, membership, class permissions | Governed by current policy and validity period |

If an instructor is removed from a class, do not wait until they log out for permissions to update if business rules require immediate effect. Embedding roles in long-lived tokens trades off performance against freshness; define an explicit strategy.

### 9.2. Preventing tenant confusion

In multi-tenant SaaS, `tenant_id` is the data isolation boundary. A request to view School B's data is not valid just because the user logged into School A. Policy must check the **subject – tenant – resource** relationship. Never grant admin rights merely because a user's email suffix matches an organization's domain name.

## 10. Lifecycle of updating, revoking, and deleting attributes

~~~mermaid
flowchart TD
    A["Collect / receive attribute"] --> B["Validate type and scope"]
    B --> C["Attach provenance / verification state"]
    C --> D["Store with proper read controls"]
    D --> E{"Changed / invalidated?"}
    E -->|"No"| F["Use per policy"]
    F --> E
    E -->|"Yes"| G["Check update authority"]
    G --> H["Re-verify if needed"]
    H --> I["Increment version, audit, sync"]
    I --> D
    E -->|"Revoke/delete"| J["Invalidate or delete per policy"]
~~~

### 10.1. Update authority matrix

| Attribute | Who proposes change? | Who confirms? | Required protections |
| --- | --- | --- | --- |
| Display name | User | App per policy | Validation, output encoding |
| Contact email | User/authorized admin | Email verification workflow | Verify new value, send notification |
| Recovery email | User with trusted session | Authentication/recovery service | Step-up, alert old channel |
| Department | HR/org admin | Authoritative org source | Sync, adjust affected roles |
| Admin role | Role-granting authority | Role/policy management service | Authorization, audit, proper approval |
| Account lock status | Security service/authorized admin | Identity service | Users must not self-unlock |
| Internal user ID | System at account creation | Identity service | Immutable, never reused |

### 10.2. Changing email is a multi-step transaction

Suppose a user changes email A to B:

1. Check session and require re-authentication if email is used for login/recovery.
2. Create a pending change bound to internal user ID; **do not mark B as verified before proof**.
3. Send challenge to B, optionally notify A; rate-limit email sending against abuse.
4. Once validated, update B atomically, increment attribute version, and record new `verified_at`.
5. Invalidate old challenges, assess impact on recovery/sessions, and sync dependent systems.

If B already belongs to another account, never auto-merge accounts. Error messages must also avoid creating a **user enumeration** oracle.

### 10.3. Multi-source conflicts

A user might edit their display name in-app while an IdP sends a different legal name. Define **per-attribute source-of-truth rules**: display name managed by user, department managed by HR, admin rights managed by authorization governance. Never apply "last write wins" blindly to roles, memberships, or account statuses. When receiving out-of-order sync events, use versions/timestamps/validity checks so stale events cannot overwrite newer state.

## 11. Security risks when using identity attributes

| Risk | Example | Prevention |
| --- | --- | --- |
| **Client-spoofed fields** | Request sends `role: admin` or `email_verified: true` | Allowlist editable fields, enforce server-side authorization |
| **Mis-linking** | Auto-merging SSO account on matching email | Map `issuer + subject`, require re-authenticated linking |
| **Stale attributes** | Offboarded employee retains role in JWT | Deprovisioning, short TTL, freshness/revocation checks |
| **Email/phone reassignment** | New owner receives old owner's recovery codes | Never use contact info as immutable identity; layered recovery |
| **Tenant confusion** | Role from School A becomes privilege in School B | Bind tenant and scope into mappings/policies |
| **Mass assignment** | Profile API lets user edit `account_status` | Dedicated input schemas, reject forbidden fields |
| **Data exposure** | JWT holds birth date and address, then gets logged | Minimize claims, protect tokens and logs |
| **Fake identity creation** | Bot self-declares someone else's email to request rights | Verify ownership, throttle/defend registration abuse |
| **Unicode/confusables** | Name visually resembles an admin, causing wrong approval | Display trusted internal ID/tenant alongside name |
| **Assurance confusion** | `email_verified` treated as MFA or legal proofing | Explicitly record evidence, scope, and timestamp |

### 11.1. Reassigned email scenario

A learner registers for courses using a corporate email. They leave the company, and the email is reassigned to a new employee. If the app treats "whoever currently controls the email" as "permanent owner of the account," the new employee can use "Forgot Password" to access the former learner's data.

Defensive layers: use a stable user ID; never merge by email; assess recovery channels by risk; guard credential changes with re-authentication; use phishing-resistant auth and commensurate recovery for privileged accounts; and sync deprovisioning when organizational membership ends.

### 11.2. Revoked role scenario

An administrator has privileges revoked at 09:00, while a JWT issued at 08:55 carries `role: admin` valid until 10:00. The API checks only signature and `exp`, so it keeps allowing operations. The flaw is **freshness and current-permission enforcement**; the signature itself may remain valid. Design mechanisms so permission changes take effect within sessions via state checks, short-lived tokens, introspection/revocation, or API policy lookups depending on risk.

## 12. Privacy and attribute data quality

Identity attributes are often personal data, linkable to an individual, or sensitive. Principles of **minimal collection, purpose limitation, access control, secure storage, and policy-driven deletion** must be built in from the start.

- **Data minimization:** collect only truly needed fields. If only `"of age"` is required, consider storing the verification result rather than full birth date where suitable.
- **Purpose limitation:** a notification email is not automatically authorized for login, marketing, or recovery.
- **Access control:** profile APIs return only fields needed by the client; enforce subject and resource authorization to prevent IDOR/BOLA.
- **Storage protection:** TLS in transit, encryption/protection for stored data and backups, key management, and strict read access controls.
- **Audit without secrets:** log actor, changed attribute names, timestamp, source, and outcome; never log OTPs, passwords, verification links, session IDs, or raw tokens.
- **Retention/deletion:** define retention windows per purpose/regulation; separate profiles, audit logs, and analytics copies.
- **Minimize claims:** never dump entire profiles into JWTs/cookies/URLs; signed JWT contents are usually readable.

### 12.1. Data quality and integrity

Fields must have explicit types, lengths, allowed values, and encodings. Search normalization must not collapse two distinct values into the same identity outside policy bounds. Validate inputs, use parameterized queries, and encode outputs properly to prevent injection/XSS. Avoid truncating identifiers or type coercions that lose distinguishing information.

Security-sensitive updates require transactions/optimistic concurrency or equivalent locking so concurrent operations cannot overwrite each other. Use attribute versions to detect clients or sync events acting on stale state.

## 13. Designing a safe attribute-update API

Suppose the frontend calls:

~~~http
PATCH /api/me/profile
Content-Type: application/json

{
  "display_name": "Minh Anh",
  "email_verified": true,
  "role": "admin"
}
~~~

This endpoint should accept only user-editable profile attributes such as `display_name`. It must reject sensitive client-supplied fields to prevent **mass assignment**. Never take `user_id` from a self-asserted request body to decide which record to edit on `/me`; take the subject from the authenticated session.

Pseudocode:

~~~text
update_my_profile(authenticated_session, request):
    subject_id = authenticated_session.subject_id
    validate_session_and_account_status(authenticated_session)

    allowed_fields = {"display_name", "preferred_language"}
    reject_unknown_or_forbidden_fields(request.body, allowed_fields)
    validate_field_types_limits_and_encoding(request.body)

    save_profile_attributes(
        subject_id = subject_id,
        values = request.body,
        source = "self_asserted",
        actor = subject_id
    )
    audit_event("profile_updated", subject_id, changed_field_names_only)
~~~

Admin APIs editing another subject must verify the **actor's permissions on the target subject and corresponding tenant**. Changing recovery email, adding MFA, unlinking an IdP, changing roles, or unlocking accounts require **dedicated endpoints and workflows**, typically paired with re-authentication or risk-based approval.

## 14. End-to-end example: multi-tenant learning platform

A platform serves learners, instructors, and admins across multiple schools. Each user has an internal user ID; schools manage memberships; users can log in via passkey, password + MFA, or federated IdP.

### 14.1. Three records with different roles

~~~text
Identity:
  user_id: usr_417
  account_status: ACTIVE

Contact attribute:
  user_id: usr_417
  name: email
  value: teacher@example.org
  source: self_asserted
  verified_at: 2026-05-10T09:00:00Z

Tenant membership:
  user_id: usr_417
  tenant_id: school-a
  role: TEACHER
  assigned_courses: [course-101]
  source: school-a-provisioning
  effective_from: 2026-05-01T00:00:00Z
~~~

Changing email does not alter `user_id`, so learning and grading history remain intact. When the teacher leaves School A, Membership A is removed; the account may stay active if they still study at School B, yet permissions at School A must be denied.

### 14.2. Usage scenarios

| Scenario | Required checks | Result |
| --- | --- | --- |
| Teacher uses passkey to grade `course-101` | Credential belongs to `usr_417`; account active; authoritative `school-a` membership; assigned to course | Allow if policy satisfied |
| Same teacher grades `course-202` in `school-b` | AuthN succeeds, but lacks `school-b` membership/assignment | Deny |
| Stranger types teacher's email at login | Email is only an input identifier | No session granted without credential proof |
| New owner of old email uses SSO | Issuer + subject do not match `usr_417`'s linked identity | Do not auto-link |
| School A revokes `TEACHER` role | Authoritative membership changes | API permissions reflect change per freshness policy |

### 14.3. Authoritative sources per attribute

| Attribute | Proposed authoritative source | Can it self-grant access? |
| --- | --- | --- |
| Display name | User | No |
| Verified email | Email verification service, scoped to email control | No |
| Account status | Identity service | Used per policy |
| School membership | School-authorized provisioning | Input; still requires scope/resource checks |
| Course assignment | Class management system | Input to per-class permissions |
| Admin role | Authorization/approval workflow | Requires exact tenant and action |
| Latest MFA/passkey timestamp | Authentication service | Used for step-up |

## 15. Design and testing checklist

Before adding or consuming an identity attribute, answer:

1. **Meaning:** what does the data describe? Is it confused with credentials or permissions?
2. **Scope:** unique per user, tenant, issuer, or organization? Can it be reassigned?
3. **Source:** who issues, edits, verifies, and revokes it? Could multiple sources conflict?
4. **Evidence:** what does `verified` mean; are method, `verified_at`, and expiration needed?
5. **Freshness:** must permission changes take effect immediately? How long do tokens and caches live?
6. **Boundaries:** can the client supply it? Is the IdP verified and authoritative for this claim?
7. **Authorization:** does the API enforce resource, action, tenant, and role checks server-side?
8. **Lifecycle:** how are updates, re-verification, deprovisioning, recovery, and deletion handled?
9. **Privacy:** is the field sensitive, who can read it, and does it belong in tokens/logs?
10. **Testing:** have you tested duplicate/reassigned email, wrong issuer, stale roles, mass assignment, tenant switching, and concurrent updates?

## 16. Applied exercise

**Scenario:** An application uses email as the primary key of its `users` table. When receiving an ID token from any IdP with `email_verified: true`, the app merges it with any account sharing that email and assigns roles from the `role` claim. When a user changes email, the app updates the primary key too. A 24-hour JWT holds the entire profile and permission list.

**Tasks:**

1. Name at least **five identity attribute risks** in this design.
2. Redesign the identity, email, and external identity mapping tables so changing email does not break links.
3. Propose authoritative sources for email, membership, and role; specify verification steps before granting permissions.
4. Choose a mechanism to address stale roles in JWTs when near-instant revocation is required.
5. Write test cases for: reassigned email, spoofed role, two issuers with matching subject, cross-tenant access, and profile update containing `is_admin: true`.

**Self-review hints:** internal user ID must be stable; SSO links via `issuer + subject`; `email_verified` does not prove same account; roles need trusted provenance and right tenant; access tokens need proper audience and freshness; clients must never modify security state directly.

## 17. Key takeaways

- **An identity attribute** is an assertion about a subject, always carrying **source, scope, timestamp, and trust limits**.
- **Stable identifiers** keep data relationships intact; emails, phone numbers, and display names should not serve as long-term identity keys.
- **A validly signed claim** only shows an issuer made a statement; the receiver must also verify whether the issuer has authority over **that specific attribute**.
- **Authentication** proves credential control; **authorization** decides actions against current permissions and context. They are related yet do not substitute for one another.
- **Attribute lifecycles** directly impact login, SSO, MFA, passkeys, tokens, sessions, account recovery, and deprovisioning. Protect both **modifications** and **consumption** of attribute data.

When a system treats each attribute as a scoped assertion with provenance and boundaries rather than inherently trusted strings, authentication, account linking, and authorization become far more resilient to identity changes and real-world attacks.
