# Distinguishing Read-Only Contexts from Read-Write Contexts in Spring LDAP

When a Java application looks up employee details from LDAP, it needs to **read** entries. When an administrative service updates an email or adds a member to a group, it needs to **write** to the directory. Both kinds of operations go through LDAP, yet they have **different intents, permission requirements, and risks**.

In the Spring LDAP architecture, the `ContextSource` interface exposes two explicit methods: `getReadOnlyContext()` and `getReadWriteContext()`. `LdapTemplate` leverages this distinction to execute searches/lookups and operations that modify the directory. However, the names "read-only" and "read-write" can be misleading: **they are primarily a way for Spring to request an LDAP context intended for reading or writing, not a mechanism that automatically grants or denies permissions on the server**.

This lesson belongs to the **Spring Architecture** chapter in the `SPRING_DATA_LDAP` module. We will explore contexts in the Spring LDAP foundation, how they serve repositories/`LdapTemplate`, and their relationship with bind accounts, ACLs, DNs, schemas, TLS, and directory testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain `ContextSource`, `DirContext`, `LdapContextSource`, `LdapTemplate`, and the role of each component in Spring Data LDAP.
- Distinguish the meaning of `getReadOnlyContext()` and `getReadWriteContext()` without confusing them with permissions enforced by the LDAP server.
- Know when read and write contexts use the **same bind identity**, and when to configure **two accounts with different ACLs**.
- Recognize how `LdapTemplate.search/lookup` uses the read path and `bind/modifyAttributes/unbind` uses the write path.
- Analyze the `anonymousReadOnly` option, its security implications, and the risk of incomplete results caused by anonymous ACLs.
- Design a safe Spring Boot configuration, avoiding confusion between read-only contexts, read-only replicas, and read-only transactions.
- Write integration tests for actual read/write permissions against LDAP data using separate accounts.

## 2. Architectural Overview: From Repository to LDAP Server

Consider a directory service with an API to look up people by `uid` and an admin API to change email addresses. Illustrative LDAP tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    └── cn=developers
```

Lan's entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Layer diagram:

```mermaid
flowchart TD
    A["Controller / Application Service"] --> B["Spring Data LDAP Repository"]
    A --> C["Spring LDAP LdapTemplate"]
    B --> D["Spring LDAP and LDAP ODM"]
    D --> E["ContextSource"]
    C --> E
    E --> F["DirContext for reading"]
    E --> G["DirContext for writing"]
    F --> H[("LDAP directory")]
    G --> H
```

| Component | Responsibility | Does it decide server-side read/write permissions? |
|---|---|---|
| `LdapRepository<T>` | Queries and CRUD on LDAP-mapped entities. | No; must use a connection and is subject to directory ACLs. |
| `LdapTemplate` | Provides search, lookup, bind, unbind, modify, and rename APIs. | No; chooses the appropriate operation path. |
| `ContextSource` | Provides an LDAP `DirContext` for read/write needs or a specific authentication identity. | Does not enforce directory ACLs itself. |
| `DirContext` | Represents an LDAP directory context via JNDI and executes requests. | The server evaluates permissions of the bound identity. |
| LDAP server | Stores entries, DNs, objectClasses, schemas; evaluates filters and checks ACLs. | **Yes**: it is where authentication and final authorization occur. |

`ContextSource` is a **context factory/source manager**, not an LDAP entry itself. `DirContext` (JNDI) is the object used to communicate with the directory. A context is not synonymous with a transaction; underlying connections may be created or reused depending on pooling and configuration.

## 3. ContextSource API: Three Ways to Acquire a Context

The `org.springframework.ldap.core.ContextSource` interface declares three key methods:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

DirContext reader = contextSource.getReadOnlyContext();
DirContext writer = contextSource.getReadWriteContext();
DirContext userContext =
    contextSource.getContext(userPrincipal, userPassword);
```

### 3.1. `getReadOnlyContext()`

By API contract, returns a `DirContext` usable for **read-only operations**. Typical examples:

- `search` to find entries by base, scope, and LDAP filter.
- `lookup` to read attributes of a DN.
- Listing immediate child entries, inspecting a readable attribute.

Depending on the `ContextSource` implementation, a read context may use an **authenticated service account** or an **anonymous identity**. Do not assume "read-only" means an anonymous connection.

### 3.2. `getReadWriteContext()`

Returns a `DirContext` intended for **update operations** such as:

- `bind`: create a new entry in the directory.
- `modifyAttributes`: modify entry attributes.
- `unbind`: delete an entry.
- `rename` or move a DN as supported by the server.

Acquiring this context **does not prove** the bound account has write permissions. If the bind identity is only granted read permissions, the server may still reject `modify` with `insufficientAccessRights`.

### 3.3. `getContext(principal, credentials)`

The third method creates a context with a **specific principal and credentials**; it is commonly used to verify LDAP authentication. It is not a way to "elevate" the privileges of `getReadOnlyContext()` or `getReadWriteContext()`.

For example, logging in with a user's DN is a separate concern from the application looking up the directory with a service account. Successful authentication does not mean the user has permission to edit arbitrary entries. The `getContext(principal, credentials)` API also has specific rules around pooling; follow Spring LDAP's guidance for authentication flows.

## 4. Read-Only Is an Intended Usage, Not an ACL

This is the most important distinction in this lesson.

According to `AbstractContextSource`, **by default both read-only and read-write contexts are authenticated contexts** using the configured bind identity of the `ContextSource`. If a single `LdapContextSource` has:

```text
userDn = uid=svc-directory,ou=service-accounts,dc=example,dc=org
password = ...
```

then `getReadOnlyContext()` and `getReadWriteContext()` **typically carry that same LDAP identity**. The difference is primarily the intent requested by the client/framework, not automatically two distinct sets of permissions.

Why have two APIs? Because the library and connection management layer can optimize how contexts are created or borrowed for different needs, while making intent boundaries clear in code. However:

- **Do not infer that Java automatically blocks write methods** on an object returned from `getReadOnlyContext()`.
- **Do not infer that `getReadWriteContext()` grants write permissions** if the bind account lacks the corresponding ACL.
- **Do not rely on the variable name `readOnly` to protect data**. When read-only enforcement is required, configure and test **LDAP ACLs**, or use an identity that only has read permissions.

Examples:

| Bind identity / server-side ACL | `getReadOnlyContext()` | `getReadWriteContext()` |
|---|---|---|
| Read-only service account | Can search permitted entries; lacks write privileges | Returns a context, but modify will likely be rejected |
| Service account allowed to edit `mail` under `ou=people` | Can search what the ACL allows | Can modify permitted `mail` attributes, not arbitrary attributes by default |
| Anonymous account (if server allows public search) | Can read public data | Has no write permission, unless server ACLs are misconfigured or intentionally permissive |
| Account denied bind | Cannot create a valid authenticated context | Cannot create a valid authenticated context |

Differences also depend on how the server applies ACLs by **DN, objectClass, attribute, operation type, and identity**. For instance, an account might have permission to read `uid` and `cn` but not `mail`; a query might omit `mail` even though the connection and LDAP search succeed.

## 5. LdapContextSource and Default Configuration

`LdapContextSource` is a common `ContextSource` implementation in Spring LDAP, extending `AbstractContextSource`. It holds connection details such as:

- Directory URL/hostname/port.
- Base DN for relative operations.
- Principal/bind DN and credentials.
- Authentication strategy and JNDI environment properties.
- Anonymous read-only option and related settings.

Example Spring Boot configuration with a single service account used for both paths:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

**Note:** `spring.ldap.base` is the DN suffix that `ContextSource` uses as the root for operations. With that base, `search("ou=people", …)` targets `ou=people,dc=example,dc=org`; do not manually append `dc=example,dc=org` again to every search base.

In diagram form, a single context source can supply both read and write contexts:

```mermaid
flowchart TD
    S["Single LdapContextSource<br/>bind: svc-directory"] --> R["getReadOnlyContext()"]
    S --> W["getReadWriteContext()"]
    R --> RS["Search / lookup"]
    W --> M["Modify / bind / delete"]
    RS --> ACL["LDAP server: checks svc-directory ACL"]
    M --> ACL
```

If the account is granted read permissions but not write permissions, **this same bean can still return contexts for both methods**, yet write requests will be rejected by the server. This is an effective server-level safeguard, provided ACLs are properly managed and tested.

## 6. How Does LdapTemplate Choose Between Read and Write Paths?

`LdapTemplate` encapsulates acquiring a context, executing JNDI operations, translating exceptions, and closing/returning the context afterward. It provides:

```java
<T> T executeReadOnly(ContextExecutor<T> callback);

<T> T executeReadWrite(ContextExecutor<T> callback);
```

These two methods show a clear boundary: read callbacks use `ContextSource.getReadOnlyContext()`; write callbacks use `ContextSource.getReadWriteContext()`.

`LdapTemplate` provides higher-level APIs so you do not have to manage `DirContext` directly:

| Commonly used API | Purpose | Context group |
|---|---|---|
| `search(...)` | Find entries by base/filter/scope | Read |
| `lookup(...)` | Read an entry by DN | Read |
| `list(...)` / `listBindings(...)` | List entries | Read |
| `find(...)` | Find and map ODM entities | Read |
| `bind(...)` / `create(...)` | Create entries | Write |
| `modifyAttributes(...)` / `update(...)` | Modify attributes or entities | Write |
| `unbind(...)` / `delete(...)` | Delete entries | Write |
| `rename(...)` | Rename or move a DN per server rules | Write |

This grouping reflects the **nature of `LdapTemplate` operations**; specialized exceptions, wrappers, pooling, and transaction proxies may alter context usage in specific scenarios.

### 6.1. Reading data with search

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonSearchService {

    private final LdapTemplate template;

    public PersonSearchService(LdapTemplate template) {
        this.template = template;
    }

    public List<String> findNames(String uid) {
        return template.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                attributes.get("cn").get().toString()
        );
    }
}
```

This is a read operation. The query builder separates the fixed `uid` attribute name from the input `uid` value, avoiding manual filter concatenation that easily leads to LDAP injection. The result is a list of found names without modifying the directory.

Filters, scopes, and mappings must still be accurate; having read permission does not guarantee a query will return results. If `cn` does not exist or is hidden by ACLs, the mapper above must be adapted to handle missing attributes.

### 6.2. Writing data with modifyAttributes

Suppose only the administration department is allowed to update `mail` for employee Lan:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public class PersonAdminWriter {

    private final LdapTemplate template;

    public PersonAdminWriter(LdapTemplate template) {
        this.template = template;
    }

    public void changeEmail(Name personDn, String newMail) {
        ModificationItem modification =
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", newMail)
            );

        template.modifyAttributes(
            personDn,
            new ModificationItem[] { modification }
        );
    }
}
```

If `ContextSource` sets base `dc=example,dc=org`, the `personDn` parameter in the example is typically the relative DN `uid=lan,ou=people`.

Notable distinctions:

- Calling `modifyAttributes` is a write operation and requires an appropriate context.
- The server enforces ACLs on the `mail` attribute for the actual bind identity.
- Without write permissions, "intentionally calling a write API" cannot bypass ACLs.
- The `REPLACE_ATTRIBUTE` operation replaces the value of `mail`. For a multi-valued attribute like `member`, consider `ADD_ATTRIBUTE` or `REMOVE_ATTRIBUTE` so you do not overwrite the entire list when only modifying part of it.

### 6.3. When are executeReadOnly / executeReadWrite needed?

Only use `executeReadOnly(...)` or `executeReadWrite(...)` callbacks when `LdapTemplate`'s higher-level methods cannot express your requirement, such as executing multiple low-level JNDI commands on a single context:

```java
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;

Attributes attributes = ldapTemplate.executeReadOnly(
    ctx -> ctx.getAttributes("uid=lan,ou=people")
);
```

This example lets `LdapTemplate` acquire and release the context. Never call `ctx.close()` inside the callback when the template owns the context lifecycle.

If you acquire a context directly from `ContextSource`, you are responsible for releasing it after use and handling JNDI checked exceptions:

```java
import javax.naming.directory.DirContext;

DirContext context = null;
try {
    context = contextSource.getReadOnlyContext();
    // Permitted read operations.
} finally {
    if (context != null) {
        context.close();
    }
}
```

This is a conceptual resource-management example; in real code, `close()` and context acquisition can throw `javax.naming.NamingException`, so the method must declare `throws` or handle it appropriately. **Prefer `LdapTemplate`** to avoid manual lifecycle management and missing exception translation.

## 7. Anonymous Read-Only: When Can It Be Used?

`AbstractContextSource` provides the `setAnonymousReadOnly(true)` option. According to the Spring LDAP documentation, **`anonymousReadOnly=false` by default**; both read and write contexts use the configured identity. When this option is enabled, `getReadOnlyContext()` may be created with an **anonymous** environment, while `getReadWriteContext()` continues to use the configured authenticated account.

Example when manually configuring `LdapContextSource`:

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setUserDn(
    "uid=svc-directory,ou=service-accounts,dc=example,dc=org"
);
source.setPassword(writerPassword);
source.setAnonymousReadOnly(true);
```

This snippet illustrates object configuration and is not a complete Spring Boot bean. Do not enable `anonymousReadOnly` merely hoping to optimize speed; you must know whether the server allows anonymous reads and what data is permitted to be exposed.

| Configuration | Read context | Write context |
|---|---|---|
| `anonymousReadOnly=false` (default) | Usually binds with the configured identity | Usually binds with the configured identity |
| `anonymousReadOnly=true` | Uses an anonymous environment for reading | Uses the configured authenticated identity |

Consequences to consider:

1. **Anonymous is not guaranteed to read the directory**: the directory may deny access or return only a subset of entries/attributes. An empty search **does not prove** a user does not exist.
2. **Sensitive data**: enabling anonymous read on a server without an appropriate policy can expose employee details, groups, and tree structure.
3. **The name "read-only" does not enforce ACLs**: the server itself decides what anonymous connections are allowed to do.
4. **Compensating transactions**: Spring LDAP documentation notes that `anonymous-read-only=true` is not supported simultaneously with compensating transaction support in the documented scenario, due to identity/context differences. Check your transaction architecture and specific version.

In enterprise business applications, it is usually safer and easier to audit using an **authenticated read-only service account** rather than allowing anonymous reads of internal data.

## 8. Strictly Separating Read Context and Write Context with Two Identities

When strong privilege separation is required, a practical architecture is:

- `svc-ldap-reader`: an account with ACLs allowing **read-only** access to designated entries/attributes.
- `svc-ldap-writer`: an account with permission to **modify only the necessary attributes and branches**, without granting full-tree administrative rights.

With Spring LDAP, the straightforward approach is to create **two `LdapContextSource` beans**, each with its own identity and password, and then create **two corresponding `LdapTemplate` beans**:

```mermaid
flowchart TD
    A["DirectoryQueryService"] --> RT["readLdapTemplate"]
    B["DirectoryAdminService"] --> WT["writeLdapTemplate"]
    RT --> RC["readContextSource<br/>bind: svc-ldap-reader"]
    WT --> WC["writeContextSource<br/>bind: svc-ldap-writer"]
    RC --> L[("Directory / ACL")]
    WC --> L
```

This configuration **deliberately separates identities at the LDAP layer**, rather than merely calling two different method names on the same `ContextSource`.

### 8.1. Example Spring configuration

The example expects separate properties for the two accounts:

```yaml
app:
  directory:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    reader-dn: uid=svc-ldap-reader,ou=service-accounts,dc=example,dc=org
    reader-password: ${LDAP_READER_PASSWORD}
    writer-dn: uid=svc-ldap-writer,ou=service-accounts,dc=example,dc=org
    writer-password: ${LDAP_WRITER_PASSWORD}
```

And the Java configuration:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryContextsConfig {

    @Bean("readerContextSource")
    LdapContextSource readerContextSource(
            @Value("${app.directory.url}") String url,
            @Value("${app.directory.base}") String base,
            @Value("${app.directory.reader-dn}") String dn,
            @Value("${app.directory.reader-password}") String password) {
        return newSource(url, base, dn, password);
    }

    @Bean("writerContextSource")
    LdapContextSource writerContextSource(
            @Value("${app.directory.url}") String url,
            @Value("${app.directory.base}") String base,
            @Value("${app.directory.writer-dn}") String dn,
            @Value("${app.directory.writer-password}") String password) {
        return newSource(url, base, dn, password);
    }

    @Bean("readerLdapTemplate")
    LdapTemplate readerLdapTemplate(
            @Qualifier("readerContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("writerLdapTemplate")
    LdapTemplate writerLdapTemplate(
            @Qualifier("writerContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    private static LdapContextSource newSource(
            String url, String base, String dn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(dn);
        source.setPassword(password);
        return source;
    }
}
```

In Spring, `LdapContextSource` `@Bean` instances have their initialization callbacks (such as `afterPropertiesSet`) invoked by the container after properties are injected. This example assumes the application includes Spring LDAP and the properties are supplied; never hardcode passwords.

**Important:** having two `ContextSource` beans may prevent Spring Boot/Spring Data LDAP auto-configuration from picking a single unique bean. If you also use `LdapRepository`, configure repository wiring to the intended source/templates or choose `@Primary` **deliberately**, and verify with integration tests. Do not assume all repositories automatically route through the reader context just because a bean is named "reader".

### 8.2. Injecting the right template per business operation

```java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryAccessService {

    private final LdapTemplate reader;
    private final LdapTemplate writer;

    public DirectoryAccessService(
            @Qualifier("readerLdapTemplate") LdapTemplate reader,
            @Qualifier("writerLdapTemplate") LdapTemplate writer) {
        this.reader = reader;
        this.writer = writer;
    }

    public List<String> readEmployeeNames(String uid) {
        return reader.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }

    public void updateEmail(Name employeeRelativeDn, String email) {
        ModificationItem item = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", email)
        );

        writer.modifyAttributes(
            employeeRelativeDn, new ModificationItem[] {item}
        );
    }
}
```

This code demonstrates **intentional path separation**; in a real API, you also need input validation, caller authorization, allowed-DN checks, email rules, audit logging, and error handling. Directory changes are only robustly protected when `svc-ldap-reader`'s ACL genuinely **forbids writes** and the writer account only holds the necessary permissions.

### 8.3. Why not use one "admin" account for everything?

An LDAP account with broad permissions used even for routine searches increases the blast radius if the application is compromised. A reader/writer account pair following the principle of least privilege limits impact and makes auditing changes easier.

| Option | Advantages | Risks / notes |
|---|---|---|
| One context source, one read-only account | Simple; all write operations are rejected by the server | Cannot implement write business logic with that account |
| One context source, one write-capable account | Compact configuration and supports CRUD | Every code path sharing that identity can access write permissions |
| Two context sources with separate reader/writer | Clearer permission separation and auditing | More complex beans, secrets, pools, and repository wiring |
| Anonymous read-only + bind account for writes | Useful for public directories supporting anonymous access | May not read sufficient data; anonymous security must be assessed |

## 9. A Read-Only Context Is Not a Read-Only Replica

Three concepts that are easily conflated must be kept distinct:

**1. Spring read-only context.** A path to obtain a `DirContext` from `ContextSource` for read operations, not necessarily backed by a separate account.

**2. Read-only LDAP account.** An identity whose server ACL permits reads and denies writes. This is a security authorization mechanism.

**3. Read-only LDAP replica/server.** A server or node that only accepts read queries, typically replicating data from a writer. A read-only context **does not automatically route traffic** to a replica, and a read-write context **does not automatically discover the leader**.

Example topology:

```mermaid
flowchart LR
    Q["Search API"] --> R["Read replica"]
    W["Admin write API"] --> P["Writable LDAP server"]
    P -. "Replication (with lag)" .-> R
```

If an architecture genuinely needs server-level read/write routing, you must configure URLs, endpoint selection, referrals, failover mechanisms, and separate `ContextSource` beans. Read-after-write on a replica may see stale data due to replication lag. A successful write to the writable server does not mean all replicas are immediately synchronized.

An `LdapContextSource` with multiple URLs can support fallback connection scenarios, but you should not assume it automatically selects replicas by operation type without verifying the implementation, URL order, and topology.

## 10. A Read-Only Context Is Not a readOnly Transaction

Spring also has the `@Transactional(readOnly = true)` concept. This is a hint/attribute at the transaction framework layer, not an LDAP command that enforces read-only ACLs.

With Spring LDAP:

- `ContextSource.getReadOnlyContext()` expresses the desired context type.
- `@Transactional(readOnly=true)` **does not automatically create a read-only LDAP account**, does not prevent code from calling write methods, and does not automatically switch read/write identity configuration.
- Standard LDAP Modify operations are atomic within **a single request on a single entry**, which does not mean multiple LDAP operations inside a Java method form an ACID transaction like JPA.
- Spring LDAP has its own *compensating transactions* mechanisms with specific limitations; understand and test them thoroughly before adopting. They do not turn LDAP into a database with general-purpose rollback.

**Common mistake:** annotating a service with `@Transactional(readOnly=true)` and believing the bind account cannot modify the directory. If the account's ACL still permits writes, rely on actual server security rules instead of this annotation.

## 11. Security: TLS, Bind Identity, and Permissions Are Three Separate Layers

Both read and write paths need connection and identity protection:

1. **TLS:** use LDAPS or StartTLS with a properly configured truststore, verifying certificate chains and hostnames; never allow simple bind to transmit passwords over an unprotected connection.
2. **Authentication:** LDAP bind establishes the principal recorded by the server (reader, writer, or user).
3. **Authorization (ACL):** the directory determines which attributes and entries the principal may read, modify, or delete.
4. **Application authorization:** the application API verifies that the caller is authorized to view profiles or change emails; the fact that the LDAP writer account has permission does not replace this step.
5. **Audit:** log who requested the action and which LDAP identity the system used, avoiding logging passwords or sensitive values.

Examples:

| Layer | If it fails | Typical signs |
|---|---|---|
| TCP/TLS | Cannot connect or untrusted certificate | `CommunicationException`, `SSLHandshakeException` in cause |
| LDAP bind | Wrong reader/writer password | `AuthenticationException` or LDAP code 49 |
| ACL | Reader attempts to write `mail` | `NoPermissionException` / LDAP 50, depending on server |
| DN/schema | Invalid DN, missing required attributes | `NameNotFoundException`, `SchemaViolationException` |
| Query/mapping | Filter mismatch or missing attribute | Empty search or mapping error; analyze carefully |

**Do not turn every empty search result into "employee does not exist."** A read-only or anonymous account might not be permitted to see the branch containing the entry. When ACL issues are suspected, verify with a test account that has appropriate permissions.

## 12. Context Lifecycle and Pooling Considerations

`ContextSource` is where contexts are created or supplied, while `LdapTemplate` manages operations. With `LdapTemplate`, prefer its high-level methods over opening/closing `DirContext` manually because the template:

- Acquires the appropriate context for the operation type.
- Executes callbacks/queries and translates `javax.naming.NamingException` into appropriate Spring LDAP exceptions.
- Closes or returns the context to the pool according to the configured mechanism.
- Reduces the risk of resource leaks and context-lifecycle confusion across threads.

When using connection pooling, some factory implementations may manage read and write contexts in separate pools or use wrappers that return the context to the pool when `close()` is called. However, **pooling does not grant extra permissions** and does not replace TLS/ACLs. Pooling configuration must be compatible with the authentication strategy and StartTLS.

Never share a raw JNDI `DirContext` across multiple threads unless the implementation's documentation/contract explicitly guarantees it. Instead, inject the configured `LdapTemplate` bean and let it acquire a context per operation. Connection pool coordination should be configured at the `ContextSource` layer, not by manually caching contexts inside services.

### 12.1. Option selection table

| Need | Suitable approach |
|---|---|
| A read-only directory lookup application | One `ContextSource` with a **read-only LDAP ACL**, one `LdapTemplate`/repository |
| A simple app doing both search and CRUD | One `ContextSource` with an appropriately scoped account; clear code paths |
| Strict separation between query and admin permissions | Two context sources and two separate LDAP bind identities |
| Directory genuinely exposes public data | Consider `anonymousReadOnly` after policy review and ACL testing |
| Separating read replicas from writable server | Configure connection routing according to topology, not just method selection on the same bean |
| Verifying user passwords | Dedicated authentication API (`getContext` or Spring Security LDAP), not using search as proof of login |

## 13. Integration Testing to Prove Read/Write Permissions

To test the true behavior, you need a **real LDAP server** (embedded or containerized) with schemas, fixtures, and ACLs designed for testing. Mocking `ContextSource` does not prove the server rejects a write operation.

### 13.1. LDIF fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Assume the test server has two principals:

- `svc-ldap-reader` is allowed to search and read `uid`, `cn`, `mail` under `ou=people`; no write permissions.
- `svc-ldap-writer` is allowed to read and change the `mail` attribute of test entries; no permission to modify schemas or write across the entire tree.

Note that LDIF is data; **ACLs are not created merely by loading these entries**. Permissions must be configured in the test directory according to the LDAP product in use. If only a full-privilege admin account exists, you **cannot** use it to prove permission separation.

### 13.2. Mandatory test cases

| Test case | Expected result | What it actually proves |
|---|---|---|
| Reader searches `uid=lan` | Reads `cn=Lan Nguyen` | Search and read permissions work |
| Reader attempts `modifyAttributes(mail)` | Server rejects due to ACL | The reader account genuinely lacks write permission |
| Writer updates `mail` on test entry | Operation succeeds | Writer context and account have required permissions |
| Reader reads back from the same node | Sees new `mail` per node consistency | Write took effect and reader is allowed to view it |
| Writer attempts to modify out-of-scope branch | Rejected | Writer permissions are properly bounded |
| Anonymous read with `anonymousReadOnly` enabled | Sees only data allowed by public ACL | Impact of anonymous identity |
| Wrong password configured for writer in test profile | Bind fails | Distinguishes authentication errors from ACL errors |
| Untrusted TLS certificate | Connection rejected | Client verifies the TLS endpoint |

Do not run write tests or bad-credential tests against a production directory; use isolated accounts/branches and clean up test data. If the directory uses asynchronous replication, perform read-after-write verification on an appropriate node so replication lag is not mistaken for an update failure.

### 13.3. Example testing read and write paths

A Spring Boot/JUnit 5 skeleton can inject the two templates configured in Section 8:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@SpringBootTest
@ActiveProfiles("ldap-test")
class LdapContextPermissionsIT {

    @Autowired
    @Qualifier("readerLdapTemplate")
    private LdapTemplate reader;

    @Autowired
    @Qualifier("writerLdapTemplate")
    private LdapTemplate writer;

    @Test
    void readerCanSearchAndServerRefusesWrite() {
        assertThat(reader.search(
            query().base("ou=people").where("uid").is("lan"),
            (AttributesMapper<String>) a ->
                a.get("cn").get().toString()
        )).contains("Lan Nguyen");

        Name personDn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", "lan")
            .build();

        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "not-allowed@example.org")
        );

        assertThatThrownBy(() ->
            reader.modifyAttributes(
                personDn, new ModificationItem[] {change}
            )
        ).isInstanceOf(org.springframework.ldap.NoPermissionException.class);
    }
}
```

This test intentionally calls **a write API using the reader template**, to prove that protection **comes from the directory's ACL**, not from the name `readerLdapTemplate`. On some directories, error codes and exception classifications may differ; if the target test environment throws a different exception type, inspect the root cause/LDAP result code (especially code 50) rather than removing the permission test.

**You do not need to alter real emails to test the writer**: create a dedicated test entry, have the writer update its `mail` attribute, read it back, and clean up the fixture in `finally`. That also keeps tests repeatable.

## 14. Common Issues and How to Diagnose Them

| Symptom | Possible cause | What to check |
|---|---|---|
| Search with read context returns empty, but admin sees the entry | Reader/anonymous ACL hides it, wrong base/filter | Check bind identity, ACL, search base, and filter |
| `getReadWriteContext()` succeeds but modify is forbidden | Account lacks actual write permissions | Check ACL and LDAP result code 50 |
| Writer can search but cannot update `mail` | Attribute-level write permissions differ from read permissions | Inspect ACL for `mail` on the target DN |
| Enabling `anonymousReadOnly` causes incomplete query results | Anonymous only sees public data | Disable option or use an authorized reader account |
| Two templates exist, yet repository uses the wrong account | Multiple beans/auto-configuration picked an unintended context | Verify wiring, bean qualifiers, and integration tests |
| Read immediately after write on replica misses the update | Replication lag/caching | Check target read node, topology, and replication delay |
| `AuthenticationException` for writer | Wrong bind DN/secret or locked account | Verify secret and account status |
| `CommunicationException` or TLS handshake error | DNS, port, truststore, SAN, timeout | Inspect exception chain and TLS configuration |
| API with `@Transactional(readOnly=true)` can still write | Annotation is not an LDAP ACL | Restrict permissions on the server; review call flows |
| Pool exhausted or holding stale contexts | Context lifecycle or pool configuration | Check close/return handling, timeouts, and TLS compatibility |

When diagnosing, separate **connectivity**, **bind identity**, **ACL permissions**, **DN/base/filter placement**, and **mapping errors**. Calling a "read" or "write" context is only one data point and does not by itself explain the full outcome.

## 15. Self-Practice Exercises

### Exercise 1 — Distinguishing contract and permissions

An `LdapContextSource` is configured with a read-only account. Answer:

1. Can `getReadOnlyContext()` read permitted entries?
2. Must `getReadWriteContext()` necessarily throw an exception immediately when called?
3. If a write context is obtained, is `modifyAttributes` guaranteed to succeed?

Explain the division of responsibility between Spring and the LDAP server.

### Exercise 2 — Anonymous configuration

The server allows anonymous users to view `uid` and `cn` but denies viewing `mail`. The application sets `anonymousReadOnly=true` and calls `search` to return employee emails. Predict the result and explain why "missing `mail`" does not prove no email is stored.

### Exercise 3 — Choosing the appropriate context

Classify the following calls as read or write: `search`, `lookup`, `bind`, `modifyAttributes`, `rename`, `unbind`. Point out why this classification does not itself grant or restrict permissions on the server.

### Exercise 4 — Designing two accounts

You need to allow a directory API to read `uid`, `cn`, `mail`, while an admin API is allowed to modify `mail` but cannot delete entries. Sketch the ACLs and a diagram of two `ContextSource` beans; explain why a single admin service account should not be used for both.

### Exercise 5 — Read after write

The application writes `mail` to the writable LDAP server, then reads from a read-only replica and receives stale data. Why is this not necessarily a bug in `getReadOnlyContext()`? Describe how to design and test read-after-write requirements.

### Exercise 6 — Security testing

Write a test that successfully reads an entry using the reader account, attempts to modify `mail` using the reader account and expects rejection; then performs the same operation using the writer account on a test entry. Explain why mocking `LdapTemplate` with Mockito is insufficient to prove ACL enforcement.

## 16. Summary and References

In Spring LDAP, `ContextSource.getReadOnlyContext()` and `getReadWriteContext()` are two paths for acquiring a `DirContext` to perform read or write operations. `LdapTemplate` uses these paths depending on the operation type. **By default, both contexts may be authenticated with the same bind identity**, so the "read-only/read-write" distinction in the API is not an automatic security boundary.

To achieve **true read-only enforcement**, an account restricted from writing by **LDAP ACLs** is required; when clear separation of responsibilities is needed, configure two `ContextSource` beans with separate reader/writer principals and verify them with integration tests. Do not confuse a Spring read-only context with a read-only replica or `@Transactional(readOnly=true)`. Accurate DN/filter/schema querying, LDAPS/StartTLS security, and proper bind account/server permission management remain the foundation of a secure Spring Data LDAP architecture.

Reference documentation:

- [Spring LDAP – ContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html)
- [Spring LDAP – AbstractContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP – Configuration, anonymous-read-only](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4511 – LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
