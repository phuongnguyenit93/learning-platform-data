# Distinguishing DN-Based Members from Username-Based Members

In **SPRING_DATA_LDAP**, a Java application uses a Spring Data LDAP repository or `LdapTemplate` to read from and interact with an LDAP directory. A user entry has a DN (*Distinguished Name*), attributes such as `uid`, `cn`, and `objectClass`, and may belong to multiple groups. However, **group members are not necessarily stored using the same identifier format**. Some schemas store the **DN of the member entry**; other schemas store only the **username**.

For example, both values below can refer to user Lan, yet they carry different meanings:

```text
member:    uid=lan,ou=people,dc=example,dc=org
memberUid: lan
```

`member` references **the entry's location in the LDAP tree**. `memberUid` only records the **login name string** according to a POSIX/LDAP convention. Therefore, a program cannot pass the same value as an argument for both membership styles, nor assume both models share the same update rules when a user is renamed or moved to another branch.

This lesson helps you read group schemas accurately, build safe queries with Spring LDAP, distinguish direct membership from nested groups, handle DN/username changes, and test membership logic against a real directory.

## 1. Where Are Users and Groups Stored?

Consider a simple LDAP tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=binh
└── ou=groups
    ├── cn=app-admins
    └── cn=unix-engineering
```

User Lan's entry, for example using the `inetOrgPerson` class:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Details to distinguish:

- **DN**: `uid=lan,ou=people,dc=example,dc=org`, the full name identifying the location of Lan's entry in this LDAP namespace.
- **RDN**: `uid=lan`, the name component relative to the parent entry `ou=people`.
- **Username**: the `uid` attribute value, which is `lan` in this example; other products might use an attribute like `sAMAccountName` or another login identifier.
- **Group**: another LDAP entry containing attributes that define members and constrained by the group's own `objectClass`/schema.

The `uid` attribute name can appear both in the RDN and as the username, but this is only **one way to organize the DIT**. A user could easily have a DN starting with `cn=Lan Nguyen` or reside in a different container. Do not deduce a full DN solely from a username without confirming the naming conventions and actual location.

## 2. Two Typical Group Schemas

### 2.1. `groupOfNames`: Members as DNs

In the common schema under RFC 4519, the `groupOfNames` class stores its member list via the multi-valued `member` attribute. Each value is the **DN** of an entry.

```ldif
dn: cn=app-admins,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app-admins
member: uid=lan,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
```

`groupOfNames` requires `cn` and at least one `member` value under the standard schema. In such a group:

- `member` is a **multi-valued** attribute; each value describes one member.
- Values must be interpreted according to **LDAP DN syntax**, not as plain username strings.
- RDNs of form `uid=...` or `cn=...` can coexist in the same list, provided they reference valid entries.
- When searching for groups containing a user, match `member` using **the LDAP server's DN matching rule** rather than splitting strings and comparing with `equalsIgnoreCase`.

For example, the following value is also a syntactically valid DN if the corresponding entry exists:

```text
member: cn=Lan Nguyen,ou=people,dc=example,dc=org
```

Do not replace it with `member: lan`: the string `lan` is not a valid DN in this model.

**Related variant:** `groupOfUniqueNames` uses `uniqueMember`. This attribute uses the **Name and Optional UID** syntax: it typically holds a DN, though it may include a special UID component per the standard, which differs from POSIX `memberUid`. Do not confuse `uniqueMember` and `memberUid` just because both contain the word "uid".

### 2.2. `posixGroup`: Members as Usernames

Under RFC 2307, `posixGroup` represents a POSIX group. The `memberUid` attribute holds **login names** as strings; the group also has `cn` and `gidNumber`.

```ldif
dn: cn=unix-engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: unix-engineering
gidNumber: 2100
memberUid: lan
memberUid: binh
```

This data belongs to **a different schema model**:

- `memberUid: lan` stores the string `lan`, **without** `ou=people` or `dc=example,dc=org`.
- `memberUid` can be multi-valued and is an **optional** attribute in RFC 2307; a `posixGroup` may have no `memberUid` values.
- RFC 2307 defines `memberUid` as `IA5String` with the `caseExactIA5Match` matching rule. Do not automatically lowercase it or assume case-insensitive usernames if the server enforces another rule.
- `gidNumber` identifies the **POSIX group ID**, not the group's DN and not a member's identifier.

For POSIX accounts, `posixAccount.gidNumber` typically represents the **primary group**. Members of the primary group may **not appear** in the `memberUid` list; `memberUid` generally serves supplementary members. If the business requirement is "all POSIX groups of a user", consider both the user's `gidNumber` and the `memberUid` list according to system conventions, rather than only querying `(memberUid=lan)`.

Note that some systems use an extended schema commonly called *RFC 2307bis* or a hybrid variant, where POSIX groups can also use DN references. **Inspect the actual `objectClass` and schema on the server** rather than assuming the membership format solely from the LDAP product name.

### 2.3. Key Comparison Table

| Criterion | DN-based members | Username-based members |
|---|---|---|
| Example schema | `groupOfNames.member`, `groupOfUniqueNames.uniqueMember` | `posixGroup.memberUid` |
| Example value | `uid=lan,ou=people,dc=example,dc=org` | `lan` |
| Information stored | Entry location/name in the LDAP namespace | Login name per directory/POSIX conventions |
| Group search condition | Match attribute with DN syntax | Match login name string attribute |
| Username change | May **not** change DN if the RDN does not include login name | Needs review to update `memberUid` |
| Entry rename/move | DN changes; old links may need updating | `memberUid` string can remain unchanged if login name stays the same |
| Identifier collision risk | DN uniquely identifies a location in the namespace | Login name may collide across regions/tenants |
| Nested groups | Can reference another group's DN depending on schema/policy | `memberUid` does not inherently express nested group links |
| Reference persistence risks | Stale DN after rename/move, or DN of a deleted entry | Changed, duplicated, or non-existent login name |

The two models **do not automatically convert symmetrically**. Converting from `memberUid` to DN requires looking up the user under clear identifier rules and uniqueness scope; converting from DN to login name requires reading the login attribute from the target entry.

## 3. Quickly Identifying Member Types in Data

Before writing code, check three things:

1. **The group's `objectClass`**: `groupOfNames`, `groupOfUniqueNames`, `posixGroup`, or a vendor-specific class?
2. **Membership attribute name and syntax**: `member`, `uniqueMember`, `memberUid`, or an organization-defined attribute?
3. **Business rules**: check direct members, nested groups, or full effective/primary group permissions?

For example, a group search result:

```text
dn: cn=app-admins,ou=groups,dc=example,dc=org
objectClass: groupOfNames
member: uid=lan,ou=people,dc=example,dc=org
```

The application must treat `member` as a **DN**. If you extract `uid=lan` using `split(",")[0]`, the code can break when encountering:

```text
member: cn=Lan\, Platform,ou=people,dc=example,dc=org
```

The comma inside the `cn` value is escaped, so `split(",")` corrupts the DN. Use `javax.naming.ldap.LdapName` when you need to parse a DN; when **querying membership**, it is better to filter by the attribute on the LDAP server and let the server apply its matching rules.

Conversely, `memberUid: lan` is **a login string**; never pass it directly to `LdapTemplate.lookup("lan")` assuming it is a user DN.

## 4. Querying Groups Containing a Member with LdapTemplate

Suppose `LdapContextSource` is configured as:

```text
LDAP endpoint: ldaps://ldap.example.org:636
Context base:  dc=example,dc=org
User branch:   ou=people
Group branch:  ou=groups
```

With the context base set to `dc=example,dc=org`, `query().base("ou=groups")` searches under `ou=groups,dc=example,dc=org`. However, **the `member` value in group LDIF is the user entry's full DN**, not just the relative `uid=lan,ou=people`.

Example of a reader with two explicit queries:

**`GroupMembershipReader.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.InvalidAttributeValueException;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class GroupMembershipReader {
    private final LdapTemplate ldapTemplate;

    public GroupMembershipReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Find groupOfNames entries whose member is the user's full DN.
    public List<String> groupsByMemberDn(Name userFullDn) {
        if (userFullDn == null || userFullDn.isEmpty()) {
            throw new IllegalArgumentException("userFullDn must not be empty");
        }

        LdapQuery ldapQuery = query()
                .base("ou=groups")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("groupOfNames")
                .and("member").is(userFullDn.toString());

        return ldapTemplate.search(ldapQuery,
                attrs -> requiredCn(attrs));
    }

    // Find posixGroup entries whose memberUid is the login name.
    public List<String> posixGroupsByLogin(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("login must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=groups")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("posixGroup")
                .and("memberUid").is(login);

        return ldapTemplate.search(ldapQuery,
                attrs -> requiredCn(attrs));
    }

    private static String requiredCn(Attributes attrs)
            throws NamingException {
        Attribute cn = attrs.get("cn");
        if (cn == null || cn.size() == 0) {
            throw new InvalidAttributeValueException(
                    "LDAP group is missing the cn attribute");
        }
        return (String) cn.get();
    }
}
```

Key details in the code:

- `.where("member").is(userFullDn.toString())` matches the **DN** value according to the LDAP server's schema.
- `.where("memberUid").is(login)` matches the **login name string**.
- `LdapQueryBuilder` encodes inputs at the **LDAP filter layer**, reducing the risk of LDAP filter injection. Never concatenate strings such as `"(member=" + input + ")"` or `"(memberUid=" + input + ")"`.
- `base` and `searchScope` define the **group search area**; the `member` attribute itself does not override the search base.
- `attributes("cn")` requests only the group name to be returned. If you also need the **group's DN** in a DTO, use a `ContextMapper` to obtain DN information, since `AttributesMapper` only receives the entry's attributes.
- Both methods check only **direct membership**. They do not expand nested groups and do not check the POSIX primary group via `gidNumber`.

If you know user DNs follow a fixed structure, you can use `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name fullUserDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people,dc=example,dc=org
List<String> dnGroups = reader.groupsByMemberDn(fullUserDn);
List<String> posixGroups = reader.posixGroupsByLogin("lan");
```

**Limitation of constructing DNs:** if a user might be in `ou=contractors`, use a `cn` RDN, or have had their DN changed, **look up the actual DN** from LDAP or a trusted identity source before querying `member`. Never assume `uid=lan,ou=people` is the right address for every user. `LdapNameBuilder` handles DN character escaping; it cannot locate an entry on its own.

## 5. Why Can't You Just Convert Member Strings Back and Forth?

### 5.1. From Username to DN

The proper workflow when converting `memberUid: lan` to a DN:

```text
memberUid: lan
     |
     v
Select directory/tenant and permitted user search scope
     |
     v
Search entry by corresponding login attribute (e.g., uid=lan)
     |
     +-- 0 entries -> reference error / does not exist
     +-- >1 entries -> non-unique, requires handling
     |
     v
Retrieve actual DN of the matched entry
     |
     v
DN: uid=lan,ou=people,dc=example,dc=org
```

If you do not know whether a user resides under `ou=people` or `ou=contractors`, never concatenate `"uid=" + login + ",ou=people,..."`. Besides pointing to the wrong branch, string concatenation bypasses DN escaping rules for commas, plus signs, and special characters.

Suppose a user with `uid=lan` appears in **two naming contexts**. The value `memberUid: lan` alone is insufficient to identify which user without additional scope or conventions. You must define a `(directoryId, login)` pair, or a stable directory key with a reverse lookup to the DN.

### 5.2. From DN to Username

When reading `member: cn=Lan Nguyen,ou=people,dc=example,dc=org`, never take the name from the **first RDN** (`cn=Lan Nguyen`) and call it `uid`. The username may be stored in the entry's `uid`/`sAMAccountName` attribute and can be **completely different** from `cn`.

Required workflow:

1. Parse the DN with `LdapName` or use the DN result already returned by the directory.
2. With granted read permissions, look up the entry by that DN in the appropriate context/naming context.
3. Read the login attribute according to the backend schema.
4. Handle missing data, duplicates, deleted/moved users, and attribute read permissions.

If `member` holds the DN of **another group**, converting it to a user login name is wrong even at the object-type level. Check the target entry's `objectClass` when needed.

## 6. Updating Membership: Two Different Write Patterns

`member` and `memberUid` are typically multi-valued attributes. With `LdapTemplate`, you can modify a single value using LDAP Modify instead of overwriting the entire member list:

**`GroupMembershipWriter.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class GroupMembershipWriter {
    private final LdapTemplate ldapTemplate;

    public GroupMembershipWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addDnMember(Name groupRelativeDn, Name userFullDn) {
        ModificationItem change = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", userFullDn.toString()));
        ldapTemplate.modifyAttributes(
                groupRelativeDn, new ModificationItem[] { change });
    }

    public void addLoginMember(Name groupRelativeDn, String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("login must not be blank");
        }
        ModificationItem change = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("memberUid", login));
        ldapTemplate.modifyAttributes(
                groupRelativeDn, new ModificationItem[] { change });
    }
}
```

In this example:

- `groupRelativeDn` is a DN **relative to `ContextSource.base`**, such as `cn=app-admins,ou=groups`.
- `userFullDn` is the **member's full DN**, such as `uid=lan,ou=people,dc=example,dc=org`, used as the `member` value.
- `login` is simply the login string `lan`, used as the `memberUid` value.
- `DirContext.ADD_ATTRIBUTE` adds **one value** to the multi-valued attribute; to remove a specific value, LDAP Modify can use `DirContext.REMOVE_ATTRIBUTE` with a `BasicAttribute` containing the exact value to remove.

**Do not invoke write operations without checking** the group's `objectClass`/schema, modification permissions, user identity, existing values, and authorization policies. For `groupOfNames`, removing the **last** member can violate the schema because the class requires `member`. In `posixGroup`, `memberUid` may be absent. Adding a DN does not create the target entry; nor are DN references automatically maintained after rename/move on every LDAP server.

When an application uses a Spring Data LDAP repository for group entities, collection fields must be mapped appropriately to `member` or `memberUid`; you must still choose the right value format. When you need to update exactly one member with schema control, `LdapTemplate.modifyAttributes` expresses intent clearly.

## 7. Nested Groups, the memberOf Attribute, and Primary Groups

### 7.1. Direct Members and Inherited Members

A `groupOfNames` can contain the DN of **another group** in implementations that permit it:

```ldif
dn: cn=platform,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: platform
member: cn=app-admins,ou=groups,dc=example,dc=org
```

In this case, Lan is a direct member of `app-admins` but **not necessarily** a direct `member` value of `platform`. Querying `(member=uid=lan,ou=people,...)` on `platform` may not match. Determining whether "Lan belongs to the platform group" through nested relationships requires a separate recursive/chaining group membership mechanism with loop protection, depth limits, and access checks. Some directories offer specialized matching rules, but this is not a universal LDAP feature across all servers.

### 7.2. `memberOf` Does Not Replace All Member Queries

Some directories (such as Active Directory or LDAP servers with an appropriate overlay) expose `memberOf` on user entries to trace groups containing the user. However:

- `memberOf` is not a mandatory attribute of `inetOrgPerson` on every directory.
- How `memberOf` is maintained, exposed, scoped, and recursed is **server- and configuration-specific**.
- In Active Directory, the primary group using `primaryGroupID` may not be listed in `memberOf` the same way ordinary group memberships are.
- `memberOf` applies to the DN-based model; it does not automatically turn POSIX `memberUid` into a DN-based group relationship.

For POSIX, there is also membership via `posixAccount.gidNumber` matching `posixGroup.gidNumber`. Thus, a function that only searches `posixGroup.memberUid=lan` can **miss the primary group**.

### 7.3. Rename/Move and Reference Stability

Suppose Lan is moved:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=contractors,dc=example,dc=org
```

The previous DN-based `member` value may need updating to point to the new DN. A few directories maintain referential integrity automatically via dedicated mechanisms; **do not assume every server auto-updates references**. If `uid` remains `lan`, `memberUid: lan` may stay unchanged, yet the mapping convention from login name to account must now cover the new branch.

If the login name changes from `lan` to `lan2` while the DN remains based on `cn`, `memberUid` values must be evaluated and updated according to business logic even though the DN did not change. For more stable internal identifiers, consider attributes like `entryUUID`/`objectGUID` depending on the backend, rather than trying to replace all schema `member` attributes with those values automatically.

## 8. Security and Integrity When Reading/Writing Groups

Group membership often directly affects **authorization**. Misunderstanding `member` versus `memberUid` can grant or revoke permissions incorrectly.

Principles:

1. **Rely on the actual schema:** verify `objectClass`, membership attributes, and syntax/matching rules on the directory before interpreting or writing data.
2. **Maintain identity boundaries:** do not use login names as global keys across multiple tenants/domains; do not guess DNs from login names without verifying the entry.
3. **Escape for the right context:** build DNs with `LdapNameBuilder`; build filters with `LdapQueryBuilder`, never by concatenating raw input strings.
4. **Enforce least privilege:** accounts reading groups only need read ACLs; write accounts should only modify authorized groups. Do not grant broad administrative group modification rights just for testing.
5. **Read complete results:** result-count limits, referrals, ACLs, nested groups, and primary groups may apply. Never conclude a user "belongs to no groups" from a single scoped query.
6. **Validate writes and audit:** check user/group existence, duplicate-addition behavior, and last-member deletion behavior; write audit logs without credentials or unnecessary sensitive information.

Updates to a single entry via LDAP Modify may be handled atomically at that single-operation level depending on the server; they do not provide multi-entry ACID transactions when you must update a user and multiple groups simultaneously.

## 9. Testing to Prevent Confusion

### 9.1. Server-Independent DN Escaping Tests

JUnit 5 can verify that DN construction code does not mis-split commas inside values:

**`MembershipDnTest.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MembershipDnTest {
    @Test
    void commaInUidIsStillOneRdnValue() throws Exception {
        Name fullDn = LdapNameBuilder.newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", "lan,team")
                .build();

        LdapName parsed = new LdapName(fullDn.toString());
        assertEquals(4, parsed.size());
        assertEquals("lan,team",
                parsed.getRdn(parsed.size() - 1).getValue());
    }
}
```

This test protects **DN representation**; it does not prove that `member` actually points to an existing entry. True membership must be tested against an LDAP directory because matching rules and schemas are enforced by the server.

### 9.2. Integration Test Matrix with an LDAP Test Directory

Set up a test directory with `ou=people` and `ou=groups`, load the two users along with the `groupOfNames` and `posixGroup` entries from the beginning of the lesson. Ensure the directory enables the RFC 2307 schema if testing `posixGroup`.

| Scenario | Expected result |
|---|---|
| Query `member=uid=lan,ou=people,...` in `groupOfNames` | Returns group `app-admins` |
| Query `memberUid=lan` in `posixGroup` | Returns group `unix-engineering` |
| Pass `member=lan` for `groupOfNames` | Not equivalent to a DN member; may be syntactically invalid or fail to match |
| Pass `memberUid=uid=lan,ou=people,...` for `posixGroup` | Does not match `memberUid: lan` |
| User changes DN while keeping login | Check `member` update/referential integrity policy; `memberUid` may remain valid |
| User changes login while keeping DN | Check `memberUid` update; do not assume member DN changed |
| Same login appears in two branches | Do not guess DN; report ambiguity if scope is unclear |
| Nested groups | Direct query and expanded-group query yield different results |
| POSIX primary group | `gidNumber` can represent membership absent from `memberUid` |
| Values containing `*`, `(`, comma, or `\` | Query builder/Name builder preserves input semantics without altering logic |
| Insufficient ACLs to read/write groups | Explicit permission error, not treated as the user having no groups |

Also test adding/removing **a single** member value on a test group, handling duplicate members, non-existent groups, and removing the last value of `groupOfNames`. Never run write tests against a production directory without dedicated test data isolation and test permissions.

### 9.3. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| DN group query misses user even though user has `uid=lan` | Passed `lan` to `member` instead of full DN | Retrieve the user's actual full DN |
| POSIX group query misses user | Passed full DN to `memberUid` instead of login | Use the login attribute used by RFC 2307/the server |
| Wrong user matched when multiple DNs share `uid` | Login name is not unique across the namespace | Add directory/tenant scope and check result count |
| Group "loses" member after rename/move | `member` reference still holds the old DN | Check referential integrity plugin or update references |
| User has POSIX primary group but `memberUid` is empty | Primary group is represented via `gidNumber` | Match `posixAccount.gidNumber` against `posixGroup.gidNumber` |
| Looking for `memberOf` on OpenLDAP returns nothing | Overlay/feature not enabled or read permissions differ | Inspect server config; query groups directly if needed |
| Nested membership cannot be determined | Only querying direct `member` | Design group expansion per directory capabilities |
| LDAP filter breaks when username has `*` | Concatenating filter strings from input | Use `LdapQueryBuilder.where(...).is(...)` |
| Removing last member throws schema violation | `groupOfNames` requires `member` | Define group-dissolution workflow and valid schema handling |

## 10. Self-Assessment Questions

1. What kind of values do `groupOfNames.member` and `posixGroup.memberUid` store? Why are they not directly interchangeable?
2. Given `member: uid=lan,ou=people,dc=example,dc=org`, why can extracting `"lan"` from the first RDN be wrong?
3. When `ContextSource.base` is `dc=example,dc=org`, how does the group DN passed to `modifyAttributes` differ from the `member` value?
4. Sketch how to find `groupOfNames` groups containing a specific user DN using `LdapQueryBuilder`. Why should you use `.is(fullDn.toString())`?
5. A `posixAccount` has `gidNumber=2100` but does not appear in `memberUid` of group `2100`. What could that mean?
6. When a user is moved to `ou=contractors` without changing their login, which types of membership should you inspect?
7. Are `memberOf` and nested groups always computed automatically by Spring LDAP?
8. If two directories both have the login name `lan`, what must be known before converting `memberUid` into a DN?

**Key takeaway:** `member` (in `groupOfNames`) stores the **full DN of the entry**; `memberUid` (in `posixGroup` per RFC 2307) stores the **username**. Always check the schema before interpreting values, query with the right attribute and value format, account for primary/nested group cases, use safe filter and DN builders, and verify against a test directory.

### References

- IETF [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `member`, `uniqueMember` attributes and `groupOfNames`/`groupOfUniqueNames` classes.
- IETF [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307): `posixGroup`, `memberUid`, `gidNumber`, `posixAccount`.
- IETF [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and RDN value escaping.
- IETF [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
- Spring LDAP: [`LdapQueryBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html), [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html), [`LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html).
