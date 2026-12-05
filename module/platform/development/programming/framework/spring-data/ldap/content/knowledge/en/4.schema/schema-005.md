# Data Types, Attribute Syntaxes, and Matching Rules

> **Chapter:** Schema  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory service through Spring Data LDAP, mapping hierarchical entries to Java entities, and operating with `LdapRepository` or `LdapTemplate`.

An LDAP entry contains *attribute–value* pairs, yet the directory server does not treat all values as plain character strings that can be compared arbitrarily. Every **attribute type** is described in the schema by its name/OID, **syntax** (value format), **matching rules** (comparison rules), cardinality limits, and other rules. These definitions determine what the server accepts during Add/Modify and how it evaluates filters during Search.

For example, `uidNumber: 42` has Integer syntax; using string comparison to conclude `"10" > "2"` is wrong when numeric comparison is required. `createTimestamp: 20261126120000Z` represents a point in time, not an arbitrary free-form string. An attribute storing group member DNs must apply DN matching rules rather than raw text comparison. And `jpegPhoto` data consists of octets, not an arbitrary UTF-8 `String`.

When programming with Spring Data LDAP, understanding syntaxes and matching rules helps you **design entities with the right types**, **build safe filters**, **interpret search results**, and **handle schema errors** instead of modifying Java code by guesswork.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **attribute type**, **LDAP syntax**, **matching rule**, **objectClass**, and **Java value**.
2. Read the `SYNTAX`, `EQUALITY`, `ORDERING`, `SUBSTR`, and `SINGLE-VALUE` clauses in an attribute type definition.
3. Understand common syntaxes: Directory String, Integer, Boolean, Generalized Time, Distinguished Name, and Octet String.
4. Explain why `caseIgnoreMatch`, `integerMatch`, or `distinguishedNameMatch` yield different results.
5. Build LDAP filters using Spring LDAP APIs without directly concatenating input data.
6. Convert JNDI values into appropriate Java types and validate required fields and multivalued data.
7. Design tests that verify matching semantics on a real directory server rather than relying solely on Java unit tests.

## 2. Five Data Definition Layers to Distinguish

| Layer | What does it govern? | Example |
|---|---|---|
| **Attribute type** | Attribute name/OID; how it is matched and value constraints | `cn`, `uidNumber`, `member` |
| **LDAP syntax** | Valid value format and how the directory interprets values | Directory String, Integer, Distinguished Name |
| **Matching rule** | How the server determines equality, ordering, or substring matches | `caseIgnoreMatch`, `integerMatch` |
| **Object class** | Which attributes are required (MUST) or allowed (MAY) on an entry | `person` requires `cn` and `sn` |
| **Java mapping** | JNDI/ODM objects representing and converting values in the application | `String`, `byte[]`, `List<String>` |

Consider this illustrative entry:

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
~~~

- `inetOrgPerson` is an **object class**, belonging to the structural inheritance chain `top → person → organizationalPerson → inetOrgPerson`.
- `uid`, `cn`, `sn`, and `mail` are **attribute types**.
- Those attributes have **syntaxes/matching rules** defined by the schema, not dictated by Java field types.
- `@Attribute(name = "mail") private String email;` is an **ODM mapping** in Spring Data LDAP; this declaration does not automatically alter the directory schema.

**Conclusion:** adding a Java field or placing `@Attribute` does not make the server understand a new attribute type. Every write operation must still satisfy the schema enforced by the directory.

## 3. Reading an Attribute Type Definition in an LDAP Schema

An attribute type definition typically contains clauses such as:

~~~text
( 1.3.6.1.4.1.99999.1.1
  NAME 'appStaffLevel'
  DESC 'Example-only employee level'
  EQUALITY integerMatch
  ORDERING integerOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.27
  SINGLE-VALUE )
~~~

**This is a design example, not a standard schema or an allocated OID for production.** If you actually create a schema extension, your organization must use an OID under its assigned branch and verify the target server's syntax.

| Component | Meaning | In this example |
|---|---|---|
| Leading OID | Unique identifier for the attribute type | `1.3.6.1.4.1.99999.1.1` (hypothetical) |
| `NAME` | Convenient name used in LDIF/filters/APIs | `appStaffLevel` |
| `DESC` | Short description | Employee level |
| `SUP` | Parent attribute type, if inheriting from another attribute type | Not declared in example |
| `EQUALITY` | Matching rule enabling equality comparison | `integerMatch` |
| `ORDERING` | Matching rule enabling ordering comparison | `integerOrderingMatch` |
| `SUBSTR` | Matching rule for substring matching | Not defined |
| `SYNTAX` | Syntax OID and value format constraints | Integer OID |
| `SINGLE-VALUE` | Limits the attribute to at most one value | Present |
| `NO-USER-MODIFICATION` | Attribute cannot be modified by ordinary user operations | Absent in example |

The keywords `EQUALITY`, `ORDERING`, and `SUBSTR` describe three distinct matching modes. An attribute **does not have to define all three**: `appStaffLevel` is an integer, so the definition above supports equality and ordering without defining substring matching.

For example, searching `appStaffLevel >= 5` only makes sense when the entry is allowed to contain this attribute and the server has the corresponding matching rules. **Adding `attributeTypes` alone is not enough for an entry to use the attribute**: an object class or schema rule must also allow it.

### Attribute Type Inheritance Differs from Object Class Inheritance

LDAP allows an attribute type to have `SUP` to inherit characteristics from a parent attribute type; this is a **separate** relationship from `inetOrgPerson SUP organizationalPerson`. Do not confuse the two mechanisms:

- **Object class** inheritance determines the set of MUST/MAY attributes allowed on an entry.
- **Attribute type** inheritance relates to the definition and properties of a value type; each attribute type still has its own identifier.

If an attribute type is defined under a specific schema branch, inspect the inherited constraints and the directory's registration rules. Do not assume every attribute type in a directory has a parent attribute type.

## 4. LDAP Syntax: What Value Types Does the Server Accept?

LDAP syntax describes how an attribute value is interpreted. The table below lists **common syntaxes**, not every syntax supported by LDAP:

| Syntax | LDAP Syntax OID | Example Attributes | Typical Type via JNDI |
|---|---|---|---|
| Directory String | `1.3.6.1.4.1.1466.115.121.1.15` | `cn`, `sn`, `mail` (per actual attribute definition) | `String` |
| Integer | `1.3.6.1.4.1.1466.115.121.1.27` | `uidNumber` in POSIX schema | Usually `String`; parsed by the application |
| Boolean | `1.3.6.1.4.1.1466.115.121.1.7` | Boolean attributes in supporting schemas | Usually `String` |
| Generalized Time | `1.3.6.1.4.1.1466.115.121.1.24` | `createTimestamp`, `modifyTimestamp` | Usually `String` |
| Distinguished Name | `1.3.6.1.4.1.1466.115.121.1.12` | `member` of `groupOfNames` | Usually DN string |
| Octet String | `1.3.6.1.4.1.1466.115.121.1.40` | `jpegPhoto` and applicable binary attributes | `byte[]` when provider recognizes binary |

These OIDs **identify syntaxes**, not attribute type OIDs. For example, a custom attribute may reference the Integer syntax OID; that **does not** make it `uidNumber`.

**In particular:** LDAP syntax and the Java type returned by JNDI are two different layers. A value representing an integer in LDAP may still be returned as a `String`; converting it to `int` or `long` is a Java mapper decision.

### 4.1. Directory String

Directory String represents Unicode text according to LDAP syntax. An attribute type using Directory String can choose a case-insensitive or case-sensitive matching rule.

Example:

~~~ldif
cn: Tran Thi Lan
description: Engineering department employee
~~~

There is no rule that “all Directory Strings compare case-insensitively”: behavior depends on the `EQUALITY` and `SUBSTR` rules defined for the **specific attribute type**.

### 4.2. Integer

Integer represents an integer value in LDAP syntax, yet it **does not automatically map to Java `Integer`**.

Example in a POSIX schema with `uidNumber`:

~~~ldif
uidNumber: 10042
~~~

When mapping, parse with range checks rather than casting the JNDI object directly to `Integer`. Numeric ordering comparisons must rely on LDAP matching rules, not `String.compareTo(...)`.

### 4.3. Boolean

LDAP Boolean values have a standardized character form governed by syntax and matching rules (typically `TRUE`/`FALSE`). Do not assume the server accepts every spelling that Java can parse.

~~~text
TRUE
FALSE
~~~

Testing against the actual directory will show which variants the server's syntax validator accepts. Do not silently use `Boolean.parseBoolean(...)` if the application needs to detect invalid values, since that method returns `false` for many strings other than `true`.

### 4.4. Generalized Time

This syntax represents a timestamp; a common form is:

~~~text
20261126143000Z
~~~

LDAP Generalized Time has its own syntax rules and offset/precision semantics. A timestamp value is not an ordinary `yyyy-MM-dd` string, nor is it automatically converted by JNDI into `java.time.Instant`. Attributes like `createTimestamp` are typically **operational attributes** managed by the directory server, not fields for clients to write directly.

### 4.5. Distinguished Name

A DN value describes an entry's identity/position in the Directory Information Tree:

~~~ldif
member: uid=lan,ou=people,dc=example,dc=org
~~~

The server uses DN syntax and matching rules to interpret name components in accordance with the schema. It cannot be treated as an arbitrary string; in Java, when manipulating DNs, use `LdapName` or `LdapNameBuilder` instead of splitting strings on commas.

### 4.6. Octet String and Binary Data

A `jpegPhoto` value usually holds image bytes, not text. When read via JNDI, the provider may return `byte[]`; if the provider does not automatically recognize a custom attribute as binary, configure type handling per JNDI/server documentation.

Do not use `toString()` to convert `byte[]` into an image or text. In LDIF, non-printable data is often Base64-encoded using `::` syntax; that is an **LDIF representation convention**, not an LDAP matching rule.

## 5. What Is a Matching Rule?

A **matching rule** is a server rule used to evaluate the relationship between an *assertion value* in a filter and an attribute's actual value. It may also specify normalization steps so that two different representations are considered equal.

Three common clauses in an attribute type definition:

| Rule in attribute type | Search operation typically associated with it | Example |
|---|---|---|
| `EQUALITY` | Equality filter `(uid=lan)` | Compares two values for equality |
| `ORDERING` | Filters `(uidNumber>=1000)`, `(uidNumber<=2000)` | Determines order per syntax/rule |
| `SUBSTR` | Filter `(cn=*Lan*)` | Matches partial strings if supported |

There are also **approximate matching** `~=` and **extensible matching** `:=`; behavior and support levels depend on the specific server and matching rule. Do not treat approximate search as guaranteed to exist or behave identically across OpenLDAP, Active Directory, and other directories.

One syntax can have multiple compatible matching rules. For example, Directory String can be matched with `caseIgnoreMatch` or `caseExactMatch`; seeing only the Directory String syntax **is not enough** to know whether an equality filter will be case-sensitive.

### Where Are Matching Rules Applied?

~~~mermaid
flowchart TD
    A["Attribute type in schema"] --> B["SYNTAX: valid values"]
    A --> C["EQUALITY: equality matching"]
    A --> D["ORDERING: ordering comparison"]
    A --> E["SUBSTR: substring matching"]
    F["SearchRequest: base + scope + filter"] --> G["Directory server"]
    B --> G
    C --> G
    D --> G
    E --> G
    G --> H["Matching entries permitted by ACLs"]
~~~

Matching rules are **part of the schema and server capabilities**. Spring Data LDAP cannot alter the matching semantics of `cn` merely by declaring `String` or `StringPath` in Java.

## 6. Common Matching Rules and How to Read Them Correctly

| Rule | Primary Semantics | Typical Use |
|---|---|---|
| `caseIgnoreMatch` | Case-insensitive string match per rule normalization | Many name attributes |
| `caseExactMatch` | Case-sensitive string match per rule | Certain identifiers requiring case sensitivity |
| `caseIgnoreSubstringsMatch` | Case-insensitive substring match per rule | Searching names containing keywords |
| `caseExactSubstringsMatch` | Case-sensitive substring match per rule | Fields requiring case sensitivity |
| `integerMatch` | Integer value equality match | Integer syntax attributes |
| `integerOrderingMatch` | Integer ordering comparison | Numeric thresholds, levels, sequence numbers |
| `booleanMatch` | Boolean equality match | Boolean syntax attributes |
| `generalizedTimeMatch` | Timestamp equality per Generalized Time syntax | Time attributes |
| `generalizedTimeOrderingMatch` | Timestamp ordering comparison | Finding before/after a timestamp |
| `distinguishedNameMatch` | DN comparison per DN syntax and matching rules | Group member references |
| `octetStringMatch` | Byte-sequence comparison | Certain binary attributes |

These rules are defined in LDAP standards; **not every attribute type uses every rule**. You must read the directory's `attributeTypes` to know which comparisons a specific field supports.

### 6.1. caseIgnoreMatch Is Not Equivalent to String.equalsIgnoreCase

Suppose a server defines `cn` with the equality rule `caseIgnoreMatch`:

~~~ldif
cn: Tran Thi Lan
~~~

The filter:

~~~text
(cn=tran thi lan)
~~~

may match the entry despite differing letter case, depending on the schema and server implementation of the rule. However, do not simulate LDAP behavior using `String.equalsIgnoreCase` and expect it to always match identically. LDAP matching rules also define standard character and whitespace normalization; server Unicode and value handling can differ from simple Java comparison.

**Do not infer from “case insensitive” that all punctuation, diacritics, or whitespace are ignored.** Such variations must be tested against the specific rule and server.

### 6.2. caseExactMatch

If an attribute uses `caseExactMatch`, case variants may not match. This is useful for certain identifiers, though it does not turn the value into a globally unique key across the entire DIT. Uniqueness constraints and DN boundaries are separate concerns.

### 6.3. integerMatch and integerOrderingMatch

With a numeric attribute:

~~~text
uidNumber: 10042
~~~

The filter `(uidNumber>=1000)` relies on an **ordering matching rule**, not lexicographic comparison like Java strings. If the attribute type lacks an appropriate ordering rule or the server does not support that comparison, the filter may not return expected results, and you should check the server's diagnostic result.

### 6.4. distinguishedNameMatch

With a group:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

The `member` attribute references a DN. Filtering by DN is not simply comparing two byte strings: the server applies DN syntax and matching rules. When constructing DNs, the application must escape RDNs properly; when a user's DN changes, the directory does not automatically update all `member` attributes unless a reference management mechanism is configured.

### 6.5. generalizedTimeOrderingMatch

Time-range comparisons are only accurate when the server supports the appropriate matching rule and the assertion value conforms to the syntax. If `createTimestamp` is returned as a string, parse it into a real instant in Java when performing calculations; do not rely solely on `String.compareTo(...)` across representations with different timezones.

## 7. Syntax Differs from Java Types and Display Formats

Look across three layers:

~~~text
LDAP over the wire: values encoded in ASN.1/BER per LDAP syntax
      ↓
JNDI provider: String, byte[], or provider-supplied type
      ↓
Java application: String / Integer / Instant / LdapName / DTO
~~~

Example of a simple mapper reading an LDAP string and converting to a number:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class LdapValueReaders {

    private LdapValueReaders() {
    }

    public static int requiredInteger(
            Attributes attrs, String attributeId)
            throws NamingException {

        Attribute attr = attrs.get(attributeId);
        if (attr == null || attr.size() != 1) {
            throw new IllegalStateException(
                    "Expected exactly one value: " + attributeId);
        }

        Object raw = attr.get();
        if (!(raw instanceof String text)) {
            throw new IllegalStateException(
                    "Expected LDAP text form for " + attributeId);
        }

        try {
            return Integer.parseInt(text);
        } catch (NumberFormatException ex) {
            throw new IllegalStateException(
                    "Invalid integer or out of Java int range: "
                            + attributeId, ex);
        }
    }
}
~~~

This example expects `Integer`-like syntax yet still checks for `String` because that is what JNDI providers commonly return. If values can exceed `int` range, consider `long` or `BigInteger` according to business requirements.

### Converting Generalized Time to Instant

For a specific format `yyyyMMddHHmmssZ` (where `Z` denotes UTC in LDAP), you can parse using an explicitly defined formatter:

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

public final class LdapTimeReaders {

    private static final DateTimeFormatter UTC_SECONDS =
            DateTimeFormatter.ofPattern("uuuuMMddHHmmssX");

    private LdapTimeReaders() {
    }

    public static Instant parseUtcSeconds(String raw) {
        return OffsetDateTime.parse(raw, UTC_SECONDS)
                .toInstant();
    }
}
~~~

This parser handles **a narrow Generalized Time form** with seconds and the `Z` timezone indicator. LDAP Generalized Time permits other forms (such as offsets and fractional seconds) per the standard; production parsers must select or explicitly support the formats returned by the directory. Avoid assuming every `Generalized Time` value can be parsed by the formatter above.

### Converting a DN to an LDAP Name Object

~~~java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public static LdapName parseMemberDn(String ldapValue)
        throws InvalidNameException {
    return new LdapName(ldapValue);
}
~~~

The snippet above is an illustrative method to place in a project utility class. `LdapName` handles DN components properly instead of using `split(",")`, which breaks easily when an RDN contains escaped commas or multi-valued components.

**Caution:** parsing a syntactically valid DN **does not** confirm that the DN is in an allowed OU, that the entry exists, or that the caller has access permissions. Those are separate checks.

## 8. Single-Valued and Multivalued Attributes

An attribute type may specify `SINGLE-VALUE`. When declared, the server expects the entry to have at most one value for that attribute. Without `SINGLE-VALUE`, the attribute can hold multiple values, though object classes, schemas, or other policies may still impose additional limits.

Multivalued LDAP example:

~~~ldif
telephoneNumber: +84 28 1234 5678
telephoneNumber: +84 90 111 2222
~~~

In JNDI:

~~~java
Attribute phones = attrs.get("telephoneNumber");
if (phones != null) {
    NamingEnumeration<?> values = phones.getAll();
    try {
        while (values.hasMore()) {
            Object value = values.next();
            // Check type and process each value.
        }
    } finally {
        values.close();
    }
}
~~~

This example assumes `attrs` is a declared `Attributes` object and `Attribute`/`NamingEnumeration` are imported. Do not call `attr.get()` and treat it as a business-ordered “first value”; multivalued LDAP attribute values are typically an **unordered set**.

**Syntax and cardinality are two distinct requirements:** two phone numbers may use the same Directory String/Telephone Number syntax, while the number of elements on the attribute is governed by the attribute type definition and other constraints.

## 9. LDAP Filters: Using Matching Rules with the Right Intent

LDAP filters have several basic forms:

| Filter | Meaning | Actual Condition |
|---|---|---|
| `(uid=lan)` | Equality | Uses `uid`'s equality matching rule |
| `(uid=*)` | Presence | Checks whether the attribute is present, not searching for literal `*` |
| `(cn=*Lan*)` | Substring | Requires a compatible substring matching rule |
| `(uidNumber>=1000)` | Greater-or-equal | Requires an ordering matching rule |
| `(uidNumber<=2000)` | Less-or-equal | Requires an ordering matching rule |
| `(cn~=Lan)` | Approximate match | Depends on rule/server; not guaranteed equivalent to substring |
| `(&(objectClass=inetOrgPerson)(uid=lan))` | AND | Both conditions must match |
| `(|(uid=lan)(uid=binh))` | OR | Either condition matches |
| `(!(uid=lan))` | NOT | Negation per LDAP filter semantics |

The `*` in `(cn=*Lan*)` is a **substring filter wildcard character**, not a literal character that must appear in `cn`. If you need to search for a literal asterisk, escape it per LDAP filter syntax or let the framework handle assertion values.

### LDAP Filter Escaping Differs from DN Escaping

Per RFC 4515, characters inside a **filter value** must be escaped when using string filter representation:

~~~text
*       -> \2a
(       -> \28
)       -> \29
\       -> \5c
NUL     -> \00
~~~

For example, to search for a UID containing a literal asterisk:

~~~text
(uid=lan\2a)
~~~

This filter differs from `(uid=lan*)` (substring). Meanwhile, commas and equals signs in a DN must be escaped according to **DN syntax** (RFC 4514), rather than applying filter escaping rules directly.

Never concatenate directly:

~~~java
String unsafeFilter = "(uid=" + userInput + ")";
~~~

If the user enters `*`, parentheses, or backslashes, the filter's meaning can be altered or become invalid. Use Spring LDAP's API to build filters from user-supplied values.

### Extensible Matching

LDAP also supports extensible match filters:

~~~text
(attribute:matchingRuleOID:=assertionValue)
~~~

Certain forms can specify a matching rule name/OID and the `:dn` flag to include DN components under the corresponding filter semantics. Whether a specific extensible match can be used depends on the schema and server capabilities; **do not hardcode an arbitrary matching rule OID into a filter and assume every server supports it**.

In Spring Data LDAP, unless there is a concrete requirement, use schema-supported equality, substring, presence, and ordering filters via the builder instead of handcrafting complex extensible filters.

## 10. Spring LDAP: Building Safe Filters with LdapQueryBuilder

Example of finding users whose `uid` matches exactly per the attribute's matching rule:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonDirectorySearch {

    private final LdapTemplate ldapTemplate;

    public PersonDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

In this example:

- `base("ou=people")` is a relative search base when `ContextSource` is configured with `spring.ldap.base=dc=example,dc=org`.
- `searchScope(SearchScope.SUBTREE)` allows finding users in child OUs if the data model requires it.
- `attributes("cn")` requests only the needed attribute, avoiding unnecessary retrieval.
- `.and("uid").is(uid)` uses the builder API instead of concatenating client-supplied strings.
- Equality semantics for `uid` are still governed by the **matching rule on the LDAP server**.

The mapper above is intentionally concise to focus on the filter; a production application must check whether `attrs.get("cn")` is `null`, verify value count, and check the return type. `cn` might be hidden by ACLs or omitted in another query's projection.

### Does Querydsl or a Repository Change Matching Rules?

No. For example:

~~~java
public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

The `findByUid(...)` method builds a condition based on Java and LDAP mappings. It does not turn `uid` into an attribute compared via `String.equals` on the client. Spring Data LDAP still sends the corresponding query for the **server** to enforce schema, matching rules, and ACLs.

Similarly, if using Querydsl, Q-types provide compile-time checks on property names/types; they do not define the matching semantics of LDAP attributes. Do not assume every JPA/SQL Querydsl operation applies to LDAP; verify the set of operations supported by Spring Data LDAP.

## 11. When a Matching Rule Is Missing or an Inappropriate Comparison Is Used

Not every attribute type declares `ORDERING` and `SUBSTR`. If an attribute only has `EQUALITY`, the application must not expect `>=` or substring filters to have useful semantics.

Hypothetical schema example:

~~~text
( 1.3.6.1.4.1.99999.1.2
  NAME 'appOpaqueToken'
  EQUALITY octetStringMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.40
  SINGLE-VALUE )
~~~

Capabilities in this example:

- `EQUALITY octetStringMatch`: the server has an appropriate byte-comparison equality rule.
- No `ORDERING`: do not assume `(appOpaqueToken>=...)` works.
- No `SUBSTR`: do not assume substring search is supported.
- Binary attribute: do not arbitrarily cast to `String` to construct filters.

When a comparison is undefined or an assertion is incompatible, the server may return **no match** per filter evaluation logic or an error such as `inappropriateMatching (18)`, depending on the operation and implementation. Do not automatically treat an empty result as “attribute does not exist.”

### Do Not Use Matching Rules to Enforce Uniqueness

`caseIgnoreMatch` defines equality comparison, not a unique index or rule that “every UID is unique across the tree.” Two entries under different OUs can still both have `uid=lan`. Defining uniqueness boundaries belongs to DNs, DIT design, directory policies, or business logic.

## 12. Reading the Actual Schema from subschemaSubentry

To know which syntax and matching rules an attribute uses, read the **running directory schema** rather than guessing from field names.

Procedure:

1. Connect to the directory over LDAPS/StartTLS using an account authorized to read the schema per policy.
2. Pick an entry in the target data region and read its `subschemaSubentry`.
3. Use the returned DN to query that subschema entry with scope `base`.
4. Read `attributeTypes` and `objectClasses`; look up the definitions for the attributes/entries in use.
5. Record the syntax OID, EQUALITY, ORDERING, SUBSTR, SINGLE-VALUE, classes allowing the attribute, and server-specific differences.

Example read-only LDAP command:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" subschemaSubentry
~~~

After receiving the subschema entry DN, for instance if the server returns `cn=schema`:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "cn=schema" \
  -s base "(objectClass=*)" attributeTypes objectClasses
~~~

**`cn=schema` is only an example.** Replace it with the actual DN returned from `subschemaSubentry`. A directory may restrict schema read access, have multiple subschemas, or use another schema administration mechanism. Never edit a production schema directly from an application just to make a filter “work.”

### Interpreting an `attributeTypes` Line

Suppose an attribute definition record reads:

~~~text
( 1.3.6.1.4.1.99999.1.1
  NAME 'appStaffLevel'
  EQUALITY integerMatch
  ORDERING integerOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.27
  SINGLE-VALUE )
~~~

The application can deduce:

- Values must conform to the server's Integer syntax.
- Equality filters have numeric equality semantics.
- `>=` and `<=` filters have a compatible ordering rule.
- Substring filters should not be written because SUBSTR is absent.
- The Java DTO must account for an absent attribute and conversion errors, even though `SINGLE-VALUE` prevents multiple values on the server.

This is a starting point for mapping design, not a replacement for real testing against the server.

## 13. When Should You Define a Custom Attribute Type?

In most HR/identity use cases, prefer existing standard attribute types and object classes. Only define a schema extension when business data has no suitable standard representation and the organization has a clear OID/schema governance process.

**Illustrative** example of `appStaffLevel` and an auxiliary class:

~~~text
( 1.3.6.1.4.1.99999.1.1
  NAME 'appStaffLevel'
  DESC 'Illustrative numeric staff level'
  EQUALITY integerMatch
  ORDERING integerOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.27
  SINGLE-VALUE )

( 1.3.6.1.4.1.99999.2.1
  NAME 'appStaffMetadata'
  SUP top
  AUXILIARY
  MAY ( appStaffLevel ) )
~~~

To use it in practice:

1. Register and manage an OID owned by your organization; **do not use this hypothetical OID branch** in production.
2. Submit the attribute type and object class definitions through the directory server's schema change workflow.
3. Verify that the auxiliary class is permitted on user structural classes per the server's schema/DIT content rules.
4. Add `objectClass: appStaffMetadata` to target entries and assign `appStaffLevel` values per the rules.
5. Test Add/Modify/Search and ordering; prepare migration/rollback plans before touching live data.

The illustrative entry is **only valid if the schema extension has been installed and permitted by the server**:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: appStaffMetadata
uid: lan
cn: Tran Thi Lan
sn: Tran
appStaffLevel: 5
~~~

Do not add an `@Attribute(name = "appStaffLevel")` field in Java expecting the server to accept an undeclared attribute type automatically.

## 14. Common Errors Caused by Syntax and Matching Rules

| LDAP Code / Symptom | Possible Meaning | How to Diagnose |
|---|---|---|
| `undefinedAttributeType (17)` | Server does not recognize the attribute type used | Check `attributeTypes`, name/OID, and schema |
| `invalidAttributeSyntax (21)` | Value does not fit attribute syntax | Check syntax and assertion/value |
| `inappropriateMatching (18)` | Matching rule is unsuitable for the operation/attribute | Check EQUALITY/ORDERING/SUBSTR and server-supported rules |
| `constraintViolation (19)` | Violation of a constraint such as cardinality or other policy | Check SINGLE-VALUE, size, and constraints |
| `objectClassViolation (65)` | Attribute not permitted by object classes or missing MUST | Trace objectClass chain and MUST/MAY |
| `invalidDNSyntax (34)` | DN/RDN is syntactically invalid | Use a standard DN parser/builder |
| Filter unexpectedly returns empty | Wrong base/scope, attribute hidden by ACL, different rule than expected | Check search base, permissions, and schema |
| Substring filter is very slow | Broad query, missing/unsuitable index, expensive expression | Narrow base, optimize filter/indexes |
| `ClassCastException` in Java | Mapper assumed `String` for binary `byte[]` | Check JNDI type and syntax |
| `NumberFormatException` | Parsed wrong numeric type/range | Convert with validation matching server output format |

Do not assume **every error always produces one identical code** across all LDAP servers. Diagnosis depends on features, the specific operation, and how the server enforces schema.

### Example of a Type Error Even When Java Compiles

~~~java
// Not guaranteed to work: JNDI LDAP is not required to return Integer.
Integer number = (Integer) attrs.get("uidNumber").get();
~~~

Fix toward:

~~~java
Object raw = attrs.get("uidNumber").get();
if (!(raw instanceof String text)) {
    throw new IllegalStateException("Unexpected LDAP value type");
}
int number = Integer.parseInt(text);
~~~

Before either snippet, ensure `attrs.get("uidNumber")` is non-null and has a valid value count. If the provider returns `byte[]` due to configuration, handle that branch explicitly instead of blindly casting.

### Example of Filtering in Java After Loading Too Much Data

Another mistake is loading every entry under `dc=example,dc=org` and then calling `String.toLowerCase()` to compare in Java. That can distort LDAP matching semantics, increase data transfer, cross tenant/OU boundaries, and introduce data-exposure risks. Let the **directory server** execute safely constructed filters within the proper search base and ACLs.

## 15. Performance: Matching Rules, Indexes, and Search Scope

Matching rules define how comparisons work; **indexes** determine how efficiently the server can execute searches. The two concepts are related but not identical.

Examples:

~~~text
(uid=lan)
(cn=*Lan*)
(uidNumber>=1000)
~~~

- Equality filters on `uid` can benefit from an equality index if supported and configured on the server.
- Substring filters with leading or middle wildcards are typically more expensive and depend on substring indexes.
- Ordering filters on an attribute with a compatible rule can still be costly without a useful index or with an overly broad base.

Practical guidelines:

1. Choose the **smallest search base** that still covers valid results; avoid searching across unrelated OUs/tenants.
2. Set `SearchScope.ONELEVEL` or `SUBTREE` according to the actual DIT structure.
3. Combine `objectClass` filters with required attributes; escape client-supplied values.
4. Request only needed attributes using `attributes(...)` in `LdapQueryBuilder`.
5. Configure appropriate count/time limits, and monitor latency and LDAP server errors.
6. Coordinate with directory administrators to inspect indexes and actual search logs; do not rely on SQL-style assumptions.
7. For queries returning large result sets, investigate LDAP paging per server and Spring LDAP capabilities; a count limit is not an automatic pagination mechanism.

The same filter can yield different performance and result sets when run under a bind account with different ACLs or against a server with different configuration/schema.

## 16. Testing to Verify Syntaxes and Matching Rules

Java unit tests can verify mappers, parsers, or filter-building code, but **cannot prove that the directory server applies the expected matching rules**. You need integration tests against an isolated LDAP directory with sufficient schema and realistic fixture data.

### Suggested Test Matrix

| Test | Setup | What to Verify |
|---|---|---|
| Case-insensitive equality | Entry has `cn: Tran Thi Lan` | Case-variant filter matches per `cn`'s rule |
| Case-sensitive equality | Test attribute with `caseExactMatch` | Differing case behaves per schema |
| Integer ordering | Integer custom attribute or `uidNumber` per POSIX schema | `>=`/`<=` follows numeric value, not string order |
| Invalid syntax | Attempt Add/Modify Integer with invalid string | Server rejects with appropriate schema/syntax error |
| Single-value | Attempt writing two values to a `SINGLE-VALUE` attribute | Server rejects per policy/schema |
| Substring | Attribute with SUBSTR rule | `*Lan*` filter works per rule |
| No SUBSTR | Test attribute with EQUALITY only | Do not assume substring returns matches |
| DN matching | Group with `member` | Matches DNs properly; check server normalization |
| Generalized Time | Valid time attribute | Chronological ordering when supported by schema |
| Binary | Entry with binary attribute | Mapper preserves `byte[]` without converting to text |
| Filter escaping | Client sends `*` or parentheses | Does not alter filter structure unintentionally |
| ACLs and projection | Same entry under two accounts/permissions | Do not confuse hidden attributes with nonexistent ones |

### Integration Test via LdapTemplate

An example testing an equality query directly through Spring LDAP:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("test")
class LdapMatchingRuleIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void matchesCommonNameAccordingToDirectorySchema() {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .attributes("uid")
                .where("cn").is("tran thi lan");

        List<String> uids = ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());

        assertEquals(List.of("lan"), uids);
    }
}
~~~

This test assumes fixture `cn: Tran Thi Lan`, `uid: lan`, a `ContextSource` with the proper base DN, and a directory using a matching rule with appropriate semantics for `cn`. This is a **real integration test**, not a unit test: results also depend on the server, ACLs, schema, and loaded data. Never test intentional syntax errors via Add/Modify on a production directory.

### Diagnostic Query with ldapsearch

~~~bash
ldapsearch -LLL -x \
  -H ldaps://directory.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub "(cn=tran thi lan)" dn cn
~~~

This command lets you compare server search behavior directly against the Spring LDAP query. `-W` prompts for the password interactively to keep passwords out of shell history. The LDAP URL, DN, and OU structure in the example are hypothetical and must be adjusted for your test directory. When comparing results, ensure you use the **exact same bind identity, base, scope, and filter**.

## 17. Common Misconceptions

- **“Every LDAP attribute is a String.”** No. Syntaxes include integers, booleans, timestamps, DNs, and binary data; JNDI mappings must also check actual types.
- **“JNDI returning `String` means the attribute syntax is Directory String.”** No. Many Integer and Generalized Time values are also returned as strings by the provider.
- **“Directory String is always case-insensitive.”** No. The attribute's equality rule decides.
- **“`caseIgnoreMatch` is identical to `String.equalsIgnoreCase()`.”** No. LDAP has its own normalization and character-handling rules.
- **“Having `SYNTAX Integer` guarantees `>=` filters work.”** No. A compatible ordering rule and server support are required.
- **“SUBSTR is Java `contains()`.”** No. The server executes substring matching according to matching rules and normalization.
- **“`SINGLE-VALUE` is the same concept as `MUST`.”** No. SINGLE-VALUE limits element count; MUST requires the attribute to be present per object class.
- **“Matching rules determine access permissions.”** No. ACLs are a separate layer.
- **“Escape DNs using filter rules.”** No. RFC 4514 and RFC 4515 have different escaping syntaxes.
- **“`findByUid` in a repository guarantees UID uniqueness across the entire directory.”** No. DNs/search bases and uniqueness policies must be designed explicitly.
- **“Adding `@Attribute` in Java creates a new attribute type.”** No. The schema is managed by the directory.
- **“Unit tests using BasicAttributes replace schema tests.”** No. `BasicAttributes` is a Java object; it does not enforce an LDAP server's matching rules or schema.

## 18. Hands-On Exercise

**Context:** A Spring Data LDAP application stores users under `ou=people,dc=example,dc=org`. The team needs to search users by `cn`, aggregate statistics by `uidNumber` if a POSIX schema is available, and evaluate a custom attribute `appStaffLevel`.

Tasks:

1. From `subschemaSubentry`, locate the definitions of `cn`, `uid`, `member`, and a numeric attribute present on the server. Record their OID, SYNTAX, EQUALITY, ORDERING, and SUBSTR.
2. Compare the results of `(cn=Tran Thi Lan)`, `(cn=tran thi lan)`, and `(cn=*Lan*)` on a test directory, explaining each matching rule.
3. Create a valid `inetOrgPerson` entry with `cn`, `sn`, and `uid`; add an optional attribute only when permitted by the schema.
4. If the server has a POSIX schema, create valid `uidNumber` fixtures and test ordering filters; compare with Java string comparison results to see the difference.
5. Write a mapper that validates JNDI types before parsing numbers or DNs.
6. Inspect a group's `member` values and parse DNs using `LdapName` instead of `split(",")`.
7. Test a query with a UID containing a literal asterisk; use the builder and compare it with raw filter string concatenation.
8. If an administrator provides a schema test environment, try defining `appStaffLevel` as in the example using a **valid organization-owned OID** and a permitted auxiliary class, then run ordering queries.
9. Try adding two values to a `SINGLE-VALUE` attribute on the test directory and observe the response.
10. Write a Spring LDAP integration test verifying equality and ordering, along with ACL/search base checks for sensitive attributes.
11. Explain why `@Entry` and `@Attribute` do not replace server-side schema checking or matching rules.

**Completion criteria:** you can distinguish schema layers accurately, read attribute type definitions, choose comparisons aligned with matching rules, handle Java types safely, and verify behavior against a real LDAP server.

## 19. Summary and References

For every LDAP attribute, answer three separate questions: **what syntax do its values have; what matching rules does the server use to compare them; and is the entry allowed to carry that attribute?** Syntax affects valid values, matching rules govern search semantics, object classes and schema constraints govern the allowed attribute set, and ACLs govern read/write permissions.

In Spring Data LDAP, `LdapRepository`, `LdapTemplate`, and ODM map data to Java, but **do not replace** the directory's syntaxes and matching rules. Inspect actual `attributeTypes` when in doubt; construct filters through safe APIs, parse JNDI values defensively, respect DN boundaries, and verify against an isolated test directory.

References:

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): `attributeTypes`, `SYNTAX`, `EQUALITY`, `ORDERING`, `SUBSTR`, `SINGLE-VALUE`, and `subschemaSubentry`.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): Directory String, Integer, Generalized Time, Distinguished Name, and standard matching rules.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax, presence, substring, extensible matching, and escaping.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): common attribute types such as `cn`, `sn`, `uid`, and `member`.
- [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798): user object class and extended attributes.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM mapping, repositories, and query operation limits.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapQueryBuilder`, JNDI mapping, and safe querying.
- [Java SE — javax.naming.directory.Attributes](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attributes.html): JNDI attribute reading API.
