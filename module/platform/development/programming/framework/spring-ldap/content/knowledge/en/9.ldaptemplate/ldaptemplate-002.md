# Looking Up Entries by DN with LdapTemplate

In LDAP, an **entry** is identified by a **Distinguished Name (DN)**, such as `uid=lan,ou=people,dc=example,dc=org`. When the application already knows the DN of the entry to read, `LdapTemplate.lookup(...)` is the direct way to retrieve **that entry's** data. You do not need to construct an LDAP search filter to find a record whose exact name is already known.

This lesson belongs to the **LdapTemplate** chapter of the Spring LDAP module. It focuses on reading entries by DN, building names safely, mapping attributes, and handling not-found or insufficient-permission cases. This knowledge complements configuring `ContextSource`, authentication/TLS, and entry operations via `LdapTemplate`, `LdapClient`, or ODM in other lessons.

After this lesson, you will be able to:

- Distinguish **DN**, **RDN**, **`ContextSource` base DN**, and the relative DN passed to `lookup`.
- Use `lookup(String, ...)` or `lookup(Name, ...)` with `ContextMapper` and `AttributesMapper`.
- Read single-valued, multivalued, and optional attributes without losing data.
- Build dynamic DNs with `LdapNameBuilder` to avoid escaping bugs and unintended name structure changes.
- Distinguish DN lookup from attribute-based search, classify errors, and test with sample LDAP data.

## 1. How Does Lookup Differ from Search?

Consider an LDAP tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=an
└── ou=groups
    └── cn=developers
```

Lan's full DN is:

```text
uid=lan,ou=people,dc=example,dc=org
```

If this DN is already known, we can look up Lan's entry directly. If we **only know the value `uid=lan`** without knowing which OU the user belongs to, we usually have to **search** within an appropriate scope using the filter `(uid=lan)` and then determine the matching entry's DN.

| Access Method | Required Information | Example | Expected Result |
| --- | --- | --- | --- |
| **Lookup** | DN of the entry to read | `lookup("uid=lan,ou=people", mapper)` | Data of the single entry with that DN, or an error if it cannot be looked up |
| **Search** | Search base, scope, and filter | Search `(uid=lan)` under `ou=people` | List of entries matching the condition |
| **Base-object search** | Base DN and filter applied to the base itself | `-s base -b "uid=lan,ou=people,..."` | 0 or 1 entry, depending on whether the filter matches |

**Lookup has no search scope or filter:** it looks up by exact name. **Base-object search** also inspects only one entry, yet still uses a filter. When you just need to read an entry by DN with Spring LDAP, `lookup` is usually the clearest choice.

Do not assume lookup is always faster than search on every directory server: performance also depends on network, provider, server, ACLs, returned data, and caching. The direct benefit of lookup is **expressing a DN-based operation accurately**.

## 2. DN, RDN, and Base Context

A DN consists of **Relative Distinguished Names (RDNs)** ordered from the specific entry up to parent entries. For `uid=lan,ou=people,dc=example,dc=org`:

| Name Part | Role |
| --- | --- |
| `uid=lan` | RDN of Lan's entry |
| `ou=people` | RDN of the OU containing Lan |
| `dc=example,dc=org` | Organization suffix in the example |
| `uid=lan,ou=people,dc=example,dc=org` | Full DN of Lan's entry |

Spring LDAP usually configures a **base context** in `ContextSource`, for example:

```text
ContextSource base = dc=example,dc=org
```

In that case, DNs passed to `LdapTemplate` for entry operations are interpreted **relative to the base context**:

```text
Relative DN passed to lookup: uid=lan,ou=people
Configured base context:      dc=example,dc=org
Entry DN on LDAP server:      uid=lan,ou=people,dc=example,dc=org
```

This is a naming model to explain tree placement; with dynamic data, **do not concatenate DN strings manually**.

| `ContextSource` Base | DN Passed to `lookup` to Read the Same Lan Entry |
| --- | --- |
| `dc=example,dc=org` | `uid=lan,ou=people` |
| `ou=people,dc=example,dc=org` | `uid=lan` |
| Empty base | `uid=lan,ou=people,dc=example,dc=org` |

If the base is already `dc=example,dc=org` and you also pass that suffix to `lookup`, the application may look up a name with a **duplicated suffix** and receive a not-found error.

> **RDN vs. relative DN:** `uid=lan` is a single RDN. Depending on the base context, an entry's relative DN may be `uid=lan` or `uid=lan,ou=people`, consisting of multiple RDNs.

## 3. Configuring ContextSource and LdapTemplate

In a Spring Boot application with Spring LDAP and appropriate auto-configuration, an example configuration is:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The `example.org` values and environment variable names are for illustration only. In a real application, provide the proper URL, bind DN, and secret, and configure a CA/truststore to **verify TLS certificates**. Never put real passwords in source code, committed files, or logs.

- `spring.ldap.urls` specifies the connection endpoint, such as LDAPS.
- `spring.ldap.base` sets the base context, determining how relative DNs passed to the template are interpreted.
- `spring.ldap.username` is the DN used to **bind/authenticate the service account**, typically configured as a full DN. It is **not** the DN of the entry that `lookup` operations want to read.
- `spring.ldap.password` is supplied via an environment variable or secret management system.

An `LdapTemplate` bean is used through constructor injection, with no need to create `InitialDirContext` manually in a service. `LdapTemplate` uses `ContextSource` to acquire a JNDI context, execute the operation, and release resources according to Spring LDAP's lifecycle.

The examples below assume `ContextSource.base = "dc=example,dc=org"` throughout all code snippets.

## 4. Simple Lookup and Reading Attributes with ContextMapper

Given a sample entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan N.
mail: lan@example.org
mail: lan.work@example.org
```

`ContextMapper<T>` transforms the JNDI context provided by `LdapTemplate` into a Java object. When mapping a directory entry, a common approach is casting `context` to `DirContextOperations` to read attributes:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

record PersonView(
    String uid,
    String commonName,
    String displayName,
    List<String> emails
) {}

public final class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonView lookupLan() {
        return ldapTemplate.lookup(
            "uid=lan,ou=people",
            (ContextMapper<PersonView>) context -> {
                DirContextOperations entry = (DirContextOperations) context;

                String[] values = entry.getStringAttributes("mail");
                List<String> emails = values == null
                    ? List.of()
                    : Arrays.asList(values);

                return new PersonView(
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("displayName"),
                    emails
                );
            }
        );
    }
}
```

How to read the code:

1. `"uid=lan,ou=people"` is the **relative DN** of the entry to look up.
2. `lookup` reads only the entry at this DN; it does not run a `(uid=lan)` filter across the entire subtree.
3. `ContextMapper<PersonView>` receives the context and maps the data into the record.
4. `getStringAttribute("cn")` is suitable when the application only needs one string value. If the attribute actually has **multiple values**, a single-string getter is not complete and does not define a "preferred value".
5. `getStringAttributes("mail")` retrieves all email values. If `mail` is absent, the example returns an empty list; do not assume optional attributes are always present.

The order of values in an LDAP multivalued attribute is **not guaranteed**. If the application needs a "primary email", use an appropriate business rule or dedicated attribute instead of blindly picking the first element. For binary data such as `jpegPhoto`, do not cast to `String`; use an API/mapper that handles `byte[]`.

This example uses Java 17+ for `record` and `List.of()`; older Java applications can use a DTO class and `Collections.emptyList()`.

## 5. Using AttributesMapper When Only Attributes Are Needed

`AttributesMapper<T>` is a concise option if your code only cares about `javax.naming.directory.Attributes` and does not need access to context details:

```java
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class CommonNameReader {
    private final LdapTemplate ldapTemplate;

    public CommonNameReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCommonName() {
        return ldapTemplate.lookup(
            "uid=lan,ou=people",
            (AttributesMapper<String>) attributes -> {
                Attribute cn = attributes.get("cn");
                return cn == null ? null : (String) cn.get();
            }
        );
    }
}
```

Comparison of the two mapper types:

| Mapper | Callback Input | Best Suited When |
| --- | --- | --- |
| `ContextMapper<T>` | Entry context, typically cast to `DirContextOperations` | You need convenience attribute-reading methods or access to context info |
| `AttributesMapper<T>` | JNDI `Attributes` | You only need to read a few attributes and map them directly |

Both approaches look up **one entry by DN**. Do not confuse `lookup(..., mapper)` with `search(..., mapper)`: lookup takes a DN, whereas search requires a scope and filter.

### Missing Attributes and Schema Constraints

In real entries, some attributes may be missing or hidden by ACLs; check for null before reading values. Object classes and the schema determine which attributes an entry may hold, how many values they can have, and what syntax applies.

For instance, `displayName` is a distinct attribute, not an alias of `cn`. An application might choose `displayName` and fall back to `cn`, but that is an **application presentation rule**, not an automatic step inside `LdapTemplate.lookup`.

## 6. Building Dynamic DNs with LdapNameBuilder Instead of String Concatenation

In real code, DNs are often constructed from a `uid` received by the application. Avoid writing:

```java
String dn = "uid=" + uid + ",ou=people"; // Prone to escaping and DN structure bugs.
```

An RDN value can contain special characters such as commas, plus signs, backslashes, or spaces in positions requiring escaping. Raw string concatenation can produce an invalid DN or cause part of the input to be misinterpreted as a new RDN.

Spring LDAP provides `LdapNameBuilder` to construct a structured `Name`:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

public static Name relativePersonDn(String uid) {
    return LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();
}
```

With `uid = "lan"`, the resulting name is `uid=lan,ou=people`. With `uid = "lan,qa"`, the builder handles the comma **inside the value** so it is not interpreted as a separator between two RDNs.

Combining `Name` with `lookup`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public String readUid(String uid) {
    Name dn = relativePersonDn(uid);
    return ldapTemplate.lookup(
        dn,
        (ContextMapper<String>) context ->
            ((DirContextOperations) context).getStringAttribute("uid")
    );
}
```

This is an illustrative method inside a class that already has an `ldapTemplate` field and a `relativePersonDn` method. The builder adds from the parent branch RDN `ou=people` down to the child RDN `uid=...`.

**DN escaping and filter escaping follow two different sets of rules.** When building a DN, use `LdapNameBuilder` / `LdapName`. When searching with a filter containing input values, use `LdapQueryBuilder` or filter builders such as `EqualsFilter`. Never take a filter-escaped string and treat it as a valid DN.

## 7. Once You Have a DN, Does Lookup Need a Filter and Search Scope?

No. Distinguish these two scenarios:

**Scenario A – the exact DN is already known:** the system saved the DN `uid=lan,ou=people,dc=example,dc=org` from an earlier step or determined the exact DN from naming conventions. Use:

```java
ldapTemplate.lookup("uid=lan,ou=people",
    (ContextMapper<String>) context ->
        ((DirContextOperations) context).getStringAttribute("cn"));
```

**Scenario B – only `uid` is known:** the system needs to locate the user across one or more OUs without knowing the full DN yet. Use `search` with a filter:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<String> matches = ldapTemplate.search(
    query().base("ou=people").where("uid").is(uid),
    (AttributesMapper<String>) attributes ->
        (String) attributes.get("cn").get()
);
```

The query builder in B escapes the `uid` value. Search results can contain **0, 1, or multiple entries**; because `uid` is not necessarily unique across all branches, do not blindly pick the first result when business logic requires a single person.

If an account is moved from `ou=people` to `ou=staff`, **its DN has changed**. A lookup using the old DN will fail to find it even though the entry still exists elsewhere. For applications that store DNs as long-term references, design a way to update them when entries are renamed/moved or re-resolve the DN using an appropriate business key.

### Comparison with the ldapsearch Command

A command to inspect an entry with a known DN (hostname, DN, and account are examples only):

```bash
ldapsearch -x -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=service,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn uid cn displayName mail
```

`-s base` searches only the entry specified by `-b`. The filter `(objectClass=*)` is a presence check; for a standard entry having `objectClass`, the result corresponds to the entry read by lookup. **Note:** this is a base-object search with a filter, not a `lookup` method call; they differ in operation and API usage.

A notable configuration difference: `ldapsearch -b` here takes the **full DN**, whereas `LdapTemplate.lookup` uses a **relative DN** when `ContextSource` already defines a base. Compare DNs and bind permissions when cross-checking results between the CLI tool and Spring LDAP.

## 8. Handling Not Found, Permission Errors, and Connection Errors

DN lookups must be designed to handle distinct states:

| Scenario | Meaning | How the Application Should Handle It |
| --- | --- | --- |
| DN exists and read succeeds | Entry read properly | Map to DTO, return data |
| DN does not exist | Entry cannot be found at the provided name | Separate into "not found", inspect DN/base if needed |
| Wrong DN or duplicated base suffix | Looking up an incorrect name | Fix relative DN calculation, not a filter |
| Bind account lacks permissions | Server denies operation or hides entry/attribute | Check ACLs and permission policies |
| Connection, TLS, or bind fails | Lookup could not execute as expected | Report infrastructure error, retry with control if appropriate |
| Application-required attribute is missing | Mapping violates data contract | Apply null validation or report schema/data error |

In Spring LDAP, JNDI errors are translated into Spring's LDAP data access exception hierarchy. A lookup on a non-existent name typically leads to a corresponding `NameNotFoundException`; adapter code can catch **specifically the not-found case** and translate it into `Optional.empty()` per business contract. Check the exact exception name/class for the Spring LDAP version used in your project.

**Do not turn every error into "not found".** If you write:

```java
// Business-wise incorrect handling:
try {
    return readUserByDn();
} catch (Exception ex) {
    return null;
}
```

then LDAP connection drops, TLS failures, and permission errors are masked as missing data. Instead, the adapter should only translate errors with clear business meaning; other infrastructure failures must be reported, monitored, and handled appropriately.

A subtle point: on some servers, ACLs can make an unreadable entry appear identical to a non-existent one. Therefore, **concluding "the entry truly does not exist" solely from a failed lookup using a restricted account is uncertain**. When diagnosing, query with an authorized diagnostic account, without granting broad permissions to the production application.

## 9. Testing DN Lookup

An integration test against a test LDAP server (embedded LDAP or an isolated server with a matching schema) should seed sample data:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
mail: lan.work@example.org
```

Cases to verify:

1. **Valid DN:** `lookup("uid=lan,ou=people", mapper)` reads `uid=lan` when `ContextSource.base = "dc=example,dc=org"`.
2. **Invalid DN:** `lookup("uid=unknown,ou=people", mapper)` does not return another user; the adapter recognizes the not-found condition.
3. **Incorrect base context:** do not duplicate the `dc=example,dc=org` suffix when the application already configures a base.
4. **Escaping:** a `uid` containing commas, plus signs, or special characters builds into a proper DN without altering expected RDNs.
5. **Multivalued:** both `mail` values are read and mapped without assuming order.
6. **Optional attributes:** absent `displayName`/`mail` does not cause unexpected null failures.
7. **Authorization:** a bind account lacking permissions is reported or produces results per server ACLs, rather than being treated as a false success.
8. **Connection/TLS:** server-unavailable or invalid-certificate errors are reported as infrastructure failures.

When testing LDAP data, ensure parent entries exist and the schema permits the object classes and attributes. Unit testing mappers with mocks can verify Java rules, but **only integration tests** confirm interaction with a real directory server, base DN, TLS, and ACLs.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| `lookup` needs a `(uid=lan)` filter | Lookup queries by **known DN**, without a search filter |
| Having `uid` tells you the user's full DN | You also need the OU branch, base, and current naming conventions |
| `uid=lan` is always the right relative DN | Only true if the base context already points to the exact OU holding the user |
| Passing the full DN to `LdapTemplate` even when a base is set | May duplicate the suffix and look up the wrong name |
| `lookup("uid=lan,ou=people")` also finds users in a child `contractors` OU | Lookup checks only that DN; it does not traverse other branches |
| Concatenating `"uid=" + uid + ",ou=people"` is safe enough | Dynamic values need escaping; use `LdapNameBuilder` |
| `getStringAttribute("mail")` always gets the primary email | LDAP does not guarantee the order of multivalued attributes |
| Every failed lookup means the user does not exist | Distinguish wrong DN, ACLs, TLS, bind, and connection errors |
| Calling `lookup` means TLS does not need to be configured | LDAP lookups can still carry sensitive data and credentials |
| A singleton `LdapTemplate` must share one `DirContext` | The template manages contexts per operation/wrapper, not as a single global session |

## 11. Self-Check Exercise

Suppose the LDAP server contains:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    └── ou=contractors
        └── uid=an
```

The application configures `ContextSource.base = "dc=example,dc=org"` and has read permissions on the entries.

**Questions:**

1. Which DN must be passed to `lookup` to read Lan's entry?
2. Will `lookup("uid=an,ou=people", ...)` find An? Why or why not?
3. If the base context is changed to `ou=people,dc=example,dc=org`, how does Lan's relative DN change?
4. Why is `LdapNameBuilder` safer than string concatenation when `uid` has the value `lan,qa`?
5. When `mail` has two values, which method is better suited to read all of them?
6. A feature only receives `uid=lan` and does not know the OU; should it use lookup or search first?
7. Should an LDAP connection loss error be converted into `Optional.empty()`?

**Explanatory Answers:**

1. `uid=lan,ou=people`. The `dc=example,dc=org` portion is already in the base context.
2. No, because An's DN is `uid=an,ou=contractors,ou=people,dc=example,dc=org`. Lookup does not automatically search through child OUs.
3. It becomes `uid=lan`, because the new base already includes `ou=people`.
4. The builder treats the comma as part of the attribute value and escapes it per DN rules, instead of turning it into another RDN.
5. `getStringAttributes("mail")` to read all values; do not rely on the first value as the primary email.
6. Use search with the `(uid=lan)` filter in an appropriate scope to locate the entry/DN; lookup is only for when the exact entry name is known.
7. No. A connection error does not prove the entry does not exist; report the infrastructure failure and apply an appropriate handling policy.

## 12. Summary and References

`LdapTemplate.lookup(...)` is used when the application **knows the entry's DN** and needs to read that entry. When `ContextSource` already has a base DN, pass the appropriate **relative DN**. Use `ContextMapper` or `AttributesMapper` to map values, build dynamic DNs with `LdapNameBuilder`, and preserve multivalued data.

Lookup differs from search: lookup uses no filter or scope, whereas search finds entries by base/scope/filter when the exact DN is unknown. In production systems, distinguish not-found, wrong DN, ACLs, and connection/TLS errors; keep bind accounts least-privileged and test against a representative directory.

References:

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): using `ContextSource`, `LdapTemplate`, lookup, mapping, and query APIs.
- [Spring LDAP LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookup` overloads and directory operations.
- [Spring LDAP LdapNameBuilder API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): building structured DNs/RDNs.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): entry identification, searching, and LDAP errors.
