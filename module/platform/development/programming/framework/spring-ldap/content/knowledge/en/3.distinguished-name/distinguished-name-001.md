# Multi-Component DN Structure and RDN Order

In the **DN and Name** chapter of **SPRING_LDAP**, the Distinguished Name (DN) is foundational knowledge for a Spring LDAP application to locate an entry in a directory service. When calling `LdapTemplate.lookup()`, constructing a search base, creating an entry with `bind()`, or renaming with `rename()`, the application must point to the exact position of the entry in the tree. To do that, you need to understand **how a DN is composed of multiple Relative Distinguished Names (RDNs), the order in which they are arranged, and how Java/Spring LDAP represents that order**.

This lesson focuses on name structure. Other topics in the module such as schema, filters, authentication, TLS, pooling, error handling, and testing will appear as needed to show the practical impact of building DNs accurately.

**Learning Objectives**

After this lesson, you will be able to:

1. Parse a DN into its RDNs and identify the entry, its parent entry, and the root of the tree.
2. Read the RDN order correctly in LDAP string form; distinguish single-valued RDNs from multi-valued RDNs.
3. Distinguish between a full DN and a DN relative to the base DN when using `ContextSource`, `LdapTemplate`, and ODM.
4. Build and parse DNs using `LdapName`, `Rdn`, and `LdapNameBuilder` instead of concatenating strings from input data.
5. Recognize ordering, delimiter, and escaping mistakes that commonly cause access to the wrong entry.

## 1. Why Does a DN Need Multiple Components?

LDAP organizes entries in a **Directory Information Tree (DIT)**: each entry sits at a position in the tree. A simple name such as `uid=lan` can identify an entry **within the scope of its parent entry**, but it does not specify which branch the entry lives under. A DN adds ancestor components to describe the full path to that entry.

Consider the sample directory tree:

```text
dc=org
└── dc=example
    ├── ou=people
    │   ├── uid=lan
    │   └── uid=minh
    └── ou=groups
        └── cn=developers
```

The full DN of user Lan:

```text
uid=lan,ou=people,dc=example,dc=org
```

Reading along the string, we encounter the **most specific entry on the left**, followed in turn by its ancestors and the **root component on the right**. Four RDNs form a four-component DN:

| Position reading left to right | RDN | Role in the example |
| --- | --- | --- |
| 1 | `uid=lan` | RDN of the entry to locate (leaf entry). |
| 2 | `ou=people` | RDN of the direct parent entry. |
| 3 | `dc=example` | RDN of a higher ancestor branch. |
| 4 | `dc=org` | RDN of the root branch shown in the example. |

General form:

```text
entry_RDN,parent_RDN,grandparent_RDN,...,root_RDN
```

A DN does not have to use `dc` or `ou`: the actual naming depends on the tree structure and schema of the LDAP server. For example, `cn=...` can also be an entry's RDN, and a tree can be organized under an `o=...` branch or other naming contexts.

## 2. Distinguishing RDN, DN, Attribute, and Naming Context

An **RDN (Relative Distinguished Name)** distinguishes an entry from sibling entries under the same parent entry. A common RDN consists of an *attribute type* and an *attribute value*:

```text
uid=lan
└┬┘ └┬┘
type value
```

A **DN (Distinguished Name)** is the sequence of RDNs leading to the entry's position in the DIT, for example:

```text
uid=lan,ou=people,dc=example,dc=org
```

An **Attribute** is data stored in an entry, such as `uid`, `cn`, `sn`, `mail`. An RDN uses one or more type/value pairs to name an entry; however, you should not treat a DN and an entry's attribute set as the same thing. The DN represents location; attributes are also used for searching, describing objects, and applying schema.

A **Naming context** is a branch managed by an LDAP server that can be published as the starting point of a data tree. In the illustrative system, `dc=example,dc=org` might be the naming context or the application's configured base DN. By itself, `dc=org` is just one component in the DN; you should not infer from the string that it is the root of the entire server.

The following two DNs are **different** even though they share the same leaf RDN `uid=lan`:

```text
uid=lan,ou=people,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

Therefore:

- Do not use `uid=lan` alone as a global address unless the system enforces naming rules guaranteeing uniqueness across the entire scope.
- The same attribute value can appear in multiple entries; a DN uses the tree structure to distinguish locations.
- A DN can change when an entry's RDN is renamed or when it is moved under a different parent branch. If the domain requires an immutable identifier, look at a stable identifier attribute provided by the directory server.

## 3. The RDN Ordering Rule: From Entry Back to Root

The most important rule when **writing and reading DN strings according to RFC 4514** is:

> **The RDN on the left is the RDN of the entry being located; the RDNs to the right sequentially describe the parent, grandparent, and higher ancestors.**

Example:

```text
cn=api-admin,ou=teams,ou=engineering,dc=example,dc=org
   │            │          │              │         │
   │            │          │              └─────────┴── domain branch
   │            │          └─────────────────────────── engineering branch
   │            └────────────────────────────────────── teams branch
   └─────────────────────────────────────────────────── api-admin entry
```

When you drop the **leading RDN** from a multi-component DN, you get the DN of the direct parent:

| Entry | DN |
| --- | --- |
| Entry to locate | `cn=api-admin,ou=teams,ou=engineering,dc=example,dc=org` |
| Parent | `ou=teams,ou=engineering,dc=example,dc=org` |
| Grandparent | `ou=engineering,dc=example,dc=org` |
| Higher branch | `dc=example,dc=org` |

If you change the order of the RDNs, the meaning of the path changes. For example:

```text
# May be valid if the tree has OU teams under engineering:
cn=api-admin,ou=teams,ou=engineering,dc=example,dc=org

# Describes a different location: engineering under teams:
cn=api-admin,ou=engineering,ou=teams,dc=example,dc=org
```

The two DNs above are **not interchangeable**. Having a syntactically valid DN string also does not guarantee that the corresponding entry exists on the server.

To read a multi-level DN accurately, identify the first RDN, then each parent RDN in order. This is also a quick way to check for mistakes when `lookup()` reports that an entry was not found even though the username looks right.

## 4. Symbols in DN Syntax

In the standard string representation, DNs have delimiters with different roles:

| Symbol | Meaning when unescaped | Example |
| --- | --- | --- |
| `=` | Separates the attribute type and attribute value in a type/value pair. | `uid=lan` |
| `,` | Separates two consecutive RDNs in a DN. | `uid=lan,ou=people` |
| `+` | Separates multiple type/value pairs belonging to **one RDN**. | `cn=Lan+uid=lan` |
| `\` | Starts an escape sequence in a DN string. | `cn=Tran\, Lan` |

Characters such as `,`, `+`, or `=` appearing inside a **value** must be escaped according to the escaping rules if they could be interpreted as syntax symbols.

For example, when the actual display name is **Tran, Lan**:

```text
cn=Tran\, Lan,ou=people,dc=example,dc=org
```

Here, `\,` is a comma belonging to the `cn` value, whereas the remaining two commas separate the RDNs. If you use `String.split(",")` to parse the DN, the string above will be split incorrectly. Similarly, a name containing a plus sign must distinguish a **plus sign inside a value** from the plus sign separating components of a multi-valued RDN.

Other escaping rules can also apply to `\`, `"`, `<`, `>`, `;`, a leading `#`, leading/trailing spaces in a value, and byte representations. When working with real-world DNs, **use a standard parser/builder** instead of hand-rolling split, concatenation, or escaping logic.

## 5. Single-Valued RDN and Multi-Valued RDN

A **single-valued RDN** contains one attribute type/value pair:

```text
uid=lan
```

A **multi-valued RDN** contains two or more pairs and uses a plus sign to join those pairs:

```text
cn=Lan+uid=lan
```

The entire string `cn=Lan+uid=lan` is **a single RDN**, not two levels in the directory tree. Example DN:

```text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
```

This DN has **four RDNs**, where the first RDN has two type/value pairs. Compare:

```text
# One multi-valued RDN at the leaf entry position:
cn=Lan+uid=lan,ou=people,dc=example,dc=org

# Two single-valued RDNs at two different tree levels:
cn=Lan,uid=lan,ou=people,dc=example,dc=org
```

The second line has **five RDNs** and describes an entry `cn=Lan` located under the parent entry `uid=lan`. The two forms have completely different meanings.

### Order of Pairs Within a Multi-Valued RDN

Within a multi-valued RDN, the attribute–value pairs form a set in the same RDN; swapping the pairs when writing them out **does not change the hierarchical meaning of the DN**:

```text
cn=Lan+uid=lan,ou=people,dc=example,dc=org
uid=lan+cn=Lan,ou=people,dc=example,dc=org
```

These are two representations of the same multi-valued RDN under the LDAP naming model. However, when an application compares DNs or attribute names in real data, it should use parsing/comparison logic aligned with LDAP and the server's matching rules; do not use raw string comparison as a reliable DN equivalence check.

**Distinguish two kinds of ordering:**

- **Order between RDNs:** Determines the path in the tree; swapping them usually produces a different DN.
- **Order of type/value pairs within the same multi-valued RDN:** Does not represent parent/child levels and does not alter hierarchical position.

## 6. How Are DNs Stored and Displayed in Java JNDI?

Spring LDAP uses name types from JNDI, specifically `javax.naming.Name`, `javax.naming.ldap.LdapName`, and `javax.naming.ldap.Rdn`. A common point of confusion is that **the DN string and JNDI's index order run in opposite reading directions**.

Consider the following Java snippet:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public class DnOrderDemo {

    public static void main(String[] args) throws InvalidNameException {
        LdapName dn =
                new LdapName("uid=lan,ou=people,dc=example,dc=org");

        System.out.println(dn.toString());
        // uid=lan,ou=people,dc=example,dc=org

        System.out.println(dn.size());
        // 4

        System.out.println(dn.getRdn(0));
        // dc=org

        System.out.println(dn.getRdn(1));
        // dc=example

        System.out.println(dn.getRdn(2));
        // ou=people

        System.out.println(dn.getRdn(3));
        // uid=lan

        System.out.println(dn.getRdns());
        // [dc=org, dc=example, ou=people, uid=lan]
    }
}
```

**Key takeaway:** `toString()` displays the DN with the leaf RDN on the left, whereas `getRdn(0)` and the first element of `getRdns()` are the RDN **farthest from the entry**, toward the root. In JNDI, the index increases from the root component toward the specific entry.

| Expression | Display order |
| --- | --- |
| `dn.toString()` | `uid=lan,ou=people,dc=example,dc=org` |
| `dn.getRdns()` | `[dc=org, dc=example, ou=people, uid=lan]` |
| `dn.getRdn(0)` | `dc=org` |
| `dn.getRdn(dn.size() - 1)` | `uid=lan` |

Therefore, if you need the leaf entry's RDN from an `LdapName`, access index `size() - 1`; do not assume index `0` is the first RDN you see in the string.

In `LdapName`, operations such as `add()`, `getPrefix()`, and `getSuffix()` follow JNDI's indexing convention. When manipulating the tree in code, check this convention to avoid accidentally constructing the wrong parent/child branch.

## 7. Building DNs with `LdapNameBuilder` in Spring LDAP

Concatenating strings to build a DN from a UID or username easily leads to escaping or ordering bugs. Spring LDAP provides `LdapNameBuilder` to construct a name component by component.

Example creating a **full DN**:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public class DnBuilderDemo {

    public static Name fullPersonDn(String uid) {
        return LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid)
                .build();
    }

    public static void main(String[] args) {
        System.out.println(fullPersonDn("lan"));
        // uid=lan,ou=people,dc=example,dc=org

        System.out.println(fullPersonDn("lan,dev"));
        // uid=lan\,dev,ou=people,dc=example,dc=org
    }
}
```

Here, calls to `add()` place more specific RDNs ahead of existing ones when converted to a string. Starting from `dc=example,dc=org`, adding `ou=people`, and then adding `uid=lan` yields the proper display order **entry → parent → root**.

The value passed to `add("uid", uid)` is treated as an **RDN value**, so a comma in the UID is data and will be properly escaped. Do not escape it manually before passing it to the builder, as that can cause double escaping.

With `javax.naming.ldap.LdapName` and `Rdn`, you can also create or inspect components of a DN:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class DnParseDemo {

    public static void main(String[] args) throws Exception {
        String enteredName = "Tran, Lan";

        // Escape when assembling a string manually from an RDN value:
        String safeValue = Rdn.escapeValue(enteredName);

        LdapName dn = new LdapName(
                "cn=" + safeValue + ",ou=people,dc=example,dc=org");

        System.out.println(dn);
        // cn=Tran\, Lan,ou=people,dc=example,dc=org

        Rdn leaf = dn.getRdn(dn.size() - 1);
        System.out.println(leaf.getType());  // cn
        System.out.println(leaf.getValue()); // Tran, Lan
    }
}
```

The example above intentionally uses `Rdn.escapeValue()` to demonstrate an escaped value. In a Spring LDAP application, prefer a builder that accepts each type/value directly; that approach reduces manual syntax management when combining multiple RDNs.

## 8. Full DN and Relative DN When Configuring `ContextSource`

A common source of bugs is **confusing a DN relative to the configured base DN with a full DN**.

Suppose a Spring Boot application configures:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=service-accounts,dc=example,dc=org
    password: "configured-via-secret-store"
```

This configuration is illustrative; in real deployments, passwords must be loaded from a secrets management mechanism rather than hardcoded in source code. TLS must verify the server certificate.

With base `dc=example,dc=org`, `LdapTemplate` operations typically use a **DN relative to the base**:

```text
uid=lan,ou=people
```

The server will resolve the full entry:

```text
uid=lan,ou=people,dc=example,dc=org
```

Spring LDAP example:

```java
import javax.naming.Name;
import javax.naming.NamingException;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String lookupCommonName(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(
                relativeDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

In this example, the builder returns `uid=lan,ou=people` if `uid` is `lan`. When the application operates through a `ContextSource` with a base set, do not include `dc=example,dc=org` in a DN that the API treats as **relative**; otherwise, the application may search the wrong path because the base portion gets duplicated.

Distinguish three concepts:

| Concept | Example | Purpose |
| --- | --- | --- |
| Full DN | `uid=lan,ou=people,dc=example,dc=org` | Complete path in the DIT. |
| Application Base DN | `dc=example,dc=org` | Logical root for relative DNs and `ContextSource` queries. |
| DN relative to base | `uid=lan,ou=people` | Appropriate input for `LdapTemplate` operations in the illustrative configuration. |

The bind account DN configured in `username` is a different concept: it is the DN of the identity used to connect/authenticate to the server. In the example, this DN sits under `ou=service-accounts`; it is not the DN of the user entry being read by `lookup()`.

### DNs in Searches

When using `LdapTemplate.search()` or `LdapQueryBuilder`, the **search base** is a branch used as the starting point of the search, such as `ou=people`. A filter such as `(uid=lan)` only selects entries by attribute; a filter **is not a DN** and does not determine the parent branch of the results by itself.

```text
ContextSource base: dc=example,dc=org
Search base:        ou=people
Filter:             (uid=lan)
Returned entry DN:  uid=lan,ou=people,dc=example,dc=org
```

In practice, whether an API returns an absolute or relative name can vary by overload, mapper, and configuration. Check the contract of the API you are using before storing or appending the base to a resulting DN.

## 9. How Does RDN Order Affect Adding, Renaming, and Moving Entries?

In Spring LDAP, DN ordering directly affects the target of write operations:

| Operation | Common API | Naming requirement |
| --- | --- | --- |
| Read a known entry | `lookup(dn, …)` | DN with the right position and base. |
| Create an entry | `bind(…)` | New DN specifies parent entry, new RDN, and valid schema. |
| Modify attributes | `modifyAttributes(dn, …)` | DN points to the exact entry to update. |
| Rename RDN or move | `rename(oldDn, newDn)` | Before and after DNs represent the two intended locations. |
| Delete an entry | `unbind(dn)` | DN points to the right entry; requires permissions and deletion rules compliance. |

Example of an entry whose UID is renamed within `ou=people`:

```text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan.nguyen,ou=people,dc=example,dc=org
```

Only the first RDN changes; the entry keeps the same parent. If moved from `ou=people` to `ou=contractors`:

```text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan,ou=contractors,dc=example,dc=org
```

The entry's RDN remains `uid=lan`, but the parent RDN differs so the DN differs too. An LDAP server may restrict move or rename operations according to policy, permissions, and protocol support. When changing a DN, references containing that DN in other entries, such as group memberships, also need to be checked.

An example using DNs relative to the configured base:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryRenamer {
    private final LdapTemplate ldapTemplate;

    public DirectoryRenamer(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        Name oldDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", oldUid)
                .build();
        Name newDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", newUid)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

This is an operation that **renames the entry on the LDAP server**, not merely changing a string in memory. The entry must exist, the destination must be accepted, and the connecting account must have the required permissions.

## 10. Common Mistakes When Reading and Building DNs

| Mistake | Example or symptom | Fix |
| --- | --- | --- |
| Reading parent/child levels backward | Interpreting `uid=lan,ou=people` as "OU people under UID lan". | Remember the **leftmost component is the more specific entry**, and the right is the parent. |
| Reordering RDNs when assembling a name | `uid=lan,dc=example,ou=people,dc=org`. | Verify the actual tree before building the DN; use `LdapNameBuilder`. |
| Splitting strings by comma | `cn=Tran\, Lan,ou=people` gets split into wrong parts. | Use `LdapName`/`Rdn` for parsing. |
| Confusing `+` with tree levels | `cn=Lan+uid=lan` is interpreted as two RDNs. | `+` joins pairs within **one RDN**; `,` separates RDNs. |
| Confusing JNDI index direction | `getRdn(0)` is assumed to be `uid=lan`. | Index `0` is the component farthest from the entry, closest to the root. |
| Duplicating the base DN | Passing `uid=lan,ou=people,dc=example,dc=org` into an operation that already has base `dc=example,dc=org`, causing it to be appended again. | Use a relative DN appropriate for `ContextSource`. |
| Using UID as a global address | `uid=lan` is assumed to match only one entry in the entire tree. | Specify the parent branch or enforce uniqueness within the business scope. |
| Concatenating unescaped input | A UID containing a comma or plus sign causes the DN to parse incorrectly. | Pass values directly to the builder; avoid manual DN concatenation. |
| Comparing DNs as strings | Two display forms of the same multi-valued RDN are treated as completely different. | Parse names and rely on proper equivalence rules, not raw string comparison. |
| Treating a DN as an immutable identifier | Changing an OU makes links referencing the old DN invalid. | Design rename/move workflows and update or verify references. |

In addition to syntax errors, `NameNotFoundException` can occur when the DN is valid but the entry does not exist, the search base is wrong, or the account cannot see the desired branch. Permission errors, schema errors, or TLS connection issues also need to be handled according to server behavior. Do not assume every "not found" error is caused by RDN order.

## 11. Practice: Parsing and Building DNs Yourself

Assume the following tree already exists on a test LDAP server:

```text
dc=example,dc=org
├── ou=people
│   └── uid=lan
├── ou=engineering
│   └── ou=teams
│       └── cn=platform
└── ou=contractors
```

**Exercise 1 — Identifying Order**

Given the DN `cn=platform,ou=teams,ou=engineering,dc=example,dc=org`, answer:

- How many RDNs does the DN have?
- What is the RDN of the leaf entry?
- What is the DN of the direct parent entry?
- If `ou=engineering` is placed before `ou=teams` in the string, does it still refer to the same location?

**Exercise 2 — Distinguishing Commas and Plus Signs**

Determine the number of RDNs in each string:

```text
A. cn=Lan\, Pham,ou=people,dc=example,dc=org
B. cn=Lan+uid=lan,ou=people,dc=example,dc=org
C. cn=Lan,uid=lan,ou=people,dc=example,dc=org
```

Explain why A and B have the same number of RDNs even though they use different symbols.

**Exercise 3 — Java JNDI**

Use `new LdapName("uid=lan,ou=people,dc=example,dc=org")` and predict:

```java
dn.size()
dn.getRdn(0)
dn.getRdn(dn.size() - 1)
dn.toString()
```

Then run the program in Section 6 to compare.

**Exercise 4 — Spring LDAP**

With `spring.ldap.base=dc=example,dc=org`, build a `Name` so that `LdapTemplate.lookup()` accesses the entry `uid=lan` inside `ou=people`. Do not concatenate input values into a DN string manually.

### Reference Answers

1. There are **5 RDNs**; the leaf RDN is `cn=platform`; the parent DN is `ou=teams,ou=engineering,dc=example,dc=org`. Swapping `ou=teams` and `ou=engineering` points to a different path.
2. A has **4 RDNs**: the comma in `Lan\, Pham` is escaped so it belongs to the `cn` value. B has **4 RDNs**: the plus sign forms one multi-valued RDN. C has **5 RDNs** because the comma splits them into two separate RDNs.
3. `size()` returns `4`; `getRdn(0)` returns `dc=org`; `getRdn(size() - 1)` returns `uid=lan`; `toString()` displays `uid=lan,ou=people,dc=example,dc=org`.
4. Use `LdapNameBuilder.newInstance("ou=people").add("uid", "lan").build()`, which produces the relative result `uid=lan,ou=people`. `ContextSource` already has the base configured, so there is no need to add it again.

## 12. Key Takeaways

- **A DN is an ordered sequence of RDNs**, describing the path from the specific entry to its ancestor entries. Changing the RDN order can make the DN point to a completely different location.
- **Multi-valued RDNs use `+`**, whereas unescaped `,` separates RDNs. Delimiters inside values must be escaped.
- **JNDI indexes RDNs from root to entry**, opposite to how the eye reads a DN string; `getRdn(0)` is not the leftmost component of the string.
- **Spring LDAP should build DNs with `LdapNameBuilder`** (or standard `LdapName`/`Rdn` types), especially when values come from users.
- **Relative DNs must match the `ContextSource` base DN**. Understanding the exact entry position is essential for read, search, add, modify, rename, and delete operations to work accurately and safely.

Related references to explore the syntax and APIs further: **RFC 4514 — LDAP: String Representation of Distinguished Names**; **RFC 4512 — LDAP: Directory Information Models**; Javadoc for `javax.naming.ldap.LdapName`, `javax.naming.ldap.Rdn`, and `org.springframework.ldap.support.LdapNameBuilder`.
