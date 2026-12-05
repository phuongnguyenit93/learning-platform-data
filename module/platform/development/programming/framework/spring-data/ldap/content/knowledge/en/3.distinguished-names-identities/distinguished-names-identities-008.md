# Multi-Valued RDNs and Their Impact on Identity Parsing

> **Chapter:** Distinguished Names and Identities  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory via Spring Data LDAP, mapping hierarchical entries to Java, understanding DNs, objectClass, schemas, and querying with repositories/LdapTemplate.

A **Relative Distinguished Name (RDN)** does not have to contain only a single attribute–value pair. An RDN can consist of multiple **Attribute Value Assertions (AVAs)** joined by a plus sign `+`. Example:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
~~~

In this DN, `cn=Tran Thi Lan+uid=lan` is **one single RDN**, composed of two AVAs: `cn=Tran Thi Lan` and `uid=lan`. The RDNs `ou=people`, `dc=example`, and `dc=org` are the subsequent parent components.

A multi-valued RDN differs from a multi-valued attribute:

~~~ldif
telephoneNumber: +84 28 1234 5678
telephoneNumber: +84 90 111 2222
~~~

Here the entry has one `telephoneNumber` attribute with two values. In a multi-AVA RDN, multiple attribute/value pairs participate together to form **one name component**. This distinction affects DN parsing, identity extraction, entry creation, renaming, and Java mapping.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish single-AVA RDNs, multi-AVA RDNs, multi-RDN DNs, and multi-valued attributes.
2. Read DNs of the form `cn=Lan+uid=lan,ou=people,dc=example,dc=org`.
3. Understand the role of `+`, `,`, and escaping under RFC 4514.
4. Use `javax.naming.ldap.LdapName` and `Rdn` to parse DNs.
5. Extract all AVAs from an RDN using `Rdn.toAttributes()`.
6. Build multi-AVA DNs with structured APIs and validate schemas/naming attributes.
7. Understand impacts on identity, search, rename, repositories, and LDAP authentication.
8. Write unit tests and integration tests for multi-valued RDNs, AVA ordering, and special characters.

## 2. Structure of DN, RDN, and AVA

A DN is a sequence of RDNs from the most specific entry progressing toward the root:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
|---------------------| |---------| |---------| |-----|
       RDN 1              RDN 2       RDN 3      RDN 4
         \________________ Entry DN __________________/
~~~

- **DN (Distinguished Name):** the entry's distinguished name in the Directory Information Tree (DIT).
- **RDN (Relative Distinguished Name):** the entry's name component relative to its parent entry.
- **AVA (Attribute Value Assertion):** an attribute type and attribute value pair participating in forming an RDN.
- **Multi-valued RDN:** an RDN with multiple AVAs, represented using `+`.

~~~text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
   ^^^^^^ ^^^^^^
   AVA 1  AVA 2
   \___________/
      One RDN
~~~

| Part | Kind | Meaning |
|---|---|---|
| `cn=Lan` | First AVA | Common name participating in naming |
| `uid=lan` | Second AVA | UID also participating in naming |
| `cn=Lan+uid=lan` | One RDN | Entry name relative to parent OU |
| `ou=people` | Parent RDN | Entry resides under OU people |
| `dc=example`, `dc=org` | Parent RDNs | Domain components |
| Entire string | DN | Entry's name in the DIT |

**Plus signs and commas are not interchangeable:**

~~~text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
        ^ '+' sign: two AVAs within the same RDN
                      ^ ',' sign: starts the next parent RDN
~~~

Comparison:

| Representation | Structure |
|---|---|
| `cn=Lan+uid=lan,ou=people,dc=example,dc=org` | First RDN has two AVAs; followed by OU and domain |
| `cn=Lan,uid=lan,ou=people,dc=example,dc=org` | First RDN is cn; next RDN is uid; then OU and domain |

The second string describes an entry with one more RDN level; it is **not** equivalent to the multi-valued RDN in the first string.

## 3. Multi-Valued RDN vs. Multi-Valued Attribute

~~~ldif
dn: cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Tran Thi Lan
uid: lan
sn: Tran
telephoneNumber: +84 28 1234 5678
telephoneNumber: +84 90 111 2222
~~~

The entry above has:

- A first RDN containing two AVAs: `cn=Tran Thi Lan` and `uid=lan`.
- Attribute `cn` whose value is used in the RDN.
- Attribute `uid` whose value is used in the RDN.
- Attribute `telephoneNumber` with two values that do not participate in the RDN.

| Characteristic | Multi-Valued RDN | Multi-Valued Attribute |
|---|---|---|
| Composition | Multiple AVAs within the same RDN | One attribute type with multiple values |
| Separator | `+` between AVAs | Multiple attribute lines in LDIF |
| Scope | Entry name component | Entry data |
| Role | Participates in naming/location | Stores data per schema |
| Example | `cn=Lan+uid=lan` | Two `telephoneNumber` lines |

AVAs in the RDN correspond to attribute values of the named entry. When creating an entry with RDN `cn=Tran Thi Lan+uid=lan`, the entry's data must include the corresponding `cn` and `uid` values, and those attributes must be valid under the schema/objectClass. Do not send a DN with two AVAs while omitting the naming attributes from the entry.

## 4. Why Use Multi-Valued RDNs?

A multi-valued RDN can be useful when one name component needs to combine multiple attributes to distinguish sibling entries.

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
cn=Tran Thi Lan+uid=lan2,ou=people,dc=example,dc=org
~~~

Two entries share the same CN but differ in UID. The UID AVA adds a distinguishing component inside the RDN. This is an example of **compound naming**.

You might consider a multi-valued RDN when:

- Display names are not unique within the same OU.
- The system wants RDNs to show both a readable name and an identifier code.
- An existing directory already enforces a multi-AVA naming contract.
- An integrated system requires preserving a specific DN structure.

However, a multi-valued RDN is not the default choice. If `cn` can change when an employee changes their name, the RDN must change as well. If you only need a stable identifier, an RDN based on a rarely changing code is usually simpler.

**An RDN with multiple AVAs does not create two independent keys for the entry.** It creates a single RDN made of multiple parts.

## 5. RDN Order and AVA Order

Distinguish two kinds of ordering:

1. **RDN order in a DN is structurally significant.** The leftmost RDN identifies the most specific entry; rightmost RDNs identify parents and root.
2. **AVA order within an RDN carries no priority.** AVAs form a set; display order can differ while representing the same RDN.

Example:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
uid=lan+cn=Tran Thi Lan,ou=people,dc=example,dc=org
~~~

These two strings represent the same set of AVAs in the first RDN. Do not treat `cn` as the "primary AVA" merely because it appears before the plus sign.

Conversely, you cannot arbitrarily reorder RDNs in a DN:

~~~text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
cn=Lan+uid=lan,dc=example,dc=org,ou=people
~~~

These two strings no longer describe the same tree structure.

### Indexing of LdapName.getRdn

Java JNDI `LdapName` stores components **from right to left**: index 0 is the rightmost (least specific) RDN. Given the DN:

~~~text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
~~~

| JNDI Index | RDN |
|---:|---|
| 0 | `dc=org` |
| 1 | `dc=example` |
| 2 | `ou=people` |
| 3 | `cn=Lan+uid=lan` |

The most specific entry's RDN is `name.getRdn(name.size() - 1)`, not `getRdn(0)`.

## 6. Escaping in Multi-Valued RDNs Under RFC 4514

In DN representation, an unescaped plus sign separates AVAs within the same RDN. If a plus sign is part of a value, it must be escaped.

~~~text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
~~~

This RDN has two AVAs: `cn=Lan` and `uid=lan`.

~~~text
cn=Lan\+Security+uid=lan,ou=people,dc=example,dc=org
~~~

The CN AVA has value `Lan+Security`; the escaped plus sign does not create a new AVA. The second AVA remains `uid=lan`.

Characters requiring handling in DN representation:

| Character in Value | Example Representation |
|---|---|
| Comma `,` | `\,` |
| Plus sign `+` | `\+` |
| Double quote `"` | `\"` |
| Backslash `\` | `\\` |
| Less-than/greater-than `<`, `>` | `\<`, `\>` |
| Semicolon `;` | `\;` |
| Equals `=` | `\=` |
| Leading/trailing spaces | Escaped per RFC |
| Leading `#` in value | Escaped |
| NUL | Hex form `\00` |

Example of a CN containing both a literal comma and a literal plus sign:

~~~text
cn=Lan\, An\+Security+uid=lan,ou=people,dc=example,dc=org
~~~

The RDN contains:

- AVA `cn` with value `Lan, An+Security`.
- AVA `uid` with value `lan`.

Do not write custom parsers with `split("+")` or `split(",")`. Characters may be escaped or hex-encoded; separators only carry structural meaning in the right syntactic context.

### DN Escaping Differs from Filter Escaping

RFC 4514 specifies DN strings; RFC 4515 specifies LDAP search filter strings. Do not share one escape function for both.

For example, in filter `(uid=lan\2a)`, `\2a` represents a literal asterisk under RFC 4515. In a DN, RDN value escaping rules under RFC 4514 apply. Use `LdapNameBuilder` to construct DNs and `LdapQueryBuilder` to construct filters.

## 7. Parsing DNs with LdapName and Rdn

Avoid:

~~~java
String[] rdns = dn.split(",");
String firstRdn = rdns[0];
String[] pairs = firstRdn.split("\\+");
~~~

These fail when a DN contains escaped commas/plus signs, backslashes, hex escapes, or values with multiple equals signs.

Use the JNDI API:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName name = new LdapName(
        "cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org");

Rdn entryRdn = name.getRdn(name.size() - 1);

System.out.println(entryRdn.size()); // 2 AVAs
System.out.println(entryRdn.toAttributes());
~~~

`LdapName` parses the string into a DN structure; `Rdn` represents one RDN and `size()` reports the number of AVAs. To read all AVAs, call `toAttributes()` and iterate over each attribute/value.

### Extracting an AVA by Attribute Type

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class RdnReader {

    private RdnReader() {
    }

    public static String requiredSingleValue(
            LdapName dn, String attributeType)
            throws NamingException {

        if (dn == null || dn.isEmpty()) {
            throw new IllegalArgumentException("DN is required");
        }

        Rdn entryRdn = dn.getRdn(dn.size() - 1);
        Attributes avas = entryRdn.toAttributes();
        Attribute attribute = avas.get(attributeType);

        if (attribute == null || attribute.size() != 1) {
            throw new IllegalArgumentException(
                    "RDN must contain one " + attributeType + " AVA");
        }

        Object raw = attribute.get();
        if (!(raw instanceof String value)) {
            throw new IllegalArgumentException(
                    "Expected text RDN value for " + attributeType);
        }
        return value;
    }
}
~~~

This method fetches the most specific RDN and looks up the AVA by attribute name without relying on position before or after `+`. It requires exactly one value for the chosen attribute; if missing or wrong type, it throws an error.

If you need to read all AVAs, iterate `Attributes.getAll()` and `Attribute.getAll()`. Always close `NamingEnumeration`:

~~~java
Attributes avas = entryRdn.toAttributes();
NamingEnumeration<? extends Attribute> all = avas.getAll();

try {
    while (all.hasMore()) {
        Attribute attribute = all.next();
        System.out.println(attribute.getID());

        NamingEnumeration<?> values = attribute.getAll();
        try {
            while (values.hasMore()) {
                Object value = values.next();
                // Check type before mapping to DTO.
            }
        } finally {
            values.close();
        }
    }
} finally {
    all.close();
}
~~~

This traversal assumes `entryRdn` was already retrieved from `LdapName` as in the earlier example. Never log sensitive AVAs in production logs merely for debugging.

## 8. Building Multi-Valued RDNs with Java APIs

JNDI provides the `Rdn(Attributes)` constructor. Each attribute in the `Attributes` set becomes an AVA of the RDN.

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.Rdn;
import org.springframework.ldap.support.LdapNameBuilder;

BasicAttributes avas = new BasicAttributes(true);
avas.put(new BasicAttribute("cn", "Tran Thi Lan"));
avas.put(new BasicAttribute("uid", "lan"));

Rdn compoundRdn = new Rdn(avas);

Name relativeDn = LdapNameBuilder
        .newInstance("ou=people")
        .add(compoundRdn)
        .build();
~~~

The resulting DN is structurally equivalent to:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people
~~~

The order of AVAs in the generated string may vary depending on how the library formats or sorts them. When verifying equivalence, parse both DNs into `LdapName` and compare structurally instead of relying on `String.equals(...)`.

If `ContextSource` has base `dc=example,dc=org`, the relative DN passed to `LdapTemplate` is typically:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people
~~~

The full DN used as an external reference is:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
~~~

Do not append the base twice. Always determine whether an input is an RDN, a relative DN, or a full DN before using it.

## 9. Schema and Naming Attributes

Each AVA uses a validly defined attribute type; its value must conform to the syntax/matching rule. The entry must satisfy the directory's object classes and schema constraints.

For `inetOrgPerson`:

- `cn` is a MUST attribute inherited from `person`.
- `sn` is also a MUST attribute of `person`.
- `uid` is allowed under the `inetOrgPerson` schema.
- The RDN `cn=Tran Thi Lan+uid=lan` is valid only when the server allows these attribute types and the entry holds the corresponding naming values.

~~~ldif
dn: cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Tran Thi Lan
uid: lan
sn: Tran
~~~

Do not see `uid` in the RDN and assume the entry can omit `cn`. `person` still requires `cn` and `sn`. If an attribute type is not permitted by the object class, an appropriate class/schema must be added through directory administration.

### Naming Values and Modify Operations

Values used in an RDN are part of the entry's name. Do not use a regular Modify operation to delete a value currently required for the RDN. LDAP defines result code `notAllowedOnRDN (67)` for operations that violate naming rules. To change an RDN, use **ModifyDN**/rename and check `deleteOldRDN` semantics.

How a server handles naming values should be tested on the actual LDAP product; do not assume every server automatically adds or removes attributes in the exact same way.

## 10. Impact on Business Identity

A multi-valued RDN can turn an identity into a combination of AVAs:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
~~~

If `cn` changes when an employee changes their name, the RDN must be changed via ModifyDN. This impacts:

- DNs stored in group `member` attributes.
- DN patterns in Spring Security LDAP.
- DN-keyed caches.
- Audit logs or integrated systems storing full DNs.
- External applications using the DN as a reference key.
- Synchronization and cross-OU migration workflows.

Avoid using a frequently changing attribute as a long-term naming component unless you have a rename and reference-update workflow.

An alternative is using a stable RDN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

The display name `cn` still resides in the entry and can change without necessarily changing the DN. The choice depends on organizational naming requirements.

### Scope of Uniqueness

A full DN must uniquely identify one entry in the DIT. However, `uid=lan` alone is not necessarily unique directory-wide; two different OUs can hold the same UID. RDN uniqueness is evaluated within sibling entries under the same parent and directory rules. If a business identity must be organization-wide unique, you need a stable key and a dedicated uniqueness policy.

## 11. Parsing Identity: Do Not Pick the First AVA

A common mistake:

~~~java
String identity = dn.split(",")[0].split("=")[1];
~~~

For DN `cn=Tran Thi Lan+uid=lan,ou=people,...`, this code returns incorrect data because plus signs and equals signs are part of the structure. It also breaks when CN contains an escaped comma.

Do not assume `Rdn.getType()` or `getValue()` represents the entire multi-valued RDN. If you need the UID, request the `uid` attribute type from the AVA set:

~~~java
LdapName dn = new LdapName(
        "cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org");

String uid = RdnReader.requiredSingleValue(dn, "uid");
String cn = RdnReader.requiredSingleValue(dn, "cn");
~~~

This yields `uid=lan` and `cn=Tran Thi Lan`, regardless of the order in which AVAs are displayed.

If you need a business identity, decouple it from the full DN:

~~~java
public record PersonIdentity(
        String uid,
        String organizationalUnit) {
}
~~~

UID is the business identifier per the application contract; DN is the entry's name/location in the directory. A move/rename can change the DN without necessarily changing the UID.

## 12. Finding Entries by Attribute with Spring LDAP

If the goal is finding by UID, it is usually better to search on the `uid` attribute instead of manually parsing DNs:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<PersonSummary> findByUid(
        LdapTemplate ldapTemplate, String uid) {

    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

    return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<PersonSummary>) attrs ->
                    new PersonSummary(
                            (String) attrs.get("uid").get(),
                            (String) attrs.get("cn").get(),
                            (String) attrs.get("sn").get()));
}
~~~

This is an abbreviated example. A production mapper must verify attribute presence, cardinality, Java types, and data errors. If UID is not unique within the search base, the API must explicitly handle 0, 1, or multiple results.

`LdapQueryBuilder` builds a filter from the UID value without manual string concatenation. Equality semantics are governed by the server's matching rule for `uid`. If you need the entry's full DN, use `ContextMapper`/`DirContextOperations` or ODM as appropriate; do not infer the DN by concatenating fields.

An attribute filter can be:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

To check both CN and UID:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan)(cn=Tran Thi Lan))
~~~

This is a filter over entry attributes, not a syntax for placing a raw plus-delimited RDN string into a filter. Search filters have their own escaping under RFC 4515.

## 13. Mapping with Spring Data LDAP ODM

A Spring Data LDAP entity can store the DN in a `Name` field:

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

    public DirectoryPerson() {
    }

    // Getters/setters as required by ODM.
}
~~~

A multi-valued RDN is preserved in the `dn` field as a structured name. Do not map the entire DN into a `String uid` and discard the remaining AVAs.

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

`findByUid(...)` is a query by the `uid` attribute; it does not mean the DN must consist solely of UID. An entry with DN `cn=Lan+uid=lan,ou=people` can still be found by UID if mapping and schema are correct.

### Caution During Save and Rename

If code changes `cn` on an entity while CN is also an AVA of the RDN, persisting may require ModifyDN rather than a simple attribute update. Do not assume `repository.save(entity)` automatically handles every multi-AVA RDN change.

You need to determine:

- Is the RDN changing?
- Should UID remain in the new RDN?
- How is `deleteOldRDN` handled?
- Should the old AVA value remain as ordinary attribute data?
- Are DN references in groups updated?

Use `LdapTemplate.rename(...)` or controlled ModifyDN when changing an entry's name and test against a test directory.

## 14. Spring Security LDAP and DN Patterns

A simple DN pattern configuration:

~~~java
factory.setUserDnPatterns("uid={0},ou=people");
~~~

assumes the user's DN has the leaf RDN `uid={0}`. If the entry has a multi-valued RDN:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
~~~

then the pattern `uid={0},ou=people` does not match the actual RDN. Do not replace it with an arbitrary pattern if CN can change or contain special characters.

A better approach in many scenarios is to **search for the user by a stable attribute**, obtain the actual DN from the search result, and then bind using that DN. The search should ensure:

- Base DN and scope are restricted.
- Filter combines `objectClass` and an identifier such as `uid`.
- Result is unique within the authentication scope.
- Bind DN comes from the actual entry, not manual assembly.
- ACLs allow reading only the necessary attributes.

Multi-valued RDNs do not prevent LDAP authentication; they invalidate the assumption that "the DN is always `uid=...`". Check Spring Security LDAP configuration for your version.

## 15. ModifyDN and Changing One AVA in an RDN

Current entry:

~~~text
cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
~~~

After renaming, the new RDN could be:

~~~text
cn=Tran Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
~~~

This is an **RDN** change. LDAP ModifyDN lets you specify the new RDN and the `deleteOldRDN` flag to control how old naming values are handled at the protocol level.

Before renaming, verify:

1. The target DN is not already used by another sibling entry.
2. The parent DN is valid and the account has rename permissions.
3. The new AVA is valid per schema.
4. Whether the old CN should be removed via `deleteOldRDN` or retained as historical data.
5. That UID stays in the new RDN if the identifier must remain stable.
6. Whether DN references like `member` are updated by a plugin or migration tool.
7. That caches, audit records, and external consumers storing full DNs are handled.

Do not use a normal Modify operation to delete an AVA currently forming the RDN. Changing an RDN is a ModifyDN operation; the server may return `notAllowedOnRDN (67)` if a Modify attempts to remove a naming value.

## 16. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| Incorrect UID parsed | Taking the first AVA or splitting on plus sign | Use `Rdn.toAttributes()` and look up by type |
| DN split incorrectly | `split(",")` encounters an escaped comma | Parse with `LdapName` |
| Multi-RDN split incorrectly | `split("+")` encounters an escaped plus sign | Parse with `Rdn` |
| Wrong DN comparison | Using `String.equals(...)` across differing representations | Parse into `LdapName`; check server semantics |
| Only one AVA visible | Code assumes single-valued RDN | Use `Rdn.size()` and `toAttributes()` |
| Add fails schema check | Missing naming attribute or MUST attribute | Check AVAs, objectClass, and MUST/MAY |
| Modify removing naming value fails | Using Modify instead of ModifyDN | Use a rename operation |
| Groups lose reference | `member` still holds old DN | Check referential integrity / update DNs |
| Login cannot find user | DN pattern only has `uid={0}` | Use user search and bind with actual DN |
| Save changes DN unexpectedly | ODM/save is not designed as a rename | Separate attribute updates from ModifyDN |
| Search returns multiple entries | UID is not unique within base | Narrow base or enforce business identity rules |
| Plus sign treated as new AVA | Not escaped under RFC 4514 | Use `LdapNameBuilder`/`Rdn` |

## 17. Unit Testing Multi-Valued RDNs

Unit tests should verify: parsing the exact number of AVAs, extracting the right value by attribute type, and independence from AVA display order.

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MultiValuedRdnTest {

    @Test
    void parsesBothAvasFromEntryRdn() throws Exception {
        LdapName dn = new LdapName(
                "cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org");

        Rdn entryRdn = dn.getRdn(dn.size() - 1);

        assertEquals(2, entryRdn.size());

        Attributes avas = entryRdn.toAttributes();
        Attribute cn = avas.get("cn");
        Attribute uid = avas.get("uid");

        assertEquals("Tran Thi Lan", cn.get());
        assertEquals("lan", uid.get());
    }

    @Test
    void avaOrderDoesNotChangeRdnIdentity() throws Exception {
        LdapName first = new LdapName(
                "cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org");

        LdapName second = new LdapName(
                "uid=lan+cn=Tran Thi Lan,ou=people,dc=example,dc=org");

        assertEquals(first, second);
    }

    @Test
    void escapedPlusRemainsInsideAttributeValue() throws Exception {
        Rdn rdn = new Rdn("cn=Lan\\+Security+uid=lan");

        assertEquals(2, rdn.size());
        assertEquals("Lan+Security", rdn.toAttributes()
                .get("cn").get());
        assertEquals("lan", rdn.toAttributes()
                .get("uid").get());
    }

    @Test
    void commaInsideValueIsNotAnotherRdn() throws Exception {
        LdapName dn = new LdapName(
                "cn=Lan\\, An+uid=lan,ou=people,dc=example,dc=org");

        assertEquals(4, dn.size());
        Rdn entryRdn = dn.getRdn(dn.size() - 1);

        assertEquals("Lan, An", entryRdn.toAttributes()
                .get("cn").get());
    }
}
~~~

The `avaOrderDoesNotChangeRdnIdentity` test verifies JNDI `LdapName.equals(...)` behavior on the current Java runtime. This is client-side name structure comparison; it **does not replace** schema-specific matching rules and directory server behavior.

## 18. Integration Testing with an LDAP Directory

Unit tests verify the parser; only a directory server confirms schema, naming, Add, and ModifyDN behavior. Use an isolated test directory with the corresponding schema.

LDIF fixture:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: cn=Tran Thi Lan+uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Tran Thi Lan
uid: lan
sn: Tran
~~~

| Scenario | Operation | Result to Verify |
|---|---|---|
| Add multi-valued RDN | Create entry with CN+UID in RDN | Server accepts if schema/naming permits |
| Missing naming attribute | Omit UID or CN from entry | Server enforces naming/schema rules |
| AVA disallowed by schema | Use invalid attribute type | Schema validation fails |
| Search by UID | Filter `(uid=lan)` | Locates the right entry |
| Different AVA order | Parse DN with reversed AVA order | Client recognizes the same RDN |
| Escaped plus | CN contains literal plus sign | Does not create an extra AVA |
| Rename CN | ModifyDN with new RDN | DN changes; naming values handled per `deleteOldRDN` |
| Remove naming value via Modify | Attempt to delete CN belonging to RDN | Server rejects if rule violated |
| Group membership | Store full DN in `member` | Group references the right entry |
| Authentication | Search user by UID then bind actual DN | Authenticates via user-search flow |
| ACL | Bind account without rename permission | Server rejects operation |

Never attempt writing schema-invalid entries in production. Add/ModifyDN outcomes depend on server, schema, ACLs, naming contexts, and referential integrity.

## 19. Security and Identity Design

Multi-valued RDNs do not change core LDAP security principles:

- Do not accept arbitrary DNs from clients for lookup/Modify/Delete; accept a validated business identifier and construct the DN inside an allowed branch.
- Use `LdapNameBuilder` and `LdapQueryBuilder` in their proper contexts; never concatenate DNs/filters from input.
- Verify UID within the search base and handle multiple results; do not arbitrarily pick the first entry when identities collide.
- Restrict service accounts by OU and operation; rename privileges are often more sensitive than read privileges.
- Do not log full DNs or sensitive AVAs unnecessarily.
- Use LDAPS/StartTLS with certificate verification and protect bind credentials.
- Do not use `cn` or display names as the sole authentication factor when they can collide or change.
- When a DN changes, check caches, group references, sessions, and external systems outside the directory.

**A DN is a name/position in the DIT, not necessarily a durable business key.** An application should define its own business identity, such as a UID or employee ID with uniqueness rules, and map it to the current DN. This allows changing OUs or RDNs without forcing every dependent system to change user keys.

## 20. Hands-On Exercise

**Context:** An HR directory stores users under `ou=people`. The integration team receives DNs of the form `cn=Full Name+uid=login,ou=people,...` and needs to find users, update profiles, and manage groups using Spring Data LDAP.

Perform on a test LDAP directory:

1. Create an `inetOrgPerson` entry with DN `cn=Tran Thi Lan+uid=lan,ou=people,...`, ensuring AVAs and MUST attributes are present.
2. Parse the DN with `LdapName`, fetch the most specific RDN, and verify `Rdn.size() == 2`.
3. Use `Rdn.toAttributes()` to extract CN and UID by attribute type.
4. Build a DN with reversed AVA order; verify no dependency on the first AVA.
5. Test a CN containing a literal comma and plus sign; parse with JNDI.
6. Write a unit test proving string splitting is not a safe parser.
7. Build an RDN from `BasicAttributes` and `Rdn(Attributes)`, then append it to a DN using `LdapNameBuilder`.
8. Create the entry using `LdapTemplate.bind(...)`; verify `objectClass` and naming values.
9. Write `LdapTemplate.search(...)` filtering by UID rather than parsing DNs to locate users.
10. Map the entry to an entity with `@Id Name dn` and test a repository finder by UID.
11. Change CN using ModifyDN; inspect `deleteOldRDN` and old/new CN values.
12. Update `groupOfNames.member` with the full DN; verify after renaming.
13. Test authentication via user search instead of a UID-only DN pattern.
14. Write integration tests for Add, Search, ModifyDN, group references, and ACLs.
15. Propose a way to store business identity independently of the DN to support renames and OU moves.

**Completion criteria:** distinguish AVAs from multi-valued attribute values; parse multi-AVA RDNs properly; avoid relying on display order; build DNs safely; handle renames and preserve references/identities in Spring Data LDAP.

## 21. Summary and References

A multi-valued RDN is **one RDN containing multiple AVAs**, typically separated by `+`. The AVAs participate together in naming the entry; AVA order is not a priority order. Commas `,` separate RDNs in a DN, whereas an escaped plus sign is simply data inside an AVA value.

In Java/Spring Data LDAP:

- Parse with `LdapName` and `Rdn`, without splitting strings on commas or plus signs.
- Use `Rdn.toAttributes()` to retrieve AVAs by attribute type.
- Use `LdapNameBuilder` to build DNs and distinguish relative DNs from full DNs.
- Verify schema, naming attributes, and `objectClass` during Add/ModifyDN.
- Decouple business identity from the DN if entries can be renamed or moved.
- Test against a real directory server for schema, ACLs, group references, and authentication.

References:

- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN, RDN, AVA, and escaping.
- [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, entry, attribute type, objectClass, and naming.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add, Modify, ModifyDN, Delete, and naming values.
- [Java SE — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html): parsing, manipulating, and comparing DNs.
- [Java SE — Rdn](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html): RDNs and converting to Attributes.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapNameBuilder`, `LdapTemplate`, queries, and mapping.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `@Entry`, `@Id`, and repositories.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter escaping, distinct from RFC 4514 DN escaping.
