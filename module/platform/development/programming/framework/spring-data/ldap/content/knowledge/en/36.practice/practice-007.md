# Renaming a User DN and Handling Related References

## Lab Objectives

In **SPRING_DATA_LDAP**, Java applications access the directory through **Spring Data LDAP repositories** and **LdapTemplate**. Every entry has a **DN** identifying its place in the tree, conforms to its **objectClass/schema**, and may be referenced by other entries via attributes such as **member** or **manager**.

In this lab, you will move user **An** from **ou=employees** to **ou=alumni**, and then verify the groups referencing An. You will run the same lab under two directory configurations: **with referential integrity enabled** and **without automatic server updates**. Finally, you will implement a conditional reference-repair step for cases where the application is responsible for updating references.

This lab belongs to the **Practice** chapter and focuses on an end-to-end workflow. Never assume every LDAP server automatically updates all DN-shaped values; outcomes must be verified on the exact server and configuration in use.

Upon completion, you will be able to:

- Resolve a user's actual DN by the **uid** attribute rather than guessing the DN from the username.
- Perform **LDAP Modify DN** via **LdapTemplate.rename** using DNs relative to the ContextSource base.
- Find **groupOfNames.member** entries referencing the old DN.
- Distinguish outcomes when the **OpenLDAP refint overlay** is enabled versus disabled.
- Repair references using conditional LDAP Modify operations when the application owns updates.
- Verify non-auto-updated data such as **description**, databases, and caches.
- Write integration tests covering the new DN, old DN, group membership, retries, and unknown outcomes.

## 1. Problem Statement and Completion Criteria

The test directory holds user An at:

~~~text
uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

Both groups **backend** and **reviewers** list An in their **member** attribute. The business requirement is to move An to:

~~~text
uid=an,ou=alumni,ou=people,dc=example,dc=org
~~~

After the operation, verify:

1. An's entry exists at the **new DN** and the old DN no longer exists.
2. Each group reference is updated either by the server's capabilities or by the application according to the chosen policy.
3. A plain text attribute containing a DN-like string is not mistaken for a DN reference.
4. External databases/caches outside LDAP are synchronized separately; do not assume the LDAP server updates them.
5. No step unintentionally adds or removes memberships.

> **Safety rule:** run against an isolated test LDAP directory using a scoped test account, LDAPS/StartTLS with certificate verification, and synthetic data. Never practice renames, ACL edits, or deletions on a production directory.

## 2. Environment Setup

The example uses Java 17+, Spring Boot 3.x, and compatible Spring Boot-managed dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Application configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap-test.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

The JVM must trust the test LDAP CA and the hostname must match the certificate SAN. If the test environment uses StartTLS, configure connection upgrade and certificate verification properly; merely switching the URL scheme between `ldap` and `ldaps` does not replace TLS validation.

The lab service account needs permissions to:

- Read **ou=people** and **ou=groups**.
- Rename users from **ou=employees** to **ou=alumni**.
- Read the **member** attribute of test groups.
- If running application-managed repair mode, add/remove **member** values on the test groups.

Do not grant directory-wide write privileges when only two OUs and a few groups are needed.

### 2.1. Suggested Package Structure

~~~text
org.example.directory
├── DirectoryApplication.java
├── entry
│   └── PersonEntry.java
├── repository
│   └── PersonRepository.java
└── service
    ├── DirectoryIdentityResolver.java
    ├── DirectoryMoveService.java
    ├── GroupReferenceFinder.java
    └── GroupMemberRepairService.java
~~~

In this lab, **LdapTemplate** performs Modify DN and reference repair. The repository demonstrates looking up an entry by **uid** and shows that **@Id** holds the DN rather than the username.

## 3. Creating Test LDAP Data

Load the following fixture into a test directory with matching schemas. Do not re-add the suffix or OUs if they already exist:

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
mail: an@example.org

dn: uid=binh,ou=employees,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Le
sn: Le
mail: binh@example.org

dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=employees,ou=people,dc=example,dc=org
member: uid=binh,ou=employees,ou=people,dc=example,dc=org
description: Legacy text mentions uid=an,ou=employees,ou=people,dc=example,dc=org

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=an,ou=employees,ou=people,dc=example,dc=org
member: uid=binh,ou=employees,ou=people,dc=example,dc=org
~~~

Both groups have two members so that while repairing one reference, **groupOfNames** always keeps at least one **member** value. The **description** field contains a DN-like string with **Directory String** syntax; the server is not expected to auto-update it as a DN-valued attribute.

### 3.1. Inspecting Data Before Running

From a host with **ldapsearch**, query the user:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap-test.example.org:636 \
  -D "uid=svc-directory,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=employees,ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=an))" dn uid cn
~~~

Query the groups:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap-test.example.org:636 \
  -D "uid=svc-directory,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(objectClass=groupOfNames)" dn cn member description
~~~

The baseline must show exactly one entry for An at the old DN, both groups holding An's and Binh's DNs, and `backend`'s **description** still containing the old string. If the fixture was run previously, reset it using a controlled test procedure before starting.

## 4. Mapping Entries and Repository

Domain object:

~~~java
package org.example.directory.entry;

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
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

Repository:

~~~java
package org.example.directory.repository;

import java.util.List;
import org.example.directory.entry.PersonEntry;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

**@Id Name dn** stores the entry's actual DN. **findByUid("an")** searches by the **uid** attribute rather than assuming the DN starts with **uid=an**. This fixture uses `uid` as the RDN, but applications should not rely on that assumption if the directory can use `cn` as the RDN.

## 5. Step 1 — Resolving the User's Actual DN

Create a resolver that **searches by uid** and requires a unique match:

~~~java
package org.example.directory.service;

import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryIdentityResolver {
    private final LdapTemplate ldapTemplate;

    public DirectoryIdentityResolver(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name findUniqueDnByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        List<Name> dns = ldapTemplate.search(
                query()
                    .base("ou=people")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("uid")
                    .countLimit(10)
                    .timeLimit(2000)
                    .where("objectClass").is("inetOrgPerson")
                    .and("uid").is(uid),
                (ContextMapper<Name>) context ->
                    ((DirContextOperations) context).getDn());

        if (dns.isEmpty()) {
            throw new IllegalArgumentException(
                    "User not found within permitted scope");
        }
        if (dns.size() != 1) {
            throw new IllegalStateException(
                    "uid is not unique within search base");
        }
        return dns.get(0);
    }
}
~~~

**Why resolve the actual DN?** Login username and RDN are not identical. If An later has DN **cn=An Tran,ou=employees,...** while still having **uid: an**, manually building **uid=an,...** will fail. The resolver also rejects multiple matches rather than blindly picking the first element.

**Example limitations:** `countLimit` 10 and `timeLimit` 2,000 ms are lab budgets and do not prove a search was complete if the server enforces limits or referrals. In production, if a search is truncated or returns partial results, classify the error and do not assume the username is unique.

## 6. Step 2 — Moving Between OUs with LdapTemplate

With the fixture assuming users use `uid` as RDN, create the move service:

~~~java
package org.example.directory.service;

import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryMoveService {
    private final DirectoryIdentityResolver resolver;
    private final LdapTemplate ldapTemplate;

    public DirectoryMoveService(
            DirectoryIdentityResolver resolver,
            LdapTemplate ldapTemplate) {
        this.resolver = resolver;
        this.ldapTemplate = ldapTemplate;
    }

    public MoveResult moveEmployeeToAlumni(String uid) {
        Name oldDn = resolver.findUniqueDnByUid(uid);

        Name expectedOldDn = LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid)
                .build();

        if (!new LdapName(oldDn.toString()).equals(
                new LdapName(expectedOldDn.toString()))) {
            throw new IllegalStateException(
                    "User is not under the employees branch per naming policy");
        }

        Name newDn = LdapNameBuilder
                .newInstance("ou=alumni,ou=people")
                .add("uid", uid)
                .build();

        if (entryExists(newDn)) {
            throw new IllegalStateException(
                    "Target DN already exists; handle conflict");
        }

        ldapTemplate.rename(oldDn, newDn);
        return new MoveResult(oldDn, newDn);
    }

    private boolean entryExists(Name dn) {
        try {
            ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs ->
                            attrs.get("uid") == null
                                    ? null
                                    : attrs.get("uid").get().toString());
            return true;
        } catch (org.springframework.ldap.NameNotFoundException ex) {
            return false;
        }
    }

    public record MoveResult(Name oldDn, Name newDn) {}
}
~~~

Both DNs passed to **rename** are relative to the ContextSource base **dc=example,dc=org**. The full DNs used in **member** attributes include the suffix. **LdapNameBuilder** handles DN syntax and escaping; it does not verify that the entry exists or that the caller has move permissions.

**Checking the target DN before rename is only a preflight check.** Another client could still create the target DN between the check and the server's rename execution. The server enforces uniqueness; on conflict, handle the error and never overwrite.

If `uid` is not the RDN or users may reside in other branches, do not construct `newDn` this way. Extract the actual RDN from the resolved DN and allow only destination parents from a business allowlist.

### 6.1. Running the Move Step

From an authorized internal service or controller:

~~~java
DirectoryMoveService.MoveResult result =
        directoryMoveService.moveEmployeeToAlumni("an");

System.out.println("Old DN: " + result.oldDn());
System.out.println("New DN: " + result.newDn());
~~~

Expected relative DNs:

~~~text
Old: uid=an,ou=employees,ou=people
New: uid=an,ou=alumni,ou=people
~~~

Never expose this operation as a public API letting callers pick arbitrary OUs. A move can alter policy evaluation, search scope visibility, and group-granted permissions.

## 7. Step 3 — Finding Groups Referencing the Old DN

Create a service to find groups by **member** value:

~~~java
package org.example.directory.service;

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

    public List<Name> findGroupsByMemberDn(String fullMemberDn) {
        return ldapTemplate.search(
                query()
                    .base("ou=groups")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("cn")
                    .countLimit(500)
                    .timeLimit(2000)
                    .where("objectClass").is("groupOfNames")
                    .and("member").is(fullMemberDn),
                (ContextMapper<Name>) context ->
                    ((DirContextOperations) context).getDn());
    }
}
~~~

Compute An's full DN before and after:

~~~java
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

List<Name> oldReferences =
        groupReferenceFinder.findGroupsByMemberDn(oldFullDn.toString());
List<Name> newReferences =
        groupReferenceFinder.findGroupsByMemberDn(newFullDn.toString());
~~~

With the initial fixture, **oldReferences** must include `backend` and `reviewers`, while **newReferences** must be empty.

**member** stores the full DN; the **groupDn** returned by ContextMapper is relative to the ContextSource base. Do not strip the suffix from `member` values or append the suffix a second time to DNs returned by the mapper.

## 8. Step 4 — Running Both Server Modes and Comparing Results

This is the core of the lab. Reset the fixture to baseline before each run.

### Mode A: Server with Referential Integrity Enabled

In OpenLDAP, a test administrator can configure **slapo-refint** for tracked DN attributes, for example:

~~~text
overlay refint
refint_attributes member manager owner seeAlso
~~~

This is a server-side configuration example, not an `application.yml` setting. The overlay must be installed and enabled for the right backend and version. Only list attributes with appropriate DN syntax. **uniqueMember** uses Name And Optional UID syntax; do not add it to that list unless explicit support has been verified.

Run **moveEmployeeToAlumni("an")**, then query groups by the old DN and new DN.

| Check | Expected Result When `refint` Manages `member` |
| --- | --- |
| Entry at old DN | No longer exists |
| Entry at new DN | Exactly one entry for An |
| Groups containing old DN | No stale references remain in managed scope |
| Groups containing new DN | `backend` and `reviewers` retain membership per fixture |
| Description | Still retains the old DN string because it is a Directory String |

**Do not look solely at the rename response.** Re-read `member` on every group. If the plugin updates asynchronously or replication introduces lag, poll with a finite deadline against the right endpoint and record an out-of-sync status if the deadline expires.

### Mode B: Server Without Referential Integrity

Disable the overlay/plugin in a separate test directory, reset the fixture, and rerun the move.

Expected observations:

| Check | Observed Result |
| --- | --- |
| Entry at old DN | No longer exists |
| Entry at new DN | Exists |
| Backend.member | Still contains old DN |
| Reviewers.member | Still contains old DN |
| Backend.description | Still contains old DN string |

This is where the application must decide who owns reference updates. If the server does not update `member` automatically, the workflow can invoke the repair service in the next step. `description` should still not be rewritten automatically because it is free text, not a schema-defined DN reference.

### 8.1. Never Mix Both Mechanisms Blindly in One Run

If the server has already updated `member`, do not unconditionally execute **REMOVE old DN + ADD new DN**. The remove may fail with **noSuchAttribute (16)**, the add may fail with **attributeOrValueExists (20)**, or concurrent updates may be overwritten.

Correct workflow:

1. Rename the entry.
2. Read the actual references.
3. If already updated, record **SERVER_UPDATED** and do not modify again.
4. If references are still stale and the application owns repairs, apply conditional modification.
5. If data is conflicting or unreadable, halt automation and require reconciliation.

## 9. Step 5 — Repairing Group References When Application-Managed

For a test OpenLDAP server with `refint` disabled, create a service that repairs one group at a time:

~~~java
package org.example.directory.service;

import java.util.ArrayList;
import java.util.List;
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

    public enum RepairResult {
        ALREADY_UPDATED, REPAIRED, CONFLICT
    }

    public RepairResult replaceMemberIfStale(
            Name groupRelativeDn,
            Name oldFullDn,
            Name newFullDn) {

        DirContextOperations group =
                ldapTemplate.lookupContext(groupRelativeDn);
        String[] values = group.getStringAttributes("member");

        List<String> oldMatches = matchingValues(values, oldFullDn);
        List<String> newMatches = matchingValues(values, newFullDn);

        if (oldMatches.isEmpty() && !newMatches.isEmpty()) {
            return RepairResult.ALREADY_UPDATED;
        }
        if (oldMatches.size() != 1 || !newMatches.isEmpty()) {
            return RepairResult.CONFLICT;
        }

        // Add new DN first, then remove old DN in the same Modify request.
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", newFullDn.toString())),
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("member", oldMatches.get(0)))
        };

        ldapTemplate.modifyAttributes(groupRelativeDn, changes);
        return RepairResult.REPAIRED;
    }

    private static List<String> matchingValues(
            String[] values, Name expected) {
        List<String> matches = new ArrayList<>();
        if (values == null) {
            return matches;
        }
        for (String value : values) {
            try {
                if (new LdapName(value).equals(
                        new LdapName(expected.toString()))) {
                    matches.add(value);
                }
            } catch (javax.naming.InvalidNameException ex) {
                throw new IllegalStateException(
                        "Group contains syntactically invalid member DN", ex);
            }
        }
        return matches;
    }
}
~~~

An LDAP Modify request with multiple modifications on the **same entry** is processed by the server as a single operation; it does not create an atomic transaction across multiple groups. The method above also does not prevent a race between reading the group and modifying it. If the server supports assertion/precondition controls, consider using them to guard the expected state; otherwise handle `noSuchAttribute`, `attributeOrValueExists`, and timeouts by re-reading actual state.

### 9.1. Running Repair Across Discovered Groups

~~~java
for (Name groupDn : oldReferences) {
    GroupMemberRepairService.RepairResult result =
            repairService.replaceMemberIfStale(
                    groupDn, oldFullDn, newFullDn);

    if (result == GroupMemberRepairService.RepairResult.CONFLICT) {
        // Do not continue blind repair; record state as requiring reconciliation.
        throw new IllegalStateException(
                "Group reference modified concurrently: " + groupDn);
    }
}
~~~

This snippet is a practice step ready to evolve. In a production workflow, do not throw an exception and lose track of groups already updated. Persist per-group checkpoints with `operationId`, status, attempt count, and verification outcome so recovery after a crash can resume without blind retries.

## 10. Step 6 — Verifying References Outside LDAP Scope

In the fixture, `backend`'s `description` contains:

~~~text
Legacy text mentions uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

After the rename, this value still keeps the old DN. That is expected because the server only maintains attributes defined and configured as DN references. If the application wants to rewrite `description`, define an explicit business rule; never blindly search-and-replace every DN-like string.

If a database contains:

~~~text
account.ldap_dn = uid=an,ou=employees,ou=people,dc=example,dc=org
~~~

the LDAP server cannot update that SQL row. Likewise, Redis, search indexes, sessions, message queues, and external application policies must be synchronized via **outbox/events or reconciliation**.

| Data Location | Responsible Owner | What to Verify |
| --- | --- | --- |
| Entry DN | LDAP server | Entry exists at new DN; old DN is gone |
| `groupOfNames.member` | Server `refint` or application per config | Old DN removed; new DN appears in the right groups |
| `manager`/`seeAlso` | Server if configured, otherwise application | Check each attribute individually |
| `uniqueMember` | Depends on schema/plugin/server | Do not infer from `member` results |
| `posixGroup.memberUid` | Username/application policy | Stores username, not DN |
| `description` containing DN text | Text data owner | Unchanged unless an explicit rule applies |
| SQL/cache | Application | Outbox/events, cache invalidation, reconciliation |
| Group authorization | IAM/application | Should the move retain or revoke privileges? |

**Preserving references does not mean preserving the right permissions.** If An moves to `alumni` due to offboarding, membership in `backend` might or might not remain for historical records, whereas membership in `production-admins` must be revoked. Separate **referential data integrity** from **authorization policy**.

## 11. Practice Workflow and Recovery States

For a single lab rename on a test directory, running directly is fine. For a real workflow spanning LDAP, databases, and caches, maintain a durable journal.

Minimal state machine:

~~~text
PREPARED
  -> LDAP_RENAME_APPLYING
  -> LDAP_RENAME_APPLIED
  -> REFERENCES_RECONCILING
  -> EXTERNAL_SYNC_PENDING
  -> COMPLETED

If response is lost after rename:
  LDAP_RENAME_APPLYING -> OUTCOME_UNKNOWN
  OUTCOME_UNKNOWN -> read oldDn/newDn and verify identity
  -> LDAP_RENAME_APPLIED or NEEDS_RECONCILIATION

If reference repair fails:
  REFERENCES_RECONCILING -> NEEDS_RECONCILIATION
~~~

Journal fields should include **operationId**, **idempotencyKey**, **directoryAlias**, protected old/new DNs, expected group list, LDAP status, external sync status, version, lease, and retry budget. Never write passwords or full LDAP entries to logs.

**If `CommunicationException` occurs after rename, never retry unconditionally.** The server may already have moved the entry. Once connectivity returns, read both the old DN and new DN, match server-managed IDs if available, and inspect group references. If the state is ambiguous, pause automation for reconciliation.

## 12. Integration Testing

### 12.1. Test Verifying the Entry Moved

~~~java
package org.example.directory;

import javax.naming.Name;

import org.example.directory.service.DirectoryMoveService;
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
    void movesAnToAlumni() {
        // Fixture seeds test-move in employees and ensures
        // test-move does not yet exist in alumni.
        String uid = "test-move";
        Name oldDn = LdapNameBuilder
                .newInstance("ou=employees,ou=people")
                .add("uid", uid).build();
        Name newDn = LdapNameBuilder
                .newInstance("ou=alumni,ou=people")
                .add("uid", uid).build();

        moveService.moveEmployeeToAlumni(uid);

        String actualUid = ldapTemplate.lookup(
                newDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
        assertEquals(uid, actualUid);

        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldapTemplate.lookup(
                        oldDn,
                        (AttributesMapper<String>) attrs ->
                                (String) attrs.get("uid").get()));
    }
}
~~~

The test requires a real LDAP server, isolated fixtures, an account with rename permissions, and valid TLS. It verifies the **entry DN**, not whether `refint` is active.

### 12.2. Test Verifying References by Server Configuration

Perform these steps:

1. Seed An and both groups containing `oldFullDn`.
2. Assert `oldReferences` contains `backend` and `reviewers`.
3. Move An via `DirectoryMoveService`.
4. Within a bounded timeout, re-read `oldReferences` and `newReferences`.
5. Under the **refint-enabled** profile, assert `oldReferences` is empty and `newReferences` contains `backend` and `reviewers`.
6. Under the **refint-disabled** profile, assert `oldReferences` still holds the fixture groups, run `GroupMemberRepairService` on each group, then assert `oldReferences` is empty and `newReferences` contains all expected groups.
7. Assert `description` still holds the old DN string.
8. Assert Binh remains a member of both groups.
9. Assert no entries outside the fixture were modified.

Do not hardcode one expectation across every server. Test profiles must explicitly declare `refint-enabled` versus `application-repair` and point to the matching directory. If a plugin runs asynchronously or replication lags, poll with a deadline; when the deadline expires, report the actual observed state and queried endpoint.

### 12.3. Test Matrix to Complete

| Test Case | Condition | Expected Outcome |
| --- | --- | --- |
| Find An by `uid` | Exactly one entry exists | Resolves the right old DN |
| Duplicate username | Two entries exist in search base | Resolver rejects ambiguity |
| Successful move | Target DN empty, sufficient ACLs | Entry exists at new DN |
| Target DN already exists | Preflight or server detects conflict | No overwrite |
| `refint` enabled | Server manages `member` | Groups point to new DN |
| `refint` disabled | Server does not update `member` | Application detects stale references |
| Idempotent repair | New DN present, old DN absent | Returns `ALREADY_UPDATED` |
| Repair conflict | Both old/new present or both missing | No automatic edit; triggers reconciliation |
| `description` text | Contains DN-like string | Not automatically updated |
| Move parent OU | Entry has descendants | Verify child DNs and references |
| Lost response after rename | Fault injection in test | `OUTCOME_UNKNOWN`, inspect before retry |
| Concurrent membership update | Another client modifies group during repair | Does not lose concurrent updates |
| Missing ACL permissions | Service account lacks rename/modify | Error is classified properly |
| `groupOfNames` with one member | Removing final reference | Schema/policy handled cleanly |
| Stale cache/SQL | Records still hold old DN | Events/outbox update with checkpoints |
| Offboarding | Move An to `alumni` | Membership and permissions follow IAM policy |

## 13. Deliverables and Evaluation Criteria

### 13.1. Tasks

Complete the following in your test Spring Boot application:

1. Create the directory fixture with An, Binh, `backend`/`reviewers` groups, and `description` containing the old DN string.
2. Implement **DirectoryIdentityResolver** to find users by `uid` and reject non-unique matches.
3. Implement **DirectoryMoveService** to move An from `employees` to `alumni` using **LdapTemplate.rename**.
4. Implement **GroupReferenceFinder** to find groups whose `member` points to the old DN.
5. Run the lab with `refint` enabled and record which groups the server updates automatically.
6. Re-run with `refint` disabled on a separate test directory and implement **GroupMemberRepairService** checking actual state.
7. Verify `description`, simulated database/cache state, and Binh's membership are not altered erroneously.
8. Write integration tests and document the server, version, overlay/plugin, and ACLs used.

### 13.2. Deliverables

- Java source for resolver, move service, reference finder, and repair service.
- LDIF fixture along with instructions to reset test data.
- Result comparison table for **refint-enabled** and **refint-disabled**.
- PII-redacted logs showing `operationId`, masked old/new DNs, checked group count, and outcomes.
- Integration tests covering entries, group references, conflicts, and timeout/unknown outcomes.
- A short runbook for cases where rename succeeded while references still point to the old DN.

### 13.3. Grading Rubric

| Criterion | Points |
| --- | ---: |
| Resolve actual DN and reject non-unique usernames | 15 |
| Rename using relative DNs without overwriting target entry | 15 |
| Distinguish server `refint` outcomes | 20 |
| Conditional member repair without losing other memberships | 20 |
| Verify external text/DB/cache data outside LDAP | 10 |
| Integration tests and unknown-outcome handling | 15 |
| Security: TLS, ACLs, DN/filter escaping, and logging | 5 |
| **Total** | **100** |

## 14. Common Mistakes in This Lab

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Concatenating strings to build DNs | Special characters break RDN structure | Use `LdapNameBuilder`/`LdapName` |
| Passing full DN to a template with base set | Can duplicate the base suffix | Use relative DNs for lookup/rename |
| Storing username instead of full DN in `member` | Invalid syntax and fails to identify entry | Store full DN per schema |
| Assuming rename updates every attribute | `refint` depends on server and attributes | Re-read each reference type |
| Blindly repairing groups immediately after rename | Can collide with server plugin updates | Inspect actual state first |
| Picking only the first group from search | May miss remaining references | Process full results/paging/limits |
| Treating `description` as a reference | It is plain text without DN semantics | Manage via explicit application rules |
| Updating all groups in an assumed transaction | LDAP lacks multi-entry atomic transactions by default | Journal/checkpoint per group |
| Removing old member before adding new member | Can violate `groupOfNames` `MUST member` | In one Modify request, add new then remove old |
| Retrying rename after a timeout | The first attempt may have succeeded | Read old/new DNs and reconcile first |
| Treating move to `alumni` as automatic revocation | `refint` may intentionally preserve memberships | Execute offboarding/IAM policy separately |
| Disabling TLS verification for tests | Masks trust/hostname errors | Fix test truststore/certificates |

## 15. Summary and Self-Assessment Questions

In this lab, you performed a **user DN rename** with Spring LDAP and inspected other entries referencing that DN. You compared two configurations: a server that updates selected reference attributes automatically and a server without that mechanism. When application-side repair is needed, you used **search first, compare state, modify conditionally, and re-read**, rather than blindly overwriting or assuming a multi-group transaction.

Most importantly, establish **who owns each kind of reference**. A directory server can maintain `member` via plugins or linked attributes; it does not automatically update `description`, SQL tables, Redis, sessions, or a separate LDAP server. A successful rename also does not prove that user permissions were granted or revoked per business rules.

**Self-assessment questions:**

1. Why must `DirectoryIdentityResolver` return the actual DN instead of constructing one from `uid`?
2. In the fixture, why does `description` retain the old DN after rename without that being a `refint` bug?
3. When server `refint` is enabled, why must application repair skip groups that are already updated?
4. Why must `ADD newDn` and `REMOVE oldDn` be applied conditionally?
5. If a group has only An as a member, what happens when removing the reference while the schema requires `member`?
6. If `CommunicationException` occurs after rename, what must you check before retrying?
7. What risks arise if An moves to `alumni` while retaining `production-admins` membership?
8. Which data in databases and caches must be updated separately after a DN changes?

### References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Modify DN and Modify operations.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — DN, entry, attribute syntax, and objectClass.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, `LdapNameBuilder`, query builders, and LDAP operations.
- [Spring LDAP — LdapTemplate Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `rename`, `search`, `lookup`, and `modifyAttributes`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ODM `@Entry`, `@Id`, `@Attribute`, and repositories.
- [OpenLDAP Administrator's Guide — Referential Integrity](https://www.openldap.org/doc/admin26/guide.html) — configuration and scope of the `refint` overlay.
- [OpenLDAP slapo-refint(5)](https://man7.org/linux/man-pages/man5/slapo-refint.5.html) — `refint_attributes`, placeholders, and overlay limits.
- [Microsoft Learn — Group Objects](https://learn.microsoft.com/en-us/windows/win32/ad/group-objects) — linked membership attributes in Active Directory.
