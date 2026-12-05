# Modeling Groups with groupOfNames and groupOfUniqueNames

## Lesson Objectives

LDAP stores users and groups in a tree of **entries**, each having a **distinguished name (DN)**. In the **SPRING_DATA_LDAP** module, we use Spring Data LDAP to map entries to Java objects and leverage repositories or **LdapTemplate** to search and modify data. When managing group membership, you must first understand how LDAP represents groups via **objectClass** and attributes referencing member DNs.

This lesson focuses on two common group classes in the standard LDAP schema: **groupOfNames** and **groupOfUniqueNames**. Upon completion, you will be able to:

- Distinguish between the **member** attribute of groupOfNames and **uniqueMember** of groupOfUniqueNames.
- Create valid LDIF entries and understand why a group normally requires at least one member according to the schema.
- Use **LdapTemplate** to create groups, add/remove members, and find groups containing a user.
- Understand the role of Spring Data LDAP repositories, relative DNs versus base DNs, and full DNs stored in membership attributes.
- Safely handle LDAP filters, user DN changes, reference limits, and testing against a real directory.

## 1. Users and Groups in the LDAP Tree

Consider an organizational directory with the tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── uid=chi
└── ou=groups
    ├── cn=backend
    └── cn=approvers
~~~

The full DN of user An is **uid=an,ou=people,dc=example,dc=org**. The full DN of the backend group is **cn=backend,ou=groups,dc=example,dc=org**.

A typical group entry does not hold copies of each user's profile. Instead, it holds **DN values** pointing to member entries. This model clearly distinguishes:

| Component | Example | Role |
| --- | --- | --- |
| **Group DN** | cn=backend,ou=groups,dc=example,dc=org | Primary identifier of the group entry |
| **Group cn** | backend | Group name; usually part of the RDN |
| **User DN** | uid=an,ou=people,dc=example,dc=org | Identifier of the member entry |
| **member or uniqueMember** | An's DN | Attribute referencing members within the group |

In LdapTemplate operations, if the application configures **base DN = dc=example,dc=org**, the DN used to target the **group entry** is usually **cn=backend,ou=groups** (relative to the base). However, the **member/uniqueMember value** inside the group entry is a reference DN, typically represented as a **full DN**, including **dc=example,dc=org**.

Distinguishing these two kinds of DNs is crucial: if you confuse the relative DN of an operation with the full DN of a member, the application may store broken references or fail to match searches.

## 2. Two Group Object Classes in the Schema

### 2.1. groupOfNames

**groupOfNames** is a **STRUCTURAL object class** used to represent a group of DNs. According to the common schema standardized in RFC 4519, this class inherits from **top** and requires:

- **cn (MUST):** group name.
- **member (MUST):** one or more DN values representing members.

Allowed optional attributes can include **description**, **owner**, **ou**, **seeAlso**, **businessCategory**, and other schema-defined attributes.

LDIF example:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
description: Backend service development group
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

The two **member** lines with the same attribute name form a multi-valued LDAP attribute containing two DNs. They are two values of **member**, not two differently named attributes.

A common pitfall: this group **does not store plain uid strings** like **an, binh**. Member values are DNs that pinpoint each entry's location in the tree.

### 2.2. groupOfUniqueNames

**groupOfUniqueNames** is also a **STRUCTURAL object class** used to describe a group, but it uses the attributes:

- **cn (MUST):** group name.
- **uniqueMember (MUST):** one or more values following the **Name And Optional UID** syntax (a DN and an optional UID part).

Typical example using only DNs:

~~~ldif
dn: cn=approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: approvers
description: Change approval group
uniqueMember: uid=chi,ou=people,dc=example,dc=org
uniqueMember: uid=an,ou=people,dc=example,dc=org
~~~

A **uniqueMember** value may consist solely of a DN as shown in the example. The **Name And Optional UID** syntax also supports a DN followed by an **optional UID** represented as a bit string per LDAP rules. This portion helps distinguish entry identities in scenarios where a DN might be reused for another entry.

**The optional UID in uniqueMember is not synonymous with a user's uid attribute.** Spring Data LDAP does not automatically take **uid=an** and append an optional UID to every **uniqueMember** value. The common usage remains plain DN values; if you want to leverage the optional UID portion, verify directory support and conventions first.

### 2.3. Direct Comparison

| Criterion | groupOfNames | groupOfUniqueNames |
| --- | --- | --- |
| Object class kind | STRUCTURAL | STRUCTURAL |
| Required membership attribute | **member** | **uniqueMember** |
| Member value syntax | **Distinguished Name** | **Name And Optional UID** |
| Can store multiple members | Yes | Yes |
| Requires **cn** | Yes | Yes |
| Can create an empty group under standard class? | No; **member** is MUST | No; **uniqueMember** is MUST |
| Automatically generates **memberOf** on users? | No | No |
| Guarantees referenced DN exists and auto-updates on rename? | No; depends on server/policy | No; depends on server/policy |

Both classes are **STRUCTURAL** and do not lie on the same inheritance chain. Therefore, **do not attach both groupOfNames and groupOfUniqueNames to the same entry** like combining STRUCTURAL and AUXILIARY classes. They are two separate group models; choose one that matches your directory and application conventions.

The name **uniqueMember** also does not mean LDAP ensures each account belongs to only one group, allows only one group record across the tree, or automatically fixes all references when an account changes its DN. Duplicate values within the same attribute are handled by the directory's matching rules, whereas **referential integrity** is a separate concern.

## 3. Schema Determines Whether a Group Is Valid

The standard schema defines which attributes are mandatory and which values are valid. For **groupOfNames**:

~~~text
objectClass: groupOfNames
MUST: cn, member
~~~

For **groupOfUniqueNames**:

~~~text
objectClass: groupOfUniqueNames
MUST: cn, uniqueMember
~~~

The following example looks like a group, but is **invalid** under the standard groupOfNames schema:

~~~ldif
dn: cn=empty-team,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: empty-team
~~~

The entry is missing **member**. The server will typically reject the Add operation with **objectClassViolation (65)**. Similarly, if a groupOfUniqueNames group lacks **uniqueMember**, schema requirements are not satisfied.

Design approaches for groups that have no users yet:

1. **Defer creating the group entry** until the first member exists.
2. **Choose another group class** whose schema permits empty groups (if supported by the directory and suitable for requirements); do not mislabel it as groupOfNames.
3. **Define a real initial member** per business rules, such as an authorized service account. Do not insert dummy DNs merely to bypass schema constraints if authorization workflows rely on membership data.

Do not remove the **last member** value of a groupOfNames expecting the directory to retain an empty group: the Modify operation may be rejected for violating MUST. Define the application policy before removing the last member.

## 4. Group Relationships to Distinguish

### 4.1. Groups Store Members, Not Members Storing Groups

In the standard model, the direct source of truth for membership is the attribute on the **group entry**:

~~~text
cn=backend,ou=groups,...
  member: uid=an,ou=people,...
  member: uid=binh,ou=people,...
~~~

Do not assume entry **uid=an** will have **memberOf: cn=backend,...**. Some directories (or plugins like the memberOf overlay) can compute a reverse **memberOf** attribute, but this is an implementation capability, not an inherent feature of every groupOfNames/groupOfUniqueNames. On many servers, **memberOf** is an operational attribute or managed separately, and may not be returned unless explicitly requested.

To find groups containing a specific DN, the reliable and explicitly controllable approach is **searching within the groups branch by member or uniqueMember**.

### 4.2. Nested Groups and Effective Permissions

In data terms, a DN-typed membership attribute can point to another group entry if the directory model and policy allow it. For example:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: cn=backend,ou=groups,dc=example,dc=org
~~~

However, you **cannot automatically conclude** from this that An is a direct member of engineering or that An automatically receives all permissions granted to engineering. Rules for traversing nested groups, cycle detection, and effective permission calculation depend on the authentication/authorization system and the directory server.

When an application needs nested groups, it must explicitly define **direct membership** versus **transitive/derived membership**, maximum allowed depth, cycle handling, and query limits. In particular, do not treat a single-level group query result as representing all permissions a user holds.

### 4.3. DN References Are Not SQL Foreign Keys

In some directories, the server may accept a **member** value pointing to a non-existent DN; checking or auto-fixing references on rename/delete depends on plugins, overlays, and product policies. Therefore:

- When **creating a group**, the application should verify the target user DN exists and has the right entry type.
- When **changing a user's DN**, check the group reference update mechanism; you may need to update **member/uniqueMember** values.
- When **deleting a user**, define a policy to remove the user from groups or preserve appropriate history; avoid letting stale references unintentionally affect a new account reusing that DN.

Where **uniqueMember** values include an optional UID, matching rules and update behavior must also be confirmed against the target server. Do not arbitrarily replace a **uniqueMember** string with a value containing only **uid**.

## 5. Preparing Spring Data LDAP and Connections

In a Spring Boot project, you can use the starter:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Example configuration for a test directory supporting LDAPS:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-app,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**base** specifies the operation root, while **username** is the DN used to bind/authenticate. The application account must have the minimum necessary ACLs on **ou=groups**, and the required read permissions on **ou=people**. Use LDAPS or StartTLS with **valid certificate/hostname verification**; do not disable TLS verification to mask configuration issues.

Before operating, **dc=example,dc=org**, **ou=people**, and **ou=groups** must exist, for example the groups branch structure:

~~~ldif
dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups
~~~

This LDIF only adds the **ou=groups** branch if it does not already exist. Initializing the base/suffix and **ou=people** depends on your specific LDAP server; do not import duplicate entries that already exist.

## 6. Group Operations with LdapTemplate

**LdapTemplate** is the direct way to work with both group types when manipulating multi-valued LDAP attributes. The code below uses Java 17+, **LdapTemplate**, **LdapNameBuilder**, and **LdapQueryBuilder**.

To demonstrate both object classes in a single service, we use an enum mapping **group type ↔ objectClass ↔ membership attribute**:

~~~java
package org.example.directory;

import java.util.ArrayList;
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class GroupDirectoryService {
    private static final String LDAP_BASE = "dc=example,dc=org";
    private static final String GROUPS_BASE = "ou=groups";

    public enum GroupType {
        NAMES("groupOfNames", "member"),
        UNIQUE_NAMES("groupOfUniqueNames", "uniqueMember");

        private final String objectClass;
        private final String memberAttribute;

        GroupType(String objectClass, String memberAttribute) {
            this.objectClass = objectClass;
            this.memberAttribute = memberAttribute;
        }
    }

    private final LdapTemplate ldapTemplate;

    public GroupDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Create a group with an initial member to satisfy MUST.
    public void createGroup(String cn, String firstUid, GroupType type) {
        Name dn = groupDn(cn);
        String memberDn = fullUserDn(firstUid);

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add(type.objectClass);
        attributes.put(classes);
        attributes.put("cn", cn);
        attributes.put(type.memberAttribute, memberDn);

        ldapTemplate.bind(dn, null, attributes);
    }

    // Add one member DN to the multi-valued attribute.
    public void addMember(String cn, String uid, GroupType type) {
        ldapTemplate.modifyAttributes(
                groupDn(cn),
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.ADD_ATTRIBUTE,
                        new BasicAttribute(
                            type.memberAttribute, fullUserDn(uid)))
                }
        );
    }

    // Remove a single member value without deleting the entire attribute.
    public void removeMember(String cn, String uid, GroupType type) {
        ldapTemplate.modifyAttributes(
                groupDn(cn),
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.REMOVE_ATTRIBUTE,
                        new BasicAttribute(
                            type.memberAttribute, fullUserDn(uid)))
                }
        );
    }

    // Read all member DNs; preserve stored values as-is.
    public List<String> listMemberDns(String cn, GroupType type) {
        return ldapTemplate.lookup(
            groupDn(cn),
            (AttributesMapper<List<String>>) attributes -> {
                Attribute members = attributes.get(type.memberAttribute);
                List<String> result = new ArrayList<>();
                if (members == null) {
                    return result;
                }
                NamingEnumeration<?> values = members.getAll();
                try {
                    while (values.hasMore()) {
                        result.add((String) values.next());
                    }
                } finally {
                    values.close();
                }
                return result;
            }
        );
    }

    // Find groups containing a user DN, considering direct members only.
    public List<String> findDirectGroupNames(String uid, GroupType type) {
        String memberDn = fullUserDn(uid);
        return ldapTemplate.search(
                query().base(GROUPS_BASE)
                    .where("objectClass").is(type.objectClass)
                    .and(type.memberAttribute).is(memberDn),
                (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get()
        );
    }

    // Permanently delete the group entry; execute only per application policy.
    public void deleteGroup(String cn) {
        ldapTemplate.unbind(groupDn(cn));
    }

    private static Name groupDn(String cn) {
        validateId(cn, "cn");
        return LdapNameBuilder.newInstance(GROUPS_BASE)
                .add("cn", cn).build();
    }

    private static String fullUserDn(String uid) {
        validateId(uid, "uid");
        return LdapNameBuilder.newInstance(LDAP_BASE)
                .add("ou", "people")
                .add("uid", uid)
                .build().toString();
    }

    private static void validateId(String id, String name) {
        if (id == null || !id.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(name + " is invalid");
        }
    }
}
~~~

In the example, **groupDn** builds a DN *relative* to the configured base, whereas **fullUserDn** returns the *full* DN stored in member/uniqueMember. The validation rules restrict **cn/uid** for illustration; real projects may support Unicode names or other characters, yet must still build DNs using an API with proper escaping.

### 6.1. Creating a Group

~~~java
groupService.createGroup(
    "backend",
    "an",
    GroupDirectoryService.GroupType.NAMES
);

groupService.createGroup(
    "approvers",
    "chi",
    GroupDirectoryService.GroupType.UNIQUE_NAMES
);
~~~

The first call creates a **groupOfNames** with an initial **member** attribute; the second creates a **groupOfUniqueNames** with an initial **uniqueMember**. This assumes **an** and **chi** already exist. The code constructs DNs from uids, yet **does not automatically verify the users exist**, as referential integrity is a directory-dependent policy.

If you create a group whose **cn** collides with an existing DN, **bind** will fail with an entry conflict error. That error is not a signal to overwrite the old group. The application must verify group creation permissions and handle concurrent tasks attempting to create the same DN.

### 6.2. Adding a Member with ADD_ATTRIBUTE

~~~java
groupService.addMember(
    "backend", "binh",
    GroupDirectoryService.GroupType.NAMES
);
~~~

**DirContext.ADD_ATTRIBUTE** appends a **member** value to the multi-valued attribute. This updates one member without overwriting the entire list. The server may reject it if the value already exists per matching rules or if the account lacks sufficient permissions.

Do not update membership using **REPLACE_ATTRIBUTE** with a previously read list when you only want to add one member: between read and write, another client may have added someone; overwriting would silently lose their change.

### 6.3. Removing a Member with REMOVE_ATTRIBUTE

~~~java
groupService.removeMember(
    "backend", "binh",
    GroupDirectoryService.GroupType.NAMES
);
~~~

**DirContext.REMOVE_ATTRIBUTE** with a specific value requests removing **that exact DN value**. If the attribute holds multiple DNs, the remaining values are preserved. Do not pass a **BasicAttribute("member")** without a value if your intent is only to remove a single member; that request can be interpreted as deleting the entire attribute.

If Binh is the last member, the groupOfNames group will lack **member** after the change; the server will typically reject it under the MUST constraint. Applications should display a clear message and handle the "remove last member" workflow per their chosen policy.

### 6.4. Reading Members and Finding Groups

~~~java
List<String> members = groupService.listMemberDns(
    "backend", GroupDirectoryService.GroupType.NAMES);

List<String> groups = groupService.findDirectGroupNames(
    "an", GroupDirectoryService.GroupType.NAMES);
~~~

The read method returns **a list of stored DNs**, without converting them into user objects. If the UI needs names or emails, you must **lookup/search** the corresponding user entries. Such lookups can fail if a referenced DN was deleted or if ACLs block reading.

The group search method uses **LdapQueryBuilder** to build a condition equivalent to:

~~~ldap
(&(objectClass=groupOfNames)(member=uid=an,ou=people,dc=example,dc=org))
~~~

LdapQueryBuilder is responsible for escaping filter syntax when converting the DN value into a search condition. The string above illustrates the query logic; the actual escaped string representation may differ. The result returns **groups directly containing the specified DN**, excluding any nested groups.

For **groupOfUniqueNames**, change the condition to **objectClass=groupOfUniqueNames** and **uniqueMember=DN**. If a uniqueMember value actually uses the optional UID, verify the server's matching rules and DN search behavior; do not interpret this composite string via arbitrary text comparisons.

## 7. Mapping Groups with Spring Data LDAP Repository

When an application primarily performs CRUD operations on groups as Java objects, you can use **Spring Data LDAP Object-Directory Mapping (ODM)**. For groupOfNames:

~~~java
package org.example.directory;

import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class GroupOfNamesEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "member")
    private Set<String> memberDns;

    public GroupOfNamesEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }
    public Set<String> getMemberDns() { return memberDns; }
    public void setMemberDns(Set<String> memberDns) {
        this.memberDns = memberDns;
    }
}
~~~

Corresponding repository:

~~~java
package org.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;

public interface GroupOfNamesRepository
        extends LdapRepository<GroupOfNamesEntry> {
}
~~~

**@Entry** describes the objectClass to map, **@Id** is the entry's DN, and **@Attribute(name = "member")** maps the multi-valued attribute to a set of DN strings. The **memberDns** field must hold syntactically valid LDAP DNs; the Java class does not create a new schema and does not automatically guarantee that references exist.

To map **groupOfUniqueNames**, use an entry class with **objectClasses = {"top", "groupOfUniqueNames"}** and **@Attribute(name = "uniqueMember")**. If the application uses the optional UID portion of uniqueMember, consider an appropriate mapper/converter rather than assuming every value is merely a plain DN.

When adding or removing a single member, **LdapTemplate.modifyAttributes** usually expresses intent more clearly than reading the entire Set and saving it back, especially when multiple operations update a group concurrently. Repositories and LdapTemplate can coexist in the same application; choose each based on operation semantics and consistency needs.

## 8. Common Errors and Business Constraints

| Scenario | Symptom or cause | Resolution |
| --- | --- | --- |
| Creating groupOfNames without member | **objectClassViolation (65)** due to missing MUST attribute | Create once a real member exists or choose a schema supporting empty groups |
| Creating groupOfUniqueNames with member | Wrong required attribute name; missing **uniqueMember** | Use the matching class and attribute |
| Placing both classes on one entry | Two STRUCTURAL classes outside the same inheritance chain | Choose one group class as the core structure |
| Adding a DN already in the group | Server may return **attributeOrValueExists (20)** | Check state after the error; do not overwrite the entire list |
| Removing the last member | Group lacks its MUST attribute | Notify the user or apply a group-deletion policy |
| Searching by uid when member stores DNs | No match because membership stores DNs | Build the full DN and query by the right member/uniqueMember attribute |
| User DN renamed or deleted | References may become stale depending on server referential integrity | Reconcile and update memberships per workflow |
| Group not appearing in memberOf | Directory does not support or return memberOf | Search directly under the groups branch |
| Bind DN lacks permissions | **insufficientAccessRights (50)** | Check ACLs and specific rights on the groups branch |
| LDAP server unreachable | Connection/TLS/authentication failure | Check certificates, timeouts, credentials, and directory status |

LDAP does not provide JDBC-style multi-entry transactions for these operations. If an application simultaneously creates a user, adds them to a group, and writes to a database, a mid-flight failure can leave partial state. Design separate reconciliation/compensation workflows if business requirements demand all steps reach a consistent state together.

### 8.1. Security When Managing Membership

- **Never build filters via string concatenation** from user input; use **LdapQueryBuilder** or Spring LDAP's **Filter** to escape values. Use **LdapNameBuilder** or **LdapName/Rdn** to construct DNs.
- **Restrict the target branch**: the account should be permitted to modify groups in **ou=groups** per policy; never allow clients to pass arbitrary DNs and modify any entry in the directory.
- **Enforce business-level authorization**: adding users to high-privilege groups requires explicit authentication and authorization checks in the application. LDAP ACLs should also constrain the service account.
- **Secure connections** with LDAPS/StartTLS, verify the certificate chain/hostname, and never store bind passwords in source code.
- **Audit selectively**: log the actor, group DN, added/removed user DN, timestamp, and outcome; avoid logging credentials or secret attributes.
- **Validate target data** before modifying: ensure the member DN actually refers to an authorized user or group, preventing granting privileges to the wrong entry type.

Do not assume every directory group is an application authorization group. Groups can be used for mailing lists, HR organization, or resource management. Authorization rules must explicitly specify which groups carry security meaning and how direct versus indirect members are handled.

## 9. Testing Against an LDAP Directory

Integration tests should run against OpenLDAP or a test directory with the corresponding schema, base **dc=example,dc=org**, **ou=people**/**ou=groups** branches, and test users An, Binh, and Chi. Confirm the server supports both classes, ACLs are appropriate, and DNs can be manipulated in the test area. A minimal embedded LDAP server may not fully reflect real-world schema and ACL behavior.

An LDAP client tool can be used to inspect groups:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-app,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(objectClass=groupOfNames)" dn cn member
~~~

Change the filter to **(objectClass=groupOfUniqueNames)** and request the **uniqueMember** attribute to inspect the other model. In automated tests, do not point at a production directory, do not put passwords directly in commands, and do not disable TLS verification.

| Test case | Action | Expected verification |
| --- | --- | --- |
| Create groupOfNames | Create backend with member An | Entry has valid cn, objectClass, and member |
| Create groupOfUniqueNames | Create approvers with uniqueMember Chi | Entry has valid cn, objectClass, and uniqueMember |
| Add member | Add Binh to backend | Exactly one member value is added; An's value remains intact |
| Remove one member | Remove Binh while backend still has An | Only Binh's DN is removed from member |
| Remove last member | Attempt to remove An from backend | Server rejects if schema requires member |
| Find direct groups | Find groupOfNames containing An | Returns backend; does not infer nested groups automatically |
| Non-existent reference | Use DN of a non-existent account | Observe actual referential integrity rules and application validation |
| DN with special characters | Use names and uids with special characters in a supported environment | Builder/filter escapes properly; search scope does not expand |
| Missing write permission | Use a read-only bind DN | Modify is rejected; membership remains unchanged |
| Concurrent update | Two clients add/remove members concurrently | Neither overwrites the whole list; conflicts/reconciliation are handled |
| Rename/delete user | Change An's DN | Verify whether group references auto-update or require manual adjustment |

Each test should seed and clean up data independently. With JUnit, use explicit assertions comparing **actual member DNs**, rather than only checking that a service method did not throw an exception. Re-reading the entry via an independent connection/lookup after the operation helps distinguish mapping bugs from changes that never occurred on the server.

## 10. Self-Study Questions

1. Why is creating a groupOfNames with only **cn** and no **member** usually rejected? How does that differ from a group class that permits empty groups?
2. Describe the difference between the **DN of a group entry** and the **DN stored in a member value** when Spring LDAP has a configured base DN.
3. When should you use **ADD_ATTRIBUTE/REMOVE_ATTRIBUTE** instead of overwriting the entire **member** attribute?
4. How does **uniqueMember** differ from **member** in syntax? Is the optional UID part the same as the user's **uid** attribute?
5. If a user's DN changes or the user is deleted, which components should you check before concluding group membership permissions are updated?
6. Why is someone belonging to the backend group not automatically a member of engineering, even when engineering contains backend's DN?
7. If the application only has permission to edit the ou=groups branch, should end users be allowed to pass arbitrary DNs to the add-member API? Explain how to constrain inputs and permissions.

## 11. Summary

**groupOfNames** and **groupOfUniqueNames** are two common **STRUCTURAL object classes** for storing LDAP groups. groupOfNames uses the multi-valued **member** attribute containing DNs; groupOfUniqueNames uses **uniqueMember** with the **Name And Optional UID** syntax. Both typically require **cn** and at least one member value under the standard schema. **memberOf**, nested groups, and automatic reference updates when a user is renamed depend on the directory as well as application logic.

In **Spring Data LDAP**, use a repository when mapping groups to Java objects, and use **LdapTemplate** with **ModificationItem** when you want to precisely add or remove a single member value. Always verify schema compliance, full DNs, operation permissions, safe filters, TLS, and test against a directory configured close to your target environment.

### References

- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519) — definitions of **groupOfNames**, **groupOfUniqueNames**, **member**, and **uniqueMember**.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517) — DN syntax and **Name And Optional UID**.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — object classes, schema, and entry constraints.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — LdapTemplate, DNs, queries, and attribute updates.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and entry mapping with Object-Directory Mapping.
