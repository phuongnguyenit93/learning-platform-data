# Consistency Boundaries Across Multiple LDAP Servers

In real-world systems, a directory service rarely consists of a single server. Enterprises may deploy multiple LDAP servers for high availability, read scaling, serving different geographic regions, or reducing single points of failure. A **Spring LDAP** application typically connects through `ContextSource`, then searches and updates entries using `LdapTemplate`, `LdapClient`, or ODM.

When data is **replicated** across LDAP servers, the critical question is: **if a write operation succeeds on server A, will server B see it immediately?** Normally, you must not assume the answer is yes. Consistency depends on topology, the LDAP product, replication configuration, network conditions, and which server the client is using.

This lesson belongs to the **Transaction** chapter of the **SPRING_LDAP** module and focuses on data consistency boundaries in multi-server environments—especially when an application both reads and writes, uses fallback connections, handles password changes or permission groups, or coordinates LDAP with a database.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **atomicity of a single LDAP request**, **rollback across multiple operations**, and **consistency across LDAP replicas**.
2. Describe *single-writer with replicas* and *multi-writer* topologies and how they affect read/write behavior.
3. Recognize scenarios such as **stale reads**, *inconsistent read-after-write*, failover to an unsynchronized server, and concurrent write conflicts.
4. Design separate `ContextSource` beans for write endpoints and read endpoints in Spring LDAP when required by the system.
5. Choose strategies for re-reading the writer server, bounded convergence waits, versioning or state verification, and reconciliation.
6. Test replication lag, connection loss, indeterminate write outcomes, and risks with authentication/authorization data.
7. Clearly explain why `@Transactional` or Spring transaction synchronization does not make multiple LDAP servers immediately consistent.

## 2. Basic Scenario: Write Succeeds, Yet Reading from a Replica Still Returns the Old Value

Suppose LDAP has two servers serving data under the base DN:

```text
dc=example,dc=org
  ou=people
    uid=lan
  ou=groups
    cn=editors
```

The application updates Lan's `displayName` attribute from `Lan Nguyen` to `Lan Tran` on **LDAP-A**, and then another request searches for Lan on **LDAP-B**.

```mermaid
sequenceDiagram
    participant App as Spring LDAP Application
    participant A as LDAP-A (Writer Server)
    participant B as LDAP-B (Read Replica)
    App->>A: Modify displayName = Lan Tran
    A-->>App: SUCCESS
    App->>B: Search uid=lan
    B-->>App: displayName = Lan Nguyen
    A-->>B: Replication of change
    App->>B: Search again after convergence
    B-->>App: displayName = Lan Tran
```

Both LDAP responses can be valid:

- **A returning SUCCESS** means A accepted and processed the operation according to server A's semantics.
- **B returning the old value** occurs because replication to B had not completed at the time of the read.

Key takeaway: **a SUCCESS response from one server does not automatically guarantee the data is already present on every other server**. A specific deployment may provide stronger guarantees or synchronous wait mechanisms, but the application must verify them from actual documentation and configuration.

### Three Boundaries to Keep Separate

| Scope | Meaning | What Must Not Be Inferred |
|---|---|---|
| **One LDAP ModifyRequest** on one entry | Changes within the same request are processed atomically per LDAP (RFC 4511) | Replicas are immediately synchronized |
| **Multiple LDAP requests** | `Add`/`Modify`/`Delete`/`ModifyDN` commands are processed independently, unless a confirmed transaction mechanism is used | An error will roll back all earlier commands |
| **Multiple LDAP servers** | Replication transfers data or change state between servers | Reading from any server always sees the latest data |

Spring LDAP offers a *compensating transaction* mechanism for certain operations when configured, but this consists of **compensating requests from the client**. Compensation itself must still replicate to replicas; it does not provide a multi-server atomic commit.

## 3. Types of Consistency to Understand

**Strong consistency**, in the practical sense for a read operation, means: after a write is confirmed successful, reads within that guarantee's scope observe values matching the completed update order. You must not assign this property by default to an entire LDAP cluster simply because the servers hold the same naming context.

**Eventual consistency** means: if no new updates arrive and replication functions normally, replicas are expected to converge to a consistent state. This term **promises no fixed deadline** and does not automatically guarantee convergence during prolonged faults or unresolved conflicts.

**Read-your-writes** is the expectation that a client can read back the data it just wrote. A common simple approach is to keep related operations on **the same writer server**, though you must know whether connections can be routed by a load balancer to a different backend.

**Monotonic reads** means successive reads in the same session do not go backward to an older state. If an application reads B (already updated) and then reads C (not yet updated), this property may not hold.

**Consistent snapshot** across **multiple entries** is harder: reading a user from one replica and a group from another replica can yield two versions of data from different points in time.

| Scenario | What Can Happen |
|---|---|
| Reading from A right after A confirms a write | Usually sees the update on A if there are no competing edits and no backend rerouting; verify deployment |
| Writing A, immediately reading B | May read stale data |
| Reading B then reading C | May regress to an older version |
| Reading user entry on A, reading group on B | May observe a user/group combination that never existed simultaneously on one server |
| Failing over to an unsynchronized replica | Previous writes may not yet be visible from the new endpoint |
| Multiple writers updating the same entry | May require conflict resolution per product-specific rules |

### "Consistency" Can Also Mean Other Things

An LDAP directory may enforce **schema validation** and **ACLs** accurately on each server while replicas still lag behind one another. Schema validity does not mean data has converged; search authorization succeeding does not prove the result is the latest.

Similarly, a query returning **no entry** from an unsynchronized replica does not necessarily mean the entry was never created. If this data impacts authorization or authentication, the application needs an explicit policy regarding trusting stale responses.

## 4. How Does Topology Affect Consistency?

### 4.1. One Writer Server, Multiple Read Servers

```mermaid
flowchart TD
    W["LDAP-A: writer"] -->|Replication| R1["LDAP-B: read replica"]
    W -->|Replication| R2["LDAP-C: read replica"]
    AppW["Application: write operations"] --> W
    AppR["Application: searches"] --> R1
    AppR --> R2
```

This model is easier to reason about because the application has one designated write point. However, replication lag can still cause B and C to return results different from A. If the writer fails, switching to a standby writer requires a **supported failover procedure** to avoid two writers accepting writes simultaneously or a new writer missing previously confirmed changes.

Do not assume that merely configuring multiple URLs in JNDI provides data-safe election, replication, or failover.

### 4.2. Multiple Servers Allowed to Accept Writes

In a **multi-writer/multi-master** system, both A and B can accept `Modify` requests for an entry:

```text
t0: Both A and B see displayName = "Lan Nguyen"
t1: Client 1 writes displayName = "Lan Tran" on A
t2: Client 2 writes displayName = "Lan Le" on B
t3: Replication exchanges the two changes
```

The final value and processing order depend on the vendor, topology, and conflict detection/resolution mechanism. **There is no universal LDAP protocol rule that "the command sent last by a client always wins."** A system may rely on timestamps, change sequences, server IDs, update order, or custom rules; multi-valued attributes and rename/delete operations introduce even more complex cases.

In particular, when two clients update a multi-valued attribute such as `member`:

- Client 1 wants to add Lan to the group.
- Client 2 wants to remove another member.
- If each client reads the whole membership, edits the list, and sends **REPLACE** for the entire attribute, one change can overwrite the other client's change.
- Using single-value **ADD/DELETE** operations can reduce conflicts, yet **is not guaranteed to eliminate** replication/concurrency issues completely.

### 4.3. Cascading Replication, Multiple Regions, and Directory Proxies

Some systems sync A → B → C, or route through an LDAP proxy/load balancer. Clients may not know which physical server handled a request. Network latency, replication queues, and routing paths all affect how long it takes for data to appear at a location.

Distinguish between:

- **Replication**: copying changes between directories.
- **Referral**: server directs the client to another endpoint/naming context via LDAP mechanisms.
- **Load balancing/failover**: routing or switching connections to another server.
- **Cache**: holding results in an intermediate layer or inside the application.

These mechanisms can coexist but **do not replace one another**. A successful referral or failover does not prove the destination has received all updates.

## 5. Failure Scenarios and Impact on Data

| Scenario | Symptom in Application | Risk |
|---|---|---|
| Replication lag | Write A succeeds, read B sees old value | False "not saved" message, decisions based on stale data |
| Replica disconnected for a long time | B stops receiving new updates | Outdated search results and memberships |
| Failover after write | Next request hits unsynchronized C | Violates read-your-writes |
| Write timeout | Client receives no response from A | Unknown whether A applied the write |
| Two writers make conflicting writes | Servers temporarily hold different states | Value overwrites; convergence depends on product |
| Rename/Move entry | Replica keeps old DN for a while | Lookup by new DN fails or two mismatched states appear |
| Separate user deletion and group revocation | One server sees Delete, another has not seen group Modify | Inconsistent group reference state |
| Cached search results | App still sees old attributes even after replica updated | Misdiagnosing as replication lag |
| Inconsistent ACLs/schemas | Same request allowed on A but rejected on B | Non-equivalent failover behavior |

### A Timeline to Analyze

```text
10:00:00  LDAP-A confirms adding uid=lan to editors group.
10:00:01  Application load balancer routes group query to LDAP-B.
10:00:01  LDAP-B has not received the change yet, returns old membership.
10:00:03  LDAP-B applies the replicated change from A.
10:00:04  Re-querying LDAP-B shows Lan in the group.
```

These timestamps are **illustrative examples only**, not an LDAP SLA. In real deployments, latency can vary completely and must be measured on the actual system.

## 6. Transaction Limitations in Spring LDAP with Multiple Servers

In Spring LDAP, `LdapTemplate` executes operations on the configured `ContextSource`. The call:

```java
ldapTemplate.modifyAttributes(userDn, changes);
```

sends an LDAP request to the endpoint chosen by the context. When the server returns SUCCESS, the client learns the request result at that endpoint under protocol and server implementation semantics; **it receives no global proof that all replicas have synchronized**.

### What Does `@Transactional` Solve and Not Solve?

Suppose:

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void changeDirectory() {
    ldapTemplate.modifyAttributes(userDn, userChanges);
    ldapTemplate.modifyAttributes(groupDn, groupChanges);
}
```

With `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` properly configured, Spring LDAP can track and **attempt to compensate** writes upon rollback. However:

1. Each write command must still be executed by an LDAP server.
2. After each command succeeds, changes may replicate to replicas on their own schedule.
3. If the transaction compensates, reverse Modify requests also travel through replication.
4. A replica may temporarily observe forward steps and compensating steps at different times.
5. Spring's transaction manager does not control when each replica receives or publishes changes.

If `@Transactional` selects `JpaTransactionManager` or `DataSourceTransactionManager`, it also **does not manage LDAP rollback**. `AFTER_COMMIT` callbacks and `@TransactionalEventListener` help ensure LDAP commands are sent only after SQL commits, but **they do not eliminate replication lag** between LDAP servers A and B.

### Distinguishing from Server-Side Transactions

The LDAP Transactions extension (RFC 5805) is an optional extension that both server and client must explicitly support. Even when a server supports multi-request transactions, you must separately verify **that system's replication guarantees**. Never assume this extension yields atomic commits across all replicas or integrates with SQL.

## 7. Designing LDAP Access in Spring: Separating Write and Read Endpoints

When business logic needs control over where requests are sent, a clearer observable approach is creating **two explicit `ContextSource` beans**:

- `writerContextSource` pointing to the writable endpoint.
- `readerContextSource` pointing to the read/replica endpoint.
- Each source has its own `LdapTemplate`, injected with `@Qualifier`.

Java example using separate beans, fitting the classic Spring LDAP model:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryTopologyConfig {

    @Bean("writerContextSource")
    public LdapContextSource writerContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("ldap.writer-url"));
        source.setBase("dc=example,dc=org");
        source.setUserDn(env.getRequiredProperty("ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("ldap.bind-password"));
        return source;
    }

    @Bean("readerContextSource")
    public LdapContextSource readerContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("ldap.reader-url"));
        source.setBase("dc=example,dc=org");
        source.setUserDn(env.getRequiredProperty("ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("ldap.bind-password"));
        return source;
    }

    @Bean("writerLdapTemplate")
    public LdapTemplate writerLdapTemplate(
            @Qualifier("writerContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("readerLdapTemplate")
    public LdapTemplate readerLdapTemplate(
            @Qualifier("readerContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Illustrative configuration:

```properties
ldap.writer-url=ldaps://ldap-a.example.org:636
ldap.reader-url=ldaps://ldap-b.example.org:636
ldap.bind-dn=cn=app-reader-writer,ou=service-accounts,dc=example,dc=org
# ldap.bind-password is fetched from a secret manager, never committed to source
```

**Configuration notes:**

- Both beans point to endpoints defined by actual infrastructure. Naming them "writer" and "reader" **does not make the servers change roles**; if B is not allowed to read or A is not allowed to write, fix topology/ACLs.
- If the application uses `@EnableTransactionManagement` and a dedicated compensating transaction, configure the corresponding client/proxy explicitly; the example above shows **routing** only, not compensating transaction configuration.
- Inspect beans auto-configured by Spring Boot. When multiple `LdapTemplate` beans exist, use `@Qualifier` to avoid injecting the wrong one.
- Because base `dc=example,dc=org` is set on `ContextSource`, DNs passed to `LdapTemplate` in the following examples are **relative DNs**.
- Use LDAPS or StartTLS with hostname-verified server certificates; configure TLS/truststores per environment.
- Do not grant excess privileges to read accounts; sharing one principal in the example is for brevity only. Production can use separate credentials and ACLs for reader and writer.

### Do Not Use a URL List as a Consistency Guarantee

A `ContextSource` can be configured with a list of endpoints depending on the API/provider. However, failover, server selection order, and actual connection choice depend on the library and environment. A URL list **does not guarantee**:

- That the next request hits the exact same server as the previous request.
- That an alternate replica holds every newly confirmed update.
- That two servers share identical schemas, ACLs, or replication state.
- That the client automatically checks versions before accepting results.

When a workflow must read back the exact change it just wrote, specify the endpoint explicitly or use a vendor-supported session/routing mechanism, and test the failover path as well.

## 8. Java Example: Comparing Reads on Writer and Reader

The following service updates `displayName` on the writer and allows reading from both servers to observe the difference. The example assumes the user already exists and the schema permits the `displayName` attribute.

```java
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
public class EmployeeDirectoryService {

    private final LdapTemplate writer;
    private final LdapTemplate reader;

    public EmployeeDirectoryService(
            @Qualifier("writerLdapTemplate") LdapTemplate writer,
            @Qualifier("readerLdapTemplate") LdapTemplate reader) {
        this.writer = writer;
        this.reader = reader;
    }

    public void changeDisplayName(String uid, String displayName) {
        Name dn = userDn(uid);

        ModificationItem replaceName = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("displayName", displayName));

        // Write on the configured writer endpoint.
        writer.modifyAttributes(
                dn, new ModificationItem[] { replaceName });
    }

    public String readFromWriter(String uid) {
        return readDisplayName(writer, userDn(uid));
    }

    public String readFromReader(String uid) {
        return readDisplayName(reader, userDn(uid));
    }

    private static String readDisplayName(LdapTemplate template, Name dn) {
        return template.lookup(dn, (AttributesMapper<String>) attrs -> {
            Attribute attribute = attrs.get("displayName");
            return attribute == null ? null : (String) attribute.get();
        });
    }

    private static Name userDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
```

A test routine might execute:

```java
service.changeDisplayName("lan", "Lan Tran");

String onWriter = service.readFromWriter("lan");
String onReader = service.readFromReader("lan");

// May differ temporarily if LDAP-B has not received replication yet.
// Record timestamp, endpoint, operationId, and both values for testing.
```

Crucial point: **never use a value read from a reader immediately after a write to conclude that the Modify command on the writer failed**. To directly confirm the writer server's state, re-read through the writer. To confirm the state has propagated, check on the required replicas.

This snippet demonstrates routing behavior and **does not** build multi-server transactions or retry logic on its own. If `lookup` throws an error because the entry has not yet appeared on the reader, distinguish **replica lag** from a wrong DN, unreadable ACL, connection error, or a genuinely non-existent entry.

## 9. Read and Write Strategies Based on Business Requirements

### 9.1. Write and Immediately Read on the Same Writer

Suitable for flows requiring quick confirmation of a change, such as an admin page displaying newly edited details. If all operations reach the same backend and there are no concurrent modifications, read-your-writes behavior can be achieved within that server's scope.

**Limitations:** This rule does not prove replicas are updated, does not prevent concurrent writes, and does not solve failover between requests. If the writer endpoint is a load balancer fronting multiple backends, verify the actual routing behavior.

### 9.2. Read Replicas and Display Sync Status

Suitable for search lists, reports, or features that tolerate stale data. The UI can indicate "syncing" when a write has completed but the read model has not yet converged.

Do not announce "synchronized system-wide" simply because one read on one replica returned the new value. Other replicas may still be behind, or another update may have occurred afterward.

### 9.3. Wait for a Replica Condition with a Bounded Timeout

Some workflows must **wait** until a replica receives the update. An application-side check might work as follows:

1. Write to the writer and record the **desired value**, operation ID, or logical version.
2. Inspect state on the target replica.
3. If it does not match yet, retry with a bounded backoff policy.
4. Stop when the condition is met or the timeout expires; return an appropriate `PENDING`/`UNKNOWN` status.
5. Hand off unconverged items to a monitoring and reconciliation job.

```text
writeToWriter(update, operationId)
if not acknowledged:
    verifyWriterStateBeforeRetry()

deadline = configuredDeadline
while before(deadline):
    observed = readReplica(entryDn)
    if observedMatchesExpectedVersionAndState(observed, operationId):
        return REPLICATED_TO_TARGET
    boundedBackoff()

recordPendingReplication(operationId)
return PENDING_REPLICATION
```

This is **pseudocode**, not an `LdapTemplate` API. In practice, run workers/async jobs for long waits rather than blocking HTTP threads or holding SQL transactions open while waiting for replication.

**Checking by value alone may not be enough.** If an attribute previously held the same value, observing that value does not prove the replica received the new update. When per-change proof is required, use a version/change marker or replication cursor **supported by your specific LDAP system**, and design matching comparison logic.

### 9.4. Server-Specific Change Markers and Metadata

Some directories expose attributes or APIs for replication/versioning, such as OpenLDAP's *syncrepl/contextCSN* mechanism or Active Directory replication metadata. Those attributes and their semantics **are not uniform across products**. Do not blindly compare a sequence number from two different domain controllers or treat every timestamp as a global ordering.

If using metadata to confirm freshness:

- Verify when the attribute is updated and the scope of its sequence.
- Verify whether the server lets the client read that attribute.
- Understand how the metadata behaves when entries are renamed, deleted, or modified by multiple writers.
- Draw conclusions only for the endpoints actually inspected.

The LDAP Content Synchronization Operation (RFC 4533) describes a mechanism for synchronizing LDAP content, yet **does not automatically turn standard Search clients into strongly consistent reads**.

## 10. Multiple Changes Across User and Group: Risk of "Skewed Snapshots"

Suppose the application performs:

1. Add `uid=lan,ou=people,dc=example,dc=org` on A.
2. Modify `cn=editors,ou=groups,dc=example,dc=org` to add Lan's DN to `member` on A.
3. Check the user on B and membership on C.

Even when both commands on A return SUCCESS, B may have received only the Add while C has not received the Modify, or vice versa. The application can observe an incomplete state combination.

| Where Read | User Lan | Editors Membership | Observation |
|---|---|---|---|
| Writer A after both commands succeed | Present | Present | Expected state on A at read time |
| Replica B received Add before Modify | Present | Not yet present | Permission data not yet converged |
| Replica C has not received Add, already has group update | Not visible yet | Has DN | Temporarily holds reference to an entry not yet visible on C |
| A reader behind a load balancer | Varies by backend | Varies by backend | Results across requests may be inconsistent |

The table illustrates **observability when there is no cross-entry/cross-replica snapshot guarantee**; it does not claim every LDAP server replicates in arbitrary order. Many products enforce ordering rules and referential integrity handling; verify your system's behavior.

### Practical Measures

- **Keep dependent write steps on the same writer** and handle errors step by step.
- **Combine multiple changes on the same entry** into one LDAP `ModifyRequest` when appropriate to gain entry-level atomicity.
- **Design provisioning states**: a newly created account is marked `READY` only after mandatory permission steps are verified.
- **Choose a trustworthy authorization read source**: do not make grant decisions based on a replica that has not met freshness requirements.
- **Include compensation and reconciliation**: if a step fails or replication stalls, detect state drift and resolve it in a controlled manner.
- **Never delete data based on stale reads**: "entry not found on B" is insufficient evidence that it is safe to recreate/delete on A.

## 11. Authentication and Authorization Are More Sensitive Than Profile Data

In a directory, a delayed `displayName` change usually affects UI display; a delayed **password change, account lock status, or permission group membership** can directly impact security.

### 11.1. Password Change or Disablement

If a user changes their password on A, but the next Bind request goes to an unsynchronized B, the new password might not yet be accepted on B while data on A has already changed. Depending on the directory, password policy, and credential replication mechanism, behavior can vary; some systems have dedicated sync paths. **Never assume uniform password propagation time across servers without testing.**

This matters even more for newly locked/disabled accounts. Authentication routing must obey security requirements; when status is indeterminate, the system must never grant access by default.

### 11.2. Adding/Revoking Group Permissions

When adding a user to a group, lag leaves the user without permissions at some read endpoints. When **revoking** permissions, lag can cause a replica to keep returning old memberships, creating a greater risk.

A secure design must specify:

- Which endpoint is used to make authorization decisions.
- Whether update status must be verified before allowing access.
- Target SLA for permission revocation and how to detect non-compliant servers.
- How the application handles a failing replica or unknown freshness—such as failing closed on privileged actions.
- Whether permissions are cached in the application, API gateway, or tokens; completed LDAP replication **does not automatically invalidate already-issued tokens/caches**.

For strict permission workflows, do not report "revoked across all systems" until the required scope has been verified.

## 12. Failover, Connection Pooling, and Handling Ambiguous Outcomes

### 12.1. Failover After Receiving SUCCESS

If A returns SUCCESS and the application switches to B, B not seeing the change yet is usually a **replication/freshness issue**, not a failure of the original write. Write retry policies targeting B must be designed carefully: repeating Modify or Add can produce duplicate errors, create conflicts, or overwrite newer changes.

### 12.2. Losing Connection Before Receiving a Response

If the application sends Modify and times out, there are at least two possibilities:

1. The server never applied the change.
2. The server applied it, but the response was lost.

**You cannot conclude which occurred from the timeout alone.** Re-read directly from the writer that processed the request (if still reachable) and check state conditions; if the writer is unavailable, mark the outcome `UNKNOWN` and run verification/reconciliation. Repeating `ADD_ATTRIBUTE` or `Add` unchecked can trigger duplicate errors.

### 12.3. Connection Pooling Does Not Create Consistency

Pools reuse connections, but they can also keep a client talking to an old backend, or hand out a connection to a different backend after an outage. Monitor:

- The actual endpoint of each connection or request group when proxies/load balancers are present.
- Timeouts, retries, and conditions for marking a connection broken.
- Pool configuration compatibility with the LDAP client's authentication, TLS, and transaction handling.
- The possibility that a multi-step task is unintentionally split across different backends.

Do not treat using the same `LdapTemplate` bean as proof that every request reaches the exact same physical server.

## 13. When LDAP Also Synchronizes with SQL/JPA

Many systems store employee records in SQL and sync them to LDAP for search/authentication. This introduces **two asynchronous layers**:

1. SQL commit → worker or callback sends the update to the LDAP writer.
2. LDAP writer accepts update → other replicas receive the change.

```mermaid
flowchart LR
    DB["SQL: employee + outbox"] --> Worker["Sync worker"]
    Worker --> A["LDAP-A writer"]
    A --> B["LDAP-B replica"]
    A --> C["LDAP-C replica"]
    Check["Reconciliation"] --> DB
    Check --> A
    Check --> B
    Check --> C
```

If SQL is the **source of truth**, using a **transactional outbox** durably stores the intent to update LDAP alongside the SQL commit. A worker retries in a controlled manner and tracks the writer response. However, marking the outbox `DONE` as soon as A returns SUCCESS can only mean **"written to writer"**, not necessarily **"all replicas converged."**

Distinguish statuses clearly:

| Status | Meaning |
|---|---|
| `PENDING_WRITE` | Sending/writing to writer not yet confirmed |
| `WRITTEN_TO_PRIMARY` | Writer confirmed the operation |
| `REPLICATING` | Required replicas not yet verified |
| `VERIFIED_ON_TARGETS` | Designated endpoints met the defined condition |
| `UNKNOWN` | Request result or freshness cannot be determined |
| `NEEDS_REVIEW` | Error/conflict requiring resolution or reconciliation |

These status names are business design suggestions, **not built-in Spring LDAP statuses**. With multiple replicas or continuous update streams, define "synchronized" by a concrete target: one reader, all login-serving readers, or a critical set of endpoints. Never make unconditional claims about unverified nodes.

**Version note:** If events A and B update the same attribute but reach the worker out of order, the older event can overwrite the newer one on the writer. Use source record versions or conditional update checks to block stale events, rather than relying solely on replica lag.

## 14. Integration Testing Across Multiple LDAP Servers

Unit tests mocking `LdapTemplate` cannot reproduce replication lag or failover. You need a test environment with **at least two servers** configured with real replication, or a controlled environment simulating network/routing behavior.

### 14.1. Mandatory Scenarios

| Scenario | How to Execute | What to Record |
|---|---|---|
| Write A then read B immediately | Modify entry on A, Search on B | Time from SUCCESS until B shows the expected version |
| Read-your-writes on writer | Write then immediately re-read A directly | State of A after write and any exceptions |
| Temporarily block replication | Isolate A → B replication path | How stale B becomes, what status the app displays |
| Reconnect after partition | Restore replication | Whether B converges, how long it takes, and any errors |
| Failover to unsynchronized node | Make A unreachable, switch read/write per procedure | Any lost visibility, duplicate retries, or conflicts |
| Two writers edit same attribute | Send two conflicting updates nearly concurrently | Final value on each server, metadata/conflict behavior |
| Rename/Delete combined with group Modify | Change DN, edit member, observe on another replica | Whether references and entries stay consistent at each moment |
| Password change / permission revocation | Update on writer and test auth/authz across endpoints | Time until security state takes effect, stale authorization risk |
| Read cache | Toggle application cache per configuration | Distinguish stale cache vs. stale LDAP |
| Client timeout on Modify | Drop response after A may have applied | How pre-retry verification logic behaves |

### 14.2. Measuring Replication Lag

Using a dedicated test UID or operation ID sequence:

1. Prepare a valid user whose non-sensitive attribute can be modified.
2. Write a **unique** marker value on the writer; record the timestamp when SUCCESS is received.
3. From an independent connection to the target replica, read repeatedly at bounded intervals.
4. Record the timestamp when the replica actually exhibits the exact expected marker value/version.
5. Compute observed lag: `timeObservedOnReplica - timeWriterAcked`.
6. Repeat many times under normal load and elevated load; report the latency distribution (such as p50, p95, p99), not a single measurement.
7. When a deadline is exceeded, record **timeout not yet converged** rather than "never converged."

This measurement represents **client-observed lag**, which is also affected by polling intervals, networking, and caching. Do not treat it as pure product-internal replication time.

### 14.3. Integration Test Skeleton Example

```java
// Test sketch: requires a Spring test context with two LdapTemplates
// connected directly to writer A and replica B.
@Test
void eventuallyObservesWriterUpdateOnReplica() {
    String uid = "replication-test-001";
    String expected = "Replicated-" + UUID.randomUUID();

    directoryService.changeDisplayName(uid, expected);

    assertEquals(expected, directoryService.readFromWriter(uid));

    // In a real integration test, poll with a deadline and
    // assert the final state on the replica (never wait indefinitely).
    await().atMost(Duration.ofSeconds(30))
            .untilAsserted(() ->
                assertEquals(expected,
                        directoryService.readFromReader(uid)));
}
```

The example uses *Awaitility* syntax (assuming the dependency is present) along with imports for `UUID`, `Duration`, and test assertions. The 30-second window **merely illustrates the deadline structure**; adjust it for your environment and SLO targets. The test must ensure entry `replication-test-001` has been seeded and replication is active.

A passing convergence test **does not prove** all reads across every server are always consistent. To test boundaries, add network-isolation cases and confirm the application enforces timeout policies properly.

## 15. Operations and Monitoring

Useful metrics go beyond "the LDAP server is alive":

- **Replication lag** per direction/topology or client-side measurement.
- **Server freshness** relative to product-supported change markers.
- **Stale read counts** or tasks waiting for replication verification beyond threshold.
- **Request error rates** broken down by LDAP result code, timeout, endpoint, and operation.
- **Count of `UNKNOWN` operations** requiring verification after lost responses.
- **Replication backlog**, sync link health, and server conflict alerts.
- **Observed permission revocation latency** across authorization endpoints.
- **Outbox → writer → replica latency** when SQL is the primary data source.

For OpenLDAP, Active Directory, or other directories, how you retrieve and interpret replication metadata must follow that product's operational documentation. There is no universal LDAP attribute meaning "all nodes are synchronized."

**Never log passwords, bind secrets, or sensitive attribute values** to debug lag. Use operation IDs, minimal necessary DNs, sanitized endpoints, result codes, timestamps, and synthetic test versions.

## 16. Common Misconceptions

**"An atomic Modify command makes replicas update atomically at the same time."** False. Entry-level LDAP request atomicity does not create cluster-wide atomic replication.

**"A returned SUCCESS, so reading B immediately is guaranteed to be fresh."** False. B may not have received the replica update yet.

**"Using the same `LdapTemplate` means requests always hit the same server."** You cannot conclude that when multiple URLs, proxies, load balancers, or failover exist.

**"A timeout means the server did not write."** False. The outcome can be indeterminate; verify before retrying.

**"@Transactional rollback immediately deletes replicated records on every server."** False. Spring's LDAP compensation, if enabled, sends reverse operations; replicas still must process replication for those operations.

**"Multi-master always uses a last-write-wins rule."** No universal rule like that exists in LDAP; inspect your product and conflict resolution behavior.

**"Once LDAP syncs, the application immediately stops honoring old permissions."** Not necessarily: application caches, tokens, sessions, authorization systems, and unconverged endpoints may remain.

## 17. Hands-On Exercise

Suppose you manage a Spring LDAP application with **LDAP-A** as writer and **LDAP-B** and **LDAP-C** as replicas. The application needs to create an account and assign it to the `editors` group:

1. Configure `writerLdapTemplate` and `readerLdapTemplate` separately using `@Qualifier`; re-read the attribute value after Modify.
2. Write a test measuring how long it takes B to see a `displayName` update from A; use a unique marker, bounded polling, and output observed metrics.
3. Isolate replication to B, let A continue accepting writes, and observe B's data. Propose appropriate API response statuses: `COMPLETED_ON_WRITER` vs. `PENDING_REPLICATION`.
4. When adding a user to `editors`, inspect both the user and membership on both B and C; describe intermediate states that can appear.
5. Inject a timeout error during Modify. Design a check to verify whether the operation executed before resending.
6. Simulate failover to an unconverged server. Propose a policy to avoid claiming success or overwriting data based on stale reads.
7. For **revoking editor permissions**, define target verification endpoints, deadlines, alerts, and safe fallback behavior when one replica fails to converge.
8. If authoritative data lives in SQL, add an outbox and design distinct states for "writer acknowledged" and "replica verified."

**Completion criteria:** learners can explain the limits of a SUCCESS confirmation, choose the right endpoints for reads/writes, have tests that detect stale reads, and implement handling paths when replication has not met business requirements.

## 18. Key Takeaways

In multi-server LDAP deployments, treat **replication as a distinct consistency boundary**. A write command can succeed on the writer without appearing on replicas yet; user, group, password, and access control operations can produce differing states across endpoints. `LdapTemplate`, `LdapClient`, ODM, `@Transactional`, and Spring transaction synchronization do not automatically eliminate lag or guarantee cluster-wide simultaneous commits.

Always **map out the topology, pick the right endpoint for each operation type, verify actual state, design retries/reconciliation, and measure replication lag**. For changes affecting authentication or permission revocation, define policies for unconverged data upfront and verify them with tests.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): semantics of LDAP operations, especially Modify and result responses.
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533): LDAP content synchronization protocol.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): optional transaction extension; not synonymous with distributed commit.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, directory access, and connection configuration.
- [Spring LDAP — API Documentation](https://docs.spring.io/spring-ldap/reference/api/java/): APIs for configuring `LdapContextSource` and using `LdapTemplate`.
- Replication documentation **for the exact LDAP product you operate** (such as OpenLDAP syncrepl, Active Directory replication, or your directory solution): topology, metadata, conflict handling, latency, and actual failover mechanisms.
