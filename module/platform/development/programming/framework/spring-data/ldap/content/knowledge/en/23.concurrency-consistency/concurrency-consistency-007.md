# Replication Lag and Reading Back After Writes

> **Chapter:** Concurrency and Consistency  
> **Module:** SPRING_DATA_LDAP — accessing LDAP with Spring Data LDAP, mapping hierarchical entries to Java objects, querying via `LdapRepository`, and operating with `LdapTemplate`.

An application can call `LdapTemplate.modifyAttributes(...)` successfully and yet immediately afterward read **the old value**. One key cause is a multi-server LDAP deployment: the write operation was accepted at node A, while a subsequent read request was routed to node B, which has not yet received or applied the update via **replication**.

Example:

~~~text
12:00:00.000  LDAP A receives Modify mail=lan.new@example.org → success
12:00:00.020  API reads from LDAP B → mail=lan.old@example.org
12:00:00.180  LDAP B applies the change from A
12:00:00.220  API reads from LDAP B → mail=lan.new@example.org
~~~

These timestamps are **purely illustrative**, not a guarantee that LDAP replication completes within 220 ms. Actual propagation time depends on topology, directory product, network, load, replication state, failover, and write conflicts. This lesson focuses on designing **read-after-write** behavior in Spring Data LDAP applications, distinguishing **replica lag** from DN/schema/ACL/cache bugs, testing, and operations.

## 1. Foundational Concepts

| Concept | Meaning | What Must Not Be Inferred |
|---|---|---|
| **Write acknowledgement** | The LDAP server handling the operation returned success | All replicas hold the new data |
| **Replication** | Mechanism transferring/synchronizing data across directory servers | Every server updates instantaneously |
| **Replication lag** | Delay between a change and a replica observing/applying that change | A fixed upper wait bound across all systems |
| **Stale read** | A read returning an older state than a known committed change | Definitely caused by replication; may stem from cache or wrong query |
| **Read-after-write** | A read performed after a write | Naturally observes the new value on any node |
| **Read-your-writes** | A session sees changes it made itself | `LdapTemplate` guarantees this across all replicas |
| **Monotonic reads** | Once a newer state is observed, subsequent reads do not revert to an older state | Random load balancing satisfies this automatically |
| **Eventual consistency** | Replicas converge when the system is stable and replication succeeds | Convergence within a fixed SLA even when replication fails |

LDAP defines the Search, Add, Modify, Delete, and ModifyDN protocol operations. **Multi-server replication models depend on the directory product and deployment configuration**. OpenLDAP, Active Directory, and other directories do not necessarily share the same topology, metadata, conflict resolution, or ordering guarantees.

In this lesson, **writer** refers to the endpoint accepting the write under consideration; **replica/reader** refers to an endpoint that may not yet have observed that change. Do not assume every directory follows a single-writer model: some systems allow multiple servers to accept writes.

## 2. A Typical Scenario with Spring Data LDAP

Initial entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
mail: lan.old@example.org
~~~

The API updates the email and returns HTTP `204 No Content` once LDAP A returns success. The browser sends a GET right after the PUT; the backend routes the read to LDAP B, which still holds stale data:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Spring Boot API
    participant A as LDAP A / writer
    participant B as LDAP B / replica

    C->>API: PUT /people/lan, new email
    API->>A: LDAP Modify mail=lan.new@example.org
    A-->>API: success
    API-->>C: 204 No Content
    C->>API: GET /people/lan
    API->>B: LDAP Search / Lookup
    B-->>API: mail=lan.old@example.org
    API-->>C: 200, old email
    A-->>B: Replication occurs
    C->>API: GET /people/lan later
    API->>B: LDAP Search / Lookup
    B-->>API: mail=lan.new@example.org
    API-->>C: 200, new email
~~~

**There is no contradiction between the two responses:** the Modify succeeded on the write-handling node, while another node did not yet have the new state.

However, when stale data appears, do not immediately jump to concluding replication is slow. The write and read might target different DNs, use wrong filters, omit `mail` in projections, hit service-account ACL restrictions, or read from an application cache.

## 3. Topology Strongly Determines Lag

Common directory topologies:

| Topology | Where Writes Go | Where Reads Go | Key Concerns |
|---|---|---|---|
| **Single node** | One backend | Same backend | No inter-replica lag, but still has caching and concurrent writes |
| **Single writer, multiple readers** | A | B/C or A | Stale reads on B/C |
| **Multi-writer** | A or B | A/B/C | Both lag and conflicting writes can occur |
| **LDAP proxy/load balancer** | Through router | Through router | Same hostname does not prove same backend |
| **Multi-site / WAN** | Regional node | Local node per site | Replication lag, partitions, referrals, and complex failover |

~~~mermaid
flowchart TD
    APP["Spring Boot / Spring Data LDAP"]
    W["LDAP Writer A"]
    LB["Read load balancer"]
    B["LDAP Replica B"]
    C["LDAP Replica C"]

    APP -->|"Modify / Add / Delete"| W
    APP -->|"Search / Lookup"| LB
    W -->|"Replication"| B
    W -->|"Replication"| C
    LB --> B
    LB --> C
~~~

In this topology, even when Spring Boot has **a single** `LdapTemplate` bean, different reads can hit different nodes if `ContextSource` lists multiple URLs or connects to a proxy. A connection pool may hold a connection to one backend, yet does not automatically turn subsequent requests into a read-your-writes session.

**Things to verify in your deployment environment:** which servers allow writes, which URLs reach which backends, whether proxy/DNS load balancing is present, how failover behaves, and which nodes actually lie on the replication path.

## 4. Distinguishing Replication Lag from Caching Layers

A GET request passes through many layers:

~~~text
HTTP client
  -> Application service / cache
  -> Repository or LdapTemplate
  -> ContextSource / connection pool
  -> DNS / proxy / LDAP endpoint
  -> Directory backend / replication state / ACL
~~~

Symptoms that look identical at the API surface can have very different root causes:

- **Replica lag:** the writer already has the new data, while a direct read on B does not.
- **Application cache:** both A and B are updated, yet the API returns an old cached entry.
- **Pooling or routing:** instance 1 connects to A while instance 2 connects to B; some requests still read stale data.
- **Wrong search base or scope:** an entry moved into a child OU, while a `ONELEVEL` query only searches directly under the parent OU.
- **Projection/ACL:** LDAP results omit `mail` even though the entry stores it.
- **Concurrent write:** another actor updated `mail` again after your operation.
- **Referrals and naming contexts:** the request was actually executed by an unexpected backend.

To diagnose accurately, record **DN, attribute, actual endpoint, bind identity, search base, scope, timestamp, and correlation ID** carefully while avoiding logging credentials or sensitive user information.

## 5. What Does a Successful LDAP Modify Guarantee?

Example writing one attribute on an entry:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ldapTemplate.modifyAttributes(
        personDn,
        new ModificationItem[] {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute(
                            "mail", "lan.new@example.org"))
        });
~~~

`personDn` is a `Name` relative to the `ContextSource` base in this example.

If the LDAP server returns success and Spring LDAP throws no exception, you can conclude **the node handling the operation processed the request per its LDAP contract**. Do not automatically assume:

1. All replicas have applied the Modify.
2. All searches through a load balancer can see the new value.
3. Application/Spring Security caches have been invalidated.
4. All service accounts have permission to read the new value.
5. No subsequent write occurred afterward.
6. Downstream systems or group memberships have converged.
7. Subsequent reads will never revert to older data.

A single-entry LDAP Modify is atomic across its list of modifications by protocol, yet that is distinct from **synchronous replication across multiple nodes**. LDAP does not automatically provide a transaction spanning all entries, all replicas, and external applications merely because Modify returned success.

## 6. Choosing a Consistency Contract Before Designing the API

Not every feature needs the same consistency guarantee:

| Business Flow | Reasonable Requirement | Design Direction |
|---|---|---|
| Profile edit screen | After saving, display the saved data | Read-back from the write source or verified read-your-writes mechanism |
| Employee directory report | Tolerates agreed staleness | Read from replicas and monitor lag |
| Create account then assign permissions | Usually requires verifying new data before next step | Route through writer/coordinator flow with explicit verification |
| Revoke permissions from a group | Propagation lag creates a security risk | Appropriate consistency and cache invalidation policy |
| Move DN/RDN | Consumers must observe new location in time | Multi-step migration, reference updates, monitoring |
| Background data sync | Tolerates eventual consistency with deadline and reconciliation | Queue/job, bounded polling, policy-driven retries |

Three concepts to keep distinct:

**Read-your-writes:** after client A modifies data, GETs within the same flow see A's change. Achievable when reading from a **verified writer endpoint**, though not guaranteed automatically in multi-writer setups or behind proxies.

**Monotonic reads:** once a client observes a newer version, subsequent GETs must not return an older version. Alternating across replicas B and C with differing lag can violate this. Enforcing it requires pinning a sufficiently fresh endpoint/source or using properly designed read-session metadata.

**Eventual reads:** clients may see stale data temporarily, and the application documents that behavior clearly. Never promise a maximum propagation time without server SLAs and real measurements.

## 7. Three Ways to Read Back After Writing

| Read Approach | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|
| **Read from writer A itself** | A currently returns the expected value | B/C have converged |
| **Read via load-balanced URL** | The backend chosen for that request returned the expected value | All readers are consistent |
| **Read directly from B, C sequentially** | Those probed nodes saw the value at probe time | Other nodes or subsequent reads will always match |

One critical detail: **using the same `LdapTemplate` does not guarantee hitting the same backend**. If the URL points to a proxy, `LdapContextSource` configures multiple URLs, or pooling/failover switches connections, writes and reads can take different paths.

When a system needs read-your-writes, use a **deliberately routed read path** to a source satisfying the requirement. Even a hostname like `ldap-primary.example.org` is insufficient proof if it actually fronts a traffic-splitting proxy.

## 8. Configuring Two LdapTemplates for Separate Read and Write Roles

A clean design configures **two explicit `ContextSource` beans**: writer and replica. This is not mandatory for every Spring Data LDAP application, but clarifies endpoint roles.

Example `application.yml`:

~~~yaml
app:
  ldap:
    writer-url: ${LDAP_WRITER_URL}
    replica-url: ${LDAP_REPLICA_URL}
    base: ${LDAP_BASE_DN}
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`app.ldap.*` are **custom application-defined keys**, not Spring Boot properties that automatically instantiate two LDAP templates.

~~~java
package org.example.directory;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryTopologyConfig {

    @Bean("writerContextSource")
    public LdapContextSource writerContextSource(
            @Value("${app.ldap.writer-url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String dn,
            @Value("${app.ldap.bind-password}") String password) {
        return source(url, base, dn, password);
    }

    @Bean("replicaContextSource")
    public LdapContextSource replicaContextSource(
            @Value("${app.ldap.replica-url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String dn,
            @Value("${app.ldap.bind-password}") String password) {
        return source(url, base, dn, password);
    }

    @Bean("writerLdapTemplate")
    public LdapTemplate writerLdapTemplate(
            @Qualifier("writerContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("replicaLdapTemplate")
    public LdapTemplate replicaLdapTemplate(
            @Qualifier("replicaContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    private static LdapContextSource source(
            String url, String base, String dn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(dn);
        source.setPassword(password);
        source.setPooled(false);
        // @Bean lifecycle calls afterPropertiesSet() on the returned bean.
        return source;
    }
}
~~~

Prerequisites for applying this:

- Each URL must actually point to a **node with the matching role**; property names do not force an LDAP server to accept reads/writes as desired.
- `source.setPooled(false)` in the example disables native JNDI pooling, not every type of Spring LDAP pooling. Pooling can be configured separately; **pooling does not guarantee consistency**.
- With multiple `ContextSource` beans, Spring Boot / repository autoconfiguration may require explicit bean/repository wiring because default bean resolution becomes ambiguous.
- If multiple replicas must be checked, define multiple endpoints or node-discovery logic rather than a single `replicaLdapTemplate`.
- Production LDAP URLs must use LDAPS/StartTLS with certificate verification, and secrets must be injected securely.
- If readers only perform Search/Read, evaluate a **lower-privilege service account** instead of reusing the writer account with modification rights.
- Verify that proxies, referrals, or failover do not route both sources to the same or wrong backend.

The example uses Java 17 and matching Spring LDAP APIs; dependency versions must align with your project's Spring Boot BOM.

## 9. Service for Intentional Writes and Read-Backs

Example service changing an employee's email under `ou=people` and providing **two separate read methods**:

~~~java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonMailDirectoryService {

    private final LdapTemplate writer;
    private final LdapTemplate replica;

    public PersonMailDirectoryService(
            @Qualifier("writerLdapTemplate") LdapTemplate writer,
            @Qualifier("replicaLdapTemplate") LdapTemplate replica) {
        this.writer = writer;
        this.replica = replica;
    }

    public void changeMail(String uid, String newMail) {
        if (newMail == null || newMail.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }

        writer.modifyAttributes(
                personDn(uid),
                new ModificationItem[] {
                    new ModificationItem(
                            DirContext.REPLACE_ATTRIBUTE,
                            new BasicAttribute("mail", newMail))
                });
    }

    public String mailFromWriter(String uid) {
        return readMail(writer, uid);
    }

    public String mailFromReplica(String uid) {
        return readMail(replica, uid);
    }

    private static String readMail(LdapTemplate template, String uid) {
        return template.lookup(
                personDn(uid),
                (AttributesMapper<String>) attrs -> {
                    Attribute attr = attrs.get("mail");
                    if (attr == null || attr.size() == 0) {
                        return null;
                    }
                    if (attr.size() != 1) {
                        throw new IllegalStateException(
                                "Ambiguous LDAP mail values");
                    }
                    Object value = attr.get();
                    if (!(value instanceof String text)) {
                        throw new IllegalStateException(
                                "Expected LDAP String for mail");
                    }
                    return text;
                });
    }

    private static Name personDn(String uid) {
        if (uid == null
                || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
~~~

With `spring.ldap.base` or `app.ldap.base=dc=example,dc=org`, `personDn("lan")` is the **relative** DN `uid=lan,ou=people`. Never pass a full DN including the base suffix into an `LdapTemplate` expecting base-relative names.

`mail` is an optional attribute under the `inetOrgPerson` schema. The mapper returns `null` if the attribute is absent, yet **null does not prove replication lag**: ACLs/projections or an entry that never had an email can also cause it. The example enforces a single `mail` value per API contract; for multi-valued attributes, use `getAll()`.

Exercise the flow:

~~~java
service.changeMail("lan", "lan.new@example.org");

String writerValue = service.mailFromWriter("lan");
String replicaValue = service.mailFromReplica("lan");

// Writer may already be updated; replica may still be stale.
// If replication is very fast, both may return the new value.
~~~

Do not write a test that **mandates** observing a stale read on the first check. To exercise stale-read retry branches deterministically, use a fake service or an environment with controllable replication lag.

## 10. Reading Back from the Writer: When Is It Enough, and When Is It Not?

Reading back from **the endpoint that received the write** can support UX like "save and immediately display updated info":

~~~mermaid
sequenceDiagram
    participant UI as UI
    participant API as API
    participant W as LDAP Writer
    participant R as LDAP Reader

    UI->>API: PUT new email
    API->>W: Modify
    W-->>API: success
    API->>W: Lookup same DN
    W-->>API: new email
    API-->>UI: Return writer-verified data
    Note over R: Replica may still be out of sync
~~~

It **does not** prove reader B has seen the new data. Nor does it stop another client from modifying the entry right after the writer returned success. If the API reads back a different value, a concurrent write may have occurred; you cannot conclude the previous Modify rolled back.

If the writer becomes unreachable after Modify succeeds, the system enters an **unknown outcome for the readback step**. Separate verification errors from write errors; never falsely report "write failed" and cause the client to blindly replay a side-effecting write.

## 11. Waiting for Replica Convergence with Bounded Polling

When a workflow must confirm that a specific replica sees a new value, you can use **repeated reads with a finite timeout**. The snippet below is suited for integration tests or orchestration jobs, not for blocking high-traffic HTTP requests:

~~~java
import java.time.Duration;

public final class ReplicaConvergenceProbe {

    private ReplicaConvergenceProbe() {
    }

    public static void awaitMail(
            PersonMailDirectoryService service,
            String uid,
            String expected,
            Duration timeout) throws InterruptedException {

        long deadline = System.nanoTime() + timeout.toNanos();

        while (true) {
            String actual = service.mailFromReplica(uid);

            if (expected.equals(actual)) {
                return;
            }

            if (System.nanoTime() >= deadline) {
                throw new AssertionError(
                        "Replica did not show expected value in time");
            }

            Thread.sleep(100L);
        }
    }
}
~~~

Usage in a test with a pre-prepared entry:

~~~java
service.changeMail("lan-test", "lan.test2@example.org");
ReplicaConvergenceProbe.awaitMail(
        service, "lan-test", "lan.test2@example.org",
        Duration.ofSeconds(10));
~~~

**`10 seconds` is merely an illustrative parameter, not an LDAP SLA.** Measure your actual directory server and environment to choose deadlines, and configure separate connection/read timeouts.

Limitations of this code:

1. It waits until it **observes** the expected value. If another request updates the email again, the probe may miss the intermediate value; a separate versioning or coordination strategy is needed.
2. Network, ACL, TLS, or wrong base-DN errors still throw exceptions and **are not treated as replication lag**.
3. In a Modify of an existing entry, failing to find the DN may indicate query error, entry move, or severe replication anomaly; classify it rather than silently ignoring it.
4. `Thread.sleep` ties up a thread. In high-concurrency production systems, use a background job, scheduler, or async mechanism with a deadline.
5. Polling too aggressively loads LDAP; add **backoff and jitter** at scale.

A timeout only means **the expected data was not observed before the deadline**, not that the write failed or replication will never complete.

## 12. Disciplined Backoff, Timeouts, and Retries

When thousands of requests write concurrently, polling every 100 ms floods readers and degrades the system further. A sample polling schedule:

~~~text
Attempt 1: after ~100 ms
Attempt 2: after ~200 ms
Attempt 3: after ~400 ms
Attempt 4: after ~800 ms
... cap and total deadline decided by the application
~~~

Add jitter so multiple clients do not send requests in lockstep. Do not treat those numbers as rigid constants; tune delays based on measured lag, load, and user requirements.

**Read retries** to observe convergence differ from **write retries**. When a Modify loses its connection after sending, we may not know whether the server executed it. If blindly retrying write operations:

- For `REPLACE_ATTRIBUTE` with the same value and no other writers, the effect can be nearly idempotent.
- For `ADD_ATTRIBUTE` of a value already added, the server may return `attributeOrValueExists (20)`.
- For `REMOVE_ATTRIBUTE` of a value already deleted, the server may return `noSuchAttribute (16)`.
- For `Add` of a new entry, a retry may hit `entryAlreadyExists (68)`.
- For `ModifyDN`, source or destination may have changed between attempts.

Therefore, verify the current state and business semantics before retrying writes. **Reading from a lagging replica is not a reliable way to determine whether a previous write succeeded.**

## 13. Add, Modify, Delete, Rename: Each Operation Exhibits Different Stale Effects

| Operation | What a Lagging Replica May Return | Consequence |
|---|---|---|
| **Add entry** | New DN does not exist yet | Client thinks creation failed and retries Add |
| **Modify attribute** | Old value | UI or workflow acts on stale data |
| **Delete entry** | Deleted entry still appears | UI thinks delete failed; old permissions may remain visible |
| **ModifyDN/rename** | Old DN still present, new DN absent | Broken lookups and stale DN references |
| **Add `member` to group** | Group lacks new member | Permissions not yet visible in group searches |
| **Remove `member` from group** | Old member still present in results | Can delay permission revocation |
| **Change password** | Authentication against another node sees old state | Login anomalies during replication |

For password or security-attribute changes, **never verify by reading `userPassword`**, as it may be hidden/hashed and risks credential leakage. Test authentication using dedicated test accounts, TLS, and attempt limits to avoid account lockouts.

For `groupOfNames.member`, LDAP often stores user DNs as values; if a user is simultaneously renamed to a new OU, replication lag and stale DN references are **two distinct issues**. Never assume the directory automatically updates all referencing DNs after ModifyDN.

## 14. Concurrent Writes Are Distinct from Replication Lag

Two clients updating the same attribute concurrently:

~~~text
T0: Client A reads mail=old@example.org
T1: Client B reads mail=old@example.org
T2: Client A Modify mail=a@example.org -> success
T3: Client B Modify mail=b@example.org -> success
T4: Client A reads back from writer -> mail=b@example.org
~~~

At T4, the unexpected value came from **a newer write**, not from A being rejected or a lagging replica. Readback helps **detect discrepancies**, not **prevent** lost updates.

Solutions depending on requirements:

- Use `ModificationItem`s targeting exact attributes instead of `repository.save(...)` on partially loaded entities that might drop other attributes.
- When true optimistic concurrency is needed, consider LDAP **Assertion Control** (RFC 4528) or a server-supported compare-and-swap mechanism. Conditions must be applied **inside the write operation itself**.
- If multiple writers edit the same entry, coordinate per identity or implement proper conflict resolution.
- A "read version → compare in Java → Modify" sequence is not atomic because of the gap between read and write.

Operational attributes such as `modifyTimestamp`, `entryCSN`, or USN metadata can be informative, yet are not automatically a **global version token** usable across every server/replica. Verify server semantics, scope, resolution, and suitability for server-side write conditions.

## 15. Does a Spring Data LDAP Repository Guarantee Read-Your-Writes?

A repository:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

can create/read entities via `@Entry` ODM mapping. Yet after:

~~~java
repository.save(person);
List<DirectoryPerson> found = repository.findByUid(uid);
~~~

you cannot conclude the result is guaranteed fresh across all replicas. The repository still uses the configured **`ContextSource` and LDAP endpoint**. If traffic routes through proxies/replicas, read-after-write semantics do not change automatically.

Also remember `save(...)` follows specific ODM semantics; whether `null` Java fields or unloaded collections alter server attributes must be tested explicitly. A stale result may stem from replication, or equally from entity mapping, projections, schema, or caching.

In projects with multiple `ContextSource` beans, never let repositories pick an unintended default source; configure beans/templates explicitly according to your Spring Data LDAP version's capabilities.

## 16. Permission Caching and Spring Security LDAP

Group updates on an LDAP writer may **not appear immediately** in group searches against a reader:

~~~text
Admin removes member=uid=lan,... from cn=developers on writer
        ↓
Replica B still has old member
        ↓
Spring Security LDAP reads groups from B
        ↓
User may still receive authorities from the old group
~~~

There is also another layer: application sessions/JWTs/authorization caches may retain authorities from before the group update even after LDAP replicas converge.

For **granting access**, lag makes permissions appear delayed. For **revoking access**, lag can become a serious security exposure because old privileges remain usable temporarily.

Define clearly:

1. Source of truth for permissions and how authorities are computed.
2. Policy for verifying group updates, reading from the writer when necessary.
3. Refresh/invalidation mechanisms for sessions, tokens, or authorization caches.
4. Maximum revocation propagation window acceptable to the business.
5. Testing covering both LDAP group state and HTTP access control.

Never equate "replication finished" with "every active login session has updated permissions".

## 17. Diagnosis: Lag, ACL, Base DN, or Cache?

| Symptom | Hypothesis | Diagnostic Check |
|---|---|---|
| Writer updated, replica B stale | Replication lag | Query each endpoint directly; inspect replication status |
| Both writer and B stale after success | Wrong entry/attribute or another write | Cross-check DN, operation logs, concurrency |
| `mail` not returned | ACL or projection | Request attribute explicitly; inspect bind identity |
| One pod returns stale GET, another fresh | Different cache/pool/URL config | Inspect per-instance routing, revisions, connections |
| B updated, yet browser sees old data | Application/UI cache | Check TTLs, cache invalidation, client caching |
| Old DN still appears on B after rename | Replication has not applied ModifyDN | Read writer and B; check old and new DNs |
| `ONELEVEL` query misses child OU | Wrong scope | Verify `ONELEVEL`/`SUBTREE` and search base |
| One replica lags indefinitely | Replication backlog/partition | Inspect server/network monitoring |
| `insufficientAccessRights (50)` | Missing ACL | Investigate permissions; do not retry like lag |
| `invalidCredentials (49)` | Wrong secret or bind DN | Check credential rotation; avoid rapid retries |
| `unavailable (52)` / timeout | Server/network unreachable | Dedicated timeout/failover/recovery handling |
| Reads fresh then reverts to stale | Routing across unevenly lagged replicas | Pin read source / define monotonic read policy |

A reliable comparison must use **the exact same bind identity, base, scope, filter, and projection**, varying only the target endpoint. Changing accounts or read permissions invalidates direct comparisons.

## 18. Monitoring Replication Lag via Observable Metrics

An application can define:

~~~text
t_write_ack    = timestamp when LDAP writer returns success
t_replica_seen = first time probe on B observes expected value/version

observed_visibility_delay = t_replica_seen - t_write_ack
~~~

This measures **observed visibility delay**, not necessarily the exact instant the server applied replication: if polling every 500 ms, data may have updated well before the probe saw it. Results are also affected by network, scheduling, caching, and routing.

Metrics worth tracking:

| Signal | Meaning |
|---|---|
| Write success/error per node | Confirms write target and operation status |
| Visibility delay per replica | Time until updates become visible at a specific endpoint |
| Probes exceeding deadline | Detects prolonged lag |
| Search/Modify latency, timeouts | Separates slow queries from replication lag |
| Connection pool active/idle/wait | Detects resource exhaustion |
| Replication backlog/queue/errors | Server-side directory health |
| Stale result rate | Frequency of pre-convergence reads |
| Multi-writer conflict count | Contention from concurrent writes |
| ACL, bind, schema, and cache errors | Distinguishes other failures from replication lag |

Metric names are application-defined; **do not assume Spring LDAP emits all of these metrics out of the box**.

Some directories expose operational metadata like OpenLDAP's `entryCSN`/`contextCSN` or Active Directory's per-DC USN. **Never blindly compare metadata values across different products or treat `modifyTimestamp` as a global version.** Consult server documentation for how replication metadata and ACLs work.

## 19. Meaningful Testing for Replication

Java unit tests cannot prove real replication timing. Use three test tiers:

| Test Tier | Goal | Infrastructure |
|---|---|---|
| **Unit tests** | Retry/backoff/deadline, error classification, endpoint selection | Fake service / mock writer & reader |
| **Single-directory integration tests** | Modify exact DN, schema, ACLs, and mapper | One test LDAP server |
| **Replication integration tests** | Cross-node read-after-write, convergence, and timeouts | **At least two LDAP endpoints with real replication** |

Suggested test procedure:

1. Stand up a test LDAP setup with writer A and replica B, verifying they are truly two separate backends.
2. Load a valid `inetOrgPerson` entry with `cn` and `sn` under `ou=people`.
3. Wait until the initial fixture is visible on B before modifying the attribute.
4. Call Modify on A with a new `mail` **unique to the test run**.
5. Read from A and verify the expected data appears.
6. Immediately read from B, noting either the old **or** new value may appear.
7. Use bounded polling to verify B converges within the test deadline.
8. Test controlled partitioning or paused replication on B; the probe must time out cleanly.
9. Test Create/Delete/ModifyDN and group membership if used by your domain.
10. Clean up fixtures and ensure tests are repeatable independently.

Example integration test building on the service from section 9:

~~~java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class ReplicaVisibilityIntegrationTest {

    @Autowired
    private PersonMailDirectoryService service;

    @Test
    void mailEventuallyAppearsOnReplica()
            throws InterruptedException {

        String uid = "replica-fixture";
        String email = "replica-v2@example.org";

        // Precondition: fixture exists on A and B,
        // replication is configured and healthy.
        service.changeMail(uid, email);

        assertEquals(email, service.mailFromWriter(uid));

        ReplicaConvergenceProbe.awaitMail(
                service, uid, email, Duration.ofSeconds(10));

        assertEquals(email, service.mailFromReplica(uid));
    }
}
~~~

This is an illustrative test: it requires a test environment/credentials, fixture, and two real endpoints. `Duration.ofSeconds(10)` is not an SLA. If the LDAP server syncs instantaneously during a run, the test still passes validly: it tests **eventual visibility**, without requiring a stale read to be observed.

To test a "two stale reads followed by a fresh read" sequence deterministically, use a scripted fake reader in unit tests. To measure real replication lag, use a multi-node test environment.

## 20. Manually Inspecting Individual Endpoints with ldapsearch

Use the same bind DN and entry DN to compare:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap-writer.example.org:636 \
  -D "uid=svc-directory,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn mail modifyTimestamp
~~~

On replica B:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap-reader-b.example.org:636 \
  -D "uid=svc-directory,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn mail modifyTimestamp
~~~

`-W` prompts for the password, avoiding exposing passwords on the command line or shell history. `modifyTimestamp` is an operational attribute that may not be returned by default or may be hidden by ACLs. Both commands must connect **directly to the two separate backends**; going through a shared load balancer invalidates the comparison.

If both A and B differ from what the application returns, inspect application caches, credentials, base DNs, and projections before blaming replicas. If A and B themselves disagree, investigate server-side replication status.

## 21. Runbook When the System Returns Stale Data

**Before rolling out replica reads:**

- Inventory writers, readers, proxies, connection pools, schemas, and replication paths.
- Classify which business flows need read-your-writes and which tolerate eventual consistency.
- Verify reader ACLs, search bases, scopes, and schema consistency.
- Measure baseline visibility delay with test entries, never sensitive production records.
- Define timeouts, backoff, failover policy, and circuit-breaker thresholds for reader traffic.
- Assess impacts on Spring Security LDAP and authorization/session caches.

**When receiving a report of stale GET after PUT:**

1. Confirm whether the write actually returned success or had an ambiguous timeout outcome.
2. Read from the writer endpoint and record the current state.
3. Read directly from the suspected reader using the same bind identity and filter.
4. Inspect caches, pools, per-instance configuration, and load balancers.
5. Check DN, base, scope, schema, ACLs, and concurrent writes.
6. Inspect replication queues, network health, and server errors.
7. If unconverged and within the agreed deadline, perform bounded read retries.
8. If lag exceeds thresholds, pause traffic to the affected read path or route consistency-sensitive reads to the writer if permitted.
9. Never auto-retry side-effecting writes without first determining the outcome.
10. If permission revocation is affected, trigger security procedures and out-of-band privilege refreshes.

**During prolonged replica partitions:** do not wait indefinitely or crank up aggressive polling. Prioritize protecting the directory writer from overload, shed unhealthy readers, and communicate data freshness accurately.

## 22. Common Misconceptions

- **"Modify succeeded means all replicas are updated."** False; only the node handling the request is confirmed.
- **"Same `LdapTemplate` means same backend."** False if `ContextSource` or a proxy fans out traffic.
- **"Same URL always hits the same LDAP server."** False if the URL fronts a load balancer.
- **"Missing attribute means replica lag."** Could be projection, ACLs, or schema.
- **"Waiting one second is enough for all replication."** There is no universal SLA; measure and monitor.
- **"Reading the writer after writing proves replicas converged."** False.
- **"Re-reading solves lost updates."** False; conditional writes or dedicated coordination are required.
- **"`modifyTimestamp` is a cross-directory version number."** False; operational metadata has strict limits.
- **"Once the replica updates the group, all tokens have new permissions."** False; authorization layers may cache separately.
- **"Retrying a write after timeout is always safe."** False; the prior operation's outcome may be unknown.
- **"One test LDAP server is enough to test replication."** False; multiple endpoints or lag simulation for retry logic are required.
- **"Lag and LDAP timeouts are the same bug."** False; network timeouts and unconverged replica state require different diagnostics.

## 23. Practice Exercises

**Scenario:** a Spring Boot application using SPRING_DATA_LDAP updates user `mail` under `ou=people`. The setup has writer A and replica B. Users occasionally see their old email right after saving.

Carry out against an **isolated test directory**:

1. Diagram the topology from API to writer, reader, proxy, `ContextSource`, and pools.
2. Provision two replicating LDAP endpoints and verify the URLs actually reach distinct nodes.
3. Create a valid `inetOrgPerson` entry and wait for it to appear on both A and B.
4. Configure two separate `LdapTemplate` beans; use `@Qualifier` to inject the right one.
5. Use `modifyAttributes(...)` to update `mail` on A.
6. Read back from A and B, recording values and timestamps without assuming B is always slow.
7. Implement bounded retries against B with a deadline, separating connection/ACL errors from stale values.
8. Simulate a slow or partitioned B; verify the loop terminates cleanly after the deadline.
9. Write a unit test with a fake reader returning stale twice then fresh; confirm backoff does not loop infinitely.
10. Explain why read-your-writes from A can coexist with non-monotonic reads across B and C.
11. Simulate two clients changing email concurrently and propose a lost-update prevention strategy.
12. Add/remove a group `member` value in a test and observe delayed role updates caused by replicas or caches.
13. Propose HTTP contracts for a profile edit screen versus an eventual-consistency reporting API.
14. Define metrics for observed lag, error rates, timeouts, and writer-fallback thresholds.
15. Write a runbook for "PUT succeeded, GET returned stale data" without logging credentials or personal info.

**Completion criteria:** the learner identifies write vs. read paths, understands success does not imply instant replication, implements targeted readbacks and bounded timeouts, distinguishes lag from mapping/ACL/cache bugs, and writes multi-node tests.

## 24. Summary and References

**In Spring Data LDAP, a successful write on node A and visibility of the new data on replica B are two separate events.** `LdapRepository` and `LdapTemplate` use the configured `ContextSource`; they do not provide synchronous replication guarantees on their own.

A simple mental model:

~~~text
WRITE succeeds at LDAP A
        |
        +--> READ A: verifies value at the write source
        |
        +--> READ B: may still return stale data
                    |
                    +--> Replication completes per actual topology
                    |
                    +--> READ B: observes new data
~~~

If the business flow requires **read-your-writes**, read from a sufficiently fresh source or use a verified consistency mechanism. When **eventual consistency** is acceptable, define clear API contracts, measure visibility delay, use bounded retries with deadlines, and distinguish replication lag from ACL/cache/network/concurrent-write issues. For groups and access control, account for both replication **and** security caches.

References:

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, repositories, LDAP operations.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, lookup/search/modify, pooling, and configuration.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): LDAP bind, group search, and authority mapping.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Modify, Add, Delete, ModifyDN, and LDAP result codes.
- [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DN, DIT, schema, operational attributes.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): server-side conditions when supported by server/client.
- [OpenLDAP Administrator's Guide — Replication](https://openldap.org/doc/admin26/replication.html): syncrepl model and OpenLDAP replication metadata.
- [Microsoft Learn — Active Directory Replication Concepts](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/get-started/replication/active-directory-replication-concepts): replication in Active Directory.
