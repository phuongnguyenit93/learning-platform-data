# Representing Identifiers with javax.naming.Name and LdapName

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between a **DN (Distinguished Name)**, an **RDN (Relative Distinguished Name)**, identifying attributes such as `uid`, and a user's login name.
2. Distinguish the Java interface `javax.naming.Name` from the implementation `javax.naming.ldap.LdapName` and the component type `Rdn`.
3. Read, parse, and construct DNs using JNDI APIs without mixing up component ordering.
4. Build DNs safely when RDN values contain commas, plus signs, or other special characters.
5. Know when to use a **full DN** versus a **relative DN** in `ContextSource`, `LdapTemplate`, and Spring Data LDAP ODM.
6. Write unit tests for DN handling and identify what must be tested against an actual directory.

This lesson belongs to the **Distinguished Names and Identities** chapter in the `SPRING_DATA_LDAP` module: accessing an LDAP directory service through repositories and mapping hierarchical entries to Java objects, while working with `objectClass`, schemas, safe filters, CRUD, authentication, and directory testing.

## 1. A DN Represents the Name of an LDAP Entry

LDAP organizes data into a **Directory Information Tree (DIT)**. Each entry has a **DN**, which identifies the entry's position in the tree at a given point in time.

Example directory tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an.nguyen
    └── uid=lan.tran
```

Full DN of user An's entry:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Reading the components:

| Component | Role |
| --- | --- |
| `uid=an.nguyen` | **RDN** of the user entry: distinguishes it from sibling entries under the same parent |
| `ou=people` | RDN of the parent organizational unit branch |
| `dc=example`, `dc=org` | RDNs closer to the root |
| Entire DN | Path name of an entry in the directory |
| Attribute `uid: an.nguyen` | Data inside the entry; can be used in the RDN and as search criteria |

A sample entry in LDIF format:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

**Distinguishing identifiers:** `dn` in LDIF is the entry's name; `uid` is an LDAP attribute. The `uid` value is not inherently unique across the entire directory. A DN identifies the entry in the tree, but can change if the entry is renamed or moved; a DN should not be treated as a permanently immutable ID for all business cases.

### A DN Is More Than an Arbitrary String

Writing a DN as a string like `"uid=an.nguyen,ou=people,dc=example,dc=org"` can be convenient for viewing logs or configuration, but applications need to perform more operations: extracting the RDN, finding the parent, appending branches, comparing a DN against a base, and escaping values that contain commas. That is why Java provides APIs for **structured names**.

## 2. `javax.naming.Name` and `javax.naming.ldap.LdapName`

Java JNDI (*Java Naming and Directory Interface*) provides `javax.naming.Name` as an **interface** for multi-component names. Several key methods include:

```java
// Abbreviated signatures to explain the concept, not user-defined code.
int size();
String get(int position);
Name getPrefix(int position);
Name getSuffix(int position);
boolean startsWith(Name name);
boolean endsWith(Name name);
Object clone();
```

`javax.naming.ldap.LdapName` is an implementation of `Name` specifically for **LDAP Distinguished Names**. It parses DN syntax into **RDNs** and provides access to them via `getRdn(int)` or `getRdns()`.

`javax.naming.ldap.Rdn` represents a **Relative Distinguished Name**. An RDN can contain one or more attribute type/value pairs; the common case is a single pair such as `uid=an.nguyen`.

| Java Type | Nature | When to Use |
| --- | --- | --- |
| `Name` | JNDI interface describing a multi-component name | Spring LDAP/ODM API signatures, DN parameters |
| `LdapName` | Class implementing `Name` for LDAP DN syntax | Parsing DNs, manipulating components/RDNs |
| `Rdn` | A relative component of an LDAP DN | Reading type/value or safely building an RDN |
| `String` | Text representation | Configuration, display, storing data outside APIs |

Example type relationship:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name dn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);
```

The variable is declared with the **`Name` interface**, while the actual object is an **`LdapName`**. Spring LDAP APIs generally accept `Name` to avoid coupling callers to a single DN instantiation approach.

**Do not confuse `LdapName` with `CompositeName`:** JNDI has multiple name types for different naming systems. To represent an LDAP DN, use `LdapName` or Spring LDAP's builder; do not arbitrarily use `CompositeName` as a DN.

### 2.1. `javax.naming` Is Still the Package Used

In modern Java, core JNDI APIs still belong to the `javax.naming` package family, for example:

```java
import javax.naming.Name;
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
```

The existence of the `jakarta.*` namespace in many Jakarta EE libraries **does not mean** `javax.naming.Name` changes to `jakarta.naming.Name`. When reading Spring Data LDAP examples, check the exact parameter/field types of your JDK and library version.

## 3. RDN Ordering in LdapName: The Most Common Point of Confusion

In a **DN string**, the most specific component of the entry typically sits **on the left**:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
^ most specific              ^ closest to root
```

However, **JNDI `Name.get(int)` indexing starts from the component closest to the root**. Therefore:

```java
import javax.naming.ldap.LdapName;

LdapName dn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

System.out.println(dn.size());   // 4
System.out.println(dn.get(0));    // dc=org
System.out.println(dn.get(1));    // dc=example
System.out.println(dn.get(2));    // ou=people
System.out.println(dn.get(3));    // uid=an.nguyen
```

Table showing the two views of the same name:

| Position in DN String | RDN | `Name.get(...)` Index |
| --- | --- | --- |
| Leftmost, most specific entry | `uid=an.nguyen` | `get(3)` |
| Next | `ou=people` | `get(2)` |
| Next | `dc=example` | `get(1)` |
| Rightmost, closest to root | `dc=org` | `get(0)` |

**Consequence:** `dn.get(0)` is **not** the user's RDN. For a name with `n` components, the most specific RDN has index `n - 1`.

### 3.1. Using `getRdn(...)` to Inspect LDAP Structure

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(leaf.getType());   // uid
System.out.println(leaf.getValue());  // an.nguyen
```

`getType()` and `getValue()` are convenient when an RDN contains only **one** type/value pair. If an RDN has multiple pairs (a multi-valued RDN), you must inspect the entire RDN instead of assuming there is only one naming attribute.

Example of a multi-valued RDN:

```text
cn=An Nguyen+uid=an.nguyen,ou=people,dc=example,dc=org
```

The `+` sign here separates attribute-value assertions **within the same RDN**; it is not a literal plus sign inside a value. A multi-valued RDN is still counted as **one component** of `LdapName`. Syntax and whether an entry using this RDN is valid also depend on the server's naming rules and schema.

### 3.2. Getting the Parent DN with `getPrefix(...)`

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

LdapName userDn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

// Remove the last component in JNDI order (the user's RDN).
Name parentDn = userDn.getPrefix(userDn.size() - 1);

System.out.println(parentDn);
// ou=people,dc=example,dc=org
```

In JNDI, a prefix consists of components **closest to the root**. Therefore `getPrefix(n - 1)` drops the most specific component. Do not infer the reverse from the fact that the DN text string displays the most specific RDN on the left.

`getSuffix(n - 1)` extracts starting from the most specific component; in the example above, the result is `uid=an.nguyen`.

## 4. Creating DNs with LdapName and Rdn

### 4.1. Parsing an Existing DN

When reading a valid DN supplied by system configuration or returned by an LDAP server, you can parse it using the `LdapName` constructor:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public class DnReader {

    public static LdapName parse(String dnText)
            throws InvalidNameException {
        return new LdapName(dnText);
    }
}
```

`InvalidNameException` indicates **invalid name syntax** according to the parser; successful parsing **does not prove the entry exists**, nor does it verify that the bind account has read permission or that the LDAP server accepts that DN as a new entry.

### 4.2. Building an RDN from Dynamic Data

If an RDN value contains a comma, string concatenation breaks easily.

**Do not do this:**

```java
String loginId = "an,qa";
LdapName dn = new LdapName(
    "uid=" + loginId + ",ou=people,dc=example,dc=org"
);
```

The resulting string looks like `uid=an,qa,ou=people,...`: the comma in the value is interpreted as an RDN boundary, which can cause syntax errors or alter the meaning of the DN.

Use `Rdn` to encode values according to DN syntax:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import java.util.List;

String loginId = "an,qa";

Rdn userRdn = new Rdn("uid", loginId);
LdapName dn = new LdapName(List.of(
    new Rdn("dc", "org"),
    new Rdn("dc", "example"),
    new Rdn("ou", "people"),
    userRdn
));

System.out.println(dn);
// uid=an\,qa,ou=people,dc=example,dc=org
```

Note that the `LdapName(List<Rdn>)` constructor takes the list of RDNs in **JNDI order from closest to root to most specific**; the code places `dc=org` first and `uid` last. `Rdn` handles representing values that contain special characters.

Characters requiring special attention in DNs include commas, plus signs, double quotes, backslashes, less-than/greater-than signs, and spaces or `#` characters in specific positions. Do not write manual string-replace functions for them; DN syntax requires a standards-compliant processor.

### 4.3. Using LdapNameBuilder in Spring LDAP

Spring LDAP provides `org.springframework.ldap.support.LdapNameBuilder`, making DN construction clearer when an application has a fixed parent branch:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String loginId = "an,qa";

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", loginId)
    .build();

System.out.println(relativeDn);
// uid=an\,qa,ou=people
```

`add("uid", loginId)` treats `loginId` as an **RDN value**, not as a DN syntax fragment to concatenate directly. The builder helps avoid ordering and escaping mistakes in many real-world scenarios.

To create a **full DN** instead of a relative DN:

```java
Name fullDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", loginId)
    .build();

System.out.println(fullDn);
// uid=an\,qa,ou=people,dc=example,dc=org
```

Both `LdapName` and `LdapNameBuilder` are for **DN identifiers**. Do not use them to build LDAP **search filters**; filters have a different set of escaping rules.

## 5. Distinguishing DN Escaping from Filter Escaping

An input with the value `an,qa` requires escaping the comma when placed into an RDN. However, when searching by the `uid` attribute, the application typically builds an LDAP **filter**, such as:

```text
(uid=an,qa)
```

The comma in the filter above is not a DN delimiter. Conversely, characters such as `*`, `(`, `)`, `\`, and the NUL byte have special meaning in LDAP filter syntax.

| Purpose | Appropriate Handling | Commonly Used API |
| --- | --- | --- |
| Create a DN for an entry | **DN/RDN** escaping | `Rdn` or `LdapNameBuilder` |
| Parse a DN | DN parser | `new LdapName(...)` |
| Find a user by `uid` attribute | **Filter** parameterization/escaping | `LdapQueryBuilder.where("uid").is(value)` |
| Bind by DN | Properly built DN and protected credentials | `ContextSource`/Spring Security LDAP |
| Display a name | Convert `Name` to string for observation | `name.toString()`, following log security rules |

Example of a safe query using Spring LDAP:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectorySearchExample {
    public List<String> findCommonNames(
            LdapTemplate ldapTemplate, String loginId) {

        return ldapTemplate.search(
            query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(loginId),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

`where("uid").is(loginId)` is a filter-building API using the **LDAP attribute** `uid` with framework-managed value escaping. Do not construct filters with `"(uid=" + loginId + ")"` or try to escape them using `Rdn`.

**Security principle:** Even when using builders, you still must validate input format and length according to business rules; builders preserve the **structure** of DNs/filters in the right API, and do not replace authorization or query limits.

## 6. Full DN and Relative DN in Spring LDAP

Suppose `LdapContextSource` has the base DN:

```text
dc=example,dc=org
```

User's full DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Many Spring LDAP operations use a **DN relative to the base**:

```text
uid=an.nguyen,ou=people
```

Diagram:

```mermaid
flowchart TD
    A["Full DN: uid=an.nguyen,ou=people,dc=example,dc=org"]
    B["Base DN in ContextSource: dc=example,dc=org"]
    C["Relative DN: uid=an.nguyen,ou=people"]
    A -->|"Strip base part"| C
    B -->|"Defines root"| C
```

### 6.1. Extracting a Relative DN with the Name API

Because `Name` stores components in JNDI order from root to leaf, you can check the base and then extract the suffix:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name base = new LdapName("dc=example,dc=org");
Name full = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

if (!full.startsWith(base)) {
    throw new IllegalArgumentException("DN is outside configured base");
}

Name relative = full.getSuffix(base.size());
System.out.println(relative);
// uid=an.nguyen,ou=people
```

This is an important illustration of JNDI ordering:

- `startsWith(base)` checks **components closest to the root**, even though the DN string displays them **on the right**.
- `getSuffix(base.size())` removes the base's components from the root side and keeps the more specific portion.
- The resulting `relative` is a structured `Name`, convenient for passing to APIs that expect a relative DN.

**Condition:** Both names must be parsed according to valid LDAP syntax and the base must genuinely be the leading prefix of `Name` in component order. Do not use `String.endsWith(...)` to verify parent-child relationships: strings may differ in escaping, whitespace, or equivalent representations.

### 6.2. Looking Up an Entry with LdapTemplate

Example looking up a user by DN relative to `ContextSource`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryReadExample {
    public String lookupCommonName(LdapTemplate ldapTemplate) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "an.nguyen")
            .build();

        return ldapTemplate.lookup(
            relativeDn,
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

Here `relativeDn` is used to **locate an entry with a known DN**, unlike searching with filter `(uid=an.nguyen)`. If the user's actual RDN is `cn=An Nguyen` while the entry still has the attribute `uid=an.nguyen`, the lookup above will point to the wrong DN; in that case, search by attribute to find the actual DN or retrieve the DN from a repository result.

If you accidentally pass a **full DN** into an API that prepends the base DN, the path may duplicate the base. Check the specific API contract when converting between JNDI, Spring LDAP, and external systems.

## 7. Mapping DNs into a Spring Data LDAP Entity

Spring LDAP ODM uses `@Id` on a `Name` field to represent the entry's DN:

```java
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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() {
        return dn;
    }

    public String getLoginId() {
        return loginId;
    }
}
```

Explanation:

- `@Entry(base = "ou=people")` describes the entry region relative to the context source's base DN.
- `@Id Name dn` represents the entry's distinguished name; this is neither a numeric JPA primary key column nor an ordinary LDAP attribute named `dn`.
- `@Attribute(name = "uid")` maps the **LDAP attribute** `uid` to the Java property `loginId`. The Java property name does not determine the entry's RDN type.
- `@Entry(objectClasses = ...)` describes the entry type, while the directory schema enforces required and allowed attributes. `inetOrgPerson` inherits the `cn` and `sn` requirements from `person`.
- The `Name` value handled by ODM may be represented relative to the context source; when using it outside the LDAP layer, clearly define which form of DN the application stores or transmits.

A sample repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

`findByLoginId` searches by the Java property `loginId` (mapped to `uid`). `@Id Name dn`, on the other hand, represents the **entry identifier**. These two concepts serve different purposes: one is a query criterion, and the other is the entry's name in the DIT.

### 7.1. What Is `@DnAttribute` Used For?

Spring LDAP also provides `@DnAttribute` to associate a Java property with an RDN component in the name, for example in a model that uses `uid` to name entries. It can be used alongside `@Attribute` when a field serves both as attribute data and part of the DN.

However:

- Not every entry uses `uid` as its RDN; some directories use `cn` or custom conventions.
- `@DnAttribute` does not change derived query rules based on Java property names.
- **Renaming/moving a DN** is not as simple as mutating a field value on an object.
- When designing new entry creation, check how ODM derives the DN, component ordering, and the server's schema rules.

## 8. Name Is Mutable: Avoiding Accidental Identifier Mutation

`javax.naming.Name` provides methods such as `add`, `addAll`, and `remove`; `LdapName` is a **mutable type**. If multiple components hold references to the same `Name` and mutate it, the result can be DNs different from what was expected.

### 8.1. Clone Before Building Derived Names

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name original = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

// Clone to avoid mutating the original DN.
Name copy = (Name) original.clone();

// Remove the most specific RDN on the copy.
copy.remove(copy.size() - 1);

System.out.println(original);
// uid=an.nguyen,ou=people,dc=example,dc=org

System.out.println(copy);
// ou=people,dc=example,dc=org
```

These methods can throw `InvalidNameException`; in real Java methods, declare or handle exceptions appropriately. For operations that do not require mutation, `getPrefix` / `getSuffix` often express intent more clearly.

**Do not use a mutable `LdapName` as a cache key and then modify it**: changing the name's contents can break lookups and equality checks. If using a DN as a key, establish clear canonicalization rules and keep keys immutable.

### 8.2. Comparing Names: Avoid Arbitrary String Comparisons

`LdapName` provides comparisons according to **components and JNDI rules**, which is more reliable than `String.equals(...)` when working with structured DNs. However:

- Java-level comparison does not check whether an entry exists or whether two entries represent a single permanent logical identity.
- An LDAP server may have its own matching rules, aliases/referrals, schema normalization, or rename policies.
- A DN can change over time; if business logic requires an immutable ID, use a stable identifier attribute **genuinely provided and guaranteed by the directory**, rather than assuming `uid` or the DN is always immutable.

## 9. Common Mistakes with javax.naming.Name and LdapName

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `dn.get(0)` returns `dc=org` instead of `uid=...` | Confusing JNDI order with DN string order | The entry's RDN is at `get(size - 1)` |
| `InvalidNameException` when username contains a comma | Concatenating input directly into a DN string | Build RDNs via `Rdn` or `LdapNameBuilder.add(type, value)` |
| LDAP search finds no entry even though DN parses cleanly | DN syntax is valid, but entry doesn't exist, base/scope is wrong, or permissions are lacking | Check DIT, base, ACLs, and server data |
| Lookup by `uid=...` targets the wrong entry | Actual DN uses `cn=...` or user lives in another OU | Search for the actual DN by attribute before calling lookup |
| DN has duplicated base | Passing a full DN to an API expecting a relative DN | Standardize the DN contract at the adapter layer |
| Checking parent-child with `String.endsWith(...)` | Fails to account for escaping and component boundaries | Parse into `LdapName` and check `startsWith(base)` |
| After modifying `Name`, map/cache behaves unexpectedly | Using a mutable object as a key or sharing references | Clone or store a stable representation |
| Manually assembling LDAP filters from DN/username | Confusing DN escaping with filter escaping | Use `LdapQueryBuilder`/parameterized filters |
| Modifying only the `@Id` field without moving the entry | Changing a DN requires an LDAP rename/ModifyDN | Use the appropriate rename API and verify permissions |
| Logging full DNs in logs/metrics | Exposes tree structure, OUs, or personal identifiers | Mask/hash identifiers appropriately; limit logging and cardinality |

## 10. Testing DN Representations

Parsers and builders can be verified with unit tests **without an LDAP connection**, whereas lookup, rename, and schema behavior must be tested against a directory.

### 10.1. JUnit 5: Component Ordering and Escaping

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class LdapNameTest {

    @Test
    void ldapComponentsAreIndexedFromTheRoot() throws Exception {
        LdapName dn = new LdapName(
            "uid=an.nguyen,ou=people,dc=example,dc=org"
        );

        assertEquals(4, dn.size());
        assertEquals("dc=org", dn.get(0));
        assertEquals("uid=an.nguyen", dn.get(dn.size() - 1));
        assertEquals(
            "ou=people,dc=example,dc=org",
            dn.getPrefix(dn.size() - 1).toString()
        );
    }

    @Test
    void builderKeepsCommaInsideRdnValue() throws Exception {
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "an,qa")
            .build();

        LdapName parsed = new LdapName(dn.toString());

        assertEquals(2, parsed.size());
        assertEquals("an,qa",
            parsed.getRdn(parsed.size() - 1).getValue());
    }

    @Test
    void extractsRelativeDnBelowExpectedBase() throws Exception {
        Name base = new LdapName("dc=example,dc=org");
        Name full = new LdapName(
            "uid=an.nguyen,ou=people,dc=example,dc=org"
        );

        assertTrue(full.startsWith(base));
        assertEquals(
            "uid=an.nguyen,ou=people",
            full.getSuffix(base.size()).toString()
        );
    }
}
```

These tests verify **DN syntax and structure inside the JVM**. They do not prove that an entry with that DN exists or that an LDAP account has permission to act on it.

### 10.2. Integration Testing Against an LDAP Server

For a test directory with base `dc=example,dc=org` and entry `uid=an.nguyen,ou=people`:

1. Use `LdapNameBuilder` to construct a **relative DN**; test lookup with `LdapTemplate`.
2. Verify the returned DN matches the expected entry and `@Id Name` mapping.
3. Test usernames containing commas, plus signs, or backslashes (if allowed by policy/schema); verify creation and lookup with properly escaped DNs.
4. Create an `inetOrgPerson` entry with required `cn` and `sn`; verify schema enforcement.
5. Test rename/move on a test entry with an appropriately privileged account, then verify both old and new DNs.
6. Test accounts lacking read permission, wrong base, and invalid TLS to verify the application classifies errors accurately.

Use **synthetic data**, a dedicated/embedded LDAP server as appropriate, and verified TLS connections. Never run create/delete/rename tests against a production directory.

## 11. Self-Check Questions

Suppose you have the DN:

```text
uid=mai,ou=engineering,ou=people,dc=example,dc=org
```

And `ContextSource` has base `dc=example,dc=org`.

**Question A.** What RDN is `new LdapName(dnText).get(0)`? What index is the most specific RDN?

**Question B.** Write the DN relative to the `ContextSource` base.

**Question C.** A user inputs `mai,ops`; why must you not concatenate `"uid=" + input` directly into a DN?

**Question D.** Why is a successful parse by `new LdapName(...)` not enough to conclude the LDAP server has a matching entry?

**Question E.** When you need to find a user by `uid` without knowing the actual DN, which operation should you prefer?

### Suggested Answers

- **A:** `get(0)` returns `dc=org`. The name has 5 components, and the RDN `uid=mai` is at `get(4)` or `getRdn(4)`.
- **B:** `uid=mai,ou=engineering,ou=people`.
- **C:** An unescaped comma acts as an RDN delimiter; use `Rdn` / `LdapNameBuilder.add("uid", input)`.
- **D:** The parser only validates formatting; entry existence, schema compliance, and read permissions belong to the LDAP server.
- **E:** Use an LDAP search with a safely escaped filter, such as `LdapQueryBuilder.where("uid").is(loginId)`, then obtain the DN of the found entry.

## 12. Key Takeaways

- **`javax.naming.Name`** is JNDI's naming interface; **`javax.naming.ldap.LdapName`** is the implementation for structured LDAP DNs; **`Rdn`** represents one component of a DN.
- A DN string is written from **most specific RDN to root RDN**, whereas JNDI's `Name` indexing runs **from root to most specific RDN**.
- Use **`Rdn`/`LdapNameBuilder` to construct DNs**, avoiding string concatenation from input. For **LDAP filters**, use the dedicated query API for proper escaping.
- Distinguish **full DN, relative DN, and base DN** across `ContextSource`/`LdapTemplate` APIs; identifying an entry via `@Id Name` is not the same as searching by the `uid` attribute.
- Unit tests can verify parsers/builders; the **actual directory** determines whether an entry exists, conforms to schema, can bind, and grants read/write permissions.

## References

1. [Java SE API — javax.naming.Name](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/Name.html).
2. [Java SE API — javax.naming.ldap.LdapName](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/LdapName.html).
3. [Java SE API — javax.naming.ldap.Rdn](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/Rdn.html).
4. [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html).
5. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
6. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/).
7. [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html).
8. [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
