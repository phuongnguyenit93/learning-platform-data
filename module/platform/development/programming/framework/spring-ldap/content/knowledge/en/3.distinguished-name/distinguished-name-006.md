# Building DNs with Builders Instead of Manual String Concatenation

## Lesson Objectives

In **SPRING_LDAP**, a Distinguished Name (**DN**) appears in nearly every directory operation: reading an entry, creating an account, updating attributes, renaming, moving an entry, and deleting data. Constructing a DN with valid syntax and the right tree location is essential for `LdapTemplate`, `LdapClient`, and LDAP ODM operations to execute accurately.

After this lesson, you will be able to:

- Identify the **RDN**, **full DN**, and DN relative to `ContextSource`.
- Explain why manual string concatenation can produce broken DNs or inject input data into unintended parts of the name structure.
- Use Spring LDAP's **`LdapNameBuilder`** to add RDN components in a structured way.
- Distinguish building a DN from building an LDAP search filter, and apply both properly in `LdapTemplate`.
- Write tests for DNs containing commas, plus signs, backslashes, and whitespace; avoid the "duplicated base DN" bug.

## 1. A DN Is a Structured Name, Not an Arbitrary String

Suppose a directory server manages users under `ou=People,dc=example,dc=org`. An entry has the DN:

```text
uid=lan,ou=People,dc=example,dc=org
```

Components, from left to right:

| Component | Role |
| --- | --- |
| `uid=lan` | **RDN** (*Relative Distinguished Name*) of entry Lan |
| `ou=People` | RDN of the parent entry containing users |
| `dc=example,dc=org` | Directory tree suffix in the example |
| Full name | **DN** locating the entry in the Directory Information Tree (**DIT**) |

A DN is formed from a **sequence of RDNs**, where each RDN consists of an attribute type and value. The value part can contain characters requiring special representation rules, such as commas or plus signs. The server does not interpret a DN simply by "splitting the string on commas" in all situations.

For example, suppose a user's actual identifier is `lan,admin`. The comma is **inside the uid value**, so a valid RDN representation must escape the comma:

```text
uid=lan\,admin,ou=People,dc=example,dc=org
```

In the DN string above, `\,` is a comma belonging to the `uid` value; the unescaped comma after `admin` is what separates the RDN from `ou=People`. The logical value of `uid` remains `lan,admin`, with no backslash added to the underlying data.

**Important rule:** Distinguish the **attribute value** from the **syntax used to represent that value inside a DN**. When building a DN, pass the raw value to an API that handles RDNs rather than escaping manually and concatenating strings.

## 2. Risks of Manual String Concatenation

The code below looks simple:

```java
String userDn = "uid=" + uidFromRequest
        + ",ou=People,dc=example,dc=org";
```

When `uidFromRequest = "lan"`, the result works as expected. But if `uidFromRequest = "lan,admin"`, the result becomes:

```text
uid=lan,admin,ou=People,dc=example,dc=org
```

That string **does not represent an intended uid value containing a comma**: a DN parser may treat `admin` as a new, invalid RDN component. With other inputs like `x,ou=Other`, string concatenation can even alter the target name structure if the input is not handled safely.

Common error-prone cases include:

| Raw data | Risk when concatenated directly into an RDN |
| --- | --- |
| `lan,admin` | Comma is interpreted as an RDN delimiter |
| `a+b` | Plus sign may be interpreted as a multi-component RDN delimiter |
| `north\\south` | Backslash has escaping meaning in DN syntax |
| ` Alice` or `Alice ` | Leading/trailing spaces must be represented per DN rules |
| `#support` | A leading `#` character has its own escaping rule |
| Names with quotes, semicolons, or other special characters | May parse incorrectly or produce an invalid name |

Adding manual `replace(",", "\\,")` calls is still not enough: a value with multiple special characters, existing escape characters, or Unicode needs consistent handling. Double escaping can cause the lookup name to no longer match the actual entry name.

In particular, this is also the **wrong approach**:

```java
// Still concatenating input before the parser reads the DN: does not solve the problem.
String dnText = "uid=" + uidFromRequest + ",ou=People";
javax.naming.ldap.LdapName dn =
        new javax.naming.ldap.LdapName(dnText);
```

`new LdapName(String)` **parses an already-constructed DN string** and cannot automatically tell which comma came from user data. Construct RDNs from **two separate arguments**: attribute type and raw value.

## 3. `LdapNameBuilder`: Building DNs Component by Component

Spring LDAP provides **`org.springframework.ldap.support.LdapNameBuilder`**. The builder accepts attribute name/value pairs and constructs an LDAP name object following RDN encoding rules.

Example building a full DN:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan";

Name fullDn = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "People")
        .add("uid", uid)
        .build();

System.out.println(fullDn);
// uid=lan,ou=People,dc=example,dc=org
```

How to read the call chain:

1. `newInstance("dc=example,dc=org")` initializes the builder with a **trusted, preconfigured base DN**.
2. `add("ou", "People")` adds the RDN of the people branch.
3. `add("uid", uid)` adds the RDN of the target entry, passing the **raw value** as data.
4. `build()` returns a `Name` object usable with LDAP APIs.

In this usage, `add` is called in **parent-branch-to-child-entry order**. The displayed DN string puts the most specific entry on the left. Reversing the `add` order makes the final name describe a different tree.

When the value contains a comma, the builder handles the representation:

```java
String uid = "lan,admin"; // Raw, unescaped value

Name fullDn = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "People")
        .add("uid", uid)
        .build();

System.out.println(fullDn);
// uid=lan\,admin,ou=People,dc=example,dc=org
```

Focus on the key point: the final RDN contains **a single uid value `lan,admin`**, rather than creating an extra level in the DIT.

### 3.1. Building a Relative DN

If the application already configures base DN `dc=example,dc=org` in `ContextSource`, many Spring LDAP operations take a **DN relative to that base**.

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeUserDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "lan")
        .build();

System.out.println(relativeUserDn);
// uid=lan,ou=People
```

The relative DN here is a valid LDAP name within the context's scope; combined with `ContextSource`'s base configuration, it corresponds to the full entry:

```text
uid=lan,ou=People,dc=example,dc=org
```

There is no rule that every DN in code must include `dc=example,dc=org`. **Right or wrong depends on the API receiving the DN and the configured base.**

### 3.2. Starting from a Known DN

When you already have a **trusted, syntactically valid** DN from configuration or an LDAP result, the builder can initialize from that DN and append child branches:

```java
Name userDn = LdapNameBuilder
        .newInstance("ou=People,dc=example,dc=org")
        .add("uid", "lan")
        .build();
```

Do not pass an entire client-supplied DN into `newInstance(...)` and assume it is safe. Input can still point to a branch outside the permitted scope; **the builder helps with syntax and escaping**, while enforcing scope policies and access permissions is a separate responsibility.

## 4. How Do `Name`, `LdapName`, `Rdn`, and `LdapNameBuilder` Relate?

Spring LDAP builds on the Java Naming and Directory Interface (**JNDI**) classes in the JDK:

| Component | Java Package | Role |
| --- | --- | --- |
| `Name` | `javax.naming` | General interface representing a multi-component name |
| `LdapName` | `javax.naming.ldap` | Represents and parses DNs under LDAP syntax |
| `Rdn` | `javax.naming.ldap` | Represents a single Relative Distinguished Name |
| `LdapNameBuilder` | `org.springframework.ldap.support` | Convenient API for building LDAP names RDN by RDN |

Even when an application uses Spring Boot 3 and some libraries migrate from `javax.*` to `jakarta.*`, JNDI is a JDK API and continues to use **`javax.naming.*`** packages. Do not change `Name` and `LdapName` imports to `jakarta.naming.*`.

You can also create an RDN with JNDI:

```java
import javax.naming.ldap.Rdn;

Rdn rdn = new Rdn("uid", "lan,admin");
System.out.println(rdn);
// uid=lan\,admin
```

The builder is usually easier to read when a name spans multiple levels and needs to attach to an existing root branch. `Rdn` is useful when manipulating a single name component directly or asserting values returned by a parser.

### Does `add("uid", ...)` Create a Multi-Valued RDN?

No. Two calls:

```java
LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "lan")
        .build();
```

create **two name levels**. A true multi-valued RDN looks like `cn=Lan+uid=lan`, meaning two attribute–value assertions belonging to **the same RDN**. Do not assume two `add` calls create a multi-valued RDN. This lesson uses single-component RDNs, which are the common and easy-to-manage choice for user entries.

## 5. Matching DNs Properly with `ContextSource` and `LdapTemplate`

This is an easy place to make mistakes even when using a builder.

Suppose Spring Boot is configured as:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

`spring.ldap.base` specifies the context base. For `LdapTemplate` operations that take a relative DN, build:

```java
Name userDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", uid)
        .build();
```

**Do not pass the full DN containing the base again** to operations that already apply that base. Passing `uid=lan,ou=People,dc=example,dc=org` as a relative DN against `dc=example,dc=org` can result in a **duplicated base** or failed access.

Diagram:

```mermaid
flowchart LR
    A["ContextSource base: dc=example,dc=org"] --> C["Effective DN"]
    B["Relative Name: uid=lan,ou=People"] --> C
    C --> D["uid=lan,ou=People,dc=example,dc=org"]
```

### 5.1. Using `Name` to Read an Entry with a Known DN

If `uid` is known to be the entry's chosen RDN and `ou=People` is the right branch:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

class DirectoryReader {
    private final LdapTemplate ldapTemplate;

    DirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    String readDisplayName(String uid) {
        Name dn = LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                dn,
                (Attributes attrs) -> (String) attrs.get("cn").get()
        );
    }
}
```

`lookup` reads **the exact entry at the given DN**. If the entry does not exist, the operation may throw an exception indicating the name was not found. In a real application, add appropriate error handling and verify whether the `cn` attribute is present and readable.

### 5.2. When the DN Is Unknown: Search with a Filter

Not every directory uses `uid` as the RDN. Users may be named by `cn`, or reside across multiple OUs. If you only know `uid` and **do not know the DN**, do not construct a DN and assume the entry sits there.

Search by attribute instead:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var entries = ldapTemplate.search(
        query().base("ou=People")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uidFromRequest),
        (Attributes attrs) -> (String) attrs.get("cn").get()
);
```

`LdapNameBuilder` solves **DN syntax**; `LdapQueryBuilder` solves **search query/filter structure**. Do not use a DN builder as a way to escape filters, nor use a filter encoder to build RDNs: the two syntaxes have separate escaping rules.

| What data do you have? | Appropriate operation | Tool |
| --- | --- | --- |
| Exact DN (and base) of the entry | `lookup` / `modifyAttributes` / `rename` / `unbind` | `LdapNameBuilder` to create `Name` |
| Know `uid` but unsure which branch holds the entry | `search` by filter within an authorized scope | `LdapQueryBuilder`, `LdapTemplate`, or `LdapClient` |
| Have a DN value returned by the server | Process the result's `Name`/DN and verify against base and permissions | `LdapName`, Spring LDAP mapping APIs |
| Need to create a DN for a new entry | Determine parent branch + new RDN, satisfy schema | `LdapNameBuilder` |

## 6. Using the DN Builder for Add, Modify, Rename, and Delete

Building `Name` properly makes write operations more readable, but it **does not replace** checking schema, permissions, and entry existence. Only run write examples against a test directory.

### 6.1. Creating an Entry

Example using `LdapTemplate.bind(Name, Object, Attributes)` to add a test user entry:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "trainee01";
Name dn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", uid)
        .build();

BasicAttributes attributes = new BasicAttributes(true);
BasicAttribute objectClasses = new BasicAttribute("objectClass");
objectClasses.add("top");
objectClasses.add("person");
objectClasses.add("organizationalPerson");
objectClasses.add("inetOrgPerson");
attributes.put(objectClasses);
attributes.put("uid", uid);
attributes.put("cn", "Trainee One");
attributes.put("sn", "One");

ldapTemplate.bind(dn, null, attributes);
```

For this to succeed, `ou=People` must exist, the server's schema must support these object classes and attributes, the DN must not already exist, and the bind account must have permission to add entries. A valid DN does not automatically make an add operation valid.

### 6.2. Modifying Attributes Without Changing the DN

If only the email changes, there is no need to construct a new DN or move the entry:

```java
import javax.naming.directory.DirContext;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.ModificationItem;

Name dn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee01")
        .build();

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "trainee01@example.org")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
```

An entry's RDN generally should not rely on frequently changing attribute values. If a username or entry location changes, consider the impact on its identifying name and external references.

### 6.3. Renaming an Entry

`rename` takes two DNs; the builder avoids manual path concatenation:

```java
Name oldDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee01")
        .build();

Name newDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee02")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

Both DNs are evaluated relative to the same `ContextSource` base. Renaming or moving branches can affect groups holding DN-valued membership attributes; a server may or may not have an automatic referential integrity mechanism. Always verify the entry state and related references afterward.

### 6.4. Deleting a Test Entry

```java
Name dn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "trainee02")
        .build();

ldapTemplate.unbind(dn);
```

The method name `unbind` here means **delete the entry**, not logging out a user session in an LDAP authentication flow. Never try `unbind` on production entries without proper approval and backup procedures.

Within a project, you can organize DN construction into a reusable helper method:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

final class DirectoryNames {
    private DirectoryNames() {}

    static Name userDn(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();
    }
}
```

`userDn` both standardizes the path and enforces minimal business validation. The builder handles escaping; policy rules on which `uid` values are permitted still require validation tailored to your system.

## 7. Testing DNs by Parsing the Structure Back

A good test should not merely compare against a manually concatenated string. **Read the generated RDNs back** to confirm the input data was preserved as *one value*, not turned into a new name level.

Example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class DirectoryNamesTest {

    @Test
    void keepsCommaInsideUidValue() {
        String rawUid = "lan,admin";

        Name name = LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", rawUid)
                .build();

        LdapName ldapName = (LdapName) name;

        assertEquals(2, ldapName.size());
        assertEquals("uid",
                ldapName.getRdn(ldapName.size() - 1).getType());
        assertEquals(rawUid,
                ldapName.getRdn(ldapName.size() - 1).getValue());
        assertEquals("People", ldapName.getRdn(0).getValue());
    }
}
```

**Note on JNDI API ordering:** `LdapName.getRdn(0)` returns the least specific RDN (here `ou=People`); the final entry's RDN is retrieved via `getRdn(size() - 1)`. This index order is **opposite to reading the DN string from left to right**.

Expand your tests with values such as:

```text
lan
lan,admin
a+b
north\south
 Alice
Alice 
#support
O'Connor
Nguyễn Văn An
```

For each value, assert that **the RDN count does not change**, the last RDN has type `uid`, and `getValue()` matches **the exact raw data**. For trailing spaces, keep the input string intact during testing rather than calling `trim()` and silently altering the value.

Add at least three integration tests against a test directory:

1. Create or look up an entry using a DN with a special RDN allowed by the schema, then read back the exact entry.
2. Configure `ContextSource` with a base differing from the test's DN string, and confirm the relative DN applies the base once.
3. Try using a DN pointing outside the permitted branch, verifying that ACLs or validation actually reject it; the builder does not enforce this policy.

A unit test checking escaping proves **the DN was constructed properly**; it does not prove the LDAP server accepts the entry, the schema permits that `uid`, or the current account has permission to act on it.

## 8. Common Errors and How to Handle Them

| Symptom | Common cause | Fix |
| --- | --- | --- |
| DN is wrong when `uid` contains a comma | Manual string concatenation | Use `add("uid", rawUid)` in the builder |
| DN has extra `\\` or lookup fails to find entry | Manually escaping and then passing the escaped value to the builder | Pass the **raw** value exactly once |
| Name includes the base DN twice | Passing a full DN to a `ContextSource` that already configures a base | Pass a relative DN when the API expects one |
| LDAP returns `noSuchObject` | Wrong branch, wrong name, or parent entry does not exist | Inspect the DIT and the effective DN |
| LDAP returns `invalidDNSyntax` | Malformed DN value or parser cannot read it | Use `LdapNameBuilder` and validate input data |
| Lookup misses the account even though a `uid` search finds it | Actual RDN is not `uid`, or entry sits in another branch | Search first to determine the actual DN |
| Writing an entry fails with a schema error | Missing required object class/attribute or invalid data type | Check the server schema |
| After renaming a DN, groups no longer recognize the member | Group reference still holds the old DN | Check the server's reference-update mechanism |
| Filter is still vulnerable to injection despite `LdapNameBuilder` | DN builder does not protect filter syntax | Use the dedicated query/filter builder |
| Valid DN but operation is rejected | Account lacks sufficient LDAP permissions | Inspect ACLs and bind identity; do not escalate privileges arbitrarily |

### Checklist Before Shipping DN Code into an Application

- **Source of base DN** is configuration or trusted data; never take it directly from end users.
- **Attribute names** used as RDNs (such as `uid`, `cn`) are fixed by the system, not chosen arbitrarily by users.
- **Attribute values** enter `add(attribute, rawValue)` in raw form, without manual pre-escaping.
- **Relative vs. absolute DN** is chosen according to `ContextSource` and the receiving API.
- **The builder only creates names**; schema, permissions, existence, and application policies are verified separately.
- **Tests exist** for values containing delimiters and for operations against a test LDAP server.
- **Sensitive data** in DNs or logs is masked as appropriate; DNs are not always safe to write to logs.

## 9. Capstone Exercise: Building User and Group DNs

**Context:** A Spring LDAP application uses base `dc=example,dc=org`, storing users directly under `ou=People` and groups under `ou=Groups`.

**Requirements:**

1. Write `Name userDn(String uid)` returning the relative DN `uid=<value>,ou=People`.
2. Write `Name groupDn(String cn)` returning the relative DN `cn=<value>,ou=Groups`.
3. Test with `uid="lan,admin"` and `cn="Developers+QA"`. Read back with `LdapName.getRdn(...)` to prove each value remains within **a single RDN**.
4. Use `ldapTemplate.lookup(userDn("lan"))` to read Lan's entry if it exists in the test directory.
5. Try `lookup` with a non-existent `uid`; distinguish that case from a misconfigured base DN or lost connection.

**Suggested solution for the name-building part:**

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

final class DirectoryDnFactory {
    static Name userDn(String uid) {
        return LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", uid)
                .build();
    }

    static Name groupDn(String cn) {
        return LdapNameBuilder.newInstance()
                .add("ou", "Groups")
                .add("cn", cn)
                .build();
    }
}
```

For production code, add appropriate validation for `uid`, `cn`, and business rules. Do not treat successful escaping as permission to access any entry requested by a user.

### Self-Check Questions

**1.** If `ContextSource` already sets `dc=example,dc=org`, which DN should you pass to `LdapTemplate.lookup` to read Lan?

**Answer:** `uid=lan,ou=People` is the DN relative to the context's base, assuming Lan resides under that branch.

**2.** Is `uid="lan,admin"` one value or two RDNs?

**Answer:** It is **one uid value**. The builder represents the comma in the value according to DN syntax, without creating an extra name level.

**3.** Does `new LdapName("uid=" + rawUid + ",ou=People")` handle input safely on its own?

**Answer:** No. The parser only receives the string after concatenation; it does not know the boundary between data and syntax.

**4.** When you only know the account name but not where the entry resides, should you construct a DN under a fixed OU?

**Answer:** Only if the data model guarantees that location. Otherwise, search with a filter within the appropriate scope to retrieve the actual DN.

**5.** Does using a builder replace checking ACLs, schema, or TLS?

**Answer:** No. The builder only helps produce syntactically valid names; schema, authorization, and connection security are separate layers.

## Conclusion

**`LdapNameBuilder` is the recommended way to build dynamic DNs in Spring LDAP**, because the code clearly expresses the tree structure and separates RDN values from DN syntax. Pass raw values to `add(attribute, value)`, choose relative or absolute DNs according to `ContextSource`, and use the search/filter builder when the task is **finding entries by condition**.

When paired with `LdapTemplate`, `LdapClient`, or ODM, structured DN creation reduces naming bugs and makes entry operations easier to test. Even so, the application must still verify schema, permitted branches, LDAP permissions, TLS connections, and server errors.

### References

- **RFC 4512** — LDAP Directory Information Models (entries, attributes, schema, DNs).
- **RFC 4514** — LDAP: String Representation of Distinguished Names.
- **RFC 4515** — LDAP: String Representation of Search Filters; escaping rules differ from DNs.
- **Java SE JNDI API** — `javax.naming.Name`, `javax.naming.ldap.LdapName`, and `Rdn`.
- **Spring LDAP Reference Documentation** — `LdapNameBuilder`, DN management in `ContextSource`, and operations with `LdapTemplate`.
