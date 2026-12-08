# Redis Learning Roadmap, Prerequisites, and Practice Environment

Redis is a **key–value** data system that processes working data primarily in memory. What sets Redis apart is not just fast read/write operations, but also its **String, Hash, Set, Sorted Set, and Streams** structures, support for **TTL**, atomic execution of certain operations, persistence via RDB/AOF, and deployment via replication or clustering.

This lesson belongs to the **Redis Overview** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its goal is to prepare the foundation and practice environment so learners can progress from their first commands to cache design, concurrency handling, Java integration, and performance diagnostics. You do not need to know all of Redis before starting, but you do need a clear goal for each stage and a way to verify outputs directly.

## 1. What Should You Be Able to Do After This Roadmap?

A learner completing the core sections can:

1. Explain where Redis sits in an application architecture and distinguish **regenerable cached data** from business data requiring persistence.
2. Connect to Redis with `redis-cli`; create, read, update, and delete keys; explain outputs of `TYPE`, `EXISTS`, and `TTL`.
3. Choose String, Hash, List, Set, Sorted Set, or Stream for a concrete requirement and use the matching commands.
4. Design key names, TTLs, cache-aside flows, and cache invalidation strategies when source data changes.
5. Identify race conditions and apply atomic commands, `MULTI`/`EXEC`, `WATCH`, or scripts when appropriate; distinguish them from SQL transactions.
6. Describe trade-offs across RDB, AOF, replication, Sentinel, and Redis Cluster; avoid confusing replication with zero data-loss guarantees.
7. Call Redis from a Java application using Jedis/Lettuce/Spring Data Redis, with timeouts and handling for cache misses/connection errors.
8. Collect basic operational signals: latency, cache-hit ratio, key counts, memory, evictions, slow commands, and connections.

These goals follow one principle: **always have test data, hands-on practice, and verifiable output**. Memorizing command names without understanding their effects and failure cases is not enough to use Redis in real systems.

## 2. Prerequisites

| Knowledge Area | Required Prior Level | Why It Matters for Learning Redis | Quick Self-Check |
| --- | --- | --- | --- |
| Client–server, IP, port, TCP | Basic | Applications connect to Redis over the network and can encounter timeouts or connection refused errors | Explain what `127.0.0.1:6379` means |
| Key–value, data types, JSON | Basic | Redis accesses by key; String can hold JSON, but Redis does not natively parse arbitrary JSON attributes as regular String ops | Distinguish a String key holding JSON from a Hash |
| CRUD operations and primary data source | Basic | Need to know which data can be reloaded on a cache miss | Give an example of caching product info |
| RAM, disk, processes | Basic | Redis uses RAM; persistence writes to disk and guarantees differ by configuration | Explain why cached data can disappear |
| Concurrency and atomic operations | Helpful to know | Multiple requests concurrently updating a counter or repopulating cache | Identify the flaw in `GET` then `SET` to increment a count |
| Algorithmic complexity | Helpful to know | Commands can touch a single item or scan huge collections | Conceptually distinguish `O(1)` vs. `O(N)` operations |
| Java, Maven/Gradle, exceptions | Needed for the Java client section | Initializing clients, managing connections, serializing data | Run a Java program calling a network service |
| Docker and terminal | Can learn alongside | Spin up an isolated Redis, tear down, and recreate practice environments | Run `docker --version` and list containers |

If you do not yet have a Java background, you can still learn the entire Redis command curriculum via CLI first. If you are new to Docker, you only need to understand that an image is a template for creating a container, a container is an isolated process, and the `-p` port flag lets your host connect to the service inside.

### Concepts to Distinguish Early

- **Key** is the identifier name; **value** is the data stored under that name. Each key holds one Redis type at a time.
- **TTL (time to live)** is the remaining time before a key expires; **eviction** is removing data due to memory policy; the two mechanisms have different causes.
- **Persistence** concerns recoverability after restarts; **replication** copies data from primary to replica and can experience lag.
- **Single-command atomicity** does not automatically make a sequence of multiple application commands an atomic transaction.
- **Cache** is a copy serving fast reads. If Redis is solely a cache, the system must behave gracefully when a key is absent or Redis is unavailable.

## 3. Competency-Based Learning Roadmap

Duration depends on background and hands-on depth. You can spend one or several sessions per stage; only move forward once outputs can be verified.

| Stage | Topic | Hands-On Practice | Completion Criteria |
| --- | --- | --- | --- |
| **0. Overview** | Problems Redis solves; comparing cache vs. database | Diagram `Client → API → Redis → Database` flow | Explain when Redis should not be used as the sole data source |
| **1. Connection and Keys** | `redis-cli`, `PING`, `SET`, `GET`, `DEL`, `TYPE`, `TTL` | Create `lab:*` keys and let a key expire automatically | Predict outcomes when a key exists, expires, or mismatches type |
| **2. Data Structures** | String, Hash, List, Set, Sorted Set, Streams | Build a counter, learner profile, member set, leaderboard, and event log | Pick appropriate types without serializing everything into JSON |
| **3. Data Design** | Key naming conventions, cardinality, hot keys, TTL, memory | Design keys for a course platform | Specify which keys need TTL and which need long-term storage |
| **4. Caching** | Cache-aside, hit/miss, invalidation, stampede | Place Redis between a Java API and a mock or real database | Describe flows when cache is empty, stale, or Redis fails |
| **5. Concurrency** | `INCR`, `MULTI`/`EXEC`, `WATCH`, scripts/functions | Simulate concurrent requests incrementing a counter or rate limiting | Point out which operations are atomic and which have race conditions |
| **6. Persistence and HA** | RDB, AOF, replicas, Sentinel, Cluster | Restart Redis, inspect data; diagram failover | Explain data-loss risks if a primary crashes before replicas catch up |
| **7. Java Client** | Jedis/Lettuce, Spring Data Redis, serialization, connection pools | Write a Java app incrementing counters and caching info | App handles cache misses and timeouts per policy |
| **8. Operations** | `INFO`, `SLOWLOG`, latency, memory, eviction, security | Observe metrics under a small test workload | Name at least three causes of increased Redis latency |

This sequence is recommended because later stages build on earlier mental models: cache design requires understanding TTL; handling race conditions requires knowing command boundaries; studying Cluster requires understanding keys and multi-key operations.

## 4. Setting Up the Practice Environment

### 4.1. Minimum Components

You need a machine with a terminal (PowerShell, Bash, or equivalent), Docker Engine/Docker Desktop running, and the ability to pull images from a registry. A few hundred MB of RAM usually suffices for basic commands, though extra headroom is helpful for Docker and Java tooling. Multi-node setups are not required at the beginning.

The examples below use the `redis:7.4` image to practice basic Redis commands on a specific version. You may substitute a Redis version supported by your project after checking command compatibility. The host port is bound to **127.0.0.1** to avoid inadvertently exposing the test Redis instance to the network.

Open a terminal on your machine:

```bash
docker --version
docker pull redis:7.4
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 redis:7.4
docker exec redis-lab redis-cli PING
```

The output of the last command should be:

```text
PONG
```

Enter the interactive Redis CLI shell:

```bash
docker exec -it redis-lab redis-cli
```

Once you see the `redis-cli` prompt, you can enter the commands below one by one; use `exit` to leave the CLI. If `redis-cli` is installed locally on the host, you can connect directly with `redis-cli -h 127.0.0.1 -p 6379`. Redis in this lab has no password configured since it is strictly for local testing; never use that configuration on a network-accessible server.

### 4.2. First Lab: Exercising All Five Data Groups

Inside the open **interactive `redis-cli` session**, enter:

```text
# String with expiration time
SET lab:course:42:title "Redis Basics" EX 120
GET lab:course:42:title
TTL lab:course:42:title
TYPE lab:course:42:title

# Counter: server-side increment
SET lab:course:42:views 0
INCR lab:course:42:views
INCR lab:course:42:views
GET lab:course:42:views

# Hash: multiple fields under one key
HSET lab:student:7 name "Lan" level "beginner"
HGET lab:student:7 name
HGETALL lab:student:7

# Set: unique elements
SADD lab:course:42:students student:7 student:8 student:7
SCARD lab:course:42:students
SISMEMBER lab:course:42:students student:7

# Sorted Set: each member has a score
ZADD lab:course:42:ranking 95 student:7 87 student:8
ZREVRANGE lab:course:42:ranking 0 -1 WITHSCORES

# Stream: log event with Redis-generated ID
XADD lab:events * type enroll courseId 42 studentId 7
XRANGE lab:events - + COUNT 10
```

**Observations to record:**

- Two `INCR` calls after setting `0` yield `2`. Redis increments the integer directly without the application running `GET`, adding, and calling `SET`.
- `SCARD` returns `2` because Set does not store a second duplicate of `student:7`.
- `ZREVRANGE ... WITHSCORES` returns `student:7` before `student:8` since score `95` is greater than `87`.
- `XADD` generates a record ID; `XRANGE` reads back records in the Stream.
- `TTL` counts down toward `0`, after which the key disappears. `TTL = -2` means the key does not exist; `TTL = -1` means the key exists with no expiration.

Lines beginning with `#` are explanatory comments; **do not enter those comment lines into Redis CLI**. If running individual commands from the shell via `docker exec redis-lab redis-cli ...`, omit comment lines and note that special characters like `*` may be interpreted differently by the shell.

### 4.3. Inspecting and Cleaning Up Practice Data

Redis is a flat key store; the `:` in `lab:course:42:title` is only a **naming convention**, not a directory. To find keys by prefix without blocking the whole dataset using `KEYS *` in large environments, use:

```text
SCAN 0 MATCH lab:* COUNT 20
EXISTS lab:course:42:views
DEL lab:course:42:views
EXISTS lab:course:42:views
```

`SCAN` returns a cursor and a batch of keys; you must keep calling with the returned cursor until the cursor returns to `0` to iterate completely. `COUNT` is merely a hint for batch size, not a guarantee of exactly 20 keys. When cleaning up the lab, delete only keys you created; avoid running `FLUSHALL` on any shared Redis instance.

## 5. Next Lab: Cache Lifecycle

Assume a learning platform returns details for course ID 42. The database holds course title and tuition fee; Redis holds only a copy for fast reads:

```mermaid
flowchart LR
    C[Client] --> A[Java API]
    A -->|GET cache:course:42| R[(Redis)]
    R -->|Cache hit| A
    A -->|Cache miss: query| D[(Database)]
    D -->|Source value| A
    A -->|SET with TTL| R
```

The **cache-aside** pattern in pseudocode:

```text
getCourse(42):
    cached = redis.GET("cache:course:42")
    if cached exists:
        return deserialize(cached)

    course = database.findById(42)
    if course exists:
        redis.SET("cache:course:42", serialize(course), EX=300)
    return course

updateCourse(42, newData):
    database.update(42, newData)
    redis.DEL("cache:course:42")
```

Verify four scenarios yourself: the first call is a **cache miss**, the second call is a **cache hit**, after TTL expires it reloads, and after updating source data the old cache entry must be invalidated. Pseudocode helps explain the flow but does not solve every concurrency edge case: multiple requests may simultaneously reload an expired key (*cache stampede*), or a stale request might populate cache right after another request deleted it. In production, you need timeouts, failure handling when Redis errors, and consistency controls matching business requirements.

## 6. Introductory Connection to Redis from Java

Once comfortable with the CLI, move an operation into Java. The example below uses **Jedis**, a Java Redis client. First add the `redis.clients:jedis` dependency at a version compatible with your Java and build setup. This example requires the lab Redis running at `127.0.0.1:6379`:

```java
import redis.clients.jedis.JedisPooled;

public class RedisFirstClient {
    public static void main(String[] args) {
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            System.out.println(redis.ping()); // PONG

            String key = "lab:java:article:42:views";
            long count = redis.incr(key);
            System.out.println("Views: " + count);
        }
    }
}
```

In a one-off program, `try-with-resources` closes client resources cleanly afterward. In a Java service handling many requests, use a client/pool configured and managed across the application lifecycle, with timeouts, connection limits, and standardized serialization. If using Spring Boot, `Spring Data Redis` with `StringRedisTemplate` is one option; if preferring direct clients, consider Jedis or Lettuce.

Extension exercise: add a `getCourse` method using cache-aside, mock the database with a Java `Map`, and then replace it with a real database query if an environment is available. Test when Redis stops temporarily: how should the API respond when only the cache fails while the primary data source remains reachable?

## 7. Persistence Practice: What Happens After a Restart?

Redis can use **RDB** snapshots, **AOF** operation logs, both combined, or no persistence depending on configuration. To observe AOF in the lab, first exit Redis CLI, then run in your **host machine terminal**:

```bash
docker stop redis-lab
docker volume create redis-lab-data
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 -v redis-lab-data:/data redis:7.4 redis-server --appendonly yes
docker exec redis-lab redis-cli SET lab:durable:message keep-me
docker exec redis-lab redis-cli GET lab:durable:message
docker stop redis-lab
docker run --name redis-lab --rm -d -p 127.0.0.1:6379:6379 -v redis-lab-data:/data redis:7.4 redis-server --appendonly yes
docker exec redis-lab redis-cli GET lab:durable:message
```

The final read is expected to return `keep-me`: Redis wrote AOF data into a path inside the **Docker named volume**, and the new container reused that volume. Using a volume matters because a container's ephemeral filesystem is discarded when the container is removed. When finished testing, you can run `docker stop redis-lab`; if you also want to delete lab data, run `docker volume rm redis-lab-data` only when it is no longer needed.

A **clean restart** test does not prove zero data loss during a sudden power outage. Actual safety also depends on `appendfsync` policy, filesystem behavior, replication, write acknowledgments, and backup/recovery strategies. Likewise, replicas can lag behind the primary; Sentinel handles monitoring/failover while Redis Cluster partitions keys via hash slots. These topics should be practiced in depth after mastering commands and TTL.

## 8. Checking and Troubleshooting the Lab Environment

| Symptom | Check First | Next Step |
| --- | --- | --- |
| `docker` not running | `docker --version`, Docker Desktop/Engine status | Start Docker Engine or install Docker for your OS |
| Cannot create container because port 6379 is in use | Existing running container; another app occupying the host port | Stop the old lab Redis session or map a different host port such as `127.0.0.1:6380:6379` |
| `Connection refused` from Java or CLI | `docker ps`, `docker exec redis-lab redis-cli PING` | Verify Redis is running and host/port match |
| Command returns `WRONGTYPE` | `TYPE key-name` | Use a command matching the existing key's type or fix the key name |
| `GET` returns nil or `TTL` returns -2 | `EXISTS`, `TTL`, deletion/expiration flow | Distinguish valid cache miss from application bug |
| Data gone after recreating container | AOF/RDB config and `/data` volume mount | Verify persistence is enabled and the volume is reused |
| Application responds slowly | `INFO memory`, `INFO stats`, `SLOWLOG GET 10` | Check memory, evictions, slow commands, hot keys, and network before concluding |

`INFO` and `SLOWLOG` commands can be executed via `docker exec redis-lab redis-cli INFO memory` or inside the CLI. `SLOWLOG` records commands exceeding the configured threshold and does not measure full network transit time. When benchmarking, inspect p95/p99 latency, throughput, cache-hit ratio, and cache-miss impact rather than judging a system by a single "requests/second" number.

## 9. Capstone Exercise: Designing Redis for an Online Learning Platform

To tie topics together into a reviewable exercise, design a course-management service with these requirements:

| Business Need | Suggested Redis Structure | Evidence to Collect |
| --- | --- | --- |
| Fetch frequently viewed course info | String with serialized data and TTL | Logs of two requests showing cache miss followed by cache hit |
| Count course views | Integer String, `INCR` | Send multiple requests; counter increments accurately |
| Check whether learner joined a course | Set, `SADD`, `SISMEMBER` | Duplicate additions do not increase cardinality |
| Learner score leaderboard | Sorted Set, `ZADD`, `ZREVRANGE` | Score updates change rankings |
| Log of course-start events | Stream, `XADD`, `XRANGE` | Read back event IDs and payloads |
| Guarantee official profiles, enrollments, and scores | Database with appropriate transactions and constraints | Explain which data is authoritative and which is regenerable |

Key naming conventions, such as `lab:course:42:views` and `lab:course:42:ranking`, should clearly indicate purpose and scope. Document which keys require TTL, which keys may grow very large, whether multiple clients write concurrently, and what happens if Redis loses connection. If using Streams as a job queue, add acknowledgments, retries, and idempotency when studying the event-processing sections.

### Self-Assessment Before Moving to the Next Chapter

Try answering without looking at the notes:

1. When is a String containing JSON sufficient, and when should you use Hash, Set, or Sorted Set?
2. Why is `SET` with TTL suited for caching, yet TTL cannot replace backups?
3. Can data be lost even after a Redis primary returns a successful response if a replica has not yet received the write?
4. `INCR` is atomic; is the sequence `INCR` followed by `EXPIRE` automatically atomic?
5. How is `SCAN` used to iterate keys, and why shouldn't you rely on `KEYS *` on large keysets?
6. How should a Java application behave when Redis is solely a cache and becomes temporarily unreachable?

If any question remains unclear, return and practice the corresponding command group. Once you have completed the exercises, you have a solid foundation to dive deeper into key and data-structure design, TTL/caching, transactions and concurrency, persistence, replication/clustering, Java clients, and performance diagnostics in subsequent lessons of the module.
