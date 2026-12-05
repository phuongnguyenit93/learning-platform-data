# Testing Resolvers When Attributes Are Missing or Have the Wrong Type in Spring LDAP

When an application uses Spring LDAP to read user profiles, returned data does not always include every attribute expected by the Java model. An entry might lack `description`, the bind account might not be permitted to read `mail`, or a binary attribute like `jpegPhoto` might come back as `byte[]` while code casts it to `String`. Such mismatches easily lead to `NullPointerException`, `ClassCastException`, or incomplete domain objects mistakenly treated as valid.

In the **Resolvers and Accessors** chapter, an *accessor* is how LDAP values are retrieved, such as JNDI's `Attributes.get(...)` or Spring LDAP's `DirContextAdapter.getStringAttribute(...)`. A *resolver* is the **application's** rule layer: deciding which attributes are required, which are optional, what data types are accepted, and how they map into Java objects. Spring LDAP provides APIs like `AttributesMapper`, `ContextMapper`, and `DirContextOperations`; the name `PersonAttributeResolver` in this lesson is a **custom-built class**, not a built-in Spring LDAP resolver.

The goal of this lesson is to build tests rigorous enough to distinguish **missing attributes**, **empty attributes**, **wrong types**, and **wrong value counts**, while keeping optional cases working safely.

## 1. Why Must We Test These Cases?

Suppose an LDAP account has the data:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: An Nguyen
sn: Nguyen
uid: an
mail: an.work@example.org
mail: an.personal@example.org
description: Software Engineer
~~~

The application wants to build a `DirectoryPerson` containing `uid`, `cn`, `description`, and a set of emails. In production environments, all of the following scenarios can arise:

| Received Data | Example | Risk If Resolver Lacks Checks |
| --- | --- | --- |
| Missing business-required attribute | No `uid` in response | Returns an unidentifiable object; error surfaces in another layer |
| Missing optional attribute | No `description` | Calling `get()` on `null`, causing an unnecessary crash |
| Attribute present with no values | `new BasicAttribute("cn")` in test data | Reading the first element fails; confused with an empty string |
| Wrong type | `cn` returns `byte[]` instead of `String` | `ClassCastException` or corrupted data after conversion |
| Single-valued field returned with multiple values | `uid={an,an2}` | Calling `get(0)` and accidentally picking an arbitrary value |
| Multi-valued field has one wrong-typed value | `mail={String,byte[]}` | Error happens mid-loop, easily missed when testing only the first value |
| Attribute not requested / unreadable due to permissions | Lookup requested only `cn`, or ACL hides `mail` | Falsely concluding the attribute does not exist in the directory |

An important principle: **“not returned” does not always mean “does not exist in LDAP.”** Values may be omitted due to the requested attribute list, ACL read permissions, operational attribute retrieval rules, or server limits. Unit tests verify resolver logic; integration tests must verify query configuration and server behavior as well.

## 2. Defining the Contract Before Writing the Resolver

In this lesson's example, the application enforces this contract:

| Attribute | Expected Type | Value Count | When Missing | When Wrong Type/Invalid |
| --- | --- | --- | --- | --- |
| `uid` | `String` | Exactly 1 | Raise data error | Raise data error |
| `cn` | `String` | Exactly 1 | Raise data error | Raise data error |
| `description` | `String` | 0 or 1 | Return `null` | Raise data error |
| `mail` | `String` | 0 or more | Return empty set | Raise error if any value has wrong type/blank |

`uid` is **required by the sample application's business rules**, not a claim that every `inetOrgPerson` entry must have `uid` under the LDAP schema. Similarly, treating `description` as single-valued is a choice of this model; real LDAP schemas may allow multiple values for that attribute. Base your contract on **the schema, business requirements, and real data**, then write tests to guard that contract.

When an optional field is missing, the default value must be meaningful. For instance, an empty email set might make sense for display screens, yet is **inappropriate** for concluding a user definitely has no email if the bind account lacks read access to that attribute.

## 3. Understanding JNDI and Spring LDAP Accessor Behavior

### 3.1. Using `AttributesMapper` and JNDI `Attributes`

~~~java
Attributes attributes = /* data returned from LDAP */;
Attribute cn = attributes.get("cn");

if (cn != null && cn.size() > 0) {
    Object raw = cn.get(0); // May throw NamingException
    // Check raw type before casting to String.
}
~~~

`attributes.get("cn")` can return `null`, and `cn.get(0)` returns `Object`. Consequently, writing:

~~~java
String cn = (String) attributes.get("cn").get();
~~~

has at least three failure points: absent attribute, empty attribute, and non-`String` value. In JNDI, an `Attribute` can hold multiple values; taking the first element also fails to verify the field is truly single-valued.

### 3.2. Using `ContextMapper` and `DirContextAdapter`

Spring LDAP provides convenient accessors on `DirContextAdapter`/`DirContextOperations`:

~~~java
String one = context.getStringAttribute("cn");
String[] many = context.getStringAttributes("mail");
Object binaryOrOther = context.getObjectAttribute("jpegPhoto");
boolean hasMail = context.attributeExists("mail");
~~~

Per the `DirContextAdapter` API:

- `getStringAttribute("cn")` returns the **first value** if multiple values exist, and returns `null` if the attribute is absent or has no values.
- `getStringAttributes("mail")` returns `null` if the attribute does not exist, or an array (potentially empty) if it exists.
- `getObjectAttribute(...)` returns the value as `Object`, suited for reading binary attributes and performing type checks.
- `attributeExists(...)` checks presence in **the attribute set loaded into the adapter**, without explaining why an attribute is absent.

Accessors make code cleaner but **do not replace checking types and value counts** when business logic demands a strict contract. In particular, never use `getStringAttribute` to assert that a multi-valued attribute has only one value.

## 4. Writing a Resolver with Explicit Policies

The example below is a **plain Java** class accepting `javax.naming.directory.Attributes`; it can be passed directly to Spring LDAP via `AttributesMapper`. Since the class does not connect to a server, it can be tested quickly using `BasicAttributes`.

~~~java
import java.util.HashSet;
import java.util.Set;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class PersonAttributeResolver {

    public record DirectoryPerson(
        String uid,
        String cn,
        String description,
        Set<String> mail
    ) {}

    public DirectoryPerson resolve(Attributes attributes)
            throws NamingException {
        if (attributes == null) {
            throw new IllegalArgumentException("LDAP Attributes must not be null");
        }

        String uid = requiredString(attributes, "uid");
        String cn = requiredString(attributes, "cn");
        String description = optionalString(attributes, "description");
        Set<String> mail = optionalStrings(attributes, "mail");

        return new DirectoryPerson(uid, cn, description, mail);
    }

    private static String requiredString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null) {
            throw invalid(name, "missing required attribute");
        }
        return singleString(attribute, name);
    }

    private static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : singleString(attribute, name);
    }

    private static String singleString(Attribute attribute, String name)
            throws NamingException {
        if (attribute.size() != 1) {
            throw invalid(name, "must have exactly one value");
        }

        Object raw = attribute.get(0);
        if (!(raw instanceof String)) {
            throw invalid(name, "value must be a String");
        }

        String value = (String) raw;
        if (value.isBlank()) {
            throw invalid(name, "value must not be blank");
        }
        return value;
    }

    private static Set<String> optionalStrings(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null) {
            return Set.of();
        }
        if (attribute.size() == 0) {
            throw invalid(name, "attribute is present but contains no values");
        }

        Set<String> values = new HashSet<>();
        for (int i = 0; i < attribute.size(); i++) {
            Object raw = attribute.get(i);
            if (!(raw instanceof String)) {
                throw invalid(name, "value at index " + i + " is not a String");
            }
            String value = (String) raw;
            if (value.isBlank()) {
                throw invalid(name, "value at index " + i + " is blank");
            }
            values.add(value);
        }
        return Set.copyOf(values);
    }

    private static IllegalStateException invalid(String name, String reason) {
        // Report attribute name and reason; do not log sensitive value contents.
        return new IllegalStateException(
            "Invalid LDAP data for " + name + ": " + reason
        );
    }
}
~~~

This design has several testable characteristics:

1. Missing **required** attributes fail immediately at the mapping boundary.
2. Missing **optional** attributes convert to `null` or `Set.of()` per the contract.
3. A named attribute with zero values is distinguished from an attribute that is completely absent.
4. The resolver validates **every value** of a multi-valued attribute, including the second or third element.
5. Emails are represented as a `Set` because LDAP does not guarantee value ordering in multi-valued attributes. Test assertions compare sets rather than element positions.
6. When encountering a wrong-typed value, the resolver raises a contextual error instead of letting a `ClassCastException` surface deep in the business layer.

In production systems, you can use a custom domain exception such as `InvalidDirectoryEntryException` instead of `IllegalStateException`, attaching the DN and LDAP source name (suitably sanitized) to aid diagnostics. Never include sensitive data in public error messages.

## 5. Unit Testing with BasicAttributes Without an LDAP Server

JNDI's `BasicAttributes` and `BasicAttribute` let you construct mock data at the **raw LDAP attributes** level. This lets you test wrong-type scenarios that an LDAP server with a strict schema would normally refuse to store.

The JUnit 5 example below tests `PersonAttributeResolver` directly.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;

class PersonAttributeResolverTest {

    private final PersonAttributeResolver resolver =
        new PersonAttributeResolver();

    private static Attributes attrs(Attribute... attributes) {
        // true: match attribute names case-insensitively.
        BasicAttributes result = new BasicAttributes(true);
        for (Attribute attribute : attributes) {
            result.put(attribute);
        }
        return result;
    }

    private static Attributes minimal() {
        return attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", "An Nguyen")
        );
    }

    @Test
    void mapsValidSingleAndMultiValuedAttributes() throws NamingException {
        Attribute emails = new BasicAttribute("mail");
        emails.add("an.work@example.org");
        emails.add("an.personal@example.org");

        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", "An Nguyen"),
            new BasicAttribute("description", "Engineer"),
            emails
        );

        var person = resolver.resolve(input);

        assertAll(
            () -> assertEquals("an", person.uid()),
            () -> assertEquals("An Nguyen", person.cn()),
            () -> assertEquals("Engineer", person.description()),
            () -> assertEquals(
                Set.of("an.work@example.org", "an.personal@example.org"),
                person.mail()
            )
        );
    }

    @Test
    void missingOptionalAttributesUseDocumentedDefaults()
            throws NamingException {
        var person = resolver.resolve(minimal());

        assertNull(person.description());
        assertEquals(Set.of(), person.mail());
    }

    @Test
    void missingRequiredUidIsRejected() {
        Attributes input = attrs(new BasicAttribute("cn", "An Nguyen"));

        IllegalStateException error = assertThrows(
            IllegalStateException.class, () -> resolver.resolve(input)
        );
        assertTrue(error.getMessage().contains("uid"));
    }

    @Test
    void presentButEmptyCnIsRejected() {
        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn") // Attribute with 0 values.
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void blankCnIsNotAcceptedAsValidData() {
        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", "   ")
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void binaryDataInStringFieldIsRejected() {
        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", new byte[] {1, 2, 3})
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void multiValuedUidIsRejectedInsteadOfTakingFirst() {
        Attribute uids = new BasicAttribute("uid");
        uids.add("an");
        uids.add("an2");
        Attributes input = attrs(
            uids,
            new BasicAttribute("cn", "An Nguyen")
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void invalidSecondEmailValueIsDetected() {
        Attribute emails = new BasicAttribute("mail");
        emails.add("an.work@example.org");
        emails.add(new byte[] {0x01, 0x02});
        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", "An Nguyen"),
            emails
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void attributePresentWithoutMailValuesIsRejected() {
        Attributes input = attrs(
            new BasicAttribute("uid", "an"),
            new BasicAttribute("cn", "An Nguyen"),
            new BasicAttribute("mail")
        );

        assertThrows(IllegalStateException.class,
            () -> resolver.resolve(input));
    }

    @Test
    void ignoresCaseOfLdapAttributeIdsInTestData()
            throws NamingException {
        Attributes input = attrs(
            new BasicAttribute("UID", "an"),
            new BasicAttribute("CN", "An Nguyen")
        );

        assertEquals("an", resolver.resolve(input).uid());
    }
}
~~~

These tests verify the **observable contract**: accepting valid data, applying defaults, and rejecting invalid data. The tests use `BasicAttributes(true)` to mimic LDAP's case-insensitive attribute identifiers. Because `BasicAttribute` is an in-memory JNDI object, it allows constructing unusual states; this is helpful for testing code resilience, yet **does not prove a real LDAP server will return those simulated data types**.

### Minimal Test Matrix

| Case | `uid` | `cn` | `mail` | Expected Outcome |
| --- | --- | --- | --- | --- |
| Valid | String | String | 2 Strings | Maps successfully |
| Missing optional | String | String | Absent | `mail = Set.of()` |
| Missing required | Absent | String | Absent | Error naming `uid` |
| Present but empty | String | No values | Absent | `cn` error |
| Whitespace string | String | `"  "` | Absent | `cn` error |
| Wrong type on required | String | `byte[]` | Absent | `cn` type error |
| Single-valued field with 2 values | 2 Strings | String | Absent | `uid` cardinality error |
| Wrong type on second element | String | String | String + `byte[]` | `mail` type error |
| `mail` present but empty | String | String | 0 values | Data error per contract |

## 6. Testing DirContextAdapter Accessors Independently

If the application implements `ContextMapper`, test accessors directly on `DirContextAdapter` to confirm `null` behavior before defaults are applied.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.ldap.LdapName;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class DirContextAdapterAccessorTest {

    @Test
    void missingAttributeReturnsNullAndExistsFalse() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put(new BasicAttribute("cn", "An Nguyen"));

        DirContextAdapter adapter = new DirContextAdapter(
            attrs, new LdapName("uid=an,ou=people")
        );

        assertNull(adapter.getStringAttribute("description"));
        assertNull(adapter.getStringAttributes("mail"));
        assertFalse(adapter.attributeExists("mail"));
        assertEquals("An Nguyen", adapter.getStringAttribute("cn"));
    }

    @Test
    void binaryValueMustBeReadAsObject() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        byte[] image = new byte[] {1, 2, 3};
        attrs.put(new BasicAttribute("jpegPhoto", image));

        DirContextAdapter adapter = new DirContextAdapter(
            attrs, new LdapName("uid=an,ou=people")
        );

        Object value = adapter.getObjectAttribute("jpegPhoto");
        assertInstanceOf(byte[].class, value);
        assertArrayEquals(image, (byte[]) value);
    }
}
~~~

To test a multi-valued attribute as well, create `BasicAttribute("mail")`, add two emails, pass it into the adapter, and compare `Set.of(adapter.getStringAttributes("mail"))` against the expected set (ensuring the array is non-`null`). Do not assert the first/last position of an email: **LDAP does not guarantee the ordering of multi-valued values**.

If `getStringAttribute("mail")` is used on a multi-valued attribute, only the **first value** is read. Unit tests should catch that wrong accessor usage — for example, by verifying that business logic receives both emails.

## 7. Connecting the Resolver to LdapTemplate

Once resolver unit tests pass, integrate the resolver into Spring LDAP's search/lookup flow:

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PersonDirectoryReader {

    private final LdapTemplate ldapTemplate;
    private final PersonAttributeResolver resolver =
        new PersonAttributeResolver();

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonAttributeResolver.DirectoryPerson> findPeople() {
        return ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            SearchControls.SUBTREE_SCOPE,
            new String[] {"uid", "cn", "description", "mail"},
            (AttributesMapper<PersonAttributeResolver.DirectoryPerson>)
                resolver::resolve
        );
    }
}
~~~

This example assumes `ContextSource` sets base DN `dc=example,dc=org`, making `"ou=people"` a relative search base. Request all attributes needed for mapping; if `uid` is omitted from `returningAttributes`, the resolver will see `uid` as missing **even when the server stores that attribute**.

When the mapper detects invalid data, the search call can fail instead of returning a list missing a few people. This is an intentional choice of **strict mapping** mode. If the UI needs to display both valid entries and failed entries, design a dedicated API recording **which entry failed, the error category, and completeness**; never simply swallow exceptions and return a `List` as if everything succeeded.

### Distinguishing Mapper Errors from LDAP Errors

| Error / Scenario | Belongs to Which Layer | Behavior to Verify |
| --- | --- | --- |
| Missing `uid` in `Attributes` | Resolver / data contract | Caught in unit tests with attribute context |
| `cn` is `byte[]` | Resolver / data type | Caught before constructing an invalid object |
| Entry DN does not exist during lookup | LDAP / JNDI | Handle `NameNotFoundException`; do not treat as missing attribute |
| Lacking permission to read `mail` | ACLs and LDAP layer | Verify permissions in integration tests; do not conclude mail is empty |
| `PartialResultException`, size/time limit | Search / limits | Do not report mapped data as complete results |
| TLS / connectivity error | Infrastructure | Never convert into default `null`/`Set.of()` |

## 8. Meaningful Integration Testing

Unit tests with `BasicAttributes` prove the resolver processes inputs according to rules. Integration tests must prove **the application retrieves real LDAP data properly**:

1. **Seed test entries** with valid `uid`, `cn`, and `sn`: one entry with `description`, one without `description`, and one with multiple `mail` values.
2. **Use the exact `ContextSource` configuration** (base DN, TLS, bind identity, search scope) and call `PersonDirectoryReader.findPeople()`.
3. **Verify valid data**: entry count, accurate identifiers, optional values, and full `mail` set; do not assert email ordering.
4. **Test restricting returned attributes**: remove `uid` from `returningAttributes` in a test query to observe the strict resolver reporting it missing.
5. **Test differing ACL permissions**: same entry queried with a bind account granted only partial read access; verify the mapper reports/flags missing data rather than concluding the attribute does not exist.
6. **Test diverse real-world data**: schemas, attribute subtypes/options, binary values, operational attributes, multi-valued attributes, and server-normalized formats.

**Limitations of unit tests:** `BasicAttributes` does not enforce schemas, ACLs, referrals, TLS, conversion rules, or pagination like an LDAP server. Therefore, never use in-memory tests to claim `jpegPhoto` is always `byte[]` across every provider or that a wrong-typed `cn` could be stored on the server.

For Active Directory, some large multi-valued attributes may be returned via **ranged retrieval**. A resolver can only validate the values **that were returned**. To verify the complete set, additional retrieval logic such as Spring LDAP's incremental retrieval mechanism is needed before applying set-comparison policies.

## 9. Mistakes to Avoid

| Error-Prone Pattern | Why It Is Problematic | Alternative |
| --- | --- | --- |
| `(String) attrs.get("cn").get()` | NPE when missing, fails when empty/wrong type | Check `null`, `size()`, and `instanceof` |
| `String.valueOf(attrs.get("cn").get())` | Can turn `byte[]` into `[B@...` string instead of failing | Check type and convert deliberately |
| `getStringAttribute("mail")` for multi-valued email | Reads only one value; drops other emails | Use `getStringAttributes` or iterate `Attribute` |
| `catch (Exception e) { return null; }` | Masks data, permission, and connection errors | Classify errors; apply defaults only for true optionals |
| Concluding missing `mail` means user has no email | ACLs/returning attributes may hide `mail` | Verify read conditions and source contract |
| Comparing emails by array index order | LDAP does not guarantee value ordering | Compare as a `Set` |
| Testing only valid data | Fails to cover breakage when schema/provider changes | Test matrix of missing, empty, wrong type, cardinality |
| Logging full raw `Attributes` on test failures | May leak personal data or sensitive info | Log field name, error category, sanitized DN, and correlation ID |

If you need to handle non-`String` types such as `jpegPhoto` (`byte[]`) or an attribute holding group member DNs, write a **specialized resolver** and test that exact data structure. Do not coerce every `Object` to a string and hope the data carries the same meaning. With ODM, `@Attribute` and Spring's `ConversionService` can assist conversions; custom converters also require tests for missing values, wrong types, and conversion errors.

## 10. Practice Exercise

Suppose `PersonAttributeResolver` receives four independent `Attributes` sets:

**A.** Has `uid="an"`, `cn="An Nguyen"`, no `description`, no `mail`.

**B.** Has `uid="an"`, `cn` is `byte[]{1,2}`, `mail` is a single `String`.

**C.** Has `uid="an"`, `cn="An Nguyen"`, `mail` contains `"a@example.org"` and `byte[]{3}`.

**D.** Has two `uid` values `"an"`, `"an2"`, `cn="An Nguyen"`.

Answer on your own before checking the answers:

1. Which set maps successfully? What are the resulting `description` and `mail` values?
2. Which sets are rejected due to **wrong type**? Which field must be reported?
3. Which set is rejected due to **wrong value count**?
4. If `mail` is absent from query results, what must you check before confirming the user genuinely has no email?
5. If one `mail` element is `byte[]`, should you use `String.valueOf(...)` to skip the error?

**Suggested answers:** A maps successfully with `description=null` and `mail=Set.of()`. B fails on the type of `cn`. C fails on the element type inside `mail`. D fails on the value count of `uid`. When `mail` is absent, check the requested attribute list, ACLs, server state, and data-return policy; never use `String.valueOf` to hide type errors.

## 11. Key Takeaways

- A resolver is where **raw LDAP data** turns into Java objects according to **required/optional rules, types, and cardinality**; in this lesson `PersonAttributeResolver` is custom application code.
- Use `BasicAttributes` and `BasicAttribute` to unit test **missing**, **empty**, **wrong-type**, and **multi-valued** cases without starting an LDAP server.
- `DirContextAdapter.getStringAttribute` is convenient but retrieves only **one value**; use multi-valued accessors and type checks whenever data is non-trivial.
- A missing attribute in a response **does not prove** the attribute is absent in the directory: check `returningAttributes`, ACLs, schema, provider, and query source.
- Unit tests guard mapping logic; integration tests against real LDAP guard **connection config, queries, permissions, mapping, and completeness**.
- Never swallow all exceptions into defaults, and never log sensitive LDAP data when diagnosing conversion errors.

### References

- [Spring LDAP — Simplifying Attribute Access and Manipulation with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP — AttributesMapper and ContextMapper](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/package-summary.html)
- [Spring LDAP — Object-Directory Mapping (ODM) and Converters](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Operational Attributes FAQ](https://docs.spring.io/spring-ldap/reference/faq.html)
- [Spring LDAP — Incremental Retrieval of Multi-Valued Attributes](https://docs.spring.io/spring-ldap/reference/utilities.html)
- [Java JNDI — Attributes, Attribute, BasicAttributes](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/directory/Attributes.html)
