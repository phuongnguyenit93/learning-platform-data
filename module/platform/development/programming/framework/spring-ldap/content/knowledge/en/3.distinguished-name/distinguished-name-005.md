# `LdapName` and `Rdn` in Java

In LDAP, an entry is identified by a **Distinguished Name (DN)**, such as `uid=lan.nguyen,ou=people,dc=example,dc=org`. When working with Spring LDAP, a Java application needs to create, parse, compare, and modify these DNs. Manual string concatenation easily produces syntactically invalid DNs, especially if a value contains commas, plus signs, backslashes, or special whitespace.

Java provides two JNDI classes—**`javax.naming.ldap.LdapName`** and **`javax.naming.ldap.Rdn`**—to handle LDAP name structures. Spring LDAP adds **`LdapNameBuilder`** to build DNs conveniently and pass the result to `LdapTemplate`. These are tools for *names and syntax*; they do not replace the LDAP server's schema, authentication, authorization, or secure connection handling.

After this lesson, you will be able to:

- Distinguish DNs, RDNs, and DN components in Java.
- Create and parse `LdapName` and `Rdn` without manually handling delimiter characters.
- Understand RDN indexing order in `LdapName`, how to get the final (leaf) RDN, the parent name, and check sub-branches.
- Handle values needing escaping, multi-attribute RDNs, and `InvalidNameException` errors.
- Pass relative `Name` instances properly to `LdapTemplate` and `LdapNameBuilder`.

## 1. Recap of DN and RDN

Look at a full DN:

```text
uid=lan.nguyen,ou=people,dc=example,dc=org
│               │         │          │
│               │         │          └─ top-level domain
│               │         └──────────── domain component
│               └────────────────────── organizational unit
└────────────────────────────────────── user entry
```

Each segment separated by an **unescaped** comma is a **Relative Distinguished Name (RDN)**. An RDN usually has the form `attributeType=value`:

| Component | Example | Meaning |
| --- | --- | --- |
| DN (*Distinguished Name*) | `uid=lan.nguyen,ou=people,dc=example,dc=org` | Full name locating an entry in the directory tree |
| RDN (*Relative Distinguished Name*) | `uid=lan.nguyen` | Name of the entry relative to its parent entry |
| Attribute type | `uid`, `ou`, `dc`, `cn` | Name of the attribute type used for naming |
| Attribute value | `lan.nguyen`, `people`, `example` | Attribute value inside the RDN |
| Base DN | `dc=example,dc=org` | Search root or context commonly configured for a Spring LDAP connection |

The example above has four RDNs. The leftmost RDN is the **target entry's RDN** (`uid=lan.nguyen`), while the part to the right is the parent entry's DN (`ou=people,dc=example,dc=org`). In LDAP, an RDN can contain **multiple attribute–value pairs** joined with `+`, so you cannot assume an RDN always has only one attribute.

**Note:** The `dn: ...` line in LDIF expresses the entry's name; `dn` is not a regular data attribute that can be assigned like `cn` or `mail`.

## 2. Two JNDI Classes: `LdapName` and `Rdn`

Both classes are built into Java SE via the `javax.naming.ldap` package:

| Class | Role | Common API |
| --- | --- | --- |
| `LdapName` | Represents an entire DN of multiple RDNs; implements `javax.naming.Name` | `size()`, `getRdn(int)`, `getRdns()`, `add(...)`, `remove(int)`, `getPrefix(int)`, `startsWith(...)` |
| `Rdn` | Represents **one** RDN, which may contain one or more attribute–value pairs | `getType()`, `getValue()`, `size()`, `toAttributes()`, `escapeValue(...)`, `unescapeValue(...)` |

`LdapName` is mutable after initialization. In contrast, `Rdn` represents an independent name component and provides no API to mutate its attribute/value after creation. Because `LdapName` is mutable, in multi-threaded applications create a name instance per operation or pass a copy when modifying a DN.

### Reading a DN in Java

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class ParseDnExample {
    public static void main(String[] args) throws InvalidNameException {
        LdapName dn = new LdapName(
                "uid=lan.nguyen,ou=people,dc=example,dc=org");

        System.out.println("DN: " + dn);
        System.out.println("RDN count: " + dn.size());

        for (int i = 0; i < dn.size(); i++) {
            Rdn rdn = dn.getRdn(i);
            System.out.printf("RDN[%d] = %s%n", i, rdn);
        }
    }
}
```

Output:

```text
DN: uid=lan.nguyen,ou=people,dc=example,dc=org
RDN count: 4
RDN[0] = dc=org
RDN[1] = dc=example
RDN[2] = ou=people
RDN[3] = uid=lan.nguyen
```

**Most common pitfall:** A DN string is written from **leaf entry to root** (left to right), whereas `getRdn(0)` starts at the **least specific RDN**, meaning the root on the right side of the string. Therefore:

- `dn.getRdn(0)` returns `dc=org`, **not** `uid=lan.nguyen`.
- `dn.getRdn(dn.size() - 1)` returns the leaf entry's RDN: `uid=lan.nguyen`.
- `dn.getRdns()` also returns RDNs from root to leaf, in the same index order.

Do not use `dn.toString().split(",")` to extract components: a comma can appear **inside an escaped value**, rather than acting as a delimiter.

### Getting the Attribute Type and Value from a Single RDN

```java
LdapName dn = new LdapName(
        "uid=lan.nguyen,ou=people,dc=example,dc=org");

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(leaf.getType());  // uid
System.out.println(leaf.getValue()); // lan.nguyen (type Object)
```

`getValue()` returns `Object` because an RDN value can be represented in several forms, such as `String` or `byte[]`. For an RDN containing **one** attribute–value pair, `getType()` and `getValue()` are convenient. For an RDN with multiple pairs, see Section 5 so you do not miss values.

## 3. Building DNs Safely with `Rdn` and `LdapName`

Suppose a display name entered by a user is `Lan, Nguyen`. The comma belongs to the `cn` **value**, not to separating two RDNs.

**Recommended approach:** Create an `Rdn` directly from the attribute type and **raw value**, then add it to `LdapName`:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

String displayName = "Lan, Nguyen"; // raw value entered by user

LdapName dn = new LdapName("ou=people,dc=example,dc=org");
dn.add(new Rdn("cn", displayName));

System.out.println(dn);
// cn=Lan\, Nguyen,ou=people,dc=example,dc=org
```

`Rdn` escapes the comma when serialized to a DN string. Concatenating strings manually like this can cause the DN to be parsed incorrectly or rejected:

```java
// Avoid: input data becomes part of the DN syntax.
String unsafeDn = "cn=" + displayName
        + ",ou=people,dc=example,dc=org";
```

In this example, the comma after `Lan` gets interpreted as an RDN delimiter. Using `new Rdn("cn", displayName)` lets Java encode the value properly for DN context.

### `Rdn.escapeValue(...)` and `Rdn.unescapeValue(...)`

When you need to work with the string representation of an **RDN value**, you can use two static methods:

```java
import javax.naming.ldap.Rdn;

String rawValue = "Lan, Nguyen";

String escapedValue = Rdn.escapeValue(rawValue);
System.out.println(escapedValue); // Lan\, Nguyen

Object decodedValue = Rdn.unescapeValue(escapedValue);
System.out.println(decodedValue); // Lan, Nguyen
```

`escapeValue` takes a **value**, not an entire `cn=...` string or a full DN. Similarly, `unescapeValue` takes an **escaped value portion**, not an entire DN to decode.

If you already use `new Rdn("cn", rawValue)`, **do not escape `rawValue` again** before passing it to the constructor. Double escaping can turn the backslash into literal data and produce the wrong entry name.

Notable special characters in DNs include comma (`,`), plus (`+`), double quote (`"`), backslash (`\`), `<`, `>`, semicolon (`;`), leading `#`, and leading/trailing whitespace in values. To handle them accurately per DN syntax, prefer building `Rdn` from raw values.

## 4. Manipulating DN Structure: Getting the Parent Name, Appending Child Names, and Checking Branches

### Getting the Leaf RDN and Parent DN

In `LdapName`, the element with the highest index is the leaf entry's RDN. The parent DN can be obtained by dropping this element:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
        "uid=lan.nguyen,ou=people,dc=example,dc=org");

Rdn leaf = dn.getRdn(dn.size() - 1);
Name parent = dn.getPrefix(dn.size() - 1);

System.out.println(leaf);   // uid=lan.nguyen
System.out.println(parent); // ou=people,dc=example,dc=org
```

In JNDI's `Name` API, `getPrefix(n)` here takes the **first n RDNs in root-to-leaf order**. Thus, `getPrefix(size - 1)` corresponds to the parent DN. This can feel counterintuitive if you only look at the DN string from left to right.

### Adding a New RDN to a Parent DN

```java
LdapName parent = new LdapName("ou=people,dc=example,dc=org");
parent.add(new Rdn("uid", "minh.tran"));

System.out.println(parent);
// uid=minh.tran,ou=people,dc=example,dc=org
```

`add(...)` mutates the `parent` object itself. If you still need to preserve the old DN, create a new object:

```java
LdapName parent = new LdapName("ou=people,dc=example,dc=org");

LdapName child = new LdapName(parent.toString());
child.add(new Rdn("uid", "minh.tran"));

System.out.println(parent); // ou=people,dc=example,dc=org
System.out.println(child);  // uid=minh.tran,ou=people,dc=example,dc=org
```

### Checking Whether a DN Belongs to a Branch

```java
LdapName dn = new LdapName(
        "uid=lan.nguyen,ou=people,dc=example,dc=org");

LdapName base = new LdapName("dc=example,dc=org");
LdapName otherBase = new LdapName("dc=other,dc=org");

System.out.println(dn.startsWith(base));      // true
System.out.println(dn.startsWith(otherBase)); // false
```

`startsWith(base)` checks the leading components of the **internal RDN sequence in root-to-leaf order**. With `LdapName`, this result means the DN sits in the branch whose textual suffix is `dc=example,dc=org`.

Distinguish **comparing name structure** from **checking access**: `startsWith` does not confirm the entry exists on the server, does not prove the account is allowed to read that branch, and does not replace LDAP ACLs.

## 5. Multi-Attribute RDNs: `cn=Lan Nguyen+uid=lan.nguyen`

In addition to single RDNs, LDAP allows **multi-valued RDNs**. Example:

```text
cn=Lan Nguyen+uid=lan.nguyen,ou=people,dc=example,dc=org
└────────────── same RDN ──────────────┘
```

The `+` sign separates two attribute–value pairs **within the same RDN**; it does not add another level in the directory tree.

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
        "cn=Lan Nguyen+uid=lan.nguyen,ou=people,dc=example,dc=org");

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(dn.size());   // 4 RDNs
System.out.println(leaf.size()); // 2 attribute-value pairs
```

When `leaf.size() > 1`, `getType()` and `getValue()` only give you **one** pair; they are not the API to enumerate all components. Use `Rdn.toAttributes()`:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.Rdn;

Rdn rdn = new Rdn("cn=Lan Nguyen+uid=lan.nguyen");
Attributes attributes = rdn.toAttributes();

NamingEnumeration<? extends Attribute> all = attributes.getAll();
try {
    while (all.hasMore()) {
        Attribute attribute = all.next();
        System.out.println(attribute.getID() + " = " + attribute.get());
    }
} finally {
    all.close();
}
```

The display order of pairs within an RDN can be normalized; application code should not depend on whether `cn` or `uid` appears first in the string. Also distinguish a **multi-attribute RDN** from a **multi-valued attribute** in an entry: those are two different concepts.

## 6. Parsing and Comparing Names: What Java Checks vs. What the Server Checks

`LdapName` and `Rdn` handle DN **syntax and structure**. They do not contact the LDAP server when parsing a name:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

try {
    LdapName parsed = new LdapName(
            "uid=lan.nguyen,ou=people,dc=example,dc=org");
    System.out.println("Syntactically valid DN: " + parsed);
} catch (InvalidNameException ex) {
    System.err.println("Failed to parse DN: " + ex.getMessage());
}
```

Successfully constructing an `LdapName` **only proves the string can be parsed as DN syntax**; it does not guarantee:

- That the entry exists on the server.
- That the attribute types (`uid`, `ou`, `dc`, ...) are allowed at that position by the server's LDAP schema.
- That the RDN matches the entry's actual attributes and values when creating or renaming.
- That the user is authenticated or authorized to read, create, modify, or rename the entry.
- That the LDAP connection uses TLS properly and can reach the server.

Likewise, `LdapName.equals(...)` compares according to the Java class's rules, **not by querying matching rules or alias resolution on the LDAP server**. Avoid comparing DNs with `String.equals(...)` or manually lowercasing the entire string: when structural comparison is needed use `LdapName`, and when verifying actual identity/entries query the server using an appropriate mechanism.

**Do not confuse DN escaping with LDAP filter escaping.** `Rdn` and `LdapName` are for DNs; they are not tools for escaping values in filters like `(uid=...)`. In Spring LDAP, use the library's filter builder for input data in search queries instead of concatenating filter strings.

## 7. Using `LdapNameBuilder` in Spring LDAP

In Spring LDAP, `LdapNameBuilder` provides a way to build a `Name` component by component, which is especially useful when inputs come from a form or service.

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan.nguyen";

Name dn = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", uid)
        .build();

System.out.println(dn);
// uid=lan.nguyen,ou=people,dc=example,dc=org
```

The calls `add("ou", ...)` and `add("uid", ...)` append RDNs toward the leaf side of the existing DN; the builder handles RDN syntax for the supplied value. Therefore, pass the **raw value** of `uid` to `add` without pre-escaping it.

### Relative DNs When `ContextSource` Already Has a Base DN

Suppose `ContextSource` is configured with base DN `dc=example,dc=org`. In this case, `LdapTemplate` operations typically accept a **DN relative to the base**:

```text
Base DN in ContextSource:     dc=example,dc=org
DN passed to LdapTemplate:    uid=lan.nguyen,ou=people
Full DN on server:            uid=lan.nguyen,ou=people,dc=example,dc=org
```

Example service adding an `inetOrgPerson` entry:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryPersonService {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(String uid, String cn, String sn) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(relativeDn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });

        // Attribute in the RDN and MUST attributes of the schema.
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", cn);
        entry.setAttributeValue("sn", sn);

        ldapTemplate.bind(entry);
    }

    public DirContextOperations findPerson(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookupContext(relativeDn);
    }
}
```

The code assumes that:

1. An `LdapTemplate` is properly configured with a `ContextSource` and base DN `dc=example,dc=org`.
2. The parent entry `ou=people,dc=example,dc=org` already exists and the connecting account has permission to create/read entries.
3. The server supports the declared object classes, the entry provides all required attributes (typically `cn` and `sn`), and values conform to the schema.
4. The connection to the directory is appropriately secured, e.g., LDAPS or StartTLS with certificate verification.

If the base DN is already set in `ContextSource` and you still include `dc=example,dc=org` in `relativeDn`, some operations will target the wrong DN because the base gets duplicated. Be clear about whether a value passed to an API is a **relative** DN or a **full** DN, based on your configuration and the API's documentation.

### Using `Name` When Renaming an Entry

`LdapTemplate` also accepts `Name` objects when renaming:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.nguyen")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.tran")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

This snippet assumes `ldapTemplate` is available in the service and both DNs are relative to the same base. Renaming requires appropriate permissions; servers may also enforce specific rules around RDNs, naming attributes, and moving entries across the tree.

### Searching by Attribute Requires a Filter, Not Guessing a DN When the Name Is Unknown

If you only know `uid` and do not know the entry's DN (users may live under multiple `ou` branches), you should **search** rather than assume a DN:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

String uid = "lan.nguyen"; // value supplied externally

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(uid);
```

Then pass `query` to an `ldapTemplate.search(...)` method matching the desired result type. `LdapQueryBuilder` builds an LDAP filter condition in a search context. `Rdn.escapeValue(uid)` is **not** how you prepare a value for a filter: filter syntax and DN syntax have different escaping rules.

## 8. Common Errors and How to Handle Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `getRdn(0)` returns `dc=org` instead of `uid=...` | Confusing JNDI RDN order with string reading order | Use `getRdn(size - 1)` to get the leaf RDN |
| `cn=Lan, Nguyen` gets split into two RDNs | Concatenating DN strings from raw data containing commas | Use `new Rdn("cn", rawValue)` or `LdapNameBuilder.add(...)` |
| DN has extra `\` characters or entry is not found | Escaping the value twice | Pass the **raw value** to the `Rdn` constructor / builder |
| Reading an RDN with `+` drops an attribute | Using `getType()`/`getValue()` as if the RDN had only one pair | Check `size()` and use `toAttributes()` |
| `LdapTemplate` accesses the wrong location | Duplicating the base DN already configured in `ContextSource` | Use a relative name matching the base |
| Parsing the DN succeeds but bind fails | Schema error, parent entry does not exist, or insufficient permissions | Check `objectClass`, `MUST` attributes, ACLs, and LDAP server errors |
| Filter value is misinterpreted | Using RDN escaping for an LDAP filter | Use `LdapQueryBuilder` / appropriate filter-building tools |
| Java throws `InvalidNameException` | DN string has unescaped special characters or invalid RDN syntax | Use `Rdn` to build DNs; catch and handle errors when parsing external strings |

When logging, you may record the operation type, relative location, and error code to assist troubleshooting, but avoid logging sensitive values such as passwords or DNs containing unnecessary personal information. In addition, connection, authentication, and authorization errors cannot be resolved solely by changing `LdapName`.

## 9. Practice: Inspecting How Java Represents Names

The following Java code requires no LDAP server connection; it uses only JNDI in Java SE to inspect RDN syntax and ordering.

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class LdapNamePractice {
    public static void main(String[] args) throws Exception {
        String userInput = "Lan, Nguyen";

        // 1. Create a name from a value containing a comma.
        LdapName dn = new LdapName("ou=people,dc=example,dc=org");
        dn.add(new Rdn("cn", userInput));

        // 2. Print the name and component count.
        System.out.println(dn);
        System.out.println("RDN count = " + dn.size());

        // 3. Read the leaf RDN and extract the parent DN.
        Rdn leaf = dn.getRdn(dn.size() - 1);
        Name parent = dn.getPrefix(dn.size() - 1);
        System.out.println("Leaf attribute = " + leaf.getType());
        System.out.println("Leaf value = " + leaf.getValue());
        System.out.println("Parent = " + parent);

        // 4. Check branch membership.
        System.out.println("Under example.org = " + dn.startsWith(
                new LdapName("dc=example,dc=org")));
    }
}
```

Things to observe:

- The comma in `Lan, Nguyen` is escaped in the printed DN string, yet `leaf.getValue()` still returns the original value.
- `dn.size()` is `4`, because a comma inside data does not create an extra RDN.
- The parent DN is `ou=people,dc=example,dc=org`.
- `startsWith` with `dc=example,dc=org` returns `true` according to JNDI's RDN order.

If you want to try a multi-attribute RDN case, replace the RDN-adding statement with:

```java
dn.add(new Rdn("cn=Lan Nguyen+uid=lan.nguyen"));
```

Then `dn.size()` remains `4`, while `leaf.size()` becomes `2`. Use `toAttributes()` to list both components.

## 10. Self-Check Questions

**Question 1.** Given `cn=Hoa,ou=engineering,dc=example,dc=org`, what do `getRdn(0)` and `getRdn(3)` return?

**Answer:** `getRdn(0)` is `dc=org`; `getRdn(3)` is `cn=Hoa`. JNDI indexes from root to leaf.

**Question 2.** A user enters `Mai+Lan` as a `cn` value. Why should you not write `"cn=" + input + ",ou=people,..."`?

**Answer:** `+` is a syntax character used to separate pairs inside one RDN. Direct concatenation can cause the string to parse incorrectly. Create `new Rdn("cn", input)` or use a builder with the raw value so it is escaped properly.

**Question 3.** How many RDNs are in the DN `cn=An+uid=an,ou=people,dc=example,dc=org`?

**Answer:** Four RDNs. `cn=An+uid=an` is **one** RDN with two attribute–value pairs.

**Question 4.** `new LdapName("uid=an,ou=people,dc=example,dc=org")` succeeds. Does that prove the entry exists?

**Answer:** No. The class only parses DN syntax; to check whether the entry exists, you must query the LDAP server using an account with appropriate permissions.

**Question 5.** `ContextSource` has base `dc=example,dc=org`. To look up `uid=an,ou=people,dc=example,dc=org` with `LdapTemplate`, which DN should you pass?

**Answer:** In the typical configuration with a base set, pass the relative DN `uid=an,ou=people`.

## Key Takeaways

**`LdapName` represents the full DN, while `Rdn` represents each naming component.** LDAP strings are written from leaf to root, whereas `getRdn(0)` in Java is the root RDN. For input values with special characters, build RDNs from **raw values** instead of concatenating DN strings. When using Spring LDAP, `LdapNameBuilder` helps construct `Name` objects component by component; always align them with `ContextSource`'s base DN and the LDAP server's schema and access rules.
