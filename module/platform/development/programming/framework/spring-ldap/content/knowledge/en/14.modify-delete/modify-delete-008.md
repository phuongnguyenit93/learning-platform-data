# Re-Reading Entries After Changes for Verification in Spring LDAP

In Spring LDAP, an update call such as `LdapTemplate.modifyAttributes(...)` or a delete call such as `LdapTemplate.unbind(...)` normally returns `void`. If the call does not throw an exception, the application knows that **the server processed the request successfully at the protocol level**. However, business requirements sometimes demand proving that the **entry state actually read back** matches the desired state: the new email is present, the old phone number was replaced, the attribute is gone, or the DN was deleted.

The **read-after-write verification** technique addresses that requirement: immediately after a write operation, read the entry back by DN, fetch the exact relevant attributes, compare the result against the target condition, and handle any discrepancy.

This is a useful extra verification step when building directory administration features, HR profile synchronization, or LDAP tests. It **does not replace** write error handling, concurrency control, or replication consistency guarantees across LDAP server replicas.

## 1. Defining What Needs Verification

Suppose the application manages this entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: An Nguyen
sn: Nguyen
uid: an
mail: an.work@example.org
mail: an.personal@example.org
telephoneNumber: +84-28-1111
description: Active
~~~

Depending on the operation, the verification condition differs:

| Operation Executed | Read-Back Condition to Check | What Not to Conclude from the Result Alone |
| --- | --- | --- |
| `ADD_ATTRIBUTE` adding email | `mail` set contains the newly added email | Having that email does not prove the current call alone created it |
| `REPLACE_ATTRIBUTE` replacing phone numbers | `telephoneNumber` set **equals** the desired set | Checking only `contains` misses old numbers still remaining |
| `REMOVE_ATTRIBUTE` removing one email | `mail` set **does not contain** the removed email; optionally check other emails remain | Absence of one value does not mean the entire attribute was deleted |
| `REMOVE_ATTRIBUTE` removing all of `description` | `description` attribute is not returned in an appropriate read | Not being returned could also be due to read permissions or requested attribute list |
| `unbind` deleting entry | Direct `lookup` **on that exact DN** receives entry-not-found error | Network, permission, or referral errors do not prove the entry was deleted |
| `rename` changing DN | New DN exists, old DN does not; optionally verify immutable identifier | Seeing the new DN exist alone does not confirm it is the exact entry just moved |

For multi-valued attributes, LDAP does not guarantee value order; compare as sets rather than array indices. For single-valued attributes, compare values according to schema rules. Additionally, LDAP uses different **matching rules** (for example, case-insensitive matching), so Java string comparisons should align with each attribute's data type.

## 2. Proper Read-After-Write Flow

~~~mermaid
flowchart TD
    A["Prepare DN and desired state"] --> B["Execute write operation against LDAP"]
    B --> C{"Did write throw an error?"}
    C -->|Yes| D["Classify write error; do not conclude success"]
    C -->|No| E["Lookup DN and attributes to verify"]
    E --> F{"Did read succeed?"}
    F -->|No| G["Distinguish absent entry from connection, permission, or referral errors"]
    F -->|Yes| H["Compare actual values against desired condition"]
    H --> I{"Match?"}
    I -->|Yes| J["Observed state is verified"]
    I -->|No| K["Log mismatch; investigate replication or concurrent writes"]
~~~

The practical workflow consists of these steps:

1. **Retain the written DN.** If `ContextSource` configures base DN `dc=example,dc=org`, use the relative DN `uid=an,ou=people` for both write and read steps. Do not prepend the base DN twice.
2. **Define criteria before writing.** For REPLACE, store the **complete desired value set**; for REMOVE, specify whether a particular value must be absent or the entire attribute must disappear.
3. **Write and check for exceptions.** If the write fails, handle that failure first; never read back and assume the write succeeded.
4. **Read the same entry via `lookup`.** Request only the attributes needed for verification instead of loading the entire entry, especially if the entry holds sensitive attributes.
5. **Compare by attribute type.** Account for single-valued vs. multi-valued attributes, potentially absent values, normalization rules, and concurrent updates.
6. **Report two separate states.** "Write succeeded" and "Read-back values matched" are two distinct observations. If verification fails, the write **is not automatically rolled back**.

## 3. Reading Exact Attributes with LdapTemplate.lookup

`LdapTemplate` provides suitable overloads:

~~~java
<T> T lookup(Name dn, String[] attributes, AttributesMapper<T> mapper);
<T> T lookup(Name dn, String[] attributes, ContextMapper<T> mapper);
~~~

The `attributes` parameter limits which attribute names are returned. `AttributesMapper` receives `javax.naming.directory.Attributes`, while `ContextMapper` typically works with `DirContextAdapter`. When you only need values for comparison, `AttributesMapper` keeps code concise and tightly controls what data is read.

Example reading the `mail` set with `AttributesMapper`:

~~~java
import java.util.HashSet;
import java.util.Set;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class MailReader {

    private final LdapTemplate ldapTemplate;

    public MailReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Set<String> readMail(Name dn) {
        return ldapTemplate.lookup(
            dn,
            new String[] {"mail"},
            (AttributesMapper<Set<String>>) attributes -> {
                Attribute mail = attributes.get("mail");
                if (mail == null) {
                    return Set.of();
                }

                Set<String> result = new HashSet<>();
                for (int i = 0; i < mail.size(); i++) {
                    result.add((String) mail.get(i));
                }
                return Set.copyOf(result);
            }
        );
    }
}
~~~

The code above assumes `mail`'s schema returns `String` values. For binary attributes, JNDI can return `byte[]`; in that case, use an appropriate binary comparison instead of casting to strings.

When `mail` is absent from the response, the example represents the result as an empty set. **That only indicates the attribute was not returned in this lookup**; to interpret it as meaning the attribute disappeared, you must also ensure the attribute name was requested properly, the account has read permissions, and the server is reading from the expected node.

## 4. Complete Example: Modify Then Verify

The following service demonstrates verifying the three modification types and entry deletion. To keep focus on verification, the example uses `ModificationItem` directly. It assumes `ContextSource` uses base DN `dc=example,dc=org`, users have relative DN `uid=<uid>,ou=people`, and the bind account has sufficient read/write permissions on the checked attributes.

~~~java
import java.util.Collection;
import java.util.HashSet;
import java.util.Set;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class VerifiedDirectoryUpdates {

    private final LdapTemplate ldapTemplate;

    public VerifiedDirectoryUpdates(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // ADD: after writing, the new email must be in the mail set.
    public boolean addEmailAndVerify(String uid, String email) {
        Name dn = userDn(uid);
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("mail", required(email, "email"))
            )
        });
        return readMail(dn).contains(email);
    }

    // REPLACE: after writing, the mail set must equal the exact expected set.
    public boolean replaceEmailsAndVerify(
            String uid, Collection<String> newEmails) {
        if (newEmails == null || newEmails.isEmpty()) {
            throw new IllegalArgumentException("At least one email is required");
        }

        Set<String> expected = new HashSet<>();
        for (String email : newEmails) {
            expected.add(required(email, "email"));
        }

        Attribute replacement = new BasicAttribute("mail");
        for (String email : expected) {
            replacement.add(email);
        }

        Name dn = userDn(uid);
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(DirContext.REPLACE_ATTRIBUTE, replacement)
        });
        return readMail(dn).equals(expected);
    }

    // REMOVE one value: that email must be absent after writing.
    public boolean removeEmailAndVerify(String uid, String email) {
        Name dn = userDn(uid);
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("mail", required(email, "email"))
            )
        });
        return !readMail(dn).contains(email);
    }

    // REMOVE entire attribute: description is no longer in the read result.
    public boolean removeDescriptionAndVerify(String uid) {
        Name dn = userDn(uid);
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("description")
            )
        });
        return ldapTemplate.lookup(
            dn,
            new String[] {"description"},
            (AttributesMapper<Boolean>) attributes ->
                attributes.get("description") == null
        );
    }

    // DELETE entry: looking up the exact DN must throw NameNotFoundException.
    public boolean deleteAndVerify(String uid) {
        Name dn = userDn(uid);
        ldapTemplate.unbind(dn);
        try {
            ldapTemplate.lookup(
                dn,
                new String[] {"objectClass"},
                (AttributesMapper<Boolean>) attributes -> true
            );
            return false; // Entry was still present on this read.
        } catch (NameNotFoundException notFound) {
            return true;  // DN did not exist on this read.
        }
    }

    private Set<String> readMail(Name dn) {
        return ldapTemplate.lookup(
            dn,
            new String[] {"mail"},
            (AttributesMapper<Set<String>>) attributes -> {
                Attribute attribute = attributes.get("mail");
                if (attribute == null) {
                    return Set.of();
                }
                Set<String> result = new HashSet<>();
                for (int i = 0; i < attribute.size(); i++) {
                    result.add((String) attribute.get(i));
                }
                return Set.copyOf(result);
            }
        );
    }

    private static Name userDn(String uid) {
        return LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", required(uid, "uid"))
            .build();
    }

    private static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }
}
~~~

Usage:

~~~java
boolean added = verifiedDirectoryUpdates.addEmailAndVerify(
    "an", "an.new@example.org"
);

boolean replaced = verifiedDirectoryUpdates.replaceEmailsAndVerify(
    "an",
    java.util.List.of("an.work@example.org", "an.team@example.org")
);

boolean removed = verifiedDirectoryUpdates.removeEmailAndVerify(
    "an", "an.team@example.org"
);

boolean descriptionGone =
    verifiedDirectoryUpdates.removeDescriptionAndVerify("an");
~~~

Each method returns `true` only when the result read from LDAP satisfies the corresponding condition. The method can **throw an exception** if either the write or the read fails; returning `false` indicates the write did not error, yet the read result **did not match the condition**.

For example, `deleteAndVerify` can be called on a **test entry**. Never call an entry deletion method on a real entry just to test; there must be an actual deletion request. Additionally, do not interpret a `NameNotFoundException` from `unbind` as confirmation of successful deletion: that error occurs **during the write** and may indicate the entry never existed. In the example, only `NameNotFoundException` from the **lookup step after unbind has completed** is treated as observing an absent entry.

**Example limitation:** `Set<String>.equals` requires exact string matches. For attributes with case-insensitive matching rules or server-side value normalization, production code must define comparison according to schema and business requirements. Moreover, `Set` only fits unordered multi-valued attributes; LDAP multi-valued attributes have no guaranteed order.

## 5. Also Checking Unchanged State

If the requirement is "add a new email and **keep all old emails**", checking only whether the new email exists is insufficient. Read **before writing** to establish a baseline:

~~~java
Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "an")
    .build();

Set<String> before = mailReader.readMail(dn);

ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("mail", "an.new@example.org")
    )
});

Set<String> after = mailReader.readMail(dn);

Set<String> expected = new java.util.HashSet<>(before);
expected.add("an.new@example.org");

boolean preservedOldAndAddedNew = after.equals(expected);
~~~

This check is stronger than `after.contains("an.new@example.org")` because it also detects unexpected loss or addition of other emails. Similarly:

- **REMOVE one value:** expect `after = before - {removed value}`, if business rules require remaining values to stay intact.
- **REPLACE:** expect `after = full new value set`, never comparing elements by index.
- **Updating a single-valued attribute:** verify the new value and, if needed, confirm the old value is gone.

However, **read-then-write-then-read is not an atomic transaction**. Another process can modify the entry between calls. When overwrite protection is required, use concurrency control supported by your LDAP system (such as RFC 4528 Assertion Control, subject to server and client support), or synchronize write flows in the application.

## 6. Verifying Entry Deletion and DN Rename

### 6.1. Deleting an Entry: Distinguishing Three Outcomes

After `unbind(dn)`, a lookup can:

| Lookup Outcome | Appropriate Interpretation |
| --- | --- |
| Returns the entry | DN is still visible at this read endpoint; delete verification **failed** |
| Throws `org.springframework.ldap.NameNotFoundException` | DN is no longer present at this read endpoint; delete verification **succeeded as observed** |
| Throws timeout, connection, authentication, permission, or referral error | **Indeterminate**; handle the error rather than claiming "deleted" |

Use direct DN `lookup` to verify the presence of **one specific entry**. Filter searches can return zero results due to wrong search base, filter, scope, or read permissions; an empty search result by itself does not prove an entry was deleted.

### 6.2. Renaming a DN: Checking Both Old and New DNs

After `rename(oldDn, newDn)` succeeds, you can look up both DNs:

~~~java
// Helper to check existence (performs direct lookup by DN):
boolean exists(LdapTemplate template, Name dn) {
    try {
        return template.lookup(
            dn,
            new String[] {"objectClass"},
            (AttributesMapper<Boolean>) attrs -> true
        );
    } catch (NameNotFoundException notFound) {
        return false;
    }
}

// Example logic after rename:
ldapTemplate.rename(oldDn, newDn);
boolean verified = exists(ldapTemplate, newDn)
                && !exists(ldapTemplate, oldDn);
~~~

Two independent checks **do not** automatically prove the entry at the new DN is the exact old entry if concurrent changes occur. On directories supporting an immutable identifier attribute (such as `entryUUID` where provided), read the ID before and after to compare. Operational attributes like `entryUUID` usually must be **explicitly requested by name** and require appropriate read permissions; not every LDAP server provides the same attribute.

## 7. Read Consistency and Real-World Failure Modes

### 7.1. Reading from the Right Server

Read-after-write can mislead when an application connects to a multi-server LDAP cluster:

~~~text
Application -- modify --> LDAP primary
      |
      +---- lookup ----> LDAP replica (not yet updated with new data)
~~~

A write may succeed on the writer node, while the subsequent read hits a replica still serving stale data due to **replication lag**. Conversely, reading the expected value on one node does not mean all replicas have converged.

If business logic requires immediate confirmation, inspect the endpoints and read/write policies of `ContextSource`, load balancers, failover mechanisms, and how your LDAP server guarantees consistency. When eventual consistency suffices, you may retry reads with a tight cap and timeout—only after classifying errors—while avoiding infinite retry loops or blindly repeating the write request.

### 7.2. Classifying Errors Instead of Guessing

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Write succeeded, lookup still shows old value | Replica lag; read routed to another node; concurrent write | Verify routing, read from the right source, compare timestamps/IDs |
| Lookup does not return attribute | Attribute absent; not requested; hidden by ACL; operational attribute | Check attribute name, read permissions, and requested attributes |
| Value matches except for letter case | Matching rule/schema or data normalization | Compare using the attribute type's rules |
| Email set has the right values in a different order | LDAP does not define value order | Compare as sets, not positional arrays |
| Lookup throws `NameNotFoundException` after modify | DN missing or base DN mismatch; concurrently renamed/deleted | Check DN, base DN configuration, and concurrent changes |
| Lookup fails with permission or connection error | Read account lacks ACL; server failure; TLS interrupted | Keep status **unverified**, classify and handle error |
| Verification returns `false` | Current state mismatches; possibly replica lag or concurrent update | Log mismatch; do not assume the write rolled back |

When logging or emitting metrics, record **the DN with sensitive data masked when needed**, operation name, attribute name, write result, verification result, timestamp, and server node. Avoid logging `userPassword` values, tokens, personal data, or full entry dumps.

## 8. Designing Integration Tests

Run read-after-write tests against a test LDAP server with schema/ACLs matching the target environment. Each test case can:

1. Seed a test entry with known DN and attributes.
2. Execute a single update/delete operation.
3. Perform a direct lookup requesting only the attributes under test.
4. Compare against the expected state and verify values that should remain intact.
5. Clean up test data to keep test cases independent.

Examples of important cases:

| Input Data | Operation | Condition That Must Match on Read-Back |
| --- | --- | --- |
| `mail={a@ex.org,b@ex.org}` | ADD `c@ex.org` | `{a,b,c}` (set comparison, using full values) |
| `mail={a@ex.org,b@ex.org}` | REPLACE `{d@ex.org}` | Only `{d@ex.org}` remains |
| `mail={a@ex.org,b@ex.org}` | REMOVE `a@ex.org` | Only `{b@ex.org}` remains |
| `description=Active` | REMOVE entire `description` | Attribute is no longer returned |
| Entry `uid=an,...` exists | `unbind` | Lookup of `uid=an,...` throws `NameNotFoundException` |
| Entry exists | Write rejected by ACL | Write throws exception; verification never reports success |

When testing multi-node LDAP setups, you can add tests reading from a replica to observe replication lag, but pass/fail criteria must match the **specific node and consistency policy** the application actually commits to. Never claim read-after-write always reflects immediately across every replica.

## 9. Practice Exercise

A test entry has `mail={an.work@example.org,an.personal@example.org}` and `telephoneNumber={111,222}`. Choose the appropriate verification condition:

1. After adding `an.alt@example.org`, which condition proves **all old emails were preserved**?
2. After REPLACING phone numbers with `333`, why is checking `contains("333")` insufficient?
3. After REMOVING `an.personal@example.org`, how do you prove `an.work@example.org` is still present?
4. After deleting an entry, why cannot a `CommunicationException` from lookup be treated as "deleted"?
5. If modify succeeded on the primary but lookup returns stale data from a replica, what is the safe interpretation of the result?

**Answer hints:** (1) compare the post-write email set with the pre-write set unioned with the new email; (2) old numbers could still remain; (3) read and verify the resulting set still contains the retained value; (4) connection errors give no information about entry state; (5) the write succeeded at the write endpoint, while observation from the read endpoint is not yet confirmed—check routing/replication and read timing.

## 10. Key Takeaways

- **Write succeeded** and **read-back matches desired state** are two different conditions. `LdapTemplate.modifyAttributes` returning `void` does not mean the application has independently verified the read state.
- Read with `LdapTemplate.lookup(dn, requestedAttributes, mapper)` and compare actual values against the criteria for ADD, REPLACE, or REMOVE.
- For multi-valued attributes, **compare sets of values**; for entry deletion, look for **`NameNotFoundException` from the post-write lookup** without swallowing other exceptions.
- A readback is an **observation from one read endpoint**. Access permissions, replication, load balancing, and concurrent updates determine how strong a conclusion you can draw.
- When verification fails, **do not assume the write rolled back** and do not blindly repeat the write. Separate write errors, read errors, and state mismatches.

### References

- [Spring LDAP — LdapTemplate API (lookup, modifyAttributes, unbind, rename)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html)
- [Spring LDAP — FAQ: Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html)
- [Spring LDAP — NameNotFoundException](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/NameNotFoundException.html)
- [RFC 4511 — LDAP: The Protocol (Search, Modify, Delete)](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
