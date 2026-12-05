# Pre-Write Condition Checks and Limiting Race Conditions

In **SPRING_DATA_LDAP**, a Java application interacts with an LDAP directory service through Spring Data LDAP repositories, ODM entities, and `LdapTemplate`. Each entry has a DN (*Distinguished Name*), `objectClass` values, and attributes constrained by the schema. When multiple requests or instances modify the same user, group, or configuration entry concurrently, the key question is not just **how to write the data**, but **how to ensure the checked state still holds at write time**.

A seemingly logical flow like "read entry → check version/permissions/value → write change" can still suffer from a **race condition**. Between the read step and the write step, another thread may update or delete the entry. Spring Data LDAP does not automatically turn this sequence of operations into an isolated transaction like relational database transactions.

This lesson distinguishes **pre-write checks for business logic** from **conditions checked by the server alongside the write operation**; explains atomic LDAP Modify within a single entry, two approaches to reducing lost updates, conflict handling, multi-entry boundaries, and practical testing.

## 1. Where Do Race Conditions Occur?

Suppose user Lan's entry currently has an old email address:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Two administrators read this entry concurrently and change the email:

```text
Time         Admin A                       Admin B
---------    ---------------------------   ----------------------------
t0           Reads mail=lan@example.org
t1                                         Reads mail=lan@example.org
t2           Checks mail is still old
t3                                         Checks mail is still old
t4           Writes mail=lan.a@example.org
t5                                         Writes mail=lan.b@example.org
t6           Displays "saved"
t7                                         Displays "saved"
Result       A's value is overwritten without A knowing.
```

This is a **lost update**: both writers acted on a previously read state, and the later write overwrites the earlier write. LDAP Modify guarantees that **each request modifying a single entry is applied atomically**, but it does not automatically reject a later request just because the writer read stale data.

Another variant is **TOCTOU** (*time-of-check to time-of-use*):

```text
Thread A:   lookup(DN) -> entry exists
Thread B:                             delete(DN)
Thread A:                                         modify(DN) -> noSuchObject
```

Or:

```text
Thread A:   search("(uid=lan)") -> user not found
Thread B:                             add(uid=lan,...)
Thread A:                                         add(uid=lan,...) -> entryAlreadyExists
```

A check returning true at `t0` **does not prove** the condition still holds at `t1`. You must distinguish which checks only provide early user feedback from which conditions must be **enforced by the LDAP server at write time**.

## 2. Classifying Pre-Write Conditions

Not every check solves the same problem:

| Condition | Example | Where Is It Checked? | Does It Prevent Race Conditions Alone? |
|---|---|---|---|
| Data syntax | Valid email format; non-empty username | Java service/validation | **No** |
| Valid DN | Build DN with `LdapNameBuilder` instead of string concatenation | Client; server also validates LDAP DN | **No** |
| Schema | `objectClass` allows the attribute; `sn` is required | LDAP server; can pre-validate on client | Server enforces schema, yet **does not** prevent lost updates alone |
| ACL / write permission | Bind account has permission to edit `mail` | LDAP server while processing request | Permissions are checked at write time; does not replace version checks |
| Entry/parent existence | Target DN or parent DN is valid | Early lookup and LDAP result code of write operation | Standalone check **no** |
| Value is still the expected version | `appRevision = r7` before modifying | Must be checked **together with the write operation** | **Possibly**, if using an appropriate conditional update mechanism |
| Uniqueness | No two entries share the same DN; a `uid` is unique within a tenant | Server guarantees DN uniqueness; `uid` uniqueness needs its own mechanism | Search before write **no** |
| Multi-entry rule | Do not delete user while still in a critical group | Business logic; multi-entry server/coordination mechanism | Cannot be guaranteed system-wide by two independent LDAP requests |

**Principle:** validate early so users receive clear errors, but for conditions essential to correctness, let the **server verify them at the commit point of the LDAP operation**. If no corresponding enforcement mechanism exists, assume the race possibility remains and design detection/recovery accordingly.

## 3. What a Single LDAP Modify Actually Guarantees

LDAPv3 provides separate operations such as Add, Delete, Modify, ModifyDN, and Compare. Under RFC 4511, changes within **a single `ModifyRequest`** for **a single entry** are processed in order as **one atomic operation**: if any change fails, the request must not be partially applied.

Example updating two attributes on the same entry:

```text
ModifyRequest: uid=lan,ou=people,dc=example,dc=org
  replace mail        = lan.new@example.org
  replace description = Updated by profile service

=> Server accepts both changes or rejects the request.
```

With Spring LDAP, `LdapTemplate.modifyAttributes(...)` can send multiple `ModificationItem`s in a single operation:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

void changeContact(LdapTemplate ldapTemplate, Name relativeDn,
                   String newEmail, String description) {
    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newEmail)),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description))
    };
    ldapTemplate.modifyAttributes(relativeDn, changes);
}
```

Here, `relativeDn` is relative to `LdapContextSource.base`. For example, if the connection base is `dc=example,dc=org`, the name to pass is `uid=lan,ou=people`; do not append the suffix twice.

**What LDAP Modify does NOT guarantee on its own:**

- It does not automatically reject request B merely because B read a snapshot before A wrote.
- It does not create an ACID transaction across multiple entries (for example, a user and two groups).
- It does not guarantee that a newly written version is immediately visible when reading from **another replica**.
- It does not infer rules like "update only if the email value has not changed" unless the request includes such a condition.

Do not confuse the **atomicity of an individual ModifyRequest** with **isolation across multiple operations** or cross-replica consistency.

## 4. When Are Standalone Checks Enough?

Some checks are useful without needing a compare-and-swap mechanism:

1. **Syntax/format:** reject empty emails or DNs containing invalid input before sending an LDAP request.
2. **Business messaging:** check that a group exists to provide a friendly explanation; still handle `noSuchObject` if the entry is deleted after the check.
3. **Adding a single value:** a `ModifyRequest` with `ADD_ATTRIBUTE` can add one member to a group without reading the whole `member` list and overwriting it.
4. **Creating an entry at a fixed DN:** send an LDAP `AddRequest` so the server enforces **DN uniqueness**, rather than calling `lookup` first and then `add`.

Example adding exactly one DN to `groupOfNames.member`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

void addMember(LdapTemplate ldapTemplate, Name groupRelativeDn,
               Name userFullDn) {
    ModificationItem item = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", userFullDn.toString()));
    ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[] {item});
}
```

The LDAP server checks schema/ACLs and rules for existing values. If the `member` value already exists, the server may return `attributeOrValueExists`; if the group was deleted, it may return `noSuchObject`. **Do not read all members, add to a Java `List`, and then `REPLACE_ATTRIBUTE` the whole list**, because that easily overwrites someone else's change.

The condition "no other entry has the same DN" is enforced on the server by LDAP Add. However, requiring **`uid` uniqueness across all containers/tenants** is not guaranteed simply by Adding under one DN: two different DNs can still carry the same `uid`. That case requires naming rules, a server uniqueness mechanism, or a centralized identity allocation service.

## 5. Optimistic Concurrency: Storing and Checking an Entry Version

When two writers modify an attribute or group of attributes concurrently, we need to know whether **the snapshot the request relies on** is still the latest version. A common solution is *optimistic concurrency control*.

Model:

```text
Initial entry:
  mail        = lan@example.org
  appRevision = 7

Admin A reads revision=7
Admin B reads revision=7
           |
Admin A: conditional write expected=7 -> new mail, revision=8
           |
Admin B: conditional write expected=7 -> CONFLICT (current revision != 7)
```

`appRevision` is an **illustrative application-managed attribute**, **not** a default attribute of `inetOrgPerson`. Before using it in production, extend the appropriate schema/objectClass, define its syntax and single-value constraint, grant proper ACLs, and ensure all relevant writers follow the revision-update protocol.

You can use a unique revision token per update, such as a new UUID instead of an integer, to reduce the **ABA** risk (state changing and returning to the same token). Stable identifiers like `entryUUID`/`objectGUID` tell you **which entry**, not **which update revision**.

### 5.1. Reading the Snapshot Needed to Build the Condition

Java 17 example with `LdapTemplate`:

**`PersonSnapshot.java`**

```java
package com.example.ldap;

public record PersonSnapshot(
        String revision,
        String email
) {}
```

**`PersonEmailStore.java` — read part**

```java
package com.example.ldap;

import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PersonEmailStore {
    private final LdapTemplate ldapTemplate;

    public PersonEmailStore(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonSnapshot load(Name relativeDn) {
        AttributesMapper<PersonSnapshot> mapper = attrs ->
                new PersonSnapshot(
                        required(attrs, "appRevision"),
                        optional(attrs, "mail"));

        return ldapTemplate.lookup(relativeDn, mapper);
    }

    private static String required(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            throw new IllegalStateException(
                    "Unable to read revision/attribute: " + name);
        }
        return (String) attr.get();
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null : (String) attr.get();
    }
}
```

To call it:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();
PersonSnapshot snapshot = store.load(relativeDn);

// UI/API carries snapshot.revision() as the read version/ETag.
// Do not treat calling load() as locking against overwrites.
```

**Important:** `load()` only fetches a read snapshot. If you subsequently call `modifyAttributes` with a plain `REPLACE_ATTRIBUTE`, the race condition **still remains**. You need one of the following **server-side conditional update** mechanisms.

## 6. Approach 1: Using LDAP Assertion Control (RFC 4528)

LDAP Assertion Control lets a client attach a **filter condition** to an LDAP operation such as Modify, Delete, or ModifyDN (when supported by the server). The server must evaluate the condition against the target entry **as part of the operation**, not as a separate `CompareRequest` followed by a write.

Conceptual example:

```text
ModifyRequest:
  object: uid=lan,ou=people,dc=example,dc=org
  controls:
    Assertion Control
      OID        = 1.3.6.1.1.12
      critical   = true
      condition  = (appRevision=7)
  changes:
    replace mail        -> lan.new@example.org
    replace appRevision -> 8
```

If the entry still has `appRevision=7`, the server can accept the request and update both email and revision. If the condition no longer holds, the server returns **`assertionFailed (122)`** and **does not apply** the change. If the server does not understand the **critical control**, it must reject the request per LDAP rules (e.g., `unavailableCriticalExtension (12)`) rather than silently ignoring the condition.

### 6.1. Notes on Java/Spring LDAP Integration

In JNDI, `javax.naming.ldap.LdapContext` supports `setRequestControls(...)`, and `BasicControl` can hold the control OID, criticality, and BER-encoded value. However, the Assertion Control value is a **BER-encoded LDAP Filter per RFC 4528**, **not** the UTF-8 byte array of the string `"(appRevision=7)"`.

The following **pseudocode** shows the operation sequence and is intentionally not complete compilable code:

```java
// PSEUDOCODE: encodeFilterBer(...) requires a proper RFC 4511 ASN.1/BER encoder.
// LdapContext allows attaching request controls before a ModifyRequest.
byte[] assertionBer = encodeFilterBer("(appRevision=7)");
Control assertion = new BasicControl(
        "1.3.6.1.1.12", true, assertionBer);

ldapContext.setRequestControls(new Control[] { assertion });
try {
    ldapContext.modifyAttributes(relativeDn, changes);
} finally {
    ldapContext.setRequestControls(null);
    ldapContext.close();
}
```

Do not copy this pseudocode directly into a project without an LDAP Filter BER encoding library, verified server control support, and proper context closing/return handling. In Spring LDAP, `LdapTemplate` has extension points for context/`DirContext` processing in some APIs, but **`repository.save()` does not send an Assertion Control by default**. Check API compatibility, pooling, and control lifecycle in your target version.

Set **`critical=true`** for mandatory conditions so the server cannot ignore the check and still write data. Test the scenario where the server does not support the control before deploying.

**Caution when using metadata as a revision:** `modifyTimestamp` is an operational attribute commonly maintained by servers, but its resolution, write timing, read permissions, and replication behavior vary; two rapid changes can prevent it from serving as a unique token. `uSNChanged` in Active Directory is also not a replica-independent global version. If you use them as preconditions, prove the backend semantics rather than treating them as universal CAS tokens.

## 7. Approach 2: One ModifyRequest Checking Version by Removing the Old Value

When the backend does not support Assertion Control, a useful approach for an **application-managed revision attribute** is placing **removing the old revision**, **adding the new revision**, and **updating the data** inside **the same `ModifyRequest`**.

Under LDAP Modify, if a request attempts to **remove a specific value** of an attribute and that value does not exist, the server must return an error; and because all modifications in the request are applied atomically, the other modifications in the request **are not committed**. Consequently, a subsequent request carrying a stale expected revision is rejected.

Example:

```text
Current entry: appRevision = r7

ModifyRequest A:
  delete appRevision: r7
  add    appRevision: r8
  replace mail: lan.a@example.org
  => SUCCESS

ModifyRequest B (still thinks revision is r7):
  delete appRevision: r7   <-- value r7 is gone
  add    appRevision: r9
  replace mail: lan.b@example.org
  => FAIL; none of B's changes are applied
```

This approach requires **server compliance with LDAP Modify semantics**, a **single-valued** revision attribute whose schema permits delete/add in the same request, and **all writers** adhering to the revision update rule. In schemas where deleting a required attribute is rejected even when the same request re-adds it, test thoroughly or prefer Assertion Control rather than assuming it will always be accepted.

**`PersonEmailStore.java` — conditional update method** (added to the class in section 5):

```java
import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public String updateEmailIfRevisionMatches(
        Name relativeDn, String expectedRevision, String newEmail) {

    if (expectedRevision == null || expectedRevision.isBlank()) {
        throw new IllegalArgumentException("Missing expectedRevision");
    }
    if (newEmail == null || newEmail.isBlank()) {
        throw new IllegalArgumentException("Email must not be blank");
    }

    String newRevision = UUID.randomUUID().toString();

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("appRevision", expectedRevision)),
        new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("appRevision", newRevision)),
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newEmail))
    };

    // Single LDAP Modify operation; do not split into three calls.
    ldapTemplate.modifyAttributes(relativeDn, changes);
    return newRevision;
}
```

This code illustrates **write logic** that can live in `PersonEmailStore`; `appRevision` must exist on the entry and be permitted by the schema. The method does not translate errors directly into HTTP statuses, because Spring LDAP/JNDI expose different exception classes depending on the root cause.

When a writer sends an `expectedRevision` that no longer exists, the server can return result code **`noSuchAttribute (16)`** for the revision deletion step; Spring LDAP translates the exception into the version-appropriate `NamingException`/`DataAccessException` subclass. **Do not automatically map every `noSuchAttribute` to "409 conflict"** when the request includes other operations or the server schema/ACLs behave unexpectedly. The service layer should classify errors in the operation context and may re-read the entry to inspect the actual revision.

**Why is a standalone `REPLACE_ATTRIBUTE("appRevision", next)` insufficient?** Because `REPLACE_ATTRIBUTE` does not require the old value to match `expectedRevision`. Two threads can both overwrite without detecting a conflict. Request atomicity is not the same as conditional execution.

## 8. Building APIs to Return Conflicts Instead of Silently Overwriting

In an editing API, return the **revision** alongside the read payload:

```json
{
  "dn": "uid=lan,ou=people,dc=example,dc=org",
  "displayName": "Lan Nguyen",
  "email": "lan@example.org",
  "revision": "9e19ad6e-87db-49d1-b5dd-8d451b29e5cd"
}
```

The client submits its edit together with the revision it read. The backend performs a conditional write using one of the two approaches above.

```text
GET /people/lan
  -> old email, revision=r7
          |
          v
PUT /people/lan
  body: new email; expectedRevision=r7
          |
          v
Conditional LDAP Modify
  |
  +-- Condition holds     -> write; return new revision
  |
  +-- No longer matches   -> CONFLICT; return controlled fresh state
  |
  +-- ACL/schema/network error -> corresponding error; do not report as conflict
```

When building a REST API, you can use `ETag`/`If-Match` and return `412 Precondition Failed` when the resource version has changed (or `409 Conflict` per your application contract). More important than the exact HTTP status code is **never returning 200 success when the operation was rejected** and **never auto-retrying by overwriting the latest snapshot** before the user resolves the conflict.

When a conflict occurs:

1. Inform the user that the edited version is stale.
2. Re-read **from the appropriate write source** to obtain the latest revision and content per backend semantics.
3. Show the user the diff or recompute the business change.
4. Send a request with the new revision once the user confirms; never swap in the new `expectedRevision` while keeping stale payload fields and blindly re-writing.

For operations that may be retried after network errors, distinguish **"server did not write"** from **"server wrote but the client missed the response"**. Re-check the revision/value or use an operation ID/idempotency design before repeating a non-idempotent operation.

## 9. What Pre-Write Checks **Cannot** Guarantee

### 9.1. `exists()` Followed by `bind()` Does Not Protect Uniqueness

Unsafe pattern:

```java
// Between the two calls, another request can create the entry.
if (!ldapTemplate.nameExists(relativeDn)) {
    // Call bind/create via the appropriate API...
}
```

Even if `nameExists` returns false, the entry can be created immediately afterward. When creating an entry at a non-existent DN, **send an LDAP Add** and let the server detect duplicate DNs (result code `entryAlreadyExists (68)`). When multiple containers can hold the same `uid`, duplicate DNs and duplicate `uid`s are two separate problems.

### 9.2. LDAP Compare Followed by Modify Still Has TOCTOU

`CompareRequest` is a separate protocol operation that can confirm `(appRevision=r7)` at comparison time. However, the sequence:

```text
Compare(appRevision=r7) -> true
                  [another writer modifies entry]
Modify(mail=...)    -> can still overwrite
```

still has a race. To prevent lost updates, attach the condition to **the same** write operation or use an equivalent server-side mechanism.

### 9.3. Adding a Member to a Group and Deleting a User Touch Two Entries

Example:

```text
Thread A: checks uid=lan exists
Thread B: deletes uid=lan
Thread A: adds Lan's DN to group.member
```

The result can be a group holding a **dangling DN reference to a deleted entry**. Both the user deletion and the group modification can succeed according to the LDAP server; each request enforces rules only for the entry it touches.

Some backends provide referential integrity plugins, overlays, or transaction extensions. **Never assume** every server has such features enabled. When multi-entry consistency is needed, consider:

- Server-side referential integrity / uniqueness constraints that are supported and properly enabled.
- LDAP Transactions extension (RFC 5805) **if** the server and client truly support and have tested it.
- Coordination through a controlled single writer/queue, versioning, and a reconciliation job to fix broken links.
- Designing systems to tolerate **eventual consistency** for permissible relationships, while never relying on unverified data for critical authorization grants.

An application-tier distributed lock can reduce contention among participating instances, but **it cannot block external writers**, does not create a transaction on the LDAP server, and can fail on lease expiration or network partitions.

### 9.4. Rename/Move Is Not Just Editing One Attribute

`ModifyDN` renames an entry or moves it to another container depending on server capabilities. Checking "target DN does not exist yet" before renaming is still TOCTOU. You must handle duplicate target errors, insufficient permissions, and updating `member` DN references in groups.

If an entry carries a revision attribute, carefully evaluate renames: the old DN can become invalid even if the token stays the same, or the object may move across naming contexts/replicas. Do not rely solely on `uid` as an immutable key; identify the true entry identity and the operations requiring protection.

## 10. Do Repository `save` and Optimistic Locking Work Automatically?

In several other Spring Data modules, learners often see `@Version` and assume `repository.save(entity)` always rejects updates when another writer interferes. **Do not carry that assumption into Spring Data LDAP.**

Example:

```java
public interface PersonRepository
        extends org.springframework.data.ldap.repository.LdapRepository<PersonEntry> {
}
```

`LdapRepository<T>` uses ODM entities annotated with `@Entry` and `@Id Name`; `save` performs the corresponding operations through the LDAP layer. It **does not automatically turn every update into a CAS operation** just because the application read the entity beforehand. When lost-update protection is required, verify your exact Spring Data LDAP version and the conditional-write mechanism used in the actual write path.

One architectural option is:

```text
PersonRepository   -> read entities, standard queries
PersonWriteService -> validate request + conditional LdapTemplate Modify
                            |
                            v
                       LDAP server
```

When updating only a verified single attribute, `LdapTemplate.modifyAttributes` with `ModificationItem`s describing the exact change is typically easier to control than a "read entire entity → edit one field → save entire entity" cycle.

**Nor does** every change require an optimistic lock. Independent single-value updates to multi-valued attributes using Add/Delete or idempotent operations can be a better fit, provided the business logic accepts server semantics and has a retry policy.

## 11. Replicas, Topology, and Read-After-Write

An LDAP application may read from replica A while writing to writable server B:

```text
                 Application
                  /        \
                 v          v
            Read replica   Write server
                 A             B
                 |             |
                 +-- replication --+
                       (has lag)
```

If A has not yet received the new data from B, a read-after-write may return the **old revision**. This does not prove the conditional write on B failed; it may simply be **replication lag**. Conversely, writers sending conditional updates to two different writable servers before replicas converge can encounter backend-specific replication conflicts/resolution behavior.

For flows requiring consistent read–modify–write, clearly establish:

1. Which server/naming context receives **writes**.
2. Which **read** source is allowed to supply revisions for CAS.
3. Whether **read-your-writes** or reading from the same writable authority is guaranteed.
4. When referral/failover happens, which server operations may be routed to.
5. What error or status the API reports when multi-region data has not yet converged.

Atomic LDAP Modify on a single server **does not provide global serializability** across a replicated topology. Test against a production-equivalent topology if consistency is a critical requirement.

## 12. Security and Correctness Must Both Be Enforced

Before writing user/group entries:

| Step | Action to Take |
|---|---|
| Authentication | Verify caller, bind/service identity, and valid tenant |
| Authorization | Enforce business permissions in app; LDAP server still enforces ACLs at write time |
| Target resolution | Look up the exact DN/entry identity; avoid assembling DNs from unverified input |
| Data validation | Schema, format, length limits, allowed mutable attributes |
| State condition | Server checks revision/old value in the same Modify if required by business rules |
| Blast radius limit | Modify only relevant attributes; do not unintentionally overwrite multi-valued lists |
| Audit | Log action, outcome, sanitized revision, request ID; never log passwords/bind secrets |

`LdapQueryBuilder` and `LdapNameBuilder` handle escaping in **different syntaxes**: filter escaping differs from DN escaping. For Assertion Control, you must also **BER-encode** the filter; an escaped filter string is not by itself a valid control value.

Do not log full `Attributes` when investigating conflicts: entries can hold sensitive details such as emails, phone numbers, privilege groups, or authentication attributes. Log only metadata fields needed for troubleshooting without expanding data exposure.

In authorization systems, reading "user is not yet in group" and then deciding to grant access is insufficient to rule out concurrent changes. Distinguish **granting membership succeeded** from **effective current permissions** after the backend applies nested group rules, ACLs, and replication.

## 13. Designing Repeatable Race-Condition Tests

Unit tests verifying `ModificationItem` list construction are helpful, yet they **do not prove** LDAP server atomicity. Write integration tests against a directory whose schema includes `appRevision` or a backend that genuinely supports Assertion Control.

### 13.1. Scenario: Two Writers Using the Same Expected Revision

Fixture:

```text
DN          = uid=lan,ou=people,dc=example,dc=org
mail        = lan@example.org
appRevision = r7
```

Use two threads, have both read `r7`, and release a `CountDownLatch` to dispatch two nearly simultaneous conditional writes:

```text
Thread A: update(expected=r7, mail=a@example.org, next=r8)
Thread B: update(expected=r7, mail=b@example.org, next=r9)
                         |
                         v
Expected outcome:
  SUCCESS requests = 1
  Stale-revision conflict requests = 1
  Final email/revision = the winning writer's pair of values
```

Example **JUnit 5 test skeleton** for a store that maps stale-revision exceptions to `RevisionConflictException` (an application-defined class):

```java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void oneWriterWinsWhenBothUseSameRevision() throws Exception {
    String oldRevision = store.load(userRelativeDn).revision();

    CountDownLatch start = new CountDownLatch(1);
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
        Future<String> a = executor.submit(() -> {
            start.await();
            return store.updateEmailIfRevisionMatches(
                    userRelativeDn, oldRevision, "a@example.org");
        });
        Future<String> b = executor.submit(() -> {
            start.await();
            return store.updateEmailIfRevisionMatches(
                    userRelativeDn, oldRevision, "b@example.org");
        });
        start.countDown();

        // Test skeleton: collect each Future's outcome, classify exceptions
        // into SUCCESS / RevisionConflictException / other error.
        // Assert 1 SUCCESS + 1 CONFLICT and re-read email/revision.
    } finally {
        executor.shutdownNow();
    }
}
```

This skeleton demonstrates how to trigger contention; for a **complete test**, implement the error classifier and outcome assertions rather than treating any arbitrary exception as a conflict. Reset the fixture before/after each test to avoid interference from parallel tests. In real tests, you can use an additional `CountDownLatch` to ensure both threads **are ready before firing**, instead of relying on timing/sleep.

### 13.2. Scenario Matrix to Test

| Case | What to Verify |
|---|---|
| Single writer with valid revision | Write succeeds; both email and revision change |
| Two writers with the same revision | Only one succeeds; the other is explicitly rejected |
| Non-existent revision | Email unchanged; error classified accurately |
| Entry deleted after read | Write fails indicating missing entry; not accidentally recreated |
| Caller lacks permission to modify email/revision | Server rejects; no partial modification |
| Schema forbids `appRevision` | Reports configuration/schema error, **not** conflict |
| Assertion Control unsupported | With critical control, request is rejected rather than ignoring condition |
| Two changes in one `ModifyRequest`, second fails | First change is not committed |
| Reader reads from a lagging replica | Does not mistake stale replica snapshot for authoritative version |
| Concurrent rename/move | Distinguishes missing old DN, duplicate target, or ACL error |
| Concurrent member additions from two requests | Does not lose other members; handles duplicate value |
| Network error after sending Modify | Checks outcome via revision/readback before unsafe retry |

Never run contention tests on a production directory or with credentials allowed to edit admin groups. Use an isolated test LDAP directory, dedicated naming context, and least-privilege ACLs. For two writers hitting **two different writable replicas**, add dedicated topology tests; single-server tests do not prove system-wide consistency.

## 14. Common Design Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Two admins save concurrently and the first loses changes | Unconditional `read -> modify(REPLACE)` | Use Assertion Control or a revision guard in a single ModifyRequest |
| `entryAlreadyExists` occurs even after checking `exists` | TOCTOU between lookup and Add | Handle server Add outcomes; design scoped uniqueness |
| Backend returns 409 for all `noSuchAttribute` errors | Overly broad error classification | Treat as stale revision only when verified to be the guard operation |
| Assuming `repository.save` has automatic `@Version` | Extrapolated from another Spring Data module | Verify actual support; provide an explicit conditional write service |
| Group loses other users' members | Reading full list then calling `REPLACE_ATTRIBUTE` | Use single-value Add/Remove or version conditions |
| Deleting a user leaves old DN in groups | No cross-entry transaction/referential integrity | Server plugin/reconciliation or proper coordination |
| Using `modifyTimestamp` for CAS still loses updates | Timestamp is not a strong enough version token on that backend | Choose a protected revision attribute; verify server semantics |
| API always retries on conflict | Overwrites newer changes with stale data | Re-read, merge, or ask the user to resolve |
| Two-thread test only checks "an exception occurred" | Fails to distinguish conflicts from network/schema/ACL errors | Assert exact error codes and final directory state |
| Immediate readback returns stale data | Reading from a lagging replica | Define read-your-writes policy / authoritative server |

## 15. Self-Check Questions

1. Why is checking `lookup`/`exists` before calling `modify` insufficient to prevent race conditions?
2. How does the atomicity of **one** `ModifyRequest` differ from a multi-entry transaction?
3. When can `REPLACE_ATTRIBUTE` cause lost updates, and why is adding a single value via `ADD_ATTRIBUTE` usually safer than overwriting the entire list?
4. What OID does Assertion Control use, how does it use filters, and why is `critical=true` important?
5. In the approach that deletes the old `appRevision` and adds a new revision in one ModifyRequest, why must a second request carrying the stale revision fail?
6. Why should `modifyTimestamp` or `entryUUID` not be used as an optimistic-lock version by default without verifying backend semantics?
7. When a user's DN is renamed, what happens to DN-based group membership references?
8. When should an API return a conflict versus returning distinct schema/ACL/network errors?
9. Why can replication lag cause a read-after-write to return stale data?
10. What final state and error types must a two-writer test assert to prove lost-update protection?

**Remember:** pre-write data checks catch errors early, yet **do not prevent TOCTOU on their own**. To limit race conditions, prefer single server-enforced operations (Add one DN, Modify one value) and use **server-checked conditions alongside the write** when version protection is needed. LDAP guarantees atomicity within a single ModifyRequest on a single entry, **not** multi-entry transactions or serializability across replicas. Design conflict handling, retries, ACLs, monitoring, and integration tests around actual backend semantics.

### References

- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add, Delete, Modify, Compare, ModifyDN, and Modify atomicity.
- IETF [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): Assertion Control OID `1.3.6.1.1.12` and `assertionFailed` result code.
- IETF [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional transaction extension, not supported by default.
- Spring LDAP API — [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `modifyAttributes`, `lookup`, and core operations.
- Oracle Java SE — [`ModificationItem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html), [`DirContext`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html), and [`LdapContext`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapContext.html).
- Spring Data LDAP Reference — [Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap/repositories.html): ODM entities, LDAP repositories, and limitations compared to repositories for other datastores.
