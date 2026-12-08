# READONLY After Failover and Clients Holding the Old Primary

After failover, a node that previously accepted writes may become a replica. If the Java application still uses a connection or pool pointing to that node, write commands can be rejected with a `READONLY` error. TCP remains open, `PING` still succeeds, and many read commands still work, so a simple health check may fail to detect that the write path is wrong.

Recovery means identifying the current primary from the managed topology and routing the client's write path to the right place. Making a replica writable or arbitrarily promoting a node just to silence the error does not fix routing and can cause data divergence.

This lesson uses Redis 7.2 as the conceptual baseline. Spring Boot configuration examples target the 3.2 line with Lettuce; reconnect, topology refresh, and exception-wrapping behavior must be verified against the deployed client version.

## 1. Understand the READONLY Response Correctly

A common message:

```text
READONLY You can't write against a read only replica.
```

Exact wording may vary by version. What matters is that the error code indicates a write operation hit a node or processing path that does not permit writes under its current role.

Possibilities to check:

| Situation | Why it appears |
|---|---|
| Old primary became a replica | Client retains old endpoint or socket |
| Wrong read endpoint used | Configured path is only suitable for reads |
| Connected directly to a replica | Client does not use the required primary discovery mechanism |
| New pool still grabs old address | Configuration source, DNS, or topology cache is stale |
| Multiple different beans/factories | One client was fixed while the failing service uses another client |
| Accessing a specific node in Cluster | Bypassed or failed to update slot-based routing |

An ACL error lacking write permission is typically `NOPERM`, not the same cause. A timeout error is also not equivalent to READONLY. Read the underlying response through the client/Spring exception layers.

## 2. The Timeline That Makes Old Connections Wrong

```text
Before failover:
    application -> node A, A is primary
    node B is replica of A

After failover:
    B is elected primary
    A returns or is reconfigured as replica of B
    application still uses connection/pool -> A

Result:
    PING to A may succeed
    GET on A may return data on read path
    SET on A fails with READONLY
```

A connection knows the physical address it connected to. The server's role at that address can change while the address and socket stay unchanged.

Reconnect mechanisms only help when a connection fails or is refreshed by policy. If A still operates fine as a replica, a standalone client may have no network reason to switch to B. Nor does it automatically learn B is the new primary unless configured with an appropriate topology mechanism.

Therefore, "the client has auto-reconnect" does not mean "the client automatically discovers every new primary".

## 3. Identify the Node Actually Receiving Commands

First narrow down which requests or instances are still failing:

- One pod or the entire application?
- Only the write path or read connections too?
- Only one pool/factory or multiple Redis access paths?
- Did errors only exist during the failover window or persist after topology stabilized?
- Does the write endpoint change via config or DNS?

Record non-sensitive information such as application instance, pool name, topology type, actual endpoint, and timestamp of READONLY. Do not log passwords or URIs with credentials.

You can set a connection name by application and instance to aid server-side correlation. The name belongs to the connection and should not be changed arbitrarily per request on a shared connection.

Looking only at host config in YAML can miss the address an open connection actually uses. Correlate client-side metrics with server-side observations, especially after DNS or topology changes.

## 4. Check Role, Not Just PING

On the suspect endpoint:

```redis
ROLE
INFO replication
```

Inspect whether it is currently a primary or replica, which upstream it follows, and its replication link status. Some responses or fields still use `master`/`slave` for protocol compatibility, even though documentation uses primary/replica.

PING only tests a basic command path. It does not prove a connection is suitable for writes.

When needing to trace a specific application connection, use client info for that connection alongside authorized server-side observation tools. Running ROLE over an admin connection to node B does not prove the failing request went to B; it may have gone to A.

Checking role before every write command also gives no absolute guarantee. The server can change role between two commands. Role is diagnostic and health evidence, while each command must still handle errors per contract.

## 5. Cross-Check Against the Authoritative Topology Source

### 5.1. Sentinel

Send to Sentinel:

```redis
SENTINEL get-master-addr-by-name commerce-master
SENTINEL master commerce-master
SENTINEL replicas commerce-master
SENTINEL sentinels commerce-master
```

The name `commerce-master` must match the exact master name managed by Sentinel. You may need to cross-check multiple Sentinels and failover states rather than trusting a cached prior result.

Then verify the chosen endpoint has the right role and is reachable from where the Java application runs.

### 5.2. Cluster

On Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER KEYSLOT app:{order:815}:status
```

Identify the slot owner of the failing key and the topology held by the client. Depending on the command path and cluster state, READONLY, MOVED, ASK, or related connection errors may appear.

A healthy `cluster_state` on one node does not prove the service uses a cluster-aware client or that its connections are routed properly.

### 5.3. Platform-Managed Endpoints

If using a platform-provided write endpoint, inspect that endpoint's contract: is it a proxy, DNS updated per primary, or another mechanism? Do not assume a name containing "redis" always points to the write target.

## 6. Common Cause: One-Time Discovery Holding a Static Address

An application might do:

```text
at startup:
    query Sentinel for master address
    create standalone pool to that address

while serving:
    use standalone pool only
    no longer monitor Sentinel
```

This discovers at startup yet lacks the full topology update lifecycle. After failover, the pool continues opening connections to the old master or reconnecting to that same old address.

Other variants:

- Copying the current primary IP into an environment variable.
- Using a specific Redis pod hostname instead of a role-based endpoint.
- A load balancer distributing writes across both primary and replicas.
- DNS already updated while old sockets remain open.
- Recreating connections without updating the endpoint source.

Closing old sockets and reopening the same replica address does not fix routing. Fix the primary resolution source or use a client capable of managing the topology properly for the model.

## 7. Sentinel Configuration in Spring Needs Both Auth Paths

An illustrative configuration:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_DATA_USERNAME}
      password: ${REDIS_DATA_PASSWORD}
      connect-timeout: 2s
      timeout: 1s
      sentinel:
        master: commerce-master
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
        username: ${REDIS_SENTINEL_USERNAME}
        password: ${REDIS_SENTINEL_PASSWORD}
```

The property sample takes Boot 3.2 as baseline and omits environment-specific TLS settings. Sentinel credentials and data node credentials are separate scopes and do not default to being identical.

Verify:

- Dependencies and connection factory actually use Sentinel.
- The master name is exact.
- Sentinel seeds are reachable.
- Data node addresses returned by Sentinel are also reachable.
- Users, ACLs, and certificates match on the new primary.
- No manual standalone bean causes the service to bypass this configuration.

A thread-safe `StringRedisTemplate` using a standalone factory remains a standalone path. Thread safety does not add Sentinel discovery capability.

With Jedis, a standalone pool pointing to host/port does not share the lifecycle of a Sentinel-aware configuration. With Lettuce, a standalone `RedisClient` also does not automatically become a master/replica-managed connection just because the backend server has replicas.

## 8. With Cluster, Keep Slot-Based Routing Inside the Client

An illustrative Boot 3.2 configuration:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

The nodes serve as seeds for topology discovery; they are not an endpoint list for the application to pick randomly per command.

Topology refresh helps the client pick up changes via supported mechanisms, yet requires valid advertised addresses, permissions, and network connectivity to the relevant nodes. Enabling refresh does not fix an internal container hostname that external applications cannot resolve.

Avoid code paths grabbing a direct connection to a specific node and sending all writes through it, bypassing Cluster client routing. If there is a reason to use node-level APIs, ownership and topology conditions must be strictly controlled.

Read preferences targeting replicas in supported APIs govern the read path per client contract, not a request turning replicas into write targets. Inspect the actual command and connection rather than seeing a replica read option and assuming all writes are misrouted the same way.

## 9. DNS Changes Do Not Automatically Migrate Open Sockets

If a write endpoint works by updating DNS, multiple layers are involved:

```text
platform DNS
    -> OS/JVM/client resolver
    -> address when connection opens
    -> long-lived socket held by pool
```

A socket to an old IP does not automatically switch to a new IP when DNS updates. Reconnects may keep using cached info depending on the resolver and configuration.

Verify:

- The hostname used by the client is the exact write endpoint.
- The actual IP address new connections receive.
- DNS caching behavior of the JVM and client.
- Connection lifetimes and how stale connections are evicted.
- Alignment between timeouts/retries and the endpoint cutover window.

Do not set every DNS cache TTL to 0 as a blanket fix without understanding infrastructure load and contracts. Nor should you pin the new IP in code as a permanent substitute for the designed discovery mechanism.

## 10. A TCP-Healthy Pool Can Still Have the Wrong Role

A connection to a replica can pass a PING test upon borrow. It is not treated as a broken socket merely for being unsuitable for the write path.

Points to inspect in the pool:

- Where does the pool get its endpoint, and does it update when topology changes?
- Are stale connections discarded or handed over per client mechanism?
- Does `close()` on a borrowed resource return it to the pool or actually destroy the connection?
- Is another pool/factory still held by a service?
- Does a reconnect wave create new pools/clients without closing old resources?

Simply calling `close()` on a lease may return it to the pool. To discard resources with the wrong state or endpoint, use the client/pool's appropriate mechanism inside a coordinated topology update flow.

Do not create a new client inside every `catch READONLY`. Many concurrently failing requests can cause a connection storm and thread leaks. Application-level resource replacement should be centralized, bounded, and publish new resources only when backed by the right topology source.

## 11. Recover the Write Path in a Verified Order

A processing sequence can be:

1. Narrow down the instances, pools, and endpoints returning READONLY.
2. Verify that endpoint's role and the current primary from the topology source.
3. Check whether the client uses the right Sentinel/Cluster/write-endpoint mode.
4. Fix the endpoint source or trigger client-supported refresh mechanisms.
5. Retire old connection paths per resource lifecycle, keeping in-flight tasks classified.
6. Test writes in an authorized probe namespace with clear TTL/cleanup.
7. Verify business traffic recovers steadily with no hot retries remaining.
8. Reconcile operations with uncertain outcomes during the failover window.

A write probe can use a dedicated key with non-sensitive contents. Do not overwrite a real production key just to test role.

With Cluster, a probe in one slot does not represent every shard. Check the affected slot range and corresponding routes.

Restarting an instance may temporarily refresh resources, yet is only a limited measure if the configuration root cause remains unfixed. If it recreates a standalone pool to the old address, the error will return.

## 12. Do Not Use READWRITE to Fix Server Role

In Redis Cluster, the `READONLY` and `READWRITE` commands have semantics regarding connection mode and role-based reading/routing. `READWRITE` does not promote a replica into a primary and does not authorize it to receive all business writes.

Similarly, changing configuration so a replica accepts writes does not make it the primary elected by Sentinel or Cluster. Local writes may fall outside the authoritative data stream and risk being lost when replication continues.

`REPLICAOF NO ONE` is a topology-mutating operation, not a harmless diagnostic command to silence READONLY. If the system has managed failover, manual promotion belongs to an explicit topology procedure.

The goal is bringing the client back to the right primary. A replica rejecting writes may be protecting data strictly according to its role.

## 13. Retry Based on the Outcome of Each Operation

For a single write command receiving an explicit READONLY from a replica, that command was rejected per role on that execution path. Yet the overall workflow may contain earlier successful steps or other attempts with uncertain outcomes.

Example:

```text
attempt 1: writes to old primary, response lost
failover occurs
attempt 2: same address is now replica, receives READONLY
```

You must not deduce attempt 1 definitely did not write just because attempt 2 hit READONLY.

Distinguish:

| Situation | Required reaction |
|---|---|
| Explicit READONLY | Fix/refresh write path, retry per contract and deadline |
| Timeout or disconnect | Keep status uncertain, use idempotency or reconciliation |
| NOPERM after primary switch | Check ACLs on new node, do not treat as same routing error |
| WRONGPASS/NOAUTH on new node | Check credentials and distribution configuration |
| Pipeline or script error | Inspect individual responses and prior side effects |

Even rewriting the same value must account for concurrency: an old retry can overwrite newer state. For versioned data or sensitive side effects, use operation IDs or appropriate conditional updates.

Retries must have a total deadline, bounded attempts, and suitable backoff. If the topology source keeps returning a wrong or unreachable endpoint, rapid continuous retries only add load.

## 14. Do Not Let Fallbacks Mask a Broken Write Path

A cache service may be permitted to skip a failed cache put and return source data. That does not apply by default to coordination locks, idempotency markers, Streams, or critical state.

Common mistakes:

- Catching all Redis exceptions and logging at low severity, leaving the write path broken for hours.
- Turning failed cache writes into cache misses and pushing heavy load onto the database.
- Marking a request complete after updating only the database without the required responsibility handoff.
- Acking a message even though the subsequent Redis operation did not execute.
- Retrying side effects outside Redis assuming the whole workflow rolled back.

Error policies must follow data roles and keep metrics for READONLY even when external APIs succeed via fallback.

## 15. Watch Out for Split-Brain and Un-Demoted Old Primaries

READONLY is a useful signal when the old node has become a replica. Yet the absence of READONLY does not prove the client is writing to the authoritative primary.

During a partition, clients may still reach the old node while Sentinel or another part of the system has chosen another serving path. Writes on the old side may be lost once topology converges.

Therefore, diagnostics must not only ask "does this node report role master", but also cross-check the topology manager and partition status. An isolated node can hold a different view.

If business logic requires strict exclusive rights for side effects, you may need fencing or constraints at the target system. Changing roles or placing a lease alone does not immediately stop a running old worker from executing external side effects.

## 16. Test Connections That Survived Through Failover

A proper test should:

1. Start the topology and verify baseline.
2. Create client/pool using application config and perform successful writes.
3. Keep those resources alive, then trigger failover in the test environment.
4. Return the old primary in its new role or create a scenario where connections point to the demoted node.
5. Observe READONLY, reconnects, refreshes, and chosen write path.
6. Verify the client self-recovers within budget without manual host changes.
7. Reconcile operation IDs and in-flight work.
8. Verify the old node is not forced by the application to accept writes against topology.

Creating a new client only after failover completes may miss pooling or long-lived connection bugs seen in production.

Additional test cases include a pod holding stale configuration, DNS changing while sockets remain open, unsynced credentials on the new primary, and Sentinel-returned addresses unreachable from Java.

With Cluster, run workload on both failed-over slots and control slots. Do not merely check that a seed still responds to PING.

## 17. Monitor Recovery by Access Path

Useful metrics:

- READONLY by instance, pool, and operation type.
- Reconnects, topology refreshes, and endpoint changes.
- Pool active/idle/wait, new connections, and evicted resources.
- Write success rate, timeouts, and uncertain outcomes.
- Time from failover to steady write stream.
- Fallback load and ACL/auth errors after role switch.

Keep labels bounded; do not put unbounded keys or operation IDs into metrics. Individual operation identifiers belong in logs/traces per data-protection policies.

A brief READONLY spike during a failover window may stay within the designed budget. Prolonged READONLY after topology stabilizes warrants investigating endpoint sources, beans, and resource lifecycles rather than simply raising retry counts.

Health checks must also match function. A replica connection healthy for reads does not necessarily satisfy write readiness. Simultaneously, do not tie every dependency failure into liveness to mass-restart instances without fixing Redis.

## 18. Incident Closure Checklist

A verifiable conclusion must answer:

| Question | Required evidence |
|---|---|
| Which node received the failing command? | Actual endpoint/connection correlated with request |
| What role did that node hold? | ROLE/replication and observation timestamp |
| Who is the right primary? | Sentinel, slot owner, or managed endpoint source |
| Why did the client keep the old node? | Standalone config, address caching, pool, or specific code path |
| Which mechanism was fixed? | Topology discovery, endpoint, or connection lifecycle |
| Have writes recovered? | Stable probes and real traffic within deadline |
| Are there uncertain outcomes to reconcile? | Logs per attempt and operation IDs |
| Is recurrence prevented? | Long-lived resource failover tests and appropriate metrics |

READONLY after failover is typically the intersection where server roles have changed and client state has not kept up. By identifying the exact receiving node, fixing discovery mechanisms, and keeping retry boundaries clear, Java applications can recover write paths while respecting topology and data responsibilities.