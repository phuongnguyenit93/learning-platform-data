# ADD_ATTRIBUTE, REPLACE_ATTRIBUTE, and REMOVE_ATTRIBUTE in Spring LDAP

When updating an LDAP entry, an application often only needs to add, replace, or delete a few **attribute values**. For example, an employee gets an additional email address, changes their phone number, or removes an unused email. In Spring LDAP, you can describe these exact changes with `ModificationItem` and send them to the server via `LdapTemplate.modifyAttributes(...)`.

The three modification operations are defined in JNDI under `javax.naming.directory.DirContext`:

- **`ADD_ATTRIBUTE`**: adds values to an attribute while preserving valid existing values.
- **`REPLACE_ATTRIBUTE`**: replaces the **entire value set** of an attribute with a new value set.
- **`REMOVE_ATTRIBUTE`**: removes one or more specified values, or deletes the entire attribute.

The key point is that **modifying attributes is different from deleting or recreating an entry**. These commands act on an entry at a specific DN; they do not change the DN, move the entry, or equate to `unbind`/`rebind`.

## 1. LDAP Attributes Can Have Multiple Values

Suppose the directory contains the following entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: An Nguyen
sn: Nguyen
uid: an
mail: an.work@example.org
mail: an.personal@example.org
telephoneNumber: +84-28-1111
description: Initialized from HR system
~~~

The `mail` attribute contains **two values**. If you want to add `an.alt@example.org`, the application must preserve the two existing emails. If you want to update the primary phone number and drop the old one, the application must replace the `telephoneNumber` value set. If you want to remove only the personal email, the application must specify that exact value to remove.

LDAP stores an attribute's values as an unordered set: **do not rely on value order** to determine which email is primary, which phone is default, and so on. In addition, the schema determines whether an attribute can hold multiple values or only a single value, its valid syntax, and which attributes are required.

## 2. Comparing the Three Modification Operations

| Operation | When the attribute already exists | When the attribute does not exist | Notes |
| --- | --- | --- | --- |
| `ADD_ATTRIBUTE` | Adds new values while keeping old values | Creates the attribute with the supplied value(s), if allowed by the schema | Duplicate values or adding to a single-valued attribute may be rejected |
| `REPLACE_ATTRIBUTE` | Drops all old values and applies the new value set | Creates the attribute with the new value set, if valid | Easy to lose existing values accidentally if only one value is passed |
| `REMOVE_ATTRIBUTE` | Deletes the specified values; if no value is specified, deletes the entire attribute | May be rejected or ignored depending on the provider/server | Cannot delete a required attribute if doing so violates the schema |

### 2.1. ADD_ATTRIBUTE: Appending Values

~~~java
ModificationItem addEmail = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("mail", "an.alt@example.org")
);
~~~

For the example entry, after successful execution `mail` will hold three values:

~~~text
an.work@example.org
an.personal@example.org
an.alt@example.org
~~~

This command **does not replace** the two prior emails. If `an.alt@example.org` already exists, the LDAP server may return an error for the existing value (such as `attributeOrValueExists`). Therefore, never assume that calling `ADD_ATTRIBUTE` repeatedly with the same data is always safe.

### 2.2. REPLACE_ATTRIBUTE: Replacing the Entire Value Set

~~~java
ModificationItem replacePhone = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("telephoneNumber", "+84-28-2222")
);
~~~

After applying this, `telephoneNumber` contains only `+84-28-2222`. If the attribute previously held three phone numbers, **all three old numbers are replaced**, not just the first one.

To replace a multi-valued attribute with multiple new values, create a `BasicAttribute` and add each value in turn:

~~~java
Attribute newMails = new BasicAttribute("mail");
newMails.add("an.team@example.org");
newMails.add("an.contact@example.org");

ModificationItem replaceMails = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    newMails
);
~~~

As a result, `mail` only retains the two newly supplied emails. `REPLACE_ATTRIBUTE` can also create an attribute that does not yet exist, provided the schema and write permissions allow it.

Under the JNDI contract, `REPLACE_ATTRIBUTE` with **no values** removes the current values. However, when the intent is to delete an attribute, use `REMOVE_ATTRIBUTE` so readers of the code clearly understand the intent; never accidentally pass an empty set when the application actually wants to preserve data.

### 2.3. REMOVE_ATTRIBUTE: Deleting One Value or the Entire Attribute

Removing **one email** while keeping the remaining email:

~~~java
ModificationItem removeOneEmail = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("mail", "an.personal@example.org")
);
~~~

After this operation, `an.work@example.org` remains present (and `an.alt@example.org` also remains if it was previously added). To **delete the entire** `description` attribute, pass a `BasicAttribute` with only the attribute name and no values:

~~~java
ModificationItem removeDescription = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("description")
);
~~~

Distinguish clearly:

- `new BasicAttribute("mail", "an.personal@example.org")`: specifies the **exact value to delete**.
- `new BasicAttribute("description")`: specifies that **the entire attribute must be deleted**.

When the target value does not exist, the JNDI contract allows providers either to ignore its absence or to report an error. With an LDAP server, you must also consider schema and data validation rules. Thus, you should not design business logic assuming every REMOVE operation is idempotent.

## 3. Sending Changes with LdapTemplate

`LdapTemplate` provides the method:

~~~java
void modifyAttributes(Name dn, ModificationItem[] mods);
~~~

Here, `dn` identifies the entry, and the `mods` array holds each add/replace/remove operation to execute. The service example below assumes Spring LDAP's `ContextSource` is configured with a **base DN** of `dc=example,dc=org`. Therefore, the DN passed to `LdapTemplate` is the **relative DN** `uid=an,ou=people`; do not repeat the base part.

~~~java
import java.util.Collection;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class UserDirectoryService {

    private final LdapTemplate ldapTemplate;

    public UserDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Keep all existing emails and append a new email.
    public void addEmail(String uid, String email) {
        ModificationItem change = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("mail", requireText("email", email))
        );
        ldapTemplate.modifyAttributes(userDn(uid), new ModificationItem[] {change});
    }

    // Replace all phone numbers with a new value set.
    public void replacePhoneNumbers(String uid, Collection<String> numbers) {
        if (numbers == null || numbers.isEmpty()) {
            throw new IllegalArgumentException("numbers must contain at least one value");
        }

        Attribute replacement = new BasicAttribute("telephoneNumber");
        for (String number : numbers) {
            replacement.add(requireText("telephoneNumber", number));
        }

        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            replacement
        );
        ldapTemplate.modifyAttributes(userDn(uid), new ModificationItem[] {change});
    }

    // Remove the exact specified email.
    public void removeEmail(String uid, String email) {
        ModificationItem change = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("mail", requireText("email", email))
        );
        ldapTemplate.modifyAttributes(userDn(uid), new ModificationItem[] {change});
    }

    // Remove the entire optional description attribute.
    public void removeDescription(String uid) {
        ModificationItem change = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("description")
        );
        ldapTemplate.modifyAttributes(userDn(uid), new ModificationItem[] {change});
    }

    private Name userDn(String uid) {
        return LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", requireText("uid", uid))
            .build();
    }

    private static String requireText(String field, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }
}
~~~

Usage example:

~~~java
userDirectoryService.addEmail("an", "an.alt@example.org");

userDirectoryService.replacePhoneNumbers(
    "an", java.util.List.of("+84-28-2222", "+84-90-3333")
);

userDirectoryService.removeEmail("an", "an.personal@example.org");
userDirectoryService.removeDescription("an");
~~~

**Notes on DN and schema:**

- `LdapNameBuilder` constructs DNs from structured RDNs and handles escaping special characters in values better than manual DN string concatenation.
- Attributes such as `mail`, `telephoneNumber`, and `description` are only examples. The server validates against the entry's actual schema (e.g., `inetOrgPerson`), value syntax, and granted permissions.
- The non-blank check in the snippet is illustrative; production applications should add format validation, data policy checks, duplicate checks, and authorization checks before calling LDAP.
- If `ContextSource` does **not** set a base DN, you must pass the full DN matching that configuration.

## 4. Combining Multiple Modifications in a Single Call

When a business request includes multiple modifications on the **same entry**, construct a `ModificationItem[]` array:

~~~java
Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "an")
    .build();

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("mail", "an.project@example.org")
    ),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", "+84-28-4444")
    ),
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("description")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
~~~

According to the JNDI interface, elements in the array are applied **in declaration order**. On a protocol-compliant LDAP server, a Modify request on a single entry is executed atomically: if any modification is invalid, the request fails and none of the changes in that request are partially committed. The JNDI specification frames the general guarantee as performing atomically *where possible*, as final behavior depends on the directory service provider.

Do not confuse the atomicity of **a single Modify request** with a multi-entry transaction: two `modifyAttributes` calls on two different DNs do **not automatically** form a transaction. Similarly, reading and then running `REPLACE_ATTRIBUTE` later can overwrite updates from another process; design concurrency control if the data requires strict consistency.

## 5. Inspecting Results from the LDAP Perspective: LDIF

An equivalent modification can be represented using LDIF with `changetype: modify`:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
changetype: modify
add: mail
mail: an.project@example.org
-
replace: telephoneNumber
telephoneNumber: +84-28-4444
-
delete: description
~~~

Here, `add` corresponds to `ADD_ATTRIBUTE`, `replace` corresponds to `REPLACE_ATTRIBUTE`, and `delete` corresponds to `REMOVE_ATTRIBUTE`. To delete a single value instead of the entire attribute, specify the value right under the `delete` line:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
changetype: modify
delete: mail
mail: an.personal@example.org
~~~

LDIF is helpful when inspecting change logs, cross-checking with LDAP administration tools, or communicating with operators. Whether using Java or LDIF, schema rules and access controls are still enforced by the server.

## 6. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| `ADD_ATTRIBUTE` fails | Value already exists; attribute is single-valued; invalid value syntax | Check current values, schema, and LDAP message `attributeOrValueExists`/constraint |
| `REPLACE_ATTRIBUTE` drops other emails | Sent only one email for a multi-valued attribute | Build the full desired value set before replacing; use ADD if only appending |
| `REMOVE_ATTRIBUTE` fails | Attribute/value does not exist; required attribute; insufficient permissions | Check entry state, schema, ACLs, and server response |
| Entry not found | Relative DN does not match base DN; wrong `uid` or `ou` | Compare actual DN with `ContextSource` configuration |
| Modification rejected despite correct DN | Bind account lacks write permission; attribute is server-controlled | Check ACLs and operational attributes; use a least-privilege account |

`LdapTemplate` translates JNDI errors into Spring LDAP's unchecked exception hierarchy, so application code should classify **missing entry**, **duplicate/missing value**, **schema violation**, **insufficient permissions**, and **connection error** according to business requirements. Do not treat every failure as a reason to retry: retrying an ADD command after a timeout may encounter a value that was already added in the first attempt.

A few guidelines for production deployment:

1. **Restrict write permissions** of the bind account to only the necessary subtree and attributes. Never let user input arbitrarily determine attribute names or target DNs.
2. **Use TLS** (`ldaps://` or properly configured StartTLS) when transmitting user information or credentials; verify server certificates.
3. **Never log secrets or entire entries** just for debugging. For sensitive fields such as `userPassword`, use password-change policies and protections appropriate for the LDAP server instead of treating them as ordinary text fields.
4. **Check required attributes** before deleting, while relying on the server's response as the final source of truth.
5. **Verify results** by reading back the relevant attributes in integration tests; do not rely on the ordering of multi-valued sets.

## 7. Practice Exercises

Given an entry with `mail = {an.work@example.org, an.personal@example.org}`, `telephoneNumber = {111, 222}`, and `description = {active}`. Predict the outcome for each **independent** scenario, each starting from the initial state:

| Request | Appropriate Operation | Expected Result When Accepted by Server |
| --- | --- | --- |
| Add `an.alt@example.org`, keep old emails | `ADD_ATTRIBUTE` on `mail` | Contains 3 emails |
| Keep only number `333` | `REPLACE_ATTRIBUTE` on `telephoneNumber` | Only `333` remains |
| Delete personal email, keep work email | `REMOVE_ATTRIBUTE` with value `an.personal@example.org` | Only `an.work@example.org` remains |
| Remove the description completely | `REMOVE_ATTRIBUTE` with `new BasicAttribute("description")` | `description` attribute no longer exists |
| Add `an.work@example.org` again using ADD | `ADD_ATTRIBUTE` on `mail` | Likely rejected because the value already exists |

When practicing on a test LDAP server, create an entry conforming to the schema, run each operation, use search/lookup to compare before and after, and then try adding an intentionally invalid operation to observe the error code and request atomicity. Never test modifying real user data in a production environment.

## 8. Key Takeaways

- **ADD** when you need to **append** values, **REPLACE** when you want to **redefine the entire value set**, and **REMOVE** when you need to **drop one value or the entire attribute**.
- For multi-valued attributes, replacing with one value means **removing all old values**; removing a specific value preserves the other values.
- `ModificationItem` carries the **modification operation code + attribute**, and `LdapTemplate.modifyAttributes(dn, changes)` sends the changes to the entry at the target DN.
- Every modification is still subject to **schema, ACL, and LDAP server** checks. Handle duplicate-value, missing-value, permission, and concurrent-update errors according to business context.

### References

- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Basic Usage: Updating by Using modifyAttributes](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html)
- [Oracle JNDI — DirContext (ADD, REPLACE, REMOVE)](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Oracle JNDI Tutorial — Modify Attributes](https://docs.oracle.com/en/java/javase/tutorial/jndi/ops/modattrs.html)
