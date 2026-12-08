# MONITOR, Observation Overhead, and Restricting Sensitive Data in Redis

> **Chapter:** Monitoring and Observability  
> **Topic:** Redis `MONITOR`, real-time command streaming, performance overhead, sensitive data in keys/arguments, ACL/TLS, controlled collection strategies, and alternatives such as `INFO commandstats`, `SLOWLOG`, and `LATENCY`.  
> **Module:** `DATABASE_ENGINE_KEY_VALUE_REDIS` — understanding Redis as a key–value system with String, Hash, Set, Sorted Set, Streams, TTL, and persistence; cache design, replication, clustering, Java clients, operations, and performance diagnostics.

When a Java service experiences latency spikes or sends unexpected commands, operators often want to see immediately, "What commands is Redis receiving right now?" Redis provides `MONITOR` to stream processed commands in real time. It is a powerful diagnostic tool, yet also one of the easiest ways to **cause a new outage** if misused.

Consider keys like `auth:session:eyJ...`, commands like `SET payment:token:... ...`, or `EVAL` scripts carrying private arguments. If `MONITOR` emits those key names or values and an operator redirects the output into terminal recordings, shell pipes, dashboards, tickets, or centralized log platforms, that data escapes Redis and outlives its original TTL. Meanwhile, Redis must format and transmit a text stream matching live command traffic; on busy nodes, observation itself spikes CPU, network traffic, and latency.

**Guiding principle of this lesson:** treat `MONITOR` as an **approved short-term debugger**, never as a default metrics or audit-logging system. Whenever aggregate stats or application tracing can answer the question, prefer the lower-overhead, lower-exposure option.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `MONITOR` does and what its output stream represents.
2. Distinguish **command streams**, **slow logs**, **latency events**, **aggregate metrics**, and **distributed traces**.
3. Read timestamps, database indices, client addresses, commands, and arguments on a `MONITOR` line accurately.
4. Recognize that `MONITOR` omits command responses/results, does not measure execution duration directly, and is not a durable log.
5. Analyze CPU, output buffer, network, terminal, and client overhead while `MONITOR` runs.
6. Explain why `grep` or client-side filtering **does not reduce `MONITOR` work on the Redis server**.
7. Spot sensitive data across key names, values, script arguments, and client metadata.
8. Understand redaction limits and never assume Redis masks every secret automatically.
9. Apply least-privilege ACLs, TLS, access controls, and data-handling rules to captured outputs.
10. Use `INFO commandstats`, `INFO stats`, `SLOWLOG`, `LATENCY`, and `CLIENT LIST` for their intended purposes.
11. Establish safe observation procedures across standalone Redis, replicas, and Redis Cluster.
12. Measure `MONITOR` overhead via isolated benchmarks and interpret results accurately.
13. Instrument Java Jedis without logging sensitive keys or values.
14. Follow runbooks when `MONITOR` is left running, leaks sensitive data, or raises p99 latency.

## 2. What MONITOR Is—and Is Not

`MONITOR` is a Redis command allowing a connection to receive a **text stream of commands processed by the server**. It is mainly used to verify request patterns, command names, key templates, and relative frequencies over a brief window.

```text
               Java Client A -----+
                                   |
               Java Client B -----+--> Redis server --> MONITOR connection
                                   |                  (observed command stream)
               Worker process ----+
```

It is particularly useful for checking:
- Is the application repeating `GET` or `HGETALL` unexpectedly?
- Are `KEYS`/`HGETALL` hitting huge objects or unbounded `SCAN` loops running?
- Is a business request firing unexpected extra `EXPIRE`/`SET` calls?
- Is a batch actually hitting the expected Redis node?
- Are clients using the intended database index (on standalone Redis), namespace, or key pattern?
- Is a retry storm flooding Redis with duplicate commands?

**MONITOR is not:**
- A microsecond profiler showing which command took exact N microseconds.
- A distributed trace containing spans, HTTP request IDs, and command results.
- A durable audit log guaranteeing zero drops or replayability.
- A tool proving a write persisted durably to disk or replicas.
- A zero-cost observation mechanism.
- A safe default channel for capturing live transaction data.

Per Redis documentation, because its overhead can be substantial, `MONITOR` should be used strictly as a **debugging tool**.

## 3. Syntax and How to Run It

Syntax:

```redis
MONITOR
```

Example on an **isolated lab Redis**:

```bash
redis-cli -h 127.0.0.1 -p 6379 MONITOR
```

This connection keeps receiving streamed output until interrupted or closed. In another terminal, send a few test commands using **lab-only keys**:

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:obs:009:greeting hello
redis-cli -h 127.0.0.1 -p 6379 GET lab:obs:009:greeting
redis-cli -h 127.0.0.1 -p 6379 EXPIRE lab:obs:009:greeting 120
```

Illustrative output:

```text
OK
1795903201.123456 [0 127.0.0.1:52144] "SET" "lab:obs:009:greeting" "hello"
1795903201.156789 [0 127.0.0.1:52150] "GET" "lab:obs:009:greeting"
1795903201.188901 [0 127.0.0.1:52158] "EXPIRE" "lab:obs:009:greeting" "120"
```

Timestamps, ports, and addresses here are **hypothetical**, not captured from a live system. Press **Ctrl+C** to close the `MONITOR` session and verify the connection terminated.

### 3.1. MONITOR Is a Long-Lived Streaming Session

Never invoke `MONITOR` on a connection shared with business requests expecting to continue normal `GET`/`SET` calls afterward. The connection switches into observation stream mode. Use a **dedicated connection** with explicit timeouts and lifecycle management in labs.

### 3.2. Do Not Mistake MONITOR for a Local Shell Tool

`redis-cli MONITOR` sends a Redis command to the server. Running it from a remote workstation still creates **formatting work on the Redis server** and network egress from Redis to your client. Running it locally on your laptop does not spare the server's CPU.

## 4. Anatomy of a MONITOR Line

Example:

```text
1795903201.123456 [0 10.10.1.23:50122] "HSET" "lab:obs:009:profile" "theme" "dark"
```

| Component | Interpretation | Limitation |
| --- | --- | --- |
| `1795903201.123456` | Timestamp when the server observed the command (Unix seconds + fraction) | Not command execution duration |
| `[0 ...]` | Redis logical database index | Redis Cluster uses DB 0 only |
| `10.10.1.23:50122` | Client IP/port as seen by the server | May be proxy/NAT, not the end user |
| `HSET` | Redis command | Does not show whether the command succeeded or failed |
| `lab:obs:009:profile` | Key argument | Real keys may contain PII or tokens |
| `theme`, `dark` | Field/value arguments | May contain secrets or personal data |

### 4.1. Timestamps Are Not Latency

If two lines are 20 milliseconds apart, you **cannot conclude** the first command took 20 milliseconds. The gap may reflect client pacing, network delays, scheduling, queuing, contention, or idle time between two requests.

To measure command latency, use `SLOWLOG` or `LATENCY HISTOGRAM` when supported, plus client RTT. Never build a latency histogram by subtracting consecutive `MONITOR` timestamps.

### 4.2. MONITOR Omits Command Replies

`MONITOR` may show:

```text
"GET" "lab:obs:009:greeting"
```

yet **does not display** what `GET` returned. Never use `MONITOR` to verify business correctness ("Did Redis return v1 or v2?") or as a complete request–response audit log.

### 4.3. Client IP Is Not End-User Identity

When a Java app uses a connection pool, Redis sees the IP/port of the service, sidecar, or proxy. Many HTTP users share one Redis socket, and one HTTP request may span multiple sockets. Never infer user identity from `MONITOR` client addresses.

## 5. MONITOR Does Not Necessarily Show Everything

Redis documentation notes that **certain commands or arguments may be omitted or redacted** for security and implementation reasons. Exact formatting and visibility vary across Redis versions and managed services.

Never assume:
- Every internal replication command, Lua/Function action, module task, or server-side operation appears as replayable lines.
- All credentials are always printed—or always perfectly redacted.
- `MONITOR` remains a complete history across network drops.
- One Redis Cluster node sees commands hitting other sharded nodes.
- All RESP types, binary payloads, and protocol metadata survive text formatting cleanly for easy parsing.

**Safety rule:** knowing that many command paths **can** expose values is enough to treat all `MONITOR` output as sensitive by default.

## 6. Why Does MONITOR Add Overhead?

With an active `MONITOR` connection, Redis must **capture, format, and buffer/transmit every processed command** alongside serving live traffic.

```mermaid
flowchart LR
    A["N requests/s"] --> B["Redis command processing"]
    B --> C["MONITOR command formatting"]
    C --> D["Monitor output buffer"]
    D --> E["Network egress"]
    E --> F["Terminal / Collector"]
    B --> G["Normal client replies"]
```

Cost sources:
1. **CPU:** string-formatting commands and arguments; high command rates multiply formatting cost.
2. **Allocation and memory:** output buffers for the monitoring client; slow readers accumulate pending memory.
3. **Network:** transmitting an extra copy of every command stream to each monitor client.
4. **Scheduling / event loop:** writing and flushing monitor buffers competes with normal command processing and I/O.
5. **Client / collector:** parsing, storing, compressing, and shipping streams consumes downstream resources.
6. **Operational risk:** console/log captures accidentally retaining sensitive secrets.

Exact overhead has no fixed constant percentage. It depends on `commands/s`, argument sizes, monitor client count, network bandwidth, Redis version, and consumer drain speed. **Never cite CPU or throughput percentages from a blog post as a universal SLO across deployments.**

### 6.1. Two Monitor Clients Cost More Than One

If two engineers run `MONITOR` simultaneously, Redis must maintain and transmit streams to both connections. Under heavy traffic and large arguments, network and memory overhead climbs noticeably. Avoid concurrent redundant monitor sessions.

### 6.2. One Large Command Generates Massive Output

`SET big:key` with a huge value or multi-argument command produces far more monitor output than an `INCR`. Never estimate `MONITOR` network headroom from `ops_per_sec` alone.

### 6.3. Slow Monitor Receivers Pose a Distinct Risk

If a `MONITOR` client stalls due to a slow terminal, slow pipe, or backed-up collector, output queues in server buffers or triggers disconnection per server limits/version. Never assume "the client is still connected" means there is zero memory pressure.

## 7. Measuring Overhead Properly in a Redis Lab

A fair experiment uses three phases on a **dedicated instance**:

| Phase | Change | Metrics to Compare |
| --- | --- | --- |
| A — Baseline | No `MONITOR` | p50/p95/p99/p999, QPS, CPU, network |
| B — One `MONITOR` | Single monitor connection drained steadily | Above metrics + monitor egress |
| C — `MONITOR` with large args | Controlled workload with larger values | CPU, bandwidth, buffers, latency |

Keep Redis version, hardware, dataset, read/write ratio, pipelining, network path, AOF/RDB policy, client count, and test duration constant. If Phase B runs off-peak while Phase A ran at peak, concluding "`MONITOR` has no impact" is invalid.

### 7.1. Measurement Points

- Redis `INFO stats`: `instantaneous_ops_per_sec`, `total_commands_processed`, `total_net_output_bytes`.
- `INFO cpu`: user/system CPU deltas.
- `INFO clients`: connected and blocked clients.
- `CLIENT LIST`: client output-buffer metrics, when permitted.
- Client-side latency histograms measuring Redis command RTT percentiles.
- Host/network exporter: throughput, packet loss, CPU, and memory.
- Java pool wait, exceptions, and retry rates.

### 7.2. Never Benchmark MONITOR in Production

To estimate production impact, replay representative traffic in an isolated staging/canary environment. Run `MONITOR` in production only when an incident genuinely requires command contents and has explicit approval, duration bounds, access controls, data rules, and an immediate kill switch.

## 8. Client-Side Filtering Does Not Lighten Redis's Load

A common misconception:

```bash
# Illustrates an anti-pattern only; never use in production.
redis-cli MONITOR | grep '"HGET"'
```

`grep` filters **only after Redis already formatted and transmitted the entire `MONITOR` stream** to the client. Therefore:

- Server-side CPU formatting still happens for every command.
- Server-to-collector network traffic still carries all keys and arguments.
- Every sensitive payload still reaches the client/pipe before `grep` drops lines.
- The client still reads, parses, and discards most of the stream.
- If the pipe/collector buffers or errors, raw lines may spill into temp files or logs.

**This is not server-side filtering or sampling.** Redis `MONITOR` has no official syntax like `MONITOR MATCH prefix SAMPLE 1%` to cut server overhead. Never write runbooks assuming nonexistent features.

### 8.1. Truncating 100 Lines Does Not Make Data Safe

Piping through `head -n 100` truncates client-side; those 100 lines can still hold tokens or private data. Writing to a file and deleting it later does not purge log shippers, shell histories, or backups. **Never treat small sample size as an excuse to skip data controls.**

## 9. Sensitive Data Surface in Command Streams

Sensitive data lives in more than just values. **Key names, field names, command arguments, script source, and client addresses** can all leak secrets.

| Source | Risky Data Example | Why Dangerous |
| --- | --- | --- |
| Key name | `user:email:alice@example.test` | Email exposed directly in trace |
| Session key | `session:<bearer-token>` | Token inside key name grants access |
| String value | `SET profile:1 {"phone":"..."}` | Payload contains PII |
| Hash field/value | `HSET user:1 phone ...` | Contact information exposed |
| Streams | `XADD orders * customerId ...` | Business data in fields |
| Search/Vector | `FT.SEARCH` query or `PARAMS` | Query text and embedding payloads |
| Scripts | `EVAL` with source/`ARGV` | Script code or arguments may carry data |
| Pub/Sub | `PUBLISH channel message` | Messages often contain private contents |
| Connection metadata | IP/port, client name | Infrastructure and service identities |
| Command names/frequency | `AUTH`, `ACL`, admin commands | Reveals operational posture; redaction varies by version |

Examples use **synthetic placeholders**; never use real tokens or PII in labs.

### 9.1. Do Not Assume "AUTH Is Redacted, So Everything Is Safe"

Redis versions restrict or mask certain sensitive commands and auth arguments, yet Redis **cannot recognize application-defined private data**. Redis has no way of knowing whether `SET cart:42 "user-email..."` contains PII.

Treat all `MONITOR` output as **sensitive by default**, even when well-known auth commands are redacted.

### 9.2. Hashing Keys Does Not Automatically Eliminate Risk

Hashing IDs inside keys reduces direct exposure, yet still leaves linkage, dictionary attacks, and log correlation risks. Never treat "keys don't contain raw names" as license to publish `MONITOR` outputs freely.

### 9.3. Binary Arguments Pose Extra Hazards

Binary or serialized data may appear escaped or unreadable. Never assume unreadable bytes are safe: base64/hex dumps are trivial to decode, and custom parsers easily mishandle escaping.

## 10. Classify Data Before Enabling MONITOR

Establish a minimal policy:

- **Prohibited:** passwords, bearer tokens, privileged session IDs, private keys, payment cards, health records, sensitive customer content, secrets from Java config.
- **Controlled:** internal service IPs, key patterns, hashed account IDs, operational trace metadata.
- **Permitted in labs:** synthetically generated keys/values under prefixes like `lab:obs:009:` unrelated to real users.

In production, you cannot guarantee `MONITOR` will see only "safe" commands if an instance serves multiple apps or tenants. Consequently, **collector allowlists cannot make `MONITOR` safe at the source**.

### 10.1. Data Minimization

Instead of logging every raw command:
- Use **counters** aggregated by command name.
- Use server/client latency histograms.
- Use application traces logging **operation name + duration + safe request ID**, never keys/values.
- Capture sanitized key namespaces **in test environments** only when truly needed.
- Enforce short retention, encryption, auditing, and access controls on any approved diagnostic capture.

## 11. MONITOR and Redis ACL Permissions

`MONITOR` is a diagnostic command capable of exposing data across every application sharing that Redis instance. Never grant it to normal application accounts, routine dashboard accounts, or users needing only aggregate metrics.

Principles:
1. **Least privilege:** regular Java services must not hold `MONITOR` permission.
2. **Break-glass:** if required in production, grant temporary ticket-bound access with expiry and audit trails.
3. **Separation of duties:** metrics accounts get only required read-stat commands; deep debug accounts remain separate.
4. **Network isolation:** allow admin access solely over private networks.
5. **TLS:** protect Redis and `MONITOR` traffic in transit across untrusted links.
6. **Credential handling:** never embed passwords directly in command lines or shell histories.
7. **User lifecycle:** revoke temporary debug credentials/permissions immediately post-incident.

### 11.1. Blocking MONITOR for Applications

ACL policies should **omit** `MONITOR` (or explicitly deny it per policy), even for accounts allowed to read keys. Verify ACL categories/command rules against your **deployed Redis version**; never grant `+@all` or `+monitor` to an account that only needs `INFO`.

Conceptual policy (not production commands to copy blindly):

```text
app-user:
  only command/key patterns required by application
  MONITOR: DENIED
  ACL administration: DENIED

metrics-user:
  INFO, required metric commands per ACL and provider
  MONITOR: DENIED
  no permission to read arbitrary keys/values

temporary-debug-user:
  MONITOR only with explicit approval
  network/TLS/retention/timebox enforced
  revoked immediately after incident
```

### 11.2. TLS Does Not Replace Authorization

TLS stops eavesdroppers on the wire, yet **anyone viewing the `MONITOR` session still sees secret arguments**. Access to terminals, logs, and stored artifacts still requires strict authorization.

## 12. MONITOR on Redis Cluster and Replicas

Redis Cluster spans multiple primaries and replicas; running `MONITOR` on a **single node** shows only commands handled by **that node**, never automatically all 16,384 hash slots.

```mermaid
flowchart TB
    J["Cluster-aware Jedis"] --> P1["Primary P1: slots A"]
    J --> P2["Primary P2: slots B"]
    P1 --> R1["Replica R1"]
    P2 --> R2["Replica R2"]
    M["MONITOR on P1"] -. observe .-> P1
    N["MONITOR on P2"] -. observe .-> P2
```

### 12.1. Never Interpret "No Commands Seen" as "Client Never Called"

If a cluster-aware client routes a key to P2, `MONITOR` on P1 sees nothing. If clients use `READONLY` replica reads, reads hit R1/R2 instead of primaries; know your topology and routing before drawing conclusions.

### 12.2. Roles Change After Failover

An IP/node that used to be primary can become a replica after failover. A `MONITOR` session pinned to a static IP may end up watching a node **no longer serving slot writes**. Check `CLUSTER SHARDS`/`ROLE`/`INFO replication` before concluding traffic stopped.

### 12.3. Do Not Open MONITOR on Every Node "Just to Cover the Cluster"

Running `MONITOR` across 6 or 12 Cluster nodes imposes heavy cumulative overhead. Isolate the target node/shard first using metrics, topology, and traces rather than fanning out `MONITOR` blindly.

## 13. Replication, Lua, Redis Functions, and MONITOR

In Redis replication, mutations flow over the replication stream; whether internal commands or replication actions appear in `MONITOR` depends on Redis version/implementation and documented exclusions.

Operations such as Lua `EVAL`, Redis Functions, background expirations, evictions, RDB/AOF tasks, and replication internals **should not be reconstructed solely from `MONITOR` lines**.

### 13.1. Never Use MONITOR to Audit Atomic Transactions

Consider a Lua script updating multiple keys in one call. `MONITOR` gives no transactional outcome, error/result, or post-failover persistence status. For auditing, applications must emit durable business events (outbox/database/dedicated Stream) with explicit transaction/idempotency contracts.

### 13.2. MONITOR Does Not Replace Replication Diagnostics

To inspect replica lag, use:

```redis
INFO replication
INFO stats
```

Monitor roles, offsets, link status, `sync_full`, `sync_partial_ok`, and `sync_partial_err`. `MONITOR` neither measures offset durability nor proves a replica received a specific write.

## 14. INFO commandstats: A Less Invasive Aggregate Alternative

```redis
INFO commandstats
```

Illustrative Redis format:

```text
cmdstat_get:calls=120000,usec=90000,usec_per_call=0.75,rejected_calls=0,failed_calls=0
cmdstat_set:calls=8000,usec=16000,usec_per_call=2.00,rejected_calls=0,failed_calls=0
cmdstat_hgetall:calls=500,usec=25000,usec_per_call=50.00,rejected_calls=0,failed_calls=0
```

Key fields:
- `calls`: number of executions recorded over stats lifetime.
- `usec`: cumulative execution microseconds recorded.
- `usec_per_call`: mean execution time per call per server stats.
- `rejected_calls`, `failed_calls`: counters present depending on Redis version.

**Advantages:** exposes zero arguments for `GET`/`SET`, is cheap to poll periodically, and supports rate calculations. **Limitations:** averages are not p99, and subfields vary across Redis versions.

### 14.1. Calculating Rates from Counters

If `calls(get)` grows from 200,000 to 230,000 in 60 seconds:

```text
GET rate = (230000 - 200000) / 60 = 500 calls/s
```

On restarts or counter resets, subtraction goes negative; detect resets and discard invalid intervals. Although `commandstats` omits command arguments, still restrict infrastructure access appropriately.

### 14.2. Why commandstats Excels at "Who Is Calling So Many GETs?"

It confirms **which command type** surged, though not which service or key called it. Pair with per-service Java/OTel metrics to attribute sources without dumping Redis keys or values.

## 15. INFO stats: Observing Load, Cache, and Network

```redis
INFO stats
INFO clients
INFO memory
INFO cpu
```

Useful fields:

| Metric | Meaning |
| --- | --- |
| `total_commands_processed` | Cumulative commands processed |
| `instantaneous_ops_per_sec` | Approximate command rate near sample time |
| `total_net_input_bytes` | Total bytes received from network/clients per Redis |
| `total_net_output_bytes` | Total bytes sent out |
| `keyspace_hits` / `keyspace_misses` | Cache lookup hits/misses |
| `expired_keys` / `evicted_keys` | Expiration / eviction counts |
| `connected_clients` | Client connections |
| `blocked_clients` | Clients blocked on blocking commands |
| `used_memory_rss` | Process resident memory |
| `used_cpu_user` / `used_cpu_sys` | Cumulative CPU seconds |

Enabling `MONITOR` can raise `total_net_output_bytes` due to monitor stream traffic. Never estimate overhead percentage from a single counter alone; compare against a baseline and measure network egress independently.

### 15.1. Use Per-Node Metrics

Low `instantaneous_ops_per_sec` on one Redis Cluster node does not prove the whole cluster is idle. Collect per primary/replica with node ID and slot-range labels before aggregating cluster-wide views.

## 16. How SLOWLOG Differs from MONITOR

`SLOWLOG` captures commands **exceeding an execution duration threshold**, rather than streaming every command like `MONITOR`.

```redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
```

| Property | MONITOR | SLOWLOG |
| --- | --- | --- |
| Scope | Real-time stream of commands | Commands exceeding slow threshold |
| Storage | Connection stream, not durable | Bounded in-memory ring buffer |
| Primary purpose | Debugging command sequence/args | Spotting slow server-side execution |
| Keys / arguments? | Can expose full/escaped args subject to security filters | May include args, usually truncated/redacted |
| Measures duration? | **No** | **Yes** (server execution time) |
| Includes network RTT? | No | No; primarily server execution time |
| Security risk | Very high (all traffic) | Still contains sensitive keys/args |
| Overhead | Can be high under heavy load | Generally safe for selective tracking |

**Never** assume `SLOWLOG` is automatically safe for public log dashboards. `SLOWLOG GET` can still expose command arguments, keys, and client metadata; protect it as sensitive operational data.

### 16.1. SLOWLOG Units

Redis `slowlog-log-slower-than` uses **microseconds**, not milliseconds:

```text
slowlog-log-slower-than = 10000  -> 10 milliseconds
```

Never configure `10000` thinking it means "10 seconds." Setting `0` logs every command depending on config, adding overhead and capturing massive argument data—never enable it casually in production.

### 16.2. Empty SLOWLOG While the API Stays Slow

Possible causes include network RTT, pool wait, fork pauses, fsyncs, OS scheduling, or too high a threshold. Pair with `LATENCY` and Java tracing. `SLOWLOG GET 0` is just a query, not a full replacement for `MONITOR`.

## 17. LATENCY and Histograms: Measuring Latency Without Dumping Arguments

Redis provides built-in latency observability:

```redis
LATENCY LATEST
LATENCY DOCTOR
LATENCY HISTORY command
LATENCY HISTOGRAM
INFO latencystats
```

Depending on Redis version:
- `LATENCY LATEST`/`HISTORY`/`DOCTOR` rely on **latency monitor events** and `latency-monitor-threshold`.
- `LATENCY HISTOGRAM` (Redis 7.0+) reports per-command execution distributions when latency tracking is supported and enabled.
- `INFO latencystats` provides per-command percentiles (version/config-dependent).
- `INFO commandstats` provides aggregate calls and total `usec`, not histograms.

### 17.1. When No Data Appears

```redis
CONFIG GET latency-monitor-threshold
CONFIG GET latency-tracking
```

If monitoring is disabled or unsupported by the version, empty output or unknown-command errors **do not prove latency is 0**. Rely on client histograms, host metrics, and version compatibility docs.

### 17.2. Modify Config Only When Authorized

```redis
# Test/LAB Redis with explicit permission:
CONFIG SET latency-monitor-threshold 5
```

`5` means **5 milliseconds**. `CONFIG SET` alters runtime state and does not belong in read-only production observation steps.

## 18. CLIENT LIST: Identifying Active Connections

```redis
CLIENT LIST
INFO clients
```

`CLIENT LIST` returns connection details: IP/port, `name`, `user` (version-dependent), state, input/output buffers, last command, and related stats.

It helps:
- Spot clients sending oversized inputs or blocked.
- Detect oversized connection pools.
- Spot lingering `MONITOR` connections.
- Inspect output buffer pressure.
- Find connections with `cmd=monitor` or corresponding flags (depending on Redis version/output).

### 18.1. CLIENT LIST Also Needs Protection

IPs/ports, usernames, library names, and client names expose internal details. Never paste raw `CLIENT LIST` into public issue trackers. If a service sets `CLIENT SETNAME` to an email or user token, metadata itself leaks identities.

### 18.2. Never Rely on Fixed Field Positions

`CLIENT LIST` fields and ordering vary across Redis versions; parse by `field=value` keys and tolerate missing fields rather than indexing by position.

## 19. Java Tracing: Observing Where Business Context Lives

The Redis server knows nothing about HTTP routes, trace IDs, or Java use cases. Your application holds that context, so **Java-side instrumentation answers "who called what, and how long did it take" far better than `MONITOR`**.

A span/metric should capture:

```text
span name: redis.get
service: catalog-api
operation: GET
redis_role: primary
db_system: redis
duration_ms: 2.4
outcome: OK
trace_id: random non-secret ID
```

Exclude:
- Raw keys containing emails or session tokens.
- Raw customer JSON values.
- Passwords or ACL credentials.
- Full `EVAL` scripts or `ARGV`.
- Password-bearing Redis connection strings.
- Unbounded command arguments.

### 19.1. Keep High Cardinality Out of Metrics

Never put `key` or `trace_id` into Prometheus counter labels, as cardinality explodes. Use bounded dimensions like `operation=GET`, `service=catalog-api`, `redis_node_role=replica`, and latency buckets; keep trace IDs in a separately secured tracing backend.

### 19.2. Redis Cluster

Cluster-aware Java clients may reroute via `MOVED`/`ASK` or failovers. Record bounded node/slot context if needed without exploding labels on every key; track redirect counts and connection acquisition during retries.

## 20. Java Jedis: Lightweight Probe Instead of In-App MONITOR

A Java service can read aggregate stats via `JedisPool`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisObservationProbe {
    private final JedisPool pool;

    public RedisObservationProbe(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public Sample sample() {
        long borrowStarted = System.nanoTime();
        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            String stats = jedis.info("stats");
            String commandstats = jedis.info("commandstats");
            long finished = System.nanoTime();

            return new Sample(
                (borrowed - borrowStarted) / 1_000_000.0,
                (finished - borrowed) / 1_000_000.0,
                parseInfo(stats), parseInfo(commandstats)
            );
        }
    }

    public static Map<String, String> parseInfo(String input) {
        Map<String, String> fields = new HashMap<>();
        if (input == null) return fields;

        for (String line : input.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int colon = line.indexOf(':');
            if (colon <= 0) continue;
            fields.put(line.substring(0, colon).trim(),
                       line.substring(colon + 1).trim());
        }
        return fields;
    }

    public record Sample(
        double borrowMillis, double infoMillis,
        Map<String, String> stats, Map<String, String> commandstats) {
        public Sample {
            Objects.requireNonNull(stats);
            Objects.requireNonNull(commandstats);
        }
    }
}
```

**API notes:** `record` requires Java 16+; replace with a standard class on Java 8/11. Exact constructors/methods may vary by Jedis version. This samples **`INFO`**, not business request p99, and does not schedule periodic runs itself.

### 20.1. Poll Only at Bounded Intervals

Calling `INFO` on every HTTP request turns observability into heavy self-inflicted load. Use a dedicated exporter/collector polling every few tens of seconds based on scale, and restrict dashboard refresh rates. Never log raw `INFO` dumps on every request.

### 20.2. Measuring Redis Call Latency in Java

```java
String result;
long began = System.nanoTime();
try (Jedis jedis = pool.getResource()) {
    long borrowed = System.nanoTime();
    result = jedis.get("lab:obs:009:greeting");
    long completed = System.nanoTime();

    // Record metrics by operation/duration; never log result or raw key.
    recordTiming("redis.get", (completed - borrowed) / 1_000_000.0);
}
```

`recordTiming` is a **hypothetical application helper**, not a Jedis method; implement via Micrometer or OpenTelemetry for your stack. Note that measuring inside `getResource()` excludes pool borrow wait—measure from `began` separately if end-to-end duration is needed. Do not drop this snippet verbatim into production without a real metrics implementation.

## 21. Why Not Stream MONITOR into Kafka/ELK as an Audit Log?

A deceptively tempting architecture:

```text
Redis MONITOR -> Collector -> Kafka -> Log storage -> Dashboard
```

The flaws:
- `MONITOR` streams expose sensitive keys and values.
- No server-side filtering by namespace or tenant exists.
- Collector disconnects drop gaps of events silently.
- High command throughput strains Redis, network, and log storage.
- No stable event schema contract across Redis versions.
- Only command inputs appear, without full outcomes/results.
- Kafka/ELK retention and backups keep data alive long past Redis TTLs.
- Far more staff have log-read access than production Redis access.

**Never use `MONITOR` as a transactional audit log.** For business auditing, emit structured schema events from the application—redacting secrets—with idempotency keys, retention rules, and replayability matching correctness requirements.

### 21.1. When Query-by-Key Auditing Is Required

Emit application audit events containing a **safe business identifier** or policy-approved hash/token without dumping raw values; correlate via trace IDs rather than scanning raw `MONITOR` streams.

## 22. How Redis SLOWLOG, MONITOR, and OpenTelemetry Compare

| Question | Right Tool | Note |
| --- | --- | --- |
| "Did `GET` jump 3× in 5 minutes?" | `INFO commandstats` + delta | No keys needed |
| "Are specific commands running slowly on the server?" | `SLOWLOG` / `LATENCY HISTOGRAM` | `SLOWLOG` may carry args |
| "Are Redis fork/fsync pauses happening?" | `LATENCY LATEST` + `INFO persistence` | `MONITOR` does not measure duration |
| "Which HTTP request issued 20 Redis calls?" | Java tracing / OTel | Never log raw values |
| "Which client has huge output buffers?" | `CLIENT LIST` / `INFO clients` | Protect IPs and names |
| "Is the replica lagging?" | `INFO replication` | `MONITOR` is not replica ACK |
| "Are Cluster redirects rising?" | Jedis/client metrics + `CLUSTER SHARDS` | Track `MOVED`/`ASK` |
| "Did a lab command hit the intended node?" | `MONITOR` scoped to that node | Lab/synthetic data only |
| "Which commands run most often?" | `INFO commandstats` | Far safer than ongoing `MONITOR` |
| "Are permission/auth errors repeating?" | Redis error/`ACL LOG`, auth metrics | `ACL LOG` is also sensitive |

### 22.1. INFO Does Not Confirm Business Outcomes

Rising `cmdstat_set.calls` does not prove a business request committed durably to AOF or replicas. Rely on application-level idempotent receipts, transactions, and correctness metrics.

## 23. Runbook When Suspecting Abnormal Redis Commands

**Example:** API slows down; suspect Java code accidentally calls `HGETALL` on a huge Hash.

1. Record UTC timestamp, Redis service/node, API route, and breached SLO.
2. Read `INFO commandstats` to confirm whether `hgetall` call rate increased.
3. Read `SLOWLOG GET 10` **over a secure channel**, limiting row count; never paste raw args into public tickets.
4. Use Java tracing to pinpoint the code path calling `HGETALL` and request grouping.
5. Inspect `MEMORY USAGE`/cardinality on a **lab key or approved sample key**—never run `KEYS *` in production.
6. If sequence inspection is still needed, reproduce on **staging with synthetic data** and run a brief `MONITOR`.
7. If a real production incident demands `MONITOR`, obtain approval, assess privacy/scope, set strict duration bounds, and assign an owner.
8. Immediately afterward, close the `MONITOR` connection and purge/retire captured output per policy.
9. Fix the query pattern (e.g., `HSCAN`/pagination) and benchmark p99.
10. Re-check `INFO`/`SLOWLOG`/Java metrics to confirm no regression.

**Never** conclude "`HGETALL` is slow" solely from seeing it appear frequently in `MONITOR`; verify latency metrics and object sizes.

## 24. Runbook When MONITOR Causes Load Spikes

Symptoms include p99 jumping right after a debug session starts alongside higher CPU, network egress, or output buffers.

1. Inspect `INFO stats`, `INFO clients`, and CPU/network metrics.
2. Identify the `MONITOR` connection via `CLIENT LIST` and operator checks.
3. **Ask the operator to terminate `MONITOR`** on their controlled terminal/collector.
4. If an orphaned session causes a severe outage, SRE may apply `CLIENT KILL` under an approved runbook after verifying exact client ID/address so live business traffic is not severed.
5. Confirm p99 and network egress drop back to baseline.
6. Audit ACL permissions: why was that account able to invoke `MONITOR`? Did it violate least privilege?
7. Check whether terminals, files, or logs captured sensitive arguments; trigger security response if needed.
8. Write a postmortem, tighten monitoring guardrails, and conduct training.

`CLIENT KILL` mutates live connection state; it is not part of read-only labs and **must never be run unapproved in production**.

### 24.1. Why Stopping the Collector May Not Instantly Drop RAM

If the server still holds unreleased output buffers, memory gauges can take time to recede; allocators may also retain freed pages for reuse. Watch the trend rather than assuming killing the session failed just because RSS did not drop immediately.

## 25. Runbook When Sensitive Data Leak via MONITOR Is Suspected

1. **Halt collection immediately** by terminating the `MONITOR` session or collector safely.
2. Determine scope: Redis node, time window, account, commands/keys exposed, logging destinations, and who had access.
3. **Never copy sensitive payloads** into tickets or chats to ask for help. Share redacted metadata over secure incident channels.
4. Trace everywhere `MONITOR` output landed: shell transcripts, terminal logs, Kafka/ELK, alert attachments, screenshots, backups, or analytics.
5. Partner with security/privacy teams to classify data and execute containment.
6. If credentials/tokens may be exposed, execute **rotation/revocation** per risk assessment—avoid uncoordinated rotation that triggers downtime.
7. Restrict read/export access and apply retention/secure deletion across downstream systems.
8. Audit granted ACLs, timeboxes, and access history.
9. Replace the collection design with aggregated metrics/tracing that omit sensitive arguments.
10. Document timeline, lessons learned, and preventive controls.

**Note:** even after Redis keys expire by TTL, `MONITOR` captures stored elsewhere **do not expire automatically with Redis TTLs**. Enforce retention independently.

## 26. Lab 1 — Observing Command Streams with Synthetic Data

**Mandatory prerequisite:** an **isolated Redis instance you own or are authorized to test**, never shared dev/prod holding user data. Use keys prefixed `lab:obs:009:...`. Never post real outputs externally.

### 26.1. Terminal A: Start MONITOR

```bash
redis-cli -h 127.0.0.1 -p 6379 MONITOR
```

Keep Terminal A open very briefly. Do not append `> commands.log` or pipe to third-party tools; observe directly inside the test terminal.

### 26.2. Terminal B: Send Demo Commands

```bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:obs:009:item notebook
redis-cli -h 127.0.0.1 -p 6379 GET lab:obs:009:item
redis-cli -h 127.0.0.1 -p 6379 HSET lab:obs:009:profile name demo tier free
redis-cli -h 127.0.0.1 -p 6379 HGET lab:obs:009:profile tier
redis-cli -h 127.0.0.1 -p 6379 EXPIRE lab:obs:009:item 120
```

Observe:
- Do command names match?
- Does each `redis-cli` invocation open a connection from a different ephemeral port?
- Does `MONITOR` print **both keys and argument values**?
- Does `MONITOR` show the value `GET` returned or command duration? (**No**.)

### 26.3. Stop MONITOR

Return to Terminal A, press **Ctrl+C**, and confirm the client exits. Never leave a `MONITOR` terminal dangling after finishing the exercise.

### 26.4. Clean Up Only Lab Keys

```bash
redis-cli -h 127.0.0.1 -p 6379 UNLINK lab:obs:009:item
redis-cli -h 127.0.0.1 -p 6379 UNLINK lab:obs:009:profile
```

Never run `FLUSHDB`/`FLUSHALL` or touch unrelated keys.

## 27. Lab 2 — Answering Similar Questions Without Enabling MONITOR

On the lab Redis:

```redis
INFO commandstats
INFO stats
INFO clients
LATENCY LATEST
SLOWLOG LEN
SLOWLOG GET 5
```

Record:
1. Did `calls` for `GET`, `SET`, and `HGET` increase after Lab 1?
2. How did `total_commands_processed` change?
3. Does `SLOWLOG GET 5` list the demo commands? (Likely not, if they executed faster than threshold.)
4. Does `LATENCY LATEST` show events? (May be empty if monitor threshold is disabled.)
5. Why is taking counter deltas across two samples spaced a few seconds apart more useful than dumping raw totals?

### 27.1. Takeaways from Both Labs

- `MONITOR` reveals **commands + arguments** at the cost of overhead and data exposure.
- `INFO commandstats` reveals **command-type mix** and rates without exposing values.
- `SLOWLOG` reveals **slow commands**, which may still contain arguments requiring protection.
- `LATENCY` reveals **server events and latency distributions** essential for SLOs.
- Java tracing captures request context while needing strict safeguards against logging secrets.

## 28. Lab 3 — Analyzing Hypothetical Overhead Data

Suppose two phases run on a **dedicated Redis lab** under identical workloads:

| Metric | A: Without MONITOR | B: One MONITOR |
| --- | ---: | ---: |
| Offered workload | 20,000 ops/s | 20,000 ops/s |
| Redis processed throughput | 19,800 ops/s | 18,600 ops/s |
| User CPU | 62% | 79% |
| Network output | 12 MiB/s | 31 MiB/s |
| p99 latency | 3.0 ms | 7.2 ms |
| Timeouts/sec | 1 | 14 |

**All numbers are strictly hypothetical.** From this table, under test conditions, `MONITOR` **correlates** with higher CPU/network/p99 and lower throughput. Establishing causality requires controlling workload, warm-up, phase ordering, and background jobs.

### 28.1. Analyzing Relative Change

```text
Throughput change = (18600 - 19800) / 19800 ≈ -6.1%
p99 change        = (7.2 - 3.0) / 3.0 = +140%
Network change    = 31 / 12 ≈ 2.58×
```

Never cite `-6.1%` or `+140%` as "official Redis MONITOR performance." This is merely arithmetic on hypothetical numbers without confidence intervals, outliers, or workload variations.

### 28.2. What If MONITOR Shows Negligible Overhead in a Test?

The instance may simply have abundant spare capacity, light traffic, or tiny argument payloads. Never conclude it is harmless at 10× load or peak hours. Even when CPU stays low, **sensitive-data exposure risk remains unchanged**.

## 29. Pre-Use Decision Gate for MONITOR

Use this checklist to decide whether `MONITOR` is genuinely justified:

| Gate Question | If Not Met |
| --- | --- |
| Does the question truly require per-command/argument sequences rather than aggregates? | Use `INFO`/`LATENCY`/`SLOWLOG`/tracing |
| Can you reproduce it with synthetic data on staging? | Prefer staging |
| Confirmed no customer PII or secrets will be captured? | Do not enable in production |
| Approved by SRE/security/privacy per policy? | Do not enable |
| Temporary least-privilege account and TLS ready? | Do not enable |
| Exact node/slot/service scope narrowed? | Investigate topology first |
| Timebox and responsible owner assigned to close session? | Do not enable |
| Baseline CPU/network/p99 and stop thresholds recorded? | Establish baselines first |
| Output destination and retention approved? | Do not pipe to logs |
| Alternative plan or rollback ready? | Prepare first |

A valid debug session is **brief, justified, owned, and explicitly bounded**—never an open-ended collector.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `MONITOR` as a 24/7 dashboard | CPU/network overhead and data leaks | `INFO` + exporter + tracing |
| Treating `MONITOR` as a microsecond profiler | Wrong conclusions about execution time | `SLOWLOG` / `LATENCY HISTOGRAM` |
| Subtracting timestamps of consecutive `MONITOR` lines | Measures inter-arrival gaps, not execution | Client histograms, `SLOWLOG` |
| Assuming `MONITOR` outputs `GET` results | Misreads data when debugging correctness | App/DB tests |
| Assuming every command always appears unredacted | Incomplete/flawed audit trails | Schema-based business audit events |
| Assuming `AUTH` redaction protects all secrets | Tokens in `SET`/keys/scripts still leak | Treat all output as sensitive |
| Piping `MONITOR \| grep` to save Redis CPU | Server still formats and sends the whole stream | Aggregate/server metrics |
| Assuming one Cluster node sees all commands | Misses other shards | Topology + per-node metrics |
| Assuming `MONITOR` on a replica sees primary writes | Misreads role | Check `ROLE`/`CLUSTER SHARDS` |
| Assuming multiple monitors cost nothing extra | Inflates output buffers and egress | Limit concurrent sessions |
| Writing `MONITOR` to a file then deleting it | Backups/log shippers retain copies | Never save raw outputs |
| Pasting `MONITOR` screenshots in public tickets | Exposes keys, values, and client IPs | Redact, use secure channels |
| Empty `SLOWLOG` means zero latency | Misses network, fork, and fsync pauses | `LATENCY` + host metrics |
| Assuming `SLOWLOG` is safe because it's slow-only | Still contains command arguments | Restrict access and retention |
| Treating `INFO commandstats` average as p99 | Misses tail latency | Histograms and tracing |
| Calling `INFO` on every HTTP request | Self-inflicted load | Periodic polling |
| Putting raw keys in Prometheus labels | Cardinality explosion and PII leak | Low-cardinality labels |
| Granting `+@all` to `metrics-user` | Over-privileged account | Least-privilege ACLs |
| Thinking remote `MONITOR` uses no Redis CPU | Misunderstands where formatting happens | Measure server overhead |
| Forgetting Ctrl+C after debugging | `MONITOR` runs indefinitely | Timebox and verify `CLIENT LIST` |
| Running `CLIENT KILL` without checking ID | Disconnects live app traffic | Runbook and approval |
| Using `MONITOR` to audit write commits | Lacks outcomes, durability, replay | Business audit / outbox |
| Using `MONITOR` instead of AOF/RDB backups | Cannot restore state | Persistence and restore drills |

## 31. Self-Test Questions

**Q1.** In what format does `MONITOR` return data? Is it a durable history?

**Q2.** A `MONITOR` line timestamp is 15 ms after the previous line. Can you conclude the prior command took 15 ms?

**Q3.** Why does `MONITOR` not automatically display the return value of `GET`?

**Q4.** What are possible reasons a command does not appear in `MONITOR`?

**Q5.** Why is running `MONITOR` on node P1 of a Redis Cluster insufficient to observe all keys?

**Q6.** Does running `MONITOR` on one replica reveal all client reads across other replicas?

**Q7.** List at least four sources of `MONITOR` overhead.

**Q8.** Does filtering `MONITOR` with `grep SET` reduce formatting or network load on Redis?

**Q9.** Why can a key name be sensitive even when values are masked?

**Q10.** Does redacting a few auth commands guarantee tokens in `SET`/`HSET` are hidden?

**Q11.** What does `INFO commandstats` return, and what does it lack compared to `MONITOR`?

**Q12.** Is `cmdstat_get.usec_per_call` Redis p99?

**Q13.** How do `SLOWLOG` and `MONITOR` differ in data captured and timing metrics?

**Q14.** Is `SLOWLOG` automatically safe to publish raw on public dashboards?

**Q15.** How does `LATENCY HISTOGRAM` differ in focus from `LATENCY LATEST`/`HISTORY`?

**Q16.** If `LATENCY` monitor is disabled and returns empty output, what should you conclude?

**Q17.** What sensitive details can `CLIENT LIST` expose?

**Q18.** What two problems arise from logging Redis keys/values into Prometheus labels?

**Q19.** When should you instrument Java request spans instead of enabling `MONITOR`?

**Q20.** Can `MONITOR` replace a durable business audit trail? Why or why not?

**Q21.** If `MONITOR` was left running in production and p99 spiked, what is your first action?

**Q22.** When suspecting a token leak via `MONITOR`, should you paste raw output into a ticket to ask for help?

**Q23.** Does `MONITOR` replace `INFO replication` for checking replica ACK lag?

**Q24.** In the lab, after finishing observation, what must you do with the `MONITOR` terminal and demo keys?

### Suggested Answers

1. A stream of command text over a connection; no replay or durability guarantees.
2. No, that is only the gap between observed arrival/processing timestamps.
3. `MONITOR` logs command inputs and arguments, not response bodies.
4. Routed to another node, internal commands, security omissions, disconnects, or version/proxy behavior.
5. Other slots live on other primaries, and reads may route to replicas.
6. No; each node observes only its own local perspective.
7. CPU formatting, output buffers, network egress, collector/terminal load, and event-loop contention.
8. No; client-side filtering happens after the server formats and sends the stream.
9. Keys may embed emails, tokens, account IDs, or tenant info.
10. No; Redis cannot identify application-defined secrets.
11. Per-command calls, total `usec`, and averages; omits command sequences, keys, and values.
12. No; it is average server execution time.
13. `SLOWLOG` selects commands exceeding a slow threshold and records duration; `MONITOR` streams commands without measuring duration.
14. No; `SLOWLOG` can contain keys and arguments.
15. Histograms capture per-command latency distributions; monitor events capture threshold-crossing event types.
16. Data is missing due to config, not zero latency.
17. IPs/ports, client names/users, and infrastructure metadata.
18. Cardinality explosion and sensitive data leaks.
19. Whenever you need request context, client RTT, cache policy visibility, or service attribution.
20. No; it lacks execution outcomes, durable replay, and business ordering/commit guarantees.
21. Locate the `MONITOR` session, terminate it cleanly, monitor resource recovery, and audit permissions/captured data.
22. No; use secure incident channels with redacted metadata.
23. No; inspect replication offsets, links, and counters.
24. Press Ctrl+C to stop `MONITOR`, verify the session closed, and `UNLINK` only the lab keys.

## 32. Production Checklist: Sufficient Yet Non-Invasive Observability

| Item | Required Decision | Evidence |
| --- | --- | --- |
| Goal | Does the question truly require command sequences? | Incident ticket |
| Scope | One Redis node/shard or entire cluster? | Node ID / `CLUSTER SHARDS` |
| Default metrics | `INFO commandstats`/`stats`/`cpu`/`memory` | Dashboard |
| Latency | `SLOWLOG`, `LATENCY` events/histograms, client p99 | Time series |
| Java | Spans/metrics omit raw keys and values | Instrumentation review |
| ACLs | App/metrics accounts lack `MONITOR` | Permissions audit |
| TLS/Network | Redis endpoints protected | TLS/network policies |
| Secrets | Excluded from keys and traces | Data classification |
| PII | Raw command streams banned from logs | Privacy review |
| Timebox | Debugging strictly time-limited | Session tracking |
| Collector | Never pipe raw output to third-party logs | Logging controls |
| Performance | Baseline CPU/network/p99 and stop threshold set | Benchmark |
| Cluster | Correct primary/replica per slot identified | Topology checks |
| Audit | Durable business events separated from `MONITOR` | Audit architecture |
| Retention | Debug captures follow purge/retention rules | Security policy |
| Stop condition | Named owner responsible for closing `MONITOR` | Runbook |
| Incident | Leak response and token rotation procedure ready | Security response |
| Validation | Post-debug p99/CPU confirmed back to baseline | Before/after metrics |

## References

- [Redis MONITOR — command streaming, performance warning, and security notes](https://redis.io/docs/latest/commands/monitor/)
- [Redis INFO — commandstats, stats, clients, memory, replication](https://redis.io/docs/latest/commands/info/)
- [Redis SLOWLOG — slow commands and execution time](https://redis.io/docs/latest/commands/slowlog/)
- [Redis LATENCY LATEST — latest latency events](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis LATENCY HISTORY — event history](https://redis.io/docs/latest/commands/latency-history/)
- [Redis LATENCY DOCTOR — diagnostic suggestions](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis LATENCY HISTOGRAM — per-command latency distribution](https://redis.io/docs/latest/commands/latency-histogram/)
- [Redis CLIENT LIST — client connection states](https://redis.io/docs/latest/commands/client-list/)
- [Redis ACL — user, command, and key-pattern permissions](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis security — network, authentication, TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/)
- [Redis diagnosing latency — network, fork, disk, and latency monitor](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis Cluster specification — routing, hash slots, primary/replica](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis replication — offsets, lag, and full/partial sync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Jedis — Java client and connection management](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Pub/Sub — event delivery limitations](https://redis.io/docs/latest/develop/pubsub/)

**Key Takeaway:** `MONITOR` shows **Redis commands and arguments** in real time on a single node—handy for short-term debugging, yet **not a latency profiler, devoid of command results, and not a durable audit log**. Formatting and streaming every command imposes **CPU, memory, network, and p99 overhead**; client-side filtering with `grep` does not reduce server work. Key names, values, script arguments, and client metadata can expose **PII, tokens, and secrets**, even when Redis masks certain sensitive commands. **By default, rely on `INFO commandstats`, `LATENCY`, controlled `SLOWLOG`, and Java tracing that omits raw payloads; enable `MONITOR` only in labs or approved, time-boxed incidents with strict ACL/TLS/retention controls, and close the session immediately after diagnosis.**
