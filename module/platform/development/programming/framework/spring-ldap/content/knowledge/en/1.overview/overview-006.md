# Reading Directory Data, Modifying Data, and Searching Data

In the **Big Picture** chapter of the **SPRING_LDAP** module, the three core groups of operations are **reading a single entry**, **searching for entries matching criteria**, and **modifying the directory tree**. Spring LDAP helps Java applications perform these operations through `ContextSource`, `LdapTemplate`, the fluent `LdapClient` API, or Object-Directory Mapping (ODM). Understanding the relationship between DNs, attributes, schemas, and filters is the first step toward writing account lookups, profile synchronization, group management, and authentication integration safely.

**After this lesson, you will be able to:**

- Distinguish between reading by DN and searching by filter; determine search scope in an LDAP tree.
- Understand `lookup`, `search`, `bind`, `modifyAttributes`, `rename`, and `unbind` operations in Spring LDAP.
- Write code to read, add, modify, and delete entries using `LdapTemplate`, while controlling DNs and filters constructed from input.
- Recognize common errors related to access permissions, schemas, result limits, TLS connections, and update handling.

## 1. How Is LDAP Data Organized?

LDAP (Lightweight Directory Access Protocol) accesses data as an **entry tree** (Directory Information Tree, DIT). Each entry has a unique **Distinguished Name (DN)** at a given point in time, a set of **attributes**, and **objectClass** values defining the valid structure of the entry.

Example directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   └── uid=an
└── ou=groups
    └── cn=developers
```

A user entry can be represented in LDIF format:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Nguyen Linh
sn: Nguyen
mail: linh@example.org
```

In this example:

| Component | Role |
| --- | --- |
| `dc=example,dc=org` | Base DN, the logical root of the data region the application works in. |
| `ou=people` | Branch containing accounts; searching on this branch covers a smaller scope than the entire tree. |
| `uid=linh` | Relative Distinguished Name (RDN) of the entry, distinguishing it within the same branch. |
| `uid=linh,ou=people,dc=example,dc=org` | Full DN, used when accessing an entry directly. |
| `objectClass` | Governs required/permitted attributes according to the LDAP schema. |
| `cn`, `sn`, `mail` | Attributes of the entry. Some attributes may have multiple values. |

**A DN is not an ordinary search attribute.** A DN locates the entry in the tree; `uid`, `cn`, and `mail` are attributes that can be placed in a filter. An entry's DN can change when its RDN is renamed or it is moved to another branch. Also, do not assume every user has a DN of the form `uid=...`: Active Directory and other LDAP servers may use different structures, schemas, and naming rules.

## 2. From Spring LDAP to the Directory Server

`ContextSource` provides the connection environment, bind account, and base DN. `LdapTemplate` executes LDAP operations, translates exceptions, and manages connection resources. `LdapClient` offers a chained (fluent) query style, while ODM maps entries to Java classes when suited to the application model.

```mermaid
flowchart LR
    A["Java Application"] --> B["LdapTemplate / LdapClient / ODM"]
    B --> C["ContextSource"]
    C --> D["TLS Connection and Bind"]
    D --> E["LDAP Server"]
    E --> F["Entry Tree and Schema"]
```

With Spring Boot integrating Spring LDAP, configuration can start as follows:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

This example uses the `spring-boot-starter-data-ldap` dependency. In a plain Spring application, you can create an `LdapContextSource` and an `LdapTemplate` bean from `ContextSource`. The configuration above sets `dc=example,dc=org` as the base DN: DNs used in the Java examples below are all **relative to this base**, such as `uid=linh,ou=people`. Passing an absolute DN where an API expects a relative DN easily duplicates the base suffix and causes entry-not-found errors.

The bind account used by the application needs least privilege sufficient to read or modify only the authorized branch. In real environments, use LDAPS or StartTLS with certificate verification, manage passwords via a secret manager or environment variables, and verify TLS configuration before accessing sensitive data. A successful connection does not mean that account is allowed to execute every operation.

## 3. Reading an Exact Entry by DN

When the DN is already known, `lookup` is the most appropriate operation. LDAP accesses the specific entry directly instead of scanning multiple entries in a branch.

```java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

record PersonSummary(String uid, String fullName, String email) {}

public class PersonReader {
    private final LdapTemplate ldapTemplate;

    public PersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonSummary findOne(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(dn,
                (AttributesMapper<PersonSummary>) PersonReader::mapPerson);
    }

    private static PersonSummary mapPerson(Attributes attrs)
            throws NamingException {
        String uid = (String) attrs.get("uid").get();
        String cn = (String) attrs.get("cn").get();
        String mail = attrs.get("mail") == null
                ? null : (String) attrs.get("mail").get();
        return new PersonSummary(uid, cn, mail);
    }
}
```

**Key points to understand:**

1. `LdapNameBuilder` constructs the DN from individual RDN components, properly escaping special characters in DN values. Never concatenate `"uid=" + uid + ",ou=people"` from user input.
2. `AttributesMapper` converts the LDAP attribute set into a Java object. For optional attributes like `mail`, check existence before reading.
3. Calling `lookup` on a nonexistent DN usually throws Spring LDAP's `NameNotFoundException`; this is a business case that must be handled explicitly (e.g., returning a not-found result).
4. For binary data or multi-valued attributes, do not blindly cast every value to `String`; read according to the type and cardinality defined by the schema.

When you also need the resulting entry's DN or want to modify the retrieved entry, use `ContextMapper`/`DirContextOperations` (such as `lookupContext(dn)`). `AttributesMapper` is better suited when you only need attributes.

## 4. Searching by Filter

If you do not yet know the DN, or need a list of users, use `search`. A query has three essential parts: **search base** (which branch to start from), **search scope** (how deep to traverse), and **filter** (which entries match the condition).

Examples of LDAP filters:

| Filter | Meaning |
| --- | --- |
| `(uid=linh)` | Entry has `uid` equal to `linh`. |
| `(objectClass=inetOrgPerson)` | Entry has object class `inetOrgPerson`. |
| `(&(objectClass=inetOrgPerson)(uid=linh))` | Both conditions are true (AND). |
| `(\|(sn=Nguyen)(sn=Tran))` | At least one condition is true (OR). |
| `(mail=*)` | Has the `mail` attribute (presence). |
| `(!(mail=*))` | Does not have the `mail` attribute (NOT). |

Use `LdapQueryBuilder` to build filters when values come from dynamic input:

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonSearch {
    private final LdapTemplate ldapTemplate;

    public PersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .countLimit(100)
                .timeLimit(5000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get(),
                                attrs.get("mail") == null
                                        ? null
                                        : (String) attrs.get("mail").get()));
    }
}
```

Here, `.is(uid)` treats the value as filter data rather than splicing input text directly into LDAP syntax. If a user enters `*` or `)(uid=*)`, direct string concatenation into a filter can alter the query's semantics. Use the builder, `EqualsFilter`, or Spring LDAP's parameterized mechanisms; only allow wildcards when the search feature genuinely requires them and syntax is controlled.

**Search scope:**

| Scope | Portion Traversed | When to Use |
| --- | --- | --- |
| `OBJECT_SCOPE` | Only the entry at the search base. | Checking conditions on an already-located entry. |
| `ONELEVEL_SCOPE` | Direct child entries of the base. | Listing immediate members of an OU. |
| `SUBTREE_SCOPE` | Base and all descendant branches. | Searching nested trees; apply sensible limits. |

`countLimit(100)` and `timeLimit(5000)` set client-side API limits on result count and query duration; the server may enforce stricter limits. When dealing with thousands of entries, implement **server-side LDAP paging** (e.g., LDAP Paged Results Control) and handle the page cookie; raising limits toward infinity is no substitute for paging. Optimize queries by narrowing the base/scope, filtering on indexed attributes, and requesting only the attributes actually needed.

Also distinguish **finding multiple results** from **finding a single result**: `search` normally returns a list. If business logic requires a unique account by `uid`, enforce and check uniqueness at the data/application layer rather than blindly taking the first element.

## 5. Adding a New Entry: `bind`

Adding an entry requires that the DN does not yet exist, appropriate write permissions are held, and attributes conform to the schema. For `inetOrgPerson`, attributes such as `cn` and `sn` are typically required by the object class chain.

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonWriter {
    private final LdapTemplate ldapTemplate;

    public PersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private Name personDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    public void create(String uid, String cn, String surname, String email) {
        Name dn = personDn(uid);
        DirContextAdapter entry = new DirContextAdapter(dn);

        entry.setAttributeValues("objectClass",
                new String[] {
                    "top", "person", "organizationalPerson", "inetOrgPerson"
                });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", cn);
        entry.setAttributeValue("sn", surname);
        entry.setAttributeValue("mail", email);

        ldapTemplate.bind(entry);
    }
}
```

`bind` in this context means **creating a new entry** via `LdapTemplate`'s API. Distinguish this from an **authentication bind**, which logs into LDAP with a DN/password: same word "bind", different purpose and API.

Before creating an entry, the application should validate input values, applicable schema rules, and account uniqueness rules. A prior "does not exist yet" check does not replace handling creation errors, because another process may create the same DN between the two steps.

## 6. Modifying Attributes: `modifyAttributes`

Modifying attributes should be an intentional, targeted update. Spring LDAP can read an entry as `DirContextOperations`, track modified attributes, and send only those changes to the server:

```java
import org.springframework.ldap.core.DirContextOperations;

// Inside PersonWriter:
public void updateEmail(String uid, String newEmail) {
    DirContextOperations entry = ldapTemplate.lookupContext(personDn(uid));
    entry.setAttributeValue("mail", newEmail);
    ldapTemplate.modifyAttributes(entry);
}
```

When you only need to send a specific change, you can use JNDI's `ModificationItem` directly:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

// Inside PersonWriter:
public void updatePhone(String uid, String phone) {
    ModificationItem replacePhone = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone));

    ldapTemplate.modifyAttributes(
            personDn(uid),
            new ModificationItem[] {replacePhone});
}
```

The three JNDI attribute modification modes:

- `ADD_ATTRIBUTE`: adds an attribute or value; may fail if the value already exists or the attribute is single-valued.
- `REPLACE_ATTRIBUTE`: replaces existing values of the attribute with the new set of values.
- `REMOVE_ATTRIBUTE`: removes the specified attribute or value; cannot remove an attribute required by the schema.

**Do not use `rebind` as a per-field update** when you do not intend to replace the entire entry: doing so can wipe out attributes omitted from the submitted object. For multi-valued attributes such as `member`, be clear about whether you are adding a member, removing a member, or replacing the entire list.

LDAP does not normally provide multi-entry transactions equivalent to a relational database transaction. If a workflow updates both a user and a group, design step-by-step error handling and recovery/reconciliation mechanisms when one step fails.

## 7. Renaming DNs and Deleting Entries

When an entry's identifier or location in the tree changes, use `rename`. To delete an entry, use `unbind`:

```java
// Inside PersonWriter:
public void changeUid(String oldUid, String newUid) {
    ldapTemplate.rename(personDn(oldUid), personDn(newUid));
}

public void delete(String uid) {
    ldapTemplate.unbind(personDn(uid));
}
```

`rename` changes the DN; renaming an RDN or moving an entry to another OU may be restricted by the server and account permissions. After renaming, DN references stored in other entries (such as `member` values on groups) must be checked against the LDAP system's actual behavior. Never assume every reference is updated automatically.

`unbind` deletes an entry. Normally you cannot delete an entry that still has child entries unless the server supports a dedicated subtree-delete operation. For employee accounts, a safer workflow typically **disables or transitions status** per organizational schema/policy before permanent deletion; this preserves auditability and lets related links be cleaned up.

## 8. Which API Should You Choose for Each Approach?

| API | Strengths | Caveats |
| --- | --- | --- |
| `LdapTemplate` | Covers `lookup`, `search`, `bind`, `modifyAttributes`, `rename`, `unbind`; ideal when control over DN and attributes is needed. | Requires mapping data manually or with a mapper. |
| `LdapClient` | Fluent API for expressive operations and clean result reading in supported Spring LDAP versions. | Exact syntax depends on library version; still requires understanding DN, filter, and schema. |
| ODM (`@Entry`, `@Id`, `@Attribute`) | Maps entries to Java objects, convenient for stable domain models. | Must declare object classes, DN, attribute types, and update behavior properly; does not hide server constraints. |

Example shape of an ODM class:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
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

    // Default constructor, getters/setters as required by ODM.
}
```

The same business requirement can be implemented with several APIs; choose based on the level of operation control needed, entry structure, and the Spring LDAP version in use. In particular, saving a Java object through ODM does not alter the LDAP server's schema validation rules or access permissions.

## 9. Errors, Security, and Operational Correctness

| Scenario | Common Symptom | How to Handle |
| --- | --- | --- |
| DN does not exist | LDAP result code `32` / `NameNotFoundException`. | Check base DN, relative DN, and naming rules; return "not found" if appropriate. |
| DN already exists on create | LDAP result code `68` / `NameAlreadyBoundException`. | Return duplicate-identifier error; avoid unintended overwrites. |
| Insufficient permissions | LDAP result code `50` / insufficient access rights. | Check ACLs, bind account, and target OU; never self-escalate privileges. |
| Schema/constraint violation | LDAP result code `65` (object class violation) or `19` (constraint violation). | Check `objectClass`, required attributes, value syntax, and cardinality. |
| Invalid credentials | LDAP result code `49` / invalid credentials. | Check service account, password, and bind config; never log secrets. |
| Network/TLS error or search limit | Timeout, connection error, size/time limit exceeded. | Check network and certificates; narrow scope/filter, paginate; apply bounded retries when appropriate. |

Key principles when building directory-access APIs:

1. **Validate inputs against business rules** (UID format, name length, email) and build DNs/filters using APIs with proper escaping. Validation does not replace escaping.
2. **Minimize returned data**, especially personal information. Never put passwords, hashes, tokens, or sensitive attributes into DTOs or logs.
3. **Separate privileges** across read, write, and authentication functions. A service account should not hold tree-wide admin rights if it only manages `ou=people`.
4. **Use TLS properly**, verify certificates, and configure appropriate connection/query timeouts. If using pooling, check the impact of binding with different identities and ensure authenticated sessions are never improperly reused.
5. **Distinguish idempotent/safe retries**: searches can be retried after transient errors, whereas create/delete/modify operations must verify actual state before retrying to avoid unintended side effects.
6. **Do not treat all LDAP servers as identical**: schemas, operational attributes, password rules, paged results support, `member`/`memberOf`, and DN modification rules can differ.

For user authentication, a search finding an entry does not prove the password is correct. The typical flow finds the DN using a trusted identifier and then performs an authentication bind or server-appropriate authentication mechanism; never compare passwords in application code by reading an LDAP attribute.

## 10. Business Flow Example: Syncing an Employee

Suppose an HR application needs to sync user `uid=linh` into `ou=people`:

1. **Search** by `uid` filter with search base `ou=people`, appropriate scope, and result limit.
2. **If no entry exists**, create it via `bind` with required object classes and attributes; handle the race condition where another process created it concurrently.
3. **If the entry already exists**, use `lookup` or `lookupContext` to inspect current data, and update only attributes owned by the application.
4. **If the identifier changes**, run `rename` per the system's DN conventions and check group references.
5. **Re-read to verify** the result was saved accurately; record minimal necessary audit logs without logging sensitive data.

A seemingly minor directory change can affect logins or group permissions. Therefore, agree on the "source of truth" for each attribute: for example, HR owns `cn`/`mail`, while LDAP or IAM owns account status and groups. Never let two applications concurrently overwrite the same field without conflict-resolution rules.

## 11. Practice and Self-Check

Use a test LDAP directory (e.g., a test server with an appropriate schema), an account with restricted permissions on a sample OU, and a predefined LDIF dataset. Perform these steps:

1. Load entry `uid=linh`; verify `lookup` with relative DN `uid=linh,ou=people` returns `cn` and `mail`.
2. Run `search` by `uid`, then switch `SUBTREE_SCOPE` to `ONELEVEL_SCOPE` to observe the difference when child OUs are added.
3. Search with a UID containing filter special characters; confirm the search condition still treats them as literal input data.
4. Create `uid=an` with `bind`, then attempt to create the same DN again and verify your application handles the duplicate error.
5. Update `mail` with `modifyAttributes`; read it back to ensure `cn`/`sn` were not lost.
6. Rename the RDN of a test entry, verify the old DN is no longer found, and confirm the new DN works.
7. Delete the test entry, verify `lookup` no longer finds it, and also attempt a write using a read-only account to observe the permission error.

**Self-assessment questions:**

- Why is `lookup` usually preferable to `search` when the exact DN is already known?
- What is the difference between RDN, DN, search base, and base DN in `ContextSource`?
- If you need to add one `member` value to a group, why can `REPLACE_ATTRIBUTE` cause data loss?
- Why are result count limits and paging two distinct mechanisms?
- When `rename` succeeds but an application still fails to log in, which references and assumptions should you inspect?

### Takeaways

In **Spring LDAP**, choose **`lookup` for a specific DN, `search` for filter conditions, `bind` to create, `modifyAttributes` to edit, `rename` to change a DN, and `unbind` to delete**. APIs are just tools; correctness depends on constructing DNs/filters safely, understanding schemas, setting proper search scopes and permissions, and knowing how the LDAP server handles each operation.
