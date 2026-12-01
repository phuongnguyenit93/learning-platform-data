# Key-Based Access Experiments and Verifying Concurrent Updates

In the **key–value** database model, the fundamental operation is providing a **unique key** to read, write, or delete the corresponding value. This model fits caches, login sessions, counters, shopping cart state, and data looked up by a known identifier.

However, moving from "key lookups are fast" to building a system that remains correct when hundreds of requests mutate the same key concurrently is a major step. Two threads can read the same stale value and overwrite each other's work. A write can commit while the application never receives the acknowledgement. Operations that behave properly sequentially can yield wrong results under concurrent load.

This lab uses **Redis** as a concrete environment illustrating key–value NoSQL. Redis supports strings, key-level commands, atomic integer increments, and optimistic transactions via `WATCH/MULTI/EXEC`. Key design and write-contention principles apply far beyond Redis; exact command syntax and guarantee scopes depend on each product.

## 1. Lab Objectives and Scope

After completing this lab, you will be able to:

1. Create and access data by key using `SET`, `GET`, `MGET`, `EXISTS`, `DEL`, and `TTL`.
2. Distinguish direct key access from conditional search or scanning.
3. Observe how value size and network round trips affect operation latency.
4. **Intentionally reproduce a lost update** when two tasks execute `GET → compute → SET`.
5. Verify how `INCR` / `INCRBY` solve single-key counter increments.
6. Use `WATCH/MULTI/EXEC` to guard more complex *read–modify–write* updates.
7. Interpret the experiment's limits: single-command atomicity differs from multi-key transactions, durability, replica consistency, and end-to-end business idempotency.

### Running Scenario

A store sells product `P101`. We need to store:

| Key | Sample Value | Task |
|---|---|---|
| `lab:row84:product:P101` | `"Bluetooth Headphones"` | Fetch product name by ID |
| `lab:row84:stock:P101` | `20` | Read and adjust inventory |
| `lab:row84:views:P101` | `0` | Increment view counts under concurrent traffic |
| `lab:row84:session:U42` | `"active"` | Store a value with an expiration |

In a key–value store, `P101` is **not automatically unique across every data type**. We use prefixes such as `product:`, `stock:`, and `views:` to separate meaning. Nor does Redis infer any relationship among those keys merely because they share a suffix.

## 2. Environment Setup

### 2.1. Running Redis Locally

Requirements:

- Docker capable of running a Redis container.
- Python 3.10+ and `pip` for multi-threaded concurrency exercises.
- A terminal capable of running `docker` commands.

Start Redis in a container, binding its port only to the local loopback interface:

~~~bash
docker run --rm --name kv-row84 -p 127.0.0.1:6380:6379 redis:7-alpine
~~~

This command holds the terminal open to display Redis logs. Open a **second terminal** and verify:

~~~bash
docker exec kv-row84 redis-cli PING
~~~

Expected output:

~~~text
PONG
~~~

If port 6380 is already in use, pick another host port and update the port number in the Python scripts below. If Docker needs to pull the image, an internet connection is required during setup. All commands in this lab touch only keys prefixed with `lab:row84:` to avoid modifying unrelated data.

After finishing, stop the container with `Ctrl+C` in the Redis terminal or run:

~~~bash
docker stop kv-row84
~~~

Because `--rm` is used with no mounted volume, test data vanishes when the container stops. That is a property of **this test environment configuration**, not a statement that all Redis deployments lack persistence.

### 2.2. Installing the Python Library

~~~bash
python -m pip install "redis>=5,<7"
~~~

All Python snippets below connect to:

~~~python
import redis

r = redis.Redis(
    host="127.0.0.1",
    port=6380,
    db=0,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)

print(r.ping())  # True if connection succeeds
~~~

`decode_responses=True` decodes string values into Python `str` objects. When working with raw binary payloads, adjust client settings and types accordingly.

## 3. Experiment 1: Direct Key-Based Operations

### 3.1. Writing and Reading a Value

Run in your terminal using `redis-cli`:

~~~bash
docker exec kv-row84 redis-cli SET lab:row84:product:P101 "Bluetooth Headphones"
docker exec kv-row84 redis-cli GET lab:row84:product:P101
docker exec kv-row84 redis-cli EXISTS lab:row84:product:P101
docker exec kv-row84 redis-cli GET lab:row84:product:P999
~~~

Typical corresponding output:

~~~text
OK
Bluetooth Headphones
1
(nil)
~~~

Where:

- `SET key value`: creates or replaces the key's string value.
- `GET key`: retrieves the value by **exact key**.
- `EXISTS key`: returns `1` if the key exists, `0` otherwise.
- `GET` on a missing key returns `nil`.

Access flow:

~~~mermaid
flowchart LR
    A["Client knows productId=P101"] --> B["Build key: lab:row84:product:P101"]
    B --> C["GET(key)"]
    C --> D["Redis looks up key"]
    D --> E["Return value: Bluetooth Headphones"]
~~~

The strength of key–value stores is that the app **never scans records to find the key** once the identifier is known. With an in-memory hash table, Redis key lookups run in O(1) average time, though actual latency still reflects networking, CPU, value size, memory, and concurrent load.

### 3.2. Overwriting and Deleting

~~~bash
docker exec kv-row84 redis-cli SET lab:row84:product:P101 "Wireless Headphones"
docker exec kv-row84 redis-cli GET lab:row84:product:P101
docker exec kv-row84 redis-cli DEL lab:row84:product:P101
docker exec kv-row84 redis-cli EXISTS lab:row84:product:P101
~~~

After the second `SET`, the new content replaces the old; `DEL` deletes the key, and `EXISTS` returns `0`. If the goal is writing only when the key does not exist yet, plain `SET` is insufficient because it **overwrites unconditionally**.

Test create-once behavior:

~~~bash
docker exec kv-row84 redis-cli SET lab:row84:product:P101 "First value" NX
docker exec kv-row84 redis-cli SET lab:row84:product:P101 "Second value" NX
docker exec kv-row84 redis-cli GET lab:row84:product:P101
~~~

`NX` writes only if the key **does not yet exist**. The first call returns `OK`; the second leaves the key untouched and Redis CLI displays `(nil)`. The final value remains `First value`.

### 3.3. Reading Multiple Keys: Multiple Round Trips vs. `MGET`

~~~bash
docker exec kv-row84 redis-cli MSET lab:row84:product:P101 "Headphones" lab:row84:product:P205 "Charging cable" lab:row84:product:P300 "Mouse"
docker exec kv-row84 redis-cli MGET lab:row84:product:P101 lab:row84:product:P205 lab:row84:product:P300
~~~

`MSET` sets multiple strings and `MGET` fetches multiple string keys in one call. From the app's standpoint, this cuts **network round trips** compared to sequential `GET` calls. Conversely, a batch returning huge values still consumes bandwidth, memory, and response time. Never assume every `MGET` is always cheaper across all distributed topologies or clients.

### 3.4. Verifying Time to Live (TTL)

~~~bash
docker exec kv-row84 redis-cli SET lab:row84:session:U42 active EX 30
docker exec kv-row84 redis-cli TTL lab:row84:session:U42
docker exec kv-row84 redis-cli GET lab:row84:session:U42
~~~

`EX 30` sets expiration to **30 seconds**. `TTL` returns remaining seconds (counting down as time passes); after expiration, `GET` returns `nil`.

Special `TTL` return values:

| Value | Meaning |
|---|---|
| Non-negative integer | Remaining lifetime in seconds |
| `-1` | Key exists with no expiration |
| `-2` | Key does not exist |

Expiration suits caches or sessions, though a short TTL never provides long-term business durability. Also, plain `SET key value` on an existing key clears its prior TTL; pass the appropriate option if you want to keep the expiration.

### 3.5. Key Lookup Differs from Attribute Querying

In the example, `GET lab:row84:product:P101` knows the key upfront and executes directly. By contrast, "find all products priced under 500,000" cannot be solved by `GET` alone.

The application may need to:

- Maintain application-managed **secondary index keys**, e.g., grouped by price bucket or category.
- Use another Redis data structure suited to the access pattern.
- Use a search or query engine with field-level indexing if requirements demand it.

Never use `KEYS *` as a business search mechanism under heavy production load: scanning the entire keyspace can block processing. `SCAN` traverses incrementally yet **does not replace a business index**, guarantees no ordering, can emit duplicates, and must loop until the cursor returns to 0.

## 4. Experiment 2: Measuring Key-Access Latency

Key-access latency depends on more than the Redis hash lookup itself. Each call from Python includes request encoding, TCP transmission, Redis execution, response transmission, and client decoding.

The script below measures:

- `GET` on small vs. large strings.
- `SET` on small vs. large strings.
- **Client-side end-to-end duration**, measured per individual unpipelined call.

Create `latency_lab.py` in any working directory:

~~~python
from math import ceil
from statistics import mean, median
from time import perf_counter_ns
from redis import Redis

r = Redis(host="127.0.0.1", port=6380, decode_responses=False)
PREFIX = "lab:row84:bench:"


def percentile(values, p):
    ordered = sorted(values)
    index = max(0, ceil(p / 100 * len(ordered)) - 1)
    return ordered[index]


def measure(label, action, samples=400):
    # Warm up the connection so initial connect overhead is excluded from samples.
    for _ in range(20):
        action()

    times_ms = []
    for _ in range(samples):
        start = perf_counter_ns()
        action()
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        times_ms.append(elapsed_ms)

    print(
        f"{label:17} "
        f"mean={mean(times_ms):7.3f} ms "
        f"p50={median(times_ms):7.3f} ms "
        f"p95={percentile(times_ms, 95):7.3f} ms "
        f"p99={percentile(times_ms, 99):7.3f} ms"
    )


payloads = {
    "128B": b"x" * 128,
    "32KiB": b"x" * (32 * 1024),
}

for size_label, value in payloads.items():
    key = PREFIX + size_label
    r.set(key, value)
    measure(f"GET {size_label}", lambda: r.get(key))
    measure(f"SET {size_label}", lambda: r.set(key, value))

for size_label in payloads:
    r.delete(PREFIX + size_label)
~~~

Run:

~~~bash
python latency_lab.py
~~~

The program **prints live measurements from your environment** rather than matching fixed numbers. Column meanings:

| Metric | Interpretation |
|---|---|
| `mean` | Average call latency |
| `p50` | Median; ~50% of operations finish at or below this latency |
| `p95` | ~95% of operations finish at or below this latency |
| `p99` | Reveals tail latency, sensitive to load jitter |

**Measurement limits:** running over loopback with one client and small payloads does not model multi-host networks, shards, replicas, evictions, app-tier cache misses, or real contention. Never cite these numbers as proof that Redis or any key–value store will hit identical latencies in production.

For trustworthy benchmarks, test concurrently across varied QPS, connection pool configs, payload sizes, key distributions, and sustained durations—tracking CPU, memory, network, errors, and timeout rates.

## 5. Anatomy of a Lost Update Under Concurrent Key Edits

Suppose `lab:row84:views:P101 = 0`. Two requests both want to increment views by 1.

Seemingly valid logic:

~~~python
old = int(r.get("lab:row84:views:P101"))
new = old + 1
r.set("lab:row84:views:P101", new)
~~~

Single-threaded, the result is 1. With two threads, operations can interleave:

| Time | Client A | Client B | Value in Redis |
|---|---|---|---|
| T0 | — | — | 0 |
| T1 | GET → 0 | — | 0 |
| T2 | — | GET → 0 | 0 |
| T3 | Compute 0 + 1 | Compute 0 + 1 | 0 |
| T4 | SET 1 | — | 1 |
| T5 | — | SET 1 | **1** |

After two increments we expect **2**, yet the actual value is **1**. One increment was lost (**lost update**).

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET views:P101
    R-->>A: 0
    B->>R: GET views:P101
    R-->>B: 0
    A->>R: SET views:P101 1
    R-->>A: OK
    B->>R: SET views:P101 1
    R-->>B: OK
    Note over A,B: Both receive OK, final result = 1
~~~

Each `GET` or `SET` executes atomically in Redis per command semantics, yet **the sequence assembled by the application is not atomic**. This is the most common pitfall when learning concurrent updates.

## 6. Experiment 3: Deliberately Reproducing a Lost Update

To make the race reproducible, use `threading.Barrier` to force **both workers to finish reading the old value before either writes**.

Create `race_lab.py`:

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from redis import Redis

r = Redis(host="127.0.0.1", port=6380, decode_responses=True)
KEY = "lab:row84:views:P101"
r.set(KEY, 0)

barrier = Barrier(2)


def unsafe_increment(worker_id):
    old = int(r.get(KEY))
    print(f"worker={worker_id}: read={old}")

    # Both workers must reach this point before continuing.
    barrier.wait(timeout=10)

    r.set(KEY, old + 1)
    print(f"worker={worker_id}: wrote={old + 1}")


with ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(unsafe_increment, [1, 2]))

actual = int(r.get(KEY))
print("Expected:", 2)
print("Actual:  ", actual)
~~~

Run:

~~~bash
python race_lab.py
~~~

Expected sample output:

~~~text
worker=1: read=0
worker=2: read=0
worker=2: wrote=1
worker=1: wrote=1
Expected: 2
Actual:   1
~~~

Print order between workers may vary, yet because the barrier forces both to read 0, the final **1** deterministically reproduces the lost update whenever both operations complete normally.

If the script raises `BrokenBarrierError`, `TimeoutError`, or a connection error, do not interpret that as a lost update; verify Redis is running and both workers started cleanly.

### Why Not Use `sleep` to Trigger the Race?

Adding `time.sleep(0.1)` makes interleaving more likely, yet outcomes still depend on CPU speed, thread scheduling, and network timing. `Barrier` expresses an **explicit synchronization condition**: no thread may write until both have read, making the experiment reliably observable.

This race has nothing to do with Python's Global Interpreter Lock (GIL); it happens because Redis calls span **multiple independent network round trips**. Two Java processes, Go services, or separate API servers hit the exact same bug.

## 7. Experiment 4: Incrementing Counters with Atomic Commands

Redis provides `INCR key` to increment an integer stored at a key by 1, and `INCRBY key delta` to add another integer delta.

~~~bash
docker exec kv-row84 redis-cli SET lab:row84:views:P101 0
docker exec kv-row84 redis-cli INCR lab:row84:views:P101
docker exec kv-row84 redis-cli INCRBY lab:row84:views:P101 5
docker exec kv-row84 redis-cli GET lab:row84:views:P101
~~~

After `INCR` the value is 1; after `INCRBY ... 5` it is **6**. Each increment is a single atomic operation on the Redis server, with no client-coordinated `GET → compute → SET` gap.

### 7.1. Multi-Threaded Verification

Create `atomic_counter_lab.py`:

~~~python
from concurrent.futures import ThreadPoolExecutor
from redis import Redis

r = Redis(host="127.0.0.1", port=6380, decode_responses=True)
KEY = "lab:row84:atomic:counter"
WORKERS = 8
INCREMENTS_PER_WORKER = 1000
EXPECTED = WORKERS * INCREMENTS_PER_WORKER

r.set(KEY, 0)


def work(worker_id):
    for _ in range(INCREMENTS_PER_WORKER):
        r.incr(KEY)
    return worker_id


with ThreadPoolExecutor(max_workers=WORKERS) as pool:
    list(pool.map(work, range(WORKERS)))

actual = int(r.get(KEY))
print(f"Expected: {EXPECTED}")
print(f"Actual:   {actual}")
print(f"Correct:  {actual == EXPECTED}")
~~~

Run:

~~~bash
python atomic_counter_lab.py
~~~

Once all 8 threads complete 1,000 increments each, expect:

~~~text
Expected: 8000
Actual:   8000
Correct:  True
~~~

`INCR` fits whenever **the entire state change is adding an integer to one key**. However, if business logic requires "check sufficient stock, deduct stock, create an order, and record payment," a single `DECR` cannot cover all those conditions and related mutations.

### 7.2. Integer Atomicity and Idempotency Are Two Separate Problems

Suppose a view-increment request times out and the client retries:

~~~text
INCR views:P101     -> Redis increments from 10 to 11
Response lost
INCR views:P101     -> Redis increments again from 11 to 12
~~~

Both `INCR` commands were **atomic**, yet the same user event gets counted twice if retries are not deduplicated. Counting each event at most once requires an **event/request ID**, a deduplication store, and tying the processed marker atomically to the increment. Atomicity prevents **lost updates**; idempotency prevents **duplicate execution**.

## 8. Experiment 5: Conditional Updates with WATCH/MULTI/EXEC

`INCR` handles simple addition cleanly. Yet tasks often need to **read a value, evaluate a condition, compute a new value, and only then decide to write**—for example, never letting inventory drop below zero.

Redis supports optimistic transactions:

- `WATCH key`: monitors the key for mutations prior to transaction execution.
- `MULTI`: begins queuing commands to run as a transaction.
- `EXEC`: executes queued commands only if watched keys were untouched per Redis rules; if a conflicting change occurred, the transaction aborts.
- `UNWATCH`: clears watches when exiting early without executing.

### 8.1. Why Doesn't MULTI/EXEC Alone Solve Every Race?

Consider this logic:

~~~text
GET stock:P101         -> 1
IF stock > 0:
    MULTI
    SET stock:P101 0
    EXEC
~~~

Two clients can both read 1, both see stock available, and both submit purchases. `MULTI/EXEC` only batches commands queued after the read; it **does not detect mutations occurring after the client's earlier read**.

To validate conditions against previously read state, pair `WATCH` before `GET`, or run an atomic script/command encapsulating the whole check-and-write.

### 8.2. Example: Purchasing an Item with Optimistic Locking

Create `cas_stock_lab.py`:

~~~python
from concurrent.futures import ThreadPoolExecutor
from redis import Redis, WatchError

r = Redis(host="127.0.0.1", port=6380, decode_responses=True)
KEY = "lab:row84:stock:P101"
INITIAL_STOCK = 5
BUYERS = 20

r.set(KEY, INITIAL_STOCK)


def buy_one(buyer_id):
    while True:
        try:
            # Each attempt gets its own pipeline; never share
            # a pipeline object across threads.
            with r.pipeline() as pipe:
                pipe.watch(KEY)
                raw = pipe.get(KEY)
                stock = int(raw or 0)

                if stock <= 0:
                    pipe.unwatch()
                    return buyer_id, False

                pipe.multi()
                pipe.set(KEY, stock - 1)
                pipe.execute()
                return buyer_id, True

        except WatchError:
            # Key was modified: re-read and retry with fresh data.
            continue


with ThreadPoolExecutor(max_workers=BUYERS) as pool:
    results = list(pool.map(buy_one, range(BUYERS)))

successful = sum(1 for _, success in results if success)
remaining = int(r.get(KEY))

print("Initial stock:", INITIAL_STOCK)
print("Successful:   ", successful)
print("Remaining:    ", remaining)
print("Invariant:    ", successful + remaining == INITIAL_STOCK)
~~~

Run:

~~~bash
python cas_stock_lab.py
~~~

Starting with **5 units** and 20 buyers, once all workers finish normally, expect:

~~~text
Initial stock: 5
Successful:    5
Remaining:     0
Invariant:     True
~~~

Whenever one worker commits a change to `stock:P101`, any other worker that `WATCH`ed and read the old value receives `WatchError` on `EXEC` and loops to re-read the updated count rather than deducting from stale state.

The `redis-py` client uses `pipeline` to execute `WATCH/MULTI/EXEC` over the same connection. Each worker must create its **own pipeline** during contention. Using a regular pipeline solely for batching does not automatically provide conflict detection.

### 8.3. Invariant to Preserve

Let:

- `S0`: initial stock count.
- `N`: number of successful purchases.
- `S1`: remaining stock after all operations finish.

For a lab that only deducts one unit per purchase with no restocks or returns:

\[
S_0 = N + S_1,\quad S_1 \ge 0
\]

In our run, `S0 = 5`, `N = 5`, `S1 = 0`. If final stock is 0 while the app told 8 buyers their purchase succeeded, business logic is broken. **Verify both stored state and operation return values**, not just one counter.

### 8.4. Cost Under High Contention

`WATCH` handles conditional writes cleanly, yet when many clients contend on a hot key, aborted `EXEC` calls climb:

- Re-reads and retries increase.
- Tail latency (p95/p99) climbs.
- Individual workers can suffer repeated conflicts even while behaving correctly.

Add retry caps, bounded backoff, or designs that reduce hot-key contention. In production, exhausting a retry budget must report **failure**, never silently claim success.

## 9. Comparing Three Ways to Update the Same Key

| Approach | What Is Protected | Outcome on Concurrent Counter Increments | Costs and Limits |
|---|---|---|---|
| `GET → compute → SET` | Each command individually | Increments can be lost | Simple yet wrong under multi-worker contention |
| `INCR` / `INCRBY` | Entire integer addition in one command | Every succeeded command applies once | Great for counters; cannot express arbitrary conditions |
| `WATCH → GET → MULTI → SET → EXEC` | Detects changes between read and write | Conflicting updates must retry | More flexible; retry overhead under heavy contention |

When logic must check and mutate multiple fields or keys conditionally, also evaluate **atomic server-side scripts** or DBMS-supported transaction primitives. Never infer distributed cross-shard atomicity merely from the "key–value" label.

## 10. Experiment 6: Conditional Updates Using a Redis Script

Another way to cut round trips and avoid `WATCH` retry churn is packaging check-and-update logic inside **a Lua script**. Redis executes the script atomically with respect to server commands: no other client commands interleave between steps of a running script.

The following script deducts one unit of stock if available:

~~~lua
local key = KEYS[1]
local current = tonumber(redis.call("GET", key) or "0")

if current <= 0 then
    return 0
end

redis.call("DECR", key)
return 1
~~~

Running from Python:

~~~python
from concurrent.futures import ThreadPoolExecutor
from redis import Redis

r = Redis(host="127.0.0.1", port=6380, decode_responses=True)
KEY = "lab:row84:stock:script:P101"

script = r.register_script("""
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
if current <= 0 then
    return 0
end
redis.call('DECR', KEYS[1])
return 1
""")

r.set(KEY, 5)


def buy_one(_):
    return int(script(keys=[KEY])) == 1


with ThreadPoolExecutor(max_workers=20) as pool:
    results = list(pool.map(buy_one, range(20)))

print("Successful:", sum(results))
print("Remaining: ", int(r.get(KEY)))
~~~

Expected result is also **5 successful buyers, 0 remaining**.

**Comparison with WATCH:** scripts reduce client retries and network round trips for short operations, yet long or expensive scripts block Redis and stall other clients. Keep only concise check-and-write logic inside scripts, and never call external services from within a script.

In Redis Cluster, keys accessed by a script must obey cluster routing and atomicity rules. Here, the script touches **one key** to keep behavior clear.

## 11. Concurrent Updates Across Multiple Keys: Lab Limits

Placing an order may require:

~~~text
1. Decrement stock:P101 from 5 to 4.
2. Create order:O900.
3. Save payment:PAY700 in the appropriate state.
4. Publish an OrderCreated event to a queue.
~~~

The `DECR` or script above **protects only one piece** if orders and payments live in separate services. If stock deducts and order creation fails, the system needs recovery or compensation.

Boundaries can be categorized as:

| Boundary | Candidate Mechanisms | Questions to Answer |
|---|---|---|
| Single string key | `INCR`, `DECR`, `SET NX`, Lua, or CAS | Can the command express the full invariant? |
| Keys on one Redis server | `MULTI/EXEC`, `WATCH`, or Lua where appropriate | How are preconditions, errors, and rollbacks handled? |
| Multiple shards/partitions | Product-supported transactions or distributed mechanisms | What are cross-shard limits and consistency guarantees? |
| Multiple services/partners | Outbox, state machines, idempotency, reconciliation | How do you detect whether an effect occurred after a step times out? |

For example, acquiring a lock via `SET lock:key value NX EX ...` can coordinate certain tasks, yet **it is not a transaction**. Locks can expire while a slow worker is still running, letting two workers mutate target state unless fencing tokens, version checks, or conditional writes guard the target resource. For simple integer updates, `INCR` or conditional writes are usually cleaner than building distributed locks.

## 12. Measuring Round-Trip Impact: Sequential GET vs. MGET

Application requests often need several related attributes: product name, stock, and views. With our earlier key naming, these sit in separate keys.

Create `multi_get_lab.py`:

~~~python
from time import perf_counter_ns
from redis import Redis

r = Redis(host="127.0.0.1", port=6380, decode_responses=True)
PREFIX = "lab:row84:multi:"
KEYS = [f"{PREFIX}{i}" for i in range(100)]

for i, key in enumerate(KEYS):
    r.set(key, str(i))


def time_ms(action):
    start = perf_counter_ns()
    result = action()
    return (perf_counter_ns() - start) / 1_000_000, result


sequential_ms, values_1 = time_ms(lambda: [r.get(k) for k in KEYS])
multi_ms, values_2 = time_ms(lambda: r.mget(KEYS))

print("Values equal:     ", values_1 == values_2)
print("Sequential GET ms:", round(sequential_ms, 3))
print("MGET ms:          ", round(multi_ms, 3))

r.delete(*KEYS)
~~~

Run:

~~~bash
python multi_get_lab.py
~~~

Both approaches return values in **the exact input key order**; `MGET` typically cuts round-trip overhead. Because this is a single noisy measurement, repeat across many samples with warm-up and inspect p95/p99 for rigorous performance comparisons.

If queries routinely fetch all three attributes together, consider:

- Storing related attributes in **one value** accessed by one key.
- Using a **hash** structure when fields within one key need independent reads/updates.
- Batching/pipelining commands when keys cannot be merged.

This choice impacts value size, over-fetching, update scope, and single-key contention. Merging everything into one big key is not automatically optimal.

## 13. Designing Meaningful Concurrency Verification Tests

Before declaring code "concurrency-safe," define a **measurable invariant** and a deterministic way to induce contention.

### 13.1. Define Invariants Before Running

| Scenario | Invariant | Verification Check |
|---|---|---|
| 8 × 1,000 counter increments | `final counter == succeeded increments` | 8,000 if all complete |
| 20 buyers for 5 items | `successful buys + final stock == 5` | Stock never negative |
| Versioned config update | Only holder of current version writes | Newer edits never overwritten |
| Re-sent identical request | One business intent applies once | Requires idempotency, not just atomic counters |

One "lucky" passing run **never proves** code is race-free. In the lab, `Barrier` forces deterministic interleaving to expose bugs; under realistic load, test across multiple contention levels while monitoring retries and failures.

### 13.2. Variables to Control

- **Key initialization:** set initial state before spawning workers.
- **Thread and iteration counts:** pick exact numbers to compute expected outcomes.
- **Key targeting:** workers must mutate **the same key** when testing contention.
- **Synchronized start:** use barriers or coordinators so workers truly overlap.
- **Error handling:** never confuse connection errors with concurrency conflicts.
- **Successful effects:** count confirmed command/business outcomes, not attempted requests.
- **Latency:** when comparing performance, measure throughput, latency, and retry rates rather than wall-clock total alone.

### 13.3. Signs a Concurrency Test Is Insufficient

| Observation | Why It Is Insufficient |
|---|---|
| Two sequential increments produce 2 | Zero contention; concurrency was never tested |
| 100 threads each hitting a different key | No hot key; lost updates stay hidden |
| Both `SET`s returned `OK` | Two overwriting writes can both return OK |
| Final stock is non-negative | Multiple oversold orders may still have returned success |
| `INCR` reached 8,000 | Proves atomic increments in test conditions, not retry deduplication |
| Passed against standalone Redis | Does not cover replication, failover, clustering, or multi-service transactions |

## 14. Production Considerations

### 14.1. Key Naming to Avoid Collisions and Simplify Operations

Suggested convention:

~~~text
<environment>:<service>:<entity>:<id>:<purpose>

dev:shop:product:P101:details
dev:shop:product:P101:stock
dev:shop:product:P101:views
~~~

Keys should have:

- Clear scoping to prevent cross-system collisions.
- Stable IDs rather than mutable attributes like display names.
- Sensible sizes and encoding; keep raw sensitive data out of key names.
- Distinct TTL policies for caches, sessions, and durable state.

In Redis Cluster, keys distribute across hash slots. Hash tags such as `{P101}` force related keys into the same slot for supported multi-key operations, at the risk of creating hot slots. Never add hash tags purely for visual structure.

### 14.2. Avoiding Hot Keys

If every view across the platform increments one shared key, that storage location becomes a bottleneck. Sharded counters spread writes:

~~~text
views:P101:shard:0
views:P101:shard:1
views:P101:shard:2
...
views:P101:shard:N
~~~

Each request picks a shard via a distribution rule and runs `INCR` on that shard key. Reading total views sums the shards or reads a periodically aggregated rollup where slight lag is acceptable.

**Trade-off:** writes scale out while total reads grow more complex—requiring attention to freshness, aggregation cost, and shard-count migrations. Not every system needs sharded counters.

### 14.3. Durability and Replicas

In practice:

- **Atomicity** of `INCR` describes mutation on the executing instance, not survival across power loss.
- **Persistence** depends on snapshot/AOF settings or product storage architecture.
- **Replication** can be asynchronous; lagging replicas may serve stale reads.
- **Failover** introduces trade-offs around recently ACKed writes, read-after-write, and retries.
- **Clustering** imposes multi-key limits, slot routing, and hot-slot considerations.

When moving from lab Redis to production Redis, Memcached, DynamoDB, or another key–value store, verify exact **command semantics, consistency guarantees, and durability mechanisms** rather than extrapolating from local tests.

### 14.4. Two Defenses for Two Different Failure Classes

~~~text
Lost update:
  Two distinct requests try to modify the same value
  -> atomic commands / CAS / WATCH / transactions

Duplicate execution:
  The same intent is retried after a timeout/failure
  -> idempotency key / business unique ID / state tracking
~~~

Critical workflows such as balance deductions require both: preventing **concurrent overwrites** under contention and preventing **duplicate execution** on retries.

## 15. Self-Practice Exercises

**Exercise 1 — Key Lookups.** Create 10 product keys `lab:row84:product:P001` through `P010`, then write Python code comparing individual reads against a single `MGET`. Compare Redis call count, response bytes, and client-side latency.

**Exercise 2 — Reproducing Lost Updates.** Modify `race_lab.py` to use 4 workers. Use a 4-way barrier so all workers read the initial value before any writes. If each adds 1, explain why the final result can be 1 instead of 4.

**Exercise 3 — Switching to Atomic Operations.** Replace `GET/SET` with `INCR`. Run with the same worker count and increment count. Record final value, total elapsed time, and any exceptions.

**Exercise 4 — Bounding Inventory.** Start with 10 units in stock and run 100 concurrent buyers. Implement both `WATCH/MULTI/EXEC` and a Lua script. Verify stock never goes negative and successes never exceed 10. Observe retry rates under `WATCH`.

**Exercise 5 — Post-Update Failure.** Suppose `INCR` succeeds yet the response is lost and the client retries. Propose a design ensuring the same `eventId` is never counted twice, and explain why `INCR` alone cannot satisfy this requirement.

**Exercise 6 — Key Design for High Load.** If one product receives hundreds of thousands of views/sec, compare one single counter against sharded counters. Describe impacts on write paths, read paths, and displayed total consistency.

## Conclusion

Key-based access lets systems retrieve values directly once the identifier is known, typically with short, predictable paths. However, **being correct for single reads/writes does not imply being correct under concurrent updates**.

Across these experiments:

- `GET`/`SET` demonstrate direct key-based access; `MGET` cuts round trips when reading multiple known keys.
- `GET → compute → SET` produces **lost updates** without conflict control.
- `INCR` solves **single-key atomic counter increments**.
- `WATCH/MULTI/EXEC` detects stale reads and retries when watched keys change.
- Short Lua scripts wrap check-and-update logic into one atomic Redis execution.
- Long-running or multi-system workflows still require **request IDs, appropriate transactions, recovery paths, and reconciliation**.

The ultimate criterion for choosing an update strategy is not speed alone, but **which business invariants must hold true even when requests arrive concurrently, time out, or retry**.
