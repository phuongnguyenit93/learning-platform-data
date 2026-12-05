# Testing Compensating Transactions and Concurrent Updates

Applications built with **Spring Data LDAP** often perform multiple coordinated mutations across the directory and external systems: creating a user entry, adding group memberships, provisioning an account in an identity provider, or updating business records. When one step fails after an earlier step succeeded, the application must execute a compensating action. When multiple requests update the same entry or value set concurrently, the application must also avoid overwriting each other's changes.

Both bug classes rarely appear on happy paths. They surface during network timeouts, worker crashes, duplicated requests, concurrent thread reads/writes, or lagging directory replicas. Therefore, tests must actively inject failures at every boundary, observe real LDAP state, and verify that compensation reverts only the changes owned by that workflow.

This lesson guides you in building a test strategy for **compensating transactions and concurrent updates** with Spring Data LDAP: unit tests for orchestration, integration tests against real LDAP, failure injection, idempotency, race conditions, optimistic concurrency, replica lag, and post-compensation checks.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish local Spring transactions from multi-system workflows requiring compensation.
- Build isolated LDAP test fixtures and clean up data after every test.
- Test compensation when a provisioning step fails.
- Verify compensation never removes entries or memberships that existed before the workflow.
- Test retries, duplicate requests, and timeouts after the server already applied an operation.
- Distinguish atomic attribute updates on one entry from racy read-modify-write patterns.
- Write reproducible concurrency tests using `CountDownLatch` or barriers.
- Test optimistic locking, LDAP Assertion Control, and conflict handling when supported by the server.
- Test consistency when reading from a lagging replica.
- Design a test matrix, inspect outcomes, and avoid flaky tests.

## 2. Boundaries to Test

When coordinating Spring Data LDAP with SQL, REST services, and message brokers, a plain `@Transactional` annotation does not automatically roll back all resources.

Example:

```java
@Transactional
public void onboard(Employee employee) {
    employeeRepository.save(employee);
    personRepository.save(toLdapPerson(employee));
    identityClient.createAccount(employee);
}
```

If LDAP already wrote the entry and the REST call then fails, rolling back the database does not automatically delete the LDAP entry. A test checking only database transaction rollback misses this side effect.

### 2.1. Distinguishing Three Transaction Scopes

| Scope | Mechanism | How to test |
| --- | --- | --- |
| Single database transaction | Spring transaction manager / JDBC / JPA | Verify commit/rollback on the database. |
| Single LDAP Modify request | LDAP protocol applies modifications to one entry | Inspect all entry changes after success/failure. |
| Multi-system workflow | Saga, compensation, and reconciliation | Test each step, durable state, retries, and compensating actions. |

An LDAP Modify request has atomic semantics within a single entry per protocol; that does not create a shared transaction across multiple DNs, multiple LDAP servers, or LDAP combined with databases/HTTP. Never design tests assuming multiple `modifyAttributes` calls commit or roll back together.

### 2.2. Table of Invariants to Protect

Before writing tests, define your business invariants:

| Invariant | Example |
| --- | --- |
| No duplicate identities | One `employeeId` maps to at most one active provisioned entry. |
| Never delete pre-existing resources | Memberships existing prior to the workflow remain intact after compensation. |
| No lost concurrent updates | Two requests adding two different members leave both members present. |
| Never mark complete prematurely | Workflow becomes `COMPLETED` only once all required steps are verified. |
| Safe retries | Re-running the same operation ID creates no extra accounts or memberships. |
| Scoped compensation ownership | Only side effects created by the current workflow are reverted. |
| No false conclusions from replica lag | Stale replica reads do not trigger blind deletions or re-creations. |
| Resumable after crash | A new worker resumes from durable state and reconciles unrecorded side effects. |

Tests should assert invariants, not merely that a method was invoked.

## 3. Layered Testing Strategy

A balanced strategy spans multiple layers:

| Layer | Dependencies | Focus |
| --- | --- | --- |
| Unit test | JUnit, Mockito/fakes | Next-step decisions, retry policies, compensation ordering, and state transitions. |
| LDAP adapter test | Test LDAP server | DNs, schemas, attributes, add/remove/replace, and result codes. |
| Workflow integration test | Workflow DB + test LDAP server + HTTP stubs | Real LDAP side effects, durable state, and compensation. |
| Concurrency test | Single test LDAP server shared across threads/clients | Race conditions, lost updates, duplicate adds, and conflicts. |
| Contract test | Partner API stubs/sandboxes | Idempotency keys, timeout semantics, and business errors. |
| Resilience test | Fault injection / controllable proxies or stubs | Lost responses, connection resets, retries, and recovery. |

You do not need to run the entire matrix on every commit. Unit tests run continuously; integration/concurrency suites run in appropriate CI pipelines or pre-release gates.

### 3.1. Unit Tests Do Not Prove LDAP Semantics

Mockito can confirm a service called `modifyAttributes`, yet cannot prove:

- That the server accepts the object class and attributes per schema.
- What error `ADD_ATTRIBUTE` returns when a value already exists.
- Whether `REMOVE_ATTRIBUTE` is rejected by schema when removing the last value.
- That DN equality is handled accurately.
- That an LDAP Modify request behaves atomically as expected.
- That the real JNDI provider and server match your fake's behavior.

Therefore, directory-related invariants require integration tests.

## 4. Creating an Isolated LDAP Test Environment

Integration tests must connect to a test-only directory. You can use:

- OpenLDAP running in a container.
- ApacheDS or an embedded LDAP server compatible with your dependencies.
- A dedicated test directory reset before every test run.

Pick a server close to production. If production uses Active Directory while tests run only on OpenLDAP, maintain an additional test suite for AD-specific semantics like ranged retrieval, matching rules, and controls.

### 4.1. Test Dependencies

Gradle example:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

These are general test dependencies. Add the LDAP module/container matching the server image and version your project uses; never assume a single image or embedded server substitutes for every vendor.

### 4.2. Separating Test Config from Production

Use a dedicated profile:

```yaml
spring:
  ldap:
    urls: ldap://localhost:1389
    base: dc=example,dc=org
    username: cn=admin,dc=example,dc=org
    password: test-only-password

app:
  provisioning:
    retry:
      max-attempts: 2
```

These details are strictly for an isolated test environment. Never use these credentials against a real directory. With Testcontainers, ports are usually assigned dynamically; inject the runtime endpoint into test config rather than fixing a port when test runs execute in parallel.

### 4.3. Seeding Data with Isolated Identifiers

Fixtures should use a dedicated base DN, e.g.:

```ldif
dn: ou=testing,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: testing

dn: ou=people,ou=testing,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,ou=testing,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups
```

Create user and group entries within this scope. Each test should use its own unique suffix or employee ID to avoid collisions during parallel runs.

### 4.4. Cleaning Up Data After Tests

`@Transactional` on tests does not automatically roll back LDAP mutations. Clean up entries with `LdapTemplate.unbind(...)` or a fixture-cleanup helper keyed by DN. If an entry has children, delete children before parents or use a recursive helper restricted to the test base DN.

Never run broad cleanup sweeps on a shared base DN. Cleanup must verify DNs fall inside the test namespace and delete only test-created entries.

Example:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

final class LdapFixtureCleaner {
    private final LdapTemplate ldapTemplate;

    LdapFixtureCleaner(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    void deleteLeaf(Name dn) {
        ldapTemplate.unbind(dn);
    }
}
```

This example deletes only a leaf entry. For fixture trees, track the list of created DNs and delete in child-first order. Avoid wildcard DNs or directory-wide searches to wipe test data.

## 5. Designing a Testable Workflow

Decoupling the coordinator from adapters lets you simulate failures without faking LDAP in every test.

A clean structure can include:

- `ProvisioningCoordinator`: orchestrates the workflow.
- `DirectoryProvisioningPort`: creates, updates, activates, and compensates LDAP entries.
- `IdentityProviderPort`: creates/disables external accounts.
- `WorkflowStore`: persists operation ID, state, and completed steps.
- `CompensationWorker`: drives compensating actions.

The coordinator should decide only state and step ordering. Adapters handle idempotency and verifying outcomes on target systems.

### 5.1. Unit Testing via Failure Injection

Example: the directory created a pending entry, then the identity provider fails permanently. The coordinator must transition the workflow into compensation:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class ProvisioningCoordinatorTest {
    @Test
    void startsCompensationWhenIdentityProvisioningFailsPermanently() {
        WorkflowStore store = mock(WorkflowStore.class);
        DirectoryProvisioningPort directory =
                mock(DirectoryProvisioningPort.class);
        IdentityProviderPort identity =
                mock(IdentityProviderPort.class);
        MailboxPort mailbox = mock(MailboxPort.class);
        GroupMembershipPort groups = mock(GroupMembershipPort.class);

        UUID operationId = UUID.randomUUID();
        ProvisioningWorkflow workflow =
                ProvisioningWorkflow.requested(operationId, testIdentity());

        when(store.claim(operationId, "worker-1")).thenReturn(workflow);
        doThrow(new PermanentProvisioningException("ACCOUNT_REJECTED"))
                .when(identity)
                .provision(operationId, workflow.identity());

        ProvisioningCoordinator coordinator =
                new ProvisioningCoordinator(
                        store, directory, identity, mailbox, groups);

        assertThrows(
                PermanentProvisioningException.class,
                () -> coordinator.execute(operationId, "worker-1"));

        verify(directory).createPending(operationId, workflow.identity());
        verify(store).markDirectoryPending(operationId);
        verify(store).markCompensating(operationId, "ACCOUNT_REJECTED");
        verify(mailbox, never()).provision(any(), any());
        verify(groups, never()).assignRequiredGroups(any(), any());
        verify(store, never()).markCompleted(operationId);
    }

    private EmployeeIdentity testIdentity() {
        return new EmployeeIdentity("E-10042", "Alice Nguyen");
    }
}
```

`ProvisioningWorkflow`, `EmployeeIdentity`, and the exception in this example are application types. The test proves the coordinator halts at the right step and records compensating status; it does not yet prove a real LDAP entry was compensated.

### 5.2. Testing Compensation Order

If creation proceeds in the order LDAP → identity provider → mailbox → group memberships, compensation typically unwinds dependencies in reverse. Actual ordering depends on policy and ownership.

Use `InOrder` when ordering is a real invariant:

```java
import static org.mockito.Mockito.*;
import org.mockito.InOrder;

InOrder order = inOrder(groups, mailbox, identity, directory);

compensationWorker.compensate(operationId);

order.verify(groups).removeGroupsAddedBy(operationId, "E-10042");
order.verify(mailbox).disableIfProvisionedBy(operationId, "E-10042");
order.verify(identity).disableIfProvisionedBy(operationId, "E-10042");
order.verify(directory).quarantineIfOwned(operationId, "E-10042");
```

Only assert ordering when business requirements truly mandate it. Some compensations can run independently or concurrently; avoid locking every workflow into a rigid sequence without real dependencies.

## 6. Testing That Compensation Preserves Pre-Existing Data

This is one of the most critical tests when mutating LDAP. Compensation must know which changes the workflow actually created.

For example, group `cn=engineering` already contained Alice before the workflow began. A new workflow attempts to add Alice, yet the membership already exists. If a later step fails, compensation must not remove that pre-existing membership.

### 6.1. Persisting Ownership of Each Mutation

When adding membership:

1. Read current state.
2. If the member is already present, record `addedByOperation=false`.
3. If absent, send `ADD_ATTRIBUTE`.
4. If the server returns duplicate due to a race, re-read and record that this workflow does not own the change.
5. Record `addedByOperation=true` only when this workflow's add succeeded.

The workflow record can store:

| Field | Example |
| --- | --- |
| `operationId` | Saga ID. |
| `groupDn` | DN of the updated group. |
| `memberDn` | User's DN. |
| `addedByOperation` | Whether this workflow created the membership. |
| `stepState` | `APPLIED`, `SKIPPED_EXISTING`, `COMPENSATED`. |

### 6.2. Testing That Compensation Keeps Pre-Existing Memberships

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class MembershipCompensationIT {
    @Autowired GroupMembershipService membershipService;
    @Autowired MembershipCompensation compensation;

    @Test
    void doesNotRemoveMembershipThatExistedBeforeOperation() {
        Name groupDn = testGroupDn("preexisting");
        Name memberDn = testMemberDn("alice");
        membershipService.createGroupWithMember(groupDn, memberDn);

        MembershipChange change =
                membershipService.ensureMember(groupDn, memberDn);

        assertTrue(!change.addedByOperation());

        compensation.compensate(change);

        Set<Name> actual = membershipService.readMembers(groupDn);
        assertTrue(actual.contains(memberDn));
    }
}
```

This test requires a real directory fixture. `ensureMember` returns ownership info; compensation removes the member only if `addedByOperation=true`.

### 6.3. Testing That Compensation Removes Only Workflow-Added Memberships

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void removesMembershipCreatedByThisOperation() {
    Name groupDn = testGroupDn("new-member");
    Name memberDn = testMemberDn("bob");
    membershipService.createGroupWithAnotherMember(groupDn);

    MembershipChange change =
            membershipService.ensureMember(groupDn, memberDn);
    assertTrue(change.addedByOperation());

    compensation.compensate(change);

    assertFalse(
            membershipService.readMembers(groupDn).contains(memberDn));
}
```

Never delete the last member if the object class requires at least one `member` or `uniqueMember` value. Fixtures should keep a baseline member so the test deletes only the operation-added member.

## 7. Testing Idempotency and Retries

A workflow may re-run after a crash or duplicate message delivery. Tests must prove re-running the same operation ID creates no extra side effects.

### 7.1. Running the Same Command Twice

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void repeatedProvisioningCommandCreatesOneDirectoryEntry() {
    UUID operationId = UUID.randomUUID();
    workflowStore.insertRequested(
            operationId, new EmployeeIdentity("E-10042", "Alice Nguyen"));

    coordinator.execute(operationId, "worker-1");
    coordinator.execute(operationId, "worker-2");

    assertEquals(
            1,
            directoryTestSupport.countByOperationId(operationId));
}
```

This is an integration-level assertion: counting real entries matching the operation ID. Do not merely verify a mock `createPending` was called once, since the adapter may be called again and must handle repeats idempotently.

### 7.2. Timeout After LDAP Already Committed

Simulate this scenario:

1. Adapter sends create.
2. LDAP server writes the entry successfully.
3. Adapter simulates lost response and throws timeout.
4. Workflow retries.
5. Adapter reads back the entry by business key/operation ID.
6. Workflow recognizes the step succeeded and proceeds.

Tests must verify zero duplicate entries and accurate final state. You can use a decorator/fake adapter that throws a timeout after the delegate performs the real operation:

```java
public final class CommitThenTimeoutDirectoryPort
        implements DirectoryProvisioningPort {
    private final DirectoryProvisioningPort delegate;
    private boolean failAfterFirstCreate = true;

    public CommitThenTimeoutDirectoryPort(
            DirectoryProvisioningPort delegate) {
        this.delegate = delegate;
    }

    @Override
    public void createPending(
            UUID operationId, EmployeeIdentity identity) {
        delegate.createPending(operationId, identity);
        if (failAfterFirstCreate) {
            failAfterFirstCreate = false;
            throw new TransientProvisioningException("RESPONSE_LOST");
        }
    }

    @Override
    public void activate(UUID operationId, String employeeId) {
        delegate.activate(operationId, employeeId);
    }

    @Override
    public void quarantineIfOwned(UUID operationId, String employeeId) {
        delegate.quarantineIfOwned(operationId, employeeId);
    }

    @Override
    public boolean isPendingCreatedBy(
            UUID operationId, String employeeId) {
        return delegate.isPendingCreatedBy(operationId, employeeId);
    }
}
```

This decorator illustrates failure injection only; guard `failAfterFirstCreate` if tests call it from multiple threads. Production adapters must never rely on in-memory fields for idempotency.

### 7.3. Retry Classification

| Error | Expected outcome |
| --- | --- |
| Connection reset before request reaches server | Retry with backoff. |
| Timeout after server committed | Read state before retrying. |
| `entryAlreadyExists` with matching operation ID | Treat desired state as reached. |
| `entryAlreadyExists` with different owner | Conflict / manual review. |
| `objectClassViolation` | Do not retry blindly; report schema/data error. |
| Insufficient access rights | Do not retry continuously; alert on permissions. |
| Server busy/unavailable | Bounded retries. |
| Compensation timeout | Persist compensation pending and retry separately. |

Never lump all `NamingException` subtypes into a single retry policy. Adapters must classify LDAP result codes and transport causes.

## 8. Testing Concurrent Updates

Concurrent updates can cause:

- Lost updates when two writers replace the entire attribute value set.
- Duplicate operations when two workers create the same entry.
- Compensation accidentally deleting another workflow's change.
- State transitions overwritten by a stale worker.
- Searches returning stale results due to replication.

Tests must create genuine overlap between operations. Running two tests sequentially cannot prove concurrent safety.

### 8.1. Distinguishing `ADD` from Read-Modify-Write

Suppose a group has member A. Two workers want to add B and C.

**Approach risking lost updates:**

1. Worker 1 reads `{A}`.
2. Worker 2 reads `{A}`.
3. Worker 1 replaces with `{A, B}`.
4. Worker 2 replaces with `{A, C}`.

Final state can end up `{A, C}`; member B is lost.

**Better approach when adding individual values:** each worker sends `ADD_ATTRIBUTE` for its own member. The LDAP server processes each Modify request on the entry; both distinct values are preserved without clients replacing stale snapshots.

### 8.2. Integration Test: Two Writers Adding Two Different Members

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.naming.Name;
import org.junit.jupiter.api.Test;

class ConcurrentMembershipIT {
    @Test
    void concurrentAddsKeepBothDifferentMembers() throws Exception {
        Name groupDn = testGroupDn("concurrent-add");
        Name memberB = testMemberDn("bob");
        Name memberC = testMemberDn("carol");
        membershipService.createGroupWithAnotherMember(groupDn);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> first = pool.submit(() -> {
                ready.countDown();
                start.await();
                membershipService.addMember(groupDn, memberB);
                return null;
            });

            Future<?> second = pool.submit(() -> {
                ready.countDown();
                start.await();
                membershipService.addMember(groupDn, memberC);
                return null;
            });

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);

            var actual = membershipService.readMembers(groupDn);
            assertTrue(actual.contains(memberB));
            assertTrue(actual.contains(memberC));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

This test assumes `membershipService.addMember` sends `ADD_ATTRIBUTE` for one value rather than reading and replacing the full collection. `CountDownLatch` aligns both workers at a shared starting gate to maximize overlap; never use `Thread.sleep` to try creating races.

If tests run in parallel with others, each test must use its own group DN. Always enforce timeouts on `ready.await()` and `Future.get()` so tests never hang indefinitely.

### 8.3. Test Exposing Lost Updates

To demonstrate an unsafe read-modify-write implementation, insert a barrier right after both workers read the same snapshot:

```java
Set<Name> snapshot = membershipService.readMembers(groupDn);
bothReadersReady.countDown();
allowWriters.await();

Set<Name> replacement = new HashSet<>(snapshot);
replacement.add(myMember);
membershipService.replaceMembers(groupDn, replacement);
```

The test coordinates two workers reading `{A}` together, then sequentially replacing with `{A, B}` and `{A, C}`. At the end, if only one of the two new members remains, the test reproduced a lost update.

Such tests are valuable for verifying legacy implementations or regressions. After switching to `ADD_ATTRIBUTE` or concurrency control, acceptance tests must confirm both B and C persist.

## 9. Testing Concurrent Updates to the Same Value

Two workers may concurrently add the same member:

- The first worker adds successfully.
- The second worker may receive LDAP result `attributeOrValueExists`.

This is not necessarily a business error. The adapter should re-read the entry and verify the member is present; if so, return an idempotent result. If the error applies to another attribute or DN, never ignore it.

Tests must verify:

1. Only one member value exists in the directory.
2. Both workflows observe a final result confirming membership exists.
3. Ownership is recorded accurately: only the workflow that actually added the value owns the side effect; the workflow seeing a duplicate must not claim ownership.
4. Compensation on the second workflow does not remove the member added by the first workflow.

### 9.1. Duplicate Add Test Example

```java
@Test
void concurrentDuplicateAddsDoNotCreateDuplicateMembership() throws Exception {
    Name groupDn = testGroupDn("duplicate-add");
    Name memberDn = testMemberDn("alice");
    membershipService.createGroupWithAnotherMember(groupDn);

    runConcurrently(
            () -> membershipService.ensureMember(groupDn, memberDn),
            () -> membershipService.ensureMember(groupDn, memberDn));

    var members = membershipService.readMembers(groupDn);
    assertEquals(1, members.stream()
            .filter(memberDn::equals)
            .count());
}
```

The `runConcurrently` helper synchronizes startup via latches and awaits both futures. Under LDAP attribute semantics, duplicate values are never stored twice; however, the second request's response may still report a duplicate-value error.

## 10. Testing Optimistic Concurrency

When storing workflow state in SQL, use a version column to prevent stale workers from overwriting newer state. Tests should start two transactions reading the same version:

1. Worker A reads version 4.
2. Worker B reads version 4.
3. Worker A updates state and bumps version to 5.
4. Worker B updates with expected version 4.
5. Worker B's update must fail because the version no longer matches.

SQL example:

```sql
UPDATE provisioning_workflow
SET state = :newState,
    version = version + 1
WHERE operation_id = :operationId
  AND version = :expectedVersion;
```

Tests assert exactly one worker succeeds and the other reloads state or enters conflict handling. Never allow Worker B to continue issuing LDAP side effects from a stale snapshot.

### 10.1. LDAP Assertion Control

The LDAP Assertion Control (RFC 4528) lets a client ask the server to perform an operation only if a filter assertion holds at processing time. The server must support this control and the client must attach it properly.

Conceptual assertion:

`(&(employeeId=E-10042)(appVersion=7))`

Update the entry only if employee ID and version still match. If another writer incremented the version, the server returns an assertion-failed error instead of overwriting silently.

Never assume every directory supports Assertion Control or that `LdapTemplate` enables it automatically. When using this control, tests should:

- Inspect Root DSE capabilities or server docs to confirm support.
- Send the control via the provider's supported API.
- Verify the request succeeds when the assertion holds.
- Verify the request fails and leaves data unchanged when the assertion fails.
- Verify behavior on the production vendor/version.

If the server lacks support, use a coordinator/lock or reduce concurrent writers owning the same record.

## 11. Testing Multiple LDAP Operations and Atomicity Limits

A single LDAP Modify request can carry multiple `ModificationItem` entries. If the request fails due to schema or constraints, tests should verify the server does not leave the entry with only part of the request applied.

Example request updating two attributes together:

```java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("appProvisioningState", "active")),
    new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("appProvisioningOperationId", operationId))
};

ldapTemplate.modifyAttributes(personDn, changes);
```

This is a single request on one entry. If the app calls `modifyAttributes` twice across two DNs, those two requests do not form a shared transaction.

### 11.1. Testing Single-Entry Atomicity

Construct a fixture where the second modification violates schema or constraints. Send one Modify request carrying both changes, then re-read the entry and confirm the first change was not applied either when the server follows LDAP Modify atomicity.

Avoid fixtures producing unpredictable errors; pick a known constraint on the test directory and assert the server-specific result code.

### 11.2. Testing Multi-Entry Workflows

If a workflow updates Group A then Group B:

- Let A succeed.
- Force B to fail.
- Verify workflow state records A as applied.
- Run compensation on A per ownership.
- Verify B is not marked applied.
- Re-run the workflow and verify zero duplicate side effects.

This is saga testing, not LDAP transaction testing.

## 12. Testing Replication Lag and Consistency

In multi-node LDAP topologies, a successful write on the writer does not guarantee replicas immediately reflect it.

Tests must distinguish:

- Writer has not committed yet.
- Writer committed, response was lost.
- Writer committed, replica has not replicated yet.
- Replica replicated, client is reading the wrong search base/endpoint.
- ACLs or referrals prevented the search from returning the entry.

### 12.1. Never Use Fixed Sleep to Wait for Replication

Instead of a hardcoded `Thread.sleep(5000)`, poll with an explicit deadline and predicate:

```java
public void awaitVisible(
        Name dn,
        Duration timeout,
        Duration interval) {

    Instant deadline = Instant.now().plus(timeout);
    while (Instant.now().isBefore(deadline)) {
        if (directoryReader.exists(dn)) {
            return;
        }
        try {
            Thread.sleep(interval.toMillis());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
    }
    throw new AssertionError("Entry did not become visible before deadline");
}
```

This is deadline-bounded polling, not a replication guarantee. In real tests, `exists` must query the target replica; interval and timeout must fit the environment. In unit tests, abstract clock/scheduler dependencies so tests never wait on wall-clock time.

### 12.2. Testing That Stale Replicas Do Not Trigger Wrong Compensation

1. Create entry on writer.
2. Have the read replica return stale state or use a stub reader simulating lag.
3. Run reconciliation.
4. Verify workflow enters `VERIFY_PENDING`/retry rather than deleting or recreating the entry.
5. Make the entry visible on the replica.
6. Re-run reconciliation and verify the workflow completes.

You do not need to force a single LDAP test container to simulate replication. Test workflow logic using a fake stale replica reader, backed by a real-topology suite when production requires vendor-specific guarantees.

## 13. Testing Outbox, Inbox, and Duplicate Events

When a workflow writes state and an outbox event in the same database transaction, tests should confirm:

- On transaction rollback, neither workflow update nor outbox row exists.
- On transaction commit, both exist together.
- A publisher crashing after sending yet before marking sent may redeliver the event.
- Consumers deduplicate by event ID and apply business effects only once.

### 13.1. Testing Duplicate Event Delivery at Consumers

```java
@Test
void duplicateEventIsAppliedOnlyOnce() {
    UUID eventId = UUID.randomUUID();
    ProvisioningCompleted event =
            new ProvisioningCompleted(eventId, "E-10042");

    consumer.handle(event);
    consumer.handle(event);

    assertEquals(1, inboxRepository.countByEventId(eventId));
    assertEquals(1, downstreamProjection.countFor("E-10042"));
}
```

Invoking the consumer twice must yield the same final state as invoking it once. If the consumer calls LDAP, assert final LDAP state rather than merely counting mock invocations.

## 14. Testing That Spring Transactions Do Not Roll Back LDAP

A misleading test pattern looks like:

```java
@Test
@Transactional
void databaseRollbackDoesNotUndoLdapWrite() {
    // Write an LDAP entry.
    // Throw an error so the database transaction rolls back.
}
```

When the test method finishes, the transaction manager may roll back database test data while the LDAP entry stays behind. Therefore:

- LDAP cleanup must be explicit.
- Never rely on `@Rollback` to delete LDAP fixtures.
- When tests use multiple transaction managers, declare explicitly which manager applies.
- Inspect both database and directory after failures.

A good test demonstrates that the workflow invokes compensation or reconciliation to clean up LDAP side effects, rather than expecting database rollback to do it.

## 15. Avoiding Flaky Tests and Unreproducible Races

Concurrency tests fail intermittently without timing control.

Practices:

- Use `CountDownLatch`, `CyclicBarrier`, or test hooks to align starting gates.
- Never rely on `Thread.sleep` to trigger races.
- Put timeouts on all `await`, `Future.get`, and test methods.
- Give every test its own DN/operation ID.
- Keep one stable LDAP server per test run; avoid restarting the server while workers are active.
- Shut down executors inside `finally`.
- Re-read directory state after all futures finish.
- Run concurrency suites multiple times in an appropriate pipeline to surface rare races.
- Log operation ID and test DN on failures, without logging secrets.

If a test fails only when run in parallel with others, audit shared fixtures, overly broad cleanups, and shared mutable state in test helpers.

## 16. Comprehensive Test Matrix

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Compensation | Identity step fails after LDAP create | Workflow enters compensating state; entry is quarantined/deleted per ownership. |
| Compensation | Membership existed before workflow | Compensation leaves that membership intact. |
| Compensation | Membership added by workflow | Compensation removes only that membership. |
| Compensation | Compensation timeout | Compensating state is persisted and retryable. |
| Idempotency | Same operation ID executed twice | No extra entries, accounts, or memberships created. |
| Idempotency | Timeout after LDAP commit | Adapter reads state before retrying. |
| Idempotency | Duplicate add of same member | Single value present; ownership accurate. |
| Concurrency | Two writers add two different members | Both members remain present. |
| Concurrency | Two writers add the same member | No duplicate side effects; duplicate classified properly. |
| Concurrency | Two writers replace same snapshot | Test detects lost update. |
| Concurrency | Stale optimistic version | Only one update succeeds. |
| LDAP protocol | One Modify request with multiple changes | No partial apply when rejected per server semantics. |
| Workflow | LDAP step A succeeds, LDAP step B fails | A is compensated or workflow resumes accurately. |
| Replication | Replica has not seen entry yet | Does not conclude write failed or compensate erroneously. |
| Outbox | DB transaction rollback | Both workflow and outbox roll back together. |
| Inbox | Event delivered twice | Consumer applies business logic once. |
| Cleanup | Test finishes | Only fixtures in test namespace are deleted. |

## 17. Observing Results and Diagnosing Failures

When a concurrency test fails, collect enough context to reconstruct the execution timeline:

- Operation ID of each workflow.
- DN of affected entries/groups.
- Worker/thread ID.
- Start/end timestamps of each LDAP operation.
- LDAP result code and exception class.
- Version/state before and after updates.
- Side-effect ownership markers.
- Endpoint/replica read or written.
- Outbox/inbox state if applicable.

Never log passwords, bind credentials, access tokens, private keys, or binary payloads. Use synthetic DNs/employee IDs in tests and mask personal data in logs.

Useful metrics:

| Metric | What it catches |
| --- | --- |
| Compensation success/failure | Which side effects are hard to undo. |
| Retry count by LDAP result code | Transient errors vs. schema/permission errors wrongly retried. |
| Duplicate operation count | Repeated requests/events or flawed idempotency. |
| Optimistic lock conflicts | Multiple workers contending on the same workflow. |
| LDAP modify latency | Slow or overloaded directory. |
| Reconciliation mismatches | Drift between systems. |
| Replica visibility delay | Read-after-write SLAs missed. |

## 18. Common Testing Mistakes

| Mistake | Why it is insufficient | How to improve |
| --- | --- | --- |
| Asserting only that `modifyAttributes` was called | Cannot tell if the server persisted changes properly. | Re-read entry from the test LDAP server. |
| Using `@Transactional` to roll back LDAP fixtures | LDAP does not participate in standard JDBC transaction managers. | Perform explicit LDAP cleanup. |
| Testing only happy paths | Misses partial side effects. | Inject failures after every step. |
| Always unbinding DN during compensation | May delete pre-existing entries or entries owned by another actor. | Track ownership and verify before deleting. |
| Retrying every `NamingException` | Retries schema, permission, and conflict errors needlessly. | Classify result codes and transport failures. |
| Running two threads near each other via `sleep` | Cannot reliably reproduce races. | Use latches/barriers at read/write points. |
| Testing membership replacement without concurrent overlap | Misses lost updates. | Have two workers read the same snapshot and verify both changes survive. |
| Reading one replica and concluding data was lost | May be replication lag or ACLs. | Query authoritative endpoint and check convergence state. |
| Asserting only mock invocation counts | Fails to check final directory state. | Assert real entries, attributes, and workflow state. |
| Wiping a shared OU during cleanup | Risks deleting other tests' or non-test data. | Isolate DN namespaces and clean up by tracked fixture list. |

## 19. Practice Exercises

**Exercise 1.** LDAP created the entry, then the identity provider timed out. What should the test verify before retrying?

**Answer:** Look up the entry by business key/operation ID and query identity provider state if the API supports idempotency keys. A timeout does not prove an operation failed to commit.

**Exercise 2.** A membership existed before the workflow started. Should compensation remove that member?

**Answer:** No. The workflow does not own that change; persist `addedByOperation=false` and preserve the membership during compensation.

**Exercise 3.** Two workers both read `{A}`, then replace with `{A,B}` and `{A,C}`. Which outcome reveals a lost update?

**Answer:** The final set contains only `{A,B}` or `{A,C}` instead of preserving both B and C. Tests must synchronize both workers after reading the snapshot to reproduce the race.

**Exercise 4.** Two workers concurrently add the same member. Why might one receive `attributeOrValueExists`?

**Answer:** The other worker added the value first. The adapter must re-read and treat it as desired state reached for the matching member/group; the worker that did not actually create the membership must not claim ownership.

**Exercise 5.** A test has `@Transactional` roll back the database, yet the LDAP entry remains. Is that a Spring bug?

**Answer:** No. LDAP is a resource outside standard JDBC transaction managers. Tests must clean up LDAP explicitly or test dedicated compensation.

**Exercise 6.** Why test `ADD_ATTRIBUTE` and `REPLACE_ATTRIBUTE` separately?

**Answer:** Add appends only the specified value; replace overwrites the whole set. Replacing from a stale snapshot can wipe another writer's updates.

**Exercise 7.** Can LDAP Assertion Control be used on every server?

**Answer:** No. Verify server support for the control and ensure the client sends the request control properly; test both passing and failing assertions on your target vendor/version.

**Exercise 8.** Reconciliation reads a replica that has not yet received a newly written entry. Should compensation delete the workflow?

**Answer:** No. First check the writer, ACLs, and replication lag; wait for convergence and re-read if appropriate.

## 20. Pre-Merge Checklist

### Fixtures and Environment

- [ ] Tests use an isolated LDAP server, never production directories.
- [ ] Test schema and object classes match the target environment.
- [ ] Each test uses unique DNs/operation IDs.
- [ ] Cleanup removes only test-created fixtures.
- [ ] Binaries/credentials never appear in logs.

### Compensation and Retries

- [ ] Failures injected after every side effect.
- [ ] Compensation tested for workflow-owned changes.
- [ ] Pre-workflow data verified preserved after compensation.
- [ ] Compensation retries and failure states tested.
- [ ] Post-commit timeouts and duplicate commands tested.
- [ ] Schema, permission, and transient error classification tested.

### Concurrency

- [ ] Two writers adding two distinct values tested.
- [ ] Duplicate concurrent adds of the same value tested.
- [ ] Lost updates demonstrated/prevented against read-modify-write.
- [ ] Optimistic versions / Assertion Control tested if used.
- [ ] Stale workers verified unable to overwrite newer workflow state.
- [ ] Tests use latches/barriers and timeouts rather than sleeping.

### Consistency and Integration

- [ ] Read-after-write tested against role-appropriate endpoints.
- [ ] Replica lag or fake stale readers tested.
- [ ] Outbox rollback tested alongside business transactions.
- [ ] Duplicate event delivery at consumers tested.
- [ ] Reconciliation verified not to mutate/delete without ownership checks.
- [ ] Final outcomes verified across LDAP, workflow DB, and downstream systems.

## 21. Key Takeaways

- Database transactions, LDAP Modify requests, and multi-system workflows have distinct atomicity boundaries.
- Unit tests verify orchestration decisions; integration tests must verify real data on a test LDAP server.
- Compensation must persist per-side-effect ownership so it never deletes pre-existing memberships or entries.
- A post-commit timeout is an indeterminate outcome; tests must verify state before retrying.
- `ADD_ATTRIBUTE` per value generally prevents lost updates far better than read-modify-write replacing the entire collection.
- Use latches/barriers to reproduce race conditions deterministically; always re-read final state after workers finish.
- Optimistic locking protects the workflow store; use LDAP Assertion Control only when supported by the server and verified by tests.
- Replica lag can create false mismatches; never trigger compensation from a single stale replica read.
- JDBC `@Transactional` does not roll back LDAP side effects; cleanup and compensation must be tested explicitly.
- A thorough test suite covers compensation, retries, idempotency, duplicate events, concurrency, replication, and cleanup.

## References

- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): semantics of LDAP Modify requests and result codes.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): assertion conditions for concurrency-controlled updates.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805.html): optional LDAP transaction extension and scope limits.
- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): Spring LDAP test support and test context management.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): lookup, modify, bind, and unbind.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): Spring TestContext integration and test application context management.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): test lifecycle, assertions, and parallel execution.
- [Testcontainers for Java](https://java.testcontainers.org/): running dependent services in containers for integration tests.
