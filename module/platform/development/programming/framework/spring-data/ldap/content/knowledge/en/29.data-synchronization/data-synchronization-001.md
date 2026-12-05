# Identifying the Source System and Sync Direction

In an organization, employee information may appear simultaneously in the human resources information system (HRIS), identity management service (IAM), LDAP directory, and multiple applications. These systems need to exchange data, but no party can be allowed to arbitrarily modify every attribute: if a name, department, or access permission is modified on both sides, which value should be kept?

The first step when designing **data synchronization** is to identify the **authoritative source system (system of record/source of truth)** for each type of information, the **target systems**, and the **sync direction**. With **Spring Data LDAP**, this decision determines whether the application should only read LDAP entries via a repository/`LdapTemplate` or is permitted to perform create, update, DN rename, and delete operations. ODM helps map hierarchical entries to Java objects; ODM itself does not decide which system's data is correct.

After this lesson, you will be able to distinguish between sources and replicas, describe unidirectional/bidirectional flows, create an attribute ownership matrix, and propose strategies for handling drift, conflicts, DN changes, group updates, and deprovisioning.

## 1. Starting from a Typical Problem

Suppose a company operates:

- **HRIS** stores employee IDs, full names, departments, and employment status.
- **IAM** creates accounts, orchestrates provisioning/revoking permissions, and links account identifiers to employee IDs.
- **LDAP directory** stores user/group entries; applications use LDAP for identity lookup or working with authentication services.
- **Business applications** read display names, emails, and access groups to build UIs and enforce access control.

A design might have the following flow:

```text
HRIS ──(HR information)──> IAM ──(account provisioning)──> LDAP
                                                            │
                                                  (read users/groups)
                                                            ▼
                                                     Java Application
                                                     Spring Data LDAP
```

In the model above, the HRIS decides whether an employee is still employed; IAM decides how to translate that status into provisioning operations; LDAP is where the application reads the provisioned identity data. **LDAP is not automatically the source of truth for every attribute just because the application queries LDAP.**

Another valid model is when the organization directly manages groups in LDAP, in which case LDAP can be the authoritative source for **group membership** while the HRIS remains the source for **departments**. Ownership must be defined **per dataset or per attribute**, rather than picking a single "master system" for the entire user record.

## 2. Understanding Synchronization Roles Correctly

| Term | Meaning | Question to Answer |
|---|---|---|
| Authoritative source system | The system allowed to determine the correct value of an attribute per business rules | Who is allowed to change this value and where is it changed? |
| Target system | The system receiving a replica or derived data to serve business operations | Which fields does the target need and with what acceptable latency? |
| Replica / consumer | A system that only reads or stores a copy for lookup | Is it allowed to write back to the source? |
| Attribute owner | The service/team responsible for maintaining an attribute | Who owns `mail`, `departmentNumber`, or `member`? |
| Correlation key | The identifier used to recognize the same person/account across systems | If the DN or email changes, can the account still be matched accurately? |
| Sync direction | The permitted data flow paths between parties | A → B, B → A, or conditional bidirectional? |
| Conflict resolution rule | How to decide when two sources have different data | Which system wins, and is manual review required? |
| Acceptable latency | The maximum allowed delay for target data to lag behind the source | Does permission revocation need to happen within minutes or is overnight acceptable? |

Also distinguish between the **authoritative source** and the **system directly serving data to the application**. An application may read `departmentNumber` directly from LDAP, yet the value is still owned by the HRIS and propagated to LDAP by IAM. If an incorrect department is discovered in LDAP, the sustainable fix is usually to correct it in the HRIS or the corresponding IAM flow, and then re-synchronize.

## 3. Identifying Source Systems with an Attribute Matrix

Instead of stating "LDAP is the master," create a decision table per field. The following example is a **design assumption** for an organization; the actual source and writable attributes must be confirmed with the directory operations team.

| Data | Proposed Authoritative Source | Permitted Flow | What Can the Spring Data LDAP Application Do? |
|---|---|---|---|
| Employee ID (`employeeNumber`) | HRIS | HRIS → IAM → LDAP → application | Read for correlation; do not modify employee ID |
| Given name, surname, full name (`givenName`, `sn`, `cn`) | HRIS, via IAM transformation rules | HRIS → IAM → LDAP → application | Read; report discrepancies back to the source |
| Username (`uid`) | IAM | IAM → LDAP → application | Lookup; do not independently change `uid` or RDN |
| Email (`mail`) | Email management service or IAM, depending on the organization | Email owner → IAM/LDAP → application | Read; do not modify directly in LDAP by default |
| Group membership (`member`, `uniqueMember`) | IAM or LDAP group administration | Designated source → LDAP → application | Read groups; write only when explicitly authorized |
| Employment status | HRIS; IAM determines account policy | HRIS → IAM → directory/application | Do not infer that deleting an entry means termination |
| Application-specific configuration | The application itself | Internal to the application | Store in the application's data store; do not arbitrarily push to LDAP |

LDAP attributes are part of the **schema**: `objectClass` defines the mandatory and allowed set of attributes. You cannot add an arbitrary field to an entry simply because it was agreed to be the "source." For example, to store a custom correlation ID such as `externalHrId`, you must verify whether the schema supports it or requires a schema extension. Nor can you assume `mail`, `uid`, or display name is inherently unique across all directories.

When building the matrix, document at least: attribute name, authoritative source, target system, transformation rules, read/write permissions, correlation key, update frequency, handling of missing data, and operational owner.

## 4. Choosing Sync Direction: Unidirectional, Bidirectional, and Multi-Hop Flows

### 4.1. Unidirectional A → B

This is the default choice when there is a clearly defined owning system. For example:

```text
HRIS (department source) ──> IAM ──> LDAP (replica) ──> App (read-only)
```

When an employee changes departments: HRIS emits the change; IAM normalizes the value and updates the LDAP entry; the application reads the new value. If someone modifies `departmentNumber` directly in LDAP, the next reconciliation run may overwrite it with the HRIS value. This policy must be documented openly to avoid a correction loop.

**Pros:** clear source, minimal conflicts, easy traceability. **Trade-offs:** if the source or sync channel goes down, the target experiences latency; queues, retries, or reconciliation are required.

### 4.2. Unidirectional B → A

The reverse direction is completely valid when **LDAP is the source of truth** for the data in question. For example, the group `cn=approvers,ou=groups,...` is administered directly by the IAM team in the directory, while the business application only needs to load the member list to evaluate permissions. In that case, the flow is **LDAP → application** for group membership data. Do not reverse the direction just because the application also has an "add member" button; if group changes are needed, that button should submit a request to the authoritative group management system.

### 4.3. Bidirectional A ↔ B

Bidirectional sync requires far more rules than a double-headed arrow on a diagram. It should only be allowed when business requirements genuinely require data changes on both sides and a conflict resolution mechanism is in place:

- **Field-level ownership split:** system A owns `displayName`; system B owns user-updated contact fields. Each side only writes the fields it manages. This is actually two clearly segregated unidirectional flows.
- **Object-level ownership split:** some accounts are managed by the HRIS, while service accounts are managed by IAM; the source is determined by account type.
- **Same field editable in two places:** you must define versioning, source priority, rejection conditions, merge rules, or a manual approval workflow. Do not apply "last write wins" simply because it is easy to implement.

For the same attribute such as `sn` or `member`, allowing both sides to edit without a sync contract will cause an infinite loop: A writes to B, B detects a change and writes back to A. You must record event origin, version/checkpoint, and prevent echoing back changes you originated yourself.

### 4.4. Multi-Hop Flows

The **HRIS → IAM → LDAP → application** flow consists of hops with distinct responsibilities: HRIS supplies personnel data, IAM maps and provisions access, LDAP stores entries, and the application consumes them. Do not treat independent hops as "every place has write permission." If IAM acts as an intermediary system, the design document must describe the full path, data transformations, and error reporting at each hop.

> **Direction terms that easily cause confusion:** "Inbound" and "outbound" always depend on the system under consideration. For a Java application reading LDAP, it is **inbound to the application** and **outbound from LDAP**. Explicitly write `LDAP → App` or `HRIS → LDAP` in documentation to avoid inverted interpretations.

## 5. Step-by-Step Approach to Deciding Sync Direction

1. **List systems and data:** which applications use LDAP, who creates accounts, who manages employees/groups, and are there other directories (e.g., Active Directory)?
2. **Identify authoritative sources:** who owns the business process and accountability for each attribute? Decide per field and per object group.
3. **Identify consumers and needs:** does the target use the data for login, authorization, display, or reporting? Does the target need to modify values?
4. **Lock down direction and write permissions:** draw arrows for each attribute set, distinguishing read-only from write access; specify who can create/update/delete entries.
5. **Choose a stable correlation key:** map the same account across HRIS, IAM, and LDAP without relying solely on mutable attributes like `cn`, `mail`, or DN.
6. **Define timing and change detection:** event-driven, scheduled, or full reconciliation; specify latency targets.
7. **Define error and conflict handling:** which source wins, when to retry, when to quarantine records, when human intervention is needed, and how deletion and deprovisioning work.
8. **Verify against the real directory:** check schema, bind account permissions, DN rename behavior, change-detection support, multi-valued attributes, and search size limits.

A decisive question is: **"If LDAP and the HRIS currently hold two different values for department, which system is allowed to automatically overwrite the other?"** If you cannot answer this yet, you do not have enough basis to enable automatic synchronization for that attribute.

## 6. Choosing a Correlation Key: DN Is Not an Immutable Business ID

LDAP stores entries by **Distinguished Name (DN)**, for example:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
employeeNumber: HR-00421
mail: an.nguyen@example.org
```

In this example, the DN locates the entry in the tree; `uid` is part of the RDN, and `employeeNumber` is the HR linkage code. If the user changes their username or moves from `ou=people` to `ou=alumni`, **the DN changes** even though the person has not changed. If the email changes, `mail` can no longer serve as the old correlation key either.

A sound design typically requires a **stable identifier managed by the source system**, such as an immutable HRIS employee ID or an identity ID issued by IAM. Before using `employeeNumber` as the correlation key, verify its completeness, uniqueness, potential for reuse, and organizational change policy; LDAP schema does not automatically guarantee global uniqueness for every attribute.

Some directories provide internal IDs such as `entryUUID` (depending on the LDAP server) or `objectGUID` (Active Directory). These can be useful for tracking entries, but you must verify support, read permissions, and ID lifecycle during entry moves, deletions, or recreations. Do not assume their attribute names or formats are universal across all LDAP servers.

**Rule of thumb:** the cross-system person/account correlation key must be business-stable; the DN is the entry's current address. Store the association between both values and handle rename/move events explicitly.

## 7. Designing Access Boundaries with Spring Data LDAP

Suppose the Java application is a **read-only consumer** of LDAP, while IAM holds account provisioning permissions. We map entries to Java objects using ODM and restrict application-layer operations to reading/querying.

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {"inetOrgPerson"})
public class DirectoryAccount {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    @Attribute(name = "mail")
    private String email;

    public DirectoryAccount() {}

    public Name getDn() { return dn; }
    public String getUsername() { return username; }
    public String getEmployeeNumber() { return employeeNumber; }
    public String getEmail() { return email; }
}
```

Example using a repository for lookup:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryAccountRepository
        extends LdapRepository<DirectoryAccount> {
    List<DirectoryAccount> findByEmployeeNumber(String employeeNumber);
}
```

`findByEmployeeNumber(...)` helps the application look up entries by a mapped LDAP attribute. Even when the method returns one or more results, the application must verify **uniqueness** before accepting it as a single deterministic account; never grab the first element and ignore duplicate records.

When you need to specify the search scope explicitly, you can use `LdapTemplate` with the LDAP filter builder:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class AccountDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public AccountDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryAccount> findByEmployeeNumber(String hrId) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("employeeNumber").is(hrId);
        return ldapTemplate.find(ldapQuery, DirectoryAccount.class);
    }
}
```

Assuming `LdapContextSource` is configured with base DN `dc=example,dc=org`, `ou=people` is the branch relative to that base; the actual directory must support the attributes and object classes used. `LdapQueryBuilder` properly escapes filter values, avoiding dangerous string concatenation such as `"(employeeNumber=" + hrId + ")"`. If you need to construct a DN, use `LdapNameBuilder` instead of concatenating raw input strings.

**Do not treat extending `LdapRepository` as an access control barrier:** the interface still exposes write methods like `save` or `delete`. In a read-only architecture, the service layer should expose only lookup operations, avoid calling write methods, and use a **read-only LDAP bind account**. Directory permissions are the final line of defense. In deployment, configure connections protected by LDAPS/StartTLS with server certificate validation.

If a system is designated as an **LDAP writer**, isolate it into a provisioning service responsible for applying changes. In that case, decide in advance how `LdapTemplate.bind(...)`/creation, `modifyAttributes(...)`/attribute updates, `rename(...)`/DN changes, and `unbind(...)`/deletion work, as well as how the repository detects new entries. These are LDAP operations governed by schema and ACLs; do not treat them like simple SQL `INSERT`/`UPDATE` statements.

## 8. The Sync Contract Must Define State, Conflicts, and Deletions

Suppose the rule is that **HRIS is authoritative for departments**, **IAM is authoritative for `uid` and access provisioning**, and LDAP stores the provisioned state. A sufficiently clear sync contract might specify:

| Scenario | Decision | Expected Action |
|---|---|---|
| HRIS changes department | HRIS wins for the department attribute | IAM transforms, updates LDAP, and records the applied version |
| Application edits display name locally | Only changes local data if the application owns that field | Do not write `cn` back to LDAP |
| LDAP has a different department from HRIS | Drift in the LDAP replica | Log diagnostics, reconcile, and reapply the source value per policy |
| Two employees point to the same correlation key | Cannot identify a unique account | Quarantine records, raise a data error; do not update blindly |
| `uid` or OU changes | IAM manages entry naming/location | Perform controlled DN rename and update necessary links or references |
| Employee leaves the company | HRIS determines status; IAM determines revocation method | Disable/revoke access according to directory type, retention, and audit policies |
| Record missing from incremental sync batch | Insufficient evidence of deletion at source | Reconcile again; delete only when a delete event or sufficient proof exists |

In particular, **"deleted at source,"** **"not found in search results,"** **"account disabled,"** and **"LDAP entry deleted"** are four distinct events. An LDAP search may omit an entry due to search base, ACL permissions, or search size limits; therefore, never turn a single missed search result into a delete command. Account locking mechanisms also depend on the directory/schema; there is no single universal `disabled` attribute across all LDAP servers.

For LDAP groups, membership is typically represented by a multi-valued attribute such as `member` or `uniqueMember` on the group entry (depending on the object class). When syncing groups from IAM, distinguish between **replacing the entire member set** and **adding/removing a single member**; partial replicas or concurrent updates can silently drop valid members.

## 9. Choosing a Sync Mechanism Based on Latency Requirements

Only after determining sources and directions should you choose the data transport mechanism:

| Mechanism | Best Suited When | Risks and Compensations |
|---|---|---|
| Event-driven from source | Fast updates needed when HRIS/IAM changes occur | Events can arrive late, be lost, or duplicate; requires retries and reconciliation |
| Scheduled / polling | Source does not emit events or latency is acceptable | Needs safe checkpoints, pagination, and deletion detection |
| Full sync / reconciliation | Initial load or periodic drift repair | Resource-intensive; must distinguish read failures from true deletions |
| Directory delta | LDAP server provides a suitable change log, sync control, or change API | Support and semantics are server-dependent; must handle lost checkpoints |

Some directories provide `modifyTimestamp` and proprietary change-sync mechanisms. **Relying solely on last-modified timestamps is usually insufficient** to guarantee zero missed changes: clock skew, search limits, identical timestamps, and entry deletions/moves can all cause gaps. Never assume every LDAP server has a changelog or supports the same LDAP Sync control. Inspect your server's actual capabilities before selecting a checkpointing and reconciliation strategy.

**LDAP replication** (copying data between directory servers) is also distinct from **business synchronization** across HRIS, IAM, LDAP, and applications. Replication keeps data consistent within the directory infrastructure; it does not resolve who is authoritative for departments or how conflicts between HRIS and IAM are handled.

### Example Unidirectional Sync Workflow from Source to LDAP

Process-level description, not runnable API code:

```text
1. Receive change record from HRIS/IAM with sourceId and version.
2. Verify field ownership; validate data and LDAP schema mapping.
3. Look up entry using the agreed correlation key; detect 0/1/n results.
4. If absent and provisioning is allowed: create entry with a valid DN.
5. If present: update only attributes owned by this source.
6. If uid/OU changes are needed: perform rename/move according to policy.
7. If terminated or deleted at source: apply access revocation policy.
8. Record outcome, errors, and version/checkpoint; acknowledge completion only after successful write.
9. Run periodic full reconciliation to detect and repair drift.
```

Steps must be **idempotent**: replaying the same event must not create duplicate accounts or duplicate group members. When updating multiple entries, do not assume multi-entry ACID transactions like an RDBMS; persist progress, use bounded retries, and implement compensating workflows for partial successes.

## 10. Testing the Source and Sync Direction Design

Before allowing an automated flow to write to production LDAP, prepare a test directory with matching schema/ACLs and verify:

1. **Correct source:** update department at the authoritative source and confirm the target receives it; unauthorized edits on the replica do not write back to the source.
2. **Identity:** change email, `uid`, or OU, ensuring the same person remains matched without creating duplicate accounts.
3. **Create and update:** appropriate object classes, MUST/MAY attributes, single-valued/multi-valued attributes, RDN, and base DN.
4. **Conflicts:** two systems editing the same field, out-of-order events, duplicate deliveries, and replayed stale events.
5. **Deprovisioning:** employee termination, group revocation, temporary search misses—ensuring no accidental deletions.
6. **Resilience:** unreachable directory, search size limits, mid-flight disconnects, and skewed checkpoints.
7. **Security:** LDAPS/StartTLS certificates, least-privilege bind accounts, sensitive data, special characters in LDAP filters/DNs, and write auditing.

A sync system should not merely achieve "eventual matching data"; it must also answer: **where did this data come from, who is permitted to change it, which updates were skipped, and can we trace why?** Alongside technical logs, monitor processed record counts, latency, conflict counts, retry counts, schema/ACL errors, and quarantined accounts.

## 11. Design Exercise

A system consists of an HRIS managing employee profiles, IAM provisioning LDAP accounts, and an application using Spring Data LDAP to read users/groups. An employee changes departments, while at the same time an application administrator edits the department directly in the application UI. Later, the account is moved from `ou=people` to `ou=alumni`.

Answer for yourself:

1. Which source has authority over the department, and which source decides the OU/account status?
2. Should the application write directly to LDAP or submit a request to the authoritative system?
3. Which key preserves the user linkage when the DN changes? What properties must that key guarantee?
4. If a single LDAP search does not return the entry, is that sufficient grounds to delete the account from the application?
5. What must the ownership matrix and sync logs record to verify that the flow is working properly?

**Reference Hints:** In the example design, HRIS owns the department, IAM is responsible for provisioning and OU transition policy, and the application only reads LDAP. The correlation key should be a stable business identifier with verified uniqueness; never rely solely on DN or email. A missing entry in a search must be verified against base DN, ACLs, and sync state before deciding to disable/delete the replica.

**Key Takeaway:** With Spring Data LDAP, before writing a repository, `LdapTemplate`, or CRUD flow, agree on **who owns which data, which direction data flows, and what happens when two places disagree**. LDAP is a directory of entries governed by DNs, `objectClass`, and schema; the convenience of Java mapping does not replace decisions on data ownership, write permissions, security, and sync testing.
