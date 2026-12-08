# Online Presence Detection, Heartbeats, and Accuracy Limits

## 1. "Online" Is a Time-Bounded Judgment

In chat applications, device dashboards, or collaboration tools, a green dot is often interpreted as "this person is right there." Yet Redis cannot observe humans, screens, or end-to-end network paths. Redis only knows the most recent time the application recorded a valid signal.

An actionable definition is:

> A session is considered online if the server accepted a heartbeat for that session within the last T interval. A user is considered online if at least one such session remains valid.

This is the **presence** problem: estimating availability from recent evidence. A heartbeat is a periodic message or response serving as evidence. TTL is the mechanism that lets evidence expire automatically when not refreshed.

In Redis, this pattern combines Strings for per-session lifetimes, Sorted Sets to index active sessions, atomic operations to avoid races, and read policies aligned with replication. The core difficulty lies in defining the boundaries of the result, not merely issuing a TTL command.

After this lesson, learners will be able to:

- Distinguish online status by connection, by user activity, and by heartbeat.
- Choose heartbeat intervals, TTLs, and observation lag according to product requirements.
- Design multi-tab or multi-device presence without deleting the wrong session.
- Explain false states caused by network faults, long JVM pauses, Redis failovers, or eviction.
- Build rules for `ONLINE`, `OFFLINE`, and `UNKNOWN` states with clear semantics.

## 2. Choosing the Right Evidence Before Choosing Data Structures

| Definition | Evidence | What It Fails to Prove |
|---|---|---|
| Still connected to gateway | Gateway has not detected WebSocket close | End-to-end path still works at read time |
| Protocol-responsive | Gateway just received a valid Pong or challenge response | User is actively looking at the app |
| Recent activity | Just received a user action | Device remained connected after that action |
| Observed worker | Worker just sent a valid heartbeat | Worker has enough resources or is making progress |

A server-side socket can become "half-open": the peer lost connectivity without the server noticing yet. Conversely, a user still has network access while a background browser tab has timers throttled by the OS, delaying heartbeats.

With WebSockets, a sensible flow is the gateway sending Ping, receiving Pong, and updating Redis. Never let a gateway timer keep refreshing presence indefinitely simply because a socket object remains in memory. Otherwise Redis proves only that the gateway is running, not that the client is responsive.

When devices or workers send heartbeats directly, authenticate identity, validate the session, and enforce message age limits at ingress. An old heartbeat stuck in a queue and replayed late can make a dead device look alive.

## 3. Minimal Model: One TTL Key per Session

Suppose user `42` has session `s-a`:

```redis
SET presence:{u:42}:session:s-a alive PX 35000
GET presence:{u:42}:session:s-a
PTTL presence:{u:42}:session:s-a
```

Each accepted heartbeat writes the key with a 35-second TTL. A `GET` returning a value is evidence the session still lives in Redis; a missing value indicates Redis no longer holds that evidence.

`SET ... PX ...` sets value and TTL in one command. Splitting `SET` and `PEXPIRE` leaves a gap: the process could crash after writing the value before setting expiration. Also, overwriting with plain `SET` can strip existing TTLs; presence updates must always preserve expiration. See TTL rules in [Redis EXPIRE documentation](https://redis.io/docs/latest/commands/expire/).

`PTTL` uses milliseconds; `-2` means the key does not exist and `-1` means the key exists without an expiration. In TTL-based presence designs, `-1` is a red flag requiring investigation.

This minimal model has two limitations:

1. There is no cheap way to know whether a user still has other sessions without a session index.
2. A late heartbeat arriving after logout will recreate the key if unconditional `SET` is used.

Therefore, using this minimal model in prototypes must come with the understanding that it does not fully protect session lifecycles.

## 4. Never Collapse All Devices into One Online Flag

Suppose a user opens both a laptop and a phone. If both update `presence:user:42`, logging out on the laptop and calling `DEL` on the shared key falsely marks the phone offline.

The unit of management must be the **connection session**, aggregated upward to the user:

```text
User 42
├── Session s-a: laptop, deadline = 12:00:35
├── Session s-b: phone,  deadline = 12:00:43
└── ONLINE if at least one deadline > read timestamp
```

Each new connection receives a server-generated `sessionId`, such as a UUID. Never reuse a device identifier as a connection session identifier. Close events from an old connection may affect only that old session.

Concrete design:

| Key | Type | Contents | Role |
|---|---|---|---|
| `presence:{u:42}:session:s-a` | String with TTL | Session ownership nonce | Verifies right to renew or close that specific session |
| `presence:{u:42}:sessions` | Sorted Set | Member is `sessionId`, score is deadline in ms | Aggregates valid active sessions |

The nonce is a random backend-held secret, not a login access token. Clients must never pick `userId`, key names, or nonces to write directly into Redis.

Both keys share hash tag `{u:42}`. In open-source Redis Cluster, all keys in a Lua script must belong to the same hash slot. Tagging by user allows atomic updates per user while still spreading users across slots. Never lump all users under `{presence}`, which funnels all load onto a single slot. See [Redis Cluster scaling documentation](https://redis.io/docs/latest/management/scaling/).

The Sorted Set is an application-managed deadline index. In this pattern, scores do not mean "members auto-expire"; stale members stay until pruned. Counting online sessions must filter by score rather than calling `ZCARD` directly.

## 5. Updating Session Lifecycle via Lua

### 5.1. Example Contract

The backend provides three operations:

- `open`: creates a new session after authenticating the connection.
- `beat`: renews an existing session carrying the matching nonce.
- `close`: deletes the matching session and its index member.

All operations for one connection must be serialized by the backend across its lifecycle. After `close`, the backend never replays an old `open`; a new connection gets a new `sessionId`. The script stops late heartbeats from resurrecting closed sessions, though it does not replace lifecycle management at the gateway.

The example uses a 35,000 ms TTL and targets keys in a namespace with fixed data types. Cap sessions per user so index cleanup stays small.

### 5.2. Single-Session Handler Script

```lua
-- KEYS[1]: presence:{u:42}:session:s-a
-- KEYS[2]: presence:{u:42}:sessions
-- ARGV[1]: open | beat | close
-- ARGV[2]: sessionId, e.g., s-a
-- ARGV[3]: backend-issued nonce
-- ARGV[4]: TTL in milliseconds, e.g., 35000

local mode = ARGV[1]
local sid = ARGV[2]
local nonce = ARGV[3]
local ttl = tonumber(ARGV[4])

if mode ~= 'open' and mode ~= 'beat' and mode ~= 'close' then
    return redis.error_reply('INVALID_MODE')
end
if not sid or sid == '' or not nonce or nonce == '' then
    return redis.error_reply('INVALID_SESSION')
end
if not ttl or ttl ~= math.floor(ttl) or ttl < 1000 or ttl > 300000 then
    return redis.error_reply('INVALID_TTL')
end

local leaseType = redis.call('TYPE', KEYS[1]).ok
local indexType = redis.call('TYPE', KEYS[2]).ok
if leaseType ~= 'none' and leaseType ~= 'string' then
    return redis.error_reply('INVALID_LEASE_TYPE')
end
if indexType ~= 'none' and indexType ~= 'zset' then
    return redis.error_reply('INVALID_INDEX_TYPE')
end

local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

if mode == 'open' then
    local created = redis.call('SET', KEYS[1], nonce, 'PX', ttl, 'NX')
    if not created then
        return {0, now}
    end
else
    if redis.call('GET', KEYS[1]) ~= nonce then
        return {0, now}
    end

    if mode == 'close' then
        redis.call('DEL', KEYS[1])
        redis.call('ZREM', KEYS[2], sid)
        return {1, now}
    end

    redis.call('PEXPIRE', KEYS[1], ttl)
end

local deadline = now + ttl
redis.call('ZADD', KEYS[2], deadline, sid)
return {1, deadline}
```

A first element of `1` means the operation succeeded; `0` means session conditions were not met. The second element is the new deadline for a successful `open` or `beat`, and the server processing timestamp in other branches. Callers must interpret the second value per the operation invoked rather than assuming it is always a deadline.

`TIME` returns server time in seconds and microseconds; the conversion yields milliseconds. Taking time inside Redis avoids skew across gateways letting them write arbitrary scores. It remains server wall-clock time, not a monotonic clock or globally synchronized guarantee. See [the TIME command](https://redis.io/docs/latest/commands/time/).

Key script effects:

- `beat` after `close` finds the key absent and is rejected instead of recreating the key.
- A mismatched nonce cannot extend or close a session.
- `close` for `s-a` never deletes `s-b`.
- Script commands execute without another client's commands interleaving.

Atomicity here means isolation while the script runs. Lua does not roll back earlier writes if a subsequent command fails. Checking inputs and types before writing avoids partial errors, yet resource and operational errors must still be handled. Keep scripts short since they block other commands while running. Rules on passing `KEYS` and atomic execution appear in [Redis Lua scripting guide](https://redis.io/docs/latest/develop/programmability/eval-intro/).

This example covers the presence algorithm only, omitting connection management, authentication, session caps, Redis timeouts, `NOSCRIPT` reloads, and lost-response handling. When `open` times out, the outcome is unknown: the write may have succeeded. The backend must verify the session nonce before proceeding and never replay an old `open` after the session closed.

### 5.3. Counting Active Sessions at a Point in Time

```lua
-- KEYS[1]: presence:{u:42}:sessions
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

-- Deadlines equal to now have already expired.
local live = redis.call('ZCOUNT', KEYS[1], '(' .. now, '+inf')
return {live, now}
```

`live > 0` means the user is online according to the deadline index when the script runs. Stale members may linger in the index, yet they are excluded from the count.

Stale members can be pruned using:

```redis
ZREMRANGEBYSCORE presence:{u:42}:sessions -inf <nowMs>
```

Here `<nowMs>` is a placeholder to substitute with appropriate server time; this is not runnable verbatim. A background task or read path can prune in batches. Once the last member is removed, the Sorted Set key disappears too. At large scale, never batch-delete millions of members inside one long Lua script.

Expiring String keys do not automatically delete corresponding members from the Sorted Set. Therefore, maintain a cleanup policy even for rarely queried users; pruning solely on reads leaves stale indexes for inactive accounts. Use bounded per-shard background scans or bucketed indexes. Never run `KEYS presence:*` on request paths.

This index assumes updates flow through the script and individual keys are not lost independently. If a session key is evicted before its deadline, the index can briefly still report online. If the Sorted Set is evicted, it can under-report sessions. Those are missing-evidence faults to monitor rather than cases Lua can completely fix.

## 6. Calculating Detection Latency Instead of Just Saying "Near Real-Time"

Let:

| Symbol | Meaning |
|---|---|
| `H` | Expected interval between consecutive successful heartbeats |
| `T` | Validity duration after an accepted heartbeat |
| `P` | Read polling or offline-detection sweep interval |
| `V` | Status cache age at the serving or UI tier |
| `J` | Latency budget for network, queues, timers, and processing |

We need `T > H + J` so a slightly delayed heartbeat does not expire the session. To tolerate `k` missed heartbeats before the next arrives, a design condition is:

```text
T > (k + 1) × H + J
```

This model assumes a bounded latency budget. If networks can stall indefinitely, no finite TTL can both detect dead sessions quickly and never falsely mark live sessions offline.

Example with `H = 10 seconds`, `T = 35 seconds`: two scheduled heartbeats at 10s and 20s can be dropped, provided the 30s heartbeat processes before 35s. If `J` exceeds budget or the next beat also drops, the session expires even if the client is still alive.

### 6.1. Lag After a Client Dies

Let `t_last` be when Redis accepted the last heartbeat and `c` when the client actually disconnected. The deadline is `t_last + T`.

If the first read after deadline lags by at most `P`, then:

```text
offline observation lag ≈ (t_last + T - c) + read_wait + cache_age
```

Assuming regular heartbeats, no queued beats accepted after client death, steady clocks, and healthy read paths:

```text
T - H ≤ offline observation lag ≤ T + P + V
```

With `H = 10`, `T = 35`, `P = 2`, `V = 0`, the expected range is roughly 25–37 seconds. This is a conditional model bound, not a built-in Redis SLA.

If an old heartbeat sat in a queue and gets accepted after `c`, it pushes the deadline further out. Bound message age, drain backlogs on closed sessions, or verify connection challenges/lifecycles before renewing. If Redis or the read path fails, the upper bound above no longer applies.

### 6.2. Two Types of False Readings

| Error Type | Example | Common Trade-Off |
|---|---|---|
| Reported online after disconnecting | Client dies right after a heartbeat | Longer TTL widens this window |
| Reported offline while still active | GC pause, background tab throttling, or brief network drop | Shorter TTL makes this more likely |

Avoid calling a 35-second TTL a "35-second accuracy guarantee" under all conditions. Actual error also depends on last heartbeat timing, read paths, caches, replication, clocks, and whether stale messages get replayed.

## 7. TTL Expiration Differs from Expiration Events

Separate three moments:

1. Evidence deadline: past this timestamp the application no longer considers the lease valid.
2. Redis actually deleting the key: via key access or background expiry sweeps.
3. Subscriber receiving an `expired` notification: if enabled and connected.

The `expired` notification fires when Redis deletes the expired key; there is no guarantee it arrives right when TTL hits 0. Never use notification arrival time as a precise clock to conclude a user just disconnected. Pub/Sub also drops messages when subscribers disconnect. Details are in [Redis keyspace notifications documentation](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Sound design:

- Use deadlines or direct key reads to determine status at serve time.
- Use notifications as hints to refresh UIs or trigger re-checks.
- After a subscriber reconnects, resynchronize current state.
- When receiving a single session's expiration event, verify whether the user holds other active sessions before emitting offline.

Millisecond TTL resolution does not turn presence into a millisecond-accurate disconnect detector. Timestamp precision and evidence quality are two separate concerns.

## 8. Unknown State Is Part of the Protocol

Suppose a gateway cannot reach Redis. Missing data from a timeout is not equivalent to a successful read showing zero active sessions.

Define presence API output accordingly:

```json
{
  "userId": "42",
  "state": "UNKNOWN",
  "observedAt": "2026-11-29T08:00:00Z",
  "reason": "PRESENCE_STORE_UNAVAILABLE"
}
```

| State | Meaning |
|---|---|
| `ONLINE` | At least one unexpired piece of evidence at the chosen source |
| `OFFLINE` | Read succeeded and found no unexpired evidence |
| `UNKNOWN` | Cannot make a sufficiently fresh judgment per contract |

If the system knows data was just lost or failed over without re-verifying sessions, a missing key read may still be insufficient to declare offline under stricter contracts. The app can enter an `UNKNOWN` phase, ask gateways to resend fresh evidence, and converge gradually.

UIs can briefly retain the latest state while flagging "updating," instead of keeping green dots lit indefinitely. `lastSeen` is when the last evidence was recorded, not the exact instant the user left. To display `lastSeen` past TTL expiry, store it separately with explicit retention rules.

## 9. Replication, Failover, and Persistence Change Interpretation

Redis replication is normally asynchronous. Reading replicas can miss recent heartbeats or recent session closes. Even writes acknowledged by a primary can vanish inside a failover window. Primary reads avoid replica-lag staleness, without eliminating presence's other limits. See [Redis replication mechanics](https://redis.io/docs/latest/manual/replication/).

Practical choices by use case:

- Large friend lists can tolerate slightly stale states to offload reads.
- Call routing should re-verify the session/gateway before selecting a route.
- Never use a green dot as the sole gate for money transfers, permissions, or exclusive task ownership.

Persistence does not prove a connection is alive. After a restart or restore, a previously persisted lease may still carry a future deadline even though the gateway dropped all sockets. Conversely, recovery may omit trailing heartbeats. Post-incident handling should rely on fresh evidence, such as a new gateway generation and a re-verification phase.

Expirations are stored as timestamps; stopping Redis does not pause TTL countdowns. Still, host clock shifts affect deadline checks. Manage clocks and watch drift, especially when primaries move across hosts. See [Redis keyspace and expiration documentation](https://redis.io/docs/latest/develop/use/keyspace/).

## 10. Java Integration: Evidence-Driven Updates and Queue Bounds

In a Java gateway, Pong handlers should hand renewal requests off to a Redis component with bounded queues and timeouts. Never run blocking Redis calls directly on socket I/O threads if doing so stalls other connections.

The example below defines an application contract independent of Jedis or Lettuce APIs:

```java
record SessionRef(String userId, String sessionId, String nonce) {}

enum RenewalResult {
    ACCEPTED, REJECTED_SESSION, UNKNOWN
}

interface PresenceStore {
    // Redis adapter invokes beat script with same-hash-tag keys.
    RenewalResult renew(SessionRef session);
}

final class PresenceHandler {
    private final PresenceStore store;

    PresenceHandler(PresenceStore store) {
        this.store = store;
    }

    RenewalResult onValidatedPong(SessionRef session) {
        // Gateway has verified connection, challenge, and session lifecycle.
        // Runs on a bounded executor with I/O timeouts.
        return store.renew(session);
    }
}
```

Critical decisions live outside those few Redis lines:

1. Never queue heartbeats unboundedly. Coalesce pending renewals for the same session and bound evidence age.
2. Never collapse timeouts into `ACCEPTED` or `REJECTED_SESSION`. Return `UNKNOWN` when Redis execution is uncertain.
3. `REJECTED_SESSION` must not let clients arbitrarily recreate sessions; the gateway must inspect the connection and open a fresh session per protocol.
4. Retry heartbeats only while the session remains valid at the gateway and evidence is still fresh. Never retry in the background after the socket closed.
5. When invoking Lua by SHA, handle `NOSCRIPT` if the current node lacks the script—retrying only while lifecycle remains valid.

A Java timer can send periodic Pings. The timer firing does not itself create Pong evidence. GC pauses or saturated executors must appear in heartbeat latency metrics, since they directly raise false-offline rates.

## 11. Scaling and Emitting State-Transition Events

With `N` sessions sending heartbeats every `H` seconds, renewal load is roughly:

```text
renewals per second = N / H
```

At 600,000 sessions with `H = 15 seconds`, the system sees ~40,000 renewals/sec before counting reads, reconnects, and cleanup. Each Lua renewal runs multiple internal commands, so do not equate this number with single-command throughput.

Design techniques:

- Jitter heartbeat phases so clients do not pulse simultaneously on round seconds.
- Cap sessions per user and backlog age.
- Pipeline independent operations where appropriate, measuring batch-size impact on latency.
- Measure actual memory across key names, nonces, Sorted Sets, and replication—not just payload bytes.
- Monitor evictions and write errors. `noeviction` stops policy eviction yet makes writes fail when memory fills, halting heartbeat refreshes too.

Counting total online users system-wide is harder than counting one user's sessions. A single global Sorted Set of all users becomes a hotspot, and active session counts do not equal distinct online users. When sharding by user, summing across shards yields an approximate count from slightly different read instants. Dashboards should document acceptable freshness and consistency.

To emit `UserOnline` or `UserOffline` events, track aggregate state transitions with IDs/revisions to handle duplicates and reconcile. One session expiring does not prove the whole user went offline. Cleanup jobs can also re-run after crashes, so consumers must tolerate duplicate messages.

Redis Streams can store transition events for consumers, yet writing to a Stream does not guarantee zero missed transitions or exactly-once processing. Define state/event write points, slot-scoped atomicity, retries, and recovery. There is no need to persist every heartbeat into long-term history if only state changes matter.

## 12. Practice Scenarios and Expected Results

Practice in a test environment with two sessions `s-a` and `s-b` for user `42`, TTL 35 seconds. Use the lifecycle script to open/beat/close, and the counting script to read.

| Scenario | Action | Expected Outcome |
|---|---|---|
| Single active session | Open `s-a`, send heartbeat before deadline | Active session count is 1 |
| Two devices | Also open `s-b` | Session count is 2 |
| Close one device | Close `s-a` with matching nonce | User remains online via `s-b` |
| Late heartbeat | Send `beat` for `s-a` after closing | Rejected; lease not recreated |
| No heartbeats | Stop `s-b`, wait past deadline | Score-filtered count returns 0, even if stale member remains unpruned |
| Wrong nonce | Renew or close with different nonce | Rejected |
| Redis connection loss | Block Redis calls in test adapter | API returns `UNKNOWN`, not fake offline |
| Subscriber disconnects/reconnects | Miss expiration notification | Reading current state still determines true result |
| JVM pauses | Inject processing delay past budget | Lease can expire despite open socket; false offline recorded |
| Failover | Switch primary in test environment | Latest evidence may be lost; flows through re-verification policy |

Log key timestamps: client evidence created, gateway received, Redis accepted, deadline, first read seeing offline, and UI state change. These pinpoint network delays, backlogs, TTL sizing, and UI caches.

Monitor percentiles of accepted heartbeat intervals, Redis latency, rejected renewals, timeouts, queue depths, evictions, replication lag, and disconnect detection delay. Raising TTL alone when heartbeat lag spikes hides UI flapping at the cost of keeping dead clients shown online longer.

## 13. Self-Check Questions

1. A user has two devices; why is `DEL presence:user:42` when one logs out wrong?
2. With `H = 10` and `T = 35`, why might it take nearly 35 seconds to detect a client just died?
3. Why does a delayed `expired` message not prove `GET` would keep seeing the key past its deadline?
4. Why can `ZCARD` exceed the true online session count in the deadline-index design?
5. Where is a late heartbeat after `close` blocked, and why must the backend still stop old `open` calls from replaying?
6. When Redis times out, what justifies returning `UNKNOWN` instead of `OFFLINE`?
7. What does a presence key restored from a snapshot prove, and what evidence is missing?
8. Why does presence fit green dots or verified call routing, yet fail to grant exclusive resource ownership?

A presence implementation passes when it clearly defines evidence, validity bounds, and missing-evidence behavior; handles multi-device sessions properly; and measures observation latency under committed conditions.
