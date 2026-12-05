# Renaming Entries and Changing RDNs in Spring LDAP

## 1. The Problem: Changing a Display Name or Changing the Entry's Address?

In an LDAP directory service, every **entry** is identified by a **Distinguished Name (DN)**. The DN indicates the entry's position in the directory tree. The entry's own name portion relative to its parent entry is the **Relative Distinguished Name (RDN)**. When managing accounts, groups, or organizational units, developers often face requests such as "rename a user," "rename a group," or "move a user to another department." Before writing code, you must determine which operation is actually required.

For example, the following entry belongs to the `dc=example,dc=org` namespace:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

Here:

- **Full DN:** `uid=alice,ou=people,dc=example,dc=org`.
- **Current RDN:** `uid=alice`, distinguishing this entry from other entries sharing the parent `ou=people,dc=example,dc=org`.
- **Parent DN:** `ou=people,dc=example,dc=org`.
- **`cn` attribute:** `Alice Nguyen`, which is a data value; `cn` is not part of the entry's RDN in this example.

If you only change the display name `cn` to `Alice Tran`, the DN does not change. If you change the RDN from `uid=alice` to `uid=alice.tran`, the DN **changes** even though the entry stays under `ou=people`. If you move the entry to `ou=alumni`, the DN also changes even while keeping the RDN `uid=alice`.

| Request | Appropriate operation | Does the DN change? |
| --- | --- | --- |
| Change display name `cn`, keeping `uid` as the RDN | `modifyAttributes` | No |
| Rename `uid=alice` to `uid=alice.tran` within the same OU | LDAP **Modify DN** (rename RDN) | Yes |
| Move `uid=alice` from `ou=people` to `ou=alumni` | LDAP **Modify DN** with a new parent (move) | Yes |
| Change both the RDN and the parent OU | LDAP **Modify DN** with a new RDN and new parent | Yes |
| Change `cn` when the RDN itself is `cn=Alice Nguyen` | Consider **rename RDN**, not just modifying attributes | Usually yes |

**Key point:** changing an identifying attribute inside an entry and changing the entry's location/name in the LDAP tree are two distinct operations. That is why Spring LDAP provides `LdapTemplate.rename(...)` alongside `modifyAttributes(...)`.

## 2. How LDAP Modify DN Works

The LDAP protocol defines the **Modify DN** operation to change an entry's RDN and, if supported by the server, move the entry under a new parent. Notable components of the request include:

| Component | Role | Example |
| --- | --- | --- |
| `entry` | Old DN to be changed | `uid=alice,ou=people,dc=example,dc=org` |
| `newrdn` | New RDN of the entry | `uid=alice.tran` |
| `deleteoldrdn` | Whether to remove old RDN values from the corresponding attribute | `1` (yes) or `0` (retain if valid) |
| `newSuperior` | DN of the new parent entry, if moving location | `ou=alumni,dc=example,dc=org` |

This operation is **different** from LDAP Modify (updating an attribute set). The LDIF syntax for an RDN rename is:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=alice.tran
deleteoldrdn: 1
```

Expected result when accepted by the server:

```ldif
dn: uid=alice.tran,ou=people,dc=example,dc=org
uid: alice.tran
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

With `deleteoldrdn: 1`, the server attempts to remove the old naming value (`alice`) from the `uid` attribute and ensure the new value (`alice.tran`) is present in the entry, subject to schema and server rules. With `deleteoldrdn: 0`, the old RDN value may be retained as an additional attribute value, **if permitted by the schema**. Do not assume every LDAP vendor lets you retain or delete values arbitrarily, especially for single-valued or required attributes.

To move the entry into another OU after renaming the RDN, LDIF adds `newsuperior`:

```ldif
dn: uid=alice.tran,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=alice.tran
deleteoldrdn: 1
newsuperior: ou=alumni,dc=example,dc=org
```

Upon success, the DN becomes `uid=alice.tran,ou=alumni,dc=example,dc=org`. In the second example, the RDN stays unchanged, while the parent changes. `newSuperior` must be a DN recognized by the server and requires appropriate permissions. Some servers do not support moving entries across naming contexts or restrict renaming entries that have children.

### 2.1. An RDN Can Have Multiple Components

Not every RDN has only one `attribute=value` pair. A **multi-valued RDN** can look like `cn=Alice+uid=alice`. Here `+` joins multiple *attribute-value assertions* within the same RDN; it differs from `,`, which separates RDNs in a DN. Changing a multi-valued RDN requires preserving all necessary components and complying with the schema, rather than using manual string slicing or concatenation.

## 3. Changing an RDN with `LdapTemplate.rename(...)`

In Spring LDAP, `LdapTemplate.rename(oldDn, newDn)` expresses **renaming/moving an entry's DN**. DNs passed to the template are typically interpreted relative to `ContextSource`'s base. `LdapTemplate` executes the call through the underlying LDAP context and translates errors into appropriate Spring LDAP exceptions.

### 3.1. Configuring `ContextSource`

The example below uses Spring LDAP in a Spring application with the bind password loaded from environment configuration. The `ldaps://` endpoint assumes the server presents a valid TLS certificate and the application trusts that certificate.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class LdapConfiguration {

    @Bean
    LdapContextSource contextSource(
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
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

```yaml
# application.yml: use test values; do not write passwords directly into the file
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

The `bind-dn` account must have permission to rename within the target data region. **The bind DN is not the base DN**, and being able to read an entry does not mean the account is permitted to rename it.

### 3.2. Building DNs with `LdapNameBuilder` Instead of String Concatenation

Renaming a UID used as the RDN within the same `ou=people`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
class DirectoryAccountService {
    private final LdapTemplate ldapTemplate;

    DirectoryAccountService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    void renameUid(String oldUid, String newUid) {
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

When `app.ldap.base = dc=example,dc=org`, calling `renameUid("alice", "alice.tran")` corresponds to:

```text
Old DN: uid=alice,ou=people,dc=example,dc=org
New DN: uid=alice.tran,ou=people,dc=example,dc=org
```

`LdapNameBuilder` constructs and escapes the DN structure in context; for example, if an RDN based on `cn` contains a comma, pass the **raw value** to `.add("cn", rawName)` instead of manually inserting backslashes into a DN string.

The method above assumes `oldUid` and `newUid` have already been validated against business rules, such as non-empty checks and valid length. The builder handles DN syntax; it **does not decide** which UIDs the system permits, whether the caller has permission to rename, or whether the new name already exists.

### 3.3. Distinguishing RDN Changes from Modifying Non-DN Attributes

In an entry with DN `uid=alice,...`, changing `cn` does not require a rename:

```java
import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.directory.BasicAttribute;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "alice")
        .build();

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("cn", "Alice Tran")
    )
};
ldapTemplate.modifyAttributes(dn, changes);
```

This `modifyAttributes` snippet assumes it sits in a class with `ldapTemplate` configured as above. When it succeeds, the entry keeps its DN `uid=alice,ou=people,dc=example,dc=org`. If the RDN were `cn=Alice Nguyen`, changing `cn` via `modifyAttributes` alone could be rejected by the server or violate the constraint between the name and data. In that case, consider **Modify DN**.

### 3.4. `deleteOldRdn`: What Should You Check?

At the protocol level, Modify DN has a `deleteoldrdn` flag. `LdapTemplate.rename(...)` lets you invoke the DN-change operation, yet does not expose a `deleteOldRdn` parameter directly on the `rename(oldDn, newDn)` signature shown here. Low-level/JNDI behavior and the server determine how the request is sent, so when business logic cares about preserving the old RDN value, inspect the library version, provider configuration, and entry state after renaming. Do not infer from the new DN that the old attribute value was definitely deleted.

## 4. Moving an Entry to Another Branch (Move)

To move `uid=alice` from OU `people` to OU `alumni`, you can use the same `rename` operation with a new DN under a different parent:

```java
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "alice")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=alumni")
        .add("uid", "alice")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

This snippet assumes `Name`, `LdapNameBuilder`, and `ldapTemplate` are declared as in the previous examples. Even though the API is named `rename`, this change is a **move** because the RDN stays the same while the path to the entry changes.

```text
Before:
  dc=example,dc=org
    ├── ou=people
    │     └── uid=alice
    └── ou=alumni

After:
  dc=example,dc=org
    ├── ou=people
    └── ou=alumni
          └── uid=alice
```

Keep these conditions in mind:

- **The new parent entry must exist.** Changing a DN does not automatically create `ou=alumni`.
- **Server permissions and policies must allow it.** An account allowed to modify attributes does not necessarily have permission to rename DNs or move entries between two OUs.
- **Naming context boundaries may restrict moves.** Do not assume you can move an entry across two domains/partitions with `rename(...)` alone.
- **Entries with children may be restricted.** Changing the DN of an OU or container logically shifts the DN of the entire subtree; support depends on the server, version, and policies.
- **There is no guarantee of automatic updates to external references.** Groups, application configurations, caches, or other systems storing DNs as strings may need updates. Any server-side referential integrity feature, if available, must be verified separately.

In practice, "department transfer" is often just updating an attribute like `department`, whereas an LDAP structural requirement is moving the entry across OUs. Align on the business semantics before choosing the API.

## 5. Testing Operations with LDIF and `ldapmodrdn`

Before integrating into a Spring LDAP application, you can test against a dedicated development LDAP server. Use sample data, an account with explicitly granted permissions, and a TLS connection with certificate verification.

### 5.1. Reading the Existing DN

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn
```

The `-b` and `-s base` flags request reading the exact entry at the specified DN; `-W` prompts for the password interactively instead of placing it in command history.

### 5.2. Renaming the RDN and Removing Old RDN Values When Allowed

```bash
ldapmodrdn -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -r \
  "uid=alice,ou=people,dc=example,dc=org" \
  "uid=alice.tran"
```

In OpenLDAP's `ldapmodrdn` tool, `-r` requests deleting the old RDN values during the rename operation. Without `-r`, how the tool handles keeping old values depends on the version and schema. To avoid surprises, always read back both the DN and the naming attributes after the operation.

### 5.3. Moving to Another OU

For example, after renaming the RDN, you can test moving to `ou=alumni`:

```bash
ldapmodrdn -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -r -s "ou=alumni,dc=example,dc=org" \
  "uid=alice.tran,ou=people,dc=example,dc=org" \
  "uid=alice.tran"
```

With `ldapmodrdn`, the `-s` option specifies the **new superior** (new parent entry), which differs from `-s base` or `-s sub` in `ldapsearch` (search scope). The two tools use `-s` for different purposes. The server may reject a move if configuration or ACLs disallow it.

### 5.4. Verifying Post-Conditions

After renaming, look up both the **old DN** and the **new DN**, rather than only searching by UID. If the retain-old-RDN-value flag is in use, a filter query like `(uid=alice)` may still match the renamed entry even though the DN `uid=alice,...` no longer exists. Also inspect the entry's attributes and any DN references from related systems.

## 6. Building DNs Safely and Understanding Business Risks

### 6.1. Special Characters in RDNs

DNs have their own LDAP escaping syntax. Characters such as commas, plus signs, equals signs, backslashes, or spaces in sensitive positions can change the meaning of a DN if concatenated manually.

```java
Name renamedDn = LdapNameBuilder.newInstance("ou=people")
        .add("cn", "Nguyen, Alice")
        .build();
```

The builder takes the **value** `Nguyen, Alice` and generates a DN with appropriate RDN escaping. Avoid writing `"cn=" + userInput + ",ou=people"`, and do not apply **LDAP filter** escaping to a **DN**: they are two different grammars.

When comparing DNs, parse them into `Name`/`LdapName` and use comparison methods aligned with the relevant naming rules rather than splitting strings on commas. For instance, the escaped comma in `cn=Nguyen\, Alice` is part of the RDN value, not a delimiter to the parent entry.

### 6.2. Rename Does Not Change Business Identity in Every System

A DN is the entry's location name in the directory, yet many applications also use other attributes as identity keys, such as `employeeNumber`, `entryUUID` (if provided by the server), or a system-specific identifier. When renaming a `uid` used as the RDN:

- The DN certainly must change; the attribute participating in the RDN must be schema-compatible.
- Application links storing the **old DN** must be audited; automatic reference updates depend on the server and data type.
- Login conventions may use `uid`, `userPrincipalName`, or another attribute depending on infrastructure. Do not assume changing the RDN equals changing the login name on every server.
- If the system requires immutable usernames, design a dedicated rename and integration-update workflow; never treat Modify DN as a business-safe change by default.

### 6.3. Checking Name Collisions and Operation Errors

An existing `newDn` typically causes the server to reject the rename. Pre-checking with `lookup` can provide a friendly message, yet does not eliminate **race conditions**: another process might create an entry with that DN right after the check. Therefore, you must still handle exceptions thrown by `rename` itself.

| Scenario | Observation and resolution |
| --- | --- |
| Old DN does not exist | Verify input data and check whether another process already renamed/moved it |
| New DN already exists | Return an appropriate conflict error; do not overwrite the target entry |
| Insufficient permissions | Inspect ACLs on the old entry and new parent; do not escalate bind privileges arbitrarily |
| Schema or naming rule violation | Check attributes used in the RDN, value types, `objectClass`, and server constraints |
| New parent does not exist or move is unsupported | Verify directory tree and server policy; consider a supported migration workflow |
| Timeout / connection drop mid-operation | Do not assume the operation definitely failed; read both old and new DNs before deciding to retry |

**Consistency note:** `LdapTemplate.rename(...)` is a single LDAP call; it does not create a transaction spanning application databases, caches, groups, and external services. If a multi-step workflow is needed, design appropriate verification, state tracking, and recovery mechanisms; do not blindly reverse a rename in reverse order in every situation.

## 7. Testing Rename and Move on a Test Directory

A meaningful integration test should run against an **LDAP test directory** with isolated data and schema/ACLs reasonably close to the target environment. Never run examples directly against real production accounts.

Assuming a test entry `uid=test-user,ou=people,dc=example,dc=org` exists, you can verify in three steps:

1. `lookup(oldDn)` confirms the source entry exists; `lookup(newDn)` confirms no entry exists at the target yet.
2. Call `ldapTemplate.rename(oldDn, newDn)`.
3. `lookup(newDn)` reads the entry back while confirming `lookup(oldDn)` no longer resolves to the old entry. Also inspect the RDN attribute values, since they depend on the actual `deleteOldRdn` behavior.

The following snippet illustrates checking DNs after a rename in a test class that already has `ldapTemplate` and test data:

```java
import javax.naming.Name;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.support.LdapNameBuilder;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "test-user")
        .build();
Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "test-user-renamed")
        .build();

assertNotNull(ldapTemplate.lookup(oldDn));
ldapTemplate.rename(oldDn, newDn);
assertNotNull(ldapTemplate.lookup(newDn));
assertThrows(NameNotFoundException.class,
        () -> ldapTemplate.lookup(oldDn));
```

In a real test suite, create and clean up dedicated entries per test so tests remain repeatable. The exact exception class mapped by Spring LDAP should be confirmed for your library version and test server behavior; the test above illustrates distinguishing source/target DNs rather than guaranteeing identical error codes across every server.

### Scenarios to Add to Your Tests

- New RDN containing commas or special characters, built with `LdapNameBuilder` and verified to preserve the exact value.
- Renaming to an existing DN, ensuring the target entry is not overwritten.
- Moving between two OUs within the same naming context with valid permissions, verifying both old and new DNs.
- Moving when the new parent does not exist, inspecting the error and the source entry's state.
- Binding with a read-only account, confirming `rename` is denied by ACLs and the application leaks no sensitive details.
- Network/TLS failure after sending the command, querying state before retrying.

## 8. Practice: Choosing the Right API for Each Change

A test directory contains these entries:

```text
dc=example,dc=org
  ├── ou=people
  │     ├── uid=alice
  │     └── uid=bob
  ├── ou=alumni
  └── ou=groups
        └── cn=engineering
```

Perform the following tasks in order, using a test account with appropriate permissions:

1. **Change display name:** update Alice's `cn` from `Alice Nguyen` to `Alice Tran` without changing the DN. Identify why `modifyAttributes` is appropriate.
2. **Change RDN:** rename `uid=alice` to `uid=alice.tran` under `ou=people`. Build old/new DNs with `LdapNameBuilder`, call `rename`, and verify the DN again.
3. **Move OU:** move the newly renamed entry to `ou=alumni` while keeping the RDN `uid=alice.tran`. Verify the entry is no longer at the old DN.
4. **Inspect attributes:** read back `uid`, `cn`, `sn`, and `mail` to see which attributes actually changed; do not assume the rule for retaining old RDN values.
5. **Test failures:** try renaming to an already-existing DN, then try with a read-only account. Distinguish a duplicate-DN error from an authorization error.
6. **Verify secure access:** use LDAPS/StartTLS with certificate verification, avoid putting passwords in commands or logs, and verify the base DN in `ContextSource` matches the relative paths passed to the template.

**Self-Check Questions:**

1. Why does updating `cn` not change the DN when the entry's RDN is `uid=alice`?
2. What are the roles of `newrdn`, `deleteoldrdn`, and `newSuperior` in a Modify DN request?
3. When using a `ContextSource` with base `dc=example,dc=org`, which DNs should you pass to `LdapTemplate.rename(...)`?
4. Why might the query `(uid=alice)` still return the entry after its DN was renamed to `uid=alice.tran`?
5. If the connection drops during a rename, why must you read back both the old DN and the new DN before retrying?

## 9. Takeaways

In LDAP, **modifying attributes**, **changing an RDN**, and **moving an entry to a new parent** are distinct requirements. The Modify DN operation handles renaming and repositioning in the tree; Spring LDAP exposes it via `LdapTemplate.rename(oldDn, newDn)` and supports structured DN construction with `LdapNameBuilder`. In real deployments, clarify `deleteOldRdn` behavior, schema, ACLs, base DNs, names with special characters, and DN-dependent references. Using verified TLS connections, handling exceptions by error type, and testing post-conditions on a test directory make entry renames safer and easier to control.
