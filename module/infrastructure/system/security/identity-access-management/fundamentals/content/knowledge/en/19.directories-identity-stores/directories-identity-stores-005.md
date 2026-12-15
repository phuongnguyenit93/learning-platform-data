# Database identity store — storing identities in a database

A Java application having a `users` table does not necessarily have a well-designed identity store. If that table uses email as the key, places passwords beside public profiles, stores permissions in an arbitrary column, and only checks `active` during login, small changes in the user lifecycle can create hard-to-detect access bugs.

A **database identity store** is an identity repository built on top of a database management system. This store holds records that the IAM service uses to identify principals, link accounts, manage credentials, track statuses, store attributes, and maintain access relationships appropriate to the system's scope.

This lesson focuses on using a database as the storage layer for identities of an application or IAM service. It does not mean issuing a PostgreSQL, MySQL, or SQL Server login account for each end user. The backend's database account is a different kind of identity, with its own credentials and permissions.

## 1. Learning objectives

After this lesson, you can:

- Distinguish an identity store from a directory, an Identity Provider, and an authorization engine.
- Separate stable subjects from login names, profiles, credentials, and external identity links.
- Read a relational schema with tenant constraints and necessary integrity conditions.
- Describe identity query flows without leaking credentials or skipping status checks.
- Handle concurrent updates, emit lifecycle events, and deal with data read from replicas or caches.
- Explain why backup, recovery, and migration of identity data must preserve access state.

The SQL examples use PostgreSQL. The tables and statuses are illustrative design choices, not a mandatory standard IAM schema. The Java snippets illustrate querying patterns, not a complete login system implementation.

## 2. Where does an identity store sit in IAM architecture?

### 2.1. Where data is stored vs. where protocols are executed

| Component | Primary responsibility | What does not exist automatically just because the component exists |
| --- | --- | --- |
| Identity store | Stores and retrieves identity records | SSO protocols, MFA, or full policies |
| Directory | Organizes, looks up, and serves identity info under its model | Authoritative source for every attribute |
| Identity Provider | Authenticates and issues identity info per protocol | All permissions over application resources |
| Provisioning service | Creates, updates, disables accounts in target systems | Revoking every existing session |
| Authorization service | Evaluates allowed actions on resources | Automatically verifying origin of every incoming attribute |

An IdP may use a database for its internal storage; an application may also store profiles locally while letting an external IdP manage authentication. Thus, a database is not a direct replacement for OIDC or SAML protocols: they solve different parts.

```mermaid
flowchart LR
    U[User or workload] --> I[IAM service and authentication protocol]
    I --> S[Identity store]
    H[Authoritative organizational source] --> P[Provisioning and normalization]
    P --> S
    I --> A[Verified identity context]
    A --> R[Application and permission enforcement points]
    R --> Q[Policies and access relationships]
```

### 2.2. A database can be a primary source or a replica

An account store for a self-signup product may own login names and local credentials. In an enterprise environment, department may come from HR, authentication accounts from an IdP, and application permission state managed elsewhere.

Write authority must be defined per attribute. If HR owns personnel relationships, the application having a `department` column does not automatically allow users to edit it and gain the new department's permissions.

For copies, appropriate source basis, version, or effective times must be stored. A newly updated row in a receiving database does not necessarily contain the latest state from the authoritative source.

## 3. Stable subjects and related data types

### 3.1. Do not use login names as the root identity

Email, phone number, and username can change or be reused according to system rules. If history, permissions, and resources all reference email directly, changing an address can break links or attach old data to someone else.

An internal subject should have a stable identifier that is never reassigned to another principal. NIST SP 800-63A-4 describes subscriber accounts having a unique identifier and a record of authenticators bound to the account. NIST requirements apply within the corresponding system scope; this lesson's example schema does not by itself claim full specification compliance. [Source: NIST — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/).

### 3.2. Data groups to distinguish

| Group | Examples | Lifecycle characteristics |
| --- | --- | --- |
| Subject | Internal ID, principal kind, status | Stable across name or credential changes |
| Login identifier | Username or allowed login alias | Has separate uniqueness and change rules |
| Profile | Display name, language | Does not independently determine strong permissions |
| Credential/authenticator | Password hash, authentication key record | Has separate enrollment, rotation, revocation, and protection |
| Federated link | External issuer and subject | Attaches federated identity to internal subject |
| Authorization relationship | Role, group, entitlement, assignment | Needs scope and issuance basis |
| Session and token state | Sessions, expiration, revocation info | Typically changes faster than profiles |
| Audit/provisioning state | Events, sync runs, job delivery status | Serves explanation and reconciliation |

Separating groups does not mean using a separate database for each group. The goal is proper model boundaries and access permissions, avoiding every profile-reading API receiving credential data as well.

### 3.3. Tenant model must be explicitly chosen

There are two common design approaches:

- Subject belongs to a single tenant, and every relationship carries the pair `(tenant_id, subject_id)`.
- Subject has global scope, while tenant membership sits in a separate relationship table.

This lesson chooses the first model to make constraints clear. Do not mix the two models by having some tables check tenant and others reference only subject under an implicit assumption.

## 4. Illustrative relational schema

### 4.1. Subject record

UUIDs are generated and controlled by the identity creation component. A newly created record defaults to `pending`; creation time does not automatically open usage rights.

```sql
CREATE SCHEMA iam;

CREATE TABLE iam.subjects (
    tenant_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    subject_kind text NOT NULL
        CHECK (subject_kind IN ('human', 'workload')),
    account_state text NOT NULL DEFAULT 'pending'
        CHECK (account_state IN
            ('pending', 'active', 'suspended', 'deactivated')),
    display_name text NOT NULL,
    row_version bigint NOT NULL DEFAULT 0 CHECK (row_version >= 0),
    access_version bigint NOT NULL DEFAULT 0 CHECK (access_version >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, subject_id)
);
```

`row_version` supports detecting updates based on stale reads. `access_version` is the access-related state version in this design. It must be defined which operations increment each version; merely having version columns without write flows maintaining them consistently protects nothing.

The schema does not yet contain a tenant catalog or full activation rules. Services must still verify valid tenants, that principals are created in the right scope, and who has permission to transition states.

### 4.2. Local login names and password credentials

```sql
CREATE TABLE iam.local_login_names (
    tenant_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    normalized_login_name text NOT NULL,
    PRIMARY KEY (tenant_id, normalized_login_name),
    UNIQUE (tenant_id, subject_id),
    FOREIGN KEY (tenant_id, subject_id)
        REFERENCES iam.subjects (tenant_id, subject_id)
        ON DELETE RESTRICT
);

CREATE TABLE iam.password_credentials (
    tenant_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    encoded_password_hash text NOT NULL,
    credential_version bigint NOT NULL DEFAULT 1
        CHECK (credential_version > 0),
    changed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, subject_id),
    FOREIGN KEY (tenant_id, subject_id)
        REFERENCES iam.subjects (tenant_id, subject_id)
        ON DELETE RESTRICT
);
```

The example restricts one local login name per subject. If a product allows multiple aliases, the model must be intentionally changed and each alias's uniqueness, verification, and revocation managed.

`normalized_login_name` must be produced according to clear rules for that identifier type. Do not blindly apply lowercasing to every email, external subject, or identifier string. Database comparison type and collation must also match the identifier contract.

A subject does not necessarily have a password credential: an account using only federation or another authentication method may have no row in this table. Do not create a default password for every subject just to satisfy a data relationship.

### 4.3. External OIDC links

```sql
CREATE TABLE iam.federated_links (
    tenant_id uuid NOT NULL,
    issuer text NOT NULL,
    external_subject text NOT NULL,
    subject_id uuid NOT NULL,
    linked_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, issuer, external_subject),
    FOREIGN KEY (tenant_id, subject_id)
        REFERENCES iam.subjects (tenant_id, subject_id)
        ON DELETE RESTRICT
);
```

In OIDC, the `iss` and `sub` pair is the stable identifier that an RP can rely upon per specification; email or `preferred_username` does not replace that pair. This lesson adds tenant to the key to represent the chosen internal linking scope. [Source: OpenID Connect Core — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Do not lowercase issuer or external subject before comparison unless the contract permits it. Do not automatically link a new account to an old account just because emails match. The linking flow needs to verify the right principal and linking authority.

### 4.4. Which integrity properties do constraints protect?

Primary keys and unique constraints prevent two rows from occupying the same login identifier within the same tenant. Composite foreign keys containing tenant and subject prevent credential relationships from referencing a subject that does not exist in that tenant. `CHECK` restricts the domain of state values in the schema.

PostgreSQL enforces these constraints at the database level, even when values originate from another application write flow. They protect data integrity, not whether the caller has permission to administer that subject. [Source: PostgreSQL — Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html).

`ON DELETE RESTRICT` in the example forces deletion of a subject with referencing data to be handled explicitly. It does not define the product's entire data retention or deletion policy.

## 5. How does the database participate in authentication flows?

### 5.1. Login flow using local credentials

A flow may execute:

1. Determine the tenant per system routing and login contract.
2. Normalize the login identifier per defined rules.
3. Look up subject and credential using the exact tenant scope.
4. Use a password hash verification library or corresponding authenticator protocol.
5. Check account state, risk conditions, and additional authentication steps.
6. Create a session or token with appropriate context, while handling concurrent state changes against this step.
7. Perform authorization for actions and resources when the application handles requests.

A query finding a row only completes the lookup step. It does not prove the password is correct, MFA is finished, or the user has permission on all data.

### 5.2. Do not compare passwords inside SQL statements

An anti-pattern in design is concatenating input into a statement and searching `password = input`. Passwords must not be stored in plaintext to perform such comparisons.

The authentication service can load the encoded hash via a parameterized query and call the verification function of an appropriate library. The encoded hash passes only through the component needing to verify it; do not return it to the browser, profile APIs, or query logs.

Avoid holding row-locking transactions open for long periods just to run an expensive password-hashing operation. If verifying outside a transaction, one must handle the case where status or credentials change before issuing the session. Versions, status re-checks, or appropriate locking mechanisms may be used, but the assurance boundary of the whole flow must be defined.

### 5.3. Error paths must not open access

When the database fails or required data cannot be retrieved, do not skip verification or fall back to a default account. Non-existence and wrong-credential cases need a response contract that avoids unnecessary account disclosure.

Rate limiting, login attempt controls, and anomaly signal handling are responsibilities of the authentication flow. A unique index or counter table does not solve all of these issues by itself.

## 6. Protecting password hashes and other credential types

### 6.1. Password hashing differs from reversible encryption

Passwords must be protected with a suitable password hashing algorithm and per-password salt via library mechanisms. OWASP recommends algorithms designed for this purpose such as Argon2id; standalone SHA-256 is unsuitable for password storage. [Source: OWASP — Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Encoded hashes usually contain information needed for verification in the library's format, such as algorithm, parameters, and salt. Having an `encoded_password_hash` field does not mean you can put any custom hash string into it and consider it secure.

Parameters must follow updated policy and be benchmarked in the operational environment. Setting costs excessively high impacts authentication service resources; lowering them arbitrarily for throughput weakens resistance against password guessing.

If using a pepper, it is a separate secret that must be managed outside the database holding the hashes, such as in a secret manager or HSM per design. Copying the pepper into the same backup table as the hashes defeats that separation.

### 6.2. Not every authenticator is stored like a password

| Data | How to think about protection |
| --- | --- |
| Password verifier | Appropriate password hashing, restricted read permissions |
| Authenticator public key | Manage binding, metadata, and revocation status |
| Shared secret needed for verification protocol | May need encryption and separately managed decryption keys |
| Single-use random token | Design storage for verifier, purpose, expiration, and used status |
| Backend database connection credentials | Manage as workload secrets, never put in user profiles |

Do not mechanically apply password protection to every data type. If a protocol requires reusing a secret, storing only a one-way hash may be insufficient to run the protocol. Conversely, being able to encrypt does not mean passwords should be stored reversibly.

### 6.3. Credentials also have their own lifecycle

Changing a password requires replacing the verifier, incrementing the corresponding version, and applying rules to handle issued sessions or tokens. Revoking an authenticator requires marking that exact authenticator, not just deleting a label on a profile.

Account recovery is a privileged flow with separate conditions. Do not allow a profile-update API to write `encoded_password_hash`, reset MFA, or add federated links simply because the caller is permitted to change a display name.

## 7. Storing attributes and permissions without creating an "all-powerful" column

### 7.1. Profile is not policy

A JSON column containing `department`, `isAdmin`, `roles`, and `preferences` is convenient for quick storage, but can let the same profile write permission modify authorization data as well.

JSON can be used for extensible attributes, yet fields participating in permission decisions need schema contracts, authoritative sources, writer restrictions, and appropriate history. Data-type flexibility does not replace those requirements.

### 7.2. Permission relationships need scope and issuance basis

Group memberships or role assignments usually need subject, tenant, role/group, resource scope, validity window, and granting source. If permissions are derived from department, one must know which rule or assignment created the permission in order to revoke it when the relationship ends.

Do not concatenate all roles into one string and use substring searches to grant permissions. A role in tenant A must also not automatically apply in tenant B.

`account_state = active` is only a lifecycle condition. It does not substitute for action permissions, tenant scope, credential state, or resource-level policies.

### 7.3. Separating current data from history

History of departments, roles, or statuses is useful to explain past decisions. It must not be mixed into the set of active relationships merely for query convenience.

When querying permissions over time, evaluation time, effective time, and handling of unsynchronized sources must be clearly specified. Merely adding `updated_at` does not create a historical model or guarantee timely permission revocation.

## 8. Querying from Java: getting the right data and the right scope

### 8.1. Profile APIs do not need to read credentials

A profile query should explicitly list needed columns. Avoid `SELECT *` from a view or join containing password hashes, token verifiers, or shared secrets.

The example below receives a connection managed by the calling layer. `verifiedTenantId` comes from a server-verified context; whether the caller is allowed to view `targetSubjectId` must be checked by the service before calling the repository.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class SubjectRepository {
    public enum AccountState {
        PENDING, ACTIVE, SUSPENDED, DEACTIVATED
    }

    public record SubjectView(
            UUID subjectId,
            String displayName,
            AccountState state,
            long rowVersion,
            long accessVersion) {}

    private static AccountState mapState(String value) throws SQLException {
        return switch (value) {
            case "pending" -> AccountState.PENDING;
            case "active" -> AccountState.ACTIVE;
            case "suspended" -> AccountState.SUSPENDED;
            case "deactivated" -> AccountState.DEACTIVATED;
            default -> throw new SQLException("Unsupported account state");
        };
    }

    public static Optional<SubjectView> findSubject(
            Connection connection,
            UUID verifiedTenantId,
            UUID targetSubjectId) throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(verifiedTenantId);
        Objects.requireNonNull(targetSubjectId);

        String sql = """
            SELECT subject_id, display_name, account_state,
                   row_version, access_version
            FROM iam.subjects
            WHERE tenant_id = ? AND subject_id = ?
            """;

        try (var statement = connection.prepareStatement(sql)) {
            statement.setObject(1, verifiedTenantId);
            statement.setObject(2, targetSubjectId);
            try (var result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(new SubjectView(
                    result.getObject("subject_id", UUID.class),
                    result.getString("display_name"),
                    mapState(result.getString("account_state")),
                    result.getLong("row_version"),
                    result.getLong("access_version")));
            }
        }
    }
}
```

The code uses modern Java records, text blocks, and switch expressions. It is only a profile-reading repository; not an authenticator or a policy allowing every caller to read every subject in the tenant.

`PreparedStatement` passes input values as parameterized data instead of concatenating them into SQL code. This prevents SQL injection on bound values, but does not prove the caller's access rights. [Source: Oracle — Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html).

### 8.2. Boundaries that still must be enforced

Do not take an arbitrary tenant from the request body and rename the variable `verifiedTenantId`. If cross-tenant administrative queries exist, explicit administrative actions and scope are needed instead of dropping the tenant condition in a shared function.

Dynamic table names, column names, or sort directions generally cannot be bound like ordinary values. Only allow choices from a server-defined set; do not concatenate raw client expressions into SQL statements.

Database privileges of the runtime account, service policies, and mechanisms like RLS if deployed can together narrow access paths. Each layer must have a clear contract; a query with a tenant condition does not replace all permission constraints on the target subject.

## 9. Concurrent updates and data versioning

### 9.1. Avoiding overwrites from stale reads

Suppose two administrators both read a subject at `row_version=12`. The first updates successfully; the second should not overwrite the whole record with stale data and lose the recent change.

An optimistic locking update can be:

```sql
UPDATE iam.subjects
SET display_name = :display_name,
    row_version = row_version + 1,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND row_version = :expected_row_version;
```

The `:name` notation in update examples represents application-layer parameters, not syntax to run verbatim in a PostgreSQL console. When using raw JDBC, replace them with `?` placeholders and bind proper types.

If zero rows are updated, the subject may not exist, belong to the wrong tenant, or have changed version. The service layer must classify according to the API contract; do not report success by default and do not strip the version condition to retry.

### 9.2. State changes are protected operations

Transitioning `active` to `suspended` differs from editing a display name. It can affect usage permissions, sessions, tokens, and downstream applications. The service must verify who can change states, which source states are valid, and whether reactivation is allowed per workflow.

`CHECK` only ensures the state name belongs to an allowed set; it does not ensure every state transition is valid. If any database-writing role can arbitrarily set `account_state='active'`, this constraint cannot prevent unauthorized activation.

### 9.3. Transactions do not automatically solve every race

A transaction groups changes according to database guarantees and the chosen isolation level. It does not cause a read to lock all data or force external applications to wait on that transaction. PostgreSQL documents different snapshot and concurrency behaviors by isolation level. [Source: PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/17/transaction-iso.html).

Appropriate mechanisms must be chosen per invariant: unique constraints for login names, conditional updates for versions, locks or other coordination for competing operations. If using an isolation level that may require retries, retries must re-run the proper unit of work and avoid creating external side effects multiple times.

Do not hold a transaction open while waiting for a user to enter MFA or reply to an email. Long-running flows need intermediate states, expirations, and checked state transitions at each step.

## 10. State changes alongside synchronization events

### 10.1. The problem of writing to the database and then sending a message

If a service updates a subject to suspended and fails before sending an event, downstream apps may not know to revoke permissions. If sending the message first and the transaction rolls back, downstream apps may process a change that was never committed.

A common design is saving the change and an outbox record in the same database transaction. A worker then forwards the outbox to the event channel. This is the example's organizational pattern; it does not turn message delivery and all target receivers into a single system-wide transaction.

### 10.2. Minimal outbox table

```sql
CREATE TABLE iam.outbox_events (
    event_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    subject_id uuid NOT NULL,
    event_type text NOT NULL,
    subject_access_version bigint NOT NULL
        CHECK (subject_access_version > 0),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    UNIQUE (tenant_id, subject_id, subject_access_version, event_type),
    FOREIGN KEY (tenant_id, subject_id)
        REFERENCES iam.subjects (tenant_id, subject_id)
        ON DELETE RESTRICT
);
```

Payloads should not contain password hashes, raw tokens, or entire profiles unnecessary for consumers. The outbox is event delivery data; this table with `published_at` is not yet a full tamper-resistant audit design or retention policy.

### 10.3. Example: suspending and creating an event in one statement

```sql
WITH changed AS (
    UPDATE iam.subjects
    SET account_state = 'suspended',
        row_version = row_version + 1,
        access_version = access_version + 1,
        updated_at = now()
    WHERE tenant_id = :tenant_id
      AND subject_id = :subject_id
      AND account_state = 'active'
      AND row_version = :expected_row_version
    RETURNING tenant_id, subject_id, account_state, access_version
)
INSERT INTO iam.outbox_events (
    event_id, tenant_id, subject_id, event_type,
    subject_access_version, payload
)
SELECT :event_id, tenant_id, subject_id, 'identity.suspended',
       access_version,
       jsonb_build_object('accountState', account_state)
FROM changed
RETURNING event_id;
```

If the UPDATE selects no rows, no corresponding outbox event is created. If the INSERT violates a constraint, the statement fails rather than leaving a successful state change detached from the event. If the flow needs to write other data, operations belonging to the same consistency unit must be placed in the corresponding transaction.

A repeated request must be handled by an idempotency contract or by checking recorded state/outcome. The outbox's unique constraint does not by itself define the API response for every retry scenario.

### 10.4. Consumers must handle redelivery and ordering

The publisher may resend after a failure without knowing whether the previous message arrived. Consumers must recognize already-processed events and avoid applying unintended duplicate side effects.

Versions can help identify stale state, but only when the event contract is clear. If the message is a state snapshot, consumers can compare against the current version per chosen rules. If the message is a delta, skipping an old event before applying it can lose a necessary change; do not apply the same rule to both without analysis.

One must track which targets have reflected the new state and reconcile when messages are delayed or missed. A non-null `published_at` only proves the publish step was recorded per the worker's mechanism, not that all permissions in all applications have been revoked.

## 11. Sessions, tokens, caches, and read replicas

### 11.1. Changing state in the database does not automatically revoke tokens

A self-contained access token may continue being accepted by applications if they check only signature and expiration without knowing the account was suspended. Incrementing `access_version` in the database creates no effect if no enforcement point reads or checks that version.

Designs can use centralized session checks, introspection when appropriate to the protocol, state/version checks, or limiting token acceptance lifetimes per policy. Each approach has its own cost and effective scope.

If a permission change affects access context, write flows must maintain versions or emit related signals consistently. Do not assume every role update in another table automatically increments `access_version`.

### 11.2. Caches must preserve both scope and freshness

Profile caches, permission caches, and verifier caches carry different risks. An API needing only a display name does not share the same freshness requirements as an operation deciding whether an account is still allowed to operate.

Cache keys must reflect tenant and subject; caching solely by username can mix data from two tenants. Adding version to a key is only useful when the system has a way to know the current version and does not keep picking the old key indefinitely.

Cache invalidation events help reduce lag, yet reconciliation or usage time bounds are still needed when events do not arrive. Do not turn cache failures into an excuse to skip required identity state checks.

### 11.3. Read replicas may lack recently committed changes

If an account is locked on the primary yet the subsequent check reads an unsynchronized replica, the system may still see active. The same issue occurs when changing passwords, deleting federated links, or revoking permission relationships.

Read paths needing stronger consistency may have to use an appropriate read source, read-your-writes mechanisms, or version checks per chosen architecture. Do not route every authentication query to replicas just because they are all SELECTs.

Acceptable lag must be defined for each decision type and measured at the permission enforcement point. Isolated replication lag metrics do not replace evidence that revoked accounts are no longer usable on critical paths.

## 12. Database access permissions and operational protection

### 12.1. Runtime accounts must have clear work scope

One way to separate responsibilities is:

| Component | Required data scope in the example |
| --- | --- |
| Profile API | Permitted profile and status columns |
| Authentication service | Identifiers, verifiers, and required authentication info |
| Lifecycle administration service | Delegated state transitions and relationships |
| Outbox publisher | Read events and update permitted publish metadata |
| Migration tool | Schema changes per deployment procedure |
| Reporting tool | Approved projections, not reading credentials by default |

These are design boundaries; they can be enforced via roles, views, intermediary APIs, or other appropriate mechanisms. Putting tables in different schemas while granting the same broad privileges to every component does not create effective separation.

OWASP recommends limiting database permissions on a need-to-know basis, protecting connection credentials and transport channels. Runtime should not use admin or migration accounts merely for deployment convenience. [Source: OWASP — Database Security](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html).

### 12.2. Data encryption and key management

Connection encryption protects transit per verified configuration. Disk or database encryption protects certain storage-access scenarios. Those mechanisms do not stop an application account that already has SELECT privileges from reading data.

For application-layer encrypted secrets, key management, decryption authorization, key versioning, and appropriate recovery are required. Do not place the decryption key right next to the ciphertext in the same place every reader can access and expect an independent boundary.

Do not log passwords, encoded hashes, raw tokens, or connection secrets into SQL error logs, request traces, or analytics tools. Masking data in API responses is insufficient if telemetry still captures raw requests or bind parameters.

### 12.3. Schema migrations are changes to the identity system

Changing identifier length, collation, unique constraints, or state mappings can cause two identities to be treated as one, or make an account unfindable. Existing data and compatibility across application versions during rollout must be evaluated.

When adding a field with permission-granting significance, do not set default active or admin just to make the migration pass. Initial values must match source data and policies, while creating no unintended permissions.

If changing hash formats, a strategy to verify old data and upgrade safely is needed. You cannot change algorithms merely by relabeling the algorithm prefix on old hash strings.

## 13. Backups, recovery, and end of lifecycle

### 13.1. Backups must protect sensitive data equivalently

A backup containing verifiers, personal info, account links, and permission states remains sensitive identity data. Read permissions, encryption, transport, and restore-test access must be managed accordingly.

Recoverability also depends on components outside tables: decryption keys, issuer configs, mapping rules, separate secrets, and session/permission data in other systems. Having a dump file does not prove the system can restore accurate IAM behavior.

### 13.2. Recovery can resurrect revoked states

Suppose a backup was taken before An left the company. Restoring it can return account state to active, bring back deleted federated links, or reintroduce old password verifiers.

Before reopening traffic after recovery, the workflow must verify and reapply relevant lifecycle or revocation changes per recovery design. Reconciliation may require organizational sources, event logs preserved elsewhere, or a trusted state checkpoint.

Do not blindly replay an old outbox if doing so could reactivate accounts downstream. Publishers and consumers must understand recovery state, replay contracts, and how to check current versions or statuses.

### 13.3. Disabling and deleting are two different things

Disabling must block actions or usage capabilities per policy. Deleting data is a storage lifecycle decision involving referential relationships, audit needs, and defined system retention windows.

A soft delete flag does not automatically revoke sessions. Conversely, deleting a subject row immediately does not automatically ensure every token, replica, or off-database data has been handled.

Subject IDs should not be reassigned to someone else after an account terminates. If the organization permits username reuse by procedure, ensure old history and identity links are not attached to the new subject.

## 14. Complete scenario and practice matrix

### 14.1. An changes login name and is then suspended

An belongs to tenant A and has a stable subject ID. When changing username, the service updates the login identifier subject to unique constraints and necessary verification rules. Resources and history still reference the subject, so renaming does not transfer permissions to anyone else.

Later, an authorized administrator suspends the account. The service updates state, increments defined versions, and saves an outbox record within the same consistency unit. Session/token flows and related applications receive or check the change by design.

If a replica still returns active, decision paths requiring current state must not rely on that stale read. If an old active event is redelivered, consumers must handle it per version/state contract rather than reopening the account due to arrival order.

The scenario crosses three boundaries: store integrity, authority to perform changes, and effectiveness at access acceptance points. Identity store design must know what it guarantees at each boundary.

### 14.2. Self-verification matrix

| Scenario | Expectation | What is examined |
| --- | --- | --- |
| Two concurrent requests create the same username in a tenant | No two principals occupy that identifier | Unique constraint and error handling |
| Two tenants use the same username An per product policy | Lookups do not mix tenants | Tenant-scoped lookup key |
| Credential references a subject in another tenant | No cross-tenant relationship created | Composite foreign key |
| Profile API reads subject | Returns no verifiers or auth secrets | Projections and data permissions |
| Changing email or username | Subject ID and history stay intact | Separating identifiers from subject |
| Two updates from the same stale row version | Detects record has changed | Conditional update |
| Suspend succeeds yet publisher temporarily fails | Outbox retains work to send | No lost event between two steps |
| Consumer receives same event again | Produces no unintended duplicate side effects | Idempotency |
| Old token after suspension | Handled by designed revocation mechanism | DB state alone does not alter token decisions |
| Replica lacks revocation state | Does not open access via inappropriate read path | Consistency at decision point |
| Two issuers have the same external subject | Links are not auto-merged | Issuer-subject key and correlation |
| Restoring backup prior to suspension | Traffic not opened before handling required revocation state | IAM recoverability |
| Workload account created | Does not get owner's password and permissions | Distinguishing principal kind and permissions |
| Account state value outside schema | Rejected by constraint or mapper | Not defaulted to active |

The results above are expectations for learners to verify in a practice environment; this lesson does not assert that the SQL or Java was executed on a specific infrastructure.

### 14.3. When does the database model need to expand?

When multiple authenticator types, multiple organizational sources, time-bounded permissions, or links to multiple IdPs appear, expand the corresponding relationships and contracts. Do not solve every requirement by adding flags to a single `users` row.

If using an IAM platform or IdP that already manages credentials, the application may only need to store internal subjects, external links, and required business data. Do not copy password verifiers to the application merely to make local profiles look more complete.

## 15. Key takeaways

A database identity store is the storage foundation for IAM decisions; it needs stable subjects, clear identifier and credential models, tenant constraints, and responsibility-scoped read/write permissions.

Constraints protect integrity, parameterized queries protect input passing, and services plus permission enforcement points decide who can do what. A well-structured table does not by itself complete authentication, MFA, SSO, or permission revocation.

Lifecycle changes must be maintained consistently in the data store and propagated to sessions, tokens, caches, and target systems. Recoverability must also be evaluated by actual access state, not merely by restoring the right row count.
