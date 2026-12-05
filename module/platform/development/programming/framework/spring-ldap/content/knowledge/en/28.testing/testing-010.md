# Cleaning Up Test Data and Isolating Parallel Tests

In **Spring LDAP**, integration tests often create users, groups, or organizational units (OUs), modify attributes, rename DNs, or delete entries on a real test-dedicated LDAP server. These operations mutate state **outside the JVM**. If a test exits without cleaning up its data, subsequent runs may fail with `entryAlreadyExists`, altered search counts, or unrelated permission errors. When tests run in parallel, two cases using the same DN can also delete each other's data and produce hard-to-reproduce *flaky* failures.

This lesson belongs to the **Testing** chapter of the **SPRING_LDAP** module and explains how to design **owned, per-test isolated test data and safe cleanup**. Examples focus on `ContextSource`, `LdapTemplate`, and JUnit 5; the principles apply equally to `LdapClient`, ODM, LDAP test containers, and CI pipelines. The examples assume a test directory with base DN `dc=example,dc=org`. All DNs, accounts, and values below are illustrative for a **dedicated test environment**, not instructions for operating against production LDAP.

## 1. Why Do LDAP Integration Tests Need Explicit Cleanup?

An ordinary test may only allocate Java objects in memory that are collected by the GC once it finishes. With LDAP, an operation such as:

```java
ldapTemplate.bind(personDn, null, attributes);
```

writes an entry onto the server. Exiting the JVM, rolling back `@Transactional` on a separate database, or resetting Mockito **does not make the LDAP entry disappear**.

Common failure modes:

| Symptom | Cause | Prevention |
| --- | --- | --- |
| Passes alone, fails in the full suite | Two tests both create `uid=alice` at the same DN | Give each test its own OU or directory |
| Re-running pipeline hits `entryAlreadyExists` | Leftover data from an earlier run was not removed | Guarded cleanup + run identifiers |
| A test finds more entries than expected | Search extends beyond the fixture boundary | Restrict search base to the test's own branch |
| Test A deletes an entry that Test B uses | Cleanup targets fixed names or shared subtrees | Each test deletes only resources it owns |
| Failure during setup leaves entries behind | Cleanup only runs after assertions succeed | Use `@AfterEach`/`finally` and record DNs before I/O |
| Test mutating schema or ACL breaks other tests | Shared server-wide configuration | Dedicated directory or serialize tests with global effects |

**Do not assume transactions wrap LDAP calls.** A sequence of `bind`, `modifyAttributes`, `rename`, and `unbind` calls is normally not rolled back automatically when an assertion fails.

## 2. Choosing the Right Isolation Level

Distinguish *tests that do not call a real LDAP server* from *integration tests against a real LDAP server*. Each level carries different confidence and cost.

| Level | Setup | Best For | Limitations |
| --- | --- | --- | --- |
| **Unit test** | Mock `LdapTemplate` or directory port | Validating DN/filter construction and exception handling | Does not prove real schema, ACL, TLS, or search behavior |
| **Dedicated OU per test** | Create `ou=case-<id>,ou=tests` | CRUD/search within the same schema/server | Still shares schema, ACLs, load, and server config |
| **Dedicated OU per worker/build** | `ou=run-<id>,ou=tests` containing per-test OUs | Multi-JVM pipelines or CI jobs | More lifecycle management; still shares the server |
| **Dedicated LDAP instance per suite/worker** | Container or ephemeral directory | Testing conflicts, administration, config, and server-wide effects | Higher startup and resource provisioning cost |
| **Shared test server with immutable fixtures** | Read-only access to seeded data with restricted permissions | Certain lookup tests | Unsuitable when tests write data or modify ACLs |

**Practical default:** for standard CRUD tests, create a **dedicated branch per test** and clean up everything inside that branch. For tests changing schemas, password policies, server config, truststores, referrals, or shared ACLs, **a separate OU is not enough**; use a dedicated LDAP instance or serialize execution.

## 3. Designing an Owned Test Data Tree

Assume a test administrator created **once** in the test directory:

```ldif
dn: ou=tests,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: tests
```

The test application uses base DN `dc=example,dc=org`. Each test creates its own branch:

```text
dc=example,dc=org                     (base from ContextSource)
└── ou=tests                           (shared test branch, never delete)
    ├── ou=case-8c1d...                (owned by test A)
    │   ├── uid=alice                  (A's fixture)
    │   └── cn=developers              (A's fixture)
    └── ou=case-f405...                (owned by test B)
        └── uid=alice                  (B's fixture, different DN from A)
```

Both tests can use the leaf RDN `uid=alice` because their **full DNs differ**. For example:

```text
uid=alice,ou=case-8c1d,ou=tests,dc=example,dc=org
uid=alice,ou=case-f405,ou=tests,dc=example,dc=org
```

### 3.1. Rules for Generating Test Identifiers

- Generate collision-free branch names, such as `case-` plus a UUID. Across multiple pipelines/JVMs, also include a sanitized build/worker ID.
- Build RDNs with `LdapNameBuilder`; never concatenate DNs from untrusted input strings.
- Keep **exactly one shared parent** such as `ou=tests` managed by the test environment; individual tests **must never delete** this parent.
- Each test creates, searches, modifies, or deletes entries only within its owned OU, except tests specifically designed to verify permissions or scope boundaries.
- **Never reuse real people's data** and never use production admin credentials to run tests.

Example building a DN relative to `ContextSource.base`:

```java
import java.util.UUID;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

String caseId = "case-" + UUID.randomUUID()
        .toString().replace("-", "");

LdapName testOuDn = LdapNameBuilder.newInstance()
        .add("ou", "tests")
        .add("ou", caseId)
        .build();

LdapName personDn = LdapNameBuilder.newInstance(testOuDn)
        .add("uid", "alice")
        .build();
```

When `ContextSource` already configures base `dc=example,dc=org`, `testOuDn` above is `ou=case-...,ou=tests`; do not append the base a second time when passing it to `LdapTemplate.bind` or `unbind`.

## 4. The Setup → Test → Teardown Lifecycle

A test lifecycle should cleanly separate data preparation, assertions, and cleanup:

```mermaid
flowchart TD
    A["Generate unique ID and test-owned DN"] --> B["Record DN to be created"]
    B --> C["Create fixture OU"]
    C --> D["Create child entries / run test case"]
    D --> E["Assert results"]
    E --> F["Teardown: delete children before parent"]
    C -->|Exception| F
    D -->|Exception| F
    F --> G["Report cleanup failure if it fails"]
```

**Why record the DN before calling the server?** If `bind` succeeded on the server but the connection dropped before the client received the response, the application sees an exception even though the entry actually exists. If cleanup only registered the DN **after** `bind` returned, that entry would be leaked. Because the test chooses the target DN itself, it can record it up front and clean up based on actual state.

### 4.1. Complete Example with JUnit 5 and `LdapTemplate`

Assume the project has a **Spring Boot test context** providing an `LdapTemplate` bean pointed at a test directory where parent `ou=tests` already exists. The example uses `@SpringBootTest`; if your application does not use Spring Boot, use `@SpringJUnitConfig` with equivalent configuration.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class IsolatedPersonDirectoryIT {

    private static final LdapName TESTS_PARENT =
            LdapNameBuilder.newInstance()
                    .add("ou", "tests").build();

    @Autowired
    private LdapTemplate ldapTemplate; // Points to TEST LDAP, not production.

    // JUnit 5 creates a new test instance per test method by default.
    private final List<LdapName> ownedDns = new ArrayList<>();
    private LdapName caseDn;

    @BeforeEach
    void createCaseOu() {
        String id = "case-" + UUID.randomUUID()
                .toString().replace("-", "");
        caseDn = LdapNameBuilder.newInstance(TESTS_PARENT)
                .add("ou", id)
                .build();

        Attributes ouAttrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("organizationalUnit");
        ouAttrs.put(classes);
        ouAttrs.put("ou", id);

        // Register BEFORE I/O so cleanup still runs if the bind response is lost.
        registerOwnedDn(caseDn);
        ldapTemplate.bind(caseDn, null, ouAttrs);
    }

    @Test
    void createsAndReadsPersonInsideItsOwnOu() {
        LdapName personDn = LdapNameBuilder.newInstance(caseDn)
                .add("uid", "alice").build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", "alice");
        attrs.put("cn", "Alice Test");
        attrs.put("sn", "Test");

        registerOwnedDn(personDn);
        ldapTemplate.bind(personDn, null, attrs);

        String actualName = ldapTemplate.lookup(
                personDn,
                (AttributesMapper<String>)
                        entry -> (String) entry.get("cn").get());

        assertEquals("Alice Test", actualName);
    }

    @AfterEach
    void cleanupOwnedEntries() {
        if (caseDn == null) {
            return;
        }

        // Validate the ENTIRE scope before deleting any entry.
        if (caseDn.equals(TESTS_PARENT)
                || !caseDn.startsWith(TESTS_PARENT)) {
            throw new IllegalStateException(
                    "Test root DN is unsafe for cleanup");
        }
        for (LdapName dn : ownedDns) {
            if (!dn.startsWith(caseDn)) {
                throw new IllegalStateException(
                        "Refusing to delete DN outside test case branch");
            }
        }

        // Deeper DNs are deleted first so parents have no remaining children.
        List<LdapName> childrenFirst = ownedDns.stream()
                .distinct()
                .sorted(Comparator.comparingInt(LdapName::size).reversed())
                .toList();

        RuntimeException cleanupError = null;
        for (LdapName dn : childrenFirst) {
            try {
                ldapTemplate.unbind(dn);
            } catch (NameNotFoundException alreadyGone) {
                // Allow idempotency only when the entry genuinely does not exist.
            } catch (RuntimeException ex) {
                if (cleanupError == null) {
                    cleanupError = new IllegalStateException(
                            "Failed to clean up all LDAP fixtures", ex);
                } else {
                    cleanupError.addSuppressed(ex);
                }
            }
        }
        if (cleanupError != null) {
            throw cleanupError; // Do not silently let the test PASS.
        }
    }

    private void registerOwnedDn(LdapName dn) {
        if (caseDn == null
                || !caseDn.startsWith(TESTS_PARENT)
                || !dn.startsWith(caseDn)) {
            throw new IllegalArgumentException(
                    "DN does not belong to the active test");
        }
        ownedDns.add(dn);
    }
}
```

Key properties of this example:

1. **Each test method gets a unique OU**, so `uid=alice` never collides with another test's DN. The code relies on JUnit Jupiter's **default `PER_METHOD` lifecycle**; never switch to `@TestInstance(PER_CLASS)` and let concurrent methods mutate a shared `ownedDns` list.
2. **Register before writing** to handle cases where the server processed the request but the client lost the response.
3. **Delete deeper DNs first**: user entries are removed before the test's OU. If LDAP reports the OU still has an unregistered child, cleanup fails visibly instead of blindly wiping the subtree.
4. **Validate boundaries** before issuing any delete. `LdapName.startsWith` compares DN components in JNDI order, accurately matching ancestor branches even though DN strings are displayed leaf-to-root.
5. Ignore only `NameNotFoundException` for entries already gone; **never** ignore permission, connection, schema, or `notAllowedOnNonLeaf` errors.
6. `@AfterEach` ensures cleanup runs after the test even if assertions throw. When multiple teardown errors occur, secondary errors are preserved via `addSuppressed` for diagnostics.

**Limitation of this example:** the fixture only creates **one level of child entries**. When tests also create nested OUs, groups, aliases, or renames, register every involved DN or use a guarded subtree cleanup. A test failing during setup due to config/ACLs can also cause teardown to fail; that signals unready test infrastructure and must not be swallowed.

## 5. Cleanup Must Have Safe Boundaries and Be Auditable

A teardown routine must never simply run "delete every entry matching filter `(uid=*)`." A filter does not prove data ownership; a misconfigured search base could cause a test to wipe entries out of scope.

### 5.1. Mandatory Rules

- **Explicitly owned branch names:** give every test a `caseId`; when needed, include `runId` and `workerId` in the path or metadata for traceability.
- **Never delete shared roots:** `dc=example,dc=org`, `ou=tests`, and other tests' fixture branches are off-limits.
- **Never take DNs to delete from raw input** or unbounded search results and pass them straight to `unbind`.
- **Check DNs structurally:** parse with `LdapName` and verify membership in the test's branch; avoid using `String.endsWith` for subtree checks.
- **Delete children before parents:** LDAP typically rejects deleting an entry that still has subordinates; standard `unbind` is not an automatic "tree delete."
- **Log cleanup failures:** record `runId/caseId`, operation type, and normalized error codes; never log passwords or full attribute dumps.
- **Avoid overly broad admin privileges:** test accounts should only hold permissions on the test subtree.

### 5.2. Should You Use Recursive Delete?

Some utilities or APIs support tree deletion in their own way, yet that is a **high-risk** choice if given the wrong DN. Consider it only when:

1. A test-dedicated directory is used, or the subtree DN has been verified to belong to the newly created unique branch.
2. The deletion helper enforces an allowed root and rejects `ou=tests` or the directory base.
3. Tests cannot write outside that subtree and all credentials used carry test-only permissions.
4. You accept that tree deletion may affect unregistered entries inside that branch; inspect/log before deleting.

Without those guarantees, prefer an **explicit registry of created DNs** deleted in bottom-up order. Any orphaned fixture left behind should be reported rather than silently expanding deletion scope to other branches.

### 5.3. Handling Rename and Move DN

When a test uses `modifyDN` or `LdapTemplate.rename`, the entry's DN changes. A registry storing only the initial DN may not suffice for cleanup.

```text
Before rename:
uid=alice,ou=case-123,ou=tests

After rename:
uid=alice-renamed,ou=case-123,ou=tests
```

You can register **both the target DN prior to renaming** and clean up based on actual state, applying the same boundary checks. If a test moves an entry outside its subtree, OU-based isolation breaks; such tests need a dedicated directory or strictly controlled fixture/teardown logic. When a rename alters child paths, cleanup must resolve post-rename DNs before their parents.

## 6. Running JUnit 5 in Parallel Without Sharing Mutable State

JUnit Jupiter can run tests concurrently when configured. Example `junit-platform.properties` in test resources:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

This configuration only **enables concurrent scheduling**; it **does not automatically isolate LDAP state**. Tests must ensure any shared resources are thread-safe.

| Resource | Safe to Share Under Parallel Execution? | Condition |
| --- | --- | --- |
| Shared `LdapTemplate` bean | Possible, depending on config/provider | Every test keeps its own DNs; connection config is never mutated |
| `ContextSource` with same base/test credentials | Possible, depending on environment | Never alter global config between tests; connections/pooling configured safely |
| Dedicated OU per test | Yes | No other test writes/deletes that OU |
| Shared `member` list / shared entry | No | If intentionally shared, requires explicit concurrency tests and synchronization |
| Server-wide schema/ACL/password policy | Unsafe to mutate concurrently | Use a dedicated LDAP instance or resource locking |
| Shared `ou=tests` folder | Shared as an **immutable parent** | Never deleted or modified by individual tests |

Tests modifying **global resources** may need serialized execution:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class DirectoryPolicyIT {
    @Test
    @ResourceLock(value = "ldap-global-policy",
                  mode = ResourceAccessMode.READ_WRITE)
    void updatesGlobalPolicyOnlyWhenIsolatedByScheduler() {
        // Runs exclusively only if every test touching global policy
        // declares this same resource lock.
    }
}
```

`@ResourceLock` coordinates **only tests running within the same JUnit engine** that declare the matching lock. It does **not** lock other JVMs/CI jobs and does not prevent external applications from modifying the LDAP server. For schema/ACL changes, isolating via a separate server remains far more reliable.

### 6.1. Do Not Let Test Instance Lifecycle Break Isolation

Avoid patterns like:

```java
// Conflict-prone pattern example (do NOT copy):
static String commonDn = "uid=alice,ou=people";
static List<String> createdDns = new ArrayList<>();
```

If multiple tests write to `commonDn`, append/remove on an unsynchronized static registry, or share an `alice` fixture under a shared branch, tests will contend even with distinct method names. Keep **state scoped to each test case**, keep shared LDAP configuration read-only, and avoid creating a mutable entry in `@BeforeAll` that multiple tests mutate.

## 7. Multi-Job CI: Adding a Per-Run Isolation Layer

In CI pipelines, per-test `UUID`s usually prevent DN collisions, but cleanup governance is much easier with a **per-run branch**:

```text
ou=tests
  ├── ou=run-20261127-a1
  │   ├── ou=case-9bf...
  │   └── ou=case-717...
  └── ou=run-20261127-b2
      └── ou=case-f05...
```

Typical workflow:

1. The pipeline generates a unique `runId` (restricting characters and length before using it as an RDN).
2. A job-level fixture creates `ou=run-<id>` under `ou=tests`.
3. Each test creates its own child OU and operates solely beneath it.
4. Per-test cleanup deletes each test's entries and OU; job-level cleanup deletes **only that job's run branch** after confirming no tests remain active.
5. If a job is killed before teardown, a separate test-housekeeping process identifies **inactive old runs** and removes them after a defined retention window.

Caution: never conclude a run is dead **solely because an entry has an old timestamp**. A pipeline might be long-running, paused, or retrying. Orphan cleanup must verify job/lease status or another authoritative signal before deleting.

### 7.1. When Should You Use a Dedicated LDAP Container?

An ephemeral LDAP container is especially valuable for:

- Testing differing schemas or custom attribute types.
- Testing TLS settings, bind authentication, ACLs, and account lockouts.
- Testing referrals, pooling, or reconnection behaviors per configuration.
- Suites with complex writes where avoiding interference with other tests is difficult.

When using Testcontainers or an equivalent container tool:

- Pin image versions and schema/seed configuration; never depend arbitrarily on a shared server.
- Wait until the server is genuinely ready to **accept LDAP binds/searches**, not just until the TCP port opens.
- Inject the dynamic endpoint/port into the test context's `ContextSource` before beans initialize.
- Use dummy credentials; never mount production data; never reuse persistent volumes across jobs unless intentional.
- Stop the container after the suite while still surfacing cleanup failures. Stopping a container does not erase data inside an external volume if that volume is retained.

A dedicated container does not eliminate the need to validate DNs, schemas, or permissions. It simply prevents unintended cross-suite interference and makes environments reproducible.

## 8. Cleanup When Operations Fail or Outcomes Are Uncertain

Different LDAP outcomes require distinct teardown handling:

| Situation | Teardown Handling |
| --- | --- |
| Test created entry, then assertion failed | `@AfterEach` deletes the recorded DN |
| `bind` returned `entryAlreadyExists` | Verify the DN belongs to the owned branch and the error came from the current test; never delete unowned resources |
| `bind` timed out after sending request | DN was pre-registered; teardown attempts deletion inside the owned branch because the entry may exist |
| `unbind` returned `NameNotFoundException` | Can treat **that specific DN** as already clean |
| `unbind` returned `notAllowedOnNonLeaf` | Child entries remain; identify the missed fixture instead of switching to blind tree deletion |
| Cleanup hits bind/ACL/TLS/network error | Report failure and preserve diagnostics; do not mark clean |
| Test killed / JVM crashed | `@AfterEach` cannot run; requires controlled job/orphan cleanup |
| Test renamed entry and timed out | Check expected DNs (old and new) inside the owned subtree; do not assume rename failed |

Never retry teardown endlessly. For transient directory errors, you may retry **with strict bounds and backoff** if the operation is idempotent within the test's scope, stopping once the time budget expires. A lost response never tells you for certain whether the server created/deleted an entry; this is why a DN registry and state reconciliation are critical.

### 8.1. Should a Cleanup Failure Fail the Test?

**Yes, if the test requires a clean environment for repeatable or parallel runs.** Swallowing cleanup errors lets a suite report green while leaving thousands of leftover entries that break later runs. Test runners should preserve both:

- **The original assertion failure** (if any);
- **The cleanup error** from `@AfterEach` or the test extension;
- **The allowed cleanup scope** and `runId/caseId` so engineers can investigate.

Never overwrite a business failure with a new message that discards its cause. In JUnit Jupiter, errors in teardown callbacks are reported as lifecycle errors; preserve the root cause and attach suppressed exceptions when needed.

## 9. Testing the Isolation and Cleanup Mechanism Itself

Do not write tests only for CRUD. Setup and teardown logic also deserve tests, because they directly govern suite reliability.

### 9.1. Recommended Test Cases

| Test Case | What Must Be Observed |
| --- | --- |
| Create two test cases with the same `uid=alice` | Both succeed independently thanks to distinct OUs |
| Run multiple test cases concurrently | Zero DN collisions and neither deletes the other's entries |
| A test case fails an assertion after `bind` | Teardown still deletes the test's entries and OU |
| `bind` times out after server created the entry | Registry still holds the DN and teardown cleans it up |
| A child was already deleted by the test before teardown | `NameNotFoundException` on that child does not fail cleanup |
| Parent still has an unregistered subordinate | Cleanup reports an error instead of wiping the whole tree |
| Registry contains a DN outside the owned OU | Guard rejects it **before any delete command is issued** |
| Test renames an entry | Registry tracks/records the new DN for proper cleanup |
| LDAP service account loses delete permission | Cleanup fails clearly and logs the right error category |
| Two CI jobs share one server | Run/worker branches remain distinct with zero cross-job interference |
| Crash prevents teardown from running | Orphan cleanup detects stale branch by job status and ownership scope |
| Schema/ACL test on shared server | Isolated via dedicated instance or controlled sequential execution |

### 9.2. Testing Cleanup Boundaries Even Without a Real LDAP Server

To test boundary guards without network access, extract the policy logic into a pure helper function, for example:

```java
import javax.naming.ldap.LdapName;

static void requireOwnedSubtree(
        LdapName sharedParent,
        LdapName caseRoot,
        LdapName candidate) {
    if (sharedParent == null || caseRoot == null
            || candidate == null
            || caseRoot.equals(sharedParent)
            || !caseRoot.startsWith(sharedParent)
            || !candidate.startsWith(caseRoot)) {
        throw new IllegalArgumentException(
                "Cleanup blocked: DN outside test scope");
    }
}
```

This helper can be unit-tested with inputs such as:

```text
Allowed:
  uid=alice,ou=case-abc,ou=tests
  ou=case-abc,ou=tests

Rejected:
  ou=tests
  uid=alice,ou=case-def,ou=tests
  uid=alice,ou=people
```

If DNs also include the `ContextSource` base, use the same representation—**either relative or absolute DNs**—for all of `sharedParent`, `caseRoot`, and `candidate`. Never compare a relative DN with an absolute DN and try to patch over it using `String.endsWith`.

### 9.3. Keeping Fixtures Consistent for Other Spring LDAP Features

The following tests typically need dedicated fixtures:

- **Search/filter/paging:** set the base inside the test OU; verify 0/1/many results within that branch rather than searching arbitrarily across a shared directory.
- **ODM mapping:** use schema-compatible classes/attributes and verify object round-trips; entity IDs must differ from other tests' DNs.
- **Authentication:** use dedicated test accounts and passwords; account-lockout tests can mutate server-wide or per-identity state and therefore need stronger isolation.
- **TLS/pooling:** configuration and connection tests should run on a dedicated test instance or config; never mutate a shared truststore or connection pool while other tests rely on it.
- **Multi-valued attributes:** multiple tests must not concurrently edit `member` on a single group unless *explicitly* testing concurrency.
- **ACL/security:** tests verifying read/modify/delete permissions should run under explicitly scoped identities; expected permission failures must not break teardown.

For tests that intentionally use an account **without delete rights**, configure a separate **cleanup identity** scoped strictly to the test subtree and used only during teardown, or run inside a dedicated instance. Never grant production LDAP admin privileges just to make test cleanup easier.

## 10. Anti-Patterns to Avoid

| Anti-Pattern | Problem | Replacement |
| --- | --- | --- |
| Every test creates `uid=test,ou=people` | DN collisions under parallel execution | Dedicated OU/instance |
| Cleaning up all `(uid=test*)` in a shared tree | Can delete another test's data | DN registry + subtree guard |
| Cleaning up only when a test PASSES | Leaks fixtures whenever assertions fail | `@AfterEach` or `finally` |
| Registering DN only after `bind` returns | Lost responses leave orphaned entries | Pre-register target DN before I/O |
| Deleting OU before child entries | LDAP rejects due to subordinates | Leaf-first deletion |
| Ignoring all exceptions during cleanup | Hides permission/connection errors and turns suites falsely green | Ignore only expected not-found errors |
| Enabling JUnit parallel mode on shared fixtures | Non-deterministic race conditions | Per-test isolation; restrict shared resources |
| Assuming `@Transactional` rolls back LDAP | LDAP does not join database transactions | Explicit teardown |
| Running write tests against production LDAP | Risk of corrupting/deleting real data | Dedicated test directory, env guards, and ACLs |
| Orphan janitor deletes solely by entry age | Can wipe long-running active jobs | Check job/lease status before deleting |

## 11. Checklist for a Stable Spring LDAP Test Suite

- [ ] All write tests run against a **test directory**, using zero production data.
- [ ] Test `ContextSource` uses isolated endpoints, TLS settings, and test-only credentials.
- [ ] Shared `ou=tests` exists, and **no test ever deletes or modifies** this parent.
- [ ] Every test gets its own `caseId` and OU; pipelines add a `runId` for orphan governance.
- [ ] Search bases and scopes are constrained to branches owned by the test.
- [ ] Every DN planned for creation or rename is recorded **before** the operation to handle uncertain outcomes.
- [ ] Cleanup uses structural DN comparisons, checks boundaries before I/O, and deletes children before parents.
- [ ] Only `NameNotFoundException` counts as already clean for that DN; all other errors are surfaced.
- [ ] Mutable `static` fixtures, unsynchronized `PER_CLASS` state, and concurrent edits to shared entries are avoided.
- [ ] Tests modifying schemas, ACLs, or server-wide policies run in a dedicated instance or under exclusive coordination.
- [ ] Bounded teardown retries are used where needed; lost connections are never assumed to mean operations did not execute.
- [ ] Cleanup itself is tested under assertion failures, timeouts, renames, and out-of-scope registry DNs.
- [ ] CI detects orphaned fixtures after crashes and deletes them only after verifying the run is inactive.
- [ ] Logs include `runId/caseId`, operation, and normalized errors without leaking passwords, bind secrets, or personal data.

**Conclusion:** Spring LDAP integration tests are reliable only when directory state is managed like an external resource with its own lifecycle. **Isolating by dedicated OU or LDAP instance, tracking DN ownership, guarding cleanup, and deleting leaf-first** keep tests repeatable, safe under parallel execution, and non-destructive to each other. Tests touching schemas, ACLs, or server-wide settings require stronger isolation; a search filter or a bare `@AfterEach` alone is never enough to guarantee safety.
