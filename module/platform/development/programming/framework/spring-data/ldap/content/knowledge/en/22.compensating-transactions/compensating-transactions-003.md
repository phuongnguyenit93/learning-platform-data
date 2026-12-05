# Configuring ContextSourceTransactionManager

When a business operation needs to modify **multiple LDAP entries**, an error in a later operation can leave the directory in a partially updated state. For example, an application creates an employee entry, modifies an attribute, and then encounters an exception. Spring LDAP provides `ContextSourceTransactionManager` to **attempt to undo** the executed changes using inverse LDAP operations, known as **compensating transactions**.

This lesson belongs to the **Compensating Transactions** chapter of the `SPRING_DATA_LDAP` module. It focuses on properly configuring `ContextSourceTransactionManager`, `TransactionAwareContextSourceProxy`, and `LdapTemplate`; using `@Transactional` at the service layer; observing commit/rollback; connecting with repositories, schemas, DNs, and safe filters; and testing against a real directory.

**Important limitation:** this is an **application-side** mechanism, not an ACID transaction or atomic locking/rollback provided by the LDAP server. It does not guarantee rollback on connection loss, access-control errors, or concurrent modifications. Base LDAPv3 has no universal multi-operation transaction mechanism; RFC 5805 describes an optional *LDAP Transactions Extension*, but `ContextSourceTransactionManager` **does not rely on that extension**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of **compensation** and distinguish it from relational database transactions.
2. Understand how Spring LDAP records operations and creates reverse operations for rollback.
3. Correctly configure the three components: **target ContextSource**, **TransactionAwareContextSourceProxy**, and **ContextSourceTransactionManager**.
4. Use `@Transactional(transactionManager = "ldapTransactionManager")` to define transaction boundaries at the service layer.
5. Identify API configuration differences between Spring LDAP 3.x and newer versions, avoiding incompatible constructor examples.
6. Design integration tests for commit, rollback, exceptions, concurrent changes, connection loss, and LDAP permissions.
7. Choose when to use the compensating mechanism versus idempotency, pending states, and supplementary reconciliation.

## 2. Scenario Requiring Compensating Transactions

Suppose an employee management application has an LDAP tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    └── cn=engineering
~~~

To onboard an employee, the business workflow wants to:

1. Create `uid=an,ou=people,dc=example,dc=org` with object class `inetOrgPerson`.
2. Record `description` or update a related entry.
3. Confirm success only when all mandatory steps finish.

If step 2 fails after step 1 has already been written to LDAP, relying solely on Java exception handling will not automatically delete the newly created entry. With `ContextSourceTransactionManager`, Spring can record **step 1 entry creation** and then attempt to execute **entry deletion** during rollback.

Example expected outcomes when compensation succeeds:

| Milestone | Directory State |
| --- | --- |
| Before calling the service | `uid=an` does not exist yet. |
| After LDAP `bind` creates the entry | `uid=an` already exists. |
| Subsequent step throws an exception | Spring begins logical rollback. |
| Compensation succeeds | The newly created entry is deleted; state returns close to the pre-request state. |
| Compensation fails | A partial entry may remain; reconciliation and manual or automated remediation are required. |

**Distinguishing two easily confused terms:** In `LdapTemplate`, `bind(dn, obj, attrs)` is the operation to **create an entry**, while `unbind(dn)` is the operation to **delete an entry**. They are **different** from the LDAP *BindRequest* used to authenticate a connection and the *UnbindRequest* used to close a connection.

## 3. How Does ContextSourceTransactionManager Work?

`ContextSourceTransactionManager` implements Spring's `PlatformTransactionManager`. When a transaction-managed service method is called, it collaborates with `TransactionAwareContextSourceProxy` to record data-modifying LDAP operations and prepare the corresponding undo operations.

~~~mermaid
sequenceDiagram
    autonumber
    participant Caller as Controller / Scheduler
    participant Tx as Spring @Transactional
    participant Proxy as TransactionAwareContextSourceProxy
    participant Dir as LDAP Directory
    Caller->>Tx: Call business service
    Tx->>Proxy: Start transaction context
    Proxy->>Dir: LDAP Modify / Add / Delete / Rename
    Dir-->>Proxy: Result of each operation
    Note over Proxy: Record info needed to undo
    alt All logic succeeds
        Tx->>Proxy: Logical commit
        Note over Proxy: Finalize pending steps / clean temporary data
    else Exception triggers rollback
        Tx->>Proxy: Logical rollback
        Proxy->>Dir: Compensating LDAP operation
        Dir-->>Proxy: Compensation success or failure
    end
    Tx-->>Caller: Return result / throw exception
~~~

The library provides `CompensatingTransactionOperationRecorder` and `CompensatingTransactionOperationExecutor` implementations to manage pre-write recording, primary operation execution, and commit/rollback. **The LDAP server has no knowledge that these multiple requests belong to a Spring logical transaction**.

### Types of Changes and Compensation Approaches

| Spring LDAP Operation | Example Reverse Operation | Points to Verify |
| --- | --- | --- |
| `LdapTemplate.bind(...)` (create entry) | `unbind` the created entry. | Must have permission to delete the entry; the entry might already be referenced or modified elsewhere. |
| `modifyAttributes(...)` | Restore the recorded old attribute values. | May fail if lacking permission to read old values or if concurrent changes occurred. |
| `rename(oldDn, newDn)` | Rename back to `oldDn`. | The old DN must still be available; permissions are needed in the relevant branch. |
| `unbind(dn)` (delete entry) | Can temporarily **rename** the entry so rollback renames it back. | Temporary name, ACLs, and tree structure must be compatible. |
| `rebind(dn, ...)` (replace entry) | Can use the temporarily renamed original entry to restore. | The temporary name might collide; concurrent changes from other clients are not isolated. |

For `unbind`/`rebind`, saving all old attributes to delete and recreate the entry **is not always feasible**. Thus, the compensating manager can **rename the old DN to a temporary DN**, and only delete it permanently on commit; on rollback, it renames it back. This is why understanding `TempEntryRenamingStrategy` in a later section is important.

### No True ACID

- **Atomicity:** every constituent LDAP operation may still have been accepted by the server before the error; compensation is only a recovery **attempt**.
- **Consistency:** the directory's schema and ACLs are checked per individual operation; they do not automatically enforce overall business rules.
- **Isolation:** other transactions can observe intermediate states or modify the same entry.
- **Durability:** accepted operations become real data on the server; rollback only succeeds if subsequent compensating requests can execute.

Therefore, `@Transactional` on an LDAP service **is not equivalent** to `@Transactional` with `DataSourceTransactionManager` or `JpaTransactionManager`.

## 4. Proper Configuration Architecture

Three objects play distinct roles:

~~~mermaid
flowchart TD
    A["LdapContextSource (target)"] --> B["TransactionAwareContextSourceProxy"]
    B --> C["LdapTemplate used for reads/writes"]
    C --> D["Spring Data LDAP Repository or Service"]
    A --> E["ContextSourceTransactionManager"]
    F["@Transactional on Service"] --> E
    F --> D
~~~

**Most important rules:**

- `ContextSourceTransactionManager` receives the **target ContextSource**.
- `LdapTemplate` receives the **TransactionAwareContextSourceProxy** wrapping the target.
- Every operation requiring compensation must pass through an `LdapTemplate`/repository that actually uses **that proxy**, within the same transaction boundary.
- When multiple transaction managers exist, `@Transactional` must explicitly specify the LDAP manager.

If `LdapTemplate` uses the target directly, operations will bypass the compensation recording mechanism; if the application accidentally uses a different context source, the transaction manager configuration exists without having the desired effect.

## 5. Dependencies and Connection Configuration

Examples assume Java 17+, Spring Boot 3.x, Spring LDAP 3.x, and Spring Data LDAP from a compatible version set. Required dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

These elements go inside `<dependencies>` in your existing `pom.xml`. Spring Boot manages library versions via its BOM; do not manually mix Spring LDAP Core and Spring Transaction from different version branches.

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-writer,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
~~~

The password comes from the `LDAP_BIND_PASSWORD` environment variable of the **Java process**. With LDAPS, the JVM must trust the certificate and verify the hostname; if using StartTLS, TLS negotiation must **succeed before Simple Bind**. Do not run transactions containing multiple write operations using a read-only Search account.

**Practical note:** `spring.ldap.*` lets Spring Boot auto-configure `LdapContextSource` in standard setups. However, to control the **target + proxy + manager** wiring in this lesson, the next section declares the beans explicitly. Avoid creating two parallel sets of `LdapTemplate`/`ContextSource` and accidentally calling the non-transactional one.

## 6. Java Configuration for Spring LDAP 3.x

Illustrative file `config/LdapCompensationConfig.java`:

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.transaction.compensating.manager.ContextSourceTransactionManager;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class LdapCompensationConfig {

    // Target ContextSource: creates physical DirContext instances.
    @Bean("ldapTargetContextSource")
    public LdapContextSource ldapTargetContextSource(
            @Value("${spring.ldap.urls}") String ldapUrl,
            @Value("${spring.ldap.base}") String baseDn,
            @Value("${spring.ldap.username}") String bindDn,
            @Value("${spring.ldap.password}") String password) {

        LdapContextSource target = new LdapContextSource();
        target.setUrl(ldapUrl);
        target.setBase(baseDn);
        target.setUserDn(bindDn);
        target.setPassword(password);
        // Spring invokes afterPropertiesSet during bean initialization.
        return target;
    }

    // ContextSource for any LdapTemplate/repository needing compensation.
    @Bean("contextSource")
    @Primary
    public ContextSource contextSource(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("ldapTemplate")
    public LdapTemplate ldapTemplate(
            @Qualifier("contextSource") ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }

    // Spring LDAP 3.x: setter-based configuration.
    @Bean("ldapTransactionManager")
    public PlatformTransactionManager ldapTransactionManager(
            @Qualifier("ldapTargetContextSource") ContextSource target) {
        ContextSourceTransactionManager manager =
                new ContextSourceTransactionManager();
        manager.setContextSource(target);
        return manager;
    }
}
~~~

Here, bean names and `@Qualifier` annotations **matter**:

| Bean | Actual Object | Used By |
| --- | --- | --- |
| `ldapTargetContextSource` | Original `LdapContextSource` | `ContextSourceTransactionManager`; target of the proxy |
| `contextSource` | `TransactionAwareContextSourceProxy` | `LdapTemplate` and LDAP operations requiring compensation |
| `ldapTemplate` | `LdapTemplate(proxy)` | Services and repositories when properly wired |
| `ldapTransactionManager` | `ContextSourceTransactionManager(target)` | `@Transactional(transactionManager = "ldapTransactionManager")` |

`@Primary` on the proxy helps prevent situations where two `ContextSource` beans exist and an auto-wired component accidentally receives the target. In a real project, check **which bean is used by Spring Data LDAP repositories**; custom setups may require adjusting how repositories obtain `LdapTemplate`. If wiring is not yet verified, test transactions using `LdapTemplate` explicitly before moving to repositories.

### 6.1. Differences When Using Spring LDAP 4.1+

In newer API versions, the constructor taking `ContextSource` is recommended; the no-arg constructor and `setContextSource(...)` are marked deprecated. When your project uses a version with the new constructor, **replace only the transaction manager bean method** with:

~~~java
@Bean("ldapTransactionManager")
public PlatformTransactionManager ldapTransactionManager(
        @Qualifier("ldapTargetContextSource") ContextSource target) {
    return new ContextSourceTransactionManager(target);
}
~~~

Keep the target/proxy/template beans from the previous configuration unchanged. **Do not combine both bean creation styles at once.** If you are on a Spring LDAP 3.x version without the `ContextSource` constructor, keep the setter approach accordingly. Verify the API of the exact `spring-ldap-core` version your project compiles against.

### 6.2. Why You Should Not Manually Close the Context in Each LdapTemplate Operation

`LdapTemplate` automatically manages acquiring and releasing `DirContext`. `TransactionAwareContextSourceProxy` ensures the transaction-bound context is not closed prematurely and tracks modifying operations. Manually acquiring a `DirContext` from the target and closing it mid-service can **bypass** the compensating proxy.

If using JNDI directly, ensure operations run through the context supplied by the proxy and handle its lifecycle correctly. For common operations, prefer `LdapTemplate`.

## 7. Using @Transactional at the Service Layer

Once configured, a service can declare a **logical transaction boundary** for multiple LDAP changes—for example, creating an `inetOrgPerson` and updating its `description` attribute.

`service/PeopleProvisioningService.java`:

~~~java
package com.example.directory.service;

import java.util.regex.Pattern;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PeopleProvisioningService {

    private static final Pattern UID =
            Pattern.compile("[a-z][a-z0-9._-]{2,31}");

    private final LdapTemplate ldapTemplate;

    public PeopleProvisioningService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void createThenTag(String uid, boolean failAfterWriting) {
        if (uid == null || !UID.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        // DN relative to spring.ldap.base=dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");

        attributes.put(objectClasses);
        attributes.put("uid", uid);
        attributes.put("cn", "Demo " + uid);
        attributes.put("sn", "Demo");

        // LDAP bind in the sense of creating an entry, not logging in.
        ldapTemplate.bind(dn, null, attributes);

        // Second LDAP operation within the same logical transaction.
        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", "created by lab"))
        };
        ldapTemplate.modifyAttributes(dn, changes);

        if (failAfterWriting) {
            throw new IllegalStateException("Simulated failure for rollback");
        }
    }
}
~~~

### Commit Flow

When `failAfterWriting=false`:

1. Spring opens the logical transaction and retains the associated context.
2. `bind(...)` creates the user entry with `cn`, `sn`, and a valid `objectClass` chain.
3. `modifyAttributes(...)` sets `description`.
4. The method finishes normally; the transaction manager performs a logical commit.
5. The entry remains with `description: created by lab`.

### Rollback Flow

When `failAfterWriting=true`:

1. Both operations may have already been accepted by the LDAP server.
2. `IllegalStateException` is an **unchecked exception**, so Spring marks the transaction for rollback by default.
3. The transaction manager uses the recorded information to **attempt** reversing `modifyAttributes`, and then **attempt** deleting the entry created by `bind`.
4. If compensation succeeds, searching by `uid` no longer returns the new entry.
5. If compensation encounters an error, the data may not be in its initial state; alerting/reconciliation is required.

The demo scope is a **single entry** for easy observation. In real business workflows, one method might create a user and update a group; for such operations you must consider DN references, group modification permissions, and the impact on other users reading intermediate data.

**Do not treat this example as an "all-or-nothing" guarantee:** a Java method throwing an exception does not mean the LDAP server has definitely erased all traces of earlier operations.

## 8. Rules for Using @Transactional

### 8.1. Specify the Transaction Manager Explicitly

In an application with both JDBC/JPA and LDAP, multiple transaction manager beans are usually present. Use:

~~~java
@Transactional(transactionManager = "ldapTransactionManager")
public void updateDirectory() {
    // LDAP changes go through the configured template/proxy.
}
~~~

If you use `@Transactional` without specifying a manager name, Spring may pick a default database transaction manager or fail due to ambiguity. In that case, LDAP changes will not be managed as expected.

### 8.2. Spring AOP and Self-Invocation

The following example easily causes the annotation to have no effect:

~~~java
@Service
public class WrongExample {
    public void outer() {
        inner(); // Direct call on the same object, typically bypasses the proxy.
    }

    @Transactional(transactionManager = "ldapTransactionManager")
    public void inner() {
        // LDAP writes here may not be inside a transaction.
    }
}
~~~

Place `@Transactional` on public methods invoked **through the Spring bean proxy**, typically service methods called by a controller or another service. A method calling another method on the same object instance can bypass transaction advice under default proxy mode.

### 8.3. Rollback Rules by Exception Type

Under standard Spring transaction configuration, `RuntimeException` and `Error` trigger rollback, whereas **checked exceptions** do not trigger rollback automatically by default. If business logic requires rollback when a checked exception is thrown:

~~~java
@Transactional(
    transactionManager = "ldapTransactionManager",
    rollbackFor = Exception.class
)
public void provision() throws Exception {
    // ...
}
~~~

Do not catch and swallow every exception inside a transactional method and return `false`: if the method finishes normally, the transaction may commit. When you want it to fail, throw a meaningful exception or mark rollback via the appropriate Spring mechanism.

## 9. TempEntryRenamingStrategy for Entry Deletion and Replacement

Spring LDAP provides `TempEntryRenamingStrategy` to support operations such as `unbind` and `rebind`. The default strategy `DefaultTempEntryRenamingStrategy` appends a suffix to the leaf naming component; for example, a temporary name might look like:

~~~text
Original:  uid=lan,ou=people,dc=example,dc=org
Temporary: uid=lan_temp,ou=people,dc=example,dc=org
~~~

When a delete operation happens within a logical transaction:

~~~mermaid
sequenceDiagram
    participant S as Service
    participant Tx as Spring LDAP Compensation
    participant LDAP as Directory
    S->>Tx: unbind(uid=lan)
    Tx->>LDAP: Rename uid=lan -> uid=lan_temp
    alt Commit succeeds
        Tx->>LDAP: Delete temporary entry
    else Rollback succeeds
        Tx->>LDAP: Rename uid=lan_temp -> uid=lan
    end
~~~

### Warnings When Using Temporary Names

- The entry at the temporary DN **can appear in Search results** before commit, allowing other applications to see intermediate data.
- Rename/delete operations may require ACL permissions on both the old and new DNs.
- The temporary name could collide with an existing entry or violate schema naming constraints.
- For trees with **child entries**, renaming/deleting an entire subtree is more complex; do not assume large subtree deletion is safe by default without testing.
- `DifferentSubtreeTempEntryRenamingStrategy` lets you place temporary names in another configured subtree, but you must pre-create the temporary branch, manage ACLs, and test the server's entry/subtree move capabilities.

You can customize the renaming strategy via `manager.setRenamingStrategy(strategy)`. Only change it with a clear business reason and after thoroughly testing both commit and rollback cases; changing the suffix does not fix the mechanism's lack of isolation.

## 10. Integrating with Spring Data LDAP Repositories and ODM

`SPRING_DATA_LDAP` typically maps entries via `@Entry`, `@Id`, and `@Attribute` and accesses them using `LdapRepository`. A user entity can look like this:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Corresponding getters/setters in the actual entity.
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

If the repository is configured to use an **`LdapTemplate` wired with `TransactionAwareContextSourceProxy`** and the service has a proper `@Transactional` boundary, changes flowing through the proxy-managed LDAP layer can participate in compensation. Verify this with an **integration test**, because merely placing `@Transactional` on a repository does not prove the beans are using the right context source.

When you need to update a few specific attributes, `LdapTemplate.modifyAttributes(...)` gives you control over which changes are recorded. Especially when an entity contains multi-valued attributes or attributes managed by another application, avoid loading and saving the whole entity without understanding how ODM diffs and writes attributes.

For Delete/Rename or entry replacement operations through a repository, compare the actual call path against the LDAP operations recorded by the Spring LDAP proxy. A single repository method may issue multiple internal LDAP commands, so the compensation outcome must be verified against the directory.

## 11. Integration Testing Commit and Rollback

To verify transactions, you need a test directory with the `inetOrgPerson` schema, the `ou=people,dc=example,dc=org` branch, a restricted-write account, and valid TLS. You can use an OpenLDAP container or an equivalent test directory; never use real employee data.

JUnit 5 example using Spring Boot Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

@SpringBootTest
class LdapCompensationIntegrationTest {

    @Autowired
    private PeopleProvisioningService service;

    @Autowired
    private LdapTemplate ldapTemplate;

    private List<String> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>)
                    attrs -> (String) attrs.get("uid").get()
        );
    }

    @Test
    void rollbackTriesToRemoveCreatedEntry() {
        String uid = "txrollbackdemo";
        assertTrue(findByUid(uid).isEmpty());

        assertThrows(
            IllegalStateException.class,
            () -> service.createThenTag(uid, true)
        );

        assertTrue(findByUid(uid).isEmpty());
    }

    @Test
    void commitLeavesEntryInDirectory() {
        String uid = "txcommitdemo";
        assertTrue(findByUid(uid).isEmpty());

        service.createThenTag(uid, false);

        assertEquals(List.of(uid), findByUid(uid));
        // Clean up the entry in the test environment after verification.
    }
}
~~~

**Conditions for this example:** the fixture must ensure both `uid` values do not exist prior to the test, the account has the required Add/Modify/Delete permissions, and the test cleans up data afterward. A passing test on a test directory **does not prove** every network failure or concurrent write scenario will recover.

### Checking Operation Sequences

You should observe test server logs/traces (with sensitive data masked) or use `ldapsearch` to read the entry after each case:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-writer,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(&(objectClass=inetOrgPerson)(uid=txrollbackdemo))" \
  dn uid cn sn description
~~~

The filter above searches for the entry by `uid`; to investigate failed rollback cases, you also need to check for temporary entries with the `_temp` suffix or partially updated attributes when operations involve renames.

### Required Testing Matrix

| Case | Expected Result / What to Verify |
| --- | --- |
| Both create/update steps succeed | Logical commit; entry exists with the new attribute. |
| Runtime exception after write | Manager attempts rollback; entry returns to initial state if compensating commands succeed. |
| Default checked exception | May still commit if `rollbackFor` is not configured. |
| Checked exception with `rollbackFor` | Triggers compensation attempt. |
| Calling `@Transactional` from the same class | May bypass the AOP proxy and not start a transaction. |
| `LdapTemplate` uses target instead of proxy | Operations are not tracked by the recorder as expected. |
| Wrong transaction manager | LDAP is not managed by the configured manager. |
| Missing Delete/Rename permission | Compensation can fail even though earlier forward operations succeeded. |
| Deleting an entry with children | Check subtree limitations and renaming strategy; do not assume multi-level deletion is safe. |
| Collision with temporary DN | Rename operation may fail; a handling plan is needed. |
| Connection loss after write | Recovery is not guaranteed because compensating operations cannot be sent. |
| Two clients modifying the same entry | No isolation; rollback may conflict/fail or overwrite another change. |
| Simultaneous LDAP + SQL changes | No XA/two-phase commit from this LDAP manager; dedicated consistency design is required. |

## 12. Why Can Compensation Fail?

### 12.1. Connection Loss or Unavailable LDAP Server

If the first request already modified the directory and then the network drops, the transaction manager cannot be sure how far the server processed the last request and cannot send the undo operation. Compensation **does not replace** controlled retries, auditing, or data reconciliation mechanisms.

### 12.2. Concurrent Modifications and Lack of Isolation

Client A modifies `mail`, Client B modifies the same entry, and then A rolls back. If A's compensating operation writes back the old value, it may overwrite B's valid change. The LDAP server does not lock entries according to the application's `@Transactional` boundaries.

### 12.3. Access Permissions and Schema

An account permitted to create an entry may not have permission to delete, rename, or restore old attributes. Additionally, `objectClass` changes or schema policies can render the reverse operation invalid. Always test with the **actual Bind DN of the application**, not just an admin account.

### 12.4. Temporary Renames and Group References

When the directory temporarily renames a DN, a `groupOfNames` entry may still have `member` pointing to the old DN. Different directories may or may not automatically update references. Other clients can also read the intermediate state.

### 12.5. Incomplete Capture of Old Data

The compensating mechanism needs to know old data in order to restore it. ACLs may hide attributes or the server may restrict operational attributes, leaving the recorded state incomplete. In particular, avoid repeating operations on password attributes or sensitive data if the library/ACLs cannot guarantee accurate restoration.

## 13. Safer Business Design When Compensation Is Not Enough

Some workflows require higher-level control:

- **Idempotency:** each business request carries a stable ID so retries do not create duplicate users or groups.
- **Pending/reconciliation state:** persist business markers such as "creating", "created", or "needs fix" in a suitably reliable store; after errors, actual LDAP state can be compared to resume safely.
- **Limit write scope:** update only the necessary set of attributes, avoiding deleting/replacing entire entries unless required.
- **Coordinate by DN:** reduce concurrent write contention on the same entry; enforce uniqueness rules and inspect server responses.
- **Clear error reporting:** separate forward-operation errors from rollback/compensation errors; never report "successfully undone" without evidence.
- **Audit and alerting:** log request ID, operation type, normalized/policy-compliant DN, timestamp, and status; never log passwords or unnecessary personal data.
- **Recoverability:** establish procedures to inspect temporary entries, group references, and inconsistent states, and repair them in a controlled manner.

If a business flow coordinates LDAP and a SQL database, a `ContextSourceTransactionManager` **does not create an ACID distributed transaction**. Some versions of Spring LDAP provided `ContextSourceAndDataSourceTransactionManager` for client-level coordination, but it does not implement XA/two-phase commit either and the API may be deprecated depending on version. Evaluate per-step failure modes, state persistence/reconciliation, and version documentation before choosing it.

## 14. Connection Security, Filters, and Schema in Transactions

Even with `@Transactional`, LDAP operations must still meet security requirements:

- Use **LDAPS** or **StartTLS established successfully before Bind**, verifying the certificate chain and hostname.
- Store service account passwords in a secret manager or environment variables; never put them in source control, traces, or exception messages.
- Separate limited-write service accounts from read-only accounts. **Compensation** permissions must be tested, including Delete/Rename/Modify where needed.
- Never accept raw DNs or `objectClass` values from HTTP payloads. The application must construct DNs via `LdapNameBuilder`, not string concatenation.
- When searching for an entry before updating, use `LdapQueryBuilder` and RFC 4515 filter escaping, bounding base DN, scope, and result size.
- Respect schema rules: an `inetOrgPerson` entry requires `cn` and `sn` (inherited from `person`); failing due to `objectClassViolation` can trigger compensation if earlier operations already ran.
- Do not run failure/rollback tests against real user accounts or groups; prefer a test directory with dedicated fixtures.

Example filter to find a user before starting write operations:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
~~~

This prevents `uid` input from distorting the filter. However, **finding an entry does not guarantee Modify permission or compensation capability**. Check ACLs and real server errors.

## 15. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@Transactional` has no effect | Forgot `@EnableTransactionManagement` or self-invocation within the same class. | Call the service bean through the Spring proxy; verify transaction advice. |
| Rollback does not delete newly created entry | `LdapTemplate` uses the target ContextSource or wrong manager. | Check target/proxy wiring and the `ldapTransactionManager` name. |
| Two `LdapTemplate` beans exist | Auto-configuration and custom config create parallel beans. | Inspect the bean graph; inject the template pointing to the proxy. |
| Compile error on constructor `ContextSourceTransactionManager(ContextSource)` | Spring LDAP 3.x lacks the new constructor. | Use the no-arg constructor + setter matching your version. |
| Deprecation warning on constructor/setter | Project uses Spring LDAP 4.1+ which has the new constructor. | Switch to the `ContextSource` constructor if supported by the API. |
| Commit succeeds but entry still named `_temp` | Temporary data cleanup at commit failed or rename did not complete. | Check server/logs; reconcile temporary entries and Delete permissions. |
| Rollback fails with `Insufficient Access Rights` | Missing Delete/Rename/Modify permissions on the relevant branch. | Design ACLs sufficient for the compensation policy and scoped to business needs. |
| Errors when using JDBC + LDAP | Mixed up managers or expected XA. | Separate transaction boundaries, design compensation and cross-system reconciliation. |
| Intermediate data visible to other clients | No isolation. | Limit operations, coordinate by DN, or redesign the business workflow. |
| Timeout during rollback | Slow network/server or connection drop. | Do not assume recovery succeeded; record state as needing reconciliation. |

## 16. Hands-On Exercises

**Exercise 1 — Redraw the wiring.** Given four beans `ldapTargetContextSource`, `contextSource`, `ldapTemplate`, and `ldapTransactionManager`, draw dependency arrows and explain why the manager must receive the target while the template receives the proxy.

**Exercise 2 — Commit and rollback.** Run `createThenTag("txlab01", false)` against a test directory and verify the entry exists. Run `createThenTag("txlab02", true)` and verify the new entry disappears **if compensation succeeds**. Simulate a connection drop in a controlled test and note the limitations of rollback.

**Exercise 3 — Test both error types.** Try throwing a `RuntimeException` and a checked `Exception`. Compare default behavior, then enable `rollbackFor = Exception.class`. Be sure to invoke the method via the Spring bean proxy, not directly on a `new` instance.

**Exercise 4 — Test compensation permissions.** Configure a test account with Add permission but without Delete permission. Let an earlier write succeed and then trigger rollback. Observe the compensation error and actual directory state; propose an appropriate least-privilege ACL policy.

**Exercise 5 — Temporary rename.** Create a deletable test entry, execute `LdapTemplate.unbind(...)` inside a transaction, and intentionally throw an exception. Observe the `_temp` name if the server allows it; explain why another client's Search could see the intermediate state.

**Exercise 6 — Repository.** Move create/update operations to `DirectoryPersonRepository` and write a test proving the repository actually uses the `LdapTemplate` pointing to `TransactionAwareContextSourceProxy`. If rollback behavior differs from using `LdapTemplate` directly, check bean wiring first.

## 17. Self-Review Questions

1. What mechanism does `ContextSourceTransactionManager` use to perform rollback, and why does it lack ACID guarantees?
2. Why must the **target ContextSource** go into the manager while the **proxy** goes into `LdapTemplate`?
3. How does `LdapTemplate.bind(...)` differ from an LDAP BindRequest at the protocol level?
4. Two LDAP operations succeeded; the service throws `IllegalStateException`. Which conditions can still cause rollback to fail?
5. Does `@Transactional` run when one method of the same service calls another annotated method on itself?
6. Does a checked exception trigger rollback by default in standard Spring configuration?
7. What effect does `DefaultTempEntryRenamingStrategy` have on `unbind` and `rebind`?
8. Why can another user observe the same entry in an intermediate state even when the service is annotated with `@Transactional`?
9. When an application has both `JpaTransactionManager` and `ContextSourceTransactionManager`, what must be done on the annotation?
10. What tests are required to confirm that both forward operations and compensating operations have sufficient LDAP permissions?
11. Should the `userPassword` field be included in routine employee profile compensation operations? Why or why not?
12. Why is one passing rollback integration test insufficient to guarantee recovery in all production scenarios?

**Takeaway:** to configure `ContextSourceTransactionManager` properly, wire **target ContextSource -> transaction manager**, and wire **target -> TransactionAwareContextSourceProxy -> LdapTemplate/repository**. Place `@Transactional` at service boundaries that genuinely go through the Spring proxy, test against a real directory, and always design a reconciliation plan for cases where compensation fails.

### References

- [Spring LDAP — ContextSourceTransactionManager API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/ContextSourceTransactionManager.html): compensating mechanism, constructors, and wiring requirements.
- [Spring LDAP — TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): transaction-bound context and recorder.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `bind`, `unbind`, `modifyAttributes`, `rename`.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): ContextSource setup, Spring LDAP transactions, and directory operations.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, proxies, and rollback rules.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations and Search/Modify.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, schemas, and objectClasses.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional LDAP transaction extension, distinct from Spring's compensating mechanism.
