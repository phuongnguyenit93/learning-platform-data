# Testing Failures Mid-Chain Across Bind, Modify, and Delete in Spring LDAP

A directory workflow sometimes consists of multiple consecutive operations: creating an entry, updating attributes, and then deleting the entry or temporary resource. If an operation in the middle fails, do the earlier changes automatically revert to their initial state? In **Spring LDAP**, the default answer is **no**. Each LDAP request has its own outcome; a standard sequence of `LdapTemplate` calls does not automatically become an atomic transaction across the whole chain.

For example, an application tries to create a temporary account `uid=tx-demo-01`, change `description` from `created` to `updated`, and then delete the account. If the delete step is rejected due to an ACL, the entry may **still exist with the updated value**. If the network drops after the server processes the delete command but before the client receives the response, the application does not even know for sure whether the operation was applied.

This lesson belongs to the **Transaction** chapter of the **SPRING_LDAP** module. We will build a testable sequence of operations, inject controlled failures, verify the actual state in the directory after each failure, and determine when compensation, idempotency, or a server-supported transaction mechanism is required.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `bind` for **creating an entry** in `LdapTemplate` from an **LDAP Bind** for authenticating a connection.
2. Identify the atomicity boundary of a single LDAP request and the limits of a `bind → modify → delete` chain.
3. Build an expected state matrix when errors occur before, during, or after each operation.
4. Write integration tests with a test LDAP server, JUnit, and controlled fault injection.
5. Distinguish explicit server-returned errors from **timeout/lost-response** scenarios with unknown state.
6. Evaluate when a **compensating transaction** can be attempted, verify rollback conditions, and design safe retries.
7. Apply least-privilege principles, LDAPS/StartTLS, isolated test data, and controlled cleanup.

## 2. Clarifying the Word "Bind" Before Testing

In Spring LDAP, two operations carry the word **bind** with completely different meanings:

| API or Operation | Meaning | Does It Modify an Entry? |
|---|---|---|
| `LdapTemplate.bind(dn, object, attributes)` | **Create/bind a new entry** in the LDAP tree at DN | Yes, creates the entry if the server accepts it |
| LDAP **Bind Request** / `ContextSource.getContext(principal, password)` | Authenticate identity on the LDAP connection | Not an entry creation operation |
| `LdapTemplate.modifyAttributes(...)` | Update entry attributes | Yes |
| `LdapTemplate.unbind(dn)` | **Delete entry** at DN | Yes, deletes the entry if the server accepts it |

In the **bind → modify → delete** chain of the Transaction chapter, `bind` usually means **creating an entry with `LdapTemplate.bind(...)`**, and `delete` corresponds to `LdapTemplate.unbind(...)`. This lesson uses that meaning for data operations.

An application may have to perform an **LDAP Bind for authentication** before it is permitted to execute the three-operation chain above. An authenticating LDAP Bind only establishes the context's identity and ACL permissions; it **is not part of any entry creation/update/deletion transaction**. Service bind passwords are sensitive credentials and must be protected with TLS.

## 3. LDAP-Level Atomicity Differs from Multi-Step Transactions

An LDAP server handles individual operations like Add, Modify, and Delete separately. Within a single **Modify Request**, the list of attribute modifications must be applied by the server as one atomic unit per the LDAP protocol: if one change in the request is invalid, the server must not leave that request partially applied. However, **the atomicity of one Modify Request does not extend to Add or Delete in other requests**.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP Application
    participant Dir as LDAP Server
    App->>Dir: Add entry (LdapTemplate.bind)
    Dir-->>App: Success
    App->>Dir: Modify entry (modifyAttributes)
    Dir-->>App: Success
    App->>Dir: Delete entry (LdapTemplate.unbind)
    Dir-->>App: insufficientAccessRights
    Note over App,Dir: No default shared transaction
    App->>Dir: Read entry to verify post-state
    Dir-->>App: Entry still exists and was modified
~~~

Without any other transaction/compensation mechanism configured, this sequence can pass through these states:

| Processing Milestone | State of Entry `uid=tx-demo-01` |
|---|---|
| Before running | Does not exist |
| After `LdapTemplate.bind(...)` succeeds | Exists with `description=created` |
| After `modifyAttributes(...)` succeeds | Exists with `description=updated` |
| After `LdapTemplate.unbind(...)` succeeds | No longer exists |
| Delete fails after first two steps succeed | **Still exists**, usually with `description=updated` |

**Do not call all three steps atomic merely because Java runs them in one method.** Using `@Transactional` also does not automatically ensure LDAP operations roll back without an appropriate transaction manager and configuration for LDAP.

## 4. Failure Matrix by Position in the Chain

Before writing tests, agree on the **postcondition state** for each failure point. The following table describes typical behavior when **there is no transaction/compensation mechanism for the chain**.

| Failure Point | Operations Guaranteed to Have Succeeded | Post-State to Verify | Illustrative Error Types |
|---|---|---|---|
| Failed to open connection or service bind authentication failed | None | No new entry | TLS, DNS, service credentials |
| Entry-creating `bind` rejected | None | New entry not created | Missing Add permission, duplicate DN |
| Fault injected **after Add** and before Modify | Add | Entry exists with `description=created` | Test exception |
| Modify rejected by server | Add | Entry usually still exists with pre-Modify value | Missing Modify permission, invalid schema |
| Fault injected **after Modify** and before Delete | Add, Modify | Entry exists with `description=updated` | Test exception |
| Delete rejected by server | Add, Modify | Entry still exists with updated value | Delete ACL, entry has children |
| Delete succeeds and response reaches client | Add, Modify, Delete | Entry no longer exists | No error |
| Connection drop/timeout waiting for Delete response | Add and Modify confirmed; Delete unknown | **Must re-read/reconcile**, do not guess | Read timeout, network reset |
| Error while running compensating action | Some steps already occurred | May leave **partially compensated** state | Connection loss, ACL, or data conflict |

For explicit errors returned by the server, you can rely on that operation's result to confirm failure. For timeouts or lost responses, **the client does not always know whether the server processed the request**. Blind retries are especially dangerous if the operation is non-idempotent or another process is concurrently editing the entry.

## 5. Preparing a Test Environment with Safe Boundaries

### 5.1. LDAP Tree and Permissions for the Test Account

An integration environment should use an LDAP container/embedded directory or a staging server authorized for testing. For example:

~~~text
dc=example,dc=org
├── ou=tx-tests
│   └── uid=tx-demo-01           # entry created by test, initially absent
└── ou=system
    └── cn=svc-tx-test          # dedicated service account for tests
~~~

The account `cn=svc-tx-test,ou=system,dc=example,dc=org` should only have permissions to read, create, modify, and delete entries **inside `ou=tx-tests`**, with no permissions on production OUs or real users' password attributes.

Principles for setting up tests:

1. Each test creates a new DN with a random identifier or dedicated namespace to avoid colliding with parallel tests.
2. Tests have delete permission **only on entries created by the test**, and run cleanup in `finally`/`@AfterEach` so no stray data remains.
3. For ACL failure cases, use a test account with different permissions on the **test branch**, never alter production ACLs.
4. Connect to LDAP via **LDAPS or StartTLS** with CA/hostname verification, even when testing on staging.
5. Log just enough detail: test case ID, test DN, step name, and error code; **never log passwords**, authentication credentials, or sensitive values.
6. If using an embedded server, confirm it accurately models the ACLs, schemas, timeouts, and real handling you need to verify; do not assume from an in-memory test that production behaves identically.

### 5.2. Illustrative Spring Boot Configuration

Assume the application uses Spring LDAP and `LdapTemplate` is injected via auto-configuration:

~~~yaml
# application-ldap-it.yml — only for integration tests with write access
spring:
  ldap:
    urls: ${LDAP_TEST_URL:ldaps://ldap-test.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_TEST_BIND_DN}
    password: ${LDAP_TEST_BIND_PASSWORD}
~~~

Example environment variables pointing to the test LDAP:

~~~text
LDAP_TEST_URL=ldaps://ldap-test.example.org:636
LDAP_TEST_BIND_DN=cn=svc-tx-test,ou=system,dc=example,dc=org
LDAP_TEST_BIND_PASSWORD=(provided from secret manager)
~~~

This is a **test configuration**, not a configuration for running against real production LDAP. Use an appropriate truststore, restrict network access, timeouts, and connection counts; never downgrade to unencrypted connections just to make a test pass TLS errors.

## 6. Building the Operation Chain with `LdapTemplate`

The example below uses **a single test entry** so the state after each step is easy to observe. The create → modify → delete sequence on the same entry is **an exercise for testing atomicity and failures**, not an optimal business workflow; in practice, steps often touch different DNs.

### 6.1. Practice Class with Deterministic Fault Injection Points

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

// Used only in test fixtures to inspect step-by-step state.
public class LdapChainExercise {

    public enum StopAfter {
        NONE, AFTER_CREATE, AFTER_MODIFY
    }

    public static class InjectedFailure extends RuntimeException {
        public InjectedFailure(String step) {
            super("Injected failure after " + step);
        }
    }

    private final LdapTemplate ldapTemplate;

    public LdapChainExercise(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name dnFor(String uid) {
        return LdapNameBuilder.newInstance()
                .add("ou", "tx-tests")
                .add("uid", uid)
                .build();
    }

    public void run(String uid, StopAfter stopAfter) {
        Name dn = dnFor(uid);
        Attributes attributes = new BasicAttributes(true);

        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");

        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", "Transaction Demo");
        attributes.put("sn", "Demo");
        attributes.put("description", "created");

        // Step 1 — create entry (bind here is NOT login).
        ldapTemplate.bind(dn, null, attributes);
        if (stopAfter == StopAfter.AFTER_CREATE) {
            throw new InjectedFailure("create");
        }

        // Step 2 — update attribute of the same entry.
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", "updated")
            )
        });
        if (stopAfter == StopAfter.AFTER_MODIFY) {
            throw new InjectedFailure("modify");
        }

        // Step 3 — delete the test entry.
        ldapTemplate.unbind(dn);
    }
}
~~~

**Technical explanation:**

- `dnFor` constructs a DN relative to `spring.ldap.base`: `uid=<uid>,ou=tx-tests,dc=example,dc=org`. Use `LdapNameBuilder` to escape DN components with proper syntax rather than string-concatenating user values into a DN.
- `LdapTemplate.bind(...)` creates the entry with the required object classes and attributes. `inetOrgPerson` has schema requirements such as `cn` and `sn`; test data must conform to the server's schema.
- `modifyAttributes(...)` executes one LDAP Modify Request, here replacing `description` with `updated`.
- `unbind(...)` deletes the entry; the test never calls it with a DN outside the `tx-tests` OU.
- `StopAfter` raises an error **immediately after the server has returned success** for the specified step. This is a deterministic way to test state, without pretending to model every kind of network failure.

> **Distinguishing fault injection methods:** `AFTER_MODIFY` simulates an interruption *before sending Delete*, so the test verifies the state "Add and Modify succeeded, Delete has not run." To test **Delete actually rejected by the server**, use ACLs/schemas/child entries in the test directory or an adapter capable of returning an error on the Delete call itself.

### 6.2. Success Flow

When calling:

~~~java
LdapChainExercise exercise = new LdapChainExercise(ldapTemplate);
exercise.run("tx-demo-01", LdapChainExercise.StopAfter.NONE);
~~~

Final result: entry `uid=tx-demo-01,ou=tx-tests,dc=example,dc=org` **no longer exists**. However, three write operations were sent to the server. Never use "entry no longer exists" to infer that no intermediate changes occurred or no write requests were executed.

## 7. Integration Testing with JUnit: Proving Intermediate State

An integration test against a real test LDAP server uncovers connection behavior, schema rules, and directory errors that mocking `LdapTemplate` cannot fully simulate.

### 7.1. Test Stopping After Modify

Assume the Spring Boot test profile `ldap-it` configures `LdapTemplate` against the test directory and runs only in authorized environments:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-it")
@EnabledIfEnvironmentVariable(
        named = "RUN_LDAP_WRITE_IT", matches = "true")
class LdapChainIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void updatedEntryRemainsWhenDeleteIsNeverReached() {
        LdapChainExercise exercise =
                new LdapChainExercise(ldapTemplate);
        String uid = "tx-" + UUID.randomUUID();
        Name dn = exercise.dnFor(uid);

        try {
            assertThatThrownBy(() -> exercise.run(
                    uid, LdapChainExercise.StopAfter.AFTER_MODIFY))
                .isInstanceOf(LdapChainExercise.InjectedFailure.class);

            String description = ldapTemplate.lookup(
                dn,
                (AttributesMapper<String>) attrs ->
                    attrs.get("description").get().toString()
            );

            assertThat(description).isEqualTo("updated");
        } finally {
            // Cleanup targets only the DN created for this test.
            try {
                ldapTemplate.unbind(dn);
            } catch (NameNotFoundException ignored) {
                // If creation failed, there is nothing to clean up.
            }
        }
    }
}
~~~

Expected result: the test throws `InjectedFailure`, yet the subsequent lookup still reads `description=updated`. This proves **a Java exception does not automatically roll back LDAP requests already accepted by the server**.

Never run this test with an account that has write permissions to a production directory. If the test LDAP permissions disallow deletion or data has children, cleanup must use a dedicated mechanism/fixture and clearly report remaining data rather than using broad admin privileges to force-delete.

### 7.2. Additional Tests to Add

You do not need to duplicate the entire JUnit class for each case; reuse the fixture above to verify:

| Test Case | How to Set Up Scenario | Key Assertion |
|---|---|---|
| **Happy path** | `StopAfter.NONE` | Entry deleted at the end; no longer in directory |
| Error after Create | `StopAfter.AFTER_CREATE` | Entry exists with `description=created`; Modify/Delete did not run |
| Error after Modify | `StopAfter.AFTER_MODIFY` | Entry exists with `description=updated`; Delete did not run |
| Create rejected | Bind DN lacks Add permission or duplicate DN | Existing entry not overwritten; error properly classified |
| Modify rejected | Service account has Add permission only, no Modify permission | Created entry still exists, attributes unchanged |
| Delete rejected | ACL denies Delete on test-created entry | Entry still exists with updated value |
| Delete on entry with children | Build valid child entry, call Delete on parent per server policy | `notAllowedOnNonLeaf` error if server forbids non-leaf deletion |
| Server timeout after sending Delete | Test proxy drops response in a controlled scenario | Re-read entry to determine post-state; do not guess |
| Invalid schema on Modify | Modify an attribute violating schema in test directory | Modify Request is not partially applied |
| Error in cleanup | Block Delete in a controlled cleanup branch | Test clearly reports DN and leftover state without masking original error |

**Tests must not assert only exceptions.** For operation chains with side effects, **re-read the directory** via lookup/search to assert postconditions. If a test checks only that an exception occurred, it can still PASS even when the entry sits in an invalid state or leaves stray data behind.

## 8. Triggering Real Modify/Delete Failures with ACLs and Schemas

Fault injection at boundaries is useful, yet by itself insufficient to verify server-side request rejection. Add tests with a **real directory or compatible emulator** enforcing test-scoped permissions:

### 8.1. Modify Failing Due to Missing Permissions

1. Use a service account allowed to **Add** entries in `ou=tx-tests` without permission to **Modify** the target attribute.
2. Create an entry with `description=created`.
3. Send `modifyAttributes(...)` to set `description=updated`.
4. Confirm LDAP returns the appropriate permission error (such as `insufficientAccessRights`, depending on server/ACLs).
5. Re-read the entry using a test account with read permissions; confirm `description` was not changed.
6. Clean up the entry using an authorized cleanup account.

### 8.2. Delete Failing Due to ACLs

1. Use an identity with Add/Modify permissions that is blocked from Delete on test entries.
2. Create and update the entry successfully.
3. Attempt `LdapTemplate.unbind(dn)`.
4. Confirm Delete is rejected by the server.
5. Re-read `description=updated`, confirming the first two steps remain present.
6. Clean up via a separate cleanup mechanism, avoiding accidentally granting overly broad delete permissions to the production workflow.

If the server hides the entry or returns a different code due to ACL policy, the test must record **the LDAP result code, bind identity, OU, and re-read result** rather than forcing all errors into a single generic exception.

### 8.3. Modify Containing Multiple Changes in One Request

To test atomicity **within a single Modify Request**, build a request with at least two changes: one valid and one violating the schema. The result must be that the request **is not partially applied**. Verify afterward by re-reading **both attributes**.

Do not confuse this with testing the three-request chain: a server can apply one Modify Request atomically while still preserving the earlier Add when Modify fails.

## 9. Transactions in Spring LDAP: Limitations You Must Understand

### 9.1. "Calling `@Transactional` Rolls Back Everything" — False

`@Transactional` only has effect when operations execute under an **appropriate transaction manager** and the resource type supports a matching transaction mechanism. Using `DataSourceTransactionManager` for a relational database does not automatically roll back LDAP Add/Modify/Delete calls.

For LDAP, distinguish three situations:

| Mechanism | Nature | What Must Not Be Assumed |
|---|---|---|
| Standard `LdapTemplate` calls | Each LDAP request acts independently | No default chain-wide rollback |
| Spring LDAP **compensating transaction** (if supported by version/config) | Records state and invokes **reverse compensating** operations on rollback | Not an LDAP server atomic transaction; compensation can fail |
| **LDAP Transactions Extended Operation** (RFC 5805) | Server-side transaction extension **if implemented and permitted by server** | Not a default feature of every LDAP server or automatically used by every Spring LDAP configuration |

In Spring LDAP, documentation on **compensating transaction support** describes how corresponding compensating changes are executed; exact classes/APIs must be checked against your version in use. A compensating transaction may attempt to delete a newly created entry or restore modified attributes, yet still depends on ACLs, prior data, connectivity, operation ordering, and concurrent changes.

**Never declare "rollback succeeded" just because the framework invoked a rollback callback.** You must verify actual directory state and monitor cases where compensating operations fail.

### 9.2. Compensating in Reverse When a Step Fails

A real business workflow might be **create entry A → modify entry B → delete entry C**. If the last step fails, the application may need to:

1. Restore **B's exact prior state**, based on a version-checked snapshot.
2. Delete entry A only if A was genuinely created by that workflow and has not been altered by another process.
3. Attempt to restore C only if C was actually deleted and the application has complete data and sufficient permissions to restore it.
4. Record failed compensating operations for manual handling or reconciliation jobs.

This is a business-level **saga/compensation** pattern. You must define dependencies and which data may be reversed; "reverting an attribute to its old value" can overwrite updates from another process if state is not checked.

In the exercise of creating → modifying → deleting **the same entry**, the expected state after success is "absent." If Delete is rejected and the workflow wants to undo everything, a compensating action would be deleting the entry just created by the workflow—**yet Delete is the very request being rejected**, so this style of compensation can fail too. That is why you must design **reconciliation and post-failure recovery**, instead of assuming a feasible undo step always exists.

### 9.3. Timeouts and Requests with Unknown Outcomes

An important failure mode:

~~~text
Application          LDAP Server
   |  Delete request    |
   |------------------->|
   |                    | Entry was deleted
   |   (lost response)  X
   |       TIMEOUT      |
~~~

If the application retries Delete, the server may report `noSuchObject` because the entry was already deleted in the first attempt. In that case, the new error message **does not prove the original Delete failed**.

The handling strategy depends on the business postcondition: if the goal is "the entry no longer exists," an appropriately authorized lookup confirming the entry is absent can satisfy reconciliation. However, you must be certain **the DN is exact, search permissions are sufficient, and no other process recreated an entry at that DN**; ideally use an immutable workflow identifier/marker.

## 10. Retries, Idempotency, and Concurrency Handling

| Operation | What Blind Retries Can Hit | Safer Design |
|---|---|---|
| **Create (`bind`)** | Entry already exists, or an entry at the same DN was created by another process | Check owner/marker, business lock, or idempotency key; never overwrite blindly |
| **Modify** | Repeated operations shift values or overwrite concurrent updates | Read state/version, compare conditions, or use server-appropriate sync mechanisms |
| **Delete (`unbind`)** | `noSuchObject` after an earlier Delete succeeded | Reconcile postconditions and identity before treating as success |
| **Compensation** | Deleting/restoring the wrong entry or wrong version | Attach operation ID, verify snapshots, and control concurrency |

A general solution is assigning a dedicated **operation ID** to the workflow and storing processing state in a trusted store (such as the business database). When retrying:

1. Read the prior operation status first.
2. Reconcile current LDAP state with known postconditions.
3. Only resume or compensate steps that still need execution.
4. Record completed steps with an appropriate idempotency mechanism.
5. Alert if state is contradictory or cannot be verified with certainty.

If the application writes to both a database and LDAP, **JDBC/JPA transactions do not automatically encompass LDAP**. Evaluate outbox, reliable events, saga, or reconciler patterns according to business consistency requirements.

## 11. Security and Operational Testing Criteria

Failure tests must also verify system safety:

- **Authentication:** service bind and user bind are connection authentication operations, never to be confused with `LdapTemplate.bind` entry creation.
- **Authorization:** the service account only has permissions inside the test OU and cannot Add/Modify/Delete real entries outside that scope.
- **TLS:** LDAPS or StartTLS verifies certificates/hostnames; TLS errors must halt the flow before sending credentials.
- **Pooling:** LDAP contexts carry the right identity; user-bound connections must never leak into the service account pool.
- **Logging:** never log passwords, hashes, or secrets; include operation ID, test DN, failed step, exception type, and correlation ID for reconciliation.
- **Timeouts:** enforce reasonable timeouts and distinguish uncertain post-state errors from definitive server rejections.
- **Cleanup:** tests clean up data within their granted scope; cleanup failures are reported for handling without hiding the primary test error.
- **No broad default privileges:** never run write integration tests against production or using a directory-wide admin account.

### 11.1. Acceptance Matrix for the Test Suite

| Criterion | Evidence to Collect | PASS When |
|---|---|---|
| Happy path | Log of three steps and final lookup | Entry no longer exists |
| Error after Create | Exception and attribute lookup | Entry remains with initial value |
| Error after Modify | Exception and attribute lookup | Entry remains with modified value |
| Modify truly rejected | LDAP result code + lookup | Create state remains, Modify was not applied |
| Delete truly rejected | LDAP result code + lookup | Entry still exists after Modify |
| Lost Delete response | Proxy test logs and reconciliation | No blind retry; result verified |
| Compensation enabled | Compensating action logs and readback | State restored per policy or failure portion clearly logged |
| Permissions and TLS | ACL, certificate, and hostname tests | Cannot escape test OU, no plaintext passwords sent |
| Cleanup | List of test-created DNs | No stray entries left or specific leftover report produced |

## 12. Self-Check Questions and Exercises

### Exercises

1. Create an `ou=tx-tests` OU on a test directory; grant Add/Modify/Delete permissions specifically to a test account.
2. Run `LdapChainExercise` with `StopAfter.NONE`; verify the entry no longer exists.
3. Run with `AFTER_CREATE` and `AFTER_MODIFY`; after each failure, re-read the entry to record its state.
4. Create a test identity permitted to Add/Modify yet **denied** Delete; prove Delete is truly rejected and the modified entry remains.
5. Use a fault proxy in staging to drop the Delete response; observe the indeterminate state and implement a reconciliation step.
6. Design an operation ID and describe retry behavior if the previous Delete succeeded while the response was lost.

### Questions

1. How does `LdapTemplate.bind(...)` differ from an authenticating LDAP Bind Request?
2. If Add succeeds and Modify is rejected, does the newly created entry automatically disappear?
3. Does the atomicity of one LDAP Modify Request guarantee atomicity across preceding/following Add and Delete requests?
4. Why does `@Transactional` with a JDBC transaction manager not automatically roll back LDAP operations?
5. After a timeout calling Delete, can you conclude the entry definitely still exists?
6. Why is a test that injects an error after Modify not proof that the LDAP server rejects Delete?
7. When implementing compensating transactions, why is logging "rollback attempted" insufficient to confirm data was restored?

**Answer hints:** (1) `LdapTemplate.bind` creates an entry; an LDAP Bind Request authenticates a connection. (2) No, Add was already accepted by the server; reconciliation or compensation is needed. (3) No, each request has its own boundary. (4) LDAP is a separate resource and needs an appropriate transaction mechanism. (5) No; the server may have deleted it while the response was lost. (6) That test only proves Delete was not called; you need a test where the server returns a real Delete error. (7) You need post-state readback and error handling when compensating operations fail.

## References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP)](https://www.rfc-editor.org/rfc/rfc4511): Add, Modify, Delete, Bind, and per-operation processing rules.
- [RFC 5805 — Lightweight Directory Access Protocol (LDAP) Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional server-side LDAP Transactions Extended Operation.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, and version-specific transaction/compensation support.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, `PlatformTransactionManager`, and transaction management scope.

## Conclusion

Testing failures midway through **`LdapTemplate.bind → modifyAttributes → unbind`** must focus on **the actual directory state after each step**, because standard LDAP chains have no default atomic rollback. Distinguish entry-creating bind from authenticating bind, inject controlled faults to verify each boundary, and add cases where the server rejects Modify/Delete or drops responses on timeout. If a workflow requires multi-step consistency, design compensating transactions or a server-compatible transaction mechanism paired with idempotency, reconciliation, and testing of real recovery.
