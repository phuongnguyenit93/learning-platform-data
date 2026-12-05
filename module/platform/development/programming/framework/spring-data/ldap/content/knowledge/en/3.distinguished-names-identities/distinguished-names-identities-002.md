# Absolute DNs and DNs Relative to a Configured Base

In **Spring Data LDAP**, an application accesses an LDAP directory using a Spring Data LDAP repository or `LdapTemplate`. Each entry resides in a hierarchical tree with a **Distinguished Name (DN)** identifying its location; mapping to Java objects, searching, reading, and updating all require consistent DN usage. A very common mistake is passing a **full DN** to an API expecting a **DN relative to the configured base**: the path gets duplicated, queries fail to find the entry, or operations target the wrong branch.

This lesson explains how to read DNs, distinguish a Relative Distinguished Name (RDN) from a relative DN, understand the base DN of `LdapContextSource`, write safe code to build DNs and queries, and write tests to catch DN composition errors before the application connects to an actual directory.

## 1. DNs Represent an Entry's Location in the LDAP Tree

Suppose the directory has the following entries:

```text
dc=org
└── dc=example
    ├── ou=people
    │   ├── uid=lan
    │   └── uid=binh
    └── ou=groups
        └── cn=developers
```

Lan's full DN path is:

```text
uid=lan,ou=people,dc=example,dc=org
```

Read a DN from **left to right**: the most specific RDN comes first, followed by the RDNs of the parent entry and higher levels. In the example:

- `uid=lan` is the **RDN** (*Relative Distinguished Name*) of the entry relative to its parent entry `ou=people,...`.
- `ou=people` is the RDN of the container holding user entries.
- `dc=example,dc=org` is the naming suffix of the directory, typically used by the application as the **base DN**.
- The string `uid=lan,ou=people,dc=example,dc=org` is the **full DN** identifying the entry in the example naming tree.

An RDN can contain multiple attribute/value pairs (multi-valued RDN), such as `cn=Lan+uid=lan`; therefore, do not assume every RDN always contains only one `=` sign. A DN is a **sequence of RDNs**, not a file path with a leading `/`.

Example LDAP entry in LDIF format:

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

`objectClass` classes/schema define the valid attributes of an entry; the **DN determines the entry's location and name**, whereas attributes such as `cn` and `mail` are data. The `uid` field appears in both the RDN and the entry's attributes because it is used for naming; not every attribute of an entry appears in its DN.

## 2. "Absolute" and "Relative" Always Require a Reference Point

In applications, referring to an **absolute DN** usually means the **full DN within the naming tree under consideration**, for example `uid=lan,ou=people,dc=example,dc=org`. A **relative DN** is the remaining part of the DN after stripping the base of the context chosen by the application.

Example with the same entry:

| Base DN Selected by Connection | DN to Pass Relative to Base | Full DN of Entry |
|---|---|---|
| `dc=example,dc=org` | `uid=lan,ou=people` | `uid=lan,ou=people,dc=example,dc=org` |
| `ou=people,dc=example,dc=org` | `uid=lan` | `uid=lan,ou=people,dc=example,dc=org` |
| `uid=lan,ou=people,dc=example,dc=org` | Empty DN `""` | `uid=lan,ou=people,dc=example,dc=org` |

You can visualize the formula:

```text
Full DN = Relative DN + base DN

Example:
uid=lan,ou=people + dc=example,dc=org
  = uid=lan,ou=people,dc=example,dc=org
```

This is an ordered **composition of RDN components**, and should not be performed via arbitrary string concatenation in code.

Key distinctions:

1. An **RDN** is a single name component relative to the immediate parent entry, such as `uid=lan`.
2. A **DN relative to the base** can contain **multiple RDNs**, such as `uid=lan,ou=people`.
3. A **full DN** is not syntactically labeled "absolute". The same DN string may act as a full name when connecting to one naming context, yet be a relative name when viewed from a higher context. When working with Spring LDAP, you must explicitly know the **configured base**.

The LDAP root DSE has an empty DN `""` at the protocol level. However, if `LdapContextSource` has configured the base `dc=example,dc=org`, many `LdapTemplate` calls with an empty relative DN will refer to the **entry at the configured base**, not automatically to the server's root DSE. Do not conflate these two contexts.

## 3. Where Is Spring LDAP's Base DN Applied?

`LdapContextSource` is the component that creates the JNDI context for `LdapTemplate` and Spring Data LDAP components sharing the same context. When an application configures:

```java
LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
// userDn and password are provided from the configuration/secrets system;
// Spring manages ContextSource bean initialization in a real application.
```

then `dc=example,dc=org` becomes the **DN anchor** for LDAP operations using this context.

A familiar Spring Boot configuration example:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Here:

- `spring.ldap.base` is the base used by Spring LDAP to resolve **relative DNs in operations**.
- `spring.ldap.username` is the bind identity used for authentication. If the directory accepts this DN format, the value is the **full DN of the bind account**; do not omit the base suffix just because the application base is configured.
- `ldap.example.org` is a placeholder host; a real application uses the endpoint, TLS, and account provided by the directory system.

Assuming the base is `dc=example,dc=org`, the relationship between API parameters and the actual entry is:

| Operation with `LdapTemplate` | Passed DN/base | Actual Target |
|---|---|---|
| `lookup(...)` | `uid=lan,ou=people` | `uid=lan,ou=people,dc=example,dc=org` |
| `lookup(...)` | `ou=people` | `ou=people,dc=example,dc=org` |
| `lookup(...)` | `""` | `dc=example,dc=org` |
| `search(...)` with `base("ou=people")` | `ou=people` as search base | Searches under branch `ou=people,dc=example,dc=org` |

**Pitfall:** if you pass `uid=lan,ou=people,dc=example,dc=org` as a **relative DN** in a context whose base is already `dc=example,dc=org`, the name may resolve to a path with a duplicated base suffix:

```text
uid=lan,ou=people,dc=example,dc=org,dc=example,dc=org
```

The directory may then report that the object was not found or throw a naming error, even though the entry actually exists. You must establish a clear contract at the **API boundary**: does the method expect a full DN or a DN relative to the context base? Never mix the two arbitrarily.

## 4. Building DNs with LdapNameBuilder Instead of String Concatenation

When constructing DNs in Java, use types and utilities that understand LDAP name structure:

- `javax.naming.Name` is the JNDI interface representing a name.
- `javax.naming.ldap.LdapName` is the representation of a DN following LDAP syntax.
- `org.springframework.ldap.support.LdapNameBuilder` builds a `Name` from RDNs and automatically escapes special values according to DN rules.

Suppose the context base is `dc=example,dc=org`; we only build the **relative part** for the user:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan";

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

System.out.println(relativeDn);
// uid=lan,ou=people
```

If a **full DN** representation is needed for sanitized logs, documentation, or operations outside the context:

```java
Name fullDn = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", uid)
        .build();

System.out.println(fullDn);
// uid=lan,ou=people,dc=example,dc=org
```

For user-supplied values, **do not** construct a DN like this:

```java
// Unsafe: input may inject unintended RDN components.
String unsafeDn = "uid=" + userInput + ",ou=people";
```

For example, a `uid` containing a comma such as `"lan,team"` must be escaped as **the value of the same RDN**, rather than letting the comma be interpreted as a new RDN boundary. `LdapNameBuilder.add("uid", userInput)` encodes the value for this purpose.

**DN escaping is different from LDAP filter escaping.** Use `LdapNameBuilder` when creating entry names; use `LdapQueryBuilder` or the appropriate `LdapEncoder` when creating values inside LDAP filters. Do not blindly embed a DN-escaped string into a filter, and do not concatenate filters from user input.

## 5. Reading an Entry by Relative DN

At the application layer, for instance, the following service receives a `uid` from business logic, builds a relative DN, and calls `LdapTemplate.lookup(...)`. With base `dc=example,dc=org`, the method reads `uid=lan,ou=people,dc=example,dc=org`:

**`PersonDirectory.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String findFullName(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(relativeDn, attrs -> {
            Attribute cn = attrs.get("cn");
            if (cn == null || cn.size() == 0) {
                throw new InvalidAttributeValueException("Missing cn attribute");
            }
            return (String) cn.get();
        });
    }
}
```

`lookup` accesses **one specific DN**, unlike `search` which finds multiple entries by base/scope/filter. If the entry does not exist, the application must handle the appropriate exception (typically `NameNotFoundException` translated by Spring LDAP) rather than assuming it will receive `null`.

In this example, the DN passed to `lookup` **does not contain** `dc=example,dc=org` because `LdapContextSource` already supplies that part. When changing the connection base to `ou=people,dc=example,dc=org`, you should pass only `uid=lan` in the equivalent call instead of keeping `uid=lan,ou=people`.

## 6. Relative Search Base and Search Scope

A query does not necessarily know an entry's DN in advance; in that case, the application chooses a **search base** under the connection base, then sets `scope` and `filter`:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// ldapTemplate has been configured by Spring with base dc=example,dc=org.
LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan");

List<String> names = ldapTemplate.search(ldapQuery, attrs -> {
    return (String) attrs.get("cn").get();
});
```

`base("ou=people")` in the example is **relative** to `dc=example,dc=org`. Three common scope levels:

| Scope | Searched Under Search Base? | Example with Base `ou=people,dc=example,dc=org` |
|---|---|---|
| `OBJECT` | Only the entry at the base | Only the `ou=people` entry |
| `ONELEVEL` | Immediate child entries, excluding the base | `uid=lan`, `uid=binh` inside `ou=people` |
| `SUBTREE` | The base entry and all descendant levels | Both `ou=people` and entries beneath it at any depth |

`where("uid").is("lan")` builds the LDAP filter and escapes the value; it **does not replace** safe DN construction when code needs to call `lookup`. Note that if users are allowed to vary the search base, you must validate permitted branches so they cannot arbitrarily widen searches across the entire directory.

In repository-based applications, ODM mapping annotations such as `@Entry`, `@Id`, and `@Attribute` describe the Java entry. `@Entry(base = "ou=people")` describes the target area **under the context base**. The DN path in the object and how the repository sets its base must follow Spring LDAP conventions; do not add `@Entry.base`, `ContextSource.base`, and the DN suffix together again. When writing custom repositories or transferring entities between contexts, verify the DN explicitly at every boundary.

## 7. Receiving DNs from Search Results: Avoiding Loss of Base Reference

An entry can be referenced at multiple levels:

```text
Full DN in directory:
uid=lan,ou=people,dc=example,dc=org

DN relative to ContextSource.base = dc=example,dc=org:
uid=lan,ou=people

DN relative to search base = ou=people:
uid=lan
```

Depending on the API, DN information may be returned against different reference points:

- At the **LDAP protocol** level, `SearchResultEntry.objectName` carries the entry's DN.
- In **JNDI**, `SearchResult.getName()` may be a name relative to the query's context; check both `isRelative()` and `getNameInNamespace()` when supported by the provider.
- In **Spring LDAP**, `ContextMapper`/`DirContextOperations` provides access to the DN attached to the mapped context. You must check the DN contract of the layer you are using before writing it back to another repository or generating URLs for external systems.
- `AttributesMapper` only receives `Attributes` and **does not directly receive the entry's DN**. If a DTO requires the DN, use a mapper/API that supports the DN context.

**Do not take `uid` and infer the full DN** unless you are certain the entry always resides directly in `ou=people` with no composite names or relocations. The same `uid=lan` can exist in both `ou=people` and `ou=contractors`; `uid` alone is not a global key.

To exchange a DN across different services, explicitly specify:

1. Is this a **full DN** or a **relative DN**?
2. If relative, which **base DN** is used?
3. Which directory/naming context does the data belong to?

If an API interface only has a `dn` field without defining these three points, switching configuration to a different base can easily cause failures.

## 8. Renaming or Moving an Entry Changes Its DN

Because a DN uses tree position as part of its identifier, it can **change on rename/move**. For example:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan2,ou=people,dc=example,dc=org
```

With base `dc=example,dc=org`, `LdapTemplate.rename(...)` takes **two relative names**:

```java
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan2")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

This is an example of changing an RDN under the same parent. Moving an entry to another branch requires write permissions and server support for DN modification operations; not every LDAP topology allows moving entries across naming contexts or servers. After changing a DN, links or caches storing the old DN must also be updated according to business rules.

**A DN is not necessarily an immutable identifier** for a user. If the system requires an ID that remains constant across rename/move operations, consider a stable identifier attribute provided by the directory (such as `entryUUID` or `objectGUID`, depending on the server/schema), with clear rules for each backend. Do not assume those attributes are present or equivalent across all LDAP directories.

## 9. Common Errors and Root-Cause Diagnosis

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `lookup` reports not found even though entry exists | A full DN was passed to an API expecting a relative DN, causing base duplication | Log the connection base and DN argument; build a proper relative DN |
| Data found under `people` branch but missing under `groups` | Search base is restricted to `ou=people` or scope is too narrow | Review search base and `OBJECT`/`ONELEVEL`/`SUBTREE` |
| A DN works on machine A but fails on machine B | Two `ContextSource` instances use different bases, or topologies differ | Standardize the DN API contract and each source's context configuration |
| A `uid` containing a comma causes incorrect results | String concatenation of DN from unescaped input | Use `LdapNameBuilder.add(attribute, value)` |
| Search by `uid` returns results but lookup by DN fails | Entry is not in the assumed branch, or referenced DN has changed | Obtain the entry's actual location from the search context |
| Changing a DN breaks old lookups | The DN changed after a rename/move | Update references and consider an immutable ID |
| `attrs.get("dn")` returns `null` | The DN is not automatically an LDAP attribute of the entry | Use a DN-returning API or an appropriate `ContextMapper` |

Errors in LDAP operations can also stem from read permissions, schema, naming contexts, referrals, and TLS connections. Therefore, **having the right DN** is a necessary condition, though not sufficient on its own to guarantee an operation succeeds.

## 10. Testing DN Construction

You can test DN construction rules independently of an LDAP server. Example with JUnit 5:

**`DistinguishedNameTest.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DistinguishedNameTest {

    @Test
    void buildsRelativeAndFullDnFromTheSameEntry() {
        Name relative = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        Name full = LdapNameBuilder.newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", "lan")
                .build();

        assertEquals("uid=lan,ou=people", relative.toString());
        assertEquals("uid=lan,ou=people,dc=example,dc=org",
                full.toString());
    }

    @Test
    void commaInsideUidIsNotAnExtraRdn() throws Exception {
        Name relative = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan,team")
                .build();

        LdapName parsed = new LdapName(relative.toString());
        assertEquals(2, parsed.size());
        assertEquals("uid", parsed.getRdn(parsed.size() - 1).getType());
        assertEquals("lan,team",
                parsed.getRdn(parsed.size() - 1).getValue());
    }
}
```

The test above verifies name construction and comma escaping; it does **not** prove the server holds a corresponding entry.

For integration tests against an LDAP test directory, verify the following:

1. Bind a sample entry at `uid=lan,ou=people,dc=example,dc=org`.
2. With `ContextSource.base = dc=example,dc=org`, call `lookup` with `uid=lan,ou=people`: receive the expected entry.
3. Use `search(base("ou=people"), scope ONELEVEL)`: receive only the expected immediate child entries.
4. Try configuring the base as `ou=people,dc=example,dc=org` and look up with `uid=lan`: the result should be equivalent.
5. Intentionally pass a full DN to a call expecting a relative DN in a test environment and inspect the error to recognize base-duplication issues.
6. Test renaming in a test environment with sufficient permissions and verify the old name is no longer accessible as before.

When using multiple LDAP backends, repeat the tests above for each actual naming context; a DN may be syntactically valid yet lie outside the region managed by the current server.

## 11. Self-Check Questions

1. With base `dc=example,dc=org`, which DN must you pass to `lookup` to read `uid=lan,ou=people,dc=example,dc=org`?
2. When changing the base to `ou=people,dc=example,dc=org`, how does the relative value change?
3. How does the RDN `uid=lan` differ from the relative DN `uid=lan,ou=people`?
4. Why does `query().base("")` in an application with a configured base not automatically query the root DSE?
5. Why is `LdapNameBuilder` needed when a `uid` value contains commas or special characters?
6. After renaming an entry, why should a DN not be used as an immutable identifier in a public API?

**Key Takeaway:** A full DN identifies an entry's location in the namespace; a relative DN only has meaning once the **base** is known. In Spring Data LDAP/Spring LDAP, `ContextSource.base` is the key reference point for `lookup`, `search`, and naming operations. Build DNs from RDNs using dedicated tools, define the DN type clearly at API boundaries, and test against the actual base configuration.

### References

- IETF [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, entry, DN, RDN, and naming context concepts.
- IETF [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN string representation and escaping rules.
- Oracle Java SE: [`LdapName`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html), [`Rdn`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html).
- Spring LDAP API: [`LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html), [`LdapContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/LdapContextSource.html), [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
