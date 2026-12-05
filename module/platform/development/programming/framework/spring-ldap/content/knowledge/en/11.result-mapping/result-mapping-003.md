# NameClassPairMapper and Search Results in Spring LDAP

A Spring LDAP application may need to **list the names of child entries in an OU** or **find entries matching a filter and convert the results into Java objects**. Both needs involve reading from the directory, yet the returned data and the mapper type used are different. Confusing `NameClassPairMapper` with `AttributesMapper` or `ContextMapper` often leads to missing attributes, misinterpreting DNs, or treating a Java class name as if it were an LDAP object class.

This lesson belongs to the **Result Mapping** chapter of SPRING_LDAP. The goal is to understand `javax.naming.NameClassPair`, how to use `NameClassPairMapper` with `LdapTemplate.list(...)`, and how it relates to `search(...)` results. We also practice distinguishing relative DNs, selecting the right mapper, handling optional/multivalued attributes, and controlling filters, search scopes, and access permissions. These principles remain valuable when moving to `LdapClient` or ODM.

## 1. One Directory, Three Access Needs

Suppose an LDAP server has a Directory Information Tree (*DIT*):

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=chi
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

An's entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

| Application Question | Typical Operation | Needed Information |
| --- | --- | --- |
| Which child entries sit directly under `ou=people`? | `list(...)` | Names of direct bindings |
| How many `inetOrgPerson` entries exist across the entire subtree? | `search(...)` | Entries matching the filter across depths |
| Find the person with `uid=an` and get `cn`, `mail`, and DN? | `search(...)` | Attributes and entry identity |

If you only want to display the names of direct children, there is no need to load email addresses. Conversely, an object describing only a binding name is not enough to build an employee DTO containing business attributes.

## 2. `NameClassPair` at the JNDI Layer

JNDI (*Java Naming and Directory Interface*) provides `javax.naming.NameClassPair` to represent **the name** along with **the Java class name of the object bound to that name** in a naming context.

| Member | Returned Value | Notes |
| --- | --- | --- |
| `getName()` | Name of the binding/entry | May be a relative name; not assumed to be a full DN |
| `getClassName()` | Java class name per the JNDI provider | **Not** the LDAP `objectClass` attribute |
| `isRelative()` | Whether it is represented relatively | Must be checked before interpreting the name |
| `getNameInNamespace()` | Name in the namespace if provided | Availability of the full name depends on provider/context |

Example of creating a pure-Java `NameClassPair`:

~~~java
import javax.naming.NameClassPair;

NameClassPair example = new NameClassPair(
        "uid=an",
        "javax.naming.directory.DirContext",
        true);

System.out.println(example.getName());       // uid=an
System.out.println(example.getClassName());  // Illustrative Java class name
System.out.println(example.isRelative());    // true
~~~

This is a **mock object**, not a guarantee that an LDAP server or JNDI provider always returns the exact Java class name shown in the example.

### Pitfall: Two Different Meanings of "Class"

| `NameClassPair.getClassName()` | LDAP Attribute `objectClass` |
| --- | --- |
| Metadata from the JNDI naming model | LDAP data of the entry |
| Describes the Java class of the bound object | Describes the schema object classes the entry belongs to |
| Depends on how the provider represents the object | For example, `top`, `person`, `inetOrgPerson` |
| Does not tell you whether it is a user or a group | Used by the server when checking MUST/MAY rules |
| Available directly on `NameClassPair` | Must be retrieved from the entry via search/lookup |

**Wrong:** using `pair.getClassName().equals("inetOrgPerson")` to identify employees. **Right:** searching with the LDAP filter `(objectClass=inetOrgPerson)` or reading the `objectClass` attribute from the entry, if permitted.

## 3. What Data Does `NameClassPairMapper` Map?

Spring LDAP defines the `org.springframework.ldap.core.NameClassPairMapper<T>` interface. By contract, the mapper receives a `NameClassPair` and produces an object of type `T`:

~~~java
// Signature illustrating the interface's responsibility:
import javax.naming.NameClassPair;
import javax.naming.NamingException;

public interface NameClassPairMapper<T> {
    T mapFromNameClassPair(NameClassPair pair)
            throws NamingException;
}
~~~

This snippet illustrates the signature, not a requirement to redeclare the interface in your project. In real code, **import the interface provided by Spring LDAP**.

The mapper does not query LDAP itself, create contexts, or define filters. It only converts the object already retrieved by the operation into a DTO. In typical usage, the mapper is passed to `LdapTemplate.list(...)`.

~~~mermaid
flowchart LR
    A["Service"] --> B["LdapTemplate.list"]
    B --> C["JNDI list on OU"]
    C --> D["NameClassPair of each child"]
    D --> E["NameClassPairMapper"]
    E --> F["List<DTO>"]
~~~

### Why list Instead of search?

JNDI `DirContext.list(...)` returns an enumeration of `NameClassPair` objects representing **direct child bindings**. It fits when the application wants to walk the tree one level at a time. Conversely, `DirContext.search(...)` uses filters/scopes and returns `SearchResult` instances that can include attributes.

Never assume a mapper receiving `NameClassPair` can read all information of an entry. That is precisely why Spring LDAP provides different mappers.

## 4. Example of `LdapTemplate.list(...)` with `NameClassPairMapper`

Suppose the application has configured `LdapContextSource` as follows:

~~~text
URL:                ldaps://ldap.example.org:636
ContextSource base: dc=example,dc=org
Service bind DN:    cn=app-reader,ou=services,dc=example,dc=org
~~~

The bind account is granted read permission under `ou=people`. We build a DTO containing only the binding name and JNDI metadata:

~~~java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairMapper;
import org.springframework.stereotype.Service;

record ChildEntry(String name, String javaClass, boolean relative) {}

@Service
public class DirectoryTreeService {
    private final LdapTemplate ldapTemplate;

    public DirectoryTreeService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<ChildEntry> listPeopleChildren() {
        NameClassPairMapper<ChildEntry> mapper = pair ->
                new ChildEntry(
                        pair.getName(),
                        pair.getClassName(),
                        pair.isRelative());

        return ldapTemplate.list("ou=people", mapper);
    }
}
~~~

The example uses the `LdapTemplate.list(String, NameClassPairMapper<T>)` overload commonly found in Spring LDAP; verify against your project's library version during integration. `record` requires Java 16+ (typically Java 17).

With the DIT from section 1, the expected direct child names are:

~~~text
uid=an
uid=binh
ou=contractors
~~~

**`uid=chi` does not appear** because Chi sits inside `ou=contractors`, two levels below `ou=people`. Here `list` does not recurse automatically. Specific values of `javaClass` depend on the JNDI provider, so do not write unit tests asserting a single provider class name.

### Search Base and ContextSource Base

With `ContextSource.base=dc=example,dc=org`, calling `list("ou=people", mapper)` operates at:

~~~text
ou=people,dc=example,dc=org
~~~

`pair.getName()` in the example may be `uid=an`. It is a child name **relative to the list operation**, not the full DN `uid=an,ou=people,dc=example,dc=org`. Do not append suffixes arbitrarily without first knowing which context the name is relative to.

If an API's search/list base is already interpreted relative to `ContextSource`, passing `ou=people,dc=example,dc=org` risks duplicating the `dc=example,dc=org` suffix and pointing to the wrong DN.

## 5. Limitations of Listing Entry Names

| Property of list | Practical Implication |
| --- | --- |
| Sees only direct children | Does not automatically traverse nested OUs |
| No LDAP filter in typical list operations | Cannot select entries by `uid` or `objectClass` |
| No attributes in `NameClassPair` | Cannot read `mail` or `cn` through this mapper |
| No guaranteed full DN from `getName()` | Must understand relative names and API/provider behavior |
| `getClassName()` is only a Java class name | Does not substitute for LDAP schema |
| Still subject to ACLs | Not every identity can view all entries |

A real-world example is an LDAP tree browser UI: each time a user expands an OU, the application loads only that OU's children. Loading "on demand" is usually easier to control than scanning an entire subtree. However, listing an OU with very many children can still consume resources; restrict access and monitor actual load.

If you want to find employees whose `mail` or `uid` meets a condition, **search with a filter** is the right choice. Do not use `list` and try to infer `objectClass` from `getClassName()`.

## 6. What Does JNDI `SearchResult` Contain?

JNDI returns `javax.naming.directory.SearchResult` objects when performing searches. `SearchResult` extends the `Binding`/`NameClassPair` hierarchy and adds **the entry's attributes** via `getAttributes()`.

| JNDI Result Type | Binding Name | Java Class Name | LDAP Entry Attributes |
| --- | --- | --- | --- |
| `NameClassPair` | Yes | Yes | **No** |
| `Binding` | Yes | Yes | Not provided by the base interface |
| `SearchResult` | Yes | Yes | **Yes**, via `getAttributes()` |

Distinction:

- `NameClassPair` is a metadata object for listing bindings.
- `SearchResult` describes a search result carrying an attribute set; it is **not merely** a binding name.
- Spring LDAP provides `AttributesMapper` and `ContextMapper` to help map search results into DTOs.

Therefore, an expression like `pair.getAttributes()` on a variable of type `NameClassPair` will not compile, because that class/interface **does not have** that method. Even though `SearchResult` belongs to the same inheritance hierarchy, never assume `NameClassPairMapper` is the right mapper for search results that carry attributes.

## 7. `AttributesMapper` for Search Results Needing Only Attribute Data

Suppose the application needs `uid`, `cn`, and `mail` from the entire employee branch, including nested OUs. Use `LdapQueryBuilder` to construct the query, and `AttributesMapper` to convert the attribute set into a DTO.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record PersonSummary(String uid, String name, String email) {}

public class PeopleService {
    private final LdapTemplate ldapTemplate;

    public PeopleService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findAllPeople() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                attrs.get("uid") == null
                                        ? null
                                        : (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get(),
                                attrs.get("mail") == null
                                        ? null
                                        : (String) attrs.get("mail").get()));
    }
}
~~~

This example returns entries that the server permits viewing and that have `objectClass=inetOrgPerson` in the subtree. Results may include An, Binh, and Chi, whereas `list` sees only direct child entries. `uid` is an optional attribute in the standard `inetOrgPerson` schema, so the code also checks for absent `uid`; `cn` is assumed present due to `person`'s MUST requirement and read permissions.

**`AttributesMapper` receives `Attributes`, not the DN.** If the DTO needs an identifier for subsequent lookup, update, or deletion, use `ContextMapper` or an API that provides appropriate DN information.

### Search Relies on Base, Scope, and Filter Together

- `.base("ou=people")`: searches starting from the people OU relative to the `ContextSource` base.
- `.searchScope(SearchControls.SUBTREE_SCOPE)`: includes levels below that OU.
- `.where("objectClass").is("inetOrgPerson")`: selects only entries with the matching object class value.
- `.attributes("uid", "cn", "mail")`: restricts returned attributes to what is needed.

If you only used `ONELEVEL_SCOPE`, Chi would fall outside the search scope. If you only used `NameClassPairMapper`, there would be no `mail` attribute to map.

## 8. `ContextMapper` When Both DN and Attributes Are Needed

Some DTOs must store the entry's name for follow-up operations. `ContextMapper<T>` receives the context of the found entry; in Spring LDAP it is typically cast to `DirContextOperations` to read the DN and attributes.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record PersonWithDn(String dn, String uid, String name, String email) {}

public class PeopleWithDnService {
    private final LdapTemplate ldapTemplate;

    public PeopleWithDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonWithDn> searchPeople() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                query,
                (ContextMapper<PersonWithDn>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;
                    return new PersonWithDn(
                            entry.getDn().toString(),
                            entry.getStringAttribute("uid"),
                            entry.getStringAttribute("cn"),
                            entry.getStringAttribute("mail"));
                });
    }
}
~~~

`entry.getDn()` describes the DN in the context Spring LDAP is operating in, typically relative to the `ContextSource` base during the mapping flow. Never automatically conclude that this string is a full DN across every API/provider. When passing a DN to a service with a different base, define its interpretation explicitly.

**In summary:** use `NameClassPairMapper` for name data from `list`; use `AttributesMapper` for attribute contents; use `ContextMapper` when both entry data and entry identity are needed.
## 9. Mapper Selection Table by Data Needed

| Business Need | Spring LDAP API | Suitable Mapper | Mapper Input |
| --- | --- | --- | --- |
| Browse direct child entry names in an OU | `list(...)` | `NameClassPairMapper<T>` | `NameClassPair` |
| Find everyone with `mail` via filter | `search(...)` | `AttributesMapper<T>` | `Attributes` |
| Find people and store each entry's relative DN | `search(...)` | `ContextMapper<T>` | Entry context |
| Retrieve one specific entry by DN | `lookup(...)` / `lookupContext(...)` | Mapper or `DirContextOperations` per overload | Depends on API |
| Map entries to annotated entities | ODM | ODM facilities | Mapped entity/class |
| Only check attribute presence | `search(...)` with presence filter | `AttributesMapper` or `ContextMapper` | Requested attributes |

Distinguish the **mapper** from the **query**. The mapper does not decide search base, filter, or scope. It only interprets results after the server has searched and applied ACLs. You cannot fix a wrong search base by swapping the mapper.

### Three Mistakes When Choosing a Mapper

**Mistake 1 — Using Java class names to filter users:** `getClassName()` reflects JNDI metadata, not `inetOrgPerson` or `groupOfNames`. To retrieve users, use the `(objectClass=inetOrgPerson)` filter and search.

**Mistake 2 — Using list to count an entire subtree:** `list("ou=people", ...)` does not automatically descend into `ou=contractors`. Counting `list` results is not the count of people across the whole subtree.

**Mistake 3 — Using AttributesMapper when the DTO must include the DN:** `Attributes` does not provide the DN on its own; grabbing `uid` and manually piecing together an assumed DN breaks for nested OUs. When entry identity is required, use `ContextMapper` and keep the DN context explicit.

## 10. Relative Names, Search Base, and Full DN

This is the most error-prone area when passing results from LDAP to other APIs.

~~~text
ContextSource base:
dc=example,dc=org

List base:
ou=people

NameClassPair.getName():
uid=an

Entry's full DN:
uid=an,ou=people,dc=example,dc=org
~~~

There are **two kinds of "relative"**:

- The name of a `NameClassPair` from JNDI `list` is usually **relative to the list operation's context**; here a name like `uid=an` may be just an RDN.
- The DN obtained from `DirContextOperations.getDn()` via Spring LDAP is typically used **relative to the `ContextSource` base**; it may contain `uid=an,ou=people`, not just `uid=an`.

In raw JNDI, `SearchResult.getName()` can be relative to the operation's **search base**, and the provider may offer `getNameInNamespace()` if supported. Do not mix these representations without tracking their root.

| Value | Context You Must Know |
| --- | --- |
| `uid=an` from `list` under `ou=people` | The OU of the list operation |
| `uid=an,ou=people` from a Spring LDAP mapper | Base `dc=example,dc=org` |
| `uid=an,ou=people,dc=example,dc=org` | Resolved full DN |
| `uid=chi,ou=contractors` | Still needs base if it is a relative DN |

Do not use `String.split(",")` to parse RDNs: a DN can contain escaped commas inside an RDN **value**. Likewise, do not manually append `"," + base` to every returned name without checking `isRelative()` or its origin.

### Building a DN Properly for Follow-Up Operations

If you already have a UID validated against application policy and a fixed target OU, use `LdapNameBuilder`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "an"; // Verified business value.
Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();

// uid=an,ou=people: relative to ContextSource base.
~~~

In this example, seeing `pair.getName()` equal to `uid=an` does not mean every UID always follows a flat structure; before building a DN for an entry in a nested OU, determine the **actual parent**. When reading names from `list` and combining components, prefer a parser/builder that understands LDAP DN syntax rather than arbitrary text concatenation.

**DN escaping differs from filter escaping.** Use `LdapNameBuilder` for DN names; use `LdapQueryBuilder` or filter builders for query assertion values.

## 11. Tricky Cases When Mapping Attributes from Search

### `MAY` Attributes Can Be Absent

In the standard `inetOrgPerson` schema, `mail` is not a mandatory attribute. Therefore:

~~~java
// Error-prone if mail is not returned:
String mail = (String) attrs.get("mail").get();

// Handle potentially absent field:
String safeMail = attrs.get("mail") == null
        ? null
        : (String) attrs.get("mail").get();
~~~

An attribute may not be returned because the entry has no value, because the query did not request it, or because ACLs deny reading it. **Not seeing an attribute does not prove it does not exist on the server.**

### LDAP Attributes Can Be Multivalued

`objectClass` and `member` frequently have multiple values. Calling `Attribute.get()` once will not retrieve the entire set.

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class LdapAttributeValues {
    private LdapAttributeValues() {}

    public static List<String> readStrings(
            Attributes attrs, String attributeName) throws NamingException {

        Attribute attribute = attrs.get(attributeName);
        if (attribute == null) {
            return List.of();
        }

        List<String> values = new ArrayList<>();
        NamingEnumeration<?> entries = attribute.getAll();
        try {
            while (entries.hasMore()) {
                Object value = entries.next();
                if (value instanceof String stringValue) {
                    values.add(stringValue);
                }
            }
        } finally {
            entries.close();
        }
        return values;
    }
}
~~~

This code uses Java 16+ pattern matching; adjust to your project's Java version. For binary attributes, values can be `byte[]`, so the helper above **intentionally collects only `String` values**. Never automatically convert binary data into `String`. For `member`, values are DNs; if you need to manipulate names, parse them with a proper DN API after reading.

### Search Results Can Be Limited

`AttributesMapper` does not guarantee receiving every entry in the subtree. Results may be restricted by ACLs, server-side size limits, time limits, referrals, or search scope settings. If you need to load large lists, look into paging mechanisms supported by the server/client; never assume an empty or truncated list is a mapper bug.

## 12. Security and Performance When Listing/Mapping Results

| Decision | Risk If Done Wrong | Recommended Practice |
| --- | --- | --- |
| Listing an entire huge OU | Returns many bindings, increasing load | Limit browsable areas; use level-by-level tree views |
| Searching from the naming context with subtree | Broad scan; may expose excessive metadata | Search only under the required OU |
| Requesting all attributes | Transfers unnecessary sensitive data | Use `.attributes(...)` projection |
| Returning full DNs in public APIs | Exposes internal topology or identifiers | Return only when needed and authorized |
| Letting clients send raw LDAP filters | Risk of LDAP injection | Use filter/query builders and allowlists |
| Using an admin account for reads | Violates least privilege | Read-only service bind account governed by ACLs |
| Reading LDAP without TLS | Can expose credentials/data on the wire | LDAPS or StartTLS with certificate verification |

`NameClassPairMapper` is not a security mechanism or query limiter. Even when reading only entry names, data remains subject to LDAP ACL policies; furthermore, an OU name or RDN itself can be internal information requiring access control.

When connection, authentication, or query errors occur, distinguish error classes: `invalidCredentials (49)` for bind, `noSuchObject (32)` typically related to name/base, `insufficientAccessRights (50)` related to permissions, whereas empty results may simply mean no filter match. Never swap a mapper and treat it as a fix for an ACL or search base error.

## 13. Real-World Scenario: LDAP Admin UI

An administration tool wants two screens:

**Screen A — Tree Browser.** The operator clicks "People" to see `uid=an`, `uid=binh`, and `ou=contractors`. The tool only needs the RDNs and provider-supplied Java class info if helpful for diagnostics; **do not** rely on the Java class to decide whether to render a person or group icon.

**Screen B — Employee Search.** The operator enters a UID or selects a filter; the app must return `cn`, `mail`, and the DN to open the profile. The tool uses a search with a safely built filter, constrained scope, and `ContextMapper` to retrieve both the DN and attributes.

~~~mermaid
flowchart TD
    A["User chooses feature"] --> B{"Need names or data?"}
    B -->|Direct child names| C["LdapTemplate.list"]
    C --> D["NameClassPairMapper"]
    D --> E["Name/RDN DTO"]
    B -->|Attributes by filter| F["LdapTemplate.search"]
    F --> G{"Need DN?"}
    G -->|No| H["AttributesMapper"]
    G -->|Yes| I["ContextMapper"]
    H --> J["Data DTO"]
    I --> K["Data + DN DTO"]
~~~

The diagram illustrates a design principle: **pick the API matching the amount of information needed**, rather than always loading the full entry and discarding unused parts.

## 14. Hands-On Exercise: Choosing Mappers and Testing

Set up an LDAP lab following the DIT in section 1. Use an account granted read permission under `ou=people` and a verified TLS connection. Never test against a production directory.

### Tasks

1. Using `NameClassPairMapper`, write a method returning `name` and `relative` for all direct children under `ou=people`.
2. Explain why the `list` result does not include `uid=chi`.
3. Using `LdapQueryBuilder`, search `(objectClass=inetOrgPerson)` in the `ou=people` subtree. Choose a mapper to retrieve only `uid`, `cn`, and `mail`.
4. If the DTO also needs the DN to update email later, which mapper should you choose?
5. Why does `pair.getClassName()` fail to confirm an entry belongs to `inetOrgPerson`?
6. If group `cn=developers` has three member DNs in `member`, how should the mapper handle them?
7. State two risks of taking a DN from `list` and concatenating strings to delete an entry.

### Answers

| Task | Solution |
| --- | --- |
| 1 | Call `ldapTemplate.list("ou=people", pair -> new Child(pair.getName(), pair.isRelative()))` with an appropriate DTO |
| 2 | Because `list` only lists direct children; Chi resides in `ou=contractors` |
| 3 | Use `search` with `SUBTREE_SCOPE` and `AttributesMapper` |
| 4 | Use `ContextMapper` to retrieve `DirContextOperations.getDn()` along with the attributes |
| 5 | `getClassName()` is a Java/JNDI class name; `objectClass` is an LDAP attribute |
| 6 | Use `Attribute.getAll()`, mapping into a list of DNs rather than reading only a single value |
| 7 | You could confuse a relative name with a full DN, or mis-escape the RDN and target the wrong entry; verify the base and use a builder/parser |

### Unit Testing `NameClassPairMapper` Logic

No LDAP server is needed to test a callback that only reads fields from `NameClassPair`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import javax.naming.NameClassPair;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.NameClassPairMapper;

class NameClassPairMapperTest {
    record Child(String name, String className, boolean relative) {}

    @Test
    void mapsJndiNameMetadata() throws Exception {
        NameClassPairMapper<Child> mapper = pair ->
                new Child(
                        pair.getName(),
                        pair.getClassName(),
                        pair.isRelative());

        NameClassPair source = new NameClassPair(
                "uid=an", "javax.naming.directory.DirContext", true);

        Child result = mapper.mapFromNameClassPair(source);

        assertEquals("uid=an", result.name());
        assertEquals("javax.naming.directory.DirContext",
                result.className());
        assertTrue(result.relative());
    }
}
~~~

This is only a unit test of **object conversion**; it does not prove that a real LDAP server returns the exact names or class names used in the mock data.

### Integration Test Checklist

- [ ] `ContextSource.base` and the list/search base point to the intended OU.
- [ ] List returns only direct children; subtree search includes matching nested entries.
- [ ] Mapper does not confuse `getClassName()` with LDAP `objectClass`.
- [ ] Search uses proper filter/schema/ACL to retrieve employee entries.
- [ ] `AttributesMapper` handles potentially absent and multivalued attributes.
- [ ] `ContextMapper` returns DNs in the known context without duplicating suffixes.
- [ ] Raw user-supplied DNs or filters are never used to access out-of-scope entries.
- [ ] LDAPS/StartTLS connection, read-only account, timeouts, and search limits are verified.

## 15. Takeaways

- **`NameClassPairMapper`** maps a `NameClassPair`, useful with **`LdapTemplate.list(...)`** for reading direct child entry names.
- **`getClassName()` is not the LDAP `objectClass`.** To identify object classes, use filters or read the entry's actual attribute.
- **`list` differs from `search`**: `list` typically inspects one level, whereas `search` combines base, scope, and filter to select entries at the required depth.
- **`AttributesMapper`** is for attribute data; **`ContextMapper`** fits when both attributes and the result's DN are needed.
- Never assume a relative name is a full DN. Determine the proper base/context and use DN APIs to handle escaped RDN characters.
- For real searches, handle absent fields, multivalued attributes, result limits, and ACLs; use filter builders for user input.
- Spring LDAP helps manage JNDI contexts, but does not replace schema validation, authentication, TLS, and directory testing with appropriate permissions.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [JNDI `NameClassPair` — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NameClassPair.html)
- [JNDI `SearchResult` — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchResult.html)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
