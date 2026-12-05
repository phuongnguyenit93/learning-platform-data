# Setting Connection Timeout and Read Timeout

In a **Spring Data LDAP** application, a repository query such as `findByUid("linh")` may have to open a connection to the LDAP server, authenticate the service account, send a search request, and wait for the entry to be returned. If the server is unreachable or unresponsive, the application request risks hanging for a long time, occupying threads and slowing down other requests. **Connect timeout** and **read timeout** help bound two different waiting phases.

This lesson belongs to the **Connections** chapter and guides you through configuring timeouts in the right place in **Spring Boot/Spring LDAP/JNDI**, understanding the limits of each timeout type, distinguishing them from search time limits, handling errors safely, and testing against a directory. This knowledge applies whether accessing LDAP via **LdapRepository**, **LdapTemplate**, or direct JNDI; LDAP data is still organized by **DN, objectClass, and schema**, and access permissions are still enforced by the server through ACLs.

## 1. Where Do Timeouts Sit in the Spring Data LDAP Architecture?

~~~mermaid
flowchart TD
    A["HTTP request / background job"] --> B["Service: deadline policy, retry"]
    B --> C["Spring Data LDAP: LdapRepository"]
    B --> D["Spring LDAP: LdapTemplate"]
    C --> D
    D --> E["ContextSource: create, borrow, and return context"]
    E --> F["JDK JNDI LDAP provider"]
    F --> G[("LDAP server")]
    H["connect.timeout"] -. "Open TCP / wait for connection from JNDI pool" .-> F
    I["read.timeout"] -. "Wait for LDAP response" .-> F
    J["SearchControls / query.timeLimit"] -. "Bound Search operation" .-> D
~~~

The layers have distinct responsibilities:

| Layer | Typical API / Configuration | Responsibility |
| --- | --- | --- |
| Application | Service, HTTP server, job worker | Choosing the **overall deadline**, retry rules, error reporting, and observing actual timings |
| Spring Data LDAP | `LdapRepository`, `@Entry`, `@Attribute` | Translating repository calls into LDAP operations and mapping entries to Java |
| Spring LDAP | `LdapTemplate`, `LdapContextSource` | Acquiring contexts and executing entry searches, creations, updates, and deletions |
| JNDI LDAP provider | `com.sun.jndi.ldap.connect.timeout`, `com.sun.jndi.ldap.read.timeout` | Bounding specific wait phases at the connection/response-reading layer |
| LDAP server | Time policies, ACLs, indexes, and schema | Executing searches on the directory tree, potentially enforcing its own limits |

**Spring Data LDAP does not create a separate network protocol.** Repositories and `LdapTemplate` normally use the same `ContextSource` configuration to talk to the same JNDI provider. Therefore, setting timeouts on the context source is the consistent way to protect all access paths to that directory.

## 2. Distinguishing Connect Timeout from Read Timeout

Suppose the LDAP endpoint is **ldaps://ldap.example.org:636** and the application uses a read-only account to search for users.

~~~mermaid
sequenceDiagram
    participant App as Java / JNDI
    participant TCP as Network / TLS
    participant LDAP as LDAP server
    App->>TCP: Open connection to host:port
    Note over App,TCP: connect timeout limits TCP open attempt
    TCP-->>App: TCP connected
    App->>LDAP: Establish TLS and send BindRequest
    Note over App,LDAP: Wait for LDAP response: read timeout may apply
    LDAP-->>App: BindResponse
    App->>LDAP: SearchRequest(uid=linh)
    Note over App,LDAP: Wait for Search response: read timeout
    LDAP-->>App: SearchResultEntry / SearchResultDone
~~~

| Criterion | Connect timeout | Read timeout |
| --- | --- | --- |
| JNDI configuration key | `com.sun.jndi.ldap.connect.timeout` | `com.sun.jndi.ldap.read.timeout` |
| Main phase | Establishing TCP to the LDAP endpoint | Waiting for an LDAP response after connecting |
| Unit | **Milliseconds (ms)** | **Milliseconds (ms)** |
| Example | `"3000"` = 3 seconds | `"5000"` = 5 seconds |
| If not specified | Typically leaves connection timing to the OS/TCP stack | Provider may wait for responses without a dedicated read limit |
| If set to `0` or negative | Uses the provider's default network timeout | Does not set a provider-level read timeout |
| Common symptom | Host/port unreachable, TCP fails to complete handshake | TCP is open, but bind/search/modify receives no timely response |

The **`com.sun.jndi.ldap.*` properties are specific to the JDK's default LDAP provider**, not standard LDAP protocol properties. If the application swaps the provider, uses a custom socket factory, or uses a different LDAP client, you must check that client's configuration and semantics.

### 2.1. Connect Timeout Is Not a Deadline for the Entire Request

When the connect timeout value is `3000`, the provider attempts to limit the **TCP connection establishment** to around 3 seconds. It does not mean the entire flow **DNS → TCP → TLS → bind → search → mapping** finishes within 3 seconds.

Nor should you assume the wall-clock duration of every connection error equals exactly 3000 ms: DNS, thread scheduling, TLS, network mechanics, the provider, and outer layers can all affect it. If the host immediately replies with **connection refused**, the error usually appears sooner than the timeout.

### 2.2. Read Timeout Can Occur Right During Bind

After TCP opens successfully, the LDAP client still needs to receive **BindResponse** to authenticate. If the server accepts the connection but does not answer the bind request, a **read timeout** can occur while initializing `InitialDirContext`, before the application ever runs a search command.

Conversely, if bind succeeds and a complex query receives no response, a read timeout can occur during `search(...)` or while iterating `NamingEnumeration`. Therefore, you cannot assume "connect succeeded" means "every LDAP operation will respond on time".

## 3. Configuring in Spring Boot with application.yml

For a Spring Boot application using **spring-boot-starter-data-ldap**, LDAP properties can be configured in `application.yml`. The **`spring.ldap.base-environment`** mechanism forwards additional key/value pairs into the JNDI environment used to create contexts.

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=reader,ou=services,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

**Reading the configuration:**

1. **urls** points to the LDAP endpoint. Use `ldaps://` when the server is configured for TLS and the JVM trusts the server certificate.
2. **base** is the common root DN: `dc=example,dc=org`. When calling `LdapTemplate` under the users branch, you can use the relative base `ou=people`.
3. **username** is the **bind DN** of the reader account; distinct from the DN of the entry being searched.
4. **password** comes from the **LDAP_BIND_PASSWORD** environment variable or a secret management system; do not commit real passwords to source code.
5. Both timeout values are placed into the **JNDI environment** as string numbers of milliseconds. The square brackets in the example keys preserve property names containing dots during Spring Boot configuration binding.

The values **3000 ms** and **5000 ms** are **starting examples**, not optimal configurations for every environment. Applications accessing LDAP over an internal LAN typically pick different deadlines than cross-region systems or directories with many referrals.

### 3.1. Same Configuration in application.properties

~~~properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=uid=reader,ou=services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
spring.ldap.base-environment.[com.sun.jndi.ldap.connect.timeout]=3000
spring.ldap.base-environment.[com.sun.jndi.ldap.read.timeout]=5000
~~~

When switching between YAML and properties, preserve the exact **key names and millisecond unit**. These two values are interpreted by the JNDI provider; they do not accept `3s`, `5s` syntax like some other Spring Boot `Duration` properties.

### 3.2. Checking When Configuration Appears to Have No Effect

If you change the values and see no difference in timing, check:

- Is the application actually using Spring Boot's **LDAP auto-configuration**, or did it define a custom `ContextSource` bean?
- Which `application.yml` is loaded under the active **profile**? Is an environment variable or command-line argument overriding it?
- Are the `LdapTemplate` or `LdapRepository` beans referencing the same `ContextSource` where timeouts were configured?
- Is the LDAP client using the JDK JNDI provider or a different library?
- Is a connection being reused from a pool rather than opening a new TCP connection?
- Is the test scenario simulating a **TCP connect stall** or an **LDAP response stall**?

Do not dump the entire LDAP environment to logs for inspection, as that can expose **SECURITY_CREDENTIALS**. Log only timeout values, controlled endpoint names, and non-sensitive profile details.

## 4. Programmatic Configuration with LdapContextSource

When a project does not rely on Spring Boot auto-configuration or needs a dedicated `ContextSource`, timeouts can be set via Spring LDAP's **`setBaseEnvironmentProperties(...)`** method.

Java Configuration example using custom application properties:

~~~java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class LdapConnectionConfiguration {
    @Bean
    LdapContextSource ldapContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

The corresponding properties can live in a separate configuration block, used **instead of** the Spring Boot auto-configuration in section 3:

~~~yaml
directory:
  ldap:
    url: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    bind-dn: "uid=reader,ou=services,dc=example,dc=org"
    bind-password: "${LDAP_BIND_PASSWORD}"
~~~

This example assumes **directory.ldap.bind-password** is supplied via environment variables, a secret manager, or secure configuration; never hardcode the value in code. Spring manages the bean lifecycle and invokes the necessary initialization step on `LdapContextSource`.

**Note:** If the Spring Boot application already has an auto-configured `LdapContextSource` and `LdapTemplate`, do not copy this bean configuration verbatim and accidentally create two context sources. Choose **one** clear configuration mechanism, confirm which bean the repositories use, and test with an actual LDAP operation.

## 5. Direct Configuration on JNDI

To understand the mechanism beneath Spring LDAP, you can use the JDK's **`javax.naming.directory.InitialDirContext`** API. Example of querying an entry using a parameterized filter and timeouts:

~~~java
import java.util.Hashtable;
import java.util.Objects;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class DirectJndiLookup {
    public static void main(String[] args) throws NamingException {
        String password = Objects.requireNonNull(
            System.getenv("LDAP_BIND_PASSWORD"),
            "LDAP_BIND_PASSWORD is required");

        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
            "uid=reader,ou=services,dc=example,dc=org");
        env.put(Context.SECURITY_CREDENTIALS, password);

        // Milliseconds, string values.
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[]{"uid", "cn", "mail"});
        controls.setCountLimit(50);
        controls.setTimeLimit(4000);

        DirContext context = null;
        NamingEnumeration<SearchResult> results = null;
        try {
            context = new InitialDirContext(env);
            results = context.search(
                "ou=people,dc=example,dc=org",
                "(uid={0})",
                new Object[]{"linh"},
                controls
            );
            while (results.hasMore()) {
                SearchResult entry = results.next();
                System.out.println(entry.getNameInNamespace());
            }
        } finally {
            try {
                if (results != null) {
                    results.close();
                }
            } finally {
                if (context != null) {
                    context.close();
                }
            }
        }
    }
}
~~~

In this example:

- `Context.PROVIDER_URL` specifies the server address. `InitialDirContext` creates the context through the JDK's LDAP provider.
- **Connect timeout** can occur while establishing TCP; **read timeout** can occur while waiting for `BindResponse` or `SearchResponse`.
- `controls.setTimeLimit(4000)` is JNDI's **per-Search time limit**, distinct from the 5000 ms read timeout.
- `controls.setCountLimit(50)` caps the number of returned results; narrow the base and filter as needed.
- `(uid={0})` with `new Object[]{"linh"}` lets the provider perform **LDAP filter** escaping, which is safer than concatenating user input strings.
- **NamingEnumeration** may continue reading from the network inside the `hasMore()/next()` loop; timeouts do not happen only on the `search` call line.
- **Close resources in finally** even when a timeout or exception occurs, avoiding leaking broken sockets/contexts.

**JNDI uses the `javax.naming` package in the JDK**, even when a Spring project uses Jakarta APIs in other layers. JNDI timeouts do not require any Maven/Gradle dependencies beyond the Spring LDAP/Spring Data LDAP modules already in use.

## 6. Read Timeout Differs from Search Time Limit

The following three limits are easily mistaken for one another:

| Mechanism | Example | Effect | Is it an overall deadline? |
| --- | --- | --- | --- |
| **JNDI connect timeout** | `3000` ms | Limits waiting to open TCP; when using native pooling it can also limit waiting to borrow a connection from the pool | **No** |
| **JNDI read timeout** | `5000` ms | Limits waiting for a single LDAP response | **No** |
| **Search time limit** | `4000` ms | Limits time allocated to a search operation per JNDI/Spring LDAP and provider/server behavior | **No** |
| **Application request deadline** | e.g., 8000 ms | Time budget an HTTP request/job is allowed to consume | **Depends on implementation** |

**Read timeout** protects against a server failing to return a response promptly. It is not a cumulative stopwatch for an entire multi-entry `search`, multiple LDAP responses, or multiple retries. **Search time limit** applies to search operations, whereas **bind, modify, add, and delete** operations do not use SearchControls time limits.

Under LDAPv3, `SearchRequest` also carries a `timeLimit` field for the server to enforce search duration limits. How time is converted between Java APIs and protocol requests, as well as the resulting errors, depends on the LDAP provider/server. Therefore, **do not add or subtract the three timeouts and treat that as a maximum execution guarantee**.

### 6.1. Setting Time Limit via LdapTemplate

When Spring has an `LdapTemplate` bean, you can build a query with explicit limits:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                   .searchScope(SearchScope.SUBTREE)
                   .timeLimit(4000)
                   .countLimit(50)
                   .attributes("uid", "cn")
                   .where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
~~~

**`.timeLimit(4000)`** bounds the search at the Spring LDAP query level, while **read timeout** comes from the JNDI configuration in `ContextSource`. The query uses the **relative base `ou=people`** when `ContextSource` already has base **dc=example,dc=org**. If the server does not return `cn` due to ACLs or the entry lacks this attribute, the sample mapper may throw an error; real applications need an explicit data-handling policy.

Spring LDAP can also configure default search limits on `LdapTemplate` (for example, `setDefaultTimeLimit` and `setDefaultCountLimit`) so queries that omit explicit limits use shared defaults. Setting limits per query fits cases where operations have different SLAs.

### 6.2. When the Server Returns TimeLimitExceeded

When the directory cannot finish a query within the search limit, the server/client may report **`timeLimitExceeded`** (LDAP result code **3**) or JNDI/Spring LDAP may throw **TimeLimitExceededException**. This is a different signal from **TCP connect timeout** or **LDAP response read timeout**.

An overly broad filter such as `(objectClass=*)` from a large suffix typically requires tuning **base DN, scope, attributes, paging, and server indexes** rather than merely raising the time limit. A query returning fewer results due to a limit does not necessarily mean the data does not exist.

## 7. Which Timeouts Does a Spring Data LDAP Repository Use?

Example entity and repository for LDAP users:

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

    // No-arg constructor, getters/setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

Calling `personRepository.findByUid("linh")` goes through **Spring Data LDAP → Spring LDAP → ContextSource → JNDI**. Thus, if the repository uses a `ContextSource` configured with `com.sun.jndi.ldap.read.timeout=5000`, the read timeout applies to LDAP requests generated by that repository.

This **does not mean repositories always support a property named `repository.timeout`**, nor does it mean a repository method automatically adds `SearchControls` like the example in section 6. When you need per-query control over `searchScope`, `timeLimit`, returning attributes, or filter logic, **LdapTemplate** offers a more direct API.

Furthermore, having a `PersonRepository` bean in the Spring context does not prove the LDAP endpoint is reachable. Spring may open a connection only when the first request executes an operation. Timing checks must run real LDAP operations, not just instantiate objects.

## 8. Choosing Timeout Values Based on Real Behavior

No single pair of numbers fits every system. Start from the API's response-time targets, network latency, directory speed, and typical search sizes.

| Illustrative Environment | Connect timeout | Read timeout | Notes |
| --- | ---: | ---: | --- |
| Local lab, server close to app | 1000–2000 ms | 2000–5000 ms | Helps detect hung services quickly; may be too short if lab machines boot slowly |
| Stable internal directory | 2000–3000 ms | 3000–8000 ms | Starting values to measure and tune |
| Cross-region / over WAN | 3000–5000 ms | 5000–15000 ms | Must be based on observed p95/p99 latency and actual business requirements |

**The ranges above are examples for practice**, not SLA standards or production defaults to copy blindly. Factors to measure:

1. **TCP connect latency** to the exact endpoint.
2. **Bind latency** for the service account and authentication policy.
3. **Search duration** with real filters, base, scope, and entry counts.
4. Latency from **TLS, DNS, LDAP referrals, load balancers**, and trying multiple URLs.
5. Concurrent request volume, connection pools, and directory overload risk.
6. HTTP/job deadlines, allowed retry counts, and upstream caller requirements.

### 8.1. Example of Building a Time Budget

Suppose an API must respond within roughly **8 seconds** and LDAP is only one of several dependencies:

~~~text
HTTP request deadline (example):        8000 ms
    ├─ LDAP TCP connect timeout:        2000 ms
    ├─ LDAP response read timeout:      4000 ms
    ├─ Search time limit:               3000 ms
    └─ Java processing + other deps:    remaining budget
~~~

These are **per-phase bounds**, not an addition formula guaranteeing an 8-second total duration. If the provider fails over across multiple URLs, retries several times, or receives multiple responses, total latency can differ substantially. Application-level deadlines must be enforced separately and observed in practice, and you should not assume canceling a Java task immediately aborts every request already sent to the server.

## 9. Multiple LDAP URLs, Fallback Connections, and Pooling

### 9.1. When There Are Multiple LDAP Endpoints

Example:

~~~yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap-a.example.org:636"
      - "ldaps://ldap-b.example.org:636"
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "3000"
      "[com.sun.jndi.ldap.read.timeout]": "5000"
~~~

The provider may try **multiple URLs** as a failover mechanism. According to Oracle's JNDI guide, connect timeout can apply **per endpoint attempt**, so two URLs with a 3-second connect timeout can cause cumulative wait time to exceed 3 seconds. Measure real behavior and account for the overall request budget.

Failover also raises **directory replication** issues: a backup node might not yet have the newest record. Timeouts solve waiting bounds, not LDAP data consistency across replicas.

### 9.2. Connect Timeout and Connection Pooling

When using **native JNDI LDAP connection pooling**, `com.sun.jndi.ldap.connect.timeout` can also bound the **time waiting to borrow a connection from the pool** if the pool has reached its maximum size and all connections are busy. This differs from a single TCP connect to the server.

Do not confuse it with the system property **`com.sun.jndi.ldap.connect.pool.timeout`**: that property manages the **idle timeout of pooled connections**, not the per-request connect timeout. Pool limits, connection counts, and timeouts should be configured and measured together.

**Important warning:** Native JNDI pooling is not suitable for every **StartTLS** setup or operations that alter a context's security state. Oracle's documentation advises against pooling contexts whose connection state changes because the provider does not necessarily track those state changes. If using Spring LDAP pooling, review the specific pool documentation and test with TLS/authentication.

### 9.3. Pooling Does Not Eliminate Read Timeout

Even with an open TCP connection sitting in a pool, a query still has to wait for the LDAP server to respond. Therefore, a system with a "warmed-up pool" still needs **read timeout**. Conversely, a timeout may leave a connection unusable; the client/pool must evict or validate broken connections before reuse.

## 10. Identifying Timeout Errors in a Java Application

Possible symptoms include:

| Observation | Possible Cause | Troubleshooting Direction |
| --- | --- | --- |
| `Connect timed out` or socket open failure | TCP could not open within connect timeout | Check DNS, host, port, firewall, routing, TLS endpoint |
| Immediate `Connection refused` | Target machine rejected TCP | Check service and port; do not blindly raise timeout |
| `LDAP response read timed out` | Provider waited for an LDAP response past the limit | Check bind/search/modify, server load, network, LDAP logs |
| `TimeLimitExceededException` or LDAP code 3 | Search time limit exceeded | Narrow base/filter, check server search limit and indexes |
| `AuthenticationException` / code 49 | Invalid bind DN or credentials | Check authentication; raising read timeout will not fix a wrong password |
| `NameNotFoundException` / code 32 | Search base or target DN missing/not visible | Check relative DN, suffix, ACLs |
| `SizeLimitExceededException` / code 4 | Search hit entry count limit | Use narrower filter, paging when needed; do not treat as 0 results |
| `SSLHandshakeException` in cause | TLS/certificate or handshake issue | Check truststore, hostname, CA, and TLS configuration |

At the JNDI layer, communication errors may surface as **`javax.naming.CommunicationException`**, **`ServiceUnavailableException`**, or a **`NamingException`** carrying the relevant message/cause, depending on the phase and provider.

At the Spring LDAP layer, JNDI exceptions are typically translated into runtime exceptions such as **`org.springframework.ldap.CommunicationException`** or **`org.springframework.ldap.TimeLimitExceededException`**. Do not rigidly assume **every read timeout** maps to **one** fixed exception class across every version and scenario. Inspect the **cause chain**, message, and underlying LDAP code when available.

### 10.1. Handling Errors in the Service Layer

Example service using `LdapTemplate` that distinguishes LDAP access errors from a valid empty search result:

~~~java
import java.util.List;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        try {
            return ldapTemplate.search(
                query().base("ou=people")
                       .timeLimit(3000)
                       .where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                    attrs.get("cn").get().toString()
            );
        } catch (TimeLimitExceededException ex) {
            throw new DirectoryTemporarilyUnavailableException(
                "LDAP search exceeded its allowed time", ex);
        } catch (CommunicationException ex) {
            throw new DirectoryTemporarilyUnavailableException(
                "LDAP connection or response failed", ex);
        }
    }

    public static final class DirectoryTemporarilyUnavailableException
            extends RuntimeException {
        public DirectoryTemporarilyUnavailableException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

This is a **service-layer error-classification pattern**. It does not cover every LDAP/TLS/timeout exception; real applications need a suitable error-handling policy while preserving the root cause in internal logs. **Do not return `List.of()` in a timeout catch block**, as that misleads callers into believing the account definitely does not exist.

## 11. Retries: When Safe and When Dangerous?

A timeout does not always mean the server did not execute the command. For example:

~~~text
Client sends LDAP Modify to update mail
LDAP server receives and writes successfully
Network drops before Client receives LDAP ModifyResponse
Client hits read timeout
~~~

If the client automatically resends the same command, effects may repeat, fail, or overwrite concurrent updates. Therefore:

| Operation Type | Retry Guidance | Risks to Check |
| --- | --- | --- |
| **Search/read** | Can do bounded retries per policy | Increases total latency, server load, differing replica data |
| **Add entry** | Retry only after verifying state / ensuring idempotency | Entry already created may return `entryAlreadyExists` |
| **Modify attributes** | Inspect current state first before deciding | May overwrite newer data or reapply changes |
| **Delete entry** | Check state after timeout | First command may have deleted entry; retry gets `noSuchObject` |
| **Rename / Move DN** | Never retry blindly | Source DN may have already moved even without a response |

A good retry strategy has a **bounded attempt count**, **backoff with jitter**, request-level deadline, and error metrics; never retry infinitely or retry every LDAP exception. In particular, never retry **invalidCredentials**, **invalidDNSyntax**, or **schemaViolation** as if they were transient network failures.

## 12. Securing Connections When Configuring Timeouts

Timeouts and security support each other, though they are distinct goals:

1. **Use LDAPS or StartTLS** when transmitting simple bind credentials and LDAP data; ensure certificate chain and hostname verification are enabled.
2. **Never disable certificate checks** just because TLS operations seem slow or fail.
3. **Never hardcode the bind password** into `application.yml`, Java source, command lines, or logs; use environment variables or a secret manager.
4. **Restrict bind DN privileges** to business needs. An account that only searches must not be given admin privileges to "fix" timeouts.
5. **Limit base DN, filters, and attributes** to reduce server load, while using filter builders/parameters to prevent **LDAP injection**.
6. **Cap search result counts and time limits**, especially when querying subtrees with many entries.
7. When using **referrals or multiple endpoints**, control authentication behavior toward target servers and verify each endpoint.

A connection with well-tuned timeouts that still sends simple bind credentials over plain `ldap://` on an untrusted network fails security requirements.

## 13. Measuring and Testing Connect/Read Timeouts

**Never verify by looking at a YAML file and concluding timeouts are working.** Run real requests through the actual `ContextSource` bean under the specific failure modes.

### 13.1. Test Matrix

| Scenario | Controlled Simulation | Expectation |
| --- | --- | --- |
| Normal connection | Test directory returns bind and search promptly | Query succeeds and returns the right entry |
| TCP connect stalls | Lab endpoint or network proxy intentionally delays TCP handshake | Connection fails per connect timeout; measure per environment |
| Port closed | Lab endpoint with no listener | Fails quickly, typically **connection refused** |
| TCP accepted but no BindResponse | LDAP test double accepts TCP and sends no LDAP response | Read timeout occurs during the bind phase |
| Bind OK but slow search | Test server/proxy intentionally delays SearchResponse | Read timeout or search time limit fires, whichever threshold hits first |
| Search exceeds server limit | Heavy query against a test directory with server time limit | Receives code 3 or matching exception when server enforces its limit |
| Multiple URL failover | Endpoint A unreachable, B healthy | Tries endpoints per provider behavior and measures total latency |
| Pool exhausted | Configure small pool limit with many concurrent clients | Measure wait time to borrow a connection and corresponding error |
| Modify succeeds but response lost | Test proxy drops ModifyResponse after server applies it | Client does not retry blindly; service reconciles state |

**Note on determinism:** an "unused" IP does not guarantee a **TCP timeout**; the OS may immediately return `No route to host` or `Connection refused`. To test timeout thresholds reliably, use a **test proxy/fault injector** that can deterministically accept, hold, or delay connections and LDAP responses.

If you use an embedded LDAP server (such as UnboundID) to test mapping and queries, add integration tests against **OpenLDAP or your target directory server** when you need to verify pooling, TLS, ACLs, or provider/server-specific behavior.

### 13.2. Measuring Duration in the Service

Example measuring the duration of a repository call:

~~~java
long started = System.nanoTime();
try {
    personRepository.findByUid("linh");
} finally {
    long elapsedMs =
        java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started);
    // Emit elapsedMs to metrics/telemetry; do not log passwords.
}
~~~

This snippet sits inside a method with `personRepository` injected. **`System.nanoTime()`** is appropriate for measuring elapsed time, though it captures only total duration: to tell whether the bottleneck is **TCP connect**, **bind**, **search**, **pool wait**, or **mapping**, add corresponding metrics or instrumentation.

Metrics to monitor: timeout rate by type, p50/p95/p99 latency, retry count, LDAP error rate per endpoint, pool utilization, and queued requests. When investigating incidents, use **trace/request IDs** and mask personal attributes such as uid/email if policy requires.

### 13.3. Cross-Checking with ldapsearch

The `ldapsearch` command is useful for verifying the directory has data and search works:

~~~bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "uid=reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=linh)" dn uid cn
~~~

However, `ldapsearch` is a **different client from JNDI**; its timeout flags, TLS handling, and connection pooling differ from a Java application. A successful CLI run only confirms **endpoint, bind identity, base/filter, ACLs, and data**—it does not prove the Spring application actually picked up `com.sun.jndi.ldap.read.timeout`.

## 14. Diagnosing by Symptom

| Symptom | Priority Checks |
| --- | --- |
| Request waits long before bind | DNS, firewall, endpoint, TCP connect timeout, TLS, and multiple URLs |
| Connection opens but bind is slow | LDAP BindResponse, read timeout, server authentication, TLS |
| Bind is fast but search is slow | Search base/scope/filter, indexes, search time limit, and read timeout |
| Raising connect timeout still leaves search hanging | Read timeout, server search limit, partial responses, client enumeration |
| Very short read timeout causes intermittent errors | Actual network latency, server load, p99, and chosen threshold |
| Errors occur only under higher concurrency | Pool exhaustion, server connection limits, thread saturation, heavy queries |
| One endpoint slow, another fast | Per-endpoint latency, failover, and replica health |
| Repository returns empty instead of timing out | Filter/base DN/ACL or code swallowing exceptions; inspect original result code |
| TLS handshake fails | Truststore, certificate, hostname; do not fix by blindly raising timeouts |
| After timeout, Modify yields unexpected state | Request may have succeeded on server; reconcile state before retrying |

### Repeatable Troubleshooting Workflow

1. **Identify the exact error type** from the message and cause chain; avoid treating everything as `CommunicationException`.
2. **Confirm the endpoint, bind DN, and `ContextSource`** the application actually uses.
3. **Verify both JNDI properties** are active under the running profile.
4. **Separate a connect stall from a read stall**, inspecting TLS and pooling if present.
5. **Cross-check the search query** with the full base DN, filter, and an equivalently privileged account.
6. **Measure real latency** against application deadlines and retry counts.
7. **Tune thresholds and queries**, then re-run integration tests with controlled failure scenarios.

## 15. Self-Check Questions

1. Why does `com.sun.jndi.ldap.connect.timeout=3000` not guarantee every `findByUid` call finishes within 3 seconds?
2. A TCP socket opened, yet the server never sends a **BindResponse**. Which timeout property is most relevant and why?
3. When `LdapTemplate.search` receives many entries slowly, how does **read timeout** differ from **SearchControls time limit**?
4. If an application has 2 LDAP URLs, is the connect timeout always an upper bound on the total endpoint-discovery time?
5. Why should you use `spring.ldap.base-environment` when a Spring Boot application uses the default JNDI provider?
6. When using the native LDAP connection pool, what additional wait phase can `connect.timeout` bound?
7. Why can you not automatically retry `save`, `delete`, or `rename` after a read timeout?
8. How do you verify that timeouts are actually applied to the running `LdapRepository`?
9. What are the key differences between testing timeouts with `ldapsearch` versus running through Spring LDAP?
10. If an error comes from an untrusted TLS certificate, what should you check before adjusting timeouts?

## 16. Key Takeaways

**Connect timeout** and **read timeout** protect two distinct phases of an LDAP operation. With the JDK's JNDI LDAP provider, configure **`com.sun.jndi.ldap.connect.timeout`** and **`com.sun.jndi.ldap.read.timeout`** as **positive millisecond integers represented as strings**, typically via **`spring.ldap.base-environment`** in Spring Boot or **`LdapContextSource.setBaseEnvironmentProperties(...)`** when configuring the context manually.

For a Spring Data LDAP service to respond reliably, combine connect/read timeouts with **search time limits**, **efficient scope/filters**, **deadline/retry policies**, **pool management**, TLS protection, and directory integration tests. **Never treat a single timeout as the overall deadline for the entire request**, and never assume a timeout means a write operation definitely did not happen.

## References

- [JDK 21 — Module java.naming](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/module-summary.html): defines `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout`.
- [Oracle — JNDI/LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html): timeouts, multiple URLs, and native LDAP pooling behavior.
- [Oracle — JNDI read timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html): read timeout waiting for LDAP responses, including during bind.
- [Oracle — SearchControls](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): `setTimeLimit`, `setCountLimit`, scope, and returning attributes.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.ldap.base-environment.*` and LDAP settings.
- [Spring LDAP — ContextSource Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): custom environment properties, pooling, template search defaults.
- [Spring LDAP — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setBaseEnvironmentProperties(Map)`.
- [Spring LDAP — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): `timeLimit`, `countLimit`, and safe filters.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and LDAP entry mapping.
