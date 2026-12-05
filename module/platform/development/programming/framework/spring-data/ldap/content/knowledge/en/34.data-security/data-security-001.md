# Preventing LDAP Injection in Filters and DNs

In **Spring Data LDAP**, applications often receive input from login forms, user search screens, or administrative APIs and convert that input into an LDAP query or a **Distinguished Name (DN)** to read, create, or modify entries. If untrusted data is concatenated directly into LDAP syntax, users can accidentally or intentionally alter the meaning of the query, select the wrong entry, or direct operations to an unintended directory branch. This class of vulnerabilities is known as **LDAP injection**.

The two most common places where mistakes occur are **values inside LDAP search filters** and **values inside DNs/RDNs**. Each has its own escaping rules; handling one properly does not automatically protect the other. This lesson focuses on building filters and DNs safely when using `LdapTemplate`, query builders, and the Spring Data LDAP repository model.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify where input data can alter LDAP query syntax or search scope.
- Distinguish between escaping **filter values per RFC 4515** and escaping **DNs per RFC 4514**.
- Use `LdapQueryBuilder` and `EqualsFilter` to pass search values as data.
- Use `LdapNameBuilder` and `LdapName` to handle DNs instead of string concatenation.
- Restrict searchable attributes, base DNs, and operation permissions; write tests for inputs containing special characters.

## 2. Identifying the Two Surfaces of LDAP Injection

LDAP organizes entries into a tree. Here is an example:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=admins
    └── uid=operator
```

With this sample data, an application can:

1. **Search for an entry** under `ou=people` using the filter `(uid=alice)`.
2. **Access an entry by name** using the relative DN `uid=alice,ou=people`.

If the `alice` portion comes from a request, the application must treat it as a **value**, not as a complete piece of LDAP syntax.

| Context | Syntax surrounding the value | Characters easily misinterpreted | Recommended API |
| --- | --- | --- | --- |
| Search filter | `(uid=<value>)` | `*`, `(`, `)`, `\`, NUL | `LdapQueryBuilder`, `EqualsFilter` |
| DN/RDN | `uid=<value>,ou=people` | `,`, `+`, `=`, `\`, special whitespace, leading `#` | `LdapNameBuilder`, `LdapName` |

The two injection types have different impacts. **Filter injection** can cause a query to return more entries, alter logical conditions, or cause results to be misused in account/permission checks. **DN injection** can cause a name string to be parsed into multiple RDNs, leading to selecting the wrong location in the tree or targeting the wrong entry in a write operation. Actual impact still depends on the permissions of the bound account, directory configuration, and how the application handles results.

## 3. Filter Injection: How `*` Can Alter a Query

LDAP filters use syntax defined in RFC 4515. A simple equality filter looks like this:

```ldap
(uid=alice)
```

If you build a filter like the following, external input becomes part of the **syntax**:

```java
// UNSAFE example: do not use in production applications.
String filter = "(uid=" + uidFromRequest + ")";

List<String> results = ldapTemplate.search(
        "ou=people",
        filter,
        (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
);
```

Simply setting `uidFromRequest = "*"` produces the filter `(uid=*)`. In LDAP syntax, this is a **presence check for the `uid` attribute**, no longer a search for a user whose `uid` value is literally `*`. If the code proceeds to take the first record to establish identity, the vulnerability can become severe.

A filter also has logical structures such as `(&(...)(...))`, `(|(...)(...))`, and `(!( ... ))`. Therefore, concatenating input strings into a filter can alter the number of conditions or the AND/OR relationship when special characters are present. Testing only with normal input like `alice` will not reveal the bug.

### 3.1. Escaping Filter Values per RFC 4515

Inside the **value of a filter assertion**, the following characters must be represented as hex codes with a backslash:

| Original character | Representation in filter | Reason |
| --- | --- | --- |
| `*` | `\2a` | A raw `*` acts as a wildcard/presence operator. |
| `(` | `\28` | Opens a filter group structure. |
| `)` | `\29` | Closes a filter group structure. |
| `\` | `\5c` | Escape prefix character. |
| NUL (`U+0000`) | `\00` | The NUL byte must be escaped. |

For example, the search value `alice*` needs to be passed as a literal value:

```text
User input value:             alice*
Wrong filter via concat:      (uid=alice*)
Filter with literal '*':      (uid=alice\2a)
```

In the final representation, the server searches for **a value containing an actual asterisk**, rather than performing prefix matching. Other Unicode characters must also be validly represented in UTF-8; if you need to handle bytes or names at a low level, use an RFC-compliant library rather than writing your own escaper.

**Do not use a single escape function for both filters and DNs.** For example, a comma acts as an RDN separator in a DN, whereas a normal comma is not a separator in a filter value. Conversely, `*` has special meaning in a filter, but it is not an RDN separator in a DN.

## 4. Safe Searching with Spring LDAP

### 4.1. Using `LdapQueryBuilder` to Treat Values as Data

Spring LDAP's query builder API constructs filter structures from typed components rather than requiring the application to concatenate strings:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectorySearch {
    private final LdapTemplate ldapTemplate;

    public DirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds(String uidFromRequest) {
        if (uidFromRequest == null || uidFromRequest.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")              // Fixed by business logic
                .where("uid").is(uidFromRequest); // Value is encoded

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        attrs.get("uid").get().toString()
        );
    }
}
```

When `uidFromRequest` contains `*`, `(`, or `\`, the `is(...)` condition encodes the value according to filter rules. It does not turn the input into a wildcard operator or a new AND/OR group. In this example, `base` and the attribute name `uid` are decided by the developer; they are not taken directly from the user.

If multiple conditions are needed, let the builder combine fixed conditions:

```java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uidFromRequest);
```

Do not build an entire filter via string concatenation and pass it to `.filter(rawFilter)` with untrusted data. Some APIs intentionally allow passing a **raw filter** for writing complex expressions; use them only when the entire syntax is generated by trusted code and dynamic values have been contextually encoded.

### 4.2. Using `EqualsFilter` When a Filter Object Is Needed

Spring LDAP also provides a filter-building library:

```java
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.AndFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", uidFromRequest));

String encodedFilter = filter.encode();

List<String> results = ldapTemplate.search(
        "ou=people",
        encodedFilter,
        (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
);
```

`EqualsFilter` encodes the **comparison value**; `AndFilter` builds the logical AND structure. Even so, the developer must still control **attribute names**, **search base**, search scope, and the operators used. Do not pass client-supplied attribute names or filter templates directly into the API.

### 4.3. If Users Can Choose Search Fields, Use a Whitelist

Suppose the UI allows searching by account ID or display name. Do not let the client send arbitrary LDAP attribute strings directly, such as `userPassword`. Map the business choice to a set of allowed attribute names:

```java
String ldapAttribute = switch (searchFieldFromRequest) {
    case "userId" -> "uid";
    case "displayName" -> "cn";
    default -> throw new IllegalArgumentException("Search field is not allowed");
};

LdapQuery ldapQuery = query()
        .base("ou=people")
        .where(ldapAttribute).is(searchTermFromRequest);
```

This is an **allowlist** for the query structure; the query builder handles encoding the **value**. Two control layers address two different risks.

## 5. DN Injection: How Commas Can Alter the Tree

LDAP DNs use string syntax per RFC 4514. A DN such as:

```text
uid=alice,ou=people,dc=example,dc=com
```

is composed of **RDNs** separated by commas. The leftmost part is the entry's RDN (`uid=alice`); the parts to the right are the entry's ancestors in order.

The following code is dangerous because it concatenates the `uid` value into a structured name:

```java
// UNSAFE example.
String relativeDn = "uid=" + uidFromRequest + ",ou=people";
ldapTemplate.lookup(relativeDn, (AttributesMapper<String>) attrs ->
        attrs.get("cn").get().toString());
```

When the input contains a comma and an `attribute=value` pair, the name syntax can end up with an unintended extra RDN. As a result, the operation may read or write a different entry than the program intended. For write operations such as `bind`, `modifyAttributes`, or `rename`, DN control is even more critical.

### 5.1. DN Escaping Is Not the Same as Filter Escaping

In an RDN value, RFC 4514 requires escaping syntax characters such as `,`, `+`, `"`, `\`, `<`, `>`, `;`, `=`, NUL; in addition to leading/trailing spaces and a leading `#` character. Either a backslash before the character or an appropriate hex representation may be used.

| Intended RDN value | Representation in DN | Key takeaway |
| --- | --- | --- |
| `Doe, Jane` | `cn=Doe\, Jane` | The comma belongs to the value, not an RDN separator. |
| `R&D+Ops` | `cn=R&D\+Ops` | The `+` belongs to the value, not a multi-valued RDN. |
| `#team` | `cn=\#team` | A leading `#` in a value must be escaped. |
| `Alice=1` | `cn=Alice\=1` | The equals sign is data inside the value. |

For instance, the DN `cn=Doe\, Jane,ou=people,dc=example,dc=com` still has three RDNs. Do not split a DN with `split(",")` because an escaped comma still belongs to the value.

### 5.2. Using `LdapNameBuilder` Instead of String Concatenation

With Spring LDAP, construct DNs from individual **attribute types** and **values**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uidFromRequest)
        .build();

// Example: uidFromRequest = "alice,ou=admins"
// The comma and equals sign stay inside the uid value,
// and are not interpreted as another RDN.
```

The builder handles the RDN escaping representation and the ordering of DN components. In this example, `ou=people` is a trusted branch decided by the application. **Do not pass a raw user-supplied DN string into the builder as a trusted name segment**; doing so can reintroduce unauthorized structure.

Suppose `spring.ldap.base` is configured as `dc=example,dc=com`. The relative DN produced by the code above is `uid=<value>,ou=people`. Normally `LdapTemplate` applies the base from `ContextSource` when executing operations; do not append `dc=example,dc=com` again.

Example using the constructed DN to read a single entry:

```java
String commonName = ldapTemplate.lookup(
        relativeDn,
        (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
);
```

If you need to create an entry using `LdapTemplate.bind(...)`, you can use that same `relativeDn` with a set of `Attributes` valid for the directory's schema and `objectClass`. Safe DN construction protects the **name structure**; it does not automatically verify permission to create entries or whether attributes are writable.

### 5.3. When Input Is a Full DN: Parse and Validate Scope

Some administrative APIs accept a **complete DN** to select an entry. In that case, escaping the entire string as a single RDN value would defeat the purpose. You must parse it into a name structure, validate its syntax, scope, and permissions before operating on it.

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public static LdapName parseAllowedPersonDn(String suppliedDn)
        throws InvalidNameException {

    LdapName dn = new LdapName(suppliedDn);
    LdapName allowedParent =
            new LdapName("ou=people,dc=example,dc=com");

    // JNDI LdapName indexes from the rightmost component of the DN string.
    // Here startsWith compares from the root components of the Name.
    if (!dn.startsWith(allowedParent)
            || dn.size() != allowedParent.size() + 1) {
        throw new IllegalArgumentException(
                "DN must be a direct child entry of ou=people");
    }

    if (!"uid".equalsIgnoreCase(dn.getRdn(dn.size() - 1).getType())) {
        throw new IllegalArgumentException("Entry must use a uid RDN");
    }

    return dn;
}
```

`LdapName` allows structural component comparisons, avoiding bugs from using `String.endsWith(...)` or `contains(...)` on DN strings with different escaping or formatting representations. The example above accepts only **direct children** under a fixed parent; if the application allows multi-level subtrees, you must specify a different policy and check each branch explicitly.

Parsing/restricting a DN is an **input check**, not a substitute for authorization. The application must still verify that the caller has permission on the target entry, and the LDAP account must have appropriate server-side ACLs. In typical user-handling APIs, it is safer to accept a **uid** as data and build the DN under a fixed branch yourself, rather than accepting an arbitrary DN.

## 6. Do Not Confuse Escaping, Validation, and Authorization

These three mechanisms complement one another:

| Mechanism | Question it answers | Example |
| --- | --- | --- |
| **Context-aware escaping/encoding** | Could input characters be interpreted as LDAP syntax? | `where("uid").is(uid)`; `LdapNameBuilder.add("uid", uid)`. |
| **Business validation** | Does this value match the accepted format, length, and data type? | Rule that `uid` is 1–64 chars long, containing only letters/digits/`._-`. |
| **Authorization/ACL** | Are the caller and bound account allowed to read/write this entry? | Only admins can view `ou=admins`; service account is restricted to specific branches. |

A `uid` containing no special characters may still belong to a user whom the caller is not permitted to view. Conversely, a business-valid value still needs encoding if used in a filter or DN. Do not use regex validation as a replacement for escaping.

Example format check for an account ID in an **ASCII-only** system:

```java
import java.util.regex.Pattern;

private static final Pattern UID_PATTERN =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

static String validateUid(String uid) {
    if (uid == null || !UID_PATTERN.matcher(uid).matches()) {
        throw new IllegalArgumentException("Invalid uid");
    }
    return uid;
}
```

This is an **illustrative business rule**, not a universal LDAP requirement. Systems that require Unicode or identifiers with special characters must design appropriate rules while still using builders for all dynamic values.

## 7. Controls Needed Beyond Escaping

**Attribute names and operators:** keep them fixed or selectable via an allowlist. Do not accept an entire `(uid=...)` clause, attribute name, operator, or `(|...)` string from the client as a complete filter.

**Base DN and search scope:** select known branches from configuration and business logic. Escaping a value in `where(...)` does not stop an application from letting a client freely switch `base` to another branch. Use the narrowest sufficient search scope (entry, one-level, subtree) and limit results where appropriate.

**Repository parameters:** Spring Data LDAP methods such as `findByUid(String uid)` express criteria by attribute; keep passing data as **parameters** to the query mechanism rather than building a raw LDAP filter from input. When writing custom methods with `LdapTemplate`, follow the same filter and DN construction practices.

**Schema constraints:** `objectClass` and LDAP attributes define what makes an entry valid on create/update. Preventing injection does not mean every entry from a request should be writable. Do not grant arbitrary control over `objectClass` or sensitive attributes.

**Connections and privileges:** use TLS for LDAP when transmitting credentials and sensitive data; verify server certificates; store secrets outside source code; configure ACLs following the principle of least privilege. A flaw in a filter must never turn a service account into an administrator over the entire directory.

**Resource limits:** queries with intentional wildcards, broad scopes, or expensive conditions can exhaust resources even without injection. Apply LDAP size/time limits, pagination, and appropriate query limits.

**Error messages and logs:** do not log passwords or sensitive data; avoid returning raw filters, internal DNs, and directory details to end users. Record correlation IDs and necessary technical details in appropriately protected logs.

## 8. Testing Escaping and Search Behavior

Testing should be split into two layers: verifying **how the builder encodes values** and verifying **actual directory results**. A unit test checking only the escaped string is not enough to prove base, permissions, and schema behavior in a running environment.

### 8.1. Testing That a Filter Does Not Interpret `*` as a Wildcard

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class SafeFilterTest {
    @Test
    void escapesAsteriskAsLiteralValue() {
        String filter = new EqualsFilter("uid", "alice*").encode();
        assertEquals("(uid=alice\\2a)", filter);
    }
}
```

In a Java string literal, `"\\2a"` represents a single backslash followed by the characters `2a` in the filter. The hex digits may be uppercase or lowercase depending on the encoder; what matters is that the `*` in the value is escaped.

### 8.2. Testing That a DN Preserves Commas Inside an RDN

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class SafeDnTest {
    @Test
    void keepsCommaInsideRdnValue() {
        LdapName dn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("cn", "Doe, Jane")
                .build();

        assertEquals(2, dn.size());
        assertEquals("Doe, Jane",
                dn.getRdn(dn.size() - 1).getValue());
    }
}
```

The test checks the **`Name` structure** rather than only comparing DN strings, because some characters can be represented by multiple valid escape forms.

### 8.3. Test Case Matrix

| Input | Expectation with equality search filter | Expectation with DN builder |
| --- | --- | --- |
| `alice` | Matches `alice` exactly. | Single RDN `uid=alice`. |
| `*` | `*` is treated as data, not presence/wildcard. | One RDN value containing `*`, no extra RDN. |
| `a(b)` | Parentheses are encoded, filter structure unchanged. | Parentheses are RDN data. |
| `Doe, Jane` | Comma is data in the filter. | Comma is escaped, not split into two RDNs. |
| `Dev+Ops` | Plus sign is data in the filter. | Plus sign does not create a multi-valued RDN. |
| `a\b` | Backslash is properly encoded. | Backslash is properly escaped. |
| Value with leading/trailing spaces | Matches literal value per directory rules. | Escapes spaces at positions required by RFC 4514. |
| `#tag` | `#` is data in the filter. | Leading `#` in RDN value is escaped. |

At the integration test layer, prepare fixtures that clearly distinguish values like `alice` and `alice*`, then verify that searching for the literal `alice*` does not return all users starting with `alice`. Also verify that looking up or writing an entry with a comma in its RDN stays in the expected branch. Run against a **dedicated test directory**, using accounts and ACLs matching production configuration.

## 9. Common Mistakes

| Mistake | Why it is dangerous | Correct approach |
| --- | --- | --- |
| Concatenating `"(uid=" + uid + ")"` | Input can introduce wildcards or alter filter structure. | `query().where("uid").is(uid)` or `EqualsFilter`. |
| Concatenating `"uid=" + uid + ",ou=people"` | Commas, plus signs, or equals signs can alter DN structure. | `LdapNameBuilder.add("uid", uid)`. |
| Using one escape function for both filters and DNs | The two syntaxes have different special characters. | Choose the encoder based on **target context**. |
| Validating `uid` only with regex | Regex does not prove proper encoding or access rights. | Combine validation, builders, and authorization. |
| Passing an entire filter or attribute name from a request into a query | Client can control query structure. | Keep structure fixed, allowlist attribute names. |
| Comparing DNs with `String.endsWith(...)` | Character comparison ignores RDNs and valid escape variants. | Parse `LdapName`, check each component and permissions. |
| Assuming an escaped filter makes querying the entire directory safe | Escaping only preserves data meaning; it does not enforce permissions. | Fix base/scope, limit results, and enforce ACLs. |

## 10. Practice Exercises with Answers

**Exercise 1.** An application builds a filter with `"(uid=" + requestUid + ")"`. A user enters `*`. Why can it return multiple entries, and how do you fix it?

**Answer:** The filter `(uid=*)` checks whether the `uid` attribute is present. Use `query().base("ou=people").where("uid").is(requestUid)` so `*` is escaped as a literal value. Also handle results without assuming the first record is the target identity.

**Exercise 2.** Given input `cn = "Doe, Jane"`, what is wrong with `"cn=" + cn + ",ou=people"`?

**Answer:** The unescaped comma inside the value is interpreted as an RDN boundary. Use `LdapNameBuilder.newInstance().add("ou", "people").add("cn", cn).build()` to produce a valid DN with the comma preserved inside the value.

**Exercise 3.** You already use `EqualsFilter("uid", input)`, but the application lets the client choose `base` as `ou=admins`. Have you prevented all risks?

**Answer:** No. `EqualsFilter` encodes the search value, but it does not control scope. Base/scope must be determined by business logic and permissions; the directory must have ACLs preventing unauthorized access.

**Exercise 4.** An API accepts a full DN from the request. Why is checking `suppliedDn.endsWith("dc=example,dc=com")` inadequate?

**Answer:** It is a plain string comparison and does not parse RDNs or verify the allowed branch. You must parse with `LdapName`, verify the DN lies under the appropriate parent via component comparison, check allowed child levels, and enforce authorization.

## 11. Key Takeaways

- **LDAP filters** and **DNs** have different escaping syntaxes: filters follow RFC 4515, DNs follow RFC 4514.
- For filters, use `LdapQueryBuilder`/`EqualsFilter`; for DNs, use `LdapNameBuilder`/`LdapName`.
- Fix or allowlist **attributes, operators, base, and search scope**; do not turn a request into an arbitrary filter or DN.
- **Escaping preserves data meaning**; validation checks format, while authorization/ACLs decide who can access which entries.
- Test special characters, verify results against a directory, and maintain secure LDAP connections with least-privilege permissions.
