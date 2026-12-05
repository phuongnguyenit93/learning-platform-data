# Isolating Directory Trees and Cleaning Up Test Resources

LDAP stores data in an entry tree. Each entry is identified by a distinguished name (DN), where a child entry's DN contains the path to its parent entries. Consequently, two tests creating `uid=alice,ou=people,dc=example,dc=test` in the same directory collide, even if they live in separate test classes. One test might accidentally read data created by another, or cleanup might delete a fixture another test is actively using.

With Spring Data LDAP, reliable testing requires managing the LDAP server lifecycle, DN namespaces, fixture data, and connections together. Isolation settings must align with how the application constructs DNs via `@Entry`, `ContextSource`, repositories, and `LdapTemplate`. Simply deleting data after a test completes is insufficient if tests still share the same DN while running.

## Why Isolate by DN Tree?

A directory can contain multiple business branches, for example:

```text
dc=example,dc=test
├── ou=employees
│   ├── uid=alice
│   └── uid=bob
└── ou=partners
    └── uid=alice
```

`uid=alice` can appear in two different branches because the full DNs differ. Yet if multiple tests share one `ou=employees` branch and the same DN for employee Alice, tests can run into entry-already-exists errors, overwrites, or mutual deletion. Deleting a parent entry can also fail while child entries still exist, since standard LDAP Delete operations can only remove leaf entries.

Each test should own a dedicated namespace—whether a dedicated server, a dedicated base DN, or an isolated sub-branch under a test suffix. That namespace must be created before seeding data and cleaned up afterward, even when assertions fail.

## Choosing the Right Isolation Level

| Isolation approach | Best-fit scope | Things to watch |
|---|---|---|
| Dedicated LDAP server/container per test or test class | Integration tests needing strong isolation, parallel runs, or schema/config changes | Higher startup time and resource cost; containers and connections must close with the lifecycle. |
| Dedicated base DN per test class | Multiple tests sharing one server yet needing separate data trees | Create the root branch before repositories run; configure `ContextSource` with that base DN before Spring creates repositories. |
| Dedicated OU per test method | Tests sharing one server and one `ContextSource` | Use DNs with unique identifiers; every fixture must live beneath that OU for scoped cleanup. |
| Unique attribute or RDN per fixture | Repositories with a fixed `@Entry.base` | Generate a unique key per test and delete only created entries; never use shared data another test can mutate. |

For repository testing, a dedicated server or base DN per test class is usually easier to manage. `@Entry(base = "ou=employees")` declares a fixed relative branch. Changing the base DN per test method requires a dedicated `ContextSource` and repository configuration for that namespace; never mutate the base DN of a bean shared across multiple tests or threads.

## Preparing the LDAP Server and Test Suffix

Use an LDAP server whose schema is compatible with the target directory. Embedded servers suit fast tests, while Testcontainers or standalone test servers help verify behavior of a specific LDAP product. Pin the image or server version so test results stay reproducible.

The test suffix should be separate from development and real data, such as `dc=example,dc=test`. Initialize the suffix and required schemas before running tests. The test bind account should hold permissions only on this suffix. When testing ACLs or denied permissions, create an account and policy dedicated to that scenario.

For example, a test `ContextSource` configuration can read values from dedicated properties:

```yaml
app:
  ldap:
    url: ${TEST_LDAP_URL}
    base: dc=example,dc=test
    user-dn: ${TEST_LDAP_BIND_DN}
    password: ${TEST_LDAP_PASSWORD}
```

Never point tests at a production directory. Use test-environment credentials and shut down the LDAP container after the Spring context finishes closing its connection pool. If the app manually creates a `ContextSource` or pool, ensure the bean has matching resource-closing lifecycle hooks.

## Creating an Isolated Branch per Test Method

When multiple tests share one `LdapTemplate` configured with base DN `dc=example,dc=test`, you can create an OU with a unique identifier for each test. `LdapNameBuilder` constructs DNs and escapes RDN values safely instead of concatenating DN strings from raw inputs.

The example below creates a test branch, adds a child OU and a person entry, and after the test calls `unbind` with `recursive = true` to delete the entire tree rooted at that isolated branch:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class DirectoryTreeIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    private Name testBranch;
    private String branchRdn;
    private boolean branchCreated;

    @BeforeEach
    void createIsolatedBranch() {
        branchRdn = "it-" + UUID.randomUUID().toString().replace("-", "");
        testBranch = LdapNameBuilder.newInstance()
                .add("ou", branchRdn)
                .build();

        ldapTemplate.bind(testBranch, null, organizationalUnit(branchRdn));
        branchCreated = true;
    }

    @Test
    void readsAnEntryInsideItsOwnBranch() {
        Name peopleDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", branchRdn)
                .build();
        ldapTemplate.bind(peopleDn, null, organizationalUnit("people"));

        String uid = "user-" + branchRdn;
        Name personDn = LdapNameBuilder.newInstance()
                .add("uid", uid)
                .add("ou", "people")
                .add("ou", branchRdn)
                .build();
        ldapTemplate.bind(personDn, null, personAttributes(uid));

        String commonName = ldapTemplate.lookup(
                personDn,
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("cn").get());

        assertEquals("Test " + uid, commonName);
    }

    @AfterEach
    void removeIsolatedBranch() {
        if (branchCreated) {
            ldapTemplate.unbind(testBranch, true);
            branchCreated = false;
        }
    }

    private Attributes organizationalUnit(String ou) {
        Attributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("organizationalUnit");
        attributes.put(objectClasses);
        attributes.put("ou", ou);
        return attributes;
    }

    private Attributes personAttributes(String uid) {
        Attributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attributes.put(objectClasses);
        attributes.put("uid", uid);
        attributes.put("cn", "Test " + uid);
        attributes.put("sn", uid);
        return attributes;
    }
}
```

This example assumes `ContextSource` is configured with base DN `dc=example,dc=test` and that suffix already exists on the server. `Name` instances passed to `LdapTemplate` are DNs relative to that base DN. OU and UID names embed a UUID to prevent collisions when JUnit runs tests in parallel. The server schema must allow the `objectClass` and attributes used in the fixture.

`branchCreated` is set to `true` only after binding the branch root succeeds. If branch creation fails, teardown does not attempt to delete an uncreated DN. Once the test has created the branch, cleanup removes all child entries too, even if assertions throw.

## Isolating Spring Data Repository Tests

Repository ODM maps entities according to `@Entry`. Example:

```java
@Entry(base = "ou=employees", objectClasses = {"inetOrgPerson"})
public class Employee {

    @Id
    private Name id;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "cn")
    private String commonName;
}
```

With this entity, the repository searches for entries under `ou=employees` relative to the `ContextSource` base DN. Two common ways avoid collisions:

1. Configure a dedicated base DN per test class, such as `ou=it-suite-a,dc=example,dc=test`, and create `ou=employees` underneath it before the repository runs. Each test class owns its own namespace and can seed data via LDIF or fixture builders.
2. Keep a fixed base DN yet generate a unique `uid` per test. Track created DNs or IDs so teardown deletes only those entries. If tests also create groups or child OUs, group all entries beneath one isolated branch for cleanup.

Never mutate the `ContextSource` base DN across test methods when repositories and connection pools share an application context. Spring Test can cache application contexts, so two test classes with differing properties need cleanly distinct context configurations. If you need per-class namespaces, supply properties before the context and repositories initialize.

A repository test should verify both DN placement and returned data. For instance, after saving an entity, verify the entry appears directly beneath `ou=employees` of the test base; after deleting, verify that DN no longer exists. This catches cases where a repository accidentally uses the wrong `LdapTemplate` or base DN.

## Cleaning Up the LDAP Tree in the Right Order

LDAP forbids deleting a parent entry while child entries remain via a standard Delete operation. A tree with `ou=employees` holding multiple person entries must be cleaned up from the leaves upward before deleting the parent OU.

With Spring LDAP, `LdapTemplate` provides the `unbind(Name, boolean recursive)` overload to delete a branch recursively. Call it only with a root DN belonging to a test namespace owned by the current test:

```java
ldapTemplate.unbind(testBranch, true);
```

If you need explicit step-by-step control or verification, list all DNs inside the test branch, sort by descending depth, and delete every child entry before its parent. Afterward, confirm the root branch no longer exists. When manipulating contexts manually, never hold `NamingEnumeration` or `DirContext` open longer than necessary; close resources in `finally` or use lifecycle-managed APIs.

Rules to uphold:

- Delete only DNs beneath the test suffix within a namespace created by the current test.
- Never delete `dc=example,dc=test`, Root DSE, or shared suite fixture branches.
- Never use broad filters to wipe all entries matching a common `objectClass` like `inetOrgPerson`.
- Create parent entries before child entries; delete child entries before parent entries.
- If cleanup fails, let the test suite report a clear failure. Never swallow exceptions and mask leftover data.
- For tests verifying deletion behavior, ensure teardown does not delete the fixture before business assertions finish checking results.

On some LDAP servers, subtree deletion permissions can differ from single-entry deletion permissions. Use a test account granted properly scoped rights and test ACL-denied deletions separately. Never assume a recursive operation is executed atomically by the server; a mid-operation failure can leave a partial subtree behind.

## Running Tests in Parallel Without Data Contention

Parallel execution cuts suite runtime, yet is safe only when every worker owns an independent namespace. UUIDs offer a simple way to generate unique RDNs per test. In CI pipelines, you can embed a run ID or worker ID in the namespace to trace leftover data after an aborted run.

If using a fixed base DN for repositories, generate a unique key per fixture and never reuse static DNs like `uid=alice`. If using per-class namespaces, each class needs its own base DN and class teardown deletes only its own branch. Avoid letting one test clean up a parent directory holding another test's data.

Some resources also require parallelism limits:

- An LDAP server/container can be shared when data is separated, yet schemas or global server settings must never be modified concurrently by multiple tests.
- Never alter schemas, ACLs, or global config in a test running concurrently with others.
- Each test must close connections or contexts it opened itself; never close a shared `ContextSource` bean at the end of a test method.
- Connection pools must close alongside the application context or container after all LDAP operations finish.

## Handling Errors Between Setup, Assertions, and Cleanup

Setup can fail after creating a few entries. Therefore, create one root branch first and place every child fixture under it. If a subsequent seeding step fails, teardown simply deletes that root branch to reclaim the partially created data.

For complex fixtures, use a helper or JUnit extension to manage resources. The helper should record the root DN as soon as the branch is created, provide seeding methods, and always run cleanup upon completion. If a test aborts from a timeout or abrupt JVM exit, in-process teardown might not run; run-ID-scoped namespaces let a CI cleanup step identify and purge leftover data safely.

Never rely on `@Transactional` to roll back LDAP operations. Spring-managed database transactions do not automatically turn LDAP operations into rollbackable transactions. Likewise, `@DirtiesContext` only evicts or refreshes a Spring application context; it does not delete entries written to an LDAP server outside the context. Explicit data cleanup is mandatory.

## Verifying Data and Resources After Tests

After each test or test class, verify that:

1. The root DN of the test namespace no longer exists after cleanup.
2. No child entries remain under the test branch.
3. Fixtures in other namespaces remain intact and unmodified.
4. No test-opened connections, contexts, or enumerations remain unclosed.
5. The LDAP server/container stops after all clients have finished using it.

In CI, log the run ID, namespace DN, and cleanup result for traceability. If cleanup fails, report the root DN and LDAP result code so maintainers know which branch remains. Avoid logging bind passwords or sensitive entry data.

## Common Errors

| Symptom | Possible cause | Fix |
|---|---|---|
| `EntryAlreadyExistsException` | Multiple tests share a DN or prior cleanup was incomplete | Use unique namespaces/UIDs; check for leftover DNs before seeding. |
| `ContextNotEmptyException` or parent deletion failure | Child entries remain under the branch | Delete leaf-first or use recursive unbind within a safe scope. |
| Test reads data from another test | Shared base DN and fixtures with hardcoded keys | Separate servers, base DNs, OUs, or fixture keys. |
| Passes alone, fails in parallel | Shared DN, schema, or global configuration | Use isolated namespaces; never mutate schema/global state concurrently. |
| Data remains after `@DirtiesContext` | Context closed while LDAP server retained entries | Add explicit LDAP cleanup or recreate the server/container. |
| Cleanup accidentally deletes shared fixtures | Cleanup DN too broad or root DN unchecked | Track test-created root DN and restrict cleanup under the test suffix. |

## Test Design Checklist

- [ ] Test LDAP server and suffix are isolated from real environments.
- [ ] Required schemas and `objectClass` definitions are loaded before creating fixtures.
- [ ] Every test or test class owns a dedicated DN namespace.
- [ ] DNs are built via escaping-aware APIs, never concatenated from arbitrary strings.
- [ ] Fixtures are created parent-before-child.
- [ ] Cleanup executes even when assertions fail and deletes only the test's namespace.
- [ ] Trees are deleted leaf-first or via recursive unbind within a verified scope.
- [ ] Parallel tests share no DNs, fixtures, or global configuration mutations.
- [ ] Connection pools, contexts, and containers close with their lifecycles.
- [ ] Neither `@Transactional` nor `@DirtiesContext` is relied upon to delete LDAP data.

Isolating the directory tree is part of test design, not an optional housekeeping step. When every test owns a clear namespace with root-DN-scoped setup and cleanup, Spring Data LDAP tests become more stable, run safely in parallel, and make leftover data easy to trace.
