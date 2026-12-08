# Storing Login Sessions, Shopping Carts, and Temporary Data with Redis

## 1. The Problem: Short-Lived Data That Directly Impacts Users

Suppose an e-commerce application written in Java has three requirements:

- Users log in once and move across multiple application instances while keeping their session. After 30 minutes of inactivity, the session must expire; users can also log out or have their access revoked.
- Customers add products to a shopping cart, change quantities across multiple devices, and return a few hours later. The cart must respond quickly, but the checkout step must verify official inventory and pricing.
- Some data only needs to exist for a few minutes: verification codes, results of in-progress background tasks, rate limits, or temporary state of a multi-step workflow.

Redis fits these patterns thanks to its in-memory operations, String, Hash, Set, Sorted Set, and Streams data structures, and the ability to set a time-to-live (TTL) on **keys**. However, choosing Redis does not automatically answer critical questions: what happens when a key's TTL expires, can concurrent writes lose updates, will restarting Redis cause users to lose their carts, or can a used verification code be reused a second time?

This lesson belongs to the **Application Patterns** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Learners will:

1. Choose key structures, TTLs, and persistence policies for sessions, carts, and temporary data.
2. Design session creation, reading, renewal, and revocation; distinguish idle expiration from absolute expiration.
3. Implement atomic cart updates, quantity validation, and duplicate-execution prevention when clients retry.
4. Design one-time codes, job states, and temporary holds taking TTL reliability into account.
5. Test Redis loss, failover, eviction, race conditions, and data security scenarios.

The Redis CLI examples use the test address `127.0.0.1:6380`; only run commands against instances you are authorized to operate on. Illustrative tokens, IDs, and figures are not real user data.

## 2. Choosing Redis as a Cache or a Temporary State Store?

Before writing commands, you need to know whether that data can be regenerated.

| Data | Role of Redis | Source of Truth and Recovery | Consequence of Losing Redis |
| --- | --- | --- | --- |
| Server-side login session | Session state store with TTL | Identity provider or account database is the identity source; users may have to log in again | Sessions are lost; login volume increases |
| Unchecked-out shopping cart | Temporary store that can be written directly or cache of DB cart | Depends on SLA: DB stores durable cart or temporary cart loss is accepted | Unsynced cart changes are lost |
| Inventory reservation | Counter or auxiliary signal | Transactional/order database decides actual ownership | Reservations may be missed or double-allocated if relying solely on Redis |
| Verification codes, one-time action tokens | Short-lived store with single-use consumption mechanism | Authentication workflow and security policy determine validity | Temporary codes become unusable and must be reissued |
| Computed result cache | Cache-aside with TTL | Computing system or source database | Cache miss, increased computation load |
| Running job status | Progress snapshot, fast updates | Durable job database/queue if the work must complete | Loss of observability or job loss if Redis is the only queue |

**Design principle:** data that can be regenerated should have a TTL and tolerate cache misses; data affecting money, orders, asset ownership, or completion of critical tasks must have an appropriate persistence and reconciliation mechanism.

Redis supports RDB/AOF, replication, and Cluster, but these mechanisms have their own durability and consistency constraints. A Redis command returning `OK` does not by default prove it has been safely written across multiple machines or can be recovered after every failover.

## 3. Key Design Conventions and Time-to-Live

A clear key design helps control cardinality, TTL, and access permissions:

```text
session:<opaque-token-digest>        # login session
user:{u42}:sessions                 # index of sessions for user u42
cart:{u42}:items                    # Hash: sku -> quantity
cart:{u42}:meta                     # Hash: version, updatedAt...
cart:{u42}:op:<request-id>          # idempotency result per request
otp:<purpose>:<challenge-id>        # one-time code, stored as digest
job:<job-id>:state                  # Hash or String of job state
rate:{u42}:login:<time-window>      # rate-limiting counter
```

**Caution:** the example `u42` is an internal identifier. Do not put emails, phone numbers, access tokens, raw session cookies, or sensitive data into **key names**, because keys can appear in logs, metrics, snapshots, and operational support tools.

In Redis Cluster, `{u42}` is a **hash tag**: keys sharing the same substring inside `{}` are mapped to the same hash slot, enabling atomic multi-key operations with Lua/transactions when genuinely needed. Do not use a single shared tag such as `{all-users}` because it will concentrate all load onto one primary.

TTL is attached at the **key level**; a Hash like `cart:{u42}:items` does not automatically give each SKU field an independent TTL under standard command semantics. If individual elements need different lifetimes, consider separate keys, field-expiration commands on supported Redis versions, or a state table with explicit expiration timestamps. Do not rely on new-version features when the environment has not been confirmed to support them.

### Important TTL Commands

| Command | Effect | Notes |
| --- | --- | --- |
| `SET key value EX seconds` | Write String with TTL | Overwriting with `SET` without specifying expiry normally removes the previous TTL |
| `EXPIRE key seconds` | Set TTL in seconds for an existing key | Returns 0 if the key does not exist |
| `PEXPIRE key milliseconds` | Set TTL in milliseconds | Useful for locks and short-lived tasks |
| `TTL key` | Check remaining seconds to live | `-2` means key does not exist, `-1` means key exists without TTL |
| `PTTL key` | Check remaining time to live in milliseconds | Similar to `TTL` |
| `GETEX key EX seconds` | Read String and simultaneously extend TTL (Redis 6.2+) | Only suitable when intentionally using sliding TTL on a String key |
| `GETDEL key` | Get and delete String in one command (Redis 6.2+) | Should only be used when consumption does not require extra checks |
| `EXPIREAT key timestamp` | Absolute expiration by Unix timestamp (seconds) | Useful when the system manages a fixed expiration point |

Redis actively and passively deletes expired keys; **there is no guarantee that a callback will execute at the exact millisecond a TTL hits 0**. When the application needs to fulfill a business obligation at a deadline, it needs an external scheduler/queue/durable state outside the expiration mechanism.

## 4. Pattern 1: Server-Side Login Session Management

### 4.1. Session Store Architecture

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Java API (Instance A)
    participant R as Redis session store
    participant B as Java API (Instance B)
    U->>A: POST /login (credentials)
    A->>A: Authenticate with identity/database
    A->>A: Generate strong random token
    A->>R: Create session by digest, set TTL
    A-->>U: Set-Cookie: sid=...; HttpOnly; Secure
    U->>B: GET /account, send sid cookie
    B->>B: Compute digest from sid
    B->>R: Look up and validate session
    R-->>B: userId, expiry, security metadata
    B-->>U: Account data
```

Server-side sessions allow switching application nodes without sticky sessions at the load balancer; both nodes can query the same Redis store. The token returned in the cookie is an **authentication secret**. Redis should store state keyed by the **digest of the token** (for example, HMAC-SHA-256 with a private server key) to avoid exposing raw tokens via keys.

In production design:

- Generate session IDs from a cryptographic pseudo-random number generator (CSPRNG) with sufficient entropy, such as 128–256 bits, encoded in a URL-safe format.
- Only send cookies over HTTPS with `Secure`, `HttpOnly`, and `SameSite` according to the login flow; set appropriately narrow `Path` and `Domain`. If a cross-site flow genuinely requires `SameSite=None`, the cookie must be `Secure` and paired with appropriate CSRF protection.
- **Rotate the session ID after login or privilege elevation** to reduce session fixation risk; upon logout/revocation, delete the session in Redis and handle the cookie on the client side.
- Store user ID, creation timestamp, absolute expiration, auth/authorization version, and minimal metadata. Avoid storing passwords, third-party access tokens, card details, or unnecessary personal data.
- Configure Redis ACL/TLS, restrict network access, and limit namespace read/write permissions. `HttpOnly` prevents JavaScript from reading the cookie, **not** replacing XSS/CSRF defenses.

### 4.2. Two Expiration Types: Idle and Absolute

Suppose policy requires:

- **Idle timeout:** 30 minutes from the most recent valid activity.
- **Absolute timeout:** at most 8 hours from authentication time, even if the user remains continuously active.

Simply running `GETEX sid EX 1800` on every request would extend the session **indefinitely** if the user keeps interacting. Extension must be capped at the absolute limit.

Let:

\[
T_{\mathrm{expires}}=\min(T_{\mathrm{lastActivity}}+T_{\mathrm{idle}},\ T_{\mathrm{created}}+T_{\mathrm{absolute}}).
\]

Because multiple instances may process requests concurrently, TTL calculation and session reads should follow a consistent protocol. One approach is Lua on **a single session key**, using Redis's clock to check absolute expiration before updating the expiration time.

```lua
-- Example script: read + extend a session Hash on the same Redis node.
-- KEYS[1]: session key computed from the token digest
-- ARGV[1]: idle timeout (seconds), e.g., 1800
-- The session contains an absoluteExp field as a Unix timestamp (seconds).
local key = KEYS[1]
if redis.call("EXISTS", key) == 0 then
    return {}  -- No session
end

local absoluteExp = tonumber(redis.call("HGET", key, "absoluteExp"))
local idleSeconds = tonumber(ARGV[1])
if not absoluteExp or not idleSeconds or idleSeconds <= 0 then
    return redis.error_reply("invalid session metadata")
end

local now = tonumber(redis.call("TIME")[1])
if now >= absoluteExp then
    redis.call("DEL", key)
    return {}
end

local expiresAt = math.min(now + idleSeconds, absoluteExp)
redis.call("EXPIREAT", key, expiresAt)
return redis.call("HGETALL", key)
```

The script above uses a small **Hash**, not a session holding thousands of attributes. It illustrates how to bound TTL on Redis; at the Java layer you must still check whether the login session was revoked, the user was locked, permissions changed, and the auth data version is still valid.

**Caution on session creation:** when writing multiple fields with `HSET` and setting TTL with `EXPIRE`, two independent commands leave a window where the session has no TTL. In production, use Lua or `MULTI`/`EXEC` (within the same instance/slot) to create the Hash and set expiry as one consistent operation. If session creation fails, do not issue the cookie as a completed login.

### 4.3. Trying Basic Operations on a Test Redis Instance

```bash
# Illustrative data, do not use real tokens; test instance on port 6380.
redis-cli -p 6380 SET session:demo42 '{"userId":"u42","role":"buyer"}' EX 1800 NX
redis-cli -p 6380 GET session:demo42
redis-cli -p 6380 TTL session:demo42

# GETEX extends the idle timeout for a String on Redis 6.2+.
# In real usage, absolute timeout must still be capped.
redis-cli -p 6380 GETEX session:demo42 EX 1800

# Logout or session revocation:
redis-cli -p 6380 DEL session:demo42
redis-cli -p 6380 TTL session:demo42
```

`SET ... NX` prevents overwriting an already-existing session key; do not rely on `NX` as a substitute for generating sufficiently random tokens. In production, derive a digest from the token and operate on the corresponding key.

### 4.4. One Account Logged In on Multiple Devices

To manage multiple sessions, you can store:

```text
session:<digest-A>       -> Session Hash for device A
session:<digest-B>       -> Session Hash for device B
user:{u42}:sessions     -> Set/ZSet of session IDs or digests
```

The `user:{u42}:sessions` index lets you display the device list or revoke sessions by user. However, a session key can expire via TTL without its entry in the Set/ZSet **automatically disappearing**; you need an index cleanup process, pruning non-existent entries on read, or session metadata with timestamps for sweeping.

**Redis Cluster:** `session:<digest>` and `user:{u42}:sessions` may belong to **different slots**; do not write Lua or `MULTI` assuming both keys update atomically unless you have designed matching hash tags. If rapid revocation of all sessions is needed, another approach is storing `userAuthVersion` in the authoritative source: when changing passwords or locking an account, increment the version and reject old sessions. This mechanism must have an appropriate version refresh/read policy; it does not automatically guarantee instant revocation if permission versions are still cached stale.

### 4.5. Java/Spring Options

For Spring applications, **Spring Session Data Redis** is an option for using Redis as the session backend, avoiding reimplementing all cookie, save/load, and expiry mechanics manually. If building a custom session store to support specific security or data requirements, test at least:

- Session ID is rotated on authentication; cookie and Redis expirations are configured consistently.
- Concurrent session attribute mutations from parallel requests are handled properly.
- Logout, revoke, permission updates, or password resets take effect within the expected timeframe.
- Redis restart/failover can lose sessions; the re-authentication flow does not produce confusing errors.
- Session tokens are never emitted into HTTP logs, tracing, or Redis key scans.

With completely stateless JWT-based authentication, Redis is not necessarily a session store; only use Redis as a blacklist/revocation store if policy requires it. In that case, attach an expiration to the revocation record at least until the token expires, and understand the limits of Redis data loss.

## 5. Pattern 2: Shopping Carts in Redis

### 5.1. Choosing the Data Model

Shopping carts have specific traits: frequent reads, modifying one SKU at a time, some carts never being revisited, and needing automatic expiration. A Hash fits per-SKU quantity representation well:

```text
cart:{u42}:items  (Hash)
  sku-1001 => "2"
  sku-1008 => "1"

cart:{u42}:meta   (Hash, if needed)
  currency  => "VND"
  updatedAt => "..."
  version   => "17"
```

**Do not store the final checkout price as the source of truth in the cart.** Prices, promotions, inventory, purchase eligibility, and shipping fees must be recalculated from authoritative systems at checkout. Display prices can be stored to reduce load, but must be treated as point-in-time hints.

Options:

| Storage Model | Pros | Limitations |
| --- | --- | --- |
| Whole-cart JSON String | Easy to serialize/transfer; single `GET` | Two clients editing and doing `SET` easily overwrite each other; every change rewrites the whole cart |
| Hash `sku → quantity` | Easy single-item operations; atomic `HINCRBY` | TTL is at the key level; complex metadata may require another key |
| DB cart + Redis cache | Better durability and multi-device access | Requires invalidation, reconciliation, and consistency management |
| Redis as the sole temporary cart store | Fast reads/writes, auto-expiration | Carts can be lost due to eviction, crash, or failover without adequate durability commitments |

If the SLA allows losing temporary carts, Redis can hold pre-checkout state. If carts must survive across days, remain available after infrastructure failures, and synchronize across multiple devices, consider persisting carts in a DB and using Redis as a cache/working set.

### 5.2. Basic Commands and Concurrency Issues

```bash
# Run on test Redis port 6380.
redis-cli -p 6380 HSET 'cart:{u42}:items' sku-1001 2 sku-1008 1
redis-cli -p 6380 EXPIRE 'cart:{u42}:items' 604800
redis-cli -p 6380 HGETALL 'cart:{u42}:items'

# Increment SKU quantity with an atomic command.
redis-cli -p 6380 HINCRBY 'cart:{u42}:items' sku-1001 1
redis-cli -p 6380 HGET 'cart:{u42}:items' sku-1001
redis-cli -p 6380 TTL 'cart:{u42}:items'
```

`HINCRBY` is atomic for a single field, preventing **lost update** bugs when two requests both do `HGET → add 1 → HSET`. However, it does not automatically solve:

- Negative quantities or exceeding per-product limits.
- Client retries when the previous increment succeeded but the response timed out.
- Rules for refreshing the cart's TTL (e.g., extending by 7 days on each valid action).
- Contention between cart updates and an in-progress checkout creating an order.

Do not write a sequence of `HGET`, condition check, and `HSET` across two requests without an atomic protocol.

### 5.3. Lua: Atomically Updating Quantity and TTL

The following script maintains a cart Hash, enforces `0 ≤ quantity ≤ maxQty`, and refreshes TTL on valid changes. Because the script executes atomically on **a single Redis instance/slot**, concurrent requests cannot interleave between checking and writing.

```lua
-- KEYS[1] = cart:{u42}:items
-- ARGV[1] = SKU
-- ARGV[2] = delta (+1 / -1 ...)
-- ARGV[3] = maxQty for SKU
-- ARGV[4] = cart TTL, seconds
local sku = ARGV[1]
local delta = tonumber(ARGV[2])
local maxQty = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])

if not delta or delta == 0 or not maxQty or maxQty < 0
   or not ttl or ttl <= 0 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("HGET", KEYS[1], sku) or "0")
local nextQty = current + delta
if nextQty < 0 or nextQty > maxQty then
    return redis.error_reply("quantity out of range")
end

if nextQty == 0 then
    redis.call("HDEL", KEYS[1], sku)
else
    redis.call("HSET", KEYS[1], sku, nextQty)
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return nextQty
```

**Limitation:** this script **does not yet prevent duplicate processing on retry**. If the client sends `+1`, Redis processes it, and a network timeout causes the client to resend `+1`, the quantity increases **twice**. To ensure one business operation is not executed twice, add an **idempotency key**.

### 5.4. Idempotency Key for Add/Remove Cart Operations

Each cart-mutation request carries a unique `requestId` generated by the client/server. The server verifies that `requestId` belongs to the user and payload, then in one atomic operation:

1. Checks whether `requestId` has already been processed.
2. If already processed, returns the previous result.
3. If not, applies the change and stores the result under `requestId` with a TTL longer than the possible retry window.

```lua
-- KEYS[1] = cart:{u42}:items
-- KEYS[2] = cart:{u42}:op:req-9837
-- ARGV[1] = sku; [2] = delta; [3] = maxQty
-- ARGV[4] = cartTTLSeconds; [5] = requestTTLSeconds
local cachedResult = redis.call("GET", KEYS[2])
if cachedResult then
    return tonumber(cachedResult)
end

local delta = tonumber(ARGV[2])
local maxQty = tonumber(ARGV[3])
local cartTTL = tonumber(ARGV[4])
local requestTTL = tonumber(ARGV[5])
if not delta or delta == 0 or not maxQty or maxQty < 0
   or not cartTTL or cartTTL <= 0
   or not requestTTL or requestTTL <= 0 then
    return redis.error_reply("invalid arguments")
end

local current = tonumber(redis.call("HGET", KEYS[1], ARGV[1]) or "0")
local nextQty = current + delta
if nextQty < 0 or nextQty > maxQty then
    return redis.error_reply("quantity out of range")
end

if nextQty == 0 then
    redis.call("HDEL", KEYS[1], ARGV[1])
else
    redis.call("HSET", KEYS[1], ARGV[1], nextQty)
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    redis.call("EXPIRE", KEYS[1], cartTTL)
end
redis.call("SET", KEYS[2], tostring(nextQty), "EX", requestTTL)
return nextQty
```

Both keys share the `{u42}` hash tag so the script works in Redis Cluster. `requestTTLSeconds` must reflect **the window during which the client can still retry**, not just the cart TTL. `requestId` must be bound to the **operation content**: the same ID with a different payload must be rejected; this illustrative script returns the quantity and does not yet store a payload fingerprint. If durable deduplication guarantees across Redis loss are required, push the idempotency key down into the DB/order-creation transaction.

### 5.5. Avoiding Incorrect Updates When Multiple Devices Share a Cart

For example, device A reads cart version 5, device B changes a quantity to version 6, and then A submits the entire cart JSON from version 5. If the server runs `SET` on the whole cart without checking the version, B's update is lost.

Ways to solve this depending on requirements:

- **Per-SKU commands** like `HINCRBY` or scripts allow fine-grained updates without overwriting the entire cart.
- **Optimistic concurrency**: cart version increments on changes; a full-cart update is accepted only if `expectedVersion == currentVersion`. You can use Lua for a single key or `WATCH`/`MULTI` within the same Redis node/slot.
- **Define merge rules**: should quantity changes across two devices add deltas, set last-write-wins, or rely on business timestamps? Each choice carries different semantics; do not blindly treat the last-arriving request as right.

If an operation must update `cart:{u42}:items` and `cart:{u42}:meta` simultaneously, use Lua or `MULTI`/`EXEC` on keys in the same slot; avoid storing the version in a key on a different slot and expecting cluster-wide transactions.

## 6. Cart and Checkout: Boundary Between Temporary State and Real Transactions

A shopping cart is not an order. When the user clicks **Checkout**, the server needs to:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Checkout API
    participant R as Redis Cart
    participant D as Transactional Database
    participant P as Payment / Inventory
    U->>A: POST /checkout + idempotencyKey
    A->>R: Read current cart
    R-->>A: List of SKUs/quantities
    A->>D: Validate SKUs, prices, promos, inventory
    A->>D: Transaction to create order + lock/update inventory appropriately
    D-->>A: Order committed with orderId
    A->>P: Process payment per transaction state
    A->>R: Delete/mark corresponding cart after commit point
    A-->>U: Result per saved order state
```

The diagram illustrates **responsibilities**, not a single atomic transaction spanning the DB, Redis, and payment provider. A real flow must design a state machine/saga and payment API idempotency; payment may be confirmed before or after other steps depending on the business contract.

Requirements to satisfy:

1. **Prices and inventory:** re-read from authoritative sources; never treat static prices in the cart as final prices.
2. **Idempotency:** re-processing the same checkout request must reference the same order/payment attempt in the DB, never creating two orders on client retry.
3. **Cart snapshot:** a cart being edited on another device must be snapshotted/versioned at checkout, or edits temporarily locked under a clear protocol. A Redis TTL lock does **not** replace an inventory-check transaction in the DB.
4. **Cart cleanup:** only delete/modify the cart once a decisive state is reached; if checkout fails, the cart may need to be kept. Deleting the cart should use a version guard so newly added changes from another device are not accidentally wiped.
5. **Guest-to-user transition:** cart merging and TTL must be defined; do not blindly merge two carts by summing quantities when SKU limits exist.

If an unchecked-out cart must be recoverable after a Redis outage, persist a durable copy in the DB or use a verified snapshot/sync mechanism; Redis-only RDB/AOF still has a data-loss window depending on configuration.

## 7. Pattern 3: Temporary Data with TTL

### 7.1. Verification Codes or One-Time Tokens

A password-reset flow sends a link containing a **random token**. The server does not store the raw token in Redis; instead:

1. Generate the token using a CSPRNG, bound to the user and intended purpose.
2. Create a digest of the token with its context using HMAC or an appropriate mechanism, and store the digest under a challenge key with a short TTL.
3. When the user submits the token, compute the digest and compare.
4. Only when the digest matches should the challenge be **consumed**; within the same protocol, prevent two concurrent requests from both succeeding.
5. Block token guessing with rate limiting, attempt limits, and auditing where appropriate.

```mermaid
sequenceDiagram
    autonumber
    participant C as User
    participant S as Service
    participant R as Redis
    C->>S: Request reset
    S->>S: Generate random token + digest
    S->>R: SET otp:reset:challenge digest EX 300 NX
    S-->>C: Link containing token (via separate channel)
    C->>S: Confirm token
    S->>S: Compute digest and check conditions
    S->>R: Lua: compare digest, DEL if matched
    R-->>S: Consumed / wrong / expired
    S->>S: Perform reset action in appropriate transaction
```

The `GETDEL` command reads and deletes a String atomically, but **if you fetch it and compare incorrectly in Java**, a user submitting a wrong token could consume someone else's challenge. When you need **conditional comparison before deletion**, use Lua:

```lua
-- KEYS[1]: challenge key
-- ARGV[1]: digest computed by the application from the submitted token
local stored = redis.call("GET", KEYS[1])
if not stored then
    return 0  -- Does not exist or TTL expired
end
if stored ~= ARGV[1] then
    return 0  -- Wrong, do not delete the challenge
end
redis.call("DEL", KEYS[1])
return 1
```

Here, string comparison inside Redis is not guaranteed to be **constant-time**. In systems requiring timing-attack resistance, design verification using constant-time comparison at the security layer alongside an appropriate atomic consumption state. For short OTPs such as six digits, **enforcing attempt limits is mandatory**, because OTP entropy is lower than a long random token. The password reset operation in the DB must perform its own checks; Redis and the DB do not automatically share a single transaction. If the challenge is consumed but the DB transaction fails, the flow must allow reissuing a challenge or provide an appropriate recovery mechanism.

### 7.2. Storing Progress of a Background Task

For example, a worker processes a data import and Redis stores state for polling:

```bash
# Test data on port 6380.
redis-cli -p 6380 HSET job:demo-58:state status running percent 15
redis-cli -p 6380 EXPIRE job:demo-58:state 3600
redis-cli -p 6380 HSET job:demo-58:state percent 50
redis-cli -p 6380 HGETALL job:demo-58:state
redis-cli -p 6380 TTL job:demo-58:state
```

Updating state via `HSET` alone normally preserves the existing key's TTL; do not assume `HSET` automatically extends the lifetime. If you want the key to stay alive for **60 minutes after completion**, reset the TTL upon completion. If a job must not run indefinitely, add an absolute deadline.

Critical jobs must exist in a durable queue or DB. The Redis key only represents a **progress projection**. When the temporary state expires, the API can return "progress data no longer available" and read the final status from the DB. **Never treat a key-expiration event as definitive proof that a job has finished.**

With Redis Streams, `XADD`, `XREADGROUP`, and `XACK` can be used for worker queues; however, you must design persistence, retention, consumer recovery, pending messages, and idempotency. A Stream on a non-durable Redis node can lose data and is unsuitable for jobs that must not be lost.

### 7.3. Rate Limiting Logins or OTP Requests

Simple limit: at most 5 attempts in a fixed 60-second window. Avoid running `INCR` and `EXPIRE` as two separate operations where a request might stop in between, leaving the key without a TTL.

```lua
-- KEYS[1] = rate:{u42}:login:<window-id>
-- ARGV[1] = remaining ttlSeconds of the fixed window
local ttlSeconds = tonumber(ARGV[1])
if not ttlSeconds or ttlSeconds <= 0 then
    return redis.error_reply("invalid TTL")
end
local attempts = redis.call("INCR", KEYS[1])
if attempts == 1 then
    redis.call("EXPIRE", KEYS[1], ttlSeconds)
end
return attempts
```

The application rejects requests when `attempts > 5`. `window-id` and TTL to the **window boundary** must be computed consistently across instances. Fixed windows can suffer boundary bursts (5 attempts at the end of the previous window + 5 at the start of the next), so when stricter accuracy is required, use a sliding window or token bucket with an atomic script and resource sizing. A Redis failure loses counters; choose **fail-open or fail-closed** based on security risk and availability, and document this behavior in the runbook.

### 7.4. Temporary Holds and Leases

A booking system can temporarily hold a slot:

```bash
redis-cli -p 6380 SET slot:demo-2026-11-29T11:00 hold-req-42 NX EX 120
redis-cli -p 6380 TTL slot:demo-2026-11-29T11:00
```

`SET ... NX EX` creates a lease on a single key, useful for preventing duplicate actions over a short period. **This is not proof that a slot has been successfully booked.** During failover, a lease can be lost due to asynchronous replication; a process holding the lease can pause longer than the TTL and still continue writing. To protect real inventory/seats, use DB transactions and quantity-check constraints, or monotonically increasing fencing tokens verified at the write target. Payment and booking systems should not rely solely on Redis locks to prevent double-selling.

## 8. Java Flows: Where Is Atomicity Needed?

### 8.1. Distinguishing Single-Command vs. Multi-Step Operations

| Requirement | Commonly Suitable Design | Reason |
| --- | --- | --- |
| Create temporary String with TTL | `SET key value EX` | Value + expiration in one command |
| Increment SKU quantity | `HINCRBY` | A single field is incremented atomically |
| Quantity cap + TTL + idempotency | Lua/Redis Function in the same slot | Must check and write multiple conditions atomically |
| Session Hash with idle/absolute expiry | Lua or transaction, per policy | Avoid leaving a session without TTL or extending past absolute limit |
| Consume OTP if matched | Lua conditional delete or suitable single-use token model | Prevent two requests from reusing or a wrong token from deleting the challenge |
| Checkout and deduct inventory | DB transaction + source idempotency | Redis cannot participate in an atomic transaction with a DB |
| Controlled job state transition | Lua CAS/version or DB state machine | Prevent an old worker from overwriting a newer state |

In Java with Lettuce/Jedis or Spring Data Redis, commands are usually network round trips. Atomicity **does not come from calling two consecutive commands in the same method**. Using Spring Data Redis, you can invoke a preconfigured script:

```java
// Illustrative example of calling Lua via Spring Data Redis.
// cartChangeScript is configured as RedisScript<Long>
// containing the quantity/idempotency script from section 5.4.
public long changeQuantity(
        String userId,
        String requestId,
        String sku,
        int delta,
        int maxQty) {

    String cartKey = "cart:{" + userId + "}:items";
    String requestKey = "cart:{" + userId + "}:op:" + requestId;
    Long result = stringRedisTemplate.execute(
        cartChangeScript,
        List.of(cartKey, requestKey),
        sku,
        Integer.toString(delta),
        Integer.toString(maxQty),
        "604800",  // Cart TTL: 7 days
        "86400"    // Idempotency TTL: 1 day
    );
    if (result == null) {
        throw new IllegalStateException("Redis script returned null");
    }
    return result;
}
```

The example assumes the server has already authenticated `userId`, bounded the length of `sku`/`requestId`, verified permission to update the cart, and confirmed the keys belong to valid slots. Before production use, choose an appropriate codec/script serializer, configure timeouts, metrics, and Redis connection/client error handling. Never directly trust a `userId` or `cartKey` chosen by the client.

### 8.2. Retries and Uncertain Outcomes

When Redis times out, the client usually **does not know whether the command was applied**. This matters for:

```text
INCR counter
HINCRBY cart sku 1
XADD jobs ...
```

Retrying the raw command without idempotency can apply it twice. In contrast, operations like `DEL key` or setting an absolute value `SET key value` are safer to retry in terms of final effect, provided business conditions and versions still apply. Do not apply a single retry policy blindly across all commands.

In Java, measure client timeout, pool wait, network RTT, and Redis execution separately; reconnecting after a failover does not guarantee a write before timeout failed to succeed. For checkout, idempotency must live in a store with durability matching the business transaction.

## 9. Key Loss from TTL, Eviction, and Failover: Three Distinct Phenomena

**TTL expiration** is intentional behavior: once a key expires, subsequent reads treat it as non-existent. **Eviction** occurs when Redis reaches `maxmemory` according to its eviction policy. **Failover/restart** can lose keys or revert state to an older point depending on persistence and replication.

| Phenomenon | Example | What Must Be Guaranteed |
| --- | --- | --- |
| Session idle timeout expires | User inactive for 30 minutes | Require re-login; never accept an expired session |
| Cart TTL expires | Customer returns after many days | Clearly inform that the cart expired; do not create an order from missing data |
| `allkeys-lru` evicts session/cart | Memory pressure | Only use if data loss impact is acceptable; consider separating cache from sessions/carts |
| Redis restarts with periodic RDB only | New sessions/carts not yet in snapshot | Be prepared to lose sessions/carts; evaluate RPO |
| AOF/replica does not reflect latest write | Failover right around update time | Do not assume ACKed commands are always durable |
| Keyspace notification missed | Worker fails to hear key expiration | Never use notifications as the sole mechanism to restock inventory or complete tasks |

### Choosing `maxmemory-policy` by Data Type

- For **regenerable cache**, `allkeys-lru`/`allkeys-lfu` can be helpful when memory fills; the application must tolerate misses and prevent stampedes.
- For **sessions and carts that must be retained until TTL**, `noeviction` may be more appropriate to stop Redis from arbitrarily deleting keys early. When RAM fills, write commands requiring memory allocation can return errors; monitoring and scaling plans must be in place.
- When using `volatile-*` policies, only keys with an expiry are eviction candidates. **Having a TTL does not mean a key will be kept until expiration**, if the policy allows early eviction.

Separate instances/clusters by **data-loss tolerance**: product caches can be evicted, whereas critical sessions/carts have a different policy. `maxmemory` is not an absolute physical RAM ceiling; account for buffers, fragmentation, COW, persistence, and RSS when sizing pods/containers.

### Persistence and RPO/RTO for Sessions/Carts

If carts are a convenience that can be lost, lightweight persistence may fit depending on the SLA. If losing carts significantly impacts revenue or user experience, evaluate AOF, backups, replicas, storage, and persisting carts in a DB. Enabling AOF does not turn Redis into a strong transactional database across multiple systems.

When Redis fails:

- Sessions may be invalidated → prompt the user to log in again.
- Temporary carts may need to be rebuilt from a durable copy → handle duplicate/missing items by version.
- OTP/lease gone → reissue the challenge or ask to restart the flow; avoid treating a missing key as a successful operation.
- Critical jobs → read durable state/queue and run recovery instead of inferring from a missing Redis key.

## 10. Security and Privacy

Redis must never be exposed directly to the Internet for mobile/web clients to manipulate sessions or carts. The backend application authenticates users, derives Redis keys, and restricts allowed commands.

| Risk | Mitigation |
| --- | --- |
| Guessing or stealing session IDs | High-entropy tokens, TLS, Secure/HttpOnly/SameSite cookies, session ID rotation on login |
| Session fixation and reuse of old tokens | Issue a new ID after authentication/privilege elevation, revoke old sessions |
| Modifying `userId`/`cartId` to view someone else's cart | Take user ID from authentication context, verify ownership; never take Redis keys directly from requests |
| Information leakage through keys or logs | Use internal IDs/digests; never log tokens/cookies/OTP codes |
| OTP brute force | Rate limit by account/IP/challenge, short lifetime, attempt limits, audit |
| Unauthorized Redis access | Least-privilege ACLs, TLS in transit, private network, per-app read/write permissions, secure backups |
| Restoring backups containing active sessions | Restrict backup access/encrypt backups, evaluate revoking or rotating session secrets after an incident |
| Cache holding personal data too long | Business-justified TTLs, minimal fields, appropriate deletion/retention policies |

For sensitive permissions, privileges granted at session start may change before the session expires. You can store `authVersion` or a policy-update timestamp to re-verify; if instant revocation is required, design checks at the source or use a reliable revocation-event broadcast protocol.

## 11. Operations and Monitoring

Metrics to monitor together:

| Group | Metrics/Observations | Meaning |
| --- | --- | --- |
| Key count and TTL | Cardinality by namespace, `TTL`/`PTTL` samples, keys without expiry | Detect memory leaks and accidentally stripped TTLs |
| Memory | `used_memory`, `used_memory_rss`, `mem_not_counted_for_evict`, fragmentation | Identify dataset pressure and non-dataset memory overhead |
| Cache | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Separate normal expiration from eviction due to RAM shortage |
| Connections/latency | `connected_clients`, `rejected_connections`, client p95/p99, timeouts, SLOWLOG | Detect client/Redis/network bottlenecks |
| Session | Sessions created, extended, expired, revoked, failed verifications | Cross-check login policies and incidents |
| Cart | Cart count, size/cart, retried idempotency requests, checkout conflicts | Spot hot users and concurrent update bugs |
| Temporary data | OTP fail rate, rate-limit rejects, stalled jobs, expired challenges | Track business risk and abuse |
| Durability | `INFO persistence`, replica lag, last backup restore test | Assess recoverability |

Read-only inspection commands:

```bash
redis-cli -p 6380 INFO memory
redis-cli -p 6380 INFO keyspace
redis-cli -p 6380 INFO stats
redis-cli -p 6380 INFO clients
redis-cli -p 6380 INFO persistence
redis-cli -p 6380 INFO replication
redis-cli -p 6380 MEMORY USAGE 'cart:{u42}:items'
redis-cli -p 6380 TTL 'cart:{u42}:items'
```

Never run `KEYS *` in production to list all sessions. If sampling is needed, use controlled `SCAN` or application-level stats. `SCAN` does not produce an atomic snapshot; counts can change while scanning. Avoid exposing sensitive session/cart data in dashboards.

Capacity planning should estimate:

\[
M_{\mathrm{dataset}}\approx
N_{\mathrm{sessions}}\times B_{\mathrm{session}}+
N_{\mathrm{carts}}\times B_{\mathrm{cart}}+
N_{\mathrm{temporary}}\times B_{\mathrm{temporary}}.
\]

The `B` factors must **be measured using representative data** (for example via `MEMORY USAGE`, including overhead), then add budgets for buffers, allocator, COW, replication, and headroom. Never take a 100-byte sample JSON and assume each Redis key consumes only 100 bytes. Forecast peak logins/carts, concurrent requests, and TTLs alongside RAM, CPU, disk, and network.

## 12. Functional, Concurrency, and Failure Testing

### 12.1. Session Testing

1. Create a session; verify cookie flags and that the Redis key has a TTL.
2. Perform multiple valid accesses; idle TTL is extended without exceeding absolute expiry.
3. Log out while parallel requests are in flight; no new request may reuse a revoked session beyond the system's guarantee boundary.
4. User changes password / elevates privileges: verify session ID rotation and session revocation policy.
5. Redis restarts or fails over mid-request: the service responds in a controlled manner without creating "ghost" sessions.
6. Test sessions with missing/tampered fields, keys without TTL, and cookies deleted client-side.

### 12.2. Cart Testing

1. Two requests concurrently increment an SKU from 2 to 3: the final result must be 4 for two valid operations with no lost update.
2. Resend the same `requestId` after a response timeout: the quantity must not increment again within the idempotency window.
3. Try negative quantities, values above `maxQty`, or invalid SKUs: the script must reject before writing.
4. One device edits the cart while another checks out: test snapshots/versions and prevent deleting new changes.
5. Cart TTL expires mid-browsing session; the API must handle an empty cart and notify clearly.
6. Redis restart or eviction: assess potential data loss and recovery behavior per SLA.

### 12.3. Temporary Data Testing

1. Expired OTP, wrong OTP, valid OTP, and two requests concurrently submitting the OTP: only one request succeeds within the protocol scope.
2. A wrong OTP must not automatically delete a valid challenge, unless attempt-limit policy requires it.
3. Send >5 requests within a fixed rate-limit window: verify the limit and behavior at window boundaries.
4. Lease expires before a worker finishes: the database must still reject unauthorized/stale writes.
5. Job key is deleted while the job is still running: the UI must not infer the job succeeded or failed solely from a cache miss.

### 12.4. Load Testing and Fault Injection

Choose representative workloads: concurrent sessions, ratio of requests with valid cookies, hit/miss ratio, items/cart, mutations/cart, and challenge issuance rate. Measure p95/p99 from Java, Redis CPU/RSS, evictions, latency during AOF rewrite, replica failover, and backend DB checkout.

In the lab, deliberately test Redis timeouts, connection drops, failover, memory pressure, and client retries. When Redis is only a cache, a failure can bypass to the source; when Redis is the session/OTP store, enforce a clear policy: require re-login, prompt retry, or pause sensitive actions. Never allow a Redis error to silently turn into "authentication succeeded" or "checkout succeeded".

## 13. Sample Deployment Runbook

```mermaid
flowchart TD
    A[Identify data and source of truth] --> B{Is key loss acceptable?}
    B -->|Yes, regenerable| C[Cache or temporary state with TTL]
    B -->|No| D[Durable DB/queue + Redis if needed]
    C --> E[Choose String, Hash, Set, Stream]
    D --> E
    E --> F[Design TTL, absolute limits, and namespace]
    F --> G[Design atomicity and idempotency]
    G --> H[Enforce auth, ACLs, and sensitive data controls]
    H --> I[Test retries, crashes, eviction, failover]
    I --> J{Meets business and performance criteria?}
    J -->|No| G
    J -->|Yes| K[Phased rollout, monitoring, and restore drills]
```

Pre-production traffic checklist:

- [ ] Session IDs have sufficient randomness, secure cookies; raw tokens never appear in Redis keys or logs.
- [ ] Sessions have idle timeout, absolute timeout, logout/revoke, session rotation, and permission-change policies.
- [ ] All temporary keys have appropriate TTLs; distinguish missing keys, keys without TTL, and evicted keys.
- [ ] Carts use atomic operations, quantity caps, and idempotency when requests can retry.
- [ ] Prices, promotions, inventory, and payments are verified at transactional sources; carts are never treated as orders.
- [ ] Multi-operation keys in Lua/transactions are placed in the same slot when deployed on Cluster.
- [ ] Verification codes have expiration, attempt limits, single-use consumption, and handling when Redis is unavailable.
- [ ] Critical jobs/bookings have durable state and recovery outside Redis TTL.
- [ ] Redis `maxmemory-policy`, persistence, replicas, RPO/RTO, and restore capability match each data category.
- [ ] Metrics exist for TTL, eviction, latency, idempotency retries, session revocation, cart mutations, and Redis errors.
- [ ] Tested concurrency, crash/failover, key loss, token leakage in logs, and Java error-handling paths.

## 14. Practice Exercises

**Exercise 1 – Idle and absolute session timeouts.** A user logs in at 09:00 with a 30-minute idle timeout and an 8-hour absolute timeout. Requests arrive at 09:20, 09:45, 16:50, and 17:05. Determine when the TTL can be extended and which request must re-login; note that the 16:50 request is only valid if there was no 30-minute idle gap beforehand.

**Exercise 2 – Cart concurrency.** A cart has `sku-1001=2`. Two requests both want `+1`, then one times out and retries. Compare `HGET → HSET`, `HINCRBY`, and a script with an idempotency key. State the expected outcomes and reasons.

**Exercise 3 – Redis as the sole data source.** Product requirements state customers can return after 14 days and must not lose their cart if a Redis primary fails. Choose cart storage, persistence, replication, and recovery mechanisms; evaluate why simply increasing TTL is insufficient.

**Exercise 4 – One-time OTP.** Design a password-reset challenge with a 5-minute TTL and a maximum of 5 attempts. Write the creation, verification, consumption, retry, and DB-update-failure handling flows; specify which data must never be logged.

**Exercise 5 – Temporary job state and expiration events.** A report export job takes 20 minutes, while Redis stores progress with a 10-minute TTL. Explain why progress key expiration does not prove job failure and how to design a durable status source with polling.

## References

- [Redis — EXPIRE, TTL, and key expiration](https://redis.io/docs/latest/commands/expire/)
- [Redis — SET with NX/EX/PX](https://redis.io/docs/latest/commands/set/)
- [Redis — GETEX](https://redis.io/docs/latest/commands/getex/)
- [Redis — GETDEL](https://redis.io/docs/latest/commands/getdel/)
- [Redis — HINCRBY](https://redis.io/docs/latest/commands/hincrby/)
- [Redis — Transactions and WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Key eviction policies](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Keyspace notifications and delivery guarantees](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Spring Session — Spring Session Data Redis](https://docs.spring.io/spring-session/reference/configuration/redis.html)
