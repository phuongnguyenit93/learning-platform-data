# DNs with Multi-Valued RDNs When Renaming and Moving in Spring LDAP

In LDAP, every entry is located by a **Distinguished Name (DN)**. A DN is composed of **Relative Distinguished Names (RDNs)** ordered from the specific entry up to its ancestor levels. Most introductory examples use RDNs with a single attribute–value pair, such as **uid=an**; however, LDAP also supports **multi-valued RDNs**: a single RDN containing **two or more attribute–value pairs** that together identify an entry.

This directly affects **rename** (changing the RDN) and **move** (changing the parent entry) operations in Spring LDAP. If a **+** sign is mistakenly parsed as a **,** sign, the application may point to a completely different DN; if only one attribute is modified while the rest of the RDN is omitted, the rename operation may fail or unintentionally change the entry's identity.

This lesson belongs to the **Rename and Move** chapter of the **SPRING_LDAP** module. We will use LDAP DN rules, JNDI's **javax.naming.ldap.LdapName/Rdn** classes, and Spring LDAP's **LdapTemplate.rename(...)** operation to create, read, rename, and move entries with multi-valued RDNs in a controlled manner.

## 1. Reading DN Structure: Commas vs. Plus Signs

Consider the DN:

~~~text
cn=An Nguyen+uid=an,ou=people,dc=example,dc=org
~~~

The DN above has **four RDNs**, not five:

| Position | RDN | Number of Attribute-Value Assertions (AVAs) |
| --- | --- | --- |
| Target entry | **cn=An Nguyen+uid=an** | 2: **cn=An Nguyen**, **uid=an** |
| Parent entry | **ou=people** | 1 |
| Domain level | **dc=example** | 1 |
| Domain level | **dc=org** | 1 |

An **AVA (Attribute Value Assertion)** here is a single attribute name and value pair inside an RDN. The **+** sign separates AVAs **within the same RDN**; the **,** sign separates **different RDNs**.

~~~text
DN
├─ RDN 1: cn=An Nguyen + uid=an       (multi-valued RDN)
├─ RDN 2: ou=people                   (single-valued RDN)
├─ RDN 3: dc=example
└─ RDN 4: dc=org
~~~

**cn=An Nguyen+uid=an** and **uid=an+cn=An Nguyen** represent the same set of AVAs within one RDN. Under multi-valued RDN rules, **the ordering of AVAs does not produce two different RDNs**. Conversely:

~~~text
cn=An Nguyen+uid=an,ou=people,dc=example,dc=org
uid=an,cn=An Nguyen,ou=people,dc=example,dc=org
~~~

are **two structurally different DNs**: the first line has one RDN with two AVAs at the leaf position; the second line has **two consecutive single-AVA RDNs**. Therefore, never replace a plus sign with a comma to "split it for readability."

> A multi-valued RDN **is not the same** as a multi-valued attribute. An RDN can combine **cn** and **uid** even when each attribute in the entry has only one value. Conversely, the **memberOf** attribute may hold many values without appearing in the RDN.

## 2. Values Containing a Plus Sign Do Not Automatically Create a Multi-Valued RDN

When a display name literally contains a **+** character, that character is **data** and must be escaped in the DN string according to RFC 4514 rules.

| DN String | Meaning |
| --- | --- |
| <code>cn=An+uid=an,ou=people</code> | Leaf has **2 AVAs**: cn=An and uid=an. |
| <code>cn=An\+Binh,ou=people</code> | Leaf has **1 AVA**: cn has the value **An+Binh**. |
| <code>cn=An\+Binh+uid=an,ou=people</code> | Leaf has **2 AVAs**; the **cn** value contains a literal plus sign. |
| <code>cn=An\, Binh+uid=an,ou=people</code> | Leaf has **2 AVAs**; the **cn** value contains a literal comma. |

Besides plus signs and commas, DN syntax defines escaping rules for equals signs, backslashes, double quotes, leading/trailing spaces, and certain special characters. **Do not write custom string replacements** like <code>replace("+", "\+")</code>: a plus sign might be a valid delimiter or literal data, and other characters also need handling.

The safe approach is to construct the RDN from raw values using **Rdn**, letting the library produce syntactically valid DN strings. Also avoid comparing two DNs by raw string equality because AVA ordering and escape formatting can differ even when structures are equivalent.

## 3. Using JNDI to Parse Multi-Valued RDNs

**LdapName** represents a DN as a structured sequence of RDNs; **Rdn** represents a single RDN consisting of one or more AVAs. Example:

~~~java
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName dn = new LdapName(
        "cn=An Nguyen+uid=an,ou=people,dc=example,dc=org");

System.out.println(dn.size());              // 4 RDNs

// LdapName index starts from the least specific RDN (on the right).
Rdn leaf = dn.getRdn(dn.size() - 1);
System.out.println(leaf.size());             // 2 AVAs

Attributes namingAttrs = leaf.toAttributes();
System.out.println(namingAttrs.get("cn").get());  // An Nguyen
System.out.println(namingAttrs.get("uid").get()); // an

LdapName equivalent = new LdapName(
        "uid=an+cn=An Nguyen,ou=people,dc=example,dc=org");
System.out.println(dn.equals(equivalent));   // true
~~~

**API note:** In JNDI, the method to retrieve **all AVAs** from an **Rdn** is **toAttributes()**. **Rdn.getType()** and **Rdn.getValue()** are better suited for single-AVA RDNs; for multi-AVA RDNs, they do not represent the entire RDN. Always read **toAttributes()** when you need to inspect every component.

Comparing with **LdapName.equals(...)** handles differences in DN representation better than string comparison. However, Java-side comparison algorithms must not be treated as a full replacement for the LDAP server's **matching rules** and identity normalization rules. When designing authorization logic, verify the actual entry identity and its relationship to the base DN instead of relying solely on a client-supplied string.

### Constructing a Multi-Valued RDN Correctly

With **Rdn(Attributes)**, we can create a single RDN containing two AVAs without concatenating plus signs:

~~~java
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

String uid = "an";
String cn = "An + Binh, Engineering";

BasicAttributes naming = new BasicAttributes(true);
naming.put("uid", uid);
naming.put("cn", cn);

Rdn leaf = new Rdn(naming); // One RDN containing both uid and cn.
LdapName dn = new LdapName("ou=people,dc=example,dc=org");
dn.add(leaf);               // Append RDN at the leaf position.

System.out.println(dn);
// cn values containing '+' and ',' will be escaped in the DN representation.
// Independent of the display order of uid and cn.
~~~

Distinguish this clearly from:

~~~java
// NOTE: This creates TWO single-AVA RDNs, not one multi-valued RDN.
// LdapNameBuilder.add(...) appends one RDN level per call.
// LdapNameBuilder.newInstance()
//     .add("ou", "people")
//     .add("cn", cn)
//     .add("uid", uid)
//     .build();
~~~

When an RDN with multiple AVAs is needed, proactively construct **one Rdn** and append it at the leaf position. In Spring LDAP, DNs passed to **LdapTemplate** are typically **DNs relative to the base** configured in **ContextSource**; avoid duplicating **dc=example,dc=org** if ContextSource already uses that base.

## 4. Which RDN Do Rename and Move Affect?

LDAP supports changing a DN through **Modify DN** (often called ModDN/ModifyRDN). Conceptually:

- **Rename:** replaces the **leaf RDN** while keeping the parent DN unchanged.
- **Move:** changes the **parent DN** of the entry, potentially keeping the leaf RDN unchanged.
- **Rename + move:** changes both the leaf RDN and the parent DN in one request when the LDAP server supports it.

Examples with an entry having a multi-valued RDN:

| Scenario | Old DN (relative to base) | New DN |
| --- | --- | --- |
| Change cn value | <code>cn=An Nguyen+uid=an,ou=people</code> | <code>cn=An N.+uid=an,ou=people</code> |
| Move to another OU | <code>cn=An Nguyen+uid=an,ou=people</code> | <code>cn=An Nguyen+uid=an,ou=alumni</code> |
| Change cn and move OU | <code>cn=An Nguyen+uid=an,ou=people</code> | <code>cn=An N.+uid=an,ou=alumni</code> |

In the first row, **uid=an** remains part of the new RDN. If you send only **cn=An N.** as the new RDN, you have requested replacing a compound RDN with a single-valued RDN; that changes the identity rather than merely editing the cn value.

~~~mermaid
flowchart TB
    root["dc=example,dc=org"]
    people["ou=people"]
    alumni["ou=alumni"]
    old["cn=An Nguyen+uid=an"]
    moved["cn=An Nguyen+uid=an"]
    root --> people
    root --> alumni
    people --> old
    alumni --> moved
    old -.->|"Move: preserve both AVAs of the RDN"| moved
~~~

**Accompanying conditions:** the new target entry must not already exist, the new parent entry must already exist, the schema must accept the new RDN, the LDAP account must have rename/move permissions, and the server must permit the operation within the involved scope. Moving across partition/naming context boundaries or multiple directory servers may be rejected; **LdapTemplate.rename(...)** does not copy and delete on behalf of the LDAP server.

## 5. Spring LDAP Example: Renaming and Moving OUs

Assume the application has an **LdapTemplate** bean and a **ContextSource** configured with base DN **dc=example,dc=org**. Both **ou=people** and **ou=alumni** exist, and entries use **cn** and **uid** as the RDN under the current schema.

~~~java
import javax.naming.Name;
import javax.naming.InvalidNameException;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonDnService {
    private final LdapTemplate ldapTemplate;

    public PersonDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Build DN RELATIVE to the ContextSource base.
    private static Name personDn(String ou, String uid, String cn)
            throws InvalidNameException {
        // OU is restricted to allowed business values.
        if (!"people".equals(ou) && !"alumni".equals(ou)) {
            throw new IllegalArgumentException("OU is not allowed");
        }
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")
                || cn == null || cn.isBlank()) {
            throw new IllegalArgumentException("Invalid uid/cn");
        }

        BasicAttributes naming = new BasicAttributes(true);
        naming.put("cn", cn);
        naming.put("uid", uid);

        LdapName dn = new LdapName("ou=" + ou);
        dn.add(new Rdn(naming));
        return dn;
    }

    public void renameDisplayName(
            String uid, String currentCn, String newCn)
            throws InvalidNameException {
        Name oldDn = personDn("people", uid, currentCn);
        Name newDn = personDn("people", uid, newCn);
        ldapTemplate.rename(oldDn, newDn);
    }

    public void moveToAlumni(String uid, String cn)
            throws InvalidNameException {
        Name oldDn = personDn("people", uid, cn);
        Name newDn = personDn("alumni", uid, cn);
        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

In the example above:

1. **personDn(...)** builds a single **Rdn** containing both **cn** and **uid**; **uid** is validated by the sample rule, while **cn** can contain commas or plus signs without manual string concatenation.
2. **renameDisplayName(...)** changes only the **cn** AVA in the leaf RDN, preserving the **uid** AVA under the same **ou=people** parent.
3. **moveToAlumni(...)** keeps the leaf RDN intact and changes the parent from **ou=people** to **ou=alumni**.
4. **ldapTemplate.rename(oldDn, newDn)** sends the DN change request over the LDAP connection. This is **not** an arbitrary attribute update command; if other attributes need editing, plan that operation separately.

**Limitation of this example:** The signature accepts **currentCn** from the client to construct the old target DN. In a real application, **look up by a durable ID** or fetch the current DN from the directory, verify the right entry and access permissions, and only then change the DN. Finding the current DN and renaming are two operations that can be interleaved by another change; if protection against concurrent writes is needed, use a concurrency strategy supported by the server and supported request controls.

## 6. How Does Rename Affect Attributes Inside the Entry?

LDAP requires the values forming the RDN to match attributes in the entry. When changing the RDN, the server may need to **add values from the new RDN** and **keep or remove values from the old RDN** according to the **deleteOldRDN** parameter of Modify DN.

Example change:

~~~text
Old RDN: cn=An Nguyen+uid=an
New RDN: cn=An N.+uid=an
~~~

| deleteOldRDN setting | Effect on old AVAs |
| --- | --- |
| **true** | The server is requested to delete old RDN values no longer used in the new RDN per LDAP rules; e.g., **cn=An Nguyen** may be removed from **cn**. **uid=an** remains a component of the new RDN. |
| **false** | Retains old RDN values when possible; e.g., **cn** may contain both **An Nguyen** and **An N.** if the schema permits multi-valued attributes. |

This rule **does not mean** the entire **cn** attribute is deleted and recreated. The server enforces schema limits (such as single-valued/multi-valued and mandatory attributes). If **cn** is a mandatory attribute, deleting the old value must still leave a valid value per schema. Never guess the outcome of a rename when an entry already holds multiple values for the same attribute.

In the JNDI LDAP provider, **deleteOldRDN** handling relates to the **java.naming.ldap.deleteRDN** environment property; its default is typically **true**. **LdapTemplate.rename(...)** does not expose a **deleteOldRDN** parameter directly, so the application must verify **ContextSource/provider** configuration, server capabilities, and actual behavior in the deployment environment. Do not mutate environment properties of a shared connection across requests if doing so could cause unpredictable behavior.

After renaming/moving, **re-read the entry at the new DN** and confirm:

- The old DN no longer points to that entry, and the new DN points to the intended entry.
- The AVAs in the new RDN have corresponding values on the entry.
- Non-RDN attributes remain intact as expected.
- Attributes used in the old RDN were kept or removed according to configured policy.

If the business requirement only wants to modify **cn** **without changing the DN**, consider designing entries with a stable RDN such as **uid=an** from the start, then updating **cn** with **modifyAttributes(...)**. For an entry whose multi-valued RDN includes **cn**, editing only the **cn** attribute while ignoring the RDN can cause schema errors or leave the DN and data inconsistent.

## 7. Specific Risks of Multi-Valued RDNs

### Identity and References After Changing DN

Some systems store DNs as references, such as group **member** attributes, authorization rules, or records in external applications. After a rename/move, the old DN may no longer be reachable, while those references are not guaranteed to update automatically. Some directory servers support referential integrity mechanisms, but **never assume** every server or integrated application behaves that way.

Whenever possible, store an **immutable ID** separate from the DN for long-lived business use; re-verify groups, integrations, and caches after changing a DN. Within an LDAP directory, **entryUUID** or an equivalent internal identifier attribute can be useful if supported by the server and preserved stably across the type of move being used.

### Write Contention and Uncertain Error Outcomes

Two clients may concurrently change the leaf RDN to different values. If the first client succeeds, the second client may fail to find the original **oldDn** or collide with an existing entry at **newDn**. An error code alone does not reveal which prior request succeeded when a client encounters a timeout.

A practical policy:

1. Verify the caller has permission to change the DN and the target OU falls within an allowed scope.
2. Read the current DN and **immutable ID**; validate RDN attributes, schema, new parent, and business rules.
3. If state must be verified **at write time**, use a concurrency mechanism supported by the LDAP server; a **lookup** before **rename** does not guarantee atomicity across both calls.
4. Send **ldapTemplate.rename(...)** and handle errors by category.
5. If the response is lost, **do not automatically create a new entry**: search/reconcile by immutable ID at both the old DN and new DN, confirm the result, and only then retry.

| Scenario | Appropriate action |
| --- | --- |
| **noSuchObject (32)** | Check source entry and target parent; determine whether someone already moved it earlier. |
| **entryAlreadyExists (68)** | Check target DN; never overwrite or delete the target entry to "make room." |
| **namingViolation (64)** or **objectClassViolation (65)** | Review schema, new RDN, mandatory attributes, and server naming rules. |
| **insufficientAccessRights (50)** | Check rename/move permissions of the LDAP account and business permissions. |
| **affectsMultipleDSAs (71)** or partition limits | Inspect naming context/server boundaries and move support. |
| Timeout/connection drop | Record **UNKNOWN**; reconcile using consistent identifiers before retrying. |

For entries with child entries, some directories allow changing the DN of an entire subtree, while other servers or conditions may reject it. Verify specific limits, tree size, ACLs, and impact on child DNs before moving an OU or container entry. Never infer that a single **rename** call always moves an entire tree successfully.

### Security When Operating on DNs

Use **LDAPS or StartTLS** when the environment requires channel protection; apply least privilege at both source and target branches. Never concatenate client-supplied values directly into a DN or LDAP filter. **Rdn** encodes values for DN syntax, but it **does not replace** authorization checks, OU restrictions, or escaping when the same data is placed into an **LDAP filter** (filters have different escaping rules than DNs).

## 8. Recommended Test Cases

| Case | Expected outcome |
| --- | --- |
| Parse **cn=An Nguyen+uid=an,ou=people** | Leaf RDN has exactly **2 AVAs**, not split into two levels. |
| Reverse AVA order within the same RDN | **LdapName.equals(...)** recognizes equivalent DNs under JNDI syntax. |
| **cn** value containing **+**, **,** | Construct DN using **Rdn** and read back the exact original value. |
| Multiple **LdapNameBuilder.add(...)** calls | Recognized as separate RDNs, not mistaken for a multi-valued RDN. |
| Rename from **cn=A+uid=u** to **cn=B+uid=u** | Succeeds, with **uid=u** remaining in the leaf RDN. |
| Move same RDN from **ou=people** to **ou=alumni** | Entry resides at the new DN with the same business identity and no unintended duplicates. |
| Verify **deleteOldRDN** | Naming attribute values are kept/removed per policy and schema. |
| Target DN already exists or target OU missing | Appropriate error returned; data is not overwritten. |
| Insufficient permissions or restricted cross-boundary move | Operation rejected; application reports the accurate cause. |
| Connection dropped after server completed rename | Reconciliation via immutable ID determines final state before retrying. |
| Entry whose DN is referenced by other systems | Affected references are detected and handled after rename/move. |

Test these cases against an LDAP test server whose schema, ACLs, and **Modify DN** capabilities match production closely. Unit tests for **Rdn/LdapName** verify syntax and DN structure; integration tests against a real server verify access permissions, **deleteOldRDN** rules, move errors, and attribute value retention.

## Key Takeaways

A **multi-valued RDN** is **a single RDN containing multiple AVAs**, joined by **+**; it is completely different from multiple RDNs joined by commas. When renaming or moving entries in Spring LDAP, construct and compare DNs using **LdapName/Rdn**, preserve all AVAs required in the new RDN, understand the **deleteOldRDN** policy, verify the LDAP server's schema and permissions, and inspect references afterward. A change to **cn** is merely an attribute update only when **cn** does not participate in the DN; when **cn** is part of the RDN, plan a rename or adjust the naming model to avoid unintended identity changes.
