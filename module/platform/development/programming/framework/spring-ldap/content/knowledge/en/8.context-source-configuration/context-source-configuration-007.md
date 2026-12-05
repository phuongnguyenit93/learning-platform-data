# Read-Only Context and Contexts Used for Modifying Data in Spring LDAP

## 1. Why distinguish between read contexts and write contexts?

An application integrated with an LDAP directory service typically performs two kinds of work: **lookups** (finding a user by UID, reading an email, checking groups) and **data modifications** (creating entries, editing attributes, renaming DNs/RDNs, or deleting entries). At the Spring LDAP layer, the **ContextSource** interface expresses this distinction in intent with two methods:

~~~java
DirContext getReadOnlyContext();
DirContext getReadWriteContext();
~~~

**getReadOnlyContext()** requests a directory context intended for read-only operations. **getReadWriteContext()** requests a context intended for operations that may modify entries. Both return the JNDI **javax.naming.directory.DirContext** interface.

**The most important point:** the method name is not a security boundary. **Actual permissions are determined by the bind account, ACLs, and LDAP server policies.** Acquiring a read-only context does not automatically block write commands if the bind identity has write permission. Likewise, acquiring a read-write context does not automatically grant write permission to a read-only account.

This lesson belongs to the **ContextSource Configuration** chapter of the **Spring LDAP** module. It connects context acquisition with DNs, schemas, search filters, LdapTemplate, LdapClient, ODM, authentication, TLS, pooling, error handling, and safe directory access testing.

After this lesson, you should understand:

- When Spring LDAP requests a context for reading or for writing.
- Why you must distinguish **API intent** from **account permissions on the server**.
- How to configure one or multiple LdapContextSource beans.
- How to use LdapTemplate and when low-level DirContext is needed.
- How to test ACLs, TLS, pooling, and handle errors when modification operations fail.

## 2. What are ContextSource, DirContext, and LdapTemplate responsible for?

~~~text
                   Service / Repository
                            |
                        LdapTemplate
                       /            \
               search / lookup   bind / modify / rename
                     |                  |
              read-only context   read-write context
                      \                /
                        ContextSource
                             |
                       LdapContextSource
                             |
                         JNDI LDAP
                             |
                      LDAP server + ACL
~~~

This is a diagram of **context usage intent**. It does not assert that the two branches always open two separate physical network connections or use two different bind DNs.

| Component | Responsibility | What does it NOT guarantee? |
| --- | --- | --- |
| **ContextSource** | Provides directory contexts on request | Does not create server ACL policies |
| **LdapContextSource** | JNDI-based ContextSource implementation; configures URL, base DN, credentials | Does not prove the server is reachable just from creating the bean |
| **DirContext** | Provides JNDI APIs for reading/modifying the directory | Is not a separate read-only or write-only Java type |
| **LdapTemplate** | Coordinates operations, acquires contexts, maps results, manages resources | Does not bypass ACLs, schemas, or LDAP policies |
| **LdapClient/ODM** | Provides fluent API / entry mapping where version supports it | Does not change read/write permission semantics |

ContextSource offers these commonly used methods:

~~~java
DirContext readContext = contextSource.getReadOnlyContext();
DirContext writeContext = contextSource.getReadWriteContext();
DirContext userContext = contextSource.getContext(principal, credentials);
~~~

The last method takes a **caller-supplied identity and secret**, which may be needed when authenticating or acting under a specific identity. It does not mean changing the default credentials of the ContextSource bean.

When using **LdapTemplate** for methods such as search, lookup, bind, modifyAttributes, rename, or unbind, the template is normally responsible for acquiring and releasing the operation's context. When calling ContextSource directly, **the developer must close DirContext** after use, even when an error occurs.

## 3. Example of read and write permissions on an LDAP tree

Suppose a test directory has the tree:

~~~text
dc=example,dc=org
|-- ou=people
|   |-- uid=alice
|   |-- uid=bob
|   +-- ou=engineering
|       +-- uid=carol
|-- ou=groups
|   +-- cn=developers
+-- ou=system
    |-- cn=directory-reader
    +-- cn=directory-editor
~~~

The administrator defines:

- The **directory-reader** account can read required attributes of entries in ou=people, but has no modification rights.
- The **directory-editor** account can read and modify certain attributes for test entries in ou=people, such as mail; it may not arbitrarily alter the schema or other OUs.

This is only an **illustrative permission model**, not an ACL automatically created by Spring LDAP.

### 3.1. Permission matrix to remember

| Requested context | Bind identity | Read entry | Write entry |
| --- | --- | --- | --- |
| getReadOnlyContext() | read-only reader | Yes, if ACL allows | Denied by LDAP |
| getReadWriteContext() | read-only reader | Yes, if ACL allows | **Still denied by LDAP** |
| getReadOnlyContext() | write-enabled editor | Yes, if ACL allows | **Not automatically blocked by API name alone** |
| getReadWriteContext() | write-enabled editor | Yes, if ACL allows | Yes, within ACL/schema limits |

In a typical LdapContextSource configuration, both context types **may use the same configured bind identity**. Some configurations or deployments may use an anonymous context for read operations, such as the anonymous-read-only option in supported versions. When using anonymous access, verify whether the LDAP server permits anonymous reads rather than assuming all data will be returned.

getReadOnlyContext() is a **usage-intent convention**; if you need to ensure read features cannot write, use a **true read-only account** and **server-enforced ACLs**.

### 3.2. A successful search does not guarantee a successful modify

An account may be permitted to search for the user with uid=alice, yet not permitted to modify mail, userPassword, or groups. Beyond ACLs, the LDAP server also checks whether the DN exists, whether attributes conform to the schema, whether objectClasses match, and whether the operation is allowed in that OU. Therefore, a failed modification should not automatically be interpreted as “ContextSource created the wrong context type”.

## 4. Configuring one LdapContextSource and LdapTemplate

The following example uses a service account on a test LDAP server, with LDAPS URL, base DN, and password supplied from external configuration:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

~~~yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

In this example:

1. **URL** ldaps://ldap.example.org:636 is the connection endpoint and protocol.
2. **Base DN** dc=example,dc=org is the root for resolving the template's relative DNs.
3. **Bind DN** is the connection identity, not the base DN; it may reside under ou=system.
4. **Bind password** is a secret; store it in a secret manager or managed environment, never hardcoded in code or committed to Git.

The app.ldap.* properties are custom-defined properties. If using Spring Boot auto-configuration, there are different LDAP properties such as spring.ldap.urls, spring.ldap.base, spring.ldap.username, and spring.ldap.password; choose a consistent approach to avoid accidentally creating duplicate beans.

### 4.1. Reading with LdapTemplate

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonReader {
    private final LdapTemplate template;

    public PersonReader(LdapTemplate template) {
        this.template = template;
    }

    public List<String> findNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("uid").is(uid);

        return template.search(q, (AttributesMapper<String>) attrs -> {
            if (attrs.get("cn") == null) {
                return "";
            }
            return String.valueOf(attrs.get("cn").get());
        });
    }
}
~~~

With ContextSource base dc=example,dc=org, the relative query base ou=people means starting at ou=people,dc=example,dc=org. SUBTREE scope searches the base entry and all descendants; the uid condition filters matching entries. The query builder escapes **filter values** instead of concatenating untrusted input strings.

LdapTemplate acquires the appropriate read context via ContextSource and closes resources after the operation. When no entry matches, search typically returns an empty list; when bind, ACLs, TLS, or base DN fail, the application may receive an exception rather than an empty result.

### 4.2. Modifying attributes with LdapTemplate

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonWriter {
    private final LdapTemplate template;

    public PersonWriter(LdapTemplate template) {
        this.template = template;
    }

    public void updateMail(String uid, String newMail) {
        if (uid == null || uid.isBlank() ||
                newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException("Missing required value");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem[] changes = {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("mail", newMail)
            )
        };

        template.modifyAttributes(dn, changes);
    }
}
~~~

**REPLACE_ATTRIBUTE** replaces the mail value set with the requested value; for a multi-valued attribute, this approach can replace other existing values as well. LdapNameBuilder handles DN escaping, but does not determine which usernames are valid or whether the user has permission to modify the entry.

If the account configured in ContextSource only has read permission, this modifyAttributes call **is still rejected by the LDAP server**, even though the Java code uses a write API. Schema violations can also be rejected even when using a valid editor account.

## 5. Using DirContext directly: reading/writing and closing resources

When low-level JNDI is required, you can acquire a context matching the operation's intent. The following example is **read-only** to illustrate requesting both context types without requiring real data modifications.

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public class DirectDirectoryCheck {
    private final ContextSource contextSource;

    public DirectDirectoryCheck(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean hasCn(String relativeDn) throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            return context.getAttributes(relativeDn, new String[] {"cn"})
                    .get("cn") != null;
        } finally {
            context.close();
        }
    }

    public boolean hasMailWithWriteContext(String relativeDn)
            throws NamingException {
        DirContext context = contextSource.getReadWriteContext();
        try {
            // The requested context type does not force the operation to be a write.
            return context.getAttributes(relativeDn, new String[] {"mail"})
                    .get("mail") != null;
        } finally {
            context.close();
        }
    }
}
~~~

Relative DNs here, such as uid=alice,ou=people, are resolved against the base configured on LdapContextSource.

**Resource management principles:**

- Always close a directly acquired DirContext in a finally block; never share a context across requests/threads without an explicit contract.
- When direct searches create a NamingEnumeration, close the enumeration too, even on empty results or errors.
- If the context is pool-provided, close() is usually the step that returns the resource to the pool; **do not omit close()** hoping for automatic reuse.
- When using LdapTemplate and template-managed callbacks, do not manually close the context owned by the framework during callback execution.
- Prefer template/client for common operations to reduce resource leak risks and JNDI boilerplate.

## 6. Separating reader and writer using two service accounts

In real systems, separating read and write responsibilities using **two bind accounts with independent ACLs** is a clear least-privilege model:

~~~text
                Spring application
                  /           \
             ReadRepository   WriteService
                   |              |
            readerTemplate   writerTemplate
                   |              |
             readerSource     writerSource
                   |              |
             LDAP reader      LDAP editor
                    \           /
                       LDAP ACL
~~~

The same URL and base DN can be used for both, with different credentials. If separate read and write endpoints are needed, confirm replication, permissions, and read-after-write characteristics of the infrastructure.

### 6.1. Example configuring two ContextSources

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class SplitDirectoryConfig {
    private LdapContextSource create(
            String url, String base, String dn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(dn);
        source.setPassword(password);
        return source;
    }

    @Bean("readerSource")
    public LdapContextSource readerSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.reader.dn}") String dn,
            @Value("${app.ldap.reader.password}") String password) {
        return create(url, base, dn, password);
    }

    @Bean("writerSource")
    public LdapContextSource writerSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.writer.dn}") String dn,
            @Value("${app.ldap.writer.password}") String password) {
        return create(url, base, dn, password);
    }

    @Bean("readerTemplate")
    public LdapTemplate readerTemplate(
            @Qualifier("readerSource") LdapContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("writerTemplate")
    public LdapTemplate writerTemplate(
            @Qualifier("writerSource") LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

~~~yaml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    reader:
      dn: ${LDAP_READER_DN}
      password: ${LDAP_READER_PASSWORD}
    writer:
      dn: ${LDAP_WRITER_DN}
      password: ${LDAP_WRITER_PASSWORD}
~~~

When there are two beans of the same type in the Spring container, ensure the right bean is injected into the right service:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryAccountService {
    private final LdapTemplate reader;
    private final LdapTemplate writer;

    public DirectoryAccountService(
            @Qualifier("readerTemplate") LdapTemplate reader,
            @Qualifier("writerTemplate") LdapTemplate writer) {
        this.reader = reader;
        this.writer = writer;
    }

    // Read methods call reader.search()/reader.lookup().
    // Update methods call writer.modifyAttributes(),
    // writer.bind(), writer.rename() or writer.unbind().
}
~~~

The illustrated beans only establish connections; ACLs must still be configured on the server side. If a developer accidentally calls reader.modifyAttributes(...), the read-only permission of the **reader account** acts as the server-side safeguard. Using multiple templates also requires checking auto-configured beans if the project uses a Spring Boot LDAP starter, to avoid injecting the wrong bean or creating unclear beans.

### 6.2. Why check both writable scope and writable attributes?

An editor account should not have permission to edit every entry. If business logic only updates mail in ou=people, ACLs should restrict strictly to that branch and that attribute; never grant permission to delete users, change objectClass, or edit schemas just to simplify code. Base DN scope in the client organizes queries, but **does not replace server-side ACLs**.


## 7. User authentication differs from service accounts

ContextSource can supply a context for a specified identity via getContext(principal, credentials). A common case is authenticating logging-in users by binding under their DN. Typical workflow:

1. Use a service account with search permissions to locate the user's DN under an appropriate base.
2. Verify the password entered by the user using a bind operation or Spring LDAP's authenticate API over a secure TLS connection.
3. Grant a login session only after authentication succeeds; distinguish a wrong password from network errors, TLS errors, or LDAP server unavailability.
4. Never retain, log, cache, or share user passwords across requests.

Spring LDAP example in a version supporting the corresponding authenticate signature:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Assuming ldapTemplate, username, and suppliedPassword are available.
boolean valid = ldapTemplate.authenticate(
        query().base("ou=people").where("uid").is(username),
        suppliedPassword
);
~~~

Finding the user with the service account **does not prove the user's password is correct**. If multiple entries match the same UID or the account is locked, the application must handle it per authentication policy rather than picking an entry arbitrarily.

**Never share a context bound as user A for requests from user B.** This is even more critical when the application uses pooling or multithreading; identity boundaries matter far more than whether a context is called read-only or read-write.

## 8. TLS, pooling, and access limits

### 8.1. Read-only does not mean TLS is unnecessary

LDAP searches can still expose personal information such as names, emails, groups, and DNs. In particular, simple bind operations transmit credentials if the transport is unprotected.

- **LDAPS** (e.g., ldaps://ldap.example.org:636) establishes TLS from the start; the client must verify the certificate chain and hostname.
- **LDAP with StartTLS** begins on ldap:// and upgrades to TLS before sending passwords or sensitive data. Configuring ldap:// alone **does not automatically enable StartTLS**.
- Never downgrade to unencrypted LDAP or skip certificate verification just to avoid connection errors.
- Both reader and writer accounts require secret protection, timeouts, and safe logging.

### 8.2. ContextSource is not necessarily a single socket

ContextSource provides DirContext instances. Depending on configuration and provider, operations may create new contexts or reuse connections via pooling. Pooling does not automatically:

- Grant write permissions to a read-only identity.
- Fix overly broad filters, missing indexes, or wrong base DNs.
- Guarantee every connection is still alive when borrowed again.
- Protect against identity leaks when reusing contexts across multiple users.
- Guarantee compatibility with all StartTLS usage patterns.

When choosing Spring LDAP pooling or JNDI provider pooling, verify exact configuration for your library version, especially with StartTLS and bind modes. Never enable multiple pooling layers simultaneously without understanding each layer's resource lifecycle.

**Properly closing contexts remains mandatory.** If a wrapper borrows a context from a pool, close() may return the resource to the pool; without a pool, it may close the physical connection. Never hold contexts open long-term expecting it to make the system faster.

### 8.3. Search limits and timeouts

A reader context can perform a subtree search across millions of entries. Thus, read-only restrictions on **write operations** do not restrict **query cost**.

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(200L);
controls.setTimeLimit(5000); // milliseconds
controls.setReturningAttributes(new String[] {"uid", "cn"});
~~~

The numbers 200 results and 5,000 ms are illustrative only. LDAP server size/time limits may be stricter; when exceeded, the client may receive an error instead of the complete result set. For large datasets, choose narrow bases, properly indexed filters, and paging if supported by the server.

Beyond search time limits, you may also need JNDI LDAP provider connect timeouts and read timeouts. Do not treat a timeout as “user not found”; it is an infrastructure or operational error that must be categorized separately.

## 9. Error handling when reading or updating

| Situation | Common symptom | How to handle |
| --- | --- | --- |
| Valid filter matches no entries | Search returns empty list | Check base, scope, and filter if result is unexpected |
| Target/base DN does not exist | LDAP result 32 / noSuchObject | Cross-check full DN and relative DN |
| Reader denied modifying entry | LDAP result 50 / insufficientAccessRights or equivalent protective response | Check ACLs, bind DN, and injected template |
| Writer writes invalid schema | LDAP result 65 / objectClassViolation | Check objectClass, MUST/MAY attributes, and syntax |
| Creating entry with duplicate DN | LDAP result 68 / entryAlreadyExists | Return conflict error; do not overwrite |
| Invalid authentication credentials | Bind/invalid credentials error | Separate from service-unavailable errors; avoid exposing internal info |
| TLS or connection broken | Handshake failure, connection failure, timeout | Fix truststore, certificates, hostname, endpoint, or network |
| Results truncated | Size/time limit, incomplete paging | Do not treat partial list as complete result set |

The LDAP codes in the table reflect common scenarios; detailed messages may vary by server. Spring LDAP maps many JNDI exceptions into framework exceptions, yet placing a catch-all that returns an empty list for both connection errors and ACL errors hides incidents.

When logging, record only necessary details such as operation type, result code when available, reader/writer bean name, correlation ID, and DNs stripped of sensitive data. **Never log passwords, full user records, or uncontrolled diagnostic messages into public APIs.**

### 9.1. Re-reading state after a write failure

If a modify operation was sent and the connection dropped before receiving the response, you cannot be certain the server did not apply the change. Before retrying a create, modify, rename, or delete command, re-read the relevant DN/attributes using an appropriately authorized account. An LDAP call does not automatically participate in a distributed transaction spanning databases, caches, and other services.

## 10. Testing read-only and read-write against an LDAP server

Do not only mock ContextSource: **mocks cannot verify server-side ACLs**. Use a dedicated test directory, verified certificates, synthetic data, and two accounts provisioned per the lesson's policy.

### 10.1. Testing reads with the reader account

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "uid=training-01,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn mail
~~~

The -W flag prompts for the password, keeping secrets out of shell history. Results depend on ACLs and entry existence. If no data is returned, check filter, DN, and permissions.

### 10.2. Testing updates with the editor account

On a **test entry** under your control, you can prepare an LDIF change:

~~~ldif
dn: uid=training-01,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: training-01-updated@example.org
~~~

Save the above as update-test-mail.ldif in your practice environment and run:

~~~bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-editor,ou=system,dc=example,dc=org" -W \
  -f update-test-mail.ldif
~~~

After the editor updates successfully, perform a denial test using the **reader identity** on the test entry, never on real accounts. Observe the server blocking the modification per expected ACLs, then re-read the entry to prove no unauthorized change occurred.

Never elevate the reader account's privileges, modify production ACLs, or use real data to force a test to “pass”.

### 10.3. Spring LDAP integration matrix

| Test case | Context used | Expected result |
| --- | --- | --- |
| Search existing UID | readerTemplate | Reads authorized attributes |
| Search nonexistent UID | readerTemplate | Empty list if search succeeds |
| Reader attempts to modify mail | readerTemplate | Server denies; entry unchanged |
| Writer modifies mail in test OU | writerTemplate | Succeeds when ACL/schema match |
| Writer modifies outside permitted OU | writerTemplate | Server denies |
| Reader/writer uses wrong bind password | Corresponding ContextSource | Authentication error |
| Wrong truststore or TLS hostname mismatch | Both | Connection securely rejected |
| Wrong base DN | Both | DN error or result reflecting server policy |
| Acquire context directly and close | Both | Resource released/returned to pool per lifecycle |

Do not rely on entry return ordering. Tests should create and clean up dedicated data per case to avoid race conditions when running in parallel.

## 11. Guided hands-on exercise

**Scenario:** a Spring LDAP application needs to search users across all of ou=people, but may only modify the mail attribute of test accounts.

1. Determine the base DN, server URL, search scope, and filter for the user search feature.
2. Configure LdapContextSource with the reader bind DN; run LdapTemplate.search(...) to confirm read permissions.
3. Using that same ContextSource, request getReadWriteContext() and explain why permissions on the LDAP server still do not increase.
4. Configure writerSource and writerTemplate with the editor account. Use @Qualifier to inject the right template into the modification service.
5. Create a schema-compliant training-01 entry in the test OU using an authorized account. Search with reader and modify mail with writer.
6. Test reader attempting to change mail, writer attempting to modify out of scope, and record error types; verify entry state after each case.
7. Stop or disrupt the test LDAP server to observe timeouts. Distinguish connection errors from non-matching search results.
8. Check certificates, truststore, secret logging, and lifecycle under concurrent calls; if pooling is used, verify context return.
9. Write a short report describing how server-side ACLs enforce least privilege and why read-only/read-write method names are insufficient to replace ACLs.

### Self-check questions

1. Why is getReadOnlyContext() not a guarantee blocking write operations on the server?
2. If getReadWriteContext() uses a read-only account, can modifyAttributes succeed?
3. How does LdapTemplate acquire contexts differently for search vs. modification operations?
4. Why do two ContextSource beans with different credentials require clear qualifiers?
5. When must you call close() manually, and does pooling change that rule?
6. Why is a valid empty result different from a bind, ACL, or TLS error?
7. After a write timeout, why must you re-read the entry before retrying?
8. When authenticating with user passwords, can a context bound as another user be reused?

## 12. Summary

**ContextSource.getReadOnlyContext()** and **ContextSource.getReadWriteContext()** express **intended usage of a directory context**, without themselves establishing read/write permissions on the server. Actual permissions belong to the **bind identity, ACLs, schemas, and LDAP server policies**. Spring LDAP lets you operate with LdapTemplate or LdapClient to reduce JNDI boilerplate and manage resources; when using DirContext directly, close the context after use. If an application has both lookup and update features, separating reader/writer credentials with clear beans helps enforce least privilege. Finally, verified TLS, timeouts, context-appropriate pooling, error diagnostics, and testing against a test directory form the foundation for safely reading and modifying LDAP.
