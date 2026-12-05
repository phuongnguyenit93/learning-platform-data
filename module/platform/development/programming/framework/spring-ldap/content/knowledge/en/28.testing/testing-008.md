# Testing Authentication and Access Permissions

In **Spring LDAP**, a successful LDAP connection does not mean the application has **authenticated the right user** or **enforced the right access controls**. An account might log in validly yet lack permission to read sensitive attributes or modify entries. Conversely, a search returning results via a service account does not prove the password a user just entered is correct. Testing these two behaviors requires clearly identifying **which identity is used at each step**, **what operation is sent to the server**, and **what access policy is configured**.

This lesson belongs to the **Testing** chapter of the **SPRING_LDAP** module. You will practice with `LdapContextSource`, `LdapTemplate.authenticate(...)`, and JUnit 5, then design read/write permission tests against an ACL-enabled LDAP server. These concepts connect directly to DN/filter searches, `ContextSource` configuration, TLS, pooling, error handling, and entry operations via `LdapTemplate`, `LdapClient`, or ODM.

## 1. Distinguishing Authentication from Authorization

**Authentication** answers the question: *Can this identity prove who it is?* With basic LDAP, a client can perform an **LDAP simple bind** using a DN and password. If the server accepts the credentials, authentication succeeds under that bind mechanism.

**Authorization** answers the question: *What operations is the authenticated identity allowed to perform on which entries or attributes?* This policy usually resides in an **ACL (Access Control List)** or equivalent server mechanism. It may depend on the user's DN, groups, OUs, operation types, attributes, and server-specific rules.

```text
Application receives uid + password
              │
              ▼
    [1] Look up user's DN
         using service account
              │
              ▼
    [2] Attempt bind with DN + password
              │
        ┌─────┴─────┐
        │           │
      Wrong       Valid
        │           │
        ▼           ▼
     Reject   Authenticated
                    │
                    ▼
    [3] Check permissions for operation
           (search/read/modify/delete)
                    │
              ┌─────┴─────┐
              │           │
        Insufficient  Sufficient
              │           │
              ▼           ▼
           Reject       Allow
```

Step [1] can be executed by a service account; step [2] verifies the user's password; step [3] uses **the identity actually used by the server for the operation**. If the application continues reading/writing over a **broadly privileged service account connection**, the LDAP permissions enforced are those of the service account, not automatically those of the logged-in user. The application must enforce authorization at the business layer or execute operations with a context carrying the user's identity according to its chosen security design.

| Goal | Behavior to Test | Valid Conclusion |
| --- | --- | --- |
| Authenticate valid password | Bind user DN with the right password | Server accepts that DN's credentials |
| Reject wrong password | Bind with a different password | Server rejects authentication |
| Non-existent account | Lookup by UID returns no results | Login flow fails safely |
| Unusual filter input | UID contains asterisks, parentheses, and escape characters | Input remains a filter value, not altered filter syntax |
| Read permissions | Execute search/lookup with a **restricted account** | Sees only the entries/attributes allowed by policy |
| Write permissions | Attempt modify/delete with an unprivileged account | Server rejects; data remains unchanged |
| Service account | Bind and search users via service account | Proves only the service account's permissions |

**Watch out for method names:** `LdapTemplate.bind(dn, null, attributes)` in Spring LDAP is used to **create an entry**; it is not a user authentication call. To verify login credentials, use `LdapTemplate.authenticate(...)` or open a `DirContext` with the DN/password and let the server perform the bind.

## 2. Choosing a Test Server Based on the Security Behavior to Verify

For much of the login flow, you can use the **UnboundID In-Memory Directory Server**. It runs inside the JVM and accepts LDAP connections over local TCP, making it suitable for testing DN lookup and bind attempts with dummy credentials.

However, testing with UnboundID does not automatically prove the **ACL behavior of OpenLDAP, Active Directory, or a production LDAP server**. Several access-control mechanisms and password policies depend entirely on implementation and server configuration.

| Scenario | UnboundID In-Memory | Production-Matched LDAP Test Server |
| --- | --- | --- |
| Standard user DN + password authentication | Suitable | Also verify when special policies apply |
| Safe DN lookup by UID/filter | Suitable | Suitable |
| Wrong password, non-existent UID | Suitable | Suitable |
| Basic DN, schema, attribute names | Suitable with matching fixture | Required when custom schemas exist |
| Read/write ACLs by DN/OU/attribute | **Cannot be inferred from bind tests** | Requires real policy config to verify |
| Lockout, expiration, password history policies | Does not fully represent | Use a server with matching policies |
| Active Directory: UPN, account status, LDAP controls | Not an AD replica | Isolated Active Directory test domain |
| TLS certificates, StartTLS/LDAPS, pooling, referrals | Requires dedicated test infrastructure | Requires deployment-matched testing |

In this lesson, we build an **authentication test suite with UnboundID** first, then present the **contract and example for ACL testing on another server**. This keeps test reports from conflating successful authentication with verified access controls.

## 3. Test Data and Login Scenario Design

Suppose the test LDAP naming context is `dc=example,dc=org`:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    │   ├── cn: An Nguyen
    │   └── userPassword: <dummy password>
    └── uid=binh
        ├── cn: Binh Tran
        └── userPassword: <different dummy password>
```

**User entries must include `userPassword` and schema-valid attributes** so the server can authenticate binds using the entry's DN. If `userPassword` in production uses a custom hashing scheme or plugin, pick a compatible fixture and server; never use real users' plaintext passwords as test data.

Minimum test cases:

| Test Case | Input | Expectation |
| --- | --- | --- |
| Correct password | `an` + An's password | Authentication succeeds |
| Wrong password | `an` + another password | Authentication fails |
| Non-existent user | `ghost` + any password | Authentication fails |
| Cross-user password mismatch | `an` + Binh's password | Authentication fails |
| Input with filter characters | UID `an*)(uid=*` | Must not become a query matching other users |
| Direct bind succeeds | An's full DN + An's password | Creates an authenticated context |
| Direct bind wrong password | An's full DN + wrong password | Server rejects context creation |
| Insufficient permission to edit entry | Reader DN + modify command | Rejected on a real ACL server; value stays unchanged |

Empty-password scenarios should be designed **separately** to inspect library and server behavior: in LDAP, a simple bind with an empty password follows special rules for anonymous/unauthenticated binds. Login flows should typically **reject empty strings before issuing a bind**, rather than treating successful context creation as proof of user authentication.

## 4. Dependencies and JUnit 5 Test Workflow

The examples use Java 17+, Spring LDAP Core, JUnit Jupiter, and the UnboundID LDAP SDK. If your project uses dependency management via a BOM:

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

If no BOM is used, pin compatible versions in the build. JNDI is included in Java via `javax.naming.*`, so no separate JNDI library is needed.

We will start a **fresh server per JUnit test method**, with the listener bound strictly to `127.0.0.1` and an ephemeral port. `cn=Directory Manager` is used only to seed data and perform the pre-authentication DN search; test passwords are dummy values.

```text
@BeforeEach
    │
    ├─ Create UnboundID server, bind listener on 127.0.0.1:0
    ├─ Seed dc=example,dc=org / ou=people
    ├─ Seed uid=an / uid=binh and userPassword
    └─ Initialize LdapTemplate with service DN
    │
    ▼
@Test
    ├─ Find user DN from uid
    ├─ Verify password via LDAP bind
    └─ Verify pass/fail with assertions
    │
    ▼
@AfterEach
    └─ Stop server, clear test state
```

## 5. Complete Example: Authenticating with `LdapTemplate` and Direct Bind

Create `src/test/java/com/example/ldap/LdapAuthenticationIntegrationTest.java`. This is a **self-contained JUnit 5 class** using real `LdapTemplate` and `LdapContextSource` instances, without mocking authentication outcomes.

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import java.net.InetAddress;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class LdapAuthenticationIntegrationTest {

    private static final String BASE = "dc=example,dc=org";
    private static final String PEOPLE = "ou=people," + BASE;
    private static final String ADMIN_DN = "cn=Directory Manager";
    private static final String ADMIN_PASSWORD = "test-admin-only";
    private static final String AN_DN = "uid=an," + PEOPLE;
    private static final String AN_PASSWORD = "an-test-password";
    private static final String BINH_PASSWORD = "binh-test-password";

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;
    private String ldapUrl;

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

        // Dummy admin credentials, used only inside the test server.
        config.addAdditionalBindCredentials(ADMIN_DN, ADMIN_PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            server.startListening();

            server.addEntries(
                    new Entry(BASE,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry(PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    new Entry(AN_DN,
                            new Attribute("objectClass", "top",
                                    "person", "organizationalPerson",
                                    "inetOrgPerson"),
                            new Attribute("uid", "an"),
                            new Attribute("cn", "An Nguyen"),
                            new Attribute("sn", "Nguyen"),
                            new Attribute("mail", "an@example.org"),
                            new Attribute("userPassword", AN_PASSWORD)),

                    new Entry("uid=binh," + PEOPLE,
                            new Attribute("objectClass", "top",
                                    "person", "organizationalPerson",
                                    "inetOrgPerson"),
                            new Attribute("uid", "binh"),
                            new Attribute("cn", "Binh Tran"),
                            new Attribute("sn", "Tran"),
                            new Attribute(
                                    "userPassword", BINH_PASSWORD))
            );

            ldapUrl = "ldap://127.0.0.1:" + server.getListenPort();

            // Service account used only to look up DNs and initialize the flow.
            LdapContextSource serviceContext =
                    contextSource(ADMIN_DN, ADMIN_PASSWORD);
            ldap = new LdapTemplate(serviceContext);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    private LdapContextSource contextSource(
            String bindDn, String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(BASE);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false);
        source.afterPropertiesSet();

        return source;
    }

    private boolean authenticate(String uid, String password) {
        return ldap.authenticate(
                query()
                        .base("ou=people")
                        .where("uid").is(uid),
                password
        );
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    @Test
    void acceptsCorrectPasswordForExistingUser() {
        assertTrue(authenticate("an", AN_PASSWORD));
        assertTrue(authenticate("binh", BINH_PASSWORD));
    }

    @Test
    void rejectsWrongPassword() {
        assertFalse(authenticate("an", "incorrect-password"));
    }

    @Test
    void rejectsAnotherUsersPassword() {
        assertFalse(authenticate("an", BINH_PASSWORD));
    }

    @Test
    void rejectsUnknownUser() {
        assertFalse(authenticate("ghost", "any-test-password"));
    }

    @Test
    void escapesUserNameUsedInSearchFilter() {
        // Prevent filter characters from turning input into another condition.
        assertFalse(authenticate("an*)(uid=*", AN_PASSWORD));
        assertFalse(authenticate("*", AN_PASSWORD));
    }

    @Test
    void directBindAsUserSucceedsWithCorrectCredentials()
            throws Exception {

        LdapContextSource userSource =
                contextSource(AN_DN, AN_PASSWORD);

        DirContext context = userSource.getReadOnlyContext();
        try {
            Attributes attributes = context.getAttributes(
                    new LdapName("uid=an,ou=people")
            );

            assertEquals("An Nguyen",
                    attributes.get("cn").get());
        } finally {
            context.close();
        }
    }

    @Test
    void directBindRejectsIncorrectCredentials() {
        LdapContextSource userSource =
                contextSource(AN_DN, "incorrect-password");

        assertThrows(
                org.springframework.ldap.AuthenticationException.class,
                userSource::getReadOnlyContext
        );
    }
}
```

### What Does This Test Suite Prove?

- `authenticate("an", AN_PASSWORD)`: Spring LDAP queries for entry `an`'s DN and verifies the password via the appropriate LDAP authentication operation. When credentials match, it returns `true`.
- Wrong password or missing UID: the flow returns `false` for normal failure cases rather than allowing login.
- `authenticate("an*)(uid=*", ...)`: the query created by `LdapQueryBuilder` treats the input as a **value**, preventing it from becoming filter syntax matching multiple users.
- Direct bind: `LdapContextSource` is configured with An's DN and correct password; `getReadOnlyContext()` must connect and bind successfully before reading the entry. The context is closed in `finally`.
- Direct bind with wrong password: the server rejects creating a context with that identity, and Spring LDAP throws `AuthenticationException`.

Each test uses a fresh server; no credentials or entries leak across tests. The passwords in the test class are dummy values. When using a container or external server outside the JVM, replace them with environment-provided test secrets and ensure passwords are never logged.

**Important limitation:** after a successful direct bind, being able to read `cn` in this example reflects the default permissions of the **running UnboundID server**. Do not conclude that a standard account on a production LDAP server can read every entry or attribute. To test real permissions, you must use an LDAP server with **matching ACLs configured**, as shown next.

## 6. Designing Integration Tests for Real Access Permissions

Suppose a system requires the following policy:

- The `reader` account may search and read `uid`, `cn`, and `mail` under `ou=people`.
- The `reader` account may not modify `mail`, delete entries, or rename DNs.
- The `editor` account may only modify `mail` within an authorized branch.
- The `userPassword` attribute must not be exposed as readable data to `reader`.
- A test admin account is used to seed fixtures and inspect before/after state; never use it as the identity for assertions about `reader`'s permissions.

To prove these rules, run an **OpenLDAP/LDAP test server with ACLs matching the policy above**, or a compatible test domain if production uses Active Directory. You cannot simply add a `groupOfNames` entry with `member` and assume the server enforces access controls.

### Permission Matrix to Cover

| Identity | Search under `ou=people` | Read `cn` | Read `userPassword` | Modify `mail` | Delete |
| --- | --- | --- | --- | --- | --- |
| `reader` | Allowed | Allowed | Disallowed | Denied | Denied |
| `editor` | Per ACL | Per ACL | Disallowed | Allowed within granted scope | Denied |
| Test admin | Per test admin config | Yes | Per server policy | Yes | Yes |

The matrix is the **desired contract**, not an LDAP default. Actual permissions are governed by server ACLs/configuration. For tests to be meaningful, the ACL fixture must be explicitly known and applied before assertions run.

### Example Write-Permission Test on an ACL-Enabled Server

The snippet below shows the **assertion part** of a suite using two configured `LdapTemplate` beans connected to an **ACL-enabled LDAP test server**: `readerLdap` binds with a read-only account, while `adminLdap` binds with a test account permitted to read baseline data. Fixtures and ACLs must be set up beforehand; this snippet belongs in a correspondingly configured test class and **does not run against the default UnboundID setup in Section 5**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

// readerLdap and adminLdap were created using two ContextSources
// with different credentials against an LDAP server with test ACLs.
// Fixture has uid=an,ou=people,dc=example,dc=org
// with mail=an@example.org.

@Test
void readerCannotModifyMail() throws Exception {
    LdapName dn = new LdapName("uid=an,ou=people");

    assertThrows(NoPermissionException.class, () ->
            readerLdap.modifyAttributes(dn,
                    new ModificationItem[] {
                        new ModificationItem(
                                DirContext.REPLACE_ATTRIBUTE,
                                new BasicAttribute(
                                        "mail", "changed@example.org"))
                    })
    );

    // Read back with an authorized account: the failure must not alter the data.
    String current = adminLdap.lookup(
            dn,
            (AttributesMapper<String>) attributes ->
                    (String) attributes.get("mail").get());

    assertEquals("an@example.org", current);
}
```

This example assumes the ACL returns LDAP `insufficientAccessRights` for the modify command, which Spring LDAP translates to `NoPermissionException`. Some policies **hide the existence** of entries/attributes from accounts without read permission; in such cases, search/lookup may return empty or a different error. Tests must assert **expectations matching the target policy and implementation**, rather than forcing every permission error into a single exception type.

**Both assertions are necessary:** assert that the command is rejected and assert that the data remained unchanged. Checking only the exception does not prove the entry was not altered by an earlier step or a buggy cleanup routine.

### Testing Read Permissions and Hidden Attributes

Reading an entry governed by ACLs does not always throw an exception:

- The server may return **the entry while filtering out** attributes the account is not allowed to read.
- The server may **omit the entry** if the account lacks search permission.
- The server may reject the operation with an authorization error code.

Therefore, for a policy where `reader` can read `cn` but not `userPassword`, write two separate checks: reading `cn` succeeds, and explicitly requesting the attribute list verifies `userPassword` is absent—or that the server rejects the request according to the specific policy. Never write any returned password value to test logs, even on failure.

Specifically, **being able to read `userPassword` is not a prerequisite for LDAP bind authentication**: a server can validate passwords internally while denying service accounts read access to the password attribute.

## 7. Avoiding Confusion Between Service Account Permissions and User Permissions

A very common architectural mistake:

```text
User A logs in successfully
       │
       ▼
Application stores userId = A
       │
       ▼
LdapTemplate still uses admin's ContextSource
       │
       ▼
Modify entry on LDAP
       │
       ▼
LDAP server checks ADMIN's permissions, unaware of A
```

This is not an LDAP bug; it reflects the **connection identity** the application is using. If business rules require that User A can only edit their own data, the system must authorize at the business layer before writing through the service account, or execute the operation using a context carrying an appropriately scoped identity. Dedicated tests must verify this rule at the service and/or server level.

A helpful test progression includes:

1. **Authentication test:** A's password succeeds, while B's password fails for A's DN.
2. **Service authorization test:** even after A is authenticated, the service rejects modifying B's entry.
3. **Server ACL test:** a read-only account cannot modify or delete entries on the LDAP test server.
4. **Audit/exception test:** when denied, the application returns an appropriate business error without leaking passwords or sensitive details.

Never treat `ldapTemplate.authenticate(...) == true` as proof that the user has been granted full read/write permissions.

## 8. Testing Inputs and Authentication Error Handling

### DNs, Filters, and Restricting Search Scope

If users log in with a `uid`, the application may look up their DN using a filter. Use `LdapQueryBuilder.where("uid").is(uid)` to escape special characters. For example, UID `an*)(uid=*` must remain **a single UID value**, not syntax adding extra filter conditions.

Restrict the query's **base DN** to allowed OUs such as `ou=people`; do not blindly accept a full DN from a client and bind or modify anywhere in the tree. If the system must accept external DNs, parse them with `LdapName` and verify structural membership within the allowed subtree rather than using plain `String.endsWith(...)`.

### Empty Passwords and Anonymous/Unauthenticated Binds

Under the LDAP specification, a simple bind with a non-empty name and an empty password can be interpreted as **unauthenticated authentication** on some servers. Therefore, during user login, enforce explicit input checks:

```java
public boolean login(String uid, String password) {
    if (uid == null || uid.isBlank()
            || password == null || password.isEmpty()) {
        return false;
    }

    return ldapTemplate.authenticate(
            query()
                    .base("ou=people")
                    .where("uid").is(uid),
            password
    );
}
```

Never treat an empty password as valid simply because an LDAP context could be opened. Also decide your policy on whitespace in passwords: do not arbitrarily call `trim()` since spaces can be part of a real password.

### Classifying Failures

| Scenario | Test Behavior to Verify | Notes |
| --- | --- | --- |
| UID has no entry | Reject login | Do not reveal account existence in public error messages |
| Wrong password | Reject login | Rate limiting may be applied at app/infrastructure level |
| Empty password | Blocked before binding | Avoid unauthenticated binds |
| Wrong service account credentials | Raises a config/operational error | Do not report as wrong user password |
| LDAP server unreachable | Service dependency error | Do not collapse all failures into "invalid credentials" |
| Context closed improperly | Resource/connection leak | Ensure closure in `finally` or try-with-resources where supported |
| User has valid password but is locked/expired | Expectation per server policy | Requires an LDAP server implementing that mechanism |
| ACL denies operation | Exception/error per server and policy | Must verify postcondition that data remained unchanged |

Distinguishing **authentication failures** (invalid credentials) from **LDAP infrastructure failures** (server unavailable, certificate error, DNS, timeout) helps the application respond safely and makes operations easier to diagnose. Service unit tests can mock controlled network errors; actual connectivity, TLS, and pooling must be verified in an integration environment.

## 9. TLS, Pooling, and Security Practices During Testing

The authentication example in Section 5 uses `ldap://127.0.0.1` to avoid external dependencies. It **does not prove** that the production application protects passwords in transit. LDAP simple binds over unencrypted connections expose credentials on the network; use **LDAPS or StartTLS** with proper certificate verification in deployment.

Requirements that should have separate tests:

| Requirement | Appropriate Test |
| --- | --- |
| LDAPS/StartTLS | Connect to a TLS-enabled test server using a test truststore and test certificates |
| Trusted certificate | Verify connection succeeds with a valid certificate |
| Untrusted certificate or hostname mismatch | Connection is rejected |
| Pooling/context reuse | Use a test pool config; verify identity and transaction boundaries |
| Credential isolation | Never allow a context bound as user A to execute operations for B |
| Timeout/connection loss | Fault injection and exception handling; verify resources are closed |
| Rate limiting/account lockout | Test at the application layer or a server supporting the corresponding policy |

Do not disable certificate verification with a trust-all manager in a test meant to verify TLS security. Never seed real production passwords, emails, or DNs. When testing on a shared server, use a **dedicated naming context, dedicated test accounts, and restricted permissions** to avoid altering data out of scope.

For connection pooling, verify identity handling rules: never assume a pool serving a service account is safe to reuse for operations under another user's identity. Testing authentication via `LdapTemplate.authenticate` uses context creation mechanics different from holding onto a user's `DirContext` long-term.

## 10. Choosing Test Layers so Bugs Are Not Missed

| Goal | Unit Test | UnboundID Integration | Real ACL/TLS LDAP Server |
| --- | --- | --- | --- |
| Reject empty uid/password | Yes | Can supplement | Not needed for simple validation |
| Safely build filter from UID | Can capture arguments | Yes, via bind/search results | Yes when custom schema applies |
| DN/password authentication | Mocks do not prove bind | Yes | Yes, needed for custom policies |
| Business authz "A cannot edit B" | Yes, with mocked repository | Can run real flow | Yes if permissions also rely on ACLs |
| Server ACL read/modify/delete | No | Not by default | **Mandatory** |
| Lockout, expiration, password policy | No | Depends on test server support | **Requires matching server** |
| LDAPS/StartTLS and pooling | Mocks are insufficient | Extra setup required | **Requires matching environment** |
| ODM or `LdapClient` with restricted identity | Test logic independently | API integration testing | Re-verify on target server |

Crucially, every test should make explicit the **bind identity**, **expected permissions**, **which server enforces the policy**, and **postconditions**. "Login succeeded" or "search returned results" is too narrow a piece of evidence to conclude authorization is secure.

## 11. Practice Exercises

1. Add account `uid=lan` to the UnboundID fixture with its own dummy password. Write tests verifying that the right password succeeds while a wrong password and another user's password both fail.
2. Implement the `login(uid, password)` service method from Section 8. Write unit tests ensuring `null`, empty strings, and whitespace-only UIDs are rejected before calling LDAP.
3. Add UID inputs containing `*`, `(`, `)`, and backslashes. Verify that `LdapQueryBuilder` keeps them as filter values.
4. Create two contexts: a service account and a user account. Read the same entry with both, and explain why real permissions must be tested under the actual connection identity.
5. Configure an LDAP test server with a read-only `reader` ACL. Use the example in Section 6 to verify the server rejects modifications and preserves the `mail` value.
6. Add a test for reading `cn` while verifying that `userPassword` is not exposed to `reader` under the configured ACL.
7. Plan tests with real TLS: valid certificate, untrusted certificate, hostname mismatch, and mid-connection drop.
8. Audit whether your current application uses a service account to modify entries after authenticating a user. If so, add tests for business-layer authorization rules before writes.

**Completion criteria:** Learners can distinguish authentication from authorization; write JUnit 5 tests checking valid and invalid DN/password credentials with Spring LDAP on UnboundID; recognize the boundary between service account permissions and user permissions; design an ACL matrix and test read/write permissions and postconditions on an appropriate server; and safely handle filters, empty passwords, TLS, pooling, and connection failures without over-extrapolating from a single successful bind.
