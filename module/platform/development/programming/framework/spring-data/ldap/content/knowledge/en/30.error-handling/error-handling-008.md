# Timeout After Sending a Write Operation and Uncertain State

A Spring Data LDAP application sends a request to create a user, update attributes, delete an entry, or change a DN. The LDAP server may have applied the change, yet the connection drops before the client receives the response. The application observes a timeout and often wants to retry immediately. This is one of the most dangerous situations when writing data to a directory: **the client does not know whether the operation was applied or not**.

According to RFC 4511, when a transport connection closes, the server may abort an incomplete operation if possible, or complete the operation without sending a response. The client **must not assume an update operation succeeded or failed** merely because the connection closed. For LDAP Modify, the RFC also specifies that the list of modifications in a single ModifyRequest is applied atomically; if an error response is received, no modification is applied, and if success is received, all modifications were applied. However, when no response is received, the state remains indeterminate. [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html)

This lesson belongs to the **Error Handling** chapter of the `SPRING_DATA_LDAP` module. We will distinguish connection timeouts from response-read timeouts, model write states, reconcile after timeouts by operation type, design safe retries, use `LdapTemplate`/JNDI, handle concurrency, and test network failures.

> **Core principle:** a timeout after sending a write request does not prove the server rolled back. Mark the operation **UNKNOWN**, reconcile directory state using a stable identifier, and retry only after proving the next action is safe.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a client can lose the response after the LDAP server has already executed Add, Modify, Delete, or ModifyDN.
2. Distinguish `connect timeout`, `read timeout`, LDAP result codes, and HTTP request timeouts.
3. Distinguish the three outcomes `CONFIRMED_APPLIED`, `CONFIRMED_REJECTED`, and `UNKNOWN`.
4. Understand the atomicity of a single LDAP ModifyRequest and the limits of a workflow spanning multiple LDAP requests.
5. Choose specific reconciliation steps for Add, Modify, Delete, Rename/Move, and password changes.
6. Use DNs and immutable identifiers to verify entries after response loss.
7. Design idempotency keys, an operation journal, and a reconciliation workflow.
8. Understand when `replace` can be re-sent and why value-level `add`/`delete` are not always safe.
9. Use Assertion Control to protect conditional updates when supported by the server.
10. Configure JNDI connect/read timeouts and understand the limits of cancelling requests.
11. Avoid blind retries via `@Retryable` or HTTP clients.
12. Write integration tests simulating a proxy that forwards requests to LDAP but drops responses.

## 2. Scenario: Write Reached the Server, Response Was Lost

Suppose the application needs to create employee entry Lan:

~~~text
DN:
uid=lan,ou=people,dc=example,dc=org

Attributes:
objectClass = inetOrgPerson
uid         = lan
cn          = Nguyen Thi Lan
sn          = Nguyen
mail        = lan@example.org
~~~

The network flow might unfold as follows:

~~~mermaid
sequenceDiagram
    participant App as Spring application
    participant Net as Network / proxy
    participant LDAP as LDAP server
    App->>Net: AddRequest(uid=lan,...)
    Net->>LDAP: Forward AddRequest
    LDAP->>LDAP: Validate schema and write entry
    LDAP-->>Net: AddResponse(success)
    Note over Net: Response lost on the return path
    Net--xApp: No response received
    Note over App: Read timeout / CommunicationException
~~~

The application only observes a communication failure. There are at least two possibilities:

- **Possibility A:** the server has not executed the write, or the operation aborted before committing.
- **Possibility B:** the server committed the write, but the response was lost.

Another possibility is that the server is still processing the operation when the client's wait timer expires. Therefore, even an immediate re-read must be performed in a controlled way.

### What Goes Wrong When Retrying Immediately?

~~~text
Attempt 1: Add uid=lan
Server: entry created
Client: timeout, no response received

Attempt 2: Add uid=lan
Server: entry already exists
Client: receives entryAlreadyExists (68)
~~~

If the application treats the second attempt as a failure, the user may get an error message even though the entry was created. If the application uses `rebind` to "retry", an existing entry could be deleted and recreated with different data.

**A retry is not a rollback.** It is a new operation that may encounter an already-changed directory state.

## 3. State Model of a Write Operation

Do not represent a write solely as a boolean `success`/`failed`. Distinguish confirmed outcomes from unknown outcomes.

| State | Meaning | Next Action |
| --- | --- | --- |
| `PREPARED` | Intent recorded; LDAP request has not started sending. | Can dispatch per policy. |
| `DISPATCHING` | Application started sending the request; final response not yet saved. | If process crashes, treat as requiring reconciliation. |
| `CONFIRMED_APPLIED` | Received LDAP success response. | Record completion. |
| `CONFIRMED_REJECTED` | Received LDAP error response confirming the operation failed. | Handle business error or fix request. |
| `UNKNOWN` | Request may have been applied, but client has no confirming response. | Reconcile; do not retry blindly. |
| `RECONCILED_APPLIED` | Verified that the desired state is present. | Complete the operation per policy. |
| `RECONCILED_NOT_APPLIED` | Verified that the operation was not applied and is no longer in progress. | Can schedule a new retry. |
| `CONFLICT` | Actual state differs from both prior state and desired state. | Halt automation; resolve conflict. |

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> DISPATCHING
    DISPATCHING --> CONFIRMED_APPLIED: LDAP success response
    DISPATCHING --> CONFIRMED_REJECTED: LDAP error response
    DISPATCHING --> UNKNOWN: response lost / timeout
    UNKNOWN --> RECONCILED_APPLIED: desired state verified
    UNKNOWN --> RECONCILED_NOT_APPLIED: old state verified after operation settled
    UNKNOWN --> CONFLICT: unexpected state / identity mismatch
    RECONCILED_NOT_APPLIED --> PREPARED: explicit retry decision
    CONFIRMED_APPLIED --> [*]
    CONFIRMED_REJECTED --> [*]
    RECONCILED_APPLIED --> [*]
    CONFLICT --> [*]
~~~

`UNKNOWN` is not an error to ignore. It is a distinct business outcome that must be persisted so the system knows to reconcile it.

### Three Concepts Not to Equate

- **LDAP response success:** the server confirmed the operation succeeded.
- **Client timeout:** the client did not receive a response on time.
- **Operation failed:** there is evidence the operation was not applied.

A timeout only proves the client did not receive a response within the configured duration. It does not prove the operation failed.

## 4. Distinguishing Connect Timeout and Read Timeout

Two key timeouts of the JNDI LDAP provider:

| Setting | Timing | Meaning |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | When establishing a TCP connection to the LDAP endpoint | Caps how long to wait for connection setup. |
| `com.sun.jndi.ldap.read.timeout` | After the connection is established, while waiting for an LDAP response | Caps how long to wait for the server to respond to an operation. |

Oracle JNDI documents `read.timeout` in **milliseconds**. If the provider receives no LDAP response within that period, it aborts the client-side read. If unconfigured, the provider may wait until a response arrives or a TCP timeout occurs. [Oracle JNDI read timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html)

### 4.1. Connect Timeout

If the client fails to establish a connection to the server, the write request could not have been sent over that connection. This is typically a case where you can conclude the operation was not sent **on that failed connection attempt**.

However, consider the full architecture:

- `ContextSource` may have multiple LDAP URLs and try different endpoints.
- A request might already have been sent over an earlier connection in the workflow.
- The failure might occur during Bind rather than TCP connect.
- The client or a proxy might retry internally.

Only mark `NOT_SENT` when the application knows for certain the write request was never transmitted.

### 4.2. Read Timeout After Sending the Request

Once the TCP connection is active and the client awaits a response, the server may have received the request. If `read.timeout` expires, the client stops waiting; the operation may or may not have completed.

Example:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "2000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

This configures the JNDI environment for Spring Boot LDAP auto-configuration. If the application creates `LdapContextSource` manually via JavaConfig, ensure the environment properties are set on the actual bean in use. Do not assume `spring.ldap` settings apply automatically to a custom `ContextSource` that bypasses auto-configuration.

Depending on the JNDI provider and Spring LDAP's translation, timeouts can surface as `javax.naming.CommunicationException`/`org.springframework.ldap.CommunicationException` or another exception with a socket timeout root cause. Do not rely solely on the outer class name; preserve the cause chain, and unless you know for sure the server rejected the request, leave the operation in `UNKNOWN`.

### 4.3. Search Time Limit Is Not a Write Timeout

`LdapQueryBuilder.timeLimit(...)` and `SearchControls.setTimeLimit(...)` govern Search operations. They are not overall deadlines for Add, Modify, Delete, or ModifyDN.

`com.sun.jndi.ldap.read.timeout` is a JNDI provider response-read timeout, so it can affect many LDAP operation types, including writes. You still need to bound total workflow time at the application layer.

### 4.4. Timeouts Do Not Reliably Cancel Server-Side Operations

An expired HTTP request, an interrupted Java thread, or a cancelled future does not mean the LDAP server rolled back the write.

LDAP provides `AbandonRequest` for a client to ask the server to abandon an operation, but Abandon has no confirmation response; the client still has no proof the operation was not applied. Closing the transport also does not guarantee every server can stop an in-flight operation in time. [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html)

## 5. What Does an LDAP Response Tell You?

An LDAP operation normally produces a response carrying a result code. If the client receives the final response, it can classify the outcome according to the operation's semantics.

| Received Response | State That Can Be Recorded |
| --- | --- |
| `success (0)` | `CONFIRMED_APPLIED`. |
| `entryAlreadyExists (68)` on Add | `CONFIRMED_REJECTED` for this Add attempt; reconcile if this was a retry of an earlier operation. |
| `noSuchObject (32)` on Delete/Modify | `CONFIRMED_REJECTED` for the current request, per server response. |
| `insufficientAccessRights (50)` | `CONFIRMED_REJECTED` due to permissions. |
| `constraintViolation (19)` / `objectClassViolation (65)` | `CONFIRMED_REJECTED` due to data/schema/policy. |
| No final LDAP response received | `UNKNOWN` if the request may have been sent. |

For ModifyRequest, RFC 4511 Section 4.6 requires the list of modifications in **one request** to be applied atomically. If an error response is received, no modification is applied; if a success response is received, all of them were applied. If no response is received, the client cannot determine the state. [RFC 4511, Section 4.6](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.6)

### Result Codes Do Not Replace an Operation Journal

`LDAP messageID` only correlates requests and responses within a single LDAP session. It is not a durable application idempotency key and cannot be used to look up outcomes after a process or connection is lost.

The application needs its own `operationId` to track writes across requests, restarts, and reconciliation.

## 6. General Rules When Encountering UNKNOWN

When a timeout or communication error occurs after a write may have been sent:

1. Record state `UNKNOWN` together with `operationId`.
2. Do not immediately auto-retry.
3. Identify the exact LDAP server/DC that received the request if possible.
4. Reconnect and read state from the same authoritative endpoint.
5. Compare the entry against a **stable identifier** and the desired state.
6. If state matches, record `RECONCILED_APPLIED`.
7. If the old state remains after the operation has settled and is no longer executing, you may mark `RECONCILED_NOT_APPLIED`.
8. If state differs from expectations, record `CONFLICT` and require resolution.
9. If evidence is still insufficient, keep it in `UNKNOWN`.

~~~mermaid
flowchart TD
    A["Write request sent"] --> B{"Final LDAP response received?"}
    B -->|Success| C["CONFIRMED_APPLIED"]
    B -->|LDAP error| D["CONFIRMED_REJECTED"]
    B -->|No / timeout| E["UNKNOWN"]
    E --> F["Reconcile on same LDAP server/DC"]
    F --> G{"Actual state"}
    G -->|Matches desired state| H["RECONCILED_APPLIED"]
    G -->|Matches old state, operation settled| I["RECONCILED_NOT_APPLIED"]
    G -->|Different / conflict| J["CONFLICT"]
    G -->|Insufficient evidence| E
~~~

### Why Re-Read from the Same Server?

In an environment with multiple LDAP servers or Active Directory domain controllers:

- The write may have been sent to DC A.
- The read-after-timeout may be routed by a load balancer to DC B.
- Replication between A and B may not have completed yet.
- DC B not seeing the change does not prove DC A did not apply it.

Reconciliation should target the endpoint that handled the write or a source with appropriate consistency. Never conclude `RECONCILED_NOT_APPLIED` solely because a replica does not see the entry yet.

## 7. Building an Operation Journal Before Writing to LDAP

Critical workflows should persist a durable record of write intent before dispatching the request.

Example fields:

| Field | Purpose |
| --- | --- |
| `operationId` | Unique UUID for the business request. |
| `operationType` | ADD, MODIFY, DELETE, MODIFY_DN, PASSWORD_MODIFY. |
| `targetKey` | UID or stable identifier, not just a mutable DN. |
| `targetDn` | Target DN verified by the service. |
| `payloadHash` | Hash of desired data; never store passwords. |
| `status` | PREPARED, DISPATCHING, UNKNOWN, APPLIED, REJECTED, CONFLICT. |
| `ldapEndpoint` | Server/DC where the write was sent, if determinable. |
| `createdAt` / `updatedAt` | Creation and update timestamps. |
| `attemptCount` | Number of dispatch/reconcile attempts. |
| `lastErrorType` | Technical error category, containing no secrets. |

### State Persistence Order

~~~text
1. Commit operation journal = PREPARED
2. Update journal = DISPATCHING
3. Send LDAP write
4a. Success received -> journal = CONFIRMED_APPLIED
4b. Error response received -> journal = CONFIRMED_REJECTED
4c. Response lost -> journal = UNKNOWN
~~~

If the process crashes after step 2 but before sending the request, the journal remains `DISPATCHING`. A recovery worker must treat this as **unknown whether sent**, unless dispatch architecture provides reliable proof the request never left the process.

Never store LDAP passwords or new passwords in the operation journal. `payloadHash` must also not be an easily guessable hash of a password; password operations need dedicated metadata free of credentials.

### Idempotency Keys from HTTP Clients

For endpoints accepting an `Idempotency-Key` header, the service can map that key to the operation journal:

~~~http
POST /api/v1/people
Idempotency-Key: 5e51b0a7-6a4c-4e4d-8a0f-8c7c7b3e25b1
Content-Type: application/json
~~~

If the client re-sends the same key:

- Return the status of the existing operation.
- Do not dispatch a new write while the prior operation is `UNKNOWN`.
- Reject if the key is reused with a different payload.
- Only create a new operation with a new key or when policy permits after reconciliation.

The LDAP protocol does not natively provide a general idempotency key for Add/Modify/Delete. An HTTP header only works if the application persists and enforces that policy durably.

## 8. Post-Timeout Reconciliation by Operation Type

There is no single re-read pattern suitable for every LDAP write.

| Operation | State to Inspect | Risk on Retry |
| --- | --- | --- |
| Add | Does the DN already exist? Does the entry have the expected immutable ID and payload? | Duplicate DN or overwriting the wrong object. |
| Modify | Do current attributes match desired state? Did version change? | Overwriting concurrent changes or repeating value add/delete. |
| Delete | Does the entry still exist? If yes, is it still the original object? | Accidentally deleting a newly recreated entry at the same DN. |
| ModifyDN | Is the entry at the old DN or the new DN? Does the stable ID match? | Second rename, DN conflict, or moving the wrong object. |
| Password Modify | Can it be verified via Bind under a safe policy? | Repeated changes, lockout, or not knowing current credentials. |

### Desired State Differs from Operation History

If an entry no longer exists after a Delete timeout, the application can conclude **the desired state "entry absent" is achieved**. However, that does not always prove the just-sent request caused it: the entry might have been deleted earlier or by another actor.

If audits require knowing exactly which actor deleted it, combine the operation journal, server audit logs, or correlatable metadata. Observing a missing DN alone is insufficient to prove causation.

## 9. Add: Using a Deterministic DN and Comparing the Entry

User creation example:

~~~java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", validatedUid)
        .build();

Attributes attrs = new BasicAttributes(true);
Attribute objectClass = new BasicAttribute("objectClass");
objectClass.add("top");
objectClass.add("person");
objectClass.add("organizationalPerson");
objectClass.add("inetOrgPerson");

attrs.put(objectClass);
attrs.put("uid", validatedUid);
attrs.put("cn", displayName);
attrs.put("sn", surname);
attrs.put("mail", email);

ldapTemplate.bind(dn, null, attrs);
~~~

If the response is lost, reconcile using that DN:

1. Look up the DN on the same LDAP endpoint/DC.
2. Read `uid` and a schema-supported immutable business identifier, such as `employeeNumber` or a custom immutable ID.
3. Compare against the operation's desired data.
4. If the entry matches both identifier and payload per policy, record `RECONCILED_APPLIED`.
5. If the DN exists with a different identifier, record `CONFLICT`; do not rebind.
6. If the entry is not yet visible, re-check a bounded number of times and ensure the previous operation has settled before dispatching a new Add.

### How Does a Deterministic DN Help?

If every retry generates a new random DN, the application could create two entries for the same employee. A deterministic DN derived from a unique UID lets the server reject duplicate Adds and allows reconciling against a fixed target.

However, `entryAlreadyExists` on a retry does not by itself prove that entry was created by the initial operation. You must read and compare the stable ID and payload.

### Do Not Use rebind to Retry Add

`LdapTemplate.rebind` essentially removes and recreates the entry. Using it after a timeout can replace a successfully created entry, losing attributes or breaking references. For create operations, use `bind` and explicit reconciliation.

## 10. Modify: Atomic Within One Request, Not Atomic Across a Workflow

Spring LDAP can send multiple attribute changes in a single ModifyRequest:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("title", "Senior Developer")),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "lan@example.org"))
};

ldapTemplate.modifyAttributes(dn, changes);
~~~

Per RFC 4511 Section 4.6, the list of modifications within one ModifyRequest is applied atomically. If an error response is received, no modification in the request is applied; if success is received, all of them are applied. Yet when the response is lost, the client still does not know whether the request completed.

### 10.1. Replace Is Usually Easier to Retry Than Add/Delete Value

| LDAP Modification | Behavior on Resend | Caveat |
| --- | --- | --- |
| `REPLACE_ATTRIBUTE` with an absolute value | Usually idempotent toward desired state | May overwrite newer updates from another actor. |
| `ADD_ATTRIBUTE` with a value | May fail with `attributeOrValueExists` if already added | Must reconcile membership/values first. |
| `REMOVE_ATTRIBUTE` with a value | May fail with `noSuchAttribute` if already removed | Do not treat the second-attempt error as a new business failure. |
| `REMOVE_ATTRIBUTE` for whole attribute | Reaches absent state after first success | Must check schema/required attributes. |

`Replace` does not solve race conditions by itself. For instance, another request may just have updated `title` to `Principal Engineer`; retrying the older operation's Replace would overwrite that newer value back to `Senior Developer`.

### 10.2. Reconciling Modify

After a timeout:

- Read the relevant attributes.
- Compare against the operation's desired state.
- If everything matches and there is no conflict per policy, record `RECONCILED_APPLIED`.
- If the old state remains, retry only after the previous operation has settled and concurrency preconditions still hold.
- If the value differs from both old and new, record `CONFLICT` and do not overwrite automatically.

### 10.3. Assertion Control for Conditional Updates

LDAP Assertion Control (RFC 4528) lets you attach a condition filter to an update operation. The server executes the operation only if the filter evaluates to true on the target entry; if false or undefined, the server returns `assertionFailed (122)` without executing the operation. This control supports test-and-set/test-and-clear semantics. [RFC 4528](https://www.rfc-editor.org/rfc/rfc4528.html)

Conceptual example:

~~~text
Target DN:
uid=lan,ou=people,dc=example,dc=org

Assertion:
(modifyTimestamp=20261126123000Z)

Modify:
REPLACE title = Senior Developer
~~~

This is a conceptual diagram, not filter/attribute syntax valid across every server. `modifyTimestamp` formatting and semantics depend on schema/server; pick a reliable version token, verify the server supports Assertion Control, and send the control via the appropriate JNDI/Spring LDAP API.

Assertion Control protects updates against overwriting modified state. It does **not** tell you whether a previous operation succeeded when a response was lost; reconciliation is still required.

## 11. Delete: Check Absence Without Deleting a Newly Created Object

Example:

~~~java
ldapTemplate.unbind(dn);
~~~

After a timeout, looking up the DN can yield three outcomes:

| Re-read Result | Interpretation |
| --- | --- |
| DN no longer exists | Desired state "entry absent" may be achieved; check audit/preconditions if exact actor attribution is needed. |
| DN still exists, stable ID matches old entry | Delete may not have been applied or operation has not settled; continue reconciling. |
| DN exists, but stable ID differs | A new object was created at that DN; do not retry Delete on the new object. |

Do not merely catch `NameNotFoundException` and conclude the initial request definitely deleted the entry. Another actor may have deleted it earlier or concurrently.

### Desired-State Delete

If the business contract only requires "ensure this entry no longer exists," Delete can be designed idempotently:

- Entry absent: desired state achieved.
- Entry still has the matching stable ID: after the previous operation settles, you may decide to retry.
- DN reused for another object: conflict; do not delete.

For valuable data, rely on a stable ID such as `entryUUID` (if provided by the server) or `objectGUID` (Active Directory), rather than relying solely on a DN that can be renamed or reused.

## 12. ModifyDN: Reconcile Both Old DN and New DN

Spring LDAP provides:

~~~java
ldapTemplate.rename(oldDn, newDn);
~~~

If a timeout occurs after sending ModifyDNRequest, check both DNs.

~~~text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan.nguyen,ou=people,dc=example,dc=org
~~~

| Old DN | New DN | How to Handle |
| --- | --- | --- |
| Absent | Present, stable ID matches | Evidence the entry moved to the new DN. |
| Present, stable ID matches | Absent | Likely not applied; wait for operation settlement and re-check before retrying. |
| Present | Present | Likely two different objects or a conflicting state; halt automation. |
| Absent | Absent | Indeterminate; check server/DC, parent DN, and replication. |

If the rename also changes the RDN, the server may update the corresponding attribute value per ModifyDN semantics and the `deleteOldRDN` flag. During reconciliation, do not compare only the DN; compare the stable object ID and expected attributes.

If moving an entry to another OU, check ACLs and permissions in both source and destination regions. Never retry a rename into a new DN already occupied by a different object.

## 13. Password Changes: You Cannot Read Back the Secret to Confirm

LDAP password changes can use the Password Modify Extended Operation (RFC 3062) when supported by the server. This RFC defines a request containing user identity, old password, and new password; the server returns success only when the password change succeeds. The operation requires confidentiality/integrity protection such as TLS and must not be run anonymously. [RFC 3062](https://www.rfc-editor.org/rfc/rfc3062.html)

If the client loses the response:

- You cannot read back password hashes/secrets to compare like ordinary attributes.
- Do not blindly retry with old or new passwords.
- You may verify via a test Bind with the new password if policy allows, while controlling lockout, rate limits, and whether verification causes side effects.
- If the new Bind succeeds, that is evidence the new credential works at check time; still account for replication and password policies.
- If the new Bind fails, it does not prove the password failed to change: the endpoint may be a lagging replica, the account may be locked, or credentials may have been changed again.

With Active Directory, password updates have distinct rules for `unicodePwd`, permissions, and TLS; do not copy OpenLDAP `userPassword` writes to AD. Use server-appropriate APIs/libraries and test under actual password policies.

## 14. Example Write Service with an Operation Journal

The following example illustrates an Add flow with explicit state transitions. `OperationJournal` is a durable storage adapter (such as a database); it is an application interface, not a Spring LDAP API.

~~~java
package com.example.directory.service;

import java.util.UUID;
import java.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonProvisioningService {

    private final LdapTemplate writer;
    private final OperationJournal journal;

    public PersonProvisioningService(
            LdapTemplate writer,
            OperationJournal journal) {
        this.writer = writer;
        this.journal = journal;
    }

    public UUID create(UUID operationId, PersonCommand command) {
        validate(command);
        if (operationId == null) {
            throw new IllegalArgumentException("operationId is required");
        }
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", command.uid())
                .build();

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute objectClass = new BasicAttribute("objectClass");
        objectClass.add("top");
        objectClass.add("person");
        objectClass.add("organizationalPerson");
        objectClass.add("inetOrgPerson");

        attrs.put(objectClass);
        attrs.put("uid", command.uid());
        attrs.put("cn", command.commonName());
        attrs.put("sn", command.surname());
        attrs.put("employeeNumber", command.employeeNumber());

        // operationId is created/looked up at the HTTP boundary from Idempotency-Key.
        // Commit the journal before dispatching the LDAP write.
        journal.prepare(
                operationId,
                "ADD_PERSON",
                command.employeeNumber(),
                dn.toString(),
                fingerprint(command));

        // Claim via compare-and-set: only one request may dispatch.
        // If key is already DISPATCHING/UNKNOWN/terminal, caller reads existing status.
        if (!journal.claimDispatchIfPrepared(operationId)) {
            return operationId;
        }

        try {
            writer.bind(dn, null, attrs);
            journal.markConfirmedApplied(operationId);
            return operationId;

        } catch (CommunicationException timeoutOrDisconnect) {
            // Do not assume the server rolled back.
            journal.markUnknown(operationId, "COMMUNICATION_FAILURE");
            throw new WriteOutcomeUnknownException(
                    operationId, timeoutOrDisconnect);

        } catch (NameAlreadyBoundException duplicate) {
            // LDAP response confirms the DN already exists for this Add attempt.
            // If this is a re-dispatch, reconciliation must verify the
            // stable ID before concluding the prior operation completed.
            journal.markConfirmedRejected(
                    operationId, "ENTRY_ALREADY_EXISTS");
            throw new PersonAlreadyExistsException(
                    command.uid(), duplicate);
        }
    }

    private static void validate(PersonCommand command) {
        if (command == null
                || command.uid() == null
                || !command.uid().matches("[a-z][a-z0-9._-]{2,31}")
                || command.employeeNumber() == null
                || command.employeeNumber().isBlank()
                || command.commonName() == null
                || command.commonName().isBlank()
                || command.surname() == null
                || command.surname().isBlank()) {
            throw new IllegalArgumentException("Invalid person command");
        }
    }

    private static String fingerprint(PersonCommand command) {
        // Length-prefixed canonicalization to avoid delimiter ambiguity.
        // Hash business fields only; never include passwords or secrets.
        String canonical = field(command.uid())
                + field(command.employeeNumber())
                + field(command.commonName())
                + field(command.surname());
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable", impossible);
        }
    }

    private static String field(String value) {
        return value == null ? "-1:" : value.length() + ":" + value;
    }
}
~~~

Types `PersonCommand`, `OperationJournal`, `WriteOutcomeUnknownException`, and `PersonAlreadyExistsException` are application-defined types to be implemented by the project. The fingerprint here is illustrative; production should use a standard hash over canonical serialization and protect personal data.

### Notes When Implementing the Journal

- `prepare` must enforce a unique constraint on `operationId`/idempotency key. Same key with same fingerprint returns the existing record; same key with different payload returns a conflict.
- `claimDispatchIfPrepared` must be an atomic compare-and-set from `PREPARED` to `DISPATCHING`, preventing two concurrent HTTP requests from sending the same write.
- If `journal.markUnknown` also fails, the record stays in `DISPATCHING`; the recovery worker must treat it as outcome unknown.
- Do not mark `CONFIRMED_REJECTED` for every runtime exception. Only mark rejected when a response/exception confirms the request was rejected; transport errors or unclassified exceptions can still be UNKNOWN.
- Do not hold a database transaction open while waiting on LDAP longer than necessary.
- Do not assume the database transaction and LDAP commit/roll back together.
- Do not use the operation UUID in place of the entry's stable identifier.

## 15. Reconciliation Worker: Verify Before Retrying

A background worker can process `UNKNOWN` operations:

~~~java
public ReconciliationResult reconcileAdd(
        PendingOperation operation,
        LdapTemplate reader) {

    try {
        Name targetDn = LdapNameBuilder
                .newInstance(operation.targetDn())
                .build();
        PersonSnapshot actual = reader.lookup(
                targetDn,
                attrs -> new PersonSnapshot(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("employeeNumber").get(),
                        (String) attrs.get("cn").get()
                )
        );

        if (actual.employeeNumber().equals(operation.stableKey())
                && actual.uid().equals(operation.expectedUid())
                && matchesFingerprint(actual, operation)) {
            return ReconciliationResult.applied();
        }

        return ReconciliationResult.conflict(
                "DN exists but identifies a different or unexpected entry");

    } catch (org.springframework.ldap.NameNotFoundException missing) {
        // A single read returning not-found does not always prove the operation
        // is no longer executing or replicas have converged.
        return ReconciliationResult.stillUnknown(
                "Entry not visible yet; verify endpoint and operation settlement");
    }
}
~~~

This is skeleton code; the records and comparison functions must be implemented. Do not transition `NameNotFoundException` immediately to `RECONCILED_NOT_APPLIED` until confirming:

1. The reader is querying the same DC/endpoint that received the write.
2. The prior operation has settled or can no longer continue applying.
3. The directory does not have replication lag causing stale reads.
4. No other workflow is concurrently creating the same entry.

### Bounded Backoff

If waiting for the server to finish, you can re-read on a backoff schedule with jitter, for example:

~~~text
200 ms -> 500 ms -> 1 s -> 2 s -> 4 s
~~~

This is only a policy example. Cap total time and read attempts; afterward keep the record in `UNKNOWN` for follow-up rather than creating an infinite loop.

## 16. Retries: Which Operations Can Be Re-Sent?

Retries should be decided based on **desired state**, idempotency, and evidence about the prior operation.

| Operation / Pattern | Safe to Retry Directly? | Conditions |
| --- | --- | --- |
| Add with same deterministic DN | Not automatically | Reconcile entry, stable ID, and payload first. |
| Replace attribute with absolute value | Sometimes | Ensure concurrent updates are not overwritten; use assertion/version if needed. |
| Add value to multi-valued attribute | Not blindly | Check whether value already exists; handle duplicates and concurrent writers. |
| Remove a value | Not blindly | Check if value still exists and policy if already absent. |
| Delete DN | Conditionally | Verify object identity; handle absence per desired-state policy. |
| Rename/Move | Not blindly | Inspect both old and new DNs using stable identity. |
| Password Modify | Not blindly | Verify credentials under a safe policy or require intervention. |
| Re-send entire multi-request workflow | No | Reconcile step by step; use saga/compensation. |

### 16.1. Do Not Over-Broadly Apply @Retryable

Anti-pattern:

~~~java
@Retryable(
    retryFor = org.springframework.ldap.NamingException.class,
    maxAttempts = 3
)
public void createPerson(...) {
    ldapTemplate.bind(...);
}
~~~

This can re-send Add after the server already created the entry and lost the response. It also retries schema, ACL, or invalid-data errors that will not resolve on their own.

If using Spring Retry, only retry errors classified as transient and only for operations with idempotency/reconciliation support. For writes with an UNKNOWN outcome, retrying must be a separate step after reconciliation.

### 16.2. Retries and HTTP Clients Need the Same Policy

If an API times out and the frontend automatically re-sends POST, the server may receive two requests. Use an idempotency key at the HTTP boundary and persist operation state. Never ask the user to click the button again to resolve an uncertain directory state.

## 17. Assertion Control and Version Checks

For frequently concurrently updated data, read-then-write still has races:

~~~text
Client A reads title = Developer
Client B updates title = Architect
Client A sends Replace title = Senior Developer
~~~

Without a precondition, A can overwrite B's newer change.

Assertion Control (RFC 4528) allows an update to proceed only when a filter condition on the entry still evaluates to true. If the condition is false or undefined, the server returns `assertionFailed (122)` and does not perform the operation.

Applications can check:
- An application-managed version attribute.
- `entryCSN` or `modifyTimestamp` if provided by the directory with suitable semantics.
- Stable identity and business state.

Do not assume every server supports the control or the same operational attribute. Check capabilities, provider/control configuration, and test against the actual server.

**Assertion Control solves concurrent updates; it is not an idempotency key and does not replace reconciliation after response loss.**

## 18. Multi-Step Workflows: Use Sagas and Reconciliation

Suppose user onboarding comprises:

1. Add entry in `ou=people`.
2. Add DN to `groupOfNames.member`.
3. Write audit record in database.
4. Emit event to another system.

This spans multiple systems/operations. If step 2 times out, you cannot infer step 1 failed.

~~~mermaid
flowchart TD
    A["Prepare operation journal"] --> B["Add person"]
    B --> C{"Add confirmed?"}
    C -->|Yes| D["Add group membership"]
    C -->|Unknown| U["Reconcile person entry"]
    U -->|Applied| D
    U -->|Not applied| R["Controlled retry / stop"]
    U -->|Conflict| X["Manual reconciliation"]
    D --> E{"Membership confirmed?"}
    E -->|Yes| F["Commit business completion"]
    E -->|Unknown| G["Reconcile group member"]
    G -->|Applied| F
    G -->|Not applied| H["Retry only after safe decision"]
    G -->|Conflict| X
    F --> I["Outbox event / downstream delivery"]
~~~

### Compensating Actions

If business rules require rolling back when adding membership fails, you can delete the newly created entry. However, compensation is itself an LDAP Delete that can time out and enter its own UNKNOWN state.

Never trigger compensation while an operation is still UNKNOWN. First verify the prior operation's state, and only then decide on compensation.

### LDAP Transactions Are Not Supported by Default

LDAP has dedicated extensions/implementations for transactions, but do not assume every directory and Spring LDAP deployment supports multi-operation transactions. For workflows spanning databases, LDAP, and external systems, designing an operation journal, saga, outbox, and reconciliation is usually easier to control than assuming an automatic distributed transaction.

## 19. How Should an HTTP API Represent UNKNOWN?

If an HTTP request waiting on LDAP exceeds its deadline, the API should not return a "write failed" message when the state is unknown.

Example response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/4f13d8c8-4d55-4c88-a4bc-5c1e6d14e2b7
Content-Type: application/json
~~~

~~~json
{
  "operationId": "4f13d8c8-4d55-4c88-a4bc-5c1e6d14e2b7",
  "status": "UNKNOWN",
  "message": "The directory has not confirmed the outcome. Reconciliation is in progress."
}
~~~

`202 Accepted` fits when the application has saved an operation journal and provides a status-tracking endpoint. If a synchronous API chooses to return `504 Gateway Timeout`, the response must still make clear that the write outcome is **uncertain**; the client must not automatically submit a new operation under a different key.

Status endpoint:

~~~http
GET /api/v1/operations/4f13d8c8-4d55-4c88-a4bc-5c1e6d14e2b7
~~~

Result after reconciliation:

~~~json
{
  "operationId": "4f13d8c8-4d55-4c88-a4bc-5c1e6d14e2b7",
  "status": "RECONCILED_APPLIED",
  "resource": "/api/v1/people/lan"
}
~~~

Never return LDAP Bind DNs, raw DNs outside the caller's authorized scope, credentials, stack traces, or diagnostic messages.

## 20. Testing Timeouts After the Request Reaches LDAP

Unit tests mocking `LdapTemplate` to throw `CommunicationException` only verify exception handling in the service. They **do not prove** the most critical scenario: the server applied the write but the response was lost.

You need integration tests with network-layer fault injection.

### 20.1. Proxy Scenario

~~~text
Spring application
        |
        v
Fault-injection TCP proxy
        |
        v
LDAP test server
~~~

The proxy can:
- Forward Add/Modify/Delete to the LDAP server.
- Wait for the server to return an LDAP success response.
- Intentionally drop the response and close the client-side connection.
- Or close the connection immediately after receiving the request, before forwarding to the server.

These two scenarios create two distinct states to verify reconciliation.

### 20.2. Test Matrix

| Scenario | Proxy / Server Behavior | Application Expectation |
| --- | --- | --- |
| Connect timeout before sending | Cannot establish TCP connection | May record NOT_SENT if proof exists the request was not sent. |
| Read timeout before response | Request reached server; response delayed | UNKNOWN. |
| Add applied, response dropped | Server has entry; client times out | Reconcile to APPLIED if stable ID/payload match. |
| Add never reached server | Proxy drops request before forwarding | UNKNOWN before reconciliation; later resolved as not applied. |
| Add retry hits duplicate | Entry already exists | Check stable ID; do not rebind. |
| Modify applied, response dropped | Attributes match desired state | Reconcile APPLIED. |
| Modify not applied | Attributes still in old state | Retry only when prior operation settled and version/precondition still valid. |
| Modify with concurrent writer | Attributes differ from desired state | CONFLICT; do not overwrite. |
| Delete applied, response dropped | DN absent on same DC | Reconcile desired state absent; check identity/audit per policy. |
| Delete DN reused | DN now holds different stable ID | CONFLICT; do not delete new object. |
| Rename applied | Old DN absent, new DN has same stable ID | Reconcile APPLIED. |
| Rename target DN occupied | Old DN and new DN represent two objects | CONFLICT. |
| Password Modify response dropped | Secret cannot be read back | UNKNOWN; verify via Bind per safe policy. |
| LDAP server restart | Connection closed mid-write | UNKNOWN if request may have reached server. |
| Replica has not received replication | Read from another DC misses write | Do not conclude NOT_APPLIED. |
| Process crashes after DISPATCHING | Uncertain whether request left process | Recovery worker handles as UNKNOWN. |
| Journal update fails | LDAP write may have succeeded | DISPATCHING record must be recovered as UNKNOWN. |
| HTTP client retries same idempotency key | Same operationId | Return existing status; do not dispatch duplicate. |

### 20.3. Unit Tests for the State Machine

Tests must verify:
- Success response -> `CONFIRMED_APPLIED`.
- Classified LDAP error response -> `CONFIRMED_REJECTED`.
- `CommunicationException` after dispatch -> `UNKNOWN`.
- UNKNOWN does not automatically transition to a retry.
- Reconciliation matching desired state -> `RECONCILED_APPLIED`.
- Reconciliation finding an object with a different stable ID -> `CONFLICT`.
- Journal fails to write UNKNOWN -> DISPATCHING state is still treated as UNKNOWN during recovery.

### 20.4. Real Timeout Tests Must Not Rely on Fragile Timing

Do not use a fixed 1 ms sleep and hope the request definitely reached the server. The proxy should emit confirmation signals:
- LDAP request received.
- Request forwarded.
- Server applied operation (verifiable via a read on the test server).
- Response dropped.

This allows tests to distinguish "request never sent" from "server wrote data but response was lost."

## 21. Observability and Audit

When a write results in UNKNOWN, logs and metrics must suffice for investigation without containing secrets.

### What to Record

- `operationId`.
- Operation type: ADD/MODIFY/DELETE/MODIFY_DN/PASSWORD_MODIFY.
- Normalized resource key or internal token.
- LDAP endpoint/DC used, if permitted.
- Dispatch and timeout timestamps.
- Exception class / root cause class.
- Current state and reconciliation attempt count.
- Duration from UNKNOWN until resolution.
- Outcome: APPLIED/NOT_APPLIED/CONFLICT/UNKNOWN.

### What Not to Record

- Bind passwords or new passwords.
- Full `Attributes`/LDIF containing personal data.
- Raw LDAP diagnostics returned to clients.
- HTTP tokens or secrets in the JNDI environment.
- Sensitive DNs in unrestricted logs.

### Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `ldap.write.timeout.count` | Count of write timeouts. |
| `ldap.write.unknown.count` | Count of indeterminate operations. |
| `ldap.write.reconcile.duration` | Time to resolve UNKNOWN. |
| `ldap.write.reconcile.conflict.count` | Conflicts detected after timeout. |
| `ldap.write.retry.count` | Retries permitted by policy. |
| `ldap.write.pending.age` | Age of unresolved operations. |

Alert when UNKNOWN operations remain open too long, spike suddenly, or show repeated conflicts. Do not attach UIDs or emails as metric tags due to cardinality and privacy.

## 22. Security and Access Control in Reconciliation

Reconciliation is also a data-access function and must be secured like the write service:

- Use a reader Bind DN with permission only to read the attributes needed for comparison.
- Never fall back to an admin account when the reader cannot read an entry.
- Only the reconciliation worker may update the operation journal.
- Never allow HTTP callers to arbitrarily request reconciliation of DNs outside their scope.
- Protect operation status endpoints with authorization.
- Use LDAPS or StartTLS with certificate and hostname verification.
- Set timeouts and cap re-read attempts.
- Prevent workers from looping infinitely when the server is unavailable.
- For password operations, never store secrets in the journal or logs.
- If referrals occur, follow only allowlisted endpoints; never forward credentials arbitrarily.

A "not found" result is trustworthy only when the reader has adequate Search/Read permissions. ACLs hiding entries or attributes can mislead reconciliation into wrong conclusions.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating timeout as write failed | Retries can create duplicates or overwrite data. | Record UNKNOWN and reconcile. |
| Treating timeout as write success | Reports success even though server never applied it. | Confirm only on success response or reconciliation. |
| Retrying every `CommunicationException` | Re-sends non-idempotent operations. | Retry based on operation type and desired state. |
| Putting `@Retryable` on entire write service | Uncontrolled repeats of Add/Modify/Delete/Password. | Retry in orchestration layer after reconciliation. |
| Using `rebind` to retry Add | Can delete and recreate entry. | Use `bind` and verify stable identity. |
| Using DN as immutable identifier | Rename/move or DN reuse misleads reconciliation. | Use `entryUUID`/`objectGUID` or a stable business ID. |
| Reading from a single replica after timeout | Replication lag mistaken for failed write. | Reconcile against authoritative DC/endpoint. |
| Using Replace without version check | Overwrites newer update from another actor. | Use Assertion Control or optimistic concurrency. |
| Treating HTTP cancellation as LDAP rollback | Server may still complete the write. | Use operation journal and UNKNOWN state. |
| Using Search `timeLimit` as write timeout | Writes are not bounded as expected. | Configure JNDI read timeout and application deadline. |
| Catching exception and returning 500 "failed" | Caller may retry incorrectly. | Return unknown-outcome status. |
| Storing passwords in journal | Credential leak. | Store metadata/fingerprints without secrets. |
| Marking journal complete before LDAP response | Loses ability to detect unconfirmed writes. | Journal PREPARED/DISPATCHING before dispatch. |
| Relying on DB transaction to roll back LDAP | Two systems are not jointly atomic. | Use sagas, compensation, and reconciliation. |
| Retrying Delete when DN now holds another object | Deletes wrong object. | Compare stable ID before any retry. |
| Treating Add duplicate as proof first attempt succeeded | DN might belong to an object created earlier by another actor. | Compare stable ID and expected payload. |
| Not testing response loss | Exception unit tests miss server-committed scenarios. | Use fault-injection proxy integration tests. |

## 24. Implementation Checklist

| Item | Passing Criteria |
| --- | --- |
| Timeouts | Connect and read timeouts configured separately, plus application deadline. |
| State model | Includes CONFIRMED_APPLIED, CONFIRMED_REJECTED, UNKNOWN, and CONFLICT. |
| Journal | Persists operationId and DISPATCHING durably before write. |
| Stable identity | Identifier remains unchanged across DN renames/moves. |
| Add | After timeout, inspects DN, stable ID, and payload; no rebind. |
| Modify | Verifies desired state; prevents overwriting concurrent updates. |
| Delete | Verifies identity before retry; handles absence per policy. |
| ModifyDN | Reads both old and new DNs; compares stable identity. |
| Password | Stores no secrets; has a dedicated verification flow. |
| Retries | No blind retries; uses backoff, caps, and idempotency keys. |
| Reconciliation | Reads right DC/endpoint; accounts for replication lag and ACLs. |
| HTTP | API expresses unknown outcome and provides operation status. |
| Transactions | Never assumes DB transactions auto-rollback LDAP. |
| Audit | Includes operation ID, actor, resource key, status, and timestamps. |
| Security | TLS, least privilege, no credentials/sensitive LDIF in logs. |
| Tests | Proxy drops response after the server has applied the write. |

## 25. Practice Exercises

**Exercise 1 — Simulate Lost Add Response.** Create an entry using `LdapTemplate.bind` through a proxy. Have the proxy forward the request to the LDAP server, wait for the entry to appear, and then drop the response. Verify the application records UNKNOWN, then reconciliation recognizes the entry with a matching stable ID and transitions to RECONCILED_APPLIED.

**Exercise 2 — Add Never Reached Server.** Have the proxy drop the request before forwarding. Verify the client can still observe timeout/UNKNOWN when no dispatch proof exists, while the worker transitions to RECONCILED_NOT_APPLIED only after verifying the same endpoint and operation settlement.

**Exercise 3 — Modify Atomicity.** Send a ModifyRequest containing two attribute changes. Test one request rejected by the server and one request applied with its response dropped. Compare the error response with the missing-response case per RFC 4511 Section 4.6.

**Exercise 4 — Replace vs. Add Value.** Update an attribute with REPLACE, then try ADD of a value on a multi-valued attribute. Re-send the requests and observe differences in idempotency and result codes.

**Exercise 5 — Assertion Control.** Use Assertion Control if supported by your test server. Read a version token, modify the entry from another client, then send a Modify with the stale assertion. Verify the operation is rejected and does not overwrite the newer change.

**Exercise 6 — Delete and DN Reuse.** Delete an entry through a response-dropping proxy. Create a different object at the old DN in the test. Reconciliation must detect the different stable ID and not issue a second Delete.

**Exercise 7 — ModifyDN.** Rename an entry, drop the response, and check both old and new DNs. Add a case where the target DN already exists and handle the conflict.

**Exercise 8 — Password Modify.** Use a test server supporting RFC 3062. Drop the response after the server changes the password. Design verification via Bind respecting lockout policies and without storing secrets in the operation journal.

**Exercise 9 — HTTP Idempotency.** Send two POST requests with the same `Idempotency-Key` while the first operation is UNKNOWN. Verify only one LDAP dispatch occurs and both callers receive the same operation status.

**Exercise 10 — Recovery After Process Crash.** Stop the application after the journal reaches DISPATCHING. Restart the worker, locate the stale operation, and run reconciliation before any retry.

## 26. Self-Assessment Questions

1. Why might an LDAP server have written data even though the client received a timeout?
2. What does RFC 4511 say about update operations when the transport connection closes?
3. How does a connect timeout differ from a read timeout?
4. Why is `com.sun.jndi.ldap.read.timeout` not proof that an operation was aborted?
5. How does `CONFIRMED_REJECTED` differ from `UNKNOWN`?
6. Why is a single ModifyRequest with multiple ModificationItems still applied atomically?
7. If no ModifyResponse is received, what can the client deduce?
8. Why is `LDAP messageID` not a durable idempotency key?
9. If an Add times out and a retry hits `entryAlreadyExists`, does that prove the first attempt succeeded?
10. Why should you not use `rebind` to retry an Add?
11. When is attribute Replace safer to retry than Add/Delete value?
12. Which class of race conditions does Assertion Control solve?
13. Does Assertion Control replace reconciliation after response loss?
14. When Delete times out, why must you check stable identity rather than checking only the DN?
15. Which DNs must be checked after a Rename/Move timeout?
16. Why are password operations hard to reconcile by reading back data?
17. Does cancelling an HTTP request roll back an LDAP write?
18. Why can reading from another replica lead to the wrong conclusion?
19. Which state must the operation journal persist before dispatching to LDAP?
20. When should a workflow move to sagas/compensation?
21. Why can you not use a database transaction to automatically roll back LDAP?
22. What scenario must be simulated to prove the server wrote data while the response was lost?

**Key takeaway:** when a write request may have reached the LDAP server yet the client receives no response, the accurate state is **UNKNOWN**. Reconcile using a stable identity and desired state against the authoritative endpoint; retry only after confirming the prior operation has settled and retrying is safe. Timeouts, HTTP cancellations, and Abandon are not rollbacks. Use an operation journal, idempotency keys, assertion/version checks, reconciliation, and fault-injection integration tests to prevent duplicate writes, overwrites, or accidental deletions.

### References

- [RFC 4511 — LDAP: The Protocol, Section 3.1](https://www.rfc-editor.org/rfc/rfc4511.html#section-3.1): when the transport connection closes, the client must not assume an incomplete update operation succeeded or failed.
- [RFC 4511 — Modify Operation, Section 4.6](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.6): atomicity of the modification list in one ModifyRequest and indeterminate state when no response is received.
- [RFC 4511 — Add/Delete/Modify DN Operations, Sections 4.7–4.9](https://www.rfc-editor.org/rfc/rfc4511.html): semantics of write operations.
- [RFC 4511 — Abandon Operation, Section 4.11](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.11): Abandon has no confirmation response.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): conditional updates, test-and-set, and assertionFailed.
- [RFC 3062 — LDAP Password Modify Extended Operation](https://www.rfc-editor.org/rfc/rfc3062.html): Password Modify request/response and confidentiality/integrity protection requirements.
- [Oracle Java Tutorial — Setting Timeout for LDAP Operations](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html): `com.sun.jndi.ldap.read.timeout`, millisecond units, and difference from connect timeout.
- [Oracle JNDI LDAP Provider Documentation](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html): LDAP provider environment properties, connection, and read timeouts.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): bind, modifyAttributes, rename, and write operations.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): modifyAttributes, rebind, and entry update patterns.
- [Spring LDAP — LdapClient API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapClient.html): fluent API for bind, modify, rename, and unbind.
- [Spring Framework — Retry](https://docs.spring.io/spring-retry/reference/index.html): retry policies; must be combined with idempotency and reconciliation for write operations.
