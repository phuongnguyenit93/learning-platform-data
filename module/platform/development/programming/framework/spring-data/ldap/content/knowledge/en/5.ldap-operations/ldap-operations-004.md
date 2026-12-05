# Single-Request Atomicity and Limitations of Multi-Request Sequences

> **Chapter:** LDAP Operations  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory using Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, operating on entries by DN, `objectClass`, schema, filters, and access permissions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **a single LDAP operation/request** from **multiple operations/requests** invoked sequentially by a Java application.
2. Explain why **multiple attribute changes within the same `ModifyRequest` are applied atomically**, whereas a sequence of independent `ModifyRequest` calls **does not implicitly share a common rollback**.
3. Analyze **success**, **LDAPResult error**, and **connection lost before receiving response** outcomes; choose safe recovery strategies.
4. Use `LdapTemplate.modifyAttributes(...)` to send multiple changes for **the same entry** in one request, while recognizing that `LdapRepository.save(...)` or `LdapTemplate.update(...)` may perform additional internal steps.
5. Choose among single operations, **LDAP Assertion Control**, **RFC 5805 extended transactions (if server-supported)**, and **Spring LDAP compensating transactions** when multiple steps are interdependent.
6. Write test cases for atomicity, mid-flight failures, concurrent updates, and retries against a test directory.

## 1. One Java Business Action Does Not Equal One LDAP Request

Suppose an HR administration application needs to execute this workflow:

1. Change the phone number and description of user `uid=linh,ou=people,dc=example,dc=org`.
2. Add that person to group `cn=developers,ou=groups,dc=example,dc=org`.
3. Record the change history in a relational database.

These three steps look like **one business operation** from the Java service perspective, yet they involve **two LDAP entries and another storage system**. Even updating two attributes of **the same entry** can be sent by the application as **one** or **two** LDAP requests—depending on the API used.

```mermaid
flowchart TD
    A["Business action: move employee into group"] --> B["LDAP ModifyRequest #1: update user profile"]
    B --> C["LDAP ModifyRequest #2: add member to group"]
    C --> D["SQL INSERT: store audit"]
    B -. "atomic within request #1" .-> E["User entry"]
    C -. "atomic within request #2" .-> F["Group entry"]
    D -. "separate RDBMS transaction" .-> G["Audit row"]
```

If request #1 succeeds but request #2 fails, LDAP does not automatically reverse request #1 under the base protocol. If request #2 succeeds but writing the audit fails, the group change can still remain in effect.

**The first unit to examine is the actual protocol request**, not the number of Java lines, the service method name, a `@Transactional` annotation, or the fact that commands share one TCP connection.

## 2. Which Operations Does LDAPv3 Define?

According to [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html), an application can send several types of LDAP protocol operations:

| Operation | Purpose | Unit of Effect | Things to Remember |
| --- | --- | --- | --- |
| `Add` | Create an entry at a DN | New entry | Checks parent DN, `objectClass`, `MUST`/`MAY`, and permissions |
| `Modify` | Change one or more attributes of **one entry** | **One entry** | The list of `add`/`delete`/`replace` inside **the same ModifyRequest** must be atomic |
| `Delete` | Delete an entry | Target entry | Under base LDAPv3, only leaf entries can be deleted |
| `ModifyDN` | Change RDN or move entry/subtree | Separate rename/move op | Does not automatically turn preceding/following requests into a transaction |
| `Compare` | Check whether an entry has a given attribute value | Read/compare | Compare followed by Modify are **two independent requests** |
| `Search` | Find entries by base, scope, filter | Read | Multiple entries in results are **not a transactional snapshot** |
| `Bind` | Authenticate identity for the connection | Security context | Not a profile update operation |
| `Unbind` | Close the LDAP session | Connection | Not a `COMMIT` |

**One request** can contain multiple internal details. In particular, a `ModifyRequest` holds a **list of modifications** for a single entry: updating `telephoneNumber`, updating `description`, adding `mobile`, etc., can all reside in **the same request** rather than sending one attribute at a time.

However, an `Add` creating a user, a `Modify` updating a group, and a `ModifyDN` moving an OU are typically **multiple requests**. There is no "all succeed or all abort" guarantee merely because all calls execute inside the same method or over the same LDAP connection.

## 3. Atomicity of a `ModifyRequest` per RFC 4511

Section 4.6 of RFC 4511 specifies that **the entire list of modifications in a ModifyRequest must be applied in order and as an atomic operation**. If the LDAP server returns a `ModifyResponse` with a success result, the changes in that request have been applied. If the server returns an error `LDAPResult`, the client can expect that **none of the request's changes were applied**.

Consider a request updating one entry:

```text
Target DN: uid=linh,ou=people,dc=example,dc=org

ModifyRequest:
  1) REPLACE telephoneNumber = "+84 28 5555 0101"
  2) REPLACE description     = "Support team"
```

Suppose both attributes are allowed by the schema and the bind account has write permissions. Because both changes belong to **one request**, the server executes them as an atomic unit: readers will not observe an intermediate state where only the first change from this request is applied without the second.

Consider a second scenario where the entry has `objectClass=inetOrgPerson` and `sn` is a mandatory attribute:

```text
ModifyRequest:
  1) REPLACE telephoneNumber = "+84 28 5555 0101"
  2) REPLACE sn              = []   # Remove sn, violating MUST of person
```

Because the final result lacks `sn`, a schema-compliant server may return `objectClassViolation (65)`. **The `telephoneNumber` change is also not applied** because it was part of the same failed request.

This demonstrates that:

- **One request with multiple modifications** differs from **multiple requests, each with one modification**.
- Modifications within a `ModifyRequest` are applied **in exact order**. Intermediate states during processing are controlled by the server; **the state after the entire list** must satisfy the schema.
- You cannot extrapolate from the example above to conclude that two different entries also share atomicity under base LDAPv3.

### Observable State Table

| Case | Safe Client Assertion |
| --- | --- |
| Received `ModifyResponse success (0)` | All changes in **that request** completed |
| Received `ModifyResponse` with an error LDAP result code | Changes in **that request** were not applied under the atomicity guarantee |
| TCP timeout, connection reset, lost response | **Uncertain** whether the server applied the request or not |
| Request #1 succeeds; request #2 returns an error | #1 succeeded; #2 failed; **no cross-request rollback** |
| Client closes connection after multiple requests | Closing the connection **does not revert** already completed requests |

In the **lost response** case, you cannot conclude that "an exception means the server definitely did not write." RFC 4511 explicitly notes that if the client does not receive a `ModifyResponse` (for example, the LDAP session is terminated or the operation is abandoned), the client cannot determine with certainty whether the operation was applied. You must re-read the current state or use an appropriate idempotency/concurrency control mechanism.

## 4. LDIF Demonstrating One Request Containing Multiple Changes

For a **test** directory, create the file `update-contact.ldif`:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modify
replace: telephoneNumber
telephoneNumber: +84 28 5555 0101
-
replace: description
description: Support team
```

The single **LDIF change record** above describes **one Modify operation** with two `replace` sections separated by `-`. With OpenLDAP CLI, you can submit it via:

```bash
ldapmodify -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-writer,ou=services,dc=example,dc=org" \
  -W -f update-contact.ldif
```

`-W` prompts interactively for the password; do not put passwords into scripts. `ldap.example.org` is only an illustrative hostname; you need a test server, a trusted CA, and appropriate write permissions.

To observe atomicity, use **another change record** in the test directory:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modify
replace: telephoneNumber
telephoneNumber: +84 28 5555 0202
-
replace: sn
```

`replace: sn` with no corresponding `sn:` value line means replacing with an empty set, effectively removing that attribute. Under standard `inetOrgPerson`, `sn` is `MUST`, inherited from `person`. When the server rejects the request, `telephoneNumber` must also retain its old value because the entire list is inside a single `ModifyRequest`.

**Be careful with multiple records in one LDIF file:** if `changes.ldif` contains two blocks beginning with two separate `dn:` lines, the `ldapmodify` tool sends **two LDAP requests**. Running a single CLI command or using a single file **does not turn multiple records into an atomic transaction**. This is a very common reasoning mistake.

## 5. Java: Sending Two Changes in One Request with `LdapTemplate`

Spring LDAP's `LdapTemplate.modifyAttributes(Name, ModificationItem[])` sends one `ModifyRequest` containing an **array of `ModificationItem`s** for **the same DN**.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class ContactUpdater {
    private final LdapTemplate ldapTemplate;

    public ContactUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateBoth(String uid, String phone, String description) {
        if (uid == null || uid.isBlank()
                || phone == null || phone.isBlank()
                || description == null || description.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, phone, and description must have values");
        }

        // DN relative to spring.ldap.base = dc=example,dc=org
        Name userDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem[] changes = {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("telephoneNumber", phone)),
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("description", description))
        };

        // One call executes one LDAP Modify operation.
        ldapTemplate.modifyAttributes(userDn, changes);
    }
}
```

Illustrative invocation:

```java
ContactUpdater updater = new ContactUpdater(ldapTemplate);

updater.updateBoth(
        "linh",
        "+84 28 5555 0101",
        "Support team"
);
```

In this example:

- `LdapNameBuilder` builds a DN with properly escaped RDNs; never concatenate raw input directly into a DN string.
- The `telephoneNumber` and `description` attributes are permitted by the standard `person` schema, though the server still checks ACLs and policies.
- If both changes are valid, both are written. If one change is invalid and the server responds with an error, the entire request is rejected.
- `updateBoth` does not need `@Transactional` to be atomic at **the single ModifyRequest level**; that is mandated by the LDAP protocol.
- If TLS verification, connection, or reading the response fails, apply the **outcome unknown** rule from Section 3 instead of assuming rollback.

### How Does `DirContextAdapter` Perform Changes?

Spring LDAP can read an entry via `ldapTemplate.lookupContext(dn)`, modify multiple attributes on `DirContextOperations`, and then call `ldapTemplate.modifyAttributes(context)`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public void updateWithAdapter(LdapTemplate template, Name dn) {
    DirContextOperations ctx = template.lookupContext(dn);

    ctx.setAttributeValue("telephoneNumber", "+84 28 5555 0101");
    ctx.setAttributeValue("description", "Support team");

    // Modifications are collected from changes in ctx.
    template.modifyAttributes(ctx);
}
```

**Important limitation:** `lookupContext(dn)` is **an earlier read request**, while `modifyAttributes(ctx)` is **a subsequent write request**. The list of changes inside the write request is atomic, yet **the read-then-write pair is not an isolated transaction**. Another client can modify the entry between the two operations; the values you read may already be stale.

If there is a requirement to detect concurrent updates, look at **Assertion Control** (`RFC 4528`) or a versioning/check-and-set mechanism actually supported by the server. `LdapTemplate` does not automatically convert every read/modify pair into a conflict-controlled transaction.

## 6. Two Separate Requests: Different Even on the Same Entry

The following snippet sends **two** `ModifyRequest`s:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
    new ModificationItem(DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", "+84 28 5555 0101"))
});

// This is a second request, independent of the first.
ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
    new ModificationItem(DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", "Support team"))
});
```

If the first request succeeds and the second request is rejected, **`telephoneNumber` has still changed**. Putting both lines inside one `try` block, inside one method, or using the same `LdapTemplate` is merely Java code organization; **it does not merge two LDAP requests into one**.

For attribute changes on the same entry that can be combined, **group them into a single `ModificationItem[]`** as shown in Section 5. This is usually the simplest, most efficient approach with the clearest guarantee.

## 7. Two Different Entries: No Default Global Rollback

Suppose you need to update a user's description and add the user to a group. This must be **two changes across two entries**:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class TeamMembershipService {

    private final LdapTemplate ldapTemplate;

    public TeamMembershipService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveIntoDevelopers(String uid) {
        Name relativeUserDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name relativeGroupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "developers")
                .build();

        // Values of the member attribute usually require a full DN.
        Name absoluteUserDn =
                LdapNameBuilder.newInstance("dc=example,dc=org")
                        .add("ou", "people")
                        .add("uid", uid)
                        .build();

        // Request 1: update the user entry.
        ldapTemplate.modifyAttributes(relativeUserDn, new ModificationItem[] {
                new ModificationItem(DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("description", "Developer"))
        });

        // Request 2: update the group entry.
        ldapTemplate.modifyAttributes(relativeGroupDn, new ModificationItem[] {
                new ModificationItem(DirContext.ADD_ATTRIBUTE,
                        new BasicAttribute("member",
                                absoluteUserDn.toString()))
        });
    }
}
```

Notes:

- `relativeUserDn` and `relativeGroupDn` are **relative** DNs with respect to `spring.ldap.base=dc=example,dc=org`, whereas the `member` attribute value is usually a **full DN**.
- Each `modifyAttributes` call is atomic only for **that request**. If the group does not exist, permission to add `member` is insufficient, or the value already exists, request 2 fails while request 1 remains applied.
- `ADD_ATTRIBUTE` with an already-existing `member` may return `attributeOrValueExists (20)`. **Do not retry blindly**; instead, re-read membership to determine the actual state.
- Sharing the same LDAP connection does not automatically create a multi-entry transaction. A Java method throwing an exception also does not revert earlier modifications.

```mermaid
sequenceDiagram
    participant J as Java service
    participant L as LDAP directory
    J->>L: Modify user.description
    L-->>J: success (0)
    J->>L: Modify group.member
    L-->>J: error: insufficientAccessRights (50)
    Note over J,L: User changed; group unchanged
    J->>J: Record completed step, run compensation/retry if needed
```

This is why multi-entry workflows should be designed with **per-step state** and recovery plans, rather than just catching exceptions and assuming everything remained intact.

## 8. Do Spring Data LDAP Repositories Guarantee Atomicity?

Spring Data LDAP repositories map LDAP entries to Java objects:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    DirectoryPerson findByUid(String uid);
}
```

The `DirectoryPerson` entity can use `@Entry`, `@Id` of type `javax.naming.Name`, and corresponding `@Attribute` annotations. Repositories perform CRUD, yet **a Java method does not necessarily map 1-to-1 to a single LDAP request**.

For example:

- `repository.save(person)` may choose a create or update path based on entity state; understand the semantics of the Spring Data LDAP version you use.
- `LdapTemplate.update(odmEntity)` may **read first and then modify**. According to the Spring LDAP Javadoc, when the recomputed DN differs from the current DN, some execution paths may **unbind the old entry and bind the new entry**. Therefore, **do not assume every `update` method is a single ModifyRequest**.
- `repository.delete(...)` operates on one or more entries depending on the method/implementation and data; do not assume deleting an entire tree or a batch of entries is an atomic transaction.
- Spring's `@Transactional` does not automatically place all LDAP operations under a shared **ACID transaction**. You must check the actual transaction manager, resource scope, and mechanism it uses.

**When you need to guarantee that two attribute updates on the same entry happen as one operation**, `LdapTemplate.modifyAttributes(dn, ModificationItem[])` makes the boundary clearest. When writing across multiple entries, design at the business workflow level or use a transaction mechanism explicitly supported by both the directory and the client.

Source: [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

## 9. Spring LDAP Has Transaction Mechanisms, but Know Their Limits

### 9.1. Base LDAPv3 Does Not Provide Multi-Entry ACID Transactions

The foundational LDAPv3 protocol, per RFC 4511, **does not provide universal `BEGIN`/`COMMIT`/`ROLLBACK` commands** for sequences of `Add`, `Modify`, `Delete`, or `ModifyDN`.

Thus, if a Java service invokes:

```java
updateUser();
updateGroup();
updateManagerReference();
```

and the third call fails, **there is no default rollback of all prior calls**.

### 9.2. Extended Transactions per RFC 5805 Are Optional

[RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805.html) defines an **Experimental protocol extension** allowing multiple update operations to be grouped into a transaction when **the server implements and permits it**. It includes:

- **Start Transaction** extended operation (OID `1.3.6.1.1.21.1`).
- **Transaction Specification Control** (OID `1.3.6.1.1.21.2`), attaching the transaction identifier to each update.
- **End Transaction** extended operation (OID `1.3.6.1.1.21.3`) to finish and decide commit/abort.

Not every LDAP server supports RFC 5805; this is **not a default guarantee** simply because a server speaks LDAPv3. RFC 5805 notes that servers can advertise these OIDs via the Root DSE's `supportedExtension` and `supportedControl` when permitted.

Example checking server-advertised capabilities:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W -s base -b "" supportedExtension supportedControl
```

Check whether Root DSE lists OIDs related to RFC 5805; results may also depend on the bind identity. **Advertising the OID alone is not enough to prove Spring LDAP repositories or `@Transactional` automatically use the extension**. For real transactions, the client/SDK and all operations must be written to use the exact protocol extension; test against the target directory server itself.

### 9.3. Spring LDAP Compensating Transactions Are Client-Side

Spring LDAP provides `ContextSourceTransactionManager` and **compensating transaction** components. When configured, Spring LDAP can record state before LDAP update operations and attempt compensating reverse operations if the transaction needs to roll back.

For example, if an entry is created (`bind`), the compensating operation may be deleting the entry (`unbind`). However, updating/deleting complex entries requires recording prior data and can encounter ACL issues, concurrent updates, and errors that are hard to undo.

**Limitations explicitly documented by Spring LDAP:**

- Compensation consists of **new LDAP operations sent from the client**, not server-side ACID transactions.
- If the network or LDAP server fails, the client may **be unable to execute recovery operations**.
- **No isolation** like database transactions: another client can still modify the entry between the write and the compensation.
- If an attribute is only partially readable due to ACLs, restoration **may not be complete**.
- An LDAP transaction manager does not automatically coordinate **RDBMS, directory, and external systems** into a distributed transaction.

Therefore, do not assume that merely annotating a service with `@Transactional` gives LDAP the same behavior as JDBC/JPA. First identify the **exact transaction manager** (e.g., an RDBMS manager vs. Spring LDAP's compensating manager), the operations it supports, and the consequences if rollback fails partway.

Documentation: [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html), [`ContextSourceTransactionManager` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html).

### Comparison Table of Guarantees

| Mechanism | Scope | Characteristics | Limitations |
| --- | --- | --- | --- |
| **Single `ModifyRequest`** | Multiple changes to **one entry** | Mandatory atomicity per RFC 4511 | Does not span other entries; lost response yields unknown outcome |
| **Multiple standard LDAP requests** | Multiple steps/entries | Each request has its own outcome | May partially succeed |
| **RFC 5805** | Multiple update requests in one transaction | ACID support if server/client implement the extension | Experimental; depends on directory and client |
| **Spring LDAP compensating transaction** | Sequence of operations via supporting manager | Attempts recovery via client-side compensating ops | No isolation or rollback guarantee on network failure |
| **JDBC/JPA transaction** | SQL operations within DB manager scope | ACID per RDBMS configuration | Does not automatically cover LDAP |
| **Business Saga/compensation** | LDAP + DB + other services | Persisted step state, retry/compensation | Eventual consistency; must handle prolonged failures |

## 10. Using Assertion Control to Avoid Modifying Changed Data

**Atomicity alone does not prevent lost updates.** Two administrators might both read `description=Support` and each overwrite it with a different value. Each individual `ModifyRequest` remains atomic, yet the outcome can clobber the other's work.

If supported by the directory, [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html) lets you attach a condition directly to **the write request itself**. Logical example:

```text
Modify entry uid=linh,...
  Assertion: (description=Support)
  Replace:   description = "Backend team"
```

The server applies the change only if the condition on the target entry holds true at processing time. If the condition is false, the server returns `assertionFailed (122)` and **does not perform the update**. This provides a **compare-and-set** style mechanism when the condition can be expressed as an LDAP filter and the server supports control OID `1.3.6.1.1.12`.

Contrast this with two separate requests:

```text
Search description=Support
Modify description=Backend team
```

Between Search and Modify there is a window during which another client can edit the entry. Hence **reading and checking in Java before writing** cannot replace server-side assertion control.

**Spring note:** not every `LdapRepository` method accepts an assertion control parameter. When protocol-level controls are needed, look at `LdapTemplate`/`LdapContext` or an appropriate LDAP SDK version, and verify that the directory supports that OID as well as TLS/access permissions. Never assume JPA's `@Version` works identically in Spring Data LDAP.

## 11. When a Response Is Lost: Handling Retries and Idempotency

A hazardous scenario:

1. Java sends a `ModifyRequest` to set `description="Backend team"`.
2. The LDAP server writes it successfully.
3. The network drops before the client receives `ModifyResponse`.
4. Java only observes a `CommunicationException` or timeout.

If the application immediately resends every operation without checking, it can cause:

- Repeating a `member` addition, leading to `attributeOrValueExists (20)`;
- Repeating creation of an entry with the same DN, leading to `entryAlreadyExists (68)`;
- Re-running an update based on stale values, causing a lost update;
- Re-triggering external audits/provisioning even though the final LDAP state is identical.

### Recommended Recovery Procedure

1. **Classify the response:** was there an `LDAPResult` success, an `LDAPResult` error, or only a transport error/timeout?
2. **Inspect current state** via a DN lookup or safe filter query using an account with read permissions.
3. **Compare with desired state:** have the phone number/description been set, does the DN already exist, is the member already in the group?
4. If the outcome already matches, mark the step **completed**; if not, decide whether to retry based on operation type, ACLs, and potential concurrent updates.
5. For multi-entry workflows, persist a **business key or idempotency key** and per-step status in durable storage. Do not keep it solely in RAM if the process can restart.
6. On conflicts, use assertion/server-supported controls or alert an administrator to resolve rather than forcing an overwrite.

**Replacing with the exact same value** is generally idempotent with respect to **final state**, though that does not guarantee all side effects (changelog, replication events, audits, product triggers) occur only once. Meanwhile, `ADD_ATTRIBUTE` with an existing value is not unconditionally safe to retry.

### Retry Decision Table

| Operation | If Response Is Lost | Recovery Direction |
| --- | --- | --- |
| `Modify REPLACE mail=...` | May have been written | Read current `mail`; retry if still missing and concurrency policy allows |
| `Add entry DN=...` | May have been created | Lookup DN, verify identity/objectClass match, avoid duplicate creation |
| `Add member=<DN>` | May have been added | Read `member` set; do not blindly re-add |
| `Delete entry` | May have been deleted | Check DN and policy; distinguish already deleted from search/permission error |
| `ModifyDN` | May have been renamed/moved | Check both old and new DNs along with a stable identifier before deciding |
| `Modify with multiple modifications` | Whole request may or may not have completed | Read **all** involved attributes; do not infer from a single field |

Re-reading only tells you **the currently observed state**; it does not provide a historical snapshot or certainty about which actor produced that state. For critical workflows, use business/idempotency keys, auditing, and proper synchronization mechanisms.

## 12. Multiple Entries or Multiple Systems: Designing Recoverable Steps

When updating an LDAP user, an LDAP group, and a database:

- **Identify the authoritative source of truth** for each field (directory for groups, DB for audits/orders, ...), avoiding storing the same fact in multiple places without synchronization rules.
- **Give each step clear preconditions and postconditions**: e.g., "user already has the target `description`", "group already contains the member DN".
- **Persist durable workflow state** for retryable workflows (job ID, completed steps, errors, retry count, records needing manual intervention); never log LDAP passwords or sensitive data.
- **Use controlled compensation** when genuinely needed: if adding to a group fails after updating the user, you may try restoring the old description, but only if no concurrent update has made that old description obsolete.
- For messages between DB and LDAP, consider **outbox/queue patterns and idempotent workers** to reduce lost events; accept eventual consistency for long-running flows.
- Avoid putting long workflows inside a single HTTP request and assuming automatic rollback if the browser closes the connection.

```mermaid
flowchart TD
    A["Start workflow with idempotency key"] --> B["Read and verify preconditions"]
    B --> C["Modify LDAP user"]
    C --> D{"Request outcome?"}
    D -->|"Success"| E["Persist user step completed"]
    D -->|"LDAPResult error"| F["Stop/record error; check if compensation needed?"]
    D -->|"Timeout/unknown"| G["Re-read user state"]
    G --> H{"Reached target state?"}
    H -->|"Yes"| E
    H -->|"No / conflict"| F
    E --> I["Modify LDAP group"]
    I --> J{"Group update succeeded?"}
    J -->|"Yes"| K["Mark completed and update other systems"]
    J -->|"No/unknown"| L["Verify group, conditional retry/compensation"]
```

**Compensating rollback is not absolute:** if the old description value was modified by someone else while the workflow was running, "restoring the old value" may inadvertently overwrite newer information. Therefore, concurrency control and sufficient business logging are required to make sound decisions.

## 13. Testing Atomicity Against a Dedicated Test Directory

Use a test directory with the `inetOrgPerson` schema (such as OpenLDAP or an embedded LDAP server suitable for testing), populated with:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
telephoneNumber: +84 28 5555 0000
description: Support
```

Parents `dc=example,dc=org` and `ou=people` must exist. The test bind account needs permission to modify the attributes used in this exercise, and connections should use LDAPS or StartTLS with certificate validation when supported by the environment.

### Test Case Suite

| Case | Operation | Expected Result |
| --- | --- | --- |
| **T1 — Valid single request** | `ModifyRequest` replaces `telephoneNumber` and `description` | Both new values appear |
| **T2 — Single request with schema error** | Replace `telephoneNumber` while removing required `sn` | Error `LDAPResult`; `telephoneNumber` is **unchanged** |
| **T3 — Two separate requests** | Request A validly changes `description`; Request B deletes required `sn` | A succeeds, B fails; `description` **remains changed** |
| **T4 — Multiple entries** | Update user, then attempt to update group where bind identity lacks permission | User changed; group unchanged; handled by workflow |
| **T5 — Lost response** | Simulate network failure right after sending update | Do not assume rollback; re-read state and handle unknown outcome |
| **T6 — Concurrent writes** | Two clients read the same description then write different values | Observe lost update; test Assertion Control if supported |
| **T7 — Retry add member** | Add the same `member` twice | Second attempt may encounter code 20; handle based on current state |
| **T8 — Optional transaction** | Check `supportedExtension` and use RFC 5805 if server/client support it | Test commit/abort per extension; do not assume all servers support it |

### Re-reading the Entry After Tests

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W -s base \
  -b "uid=linh,ou=people,dc=example,dc=org" \
  "(objectClass=*)" telephoneNumber description sn
```

Compare state **before and after**, especially in T2 and T3. When checking the group, read the exact entry `cn=developers,ou=groups,dc=example,dc=org` and its `member` attribute.

Timeout experiments should be performed with a proxy/network fault injector in a test environment. Never sever production LDAP connections or inject intentional errors into a live directory.

## 14. Reasoning Fallacies to Avoid

| Misconception | Fact |
| --- | --- |
| "Two `LdapTemplate` lines in one method form a transaction." | Each call may send **one or more separate LDAP operations**; check the actual API |
| "I use a single TCP connection so there is a shared rollback." | A connection is a communication session; **not a transaction** |
| "A `ModifyRequest` with 4 changes writes partially if the 4th fails." | Under RFC 4511, the entire list is applied atomically |
| "A timeout means the update never happened." | A lost response leaves an **unknown state** |
| "JPA `@Transactional` rolls back LDAP too." | A JDBC/JPA transaction manager does not coordinate LDAP |
| "Spring LDAP compensating transactions behave like SQL ACID." | Compensation is client-side, lacks isolation, and may fail to recover |
| "Every LDAP server supports RFC 5805." | RFC 5805 is an Experimental extension and **depends on server/client** |
| "Read then Modify is compare-and-set." | Requires **Assertion Control** or an equivalent mechanism attached to the update request |
| "Retrying Add member or Add DN is always harmless." | Can cause duplicate errors or other side effects; check current state first |
| "Repository `save` always sends just one LDAP ModifyRequest." | Depending on create/update/move paths, a single method may execute multiple operations |

## 15. Self-Assessment Exercises

**Question 1.** A `ModifyRequest` contains two changes: a valid update to `telephoneNumber`, and deleting `sn` which is `MUST` for `person`. The server returns error 65. Has `telephoneNumber` changed?

**Answer:** No. RFC 4511 requires the entire list in a request to be atomic; an error response means no part of the request was applied.

**Question 2.** Java calls `modifyAttributes(dn, modsA)` followed by `modifyAttributes(dn, modsB)`. If A succeeds and B fails, does A automatically roll back?

**Answer:** No. These are two independent requests, even with the same DN and inside the same Java method.

**Question 3.** A client sends an update, the server may have processed it, but the connection drops before Java reads the response. Can you conclude the update was not saved?

**Answer:** No. Treat this as an **unknown outcome**, re-read the state, and decide on a safe retry/recovery action.

**Question 4.** In a workflow updating a user profile and adding group membership, does JDBC's `@Transactional` guarantee both LDAP entries roll back?

**Answer:** No. LDAP does not automatically participate in RDBMS transactions; you must choose a dedicated mechanism, server support, or compensating workflow, and understand the limits of each choice.

**Question 5.** A directory supports RFC 4528 Assertion Control but not RFC 5805. Can you make the condition "only update `description` if its current value is still `Support`" atomic?

**Answer:** Yes, provided the client attaches the Assertion Control properly to the `ModifyRequest` and the server processes it. This solves check-and-set for **a single operation**, without creating a multi-entry transaction.

## 16. Application Checklist

- [ ] Identify **LDAP request boundaries** for each Java operation; do not equate a Java method with a transaction.
- [ ] Group attribute changes for **the same entry** into **one `ModifyRequest`** whenever possible.
- [ ] Read and handle `LDAPResult` accurately; if no response is received, mark the **outcome unknown**.
- [ ] Never assume a single connection, method, LDIF file, or `@Transactional` provides multi-request rollback.
- [ ] Across multiple entries, maintain per-step status, idempotency/retry logic, and an explicit compensation plan.
- [ ] When lost updates must be prevented, evaluate Assertion Control and server support.
- [ ] Use RFC 5805 only when both directory **and** client support it, with tested commit/abort behavior.
- [ ] Distinguish Spring LDAP compensating transactions from server-side ACID transactions and JDBC transactions.
- [ ] Do not blindly retry `Add`, `Delete`, `ModifyDN`, or group member additions when responses are lost.
- [ ] Secure connections with LDAPS/StartTLS where appropriate; use safely constructed DNs/filters and least-privilege bind accounts.
- [ ] Test success, schema failures, later-step failures, timeouts, and concurrent updates against a **test directory**.

## Standards and Spring Documentation

- [RFC 4511 — LDAPv3 Protocol, Section 4.6: Atomic Modify](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models and Schema](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 5805 — LDAP Transactions (Experimental extension)](https://www.rfc-editor.org/rfc/rfc5805.html)
- [RFC 4528 — LDAP Assertion Control (conditional updates)](https://www.rfc-editor.org/rfc/rfc4528.html)
- [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849.html)
- [Spring LDAP — `LdapTemplate` API, `modifyAttributes` and `update`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — `DirContextAdapter` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextAdapter.html)
- [Spring LDAP — Transaction Support / Compensating Transactions](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring LDAP — `ContextSourceTransactionManager` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
