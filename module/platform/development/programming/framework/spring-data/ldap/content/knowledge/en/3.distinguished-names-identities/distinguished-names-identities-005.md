# Building DNs Safely with LdapNameBuilder

In **Spring Data LDAP**, Java applications access an LDAP directory service using Spring Data LDAP repositories, Object-Directory Mapping (ODM), and `LdapTemplate`. Each entry in the directory is identified by a **DN** (*Distinguished Name*) and has an `objectClass`, attributes, and schema constraints. When looking up, creating, renaming, or deleting an entry, an application often has to construct a DN from a fixed part such as `ou=people,dc=example,dc=org` and a dynamic value such as a login name.

For example, constructing a DN for a user with `uid` `lan`:

```text
uid=lan,ou=people,dc=example,dc=org
```

Problems arise when user-supplied values **contain commas, plus signs, equals signs, backslashes, or special whitespace**. Simply concatenating `"uid=" + uid + ",ou=people,..."` can cause data to be interpreted as DN syntax, resulting in an invalid name or injecting an unintended naming component. `org.springframework.ldap.support.LdapNameBuilder` builds DNs structurally, properly escapes **RDN values**, and avoids unsafe manual string concatenation.

After this lesson, you will be able to:

- Understand DNs, RDNs, component ordering, and their relationship to `ContextSource`'s base DN.
- Properly use `LdapNameBuilder.newInstance(...)`, `add(String, Object)`, `add(String)`, and `build()`.
- Construct DNs from dynamic data without interpreting that data as DN syntax.
- Distinguish DN escaping from LDAP filter escaping, LDAP URL encoding, and input validation.
- Use constructed DNs in `LdapTemplate`, ODM, and JUnit/LDAP test directory tests.

## 1. DN and RDN: Understand the Name Before Building It

LDAP organizes data into a Directory Information Tree (DIT):

```text
dc=org
└── dc=example
    ├── ou=people
    │   ├── uid=lan
    │   └── uid=binh
    └── ou=groups
        └── cn=developers
```

The DN of Lan's entry is:

```text
uid=lan,ou=people,dc=example,dc=org
```

The parts `uid=lan`, `ou=people`, `dc=example`, and `dc=org` are **RDNs** (*Relative Distinguished Names*), written from most specific on the **left** to ancestors on the **right** in RFC 4514 string form.

| Concept | Example | Meaning |
|---|---|---|
| Full DN | `uid=lan,ou=people,dc=example,dc=org` | Entry name in the specified LDAP namespace |
| Entry RDN | `uid=lan` | Lan's name relative to its parent entry |
| Parent DN | `ou=people,dc=example,dc=org` | Container holding Lan |
| DN relative to base `dc=example,dc=org` | `uid=lan,ou=people` | Name used in many Spring LDAP calls when the base is configured |
| `uid` attribute value | `lan` | Attribute data, not a DN on its own |

DNs have their own syntax: commas `,` separate RDNs; plus signs `+` can join multiple attribute/value pairs within **the same RDN**. Some RDNs can be multi-valued, such as `cn=Lan+uid=lan`. Therefore, do not parse DNs using `split(",")` or `split("=")`; RDN data can contain escaped commas or equals signs.

An LDIF example for an entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

**A DN is not** an attribute named `dn` that `AttributesMapper` always receives; in the LDAP protocol, the entry name is transmitted in a separate field. `uid` may be chosen as the RDN by organizational convention, though some directories use `cn` or another identifier as the RDN. `LdapNameBuilder` does not know on its own where an entry exists: it only **constructs a syntactically valid name**.

## 2. Why String Concatenation for DNs Is Dangerous

Consider the code:

```java
String uid = userInput;
String dn = "uid=" + uid + ",ou=people,dc=example,dc=org";
```

With `uid="lan"`, the string happens to be correct. But if `userInput` is `"lan,ou=admins"`:

```text
Intended DN: uid=[exact input value],ou=people,dc=example,dc=org

Concatenated DN:
uid=lan,ou=admins,ou=people,dc=example,dc=org

Interpreted DN:
uid=lan
  under ou=admins
    under ou=people
      under dc=example,dc=org
```

When parsed under RFC 4514, the comma entered by the user becomes an **RDN delimiter**, no longer part of the `uid` value. This is a form of **DN injection / name structure confusion**. Depending on whether the DN exists and the bind account's permissions, this bug can cause looking up the wrong entry, operating on the wrong target, or hard-to-diagnose failures.

Other examples:

| User-Supplied Value | Risk with String Concatenation |
|---|---|
| `lan,team` | Comma is interpreted as an RDN separator |
| `Lan+Admin` | Plus sign may be interpreted as part of a multi-valued RDN |
| `\` | DN escape character can cause the remainder to parse differently |
| `#lan` | Leading `#` requires handling per RFC 4514 rules |
| ` Lan ` | Leading/trailing whitespace has special meaning in DN representation |
| `lan=prod` | Some parsers/display modes have special rules for `=` |

**Do not solve this by calling `replace(",", "\\,")` manually before concatenating strings.** You must account for other special characters, Unicode values, positions requiring escaping, and inputs that already contain `\`. Let the library build the **RDN from the value**, and then serialize the name into a DN string according to the specification.

## 3. Building DNs with LdapNameBuilder

Current Spring LDAP API:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName dn = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

System.out.println(dn);
// uid=lan,ou=people,dc=example,dc=org
```

**How to read the ordering:** `newInstance("dc=example,dc=org")` starts from a known parent name; `.add("ou", "people")` adds an RDN closer to the entry; `.add("uid", "lan")` adds the entry's RDN. Each `add(...)` call places the new component **at the front of the DN string** when `toString()` is called.

```text
Initial builder:    dc=example,dc=org
Add ou=people:      ou=people,dc=example,dc=org
Add uid=lan:        uid=lan,ou=people,dc=example,dc=org
```

`build()` returns a `javax.naming.ldap.LdapName`, which implements `javax.naming.Name`. Many `LdapTemplate` APIs accept `Name` directly so there is no need to convert to `String` and re-parse.

### 3.1. Overloads to Distinguish

| Method | How Input Is Interpreted | When to Use |
|---|---|---|
| `newInstance()` | Starts from an empty name | Building components sequentially |
| `newInstance(String name)` | **Parses the entire string as DN syntax** | Fixed, managed, and validated base DN |
| `newInstance(Name name)` | Starts from a copy of `Name` | Starting from an already structured `LdapName` |
| `add(String key, Object value)` | **Adds one RDN** with attribute type and value | For dynamic values: `uid`, `cn`, `ou` |
| `add(String name)` | **Parses the string as a DN** and appends | Only for known/verified DN segments |
| `add(Name name)` | Appends components of a parsed `Name` | Reusing a structured name segment |
| `build()` | Finalizes and returns `LdapName` | Passing to `LdapTemplate`, comparing/inspecting names |

**Core safety distinction:** `add("uid", userInput)` differs fundamentally from `add("uid=" + userInput)`. The first passes data as an **RDN value**; the second passes a **complete DN string for the parser to interpret**.

Example:

```java
String userInput = "lan,ou=admins";

LdapName safe = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userInput)
        .build();

// The uid value remains intact as "lan,ou=admins".
// The comma inside the input is escaped in string representation.

LdapName unsafe = LdapNameBuilder.newInstance("ou=people")
        .add("uid=" + userInput)
        .build();

// The add(String) string is parsed as DN structure:
// it can inject an unintended "ou=admins" RDN.
```

The variable name `unsafe` here only illustrates an **API pattern that should not be used with untrusted input**. `add(String)` itself is not wrong if the string passed is a trusted, verified DN structure.

### 3.2. Building a DN Entirely from RDNs

When no base DN string is pre-supplied:

```java
LdapName dn = LdapNameBuilder.newInstance()
        .add("dc", "org")
        .add("dc", "example")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people,dc=example,dc=org
```

You must start from the **outermost ancestor** and progress toward the entry. Reversing the order produces a different DN. For a fixed base in configuration, `newInstance("dc=example,dc=org")` is usually more readable; for dynamic components, use `add(attributeType, value)`.

## 4. RDN Escaping: Data Stays Intact, Syntax Changes

Per RFC 4514, characters that must be escaped when represented as a DN string include `\`, double quotes, plus signs, commas, semicolons, `<`/`>`, and NUL; additionally, special rules apply to `#` and spaces at the **beginning or end of a value**. Special characters are represented with a `\` or appropriate hex encoding.

Examples:

```text
Actual uid value:     lan,team
Displayed DN string:  uid=lan\,team,ou=people,dc=example,dc=org

Actual cn value:      Lan+Ops
Displayed DN string:  cn=Lan\+Ops,ou=people,dc=example,dc=org

Actual cn value:      #Lan
Displayed DN string:  cn=\#Lan,ou=people,dc=example,dc=org
```

The exact display formatting is determined by `LdapName`/`Rdn`; multiple valid escaped representations may exist. **Do not write tests that only pass if `toString()` uses one specific escape format** when your goal is to verify the underlying data is unchanged. Re-parse and compare **RDN values** instead.

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.springframework.ldap.support.LdapNameBuilder;

String rawUid = "lan,team";
LdapName dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", rawUid)
        .build();

Rdn leaf = dn.getRdn(dn.size() - 1);
System.out.println(leaf.getType());  // uid
System.out.println(leaf.getValue()); // lan,team
```

In `LdapName`, `getRdn(size - 1)` retrieves the **most specific** component. `LdapName`'s **index** order starts from the least specific component, even though the DN string displays the most specific component on the left. This is a frequent reason why test or RDN-processing code reads the wrong component.

### 4.1. Do Not Pre-Escape Before Passing to the Builder

Incorrect:

```java
String alreadyEscaped = "lan\\,team";
Name wrong = LdapNameBuilder.newInstance("ou=people")
        .add("uid", alreadyEscaped)
        .build();
```

In Java, the variable `alreadyEscaped` contains an **actual backslash character** before the comma. `add("uid", ...)` treats the entire string as **literal data**, so it will escape the backslash itself. The result represents a value containing a `\` rather than the original `lan,team` value.

Correct:

```java
String rawUid = "lan,team";
Name right = LdapNameBuilder.newInstance("ou=people")
        .add("uid", rawUid)
        .build();
```

Practical rule: **raw input → structured API → `LdapName` object**. Convert to a string only at the boundary where you genuinely need logging, LDIF export, configuration output, or interfacing with a String-based API.

### 4.2. Escaping Does Not Replace Input Validation

`LdapNameBuilder` is responsible for representing **an RDN value in syntactically safe form**, not for validating at the business level that a `uid` is acceptable. For example:

- Empty or unusually long login names.
- Control characters or characters disallowed by login policy.
- Differently normalized Unicode values that look visually identical.
- Invalid attribute types or ones absent from the server's LDAP schema.
- A constructed DN whose parent entry does not exist or where the bind user lacks write permission.

Therefore, you still need to validate input **before creating the DN**, and then let the LDAP server enforce schema and ACL checks when executing the operation.

## 5. Clearly Separating Base-Relative DNs and Full DNs

Spring LDAP typically sets a **base DN** on `ContextSource`. Example configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

In this example:

- `urls` is the directory endpoint, **not a DN**.
- `base` is the full DN that the application uses as its anchor.
- `username` is the bind DN of the service account in the example.
- The password is supplied via an environment variable or secret manager, never hardcoded in source code.

To read the entry `uid=lan,ou=people,dc=example,dc=org` using `LdapTemplate`, build a **DN relative to the configured base**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people
```

When combined with `ContextSource.base = dc=example,dc=org`, it resolves to the full entry:

```text
uid=lan,ou=people  +  dc=example,dc=org
           |
           v
uid=lan,ou=people,dc=example,dc=org
```

If instead you use:

```java
Name fullDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people,dc=example,dc=org
```

this is a **full DN**. Passing it to an API that by default interprets names as **relative to the base** can append the suffix twice:

```text
uid=lan,ou=people,dc=example,dc=org,dc=example,dc=org
```

There is no single relative/full convention across every library, API, and system layer. For Spring LDAP, check the `LdapTemplate` and `ContextSource` contract of your version; for ODM, check how `@Entry(base=...)`, `@Id`, and `@DnAttribute` interact.

### 5.1. Creating a Helper with a Clear Naming Contract

Instead of letting every service assemble DNs on its own, build a centralized factory class:

**`PersonDnFactory.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDnFactory {

    private static final String DIRECTORY_BASE = "dc=example,dc=org";
    private static final String PEOPLE_OU = "ou=people";

    private PersonDnFactory() {}

    // Returns a DN relative to ContextSource.base = dc=example,dc=org.
    public static LdapName relativeToContextBase(String uid) {
        validateUid(uid);
        return LdapNameBuilder.newInstance(PEOPLE_OU)
                .add("uid", uid)
                .build();
    }

    // Use only when the target API requires a full DN.
    public static LdapName fullDn(String uid) {
        validateUid(uid);
        return LdapNameBuilder.newInstance(DIRECTORY_BASE)
                .add("ou", "people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        if (uid.length() > 128) {
            throw new IllegalArgumentException("uid is too long");
        }
    }
}
```

The 128-character limit here is an **illustrative application rule**, not a universal LDAP limit. Real systems should add domain policies for valid login names, Unicode, tenants, and schema. If a valid `uid` in your domain can contain commas, `LdapNameBuilder` still escapes it properly; do not forbid all punctuation simply because you haven't handled DN encoding.

A factory class reduces the risk of different places building names inconsistently:

```java
Name relative = PersonDnFactory.relativeToContextBase("lan");
Name absolute = PersonDnFactory.fullDn("lan");

// The two Names serve different purposes; do not swap arbitrarily.
```

## 6. Using Built DNs with LdapTemplate

With `ContextSource.base = dc=example,dc=org` and a directory containing Lan's entry:

**`PersonDirectoryReader.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String findDisplayNameByUid(String uid) {
        Name relativeDn = PersonDnFactory.relativeToContextBase(uid);

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            if (cn == null || cn.size() == 0) {
                throw new InvalidAttributeValueException("Entry is missing cn");
            }
            return (String) cn.get();
        };

        return ldapTemplate.lookup(relativeDn, mapper);
    }
}
```

`ldapTemplate.lookup(relativeDn, mapper)` uses the DN to access **one entry with a known name**, not to search all entries matching `uid`. If the entry does not exist, the server returns a name-not-found error; Spring LDAP translates the JNDI exception according to its contract. Never convert DNS/ACL/schema errors into `"not found"` without proper classification.

Operations such as `bind`, `unbind`, `rename`, and `modifyAttributes` also accept DNs appropriate to each method. However:

- **A valid DN does not guarantee the entry exists.**
- **A valid DN does not guarantee the RDN is permitted by the schema.**
- **A valid DN does not prove the current user has permission to perform the operation.**
- **Having the right DN does not eliminate race conditions** between reading and writing.

For example, to update the `mail` attribute of a DN, there is no need to concatenate strings from `uid`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

Name target = PersonDnFactory.relativeToContextBase("lan");

ModificationItem updateMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "lan.new@example.org"));

ldapTemplate.modifyAttributes(
        target, new ModificationItem[]{updateMail});
```

This snippet sends a modification by DN. It does **not** automatically protect against lost updates when two writers modify `mail` concurrently; if you need to check prior state, use a conditional update enforced by the LDAP server (such as Assertion Control, if supported). In addition, writes should use a service account with appropriate ACLs rather than uncontrolled end-user bind credentials.

## 7. When Should You Search Instead of Guessing the DN?

Not every directory organizes users under `uid=<login>,ou=people`. Suppose the data looks like:

```text
cn=Lan Nguyen,ou=employees,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
uid=lan,ou=partners,dc=example,dc=net
```

In this situation:

- `LdapNameBuilder.newInstance("ou=people").add("uid", "lan")` constructs a **syntactically valid DN** that may not point to the actual entry.
- The login name `lan` might not be unique across multiple naming contexts.
- Building a DN from a login name must rely on an **established naming convention**, never a guess.

If you only know the `uid` attribute and not the actual DN, **search by attribute** with a defined base/scope, then retrieve the DN of the matching entry:

```java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery queryByUid = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userInput);

ContextMapper<String> mapper = ctx -> ctx.getDn().toString();
List<String> matchingDns = ldapTemplate.search(queryByUid, mapper);
```

`ctx.getDn()` represents the DN in the context of `ContextMapper`/`ContextSource`, **not automatically a directory-wide full DN**. Before passing the result as an identity to another API, identify the associated base and endpoint.

**Searching and building names solve two different problems:**

| What You Know | What to Use | Result |
|---|---|---|
| Exact entry location and fixed RDN convention | `LdapNameBuilder` + `lookup` | A single target DN |
| Only `uid`, email, or display name | `LdapQueryBuilder` + `search` | 0, 1, or more matching entries |
| Creating an entry following a new rule | `LdapNameBuilder` + Add operation | Target DN; server validates existence/schema/ACL |
| Renaming or moving an entry to another branch | Parse old DN + build structured target DN | Two DNs requiring precondition validation |

When searching by a user-supplied value, use `LdapQueryBuilder.where("uid").is(userInput)` to **escape the LDAP filter**, rather than placing that value into a manually concatenated filter string.

## 8. DN Escaping Differs from LDAP Filter Escaping

This is a particularly critical security boundary.

| Syntax | Example | Meaning |
|---|---|---|
| DN | `uid=lan\,team,ou=people` | The comma belongs to the **RDN value** |
| LDAP filter | `(uid=lan\2ateam)` | The asterisk is a **literal value** inside the filter |
| LDAP URL | `ldap://ldap.example.org/ou=people,dc=example,dc=org??sub?%28uid%3Dlan%29` | URI containing endpoint, DN, scope, and filter |

Example with input `"lan*team"`:

```java
String userInput = "lan*team";

// Build DN: '*' is part of the RDN value.
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userInput)
        .build();

// Build filter: '*' must be literal data, not a wildcard.
LdapQuery filterQuery = query()
        .base("ou=people")
        .where("uid").is(userInput);
```

`LdapNameBuilder` is not a filter encoder; `LdapQueryBuilder` is not a DN encoder. If you take `dn.toString()` and embed it into a filter via concatenation `"(member=" + dn + ")"`, you still must handle the **filter syntax layer** properly. Create the condition with `where("member").is(dn.toString())` when searching for groups containing a DN-valued member and let the server apply the appropriate matching rule.

**Do not confuse an LDAP URL with a DN.** `LdapNameBuilder` does not construct URLs, choose hosts, configure TLS/ports, or handle referrals. URLs must be handled at the connection layer or with proper LDAP URL utilities, including URI encoding and endpoint policies.

### 8.1. Do Not Let Users Arbitrarily Control Attribute Names or Base DNs

`add(String key, Object value)` protects the **value**, which does not mean you can trust a client-supplied `key` or `base DN`.

Example to avoid:

```java
// Do not allow clients to arbitrarily choose attribute type and target tree.
Name dn = LdapNameBuilder.newInstance(untrustedBaseDn)
        .add(untrustedAttributeType, userInput)
        .build();
```

To protect the namespace:

1. Fix the `attribute type` by business domain: `uid` for accounts, `cn` for groups, etc.
2. Fix or **allowlist** the bases/containers callers are allowed to operate on.
3. Derive trusted tenant or directory identities from the server-side session/permissions, not solely from client parameters.
4. Validate length limits, character types, and domain-specific login rules.
5. Let the LDAP server enforce ACLs and schemas; never treat DN escaping as an authorization mechanism.

**DN injection** and **authorization bypass** are related but distinct issues. `LdapNameBuilder` ensures dynamic data is treated as **a single RDN value**, whereas controlling who can access which container/entry must be enforced separately.

## 9. Multi-Valued RDNs and Complex Cases

An RDN can consist of multiple attribute/value pairs:

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

Note:

```java
LdapName different = LdapNameBuilder.newInstance("ou=people")
        .add("cn", "Lan Nguyen")
        .add("uid", "lan")
        .build();

// uid=lan,cn=Lan Nguyen,ou=people
// These are TWO consecutive RDNs, NOT a single multi-valued RDN.
```

If a schema or naming convention requires a **multi-valued RDN**, create an `Rdn` with multiple attribute/value pairs using the appropriate JNDI API, or parse a verified multi-valued name and add it as a `Name`. Do not concatenate `"+"` with dynamic values hoping the builder will handle every case properly.

Illustrative example of a multi-valued RDN with **fixed/trusted** values:

```java
LdapName dn = LdapNameBuilder.newInstance(
                "ou=people,dc=example,dc=org")
        .add("cn=Lan Nguyen+uid=lan")
        .build();
```

**Only use `add(String)` as above when the DN string is managed and trusted.** For dynamic data, construct the `Rdn` using `Attributes`/JNDI APIs with explicit component values, then verify when serializing; never turn arbitrary client names into syntax.

Some servers support DNs with binary attributes or specialized syntaxes; `LdapNameBuilder` correctly builds names per JNDI, but **cannot substitute** for understanding schema, matching rules, normalization, and how the server compares DNs.

## 10. Using with Spring Data LDAP ODM

Spring Data LDAP uses `@Entry` and `@Id` to map LDAP entries to Java entities. Example:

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
    private String uid;

    @Attribute(name = "cn")
    private String displayName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}
    // Getters/setters appropriate for the application.
}
```

If code creates a new entity with a name following a specific convention, `LdapNameBuilder` helps build the `Name` value for the identifier field; however, **you must follow the DN conventions of ODM and `ContextSource.base`** in the Spring LDAP version in use. Do not attach the full suffix and `@Entry` base twice.

Some ODM entities use `@DnAttribute` to construct/extract RDN components from entity fields. When combining that mechanism with a manually assigned `@Id`, verify the synchronization rules between the name and data fields; do not allow `uid` in the attribute to differ from `uid` in the RDN if your schema/naming convention requires them to match.

**`repository.save(entity)` is not a permission or schema validator replacing the server**, nor does it automatically prevent lost updates if multiple writers edit the same entry. Safe DN construction is only one layer of a safe write workflow.

## 11. Testing LdapNameBuilder with JUnit 5

You can verify **DN construction and data escaping** completely with unit tests; no LDAP server is needed to check how many RDNs an `LdapName` has or what the leaf RDN value is. Example:

**`PersonDnFactoryTest.java`**

```java
package com.example.ldap;

import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PersonDnFactoryTest {

    @Test
    void createsRelativeDnWithinTrustedPeopleBranch() throws Exception {
        LdapName dn = PersonDnFactory.relativeToContextBase("lan");

        assertEquals(2, dn.size());
        assertEquals("uid=lan,ou=people", dn.toString());
        assertEquals("uid", dn.getRdn(dn.size() - 1).getType());
        assertEquals("lan", dn.getRdn(dn.size() - 1).getValue());
    }

    @Test
    void commaCannotCreateExtraRdn() throws Exception {
        String untrustedUid = "lan,ou=admins";
        LdapName dn = PersonDnFactory.relativeToContextBase(untrustedUid);

        // Only 2 RDNs: uid=<entire input> and ou=people.
        assertEquals(2, dn.size());
        Rdn leaf = dn.getRdn(dn.size() - 1);
        assertEquals("uid", leaf.getType());
        assertEquals(untrustedUid, leaf.getValue());
    }

    @Test
    void plusAndBackslashRemainData() throws Exception {
        String untrustedUid = "lan+ops\\test";
        LdapName dn = PersonDnFactory.relativeToContextBase(untrustedUid);

        assertEquals(2, dn.size());
        assertEquals(untrustedUid,
                dn.getRdn(dn.size() - 1).getValue());
    }

    @Test
    void fullDnHasFourRdns() throws Exception {
        LdapName dn = PersonDnFactory.fullDn("lan");
        assertEquals(4, dn.size());
        assertEquals("uid=lan,ou=people,dc=example,dc=org",
                dn.toString());
    }

    @Test
    void rejectsBlankInput() {
        assertThrows(IllegalArgumentException.class,
                () -> PersonDnFactory.relativeToContextBase(" "));
    }
}
```

Tests verifying **RDN count** and **parsed RDN values** are more important than comparing a fixed escaped string. If a library changes how it formats escapes while preserving the same DN structure and values, tests should not fail falsely. For simple alphanumeric DNs, asserting `toString()` as in the example remains useful for verifying ordering.

### 11.1. Additional Test Cases Table

| Dynamic Input | What to Verify |
|---|---|
| `lan` | Correctly builds `uid=lan` under `ou=people` |
| `lan,team` | Comma stays part of the value; no third RDN created |
| `lan+ops` | Plus sign does not create a multi-valued RDN |
| `lan\ops` | Backslash does not cause the parser to alter the value |
| `#lan` | Leading `#` value is preserved after parse/serialize |
| ` lan ` | Leading/trailing spaces are preserved accurately or rejected by business validation |
| `Nguyễn Lan` | Unicode characters are preserved in the RDN value |
| Empty/blank string | Helper rejects it before creating a DN |
| Value exceeding policy limit | Helper rejects it with a clear error |
| Pre-escaped `lan\,team` | Clearly reflects a value containing `\`, not treated as raw UID |
| Different base DN | Helper builds names matching the defined base contract only |

### 11.2. Integration Testing Against a Sample LDAP Directory

Unit tests do not prove an entry exists or that naming rules are accepted by the server. Add integration tests against a test LDAP directory:

1. Create base `dc=example,dc=org` and container `ou=people`, and load sample entry `uid=lan,ou=people,dc=example,dc=org`.
2. Configure `LdapContextSource.base = dc=example,dc=org`.
3. Use `PersonDnFactory.relativeToContextBase("lan")` and `LdapTemplate.lookup(...)` to read `cn`; verify it returns Lan's entry.
4. If allowed by test schema and policy, create an entry with a `uid` value containing a comma/plus sign; use the builder to construct the DN and verify it does not access a different branch.
5. Use a non-existent DN to verify errors are classified properly and no unintended entry is created.
6. Test with a read-only bind account and an account with restricted write permissions; verify that a valid DN **cannot bypass ACLs**.
7. When changing `ContextSource.base` to `ou=people,dc=example,dc=org`, use the relative name `uid=lan` instead of keeping `uid=lan,ou=people`.

Never run entry creation/deletion tests against a production directory. Use an isolated test naming context, synthetic data, proper TLS/certificates, and least-privilege permissions.

## 12. Common Mistakes and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| `InvalidNameException` when input contains a comma | String concatenation of DN or passing input directly to `add(String)` | Use `add("uid", rawValue)` |
| Name points to another branch after input with `,ou=...` | Data was parsed into a new RDN | Treat input as a value, not syntax |
| DN has more `\\` backslashes than expected | Value was pre-escaped before passing to the builder | Pass the raw value and let the builder escape once |
| `lookup` reports not found even though DN looks right | Passed a full DN when `ContextSource.base` already adds the suffix, or entry lives elsewhere | Check base and relative DN |
| `add("uid",uid)` builds DN but server reports schema violation | Schema disallows the RDN/attribute or required attributes are missing | Check objectClass and schema |
| Changed `uid` but group `member` still holds old DN | Rename/move did not update referential integrity | Check server plugins/overlays and update per business rules |
| Cannot find user despite matching login | Actual naming structure differs from builder convention | Search by attribute and obtain actual DN |
| `toString()` test fails due to different escape formatting | Comparing literal strings instead of DN structure | Compare RDN types/values and RDN count |
| User can access DNs outside their tenant | Client controls base/container; missing authorization | Allowlist bases, determine tenant server-side, enforce LDAP ACLs |
| Filter search widens when input contains `*` | Used DN escaping instead of filter escaping | Use `LdapQueryBuilder.where(...).is(value)` |

**Do not treat every `NameNotFoundException` as invalid syntax.** A DN can be completely valid while the entry does not exist, the user lacks visibility permissions, or you are connected to a different naming context. Conversely, `InvalidNameException` signals a name parsing issue at the client/provider layer. Always inspect the exact exception and server status when investigating.

## 13. Self-Assessment Questions

1. How do a DN and an RDN differ? In `uid=lan,ou=people,dc=example,dc=org`, which part is the entry's RDN?
2. Why is `LdapNameBuilder.add("uid", input)` safer than `.add("uid=" + input)` when `input` comes from a user?
3. In what order are the components of `newInstance("dc=example,dc=org").add("ou","people").add("uid","lan")` arranged?
4. Why is `LdapName.getRdn(size-1)` usually the most specific component of a DN?
5. How does DN escaping for commas, plus signs, or backslashes differ from LDAP filter escaping?
6. If `ContextSource.base` is already `dc=example,dc=org`, which DN must you pass to `LdapTemplate.lookup` to fetch Lan?
7. Why does a valid DN created by a builder not prove the entry exists or that the caller has permission?
8. If a user has login `lan` but their DN is `cn=Lan Nguyen,ou=employees,...`, why can't you use a fixed `uid=<login>` factory for lookup?
9. When can you use `add(String name)`, and when must you use `add(String key, Object value)`?
10. To unit-test against DN injection, what properties should you assert beyond the `toString()` output?

**Key Takeaway:** `LdapNameBuilder` builds **structured LDAP names**. For dynamic data, use **`add(attributeType, rawValue)`**, and do not insert dynamic strings into **`add(String)`** or `newInstance(String)` as if they were verified DNs. Always distinguish base-relative DNs from full DNs; control attribute types, containers/tenants, schemas, ACLs, and write permissions. Proper DN escaping keeps data as an **RDN value**, but does not replace filter escaping, authorization, or checking whether an entry actually exists.

### References

- Spring LDAP API — [`LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): `newInstance`, `add(String, Object)`, `add(String)`, `add(Name)`, and `build()`.
- Spring LDAP Reference — [Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): building `LdapName` dynamically and using it with `LdapTemplate`.
- IETF [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): RDN ordering and DN escaping.
- IETF [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry, DN, RDN, and DIT concepts.
- IETF [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): filter escaping rules, distinct from DN.
- Oracle Java SE — [`LdapName`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html), [`Rdn`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html).
