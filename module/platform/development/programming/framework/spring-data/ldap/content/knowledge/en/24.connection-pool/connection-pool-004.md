# Separating Read-Only Contexts and Read-Write Contexts

When an application uses **Spring Data LDAP** to look up identities and manage entries, the vast majority of requests may only be **reading** users or groups, while a small percentage need to **write**: adding entries, modifying attributes, renaming DNs, or deleting entries. If every request uses the same LDAP account with write privileges, a coding bug on a read path can turn into an unintended write operation. If every connection shares the same pool, heavy search queries can also exhaust the connections needed for critical update operations.

In the **Connection Pool** chapter, this lesson shows how to **separate read-only contexts and read-write contexts** by designing two Spring LDAP access paths with independent bind identities, ACL permissions, `ContextSource`, `LdapTemplate`, and pool resources. You will apply this when mapping hierarchical LDAP entries to Java objects, querying repositories/`LdapTemplate`, handling CRUD, scoping base DNs and LDAP filters, securing connections, and testing against a directory.

> **Core principle:** the API method names `getReadOnlyContext()` and `getReadWriteContext()` describe **how a context is requested** in Spring LDAP; they **do not automatically create two LDAP accounts with different ACLs**. A verifiable security boundary must come from **the actual bind accounts and ACLs enforced by the LDAP server**.

## 1. Two categories of operations that need separate routing

Suppose an employee account management application has two business workflows:

- `GET /directory/users/u1001`: reads user details, groups, and status.
- `PATCH /directory/users/u1001/email`: updates `mail` after authenticating and authorizing the caller.

The test directory has the following structure:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001    ← inetOrgPerson: uid, cn, sn, mail, ...
│   └── uid=u1002
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    ├── cn=svc-reader  ← read-only for approved entries/attributes
    └── cn=svc-writer  ← permitted to modify an approved set of entries/attributes
```

Example user entry:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

In this example, `dn` is the entry's address in the tree, while `objectClass` and the schema define valid attributes. Changing `mail` is different from renaming the RDN `uid=u1001` or moving the entry to another OU. **The read path does not need write permissions just to share a DTO with the update path.**

| Requirement | Access path to use | Suggested minimum LDAP permissions |
|---|---|---|
| Search user by UID | **Read** | Search/read required attributes under `ou=people` |
| Lookup user by DN | **Read** | Read the specific entry and attributes |
| Read groups/roles | **Read** | Read groups and memberships per approved ACLs |
| Update employee's `mail` | **Write** | Modify `mail` attribute on permitted entries |
| Create account | **Write, via provisioning flow** | Add entries under approved OU, matching schema |
| Rename RDN/OU, delete account | **Higher-privilege write** | Rename/delete only when explicitly authorized by a separate approval flow |

The `svc-writer` account **should not have full directory administrator rights by default**. If the business flow only edits email, restrict `modify` rights to `mail` and the appropriate entries. Exact ACL syntax varies across OpenLDAP, Active Directory, and other LDAP products.

## 2. Three layers of "read-only" to distinguish

In Spring LDAP, the `ContextSource` interface provides methods to acquire contexts, for example:

```java
DirContext readerContext = contextSource.getReadOnlyContext();
DirContext writerContext = contextSource.getReadWriteContext();
```

These two methods are useful for how Spring LDAP **distinguishes intent** when executing operations. However:

1. **The context type in the API** (`readOnly`/`readWrite`) is not proof that the LDAP server enforces different permissions. A standard `LdapContextSource` may use **the same user DN and password** when creating both contexts.
2. **Directory ACLs** are what actually determine which entries/attributes a bind account can read, add, modify, or delete. To block writes on the read path, test a `modify` using the read account itself and verify **the server rejects it**.
3. **Application-level routing** ensures developers only inject the read bean into read-only code. This is an additional defense layer, but cannot replace server ACLs if the writer bean is misused.

Do not confuse `DirContext.READ_ONLY` or Java method names with a **read-only replica** policy. An LDAP replica may accept searches while rejecting writes due to its server role; that is a directory deployment/authorization rule, not an automatic effect of calling `getReadOnlyContext()`.

### Separating by purpose does not necessarily mean separating by server

Both access paths can point to `ldap.example.org` while using **different bind accounts and pools**. If your infrastructure provides separate read replicas and writable nodes, the application can also configure **different endpoints**. Endpoint selection belongs to the directory architecture; do not assume every LDAP server uses a relational-database-style primary/replica topology.

## 3. Recommended architecture: two ContextSources and two pools

```text
                     Spring Boot application
                              │
              ┌───────────────┴─────────────────┐
              │                                 │
        ReadDirectoryService              WriteDirectoryService
              │                                 │
        readLdapTemplate                    writeLdapTemplate
              │                                 │
        [read pool, if used]                [write pool, if used]
              │                                 │
        readContextSource                   writeContextSource
              │                                 │
        bind: svc-reader                    bind: svc-writer
              │                                 │
       LDAP read endpoint                  LDAP write endpoint
              └───────────────┬─────────────────┘
                              │
                 Directory schema + ACL
```

In this diagram, **the read pool never reuses contexts bound as `svc-writer`**, and **the write pool never borrows contexts bound as `svc-reader`**. Separating the pools protects bind identities and lets you set independent resource limits for the two workloads.

**Why separate the pools?** Suppose 100 concurrent read queries hold most connections. If they shared a pool with password or account status updates, updates could end up waiting in line. Two pools allow independent caps, queues, and timeouts; however, **they do not increase the total connections permitted by the LDAP server**. You must account for total resources across all application instances and all bind accounts.

## 4. Permission matrix comes first, not pool tuning

Before writing Java configuration, agree on the list of operations/attributes and permissions:

| Branch/attribute | `svc-reader` | `svc-writer` | Notes |
|---|---|---|---|
| `ou=people`: `uid,cn,sn,mail` | Read/search | Necessary reads + modify `mail` | Modify only on entries within the approved scope |
| `ou=groups`: `cn,member` | Read if required by business logic | No writes unless group provisioning is needed | Membership affects authorization |
| `ou=service-accounts` | Do not read secrets | Do not change other accounts' passwords | Isolate sensitive branches from routine queries |
| `userPassword`, `unicodePwd` | Do not read | Do not modify in the email workflow | Password attributes have server-specific rules |
| Delete/rename DN/create account | No | Follow workflow and use a dedicated account if needed | Do not infer admin rights from email edit rights |

Some directories control **search**, **compare**, and **read** permissions separately; queries may return empty results when attributes cannot be evaluated or entries are hidden. **A read-only account does not mean every attribute is readable.**

Both control layers must exist together:

- **Authorization in the application:** who may call the email-change API, and which accounts they may update; context selection must never depend blindly on a client-supplied `mode=write` parameter.
- **Authorization on the LDAP server:** if the writer bean is called by mistake or application logic has a bug, ACLs still prevent writes outside the permitted scope.

## 5. Configuring two independent `LdapContextSource` beans

The Spring Boot example below uses **application-specific properties** to configure two sources. Both share the `dc=example,dc=org` suffix but use two distinct principals.

```yaml
app:
  ldap:
    base: dc=example,dc=org
    read:
      url: ldaps://ldap-read.example.org:636
      bind-dn: cn=svc-reader,ou=service-accounts,dc=example,dc=org
      password: ${LDAP_READ_PASSWORD}
    write:
      url: ldaps://ldap-write.example.org:636
      bind-dn: cn=svc-writer,ou=service-accounts,dc=example,dc=org
      password: ${LDAP_WRITE_PASSWORD}
```

This is an **illustrative configuration**. The two URLs should only target separate endpoints when your infrastructure confirms read and write endpoints are assigned those roles. Use **LDAPS with certificate verification**; if using StartTLS, the URL must be `ldap://` with an appropriate **TLS authentication strategy**, not just a scheme change.

Create separate beans (using standard Spring LDAP APIs):

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryContextConfiguration {

    @Bean("readContextSource")
    public LdapContextSource readContextSource(
            @Value("${app.ldap.read.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.read.bind-dn}") String userDn,
            @Value("${app.ldap.read.password}") String password) {
        return createSource(url, base, userDn, password);
    }

    @Bean("writeContextSource")
    public LdapContextSource writeContextSource(
            @Value("${app.ldap.write.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.write.bind-dn}") String userDn,
            @Value("${app.ldap.write.password}") String password) {
        return createSource(url, base, userDn, password);
    }

    private static LdapContextSource createSource(
            String url, String base, String userDn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        source.setPooled(false); // Do not enable native JNDI LDAP pooling.
        return source;
    }

    @Bean("readLdapTemplate")
    public LdapTemplate readLdapTemplate(
            @Qualifier("readContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("writeLdapTemplate")
    public LdapTemplate writeLdapTemplate(
            @Qualifier("writeContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

**Why not create the pools right away?** The example starts with **two non-pooled context sources and two templates** so you can verify credentials, ACLs, and endpoints independently. Once both read and write flows are proven correct, wrap each source with pooling so you are not debugging connection issues and pooling issues simultaneously.

The Spring container invokes `LdapContextSource` initialization at the proper bean lifecycle phase. If you instantiate a source **outside the Spring container**, finish setting its properties and call `afterPropertiesSet()` before use per the API contract. When declaring two `ContextSource` beans and two `LdapTemplate` beans, multiple candidates exist for autowiring by type; use `@Qualifier` at every injection point and inspect Spring Boot's LDAP auto-configuration behavior for your version.

**Do not let Spring Boot accidentally pick a default `LdapTemplate`** via `@Primary` just to silence an injection error, risking `save` operations going to the read source. Every LDAP access point should explicitly state its intent and selected bean.

## 6. Calling the read path: always use the read-only bean

When only reading data, services must depend on **`readLdapTemplate`**:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonView(String uid, String cn, String mail) {}

@Service
public class ReadDirectoryService {
    private final LdapTemplate ldap;

    public ReadDirectoryService(
            @Qualifier("readLdapTemplate") LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<PersonView> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        LdapQuery q = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<PersonView> mapper = attrs ->
                new PersonView(readText(attrs, "uid"),
                               readText(attrs, "cn"),
                               readText(attrs, "mail"));

        return ldap.search(q, mapper);
    }

    private static String readText(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null ? null : (String) value.get();
    }
}
```

Assuming the context base is `dc=example,dc=org`, `.base("ou=people")` selects the branch relative to that base. The filter builder handles escaping LDAP filter values; **never concatenate `"(uid=" + uid + ")"`** from untrusted input.

This is an **attribute-based search**, not a DN lookup. If the exact DN is known, you can use `ldap.lookup(relativeDn, mapper)` with a DN built using `LdapNameBuilder`. In either case, the query must respect ACLs and data-exposure boundaries.

`PersonView` is an illustrative DTO. For multi-valued attributes like `objectClass` or `member`, binary data, or non-`String` values, use an appropriate schema-aware mapper. Success at the TLS layer does not guarantee `mail` is present or readable.

## 7. Calling the write path: separate bean and separate business authorization

Example workflow updating `mail` for an entry with a `uid`-style RDN under `ou=people`. The service **must only be invoked after verifying the caller's permissions and the target account's identity**; the example focuses on the LDAP portion:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class WriteDirectoryService {
    private final LdapTemplate ldap;

    public WriteDirectoryService(
            @Qualifier("writeLdapTemplate") LdapTemplate ldap) {
        this.ldap = ldap;
    }

    // Only the authenticated + authorized business layer may call this method.
    public void replaceMail(String approvedUid, String approvedMail) {
        if (approvedUid == null || approvedUid.isBlank() ||
                approvedMail == null || approvedMail.isBlank()) {
            throw new IllegalArgumentException("uid/mail required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", approvedUid)
                .build();

        ModificationItem replace = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", approvedMail));

        ldap.modifyAttributes(dn, new ModificationItem[] {replace});
    }
}
```

Key points:

- `writeLdapTemplate` is built from `writeContextSource`, so LDAP operations use the configured writer principal.
- `LdapNameBuilder` constructs a **DN relative to the context base** and escapes RDN values. Never manually concatenate `"uid=" + value` or allow users to submit DNs outside the permitted OU.
- The example assumes **the RDN is indeed `uid`**. On Active Directory, users often have a `CN=...` RDN; do not apply this pattern blindly when actual DNs differ.
- `REPLACE_ATTRIBUTE` replaces the `mail` value; check attributes, schema, write policies, and directory ACLs. Never let an email update flow alter passwords, account status, or group memberships.
- `writeContextSource` does not need entry-deletion rights or permissions across all attributes. The server must reject over-privileged operations even if code sends the request.

**Important:** do not rely solely on `ReadDirectoryService` and `WriteDirectoryService` for security. If the write service is invoked from an unauthorized controller, it can still execute operations within the writer account's scope. Combine API/service authorization, server ACLs, and auditing.

## 8. Integrating `LdapRepository` without mixing read and write paths

**Spring Data LDAP** repositories are convenient for ODM-based entry mapping:

```java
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

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getMail() { return mail; }
    public void setMail(String mail) { this.mail = mail; }
}
```

With `LdapRepository<DirectoryPerson>`, `findBy...`, `findById`, `save`, and `delete` can all belong to the same interface. Therefore, **never assume naming a repository `ReadOnlyRepository` locks out `save()`**. A repository still delegates to the `LdapTemplate`/context source selected by the repository factory.

Ways to enforce separation:

1. **Read path:** declare a repository interface exposing only the needed read methods (e.g., extending `Repository<DirectoryPerson, Name>` without inheriting full CRUD). Verify query-method derivation in your exact Spring Data LDAP version.
2. **Write path:** place a dedicated facade/service with narrow business methods (like `replaceMail`), rather than letting controllers call raw `LdapRepository.save` with unvalidated request payloads.
3. **Wiring:** when using a repository factory, explicitly configure the `LdapTemplate` bean that the repository set uses (Spring Data LDAP versions offer specific repository configuration attributes). Avoid assuming `@Qualifier` on a service's `LdapTemplate` automatically routes repository beans.
4. **Defense in depth:** even if a read repository accidentally exposes a write method, `svc-reader`'s LDAP ACL must still reject writes.

If your application truly needs two distinct repository groups, verify how to register two repository configurations and `ldapTemplateRef` bindings for your **Spring Data LDAP version**. Examples in Sections 5–7 use explicitly qualified `LdapTemplate` beans so the read-write boundary is easy to inspect and test.

## 9. From two ContextSources to two connection pools

Once your configuration and ACLs work properly **without pooling**, you can add pooling to reduce repeated context/connection/bind/TLS setup costs.

**Correct model:**

```text
readLdapTemplate  → read PoolingContextSource  → readContextSource
writeLdapTemplate → write PoolingContextSource → writeContextSource
```

A single pool must never hold contexts from **different bind identities** in an uncontrolled manner. At a minimum, partition connections by **endpoint, TLS configuration, bind identity, authentication mechanism, and permissions**. Do not share one writer-bound pool across both readers and writers merely to save sockets.

### Choosing a pooling mechanism

| Mechanism | Characteristics | Notes |
| --- | --- | --- |
| No pool | Each context follows normal lifecycle | Easy to verify ACLs, potentially higher connection overhead |
| **Native JNDI LDAP pooling** | JNDI LDAP provider's pooling mechanism | Not always compatible with StartTLS/bind lifecycle; limited business-level observability |
| **Spring LDAP PoolingContextSource** | Pool wrapper for contexts via Spring LDAP API, typically backed by Commons Pool/Pool2 depending on version | Requires matching module, configuration, validator, policy, and two separate pool instances |
| Proxy/server-level pooling | May reuse backend connections at the proxy | Does not replace verifying identity/ACL isolation and accurate routing |

In particular, **when using StartTLS via `DirContextAuthenticationStrategy`**, you should not enable **native JNDI LDAP pooling**. Use a pooling solution with proper TLS/context lifecycle support and test directly against the server. With LDAPS, also verify certificates, hostnames, and credential refresh procedures.

### Attaching a pool to each source

The exact configuration API of `PoolingContextSource`, pool limit setters, and the `org.springframework.ldap.pool...` or `org.springframework.ldap.pool2...` namespace **depend on your Spring LDAP version and pooling module**. Therefore, the diagram below describes the **target bean relationships**, not a complete Java class to copy across all versions:

```text
readSource  --wrap with--> readPool  --inject into--> readLdapTemplate
writeSource --wrap with--> writePool --inject into--> writeLdapTemplate

readPool:
  bind principal = svc-reader
  maxTotal       = 8      # example value, choose based on actual load
  borrow timeout = finite limit
  validate       = on borrow/periodically per provider capabilities

writePool:
  bind principal = svc-writer
  maxTotal       = 3      # example: smaller, with dedicated resource budget
  borrow timeout = finite limit
  validate       = on borrow/periodically per provider capabilities
```

Configure **`LdapTemplate` to inject the pool wrapper** (instead of the raw source) once versions are verified, and re-run your ACL tests. Even if a pool distinguishes read-only and read-write contexts internally, you must still verify bind identities and permission boundaries; internal keying **does not replace** separating two sources with two credentials.

There is no universal `maxTotal=8` or `3` valid for every application. Measure context hold duration, concurrent requests, LDAP server connection limits, read/write ratio, and per-instance resources. When running multiple application instances, the **total potential connections** equals the sum of pool limits across all instances, not a single node.

## 10. Invariants to preserve while pools operate

A safe pooling design must maintain these invariants:

1. **Identity:** contexts borrowed from the read pool always execute LDAP operations under the read-authorized identity; the write pool uses the write-authorized principal.
2. **Endpoint:** the read pool only connects to approved read endpoints; the write pool only connects to write-authorized endpoints, even after failover.
3. **TLS:** every physical connection is properly encrypted and certificate-verified; pooling never bypasses mandatory TLS handshakes for new connections.
4. **Lifecycle:** broken or expired contexts are never returned as valid; after a TLS or bind failure, a context is never handed to another request.
5. **Permissions:** a successful bind in the pool never substitutes for business-level authorization on each operation.
6. **Resource caps:** finite borrow limits and wait timeouts exist; if the pool is exhausted, return a controlled infrastructure error instead of blocking indefinitely.
7. **Credential rotation:** when a secret changes, older contexts in the pool may still hold authenticated sessions; maintain a policy to drain/refresh the pool and re-bind with the new secret.

### Do not pool per-user authentication contexts indiscriminately

If the application verifies end-user LDAP passwords by creating contexts with each user's identity, **never put those contexts into the shared service-account pool**. Handing a connection bound as user A to a request for user B is a severe identity-isolation breach. Per-user credential verification requires its own lifecycle design and must not be conflated with the two fixed `svc-reader`/`svc-writer` pools.

In some systems, an LDAP bind is used to verify a user's password, yet you **should not retain and reuse end-user privileges** for unrelated operations without an explicitly designed authorization and pooling model.

## 11. Read replicas, write endpoints, and consistency

Separating contexts lets you read from one endpoint and write to another, but it does not mean newly written data immediately appears on the read endpoint.

```text
writeTemplate → writable directory node → replication → read replica
       │                                     (may lag)
       └──────── returns MODIFY success

readTemplate  → read replica → may still return old mail briefly
```

This is the **read-after-write consistency** problem. For instance, updating an email on the write endpoint and immediately reading from a replica may return the old email, depending on topology and replication mechanics.

Policies you can apply:

- **Targeted read-your-writes:** after modifying, read/verify against the write endpoint (or a node guaranteed to have the update), then let routine queries go through the read endpoint.
- **Accept eventual consistency:** the UI can indicate a "syncing" status and only report readiness once business rules are satisfied.
- **Zero lag tolerance for security permissions:** if an account was just disabled or group access revoked, use synchronous/authoritative verification to meet security requirements; never rely blindly on a lagging replica.

A **modify operation on a single LDAP entry** must not be interpreted as a multi-entry ACID transaction. If a workflow updates a user and then updates multiple groups, design result checks and compensation/recovery for partial success.

**For Active Directory**, write capabilities on domain controllers, Global Catalog, write permissions, and attribute scopes follow specific rules. Global Catalog typically exposes a partial attribute set for cross-domain searches; never assume a GC endpoint can handle arbitrary writes.

## 12. Tuning read-write pools with metrics, not guesswork

To decide whether to grow the read pool or write pool, measure **actual durations, throughput, and LDAP operation counts**:

| Metric | Read | Write | Why it matters |
| --- | --- | --- | --- |
| Borrow wait time | p50/p95/p99 | p50/p95/p99 | Shows whether contention is in the pool or the LDAP server |
| LDAP operation duration | Search/lookup | Modify/add/delete/rename | Isolates slowness per workload |
| Active/idle/waiting | Per read pool | Per write pool | Diagnoses resource exhaustion and over-provisioning |
| Connection/bind/TLS handshakes | Per reader principal | Per writer principal | Reveals cost of reopening connections |
| Error rate | Timeouts, ACL, base/filter | ACL, schema, write conflicts | Surfaces permission misconfigurations and operational faults |
| Operations/s | Search + compare (if any) | Modify/add/delete | Explains overall directory load |
| Replica lag | If reading a replica | If writing to another node | Explains stale reads after writes |

Hypothetical example: during a steady load window, the read pool regularly sits at 7/8 active connections with rising p95 borrow wait time, while the write pool uses only 1/3 connections and the LDAP server is not overloaded. You can consider raising the read pool limit **if** infrastructure permits and after ruling out overly broad searches, N+1 lookups, or context leaks.

Conversely, if both read and write pools show low utilization while the LDAP server has high CPU or search filters lack indexes, increasing pool size may increase server pressure. And if the writer receives **ACL denied**, expanding the pool will not fix the error at all.

**Sizing capacity for real load:** total openable connections equal the sum across all instances. One instance with read max 8 and write max 3, scaled across many replicas, can quickly hit LDAP server quotas. Account for connection limits per **principal/IP/node**, infrastructure policies, and failover traffic concentration onto a surviving node.

## 13. Common configuration errors

| Symptom | Likely cause | How to investigate |
|---|---|---|
| Read API succeeds in performing MODIFY | `svc-reader` has write rights; or writer template was injected by mistake | Attempt a write using the reader account; audit bean wiring and ACLs |
| Write API reports `Insufficient access rights` | `svc-writer` lacks permission on the specific attribute/entry | Inspect ACLs, DN, `objectClass`, and update permissions |
| Repository `save` uses the reader account | Repository factory points to the default read template | Check which `LdapTemplate`/context source the repository uses |
| Account GETs are occasionally very slow | Read pool exhausted, broad search, or slow server | Measure borrow wait time, operation latency, and directory metrics |
| Write succeeds, GET still sees stale data | Reading from a replica with replication lag | Check endpoints and read-your-writes policy |
| After password rotation, requests suddenly fail | Pool holds old contexts; new credential not yet applied | Drain/rebuild the pool and test binding with the new secret |
| StartTLS fails when pooling | Native JNDI pool incompatible with TLS lifecycle | Disable native pooling, use a compatible wrapper, and test |
| Not found error even though user exists in LDAP | Wrong base DN/scope/filter or querying a different endpoint | Verify RootDSE, actual DN, search base, and ACLs |
| Connections grow until server rejects new ones | Combined pool limits across instances are too high | Sum connection budgets against directory quotas |
| User A reads User B's data | Per-user bound context reused improperly | Isolate credentials, remove unsafe pooling, investigate authorization |

When debugging, log **the read/write flow name, bean name, identified endpoint, operation type, error code, and correlation ID**; avoid logging passwords, secrets, full LDAP filters containing personal data, or unnecessary sensitive DNs.

## 14. Integration testing: verify boundaries with a real directory

Mocking `LdapTemplate` can prove a service receives the right bean, but **cannot prove the LDAP server enforces ACLs correctly**. Therefore, run integration tests against a test directory containing both service accounts and production-like data/schema.

| Test case | Setup | Expectation |
|---|---|---|
| Valid reader search | `svc-reader` reads `uid=u1001` under approved OU | Returns the exact entry and permitted attributes |
| Reader attempts modify | Use read context to modify `mail` on a test entry | LDAP server **rejects**, data remains unchanged |
| Valid writer modify | `svc-writer` modifies `mail` on an approved entry | Succeeds; post-check read sees new value per consistency policy |
| Writer edits forbidden field | Attempt to modify an attribute/entry outside allowlist | Server rejects, not just UI validation |
| Writer deletes without permission | Test against a test entry with restricted ACL | Delete is rejected |
| Two accounts with different passwords | Separate `readSource`/`writeSource` configs | Binds with correct identity and permissions without relying on default beans |
| Same UID, wrong OU | Entry resides outside `ou=people` | Code does not broaden search beyond allowed scope |
| Special character input | UID contains RDN/filter characters needing escaping | `LdapNameBuilder`/`LdapQueryBuilder` prevent structural injection |
| Read pool saturation | Many concurrent queries in test | Bounded by borrow timeout; does not starve the write pool |
| Server closes idle connection | Idle context is dropped | Pool detects/evicts the broken connection per policy |
| Password rotation | Rotate reader secret only | Only the read path refreshes; write path credentials remain unaffected |
| StartTLS/LDAPS failure | Invalid certificate or server rejects TLS | Never falls back to plain LDAP; fails closed |
| Replica lag | Read endpoint differs from writer | Post-write verification follows chosen consistency policy |

A critical test is **deliberately attempting a write through the read template against the test directory**. If the operation succeeds, the design **has not truly separated permissions**, no matter how clearly you named the Java bean `readLdapTemplate`. Never run unauthorized write tests against production entries.

### Manual verification steps in a test environment

1. Use `ldapwhoami` or the corresponding directory tool to verify reader and writer principals over valid LDAPS/StartTLS.
2. With the same DN and base, search using the reader account; verify scope and returned attributes.
3. Use the writer account to perform an approved change on a synthetic entry; verify from both write and read endpoints.
4. Use the reader account to attempt the same change on the synthetic entry, expecting **insufficient access**.
5. Run controlled load and inspect LDAP server logs: search principals are the reader; modify principals are the writer. Some flows may read through the writer for post-write checks if policy allows, but only with explicit justification.

If the LDAP server hides entries via ACLs and returns empty search results, do not jump to the conclusion that the DN does not exist. Isolate bind, permission, base, schema, and TLS errors layer by layer.

## 15. Case study exercise

An identity management application serves 20 lookup requests for every update request. The LDAP account `svc-admin` is currently used for both `GET` and `PATCH`. The LDAP server exposes two endpoints: `ldap-read.example.org` and `ldap-write.example.org`, sharing the suffix `dc=example,dc=org`.

Requirements:

- The `GET` path may only read `uid,cn,sn,mail` under `ou=people`.
- The `PATCH` path may only update `mail` on authorized accounts.
- Neither endpoint may arbitrarily delete users, rename DNs, or modify groups.
- Successful email updates must have a verification approach that is not misled by replication lag.

Answer the following:

1. How many `LdapContextSource`, `LdapTemplate`, and pool instances should exist? Distinguish credentials per path.
2. Does calling `getReadOnlyContext()` on a source configured with `svc-admin` satisfy the security requirement? Why or why not?
3. Which LDAP permissions should be granted to `svc-reader` and `svc-writer`? How do you verify ACLs are actually enforced?
4. When read queries exhaust their pool, why do two independent pools protect write operations yet fail to eliminate the server's total connection limit?
5. Why should `repository.save()` not appear directly inside the email-handling REST controller?
6. After updating email on the write endpoint, when might a read from the replica miss the new value? Propose an appropriate post-write check.

**Reference solution:** create two context sources with two bind accounts and two separate templates; once permissions are verified, add two pools if needed. The reader has no modify permission, and the writer can only modify approved attributes/entries. `getReadOnlyContext()` does not restrict ACLs when the principal is still admin. The business layer enforces authorization before calling the write service. For immediate post-write verification, re-read from the write endpoint or use a directory-supported consistency guarantee.

## 16. Implementation checklist and summary

Before putting the design into production, verify:

1. **Purpose and identity:** read and write paths have independent bind accounts, least-privilege permissions, separate secrets, and a rotation mechanism.
2. **Wiring:** services and repositories receive the exact `LdapTemplate`/`ContextSource`; nothing relies on an ambiguous default bean.
3. **Directory model:** base DN, DN/RDN, OU, `objectClass`, schema, and LDAP filter builders are accurate for every operation.
4. **Pooling:** added only after non-pooled access works; two separate pools, sensible timeouts/validation, total connections within directory capacity.
5. **TLS:** LDAPS or StartTLS with certificate verification; never use native JNDI pooling indiscriminately with StartTLS.
6. **Write safety:** write service validates business authorization, LDAP server ACLs restrict modifiable attributes, all edits are audited, and delete/rename are not left open.
7. **Consistency:** clear understanding of which endpoint accepts writes, replication lag, and a read-after-write strategy where needed.
8. **Measurement and testing:** measure borrow wait/p95, LDAP operations, and bind/ACL errors; test reads, permitted writes, rejected writes, TLS failures, pool exhaustion, and credential rotation.

**Conclusion:** separating read-only and read-write contexts in Spring Data LDAP is more than naming two beans. You must establish **two verifiable access boundaries** from service → `LdapTemplate`/repository → `ContextSource` → pool → LDAP principal → directory ACLs. When all layers align, the application reduces the risk of unauthorized writes, keeps connection resources under control, and handles the differences between read and write paths cleanly.
