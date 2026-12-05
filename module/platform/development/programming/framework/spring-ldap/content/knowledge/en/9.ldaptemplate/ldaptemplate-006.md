# Modifying Attributes with `ModificationItem` in Spring LDAP

## 1. Problem: Updating an Entry Without Recreating the Account

In applications using **Spring LDAP**, updating user information usually involves only the **attributes** of an existing entry: updating an email address, adding a phone number, removing an old note, or adjusting values of a multivalued attribute. You should not delete and recreate the entire entry just to make these small updates.

Example entry in a directory service:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84 28 1111 2222
description: active
description: onboarding
~~~

The application may need to:

- **Replace** the email with `alice.new@example.org`.
- **Add** the phone number `+84 28 3333 4444`, keeping the existing number if the schema allows multiple values.
- **Remove** specifically the `onboarding` value from `description`, while keeping `active`.

In Spring LDAP, `LdapTemplate.modifyAttributes(...)` combined with a JNDI **`ModificationItem[]`** array is the direct way to send these changes to the server.

This lesson belongs to the **LdapTemplate** chapter and focuses on the LDAP **Modify** operation. We will distinguish the three operations **ADD**, **REPLACE**, and **REMOVE**, understand application order and atomicity within a Modify request, construct DNs safely, check schemas/ACLs, handle exceptions, and test against a test LDAP directory.

> **Distinction:** modifying attributes with **Modify** is not renaming an entry with **Modify DN**. If you need to move `uid=alice,ou=people,...` to `ou=alumni` or change the `uid=alice` RDN, use the appropriate `rename` operation rather than just editing `uid` in a `ModificationItem` array.

## 2. Three Components Making Up a Modify Operation

In Java/JNDI, an attribute modification is represented as:

~~~java
new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("mail", "alice.new@example.org")
);
~~~

Key parts:

| Component | Role | Example |
| --- | --- | --- |
| `ModificationItem` | A single attribute modification operation | Replace the `mail` value |
| Operation code `DirContext.*_ATTRIBUTE` | Selects add, replace, or remove | `REPLACE_ATTRIBUTE` |
| `BasicAttribute` | Holds the attribute name and affected values | `new BasicAttribute("mail", "...")` |
| `ModificationItem[]` | List of operations sent for the same entry | Replace `mail`, add `telephoneNumber` |
| Target DN | Identifies the entry being modified | `uid=alice,ou=people` relative to base |
| `LdapTemplate.modifyAttributes(dn, items)` | Sends the LDAP Modify request | Returns after server processing or throws an exception |

Two types involved in attribute modification—`javax.naming.directory.ModificationItem` and `javax.naming.directory.BasicAttribute`—belong to **JNDI**. `LdapTemplate` belongs to **Spring LDAP**, using them to interact with the server without business code manually opening and closing `DirContext`.

### 2.1. ADD_ATTRIBUTE: Adding an Attribute or Value

~~~java
ModificationItem addPhone = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("telephoneNumber", "+84 28 3333 4444")
);
~~~

If the entry does not yet have `telephoneNumber`, the operation can create the attribute with that value. If the entry already has a **multivalued** attribute, ADD can append the new value without removing existing ones.

However:

- If the attribute is **SINGLE-VALUE**, adding a second value may be rejected.
- If the value already exists, the server may return `attributeOrValueExists` (LDAP result code **20**).
- If the attribute is not allowed by the object class, or the value has invalid syntax, the server rejects it per schema.

**ADD does not mean "upsert regardless of state".** To make results safely repeatable, you must know the current state, schema policies, and how already-present values are handled.

### 2.2. REPLACE_ATTRIBUTE: Replacing the Entire Value Set of an Attribute

~~~java
ModificationItem replaceMail = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("mail", "alice.new@example.org")
);
~~~

`REPLACE_ATTRIBUTE` sets the value set of `mail` to the values supplied in `BasicAttribute`. For a multivalued attribute, **replace can wipe out old values that you do not resend**.

For example, if an entry currently has two `telephoneNumber` values and you replace with one value, the other phone number can be lost. If the intent is only to add a new number, `ADD_ATTRIBUTE` is the right choice.

### 2.3. REMOVE_ATTRIBUTE: Removing One Value or the Entire Attribute

**Removing a specific value** from a multivalued attribute:

~~~java
ModificationItem removeOneNote = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("description", "onboarding")
);
~~~

**Removing the entire attribute** (without supplying a value):

~~~java
ModificationItem removeAllNotes = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("description")
);
~~~

In the first case, the entry can still keep `description: active`. In the second case, all `description` values are removed if the operation is valid.

If asked to remove a **non-existent** value or attribute, the server may return `noSuchAttribute` (LDAP result code **16**). If removing a required (`MUST`) attribute or an RDN-participating value in a disallowed way, the server may return a schema/naming error instead of removing it.

### 2.4. Quick Decision Table

| Need | Operation Code | Common Pitfall |
| --- | --- | --- |
| Add a second phone number | `ADD_ATTRIBUTE` | Attribute may only allow a single value |
| Replace existing email address | `REPLACE_ATTRIBUTE` | All existing values of the attribute may be replaced |
| Remove a specific note | `REMOVE_ATTRIBUTE` + `BasicAttribute(id, value)` | The value to remove must exist |
| Remove all optional notes | `REMOVE_ATTRIBUTE` + `BasicAttribute(id)` | Never remove a `MUST` attribute |
| Change a UID used in the RDN | **Modify DN / `rename`** | Not a case for plain `ModificationItem` |
| Create a new user | **LDAP Add / `bind`** | New DN must not already exist |

## 3. Configuring LdapTemplate and ContextSource

`LdapTemplate` acquires contexts via `ContextSource`, executes operations, and manages resource lifecycles. Example Spring application using a bind account with appropriate permissions in a test OU:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

**Three components to distinguish**:

- **Server URL:** `ldaps://ldap.example.org:636` is the TLS-enabled endpoint.
- **Base DN:** `dc=example,dc=org` is the prefix/root that the template uses to resolve relative DNs.
- **Bind DN:** identity of the service account, such as `cn=directory-editor,ou=system,dc=example,dc=org`, not the name of the entry being modified.

With this base, the relative DN `uid=alice,ou=people` resolves to `uid=alice,ou=people,dc=example,dc=org`.

Never embed passwords directly in source code or committed files. Environment variables or secret managers must be managed securely; LDAPS must verify certificates and hostnames. Creating beans successfully does not prove the LDAP server will accept the bind or write operations.

## 4. Complete Example: Replacing Email with ModificationItem

Below is a repository class with a simple function: replacing the email of an entry with a given `uid`. The entry is assumed to sit directly under `ou=people` and have the `mail` attribute allowed by its object class.

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectoryRepository {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceMail(String uid, String newMail) {
        if (uid == null || uid.isBlank()
                || newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException(
                    "uid and mail must not be blank");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem[] changes = {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("mail", newMail)
            )
        };

        ldapTemplate.modifyAttributes(relativeDn, changes);
    }
}
~~~

A call:

~~~java
personDirectoryRepository.replaceMail(
        "alice",
        "alice.new@example.org"
);
~~~

asks the server to update the entry:

~~~text
Target DN: uid=alice,ou=people,dc=example,dc=org
Operation: REPLACE_ATTRIBUTE
Attribute: mail
New value: alice.new@example.org
~~~

**Safe DN construction:** `LdapNameBuilder.add("uid", uid)` handles DN escaping for RDN values; avoid concatenating strings like `"uid=" + uid + ",ou=people"` when `uid` may contain special characters.

**Data validation:** the builder handles DN structure, not validating email format per business rules, UID uniqueness, entry existence, or write permissions. In a directory where users reside deeper across multiple OUs, do not assume every UID sits directly under `ou=people`: search for the actual DN or design branches according to your infrastructure model.

## 5. Adding and Removing Values: Examples with Multivalued Attributes

### 5.1. Adding a Phone Number While Keeping Old Ones

~~~java
public void addPhone(String uid, String phone) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone)
        )
    };

    ldapTemplate.modifyAttributes(relativeDn, changes);
}
~~~

This is an additional method inside the repository class from the previous section, with the same imports. In a data model with multivalued `telephoneNumber`, the new number is added without replacing old numbers. For other systems or extended schemas, verify value-count rules and phone number formatting.

### 5.2. Removing One Note While Keeping Others

~~~java
public void removeNoteValue(String uid, String noteToRemove) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("description", noteToRemove)
        )
    };

    ldapTemplate.modifyAttributes(relativeDn, changes);
}
~~~

If the entry has two values `description: active` and `description: onboarding`, calling `removeNoteValue("alice", "onboarding")` removes **only** `onboarding`. If the value does not exist, the server may reject the request rather than silently succeeding.

### 5.3. Removing an Entire Optional Attribute

~~~java
ModificationItem deleteDescription = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("description")
);
ldapTemplate.modifyAttributes(relativeDn,
        new ModificationItem[] {deleteDescription});
~~~

This snippet assumes a valid `relativeDn` and the repository's `ldapTemplate` are available. Use this only when `description` is **not required** by the schema and business logic truly intends to delete all values. For `cn` or `sn` required by the `person` object class, deleting all values can trigger `objectClassViolation`.

## 6. Combining Multiple Changes in a Single Call

An LDAP Modify request can carry an **ordered list of changes** targeting the **same entry**. This is one major reason to use `ModificationItem[]` rather than calling the template separately for each attribute.

Suppose Alice's entry already contains:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
mail: alice@example.org
telephoneNumber: +84 28 1111 2222
description: active
description: onboarding
~~~

You can replace the email, add a second phone number, and remove specifically the `onboarding` note:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "alice")
        .build();

ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "alice.new@example.org")
    ),
    new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", "+84 28 3333 4444")
    ),
    new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("description", "onboarding")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
~~~

When the schema, ACLs, and initial state meet preconditions, the expected result is:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
mail: alice.new@example.org
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
description: active
~~~

### 6.1. Order of Changes Matters

Per LDAP Modify semantics, modifications inside one request are processed **in the order they appear**. Thus, for the same attribute, the behavior of `REMOVE_ATTRIBUTE` followed by `ADD_ATTRIBUTE` can differ from `ADD_ATTRIBUTE` followed by `REMOVE_ATTRIBUTE`, especially with duplicate values or single-valued attributes.

Do not reorder `ModificationItem` entries arbitrarily, nor build the array from a structure with unstable iteration order when dependencies exist.

### 6.2. Atomicity of a Single LDAP Modify Request

LDAP requires **the entire list of modifications in a single Modify request to execute atomically on that entry**: in principle, if one modification is invalid, the request must not partially apply the remaining changes of that same request.

This **differs** from calling:

~~~java
ldapTemplate.modifyAttributes(dn, emailChanges);
ldapTemplate.modifyAttributes(dn, phoneChanges);
ldapTemplate.modifyAttributes(dn, noteChanges);
~~~

Those three calls issue **three independent requests**. If the second or third call fails, changes from earlier calls may already be persisted.

Even though one request on one entry is atomic, **do not assume** Spring LDAP creates a transaction spanning multiple LDAP entries, a SQL database, caches, and external APIs. Nor should you automatically conclude an operation failed if the network drops after sending the request but before receiving the response; re-read the actual state.

### 6.3. Batching Does Not Replace Data Validation

If `description: onboarding` does not exist, the REMOVE step may be rejected and the atomic request will neither update the email nor add the phone number. If the user genuinely wants to remove a note "if present", the application must explicitly design **preconditions and idempotency policies** rather than assuming every LDAP server ignores errors when deleting non-existent values.

## 7. Comparing with LDIF and the ldapmodify Tool

An easy way to learn is comparing `ModificationItem[]` with **`changetype: modify`** LDIF. Assuming the entry starts with the preconditions from Section 6, `update-alice.ldif` can contain:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: alice.new@example.org
-
add: telephoneNumber
telephoneNumber: +84 28 3333 4444
-
delete: description
description: onboarding
~~~

Notice the `-` lines separating each modification. `replace`, `add`, and `delete` in this LDIF correspond to the three `DirContext` operation codes in Java. Both describe the exact same LDAP Modify request against the target entry.

On a dedicated test directory, you can run:

~~~bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -f update-alice.ldif
~~~

- `-H`: LDAP server URL over TLS.
- `-D`: DN of the account **with permission to modify the entry**.
- `-W`: prompt for password instead of putting it directly on the command line.
- `-f`: LDIF file containing the modification request.

Then verify:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn mail telephoneNumber description
~~~

Data and DNs are examples; do not run directly on a production directory. The server schema must support `mail`, `telephoneNumber`, and `description` for the entry's object classes, and the bind account must have appropriate permissions.

## 8. Reading Back Results After Modify

`LdapTemplate.modifyAttributes(...)` submits the operation and does not return an object containing the updated entry. If business logic needs to confirm the actual persisted values, **look up the entry again**.

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "alice")
        .build();

String currentMail = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attributes -> {
            Attribute mail = attributes.get("mail");
            return mail == null ? null : String.valueOf(mail.get());
        }
);

// Compare currentMail with the newly requested value.
~~~

If verifying **multivalued attributes**, do not read only `Attribute.get()` and assume it represents all values. Iterate `getAll()` and close `NamingEnumeration` if needed. Readback results also depend on read permissions: an account might be permitted to write an attribute yet lack ACL permission to read it back.

### 8.1. Why Lookup Before Modify Is Not Enough

A method can inspect an entry before modifying it, yet between the two calls **another actor can update the entry**. This is a race condition. For instance, an application reads the old `telephoneNumber`, prepares to replace the entire set, and meanwhile another request adds a new number: the subsequent replace call may wipe out the other request's change.

Solutions depend on the data model and server: choose `ADD_ATTRIBUTE` or `REMOVE_ATTRIBUTE` for incremental edits instead of overwriting everything; use concurrency controls / LDAP assertion controls where supported; or design an update workflow with conflict detection and resolution. Never treat "read, modify, write" as a transaction simply because both calls use the same `LdapTemplate`.

## 9. Schema, DN, and Write Permissions: Three Independent Conditions

### 9.1. Modify Only Attributes Permitted by objectClass

For example, `inetOrgPerson` inherits `person` with required attributes such as `cn` and `sn`, and may allow `mail` and `telephoneNumber`. However, the server's actual schema and overlays remain the authoritative source.

| Operation | Risk | Potential Error |
| --- | --- | --- |
| Remove all `sn` values from a `person` entry | Violates `MUST` attribute | `objectClassViolation` (65) |
| Add a second value to a `SINGLE-VALUE` attribute | Exceeds allowed value count | `constraintViolation` (19) or equivalent code |
| Add an attribute not defined in the schema | Attribute type does not exist | `undefinedAttributeType` (17) |
| Write a value with invalid syntax | Violates `SYNTAX` | `invalidAttributeSyntax` (21) |
| Write a defined attribute disallowed by the object class | Invalid entry structure | `objectClassViolation` (65) |
| Remove an RDN value in a forbidden way | Violates naming rules | `notAllowedOnRDN` (67) or naming error |
| Modify a server-managed read-only attribute | Violates server policy | Server-dependent code, e.g. `constraintViolation` or `unwillingToPerform` |

**Operational** attributes such as `createTimestamp`, `modifyTimestamp`, and `entryUUID` are normally managed by the server and are not arbitrarily writable fields. Sensitive attributes like `userPassword` require separate authentication policies, permissions, and transport protection. Never log passwords or test changing real users' credentials.

### 9.2. The DN Must Be Exact, Even When Filters Are Right

`modifyAttributes` operates on a **specific target DN**; it does not use a search scope or filter to locate the entry. With `LdapContextSource.setBase("dc=example,dc=org")`, DNs passed to the template are typically **relative** to that suffix.

~~~text
ContextSource base = dc=example,dc=org
Passed DN          = uid=alice,ou=people
Effective DN       = uid=alice,ou=people,dc=example,dc=org
~~~

If users can reside deeper under `ou=engineering`, the DN will differ. When you need to locate the entry first, search with the right base, scope, and filter; then operate on the **resolved actual DN** of the entry. Do not take a `uid` and guess its OU path if the directory lacks a fixed placement rule.

### 9.3. ACLs Are Enforced by the Server

`LdapTemplate` does not decide write permissions. Even if the Java method exists and the connection bind succeeds, the server can reject modifications. Good design separates:

- **Reader**: a read-only identity for searching users and groups.
- **Editor**: an identity permitted to modify **only the specific OUs and attributes** required.

Even when calling `ContextSource.getReadWriteContext()`, a reader account is never automatically granted write privileges. When Spring defines two `LdapTemplate` beans, name them and use `@Qualifier` so write repositories use the proper account.

## 10. Data Escaping and Security in Modify Operations

Three categories of values are easily confused:

1. **DN/RDN**: built using `LdapNameBuilder` or standard DN-handling utilities.
2. **LDAP filter**: built using `LdapQueryBuilder` or filter classes to escape search criteria.
3. **Attribute values**: passed via `BasicAttribute`, not as a filter/DN syntax fragment concatenated from strings.

Example:

~~~java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userProvidedUid)
        .build();

ModificationItem item = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", userProvidedMail)
);
~~~

Do not manually join DNs with commas or apply filter-escaping syntax to attribute values. However, passing raw values to `BasicAttribute` **does not replace validation**: restrict editable attribute names with an allowlist, validate types/lengths, check user authorization, constrain updatable branches, and guard against unintended overwrites.

An endpoint letting clients pick arbitrary attribute names and invoke `REPLACE_ATTRIBUTE` is a dangerous design: a user could try modifying `objectClass`, password attributes, group memberships, or administrative fields if ACLs are overly permissive. Use dedicated service methods like `replaceMail`, `addPhone`, and `removeNoteValue` with least privilege.

**Transport security:** when using LDAPS or StartTLS, verify certificates and hostnames. Setting an `ldap://` URL alone does not enable StartTLS automatically; never send simple bind passwords over an unprotected network. Pooling can help performance, yet you must verify bind identity compatibility, StartTLS compatibility, and context return behavior; pooling does not replace ACLs.

## 11. Classifying Errors When Modifying Attributes

| LDAP Result Code | Common Name | Causes to Check |
| --- | --- | --- |
| **16** | `noSuchAttribute` | Removing a non-existent value or attribute |
| **17** | `undefinedAttributeType` | Attribute name is not defined |
| **19** | `constraintViolation` | Violates `SINGLE-VALUE` or extra constraints |
| **20** | `attributeOrValueExists` | Adding a value that already exists |
| **21** | `invalidAttributeSyntax` | Format mismatch against schema |
| **32** | `noSuchObject` | Target/base DN does not exist or is invisible |
| **50** | `insufficientAccessRights` | Bind identity lacks modify permissions |
| **53** | `unwillingToPerform` | Server refuses per policy |
| **65** | `objectClassViolation` | Violates object class / `MUST` / `MAY` |
| **67** | `notAllowedOnRDN` | Forbidden modification to an RDN value |

Exact codes and messages may vary by server and policy. Spring LDAP translates many JNDI errors into framework exceptions, yet the application still needs to distinguish:

- **Business validation**: missing email input, invalid UID.
- **DN not found**: wrong target DN or renamed entry.
- **Schema violation**: invalid new data.
- **ACL**: connected successfully, but insufficient write permissions.
- **Connection/TLS/timeout**: infrastructure error, not equivalent to "entry not found".

Never catch all exceptions and return HTTP "success" or "not found". Nor should you return verbatim diagnostic messages containing internal DNs or sensitive info to end users. Logs should capture error codes, operation types, and correlation IDs while minimizing personal data and never logging credentials.

### 11.1. Caution When Retrying

`REPLACE_ATTRIBUTE` with the same value can be easier to reason about than a non-idempotent `ADD_ATTRIBUTE` operation. Still, if the server processed the request while the response was lost on the network, the client does not know the actual state. Re-read the entry and compare values before deciding to retry. With `ADD`, retrying after the value was already added may return `attributeOrValueExists`, which does not mean the first attempt failed.

## 12. Testing on a Test LDAP Directory

Use a dedicated directory with a schema close to the target environment, an OU containing fake data, and accounts with explicitly scoped permissions. Never operate on real accounts or escalate production privileges just to bypass an error.

### 12.1. Test Case Matrix

| Case | Precondition | Expected Outcome |
| --- | --- | --- |
| Replace mail | Entry has old mail, editor allowed to modify | New mail appears, old mail is replaced |
| Add phone | Attribute allows multiple values, new number absent | Keeps old number and adds new number |
| Remove one description | Entry has `active` and `onboarding` | Removes `onboarding`, keeps `active` |
| Remove entire description | Schema does not require description | `description` attribute is gone |
| Remove required `sn` | Entry has `person` class | Server rejects; existing data stays intact |
| Add duplicate value | Value already exists | Typically rejected or returns appropriate error |
| Multi-change with one bad step | Single Modify request changing email + removing absent value | No partial application within the **same request** |
| Reader attempts modify | Reader lacks write permissions | Server blocks; entry unchanged |
| Invalid DN | Entry does not exist | Object-not-found error or corresponding behavior |
| Network drop during modify | Server/network interrupted | Must re-read state before retrying |

### 12.2. Illustrative JUnit 5 Test Code

Assuming a real `LdapTemplate` pointing to a **test** LDAP server, with entry `training-01` already created and matching schema/ACLs:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PersonModifyIntegrationTest {
    private final LdapTemplate template;

    // Receive test template from the project's configuration or fixture.
    PersonModifyIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void replaceMailAndReadBack() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "training-01")
                .build();

        template.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("mail", "training-01@example.org"))
        });

        String actual = template.lookup(dn,
                (AttributesMapper<String>) attrs -> {
                    Attribute mail = attrs.get("mail");
                    return mail == null ? null : String.valueOf(mail.get());
                });

        assertEquals("training-01@example.org", actual);
    }
}
~~~

This is a **test skeleton**: the constructor must be supplied with the right bean/fixture by your project's test framework; create and clean up test entries for repeatable runs. Do not mistake an illustrative snippet for a standalone integration test suite before configuring an LDAP server, schema, and permissions.

### 12.3. Step-by-Step Practice Exercise

1. Create an OU and entry `uid=training-01` in the test directory using an authorized account; verify `objectClass`, `cn`, `sn`, `mail`, `telephoneNumber`, and `description`.
2. With `ldapsearch`, read the initial state and record the full DN.
3. Implement `replaceMail` using `REPLACE_ATTRIBUTE`; call `modifyAttributes` and look up the entry again.
4. Use `ADD_ATTRIBUTE` to add a phone number, then read all `telephoneNumber` values to verify the old number was not lost.
5. Use `REMOVE_ATTRIBUTE` to remove exactly one `description` value, then try removing the entire attribute.
6. Combine all three operations into one `ModificationItem[]`, intentionally choosing a non-existent value to remove. Verify **no partial changes** occur on other attributes.
7. Try removing `sn` and record the schema error; try modifying with a reader account and distinguish the ACL error.
8. Test a UID containing characters requiring DN escaping, using `LdapNameBuilder` instead of string concatenation.
9. Use LDAPS with certificate verification, avoid putting passwords in code/logs, and verify behavior when operations time out.
10. Write a report summarizing the differences between ADD, REPLACE, and REMOVE, and when to use Modify DN instead of Modify.

### Self-Check Questions

1. What is the main difference between `ADD_ATTRIBUTE` and `REPLACE_ATTRIBUTE` for a multivalued attribute?
2. How do `new BasicAttribute("description", "onboarding")` and `new BasicAttribute("description")` create two different REMOVE requests?
3. Why is `ModificationItem[]` ordered, and why is a single multi-modification request considered atomic on a single entry?
4. Why are three consecutive `modifyAttributes` calls not a multi-step transaction?
5. When `ContextSource` has base `dc=example,dc=org`, which DN should be passed to the template to modify `uid=alice` in `ou=people`?
6. Why should you not delete `sn` on an `inetOrgPerson` entry, or modify an RDN-participating `uid` via regular Modify?
7. If you retry an ADD operation after a timeout, why might you receive a duplicate-value error?
8. Why does a valid TLS connection not prove the account has permission to modify an entry?

## 13. Summary

`LdapTemplate.modifyAttributes(Name, ModificationItem[])` is the core API for **modifying attributes of an existing LDAP entry**. `ModificationItem` pairs `BasicAttribute` with three JNDI operation codes: **ADD** to add an attribute or value, **REPLACE** to replace the value set, and **REMOVE** to remove one value or the entire attribute. A single LDAP Modify request applies its list of changes **in order and atomically on that same entry**, yet does not automatically create a transaction across multiple requests or external systems. When using Spring LDAP, build DNs with `LdapNameBuilder`, understand the `ContextSource` base, and verify schemas, ACLs, multivalued attributes, and readback results. Combining verified LDAPS/StartTLS, least privilege, proper error handling, and realistic testing keeps LDAP updates accurate, safe, and maintainable.
