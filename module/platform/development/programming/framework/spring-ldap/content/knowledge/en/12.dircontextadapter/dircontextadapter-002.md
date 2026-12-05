# getStringAttribute and Reading Single Values with DirContextAdapter

When an LDAP entry is found, a Java application often needs to convert attributes such as `uid`, `cn`, and `mail` into `String` fields on a DTO. Spring LDAP provides `DirContextAdapter` and the `DirContextOperations` interface to reduce direct work with JNDI `Attributes`. One of the most convenient methods is **`getStringAttribute("attributeName")`**.

However, reading a string **does not mean** that the attribute necessarily has only one value, nor that every entry must return that attribute. LDAP allows multi-valued attributes, enforces schemas and ACLs, and individual search requests may restrict the list of returned attributes. This lesson helps you use `getStringAttribute` within its proper scope, avoiding data loss or `null` errors during mapping.

This lesson belongs to the **DirContextAdapter** chapter of SPRING_LDAP. We will go from entry structure and reading via `LdapTemplate.lookupContext(...)` and `ContextMapper` to handling single-valued, multi-valued, missing values, DNs, and safe testing. The rules on schemas, filters, authentication, and query limits also apply when an application uses `LdapClient` or ODM.

## 1. Context: An LDAP Entry Is Not a Fixed-Field Java Bean

Suppose the LDAP server has the tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=chi
└── ou=groups
    └── cn=developers
~~~

An employee entry can be represented in LDIF as:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
displayName: Nguyễn Văn An
mail: an@example.org
telephoneNumber: +84 28 1234 5678
~~~

Components to distinguish:

| Component | Example | Meaning |
| --- | --- | --- |
| **DN** | `uid=an,ou=people,dc=example,dc=org` | Name locating the entry in the tree |
| **RDN** | `uid=an` | Name component distinguishing the entry from siblings under the same parent |
| **Attribute name** | `cn`, `mail` | Attribute type defined by the schema |
| **Attribute value** | `Nguyen Van An` | Attribute value, which may be single-valued or multi-valued |
| **objectClass** | `inetOrgPerson`, `person` | Defines required/allowed attributes |

In common standard schemas, `person` requires `cn` and `sn`; `inetOrgPerson` inherits this constraint. Yet an attribute being **MUST** does not guarantee the application will always see it in every search result: ACLs or the requested attribute list may restrict the response.

An attribute like `mail` may be absent. Attributes such as `objectClass` and `member` often have **multiple values**. Never assume an LDAP structure always resembles a SQL record where each column holds only one string.

## 2. What Roles Do `DirContextAdapter` and `DirContextOperations` Play?

JNDI represents an entry's attribute set via `javax.naming.directory.Attributes` and each attribute via `Attribute`. For instance, when working with raw JNDI, code might have to query a `DirContext`, check `Attributes.get(...)`, and then extract and cast the value.

Spring LDAP adds an abstraction layer:

- **`DirContextOperations`**: interface providing convenient operations to read/modify attributes and access entry context information.
- **`DirContextAdapter`**: a common implementation of this interface. It can be instantiated to prepare entry data or supplied by Spring LDAP when mapping read results.
- **`LdapTemplate`**: obtains a context from `ContextSource`, invokes LDAP operations, and passes result data to the adapter/mapper.
- **`ContextMapper<T>`**: converts an entry context into a DTO when both attributes and DN information are needed.

~~~mermaid
flowchart TD
    A["Java Service"] --> B["LdapTemplate"]
    B --> C["ContextSource / JNDI"]
    C --> D[("LDAP server")]
    D --> E["Entry + Attributes"]
    E --> F["DirContextAdapter / DirContextOperations"]
    F --> G["getStringAttribute"]
    F --> H["getStringAttributes"]
    F --> I["getDn"]
    G --> J["DTO / business logic"]
    H --> J
    I --> J
~~~

The adapter **does not replace the LDAP schema** and does not grant read permission for attributes denied by the server. It only assists with working on the data/entry that JNDI and Spring LDAP have already received.

## 3. What Does `getStringAttribute(...)` Read?

Basic syntax:

~~~java
String name = entry.getStringAttribute("cn");
String email = entry.getStringAttribute("mail");
~~~

Here `entry` is a `DirContextOperations` or `DirContextAdapter` holding the LDAP entry's data.

**Meaning:** asks the adapter to provide **a single `String` value** for the attribute with the given name. This method is appropriate when the application contract expects one string value and the attribute is actually represented that way.

| Situation | How to handle |
| --- | --- |
| Attribute has a single string value | Read with `getStringAttribute("cn")` |
| Attribute is absent in returned data | May return `null`; apply a fallback or report missing |
| Attribute has multiple values | Do not treat a single `String` as the full data; use `getStringAttributes(...)` |
| Attribute holds binary data | Do not coerce to text; use the data-type-appropriate read API |
| Attribute is missing due to projection/ACL | Do not jump to concluding the entry lacks the data on the server |

Example mapping snippet handling an optional email:

~~~java
String cn = entry.getStringAttribute("cn");
String mail = entry.getStringAttribute("mail");

String emailToDisplay = mail == null
        ? "(no email)"
        : mail;
~~~

Using a display placeholder is only appropriate at the **UI layer**. You should not write the string `"(no email)"` back into LDAP as a real email.

### The Method Does Not Perform Business Validation

Calling `getStringAttribute("mail")` does not check whether this is a valid, verified, or display-permitted email address. Similarly, it does not normalize Unicode, check `uid` uniqueness, or distinguish active from locked accounts. Those are responsibilities of the schema, LDAP server, and application business rules.

## 4. Reading an Entry by DN with `lookupContext(...)`

Suppose `LdapContextSource` configures base `dc=example,dc=org`. An's relative DN in the application is `uid=an,ou=people`.

Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String findDisplayName(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations entry = ldapTemplate.lookupContext(relativeDn);

        String displayName = entry.getStringAttribute("displayName");
        if (displayName != null && !displayName.isBlank()) {
            return displayName;
        }

        String cn = entry.getStringAttribute("cn");
        if (cn == null || cn.isBlank()) {
            throw new IllegalStateException(
                    "Directory entry has no readable common name");
        }
        return cn;
    }
}
~~~

**Execution flow:** `LdapTemplate` uses `ContextSource` to access the entry at the relative DN, builds/retrieves the resulting context, and supplies `DirContextOperations`. The service does not need to manually open and close a JNDI `DirContext` for every lookup.

Key points to note:

1. `LdapNameBuilder` builds the **DN/RDN**, avoiding syntax errors when the UID value contains special characters.
2. `lookupContext(relativeDn)` reads an entry by known DN rather than searching with a filter; if the DN does not exist, an exception such as `NameNotFoundException` may be thrown.
3. `displayName` may be absent, so it falls back to `cn`.
4. The example assumes the application is allowed to read `cn`; if ACLs hide this attribute, handle it according to an explicit policy.
5. Transport must be protected with LDAPS or StartTLS with certificate verification, and the bind account must have the necessary ACLs.

**Do not pass a full DN into a relative-DN call:** if `ContextSource.base` is already `dc=example,dc=org`, `uid=an,ou=people` is the relative part. Passing `uid=an,ou=people,dc=example,dc=org` to an API expecting a relative base can cause the suffix to be duplicated.

## 5. Reading Attributes When `search(...)` Returns Multiple Entries

When the full DN is unknown, applications typically search using a filter. With `LdapTemplate.search(...)` and `ContextMapper<T>`, each result's context object can be accessed as `DirContextOperations`.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record EmployeeView(String dn, String uid, String name, String email) {}

public class EmployeeSearchService {
    private final LdapTemplate ldapTemplate;

    public EmployeeSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<EmployeeView> findByUid(String userInput) {
        if (userInput == null || userInput.isBlank()
                || userInput.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .attributes("uid", "cn", "displayName", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(userInput);

        return ldapTemplate.search(
                query,
                (ContextMapper<EmployeeView>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;

                    String display = entry.getStringAttribute("displayName");
                    String name = display != null && !display.isBlank()
                            ? display
                            : entry.getStringAttribute("cn");

                    return new EmployeeView(
                            entry.getDn().toString(),
                            entry.getStringAttribute("uid"),
                            name,
                            entry.getStringAttribute("mail"));
                });
    }
}
~~~

In this example:

- `.base("ou=people")` is the search base relative to `ContextSource`'s base.
- `SUBTREE_SCOPE` allows finding employees inside nested OUs as well.
- `.where("objectClass").is(...)` and `.and("uid").is(userInput)` build a filter from code-controlled structure; the builder handles escaping for the UID value.
- `.attributes(...)` requests only the attributes needed for mapping, reducing the data transferred.
- `ContextMapper` is appropriate because the DTO needs **both the DN and attributes**. `entry.getDn()` should be interpreted relative to Spring LDAP's base, not assumed to be a full DN for all APIs.
- `getStringAttribute(...)` is called individually for each entry. One search result may lack `mail` even when another entry has it.

The search call can return **0, 1, or many entries**. If business requirements expect a unique user, define how multiple results are handled per data policy; do not automatically pick the first element and ignore duplicate UIDs across OUs.

## 6. Choosing `AttributesMapper` or `ContextMapper`?

When only attributes are needed and the DN is not, `AttributesMapper` is often more concise. It receives `javax.naming.directory.Attributes` directly, but **does not receive `DirContextOperations`**.

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<String> findCommonNames(LdapTemplate template) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson");

    return template.search(
            query,
            (AttributesMapper<String>) attrs ->
                    attrs.get("cn") == null
                            ? null
                            : (String) attrs.get("cn").get());
}
~~~

You cannot call `attrs.getStringAttribute("cn")` in this example: `Attributes` is a JNDI API and does not have that convenience method. With `AttributesMapper`, you must use `attrs.get("cn")` and check for `null` before retrieving the value.

| Criterion | `AttributesMapper` | `ContextMapper` |
| --- | --- | --- |
| Input | `Attributes` | Entry context, typically `DirContextOperations` |
| Has `getStringAttribute(...)`? | No | Yes |
| Suitable for attribute-only DTOs | Yes | Yes |
| Easy to get DN in mapper | Not directly | Yes, via `getDn()` |
| Handling optional attributes | Check `attrs.get(...)` | Check the result of `getStringAttribute(...)` |
| Handling multi-valued attributes | Iterate `Attribute`/`getAll()` | Can use `getStringAttributes(...)` |

Another API, `NameClassPairMapper`, is commonly used with `LdapTemplate.list(...)` to map **direct child binding names**, not to read `cn` or `mail` in search results. `NameClassPair.getClassName()` is the Java/JNDI class name, **not** the LDAP entry's `objectClass`.

## 7. Single-Valued vs. Multi-Valued Attributes: The Most Common Misuse

An attribute can contain **one or multiple values** depending on the schema and data. The question "can I just read one `String`?" is different from "does the schema guarantee at most one value?"

| Example attribute | Common situation | Reading approach |
| --- | --- | --- |
| `displayName` | One display name per application contract | `getStringAttribute("displayName")` when single value is accepted |
| `uid` | One UID on an entry in the example system | Can use `getStringAttribute`, but must verify uniqueness/multi-value per schema and business rules |
| `cn` | May have multiple names/aliases | Do not assume exactly one value; decide which value to display |
| `mail` | May be absent or have multiple addresses in some directories | Pick a clear rule; do not arbitrarily drop values |
| `telephoneNumber` | May have multiple numbers | Read as an array/list if the app needs all of them |
| `objectClass` | Usually has multiple values like `top`, `person`, `inetOrgPerson` | Read the entire set, not just one value |
| Group `member` | Multiple member DNs | Read the entire list of DNs |

**`getStringAttribute` is not a single-valued schema validator.** Even if it returns a string, the application still needs to know whether remaining values are being ignored. For potentially multi-valued attributes, use `getStringAttributes(attributeName)` or the multi-valued `Attribute` read API.

### `getStringAttributes(...)` to Avoid Missing Values

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(relativeDn);

String[] phones = entry.getStringAttributes("telephoneNumber");
if (phones == null || phones.length == 0) {
    System.out.println("Entry has no readable phone number");
} else {
    for (String phone : phones) {
        System.out.println(phone);
    }
}
~~~

This example only illustrates array handling. **The order of LDAP values in a typical multi-valued attribute carries no ordering semantics.** Do not use element `[0]` as the "primary number" unless the directory enforces an explicit convention.

### Enforcing Exactly One Value When Required by Business Logic

If the system has a rule that "every employee must have exactly one visible `uid`," check the count instead of blindly taking one value:

~~~java
import org.springframework.ldap.core.DirContextOperations;

public static String requireOneString(
        DirContextOperations entry, String attributeName) {

    String[] values = entry.getStringAttributes(attributeName);

    if (values == null || values.length != 1) {
        throw new IllegalStateException(
                "Expected exactly one readable value for " + attributeName);
    }
    return values[0];
}
~~~

This helper is meant for attributes **selected and trusted by the application**; never pass arbitrary client-supplied attribute names into error messages or logic. With real data, errors should be translated into appropriate business statuses, avoiding leaking raw LDAP structural details to public APIs.

Three levels of assurance must be distinguished:

1. **Schema:** whether the attribute type is declared `SINGLE-VALUE`.
2. **Data and ACLs:** how many values actually exist on the server and how many the client is permitted to read.
3. **Business logic:** how many values the application expects, and if multiple exist, which rule selects among them.

Do not use a single `getStringAttribute` call to stand in for all three levels.

## 8. Absent, Empty, and Unreadable Data

A `null` result from `getStringAttribute("mail")` can happen when:

- The entry genuinely lacks the `mail` attribute.
- The query requested only other attributes via projection, such as `.attributes("uid", "cn")`.
- An LDAP ACL prevents the bind account from viewing the value.
- The access mechanism/provider or mapping did not supply the data as expected.

Therefore, distinguish carefully:

| Status | Can this be inferred from a `null`? |
| --- | --- |
| Value absent from the object seen by the mapper | **Yes**, within the scope of current data |
| Entry on server definitely lacks the attribute | **No** |
| Bind account definitely lacks read permission | **No** |
| Search operation definitely failed | **No**, if the entry was still returned |
| Can use `null` to display "not provided" | Yes, if the UI contract accepts that interpretation |

An empty string `""` (if an API returns one) is not the same Java value as `null`. In LDAP, rules on length, syntax, and empty values depend on the attribute type and server; do not infer from Java that an empty attribute is valid. At the UI layer, unify the policy for `null` and blank instead of calling `trim()` on everything and mutating original values.

### When a DTO Field Is Required

If the DTO requires a name for display, code should reject missing data in a controlled manner:

~~~java
String cn = entry.getStringAttribute("cn");
if (cn == null || cn.isBlank()) {
    throw new IllegalStateException("Readable cn is required");
}
~~~

Business error messages should be concise and never include passwords, the entire entry, or sensitive attributes. For internal troubleshooting, log safe context such as operation, base/scope, and LDAP error code if available.

## 9. Characters and Data Types: Not Every Attribute Is a String

LDAP attributes have their own syntaxes. Some values are typically represented on the Java side as `String` (such as `cn`, `uid`, `mail`), while others are binary data like photos, certificates, or values that should not be coerced to text.

Examples:

| Attribute or data kind | Approach |
| --- | --- |
| `cn`, `sn`, `mail` | Use string reading when schema/provider represents them as String |
| `member` containing DNs | Can read as strings, then parse as DNs when name manipulation is needed |
| Multi-valued `objectClass` | Use multi-valued API |
| `jpegPhoto` | Use binary-reading API such as `byte[]`; do not use `getStringAttribute` assuming UTF-8 |
| `userCertificate` | Handle according to binary/certificate syntax and security policy |

If raw data needs to be read, JNDI `Attributes` and `Attribute` allow retrieving the typed object. Example in `AttributesMapper`:

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public static byte[] readJpegPhoto(Attributes attributes)
        throws javax.naming.NamingException {

    Attribute attribute = attributes.get("jpegPhoto");
    if (attribute == null) {
        return null;
    }

    Object value = attribute.get();
    if (!(value instanceof byte[] bytes)) {
        throw new IllegalStateException("jpegPhoto is not binary");
    }
    return bytes;
}
~~~

This example requires Java with pattern matching for `instanceof` (Java 16+) and intentionally focuses on a single photo value. In a real directory, account for multi-valued entries, size limits, and authorization before sending binary data over HTTP.

**Do not call `new String(bytes)` with the default charset** to turn a certificate/photo into a text field value. Mapping must follow the LDAP syntax and the application's expected data type.

## 10. DN, Filter, and Single-Value Mapping Are Three Separate Responsibilities

In Spring LDAP, a lookup/search operation typically passes through:

~~~text
Build DN or query
       ↓
ContextSource selects server and bind identity
       ↓
LDAP server checks base, filter, schema, ACL
       ↓
LdapTemplate provides result/context
       ↓
DirContextOperations.getStringAttribute("cn")
       ↓
DTO or business logic
~~~

Several principles:

- **DN:** when constructing entry names dynamically, use `LdapNameBuilder`. `uid=an,ou=people` is a DN relative to the `dc=example,dc=org` base in the example.
- **Filter:** when searching by input, use `LdapQueryBuilder.where("uid").is(userInput)` to preserve literal values and prevent LDAP filter injection. Filter escaping per RFC 4515 differs from DN escaping.
- **Mapping:** `getStringAttribute("cn")` only reads the data that the query/lookup received. It does not alter the filter, widen the search scope, or elevate permissions.
- **Authentication:** `ContextSource`'s bind DN/password is used to access LDAP; this differs from `LdapTemplate.bind(...)`, which creates an entry. Mapping a string does not verify a user's password.
- **Security:** LDAPS or StartTLS requires certificate verification, service accounts need least-privilege ACLs, and secrets must never be logged.

In particular, **reading a single-valued field does not mean the query returned a single entry**. The number of *entries* and the number of *values in an attribute* are two separate axes:

| Axis | Question to answer |
| --- | --- |
| Number of entries matching search | 0, 1, or many entries? |
| Number of `cn` values per entry | 0, 1, or many values? |
| Attributes returned | Which attributes do projection and ACLs expose? |
| Data type of each attribute | String, byte array, or another type? |

## 11. Designing a Safe and Testable Mapper

A good practice is to encapsulate mapping logic into a function accepting `DirContextOperations`, so it can be unit tested without connecting to an LDAP server.

~~~java
import org.springframework.ldap.core.DirContextOperations;

public record PersonCard(
        String uid,
        String name,
        String email,
        String relativeDn) {}

public final class PersonCardMapper {

    private PersonCardMapper() {}

    public static PersonCard map(DirContextOperations entry) {
        String uid = requireOne(entry, "uid");
        String cn = entry.getStringAttribute("cn");

        if (cn == null || cn.isBlank()) {
            throw new IllegalStateException("Readable cn is required");
        }

        String displayName = entry.getStringAttribute("displayName");
        String name = displayName != null && !displayName.isBlank()
                ? displayName
                : cn;

        return new PersonCard(
                uid,
                name,
                entry.getStringAttribute("mail"),
                entry.getDn().toString());
    }

    private static String requireOne(
            DirContextOperations entry, String attributeName) {

        String[] values = entry.getStringAttributes(attributeName);
        if (values == null || values.length != 1) {
            throw new IllegalStateException(
                    "Expected one value for " + attributeName);
        }
        return values[0];
    }
}
~~~

This example is only suitable if business logic requires exactly one UID and the schema/returned data provides `uid`. When preserving multiple emails, the DTO should use `List<String>` or `String[]` instead of `String`.

Using the mapper with `ContextMapper`:

~~~java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<PersonCard> mapper = context ->
        PersonCardMapper.map((DirContextOperations) context);

// ldapTemplate.search(query, mapper);
~~~

If complex mapping across multiple entities is needed, ODM is also worth considering; however, rules for handling nulls, multi-valued attributes, and schemas must still be designed clearly.

## 12. Testing `getStringAttribute` with JUnit

You can construct a `DirContextAdapter` in memory to test attribute-reading logic without an LDAP connection:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class DirContextAdapterReadTest {

    @Test
    void readsSingleStringAttribute() {
        DirContextAdapter entry = new DirContextAdapter();
        entry.setAttributeValue("cn", "Nguyen Van An");

        assertEquals("Nguyen Van An", entry.getStringAttribute("cn"));
    }

    @Test
    void missingOptionalAttributeIsNull() {
        DirContextAdapter entry = new DirContextAdapter();
        entry.setAttributeValue("cn", "Nguyen Van An");

        assertNull(entry.getStringAttribute("mail"));
    }

    @Test
    void readsAllValuesOfMultivaluedAttribute() {
        DirContextAdapter entry = new DirContextAdapter();
        entry.setAttributeValues("telephoneNumber", new String[] {
                "+84 28 1111", "+84 28 2222"
        });

        String[] phones = entry.getStringAttributes("telephoneNumber");
        assertEquals(2, phones.length);
        assertTrue(Arrays.asList(phones).contains("+84 28 1111"));
        assertTrue(Arrays.asList(phones).contains("+84 28 2222"));
    }
}
~~~

Unit tests verify adapter behavior against mock data; they **do not prove** the actual LDAP server shares the same schema, returns all attributes, or grants ACLs. For end-to-end testing, you need a prepared lab directory: data with/without `mail`, entries with multi-valued attributes, and users with restricted read permissions.

### What Should an Integration Test Verify?

| Case | What to prove |
| --- | --- |
| Lookup known entry | Relative DN combines properly with `ContextSource.base` |
| Search by UID | Query filter is escaped and returns the right entry |
| Single-string attribute | `getStringAttribute` returns expected value |
| Missing optional attribute | Mapper avoids null errors and applies fallback |
| Multi-valued attribute | `getStringAttributes` reads all values without relying on order |
| Requesting only specific attributes | Mapper distinguishes unreturned values from required business values |
| Testing different ACLs | App does not make unfounded inferences about permissions/non-existence from null |
| Binary attribute | Does not arbitrarily cast `byte[]` to `String` |

Do not run tests using production admin credentials; constrain the OU, duration, result count, and permitted test data.

## 13. Common Errors and Diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `getStringAttribute("mail")` returns null | Mail absent, omitted from projection, or hidden by ACL | Check data, `.attributes(...)`, and ACLs |
| Mapper throws `NullPointerException` | Calling a method on a null value | Guard against null or enforce explicit required-field policy |
| Only sees one group `member` | Using single-string reader for multi-valued attribute | Use `getStringAttributes("member")` |
| Displayed phone number changes unpredictably | Picking first element from an unordered set | Define business selection/sorting rules |
| Entry not found | Wrong DN/search base/scope/filter, or not permitted to view | Inspect entire query and bind identity |
| Cannot read `cn` despite schema requirement | ACL or projection may hide data | Inspect requested attributes and permissions |
| Unexpected data type encountered | LDAP syntax/provider returns non-String type | Use raw data or typed binary API |
| Returned DN lacks suffix | `getDn()` carries relative name | Interpret relative to `ContextSource.base` |
| Lost second email address | Mapper reads only one String instead of all values | Change DTO to a multi-valued structure |
| Slow/failing connections | DNS, TLS, bind, pool, or timeout | Inspect connection layer; do not edit mapper to "fix" it |

An empty search result does not automatically mean `getStringAttribute` failed. And an `invalidCredentials (49)` error belongs to the LDAP authentication phase, not to converting an attribute to a String.

## 14. Practice Exercise: Reading Single-Valued and Multi-Valued Attributes

Suppose a lab directory has two employees:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
displayName: Nguyễn Văn An
mail: an@example.org
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: binh
cn: Tran Van Binh
sn: Tran
~~~

This is illustrative data; ensure the real server schema accepts these object classes/attributes when loading test fixtures.

### Requirements

1. Use `LdapTemplate.lookupContext(...)` to read Binh by relative DN when `ContextSource.base=dc=example,dc=org`.
2. Retrieve Binh's `cn` and `mail`, handling missing `mail`.
3. Read both of An's phone numbers without relying on order.
4. Write a `ContextMapper` that searches employees by UID and returns `uid`, `cn`, `mail`, and DN.
5. If the search only requests `uid` and `cn` and `mail` returns null, can you conclude the entry definitely has no email?
6. If the application only needs `cn` and not the DN, which mapper should be considered instead of `ContextMapper`?
7. If `getStringAttribute("objectClass")` returns `person`, can you conclude the entry lacks `inetOrgPerson`?

### Reference Answers

| Question | Solution |
| --- | --- |
| 1 | Build `uid=binh,ou=people` with `LdapNameBuilder`, then call `lookupContext(...)` |
| 2 | Use `getStringAttribute("cn")` and `getStringAttribute("mail")`; mail result may be null |
| 3 | Use `getStringAttributes("telephoneNumber")`, check the array, and process all values |
| 4 | Query `.base("ou=people").where("uid").is(input)` then `search(query, ContextMapper)` |
| 5 | No. `mail` was not requested or may be restricted by ACL, so it may not appear |
| 6 | `AttributesMapper`, reading via `Attributes.get("cn")` |
| 7 | No. `objectClass` is multi-valued; all values must be read |

### Follow-Up Questions

**A.** Should you use `getStringAttribute("member")` to return the list of LDAP group members?

*No.* `member` is usually multi-valued; read all values and parse each DN appropriately.

**B.** Can `getStringAttribute` be used to verify a user's password via `userPassword`?

*No.* LDAP authentication should use bind/an appropriate auth API. Password attributes are typically unreadable or do not contain plaintext values; never log passwords.

**C.** Does `getStringAttribute` determine case-sensitivity when searching for `uid`?

*No.* Matching behavior is determined by the LDAP server's matching rule at the filter step. The mapper only reads the already-selected results.

## 15. Checklist and Key Takeaways

- **`getStringAttribute("name")`** is convenient for retrieving a single string value from `DirContextOperations` or `DirContextAdapter`.
- **Do not equate "reading one String" with "schema guarantees SINGLE-VALUE."** Multi-valued attributes must be handled with `getStringAttributes(...)` or the `Attribute` API.
- **Check for `null`** on optional attributes; when a required field is missing, apply an explicit error/fallback policy.
- **Distinguish true absence from unreturned data.** Projections and ACLs can prevent an attribute from appearing in the data seen by the mapper.
- **`ContextMapper`** provides `DirContextOperations` for reading attributes and DN. **`AttributesMapper`** receives JNDI `Attributes` and has no `getStringAttribute`.
- **Use the proper data type:** do not cast photos, certificates, or binary attributes to String.
- **Keep DN, filter, and mapping as three separate responsibilities:** `LdapNameBuilder` for DN, `LdapQueryBuilder` for filter, adapter for attributes.
- **Protect LDAP access:** TLS with certificate verification, least-privilege service binds, constrained search base/scope and returned attributes, and testing on a lab directory.
- **Test at two levels:** unit test adapter/mapper logic, integration test schema, ACLs, and real data on the server.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Java Naming and Directory Interface (JNDI): `Attributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attributes.html)
- [Java Naming and Directory Interface (JNDI): `Attribute`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
