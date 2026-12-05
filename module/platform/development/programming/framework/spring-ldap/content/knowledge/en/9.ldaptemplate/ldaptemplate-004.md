# Bind, Rebind, and Unbind with LdapTemplate

In Spring LDAP, `bind(...)`, `rebind(...)`, and `unbind(...)` are three fundamental operations for **entries in an LDAP directory tree**: creating new entries, replacing bindings, and deleting entries by Distinguished Name (DN). They originate from JNDI naming conventions, which is why the name `bind` is easily confused with the **LDAP Bind** operation used to authenticate a connection.

This lesson belongs to the **LdapTemplate** chapter of SPRING_LDAP. Learners will prepare DNs and attributes, add employees to the directory, replace and delete entries, distinguish selective attribute updates from binding replacement, handle schema/ACL errors, and safely test write operations on an LDAP server. These DN, schema, and permission principles also apply if an application chooses `LdapClient` or ODM instead of `LdapTemplate`.

## 1. Do Not Confuse the Two Types of "Bind"

An **LDAP protocol Bind** is an operation that authenticates an identity on an LDAP connection, typically using a bind DN and password. Meanwhile, **`LdapTemplate.bind(...)`** is a Java method used to add an entry to the directory.

| API or Operation | Function | When to Use? |
| --- | --- | --- |
| LDAP protocol Bind | Authenticates an identity on a connection | When the application connects using a service account or attempts user authentication |
| `LdapTemplate.bind(...)` | Creates an entry at a specified DN | Creating a new employee, group, or OU |
| `LdapTemplate.rebind(...)` | Replaces the binding/entry at a name with provided data | Only when replacement is intentional and controlled |
| `LdapTemplate.unbind(...)` | Removes an entry from the DIT | Deleting an authorized entry, typically a leaf entry |
| `LdapTemplate.modifyAttributes(...)` | Selectively edits attributes | Changing email, phone number, or status attributes |
| `LdapTemplate.rename(...)` | Changes RDN or moves an entry per server capabilities | Changing an identifying name or OU |

For example, `LdapContextSource` uses the credentials of `cn=app-writer,ou=services,dc=example,dc=org` to **authenticate the connection**. Then the service calls `ldapTemplate.bind(newPerson)` to **add the entry** `uid=binh`; that is a separate business operation.

In particular, **do not call `ldapTemplate.bind(...)` to log in a user**. To verify an end user's password, use `authenticate(...)`, a proper authentication bind, or integrate Spring Security LDAP over a TLS connection.

## 2. DIT Structure for the Examples

Suppose the LDAP server has the tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=an
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-writer
~~~

Employee An's entry looks like:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

| Concept | In the Example | Meaning |
| --- | --- | --- |
| DN | `uid=an,ou=people,dc=example,dc=org` | Full name locating the entry |
| RDN | `uid=an` | Name component distinguishing the entry among siblings |
| Parent | `ou=people,dc=example,dc=org` | Parent entry that must exist before creating a child entry |
| Attributes | `uid`, `cn`, `sn`, `mail` | Data of the entry |
| Object classes | `person`, `inetOrgPerson`, etc. | Define which attributes are mandatory or allowed |

Common standard LDAP schemas require `cn` and `sn` for `person`, making them mandatory for `inetOrgPerson` through inheritance as well. `mail` is typically optional. The `uid` attribute in this example is needed to reflect the `uid=an` RDN, even though it is not `MUST` in the standard `inetOrgPerson` class.

We assume `LdapContextSource` has base DN `dc=example,dc=org`. When calling `LdapTemplate`, the DNs below are written **relative to the base**:

| DN Passed in Java | Full DN on the Server |
| --- | --- |
| `ou=people` | `ou=people,dc=example,dc=org` |
| `uid=an,ou=people` | `uid=an,ou=people,dc=example,dc=org` |
| `uid=binh,ou=people` | `uid=binh,ou=people,dc=example,dc=org` |

Once the base `dc=example,dc=org` is set, do not repeat this suffix in DNs for standard operations; otherwise an invalid DN may be constructed and trigger `noSuchObject`.

## 3. Where These Methods Sit in Spring LDAP

~~~mermaid
flowchart TD
    A["Business Service"] --> B["LdapTemplate"]
    B --> C["ContextSource / LdapContextSource"]
    C --> D["JNDI DirContext"]
    D --> E[("LDAP server")]
    E --> F{"Valid DN, schema, permissions, and policy?"}
    F -->|Yes| G["Create, replace, or delete entry"]
    F -->|No| H["LDAP result code / exception"]
~~~

`ContextSource` is responsible for providing a connection context with the URL, base DN, and bind identity. `LdapTemplate` invokes the corresponding JNDI operation, manages acquiring/releasing the context, and translates many exception types. The **LDAP server** still decides whether the operation is permitted based on ACLs, schema, DIT structure, and its own rules.

A read-only bind account can run `search` successfully yet be rejected when calling `bind`, `rebind`, or `unbind`. Calling `getReadWriteContext()` does not automatically grant write permissions if ACLs forbid it.

## 4. `bind(...)`: Creating a New Entry

When adding employee Binh, you need to prepare:

1. New DN: `uid=binh,ou=people` relative to `ContextSource.base`.
2. Parent entry `ou=people` already existing on the server.
3. Appropriate `objectClass` values matching the schema, such as the `inetOrgPerson` chain.
4. `cn` and `sn` because they are inherited `MUST` attributes.
5. `uid: binh` matching the RDN `uid=binh`.
6. Service account permissions to add entries under that branch.

Java example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryPersonWriter {

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid, String commonName, String surname, String email) {

        Name dn = personDn(uid);

        if (commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", commonName);
        entry.setAttributeValue("sn", surname);

        if (email != null && !email.isBlank()) {
            entry.setAttributeValue("mail", email);
        }

        ldapTemplate.bind(entry);
    }

    private Name personDn(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
~~~

Explanation:

- `LdapNameBuilder` constructs the DN and escapes special characters in **RDN values**; avoid raw concatenation like `"uid=" + uid + ",ou=people"`.
- `DirContextAdapter` holds the DN and the set of attributes to send when creating the entry.
- `ldapTemplate.bind(entry)` expresses the request to add an entry at that DN.
- `mail` is added only if non-empty; schemas and business policies may impose additional constraints.
- Java-side validation fails fast; the server remains the final authority checking schema, ACLs, and naming.

After creation succeeds, the entry may contain:

~~~ldif
dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Tran Van Binh
sn: Tran
mail: binh@example.org
~~~

### What If the DN Already Exists?

Creating another entry with the same DN typically causes the server to return `entryAlreadyExists (68)`. `bind(...)` is **not an implicit upsert**. If a business API expects duplicate creation to report "already exists", handle that error explicitly; do not automatically convert duplicate-creation errors into `rebind(...)`, because replacement can overwrite valid attributes on the existing entry.

### What If the Parent Does Not Exist Yet?

LDAP does not auto-create every parent OU. If `ou=people` does not exist, creating `uid=binh,ou=people` usually fails with `noSuchObject (32)`. Manage the DIT structure, create valid parent entries beforehand, and verify add permissions per ACLs.

## 5. `rebind(...)`: Intentional Binding Replacement

Unlike `bind`, which creates a new entry, `rebind` comes from the JNDI model to **replace the binding at a name with a new object/data**. Do not treat it as "edit just one attribute" or "add a field without touching old fields".

Example replacing employee Binh's data when fully managed by the application (place this method inside the class that already has `ldapTemplate` and `personDn(...)` from Section 4):

~~~java
public void replacePerson(
        String uid, String commonName, String surname, String email) {

    Name dn = personDn(uid);
    if (commonName == null || commonName.isBlank()
            || surname == null || surname.isBlank()) {
        throw new IllegalArgumentException("cn and sn are required");
    }

    DirContextAdapter replacement = new DirContextAdapter(dn);
    replacement.setAttributeValues("objectClass", new String[]{
            "top", "person", "organizationalPerson", "inetOrgPerson"
    });
    replacement.setAttributeValue("uid", uid);
    replacement.setAttributeValue("cn", commonName);
    replacement.setAttributeValue("sn", surname);

    if (email != null && !email.isBlank()) {
        replacement.setAttributeValue("mail", email);
    }

    ldapTemplate.rebind(replacement);
}
~~~

With replacement operations, carefully verify:

- **Attribute set sent**: if the entry also holds `telephoneNumber`, `description`, or attributes managed by another service, sending only `cn`, `sn`, and `mail` can lose or alter that data depending on provider/server rebind semantics.
- **Mandatory data**: the schema still requires `MUST` attributes and a valid RDN.
- **Operation permissions**: ACLs may permit modifying an attribute while forbidding replacing an entry's contents.
- **Initial entry state**: JNDI `rebind` semantics differ from a conditional "update only if entry exists" operation; verify behavior when the DN does not exist with your specific provider and version.
- **Concurrency**: between reading and sending replacement data, another task may have updated the entry.

There is no standalone *LDAP rebind operation* corresponding directly in name to the LDAP Bind authentication protocol operation: `rebind` comes from JNDI/Spring LDAP naming abstractions. The provider executes appropriate LDAP operations to achieve that semantics; do not assume atomicity or uniform side effects across all servers.

### Example Risk of Overwriting Data

Existing entry:

~~~text
uid: binh
cn: Tran Van Binh
sn: Tran
mail: binh@example.org
telephoneNumber: +84-28-123456
description: Managed by HR
~~~

An HTTP request only wants to change the email to `binh.new@example.org`. If the application builds a replacement object containing only `uid`, `cn`, `sn`, and `mail` and calls `rebind(...)`, then `telephoneNumber` and `description` **risk not being preserved**. When only editing email, choose an attribute modification API with a clearly scoped update.

## 6. Editing Attributes with `modifyAttributes(...)`

Spring LDAP supports reading an entry and updating only the modified attributes. When you only need to change a single field, this is usually more appropriate than `rebind`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;

// Inside a class with ldapTemplate and personDn(...) as in Section 4:
public void updateEmail(String uid, String newEmail) {
    if (newEmail == null || newEmail.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }

    Name dn = personDn(uid);
    DirContextOperations entry = ldapTemplate.lookupContext(dn);
    entry.setAttributeValue("mail", newEmail);
    ldapTemplate.modifyAttributes(entry);
}
~~~

Step-by-step meaning:

1. `lookupContext(dn)` fetches the context object of the existing entry.
2. `setAttributeValue("mail", ...)` records the change in the context.
3. `modifyAttributes(entry)` sends the appropriate modification to the LDAP server.
4. Unchanged attributes are not targeted by this update.
5. The server still enforces ACLs, attribute syntax, single-value rules, and other constraints.

**Concurrency note:** read-then-modify does not automatically protect against two concurrent requests updating the same entry. If business logic requires conflict detection, use version/condition controls supported by the LDAP server and your application's update contract.

Do not confuse `modifyAttributes` with `rename`. When changing `uid=binh` to `uid=binh2` or moving to a different OU, the DN changes and can affect references; use Modify DN or `rename(...)` appropriately.

## 7. `unbind(...)`: Deleting an Entry

`LdapTemplate.unbind(...)` removes the entry at the specified DN. For user Binh:

~~~java
public void deletePerson(String uid) {
    Name dn = personDn(uid); // uid=binh,ou=people
    ldapTemplate.unbind(dn);
}
~~~

Assuming `ContextSource.base` is `dc=example,dc=org`, the delete operation targets:

~~~text
uid=binh,ou=people,dc=example,dc=org
~~~

Common preconditions:

- The entry exists at that DN.
- The service account has delete permissions on the entry.
- The entry is a **leaf** (has no children).
- The server has no additional policies or constraints preventing deletion.

### Do Not Directly Delete a Container That Still Has Children

If the tree is:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=an
    └── uid=binh
~~~

then `ldapTemplate.unbind("ou=people")` is normally rejected because `ou=people` still has child entries. The typical LDAP result code is `notAllowedOnNonLeaf (66)`.

Do not treat deleting an OU as a recursive delete by default. If the application needs to remove an entire branch, implement a dedicated workflow to confirm scope, handle child entries, and protect data. Some servers support a subtree delete control, but do not assume every server supports or permits it.

### Deleting an Entry Does Not Automatically Clean Up Group References

Suppose there is a group:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: developers
member: uid=binh,ou=people,dc=example,dc=org
~~~

Deleting `uid=binh` does not automatically mean the `member` attribute on the group is cleaned up. That depends on referential integrity mechanisms configured on the server. Evaluate the impact on groups, authorization policies, audits, and systems storing DNs.

## 8. Choosing an API Based on Business Requirements

| Requirement | Recommended Method | Why |
| --- | --- | --- |
| Create a new user that does not yet exist | `bind(...)` | Adds an entry at a DN |
| Edit only email or phone number | `modifyAttributes(...)` | Selectively updates attributes |
| Replace an entire binding with controlled replacement data | `rebind(...)` | Expresses replacement intent; verify provider behavior |
| Delete an authorized leaf entry | `unbind(...)` | Deletes by DN |
| Rename an RDN or move to another OU | `rename(...)` / Modify DN | Changes entry name/location |
| Verify a user's password | `authenticate(...)` or LDAP Bind mechanism | Authentication, not entry CRUD |

There is no single "best API for every case". Choosing a method must reflect **business semantics** and the LDAP account's specific permissions; never use `rebind` just to avoid handling entry-already-exists errors.
## 9. Placing Operations in a Service: Controlling DNs and Data

In a real application, a controller should not accept an arbitrary DN from a request and pass it straight into `unbind(...)` or `rebind(...)`. A clear service layer restricts operations to the `ou=people` branch and converts business parameters into valid DNs.

Example service controlling the three main operations:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class EmployeeDirectoryService {

    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String cn, String sn) {
        validatePerson(uid, cn, sn);
        ldapTemplate.bind(makeEntry(uid, cn, sn));
    }

    // Use only if the application genuinely intends to replace the binding.
    public void replace(String uid, String cn, String sn) {
        validatePerson(uid, cn, sn);
        ldapTemplate.rebind(makeEntry(uid, cn, sn));
    }

    public void delete(String uid) {
        ldapTemplate.unbind(personDn(uid));
    }

    private static DirContextAdapter makeEntry(
            String uid, String cn, String sn) {

        DirContextAdapter entry = new DirContextAdapter(personDn(uid));
        entry.setAttributeValues("objectClass", new String[]{
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", cn);
        entry.setAttributeValue("sn", sn);
        return entry;
    }

    private static Name personDn(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validatePerson(String uid, String cn, String sn) {
        personDn(uid);
        if (cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }
    }
}
~~~

This code shares one DN-building rule for creation, replacement, and deletion; a UID value containing special characters is handled by a builder that understands DN syntax. However, this remains an **educational example**: it lacks caller authorization, deletion approval policies, uniqueness rules beyond DN, complete data constraints, error handling, and auditing.

In particular, the `replace(...)` method here intentionally recreates an entry from only a few fields; **do not use it directly on production entries that have additional attributes to preserve**. When updating only `mail` or `telephoneNumber`, use `modifyAttributes(...)` as in Section 6.

### Protecting Data When APIs Accept User Input

An endpoint like `DELETE /directory/people/{uid}` should only map `uid` to a DN inside a fixed OU. Do not let clients submit a raw DN like `cn=app-writer,ou=services,...` for deletion. Beyond DN formatting, you also need:

- To verify the caller has business authorization to delete that user.
- To permit operations only on the intended data branch, aligned with server ACLs and service rules.
- To determine relationships with LDAP groups, application accounts, and offboarding workflows.
- Proper auditing, without logging passwords, secrets, or sensitive attributes.
- Confirmation or approval workflows for high-impact operations.

**DN escaping** differs from **LDAP filter escaping**: `LdapNameBuilder` is for DNs/RDNs; `LdapQueryBuilder` and filter builders are for filter assertions. One escaping function cannot substitute for the other.

## 10. Common Errors and How to Handle Them

| Operation | Scenario | Typical LDAP Result Code | How to Investigate |
| --- | --- | --- | --- |
| `bind` | DN already exists | `entryAlreadyExists (68)` | Check duplicate creation rules and DN |
| `bind` | Parent DN does not exist | `noSuchObject (32)` | Check DIT structure and relative base |
| `bind/rebind` | Missing `cn`, `sn`, or invalid object class | `objectClassViolation (65)` | Check `MUST`, `MAY`, and class inheritance |
| `bind/rebind` | Attribute syntax or value count is invalid | `invalidAttributeSyntax (21)` or `constraintViolation (19)` | Inspect attribute type/server schema |
| `bind/rebind/unbind` | Bind account lacks permissions | `insufficientAccessRights (50)` | Check ACLs and connection identity |
| `unbind` | Entry still has children | `notAllowedOnNonLeaf (66)` | Identify child entries under the branch |
| `unbind` | DN does not exist | `noSuchObject (32)` | Check DN; choose 404/idempotent policy |
| Any | Connection loss or TLS error | Connection, timeout, or handshake exception | Check server, hostname, TLS, pool |

These are **common** error codes, not the only possible ones: a server may return a different code when multiple constraints are violated simultaneously or when ACLs intentionally conceal an entry's existence.

Spring LDAP translates many JNDI exceptions into its library exception hierarchy. In error handling, rely on the exception type or defined result codes rather than depending on the exact message string of one LDAP server.

### Are Creation and Deletion "Idempotent"?

- Calling `bind` to create the same DN may succeed the first time; calling it a second time typically fails with duplicate DN. Thus, do not assume `bind` can be retried unconditionally.
- Calling `unbind` the first time may delete the entry; calling it again may fail with not-found. A business API may specify that repeated deletion returns an "already deleted" status, but that is a **service decision**, not a default LDAP guarantee.
- `rebind` can overwrite an entry that someone else updated with stale data; poorly designed retries risk lost updates.

If the network drops between the server executing the operation and the client receiving the response, the application may **not know for sure whether the operation succeeded**. To recover, re-read the entry with appropriate permissions before deciding to retry. Do not assume a sequence of LDAP operations forms a database transaction with automatic rollback.

### Difference Between Authentication Bind Errors and Entry-Creation Errors

An `invalidCredentials (49)` error usually relates to the LDAP authentication phase when acquiring a context, whereas `entryAlreadyExists (68)` relates to adding an entry. Both can surface when a service calls `ldapTemplate.bind(entry)`, but at **different layers of the execution flow**. Separate connection/authentication errors before examining schema, DN, and write permissions.

## 11. TLS, Pooling, and Write Operation Controls

When `LdapTemplate` executes `bind/rebind/unbind`, it acquires a context from `ContextSource`. The default bind account and password must be managed properly; with simple bind, applications need **LDAPS or StartTLS with certificate verification** to protect credentials and exchanged data.

Operational checkpoints:

1. **Credentials:** use a dedicated application account with restricted permissions. Do not hardcode passwords; retrieve them from an appropriate secret store.
2. **TLS:** verify the certificate chain and hostname; do not disable certificate checks when encountering handshake errors.
3. **Pooling:** verify compatibility among bind type, TLS/StartTLS, and pooling; do not mix contexts of different identities.
4. **Rotation:** when the service password changes, refresh `ContextSource`/runtime and active connections using the old credential according to your system strategy.
5. **Timeouts:** distinguish connection timeouts from operation timeouts; bound retries and monitor network errors.
6. **Permissions:** grant specific add/modify/delete permissions on the required OU rather than the entire naming context.

Configuring `ContextSource.base` keeps DNs concise, but it is **not an authorization boundary**. LDAP ACLs on the server are what enforce which entries and attributes an application may modify.

## 12. Testing on a Dedicated Lab LDAP Server

For realistic testing, prepare a test server with an appropriate schema and DIT where `ou=people` exists and the test account can create/delete entries in a restricted branch. Never test creating or deleting against real employee data.

Suppose `uid=binh,ou=people,dc=example,dc=org` does not yet exist:

| Step | Operation | Expected Result |
| --- | --- | --- |
| 1 | `bind` to create Binh with `uid`, `cn`, `sn` | Entry appears |
| 2 | `lookup` or `search` to confirm attributes | Newly created entry can be read |
| 3 | `bind` the same DN again | Rejected as duplicate DN |
| 4 | `modifyAttributes` to add or update `mail` | Only the intended attribute changes |
| 5 | `rebind` with a controlled replacement dataset | Observe exact impact on existing attributes |
| 6 | `unbind` Binh's entry | Deletes successfully if leaf and permitted |
| 7 | `unbind` a second time | Handles not-found error per policy |
| 8 | Attempt deleting an OU with child entries, in a lab environment | Server typically rejects with non-leaf error |

A thorough test should also verify:

- **Correct DN:** entry sits under `ou=people`; no duplicated `ContextSource.base` suffix.
- **Valid schema:** `objectClass`, `MUST` attributes, and RDN have valid values.
- **Proper ACLs:** the account cannot operate outside permitted branches even when input DNs are syntactically valid.
- **Provider semantics:** which attributes `rebind` keeps, replaces, or removes; verify on a real server or compatible test server.
- **Error handling:** duplicate creation, missing parent, schema violation, non-leaf, insufficient permissions, and connection errors are clearly distinguished.
- **Data cleanup:** delete only entries created by the test; do not use broad subtree deletes to clean up test runs.

Unit tests mocking `LdapTemplate` can check whether the service calls the right method, but they do not verify JNDI provider semantics, LDAP schemas, ACLs, or server rules. For write operations, run integration tests against an appropriate test directory to catch those differences.

## 13. Exercise: Choosing the Right Operation

Suppose the system manages `uid=an,ou=people,dc=example,dc=org` and a group:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

Choose the method that matches each requirement:

| Requirement | Choice |
| --- | --- |
| 1. Add a non-existent entry `uid=lan` | ? |
| 2. Change only An's `mail`, keeping all other attributes | ? |
| 3. Replace the entire binding with controlled data | ? |
| 4. Delete `uid=an` when it is a leaf entry and permitted | ? |
| 5. Change the RDN from `uid=an` to `uid=an2` | ? |
| 6. Verify An's password | ? |
| 7. Delete `ou=people` while it still has many children | ? |

**Answers with Explanations:**

1. **`bind(...)`** to create a new entry, preparing the DN, object classes, `MUST` attributes, and add permissions.
2. **`modifyAttributes(...)`** because only one attribute needs to change.
3. **`rebind(...)`** when replacement is intentional and full data/provider semantics are understood.
4. **`unbind(...)`** to delete by DN after evaluating ACLs and group references.
5. **`rename(...)` / Modify DN**, since this changes the entry's name/location rather than performing a standard rebind.
6. **`authenticate(...)` or an authentication LDAP Bind; do not use `LdapTemplate.bind(...)`.**
7. Do not use standard `unbind` to delete a non-leaf entry; process the branch and use a controlled deletion workflow if truly required.

### Self-Check Questions

**Question 1.** Why can `ldapTemplate.bind(entry)` be rejected even though the application already authenticated with its service account?

*Answer:* Identity authentication is a separate step; adding an entry also depends on ACLs, DN, parent existence, and schema.

**Question 2.** Why is `rebind` not the default choice for changing an email address?

*Answer:* It expresses binding-replacement intent and can affect other attributes if replacement data is incomplete. `modifyAttributes` better expresses the modification scope.

**Question 3.** Does deleting `uid=an` guarantee An's DN is removed from `member` in groups?

*Answer:* You cannot assume so. Check the LDAP server's referential integrity features and policies.

**Question 4.** Does a timeout error after sending `unbind` prove the entry still exists?

*Answer:* No. The response may have been lost after the server deleted the entry; check state before retrying.

**Question 5.** Why can't `LdapNameBuilder` be replaced with `LdapQueryBuilder` to construct a DN?

*Answer:* DNs/RDNs and search filters use two different syntaxes; each builder handles distinct escaping rules and structures.

## 14. Summary

- **`LdapTemplate.bind(...)` creates an entry**, unlike the **LDAP Bind** protocol operation used for authentication. **`rebind(...)` replaces a binding**, and **`unbind(...)` deletes an entry**.
- When updating only a few attributes, **prefer `modifyAttributes(...)`**. Use `rebind(...)` only when replacement is clearly intended and its effect on attributes is known.
- DNs passed to operations are usually **relative to the `ContextSource` base**. Use `LdapNameBuilder` for dynamic RDNs; do not duplicate suffixes or pass uncontrolled raw DNs into write APIs.
- Creating an entry requires an existing parent, non-duplicate DN, valid schema, and add permissions. Deletion typically applies directly only to **leaf entries** with delete permissions.
- Authentication and authorization are two separate layers. Spring LDAP manages connections/JNDI and exceptions, while the server enforces schemas, ACLs, and policies.
- Use TLS connections with verified certificates, manage secrets and least-privilege permissions, test write operations on a lab directory before production, and avoid blind retries when responses are lost.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
