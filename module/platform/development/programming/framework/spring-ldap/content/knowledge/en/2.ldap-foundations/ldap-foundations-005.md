# Schema, Syntax, Matching Rules, and Data Validation in LDAP

A Spring LDAP application can connect successfully, bind with the right account, and locate the DN branch, yet still be rejected by the server when adding or modifying an entry. The cause often lies in the **schema**: the entry is missing a required attribute, carries a disallowed attribute, has an invalid value type, or declares an invalid `objectClass` combination. Conversely, an LDAP filter that looks textually correct may produce unexpected results because a **matching rule** governs how the server compares values.

This lesson belongs to the **LDAP Foundations** section of Spring LDAP. Its goal is to explain the chain **schema → attribute type and object class → syntax → matching rule → data validation**, and then use that model to design entries, analyze errors, and write safe operations with `LdapTemplate`, `LdapClient`, or ODM. Illustrative examples use a hypothetical directory `dc=example,dc=org`; actual capabilities and policies must always be verified against the schema of the server in use.

## 1. What Is a Schema and When Does the Server Use It?

An **LDAP schema** is a collection of definitions and constraints describing the types of entries and attributes that the directory service understands. It resembles a data contract, though it cannot be equated directly with tables, columns, and foreign keys in a relational database.

Key components include:

| Schema Component | What It Describes | Examples |
|---|---|---|
| **Attribute type** | Name/OID, value type, matching rules, and constraints of an attribute | `cn`, `sn`, `uid`, `mail`, `member` |
| **Object class** | Entry type, parent class, and required/allowed attributes | `person`, `inetOrgPerson`, `groupOfNames` |
| **LDAP syntax** | Representation and valid format of a value | Directory String, IA5 String, Integer, DN |
| **Matching rule** | How to determine whether two values are equal, ordered, or match substrings | `caseIgnoreMatch`, `distinguishedNameMatch` |
| **DIT content/name/structure rules** | Additional constraints on entry content, RDN, and tree placement when supported by the server | Allowing an entry type only at a specific location/naming form |

The schema is enforced when creating entries, modifying attributes, changing object classes, and sometimes when renaming or moving entries. During queries, attribute and matching rule definitions tell the server how to evaluate filter conditions. Beyond schema, there are also **ACLs/access permissions, password policies, application constraints, and LDAP product configurations**: an entry that satisfies the schema is not guaranteed to be writable.

### Relationships Between Concepts

~~~mermaid
flowchart TD
    A["LDAP schema"] --> B["Attribute type"]
    A --> C["Object class"]
    B --> D["Syntax: valid value"]
    B --> E["Matching rule: how to compare"]
    C --> F["MUST / MAY and inheritance"]
    F --> G["Entry validation"]
    D --> G
    G --> H["Valid entry add/modify"]
    E --> I["Filter condition evaluation"]
    H --> J["Data in DIT"]
    J --> I
~~~

**Key distinction:** *syntax* answers "is this value in a permitted format?", whereas *matching rule* answers "when searching, how are two values considered a match?". A syntactically valid value can still violate business rules; for instance, an ASCII string may satisfy IA5 String syntax without necessarily being a valid email address.

## 2. Attribute Type: More Than Just a Field Name

Each **attribute type** typically has an **OID** (Object Identifier) for stable identification and may have human-readable names. For example, `cn` is the common alias for the *common name* attribute, standardized by OID `2.5.4.3`. Names such as `cn` and `uid` are merely convenient references; many servers accept both names and OIDs when published in the schema.

An attribute type definition may specify:

- **`NAME`**: the name or names of the attribute.
- **`SUP`**: parent attribute type; certain characteristics are inherited.
- **`SYNTAX`**: LDAP data type of the value.
- **`EQUALITY`**: equality matching rule, used by filters such as `(uid=linh)`.
- **`SUBSTR`**: substring matching rule, used by filters such as `(cn=Tran*)`.
- **`ORDERING`**: ordering matching rule, needed for corresponding comparison filters.
- **`SINGLE-VALUE`**: allows at most one value per entry.
- Other flags such as `NO-USER-MODIFICATION` for server-managed attributes.

Not every attribute specifies all of these clauses; a definition can inherit properties from `SUP`. Below is a **conceptual summary** of an attribute type, not a complete schema declaration to load into a server:

~~~text
Attribute type: uid
Meaning:         user identifier
Syntax:          Directory String
Equality:        caseIgnoreMatch
Substrings:      caseIgnoreSubstringsMatch
Cardinality:     per actual schema definition
~~~

### Familiar Attributes

| Attribute | Common Role | Typical Syntax/Matching Rule in Standard Schemas | Notes |
|---|---|---|---|
| `cn` | Display name / common name | Directory String; `caseIgnoreMatch` for equality | May contain Unicode; not unique by default |
| `sn` | Surname | Directory String; case-insensitive matching | Required for `person` |
| `uid` | User identifier | Directory String; `caseIgnoreMatch` | Not a directory-wide unique key by default |
| `mail` | Email address | IA5 String; `caseIgnoreIA5Match` in common definitions | Syntax does not verify that the email exists |
| `member` | DN of a group member | Distinguished Name; `distinguishedNameMatch` | Value is a DN, not a bare `uid` string |
| `uidNumber` | Numeric ID in POSIX schema, if present | Integer; `integerMatch` | Depends on additional schema, not present on all servers |

This table illustrates common definitions for learning how to read schemas; **it does not replace inspecting the active schema**. Organizations may add custom attributes, inherit other attributes, or enforce stricter policies.

## 3. Syntax: Valid Format of a Value

**LDAP syntax** dictates the format in which a value is represented. Common forms:

| Syntax | Used For | Reasonable Example | Common Pitfall |
|---|---|---|---|
| **Directory String** | Person names, descriptions, text data | `cn: Tran Mai Linh` | Does not mean any arbitrary string fits every attribute |
| **IA5 String** | Strings from the IA5/ASCII character set | `mail: linh@example.org` | Non-IA5 characters will fail syntax validation |
| **Integer** | Integer values in LDAP's defined format | `uidNumber: 10042` | Sending `10042.5` or letters is invalid |
| **Distinguished Name** | Reference to an entry by DN | `member: uid=linh,ou=people,dc=example,dc=org` | `linh` is not a DN |
| **Boolean** | Boolean flag | `TRUE` or `FALSE` per LDAP syntax | Does not accept `yes` or `1` by default |
| **Generalized Time** | Timestamp per LDAP rules | `20261127090000Z` | Must follow the permitted format and precision |
| **Octet String** | Byte data | Binary data of an appropriate attribute | Display/comparison behavior cannot be inferred as plain text |

**Syntax is not equivalent to business validation rules.** For example, `mail: abc` may satisfy IA5 character constraints at the syntax level, yet fail an email validation rule imposed by the application or server. Conversely, `mail: linh@ví-dụ.org` contains Unicode and does not fit an attribute using IA5 String when written directly like that; internationalized domain normalization and email address policies must be handled at the appropriate layer.

Values must also be **encoded/escaped according to context**:

- DNs have their own escaping rules per DN syntax (RFC 4514).
- LDAP search filters have their own escaping rules per filter syntax (RFC 4515).
- LDIF has value-representation rules, including Base64 encoding when needed; `::` in LDIF indicates a Base64-encoded value, not necessarily a binary data type.

Do not use filter escaping to concatenate DNs, or vice versa.

## 4. Matching Rules: What Does "Match" Mean?

The same displayed value can be compared under different rules. A matching rule is bound to an attribute type via the schema or explicitly requested with an **extensible match** when supported by the server and attribute.

### 4.1 Matching Groups

| Group | Sample Filter | Interpretation |
|---|---|---|
| **Equality** | `(uid=linh)` | Equality match based on `uid`'s `EQUALITY` rule |
| **Substring** | `(cn=Tran*)` | Substring match based on `cn`'s `SUBSTR` rule |
| **Ordering** | `(uidNumber>=1000)` | Requires an `ORDERING` rule on the numeric attribute |
| **Presence** | `(mail=*)` | Has at least one attribute value; does not prove the value is "business-valid" |
| **Approximate** | `(cn~=Linh)` | Implementation and support level depend on server/schema |
| **Extensible** | `(cn:caseExactMatch:=Tran Mai Linh)` | Requests a specific rule if the server permits using that rule with the attribute |

When `uid` is defined with `caseIgnoreMatch`, `(uid=LINH)` can match an entry with `uid: linh` due to case-insensitive comparison. That **does not mean** the server allows two entries with duplicate DNs, or automatically enforces global uniqueness on `uid` across the tree. A uniqueness policy is a separate requirement.

When `member` uses `distinguishedNameMatch`, the server compares using DN rules rather than plain character-by-character string comparison. Therefore, membership queries must provide a syntactically valid DN, for example:

~~~ldap
(&(objectClass=groupOfNames)(member=uid=linh,ou=people,dc=example,dc=org))
~~~

In RFC 4515 filter text, special characters such as `*`, `(`, `)`, `\`, and NUL inside **filter values** must be properly escaped. DN formatting variations, Unicode, and special characters should be handled by LDAP libraries rather than manual string concatenation.

### 4.2 What Happens When the Schema Declares No Matching Rule?

You cannot assume every attribute supports `=`, `>=`, `<=`, or substring search. For instance, using `(someAttr>=10)` is not guaranteed to be meaningful if `someAttr` has no ordering matching rule. Under LDAP filter evaluation, a match can evaluate to **UNDEFINED** when the server lacks a matching rule; the server may also return an error for unsupported requests or rules. Never interpret an empty search result as "data does not exist" when the filter condition itself is problematic.

Matching rules do not replace authentication and authorization. A filter returning an entry only proves the entry is visible and matches the condition under current read permissions; it does not verify that a user entered the right password.

## 5. Object Class: `MUST`, `MAY`, and `SUP` Constraints

If an attribute type describes an individual "field", an **object class** defines which fields an entry type uses. An object class can define:

- **`SUP`**: parent class, whose requirements are inherited.
- **`MUST`**: attributes requiring at least one value (may be inherited).
- **`MAY`**: attributes permitted to appear, though not required.
- **Class kind**: `STRUCTURAL`, `AUXILIARY`, or `ABSTRACT`.

A common user class chain:

~~~text
top                            [ABSTRACT]
└── person                      [STRUCTURAL; MUST: cn, sn]
    └── organizationalPerson    [STRUCTURAL; inherits person]
        └── inetOrgPerson       [STRUCTURAL; inherits organizationalPerson]
~~~

An `inetOrgPerson` entry must satisfy requirements inherited from `person`, including `cn` and `sn`. Attributes such as `mail`, `givenName`, or `uid` may be permitted by the relevant class definitions without being required by default.

**An entry may declare multiple `objectClass` values, but you cannot arbitrarily combine independent structural classes.** Normally an entry has one valid structural class hierarchy chain and may add auxiliary classes when permitted by the schema or content rules. `top` is the foundational abstract class, typically listed alongside other classes.

Example of a valid user entry, assuming the parent entry exists and the corresponding standard schema is enabled:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Tran Mai Linh
sn: Tran
givenName: Mai Linh
mail: linh@example.org
~~~

Analysis:

1. **DN/RDN**: `uid=linh` is the RDN, `ou=people,dc=example,dc=org` is the parent branch; the `uid` attribute has the matching value inside the entry.
2. **Object class**: the declared classes form a valid inheritance chain for a person.
3. **MUST**: both `cn` and `sn` have values.
4. **MAY**: `uid`, `givenName`, and `mail` are allowed in the assumed schema.
5. **Syntax**: `cn`/`sn` are valid text strings; `mail` in the example is an ASCII string.
6. **Other checks**: the parent entry must exist, the DN must not collide, the bind account must have sufficient permissions, and the server must accept the naming form.

Note: `member: uid=linh,...` in a `groupOfNames` entry is a **DN-reference attribute**, not a parent–child relationship in the tree, and is not enforced by default by the server as a foreign key.

### Three Different Error Cases When Declaring Entries

~~~ldif
# Example 1: missing sn, failing person's MUST requirement.
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Tran Mai Linh

# Example 2: invalid syntax for an Integer-typed attribute in the POSIX schema.
dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
uid: binh
cn: Nguyen Van Binh
sn: Nguyen
uidNumber: ABC
gidNumber: 100
homeDirectory: /home/binh

# Example 3: member of groupOfNames does not contain a DN.
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: linh
~~~

The snippets above are **deliberately invalid for analysis**. Example 2 also depends on whether the server has the POSIX schema installed and `posixAccount` rules enabled; `uidNumber: ABC` is invalid for the Integer syntax. Example 3 lacks a valid DN value in `member`. The exact error code returned may vary by server and error combination.

## 6. Validation Steps When Adding or Modifying Entries

When receiving an add-entry request, the server may evaluate the following conditions:

| Validation Layer | Question | Result if Violated |
|---|---|---|
| **DN and location** | Is the DN syntactically valid, does the parent exist, is the name unclaimed, does the RDN match policy? | E.g., invalid DN, no such object, entry already exists, naming violation |
| **Object class** | Is there a valid structural class, and is the inheritance relationship accepted? | Object class violation |
| **MUST** | Does the entry have all required attributes across all applicable classes? | Object class violation |
| **MAY and content rules** | Is the attribute allowed to appear on this entry type? | Object class violation or constraint violation depending on cause |
| **Syntax and cardinality** | Does the value match the format; does a `SINGLE-VALUE` attribute have more than one value? | Invalid attribute syntax or constraint violation |
| **Other limits** | Length, uniqueness, RDN naming, application policy, server plugins? | Constraint/naming violation or custom error |
| **ACL** | Does the bind identity have read/write permissions on the DN and attributes? | Insufficient access rights |

Several useful LDAP result codes for diagnosis:

| Result Code | LDAP Name | Investigation Hint |
|---|---|---|
| **17** | `undefinedAttributeType` | Attribute is not recognized by the schema |
| **19** | `constraintViolation` | Violates an attribute constraint or policy |
| **21** | `invalidAttributeSyntax` | Value does not conform to the attribute's syntax |
| **32** | `noSuchObject` | Referenced entry/branch does not exist |
| **34** | `invalidDNSyntax` | DN has invalid syntax |
| **50** | `insufficientAccessRights` | Account lacks sufficient permissions |
| **64** | `namingViolation` | DN/RDN or naming rule was violated |
| **65** | `objectClassViolation` | Object class, MUST, or allowed attributes are invalid |
| **68** | `entryAlreadyExists` | An entry with that DN already exists |

**Do not guess the exact root cause from a single result code alone.** For example, `objectClassViolation` can result from missing `sn`, adding a disallowed attribute, or combining classes incorrectly; you must inspect the DN, submitted values, schema, and server response/logs.

For a **modify** operation, the server typically validates *the resulting entry state after applying the modification*. Removing `sn` from a `person` entry without providing a valid replacement violates `MUST`. Changing `objectClass` can also render existing attributes disallowed.

## 7. Inspecting the Actual Schema of an LDAP Server

Examples in documentation illustrate common definitions; relying on a cheat sheet when programming against production is not enough. In LDAPv3, an entry can point to its **subschema subentry** via the `subschemaSubentry` operational attribute. A client can read this DN and query the schema definitions published by the server.

Example using `ldapsearch` on systems where it is available:

~~~bash
# Step 1: query where the schema is published for the application's base entry.
ldapsearch -LLL -x -H ldaps://ldap.example.org \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry

# Step 2: replace <SCHEMA_DN> with the DN returned in step 1.
ldapsearch -LLL -x -H ldaps://ldap.example.org \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "<SCHEMA_DN>" -s base \
  "(objectClass=*)" attributeTypes objectClasses \
  ldapSyntaxes matchingRules matchingRuleUse
~~~

`-W` prompts interactively for a password; never pass passwords on the command line or commit them to a repository. The example uses LDAPS and assumes the server certificate is properly verified. The subschema path varies across OpenLDAP, Active Directory, and other products; the user needs appropriate read permissions and some schema components may not be fully exposed.

When reading a definition:

1. Find the `uid` attribute (by name or OID) in `attributeTypes`, and check `SYNTAX`, `EQUALITY`, `SUBSTR`, `SINGLE-VALUE`, and `SUP`.
2. Find the `inetOrgPerson` class in `objectClasses`, and check `SUP`, `MUST`, `MAY`, and the class kind.
3. Follow the `SUP` chain up to parent classes/attributes to determine **effective constraints**, since a class may not repeat inherited requirements.
4. Check `dITContentRules`, `dITStructureRules`, and `nameForms` if the product uses them; also review account, password, and ACL policies.

Operational attributes are normally omitted from default regular attribute sets (e.g., when requesting `*`). When needed, request them explicitly by name such as `subschemaSubentry` or use syntax that selects operational attributes (such as `+` on servers that support it).

## 8. Applying This with Spring LDAP

Assume the application has a `ContextSource` and `LdapTemplate` configured with base DN `dc=example,dc=org`, a TLS connection, and a bind mechanism with appropriate permissions. When creating an entry, the application must provide schema-compliant attributes and use the DN builder API to handle escaping.

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addPerson(String uid, String cn, String sn, String mail) {
        // DN relative to ContextSource's base "dc=example,dc=org".
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);

        // uid is also used in the RDN.
        attrs.put("uid", uid);
        attrs.put("cn", cn);
        attrs.put("sn", sn);

        if (mail != null && !mail.isBlank()) {
            attrs.put("mail", mail);
        }

        ldapTemplate.bind(relativeDn, null, attrs);
    }
}
~~~

Each line in the example connects directly to the schema:

- `objectClass` defines the entry type and inheritance chain.
- `cn` and `sn` satisfy the `MUST` requirements from `person`.
- `uid` has the value matching the RDN and is also an attribute search filters can target.
- `mail` is treated as optional; the application should still validate values before sending, rather than relying on the LDAP server as the sole UI validation layer.
- `LdapNameBuilder` constructs the DN following RDN structure, avoiding manual string concatenation when names contain special characters.
- `ldapTemplate.bind(...)` asks the server to create the entry; it can still fail due to DN, schema, ACL, or connection issues.

On the search side, Spring LDAP constructs attribute conditions. Choose filters based on schema-confirmed matching rules:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<String> findNamesByUid(LdapTemplate ldapTemplate, String uid) {
    LdapQuery ldapQuery = query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

    return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get()
    );
}
~~~

With a typical schema, the equality condition on `uid` follows `caseIgnoreMatch`; all results still depend on search base, scope, ACLs, and existing data. User-supplied filter values should pass through Spring LDAP's query/filter builder so they are contextually escaped; never build filters via string concatenation such as `"(&(uid=" + uid + ")(objectClass=inetOrgPerson))"`.

**For `LdapClient` and ODM**, schema rules do not change: fluent APIs and Java annotations only change how requests are constructed or objects are mapped. Using ODM with `@Entry`, `@Id`, and `@Attribute` will not automatically fix an entry missing `sn` or permit an invalid object class. This lesson focuses on schema; TLS configuration, pooling, advanced error handling, and integration testing are subsequent operational topics in Spring LDAP.

### Layering Error Handling in the Application

When writing an entry fails, safely log diagnostic details such as operation type, relevant DN (when permitted), exception type, and LDAP result code if available. **Never log passwords, sensitive values, or raw bind credentials.** Spring LDAP exceptions can wrap JNDI errors and server results; the service layer should distinguish input/schema errors, permission errors, and infrastructure errors to return appropriate messages. Do not automatically retry an add-entry request rejected for a schema violation: fix the data or configuration first.

## 9. Scenario Analysis Exercise

A development team manages user and group entries with existing branches:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=linh
└── ou=groups
    └── cn=developers
~~~

The system presents four requests:

1. Add user `uid=linh` with `objectClass=inetOrgPerson`, `cn=Tran Mai Linh`, and `mail=linh@example.org`, without sending `sn`.
2. Search for the user with filter `(uid=LINH)` even though the stored value is `linh`.
3. Write `member: linh` onto the `groupOfNames` group.
4. Search for `uidNumber` greater than or equal to `1000` on a system without the POSIX schema installed.

**Solutions:**

- **(1)** The entry fails to supply the required `sn` attribute inherited from `person`. Add `sn` and ensure `uid`/RDN comply with the schema and server policies.
- **(2)** With `uid` using `caseIgnoreMatch` as in common schemas, `LINH` can match `linh`. However, do not rely on this match to claim `uid` is unique.
- **(3)** `member` usually has DN syntax, so use `member: uid=linh,ou=people,dc=example,dc=org`; ensure the group has all required `MUST` attributes and valid DN values.
- **(4)** If `uidNumber` is not declared, the filter/attribute may be rejected or cannot be properly evaluated; first verify the attribute type and ordering rule in the installed schema. Never assume the server compares numerically just because an attribute name contains `Number`.

## 10. Self-Check Questions

**Question 1.** Is a `mail` value containing only ASCII characters guaranteed to be a valid email address?

*Not necessarily.* IA5 String syntax checks the character set and value format at the LDAP layer; business email format and deliverability are additional checks.

**Question 2.** Why does an `objectClass: inetOrgPerson` entry still require `sn` even if the class definition itself may not list `sn`?

*Because constraints are inherited*: `inetOrgPerson` is a descendant of `person`, and `person` requires both `cn` and `sn`.

**Question 3.** What is the difference between `invalidAttributeSyntax` and `objectClassViolation`?

*Typically*, the former indicates a value that does not match the attribute's syntax, whereas the latter relates to object classes, required attributes, or allowed attributes for that entry type. Specific cases still require inspecting the server response.

**Question 4.** Why can the filter `(uid=LINH)` find `uid: linh`?

*Because of the matching rule*: standard definitions typically use `caseIgnoreMatch` for `uid` equality, not because all LDAP attributes are automatically case-insensitive.

**Question 5.** Can an entry that passes schema checks still be rejected?

*Yes.* Missing parent DN, an existing DN, insufficient ACL permissions, or a custom server policy can all cause the operation to fail.

## Further Reference

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry model, schema, and subschema information.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): core syntax and matching rule definitions.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): common attributes/object classes such as `cn`, `sn`, `person`, and `groupOfNames`.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515) and [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): escaping and syntax rules for filters and DNs.
- [RFC 4524 — COSINE LDAP/X.500 Schema](https://www.rfc-editor.org/rfc/rfc4524): application attribute definitions such as `mail`.

**Takeaway:** the **schema** defines data types and entry structure; **syntax** defines value format; **matching rules** govern how values are compared in searches; and **object class/`MUST`/`MAY`**, DN, ACLs, and server policies together determine whether an entry can be created or modified. Mastering this chain of relationships enables accurate filters, valid entries, and well-grounded error handling in Spring LDAP.
