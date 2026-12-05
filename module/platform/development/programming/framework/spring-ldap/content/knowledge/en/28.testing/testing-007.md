# Testing Bind, Modify, Rename, and Delete

In **Spring LDAP**, create, update, rename, and delete operations mutate directory data. Checking only a mapper or mocking `LdapTemplate` is not enough to know whether the application creates entries compliant with the schema, updates the intended attributes, resolves the new DN after a rename, or deletes only the target entry. You need **integration tests with a real test-dedicated LDAP server**, using synthetic data, an isolated naming context, and a deterministic cleanup procedure.

This lesson in the **Testing** chapter of the **SPRING_LDAP** module demonstrates testing `LdapTemplate.bind(...)`, `modifyAttributes(...)`, `rename(...)`, and `unbind(...)` with the UnboundID In-Memory Directory Server and JUnit 5. The same principles apply when the application uses `LdapClient` or ODM to manipulate entries. The examples exercise the data path through `LdapContextSource` and the LDAP protocol; user authentication, TLS, pooling, ACLs, and production-server-specific policies still require additional tests in an appropriate environment.

## 1. Understanding the Four Operations and LDAP Terminology

Method names in Spring LDAP can easily be confused with other concepts. In particular, **`LdapTemplate.bind(...)` is used to *create an entry***; it is not a user login or credential-verification operation (*LDAP authentication bind*). Likewise, **`unbind(...)` deletes an entry**, rather than logging out of a connection session.

| Spring LDAP Operation | Directory Behavior | What to Verify |
| --- | --- | --- |
| `bind(dn, null, attributes)` | Creates a new entry at the DN | Entry exists with expected `objectClass` and attributes; duplicate DN is rejected |
| `modifyAttributes(dn, modifications)` | Updates attributes of an existing entry | Post-update values match expectations; unrelated attributes remain unchanged |
| `rename(oldDn, newDn)` | Changes DN/RDN, corresponding to the LDAP Modify DN operation | New DN can be looked up, old DN is gone, preserved data remains present |
| `unbind(dn)` | Deletes the entry at the DN | Entry no longer exists; parent/child deletion follows server policy |

When an application calls `LdapTemplate`, the high-level path is:

```text
JUnit 5 → Repository/service → LdapTemplate
                                  │
                                  ▼
                         LdapContextSource
                                  │
                                  ▼
                            JNDI DirContext
                                  │
                                  ▼
                          Test LDAP server
                                  │
                         ┌────────┴────────┐
                         ▼                 ▼
                    DIT state         LDAP result/error
                         │                 │
                         └────────┬────────┘
                                  ▼
               Lookup/search to verify postconditions
```

The **DIT** (Directory Information Tree) is the tree of entries in the directory; the **DN** is each entry's unique Distinguished Name. In this example, `dc=example,dc=org` is the test directory's suffix, and `uid=an,ou=people` is a DN relative to that suffix. Loading fixtures directly into the server requires full DNs; calling `LdapTemplate` with a `ContextSource` configured with a base typically uses relative DNs.

## 2. Preparing Data and Defining the Test Contract

Suppose an application manages `inetOrgPerson` users:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    ├── uid=binh
    └── uid=temp-user  ← entry created individually per test
```

Each user has these attributes:

| Attribute | Role | Test Data Rules |
| --- | --- | --- |
| `objectClass` | Declares entry types and schema | `top`, `person`, `organizationalPerson`, `inetOrgPerson` |
| `uid` | User ID, used as the RDN | Non-empty; unique under the same parent branch |
| `cn` | Display name | Required by `person` objectClass |
| `sn` | Surname | Required by `person` objectClass |
| `mail` | Email | Optional; used to test adding, replacing, and removing an attribute |

Write the **contract to verify** before writing test code:

- Create entry: the newly created DN can be looked up; `uid`, `cn`, and `sn` values match.
- Duplicate DN creation: the server rejects it, and the original entry is not overwritten.
- Modify entry: `ADD`, `REPLACE`, and `REMOVE` update only the targeted attribute; unrelated fields remain unchanged.
- Rename DN: the new DN is reachable, the old DN is gone, and `cn` is preserved after the rename.
- Delete entry: searches no longer return the deleted entry; entries in other branches are unaffected.
- Error handling: non-existent entries, duplicate DNs, schema violations, or deleting a non-leaf branch with children must be clearly caught.

Use only synthetic data and test admin accounts. Never allow integration tests to access or mutate a production LDAP server.

## 3. Setting Up JUnit 5, Spring LDAP, and UnboundID

The examples run with Java 17+, Spring LDAP Core, JUnit Jupiter, and the UnboundID LDAP SDK. If your project already manages versions via a BOM or build configuration, Gradle can declare:

```groovy
dependencies {
    implementation 'org.springframework.ldap:spring-ldap-core'

    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

If there is no dependency management, declare compatible versions explicitly. The `javax.naming.directory.*` APIs belong to JDK JNDI, not a separate mock library.

To keep tests independent, start a fresh UnboundID server in `@BeforeEach` and stop it in `@AfterEach`:

```text
@BeforeEach
   ├─ Start server on loopback and ephemeral port
   ├─ Create dc=example,dc=org and ou=people
   └─ Create real LdapContextSource + LdapTemplate
        │
        ▼
@Test
   ├─ Execute bind / modify / rename / unbind
   └─ Lookup/search to inspect actual state
        │
        ▼
@AfterEach
   └─ Stop server and discard all test state
```

This approach takes slightly longer than reusing one server for the entire suite, but it is well suited for demonstrating write/delete behavior because every test starts from the exact same clean DIT. Port `0` lets the OS pick a free port; `127.0.0.1` avoids exposing a listener on external networks.

## 4. Complete Integration Code: Bind, Modify, Rename, and Delete

Create `src/test/java/com/example/ldap/EntryLifecycleIntegrationTest.java`. This is a **standalone JUnit 5 class**; it does not need a Spring Boot ApplicationContext, JNDI mocks, or an external LDAP server outside the JVM. Every `ldap.*` call runs over the real LDAP protocol.

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import java.net.InetAddress;
import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class EntryLifecycleIntegrationTest {

    private static final String BASE = "dc=example,dc=org";
    private static final String PEOPLE = "ou=people," + BASE;
    private static final String ADMIN = "cn=Directory Manager";
    private static final String PASSWORD = "test-password-only";

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;

    @BeforeEach
    void setUp() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE);

        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "test-ldap",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(ADMIN, PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            server.startListening();

            // Base fixture: parent entry is created before child entries.
            server.addEntries(
                    new Entry(BASE,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),
                    new Entry(PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people"))
            );

            LdapContextSource source = new LdapContextSource();
            source.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            source.setBase(BASE);
            source.setUserDn(ADMIN);
            source.setPassword(PASSWORD);
            source.setPooled(false);
            source.afterPropertiesSet();

            ldap = new LdapTemplate(source);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    private static LdapName dnFor(String uid) throws Exception {
        // Escape RDN per DN syntax, even when uid contains a comma.
        return new LdapName(
                "uid=" + Rdn.escapeValue(uid) + ",ou=people");
    }

    private static Attributes personAttributes(String uid) {
        BasicAttributes attrs = new BasicAttributes(true);

        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);

        attrs.put("uid", uid);
        attrs.put("cn", "Member " + uid);
        attrs.put("sn", "Member");
        return attrs;
    }

    private void createUser(String uid) throws Exception {
        ldap.bind(dnFor(uid), null, personAttributes(uid));
    }

    private String readString(LdapName dn, String attributeName) {
        return ldap.lookup(
                dn,
                (AttributesMapper<String>) attrs -> {
                    javax.naming.directory.Attribute value =
                            attrs.get(attributeName);
                    return value == null
                            ? null
                            : (String) value.get();
                }
        );
    }

    private boolean userExists(String uid) {
        List<String> ids = ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.ONELEVEL_SCOPE)
                        .where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get()
        );
        return !ids.isEmpty();
    }

    @Test
    void bindCreatesEntryThatCanBeLookedUp() throws Exception {
        LdapName dn = dnFor("an");

        ldap.bind(dn, null, personAttributes("an"));

        assertTrue(userExists("an"));
        assertEquals("an", readString(dn, "uid"));
        assertEquals("Member an", readString(dn, "cn"));
        assertEquals("Member", readString(dn, "sn"));
    }

    @Test
    void duplicateBindFailsWithoutReplacingEntry() throws Exception {
        LdapName dn = dnFor("an");
        createUser("an");

        assertThrows(
                org.springframework.ldap.NameAlreadyBoundException.class,
                () -> ldap.bind(
                        dn, null, personAttributes("an"))
        );

        // Original entry's values remain intact.
        assertEquals("Member an", readString(dn, "cn"));
    }

    @Test
    void modifyCanAddReplaceAndRemoveAnAttribute()
            throws Exception {
        LdapName dn = dnFor("binh");
        createUser("binh");

        ldap.modifyAttributes(dn, new ModificationItem[] {
                new ModificationItem(
                        DirContext.ADD_ATTRIBUTE,
                        new BasicAttribute("mail", "old@example.org"))
        });
        assertEquals("old@example.org", readString(dn, "mail"));

        ldap.modifyAttributes(dn, new ModificationItem[] {
                new ModificationItem(
                        DirContext.REPLACE_ATTRIBUTE,
                        new BasicAttribute("mail", "new@example.org"))
        });
        assertEquals("new@example.org", readString(dn, "mail"));

        ldap.modifyAttributes(dn, new ModificationItem[] {
                new ModificationItem(
                        DirContext.REMOVE_ATTRIBUTE,
                        new BasicAttribute("mail"))
        });
        assertNull(readString(dn, "mail"));

        // Other attributes remain intact.
        assertEquals("Member binh", readString(dn, "cn"));
        assertEquals("Member", readString(dn, "sn"));
    }

    @Test
    void renameChangesDnAndPreservesOtherAttributes()
            throws Exception {
        LdapName oldDn = dnFor("before");
        LdapName newDn = dnFor("after");

        createUser("before");
        ldap.rename(oldDn, newDn);

        assertEquals("Member before", readString(newDn, "cn"));
        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(oldDn)
        );
    }

    @Test
    void deleteRemovesOnlyTheRequestedEntry() throws Exception {
        LdapName toDelete = dnFor("temp");
        LdapName toKeep = dnFor("keep");

        createUser("temp");
        createUser("keep");

        ldap.unbind(toDelete);

        assertFalse(userExists("temp"));
        assertTrue(userExists("keep"));
        assertEquals("Member keep", readString(toKeep, "cn"));
    }

    @Test
    void renamingMissingEntryReturnsAnError() throws Exception {
        LdapName missing = dnFor("missing");
        LdapName target = dnFor("target");

        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.rename(missing, target)
        );
        assertFalse(userExists("target"));
    }
}
```

### What Is Actually Verified

| Test | Server Action Executed | Postcondition |
| --- | --- | --- |
| `bindCreatesEntryThatCanBeLookedUp` | LDAP Add Entry | New entry exists and required attributes read correctly |
| `duplicateBindFailsWithoutReplacingEntry` | Attempt Add Entry with duplicate DN | Throws `NameAlreadyBoundException`; original entry is not replaced |
| `modifyCanAddReplaceAndRemoveAnAttribute` | LDAP Modify with all three operation types | `mail` added → replaced → removed; `cn` and `sn` unchanged |
| `renameChangesDnAndPreservesOtherAttributes` | LDAP Modify DN | New DN can be looked up; old DN is gone; `cn` preserved |
| `deleteRemovesOnlyTheRequestedEntry` | LDAP Delete | Target entry is gone; other entries remain |
| `renamingMissingEntryReturnsAnError` | Modify DN with non-existent source DN | Throws `NameNotFoundException`; does not create a new entry |

The strength of this test suite is that **return values are not pre-programmed with Mockito**. Post-operation state is read back from the test server through `LdapTemplate`. If an operation fails, data is missing, or code uses the wrong DN, the assertions fail.

## 5. Testing Bind: `objectClass`, DN, and Duplicate Errors

Common signature:

```java
ldapTemplate.bind(dn, null, attributes);
```

Where:

- `dn` specifies the location of the new entry; if `ContextSource` already configures a base suffix, pass a relative DN.
- `null` is the unused Java object parameter when creating an entry purely from attributes.
- `attributes` contains `objectClass` and the fields required by the schema.

With `inetOrgPerson`, inherited `objectClass` values and required attributes must align. Never let a test "pass" by disabling schema validation and inserting invalid entries: doing so masks errors that will occur on a production server.

**Creating a duplicate DN** must fail per LDAP Add Entry behavior. If business logic calls for "create or update," design that behavior explicitly and test both branches. Do not blindly swap `bind` for `rebind`; overwriting an existing entry can drop attributes or alter schema classes.

### Entry-Creation Bind Differs from Authentication Bind

An LDAP authentication bind validates a DN/password against the server, usually via context creation or an appropriate authenticate API. That differs from `ldapTemplate.bind(dn, null, attributes)`, which creates an entry. Therefore, `bindCreatesEntryThatCanBeLookedUp` **does not prove user authentication works**. To test authentication, write separate tests using a non-admin account and password, along with wrong-password or locked-account cases if supported by the server.

## 6. Testing Modify: ADD, REPLACE, and REMOVE

LDAP allows modifying an entry's attributes without recreating the entry. JNDI represents changes using `ModificationItem`:

| Type | Example | Outcome to Check |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add `mail=old@example.org` | New attribute/value is added per schema |
| `DirContext.REPLACE_ATTRIBUTE` | Replace `mail` with `new@example.org` | Old value is replaced by the new value |
| `DirContext.REMOVE_ATTRIBUTE` | Remove `mail` | Attribute disappears or specified value is removed |
 
Example replacing email:

```java
ModificationItem replaceMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "new@example.org")
);

ldapTemplate.modifyAttributes(relativeDn, new ModificationItem[] {
        replaceMail
});
```

For solid testing:

1. **Read the initial value first** to establish a baseline.
2. Execute the modify operation.
3. **Read back from the server** to confirm the expected value.
4. Also check an unrelated attribute to catch unintended mutations.
5. For multi-valued attributes, compare as sets when order is not meaningful.

For multi-valued attributes, `ADD_ATTRIBUTE` can append a value to the existing set, though adding an already-present value may be rejected by the server. `REMOVE_ATTRIBUTE` with `BasicAttribute("member", "dn...")` usually removes that specific value, whereas `REMOVE_ATTRIBUTE` with only the attribute name typically removes the entire attribute. Verify exact behavior against the schema and LDAP implementation your application uses.

Do not remove `cn` or `sn` from a `person` entry if the schema requires them, unless the explicit purpose of the test is to verify that the server rejects schema violations. When testing invalid data, assert the expected exception rather than breaking the shared fixture.

## 7. Testing Rename: From Old DN to New DN

`ldapTemplate.rename(oldDn, newDn)` renames an entry, corresponding to the LDAP protocol's **Modify DN** operation. For example:

```text
Before:
uid=before,ou=people,dc=example,dc=org

After:
uid=after,ou=people,dc=example,dc=org
```

In the JUnit code in Section 4, both DNs are relative to `dc=example,dc=org` configured on `LdapContextSource`. Thus, appending the suffix again to `oldDn` or `newDn` in the repository layer would produce invalid paths.

After renaming, verify **both sides**:

- **New DN:** the entry can be looked up and non-RDN attributes are preserved.
- **Old DN:** lookup fails (or searching the old location returns no results).

When changing an RDN from `uid=before` to `uid=after`, the server may update the `uid` attribute value according to Modify DN rules and the `deleteOldRDN` flag. Check the RDN attribute against your application's contract and the target server's behavior; do not assume every LDAP implementation keeps or deletes the old RDN value identically across all configurations.

### Rename Differs from Modifying Display Attributes

Changing `cn` (display name) via `modifyAttributes(...)` does not automatically rename a DN whose RDN is `uid=...`. Conversely, renaming a DN does not automatically update email, display name, or other application-managed attributes.

Moving an entry to a different OU can also be performed via Modify DN on some servers, but cross-superior/naming-context moves and child-subtree handling depend on the LDAP implementation. For baseline tests, start with **renaming within the same OU** and add move tests when your target environment explicitly supports it.

### Building Safe DNs

If an RDN is built from input, never concatenate strings directly when the value may contain commas or plus signs:

```java
String uid = "doe, jane";
LdapName relativeDn = new LdapName(
        "uid=" + Rdn.escapeValue(uid) + ",ou=people"
);
```

Use `LdapName`, `Rdn.escapeValue(...)`, or `LdapNameBuilder` for DNs; use `LdapQueryBuilder` for **filters**. DN escaping and filter escaping follow two different syntaxes. Beyond syntax validation, the application must also restrict which OUs an account is permitted to modify.

## 8. Testing Delete: Deleting Only the Right Entry Without Wiping a Branch

`LdapTemplate.unbind(dn)` maps to the LDAP Delete operation. On a successful deletion:

- The deleted DN can no longer be looked up.
- Matching searches no longer return that entry.
- Other entries in the same OU remain intact.

That is why `deleteRemovesOnlyTheRequestedEntry` creates both `temp` and `keep`. If you only assert that searching for `temp` returns empty, the test fails to prove the operation did not accidentally delete other entries.

**Deleting a parent entry that still has child entries** is typically rejected by the server with a non-leaf error, because standard LDAP Delete removes only a single entry. Spring LDAP provides variants supporting recursive deletion depending on API/version, but you should avoid using them in ordinary CRUD tests: deleting an entire branch can wipe fixtures needed by other tests or affect a shared server.

An additional test should construct:

```text
ou=temporary,ou=people,dc=example,dc=org
└── uid=child,ou=temporary,ou=people,dc=example,dc=org
```

Then attempt `unbind("ou=temporary,ou=people")` using a relative context and verify that the server rejects it because child entries exist; delete the child entry first and then delete the OU. Never run subtree-deletion scenarios against a shared LDAP environment.

### Cleaning Up Data with `try/finally`

When starting a **fresh server per test** as in our example, `@AfterEach` shuts down the entire server and discards state. When sharing one server across multiple tests, clean up at the entry level:

```java
LdapName dn = new LdapName("uid=temp,ou=people");

ldapTemplate.bind(dn, null, personAttributes("temp"));
try {
    // Assertions and operations under test.
} finally {
    ldapTemplate.unbind(dn);
}
```

This pattern works when the entry still exists upon entering `finally`. If the test itself deletes/renames the entry or fails mid-way, cleanup must inspect state and use the **current DN**; avoid letting a cleanup exception mask the original test failure. You can also generate unique DNs with UUIDs and/or isolate each test in its own OU.

## 9. Testing Errors and Server Fidelity

Not every failure case can be tested using only valid fixtures.

| Error or Case | How to Trigger in Tests | What to Assert |
| --- | --- | --- |
| Duplicate entry creation | `bind` twice with the same DN | `NameAlreadyBoundException` or corresponding LDAP error |
| Modify non-existent entry | `modifyAttributes` with a non-existent DN | `NameNotFoundException` or appropriately mapped exception |
| Rename missing source | `rename(missing, target)` | Target entry is not created; throws not-found error |
| Rename to existing DN | Create two entries, then rename the first to the second's DN | Server rejects and neither entry is lost |
| Missing mandatory attribute | Create `person` without `sn` with schema validation enabled | Server rejects the Add Entry operation |
| Delete non-empty parent | Create OU + child entry, then delete the OU first | Server returns non-leaf / context-not-empty error |
| Missing write permission | Use a low-privilege account on an ACL-enabled LDAP server | LDAP rejects it; directory data remains unchanged |
| Disconnect during modify | Fault injection or controlled integration server test | Application handles the error; verify actual state before retrying |

When testing with UnboundID, basic protocol and schema errors can be verified at the integration level, but ACL permissions, password policies, group membership rules, and Active Directory/OpenLDAP behaviors may differ from production. When business logic relies on ACLs or custom attributes, add tests against a **server matching the deployment environment**.

### Why Retrying Write Operations Requires Caution

LDAP write commands are not always **idempotent**:

- Retrying `bind` after the server already created the entry may fail with duplicate DN.
- Retrying `ADD_ATTRIBUTE` may fail with attribute value already exists.
- Retrying `rename` may fail because the source DN is gone.
- Retrying `unbind` may fail because the entry is already deleted.

When a client loses its connection after sending a write request, never assume the server did not execute the change. An advanced integration scenario should simulate a timeout/disconnect, read the current state back using a fresh context, and then decide whether to retry. Do not blindly retry every write operation merely because an exception is a network error.

## 10. Distinguishing Unit Tests, Integration Tests, and Operational Tests

| Goal | Testing Approach | Needs an LDAP Server? |
| --- | --- | --- |
| Mapper reads `Attributes` into DTO | Use `BasicAttributes` directly | No |
| Service calls the right `bind/modify/rename/unbind` operations | Mock `LdapOperations` or repository | No |
| Real entries created/modified/renamed/deleted | Real `LdapTemplate` + UnboundID embedded | Yes, embedded |
| ODM reads/writes entries per annotations | Integration test with matching LDAP schema | Yes |
| Production-like ACL authorization, unprivileged accounts | Test server configured with matching ACLs | Yes |
| LDAPS/StartTLS, certificates, timeouts, pooling | Properly configured integration/staging environment | Yes |

With `LdapClient`, you still need before/after verification on the server rather than merely asserting that the fluent API was invoked. With ODM, verify that annotations such as `@Entry`, `@Attribute`, and `@Id` actually create entries matching the expected schema and DN, including during rename or delete.

A test using admin credentials only proves that the operation succeeds under test-admin privileges; it does not substitute for testing application account authentication or real write permissions. Likewise, the UnboundID server listening on `ldap://127.0.0.1` in our example does not verify TLS, truststores, pooling, or referral behavior.

## 11. Common Pitfalls When Running Integration Tests

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `NameNotFoundException` on `bind` | Missing parent OU or wrong base DN | Seed parents first; compare relative DN against `ContextSource` base |
| `NameAlreadyBoundException` | DN left over from an earlier test or duplicate bind | Isolated server, unique DN, explicit cleanup |
| `objectClass` violation | Missing `cn`/`sn` or attribute disallowed by schema | Fix the fixture per schema; never blindly disable validation |
| Modify has no expected effect | Used `ADD` instead of `REPLACE`; wrong attribute name | Inspect `ModificationItem` and read back from server |
| Entry not found after rename | Wrong base/suffix on new DN or unescaped RDN | Use `LdapName`, review `ContextSource.setBase(...)` |
| Delete fails due to child entries | Attempted to delete OU before deleting its children | Delete children first; check deletion scope |
| Tests pass individually but fail as a suite | Shared DN or shared server mutated by other tests | Isolate servers/namespaces or reset fixtures |
| Results differ between UnboundID and production | Different schema/ACL/matching rule/implementation | Add tests against a compatible LDAP server |
| Credentials appear in logs | Test credentials logged in exceptions/logs or real accounts used | Use dummy credentials and protect secrets for external servers |

When failures occur, distinguish among **seeding failure**, **rejected LDAP operation**, **mapper reading data incorrectly**, and **incomplete cleanup**. Never make a test pass by mocking away the server in an integration test meant to prove real LDAP interactions.

## 12. Practice Exercises

1. Add a `telephoneNumber` attribute to an entry; test all three variants `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE` with schema-valid data.
2. Create two entries with different DNs. Attempt to rename the first entry to the second entry's DN and verify that neither entry is overwritten after the error.
3. Add a temporary OU containing a user. Write a test verifying that the server rejects deleting a non-empty OU, then delete the user before deleting the OU.
4. Create a UID containing a comma. Use `Rdn.escapeValue(...)` and `LdapName`, then run the create → lookup → rename → delete lifecycle.
5. Rename a `uid` RDN and verify the exact behavior of the RDN attribute on the LDAP implementation in use.
6. Run the test suite multiple times and in different orders. Prove that every test starts from an independent initial DIT without relying on leftover state.
7. If your system targets a real LDAP server, add an integration test using a low-privilege account to verify that modify/delete operations are properly denied according to ACLs.

**Completion criteria:** Learners can distinguish entry creation from LDAP authentication; write JUnit 5 tests for `LdapTemplate.bind`, `modifyAttributes`, `rename`, and `unbind` against a real UnboundID server; verify postconditions of every operation via lookup/search; handle relative DNs, schemas, and common errors; keep test data isolated; and recognize when additional verification on a production-compatible server is required.
