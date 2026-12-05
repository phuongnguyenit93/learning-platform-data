# Handling Missing Attributes, Empty Values, and Mismatched Types

> **Chapter:** Result Mapping  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services from Java through `LdapRepository`, `LdapTemplate`, and the hierarchical entry mapping model.

Results returned from LDAP do not always contain all the attributes that Java code expects. An entry may not declare `mail`, the bind account might not be permitted to read a field, the query may request only a few attributes, or data from the directory may have a different representation than the program assumes. A single cast like `(String) attrs.get("mail").get()` can trigger a `NullPointerException`, `ClassCastException`, or an error when an attribute has no elements.

In Spring Data LDAP, handling input data reliably starts with three questions:

1. **Was the attribute returned?** Not finding it in `Attributes` is not enough to conclude the entry does not store it.
2. **Is the value valid under the business contract?** `""`, `"   "`, a single element, or multiple elements can carry different meanings.
3. **Does the Java data type match?** JNDI may provide `String` or `byte[]`; LDAP values with numeric, date, or DN syntax do not automatically become `Integer`, `Instant`, or `Name`.

This lesson walks through classifying these cases, writing a safe `AttributesMapper`, testing with simulated JNDI and a real directory, and drawing the boundary between queried data and data allowed to be written back to LDAP.

## 1. Context: an entry has multiple kinds of attributes

Suppose an HR system stores entries using the `inetOrgPerson` schema:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
mail: lan@example.org
telephoneNumber: +84 28 1234 5678
telephoneNumber: +84 90 111 2222
~~~

In an `inetOrgPerson` entry, `cn` and `sn` are required attributes inherited from `person`. By contrast, `mail` and `telephoneNumber` are examples of optional attributes permitted by the schema. A user may have no email or multiple phone numbers.

When results are converted to Java, the application must define:

| Attribute | Example Java contract | Recommended handling |
|---|---|---|
| `uid` | A non-empty string, used as a business lookup key | Check presence, string type, and cardinality per contract |
| `cn` | A single display name in this DTO | Validate data; note that LDAP may allow multiple values |
| `sn` | Required by the entry schema | When mapping a full entity, validate it or let the server enforce schema |
| `mail` | May not be returned | Represent optional state; do not fabricate a value |
| `telephoneNumber` | May have multiple values | Read all elements, not just `get()` |
| `jpegPhoto` | Binary (if the entry/schema includes this attribute) | Keep as bytes; do not cast to `String` |

**Note:** choosing "only one `cn`" or "only one `uid`" in the DTO is an **illustrative application rule**, not a claim that every directory defines them as single-valued. If the directory has multiple schema-allowed values, the application must design an explicit policy rather than taking the first element in arbitrary order.

## 2. Five states that must not be conflated

At the application layer, there are at least five states to consider:

| State | Example when reading with JNDI | What can be concluded? |
|---|---|---|
| **Attribute absent from result** | `attrs.get("mail") == null` | Not in the returned payload; does not prove the entry lacks it |
| **Attribute exists with zero elements** | `attrs.get("mail").size() == 0` | Can occur in test-built `BasicAttributes`; does not represent a standard server entry |
| **Zero-length string present** | `attr.get()` returns `""` | An empty string at the Java layer; validity in LDAP depends on syntax/schema/server |
| **Whitespace-only string present** | `"   "` | Non-empty by length, yet likely meaningless for a business field |
| **Value of the wrong type** | Returns `byte[]` while mapper expects `String` | Recognize binary data or report type error instead of coercing arbitrarily |

Another critical case: **the attribute was not requested in the search**. If the query restricts `attributes("uid", "cn")`, then `mail` being absent is expected, even when the server stores an email and the bind account has read permission.

For attributes hidden by ACLs, the field may also be missing from results. Therefore:

> **"Absent from results" differs from "definitely does not exist on the entry".** Only after controlling projection, access permissions, and search contract does the mapper have enough context to decide how to handle an absent field.

### Distinguishing LDAP and Java

In Java, `null` is the state of an object reference. LDAP does not treat a Java `null` as an attribute value. An LDAP attribute stores values according to its syntax; how a tool or JNDI represents "no value" does not mean the server stores a `null` value.

Moreover, an LDAP attribute is typically a **set of values**; you should not rely on the listing order of a multi-valued attribute to determine a "primary value" without a separate business convention or data structure.

## 3. Data flow from LDAP search to Java object

~~~mermaid
flowchart TD
    A["LdapTemplate.search(...)"] --> B["LDAP SearchRequest<br/>base, scope, filter, attributes"]
    B --> C["Directory server<br/>schema, ACL, results"]
    C --> D["JNDI Attributes"]
    D --> E{"Check attributes and values"}
    E -->|Required but missing| F["Report mapping / data error"]
    E -->|Optional and absent| G["Optional.empty / default policy"]
    E -->|Wrong type / wrong cardinality| H["Report clear error"]
    E -->|Valid| I["Java DTO or entity"]
    G --> I
~~~

There are two common mapping choices:

- **`AttributesMapper<T>`:** receives a `javax.naming.directory.Attributes`, well suited for constructing DTOs from a requested set of attributes.
- **ODM with `@Entry`:** Spring LDAP converts entries into Java entities using annotations; suited for repositories and CRUD operations, though still subject to actual schema and data type constraints.

For explicitly handling null, blank, and type-mismatch cases, `AttributesMapper` lets you apply field-specific policies without forcing every query to fetch and map the full entity.

## 4. JNDI APIs to know: Attributes and Attribute

Spring LDAP uses Java's JNDI types:

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
~~~

Key methods:

| API | Purpose | Risk to avoid |
|---|---|---|
| `attrs.get("mail")` | Retrieve attribute by name | May return `null` |
| `attr.size()` | Count contained elements | `0` does not allow safely calling `get()` |
| `attr.get()` | Retrieve one value | Does not replace reading all values and may throw |
| `attr.getAll()` | Access all values | Must iterate and close `NamingEnumeration` |
| `attr.getID()` | Attribute name returned by JNDI | Do not use this name to guess the Java type |
| `attrs.getAll()` | Iterate over result attributes | Use when processing dynamic attribute sets |

Example of **error-prone** code:

~~~java
String mail = (String) attrs.get("mail").get();
~~~

Failure modes can occur even when the LDAP server is healthy:

1. `attrs.get("mail")` returns `null` -> calling `get()` throws `NullPointerException`.
2. Mapper is tested with a `BasicAttribute` containing zero elements -> calling `get()` fails.
3. Returned value is `byte[]` -> casting directly to `String` throws `ClassCastException`.
4. Attribute has multiple values -> `get()` picks only one element, potentially dropping data.

To avoid these bugs, a mapper should clearly branch through **absence -> cardinality -> type -> business value**.

## 5. Designing the mapping contract before writing code

Suppose a user lookup feature only needs four fields:

~~~java
import java.util.List;
import java.util.Optional;

public record PersonSummary(
        String uid,
        String commonName,
        Optional<String> email,
        List<String> telephoneNumbers) {
}
~~~

This is a **read-only** DTO. The example's contract:

- `uid` and `commonName` must have exactly **one non-blank string value** in the returned data.
- `email` is `Optional<String>`; when the attribute is absent, represent it as `Optional.empty()`.
- `telephoneNumbers` is a list; if the attribute is absent, return an empty list, and if present, validate every value.
- If an attribute has the wrong type or violates the cardinality contract, the mapper **throws an error** instead of silently fixing it.

Using `Optional` in a DTO forces callers to account for missing data; it is not necessary to use `Optional` as a field in every ODM entity or as the return type of every Java getter. That choice depends on the mapping framework and application model.

**What to align with business requirements:** should an `email` with `""` or `"   "` be treated as "not provided" or rejected as an error? This lesson chooses to **normalize blank strings to `Optional.empty()` for the optional email field**. For required `uid` and `commonName`, blanks are rejected. This is an example policy, not a universal rule for all LDAP attributes.

## 6. Writing an AttributesMapper with explicit data validation

The mapper class below does not require directory access for unit testing; it simply receives an `Attributes` object supplied by JNDI.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;

public final class PersonSummaryMapper
        implements AttributesMapper<PersonSummary> {

    @Override
    public PersonSummary mapFromAttributes(Attributes attrs)
            throws NamingException {

        String uid = requiredOneText(attrs, "uid");
        String cn = requiredOneText(attrs, "cn");
        Optional<String> email = optionalOneText(attrs, "mail");
        List<String> phones = allTexts(attrs, "telephoneNumber");

        return new PersonSummary(uid, cn, email, phones);
    }

    private static String requiredOneText(
            Attributes attrs, String name) throws NamingException {

        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            throw new IllegalStateException(
                    "Missing required LDAP attribute: " + name);
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                    "Expected exactly one LDAP value for: " + name);
        }

        String value = asString(attribute.get(), name);
        if (value.isBlank()) {
            throw new IllegalStateException(
                    "Blank required LDAP attribute: " + name);
        }
        return value;
    }

    private static Optional<String> optionalOneText(
            Attributes attrs, String name) throws NamingException {

        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return Optional.empty();
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                    "Expected at most one LDAP value for: " + name);
        }

        String value = asString(attribute.get(), name);
        return value.isBlank()
                ? Optional.empty()
                : Optional.of(value);
    }

    private static List<String> allTexts(
            Attributes attrs, String name) throws NamingException {

        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return List.of();
        }

        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attribute.getAll();

        try {
            while (values.hasMore()) {
                String value = asString(values.next(), name);
                if (value.isBlank()) {
                    throw new IllegalStateException(
                            "Blank value in LDAP attribute: " + name);
                }
                result.add(value);
            }
        } finally {
            values.close();
        }

        return List.copyOf(result);
    }

    private static String asString(Object raw, String name) {
        if (raw instanceof String text) {
            return text;
        }
        String actualType = raw == null
                ? "null"
                : raw.getClass().getSimpleName();

        throw new IllegalStateException(
                "Expected LDAP String for " + name
                        + ", got " + actualType);
    }
}
~~~

### Why does the mapper validate in that order?

**Step 1 — check attribute presence:** `attrs.get(name) == null` may indicate an attribute omitted from the projection; `get()` cannot be called.

**Step 2 — check value count:** an attribute with multiple values requires a `List`/`Set` model or an explicit policy. Calling `get()` unchecked can lose data, especially since LDAP does not guarantee ordering.

**Step 3 — check type:** the mapper does not call `raw.toString()` to "fix" a type mismatch, because `byte[].toString()` only produces a type descriptor and hash code, not binary content.

**Step 4 — apply blank rules:** `String.isBlank()` catches both empty strings and Unicode whitespace-only strings. For values where whitespace is valid content, do not apply this rule mechanically.

**Step 5 — return an immutable DTO:** `List.copyOf(...)` prevents callers from accidentally mutating the result set. If the application needs ordering, understand whether the directory guarantees value order; do not infer business priority from multi-valued LDAP results.

**Example scope note:** the code uses `record`, `instanceof` pattern matching, and `String.isBlank()` in modern Java (Java 17+). If the project runs an older Java version, replace these with a DTO class and compatible checks.

## 7. Connecting the mapper to LdapTemplate.search

A Spring LDAP query can request only the attributes actually used by the DTO:

~~~java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonLookupService {

    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                new PersonSummaryMapper());
    }
}
~~~

In this example:

- `.base("ou=people")` is a **relative** search base when `ContextSource` already configures a base DN, such as `dc=example,dc=org`.
- `.attributes(...)` is an intentional projection. Since the mapper uses four fields, the query requests all four.
- `.where(...).and(...).is(uid)` constructs the filter via the API, avoiding raw string concatenation from arbitrary input.
- `PersonSummaryMapper` only processes entries that matched the filter; the mapper itself does not control the search base, ACLs, or schema.

If the system changes to request only `attributes("uid", "cn")` while keeping the same mapper, `email=Optional.empty()` will appear because of the **projection**, not because the user has no email. When absence must indicate actual missing data, the application must control both projection and read permissions, or design a clearer "not available/not provided" indicator.

**An important characteristic:** `AttributesMapper` receives attributes and does not automatically carry the entry's DN into the DTO. When the DN is needed for persistence or identity checks, use `ContextMapper<T>`/`DirContextOperations` or an appropriate ODM mapping rather than deriving the DN from `uid`.

## 8. Missing attribute: absent on entry, denied by ACL, or not requested?

Three different causes produce the exact same symptom `attrs.get("mail") == null`:

~~~text
A. The entry actually does not have mail.
B. The entry has mail, but SearchRequest did not request mail.
C. The entry has mail, but the bind account is not allowed to read mail.
~~~

The mapper layer only observes **the returned result**. It cannot distinguish between A, B, and C without additional context.

### Handling models by use case

| Feature | How to handle a missing attribute |
|---|---|
| Employee directory listing that hides emails | Do not request `mail` and do not map that field |
| Detailed profile allowing optional email | Request `mail`, use `Optional` or a nullable DTO per contract |
| Data sync needing to distinguish absent vs. unreadable | Use an appropriate service account/permissions; track projection and data source |
| Computation requiring an identifier | Fail when `uid` is absent from a required result |
| Partial entry update | Never treat a missing attribute in a read DTO as a command to delete it on the server |

If a business workflow requires `mail`, you can switch the policy to `requiredOneText(attrs, "mail")` after verifying schema and permissions. However, not every `inetOrgPerson` is required to have an email, so that policy is a **business constraint**, not a MUST requirement of the object class.

### Representing an "unknown" state separately when needed

For audit or synchronization systems, `Optional.empty()` is not enough to distinguish "confirmed absent" from "not returned". In those cases, you can use a three-state result such as `Present(value)`, `AbsentConfirmed`, and `UnknownNotFetched`, only assigning `AbsentConfirmed` when backed by reliable context: the projection requested the field, the account has permission, and the server policy is clear.

This is a proposed domain model; JNDI does not distinguish all three states using `attrs.get(name)` alone.

## 9. Empty strings and whitespace: no single policy fits all fields

In Java:

~~~java
"".isEmpty();       // true
"".isBlank();       // true
"   ".isEmpty();    // false
"   ".isBlank();    // true
"Lan".isBlank();    // false
~~~

A `""` value differs from "attribute absent from results". In LDAP, attributes and values must conform to syntax and schema rules; not every attribute type allows zero-length strings. Some directories reject Add/Modify operations if an empty value is invalid. `BasicAttributes` in a unit test can hold values that a production server would refuse.

Example rules tailored by purpose:

| Attribute / data | When blank | Rationale |
|---|---|---|
| `uid` used as a business identifier | Throw error | Never use a meaningless identifier for queries or updates |
| Required display `cn` | Throw error or apply approved fallback policy | Avoid showing a blank "name" as valid data |
| Optional `mail` in a display DTO | Can normalize to not provided | Avoid displaying whitespace-only emails |
| `telephoneNumber` | Per business rules: reject or filter via audited cleanup | Do not silently drop data during sync |
| `description` | Blank may be treated as user-supplied content | Whitespace may matter for UX; define an explicit policy |
| Binary attributes | **Do not apply `isBlank()`** | Binary data has different size/format rules |

Calling `trim()`/`strip()` on every field is not a safe default either. For identifiers, DNs, passwords, or byte-exact values, automatic normalization can alter meaning and break matching. Normalize only when explicitly defined by contract.

## 10. Mismatched types: String, byte[], and domain types

LDAP describes values by **attribute syntax**. At the Java JNDI layer, returned objects are most commonly `String` or `byte[]` depending on the attribute type, provider configuration, and data encoding.

Dangerous assumptions:

~~~java
String photo = (String) attrs.get("jpegPhoto").get(); // May have wrong type
Integer number = (Integer) attrs.get("uidNumber").get(); // Usually wrong
String value = attrs.get("jpegPhoto").get().toString();  // Does not decode bytes
~~~

Important practical distinctions:

- `jpegPhoto` is usually binary data and should be handled as `byte[]`.
- `uidNumber` in the POSIX schema represents a number, yet JNDI LDAP typically returns it as a **character string**, not an `Integer`. Moreover, `uidNumber` does not belong to `inetOrgPerson` by default; the directory must include the appropriate schema/objectClass.
- Time attributes such as `createTimestamp` are usually returned in LDAP **Generalized Time** format, not `java.time.Instant`. It can also be an operational attribute requiring explicit request and read permissions.
- Attributes holding DNs may be returned as DN strings; to manipulate DN structure, use the `LdapName` parser API with validation policies.

### Example reading a binary attribute

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class BinaryAttributes {

    public static byte[] optionalPhoto(Attributes attrs)
            throws NamingException {

        Attribute attribute = attrs.get("jpegPhoto");
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new IllegalStateException(
                    "Unexpected jpegPhoto value count");
        }

        Object raw = attribute.get();
        if (!(raw instanceof byte[] bytes)) {
            throw new IllegalStateException(
                    "jpegPhoto must be returned as byte[]");
        }

        // Return a copy so we do not expose the provider's mutable array.
        return bytes.clone();
    }
}
~~~

If the provider returns the attribute as something other than `byte[]`, check the JNDI configuration and how the provider specifies binary attributes rather than calling `toString()`. Only decode bytes into text when the schema/encoding explicitly defines the data as text.

In production DTOs, you may choose `Optional<byte[]>` or an immutable wrapper for photos, keeping in mind that `byte[]` itself is mutable and should be defensively copied across boundaries.

### Example parsing an LDAP string into a numeric type

If a valid entry has `uidNumber` under the POSIX schema, the application can parse a single string value into a number:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public static int requiredUidNumber(Attributes attrs)
        throws NamingException {

    Attribute attribute = attrs.get("uidNumber");
    if (attribute == null || attribute.size() != 1) {
        throw new IllegalStateException(
                "uidNumber must have one value");
    }

    Object raw = attribute.get();
    if (!(raw instanceof String text)) {
        throw new IllegalStateException(
                "uidNumber must be returned as String");
    }

    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        throw new IllegalStateException(
                "Invalid uidNumber syntax", ex);
    }
}
~~~

This is an **illustrative method** inside an application utility class, not a standalone Java file with an enclosing class. When implementing it, determine appropriate numeric bounds and `int`/`long` types for actual data; do not assume every numeric LDAP value fits in an `int`.

## 11. Multi-valued data: do not call get() and ignore the rest

LDAP has multi-valued attributes such as `telephoneNumber`, `member`, or `objectClass`. The snippet:

~~~java
String phone = (String) attrs.get("telephoneNumber").get();
~~~

retrieves only **one** value. With two phone numbers in the example LDIF, the application would drop the other number if it maps into a single `String` field.

Instead, use `getAll()`, validate each element, and choose an appropriate collection:

- `List<String>` if a list presentation is needed, while **never relying on server return order** as priority order.
- `Set<String>` if the contract treats values as an unordered set and deduplication is desired in Java.
- An object with explicit metadata if business logic genuinely distinguishes "primary" and "secondary" numbers; that metadata must come from another data model or convention, not from the `get()` position.

`member` of `groupOfNames` holds member DNs and can have multiple values. Each value should be parsed/validated if the application processes DNs, accounting for cases where a member entry has been renamed or moved.

### Empty values inside a collection

If JNDI returns a `""` element inside a multi-valued attribute, make an explicit choice: fail, skip with auditing, or preserve. The mapper in Section 6 chooses to **fail** on `telephoneNumber` to avoid silently dropping data.

If `Attribute.size() == 0`, the mapper returns an empty list. This is a defensive Java-layer branch, not a statement that an LDAP server permits storing attributes with zero values.

## 12. Mapping with @Entry and repositories: watch out for unloaded data

Spring Data LDAP supports object-directory mapping via annotations:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    // Constructor and getters/setters depend on the application model.
}
~~~

A repository can query by Java properties:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

Key points to remember:

1. `@Attribute(name = "mail")` maps the Java field to the LDAP attribute; it **does not** guarantee that the attribute exists or that the bind user is allowed to read it.
2. A Java `String` field is not suitable for every attribute: binary, multi-valued, and converted types may require different Java types.
3. Having `@Entry` on an entity and compiling cleanly **does not** prove the server schema accepts all attributes or object classes.
4. If the library cannot convert a value to the field type, mapping may throw an exception. Design matching field types and test with real entries.
5. An entity used for **writing back to LDAP** must be handled carefully when some fields were not loaded. Never assume a `null` Java field means deleting the attribute on the server.

### Why should read DTOs and write entities be separated when needed?

A search screen might only fetch `uid` and `cn`. If a result missing `mail` is mapped into a full entity, its name is edited, and `repository.save(...)` is called, the program risks treating **unloaded** data as data **to be deleted** or overwritten, depending on the library version's update and mapping behavior.

Do not rely on assumptions like "null fields are always ignored" or "null fields always delete the attribute" without verifying the actual API behavior. For partial updates:

- Load the full allowed entry and explicitly update the target business attributes, or
- Use `LdapTemplate.modifyAttributes(...)` with intentional modification items,
- And explicitly test that **unmentioned attributes remain intact**.

Distinguish three meanings in write APIs: **unchanged**, **delete attribute**, and **assign new value**. A DTO with only `null` usually cannot express all three states cleanly.

## 13. Unit test suite with BasicAttributes

JNDI provides `BasicAttributes` and `BasicAttribute` to construct mapper inputs without an LDAP server. This lets you test null, blank, wrong-type, and multi-valued branches.

~~~java
import java.util.List;
import java.util.Optional;

import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PersonSummaryMapperTest {

    private final PersonSummaryMapper mapper =
            new PersonSummaryMapper();

    private Attributes validAttributes() {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Tran Thi Lan");
        return attrs;
    }

    @Test
    void missingOptionalMailBecomesEmptyOptional()
            throws NamingException {

        PersonSummary person = mapper.mapFromAttributes(
                validAttributes());

        assertEquals(Optional.empty(), person.email());
        assertEquals(List.of(), person.telephoneNumbers());
    }

    @Test
    void blankOptionalMailFollowsDeclaredPolicy()
            throws NamingException {

        Attributes attrs = validAttributes();
        attrs.put("mail", "   ");

        assertEquals(
                Optional.empty(),
                mapper.mapFromAttributes(attrs).email());
    }

    @Test
    void missingRequiredUidIsRejected() {
        Attributes attrs = validAttributes();
        attrs.remove("uid");

        assertThrows(
                IllegalStateException.class,
                () -> mapper.mapFromAttributes(attrs));
    }

    @Test
    void wrongJavaTypeIsRejected() {
        Attributes attrs = validAttributes();
        attrs.put("cn", new byte[] { 1, 2, 3 });

        assertThrows(
                IllegalStateException.class,
                () -> mapper.mapFromAttributes(attrs));
    }

    @Test
    void allTelephoneNumbersArePreserved()
            throws NamingException {

        Attributes attrs = validAttributes();
        BasicAttribute phones =
                new BasicAttribute("telephoneNumber");
        phones.add("+84 28 1234 5678");
        phones.add("+84 90 111 2222");
        attrs.put(phones);

        PersonSummary person = mapper.mapFromAttributes(attrs);

        assertEquals(
                2,
                person.telephoneNumbers().size());
    }

    @Test
    void multipleValuesForSingleValueContractAreRejected() {
        Attributes attrs = validAttributes();
        BasicAttribute ids = new BasicAttribute("uid");
        ids.add("lan");
        ids.add("lan2");
        attrs.put(ids);

        assertThrows(
                IllegalStateException.class,
                () -> mapper.mapFromAttributes(attrs));
    }
}
~~~

`BasicAttributes(true)` creates an attribute set with case-insensitive names, accurately simulating how many directories match attribute IDs. This tests Java logic; it **does not** prove the server accepts entries, enforces schemas, or returns the exact same types across all providers.

Another worthwhile test is an attribute that exists with `size() == 0`:

~~~java
Attributes attrs = new BasicAttributes(true);
attrs.put("uid", "lan");
attrs.put("cn", "Tran Thi Lan");
attrs.put(new BasicAttribute("mail")); // No elements.

PersonSummary person = new PersonSummaryMapper()
        .mapFromAttributes(attrs);
// email: Optional.empty() per mapper policy.
~~~

This case verifies the mapper's defensive handling against test-constructed Java objects. Do not infer that an LDAP server stores a `mail` attribute with zero values this way.

## 14. Integration testing with a real directory and schema

Unit tests only verify the mapping method. To validate actual behavior, use a **test LDAP directory** whose schema, ACLs, and OU structure mirror deployment.

### Key test scenarios

| Scenario | Test LDAP setup | Expected outcome |
|---|---|---|
| Missing optional attribute | Valid `inetOrgPerson` entry without `mail` | Mapper succeeds, email is not provided |
| Missing MUST attribute | Attempt to add `inetOrgPerson` without `sn` | Server rejects per schema if schema checking is enabled |
| Read-only projection | Search requesting only `uid` and `cn` | `mail` does not appear even if stored on the entry |
| Restricted read access | Bind account lacks read permission for an attribute | Result depends on ACL; test does not wrongly conclude "non-existent" |
| Multi-valued attribute | Entry with two `telephoneNumber` values | Mapper collects all elements, independent of order |
| Binary value | Entry with valid `jpegPhoto` and provider returning bytes | Handled as `byte[]` instead of string cast |
| Invalid syntax | Attempt to write a value violating attribute syntax | Server rejects per schema/syntax rules |
| Numeric/time types | Entry with attributes matching schema | Mapper parses server-returned format accurately |
| Partial update | Load DTO projection, then update another field via designed workflow | Unloaded attributes are not accidentally deleted |
| Switching bind permissions | Re-read same entry with accounts of different privileges | Confirm differences are permission-driven, not data bugs |

### Recommended workflow

1. Create base DN `dc=example,dc=org` and `ou=people` in the test directory.
2. Load `inetOrgPerson` entries with `cn`/`sn`; add variants with/without `mail` and with two phone numbers.
3. Run `LdapTemplate.search(...)` using the projection from Section 7.
4. Verify the mapper returns DTOs matching the contract, checking missing fields and collections.
5. Query the same entry with a different projection, noting which information was not requested.
6. Bind with a restricted account; never use an admin account to infer what a service account can read.
7. Test schema errors using test data—never test invalid writes against a production directory.
8. For binary and date fields, verify the exact types/encodings returned by JNDI on the actual provider.
9. Clean up fixtures so tests remain repeatable and independent.

### Catching errors where they actually occur

If the LDAP server **rejects an Add/Modify** for invalid attribute syntax, that is a server-side input/schema error—the mapper may not have run at all. If the LDAP search succeeds but the mapper receives an unexpected type or fewer values than expected, that is a data/mapping issue at the application layer. Clearly separate these two categories in logs and tests.

## 15. Common errors and handling strategies

| Symptom | Likely cause | Resolution |
|---|---|---|
| `NullPointerException` when reading `mail` | `attrs.get("mail") == null` | Check attribute existence before calling `get()` |
| `ClassCastException` | Casting `byte[]` to `String` | Check type and use an appropriate mapper |
| Email missing despite existing in directory | Projection omits `mail` or ACL hides it | Check `attributes(...)` and bind permissions |
| Only one of several phone numbers returned | Calling `get()` on a multi-valued attribute | Use `getAll()` and a collection |
| `NoSuchElementException`/value read error | Attribute has zero elements | Check `size()` |
| `NumberFormatException` | Assuming LDAP value is valid for target Java numeric type | Parse safely and validate range/syntax |
| Date parsing failure | `Generalized Time` is not standard ISO-8601 | Use a formatter/parser matching actual syntax |
| `objectClassViolation (65)` on Add | Missing MUST attribute or disallowed attribute | Check objectClass and schema inheritance |
| `invalidAttributeSyntax (21)` | Value violates attribute syntax | Inspect attributeTypes and valid formats |
| Data lost after save | Saving entity with unloaded fields or misinterpreting null | Design explicit patch/update logic and test preservation of other attributes |
| Errors hidden by default values | Mapper substitutes `""`/`0` for invalid required data | Fail loudly on required fields; apply defaults only per contract |
| Logs expose personal data | Printing full `Attributes`/binary values on error | Log only field names and error types; restrict sensitive data |

Do not "fix" every situation with `try/catch (Exception) { return null; }`. That erases traces of schema, mapping, or configuration errors, leaving callers unable to distinguish valid empty data from system failures.

### Choosing a strategy per error category

- **Missing or blank required attribute:** throw a dedicated exception for the service layer to handle, or return a validation result containing field name and error code.
- **Absent optional attribute:** explicitly represent the optional state per the API contract; never fabricate data.
- **Mismatched Java type:** abort mapping or apply a defined converter; never force conversion with `toString()`.
- **Invalid server syntax:** inspect schema/encoding; do not disable schema validation to bypass errors.
- **Result lacking read permission:** check ACLs and projections; do not automatically assume the entry does not exist.

## 16. Security when mapping LDAP results

Mapping data is not solely about exception handling. A mapper can inadvertently leak information if it returns overly broad attributes or logs entire entries.

Principles to apply:

1. **Request only necessary attributes.** Use an `attributes("uid", "cn", ...)` projection matching the DTO; never request `userPassword` or unused sensitive attributes.
2. **Restrict search base and scope.** A correct mapper paired with an overly broad query can still expose data from unauthorized tenants/OUs.
3. **Use safe filter APIs.** `LdapQueryBuilder` escapes filter values; DNs must be built via DN APIs rather than direct input concatenation.
4. **Enforce ACLs at the directory.** Ignoring a field in Java application code is no substitute for access restrictions on the server.
5. **Never print raw `Attributes` or `byte[]`.** On errors, log only the error type, attribute name, and an appropriate trace ID; omit emails, photos, passwords, and unnecessary personal DNs.
6. **Keep connections protected.** Use LDAPS or StartTLS with certificate verification; protect service account credentials.
7. **Distinguish hidden data from non-existent data.** A value hidden by an ACL must never be used to make ungrounded authorization decisions.
8. **Limit binary and collection sizes.** When processing large photos or certificates, enforce business caps and avoid unbounded memory allocations from external data.
9. **Be careful with data sent to logs/UIs.** LDAP values are still untrusted external input: escape them appropriately for HTML, JSON, DN, or filter contexts when passed to another surface.

**Specifically:** never take a missing `mail` field and assign a default like `admin@example.org` to let the system proceed with granting permissions. The true semantics of "missing data" must be preserved in security decisions.

## 17. Practice exercise

**Scenario:** a Spring Data LDAP application exposes `GET /people?uid=...`. The DTO returns `uid`, `cn`, `mail`, and phone numbers. The directory contains `inetOrgPerson` entries; some employees lack `mail`, while some have two phone numbers.

Complete the following steps:

1. Create an LDAP entity/test fixture with `uid=lan`, `cn=Tran Thi Lan`, `sn=Tran`, and two `telephoneNumber` values.
2. Write `PersonSummary` and `PersonSummaryMapper`, specifying required and optional fields.
3. Use `LdapTemplate.search(...)` with search base `ou=people`, a `uid` filter via the builder, and a projection covering all four DTO attributes.
4. Construct `BasicAttributes` without `mail`; verify `Optional.empty()`.
5. Create a `BasicAttribute("mail")` with zero elements, then add `""`/`"   "` values; compare the handling branches.
6. Remove `uid`; confirm the mapper throws a required-field error.
7. Replace `cn` with a `byte[]` in a unit test; verify type-mismatch errors are not hidden.
8. Add two `telephoneNumber` values; check that both are captured, independent of order.
9. Test a binary entry containing `jpegPhoto`; ensure the application receives bytes and never calls `toString()` to turn an image into text.
10. Create an entry in the test LDAP directory that conforms to the schema but lacks `mail`; confirm the outcome differs from intentionally omitting `mail` in the projection.
11. Write an intentional `mail` update; confirm `telephoneNumber` and unmentioned attributes remain intact.
12. Evaluate the case where an account has `mail` hidden by ACLs: should the API return "no email" or "not provided", and does the contract need adjustment?

**Completion criteria:** learners can handle missing attributes, zero-element Java objects, blanks, wrong types, multi-valued attributes, and binary data; understand how projections/ACLs affect results; and avoid losing data during partial updates.

## 18. Summary and references

**In Spring Data LDAP, search results are attribute sets selectively returned by the LDAP server.** Not seeing an attribute in `Attributes` is insufficient to conclude the entry does not store it. A solid `AttributesMapper` must define explicit rules for required, optional, blank string, mismatched type, and multi-valued attributes; when using ODM entities for writes, distinguish **not loaded**, **unchanged**, and **deleted**.

A useful validation sequence is:

~~~text
Is the attribute returned?
  -> How many values are there?
     -> Does the Java type match?
        -> Does the value satisfy business rules?
           -> Return DTO / report clear error
~~~

References:

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `AttributesMapper`, `ContextMapper`, searching and result handling.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `@Entry`, `@Attribute`, and repositories.
- [Java SE — javax.naming.directory.Attributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attributes.html): looking up and iterating attributes in JNDI.
- [Java SE — javax.naming.directory.Attribute](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html): `size()`, `get()`, `getAll()`, and returned data types.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, SearchResultEntry, and attribute values.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): objectClass, MUST/MAY, and attribute types.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): syntax and representation of attribute values.
