# Search, Compare, and Reading Entry Data in Spring Data LDAP

## 1. Three LDAP Data Reading Needs

In **Spring Data LDAP**, a Java application communicates with a directory service through repositories and `LdapTemplate` (from Spring LDAP). Directory data is organized into **entries** with a Distinguished Name (**DN**), attributes (`uid`, `cn`, `mail`, ...), and one or more `objectClass` values that define schema rules.

When building features to look up employees or check group membership, you typically encounter three needs:

1. **Search:** the exact DN is not yet known; find entries matching a filter within a branch scope.
2. **Compare:** the DN, attribute, and value to check are known; find out whether the server evaluates that value as matching the entry's attribute.
3. **Reading an entry by DN:** the exact DN is known and you want to fetch the required attributes of that entry.

All three share the goal of reading data, but their **inputs, outputs, and access permissions** differ. Notably, in the LDAPv3 protocol there is no separate message named `Read`; reading a specific entry can be performed via a **Search with `baseObject` scope**, or is provided by Java libraries as a `lookup` API.

### Illustrative Directory Tree

Suppose the application's `ContextSource` is configured with base DN `dc=example,dc=org`:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice                objectClass: inetOrgPerson
│   │   ├── cn: Alice Nguyen
│   │   ├── uid: alice
│   │   └── mail: alice@example.org
│   ├── uid=bob                  objectClass: inetOrgPerson
│   │   ├── cn: Bob Tran
│   │   └── uid: bob
│   └── ou=interns
│       └── uid=carol            objectClass: inetOrgPerson
│           └── uid: carol
└── ou=groups
    └── cn=reviewers             objectClass: groupOfUniqueNames
        ├── cn: reviewers
        └── uniqueMember: uid=alice,ou=people,dc=example,dc=org
~~~

Alice's full DN is `uid=alice,ou=people,dc=example,dc=org`. When using `LdapTemplate` with the base configured above, you usually pass the DN **relative to the base**, for example `uid=alice,ou=people`. In `ldapsearch`/`ldapcompare` commands, pass the full DN.

## 2. Distinguishing Search, Compare, and Reading by DN

| Criterion | Search | Compare | Read by DN (`lookup`) |
| --- | --- | --- | --- |
| Input | Base DN, scope, filter, attributes to return | A DN, an attribute name, a value to compare | A known DN, list of attributes to retrieve |
| Purpose | Find one or more entries | Verify an assertion on a single entry | Retrieve data of a single entry |
| Result | List of entries/attributes matching the filter | `compareTrue`, `compareFalse`, or LDAP error | Entry attributes, or error if the entry does not exist |
| Scope | `OBJECT`, `ONELEVEL`, `SUBTREE` | One specific DN | One specific DN |
| Value readability | Yes, subject to requested attributes and ACLs | Does not return attribute values | Yes, per requested attributes and ACLs |
| Tools | `LdapTemplate.search(...)`, repository | `ldapcompare` command, clients implementing Compare; optionally Spring Security LDAP | `LdapTemplate.lookup(...)`, `lookupContext(...)` |

Do not think of Compare as calling `String.equals(...)` after reading an attribute. **LDAP Compare** is evaluated by the server according to the **schema's equality matching rule** for the corresponding attribute type; for instance, some attributes use case-insensitive matching, though this depends on the schema.

## 3. Search: Finding Entries with Base DN, Scope, and Filter

An LDAP Search has these core components:

- **Base DN:** starting point for the search, e.g., `ou=people,dc=example,dc=org`.
- **Scope:** `OBJECT` examines only the base; `ONELEVEL` examines direct children; `SUBTREE` examines both the base and all descendants.
- **Filter:** filtering condition, e.g., `(objectClass=inetOrgPerson)`, `(uid=alice)`, or `(&(objectClass=inetOrgPerson)(uid=alice))`.
- **Attribute selection:** attribute names to retrieve, e.g., `uid`, `cn`, `mail`.
- **Limits:** limits on result count, time, and rules allowed by the server.

The filter `(uid=alice)` means **find entries whose `uid` attribute matches `alice`** within the chosen scope. This filter does not itself determine Alice's DN. If `ONELEVEL` scope is used at `ou=people`, Carol located deeper under `ou=interns` will not be evaluated, even though Carol matches the filter.

### 3.1. Finding Entries via `LdapQueryBuilder`

The illustrative snippet uses `LdapTemplate` already configured by Spring Boot or the application with an LDAP `ContextSource`. Assume the application runs on Java 17 or later to use `record`.

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PeopleReader {
    private final LdapTemplate ldapTemplate;

    public PeopleReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonView(String uid, String cn, String mail) {}

    private static String getText(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        return value == null ? null : value.toString();
    }

    private static PersonView toPerson(Attributes attrs)
            throws NamingException {
        return new PersonView(
            getText(attrs, "uid"),
            getText(attrs, "cn"),
            getText(attrs, "mail")
        );
    }

    public List<PersonView> searchByUid(String suppliedUid) {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(100)
            .timeLimit(3000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(suppliedUid);

        return ldapTemplate.search(ldapQuery, PeopleReader::toPerson);
    }
}
~~~

With the sample data, `searchByUid("alice")` returns a list containing one `PersonView("alice", "Alice Nguyen", "alice@example.org")`, assuming the bound account has permission to search and read those attributes.

Keep in mind:

- `LdapQueryBuilder` builds the filter from input values and **escapes values** for valid LDAP filter syntax. Never write `"(&(uid=" + suppliedUid + ")...)"` manually, as it invites LDAP injection.
- Attribute names passed to `where(...)` must be chosen from trusted source code. Do not allow users to freely supply attribute names to splice into queries.
- `attributes("uid", "cn", "mail")` requests only the needed attributes. There is no need to load every attribute of an entry.
- `.countLimit(100)` and `.timeLimit(3000)` are client/API-side search limits; the server may still enforce lower limits, and a search can throw an error when limits are exceeded.
- Because Search returns a list, **never implicitly assume there is only one entry**. If business logic requires uniqueness, explicitly check the result count and handle both `0` and greater than `1` cases.
- The order of results returned by the directory is not guaranteed to be a desired order; use server-supported sorting or sort after receiving the data if needed.

`AttributesMapper<T>` receives the attributes returned by the server and converts them into a Java object. It **does not provide the entry's DN** in the `Attributes` parameter itself; if you need the DN in the result, use `ContextMapper<T>`/`DirContextOperations` or an appropriate entry-mapping API.

### 3.2. Searching with `SearchControls` Instead of the Query Builder

When you need to configure JNDI `SearchControls` directly, you can place the following snippet inside a method of `PeopleReader` to reuse the `toPerson` mapper:

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(50);
controls.setTimeLimit(3000);

List<PeopleReader.PersonView> directPeople = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    PeopleReader::toPerson
);
~~~

On the example tree, `ONELEVEL` evaluates only Alice and Bob; Carol is one level deeper under `ou=interns`. `PeopleReader::toPerson` can still return `mail == null` if the server does not send `mail` because the request asked only for `uid` and `cn`.

Note: in JNDI, `SearchControls.OBJECT_SCOPE` corresponds to `baseObject`, `ONELEVEL_SCOPE` corresponds to `singleLevel`, and `SUBTREE_SCOPE` corresponds to `wholeSubtree` in LDAPv3.

## 4. Reading a Single Entry with a Known DN

If the application already stores Alice's DN, there is no need to search the entire branch by UID. `LdapTemplate`'s `lookup(...)` API lets you fetch the entry directly and map its attributes.

~~~java
import javax.naming.ldap.LdapName;

// Assume this code resides in PeopleReader:
public PersonView readByDn() throws Exception {
    return ldapTemplate.lookup(
        new LdapName("uid=alice,ou=people"),
        new String[] {"uid", "cn", "mail"},
        PeopleReader::toPerson
    );
}
~~~

Example result: `PersonView("alice", "Alice Nguyen", "alice@example.org")`.

To retrieve an object containing the entry's context information as well, use:

~~~java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations alice =
    ldapTemplate.lookupContext("uid=alice,ou=people");

String displayName = alice.getStringAttribute("cn");
String[] classes = alice.getStringAttributes("objectClass");
~~~

In the example above, `objectClass` is a **multi-valued** attribute, so use `getStringAttributes(...)` when you need to read all values instead of assuming a single value.

**Entry not found** must be handled distinctly. A `lookup` on a non-existent DN typically raises an exception (translated by Spring LDAP from LDAP/JNDI errors, such as `NameNotFoundException`), whereas a `search` with a non-matching filter on a valid branch returns an empty list. Do not catch all exceptions and turn them into "entry not found": network, TLS, bind, and ACL errors must be reported differently.

### Reading an Entry According to the LDAP Protocol

At the protocol layer, reading a specific entry can be viewed as a Search with:

~~~text
base DN = uid=alice,ou=people,dc=example,dc=org
scope   = baseObject (OBJECT)
filter  = (objectClass=*)
attrs   = uid, cn, mail
~~~

`OBJECT` scope **includes the base entry itself**, excluding its children. However, the filter `(objectClass=*)` must still match the entry; access permissions and the entry's existence also affect the result.

## 5. Compare: Checking a Value Without Retrieving Attributes

In LDAPv3, **CompareRequest** consists of:

- `entry`: DN of the entry to check.
- `ava`: an *attribute-value assertion* pair, consisting of the attribute name and the value to match.

Example: DN `cn=reviewers,ou=groups,dc=example,dc=org`, attribute `uniqueMember`, value `uid=alice,ou=people,dc=example,dc=org`.

~~~text
CompareRequest:
  DN:        cn=reviewers,ou=groups,dc=example,dc=org
  Attribute: uniqueMember
  Value:     uid=alice,ou=people,dc=example,dc=org

CompareResponse:
  compareTrue     if the assertion value matches according to the equality matching rule
  compareFalse    if the assertion does not match
  LDAP error      if the entry does not exist, insufficient permissions, schema error...
~~~

`compareFalse` **does not mean the same thing** as "DN does not exist". For an invalid DN, the server may return `noSuchObject`. Furthermore, **compare** permissions and **read/search** permissions may differ under ACLs; always test with the application's actual bind account.

### 5.1. Testing Compare Directly with `ldapcompare`

OpenLDAP's `ldapcompare` tool lets you send an LDAP Compare request:

~~~bash
ldapcompare -x -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  "cn=reviewers,ou=groups,dc=example,dc=org" \
  "uniqueMember:uid=alice,ou=people,dc=example,dc=org"
~~~

In this example, `-W` prompts for the password; the `ldaps://` URL assumes the server supports TLS and its certificate is verified. With the initial data, the expected comparison result is `TRUE`; replacing Alice with Bob (not a member of the group) is expected to return `FALSE`, provided ACLs allow it.

Assertion values may contain special characters; in Java programs, let the LDAP library construct the request and encode data types properly. Never interpolate sensitive values directly into shell commands.

### 5.2. Java API: Distinguishing Native Compare from Condition-Checking Search

In **Spring LDAP `LdapTemplate`**, the common read APIs are `search(...)`, `lookup(...)`, and `lookupContext(...)`; `LdapTemplate` does not provide a `compare(dn, attribute, value)` call as a standard method of its own.

If the application integrates **Spring Security LDAP**, the `SpringSecurityLdapTemplate` class provides `compare(String dn, String attributeName, Object value)` to perform an LDAP Compare:

~~~java
import org.springframework.ldap.core.ContextSource;
import org.springframework.security.ldap.SpringSecurityLdapTemplate;

// Requires the spring-security-ldap dependency.
SpringSecurityLdapTemplate securityLdap =
    new SpringSecurityLdapTemplate(contextSource);

boolean matches = securityLdap.compare(
    "cn=reviewers,ou=groups",
    "uniqueMember",
    "uid=alice,ou=people,dc=example,dc=org"
);
~~~

In this example, `contextSource` is a `ContextSource` bean already configured with base DN `dc=example,dc=org`. This snippet uses the **Spring Security LDAP API**, which is not present automatically in a project that only adds Spring Data LDAP. Choose a Spring Security version compatible with the Spring LDAP version in use.

If only `LdapTemplate` is available, you can test the condition **with an OBJECT-scoped Search**, though that is still a **SearchRequest**, not a CompareRequest:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public boolean containsMember(String memberFullDn) {
    LdapQuery q = query()
        .base("cn=reviewers,ou=groups")
        .searchScope(SearchScope.OBJECT)
        .attributes("1.1") // Only checks for a match, requests no attributes.
        .where("uniqueMember").is(memberFullDn);

    return !ldapTemplate.search(q, attrs -> Boolean.TRUE).isEmpty();
}
~~~

The special selector `"1.1"` in LDAPv3 means requesting no attributes at all. The snippet relies solely on Search returning a matching entry, without using its attributes. Both approaches may return `true` in a favorable example, yet **they are not equivalent in protocol, error handling, or authorization**:

- Compare returns `compareTrue`/`compareFalse` or an error; Search returns a list of matching entries or an error.
- ACLs for Compare and Search may differ.
- Search still uses filters/scope and is subject to search limits; Compare targets the exact DN.
- If `search` is denied due to lacking search permission, you must not infer that the user does not belong to the group.

**Do not use Compare to verify user passwords yourself** merely to avoid fetching the password value. LDAP Compare behavior on password attributes depends on the directory, hashing scheme, and server policy; for application login, use **bind authentication** or properly configured Spring Security LDAP.

## 6. Reading Entries and Mapping Objects in Spring Data LDAP

`LdapTemplate` is suitable when you need fine-grained control over query components or need to read dynamic attributes. Once entries are mapped to POJOs, **Spring Data LDAP repositories** can express familiar read cases as repository queries.

Basic mapping structure example:

~~~java
import javax.naming.Name;
import org.springframework.data.annotation.Id;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;

@Entry(
    base = "ou=people",
    objectClasses = {"inetOrgPerson", "top"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    // No-arg constructor, getters/setters per the mapping mechanism in use.
}
~~~

A repository can read by DN via the appropriate repository API and find entries by attribute via derived query methods, such as `findByUid(String uid)`, when the entity and repository are configured properly. Searches executed by the repository are still governed by the directory's **schema, base DN, scope, filter, and ACLs**; a method name does not prove that the application sent an LDAP CompareRequest.

Notes when reading multiple attributes:

- An entry may have multiple `objectClass` values; `objectClass` defines type metadata and mandatory/optional attribute rules.
- An attribute like `member` or `uniqueMember` may contain **multiple values**. Use a collection/array for mapping when you need to read all values.
- Optional attributes like `mail` may be absent. Mappers should check for `null` and data types rather than unconditionally calling `attrs.get("mail").get()`.
- Certain attributes hold binary data (`jpegPhoto`, certificates) and must be mapped to `byte[]`, not coerced to `String`.
- Operational attributes like `modifyTimestamp` and `createTimestamp` may not be returned unless explicitly requested, or if ACLs disallow them.
- If the entry's DN is needed during a search, use context-aware mapping (`ContextMapper`, `DirContextOperations`) or appropriate ODM. `AttributesMapper` only receives attributes.

## 7. Cross-Checking in Practice with `ldapsearch`

The `ldapsearch` tool helps compare Java query behavior against a live server.

**Find everyone under `ou=people`, including child OUs:**

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" dn uid cn mail
~~~

**Find people only one level directly beneath `ou=people`:**

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(objectClass=inetOrgPerson)" dn uid
~~~

**Read Alice's exact entry by DN:**

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn mail
~~~

When a command returns missing attributes, check the requested attribute list, access permissions, and schema. If the command returns no entries, inspect the **base DN, scope, filter**, and the LDAP error reported by the server instead of concluding the data does not exist.

## 8. Common Errors, Access Permissions, and Performance

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Search returns an empty list | Wrong filter, wrong base DN, scope too narrow, ACL | Verify DN, filter, try a minimal query with an appropriate test account |
| Lookup by DN fails | DN does not exist, wrong relative/absolute DN passed, ACL, or connection error | Check full DN, `ContextSource` base, and specific error |
| Compare returns `compareFalse` | Assertion does not match value under equality rule | Check attribute/value and schema; do not assume DN does not exist |
| Compare fails with `noSuchObject` | Target DN does not exist or is inaccessible | Check DN and error/ACL details |
| Entry exists but `mail` is missing | Attribute not requested, no value set, or ACL restriction | Check attribute selection and mapper |
| Search query is very slow | Broad SUBTREE, unoptimized filter, server limits, referrals | Narrow base/scope, use appropriate indexes, and use paging when supported |
| Same person appears multiple times | Multiple entries share the queried attribute or directory data is not unique | Inspect DNs and business rules; do not assume UID is globally unique across the tree |
| LDAP filter error | Manual string concatenation from user input | Use `LdapQueryBuilder`, `EqualsFilter`, or parameter escaping mechanisms |

### Safety Principles

1. Use **LDAPS or StartTLS** and verify the server certificate when exchanging LDAP data over the network.
2. Grant the bind account only the **search, read, and compare** permissions actually needed; permissions across operations are not necessarily identical.
3. Restrict base DN, scope, returned attributes, and result limits to reduce load and limit data exposure.
4. Never concatenate input directly into LDAP filters or DNs; filters must be properly syntax-escaped, and DNs must be built/parsed according to DN rules (`LdapName`, `LdapNameBuilder`).
5. Do not log bind passwords, sensitive entry data, or filters containing personal information unnecessarily.
6. If the application needs to read immediately after a write, note that directory replication may cause reads from another replica to not reflect updates instantaneously.

## 9. Self-Check Exercises

1. You need to retrieve all employees under multiple child OUs of `ou=people`. Which Search scope should you choose? What would you change if you only wanted direct children?
2. You already know `uid=alice,ou=people,dc=example,dc=org` and only need `cn` and `mail`. When is `lookup(...)` more appropriate than `search(...)`?
3. `CompareRequest` returns `compareFalse`: what can you conclude, and what can you **not** conclude about the DN?
4. Why is an LDAP Compare on an attribute not the same as Java's `String.equals()`?
5. In Java when only `LdapTemplate` is available, why is an `OBJECT`-scoped Search with filter `(uid=alice)` not called an LDAP `CompareRequest`?
6. A mapper calls `attrs.get("mail").get()` and throws an error for one user. Identify two plausible causes and how to fix them.
7. Why might `searchByUid("alice")` return multiple entries across different OUs, even though the software expects only one account?
8. You want to verify a password-based login. Why should you consider bind authentication instead of calling Compare on `userPassword`?

## 10. Conclusion

Use **Search** when you need to find one or more entries by base DN, scope, and filter; use **Compare** when you need the server to match an assertion on an entry with a known DN without retrieving attribute values; and use **`lookup`** when you need to read attributes of a specific DN. In Spring Data LDAP, repositories help map and query entities, while `LdapTemplate` provides direct control over searching and reading data. Choosing the right operation, right attributes, and right permissions keeps code clear, avoids unnecessary queries, and prevents mishandling empty-result cases.

### References

- [RFC 4511 — LDAPv3, Search Operation (4.5), Compare Operation (4.10)](https://www.rfc-editor.org/rfc/rfc4511).
- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [Spring LDAP — `LdapQueryBuilder` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html).
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring Security LDAP — `SpringSecurityLdapTemplate` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/SpringSecurityLdapTemplate.html).
