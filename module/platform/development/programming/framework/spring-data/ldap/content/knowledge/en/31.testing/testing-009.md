# Testing Updates, DN Renames, Deletes, and Error Recovery

## 1. Why Does LDAP CRUD Need Directory-Semantic Testing?

In **Spring Data LDAP**, repositories and `LdapTemplate` let applications map LDAP entries to Java objects and execute creates, updates, renames, or deletes. However, directories follow different rules from relational databases: entries live in a DN tree, schemas enforce valid `objectClass` and attributes, some relationships are stored as DNs inside attributes, and servers do not provide multi-entry ACID transactions by default.

A unit test that only verifies a service called `ldapTemplate.update()` or `repository.deleteById()` does not prove directory data changed accurately. You must test against a real LDAP server or a test directory with schema and behavior close to your deployment environment.

For example, a workflow to change Alice's username might involve:

~~~text
1. Read uid=alice,ou=people,...
2. Update mail and uid attributes
3. Move entry to uid=alice.nguyen,ou=people,...
4. Update group references
5. Record operation completed
~~~

If step 3 succeeds on the LDAP server yet the client loses its connection before receiving the response, the application does not know whether the rename took effect. If step 4 fails, the directory may have changed the DN while some groups still point to the old DN. A test that only checks whether an exception was thrown misses actual data state.

This lesson establishes a testing strategy for these operations:

- **Update:** change target attributes while preserving out-of-scope attributes.
- **Rename/move:** change the RDN or parent via LDAP ModifyDN, verifying old/new DNs and references.
- **Delete:** delete the right entry, handle child entries, and address referencing relationships.
- **Recovery:** simulate failures before/after the server applies an operation, read back state, and continue or compensate safely.

After this lesson, learners can:

1. Build isolated LDAP fixtures per test.
2. Test updates and verify unrelated attributes are preserved.
3. Test renames using `LdapTemplate.rename` and verify the old DN is gone.
4. Verify reference behavior per target LDAP vendor.
5. Test deletes on entries with children or references.
6. Simulate partial failures and indeterminate write outcomes.
7. Design an operation journal, reconciliation, and compensation.
8. Test idempotent retries, post-restart recovery, and concurrent contention.

> **Rule:** Test both directory state after the operation and application state after error handling. With LDAP, an exception does not prove an operation was not applied.

## 2. Distinguishing Test Types

A strong test suite combines unit tests, integration tests, and fault-injection tests.

| Test type | Component verified | Example |
| --- | --- | --- |
| Unit test | Business logic and error classification | Update service selects the right operation; timeout transitions to verify-required state |
| Adapter test | Mapping between domain and Spring LDAP | ODM builds the expected DN, attributes, and `objectClass` |
| Integration test | Application communicating with LDAP server | Update mail, rename DN, delete entry |
| Vendor compatibility test | Directory-dependent behavior | Referential integrity, schema, subtree delete, ACLs |
| Fault-injection test | Failures at the client/server/store boundary | Server renamed entry, then response was lost |
| Recovery test | Resuming from an operation journal | Worker restarts and finishes an incomplete operation |
| Concurrency test | Multiple workers mutating the same entry | Stale update does not overwrite newer state |

Mock-based unit tests are valuable for verifying branch logic, yet never replace integration tests. Mocks cannot tell whether an LDAP server rejects an `objectClass`, permits subtree renames, or auto-updates DN references.

### 2.1. Choosing a Suitable Test Directory

Options include:

- An in-process embedded LDAP server when fast execution is needed.
- Testcontainers running the exact LDAP server product deployed.
- A shared LDAP server in a dedicated CI environment with isolated namespaces/OUs and reset data.

If production runs OpenLDAP, Active Directory, or another vendor directory, maintain an integration test group on that exact server type. An embedded server from a different vendor cannot verify production-equivalent ACLs, schema extensions, referential integrity, or password policies.

Never run delete, rename, or fault-injection tests on a production directory.

## 3. Building Reproducible LDAP Fixtures

### 3.1. Test Data Structure

A small fixture can include:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    └── cn=engineering
~~~

Illustrative LDIF:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
employeeNumber: E-1001

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
mail: bob@example.org
employeeNumber: E-1002

dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=alice,ou=people,dc=example,dc=org
member: uid=bob,ou=people,dc=example,dc=org
~~~

Fixtures using `groupOfNames` require at least one `member` value in standard schemas. If a test removes the last member, the server may reject it because the group entry would violate a `MUST` attribute.

If the app uses `groupOfUniqueNames`, use `uniqueMember` and schema-compliant DN values. Do not mix `member` and `uniqueMember`.

### 3.2. Base DN and Relative DN

When `ContextSource.base` is `dc=example,dc=org`, Spring LDAP code usually works with relative DNs like:

~~~java
Name aliceDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();
~~~

The full DN in the directory is:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

Be consistent about whether tests use relative DNs or full DNs. Avoid appending the base DN suffix twice. Use `LdapNameBuilder` or `LdapName`; never split DNs on commas because RDN values may contain escaped characters.

### 3.3. Isolating Data Between Tests

Two common strategies:

**Reset directory per test class**

- Load initial LDIF.
- Run tests sequentially.
- Delete and reload the fixture after each test or class.

This is simple, though unsuitable when tests run in parallel against the same directory.

**Create an isolated namespace per test**

- Create an OU with a random suffix or test ID.
- Create users/groups beneath that OU.
- Run tests inside that isolated subtree.
- Delete the subtree in teardown in leaf-before-parent order.

This supports parallel runs cleanly. However, parent schemas and ACLs are still shared, so never alter global server configuration in parallel tests.

Never use fixed UIDs like `alice` on a shared LDAP server when multiple suites can run simultaneously.

## 4. Configuring Integration Tests

### 4.1. Bootstrapping the App with a Test Directory

You can use `@SpringBootTest` to verify real wiring of `LdapTemplate`, ODM, and repositories:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class DirectoryCrudIntegrationTest {
    // Inject LdapTemplate, repositories, and services.
}
~~~

The `ldap-test` profile must point to a test-only LDAP server. Endpoints and credentials should come from test fixtures/containers or CI secrets; never use production credentials.

With Testcontainers, start the LDAP container before Spring creates `ContextSource`, then pass mapped host/port via test properties. Image config, LDIF bootstrap, TLS, and schema depend on the selected image/server; tests must wait until the LDAP server is ready before seeding fixtures.

Do not merely check that the container opened a TCP port. Execute a bind or Search health check to confirm the directory finished loading schemas and bootstrap entries.

### 4.2. Fixture Helper

A test helper can expose operations such as:

~~~java
interface DirectoryFixture {
    void reset();
    void loadPeopleAndGroups();
    void createPerson(String uid, String cn, String sn, String mail);
    boolean exists(Name dn);
    PersonSnapshot readPerson(Name dn);
    void removeTestSubtree();
}
~~~

This is a test-suite abstraction. The implementation uses an LDIF loader or `LdapTemplate` to prepare data. Tests should call the helper to express intent rather than repeating LDAP bootstrap blocks in every method.

### 4.3. Illustrative ODM Entity

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute("uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

The entity must match the `objectClass` and schema on the test server. If the entity uses `@DnAttribute`, verify whether ODM maps the RDN field into an LDAP attribute per the annotation settings. Fixtures must supply required `MUST` attributes such as `cn` and `sn` on `inetOrgPerson`.

## 5. Testing Attribute Updates

### 5.1. Verifying Only the Expected Attribute Changed

An update test should not merely assert that the method returned cleanly. Re-read the entry from the LDAP server and check:

- The requested attribute holds the new value.
- The DN stayed unchanged if the operation only edits attributes.
- Out-of-scope attributes remain intact.
- No unexpected attributes appeared.
- The entry still has a valid `objectClass`.

Example service:

~~~java
public PersonEntry updateEmail(Name dn, String newEmail) {
    PersonEntry person =
        ldapTemplate.findByDn(dn, PersonEntry.class);

    person.setEmail(newEmail);
    ldapTemplate.update(person);

    return ldapTemplate.findByDn(dn, PersonEntry.class);
}
~~~

Integration test:

~~~java
@Test
void updateEmailChangesOnlyRequestedValue() {
    Name dn = personDn("alice");

    PersonEntry before =
        ldapTemplate.findByDn(dn, PersonEntry.class);

    PersonEntry updated =
        personService.updateEmail(dn, "alice.new@example.org");

    assertThat(updated.getEmail())
        .isEqualTo("alice.new@example.org");
    assertThat(updated.getUid()).isEqualTo(before.getUid());
    assertThat(updated.getCommonName())
        .isEqualTo(before.getCommonName());
    assertThat(updated.getSurname()).isEqualTo(before.getSurname());
    assertThat(updated.getDn()).isEqualTo(before.getDn());
}
~~~

The test reads back from the directory after updating. Never assert solely on the in-memory object, as it may carry the new value even if LDAP Modify failed.

### 5.2. Testing Multi-Valued Attributes

For `member` or `uniqueMember`, tests should verify add/remove semantics:

1. Read the current group.
2. Add a member DN.
3. Update.
4. Re-read the group and confirm the new member appears.
5. Remove a member.
6. Update and confirm that member is gone.
7. Confirm the schema remains valid.

Never compare DN strings via `split(",")`. Use `Name`/`LdapName` for structural DN comparisons.

### 5.3. Testing Null and Empty Semantics

A Java field can be in several states:

- `null`: no value in the object.
- Empty string: `""`.
- Empty collection: zero elements.
- Populated collection.

Do not assume these states mean the same thing during an ODM update. Depending on the mapper and server attribute storage, null/empty values can delete the attribute, skip the field, or trigger a syntax error.

Write explicit tests for every behavior the service supports. When intending to modify a single attribute, consider `modifyAttributes` with `ModificationItem` instead of passing a sparse object like a PATCH without clear semantics.

### 5.4. Testing Schema and ACL Failures

Include dedicated tests for:

- Missing `MUST` attribute.
- Attribute absent from schema.
- Value violating syntax.
- Bind identity lacking Modify permissions.
- Entry deleted or renamed before update.
- Server error while updating a multi-valued attribute.

Expect the service to return a normalized error, avoid reporting false success, and leave out-of-scope attributes untouched.

## 6. Testing DN Renames and Moves

### 6.1. Verifying Renames Against Both Old and New DNs

When the LDAP server must execute ModifyDN, call `LdapTemplate.rename(oldDn, newDn)`:

~~~java
public void renamePerson(Name oldDn, Name newDn) {
    ldapTemplate.rename(oldDn, newDn);
}
~~~

Test:

~~~java
@Test
void renameChangesEntryDn() {
    Name oldDn = personDn("alice");
    Name newDn = personDn("alice.nguyen");

    personService.renamePerson(oldDn, newDn);

    assertThat(directoryFixture.exists(oldDn)).isFalse();
    assertThat(directoryFixture.exists(newDn)).isTrue();

    PersonEntry moved =
        ldapTemplate.findByDn(newDn, PersonEntry.class);

    assertThat(moved.getUid()).isEqualTo("alice.nguyen");
    assertThat(moved.getCommonName()).isEqualTo("Alice Nguyen");
    assertThat(moved.getEmail()).isEqualTo("alice@example.org");
}
~~~

Tests must verify the entry at the new DN preserves non-RDN attributes. If `uid` is the RDN attribute, its value after rename depends on ModifyDN semantics and `deleteOldRdn` settings; verify expected values against the target server.

### 6.2. New DN Must Be Valid and Unoccupied

Cases to test:

| Case | Expected outcome |
| --- | --- |
| New DN does not exist yet | Rename succeeds if ACLs/schema are valid |
| New DN already exists | Server rejects; old entry remains |
| New parent DN does not exist | Server rejects |
| New RDN violates schema/naming rules | Server rejects |
| Caller lacks ModifyDN permission | Access denied |
| Old entry does not exist | Must not report rename success |
| Rename across unsupported naming contexts | Handled per server/protocol limits |

A preflight `exists(newDn)` check does not eliminate race conditions. Another entry can be created between the check and ModifyDN. The server remains the final arbiter of collisions.

### 6.3. Rename and ODM Update Are Two Different Paths

If a `@DnAttribute`-annotated field changes, an ODM `update` may unbind the old entry and bind a new one. That differs from a server-side LDAP ModifyDN.

Therefore, tests must invoke the exact API required:

- Test ODM update when checking mapping unbind/bind semantics.
- Test `LdapTemplate.rename` when checking LDAP ModifyDN.
- Never extrapolate results from one operation type to conclude the other behaves identically.

In particular, referential integrity, operational attributes, and audit logs can differ across the two paths.

### 6.4. Testing Group References After Rename

If groups store member DNs in `member` or `uniqueMember`, verify their state after rename:

~~~text
Before rename:
member: uid=alice,ou=people,dc=example,dc=org

After rename:
member: uid=alice.nguyen,ou=people,dc=example,dc=org
~~~

Reference-update behavior depends on the LDAP server and its referential integrity/linked-attribute configuration. Never assume every directory updates references automatically.

Integration tests should:

1. Create a group with a member pointing to Alice.
2. Rename Alice using the chosen API.
3. Re-read the group.
4. Assert whether the old reference persists or was updated per policy.
5. If the application manages references, run the update workflow and verify all affected groups.
6. Confirm no dangling references remain within managed scope.

With Active Directory, linked attributes like `member`/`memberOf` follow AD-specific semantics. With OpenLDAP, behavior may depend on an overlay such as `refint`. Tests must run against the matching server and configuration.

## 7. Testing Deletes

### 7.1. Verifying Only the Target Entry Was Deleted

Example:

~~~java
public void deletePerson(Name dn) {
    PersonEntry person =
        ldapTemplate.findByDn(dn, PersonEntry.class);

    ldapTemplate.delete(person);
}
~~~

Test:

~~~java
@Test
void deleteRemovesOnlyTargetEntry() {
    Name aliceDn = personDn("alice");
    Name bobDn = personDn("bob");

    personService.deletePerson(aliceDn);

    assertThat(directoryFixture.exists(aliceDn)).isFalse();
    assertThat(directoryFixture.exists(bobDn)).isTrue();
}
~~~

Do not merely assert the service threw no exception. Read back from the directory to prove the target entry vanished while unrelated entries stayed intact.

### 7.2. Deleting a Parent with Children

LDAP servers normally reject deleting an entry that has children. Build a fixture:

~~~text
ou=people,dc=example,dc=org
└── uid=alice,ou=people,dc=example,dc=org
~~~

Test deleting the OU while Alice still exists and verify the server rejects it per its semantics. Then delete Alice, and finally delete the OU.

Do not assume `delete(parent)` cascades like a relational ORM. If a service supports subtree deletion, tests must verify child-first ordering and permitted deletion scope.

### 7.3. Deleting a Referenced Entry

Before deleting Alice, a group may still hold:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
member: uid=alice,ou=people,dc=example,dc=org
~~~

Write tests to determine how the server handles references:

- Is deleting Alice rejected?
- Does the server automatically strip the reference?
- Does the stale reference stay in the group?
- Is an overlay or linked-attribute feature enabled?

If the application manages references, the workflow must remove or replace references before deleting the entry. If a step fails, mark the operation partial and trigger reconciliation.

### 7.4. Deletes Must Verify Stable Identity

DNs can be reused. Suppose Alice is deleted, and another account is later created at the exact same DN. If a delete-retry worker checks only the old DN, it could accidentally delete the new entry.

Before retrying or recovering a delete, verify a stable ID such as `entryUUID`, `objectGUID`, or a reliable business key. Proceed only if the current entry is still the object targeted by the original operation.

## 8. Recovering When LDAP Operations Fail

### 8.1. LDAP Does Not Provide Transactions Across Arbitrary Operation Sequences

A workflow might consist of:

~~~text
Update attributes
    |
Rename entry
    |
Update group references
    |
Write operation completed
~~~

If the rename succeeds while updating group references fails, the directory sits in a partial state. `@Transactional` on the application database does not automatically roll back committed LDAP operations.

Therefore, the workflow must persist intent and per-step progress. This is typically a **saga/compensation workflow** or a roll-forward flow with reconciliation.

### 8.2. Operation Journal

An operation record might contain:

| Field | Meaning |
| --- | --- |
| `operationId` | Unique ID for this mutation |
| `sourceId` | LDAP directory/partition |
| `stableEntryId` | Stable object identifier |
| `oldDn` | DN prior to the operation |
| `newDn` | Target DN if renaming |
| `operationType` | `UPDATE`, `RENAME`, or `DELETE` |
| `status` | Workflow state |
| `step` | Step currently executing |
| `attemptCount` | Retry count |
| `lastErrorCode` | Normalized error code |
| `createdAt`, `updatedAt` | Journal timestamps |

Reference statuses:

~~~text
PENDING
APPLYING
VERIFY_REQUIRED
APPLIED
COMPENSATION_PENDING
COMPENSATED
FAILED_FINAL
~~~

The journal must be persisted durably before starting LDAP operations. Never keep operation state solely in Java variables or HTTP sessions.

### 8.3. Distinguishing Definite Non-Application from Indeterminate Outcomes

Not all errors carry the same meaning:

- Validation failure before sending the request: the operation never reached the server.
- LDAP returns an explicit rejection result code: the server reported operation failure in its response.
- Client timeout or `CommunicationException` after sending the request: the server may have applied the operation while the response was lost.

For the third case, never retry blindly. Transition the operation to `VERIFY_REQUIRED`, re-read the directory, and compare actual state against original intent.

### 8.4. Read-Back to Resolve Indeterminate Renames

Suppose the client sends a rename from `oldDn` to `newDn` and loses connectivity.

| Read-back state | Initial interpretation |
| --- | --- |
| Old DN exists with matching stable ID; new DN missing | Rename likely not applied; may retry after checking collisions/ACLs |
| Old DN missing; new DN exists with matching stable ID | Rename was applied; proceed to reference step |
| Both old DN and new DN exist | Another entry may occupy target DN or state raced; reconcile |
| Both missing | Entry may have been deleted, moved again, or reading a lagging replica; check authoritative source |
| Target DN exists with different stable ID | Do not treat as success; never overwrite that entry |

Do not check only whether the DN exists. Verify the stable ID to avoid mistaking another entry created at the target DN.

### 8.5. Read-Back After an Indeterminate Update

If updating `mail` times out:

1. Re-read the entry by stable ID or current DN.
2. Compare `mail` against the desired value.
3. If it already matches the target value, mark the update step applied.
4. If it still holds the old value and version is unchanged, retry per policy.
5. If a third value is present, another writer mutated it; apply conflict policy instead of overwriting blindly.

If the directory exposes an appropriate version/revision attribute, use it to detect concurrent modifications. `modifyTimestamp` is not always unique or globally ordered across replicas.

### 8.6. Read-Back After an Indeterminate Delete

If the client loses the response during a delete:

- If the DN no longer exists and the operation journal confirms the target stable ID, the delete can be considered applied.
- If the DN still exists with the same stable ID, retry after verifying permissions and state.
- If the DN exists with a different stable ID, never delete that entry for the stale operation.
- If reads are inconsistent due to replicas, wait/re-read from the authoritative source per policy.

A `not found` lookup on one replica does not guarantee all replicas have converged. For critical deletes, define the required read endpoint and replication consistency.

## 9. Compensation and Roll-Forward

### 9.1. Compensation Is Not Atomic Rollback

Consider the workflow:

1. Update `mail`.
2. Rename DN.
3. Update group references.

If step 3 fails, there are two options:

**Roll-forward**

- Keep the new DN.
- Retry updating references.
- Reconcile groups still pointing to the old DN.
- Complete only when postconditions hold.

**Compensation**

- Move the entry back to the old DN.
- Restore attributes if necessary.
- Restore references to prior state.
- Record which compensation steps succeeded/failed.

Compensation consists of new LDAP operations. They can also fail and cannot erase prior operations from history. Therefore, keep a journal and test every compensation failure point.

### 9.2. Choosing Roll-Forward vs. Compensation

| Scenario | Typically appropriate path |
| --- | --- |
| Rename succeeded, reference update failed transiently | Roll-forward and retry references |
| Target DN occupied by another entry | Halt, reconcile, and request decision; never overwrite |
| Wrong attribute update while DN is unchanged | Compensation can restore old value if no newer writer ran |
| Delete already applied with no tombstone/backup | Usually cannot roll back via simple "undelete"; recreate per policy |
| Partial references updated | Roll-forward remaining groups or compensate with journal |
| Stable ID cannot be determined | Halt automation and escalate to manual handling |

Never choose compensation solely because a step threw an exception. First determine which steps the server actually applied.

### 9.3. Workflow Postconditions

Define explicit postconditions before writing tests. For a user rename:

- Entry with the target stable ID exists at `newDn`.
- Entry no longer exists at `oldDn`.
- RDN attribute holds the expected value.
- All group references per policy point to the new DN.
- No unrelated entries outside operation scope were altered.
- Journal records `APPLIED` once all conditions hold.

A workflow is marked complete only after postconditions are verified or exceptions are recorded in a pending-action state per policy.

## 10. Fault Injection: Simulating Failures at the Right Boundary

### 10.1. Placing an Abstraction in Front of the LDAP Adapter

To test services without mocking all of `LdapTemplate`, define a port:

~~~java
import javax.naming.Name;

public interface DirectoryPort {
    PersonSnapshot read(Name dn);
    void updateMail(Name dn, String mail);
    void rename(Name oldDn, Name newDn);
    void delete(Name dn);
    boolean exists(Name dn);
}
~~~

The production adapter implements it via `LdapTemplate`. Tests can use the real adapter against a test LDAP server or wrap it in a fault-injecting decorator.

### 10.2. Failures Before and After the Server Applies an Operation

Distinguish two failure points:

~~~text
Failure BEFORE delegate:
  caller submits operation
  fault wrapper throws exception
  LDAP server never received operation

Failure AFTER delegate:
  wrapper invokes LDAP successfully
  LDAP server applied operation
  wrapper throws simulated lost-response exception
~~~

Example decorator for rename:

~~~java
public final class FailAfterRenamePort implements DirectoryPort {

    private final DirectoryPort delegate;

    public FailAfterRenamePort(DirectoryPort delegate) {
        this.delegate = delegate;
    }

    @Override
    public void rename(Name oldDn, Name newDn) {
        delegate.rename(oldDn, newDn);

        // Simulate server completing rename while client loses response.
        throw new SimulatedCommunicationFailure();
    }

    @Override
    public PersonSnapshot read(Name dn) {
        return delegate.read(dn);
    }

    @Override
    public void updateMail(Name dn, String mail) {
        delegate.updateMail(dn, mail);
    }

    @Override
    public void delete(Name dn) {
        delegate.delete(dn);
    }

    @Override
    public boolean exists(Name dn) {
        return delegate.exists(dn);
    }
}
~~~

`SimulatedCommunicationFailure` is a test-defined exception. The decorator intentionally throws after the real adapter finishes renaming to simulate an indeterminate result. It does not replace integration-level network fault tests if you need to test real TCP/TLS layers.

The test exception can be a simple unchecked exception:

~~~java
public final class SimulatedCommunicationFailure
        extends RuntimeException {
}
~~~

### 10.3. Recovery Test for an Already-Applied Rename

~~~java
@Test
void reconcilesRenameWhenResponseIsLost() {
    Name oldDn = personDn("alice");
    Name newDn = personDn("alice.nguyen");

    DirectoryPort failingPort =
        new FailAfterRenamePort(realDirectoryPort);

    RenameService service =
        new RenameService(failingPort, operationStore);

    assertThatThrownBy(() ->
        service.rename("entry-1001", oldDn, newDn)
    ).isInstanceOf(SimulatedCommunicationFailure.class);

    // Operation must move to VERIFY_REQUIRED or equivalent.
    assertThat(operationStore.statusFor("entry-1001"))
        .isEqualTo(OperationStatus.VERIFY_REQUIRED);

    // Reconciler uses real adapter to inspect directory state.
    reconciler.verifyPendingOperations();

    assertThat(realDirectoryPort.exists(oldDn)).isFalse();
    assertThat(realDirectoryPort.exists(newDn)).isTrue();
    assertThat(operationStore.statusFor("entry-1001"))
        .isEqualTo(OperationStatus.APPLIED);
}
~~~

This test assumes the service does not immediately mark `FAILED_FINAL` upon an indeterminate exception. It must persist a verification-needed status. The reconciler then inspects the directory through the real adapter and finalizes the journal.

### 10.4. Testing Failures Before Operation Application

A decorator can throw before calling the delegate. Expectations:

- Old DN still exists.
- New DN does not exist.
- Operation is not marked `APPLIED`.
- Reconciler determines the operation was not applied.
- Retry executes only if the target DN remains valid and stable ID still matches.

Pre-delegate and post-delegate scenarios test two distinct states. Testing only one misses an entire failure class.

## 11. Testing Idempotency and Retries

### 11.1. Repeated Updates

Submit the same update twice:

~~~java
@Test
void repeatingSameUpdateDoesNotChangeFinalState() {
    Name dn = personDn("alice");

    personService.updateEmail(dn, "alice.new@example.org");
    personService.updateEmail(dn, "alice.new@example.org");

    PersonEntry stored =
        ldapTemplate.findByDn(dn, PersonEntry.class);

    assertThat(stored.getEmail())
        .isEqualTo("alice.new@example.org");
}
~~~

The test verifies final state rather than asserting the server received only one Modify request. LDAP operations may be re-sent; the goal is ensuring business effects are not duplicated.

### 11.2. Repeated Renames

A rename must not blindly re-send `oldDn` after the first attempt succeeded. The service must resolve:

- Stable ID is at `oldDn`: proceed with rename.
- Stable ID is already at `newDn`: treat operation as applied.
- `newDn` holds a different stable ID: conflict.
- Stable ID not found: reconcile or fail per policy.

Tests submit the same operation ID repeatedly and assert the journal records a single logical `APPLIED` outcome with no duplicate entries created.

### 11.3. Repeated Deletes

Deletes are typically idempotent at the workflow level:

- If the entry still exists with the matching stable ID, delete it.
- If the entry is gone and the journal confirms the right target was deleted, mark complete.
- If the DN was reused by a different stable ID, do not delete the new entry.
- If identity cannot be confirmed, escalate to manual reconciliation.

Never turn every `NameNotFoundException` into success without verifying the operation target. The DN may have been wrong from the start or the entry may have moved.

### 11.4. Testing Crash After LDAP Write Before Journal Commit

A critical failure point:

~~~text
1. LDAP rename write succeeds
2. Process crashes
3. Journal remains in APPLYING
4. Process restarts
5. Reconciler reads old DN and new DN
6. Verifies stable ID
7. Journal transitions to APPLIED or resumes retries
~~~

This proves recovery relies on durable state rather than in-memory variables. Write similar tests for updates, deletes, and reference modifications.

## 12. Testing Compensation and Partial Failures

### 12.1. Failure-Point Matrix

For an update + rename + references workflow:

| Failure point | Possible directory state | Recovery outcome to verify |
| --- | --- | --- |
| Before update | Unchanged | Retry full workflow if operation remains valid |
| After update, before rename | New attributes, old DN | Resume rename or compensate attributes per policy |
| After rename, lost response | Possibly old or new DN | Reconcile via stable ID |
| After rename, before reference updates | New DN, old references | Roll-forward references or compensate |
| Mid-way across multiple group references | Some groups updated | Reconcile each group against current state |
| After references, before journal commit | Directory finished, journal incomplete | Verify postconditions then mark `APPLIED` |
| During compensation | Partial recovery state | Persist compensation step and resume/reconcile |

### 12.2. Roll-Forward Test

Simulate the second group reference update failing:

1. Alice's rename succeeds.
2. Group A reference updates.
3. Group B reference fails.
4. Journal moves to `VERIFY_REQUIRED` or `COMPENSATION_PENDING` per workflow.
5. Reconciler finds all group references still pointing to old DN.
6. Updates Group B.
7. Verifies zero stale references remain within managed scope.
8. Journal transitions to `APPLIED`.

Tests must inspect both Group A and Group B instead of checking only the operation journal.

### 12.3. Compensation Test

When policy requires reverting the entry to prior state:

1. Rename Alice back to old DN if old DN is still unoccupied.
2. Restore attributes from saved snapshot/version.
3. Restore references per policy.
4. Verify compensation postconditions.
5. Record journal `COMPENSATED`.

If the old DN has already been taken by another entry, compensation must not overwrite it. Escalate to manual reconciliation and preserve operation evidence.

### 12.4. Deletes May Not Be Recoverable via Rollback

After deletion, the entry may be gone from the directory. Recreating an entry at the same DN does not guarantee restoring:

- `entryUUID`/`objectGUID`.
- Operational timestamps.
- Password state/history.
- Server-side audit identity.
- References and replication metadata.

If deletes must be recoverable, define an explicit backup/export or tombstone strategy. Recreation tests must verify semantics accepted by the business rather than calling it atomic rollback.

## 13. Testing Concurrency and Stale Data

### 13.1. Two Writers Modifying the Same Entry

A test can spawn two workers:

- Worker A reads stale `mail`.
- Worker B reads the same entry and writes a new `mail`.
- Worker A writes from its stale snapshot.

Without version checks or serialization, A can overwrite B. Test the real policy:

- Serialize updates by stable ID.
- Compare source version before writing.
- Use application-layer locks/leases.
- Re-read and report conflict if the entry changed.

Never assume LDAP provides automatic optimistic locking across all attributes. If conditional assertions are required, identify which server controls/extensions are supported and test on the matching vendor.

### 13.2. Two Competing Renames

Two workers may concurrently rename Alice to two different DNs. Tests should verify:

- Only one operation wins per lock/serialization policy.
- The other worker re-reads the current stable ID and DN.
- No duplicate entries are created.
- References are not updated to a stale DN.
- The journal records both the winning operation and the conflict.

### 13.3. Delete Competing with Update

When delete and update run concurrently, outcomes depend on server arrival order. Applications need policies keyed by stable ID and workflow state. Tests should cover:

- Update completes before delete.
- Delete completes before update.
- Update receives `NoSuchObject` after delete.
- DN reused after delete.

Never let a worker blindly retry an update on a DN now owned by a different stable ID.

## 14. Testing ACLs and Write Security

Run integration tests with the application's actual bind identities:

| Identity | Operation | Expectation |
| --- | --- | --- |
| Reader | Search entry | Permitted within granted subtree |
| Reader | Modify attribute | Denied |
| Reader | ModifyDN | Denied |
| Reader | Delete | Denied |
| Writer | Update `mail` inside granted OU | Permitted |
| Writer | Rename into out-of-scope OU | Denied |
| Writer | Delete entry outside subtree | Denied |
| Writer | Add/Delete forbidden attribute | Denied |

ACLs and result codes vary across servers. Some servers hide entries or attributes instead of returning explicit errors. Tests must assert the configured behavior for your specific vendor.

Never run every integration test as directory administrator and assume production service accounts have the right—or restricted—permissions. Test with identities as close to production as possible.

## 15. Recommended Test Suite Matrix

The matrix below serves as completion criteria for a CRUD/recovery module:

| Category | Scenario | Key assertion |
| --- | --- | --- |
| Update | Modify one attribute | New value matches, other attributes preserved |
| Update | Null/empty/multi-value | Semantics match mapping |
| Update | Schema violation | No false success, state preserved |
| Update | ACL deny | No unintended mutations |
| Rename | Valid new DN | Old DN gone, new DN retains old stable ID |
| Rename | Target collision | Old entry remains, target entry not overwritten |
| Rename | Missing parent | Server rejects, journal reflects failure |
| Rename | Group references | Behavior matches vendor/policy |
| Delete | Delete leaf entry | Only target entry disappears |
| Delete | Delete parent with children | Server rejects or workflow deletes child-first |
| Delete | Referenced entry | References handled per policy |
| Recovery | Failure before write | Directory unchanged, operation retryable |
| Recovery | Failure after write | Reconciler detects applied operation |
| Recovery | Crash before journal commit | Restart neither duplicates nor deletes wrong entry |
| Recovery | Partial reference update | Resumes or compensates cleanly |
| Idempotency | Re-invoking same operation ID | One logical business outcome |
| Concurrency | Two writers updating together | Conflict policy enforced |
| Concurrency | Competing renames | No duplicates, no stale references |
| Security | Reader attempts write | Denied |
| Security | Writer escapes subtree | Denied |

Not every test needs to run in a single class. Separate fast unit tests, real-server integration tests, and vendor-compatibility tests to keep feedback times practical.

## 16. Organizing Tests and Data Cleanup

### 16.1. Never Let Tests Depend on Execution Order

Each test must prepare its own fixture or use an isolated namespace. Never write Test B assuming Test A already renamed Alice. JUnit may reorder tests or run them in parallel.

### 16.2. Cleanup Must Never Delete Unrelated Data

Keep teardown scoped to the test subtree. When deleting a subtree, traverse descendants and delete leaves before parents. Never use overly broad filters like `(objectClass=*)` on a shared base DN.

If cleanup fails, log the leftover test DN clearly and fail the suite or mark the fixture dirty. Never silently continue and let later tests read stale state.

### 16.3. Time-Controlled Retry Tests

Never use long `Thread.sleep()` calls in unit tests to wait for retries. Inject a `Clock`, scheduler, or retry policy to control `nextAttemptAt`. Integration tests may use short timeouts while still avoiding flaky wall-clock dependencies.

### 16.4. Logs and Fixture Data

Use synthetic data; never copy real production users or passwords. Test logs should include operation IDs and test namespaces; avoid dumping full LDAP entries if fixtures include PII or credential markers.

## 17. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Mocking `LdapTemplate` for every test | Misses schema, DN, ACL, and server behavior | Add LDAP integration tests |
| Asserting only that no exception was thrown | Fails to prove directory changed properly | Read back and assert postconditions |
| Testing on one LDAP vendor and assuming production parity | Misses referential integrity/ACL differences | Test on target vendor when semantics matter |
| Comparing DNs by splitting strings on commas | Breaks on RDNs with escaped characters | Use `Name`/`LdapName` |
| Assuming ODM update always issues ModifyDN | Confuses unbind/bind with server-side rename | Test exact API and semantics |
| Assuming rename auto-updates all DN references | Dangling group references | Test server overlays/linked attributes |
| Assuming deletes cascade | Parent deletion fails or orphan references remain | Handle children/references explicitly |
| Retrying after timeout without read-back | Duplicate writes or mutating another entry | Reconcile via stable ID |
| Treating `not found` as always meaning delete succeeded | DN may have been wrong or entry moved | Verify operation target |
| Compensation without a journal | Cannot resume if compensation itself fails | Persist each step durably |
| Testing failures only before operation | Misses server-applied-yet-response-lost cases | Inject faults both before and after delegate |
| Testing failures only after rename | Misses unapplied-operation cases | Test both sides of the boundary |
| Using fixed UIDs in parallel tests | Collisions and flaky tests | Isolated namespaces or clean resets |
| Deleting fixture parent before children | Cleanup fails | Delete leaves before parents |
| Using admin identity for every test | Fails to catch missing production permissions | Test with realistic bind identities |
| Using `sleep` to test retries | Slow, flaky tests | Inject clock/scheduler |

## 18. Pre-Release Checklist for LDAP CRUD Workflows

**Fixtures and environment**

- [ ] Tests use an isolated directory, never production.
- [ ] Schema/`objectClass` and ACLs match deployment environment.
- [ ] Fixtures include required parents, children, groups, and references.
- [ ] Relative vs. full DN conventions are consistent.
- [ ] Test data is isolated and cleaned up leaf-first.

**Update, rename, and delete**

- [ ] Updates are read back and out-of-scope attributes verified preserved.
- [ ] Null/empty/multi-value semantics are tested.
- [ ] Renames verify old DN, new DN, and stable ID.
- [ ] Target collisions and missing parents are tested.
- [ ] Group references are verified against the real server.
- [ ] Deleting a parent with children and deleting referenced entries are tested.
- [ ] Delete retries verify stable ID before acting.

**Recovery**

- [ ] Operation intent is persisted durably before LDAP writes.
- [ ] Fault injection covers failures both before and after server application.
- [ ] Ambiguous outcomes transition to read-back/reconciliation.
- [ ] Retries are idempotent by operation ID and stable ID.
- [ ] Partial failures have explicit roll-forward or compensation.
- [ ] Compensation can resume if it fails itself.
- [ ] Crash/restart tests do not rely on in-memory RAM state.

**Concurrency and security**

- [ ] Two competing writers are tested.
- [ ] Stale workers never overwrite newer state.
- [ ] Readers cannot update/rename/delete.
- [ ] Writers operate only within granted subtrees/attributes.
- [ ] Logs contain no credentials or raw sensitive entries.
- [ ] Tests never use production data.

## 19. Self-Check Questions

1. Why are `LdapTemplate` mock unit tests insufficient for verifying LDAP CRUD?
2. Which entries does an LDIF fixture need to test users, groups, and references?
3. Why must relative DNs and full DNs stay consistent in tests?
4. Beyond the modified value, which attributes should an update test verify?
5. Why do null and empty collections need dedicated tests?
6. Which conditions must `LdapTemplate.rename` tests verify?
7. How do you prove the entry at the new DN has the same stable ID as the old entry?
8. Why must a rename collision test verify the old entry still exists?
9. How does referential integrity differ between OpenLDAP and Active Directory?
10. Why shouldn't you assume rename auto-updates `member` or `uniqueMember`?
11. Does LDAP delete cascade to child entries?
12. Why can DNs be reused and how does that impact delete retries?
13. How does a post-write `CommunicationException` differ from a pre-write validation error?
14. What must read-back check to resolve an indeterminate rename?
15. Why can't `not found` always be treated as a successful delete?
16. Which fields should an operation journal store?
17. How does compensation differ from transactional rollback?
18. When is roll-forward preferable to compensation?
19. What scenario does post-delegate fault injection simulate?
20. Why test failures both before and after the server applies an operation?
21. How do you test a crash after an LDAP write but before journal commit?
22. How does idempotency differ across updates, renames, and deletes?
23. Why test two writers updating the same entry?
24. How do you ensure teardown never deletes data outside the test namespace?
25. Design a test proving group references recover after a partial rename.

## 20. Summary

Testing updates, renames, and deletes in Spring Data LDAP must verify **real directory state**. For updates, re-read the entry and verify both target attributes and preserved fields. For renames, check the old DN, new DN, stable ID, and references. For deletes, confirm the right entry disappeared, child entries are handled properly, and a newly created entry at the old DN is never deleted by mistake.

Recovery must be tested as a dedicated workflow. An LDAP operation may have taken effect even when the client receives a timeout or `CommunicationException`; therefore, the journal must persist intent durably, the reconciler must read back state by stable ID, and retries must be idempotent. When a sequence completes only partially, choose roll-forward or compensation based on verified state. Compensation consists of new operations and can fail too.

A high-value test suite runs against a matching LDAP server with isolated fixtures, near-production ACLs, and fault injection on both sides of the write boundary. When tests verify postconditions, post-restart recovery, concurrency, and reference semantics, the application gains a solid foundation for operating critical directory mutations.

### References

- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — `LdapTemplate` and `LdapOperations`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP Reference — Testing LDAP Code](https://docs.spring.io/spring-ldap/reference/testing.html).
- [Spring Data LDAP Reference — Repositories](https://docs.spring.io/spring-data/ldap/reference/repositories.html).
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/).
- [Testcontainers for Java — Documentation](https://java.testcontainers.org/).
- [RFC 4511 — LDAPv3 Protocol: Add, Modify, Delete and ModifyDN](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models and Schema](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514).
