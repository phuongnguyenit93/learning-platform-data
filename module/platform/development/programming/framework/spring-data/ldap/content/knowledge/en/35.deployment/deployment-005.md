# Coordinating Your Application with Directory Replication and Failover

> **Chapter:** Deployment  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services from Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping entries by DN, `objectClass`, and schema, implementing safe CRUD and filters, securing connections, and testing directories.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **replication**, **failover**, **load balancing**, and **high availability (HA)** of an LDAP directory rather than treating them as one single feature.
2. Describe the impact of **replica synchronization lag** on LDAP searches, binds, group memberships, and **read-after-write** scenarios.
3. Understand how multiple LDAP URLs work in `LdapContextSource` and Java JNDI: **trying another URL when creating a context**, without promising safe automatic retries for an in-flight operation.
4. Structure a Spring Boot application using a **read context** and **write context** aligned with the real topology, configuring `LdapTemplate`/repositories so they never accidentally write to a read-only replica.
5. Handle dropped responses during LDAP Add/Modify using **outcome unknown**, idempotency, and state reconciliation against an authoritative source.
6. Design LDAPS connections, timeouts, pooling, health checks, monitoring, and failover drills without leaking data or losing consistency.
7. Identify the limits of **LDAP paging cookies** and LDAP controls when connections switch to another server.

## 1. Replication and Failover Are Two Different Problems

A Java application looking up `uid=linh` via `LdapTemplate` or `LdapRepository` may connect to multiple directory servers. However, “having multiple LDAP servers” is **not enough** to conclude you have HA.

| Concept | Core Question | Role |
| --- | --- | --- |
| **Replication** | How are data changes on node A propagated to node B? | Maintains multiple directory copies for reads/recovery |
| **Failover** | When the current endpoint/node fails, where does the client go? | Restores ability to serve requests |
| **Load balancing** | How are requests/healthy connections distributed across nodes? | Optimizes load and avoids overloading a single node |
| **Consistency** | After writing to A, does B see the new data immediately? | Determines correctness of reads and authorization |
| **High availability (HA)** | Does the service meet SLOs during node/network failures? | Combines topology, routing, monitoring, and recovery procedures |

A system can have replication with **no automatic failover**, or network failover while **standby node data is lagging behind**. A load balancer shifting requests does not mean data is synchronized; a connection pool does not replace replication.

### Two Common Topologies

```mermaid
flowchart LR
  A["Spring Boot / LdapTemplate"] --> W["Writable LDAP endpoint / leader"]
  W -->|"Replicate"| R1["Replica R1"]
  W -->|"Replicate"| R2["Replica R2"]
  A -->|"Optional reads"| R1
  A -->|"Optional reads"| R2
```

**Single writer, multiple readers:** the application sends Add/Modify/Delete requests to the writable endpoint and general searches to replicas. The benefit is offloaded read traffic; the trade-off is that read results may lag behind recent writes.

```mermaid
flowchart LR
  S["Spring Boot"] --> VIP["Directory write VIP / leader selector"]
  VIP --> P1["Provider A"]
  VIP --> P2["Provider B (standby)"]
  P1 <-->|"Replication"| P2
  N["HA controller / operations"] --> VIP
```

**Leader/standby with failover:** an external mechanism outside the application selects which node may accept writes. Even if both servers hold replicated data, **never let both accept writes concurrently** unless the topology is explicitly designed for conflict resolution, network partitions, and fencing.

For example, **OpenLDAP mirror mode** is documented as a write-HA approach, yet **is not unrestricted multi-provider writing**: an external server/proxy/load balancer must decide which node receives writes at any given moment. Other products support different topologies; consult the documentation for the exact directory you deploy.

Source: [OpenLDAP 2.6 Administrator's Guide — Replication](https://openldap.com/doc/admin26/replication.html).

## 2. What Does Directory Replication Synchronize?

An LDAP directory stores **entries**, **DNs**, **attributes**, **objectClass**, and auxiliary metadata according to the server's implementation. Replication ships changes so a replica can return search results closely matching the source node.

Example on the writer node:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
description: Support
```

The application sends an LDAP Modify to set `description: Backend`. Shortly afterward, a reader node may still return `Support`.

```text
Time T0:  Writer  description=Support
          Replica description=Support

Time T1:  Writer  description=Backend  ← Modify succeeded
          Replica description=Support  ← not yet caught up

Time T2:  Writer  description=Backend
          Replica description=Backend  ← replication complete
```

**Read-after-write on a replica is not automatically guaranteed.** If one HTTP request updates data successfully and the next request immediately reads from a lagging replica, the UI may show the stale value even though the write succeeded.

### Selected Replication Terms in OpenLDAP

OpenLDAP `syncrepl` implements directory synchronization (LDAP Sync) with modes including:

- **`refreshOnly`:** the consumer periodically polls for updates; data arrival timing depends on the sync schedule and load.
- **`refreshAndPersist`:** the consumer performs an initial sync and then maintains a live update stream while connected; still requires handling errors, catch-up, and network conditions.
- **Replication cookie** in `syncrepl`/RFC 4533 tracks consumer sync progress; it is **not** the LDAP Simple Paged Results cookie (RFC 2696).
- **Partial/fractional replication:** a consumer may receive only a subset of entries/attributes. Thus, missing `mail` on a reader does not necessarily mean the source lacks `mail`.

With Active Directory, 389 Directory Server, or other directory products, node selection, replication metadata, permissions, and conflict resolution **are not identical to OpenLDAP**. Your application must know the behavior of the **actual product and topology** instead of assuming “every LDAP server is eventually consistent in the exact same way.”

Source: [OpenLDAP 2.5/2.6 — syncrepl and replication](https://www.openldap.org/doc/admin25/replication.html), [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533.html).

## 3. Different Read Types Have Different Consistency Requirements

Not every LDAP query needs the exact same freshness.

| Scenario | Is Reading a Replica Suitable? | Consequence of Stale Data |
| --- | --- | --- |
| Name/email directory for autocomplete | **Possibly** | Old name/email appears briefly |
| Headcount reports, group statistics | **Depends on goal** | Delayed counts or cross-node inconsistency |
| Displaying data just edited by the user | **Usually should read from the written source** | UI says “saved” yet renders the old value |
| Checking groups to grant access | **Requires high caution** | Revoked permissions may still apply on a lagging replica |
| Checking locked/disabled account status | **Requires clear security policy** | A locked account may still appear active |
| Login/bind with a newly changed password | **Depends on identity architecture** | Replica has not yet received the password/policy change |
| Verifying an Add/Modify whose response was lost | **Prefer authoritative source** | A lagging replica tricks the client into thinking the write never happened |

Common approaches:

1. **Application-layer read-your-writes:** after a write, verify/confirm by reading through the **authoritative write endpoint** rather than an arbitrary replica.
2. **Short-lived sticky routing:** a business flow is routed to the same authoritative node per directory/load-balancer design.
3. **Explicitly documented eventual consistency:** for general directories, the UI can tolerate short propagation delays with appropriate expectations and messaging.
4. **Product-specific version/sync tokens:** when comparing progress, use replication metadata/CSNs/tokens supported by the product; never compare timestamps across machines with unaligned clocks and draw firm conclusions.

**Note:** a load-balanced URL like `ldap-write.example.org` can still change backends during failover. Calling “the same hostname” **does not strictly guarantee the same physical node** before and after a leader switch. Around cutover windows, reconcile using business state, authoritative node identity, or directory-specific guarantees.

## 4. What Multiple LDAP URLs in Spring/JNDI Actually Do

Spring LDAP's `LdapContextSource` extends `AbstractContextSource`, which provides:

```java
LdapContextSource source = new LdapContextSource();
source.setUrls(new String[] {
    "ldaps://ldap-a.example.org:636",
    "ldaps://ldap-b.example.org:636"
});
source.setBase("dc=example,dc=org");
```

`setUrls(String[])` configures **multiple LDAP servers**. The Java JNDI LDAP provider tries URLs **in order when creating an initial context**; if connecting to the first server fails, it tries the next URL. This is **connection-creation failover**, not an algorithm that load-balances requests across nodes.

**Never infer that:**

- An in-flight `SearchRequest` on node A will seamlessly migrate mid-call to node B if A disconnects.
- A `ModifyRequest` that failed due to a dropped response definitely did not write; server A may have already applied it.
- The second URL is a writable replica with matching schema, ACLs, credentials, or up-to-date data.
- An LDAP connection pool will instantaneously discard every old connection and open fresh ones to a healthy node.
- DNS/VIP failover ensures every new request hits a node in the same state without checks.

Sources: [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html), [`AbstractContextSource.setUrls` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html), [Oracle JNDI — Connection Creation](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html).

### Spring Boot Example Using Multiple URLs for the Same Role

When two nodes are **equivalent in purpose** (for example, the same tier of read replicas):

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

Spring Boot configures `LdapContextSource` from `spring.ldap.*` when matching dependencies/auto-configuration are present. The URL list above **does not** create two separate template beans; it remains one source with fallback URLs. URL ordering and retry when opening a context are governed by JNDI.

**Never put a read-only reader as a fallback URL for a writer** if the service calls `bind`/`modifyAttributes`. A successful TCP/LDAPS handshake to a reader does not mean Add/Modify requests are permitted; the application may receive `unwillingToPerform`, `insufficientAccessRights`, or a referral depending on the server.

### Timeouts When Using Multiple URLs

Java JNDI defines environment properties:

| Property | Meaning | Example |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | Limit for establishing one LDAP connection | `"2000"` (ms) |
| `com.sun.jndi.ldap.read.timeout` | Limit for waiting on an LDAP response | `"5000"` (ms) |

If `connect.timeout=2000ms` and 3 URLs are unreachable, trying each URL can take roughly **3 × 2 seconds**, before accounting for bind, TLS, application-layer retries, and other steps. This is only an example of a **timeout budget**, not an absolute wall-clock guarantee.

In Spring Boot, these values can be passed into the JNDI environment via configuration depending on your version, or set directly when building `LdapContextSource`:

```java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap-read-a.example.org:636");
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(Map.of(
    "com.sun.jndi.ldap.connect.timeout", "2000",
    "com.sun.jndi.ldap.read.timeout", "5000"
));
```

This snippet illustrates configuration **before the source is initialized**; the application still needs bind credentials, truststore setup, bean lifecycle management, and secret handling. Choose finite connect/read timeouts, and set an **overall HTTP/job deadline** so chained retries do not hang requests indefinitely.

Docs: [Oracle — Creating LDAP Connections](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html), [Oracle — LDAP Read Timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html).

## 5. Separating Read/Write Endpoints in Spring Boot When Topology Requires It

In a **single-writer, multiple-reader** deployment, one default `ContextSource` cannot express the routing policy: writes must go to the leader/writable endpoint, while non-sensitive searches can read replicas.

You can define **two `ContextSource` + `LdapTemplate` pairs** so the service layer chooses explicitly.

### 5.1. Externalized Configuration

Example `application.yml`:

```yaml
app:
  directory:
    base: "dc=example,dc=org"
    read-urls:
      - "ldaps://ldap-read-a.example.org:636"
      - "ldaps://ldap-read-b.example.org:636"
    write-urls:
      - "ldaps://ldap-write-vip.example.org:636"
    read-bind-dn: "${LDAP_READ_BIND_DN}"
    read-bind-password: "${LDAP_READ_BIND_PASSWORD}"
    write-bind-dn: "${LDAP_WRITE_BIND_DN}"
    write-bind-password: "${LDAP_WRITE_BIND_PASSWORD}"
```

Meaning:

- `read-urls`: nodes serving **read-only** directory access.
- `write-urls`: endpoints guaranteed by the directory/HA layer to **route to the writable node**. This list may contain a single VIP hostname, or multiple URLs **all valid for the writer role** under your policy.
- `read-bind-dn` and `write-bind-dn`: **two separate least-privilege accounts**, avoiding giving search requests administrative privileges.
- Inject secrets via environment/secret manager. Never commit real passwords in YAML.
- Do not declare duplicate `spring.ldap.base` if you manually configure sources using `app.directory.base`; unify on one mechanism so the base DN is never appended twice.

These hostnames are examples, not real directory addresses. Across Kubernetes/VM environments, verify DNS, load balancers, firewalls, and certificates for every endpoint.

### 5.2. Binding Properties in Spring Boot

Spring Boot 3.x or compatible versions can bind `@ConfigurationProperties` onto a Java record:

```java
package com.example.directory.config;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.directory")
public record DirectoryTopologyProperties(
        String base,
        List<String> readUrls,
        List<String> writeUrls,
        String readBindDn,
        String readBindPassword,
        String writeBindDn,
        String writeBindPassword
) {}
```

Validate these settings as **non-empty** at startup; you can add Bean Validation for the URL `List`, `base`, DNs, and bind credentials. Values read from config are a **configured URL list**, not HTTP user input.

### 5.3. Defining Two Explicit `LdapTemplate` Beans

```java
package com.example.directory.config;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(DirectoryTopologyProperties.class)
public class DirectoryTopologyConfiguration {

    @Bean("readContextSource")
    LdapContextSource readContextSource(DirectoryTopologyProperties p) {
        return createSource(
            p.readUrls(), p.base(), p.readBindDn(), p.readBindPassword()
        );
    }

    @Bean("writeContextSource")
    LdapContextSource writeContextSource(DirectoryTopologyProperties p) {
        return createSource(
            p.writeUrls(), p.base(), p.writeBindDn(), p.writeBindPassword()
        );
    }

    @Bean("readLdapTemplate")
    LdapTemplate readLdapTemplate(
            @Qualifier("readContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("writeLdapTemplate")
    LdapTemplate writeLdapTemplate(
            @Qualifier("writeContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    private static LdapContextSource createSource(
            List<String> urls, String base, String bindDn, String password) {

        if (urls == null || urls.isEmpty()) {
            throw new IllegalArgumentException("LDAP URL list is empty");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrls(urls.toArray(String[]::new));
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false); // Do not stack JNDI native pooling.
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source; // Spring invokes afterPropertiesSet for @Bean.
    }
}
```

**Wiring warning:** defining two `LdapContextSource` and two `LdapTemplate` beans may cause Spring Boot's LDAP auto-configuration to **back off** due to bean conditions. You can no longer assume an unqualified `@Autowired LdapTemplate` is unique. Inject explicitly in services:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPeopleService {
    private final LdapTemplate reader;
    private final LdapTemplate writer;

    public DirectoryPeopleService(
            @Qualifier("readLdapTemplate") LdapTemplate reader,
            @Qualifier("writeLdapTemplate") LdapTemplate writer) {
        this.reader = reader;
        this.writer = writer;
    }

    // Search directory via reader;
    // Create/modify/critical verification via writer.
}
```

With Spring Data LDAP repositories, `@EnableLdapRepositories` provides `ldapTemplateRef` to select **a specific template**. For example, if a repository has both read and write methods and must route every call to the writable endpoint:

```java
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@EnableLdapRepositories(
    basePackages = "com.example.directory.repository",
    ldapTemplateRef = "writeLdapTemplate"
)
class DirectoryRepositoryConfiguration {}
```

**Do not assume a repository automatically splits `findByUid` to reader and `save` to writer.** One repository binds to **one template**. To separate read/write routing, build services using distinct templates or separately configured repositories/adapters, taking care not to scan the same repository twice and trigger duplicate beans.

Compare manual `@EnableLdapRepositories` usage in Spring Boot with your version's auto-scanning behavior. If your app only uses one directory endpoint and needs no routing split, keeping Spring Boot auto-configuration simple is easier to maintain.

Sources: [Spring Boot — LDAP Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap), [Spring Data LDAP — `@EnableLdapRepositories.ldapTemplateRef` API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html).

## 6. Business Example: Write Then Read on the Authoritative Endpoint

If the app just updated an employee's `description`, **do not blindly use a reader replica for immediate confirmation**.

```java
package com.example.directory.service;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DescriptionService {

    private final LdapTemplate writer;

    public DescriptionService(
            @Qualifier("writeLdapTemplate") LdapTemplate writer) {
        this.writer = writer;
    }

    public String setAndReadDescription(String uid, String description) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        writer.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description))
        });

        return writer.lookup(
            dn,
            (AttributesMapper<String>) attrs -> {
                var attr = attrs.get("description");
                return attr == null ? null : (String) attr.get();
            }
        );
    }
}
```

This reduces the risk of **reading from a lagging replica**. Still, `setAndReadDescription` issues **two LDAP requests**. If the write VIP switches leaders between those two calls, the new backend might lag or the second operation might fail. Do not interpret this method as an ACID transaction; strict consistency needs explicit guarantees from the directory and HA layer.

**Input note:** this snippet assumes the service already validated `uid` and `description` against business rules. `LdapNameBuilder` safely builds DNs when `uid` contains special characters; search filters require separate escaping (`LdapQueryBuilder`). Never take attribute names, base DNs, or endpoints directly from user requests.

## 7. Failover Timing Matters

Suppose the application wants to run `Add uid=mai`. Failover can happen **before**, **during**, or **after** the request:

```mermaid
sequenceDiagram
    participant A as Spring application
    participant W as Writer A
    participant B as Writer B (standby)
    A->>W: LDAP Add uid=mai
    W->>W: Entry may already be saved
    W--xA: Connection lost before response
    Note over A: Add outcome is UNKNOWN
    A->>B: Check state after controlled failover
    B-->>A: May not have received replica update yet
    Note over A,B: Never conclude write did not happen from a lagging replica read
```

| Failure Timing | Known State | Recommended Behavior |
| --- | --- | --- |
| Cannot open connection to A | `Add` was never sent on that context | May try opening a connection to URL B **if B is valid for writes** |
| Context opens but bind fails | Insufficient permissions/auth; not automatically a failover case | Inspect credentials, certificate, policy, and node role |
| Connection drops **during** Add/Modify | **UNKNOWN**: request may have been applied | Read authoritative state; handle idempotency |
| Received LDAPResult `success (0)` | Responding node confirmed completion | Does not mean other replicas received the change |
| Received LDAPResult error code | Operation failed per returned code | Handle specific code; never retry all errors blindly |
| Writer switched while replication lags | New node may miss latest updates | Follow leader promotion, fencing, and reconciliation policy |

**Distinguish success from HA cluster durability:** LDAPResult success confirms the operation on the responding server. Durability across total node loss depends on directory replication and HA policy; **never infer that success from one server means commit across every replica**.

### Never Retry Writes Blindly

Example failure after `Add`:

```text
1. Writer A receives Add uid=mai and commits it.
2. TCP breaks before A sends the Modify/Add response to Java.
3. Java does not know the outcome.
4. If retrying Add on B:
   - May get entryAlreadyExists (68) if B already sees the entry.
   - May create a conflict if B has not seen it yet and topology permits writes.
   - Cannot distinguish from transport exception alone.
```

Similarly, adding `member=<DN>` to a group twice can trigger LDAP error 20 (`attributeOrValueExists`). `Modify REPLACE` with the same value appears idempotent for final state, yet audit/change logs might not suppress duplicate entries.

For critical writes, prefer states **`CONFIRMED / REJECTED / UNKNOWN`** over binary “success/failure” derived from exceptions. On `UNKNOWN`, **never automatically replay the request to another URL** before checking data and verifying the active writer role.

## 8. Java: Representing UNKNOWN Outcomes for Reconciliation After Network Errors

The code below illustrates classifying the outcome of a `ModifyRequest`. **It does not attempt to provide distributed transactions.**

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
public class SafeDescriptionWriter {

    public enum Status { CONFIRMED, UNKNOWN }

    private final LdapTemplate writer;

    public SafeDescriptionWriter(
            @Qualifier("writeLdapTemplate") LdapTemplate writer) {
        this.writer = writer;
    }

    public Status replaceDescription(String uid, String target) {
        if (uid == null || uid.isBlank()
                || target == null || target.isBlank()) {
            throw new IllegalArgumentException(
                "uid and description must have values");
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

            return Status.CONFIRMED; // Server returned LDAP success.
        } catch (CommunicationException ex) {
            // Lost response: do not assume the update rolled back.
            // Production systems should record the workflow for reconciliation.
            return Status.UNKNOWN;
        }
    }
}
```

`CommunicationException` is a typical transport error. In production, also account for timeouts and wrapper exceptions from pools/networking; **do not** catch every `RuntimeException` and treat it as a retryable network failure. `SchemaViolationException`, `NoPermissionException`, `NameAlreadyBoundException`, etc., have distinct causes and remedies.

At the business layer, when `UNKNOWN` is returned:

1. Persist the workflow ID, target DN, desired value, and pending-reconciliation status durably per privacy policy; never store passwords/secrets.
2. Identify the **properly fenced, currently authorized writer** endpoint—never use a random reader as the source of truth.
3. Read the entry by stable DN/ID and compare with the target. If a newly promoted node is lagging, wait/check replication status before deciding.
4. If the target state is already reached, mark complete; if modified concurrently by someone else, do not overwrite blindly.
5. If a retry is needed, use a conditional operation where supported (such as LDAP Assertion Control), cap retries/backoff, and log an audit trail.
6. If the outcome remains indeterminate, transition to **manual intervention** rather than creating duplicate accounts or memberships.

**Never read a replica immediately after failover to conclude an Add did not happen**, because replication may still be catching up. When leader A is permanently lost and it is unclear whether updates replicated, rely on RPO policy, audit records, and directory/HA platform reconciliation.

## 9. Replication Does Not Solve Multi-Entry Transactions

Suppose a Java request runs:

1. Create entry `uid=mai,ou=people,...`.
2. Add `uid=mai` to `member` of `cn=developers,ou=groups,...`.
3. Write an audit record to PostgreSQL.

Each LDAP operation has its own outcome. If step 1 succeeds and step 2 fails after failover, **the created user can still exist**. Replication propagates completed operations; **it does not roll back the overall workflow**.

- Per RFC 4511, **attribute changes within a single `ModifyRequest` on one entry apply atomically**.
- Adds/Modifies across multiple entries have **no native atomicity** in core LDAPv3.
- Spring LDAP offers **compensating transactions** depending on setup, which are **client-side compensations**, not equivalent to RDBMS ACID transactions—especially when the server or network fails.
- RFC 5805 defines an experimental LDAP transaction extension, usable only if both server and client support it. Never assume JPA `@Transactional` covers LDAP.

In practice, design a **multi-step workflow** with idempotency keys, checkpoints, safe retries, and conditional compensation. If user creation succeeds and group linking fails, recovery may be needed—but never blindly delete the entry if another process might already use that account.

## 10. Connection Pools Can Mask Failover

`LdapTemplate` typically borrows a context from `ContextSource` per operation. If `PooledContextSource` wraps the source, physical connections may still point to node A even after routing/DNS/VIP changes.

Diagram:

```text
Service
  └── LdapTemplate
        └── PooledContextSource
              ├── Connection #1 → node A (idle, just died)
              ├── Connection #2 → node A (in flight)
              └── Connection #3 → node B (newly opened)
```

When node A fails:

- An in-flight context can throw `CommunicationException`; for writes, the outcome is **uncertain**.
- Idle contexts pointing to node A become stale. Simply seeing `idle > 0` in pool metrics does not prove they work.
- The pool needs **borrow/idle validation** and invalidation on non-transient errors.
- Recovery requires opening **fresh connections to the valid endpoint**, though if the write VIP has not finished leader promotion, the pool cannot infer which node holds write authority.

Spring LDAP provides `org.springframework.ldap.pool2.factory.PooledContextSource` backed by **Apache Commons Pool 2** and `DefaultDirContextValidator`. Example for **Spring LDAP 4.1+**:

```java
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

public PooledContextSource createPool(ContextSource target) {
    PoolConfig poolConfig = new PoolConfig();
    poolConfig.setMaxTotal(12);
    poolConfig.setMaxTotalPerKey(6);
    poolConfig.setMaxWaitMillis(2_000L);
    poolConfig.setBlockWhenExhausted(true);
    poolConfig.setTestOnBorrow(true);
    poolConfig.setTestWhileIdle(true);
    poolConfig.setTimeBetweenEvictionRunsMillis(60_000L);

    PooledContextSource pool =
            new PooledContextSource(target, poolConfig);
    pool.setDirContextValidator(new DefaultDirContextValidator());
    return pool;
}
```

**Version compatibility:** on Spring LDAP 3.3/4.0, the constructor is typically `new PooledContextSource(poolConfig)` followed by `setContextSource(target)`. Do not copy the 4.1 `(ContextSource, PoolConfig)` constructor into older versions. Ensure `org.apache.commons:commons-pool2` is on the classpath for Pool 2.

These limits are illustrative and must be tuned to application instance count, directory connection quotas, reader/writer counts, and real load. `DefaultDirContextValidator` performs a lightweight search; verify that the bind identity can read the base used by the validator.

**Never pool per-user binds carelessly:** pooling service-account searches vs. contexts authenticating with varying per-user DNs/passwords carry very different security risks. Native JNDI `setPooled(true)` also has limitations with **StartTLS** and connection security state. Always enforce LDAPS/StartTLS per policy, validate certificates, and track connection lifecycles.

Sources: [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html), [`PooledContextSource` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html), [Oracle — JNDI Pooling Caveats](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html).

## 11. Paged Searches and Controls Across Node Switches

Applications reading many entries can use RFC 2696 **Simple Paged Results Control**. The server issues a **cookie** so the client can request the next page. Spring LDAP explicitly notes that the cookie requires subsequent searches to **stay on the same underlying connection**.

Example:

```text
Page #1: Connection A → Replica R1 → cookie-1
Page #2: Connection A → Replica R1 → cookie-2
Page #3: Node R1 dies, connection A drops
           └── Cannot assume cookie-2 works on Replica R2
```

Notes:

- `PagedResultsControlExchangeDirContextProcessor` (Spring LDAP 4.1+) or `PagedResultsDirContextProcessor` (older lines) manages request/response controls.
- `SingleContextSource.doWithSingleContext(...)` keeps the same physical connection across the entire paging loop.
- If the connection breaks mid-sequence, **do not pass the old cookie to another URL as if it were a numeric offset**. Per application policy, restart the search from the beginning, deduplicating by stable DN/ID and handling concurrent data changes.
- If using Pool 2 with request controls, check `MutablePooledContextSource` so context wrappers allow setting request controls. **A mutable pool does not replace `SingleContextSource`**.
- Multi-page iteration is not a transactional snapshot; data can mutate during the scan, and another replica may lag or hold a different entry set.

Therefore, **failover mid-pagination requires restart/reconciliation**, not merely switching URLs. Never store raw paging cookies across long-lived HTTP sessions hoping the next request borrows the exact same pooled LDAP connection.

Docs: [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html), [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).

## 12. Consistent TLS, DNS, Referrals, and Identity Across Endpoints

A multi-URL LDAP configuration is only safe when every endpoint meets the same standards:

### Encrypted Connections

- **LDAPS `ldaps://...:636`** or StartTLS depending on environment; never send bind passwords over plaintext LDAP on untrusted networks.
- Certificates must be verified against the **actual hostname used by the client**, CA chain, and TLS policy. When an LB/VIP switches backends, the presented certificate must remain valid for that endpoint.
- With multi-record DNS, do not treat a quick IP change as flushing old connections: pools, JVM DNS caches, and idle connections have independent lifetimes.
- Bind accounts, passwords, and ACLs must work on **every candidate endpoint**. A reader missing search permissions will not be fixed by retries.
- If TLS terminates at a load balancer, clarify where plaintext is exposed and whether mTLS or re-encryption continues to the backend; never assume end-to-end encryption without checking.

### Schema and DIT

An `inetOrgPerson` entry requires `cn` and `sn` from `person`. Every node used by the app must share compatible schemas/DITs and policies; if one node lacks a custom attribute type or auxiliary class, `@Entry`/`LdapTemplate.bind`/`repository.save` behavior can diverge after failover.

Differences in **base DN** matter just as much. With `spring.ldap.base=dc=example,dc=org`, DNs passed to templates are typically relative:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();
```

If node B stores data under a different suffix, switching URLs alone will not fix relative DNs. Likewise, a server may replicate only a single subtree or a subset of attributes.

### Referrals

LDAP referrals can direct clients to another server/naming context. This is a **directory naming/partitioning mechanism**, not equivalent to HA node failover. When enabling automatic referral chasing, carefully verify credential forwarding, trust, and domain boundaries; **never let the app forward bind secrets automatically to untrusted endpoints** returned in an untrusted referral response. Configure `java.naming.referral`/Spring LDAP per organizational security policy.

## 13. Liveness, Readiness, and Topology-Aware Health Checks

Checking that “TCP port 636 opens” **does not prove** an LDAP node can serve business traffic correctly.

| Check | Can Detect | Cannot Prove |
| --- | --- | --- |
| TCP/TLS handshake | Reachable port, partial TLS configuration | Schema, ACLs, replication, or write authority |
| Service account bind | Identity and password accepted | Reader freshness or writer leadership |
| Lightweight search under base DN | Target subtree/attributes readable | Write capability or complete replication sync |
| Writable role check | Node accepts writes per product status | Absence of split-brain if HA layer is misconfigured |
| Replication health/lag | Whether consumer is catching up | Correctness of all business data |
| Test-server LDAP paging | Server accepts control and connection | That entire sequences survive failover |
| Read-back of newly written entry | Anomalies in read-after-write | Absence of concurrent updates/node switches |

### Recommendations for Container/Kubernetes Environments

- Application **liveness** should not depend tightly on external LDAP: if the directory blips, restarting every application pod simultaneously can flood LDAP on startup.
- **Readiness** can reflect directory-dependent serving status: keep bind/search/role checks **lightweight, timed out**, and short-cached/throttled so health probes do not create load.
- If an API has **read-only** and **critical write** capabilities, consider distinguishing “read degraded” vs. “write unavailable” rather than reporting full health when the writer is down.
- Never run a **write probe** that creates/deletes real entries on every health check. In production, rely on official role/health interfaces from the directory or HA controller.
- Load balancers/leader selectors need health checks that distinguish **writable leader** from **read replica**, rather than picking servers solely on TCP reachability.

**Not every service must keep running unboundedly when the directory is lost:** enforce finite timeouts, circuit breakers where appropriate, bounded concurrent reconnects, clear business errors, and backpressure.

## 14. Signals to Observe in Production

A Spring Data LDAP application should monitor:

| Category | Metric or Signal | Why It Matters |
| --- | --- | --- |
| **Connectivity** | Bind success/failure, TLS handshakes, connect timeouts | Detects failing endpoints |
| **Latency** | p50/p95/p99 `search`, `bind`, `modifyAttributes` | Spots network/server/index slowdowns |
| **Results** | LDAP result codes `32`, `49`, `50`, `51`, `52`, `65`, `68` | Separates data, credential, ACL, and overload errors |
| **Pool** | `getNumActive()`, `getNumIdle()`, `getNumWaiters()`, borrow timeouts | Detects leaks/exhaustion after failover |
| **Replication** | Replication lag/age, stream health, product backlog/CSN | Assesses reader staleness and RPO |
| **Failover** | Failure detection time, writer promotion time, leader switch frequency | Tracks SLO compliance |
| **Consistency** | Read-after-write mismatches, unknown outcomes, reconciliation backlog | Measures business correctness, not just network uptime |
| **Security** | ACL anomalies, failed binds, certificate expiration | Prevents silent security downgrades during incidents |

**Never log passwords, token/cookie values, full user DNs, or sensitive group memberships indiscriminately.** Log correlation IDs, operation types, sanitized endpoint/role names, error codes, durations, and masked metadata. Monitoring accounts must follow least privilege.

### RTO and RPO

- **RTO (Recovery Time Objective):** acceptable service recovery duration after an outage.
- **RPO (Recovery Point Objective):** acceptable data loss or missing recent updates upon recovery.

In directory failover, **a low RTO does not imply zero RPO**. A rapidly promoted standby writer may still miss the latest changes if replication is asynchronous prior to returning success. Verify actual values against configuration and real drills; never label a system “zero data loss” merely because it has two servers.

## 15. Runbook for Losing the LDAP Writer

A runbook should separate technical steps from business decisions:

1. **Determine scope:** is writer node A down or only app-to-A networking? Are readers still healthy? Are TLS/certificates affected?
2. **Stop unconditional write retries:** mark unacknowledged write requests `UNKNOWN` and preserve workflow state.
3. **Assess replication state:** has standby B caught up with A? If not, which records differ and need reconciliation?
4. **Fencing/quorum:** ensure old node A **cannot keep accepting writes** once B is promoted. Prevent split-brain and DN/attribute conflicts.
5. **Switch writable endpoint:** update VIP/DNS/proxy or directory policy. Verify LDAPS certificates, bind permissions, schema, base DN, and run a lightweight check on B.
6. **Recover application connections:** evict stale contexts or trigger validation, watch pools/readiness, and maintain reconnect limits and timeouts.
7. **Reconcile UNKNOWN writes:** check by stable identifier on the authoritative node, not just a lagging replica; verify groups, OUs, and `MUST`/`MAY` attributes.
8. **Re-open traffic gradually:** run controlled read/write checks on test data, monitor error codes and lag; do not launch all batch jobs at once before replicas stabilize.
9. **Planned failback:** when A recovers, never restore A as writer until it has resynced and passed fencing checks.
10. **Post-incident review:** record outage duration, any write loss, replication lag, health check effectiveness, pooling behavior, and improvements.

**A runbook does not replace directory-side HA design.** Leader election, schema replication, conflict handling, fencing, and RPO enforcement are shared responsibilities between the application team and the identity infrastructure team.

## 16. Pre-Deployment Test Matrix

Never test by shutting down an LDAP server serving live users. Use a test directory with at least two nodes and a replication topology matching production; populate `inetOrgPerson` entries with valid `cn`/`sn`/`uid` and parent OUs.

| Case | Execution | Expectation / What to Measure |
| --- | --- | --- |
| **T1 — Baseline** | Read/write against healthy writer/readers | DNs, schema, ACLs accurate; records replicate |
| **T2 — Writer unreachable before connect** | Shut down first endpoint in valid **writable** list | JNDI tries next URL on context creation; never picks read-only replica |
| **T3 — Writer lost mid-Modify** | Drop network after server may have processed write | Application marks `UNKNOWN`; no blind retry |
| **T4 — Replication lag** | Write to writer, read reader immediately before sync | Stale read observed; verification routed to authoritative node |
| **T5 — Promotion** | Promote leader from A to B | B has writable role, A is fenced, zero split-brain |
| **T6 — Failback** | Restore node A after B received writes | A catches up to B before becoming eligible for role |
| **T7 — Stale pool** | Kill node holding idle connections | Validation/invalidation detects broken contexts |
| **T8 — LDAP paging** | Kill node mid RFC 2696 cookie sequence | Sequence stops, restarts/reconciles; never reuses old cookie on another node |
| **T9 — TLS/CA** | Configure mismatched cert hostname on standby | Fails cleanly without disabling hostname verification |
| **T10 — Permission/schema drift** | Replica misses an attribute type or matching ACL | Health/smoke checks detect the drift |
| **T11 — Bind/auth** | Rotate password/revoke permissions; measure lag and caches | Defined policy handles stale authentication/authorization |
| **T12 — Concurrency** | Multiple clients create the same DN around failover | Avoids conflicting accounts; reconciles by identity |
| **T13 — Timeout budget** | Simulate 3 unreachable URLs + exhausted pool | HTTP/job honors overall deadline without hanging |
| **T14 — Observability** | Run failover drill and inspect metrics | Observable RTO/RPO and visibility into `UNKNOWN` requests |

Tests must assert **actual final directory state**, not just Java exceptions. Unit tests mocking `LdapOperations` validate routing/exception logic, yet cannot verify replication lag, TLS handshakes, physical connection failover, or leader promotion; integration/fault-injection tests are mandatory when relying on HA.

### Verifying an Entry on Each Test Node

Use OpenLDAP client tools to read each replica with a dedicated **read-only** account:

```bash
ldapsearch -x -H ldaps://ldap-read-a.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn sn description
```

Repeat with `ldaps://ldap-read-b.example.org:636` after changing the hostname. `-W` prompts interactively for the password; verify certificates/trust before testing. **Never treat identical results at one point in time as proof that replication will never lag**; test during active writes, node outages, and catch-up.

### Verifying Capabilities on Root DSE

`supportedControl`, `supportedExtension`, and `namingContexts` may be published on the Root DSE:

```bash
ldapsearch -x -H ldaps://ldap-read-a.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base supportedControl supportedExtension namingContexts
```

Results help compare capabilities across nodes; **they do not prove a node is the writable leader**. To check writer role, use the directory's admin/monitoring interface or an authorized safe verification check on the test directory. `ldapsearch` alone does not verify write capability.

## 17. Common Operational Issues

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Two LDAP URLs configured yet failover is slow | JNDI tries URLs sequentially and waits for each connect timeout | Tune connect timeout, remove dead endpoints from config, enforce total deadline |
| App still hits dead node A | Pool retains old contexts, DNS/LB still routes to A, connections not evicted | Enable validation on borrow; inspect LB/DNS/idle lifetimes |
| Search after Modify returns old data | Read hit an unsynced replica | Read-after-write on authoritative endpoint or document consistency delay |
| `NoSuchObject (32)` on failover | Replica lacks entry, partial subtree replication, or different base | Check replication scope/lag, DIT, and ACLs |
| `objectClassViolation (65)` only on B | Schema or custom attribute rules differ | Align schema/DIT content rules; test before promotion |
| `insufficientAccessRights (50)` after node switch | Differing ACLs, bind identities, or account replication | Check permissions on every endpoint; never use admin accounts as a fix |
| `entryAlreadyExists (68)` after retrying Add | Prior request succeeded or DN taken concurrently | Reconcile identity instead of blindly re-adding |
| `SSLHandshakeException` on standby | Wrong cert chain/hostname/truststore | Fix certificates; never downgrade TLS |
| Paging cookie fails after node switch | Did not stay on same connection/session | Restart paged sequence and deduplicate per policy |
| Group membership or account lockout takes effect slowly | Stale replica or auth caching | Route security-sensitive reads properly / adjust cache policy |
| Active pool connections spike during outage | Retry storm, context leaks, or hung LDAP searches | Cap retries/concurrency, set timeouts, and enable pool validation |
| Writer B receives requests but returns `unwillingToPerform` | B is not promoted yet, still read-only, or policy blocks writes | Verify leader role; never route writes to a reader |
| Two writers accept writes and conflict | Failover lacked fencing or network split occurred | Halt writes; investigate topology/merge per directory platform |
| App restarts continuously when LDAP is down | Liveness depends on external endpoint | Decouple liveness/readiness and apply graceful degradation |

## 18. Real-World Scenarios and Self-Assessment Questions

### Scenario A — Saved, Yet UI Still Displays Old Data

The application calls `writeLdapTemplate.modifyAttributes(...)`, receives success, then calls `readLdapTemplate.lookup(...)` and gets the old `description`. Should it automatically retry the write?

**Approach:** No. This is likely replication lag. Check the authoritative write endpoint, replication delay, ensure reads use the right role, and review read-after-write semantics. Retrying the write does not fix replication lag and can create duplicate audit events.

### Scenario B — Writer Dies While Adding a User

The application sends `Add uid=mai`, TCP resets, and no LDAPResult arrives. Reader B returns “DN not found.” Can we assume the Add never happened?

**Approach:** No. The request may have succeeded on writer A without reaching B yet; mark `UNKNOWN` and reconcile after recovery/promotion. Never recreate the DN on B without leader/consistency checks and identity reconciliation.

### Scenario C — Spring LDAP Configured with Multiple URLs

A service has `setUrls(["ldaps://a", "ldaps://b"])`. When A drops mid-query, does the API automatically move the running query to B?

**Approach:** No guarantee. The URL list selects an endpoint at connection creation time; an in-flight operation can still fail. Retrying a read-only search may be allowed with caps/backoff; a write with unknown outcome requires dedicated handling.

### Scenario D — Using a Pool with Paging

After page #1, the context returns to the pool. Page #2 borrows a different connection and the server rejects the cookie. What is the fix?

**Approach:** Wrap the entire paging loop in `SingleContextSource.doWithSingleContext`; if using pooled request controls, consider `MutablePooledContextSource` as supported by your version. If the node dies mid-sequence, restart/reconcile instead of sending the cookie to another node.

### Scenario E — Two Masters Exist; Is It Safe?

An organization runs two mutually replicating writer nodes without a leader/fencing mechanism. When connectivity between them drops, both nodes accept `Add uid=linh`. Is this proper HA?

**Approach:** Not enough. Check whether multi-provider topology resolves conflicts, naming rules, split-brain, vectors/CSNs, and recovery policies. If running single-active mirror mode, a selector/fencing mechanism must ensure only one writable node serves writes at any time.

## 19. Production Readiness Checklist

- [ ] Maintain a **writer/reader/standby** topology diagram and know which endpoints genuinely accept writes.
- [ ] Distinguish replication from failover and load balancing; define RTO/RPO.
- [ ] Understand your directory's real consistency/read-after-write guarantees.
- [ ] For multiple LDAP URLs, understand that JNDI tries URLs on context creation and does not safely retry in-flight operations.
- [ ] Never configure a read-only replica as a writable fallback without valid promotion.
- [ ] Use explicit qualifiers for read/write `ContextSource`/`LdapTemplate` or `ldapTemplateRef` on repositories.
- [ ] Never assume a Spring Data LDAP repository automatically routes reads and writes per method.
- [ ] Configure connect/read timeouts, overall deadlines, bounded retries/backoff, connection quotas, and retry-storm protection.
- [ ] Mark timed-out/unacknowledged LDAP writes `UNKNOWN`, with reconciliation/idempotency before retrying.
- [ ] Verify schema, parent DNs, objectClasses, ACLs, bind accounts, and base DNs across every node.
- [ ] Properly configure LDAPS/StartTLS, certificate/trust chains, hostname verification, and referral policies.
- [ ] Enable pool validation/invalidation; avoid improper per-user bind pooling or native pooling with StartTLS.
- [ ] Keep RFC 2696 paging cookies on the same connection; plan restart/reconciliation if failover happens mid-scan.
- [ ] Separate liveness, readiness, and role health checks; avoid write probes that leave junk data.
- [ ] Track LDAP latency, pool metrics, replication lag, unknown outcomes, leader switches, and sanitized audit logs.
- [ ] Rehearse writer loss before/during/after requests, standby promotion, failback, and split-brain against a **test directory**.
- [ ] Define ownership for reconciliation and incident escalation when RPO is breached.

## References

- [Spring LDAP — Configuration and multiple LDAP URLs](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — `AbstractContextSource` API (setUrls, base, pooling)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring Boot — LDAP Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Spring Data LDAP — @EnableLdapRepositories.ldapTemplateRef](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html)
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — Processing DirContext and paging](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — SingleContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html)
- [Oracle JNDI — Connection Creation, URL failover, and connect timeout](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html)
- [Oracle JNDI — LDAP Read Timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html)
- [Oracle JNDI — Pooling and StartTLS](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)
- [OpenLDAP Software 2.6 Administrator's Guide — Replication/Mirror Mode](https://openldap.com/doc/admin26/replication.html)
- [OpenLDAP Software — syncrepl (refreshOnly, refreshAndPersist)](https://www.openldap.org/doc/admin25/replication.html)
- [RFC 4511 — LDAPv3 Protocol, LDAPResult, and atomic Modify](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4513 — LDAP Authentication and Security](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533.html)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
