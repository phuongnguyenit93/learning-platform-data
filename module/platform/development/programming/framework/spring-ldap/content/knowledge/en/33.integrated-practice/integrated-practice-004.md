# Integrated Practice: Updating Multi-Valued Attributes with DirContextAdapter in Spring LDAP

## Objectives and Learning Outcomes

This is an integrated practice lab in the **Spring LDAP** module. You will combine DNs, schemas, filters/searches, `ContextSource`, `LdapTemplate`, `LdapClient`, ODM, authentication, TLS, pooling, error handling, and testing to build a realistic operation: **managing the values of the `member` attribute on an LDAP group without losing existing members**.

After completing this lesson, you will be able to:

1. Distinguish single-valued and multi-valued attributes, and understand why `member` stores multiple **full DNs**.
2. Use `LdapTemplate.lookupContext(Name)` to load an entry and obtain a `DirContextOperations` instance implemented by `DirContextAdapter`.
3. Choose appropriately among `addAttributeValue`, `removeAttributeValue`, and `setAttributeValues`, and avoid misusing `setAttributeValue`.
4. Inspect `getModificationItems()` and understand how the adapter tracks diffs in **update mode**.
5. Test duplicate values, equivalent DNs, the last member, ACLs, concurrent writes, and LDAP errors.
6. Practice safely with LDAPS/StartTLS, least-privilege accounts, properly escaped DNs, and Spring-managed connections.

> **Scope:** this exercise uses a test directory under `dc=example,dc=org`. Never send these write operations to a production LDAP directory. Every LDAP server has its own schema, matching rules, and ACLs; run integration tests before operating in production.

## 1. Problem Statement: Adding, Removing, and Replacing Group Members

The application manages a `cn=developers` group. Initially, the group has two members: `lan` and `nam`. The requirements are to add `mai` while preserving existing values, add `mai` again without creating a duplicate, and then remove only `nam`.

```text
dc=example,dc=org                      <- ContextSource base
├── ou=people
│   ├── uid=lan
│   ├── uid=nam
│   └── uid=mai
└── ou=groups
    └── cn=developers
        member: uid=lan,ou=people,dc=example,dc=org
        member: uid=nam,ou=people,dc=example,dc=org
```

| State | Expected `member` List |
| --- | --- |
| Initial | `lan`, `nam` |
| After `addMember("developers", "mai")` | `lan`, `nam`, `mai` |
| Add `mai` again | Still `lan`, `nam`, `mai` |
| Remove `nam` | `lan`, `mai` |
| Attempt to remove the last member of `groupOfNames` | Rejected because `member` requires at least one value |

### LDIF Fixture

Import the data below into a test directory supporting the standard `inetOrgPerson` and `groupOfNames` schemas:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen

dn: uid=nam,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Tran
sn: Tran

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Pham
sn: Pham

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=nam,ou=people,dc=example,dc=org
```

**Regarding schema:** `groupOfNames` requires `cn` and **at least one** `member`. Some deployments use `groupOfUniqueNames`/`uniqueMember` or Active Directory's group model; do not hard-code `member` for them without checking the schema. LDAP does not guarantee a stable order for the set of `member` values.

## 2. Multi-Valued Attributes and the Three LDAP Modify Operations

An LDAP entry holds attributes; the schema specifies whether an attribute may carry multiple values. A `member` value is a **DN**, such as `uid=lan,ou=people,dc=example,dc=org`; it differs from the `uid` attribute which holds only `lan`. A DN uniquely locates an entry, whereas `uid` can exist in two different OUs.

| LDAP Modify Operation | Meaning | Use Case |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add value(s) to an attribute | Adding a new member |
| `DirContext.REMOVE_ATTRIBUTE` | Remove specified value(s) or the whole attribute | Removing a member |
| `DirContext.REPLACE_ATTRIBUTE` | Replace the attribute's value set | Syncing the full list from a source of truth |

`DirContextAdapter` provides higher-level methods:

- `addAttributeValue("member", dn)` adds a value if not already present.
- `removeAttributeValue("member", dn)` removes the matching value.
- `setAttributeValues("member", values)` sets the entire desired value set, unordered by default.
- `setAttributeValue("member", dn)` sets a single value; **do not use it to add** if you want to keep other members.

In **update mode**, the adapter tracks the original data and modified data, then generates `ModificationItem[]` via `getModificationItems()`. Each `addAttributeValue` call does not necessarily map 1-to-1 to a single `ADD_ATTRIBUTE` in every case; inspect the modifications array when analyzing concurrency.

## 3. Configuring Spring LDAP for Practice

Assume a Spring Boot application with Spring LDAP dependencies, using a test account authorized only to read users and modify `member` on allowed groups.

```yaml
spring:
  ldap:
    urls: ldaps://ldap-test.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_WRITER_DN}
    password: ${LDAP_WRITER_PASSWORD}
```

These secrets come from environment variables or a secret manager; never commit real values. Configure the truststore/SSL properly to **verify the LDAP server's certificate and hostname**; never disable TLS verification. If using StartTLS, configure a dedicated strategy and control pooling; never use unprotected simple-bind connections.

With `ContextSource` base `dc=example,dc=org`:

- `cn=developers,ou=groups` is the **relative DN** passed to `LdapTemplate` for lookup/modify.
- `uid=mai,ou=people,dc=example,dc=org` is the **full DN**, stored as a `member` value.
- The caller must be authorized to manage the group, enforced at the service/API layer; LDAP ACLs on the bind account serve as the next defense layer.
- `LdapTemplate` manages contexts synchronously per operation, reducing `DirContext` leak risk; do not hold contexts across requests or threads.

## 4. Read – Modify – Write Flow

```mermaid
sequenceDiagram
    participant S as GroupMembershipService
    participant T as LdapTemplate
    participant D as LDAP server
    S->>T: lookupContext(relative groupDn)
    T->>D: Lookup group entry
    D-->>T: initial member values
    T-->>S: DirContextOperations / DirContextAdapter
    S->>S: addAttributeValue("member", full Name)
    S->>S: getModificationItems()
    alt No changes
        S-->>S: No-op, return false
    else Has changes
        S->>T: modifyAttributes(context)
        T->>D: LDAP modify
        D-->>T: Success or schema/ACL error
        T-->>S: Return true or exception
    end
```

`lookupContext(Name)` returns `DirContextOperations`, typically a `DirContextAdapter` created by `DefaultDirObjectFactory`. The adapter already holds the DN and a snapshot of the entry in **update mode**, ready for `modifyAttributes(context)`. Do not instantiate an empty `new DirContextAdapter()` to update an existing entry, as it lacks the original state and required DN.

`modifyAttributes(DirContextOperations)` extracts the DN and `ModificationItem[]` from the adapter to perform the LDAP modify. Using `rebind` on the entire entry to add a single value is unnecessary and can unintentionally affect other attributes.

## 5. Complete Service: Adding a Member

Use `LdapNameBuilder` instead of concatenating raw strings to form DNs. `add(String key, Object value)` builds syntactically valid RDNs and escapes special characters in `uid`/`cn`; however, escaping **does not replace authorization**.

```java
package example.directory.group;

import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GroupMembershipService {
    private static final String GROUPS_BASE = "ou=groups";
    private static final String DIRECTORY_ROOT = "dc=example,dc=org";

    private final LdapTemplate ldap;

    public GroupMembershipService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public boolean addMember(String groupCn, String userUid) {
        Name groupDn = groupRelativeDn(groupCn);
        Name memberDn = memberFullDn(userUid);

        // Caller must be authorized to modify the group; member must be a valid user.
        DirContextOperations group = ldap.lookupContext(groupDn);
        group.addAttributeValue("member", memberDn);

        if (group.getModificationItems().length == 0) {
            return false; // Already a member, no write needed.
        }
        ldap.modifyAttributes(group);
        return true;
    }

    private Name groupRelativeDn(String cn) {
        requirePart(cn, "groupCn");
        return LdapNameBuilder.newInstance(GROUPS_BASE)
            .add("cn", cn).build();
    }

    private Name memberFullDn(String uid) {
        requirePart(uid, "userUid");
        return LdapNameBuilder.newInstance(DIRECTORY_ROOT)
            .add("ou", "people")
            .add("uid", uid).build();
    }

    private static void requirePart(String value, String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(label + " is required");
        }
    }
}
```

**Key points to master:**

1. `groupRelativeDn("developers")` → `cn=developers,ou=groups`; `memberFullDn("mai")` → `uid=mai,ou=people,dc=example,dc=org`.
2. `lookupContext` returns an object holding a snapshot. `addAttributeValue` only mutates the adapter's local state and **has not written to the server yet**.
3. `getModificationItems()` indicates whether there are changes to write; adding an already-present DN can be a no-op.
4. Only `ldap.modifyAttributes(group)` actually writes to the directory. If the server rejects due to schema/ACL, it throws an exception; never return `true` before the call succeeds.
5. The service does not cache `DirContextOperations` or pass it to asynchronous tasks. For independent updates across requests, each request performs its own lookup/modify at its point in time.

**Limitation of the example:** building a member DN from `uid` works only for this fixture's layout. If users can reside in different OUs, search for the entry within the allowed branch first and use its **actual full DN**. Never let clients submit arbitrary DNs without checking authorization and permitted modification scope.

## 6. DNs Are Special Values: Using `Name` to Avoid False Duplicates

Two strings representing a DN may differ in RDN attribute casing or whitespace yet denote the exact same distinguished name. Plain string comparison gets this wrong:

```text
DN stored on server:
  uid=lan,ou=people,dc=example,dc=org

DN passed to API:
  UID=lan, OU=people, DC=example, DC=org

String.equals(...)    -> two strings with different characters
Name/LdapName equality -> can represent the same DN structure
```

`DirContextAdapter` has special handling for `javax.naming.Name`. When `addAttributeValue`, `removeAttributeValue`, `setAttributeValue`, or `setAttributeValues` receives a `Name`, the adapter applies **DN comparison semantics** to compute diffs—an important advantage when updating group memberships.

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapUtils;

DirContextOperations group = ldap.lookupContext(
    LdapUtils.newLdapName("cn=developers,ou=groups"));

Name sameLan = LdapUtils.newLdapName(
    "UID=lan, OU=people, DC=example, DC=org");
group.addAttributeValue("member", sameLan);

// When fixture already contains an equivalent DN: no modifications generated.
int modifications = group.getModificationItems().length;
```

This short snippet assumes `ldap` is an `LdapTemplate` inside a service. When comparing **non-DN** values (such as `mail` or `telephoneNumber`), use the corresponding data type and schema matching rules rather than converting them into `Name`.

**Note:** the adapter can recognize two equivalent DNs during diff calculation, yet the LDAP server still enforces its own rules. Test against each server (OpenLDAP, Active Directory, 389 Directory Server, etc.) with real data, especially when returned attributes have different normalized DN formatting.

## 7. Next Practice: Removing Exactly One Member

Insert the following method **into the same `GroupMembershipService` class from Section 5** (which already has the DN helpers and `ldap` field):

```java
public boolean removeMember(String groupCn, String userUid) {
    Name groupDn = groupRelativeDn(groupCn);
    Name memberDn = memberFullDn(userUid);
    DirContextOperations group = ldap.lookupContext(groupDn);

    // Capture count before modifying for schema checking.
    String[] originalMembers = group.getStringAttributes("member");

    group.removeAttributeValue("member", memberDn);
    if (group.getModificationItems().length == 0) {
        return false; // Value does not exist in visible data.
    }

    // groupOfNames requires at least one remaining member.
    if (originalMembers == null || originalMembers.length <= 1) {
        throw new IllegalStateException(
            "Cannot remove the last member from groupOfNames"
        );
    }

    ldap.modifyAttributes(group);
    return true;
}
```

`removeAttributeValue("member", memberDn)` requests removing only the **specified value**, leaving all other values intact. With our fixture:

```text
Before:
  member: uid=lan,ou=people,dc=example,dc=org
  member: uid=nam,ou=people,dc=example,dc=org
  member: uid=mai,ou=people,dc=example,dc=org

Call removeMember("developers", "nam")

After:
  member: uid=lan,ou=people,dc=example,dc=org
  member: uid=mai,ou=people,dc=example,dc=org
```

The client-side count check **only improves error messages**; it does not guarantee correctness when two removal requests run concurrently. The server still enforces the mandatory schema; if two requests both read a two-member group and each removes one person, the server may accept one operation and reject the other. Never translate an LDAP rejection exception into "already removed".

In particular, if the bind account **cannot read the `member` attribute** yet has modify permission, local data may omit values. `removeAttributeValue` on the adapter will treat the attribute as absent and **produce no changes**, even though the server stores it. In that case, fix the ACL/returning attributes or use `ModificationItem` directly per business contract rather than concluding the user is not a member.

## 8. Replacing the Entire Value Set: `setAttributeValues`

Some use cases differ from "add one person": an authoritative data source dictates that the group must contain **exactly** `lan` and `mai`, and nobody else. In that scenario, `setAttributeValues` fits because the intent is to synchronize the **entire set**.

Add this method to `GroupMembershipService`:

```java
import java.util.Set; // Place import at the top of the Java file.

public boolean replaceMembers(String groupCn, Set<String> userUids) {
    if (userUids == null || userUids.isEmpty()) {
        throw new IllegalArgumentException(
            "groupOfNames requires at least one member"
        );
    }

    Name[] desired = userUids.stream()
        .map(this::memberFullDn)
        .distinct()
        .toArray(Name[]::new);

    DirContextOperations group = ldap.lookupContext(
        groupRelativeDn(groupCn));
    group.setAttributeValues("member", desired);

    if (group.getModificationItems().length == 0) {
        return false;
    }
    ldap.modifyAttributes(group);
    return true;
}
```

In Java, `import java.util.Set;` must be placed at the top of the source file when assembling the example. Calling:

```java
replaceMembers("developers", Set.of("lan", "mai"));
```

sets the group's `member` set to those two DNs. If `nam` was previously in the group, `nam` is removed. This is **intentional** when synchronizing the entire list; never use it for an "add a member" endpoint.

### Ordering, Duplicates, and Empty Values

- `setAttributeValues("member", desired)` is **order-insensitive** by default; an array that only reorders values does not necessarily generate modifications. LDAP group membership is typically treated as a set, not a positional list.
- An overload `setAttributeValues(name, values, boolean orderMatters)` exists when an application genuinely has an attribute where order matters; enable it only when **the schema and server** support that semantics.
- Use `Name[]` for DN-valued `member` so the adapter compares values accurately.
- Per the API, passing `null` or an empty array **removes the attribute**. For `groupOfNames`, `member` is mandatory, so the server may reject that operation with a schema violation.
- `setAttributeValues` may produce one or more `ModificationItem` entries to represent the diff; **do not assume it always emits a single `REPLACE_ATTRIBUTE`** without verifying actual output.

### Avoiding Confused Intents

| Business Requirement | Method to Use | Risk If Chosen Wrongly |
| --- | --- | --- |
| Add a member | `addAttributeValue` | Using `setAttributeValue` can wipe existing members |
| Remove a member | `removeAttributeValue` | Using `setAttributeValues` from an incomplete snapshot can remove others by mistake |
| Sync the entire list | `setAttributeValues` | Using `addAttributeValue` leaves stale members behind |
| Edit single-valued `description` | `setAttributeValue` | No need for membership-style handling |

## 9. Inspecting `ModificationItem[]` and Snapshot Limitations

After calling a mutator, `DirContextAdapter` tracks unsaved changes. You can inspect them:

```java
import javax.naming.directory.ModificationItem;

DirContextOperations ctx = ldap.lookupContext(
    groupRelativeDn("developers"));
ctx.addAttributeValue("member", memberFullDn("mai"));

ModificationItem[] changes = ctx.getModificationItems();
String[] names = ctx.getNamesOfModifiedAttributes();

// Send LDAP modify only when changes exist.
if (changes.length != 0) {
    ldap.modifyAttributes(ctx);
}
```

The example uses helpers from `GroupMembershipService`. `getNamesOfModifiedAttributes()` can confirm that **only `member`** is being modified. However, **never log raw `ModificationItem[]`** in production if it contains DNs/attributes with personal data.

### Calling `update()` on the Adapter Does Not "Save to the Server"

`DirContextAdapter.update()` clears tracked changes on the adapter, updates local state, and leaves `getModificationItems()` empty. It **does not replace `ldap.modifyAttributes(ctx)`**. Accidentally calling `ctx.update()` before passing modifications to `LdapTemplate` can discard the changes to be sent.

Correct flow:

```text
lookupContext()
  -> addAttributeValue()/removeAttributeValue()/setAttributeValues()
  -> getModificationItems() (can be used for inspection)
  -> ldap.modifyAttributes(ctx)
  -> lookupContext() again to verify server state
```

Never reuse an old adapter to write multiple times across requests. After a modify, server data may have been changed by someone else; **re-lookup** before applying new changes.

### Concurrent Writes and Lost Update Risk

Two parallel operations may read the same snapshot:

```text
T0: Group currently has members {lan, nam}
T1: Request A reads {lan, nam}, intends to add mai
T2: Request B reads {lan, nam}, intends to add binh
T3: A writes modifications
T4: B writes modifications computed from stale snapshot
T5: Final state depends on modification type, server, and conflict
```

When the goal is simply to **add or remove one value** and avoid overwriting concurrent requests, inspect the `ModificationItem[]` produced by the adapter. If the operation actually replaces the entire attribute, concurrent requests can cause a **lost update**. When concurrent updates are a core business requirement, consider **direct single-value LDAP modify ADD/REMOVE** or conditional updates/assertion controls if supported by the directory.

Do not treat the client-side **read → modify** sequence as a multi-step ACID transaction. The server applies a single LDAP Modify request per LDAP protocol rules, but the overall workflow of lookup, authorization check, write, and re-read is subject to races.

## 10. When to Use `ModificationItem` Directly

`DirContextAdapter` is convenient when you want to **read an entry, make business-level changes, and let the framework compute the diff**. However, sometimes you know the exact LDAP operation to send and **do not need to read the current value set**.

Example: adding a specific DN using `ADD_ATTRIBUTE`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

void addMemberDirectly(String groupCn, String uid) {
    Name groupDn = groupRelativeDn(groupCn);
    Name personDn = memberFullDn(uid);

    ModificationItem change = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", personDn.toString())
    );
    ldap.modifyAttributes(
        groupDn, new ModificationItem[] {change});
}
```

This illustrative method sits in a service that already has `ldap` and DN helpers. It sends a **value-addition operation** without fetching all `member` values to the client first.

**Trade-offs:**

- If the DN is already a member, the LDAP server may return **attribute or value exists**, instead of returning `false` as a no-op like the adapter-based service. Handle errors per contract; do not catch every exception and assume "already a member".
- If removing a value with `REMOVE_ATTRIBUTE` when the value is absent, the server may return **no such attribute**; decide whether to treat that as idempotent or surface it to the caller.
- Direct operations can reduce stale-snapshot risk when updating the same attribute, but they do not replace **authorization, schema, referential integrity**, or directory concurrency constraints.
- Group operations also relate to whether the user exists. The LDAP server might **not** automatically guarantee that a DN in `member` points to a valid entry; validate at the business layer if required.

### Comparing Approaches

| Approach | When Suitable | Caveats |
| --- | --- | --- |
| `lookupContext` → `addAttributeValue` → `modifyAttributes(ctx)` | Need to read the group, skip write if already present, combine multiple changes | Snapshot-based; watch concurrency and attribute visibility |
| `lookupContext` → `setAttributeValues` → `modifyAttributes(ctx)` | Want to replace the **entire** value set from an authoritative source | May remove newly added values created in the meantime |
| `ldap.modifyAttributes(dn, ModificationItem[])` | Know the exact LDAP ADD/REMOVE/REPLACE needed | Server decides duplicate, missing-value, and schema errors |
| `LdapClient.modify(dn).attributes(items).execute()` | Want Spring LDAP's fluent modify API | Requires a Spring LDAP version supporting `LdapClient` |
| ODM Repository `save(entity)` | Full CRUD on mapped entities | Does not naturally express "add only one member" by default |

Some **operational** attributes are not returned by a default lookup even when they hold values. In such cases, `removeAttributeValue` on the adapter may have no effect because the adapter does not see the old value. Spring LDAP documentation recommends explicitly requesting the attribute on lookup or using `ModificationItem` directly. The same principle applies when ACLs hide attributes or results are incomplete.

## 11. Integration Testing: Verifying State After Writes

A unit test mocking `LdapTemplate` only proves the service calls the API; an **integration test** against an LDAP server verifies schema, DN equality, duplicate handling, modify results, and ACLs. Use a test LDAP directory/container with the LDIF fixture from Section 1, resetting and reloading fixtures before each test needing isolation.

### Testing Add / Duplicate / Remove

Example using Spring Boot Test, JUnit 5, and `GroupMembershipService` from the previous sections:

```java
package example.directory.group;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapUtils;

@SpringBootTest
class GroupMembershipIntegrationTest {
    @Autowired GroupMembershipService service;
    @Autowired LdapTemplate ldap;

    private Set<Name> members() {
        DirContextOperations ctx = ldap.lookupContext(
            LdapUtils.newLdapName("cn=developers,ou=groups"));
        String[] values = ctx.getStringAttributes("member");
        assertNotNull(values, "Fixture group must have member attribute");
        return Arrays.stream(values)
            .map(LdapUtils::newLdapName)
            .collect(Collectors.toSet());
    }

    private Name person(String uid) {
        return LdapUtils.newLdapName(
            "uid=" + uid + ",ou=people,dc=example,dc=org"
        );
    }

    @Test
    void addThenRemoveOnlyChangesRequestedMembership() {
        // Initial fixture: lan and nam, without mai.
        assertEquals(Set.of(person("lan"), person("nam")), members());

        assertTrue(service.addMember("developers", "mai"));
        assertEquals(
            Set.of(person("lan"), person("nam"), person("mai")),
            members()
        );

        // mai already present: adapter produces zero modifications.
        assertFalse(service.addMember("developers", "mai"));
        assertEquals(3, members().size());

        assertTrue(service.removeMember("developers", "nam"));
        assertEquals(Set.of(person("lan"), person("mai")), members());

        // Removing again does not drop remaining values.
        assertFalse(service.removeMember("developers", "nam"));
        assertEquals(Set.of(person("lan"), person("mai")), members());
    }
}
```

**Test conditions:** `person(uid)` is only for test fixtures with simple test-controlled UIDs; never use that string concatenation for request input. `members()` uses `Set<Name>` so it does not depend on the order of `member` values returned by the LDAP server. If tests run multiple times against the same directory without resetting fixtures, tests will fail because state has changed—which is expected behavior for write integration tests.

### Testing Equivalent DNs and Full Set Replacement

You can add these to the same test class after **restoring the initial fixture**:

```java
@Test
void equivalentDnIsNotAddedTwice() {
    // Fixture already has uid=lan,ou=people,...
    DirContextOperations group = ldap.lookupContext(
        LdapUtils.newLdapName("cn=developers,ou=groups"));
    group.addAttributeValue(
        "member",
        LdapUtils.newLdapName(
            "UID=lan, OU=people, DC=example, DC=org")
    );

    assertEquals(0, group.getModificationItems().length);
    assertEquals(2, members().size());
}

@Test
void replaceMembersSetsExactlyTheExpectedSet() {
    assertTrue(service.replaceMembers(
        "developers", Set.of("lan", "mai")));

    assertEquals(Set.of(person("lan"), person("mai")), members());
    assertFalse(service.replaceMembers(
        "developers", Set.of("lan", "mai")));
}
```

These two tests illustrate two distinct aspects: one tests **DN comparison before writing**, and the other tests **actual state after LDAP modify**. Group data should be reset before each test to prevent cross-test interference.

### Required Negative Scenarios

| Test | Operation | Expectation |
| --- | --- | --- |
| Group DN does not exist | `lookupContext` on `cn=missing` | Throws appropriate exception; does not auto-create the group |
| User DN does not exist | Attempt to add a DN pointing to no entry | Business layer rejects if policy requires; do not assume server enforces referential integrity |
| Group lacks write permission | Use read-only service account | Server rejects modify; group data unchanged |
| Add duplicate member | Call add when DN is already in the set | Adapter creates zero modifications; method returns `false` |
| Remove absent member | Call remove with non-existent DN | Method returns `false` based on full snapshot |
| Remove last member | Use a `groupOfNames` with only one `member` | Service blocks it; server must also enforce schema |
| Replace with empty set | `replaceMembers(group, Set.of())` | Blocked before calling LDAP |
| DN with commas/special chars in RDN | Use `LdapNameBuilder` helper | Produces valid DN syntax; no RDN injection |
| Concurrent updates | Two requests adding/removing different members | Verify actual behavior and conflict resolution policy |
| Connection failure after lookup | Simulate LDAP timeout/unavailable before modify | Returns appropriate error; does not report success |
| Invalid TLS certificate | Connect via LDAPS to untrusted test server | Does not bind/send secrets, does not skip TLS checks |

### Verifying with LDAP Tools

After running tests or operations in an authorized environment, use `ldapsearch` to read **actual server state directly**:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=test-reader,ou=service-accounts,dc=example,dc=org" \
  -W \
  -b "cn=developers,ou=groups,dc=example,dc=org" \
  -s base \
  "(objectClass=groupOfNames)" cn member
```

`-W` prompts for the password interactively; **never** pass a password via `-w` or in CI logs. `ldapsearch` uses its own TLS trust configuration, so CLI success does not prove the JVM truststore is configured properly. Likewise, do not treat CLI output as proof that Spring updated the attribute if `ldapsearch` hits a different account or replica.

## 12. Error Handling and Consistency

The workflow of reading a group, checking permissions, modifying `member`, saving, and reading back consists of **multiple steps**; there is no single ACID transaction spanning the entire workflow. The LDAP server applies each Modify request per protocol rules, yet data can change between lookup and modify.

| Failure | Where It Occurs | Resolution |
| --- | --- | --- |
| Group does not exist | `lookupContext` | Report resource not found; do not auto-create group |
| Wrong DN or wrong base | Constructing DN or lookup | Cross-check `ContextSource` root vs. relative/full DN |
| ACL denies reading `member` | Lookup returns incomplete data | Do not treat invisible attributes as non-existent |
| ACL denies writing group | Modify | Return authorization error; check bind account ACLs |
| Schema violation | Removing last member, replacing with empty `member` | Preserve `groupOfNames` constraints |
| Duplicate or missing value | Direct ADD/REMOVE | Distinguish idempotency from directory errors |
| Timeout or lost connection | Lookup or modify | Re-read state before retrying if outcome is indeterminate |
| Reader secret expired | Bind | No anonymous fallback; fix configuration/secret |

**Indeterminate outcome:** the server may have applied the Modify before the connection dropped ahead of the client receiving the response. Immediately retrying a direct `ADD_ATTRIBUTE` can trigger a duplicate error. Therefore, before retrying after a timeout, check fresh server state or design explicit idempotency rules.

### API Result Contract

- `true` from `addMember`: a change was written successfully (can return `204 No Content`).
- `false`: DN was already present per full snapshot, no write needed (can still return `204` under idempotent semantics).
- Exception: do not confirm success; classify authorization/schema/not-found/temporary outage errors to return `403`, `404`, `409`, or `503` as appropriate.

Never report success merely because `addAttributeValue` ran: that only updates the local adapter; **`ldap.modifyAttributes` is what sends the change to the server**.

Logs should follow a controlled schema:

```text
event=ldap_group_membership_change
operation=add_member
outcome=success | no_change | failure
group_area=managed_groups
request_id=<server-generated-id>
duration_ms=<number>
error_category=<controlled-category-if-needed>
```

Never write LDAP bind account passwords, user passwords, raw `ModificationItem[]`, or unnecessary sensitive DNs into logs or traces. Emit separate metrics for lookup/modify latency, LDAP error counts, timeouts, and pool wait time.

## 13. Security and Operations in Real Applications

### 13.1. Group Membership Can Grant Privileges

Adding a DN to `member` can grant a user privileges from that group in downstream systems. Therefore, the API must:

1. Authenticate the caller and verify they are **authorized to modify this specific group**, rather than accepting arbitrary group DNs from requests.
2. Only allow adding users from approved directory branches; verify the member DN points to a valid entry if business logic requires it.
3. Bind with a service account whose ACL **only modifies `member` on managed groups**, never an LDAP admin account.
4. Use `LdapNameBuilder` for DNs and `LdapQueryBuilder` for search filters instead of raw input concatenation.
5. Use LDAPS or StartTLS with certificate/hostname verification; never log secrets or downgrade connections when TLS fails.

### 13.2. Do Not Mistakenly Modify `memberOf` on Users

Many directories maintain a backlink attribute such as `memberOf`, typically managed by the server/plugin from the group's `member` list. It may be operational/read-only. With `groupOfNames`, to update membership, **modify `member` on the group entry**; never assume you can call `setAttributeValues("memberOf", ...)` on a user entry.

### 13.3. Context Lifecycle and Pooling

`LdapTemplate.lookupContext` and `modifyAttributes` are synchronous operations where Spring manages the JNDI context. Never hold `DirContextOperations` as a session-scoped field shared across requests. If writing raw JNDI, always close `NamingEnumeration` and `DirContext` in a `finally` block.

When using a pool, configure `maxTotal`, bounded borrow time, validation/eviction, and monitor active/idle/waiters. Never pool contexts bound under different users if identity varies per request. With StartTLS, avoid **native JNDI pooling** because the connection's TLS/bind state may not be tracked accurately.

### 13.4. Large Groups and Truncated Attribute Values

Some servers, especially with very large groups, cap the number of attribute values returned in one lookup or use ranged retrieval. In those cases, the `member` snapshot from a simple lookup may be **incomplete**. Calling `setAttributeValues` on an incomplete snapshot can accidentally drop other members; prefer direct ADD/REMOVE or server-specific full-retrieval APIs, and write integration tests.

Do not equate "attribute absent from results" with "attribute does not exist": ACLs, operational attributes, and return limits can all affect visibility.

### 13.5. Choosing the Right Abstraction

Spring Data LDAP Repositories suit CRUD/derived queries on ODM entities. For multi-valued updates requiring snapshot reads, DN comparison, and targeted LDAP Modify operations, a service using `LdapTemplate`/`DirContextAdapter` is usually clearer. When a use case only needs a single LDAP ADD or REMOVE, direct `ModificationItem` can be more concise. `LdapClient` also offers a fluent modify API in supported versions, though you do not need to rewrite an entire application around a single API.

## 14. Self-Implementation Practice Exercise

**Problem:** group `cn=reviewers,ou=groups,dc=example,dc=org` uses the `groupOfNames` schema and initially has two members, `uid=an` and `uid=binh`, under `ou=people`.

1. Create a schema-valid LDIF fixture, a test account with read/modify permissions on `member`, and a `ContextSource` configured with TLS.
2. Use `lookupContext` and `getStringAttributes("member")` to retrieve **all** members; explain why `getStringAttribute` is insufficient.
3. Add `uid=chi` with `addAttributeValue`, keeping `an` and `binh`; run it again to verify the no-op.
4. Add the DN `UID=chi, OU=people, DC=example, DC=org` as a `Name`, confirming it is not treated as a new member.
5. Remove only `uid=binh`, then re-read the group to prove `an` and `chi` remain.
6. Use `setAttributeValues` to set the entire member list to `an` and `chi`; verify no modifications are generated if the set already matches.
7. Try removing the last member or replacing with an empty array, and explain the `groupOfNames` schema constraint.
8. Test concurrent writes from two requests, observe `getModificationItems()`, and propose how to prevent lost updates.
9. Simulate an ACL that hides part/all of `member`; explain when direct `ModificationItem` is required.
10. Write an integration test with fixture reset, TLS checks, and verification that secrets do not appear in logs.

### Solution Skeleton

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapUtils;

// Code snippet inside a service that already has LdapTemplate ldap.
Name groupDn = LdapUtils.newLdapName(
    "cn=reviewers,ou=groups"); // Relative to ContextSource base.
Name chiDn = LdapUtils.newLdapName(
    "uid=chi,ou=people,dc=example,dc=org"); // member value DN.

DirContextOperations group = ldap.lookupContext(groupDn);
group.addAttributeValue("member", chiDn);
if (group.getModificationItems().length > 0) {
    ldap.modifyAttributes(group);
}

// Verify with a FRESH read from the server.
DirContextOperations reloaded = ldap.lookupContext(groupDn);
String[] members = reloaded.getStringAttributes("member");
```

For user-supplied data, always build DNs with `LdapNameBuilder` and enforce authorization. The snippet above uses fixed fixture literals to focus on `DirContextAdapter`.

**Passing criteria:** correctly add/remove/sync the set without unintended member loss; compare DNs using `Name`; return success only after LDAP modify; handle schema, errors, and concurrency; protect TLS, secrets, and ACLs.

## 15. Quick Reference and Documentation

| Purpose | API to Remember |
| --- | --- |
| Look up an entry for editing | `LdapTemplate.lookupContext(Name)` |
| Read all string values | `DirContextOperations.getStringAttributes(name)` |
| Add/remove a single value | `addAttributeValue` / `removeAttributeValue` |
| Set the entire value set | `setAttributeValues` |
| Inspect diff before writing | `getModificationItems`, `getNamesOfModifiedAttributes` |
| Send diff to directory | `LdapTemplate.modifyAttributes(DirContextOperations)` |
| Send LDAP ADD/REMOVE directly | `LdapTemplate.modifyAttributes(Name, ModificationItem[])` |
| Build a DN with dynamic RDNs | `LdapNameBuilder` |
| Search a user's DN by attribute | `LdapQueryBuilder` |

Official documentation:

- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): attribute updates, diffs, and DN equality.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html): `addAttributeValue`, `removeAttributeValue`, `setAttributeValues`, and update mode.
- [Spring LDAP — DirContextOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextOperations.html): entry operations interface.
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): `lookupContext` and `modifyAttributes`.
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): building syntactically valid DNs/RDNs.
- [Spring LDAP — FAQ: Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html): limitations when operational attributes are not returned by lookup.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): search base, scope, filters, and escaping.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` and connection security.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): context lifecycle and security identity.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Modify operation, DNs, and attributes.

**Practice conclusion:** separate the three steps **read snapshot → mutate adapter → write LDAP Modify**. `DirContextAdapter` helps detect added/removed multi-valued items and construct modifications from the original state; final correctness still depends on DNs, schema, permissions, live server data, and error/concurrency handling.
