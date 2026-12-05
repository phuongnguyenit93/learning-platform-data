# Limitations of Server-Side Automatic Reference Updates

## Lesson Objectives

In **SPRING_DATA_LDAP**, a Java application interacts with a directory via **LdapTemplate** or **Spring Data LDAP repositories**, mapping hierarchical entries to Java objects based on **DN**, **objectClass**, and schema. When renaming an entry or moving it to another OU, **the entry's DN changes**. If that entry is referenced by groups, managers, applications, or external systems using the old DN, what happens to those references?

Some LDAP servers provide **referential integrity**: when an entry is renamed, moved, or deleted, the server can automatically update or delete certain attributes referencing the old DN. However, **this automatic update capability depends on the product, attribute type, plugin/overlay configuration, naming context, ACLs, replication, and timing of observation**. The LDAP protocol does not guarantee that *every DN-like string across every system* will be updated automatically.

This lesson belongs to the **Rename and Move** chapter and directly explains **the limitations of server-side automatic reference updates**, along with how a Spring Data LDAP application verifies, reconciles, or manually repairs references outside automatic coverage.

After this lesson, you will be able to:

- Distinguish **Modify DN (rename/move)** from **Modify attribute** and from updating *reference attributes*.
- Explain why changing a DN does not automatically update **member**, **uniqueMember**, **manager**, **seeAlso**, **owner**, custom fields, or foreign keys in other systems.
- Compare **OpenLDAP refint overlay**, **Red Hat/389 Directory Server Referential Integrity plugin**, and **AD DS linked attributes**.
- Identify limits around **naming contexts**, reference search scope, **DN syntax** attributes, update/replication lag, and groups with mandatory values.
- Use **LdapTemplate.rename(Name, Name)** with relative DNs; re-read the entry and inspect group memberships after a move.
- Know when **application-side reconciliation** is needed, avoiding modifying a reference twice when the server already updated it.
- Design a migration/reconciliation plan with idempotency, auditing, ACLs, and integration tests on the actual target directory.

## 1. Scenario: Moving a User While the Group Still References the Old DN

Example directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── ou=employees
│   │   └── uid=an
│   └── ou=alumni
└── ou=groups
    └── cn=backend
~~~

Before moving An:

~~~ldif
dn: uid=an,ou=employees,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org

dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

A **Modify DN** operation moves An to:

~~~text
uid=an,ou=alumni,ou=people,dc=example,dc=org
~~~

**Two separate states must be verified:**

1. An's entry exists at the new DN and no longer exists at the old DN — the outcome of the rename/move operation.
2. The **member** attribute of group `backend` contains the new DN instead of the old DN — the outcome of a reference maintenance mechanism, **if supported and properly configured on the server**.

A server without automatic updates may allow the rename to succeed while keeping:

~~~ldif
member: uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

In that case the group contains a **dangling reference**: a DN value pointing to an entry that was renamed or moved away from its old location.

~~~mermaid
flowchart TD
    A["LDAP Modify DN: oldDn → newDn"] --> B["Entry moves to newDn"]
    B --> C{"Does server maintain this reference type?"}
    C -->|Yes and in scope| D["Update configured member/attributes"]
    C -->|No or out of scope| E["Old DN may remain in referencing places"]
    D --> F["Application re-verifies"]
    E --> F
    F --> G{"Actual state as expected?"}
    G -->|Yes| H["Complete and refresh cache"]
    G -->|No| I["Reconcile / conditional repair / alert"]
~~~

**Key takeaway:** "LDAP rename returned success" confirms a protocol operation was accepted by the server; **it is not proof that all membership lists, references, or application caches are synchronized**.

## 2. Three Distinct Concepts: Location, Reference, and User Identity

| Concept | Example | Nature | Impact after rename/move |
| --- | --- | --- | --- |
| **Entry DN** | uid=an,ou=employees,ou=people,dc=example,dc=org | Distinguished name in the LDAP tree | **Changes** per new location/RDN |
| **RDN** | uid=an | Entry name within its parent scope | May stay the same on OU move, or change on rename |
| **DN reference attribute** | member: uid=an,... | Value inside **another** entry pointing to a DN | Only auto-updated when supported/configured |
| **Login name** | uid: an | Business/authentication attribute | Does not necessarily change on move; not a DN |
| **Server-managed ID** | entryUUID / objectGUID | Server-managed identifier, product-dependent | May stay constant across in-directory renames; must verify |
| **External reference data** | SQL user.ldap_dn, Redis key, message | Copy/key in another application | LDAP server **cannot fix it automatically** |

### 2.1. RDN and DN Are Not Login Names

An entry can have DN **cn=An Tran,ou=people,...** while holding **uid: an** or **userPrincipalName: an@corp.example.org**. In Active Directory, **sAMAccountName**, **userPrincipalName**, and **distinguishedName** are distinct pieces of data.

If a user moves OUs while keeping their `uid`, logging in by `uid` may continue working **if the search base/authentication policy still covers it**, whereas caches storing the old DN may break. Do not infer that "move user" means "change username" or "update every reference."

### 2.2. Not Every DN-Like String Is a DN Attribute

A standard attribute like **member** on **groupOfNames** normally has DN syntax. A custom attribute **legacyMemberText** might be a **Directory String** containing characters that look like a DN. The server does not necessarily treat it as a reference even if visually it resembles **uid=an,...**.

Similarly, **memberUid** in some **posixGroup** schemas stores usernames (typically plain strings), **not full DNs**. Moving a user to another OU does not mean `memberUid` changes; changing `uid` is a separate matter. A DN-based refint mechanism cannot fix arbitrary non-DN-syntax data.

## 3. LDAP Modify DN Does Not Mandate Auto-Fixing All References

**RFC 4511** defines the **Modify DN operation** to rename an RDN or move an entry to a new location when permitted by the server and naming context. The request contains **entry**, **newRDN**, **deleteOldRDN**, and **newSuperior** (when changing parent). It is **not** an LDAP Modify request across all related entries.

A rename operation may change:

~~~text
Old: cn=An Tran,ou=employees,dc=example,dc=org
New: cn=An Nguyen,ou=employees,dc=example,dc=org
~~~

A move operation may change:

~~~text
Old: uid=an,ou=employees,dc=example,dc=org
New: uid=an,ou=alumni,dc=example,dc=org
~~~

Separate questions remain:

- Does it update **member**, **uniqueMember**, **manager**, **owner**, **seeAlso**?
- Does it handle **child** entries when renaming a parent OU the way the application expects?
- Does it update DNs in groups located in **another backend**, on **another server**, or in **another domain/naming context**?
- Does it fix **LDAP URLs**, custom strings, dynamic group conditions, or DNs stored in application databases?
- Does it update immediately before the response or via a queue/post-operation plugin, causing clients to temporarily observe stale values?

**The RFC for Modify DN does not mandate "yes" to any of those questions.** Those are directory implementation and operational configuration features.

### 3.1. Entry DN Change and Reference Updates Can Happen at Different Times

~~~mermaid
sequenceDiagram
    participant App as Spring service
    participant Server as LDAP server
    participant Plugin as Referential integrity
    participant Reader as Another client
    App->>Server: Modify DN old → new
    Server->>Server: Change entry location/name
    Server-->>App: success
    opt Server uses post-operation reference updates
        Plugin->>Server: Find and update reference attrs
        Reader->>Server: Read member before updates finish
        Server-->>Reader: May observe old DN
    end
    App->>Server: Inspect member after rename
    Server-->>App: Actual member values
~~~

This diagram shows **one possible implementation using post-operation updates**; it does not assert every server replies before fixing references. Some products/configs update synchronously, while others allow delays; replication can also introduce lag across nodes. **Exact timing must be verified on the target server.**

## 4. Referential Integrity Across Directory Servers

| Directory | Relevant mechanism | Limits to verify |
| --- | --- | --- |
| **OpenLDAP slapd** | **slapo-refint overlay** if enabled and configured | Watches only configured DN-valued attributes and backends/scopes; does not protect non-LDAP data |
| **Red Hat / 389 Directory Server** | **Referential Integrity plugin** | May be disabled; attributes, scope, update timing, and replication depend on config |
| **Active Directory Domain Services (AD DS)** | **linked attributes** and object link maintenance, e.g., **member** | Covers only links supported by the AD model; does not cover custom strings, app DBs, or external LDAPs |
| **Other LDAP directories** | Vendor-specific policy or no refint | Check product docs and integration tests; do not infer from Modify DN |

Never take successful behavior on one test server as proof that another production server updates identically. Even within **the same product**, toggling an overlay, changing the attribute list, or using a different replication topology can change the outcome.

## 5. OpenLDAP: slapo-refint Is Not Automatically Enabled Everywhere

OpenLDAP provides the **Referential Integrity Overlay** to manage designated DN-containing attributes. When an entry undergoes **modrdn/rename** or **delete**, the overlay can search for references to that DN and update or remove the corresponding values.

An illustrative configuration using **slapd.conf** syntax (to *demonstrate the concept*, not a command to paste into production):

~~~text
# Server-side config example; does not go in application.yml.
overlay refint
refint_attributes member manager owner seeAlso
refint_nothing "cn=refint-placeholder,ou=system,dc=example,dc=org"
~~~

**Important configuration notes:**

1. **refint_attributes** lists *explicitly* the attributes the overlay handles; it does not automatically cover every attribute. Those attributes must have an appropriate **distinguishedName syntax**.
2. **member** on `groupOfNames` can match a user being moved, whereas a string-typed **legacyMemberText** will not be updated just because it looks like a DN. **uniqueMember** on `groupOfUniqueNames` uses **Name And Optional UID** syntax, not plain **distinguishedName** syntax: do not add it to OpenLDAP's `refint_attributes` without checking support and syntax requirements in your specific version.
3. **refint_nothing** can supply a replacement DN when deleting the last reference would violate schema, such as **`groupOfNames` requiring at least one member**. This is a **placeholder with business/security implications**—never use a privileged principal or arbitrary DN without approval.
4. This example is for reading comprehension only. On OpenLDAP using **cn=config** and real backends, administrators must place and configure the overlay properly with appropriate permissions and replication policies.
5. Changes generated by the overlay have replication specifics: per **slapo-refint(5)** documentation, overlay modifications are not automatically propagated like normal client operations in all topologies, so appropriate policies must be configured on replicas/consumers. **Never assume enabling the overlay on one provider keeps the whole cluster consistent.**

### 5.1. Example with member During Rename

Before:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

After moving An to the **alumni** branch, **if refint is enabled and `member` is within its managed scope**, expected value:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=alumni,ou=people,dc=example,dc=org
~~~

If the overlay is **disabled**, **member** may keep the old DN. If An is being deleted rather than renamed, the overlay may delete the **member** value. If An was the **last** member, **groupOfNames** enforces **MUST member**, requiring a **refint_nothing** policy—never assume an empty group is valid.

### 5.2. Indexing and Update Overhead

The overlay must search for entries holding the old DN in managed attributes. If those attributes lack proper indexes, or if there are huge numbers of groups/references, **rename/delete can become an expensive operation**. Choose indexes based on workload with administrator involvement; indexes speed up lookups at the cost of storage and write overhead.

**Automatic reference updates are not free.** Measure rename latency, number of updated entries, backend load, and replication time, especially when moving or deleting an OU with many entries.

## 6. Red Hat / 389 Directory Server: Plugin with Its Own Configuration

Red Hat Directory Server, built on the 389 Directory Server ecosystem, includes a **Referential Integrity plugin**. When enabled, the plugin can maintain reference attributes such as **member**, **uniqueMember**, **owner**, and **seeAlso** when entries are renamed/moved/deleted, per version and configured attribute list.

Items to verify on the target server:

| Configuration item | Operational question |
| --- | --- |
| **Is the plugin enabled?** | Do dev/staging/prod environments share the same config? |
| **Attribute list** | Only `member`, or also `uniqueMember`, `manager`, or custom DN attributes? |
| **Entry scope and update scope** | Does the plugin observe the renamed entry and search groups in relevant OUs? |
| **Update delay / schedule** | Is each reference updated synchronously or can intermediate states appear? |
| **Replication topology** | Are there multiple suppliers; on which nodes is the plugin enabled and configured? |
| **Indexes and load** | Are reference attributes properly indexed; do move operations spike in latency? |
| **ACLs and plugin operation** | Can the plugin perform internal modifications, and are errors logged/monitored? |

A notable difference from assuming "rename returned success means everything is done": Red Hat documentation describes **post-operation referential integrity** and an **update delay** option. This means a system can observe **the entry at its new DN while some references have not switched yet**, depending on config. In multi-supplier environments, plugin/replication policies must be deployed consistently.

**Never copy OpenLDAP syntax** such as **overlay refint** into Red Hat Directory Server: this plugin has its own administration, options, and semantics. Inspect configuration via admin tools for your exact version rather than guessing from similar feature names.

## 7. Active Directory: Linked Attributes Do Not Cover Every Reference

In **Active Directory Domain Services (AD DS)**, a group's **member** attribute is a **linked reference** to user/group/contact objects. Microsoft documents that when a member object is renamed or moved, AD DS **automatically maintains the DN displayed in `member`**.

Example:

~~~text
User before move:
  CN=An Tran,OU=Employees,DC=corp,DC=example,DC=org

User after move:
  CN=An Tran,OU=Alumni,DC=corp,DC=example,DC=org

Group member:
  Old DN -> New DN (per AD DS linked-reference semantics)
~~~

This differs significantly from an LDAP server storing DN values merely as unlinked strings/attributes without refint. However, **linked-object capability is not a universal service fixing every copy of a DN**.

### 7.1. Forward Link and Backlink

| Attribute / concept | Role |
| --- | --- |
| **member** on group | Forward link holding links to member objects |
| **memberOf** on user | Backlink reflecting corresponding group memberships |
| **primaryGroupID** | Separate primary group mechanism in AD; do not assume primary group always appears in `memberOf` like regular groups |
| **manager/directReports** | Other schema-defined AD linked reference attributes, unlike custom text strings |
| **distinguishedName** | Current DN of the object; changes on rename/move |
| **objectGUID** | AD-managed object identifier; does not replace DN across all LDAP APIs |

In AD DS, **memberOf** is normally a computed/maintained backlink from membership relationships, not a multi-valued attribute applications should arbitrarily **REPLACE** to alter memberships. Membership changes are normally performed via **group.member** or supported admin APIs.

**Primary group is an important exception:** never rely solely on **memberOf** to determine an AD user's complete effective group memberships. Beyond `primaryGroupID`, nested groups, group scope, dynamic authorization, and token evaluation each have their own semantics.

### 7.2. Limits That Linked Attributes Do Not Solve

- A **customProfileDn** value stored as a **Directory String** rather than a linked DN attribute.
- Lists of DNs embedded in JSON, LDAP URLs, text descriptions, Java properties, or SQL/Redis caches.
- References in a **standalone LDAP server**, another SaaS application, or asynchronously synced data stores.
- Data in another AD Domain/Forest if the relationship is not modeled as a properly managed AD-supported link.
- Other application-style group memberships, username-based role mappings, or scripts hardcoding old DNs.
- Systems reading from a replica or Global Catalog whose data has not replicated in time for the query.

**Do not blindly edit `group.member` in AD after every move** just to "play it safe": if AD already maintains the link, redundant edits can fail with value-already-exists/does-not-exist errors, race with another actor, or add unnecessary load. The first action must be to **re-read and verify**.

### 7.3. Cross-Domain / Cross-Forest Moves Are Not Ordinary Renames

Moving an object between two OUs in the same naming context is fundamentally different from a **cross-domain move** or **cross-forest migration**. The latter have dedicated policies, tools, permissions, and limits; some cannot be expressed as a simple **LdapTemplate.rename**.

Do not assume `objectGUID`, `objectSID`, DN, ACLs, primary group, account logon name, and all linked references remain unchanged or update automatically after migration. Such cases require an **approved AD migration workflow**, including identity mapping and reconciliation, instead of guessing with `rename`.

## 8. Boundaries of Automatic Updates

The following cases clearly separate **"server can fix"** from **"cannot expect it"**.

| Reference location | Example | Auto-updated on rename? | Condition / action |
| --- | --- | --- | --- |
| **Group DN attribute on same LDAP server** | groupOfNames.member | **Possibly** | Server supports refint/linked attribute, scope, and chosen attribute |
| **DN-valued custom attribute** | schema-defined owner, manager | **Possibly** | Has DN syntax, within refint/linked schema and policy scope |
| **uniqueMember** | groupOfUniqueNames.uniqueMember | **Depends** | Name And Optional UID syntax; check specific product/plugin |
| **posixGroup.memberUid** | memberUid: an | **Do not expect from DN change** | Stores username rather than DN; handle when login identifier changes |
| **Custom text attribute** | description: uid=an,... | **No** via standard DN mechanisms | Application manages string data |
| **LDAP URL or filter string** | ldap:///ou=employees,... | **No** | Update configs/URLs/filters via dedicated rules |
| **Dynamic groups** | memberURL with LDAP filter | **Does not imply** URL rewrite | Membership is filter-computed; re-test results after move |
| **Groups in another backend/naming context** | member pointing to another suffix | **Not guaranteed** | Check scope, federation, referrals, backends, and replication |
| **SQL/Redis/search index** | user.ldap_dn | **No** | Application events, outbox, reconciliation |
| **Non-LDAP authorization/app configs** | Policy containing old DN | **Not guaranteed** | Update in the system owning that policy |
| **Client caches holding DN** | Session storing oldDn | **No** | Invalidate/refresh via stable ID or directory event |
| **Entries unreadable by account** | ACL-protected branch | **Unobservable** via that account | Verify using an authorized test/admin account |

### 8.1. Renaming an OU Containing Child Entries

Example:

~~~text
Before:
  ou=employees,dc=example,dc=org
  uid=an,ou=employees,dc=example,dc=org
  uid=binh,ou=employees,dc=example,dc=org

After:
  ou=staff,dc=example,dc=org
  uid=an,ou=staff,dc=example,dc=org
  uid=binh,ou=staff,dc=example,dc=org
~~~

**Every child entry's DN path also changes** when an ancestor is renamed. Whether the server automatically updates **all references pointing to descendants** is a separate question, depending on how the plugin/overlay tracks subtree renames and configured scope. A plugin that only handles events for the parent OU's DN may not process every descendant DN string as you expect.

**Integration tests must cover both ancestor and descendant DNs**, not just the parent OU entry. On some directories, renaming an entry with children is restricted or requires special business steps.

### 8.2. Entry Deletion and Mandatory member Constraints

If a `groupOfNames` group has only one **member**, deleting that user and removing the reference can leave the group with zero **member** values — violating the **groupOfNames** objectClass. Therefore, some servers/plugins substitute a placeholder or reject the operation.

Never treat a placeholder as a "harmless member" by default. If a placeholder DN points to a privileged account, it could unintentionally grant access; if it points to no real entry, application/group sync logic may misbehave. Designs must be approved by **directory administrators and IAM owners**.

### 8.3. Repeating Operations Can Cause Races

Suppose a rename succeeds, the server updates `group.member` automatically, and the application then tries:

~~~text
REMOVE_ATTRIBUTE member=oldDn
ADD_ATTRIBUTE    member=newDn
~~~

If `oldDn` was already removed by the server, removing it may fail with **noSuchAttribute (16)**; if `newDn` is already present, adding it may fail with **attributeOrValueExists (20)**. More importantly, another client could modify membership while you are checking.

**Therefore, never blindly run "fix all references again."** Follow an **observe → compare → conditionally repair if needed → re-read** strategy, keeping an operation log and stopping on inconsistent data.

## 9. Identifying and Verifying Whether the Server Auto-Fixes References

A practical checklist for development and ops teams:

1. **Identify the server**: OpenLDAP, AD DS, 389 DS, or another LDAP product, including version and backend.
2. **List all reference attributes** actually used: `member`, `uniqueMember`, `manager`, `owner`, `seeAlso`, custom attributes, caches, and non-LDAP stores.
3. **Check schema**: does the attribute use DN syntax, NameAndOptionalUID, or Directory String? Use matching comparison/resolution logic.
4. **Verify the mechanism**: is the overlay/plugin enabled, does AD have true linked attributes, and what are the attribute list and scope?
5. **Find directory limits**: which naming context can be renamed, are cross-parent moves supported, and are there referrals/other backends?
6. **Check accounts/ACLs**: does the service account have permissions to rename, read groups, and verify results? Does the server plugin have internal modification rights?
7. **Verify replication**: how long before other nodes see the new DN/reference? Never query a lagging replica right away and conclude refint is broken.
8. **Use deliberate fixtures**: a user in two groups, nested groups, `manager`, `memberUid`, a custom string, and an app cache.
9. **Measure performance**: count of modified references, rename duration, sync time, error rate, and search load.
10. **Define ownership**: what the server owns vs. what the app must update; never let both blindly write the same reference without coordination.

**Testing on the exact target directory** is vital: an OpenLDAP test instance without refint enabled does not reflect AD DS linked attributes; an AD dev domain does not prove every custom attribute on production LDAP will update.

## 10. Spring Boot Example: Calling Modify DN Without Assuming Group Auto-Updates

The following examples use Java 17+, Spring Boot with Spring LDAP, and a test directory:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**Preconditions:** The LDAP server has **ou=people**, two branches **ou=employees** and **ou=alumni**, and **ou=groups**. The service account has rename permissions in both branches and read access to relevant groups. The JVM verifies the certificate chain and hostname SAN; never disable TLS validation.

DNs used in Spring LDAP:

~~~text
ContextSource base:
  dc=example,dc=org

Relative old DN:
  uid=an,ou=employees,ou=people

Relative new DN:
  uid=an,ou=alumni,ou=people

Full DN used in group.member:
  uid=an,ou=alumni,ou=people,dc=example,dc=org
~~~

**Do not append the base suffix again when passing DNs to a template already configured with a base**; meanwhile **member** stores the user's full DN. Those are two different contexts.

### 10.1. Changing DN with LdapTemplate.rename

~~~java
package org.example.directory;

import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryMoveService {
    private final LdapTemplate ldapTemplate;

    public DirectoryMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveKnownUidFromEmployeesToAlumni(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        // Explicit assumption: every user handled by this API has a uid RDN
        // and resides directly under ou=employees.
        Name oldDn = LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid)
                .build();
        Name newDn = LdapNameBuilder
                .newInstance("ou=alumni,ou=people")
                .add("uid", uid)
                .build();

        // Preflight: verify this is the intended entry to move.
        String actualUid = ldapTemplate.lookup(
                oldDn,
                new String[]{"uid"},
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("uid") == null) {
                        throw new IllegalStateException("Missing uid");
                    }
                    return (String) attrs.get("uid").get();
                });

        if (!uid.equalsIgnoreCase(actualUid)) {
            throw new IllegalStateException(
                    "Old DN does not contain expected user");
        }

        // Sends LDAP Modify DN; does NOT assume group.member is updated.
        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

**LdapTemplate.rename(Name, Name)** issues an entry rename/move at the directory; it is not "moving a Java object" nor a Spring-driven update of all references. Both **oldDn** and **newDn** in this example are **relative DNs** under the ContextSource base. Keeping the **uid=an** RDN while changing parent is a business choice; this example does not handle entries using **cn** RDNs.

**Only expose this code behind an authorized endpoint**: callers must never supply arbitrary target DNs to move users into sensitive OUs. Derive targets from a business-policy allowlist. Preflight is only an initial check; another client can still rename/move the entry before the call reaches the server.

### 10.2. When Username Differs from RDN or Entry Is in Nested OUs

If the directory contains:

~~~ldif
dn: cn=An Tran,ou=employees,ou=people,dc=example,dc=org
uid: an
cn: An Tran
~~~

constructing **uid=an,ou=employees,...** directly is wrong. You must **search by uid**, check **0/1/many results**, retrieve the **actual DN** via **ContextMapper/DirContextOperations.getDn()**, and then construct the new DN per approved RDN-preserving or RDN-changing rules.

~~~java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<Name> actualDns = ldapTemplate.search(
        query().base("ou=employees,ou=people")
               .searchScope(SearchScope.SUBTREE)
               .attributes("uid")
               .countLimit(10)
               .timeLimit(2000)
               .where("objectClass").is("inetOrgPerson")
               .and("uid").is("an"),
        (ContextMapper<Name>) ctx ->
                ((DirContextOperations) ctx).getDn());

if (actualDns.size() != 1) {
    throw new IllegalStateException(
            "Unable to resolve unique user DN");
}

Name oldRelativeDn = actualDns.get(0);
// oldRelativeDn is the actual DN; building the new DN must follow
// governed naming policy rather than guessing from username alone.
~~~

This snippet illustrates **identity resolution**. In real applications, **size/time limit, partial result, and referral** errors must be handled separately; if a query is truncated, never claim **uniqueness** just because the partial list has one entry.

### 10.3. Spring Data LDAP Repository After Rename

Repositories map DNs via **@Id** of type **javax.naming.Name**, not by username:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }
    public String getSn() { return sn; }
    public void setSn(String sn) { this.sn = sn; }
}
~~~

~~~java
package org.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

After renaming, searching again via **findByUid("an")** works if the repository scope covers the new branch, and **getDn()** reflects the new DN. **findById(oldDn)** does not automatically redirect to **findById(newDn)**.

Do not use **repository.save(entity)** as a "rename and auto-update group references" command. ODM behavior when changing `@Id` or recomputing a new DN depends on mapping and version, and may involve unbind/bind instead of a simple Modify DN. For explicit DN changes, actively use **LdapTemplate.rename** or a supported Modify DN API, and reconcile references as a distinct step.

## 11. Checking References Before and After a Move

The application should not guess whether the server has refint; it can **take a snapshot of groups referencing the old DN before renaming**, then inspect them after execution.

### 11.1. Finding Groups Holding a Specific member DN

~~~java
package org.example.directory;

import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class GroupReferenceFinder {
    private final LdapTemplate ldapTemplate;

    public GroupReferenceFinder(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Name> findGroupDnsReferencing(String fullMemberDn) {
        if (fullMemberDn == null || fullMemberDn.isBlank()) {
            throw new IllegalArgumentException("Invalid DN");
        }

        return ldapTemplate.search(
            query()
                .base("ou=groups")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .countLimit(500)
                .timeLimit(2000)
                .where("objectClass").is("groupOfNames")
                .and("member").is(fullMemberDn),
            (ContextMapper<Name>) ctx ->
                    ((DirContextOperations) ctx).getDn());
    }
}
~~~

**Filter `(member=fullDn)`** uses the LDAP matching rule for the **member** attribute; special characters in the value are escaped by the query builder per filter syntax. Never construct filters with `"(member=" + requestDn + ")"`.

Important conditions:

- **fullMemberDn** is the **full DN**, not the relative DN used by `LdapTemplate` as a search base.
- **Attributes("cn")** is only needed for mapping convenience; the adapter's **getDn()** obtains the group DN per ContextSource conventions.
- **500 results and 2,000 ms** are illustrative limits only. Never claim to have found all groups if the server enforces size/time limits or truncates results; use paging or an appropriate scan strategy.
- **ACLs** may hide groups outside the service account's read permissions. "Found zero references" does not prove "zero references exist in the entire directory."
- A group might use **uniqueMember**, a custom schema, or another attribute. This method only checks **groupOfNames.member** under **ou=groups**.

### 11.2. Pre/Post-Check Is Not a Multi-Entry Transaction

Workflow:

~~~text
Before:
  expectedGroups = search member=oldFullDn

Rename:
  ldapTemplate.rename(oldRelativeDn, newRelativeDn)

After (accounting for lag/replication):
  staleGroups = search member=oldFullDn
  updatedGroups = search member=newFullDn

Reconcile each expectedGroup:
  - has newDn reference, no oldDn → meets expectation
  - still has oldDn → check refint/repair policy
  - missing both → membership lost or query/ACL issue
  - has both → conflicting state; do not repair blindly
~~~

To make this thorough, persist **operationId, oldDn, newDn, expectedGroups, directoryAlias, and observed state** in a journal if the workflow spans time or needs crash recovery. For asynchronous plugins, use **bounded retries/backoff** before concluding an update is missing; never wait indefinitely or edit groups concurrently while a server plugin is modifying the same data without coordination.

### 11.3. Storing Full DNs for References

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldFullDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("ou", "employees")
        .add("uid", "an")
        .build();

Name newFullDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("ou", "alumni")
        .add("uid", "an")
        .build();
~~~

**Name** handles DN syntax (including characters needing escaping) instead of uncontrolled string concatenation. If an entry uses a **cn** RDN, this snippet no longer applies; build from the **actual DN** and naming policy. Comparing DNs in Java should use **LdapName/Rdn** where suitable, though **actual matching rules remain server-determined**.

## 12. When the Server Does Not Auto-Update: Conditional Manual Repair

An application may own `groupOfNames` groups on a test OpenLDAP server with refint disabled. For a given group, the policy is:

1. Read the current **member** attribute.
2. If `oldDN` is present and `newDN` is absent, issue **REMOVE oldDN + ADD newDN** in **one LDAP Modify request** for that group.
3. If `oldDN` is absent and `newDN` is present, treat the operation as verified **already complete** and perform no extra write.
4. If both are present, neither is present, or `member` cannot be read, **do not blindly overwrite**.
5. Re-read to verify state after Modify; handle races and network errors.

Illustrative single-group example (do not apply directly to AD linked members):

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class GroupMemberRepairService {
    private final LdapTemplate ldapTemplate;

    public GroupMemberRepairService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public enum Result { ALREADY_UPDATED, REPAIRED, CONFLICT }

    public Result replaceMemberIfStillStale(
            Name groupRelativeDn,
            Name oldFullDn,
            Name newFullDn) {

        // groupRelativeDn is built by the service from an OU/groups allowlist;
        // never accept arbitrary DNs from HTTP requests.
        DirContextOperations group =
                ldapTemplate.lookupContext(groupRelativeDn);

        String[] values = group.getStringAttributes("member");
        if (values == null || values.length == 0) {
            return Result.CONFLICT; // or attribute is restricted by ACL
        }

        String oldValueOnServer =
                findMatchingDn(values, oldFullDn);
        String newValueOnServer =
                findMatchingDn(values, newFullDn);

        if (oldValueOnServer == null && newValueOnServer != null) {
            return Result.ALREADY_UPDATED;
        }
        if (oldValueOnServer == null || newValueOnServer != null) {
            return Result.CONFLICT;
        }

        // Single-entry LDAP Modify containing two modifications;
        // errors/noSuchAttribute can still happen on concurrent edits.
        ModificationItem[] changes = {
            new ModificationItem(
                    DirContext.ADD_ATTRIBUTE,
                    new BasicAttribute("member", newFullDn.toString())),
            new ModificationItem(
                    DirContext.REMOVE_ATTRIBUTE,
                    new BasicAttribute("member", oldValueOnServer))
        };
        ldapTemplate.modifyAttributes(groupRelativeDn, changes);

        // Production: re-read the group afterward and reconcile;
        // if response is lost, transition to OUTCOME_UNKNOWN before retrying.
        return Result.REPAIRED;
    }

    private static String findMatchingDn(
            String[] values, Name expected) {
        for (String value : values) {
            try {
                if (new LdapName(value).equals(expected)) {
                    return value;
                }
            } catch (javax.naming.InvalidNameException e) {
                throw new IllegalStateException(
                        "Group has malformed member DN", e);
            }
        }
        return null;
    }
}
~~~

**Limitations of this manual repair example:**

- **One LDAP Modify operation on one group** executes atomically for that operation, yet repairing **multiple groups does not form a multi-entry atomic transaction**.
- This code applies only to **groupOfNames.member** with fully readable, moderately sized DN lists; in AD, very large groups may require **ranged retrieval** and linked attributes are already server-managed — **never reuse this logic mechanically**.
- **LdapName.equals** is useful for Java syntactic DN comparison, but does not replace server matching rules or solve every server schema quirk.
- Between preflight and LDAP Modify, another client may edit the group; the server may return **noSuchAttribute (16)** or **attributeOrValueExists (20)**. Classify that as a race/outcome needing reconciliation rather than catching and assuming it succeeded.
- If a server/plugin still updates references automatically, this code could **race with the plugin**. Only enable repair inside a scope/method explicitly assigned application-side responsibility.
- Returning **REPAIRED** here means **Modify returned success**, not that all replicas/caches updated; where strict consistency is required, re-read and record a dedicated confirmation state.

In practice, a reconciliation job should track each processed group, enforce bounded retries, and persist durable status records. **Never use a Java `catch(Exception)` to wipe and rewrite the entire `group.member` attribute** as a shortcut past errors.

## 13. Referential Integrity Preserves Relationships, Not Access Policy

A security-critical point: **auto-updating DNs in `group.member` can preserve group permissions**. That is right for referential integrity, yet may be **wrong for organizational policy**.

Example:

~~~text
Before:
  An resides under ou=employees.
  An is a member of cn=production-admins.

Business request:
  Move An to ou=alumni (offboarded).

Server with refint:
  member=oldDn -> member=newDn
  Membership in production-admins remains intact.
~~~

Here the server did **the right thing for referential integrity**, yet business policy may require **revoking privileges**, **disabling the account**, and **removing memberships**. Therefore:

- **Moving OUs** does not inherently mean a user is disabled, stripped of roles, or unable to bind.
- **Automatic refint** does not know which group grants production access versus which is just a mailing list.
- **memberOf** or nested group memberships may still grant access; evaluate effective permissions through the appropriate IAM/AD mechanism.
- **Never disable refint as an indirect way to revoke permissions.** Dangling references are not a trustworthy authorization policy.

An offboarding workflow should execute approved business steps: verify identity, restrict/disable login per directory support, revoke required privileges, adjust groups, move the entry if appropriate, and reconcile non-LDAP sessions/tokens. If a multi-system workflow fails mid-way, persist state and recovery logic; never treat a lone rename as complete offboarding.

### 13.1. Correct Data Does Not Mean Correct Policy

| Observation | Technical assessment | Business question |
| --- | --- | --- |
| `Group.member` updated from old DN to new DN | Reference is unbroken | Should the user still belong to that group? |
| `Group.member` still holds old DN | Reference may be stale | Should it be repaired or completely removed? |
| `member` missing after rename | Reference may have been lost | Were legitimate required permissions dropped? |
| `memberOf` updated via linked attributes | AD maintained the backlink | Are there uncounted primary/nested group permissions? |
| Login name unchanged after move | Identity may stay stable | Does the account need disabling or credential rotation? |

**Acceptance criteria must therefore cover both layers:** technical link state and user authorization policy.

## 14. Rename/Move in a Multi-System Workflow

A real system may store DNs in:

~~~text
LDAP:
  cn=backend.member -> uid=an,ou=employees,dc=example,dc=org

Database:
  account.ldap_dn = uid=an,ou=employees,dc=example,dc=org

Cache:
  userDN:an -> uid=an,ou=employees,dc=example,dc=org

External app:
  policy.subjectDn = uid=an,ou=employees,dc=example,dc=org
~~~

**The LDAP server cannot update databases, caches, or external systems.** The application needs an orchestration mechanism:

~~~mermaid
flowchart TD
    A["Approved rename/move request"] --> B["Write journal: operationId, oldDn, newDn"]
    B --> C["Preflight: entry + group refs + ACL"]
    C --> D["LDAP Modify DN"]
    D --> E{"Outcome clearly known?"}
    E -->|Success| F["Inspect LDAP entry and refs"]
    E -->|Lost response| G["OUTCOME_UNKNOWN: read actual LDAP state"]
    G --> F
    F --> H{"Missing/wrong references?"}
    H -->|No| I["Update DB/cache/external links per owner"]
    H -->|Yes| J["Reconcile or conditionally repair"]
    J --> I
    I --> K["Verify policy and mark COMPLETED"]
~~~

### 14.1. What Should the State Journal Store?

Example of an application-managed workflow record:

~~~json
{
  "operationId": "e0e90da6-25a1-4f77-83af-fac0964425c4",
  "kind": "MOVE_DIRECTORY_USER",
  "directoryAlias": "people-primary",
  "oldDnRef": "encrypted-ref:old",
  "newDnRef": "encrypted-ref:new",
  "expectedGroupRefs": ["group-ref-01", "group-ref-02"],
  "status": "LDAP_RENAME_APPLIED",
  "referenceRepair": "RECONCILE_PENDING",
  "externalSync": "PENDING",
  "updatedAt": "2026-11-26T00:00:00Z"
}
~~~

This format is illustrative only; **Spring LDAP does not create a durable journal automatically**. `oldDnRef`/`newDnRef` represent protected data references, avoiding logging raw DNs/PII into public logs. Production deployments need idempotency keys, optimistic versioning/CAS, retry budgets, worker leases, and retention policies.

### 14.2. States to Distinguish

| State | Meaning | Action required |
| --- | --- | --- |
| **PREPARED** | Plan and preflight saved | Send Modify DN |
| **LDAP_RENAME_APPLYING** | Request sent or about to be sent | Wait for response / check actual state |
| **LDAP_RENAME_APPLIED** | Verified entry reached new DN | Check references |
| **OUTCOME_UNKNOWN** | Unknown whether server applied rename | Read old/new DNs and server-managed ID |
| **REFERENCES_RECONCILING** | Checking/adjusting referencing entries | Bounded retries; handle ACL/concurrency |
| **EXTERNAL_SYNC_PENDING** | LDAP is healthy, but DB/cache/other apps are not yet synced | Outbox/events and reconciliation |
| **COMPLETED** | All business invariants verified | Finish and audit |
| **NEEDS_RECONCILIATION** | Conflicting state; automatic fix unsafe | Investigate and apply approved intervention |

Never transition **LDAP_RENAME_APPLIED** to **COMPLETED** if the contract requires group memberships, authorization, and database keys to be updated as well. This is the general principle for **Spring LDAP compensating transactions**: clients can attempt best-effort compensation, yet **no atomic ACID transaction spans LDAP, SQL, and caches**.

### 14.3. When LDAP Rename Returns a Network Error

~~~mermaid
sequenceDiagram
    participant App as Spring service
    participant LDAP as LDAP server
    App->>LDAP: Modify DN oldDn -> newDn
    LDAP->>LDAP: Entry renamed successfully
    LDAP--xApp: Connection lost before response
    Note over App: CommunicationException, outcome unknown
    App->>LDAP: Look up oldDn and newDn once reconnected
    LDAP-->>App: Actual directory state
~~~

Even if `oldDn` is gone and `newDn` exists, **that alone is insufficient** to prove it is the exact entry moved by this request. Reconcile **server-managed object identity**, journal records, and concurrency per policy. If both DNs exist, or neither exists, never automatically re-issue rename or delete.

Never unconditionally retry **LdapTemplate.rename(oldDn, newDn)** after **CommunicationException**: the first attempt may have succeeded, and the repeat attempt could fail with **noSuchObject (32)** or a conflict, misleading the application about state.

### 14.4. Idempotency and Synchronizing Non-LDAP References

A well-designed workflow distinguishes:

- **Same `operationId` invoked again**: do not re-send Modify DN if already confirmed or currently reconciling.
- **Same user, two different move requests**: may compete; use versioning/leases or ownership locks.
- **LDAP server auto-updates groups**: app only verifies, avoiding duplicate repair writes.
- **Application owns custom attributes**: conditionally update and checkpoint per entry.
- **DB/cache**: use outbox/events with idempotency keys, invalidating caches by a more stable identifier than DN whenever possible.
- **Replication lag present**: do not issue a negative verdict right after reading from an unsynchronized replica.

OpenLDAP's **entryUUID** or AD's **objectGUID** can provide stronger identity evidence than a DN string across internal renames, provided readability and stability are verified for your environment; do not assume IDs remain identical across every cross-directory or cross-forest migration.

## 15. Security of Renaming and Automatic Reference Updates

Renaming/moving LDAP entries is sensitive because it can alter **ACL zones, search scopes, applied policies, and group/authorization side effects**.

Principles:

1. **HTTP authentication and authorization** are separate from the LDAP service account's ACLs. Never allow an ordinary caller to move users into **ou=admins**.
2. **Allowlist parent DNs**, naming contexts, and movable entry types; never pass raw DNs from requests directly into **ldapTemplate.rename**.
3. Construct DNs with **LdapNameBuilder/Rdn**; construct filters with **LdapQueryBuilder**. DN escaping differs from filter escaping.
4. Use **LDAPS/StartTLS** with CA and hostname verification; never disable trust validation to bypass Modify DN errors.
5. Grant **rename, group-read, and reference-modify** permissions only to accounts that genuinely need them; membership write rights must normally be tighter than LDAP read rights.
6. Never log bind passwords, tokens, full LDAP attributes, raw DNs containing PII, or unsanitized diagnostic messages.
7. Never let an API arbitrarily edit **member** or **memberOf** to "recover" without an IAM policy enforcing proper permissions.
8. Limit **rate/concurrency** of operations that trigger refint scans across many groups; log metrics without leaking user/group lists.
9. Verify postconditions **do not grant unintended privileges**, especially when moving users into or out of OUs governed by special policies.
10. Repair tasks or dangling-reference cleanups require auditing, dry-run support, and appropriate operator privileges.

**A refint overlay/plugin may run with elevated internal privileges on the server** to update attributes clients cannot modify themselves. Therefore its configuration must also be protected and monitored: never allow low-privilege users to register arbitrary attributes into refint's watched list.

## 16. Integration Testing: A Successful Rename Does Not Prove Refint Works

Two groups of tests are needed:

- **LDAP Modify DN tests**: entry actually exists at the new DN, old DN is gone, and RDN attributes and children obey schema.
- **Referential integrity tests**: each reference attribute is updated/removed per **specific server configuration**, across user moves, parent OU renames, deletions, and replication delays.

Never merely mock **LdapTemplate.rename** and declare the server plugin works: plugins and linked attributes execute inside the LDAP server, not inside a Java mock.

### 16.1. Preparing an LDIF Fixture

The following example is for a test directory; do not apply directly to production:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=employees,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: employees

dn: ou=alumni,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: alumni

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an,ou=employees,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran

dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

**Note:** Import only entries that do not yet exist. An AD DS server will not accept this OpenLDAP schema/LDIF template verbatim; for AD, prepare fixtures using AD-supported user/group creation methods. A **groupOfNames** group must have at least one member, so the fixture creates the member before testing rename.

### 16.2. Verification with ldapsearch

Against a test OpenLDAP/389 server with valid LDAPS, using a read-only account:

~~~bash
# Before move: find groups holding the old full DN.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(member=uid=an,ou=employees,ou=people,dc=example,dc=org)" \
  dn cn member
~~~

After running the move service, check both old and new filters:

~~~bash
# Which groups still point to the old DN?
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(member=uid=an,ou=employees,ou=people,dc=example,dc=org)" \
  dn member

# Which groups now point to the new DN?
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(member=uid=an,ou=alumni,ou=people,dc=example,dc=org)" \
  dn member
~~~

DN values in these filters are **fixed fixtures**. In real apps, never interpolate raw input into LDAP filters; use `LdapQueryBuilder`/Filter APIs. Never put passwords in commands; **-W** prompts interactively. Validate the server's certificate chain and hostname.

### 16.3. Java Integration Test Checking the New Entry

~~~java
package org.example.directory;

import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DirectoryMoveIntegrationTest {
    @Autowired DirectoryMoveService moveService;
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void moveChangesEntryDn() {
        // Precondition: uid=test-move is seeded under ou=employees;
        // uid=test-move does not yet exist under ou=alumni.
        String uid = "test-move";

        Name oldDn = LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid).build();
        Name newDn = LdapNameBuilder
                .newInstance("ou=alumni,ou=people")
                .add("uid", uid).build();

        moveService.moveKnownUidFromEmployeesToAlumni(uid);

        String newUid = ldapTemplate.lookup(
                newDn,
                new String[]{"uid"},
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());

        assertEquals(uid, newUid);
        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldapTemplate.lookup(
                        oldDn,
                        (AttributesMapper<String>) attrs ->
                                (String) attrs.get("uid").get()));
    }
}
~~~

**This test only verifies the entry's DN**, not group references. The fixture must seed a test user with valid `cn`/`sn` and rename permissions, cleaning up data afterward safely. In environments with LDAP aliases/referrals, old-DN resolution can differ; follow the proper naming/context policy.

### 16.4. Integration Test for Referential Integrity Based on Expected Configuration

To verify the plugin, use a dedicated fixture **uid=test-refint** and a test-only group. JUnit pseudocode:

~~~java
// Assume preflight confirmed:
//   oldFullDn = uid=test-refint,ou=employees,ou=people,dc=example,dc=org
//   newFullDn = uid=test-refint,ou=alumni,ou=people,dc=example,dc=org
//   expectedGroups = [cn=refint-test,ou=groups] (relative Name)
//
// 1. assert old references exist before rename
// 2. moveService.moveKnownUidFromEmployeesToAlumni("test-refint")
// 3. Re-read new entry and use bounded wait if plugin is async or replication lags
// 4. oldRefs = finder.findGroupDnsReferencing(oldFullDn)
// 5. newRefs = finder.findGroupDnsReferencing(newFullDn)
//
// When test profile declares refintEnabled = true:
//     assert oldRefs does not contain expectedGroups
//     assert newRefs contains expectedGroups
//
// When test profile declares refintEnabled = false:
//     verify reference may still hold oldDn;
//     do not use that result to draw conclusions about other servers.
//
// 6. If offboarding is required, verify effective group permissions were
//    revoked per policy, not just DN in member.
// 7. Clean up group + user in the right test OU per runbook.
~~~

Never use unbounded sleep loops in tests. For asynchronous plugins or replication, use a **finite deadline**, check state on timeout, and record which server endpoint the test queried. Each test must know **the expected behavior for the configured backend**—never declare "refint is broken" merely because the test server intentionally disabled the plugin.

### 16.5. Essential Test Matrix

| Scenario | Setup | What must be verified |
| --- | --- | --- |
| Rename RDN in same OU | Change `uid` or `cn` RDN | Entry has new DN; RDN attribute follows server policy |
| Move between OUs in same suffix | employees → alumni | Entry at `newDn`; `oldDn` gone |
| **member** with refint enabled | Group points to `oldDn` | Group references `newDn` per config |
| **member** with refint disabled | Group points to `oldDn` | Stale reference detected; repair workflow acts per ownership |
| **uniqueMember** | GroupOfUniqueNames | Behavior matches target capability/plugin/syntax; do not infer from `member` |
| **manager** or **seeAlso** | DN-valued attributes | Auto-updated only when server manages those attributes |
| **memberUid** | posixGroup storing usernames | OU move does not change `memberUid` via DN refint |
| Last member of GroupOfNames | Try deleting user in single-member group | Verify policy/schema/placeholder or rejection error |
| Rename OU with children | An OU containing multiple users | Test references to parent OU **and** descendants |
| AD **member/memberOf** | Linked group relationship | Auto-updated; primary group exception |
| Dynamic groups | `memberURL` and filter | Re-evaluate membership; do not assume URL rewrite |
| Custom text DN | `description`/`legacyMemberText` | Do not expect server auto-fix |
| Cross-directory | Reference to another LDAP | No automatic cross-server referential integrity |
| Replication lag | Two servers/replicas | Measure lag; do not misdiagnose from stale reads |
| Rename rejected by ACL | Read-only account | LDAP operation fails; groups/references must not be marked synced |
| Move to OU with different policy | employees → alumni | Verify authentication/group access complies with policy |
| Connection lost after rename | Fault injection test | `OUTCOME_UNKNOWN` and recovery reading actual state |
| External DB/cache | Cache holding `oldDn` | Refresh via event/outbox, not LDAP refint |
| Concurrent group modify | Another client edits `member` concurrently | Repair does not lose newly added memberships |

**Never test deleting or renaming large subtrees in production.** Test inside a test OU, with dummy data, or in a controlled cloned directory with operator approval.

## 17. Common Errors and Investigation Steps

| Symptom | Possible explanation | Resolution |
| --- | --- | --- |
| LDAP rename succeeds, yet `member` still holds `oldDn` | Refint disabled, does not manage `member`, or delayed | Check plugin/overlay, scope, and replication; reconcile |
| `member` updated in group A, not in group B | Plugin scope, ACLs, index, replication, or out-of-scope group | Record `expectedGroups` and inspect each group |
| In AD, `group.member` is right, yet app sees old DN | Cache, stale replica/GC, or app snapshot | Query appropriate endpoint; invalidate cache |
| `group.memberOf` lacks expected group | AD `primaryGroupID`, nested semantics, ACLs, or other membership | Inspect `group`/`member` and AD policy; do not treat backlink as complete permissions |
| **noSuchObject (32)** | `oldDn` already moved, or wrong base/parent | Check old/new DN and identity before retrying |
| **entryAlreadyExists (68)** | New DN already occupied | Do not overwrite; resolve naming conflict |
| **invalidDNSyntax (34)** | DN concatenated/escaped improperly | Use `LdapNameBuilder`/`Rdn` |
| **insufficientAccessRights (50)** | Bind identity lacks rename/move or group modify rights | Check ACLs per operation; do not default to broad admin accounts |
| **objectClassViolation (65)** | RDN or attributes violate schema, or refint removed last member | Check `MUST`/`MAY` and `refint_nothing`/placeholder policy |
| **notAllowedOnNonLeaf (66)** | Server disallows operation on entry with children per policy | Check operation type and server constraints |
| **affectsMultipleDSAs (71)** | Rename/move crosses DSA management boundaries | Do not use plain rename; design dedicated migration |
| **unwillingToPerform (53)** | Server policy rejects rename/modify, or AD-specific rules | Inspect internal diagnostics and vendor policies |
| **busy (51) / unavailable (52)** | Directory overloaded/unavailable | Backoff, rate-limit, preserve workflow state |
| Modify `member` returns 16/20 | Server already fixed it or another client edited between preflight | Re-read actual state; do not retry blindly |
| Account retains access after offboarding | Refint preserved group membership | Explicitly revoke access per policy; do not rely on OU move |

### 17.1. Diagnostic Sequence in Order

1. **Has the entry's DN changed?** Look up old/new DNs using an authorized account and proper ContextSource.
2. **Which reference is being checked?** Identify `member`/`uniqueMember`/`manager`/custom and its actual syntax.
3. **Does the server own that reference?** Check refint overlay/plugin/AD linked attributes.
4. **Is the reference search scope right?** Base DN, OU, ACLs, naming contexts, `directoryAlias`.
5. **Was lag accounted for?** Async plugins, replication, or client caches.
6. **Were there concurrent changes?** Audit logs/`operationId`, groups modified by other clients.
7. **Should the relationship be kept or revoked?** Never assume refint implies right IAM policy.
8. **If updates are missing, who repairs them?** Server config or app repair; never let both modify the same data unconditionally.

## 18. Summary and Practice Exercises

**Server-side automatic reference updates have clear limits.** **LDAP Modify DN** changes an entry's name/location, but does not require every DN-holding attribute or external system to update automatically. **OpenLDAP** requires **slapo-refint** and an explicit list of DN attributes; **Red Hat/389 Directory Server** uses a plugin with its own scope/delay/replication behavior; **AD DS** provides linked attributes such as **member** maintained via object links. **Behavior on one directory cannot serve as a guarantee for all other directories.**

In **Spring Data LDAP** applications, use **LdapTemplate.rename** for explicit rename/move intent, look up actual DNs rather than guessing from usernames when naming conventions aren't guaranteed, check references before/after, separate server-managed data from app-managed data, and apply conditional reconciliation. In particular, **preserving references does not replace privilege grant/revocation rules**: moving a user to alumni may leave them in privileged groups unless additional business steps run.

**Exercises:**

1. In the example moving An from `employees` → `alumni`, identify **old DN**, **new DN**, and the expected **member** value if the server enables refint for `member`.
2. Why does a successful rename not prove an SQL table storing **ldap_dn** or a Redis cache has been updated?
3. Compare OpenLDAP's **slapo-refint**, 389 DS's Referential Integrity plugin, and AD DS's **linked attribute `member`**.
4. Why might a **legacyMemberText** value resembling a DN not be updated by refint? How does **memberUid** differ?
5. If an OpenLDAP `groupOfNames` has only one member and the user is deleted, which schema/placeholder policies apply? What are the security risks of placeholders?
6. Design an integration test suite covering **user rename**, **parent OU rename**, **member**, **manager**, **uniqueMember**, and **custom string**.
7. Write a way to find groups pointing to `oldFullDn` via `LdapTemplate`/`LdapQueryBuilder` without raw filter string concatenation.
8. If a group already contains `newDn` and no longer contains `oldDn` after a move, why should the app not send `REMOVE oldDn + ADD newDn`?
9. In AD, why might **memberOf** alone fail to reflect primary groups or a user's full permissions?
10. A user moved to **ou=alumni** yet remains in **cn=production-admins**. How would you design a secure offboarding workflow?
11. When an LDAP Modify DN loses its response, how do you distinguish an unexecuted request from an executed one before retrying?
12. If a plugin updates references post-operation with a delay, how should the application report status and apply polling/timeouts?

### References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Modify DN, Modify, result codes, and LDAP operation limits.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — DNs, objectClass, attribute syntaxes, naming contexts.
- [RFC 4514 — String Representation of DNs](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — DN/filter escaping syntax.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `rename(Name, Name)`, `lookup`, `search`, `modifyAttributes`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ODM `@Entry`/`@Id`/`@Attribute` and repositories.
- [OpenLDAP 2.6 Administrator's Guide — Referential Integrity](https://cvs.openldap.org/doc/admin26/guide.html) — refint overlay, selecting DN attributes, placeholders, and configuration limits.
- [OpenLDAP slapo-refint(5)](https://man7.org/linux/man-pages/man5/slapo-refint.5.html) — refint parameters, DN syntax/replication constraints.
- [Red Hat Directory Server 13 — Referential Integrity plugin](https://docs.redhat.com/en/documentation/red_hat_directory_server/13/html/security_and_access_control/user-management-and-authentication) — plugin configuration and maintaining group/member references.
- [Red Hat Directory Server 12 — Using Referential Integrity](https://docs.redhat.com/en/documentation/red_hat_directory_server/12/html/user_management_and_authentication/assembly_using-referential-integrity-to-maintain-relationships-between-entries) — delay policies and post-rename/delete behavior.
- [Microsoft Learn — Active Directory Group Objects](https://learn.microsoft.com/en-us/windows/win32/ad/group-objects) — `member` attribute and automatic DN updates for linked members on move/rename.
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows/win32/ad/active-directory-domain-services) — AD DS characteristics, schema, and rules differing from standard LDAP.
