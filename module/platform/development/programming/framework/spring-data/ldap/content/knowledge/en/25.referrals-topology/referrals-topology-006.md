# Failing Over When a Server Disconnects and Failover Limits

> **Chapter:** Referrals and Topology  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`; working with DNs, objectClass, schema, CRUD, safe querying, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **failover** when an LDAP server disconnects and distinguish it from **referrals**, **replication**, and **load balancing**.
2. Use multiple URLs in `spring.ldap.urls` or `LdapContextSource.setUrls(String[])`; understand **exactly when Java JNDI tries a backup URL**.
3. Classify failures **before opening a connection**, **mid-read**, **mid-write**, **after receiving `LDAPResult`**, and **lost responses** to decide whether to retry or reconcile.
4. Design timeouts, reconnect limits, pool validation, LDAPS/StartTLS, and bind permissions across equivalent endpoints.
5. Identify limits imposed by **replication lag**, **read-only replicas**, **LDAP referrals**, **paged-results cookies**, and **pooled borrowed connections**.
6. Write Spring Boot configuration with `LdapTemplate`, separate read/write roles when topology requires it, and test controlled failover against a test directory.

## 1. When an LDAP Server Disconnects, What Should Happen?

Suppose a Java service uses a Spring Data LDAP repository to read profile `uid=linh`. The application knows two addresses:

```text
ldaps://ldap-a.example.org:636
ldaps://ldap-b.example.org:636
```

When node A goes down, we want new connections to go to B to maintain availability. However, you must ask exact questions:

- **When did A disconnect?** Before creating the context, during a Search, or after receiving an Add/Modify?
- **What role does B have?** A replica of the same naming context, a read-only replica, another domain controller, or an endpoint managing a different LDAP branch?
- **How fresh is B's data?** Has it received the latest update from A?
- **Are stale connections sitting in the pool?** Might a pooled connection still point to A even after DNS/load balancer shifted traffic?
- **Does the current request carry protocol state?** For example, a paging cookie or StartTLS context.

You cannot answer with just "add a backup URL and you're done".

```mermaid
flowchart TD
    A["Java service / LdapRepository / LdapTemplate"] --> B["ContextSource"]
    B --> C{"Create LDAP context"}
    C -->|"URL A reachable"| D["Connect to A"]
    C -->|"Cannot open A"| E["Try URL B"]
    E --> F["Connect to B if B is available"]
    D --> G["LDAP Search / Add / Modify"]
    F --> G
    G --> H{"Disconnected mid-operation?"}
    H -->|"No"| I["Receive LDAPResult"]
    H -->|"Yes"| J["Operation fails; must classify outcome"]
```

**Key message:** a list of multiple LDAP URLs supports **server selection when opening a context**, not a transaction coordinator that can transparently switch, replay, and roll back any in-flight operation safely.

Sources: [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html), [Oracle JNDI — Connection Creation](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html).

## 2. Do Not Confuse Failover with Referrals, Replication, and Load Balancing

| Mechanism | Triggered by | Meaning | Does NOT guarantee |
| --- | --- | --- | --- |
| **Connection failover** | First server unusable when creating a connection | Client tries another endpoint for a new LDAP session | Does not replay in-flight operations; does not verify data sync |
| **LDAP referral** | LDAP server returns `referral (10)` or continuation reference | Points client to **another LDAP URL/naming context** to resolve the request | Does not mean the referred server is an HA replica |
| **Replication** | Directory providers/consumers sync entries/changes | Keeps directory copies across multiple nodes | Does not guarantee read-after-write or zero RPO by default |
| **Load balancing** | DNS, proxy, load balancer, or client routing | Distributes connections/requests to healthy nodes | Does not guarantee writes reach the leader or cookies stay valid across nodes |
| **Failback** | Original node recovers | Brings the node back into active rotation | Must not re-select a node before it is synced and in the right role |

### A Real Referral Example

Suppose server `ldap-eu` manages `ou=people,dc=eu,dc=example,dc=org`, but a search hits branch `dc=us,dc=example,dc=org` managed by another system. The server can return a referral URL so the client queries that naming context.

```text
Client  → LDAP-EU: Search dc=example,dc=org
LDAP-EU → Client : referral ldap://ldap-us.example.org/dc=us,dc=example,dc=org
Client  → LDAP-US: Search via referral (if policy permits)
```

This is **partitioning/naming topology**, not "LDAP-EU died so fail over to replica LDAP-US". Automatically following referrals can change the **target server**, **read data**, **permissions**, and **trust boundary**.

Conversely, listing `ldap-a` and `ldap-b` in `spring.ldap.urls` is typically configured by administrators so the application tries **endpoints with equivalent roles** when establishing connections. The LDAP server does not need to emit referrals for JNDI to do this.

## 3. Java JNDI's Multi-URL Mechanism

Spring LDAP's `LdapContextSource` relies on the Java Naming and Directory Interface (**JNDI**) to create connection contexts.

When the JNDI LDAP provider receives a `Context.PROVIDER_URL` containing multiple URLs, it **tries each URL in order until it successfully creates a suitable initial context/connection**. Success on one URL determines which server that context uses.

```text
Configured URLs: [A, B, C]
                           |
              Create InitialLdapContext
                           |
       A unreachable ─┬─→ try B
                      └─ B succeeds → use B
                          C not tried
```

This is a **URL selection mechanism at connection creation time**. It does not guarantee:

- Replaying an in-flight `SearchRequest` on A if A drops mid-stream.
- Verifying whether a `ModifyRequest` already wrote before switching to B.
- Checking that B shares A's `base DN`, `schema`, `ACLs`, replication state, and write permissions.
- Even load distribution between A and B. With a fixed order, A is normally favored whenever A is healthy.
- Evicting all stale connections sitting in a `ContextSource` pool or refreshing DNS caches according to your desired policy.

Per Oracle's guide, each URL can consume its **full connect timeout**. Three unreachable endpoints with `connect.timeout=2000ms` can take around **6 seconds just trying connections**, before counting bind, TLS, pool wait, or application retries.

**Distinguish connections from LDAP operations:** once a context is established on A, subsequent `ldapTemplate.search(...)` calls use that context; the Java provider makes no promise to automatically replay an operation onto B if the connection drops mid-operation.

Sources: [Oracle — LDAP & LDAPS URLs](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/url.html), [Oracle — Creating LDAP Connections](https://docs.oracle.com/javase/jndi/tutorial/ldap/create.html).

## 4. Configuring Multiple LDAP URLs in Spring Boot

For a Spring Boot application with the Spring Data LDAP dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Example configuration for **two servers sharing a read role**:

```yaml
spring:
  ldap:
    urls:
      - "ldaps://ldap-read-a.example.org:636"
      - "ldaps://ldap-read-b.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_READ_BIND_DN}"
    password: "${LDAP_READ_BIND_PASSWORD}"
```

Spring Boot can create `LdapContextSource` and `LdapTemplate` from `spring.ldap.*` when auto-configuration conditions are met. When using a repository, it invokes LDAP through the corresponding template/context source.

**Prerequisites before using a URL list:**

1. Both A and B must be authorized for the **same operation type**—in this example, read-only searches.
2. Both serve naming context `dc=example,dc=org` with compatible schemas and access rights.
3. `LDAP_READ_BIND_DN` and its password are accepted by both endpoints.
4. LDAPS certificates for A and B are valid for their respective hostnames with trusted CAs.
5. Replication lag for the read data stays within acceptable business bounds.

**Never place a read-only replica in a writer's fallback list.** If a service invokes `repository.save`, `ldapTemplate.bind`, or `modifyAttributes`, connecting successfully to a reader does not mean it accepts writes. The server may return `insufficientAccessRights (50)`, `unwillingToPerform (53)`, or vendor-specific errors.

### DNs Must Still Match After Switching Endpoints

Suppose `spring.ldap.base=dc=example,dc=org`:

```java
Name personDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

// Relative name: uid=linh,ou=people
```

Nodes in the URL list must share the same base/DIT. If server B manages a different naming context, changing the URL does not fix DNs. Likewise, `objectClass=inetOrgPerson` requires `cn`/`sn`; a fallback node lacking a schema extension may reject Add/Modify even if A accepted it.

## 5. Creating `LdapContextSource` Manually for Timeout and Referral Control

For applications not using Boot auto-configuration or needing explicit connection policies, configure a manual `LdapContextSource` bean.

Example `application.yml` for **same-role URLs**:

```yaml
app:
  directory:
    urls:
      - "ldaps://ldap-a.example.org:636"
      - "ldaps://ldap-b.example.org:636"
    base: "dc=example,dc=org"
    bind-dn: "${LDAP_BIND_DN}"
    bind-password: "${LDAP_BIND_PASSWORD}"
```

Create the properties record:

```java
package com.example.directory.config;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.directory")
public record DirectoryEndpointProperties(
    List<String> urls,
    String base,
    String bindDn,
    String bindPassword
) {}
```

Spring configuration:

```java
package com.example.directory.config;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(DirectoryEndpointProperties.class)
public class DirectoryClientConfiguration {

    @Bean("directoryContextSource")
    LdapContextSource directoryContextSource(DirectoryEndpointProperties p) {
        if (p.urls() == null || p.urls().isEmpty()) {
            throw new IllegalArgumentException("LDAP URLs must not be empty");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrls(p.urls().toArray(String[]::new));
        source.setBase(p.base());
        source.setUserDn(p.bindDn());
        source.setPassword(p.bindPassword());

        // Handle referrals deliberately; do not auto-follow URLs outside allowlist.
        source.setReferral("throw");

        // Do not layer native JNDI pooling on top of Spring LDAP pooling.
        source.setPooled(false);
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }

    @Bean("directoryLdapTemplate")
    LdapTemplate directoryLdapTemplate(
            @Qualifier("directoryContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

**Scope of the example:**

- Creates only LDAP client beans; the LDAP server runs externally.
- `setUrls(...)` specifies the **list of URLs tried when creating a context**.
- `setBase(...)` defines the relative DN suffix when using `LdapTemplate`/repositories.
- `setReferral("throw")` instructs JNDI to surface referrals for policy handling; **it is not a failover setting**.
- `setPooled(false)` disables native JNDI pooling for this source. If Spring LDAP pooling is needed, configure a pooling wrapper with explicit validation and lifecycle.
- `connect.timeout` and `read.timeout` are passed to the JDK LDAP provider; read timeout applies while waiting for a response, not as an end-to-end service deadline.
- Assumes `p.bindDn()` and password come from a secret manager/environment, never hardcoded in source code.
- Defining custom `ContextSource`/`LdapTemplate` beans can cause Boot auto-configuration to back off; with multiple templates, use `@Qualifier`/`@Primary` or `ldapTemplateRef` when configuring repositories.

**Do not blindly copy this configuration into a Boot app with multiple directories without analyzing bean selection.** An `LdapRepository` does not automatically route searches to a reader and writes to a writer based on method names.

Docs: [`AbstractContextSource` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html), [Spring Boot — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap).

## 6. Timeouts and Recovery Budgets

Three layers of bounds are needed:

| Layer | Example parameter | Effect | What it does NOT solve |
| --- | --- | --- | --- |
| **Connection creation** | `com.sun.jndi.ldap.connect.timeout=2000` | Caps time spent trying each endpoint | Query time after connecting |
| **Waiting for LDAP response** | `com.sun.jndi.ldap.read.timeout=5000` | Caps waiting for a single operation's response | Deadline across an entire HTTP chain/job |
| **Pool borrow** | `PoolConfig.setMaxWaitMillis(...)` | Prevents waiting indefinitely for an idle context | Confirming a new node has synced data |
| **Overall request/job** | Application-level deadline/budget | Caps URL attempts, retries, and business execution | Turning a failed write into a guaranteed unapplied write |

For example, 2 unreachable URLs with a 2-second connect timeout each, plus 2 application retries, can cause major latency. Account not just for retry count, but **wait time per URL, TLS handshakes, pool borrows, response reads, and backoff**.

### Bounded Retries

For a **read-only, independent** search, the application may retry per policy on transient connection errors. However, you must:

- Cap attempt count and total elapsed time; add backoff/jitter when many app instances reconnect concurrently.
- Retry only suitable transport/availability errors; **never retry** `invalidCredentials`, `insufficientAccessRights`, or `objectClassViolation` as network errors.
- Account for data differences across replicas and search results already returned **partially**.
- Never reuse the same RFC 2696 cookie on a new connection (see section 10).
- Never log full DNs, sensitive attributes, or passwords during retries.

**A search that is idempotent in side effects** does not necessarily return identical results across replicas, especially while the directory is mutating.

## 7. Reads, Writes, and Three Failure Timings

### 7.1. Failed to Open Connection; Operation Not Yet Sent

```text
New context → try URL A: Connection refused
            → try URL B: connect/bind succeeds
            → send LDAP Search
```

This is the scenario JNDI's URL list handles best. If B genuinely shares the same role, data, and permissions, the application can proceed **once it obtains a valid context**.

If binding fails due to wrong credentials or an invalid TLS certificate, do not treat that as "A is dead" and skip to B under weaker security standards.

### 7.2. Connection Dropped Mid-Search

```text
Connection A established
→ SearchRequest sent to A
→ A returns partial results, then TCP reset
→ Java receives error / partial result
```

Spring LDAP may throw `CommunicationException`, `PartialResultException`, or related errors depending on phase and provider. The client **cannot assume the received list is the complete result**. When retrying a search, decide whether to discard prior results, merge with deduplication by DN/ID, or report incomplete results.

Never let an API return HTTP 200 with a truncated list unannounced if the business contract requires completeness. Never abuse `setIgnorePartialResultException(true)` to make missing-data issues disappear.

### 7.3. Response Lost During Add/Modify/Delete

```mermaid
sequenceDiagram
    participant J as Java / LdapTemplate
    participant A as LDAP node A
    participant B as LDAP node B
    J->>A: ModifyRequest (description="Backend")
    A->>A: May have already applied change
    A--xJ: TCP reset before ModifyResponse received
    Note over J: Outcome = UNKNOWN
    J->>B: New connection to B to reconcile
    B-->>J: May still hold stale data due to replication lag
    Note over J,B: Do not conclude the prior request did not write
```

If the client **received `LDAPResult` success (0)**, the server reported that the operation completed under LDAP semantics on that node. If the client **received an error `LDAPResult`**, handle the specific code (`68` duplicate DN, `65` schema, `50` ACL, etc.). If **no response was received**, the client may not know whether the operation took effect.

For writes with lost responses, **never automatically replay Add/Modify onto B** simply because a new connection succeeded. An Add that succeeded on A might not yet have replicated to B, creating conflicts when retried against the wrong node/role.

### Outcome Decision Table

| Event | What can be known | Preferred decision |
| --- | --- | --- |
| Connection to A fails **before sending operation** | That operation was never sent over context A | Try B **with the same role** under timeout bounds |
| Independent Search hits network error | Results may be incomplete | Retry boundedly; guard against stale/duplicate data |
| Add/Modify receives `success (0)` | Server accepted request and reported success | Do not retry; evaluate read-after-write requirements |
| Add receives `entryAlreadyExists (68)` | DN already exists per server response | Verify identity; never blindly `rebind` |
| Modify receives `objectClassViolation (65)` | Payload violates schema | Fix data/`objectClass`; do not switch servers to work around it |
| LDAP operation receives `insufficientAccessRights (50)` | Account lacks permission for operation | Fix ACL/role; never bypass security controls |
| Write loses connection **before response** | **UNKNOWN** | Reconcile against authoritative source; retry only if proven safe |
| Replica B returns "not found" right after Add on A | B has not seen the entry yet | Do not conclude Add definitely failed; check replication |

## 8. Java: Handling Unknown Outcomes Instead of Blind Write Retries

Example service using `LdapTemplate` to replace an attribute. It explicitly distinguishes `CONFIRMED` and `UNKNOWN` for a communication failure; other business LDAP errors must still be handled at their own layer.

```java
package com.example.directory.service;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryDescriptionWriter {

    public enum Outcome { CONFIRMED, UNKNOWN }

    private final LdapTemplate writer;

    public DirectoryDescriptionWriter(
            @Qualifier("writeLdapTemplate") LdapTemplate writer) {
        this.writer = writer;
    }

    public Outcome replaceDescription(String uid, String target) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid UID");
        }
        if (target == null || target.isBlank()) {
            throw new IllegalArgumentException("description is blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        try {
            writer.modifyAttributes(dn, new ModificationItem[] {
                new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("description", target))
            });
            return Outcome.CONFIRMED;
        } catch (CommunicationException ex) {
            // Server may have written successfully, but response was lost.
            // Persist durable business state and reconcile afterward.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Important assumption:** `writeLdapTemplate` must be configured to point to a **writable endpoint**; if the application only defines the `directoryLdapTemplate` bean from section 5, adjust the qualifier to the existing bean. The snippet illustrates a service in a **read/write-split** topology, not configuration to copy blindly into every app.

`CommunicationException` illustrates only one class of transport failure. In real systems, timeouts, pool-borrow errors, TLS failures, and wrapped exceptions must also be classified. **Never catch all `RuntimeException` and return `UNKNOWN`**, because schema or permission errors must not be retried like network drops.

### Reconciliation Workflow for UNKNOWN

1. Persist operation ID, DN/business identifier, precondition, and desired state in durable storage per data policy. Never store LDAP passwords or raw secrets.
2. Identify the **authoritative writer** node after failover and check replication status; do not query only a lagging reader.
3. Read current state at the exact DN or via a stable identifier if entries can be renamed/moved.
4. If the target state is already reached, mark the step complete; if conflicted, do not overwrite unconditionally.
5. If a retry is needed, use server-side conditional checks if supported (e.g., **LDAP Assertion Control RFC 4528**), cap attempts, and audit.
6. If data still cannot be reconciled, surface the workflow as pending rather than silently claiming success or failure.

**A `Modify REPLACE` with the same value** may be idempotent in final LDAP state, but it does not guarantee audit logs, changelogs, or provisioning systems record only one event. `Add entry` and `Add member` are even less safe for unconditional retries.

## 9. Multi-URL Does Not Mean Picking the Right Writer

Common topology:

```mermaid
flowchart LR
    S["Spring Boot"] --> RW["Write endpoint / leader"]
    RW -->|"Replication"| R1["Read replica A"]
    RW -->|"Replication"| R2["Read replica B"]
    S -->|"Read-only searches"| R1
    S -->|"Read-only searches"| R2
```

If B is a read-only replica, selecting B when writer A disconnects **does not automatically promote B to writer**. Write failover requires **leader election, fencing/split-brain control, promotion, replication catch-up**, and a properly operated writable endpoint. This is a shared responsibility between the application and the HA/directory platform.

### Separating Read and Write Sources

For systems with distinct roles, maintain:

```text
readContextSource
  urls = [ldaps://read-a, ldaps://read-b]
  credentials = read-only account
  template = readLdapTemplate

writeContextSource
  urls = [ldaps://write-vip] or HA-guaranteed writable endpoints
  credentials = account authorized only for business writes
  template = writeLdapTemplate
```

The service layer uses the reader only for operations tolerating stale data. Reads used to verify **a recent write** or check highly sensitive permissions may need to target the authoritative source.

With Spring Data LDAP repositories, `@EnableLdapRepositories(ldapTemplateRef = "writeLdapTemplate")` binds **one repository** to **one LDAP template**. It does not automatically choose `readLdapTemplate` for `findByUid` and `writeLdapTemplate` for `save`. To route separately, design separate adapters/services or separate repositories with non-overlapping scan configurations.

**Replication note:** `LDAPResult` `success` from a writer does not mean every replica has seen the change. Reading from a replica immediately after Add/Modify can return stale results due to replication lag. Account locking and group revocation require tighter consistency/authorization policies than directory browsing.

## 10. Connection Pools, DNS, and Load Balancers Complicate Failover

`LdapTemplate` typically borrows contexts from `ContextSource` per operation. With a **pool**, physical contexts may still point to node A even after A died or a VIP/DNS switched backends.

```text
LdapTemplate
  └── PooledContextSource
      ├── Context 1 → LDAP-A (idle but stale)
      ├── Context 2 → LDAP-A (in-flight, may fail)
      └── Context 3 → LDAP-B (newly created)
```

A pool does not automatically detect "DNS changed" and refresh all held connections. Therefore you need:

- **Validation on borrow:** verify a context is still usable and evict broken ones.
- **Idle eviction/validation:** clean up long-idle contexts and respect directory/firewall idle-disconnect policies.
- **Bounded pool borrow wait:** prevent app threads from stalling when the pool drains during an outage.
- **Max pool size scaled by app replicas:** total connections across all instances must stay below directory quotas.
- **Reconnect/retry storm limits:** when a node recovers, prevent hundreds of clients from opening connections simultaneously.
- **Pool reset/endpoint refresh hooks** when HA controllers alter topology, tested before automating.

Spring LDAP Pool 2 builds on Apache Commons Pool 2; example `PoolConfig` settings include `setMaxTotal`, `setMaxTotalPerKey`, `setMaxWaitMillis`, `setTestOnBorrow`, and `setTestWhileIdle`. `DefaultDirContextValidator` typically runs a lightweight search to validate a context before lending it out.

**Never conclude "pool active=0, idle=10 means healthy"** if idle contexts have not been validated after an incident. Conversely, overly frequent validation increases server load and can fail if the account lacks read access to the validation base.

### Native JNDI Pooling and StartTLS

`LdapContextSource.setPooled(true)` enables **native JNDI LDAP pooling**, which differs from Spring LDAP Commons Pool 2. Native pooling has validation limitations and is unsuitable for StartTLS/context security-state transitions. Never switch from LDAPS/StartTLS to plaintext LDAP just to enable pooling.

With **per-user binds**, never use a service-identity connection pool to replace per-user authentication: it risks mis-reusing security contexts. Authentication caches and read permissions must also be verified after failover.

Docs: [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html), [Oracle — JNDI LDAP Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html).

## 11. Paging Cookie/Control State Does Not Migrate Across URLs

With LDAP **Simple Paged Results Control** (RFC 2696), a search sequence consists of multiple `SearchRequest` calls and server-issued cookies.

```text
Page 1: server A / connection A → cookie X
Page 2: server A / connection A → cookie Y
Server A disconnected
Page 3: server B / new connection → do not reuse cookie Y by default
```

Cookies are **opaque** data and may be bound to server/connection state. Spring LDAP advises keeping **the same physical connection** across a sequence, e.g., wrapping the entire loop in `SingleContextSource.doWithSingleContext(...)`. If the connection drops, the old sequence cannot safely continue on a new server.

How to handle it:

1. Abort the failed sequence and record progress by processed **DN/stable identifier**.
2. Once a healthy endpoint is available, **start a fresh search/paged sequence** per policy.
3. Apply deduplication/reconciliation if "process at most once" is required.
4. Never treat multi-page results as an atomic snapshot: entries can be added/deleted/moved mid-scan, especially across replica switches.

In recent Spring LDAP branches, the paging processor is `PagedResultsControlExchangeDirContextProcessor`; older branches use `PagedResultsDirContextProcessor`. If using pooled request controls, look at `MutablePooledContextSource` for `setRequestControls` support, though **a mutable pool does not replace `SingleContextSource`**.

**Distinguish RFC 2696 paging cookies from RFC 4533 replication cookies:** they serve different purposes and are not interchangeable.

Sources: [Spring LDAP — Processing DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html), [RFC 2696](https://www.rfc-editor.org/rfc/rfc2696.html).

## 12. Referral Handling: `ignore`, `follow`, `throw`, and Security Risks

An LDAP server can return referral code `10` or continuation references during an LDAP search. Java JNDI uses `java.naming.referral` (Spring LDAP: `LdapContextSource.setReferral(...)`) with three values:

| Mode | Basic JNDI behavior | When to consider |
| --- | --- | --- |
| `ignore` | Does not automatically follow referrals; LDAPv3 provider may use Manage Referral control; may throw `PartialResultException` | When intending to operate only within the configured server/naming context |
| `follow` | Automatically follows URLs returned by the server | Only when destinations/trust/credentials and topology are tightly controlled |
| `throw` | Surfaces referrals to application code via `ReferralException` | When destinations must be inspected before deciding |

**Security warning:** referrals can point to **hostnames outside the fallback endpoint list**, and when creating referral contexts, JNDI may reuse environment/security settings from the original context. Therefore, **never blindly enable `follow`** on services holding sensitive bind credentials or crossing complex domain boundaries.

If the application must follow referrals under control, you should:

1. Validate destinations against a domain/host/port/scheme allowlist.
2. Confirm endpoints use LDAPS/StartTLS with valid certificates.
3. Check whether the bind identity/credentials are permitted on the destination; **never forward passwords automatically to unknown hosts**.
4. Verify the referral target matches the naming context and tenant/OU authorized for the caller.
5. Enforce hop limits, timeouts, referral-loop detection, and testing.
6. Never turn an **incomplete** search into a complete result just by suppressing exceptions.

### What Does `PartialResultException` Mean?

Some LDAP servers, particularly in Active Directory topologies, return continuation references causing Spring LDAP applications to see `PartialResultException`.

`LdapTemplate` provides:

```java
ldapTemplate.setIgnorePartialResultException(true);
```

This option is a **deliberate workaround** when a directory does not handle referrals as desired, **not a failover configuration**. It can cause the application to omit portions of search results. If business requirements demand visibility across all domains/partitions, address the referral/naming topology rather than silently accepting truncated datasets.

**Conclusion:** an LDAP referral is a decision to traverse to another naming context; multi-URL provider failover tries another server when opening connections. `setReferral(...)` and `setUrls(...)` solve **two different classes of problems**.

Sources: [Oracle — Referrals in JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html), [Oracle — Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html), [Spring LDAP — LdapTemplate Javadoc](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

## 13. TLS, Permissions, and Schema Compatibility Across Endpoints

Fallback connections are **safe only** when servers are consistent in security requirements and data service semantics.

### Connection Checklist

- **Scheme/port:** use `ldaps://host:636` or StartTLS per policy; avoid unencrypted simple binds over untrusted networks.
- **Certificates:** verify CA chains and hostnames for **every URL**; hosts A and B may hold different certificates.
- **Service bind:** DN/password must be valid on alternate endpoints; reader and writer accounts should have separate privileges.
- **ACLs:** the same DN may return different attribute sets if B's ACLs differ from A's.
- **Schema:** custom `objectClass`/`attributeTypes` must be compatible across all nodes accepting writes.
- **Base DN/DIT:** `dc=example,dc=org` and `ou=people` must be valid naming contexts/branches on B.
- **Referral policy:** never auto-follow returned URLs across trust boundaries.
- **DNS/LB:** check DNS caching, session stickiness, TLS termination, and backend selection behavior.
- **Replication:** evaluate lag and prefer authoritative sources when read-after-write is required.

Trying `ldaps://` with an invalid certificate must produce an **explicit error**; never configure trust-all to "make failover work". Nor should you switch `ldaps://` to unencrypted `ldap://` as a temporary workaround.

### When Endpoints Are Not Equivalent

If A manages `dc=example,dc=org` while B manages `dc=another,dc=org`, simply switching connections will not make `findById(Name)` or `LdapTemplate.search` work properly. Route by **naming context** with dedicated sources/templates instead of calling B a "failover" for A.

If A is the writable leader and B is a reader, switching to B for an `Add` will cause business failures. You need dedicated promotion/HA-controller mechanisms, not just a JNDI URL list.

## 14. Health Checks, Observability, and Incident Handling

### Role-Based Health Checks

| Check | Detects | Does NOT prove |
| --- | --- | --- |
| TCP connect to LDAP port | Host/port reachable | Bind works, TLS trusted, schema compatible |
| TLS handshake | Certificate/transport valid per config | User has read/write permissions |
| Service account Bind | Credentials accepted | Node is writable leader or replication caught up |
| Lightweight Search in base DN | Can read needed subtree/attributes | Data is fresh or Modify is permitted |
| Replication health/lag | Sync delay, broken replication stream | Every single entry is consistent |
| Directory writable role check | Node currently accepts writes | Absence of split-brain if HA policy is flawed |
| Trial paged search | Server/control issues a cookie | Cookie survives mid-stream node switches |

With Kubernetes/containers, Java process **liveness** should not depend directly on external LDAP to avoid restart storms. **Readiness** can reflect directory-dependent API unavailability, but must use bounded timeouts and reasonable probe intervals—never opening thousands of extra LDAP connections per minute.

Never use probes that Add/Delete real entries every few seconds in production. Writability should be verified via official directory monitoring/role APIs or operations-approved safe checks.

### Useful Metrics

- Connect success/failure per endpoint, TLS handshake duration, and bind duration.
- LDAP operation latency (P50/P95/P99) by `search`, `lookup`, `bind`, `modifyAttributes`.
- Rates of LDAP result codes `49`, `50`, `51`, `52`, `65`, `68`.
- `CommunicationException`, read timeouts, URL attempt counts, and retries/backoff.
- Pool active/idle/waiters, borrow timeouts, and context invalidations.
- Replication lag/age, leader changes, failover duration, and read-after-write mismatches.
- Count of write workflows with unreconciled `UNKNOWN` outcomes.

Never indiscriminately log passwords, cookies, full user DNs, group memberships, or sensitive attribute values. Prefer correlation IDs, operation types, endpoint roles, result codes, durations, and masked data.

## 15. Runbook for LDAP Disconnections

An operational runbook should follow this sequence:

1. **Locate the failure:** TCP/DNS, TLS certificate, bind/ACL, LDAP server process, pool, or replica lag.
2. **Identify the role:** is the failed endpoint a reader, writer, or distinct naming context? Does the standby node share the same role?
3. **Check timeouts:** are connect/read timeouts and pool waits holding requests too long?
4. **Isolate in-flight operations:** searches can be retried boundedly; writes with lost responses must be marked `UNKNOWN`.
5. **Verify directory-side HA:** is the replacement node ready, has replication caught up, and have writable promotion and fencing finished?
6. **Restore fresh connections:** JNDI URL fallback or VIP/DNS/proxy update; do not assume stale pooled connections self-heal.
7. **Check bind/TLS/schema/ACLs:** never downgrade security or switch to a node serving a different naming context.
8. **Reconcile unknown writes:** read the authoritative source, compare IDs and desired values, and decide conditional retry/compensation.
9. **Check paged-search jobs:** restart sequences that lost connections and deduplicate/reconcile; never continue with old cookies on a new server.
10. **Ramp traffic back gradually:** watch retry storms, pool saturation, replication lag, and readiness.
11. **Planned failback:** old node must rejoin and resync properly in topology before taking traffic again.
12. **Document incident:** user impact, RTO/RPO, count of unknown writes, data requiring audit, and follow-up improvements.

**RTO** is the target time to restore service; **RPO** is the maximum recent data loss acceptable during recovery. Fast failover does not guarantee zero RPO if the directory uses asynchronous replication.

## 16. Testing Failover with a Test Directory

Never intentionally disconnect production LDAP or inject write errors against real user data. Use a test LDAP setup with **two endpoints A/B**, identical `base DN` and schema; when testing replication, configure a real replication topology rather than two isolated servers.

### Minimal Dataset

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=test-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: test-01
cn: Test Person
sn: Person
```

If the base/OU already exists, import only missing entries; do not overwrite existing ones. Both endpoints must hold corresponding data when testing backup reads.

### Test Matrix

| Case | Scenario | Expectation |
| --- | --- | --- |
| **T1 — URL A healthy** | Both A and B available; open new connection | A is typically tried first; query succeeds |
| **T2 — A down before connect** | Stop A before creating initial context | JNDI tries B; search succeeds if B shares the same role |
| **T3 — Both A/B down** | Both endpoints unreachable | Bounded timeout; service does not hang indefinitely |
| **T4 — A dies mid-Search** | Drop connection after request sent | API classifies error/partial result; never returns truncated list as complete |
| **T5 — A dies mid-Modify** | Drop before response returned | Outcome `UNKNOWN`; no blind write retry |
| **T6 — B read-only** | Open context to B then attempt Add on B | Role/permission error surfaced; not treated as a healthy writable connection |
| **T7 — Replica lag** | Write on A, immediately read on B | May observe stale data; verification workflows must use authoritative source |
| **T8 — Stale pool** | Idle contexts point to A, then kill A | Borrow validation evicts broken contexts; measure recovery time |
| **T9 — Invalid TLS** | B has invalid hostname/certificate | Fails safely; never accepts trust-all |
| **T10 — Referral** | LDAP server returns referral to another naming context | `ignore/follow/throw` obeys policy; no credential leak |
| **T11 — Paging** | Node serving pages is killed | Cookie sequence does not continue blindly on B; restarts/deduplicates |
| **T12 — Concurrent traffic** | Many app instances reconnect together | Does not exceed quotas/saturate directory; bounded retries |
| **T13 — Schema/ACL mismatch** | Node B lacks custom attribute or permission | Smoke test catches mismatch; avoids writing invalid data |
| **T14 — Failback** | A returns after B took over | Old node syncs and assumes right role before receiving traffic |

**Important:** tests must assert the **final state** of LDAP entries and the actual endpoints used, not just Java exceptions. Unit tests mocking `LdapOperations` cannot prove physical connection failover, replication, certificates, or paging-cookie validity; integration/fault-injection tests are required.

### Verifying Each Endpoint with `ldapsearch`

Example reading an entry on A:

```bash
ldapsearch -x \
  -H ldaps://ldap-a.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=test-01,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass uid cn sn
```

Repeat against `ldaps://ldap-b.example.org:636`. `-W` prompts for the password interactively and requires trusting the proper CA. Identical results at one point in time **do not prove replicas always sync instantaneously**; test during mutations and network faults.

Query the Root DSE to inspect naming contexts and controls advertised by each server:

```bash
ldapsearch -x \
  -H ldaps://ldap-a.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" \
  -W -b "" -s base \
  namingContexts supportedControl supportedExtension
```

The Root DSE does not indicate which server is the writable leader across all products. Checking writer role/replication lag requires directory-specific administrative/monitoring tools.

## 17. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`setUrls(A,B)` always fails over any operation to B if A dies." | JNDI tries B **when creating a context**; it does not replay in-flight operations |
| "If A dropped before responding, Add definitely wasn't written." | **UNKNOWN**: A may have written while the response was lost |
| "B is reachable on port 636, so B is a standby writer." | Healthy TCP/TLS does not prove role, ACLs, or replication |
| "With replication, reading B right after writing A always sees fresh data." | **Replication lag** can occur |
| "A referral is failover." | Referrals point to another server-returned naming context/URL, not an HA replica |
| "Enabling `setReferral("follow")` is always better." | Carries trust/credential risks, loops, and out-of-scope data |
| "Ignoring `PartialResultException` guarantees complete results." | Referred data partitions may be silently lost |
| "If the pool has idle contexts, connections are healthy." | Idle contexts can be stale and require validation/invalidation |
| "Changing DNS immediately switches all existing connections." | Pools and open TCP sockets have independent lifecycles |
| "With a paged results cookie, you can resume on B." | Cookies may be bound to A's state/connection; must restart/reconcile |
| "JPA `@Transactional` rolls back LDAP writes on failover." | SQL transactions do not cover LDAP operations |
| "Retrying every error improves HA." | Excessive retries cause overload; schema/ACL/credential errors cannot be fixed by retrying |

## 18. Self-Assessment Exercises

**Question 1.** Spring Boot configures two URLs A/B. A already has a connection and dies while processing `ModifyRequest`. Will `LdapTemplate` automatically resend that request to B by default?  
**Answer:** No. JNDI's multi-URL mechanism handles server selection during context creation and does not guarantee replaying in-flight operations. The write outcome may be `UNKNOWN`.

**Question 2.** If A is turned off before a connection is opened, when can JNDI try B?  
**Answer:** When creating a new initial context with a provider URL list containing A then B; JNDI tries the next URL if connecting to the previous URL fails, subject to timeouts and provider behavior.

**Question 3.** Why shouldn't a read-only replica be listed as a fallback URL in a source used for `repository.save`?  
**Answer:** The replica may accept connections yet reject Add/Modify; write failover requires an endpoint with the **writable role** and explicit HA/promotion policies.

**Question 4.** Is `setReferral("follow")` the same as `setUrls(new String[]{"A","B"})`?  
**Answer:** No. `setReferral` handles referrals returned by an LDAP server mid-operation; `setUrls` selects provider endpoints when opening connections.

**Question 5.** Why does retrying `Add uid=mai` after a timeout require reconciliation?  
**Answer:** The server may have created the entry before the response was lost. An unchecked retry can trigger code 68 or conflicts if B has not synced yet.

**Question 6.** A client holds a page-two RFC 2696 cookie and loses connection A. Can it reuse the cookie on B?  
**Answer:** Not by default. Paging sequences require the same underlying connection per Spring LDAP guidance; start a new sequence and reconcile per business logic.

**Question 7.** Should `PartialResultException` from an LDAP continuation referral always be ignored so the API doesn't fail?  
**Answer:** No. Ignoring it can produce incomplete results. Clarify referral policies and completeness requirements.

**Question 8.** Connect timeout is 2 seconds and all 3 URLs are down. Why can the HTTP request still take longer than 6 seconds?  
**Answer:** Trying each URL alone can consume roughly 6 seconds; TLS, bind, read timeout, pool borrow, and application retries add on top.

## 19. Implementation Checklist

- [ ] Known the **role and naming context** of every LDAP URL in `spring.ldap.urls`.
- [ ] Understood that JNDI multi-URL is **context-creation failover**, not in-flight operation replay.
- [ ] Configured connect/read timeouts, bounded pool waits, and overall HTTP/job deadlines.
- [ ] Configured bounded retries/backoff for independent searches; never unconditionally retrying all exceptions.
- [ ] Marked writes with lost responses as `UNKNOWN`; implemented idempotency/reconciliation with an authoritative source.
- [ ] Used read replicas only when lag is acceptable; enforced freshness policies for security-sensitive reads.
- [ ] Avoided listing readers as write fallbacks without proper topology promotion/fencing.
- [ ] Configured `ContextSource`, `LdapTemplate`, and repositories with accurate base DNs, bind credentials, beans/qualifiers, and roles.
- [ ] Avoided confusing **referrals** with failover; deliberately chose `ignore`/`follow`/`throw`.
- [ ] Prevented sending bind credentials to untrusted referral destinations; enforced allowlists/trust boundaries.
- [ ] Avoided "fixing" `PartialResultException` by hiding errors when complete data is required.
- [ ] Enabled pool validation/invalidation; verified DNS/LB behavior, idle contexts, and connection quotas.
- [ ] Prevented reusing RFC 2696 paging cookies after connection drops or node switches.
- [ ] Verified LDAPS/StartTLS and certificate hostnames/CAs on **every endpoint**, with no security downgrades.
- [ ] Verified schema, `objectClass`, ACLs, base DNs, and parent OUs across nodes are compatible.
- [ ] Tested failover before/during/after requests, replica lag, referrals, TLS, pooling, and failback in a **test directory**.
- [ ] Instrumented latency metrics, LDAP error codes, retries, `UNKNOWN` writes, replication health, and recovery runbooks.

## Official Documentation

- [Spring LDAP — Configuration: multiple LDAP URLs, referral handling](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — AbstractContextSource API: setUrls, setReferral, setPooled](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP — LdapTemplate API, PartialResultException](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — Processing the DirContext and paged results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring Boot — LDAP Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Oracle JNDI — Connection Creation and multi-URL failover](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html)
- [Oracle JNDI — LDAP & LDAPS URLs](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/url.html)
- [Oracle JNDI — Referrals in JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html)
- [Oracle JNDI — Manually Following Referrals and security environment](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html)
- [Oracle JNDI — Connection Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)
- [RFC 4511 — LDAPv3 Protocol, result codes and operation behavior](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 3296 — Named Subordinate References in LDAP Directories](https://www.rfc-editor.org/rfc/rfc3296.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html)
- [RFC 4533 — LDAP Content Synchronization](https://www.rfc-editor.org/rfc/rfc4533.html)
