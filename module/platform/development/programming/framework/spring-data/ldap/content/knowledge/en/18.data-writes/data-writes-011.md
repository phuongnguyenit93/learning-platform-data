# Verifying Idempotency and State Semantics on Write Failures

In **Spring Data LDAP**, write operations are typically invoked via an ODM repository or `LdapTemplate`. Examples include creating users, updating emails, adding memberships, deleting entries, or renaming DNs. Production applications must handle a difficult scenario: the client sent a request to the LDAP server, yet received no response.

A timeout or connection reset **does not prove the operation was not executed**. The server may have committed the data successfully while the response was lost on the return path. If the client blindly resends the request, data may be written twice, counters incremented twice, an entry deleted erroneously, or a rename operation left in an ambiguous state.

This lesson focuses on three questions:

1. If the same LDAP operation is resent, does the directory state remain unchanged or change further?
2. When a request fails, how do you distinguish "not executed", "rejected", and "executed with lost response"?
3. How do you design retries, reconciliation, compensating transactions, and failure testing safely?

After this lesson, you will be able to:

- Distinguish idempotent operations from non-idempotent operations.
- Understand single-operation atomicity in LDAP and boundaries across multiple operations.
- Evaluate Add, Modify, Delete, ModifyDN, and Spring LDAP operations.
- Handle unknown state after timeouts or dropped connections.
- Design idempotency keys, operation markers, and reconciliation.
- Use Assertion Control for conditional updates when supported by the server.
- Understand the limits of `@Transactional` and compensating transactions in Spring LDAP.
- Write integration tests simulating a lost response after the server has written.

## 1. The Problem: The Server May Have Written Even When the Client Reports an Error

Suppose an API receives a request to change an employee's email:

```text
Client                  Application                  LDAP server
  |                         |                              |
  | PUT /people/lan/email   |                              |
  |------------------------>|                              |
  |                         | Modify email                 |
  |                         |----------------------------->|
  |                         |                              |
  |                         |                   Write succeeded
  |                         |                              |
  |                         |<-----------------------------|
  |                         |       ModifyResponse success |
  |                         X                              |
  |                   Connection dropped                   |
  |                                                        |
  |  Client receives no response                           |
  |<-------------------------------------------------------|
  |                                                        |
  | Retry request?                                         |
  |                                                        |
```

The server updated the email, yet the application does not know it because the response never reached the caller. If the application returns 504 and the client retries, the same request may execute again.

This is a classic distributed-systems reality: **whether an operation occurred and whether the client received the response are two separate events**.

### 1.1. Four states to distinguish

| State | What Is Known | Action |
| --- | --- | --- |
| Not sent | Failure occurred before the request was sent to LDAP | Safe to retry if input remains valid |
| Explicitly rejected | LDAP returned a response with an error result code | Handle per error code; do not retry data/permission errors |
| Explicitly succeeded | LDAP returned a success response | Record that the operation was applied |
| Unknown | Request may have reached the server while client missed the response | Reconcile directory state before retrying |

Never collapse every exception into "LDAP failed". In particular, `CommunicationException` or a timeout can happen before, during, or after the server processes the request. The exception class alone is usually insufficient to tell whether the operation took effect.

### 1.2. HTTP timeouts do not reliably cancel LDAP operations

When a gateway or HTTP client hits its deadline:

- The client may stop waiting.
- The application may observe HTTP connection closure.
- The already-sent LDAP operation may still be executing on the server.
- The application thread may detect the timeout only after the operation finishes or the connection drops.

Therefore, never infer that HTTP 504 means LDAP did not alter data. Provide an operation ID or status-lookup mechanism so callers know how to proceed.

### 1.3. Exactly-once does not come automatically from retries

Retries merely resend requests. They do not guarantee an operation is applied once.

| Mechanism | Guarantee |
| --- | --- |
| Send once | Avoids duplicate retries, yet may miss the operation if the request never reached the server |
| Infinite retries | Increases likelihood of eventual processing, yet may repeat side effects |
| Bounded retries | Controls load and duration; still requires reconciliation |
| Idempotency key + state store | Recognizes repeated calls for the same operation if the system records keys properly |
| Conditional update / assertion | Prevents updates if current state no longer meets the condition |

No idempotency key takes effect automatically inside LDAP. The application must store the key or embed it in directory data under a verifiable design.

## 2. Atomicity of LDAP Operations

LDAP does not provide default multi-entry transactions, yet each individual update operation under RFC 4511 is atomic at the operation scope.

### 2.1. One `ModifyRequest` with multiple changes is still one operation

An LDAP `ModifyRequest` can contain multiple changes:

```text
ModifyRequest
  object: uid=lan,ou=people,dc=example,dc=org
  changes:
    1. REPLACE mail = lan.new@example.org
    2. REPLACE telephoneNumber = +84-28-5555-0101
    3. ADD description = profile-reviewed
```

Under RFC 4511, the server must apply the entire change list in the submitted order as **one atomic operation**:

- If `ModifyResponse` returns an error, the client can expect none of the changes in that request were applied.
- If `ModifyResponse` returns success, all changes were applied.
- If the client receives no `ModifyResponse`, the client cannot determine whether the changes were applied.

This atomicity applies only to **one `ModifyRequest` on one entry**. Two separate `ModifyRequest`s or modifications across two entries do not automatically form a transaction.

### 2.2. Multiple operations are not atomic together

Example workflow creating an employee and adding them to a group:

```text
1. Add uid=lan,ou=people,...
2. Modify cn=engineering,ou=groups,...
   ADD member: uid=lan,ou=people,...
```

If step 1 succeeds and step 2 fails, the employee entry exists while the membership has not been added. LDAP does not automatically roll back step 1.

The application needs to:

- Record each step and its status.
- Resume the missing step when appropriate.
- Or perform a compensating action if business rules allow.
- Provide reconciliation to detect half-completed states after crashes/restarts.

### 2.3. Comparing atomicity scopes

| Scope | Atomic by Default? | Notes |
| --- | --- | --- |
| One `AddRequest` | Yes, for entry creation | Entry is created or operation fails |
| One `ModifyRequest` with multiple `ModificationItem`s | Yes | Entire change list is one operation |
| One `DeleteRequest` | Yes | Deletes one leaf entry |
| One `ModifyDNRequest` | Yes | Renames/moves entry in one operation |
| Two consecutive `ModifyRequest`s | No | First operation may succeed while second fails |
| Add entry then add membership on another entry | No | Requires workflow or transaction extension |
| Multiple operations in Spring compensating transaction | Client-side compensation mechanism | Not a true server-side transaction |

## 3. Idempotency: Resending Without Creating Further Business Changes

An operation is **idempotent** if executing it once or multiple times under the same input conditions yields the same final state.

Example:

```text
Set mail = lan@example.org

Attempt 1: mail -> lan@example.org
Attempt 2: mail -> lan@example.org
Attempt 3: mail -> lan@example.org

Final state remains:
mail = lan@example.org
```

Conversely:

```text
Increment loginCount by 1

Attempt 1: 10 -> 11
Attempt 2: 11 -> 12
Attempt 3: 12 -> 13
```

Resending the same request mutated state multiple times.

### 3.1. Idempotent does not mean identical responses

A repeated request can receive a different result code:

- First Delete returns `success`.
- Second Delete returns `noSuchObject` because the entry was already deleted.

The desired state ("entry no longer exists") still holds. Therefore, distinguish:

- **Idempotent state:** final directory state does not change upon repetition.
- **Idempotent response:** every invocation returns the same response.

LDAP does not natively provide idempotent responses for all operations. The application can design idempotent states and reconciliation rules to return consistent business outcomes.

### 3.2. Idempotency must account for secondary side effects

A Replace with the same value may preserve business attribute values, yet the server may still update operational attributes like `modifyTimestamp` or record audit events. Therefore, clarify what level of idempotency you are evaluating:

- Business attribute state.
- Entire entry including operational attributes.
- Event/audit side effects.
- Response returned to the caller.

Do not claim "zero side effects whatsoever" merely because the primary field value did not change.

## 4. Retry Semantics by Operation

LDAP operations do not share the same properties. This table helps characterize behavior before building retries.

| Operation | Resending After First Attempt Might Have Succeeded | Assessment |
| --- | --- | --- |
| Add entry | Usually receives `entryAlreadyExists` | Not response-idempotent; check entry and operation identity |
| Modify REPLACE fixed value | Sets attribute to the same target value | Usually idempotent in business state |
| Modify ADD value | May receive `attributeOrValueExists` | Do not retry blindly |
| Modify DELETE value | May receive `noSuchAttribute` if value was already removed | Re-read and verify state |
| Modify REPLACE attribute with empty set | Removes attribute if present; no-op if absent | Generally state-idempotent |
| Modify-Increment | Each send increments again | Non-idempotent |
| Delete entry | Subsequent attempt may receive `noSuchObject` | Can be state-idempotent ("absent") if exact entry verified |
| ModifyDN / rename | Old DN may be gone, new DN may already exist | Check both old DN and new DN |
| Compare / Search / Lookup | Does not mutate directory | Generally safe to re-read, though results may reflect concurrent updates |

Exact result codes and exceptions depend on server/provider. Test against your actual directory product.

## 5. Add: Do Not Treat `entryAlreadyExists` as Immediate Success

LDAP Add succeeds only if the target DN does not yet exist. If the first request created the entry while the response was lost, a retry may return `entryAlreadyExists (68)`.

### 5.1. Duplicate Add scenario

```text
Add uid=lan
     |
     v
Server creates entry successfully
     |
     v
Response is lost
     |
     v
Client retries Add uid=lan
     |
     v
entryAlreadyExists
```

Never treat every `entryAlreadyExists` as success. Another request might have created an entry at the same DN with different content.

### 5.2. Using stable DNs and operation markers

If the schema permits, embed a request ID in the entry inside the `AddRequest`:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
applicationOperationId: req-2026-000184
```

When retrying and receiving `entryAlreadyExists`:

1. Look up the target DN.
2. Read `applicationOperationId`.
3. If the marker matches the request ID and key data matches, conclude the prior Add was applied.
4. If the marker or data differs, return a conflict for handling.
5. If no marker exists, you cannot prove the prior request created the existing entry; apply dedicated business rules.

The marker attribute must be allowed by the directory schema, have proper ACLs, and be retained long enough to handle delayed retries. If custom attributes cannot be added, use a durable application-level operation ledger with reconciliation, since the ledger and LDAP do not share a default transaction.

### 5.3. Do not compare DNs alone

A DN only identifies entry location. An existing DN does not prove the entry's contents came from the current request.

For example, two requests both create:

```text
uid=lan,ou=people,dc=example,dc=org
```

Request A intends mail `lan@example.org`; request B intends mail `lan.contractor@example.org`. When A receives `entryAlreadyExists`, it cannot assume A succeeded merely because the DN exists.

Compare the operation ID, business key, version, and critical attributes.

## 6. Modify: Distinguishing ADD, DELETE, and REPLACE

An LDAP `ModifyRequest` holds a list of modifications. Standard change types are:

- `ADD_ATTRIBUTE`: adds values to an attribute.
- `REMOVE_ATTRIBUTE`: removes specific values or the entire attribute.
- `REPLACE_ATTRIBUTE`: replaces all existing values with a new value set.

### 6.1. REPLACE with a target value usually fits retries well

Example:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem replaceMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "lan@example.org"));

ldapTemplate.modifyAttributes(
        "uid=lan,ou=people",
        new ModificationItem[] {replaceMail});
```

Resending the same REPLACE sets `mail` to the same value. This usually works well when APIs express requests as **desired state**:

```text
Set mail to lan@example.org
```

rather than additive commands:

```text
Add a new email
```

However, replacing an entire multi-valued attribute can overwrite a value just added by another client. To avoid lost updates, use version/assertion controls or explicit synchronization rules.

### 6.2. ADD of the same value can fail on retry

Example:

```java
ModificationItem addDescription = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("description", "profile-reviewed"));
```

If the first attempt added the value, the second may receive `attributeOrValueExists (20)`. That is not necessarily a fatal data error, yet the application must re-read to confirm the value exists with the expected operation identity.

If business logic only means "ensure this value exists", design around desired state: read current values, send Add only if absent, or use assertion controls for concurrency. Separate read-then-Add has a race condition if multiple clients run concurrently.

### 6.3. DELETE of a value can report `noSuchAttribute` on repeat

Example:

```java
ModificationItem removeDescription = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("description", "profile-reviewed"));
```

If the first attempt removed the value, the next attempt may receive `noSuchAttribute (16)`. If the business goal is "value no longer exists", the current state may already satisfy it. However, if the entry does not exist or the caller lacks read access, never infer the prior operation succeeded.

### 6.4. Replace with an empty set

RFC 4511 specifies that Replace with no values deletes the entire attribute if present, and is ignored if absent. This is useful for asserting "attribute has no values", though it must be distinguished from deleting one specific value from a multi-valued attribute.

### 6.5. Increment is unsafe to retry

Some directories support LDAP Modify-Increment per RFC 4525:

```text
loginCount: 10

INCREMENT loginCount by 1
    -> 11

Retry same operation
    -> 12
```

Modify-Increment is an extension, not supported by every server. Supporting servers advertise feature OID `1.3.6.1.1.14` in the root DSE. Even though the operation executes atomically, resending the same increment adds again. Use an operation ID, assertion, or another design when "increment once per request" is required.

### 6.6. One `ModifyRequest` containing multiple changes

If one request updates `mail`, `telephoneNumber`, and `description` on the same entry, send them in a single `ModifyRequest` when they represent one business change:

```java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "lan@example.org")),
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", "+84-28-5555-0101")),
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", "profile-reviewed"))
};

ldapTemplate.modifyAttributes(
        "uid=lan,ou=people",
        changes);
```

The server applies this list atomically. If the response returns an error, none of the changes are applied; if the response is lost, reconcile the entire state.

## 7. Delete: An Absent Entry May Be the Desired State

LDAP Delete removes a leaf entry. If the first request succeeded while the response was lost, a retry may receive `noSuchObject (32)` because the DN no longer exists.

If the API expresses desired state:

```text
Ensure uid=lan no longer exists
```

then an absent DN may satisfy the request. Still verify:

- Does the DN identify the exact target entry?
- Was the entry moved to another DN?
- Does the caller have permission to read state?
- Are you reading from a node/replica with up-to-date data?
- Is there a tombstone or audit marker confirming the deletion reason?

If the API expresses a command:

```text
Delete the exact entry owned by this request
```

then merely observing the DN absent is insufficient to prove the current request deleted it. An administrator or another request may have deleted it earlier.

### 7.1. Delete does not always remove a subtree

Standard LDAP Delete removes only a leaf entry. If the entry has subordinates, the server rejects it. A recursive delete helper in Spring LDAP performs multiple delete operations in order rather than a single `DeleteRequest`. On a mid-way error, part of the subtree may already be deleted.

For recursive deletes:

- Record the DN list or checkpoints.
- Define deletion order.
- Have recovery/reconciliation policies.
- Never assume the entire subtree is deleted atomically.

## 8. Rename / ModifyDN: Check Both the Old DN and the New DN

A `ModifyDN` operation can rename an RDN, move an entry to a new parent, or both. If the request succeeded while the response was lost, retrying with the old DN reports entry not found.

Example:

```text
OLD:
uid=lan,ou=people,dc=example,dc=org

NEW:
uid=lan,ou=former-employees,dc=example,dc=org
```

After a timeout:

1. Look up the old DN.
2. Look up the new DN.
3. If the old DN is gone and the new DN exists, verify `entryUUID`/business ID/operation marker.
4. If the new DN holds the exact moved entry, record the rename as applied.
5. If the new DN belongs to a different entry, report a conflict.
6. If both exist, investigate whether a separate copy/entry was created; never auto-delete.

### 8.1. Notes on `LdapTemplate` and ODM update

Spring LDAP provides these APIs:

- `LdapTemplate.rename(oldDn, newDn)` to move an entry.
- `LdapTemplate.update(entity)` to update an ODM entity.
- `LdapTemplate.modifyAttributes(dn, changes)` to send explicit modifications.

Per the ODM API, when an entity's DN changes, `update` may be performed via an unbind followed by a bind at the new DN. That is a multi-operation sequence, not a single `ModifyDNRequest`. When the requirement is strictly rename/move, consider `rename(...)` to express the exact LDAP operation and evaluate retries under `ModifyDN` semantics.

## 9. Handling Unknown State After Failure

When the client receives no response, persist `UNKNOWN` instead of immediately marking `FAILED`.

### 9.1. State machine for a write request

```text
RECEIVED
   |
   v
IN_PROGRESS
   |
   +------ LDAP success response ------> APPLIED
   |
   +------ LDAP error response --------> REJECTED
   |
   +------ Timeout / connection lost --> UNKNOWN
                                            |
                                            v
                                       RECONCILING
                                         /   |    \
                                        /    |     \
                                  Applied  Not     Conflict
                                           applied
                                    |       |        |
                                    v       v        v
                                 APPLIED  RETRYABLE  MANUAL_REVIEW
                                            |
                                            v
                                         IN_PROGRESS
```

A state machine keeps the API, background jobs, and operations teams aligned on where a request stands.

### 9.2. Reconciliation procedure

When state is `UNKNOWN`:

1. Keep the original operation ID and idempotency key intact.
2. Read the entry from an authoritative directory endpoint if possible.
3. Verify DN, business identifier, version, and operation marker.
4. Compare current state against the request's desired state.
5. If already in the target state and the marker confirms the same operation, mark `APPLIED`.
6. If still in the old state and proven unapplied, retry per policy.
7. If state was altered by another operation, record `CONFLICT` or `MANUAL_REVIEW`.
8. If the directory remains unreadable, keep `UNKNOWN` and continue per deadline/job policy.

Never read from a replica with replication lag and conclude the operation was not applied. Read-after-write reconciliation requires an endpoint with appropriate consistency.

### 9.3. Do not treat every error as retryable

| Error | Typical Conclusion | Handling |
| --- | --- | --- |
| Invalid DN / filter | Invalid input | `REJECTED`; fix request |
| Invalid credentials | Misconfiguration / bad bind | `REJECTED` or dependency configuration incident |
| Insufficient access rights | ACL denies | `REJECTED`; fix permissions if appropriate |
| Schema violation | Invalid attribute/`objectClass` | `REJECTED`; fix mapping/schema |
| Entry already exists | DN already exists | Re-read and check operation identity |
| No such object | DN does not exist | Read state and distinguish deleted vs. moved |
| `CommunicationException` | Connection may drop at any point | `UNKNOWN` if request may have been sent |
| Read timeout | Server may have processed while response missed | `UNKNOWN` |
| Pool acquire timeout before sending | Failed to borrow context; operation not invoked | Safe to retry once pool recovers |
| Assertion failed | Version/state condition no longer holds | Re-read; do not retry with the stale assertion |

Spring LDAP exception translation can wrap JNDI exceptions in Spring's `DataAccessException`. Inspect the cause chain and LDAP result code; never classify solely by message string.

## 10. Idempotency Keys and Operation Ledger

An API can accept an idempotency key to identify the same logical request across retries:

```http
PUT /api/people/lan/email
Idempotency-Key: 7e90e2d4-9a35-4f7d-a4a2-9b1a4b8c10d1
Content-Type: application/json

{
  "email": "lan@example.org"
}
```

The application persists the key together with:

- Owning principal/tenant of the request.
- Operation type.
- Target DN or business identifier.
- Hash of the canonicalized payload.
- Operation status.
- Received and updated timestamps.
- Confirmed result if available.

### 10.1. Same key, same payload

If a second request arrives with the same key and same payload:

- If already `APPLIED`, return the stored result.
- If `IN_PROGRESS`, return in-progress status or allow the caller to poll.
- If `UNKNOWN`, trigger reconciliation or return unknown status.
- Never issue a new LDAP operation merely because the caller resent the HTTP request.

### 10.2. Same key, different payload

If the key was already used for a different payload:

- Return conflict.
- Do not write to LDAP.
- Write a safe audit log entry.

Allowing the same key to be reused with a different payload destroys the idempotency key's ability to identify a single logical operation.

### 10.3. Ledger and LDAP do not share a transaction

Example:

1. Write `IN_PROGRESS` to ledger.
2. LDAP Add succeeds.
3. Application crashes before writing `APPLIED` to ledger.

Upon restart, the ledger still reads `IN_PROGRESS` while the entry already exists. Reconciliation must read the directory and verify the operation marker/state before deciding.

The reverse can also happen: the ledger is written, yet LDAP never received the request. Thus the operation ledger must support `UNKNOWN` state and a reconciliation process.

### 10.4. Marker inside the same `ModifyRequest`

If the schema permits an attribute holding an operation ID, you can combine the marker and business change in the same `ModifyRequest`:

```text
Single ModifyRequest on the same entry:
  ADD applicationOperationId = req-184
  REPLACE mail = lan@example.org
  REPLACE version = 8
```

Changes in a `ModifyRequest` form one atomic operation. On retry, if the marker already exists, adding the marker fails with `attributeOrValueExists`; because `ModifyRequest` is atomic, other changes in the retry request are also not applied. Then read the entry to verify the marker and desired state.

This solution has prerequisites:

- Schema must permit the marker attribute with suitable cardinality.
- ACLs must allow the application to write/read the marker.
- Retention policies must prevent unbounded marker accumulation on entries.
- Markers must bind unambiguously to target and operation type.
- Multi-entry operations still require a separate ledger/workflow.

## 11. Conditional Writes with LDAP Assertion Control

When multiple clients edit the same entry, two-step read-then-write easily hits race conditions:

```text
Client A reads version=7
Client B reads version=7

Client A writes mail=A, version=8
Client B writes mail=B, version=8

A's update may be overwritten by B
```

LDAP Assertion Control per RFC 4528 attaches a condition to an update operation. The server evaluates the condition and executes the update as **one atomic action**. If the condition fails, the operation is not executed.

### 11.1. Using a version attribute

Suppose the entry has:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan.old@example.org
appVersion: 7
```

The client wants to update:

```text
Assertion filter: (appVersion=7)
Modify:
  REPLACE mail = lan@example.org
  REPLACE appVersion = 8
```

If version is still 7, the server applies the update. If another client already changed version to 8, the assertion fails and the update is rejected. The client must re-read and resolve the conflict.

### 11.2. Assertion Control OID

| Property | Value |
| --- | --- |
| RFC | RFC 4528 |
| Control OID | `1.3.6.1.1.12` |
| Payload | BER-encoded LDAP filter |
| Effect | Executes operation only if the filter/assertion matches the target entry |
| Scope | Can be attached to Add, Delete, Modify, ModifyDN, and Search per RFC |

Supporting servers advertise this OID in the root DSE `supportedControl` attribute. Clients must check server capabilities and set appropriate criticality; if the control is mandatory, never allow the server to silently ignore it.

### 11.3. `assertionFailed` is not a transient error

If an assertion fails:

- Never resend the same stale assertion indefinitely.
- Re-read the entry.
- Compare current version and data.
- Recompute desired state if business rules permit.
- If conflicting changes occurred, return a conflict for the caller to decide.

Assertion Control solves race conditions and lost updates. It does not create idempotency keys, does not replace post-lost-response reconciliation, and does not combine multiple entries into a transaction.

### 11.4. Do not substitute Compare followed by separate Modify

The following flow is unsafe with concurrent writers:

```text
Compare appVersion = 7
      |
      v
Modify mail, appVersion = 8
```

Another client can change the entry between Compare and Modify. Assertion Control attaches the condition directly to the update operation, eliminating that gap.

## 12. Transactions and Rollback in Spring LDAP

Developers coming from relational databases often expect `@Transactional` on a service method to commit/roll back all LDAP operations on the server like a database transaction.

Understand the exact behavior:

- Standard LDAP provides no default multi-operation transaction.
- A single operation like Modify has its own per-operation atomicity.
- Spring LDAP provides **client-side compensating transactions** via `ContextSourceTransactionManager`.
- RFC 5805 defines an LDAP transaction extension with Experimental status; never assume every server supports it.

### 12.1. `ContextSourceTransactionManager`

Spring LDAP provides:

```java
org.springframework.ldap.transaction.compensating.manager
    .ContextSourceTransactionManager
```

This transaction manager records state before write operations and generates compensating operations if the transaction rolls back.

Tracked operations include:

- bind
- unbind
- rebind
- rename
- modifyAttributes

Examples of compensation:

| Original Operation | Typical Compensating Action |
| --- | --- |
| bind entry | unbind newly created entry |
| rename | rename back to original DN |
| modifyAttributes | send inverse modifications to restore values |
| unbind | move entry to temporary DN; commit deletes permanently, rollback moves back |
| rebind | keep old entry at temporary DN; rollback restores old entry |

Some operations require temporary DNs and renaming strategies. Recursive subtree deletion may need a different temporary subtree strategy from the default.

### 12.2. This is not a server-side transaction

Spring LDAP compensating transactions have limitations:

- The LDAP server is unaware a transaction is in progress.
- No isolation exists; other clients can still edit entries while the transaction runs.
- If the connection drops, the transaction manager may be unable to roll back.
- Compensating operations themselves can fail or fail to restore full state.
- Recording prior state and compensating adds extra operations and overhead.

Therefore, never claim guaranteed rollback simply because a method has `@Transactional`.

### 12.3. Illustrative Java configuration

The example below uses Spring LDAP 4.1+ constructor APIs:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class LdapTransactionConfiguration {

    @Bean
    ContextSource ldapTransactionAwareContextSource(
            @Qualifier("ldapContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean
    LdapTemplate ldapTemplate(
            @Qualifier("ldapTransactionAwareContextSource")
            ContextSource transactionAwareSource) {
        return new LdapTemplate(transactionAwareSource);
    }

    @Bean
    PlatformTransactionManager ldapTransactionManager(
            @Qualifier("ldapContextSource") ContextSource target) {
        return new ContextSourceTransactionManager(target);
    }
}
```

The `ldapContextSource` bean is the underlying `ContextSource` configured with endpoint, base DN, and credentials. `LdapTemplate` must use `TransactionAwareContextSourceProxy`; the transaction manager receives the underlying `ContextSource`.

Service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

@Service
public class PersonProvisioningService {

    private final LdapTemplate ldapTemplate;

    public PersonProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void provisionPersonAndMembership(
            PersonEntry person,
            String groupDn) {

        ldapTemplate.create(person);
        addMemberToGroup(groupDn, person.getDn());
    }

    private void addMemberToGroup(String groupDn, Name personDn) {
        ModificationItem addMember = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", personDn.toString()));

        ldapTemplate.modifyAttributes(
                groupDn,
                new ModificationItem[] {addMember});
    }
}
```

This example shows placing the transaction boundary at the service layer. Membership addition must route write operations through the same `LdapTemplate` and transaction-aware `ContextSource`.

### 12.4. Do not confuse compensating transactions with exactly-once

The transaction manager can attempt to restore state when a method throws an exception while the client can still reach the server. Yet if the connection drops after the server applies an operation:

- The client may not know the operation ran.
- The transaction manager may be unable to send the compensating operation.
- The directory may retain partial or full changes.

After network errors, reconciliation and an operation ledger are still required.

### 12.5. RFC 5805 Transaction Extension

RFC 5805 describes LDAP Transactions with Start Transaction, Transaction Specification Control, and End Transaction. This RFC has **Experimental** status, not Internet Standards Track. Verify specific directory server support and client/library integration before relying on it.

Never assume `ContextSourceTransactionManager` uses RFC 5805 automatically. It is a client-side compensating mechanism.

### 12.6. Do not assume a shared transaction with JDBC

In Spring LDAP 4.0, legacy JDBC Transaction Integration was removed. A method annotated with `@Transactional` does not automatically turn LDAP and a relational database into a single XA transaction. For workflows updating both sources:

- Use an outbox / workflow state.
- Persist operation ID and per-resource status.
- Design retries and compensation.
- Reconcile after crashes.
- Never report completion before both sides are verified.

## 13. Spring Data LDAP Repositories vs. `LdapTemplate`: Choosing APIs by Semantics

ODM repositories are convenient for entity CRUD. Yet when fine-grained control over retries, assertion controls, or modification operations is required, `LdapTemplate` expresses semantics more clearly.

| API | Use When | Caveats |
| --- | --- | --- |
| Repository `save(...)` | Entity CRUD via repository abstraction | Do not assume every implementation is idempotent |
| `LdapTemplate.create(entity)` | Adding a new entry | DN must not already exist |
| `LdapTemplate.update(entity)` | Updating an ODM entity | If DN changes, ODM may perform unbind + bind |
| `LdapTemplate.delete(entity)` | Deleting an entry | Retries must verify DN and entry identity |
| `LdapTemplate.rename(oldDn, newDn)` | Moving / renaming a DN | Retries must inspect both old DN and new DN |
| `LdapTemplate.modifyAttributes(dn, items)` | Updating specific attributes | One `ModifyRequest` with atomic change list |
| `LdapTemplate.rebind(...)` | Replacing entry with a new entry | Often equivalent to unbind then bind; assess risk |

### 13.1. Prefer explicit attribute changes when retries are needed

Example updating one field:

```java
ModificationItem replaceMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", desiredEmail));

ldapTemplate.modifyAttributes(
        personDn,
        new ModificationItem[] {replaceMail});
```

The request's intent is clear: set `mail` to the target value. Compared to full-entry rebind, targeted modification reduces blast radius and simplifies reconciliation.

### 13.2. ODM update when the DN changes

Per the `LdapTemplate.update(Object)` API, if the DN computed from `@Id`/`@DnAttribute` fields differs from the current DN, the implementation may move the entry via unbind then bind. This is a multi-operation sequence with an intermediate state.

When a DN must change:

- Define the intended operation as rename/move.
- Consider `LdapTemplate.rename(...)`.
- Check schema/naming attributes.
- Maintain an operation ID or reconciliation across old/new DNs.
- Never retry a full-entity update without inspecting the live entry first.

## 14. Safe Retry Policy

A sound retry policy accounts for operation type, request deadline, idempotency, and error category.

### 14.1. Decision workflow

```text
LDAP write error received
       |
       v
Definitely not sent?
   | Yes                | No / unknown
   v                    v
Retry if deadline left  LDAP response received?
                            | Yes            | No
                            v                v
                       Error result code?  UNKNOWN
                         | Yes | No          |
                         v     v             v
                      REJECTED APPLIED   Reconcile state
                                             |
                                  +----------+----------+
                                  |          |          |
                               Applied   Unchanged   Conflict
                                  |          |          |
                                  v          v          v
                               APPLIED   Retry safe  Manual/
                                         if policy   conflict
                                         permits
```

### 14.2. Retry rules

- Retry only transient errors; never retry credential, ACL, schema, or input errors.
- Prefer desired-state updates such as Replace with a fixed value.
- For Add/Delete/Rename, reconcile DN and operation identity first.
- For Increment or cumulative operations, never retry without deduplication/conditional logic.
- Reuse the exact same idempotency key across all attempts of one logical request.
- Cap retry counts and total elapsed time against a deadline.
- Use exponential backoff with jitter for transient errors.
- Avoid stacking retries across multiple layers simultaneously.
- While state remains `UNKNOWN`, keep it unknown and continue reconciliation rather than reporting a false `FAILED`.

### 14.3. Do not retry business errors

| LDAP Result / Exception | Meaning | Action |
| --- | --- | --- |
| `entryAlreadyExists (68)` | DN already exists | Look up and verify marker/content |
| `noSuchObject (32)` | Target entry does not exist | Check whether deleted, moved, or wrong DN |
| `attributeOrValueExists (20)` | Value already exists | Re-read; verify desired state |
| `noSuchAttribute (16)` | Attribute/value does not exist | Re-read; do not blindly repeat Delete |
| `assertionFailed (122)` | Update condition no longer holds | Re-read version and handle conflict |
| `insufficientAccessRights (50)` | Insufficient permissions | Fix ACLs / service account |
| `invalidAttributeSyntax (21)` | Value violates syntax | Fix input data |
| `objectClassViolation (65)` | Entry violates schema | Fix `objectClass`/attributes |
| `unavailableCriticalExtension (12)` | Server does not support requested critical control | Check server capabilities |
| `CommunicationException` / timeout | Connection lost; outcome may be unknown | Reconcile before retrying |

Result codes are crucial diagnostics. Never treat every Spring exception as retryable simply because it is a runtime exception.

## 15. API Design When Write Outcome Is Unknown

If an operation can lose its response, the API should let callers inspect status.

### 15.1. Synchronous response examples

When LDAP returns success:

```json
{
  "operationId": "req-2026-000184",
  "status": "APPLIED",
  "resourceDn": "uid=lan,ou=people,dc=example,dc=org"
}
```

When timed out and not yet verified:

```json
{
  "operationId": "req-2026-000184",
  "status": "UNKNOWN",
  "message": "The directory write outcome is being reconciled."
}
```

Never return a generic "write failed, retry immediately" message when the state is unknown.

### 15.2. Status lookup endpoint

Example:

```http
GET /api/operations/req-2026-000184
```

Response:

```json
{
  "operationId": "req-2026-000184",
  "status": "RECONCILING",
  "createdAt": "2026-11-26T10:30:00Z",
  "updatedAt": "2026-11-26T10:30:02Z"
}
```

Callers can poll with reasonable backoff or receive callbacks/events depending on application architecture.

### 15.3. Recommended business states

| State | Meaning |
| --- | --- |
| `RECEIVED` | Request accepted and operation ID assigned |
| `IN_PROGRESS` | LDAP write currently executing |
| `APPLIED` | Directory verified in desired state |
| `REJECTED` | LDAP returned deterministic error or validation rejected |
| `UNKNOWN` | Unknown whether server applied the operation |
| `RECONCILING` | Re-reading directory to determine outcome |
| `RETRYABLE` | Verified unapplied and eligible for retry |
| `CONFLICT` | Entry changed in a manner incompatible with request |
| `COMPENSATED` | Compensating operation verified |
| `MANUAL_REVIEW` | Cannot be safely determined or recovered automatically |

Not every application needs every state, yet `UNKNOWN` must always be distinguished from `REJECTED`.

## 16. Observability and Auditing

To troubleshoot failed writes, log sufficient operational context without leaking sensitive data.

Do log:

- Operation ID / idempotency key.
- Logical directory and operation type.
- Normalized or redacted DN / reference ID.
- LDAP result code if available.
- Sanitized exception class/cause.
- Send timestamp, response timestamp, retry count.
- Pre/post reconciliation state.
- Version or operation marker used.
- Compensation outcome if triggered.

Do not log:

- Bind passwords or user credentials.
- Full entries/`Attributes` containing personal data.
- Raw filters containing sensitive data.
- Access tokens or secrets.

Useful metrics:

| Metric | Purpose |
| --- | --- |
| `ldap_write_total` by operation/result | Track write volume and outcomes |
| `ldap_write_unknown_total` | Detect writes with unknown outcomes |
| `ldap_reconciliation_total` by state | Track reconciliation backlog |
| `ldap_retry_total` | Detect retry storms |
| `ldap_compensation_failure_total` | Detect failed compensating rollbacks |
| `ldap_duplicate_request_total` | Measure duplicate idempotency-key requests |
| `ldap_assertion_failed_total` | Monitor concurrent update conflicts |

Never use DNs or idempotency keys as metric labels due to high cardinality. Use log/trace correlation instead of labels.

## 17. Testing Idempotency and Post-Send Failures

Unit tests can verify exception classification, yet cannot faithfully simulate a server writing and the response getting dropped. Integration tests require a real LDAP server and a proxy/fault injector capable of dropping responses.

### 17.1. Testing Add with lost response

1. Client sends Add.
2. LDAP server creates the entry.
3. Proxy drops the success response.
4. Application receives timeout/communication error.
5. Application transitions operation to `UNKNOWN`.
6. Reconciliation looks up DN and operation marker.
7. Verifies marker matches and marks `APPLIED`.
8. Does not create the entry a second time.

### 17.2. Testing Modify with lost response

Seed an entry with old email and version 7. Send Modify setting new email/version 8, then drop the response.

Expectations:

- Application does not mark `REJECTED`.
- Reconciliation reads new email/version 8.
- Operation is marked `APPLIED` if marker/version proves it came from this request.
- Retries do not overwrite a newer update.

### 17.3. Testing `ModifyRequest` atomicity

Send a `ModifyRequest` containing:

- A valid Replace on `mail`.
- An Add of a schema-violating or duplicate attribute/value.

When the server returns an error, verify none of the changes in the request took effect. Then simulate a dropped response and verify `UNKNOWN` handling.

### 17.4. Operation test matrix

| Test | Scenario | Expectation |
| --- | --- | --- |
| Duplicate Add | First Add succeeds, response dropped, retry | Look up and verify marker; never treat every `entryAlreadyExists` as success |
| Modify Replace | Repeat fixed-value Replace multiple times | Business state remains unchanged |
| Modify Add | Add same value twice | Handle `attributeOrValueExists` via reconciliation |
| Modify Delete | Delete same value twice | Verify value is absent |
| Modify Increment | Increment then drop response, retry | Never double-increment; use dedupe/conditional logic |
| Delete entry | Delete then drop response, retry | Verify DN absence and identity |
| Rename | Rename then drop response, retry | Check old DN, new DN, and entry identity |
| Concurrent version | Two clients both update version 7 | Only one version-7 assertion succeeds |
| Duplicate API request | Same idempotency key sent concurrently | Only one logical operation executes |
| Same key, different payload | Caller reuses key with wrong payload | Conflict; no LDAP write |
| Crash after LDAP success | Crash before writing `APPLIED` to ledger | Reconciliation recovers state |
| Compensation failure | Connection drops during rollback | `UNKNOWN`/`MANUAL_REVIEW`; never claim rollback succeeded |
| Multi-entry workflow | First entry succeeds, second entry fails | Resume/compensate per workflow state |

### 17.5. Testing on the real directory server

Controls and extensions are not uniformly supported. Verify:

- Assertion Control OID `1.3.6.1.1.12` in `supportedControl`.
- Modify-Increment feature OID `1.3.6.1.1.14` in `supportedFeatures` if used.
- RFC 5805 transaction extension if intended.
- Permissions to read markers/versions and write operation IDs.
- Replication and read-after-write behavior on a real topology.

Never assume a minimal test server supports every extension identically to the production directory.

## 18. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Timeout treated as failed operation | Confused lost response with server not applying | Set state to `UNKNOWN` and reconcile |
| Add retry gets `entryAlreadyExists` and returns success | Failed to verify whether the entry belongs to the prior request | Compare operation marker/business identity |
| Delete retry gets `noSuchObject` and returns success | Failed to verify DN/ownership | Verify desired state and identity |
| `ADD_ATTRIBUTE` retry gets duplicate value | Operation is not response-idempotent | Re-read attribute and marker |
| Increment retry increments twice | Increment is cumulative | Use operation ID/assertion or avoid blind retries |
| Rename retry reports source DN missing | First attempt already moved entry | Check both old DN and new DN |
| Two `ModifyRequest`s treated as one transaction | Confused single-request atomicity with multi-request | Use workflow/compensation or server extensions |
| `@Transactional` assumed to guarantee rollback | Confused compensating transaction with server transaction | Account for connection loss and lack of isolation |
| `LdapTemplate` update changes DN with unclear retry state | ODM may unbind then bind | Use explicit `rename` or reconciliation |
| Compare then Modify suffers lost update | Race between two separate requests | Attach Assertion Control to update |
| Ledger marked `APPLIED` before LDAP succeeds | Wrong state update order | Use `IN_PROGRESS`/`UNKNOWN` and reconcile |
| LDAP wrote but ledger was not updated | Crash between two resources | Reconcile from operation marker/state |
| Retries enabled at HTTP, service, and repository simultaneously | Multiple layers amplify requests | Choose one retry layer with a deadline |
| Reading stale replica and concluding not written | Replication lag | Read authoritative endpoint / proper consistency |
| Compensation fails yet reports rollback success | Failed to check compensating operation | Record `COMPENSATION_FAILED`/`MANUAL_REVIEW` |

## 19. Self-Practice Exercises

**Question 1.** The application sends Add, the server creates the entry, and the response is lost. A retry returns `entryAlreadyExists`. Can this immediately be treated as success?

*Hint:* No. Look up the entry and verify the operation marker or identity/contents.

**Question 2.** Why is replacing a fixed value usually safer than Increment when retrying?

*Hint:* Replace converges state to the target value; Increment adds again on every send.

**Question 3.** A `ModifyRequest` has three `ModificationItem`s. The server returns an error. Can the client expect one or two items to have been applied?

*Hint:* No. The change list within a `ModifyRequest` is one atomic operation.

**Question 4.** The client receives no `ModifyResponse`. Can it conclude all changes were applied?

*Hint:* No. When no response is received, the operation outcome is unknown.

**Question 5.** A Delete retry receives `noSuchObject`. When can the desired state be considered achieved?

*Hint:* Once you have verified the exact target DN/entry is genuinely absent and business policy accepts that state.

**Question 6.** Why is Compare followed by Modify insufficient against lost updates?

*Hint:* Another client can modify the entry between the two operations. Attach Assertion Control directly to Modify.

**Question 7.** Is Spring LDAP `ContextSourceTransactionManager` a server-side transaction?

*Hint:* No. It is a client-side compensating transaction with no isolation and cannot roll back if the connection drops.

**Question 8.** Why is an idempotency key in an HTTP header alone insufficient?

*Hint:* The LDAP server does not understand the key automatically. The application must store key/operation state or write a reconcilable marker.

**Question 9.** After LDAP writes successfully, the application crashes before writing `APPLIED` to the ledger. How do you recover?

*Hint:* Re-read the directory, inspect the marker/version/desired state, and then update the ledger.

**Question 10.** When ODM updates an entity whose DN changed, what must you watch out for?

*Hint:* Spring LDAP may execute unbind then bind. That is a multi-operation sequence; evaluate retries and consider `rename`.

## 20. Key Takeaways

- **A timeout does not prove a write failed.** If the request may have been sent while the response was lost, the state is `UNKNOWN`.
- LDAP guarantees atomicity per individual update operation; one `ModifyRequest` with multiple changes is applied as a single operation.
- Single-operation atomicity does not extend across multiple requests or multiple entries.
- Add retries may encounter `entryAlreadyExists`; verify operation identity and data.
- Fixed-value Modify Replace is generally safer for retries than value-level Add/Delete or Increment.
- Delete retries may encounter `noSuchObject`; verify the exact DN and desired state before concluding.
- Rename retries must check both the old DN and the new DN.
- RFC 4525 Modify-Increment is an extension; atomic per operation, yet non-idempotent on resend.
- Idempotency keys must be paired with an operation ledger or reconcilable marker; HTTP keys alone do not deduplicate LDAP.
- RFC 4528 Assertion Control enables atomic conditional updates and helps prevent lost updates.
- Spring LDAP's `ContextSourceTransactionManager` provides client-side compensating transactions, not strict server-side transactions.
- RFC 5805 LDAP Transactions is Experimental; verify server support before using it.
- On unknown failures, reconcile state before retrying; never falsely report `FAILED` or `APPLIED` without verification.
- Test dropped responses after server writes, duplicate requests, concurrent updates, compensation failures, and replication lag.

**Official references:**

- [RFC 4511 — LDAP: The Protocol, Sections 4.6–4.10](https://www.rfc-editor.org/rfc/rfc4511): semantics and atomicity of Modify, Add, Delete, ModifyDN, Compare; unknown state when `ModifyResponse` is not received.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): control OID `1.3.6.1.1.12`, atomic conditions for updates.
- [RFC 4525 — LDAP Modify-Increment Extension](https://www.rfc-editor.org/rfc/rfc4525): increment operation, feature OID, and combining with assertion/pre-read/post-read.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): LDAP transaction extension in Experimental status.
- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): `ContextSourceTransactionManager`, compensating operations, rollback limits, and transaction configuration.
- [Spring LDAP API — ContextSourceTransactionManager](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): constructor, `ContextSource`, and compensation mechanics.
- [Spring LDAP API — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): proxy holding `DirContext` in transaction and recording rollback operations.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `create`, `update`, `delete`, `rename`, `modifyAttributes`, and ODM behavior.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): `bind`, `rebind`, and `modifyAttributes`.
