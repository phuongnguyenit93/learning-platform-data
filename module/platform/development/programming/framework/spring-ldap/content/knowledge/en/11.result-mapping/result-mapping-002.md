# AttributesMapper and Mapping Attributes in Spring LDAP

When calling `LdapTemplate.search(...)`, the LDAP server returns entries with various attributes such as `uid`, `cn`, `mail`, or `displayName`. The Java business layer usually does not want to deal directly with JNDI types like `Attributes`, `Attribute`, or `NamingEnumeration`; it wants a well-defined object such as `DirectoryPerson`. Spring LDAP's **`AttributesMapper<T>`** is a straightforward way to convert the attributes of **each entry** into a Java object.

This lesson belongs to the **Result Mapping** chapter in the **Spring LDAP** module. The focus is on mapping `javax.naming.directory.Attributes` properly: distinguishing single-valued and multivalued attributes, optional data, string/binary types, schema-based attribute names, and errors when attributes are not returned. We also compare `AttributesMapper` with `ContextMapper` to know when the entry's DN is also needed.

After this lesson, you will be able to:

- Understand `Attributes`, `Attribute`, attribute values, and the mapper callback lifecycle.
- Use `AttributesMapper<T>` with `LdapTemplate.search(...)` and `LdapTemplate.lookup(...)`.
- Convert LDAP attributes into Java records/DTOs with required-field validation.
- Read **all** values of a multivalued attribute without relying on ordering.
- Distinguish an absent attribute, an empty attribute, an unrequested attribute, and insufficient read permissions.
- Avoid confusing string data with byte arrays or assuming `AttributesMapper` provides the DN.
- Write server-free unit tests for mappers and integration tests against a test directory.

## 1. Sample LDAP Data to Map

Suppose the directory has base DN `dc=example,dc=org` and two entries under `ou=people`:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
cn: Nguyen Lan
sn: Nguyen
displayName: Lan N.
mail: lan@example.org
mail: lan.work@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
```

Lan's entry has two `cn` values and two `mail` values. Minh's entry does not have `displayName` or `mail` in the sample data. To serve the application, we want a record:

```java
import java.util.List;

public record DirectoryPerson(
    String uid,
    List<String> commonNames,
    String displayName,
    List<String> emails
) {}
```

In this example, the application defines the rule that **`uid` must have exactly one value**, `cn` and `mail` are mapped as lists, and `displayName` may be `null`. This is an **application-chosen data contract**, not a claim that every LDAP schema on every server enforces the same value cardinalities.

| LDAP Attribute | Lan's Data | Minh's Data | Java Field |
| --- | --- | --- | --- |
| `uid` | `lan` | `minh` | `String uid`, required by application |
| `cn` | `Lan Nguyen`, `Nguyen Lan` | `Minh Tran` | `List<String> commonNames` |
| `displayName` | `Lan N.` | Absent | `String displayName`, nullable |
| `mail` | Two emails | Absent | `List<String> emails`, may be empty |

The entry's DN is `uid=lan,ou=people,dc=example,dc=org`, but **the DN is not an ordinary attribute automatically included in `Attributes`**. If the output object needs the DN, we will switch to `ContextMapper` later.

## 2. How Are JNDI Attributes and Attribute Structured?

Spring LDAP uses JNDI directory APIs, in which:

- **`javax.naming.directory.Attributes`** is a collection of `Attribute` objects looked up by attribute name. For example, `attributes.get("mail")` returns an `Attribute`, or `null` if it is not in the result set.
- **`javax.naming.directory.Attribute`** represents an attribute type along with its **values** present in the result set, for example the `mail` attribute having two addresses.
- **`Attribute.get()`** retrieves one value (it does not mean "primary value" for a multivalued attribute).
- **`Attribute.size()`**, **`Attribute.get(int)`**, or **`Attribute.getAll()`** let you iterate through values; `NamingException` must be handled where those APIs can throw it.
- **`Attributes.getAll()`** lets you iterate over the attributes that were returned, not every attribute allowed in the schema.

Diagram:

```text
An LDAP entry (uid=lan,ou=people,...)
             │
             ▼
   Attributes in callback
       ├── uid          → Attribute ["lan"]
       ├── cn           → Attribute ["Lan Nguyen", "Nguyen Lan"]
       ├── displayName  → Attribute ["Lan N."]
       └── mail         → Attribute ["lan@example.org",
                                    "lan.work@example.org"]
             │
             ▼
   AttributesMapper<DirectoryPerson>
             │
             ▼
    DirectoryPerson Java record
```

In LDAP, an attribute type has a name and a schema identifier. An entry can contain a multivalued attribute if the schema permits it. **LDAP does not guarantee the order of values within an unordered attribute**. Therefore, `get(0)` or `get()` cannot be treated as the "primary email" or "preferred name" unless the application has an explicit rule.

### Returned Attributes Do Not Equal the Full Schema

If a query only requests `uid` and `cn`, the `Attributes` passed to the mapper may contain only those two attributes. The result set can also be affected by ACLs or how the server provides operational attributes. Receiving `null` from `attributes.get("mail")` **does not prove** that the record has no email at all in the directory: the query may not have requested it, the server may not return it, or the account may lack permission.

## 3. Contract of AttributesMapper<T>

The key interface is `org.springframework.ldap.core.AttributesMapper<T>`. Conceptually, it looks like:

```java
public interface AttributesMapper<T> {
    T mapFromAttributes(
        javax.naming.directory.Attributes attributes
    ) throws javax.naming.NamingException;
}
```

This is an **illustrative signature** to explain the callback, not code you need to redefine yourself. An implementation maps **one `Attributes` object to one `T`**.

When using `LdapTemplate.search(...)`:

1. The template obtains a context from `ContextSource` and runs the search according to base/scope/filter.
2. For each matching entry returned by the server, the `mapFromAttributes(...)` callback receives that entry's attributes.
3. The callback builds the Java record/DTO.
4. The template collects the mapped results into a `List<T>` to return to the application, while also managing acquisition/closing of JNDI resources.

When using `lookup(dn, mapper)`, the callback receives the attributes of **a single entry with a known DN**, and the Java result is `T` rather than a list of matches.

**`AttributesMapper` does not directly provide the DN or `SearchResult` in the callback.** If you need the DN, context-level object classes, or richer context operations, use `ContextMapper` and `DirContextOperations`.

## 4. First Example: Mapping a Single Attribute to String

Suppose you only need the `cn` of Lan's entry by known DN; you can use `lookup` with an `AttributesMapper<String>`:

```java
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class CommonNameReader {
    private final LdapTemplate ldapTemplate;

    public CommonNameReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readOneCommonName() {
        return ldapTemplate.lookup(
            "uid=lan,ou=people",
            (AttributesMapper<String>) attrs -> {
                Attribute cn = attrs.get("cn");
                if (cn == null || cn.size() == 0) {
                    return null;
                }
                return (String) cn.get();
            }
        );
    }
}
```

This example assumes `ContextSource.base = "dc=example,dc=org"`, so the relative DN `uid=lan,ou=people` points directly to Lan's entry. If `ContextSource` uses a different base, the DN passed to `lookup` must be adjusted accordingly.

Here `cn.get()` returns only **one** value provided by the provider. For Lan, who has two `cn` values, the snippet above is **not** a solution for reading all names. Mapping to `List<String>` in the next section is better when you want to preserve all data.

Note the missing `cn` case: returning `null` illustrates a lightweight mapper, but if the business contract requires a name, return a data error rather than silently treating the profile as complete.

## 5. Writing a Complete Mapper: Required, Optional, and Multi-Valued

The Java 17+ example below implements a reusable `AttributesMapper<DirectoryPerson>` across multiple queries. It handles three data patterns separately:

- **Required one value:** `uid` must exist and contain exactly one string per the application's contract.
- **Optional one value:** `displayName` may be absent; if present, the application expects one string.
- **Zero or many values:** `cn` and `mail` become lists without dropping any values.

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;

public final class PersonAttributesMapper
        implements AttributesMapper<DirectoryPerson> {

    @Override
    public DirectoryPerson mapFromAttributes(Attributes attrs)
            throws NamingException {
        String uid = requiredOne(attrs, "uid");
        List<String> commonNames = strings(attrs, "cn");
        String displayName = optionalOne(attrs, "displayName");
        List<String> emails = strings(attrs, "mail");

        return new DirectoryPerson(uid, commonNames, displayName, emails);
    }

    private static String requiredOne(Attributes attrs, String name)
            throws NamingException {
        String value = optionalOne(attrs, name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Required LDAP attribute missing or blank: " + name);
        }
        return value;
    }

    private static String optionalOne(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                "Expected one value for LDAP attribute: " + name);
        }
        return requireString(attribute.get(0), name);
    }

    private static List<String> strings(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return List.of();
        }

        List<String> values = new ArrayList<>(attribute.size());
        for (int i = 0; i < attribute.size(); i++) {
            values.add(requireString(attribute.get(i), name));
        }
        return List.copyOf(values);
    }

    private static String requireString(Object value, String name) {
        if (!(value instanceof String text)) {
            throw new IllegalStateException(
                "Unexpected non-string LDAP value for: " + name);
        }
        return text;
    }
}
```

**Technical explanation:**

1. `attrs.get(name)` can return `null`. The mapper never calls `get()` on `null`.
2. `attribute.size()` checks the number of values **actually present in the result**. The application can enforce strict policies for `uid`/`displayName`.
3. The `get(i)` loop retrieves every value of `cn` and `mail`; it does not assign ordering semantics to the list.
4. `requireString(...)` rejects non-`String` values instead of wrongly forcing a `byte[]` into a string or calling `toString()` unchecked.
5. `List.copyOf(...)` creates immutable lists for the Java record. If the application wants mutable lists, decide that explicitly at the DTO layer.
6. The exception thrown when data violates the contract signals a mapping/configuration/ACL issue. Do **not** turn every error into "user not found".

**Important:** The LDAP attribute type in the schema determines the received value. The `instanceof String` check suits the string attributes in this example. Mappers for binary, timestamp, generalized time, DN, numeric, or specialized attributes will need dedicated logic rather than assuming `String`.

## 6. Combining the Mapper with LdapTemplate.search

Suppose a Spring Boot application has the configuration:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

In a real system, the password should come from a secret store, the CA/truststore must trust the exact server, and the LDAPS/StartTLS connection must verify certificates. The bind account should have least-privilege permissions matching the data the application needs to read.

Create a repository/adapter dedicated to working with LDAP:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPersonRepository {
    private final LdapTemplate ldapTemplate;
    private final PersonAttributesMapper mapper = new PersonAttributesMapper();

    public DirectoryPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String requestedUid) {
        if (requestedUid == null || requestedUid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .attributes("uid", "cn", "displayName", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(requestedUid);

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

With `requestedUid = "lan"` and the sample data, the application receives a list containing one `DirectoryPerson` with two `cn` values and two email addresses. In a real directory, if the same `uid` can appear in multiple OUs, the search may return **multiple entries**; the `uid` attribute does not guarantee uniqueness across the entire subtree by itself. Do not silently pick the first element if the business logic requires exactly one person.

Key decisions to watch:

| Component | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| `base("ou=people")` | Search branch relative to the base context | Passing the full DN and duplicating the suffix |
| `where("objectClass").is(...)` | Restricts entry type | Using an object class name not defined in the schema |
| `and("uid").is(requestedUid)` | Equality filter with value escaped by the builder | Directly concatenating input into the filter |
| `attributes("uid","cn","displayName","mail")` | Projection: requests the exact attributes used by the mapper | Omitting `uid` and causing the mapper to report missing data |
| `ldapTemplate.search(query, mapper)` | Each matching entry is mapped to one object | Expecting a single `Attributes` object to hold data from all entries |

**Subtle point:** A filter is allowed to reference `objectClass` even if the projection does not request returning that attribute. The server uses the filter to decide whether an entry matches; the projection decides which attributes the client requests for mapping. Do not confuse these two stages.

Some operational attributes are not returned by default and, depending on the server, must be explicitly requested. If an attribute does not show up, check the projection, ACL permissions, and schema before concluding the data does not exist.

## 7. Using the Same Mapper in lookup by DN

When you already **know the entry's DN**, use `lookup` instead of a filter search:

```java
public DirectoryPerson readLanByDn() {
    return ldapTemplate.lookup(
        "uid=lan,ou=people",
        new PersonAttributesMapper()
    );
}
```

This example is a method inside a class that already has an `ldapTemplate` field and `ContextSource.base = "dc=example,dc=org"`. `lookup` reads the entry with relative DN `uid=lan,ou=people`; it does not search across other OUs.

**Do not confuse the two cases:**

- Search by `uid`: requires base, scope, and filter; results can be 0, 1, or many entries.
- Lookup by known DN: targets that exact entry; fails if the name cannot be resolved or the entry cannot be read.

If the DN is constructed from a user-supplied value, use `LdapNameBuilder` or `LdapName` to escape characters in the RDN properly. Never concatenate `"uid=" + userInput + ",ou=people"` or use filter escaping for DN escaping: those two escaping rules are different.

## 8. Multi-Valued Attributes and Data Ordering Issues

LDAP allows certain attributes to have multiple values. For example, `mail` has two addresses, and `cn` can hold multiple names. Do not write:

```java
// Not the right way to retrieve all emails.
String oneMail = (String) attrs.get("mail").get();
```

That line both risks a `NullPointerException` when `mail` is absent and reads only a single value when multiple emails exist. Instead, use the `strings(attrs, "mail")` method from section 5 or iterate over `Attribute.getAll()`.

If you choose `getAll()`, pay attention to the `NamingEnumeration` resource-closing contract:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;

static List<String> readAllStrings(Attribute attribute)
        throws NamingException {
    if (attribute == null) {
        return List.of();
    }

    List<String> result = new ArrayList<>();
    NamingEnumeration<?> values = attribute.getAll();
    try {
        while (values.hasMore()) {
            Object value = values.next();
            if (!(value instanceof String text)) {
                throw new IllegalStateException("Non-string value");
            }
            result.add(text);
        }
    } finally {
        values.close();
    }
    return List.copyOf(result);
}
```

In the main mapper, the `get(i)` loop was used to avoid holding an extra enumeration. Both approaches retrieve multiple values if the provider supports them; **never assume the value order is meaningful**. When data requires an official single value, store the rule in the schema/business layer or use a dedicated attribute (such as `displayName`) instead of guessing based on return order.

### Attribute Names and Schema

Names such as `cn`, `sn`, `uid`, `mail`, and `displayName` are attribute type descriptors with corresponding schema rules. An LDAP attribute type has an OID and may have aliases declared in the schema. Do not invent an "alias" merely by changing the key in the Java mapper.

LDAP descriptors are case-insensitive at the schema level; however, how keys are represented in a JNDI `Attributes` instance may depend on the provider and how `Attributes` is constructed when mocking. In unit tests, use `new BasicAttributes(true)` to simulate case-insensitive key lookups when needed.

## 9. Binary Attributes and Data Type Conversion

Not every value from LDAP is a `String`. An attribute like `jpegPhoto` may be returned by the provider as `byte[]`. If a mapper attempts to cast to `String` or logs the entire byte array, the result can fail or leak sensitive data.

Example of reading image data when supported by the schema/server:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static byte[] optionalPhoto(Attributes attrs) throws NamingException {
    Attribute photo = attrs.get("jpegPhoto");
    if (photo == null || photo.size() == 0) {
        return null;
    }

    Object value = photo.get(0);
    if (!(value instanceof byte[] bytes)) {
        throw new IllegalStateException("jpegPhoto is not binary");
    }
    return bytes.clone(); // Do not expose mutable references from JNDI.
}
```

Notes:

1. Binary attributes can be very large. Only add `jpegPhoto` to the projection when the feature genuinely needs it and is authorized to read it.
2. The program should enforce payload size limits, validate data formats, and handle access permissions appropriately. The mapper does not validate image integrity on its own.
3. If the attribute has multiple values, the code above selects **one value**, not all photos; the selection rule must be an explicit decision.
4. For records containing `byte[]`, consider defensive copying both when storing and when returning to prevent unintended mutation.

Do not mechanically apply `new String(bytes)` to binary LDAP data; the content may not be text. For attributes with timestamp or DN syntaxes, determine the appropriate parser and normalization rules matching the real schema/directory.

## 10. When to Switch to ContextMapper?

`AttributesMapper` is suitable when you only need **attribute values**. If the business result also requires the entry's DN or the utilities of `DirContextOperations`, use `ContextMapper<T>`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

record PersonIdentity(Name entryDn, String uid) {}

ContextMapper<PersonIdentity> mapper = context -> {
    DirContextOperations entry = (DirContextOperations) context;
    return new PersonIdentity(
        entry.getDn(),
        entry.getStringAttribute("uid")
    );
};
```

In this example, `entry.getDn()` retrieves the DN represented by the Spring LDAP context. **Check the relationship between this name and `ContextSource.base` before storing or exposing it to external APIs**; do not automatically assume every result is an absolute server DN. Some tasks also require the full name in the namespace using provider-specific retrieval methods.

Comparison:

| Need | Mapper to Consider | Reason |
| --- | --- | --- |
| Display `uid`, `cn`, `mail` | `AttributesMapper` | Lightweight, focused on attributes |
| Need a single `String` from lookup | `AttributesMapper<String>` | Concise callback |
| Need DN to rename/move or link entries | `ContextMapper` | Context holds entry name information |
| Want to use `DirContextOperations.getStringAttributes(...)` | `ContextMapper` | Convenience API on the context |
| Map many complex objects via annotations | Spring LDAP ODM, if suitable | Centralized declarative mapping rules |

**Do not treat `AttributesMapper` as an automatic ORM.** It is a Java callback you implement: you are responsible for attribute names, data types, null/multi-value handling, and validation. ODM serves a different purpose and requires appropriate annotations and schemas.

## 11. Handling Missing Data, Server Errors, and Access Permissions

A query may fail to return expected data for several reasons. The mapper needs to distinguish an entry being returned with a missing attribute from **no entries matching** and from **a failed query**.

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `search(...)` returns `List.of()` | No entries match within base/scope/filter, or entries are invisible due to ACLs | Confirm search succeeded and verify permission policies |
| Callback is never invoked | No entries returned | Not a mapper bug |
| `attrs.get("mail") == null` | Entry lacks `mail`, projection didn't request it, or ACL hides the attribute | Cross-check projection, schema, and permissions |
| `uid` missing despite `(uid=lan)` filter | Projection didn't return `uid`, ACL, or anomalous data/schema | Ensure the query requests the fields needed by the mapper |
| `(String) attribute.get()` throws `ClassCastException` | Attribute has a non-string type | Check syntax and JNDI data type before casting |
| Multiple `cn` values exist, UI shows only one | Mapper uses `get()` or `get(0)` | Map all values or define an explicit selection rule |
| Wrong DN, lookup fails | Base context and relative DN mismatch or entry moved | Verify actual DN and configuration |
| Bind, TLS, ACL, or timeout error | Query did not complete as expected | Report infrastructure error; do not turn into an empty list |

A mapper can intentionally throw `IllegalStateException` when a contract-required attribute is missing. Spring LDAP translates many JNDI-thrown `NamingException` instances during operations, but exceptions **actively thrown by application code** are not necessarily translated into a specific directory error. The business layer should know whether the mapper enforces a **strict** or **lenient** policy.

**Strict mapping** is appropriate when a missing `uid` could produce a wrong identity. **Lenient mapping** is appropriate when `displayName` or `mail` is optional and has a fallback. Either way, avoid:

```java
// Bad practice: LDAP connection loss is disguised as "not found".
try {
    return repository.findByUid(userUid);
} catch (Exception ignored) {
    return List.of();
}
```

Configure LDAPS/StartTLS connections with trusted certificates, protect bind account secrets, and let the LDAP server enforce ACLs. Accurate mapping does not replace directory security or access control.

## 12. Unit Testing a Mapper with BasicAttributes Without an LDAP Server

`AttributesMapper` is a pure Java callback: it can be unit-tested immediately using JNDI's `BasicAttributes` and `BasicAttribute`. You do not need to start `LdapTemplate` or an LDAP server to verify required/optional/multi-valued logic.

JUnit 5 example (assuming `DirectoryPerson` and `PersonAttributesMapper` from the previous sections):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Set;
import javax.naming.directory.Attributes;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;

class PersonAttributesMapperTest {
    private final PersonAttributesMapper mapper =
        new PersonAttributesMapper();

    @Test
    void mapsMultiValuedMailWithoutAssumingOrder() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("displayName", "Lan N.");

        Attribute cn = new BasicAttribute("cn");
        cn.add("Lan Nguyen");
        cn.add("Nguyen Lan");
        attrs.put(cn);

        Attribute mail = new BasicAttribute("mail");
        mail.add("lan@example.org");
        mail.add("lan.work@example.org");
        attrs.put(mail);

        DirectoryPerson result = mapper.mapFromAttributes(attrs);

        assertEquals("lan", result.uid());
        assertEquals("Lan N.", result.displayName());
        assertEquals(
            Set.of("Lan Nguyen", "Nguyen Lan"),
            Set.copyOf(result.commonNames())
        );
        assertEquals(
            Set.of("lan@example.org", "lan.work@example.org"),
            Set.copyOf(result.emails())
        );
    }

    @Test
    void missingOptionalAttributesAreHandled() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "minh");
        attrs.put("cn", "Minh Tran");

        DirectoryPerson result = mapper.mapFromAttributes(attrs);

        assertNull(result.displayName());
        assertEquals(List.of(), result.emails());
        assertEquals(List.of("Minh Tran"), result.commonNames());
    }

    @Test
    void missingRequiredUidIsRejected() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("cn", "Unknown Person");

        assertThrows(
            IllegalStateException.class,
            () -> mapper.mapFromAttributes(attrs)
        );
    }

    @Test
    void nonStringValueForMailIsRejected() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("mail", new byte[] {1, 2, 3});

        assertThrows(
            IllegalStateException.class,
            () -> mapper.mapFromAttributes(attrs)
        );
    }
}
```

In the unit tests, `BasicAttributes(true)` specifies **case-insensitive attribute ID lookup**. The two multivalued attributes are compared using `Set` to avoid making assumptions about ordering. For data that has **duplicate values or schema-meaningful order**, design corresponding tests rather than mechanically converting to a `Set`.

Unit tests like these verify mapper logic; they **do not prove** that a real LDAP server will return the same object types or allow reading the same attributes. Integration tests are required for connectivity and schema.

## 13. Integration Testing and Real-World Verification

Once you have a test directory with sample entries, verify at minimum:

1. **Configuration:** `ContextSource.base` plus the relative search base forms the right DN on the server; URL, bind DN, and TLS are valid.
2. **Projection:** Searching by `objectClass`/`uid` returns only `uid`, `cn`, `displayName`, and `mail` as requested.
3. **Single-value policy:** `uid` returns one value matching expected application data.
4. **Multi-valued:** Every `cn` and `mail` is mapped without relying on ordering.
5. **Optional:** An entry lacking `displayName` or `mail` does not cause unexpected errors.
6. **Binary:** If `jpegPhoto` is present, verify the return type and payload limits.
7. **Permissions:** The account only reads allowed attributes; when permissions are missing, errors or absent data are handled according to an explicit policy.
8. **Search vs lookup:** Search by filter can return multiple entries; lookup by known DN targets a single entry.
9. **Limits:** Size/time limits or incomplete pagination must not be interpreted as a complete list.

When results are large, `LdapTemplate.search(..., AttributesMapper<T>)` returns a list of DTOs and can consume significant memory. In production systems, constrain the search base, scope, filter, and attribute projection; use paging or callbacks/iteration mechanisms suitable for your Spring LDAP version and directory server when reading large volumes. **Projection reduces returned data per entry; it does not limit the number of entries on its own.**

Avoid logging raw email values, identifiers, or photos unnecessarily; observe queries with metrics that do not contain personal data. When comparing with `ldapsearch`, remember that the CLI tool typically uses the **full DN** for `-b`, whereas `LdapTemplate` uses a relative DN if `ContextSource` already configures a base.

## 14. Self-Check Exercise

Given the entry:

```ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Pham
sn: Pham
mail: mai@example.org
mail: mai.team@example.org
```

Suppose `ContextSource.base = "dc=example,dc=org"` and the server allows reading the requested attributes.

**Question 1.** If the mapper calls `attrs.get("displayName")` and receives `null`, can we conclude that the entry does not store that attribute at all?

**Question 2.** With a query requesting only `uid` and `cn`, will a mapper reading `mail` receive both email addresses?

**Question 3.** To preserve both `mail` addresses, should you use `get()` or iterate with `get(i)`/`getAll()`?

**Question 4.** Why can `attrs.get("mail").get()` throw an error?

**Question 5.** If you want to also return Mai's DN for the application to store as a reference, should you choose `AttributesMapper` or `ContextMapper`?

**Question 6.** If using `lookup` with `ContextSource.base = "dc=example,dc=org"`, what is the relative DN to read Mai?

**Question 7.** If `jpegPhoto` is returned as `byte[]`, why is casting to `(String)` wrong? Should it be requested in every search?

**Question 8.** When the LDAP server loses connection, should the repository return `List.of()` to pretend the result is "no users found"?

**Answers and Explanations:**

1. Not necessarily. The attribute might not have been requested in the projection, might not be readable due to permissions, or might actually be absent. Check all three scenarios.
2. No; if the projection only requests `uid`/`cn`, `mail` will not necessarily be returned. You must add `mail` if the mapper needs to read it.
3. Iterate with `get(i)` or `getAll()`; `get()` retrieves only one value and does not guarantee order.
4. Because `attrs.get("mail")` can be `null` if the attribute was not returned. Check for `null` before reading values.
5. Choose `ContextMapper` if you need DN information from `DirContextOperations`, then verify relative/full naming based on context.
6. `uid=mai,ou=people`. The base `dc=example,dc=org` is already configured on `ContextSource`.
7. `byte[]` is not a `String` and may hold large image data; request it only when the feature needs it and the user is authorized.
8. No. Connection loss is an infrastructure failure, not proof that the search succeeded with an empty result set.

## 15. Summary and References

**`AttributesMapper<T>`** converts the attribute set of **each LDAP entry** into a Java object. Combined with `LdapTemplate.search(...)`, the mapper produces a list of DTOs; with `lookup(dn, mapper)`, it maps the data of an entry with a known DN. The most important point is understanding that `Attributes` may **miss attributes**, `Attribute` can be **multivalued**, and values may be **strings or binary** depending on schema and provider.

When designing a mapper, separate required from optional fields, never infer ordering for multivalued attributes, never cast `byte[]` to a string, request the proper projection, and use `ContextMapper` when you need the DN. Spring LDAP helps manage JNDI/contexts and execute queries, but **validating schemas, ACLs, TLS, data values, and business semantics remains the application's responsibility**.

References:

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): mapping results, `LdapTemplate`, `ContextSource`, and LDAP searching.
- [Spring LDAP — AttributesMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html): the `mapFromAttributes` callback.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search`/`lookup` overloads with mappers.
- [Spring LDAP — ContextMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html): mapping via context.
- [Java JNDI — Attributes API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attributes.html): reading entry attributes.
- [Java JNDI — Attribute API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html): values, `get(int)`, `getAll()`, `size()`.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attribute types, and schemas.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
