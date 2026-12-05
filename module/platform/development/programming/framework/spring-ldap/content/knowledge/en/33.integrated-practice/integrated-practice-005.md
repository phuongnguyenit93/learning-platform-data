# Safely Renaming and Moving Entries

In **Spring LDAP**, renaming an entry or moving it to another organizational unit (OU) is not merely editing a DN string. The DN is the entry's address in the **Directory Information Tree (DIT)**; changing a DN can affect logins, base/scope searches, group membership references, caches, authorization, and downstream systems. Simply calling `LdapTemplate.rename(...)` and returning success risks leaving behind **stale references** or missing a partially completed operation.

This **integrated practice** lab in the **SPRING_LDAP** module walks you through building a controlled workflow to **change an RDN** within the same OU and **move an entry** between OUs, combining `LdapTemplate`, `LdapContextSource`, DNs/RDNs, schemas, filters, permission checks, error handling, and integration tests. The examples use **Java 17+, Spring LDAP Core, JUnit 5, and UnboundID In-Memory Directory Server**. Testing TLS, pooling, ACLs, or production LDAP server-specific behavior requires a compatible environment.

## 1. Context and Practice Requirements

An organization has user `uid=an` in the active employees branch:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an
├── ou=alumni
└── ou=groups
    └── cn=reviewers
        member: uid=an,ou=people,dc=example,dc=org
```

The system must support two business operations:

1. **Identity rename:** from `uid=an,ou=people,...` to `uid=an-new,ou=people,...`.
2. **User move:** from `uid=an,ou=people,...` to `uid=an,ou=alumni,...` when the user leaves the active employee branch.

In both operations, valid data such as `cn`, `sn`, and `mail` must be preserved, existing target DNs must be handled, and group `member` references storing **full DNs** must be recognized as potentially needing updates.

**Safety contract:**

- Never arbitrarily move an entry to an OU supplied directly by a client.
- Verify the source DN, target OU, access permissions, and collisions before executing.
- Construct DNs with a parser/builder to escape RDNs properly.
- Never overwrite the target entry if the target DN already exists.
- After changing the DN, verify the entry under the new DN and confirm the old DN is gone.
- Review all references pointing to the old DN; do not assume the server updates them automatically.
- Handle cases where the rename succeeds but a reference update step fails.
- Maintain an audit trail and a reconciliation/recovery plan commensurate with system risk.

## 2. Distinguishing Rename, Move, and Attribute Modification

In LDAP, the **Modify DN** operation changes an entry's RDN and, if supported by the server, its parent DN (*newSuperior*). In Spring LDAP/JNDI, the typical API is:

```java
ldapTemplate.rename(oldRelativeDn, newRelativeDn);
```

| Operation | DN Before | DN After | Meaning |
| --- | --- | --- | --- |
| Rename RDN | `uid=an,ou=people,...` | `uid=an-new,ou=people,...` | Change RDN, keep the same parent |
| Move OU | `uid=an,ou=people,...` | `uid=an,ou=alumni,...` | Keep RDN, change parent |
| Rename RDN and move | `uid=an,ou=people,...` | `uid=an-new,ou=alumni,...` | Change both RDN and parent |
| Change display name | `cn=An Nguyen` to `cn=An N.` | DN unchanged if RDN is `uid` | Use `modifyAttributes(...)`, no Modify DN needed |

Distinguish **`LdapTemplate.rename(...)`** from **`modifyAttributes(...)`**. Editing the `cn` attribute does not move the entry's DN. Conversely, changing the `uid` RDN may alter the `uid` attribute value depending on *deleteOldRDN* rules and implementation behavior. Verify after the operation; do not assume every server handles RDN attributes identically.

**Server limitations:** moving between OUs within the same naming context is usually possible when the server and ACLs allow it, but moving across naming contexts or via referrals/other DSAs may not be supported. Do not infer from `rename` working on UnboundID that Active Directory or OpenLDAP is configured to allow every move type.

## 3. Relative DNs, Full DNs, and Escaping Rules

Suppose `ContextSource` is configured as:

```java
LdapContextSource source = new LdapContextSource();
source.setBase("dc=example,dc=org");
```

Then:

| Purpose | DN |
| --- | --- |
| Loading entries directly into UnboundID or LDIF | `uid=an,ou=people,dc=example,dc=org` |
| Querying or renaming via `LdapTemplate` with the above base | `uid=an,ou=people` |
| Target DN when moving to alumni | `uid=an,ou=alumni` |
| Group `member` reference in LDAP data | `uid=an,ou=people,dc=example,dc=org` (full DN) |

If you pass a **full DN** to an API expecting DNs relative to the `ContextSource` base, the suffix risks being appended twice, forming a non-existent path. Conversely, a group's `member` attribute typically stores **full DNs**, not `LdapTemplate`-relative names.

### Constructing DNs with LdapNameBuilder

Do not concatenate raw input directly:

```java
// Unsafe: uid may contain commas, plus signs, or DN characters.
String dn = "uid=" + uidFromRequest + ",ou=people";
```

Use the builder to escape RDN values:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "doe, jane")
        .build();

// Valid relative DN; RDN containing comma has been escaped.
Name newDn = LdapNameBuilder.newInstance("ou=alumni")
        .add("uid", "doe, jane")
        .build();
```

The builder handles **DN syntax**. It does not check which OU a caller is authorized to pick. Keep the list of permitted target OUs at the **business layer**, enforcing authorization and input validation independently of escaping.

Never use LDAP filter escaping (such as `\2a`) to escape a DN; filter syntax and DN syntax are two separate standards. If you need to search for groups containing the old DN, build the filter with `LdapQueryBuilder.where("member").is(oldFullDn)` so the filter value is escaped safely.

## 4. Designing a Safe Before, During, and After Move Workflow

A sufficient workflow for this practice lab:

```text
DN change request
      │
      ▼
Authenticate caller + check business authorization
      │
      ▼
Compute oldDn / newDn via DN builder, validate target OU
      │
      ▼
Preflight: source exists? target parent exists?
           target occupied? schema/ACL permitted?
      │
      ▼
Record minimal snapshot of entry + related references
      │
      ▼
LDAP Modify DN: LdapTemplate.rename(oldDn, newDn)
      │
      ├── Error → classify root cause, re-read state if needed
      │
      ▼
Verify new entry + absence of old entry
      │
      ▼
Update references holding old DN (group member, metadata...)
      │
      ├── Error → record out-of-sync state, reconcile / compensate
      │
      ▼
Verify search, mapping, group membership, and permissions after move
      │
      ▼
Audit changes + outcome
```

| Step | Required Check | Why |
| --- | --- | --- |
| Authorization | Is the caller allowed to change that identity/OU? | Prevents privilege escalation when the service account has broad LDAP permissions |
| Permitted target | Target parent DN is within an approved OU | Prevents moving entries into system branches or unintended places |
| Valid source | Entry exists and has the expected `objectClass` | Avoids accidentally renaming a group, computer, or OU |
| Target parent | OU exists and server permits the move | Avoids `noSuchObject` errors |
| Target DN | Not occupied at the time of the check | Reduces collision likelihood; does not eliminate races |
| References | Which groups or systems reference the old DN? | Never assume the server updates `member` automatically |
| Postcondition | New DN is readable, old DN is absent | Distinguishes actual completion from merely sending the call |
| Synchronization | References point to the new DN and new policies apply | Rename may be only one part of the business operation |

**Concurrency note:** the preflight "target does not exist" check and the `rename` call are not a single transaction. Another actor can create the target entry between the two steps (*time-of-check/time-of-use*). You must **handle errors from the rename operation itself** and re-read state when necessary rather than relying solely on pre-checks.

### Transactions and Bounded Rollback

Modify DN is **one LDAP operation**, whereas updating groups, caches, or external systems are **separate operations**. There is no reason to assume they participate in a single distributed transaction. If the rename succeeds and updating `member` fails, the entry already has its new DN while references may still point to the old DN.

Error handling options:

- Mark the state as **sync pending** and run an idempotent retry/reconciliation job.
- Within a narrow scope and safe preconditions, perform a **compensating rename** back to the old DN; first verify the old DN has not been claimed and the target entry is still the expected one.
- If another identity management system is the source of truth, replay the workflow from the recorded snapshot/version without arbitrarily overwriting newer data.
- Write audit logs detailed enough to tell which steps succeeded and which did not, avoiding blind full retries.

**Do not claim automatic rollback:** `LdapTemplate.rename(...)` does not automatically roll back group updates from a separate LDAP Modify or actions in another application.

## 5. Writing a Business Service That Restricts Targets and Builds Safe DNs

Create `src/main/java/com/example/ldap/EntryRelocationService.java`. This example permits only two well-defined operations rather than accepting an arbitrary target DN string from a client. Business authorization must be checked by callers of this service or via the application's authorization layer.

```java
package com.example.ldap;

import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EntryRelocationService {

    private final LdapTemplate ldap;

    public EntryRelocationService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    private static Name userDn(String ou, String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return LdapNameBuilder.newInstance(ou)
                .add("uid", uid)
                .build();
    }

    // Change uid, keeping the same OU.
    public void renameWithinPeople(String oldUid, String newUid) {
        Name oldDn = userDn("ou=people", oldUid);
        Name newDn = userDn("ou=people", newUid);
        ldap.rename(oldDn, newDn);
    }

    // Only allow moving from people to alumni.
    public void moveToAlumni(String uid) {
        Name oldDn = userDn("ou=people", uid);
        Name newDn = userDn("ou=alumni", uid);
        ldap.rename(oldDn, newDn);
    }
}
```

**Why does the service take so few parameters?** Callers supply only `uid`, while the valid target is fixed by the business method. This prevents accepting a `newDn` completely controlled by the client. If an application must support multiple OUs, map an approved enum or identifier to fixed configured DNs and check authorization accordingly.

**Intentional scope limitation:** this is the core Modify DN call, omitting preflight, auditing, reference updates, and compensation. In a real system, wrap it inside an application workflow following Section 4. Using a service account with tree-wide write access never replaces business-layer authorization.

## 6. Setting Up the UnboundID + JUnit 5 Practice Environment

The integration tests use an **embedded LDAP server communicating over real TCP**, without mocking `ContextSource`. Initial data:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an                       cn=An Nguyen
├── ou=alumni
│   └── uid=taken                    cn=Existing User
└── ou=groups
    └── cn=reviewers                 member=uid=an,ou=people,dc=example,dc=org
```

Entry `uid=taken` is an already-occupied target for testing collisions. Group `cn=reviewers` has **exactly one member**, allowing a clear demonstration of updating via `REPLACE_ATTRIBUTE` without wiping other members.

Suggested Gradle dependencies for a project with BOM/dependency management:

```groovy
dependencies {
    implementation 'org.springframework.ldap:spring-ldap-core'
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

If version management is not active, declare compatible versions explicitly. `javax.naming.*` classes come from the JDK's JNDI API. Use Java 17+ and JUnit Jupiter; place the test at `src/test/java/com/example/ldap/EntryRelocationIntegrationTest.java`.

### Complete Integration Test Suite

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import java.net.InetAddress;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.support.LdapNameBuilder;

class EntryRelocationIntegrationTest {

    private static final String BASE = "dc=example,dc=org";
    private static final String ADMIN_DN = "cn=Directory Manager";
    private static final String PASSWORD = "only-for-local-test";

    private static final String OLD_MEMBER_DN =
            "uid=an,ou=people," + BASE;
    private static final String MOVED_MEMBER_DN =
            "uid=an,ou=alumni," + BASE;

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;
    private EntryRelocationService service;

    private static Name userDn(String ou, String uid) {
        return LdapNameBuilder.newInstance(ou)
                .add("uid", uid)
                .build();
    }

    private static Entry person(
            String fullDn, String uid, String cn, String sn) {
        return new Entry(
                fullDn,
                new Attribute("objectClass", "top", "person",
                        "organizationalPerson", "inetOrgPerson"),
                new Attribute("uid", uid),
                new Attribute("cn", cn),
                new Attribute("sn", sn)
        );
    }

    @BeforeEach
    void setUp() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE);

        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "test-ldap",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(ADMIN_DN, PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            server.startListening();

            // Load parents before children; all UnboundID DNs are full DNs.
            server.addEntries(
                    new Entry(BASE,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry("ou=people," + BASE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    new Entry("ou=alumni," + BASE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "alumni")),

                    new Entry("ou=groups," + BASE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "groups")),

                    person(OLD_MEMBER_DN, "an", "An Nguyen", "Nguyen"),

                    person("uid=taken,ou=alumni," + BASE,
                            "taken", "Existing User", "User"),

                    new Entry("cn=reviewers,ou=groups," + BASE,
                            new Attribute("objectClass", "top",
                                    "groupOfNames"),
                            new Attribute("cn", "reviewers"),
                            new Attribute("member", OLD_MEMBER_DN))
            );

            LdapContextSource source = new LdapContextSource();
            source.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            source.setBase(BASE);
            source.setUserDn(ADMIN_DN);
            source.setPassword(PASSWORD);
            source.setPooled(false);
            source.afterPropertiesSet();

            ldap = new LdapTemplate(source);
            service = new EntryRelocationService(ldap);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    private String cnAt(Name relativeDn) {
        return ldap.lookup(
                relativeDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }

    private String groupMember() {
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "reviewers")
                .build();

        return ldap.lookup(
                groupDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("member").get()
        );
    }

    @Test
    void renamesRdnWithinSameOu() {
        Name oldDn = userDn("ou=people", "an");
        Name newDn = userDn("ou=people", "an-new");

        service.renameWithinPeople("an", "an-new");

        assertEquals("An Nguyen", cnAt(newDn));
        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(oldDn)
        );
    }

    @Test
    void movesToAlumniButReferencesNeedSeparateUpdate() {
        Name oldDn = userDn("ou=people", "an");
        Name newDn = userDn("ou=alumni", "an");

        service.moveToAlumni("an");

        assertEquals("An Nguyen", cnAt(newDn));
        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(oldDn)
        );

        // Move does not guarantee updating member attributes on other entries.
        assertEquals(OLD_MEMBER_DN, groupMember());

        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "reviewers")
                .build();

        // This fixture has exactly one member. With multiple members,
        // do not replace the entire attribute with a single value.
        ldap.modifyAttributes(groupDn, new ModificationItem[] {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("member", MOVED_MEMBER_DN))
        });

        assertEquals(MOVED_MEMBER_DN, groupMember());
        assertEquals("An Nguyen", cnAt(newDn));
    }

    @Test
    void rejectsCollisionWithoutOverwritingTarget() {
        Name source = userDn("ou=people", "an");
        Name occupied = userDn("ou=alumni", "taken");

        assertThrows(
                org.springframework.ldap.NameAlreadyBoundException.class,
                () -> ldap.rename(source, occupied)
        );

        assertEquals("An Nguyen", cnAt(source));
        assertEquals("Existing User", cnAt(occupied));
    }

    @Test
    void escapesSpecialCharactersInRdn() throws Exception {
        String uid = "doe, jane";

        Name oldDn = userDn("ou=people", uid);
        Name newDn = userDn("ou=alumni", uid);

        // Add fixture with a full DN built from the escaped RDN.
        server.add(person(
                oldDn + "," + BASE, uid, "Jane Doe", "Doe"));

        service.moveToAlumni(uid);

        assertEquals("Jane Doe", cnAt(newDn));
        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(oldDn)
        );
    }

    @Test
    void rejectsMoveWhenSourceDoesNotExist() {
        Name missing = userDn("ou=people", "ghost");
        Name target = userDn("ou=alumni", "ghost");

        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.rename(missing, target)
        );

        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(target)
        );
    }
}
```

### Analyzing Expected Results

| Test | What It Proves | Why It Matters |
| --- | --- | --- |
| `renamesRdnWithinSameOu` | New DN is readable, old DN is gone, `cn` is preserved | Changing RDN differs from updating display name |
| `movesToAlumniButReferencesNeedSeparateUpdate` | Move succeeds, `member` still holds old DN until updated separately | There is no automatic transaction covering all references |
| `rejectsCollisionWithoutOverwritingTarget` | Target already exists → server rejects and both entries remain intact | Prevents data loss on DN collisions |
| `escapesSpecialCharactersInRdn` | UID containing a comma builds a valid DN and moves cleanly | Avoids splitting DNs via string operations |
| `rejectsMoveWhenSourceDoesNotExist` | Move fails and no new entry is created | Detects missing source instead of falsely succeeding |

Because these tests run on UnboundID, results reflect that server's behavior. For Active Directory, OpenLDAP with ACLs, referrals, or custom schemas, verify both move operations and policies against an **LDAP server compatible with the target environment**. Never run practice exercises against a shared directory.

## 7. Group References and Consistency After Changing a DN

A group entry may store:

```ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: reviewers
member: uid=an,ou=people,dc=example,dc=org
```

When `uid=an` moves to `ou=alumni`, the `member` value may still contain the old DN. Whether the server updates it automatically depends on referential integrity/refint features, overlays/plugins, configuration, and group mechanics. Never assume `memberOf` is always precomputed or auto-fixed on every server.

### For Groups with Multiple Members

**Do not use `REPLACE_ATTRIBUTE` with a single value** when a group has multiple `member` values; doing so overwrites all other members. Instead, search for every group referencing the old DN and update each group in a controlled manner.

Example of a single LDAP Modify request adding the new DN and removing the old DN on an identified group:

```java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", newFullDn)),
    new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", oldFullDn))
};

ldapTemplate.modifyAttributes(relativeGroupDn, changes);
```

On an LDAP server conforming to the Modify operation, modifications within **a single request on a single entry** are applied atomically or rejected together per server rules. However, that **does not** form a shared transaction with the earlier rename operation, nor does it make updating multiple groups atomic.

If the group already contains the new DN, `ADD` may be rejected for duplicate value; if the group no longer has the old DN, `REMOVE` may fail. A reconciliation workflow should read current state, apply only the missing changes, and re-verify. Under restrictive ACLs, ensure the bind identity has read/write permission on `member` for the specific group rather than escalating to administrative privileges.

### Other Sources of References

Besides `groupOfNames.member`, there may be:

- Groups or roles storing DNs under different schema attribute names.
- Applications storing DNs in databases, caches, or tokens/claims.
- ODM mappings referencing DNs in Java objects.
- Access control lists, rules, or provisioning workflows depending on OU.
- Services relying on `memberOf` or server-maintained group relationships.

Therefore, **inventory references** before assuming updating a single group is enough. Do not log full user data during reconciliation; log request IDs, policy-protected DNs, and per-step status.

## 8. Common Errors When Renaming and Moving

| Symptom | Possible Cause | Diagnostic Action |
| --- | --- | --- |
| `NameNotFoundException` | Missing source/target parent, or DN suffix duplicated | Compare relative DN with `ContextSource.setBase(...)`; verify OU |
| `NameAlreadyBoundException` | Target DN already exists | Do not overwrite; treat as collision/race per business rules |
| `InvalidNameException` | Unescaped RDN or malformed DN | Use `LdapNameBuilder`/`LdapName` instead of string concatenation |
| `NoPermissionException` | Bind account lacks rename or cross-OU move permission | Check source ACLs, target ACLs, and Modify DN rights on target server |
| Rename succeeds but user disappears from group | `member` still points to old DN, or server lacks refint | Search references by old DN and update cleanly |
| After rename, app still searches old OU | Repository search base/scope or cache not updated | Check query base, scope, and cache invalidation |
| RDN attribute differs from expected | *deleteOldRDN* policy, schema, or server implementation | Re-read `uid` after rename; establish clear contract |
| Cross-subtree move fails | Server does not support cross-naming-context moves/referrals | Check DSA boundaries and target server documentation |
| Rename times out / connection drops | Unclear whether server completed the operation | Re-read both source and target DNs before deciding to retry |
| Single test passes but suite fails | Leftover entries/groups or duplicate DNs across tests | Use isolated server/namespace, cleanup, and fixture re-seeding |

### Do Not Retry Blindly

A Modify DN command may have been processed by the server right before the client lost the connection. Immediately retrying `rename(oldDn,newDn)` can fail with `noSuchObject` because the source DN is already gone. Re-query **both the old DN and the new DN** over a fresh connection, verify identity/attributes or a stable ID, and then decide whether to recover, continue updating references, or queue for manual intervention. Seeing "old absent, new present" is insufficient if another actor could have created the target DN; verify it is the exact expected entry via a trusted identifier.

### Be Extra Careful When Moving an OU

Moving an OU with many child entries affects **the DNs of every descendant** and potentially a huge number of references. This lab intentionally moves **a single leaf entry** to minimize risk. Subtree moves require an inventory tool, ACL/referral/schema checks, a downtime or synchronization plan, monitoring, and an approved rollback procedure. Never copy exercise code to run against a production OU.

## 9. Security and Testing Beyond UnboundID

The tests here use `ldap://127.0.0.1` and dummy credentials. They verify basic LDAP protocol flows against UnboundID, but they do not prove:

- **LDAPS/StartTLS:** valid certificates, hostname verification, truststore configuration, handshake failures.
- **Production ACLs:** whether the real account has permission to rename in the old OU, move into the target OU, or update groups.
- **Pooling:** whether contexts are reused under the right identity and closed/returned to the pool properly.
- **Server-specific behavior:** referential integrity overlays, group membership, password policies, matching rules, referrals.
- **Business authorization:** whether user A is allowed to move user B's entry.

Combine four layers of testing:

1. **Unit tests:** validators, permitted OU list, business authorization, retry/compensation decisions.
2. **UnboundID integration tests:** DNs, basic schema, rename/move, collisions, postconditions, group modify calls.
3. **Production-like LDAP integration tests:** ACLs, TLS, refint, moves across real branches, failure modes.
4. **Operational rehearsal:** auditing, observability, data reconciliation, and compensation plans in an isolated test environment.

Use test accounts with least privilege matching each scenario. Never test moves on a corporate directory without explicit authorization and an isolated test environment. Never disable certificate verification to force TLS tests to pass; never write passwords or sensitive attributes to logs.

## 10. Extension Exercises by Difficulty

1. **Rename RDN:** create `uid=binh` in `ou=people` and rename to `uid=binh-2`; check the new DN, old DN, `cn`, `sn`, and `uid` attribute after rename.
2. **Restricted move:** add `ou=contractors` and whitelist allowed destinations. Write a unit test rejecting any non-whitelisted OU before calling LDAP.
3. **Special RDNs:** use a UID containing commas, plus signs, and spaces per DN rules; verify `LdapNameBuilder` builds a valid DN and the move succeeds.
4. **Occupied target:** attempt to move an entry onto an already-occupied DN; confirm neither entry is overwritten.
5. **Multi-valued references:** give a group three `member` entries; move one user to another OU and update only that one value while preserving the other two members.
6. **Failure after rename:** simulate an exception during the group update step, design a `PENDING_REFERENCE_UPDATE` state, and build an idempotent reconciliation task.
7. **ACL enforcement:** run the same operation with a read-only account and an account with Modify DN permission on a server with real ACLs; verify errors and post-operation state.
8. **Auditing:** design an audit event containing request ID, actor, old/new DN, completed step, outcome, and redacted error code.
9. **Resilience:** simulate a connection drop after sending rename; write logic that re-reads source/target and verifies a stable ID before retrying.

### Acceptance Checklist

- [ ] Compute source/target DNs accurately from the `ContextSource` base without duplicating the suffix.
- [ ] Escape RDNs using a builder; never concatenate untrusted values.
- [ ] Restrict target OUs and enforce actor business authorization.
- [ ] Validate source/target parent and handle collisions.
- [ ] Execute Modify DN on a test LDAP server and verify the new DN is readable.
- [ ] Confirm old DN is gone and attributes are preserved per contract.
- [ ] Inventory and update group references and dependent systems.
- [ ] Record partial-update states and support reconciliation/compensation.
- [ ] Ensure isolated tests, synthetic fixtures, cleanup, and safe logging.
- [ ] Verify ACL/TLS/referral/overlay behavior on an environment-appropriate LDAP server.

**Completion criteria:** learners can explain the difference between renaming an RDN, moving an entry, and modifying attributes; implement `LdapTemplate.rename(...)` with safely constructed relative DNs; verify before/after state on a test LDAP server; handle occupied targets, group references, and partial update failures; and recognize the boundary between UnboundID integration tests and production LDAP requirements.
