# Building Conditional Redis Operations with Explicit Data Formats and Durability Policies

## Practice Objectives

A Redis command returning success is not enough to prove a business operation is correct. The application must also know how data is encoded, where update conditions are checked, when keys expire, and under which scenarios outcomes may be lost.

In this integrated lab, we build a store for **temporary price quotes** in a Java application. Redis fits key-based access and short expiration lifecycles. Once a customer accepts a quote, the application must transfer the outcome to a store whose durability policy matches orders. Never treat an existing Redis key as proof of payment or inventory commitment.

After this lesson, you will be able to:

- Create a key only when it does not exist and attach expiration inside the creation operation itself.
- Update based on a previously read version, detecting two clients editing the same quote concurrently.
- Specify JSON encoding, numeric representations, version tokens, and stale-read possibilities.
- Distinguish execution atomicity, replication, disk persistence, and post-failover consistency.
- Handle unknown outcomes when connections drop and measure data-loss bounds for the deployment configuration.

## 1. Scenario and Business Contract

The application has three main operations:

| Operation | Precondition | Expected outcome |
|---|---|---|
| Create quote | Key does not exist; expiration time is in the future | Create exactly one value with expiration |
| Read quote | Key exists and data is readable | Return data alongside its version token |
| Update quote | Current value matches the exact version the editor read | Replace entire JSON, preserving expiration |

We establish the following rules:

1. Each quote gets a fresh, collision-resistant identifier; never reuse IDs of expired quotes.
2. Maximum lifetime is 15 minutes. Edits do not extend expiration.
3. Every accepted edit generates a new `revisionToken`. An attempt's token must stay unchanged when retrying that same attempt.
4. Services writing data must go through the same contract. Redis credentials must never be issued to browsers or end users.
5. Quotes may be lost within documented bounds. If the business cannot tolerate data loss, Redis must sit inside a design backed by an appropriate durable source.

This applies the key-value model for Java NoSQL access. MongoDB may fit better if flexible field queries and long-term document storage are needed; Cassandra is typically designed around distributed partitioned access patterns; Neo4j suits graph relationship queries. Here, the only primary access path is `quoteId`, so no secondary indexes are built over JSON fields.

## 2. Key Design and Data Format

### 2.1. Key Convention

Example:

```text
lp:quote:v1:{6e755efd-8757-43ac-a506-c3ef9412d1f0}:value
```

Components identify the application, data type, key contract version, and quote ID. Braces `{...}` act as a hash tag for Redis Cluster: keys sharing the braced substring land in the same hash slot. For example, a receipt key for this quote could share the same hash tag.

Never use one shared hash tag for all quotes: that funnels all load into a single slot. Key-name versioning also does not replace the schema version inside the payload.

### 2.2. JSON Stored as a Redis String

```json
{
  "schemaVersion": 1,
  "quoteId": "6e755efd-8757-43ac-a506-c3ef9412d1f0",
  "creationId": "d7f19144-f61d-45aa-b03a-9070651d5492",
  "revisionToken": "d6b6fa65-57b8-43be-8584-04936439eb63",
  "status": "DRAFT",
  "currency": "VND",
  "amountMinor": "125000",
  "expiresAtEpochMs": 1796014800000
}
```

The timestamp above only illustrates format; at runtime, generate an actual future deadline.

| Field | Contract |
|---|---|
| `schemaVersion` | Integer; unsupported versions must raise explicit errors |
| `quoteId` | Matches identifier in key; immutable |
| `creationId` | Immutable creation token; aids reconciliation when retrying creation |
| `revisionToken` | Fresh token generated for each accepted edit |
| `status` | Value belonging to API-permitted states |
| `currency` | Currency code; never inferred from the JVM host locale |
| `amountMinor` | Non-negative integer string in the smallest unit defined by business rules |
| `expiresAtEpochMs` | Unix milliseconds, immutable across the quote's lifetime |

For VND, business rules in this example define one stored unit as one dong. For other currencies, unit rules must be declared separately. Never use `double` for money calculations. Java can parse `amountMinor` into `BigInteger` or bounded integers; percentage calculations must define rounding rules.

Additional conventions:

- UTF-8 encoding; maximum size of **the entire encoded JSON** is 64 KiB.
- Never place Java class names or Java serialization payloads into data shared across services.
- Never rely on JSON field ordering to define business equivalence.
- Readers handle optional fields per compatibility rules; missing required fields or unsupported schemas must fail as data errors, never masquerade as "not found".
- Writers preserve immutable fields and validate state transitions before sending Redis commands.

We will compare the full JSON string for CAS. Thus readers must keep the **exact raw string read** to use as the update precondition. Do not parse and re-serialize the old version: whitespace or field-order changes produce a different string. New payloads are serialized once and kept identical across retries of the same operation.

## 3. Why Plain Read-Then-Write Loses Updates

Suppose A and B both read version `r1`:

```text
A reads r1                  B reads r1
A computes new quote        B computes new quote
A SETs value r2
                            B SETs value r3
```

B overwrote A's result even though B never saw `r2`. Individual `GET` or `SET` commands being atomic does not make this entire sequence a conditional operation.

Common options:

| Approach | Condition actually checked | Limitations |
|---|---|---|
| `SET ... NX` | Key does not exist | Suits creation, does not verify previously read version |
| `SET ... XX` | Key currently exists | Can still overwrite someone else's newer version |
| `WATCH` and `MULTI`/`EXEC` | Watched keys did not change before `EXEC` | Must handle aborted transactions and manage connections properly |
| Lua compare-then-write | Current value exactly equals expected value | Must bound execution time and define outcomes clearly |

This lab chooses Lua for single-key conditional updates. There is no need for an external distributed lock just to perform compare-and-set.

## 4. Creation: Combining Existence Check and Expiration

Basic pattern:

```redis
SET lp:quote:example "payload" NX PX 900000
```

This command sets value and TTL atomically in one step. Never split into `SETNX` followed by `PEXPIRE`: if the process crashes between them, the key persists without expiration.

For quotes, the deadline must remain fixed across retries. If every retry granted another 15 minutes, a stale request could outlive its contract. We use an absolute expiration timestamp `PXAT` and check deadlines against Redis's clock in a script.

Deployments must support `PXAT` and `KEEPTTL`; verify support in your target Redis version and environment before applying code. Never silently drop options when an environment lacks support.

### 4.1. Lua Script for Quote Creation

```lua
-- KEYS[1]: quote key
-- ARGV[1]: serialized JSON
-- ARGV[2]: expiresAtEpochMs, decimal digits string

local maxBytes = 65536
local maxLifetimeMs = 900000

if #ARGV[1] == 0 or #ARGV[1] > maxBytes then
    return 'INVALID_SIZE'
end

if not string.match(ARGV[2], '^%d+$') then
    return 'INVALID_DEADLINE'
end

local deadline = tonumber(ARGV[2])
local serverTime = redis.call('TIME')
local nowMs = tonumber(serverTime[1]) * 1000
    + math.floor(tonumber(serverTime[2]) / 1000)

if not deadline or deadline <= nowMs then
    return 'EXPIRED'
end

if deadline > nowMs + maxLifetimeMs then
    return 'DEADLINE_TOO_FAR'
end

local result = redis.call(
    'SET', KEYS[1], ARGV[1], 'NX', 'PXAT', ARGV[2]
)

if result then
    return 'CREATED'
end

return 'EXISTS'
```

`TIME` and arithmetic here are solely for millisecond deadlines in the current epoch range; never use Lua numbers for large monetary amounts or arbitrary 64-bit counters. `expiresAtEpochMs` inside the JSON and the second argument must originate from the same validated object.

The script executes one write command at the end after validation. Redis prevents other client commands from interleaving between checks and writes. This protects the creation condition on the node handling the key; it adds no disk or failover guarantees by itself.

### 4.2. Meaning of Creation Results

- `CREATED`: Redis executed the creation in this call.
- `EXISTS`: key already holds a value; read and reconcile against contract, never assume it came from the same request.
- `EXPIRED`: deadline already passed; do not auto-extend to push an old request through.
- `INVALID_SIZE`, `INVALID_DEADLINE`, `DEADLINE_TOO_FAR`: invalid request; fix request or clock configuration, do not blindly retry.

Upon receiving `EXISTS`, the API can read the JSON and compare immutable `creationId` to recognize a previously executed creation. Both identity and committed business payload must match; same token with different payload is a token misuse error.

TTL bounds the reconciliation window as well. Once a key expires, its absence does not prove the creation never succeeded.

## 5. Updating via CAS While Preserving Expiration

CAS stands for compare-and-set: write only if the current value still matches the value the client read.

### 5.1. Lua Script for Update

```lua
-- KEYS[1]: quote key
-- ARGV[1]: exact raw JSON string read earlier
-- ARGV[2]: exact new JSON string

local maxBytes = 65536

if #ARGV[1] == 0 or #ARGV[1] > maxBytes
    or #ARGV[2] == 0 or #ARGV[2] > maxBytes then
    return 'INVALID_SIZE'
end

local current = redis.call('GET', KEYS[1])
if not current then
    return 'MISSING'
end

if current ~= ARGV[1] then
    return 'CONFLICT'
end

local remainingMs = redis.call('PTTL', KEYS[1])
if remainingMs == -1 then
    return 'TTL_REQUIRED'
end

if remainingMs <= 0 then
    return 'MISSING'
end

redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 'UPDATED'
```

`KEEPTTL` preserves the key's existing expiration time. Issuing plain `SET key value` drops the current TTL; passing `PX 900000` extends the lifetime. Both violate this quote contract.

Special return values of `PTTL`:

| Return value | Interpretation in this lab |
|---|---|
| `-2` | Key no longer exists |
| `-1` | Key exists without expiration; violates data policy |
| `0` or tiny positive number | About to expire; application should not assume enough time remains for follow-up steps |

If the key holds the wrong Redis type, `GET` raises a Redis error. That indicates a data contract or namespace collision error, not `MISSING`. Preserve this distinction to catch components writing Hashes/Lists into a String namespace.

The script compares exact strings; it does not validate JSON schemas or user permissions. The Java API parses, validates, authorizes, and builds the new payload. If multiple applications write to the same namespace directly, all must follow the contract or route writes through one unified service.

### 5.2. Version Tokens and Returning to Prior Values

If payloads held only business state, a string could change from A to B and back to A. A client holding A would not notice the intervening change. This is the classic ABA problem.

Every valid edit must generate a fresh `revisionToken` and never reuse old tokens. Even if the price returns to an earlier amount, the JSON differs because the token changed. Random UUIDs suit cases tolerating negligible collision odds; if strict ordering proof or zero-collision uniqueness is required, use a version generator providing that guarantee.

A retry of the same operation keeps the newly generated payload and token intact. Never generate a new token per network send, or you lose the ability to recognize retries of the same logical attempt.

### 5.3. Atomicity Does Not Mean Rollback

Lua prevents commands from other clients from interleaving during script execution. However, if a script executes a write and fails on a later command, prior writes do not automatically roll back like a transactional database with undo logs.

Both scripts above deliberately validate first and issue one write at the end. When extending across multiple keys, analyze partial failures, resource limits, and hash-slot rules. Never assume every multi-command script is all-or-nothing.

## 6. Calling from Java with Lettuce

The snippet below illustrates the Redis access layer. `CREATE_LUA` and `UPDATE_LUA` are multiline strings holding the exact scripts above. Production applications must configure Lettuce dependencies, JSON mappers, and validators matching their stack.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class QuoteStore implements AutoCloseable {
    private static final int MAX_BYTES = 65_536;

    private final StatefulRedisConnection<String, String> connection;
    private final RedisCommands<String, String> commands;
    private final String createLua;
    private final String updateLua;

    public QuoteStore(RedisClient client, String createLua, String updateLua) {
        this.connection = client.connect();
        this.commands = connection.sync();
        this.createLua = createLua;
        this.updateLua = updateLua;
    }

    private static String key(UUID quoteId) {
        return "lp:quote:v1:{" + quoteId + "}:value";
    }

    private static void checkSize(String value) {
        if (value == null) {
            throw new IllegalArgumentException("JSON is required");
        }
        int bytes = value.getBytes(StandardCharsets.UTF_8).length;
        if (bytes == 0 || bytes > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid UTF-8 payload size");
        }
    }

    public synchronized String readRaw(UUID quoteId) {
        return commands.get(key(quoteId));
    }

    public synchronized String create(
            UUID quoteId, String newJson, long expiresAtEpochMs) {
        checkSize(newJson);
        return commands.eval(
            createLua,
            ScriptOutputType.VALUE,
            new String[] {key(quoteId)},
            newJson,
            Long.toString(expiresAtEpochMs)
        );
    }

    public synchronized String compareAndSet(
            UUID quoteId, String expectedRawJson, String newJson) {
        checkSize(expectedRawJson);
        checkSize(newJson);
        return commands.eval(
            updateLua,
            ScriptOutputType.VALUE,
            new String[] {key(quoteId)},
            expectedRawJson,
            newJson
        );
    }

    @Override
    public synchronized void close() {
        connection.close();
    }
}
```

`RedisClient` should be managed at application lifecycle scope and `shutdown()` on exit. This example connects to standalone Redis or an appropriate primary endpoint; Redis Cluster requires Cluster client and routing configuration. Having hash tags in key names does not turn `RedisClient` into a Cluster client.

Lettuce supports multiple connection patterns; synchronizing methods here simply illustrates a clean access flow. `synchronized` does not prevent races across multiple Java instances. The real condition is enforced inside Redis.

Application edit flow:

```text
1. GET and keep raw JSON intact.
2. Parse raw JSON; verify schema, quoteId, deadline, and edit permissions.
3. Validate state transition; compute amount using business rules.
4. Build new JSON with a fresh revisionToken, keeping original creationId and deadline.
5. Call compareAndSet(old raw, new raw).
6. UPDATED -> apply durability acknowledgment policy.
   CONFLICT -> return conflict or re-read and recompute business logic.
   MISSING -> report expired/not found per API contract.
   TTL_REQUIRED -> record data policy violation for investigation.
```

Never catch all exceptions and translate them to "not found". Timeouts, disconnects, ACL errors, wrong key types, and missing keys mean different things.

## 7. What Must a Durability Policy Answer?

Durability is not a single on/off toggle. Before choosing settings, state clearly:

- How many acknowledged quotes can be lost, under which failures?
- When the primary dies, what data might still exist on the promoted replica?
- If the whole cluster restarts, where can data be recovered from?
- How long does recovery take, and has it been measured?
- When required acknowledgment cannot be met, what does the API return?

### 7.1. Separating Layers of Protection

| Mechanism | What it solves | What it does not guarantee by itself |
|---|---|---|
| Lua script | Checks and writes execute without other clients interleaving on the executing node | Does not flush to disk or survive arbitrary failovers |
| Replicas | Maintain copies as replication progresses | Does not mean every acknowledged write has reached every replica |
| `WAIT` | Waits for a number of replicas to acknowledge prior writes on the connection | Does not turn Redis into a strong-consensus store; does not confirm disk fsync |
| RDB | Recovers from the last completed snapshot | Writes after the snapshot can be lost |
| AOF | Logs writes for replay on recovery | Data-loss window depends on fsync policy and lower storage layers |
| TTL | Ends logical key lifetime | Not a durability mechanism |

If stored purely in memory, losing all nodes holding a shard loses all live quotes. Replicas help survive some outages, yet do not replace recovery plans and durable storage.

### 7.2. Sample Configuration Requiring Verification

A test environment might start with:

```conf
appendonly yes
appendfsync everysec
maxmemory-policy noeviction
```

Meaning to document alongside the config:

- AOF is enabled for log-based recovery.
- `everysec` is often described as having roughly a one-second data-loss window in certain crashes, not an absolute promise of "never lose more than one second". Behavior also depends on fsync scheduling, storage hardware, and failure type.
- `noeviction` avoids actively evicting live quotes to free memory. When out of memory, allocating writes can fail; the app must handle errors and the system needs memory headroom.

This is a practice example, not a universal default. If eviction is chosen for caches, the API must accept keys vanishing before TTL. If choosing `appendfsync always`, benchmark write cost on real hardware and still analyze storage failures; never describe it as absolute protection against all hardware faults.

### 7.3. Using WAIT Properly

The following executes sequentially on **the same connection to the primary that received the write**:

```redis
EVAL "...update script..." 1 lp:quote:example "old" "new"
WAIT 1 200
```

The second command waits up to the configured timeout for at least one replica to acknowledge replication of prior writes on that connection. In Lettuce, the corresponding API is typically called via `waitForReplication`; verify the signature against your project's driver version.

In Redis Cluster, ensure `WAIT` goes over the exact node/connection that accepted the write, never to an arbitrary other node. Never embed `WAIT` inside a Lua script expecting it to block like an external wait step.

Mandatory handling points:

1. Interpret update results only after the script returns `UPDATED` or creation returns `CREATED`.
2. If `WAIT 1 200` returns `0`, the write **may still have succeeded** on the primary. It indicates missing replication ack, not a rollback.
3. If the connection drops between the two commands, replication outcome is unknown. A new connection does not inherit the old connection's write history to issue the same certification.
4. Even when `WAIT` meets the replica count, failover still requires analyzing replica promotion rules and cluster state; never claim linearizability from `WAIT` alone.
5. `WAIT` does not replace fsync policies. If your environment offers and uses dedicated AOF durability acks, verify support conditions and exact acknowledgment semantics.

An API contract can distinguish `APPLIED`, `APPLIED_REPLICATION_ACKED`, and `OUTCOME_UNKNOWN`. Name acknowledgment levels after actual evidence; avoid a single `durable=true` flag masking differing setups.

## 8. Timeouts, Retries, and Unknown Outcomes

### 8.1. Commands Can Execute Even When Java Sees an Error

```text
Java sends CAS -> Redis writes successfully -> connection drops -> Java never receives UPDATED
```

Retrying a write after a network error does not imply the first attempt never ran. That is why operation tokens and immutable retry payloads are essential.

After a CAS timeout:

| Value re-read from primary | What can be concluded? |
|---|---|
| Exact match with new payload carrying this attempt's revisionToken | The version created by this attempt is present at read time |
| Exact match with old expected payload | Safe to retry the same CAS; condition will still be checked atomically |
| A different version | Conflict or subsequent update occurred; insufficient evidence that prior attempt failed |
| Key missing | Could have expired, been lost during failover, or never created; insufficient to prove history |

Reading from replicas can return stale data. When reconciling a recently timed-out write, read from the primary matching the write path while respecting failover bounds.

If a successful write was lost in failover, re-reading cannot reconstruct what was lost. Tokens reconcile existing state; tokens do not create durability by themselves.

### 8.2. When You Must Answer Definitively for Old Requests

If the API must return the outcome of an operation even after later edits, store receipts keyed by `operationId` for a documented window. Receipts must include request identity, payload digest, and recorded outcome.

When extending Lua to write both data and receipt:

- Involved keys must share the same hash slot in Redis Cluster.
- Check receipt and payload before acting; same `operationId` with different request must be rejected.
- Set receipt TTL longer than the supported retry window; never claim infinite idempotency with finite receipts.
- Analyze script errors after the first write since Lua does not roll back prior writes.
- Apply the durability policy to receipts too; a receipt lost together with data adds no stronger guarantee.

If results must outlive the quote lifecycle or serve as financial evidence, persist receipts in an appropriate durable store. Updating Redis plus another database is a multi-system problem; calling two APIs sequentially never makes them an atomic transaction.

### 8.3. Bounded Retry Policy

Retry transient connection errors with a max attempt count, overall request deadline, and jittered backoff. Retries keep the original `operationId`, payload, and deadline.

Never auto-retry indefinitely on:

- `CONFLICT`: re-read and recompute business logic or return conflict to the caller.
- `EXPIRED`/`MISSING`: handle quote lifecycle rather than silently recreating stale state.
- `TTL_REQUIRED`, wrong key type, or unsupported schema: data/policy bugs requiring investigation.
- ACL or OOM errors: fix configuration or capacity rather than creating a retry storm.

## 9. Consistency, Scaling, and Operational Limits

### 9.1. Atomicity Boundaries

Two clients running CAS on the same expected value: at most one transition from that value to a new value succeeds, provided every writer honors the token contract and data does not revert to stale values.

This does not imply multi-quote transactions, inventory deductions, and order creation in one step. If accepting a quote triggers stock deduction, design separate transaction boundaries and recovery procedures.

### 9.2. Short Scripts and Hot Keys

Lua scripts must run fast because long scripts block other commands on the node. The 64 KiB cap bounds transfer and comparison cost, yet p95/p99 latency must still be measured under real data and load.

Never scan entire namespaces or process unbounded lists inside scripts. If one quote is edited relentlessly by many clients, it remains a hot key; adding shards does not split contention on a single key.

### 9.3. Security and Observability

Configure TLS and ACLs per environment; grant only required commands and namespaces. Scripts do not bypass ACLs: the executing account still needs privileges for every called command.

Monitor at least:

- Create/read/CAS latencies and timeout rates.
- Counts of `CONFLICT`, `MISSING`, `TTL_REQUIRED`, and type/schema errors.
- Missing replica ack counts under your chosen ack policy.
- Memory usage, OOM errors, evictions if enabled, and persistence/replication status.
- Post-timeout reconciliations for unknown outcomes.

Never log full JSON payloads or connection URIs containing passwords. Logging `quoteId`, `operationId`, outcome categories, and timings is fine; consider hashing IDs if data policies require. Never use `quoteId` as an unbounded metric label.

## 10. Lab Verification Scenarios

Execute in an isolated test environment. Never infer durability quality solely from unit tests or receiving `OK`.

### 10.1. Creation and Update Conditions

| Scenario | How to test | Expected observation |
|---|---|---|
| First creation | New key, valid deadline | `CREATED`; value has expiration |
| Concurrent creation | Two clients create same key | One `CREATED`; the other `EXISTS` |
| Past deadline | Send deadline in the past | `EXPIRED`; no key created |
| Concurrent edits | Same raw old value, two new payloads/tokens | One `UPDATED`, one `CONFLICT` |
| Edit after expiry | Wait for key expiration then CAS | `MISSING` |
| Key without TTL | In test env, create same key without TTL | `TTL_REQUIRED`; key untouched |
| Wrong key type | In test env, create a Hash at that key | Classified as type error, not missing key |
| Unicode JSON | Payload with Vietnamese and multi-byte chars | Limit enforced in UTF-8 bytes, not character count |
| Same business value, new token | Amount returns to previous value after an edit | CAS using older raw version still rejected |

To verify deadline preservation, set an absolute deadline, read `PTTL`, run CAS, and read `PTTL` again. The second TTL must not jump back up to 15 minutes. Account for elapsed time and measurement jitter; do not demand exact equality between the two TTL numbers.

### 10.2. Network Failures and Recovery

1. Drop the response path after sending a write; observe Java timing out and reconciling via token.
2. Slow down or disconnect a replica; verify missing acks are not reported as "not written".
3. Test failover with replicas; compare acked requests against surviving data after primary promotion.
4. Stop Redis and restart with your chosen persistence settings; record recovered data and recovery duration.
5. To evaluate host/power loss, use matching infrastructure fault tests. Killing a process does not fully simulate power loss or storage corruption.

Reports must separate **targets** from **measured results**. For instance, "target max 1-second data loss" is not a verified conclusion until tested against the matching failure mode and configuration.

## 11. Capstone Exercise

Complete a Java API with three endpoints or methods for creating, reading, and updating quotes. Submissions must include:

1. JSON contract, schema compatibility rules, and payload size limits.
2. Both conditional operations using the scripts above, plus connection and client lifecycle management.
3. Mapping table from Redis outcomes to business outcomes, with a dedicated section for unknown results.
4. Published policies for persistence, replication, eviction, and acknowledgment levels.
5. Run evidence for contention, expiration, and timeout scenarios.
6. Boundary description for converting an accepted quote into a durable order.

An acceptable solution answers three questions: which conditions are checked atomically, under which scenarios an acknowledged outcome can still be lost, and what the application does when it cannot tell whether the previous write succeeded. That is the foundation for using Redis responsibly in a polyglot NoSQL Java system.