# Distinguishing DNs, File Paths, URLs, and Search Filters

In **Spring Data LDAP**, a Java application accesses an LDAP directory service through a Spring Data LDAP repository or `LdapTemplate`, mapping entries with a DN (*Distinguished Name*), `objectClass`, and schema to Java objects. A common mistake when learning LDAP is treating DNs, file paths, URLs, and search filters as interchangeable ways of writing a "path to a user". In reality, they describe **four distinct concepts**, each with its own semantics, escaping rules, and APIs.

For example, all referring to Lan's account:

```text
DN:         uid=lan,ou=people,dc=example,dc=org
File path:  /srv/ldap/backups/people.ldif
LDAP URL:   ldaps://ldap.example.org:636/uid=lan,ou=people,dc=example,dc=org
Filter:     (uid=lan)
```

A **DN** identifies an entry's location in the LDAP tree; a **file path** points to a resource on the operating system; an **LDAP URL** identifies a directory endpoint and can carry a DN or query details; an **LDAP filter** specifies matching conditions on entry attributes. This lesson explains how to choose the right representation and how to use each one in Spring Data LDAP.

## 1. Four Strings, Four Purposes

| Concept | Question Answered | Example | Commonly Used API |
|---|---|---|---|
| **DN** | **Which** entry in the directory tree? | `uid=lan,ou=people,dc=example,dc=org` | `LdapTemplate.lookup`, `@Id Name` in ODM |
| **File path** | **Which** file or directory on disk? | `/srv/ldap/backups/people.ldif` | `java.nio.file.Path`, `Files` |
| **LDAP URL** | **Which server** to connect to, and which DN/query to access? | `ldaps://ldap.example.org:636/...` | Connection configuration, referrals, LDAP client |
| **LDAP filter** | Which entries **match conditions** on attributes? | `(&(objectClass=inetOrgPerson)(uid=lan))` | `LdapTemplate.search`, repository finders |

A DN can appear **inside an LDAP URL**; a filter can also be a **component of an LDAP URL**. However, you cannot pass a DN string as a filter parameter or use a file path as a DN.

## 2. A DN Is the Hierarchical Name of an LDAP Entry

### 2.1. DN, RDN, and the Directory Information Tree

LDAP organizes entries into a tree (*Directory Information Tree* — DIT):

```text
dc=org
└── dc=example
    ├── ou=people
    │   ├── uid=lan
    │   └── uid=binh
    └── ou=groups
        └── cn=developers
```

Lan's full DN is:

```text
uid=lan,ou=people,dc=example,dc=org
```

A DN consists of **RDN** (*Relative Distinguished Name*) components, from the most specific on the left to ancestors on the right. Here `uid=lan` is Lan's RDN within the `ou=people` container. An RDN can be multi-valued, such as `cn=Lan+uid=lan`; do not split every DN by `=` or assume there is only one name/value pair per RDN.

An illustrative LDAP entry:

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

In LDIF, `dn:` specifies the entry name, while `uid`, `cn`, `sn`, and `mail` are attributes. `objectClass` and the schema govern which attributes are allowed or required; for example, the `person` class requires `cn` and `sn`. A DN does not automatically appear as an attribute named `dn` when a client reads `Attributes`.

A DN specifies **where an entry lives**, not which server the client is connecting to or how to search for other entries by condition.

### 2.2. Full DN and Base-Relative DN

When `LdapContextSource` is configured with:

```text
ContextSource.base = dc=example,dc=org
```

the same entry has multiple representations depending on the reference point:

| Reference Point | DN |
|---|---|
| Full in the LDAP namespace | `uid=lan,ou=people,dc=example,dc=org` |
| Relative to `dc=example,dc=org` | `uid=lan,ou=people` |
| Relative to `ou=people,dc=example,dc=org` | `uid=lan` |

Many `LdapTemplate` APIs accept a **DN relative to the context base**. For instance, with base `dc=example,dc=org`, `lookup("uid=lan,ou=people")` finds the target entry. Passing the full DN as a relative name can cause the application to append the suffix twice:

```text
uid=lan,ou=people,dc=example,dc=org,dc=example,dc=org
```

You must define the contract at each API boundary: does the parameter expect a **full DN** or a **DN relative to a specific base**? An empty DN `""` in the LDAP protocol can refer to the root DSE, whereas `lookup("")` in a context with a configured base may point to the entry at that base itself; these are two different contexts.

### 2.3. Escaping in DNs

According to RFC 4514, commas separate RDNs, and plus signs can join attribute/value pairs within a multi-valued RDN. Special characters inside a **value** must be escaped:

```text
Value of uid: lan,team
Correct DN:   uid=lan\,team,ou=people,dc=example,dc=org
Incorrect DN: uid=lan,team,ou=people,dc=example,dc=org
```

Do not build DNs from user input using `"uid=" + uid + ",ou=people"`. Use an API that understands name structure:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan,team";
Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

LdapName parsed = new LdapName(relativeDn.toString());
System.out.println(parsed); // uid=lan\,team,ou=people
```

`LdapNameBuilder.add("uid", uid)` treats `uid` as **the value of a single RDN**, not a syntax fragment where input could inject additional RDNs. `LdapName` and `Rdn` are also useful for parsing, normalizing, and validating DNs.

## 3. A File Path Is an Operating System Resource Name

Examples:

```text
Linux:   /srv/ldap/export/users.ldif
Windows: C:\data\ldap\users.ldif
```

These are **file paths**, not user names in an LDAP directory. A single `users.ldif` file can hold hundreds of entries, each with its own DN. The `/srv/ldap/export` directory is simply where the file is stored, not an LDAP naming context.

| Property | LDAP DN | File Path |
|---|---|---|
| Hierarchical structure | RDNs, typically separated by commas | Directory/file segments, separated by `/` or `\` |
| Components | `uid=lan`, `ou=people` | `export`, `users.ldif` |
| Java parser | `LdapName`, `LdapNameBuilder` | `Path`, `Files` |
| Resource | Entry in a directory | File or directory on disk |
| Access rules | LDAP bind, ACLs, schema, base DN | Filesystem permissions, OS |

The Java snippet below simply reads an LDIF file:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path ldifFile = Path.of("data", "ldap", "users.ldif");
String ldifText = Files.readString(ldifFile, StandardCharsets.UTF_8);
```

`Path.of("uid=lan,ou=people,dc=example,dc=org")` creates **a path** according to OS rules. It does not turn that string into an LDAP DN. Conversely, `LdapTemplate.lookup` does not open an `.ldif` file on disk.

You cannot derive a filesystem path `/org/example/people/lan` from the DN `uid=lan,ou=people,dc=example,dc=org` to access LDAP. ASCII trees are only a way to illustrate parent/child relationships, not a file addressing protocol.

## 4. An LDAP URL Identifies an Endpoint and Can Carry a Query

A URL has a scheme, host, port, and scheme-specific components. LDAP URLs are defined in RFC 4516 and differ from HTTP URLs:

```text
ldaps://ldap.example.org:636/uid=lan,ou=people,dc=example,dc=org
ldap://ldap.example.org:389/ou=people,dc=example,dc=org?uid,cn?sub?%28uid%3Dlan%29
```

General format:

```text
ldap://host:port/baseDN?attributes?scope?filter?extensions
```

| Component | Example | Meaning |
|---|---|---|
| Scheme | `ldap` or `ldaps` | Connection type; `ldaps` uses TLS immediately upon connecting |
| Host/port | `ldap.example.org:389` | LDAP service endpoint |
| DN in path part | `ou=people,dc=example,dc=org` | Referenced entry or base DN |
| Attributes | `uid,cn` | Requested attributes to return |
| Scope | `sub` | Search scope `base`, `one`, `sub` |
| Filter | `%28uid%3Dlan%29` | Percent-encoded form of `(uid=lan)` |
| Extensions | Optional | LDAP URL extensions per RFC 4516 |

The part after `/` in the URL is a **DN in LDAP syntax**, not a physical directory on the server. A URL can point to a server and DN without a filter, or it can describe an entire LDAP query.

### 4.1. Three Escaping Layers: DN, Filter, and URL

When embedding data into a URL, clearly distinguish each layer:

| Representing... | Escaping Mechanism | Example |
|---|---|---|
| RDN value in a **DN** | RFC 4514 | `uid=lan\,team,ou=people` |
| Attribute value in an **LDAP filter** | RFC 4515 | `(uid=lan\2ateam)` for value `lan*team` |
| Component in an **LDAP URL** | URI percent-encoding / RFC 4516 | `(uid=lan)` becomes `%28uid%3Dlan%29` |

Example when `uid` is the literal string `lan*team`:

```text
DN:      uid=lan*team,ou=people,dc=example,dc=org
Filter:  (uid=lan\2ateam)
URL:     ldap://ldap.example.org/ou=people,dc=example,dc=org??sub?%28uid%3Dlan%5C2ateam%29
```

In the DN, `*` in this example is an ordinary character. In a filter, an unescaped `*` acts as a substring **wildcard**; `\2a` represents a literal asterisk. When placing the filter into an LDAP URL, the `\` of `\2a` is further percent-encoded as `%5C`.

**Do not use DN escaping to protect LDAP filters**, and do not use filter escaping to construct URIs. If building LDAP URLs manually, use a parser/encoder that understands LDAP URLs; `java.net.URI` handles basic URIs but does not understand LDAP DN or filter semantics.

### 4.2. LDAP URLs in Referrals

When an LDAP server returns a `referral` or `SearchResultReference`, it may suggest:

```text
ldap://ldap-b.example.org/ou=partners,dc=example,dc=org
```

This is a **target server address and namespace to continue to**, not a returned LDAP entry. JNDI provides `ignore`, `follow`, and `throw` policies to control referral handling. Opening a connection from a URL requires validating host, port, TLS, permissions, and hop limits; server-suggested URLs are not implicitly trustworthy.

## 5. An LDAP Filter Is a Search Condition on Attributes

LDAP filters follow RFC 4515 syntax, for example:

```text
(uid=lan)
(objectClass=inetOrgPerson)
(&(objectClass=inetOrgPerson)(uid=lan))
(|(sn=Nguyen)(sn=Tran))
(!(mail=*))
(cn=Lan*)
```

| Filter | Meaning |
|---|---|
| `(uid=lan)` | `uid` equals `lan` |
| `(&(objectClass=inetOrgPerson)(uid=lan))` | AND: matches both conditions |
| `(|(sn=Nguyen)(sn=Tran))` | OR: matches either surname |
| `(!(mail=*))` | NOT: does not have the `mail` attribute |
| `(cn=Lan*)` | `cn` starts with `Lan` |
| `(mail=*)` | Has the `mail` attribute |

A filter **does not by itself specify** which server or namespace to search. It must be combined with:

```text
Server:       ldap.example.org
Context base: dc=example,dc=org
Search base:  ou=people
Scope:        ONELEVEL
Filter:       (uid=lan)
```

Diagram:

```text
       ContextSource (server + base DN)
                      |
                      v
          Search base + search scope
                      |
                      v
             LDAP filter
                      |
                      v
    SearchResultEntry (DN + Attributes)
                      |
                      v
           Java DTO or ODM entity
```

`(uid=lan)` can return **multiple entries**, for example:

```text
uid=lan,ou=employees,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

Only the full DN identifies a single location within the namespace under consideration. Even a valid filter can return an empty list if the search base/scope does not cover the entry or the bind account lacks read permissions.

### 5.1. Safe Filter Escaping

According to RFC 4515, the following characters must be encoded when used as **literal values**:

| Character | Escaped Form in Filter |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

Do not concatenate filters directly with user input:

```java
// Incorrect: input can alter the structure/logic of the LDAP filter.
String rawFilter = "(uid=" + userInput + ")";
```

Use the safe filter builder API:

```java
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userInput);
```

`where(...).is(userInput)` treats user data as a comparison value instead of allowing input to inject filter syntax. If business requirements genuinely call for prefix search, design and implement substring search explicitly rather than accidentally introducing wildcards.

## 6. Using the Right Type in Spring Data LDAP

Suppose `application.yml` is configured as:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Here `urls` is the LDAP endpoint; `base` is the anchor DN; `username` is the bind identity (e.g., by full DN); the password comes from an environment variable or secrets manager, never hardcoded in source.

### 6.1. When You Know the DN: Use `lookup`

**`PersonDirectory.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String loadFullNameByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        // DN relative to ContextSource.base.
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            if (cn == null || cn.size() == 0) {
                throw new InvalidAttributeValueException("Missing cn");
            }
            return (String) cn.get();
        };

        return ldapTemplate.lookup(relativeDn, mapper);
    }
}
```

`lookup` retrieves **one specific DN**. `relativeDn` contains `uid=lan,ou=people`, omitting the `dc=example,dc=org` suffix because the context base already includes it.

### 6.2. When You Only Know Criteria: Use `search`

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .countLimit(100)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userInput);

AttributesMapper<String> mapper = attrs -> (String) attrs.get("cn").get();
List<String> names = ldapTemplate.search(ldapQuery, mapper);
```

- `base("ou=people")` is a **DN relative** to the connection base.
- `SearchScope.SUBTREE` includes both the base entry and all descendant levels.
- `where(...)` and `and(...)` build the **filter**.
- `attributes(...)` determines which attributes are requested in the response, not the filter criteria.
- The `List<String>` result can be empty or contain multiple elements; it does not represent a single-DN lookup.

With a Spring Data LDAP repository, the ODM entity's `@Id` represents the DN as a `Name`. `findById(Name dn)` identifies an entry by DN; `findByUid(String uid)` is an **attribute-based finder** that can match multiple entries within the repository's scope. Do not confuse the two methods.

### 6.3. When Reading an LDIF File

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path ldif = Path.of("data", "ldap", "users.ldif");
String content = Files.readString(ldif, StandardCharsets.UTF_8);
```

This only reads a text file. It does not send an LDAP query, bind to an LDAP server, or write entries. Importing LDIF data into a directory requires a dedicated tool or import logic that respects DNs, schema, and LDAP permissions.

## 7. Choosing the Right String and Common Mistakes

| Need | Type to Use | Example |
|---|---|---|
| Read a specific entry | DN | `uid=lan,ou=people` (with context base `dc=example,dc=org`) |
| Find users by surname | Filter + search base/scope | `(sn=Nguyen)` |
| Select LDAP server to connect to | URL | `ldaps://ldap.example.org:636` |
| Point to an LDIF backup file | File path | `/srv/ldap/backups/users.ldif` |
| LDAP referral to another region | LDAP URL | `ldap://ldap-b.example.org/ou=partners,dc=example,dc=org` |
| Search for a `uid` value containing a literal asterisk | Escaped filter | `(uid=lan\2ateam)` |
| Distinguish two identical `uid`s in different branches | Full DN or directory-stable key | `uid=lan,ou=employees,...` vs. `uid=lan,ou=contractors,...` |

**Mistake 1 — Using a DN as a filter:**

```text
Incorrect: filter = uid=lan,ou=people,dc=example,dc=org
Correct:   filter = (uid=lan)
           base   = ou=people,dc=example,dc=org
```

Filters require parenthesized syntax and operate on attributes. If you already know the exact DN, using `lookup` expresses intent more clearly.

**Mistake 2 — Using a file path or LDAP URL in `lookup`:**

```text
Incorrect: lookup("/org/example/people/lan")
Incorrect: lookup("ldap://ldap.example.org/uid=lan,ou=people,...")
Correct:   lookup("uid=lan,ou=people") // connection base: dc=example,dc=org
```

The connection address is configured in `ContextSource`. The `lookup` argument is an entry name relative to the context base, not a file path or LDAP URL.

**Mistake 3 — Using DN escaping for filters:**

```text
Value of uid: lan*team
DN:           uid=lan*team,ou=people
Filter:       (uid=lan\2ateam)
```

Filter escaping differs from DN escaping. Concatenating filters from input can cause LDAP filter injection or incorrect results even if the DN itself is valid.

**Mistake 4 — Confusing base DN with a filesystem path:** `spring.ldap.base = dc=example,dc=org` is a logical naming anchor in the directory, not where the server stores data on disk.

**Mistake 5 — Using an HTTP client with `ldap://`:** `ldap://` and `ldaps://` are LDAP schemes, not HTTP/HTTPS. Use JNDI, Spring LDAP, or an appropriate LDAP client. For referrals, verify the target server and security settings before connecting.

## 8. Testing Syntax, Escaping, and Queries

DN construction rules can be tested independently of a server. JUnit 5 example:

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
    void commaInUidRemainsOneRdnValue() throws Exception {
        Name name = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan,team")
                .build();

        LdapName parsed = new LdapName(name.toString());
        assertEquals(2, parsed.size());
        assertEquals("uid", parsed.getRdn(parsed.size() - 1).getType());
        assertEquals("lan,team",
                parsed.getRdn(parsed.size() - 1).getValue());
    }
}
```

This test verifies that a value containing a comma remains **one RDN**, without adding an extra level in the tree. It does not prove that the server contains a matching entry. For filters, verify that values containing `*`, `(`, `)`, and `\` are properly escaped by the builder API; when testing against a sample directory, ensure user input cannot broaden search conditions.

For integration testing:

1. Initialize an LDAP test directory with `dc=example,dc=org`, `ou=people`, and entry `uid=lan,ou=people,dc=example,dc=org`.
2. Set `ContextSource.base = dc=example,dc=org` and call `lookup("uid=lan,ou=people")`; verify `cn`.
3. `search(base("ou=people"), scope ONELEVEL, filter "(uid=lan)")` must return the same entry.
4. With a `uid` containing a comma or asterisk (if allowed by the schema), test `LdapNameBuilder`/`LdapQueryBuilder` and verify no unintended RDN or wildcard is introduced.
5. Change the connection base to `ou=people,dc=example,dc=org` and test `lookup("uid=lan")`; the relative DN representation must adjust accordingly.
6. In topologies with referrals, verify the target LDAP URL, permissions, TLS certificates, and referral policy; do not treat a referral as an ordinary search result.

An empty result list from a filter does not necessarily mean the filter is wrong: it may also result from base/scope, access permissions, schema, or the entry not existing.

## 9. Self-Assessment Questions

1. Among `uid=lan,ou=people,dc=example,dc=org`, `/data/users.ldif`, `ldaps://ldap.example.org:636/...`, and `(uid=lan)`, which string identifies an LDAP entry?
2. Why can `(uid=lan)` return multiple entries while a full DN identifies a single location in the namespace?
3. With `ContextSource.base = dc=example,dc=org`, what must you pass to `LdapTemplate.lookup` to find Lan?
4. How does the comma in `uid=lan\,team` differ from `/` in a file path?
5. How does the meaning of `*` differ between a DN and a filter?
6. What information besides a DN can an LDAP URL carry? What must be verified when encountering a URL in a referral?
7. When do you use `Path`, `LdapNameBuilder`, and `LdapQueryBuilder`?

**Key Takeaway:** A **DN is an entry's name**, a **file path is a data path on disk**, an **LDAP URL is a service address that may include a DN/filter**, and an **LDAP filter is an attribute-based search condition**. In Spring Data LDAP, choose the right API, standardize the base DN, escape at the appropriate syntax layer, and secure LDAP connections with proper TLS and access policies.

### References

- IETF [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry, DN, RDN, DIT.
- IETF [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and escaping.
- IETF [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and value escaping.
- IETF [RFC 4516 — LDAP URLs](https://www.rfc-editor.org/rfc/rfc4516): DN, attributes, scope, and filter in URLs.
- Oracle Java SE: [`LdapName`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html), [`Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html).
- Spring LDAP: [`LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html), [`LdapQueryBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html), [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
