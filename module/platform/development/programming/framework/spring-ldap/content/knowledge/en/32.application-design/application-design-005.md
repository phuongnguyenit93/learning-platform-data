# Designing Idempotent Commands for Bind and Modify

## 1. Why Do LDAP Commands Need Idempotency?

An application may call **Spring LDAP** to create a directory account, change an email address, update profile attributes, or modify group membership. These commands run over the network: a request may reach the LDAP server and succeed, yet the connection drops before the client receives the response. When the application retries, it needs to know **whether the command was already applied**.

**Idempotent** means executing the same command multiple times with the same intent brings the system to the **same target state**, within the specified scope and preconditions. Idempotency **does not automatically guarantee** the absence of additional logs, audit events, notifications, or external side effects.

For example, "set account A's email to **lan@example.org**" can be idempotent at the level of the **mail** attribute's state. "Grant a new permission on every call" or "send a welcome email when creating an account" can produce duplicate side effects without dedicated design.

In the **Application Design** chapter, the goal is to design **commands** with business meaning, place LDAP communication inside a Spring LDAP adapter, and distinguish *already applied*, *not yet applied*, *conflict*, and *unknown outcome*. The scope covers **DN**, schemas, filters, entry operations via **LdapTemplate/LdapClient/ODM**, **ContextSource** configuration, authentication, TLS, pooling, error handling, and safe testing.

### A Realistic Scenario

An employee management system receives an employee creation event from HR:

1. The consumer calls LDAP to create entry **uid=lan,ou=people,dc=example,dc=org**.
2. The server creates the entry, but the response is lost due to a timeout.
3. The consumer receives the same event again or retries on its own.
4. Calling entry creation again results in an **entry already exists** error.

An *already exists* error is not enough to conclude success: another entry might already occupy that DN with different attributes. The command must **re-read and compare data** before returning "already applied."

## 2. First: "Bind" in LDAP Has Two Different Meanings

The word **bind** appears in two APIs with completely different purposes; confusing them leads to broken retry designs.

| Usage | Meaning | Modifies the Directory? | Idempotency Concern |
| --- | --- | --- | --- |
| **LDAP BindRequest** in the protocol | Authenticates and sets the authentication state of an LDAP connection | Typically does not create/modify entries directly | Do not treat repetition as "side-effect free": it can increment failed-login counters, trigger account lockout policies, or write audit logs |
| **LdapTemplate.bind(Name, Object, Attributes)** | Spring LDAP/JNDI API to **create or bind an entry** under a DN | Yes, adds an entry | Retries can hit **NameAlreadyBoundException**; must verify the entry |
| **LdapTemplate.authenticate(...)** or Spring Security LDAP | Authenticates user credentials via LDAP | Not an entry creation operation | Distinguish wrong passwords from connection failures; do not retry infinitely |

**This lesson focuses mainly on entry creation commands via LdapTemplate.bind and entry modification via LdapTemplate.modifyAttributes.** For *authentication bind*, security and retry handling are separated in a later section. Never reuse the same **CreateAccount** command for both meanings.

## 3. Choosing Achievable Guarantees

Be explicit about when a command is considered complete:

| Guarantee Level | Meaning | Example |
| --- | --- | --- |
| **State idempotency** | Repeating the same input yields the same target state | Setting **mail** to a fixed value |
| **Effect idempotency** | External side effects beyond target state are not repeated | The same command ID does not send two notifications |
| **Business idempotency** | Two business objects are not created for one request | One HR event produces only one directory account |
| **Concurrency safety** | Two concurrent requests do not break business invariants | An older retry does not overwrite a newer email |

**LDAP does not natively provide a universal idempotency key** for all commands. The **bind** and **modifyAttributes** APIs do not directly accept a business key capable of deduplicating every duplicate request. You can combine one or more mechanisms:

- **Stable target name or identifier**, such as a deterministic DN/RDN for creation commands.
- **Read-and-compare of current state** before creating, modifying, and especially when the response is uncertain.
- **Naturally idempotent operations** such as **REPLACE_ATTRIBUTE** with the same value.
- **LDAP server constraints or controls** for conditional operations when guarding against concurrent overwrites.
- **Command ID + command ledger** in the application database for deduplication, auditing, and side effects.

Do not mistake these mechanisms for a distributed transaction: a JPA transaction does not cover LDAP, and a "command sent" row in SQL does not prove the LDAP server applied that command.

## 4. Boundary Diagram and Command Flow

~~~mermaid
flowchart TB
    CLIENT["HR event / REST request"]
    USE["Application command handler"]
    LEDGER["Command ledger (if needed)"]
    PORT["DirectoryCommandPort"]
    ADAPTER["Spring LDAP command adapter"]
    READER["Re-read and compare state"]
    TEMPLATE["LdapTemplate / LdapClient"]
    CS["ContextSource + TLS + bind account"]
    DIR[("LDAP directory")]

    CLIENT --> USE
    USE --> LEDGER
    USE --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> TEMPLATE
    ADAPTER --> READER
    READER --> TEMPLATE
    TEMPLATE --> CS --> DIR
~~~

The **application handler** decides whether the command is valid per business rules and whether to emit notifications/events upon success. **DirectoryCommandPort** exposes only domain-level operations such as **ensurePersonExists** and **replaceEmail**. The **LDAP adapter** builds DNs/filters, reads attributes, invokes **bind/modify**, classifies errors, and verifies outcomes. If a command ledger is needed, it belongs to the application orchestration layer; never let an LDAP mapper write SQL directly.

A command can produce these outcomes:

| Outcome | Definition |
| --- | --- |
| **APPLIED** | The current request wrote successfully under the verified conditions |
| **ALREADY_APPLIED** | Existing data already matches the requested target state |
| **CONFLICT** | The current entry differs from expected state or the update precondition no longer holds |
| **UNKNOWN_OUTCOME** | Insufficient evidence to determine whether the command was written after a network failure |
| **FAILED** | Deterministic failure, such as schema/ACL error or invalid input |

**APPLIED** and **ALREADY_APPLIED** can usually both be treated as success with respect to the *target state*. However, the application must still decide whether to emit events; do not automatically emit twice just because a retry callback sees two successful outcomes.

## 5. Designing Commands and Ports Independent of LDAP

Examples use Java 17 and Spring LDAP. **Public** classes/records belong in separate Java files; package names are illustrative.

~~~java
// application/DirectoryWriteOutcome.java
package com.example.directory.application;

public enum DirectoryWriteOutcome {
    APPLIED,
    ALREADY_APPLIED
}
~~~

~~~java
// application/CreatePersonCommand.java
package com.example.directory.application;

import java.util.UUID;

public record CreatePersonCommand(
        UUID commandId,
        String login,
        String surname,
        String displayName,
        String email
) {}
~~~

~~~java
// application/ReplaceEmailCommand.java
package com.example.directory.application;

import java.util.UUID;

public record ReplaceEmailCommand(
        UUID commandId,
        String login,
        String newEmail
) {}
~~~

~~~java
// application/DirectoryCommandPort.java
package com.example.directory.application;

public interface DirectoryCommandPort {
    DirectoryWriteOutcome ensurePersonExists(CreatePersonCommand command);
    DirectoryWriteOutcome replaceEmail(ReplaceEmailCommand command);
}
~~~

This contract contains no **javax.naming.Name**, **Attributes**, **DirContext**, **LdapTemplate**, or Spring LDAP exceptions. **commandId** represents the **business intent** and must remain unchanged when the same request is retried. A new command ID is used only for a new business request.

In this example, login is used as the RDN for clarity. Production systems must define whether logins may change or be reused. In systems with renames or OU moves, modification commands should generally target **DirectorySubject(sourceId, stableEntryId)**; the adapter resolves the current DN via **entryUUID** (OpenLDAP) or **objectGUID** (Active Directory). **A DN is not an immutable business key.**

Choosing the email value is input data; the application/domain layer must enforce edit permissions, syntax, and business policies. The adapter still validates minimal preconditions before calling the server.

## 6. Designing ensurePersonExists with LdapTemplate.bind

An entry-creation command can be designed as **create-if-absent with state verification**:

1. From **login**, the adapter safely builds a DN with **LdapNameBuilder** under the configured search base.
2. Look up the target entry. If it exists and the attributes **owned by the command** match, return **ALREADY_APPLIED**.
3. If it exists with conflicting data, report **CONFLICT** without overwriting.
4. If it does not exist, call **LdapTemplate.bind** to create the entry.
5. If two processes create concurrently, one may receive **NameAlreadyBoundException**. That process must **re-read and compare**, rather than treating every duplicate DN error as success.

Define an application error instead of letting callers catch Spring LDAP exceptions:

~~~java
// application/DirectoryCommandConflict.java
package com.example.directory.application;

public final class DirectoryCommandConflict extends RuntimeException {
    public DirectoryCommandConflict(String message) {
        super(message);
    }
}
~~~

The sample adapter below focuses on **entry-creation bind**; connection, authentication, and permission errors must be translated into application exceptions at the same boundary.

~~~java
// infrastructure/ldap/SpringLdapCreatePerson.java
package com.example.directory.infrastructure.ldap;

import com.example.directory.application.CreatePersonCommand;
import com.example.directory.application.DirectoryCommandConflict;
import com.example.directory.application.DirectoryWriteOutcome;
import java.util.Objects;
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

final class SpringLdapCreatePerson {

    private final LdapTemplate ldap;

    SpringLdapCreatePerson(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    DirectoryWriteOutcome execute(CreatePersonCommand cmd) {
        validate(cmd);
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", cmd.login())
                .build();

        Optional<PersonState> current = lookup(relativeDn);
        if (current.isPresent()) {
            return classifyExisting(current.get(), cmd);
        }

        try {
            ldap.bind(relativeDn, null, attributesFor(cmd));
            return DirectoryWriteOutcome.APPLIED;
        } catch (NameAlreadyBoundException concurrentCreate) {
            // Another request created the same DN: verify before confirming.
            return lookup(relativeDn)
                    .map(state -> classifyExisting(state, cmd))
                    .orElseThrow(() -> new DirectoryCommandConflict(
                            "Unable to verify entry after creation conflict"));
        }
    }

    private Optional<PersonState> lookup(Name dn) {
        try {
            return Optional.of(ldap.lookup(dn,
                    (ContextMapper<PersonState>) ctx -> {
                        DirContextOperations entry =
                                (DirContextOperations) ctx;
                        return new PersonState(
                                entry.getStringAttribute("uid"),
                                entry.getStringAttribute("sn"),
                                entry.getStringAttribute("cn"),
                                entry.getStringAttribute("mail"));
                    }));
        } catch (NameNotFoundException missingDn) {
            // Only treat missing entry at target DN as absent when OU/base
            // existence is verified by configuration and integration tests.
            return Optional.empty();
        }
    }

    private DirectoryWriteOutcome classifyExisting(
            PersonState state, CreatePersonCommand cmd) {
        boolean same = Objects.equals(state.login(), cmd.login())
                && Objects.equals(state.surname(), cmd.surname())
                && Objects.equals(state.displayName(), cmd.displayName())
                && Objects.equals(state.email(), cmd.email());
        if (!same) {
            throw new DirectoryCommandConflict(
                    "DN already exists with data different from command");
        }
        return DirectoryWriteOutcome.ALREADY_APPLIED;
    }

    private Attributes attributesFor(CreatePersonCommand cmd) {
        Attributes attrs = new BasicAttributes(true);
        Attribute types = new BasicAttribute("objectClass");
        types.add("top");
        types.add("person");
        types.add("organizationalPerson");
        types.add("inetOrgPerson");
        attrs.put(types);
        attrs.put("uid", cmd.login());
        attrs.put("sn", cmd.surname());
        attrs.put("cn", cmd.displayName());
        attrs.put("mail", cmd.email());
        return attrs;
    }

    private void validate(CreatePersonCommand cmd) {
        Objects.requireNonNull(cmd);
        Objects.requireNonNull(cmd.commandId());
        if (isBlank(cmd.login()) || isBlank(cmd.surname())
                || isBlank(cmd.displayName()) || isBlank(cmd.email())) {
            throw new IllegalArgumentException(
                    "Missing required directory person field");
        }
    }

    private boolean isBlank(String s) {
        return s == null || s.isBlank();
    }

    private record PersonState(
            String login, String surname,
            String displayName, String email) {}
}
~~~

Assumptions in this code:

- **ContextSource** sets the base DN to **dc=example,dc=org**; **relativeDn** passed to LdapTemplate does not repeat the base.
- The directory supports the **inetOrgPerson** schema with these attributes; **sn** and **cn** are required by the corresponding object classes.
- **ou=people** is managed outside the command; before operating, verify that this branch exists. A **NameNotFoundException** caused by a deleted OU must not be silently treated as an empty target entry ready to create.
- **Email, display name, and surname** are the values the command owns at creation time. If the organization has canonicalization rules, agree on comparison semantics; the snippet illustrates exact string equality.
- This is **part of an adapter**, without a full error-translation wrapper. ACL/schema/timeout errors must pass through a neutral error boundary; never leak Spring LDAP exceptions to the application.

**Read-before-bind is not an atomic operation.** Server-side DN uniqueness and catching **NameAlreadyBoundException** handle a race between two create commands, but they do not solve two identities sharing the same login under different DNs or a DN changing right after the check. If uniqueness of an attribute across the entire tree is required, design appropriate rules and server mechanisms rather than relying solely on a preflight query.

## 7. Designing Idempotent Modify with REPLACE_ATTRIBUTE

For updates, **setting an attribute to a specific value** is usually much easier to make state-idempotent than commands like "append a value" or "increment a counter."

Example: setting the email of an entry at its current DN:

~~~java
// infrastructure/ldap/SpringLdapReplaceEmail.java
package com.example.directory.infrastructure.ldap;

import com.example.directory.application.DirectoryWriteOutcome;
import java.util.Objects;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

final class SpringLdapReplaceEmail {
    private final LdapTemplate ldap;

    SpringLdapReplaceEmail(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    DirectoryWriteOutcome execute(Name relativeDn, String newEmail) {
        Objects.requireNonNull(relativeDn);
        if (newEmail == null || newEmail.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }

        String currentEmail = readEmail(relativeDn);
        if (Objects.equals(currentEmail, newEmail)) {
            return DirectoryWriteOutcome.ALREADY_APPLIED;
        }

        ModificationItem[] modifications = {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("mail", newEmail))
        };
        ldap.modifyAttributes(relativeDn, modifications);
        return DirectoryWriteOutcome.APPLIED;
    }

    private String readEmail(Name relativeDn) {
        return ldap.lookup(relativeDn,
                (ContextMapper<String>) ctx ->
                    ((DirContextOperations) ctx)
                            .getStringAttribute("mail"));
    }
}
~~~

This snippet illustrates a **set-to-value** command. In a full implementation, **relativeDn** should be resolved by the adapter from a **durable identifier** (such as **entryUUID**) or another trusted source rather than letting clients pass DNs directly. Restrict write permissions, validate emails per business rules, and translate technical exceptions into application errors.

**REPLACE_ATTRIBUTE** with the same value is typically idempotent with respect to the *final attribute value*. That does not mean it avoids updating **modifyTimestamp**, writing audit logs, triggering sync events, or causing internal server side effects each time the server processes the command. If the application must guarantee exactly-once effects, a separate mechanism is required.

### Choosing the Right Modification Type

| Command | Idempotency When Repeating Same Request | Handling Approach |
| --- | --- | --- |
| **REPLACE_ATTRIBUTE mail=X** | Usually idempotent on final **mail** value | Read and skip when already equal to X |
| **ADD_ATTRIBUTE member=DN** | Schema/server-dependent; may error "already exists" or duplicate effects | Use **ensureMembership** and check current membership |
| **REMOVE_ATTRIBUTE member=DN** | If the member is already absent, may return an error | Use **ensureAbsent** and verify state |
| **ADD_ATTRIBUTE** to a multi-valued attribute | Do not assume idempotency across all servers | Compare as value sets and control concurrent updates |
| **REMOVE_ATTRIBUTE** entire attribute | When the attribute is already absent, server may error | Define delete-if-present as a distinct command |
| **modify DN/rename** | Target name may already exist; source name disappears after first run | Read by stable ID, check current DN, and handle races |

**Do not convert every command into a ModificationItem array and blindly auto-retry.** Pre-checks, post-checks, and target-state definitions belong to each specific command.

## 8. The "Unknown Outcome" State After a Timeout

When a client receives an LDAP communication error, there are at least three possibilities:

1. The request never reached the server; **no change occurred**.
2. The request reached the server, the server **committed the write**, and the response was lost.
3. The server processed part of a multi-system flow before failing; for a **single LDAP modify on a single entry**, the server applies the set of modifications according to that operation's atomicity, yet effects in other systems remain separate.

You cannot infer that a request failed solely from a **CommunicationException**. For commands verifiable from final state, try **re-reading the entry** after the error:

~~~mermaid
flowchart TB
    START["Send LDAP command"]
    OK{"Successful response received?"}
    READ["Re-read state using stable identifier"]
    SAME{"State matches target?"}
    DIFF{"Conflicts with newer data?"}
    DONE["APPLIED / ALREADY_APPLIED"]
    CONFLICT["CONFLICT"]
    UNKNOWN["UNKNOWN_OUTCOME: reconciliation needed"]

    START --> OK
    OK -- "Yes" --> DONE
    OK -- "Timeout / lost response" --> READ
    READ --> SAME
    SAME -- "Yes" --> DONE
    SAME -- "No" --> DIFF
    DIFF -- "Yes" --> CONFLICT
    DIFF -- "Unclear / unreadable" --> UNKNOWN
~~~

**Avoid over-concluding:** seeing the target value on re-read tells you the **current state matches** the command, not necessarily that this specific request wrote it. Another actor might have written the same value. If auditing by command ID is required, store evidence and handle deduplication at the application layer.

Re-reads can also return stale data due to replication or replica lag. Verify whether the read endpoint has strong enough consistency for verification; if necessary, read from a writable server or suitably consistent source with bounded timeouts and retries. When verification is not possible, **UNKNOWN_OUTCOME** is a valid state requiring reconciliation—not a reason to resend the write indefinitely.

## 9. Idempotency Keys and the Command Ledger

If a command triggers emails, audits, integration events, or database writes in addition to LDAP, **LDAP state idempotency is not enough**. The application needs a **commandId** to recognize repetitions of a **business intent**.

An illustrative ledger table:

| Column | Meaning |
| --- | --- |
| **source_id** | Distinguishes directories or tenants |
| **command_id** | Stable UUID for the same request; unique together with source |
| **command_type** | CREATE_PERSON / REPLACE_EMAIL / ENSURE_GROUP_MEMBER |
| **payload_hash** | Hash of canonicalized payload; rejects reusing the same ID for a different payload |
| **status** | PENDING / APPLIED / UNKNOWN / REJECTED |
| **attempt_count** | Execution counter for monitoring |
| **updated_at** | Timestamp of last status update |
| **result_reference** | Business ID or entry identifier if needed |

Suggested flow:

~~~mermaid
sequenceDiagram
    actor Caller
    participant Handler as Application handler
    participant Ledger as SQL command ledger
    participant Adapter as Spring LDAP adapter
    participant Dir as LDAP directory

    Caller->>Handler: commandId + payload
    Handler->>Ledger: reserve(commandId, payloadHash)
    alt Duplicate ID, different payload
      Ledger-->>Handler: CONFLICT
      Handler-->>Caller: 409 / command error
    else Command already completed
      Ledger-->>Handler: APPLIED
      Handler-->>Caller: Previous result
    else PENDING or new
      Handler->>Adapter: ensure / replace
      Adapter->>Dir: bind or modify
      Dir-->>Adapter: response or timeout
      Adapter-->>Handler: APPLIED / ALREADY_APPLIED / UNKNOWN
      Handler->>Ledger: record outcome or mark for reconciliation
      Handler-->>Caller: classified outcome
    end
~~~

**Avoid holding an SQL transaction open while waiting on LDAP** whenever possible. You can reserve the command in a short transaction, execute LDAP, and record the outcome in another transaction. However, accept and handle the gap: if the application crashes after LDAP succeeds but before the ledger updates, the ledger remains **PENDING**. A reconciliation worker must inspect directory state and resolve it.

If multiple nodes can receive the same **commandId**, use a claim/lease mechanism or optimistic locking in the ledger to reduce concurrent execution. Even so, an expired lease and a slow LDAP request can still produce two overlapping executions; **the LDAP operation itself must still tolerate retries**. That is why combining a ledger with state comparison is necessary.

Canonicalization for **payload_hash** must be stable and consistent: multi-valued attribute order may be insignificant, Unicode/casing may follow specific matching rules, and passwords/secrets must never be logged. Never store plaintext credentials in the ledger. Checking only for a duplicate command ID is not enough; **the same ID with a different payload is an error**, never silently returning success.

## 10. Concurrent Updates: Idempotent Does Not Mean Immune to Lost Updates

Consider two email-change events:

1. Command A sets **mail=old@example.org**.
2. Newer Command B sets **mail=new@example.org**.
3. Due to a timeout or queue delay, Command A is retried after B.

If A uses **REPLACE_ATTRIBUTE** blindly, the final value reverts to the old email. A may still be idempotent with respect to itself, yet it **overwrites a newer change**.

Solutions depend on requirements:

- **Expected state / version:** the command can include **expectedEmail** or a version, and the adapter rejects if data already changed. However, **read-before-modify is not atomic**, so client-side checks alone are insufficient under concurrent updates.
- **LDAP assertion control (RFC 4528)** if supported by the server and API: requires the condition to hold at the exact moment the server executes the modify; test real server support and the error code when an assertion fails.
- **Per-subject serialized commands:** the application routes updates for the same entry through a sequential pipeline, though you must still account for external actors modifying LDAP.
- **Data-source ordering and event sequencing:** discard stale events using a trusted source version; do not assume **modifyTimestamp** provides an atomic compare-and-swap mechanism.
- **Post-write re-read and reconciliation** on lost responses; if a different state is observed, do not keep retrying without checking ordering.

If a command carries **expectedEmail**, a pre-write check is merely a *client-side optimistic check* unless backed by a **server-side** condition. For sensitive or high-contention data, define explicitly where atomicity is enforced.

## 11. Identifiers, DNs, Filters, and Schemas in Command Design

An LDAP entry is identified by its DN, for example:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

A DN can change on rename or OU move; a login can also change or be reused. Therefore, long-lived business commands should use **directory source + stable entry ID**, while the LDAP adapter resolves the **current DN**.

| Concern | Rule |
| --- | --- |
| Building a DN from login | Use **LdapNameBuilder**; never concatenate user data |
| Finding an entry by stable ID | Use **LdapQueryBuilder** with escaped filters and scoped search base |
| Changing DN / OU | Treat rename/modDN as a separate operation, not as REPLACE_ATTRIBUTE |
| Multi-valued attributes | Compare sets/identifiers per schema, independent of order |
| Binary attributes | Map **byte[]** explicitly; AD **objectGUID** cannot reuse OpenLDAP **entryUUID** string parsing |
| Optional attributes | Distinguish absent value, setting a new value, and removal |
| Server-managed attributes | Never write **entryUUID**, **modifyTimestamp**, or read-only operational attributes manually |

Example of building a DN and query in the infrastructure layer:

~~~java
import javax.naming.Name;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", userProvidedLogin)
        .build();

LdapQuery lookup = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(userProvidedLogin);
~~~

**DN escaping** and **LDAP filter escaping** follow two different grammars. Never use **split(",")** to parse a DN or **String.format("(uid=%s)", input)** to build a filter. The **ContextSource** base DN and relative search base must align to avoid querying the wrong branch.

## 12. Errors, Retries, and Outcome Classification

The command handler must separate deterministic failures from potential **unknown outcomes**:

| Case | Interpretation | Response |
| --- | --- | --- |
| **bind** succeeds | New entry created | **APPLIED**; process side effects via ledger/outbox if any |
| **NameAlreadyBoundException** | DN exists, contents unknown | Re-read; **ALREADY_APPLIED** if matching, **CONFLICT** if different |
| **modify** succeeds | Server confirmed operation | **APPLIED** |
| **REPLACE** sent when value already equals target | No write needed | **ALREADY_APPLIED** |
| **CommunicationException** or write timeout | May or may not have been written | **UNKNOWN_OUTCOME** until re-read and verified |
| Schema violation or invalid DN | Request invalid for directory | **FAILED**; fix data/schema |
| Service account bind error / missing ACL | Integration error | **FAILED** or await ops fix; do not hammer with retries |
| Assertion condition no longer holds | Value changed by another command | **CONFLICT**; do not overwrite |
| Directory unreadable after outage | Insufficient evidence | Keep **UNKNOWN_OUTCOME**; enqueue for reconciliation |

Exceptions **javax.naming.NamingException** and **org.springframework.ldap.NamingException** are handled exclusively inside the adapter/mapper and translated into neutral application errors such as **DirectoryUnavailable**, **DirectoryConflict**, and **DirectoryInvalidData**. **Never pass raw LDAP exceptions across the port or return them directly in a REST API.**

Retries must have **bounded attempt counts**, **timeouts**, **exponential backoff + jitter**, and observability. Do not apply the same retry policy to every operation. Schema/permission errors do not heal on retry. When a write outcome is unknown, prefer **state reconciliation**; avoid blindly retrying operations with non-idempotent effects.

## 13. Authentication BindRequest Separately: Do Not Retry Like Entry Creation

**LDAP authentication bind** is typically used to verify user credentials via **ContextSource.getContext(...)**, **LdapTemplate.authenticate(...)**, or **Spring Security LDAP** integration.

At the credential-check level, repeating the call may return the same **true/false** result while server state is unchanged. Yet the server may write **audit logs**, enforce **rate limits**, increment a **failed-login counter**, or **lock the account**. Therefore, **authentication bind must not be considered idempotent with respect to side effects**.

Specifically:

1. Never put passwords into the **command ledger**, shared payload hashes, message queues, or logs.
2. Never automatically retry failed binds caused by invalid credentials; that can trigger account lockout policies.
3. Distinguish **invalid credentials** from **directory unavailable** internally. Public responses must avoid revealing whether a user exists.
4. When authenticating with connection pooling, ensure bind state is never confused across principals. Only use pools compatible with TLS/StartTLS and your authentication mechanism.
5. For session establishment or token issuance, idempotency of **token/session creation** belongs to the application system, not the LDAP BindRequest itself.

Do not apply **ensurePersonExists** semantics to authentication. They are two processes with different impacts and security requirements even though both use the word "bind."

## 14. TLS, ContextSource, and Access Protection

The infrastructure layer manages connections through **ContextSource**, rather than letting application services open **DirContext** directly:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Important configuration practices for commands:

- **LDAPS** or **StartTLS** must verify certificates, hostnames, and the trust chain; never disable TLS checks to bypass configuration errors.
- Service accounts used for creating/modifying entries must have **least-privilege write permissions**, scoped to allowed OUs and attributes. Consider separating read-only and write accounts.
- **Connection/read timeouts**, pool limits, max search sizes, referral handling, and search scopes must be explicitly defined. Avoid holding SQL locks or transactions while waiting on LDAP network calls.
- With **StartTLS**, connection pooling must respect the TLS lifecycle. With user authentication binds, never mix connections carrying different authentication states.
- Command/audit logs should record only **commandId**, operation type, source ID, outcome, and needed correlation IDs. Do not log passwords, sensitive values, detailed DNs, or raw filters carelessly.

**Pooling does not make commands idempotent.** On the contrary, a misconfigured pool or dead connections can cause extra timeouts, increasing the need for reconciliation. Separate connection-error observability from schema errors and business conflicts.

## 15. Designing Reliable Tests

### 15.1. Application Unit Tests

The use case should depend only on **DirectoryCommandPort**. A fake port can count command invocations and return **APPLIED/ALREADY_APPLIED**; a fake ledger stores **commandId** and **payloadHash**. Tests should verify:

- Resending the same **commandId + payload** triggers business side effects (e.g., emitting a notification) only once per policy.
- Reusing the same **commandId** with a different payload is rejected.
- **UNKNOWN_OUTCOME** is not automatically treated as a confirmed success or confirmed failure.
- **CONFLICT** is not retried like a network error.
- The application layer does not import **javax.naming** or **org.springframework.ldap**.

### 15.2. LDAP Integration Tests for Entry-Creation Bind

Set up a test directory with a known schema and OU:

| Scenario | Expected Behavior |
| --- | --- |
| Entry does not exist; call **ensurePersonExists** | Creates exactly one entry with **objectClass**, **uid**, **sn**, **cn**, **mail** |
| Repeat exact command/data | **ALREADY_APPLIED**; no extra entry created |
| Duplicate DN with different **mail** or **uid** | **CONFLICT**; does not silently overwrite |
| Two requests create the same DN concurrently | No duplicate creation; losing request re-checks before returning |
| OU/base DN does not exist | Explicit configuration error; not mistaken for an absent user |
| Login contains commas, equals signs, or special characters | **LdapNameBuilder** builds a valid DN without escaping scope |
| Service account lacks ACL or schema is invalid | Error is classified; no infinite retries |
| Server drops response after creation | Reconciles entry to determine state or preserves **UNKNOWN_OUTCOME** |

### 15.3. LDAP Integration Tests for Modify

Verify these scenarios:

1. **REPLACE_ATTRIBUTE mail=X** returns applied once, then **ALREADY_APPLIED** if nothing else changed.
2. **ADD_ATTRIBUTE** and **REMOVE_ATTRIBUTE** on groups are designed as **ensure present / ensure absent**, not relying on repeated adds/removals succeeding.
3. An entry renamed or moved across OUs does not accidentally modify a new entry reusing the old DN.
4. Stale Command A retried after newer Command B does not unintentionally overwrite data when concurrency control is required.
5. Timeouts after server write are distinguished from timeouts before the server receives the request; re-read verification works in tests.
6. If using assertion controls or server-side versions, create a controlled race and prove a failed condition rejects the modification.
7. When multiple attributes are sent in one LDAP modify operation, verify the server applies the operation to the entry according to protocol and schema atomicity.

### 15.4. Ledger and Crash Recovery Tests

Simulate crashes at four points: after reserving in the ledger before calling LDAP; after LDAP succeeds before updating the ledger; during re-read after a timeout; and after updating the ledger before returning to the client. Verify the system can run **reconciliation** without sending duplicate notifications or creating incorrect entries.

Do not rely solely on counting mock method calls. You need integration tests against a real LDAP server or appropriate test container, because **NameAlreadyBoundException**, schemas, escaping, timeouts, and concurrency depend on actual server behavior.

## 16. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative Design |
| --- | --- | --- |
| Treating **LdapTemplate.bind** and authentication bind as the same | Wrong retry logic, risk of account lockout | Separate create-entry commands from authentication |
| Catching **NameAlreadyBoundException** and returning success | DN may belong to another object/data | Re-read and compare command-owned attributes |
| Retrying every **modify** after a timeout | Write may already have succeeded | Reconcile state and use idempotent operations |
| Checking before modifying and assuming no race exists | Concurrent updates overwrite data | Server-side assertions, locking, or appropriate serialization |
| Using DN or email as an immutable identity | Renames, OU moves, or reused values break links | Stable ID + directory source |
| Marking ledger **APPLIED** before receiving/verifying LDAP | Crashes create false success records | Ledger states **PENDING/UNKNOWN**, reconcile |
| Holding an SQL transaction open across an LDAP call | Increases lock contention and connection hold time | Short transactions, idempotent processing |
| Returning previous result for same commandId with new payload | Hides differing operations and corrupts data | Unique commandId + payload hash verification |
| Letting NamingException cross the port | Business logic couples to Spring/JNDI | Neutral exceptions and outcomes |
| Ignoring TLS and service-account ACLs | Credential exposure or overly broad write permissions | Valid LDAPS/StartTLS, least-privilege principle |

## 17. Practice Exercise

An application syncs employees from HR to OpenLDAP. HR may redeliver the same event due to an unstable network. When a new employee appears, the application must create an LDAP entry; when their email changes, it must update the **mail** attribute. Occasionally the LDAP server processes the write but the client times out, and events for the same employee can arrive out of order.

Complete the following:

1. Design two commands **EnsurePersonExists** and **ReplaceEmail** with **commandId** and outcome contract **APPLIED / ALREADY_APPLIED / CONFLICT / UNKNOWN_OUTCOME**.
2. Define the entry DN and durable ID to prevent account mix-ups when an employee moves OUs. Use **LdapNameBuilder** and **LdapQueryBuilder**, with no DN/filter string concatenation.
3. Implement an **LdapTemplate.bind** adapter that creates the entry if absent; when encountering a duplicate DN, compare command-owned attributes before deciding the outcome.
4. Design the email **modify** operation to verify target state and handle stale commands arriving after newer commands using a verifiable concurrency-control mechanism.
5. Design an SQL ledger for deduplication and outline recovery if a crash happens after LDAP writes but before the ledger records **APPLIED**.
6. Write a test suite covering concurrent creation, post-write timeout, duplicate events, out-of-order events, schema errors, invalid TLS/certificates, missing ACLs, and authentication bind retries.

Before shipping to production, verify four independent guarantees: **final entry state**, **duplicate command handling**, **concurrent update conflicts**, and **non-LDAP side effects**. Solving only one of the four does not qualify as *fully idempotent commands*.

**Conclusion:** designing idempotent commands for **entry-creation bind** and **attribute modify** starts from the semantics of each operation, target state, and how to prove outcomes after network errors. Spring LDAP handles **bind**, **modify**, and entry re-reads; the application adds an outcome contract, command IDs, conflict policies, and reconciliation. **Authentication bind** is a distinct case carrying login-counter and account-lockout risks, and must never be retried like an entry-creation command.
