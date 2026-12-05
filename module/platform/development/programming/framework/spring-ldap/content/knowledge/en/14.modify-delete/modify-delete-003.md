# Modifying Multi-Valued Attributes Without Deleting Other Values in Spring LDAP

In an LDAP directory, an employee can have multiple phone numbers, and a group can contain multiple member DNs. When the business requirement is only to **add a phone number** or **remove a member from a group**, the application must preserve the remaining values. A common mistake is reading a list, modifying it in Java, and then **replacing the entire attribute** with the new list. That approach can cause data loss, especially when multiple processes update the entry concurrently.

Within the **Modify and delete** chapter of SPRING_LDAP, this lesson explains the three LDAP Modify operations — `ADD_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, and `REPLACE_ATTRIBUTE` — at the **multi-valued attribute value** level. You will practice using `LdapTemplate`, `DirContextAdapter`/`DirContextOperations`, and JNDI's `ModificationItem`, and explore schema semantics, ACLs, DNs, single-entry transactions, concurrency conflicts, and testing on a lab directory. These principles remain valid when the application uses `LdapClient` or ODM because actual modifications are executed by the LDAP server.

## 1. The Problem: Changing One Value While Preserving Others

Suppose an employee entry looks like this:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222
mail: an@example.org
~~~

The application receives a request to **add `+84 28 3333`**. The desired state is:

~~~ldif
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222
telephoneNumber: +84 28 3333
~~~

Both existing numbers must remain on the server. Similarly, if the request is to remove only `+84 28 1111`, the result must keep `+84 28 2222`. This is a **single-value update** within a multi-valued attribute, not a request to replace the entire attribute.

Another example is a group:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

When adding `uid=chi` to the group, the two member DNs for An and Binh must be preserved. Do not treat `member` as a single-valued String field.

## 2. What Does a Multi-Valued Attribute Mean in LDAP?

An **attribute type** defined by the schema can be single-valued or multi-valued. An attribute declared with `SINGLE-VALUE` allows only one value; an attribute without that restriction can hold multiple valid values.

| Illustrative Attribute | Key Characteristic | How to Use |
| --- | --- | --- |
| `telephoneNumber` | Can hold multiple numbers | Add/remove individual numbers |
| `mail` | Can hold multiple values depending on schema and application | Do not assume only one email exists |
| `member` | Multiple member DNs in `groupOfNames` | Add/remove individual DNs |
| `objectClass` | Multiple class names defining entry structure | Do not modify arbitrarily |
| `cn` | Can have multiple variations/aliases | Requires a rule to pick the display name |
| Schema-marked `SINGLE-VALUE` attribute | Only one valid value allowed | Do not apply a multi-value addition strategy |

For standard multi-valued attributes, the values form **a set with no business ordering**. You should not assume that the first value in `getStringAttributes(...)` is the "primary" one, or that two arrays in different orders represent different data.

The server applies the attribute's **matching rule** when determining value equivalence. For example, a DN-syntax attribute may use a DN matching rule rather than byte-by-byte string comparison. Two differently formatted DN strings can represent the same value under the server's rules.

### Distinguishing the Three Operations

| LDAP Modify / JNDI | Intent | For `telephoneNumber` |
| --- | --- | --- |
| **`ADD_ATTRIBUTE`** | Add the specified value | Adds `+84 28 3333`, keeping other numbers |
| **`REMOVE_ATTRIBUTE`** with a specific value | Remove the exact specified value | Drops `+84 28 1111`, keeping the remaining number |
| **`REPLACE_ATTRIBUTE`** | Replace the **entire value set** with the submitted set | If only the new number is sent, old numbers may be lost |

The word "attribute" in JNDI constants can be misleading: `ADD_ATTRIBUTE` and `REMOVE_ATTRIBUTE` can target **individual values** when the accompanying `Attribute` object contains specific values. With `REMOVE_ATTRIBUTE` carrying no values, the meaning instead becomes **deleting the entire attribute**. The next sections distinguish these two cases.

## 3. Flow from Spring LDAP to LDAP Modify

~~~mermaid
flowchart TD
    A["Service receives add/remove value request"] --> B["Validate permissions and input values"]
    B --> C["Build entry DN and ModificationItem"]
    C --> D["LdapTemplate.modifyAttributes(...)"]
    D --> E["ContextSource and JNDI DirContext"]
    E --> F[("LDAP server")]
    F --> G{"ACL, schema, matching rule, constraints?"}
    G -->|Accepted| H["Modify the exact attribute/value"]
    G -->|Rejected| I["LDAP error / Spring LDAP exception"]
    H --> J["Read back to verify if needed"]
~~~

`ContextSource` determines the endpoint, base DN, and application bind identity. `LdapTemplate` manages the JNDI context lifecycle and sends the modification request. The **LDAP server** is what decides whether the command is valid.

Be sure to separate three different meanings of the word "bind":

- **LDAP protocol Bind:** authenticating the service account with the LDAP server.
- **`LdapTemplate.bind(...)`:** adding a **new entry**, not modifying an attribute.
- **`LdapTemplate.modifyAttributes(...)`:** modifying attributes/values of an **existing** entry.

If the requirement is to add a phone number to an existing entry, use **Modify**—do not use `bind` to recreate the entry, and do not default to `rebind` to replace the entire binding.

## 4. Direct Approach: `ModificationItem` with `ADD_ATTRIBUTE`

To instruct the server to add a single phone number, there is no need to read the entire list of numbers and send it back. Use the `LdapTemplate.modifyAttributes(...)` overload that accepts a DN and `ModificationItem[]`:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class PhoneValueWriter {
    private final LdapTemplate ldapTemplate;

    public PhoneValueWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addPhone(Name personDn, String phone) {
        if (phone == null || phone.isBlank() || phone.length() > 64) {
            throw new IllegalArgumentException("Invalid phone number");
        }

        ModificationItem addOne = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone));

        ldapTemplate.modifyAttributes(
                personDn, new ModificationItem[] {addOne});
    }
}
~~~

Here:

1. `personDn` must point to an **existing entry**, relative to the base configured in `ContextSource`.
2. `BasicAttribute("telephoneNumber", phone)` contains only the **value to add**.
3. `DirContext.ADD_ATTRIBUTE` instructs the server to append that value.
4. **Existing numbers are not sent**, because there is no intent to replace them.
5. If accepted by the server, all other numbers on the entry are preserved.

For example, with `ContextSource.base=dc=example,dc=org` and relative DN `uid=an,ou=people`, the server applies the operation to `uid=an,ou=people,dc=example,dc=org`.

### What If That Number Already Exists?

LDAP may return `attributeOrValueExists (20)` when attempting to add an equivalent value that already exists. This is **not** `entryAlreadyExists (68)`: the entry already existing is the normal precondition for a Modify operation.

The application must choose a clear contract:

- **Strict add:** succeeds if new, reports a conflict if the value already exists.
- **Business-level idempotent add:** if the exact value already exists, consider the final goal met **only after proper verification**, without ignoring other errors.
- **Conditional add:** for high security/concurrency requirements, check conditional mechanisms supported by the server.

Do not catch every exception and return "phone number already exists". ACL, connection, schema, or invalid DN errors must be distinguished.

## 5. Removing Exactly One Value with `REMOVE_ATTRIBUTE`

Suppose An has two numbers and only `+84 28 1111` needs to be removed. Use `REMOVE_ATTRIBUTE` with an `Attribute` object **containing the number to remove**:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class PhoneValueRemover {
    private final LdapTemplate ldapTemplate;

    public PhoneValueRemover(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void removePhone(Name personDn, String phone) {
        if (phone == null || phone.isBlank()) {
            throw new IllegalArgumentException("Phone is required");
        }

        ModificationItem removeOne = new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone));

        ldapTemplate.modifyAttributes(
                personDn, new ModificationItem[] {removeOne});
    }
}
~~~

This request tells the server: **drop the specified value**. Other numbers are not targeted by the request.

### Critical Pitfall: Deleting the Attribute vs. Deleting One Value

The two examples below have very different meanings:

~~~java
// Delete EXACTLY ONE number:
new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", "+84 28 1111"));

// Risk of DELETING THE ENTIRE telephoneNumber attribute:
new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber"));
~~~

When a REMOVE command supplies no values, LDAP Modify has the semantics of deleting **the entire attribute**. This is a completely different operation from deleting a single phone number.

| Previous State | Command | Expected State |
| --- | --- | --- |
| `[1111, 2222]` | REMOVE value `1111` | `[2222]` |
| `[1111, 2222]` | REMOVE entire attribute | `telephoneNumber` no longer exists |
| `[1111, 2222]` | REPLACE with `[3333]` | `[3333]`, `1111` and `2222` are lost |
| `[1111, 2222]` | ADD `3333` | `[1111, 2222, 3333]` |

If you request deleting a value that does not exist, the server may return `noSuchAttribute (16)` or a related error. Never assume REMOVE always succeeds idempotently.

## 6. Replacing the Entire Value Set If and Only If Required by Business Logic

`REPLACE_ATTRIBUTE` is the right choice **if the user is permitted to manage the entire list** and wants to set a brand-new list.

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

BasicAttribute replacement = new BasicAttribute("telephoneNumber");
replacement.add("+84 28 1111");
replacement.add("+84 28 3333");

ModificationItem replaceAll = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        replacement);

// ldapTemplate.modifyAttributes(personDn, new ModificationItem[]{replaceAll});
~~~

It does not "just add 3333". The value `2222` will no longer be present if the server accepts the replace operation.

### Lost Update Scenario with Read–Modify–Replace

Two requests read phone numbers concurrently:

~~~text
Initially in LDAP:
telephoneNumber = {1111, 2222}

Request A reads {1111, 2222}, prepares to add 3333.
Request B reads {1111, 2222}, prepares to add 4444.

A sends REPLACE {1111, 2222, 3333}.
B sends REPLACE {1111, 2222, 4444}.

Final result may be:
{1111, 2222, 4444}

The 3333 number just added by A was overwritten by B.
~~~

This is a *lost update*. If both A and B send **ADD for a single value** instead of replacing based on a stale snapshot, the server can add two different values without replacing the whole set.

**Important note:** Value-level ADD/REMOVE reduces the risk of overwriting other values, but does not automatically solve every race condition. Two actors adding the exact same value can cause one command to return duplicate; two actors modifying related attributes still need business policy. When replacing the entire list is required, concurrency control may be needed.

## 7. Reading Existing Values with `DirContextOperations`

For some workflows, a service needs to display the current state before editing or checking policy. Spring LDAP provides `lookupContext(...)` returning `DirContextOperations`:

~~~java
import javax.naming.Name;
import java.util.Arrays;
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public class PhoneReader {
    private final LdapTemplate ldapTemplate;

    public PhoneReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> listPhones(Name personDn) {
        DirContextOperations entry = ldapTemplate.lookupContext(personDn);
        String[] phones = entry.getStringAttributes("telephoneNumber");

        if (phones == null || phones.length == 0) {
            return List.of();
        }
        return List.copyOf(Arrays.asList(phones));
    }
}
~~~

Notes:

- `getStringAttribute("telephoneNumber")` only returns **a single value**; to avoid missing other values, use `getStringAttributes(...)`.
- Do not rely on array order when comparing two sets of numbers.
- The returned list reflects **only the values the client is permitted to read**, not necessarily all data on the server if ACLs or projections restrict visibility.
- Reading for display does not require using read–modify–replace when adding/removing; the update logic can send value-level MODIFY commands directly as shown earlier.

If an attribute does not contain a `String` (such as a photo or certificate), do not arbitrarily convert it to text. Use the `Attributes`/`Attribute` API according to the actual syntax and appropriate data type.

## 8. Updating via `DirContextAdapter`: Convenient, but Inspect the Diff

In addition to sending `ModificationItem` directly, you can load the entry and modify attributes via `DirContextOperations`:

~~~java
import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public class PhoneAdapterWriter {
    private final LdapTemplate ldapTemplate;

    public PhoneAdapterWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addPhoneFromLoadedEntry(Name dn, String phone) {
        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        entry.addAttributeValue("telephoneNumber", phone);

        ModificationItem[] changes = entry.getModificationItems();
        if (changes.length == 0) {
            return;
        }

        // Inspect changes before writing.
        ldapTemplate.modifyAttributes(entry);
    }

    public void removePhoneFromLoadedEntry(Name dn, String phone) {
        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        entry.removeAttributeValue("telephoneNumber", phone);

        ModificationItem[] changes = entry.getModificationItems();
        if (changes.length == 0) {
            return;
        }

        ldapTemplate.modifyAttributes(entry);
    }
}
~~~

The methods `addAttributeValue(...)` and `removeAttributeValue(...)` clearly express **local intent**. However, note these distinctions:

1. The adapter is initialized from a snapshot of the entry, allowing it to track changes relative to the loaded state.
2. `getModificationItems()` reveals **the commands the adapter intends to send**.
3. Do not assume that calling `addAttributeValue` always produces exactly one `DirContext.ADD_ATTRIBUTE` in every situation/version; diff computation depends on state and adapter implementation.
4. If the adapter generates a `REPLACE_ATTRIBUTE` containing the snapshot's value set, there is still a risk of **overwriting concurrent updates**, even though the code only called an "add" method.
5. When you must guarantee **sending a single-value ADD/REMOVE command to the server**, the explicit `ModificationItem` approach in sections 4–5 gives clearer control over semantics.

### Inspecting Planned Operations Instead of Only Final Data

~~~java
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;

public static void inspect(DirContextOperations entry) {
    for (ModificationItem item : entry.getModificationItems()) {
        String id = item.getAttribute().getID();
        int operation = item.getModificationOp();

        if (operation == DirContext.REPLACE_ATTRIBUTE) {
            // Verify whether replacing the entire attribute is truly allowed.
        }
        if ("userPassword".equalsIgnoreCase(id)) {
            throw new IllegalArgumentException(
                    "Password modification is not allowed here");
        }
    }
}
~~~

Never log `ModificationItem.toString()` or entire LDAP entries directly. They may contain personal information or secret values. Allowlist checks must also restrict values, operation types, caller permissions, and DN scope—not just attribute names.

**API selection takeaway:** use the adapter when updating multiple fields from a loaded state with proper diff inspection. Use `ModificationItem(ADD/REMOVE, BasicAttribute(..., value))` when business logic requires changing **exactly one value** without replacing the entire set.

## 9. Real-World Scenario: Adding or Removing LDAP Group Members

LDAP groups typically store member DNs as a multi-valued attribute. For example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

The requirement is to add Chi to the group **without deleting An or Binh**. The right way is to send an `ADD_ATTRIBUTE` operation for the `member` attribute.

There are two DNs that must be carefully distinguished:

- **DN of the entry being modified:** `cn=developers,ou=groups`, relative to `ContextSource` base `dc=example,dc=org`.
- **Value of the `member` attribute:** typically the **full DN** of the user, such as `uid=chi,ou=people,dc=example,dc=org`. This is **attribute data**, not the target DN of the modify operation.

### Value-Level Membership Management Service

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class GroupMembershipService {
    private final LdapTemplate ldapTemplate;

    public GroupMembershipService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(String groupCn, String userUid) {
        changeMember(DirContext.ADD_ATTRIBUTE, groupCn, userUid);
    }

    public void removeMember(String groupCn, String userUid) {
        changeMember(DirContext.REMOVE_ATTRIBUTE, groupCn, userUid);
    }

    private void changeMember(
            int operation, String groupCn, String userUid) {

        validateId(groupCn);
        validateId(userUid);

        // DN of the group entry: relative to ContextSource.base.
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", groupCn)
                .build();

        // 'member' value: full DN of the user on the server.
        Name memberDn = LdapNameBuilder.newInstance(
                        "ou=people,dc=example,dc=org")
                .add("uid", userUid)
                .build();

        ModificationItem item = new ModificationItem(
                operation,
                new BasicAttribute("member", memberDn.toString()));

        ldapTemplate.modifyAttributes(
                groupDn, new ModificationItem[] {item});
    }

    private static void validateId(String value) {
        if (value == null || value.isBlank()
                || value.length() > 64) {
            throw new IllegalArgumentException("Invalid identifier");
        }
    }
}
~~~

**Important assumption:** this code uses a fixed base `dc=example,dc=org` and `groupOfNames` with appropriate schema/ACLs. In multi-environment applications, do not hardcode a production suffix; build the member's full DN from a **managed configuration source**, or use an API that constructs DNs from the resolved base. Make sure `member` is the schema-appropriate attribute for the group object class in use.

The strength of this approach is that the code does not need to load all `member` values and rewrite the list after adding/removing one person. The server processes the modification directly on the specified value.

### Pitfall: Removing the Last Member of `groupOfNames`

Under standard schema, `groupOfNames` defines **`member` as MUST**. If you REMOVE the last `member` value, the entry can violate the schema and the server will reject the operation.

For example:

~~~ldif
dn: cn=one-person-team,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: one-person-team
member: uid=an,ou=people,dc=example,dc=org
~~~

Removing the only `member: uid=an,...` does not mean an empty group is valid. Some directories support other group object classes or schemas allowing empty groups, but you cannot assume that across all servers.

Applications need **business rules**: disallow deleting the last member, dissolve the group via a separate workflow, or use a group class that genuinely allows empty groups in that directory. A pre-check on the member list can fail fast, though races remain possible; the server enforces schema rules on write.

### Do Not Treat `memberOf` as a Directly Editable List

In many LDAP servers, `memberOf` on a user entry is an attribute **derived or maintained by the server/plugin**, not a place where applications directly add group names. When updating membership, you normally modify `member` or the corresponding attribute **on the group entry**, per the server schema. Verify actual behavior on OpenLDAP, Active Directory, or other directories, since group attributes and synchronization mechanisms differ.

## 10. Validating Inputs, DNs, and Business Permissions

Constructing a syntactically valid `ADD_ATTRIBUTE` command does not guarantee a user is allowed to add any member to a group. Separate **identity**, **caller authorization**, **LDAP account permissions**, and **attribute values**.

| Control Layer | Question |
| --- | --- |
| Target entry DN | Is it inside an allowed subtree such as `ou=groups`? |
| Member DN | Does it reference a valid user/object? |
| Caller business authorization | Is this user permitted to modify membership of that group? |
| LDAP ACL permissions | Does the service bind account have permission to modify the group's `member` attribute? |
| Schema | Does the group class have `member` with matching syntax and allow modifications? |
| Consistency | Are empty groups, duplicate members, or nonexistent references allowed? |
| Logging/auditing | Is the action recorded without exposing credentials or sensitive data? |

**DN escaping** and **LDAP filter escaping** are different. When building group DNs and member DNs from data like UID or CN, use `LdapNameBuilder` to escape RDNs. When searching entries to verify a user exists, use `LdapQueryBuilder` to escape filter assertion values. Never reuse one escaping function for both.

Even when a member DN is syntactically valid, the LDAP server does not necessarily verify automatically that the member DN **actually exists**: that depends on schema, referential-integrity plugins, and directory policy. If business logic requires adding only existing users, check existence with appropriate permissions while understanding that pre-checks do not replace server-side constraints.

## 11. Schema, Matching Rules, and Permissions: The Server Decides the Outcome

A Modify request on a multi-valued attribute can fail for many reasons unrelated to Java syntax:

| Scenario | Common LDAP Result Code | What to Check |
| --- | --- | --- |
| Re-adding an existing value | `attributeOrValueExists (20)` | Server detects an equivalent value already exists |
| Removing a missing value | `noSuchAttribute (16)` | Requested attribute or value does not exist for the operation |
| Insufficient permission to modify attribute | `insufficientAccessRights (50)` | ACLs and service bind identity |
| Attribute accepts only one value | `constraintViolation (19)` | `SINGLE-VALUE` or another policy |
| Value has invalid LDAP syntax | `invalidAttributeSyntax (21)` | Attribute syntax, e.g., malformed DN |
| Deleting the last required value | `objectClassViolation (65)` | Object class MUST constraint |
| Target entry does not exist | `noSuchObject (32)` | DN, ContextSource base, parent, or entry already deleted |
| DN/attribute rejected by another server policy | Could be another constraint/result | Check actual schema and server policy |
| Bind account fails authentication | `invalidCredentials (49)` | Bind identity failure, not a membership-add error |
| Connection lost during Modify | Timeout/communication error | Outcome may be indeterminate |

These are **typical** codes, not a guarantee that every LDAP server returns the same code when multiple issues occur simultaneously. Spring LDAP translates many JNDI exceptions into framework exceptions; at the service layer, classify errors by business contract and actual exception type rather than relying on a server-specific message string.

### Multi-Valued Data Is Usually Unordered

If `member` contains three DNs, the returned order can vary between reads. Unit tests should not compare arrays by order with `assertArrayEquals(...)` unless the attribute genuinely has ordered semantics per specification/application.

When comparing sets of values, remember that the server's matching rule may consider two differently formatted strings equivalent. A Java `Set<String>` comparison only checks **string representations** in tests and does not fully replace LDAP matching rules.

## 12. Concurrency Errors and Modify Atomicity

A single **LDAP Modify request** can contain multiple modifications and is normally applied by the server **atomically on one entry** per protocol semantics: changes within the same request are either applied together or the request is rejected. This does **not** turn multiple requests across multiple entries into an automatically rollback-capable transaction.

For example, suppose an application wants to add two phone numbers at once:

~~~java
ModificationItem[] changes = {
        new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", "+84 28 3333")),
        new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", "+84 28 4444"))
};

ldapTemplate.modifyAttributes(personDn, changes);
~~~

If the server rejects one modification due to a constraint, this entire Modify request is not considered partially committed. However, if you split it into **two separate `modifyAttributes(...)` calls**, the first request may succeed while the second fails. When business rules require all changes to happen together on **one entry**, send them in a single request instead of splitting arbitrarily.

### Value-Level ADD/REMOVE and Concurrent Changes

| Concurrency Scenario | Risk | Strategy |
| --- | --- | --- |
| A adds `3333`, B adds `4444` | Usually preserves both values when using separate ADDs | Use value-specific ADD instead of snapshot replace |
| A and B both add `3333` | One request may receive `20` | Define duplicate/idempotency semantics |
| A removes `1111`, B removes `2222` | Both requests can succeed, subject to minimum schema rules | Use value-specific REMOVE; check schema |
| A removes last group member while B edits membership | May violate MUST or policy | Guard empty-group/concurrency cases |
| A replaces entire set from stale snapshot while B just added a value | A may wipe out B's update | Avoid replace when not owning the whole set |
| A finishes reading, entry is deleted before Modify | Modify fails with missing DN | Handle conflicts and re-read when appropriate |

If business logic must guarantee never modifying based on a stale snapshot, consider **conditional modify** mechanisms such as LDAP Assertion Control if supported by server/client, or application-level versioning. A re-read right before writing can still race in the window between the two requests, so do not describe it as an atomic lock.

## 13. Catching Errors and Designing a Clear API Contract

When a user clicks "Add phone number", what should happen if the number is already present? The answer depends on the **business contract**, not just LDAP.

Possible designs:

- **Strict add:** if the number exists, return conflict; if new, add it.
- **Ensure present:** if the number exists, treat the final state as satisfied, but only after verifying the exact attribute/value and never masking other errors.
- **Strict remove:** if the value does not exist, return an error.
- **Ensure absent:** if the value is already absent, treat the goal as complete under a defined policy.

Never write a catch-all `catch (Exception e) { return true; }`. That hides connection drops, insufficient permissions, schema errors, and unintended data mutations.

### Timeouts After a Write Request

If the client sends ADD and loses the connection before receiving the response, the server may have **already succeeded**. Retrying may receive `attributeOrValueExists (20)`. This is an indeterminate outcome after a timeout, just like other write operations.

Safe handling steps:

1. Distinguish timeout/communication errors from explicit LDAP responses.
2. When connectivity recovers, read back the values with appropriate permissions.
3. Verify whether the new state truly satisfies the intent and belongs to the right target entry.
4. Only retry when business policy permits and with a bounded retry count; avoid creating heavy retry loops.
5. For sensitive membership changes, record audit logs and consider reconciling the executed identity/request.

**Re-verifying** does not turn an indeterminate operation into a transaction; it helps the application decide how to respond based on current information.

## 14. Unit Tests: Verifying MODIFY Does Not Replace the Whole Attribute

A good unit test checks not only that the service called `modifyAttributes(...)`, but also verifies the exact **operation** and **value** inside `ModificationItem`.

Example using Mockito + JUnit 5 for `PhoneValueWriter` from section 4:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

class PhoneValueWriterTest {

    @Test
    void addingOnePhoneUsesAddNotReplace() throws Exception {
        LdapTemplate template = mock(LdapTemplate.class);
        PhoneValueWriter service = new PhoneValueWriter(template);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an")
                .build();

        service.addPhone(dn, "+84 28 3333");

        ArgumentCaptor<ModificationItem[]> captor =
                ArgumentCaptor.forClass(ModificationItem[].class);

        verify(template).modifyAttributes(eq(dn), captor.capture());
        verifyNoMoreInteractions(template);

        ModificationItem[] changes = captor.getValue();
        assertEquals(1, changes.length);
        assertEquals(DirContext.ADD_ATTRIBUTE,
                changes[0].getModificationOp());
        assertEquals("telephoneNumber",
                changes[0].getAttribute().getID());
        assertEquals("+84 28 3333",
                changes[0].getAttribute().get());
    }
}
~~~

Similarly, testing `PhoneValueRemover`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

class PhoneValueRemoverTest {

    @Test
    void removingOnePhoneKeepsSpecificValueInRequest()
            throws Exception {
        LdapTemplate template = mock(LdapTemplate.class);
        PhoneValueRemover service = new PhoneValueRemover(template);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an")
                .build();

        service.removePhone(dn, "+84 28 1111");

        ArgumentCaptor<ModificationItem[]> captor =
                ArgumentCaptor.forClass(ModificationItem[].class);

        verify(template).modifyAttributes(eq(dn), captor.capture());

        ModificationItem[] changes = captor.getValue();
        assertEquals(1, changes.length);
        assertEquals(DirContext.REMOVE_ATTRIBUTE,
                changes[0].getModificationOp());
        assertEquals("telephoneNumber",
                changes[0].getAttribute().getID());
        assertEquals(1, changes[0].getAttribute().size());
        assertEquals("+84 28 1111",
                changes[0].getAttribute().get());
    }
}
~~~

The key point of the second test is `getAttribute().size() == 1`: REMOVE **contains a specific value**, rather than an empty `BasicAttribute` that would delete the whole attribute.

These tests only verify **the command prepared by Java**, not how the LDAP server applies it or enforces matching rules/ACLs. Integration tests are still required.

## 15. Integration Tests: Unrelated Values Must Be Preserved

Use a lab LDAP server with a schema supporting `telephoneNumber` and the `ou=people` subtree, and an account granted permission to modify the target attribute. Never use a production directory to test write operations.

Initial data:

~~~ldif
dn: uid=an,ou=people,dc=lab,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222
~~~

With `ContextSource.base=dc=lab,dc=example,dc=org`, the relative DN to modify is `uid=an,ou=people`.

### Scenario A — Adding One Number

1. Read the initial phone numbers and confirm `1111` and `2222` are present.
2. Call `addPhone(dn, "+84 28 3333")`.
3. Look up the entry again and read **all** `telephoneNumber` values.
4. Confirm all three numbers are present and neither `1111` nor `2222` was lost.
5. Clean up the test-created `3333` number if needed.

### Scenario B — Removing One Specific Number

1. Prepare an entry with `1111`, `2222`, and `3333` in the lab directory.
2. Call `removePhone(dn, "+84 28 1111")`.
3. Look up again and confirm `1111` is absent while `2222` and `3333` remain.
4. Restore initial data following the designed cleanup procedure.

### Scenario C — Evaluating Replace Risk

1. Create a copy of the test entry with numbers `{1111, 2222}`.
2. Send `REPLACE_ATTRIBUTE` containing only `3333`.
3. Read back and observe that the old numbers were replaced.
4. Compare with the ADD result in Scenario A and explain why replace must not be used to "add one number".

### Scenario D — Schema and Permissions

Test separately:

| Scenario | What to Confirm |
| --- | --- |
| Re-adding an existing value | Duplicate error per matching rule/server |
| Removing a nonexistent value | Error or properly defined outcome |
| Service bind with read-only permission | Modify is rejected |
| Removing the last member of groupOfNames | Server enforces the MUST constraint |
| Operating on a DN outside allowed OU | Rejected by service and ACLs |
| Two processes concurrently adding different values | No lost updates caused by snapshot replace |
| Timeout error between request and response | Service does not retry blindly |

**Mock tests do not replace integration tests.** Mocks verify constructing the right `ModificationItem`, while only the server validates schema, ACLs, matching rules, and actual results.

## 16. Practice Exercise: Adding, Removing, and Replacing the Entire Value Set

Suppose employee An has:

~~~text
telephoneNumber = { "+84 28 1111", "+84 28 2222" }
~~~

And the developers group has:

~~~text
member = {
  "uid=an,ou=people,dc=example,dc=org",
  "uid=binh,ou=people,dc=example,dc=org"
}
~~~

Answer the following:

1. To add `+84 28 3333` while keeping the two existing numbers, which JNDI operation code should you use?
2. To remove only `+84 28 1111`, how should you create the `BasicAttribute`?
3. If you call `REPLACE_ATTRIBUTE` with only `+84 28 3333`, what happens to the two original numbers?
4. Why is `new BasicAttribute("telephoneNumber")` combined with `REMOVE_ATTRIBUTE` dangerous?
5. With `ContextSource.base=dc=example,dc=org`, how do the DN used to modify the developers group and Chi's full `member` value differ?
6. If two requests concurrently add two different numbers, why is a value-specific ADD usually better than read–modify–replace?
7. When removing the last member of `groupOfNames`, what can happen?
8. With `DirContextAdapter.addAttributeValue(...)`, can you assume `getModificationItems()` always returns one `ADD_ATTRIBUTE`?
9. After a timeout, if retrying ADD receives `20`, can you conclude the original request did not execute?
10. What should a unit test check besides verifying that `modifyAttributes(...)` was called?

### Reference Answers

| Question | Answer |
| --- | --- |
| 1 | `DirContext.ADD_ATTRIBUTE` with `BasicAttribute("telephoneNumber", "+84 28 3333")` |
| 2 | `DirContext.REMOVE_ATTRIBUTE` with `BasicAttribute("telephoneNumber", "+84 28 1111")` |
| 3 | The value set is replaced by the new set, leaving only `3333` |
| 4 | REMOVE without a specified value can delete **the entire attribute** |
| 5 | Relative group DN: `cn=developers,ou=groups`; full member value: `uid=chi,ou=people,dc=example,dc=org` |
| 6 | Adding one exact value does not resend a stale snapshot, avoiding overwriting other values |
| 7 | It may be rejected because `member` is MUST in `groupOfNames` |
| 8 | No. You must inspect the actual diff, especially when the adapter works on a stale snapshot |
| 9 | No. The original ADD may have succeeded with its response lost, or another actor may have added the value |
| 10 | Operation must be ADD/REMOVE, attribute name correct, REMOVE includes a specific value, not REPLACE or an empty REMOVE |

### Coding Exercise

Complete the two modification items below **without using REPLACE**:

~~~java
// Add exactly one phone number:
ModificationItem add = new ModificationItem(
        /* operation */, /* Attribute */);

// Remove exactly one phone number:
ModificationItem remove = new ModificationItem(
        /* operation */, /* Attribute */);
~~~

Solution:

~~~java
ModificationItem add = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", newPhone));

ModificationItem remove = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", oldPhone));
~~~

Then call `ldapTemplate.modifyAttributes(dn, new ModificationItem[]{add})` or use `remove` in a **separate request** as intended. Only combine them in a single request when business logic requires both changes together on **one entry** and the state/schema have been verified.

## 17. Pre-Production Checklist

- [ ] Clearly distinguish between **adding one value**, **removing one value**, or **replacing the entire set**.
- [ ] When preserving other values, prefer `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` with specific values.
- [ ] Never send `REMOVE_ATTRIBUTE` with an empty `BasicAttribute` when you only want to delete one element.
- [ ] Do not use `setAttributeValues(...)` or `REPLACE_ATTRIBUTE` from a stale snapshot when business logic does not own the entire set.
- [ ] If using `DirContextAdapter`, inspect `getModificationItems()` and the actual impact before writing.
- [ ] Verify `SINGLE-VALUE`, `MUST`, syntax, and matching rules of the attribute per schema.
- [ ] Understand group rules: `member` is normally modified on the group entry; `memberOf` may be a derived attribute.
- [ ] Build target DNs with `LdapNameBuilder`, understanding the difference between relative DNs and full DNs inside `member` values.
- [ ] Check caller permissions, service account ACLs, LDAPS/StartTLS, and secure secret handling.
- [ ] Handle duplicates, missing values, schema violations, timeouts, and indeterminate write outcomes separately.
- [ ] Unit test exact `ModificationItem` details; integration test that unrelated values are preserved.
- [ ] Implement concurrency control if the application must replace the entire value set from a snapshot.

## 18. Key Takeaways

- **A multi-valued LDAP attribute is a set of values**, not a single String. Reading one element and writing back with REPLACE can lose data.
- **`ADD_ATTRIBUTE` with one value** appends that value; **`REMOVE_ATTRIBUTE` with one value** removes only that value. **`REPLACE_ATTRIBUTE`** replaces the value set and must be used intentionally.
- **REMOVE with an empty value set** can delete **the entire attribute** — this is the biggest pitfall when trying to remove just one element.
- `LdapTemplate.modifyAttributes(Name, ModificationItem[])` expresses value-level changes accurately. `DirContextAdapter` is convenient for local edits, but inspect `getModificationItems()`, especially when concurrency matters.
- **Schema and ACLs determine validity**. For instance, `groupOfNames` requires `member`; not every group allows an empty member list.
- **A single Modify request can be atomic on one entry**, but does not provide cross-request transactions or prevent all race conditions.
- Use a **lab LDAP server** to verify real behavior, TLS connections with verified certificates, and least-privilege accounts. Never modify production groups or directories just to test code.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Java SE 17 — JNDI ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html)
- [Java SE 17 — JNDI DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [RFC 4511 — LDAP Modify operation](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
