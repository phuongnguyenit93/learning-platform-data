# Coordinating LDAP with JDBC and Comparing Integration Capabilities by Version

> **Chapter:** Compensating Transactions  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP using the repository model and mapping hierarchical entries to Java objects. Learners understand DNs, objectClass, schemas, repository/LdapTemplate queries, CRUD, safe filters, connection security, and directory testing.

An employee management workflow frequently updates both a relational database and LDAP. For example, when creating an employee account, the application might insert a record into a JDBC table, create a user entry in LDAP, add the user to several groups, and emit an event for other systems to synchronize.

The difficulty is that JDBC and LDAP have different transaction mechanisms. JDBC has local transactions managed by the database. The LDAP protocol does not define a general ACID transaction across Add, Modify, Delete, and ModifyDN operations. Spring LDAP provides **compensating transactions** on the client side to attempt undoing LDAP changes. Some older versions also had a mechanism to combine LDAP and JDBC in a single logical transaction, but that mechanism was not XA/2PC and was removed in Spring LDAP 4.0.

Therefore, before choosing an integration approach, answer three questions:

1. Which versions of Spring LDAP and Spring Data LDAP is the application using?
2. Is the required guarantee a local transaction, best-effort compensation, or durable synchronization between two resources?
3. If the process stops after one resource has committed, how will the system retry, reconcile, or compensate?

This lesson covers version-specific limitations, configuring standalone LDAP transactions, reading legacy JDBC integration APIs, and designing outbox/saga patterns suited for modern Spring Data LDAP applications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a method annotated with [@Transactional] does not automatically create an ACID transaction spanning JDBC and LDAP.
2. Distinguish JDBC transactions, LDAP compensating transactions, legacy combined logical transactions, and XA/JTA.
3. Describe how [ContextSourceTransactionManager] records state and executes compensating operations.
4. Configure standalone LDAP transactions using [ContextSourceTransactionManager] and [TransactionAwareContextSourceProxy].
5. Compare [ContextSourceAndDataSourceTransactionManager] between Spring LDAP 3.3 and 4.0+.
6. Understand why the legacy JDBC/LDAP combined mechanism lacked two-phase commit and did not support nested transactions.
7. Choose outbox, saga/compensation, or post-commit callbacks according to consistency requirements.
8. Design idempotency, retries, unknown outcomes, reconciliation, and checkpoints.
9. Manage versions with Spring Boot BOM / Spring Data Release Train BOM and the dependency graph.
10. Test failure windows when JDBC and LDAP succeed or fail independently.

## 2. Real-World Scenario: One Business Workflow, Two Storage Systems

Suppose an application creates a new employee. Employee profile records live in JDBC; authentication accounts and group memberships live in LDAP.

~~~text
                 Create Employee API
                        |
                        v
                EmployeeService
                  /          \
                 v            v
           JDBC database    LDAP directory
           employee row     user entry + groups
~~~

Data can be partitioned as follows:

| Data | Storage Location | Example |
|---|---|---|
| Employee ID, department, contract status | JDBC | employee_id, department_id |
| Authentication info, DN, directory attributes | LDAP | uid, cn, mail, userPassword |
| Group membership | LDAP | member, uniqueMember |
| Sync status | JDBC | provisioning_status |
| Event to synchronize | JDBC outbox | EmployeeCreated |

A naive flow might be:

1. INSERT employee into JDBC.
2. Create LDAP entry for the employee.
3. Add DN to group.
4. Mark the employee as provisioned successfully.

If step 1 succeeds but step 2 fails, the two systems are out of sync. If step 2 succeeds while step 1 rolls back, LDAP can hold an orphan account with no JDBC record. If step 3 fails, the user exists without group privileges. If the client times out after sending AddRequest, the application does not even know whether the server created the entry.

This is the **dual-write** problem: a single business operation writing to two resources with separate commit boundaries.

## 3. JDBC Transactions Do Not Automatically Cover LDAP

In Spring, [@Transactional] is coordinated by a [PlatformTransactionManager]. If a bean is configured with [DataSourceTransactionManager], that transaction manages the JDBC connection. [LdapTemplate] calls inside the same method are not automatically enlisted into the JDBC transaction.

~~~java
@Service
public class EmployeeService {

    private final JdbcTemplate jdbcTemplate;
    private final LdapTemplate ldapTemplate;

    public EmployeeService(
            JdbcTemplate jdbcTemplate,
            LdapTemplate ldapTemplate) {
        this.jdbcTemplate = jdbcTemplate;
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional
    public void createEmployee(Employee employee) {
        jdbcTemplate.update(
                "insert into employee(id, name) values (?, ?)",
                employee.id(), employee.name());

        // LDAP calls do not automatically become part of the JDBC transaction.
        ldapTemplate.bind(
                employee.dn(),
                null,
                employee.attributes());
    }
}
~~~

If the method throws an exception after the LDAP call, the JDBC transaction can roll back. However, the LDAP operation is not managed by the JDBC transaction manager, so the LDAP entry may still remain.

Conversely, choosing [ContextSourceTransactionManager] as the transaction manager manages LDAP operations via compensation; it does not automatically manage JDBC transactions.

When an application has multiple transaction managers, specify the matching manager explicitly:

~~~java
@Transactional(transactionManager = "jdbcTransactionManager")
public void updateRelationalData() {
    // JDBC transaction only.
}

@Transactional(transactionManager = "ldapTransactionManager")
public void updateDirectoryData() {
    // LDAP compensating transaction only.
}
~~~

Do not place these two annotations on two methods and assume Spring merges them into a distributed transaction. Calling a method with another transaction manager from inside an active transaction does not create XA enlistment either.

## 4. Distinguishing Four Transaction Mechanisms

| Mechanism | Managed By | Scope | Main Limitation |
|---|---|---|---|
| JDBC local transaction | Database + JDBC transaction manager | One JDBC resource | Does not include LDAP |
| LDAP compensating transaction | Spring LDAP on client | LDAP operations via transaction-aware context | No server-side isolation/atomicity; rollback uses compensating ops |
| Legacy JDBC + LDAP logical transaction | Spring LDAP manager combining JDBC manager | One flow coordinating two resources | Not XA/2PC; outcomes can be indeterminate |
| XA/JTA distributed transaction | JTA coordinator and XA resource managers | XA-capable resources | Requires resources with genuine XA support and 2PC setup |

### What Conditions Do XA and JTA Require?

JTA does not automatically turn every client into an XA resource. For a resource to join two-phase commit, a resource manager must expose an XA interface and the transaction coordinator must enlist it.

Spring LDAP explicitly documents that its JDBC/LDAP support **is not an XA transaction**. The LDAP server does not vote in a prepare phase, so there is no two-phase commit guaranteeing both resources commit or roll back together.

Never call a logical transaction a "distributed atomic transaction" simply because both calls sit inside one [@Transactional] method.

## 5. LDAP Transactions: Core Operations and Experimental Extensions

Core LDAP operations such as Add, Modify, Delete, ModifyDN, and Search are not automatically bundled into multi-entry transactions like JDBC. However, note that RFC 5805 defines an **LDAP Transactions extension** at Experimental status. This extension adds Start Transaction, End Transaction, and the Transaction Specification control to group multiple update operations into a directory-server transaction.

RFC 5805 is not an Internet Standards Track specification. A server supports it only if it implements the extension and advertises the corresponding OIDs in the Root DSE. You cannot assume every LDAP server or client library supports it. Spring LDAP's [ContextSourceTransactionManager] is a client-side compensating mechanism; it is not an RFC 5805 client implementation.

Example:

~~~text
LDAP AddRequest user
LDAP ModifyRequest user attributes
LDAP ModifyRequest group member
~~~

If a client sends individual operations outside a server-supported transaction extension, each operation is processed independently. If the third operation fails, the previous two may already be applied.

If a directory advertises RFC 5805, a client can inspect these values in the Root DSE:

| Root DSE Attribute | OID | Meaning |
|---|---|---|
| supportedExtension | 1.3.6.1.1.21.1 | Start Transaction |
| supportedControl | 1.3.6.1.1.21.2 | Transaction Specification control |
| supportedExtension | 1.3.6.1.1.21.3 | End Transaction |

Even when a server supports RFC 5805, that transaction covers only LDAP operations per the extension's semantics. It does not enlist JDBC or create an XA transaction across JDBC/LDAP. The extension also carries limits such as no nested transactions and binding the transaction ID to the LDAP association. Verify server and client capabilities before relying on it.

Spring LDAP provides a client-side transaction layer. [ContextSourceTransactionManager] records needed info before changes and attempts to restore state on rollback. The LDAP server has no knowledge that those operations belong to one Spring transaction.

That implies:

- No isolation like database transactions.
- Other clients can still read/write entries while the transaction runs.
- If the connection drops, the client may not know whether the last operation applied.
- Compensation can fail due to ACLs, schema, modified entries, or server unavailability.
- A delayed compensation can conflict with valid edits from another client.

## 6. How Do Spring LDAP Compensating Transactions Work?

[ContextSourceTransactionManager] is a [PlatformTransactionManager] for LDAP. It collaborates with [TransactionAwareContextSourceProxy] to keep the same [DirContext] within the transaction scope and record modifying operations.

Supported operations include:

- [bind]
- [unbind]
- [rebind]
- [rename]
- [modifyAttributes]

For each operation, Spring LDAP stores enough information to construct a compensating operation. For example:

| Initial Operation | Prepare / Commit | Compensation on Rollback |
|---|---|---|
| bind | Create entry at DN | unbind newly created DN |
| rename | Rename from old DN to new DN | rename back to old DN |
| modifyAttributes | Execute ModificationItems | Send reverse ModificationItems |
| unbind | Record DN, move entry to temporary DN | Rename entry from temporary DN back to old DN |
| rebind | Move old entry to temporary DN, bind new data | Restore original entry from temporary DN |

Some operations need a temporary DN because the directory does not always return every attribute required to recreate an entry after deletion. Spring LDAP provides [TempEntryRenamingStrategy] to determine the temporary location.

### Two Temporary DN Renaming Strategies

- [DefaultTempEntryRenamingStrategy] appends a suffix to the entry's RDN in the same subtree.
- [DifferentSubtreeTempEntryRenamingStrategy] moves the temporary entry into a separate pre-existing subtree.

For recursive deletes or subtree operations, the default strategy may fail because a parent entry cannot be renamed while it still has children. Choose the different-subtree strategy per Spring LDAP documentation and test against a real directory.

## 7. Configuring Standalone LDAP Transactions

The primary example below uses the [ContextSourceTransactionManager] constructor available since Spring LDAP 4.1. The transaction manager receives the **target ContextSource**, while LdapTemplate uses a [TransactionAwareContextSourceProxy]. The proxy lives in package [org.springframework.ldap.transaction.compensating.manager].

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.EnableTransactionManagement;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;

@Configuration
@EnableTransactionManagement
public class LdapTransactionConfiguration {

    @Bean
    ContextSourceTransactionManager ldapTransactionManager(
            @Qualifier("targetContextSource") ContextSource target) {

        return new ContextSourceTransactionManager(target);
    }

    @Bean
    ContextSource transactionAwareContextSource(
            @Qualifier("targetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean
    LdapTemplate ldapTemplate(
            @Qualifier("transactionAwareContextSource")
            ContextSource transactionAwareContextSource) {
        return new LdapTemplate(transactionAwareContextSource);
    }
}
~~~

In Spring LDAP 3.3 through 4.0, the constructor accepting ContextSource did not exist yet. Equivalent code on those versions uses the no-argument constructor and [setContextSource(target)]. Starting in 4.1, the constructor was added and the setter deprecated; prefer the constructor on 4.1+.

In this configuration:

- [targetContextSource] is the target ContextSource configured with URL, base DN, bind credentials, and TLS.
- The transaction manager receives the target ContextSource via its constructor (or [setContextSource] on older versions).
- LdapTemplate uses the transaction-aware proxy so write operations are recorded.
- Never create a second LdapTemplate pointing directly to the target ContextSource for the same transactional flow.
- Repositories and services must use the properly configured LdapTemplate.

A service can select the LDAP transaction manager:

~~~java
@Service
public class DirectoryAccountService {

    private final LdapTemplate ldapTemplate;

    public DirectoryAccountService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createAccount(AccountEntry account) {
        ldapTemplate.create(account);
        // Additional LDAP operations can run within the same transaction.
    }
}
~~~

This transaction is **exclusively for LDAP operations**. If the same business method also writes to JDBC, this transaction manager does not cover JDBC automatically.

### When Should You Use It?

Suitable when a use case involves multiple interdependent LDAP operations, such as:

- Creating an entry and then assigning additional attributes.
- Renaming a DN and updating related attributes in the same directory.
- Running multiple LDAP operations where you want Spring LDAP to attempt recovery if a later step fails.

Avoid enabling it just to wrap a single isolated operation if compensation is unneeded. Transaction support adds recording operations and overhead.

## 8. Comparing JDBC Integration Across Spring LDAP Versions

JDBC integration capabilities changed significantly across recent major releases. Always check the **Spring LDAP version**, rather than inferring from the Spring Data LDAP version.

| Spring LDAP | LDAP Compensating Transaction | Combined LDAP + JDBC Manager | Notes |
|---|---|---|---|
| 1.2.x onward | Has [ContextSourceTransactionManager] | Has [ContextSourceAndDataSourceTransactionManager] | Client-side mechanism, not XA |
| 2.x | Yes | Yes | Uses transaction namespace or Java config per version API |
| 3.0–3.2.x | Yes | Yes | Still a logical transaction, no 2PC |
| 3.3.x | Yes | Present, but deprecated | Javadoc advises against combining two non-XA managers |
| 4.0.x onward | Yes | **Removed** | Combined JDBC APIs based on older Spring Framework were removed |
| Current 4.2.0 | Yes | No legacy combined JDBC manager | Use outbox/saga or dedicated coordination |

In Spring LDAP 4.1+, [ContextSourceTransactionManager] gained a constructor taking ContextSource directly; [setContextSource] was deprecated to encourage constructor injection. That is an API change on the standalone LDAP manager, distinct from removing the combined JDBC manager in 4.0.

Key milestones to remember:

- [ContextSourceAndDataSourceTransactionManager] existed since Spring LDAP 1.2.
- In Spring LDAP 3.3, this class was deprecated. The Javadoc states clearly that combining two non-XA transaction managers is a bad idea; there is no two-phase commit, and commit/rollback can yield unexpected results.
- Spring LDAP 4.0 removed [ContextSourceAndDataSourceTransactionManager] and [ContextSourceAndHibernateTransactionManager] because they depended on APIs removed from Spring Framework 7.
- The LDAP-only [ContextSourceTransactionManager] remains in Spring LDAP 4.x.

**When upgrading from 3.3 to 4.x:** locate and remove [data-source-ref] or [session-factory-ref] settings from the LDAP transaction manager. Replace them with an outbox/saga design or an appropriate consistency pattern. Upgrading dependencies without auditing transaction configs can break compilation or startup.

## 9. The Legacy Combined JDBC/LDAP Manager Was Not XA

In Spring LDAP 3.3.x, [ContextSourceAndDataSourceTransactionManager] could manage a logical transaction combining JDBC and LDAP. However, the class is deprecated and lacks XA/2PC.

Per Spring LDAP documentation, on commit:

1. The LDAP portion executes first.
2. If the LDAP commit fails, the system can roll back the JDBC portion.
3. JDBC is managed by [DataSourceTransactionManager]'s mechanism.
4. Nested transactions are not supported.

This is not an absolute atomic guarantee. If LDAP committed successfully yet JDBC commit fails or the process loses connectivity at an indeterminate point, the two resources can still diverge. Because the LDAP server does not participate in prepare/vote, the coordinator cannot ask LDAP whether it is ready to commit.

The 3.3 Javadoc marks this class deprecated and warns there is no two-phase commit. Spring LDAP 4.0 removed the class.

### Historical XML Configuration for 3.3.x

For legacy systems still running Spring LDAP 3.3.x, documentation describes the [data-source-ref] attribute on the transaction-manager element:

~~~xml
<ldap:transaction-manager data-source-ref="dataSource">
    <ldap:default-renaming-strategy />
</ldap:transaction-manager>

<tx:annotation-driven />
~~~

This configuration is **for reading/maintaining legacy systems**, not a recommended pattern for new applications. Do not copy this configuration into Spring LDAP 4.0+, where JDBC integration has been removed.

Never subclass [AbstractPlatformTransactionManager] yourself to glue JDBC and LDAP together and call it XA. If you build custom coordination, you must explicitly design commit ordering, compensation, unknown outcomes, retries, and reconciliation.

## 10. Architecture Selection Matrix by Requirement

| Requirement | Suitable Approach | Guarantees and Trade-Offs |
|---|---|---|
| Only multiple interdependent LDAP operations | ContextSourceTransactionManager | Attempts to compensate LDAP operations on rollback |
| JDBC write is primary data; LDAP is a synchronized projection/account | Transactional Outbox | JDBC + durable event in one local transaction; LDAP updated eventually |
| Multi-step orchestration with undo actions | Saga/Compensation | Tracks workflow progress; needs idempotency and failed-compensation handling |
| Best-effort post-JDBC notification where rare loss is acceptable | TransactionSynchronization / AFTER_COMMIT | Best-effort; process may die before callback runs |
| Strict cross-resource atomicity | Use XA only when every resource genuinely supports XA | Spring LDAP's LDAP support does not provide XA |
| Legacy system running 3.3.x | Evaluate legacy combined manager and plan migration | Deprecated API, no 2PC; do not expand usage |

For most modern Spring Data LDAP systems, a **JDBC outbox + idempotent LDAP consumer** is easier to operate when JDBC is the system of record and LDAP is the synchronized identity store.

## 11. Transactional Outbox: Writing Data and Events in One JDBC Transaction

An outbox bridges the gap between "database write succeeded" and "sending the LDAP update request."

Inside a single JDBC transaction, the application writes:

1. The employee row.
2. Initial provisioning state.
3. An event row in the outbox table.

All three commit or roll back together in JDBC. A separate worker later reads the outbox and updates LDAP.

~~~mermaid
flowchart TD
    API["Create Employee API"]
    TX["JDBC transaction"]
    EMP["INSERT employee"]
    OUT["INSERT outbox event"]
    COMMIT["COMMIT JDBC"]
    WORKER["Outbox worker"]
    CLAIM["Claim event + lease"]
    LDAP["Idempotent LDAP operation"]
    DONE["Mark event succeeded"]
    RETRY["Schedule retry / dead letter"]

    API --> TX
    TX --> EMP
    TX --> OUT
    EMP --> COMMIT
    OUT --> COMMIT
    COMMIT --> WORKER
    WORKER --> CLAIM
    CLAIM --> LDAP
    LDAP -->|success| DONE
    LDAP -->|temporary failure| RETRY
    RETRY --> WORKER
~~~

If JDBC rolls back, the outbox event rolls back too, so the worker never sees an uncommitted event. If JDBC commits successfully before the worker runs, the event persists safely for later processing.

An outbox does not create a transaction across JDBC and LDAP. It durably persists the sync intent alongside the source data, enabling retries and reconciliation.

## 12. Outbox Table Design

Example SQL schema in PostgreSQL syntax:

~~~sql
create table employee (
    id              varchar(64) primary key,
    display_name    varchar(255) not null,
    email           varchar(255) not null,
    provisioning_status varchar(32) not null
);

create table outbox_event (
    event_id        uuid primary key,
    aggregate_id    varchar(64) not null,
    event_type      varchar(100) not null,
    payload         jsonb not null,
    status          varchar(24) not null,
    attempts        integer not null default 0,
    next_attempt_at timestamptz not null default now(),
    lease_owner     varchar(128),
    lease_until     timestamptz,
    created_at      timestamptz not null default now(),
    completed_at    timestamptz,
    last_error_code varchar(100),
    last_error      text
);

create index outbox_ready_idx
    on outbox_event(status, next_attempt_at, created_at);
~~~

Suggested statuses:

| Status | Meaning |
|---|---|
| PENDING | Waiting for a worker to process |
| PROCESSING | Claimed by a worker and currently running |
| SUCCEEDED | LDAP verified to match target state |
| RETRY | Transient error, awaiting retry |
| DEAD | Exceeded retry policy; requires operator handling |

Never store LDAP passwords or credentials in the payload. Events should contain only business IDs and minimal data needed for the worker to build the required DN/attributes. If payloads contain personal data, enforce proper access control, encryption, and retention policies.

## 13. Writing JDBC and Outbox in One Transaction

Example service executing JDBC only:

~~~java
@Service
public class EmployeeCommandService {

    private final JdbcTemplate jdbcTemplate;
    private final ObjectMapper objectMapper;

    public EmployeeCommandService(
            JdbcTemplate jdbcTemplate,
            ObjectMapper objectMapper) {
        this.jdbcTemplate = jdbcTemplate;
        this.objectMapper = objectMapper;
    }

    @Transactional(transactionManager = "jdbcTransactionManager")
    public UUID createEmployee(CreateEmployeeCommand command) {
        UUID eventId = UUID.randomUUID();

        jdbcTemplate.update(
                """
                insert into employee
                    (id, display_name, email, provisioning_status)
                values (?, ?, ?, ?)
                """,
                command.employeeId(),
                command.displayName(),
                command.email(),
                "PENDING");

        String payload = serialize(
                new EmployeeCreatedPayload(
                        command.employeeId(),
                        command.displayName(),
                        command.email()));

        jdbcTemplate.update(
                """
                insert into outbox_event
                    (event_id, aggregate_id, event_type, payload, status)
                values (?, ?, ?, cast(? as jsonb), ?)
                """,
                eventId,
                command.employeeId(),
                "EmployeeCreated",
                payload,
                "PENDING");

        return eventId;
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                    "Cannot serialize outbox event", ex);
        }
    }
}

public record EmployeeCreatedPayload(
        String employeeId,
        String displayName,
        String email) {
}
~~~

Key points:

- The employee row and outbox event are inside the same JDBC transaction.
- If serialization or the outbox INSERT fails, the employee row rolls back too.
- A stable event ID tracks processing attempts and audits.
- Workers only see the event after JDBC commits.
- The example uses PostgreSQL JSONB syntax; for other databases, adapt the column type/cast to your dialect.

Never invoke LDAP inside this JDBC transaction. Calling LDAP before JDBC commits reintroduces dual-write hazards and defeats the outbox pattern.

## 14. Claiming Events and Calling LDAP Outside the JDBC Transaction

Workers must avoid two instances processing the same event simultaneously. A common strategy is claiming events with a lease:

1. In a short JDBC transaction, select due PENDING/RETRY events.
2. Write PROCESSING, `lease_owner`, and `lease_until`.
3. Commit the claim transaction.
4. Call LDAP outside any JDBC transaction.
5. If LDAP reaches the target state, open a new transaction to mark SUCCEEDED.
6. On transient error, open a new transaction to record RETRY and `next_attempt_at`.

Never hold a JDBC row lock while waiting for an LDAP network response. Leases allow another worker to take over if the original worker dies or its lease expires.

Pseudo-code:

~~~java
public void process(OutboxEvent event) {
    try {
        ldapProvisioner.ensureEmployeeExists(
                event.employeeId(),
                event.displayName(),
                event.email());

        outboxWriter.markSucceeded(event.eventId());
    } catch (TemporaryDirectoryException ex) {
        outboxWriter.scheduleRetry(
                event.eventId(),
                nextBackoff(event.attempts()),
                classify(ex));
    } catch (PermanentDirectoryException ex) {
        outboxWriter.markDead(
                event.eventId(),
                classify(ex));
    }
}
~~~

[outboxWriter] methods run short, independent JDBC transactions. [ldapProvisioner] executes LDAP operations outside any JDBC transaction.

### Why Are Leases Needed?

If a worker dies after claiming an event but before calling LDAP, the event must not be stranded. Once the lease expires, another worker can reclaim it.

If the old worker continues running after its lease expires, two workers could call LDAP concurrently. Thus leases reduce duplication but do not replace idempotency. Check lease owner/version before writing completion so a stale worker cannot overwrite newer state.

## 15. LDAP Operations Must Be Idempotent

Outboxes typically provide at-least-once delivery: an event can be processed more than once. Therefore, LDAP operations need retry-safe semantics.

For example, suppose the goal is "entry has uid=lan, mail=lan@example.org, and employeeStatus=active." The worker should **ensure desired state**:

1. Search for the entry by stable business key within a controlled base.
2. If missing, create the entry.
3. If present, compare and update only required attributes.
4. If the DN exists but belongs to a different business identity, stop and report a conflict.
5. Mark the event succeeded only after verifying the target state.

Example table:

| Operation | When Is Retry Safe? | How to Design |
|---|---|---|
| Add entry | DN absent; previous attempt may have succeeded | On `entryAlreadyExists`, re-read and compare business ID/desired state |
| Replace attribute | Target value is deterministic with no extra side effects | Write the same value again, then verify |
| Add value to group | Value may have been added on previous attempt | Read/reconcile membership or handle `attributeOrValueExists` per contract |
| Delete entry | Goal is entry absence | `noSuchObject` can indicate target state already reached |
| Rename DN | Target DN may have been created previously | Inspect both source DN and target DN before retrying |

Never catch every exception and ignore it. For example, an existing target DN belonging to another user is not an idempotent success.

If the directory supports custom attributes, you can store an event/version marker for reconciliation; however, design the schema and permissions properly. Never add arbitrary markers to standard objectClasses.

## 16. Unknown Outcome: A Timeout Does Not Prove LDAP Did Not Write

A tricky scenario:

1. Client sends AddRequest.
2. LDAP server creates the entry.
3. Server sends response, but the connection drops before the client receives it.
4. Client receives a timeout/communication exception.

The application does not know for sure whether AddRequest succeeded. This is an **unknown outcome**.

How to handle it:

- Do not blindly retry assuming "exception means nothing was written."
- Re-read by business key / target DN.
- Compare attributes against desired state.
- If the entry matches, mark the event completed.
- If the entry is absent, retry.
- If the DN exists with different data, route to conflict/reconciliation.

Likewise, if ModifyRequest times out, re-read attributes before resending. If DeleteRequest times out, check whether the entry still exists.

## 17. Backoff, Retries, and Dead-Lettering

Do not retry constantly at fixed intervals, as that can overload a struggling LDAP server.

Example exponential backoff with jitter:

~~~java
Duration nextBackoff(int attempts) {
    int exponent = Math.min(attempts, 8);
    long baseMillis = 1_000L * (1L << exponent);
    long cappedMillis = Math.min(baseMillis, 300_000L);

    long jitter = ThreadLocalRandom.current()
            .nextLong(0, Math.max(1, cappedMillis / 4));

    return Duration.ofMillis(cappedMillis + jitter);
}
~~~

This is illustrative; production needs maximum attempts, total retry duration limits, and error classification policies.

Error classification:

| Error Category | Examples | Handling |
|---|---|---|
| Transient | LDAP unavailable, timeout, connection reset | Retry with backoff |
| Rate/limit | Server busy, admin limit, throttling | Lower concurrency, retry later |
| Permanent data error | Invalid attribute, schema violation | DEAD, fix data/schema |
| Business conflict | DN belongs to a different business ID | Manual reconciliation |
| Access permissions | Insufficient access rights | Fail fast without retrying, inspect ACLs |
| Unknown outcome | Timeout after write | Read-after-timeout and reconcile |

DEAD events require dashboards, alerts, and controlled replay workflows. Never delete failed events immediately after exceeding retries; retain enough data to diagnose and repair state.

## 18. Compensation and Sagas

An outbox solves eventual synchronization. Some workflows require multi-step orchestration with compensating actions when a step fails. That is where sagas fit.

Account creation steps example:

| Step | Action | Possible Compensation |
|---|---|---|
| 1 | Create employee record in JDBC | Mark record CANCELLED or delete per policy |
| 2 | Create LDAP user | Delete LDAP user if confirmed owned by current operation |
| 3 | Add user to group | Remove newly added membership |
| 4 | Emit event to other systems | Emit revocation/compensating event if supported by business rules |

The saga persists per-step state. If step 3 fails, the orchestrator decides whether to retry step 3 or compensate steps 2 and 1.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> JdbcCommitted: Write employee + outbox
    JdbcCommitted --> LdapCreated: Create/reconcile LDAP user
    LdapCreated --> GroupAssigned: Assign group
    GroupAssigned --> Completed
    LdapCreated --> RetryGroup: Transient group update error
    RetryGroup --> GroupAssigned: Retry succeeded
    LdapCreated --> Compensating: Permanent error
    Compensating --> Cancelled: LDAP/JDBC compensation succeeded
    Compensating --> NeedsReconciliation: Compensation failed
    NeedsReconciliation --> Completed: Manual reconciliation/fix
    NeedsReconciliation --> Cancelled: Compensation completed
    Completed --> [*]
    Cancelled --> [*]
~~~

### Compensation Is Not a Perfect Rollback

A compensation is a new business operation to bring the system to an acceptable state. It does not erase history and does not always reverse the exact original operation.

For example:

- Deleting an LDAP user can fail due to ACLs or because another system already updated the user.
- Removing a membership can strip a valid change just made by another admin if the app cannot tell who added the value.
- Restoring an old attribute can overwrite someone else's newer edit.
- Already-sent emails or emitted notifications cannot be completely "unsent."

Compensation designs must record operation ID, business owner, before/after values, and preconditions to compensate only if the current state was still created by that workflow.

## 19. Is @TransactionalEventListener(AFTER_COMMIT) Enough?

Spring supports callbacks after transaction commit, for example:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onEmployeeCreated(EmployeeCreated event) {
    ldapProvisioner.ensureEmployeeExists(event.employeeId());
}
~~~

This is convenient for running side effects after JDBC commit. However, an in-process callback is not a durable outbox.

Failure window:

~~~text
JDBC commit succeeds
        |
        v
Process crashes before callback runs
        |
        v
No durable event left to retry
~~~

Use `AFTER_COMMIT` when the side effect is best-effort, can be regenerated from another source, or temporary loss is acceptable.

If creating the LDAP account is mandatory, write the event to an outbox inside the same JDBC transaction. A callback can wake the worker early, while the outbox remains the durable source of truth.

## 20. Transaction Synchronization Does Not Replace an Outbox

[TransactionSynchronizationManager] allows registering callbacks into the active transaction lifecycle. It is useful for running pre/post-commit hooks or resource cleanup.

However, synchronization:

- Does not make LDAP a JDBC resource.
- Does not create XA enlistment.
- Does not persist callbacks across process restarts.
- Does not guarantee callback execution if the JVM crashes abruptly.
- Does not automatically retry when LDAP is unavailable.

You can combine synchronization with an outbox: after commit, a callback signals the worker; the worker still reads durable events from the outbox table. If the signal is lost, polling still picks up the event.

## 21. Version Management: Spring LDAP and Spring Data LDAP Are Two Version Lines

Spring LDAP and Spring Data LDAP follow separate release cycles. Major/minor numbers between the two projects do not necessarily match.

- Spring LDAP provides [LdapTemplate], [ContextSource], ODM, and transaction support.
- Spring Data LDAP provides repository abstractions built on Spring LDAP.
- Spring Framework provides transaction abstractions and [PlatformTransactionManager].
- Spring Boot BOM manages dependency versions in the Boot ecosystem.
- Spring Data Release Train BOM manages mutually compatible Spring Data modules.

Do not pick Spring LDAP 4.2 merely because Spring Data LDAP is also 4.2; inspect the real dependency graph and managing BOM.

### Reference Versions at Time of Writing

At the time of documentation review (26-11-2026), stable lines listed in official docs include:

| Component | Published Stable Lines | Significance for This Lesson |
|---|---|---|
| Spring LDAP | 3.3.8, 4.0.7, 4.1.3, 4.2.0 | 3.3 still has deprecated JDBC manager; 4.0+ removed it |
| Spring Data LDAP | 3.5.13, 4.0.9, 4.1.3, 4.2.0 | Selected via Spring Data Release Train |
| Spring Framework | 6.x for older lines; 7.0/7.1 for newer lines | Spring LDAP 4.x aligns with Framework 7 |
| Spring Boot | Per-line Boot BOM | Use BOM to align Spring Framework, Spring LDAP, and Spring Data |

Patch releases change over time. Before upgrading, review official release notes and dependency metadata.

## 22. Managing Dependencies with a BOM

With Spring Boot, prefer letting the Boot BOM manage dependency versions. Avoid manually pinning every module version without a specific compatibility reason.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
</dependencies>
~~~

Without Spring Boot, you can import the Spring Data Release Train BOM for Spring Data modules and align Spring LDAP/Spring Framework in dependency management:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>2026.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

To inspect resolved versions:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ldap,org.springframework.data,org.springframework
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ldap-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-ldap --configuration runtimeClasspath
~~~

Do not override Spring LDAP alone while ignoring the Spring Framework version. Spring LDAP 4.x targets Spring Framework 7; mixing Spring Framework 6 and 7 on the classpath can cause linkage or runtime errors.

## 23. Migration Path from Spring LDAP 3.3 to 4.x

If an application currently uses [ContextSourceAndDataSourceTransactionManager], upgrading to 4.x requires a design change, not just renaming a class.

Checklist:

1. Find all [ContextSourceAndDataSourceTransactionManager] beans.
2. Find XML [data-source-ref] and [session-factory-ref] settings in transaction managers.
3. Find [@Transactional] methods relying on the legacy combined manager.
4. Decide whether JDBC is the system of record or LDAP is authoritative.
5. If JDBC is primary, create an outbox inside the same JDBC transaction.
6. Implement an idempotent LDAP consumer and retries with backoff.
7. Add provisioning/reconciliation states.
8. If multi-step workflows are needed, implement a saga with explicit compensation.
9. Keep a standalone [ContextSourceTransactionManager] if compensating transactions across multiple LDAP operations are still needed.
10. Run integration tests across failure windows before deploying.

Never replace the legacy combined manager with [ChainedTransactionManager] or chain two local transaction managers pretending it is XA. Sequential commits can still leave one resource committed while the other rolls back.

## 24. Failure Matrix When Coordinating JDBC and LDAP

| JDBC | LDAP | Possible State | How to Handle |
|---|---|---|---|
| Commit | Succeeded | In sync | Mark provisioning complete |
| Commit | Failed before writing | JDBC present, LDAP missing | Retry outbox event |
| Commit | Timeout, unknown outcome | LDAP may or may not have written | Read-after-timeout, reconcile, then retry |
| Rollback | LDAP not yet called | No row, no entry | No compensation needed |
| Rollback | LDAP wrote earlier | Orphan LDAP entry | Compensate or reconcile |
| Commit | LDAP user succeeded, group update failed | User exists without membership | Retry group step separately |
| Commit | Worker died before marking outbox | LDAP may have succeeded, event unfinished | Idempotent retry |
| Compensation | LDAP rollback succeeded | State compensated | Mark workflow cancelled |
| Compensation | LDAP rollback failed | Divergence remains | NeedsReconciliation + alert |

A good workflow persists granular enough state to know **which steps succeeded**, rather than a single global success/failure flag.

## 25. Reconciliation: Detecting and Repairing Drift

Retries handle short-lived errors; reconciliation handles drifted or indeterminate states.

Periodic reconciliation job example:

1. Query employees whose `provisioning_status` is not COMPLETE.
2. Look up the LDAP entry by business key.
3. If missing, recreate it.
4. If present with wrong attributes, update to desired state.
5. Verify required group memberships.
6. Record outcome state and timestamp.
7. On identity/schema/ACL conflicts, escalate to manual review.

You can also add a reverse reconciliation job:

- LDAP entry has no matching business record.
- JDBC employee is disabled while LDAP account remains enabled.
- Group membership mismatches business permissions.
- DN changed while JDBC/cache still holds the old DN.

Reconciliation requires a conflict policy. Never automatically delete an entry solely because a JDBC row is missing if the directory is also managed by other systems or has unsynced data.

## 26. Designing Provisioning States

Do not represent an entire workflow with a single boolean [ldapCreated]. Use a state machine:

| State | Meaning |
|---|---|
| NOT_REQUESTED | Sync not yet requested |
| PENDING | Event committed, awaiting worker |
| PROCESSING | Currently executing |
| LDAP_USER_READY | User entry created/reconciled |
| GROUPS_READY | Group memberships assigned |
| COMPLETE | LDAP reached desired state |
| RETRY | Transient error occurred |
| COMPENSATING | Executing compensating actions |
| NEEDS_RECONCILIATION | State cannot be determined automatically |
| FAILED_PERMANENT | Permanent error requiring business handling |

A state machine lets APIs return transparent statuses. For example, the create-employee API can return [202 Accepted] with provisioning status PENDING instead of claiming "account created" before LDAP is actually ready.

## 27. Integration Testing for Dual-Write

Unit tests only verify service logic. To verify transaction boundaries and compensation, you need integration tests against a real JDBC database and a test LDAP directory.

### Test Categories

| Test Category | Scope |
|---|---|
| JDBC transaction | Employee and outbox commit/roll back together |
| LDAP compensating transaction | Bind/modify/rename/unbind roll back via recorder |
| Outbox worker | Claim lease, retry, mark succeeded/dead |
| Idempotency | Re-processing the same event creates no bad duplicates |
| Unknown outcome | Simulate timeout after server received write |
| Compensation | Both successful and failed compensation |
| Reconciliation | Repair drift between JDBC and LDAP |
| Version compatibility | Build/test with supported dependency lines |
| Security | ACLs, bind identities, TLS, and separate read/write rights |

### Required Failure Injections

1. JDBC INSERT employee succeeds, but INSERT outbox fails.
2. JDBC commit succeeds, LDAP server unavailable.
3. LDAP Add succeeds, client times out before response.
4. LDAP user created successfully, group Modify rejected.
5. LDAP update succeeds, worker dies before marking outbox success.
6. Lease expires while original worker is still running.
7. Compensation hits ACL denied.
8. Two workflows modify the same entry concurrently.
9. LDAP entry already exists with a different business ID.
10. Upgrade Spring LDAP from 3.3 to 4.x and verify legacy combined manager config is replaced.

Tests must verify database rows, outbox state, LDAP entries, and memberships after every scenario. Checking only for exceptions is insufficient to prove recovery.

## 28. Security and Operations

When coordinating JDBC and LDAP:

- Use LDAPS or StartTLS with certificate verification.
- Worker bind identities hold only required permissions on target OUs/groups.
- Separate read and write service accounts if required by policy.
- Never store bind passwords in outbox payloads or logs.
- Never put sensitive DNs, emails, or UIDs in high-cardinality metric labels.
- Audit event IDs, protected business IDs, operation types, and result codes.
- Restrict who can mutate outbox statuses; only workers/services may claim and complete them.
- Alert on aged pending events, retry threshold breaches, DEAD events, and NEEDS_RECONCILIATION.
- Enforce concurrency limits to avoid overwhelming the LDAP server.
- Account for replication delay if the directory has multiple replicas and workflows read after writing.
- Define retention and purge outbox rows after audit/replay windows expire.

When caches or tokens carry group authorities, a successful LDAP update does not mean permissions take effect everywhere immediately. Account for cache refresh intervals, session/token revocation, and replication consistency.

## 29. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| JDBC rolls back, LDAP entry remains | Only DataSourceTransactionManager used | Use outbox/saga or dedicated LDAP transaction |
| @Transactional wraps both, yet states diverge | One transaction manager manages only one resource | Specify managers explicitly and design separate integration |
| Combined manager fails to compile on Spring LDAP 4.x | ContextSourceAndDataSourceTransactionManager was removed | Replace with outbox/saga |
| Using 3.3 combined manager thinking it is XA | Deprecated API, no 2PC | Never rely on it for strict atomicity |
| LDAP rollback fails to restore after network failure | Server has no knowledge of client transaction | Reconcile toward desired state |
| Compensation overwrites another admin's edit | No isolation | Conditional compensation / version guard |
| Worker creates duplicate entries | Non-idempotent retries | Read-before-retry and match business identity |
| Event processed twice | Outbox at-least-once delivery / lease expiry | Idempotent LDAP consumer |
| Event lost after JDBC commit | Relied only on AFTER_COMMIT callback | Persist outbox inside the same transaction |
| Outbox stuck PROCESSING | Worker died, no lease expiry or reclaim | Lease expiry and monitoring |
| Marked success before LDAP verification | Wrong workflow order | Complete only after reading/verifying desired state |
| Upgraded Spring Data while Spring LDAP mismatches | Uncoordinated version pinning | Use BOM and inspect dependency tree |
| Recursive delete rollback fails | Temporary renaming strategy unsuitable for subtree | Choose DifferentSubtreeTempEntryRenamingStrategy |
| Reconciliation deletes valid entry by mistake | Failed to check owner/source of truth | Verify business identity and policy before editing/deleting |

## 30. Hands-On Exercise

**Context:** an HR app stores employees in PostgreSQL and accounts in LDAP. On employee creation, the system must create an LDAP user, add them to a default group, and update provisioning status.

Execute in a test environment:

1. Create `employee` and `outbox_event` tables per the schema learned.
2. Write a service creating both the employee and outbox event in one JDBC transaction.
3. Verify that when INSERT outbox fails, the employee row rolls back too.
4. Implement a worker claiming events via leases and calling LDAP outside JDBC transactions.
5. Create the LDAP user toward desired state, handling existing DNs and verifying business identity.
6. Add the user to the group using an idempotent operation.
7. Mark the outbox succeeded only after re-reading and verifying LDAP state.
8. Simulate LDAP unavailability and test retries/backoff.
9. Simulate timeout after AddRequest but before response; verify the worker creates no bad duplicates.
10. Simulate worker crash after LDAP success but before marking the event succeeded.
11. Write a reconciliation job for employees stuck in PENDING past threshold.
12. Implement a saga state machine and compensation when group membership cannot be created.
13. Run an integration test for standalone LDAP transactions using ContextSourceTransactionManager.
14. Read the Spring LDAP 3.3 Javadoc for ContextSourceAndDataSourceTransactionManager and confirm deprecation/no XA.
15. Upgrade the sample to Spring LDAP 4.x; remove `data-source-ref` config and replace with outbox.
16. Inspect the dependency tree to confirm Spring Data LDAP, Spring LDAP, and Spring Framework compatibility.
17. Write a failure matrix report detailing recovery for each state.

**Completion criteria:** learners distinguish JDBC transactions from LDAP compensating transactions; accurately explain why the legacy combined manager is not XA and was removed in Spring LDAP 4.0; implement an idempotent outbox worker, retries, and reconciliation; and test failure windows between both resources.

## 31. Summary and References

JDBC and LDAP have different transaction boundaries. [@Transactional] only coordinates the resource managed by its configured transaction manager. Spring LDAP provides [ContextSourceTransactionManager] to record LDAP changes and attempt recovery via compensation, but it is not an isolated server-side transaction.

[ContextSourceAndDataSourceTransactionManager] previously allowed combining JDBC and LDAP in one logical transaction. However, it lacked XA/2PC, was deprecated in Spring LDAP 3.3, and was removed in 4.0. New applications should use an outbox or saga when durable synchronization between JDBC and LDAP is needed.

Key points to remember:

- Keep JDBC and LDAP transaction managers clearly separated.
- Use a transaction-aware ContextSource when LDAP compensating transactions are needed.
- Never label combining local managers as XA.
- Write outbox rows alongside source data in one JDBC transaction.
- Call LDAP outside JDBC transactions and design idempotent consumers.
- Treat timeouts as unknown outcomes, never assuming nothing was written.
- Implement retry/backoff, leases, dead-lettering, and reconciliation.
- Guard compensations to avoid overwriting valid edits from other clients.
- Manage versions with BOMs and inspect the dependency graph.
- Run failure-injection tests against both real JDBC and a real test directory.

References:

- [Spring LDAP 4.2 — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): compensating transactions, ContextSourceTransactionManager, and confirmation that JDBC integration was removed.
- [ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): client-side LDAP transactions, network failure/isolation limits, and TransactionAwareContextSourceProxy.
- [ContextSourceAndDataSourceTransactionManager API — Spring LDAP 3.3](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/transaction/compensating/manager/ContextSourceAndDataSourceTransactionManager.html): deprecated class, no XA/2PC, nested transactions unsupported.
- [What’s New in Spring LDAP 4.0](https://docs.spring.io/spring-ldap/reference/4.0/whats-new.html): removal of ContextSourceAndDataSourceTransactionManager and ContextSourceAndHibernateTransactionManager.
- [TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): proxy retaining DirContext during transactions and recording compensating operations.
- [Getting Spring LDAP](https://docs.spring.io/spring-ldap/reference/getting-spring-ldap.html): managing Spring LDAP dependencies with Spring Boot and standalone.
- [Spring Data LDAP Dependencies](https://www.springframework.org/spring-data/ldap/reference/data-commons/dependencies.html): Spring Data Release Train BOM and compatible Spring Data LDAP versions.
- [Spring Boot — Distributed Transactions with JTA](https://docs.spring.io/spring-boot/reference/io/jta.html): JTA/XA requirements across multiple XA resources.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction abstraction and configuring transaction managers.
- [RFC 5805 — Lightweight Directory Access Protocol (LDAP) Transactions](https://www.rfc-editor.org/rfc/rfc5805): Experimental LDAP Transactions extension, OID discovery, and limits of server-side LDAP transactions.
