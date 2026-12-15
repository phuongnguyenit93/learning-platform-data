# User directory

## 1. What is a user directory?

A **user directory** is a structured directory for storing, looking up, and managing records representing users within an identity scope. It provides information such as account identifiers, display names, status, external identity links, organizational attributes, and relationships that the system is designed to manage.

For example, an application needs to answer:

~~~text
Who is account U-81 in the system?
Which account does the identity that just logged in map to?
Is the account still in use?
What is the current display name?
Which groups or organizations does the user belong to?
Which source manages this information?
~~~

The user directory provides part of the data to answer those questions. However, finding a record does not prove the caller owns the account, and an existing account does not automatically grant permissions across all resources.

In an IAM platform, a directory relates to authentication, SSO, account provisioning, identity lifecycle, groups, RBAC/ABAC, and auditing. A clearly designed directory enables applications to link data to the same identity without depending on changeable names or emails.

After this lesson, learners can:

- Distinguish between a directory, identity store, credential store, identity provider, and permission store.
- Design user records with stable identifiers and clear attribute sources.
- Map external identities to internal accounts without automatically merging accounts by email.
- Model account status, tenant membership, and group membership.
- Explain lookup flows during login and provisioning flows when data changes.
- Identify risks from search, synchronization, account deletion, and stale directory data.

## 2. Position of the directory in IAM architecture

### 2.1. Responsibilities may reside in the same product

| Component or responsibility | Key question |
| --- | --- |
| User directory | What are the managed account records and attributes? |
| Identity store | Where and under what model are identities and related data stored? |
| Credential store | How is authentication evidence or verification data protected? |
| Identity provider — IdP | Who is signing in and what does the system assert about that login? |
| Provisioning service | Where do accounts and relationships need to be created, modified, or disabled? |
| Authorization service/store | Which actions can the principal perform, and in what scope? |
| Business database | Where do orders, projects, business records, and ownership relationships reside? |

This is a logical separation of responsibilities. A single product may provide multiple responsibilities, or a small application may implement them in the same database.

What matters is knowing who has permission to write which data and which component actually checks conditions. One should not conclude that all IAM requirements are satisfied based on a product's name.

### 2.2. A directory may contain authentication-related data

Some directories store credential information or support authentication protocols. Other directories only store profiles and links to external IdPs.

Therefore, one should neither claim that a directory always holds only profiles, nor assume every directory natively provides OAuth/OIDC, MFA, or session management.

APIs returning user profiles must not return passwords, password verification data, MFA secrets, recovery codes, or service credentials just because they are stored in the same directory product.

### 2.3. Illustrative responsibility diagram

~~~mermaid
flowchart LR
    A[HR source or account administration] --> B[Provisioning and reconciliation]
    B --> C[User directory]
    C --> D[IdP or identity mapping component]
    D --> E[Application receives verified identity]
    C --> F[Permitted readable attributes and relationships]
    F --> G[Authorization policy]
    E --> G
    G --> H[Business resources]
~~~

The diagram illustrates one possible way of organizing components. Not every login needs to call the directory directly, and not every permission attribute belongs to the directory.

## 3. A directory entry does not equate to a single human person

### 3.1. Distinguishing real people, accounts, and external identities

One human person may have:

~~~text
A regular work account.
A separate administrative account.
A collaborator account in another system.
Multiple federated identities used to sign in.
~~~

Conversely, a directory may store many entry types besides users, such as groups or administrative objects. Workload identities may also reside in a related identity store, but require separate lifecycles and policies.

Do not use a shared user account for multiple people merely to reduce record counts. If multiple users share credentials, determining who performed an action and revoking access per individual becomes difficult to control.

### 3.2. Separating the account layer from organizational relationships

For example:

~~~text
Person reference P-17
    -> regular account U-81
    -> administrative account U-92

U-81
    -> tenant T-A membership
    -> tenant T-B membership
~~~

`Person reference` is optional if the system needs to manage human-to-account relationships. Not every application needs or is permitted to collect additional data to link humans across systems.

Even when two accounts belong to the same person, their permissions should not automatically merge. A separate administrative account may be required to use different credentials and access procedures.

## 4. Stable identifiers are the foundation of a directory

### 4.1. Choosing link keys independent of display labels

A hypothetical user record:

~~~json
{
  "userId": "U-81",
  "loginName": "alice",
  "displayName": "Nguyễn An",
  "primaryEmail": "an@example.test",
  "accountState": "ACTIVE",
  "version": 7
}
~~~

`U-81` is just an illustrative symbol for an immutable internal ID. A real application may use a UUID or another identifier with a corresponding contract.

| Field | Purpose | Suitable as a long-term link key? |
| --- | --- | --- |
| Immutable `userId` | Internal account reference | Suitable if not reassigned outside contract |
| `displayName` | Display | No; can collide and change |
| `loginName` | Entered at login or search | Depends on namespace and change/reuse policy |
| Email | Contact or a login method | Should not be assumed immutable by default |
| Employee number | HR source link | Depends on source, namespace, and reuse policy |
| Directory path or DN | Entry address/location in the corresponding directory | Should not be assumed an immutable identifier by default |

If Alice changes her email, project ownership relationships should still point to the same `userId`. Do not transfer projects to a new person just because the new person was assigned the old email address.

### 4.2. Identifiers always have a scope

Two different directories can both have `userId = 1001`. When integrating, a composite key may be needed:

~~~text
(directoryId, sourceUserId)
~~~

The application can also map that source key to its own unique `internalUserId`.

Uniqueness must be defined within a specific namespace. Do not use `username = admin` to identify the same account across all systems.

### 4.3. OIDC identities must preserve the issuer–subject pair

In OpenID Connect, `iss` and `sub` are used together to stably identify a user within the issuer's scope. Email, name, and display labels do not share the same guarantees of uniqueness and stability. [Source: OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

An internal mapping can be:

~~~text
Trusted provider registry:
    providerId -> issuer and verification configuration

External identity mapping:
    (providerId, externalSubject) -> internalUserId
~~~

`providerId` must be resolved from the server's trust configuration after protocol verification, not an arbitrary value declared by the client.

Do not automatically lowercase `sub` or transform the issuer and assume the result is definitely equivalent. Key comparison and storage must match the source's contract.

With pairwise subjects, the same person can have different subjects across corresponding client contexts. If account linking is needed, proper evidence and workflows are required—do not guess by email.

## 5. LDAP, directory trees, and entries

### 5.1. A directory is not required to use LDAP

User directory is a functional concept. It can be implemented using an LDAP-enabled directory service, a cloud service, a dedicated API, or a data model inside the application.

LDAP describes the protocol and related directory model; it is not a generic name for every user management system.

According to the LDAP model, a directory entry is a named unit of information containing attributes. Entries can be organized in a Directory Information Tree — DIT; schema and object classes define the valid data structure. [Source: RFC 4512, Sections 2 and 4](https://www.rfc-editor.org/rfc/rfc4512.html#section-2).

### 5.2. Example organizational tree

~~~text
dc=example,dc=test
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    ├── cn=engineering
    └── cn=helpdesk
~~~

This is only an illustrative layout. Attribute names, schema, branching conventions, and group management mechanisms must follow the actual directory.

A DN such as:

~~~text
uid=alice,ou=people,dc=example,dc=test
~~~

describes the entry's name/location in that model. One should not infer that belonging to `ou=people` or `ou=engineering` automatically grants corresponding business permissions.

### 5.3. Renaming or moving branches must not lose links

RFC 4530 explains that a DN is not a stable identifier and defines a server-issued `entryUUID` to distinguish objects or find them again after renaming. [Source: RFC 4530, Section 1](https://www.rfc-editor.org/rfc/rfc4530.html#section-1).

If the directory provides a suitable stable attribute, the application should use that contract to maintain links instead of clinging to a changeable DN. Do not assume every product provides the same attribute or the same representation.

When synchronizing, distinguish:

~~~text
Same object, renamed/DN changed.
Old object deleted, new object given that name/DN.
~~~

The two situations may look identical if looking only at the name string, yet must produce different linking outcomes.

## 6. Schema of a user directory

### 6.1. Data groups to distinguish

A user record model can be divided into:

| Group | Examples | What needs to be defined |
| --- | --- | --- |
| Identity | `userId`, source key | Unique scope, immutability, non-reassignment |
| Profile | Name, contact email, language | Who can edit it and what is it used for? |
| Account state | `ACTIVE`, `SUSPENDED` | Meaning and which systems must enforce it |
| External links | Provider and subject | How to verify, create, and unlink |
| Organizational relationships | Department, manager | Data source and freshness |
| Access relationships | Groups, tenant membership | Scope, status, authoritative source |
| Operational metadata | Version, update timestamp, sync source | Concurrency handling and traceability |
| Authentication data | Credential references or protected data | Access permissions and dedicated mechanisms |

The table does not require every user record to cram all data into a single document. Relationships can reside in separate tables or services.

### 6.2. Do not turn a profile JSON into an arbitrary permission store

A self-editable profile field such as:

~~~json
{
  "displayName": "Alice",
  "jobTitle": "Administrator"
}
~~~

must not automatically turn into an administrative role.

If organizational attributes are to be mapped to permissions, the policy must specify the attribute source, valid values, scope, and how changes take effect. Do not grant permissions because a display string "looks like" a role name.

Similarly, a personal profile-editing endpoint must not bind every field from the request and let users change:

~~~text
accountState
tenantMemberships
privilegedGroups
externalIdentityLinks
sourceOwnership
~~~

Those changes require separate use cases and permissions.

### 6.3. Have a write contract for each attribute group

An example:

| Data | Accepted write source in the example |
| --- | --- |
| Employee number | Verified HR connector |
| Display name | User or administrator per product policy |
| Account state | Identity administration workflow |
| Privileged groups | Access provisioning workflow with appropriate approval |
| Contact email | Change and verification flow per policy |
| Linked provider/subject | Verified identity linking workflow |

If both HR and an administrator write the same attribute, which source wins and how exceptions are handled must be defined. A "last write wins" rule can lose a disable command or a recently adjusted administrative permission.

## 7. User records, groups, and tenant membership

### 7.1. An active account is not enough to enter a tenant

~~~text
User U-81:
    accountState = ACTIVE

U-81 membership in T-A:
    state = ACTIVE

U-81 membership in T-B:
    state = REVOKED
~~~

Under the illustrative policy, U-81 may proceed to permission evaluation in T-A, but not in T-B. Do not disable the entire account just to represent leaving one tenant if the business still needs the account in another tenant.

Conversely, if an account is globally suspended under the application contract, an active membership must not be used to bypass the suspension.

### 7.2. Group membership is data for policy to interpret

A directory may manage department groups, mail distribution groups, sync groups, or groups used to grant permissions. Not every group is a role.

Example of intentional mapping:

~~~text
groupId G-17 in directory D-1
    -> permission REPORT_READ in tenant T-A
~~~

One should not write:

~~~text
Group name contains "admin"
    -> platform-wide administrative privileges
~~~

Group names can change or collide across directories. Groups allowed to grant permissions need clear identifiers and scope.

If the system supports nested groups or dynamic groups, one must know how membership is resolved, the limits, and when updates occur. Do not assume "member of" results have the same semantics across all products.

### 7.3. OU, group, role, and tenant are not the same concept

An OU may serve directory organization or administration. A group may serve many purposes. A role describes a set of permissions in policy. A tenant is an application-level customer or organization boundary.

These concepts may relate to one another, but must not be equated simply because they share the name "Engineering" or "An Phu".

## 8. SCIM as a way to exchange user records

SCIM provides schemas for User, Group, and common attributes to exchange identity management data. In SCIM, `id` issued by the service provider has a stability contract; `externalId` serves linking managed by the provisioning party, not a default copy of `id`. [Source: RFC 7643, Sections 3.1 and 4.1](https://www.rfc-editor.org/rfc/rfc7643.html#section-3.1).

An intentionally condensed example:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "user-81",
  "externalId": "hr-record-17",
  "userName": "alice@example.test",
  "displayName": "Nguyễn An",
  "active": true
}
~~~

This is illustrative data, not a record extracted from a real directory.

`active` must be interpreted according to the service provider contract and application enforcement path. Do not infer that a single update to that field automatically revokes every session or token across all systems.

SCIM serves resource exchange/management. The presence of a SCIM endpoint does not by itself provide an SSO login flow; user authentication and user record provisioning must be designed with their respective responsibilities.

## 9. Login flow using a directory

### 9.1. Authenticate first, then map the account

An application using an external IdP may perform:

~~~text
1. Complete the authentication flow and validate protocol messages.
2. Resolve the provider from trusted configuration.
3. Obtain the verified subject.
4. Look up the provider + subject link in the user directory.
5. Check internal account status.
6. Check membership for the selected tenant.
7. Build the application identity context.
8. Evaluate permissions per action and resource.
~~~

Directory lookup is one step in the flow, not independent authentication evidence. Finding an email in a directory does not permit the server to conclude that the caller owns that email.

The application also needs a procedure when no link is found. It can deny, require an administrator to provision, or run a configured just-in-time provisioning flow. Do not automatically link to an account sharing the same email and inherit its permissions.

### 9.2. Linking a new identity requires a separate use case

For example, U-81 already has one login method and wants to add another provider. The linking flow needs to prove the actor has permission to manage U-81 and controls the new identity under product policy.

A valid message from a provider is still insufficient to attach it to an arbitrary internal account specified by the caller.

Operations that need explicit management:

~~~text
Create a link.
Disable or delete a link.
Change the authoritative provider.
Restore access.
Handle a source subject that was deleted and recreated.
~~~

Audits should indicate who performed the action and which evidence/flow permitted the change. Do not put entire tokens or credentials into logs.

## 10. Java example: resolving account and membership

The Java 17 example below assumes the external identity has already been authenticated. `providerId` is a server-configured identifier, not an arbitrary issuer from the request.

`UserDirectory` has a contract to look up an exact accepted link by provider and subject. It does not fall back to searching by email.

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

final class DirectoryIdentityResolver {
    enum AccountState {
        PENDING, ACTIVE, SUSPENDED, CLOSED
    }

    enum MembershipState {
        INVITED, ACTIVE, REVOKED
    }

    record VerifiedExternalIdentity(
        String providerId,
        String externalSubject
    ) {
        VerifiedExternalIdentity {
            Objects.requireNonNull(providerId);
            Objects.requireNonNull(externalSubject);
        }
    }

    record DirectoryUser(
        UUID userId,
        String displayName,
        AccountState state,
        long version
    ) {
        DirectoryUser {
            Objects.requireNonNull(userId);
            Objects.requireNonNull(displayName);
            Objects.requireNonNull(state);
        }
    }

    record Membership(
        UUID tenantId,
        UUID userId,
        MembershipState state,
        long version
    ) {
        Membership {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(userId);
            Objects.requireNonNull(state);
        }
    }

    record ApplicationIdentity(
        UUID userId,
        UUID tenantId,
        String displayName,
        long directoryVersion,
        long membershipVersion
    ) {}

    interface UserDirectory {
        Optional<DirectoryUser> findByExternalIdentity(
            VerifiedExternalIdentity identity
        );
    }

    interface MembershipStore {
        Optional<Membership> find(UUID tenantId, UUID userId);
    }

    static final class Denied extends RuntimeException {
        Denied(String reason) {
            super(reason);
        }
    }

    private final UserDirectory directory;
    private final MembershipStore memberships;

    DirectoryIdentityResolver(
        UserDirectory directory,
        MembershipStore memberships
    ) {
        this.directory = Objects.requireNonNull(directory);
        this.memberships = Objects.requireNonNull(memberships);
    }

    ApplicationIdentity resolve(
        VerifiedExternalIdentity identity,
        UUID requestedTenantId
    ) {
        if (identity == null || requestedTenantId == null) {
            throw new Denied("MISSING_CONTEXT");
        }

        DirectoryUser user = directory
            .findByExternalIdentity(identity)
            .orElseThrow(() -> new Denied("ACCOUNT_UNAVAILABLE"));

        if (user.state() != AccountState.ACTIVE) {
            throw new Denied("ACCOUNT_UNAVAILABLE");
        }

        Membership membership = memberships
            .find(requestedTenantId, user.userId())
            .orElseThrow(() -> new Denied("NO_ACTIVE_MEMBERSHIP"));

        if (!requestedTenantId.equals(membership.tenantId())
                || !user.userId().equals(membership.userId())
                || membership.state() != MembershipState.ACTIVE) {
            throw new Denied("NO_ACTIVE_MEMBERSHIP");
        }

        return new ApplicationIdentity(
            user.userId(),
            membership.tenantId(),
            user.displayName(),
            user.version(),
            membership.version()
        );
    }
}
~~~

The `ApplicationIdentity` result shows that the internal account and tenant have been resolved from the input data. It does not yet contain a conclusion that the user is allowed to edit or delete a business resource.

A deployment may also require tenant-bound tokens, an active tenant, an appropriate account type, or recent authentication. Those conditions must be checked in their respective flows; they are not automatically inferred from the example.

The type name `VerifiedExternalIdentity` does not verify data by itself. The code path constructing this value must sit after protocol and trust-relationship checks.

If the directory times out, it should not be treated as "no account" to create a new account. Infrastructure errors and non-existent lookup results are two different states.

The example uses a snapshot. It does not automatically guarantee immediate revocation when state changes after reading; freshness and consistency checks must be designed per action.

## 11. Illustrative SQL data model

### 11.1. Separating accounts, external links, and memberships

A minimal internal model:

~~~sql
CREATE TABLE directory_users (
    user_id VARCHAR(64) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    account_state VARCHAR(16) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE external_identity_links (
    provider_id VARCHAR(64) NOT NULL,
    external_subject VARCHAR(255) NOT NULL,
    user_id VARCHAR(64) NOT NULL,
    link_state VARCHAR(16) NOT NULL,
    PRIMARY KEY (provider_id, external_subject),
    FOREIGN KEY (user_id) REFERENCES directory_users(user_id)
);

CREATE TABLE tenant_memberships (
    tenant_id VARCHAR(64) NOT NULL,
    user_id VARCHAR(64) NOT NULL,
    membership_state VARCHAR(16) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, user_id),
    FOREIGN KEY (user_id) REFERENCES directory_users(user_id)
);
~~~

The illustrative schema does not include tenant/provider catalog tables, roles, credentials, or audits. Data types, lengths, indexes, and state constraints need to be adjusted for a real system.

The key `provider_id + external_subject` prevents a single source identity from being linked concurrently to multiple accounts under this model. Conflict handling must be explicit; do not overwrite a link to "fix a login error."

Key comparison in the database must preserve the source's identifier semantics. If the default collation ignores case while the subject requires case sensitivity, a unique constraint like the above may fail to represent the contract accurately. Appropriate types/collations or storage methods must be chosen.

Do not blindly add `UNIQUE(email)` and use it instead of identity mapping. Email uniqueness and reuse rights are separate decisions of the product and source.

### 11.2. Lookup by verified external identity

~~~sql
SELECT u.user_id, u.display_name, u.account_state, u.version
FROM external_identity_links l
JOIN directory_users u ON u.user_id = l.user_id
WHERE l.provider_id = :resolved_provider_id
  AND l.external_subject = :verified_subject
  AND l.link_state = 'ENABLED';
~~~

Both identity parameters must come from a verified authentication flow. A query finding an account still needs to check `account_state` before building the application context per policy.

### 11.3. Directory APIs also need read permissions

Example of an API returning only active members of a tenant, after the calling principal has been verified for listing permission:

~~~sql
SELECT u.user_id, u.display_name
FROM directory_users u
JOIN tenant_memberships m ON m.user_id = u.user_id
WHERE m.tenant_id = :verified_tenant_id
  AND m.membership_state = 'ACTIVE'
  AND u.account_state = 'ACTIVE';
~~~

The join condition only limits the set of returned users; it does not verify the API caller's permissions. A listing permission check must precede it.

An administrative API needing to view suspended accounts can use a different condition. That is a separate contract, not a reason to drop all tenant boundaries or return the entire directory.

## 12. User record lifecycle

### 12.1. States must have enforceable meaning

A hypothetical model:

~~~text
PENDING -> ACTIVE -> SUSPENDED
                -> CLOSED
~~~

Restoring from `SUSPENDED` to `ACTIVE` or reopening a closed account must follow a dedicated policy. Do not automatically restore merely because of a newly successful login at the IdP.

| Example status | Meaning in the illustrative application |
| --- | --- |
| `PENDING` | Account is not yet permitted to use normal functions |
| `ACTIVE` | Can proceed to evaluate memberships and permissions |
| `SUSPENDED` | Blocks usage within the suspension scope |
| `CLOSED` | Account has been terminated per application procedure |

This is not a standard state list for every directory. A product may split login status, profile status, subscription status, and HR source status into different fields.

### 12.2. Temporary credential lock differs from account termination

A login method may be locked after multiple failed attempts while the account still exists. A person may also have multiple login methods.

One must know whether that lock applies to the credential, an authentication flow, or the entire account. Do not use a single ambiguous boolean for every situation and leave applications to interpret it differently.

Similarly, an active HR account does not automatically mean an access suspension order at the application must be removed. Independent states and a policy combining them deliberately may be required.

### 12.3. Offboarding must propagate through identity-consuming systems

An access termination process may include:

~~~text
Authoritative source records the change.
Directory updates account state.
Memberships and grants are handled per policy.
IdP/sessions/credentials are handled per capability and contract.
Applications and caches receive the change or re-check.
Jobs acting on behalf of the user are stopped or re-evaluated per rules.
Audit records results and errors requiring follow-up.
~~~

Do not infer that deleting an entry automatically revokes every issued access token or logs out every application. Enforcement points may be using snapshots.

The workflow needs to define acceptable lag and how to detect incomplete steps. Merely flipping an "inactive" label in an admin UI does not prove access has stopped across applications.

### 12.4. Deletion, retaining references, and rehiring

Business data may need to retain references to the author or principal who performed an action. A user record should not be deleted in a way that causes history to point to the wrong person.

Tombstones, a closed status, or minimal information per retention policy may be used. Retaining/deleting data must comply with applicable system requirements; one should not assume the entire profile must be kept forever.

When a person returns to an organization, a decision must be made whether to restore the same account or create a new one. Do not restore all old privileges simply because employee number or email matches.

If a new account is created, the old ID must not be reassigned in a way that causes old resources, external links, or permissions to inadvertently transfer to the new account.

## 13. Provisioning, synchronization, and reconciliation

### 13.1. Write flows must have an authoritative source

An example:

~~~text
HR manages employee number and employment status.
Directory manages account ID and internal access status.
Application manages memberships/roles per tenant.
Users may edit certain profile fields.
~~~

This is authorization by attribute and use case. A single system does not necessarily have to be the sole source of truth for everything.

If an HR connector is permitted to modify display name and employee number, it does not automatically have permission to grant privileged groups merely because the request also contains a user ID.

### 13.2. Preventing duplicates and handling retries

A provisioning command may be resent due to timeouts or intermittent connections. If every retry creates a new account, one person may receive multiple user IDs and fragmented permission relationships.

A source link key and appropriate idempotency mechanism are required:

~~~text
(sourceSystemId, sourceRecordId) -> internalUserId
~~~

Do not use email as the sole deduplication key if emails can change or be reassigned.

Unique constraints in the data store help handle two concurrent creation requests. A "not exists yet" check followed by an insert without constraints can still create duplicates when multiple workers run simultaneously.

### 13.3. Do not let stale snapshots restore blocked states

For example:

~~~text
T1: Directory has ACTIVE account, revision 10.
T2: Administrator suspends it, revision 11.
T3: A stale sync run resends ACTIVE from a snapshot prior to T2.
~~~

If every write is accepted without checking source and ordering, stale state can overwrite the suspension order.

Contracts regarding write permissions, versions, or appropriate conditional updates are needed. Conflicts between manual administration and synchronization must be handled by policy, not merely by response arrival time.

### 13.4. Reconciliation complements change streams

Events or incremental synchronization may miss records. Reconciliation helps find:

- Accounts still active even though the source has terminated them.
- Duplicate accounts or drifted source links.
- Memberships that are no longer valid.
- Accounts deleted at the source that remain in an application.
- Unapplied changes due to partial failures.

Do not perform bulk deletions when the source returns an empty list due to timeouts, pagination failures, or changed read permissions. One must distinguish a valid business result from a data retrieval failure before executing destructive sync.

## 14. Protecting directory lookup and modification operations

### 14.1. Least privilege by data and action

An application needing only to look up IDs and display names should not hold administrative credentials to modify privileged groups.

Permissions can be separated:

~~~text
Read basic profile.
Read organizational attributes.
Read or manage group membership.
Change account state.
Manage identity links.
Manage credentials.
~~~

Permissions on each type of data may differ by calling principal and tenant/directory scope.

Do not return "all attributes" by default in a profile API. A directory may contain phone numbers, manager info, organizational relationships, or attributes unnecessary for the caller.

### 14.2. Parameterizing queries and handling syntax properly

For SQL, use parameterized queries for search values. If sorting or filtering field selection is allowed, allowed structures must be controlled; binding a value does not automatically protect column names or entire client-supplied expressions.

For LDAP, values placed into search filters and values used in DNs have different escaping rules. Context-appropriate APIs/encoders must be used instead of directly concatenating untrusted data into queries. [Source: OWASP — LDAP Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LDAP_Injection_Prevention_Cheat_Sheet.html).

Do not use a custom string-replacement function and assume it is valid for all directory syntaxes.

### 14.3. Search can leak identities

An endpoint searching users by email can become a way to enumerate accounts, scrape employee directories, or detect whether an organization uses a product.

One must define:

- Who can search within which namespace?
- Which fields are returned?
- Are there appropriate count limits, pagination, and rate limits?
- Do public errors disclose out-of-scope information?
- Are users allowed to see other memberships of the searched person?

Hiding a search button in the UI does not replace server-side checks.

Account recovery flows may need public responses that limit information, while internal admin tools have a different contract. Do not use the same broadly privileged endpoint for all callers.

### 14.4. Profile editing must use an appropriate field allowlist

A use case for editing a display name might only accept:

~~~java
record UpdateDisplayNameRequest(String displayName) {}
~~~

The server verifies which account the principal is allowed to edit, validates the data, and updates only allowed fields.

Do not accept an entire entity containing roles, state, tenant, or provider mappings and save all of it. A field hidden in the UI can still be manually added to a request.

## 15. Directory availability, caches, and replicas

### 15.1. Not every query needs the same consistency level

Displaying a colleague's name and deciding whether an account is permitted to perform a privileged action have different requirements.

A slightly stale display name cache may be acceptable per product. A stale `accountState = ACTIVE` cache after account suspension can cause incorrect access decisions.

Freshness requirements must be set per data type and action, rather than applying one uniform TTL just because all fields sit in the user record.

### 15.2. Valid credentials when the directory is unreachable

The application needs a policy when the identity source does not respond:

~~~text
Reading display profile:
    May use a snapshot within contract scope.

Verifying status for an action requiring fresh data:
    Do not automatically allow when unable to verify.

Provisioning:
    Do not treat timeout as a "does not exist" result
    and create a new account.
~~~

If an exception permits using stale data, it needs a clear scope and time limit. Do not indefinitely extend caches while the directory continues failing.

### 15.3. Replication and recovery must preserve links

A replica may not yet have received a rename, suspension state, or new link. Failover also does not automatically prove the selected replica has sufficiently fresh data.

When restoring a backup, the risk of resurrecting accounts, group memberships, or links revoked after the backup timestamp must be addressed.

Do not check only the count of user records after recovery. Stable identifiers, critical statuses, and relationships across systems using the directory must be verified according to the recovery plan.

## 16. Auditing and operations

Changes that typically require an audit trail:

~~~text
Account creation or closure.
Suspension or restoration.
Login name/email changes per policy.
Linking or unlinking external identities.
Adding or removing groups used to grant permissions.
Tenant membership changes.
Changing authoritative source or resolving sync conflicts.
~~~

An audit event may record:

~~~text
actorId or workloadId
targetUserId
directoryScope
tenantId if the operation is tenant-scoped
action
sourceSystem
previousVersion
newVersion
requestId
outcome
occurredAt
~~~

Credentials or entire profiles do not need to be logged to prove an operation occurred. If before/after values must be stored, fields and audit access permissions must be chosen according to purpose.

Useful metrics may include:

- Number of orphaned or duplicate accounts.
- Provisioning failure rate and processing time.
- Latency of applying suspensions in applications.
- Identity link conflicts.
- Drift between source and copies.
- Unusual searches or privilege changes.

Service accounts accessing the directory also need owners, managed credentials, and appropriate permissions. An overly privileged sync connector can become a path for unintended identity modifications.

## 17. Test matrix

Prepare data in an authorized environment:

~~~text
U-81:
    ACTIVE, linked to provider P-1 / subject S-81.
    Has ACTIVE membership in T-A.
    Has REVOKED membership in T-B.

U-92:
    SUSPENDED, linked to provider P-1 / subject S-92.

U-103:
    Another account, which may share the same display name as U-81.
~~~

| Scenario | Expected outcome |
| --- | --- |
| Verified P-1/S-81 identity, selects T-A | Resolves U-81 and proceeds to permission checks |
| P-1/S-81 selects T-B | Blocked per example membership |
| Identity maps to U-92 | Does not create normal context when account is suspended |
| Different provider issues same subject string S-81 | Does not automatically map to U-81 |
| Two accounts have identical display names | Still maintain separate identifiers and permissions |
| U-81's email changes | Ownership relationships still point to U-81 |
| Old email is assigned to a new person | Does not inherit U-81's account or resources |
| LDAP entry changes DN while keeping object identifier | Does not create a new internal account just because DN changed |
| Old entry deleted, new entry reuses DN | Does not automatically inherit old link |
| Identity mapping does not yet exist | Follows defined provisioning flow, does not auto-link by email |
| Two concurrent provisioning requests | Does not create duplicates outside contract |
| Directory timeout | Not treated as non-existent account to create a new one |
| Stale sync snapshot arrives after suspension order | Does not inadvertently restore access |
| Client adds accountState or privileged group to profile request | Not modified outside use-case permissions |
| Regular user calls full-directory search API | Restricted by allowed scope and fields |
| Replica does not yet have suspension order | Behavior adheres to published freshness policy |
| Delete account then create new one | Does not reuse ID causing unintended permission transfer |
| Restore old backup | Has process to handle permissions and states changed after backup |

Beyond the resolver function, real execution paths must be checked:

1. Identity mapping receives values from verified authentication steps.
2. Database compares keys with the source's exact semantics.
3. Directory read permissions are checked before returning search results.
4. Profile endpoints do not return credentials or out-of-scope attributes.
5. Suspension state is actually enforced by access points per contract.
6. Provisioning retries and partial failure handling do not lose links.
7. Rejected operations leave behind no unauthorized permission changes.

This is a guiding matrix, not a report claiming the code snippets in this lesson were executed against a real directory.

## 18. Misconceptions and practice exercise

| Misconception | More accurate understanding |
| --- | --- |
| A directory is a username/password table | It has models for identity, attributes, relationships, lifecycle, and access control |
| Finding an email authenticates the caller | Lookup and authentication are two distinct steps |
| Email is always the best ID | It can change or be reassigned |
| Having a user record grants entry to every tenant | Status, membership, and policy must still be checked |
| Every group is a role | Mapping must match purpose and scope |
| DN is an immutable ID | Renaming/moving branches or reusing DNs can break links |
| Having SCIM means having SSO | Resource provisioning and authentication are separate responsibilities |
| Deleting a directory entry revokes all tokens | Enforcement and revocation mechanisms are needed in related systems |
| Timeout means no account exists | Infrastructure error is not a business non-existence result |
| Restoring the right user count means proper recovery | Identifiers, statuses, and permission links must be verified |

Exercise: Design a user directory for a project platform with employees, collaborators, and administrators using separate accounts. One person can join multiple tenants and have multiple login methods.

Determine:

- Which internal ID is immutable and non-reassigned?
- How are OIDC identities or source directories mapped?
- Can email, username, and DN be changed or reused?
- Who can edit each attribute group?
- Which groups are used by policy to grant permissions, and in what scope?
- How are account state and membership state combined?
- What workflow provisions cases where no account exists yet?
- Upon offboarding, suspension, or backup restoration, how does the system prove permissions are handled properly?

A sufficiently clear design must trace the path from **login evidence**, through **an account with a stable identifier**, to **currently valid relationships and attributes**, and only then to **resource access decisions**.
