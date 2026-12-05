# Case, Whitespace, and DN Comparison Rules

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a **displayed DN string**, a **DN parsed into RDNs**, and the **rules an LDAP server uses to determine whether two DNs are equal**.
- Explain the effects of letter case (*case*), whitespace, escape characters, attribute type aliases, and RDN order.
- Use `javax.naming.ldap.LdapName`, `Rdn`, and `LdapNameBuilder` in Spring LDAP to build and process DNs safely.
- Avoid mistakes from comparing DNs with `String.equals`, `equalsIgnoreCase`, or `trim` in queries, caches, authorization, and LDAP operations.

This lesson belongs to the **DN and Name** chapter of **SPRING_LDAP**. In Spring LDAP practice, from `ContextSource` configuration, `LdapTemplate`, `LdapClient`, and ODM to bind authentication, you constantly work with Distinguished Names (DNs). A DN that is off by a single space or interpreted under the wrong comparison rule can look up the wrong entry, fail to bind, or misidentify group memberships.

## 1. A DN Is a Structured Name, Not Just a String

Consider the DN:

~~~text
uid=lan,ou=People,dc=example,dc=org
~~~

This string consists of **Relative Distinguished Names (RDNs)**, separated by commas. Each RDN contains one or more **attribute type/value** pairs (Attribute Value Assertions, AVAs):

~~~text
uid=lan        <- entry's RDN
ou=People      <- organizational unit's RDN
dc=example     <- domain RDN
dc=org         <- root domain RDN
~~~

A DN represents the path from the entry to the root branch, written from the **most specific RDN on the left** to the **more root-ward RDN on the right**. RDN order in a DN is significant. Swapping `uid=lan` and `ou=People` describes a different name structure.

An RDN can contain multiple AVAs, for example:

~~~text
cn=Lan Nguyen+uid=lan,ou=People,dc=example,dc=org
~~~

Within the *same multi-valued RDN*, the order between AVAs separated by `+` **is not significant** under `distinguishedNameMatch`, provided the corresponding AVAs are actually equal.

When trying to answer "are these two DNs the same?", you must clarify whether you are comparing:

1. **Two character strings** (e.g. `String.equals`): are they character-for-character identical?
2. **Two names as parsed by Java** (e.g. `LdapName.equals`): are the RDNs and values after syntax parsing equivalent according to JNDI rules?
3. **Two DNs according to the LDAP server**: are they equal according to the *schema* and the attribute types' matching rules?

The three results **can differ**.

## 2. Case: Which Parts Does Letter Case Affect?

### 2.1. Attribute Type Names Are Case-Insensitive

Attribute type descriptors such as `cn`, `ou`, `dc`, and `uid` are case-insensitive in the type name:

~~~text
cn=Lan,ou=People,dc=example,dc=org
CN=Lan,OU=People,DC=example,DC=org
~~~

The corresponding descriptors differ only in *how the type is written*. An LDAP schema may also declare an **OID and descriptive names** for the same type; for example, `cn` is the familiar name for the attribute type with OID `2.5.4.3`. A server with its schema knows this equivalence; **a pure Java parser does not necessarily resolve aliases/OIDs against the server schema on its own**.

You should not conclude that two DNs with different type names in OID/descriptor form cannot point to the same entry merely because the strings look different.

### 2.2. Case of the **Value** Is Determined by Matching Rules

The crucial difference lies to the right of the `=` sign.

Consider two DNs:

~~~text
cn=Lan Nguyen,ou=People,dc=example,dc=org
cn=lan nguyen,ou=people,dc=example,dc=org
~~~

In a typical schema, `cn` and `ou` use **caseIgnoreMatch**, so changing letter case as in the example usually **does not change the value comparison result**. However, there is no rule saying "all DNs are case-insensitive." For an attribute type using **caseExactMatch** or another matching rule, the case of the value can be part of the identity.

| Component | Rule to remember | Example |
| --- | --- | --- |
| Type name (`CN`, `cn`) | Case-insensitive in descriptor spelling | `CN=Lan` and `cn=Lan` |
| Value of a type with `caseIgnoreMatch` | Case-insensitive per rule; may include specific Unicode/whitespace handling | `cn=Lan` vs `cn=lan` |
| Value of a type with `caseExactMatch` | Case-sensitive per rule | `customCode=AbC` vs `customCode=abc` may differ |
| Value with another matching rule or no suitable equality rule | Do not infer from the attribute name or data type alone | Check the server's schema |

Merely looking up a DN, reading it from logs, or seeing the name `cn` is not enough to assert that every value compares under `caseIgnoreMatch`. What decides it is *the attribute type definition and the matching rules applied by the server*.

### 2.3. Case of a DN String Is Not Case of a Password

In Spring LDAP, you may use a DN to identify the target entry, and then use that DN to **bind** during authentication. The question "which DN identifies the user?" is separate from "is the password correct?" Even if the server treats two spellings of a DN as equivalent, that does **not** make the password case-insensitive. Password verification must be performed by the LDAP server's authentication mechanism.

## 3. Whitespace: Where Does Position Matter?

Whitespace in DNs is tricky because there are two distinct concepts:

- **Whitespace around syntax tokens** when a parser reads a DN string form: some parsers accept and ignore whitespace around `,`, `=`, and `+`.
- **Whitespace that actually belongs to the value** of an AVA: it may need escaping in a DN string, and its comparison is governed by the attribute type's matching rule.

### 3.1. Whitespace Before or After Delimiters

Java's JNDI `LdapName` accepts ASCII whitespace around certain delimiters and ignores it when comparing parsed names, for instance:

~~~text
cn=Lan,ou=People,dc=example,dc=org
cn = Lan , ou = People , dc = example , dc = org
~~~

This is **parser behavior supported by Java**; you should not treat arbitrary whitespace insertion as a canonical format when exchanging DNs with other tools. RFC 4514 describes DN string syntax and **does not define a single canonical spelling**.

In particular, never apply `replaceAll("\\s+", " ")` or strip all whitespace across an *entire DN*. String-level transformations do not know the boundary between syntax characters and values.

### 3.2. Whitespace as Leading or Trailing Characters in a Value

If the actual name is `" Lan "` (one leading space and one trailing space), the RFC 4514 DN form must **escape** the leading and trailing spaces:

~~~text
cn=\ Lan\ ,ou=People,dc=example,dc=org
~~~

You can use the hex code `\20` to represent an ASCII space, for example:

~~~text
cn=\20Lan\20,ou=People,dc=example,dc=org
~~~

Both examples represent the same character sequence for the `cn` value after unescaping. By contrast, `cn=Lan` represents a sequence **without** leading/trailing spaces. Whether those two values are equal in LDAP still depends on `cn`'s matching rule.

**Do not use `trim()` to "clean up a DN"**. It can lose data if applied to values and does not understand escaping. For instance, `" Lan "` may be intentionally stored; stripping spaces creates a different value before the server ever gets to apply its comparison rules.

### 3.3. Consecutive Spaces Inside a Value

Example:

~~~text
cn=Lan  Nguyen,ou=People,dc=example,dc=org
cn=Lan Nguyen,ou=People,dc=example,dc=org
~~~

Do not assume that the two DNs are **always equal** or **always different**. String matching rules such as `caseIgnoreMatch` in the standard LDAP model include a preparation and whitespace-handling step; other rules may preserve the distinction. You must check that attribute's schema and how the server implements it.

Unicode also requires care: ASCII space (`U+0020`), non-breaking space (`U+00A0`), tab, and visually similar characters are not necessarily handled identically across all rules. String preparation rules may involve RFC 4518, yet you should **not** write a custom "normalize all Unicode" function and treat its output as a canonical DN for every directory.

### 3.4. Quick Reference Table

| DN form (abbreviated) | What actually changes | Can you conclude immediately? |
| --- | --- | --- |
| `cn=Lan` and `CN=Lan` | Case of **attribute name** | Equivalent in type spelling |
| `cn=Lan` and `cn=lan` | Case of **value** | Requires knowing the equality matching rule |
| `cn=\ Lan\ ` and `cn=\20Lan\20` | Escaping style for the same two spaces | Decoded values are identical |
| `cn=\ Lan\ ` and `cn=Lan` | Value with vs. without leading/trailing spaces | Requires knowing the equality matching rule |
| `cn=Lan  Nguyen` and `cn=Lan Nguyen` | Number of spaces between two words | Requires knowing the equality matching rule |
| `cn=Lan,ou=People` and `ou=People,cn=Lan` | Order of **two RDNs** | Two structurally different DNs |
| `cn=Lan+uid=l1` and `uid=l1+cn=Lan` | Order of AVAs **within the same RDN** | AVA order is insignificant under DN matching |

## 4. Escaping: Same Value, Multiple Representations

RFC 4514 specifies that special characters inside a value must be escaped when writing a DN as a string. Notable characters include:

- Comma `,`, plus `+`, double quote `"`, semicolon `;`, angle brackets `<`/`>`, and backslash `\`.
- `#` **if it appears at the start** of a value.
- Space **at the start or end** of a value.
- The NULL character and other characters that must/can be represented with appropriate hex escape syntax.

Example with `cn` value `"Nguyen, Lan"`:

~~~text
cn=Nguyen\, Lan,ou=People,dc=example,dc=org
cn=Nguyen\2C Lan,ou=People,dc=example,dc=org
~~~

Both `\,` and `\2C` represent a comma belonging to the **value**, not a comma separating two RDNs. Both forms parse to the same AVA value.

Example of a value starting with `#`:

~~~text
cn=\#001,ou=People,dc=example,dc=org
~~~

An unescaped leading `#` in RFC 4514 syntax can signify the start of a hex-encoded value, so omitting the escape can cause a parser to misinterpret it or throw an error.

Example of a value containing a backslash `"A\B"`:

~~~text
cn=A\\B,ou=People,dc=example,dc=org
~~~

**Do not split DNs with `split(",")`.** On `cn=Nguyen\, Lan,ou=People,...`, a naive string split breaks the `cn` value. Similarly, `split("+")` is not a reliable way to read multi-valued RDNs.

## 5. The `distinguishedNameMatch` Rule Under RFC 4517

LDAP uses the **`distinguishedNameMatch`** matching rule to compare values with DN syntax where applicable. Two DNs are equal under this rule when:

1. They have the **same number of RDNs**.
2. The RDNs **at each corresponding position** are equivalent.
3. Each corresponding pair of RDNs has the **same number of AVAs** and the same attribute types; **the order of AVAs within an RDN does not matter**.
4. AVA values of the same type are compared according to the **attribute type's equality matching rule** declared in the schema.

Therefore, the DN comparison rule **cannot be reduced to** "lowercase the whole string and compare." The matching rule applies schema information at each AVA.

~~~mermaid
flowchart TD
    Start["Two DNs A and B"] --> RdnCount{"Same number of RDNs?"}
    RdnCount -->|No| Diff["Not equal"]
    RdnCount -->|Yes| AtPos{"Each RDN at same position<br/>has matching AVA set?"}
    AtPos -->|No| Diff
    AtPos -->|Yes| Rules{"Each AVA value equal under<br/>attribute type's equality rule?"}
    Rules -->|Yes| Equal["Equal per distinguishedNameMatch"]
    Rules -->|No| Diff
    Rules -->|Undefined| Undef["Result may be Undefined"]
~~~

Under the standard rule, an AVA comparison can evaluate to **Undefined** if no applicable matching rule can be applied; this is different from automatically treating every incomparable case as `false`.

### Example: Multi-Valued RDN

~~~text
cn=Lan+uid=l1,ou=People,dc=example,dc=org
uid=l1+cn=Lan,ou=People,dc=example,dc=org
~~~

Both DNs preserve the order of **the RDNs**; only the order of **the two AVAs inside the first RDN** is swapped. Under `distinguishedNameMatch`, AVA order does not create a difference, provided the types and values match accordingly.

However:

~~~text
cn=Lan,uid=l1,ou=People,dc=example,dc=org
~~~

This DN has a separate RDN `uid=l1`; it is **structurally different** from the multi-valued form `cn=Lan+uid=l1,ou=People,...`.

## 6. Comparison in Java/Spring LDAP: `String` vs. `Name`

### 6.1. Do Not Use `String.equals` for "Same DN?"

~~~java
String a = "cn=Lan,ou=People,dc=example,dc=org";
String b = "CN=Lan,OU=People,DC=example,DC=org";

System.out.println(a.equals(b)); // false: character comparison
~~~

`String.equals` is useful when you need to verify that two stored strings are **character-for-character identical** (such as testing a formatter's output). But it does not understand DNs, RDNs, escaping, or equality matching rules.

`equalsIgnoreCase` is still insufficient: it does not parse `\,`/`\2C`, does not know RDN boundaries, and does not read the schema to know which types use `caseExactMatch`.

### 6.2. Using `LdapName` for Parsing and JNDI Comparison

`javax.naming.ldap.LdapName` is a `javax.naming.Name` implementation capable of parsing a DN into RDNs. Example:

~~~java
import javax.naming.ldap.LdapName;

LdapName a = new LdapName(
    "cn=Nguyen\\, Lan,ou=People,dc=example,dc=org"
);
LdapName b = new LdapName(
    "CN=nguyen\\2C lan,OU=People,DC=example,DC=org"
);

System.out.println(a.equals(b)); // true per JNDI LdapName rules
~~~

In a Java string literal, you must write `\\` to produce **one** actual `\` character in the DN string. Thus, Java source syntax `"\\2C"` corresponds to the LDAP escape `\2C`.

`LdapName.equals` recognizes equivalent escape forms and ignores AVA order within multi-valued RDNs. However, according to `LdapName`'s Javadoc, Java's comparison treats **attribute types and string/binary values case-insensitively**. That is a rule of the **JNDI class**, not a query against the LDAP server's schema.

**Important consequence:** if a directory has an attribute type using `caseExactMatch`, two `LdapName` instances differing only in value case may be evaluated as equal by Java while the LDAP server evaluates them as different. Conversely, an attribute type alias (`cn` vs. OID `2.5.4.3`) may be understood by the server as the same type per its schema while the Java parser lacks the information to draw that conclusion. Thus, `LdapName.equals` is a useful client-side structural comparison, **not a guarantee of identical results with `distinguishedNameMatch` across every server and schema**.

### 6.3. Do Not Manipulate Based on Display String Order

DN display syntax is "leaf first, root last":

~~~text
cn=Lan,ou=People,dc=example,dc=org
~~~

In the `LdapName` API, component indexing at `getRdn(0)` starts at the **least specific RDN**, so for the DN above `getRdn(0)` is `dc=org` and `getRdn(size()-1)` is `cn=Lan`.

~~~java
import javax.naming.ldap.LdapName;

LdapName dn = new LdapName(
    "cn=Lan,ou=People,dc=example,dc=org"
);

System.out.println(dn.getRdn(0));                 // dc=org
System.out.println(dn.getRdn(dn.size() - 1));     // cn=Lan
~~~

When working with names and OUs, use the RDN API instead of string manipulation. This is especially important if an RDN has an escaped comma in its value.

## 7. Building DNs Properly with Spring LDAP

### 7.1. `LdapNameBuilder`: Escaping Input Values

Spring LDAP provides `LdapNameBuilder` to construct DNs from type/value pairs. This is the right choice when information such as a username or OU name comes from input data:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String displayName = " Nguyen, Lan ";

Name dn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "People")
    .add("cn", displayName)
    .build();

System.out.println(dn);
// Example output: cn=\ Nguyen\, Lan\ ,ou=People,dc=example,dc=org
~~~

The builder accepts **raw values** and handles RDN escape syntax. Do not pre-escape the value manually and pass it to the builder as an ordinary value: the `\` could be treated as a data character and escaped a second time.

### 7.2. If You Need to Escape an Individual RDN Value

JNDI provides `Rdn.escapeValue`:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

String commonName = "Nguyen, Lan";
String escaped = Rdn.escapeValue(commonName);

LdapName dn = new LdapName(
    "cn=" + escaped + ",ou=People,dc=example,dc=org"
);
~~~

The snippet above only combines a **fixed `cn` type** with an escaped value; in applications, prefer the builder to handle the whole DN structure, especially when multiple components are dynamic.

**Do not confuse DN escaping with LDAP filter escaping.** A DN specifies an entry; a filter searches for entries by attribute, such as `(uid=lan)`. They use different syntaxes. To pass a value into a filter with `LdapTemplate`, use `EqualsFilter`/`LdapQueryBuilder` or an appropriate parameter-binding mechanism. Passing a DN-escaped string into a filter can produce the wrong query.

### 7.3. Base DN and Relative DNs

Suppose `ContextSource` is configured with a base:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
~~~

When calling certain `LdapTemplate` or `LdapClient` APIs, the DN/search base may be used **relative** to the configured base. For example, `ou=People` is a branch inside `dc=example,dc=org`. Passing `ou=People,dc=example,dc=org` where a relative name is expected can duplicate the base or query the wrong path, depending on the API.

Whether two names **differ in prefix/suffix due to base configuration** is a matter of *path and context*, not case or whitespace differences. Keep consistent conventions in your codebase on whether you store **full DNs** or **relative DNs**.

## 8. Consequences in Search, ODM, Authentication, and Groups

### Searching and Entry Operations

When querying an entry by DN or performing modify/unbind operations, use a properly constructed `Name` object and understand `ContextSource` scope. Do not lowercase DNs yourself, collapse whitespace, or split on commas.

A server may return a DN formatted differently from the input; because RFC 4514 **does not standardize a canonical string**, do not treat formatting differences between two printed strings as proof that the entry changed identity.

### ODM and `@Id`

In Spring LDAP ODM, the DN is typically represented by a `javax.naming.Name` field annotated with `@Id`. When using Spring Data LDAP repositories, this name is what identifies the entry in the directory. Do not build identifier keys using `dn.toString().toLowerCase()`: that can accidentally merge DNs that the server treats as distinct or create unstable keys.

If you need a durable identifier across entry renames/moves, consider a directory-supported dedicated identifier attribute, such as `entryUUID` on some LDAP servers or `objectGUID` in Active Directory, read with the appropriate mechanism and data type. A DN can **change when renaming an RDN or moving OUs**.

### Bind and Spring Security LDAP

When Spring Security LDAP searches for a user's DN and then binds, the exact discovered DN must flow into the authentication step. The existence of an entry or a client-side `LdapName.equals` check does not replace a bind operation verifying the password. Places that compare a user's DN against a group's `member` attribute must follow the group definition and the server's matching rule enforcement—never use ad-hoc string comparison to grant sensitive permissions.

### TLS, Pooling, and Connection Errors

A mishandled DN can surface as "user not found" or "bind failed," yet the actual cause might also be permissions, TLS certificates, timeouts, or a connection pool using the wrong identity. When diagnosing:

- Log structural information and the operation type as needed, but **never log passwords** and minimize exposing sensitive DNs in public logs.
- Distinguish client-side DN parsing errors from `NameNotFoundException`, permission errors, bind errors, and connection errors.
- Use LDAPS/StartTLS with proper certificate validation; DN normalization cannot fix TLS or ACL errors.

## 9. Practical Scenario

**Context:** A directory contains an employee identified by a DN whose `cn` contains a comma:

~~~text
cn=Nguyen\, Lan,ou=People,dc=example,dc=org
~~~

An API receives `displayName` from a form and wants to look up or update the entry.

### Error-Prone Approach

~~~java
String dn = "cn=" + displayName + ",ou=People,dc=example,dc=org";
// displayName = "Nguyen, Lan" => the comma is treated as an RDN boundary
~~~

Or:

~~~java
String normalized = dn.toLowerCase().replaceAll("\\s+", "");
// Alters the value, breaks structure/escaping, and ignores matching rules.
~~~

### Appropriate Approach

~~~java
Name personDn = LdapNameBuilder
    .newInstance("ou=People")       // Relative to the configured base
    .add("cn", displayName)          // Raw value, escaped by the builder
    .build();

// Example: ldapTemplate.lookup(personDn);
// Use only if ContextSource configuration and lookup permissions are appropriate.
~~~

To confirm whether two names *represent the same entry on the server*, use an LDAP operation targeting the DN or retrieve a trusted system identifier attribute. `LdapName.equals` helps compare parsed names in Java, but it does not replace the server's real schema and data.

### Check-Yourself Exercise

Consider the following pairs of DNs (assuming the same base is used):

1. `cn=Lan,ou=People` and `CN=Lan,OU=People`.
2. `cn=Lan,ou=People` and `cn=lan,ou=people`.
3. `cn=Nguyen\, Lan,ou=People` and `cn=Nguyen\2C Lan,ou=People`.
4. `cn=\ Lan\ ,ou=People` and `cn=Lan,ou=People`.
5. `cn=Lan+uid=lan,ou=People` and `uid=lan+cn=Lan,ou=People`.
6. `cn=Lan,ou=People` and `ou=People,cn=Lan`.

Classify each answer under three levels: **equal by syntax/type**, **depends on matching rule**, or **different DN structure**. Then explain whether `String.equals` and `LdapName.equals` necessarily match the server's result.

**Hints:**

- (1) Type names differ in case; these represent the same type.
- (2) Value case depends on the equality rule; common `caseIgnoreMatch` treats them as equivalent.
- (3) Two escape forms of the same comma, yielding the same decoded value.
- (4) Actual values differ in leading/trailing whitespace; server-side comparison depends on the rule.
- (5) Swapping AVAs inside a multi-valued RDN does not change the DN under `distinguishedNameMatch`.
- (6) Changes the **RDN** order, so these are structurally different names.
- `String.equals` compares characters; `LdapName.equals` parses syntax but **does not use the server schema**, so neither can guarantee the server's outcome in every case.

## 10. Checklist When Coding DNs in a Spring Application

- [ ] Use `LdapNameBuilder` or `LdapName`/`Rdn` instead of manipulating DNs as free-form strings.
- [ ] Distinguish full DNs from relative DNs per `ContextSource` configuration.
- [ ] Escape values using **DN syntax**, and use a separate mechanism for **LDAP filters**.
- [ ] Never call `trim()`, `toLowerCase()`, or collapse whitespace across an entire DN to determine identity.
- [ ] Understand that attribute type and equality matching rules govern **value** comparison.
- [ ] Test multi-valued RDNs, escaped commas, and DNs containing leading/trailing spaces.
- [ ] Do not rely on `LdapName.equals` as the sole identity check when making authorization decisions.
- [ ] In integration tests, cover `caseExactMatch` or custom schema cases if supported by the directory.
- [ ] Do not use a DN as an immutable key if business workflows allow renaming or moving entries.

## 11. Summary

**Attribute type case**, **value case**, **syntactic whitespace**, **data whitespace**, and **escaping style** are five separate concerns. LDAP servers compare DNs under `distinguishedNameMatch`, relying on RDN/AVA structure and attribute types' equality matching rules. Java's `LdapName` provides useful parsing and name comparison, yet it does not carry the server's full schema context.

In Spring LDAP, the reliable practice is to construct DNs with `LdapNameBuilder`, pass `Name` objects to `LdapTemplate`/ODM, manage the base DN explicitly, and let the LDAP server enforce the appropriate rules when looking up, binding, or modifying entries.

### References

- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules (Section 4.2.15: distinguishedNameMatch)](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4518 — LDAP: Internationalized String Preparation](https://www.rfc-editor.org/rfc/rfc4518)
- [Java SE — `javax.naming.ldap.LdapName`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html)
- [Java SE — `javax.naming.ldap.Rdn`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html)
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
