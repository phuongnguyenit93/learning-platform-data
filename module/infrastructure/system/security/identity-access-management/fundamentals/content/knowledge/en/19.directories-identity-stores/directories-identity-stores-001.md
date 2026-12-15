# Identity Store

## 1. What is an identity store used for?

A learning platform has learners, instructors, support staff, and automated services. The system needs to know which identifier key each principal has, what state it is in, which organization it belongs to, and which login methods it is linked to.

An **identity store** is a data repository that stores and manages records representing digital identities along with related information. It can be an application database, a directory, an integrated store within an IAM service, or multiple stores organized under a unified logical model.

An example record:

```json
{
  "subjectId": "usr-1042",
  "principalType": "HUMAN",
  "displayName": "Linh",
  "status": "ACTIVE",
  "version": 7
}
```

The record indicates which subject the application manages and its stored status. It does not prove that the sender of the current request is Linh, nor does it by itself indicate which resources Linh is allowed to read.

In IAM, an identity store supports many workflows:

- Creating and updating identity profiles.
- Linking external identities to internal accounts.
- Storing memberships and data for authorization.
- Tracking active, suspended, or terminated status.
- Referencing authenticators bound to an account.
- Providing data for authentication, authorization, and scoped auditing.

Not all of the functions above reside in the same database. What needs to be clear is who manages each type of data and what it means for access.

## 2. Separating the data store from security decisions

Components may be packaged in the same product while still having different responsibilities:

| Component | Role | What cannot be inferred automatically |
| --- | --- | --- |
| Identity store | Stores identity records and relationships | Having a record does not mean authenticated |
| Authentication service | Verifies evidence of a person or workload | Successful authentication does not grant all permissions |
| Identity provider | Provides authentication results and claims per protocol | Not all claims are authoritative for every purpose |
| Authorization engine | Evaluates actions on resources according to policy | A role stored in a profile does not bypass other conditions |
| Session store | Manages session state when the architecture requires it | Locking an account does not automatically delete every session |
| Secret store or vault | Protects and manages secrets | It is not an identity profile or user directory |
| Audit system | Records important changes and decisions | Logs do not replace the currently effective state |

Example login flow:

```text
Receive request
    -> verify authentication evidence
    -> identify internal subject
    -> check account status and conditions
    -> establish session per policy
```

Afterward, each business operation still must be authorized by design. The fact that an API finds `subjectId` in the database is not a login mechanism.

An application using SSO may still need a local identity store to manage memberships, business data references, and its own permissions. It does not necessarily have to store user passwords.

## 3. Types of data that commonly appear

### 3.1. Subject and principal type

A subject is the entity recognized by the system when making decisions. It can be a user, a service account, or a workload.

```text
subjectId
principalType
status
createdAt
updatedAt
version
```

The principal type helps apply an appropriate lifecycle and authentication method. A workload should not have to pretend to be an employee with a date of birth or share an operator's account.

Information about the person responsible for a workload is a separate administrative relationship. When the responsible person leaves, responsibility must be transferred or the workload decommissioned according to procedure, rather than assuming the workload itself is that person's identity.

### 3.2. Profile and attributes

A profile may contain display name, contact address, language, or department. The data source may be the user, a directory, or an HR system.

Not every attribute is self-editable. Fields used to grant privileges need an authoritative source and corresponding update controls.

A design should distinguish:

```text
Stored value
Asserting source
Verification evidence or status
Effective time
Usage constraints
```

Keeping source information helps prevent a synchronization run from overwriting trusted data with self-declared values.

### 3.3. Tenant membership

One person can belong to multiple organizations within the same product:

```text
usr-1042
    tenant-a: instructor
    tenant-b: learner
```

Suspending membership in tenant A does not necessarily lock the entire subject in tenant B. Conversely, globally disabling the subject may need to block all memberships depending on product policy.

Therefore, subject status and membership status should be explicitly modeled rather than using a single `enabled` flag to represent every scope.

### 3.4. External identity links

The application needs to know which internal subject a principal authenticated at an external IdP maps to.

```text
issuer + externalSubject -> internalSubjectId
```

In OIDC, the `iss` and `sub` pair are used together as a stable identifier at the issuer; email does not have equivalent guarantees of uniqueness and stability. See [OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Link relationships must be created through an appropriate process. Finding the same email is not by itself sufficient to merge two accounts or transfer permissions between them.

### 3.5. Authenticators and credentials

The identity store may store reference information pointing to an authenticator:

```text
credentialId
subjectId
authenticatorType
status
createdAt
revokedAt
credentialReference
```

Actual verification data depends on the authenticator type. There should not be a plaintext password column shared across all accounts.

If verifiers store passwords, they need to be protected by an appropriate salted password hashing mechanism to resist offline guessing; reversible encryption is no substitute for that. See [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

For public-key authentication, the server may store public key data and necessary metadata; the authenticator's private key must not be assumed to be a profile field that the server must collect.

Some system secrets must be retrieved to call other services. They have different protection requirements from password verifiers and typically need a dedicated secret management mechanism. Do not put all of them into a profile-reading API.

### 3.6. Groups, roles, and entitlements

Groups, roles, or grants can be stored alongside identity profiles, but they must be distinguished from self-declared attributes.

For example, `department=FINANCE` is an attribute; `report.approve` is a permission; a grant binding a permission to a subject has its own basis for issuance and lifecycle.

Modeling them separately helps trace whether a permission came from a role, an attribute rule, or manual approval. When personnel change duties, the system can accurately review permissions arising from the changed basis.

## 4. How do identity stores and directories relate?

A directory is one way to organize and serve identity information. LDAP describes a directory model with entries, attributes, and schema; it is one form of store that an application can use. See [RFC 4512](https://www.rfc-editor.org/rfc/rfc4512.html).

Identity store is a broader concept: a users table in a database can also serve this role if it is designed and managed as identity data.

| Organizational approach | Points to consider |
| --- | --- |
| Application database | Easy to tie to business data and transactions; requires managing schema and APIs yourself |
| Directory | Fits directory-model lookup and group ecosystems; requires understanding schema and administrative permissions |
| Store inside IAM/IdP service | Can integrate lifecycle and authentication methods; requires understanding scalability and data export capabilities |
| Multiple combined stores | Meets the needs of each domain; requires clear mapping and synchronization |

It is not necessary to choose a single place to hold all data. An architecture might use:

```text
HR: authoritative personnel data
Directory: groups and work information
IdP: authentication and identity linking
Application: internal subject, memberships, and business permissions
Vault: system secrets
```

What matters is specifying which store is authoritative for which data. If every place can modify the same field without precedence rules, the system easily ends up with conflicting versions.

## 5. Designing identifier keys and scope

### 5.1. Stable keys independent of display information

Display name or email should not be used as a long-term reference key for submissions, approvals, or audits.

When Linh's email changes, those records must still remain attached to the right subject. When an address is reassigned to someone else, the new person should not receive historical data merely due to a matching email string.

Internal keys need a non-reuse policy according to the product lifecycle. The UUID format does not enforce that policy by itself; the application must still properly manage creation, linking, and deletion.

### 5.2. Namespaces of external identities

ID `123` from directory A is not automatically the same as ID `123` from directory B. Similarly, `sub` values from two issuers do not automatically belong to the same principal.

When there are multiple connectors, the reconciliation key may need to include `connectionId` or tenant according to the scoping model. The namespace must be defined before creating a unique constraint.

In SCIM, `id` issued by the service provider is a stable, non-reassigned identifier, whereas `externalId` is provided by the provisioning client and interpreted within the corresponding provisioning domain. See [RFC 7643, Section 3.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

### 5.3. Unique constraints must match the policy

If usernames are only unique within a tenant, the unique key must include the tenant. If the product chooses a global subject across all tenants, consistency of that model must be maintained across linking APIs.

Do not simply check "does not exist yet" and then write. Two concurrent requests may both see no record. The data store needs a unique constraint or equivalent mechanism, and the application must handle conflicts in a controlled manner.

## 6. Minimal data schema example

The PostgreSQL example below chooses a model with one global internal subject having separate memberships in each tenant. An external issuer–subject pair maps to an internal subject in the product.

```sql
CREATE TABLE identity_subject (
    subject_id UUID PRIMARY KEY,
    principal_type VARCHAR(16) NOT NULL
        CHECK (principal_type IN ('HUMAN', 'WORKLOAD')),
    display_name TEXT NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN (
            'PENDING', 'ACTIVE', 'SUSPENDED', 'DISABLED', 'DELETED'
        )),
    version BIGINT NOT NULL DEFAULT 0
        CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tenant (
    tenant_id UUID PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE tenant_membership (
    tenant_id UUID NOT NULL REFERENCES tenant (tenant_id),
    subject_id UUID NOT NULL REFERENCES identity_subject (subject_id),
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('PENDING', 'ACTIVE', 'SUSPENDED', 'REMOVED')),
    version BIGINT NOT NULL DEFAULT 0
        CHECK (version >= 0),
    PRIMARY KEY (tenant_id, subject_id)
);

CREATE TABLE external_identity (
    issuer TEXT NOT NULL,
    external_subject TEXT NOT NULL,
    subject_id UUID NOT NULL REFERENCES identity_subject (subject_id),
    PRIMARY KEY (issuer, external_subject)
);
```

The statuses are choices made for the example, not mandatory status names for OIDC, SCIM, or every IAM system. The `DELETED` status here represents a closed record under a retention model, not a physical deletion operation.

Primary keys and foreign keys help preserve identity and referential constraints in the data store. They do not perform authorization for callers. Constraint mechanisms are described in [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

The schema does not yet include contact details, credentials, roles, data sources, or audits. Separating those data groups helps avoid treating an example table as the entire IAM system.

### 6.1. What the schema does not guarantee by itself

- Whether the person creating a membership has permission to add the subject to the tenant.
- Whether the issuer–subject link has been properly proven.
- Whether a suspended principal can be updated back to active.
- Whether a connector only manages data within its granted scope.
- Whether administrative roles cannot be added via a profile-editing API.
- Whether sessions and caches have been updated after a lifecycle change.

Those invariants require business logic and checks at appropriate boundaries.

`updated_at` also does not automatically change on every UPDATE just because it has a default value. The application or a deployed database mechanism must actually update it.

### 6.2. If identities are isolated per tenant

Another product might choose subjects that exist only within a tenant scope. In that case, primary keys, external link keys, and foreign keys must reflect that model.

Do not keep a global schema while letting each tenant independently link the same issuer–subject to different accounts without a policy. That is a change in the identity model, not just adding a search condition.

## 7. Scoped identity lookup

An illustrative query to fetch subject and membership status:

```sql
SELECT
    s.subject_id,
    s.principal_type,
    s.status AS subject_status,
    s.version AS subject_version,
    m.status AS membership_status,
    m.version AS membership_version
FROM external_identity e
JOIN identity_subject s
    ON s.subject_id = e.subject_id
JOIN tenant_membership m
    ON m.subject_id = s.subject_id
WHERE e.issuer = :issuer
  AND e.external_subject = :externalSubject
  AND m.tenant_id = :tenantId;
```

The symbols `:issuer`, `:externalSubject`, and `:tenantId` represent bind parameters of the data access layer; they are not syntax to copy verbatim into every SQL client.

Issuer and external subject must come from a protocol-verified authentication response. Tenant may be a user choice, but the backend must verify the corresponding membership and scope.

Do not concatenate external values directly into SQL statements or directory filters. Use parameterization or escaping appropriate for the protocol in use.

The query result is only a snapshot. The application must check status and business conditions before using it. For sensitive operations with concurrent updates, an appropriate consistency boundary must be designed.

### 7.1. Do not confuse "not found" with "unreadable"

There are at least three distinct outcomes:

```text
FOUND: data found within scope
NOT_FOUND: store responded, but no matching record exists
UNAVAILABLE: undetermined due to store access failure
```

If the database times out, it should not be treated as a "new user" to create another account. If a membership is missing due to a sync failure, do not automatically add a default role to bypass the error.

The API may choose to return a generic message to limit account information disclosure, but the server side still needs to distinguish the root cause for proper handling and auditing.

### 7.2. Limiting returned data

A service needing to check membership usually only needs the ID, status, and certain attributes. It does not need to receive password hashes, MFA secrets, or the entire HR profile.

Separating public read objects from storage entities helps avoid accidentally serializing sensitive data to JSON. Data store read permissions also need to be restricted by function, rather than granting every service full read access to every table by default.

## 8. Identity data lifecycle

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Activation conditions completed
    Active --> Suspended: Temporarily suspended
    Suspended --> Active: Permitted to restore
    Active --> Disabled: Access ended
    Suspended --> Disabled: Access ended
    Pending --> Disabled: Account creation canceled
    Disabled --> Deleted: Record closure conditions completed
```

Specific state names and transitions depend on the product. Not every system allows recovery from the same state.

### 8.1. Creation

A creation request must be checked for source, scope, and duplicate conditions. A created profile is not necessarily immediately active.

An account awaiting verification or approval must be distinguished from an account eligible for access.

### 8.2. Modification

When a user changes name or unit, the application updates the exact attributes and version. If the change affects permissions, recalculation or review of related permissions must be triggered.

A profile-editing screen should not be allowed to update `status`, IdP links, or roles simply because those fields reside in the same entity.

### 8.3. Suspension and disabling

Suspension of an entire subject, suspension of a single membership, and locking of an authenticator must be distinguished.

For example, a lost passkey may require revoking that authenticator. This does not necessarily require deleting the subject or all of the user's business data.

Conversely, termination of employment may require disabling the subject, revoking permissions, and handling sessions across multiple applications. Changing a single field in the identity store does not prove that consuming points have enforced the change.

### 8.4. Deletion and retention

Physical deletion, profile anonymization, and setting a closed status serve different purposes. One must choose based on actual data, audit, and operational requirements.

Do not set cascading deletion on all business data merely because a profile is deleted without determining the consequences. Approvals, documents, or activity history may need to retain stable references.

If deleted records are retained, every lookup path that could lead to access must respect that status. Soft delete does not take effect automatically if legacy APIs still treat an existing record as usable.

## 9. Concurrent updates and change synchronization

### 9.1. Avoiding overwriting newer decisions with stale versions

Two administrators both read version 7. The first disables the account to version 8. The second submits an old form just to edit the name.

If the backend overwrites the entire entity from the old form, the account may be unintentionally set back to active.

Conditional updates help detect conflicts:

```sql
UPDATE identity_subject
SET display_name = :displayName,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE subject_id = :subjectId
  AND version = :expectedVersion;
```

The business layer needs to check the number of rows actually updated. Zero rows updated may indicate a conflict or an object that is no longer eligible; one should not strip the version condition and retry writing.

The statement above only edits the name, not the status. Limiting updatable fields also helps reduce the risk of profile operations altering the lifecycle.

### 9.2. Synchronizing database and events

Suppose the database has disabled an account, but the process stops before sending a cache revocation event. Other systems may continue using the old state.

One way to organize this is the transactional outbox:

```text
Begin transaction
    check required permissions and version
    update subject status
    write lifecycle event to outbox in the same database
Commit

Event publisher process:
    read committed outbox
    send event
    record result and retry in a controlled manner
```

The outbox helps avoid losing events due to the gap between commit and send. It does not make all systems update simultaneously, nor does it by itself guarantee that consumers receive an event exactly once.

Consumers must handle duplicates and ordering according to contract, for example based on event ID and subject version. Do not let an old activation event overwrite a newer disable state.

### 9.3. Reconciliation

In addition to continuous update streams, periodic reconciliation between expected state and actual state at target systems may be needed.

Reconciliation helps find orphaned memberships, grants that no longer have a basis, or application accounts not yet locked. It does not replace access control at request-processing time.

## 10. Caches, replicas, and revocation effectiveness

### 10.1. Changed data does not mean changed decisions

A hypothetical scenario:

```text
10:00 — Subject disabled in the identity store
10:01 — Read replica still returns active status
10:03 — Application cache still holds the previous version
10:15 — Old token has not yet expired
```

If an application only verifies the token and trusts every claim inside, changes in the store may not affect access at the desired time.

Revocation effectiveness requirements must be defined for each type of function. Mechanisms may include current-state checks, bounded-TTL caches, invalidation events, security versions, or appropriately scoped token lifetimes.

A `securityVersion` field is only useful when consuming points actually check it. Incrementing a number in the database with nothing checking against it does not revoke sessions.

### 10.2. Choosing read strategies by risk

Data displaying a user's name can tolerate different latency than data deciding whether an account is still allowed to transfer money.

Not every query needs to be forced to use the same consistency level. However, critical access paths need to know where they are reading from and how stale the data can be.

When the store is unavailable, one should not allow all operations to "keep running." A bounded cache policy may be used for specific functions, while operations needing fresh state must stop before side effects if the state cannot be determined.

### 10.3. Cache keys must preserve scope

A membership cache keyed only by `subjectId` may return tenant A permissions when the user is operating in tenant B.

Cache keys and cached data need to reflect relevant inputs:

```text
tenantId
subjectId
data or query type
version or freshness bound when applicable
```

Negative caching of "no record" results must also be handled. If the TTL is too long and not invalidated upon membership creation, a user may still be denied after being legitimately granted access.

## 11. Protecting the identity store

### 11.1. The identity store is a high-value target

Anyone with permission to modify IdP links, status, recovery methods, or roles can take over an account without knowing the password.

Therefore, protecting the store encompasses data, administrative APIs, connection accounts, operational tools, and backups.

An internal authorization example:

| Component | Required data | Restrictions |
| --- | --- | --- |
| Profile API | Display name and allowed editable info | Cannot modify roles or verification status itself |
| Authentication service | Authenticator references and status needed for checks | Does not return credential verifiers via profile API |
| Provisioning connector | Subjects and fields within source scope | Does not manage out-of-scope tenants |
| Authorization service | Memberships, grants, and accepted attributes | Does not need all secrets by default |
| Support tool | Delegated operations with auditing | Not allowed by default to relink any account |
| Backup job | Data required for recovery | Backups must also be protected and access-restricted |

Database administration or schema migration privileges can bypass application-level checks. Those permissions must be managed as privileges, not just controlling end-user accounts.

### 11.2. Separating sensitive data from publishable data

A password verifier is not data to be returned to users simply because it resides in their own record. Secrets, recovery tokens, and system authentication info also need separate boundaries.

Protecting data in transit and at rest is necessary, but does not replace functional access permissions. If a service can read all data after decryption, storage encryption does not restrict how that service uses it.

Identity listing, search, and export APIs must also be authorized. Allowing a user to know about their own account does not mean they can download the entire email list or HR directory.

### 11.3. Do not let automatic binding create privilege escalation paths

A profile-editing request may contain unexpected fields:

```json
{
  "displayName": "Linh",
  "status": "ACTIVE",
  "platformAdmin": true,
  "externalSubject": "another-account"
}
```

If the backend binds the entire JSON to an entity and saves it, the caller can alter security data through an endpoint intended only to edit a name.

There should be separate DTOs, field allowlists, and dedicated business operations for status, links, or permissions. The server determines the subject being modified and checks scope itself, rather than trusting every ID provided by the client.

### 11.4. Tracking meaningful changes

Audit events should describe the actor, target, operation type, result, and correlation ID. For sensitive changes, sufficient evidence is needed to know who changed a link or status and what basis authorized it.

Do not log raw passwords, tokens, secrets, or entire requests containing sensitive data.

If old and new values are stored for investigation, an appropriate store and read permissions are required. Audits need to support traceability without becoming a profile replica open to everyone.

## 12. Data sources, provisioning, and SSO

### 12.1. The identity store is not automatically authoritative for every field

An application may store a copy of departments from HR while managing business roles locally. Being in the same database does not give both the same authoritative source.

It is important to determine:

```text
Which attribute is managed where?
Who is allowed to modify it?
How stale can the copy be?
When the source withdraws data, how does the target system handle it?
```

If source data is used to grant roles automatically, the basis of the grant must be retained to revoke or recalculate when attributes change.

### 12.2. Provisioning and on-demand login

Accounts can be created upfront via provisioning, or application profiles can be created when a user first signs in via SSO under a JIT policy.

These two approaches are not automatically equivalent. A JIT-created profile still needs memberships and permissions per procedure; everyone from an IdP should not be given an administrative role by default.

Provisioning also needs idempotency so retries do not create multiple subjects. Idempotency keys and correlation keys must be bound to the right connection or scope, not using an email as an arbitrary merge rule.

### 12.3. Do not synchronize unnecessary credentials

If an IdP is responsible for authentication, the application may retain only the external identity link and necessary local data.

Do not collect the IdP's password just to "complete the profile." Do not create a default password or a weaker local login path that the user does not know about, because it can become a bypass around SSO protections.

The workflow for adding a new login method to an existing account also needs separate controls; it is a change to account control capability.

## 13. Backups, recovery, and store migration

### 13.1. Recovery is not just being able to read data back

A backup from yesterday may contain an account that was active at that time. If restored while ignoring disable events that occurred after the backup time, someone whose access was revoked could regain permissions.

A recovery plan must consider lifecycle status, grants, external links, and sessions or tokens still existing in other systems.

One must know which data is restored, which data must be reconciled against current authoritative sources, and when the system is permitted to resume serving.

### 13.2. Preserving identities during system migration

Migrating an identity store should not cause every subject to receive a new key and lose links to business data.

If changing keys is unavoidable, a mapping table and thorough referential checks are required. Issuer–subject relationships and provisioning source namespaces must also be preserved accurately.

Changing IdPs does not mean all new accounts can be linked to old accounts solely by email. Connecting two identity domains requires an appropriate process and evidence.

### 13.3. Migrating authentication data

Not every credential can be copied to a new system. Portability depends on authenticator type, verifier data, protocol, and how it is bound to the application.

There must be a plan to maintain or re-enroll appropriate authentication methods. Do not "solve" non-portable verifiers by setting a default password for all accounts.

Staging copies, export files, and backups generated during migration are also identity data that must be protected and given their own lifecycle.

## 14. End-to-end scenario: one person across two tenants

Linh has global subject `usr-1042` and two memberships:

```text
tenant-a: ACTIVE, instructor
tenant-b: ACTIVE, learner
```

Linh signs in using a linked IdP. The application identifies the exact subject and then prompts to select a tenant.

### Step 1: Accessing tenant A

The backend retrieves the membership for the exact pair `tenant-a` and `usr-1042`. Instructor permissions are evaluated within tenant A's scope and remain subject to resource checks.

Tenant A's instructor role must not be used to perform instructor actions in tenant B.

### Step 2: Tenant A suspends Linh

The tenant A membership transitions to suspended. The global subject and tenant B membership retain their statuses per the example's policy.

Tenant A's caches and access enforcement points must receive the change within the designed effectiveness window. Linh can still study in tenant B.

### Step 3: Subject is disabled due to a security incident

This is a subject-wide change. Under the example's policy, all access based on that subject must be blocked, while handling associated sessions and authenticators.

Filtering only for active memberships is insufficient if queries or the authorization engine forget to check subject status.

### Step 4: Changing contact email

After the incident is resolved via a separate process, the email can change while `subjectId` remains the same. Submissions, teaching history, and audits are not transferred to another subject.

The scenario demonstrates that the data model determines whether the application can accurately express the scope of changes.

## 15. Testing and evaluation criteria

| Scenario | Expected outcome to verify |
| --- | --- |
| Two requests create the same external identity | Does not create conflicting links or two unintended subjects |
| User changes email or display name | Subject key and business references remain intact |
| Same subject in two tenants | Memberships and permissions are not mixed |
| Membership suspended | Exact scope is blocked |
| Global subject disabled | No paths that only check membership are missed |
| Profile-edit API receives role or status field | Protected fields are not modified without authorization |
| Database timeout during lookup | Not treated as a new user to create another account |
| Update from stale version | Conflict detected, newer changes not overwritten |
| Lifecycle event redelivered | Consumer handles duplicates as designed |
| Old activation event arrives after disable | Does not resurrect permissions |
| Cache or replica holds stale version | Behavior falls within freshness and revocation commitments |
| Soft delete of a subject | No access paths treat that record as active |
| Removal of IdP link | Does not create unintended account takeover or merge paths |
| Restoring an old backup | Does not restore revoked permissions without reconciliation |
| Service only needing to read membership | Does not receive credentials or unneeded sensitive data |

Schema testing helps verify constraints; business-logic testing helps verify who can edit what; integration testing helps verify data paths and effectiveness in the real application. No single type of test proves the entire identity store is secure.

In operations, one can monitor sync lag, mapping error counts, orphaned accounts or grants, version conflicts, and revocation effective time. A healthy database does not guarantee accurate data or properly revoked permissions.

## 16. Practical takeaways

An identity store provides the data foundation for IAM to identify and manage principals, but authentication, authorization, and lifecycle decisions must be enforced by corresponding mechanisms.

A clear design keeps keys stable, separates subjects from memberships, manages external links in the proper namespace, and restricts sensitive data. It also describes where data originates, how changes propagate, and how revocation effectiveness is verified.

When reviewing an identity store model, trace a principal from creation to decommissioning. Only if the system maintains accurate references, proper permission scope, and sufficient evidence at every step is that store fulfilling its full role in IAM.
