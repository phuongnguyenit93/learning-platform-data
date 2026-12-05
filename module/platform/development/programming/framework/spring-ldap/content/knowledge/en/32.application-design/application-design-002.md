# Choosing Aggregates and Data Boundaries When Using a Directory

## 1. The Problem: One User Exists in Two Worlds

Suppose a workspace management platform uses **Spring LDAP** to look up employees from the enterprise directory. The directory stores accounts, display names, emails, account statuses, and LDAP groups. The application has its own database to store workspaces, per-workspace roles, member invitation history, and document editing permissions.

When an employee joins a workspace, the application needs to read their identity from LDAP and then create a member record in the database. When an administrator changes a display name or transfers an employee to another unit, the directory changes. When a team lead grants document editing permission, only the application's business data changes.

Three critical design questions arise:

1. **Which aggregate holds the business invariants?** For example: a suspended member cannot be granted permissions; a workspace must always have at least one owner.
2. **Which source owns each type of data?** Identity information may belong to LDAP; workspace roles may belong to the application.
3. **How far can a transaction guarantee consistency?** A JPA transaction does not automatically cover LDAP operations; searching, binding, and modifying directory entries do not become part of a database transaction simply because they are called in the same service.

Choosing the right boundaries allows the **domain service** to focus on business rules, while **Spring LDAP**, **LdapTemplate**, **LdapClient**, **ContextSource**, or ODM handle schemas, DNs, filters, and directory operations in the infrastructure layer.

## 2. An Aggregate Is Not Synonymous with an LDAP Entry, OU, or Database Table

In Domain-Driven Design (DDD), an **aggregate** is a cluster of domain objects with an **aggregate root** that controls changes and protects invariants that must remain consistent within a transaction. Other objects may only be modified through the root.

An **LDAP entry** is a unit of data in the Directory Information Tree (DIT), having a distinguished name (DN), object classes, and schema-defined attributes. An **OU** organizes entries or scopes searches. An **LDAP group** represents a set of members according to the directory's organizational structure. These are storage/directory structures; they do not automatically become domain aggregates.

| Concept | Question It Answers | Consistency Boundary |
| --- | --- | --- |
| DDD aggregate | Which rules must hold after every business change? | Consistency boundary designed by the application and supported by its storage mechanism |
| LDAP entry | Which attributes and object classes represent a directory object? | Single-entry modification operations; conditional checks depending on server/controls |
| LDAP OU / subtree | How is data organized and within what scope is it searched? | Naming and search boundary, not a business transaction |
| LDAP group | Which principals belong to a directory-managed set? | Membership relationships according to directory schema/mechanisms |
| Relational table / JPA entity | How is data stored and queried? | Table/entity boundary, not necessarily matching an aggregate |

A **modifyAttributes** operation can update multiple attributes on **a single entry**, but that does not mean multiple LDAP entries and multiple JPA rows will be written atomically as a single aggregate. Changing LDAP group membership, changing account status, and writing membership in SQL must be treated as cross-system operations with independent failure modes.

### Three Boundaries That Must Be Kept Separate

~~~mermaid
flowchart TB
    subgraph Business["Business boundary"]
      W["Workspace aggregate"]
      M["WorkspaceMember aggregate"]
      P["Application authorization rules"]
    end
    subgraph Application["Application / use case"]
      UC["JoinWorkspace / GrantRole"]
      DP["DirectoryPersonReader (port)"]
      RP["WorkspaceMemberRepository (port)"]
    end
    subgraph Infrastructure["Infrastructure"]
      LA["Spring LDAP adapter"]
      RA["SQL/JPA adapter"]
      LDAP[("LDAP directory")]
      DB[("Application database")]
    end
    UC --> DP
    UC --> RP
    UC --> P
    P --> M
    DP -. "implemented by" .-> LA
    RP -. "implemented by" .-> RA
    LA --> LDAP
    RA --> DB
~~~

The diagram illustrates a common design: the directory is an **external identity system**, while the domain aggregates are stored in the application's database. In other deployments, the directory may be the primary write store for certain data, yet invariants and transactional capabilities must still be defined explicitly.

## 3. Choosing Aggregates from Invariants Rather Than from the LDAP Schema

Before naming aggregates, write down the rules in business terms, list **which data must change together**, and ask which system can commit them together.

Example for the workspace system:

| Rule | Related Data | Suggested Boundary |
| --- | --- | --- |
| A suspended member cannot be granted additional roles | Status and role set of **one WorkspaceMember** | A single **WorkspaceMember** aggregate |
| There cannot be two memberships for the same workspace and directory identity | Key **workspaceId + directorySubject** | Unique constraint in the DB, combined with an idempotent creation operation |
| A workspace must have at least one OWNER | Multiple memberships in the same workspace | Needs an owner management/coordination mechanism that can lock and update consistently |
| Changing an employee's email must follow directory governance | Organization's LDAP entry | The directory is the write source; the application does not claim ownership of the attribute |
| An employee whose account is locked cannot access confidential documents | Directory status and application access decision | Authorization policy combining external status with internal data; acceptable staleness must be defined |

The rule **"always keep at least one OWNER"** shows why you cannot isolate every invariant inside independent memberships: if two OWNERs simultaneously revoke their own roles, each individual change may look valid, yet the final outcome violates the rule. You can use a separate owner-management aggregate or component, or a database transaction with workspace-level locking or atomic checks. **Merely counting owners and saving each membership without locking is insufficient to protect the invariant under concurrency.**

Conversely, putting **all thousands of members** into one giant Workspace aggregate can cause lock contention, expensive queries, and unnecessary loading of the entire member collection. Choose the smallest boundary that genuinely protects the invariant, and design a dedicated mechanism for cross-aggregate invariants when needed.

A quick litmus test before deciding:

1. Which operations require multiple values to be valid *immediately after a single commit*?
2. Who has write authority and responsibility for normalizing each value?
3. Which values can lag by a few seconds or minutes without violating security or business rules?
4. Do we need concurrency control or duplicate prevention?
5. If LDAP is unavailable, may this operation proceed or must it be rejected?

## 4. Mapping Data Ownership Before Writing Entities

A directory is a rich data source, but it does not have to hold every attribute about a user. A suitable mapping for the example:

| Data | Primary Write Source | How the Application Should Store/Update It |
| --- | --- | --- |
| Stable directory identifier, login name, display name, work email | LDAP / identity management system | Read via gateway; store only a reference key and a minimal copy when needed |
| Password, authentication state, account lockout mechanism | Identity system | Authenticate via bind or security integration; do not copy passwords |
| Organizational groups, enterprise-managed departments | LDAP / HR system | Read as external facts; map explicitly to policies if needed |
| Workspace, workspace description, internal history | Application database | Internal aggregate owns its lifecycle and changes |
| VIEWER/EDITOR/OWNER roles per workspace | Application database (by problem assumption) | Owned by WorkspaceMember or the corresponding permission model |
| In-app nickname, notification settings | Application database | May exist independently of the LDAP display name |
| Cached name and email for display | Projection from LDAP | Has an expiration, refresh policy, and deletion/update process |

**For every critical field, specify exactly one authoritative owner.** If email belongs to the directory, do not let the UI edit an internal email copy and expect LDAP to sync automatically. If business roles belong to the application, do not modify LDAP group attributes to record roles unless that is part of the identity system contract.

Employee offboarding is a noteworthy example: the directory may disable or delete the account, yet membership records, created content, and the audit trail must still be retained according to application policy. Access may need to be revoked immediately while historical data is preserved for security and retention requirements. Do not cascade-delete all business data just because an entry is no longer found.

## 5. Directory Reference Keys: Prefer Stable IDs, Do Not Use DNs as Business Keys

A DN such as **uid=lan,ou=people,dc=example,dc=org** can change when an entry is renamed or moved; **uid** or **cn** can also change or be reused. If you use these values as the membership primary key, the application can easily create duplicate accounts or lose historical links.

An identifier should consist of a **directory source code** and a **stable entry ID issued by that source**. For example:

- OpenLDAP typically provides the operational attribute **entryUUID**; you must explicitly request this attribute when querying.
- Active Directory provides **objectGUID** (a binary value requiring an appropriate mapper); attribute names and query mechanics differ from OpenLDAP.
- A custom organizational directory may publish a different ID. Never assume **uid** or a DN is immutable.

~~~java
// domain/DirectorySubject.java
package com.example.workspace.domain;

import java.util.Objects;

public record DirectorySubject(String source, String opaqueId) {
    public DirectorySubject {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(opaqueId, "opaqueId");
        if (source.isBlank() || opaqueId.isBlank()) {
            throw new IllegalArgumentException("DirectorySubject must not be blank");
        }
    }
}
~~~

The application can use its own UUID as **WorkspaceMember.id** while enforcing a unique constraint on **(workspace_id, directory_source, directory_subject_id)**. The surrogate key keeps internal references independent of the LDAP schema; the composite key guarantees the same identity is not enrolled twice in one workspace.

Even IDs like **entryUUID** or **objectGUID** have specific lifetimes and migration boundaries: deleting and recreating an account, switching directories, or migrating data can generate new IDs. If the organization must preserve links across migrations, you need a verified mapping table and a reconciliation process; do not automatically merge two identities just because they share a name or email.

## 6. Aggregate Pattern: WorkspaceMember Owns Application Permissions

This example chooses **WorkspaceMember** as the aggregate root for the status and roles of **one person in one workspace**. The link to the directory is stored as a **DirectorySubject**; the model has no knowledge of DNs, filters, or LDAP attributes.

~~~java
// domain/WorkspaceRole.java
package com.example.workspace.domain;

public enum WorkspaceRole {
    VIEWER, EDITOR, OWNER
}
~~~

~~~java
// domain/WorkspaceMember.java
package com.example.workspace.domain;

import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class WorkspaceMember {
    private final UUID id;
    private final UUID workspaceId;
    private final DirectorySubject subject;
    private final EnumSet<WorkspaceRole> roles;
    private boolean suspended;

    private WorkspaceMember(
            UUID id, UUID workspaceId, DirectorySubject subject) {
        this.id = Objects.requireNonNull(id);
        this.workspaceId = Objects.requireNonNull(workspaceId);
        this.subject = Objects.requireNonNull(subject);
        this.roles = EnumSet.of(WorkspaceRole.VIEWER);
    }

    public static WorkspaceMember enroll(
            UUID workspaceId, DirectorySubject subject) {
        return new WorkspaceMember(UUID.randomUUID(), workspaceId, subject);
    }

    public void grant(WorkspaceRole role) {
        Objects.requireNonNull(role);
        if (suspended) {
            throw new IllegalStateException(
                    "Cannot grant a role to a suspended member");
        }
        roles.add(role);
    }

    public void suspend() {
        suspended = true;
    }

    public boolean canEdit() {
        return !suspended
                && (roles.contains(WorkspaceRole.EDITOR)
                    || roles.contains(WorkspaceRole.OWNER));
    }

    public UUID id() { return id; }
    public UUID workspaceId() { return workspaceId; }
    public DirectorySubject subject() { return subject; }
    public Set<WorkspaceRole> roles() { return Set.copyOf(roles); }
    public boolean suspended() { return suspended; }
}
~~~

This is an **illustrative domain model**, omitting persistence reconstitution, optimistic locking, OWNER revocation policies, or actor authorization checks. In a production implementation, JPA mapping and versioning must ensure concurrent updates do not overwrite recently changed roles or statuses.

The rule "do not grant roles to a suspended member" lives inside the aggregate and can be tested completely independently of LDAP. By contrast, "the employee is not disabled in LDAP" is an **external fact** that must be checked by a policy at the appropriate time; without a consistency contract, LDAP status cannot be treated as a field locked atomically alongside WorkspaceMember.

## 7. The Port Describes Needs Only; Only the Adapter Understands Spring LDAP

The application defines the data returned from the directory and the identity-reading port:

~~~java
// application/DirectoryPerson.java
package com.example.workspace.application;

import com.example.workspace.domain.DirectorySubject;

public record DirectoryPerson(
        DirectorySubject subject,
        String login,
        String displayName
) {}
~~~

~~~java
// application/DirectoryPersonReader.java
package com.example.workspace.application;

import java.util.Optional;

public interface DirectoryPersonReader {
    Optional<DirectoryPerson> findByLogin(String login);
}
~~~

In the OpenLDAP example, the adapter focuses on mapping **uid**, **cn**, and **entryUUID**. Assuming **spring.ldap.base** is already **dc=example,dc=org**, the search base is simply **ou=people**.

~~~java
// infrastructure/ldap/SpringLdapDirectoryPersonReader.java
package com.example.workspace.infrastructure.ldap;

import com.example.workspace.application.DirectoryPerson;
import com.example.workspace.application.DirectoryPersonReader;
import com.example.workspace.domain.DirectorySubject;
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class SpringLdapDirectoryPersonReader
        implements DirectoryPersonReader {

    private final LdapTemplate ldapTemplate;

    public SpringLdapDirectoryPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public Optional<DirectoryPerson> findByLogin(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("Login must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "entryUUID")
                .where("uid").is(login);

        List<DirectoryPerson> matches = ldapTemplate.search(
                query, (ContextMapper<DirectoryPerson>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;
                    String stableId = entry.getStringAttribute("entryUUID");
                    String uid = entry.getStringAttribute("uid");
                    if (stableId == null || stableId.isBlank()
                            || uid == null || uid.isBlank()) {
                        throw new IllegalStateException(
                                "LDAP entry is missing required identifiers");
                    }
                    return new DirectoryPerson(
                            new DirectorySubject("corp-openldap", stableId),
                            uid,
                            entry.getStringAttribute("cn"));
                });

        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "Directory returned multiple entries for one login");
        }
        return matches.stream().findFirst();
    }
}
~~~

Important accompanying conditions:

- **LdapQueryBuilder** escapes filter values; avoid concatenating LDAP filter strings from user input. If you need to build a DN dynamically, use **LdapNameBuilder**.
- **entryUUID** is an OpenLDAP assumption. For Active Directory, the adapter can map **objectGUID** while the domain and port still use **DirectorySubject**.
- If the directory returns 0 entries, the result is **Optional.empty()**. If LDAP times out, bind fails, attribute read permissions are missing, the schema is invalid, or multiple entries are returned, those are distinct errors that the adapter must classify into appropriate application exceptions. **Do not turn every error into "not found."**
- Data such as **displayName** is a point-in-time read. It does not automatically become an attribute that the aggregate is allowed to update.
- With **LdapClient** or **Spring LDAP ODM**, you can swap the query/mapping implementation inside the adapter. Aggregate and data-ownership decisions do not change with the query API.

This code focuses on design boundaries. In a real system, you must add Spring LDAP exception mapping, tests against a real schema, timeouts, and a connection management strategy.

## 8. Use Case Orchestrating Two Data Sources

A **JoinWorkspace** use case first verifies the employee's existence through the LDAP port, then instructs the business persistence layer to register the membership in a separate SQL transaction:

~~~java
// application/WorkspaceMemberWriter.java
package com.example.workspace.application;

import com.example.workspace.domain.DirectorySubject;
import java.util.UUID;

public interface WorkspaceMemberWriter {
    UUID enrollIfAbsent(UUID workspaceId, DirectorySubject subject);
}
~~~

~~~java
// application/JoinWorkspace.java
package com.example.workspace.application;

import java.util.NoSuchElementException;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class JoinWorkspace {
    private final DirectoryPersonReader directory;
    private final WorkspaceMemberWriter members;

    public JoinWorkspace(
            DirectoryPersonReader directory,
            WorkspaceMemberWriter members) {
        this.directory = directory;
        this.members = members;
    }

    public UUID execute(UUID workspaceId, String login) {
        DirectoryPerson person = directory.findByLogin(login)
                .orElseThrow(() -> new NoSuchElementException(
                        "Account does not exist in the directory"));
        return members.enrollIfAbsent(workspaceId, person.subject());
    }
}
~~~

**WorkspaceMemberWriter** is implemented by a JPA/SQL repository. The **enrollIfAbsent** method must have a database transaction and a unique constraint on **(workspace_id, directory_source, directory_subject_id)**. If two concurrent requests enroll the same person, the adapter must handle the unique violation idempotently and return the existing membership rather than inserting two rows. You can use a database-appropriate insert-if-absent/UPSERT mechanism or handle duplicate-key failure after transaction rollback.

The LDAP read is placed **before** the SQL write call to avoid holding a database transaction open while waiting on the LDAP network call. Even so, there is a **time window between the read and the write**: an account could be disabled right after the lookup. If authorization decisions require directory status to be valid at access time, check it on the authorization path or use a synchronization mechanism with sufficiently tight latency guarantees; this cannot be solved by Spring's **@Transactional** alone.

Processing flow:

~~~mermaid
sequenceDiagram
    actor Client
    participant UseCase as JoinWorkspace
    participant LDAP as DirectoryPersonReader
    participant SQL as MemberWriter (SQL)
    Client->>UseCase: join(workspaceId, login)
    UseCase->>LDAP: findByLogin(login)
    LDAP-->>UseCase: DirectoryPerson + stable subject
    UseCase->>SQL: enrollIfAbsent(workspaceId, subject)
    Note over SQL: Transaction + unique constraint
    SQL-->>UseCase: membershipId
    UseCase-->>Client: membershipId
~~~

Caller authorization checks, member limits, or invitation approvals are application rules and must be enforced in the corresponding business flow. Simply finding an LDAP account does not mean that account is allowed to join any workspace on its own.

## 9. LDAP Groups, Application Roles, and Authorization Boundaries

One person may be a member of LDAP group **cn=engineers**, yet hold the **VIEWER** role in workspace A and **OWNER** in workspace B. The two permission structures serve different purposes.

There are three common design approaches:

| How LDAP Groups Are Used | When Appropriate | What Must Be Designed |
| --- | --- | --- |
| Groups serve only as policy facts | For example, only full-time employees may join a workspace | Read membership according to the specific schema; keep group checks separate from workspace roles |
| Groups are the direct source of permissions | Organization actively manages app permissions via IdM/LDAP | Define group→permission mappings, sync latency, and revocation mechanisms |
| Application owns roles and mirrors groups | Internal roles have their own lifecycle | Do not let LDAP projections overwrite application-owned role decisions without an explicit policy |

Reading groups in LDAP is not uniform: **member**, **uniqueMember**, **memberOf**, nested groups, and dynamic groups depend on the schema, server, and configuration. One server may return membership by DN; another uses a different attribute or requires a reverse search. Therefore, the gateway should return a neutral type such as **DirectoryGroupId** or **DirectoryEntitlement**, while application policy decides what it means.

In particular, do not turn the **cn=admins** group into the **OWNER** role by default without a deliberate business decision and strict control of the data source. Group revocation in the directory can reach the application late due to caches, replication, or sync schedules. For sensitive permissions, define the acceptable revocation latency and handle directory unavailability.

## 10. Consistency and Synchronization: Never Assume One Transaction Covers All Systems

When a use case modifies both LDAP and the database, operations can partially succeed. A JPA transaction does not automatically roll back LDAP changes; conversely, rolling back LDAP does not automatically roll back SQL. Choose a design aligned with the **system of record** and realistic recovery capabilities.

| Situation | Suggested Response |
| --- | --- |
| LDAP cannot look up a new identity | Reject the new enrollment with an appropriate temporary status; distinguish outages from nonexistent accounts |
| LDAP returns an identity but the SQL write fails | Do not treat enrollment as successful; perform an idempotent retry after handling the database error |
| SQL saved the membership, and the LDAP account is locked right afterward | Authorization must honor disablement policies; sync status or verify directly when needed |
| Cached name/email data is stale | Refresh via TTL or events; do not use a display cache for identity decisions |
| Directory ID changes after migration | Reconcile and map with verification; do not auto-link by email or login |
| Sync delivers the same event multiple times | Consumer handles events idempotently by event key or source state; prevent duplicate memberships |
| Events arrive out of order | Use a version/change token guaranteed by the **specific source**, or re-read current state |

If the directory provides a change log, synchronization connector, or event emission mechanism, you can update identity/group **projections** in the application. However, change versions and ordering are product-dependent: never assume every LDAP server provides a global sequence number. For directories without a reliable change feed, use a scheduled paginated reconciliation job and track when data was last observed.

A reconciliation design should specify:

1. **Matching key**: the stable ID within a directory source, not the DN.
2. **Synced fields**: only fields owned by LDAP; application-owned fields must not be overwritten.
3. **Deletion/lockout behavior**: defined behavior—block access, retain historical data, or flag for investigation.
4. **Repeatability**: reprocessing the same event or data page produces no unintended side effects.
5. **Observability**: track the last sync time, failed entry count, lag, cursor, and alerts.

When using **LdapTemplate** or **LdapClient** to sync many entries, set search scopes, size limits, server/control-appropriate paging, timeouts, and backoff. Do not load the entire directory into memory on every request. Do not assume LDAP searches provide a consistent snapshot across replicas or across pages.

## 11. Security Boundaries and Directory Write Permissions

Aggregate decisions only hold meaning when each component has the corresponding infrastructure permissions:

- The **ContextSource** for reading identities should use a service account with least-privilege read access. An entry-updating gateway, if truly needed, should use an appropriate principal and ACL; separate read and write ports if permission policies differ.
- Connections to LDAP must be protected by properly configured **LDAPS** or **StartTLS**, verifying certificates and hostnames. Never place bind credentials in logs or source code.
- **Connection pooling** must be compatible with TLS and bind contexts; never arbitrarily reuse connections carrying another user's identity. Configure connect/read timeouts and network error handling in the adapter.
- Authentication tasks should use bind/identity-provider mechanisms or Spring Security LDAP. **Do not read and copy userPassword** into an aggregate.
- Avoid storing work emails, phone numbers, and personal attributes in internal tables without a clear purpose. If a snapshot is needed for auditing or display, define retention, access controls, and update/deletion procedures.

In cases where the application **genuinely owns writing LDAP entries**, you can design an aggregate around a single entry and use a mapper/ODM to persist the relevant attributes. However, you must verify that the invariants can be enforced by a **single LDAP entry operation**; invariants spanning multiple entries or multiple systems still require another consistency mechanism. Do not confuse ODM annotations or object classes with DDD transaction boundaries.

## 12. Testing by Boundary Type

**Domain unit tests (no LDAP needed):**

~~~java
import com.example.workspace.domain.DirectorySubject;
import com.example.workspace.domain.WorkspaceMember;
import com.example.workspace.domain.WorkspaceRole;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

// Place inside a JUnit 5 @Test method:
WorkspaceMember member = WorkspaceMember.enroll(
        UUID.randomUUID(),
        new DirectorySubject("corp-openldap", "stable-123"));
member.grant(WorkspaceRole.EDITOR);
assertTrue(member.canEdit());

member.suspend();
assertFalse(member.canEdit());
assertThrows(IllegalStateException.class,
        () -> member.grant(WorkspaceRole.OWNER));
~~~

**Application tests:** use a fake **DirectoryPersonReader** that returns an identity, returns **Optional.empty()**, or throws a transient error. Verify that the use case does not write a membership when the user does not exist or LDAP fails, and passes the exact **DirectorySubject** to the writer. Run concurrent calls to **enrollIfAbsent** to test the unique constraint and the SQL adapter's idempotency.

**Spring LDAP integration tests:** use an OpenLDAP test server or a directory compatible with the chosen schema. Test **uid** lookups, reading **entryUUID**, entries missing attributes, zero/multiple matches, filter values containing special characters, insufficient bind permissions, timeouts, and TLS. If using Active Directory, write a dedicated test suite for **objectGUID** mapping: do not assume OpenLDAP and AD return the same value types.

**End-to-end / failure tests:** intentionally block LDAP during the enrollment API call, disable an account after membership already exists, emit the same sync event twice, move OUs/rename DNs, change groups, and concurrently create two duplicate memberships. Verify that access honors the policy even when data lags, while business history is preserved.

Some architectural checks can use ArchUnit or code review rules: the **domain** package must not import **org.springframework.ldap**, **javax.naming**, **LdapTemplate**, **LdapClient**, or persistence classes. Ports must not return **Attributes**, **DirContextOperations**, or LDAP DNs as the default interface to business logic.

## 13. Common Design Mistakes

| Mistake | Why It Causes Problems | Adjustment |
| --- | --- | --- |
| Treating every OU or LDAP table as an aggregate | Directory structure does not reflect business invariants | Start from invariants and use cases, then choose storage |
| Using a DN or email as the membership key | Entries can move/be renamed; emails can change and be reused | Use source + stable ID and a migration policy |
| Copying all LDAP attributes into a domain entity | Creates multiple write sources, stale data, and privacy risks | Store only the reference key and minimal projections |
| Granting roles from an LDAP group without a policy | Permissions can expand unintentionally | Define explicit group→permission mappings with audits and revocation |
| Calling LDAP inside a long DB transaction | Holds connections/locks while waiting on the network | Look up first, use a short transaction for internal writes; handle races |
| Assuming @Transactional will roll back LDAP | Leaves partial writes on failure | Use idempotency, reconciliation, and use-case compensation |
| Deleting memberships when LDAP returns no entry | Network outages or replication lag are misinterpreted as account deletion | Distinguish absent from unavailable; establish a deprovisioning workflow |
| Packing all members into one huge aggregate | Write contention, high load, and poor scalability | Use small aggregates; handle cross-aggregate invariants separately |

## 14. Design Exercise and Checklist

**Scenario:** a company uses OpenLDAP to manage employees. A project application has **Project**, **ProjectMember**, and **READER/CONTRIBUTOR/MAINTAINER** permissions. Employees can change OUs and login names; each project must always retain at least one MAINTAINER. When an employee leaves the company, the directory disables the account, while existing comments must be kept for auditing.

Determine:

1. Which aggregate root owns a ProjectMember's permissions? What mechanism protects the "at least one MAINTAINER" invariant under two concurrent requests?
2. Which fields come from LDAP, and for which fields is the application the primary write source? How do you set a stable key when an employee's DN changes?
3. What data type will the directory-reading port return so the domain knows nothing about **entryUUID**, **uid**, or **LdapQuery**?
4. Which situations require immediate access denial, and which can be handled through periodic synchronization?
5. How do you test LDAP timeouts, locked accounts, duplicate events, and concurrent member enrollment?

Before finalizing a production design, verify you have a **data ownership map**, **list of invariants**, **stable reference keys**, **error and synchronization policies**, **transaction/locking mechanisms**, and **tests at both the LDAP and SQL boundaries**.

**Conclusion:** choose aggregates based on the invariants to protect and data ownership, not on DNs, OUs, LDAP groups, or ODM annotations. A directory is an identity source with its own structure and lifecycle; the application references it via stable keys, a Spring LDAP adapter, and explicit policies. That way, the domain maintains consistency within what it truly controls while deliberately handling changes coming from the directory system.
