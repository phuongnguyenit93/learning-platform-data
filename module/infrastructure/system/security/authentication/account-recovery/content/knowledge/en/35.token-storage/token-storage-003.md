# Token record separation

## 1. Why separate token records?

An application often starts with a `users` table containing `password_hash`, `reset_token`, and `reset_expires_at` columns. As MFA recovery, new email verification, and link resends are added, developers keep reusing the `reset_token` column. As a result, a single storage slot has to represent multiple purposes, multiple requests, and multiple different states.

This design easily leads to concrete problems:

- A resend overwrites a token from another flow without an explicit revocation decision.
- A user-profile API accidentally returns the token or verifier through entity serialization.
- An email-verification token gets used as a password-reset token because no separate purpose is stored.
- It becomes impossible to distinguish whether a token was used, expired, or revoked.
- Support staff who need to view recovery status gain read access to data that could be used for account takeover.

**Token record separation** is dedicating distinct records and access contracts to tokens, separating them from data with different responsibilities, sensitivity levels, or lifecycles. Each token issuance has its own identity and state, explicitly linked to the corresponding account and recovery flow.

Separating records does not mean you must build an extra microservice or a separate database. Nor does it mean merely moving plaintext tokens to another table protects them. The goal is to manage context properly, reduce where secrets can be accessed, and maintain safe state transitions.

This lesson uses an illustrative internal model for account recovery. Table names, fields, and policies are example choices.

## 2. Data types that need to be distinguished

| Data type | Primary responsibility | Why separate it from the recovery token record? |
| --- | --- | --- |
| Account profile | Account identity and permitted profile data | Read by many features; should not drag recovery secrets along |
| Credentials | Hashed password, passkey registrations, authenticator configuration | Different lifecycle and protection requirements than single-use tokens |
| Recovery flow | Purpose, policy, progress, and evidence of a recovery attempt | A flow may have multiple challenges; it is not a single token itself |
| Recovery token | Verifier, bindings, expiry, and usage state | Needs per-issuance verification and consumption |
| Delivery data | Content to deliver via email, SMS, or app | May temporarily need the raw secret for user delivery |
| Audit event | Who acted, what decision, when, and related subjects | Needs a trail without holding usable tokens |
| Session or refresh token | Maintaining post-authentication access | Must not share state or scope with recovery tokens |

An account may simultaneously have two policy-valid recovery requests, an active login session, and a new-channel verification request. With only a single `token` column, expressing these relationships accurately is very difficult.

OWASP requires password reset tokens to be securely stored, bound to the user, time-limited, and single-use. Record separation is one way to organize data to support those requirements, not an OWASP mandate that every product have the same number of tables. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

## 3. At which layers to separate?

There are multiple levels of separation, each addressing part of the problem.

| Separation level | Example | What it achieves | What it does not yet guarantee |
| --- | --- | --- | --- |
| Domain record | Each token has its own `token_id` and state | Clear semantics for tracing, consumption, expiry, and resend | That read access to secrets is restricted |
| Table or schema | `recovery_token` separated from `account_profile` | Cleaner data organization and finer-grained permissions | That roles sharing database-wide privileges are blocked |
| Repository and DTO | Only the verification flow reads the verifier; support APIs receive DTOs without verifiers | Prevents leaks via queries and unintended serialization | That authorization bugs at other layers are eliminated |
| Access identity | Support role reads only a status view; delivery service has its own privileges | Restricts permissions to actual tasks | That full-system administrators cannot read it |
| Key and data store | HMAC or decryption keys live outside token data | Reduces impact when only one data store leaks | That a runtime holding both data and key usage rights is completely safe |
| Separate system or database | Token service has its own API and data store | Can increase isolation per threat model | That cross-system transactions remain as simple as a single SQL transaction |

The example chooses separate records and access contracts within a transactional database. This allows consuming the token and updating credentials in the same transaction when needed. Only split into a separate system when the isolation and operational ownership benefits outweigh the costs of coordination, reconciliation, and error handling.

If the application's role can still read and modify every table, renaming tables only creates an organizational boundary. To establish a privilege boundary, you must configure access controls and protect bypass paths such as admin queries, exports, backups, logs, and support tools.

## 4. A dedicated record model for tokens

The conceptual model can look like this:

```mermaid
erDiagram
    ACCOUNT ||--o{ RECOVERY_FLOW : has
    RECOVERY_FLOW ||--o{ RECOVERY_TOKEN : issues
    ACCOUNT ||--o{ AUTHENTICATOR : registers
    RECOVERY_TOKEN ||--o{ DELIVERY_JOB : delivered_by
    RECOVERY_FLOW ||--o{ AUDIT_EVENT : records

    RECOVERY_TOKEN {
        string tenant_id
        string token_id
        string subject_id
        string flow_id
        string purpose
        bytes verifier
        string verifier_key_id
        string state
        datetime expires_at
    }
```

The diagram shows domain relationships, not a complete schema. In a multi-tenant system, referential constraints must ensure the account, flow, and token belong to the exact same tenant.

A more detailed token record might contain:

```text
RecoveryTokenRecord
    tenant_id
    token_id
    subject_id
    flow_id
    purpose
    token_kind
    verifier_algorithm
    verifier_key_id
    verifier
    channel_binding_id
    channel_binding_version
    generation
    security_epoch
    issued_at
    expires_at
    state
    failed_attempts
    consumed_at
    revoked_at
```

Fields are grouped by responsibility:

- **Identity and relationships:** `tenant_id`, `token_id`, `subject_id`, `flow_id`.
- **Usage context:** `purpose`, `token_kind`, channel binding, generation, and security epoch.
- **Secret verification:** verifier algorithm, key identifier if needed, and verifier value.
- **Lifecycle:** issuance time, expiry, state, attempt count, and termination timestamps.

`token_id` is a record ID or selector for lookup. It does not replace the token secret and is not sufficient for account recovery. If the public token has the format `selector.secret`, the server uses the selector to find the record and then checks the secret via the verifier. Encoding and format parsing rules must be specified; do not use a format that allows ambiguous segments to be interpreted differently across components.

Referential constraints must prevent a token for account A from pointing to a flow for account B. This can be enforced using appropriate composite foreign keys or authoritative checks inside the transaction. Do not merely check that both IDs exist somewhere.

Do not turn a JSON `metadata` column into a dumping ground for new passwords, raw OTPs, identity documents, or recovery URLs. Separating tables only to cram everything into a single uncontracted column defeats the purpose of separating responsibilities.

## 5. Distinguishing secret, verifier, and record ID

| Value | What is it for? | Must it be kept in plaintext long-term? |
| --- | --- | --- |
| Token secret | Presented by the user to prove token ownership | Usually unnecessary after delivery, aside from controlled pending delivery needs |
| Verifier | Checked by the server against the presented token | Needed while the token can be verified |
| Record ID | Internal lookup and linking | May be needed longer for status or audit, yet remains protected data |
| HMAC or decryption key | Create, verify, or decrypt data per design | Managed separately by usage permissions and key lifecycle |

### High-entropy random tokens

For tokens generated randomly from a secure source with sufficient entropy, a cryptographic hash value can be stored instead of the raw token. When receiving a token, the server recomputes and compares according to the chosen format.

This mechanism differs from storing human-chosen passwords. Do not extrapolate from using a fast hash on long random secrets to using the same mechanism for highly guessable passwords. Password storage still has its own algorithms and policies.

### OTPs or small-space codes

A short OTP can be exhausted if an attacker obtains an unkeyed hash verifier. In the example, this type uses HMAC with a separately managed key, binding context such as tenant, token ID, flow, purpose, and generation into the verification input via unambiguous encoding.

The key is not stored in the token record or in the same data export. `verifier_key_id` specifies which key to use; it does not contain the key itself. Key rotation must account for unexpired tokens; if an old key is revoked due to an incident, the system must handle tokens relying on it rather than keeping an untrusted verification path open.

HMAC does not increase the code's number of possibilities and does not replace online attempt limits. If the runtime is compromised and can request key usage for arbitrary verification, the benefit of separating the key store is also bounded by that runtime's permissions and controls.

### Encryption is not equivalent to storing only a verifier

If the raw token is stored in reversibly encrypted form, any component with decryption rights can still retrieve the token for use. That may be necessary for a pending delivery job, but is usually unnecessary for token verification.

OWASP recommends separating keys from encrypted data where possible. However, effectiveness depends on whether an attacker can obtain both sides; changing storage locations without changing access controls does not create real isolation. [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#separation-of-keys-and-data)

Disk or database encryption also does not replace storing verifiers: an authorized SQL query typically still reads data in the form the application uses. You must clarify whether you are protecting against lost disk copies, dump leaks, or access via an application account.

## 6. Separating delivery data from token verification state

The system needs to deliver links or OTPs to users, while the verification store is designed to keep only verifiers. These are two distinct needs that must be addressed explicitly.

One option in the example is:

```text
Token store:
    token_id, verifier, context, expiry, state

Controlled delivery job:
    delivery_job_id, token_id, destination reference,
    encrypted payload, delivery deadline, delivery state

Audit event:
    event_id, flow_id, token_id, decision type, timestamp
```

The delivery job can temporarily hold the ciphertext of the secret or full link. The decryption key and payload read access are restricted to the appropriate delivery component; do not share the same privileges with the support site or analytics systems. This payload remains sensitive data, even while sitting in an outbox, retry queue, or backup copy.

If using an outbox for durable dispatch, do not mix delivery payloads containing secrets into the same audit contract or event bus readable by many consumers. A “token issued” event only needs references and minimal metadata, without containing the token for other services to try.

Before sending a delayed job, the dispatcher needs to know whether the job is still permitted to send given the current token state and generation. Retrying delivery of the same message should not silently generate a new token or overwrite an existing record's verifier.

Even with a pre-send check, a race can still occur where an old notification arrives after the token was revoked. Safety must rely on checks at token redemption time; pre-send checks mainly reduce unhelpful notifications.

After successful delivery or delivery timeout, the sensitive ciphertext should be cleaned up per policy. Delivery status, provider error codes, and reference IDs can be retained for reconciliation without keeping the entire recovery payload.

The design must acknowledge that email or SMS providers can process the delivered content. Keeping only verifiers in the application store does not make the token vanish from all systems participating in distribution.

## 7. Separating access permissions by task

Not every component that knows a token exists needs to read its verifier or secret.

| Component | Necessary data in the example | Privileges that should not be granted merely for convenience |
| --- | --- | --- |
| Profile API | Publicly permitted profile info | Reading token records or delivery data |
| Token verification flow | Token record and relevant security state | Exporting all tokens for support features |
| Delivery component | Delivery payload and minimal delivery metadata | Modifying verifiers, changing account owner, or marking tokens consumed |
| Support UI | Purpose, state, timestamps, filtered error codes | Viewing OTPs, raw tokens, verifiers, or keys |
| Audit and analytics | Filtered events, necessary references | Querying the entire secret store or decrypting delivery jobs |
| Migration and maintenance | Special privileges for managed operations | Using those privileges as the permanent identity of public APIs |

OWASP emphasizes least privilege for secret access and fine-grained permission configuration. In the example, separate tables only work when execution identities are granted only the exact permissions they need. [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#23-access-control)

In a relational database, appropriate table, column, view, or stored API permissions can be used. PostgreSQL, for example, distinguishes privileges like `SELECT`, `INSERT`, and `UPDATE` and allows granting some privileges at the column level. Choosing separate tables does not replace configuring those privileges. [PostgreSQL: Privileges](https://www.postgresql.org/docs/current/ddl-priv.html)

A view that merely omits the verifier column does not filter rows by tenant on its own. Which accounts may be viewed must still be enforced by proper data access controls or a controlled API. Do not treat a client-declared `tenant_id` parameter as proof of permission to view that tenant.

### Separating storage entities and external DTOs

An example support DTO contains only:

```json
{
  "token_record_id": "record_demo_1",
  "purpose": "PASSWORD_RESET",
  "state": "CONSUMED",
  "issued_at": "2026-11-23T05:00:00Z",
  "expires_at": "2026-11-23T05:15:00Z"
}
```

This is illustrative mock data. This DTO contains no secrets, verifiers, keys, or full destinations. It still requires object-level and tenant authorization checks before being returned.

UI-serving repositories should select only needed columns. Marking an attribute as non-serializable helps reduce risk on one JSON response path, but does not protect entity logging, debug dumps, exports, or direct queries. Avoid letting an account entity eagerly load relationships to all token records and pass them through layers that have no need for them.

## 8. Separating records while preserving atomicity during token use

Separating data must not turn a single-use token into a token usable twice due to fragmented updates.

Completing a password reset may need to coordinate:

1. Verify and consume the token.
2. Store the new password using the designed password-protection mechanism.
3. Finish the flow or record the completed step.
4. Revoke related privileges per policy.
5. Write a durable event for audit and change propagation.

If this data lives in the same database, the required changes can be placed in the same transaction. Placing tokens in a separate table does not prevent using a shared transaction.

The SQL pseudocode below illustrates only the consumption step after verifying the secret and acquiring locks or checking the required state version:

```sql
UPDATE recovery_token
SET state = 'CONSUMED',
    consumed_at = :database_now
WHERE tenant_id = :tenant_id
  AND token_id = :verified_token_record_id
  AND subject_id = :subject_id
  AND flow_id = :flow_id
  AND purpose = :expected_purpose
  AND state = 'ACTIVE'
  AND generation = :current_generation
  AND security_epoch = :locked_security_epoch
  AND expires_at > :database_now;

-- Proceed only when affected_rows = 1.
-- Update credentials, flow, and required events in the same transaction.
```

`verified_token_record_id` must not be taken directly from the client and treated as verified. The presented secret must match that exact record's verifier; channel binding, flow state, expiry, and attempt budget must also be valid per policy.

If two requests race, only one request transitions the token from `ACTIVE` to `CONSUMED`. The other request must not proceed with the password change merely because it previously read the token as active.

If the password-change transaction fails and rolls back completely, token and flow state revert consistently per design. For wrong-secret branches, attempt counters must be recorded in a way that is not rolled back along with the business error; do not place every update in one branch and roll back the attempt limit too.

### When data spans multiple systems

If the token store and credential provider live in two independent systems, a single SQL transaction does not cover both. A durable workflow is needed with reservation or state-transition steps, idempotency keys for external operations, retry handling, and reconciliation of uncertain outcomes.

You cannot simply mark the token consumed and forget the password change on a network failure. Nor should you call the password change first and let retries reuse the token arbitrarily. A separate token record helps hold coordination state, but does not create cross-system atomicity by itself.

## 9. Distinguishing token types and credentials

Having security-related names does not mean everything belongs in a single `tokens` table with a few optional columns.

| Type | Lifecycle characteristics | Separation direction in illustrative design |
| --- | --- | --- |
| Password reset link | Random secret, short lifetime, single-use | Recovery token record bound to exact purpose and flow |
| Recovery OTP | Small code space, attempt-limited | Challenge type with its own verifier and rules |
| Offline recovery codes | A set of codes, each with its own usage state | Issuance batch and per-code verifier records; do not lump the whole set into one flag |
| Recovery grant | Restricted authority to continue a flow | Record or token with its own scope, lifetime, and revocation conditions |
| Refresh token | Tied to session, client, family, and rotation rules | Session or authorization token store with its own contract |
| Passkey | Credential registration and public key, with authenticator metadata | Authenticator store; do not treat public keys as bearer recovery tokens |
| TOTP seed | Secret used to verify many codes over time | Appropriately protected authenticator secret store; do not merely hash like a one-time random token |

Some shared infrastructure structures can be used if they faithfully represent all differences. When sharing a table, clear token types, data constraints, access permissions, and per-type processing logic are needed. Never allow any unexpired token to be accepted at any endpoint.

This distinction matters when a user loses MFA or a passkey: completing one recovery challenge does not automatically authorize deleting all authenticators or creating a full session. Policy decides that authority, while storage records must preserve the relationship between evidence, purpose, and permitted actions.

## 10. Resends, expiration, and data cleanup

Each token issuance should have a record representing that issuance's identity. If policy requires a resend to invalidate the prior token, record the revocation or new generation explicitly; do not silently overwrite the verifier in an existing record and leave audit pointing to the same indistinguishable “token.”

Another design may resend the same token when the initial delivery job has not finished. In that case, document where the secret is retrieved from, payload retention lifetime, and retry limits. You cannot simultaneously claim the system deleted every copy of the secret after the first send while expecting to read the secret back from the verifier to resend.

Distinguish two points in time:

```text
Token acceptance expiry: determined by expires_at and verification policy
Physical record deletion: determined by data cleanup policy
```

A slow cleanup job must never allow an expired token to remain valid. Conversely, do not delete revocation markers too early if a verification point could still accept a presented token once the denial record is gone. In a token store requiring an active record for acceptance, a missing record must be treated as invalid, not valid by default.

Minimal terminal metadata can be kept for audit and reconciliation after removing verifiers or delivery payloads per policy. Remember caches, dead-letter queues, query logs, read replicas, and backups; deleting from the primary table does not mean every copy is gone.

For deleted accounts or revoked channels, referential constraints and lifecycle policies must prevent orphaned token records from becoming recovery authority no longer attached to a valid subject.

## 11. Backups, incidents, and limits of record separation

Separating token stores helps clarify where sensitive data lives, yet you must consider what happens when a component is compromised.

| Compromised part | Possible impact | What mitigates impact in the model |
| --- | --- | --- |
| Filtered support DTO | Leaks recovery status or history | Contains no verifier, secret, or full destination; still needs authorization |
| Dump of strong random token verifiers | Leaks metadata and enables offline guessing | Holds no raw tokens; secrets have sufficient entropy |
| Dump of unkeyed hashed OTPs | Small code space can be exhausted | Separated keyed verifier mechanism and lifecycle limits |
| Delivery payload with decryption rights | Can retrieve valid tokens or codes | Narrow decryption rights, short lifetime, incident revocation |
| Compromised verification runtime | Can read presented secrets or use service privileges | Minimize privileges and scope, detect, isolate, revoke; table separation alone does not solve this |
| Compromised security data write access | Can alter state, links, or credentials to bypass controls | Protect write access and admin paths; do not protect read access alone |

Never claim verifiers render a compromised database completely harmless. An attacker with permission to modify credentials or policy decisions has many paths besides guessing tokens.

### Restoring from a snapshot

An old snapshot may contain `ACTIVE` tokens that the live system subsequently consumed or revoked. If you restore the snapshot and immediately open traffic, those tokens risk coming back to life if still valid by the current clock.

The recovery procedure must handle security state before accepting requests. A simple option for recovery tokens is to invalidate active tokens restored from a snapshot, block corresponding stale delivery jobs, and require issuing new challenges. If the system chooses to retain a subset of tokens, it must have a sufficiently trustworthy source of truth to reconcile uses and revocations that occurred after the snapshot.

You must also examine sessions, refresh tokens, and intermediate grants already issued from flows. Cleaning only the recovery token table does not automatically revoke grants or sessions existing in other stores.

## 12. End-to-end example of a password reset

Account A currently has an old password and a valid recovery email. The user creates flow F1; the system issues token T1.

1. `account_profile` continues to hold only account data needed for normal features. T1's secret is not added to the profile entity.
2. `recovery_flow` stores F1 with the password-reset purpose and applicable policy.
3. `recovery_token` stores T1's record, verifier, relation to F1, email binding, expiry, and `ACTIVE` state.
4. The delivery job temporarily holds a protected payload to deliver the link. Audit receives only an event with reference IDs, not the intact link.
5. The user presents T1. The verification service fetches the exact record, checks the secret, and validates the full context.
6. A valid transaction consumes T1, saves the new password, completes F1's step, and records revocation decisions or events required by policy.
7. The support UI sees only permitted purpose, state, and timestamps. It has no token to log in or recover on the user's behalf.
8. Sensitive data is purged according to lifecycle rules, while a minimal trail is kept per reconciliation and access-control policies.

The value of token record separation lies in each kind of data having a clear responsibility: profiles do not carry recovery secrets, verification stores do not retain secrets just for convenient resends, audits do not become token copies, and required changes remain consistent when a token is used once.
