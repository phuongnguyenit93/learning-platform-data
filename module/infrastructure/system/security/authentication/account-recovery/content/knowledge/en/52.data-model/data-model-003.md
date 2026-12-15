# Recovery Factor Entity: Account Recovery Factor Entity Model

An account may have a recovery email, a registered phone number, a set of backup codes, or a still-usable credential in a credential replacement workflow. If the system only stores a list of strings like `["email", "sms", "backup-code"]`, it does not know which factor has been verified, which is pending enrollment, and which has been revoked.

A **recovery factor entity** is a domain entity used to manage a recovery method associated with an account, including factor type, lifecycle state, data provenance, and timestamps required to enforce policy.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, this entity supports deciding which factors can participate in recovery when a user loses a password, MFA, passkey, or device. A record by itself does not prove that the requester controls that factor.

## 1. Defining the Exact Meaning of "Factor"

In this article, `RecoveryFactor` is the entity name in an application model. It does not mean every recovery factor is an independent authentication factor or carries the same assurance level.

For example, two email addresses may belong to the same inbox; SMS and email may both be accessed from the same phone. Having two records does not by itself prove having two independent pieces of evidence.

[NIST SP 800-63B-4 on Authentication Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/) distinguishes recovery methods such as pre-stored codes, issued codes, recovery contacts, and identity re-proofing. Entity names in an application should express the product's scope and must not be treated as a schema mandated by NIST.

It is also necessary to distinguish:

| Concept | Role |
| --- | --- |
| Recovery factor | Method registered or being registered for the account |
| Recovery challenge | A single request to prove control over a factor |
| Recovery evidence | Verification result within a specific context and validity window |
| Recovery transaction | Ongoing recovery attempt, with its steps and policies |
| Recovery token | Secret or reference used to perform a restricted action |
| Recovery session | Session with restricted privileges after one or more verification steps |

A recovery email may exist for many months. A code sent to that email is only valid for a specific challenge. Do not put both lifecycles into the same `expiresAt` column and share it.

## 2. Identity and Ownership Scope

A recovery factor must be explicitly bound to:

- Tenant or organizational scope, if the system is multi-tenant.
- Owning account.
- Stable factor identifier.
- Factor kind.
- Current state and data version.

Identity can be thought of as:

```text
tenantId + accountId + factorId
```

Even when `factorId` is an unguessable UUID, the API still needs to check permissions within the exact tenant and account. Identifiers do not replace authorization.

Operations such as activation, suspension, or revocation should not look up only by `factorId` taken from the request and update it. Access scope must be determined from a server-authenticated context or from the permissions of the recovery transaction.

Dangerous example:

```text
revokeFactor(request.factorId)
```

Clearer domain signature:

```text
revokeFactor(
    authorizedScope,
    accountId,
    factorId,
    expectedVersion,
    reason
)
```

This is a way of expressing responsibility, not proof that a function with these parameters has already performed all checks.

## 3. Core Attribute Groups

| Group | Illustrative Attributes | Purpose |
| --- | --- | --- |
| Identity | `tenantId`, `accountId`, `factorId` | Bind to exact owner |
| Classification | `kind` | Select appropriate processing mechanism |
| Lifecycle | `state`, `stateReason` | Determine current status |
| Enrollment | `createdAt`, `enrollmentExpiresAt` | Manage incomplete enrollment requests |
| Activation | `activatedAt`, `bindingEvidenceId` | Record completion of enrollment requirements |
| Revocation | `revokedAt` | Record end of use |
| Underlying data | `materialVersion` | Identify the generation of related credential or binding |
| Concurrency | `rowVersion` | Prevent updates overwriting from stale state |
| Presentation | `displayLabel` | UI label within allowed scope |

`bindingEvidenceId` should reference a server-managed enrollment result or dossier with clear account and purpose scope. Do not accept a "verified" string from the client and store it as evidence.

`activatedAt` does not guarantee the account owner controls the factor forever. A phone number can be reassigned to someone else; an email can be compromised. Active state is only one part of the usage decision at the current moment.

`displayLabel` such as "Personal Email" is not a delivery address and not a security identifier. Do not use labels to look up delivery destinations or determine whether two factors are independent.

## 4. Lifecycle Needs Clear State Transitions

A minimal model can use four states:

| State | Meaning |
| --- | --- |
| `PENDING` | Enrollment request created but requirements not yet completed |
| `ACTIVE` | Successfully enrolled and eligible for policy consideration |
| `SUSPENDED` | Temporarily paused to handle risk or await evaluation |
| `REVOKED` | Revoked; this record must not be reused |

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Valid enrollment completed
    PENDING --> REVOKED: Cancel or close enrollment
    ACTIVE --> SUSPENDED: Suspend per policy
    SUSPENDED --> ACTIVE: Evaluate and re-allow
    ACTIVE --> REVOKED: Revoke or replace
    SUSPENDED --> REVOKED: Revoke
    REVOKED --> [*]
```

State transitions are business decisions that must be checked, not an endpoint letting the client arbitrarily assign `state`.

### Pending Enrollments Are Not Usable Backup Methods

If a user enters a new email without proving control, the factor must remain in pending state. It must not appear as a method capable of receiving account recovery codes immediately.

At the same time, proving the ability to read the new email is not sufficient to grant permission to change factors on a protected account. The system also needs to establish that the person enrolling has permission to modify that account.

### Revocation Is a Terminal State

Do not turn a revoked factor back to active just because the user re-enters the same address. A new record can be created and the enrollment process repeated per policy.

This keeps the distinction between the old generation and the new generation, preventing an old challenge from being mistakenly attached to a newly re-enrolled factor.

### Enrollment Expiration Can Be Checked by Time

A `PENDING` factor may have passed `enrollmentExpiresAt` before a cleanup job updates its status. Activation must still be rejected based on server time.

Do not depend on cleanup schedules to ensure expired enrollment requests are not used.

## 5. Separate Shared Record from Type-Specific Data

Do not create a table with dozens of columns such as email, phone, public key, backup codes, and encryption keys, leaving most columns always null.

One design direction is:

```text
RecoveryFactor
  ├── ContactBinding
  ├── BackupCodeSet
  │     └── BackupCodeItem
  └── AuthenticatorReference
```

This is a conceptual relationship: each factor needs data matching its type, not that a single factor simultaneously owns all branches.

### 5.1. Email or Phone Binding

The type-specific data portion can contain:

- Reference to the verified address or phone number.
- Ciphertext of the contact destination if stored directly by the system.
- Encryption key version information.
- Binding verification timestamp.
- Enrollment evidence reference.

When duplicate-destination lookup is needed, a protected lookup index can be designed, such as an HMAC value using a separately managed key. Do not assume a public hash of an email or phone number prevents dictionary attacks.

Address normalization rules must be consistent with delivery and verification mechanisms. Do not arbitrarily lowercase all parts of an email or strip dots following one provider's rules and apply them to all providers.

Masked values such as `m***@example.com` serve presentation. They are not sufficient for sending mail and are not canonical source data.

### 5.2. Backup Code Set

A factor can represent a set of codes. Each code is a child record with its own consumption state:

```text
BackupCodeItem
  codeId
  tenantId
  accountId
  factorId
  verifier
  verifierMetadata
  createdAt
  consumedAt
```

Do not store all raw codes in the factor's JSON just to be able to display them again arbitrarily.

Verifier design must fit code generation, entropy, and storage requirements. Do not treat an arbitrary fast hash function as sufficient for every code, especially short guessable codes. Code attempts also require rate limiting and attempt limits.

Remaining code count can be computed from unconsumed records or maintained by a consistent mechanism. A cached counter must not be the sole proof that a specific code is still usable.

### 5.3. Authenticator Reference

If the product allows using a retained authenticator during a credential replacement flow, the factor can reference an existing credential registry.

Do not copy private keys into the entity. For public-key credentials, verification data must follow the authenticator's mechanism; the factor only references it and adds appropriate policy.

If the source registry indicates the credential has been revoked, an `ACTIVE` copy in recovery factor must not make that credential valid again.

Not every case of using an active credential is account recovery under the same definition. Flows must be properly classified rather than merging authenticated password changes and total factor loss into a weaker policy.

## 6. Relational Data Table Example

The DDL below illustrates the shared table in PostgreSQL syntax. It is not a complete migration. Assume the `account` table has candidate key `(tenant_id, account_id)`.

```sql
CREATE TABLE recovery_factor (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    factor_id UUID NOT NULL,

    kind VARCHAR(32) NOT NULL,
    state VARCHAR(16) NOT NULL,
    state_reason VARCHAR(64),

    display_label VARCHAR(120) NOT NULL DEFAULT '',

    created_at TIMESTAMPTZ NOT NULL,
    enrollment_expires_at TIMESTAMPTZ,
    activated_at TIMESTAMPTZ,
    binding_evidence_id UUID,
    revoked_at TIMESTAMPTZ,

    material_version INTEGER NOT NULL DEFAULT 1,
    row_version BIGINT NOT NULL DEFAULT 0,

    PRIMARY KEY (tenant_id, factor_id),

    UNIQUE (tenant_id, account_id, factor_id),

    FOREIGN KEY (tenant_id, account_id)
        REFERENCES account (tenant_id, account_id),

    CHECK (kind IN (
        'RECOVERY_EMAIL',
        'RECOVERY_PHONE',
        'BACKUP_CODE_SET',
        'AUTHENTICATOR_REF'
    )),

    CHECK (state IN (
        'PENDING',
        'ACTIVE',
        'SUSPENDED',
        'REVOKED'
    )),

    CHECK (material_version > 0),
    CHECK (row_version >= 0),

    CHECK (
        state <> 'PENDING'
        OR (
            activated_at IS NULL
            AND enrollment_expires_at IS NOT NULL
        )
    ),

    CHECK (
        state NOT IN ('ACTIVE', 'SUSPENDED')
        OR (
            activated_at IS NOT NULL
            AND binding_evidence_id IS NOT NULL
        )
    ),

    CHECK (
        (state = 'REVOKED' AND revoked_at IS NOT NULL)
        OR
        (state <> 'REVOKED' AND revoked_at IS NULL)
    ),

    CHECK (
        enrollment_expires_at IS NULL
        OR enrollment_expires_at > created_at
    ),

    CHECK (
        activated_at IS NULL
        OR activated_at >= created_at
    ),

    CHECK (
        revoked_at IS NULL
        OR revoked_at >= created_at
    )
);

CREATE INDEX recovery_factor_account_state_idx
    ON recovery_factor (
        tenant_id,
        account_id,
        state,
        kind
    );
```

Constraints help rule out structurally contradictory data, but do not yet prove that activation is permitted. For example, a non-null `binding_evidence_id` does not prove the evidence is still valid, belongs to the right account, or matches the right purpose.

[PostgreSQL Documentation on Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) distinguishes the roles of `CHECK`, `UNIQUE`, and foreign keys. `CHECK` is not a mechanism for guaranteeing cross-table conditions or conditions that change merely because time passes.

Therefore:

- Account relationships use scoped foreign keys.
- Enrollment evidence needs corresponding relationships and scope checks in the complete design.
- Type-specific data must ensure compatibility with `kind`.
- Time limits are checked at the time of use.
- State transitions and authorization are enforced in the domain service.

Do not use `CHECK (enrollment_expires_at > now())` to treat a row as automatically expiring over time. The database does not re-evaluate that condition every second.

## 7. Data Versioning and Concurrency Handling

### 7.1. Distinguishing Row Version and Material Version

`rowVersion` changes when updating the record to detect operations acting on stale data.

`materialVersion` expresses the generation of the binding or related authentication material. It helps identify which generation a challenge was issued for.

For example, changing the label "Personal Email" does not give the user control of a different email. Conversely, replacing the recovery destination is a security change requiring re-enrollment or creating a new factor, not editing a label.

Re-encrypting the same address with a new storage key also does not necessarily create a new credential. Encryption key versions and domain material versions must be kept distinct.

### 7.2. Conditional Revocation

An illustrative update operation:

```sql
UPDATE recovery_factor
SET state = 'REVOKED',
    state_reason = :reason,
    revoked_at = :server_now,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
  AND factor_id = :factor_id
  AND row_version = :expected_version
  AND state IN ('PENDING', 'ACTIVE', 'SUSPENDED')
RETURNING factor_id, row_version;
```

Authorization must be completed beforehand and within the appropriate transaction scope. The SQL statement does not by itself determine whether the caller has permission to revoke.

If no rows are updated, distinguish within the permitted context: stale data, factor already revoked, or resource not in scope. Do not retry by dropping the version condition.

Idempotency may allow returning the result of an already completed revocation, but must not let outsiders use that response to probe factor states of other accounts.

### 7.3. Backup Code Consumption and Concurrent Revocation

If two requests attempt to use the same backup code, only one request may consume it successfully.

Besides conditional updates on the code record, the system must also handle races with revocation of the parent factor. One approach is for related operations to lock the factor record within the transaction, check state, and then consume the code or revoke in a consistent order.

Checking once and updating later in a separate transaction is insufficient. Lock scope and lock ordering must be designed together with recovery completion operations to avoid using evidence invalidated by policy.

## 8. Relationship with Challenges and Recovery Evidence

A recovery challenge should reference the exact factor scope, for example:

```text
RecoveryChallenge
  tenantId
  accountId
  challengeId
  factorId
  factorMaterialVersion
  recoveryTransactionId
  purpose
  issuedAt
  expiresAt
  consumedAt
```

A composite foreign key on `tenantId + accountId + factorId` can prevent a challenge from pointing to a factor belonging to another account. It does not by itself ensure the factor is `ACTIVE`.

At the time of confirming or using verification results, the system must apply policy regarding:

- Current state of the factor.
- Material generation to which the challenge was bound.
- Account and transaction state.
- Expiration, purpose, and single-use status.
- Related revocation events or security changes.

Do not take an old "verified" receipt and grant permanent recovery permission. Evidence requires clear scope and expiration.

If after consuming a challenge the system creates a limited recovery session, it must define how that session still depends on the original factor. When a factor is revoked, policy must decide whether related sessions and transactions are invalidated; that decision should not be left open in the model.

Account security version mechanisms or revocation timestamps can be used to detect stale evidence. Stored policy and state snapshots serve historical explanation, not as a replacement for checking current validity.

## 9. Enrolling and Replacing Factors Are High-Risk Actions

An API adding a new recovery email can become an account takeover path if only a stolen session is needed.

[OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) recommends protecting authentication factor changes with appropriate re-authentication, risk checks, and out-of-band notifications; not relying solely on an active session.

In the entity model, this leads to a workflow such as:

1. Determine that the caller has permission to initiate the change.
2. Create a new factor in `PENDING` state.
3. Verify control over the new factor.
4. Apply additional conditions, waiting periods, or approvals if policy requires.
5. Activate the new record and handle the old factor in a consistent decision.
6. Record events and send notifications to appropriate channels.

This is an illustrative workflow; not every system allows immediate activation after proving ability to read the new email.

A claim of "I lost all my MFA" also must not automatically grant permission to create an active factor. It must go through a recovery workflow designed for the corresponding risk level.

If replacing a factor requires a transaction involving multiple changes, ensure no intermediate state appears that weakens policy, such as the new factor already becoming active while approval conditions remain incomplete.

## 10. Auditing, Access Control, and Retention

Relevant events can include:

```text
FACTOR_ENROLLMENT_STARTED
FACTOR_ACTIVATED
FACTOR_SUSPENDED
FACTOR_REACTIVATED
FACTOR_REVOKED
FACTOR_MATERIAL_REPLACED
```

Each event should be bound to the factor identifier, account scope, server timestamp, acting principal, reason, and related transaction when needed.

Do not log raw backup codes, tokens, private keys, or full contact data just to have "complete evidence." Logs also have their own access permissions and retention periods.

Change events and notifications to be emitted can be recorded in the same transaction using a mechanism like an outbox. Afterward, the system dispatches notifications via an appropriate message handler, avoiding situations where data changed without any trace of the notification to send.

When purging sensitive data of a revoked factor, retention policies, investigation requirements, and privacy must be coordinated. Keeping a minimal record to avoid accidentally reusing old identifiers does not mean keeping secrets or contact addresses indefinitely.

Public pre-verification APIs should not return the account's full factor list. Authenticated management UIs and pre-login recovery flows have different levels of information allowed to be displayed.

## 11. Progression Example

An account has an active recovery email and a backup code set. The user reports losing access to the email.

The system suspends the email factor via an appropriate workflow. Challenges sent to that email must not continue as if the factor were still active if policy requires suspending related evidence.

The user uses a valid backup code in an authorized transaction. The code is consumed once, while the backup code set factor does not necessarily get revoked merely because one code was used.

After completing recovery requirements, the user enrolls a new email. The new record starts in `PENDING` and is activated only when conditions are met. The old email factor is revoked and cannot be reused by modifying state from the client.

History now distinguishes the old method, the evidence used, and the new method. That very distinction makes the recovery factor entity a controllable part of the recovery mechanism, rather than a contact list easily misused.
