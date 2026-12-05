# Ensuring Failed Operations Do Not Leave Half-Completed State in Spring LDAP

## 1. What Can a Failed Update Leave Behind?

Suppose an HR service uses **Spring LDAP** to change a user's email, add a phone number, and remove an old note. Another workflow needs to delete an LDAP account, remove references from groups, and update the application database.

If an error occurs between independent calls, state can drift out of sync: the email changed while the note remained; the account was deleted while the database still marks it active; or some group memberships were removed while other groups stayed unchanged.

**The core principle is distinguishing LDAP's atomic unit from the overall business workflow transaction.**

- A single **LDAP Modify request** containing multiple modifications on the **same entry** is applied sequentially by the server **as one atomic operation**: if any modification is invalid, none of the other modifications in that same request are left committed.
- A single **LDAP Delete request** acts on one target entry and does not automatically delete an entire LDAP tree or references in other entries atomically.
- Multiple `modifyAttributes`, `unbind`, `rename`, SQL operations, or external API calls **do not automatically form a shared transaction** simply because they appear inside one Java method.

This lesson belongs to the **Modify and delete** chapter in the **Spring LDAP** module. Related concepts include DNs, schemas, filters, `LdapTemplate`, `DirContextAdapter`, `LdapClient`/ODM, `ContextSource`, authentication, TLS connections, pooling, error handling, and safe directory testing.

**After this lesson, you will be able to:**

1. Identify which LDAP operations are atomic within a single-entry scope.
2. Combine related changes into a single `ModificationItem[]` to avoid partial updates.
3. Distinguish explicit server-rejected errors from **unknown** outcomes after a lost response.
4. Design safe user deletion involving group memberships, SQL data, and dependent services.
5. Apply idempotency, checkpoints, compensation, and reconciliation for multi-step workflows.
6. Test intentional failures, connection drops, ACL/schema constraints, and data consistency.

## 2. Comparing One Modify Request vs. Three Modify Requests

Suppose the initial test entry is:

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

Goal: change email to `alice.new@example.org`, add `+84 28 3333 4444`, and remove **only the single value** `onboarding`, keeping `active`.

### 2.1. Three Requests: Risk of Partial Update

~~~text
Request 1: REPLACE mail                   -> succeeds
Request 2: ADD telephoneNumber            -> succeeds
Request 3: REMOVE description=onboarding  -> fails

Consequence: mail and phone have changed, while description still contains onboarding.
~~~

If Request 3 is rejected by the server, LDAP **does not automatically roll back** the two earlier successful requests.

### 2.2. One Request: Atomic per Entry

~~~text
Single LDAP Modify request
  |
  +-- REPLACE mail
  +-- ADD telephoneNumber
  +-- REMOVE description=onboarding
  |
  v
LDAP server validates the full list, permissions, and schema
  |
  +-- succeeds: applies all three
  |
  +-- rejected: does not partially apply the list
~~~

This rule comes from LDAP Modify semantics. It does not guarantee that servers, extensions, or external applications have no side effects outside the entry; extended effects must be understood per deployment infrastructure.

### 2.3. Key Boundary Table

| Task | Typical Request Count | Atomicity You Can Rely On |
| --- | --- | --- |
| Modify three attributes on one entry using one Modify | 1 | Yes, for that entry's Modify list |
| Modify email then phone using two Modifies | 2 | Only within each individual request |
| Modify user then modify group | 2 | No default shared transaction |
| Delete one childless entry | 1 Delete | Single Delete operation on target entry |
| Delete entire subtree using multiple Deletes | Multiple requests | Can be left partially deleted |
| Modify LDAP then commit SQL | Two systems | No default cross-system atomicity |
| LDAP Modify times out after sending | Possibly one request | Client **does not know** whether server applied it |

Some LDAP servers provide proprietary transaction extensions or overlays. Use them only after verifying the product, version, and real contract; never treat them as default `LdapTemplate` behavior.

## 3. Using ModificationItem[] to Combine Changes

`ModificationItem` is a **JNDI** type representing one attribute modification, typically combining `BasicAttribute` with one of three codes:

| Operation Code | Meaning |
| --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Adds an attribute or specific values |
| `DirContext.REPLACE_ATTRIBUTE` | Resets the attribute's value set |
| `DirContext.REMOVE_ATTRIBUTE` | Removes a specific value or the entire attribute |

Here is an example updating three attributes in **a single call**:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

// Assumes ldapTemplate is an already configured bean.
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

With `ContextSource.base = dc=example,dc=org`, the relative DN `uid=alice,ou=people` points to the full DN `uid=alice,ou=people,dc=example,dc=org`.

If all changes are valid, the expected state is:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=org
mail: alice.new@example.org
telephoneNumber: +84 28 1111 2222
telephoneNumber: +84 28 3333 4444
description: active
~~~

### 3.1. List Order Matters

LDAP Modify processes modifications in the order they appear. When modifying the same attribute, `REMOVE` followed by `ADD` can behave differently from `ADD` followed by `REMOVE`, especially for single-valued attributes or duplicate values.

**"Processed in order" does not mean the server commits each element independently.** The list in one request is still applied as a single atomic operation. Never reorder the array automatically when order dependencies exist.

### 3.2. Atomicity Does Not Prevent a Valid-Yet-Wrong Request

If `telephoneNumber` has three values but code sends `REPLACE_ATTRIBUTE` with only one value, the other numbers are lost. This is a bug in expressing **business intent**, not an atomicity violation.

To append a value to a multi-valued attribute, use `ADD_ATTRIBUTE`; to remove one exact value, use `REMOVE_ATTRIBUTE` with that value. Never replace the entire value set just because a form submitted partial data.

### 3.3. One Invalid Item Fails the Entire Request

If the entry does not have `description: onboarding`, the `REMOVE_ATTRIBUTE` item can fail with `noSuchAttribute` (code 16). Then the entire request fails without applying the email change or phone addition from that request.

If ACLs allow changing `mail` but forbid editing `telephoneNumber`, the server will also reject the entire Modify. **Do not split requests just to let "the permitted part" apply first**, unless business rules accept partial state and have an explicit tracking workflow.

## 4. Why Three modifyAttributes Calls Do Not Form One Transaction

Consider three independent `ModificationItem[]` arrays:

~~~java
ldapTemplate.modifyAttributes(dn, mailChanges);
ldapTemplate.modifyAttributes(dn, phoneChanges);
ldapTemplate.modifyAttributes(dn, noteChanges);
~~~

Each call executes independently. If the first and second calls return successfully, a failure in the third call does not cause Spring LDAP to automatically issue inverse commands to undo the first two steps.

If all three changes share the same success/failure condition and target the same entry, it is better to combine them:

~~~java
ModificationItem[] allChanges = {
    mailChanges[0],
    phoneChanges[0],
    noteChanges[0]
};

ldapTemplate.modifyAttributes(dn, allChanges);
~~~

This snippet assumes each source array holds one item. For dynamic lists, preserve ordering and verify items do not conflict.

**Limitation:** combining into one request only works when all changes belong to **the same entry**. You cannot combine a user update and a group update into one array and expect LDAP to handle two DNs.

## 5. DirContextAdapter Does Not Create Multi-Entry Transactions Either

Spring LDAP lets you read an entry as `DirContextOperations`, modify the adapter state, and send changes once:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "alice")
        .build();

DirContextOperations context = ldapTemplate.lookupContext(dn);

context.setAttributeValue("mail", "alice.new@example.org");
context.addAttributeValue("telephoneNumber", "+84 28 3333 4444");
context.removeAttributeValue("description", "onboarding");

ldapTemplate.modifyAttributes(context);
~~~

The setter/add/remove methods mutate the **client-side object**; `modifyAttributes(context)` is what sends the LDAP Modify. The adapter exposes `getModificationItems()` to inspect the delta.

Keep in mind:

- Do not assume a setter always produces one specific opcode across every version; test against real data and your Spring LDAP version.
- Avoid mutating `context.getAttributes()` directly and assuming dirty tracking detects every edit; prefer `DirContextOperations` methods.
- `lookupContext(dn)` followed by `modifyAttributes(context)` are **two steps separated in time**. The adapter does not resolve concurrent updates happening in between.
- Editing a user via one adapter and a group via another still issues **two requests** with no shared atomicity.

**Creating a new entry and updating an existing entry are different operations:** `LdapTemplate.bind(context)` creates an entry (LDAP Add); `modifyAttributes` modifies an existing entry; `rename` changes the DN/RDN.

## 6. Deleting One Entry Does Not Delete an Entire Branch

To delete an entry with a known DN:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "training-01")
        .build();

ldapTemplate.unbind(dn);
~~~

A standard LDAP Delete acts on **the entry at the target DN**, without automatically deleting an entire subtree or references inside other entries atomically.

### 6.1. Deleting an Entry with Children Is Usually Rejected

~~~text
ou=engineering,ou=people,dc=example,dc=org
  |
  +-- uid=bob
  +-- uid=carol
~~~

Deleting `ou=engineering` with a standard LDAP Delete while children exist returns LDAP result code **66 — notAllowedOnNonLeaf**. `unbind(dn)` is not a "recursively delete everything below" command.

If the application deletes each child manually before deleting the OU:

~~~text
Delete uid=bob     -> succeeds
Delete uid=carol   -> fails
Delete OU          -> cannot complete

The tree lost Bob, while Carol and the OU remain.
~~~

Some LDAP servers offer proprietary subtree-delete extensions/controls, but you must verify support and exact semantics; never assume atomicity for an extension based on the standard Delete API.

### 6.2. Group Membership May Live in Another Entry

A user may be referenced from a group entry:

~~~text
uid=alice,ou=people,...          (user entry)
cn=developers,ou=groups,...      (member attribute contains Alice's DN)
~~~

If the application deletes the user and also updates group membership, those are **two distinct entries** and normally two LDAP requests.

Some servers run a **referential integrity** overlay/plugin that updates references automatically when an entry is deleted or renamed. However, **never assume every server or schema does this**. Before deploying, check infrastructure behavior, group edit permissions, and business requirements.

### 6.3. Deletion Is Hard to Undo Completely

Even if an application saves a copy of attributes and re-Adds the entry after deletion, you **cannot guarantee full restoration** of operational attributes, `entryUUID`, timestamps, credentials, memberships, permissions, or server-managed state. Therefore, "Delete and re-Add on error" is **not a clean rollback**.

For safety, consider **phased deprovisioning**, preserving audit records, verifying preconditions, and performing physical deletion only at the right stage.

## 7. Distinguishing Rejected Results from Indeterminate Outcomes

A write operation has three critical observable states:

| Client Observation | Meaning | How to Handle |
| --- | --- | --- |
| Server confirms **success** | Request processed successfully per contract | Read back if business rules require it |
| Server returns **explicit error** | Request rejected with LDAP code | Handle root cause; never assume success |
| **No response received** | Connection drop, timeout, or network error after sending | Outcome is **unknown**; do not conclude success or failure |

### 7.1. Lost Response After Modify

~~~text
Client                         LDAP server
  |                                 |
  +------ LDAP Modify ------------->|
  |                                 +-- May have already applied
  X <------ Response ---------------|
       Connection drops before receipt
~~~

At this point the client cannot know whether the request committed. Retrying an `ADD_ATTRIBUTE` can encounter `attributeOrValueExists` (code 20) because the first attempt already added the value. Retrying a `REMOVE_ATTRIBUTE` can encounter `noSuchAttribute` (code 16) because the first attempt already removed it.

**Never retry blindly.** First read back the entry state using an authorized account at the proper endpoint, compare against the intent, and check whether another actor modified it in the meantime.

### 7.2. Lost Response After Delete

If Delete was processed by the server but the response was lost, a retry may receive `noSuchObject` (code 32). That could indicate the previous request succeeded, yet **it could also mean a wrong DN, ACL-hidden entry, or deletion by another actor**.

Treat Delete as "completed" only when business policy accepts the target state as entry absence and reconciliation is reliable; never turn every code 32 into proof of successful execution.

### 7.3. Readback Also Has Limits

- Reading from a replica may lag behind the primary write server.
- The read account's ACLs may hide the attribute needing verification.
- Observed data matching the target could have been written by another client.
- After a connection drop, the readback operation itself can also fail.

Therefore, workflows need an **UNKNOWN/PENDING_RECONCILIATION** state rather than forcing every error into "SUCCESS" or "FAILED".

## 8. Atomicity Is Not Isolation: Preventing Lost Updates

A Modify request is atomic, yet it can still **overwrite someone else's newer update**.

~~~text
T1 Client A reads: telephoneNumber = [P1]
T2 Client B adds P2
T3 Client A REPLACES with [P1, P3]

Result can be [P1, P3]; value P2 is lost.
~~~

This is a **lost update**, not the server partially committing a Modify request.

### 8.1. Reducing Lost Update Risk

- To add a multi-valued item, prefer **ADD of the specific value** rather than reading the set and running REPLACE.
- To drop one value, prefer **REMOVE of the specific value** if server/schema allow.
- Never replace the entire value set just because a client submitted one updated field.
- When business logic requires "modify only if entry is still at the version read", consider **LDAP Assertion Control (RFC 4528)** or an equivalent conditional mechanism **if supported by both LDAP server and client**.
- Never assume `modifyTimestamp` is a perfect ETag: consider read permissions, timestamp resolution, replication, and matching rules.

Assertion Control is a server-evaluated precondition attached to the operation; it is **not automatically active** when using `DirContextAdapter` or `LdapQueryBuilder`. How controls are attached depends on the client API and server, and must be integration-tested against your exact versions.

### 8.2. Three Properties Often Conflated

| Concept | One LDAP Modify on One Entry | Multi-Step Workflow |
| --- | --- | --- |
| **Atomicity** | Yes, for the Modify list in the request | None by default |
| **Isolation / lost-update protection** | Does not automatically protect read-then-write in the app | Requires concurrency conditions, versions, or policy |
| **Durability** | Per server contract and configuration after success | Must evaluate each system, replication, and storage |

Never use the word **transaction** without precisely defining the resources and boundaries it covers.

## 9. Designing Multi-Step Updates/Deletes as a Stateful Workflow

When business logic must update multiple entries or multiple systems, instead of pretending a single transaction exists, model **steps that can be observed, retried, and reconciled**.

Example employee deprovisioning workflow:

~~~text
Authorized request
         |
         v
VALIDATE_REQUEST
         |
         v
DISABLE_ACCESS          (using directory-supported mechanism)
         |
         v
REMOVE_GROUP_LINKS      (possibly multiple groups, per-step checkpoint)
         |
         v
DELETE_USER             (LDAP Delete per policy)
         |
         v
SYNC_APPLICATION_DB     (update external state)
         |
         v
COMPLETE
~~~

**This order is illustrative**, not the right order for every system. In a specific infrastructure, group references, disable policies, auditing, and referential-integrity plugins may dictate a different sequence. Align with the IAM/LDAP team before implementing.

### 9.1. Why Include a "Disable Before Delete" Step?

If a user must be removed from many groups, the process can take time. With a **genuine account-disable mechanism recognized by the server and enforced during authentication**, the system reduces the window where the user can keep logging in while deprovisioning runs.

**Never treat writing `description=disabled` as an authentication lock**, unless your infrastructure explicitly enforces it in authentication policies. Directories implement account locking/disabling differently; use features supported by your vendor/schema and security policy.

If the disable step fails, you can halt the workflow and alert operations before proceeding to sensitive steps.

### 9.2. Persisting Durable Checkpoints

Each job needs its own persistent state record, for example:

| Workflow Field | Meaning |
| --- | --- |
| `operationId` | Stable identifier for the deprovision request |
| `targetDn` | Verified DN, stored/logged per data policy |
| `requestedBy` | Authorized caller identity |
| `phase` | VALIDATED, DISABLED, GROUPS_UPDATED, DELETED, COMPLETE |
| `perStepStatus` | PENDING, SUCCEEDED, FAILED, UNKNOWN |
| `attempts` | Bounded attempt counter |
| `lastErrorCategory` | VALIDATION, ACL, SCHEMA, CONFLICT, NETWORK, UNKNOWN |
| `updatedAt` | Timestamp for operations and reconciliation |

Persist progress to durable storage before starting the next step, and record outcomes based on actual evidence. When a response is lost, record **UNKNOWN**, not **FAILED**.

**Never store workflow state only in RAM**: if the process crashes midway through step three, durable records let another worker resume reconciliation instead of deleting the wrong target or looping endlessly.

### 9.3. Intermediate States Must Be Security-Meaningful

A **DISABLED** state is a safer stopping point than "half the groups removed while the account can still log in", provided the disable mechanism actually blocks login. A **GROUPS_PARTIAL** state should be surfaced clearly so operators know group data may be out of sync.

Never mark **COMPLETE** simply because `unbind` returned successfully while SQL updates, group cleanups, or dependent systems are still pending.

## 10. Sagas and Compensation: Useful, Not a Perfect Rollback

A **saga** is a sequence of independent operations where each step produces an outcome and may define a **compensating action** to partially restore business state if a later step fails.

Example workflow:

| Step | Action | When a Failure Occurs After This Step |
| --- | --- | --- |
| 1 | Verify request and target DN | Stop; no data modified yet |
| 2 | Disable account per server policy | Keep disabled if safety takes priority; alert |
| 3 | Remove membership from each group | Reconcile processed groups; retry remaining ones |
| 4 | Delete user per policy | If Delete fails, keep checkpoint and inspect state |
| 5 | Sync SQL / external tasks | Retry independently; never recreate user just to make SQL "succeed" |

### 10.1. Compensation Is Not Symmetric Inversion

Some operations are relatively straightforward to reverse under control: for example, adding a `description` value and later removing it. Even then, "undoing" can still fail due to concurrency, ACLs, or changed data.

**Delete followed by re-Add** usually does not restore state completely:

- Server-managed Entry UUIDs and timestamps will differ.
- Password hashes, password policies, and authentication state may not have been backed up or cannot be reconstructed.
- Group references, ACLs, external IDs, and downstream workflows may already have changed.
- Audit records or plugin side effects are not necessarily undone.

Therefore, **compensation is a deliberately designed business action**, not an ACID rollback guarantee. Sometimes the safest option is **keeping the account disabled** and opening an operations incident instead of recreating an account that might inherit wrong permissions.

### 10.2. Do Not Blindly Snapshot Entire Sensitive Entries

If you need a snapshot for rollback/reconciliation, store only **the strictly necessary attributes** in encrypted storage with tight access controls and retention policies. Never persist plaintext passwords, tokens, full certificates, or sensitive hashes in logs/workflows just to "undo everything".

When large-scale directory restoration is required, rely on administrator backup/restore procedures rather than a script attempting to rebuild thousands of entries.

## 11. An Error-Transparent Orchestration Design: Illustrative Java Code

No shared transaction is assumed in the service. Instead, a durable interface persists progress step by step:

~~~java
public enum DeprovisionPhase {
    VALIDATED,
    ACCESS_DISABLED,
    GROUP_LINKS_UPDATED,
    LDAP_ENTRY_DELETED,
    APPLICATION_SYNCED,
    COMPLETE,
    NEEDS_RECONCILIATION
}
~~~

A set of business contracts:

~~~java
import javax.naming.Name;

public interface DeprovisionJournal {
    // Persist progress durably, keyed by operationId;
    // update conditionally to prevent two workers handling the same operation.
    void checkpoint(String operationId, DeprovisionPhase phase);

    void markUnknown(String operationId, String step);
}

public interface DirectoryAccessPolicy {
    // Must genuinely block authentication using the LDAP server's mechanism.
    void disableUser(Name dn);

    // Remove member references per the actual group model,
    // with checkpointing/reconciliation per group.
    void removeGroupReferences(Name dn);

    // Verify read-back state when response was uncertain.
    boolean entryDefinitelyAbsent(Name dn);
}
~~~

A service **illustrating ordering and boundaries**, not a complete transaction library:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

public class DeprovisionCoordinator {
    private final LdapTemplate ldapTemplate;
    private final DirectoryAccessPolicy accessPolicy;
    private final DeprovisionJournal journal;

    public DeprovisionCoordinator(
            LdapTemplate ldapTemplate,
            DirectoryAccessPolicy accessPolicy,
            DeprovisionJournal journal) {
        this.ldapTemplate = ldapTemplate;
        this.accessPolicy = accessPolicy;
        this.journal = journal;
    }

    public void execute(String operationId, Name dn) {
        // Assumes authentication/authorization, operationId lock,
        // and verification that DN belongs to an allowed OU.
        try {
            journal.checkpoint(
                    operationId, DeprovisionPhase.VALIDATED);

            accessPolicy.disableUser(dn);
            journal.checkpoint(
                    operationId, DeprovisionPhase.ACCESS_DISABLED);

            accessPolicy.removeGroupReferences(dn);
            journal.checkpoint(
                    operationId, DeprovisionPhase.GROUP_LINKS_UPDATED);

            ldapTemplate.unbind(dn);
            journal.checkpoint(
                    operationId, DeprovisionPhase.LDAP_ENTRY_DELETED);

            // External application sync step must run separately
            // and checkpoint upon verified success.
        } catch (RuntimeException failure) {
            journal.markUnknown(operationId, "current-step");
            throw failure;
        }
    }
}
~~~

**Limitations to acknowledge explicitly:**

1. `DeprovisionJournal` is an interface requiring a **durable** implementation, not an in-memory object.
2. This snippet marks unknown on any exception so it **never falsely claims the failed step did nothing**. Production code should **classify errors explicitly**: an explicit server rejection differs from a post-send timeout.
3. Even when `checkpoint` is called right after an LDAP command, if the process crashes **between success and checkpoint**, the journal stays stale. A recovery worker must **reconcile** before re-issuing the operation.
4. `removeGroupReferences` can span multiple LDAP requests. It must checkpoint per group and handle retries/idempotency internally.
5. The service does not yet include `APPLICATION_SYNCED` and `COMPLETE`. Do **not** treat it as a finished workflow; implement the remaining steps per your actual system.
6. Never expect automatic rollback simply because a service layer carries `@Transactional`. A SQL transaction manager annotation does not wrap an LDAP server.

This example establishes clean **boundaries of responsibility**; do not copy it into production without a durable journal, locking, authorization, lifecycle handling, error mapping, and tests.

### 11.1. Every Operation Should Have Preconditions and Postconditions

For example, for the Delete step:

- **Preconditions:** valid request; entry DN verified to match the right person; Delete permission present; workflow reached mandatory checkpoints.
- **Postconditions:** entry is absent from the write source per verification policy; job is marked DELETED.
- **Explicit rejection error:** preserve the prior checkpoint and record the reason.
- **Indeterminate timeout:** mark UNKNOWN, read back / trace request before retrying.

A "retryable" step must be designed to verify target state rather than blindly calling the same API repeatedly.

## 12. Verifying an Atomic Modify with LDIF

An `update-alice.ldif` file expresses multiple changes **in a single Modify request**:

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

The `-` line separates individual modifications. They belong to the same `changetype: modify` record for one DN.

Run **against a test LDAP server** using an authorized editor account:

~~~bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -f update-alice.ldif
~~~

`-W` prompts for the password interactively. Never place credentials in shell command history or logs. LDAPS configuration must verify certificates and hostnames.

### 12.1. Injecting an Intentional Failure to Verify Atomicity

Prepare a dedicated test entry with `mail: before@example.org` and **without** `description: missing-note`.

Test LDIF:

~~~ldif
dn: uid=atomic-test,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: after@example.org
-
delete: description
description: missing-note
~~~

Expected outcome under standard LDAP Modify: deleting a nonexistent value causes the request to be rejected; **`mail` must remain** `before@example.org`. If the new mail appears, check how the request was sent—whether it was split into two records/requests, modified by another actor, or affected by non-standard server/extension behavior.

**Never** run an intentional failure test against a production entry.

### 12.2. Reading Back with ldapsearch

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=atomic-test,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn mail description telephoneNumber
~~~

When using `ContextSource.base = dc=example,dc=org`, Java passes the relative DN `uid=atomic-test,ou=people`, whereas `ldapsearch`'s `-b` parameter usually takes the full DN.

## 13. Integration Testing: Proving "No Half-Completed State"

A unit test can verify that a Java method calls `modifyAttributes` **once** with a three-element array. Only integration tests against a real LDAP server or test container/directory prove schema, ACLs, and execution semantics.

### 13.1. JUnit 5 Example: A Failed Request Must Preserve Mail

Suppose the test fixture provides an `LdapTemplate` pointing to a test server, the `atomic-test` entry exists with `objectClass=inetOrgPerson` and `mail: before@example.org`, and the entry does **not** contain `description: missing-note`.

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.*;

class AtomicModifyIntegrationTest {
    private final LdapTemplate template;

    // Fixture/Spring Test must supply template.
    AtomicModifyIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void invalidSecondChangeCannotPartiallyReplaceMail() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "atomic-test")
                .build();

        ModificationItem[] changes = {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("mail", "after@example.org")
            ),
            new ModificationItem(
                    DirContext.REMOVE_ATTRIBUTE,
                    new BasicAttribute("description", "missing-note")
            )
        };

        assertThrows(RuntimeException.class,
                () -> template.modifyAttributes(dn, changes));

        String mailAfter = template.lookup(
                dn,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("mail").get())
        );

        assertEquals("before@example.org", mailAfter);
    }
}
~~~

**Testing note:** `assertThrows(RuntimeException.class)` above only illustrates that the request is rejected through Spring LDAP's runtime exception hierarchy. In real project code, assert the **specific exception class / LDAP error code** rather than catching any exception. If failure came from a dropped response, the test does not prove atomicity; write dedicated tests for UNKNOWN state handling.

Real tests require a proper fixture, setup/teardown, ACL/schema configuration, and guaranteed initialization of the starting mail value. Do not use a JUnit constructor like the one above without configuring the corresponding parameter injection.

### 13.2. Testing Readback of All Relevant Attributes

When the request **succeeds**, verify:

- `mail` contains the new value.
- `telephoneNumber` contains both old and new numbers.
- `description` still contains `active` and no longer contains `onboarding`.
- `uid`, `cn`, and `sn` remained unchanged.
- Tests do not depend on value order in multi-valued attributes.

In JNDI, `Attribute.get()` reads only one value; to read the full set, use `Attribute.getAll()` and close the `NamingEnumeration` properly. Never treat a mapper result missing an attribute as proof it was deleted if ACLs could hide that attribute.

### 13.3. Failure Injection Matrix

| Case | How to Set Up the Test Condition | Expected Outcome |
| --- | --- | --- |
| Modify three attributes succeeds | Schema/ACL-compliant data | All three change; other fields untouched |
| Second Modify item invalid | Remove a nonexistent value | No partial change from the request |
| MUST violation | Attempt to remove `sn` of `person` | Request rejected; entry remains schema-valid |
| Missing permission on one attribute | Editor with restricted ACL | Entire Modify request rejected |
| Two independent Modifies, second fails | Send two separate calls | First request may already have committed |
| Delete childless entry | Valid test DN, Delete ACL allowed | Target entry deleted |
| Delete OU with children | Parent holds child entries | Usually rejected with code 66 |
| Delete multiple children, mid-way failure | Test list of multiple DNs | Workflow requires checkpointing and reconciliation |
| Lost response after Modify | Network fault injection | UNKNOWN outcome, no blind retry |
| Lost response after Delete | Network fault injection | Re-read and verify ownership |
| Concurrent updates | Two clients read then edit | Handle lost updates per policy |
| LDAP + SQL, SQL fails after LDAP success | Simulate SQL failure | Journal retains SQL pending; never claim everything "rolled back" |
| Reader attempts modify/delete | Use read-only account | Server rejects; never auto-escalate privileges |
| Broken TLS | Invalid cert/hostname | Connection fails safely |

Use unique per-test DNs and never touch real accounts. When testing deletions, delete only entries **created and owned by the test**. Distinguish explicit server errors from failures where it is uncertain whether the request reached the server.

## 14. Configuring ContextSource, TLS, and Least Privilege

A Spring Java Config example loading settings from the environment:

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
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

~~~yaml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`app.ldap.*` are illustrative custom application properties. If using Spring Boot auto-configuration, matching `spring.ldap.*` properties exist; avoid creating duplicate beans without controlling which one gets injected.

### 14.1. Write and Delete Permissions

Reader accounts only need lookup/search access; editor/provisioner accounts should only modify or delete entries within approved OUs. Using an admin account for everything magnifies the blast radius of programming mistakes.

`ContextSource.getReadWriteContext()` does not grant permissions by itself. **ACLs are enforced by the LDAP server.** In particular, deleting users and editing groups in separate OUs may require different permissions; the answer should not simply be "grant admin rights", but designing per-step workflows and scoped ACLs.

### 14.2. TLS, Pooling, and Connection State

- Use **LDAPS** with certificate-chain/hostname verification or **StartTLS** genuinely activated before simple bind.
- An `ldap://` URL does not enable StartTLS automatically; never send credentials over unencrypted connections.
- Load bind passwords from a secret manager or environment variables; never hardcode or log them.
- Pooling can improve performance, but **never** creates atomicity or replaces ACLs.
- With multiple bind identities or StartTLS, verify pool compatibility, context return behavior, and ensure identities are never mixed across reuses.
- When acquiring a `DirContext` directly, close it properly; `LdapTemplate` normally manages context lifecycles for template operations.

An operation that succeeded on the server whose response was lost due to a pool/socket failure must be treated as **UNKNOWN**, never assumed definitively failed.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Three separate Modify calls for one logical atomic update | Can commit partially | Combine into one `ModificationItem[]` |
| REPLACE an entire multi-valued attribute from partial form input | Loses unseen values | ADD/REMOVE specific values or enforce version control |
| Catch every exception and return success | Hides ACL/schema/network errors | Classify outcomes and use UNKNOWN state |
| Immediately retry ADD/REMOVE/DELETE after timeout | Causes duplicates or misleading errors | Readback and reconcile before retrying |
| Rely on SQL `@Transactional` expecting LDAP rollback | No automatic distributed transaction | Explicit journal/saga/compensation |
| Delete LDAP entry first while ignoring groups and dependent systems | Orphaned references or state drift | Checkpointed deprovision workflow |
| Delete a subtree in an untracked loop | Partial deletion on mid-way error | Inventory and persist progress per entry |
| "Roll back" Delete by re-Adding all attributes | Fails to restore UUID/password/metadata reliably | Policy-driven backup/restore, staged delete |
| Log full entries or raw diagnostic dumps | Leaks personal data, DNs, and secrets | Redaction, minimal logging, controlled audit |
| Claim readback from a replica proves latest commit | Subject to replication lag | Choose appropriate endpoint and consistency model |

## 16. Guided Practice Exercise

**Scenario:** A Spring LDAP application needs to update the profile of `uid=training-01` and later execute a deprovisioning request involving groups, while never reporting "success" when steps remain unresolved.

1. **Prepare a test directory** containing `training-01` with `mail`, two `description` values, and one `telephoneNumber` value; connect over LDAPS with verified certificates.
2. **Practice single Modify:** build three `ModificationItem` entries (REPLACE/ADD/REMOVE) and submit them in **one** `ldapTemplate.modifyAttributes(dn, changes)` call.
3. **Read back:** compare the full value sets without relying on order. Verify unrelated attributes remained untouched.
4. **Trigger an intentional error:** request REMOVING a nonexistent `description` value; observe the server rejection and verify `mail` did not change either.
5. **Compare against three requests:** send the three edits as three separate Modifies and make the last request fail. Analyze why the first two requests already committed.
6. **Test schema/ACL:** attempt removing required `sn` and use a reader identity to run Modify; explain the error categories.
7. **Test Delete:** delete a dedicated test-created entry; attempt deleting an OU that still contains child entries in the test environment and record the error.
8. **Design the workflow:** write out phases VALIDATED, DISABLED, GROUPS_UPDATED, DELETED, SYNCED, COMPLETE, and UNKNOWN; explain entry/exit criteria for each phase.
9. **Simulate timeout:** analyze state when the server may have received the request but the client lost the response. Write a readback and bounded-retry plan.
10. **Evaluate concurrent updates:** two clients edit phone numbers simultaneously; compare full-set REPLACE with value-specific ADD.
11. **Check system boundaries:** simulate an SQL failure after LDAP Delete succeeded; verify the journal keeps the SQL step pending without claiming LDAP rolled back.
12. **Clean up test data** within granted permissions, deleting only entries created by the test; protect secrets and never log full personal details.

### Self-Check Questions

1. Why is a single `ModificationItem[]` with three elements different from three `modifyAttributes` calls?
2. What does LDAP Modify atomicity protect against, and what does it not protect against?
3. Why can `REPLACE_ATTRIBUTE` on a multi-valued attribute lose data even though the request is atomic?
4. Does a standard LDAP Delete atomically delete an entire subtree?
5. Why can deleting a user and skipping group membership updates leave inconsistent state?
6. If a Modify request is explicitly rejected by the server, are earlier items from **that same request** allowed to stay applied?
7. On a timeout after sending Delete, why must you never claim the server has not deleted the entry?
8. Why can retrying `ADD_ATTRIBUTE` return a duplicate error after the first response was lost?
9. What issue can occur when reading back from a different replica?
10. When do you need Assertion Control or a concurrent-condition strategy?
11. How do sagas/compensation differ from ACID rollback?
12. Why does re-Adding a recently deleted entry not always restore the exact original state?
13. Does a SQL database `@Transactional` cover the LDAP server without explicitly integrated transaction infrastructure?
14. Why does an editor account still need least-privilege permissions even with strong input validation?
15. Which test proves multiple modifications in **one** Modify request do not commit partially?

## 17. Summary

To ensure **failed Modify/Delete operations do not leave half-completed state**, first understand the guarantee boundaries: **LDAP Modify is atomic for the list of changes on a single entry within one request; standard LDAP Delete acts on a single entry**. Multiple requests, multiple entries, and multiple systems **do not automatically share a transaction**. Spring LDAP makes grouping changes easy via `LdapTemplate.modifyAttributes(dn, ModificationItem[])` or `DirContextAdapter`, yet it does not prevent lost updates or turn multi-step deletion into an atomic operation.

For complex workflows, design **durable checkpoints, idempotency, UNKNOWN outcome detection, reconciliation, least-privilege access, and business-level compensation**. In particular, when a response is lost after sending a request, never retry blindly. Verifying TLS, ACL/schema rules, group reference behavior, and real execution outcomes through integration tests keeps LDAP data and dependent systems consistent, secure, and recoverable when failures occur.
