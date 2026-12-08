# Seeding Sample Data and Resetting the Redis Practice Environment

When learning Redis, a small yet structured dataset helps test commands, compare data types, and observe TTL, memory, persistence, or Java client behavior. However, leftover data from previous exercises easily skews results: counters have already been incremented, Sets contain old members, Streams have more entries than expected, or cached keys have expired. Therefore, **seeding** and **resetting** the environment must be clearly scoped, repeatable, and verifiable operations.

This lesson belongs to the **Installation and Configuration** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The sample dataset walks through Strings, Hashes, Lists, Sets, Sorted Sets, Streams, and TTL; this structure also prepares for upcoming lessons on caching, transactions, replication, clustering, Java clients, and performance diagnostics. All examples use a dedicated Redis instance for the lab. Never run whole-database wipe commands on a Redis instance serving an application.

## 1. Defining Goals and Reset Levels

In this guide, a **fixture** is a set of keys with known values that can be reloaded to reproduce a scenario. For example, if a leaderboard contains only two learners with scores 95 and 80, the learner immediately knows which entry a ranking command should return at the top.

There are three reset levels:

| Level | Operation | Affected Data | When to Use |
| --- | --- | --- | --- |
| **Reset fixture** | Delete only the exact keys in the sample dataset, then reload | Only the keys listed in the fixture | Repeating exercises without losing other data |
| **Reset namespace** | Identify and delete keys sharing a prefix, then reload | Every key under that prefix | When exercises generate extra keys; scope must be verified carefully |
| **Recreate dedicated Redis lab** | Stop a `--rm` container and create a fresh one without attaching a data volume | State of that lab container | When wanting a completely clean start to verify from scratch |

A Redis key is identified by its full key name, such as `lab:seed:v1:course:42`. The `:` character is merely a naming convention; Redis does not create folders or grant permissions by prefix. We use `lab:seed:v1:` to separate the fixture from other applications' keys.

**Expected output:** after running the seed commands, learners can check the type, value, and element count of each key; after resetting and reloading, verification values are repeatable. Auto-generated Stream IDs will differ between loads because they encode creation sequence/timestamp info.

## 2. Creating an Isolated Redis Instance for the Lab

You need Docker Engine/Docker Desktop running and permission to pull the Redis image. The example picks `redis:7.4` to keep lab commands consistent; in real projects, use a version supported by your system and pin the image appropriately.

Run the following commands in the **host machine's terminal** (PowerShell or Bash):

```bash
docker pull redis:7.4
docker run --name redis-seed-lab --rm -d -p 127.0.0.1:6389:6379 redis:7.4
docker exec redis-seed-lab redis-cli PING
```

`PING` returns `PONG` once the server is ready. Host port **6389** maps to container port **6379**, and publishing is restricted to `127.0.0.1` on the host. This lab Redis uses no sample username/password, so it is strictly for local practice and must never be exposed to public networks.

Enter the interactive Redis CLI:

```bash
docker exec -it redis-seed-lab redis-cli
```

All code blocks labeled `redis` in the following sections are entered **inside this `redis-cli` session**. Do not prepend `docker exec` to each command. When finished, type `exit` to return to the host terminal.

> If the name `redis-seed-lab` already exists, verify whether it is your lab container before stopping or deleting it. Never automatically delete a container just because of a name collision.

### Verifying Connection to the Right Server

```redis
PING
INFO server
DBSIZE
```

`DBSIZE` reports the number of keys in the currently selected database, **not only the fixture's keys**. On a newly created container with no data yet, it is typically 0. Do not rely on this result to assume a shared Redis instance is empty. If connecting from the host with a pre-installed `redis-cli`, the port is `6389`; `redis-cli` run **inside the container** uses the internal port `6379`.

## 3. Designing a Verifiable Sample Dataset

Suppose an online learning platform has one Redis course, two learners, three recent lessons, a leaderboard, and an event stream. All keys use the `lab:seed:v1:` prefix:

| Key | Type | Role | Expected Primary Value |
| --- | --- | --- | --- |
| `lab:seed:v1:course:42:title` | String | Course title | `Redis Basics` |
| `lab:seed:v1:course:42:details` | Hash | Course attributes | `price_vnd=390000` |
| `lab:seed:v1:learner:7` | Hash | First learner profile | `name=An` |
| `lab:seed:v1:learner:8` | Hash | Second learner profile | `name=Binh` |
| `lab:seed:v1:course:42:learners` | Set | Enrolled learners | 2 unique members |
| `lab:seed:v1:course:42:recent-lessons` | List | Ordered list of lessons | 3 elements |
| `lab:seed:v1:course:42:leaderboard` | Sorted Set | Ranking by score | `learner:7` has score 95 |
| `lab:seed:v1:course:42:events` | Stream | Two learning events | 2 entries |
| `lab:seed:v1:course:42:views` | Integer String | View counter | `12` |
| `lab:seed:v1:cache:course:42` | String with TTL | Cached JSON payload | Initial TTL 300 seconds |

These values are **dummy data** and do not represent real users or orders. Using stable IDs makes verification commands predictable; only Stream IDs and TTL values change over time.

## 4. Seeding the Fixture via `redis-cli`

### Step 1 — Delete the Exact Keys Belonging to the Fixture

Before seeding, clear previous values of the **10 listed keys** so counts do not grow or Stream entries accumulate across runs:

```redis
UNLINK lab:seed:v1:course:42:title lab:seed:v1:course:42:details lab:seed:v1:learner:7 lab:seed:v1:learner:8 lab:seed:v1:course:42:learners lab:seed:v1:course:42:recent-lessons lab:seed:v1:course:42:leaderboard lab:seed:v1:course:42:events lab:seed:v1:course:42:views lab:seed:v1:cache:course:42
```

`UNLINK` removes keys from the keyspace and reclaims most memory asynchronously; `DEL` also deletes keys but can take longer when freeing large structures. The return value is the **number of keys actually removed**, which does not have to be 10 on the first load or if the cache key has expired. After the command, the listed keys are no longer accessible.

Deleting beforehand is intentional: `SADD` avoids duplicate members, yet `RPUSH` keeps appending elements to a List, and `XADD` always appends new entries. Without deleting the Stream before a second seed, `XLEN` will exceed expectations.

### Step 2 — Create Strings and Hashes

```redis
SET lab:seed:v1:course:42:title "Redis Basics"
HSET lab:seed:v1:course:42:details title "Redis Basics" level "beginner" price_vnd "390000"
HSET lab:seed:v1:learner:7 name "An" level "beginner"
HSET lab:seed:v1:learner:8 name "Binh" level "intermediate"
SET lab:seed:v1:course:42:views 12
```

`HSET` stores a set of field–value pairs under one Hash key. The value `390000` is stored as a string; if exact monetary math and business transactions are needed, primary data-store design belongs to your database and application—you cannot assume Redis alone guarantees every financial invariant.

### Step 3 — Create Set, List, and Sorted Set

```redis
SADD lab:seed:v1:course:42:learners learner:7 learner:8 learner:7
RPUSH lab:seed:v1:course:42:recent-lessons lesson:01 lesson:02 lesson:03
ZADD lab:seed:v1:course:42:leaderboard 95 learner:7 80 learner:8
```

- `SADD` will not store `learner:7` twice; the Set has **2 elements**.
- `RPUSH` appends items in order to the tail of the List; `LRANGE 0 -1` returns `lesson:01`, `lesson:02`, `lesson:03` in that order.
- `ZADD` assigns scores to each member; `ZREVRANGE` retrieves members in **descending** score order.

### Step 4 — Append Two Entries to the Stream

```redis
XADD lab:seed:v1:course:42:events * event enrolled learner_id 7 course_id 42
XADD lab:seed:v1:course:42:events * event lesson_completed learner_id 7 lesson_id 01
```

The `*` token tells Redis to auto-generate entry IDs. On each reload, IDs may differ; when verifying, compare **entry count, order, and fields**, rather than hardcoding an ID match. Streams allow replaying retained history, unlike Pub/Sub which does not retain messages for offline subscribers.

### Step 5 — Seed a Cached Key with TTL

```redis
SET lab:seed:v1:cache:course:42 "{\"id\":42,\"title\":\"Redis Basics\"}" EX 300
TTL lab:seed:v1:cache:course:42
```

`EX 300` sets a 300-second expiration. Redis stores the JSON string as a **String**, not automatically converting it into a Hash. Because the key is counting down toward expiration, `TTL` normally returns a positive integer less than or equal to 300. Once expired, the key becomes nonexistent for reads and `TTL` returns `-2`. If a key exists with no expiration attached, `TTL` returns `-1`.

**Fixture state after seeding:** 9 keys without TTL and one cache key with TTL. If a learner checks more than 5 minutes later, the cache key disappearing is normal behavior, not a seeding bug.

## 5. Verifying Sample Data Before Exercises

Still inside Redis CLI, execute the read commands below:

```redis
GET lab:seed:v1:course:42:title
TYPE lab:seed:v1:course:42:details
HGET lab:seed:v1:course:42:details price_vnd
HGET lab:seed:v1:learner:7 name
SCARD lab:seed:v1:course:42:learners
SISMEMBER lab:seed:v1:course:42:learners learner:7
LLEN lab:seed:v1:course:42:recent-lessons
LRANGE lab:seed:v1:course:42:recent-lessons 0 -1
ZCARD lab:seed:v1:course:42:leaderboard
ZREVRANGE lab:seed:v1:course:42:leaderboard 0 -1 WITHSCORES
XLEN lab:seed:v1:course:42:events
XRANGE lab:seed:v1:course:42:events - + COUNT 10
GET lab:seed:v1:course:42:views
TYPE lab:seed:v1:cache:course:42
TTL lab:seed:v1:cache:course:42
```

| Check | Expected Output Right After Seeding | Interpretation |
| --- | --- | --- |
| `GET ...:title` | `Redis Basics` | String written correctly |
| `TYPE ...:details` | `hash` | Data type is Hash, not JSON String |
| `HGET ... price_vnd` | `390000` | Direct access to one field |
| `HGET ...learner:7 name` | `An` | Learner profile |
| `SCARD ...:learners` | `2` | Duplicate member in Set not stored twice |
| `SISMEMBER ... learner:7` | `1` | Learner belongs to the Set |
| `LLEN ...:recent-lessons` | `3` | List has three elements |
| `LRANGE ... 0 -1` | `lesson:01` → `lesson:03` | List in insertion order |
| `ZCARD ...:leaderboard` | `2` | Two learners on leaderboard |
| `ZREVRANGE ... WITHSCORES` | `learner:7` / 95 before `learner:8` / 80 | Sorted descending by score |
| `XLEN ...:events` | `2` | Two events in Stream |
| `GET ...:views` | `12` | Counter starts at a known value |
| `TYPE ...:cache:course:42` | `string`, or `none` if expired | JSON stored as a String |
| `TTL ...:cache:course:42` | Initially 0–300; after expiration `-2` | TTL changes over time |

Redis does not guarantee the element order returned by `SMEMBERS`; similarly, when reading a full Hash with `HGETALL`, do not rely on field display order. Tests should compare **sets of members or field–value maps** rather than unguaranteed iteration order.

To view keys belonging to the fixture, from the **host terminal** you can run:

```bash
docker exec redis-seed-lab redis-cli --scan --pattern "lab:seed:v1:*"
```

`--scan` iterates incrementally using `SCAN`; output order is unspecified. If keys are deleted or created during iteration, results also depend on concurrent mutations. In interactive CLI, `SCAN 0 MATCH lab:seed:v1:* COUNT 50` returns only **one batch** and the next cursor; if the cursor is non-zero, keep iterating to scan everything. Avoid `KEYS *` on Redis instances with many keys because scanning the whole keyspace in one command can stall the server.

## 6. Mutating Data and Resetting the Fixture

First, run three small mutations to create divergence from the initial dataset:

```redis
INCR lab:seed:v1:course:42:views
SADD lab:seed:v1:course:42:learners learner:9
XADD lab:seed:v1:course:42:events * event reviewed learner_id 8 course_id 42
GET lab:seed:v1:course:42:views
SCARD lab:seed:v1:course:42:learners
XLEN lab:seed:v1:course:42:events
```

The last three numbers are expected to be **13**, **3**, and **3** respectively if the initial fixture was not modified otherwise. When you need to start a fresh exercise:

1. Re-run `UNLINK` with the **exact 10 keys** from step 1 of section 4.
2. Re-run the data-creation commands in steps 2–5 of section 4.
3. Re-run the checks in section 5; `views` returns to 12, `SCARD` returns to 2, and `XLEN` returns to 2.

Because the reset command names only known keys, it does not delete other keys that learners or another application might create in the same Redis. This approach is easier to review and safer than wiping a shared database.

### When Exercises Create New Keys in the Namespace

Some exercises on Java, caching, and concurrency may create extra keys such as `lab:seed:v1:lock:*` or `lab:seed:v1:request:*`. In that case, `UNLINK` on the 10-key list does not remove those new keys. How to handle it:

- **On a dedicated lab Redis:** recreate the container per section 7 to wipe all lab state.
- **On a shared Redis:** delete only additional keys with confirmed ownership and purpose; list them via `SCAN` or `redis-cli --scan --pattern "lab:seed:v1:*"`, inspect the list first, then run `UNLINK` on **specific key names**.

Do not treat key prefixes as a security boundary: multiple applications can accidentally use the same prefix. If you are not certain a namespace is exclusively yours, do not bulk-delete by pattern. Likewise, never run `FLUSHALL` or `FLUSHDB` to "quickly clean" a shared Redis: `FLUSHDB` deletes all keys in the current database; `FLUSHALL` deletes keys across every database on that instance. Selecting another logical database with `SELECT` also does not replace deployment isolation and is not an option on Redis Cluster (Cluster only supports database 0).

## 7. Completely Resetting the Lab Redis Container

When you need a clean slate—for instance, to compare state before/after restart—**recreating the dedicated Redis container** is the easiest method to verify. The lab in section 2 uses `--rm` and **mounts no user-managed data volume**.

First type `exit` to leave Redis CLI. Then, in the host terminal:

```bash
docker stop redis-seed-lab
docker run --name redis-seed-lab --rm -d -p 127.0.0.1:6389:6379 redis:7.4
docker exec redis-seed-lab redis-cli PING
docker exec redis-seed-lab redis-cli GET lab:seed:v1:course:42:title
docker exec redis-seed-lab redis-cli DBSIZE
```

When the old container stops, Docker removes it because of `--rm`; the new container starts with a clean data environment if no shared volume/bind mount exists. Consequently, `GET ...:title` returns nil and `DBSIZE` is normally 0. Next, enter `docker exec -it redis-seed-lab redis-cli` to reload the fixture per section 4.

**Distinguish restart vs. recreate:** `docker restart redis-seed-lab` restarts the **same container**, which may reuse persisted data remaining in the container's filesystem/volume if configured. The `docker stop` followed by `docker run` above creates a new container and does not reuse storage from the old lab session. If an environment is configured with a Docker named volume, bind mount, or persistent storage, recreating the container **does not automatically delete data inside that volume**.

### When Practicing with Volumes and Persistence

When moving to AOF/RDB labs with a volume mounted at `/data`, data should survive container recreations to test recovery. To truly reset, clear data inside the **precisely identified lab volume**, after ensuring no other workload uses it. Never delete a volume merely to make an error disappear: you may lose evidence needed to diagnose persistence or keys still needed for testing.

Having RDB snapshots or AOF enabled does not change reset rules: **you must identify the exact mounted data source**. This lab uses a container without a reusable volume specifically to separate data seeding from persistence exercises later in the module.

## 8. Integrating Seeding with Java Applications and Tests

When moving from CLI to Jedis, Lettuce, or Spring Data Redis, keep the same key naming conventions and test data. For example, a Java app can read `lab:seed:v1:course:42:details` via Hash APIs, check `SCARD`, or run `INCR` on `...:views`.

An integration test workflow can follow this order:

```mermaid
flowchart TD
    A[Create dedicated Redis lab] --> B[Delete exact fixture keys]
    B --> C[Seed String/Hash/Set/List/ZSet/Stream and TTL]
    C --> D[Verify values and element counts]
    D --> E[Run Java app and test suite]
    E --> F[Read back keys, record differences]
    F --> B
```

To reduce *flaky tests*:

- Each test should know its **initial input state** and which keys it is allowed to mutate. If tests run in parallel, use per-test namespaces or isolated Redis instances/containers so two tests do not wipe each other's fixtures.
- Do not assert exact IDs generated by `XADD *` or expect `TTL` to equal exactly 300 after an indeterminate delay.
- Check `TYPE` before issuing commands for a different data type. Accessing a String key with `HGET` causes Redis to return a `WRONGTYPE` error.
- If a test exercises cache-aside, data written to Redis may expire. Re-initialize the fixture before each test group that depends on cached entries.
- Never allow tests to pass only when stale Redis data happens to remain. A good test suite must pass against a freshly spun-up lab.

When needing to seed tens of thousands of records, avoid sending an uncontrolled giant block of `XADD`/`HSET` commands or using `KEYS *` to clean up. Redis clients support **pipelining** to cut network round-trips; you can seed in bounded batches and verify counts. `redis-cli --pipe` mode expects Redis protocol format for bulk import; do not assume it parses arbitrary text files containing interactive CLI lines. For this introductory lab, the small number of commands is best loaded manually so results are easy to observe.

## 9. Troubleshooting Common Seeding and Reset Errors

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| `docker run` says container name already exists | Name `redis-seed-lab` already in use | Check `docker ps -a`; stop only the lab container once confirmed |
| Host port `6389` already in use | Another service is listening | Pick another host port; do not stop unrelated services |
| `PING` reports connection failure | Container not running or Redis not ready yet | Check `docker ps`, `docker logs redis-seed-lab`, and retry once ready |
| `WRONGTYPE` | Key already exists with another type | Check `TYPE <key-name>` and reset that key before seeding |
| `XLEN` greater than 2 | Re-ran `XADD` without deleting old Stream | `UNLINK` the fixture's Stream key and re-add two events |
| `SCARD` greater than 2 | An exercise added a third member | Reset fixture or remove only the member added by the test |
| `TTL` returns `-2` | Cache key expired or was deleted | Re-seed cache; confirm `EX 300` was applied |
| `TTL` returns `-1` | Key exists without a TTL | Check `SET ... EX 300`; set `EXPIRE` again if appropriate |
| `GET` returns nil after recreating container | Lab using `--rm` was completely reset | Reload fixture; expected behavior when no volume is mounted |
| Write commands return `READONLY` or `OOM` | Connected to a replica, or hit memory policy | Check `INFO replication`, `INFO memory`, and configuration before retrying |
| Some keys missing from a single `SCAN` pass | Did not finish iterating cursor or data mutated concurrently | Iterate until cursor returns to 0; avoid checking during continuous writes |

`NOAUTH` or `NOPERM` errors in ACL-enabled environments mean the client is unauthenticated or lacks permission to run the command. Never disable authentication or grant broad admin privileges to an app just to run fixtures; seeding should run in an appropriate environment with properly scoped credentials.

## 10. Self-Check Exercises

1. **Repeatability check:** load the fixture, verify `SCARD=2`, `XLEN=2`, `views=12`; perform one increment and add one event; reset and reload. Explain why counters return to initial values while Stream IDs can differ.
2. **TTL check:** load cache with `EX 300`, inspect `TTL`, then run `EXPIRE lab:seed:v1:cache:course:42 5` to shorten expiration for testing. Wait for expiration and inspect `GET` and `TTL`. Explain the difference between `-1` and `-2`.
3. **Deletion scope check:** create an extra key `lab:other:keep-me` and a key `lab:seed:v1:temporary`. After running `UNLINK` on the exact 10 fixture keys, which keys remain? What must you do to reset the entire namespace safely?
4. **Environment check:** compare `docker restart redis-seed-lab` against stopping and creating a new container. What data might reappear if persistence and volume configurations differ?
5. **Java client prep:** write a test that reads the course Hash and leaderboard Sorted Set, then run the test a second time. How do you ensure the test does not depend on state left behind by the previous run?

**Remember:** A reliable Redis practice environment starts with an **isolated Redis**, a fixture with **explicit prefixes and expected values**, **repeatable** load commands, post-seed verification, and scoped reset procedures. When deleting data, prefer exact fixture keys or recreating the lab container; protect databases, volumes, and Redis instances outside the lesson. Organizing work this way keeps upcoming lessons on TTL, caching, Streams, Java clients, persistence, and troubleshooting reproducible.
