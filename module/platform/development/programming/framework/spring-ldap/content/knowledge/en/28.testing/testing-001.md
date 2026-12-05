# Testing Mapping Without a Real LDAP Server

When working with **Spring LDAP**, a search operation usually consists of two parts: fetching an entry from the directory and converting the entry's data into a Java object. These two parts should be tested separately. To verify the conversion logic (*mapping*), you can create LDAP attributes directly in memory, invoke the mapper directly, and compare the results. There is no need to start OpenLDAP, Active Directory, or an embedded LDAP server, nor to open any network connection.

This lesson focuses on mapping in **Spring LDAP** with `AttributesMapper` and `ContextMapper`. This is part of working with DNs, schemas, filters, `LdapTemplate`, `LdapClient`, and ODM; unit tests here help catch data conversion errors before integration tests covering search, authentication, TLS, and authorization.

## 1. Boundaries of the Test

Suppose an application looks up users via LDAP:

```text
Application
   │
   ▼
LdapTemplate / LdapClient ── query, filter, connection ──► LDAP server
   │
   ▼
AttributesMapper / ContextMapper
   │
   ▼
User or business DTO
```

In a **mapping unit test**, the mapper's input is constructed in place:

```text
BasicAttributes / DirContextAdapter (in memory)
                         │
                         ▼
             Application's real mapper
                         │
                         ▼
                   DTO to verify
```

You can verify attribute names, data types, default values, required attributes, multi-valued attributes, Unicode data, and DN handling. You **cannot** yet verify whether a filter matches the right entry on the server, whether the schema allows that attribute, whether the account has read permissions, or whether TLS/pooling works. Those behaviors require integration testing against a suitable directory.

| Mechanism | Input constructible in memory | Appropriate scope |
| --- | --- | --- |
| `AttributesMapper<T>` | `javax.naming.directory.BasicAttributes`, `BasicAttribute` | Converting an entry's attributes into an object |
| `ContextMapper<T>` | `org.springframework.ldap.core.DirContextAdapter` | Converting attributes along with context/DN information |
| `LdapTemplate` / `LdapClient` | Mock the query API when testing a service layer | Verifying how a service invokes the mapper or processes results |
| ODM (`@Entry`, `@Attribute`, `@Id`, …) | Java objects and dedicated fixtures for business logic | Testing logic that uses entities; having Spring LDAP actually read/write entities via ODM requires integration tests or dedicated tests with ODM infrastructure |

The examples below use Java 17+, `spring-ldap-core`, and JUnit Jupiter (JUnit 5). Source and test code are placed in package `com.example.ldap`; the project needs to declare `org.springframework.ldap:spring-ldap-core` along with `org.junit.jupiter:junit-jupiter` in test scope, following your existing dependency version management setup.

## 2. Testing `AttributesMapper` with `BasicAttributes`

`AttributesMapper<T>` accepts `javax.naming.directory.Attributes` and does not require a `DirContext` or an LDAP connection. This is the cleanest option when you only need to map an entry's attributes without needing its DN.

For example, a user has three attributes:

| LDAP Attribute | Meaning | Mapping Rule |
| --- | --- | --- |
| `uid` | Login ID | Required, string |
| `cn` | Display name | Required, string |
| `mail` | Email | May be absent, in which case return `null` |

Create the mapper in `src/main/java/com/example/ldap/UserAttributesMapper.java`:

```java
package com.example.ldap;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class UserAttributesMapper
        implements AttributesMapper<UserAttributesMapper.User> {

    public record User(String uid, String displayName, String email) {}

    @Override
    public User mapFromAttributes(Attributes attributes) throws NamingException {
        return new User(
                readString(attributes, "uid", true),
                readString(attributes, "cn", true),
                readString(attributes, "mail", false)
        );
    }

    private static String readString(
            Attributes attributes, String name, boolean required)
            throws NamingException {

        Attribute attribute = attributes.get(name);
        if (attribute == null || attribute.size() == 0) {
            if (required) {
                throw new IllegalArgumentException(
                        "Missing required LDAP attribute: " + name);
            }
            return null;
        }

        Object value = attribute.get();
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException(
                    "LDAP attribute is not a string: " + name);
        }
        return text;
    }
}
```

`Attributes.get(name)` can return `null`, and `Attribute.get()` can throw `NamingException`. Therefore, the mapper checks for missing or empty attributes, while also rejecting non-string data instead of silently converting a `byte[]` into corrupted text. For other business data, align error rules with the application's contract (for example, a custom mapping exception).

### Complete Unit Tests

Create `src/test/java/com/example/ldap/UserAttributesMapperTest.java`:

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

class UserAttributesMapperTest {

    private final UserAttributesMapper mapper = new UserAttributesMapper();

    @Test
    void mapsAttributesIncludingUnicode() throws Exception {
        Attributes attributes = new BasicAttributes(true);
        attributes.put("UID", "u01");
        attributes.put("cn", "Nguyễn An");
        attributes.put("mail", "an@example.org");

        UserAttributesMapper.User user =
                mapper.mapFromAttributes(attributes);

        assertEquals("u01", user.uid());
        assertEquals("Nguyễn An", user.displayName());
        assertEquals("an@example.org", user.email());
    }

    @Test
    void allowsMissingOptionalEmail() throws Exception {
        Attributes attributes = new BasicAttributes(true);
        attributes.put("uid", "u02");
        attributes.put("cn", "Bình");

        UserAttributesMapper.User user =
                mapper.mapFromAttributes(attributes);

        assertEquals("u02", user.uid());
        assertNull(user.email());
    }

    @Test
    void rejectsMissingRequiredAttribute() {
        Attributes attributes = new BasicAttributes(true);
        attributes.put("uid", "u03");

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> mapper.mapFromAttributes(attributes));

        assertEquals("Missing required LDAP attribute: cn",
                error.getMessage());
    }

    @Test
    void rejectsBinaryValueForTextAttribute() {
        Attributes attributes = new BasicAttributes(true);
        attributes.put("uid", "u04");
        attributes.put(new BasicAttribute("cn", new byte[] {1, 2, 3}));

        assertThrows(IllegalArgumentException.class,
                () -> mapper.mapFromAttributes(attributes));
    }
}
```

`new BasicAttributes(true)` uses **case-insensitive mode for attribute names**. Because of this, even though the fixture sets `UID`, it can still be looked up via `uid`. Do not confuse this behavior with the **value** matching rules of an attribute on an LDAP server: value matching depends on the schema and matching rules, which cannot be inferred from this unit test.

The tests above run inside the JVM like regular Java unit tests: no `ContextSource`, credentials, LDAP port, or `@SpringBootTest`. There is also no need to mock `AttributesMapper`, because the mapper itself is the object under test.

## 3. Testing `ContextMapper` with `DirContextAdapter`

When mapping requires the Distinguished Name (DN) or the `DirContextOperations` API, use `ContextMapper<T>`. Spring LDAP provides `DirContextAdapter`, a context object that you can instantiate directly, populate with attributes, and pass to the mapper without opening an LDAP session.

For example, consider an entry with the relative DN `uid=u01,ou=people`, a display name, and a multi-valued `memberOf` attribute. Create `src/main/java/com/example/ldap/MembershipContextMapper.java`:

```java
package com.example.ldap;

import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class MembershipContextMapper
        implements ContextMapper<MembershipContextMapper.Membership> {

    public record Membership(String dn, String displayName,
                             List<String> groups) {}

    @Override
    public Membership mapFromContext(Object context) {
        if (!(context instanceof DirContextOperations entry)) {
            throw new IllegalArgumentException(
                    "A DirContextOperations instance is required for mapping");
        }

        String[] memberOf = entry.getStringAttributes("memberOf");
        List<String> groups = memberOf == null
                ? List.of()
                : List.copyOf(Arrays.asList(memberOf));

        return new Membership(
                entry.getDn().toString(),
                entry.getStringAttribute("cn"),
                groups
        );
    }
}
```

Create `src/test/java/com/example/ldap/MembershipContextMapperTest.java`:

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class MembershipContextMapperTest {

    private final MembershipContextMapper mapper =
            new MembershipContextMapper();

    @Test
    void mapsDnAndMultipleGroups() throws Exception {
        DirContextAdapter entry = new DirContextAdapter(
                new LdapName("uid=u01,ou=people"));
        entry.setAttributeValue("cn", "Nguyễn An");
        entry.setAttributeValues("memberOf", new String[] {
                "cn=dev,ou=groups",
                "cn=reviewers,ou=groups"
        });

        MembershipContextMapper.Membership result =
                mapper.mapFromContext(entry);

        assertEquals("uid=u01,ou=people", result.dn());
        assertEquals("Nguyễn An", result.displayName());
        assertEquals(Set.of("cn=dev,ou=groups", "cn=reviewers,ou=groups"),
                new HashSet<>(result.groups()));
    }

    @Test
    void mapsMissingGroupsToEmptyList() throws Exception {
        DirContextAdapter entry = new DirContextAdapter(
                new LdapName("uid=u02,ou=people"));
        entry.setAttributeValue("cn", "Bình");

        MembershipContextMapper.Membership result =
                mapper.mapFromContext(entry);

        assertEquals(List.of(), result.groups());
        assertTrue(result.groups().isEmpty());
    }
}
```

Here, we **do not compare the order** of `memberOf`: values of a multi-valued LDAP attribute generally have no semantic order. If business logic requires ordering, an explicit sorting rule must be defined. The DN held by `DirContextAdapter` in the example is the DN provided at instantiation; for real search results, you need to distinguish between a DN relative to `base` and a full DN before passing it into a DTO or another LDAP link. When comparing DN structure, use `LdapName`/`Name` rather than splitting on commas manually (because RDN values may contain escaped commas).

## 4. Designing Valuable Fixtures and Test Cases

The smaller the fixture, the clearer the root cause of a failure. A good fixture contains only the attributes that the mapper actually reads. At the same time, you must test both valid data and malformed data, not just the "all fields present" scenario.

| Scenario | Fixture | What to Assert |
| --- | --- | --- |
| Case-insensitive attribute name | `BasicAttributes(true)` and `UID` | Mapper reads `uid` correctly |
| Unicode string | `cn = "Nguyễn An"` | No corruption of Vietnamese diacritics |
| Optional attribute absent | Do not set `mail` | Returns `null` per contract |
| Required attribute absent | Do not set `cn` | Throws a clear exception |
| Attribute with wrong type | `cn` contains `byte[]` | Does not perform an invalid cast |
| Multi-valued attribute | Two `memberOf` values | No values lost; order-independent |
| DN with special characters | Use `new LdapName(...)` | Handles DN per LDAP syntax, no manual splitting |
| Empty attribute | `new BasicAttribute("cn")` | Enforces the proper policy for empty values |

For **multi-valued** attributes when using `AttributesMapper`, do not simply call `attribute.get()` and assume it is the entire list. Iterate over `attribute.getAll()` via `NamingEnumeration<?>`, convert each value to the appropriate type, and close the enumeration when finished. For binary attributes such as `jpegPhoto` or `userCertificate`, handle `byte[]` according to the schema/contract instead of calling `toString()`.

Do not confuse three scenarios: an attribute does not exist, an attribute exists without any values, and an attribute has an empty string. Those cases may require different business policies. The sample mapper above treats the first two cases as missing; the empty-string case is preserved as-is so the application can decide whether to accept it.

## 5. When to Mock and When to Use Integration LDAP?

For **mapping tests**, calling `mapFromAttributes(...)` or `mapFromContext(...)` directly is sufficient. There is no need to mock the server or mock data classes such as `BasicAttributes` and `DirContextAdapter`.

When testing a **service** that calls `LdapTemplate.search(...)` or a chain of `LdapClient` operations, you can mock `LdapOperations`/the client layer at the query boundary to verify how the service handles result lists, empty results, and application errors. That service test proves the service's control flow; if the mock returns a pre-built DTO, it does **not** prove that the mapper can actually convert an entry.

The following areas should be covered by separate integration tests using an LDAP test server or a dedicated test directory environment:

- Filters, base DNs, search scopes, and schema-governed matching rules.
- ODM mapping via annotations (`@Entry`, `@Attribute`, `@Id`) when the framework actually reads/writes entries, as well as `bind`, `modify`, and `unbind` operations.
- Authentication, access permissions, StartTLS/LDAPS, pooling, referrals, and server-side error handling.
- Specific behaviors of each directory implementation (for example, Active Directory vs. OpenLDAP), including schemas, system attributes, and value types.

A well-balanced test suite typically includes many fast mapping unit tests, a number of service unit tests using mocks, and integration tests focused on the LDAP communication boundary. Mapping unit tests catch data conversion bugs early; integration tests verify that actual server data and how Spring LDAP retrieves it match the assumptions made in the mapper.

## 6. Self-Check Your Learning Outcomes

After running the JUnit 5 tests in the project, answer these questions for yourself:

1. Why can `BasicAttributes` be used to test `AttributesMapper` without a `ContextSource`?
2. When `mail` is absent versus when `cn` is absent, how do the mapper's two outcomes differ?
3. Why should `memberOf` groups be compared as a set rather than by array index?
4. What does a unit test using `DirContextAdapter` tell you about the DN, and what still needs to be verified when querying a real server?
5. If switching to ODM or enabling TLS, what tests need to be added to cover the parts outside mapping?

**Expected outcome:** Learners can construct a fake LDAP entry using in-memory APIs, invoke the application's real mapper, verify outputs for both normal and error scenarios, and accurately identify which parts require integration testing rather than placing excessive confidence in unit tests.
