# Account Identifier — Account Identifiers in Authentication Systems

> **Chapter:** Account  
> **Topic:** Account identifier  
> **Context:** Module SECURITY_AUTHENTICATION_FUNDAMENTALS studies how identity is authenticated via credentials, passwords, MFA, passkeys, certificates, tokens, and sessions; from there, we design sign-in, identity linking, and account recovery flows with clear trust boundaries.

## 1. What is an account identifier?

An **account identifier** is a value used to **reference or locate an account within a defined scope**. An account is a system-managed record with status, sign-in credentials, contact information, policies, and access permission relationships. An identifier tells the system **which account is being referred to**; the identifier itself **does not prove that the caller owns the account**.

For example, a person can sign in to the same account using the username *minh.nguyen*, email *minh@example.org*, or a registered passkey. These three ways to initiate sign-in can all lead to a single internal account with immutable ID *acc-1742*. When the user changes their email, the internal ID should remain unchanged.

Three questions must be kept separate:

1. **Account identification:** which account does the user-supplied string correspond to?
2. **Authentication:** has the interacting party presented valid evidence of control over a credential of that account?
3. **Authorization:** is the authenticated account/subject permitted to perform the requested action?

Signing in with a known email is not equivalent to authentication. Knowing an account ID—even an unpredictable one—does not grant access to the account. An API must still verify the token/session and check permissions for each resource.

### Learning objectives

After this lesson, learners can:

- Distinguish between a stable internal ID, username, email/phone number, credential ID, and federated identifier from an identity provider.
- Choose the **uniqueness scope** for identifiers in single-tenant or multi-tenant applications.
- Design rules for normalization, duplicate checks, registration, modification, revocation, and identifier reuse.
- Describe the secure path from a client-supplied identifier to account ID, credential verification, principal, and session.
- Analyze risks of account enumeration, account confusion, incorrect identity linking, takeover via recovery, and cross-tenant boundary bypass.

## 2. Identifier types are not interchangeable

| Type | Example | Used For | What to Remember |
| --- | --- | --- | --- |
| **Internal account ID** | UUID of an account record | Primary key, data relationships, internal audit, principal creation | Stable, independent of email; neither a secret nor proof of sign-in. |
| **Username / login name** | *minh.nguyen* | User-friendly recognition and account lookup at sign-in | Mutable; must define namespace, normalization, and collision rules. |
| **Email / phone number** | *minh@example.org*, E.164 format number | Communication, sending verification, or sign-in if product allows | Can change hands; “verified” status needs a timestamp and purpose. |
| **External subject ID** | *(issuer, subject)* pair from OpenID Connect | Mapping an IdP identity to an application account | Subject is meaningful within issuer scope; do not infer from name or email. |
| **Credential ID** | Passkey/WebAuthn ID | Locating a registered public key or verification material | Identifies which credential to verify; does not replace account ID. |
| **Session ID** | Random string in a session cookie | Locating session state after sign-in | A bearer secret: whoever holds it can use it within session limits. |
| **Resource ID** | Invoice, profile, or order ID | Referencing business objects | Ownership/access permissions must be checked independently. |

In source code, use semantic names like **accountId**, **loginIdentifier**, **credentialId**, **externalIssuer**, **externalSubject**, and **sessionId**. Using generic variables such as *id* or *user* across multiple layers easily leads to checking the wrong object.

**Distinguish account and identity:** one person may own multiple accounts; one account may link multiple sign-in methods; the same external identity may be mapped according to tenant policy. An account is a system-managed object, not an absolute assertion about a single real-world person.

## 3. Properties of a well-designed account identifier

### 3.1. Uniqueness must have a clear scope

“Unique” always requires answering **within which system, tenant, organization, or provider**.

- **Internal ID:** usually unique across the entire database/application; random UUIDs allow generating IDs with minimal coordination, though a UNIQUE/PRIMARY KEY constraint is still needed.
- **Username:** may be globally unique or unique only per tenant. Two independent companies may both use the username *admin*.
- **Email:** may be used across multiple tenants or multiple accounts depending on business rules. Do not assume by default that each email corresponds to only one account globally.
- **External identity:** for OpenID Connect, the standard matching key is the **(issuer, subject)** pair; if the architecture models per-tenant links, the tenant scope must also be represented in the model and policy.

For example, **tenant A / minh** and **tenant B / minh** can be two distinct accounts. At sign-in, the trusted tenant must be determined before looking up the username. A client simply sending an arbitrary tenant ID is insufficient to establish authority within that tenant.

### 3.2. Stable across the lifecycle

The internal ID should be generated once when creating the account and preserved across events: email changes, username changes, passkey additions, password changes, and MFA method switches. Using email as a primary key can cause an email change to break profile links, billing history, or audit records.

A closed or deleted account may still need to be referenced in logs/audits under data retention policies. Do not automatically reassign an old ID to a new user. **Reusing an email address or username** is a separate policy issue and does not mean reusing an account ID.

### 3.3. No false sense of security

Identifiers can be sequential numbers, UUIDs, or random strings. Unpredictable IDs help reduce certain sequential enumeration behaviors, but **they do not replace authorization checks**. An attacker who knows an account ID must still be unable to view or modify data without authentication and authorization.

A public identifier should also avoid exposing unnecessary information such as personal national ID numbers, dates of birth, sensitive employee IDs, or account creation order if the product has no need for it. Choosing opaque IDs can help reduce structural leakage, but access control must still be enforced.

### 3.4. Consistent matching rules

If *Minh.Nguyen* and *minh.nguyen* are treated as the same username, every component must use the **same canonicalization function** and the same data constraints. If registration allows two names while sign-in normalizes them into one, users can sign in to the wrong account or suffer namespace squatting.

Rules must be decided **per identifier type**, rather than applying one generic lowercase function to email, username, internal ID, OIDC subject, and tokens.

## 4. Choosing identifiers by purpose

A practical model typically includes:

~~~text
Account
  id              = 9b24... (stable internal ID)
  tenantId        = tenant-A
  state           = ACTIVE

Login identifier (0..n)
  username        = "minh.nguyen"      (normalized per policy)
  email           = "minh@example.org" (verified, mutable)
  phone           = "+84901234567"     (verified, mutable)

Authenticator / credential (0..n)
  password_verifier
  passkey_credential_id_1
  totp_authenticator_id_1

Federated identity (0..n)
  (issuer = "https://id.example.org", subject = "abc123")
~~~

These pieces belong to the **same account ID**, yet each has its own properties and verification method. **Not every account must have a username or email.** Technical accounts, guest accounts, passkey-only accounts, or federated identities may have different sign-in paths; product requirements determine the required set of fields.

| Use Case | Design Recommendation | Reason |
| --- | --- | --- |
| Foreign key for invoices, orders | Internal account ID | Does not break when username/email changes. |
| Sign-in form | Username/email/phone per policy, plus tenant context if applicable | Convenient for users; requires accurate mapping. |
| Profile display | Display name separate from login identifier | Display name is not a unique key. |
| SSO connection | Issuer + subject from a trusted IdP | Avoids confusing two IdPs or two subjects. |
| Audit | Internal account ID + event context; minimize PII | Preserves historical relationships when contact identifiers change. |
| API path containing account ID | Resource reference plus server-side permission check | An ID is not proof of access authorization. |

## 5. Canonicalization: turning input into a lookup value

**Canonicalization** converts an input string into a uniform form for matching. This seemingly simple problem easily creates two opposite bugs: **collision** (two different values become one) and **split identity** (two spellings of the same name create two accounts).

### 5.1. Username

An application might allow only ASCII usernames that are case-insensitive, 3–32 characters long, permitting letters, digits, dots, underscores, and hyphens. The server can then trim surrounding whitespace per policy, convert to lowercase using a fixed locale, and validate against a regex. Example:

~~~text
Input:      "  Minh.Nguyen  "
Canonical:  "minh.nguyen"
Display:    "Minh.Nguyen" (if the product stores display form separately)

Later registration of "MINH.NGUYEN"
  -> rejected because canonical username already exists in the same tenant.
~~~

If Unicode is supported, you must explicitly define the Unicode normalization standard, case-insensitive comparison, length rules, and handling of visually confusable characters (confusables). Do not arbitrarily collapse two similar-looking names into one ID, or let two components use different normalization methods. Reserved names such as *admin*, *support*, and *root* are also product policies that must be applied consistently.

### 5.2. Email

Syntactically, email domains are case-insensitive; the local part before `@` has complex rules and may depend on the mail provider. **Do not automatically strip dots, truncate everything after a `+`, or lowercase the local-part for all providers.** Quirks of one email provider are not a global standard.

The application should publish its own email-matching policy, validate format, store the display address, verify mail receipt when required, and manage address ownership changes. If policy allows signing in with email, an index consistent with that policy must be maintained. An email **verified at registration time** is not proof that the mailbox will always belong to the same person in the future.

### 5.3. Phone number

Phone numbers can be stored in international **E.164** format (e.g., +84901234567) after parsing the country code with an appropriate library. Do not treat a well-formatted number as proof of ownership: a separate verification procedure is required. Mobile numbers can be reassigned; SMS is vulnerable to SIM swapping, call/SMS forwarding, and phishing. Changing a phone number or using it as a recovery factor must be a controlled security operation.

### 5.4. Internal ID and IdP subject

Server-issued UUIDs or IDs do not need username-style normalization. For OIDC, **subject is an opaque string compared exactly according to protocol rules**, never arbitrarily trimmed, lowercased, or inferred from email. **Issuer** must also be verified against trusted IdP configuration rather than taking a client-supplied string directly to establish trust.

## 6. A simple storage model with constraints

The following example is illustrative for PostgreSQL. Field names and details vary by business requirements, but the relational model is critical:

~~~sql
CREATE TABLE accounts (
    id          UUID PRIMARY KEY,
    tenant_id   UUID NOT NULL,
    state       TEXT NOT NULL CHECK (state IN ('ACTIVE', 'LOCKED', 'CLOSED')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);

CREATE TABLE login_identifiers (
    id               UUID PRIMARY KEY,
    tenant_id        UUID NOT NULL,
    account_id       UUID NOT NULL,
    kind             TEXT NOT NULL CHECK (kind IN ('USERNAME', 'EMAIL', 'PHONE')),
    canonical_value  TEXT NOT NULL,
    display_value    TEXT NOT NULL,
    verified_at      TIMESTAMPTZ,
    active           BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (tenant_id, account_id) REFERENCES accounts (tenant_id, id)
);

-- Example policy: an active identifier belongs to at most one
-- account per tenant, for each kind.
CREATE UNIQUE INDEX uq_active_login_identifier
ON login_identifiers (tenant_id, kind, canonical_value)
WHERE active = TRUE;

CREATE TABLE federated_identities (
    id          UUID PRIMARY KEY,
    tenant_id   UUID NOT NULL,
    account_id  UUID NOT NULL,
    issuer      TEXT NOT NULL,
    subject     TEXT NOT NULL,
    FOREIGN KEY (tenant_id, account_id) REFERENCES accounts (tenant_id, id),
    UNIQUE (tenant_id, issuer, subject)
);
~~~

**Explanation of design choices in the example:**

- Including the foreign key **(tenant_id, account_id)** prevents attaching an identifier to an account in another tenant. Every request must still undergo tenant permission checks at the application layer.
- UNIQUE constraints are enforced **in the database**, avoiding race conditions when two requests both check “is the name available” and then both write.
- The **active** column reflects policy when aliases are changed or revoked; history can be retained, but inactive rows must not be looked up as active aliases.
- The **verified_at** field indicates a verification event occurred; it does not by itself decide whether the alias may be used for sign-in, authorization, or reset. Policy must also evaluate type, timing, status, and verification method.
- Enforcing uniqueness on **(tenant_id, issuer, subject)** fits designs where each tenant has separate accounts. For designs with a single global identity, a different constraint may be needed. Decide before implementing.
- This schema only represents **identifier mapping**; it does not yet represent password storage, passkey keys, tokens, sessions, pending verification state, or anti-abuse mechanisms.

**Note on unverified emails:** If anyone is allowed to register and indefinitely hold exclusive rights to an unverified email, attackers can squat on other people's emails. Design pending registration states, verification expiration, anti-abuse controls, and conflict resolution procedures. Never treat a pending record as proof of email ownership.

## 7. Registration flow: who gets an identifier?

When a user requests account creation with a username and email, the server should separate **issuing an account ID** from **verifying email control**.

~~~mermaid
flowchart TD
    A["User enters username / email"] --> B["Server validates syntax and policy"]
    B --> C["Normalize by identifier type"]
    C --> D{"Namespace collision?"}
    D -- "Yes" --> E["Appropriate message / handle collision"]
    D -- "No" --> F["Create time-limited registration request"]
    F --> G["Verify channel ownership proof if required"]
    G --> H{"Valid proof?"}
    H -- "No" --> I["Keep pending or expire"]
    H -- "Yes" --> J["Write account + mapping in transaction with UNIQUE"]
    J --> K["Allow sign-in per policy"]
~~~

Invariants to maintain:

1. Account IDs are generated by the system; do not accept an arbitrary account ID that the client wants to claim.
2. Each active alias maps to **at most one account within the chosen uniqueness scope**.
3. Email/phone verification is bound to the **exact account, exact value, exact purpose, and exact request**; tokens/codes are short-lived, attempt-limited, and single-use.
4. Concurrent duplicate requests must be resolved by the database via constraints and expected error handling. Simply “check first, then insert” is insufficient.
5. Account and alias states must be explicitly represented: pending, active, changed, revoked, or locked per design.
6. Client input and URL paths are only **lookup hints**; only server-side verification results allow establishing a session.

If a product creates anonymous accounts before users add an email, a dedicated policy is needed when merging an anonymous account with an existing account: prove control of both contexts before transferring sensitive data.

## 8. Sign-in flow: from login identifier to principal

Suppose an employee signs in with username *minh.nguyen*. The system has tenant A, password and passkey, and requires MFA appropriate to the account type.

~~~text
[Untrusted Client]
  sends username = "minh.nguyen"
        tenant context per product flow
        evidence for chosen method
             |
             v
[Server resolves valid tenant]
  -> canonicalize username per policy
  -> find matching active alias in tenant
  -> obtain internal account ID
  -> check account status
  -> verify appropriate credential/passkey/MFA
  -> construct principal(account ID, tenant ID, auth time, method)
  -> create secure session or token
             |
             v
[Resource API]
  -> verify session/token
  -> check tenant and resource permissions
~~~

For passwords, the verifier must check the registered secret through a secure password-verifier storage mechanism, such as Argon2id with appropriate parameters. For passkeys/WebAuthn, the server must verify the challenge, origin, RP ID, signature, and user presence/user verification conditions per policy, then identify the account owning that credential. The username merely helps **locate the data record to verify**.

If the username is not found, the public response should avoid over-disclosing whether an account exists; you still need defenses against bulk password guessing, credential stuffing, and multi-dimensional rate limiting. Carefully design the failure path of verification to reduce exploitable timing differences, without assuming a generic error message is the sole defense.

Pseudocode example:

~~~java
LoginResult login(TenantContext tenant, String rawUsername, Evidence evidence) {
    TenantId tenantId = resolveAuthorizedTenant(tenant);
    String username = canonicalizeUsername(rawUsername);
    Optional<Account> candidate =
        accountRepository.findActiveByUsername(tenantId, username);

    enforceAbuseControls(tenantId, username, requestContext);

    // Verifier layer hides failure details from the client.
    VerifiedAuthentication verified =
        credentialVerifier.verify(candidate, evidence, requestContext);

    if (!verified.isAcceptable()) {
        throw genericLoginFailure();
    }

    Account account = verified.account();
    Principal principal = new Principal(
        account.id(), account.tenantId(),
        verified.method(), verified.authenticatedAt());

    return sessionService.createFreshSession(principal);
}
~~~

This is **pseudocode**, not a production-ready Java method. Handling return values when no account is found, preventing timing leaks, preventing replay, brute-force protection, challenge implementation, and session storage must rely on vetted libraries and protocols.

A special case is **usernameless sign-in** using a discoverable passkey credential. The authenticator can return sufficient information for the server to locate the credential and infer the account. In that case, the **credential ID and signature verification** help identify the right account; a stable internal account ID is still needed for sessions and permissions. Never infer an account from an unverified credential ID string.

## 9. Federated sign-in: issuer + subject instead of guessing from email

In OpenID Connect (OIDC), the IdP sends identity information to the Relying Party (RP). The **sub** field is the subject identifier issued by the IdP; to distinguish issuers, the application must evaluate **iss** and **sub** together.

~~~text
Sign-in from IdP A:
  iss = https://login.company-a.example
  sub = 00u7fh...            -> internal account acc-1742

Sign-in from IdP B:
  iss = https://identity.company-b.example
  sub = 00u7fh...            -> may be a different account

Email at both IdPs is:
  minh@example.org          -> not sufficient to conclude same account
~~~

**Why?** Two different IdPs can issue the same `sub` value to two completely independent subjects. Conversely, an IdP may use pairwise subjects so the same person has different `sub` values across different applications; nor can you guess it is the same person from the structure of `sub`.

Upon receiving an OIDC result, the RP must:

1. Complete the flow per protocol, protecting the sign-in transaction with **state**, **nonce**, and **PKCE** where specified.
2. Verify the ID token signature and required conditions: **issuer**, **audience**, validity period, nonce, and flow-specific constraints.
3. Only after verification succeeds, look up the external identity mapping table by **issuer + subject** (and tenant if required by the architecture).
4. Create a principal from the **mapped internal account**. If no mapping exists yet, apply a controlled registration or linking flow rather than silently merging by email.
5. Maintain an RP session independent of the IdP authentication step, with its own expiration, logout policy, revocation, and authorization.

Even when the IdP provides the claim **email_verified = true**, that is not sufficient evidence to automatically merge two internal accounts into one. That flag reflects verification under the IdP's policy at a point in time; emails can change or be reassigned, and the existing account may contain sensitive data.

**Account linking:** users must explicitly initiate linking while already having a session on the internal account and authenticating the new IdP identity. The server verifies the mapping does not already belong to another account, applies re-authentication when needed, records an audit log, and sends a security notification. Unlinking must also be controlled to avoid locking out the last sign-in path.

## 10. Mutable identifiers: do not lose history and ownership

### Changing username

An account can change its username from *minh.nguyen* to *minh.n*. The account ID in business data does not change. The system must update the alias in a transaction, enforce the unique constraint, retain appropriate audit logs, and decide when the old username may be reused. If the old username appeared in URLs or mentions, handle redirects and avoid misrouting data to a new owner.

### Changing email/phone number

Do not update to a new address and immediately treat it as verified. Perform the operation within a sufficiently trusted session, require risk-based re-authentication, verify control over the new address, notify via the old channel where appropriate, and manage transition periods. If the old email or phone number was a recovery channel, explicitly define when the old channel becomes invalid.

### Credential loss and recovery

Users may forget passwords, lose passkeys, or change phones. Recovery is effectively **granting permission to change account control mechanisms**. Therefore, looking up an account's email or phone number is only a routing step; re-issuing credentials must rely on additional evidence appropriate to the risk level.

A recovery link should carry a sufficiently strong random token bound to the account ID and purpose, short-lived, single-use, attempt-limited, and never leaked through logs or third parties. After changing credentials, consider revoking sessions/refresh tokens and sending notifications. For sensitive accounts, manual support procedures must also have clear checks and logging.

### Account closure, deletion, and reuse

When closing an account, the system must decide whether aliases are invalidated immediately or held for a period, handle legal/retention requirements, block sign-in, and revoke sessions. Do not let a new email receiving an OTP automatically **inherit** all data of an old account previously tied to that email. In particular, phone numbers and corporate emails can be reassigned to other people over time.

### Account merging

Merging two accounts can affect orders, roles, audit history, recovery, and access permissions. A procedure is required to prove control over **both accounts**, resolve conflicts, and preserve data provenance. Never merge via foreign-key update statements merely because emails or names match.

## 11. Security mistakes involving account identifiers

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating account ID or email as an auth secret | Knowing the ID grants access, leading to IDOR/BOLA | Always authenticate session/token and authorize per resource. |
| Using email as primary key | Email changes break relations; reassigned email causes account mix-up | Use stable internal ID; treat email as an alias with a lifecycle. |
| Identifying account via client parameter without checking proof | Account takeover, confused deputy | Verifier determines principal after verifying credential. |
| Normalizing names differently between registration and sign-in | Namespace collisions, wrong account sign-in | One canonicalization policy per type and UNIQUE in DB. |
| Checking username uniqueness only in application code | Two concurrent requests can create duplicates | UNIQUE constraints and transactions; handle collision errors. |
| Signing in to tenant A while looking up username in tenant B | Data leakage and cross-tenant bypass | Scope tenant from trusted context; tenant-scoped unique and FK, check permissions. |
| Merging SSO accounts by matching email | Identity confusion across IdPs or reassigned emails | Map by issuer + subject; link with two-sided verification. |
| Resetting account using an OTP from another transaction | Replay or impersonating another account | Bind OTP/token to account, purpose, challenge, and expiration. |
| API trusts `accountId` in request body instead of principal | Users alter `accountId` to affect other accounts | Derive actor from verified session/token; verify permission on target account. |
| Returning “this email does not exist” everywhere | Enables enumerating account list | Appropriate responses, rate limiting, monitoring, and anti-abuse controls. |
| Directly logging tokens, OTPs, sensitive identifiers | Credential leakage, PII exposure | Masking/redaction, log access controls, retention limits. |

### Example: IDOR from confusing actor and target

~~~http
PATCH /api/accounts/acc-9911/profile
Authorization: Bearer <access-token-for-acc-1742>
Content-Type: application/json

{"displayName":"Modified"}
~~~

If the server only checks that the token is valid and then uses **acc-9911** from the URL to update, account 1742 can modify someone else. The server must extract **actorAccountId** from the verified token/session, extract **targetAccountId** from the URL, and then decide whether the actor is permitted to update the target. For an “edit my profile” API, there may be no need to accept a client-chosen target account ID at all.

### Example: enumeration in forgot-password

Returning “This email was not found” for nonexistent accounts versus “Email sent” for real accounts creates an enumeration channel. You can display a generic message such as: “If the information matches an eligible account, instructions will be sent.” However, generic responses must still be combined with rate limiting, anti-automation, and monitoring to reduce timing or side-channel enumeration.

## 12. Invariants for code and database review

An identifier management system should explicitly define **invariants**—conditions that must always hold after every request, even during errors or concurrency:

1. Every account has a **stable internal account ID** and belongs to the right namespace/tenant.
2. Every active login identifier maps to at most one account within the product-defined namespace.
3. Every registered credential belongs to the right account; an authentication result is valid only when **evidence has been successfully verified by the verifier**.
4. Every OIDC mapping is looked up by issuer + subject within the defined scope; ID tokens come from trusted issuers and audiences.
5. No sensitive identifier change relies solely on the client knowing an account ID or username.
6. Verification codes, email-change tokens, and recovery tokens must have an appropriate **account + purpose + transaction + expiration** scope; prevent replay per protocol.
7. The session principal contains an account ID determined by the server; access permissions are checked **every time a resource is used**.
8. Locked/closed accounts, revoked credentials, and deactivated aliases cannot be used as active states.
9. Audit logs record actor, target, action, outcome, and timestamp, without directly logging passwords, OTPs, session IDs, or bearer tokens.
10. Database unique constraints and transactions resolve conflicts even under concurrent requests.

### Minimum test scenarios

- **Duplicate names:** within the same tenant, registering *Minh.Nguyen* then *minh.nguyen* must obey the same policy and not create two active aliases with the same canonical value.
- **Different tenants:** two tenants may have identical usernames if the namespace is designed that way; sign-in cannot use tenant A to look up tenant B's data.
- **Email change:** account ID and legacy data links remain unchanged; an unverified new email cannot be used as a verified email.
- **SSO:** two tokens with the same `sub` but different `iss` must not automatically map to the same account; tokens with wrong audience are rejected.
- **Race condition:** two concurrent requests claiming the same username cannot both succeed thanks to unique constraints.
- **Account enumeration:** sign-in/forgot-password flows have appropriate responses and abuse limits.
- **Profile edit:** account A's token cannot edit account B without permission, regardless of knowing B's account ID.
- **Recovery:** a valid code that is expired, already used, for a different account, or for a different purpose must be rejected.
- **Revocation:** inactive aliases and revoked credentials no longer allow sign-in.

## 13. Case study exercise

An online learning platform serves two organizations, **Alpha** and **Beta**. Both have an employee with username *lan*. Alpha's Lan signs in with a passkey; Beta's Lan signs in via a corporate IdP. Alpha's employee changes email from *lan@alpha.example* to *lan.new@alpha.example*; a few months later the old email is assigned to another employee.

**Design tasks:**

1. Choose primary keys and unique constraints for accounts, usernames, and SSO identities.
2. Describe how users select a tenant and how the server verifies that scope.
3. Explain why the new recipient of *lan@alpha.example* cannot sign in to inherit the old data simply by proving control of the email.
4. Design the operation for adding a new IdP to Lan's account without auto-merging accounts based on matching email.
5. Identify the authentication step and the authorization step when Lan accesses a course certificate.

**Suggested solution:** Use an internal UUID as the account ID, scope usernames by tenant, and store federated identities by `(tenant, issuer, subject)` if each tenant has separate accounts; do not grant permissions from email. Tenant is established via trusted route/host/sign-in configuration and verified server-side; the account is selected only after verifying the corresponding credential/IdP. On email change, keep the account ID and record change history; the new recipient of the old email must not automatically inherit credentials and data. Adding an IdP requires an active session on the existing account plus proof from the new IdP, duplicate link checks, and auditing. The API extracts the principal from the session, then checks the principal's permissions on the requested certificate.

### Self-assessment questions

1. Why can't an unpredictable UUID replace API authorization checks?
2. Is a username globally unique or per-tenant? What determines the answer?
3. Does a verified email mean the user keeps ownership of that email forever?
4. Why must two SSO identities with the same `sub` but different `iss` be distinguished?
5. Why shouldn't an OIDC subject be normalized using username rules?
6. Why is checking whether a username is available before an INSERT statement insufficient?
7. In password reset, what is the identifier used for, and where does the actual authentication evidence come from?

**Short answers:** (1) An ID is a reference, not proof; (2) namespace policy; (3) no, addresses can change hands; (4) `sub` is meaningful per issuer; (5) `subject` is an opaque identifier requiring exact matching; (6) race conditions exist, requiring unique constraints; (7) the identifier locates the account, while a sufficiently trusted recovery token/workflow authorizes changing credentials.

## 14. Summary

**An account identifier answers “which account are we talking about?”, not “who is authorized to use that account?”.** Good designs typically use a stable internal ID, store username/email/phone as aliases with a clear uniqueness scope and lifecycle, store federated identities by `issuer + subject`, and store credentials separately. Each authentication step moves from a **claimed identifier** through **verified evidence** to a **principal and session**; each downstream API then continues checking authorization.

When reviewing a design, always ask: **What type of identifier is this? Where is it unique? Who issues and verifies it? Can it change or change hands? What happens when two concurrent requests use the same identifier? What evidence allows mapping it to a principal, and who is authorized to rely on that conclusion?**
