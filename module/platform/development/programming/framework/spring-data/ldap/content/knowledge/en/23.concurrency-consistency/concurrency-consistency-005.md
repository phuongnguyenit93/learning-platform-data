# Assertion Control or Server Mechanisms for Conditional LDAP Writes

In **Spring Data LDAP**, an application can read an entry through a repository or `LdapTemplate`, modify attributes, and write back to the directory. This approach is convenient for CRUD, but causes a problem when **multiple requests modify the same entry concurrently**: one request can overwrite a change just made by another request. This is the *lost update* phenomenon.

When a business rule requires **"write only if the entry has not changed since it was read"** or **"change the value only if the current condition still holds"**, a client-side check before sending the write command is not enough. You must place **the condition inside the operation executed by the LDAP server itself**. RFC 4528 defines the **LDAP Assertion Control** for this purpose; depending on the directory, other server-side mechanisms can also enforce conditional modifications.

This lesson focuses on ensuring consistency when writing a single entry, detecting conflicts, distinguishing atomic LDAP operations from multi-entry transactions, and integrating carefully with Spring Data LDAP.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe *lost updates* and **time-of-check/time-of-use (TOCTOU)** bugs in a read–check–write workflow.
- Explain how **Assertion Control** (RFC 4528) works, including OID `1.3.6.1.1.12`, `critical` level, and result code `assertionFailed (122)`.
- Design write conditions based on entry version or expected attribute values.
- Distinguish the capabilities of `LdapRepository`/`LdapTemplate` from an LDAP ModifyRequest carrying a control.
- Use an LDAP SDK supporting request controls to send both condition and changes **in the same request**.
- Evaluate using an **atomic multi-step Modify on the same entry** when the directory does not support Assertion Control.
- Test contention, conflicts, ambiguous-outcome timeouts, access permissions, and server compatibility.

## 2. The Problem: Two Requests Modifying the Same Entry

Suppose an entry has DN:

```text
uid=alice,ou=people,dc=example,dc=org
```

Relevant attributes:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: trainingVersionedPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
description: Sales Department
appRevision: 7
```

`trainingVersionedPerson` and `appRevision` are **illustrative schema extensions**, not standard objectClasses/attributes of `inetOrgPerson`. Before using this example, the directory must define them, allow both `description` and `appRevision`, and grant update permissions to the application account.

Suppose requests A and B both read version `7`:

| Time | Request A | Request B | Directory |
| --- | --- | --- | --- |
| T1 | Reads `description` and `appRevision=7` | | Version 7 |
| T2 | | Reads `description` and `appRevision=7` | Version 7 |
| T3 | Writes `description=A` and version 8 | | Version 8 |
| T4 | | Writes `description=B` and version 8 | Still version 8; A's value overwritten |

If both writes are unconditional, the application may receive **two success responses** while A's change is lost. Simply reading an `appRevision` field and writing it back does not automatically provide *optimistic concurrency*.

### 2.1. Why Re-Reading Immediately Before Writing Still Fails

```text
A: reads revision=7
B: reads revision=7
A: checks again, still 7
B: checks again, still 7
A: writes revision=8
B: writes revision=8
```

Between B's re-check and B's write, request A may already have completed. This is **TOCTOU**. Checking in Java, performing a second `lookup`, or executing a **separate** LDAP `Compare` before Modify cannot close this gap.

A reliable condition must be **evaluated by the server concurrently with the write operation**, inside the same atomic processing unit.

## 3. LDAP Assertion Control Under RFC 4528

The **Assertion Control** is an *LDAP request control* allowing a client to attach a **filter as a precondition**. If the filter matches the target entry at the moment the server processes the operation, the server executes the operation; if it does not match, the server **does not execute** the regular operation.

Key details:

| Control Property | Value/Meaning |
| --- | --- |
| OID | `1.3.6.1.1.12` |
| `controlValue` | **BER-encoded LDAP Filter**, not UTF-8 bytes of filter text. |
| `criticality` | Can be `TRUE` or `FALSE`; for protected writes, use **`TRUE`**. |
| False or undefined precondition | Server returns `assertionFailed`, LDAP code **122**; operation is not executed. |
| When precondition is true | Server proceeds with the operation, which **can still fail** due to schema, permissions, missing entry, or other errors. |
| Atomicity | For update operations, evaluating the assertion and executing the operation form **one atomic action** per the RFC. |

The RFC allows attaching this control to `Add`, `Compare`, `Delete`, `Modify`, `ModifyDN`, and `Search`. It is **not applicable** to `Bind`, `Unbind`, `Abandon`, or `StartTLS`. In this lesson, the primary cases are `Modify` and `Delete`. For `Search`, the assertion applies to the **search base object**, not as an extra filter applied automatically to each returned entry.

**Warning:** Just because an RFC defines a control **does not guarantee every directory implements it**. Clients must verify server support and pass request controls properly. If the control is unsupported and marked `critical=TRUE`, the server must reject the request instead of ignoring the condition. Sending a non-critical control for an operation requiring a version check can create data-safety bugs if the server ignores it.

### 3.1. Example Precondition Checking a Version

Suppose Alice currently has:

```text
appRevision = 7
description = Sales Department
```

Request A wants to set `description=Product Department` and increment `appRevision` to `8`, **only if** the current version is still `7`:

```text
LDAP Modify target:
  uid=alice,ou=people,dc=example,dc=org

Assertion Control (critical=true):
  filter = (appRevision=7)

Modify changes (same ModifyRequest):
  replace description -> "Product Department"
  replace appRevision -> "8"
```

The decisive point is not that Java read `7` earlier, but that the directory **evaluates `(appRevision=7)` at the exact moment it executes the Modify request**.

- If request A arrives first: assertion succeeds, server updates both values.
- If request B arrives later also expecting `7`: assertion fails, B receives `122`; B **cannot overwrite** A's data.
- If A and B arrive nearly simultaneously: the server must ensure both operations cannot both pass `revision=7` and lose update control on the same entry, provided it implements the control per standard.

### 3.2. Do Not Confuse the Control with a Search Filter

```text
Search filter:      (uid=alice)
Modify assertion:   (appRevision=7)
```

The search filter **identifies which entry to read**. The assertion attaches to a **request modifying a specific entry** to validate the state right at write time. Calling `repository.findByUid("alice")` followed by `repository.save(person)` does not turn a search filter into a precondition for `save`.

## 4. Checking Server Support

Servers supporting Assertion Control usually advertise its OID in the `supportedControl` operational attribute on the **Root DSE**. With OpenLDAP CLI against a test directory over LDAPS:

```bash
ldapsearch -x -LLL \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" supportedControl
```

Look for:

```text
supportedControl: 1.3.6.1.1.12
```

Not seeing the OID may mean the server lacks support **or** does not expose it to the bound account. Conversely, seeing the OID does not prove the account has permission to apply the control to every entry or operation; a **conditional write integration test** against the target server is still required.

If a `critical` control is unsupported by the server, the typical error code is **`unavailableCriticalExtension (12)`**. If the server supports it and the assertion filter fails, the standard result is **`assertionFailed (122)`**. These two errors must be distinguished:

| Result | Meaning | Recommended Handling |
| --- | --- | --- |
| `success (0)` | Precondition held and operation was accepted. | Return updated result; log event appropriately. |
| `assertionFailed (122)` | Entry state no longer matches condition. | Return conflict; prompt client to re-read/merge. |
| `unavailableCriticalExtension (12)` | Required control cannot be enforced. | Abort write; report server/config capability error; **never retry without control**. |
| `insufficientAccessRights (50)` | Not permitted to perform operation or evaluate condition attribute. | Check ACLs; do not classify as a version conflict. |
| `noSuchObject (32)` | Target DN does not exist. | Distinguish deleted/renamed entry from attribute conflict. |
| `objectClassViolation (65)` | Change violates schema. | Fix payload/schema; do not blindly retry. |
| Timeout/network error | Unknown whether the server committed the write. | **Re-read state** or rely on idempotency before retrying. |

## 5. How to Choose the Write Condition

An assertion is only as strong as **the value chosen as the precondition**. Options include:

| Precondition | Example | Notes |
| --- | --- | --- |
| Business version | `(appRevision=7)` | Cleanly expresses optimistic locking, provided every writer updates the version. |
| Current value | `(description=Sales Department)` | Suitable for "change only if value is still X"; does not protect other fields unless included in the condition. |
| Attribute present | `(mail=*)` | Allows operation only when the attribute exists. |
| Attribute absent | `(!(mail=*))` | Useful for "add data only if missing", depending on the operation. |
| Combined conditions | `(&(appRevision=7)(objectClass=inetOrgPerson))` | Checks both version and an entry-type constraint simultaneously. |

In the example using `appRevision`:

- It is a **custom attribute**. The schema must define its attribute type with an appropriate equality matching rule, allow it on the objectClass, and support it in ACLs.
- On entry creation, initialize `appRevision=1` by consistent contract.
- On update, **modify business data and increment the version in a single ModifyRequest**. Never update the version in a separate request.
- Every write path (REST, batch, scheduled job, authorized admin tools) must follow the same policy. One writer bypassing `appRevision` breaks readers' assumptions.
- With multiple replicas, validate concurrency requirements across servers/replicas per your chosen consistency model. An assertion on one replica does not automatically resolve all replication/multi-master conflicts.

### 5.1. Why `modifyTimestamp` Is Not a Universal Version

Directories may provide `modifyTimestamp`, `entryCSN`, or other operational metadata. Do not assume they are reliable CAS tokens across every directory:

- Time resolution may be insufficient to distinguish two closely spaced changes.
- Operational attributes may not be returned by default or may be restricted in filters by ACLs/matching rules.
- Semantics and visibility can differ across OpenLDAP, Active Directory, embedded directories, and replicated setups.
- Some attributes are server-managed only; applications cannot modify them as a version field.

If the directory offers a **documented version/USN/ETag mechanism** for conditional writes, follow that exact contract. Never infer atomicity merely because a metadata value changes over time.

## 6. Does a Spring Data LDAP Repository Protect Against Lost Updates Automatically?

Example ODM entity:

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson",
        "inetOrgPerson", "trainingVersionedPerson"
    }
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "description")
    private String description;

    @Attribute(name = "appRevision")
    private String appRevision;

    protected PersonEntry() { }

    // Getters/setters as required by ODM.
}
```

These annotations describe Java ↔ LDAP mapping. They **do not automatically attach an Assertion Control** to every call to `repository.save(...)` or `ldapTemplate.modifyAttributes(...)`.

In Spring Data JPA, learners frequently encounter optimistic locking via `@Version`. Do not extrapolate that the same annotation and semantics exist across every Spring Data module, especially Spring Data LDAP. Before relying on repository optimistic locking, verify **the exact capabilities of the LDAP module version in use**.

| Write Approach | Protects Against Lost Updates When Two Clients Read Stale Version? |
| --- | --- |
| `repository.save(entity)` without guaranteed write condition | **Should not be assumed**. |
| `LdapTemplate.lookup(...)` then `modifyAttributes(...)` | No: two separate steps create TOCTOU. |
| `LDAP Compare` then `Modify` as two requests | No: a gap exists between compare and write. |
| `ModifyRequest` **with critical Assertion Control** | Can protect conditional update of **one entry**, when supported by server and token is accurate. |
| `ModifyRequest` removing exact old value/adding new value **in one request** | Can be a server-atomic option; verify schema and exact server semantics. |
| `synchronized` lock in one JVM | Only synchronizes threads sharing that JVM's lock; does not protect across instances/other apps. |

Therefore, business flows needing CAS/conditional writes can introduce a **dedicated repository/service using LDAP request controls** alongside regular `LdapRepository`, instead of letting controllers stitch together separate read-write commands.

## 7. Java Example: A ModifyRequest Carrying an Assertion Control

Spring LDAP supports many LDAP operations through `LdapTemplate`. However, **not every `LdapTemplate.modifyAttributes` overload takes a parameter for assertion controls**. To send controls with an operation, use context-level JNDI APIs with a proper BER control encoder, or use an **LDAP SDK supporting assertion request controls**.

The example below uses the **UnboundID LDAP SDK for Java** (artifact `com.unboundid:unboundid-ldapsdk`) to demonstrate sending the control; this is an **additional library**, not an API built into Spring Data LDAP. Choose an SDK version compatible with your system and configure TLS connections and secure credentials. A valid pre-created `LDAPConnection` is passed to the method; never connect in plaintext as in a toy script.

```java
package com.example.directory;

import java.util.ConcurrentModificationException;

import com.unboundid.ldap.sdk.Filter;
import com.unboundid.ldap.sdk.LDAPConnection;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.sdk.Modification;
import com.unboundid.ldap.sdk.ModificationType;
import com.unboundid.ldap.sdk.ModifyRequest;
import com.unboundid.ldap.sdk.ResultCode;
import com.unboundid.ldap.sdk.controls.AssertionRequestControl;

public final class ConditionalPersonWriter {
    private ConditionalPersonWriter() { }

    public static void changeDescription(
            LDAPConnection connection,
            String fullDn,
            String expectedRevision,
            String nextRevision,
            String newDescription) throws LDAPException {

        if (connection == null || fullDn == null
                || expectedRevision == null || expectedRevision.isBlank()
                || nextRevision == null || nextRevision.isBlank()
                || newDescription == null) {
            throw new IllegalArgumentException("Invalid write data");
        }

        // fullDn must be constructed/validated beforehand within an allowed branch.
        // These two changes belong to the SAME LDAP ModifyRequest.
        ModifyRequest request = new ModifyRequest(
                fullDn,
                new Modification(
                        ModificationType.REPLACE,
                        "description",
                        newDescription),
                new Modification(
                        ModificationType.REPLACE,
                        "appRevision",
                        nextRevision)
        );

        // SDK's Filter builder avoids concatenating raw input into filters.
        // This constructor creates a critical request control.
        request.addControl(new AssertionRequestControl(
                Filter.createEqualityFilter(
                        "appRevision", expectedRevision)));

        try {
            connection.modify(request);
        } catch (LDAPException ex) {
            if (ex.getResultCode() == ResultCode.ASSERTION_FAILED) {
                throw new ConcurrentModificationException(
                        "Entry has changed; re-read before updating");
            }
            // TLS, ACL, schema, unsupported control errors... are NOT
            // version conflicts and must never silently bypass the condition.
            throw ex;
        }
    }
}
```

This illustrative code assumes `appRevision` exists, is **single-valued**, and has an appropriate equality rule. `nextRevision` must be computed by the service layer from `expectedRevision` using a trusted policy (e.g., incrementing an integer version by one), **never accepted arbitrarily from the client**. If a client supplies the next version unchecked, it can subvert the versioning contract.

Operational safeguards must be maintained separately:

1. `fullDn` is the **full DN** because the SDK operates directly on the LDAP connection. If accepting `uid` from HTTP, validate and construct the DN safely; never accept raw user-chosen DNs.
2. The connection has **LDAPS/StartTLS with certificate/hostname verification** enabled, and permissions scoped to updating entries without over-privilege.
3. Do not use a single `LDAPConnection` concurrently outside the SDK's thread-safety/pooling contract. Each task must use a connection matching its lifecycle and return/close it properly.
4. Do not replace this control with the text string `(appRevision=7)` sent as UTF-8 bytes in `BasicControl`: the RFC requires a **BER-encoded LDAP Filter**. Use an SDK implementation or standards-compliant encoder.
5. Do not log passwords, secret tokens, or full LDAP payloads that the caller is unauthorized to view.

### 7.1. Illustrating a Two-Writer Race

Suppose the read layer supplied `expectedRevision="7"` to two users. For the same entry:

```java
// A - executes before the version changes:
ConditionalPersonWriter.changeDescription(
        ldapConnectionA, fullDn, "7", "8", "Value A");

// B - still uses the stale version from its earlier read:
ConditionalPersonWriter.changeDescription(
        ldapConnectionB, fullDn, "7", "8", "Value B");
// -> ConcurrentModificationException when the server returns assertionFailed.
```

This is a **sequential illustration**, not standalone runnable Java since `ldapConnectionA`, `ldapConnectionB`, and `fullDn` come from test fixtures. If two requests truly race concurrently, which of A or B wins is non-deterministic; what matters is that **both must never succeed simultaneously with the same expectedRevision 7**.

### 7.2. Handling Conflicts at the Application Layer

For a REST API, a common choice is returning **HTTP 409 Conflict** (or `412 Precondition Failed` when using an `If-Match`/ETag contract):

```json
{
  "code": "DIRECTORY_CONFLICT",
  "message": "Data has changed. Please reload and retry the update."
}
```

Do not automatically retry the change on top of the new version without confirming whether the data can be **merged**. For instance, if two users edited `description`, silent retrying easily discards the earlier editor's intent. For explicitly designed **commutative/idempotent** updates, the system can re-read and retry according to a dedicated policy.

## 8. Alternative: Atomic Modify Operation Checking the Old Value

If the directory does not support Assertion Control, some scenarios can leverage the fact that **a single LDAP ModifyRequest with multiple `ModificationItem`s on the same entry is atomic**.

For example, suppose the schema defines `appRevision` as a **single-valued** attribute. Instead of an unconditional `REPLACE appRevision=8`:

1. Request **DELETE of the exact old value `appRevision=7`**.
2. Request **ADD of the new value `appRevision=8`**.
3. Request **REPLACE `description`**.
4. Send **all three modifications in the same ModifyRequest**.

If the current version is no longer `7`, removing the old value must be rejected. Under LDAP's atomic Modify semantics, the server must not partially apply some modifications and skip the rest. This provides an **old-value conditional modify**, though server behavior, schema, permissions, and exact error codes must be verified before using it for critical workflows.

### Example with Spring LDAP `LdapTemplate.modifyAttributes`

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", "alice")
        .build();

ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("appRevision", "7")),
        new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("appRevision", "8")),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", "Product Department"))
};

ldapTemplate.modifyAttributes(relativeDn, changes);
```

This example uses `relativeDn` assuming `LdapTemplate`/`ContextSource` is configured with base `dc=example,dc=org`. Unlike the SDK example in section 7, **passing the full DN is unnecessary** as with standalone connections.

Conditions for this approach to be reliable:

- The server executes a single Modify request **atomically** and applies modifications in order.
- `appRevision` exists with the old value; deleting a specific non-existent value must fail the request.
- The schema permits deleting/adding the version value, the service account has permission, and the attribute is single-valued.
- No other writer updates `description` while **bypassing** the version attribute.
- Integration tests must verify that when the condition fails, **none of the request's changes** are applied.

This is not Assertion Control and should not be assumed to work identically for `Delete`/`ModifyDN` operations or server-managed operational attributes. For critical workflows, prefer an explicit API/server contract for conditional updates.

## 9. How Do Conditional Add, Delete, and Rename Differ?

**Add:** LDAP `Add` of an entry at an **already existing** DN is normally rejected with `entryAlreadyExists`. This allows multiple requests competing for **the same DN** to let only one succeed. Do not turn "check existence then Add" into your uniqueness guarantee; **the server's Add operation** decides. If "email must be unique" across **multiple different DNs**, DN uniqueness alone is insufficient — you need a server unique-attribute mechanism or an appropriate coordinating data store.

**Delete:** If the UI read an entry and another user subsequently edited it, an unconditional `ldapTemplate.unbind(dn)` can wipe out the newer changes. With RFC 4528 support, send a **Delete request with an assertion** checking the expected `appRevision`. Do not use a separate `lookup` or `Compare` as a substitute.

**ModifyDN/Rename:** Renaming an RDN or moving an entry can also conflict if entry attributes changed. When supported by the server, attach an assertion to the **ModifyDN request** to verify the target entry's version per RFC. You must also handle duplicate destination DNs, permissions in both old and new branches, and directory constraints.

**Search/Compare:** The RFC allows Assertion Control on them, yet they are **read/compare operations**, not locks held across a subsequent write. Never run an asserted search/compare before an **unasserted** modify and assume the two-request sequence is atomic.

## 10. Limitations to Understand

| Topic | Limitation / Warning |
| --- | --- |
| Single entry vs. multiple entries | An atomic `ModifyRequest` on **one entry** does not create a multi-entry transaction. |
| Multiple servers/replicas | You must account for routing, replication lag, and the directory's conflict resolution policy. |
| Version token | If a writer forgets to increment the version, version assertions may miss changes. |
| Time-based tokens | `modifyTimestamp` does not guarantee uniqueness or sufficient resolution. |
| ACLs | The caller must be permitted to evaluate assertion attributes and perform updates; servers may mask information. |
| Schema | The CAS attribute must be permitted by objectClass, have appropriate syntax/matching rules, and be writable. |
| Unsupported control | `critical=TRUE` must fail closed; never fall back to an unchecked write. |
| Timeouts | You cannot assume the server did not write just because the client received no response. |
| Result ordering | Re-reading from another replica may show stale data under eventual consistency. |
| Assertion complexity | Overly complex filters can increase server cost and leak information via differing error behaviors. |

### 10.1. Post-Send Timeout Is a Hard Edge Case

Suppose a client sends `(appRevision=7)` with a `Modify` to move to `8`, but loses connectivity **after the server receives the request**:

- The client cannot know whether the server committed or not.
- If it retries the exact request expecting `7` after the server already wrote `8`, the server returns `assertionFailed`. This **does not necessarily** mean the first attempt failed.
- Re-reading can confirm the current version/data, while still accounting for replica lag and other writers' updates.
- For business flows requiring *exactly-once effects*, you may need application-level operation IDs/idempotency or a responsible transactional system — Assertion Control by itself does not turn network communication into exactly-once.

Therefore, never write:

```java
// Business bug: catching any exception and resending
// an unasserted update command.
// ldapTemplate.modifyAttributes(dn, mods);
```

Retrying without a precondition can **completely defeat lost-update protection**.

## 11. Testing Against a Real Directory

Mocking repositories or `LdapTemplate` does not prove RFC 4528 server support, valid BER encoding, ACL permissions, or atomic check-and-write behavior. Use a **test LDAP directory** with schema, fixtures, and permissions matching the target environment.

Suggested fixture:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: trainingVersionedPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
description: Initial value
appRevision: 7
```

Load this fixture only after loading the custom schema for `trainingVersionedPerson` and `appRevision`; never insert unknown attributes into `inetOrgPerson` before the server permits them.

### 11.1. Key Test Scenarios

| Test | Steps | Expected |
| --- | --- | --- |
| Successful write | Modify with assertion `(appRevision=7)`, updating description and version to 8. | Success; both fields change as requested. |
| Write on stale version | Next Modify still expecting `7`. | `assertionFailed (122)`; description/revision not overwritten. |
| Two competing writers | A and B both read `7` and send asserted requests concurrently. | **Exactly one** operation succeeds; the other is rejected. |
| Unsupported control | Target an endpoint lacking control support with `critical=TRUE`. | Unsupported extension error; strictly no unconditional fallback write. |
| Missing token | Assertion `(appRevision=7)` on an entry without a revision. | Condition fails/undefined; write does not happen. |
| Insufficient ACLs | Write with an account lacking Modify or assertion-attribute read rights. | Server rejects; not misclassified as conflict. |
| Schema violation | Use a disallowed field or invalid version value. | Server rejects; entry is not partially updated. |
| Retry after timeout | Simulate response loss after sending. | App re-reads/verifies state; no unconditional retry. |
| Lagging replica | Read from replica A, write to B under replication lag. | Verify consistency policy; do not assume instant cross-replica sync. |

### 11.2. Example Double-Write Test Scenario

Assume `conn` is a TLS-enabled `LDAPConnection` to a test directory, the `appRevision=7` fixture is loaded, and `dn` is the full DN:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import com.unboundid.ldap.sdk.Entry;
import org.junit.jupiter.api.Test;

@Test
void rejectsStaleSecondWrite() throws Exception {
    ConditionalPersonWriter.changeDescription(
            conn, dn, "7", "8", "Value A");

    assertThrows(ConcurrentModificationException.class, () ->
            ConditionalPersonWriter.changeDescription(
                    conn, dn, "7", "8", "Value B"));

    Entry after = conn.getEntry(dn, "description", "appRevision");
    assertEquals("Value A", after.getAttributeValue("description"));
    assertEquals("8", after.getAttributeValue("appRevision"));
}
```

This is an **illustrative JUnit method**, placed inside a test class where `conn`/`dn` are initialized by fixture setup. To test **true concurrency**, use **two independent connections**, synchronize dispatch using a barrier/latch, and run multiple iterations with reset fixtures. Do not assume A always wins; assert only the count of successful updates and the final state.

For the `DELETE old value + ADD new value` approach in section 8, test similarly: when two writers both delete `appRevision=7`, one request must fail and **must not** apply its `description` update.

## 12. Application Integration Strategy

A maintainable design separates:

1. **Read service:** reads entries and version tokens, returning data and token to authorized clients.
2. **Validation/authorization:** determines which DNs and fields the caller may edit; validates input values and DN syntax.
3. **Conditional write gateway:** executes **one LDAP operation** with an assertion or server-provided atomic check.
4. **Conflict handler:** distinguishes `122` from server errors, returning 409/412 per API contract and prompting the user to reload.
5. **Observability:** tracks conflict counts, timeouts, unsupported controls, schema/ACL errors, and latency without logging credentials or sensitive data.

```mermaid
flowchart TD
    A["Client reads entry + revision"] --> B["Edits data on client"]
    B --> C["API validate + authorize"]
    C --> D["ModifyRequest + Assertion Control"]
    D --> E{"Directory: revision still matches?"}
    E -->|Yes| F["Atomically update fields + revision"]
    E -->|No| G["assertionFailed 122"]
    F --> H["Return success response"]
    G --> I["Return conflict, ask to reload/merge"]
```

When running multiple Spring Boot instances, using a **server-side assertion** avoids relying on in-memory `synchronized` locks on a single instance. However, cross-replica and multi-entry guarantees still depend on the directory's consistency/transaction model and system architecture.

## 13. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| `lookup`, check in Java, then `save` | Leaves a TOCTOU window. | Put the precondition inside the write request itself. |
| Assuming `@Version` works like JPA without checking LDAP | The LDAP module has a different contract. | Verify actual support; use server-side CAS when needed. |
| Setting `critical=false` for mandatory guarded writes | Server may ignore control and still write. | Set `critical=true`; fail if server lacks support. |
| Sending UTF-8 filter bytes in `BasicControl` | RFC requires a **BER Filter**. | Use an LDAP SDK/compliant encoder, not DIY encoding. |
| Using `modifyTimestamp` as a version without checking resolution | Can miss updates or fail in filters. | Pick a well-defined CAS token. |
| Updating data without updating `appRevision` | Other writers still see old version and keep writing. | Update data and revision in the same ModifyRequest. |
| Accepting arbitrary `nextRevision` from client | Client can break optimistic locking rules. | Have the service derive the next version from the read token and validate bounds. |
| Treating `assertionFailed` like bad password or schema error | Returns wrong message/HTTP status code. | Classify LDAP result codes accurately. |
| Retrying timeouts with an unconditional write | Can cause lost updates. | Re-read and apply idempotency/reconciliation. |
| Using an assertion across multiple entries and thinking it is a transaction | Does not guarantee all-or-nothing across entries. | Use supported server transaction protocols or an orchestration workflow. |
| Skipping ACL checks for attributes used in assertions | Server may reject or fail to evaluate condition. | Configure least-privilege read/compare and write ACLs. |

## 14. Practice Exercises

**Exercise 1.** Requests A and B both read `appRevision=7`. A writes `8`, and B also tries to write `8`. Why does unconditional `repository.save(...)` fail to prevent a lost update?

**Answer:** Both requests relied on stale state, yet the write carries no server-side condition check. B can overwrite A. You need a write request checking `(appRevision=7)` or an equivalent atomic CAS mechanism.

**Exercise 2.** What is the Assertion Control's OID? When the condition fails, what result code does the server return?

**Answer:** OID `1.3.6.1.1.12`; result `assertionFailed` code **122**. For update operations, precondition evaluation and request execution happen atomically under RFC 4528.

**Exercise 3.** Why should `critical=TRUE` be used when a business workflow *requires* Assertion Control?

**Answer:** If the server does not support it, the request must fail. With `critical=FALSE`, the server may ignore the control and execute the write unconditionally, losing concurrency protection.

**Exercise 4.** Describe an alternative using only LDAP Modify on the same entry without Assertion Control.

**Answer:** In **one ModifyRequest**, delete the exact old `appRevision`, add the new version, and update business fields. If deleting the old value fails because it is gone, the server rejects the whole Modify. Verify single-valued attribute rules, schema, ACLs, and atomicity on the target server.

**Exercise 5.** Can `modifyTimestamp` be used as a version on every directory?

**Answer:** No. Resolution, uniqueness, schema, read permissions, and filterability of operational attributes vary across directories and replication topologies. Use a concurrency token with a clear contract.

**Exercise 6.** A client sends an asserted Modify, then loses network connectivity and receives no response. Can we be sure the server did not write?

**Answer:** No. The server may have finished processing before the connection dropped. Re-check state, evaluate idempotency, and never retry by stripping the assertion.

**Exercise 7.** Why does adding two independent entries not become a transaction just because each operation carries an Assertion Control?

**Answer:** An assertion enforces a condition for **each individual operation on its target entry**; it does not combine multiple LDAP requests/entries into one atomic transaction. Server-side transaction support or a separate orchestration/recovery flow is required.

## 15. Key Takeaways

- **Client-side read–check–write is not atomic**; multiple requests can pass the same check before any entry modification occurs.
- **RFC 4528 Assertion Control** (OID `1.3.6.1.1.12`) lets the server evaluate a precondition and apply the update as one atomic action; failed conditions return **`assertionFailed (122)`**.
- Set **`critical=TRUE`** when correctness depends on the control; if unsupported by the server, **abort the write** instead of falling back to an unguarded write.
- For optimistic locking, put the **expected revision** in the assertion and update **data + revision in the same ModifyRequest**. All writers must adhere to the token contract.
- `LdapRepository` and `LdapTemplate` do not include JPA-style optimistic locking by default; when request controls are needed, use a supporting integration layer or a server-verified atomic Modify pattern.
- Distinguish **conflicts**, **ACL/schema errors**, **unsupported controls**, and **ambiguous timeouts**; apply deliberate retry/merge logic.
- Protecting a single entry is not equivalent to multi-entry transactions or instant cross-replica consistency.

## References

- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): OID, BER filters, scope of applicability, result code 122, and atomicity rules.
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Modify, controls, and operation results.
- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `modifyAttributes` and `executeReadWrite`.
- [UnboundID LDAP SDK — Using Controls](https://docs.ldap.com/ldap-sdk/docs/getting-started/controls.html): Java code using `AssertionRequestControl` and handling `ASSERTION_FAILED`.
