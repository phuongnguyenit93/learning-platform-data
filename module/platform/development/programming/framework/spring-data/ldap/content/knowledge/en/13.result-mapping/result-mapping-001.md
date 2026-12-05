# Mapping Attributes to a DTO with AttributesMapper

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory service using Spring Data LDAP/Spring LDAP to search and operate on entries organized in a DN (Distinguished Name) tree, following the directory's `objectClass` and schema. Alongside the entity model with repositories, there are features that only need to **read a few attributes** and return a DTO for an API, UI, or business logic. `AttributesMapper<T>` is the right tool for that case.

After this lesson, you will be able to explain the mechanism of mapping an LDAP result to a DTO, write a mapper that checks for missing and multi-valued data, call `LdapTemplate.search(...)` with a safe filter, and unit test the mapper independently of an LDAP server.

## 1. From an LDAP entry to a DTO

An example entry in the directory tree:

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
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
```

- **DN** `uid=lan,ou=people,dc=example,dc=org` identifies the entry's position in the tree and is not automatically returned as an attribute inside `Attributes`.
- **`objectClass`/schema** defines valid entry types and which attributes are optional or required. For example, `person` requires `cn` and `sn`; attributes such as `mail` and `telephoneNumber` may be absent.
- **`Attributes`** (JNDI, `javax.naming.directory.Attributes`) is the set of `Attribute` objects returned by the LDAP server for *one* entry; each `Attribute` may have zero, one, or many values.
- **DTO** is a Java structure defined by the application. A DTO can hold just `uid`, `cn`, email, and a list of phone numbers; it does not need to mirror the entire entry.

Typical read flow:

```text
LdapTemplate.search(LdapQuery, AttributesMapper<PersonDto>)
           |
           v
 LDAP server -- entries matching base / scope / filter
           |
           v
 Each SearchResult -> Attributes -> mapFromAttributes(...)
           |
           v
          PersonDto  ->  List<PersonDto>
```

`AttributesMapper<T>` belongs to package `org.springframework.ldap.core`, with the method:

```java
T mapFromAttributes(javax.naming.directory.Attributes attributes)
        throws javax.naming.NamingException;
```

`LdapTemplate` invokes the mapper **once per entry** matching the query and collects the returned values into a `List<T>`. The mapper only transforms the returned data; it does not execute queries, update LDAP, or persist DTOs itself. When using `lookup`, Spring LDAP also provides overloads accepting an `AttributesMapper` to transform a single entry.

## 2. Designing the DTO and mapping rules

In this example, we choose clear rules before writing code:

| LDAP Attribute | DTO Type | Rule |
|---|---|---|
| `uid` | `String uid` | Required for the DTO; throw an error if missing or blank |
| `cn` | `String fullName` | Required for the DTO; throw an error if missing or blank |
| `mail` | `String email` | Optional; `null` if missing; the example takes only the first value |
| `telephoneNumber` | `List<String> phones` | Read all values; empty list if missing |

These are **application rules**, not a claim that every LDAP server requires `uid` or allows only one `mail`. Actual attributes depend on the schema, data, access permissions, and server configuration. If business requirements need multiple email addresses, map `mail` to a list instead of taking only the first value.

With Java 17 or later, the DTO can use a `record`:

**`PersonDto.java`**

```java
package com.example.ldap;

import java.util.List;

public record PersonDto(
        String uid,
        String fullName,
        String email,
        List<String> phones) {
}
```

This DTO is decoupled from the LDAP entry class and is suitable for passing read data to the application layer. Values such as `jpegPhoto` images are binary data and should not be cast to `String` using the pattern below.

## 3. Writing an AttributesMapper to handle missing and multi-valued data

**`PersonAttributesMapper.java`**

```java
package com.example.ldap;

import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.AttributesMapper;

public final class PersonAttributesMapper implements AttributesMapper<PersonDto> {

    @Override
    public PersonDto mapFromAttributes(Attributes attrs) throws NamingException {
        return new PersonDto(
                requiredString(attrs, "uid"),
                requiredString(attrs, "cn"),
                optionalString(attrs, "mail"),
                stringValues(attrs, "telephoneNumber"));
    }

    private static String requiredString(Attributes attrs, String name)
            throws NamingException {
        String value = optionalString(attrs, name);
        if (value == null || value.isBlank()) {
            throw new InvalidAttributeValueException(
                    "Missing required LDAP attribute: " + name);
        }
        return value;
    }

    private static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            return null;
        }

        Object raw = attr.get();
        if (!(raw instanceof String value)) {
            throw new InvalidAttributeValueException(
                    "LDAP attribute is not a string: " + name);
        }
        return value;
    }

    private static List<String> stringValues(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null) {
            return List.of();
        }

        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attr.getAll();
        try {
            while (values.hasMore()) {
                Object raw = values.next();
                if (!(raw instanceof String value)) {
                    throw new InvalidAttributeValueException(
                            "LDAP value is not a string: " + name);
                }
                result.add(value);
            }
        } finally {
            values.close();
        }
        return List.copyOf(result);
    }
}
```

Key points to understand in the implementation:

1. `attrs.get("mail")` may return `null` if the attribute does not exist **or** was not included in the list of requested return attributes; never call `get()` directly without checking first.
2. `Attribute.get()` retrieves a single value, whereas `Attribute.getAll()` returns a `NamingEnumeration` to iterate over all values. The mapper closes the enumeration in a `finally` block even when an error occurs.
3. LDAP does not guarantee a meaningful order for multi-valued attributes. If business logic requires ordering or a primary phone number, an additional rule is needed; do not rely on the value position returned by the server.
4. Checking `instanceof String` detects type mismatches instead of producing malformed DTO data. For binary values, handle `byte[]` according to the schema and specific API contract.
5. The mapper holds no state between calls, so it can be reused. `NamingException` is handled by `LdapTemplate` using Spring LDAP's exception translation mechanism; you should not silently swallow all mapping errors.

Treating `uid` and `cn` as required here helps catch entries with missing data before returning a DTO. An application that needs to represent missing data can change this rule to nullable fields or another type, provided it is done consistently and covered by tests.

## 4. Using the mapper in LdapTemplate.search

Suppose `ContextSource` is connected to the LDAP server and configured with a **base DN** of `dc=example,dc=org`. In that case, the query below uses `ou=people` as the base **relative** to the connection's base DN, and searches for entries with `objectClass=inetOrgPerson` and a matching `uid`.

**`PersonDirectoryReader.java`**

```java
package com.example.ldap;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Repository;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class PersonDirectoryReader {
    private final LdapTemplate ldapTemplate;
    private final PersonAttributesMapper mapper = new PersonAttributesMapper();

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonDto> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

Explanation of the query:

- `base("ou=people")` limits the search branch; the application's base DN must be configured consistently. By default, a Spring LDAP query uses `SUBTREE` scope if `searchScope` is not set, though the application can change it to `ONELEVEL` or `OBJECT` depending on the goal.
- `attributes("uid", "cn", "mail", "telephoneNumber")` requests only the fields used by the mapper, reducing transferred data and avoiding unnecessary fields. Query configuration parameters (base, scope, attributes, limits) must be declared **before** the `where(...)` clause.
- `where(...).is(...).and(...).is(uid)` builds an LDAP filter with encoded input values; avoid string concatenation like `"(uid=" + uid + ")"` due to the risk of LDAP filter injection.
- `search(...)` returns `List<PersonDto>`: an empty list if nothing is found; multiple elements if multiple entries match. Do not assume `uid` is always unique across all directory branches. If business logic requires exactly one result, you must verify the count and uniqueness rules.

If the result set is large, proactively restrict the scope, time, or count using `searchScope(...)`, `timeLimit(...)`, and `countLimit(...)`, and use directory-supported paging when needed. A count limit is not a substitute for proper paging.

## 5. When to choose AttributesMapper, ContextMapper, or a repository?

| Approach | Data received during mapping | Best suited for |
|---|---|---|
| `AttributesMapper<T>` | The entry's `Attributes` | Reading attributes and creating simple DTOs; no need for DN or context state |
| `ContextMapper<T>` | The context object, typically `DirContextOperations` | Needing additional context information such as DN, or working with entry representations |
| Spring Data LDAP repository / ODM | Entities mapped with `@Entry`, `@Attribute`, `@Id`, ... | Managing entities with the repository model and CRUD operations |

A common pitfall is trying to obtain the DN through `AttributesMapper`: **a `SearchResult`'s DN does not automatically appear inside `Attributes`**. If the DTO needs the DN, you can use `ContextMapper` and `DirContextOperations.getDn()`, keeping in mind that the returned DN is relative to the connection's base; when an absolute DN is needed, handle the base appropriately. Do not rely on directory-specific attributes by assuming every server provides a `distinguishedName` field.

`AttributesMapper` is an API in **Spring LDAP Core** and can be used alongside a Spring Data LDAP project. It does not require declaring an entity or repository for every read DTO.

## 6. Testing the mapper without an LDAP server

JNDI provides `BasicAttributes` and `BasicAttribute` to simulate the attributes received from an entry. The following JUnit 5 test example verifies missing optional fields, multi-valued fields, and missing required field errors:

**`PersonAttributesMapperTest.java`**

```java
package com.example.ldap;

import java.util.Set;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.InvalidAttributeValueException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PersonAttributesMapperTest {
    private final PersonAttributesMapper mapper = new PersonAttributesMapper();

    @Test
    void mapsMissingOptionalAndMultiplePhones() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");
        Attribute phones = new BasicAttribute("telephoneNumber");
        phones.add("+84 28 1111 2222");
        phones.add("+84 28 3333 4444");
        attrs.put(phones);

        PersonDto person = mapper.mapFromAttributes(attrs);

        assertEquals("lan", person.uid());
        assertEquals("Lan Nguyen", person.fullName());
        assertNull(person.email());
        assertEquals(
                Set.of("+84 28 1111 2222", "+84 28 3333 4444"),
                Set.copyOf(person.phones()));
    }

    @Test
    void rejectsMissingRequiredUid() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("cn", "Lan Nguyen");

        assertThrows(InvalidAttributeValueException.class,
                () -> mapper.mapFromAttributes(attrs));
    }
}
```

`new BasicAttributes(true)` makes attribute names case-insensitive in the test data. The test uses `Set` so it does not attach significance to the order of multi-valued attributes. You can add tests for `byte[]` values, empty attributes, and a valid `mail` value.

**Integration testing** still requires an LDAP directory (real or test-only) with a schema and sample data: add entries under `ou=people`, call `findByUid("lan")`, verify the DTO fields, and test non-matching queries as well as attribute read permissions. Unit tests only verify mapper logic; they do not prove that connection settings, LDAP permissions, or filters work properly against the server.

## 7. Common errors and operational notes

| Symptom | Cause to check | Resolution |
|---|---|---|
| `attrs.get("cn") == null` | Entry lacks the field, attribute was not requested in return attributes, or bind account lacks read permission | Check the schema, `attributes(...)`, and directory ACLs |
| Direct cast throws `ClassCastException` | Value is not a `String`, e.g., a binary attribute | Check the data type; decode/convert according to the schema |
| Only one phone number is read | Using `get()` for a multi-valued field | Iterate with `getAll()` and define how multiple values are handled |
| DTO is missing the DN | `AttributesMapper` only receives the attribute set | Use `ContextMapper` when the DN is needed |
| Query returns no results | Wrong base DN, scope, filter, `objectClass`, or access permissions | Inspect each condition and test against a sample entry |
| Mapper reports a missing required field | Entry data does not satisfy the DTO contract | Fix the data/schema or adjust the required/optional rules |

When accessing a directory in production, configure secure connections (LDAPS or StartTLS with proper certificate validation), store bind credentials in secret configuration, grant least-privilege read permissions, and avoid logging raw values of sensitive attributes. Use queries with escaped inputs and fetch only the attributes that are truly necessary.

## 8. Self-check questions

1. If `mail` is not returned, what is the value of `attrs.get("mail")` and how does the mapper handle it?
2. Why use `getAll()` to read `telephoneNumber` instead of casting a single value from `get()`?
3. If a DTO requires the entry's DN, why is using `AttributesMapper` alone not enough?
4. Why should `attributes(...)` be placed before `where(...)`, and why should user input never be concatenated directly into an LDAP filter?
5. What does unit testing with `BasicAttributes` verify, and what still has to be tested against an LDAP server?

**Remember:** `AttributesMapper` gives you explicit control over how each set of LDAP attributes is transformed into a DTO. Mapping quality depends on understanding the schema, handling missing/multi-valued attributes, limiting queried data, and testing edge cases.

### References

- Spring LDAP Javadoc: [`AttributesMapper`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html).
- Spring LDAP Javadoc: [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
- Spring LDAP Javadoc: [`LdapQueryBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html).
- Spring LDAP Reference: [Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
