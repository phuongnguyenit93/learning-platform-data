# Case-Insensitive Attribute Names and Matching Rules

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **case-insensitivity of LDAP attribute names** (*attribute type descriptors*) from comparison rules for **attribute values** (*matching rules*).
- Explain the role of `EQUALITY`, `SUBSTR`, `ORDERING`, and `SYNTAX` in a schema and their impact on LDAP filters.
- Recognize `caseIgnoreMatch`, `caseExactMatch`, `caseIgnoreSubstringsMatch`, and matching rules for DNs, numbers, or binary data.
- Inspect schemas, write safe filters, map attributes with `LdapTemplate`/ODM, and avoid false assumptions when using Java APIs.
- Test case variations, whitespace, Unicode, multi-valued attributes, and custom matching rules against a real LDAP server.

This lesson belongs to the **Attributes and Schema** chapter of **SPRING_LDAP**. In Spring LDAP, components like `ContextSource`, `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) help work with entries, DNs, filters, and attributes; **the LDAP server and its active schema** determine how values are matched during queries.

## 1. One Entry, Two Different Kinds of Case

Suppose the directory contains this entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
~~~

There are two questions that sound similar but are fundamentally different:

1. Do `cn`, `CN`, and `Cn` represent the **same attribute type**?
2. Is the value `Nguyen Lan` considered equal to `nguyen lan` during a search?

**Question 1:** Attribute type descriptor names in LDAP are case-insensitive. `cn`, `CN`, and `Cn` all identify the attribute type `cn`.

**Question 2:** That depends on the **equality matching rule** assigned to the attribute type by the schema. For standard `cn`, the corresponding rule derives from `caseIgnoreMatch`, so the two values are generally treated as equivalent; for another attribute type with `caseExactMatch`, changing case can change the match result.

~~~mermaid
flowchart TD
    F["Query (CN=nguyen lan)"]
    F --> T["CN: identifies attribute type<br/>Type name is case-insensitive"]
    T --> S["LDAP server reads type's schema"]
    S --> R{"EQUALITY matching rule?"}
    R -->|"caseIgnoreMatch"| I["Case-insensitive value matching<br/>per string preparation rules"]
    R -->|"caseExactMatch"| E["Case-sensitive value matching<br/>per string preparation rules"]
    R -->|"Other / incompatible rule"| O["Applies matching rule or<br/>result is Undefined"]
~~~

Do not confuse **case-insensitive attribute names** with the statement "LDAP is case-insensitive". The latter is overly broad and leads to design bugs.

## 2. Attribute Types, Aliases, OIDs, and Attribute Descriptions

### 2.1. Type Names Are Case-Insensitive

In the LDAP model, every **attribute type** has an Object Identifier (OID) and may have one or more descriptive names (*descriptors*). For example, the `commonName` type is commonly called `cn` and has OID `2.5.4.3`.

Within a schema declaring those names as aliases for the same OID, the representations:

~~~text
cn
CN
2.5.4.3
~~~

can identify the same **attribute type**. Equivalence between alias names and OIDs comes from the **schema**, not from lowercasing strings in an application.

Meanwhile:

~~~text
cn
sn
uid
~~~

are different attribute types. The fact that they can all hold string values does not make them the same attribute.

### 2.2. Attribute Descriptions Can Include Options

An **attribute description** consists of an attribute type name/OID and optionally one or more options, for example:

~~~text
cn
CN
cn;lang-vi
cn;lang-en
~~~

`cn` and `CN` differ only in the case of the type descriptor. `cn;lang-vi` and `cn;lang-en` share the same base type but carry **different options** describing distinct value sets; they must not be treated as completely interchangeable names across all operations.

Parsing type names and options ignores descriptor case, yet **the meaning of each option must be preserved**. If a directory supports language tags, an entry may store:

~~~ldif
cn;lang-vi: Nguyễn Lan
cn;lang-en: Lan Nguyen
~~~

This example only illustrates attribute descriptions with options; actual support and querying for options depend on the LDAP server and its schema/capabilities.

### 2.3. Attribute Names Returned by the Server May Differ from Client Input

You can search with `(CN=Nguyen Lan)` and receive an attribute labeled `cn`. This difference in display casing does not mean two results represent different data.

Do not use raw attribute names as keys in a case-sensitive `Map<String, ?>` if data comes from multiple sources that may emit `CN` vs. `cn`. At the same time, do not blindly strip everything after `;`: options can carry important semantics.

## 3. The Schema Determines How Values Are Compared

An attribute type definition in an LDAP schema can include the following elements:

| Element | Meaning | Impact on Queries |
| --- | --- | --- |
| `NAME` | Descriptive name(s)/aliases of the attribute type | Allows referencing the type by descriptor; descriptor case does not create a new type |
| `SYNTAX` | Value syntax/type accepted by the server | Affects decoding, validation, transmission, and representation |
| `EQUALITY` | Matching rule for equality comparisons | Governs filters like `(cn=Lan)` |
| `SUBSTR` | Matching rule for substring matching | Governs filters like `(cn=*Lan*)` |
| `ORDERING` | Matching rule for ordering comparisons | Governs filters like `(attribute>=value)` or `(attribute<=value)` |
| `SINGLE-VALUE` | Restricts an entry to at most one value of that type | Does **not** mean globally unique across the entire directory |
| `SUP` | Parent attribute type from which this type can inherit properties | Matching rules may be inherited per schema definition |
| `USAGE` | Attribute usage category, e.g., user application or operational | Affects how the server manages/returns the attribute |

Illustrative definition (the OID below is for training examples only, not for production deployment):

~~~text
( 1.3.6.1.4.1.55555.1.7
  NAME 'projectCode'
  DESC 'Identifier with case-sensitive comparisons'
  EQUALITY caseExactMatch
  SUBSTR caseExactSubstringsMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )
~~~

`SYNTAX 1.3.6.1.4.1.1466.115.121.1.15` is the **Directory String** syntax. The example specifies:

- `projectCode` holds string values under Directory String syntax.
- Equality filters use `caseExactMatch`.
- Substring filters use `caseExactSubstringsMatch`.
- Each entry can hold at most one `projectCode` value, though two different entries may still share the same project code unless a separate uniqueness constraint exists.

Note: OIDs for custom attribute types must be allocated within a namespace owned by your organization; never copy an illustrative OID directly into production.

### 3.1. Common Matching Rule Categories

| Matching Rule | Value Category | Notable Characteristics |
| --- | --- | --- |
| `caseIgnoreMatch` | Strings | Case-insensitive equality per LDAP string preparation/comparison rules |
| `caseExactMatch` | Strings | Case-sensitive equality; still applies string preparation rules, not simple byte comparison |
| `caseIgnoreSubstringsMatch` | Strings | Case-insensitive substring matching |
| `caseExactSubstringsMatch` | Strings | Case-sensitive substring matching |
| `distinguishedNameMatch` | DN | Compares RDN/AVA components using the schema/matching rules of DN attributes |
| `integerMatch` / `integerOrderingMatch` | Integers | Compares by integer value or numeric ordering |
| `booleanMatch` | Boolean | Compares by logical boolean value |
| `octetStringMatch` | Octet strings | Compares byte sequences according to octet matching rules |
| `objectIdentifierMatch` | Valid OIDs and descriptors | Compares OID/descriptor identifiers per schema |
| `caseIgnoreIA5Match` | IA5/ASCII strings | Case-insensitive equality per IA5 string rules |

This table only illustrates standardized matching rules; **not every server supports every rule, nor does every type declare all rules**.

Attribute names resembling "email", "user", or "number" also do not prove which rules they use. Read the actual schema, even when Spring LDAP provides convenient Java classes to access them.

### 3.2. `caseIgnoreMatch` Is Not Equivalent to `String.toLowerCase()`

String matching rules can include LDAP-standardized character preparation steps, covering Unicode handling, character normalization, and whitespace handling. Therefore:

~~~java
a.toLowerCase().equals(b.toLowerCase())
~~~

cannot replicate server matching behavior. `toLowerCase()` may also depend on locale or case-folding rules that differ from LDAP. Even `Locale.ROOT` does not turn Java comparison into `caseIgnoreMatch`.

Likewise, `caseExactMatch` is case-sensitive but **is not necessarily byte-for-byte equality**. Two differently encoded Unicode strings may be normalized by the rule before comparison. For binary data, rules like `octetStringMatch` are an entirely separate case.

## 4. Equality, Substring, Ordering, and Approximate Are Different Checks

Consider an entry with `cn: Nguyen Lan`. These LDAP filters have different meanings:

~~~ldap
(cn=Nguyen Lan)
(cn=*Lan*)
(cn>=Nguyen)
(cn~=Nguyen Lan)
(cn=*)
~~~

| Filter | Check Type | Condition to Work Properly |
| --- | --- | --- |
| `(cn=Nguyen Lan)` | Equality | Server uses the `EQUALITY` matching rule of `cn` |
| `(cn=*Lan*)` | Substring | Server needs an appropriate `SUBSTR` matching rule for `cn` |
| `(cn>=Nguyen)` | Ordering | Needs an appropriate `ORDERING` matching rule; not inferred from equality |
| `(cn~=Nguyen Lan)` | Approximate | Semantics/support depend on the server and an appropriate matching rule |
| `(cn=*)` | Presence | Checks whether the attribute has a value; does not compare values via equality rules |

The same attribute type can define different `EQUALITY` and `SUBSTR` rules. Do not infer from `(cn=lan)` matching `Lan` that **every** substring or ordering query handles case the same way.

If an attribute type lacks the required rule, the server may evaluate the comparison to **Undefined**. In a search, entries for which the filter does not evaluate to TRUE are excluded from results; that does not necessarily prove the entry does not exist.

### 4.1. Equality Is Evaluated by the Server

Suppose an entry has:

~~~ldif
uid: Lan
~~~

A client sends:

~~~ldap
(uid=lan)
~~~

If `uid` in the schema uses `caseIgnoreMatch`, the filter normally matches. If it is a custom attribute type with a case-sensitive equality rule, it may not match. Whether the client writes `uid` or `UID` in the **type name** does not determine how `Lan` compares to `lan`.

### 4.2. Substring Depends on `SUBSTR`

For example:

~~~ldap
(cn=*LAN*)
~~~

With `caseIgnoreSubstringsMatch`, results can match `cn: Nguyen Lan` despite different casing. With `caseExactSubstringsMatch`, differing case can prevent a match.

Do not arbitrarily insert `*` wildcards to simulate case-insensitive equality. `(cn=*LAN*)` means **contains substring**, not equality against a case-insensitive string.

### 4.3. Ordering Is Not Java String Ordering

If the schema defines `ORDERING`, the server compares values using that matching rule. The ordering may differ from `String.compareTo` or locale-based sorting in an application.

A filter like `(employeeNumber>=100)` only has numeric semantics if the attribute type actually uses a numeric syntax/rule. A text attribute storing `"100"` and `"20"` is not automatically compared as integers.

## 5. Extensible Match Filters and Explicit Matching Rules

LDAP filters include *extensible match* syntax allowing you to specify a matching rule or indicate that matching applies to DN components:

~~~ldap
(cn:caseExactMatch:=Nguyen Lan)
~~~

The idea of this filter is requesting `caseExactMatch` instead of defaulting to the type's `EQUALITY` rule. However:

- The server must **support** the specified matching rule and allow it with that attribute type/syntax.
- The rule can be referenced by name or OID if recognized by the server.
- A comparison can evaluate to Undefined if the rule is inapplicable or unsupported.
- Never treat extensible match syntax as a way to force the server to bypass schemas, ACLs, or value preparation rules.

Another common conceptual example is matching DN-syntax attributes using `distinguishedNameMatch`; this differs from ordinary string matching.

**Default practice:** for typical business logic, use equality filters on attribute types with proper schemas. Use extensible match only when genuinely required and verified on the target directory.

## 6. Attribute Name Case vs. Java/JNDI Comparison Behavior

### 6.1. `BasicAttributes(true)` Only Configures Client-Side Container Lookup

JNDI's `javax.naming.directory.BasicAttributes` has an option to ignore case on **attribute IDs**:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

Attributes attrs = new BasicAttributes(true);
attrs.put("CN", "Nguyen Lan");

System.out.println(attrs.get("cn").get()); // Nguyen Lan
System.out.println(attrs.get("CN").get()); // Nguyen Lan
~~~

The `true` argument makes the `BasicAttributes` container look up **attribute IDs** case-insensitively. It does **not** alter the schema or **value** comparisons on the LDAP server. The snippet above involves no network calls.

If you use `BasicAttributes(false)` or a standard `Map<String, ?>`, the application may observe different key-lookup behavior. Do not infer directory equality rules from Java collection behavior.

### 6.2. `AttributesMapper` in `LdapTemplate`

Against an LDAP server containing entry `uid=lan,ou=people,dc=example,dc=org`:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectoryProfileService {

    private final LdapTemplate ldapTemplate;

    public DirectoryProfileService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String login) {
        EqualsFilter filter = new EqualsFilter("uid", login);

        return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
~~~

Assumptions: returned entries all have `cn`, the context base is `dc=example,dc=org`, the search account has read permissions, and the server defines `uid` as illustrated.

In this code:

- `"uid"` is the **attribute name** in the filter; changing it to `"UID"` requires no schema change.
- `login` is the **value**; Java should not call `toLowerCase()` before searching to "imitate LDAP".
- `EqualsFilter` escapes special characters per **LDAP filter** syntax, reducing filter injection risks.
- `"cn"` is the attribute ID read from the result; mapping it to `String` neither reflects nor alters the server's equality rule.

If the attribute may be absent, check `attrs.get("cn") != null` before reading; also handle search size limits and multiple matching entries.

### 6.3. Do Not Confuse Filter Escaping with DN Escaping

Characters with special meaning in LDAP filters include `*`, parentheses, backslash, and NUL. For example, if a username literally contains `*`, concatenating strings such as:

~~~java
String filter = "(uid=" + login + ")";
~~~

can turn a normal value into a wildcard and alter the meaning of the query.

Use `EqualsFilter` or `LdapQueryBuilder` with proper binding/escaping. DN escaping such as `cn=Nguyen\, Lan` solves a different problem: representing RDN/DN structure. Never substitute DN escaping for filter escaping.

## 7. ODM, Repositories, and Attribute Schemas

When mapping entries with Spring LDAP ODM, the `@Attribute` annotation specifies the attribute name to read/write:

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
    private String login;

    @Attribute(name = "cn")
    private String commonName;

    // Constructor, getters, and setters suited to the application.
}
~~~

Spring Data LDAP can layer repositories on top of ODM, exposing methods to access entries. However, `@Attribute(name = "cn")` does **not** change `cn`'s matching rule. It only states which attribute type populates the Java field.

If you need a custom attribute with case-sensitive equality, you must configure the appropriate **server schema**. Changing a Java field to `String`, adding setters, or renaming fields does not make the server switch `caseIgnoreMatch` to `caseExactMatch`.

### 7.1. Do Not Equate Schema with Java Validation

Suppose a value is stored as `Directory String` and the type has `SINGLE-VALUE`. The server can reject a `modify` operation adding a second value, even if the Java object can hold a `List<String>`.

Conversely, a Java DTO with `@NotBlank` only enforces application-layer validation rules; it does not replace the LDAP schema. When data is written through `LdapTemplate`, `LdapClient`, or a repository, the server still enforces syntax, `objectClass`, ACLs, and other constraints.

## 8. How to Read Matching Rules from an LDAP Server

When unsure whether an attribute is case-sensitive, the reliable approach is **reading the actual schema**. In standard LDAP deployments, an entry can point to its subschema entry via the `subschemaSubentry` operational attribute. The path and access permissions can vary by server.

Illustrative `ldapsearch` example:

~~~bash
# Read the DN of the subschema entry applicable to a specific entry.
ldapsearch -LLL \
  -H ldaps://ldap.example.org:636 \
  -D "uid=directory-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  subschemaSubentry
~~~

After obtaining the DN from `subschemaSubentry`, query that subschema entry (replace `<RETURNED_DN>` with the actual DN):

~~~bash
ldapsearch -LLL \
  -H ldaps://ldap.example.org:636 \
  -D "uid=directory-reader,ou=service,dc=example,dc=org" -W \
  -b "<RETURNED_DN>" -s base \
  attributeTypes matchingRules matchingRuleUse
~~~

These commands are inspection guides; use the URI, DN, and account appropriate for your actual directory. `-W` prompts for the password interactively; never place passwords in shell history or command lines. `ldaps://` connections must verify TLS certificates; do not disable TLS verification just to run an example.

When reading `attributeTypes`, check:

1. What **OID** and `NAME` descriptors does the attribute type have?
2. Does it declare `EQUALITY`, `SUBSTR`, and `ORDERING` directly or inherit them via `SUP`?
3. Is `SYNTAX` Directory String, DN, Integer, Boolean, octet string, or another type?
4. Does the server support rules used in extensible matches, and are there any schema/ACL restrictions?

If the schema cannot be read or is stripped down by a proxy, coordinate with LDAP administrators and design an integration test using sample data with appropriate permissions. **Do not assume rules from attribute names or from a copy of another server's schema.**

## 9. Misconceptions That Affect Authentication and Authorization

| Misconception | Impact | Right Approach |
| --- | --- | --- |
| "Attribute names are case-insensitive, so passwords are case-insensitive too" | Misunderstands authentication; risks insecure login behavior | Delegate password verification to LDAP bind / Spring Security LDAP |
| `CN` and `cn` are two separate fields | Duplicate read/write logic or mapping bugs | Treat them as descriptors for the same attribute type |
| `cn` and `uid` are both strings, so they match identically | Wrong conclusions when filtering different attribute types | Check `EQUALITY` and `SUBSTR` of each type |
| `caseIgnoreMatch` equals Java lowercase | Unicode/whitespace/locale bugs and server-client mismatch | Let the server apply matching rules |
| If an equality filter matches, substring/ordering match the same way | Ignores separate rules and missing rule declarations | Check `EQUALITY`, `SUBSTR`, and `ORDERING` separately |
| `cn;lang-vi` and `cn;lang-en` are identical attribute descriptions | Loses option and language metadata | Preserve options precisely when accessing distinct value sets |
| `SINGLE-VALUE` prevents two entries from having the same email | Assumes non-existent directory-wide uniqueness | Implement dedicated uniqueness mechanisms/business constraints |
| Using `String.equalsIgnoreCase()` to check group membership | May mismatch DNs/entries across schemas and widen access | Use directory-supported DN/membership lookups and verify authorities in Spring Security |
| Concatenating user input into filters | Risk of LDAP filter injection | Use filter builders and escape per RFC 4515 |

**Note on DN-valued attributes:** `member` in `groupOfNames` typically has DN syntax and uses DN-appropriate matching rules. Matching this data type is not equivalent to comparing display names `cn` with `String.equalsIgnoreCase()`. For authorization, applications must also define how memberships map to `GrantedAuthority`.

**Note on passwords:** Authentication via LDAP bind verifies credentials on the server. Do not read `userPassword` through a repository, convert it to a string, and compare case in Java. Beyond security risks, schemas, ACLs, and hashed/encoded storage formats can make that approach completely invalid.

## 10. Hands-On Testing Scenarios

Assume a test LDAP server has a schema where `cn` uses `caseIgnoreMatch` and the illustrative `projectCode` attribute type uses `caseExactMatch`. Create valid test entries matching the real schema, then verify:

| Case | Action | Expectation to Verify |
| --- | --- | --- |
| Differently cased type name | `(cn=Nguyen Lan)` vs. `(CN=Nguyen Lan)` | Equivalent match results for the same attribute type |
| Differently cased value on `cn` | `(cn=Nguyen Lan)` vs. `(cn=nguyen lan)` | Matches per `caseIgnoreMatch` in the test schema |
| Differently cased value on `projectCode` | `(projectCode=Ab7)` vs. `(projectCode=ab7)` | Follows `caseExactMatch`; does not match by default |
| Substring | `(cn=*LAN*)` | Follows declared `SUBSTR`, not inferred from `EQUALITY` |
| Filter injection | Username input containing `*`, `(`, or `\` | Filter builder treats them as literal characters without changing query semantics |
| Unicode/whitespace | Accented strings, multiple spaces, different Unicode forms | Follows actual server rules; record exact inputs and results |
| Attribute options | `cn;lang-vi`, `cn;lang-en` | Options are preserved and values are not merged accidentally |
| Multi-valued attribute | One entry with multiple `cn` values | Server compares each value per rule; does not assume only one |
| Missing ordering rule | Query `>=` on a type without an ordering rule | Verify actual server behavior instead of guessing from Java |
| Access permissions | Same filter with accounts having different read ACLs | Distinguish non-match due to matching rule from visibility/permission limits |

### Example: Verifying the Filter Builder in an Integration Test

~~~java
String username = "lan*";
EqualsFilter filter = new EqualsFilter("uid", username);
String encoded = filter.encode();

// The '*' in username is escaped into a literal '*' in the LDAP filter.
// The result must be an equality query for the value "lan*", not a wildcard.
System.out.println(encoded);
~~~

To determine whether an entry is actually found, run `LdapTemplate.search(...)` against an LDAP test server with the target schema. The Java snippet above only demonstrates **safe filter construction**, not directory matching rules.

In integration tests, explicitly document the schema, bind account permissions, base DN, search scope, and TLS setup. When using connection pooling, ensure tests are not polluted by contexts bound with the wrong identity or misconfigured connections.

## 11. Self-Check Questions

1. Why are `(CN=Lan)` and `(cn=Lan)` normally interpreted as filters on the same attribute type?
2. Why can `(projectCode=Ab7)` behave differently from `(projectCode=ab7)`, even though `projectCode` can be written as `PROJECTCODE`?
3. An attribute type has `EQUALITY caseIgnoreMatch` but declares no `SUBSTR`. Can you guarantee `(x=*abc*)` will work?
4. Does `BasicAttributes(true)` change how the LDAP server compares attribute values?
5. Can `String.toLowerCase()` serve as a universal normalization standard for all LDAP data? Give at least two reasons.
6. When implementing login in Spring Security LDAP, which component is responsible for verifying passwords and which decides whether the user can access an endpoint?
7. Why must `cn;lang-vi` and `cn;lang-en` be considered separately when mapping data?

**Suggested answers:** (1) Type descriptor names are case-insensitive; (2) **value** casing is governed by `EQUALITY`; (3) no, `SUBSTR` is an independent rule; (4) no, it only configures a client-side JNDI container; (5) Unicode/locale differences, matching-rule string preparation, and differing syntaxes; (6) LDAP bind/server authenticates, while Spring Security enforces authorization based on authorities and application policies; (7) options can describe separate value sets.

## 12. Takeaways

- **Attribute names (descriptors) are case-insensitive.** `cn` and `CN` refer to the same type; aliases/OIDs are recognized through the schema.
- **Whether attribute values compare case-sensitively depends on matching rules.** Inspect `EQUALITY`, `SUBSTR`, and `ORDERING` on the type.
- **Do not normalize all values with lowercase in Java.** LDAP servers enforce their own rules for Unicode, whitespace, syntax, and matching.
- **Spring LDAP helps write queries and map data**, but does not replace the schema. Use `EqualsFilter` or query builders to escape filters, preserve exact attribute descriptions, and test against the server.
- **Authentication and authorization are distinct steps.** Attribute comparison rules do not replace bind-based password authentication or Spring Security access control.

### References

- [RFC 4512 — LDAP: Directory Information Models (attribute type, schema, attribute description)](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4518 — LDAP: Internationalized String Preparation](https://www.rfc-editor.org/rfc/rfc4518)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Java `BasicAttributes` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/BasicAttributes.html)
