# Configuring Multiple URLs and Testing Failover Behavior

A Spring Boot application uses **Spring Data LDAP** to read user profiles, search for groups, and occasionally update entries in a directory service. If the application only configures `ldaps://ldap-a.example.org:636` and that server goes down, queries via `LdapRepository` and `LdapTemplate` may fail even though the organization still has another LDAP server running. Configuring **multiple LDAP URLs** gives the application additional endpoints to try when establishing a connection. However, you need to understand exactly when server switching can occur, which cases are not guaranteed to recover automatically, and how to test using real failure scenarios.

This **Connections** lesson focuses on `spring.ldap.urls`, how `LdapContextSource`/JNDI handles an endpoint list, conditions for a backup server to be usable, limits of switching when an active connection drops, as well as strategies for timeouts, TLS, retries, observability, and testing. Examples stay within the scope of **Spring Data LDAP**: repositories and `LdapTemplate` sharing the same connection to query hierarchical entries, map attributes by `objectClass`/schema, and perform CRUD and safe filtering.

## 1. Objectives

After this lesson, you can:

1. Configure multiple LDAP URLs in Spring Boot while keeping URL, base DN, and bind account separate.
2. Explain the difference between **endpoint selection at context creation**, **recovery after an error during read/write**, **load balancing**, and **infrastructure-provided failover**.
3. Verify that two LDAP servers share the same data, schema, read permissions, and appropriate replication status.
4. Set connection/read timeouts so trying a backup endpoint does not hang for too long.
5. Test scenarios including connection loss, out-of-sync backup server, invalid TLS certificates, bind failures, and interrupted writes.
6. Build a bounded retry strategy with attention to **idempotency** and consistency of LDAP operations.

## 2. Diagram of One Application and Two LDAP Endpoints

Suppose an organization deploys two servers serving the same directory namespace:

~~~text
                      Spring Boot
             +---------------------------+
             | PersonRepository          |
             | LdapTemplate              |
             |         |                 |
             |   LdapContextSource       |
             +---------+-----------------+
                       |
              LDAP URL list
                       |
          +------------+------------+
          |                         |
          v                         v
 ldaps://ldap-a.example.org:636   ldaps://ldap-b.example.org:636
          |                         |
          +------ directory --------+
                   replicas
           dc=example,dc=org
                ou=people
                ou=groups
~~~

The URL list specifies **candidate targets to try**. It does not create replication between the two servers, does not make the servers share transactions, does not verify that data is identical, and does not guarantee that an in-flight LDAP request on A will be re-executed on B.

To switch to B while remaining functionally correct, B must serve the **same base DN or equivalent naming convention**, accept the same bind credentials, have compatible schema/ACLs, and hold sufficiently fresh data for the application's features.

### Four Concepts to Distinguish

| Concept | Meaning | Guaranteed solely by multiple URLs? |
| --- | --- | --- |
| **Trying another URL for a new connection** | When creating a new LDAP context, the provider may try the remaining endpoint if the previous one is unavailable. | May be supported by JNDI/provider; must be tested on the actual stack. |
| **In-flight request failover** | A query/write already sent to A automatically continues on B when A disconnects. | **Not** guaranteed by default. |
| **Load balancing** | Distributing load across multiple servers by round-robin, health, or load policy. | **Not** implied by a URL list. |
| **Replication/data consistency** | Server B has the same entries, schema, and update state as server A. | **No**; managed by the directory/infrastructure. |

## 3. Configuring Multiple URLs via `application.yml`

With Spring Boot using the Spring Data LDAP starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Declare the URL list:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap-a.example.org:636
      - ldaps://ldap-b.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Or configure URLs via dedicated environment variables for each endpoint:

~~~yaml
spring:
  ldap:
    urls:
      - ${LDAP_PRIMARY_URL:ldaps://ldap-a.example.org:636}
      - ${LDAP_SECONDARY_URL:ldaps://ldap-b.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

All values above are **examples**. They only work when corresponding servers, directory branches, bind account, and secret exist. Never write real passwords into source files.

| Property | Role | Common Mistake |
| --- | --- | --- |
| `spring.ldap.urls` | Ordered list of LDAP endpoints. | Mixing up ports or combining endpoints from two non-equivalent directories. |
| `spring.ldap.base` | Root of relative DNs when Spring LDAP searches/operates. | A serves the right root, B does not serve that root. |
| `spring.ldap.username` | Service account identity for binding. | DN exists only on A, or B has not synced the account yet. |
| `spring.ldap.password` | Credential of the bind account. | Secret not updated consistently across servers. |

In `application.properties`, you can express the list by index to make the order explicit:

~~~properties
spring.ldap.urls[0]=ldaps://ldap-a.example.org:636
spring.ldap.urls[1]=ldaps://ldap-b.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=app-reader,ou=services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
~~~

**Configuration note:** a URL list in Spring Boot is typically passed into `LdapContextSource`. When working through the JVM's Java Naming and Directory Interface (**JNDI**), provider URLs can be represented as a list in the `java.naming.provider.url` environment property. Specific details of trial order, opening connections, and connection reuse depend on the provider, version, and context configuration; testing actual behavior is mandatory.

## 4. When Does Server Switching Happen?

### 4.1. Trying Another Endpoint When Creating a Context

Illustrative flow of a provider that supports a URL list:

~~~mermaid
flowchart TD
    A["Application needs a new LDAP context"] --> B["Try endpoint A"]
    B --> C{"Connection / context created?"}
    C -- "Yes" --> D["Perform bind and operations on A"]
    C -- "No, error type allows trying next URL" --> E["Try endpoint B"]
    E --> F{"Context created?"}
    F -- "Yes" --> G["Perform operations on B"]
    F -- "No" --> H["Report error to application"]
    C -- "Non-failover error type" --> H
~~~

This is **a mental model for reasoning and testing**, not a guarantee that every JNDI error will roll over to the next URL. Certain errors—such as invalid credentials, untrusted TLS certificates, or data errors—must be treated as configuration/authentication errors and **must not be assumed to trigger failover**.

For some JNDI LDAP service providers, the provider URL list is evaluated during **initial context** creation. If a context is already connected to A, an exception during a search or modify operation **does not mean** the framework automatically switches the in-flight operation to B. The application must decide whether to obtain a new context, which operations to retry, and how to bound retries.

### 4.2. An Open Connection Drops Mid-Operation

Suppose:

1. `PersonRepository.findByUid("lan")` is using an LDAP context connected to A.
2. A stops serving right before or while streaming results.
3. The caller receives a connection/read error.

In this case, the URL list **does not guarantee the search command will automatically resume on B**. Depending on context state, creating a new context on the next call may try another endpoint. Never advertise "zero downtime" solely by configuring `spring.ldap.urls`.

For reads, controlled retries are usually easier to reason about if the operation has no side effects. For writes, server A may have already applied the change while the response was lost; automatically retrying on B could cause duplicate entry errors or repeated writes.

### 4.3. Failover Does Not Mean Load Balancing

When all URLs are available, the provider may prefer a specific endpoint based on its implementation behavior; do not conclude requests are split evenly 50/50. If you want intentional load distribution and endpoint health management, consider an LDAP VIP/load balancer service or an infrastructure-managed routing layer and **test the actual policy**.

### 4.4. Changing DNS or URL Configuration While the Application Is Running

DNS failover, load balancers, and application-level URL lists have different caching and reconnection cycles. Changing a DNS record or an environment variable value does not guarantee a live context will immediately switch targets; standard Spring Boot configuration also does not automatically reload all environment properties without a specifically designed refresh mechanism.

## 5. Conditions for Server B to Truly Replace A

An endpoint that simply "answers on port 636" is not necessarily qualified to be a backup server.

### 5.1. Same Namespace and Essential Data

If A contains the entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
~~~

then B must serve the corresponding branch and hold data suitable for the application's needs. If data is replicated asynchronously, B may not yet have received the latest update. The application might find `uid=lan` on A yet receive an empty list on B right after creating the entry; this is a **replica lag** issue, not necessarily a filter or mapper bug.

### 5.2. Same Schema and Mapping

With a Spring Data LDAP entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
~~~

The application will fail or map incorrectly if B lacks the same required `objectClass`/attributes, or if ACLs prevent key fields from being returned. If A is OpenLDAP and B is Active Directory not designed with a shared namespace/schema, listing both URLs **does not turn them into equivalent replicas**.

### 5.3. Same Bind Capability and ACLs

The account `cn=app-reader,ou=services,dc=example,dc=org` must be able to bind and read the right branches on both A and B. In a replicated cluster, password changes, account locks, ACLs, and group memberships can experience lag. Do not use anonymous bind as a fallback when service account bind fails.

### 5.4. Reads and Writes May Have Different Policies

A directory system may organize read-only replicas or restrict writes to a single server/primary node. In that case, listing a read-only endpoint as a backup URL for **CRUD** may cause `save(...)` or `delete(...)` to fail even though `findByUid(...)` still works.

If the application writes to LDAP, confirm which endpoints the topology permits updates on, how replication works, schema/ACL constraints, and conflict resolution policies. Do not infer you can write to B merely because search succeeds.

## 6. Connection Timeout and Read Timeout

When A does not respond and the port does not close immediately, a connection attempt can wait for a long time. An endpoint switching strategy is only useful when the application sets sensible timeouts and understands the total wait time.

For a JVM JNDI LDAP provider supporting the following properties, you can pass them via `spring.ldap.base-environment`:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap-a.example.org:636
      - ldaps://ldap-b.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      com.sun.jndi.ldap.connect.timeout: "3000"
      com.sun.jndi.ldap.read.timeout: "5000"
~~~

The values **3000 ms** and **5000 ms** are examples for practice, not defaults or recommendations suitable for every environment. Measure network latency, directory processing time, and application error tolerance before choosing values.

| JNDI Property | Purpose | What to Watch Out For |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | Limits wait time for connection establishment per provider behavior. | Not a timeout for the entire HTTP request or the whole URL list. |
| `com.sun.jndi.ldap.read.timeout` | Limits wait time for an LDAP operation response per provider behavior. | Does not automatically ensure the request is retried on another server. |
| `spring.ldap.base-environment` | Passes a map of additional environment properties into the context. | Exact effect depends on the JNDI/provider in use. |

With two endpoints, cumulative wait time can exceed a single endpoint's timeout. Operations such as DNS resolution, TLS handshake, bind, retries, or proxy layers have their own timeouts; measure **observed latency** rather than simply adding `3 s + 5 s` and treating that as an SLA.

Do not set timeouts so short that normal network latency is treated as failure; nor leave timeouts unbounded so worker threads and connection pools get held indefinitely. An HTTP application should have an **overall time budget** and a clear error-handling strategy when the directory is unresponsive.

## 7. TLS and Safety When Switching Endpoints

Backup servers must have equivalent security configuration:

- **LDAPS:** each `ldaps://host:636` URL establishes TLS from the start; both A's and B's certificates must be valid for their respective hostnames and their certificate chains must be trusted by the JVM.
- **StartTLS:** uses `ldap://` and then upgrades to TLS per specific configuration; listing multiple `ldap://` URLs does not automatically enable StartTLS. Ensure the StartTLS strategy is applied to **every new context**, including connections to B.
- **Certificate verification:** never disable hostname verification or trust all certificates to "fix" failover errors. Configure the proper CA/truststore or SSL bundle for the environment.
- **Service account:** credentials may be sent to any configured endpoint; only add servers belonging to a trusted administrative domain with the same authentication policy.
- **Filters and DNs:** switching to B does not make a string-concatenated filter safe. Use `LdapQueryBuilder` to escape filter values and APIs such as `LdapNameBuilder` to construct DNs from dynamic input.

For example, A has a valid certificate while B uses an untrusted self-signed certificate. When A stops serving, the application may throw `SSLHandshakeException` when trying B. This is a **backup endpoint TLS error**, not proof that the framework does not support URL lists.

## 8. Repository and `LdapTemplate` Queries After Configuration

Repository declaration:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

Service querying via `LdapTemplate` using the filter builder:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attributes ->
                    String.valueOf(attributes.get("cn").get())
        );
    }
}
~~~

With `spring.ldap.base=dc=example,dc=org`, the relative base `ou=people` searches under `ou=people,dc=example,dc=org`. When B replaces A, both the repository and template still use this base DN and filter; B needs to serve the same data and matching schema. In the example, the mapper assumes `cn` is present and readable by ACL; production code must handle missing attributes appropriately.

**Separation of responsibilities:** `DirectoryLookupService` calls `LdapTemplate`; endpoint selection is the responsibility of context configuration and the provider. You do not need to write two `PersonRepository` interfaces and manually pick one by URL in every method just to enable a multi-URL list. If the application has specific routing requirements by read/write or geographic region, you can design multiple separate `ContextSource` beans, but that is a **different custom architecture** and requires separate testing.

## 9. How to Verify Each Server Before Testing Failover

Before configuring both URLs together, access **each endpoint independently** using an LDAP tool. With the OpenLDAP command-line client:

~~~bash
# Endpoint A: verify bind and root entry.
ldapsearch -LLL -x \
  -H "ldaps://ldap-a.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn

# Endpoint B: verify the same base DN and account.
ldapsearch -LLL -x \
  -H "ldaps://ldap-b.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn
~~~

`-W` prompts for the password interactively, avoiding placing passwords directly in command arguments. Next, test the **same filter** and **same attributes** on both servers:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-a.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn mail

ldapsearch -LLL -x \
  -H "ldaps://ldap-b.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn mail
~~~

Compare the DNs and key attributes. If B does not yet have an entry newly created on A, note the **replication lag** before testing failure scenarios. Two standalone commands prove each endpoint can serve reads, **not the Java application's failover mechanism itself**. `ldapsearch` may use a different TLS library and trust policy than the JVM; success with this tool does not guarantee Java trusts the certificates of both endpoints.

## 10. Testing Actual Failover Behavior

Run tests on a **staging/test directory or an environment authorized for fault injection**, with two active endpoints and a canary entry `uid=lan` present on both. Use a read-only service account for search tests.

### 10.1. Preparation

1. Verify A and B can bind with the same account; schema/ACL and canary data are equivalent.
2. Run the Spring Boot application with URL list A first, B second, and timeouts configured.
3. Provide an operation calling `findByUid("lan")` or `findNames("lan")`, recording results, errors, and response times.
4. Monitor LDAP server, proxy/load balancer, or network logs to know **which machine the application actually connects to**. Spring Data LDAP provides no general guarantee that repository results carry a label indicating which endpoint hostname served them.

### 10.2. Test Matrix

| Scenario | Safe Execution Method | What to Verify |
| --- | --- | --- |
| **Both A and B healthy** | Invoke the canary query multiple times from the application. | Correct result; record actual endpoint used without assuming even load distribution. |
| **A unavailable before new context creation** | Block A on the test network or stop A before initializing a new connection. | Does the application try B and read the canary? What is the total wait time? |
| **A drops while context is open / searching** | Establish a connection, then disconnect A during a search call. | Does the current call receive an error or recover? Can the next request create a new context and switch to B? |
| **B also unavailable** | Stop or block both endpoints. | Proper error returned, no infinite hang; application does not falsely report entry not found. |
| **B missing entry / slow replication** | Delay canary data sync to B in the test environment. | Application handles stale data/missing entry properly without creating duplicate business records or deleting data due to empty results. |
| **B has untrusted certificate** | Use a test certificate not in the JVM truststore. | Clear TLS error reported; TLS verification is not silently disabled. |
| **B rejects bind / lacks ACL** | Adjust ACL or credentials on B in the test environment. | Authentication/permission error is distinguished from server down; fallback is not assumed across every error. |
| **B read-only, A writable** | Modify a test entry with proper permissions and backup. | Reads succeed while writes may be rejected; write routing policy is verified. |
| **Reverse URL order** | Configure B before A and initialize a new connection. | Verify how the real provider processes order; draw conclusions from observation. |

**A test passes only when there is evidence of which endpoint was actually used.** Seeing a successful search result when A is stopped is not enough if the application was using a cache, load balancer, or an existing open connection to A in some way. If you do not have access to server logs, use authorized packet capture or proxy inspection in the test environment.

### 10.3. Note on "New Connections"

If you want to test **failover during context creation**, ensure the request genuinely needs to create a new context: check pooling, close relevant test contexts, or restart the test application after stopping A. Otherwise, the application may keep using an old context or connect through a proxy, leading to wrong conclusions about fallback behavior.

With **JNDI connection pooling** or another pool, a reused connection may still point to the old endpoint; verify pool suitability, eviction of broken connections, and TLS/StartTLS handling. Pooling **does not equate** to health checking or automatically migrating broken connections to another endpoint.

## 11. Proper Error Handling at the Application Layer

When an LDAP request fails, first classify it:

| Error Category | Example | Priority Action |
| --- | --- | --- |
| **Connection/timeout** | A not listening on port, socket reset, read timeout exceeded. | Mark as system error; consider bounded retry on a new context for appropriate operations. |
| **TLS** | Certificate hostname mismatch, untrusted CA. | Fix truststore/certificate and endpoint config; never lower security. |
| **Authentication** | LDAP result code `49` – invalid credentials. | Check bind DN, secret, account status, and consistency across servers. |
| **Authorization** | LDAP result code `50` – insufficient access rights. | Check ACLs for the bind identity and operation type. |
| **DN/schema/filter** | Code `32` noSuchObject, schema violation, invalid filter. | Check base DN, `objectClass` schema, attribute names, filter, and input data. |
| **Unsynchronized data** | Entry exists on A but not yet on B. | Check replication and consistency; do not misinterpret as "user was deleted". |

### When Should You Retry?

For **read-only searches**, you can design bounded retries for transient connection errors—for example, at most one or two retries with a short delay and jitter within an **overall time budget**. You must allow a new context to be obtained in the manner managed by the library, with limits to avoid amplifying an outage.

For **CRUD/writes**, do not automatically retry all commands. For instance, `ldapTemplate.bind(...)` creating an entry: A may have created it successfully while the response was lost. Retrying on B before replication completes can create duplicates or hit `entryAlreadyExists`. Multi-attribute `modify` and `delete` operations also have uncertain-outcome scenarios.

Before retrying writes, design **idempotency, state verification by DN or stable ID, reconciliation workflows, and replication ordering**. If an operation cannot be proven safe to repeat, return a handleable error and reconcile rather than blindly retrying.

### When Should You Not Retry?

Do not keep retrying on invalid credentials, missing ACLs, invalid schema, or malformed filters. Switching endpoints also will not fix invalid input data. Keep **system errors** separate from **"entry not found"**: a search returning an empty list is a valid result, whereas a timeout exception is an error with no conclusion about the entry.

## 12. Multi-URL Connections in Large Systems

### 12.1. URL List vs. Load Balancer

There are two common approaches:

~~~text
Option A: Multiple application URLs
Spring -> ldap-a, ldap-b (list in ContextSource)

Option B: Single logical endpoint
Spring -> ldaps://directory.example.org:636 -> LB/VIP -> ldap-a, ldap-b
~~~

With Option B, the load balancing infrastructure handles health checks and backend selection, but it must preserve TLS, bind policies, timeouts, and LDAP/LDAPS protocol semantics properly. Backend switching for an active connection still needs verification; a dropped TCP connection does not mean an LDAP operation can automatically resume on another backend.

Multiple VIPs across standby regions can be combined if needed, though complexity and the risk of reading lagging replicas increase. The exact design depends on SLOs, replication topology, and write rules.

### 12.2. Protocol and Consistency Considerations

Two servers can provide better **availability** while introducing **data lag**. For example, after updating a user's group on A before B receives the update, querying B may return stale membership. If LDAP groups drive authorization decisions, this is a risk requiring explicit design: acceptable lag, when permissions take effect/revoke, authoritative source verification, and cache TTLs.

For workflows such as immediate account deactivation or sensitive permission checks, reading from an asynchronous replica may not meet requirements. In those cases, use a strongly consistent read path or query the authoritative source directly depending on directory capabilities.

### 12.3. Metrics and Observability

You should record:

- LDAP query success/failure counts by operation type (search, bind, modify).
- Connection open duration, search response time, timeout rate, and retry count.
- TLS error, bind error, ACL error, and schema error rates.
- Replication lag / freshness of an authorized canary entry.
- Recovery behavior after an endpoint becomes unavailable, based on verifiable server/proxy logs.

Never log passwords, sensitive DNs, or full personal attributes. When monitoring connections across multiple servers, ensure metrics show only endpoints the application actually used; never infer the chosen URL from configuration order.

## 13. Hands-on Exercise

An HR application has:

~~~text
URL 1: ldaps://ldap-hcm.example.org:636
URL 2: ldaps://ldap-hn.example.org:636
Base:  dc=company,dc=internal
Bind:  cn=hr-reader,ou=services,dc=company,dc=internal
Data:  ou=employees,dc=company,dc=internal
~~~

The two servers synchronize asynchronously and the `hr-reader` account has read-only permissions.

**Tasks:**

1. Write `application.yml` declaring both URLs in order HCM before Hanoi, configuring base DN, bind account, and password from an environment variable.
2. Configure a 2,000 ms connection timeout and 4,000 ms read timeout via JNDI base environment, and explain why they are not the total wait time of the entire request.
3. Describe how to verify `uid=mai` with the same base/filter on each endpoint before letting the application use the shared URL list.
4. Stop the HCM server **before creating a new context** in a test environment. State the expected result, evidence to collect, and why you cannot conclude solely from a successful response.
5. While performing a `modify` on HCM, the network drops. Why should you not immediately re-execute the command on Hanoi?
6. If the Hanoi server returns stale role-group data, what must you adjust before using the result for sensitive authorization?
7. Distinguish three errors: wrong bind credentials, B's TLS certificate untrusted by the JVM, and A down. Which error cannot be resolved by repository filters?

**Suggested answers:**

- Use `spring.ldap.urls` as a list, `spring.ldap.base`, `username`, and `password: ${LDAP_BIND_PASSWORD}`. In `base-environment`, set `com.sun.jndi.ldap.connect.timeout: "2000"` and `com.sun.jndi.ldap.read.timeout: "4000"`.
- Run `ldapsearch` separately against HCM and Hanoi using the service account, search base `ou=employees,dc=company,dc=internal`, filter `(uid=mai)`, and compare DNs and required attributes.
- When A is unavailable during context creation, a provider supporting URL lists may try B; you must prove B was connected via server/proxy logs and measure wait time. If a context was already connected to A beforehand, do not assume identical behavior.
- Losing the response after modify does not prove A did not commit the write; retrying on B risks duplicate updates or replication conflicts. State reconciliation and an idempotency policy are required.
- For sensitive permissions, define replica lag bounds and query an authoritative source or a mechanism guaranteeing sufficiently fresh data.
- Credentials, TLS, and network failures sit at the connection/authentication layer; modifying repository filters cannot fix any of them.

## 14. Key Takeaways

**Multiple LDAP URLs give the client options when establishing a connection**, but do not automatically guarantee in-flight operation failover, load balancing, replication, or consistency. When using Spring Data LDAP, configure `spring.ldap.urls` along with the appropriate base DN and bind account; inspect each endpoint for TLS, schema, ACLs, and data; measure real timeouts; and run tests with disconnections both before and during a request.

For reads, consider bounded retries on transient infrastructure failures. For writes, account for the possibility that **the write succeeded while the response was lost** before deciding to retry. The success of a redundant deployment is measured by observed behavior during failures, not merely by having two URLs in a configuration file.

### References

- [Spring Boot Reference — Working with LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Data LDAP Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/)
- [Oracle JNDI — LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html)
- [JNDI API — Context.PROVIDER_URL](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html#PROVIDER_URL)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513)
