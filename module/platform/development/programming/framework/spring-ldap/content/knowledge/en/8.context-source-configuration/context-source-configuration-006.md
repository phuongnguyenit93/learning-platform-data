# Multiple LDAP Servers and Failover

An application connecting to a single LDAP server can lose the ability to authenticate, search users, or read permission groups if that server goes offline. Operating multiple LDAP servers increases availability, yet **merely configuring multiple URLs does not guarantee complete failover**: the servers must provide consistent data, have compatible authentication policies and permissions, support TLS properly, and have a strategy for handling mid-operation connection failures.

This lesson belongs to the **ContextSource Configuration** chapter of the **SPRING_LDAP** module. We focus on `LdapContextSource`, configuring multiple LDAP endpoints, and the impact on `LdapTemplate`, `LdapClient`, ODM, authentication, pooling, and safe operations.

**Learning objectives:**

- Distinguish failover, load balancing, LDAP replication, and referrals.
- Configure multiple URLs via `LdapContextSource.setUrls(String[])` and `spring.ldap.urls`.
- Know when JNDI tries a backup server and when an in-flight operation **is not automatically retried**.
- Calculate timeouts, TLS verification, and pooling choices.
- Handle differences between read nodes and write nodes, replication lag, and operations with unknown status.
- Design failover tests capable of detecting discrepancies in permissions, schemas, and data.

## 1. Multi-LDAP server model

Suppose an organization has a directory containing users and groups under `dc=example,dc=org`:

```text
                   +------------------+
                   | Spring LDAP app  |
                   +--------+---------+
                            |
                    LdapContextSource
                            |
                    JNDI LDAP provider
                         /     \
                        v       v
           ldaps://ldap-a     ldaps://ldap-b
           .example.org:636   .example.org:636
                    \         /
                  LDAP replication
```

The application is allowed to send searches to both A and B, but that only makes sense when they are **two interchangeable endpoints for the same logical directory service**.

| Concept | Purpose | Who performs it? |
| --- | --- | --- |
| **Failover** | Switch to another endpoint when the chosen endpoint is unavailable | JNDI, client logic, proxy, or load balancer |
| **Load balancing** | Distribute connections/queries across multiple nodes | LB/proxy or client policy |
| **Replication** | Synchronize data across servers | LDAP infrastructure / domain controllers |
| **Referral** | Redirect client to where another naming context is stored | LDAP server and client referral handling |
| **High availability** | Maintain required service levels when a component fails | Overall infrastructure, data, and application |

**Spring LDAP does not perform replication**, does not automatically merge two different servers into a single directory, and does not automatically resolve data conflicts.

### 1.1. Conditions for two servers to be interchangeable

Before configuring, verify:

1. **Naming context:** both serve the `dc=example,dc=org` suffix and the `ou=People`, `ou=Groups` branches the application needs.
2. **Schema:** both understand the `objectClass`es, `attribute`s, and matching rules used by the application.
3. **Bind credentials:** the service account exists/is accepted with the right authentication method and permissions.
4. **ACLs:** required read/write operations are allowed on both endpoints per their intended roles.
5. **Replication:** a managed data synchronization mechanism exists with monitored status and lag.
6. **Write role:** know which endpoint is writable, a read-only replica, or a domain controller with specific write policies.
7. **Security:** each hostname has a valid TLS certificate, proper trust chain, and matching name.
8. **Latency:** connecting to the backup endpoint meets API or batch job deadlines.

Sharing the same base DN **is not enough to prove** two servers hold the same data. For instance, A may have just received a permission group update while B still returns the old value during the replication window.

## 2. Configuring `LdapContextSource` with multiple URLs

`LdapContextSource` inherits configuration from `AbstractContextSource`. With Java configuration, use the method:

```java
void setUrls(String[] urls);
```

Unlike `setUrl(String url)` for a single address, `setUrls` accepts an **array of alternative endpoints**. For example:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfiguration {

    @Bean
    LdapContextSource ldapContextSource(
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String bindPassword) {
        LdapContextSource source = new LdapContextSource();

        source.setUrls(new String[] {
            "ldaps://ldap-a.example.org:636",
            "ldaps://ldap-b.example.org:636"
        });
        source.setBase("dc=example,dc=org");

        // Bind DN of the application account is a full DN.
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);

        // JDK JNDI LDAP provider-specific configuration, in ms.
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));

        // Do not enable native JNDI pooling when using TLS.
        source.setPooled(false);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

Corresponding configuration for credentials:

```yaml
app:
  ldap:
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

Real deployments should read the password from a secret manager or protected environment variable. Never hardcode bind passwords in source code, documentation, or logs.

When Spring manages the bean, it calls `afterPropertiesSet()` during the initialization lifecycle. If creating `LdapContextSource` **outside** the Spring container, you must call `afterPropertiesSet()` after configuring it.

### 2.1. Three types of DNs to distinguish

| Type | Example | Role |
| --- | --- | --- |
| `ContextSource.base` | `dc=example,dc=org` | Root for Spring LDAP operations using relative DNs |
| `ContextSource.userDn` | `cn=app-reader,ou=ServiceAccounts,dc=example,dc=org` | Bind principal; must be a full DN if using a DN |
| Relative DN passed to `LdapTemplate` | `uid=an,ou=People` | Entry looked up under `dc=example,dc=org` |

For example, `ldapTemplate.lookup("uid=an,ou=People")` operates on `uid=an,ou=People,dc=example,dc=org`. When switching from A to B, **the meaning of the DN does not change**; B must contain the corresponding entry or the application will observe different results.

### 2.2. When using `LdapClient` or ODM

`LdapTemplate`, `LdapClient`, and entry-mapping APIs all rely on the `ContextSource` layer. Thus, declaring multiple servers **belongs to the connection layer**; there is no need to add URL lists to individual filters or entry operations.

However, a `ContextSource` configured with multiple URLs **does not mean every LDAP call is always attempted against every server**. You must understand the underlying JNDI mechanism and connection lifecycle.

## 3. Configuring with Spring Boot

In an application with Spring Boot LDAP auto-configuration, you can use `application.yml`:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap-a.example.org:636"
      - "ldaps://ldap-b.example.org:636"
    base: "dc=example,dc=org"
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Or `application.properties`:

```properties
spring.ldap.urls[0]=ldaps://ldap-a.example.org:636
spring.ldap.urls[1]=ldaps://ldap-b.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=${LDAP_BIND_DN}
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

Spring Boot can auto-configure `LdapContextSource` from these properties when auto-configuration conditions are met. When customizing pooling, timeouts, security strategies, or bean selection, be clear whether you are using the **auto-configured bean** or an **application-created bean**.

If adding a custom `@Bean LdapContextSource` alongside auto-configuration, check `@Primary`, `@Qualifier`, and bean creation conditions so `LdapTemplate` does not pick up the wrong connection source.

**Do not confuse syntax across configuration layers:**

- Spring LDAP Java API: `setUrls(new String[] {urlA, urlB})`.
- Spring Boot: `spring.ldap.urls` is a list.
- Some XML `<ldap:context-source>` syntaxes accept comma-separated URL lists.
- Raw JNDI LDAP provider: `Context.PROVIDER_URL` can hold multiple LDAP URLs **separated by spaces**.

Use the exact list format supported by the API. Never assume `source.setUrl("urlA,urlB")` in Java is equivalent to `setUrls(...)`.

## 4. When does JNDI perform failover?

The JNDI LDAP provider sits underneath common Spring LDAP connections. According to Oracle JNDI documentation, when `Context.PROVIDER_URL` contains a list of URLs, the provider can **try each URL in order until a connection is successfully established**.

```mermaid
flowchart TD
    A[Application requests a new DirContext] --> B[Try connecting to LDAP A]
    B --> C{Connected?}
    C -->|Yes| D[Context uses LDAP A]
    C -->|No| E[Try LDAP B]
    E --> F{Connected?}
    F -->|Yes| G[Context uses LDAP B]
    F -->|No| H[Report context creation error]
```

**Crucial point:** this mechanism primarily applies to **creating a new connection/context**, not a promise to automatically re-run every search, modify, or bind command already executing on a broken connection.

### 4.1. Distinguishing three scenarios

| Scenario | Behavior to expect or verify |
| --- | --- |
| A is already down before creating a new context | Provider may try B if the error is of a type that triggers trying the next URL |
| A drops connection **after** context creation | Current operation may throw `CommunicationException`; no guarantee of automatic resend to B |
| A recovers while some contexts are using B | Existing/pooled contexts do not necessarily switch back to A immediately |

Therefore, configuring multiple URLs **does not guarantee immediate failback** when the primary server recovers. Actual behavior depends on the provider, pooling, caching, and new context creation.

### 4.2. Bind errors differ from TCP connection creation errors

Do not assume **any LDAP error** on A will cause the provider to switch to B. For example:

- Failure to open a TCP connection to A: may trigger trying the fallback URL.
- Invalid bind credentials: may return an authentication error; do not use retry/failover to mask account errors.
- Server returns `NoPermissionException`: may be due to ACLs, not a broken connection.
- TLS handshake failure: must be resolved properly via certificates/hostnames; never disable TLS verification.
- `SizeLimitExceededException` or `TimeLimitExceededException`: may be caused by an overly broad query, not necessarily a server needing failover.

Exact provider behavior for each error type must be **tested against the JDK and LDAP server** in use.

### 4.3. Failover does not equal load balancing

If the provider prefers the first URL when creating contexts, LDAP A may receive nearly all connections under normal conditions. Configuring two URLs does not promise a 50/50 split.

If true load balancing is needed, consider a load balancer, LDAP proxy, DNS/service discovery, or an appropriate `ContextSource` selection strategy. Those layers have their own health check, caching, and connection session policies that must be verified.

## 5. Timeouts and failover duration

A common mistake is adding backup servers **without setting a connect timeout**. When the first endpoint is unresponsive, the application can hang for a very long time before attempting the second endpoint.

The JDK JNDI LDAP provider supports these properties:

| Property | Unit | Effect |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | Milliseconds | Limits connection establishment time to an endpoint |
| `com.sun.jndi.ldap.read.timeout` | Milliseconds | Limits waiting for an LDAP response on the connection |
| `SearchControls.setTimeLimit(...)` | Milliseconds in JNDI API | Limits LDAP search processing |
| `timeLimit` in LDAP SearchRequest | Seconds | Search limit at the LDAP protocol level |

### 5.1. Connect timeout applies per URL

Suppose there are two URLs and:

```text
connect.timeout = 3000 ms
LDAP A unresponsive: waits nearly 3 seconds
LDAP B unresponsive: waits nearly 3 seconds
```

Total elapsed time can approach **6 seconds**, excluding DNS, TLS, bind, and other overhead. Oracle's JNDI connection creation documentation explicitly states that connect timeout applies **per URL** in the list.

Thus, with three URLs and large timeouts, total failure time can exceed an HTTP API deadline even though each endpoint is only allowed a bounded wait.

### 5.2. Read timeout differs from overall deadline

`read.timeout` is not an absolute deadline for the entire user flow. One HTTP request may include:

```text
Wait for pool -> DNS -> TCP -> TLS -> LDAP bind -> search -> map result -> HTTP
```

An **overall deadline** is needed for the request or job at the application layer. LDAP search time limit, connect timeout, read timeout, and overall deadline must be coordinated.

**Do not** simply increase timeouts when searches are slow due to unselective filters or an overly broad DIT: inspect search base, scope, indexes, size limits, and paging strategy.

## 6. TLS must be valid on every endpoint

If configured as:

```text
ldaps://ldap-a.example.org:636
ldaps://ldap-b.example.org:636
```

each server must present a valid certificate for the hostname the application connects to. The application must trust the corresponding CA/chain and perform hostname verification.

### 6.1. Common pitfalls

- LDAP A uses a trusted CA, while LDAP B uses a CA not yet trusted by the JVM truststore.
- B's certificate only lists `ldap-a.example.org`, while the client connects to `ldap-b.example.org`.
- One node has an expired certificate.
- A load balancer terminates TLS, but the hop from proxy to LDAP is not protected as required.
- Configuration switches from LDAPS to `ldap://` without performing StartTLS.

**Never disable hostname verification or use a trust-all trust manager** just to make failover work. Properly configure DNS, certificates, SANs, and the truststore.

### 6.2. LDAPS vs. StartTLS

- **LDAPS** establishes the TLS channel from the outset when connecting to `ldaps://...`, typically port 636.
- **StartTLS** starts on a plain LDAP connection and upgrades to TLS via an LDAP extended operation. You must confirm the upgrade succeeds **before sending credentials**.

Spring LDAP supports TLS authentication strategies. When using StartTLS, also consider TLS teardown and pooling behavior. Never equate a `ldap://` URL with an encrypted connection.

### 6.3. Bind principal must be valid across all nodes

A bind DN such as:

```text
cn=app-reader,ou=ServiceAccounts,dc=example,dc=org
```

must be provisioned/synchronized with appropriate permissions on each endpoint. If B has a different schema/ACL, binding might succeed while finding entries or reading required attributes fails.

## 7. Replication and consistency

Spring LDAP provides no data replication mechanism. Replication is the responsibility of the LDAP servers, domain controllers, or directory infrastructure.

Consider this timeline:

```text
09:00:00  Application writes a new member to the Engineering group on LDAP A
09:00:01  LDAP A loses connection
09:00:02  New context selects LDAP B
09:00:02  LDAP B has not yet received the change
09:00:05  LDAP B receives the change via replication
```

During this window, a group query filter on B may return **stale state**. This is especially sensitive when LDAP data governs authorization.

### 7.1. Distinguishing server roles

| Topology | What to watch out for |
| --- | --- |
| Single write node, multiple read replicas | Searches can fail over to replicas; modifies on replicas are usually disallowed |
| Multiple write nodes (multi-master) | Conflicts are possible; replication/server policies determine resolution |
| Active Directory with multiple domain controllers | Must understand domain, Global Catalog, replication, scope, and access permissions |
| Two independent LDAP servers | Must not automatically be treated as interchangeable replicas |

If the application needs to write data, identify **valid write targets**. Do not place read-only endpoints in the same write failover group and expect `LdapTemplate.modifyAttributes(...)` to always work.

### 7.2. When read and write paths should be separated

An easy-to-operate pattern is:

```text
ReadDirectoryService  -> readLdapTemplate  -> read replica endpoints
WriteDirectoryService -> writeLdapTemplate -> writable endpoints
```

You can declare two `ContextSource`/`LdapTemplate` beans with `@Qualifier` to inject into different services. This allows retry, timeout, and ACL policies tailored to each operation type.

This is an **architectural option**, not mandatory when all endpoints have write access and meet consistency requirements.

## 8. How does pooling affect failover?

Pooling reuses connections, reducing TCP/TLS/bind overhead. However, when a server fails, the pool may still hold contexts already opened to that server.

| Connection approach | Impact on failover |
| --- | --- |
| No pooling | Each new context creation gets a chance to re-evaluate the URL list; higher connection overhead |
| Native JNDI pooling | Reuses connections per provider policy; lacks rich validation and has TLS limitations |
| Spring LDAP `PoolingContextSource` | Can configure validation on borrow/idle, evict broken contexts, and recreate when appropriate |

Spring LDAP documentation warns that native pooling has many limitations, especially around TLS, and recommends considering `PoolingContextSource` when pooling is needed.

### 8.1. Connection validation

With a pool configured with `testOnBorrow` or `testWhileIdle`, the application can detect dead contexts before or during use. Yet validation does not replace:

- Replication and data consistency.
- Individual health checks per endpoint.
- Read/write separation and ACL policies.
- API/job deadlines.
- Determining whether a write succeeded when the connection dropped mid-flight.

### 8.2. Be careful with per-user authentication

A shared `PoolingContextSource` must not mix contexts authenticated as different users if the pool is not designed for varying principals. Spring LDAP documentation warns that when an `AuthenticationSource` returns different principals/credentials per request, a pool may unexpectedly reuse a context from a previous session.

Ensure bind identities and pooling align with your security model; never serve one user's request over a connection authenticated as another user.

## 9. Deployment options beyond a URL list

### 9.1. LDAP load balancer / proxy

```text
Spring app -> ldaps://ldap.example.org:636
                      |
                 LB / Proxy
                    /   \
                 LDAP A LDAP B
```

Advantage: the application keeps a single logical URL while centralizing health checks and routing. However, the load balancer must be properly configured for TLS, bind sessions, long-lived connections, and read/write capabilities. **A passing TCP health check does not prove LDAP bind and search work.**

If the LB terminates TLS, you need a design protecting the leg from LB to LDAP server and a clear certificate policy.

### 9.2. DNS / service discovery

One hostname can resolve to multiple servers via DNS or service discovery. This allows infrastructure changes with minimal application config edits.

However, changing DNS does not immediately switch already-open connections to another endpoint. DNS caching, JVM settings, TTL, connection pools, and how clients handle multiple addresses all affect switchover time. DNS round-robin also does not guarantee node health.

### 9.3. When to choose which approach?

| Need | Approach to consider |
| --- | --- |
| Simple connection redundancy across a replica set | `setUrls` list with tested timeouts, TLS, permissions, and replication |
| Multiple applications sharing an LDAP cluster | Centrally managed load balancer/proxy |
| Active read query distribution | LB or read-routing strategy with health checks |
| Separating read nodes and write nodes | Role-separated `ContextSource`/`LdapTemplate` beans |
| Multiple naming contexts/domains | Separate query/referral design; do not lump all servers into one interchangeable URL list |

## 10. Retries and errors when switching servers

**Failover in JNDI** is usually the ability to try another URL when creating a new connection. **Application-level retry** is an explicit decision to resubmit an operation after the application receives an error.

### 10.1. Search / lookup

Read operations are usually easier to retry than writes, subject to conditions:

1. Retry only transient recoverable errors, such as certain `CommunicationException` cases.
2. Ensure broken contexts are not reused again.
3. Cap retry attempts and use backoff.
4. Respect the overall deadline.
5. Never return an empty list as if the search succeeded when an error persists.
6. Check consistency requirements: B may not yet have the latest update from A.

If using LDAP Simple Paged Results, **do not assume a page cookie from A works on B**. Cookies are opaque and may be tied to server-side state; after failover you may have to restart from an explicitly designed checkpoint.

### 10.2. Modify / bind / rename / delete

A write operation may have already been applied by the server before the client lost the response:

```text
Client -> LDAP A: modify employeeNumber
LDAP A: applies change
Network drops before response
Client receives CommunicationException
```

You cannot conclude “the server did not write” solely from a communication exception. Blindly retrying against B can cause conflicts, overwrites, or encounter unsynchronized data.

Read/verify actual state via a path with appropriate consistency guarantees; design idempotency, version checks, or reconciliation workflows when business criticality requires it.

For example, retrying an entry-creation command may hit `NameAlreadyBoundException` if the first attempt succeeded. Never automatically treat every duplicate-DN error as success without verifying the data.

### 10.3. Referral is not failover

An LDAP referral directs the client to another directory region or server, such as a naming context belonging to a different domain. It differs from trying a backup endpoint when a connection fails.

JNDI/Spring LDAP supports referral policies such as `ignore`, `follow`, and `throw`; depending on the provider, `ReferralException` or `PartialResultException` may occur. Never use referral policies as a substitute for checking liveness of a URL list.

## 11. Verifying with command-line tools

Before trusting a failover configuration, test each server individually using the same principal and operations the application needs. Example with OpenLDAP clients:

```bash
ldapwhoami -x -H "ldaps://ldap-a.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W

ldapwhoami -x -H "ldaps://ldap-b.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W
```

`-W` prompts for the password interactively; avoid exposing passwords on the command line. Connections must verify TLS certificates according to proper configuration.

A successful bind is not enough: continue verifying the base DN:

```bash
ldapsearch -LLL -x -H "ldaps://ldap-a.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base "(objectClass=*)" dc

ldapsearch -LLL -x -H "ldaps://ldap-b.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base "(objectClass=*)" dc
```

Then use the same filter as the application to read a test entry. If the application must write, run a separate test in a **write-permitted** environment and verify replication results.

### 11.1. Probing with Spring LDAP

With `ContextSource.base = dc=example,dc=org`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryProbe {
    private final LdapTemplate ldapTemplate;

    public DirectoryProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean canReadSampleUser() {
        List<String> ids = ldapTemplate.search(
            query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(2)
                .attributes("uid")
                .where("uid").is("health-check-user"),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );
        return !ids.isEmpty();
    }
}
```

This test is only meaningful if the `health-check-user` entry exists and the bind account has read access. If the filter matches nothing, you cannot conclude LDAP is dead. Moreover, **a single probe through a multi-URL `ContextSource` only proves the endpoint chosen for that probe worked**; checking the health of each node requires tools or `ContextSource` instances pointing explicitly to each endpoint.

Do not continuously run heavy probes across the entire DIT.

## 12. Failover test scenarios

| Scenario | Setup in test/staging | Expected behavior to verify |
| --- | --- | --- |
| A and B both healthy | Read entry with the application's real principal | Results match schema/ACLs |
| A refuses TCP | Simulate server A stopping listening on port | Does a new context try B, and how long does it take? |
| A unresponsive | Simulate timeout on A | Does total elapsed time stay within the deadline? |
| B has certificate error | Use test environment with invalid certificate | Fail closed; do not disable TLS verification |
| B is read-only | Attempt write operation on B with test data | Fails appropriately; no policy-violating write |
| A fails mid-search | Drop active connection | Proper exception; incomplete results not treated as success |
| A fails after modify | Simulate lost response | Workflow exists to verify state before retrying |
| A recovers | Bring A back up | Observe failback and pool/context lifecycle |
| B has replication lag | Write on A, read immediately on B | Measure lag and analyze read-after-write behavior |
| Pool holds stale connection | Idle connection then fail backend | Validation detects and creates a new context |
| Referral encountered | Query referral region on test server | Distinguished from URL failover |

Intentionally stopping endpoints or blocking networks should only be performed in authorized test environments. In production, follow approved game-day procedures.

## 13. Operations and observability

Useful metrics:

| Metric | Purpose |
| --- | --- |
| Context creation / bind success rate | Detect unhealthy endpoints or account issues |
| DNS, connect, TLS, bind durations | Identify what slows down failover |
| Communication errors and read timeouts | Detect dropped connections or slow servers |
| Actual endpoint selected | Know whether the app is using A or B if supported by provider/monitoring |
| Connections evicted from pool | Detect stale contexts |
| Replication lag | Assess data freshness and permission group updates |
| Write error rate / latency | Detect improper writable role selection |
| Certificate expiration per endpoint | Prevent failover breakage due to TLS |

The JNDI provider may update `Context.PROVIDER_URL` to reflect the connected endpoint, though practical observability depends on the context and provider. **Never rely on a single log line to claim all requests successfully switched to B.** You need per-server metrics and application-side testing.

## 14. Common mistakes

| Mistake | Consequence |
| --- | --- |
| Having two URLs means full HA is achieved | B might lack data, have wrong ACLs, or reject writes |
| Assuming `setUrls` automatically retries every operation | In-flight search/modify calls can still fail |
| Assuming multiple URLs automatically load-balance | A may always be preferred when healthy |
| Passing a relative bind DN under `setBase` | Bind fails because principal is invalid |
| Omitting connect timeout | Failover stalls when the first endpoint hangs |
| Thinking per-URL timeout is the total timeout | Total wait time can add up across URLs |
| Disabling TLS verification on B | Loses connection security guarantees |
| Assuming replicas always hold the latest data | Authorization or authentication may use stale state |
| Retrying writes immediately after `CommunicationException` | May duplicate an operation the server already executed |
| Enabling native pooling arbitrarily with TLS | Risks limitations/incompatibilities and stale contexts |
| Trusting a single `ldapwhoami` run as sufficient | Does not verify schema, ACLs, search, or write roles |
| Confusing referrals with failover | May unexpectedly query another branch/domain |

## 15. Practice exercises

Given the configuration:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap-a.example.org:636"
      - "ldaps://ldap-b.example.org:636"
    base: "dc=example,dc=org"
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Assume A accepts writes, B is a read-only replica, and replication can lag by a few seconds.

**Exercise 1.** A is already down before the application creates a new context. What is the role of `setUrls`/JNDI? What could still make a query on B fail?

**Exercise 2.** With `ContextSource.base = dc=example,dc=org`, to look up `uid=an` under `ou=People`, what DN do you pass to `LdapTemplate.lookup`? How should the service bind DN be written?

**Exercise 3.** A fails in the middle of a modify command. Can you conclude the entry was not modified? Why should you not resend the exact same command to B?

**Exercise 4.** There are three LDAP URLs and the connect timeout per endpoint is 2 seconds. If all three hang, approximately how long might waiting just for connections take?

**Exercise 5.** B returns a TLS certificate whose SAN does not include `ldap-b.example.org`. What is the right fix?

**Exercise 6.** B just accepted a bind but has not yet synced a new permission group change from A. What impact might this have on authorization?

**Exercise 7.** There are many concurrent searches; you want a 50/50 load split between A and B. Does `setUrls(A,B)` guarantee this? Propose an alternative.

**Exercise 8.** Why can't a single probe run through a multi-URL `LdapContextSource` prove both A and B are healthy?

### Suggested answers

1. JNDI can try endpoint B when creating a new context. Queries on B can still fail if bind credentials are invalid, ACLs differ, base/schema is missing, or the TLS certificate is wrong.
2. Use `uid=an,ou=People` (relative DN). If the bind principal is a DN, pass the full DN, e.g. `cn=app-reader,ou=ServiceAccounts,dc=example,dc=org`.
3. You cannot be certain: A may have processed it and lost the response. B is read-only and may not have received replication yet. You must verify state and have an idempotency policy.
4. Nearly **6 seconds**, excluding DNS, TLS, bind, and other overhead.
5. Fix the certificate, hostname, truststore, or endpoint configuration properly. Never disable hostname verification.
6. Users may observe old permissions during the lag window; you need a consistency policy and appropriate handling for permission changes.
7. There is no guarantee of even load distribution. Consider an LB/proxy with health checks or active read routing.
8. The probe only runs against the selected endpoint; each node must be checked independently, including bind/search/required ACLs.

## 16. Takeaways

- **`LdapContextSource.setUrls(String[])`** and **`spring.ldap.urls`** let you declare multiple LDAP endpoints.
- **JNDI can try another URL when creating a connection**; do not assume in-flight operations on a broken connection are retried automatically.
- **Failover differs from load balancing and replication.** Backup nodes must be compatible in data, schema, base, bind, ACLs, and read/write roles.
- **Connect timeouts can accumulate per URL.** TLS must be verified on every endpoint; pooling requires validation and sound lifecycle strategies.
- For **writes encountering network errors**, completion status may be unknown. Never retry blindly; for authorization data, account for replication lag and consistency.
- Test realistically in authorized environments, monitoring each endpoint, switchover latency, replication, and mid-operation failures.

### References

- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): URLs, base, authentication, TLS, and referrals.
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setUrls`, `setUrl`, `setPooled`, and environment properties.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource` and connection validation.
- [Spring Boot — LDAP auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.ldap.urls`, credentials, and base.
- [Oracle JNDI — LDAP & LDAPS URLs](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/url.html): provider URL lists and trying endpoints.
- [Oracle JNDI — Connection Creation](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html): connect timeout and multiple URLs.
- [Java SE — LDAP provider properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/module-summary.html): `connect.timeout` and `read.timeout`.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): LDAP operations, referrals, and result codes.
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696.html): cookies and paging.
