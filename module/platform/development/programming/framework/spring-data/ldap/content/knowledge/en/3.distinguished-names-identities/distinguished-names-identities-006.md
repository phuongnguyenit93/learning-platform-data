# Manipulating RDN Components Instead of Manual String Concatenation

In **Spring Data LDAP**, an entry is not identified merely by `uid`, `cn`, or a numeric key as in many SQL tables. An entry is identified by its **Distinguished Name (DN)**, a hierarchical name composed of **Relative Distinguished Names (RDNs)**. Java applications frequently need to construct DNs to call `LdapTemplate.lookup`, add new entries, access repositories, or rename/move an entry.

A common mistake is assembling DNs through string concatenation:

```java
// DO NOT DO THIS: an externally supplied uid may contain commas, plus signs,
// equals signs, backslashes, or whitespace that require escaping.
String dn = "uid=" + userSuppliedUid + ",ou=people,dc=example,dc=org";
```

If `userSuppliedUid = "lan,qa"`, this snippet produces `uid=lan,qa,ou=people,...`, which is not a valid DN representing a UID value containing a comma. The proper approach is to **manipulate name components** using `javax.naming.ldap.LdapName`, `javax.naming.ldap.Rdn`, and **`org.springframework.ldap.support.LdapNameBuilder`**. These APIs handle DN syntax/escaping and minimize confusion between RDNs, parents, and search bases.

After this lesson, you will be able to:

- Read a DN's structure and distinguish the most specific RDN from ancestor RDNs.
- Construct DNs from user-supplied values using `LdapNameBuilder.add(type, value)`, avoiding string concatenation.
- Extract RDNs, extract the parent, and replace an RDN using `LdapName`/`Rdn` without string slicing.
- Handle RDN values containing commas, plus signs, equals signs, `#`, spaces, and `\`.
- Distinguish **DN escaping** from **LDAP search filter escaping**.
- Use properly base-relative DNs in `LdapTemplate` and understand the consequences of RDN changes / Modify DN.
- Test edge cases and mitigate risks of accessing the wrong directory branch.

## 1. Distinguishing DN, RDN, and Attribute

Suppose an LDAP server has the following directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=staff
└── ou=groups
    └── cn=backend
```

Lan's full DN:

```text
uid=lan,ou=people,dc=example,dc=org
^^^^^^^ ^^^^^^^^^ ^^^^^^^^^^ ^^^^^^
  RDN      RDN       RDN      RDN
 of entry  of OU    domain   domain
```

In the example:

| Concept | Value | Meaning |
| --- | --- | --- |
| **Full DN** | `uid=lan,ou=people,dc=example,dc=org` | Hierarchical name identifying the entry in the directory |
| **Leaf RDN** (most specific RDN) | `uid=lan` | Entry's name relative to its parent |
| **Parent DN** | `ou=people,dc=example,dc=org` | Immediate parent entry/container holding Lan |
| **Application Base DN** | `dc=example,dc=org` | Root configured on `ContextSource` in the example |
| **Relative DN** with respect to base | `uid=lan,ou=people` | Name accepted by many `LdapTemplate` calls once base is set |
| **`uid` Attribute** | `lan` | Attribute value on the entry; not the entire DN |

**A DN is a structured sequence of RDNs, not an arbitrary comma-separated string.** Commas between components in a DN carry hierarchical meaning. Commas **inside an RDN value** must be escaped, otherwise a parser will treat them as name boundaries.

A DN can change when an entry is renamed or moved. Therefore, for applications needing a durable ID over time, do not assume a DN is an immutable identifier; some directories provide dedicated identifier attributes such as `entryUUID` (server-dependent) or `objectGUID` (Active Directory), whose availability and read permissions must be verified.

## 2. Why Manual String Concatenation Breaks Easily

Suppose we want to build a DN under `ou=people,dc=example,dc=org`:

| Desired User RDN Value | Raw String Concatenation | Risk |
| --- | --- | --- |
| `lan` | `uid=lan,...` | Works for simple cases, but fails to cover real-world data |
| `lan,qa` | `uid=lan,qa,...` | Comma is misinterpreted as an RDN delimiter |
| `lan+admin` | `uid=lan+admin,...` | Plus sign has special meaning in multi-valued RDNs |
| `lan=dev` | `uid=lan=dev,...` | Equals sign is not handled according to value syntax |
| `#lan` | `uid=#lan,...` | Leading `#` has special meaning |
| ` lan ` | `uid= lan ,...` | Leading/trailing whitespace must be handled accurately |
| `lan\dev` | `uid=lan\dev,...` | Backslash is the escape character in DNs |

Simply calling `String.replace(",", "\\,")` is **not enough**, because other characters and escape rules exist. Stripping "unusual characters" can also **alter the business identity** (e.g., turning `lan,qa` into `lanqa`), targeting the wrong entry.

The solution is to **store input as a value** and let a structured API produce the representation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan,qa";
Name dn = LdapNameBuilder.newInstance("ou=people,dc=example,dc=org")
        .add("uid", uid)
        .build();

System.out.println(dn);
// uid=lan\,qa,ou=people,dc=example,dc=org
```

Here `.add("uid", uid)` interprets `"uid"` as the **attribute type of one RDN** and the second `uid` as its **value**; Spring LDAP/JNDI escapes the value. Never pass arbitrary input to the `add(String name)` overload, because that overload **parses the string as an already-formatted LDAP name**, not as a raw RDN value.

## 3. Building DNs Properly with `LdapNameBuilder`

`LdapNameBuilder` belongs to `org.springframework.ldap.support` and returns a `javax.naming.ldap.LdapName` when `build()` is called. Commonly used methods:

| Method | Meaning | Note |
| --- | --- | --- |
| `newInstance()` | Starts from an empty name | Add RDNs manually from root to leaf |
| `newInstance(String name)` | Starts from a string in LDAP syntax | Use only with structured, verified/controlled names |
| `newInstance(Name name)` | Starts from a copy of an existing name | Avoids unintended mutation of the original object |
| `add(String type, Object value)` | Adds **one RDN** from attribute name + value | Preferred for dynamic input |
| `add(String name)` | Adds an **LDAP name segment** represented as a string | Do not use directly with raw user input |
| `add(Name name)` | Appends an already-parsed name | Suitable when you already hold a `Name` object |
| `build()` | Produces `LdapName` | Can be passed to many LDAP APIs |

### 3.1. Adding from Base to Leaf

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

**Common point of confusion:** when reading a DN as a string, the entry's RDN appears **on the left**; however, when building from a base, you call `add("ou", ...)` first and `add("uid", ...)` afterward. The builder prepends more specific components to the left in the string display.

Example starting from an empty name:

```java
LdapName dn = LdapNameBuilder.newInstance()
        .add("dc", "org")
        .add("dc", "example")
        .add("ou", "people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people,dc=example,dc=org
```

Do not reverse the order to `.add("uid", "lan").add("ou", "people")...` when building from an empty name, as the resulting name will have an inverted hierarchy.

### 3.2. Building Relative DNs for `LdapTemplate`

Suppose the configuration is:

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldaps://directory.example.org:636");
contextSource.setBase("dc=example,dc=org");
// Requires adding bind DN/password via secrets and an appropriate TLS truststore.
```

With a `ContextSource` already configured with base `dc=example,dc=org`, many Spring LDAP APIs **accept a DN relative to the base**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

// uid=lan,ou=people
```

Passing `relativeDn` to `LdapTemplate.lookup` or `rename`, depending on the API, operates on the entry within the configured base scope. **Do not automatically re-attach `dc=example,dc=org` to every DN** when `ContextSource` already handles it; appending it twice can produce `...,dc=example,dc=org,dc=example,dc=org` or miss the intended entry.

A DN relative to `ContextSource` is **different** from an RDN: `uid=lan,ou=people` has **two RDNs**, while the leaf RDN is only `uid=lan`.

### 3.3. Separating the "Trusted Portion" from "Dynamic Values"

A safe design lets the application define the base/OU and only allows users to supply the **UID value**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public Name personDn(String userUid) {
    if (userUid == null || userUid.isBlank()) {
        throw new IllegalArgumentException("UID must not be blank");
    }
    return LdapNameBuilder.newInstance("ou=people")
            .add("uid", userUid)
            .build();
}
```

This handles **syntactically safe DN construction**; you still need to enforce naming policies, length limits, Unicode normalization, and access control. If an organization only permits UIDs matching `[a-z0-9._-]`, that business rule must be enforced separately. Escaping does not replace validation or authorization.

## 4. Reading Individual RDNs with `LdapName` and `Rdn`

`javax.naming.ldap.LdapName` provides access to **parsed** RDNs without needing `split(",")`.

### 4.1. RDN Indices in JNDI Run from Right to Left

```java
import javax.naming.ldap.LdapName;

LdapName dn =
        new LdapName("uid=lan,ou=people,dc=example,dc=org");

System.out.println(dn.size());       // 4
System.out.println(dn.getRdn(0));     // dc=org
System.out.println(dn.getRdn(1));     // dc=example
System.out.println(dn.getRdn(2));     // ou=people
System.out.println(dn.getRdn(3));     // uid=lan
```

**Crucial JNDI convention:** the rightmost RDN (**least specific**) has index `0`; the leftmost RDN (**most specific**) has index `size() - 1`. Do not call `getRdn(0)` assuming it is the user's name at the start of the string.

### 4.2. Reading the Entry's RDN

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn =
        new LdapName("uid=lan,ou=people,dc=example,dc=org");

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(leaf.getType());    // uid
System.out.println(leaf.getValue());   // lan
```

`getType()` and `getValue()` are most intuitive when an RDN consists of **one** type–value pair. For a **multi-valued RDN** such as `uid=lan+cn=Nguyen Thi Lan`, inspect all components (AVAs) rather than assuming a single value; see Section 6.

### 4.3. Extracting the Parent Without Slicing on Commas

Avoid:

```java
// Breaks on escaped commas inside an RDN value.
String parent = dn.toString().substring(dn.toString().indexOf(',') + 1);
```

Because if `uid` is `lan,qa`, the valid name is `uid=lan\,qa,ou=people,...`. The first comma in the string is **part of the value**, not the parent boundary.

Instead:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

LdapName dn =
        new LdapName("uid=lan\\,qa,ou=people,dc=example,dc=org");

Name parent = dn.getPrefix(dn.size() - 1);

System.out.println(dn);
// uid=lan\,qa,ou=people,dc=example,dc=org
System.out.println(parent);
// ou=people,dc=example,dc=org
```

`getPrefix(size - 1)` extracts RDNs from index `0` up to just before the leaf index—namely, the **parent DN** in JNDI's structural order. Do not confuse `getPrefix` on the `Name` API with taking "a substring from the left" of the display string.

A single-component root DN still has `getPrefix(0)` as an empty name; an empty name does not imply a parent entry exists to operate on. Check the naming context before performing parent-based logic.

### 4.4. Comparing Components Instead of Strings

Two written forms of a name may differ in case or escaping while referring to the same structural name:

```java
import javax.naming.ldap.LdapName;

LdapName a = new LdapName(
        "CN=Nguyen\\, Lan,OU=People,DC=example,DC=org");
LdapName b = new LdapName(
        "cn=Nguyen\\, Lan,ou=People,dc=example,dc=org");

System.out.println(a.equals(b)); // true per LdapName structural comparison
```

**Semantic note:** `LdapName.equals` compares names using the JNDI class's rules; it does **not** ask the LDAP server whether two entries exist or are considered identical under the directory's schema, matching rules, or ACLs. Do not use `equalsIgnoreCase` or ad-hoc string normalization as the **sole** basis for security or access-control decisions.

## 5. Replacing an RDN Using Objects Instead of Editing Strings

Suppose an application needs to change `uid=lan` to `uid=lan.nguyen` while keeping the parent intact. We can construct the **target DN** by cloning the old DN, removing the most specific RDN, and adding the new RDN:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public static LdapName withNewUid(
        LdapName original, String newUid) throws InvalidNameException {

    if (original.isEmpty()) {
        throw new IllegalArgumentException("Cannot rename empty DN");
    }

    LdapName updated = (LdapName) original.clone();
    updated.remove(updated.size() - 1);  // Remove the most specific RDN (old uid)
    updated.add(new Rdn("uid", newUid));  // Add the new RDN, auto-escaped
    return updated;
}

LdapName oldDn =
        new LdapName("uid=lan,ou=people,dc=example,dc=org");
LdapName newDn = withNewUid(oldDn, "lan.nguyen");

System.out.println(oldDn);
// uid=lan,ou=people,dc=example,dc=org
System.out.println(newDn);
// uid=lan.nguyen,ou=people,dc=example,dc=org
```

Strengths of this approach:

- Does not depend on commas, plus signs, or escape characters in the old name.
- Preserves all parent RDNs.
- Avoids mutating `original` because it operates on `clone()`.
- Uses `new Rdn("uid", newUid)` to create the new component with proper syntax.

However, **creating a new target DN in Java memory does not rename the entry on the LDAP server**. To apply it for real, invoke a directory-supported **Modify DN** operation such as `LdapTemplate.rename(oldDn, newDn)`; Section 8 explains how to do this safely.

### 5.1. Keeping the Leaf RDN, Moving to Another Parent

Suppose Lan moves from `ou=people` to `ou=staff` while keeping `uid=lan`:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName oldDn =
        new LdapName("uid=lan,ou=people,dc=example,dc=org");
Rdn leaf = oldDn.getRdn(oldDn.size() - 1);

LdapName newParent =
        new LdapName("ou=staff,dc=example,dc=org");
LdapName movedDn = (LdapName) newParent.clone();
movedDn.add(leaf);

System.out.println(movedDn);
// uid=lan,ou=staff,dc=example,dc=org
```

There is no need to extract `"uid=lan"` with `split(",")` and re-concatenate it. Appending the `Rdn` directly preserves the parsed representation of the value.

**Important:** the destination parent must lie within a server-managed region, exist, and allow the move under permissions. Moving across naming contexts or across LDAP servers may not be supported by a single Modify DN operation. **Constructing a syntactically valid name does not guarantee the server will accept the operation.**

## 6. Multi-Valued RDNs (Multiple Type–Value Pairs)

Most user examples use **single-valued RDNs** such as `uid=lan`. However, LDAP allows **multi-valued RDNs**, for example:

```text
cn=Nguyen Thi Lan+uid=lan,ou=people,dc=example,dc=org
```

In that RDN, the `+` sign **separates two Attribute Value Assertions (AVAs)**: `cn=Nguyen Thi Lan` and `uid=lan`. Conversely, a plus sign belonging to a **value** must be escaped:

```text
uid=lan\+qa,ou=people,dc=example,dc=org
```

The two strings represent two different structures.

### 6.1. Reading All Components of a Multi-Valued RDN

```java
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
        "cn=Nguyen Thi Lan+uid=lan,ou=people,dc=example,dc=org");
Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(leaf.size()); // 2

Attributes avas = leaf.toAttributes();
Object uidValue = avas.get("uid").get();
Object cnValue = avas.get("cn").get();

System.out.println(uidValue); // lan
System.out.println(cnValue);  // Nguyen Thi Lan
```

Do not rely on string ordering like `cn=...+uid=...` when comparing multi-valued RDNs: AVA order inside an RDN has no hierarchical meaning. `Rdn.toAttributes()` lets you access them by attribute name.

### 6.2. Do Not Assume the RDN Is Always `uid`

A real-world system may contain various naming patterns:

```text
uid=lan,ou=people,dc=example,dc=org
cn=backend,ou=groups,dc=example,dc=org
ou=people,dc=example,dc=org
cn=Nguyen Thi Lan+uid=lan,ou=people,dc=example,dc=org
```

The `withNewUid` function in Section 5 is designed for user entries named by `uid`; it is **not** a general-purpose rename algorithm for all entries. Before removing the leaf RDN, verify the entry type and naming convention; for multi-valued RDNs, establish a clear policy for adding or removing AVAs.

## 7. Proper Escaping: DN and LDAP Filter Are Two Different Syntaxes

**Building a DN** and **finding entries with a filter** are two separate tasks.

| Goal | Example | Recommended API |
| --- | --- | --- |
| Build a DN from `uid=lan,qa` | `uid=lan\,qa,ou=people` | `LdapNameBuilder.add("uid", rawUid)` or `new Rdn("uid", rawUid)` |
| Look up uid **by exact value** | `(uid=lan,qa)` (value escaped when required) | `LdapQueryBuilder.where("uid").is(rawUid)` |
| Search using a substring filter | `(cn=Lan*)` | Builder/filter API with application-controlled wildcards |
| Rename an entry | Old DN → New DN | `LdapTemplate.rename(Name, Name)` |
| Compare RDNs | `getRdn(index)` | `LdapName`/`Rdn` |

### 7.1. Building DNs Using RFC 4514 Syntax

For dynamic RDN values, **prefer component-based builder APIs**:

```java
String rawUid = "lan,qa";
LdapName dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", rawUid)
        .build();
// uid=lan\,qa,ou=people
```

If you are forced to construct a representation manually to integrate with a string-only API, JNDI provides `Rdn.escapeValue(Object)`:

```java
import javax.naming.ldap.Rdn;

String value = "Lan, QA";
String escapedValue = Rdn.escapeValue(value);
String dnAsString = "cn=" + escapedValue + ",ou=people,dc=example,dc=org";

// cn=Lan\, QA,ou=people,dc=example,dc=org
```

This remains a fallback: it is easy to pick the wrong type, parent, or scope; use `LdapNameBuilder` whenever possible. `Rdn.escapeValue` escapes **the value of a single RDN**; do not use it to escape an **entire complete DN**, as that will destroy intentional hierarchical delimiters.

### 7.2. LDAP Filters Use RFC 4515

Example searching by UID:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

String rawUid = "lan*ops";
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(rawUid);
```

`.is(rawUid)` performs an **equality match against the literal value**, without treating a user-supplied `*` as a wildcard. If you concatenate strings instead:

```java
// UNSAFE: the '*' character in input can alter the filter's meaning.
String unsafeFilter = "(uid=" + rawUid + ")";
```

the risk is not merely a syntax error, but **LDAP filter injection**. DN escaping (**RFC 4514**) and filter escaping (**RFC 4515**) are not interchangeable. Do not convert `LdapName.toString()` into a filter via arbitrary string concatenation; when querying an attribute that stores a DN, use the builder with the DN string as a **value**.

## 8. Connection to `LdapTemplate` and Modify DN

### 8.1. Looking Up an Entry by Relative DN

Example extracting `cn`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public String displayName(LdapTemplate ldapTemplate, String uid) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    return ldapTemplate.lookup(
            relativeDn,
            new String[] {"cn"},
            (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get());
}
```

Assume `ContextSource` base is `dc=example,dc=org`. This code only works when the entry is genuinely named `uid=...` and resides directly under `ou=people`. If a user may belong to multiple OUs or have an RDN using `cn`, you must **search to determine the actual DN** rather than guessing the DN from a username.

In addition, check read permissions for `cn` and handle cases where `attrs.get("cn")` is missing or hidden. Syntactically safe DN mapping does **not** replace ACL enforcement.

### 8.2. Changing the Leaf RDN with `LdapTemplate.rename`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void renameUser(LdapTemplate ldapTemplate,
                       String oldUid, String newUid) {
    Name oldDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", oldUid)
            .build();

    Name newDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", newUid)
            .build();

    ldapTemplate.rename(oldDn, newDn);
}
```

In this example, both DNs are **relative to the same base**. `rename` asks the server to execute **Modify DN**, not a string replacement in Java memory. Before calling it, verify:

1. The source entry exists and represents the right subject.
2. The destination DN is not already occupied by another entry.
3. The new RDN complies with naming rules/schema and does not violate single-valued or mandatory attribute constraints.
4. The bind account has rename permissions on the source/parent under server policy.
5. Systems storing DNs in `member`, `manager`, or caches are synchronized after the rename.

Per the LDAP protocol, `ModifyDNRequest` includes `newrdn`, `deleteoldrdn`, and `newSuperior` (when changing parents). Whether `deleteoldrdn` is `true` or `false` affects the old RDN attribute value; `LdapTemplate.rename(Name, Name)` does not expose every protocol field as a separate parameter. Check your JNDI provider/server behavior and re-read the entry after renaming if business logic depends on keeping or deleting the old value.

### 8.3. Moving Parents with `rename`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=staff")
        .add("uid", "lan")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

Here the leaf RDN does not change, but the **parent DN changes**. Simply modifying an `ou` attribute inside the entry will not move it in the DIT. An LDAP server may reject a move if the destination parent does not exist, the destination DN already exists, ACLs are insufficient, the schema forbids it, or the move crosses naming contexts/DSAs managed by the server.

## 9. Checking Whether a DN Lies Under an Allowed Branch

Suppose a self-service feature is only permitted to modify entries under `ou=people,dc=example,dc=org`. You should not check this with:

```java
// Do not use string suffix comparisons for structural decisions.
boolean allowed = userSuppliedDn.endsWith(
        "ou=people,dc=example,dc=org");
```

String techniques easily miss differences in escaping, case, or malformed strings. Instead, **parse the DN and compare components**:

```java
import javax.naming.ldap.LdapName;

LdapName fullDn = new LdapName(
        "uid=lan,ou=people,dc=example,dc=org");
LdapName allowedBase = new LdapName(
        "ou=people,dc=example,dc=org");

// In JNDI's Name API, index 0 is the rightmost RDN,
// so the structural suffix of the display string is the prefix of LdapName.
boolean inside = fullDn.startsWith(allowedBase)
        && fullDn.size() > allowedBase.size();

System.out.println(inside); // true
```

In JNDI's model, `startsWith(allowedBase)` matches components starting from **RDN index 0** (the root side on the right of the display string). The condition `fullDn.size() > allowedBase.size()` excludes the OU entry itself if you only want to allow its **descendants**.

**This is only an application-level structural scope check**, not a complete authorization mechanism:

- The bind account must still be restricted by LDAP server ACLs.
- The application must know which naming contexts are served and whether referrals/aliases exist.
- If using parse results for security decisions, align schema/matching semantics with server policy; `LdapName.equals` does not replace asking the server to verify identity.
- Do not trust a client-supplied full DN as the sole basis for granting entry access.
- If a write operation can modify parent or RDN, validate **both source DN and destination DN**.

### 9.1. Why Comparing Only the Leaf RDN Is Insufficient

Two entries:

```text
uid=lan,ou=people,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

share the same `Rdn("uid", "lan")`, yet have **different DNs**. Relying on `getRdn(size - 1)` to verify "this is Lan" can select the wrong subject. LDAP identity must consider the **exact DN and context**, or a dedicated stable identifier provided by the directory.

## 10. Spring Data LDAP ODM: RDN and `@Id`

An ODM entity can map the DN with `@Id` and an RDN attribute via `@DnAttribute`:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @DnAttribute(value = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    public Person() {}
    // Remaining getters/setters and mappings per project conventions.
}
```

In the example:

- `@Id Name dn` represents the **DN**, not merely the `uid` value.
- `@DnAttribute` participates in mapping a value to an RDN; for multi-component DNs, positioning the RDN with `index`/base must be designed according to your Spring LDAP version's documentation.
- `@Entry(base = "ou=people")` defines where the entity is expected to live under `ContextSource`'s base; it does not create that OU automatically.
- `@Attribute` maps ordinary attributes; the server still enforces `objectClass` and schema.

**Do not treat changing the `uid` field in an object and calling `repository.save(person)` as a guaranteed atomic RDN rename.** Spring LDAP ODM update paths may delete the old entry and create a new one when the DN changes, depending on the API, version, and configuration; that behavior differs from an explicit Modify DN and carries risks for DN references, child entries, or partial failure. When business logic requires a **rename/move**, consider `LdapTemplate.rename(...)` with source/destination DNs properly built from RDNs, and then reload the entity.

If a person is moved from `ou=people` to `ou=staff`, a repository with `@Entry(base = "ou=people")` may no longer find the entry under the new OU. Changing a DN requires considering both mapping architecture and referenced data.

## 11. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `InvalidNameException` when UID contains a comma | String concatenation `"uid=" + uid` | Use `LdapNameBuilder.add("uid", uid)` |
| A UID containing `+` is interpreted as two AVAs | Unescaped plus sign | Build `Rdn` from type/value |
| `getRdn(0)` returns `dc=org` instead of `uid=lan` | Confusing JNDI index order | Leaf is `getRdn(size - 1)` |
| Incorrect parent extraction when name contains `\,` | Using `split(",")` or `indexOf(',')` | Use `getPrefix(size - 1)` |
| Query produces DN with duplicated `dc=example,dc=org` | Passing full DN to API expecting relative DN | Verify `ContextSource` base and API contract |
| `lookup` reports not found despite valid UID | User is in another OU or RDN uses `cn` | Search to obtain actual DN first |
| Updating `ou` field does not move entry to another OU | Attribute modification is not Modify DN | Use `LdapTemplate.rename` when server permits |
| Rename fails with `entryAlreadyExists` | Destination DN already exists | Check conflicts and uniqueness rules under parent |
| Rename fails with `namingViolation` | New RDN/parent violates schema or naming rules | Check schema, objectClass, destination DN |
| Rename fails with `insufficientAccessRights` | Principal lacks rights on source/destination | Verify ACLs without over-granting permissions |
| String DN comparison returns false for same structure | Differences in case, escaping, or representation | Parse into `LdapName` and consider server semantics |
| Multi-valued RDN only reads one field | Assuming each RDN has only one AVA | Use `Rdn.toAttributes()` |
| Filter on `uid` containing `*` returns too many entries | DN escaping confused with filter escaping | Use `LdapQueryBuilder.where(...).is(...)` |
| Rename succeeds but groups lose the member | `member`/`uniqueMember` still stores old DN | Check referential integrity support and group sync |

### 11.1. Related LDAP Result Codes

| LDAP result code | Common Meaning |
| --- | --- |
| `noSuchObject (32)` | Source DN or destination parent does not exist / cannot be found |
| `entryAlreadyExists (68)` | Destination DN collides with an existing entry |
| `namingViolation (64)` | RDN or name structure invalid per directory rules |
| `objectClassViolation (65)` | Schema/objectClass forbids the change |
| `insufficientAccessRights (50)` | Principal lacks permission to rename/move |
| `affectsMultipleDSAs (71)` | Operation spans beyond single-DSA handling capability |
| `unwillingToPerform (53)` | Server refuses due to policy or specific limit |

Result codes are **diagnostic clues**, not a single universal conclusion across all vendors. Log the operation type, categorized base DN, timestamp, and result code; avoid logging full user DNs, filters, or sensitive credentials indiscriminately.

## 12. Hands-On Practice: Creating, Parsing, Changing, and Comparing RDNs

### Step 1. Build a DN for a Value Containing a Comma

```java
LdapName dn = LdapNameBuilder.newInstance("ou=people,dc=example,dc=org")
        .add("uid", "lan,qa")
        .build();

System.out.println(dn);
// uid=lan\,qa,ou=people,dc=example,dc=org
```

Ensure this produces **one** leaf RDN `uid=lan,qa` rather than splitting into two RDNs.

### Step 2. Extract the Leaf RDN and Parent

```java
Rdn leaf = dn.getRdn(dn.size() - 1);
Name parent = dn.getPrefix(dn.size() - 1);

System.out.println(leaf.getType());   // uid
System.out.println(leaf.getValue());  // lan,qa
System.out.println(parent);           // ou=people,dc=example,dc=org
```

### Step 3. Replace the RDN Without Changing the Parent

```java
LdapName renamed = withNewUid(dn, "lan+qa");

System.out.println(renamed);
// uid=lan\+qa,ou=people,dc=example,dc=org
```

The `withNewUid` function is defined in Section 5; the `+` in the UID is a **literal character**, not multi-valued RDN syntax.

### Step 4. Move to Another Parent

```java
LdapName newParent =
        new LdapName("ou=staff,dc=example,dc=org");
LdapName moved = (LdapName) newParent.clone();
moved.add(renamed.getRdn(renamed.size() - 1));

System.out.println(moved);
// uid=lan\+qa,ou=staff,dc=example,dc=org
```

This is only the Java operation to **build the target DN**. To modify the entry on the server, call `LdapTemplate.rename` with base-appropriate DNs and verify ACLs/schema.

### Step 5. Verify Structure with a Unit Test

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

String rawUid = "lan,qa";
LdapName dn = LdapNameBuilder.newInstance("ou=people,dc=example,dc=org")
        .add("uid", rawUid)
        .build();

if (!rawUid.equals(dn.getRdn(dn.size() - 1).getValue())) {
    throw new AssertionError("UID changed during DN encoding");
}

LdapName expected = new LdapName(
        "uid=lan\\,qa,ou=people,dc=example,dc=org");
if (!expected.equals(dn)) {
    throw new AssertionError("Incorrect DN structure");
}

LdapName parent = (LdapName) dn.getPrefix(dn.size() - 1);
if (!parent.equals(new LdapName("ou=people,dc=example,dc=org"))) {
    throw new AssertionError("Incorrect parent DN");
}
```

Unit tests compare the **parsed leaf RDN value** and **DN structure** instead of checking only a printed string. In integration tests with a real/embedded server, also test:

1. `uid` values with commas, plus signs, equals signs, backslashes, leading `#`, and leading/trailing whitespace.
2. Unicode values and how the directory applies normalization/matching rules.
3. Whether relative DNs look up the right entry against the `ContextSource` base.
4. Whether DNs outside `ou=people` are properly blocked by both the application and ACLs.
5. Renaming under the same parent, moving to `ou=staff`, colliding destination DNs, and missing parents.
6. Whether the attribute value forming the old RDN is kept or deleted per server policy during Modify DN.
7. Group/manager references, repository bases, and caches after a DN changes.
8. If a request times out after rename, re-read **both old DN and new DN** before retrying, as the server may have completed the operation.

## 13. Self-Check Questions

**Question 1.** A user enters `uid=lan,qa`. Why is `"uid=" + uid + ",ou=people"` wrong and what should replace it?

*Hint:* An unescaped comma inside the value can be interpreted as an RDN boundary. Use `LdapNameBuilder.newInstance("ou=people").add("uid", uid).build()`.

**Question 2.** Given `uid=lan,ou=people,dc=example,dc=org`, what does `getRdn(0)` return?

*Hint:* `dc=org`; the leaf RDN is `getRdn(size() - 1)`.

**Question 3.** Why can't you use `split(",")` to get the parent of `uid=lan\,qa,ou=people,...`?

*Hint:* The first comma belongs to the escaped value. Use `getPrefix(size - 1)` to split by component.

**Question 4.** When an RDN is `cn=Lan+uid=lan`, can `+` be treated as a character inside the `cn` value?

*Hint:* No. The `+` separates AVAs of a **multi-valued RDN**; for a value to contain a plus sign, it must be escaped (or built via the type/value RDN API).

**Question 5.** Why is `new Rdn("uid", "lan,qa")` safer than `new Rdn("uid=lan,qa")`?

*Hint:* The type/value constructor treats the comma as **value data** and escapes it properly; the string constructor must parse an already-formatted RDN expression and cannot infer intent from malformed raw input.

**Question 6.** Does a successful `LdapTemplate.rename(oldDn, newDn)` automatically update all `member` values in groups?

*Hint:* Not guaranteed. Some directories support referential integrity updates; verify actual server behavior and synchronization workflows.

**Question 7.** When `ContextSource` has base `dc=example,dc=org`, why does a DN passed to `LdapTemplate.lookup` usually only need `uid=lan,ou=people`?

*Hint:* The API resolves DNs relative to `ContextSource`'s base; manually appending the suffix can duplicate the base or miss the entry.

**Question 8.** Is parsing a DN and checking `startsWith(allowedBase)` sufficient to authorize deleting an entry?

*Hint:* No. That is only a structural scope condition. You still need subject authentication, server ACL checks, and business policy validation for source/destination DNs.

## 14. Key Takeaways

- **A DN is composed of RDNs**, and should not be manipulated via `split`, `substring`, or ad-hoc string concatenation.
- Use **`LdapNameBuilder.add(type, value)`** or **`new Rdn(type, value)`** for dynamic data so escaping follows DN syntax.
- In JNDI's `LdapName`, **index 0 is the rightmost RDN**; the leaf RDN is at **`size() - 1`**. Use `getPrefix(size - 1)` to obtain the parent.
- An RDN can be **multi-valued**, with `+` separating AVAs; use `Rdn.toAttributes()` instead of assuming a single type/value pair.
- **DN escaping and LDAP filter escaping are two separate problems** (RFC 4514 and RFC 4515). Use `LdapQueryBuilder` when constructing search filters.
- Only `LdapTemplate.rename` executes **Modify DN on the server**; changing strings or ODM fields only creates data in Java and may not equate to an atomic rename.
- Valid syntax **is not enough**: schema, naming contexts, base DN, ACLs, and reference synchronization rules still determine whether an operation is valid and safe.

**Official References:**

- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): building DNs RDN by RDN and component ordering.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): examples of building/extracting DNs with `LdapNameBuilder` and `LdapUtils`.
- [Oracle JNDI — Manipulating LdapName](https://docs.oracle.com/javase/tutorial/jndi/newstuff/ldapname.html): `getRdn`, index ordering, adding/removing RDNs.
- [Java API — LdapName](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/LdapName.html): comparison, `getPrefix`, `getRdns`, `clone`.
- [Java API — Rdn](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/Rdn.html): multi-valued RDNs, `getType`, `getValue`, `escapeValue`, `toAttributes`.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN syntax and escaping.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and query value escaping.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Modify DN, result codes, and LDAP operations.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM entities.
