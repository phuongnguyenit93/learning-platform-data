# Comparing DNs Semantically Instead of Arbitrary String Normalization

The two strings below look different:

~~~text
CN=Lan Nguyen,OU=People,DC=example,DC=org
cn=Lan Nguyen, ou=People, dc=example, dc=org
~~~

RFC 4514 does not define a single canonical DN string. RFC 4517 specifies DN comparison under the `distinguishedNameMatch` matching rule: RDN order is significant, AVA order within the same multi-valued RDN is not significant, and AVA values are compared using the equality matching rule of their respective attribute types.

This lesson belongs to the **Distinguished Names and Identities** chapter of the `SPRING_DATA_LDAP` module. It focuses on structural DN parsing, semantic comparison, escaping, JNDI `LdapName`/`Rdn`, and the limitations of Java-side comparison.

## 1. Learning Objectives

- Distinguish a DN string from its RDN/AVA structure.
- Explain RDN ordering and AVA ordering.
- Use `javax.naming.ldap.LdapName` and `Rdn`.
- Understand the `distinguishedNameMatch` matching rule.
- Distinguish JNDI `equals` from schema-aware equality on the LDAP server.
- Check child DNs against a base DN.
- Avoid arbitrarily lowercasing, trimming, splitting, or sorting DN strings.
- Distinguish DN escaping from filter escaping.
- Recognize that a DN can change when an entry is renamed or moved.

## 2. A DN Is a Structure; a String Is Only a Representation

A DN (Distinguished Name) identifies an entry in the directory tree. Example:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

It can be read structurally as:

~~~text
DN
├── RDN: uid=lan
├── RDN: ou=people
├── RDN: dc=example
└── RDN: dc=org
~~~

Each RDN (Relative Distinguished Name) consists of one or more AVAs (Attribute Value Assertions). An AVA is an attribute type and attribute value pair.

| Layer | Example | Role |
|---|---|---|
| DN string | `uid=lan,ou=people,dc=example,dc=org` | Text representation |
| DN structure | Sequence of RDNs containing AVAs | Parsed name |
| Matching semantics | `distinguishedNameMatch` | Determines equality |

A DN is not simply a comma-delimited sentence. Commas can reside inside escaped values; plus signs can separate multiple AVAs within the same RDN; values can use hex escapes or binary representations. Therefore, splitting on commas is not a DN parser.

## 3. RDN Order in a DN Is Significant

Consider two names:

~~~text
uid=lan,ou=people,dc=example,dc=org
ou=people,uid=lan,dc=example,dc=org
~~~

They contain the same text segments, yet their RDN order differs. The first name represents an entry with UID Lan inside OU people. The second describes a different hierarchy.

For a DN of the form `uid=lan,ou=people,dc=example,dc=org`:

- The leftmost RDN is typically the leaf RDN of the entry being identified.
- The rightmost RDN is closer to the root.
- Subsequent RDNs progress toward the naming context/root.

RFC 4517 requires two DNs to have the same number of RDNs and equivalent corresponding RDNs at each position. Never sort all RDNs alphabetically before comparing.

| DN A | DN B | Conclusion |
|---|---|---|
| `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=people,dc=example,dc=org` | Same structure |
| `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=engineering,dc=example,dc=org` | Different OU RDN |
| `uid=lan,ou=people,dc=example,dc=org` | `ou=people,uid=lan,dc=example,dc=org` | Different RDN order |
| `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=people,dc=other,dc=org` | Different naming context |

## 4. AVA Order Within a Multi-Valued RDN Is Not Significant

An RDN can contain multiple AVAs separated by a plus sign:

~~~text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
~~~

The following two strings represent the same set of AVAs in the first RDN:

~~~text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
uid=lan+cn=Lan Nguyen,ou=people,dc=example,dc=org
~~~

Under `distinguishedNameMatch`, AVAs within the same RDN are matched by attribute type; the written order of AVAs carries no meaning. This does not permit reordering RDNs across levels of the DN.

## 5. RFC 4514 Does Not Define a Canonical DN String

A common mistake is writing a function like:

~~~java
String normalizeDn(String dn) {
    return dn.trim().toLowerCase();
}
~~~

This function is not valid DN canonicalization. It alters every value uniformly, whereas AVA value semantics depend on the attribute type and matching rules.

RFC 4514 specifies how to convert structured DNs to strings and parse strings back. The standard explicitly states there is no single canonical string representation; equality comparison must follow `distinguishedNameMatch` from RFC 4517.

Representations that may differ yet still parse into equivalent structures include: uppercase/lowercase attribute types, valid whitespace around delimiters, special characters escaped via backslash-character or hex, equivalent UTF-8 hex representations, and AVAs in a multi-valued RDN appearing in different text orders.

Conversely, lowercasing cannot fix an incorrectly ordered RDN structure.

## 6. Escaping in DNs: Parse Before Comparing

RFC 4514 specifies how to escape special characters inside DN values.

| Character in Value | Possible Representation |
|---|---|
| Comma `,` | `\,` or `\2C` |
| Plus sign `+` | `\+` or `\2B` |
| Double quote `"` | `\"` or hex form |
| Backslash | `\\` or `\5C` |
| Semicolon `;` | `\;` or `\3B` |
| Less-than/greater-than `<` and `>` | `\<` or `\>` (hex form may also be used) |
| Equals `=` | May be escaped as `\=` or `\3D` |
| Leading/trailing whitespace | Escaped per RFC 4514 rules |
| Leading `#` in value | Escaped per RFC 4514 rules |
| NUL | Use hex escape |

Example of a CN containing a comma:

~~~text
cn=Smith\, Alice,ou=people,dc=example,dc=org
~~~

Or using hex escape:

~~~text
cn=Smith\2C Alice,ou=people,dc=example,dc=org
~~~

Do not strip backslashes or treat every comma as a delimiter. An escaped comma is part of the AVA value, not an RDN boundary.

## 7. Java String Literals Add Another Layer of Escaping

In Java, backslashes of a DN string must themselves be escaped in source code:

~~~java
String dnText =
    "cn=Smith\\, Alice,ou=people,dc=example,dc=org";
~~~

At runtime, `dnText` holds one backslash before the comma. The DN parser then decodes that escape into a comma inside the CN value.

Do not write custom `replace` chains to unescape DNs. Hex escapes, UTF-8 Unicode, and literal backslashes can be corrupted if replaced in arbitrary order. Use a standard parser such as `LdapName`/`Rdn`.

## 8. Unicode, UTF-8, and Binary Values

DNs can contain Unicode, for example:

~~~text
cn=Nguyễn Văn An,ou=people,dc=example,dc=org
~~~

A UTF-8 value can also be represented using hex-escaped octets under RFC 4514. When parsing, what matters is comparing decoded values semantically, not comparing raw escaped strings.

- Unicode strings can have multiple visually identical code point sequences.
- Calling Unicode normalization such as NFC/NFD manually does not automatically match LDAP matching rules.
- Matching rules may apply specific string preparation steps.
- Binary-valued AVAs can be represented as hexstrings with BER-encoded values.
- Do not assume every AVA holds a Java `String`; JNDI `Rdn.getValue()` can return `byte[]` for binary values.

If the directory has custom attributes holding binary data, verify the schema and syntax before writing a comparator.


## 9. Matching Rules Determine DN Equality

RFC 4517 defines `distinguishedNameMatch` with OID `2.5.13.1`. This rule applies when comparing a value with DN syntax against another DN value, such as in DN-referencing attributes like `member` or `manager` when the schema declares the appropriate matching rule.

Two DNs are considered equivalent under this rule when:

1. They have the same number of RDNs.
2. Corresponding RDNs by position are equivalent.
3. Each RDN has the same number of AVAs.
4. AVAs are matched by attribute type; AVA order within the same RDN is insignificant.
5. Values of two AVAs with the same type are compared according to that attribute type's equality matching rule.

The fifth point is critical: equality for `cn` values does not necessarily follow the same rule as a custom attribute with a different matching rule. You cannot conclude "all DN values are case-insensitive" from a single example using `cn`.

### 9.1. Example of Schema Affecting Results

Suppose the schema defines:

- `cn` uses a case-insensitive matching rule.
- `employeeCode` uses a case-sensitive matching rule.

Then uppercase/lowercase differences in `cn` and `employeeCode` AVAs can yield different outcomes under the schema. If a comparator lowercases every AVA indiscriminately, it can erase meaningful distinctions in `employeeCode`.

Illustrative example:

~~~text
employeeCode=AB12,ou=people,dc=example,dc=org
employeeCode=ab12,ou=people,dc=example,dc=org
~~~

Do not assert that these two names are equal. The conclusion depends on the equality matching rule of `employeeCode` in the active schema.

### 9.2. Do Not Confuse DN Matching with Ordinary Attribute Matching

A filter searching for a person by `cn` uses the `cn` attribute's matching rule. A filter searching for groups whose `member` equals a DN uses `member`'s matching rule per the server schema.

~~~text
(cn=Lan Nguyen)
(member=uid=lan,ou=people,dc=example,dc=org)
~~~

The second filter also requires escaping the DN value according to LDAP filter syntax. DN escaping and filter escaping are two separate steps; Section 19 explains this in detail.

## 10. JNDI LdapName: Parsing and Comparing DNs in Java

The JDK provides:

- `javax.naming.ldap.LdapName`: represents a DN as a list of RDNs.
- `javax.naming.ldap.Rdn`: represents an RDN as attribute type/value pairs.

These APIs are built into the `java.naming` module and require no extra Spring dependencies for parsing DNs. See [Java SE 17 LdapName API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html) and [Java SE 17 Rdn API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html).

### 10.1. Parsing and Comparing Two DNs

~~~java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public final class DnComparison {

    private DnComparison() {
    }

    public static boolean sameJndiName(
            String first,
            String second) throws InvalidNameException {

        LdapName left = new LdapName(first);
        LdapName right = new LdapName(second);

        return left.equals(right);
    }
}
~~~

Usage:

~~~java
boolean same = DnComparison.sameJndiName(
    "CN=Lan Nguyen,OU=People,DC=example,DC=org",
    "cn=Lan Nguyen, ou=People, dc=example, dc=org"
);

System.out.println(same);
~~~

Under the semantics documented by the JDK, the parser handles case differences in types and string values, equivalent quoting/escaping/UTF-8 hex forms, as well as AVA ordering within multi-valued RDNs. See [LdapName equality](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/javax/naming/ldap/LdapName.html#equals(java.lang.Object)).

### 10.2. LdapName.equals Is Not Schema-Aware distinguishedNameMatch

This is an essential limitation to keep in mind when comparing DNs in Java.

The JDK Javadoc describes `LdapName`/`Rdn` equality according to the implementation's rules:

- Attribute types are compared case-insensitively.
- String values are compared case-insensitively.
- Equivalent escaping/quoting/UTF-8 hex forms are treated as equal.
- AVA order within a multi-valued RDN is insignificant.

Meanwhile, RFC 4517 `distinguishedNameMatch` compares AVA values using each attribute type's equality matching rule. Therefore, `LdapName.equals()` is a useful structural parsing and comparison tool in Java, but it must not be treated as a full implementation of every LDAP schema's matching semantics. Specifically, for custom attributes with `caseExactMatch` or specialized matching rules, JNDI comparison can disagree with the server.

When schema-authoritative results are needed, let the LDAP server perform comparisons on DN attributes with the appropriate matching rule, or implement a comparator with explicit schema/matching-rule metadata. Never infer an attribute's rule from its display name.

### 10.3. The Parser Does Not Replace Schema Validation

JNDI's Javadoc describes `LdapName` in terms of RFC 2253 syntax, the predecessor replaced by RFC 4514. The parser intentionally accepts a broad range of representations and does not catch every violation of an invalid DN. Nor does the parser query the LDAP server's schema to validate attribute types, object classes, or entry existence permissions.

Thus, successful parsing only proves that JNDI converted the string into a `Name` structure. The directory server remains the authority on whether the DN is valid in a given naming context and schema. When integrating with different directory servers or appliances, include interoperability tests for DNs with Unicode, binary values, attribute descriptors, and special escapes.

## 11. Cases Where JNDI LdapName May Consider Names Equal

Illustrative example under JDK semantics:

~~~java
import javax.naming.ldap.LdapName;

public class DnExamples {

    public static void main(String[] args) throws Exception {
        LdapName a = new LdapName(
            "cn=Smith\\, Alice,ou=people,dc=example,dc=org"
        );

        LdapName b = new LdapName(
            "CN=Smith\\2C Alice, OU=people, DC=example, DC=org"
        );

        System.out.println(a.equals(b));
    }
}
~~~

In Java source, two backslashes before the escape are needed so the runtime string contains one backslash per DN syntax. The example shows the same comma in CN written using character escaping and hex escaping.

A multi-valued RDN example:

~~~java
LdapName first = new LdapName(
    "cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org"
);

LdapName second = new LdapName(
    "UID=lan+CN=Lan Nguyen,OU=people,DC=example,DC=org"
);

boolean same = first.equals(second);
~~~

AVA order changes while the type/value pairs still match.

### 11.1. Cases That Must Not Be Considered Equal

~~~java
LdapName first = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

LdapName differentParent = new LdapName(
    "uid=lan,ou=engineering,dc=example,dc=org"
);

LdapName differentOrder = new LdapName(
    "ou=people,uid=lan,dc=example,dc=org"
);

System.out.println(first.equals(differentParent)); // false
System.out.println(first.equals(differentOrder));   // false
~~~

These are structurally different DNs. Never sort RDNs to turn them into the same name.

## 12. Building DNs from Rdn Instead of String Concatenation

When building DNs dynamically, use `Rdn` and `LdapName`:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class DnBuilderExample {

    public static LdapName personDn(String uid) throws Exception {
        LdapName dn = new LdapName("dc=example,dc=org");
        dn.add(new Rdn("ou", "people"));
        dn.add(new Rdn("uid", uid));
        return dn;
    }

    public static void main(String[] args) throws Exception {
        LdapName dn = personDn("lan,contractor");
        System.out.println(dn);
    }
}
~~~

`Rdn("uid", uid)` accepts an unescaped value as a literal value and produces a valid RDN representation. If UID contains commas, plus signs, backslashes, or special characters, `toString()` escapes them so they are not mistaken for RDN boundaries.

The output looks similar to:

~~~text
uid=lan\,contractor,ou=people,dc=example,dc=org
~~~

Do not write:

~~~java
String dn = "uid=" + uid + ",ou=people,dc=example,dc=org";
~~~

If `uid` contains commas, plus signs, backslashes, or special characters, the concatenated string can parse into a different structure.

### 12.1. Ordering When Adding RDNs to LdapName

`LdapName` numbers RDNs from right to left relative to DN display order. For:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

The JDK defines index 0 as the rightmost RDN (`dc=org`), the next index as `dc=example`, then `ou=people`, and finally `uid=lan`.

Therefore, the snippet:

~~~java
LdapName dn = new LdapName("dc=example,dc=org");
dn.add(new Rdn("ou", "people"));
dn.add(new Rdn("uid", "lan"));
~~~

creates a DN with representation:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

When calling `add`, `remove`, `getRdn`, or `getPrefix`, keep this internal indexing order in mind. See [JDK LdapName class description](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/javax/naming/ldap/LdapName.html).

## 13. Checking Whether a DN Lies Under a Base DN

A common use case is verifying whether an entry lies inside the naming context a service is permitted to access.

Example:

~~~text
Entry DN:
uid=lan,ou=people,dc=example,dc=org

Base DN:
dc=example,dc=org
~~~

In the display string, the base DN is the right-hand suffix. However, `LdapName` stores/indexes RDNs from right to left; therefore `startsWith()` can be used to check the base suffix on the `Name` structure.

~~~java
import javax.naming.ldap.LdapName;

public static boolean isUnderBase(
        LdapName entryDn,
        LdapName baseDn) {

    return entryDn.startsWith(baseDn);
}
~~~

Example:

~~~java
LdapName entry = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

LdapName base = new LdapName(
    "dc=example,dc=org"
);

System.out.println(entry.startsWith(base)); // true
~~~

This can surprise readers because the base sits on the right side of the string. The JDK indexes the rightmost RDN at index 0; `startsWith` checks the prefix of the internal component sequence. See [LdapName startsWith API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html#startsWith(javax.naming.Name)).

### 13.1. Avoid Checking Base with String.endsWith

Avoid:

~~~java
boolean allowed = entryDnText.endsWith(baseDnText);
~~~

String comparison does not understand escaping, case, AVAs, or RDN boundaries. For example, a CN value containing text resembling the base DN can make string checks unreliable. Parse both DNs and compare structurally.

**Security note:** checking the suffix via `LdapName.startsWith()` is purely a structural check under JNDI semantics. If the system depends on schema-specific matching rules, attribute type aliases, or special attribute values, add validation against the directory schema and server. Never treat a local comparison as complete authorization when DNs come from untrusted callers.

## 14. Reading RDNs from LdapName

You can iterate through each component:

~~~java
LdapName dn = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

System.out.println("RDN count: " + dn.size());

for (int i = 0; i < dn.size(); i++) {
    System.out.println(i + " -> " + dn.getRdn(i));
}
~~~

Per JDK numbering, the printed order runs from root to leaf:

~~~text
0 -> dc=org
1 -> dc=example
2 -> ou=people
3 -> uid=lan
~~~

`getRdn(size() - 1)` returns the leftmost RDN, typically the entry's naming RDN. `getRdn(0)` returns the rightmost RDN, closer to the root.

### 14.1. Reading AVAs from an RDN

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
    "cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org"
);

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println("AVA count: " + leaf.size());
System.out.println(leaf.toAttributes());
~~~

For multi-valued RDNs, `getType()` and `getValue()` are convenience methods for one AVA in the RDN. If an RDN has multiple AVAs, do not assume those methods represent the entire RDN. Use `toAttributes()` to inspect all type/value mappings.

## 15. Do Not Normalize Entire DNs by Lowercasing

Why is the following code dangerous?

~~~java
String key = dn.toLowerCase();
~~~

Several issues:

1. Alters AVA values even when an attribute's matching rule may be case-sensitive.
2. Fails to parse escaped commas and plus signs.
3. Fails to decode hex escapes.
4. Fails to recognize multiple AVAs within a single RDN.
5. Does not know attribute descriptor aliases or schema mappings.
6. Fails to apply proper Unicode preparation/matching rules.
7. Fails to detect invalid RDN ordering.
8. Does not produce a canonical representation under RFC 4514.

Likewise, the following operations are not valid canonicalization either:

- Trimming the entire string.
- Removing all spaces.
- Collapsing multiple spaces into one.
- Sorting all RDNs alphabetically.
- Sorting elements after splitting on commas.
- Converting hex escapes to characters using regex.
- Unicode-normalizing all AVAs with a single blanket rule.
- Converting attribute types from descriptors to OIDs via an ad-hoc map out of sync with the schema.

If your goal is simply to detect whether two strings can represent the same DN under JNDI semantics, parse with `LdapName` and compare. If your goal is schema-compliant matching, use the server's matching rules or a schema-specific comparator.

## 16. DN and Durable Identity: Entries Can Be Renamed

A DN identifies an entry's position in the directory tree. If an entry is renamed or moved to another OU, its DN changes:

~~~text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan,ou=engineering,dc=example,dc=org
~~~

The entry may still be the same business object, yet the new DN differs from the old DN. An application storing the DN as an external primary key can retain stale references after the entry is moved.

RFC 4530 defines the operational attribute `entryUUID`: a server-assigned UUID for an entry, immutable across the entry's lifetime per the specification and useful for identifying the entry after renames. Support for this attribute depends on the directory server. See [RFC 4530 — entryUUID](https://www.rfc-editor.org/rfc/rfc4530).

In Microsoft Active Directory, systems may use `objectGUID` as a stable identifier under AD's own semantics. Use the identifier actually supported by your directory and ensure appropriate read permissions.

| Value | Role | Can Change on Rename/Move? |
|---|---|---|
| DN | Entry address/location in the tree | Yes |
| RDN | Entry-level name component | Yes |
| `entryUUID` | Server-assigned UUID per RFC 4530 | No per `entryUUID` spec |
| `objectGUID` | Active Directory-specific identifier | Per AD semantics |
| UID/email | Business attributes | May change per organizational policy |

Do not assume UID or email are always immutable. If an application needs a long-lived correlation key, select an immutable identifier appropriate to the directory and business domain.

## 17. Using DNs in Spring LDAP

Spring LDAP uses `Name`/`LdapName` for directory operations. You can parse a DN into an `LdapName` before calling the template.

~~~java
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {

    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonEntry lookupKnownPerson() throws Exception {
        LdapName relativeDn = new LdapName(
            "uid=lan,ou=people"
        );

        return ldapTemplate.lookup(
            relativeDn,
            new PersonAttributesMapper()
        );
    }
}
~~~

The example assumes `ContextSource.base` is configured as `dc=example,dc=org`, so the passed DN is relative. If `ContextSource.base` is empty, pass the full DN appropriate to the directory root. Spring LDAP documents that DNs passed to and received from operations are relative to the base DN when a base is configured. See [Spring LDAP configuration](https://docs.spring.io/spring-ldap/reference/configuration.html).

`PersonEntry` and `PersonAttributesMapper` are illustrative application classes. The snippet only shows passing `LdapName` as a DN; the mapper must read attributes according to the directory schema.

### 17.1. Do Not Use String Comparison on DNs Received from Repositories

If an ODM entity has the field:

~~~java
@Id
private Name dn;
~~~

preserve the `Name`/`LdapName` type across processing layers where appropriate. Do not convert to `String` and compare with `equalsIgnoreCase()` or lowercasing before deciding two references point to the same entry.

When serializing to JSON/APIs, you may output an RFC 4514 DN string for display or transport. Upon receiving it back, parse it into `LdapName` and validate permissions and naming context; never treat a raw string as proof that the caller is authorized to access the entry.

## 18. LdapName Is Mutable: Be Careful When Using It as a Map Key

`LdapName` has structural mutation methods such as `add()` and `remove()`. It is not an immutable value object.

Avoid:

~~~java
Map<LdapName, PersonEntry> people = new HashMap<>();

LdapName dn = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

people.put(dn, person);

dn.remove(dn.size() - 1);

// Hash/equality of the key changed after put.
~~~

If a key is mutated after insertion into a `HashMap` or `HashSet`, the hash structure may fail to find the key in its original bucket.

Safe practices:

- Never mutate an `LdapName` after using it as a key.
- Create a copy before modifying.
- Hold `LdapName` inside an immutable application wrapper.
- If using `String` as a storage key, explicitly specify whether it is a display serialization string or an application-defined canonical key; do not call it an RFC 4514 canonical DN.

Example cloning before adding an RDN:

~~~java
LdapName original = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

LdapName modified = (LdapName) original.clone();
modified.add(new Rdn("ou", "archive"));
~~~

`original` remains unchanged when `modified` is updated.

## 19. DN Escaping Differs from LDAP Filter Escaping

Two commonly confused standards:

| Standard | Used For | Example |
|---|---|---|
| RFC 4514 | Representing/parsing DNs | `cn=Smith\, Alice,ou=people` |
| RFC 4515 | Representing LDAP search filters | `(cn=Smith\2c Alice)` |

A DN value embedded inside a filter must go through two layers:

1. Build a valid DN per RFC 4514.
2. Escape the entire DN string as an assertion value inside the filter per RFC 4515.

Example filter finding groups whose `member` equals Lan's DN:

~~~java
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

String memberDn = personDn.toString();

// Use the query builder API to encode the assertion value.
LdapQuery query = query()
    .base("ou=groups")
    .where("member").is(memberDn);
~~~

Do not use `Rdn.escapeValue()` to escape filters. That method escapes an RDN value according to DN syntax, not filter syntax.

Do not assemble filters manually:

~~~java
String filter =
    "(member=" + personDn.toString() + ")";
~~~

If the DN contains parentheses, asterisks, or backslashes, raw concatenation can break filter syntax or open LDAP injection. Use `LdapQueryBuilder` or an appropriate filter encoder API. See [RFC 4515 — LDAP Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

## 20. Do Not Use Arbitrary Client-Supplied DNs for Access Control

An API might receive a request:

~~~json
{
  "dn": "uid=lan,ou=people,dc=example,dc=org"
}
~~~

Parsing into `LdapName` confirms readable syntax, but does not prove:

- The entry exists.
- The caller is permitted to read or modify the entry.
- The DN belongs to the caller's tenant.
- The DN lies within a base DN the service is allowed to access.
- Attribute types/values comply with the server schema.
- The DN does not point to a different entry after rename/delete/recreate.

Safe workflow:

1. Authenticate the caller.
2. Determine tenant/OU from server-side identity and policy.
3. Parse the DN with `LdapName`.
4. Structurally verify the DN lies under an allowed base.
5. Enforce authorization per domain policy.
6. Perform lookup/search with a least-privilege service account.
7. Never treat `LdapName.equals()` as the sole authorization mechanism.

DNs can contain personally identifiable information such as names, email addresses, or organizational placement. Avoid writing full DNs to public logs unless necessary.

## 21. Unit Testing DN Equality and Structure

Tests should cover at least:

- Two strings differing in case and whitespace.
- Equivalent character escapes and hex escapes.
- Multi-valued RDNs with different AVA ordering.
- Different RDN ordering.
- Different base DNs.
- DNs with values containing commas.
- Unicode DNs.
- Malformed DNs.
- Distinguishing `LdapName.equals()` from schema-specific matching rules.

JUnit 5 example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;

class DnComparisonTest {

    @Test
    void equivalentRepresentationsCompareEqualInJndi() throws Exception {
        LdapName first = new LdapName(
            "CN=Lan Nguyen,OU=People,DC=example,DC=org"
        );

        LdapName second = new LdapName(
            "cn=Lan Nguyen, ou=People, dc=example, dc=org"
        );

        assertThat(first).isEqualTo(second);
    }

    @Test
    void escapedCommaAndHexEscapeCompareEqualInJndi()
            throws Exception {
        LdapName first = new LdapName(
            "cn=Smith\\, Alice,ou=people,dc=example,dc=org"
        );

        LdapName second = new LdapName(
            "cn=Smith\\2C Alice,ou=people,dc=example,dc=org"
        );

        assertThat(first).isEqualTo(second);
    }

    @Test
    void avaOrderWithinMultiValuedRdnDoesNotMatter()
            throws Exception {
        LdapName first = new LdapName(
            "cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org"
        );

        LdapName second = new LdapName(
            "uid=lan+cn=Lan Nguyen,ou=people,dc=example,dc=org"
        );

        assertThat(first).isEqualTo(second);
    }

    @Test
    void rdnSequenceOrderStillMatters() throws Exception {
        LdapName first = new LdapName(
            "uid=lan,ou=people,dc=example,dc=org"
        );

        LdapName second = new LdapName(
            "ou=people,uid=lan,dc=example,dc=org"
        );

        assertThat(first).isNotEqualTo(second);
    }

    @Test
    void parentDnIsCheckedStructurally() throws Exception {
        LdapName entry = new LdapName(
            "uid=lan,ou=people,dc=example,dc=org"
        );

        LdapName base = new LdapName(
            "dc=example,dc=org"
        );

        assertThat(entry.startsWith(base)).isTrue();
    }

    @Test
    void malformedDnIsRejectedWhenParserDetectsSyntaxError() {
        assertThatThrownBy(() ->
            new LdapName("uid")
        ).isInstanceOf(InvalidNameException.class);
    }
}
~~~

These tests verify JNDI parser semantics. They do not replace tests against an LDAP server to confirm actual matching rules and schema behavior.

### 21.1. Testing Differences Between JNDI and Schema Matching Rules

If the schema has a custom attribute with a case-sensitive equality matching rule, create an integration test against a test server with the exact schema:

- Add an entry or a DN-valued attribute using that attribute type.
- Compare with Java `LdapName.equals()`.
- Use an LDAP Search filter with an equality assertion evaluated by the server schema.
- Observe results on both sides.
- Document which comparator serves as the source of truth in the application.

Do not use mocks to assume server matching rules; mocks only verify that code calls the right APIs.

## 22. Integration Testing with an LDAP Directory

A useful integration test can verify:

1. Lan's entry exists at the expected DN.
2. `LdapTemplate.lookup(Name, mapper)` reads the entry.
3. A filter with a DN-valued attribute like `member` evaluates the assertion according to the schema's matching rule.
4. After renaming the entry, the new DN can be looked up and the old DN is no longer the current address.
5. If the server provides `entryUUID`, this value remains unchanged across the rename per RFC 4530.

When reading `entryUUID`, explicitly request this operational attribute in the projection/query and verify the bind account is permitted to read it. Operational attributes are usually excluded from the default user attribute list returned to clients.

Example verification logic:

~~~java
@Test
void entryIdentityAndDnLocationAreDifferentConcepts() {
    PersonSnapshot before = directoryReader.readByDn(
        "uid=lan,ou=people,dc=example,dc=org"
    );

    directoryWriter.rename(
        before.dn(),
        "uid=lan,ou=engineering,dc=example,dc=org"
    );

    PersonSnapshot after = directoryReader.readByDn(
        "uid=lan,ou=engineering,dc=example,dc=org"
    );

    assertThat(after.entryUuid()).isEqualTo(before.entryUuid());
}
~~~

`PersonSnapshot`, `directoryReader`, and `directoryWriter` are application abstractions. The test requires an LDAP server supporting `entryUUID`, appropriate rename permissions, and fixtures without conflicting destination DNs. Do not assume every directory server supports this operational attribute.

## 23. Common Mistakes When Comparing DNs

| Approach | Problem | Fix |
|---|---|---|
| `String.equals()` | Fails to recognize equivalent representations | Parse into `LdapName` |
| `equalsIgnoreCase()` | Still plain text comparison; ignores escaping/RDNs | Use a DN parser |
| Lowercasing entire DN | Alters values inconsistently with matching rules | Do not lowercase DN strings |
| `split(",")` | Breaks when values contain escaped commas | Use `LdapName` |
| Sorting all RDNs | Destroys DN tree ordering | Preserve RDN sequence |
| Sorting AVAs as strings | Breaks on escaped values or type mappings | Use `Rdn` equality |
| Stripping backslashes manually | Corrupts AVA values | Use parser/escape APIs |
| Using `Rdn.escapeValue` for filters | Confuses RFC 4514 with RFC 4515 | Use filter builder |
| Treating `LdapName.equals` as schema-aware | Ignores attribute-type-specific matching rules | Use server matching rules or schema-aware comparator |
| Storing DN as an immutable primary key | DN changes on rename/move | Use an immutable identifier like `entryUUID` if supported |
| Assuming successful parse means DN exists | Parser does not contact server | Lookup/search to verify entry |
| Using client-supplied DN for authorization | Valid DN does not mean caller is authorized | Server-side authorization |

## 24. Guide to Designing Comparators in Applications

Before writing a comparator, define the exact requirement:

| Need | Tool / Method |
|---|---|
| Check whether two strings parse as DNs | `new LdapName(String)` |
| Compare under JNDI semantics | `LdapName.equals()` |
| Check if a DN belongs under a base DN structurally | `entryDn.startsWith(baseDn)` |
| Create an RDN with special characters | `new Rdn(type, literalValue)` |
| Construct dynamic DNs | `LdapName.add(Rdn)` or version-appropriate Spring LDAP name builder |
| Compare DN-valued attributes per schema | Let the LDAP server apply equality matching rules |
| Identify the same entry after rename | `entryUUID` or directory-provided immutable ID |
| Authorization by tenant/OU | Parse DN, verify base, and enforce caller/server-side policy |

### 24.1. A Clearer Wrapper for Domain Code

If the application needs to distinguish JNDI comparators from server-side matching, name methods to reflect exact semantics:

~~~java
public final class DirectoryDn {

    private final LdapName value;

    public DirectoryDn(String text) throws InvalidNameException {
        this.value = new LdapName(text);
    }

    public boolean sameJndiName(DirectoryDn other) {
        return value.equals(other.value);
    }

    public boolean isUnderBase(DirectoryDn base) {
        return value.startsWith(base.value);
    }

    public LdapName asLdapName() {
        return (LdapName) value.clone();
    }

    @Override
    public String toString() {
        return value.toString();
    }
}
~~~

The name `sameJndiName` clarifies that this is JNDI-level equality. Avoid generic names like `isSameEntry` if the method does not check schema, server state, or immutable identity.

In larger applications, a wrapper can keep the immutable identifier and DN location separate, preventing confusion between a mutable address and a stable business identity.

## 25. Hands-On Exercises

### Exercise 1 — Different Representations

Given two DNs:

~~~text
CN=Smith\, Alice,OU=People,DC=example,DC=org
cn=Smith\2C Alice, ou=People, dc=example, dc=org
~~~

Explain why string equality returns false, why a DN parser can treat both representations as equivalent, and what factors affect JNDI's result.

### Exercise 2 — RDN Ordering

Compare:

~~~text
uid=lan,ou=people,dc=example,dc=org
ou=people,uid=lan,dc=example,dc=org
~~~

Draw the corresponding directory trees and explain why RDNs must not be sorted before comparing.

### Exercise 3 — Multi-Valued RDN

Two DNs have the first RDN:

~~~text
cn=Lan+uid=lan
uid=lan+cn=Lan
~~~

Explain why AVA order within an RDN is insignificant, while RDN order across the full DN remains significant.

### Exercise 4 — Case Sensitivity and Schema

A custom attribute uses `caseExactMatch`. Two DNs differ only in letter case. Compare the expected outcome under the server's matching rule against `LdapName.equals()`. Why should the two comparisons not be treated as identical?

### Exercise 5 — Base DN

Write code using `LdapName.startsWith()` to check whether:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

lies under:

~~~text
dc=example,dc=org
~~~

Explain why `startsWith` works even though the base appears on the right side of the displayed DN string.

### Exercise 6 — DN Escaping

Create a `cn` RDN with value `Smith, Alice` using `new Rdn("cn", value)`. Print the full DN and explain why direct string concatenation must not be used.

### Exercise 7 — Filter Escaping

Write a query to find groups whose `member` equals a DN containing a comma in `CN`. Use `LdapQueryBuilder` and explain why DN escaping does not replace filter escaping.

### Exercise 8 — DN Changes After Rename

A person is moved from OU `people` to OU `engineering`. The DN changes, while `entryUUID` remains constant per RFC 4530. Design an appropriate cache key and API identifier.

### Exercise 9 — Mutable Name in a HashMap

An `LdapName` is inserted into a `HashMap`, then modified with `add()` or `remove()`. Explain why lookups may fail and how to take a snapshot before using it as a key.

### Exercise 10 — Integration Test

Create an LDAP fixture with two OUs and one entry. Verify:

- Pre-rename DN lookup succeeds.
- Renaming to the new OU succeeds.
- Old DN is no longer the current address.
- New DN points to the entry.
- `entryUUID` does not change if supported by the server.

## 26. Production DN Handling Checklist

| Question | Criterion |
|---|---|
| Has the DN been parsed structurally? | Use `LdapName`, not string splitting |
| Is RDN order preserved? | Do not sort RDNs |
| Are multi-valued RDNs handled? | Compare AVAs by type/value, independent of text order |
| Is escaping handled properly? | Use parser/builder, not regex replacement |
| Are matching rules clear? | Check schema for each attribute type |
| Is JNDI `equals` confused with server matching? | Document comparator semantics explicitly |
| Is base DN checked structurally? | Use `startsWith` and test orientation |
| Does the DN come from an untrusted caller? | Parse, validate base, and enforce authorization |
| Does a filter use a DN as an assertion? | Escape per RFC 4515 via builder |
| Is the DN stored as a primary key? | Evaluate an immutable ID like `entryUUID` |
| Could `LdapName` be mutated after use as a key? | Do not mutate or clone beforehand |
| Are escaping/Unicode/multi-valued cases tested? | Unit tests and integration tests |
| Are rename/move cases tested? | Verify new DN and stable identity |
| Do logs expose sensitive information? | Mask DN/PII when needed |

## 27. Conclusion and References

Proper DN comparison begins with **parsing strings into structure**. A DN is an ordered sequence of RDNs; each RDN contains one or more AVAs, and AVA order within the same RDN does not matter. Escaping, Unicode, and attribute type spelling can produce multiple representations for the same structure. RFC 4514 does not define a single canonical string; LDAP equality is defined by `distinguishedNameMatch` in RFC 4517, where AVA values are compared according to each attribute type's matching rule.

In Java, `LdapName` and `Rdn` help parse, build, check suffixes/bases, and compare under JNDI semantics. However, `LdapName.equals()` does not fully replace the LDAP server's schema-specific matching rules. Name comparators clearly, let the server evaluate DN-valued attributes when authoritative matching is needed, and use an immutable identifier such as `entryUUID` when tracking entries across renames. Avoid arbitrarily lowercasing, trimming, splitting, or sorting DN strings.

Official documentation:

- [RFC 4514 — LDAP String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4517 — LDAP Syntaxes and Matching Rules, distinguishedNameMatch](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4515 — LDAP Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530)
- [Java SE 17 — LdapName API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html)
- [Java SE 17 — Rdn API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html)
- [Spring LDAP — Configuration and ContextSource base DN](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — DistinguishedName deprecated API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DistinguishedName.html)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
