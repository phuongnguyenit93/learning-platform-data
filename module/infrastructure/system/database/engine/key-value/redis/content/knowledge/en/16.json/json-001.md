# Checking JSON Capabilities by Redis Version and Distribution

## 1. Why You Cannot Just Ask “Does Redis Support JSON?”

Redis stores many data structures such as String, Hash, List, Set, Sorted Set, and Streams. A Java application can store JSON text in a **Redis String** using `SET` on almost any common Redis server. However, **storing a JSON string** is completely different from being able to use specialized commands like `JSON.SET`, `JSON.GET`, and `JSON.NUMINCRBY` to access and update a field inside a JSON document.

Redis has different distributions and configurations:

- A Redis server that provides only the core data commands.
- An older Redis server with **RedisJSON** loaded as a module.
- Distributions such as **Redis Stack** that bundle multiple data capabilities, including JSON.
- Modern Redis releases, including Redis 8 packages, that have built-in JSON capabilities, though packaging and deployment still need to be verified against the **running instance**.
- Managed Redis services, Redis Enterprise, or endpoints behind a proxy may differ in enabled commands, ACL permissions, and how features are provided.

Therefore, **a Redis version number is not sufficient proof that a specific endpoint supports JSON commands**. The right way to verify is to identify the connected server, inspect commands, try a non-destructive operation in an authorized environment, and then cross-check access permissions and client compatibility.

This lesson belongs to the **JSON** chapter of the Redis module. The content connects to key design, Hash vs. String, Redis Cluster, TTL, serialization, Java clients, operations, and troubleshooting.

After this lesson, you will be able to:

1. Distinguish **JSON text in a String** from a **RedisJSON document**.
2. Understand the roles of server version, distribution package, module/built-in feature, endpoint, and ACL permissions.
3. Check RedisJSON using `INFO server`, `COMMAND INFO`, `MODULE LIST`, and controlled `JSON.GET`/`JSON.SET` operations.
4. Recognize `unknown command`, `NOPERM`, `WRONGTYPE`, path errors, JSON errors, and connection errors.
5. Choose fallback options using String JSON or Hash when RedisJSON commands are unavailable.
6. Design JSON capability checks at Java application startup and in CI/deployment.
7. Build a checklist for configuration, safety, performance, and re-verification after upgrades/failover.

## 2. Two JSON Concepts That Are Very Easy to Confuse

### 2.1. JSON as Text in a Redis String

Any common Redis server with `SET`/`GET` commands can hold a byte sequence that is JSON:

~~~redis
SET app:lab:json:text '{"userId":"u42","name":"Lan","points":10}'
GET app:lab:json:text
TYPE app:lab:json:text
~~~

The result of `TYPE` is `string`. Core Redis does not parse this JSON to know it has a `points` or `name` field; Redis simply stores and returns the byte string.

To increment `points` in the model above, the application typically must:

1. `GET` the entire JSON text.
2. Parse it into an object in Java.
3. Modify the field and serialize it back to JSON.
4. `SET` the entire new value, along with managing TTL and contention between writers.

If multiple clients read–modify–write concurrently, a **lost update** can occur. An atomic `SET` command does not turn the entire `GET → process → SET` sequence into a transaction.

### 2.2. RedisJSON: A Specialized Data Type and Command Set

RedisJSON allows storing a JSON document as a structure that can be manipulated by path:

~~~redis
JSON.SET app:lab:json:doc $ '{"userId":"u42","name":"Lan","points":10}'
JSON.GET app:lab:json:doc $
JSON.GET app:lab:json:doc $.points
JSON.NUMINCRBY app:lab:json:doc $.points 5
JSON.GET app:lab:json:doc $.points
~~~

The `JSON.*` commands only run when **the server actually provides JSON capabilities** and **the connected user has execution permissions**. You cannot install a Java library that has a `jsonSet()` method and expect a Redis server without RedisJSON to automatically understand the command.

Fundamental differences:

| Aspect to distinguish | JSON text in String | RedisJSON document |
|---|---|---|
| Write command | `SET` | `JSON.SET` |
| Read command | `GET` | `JSON.GET` |
| Does the Redis server need special JSON capability? | No | Yes |
| Does the server understand field/object structure? | No | Yes, via JSON commands |
| Modifying a single JSON path | Application reads/modifies/rewrites | `JSON.SET` by path, if the command is supported |
| Incrementing a numeric JSON field | Application processes and uses CAS when needed | `JSON.NUMINCRBY` by path |
| Redis data type at the key | Regular String | Data type managed by the JSON feature |
| Built-in search index by field? | No | Not automatic; requires a separate indexing/query engine when appropriate |
| Standard TTL | Per key | Per key |
| Version/distribution dependency | Only needs core commands | Must verify JSON capability on the server |

**Do not confuse an application-side JSON library with server-side RedisJSON.** Jackson, Gson, or any JSON serializer only converts Java objects into text/bytes. It does not add `JSON.GET` commands to Redis.

## 3. Verification Matrix by Version and Distribution

The `redis_version` number indicates the core version of the Redis server, but **it does not fully describe which additional capabilities are enabled**. The table below is a verification guide, not a substitute for testing against the actual endpoint.

| Environment | Preliminary understanding | Mandatory verification |
|---|---|---|
| Redis OSS 6.x/7.x core, no JSON module loaded | Can store JSON text in String; `JSON.*` is not available by default | `COMMAND INFO JSON.GET`; `MODULE LIST` if permitted |
| Redis 6.x/7.x with RedisJSON loaded | Can use `JSON.*`, depending on module/version/ACL | Confirm the module is loaded and JSON commands actually execute |
| Redis Stack | Distribution designed to provide data capabilities such as JSON and search | Ensure the application connects to the Stack server, not another core Redis |
| Redis 8 and modern packages with built-in JSON | May have JSON capabilities built into the distribution, not necessarily identical to the earlier module-loading model | Check `COMMAND INFO` and JSON commands on the instance; do not infer from the version label |
| Redis Enterprise / Redis Cloud / managed Redis | Depends on service, feature plan, database/endpoint configuration, and access permissions | Check service documentation, actual endpoint, ACLs, and supported commands |
| Redis-compatible server / proxy / serverless | May implement only part of the protocol or a subset of commands | Test by **specific capabilities**, do not rely on the “Redis compatible” label |
| Local Docker/WSL or CI | Easy to use the wrong image/tag/server when running multiple instances | Check container, port, and `INFO server` on the exact connection |

Notes:

- **Redis Stack**, **RedisJSON**, and **Redis server core** are not three synonyms.
- In older packaging models, RedisJSON may appear in `MODULE LIST` under its own module name.
- In distributions where JSON functionality is integrated differently from traditional module loading, `MODULE LIST` is not necessarily the sole decisive evidence.
- A provider may support JSON on database type A but not on endpoint B, even if both share the same Redis core version number.
- A client package having JSON methods does not prove the corresponding server has those commands.
- Upgrading the server or switching managed services can change the command set, search capabilities, permissions, and compatibility, so **re-verification after deploy** is required.

**Practical rule:** only declare that a system “has RedisJSON capability” once the actual version, endpoint, command set, permissions, and sample operations have been verified within the appropriate scope.

## 4. Four Layers to Verify Before Using JSON

~~~mermaid
flowchart TD
    A["Java application needs JSON.GET"] --> B{"Connected to the right Redis endpoint?"}
    B -- "No" --> C["Verify host, port, TLS, auth, DB/cluster"]
    B -- "Yes" --> D{"Does the server have JSON.GET?"}
    D -- "No" --> E["Check distribution / JSON capability"]
    D -- "Yes" --> F{"Does ACL allow JSON.GET?"}
    F -- "No" --> G["Fix permissions following least privilege"]
    F -- "Yes" --> H{"Is key type right and path valid?"}
    H -- "No" --> I["Check schema, key type, JSONPath"]
    H -- "Yes" --> J["Test operation and measure latency/TTL"]
~~~

Four main layers:

1. **Connecting to the right instance:** a machine may run multiple Redis instances with different ports and images.
2. **Server capability:** whether `JSON.GET`, `JSON.SET`, and required commands are registered.
3. **Access permissions:** whether the current user's ACL allows the commands or target keys.
4. **Data manipulation capability:** correct key type, valid path, valid JSON structure, and correct application logic.

A command appearing in the command table that the application still cannot call may be an ACL issue. Conversely, a user having permission to run `GET` does not mean they have permission to run `JSON.GET`.

### 4.1. Why Checking `redis-server --version` Alone Is Not Enough

`redis-server --version` (if run on a local machine) reports the version of **the binary executed by that command**, not necessarily the version of the process the application is connecting to. If the application points to Redis on a different Docker port, Redis Cloud, or a proxy, that information may be irrelevant.

A more reliable approach is to check **from the same endpoint and the same type of credentials** that the application uses before inferring JSON capabilities.

## 5. Safe Verification Procedure Using redis-cli

### 5.1. Connecting to the Right Server

Example for a loopback Redis lab environment:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

Inside the interactive `redis-cli` session, run the subsequent commands. If the server requires ACL/TLS, use the corresponding connection settings. For password-protected accounts, you can use `--user app-user --askpass` to avoid placing the password directly on the command line:

~~~bash
redis-cli -h redis.example.internal -p 6380 --tls --user app-user --askpass
~~~

The address above is **only a structural example**, not a real endpoint to use. In production, you must configure CA certificate verification, hostname checks, and TLS policy according to your infrastructure; do not disable TLS verification just to make a demo run.

Do not paste passwords or connection URLs containing credentials into documentation, logs, or tickets.

### 5.2. Step 1 — Verify the Current Server

~~~redis
PING
INFO server
ACL WHOAMI
~~~

`PING` confirms the server can process a simple command; it **does not test JSON**. In the `INFO server` output, look at fields such as:

~~~text
redis_version:<actual value>
redis_mode:<standalone|cluster|sentinel or corresponding mode>
~~~

Those two lines are **illustrative placeholders**, not predicted output for your environment. With managed services or restricted ACLs, `INFO`/`ACL WHOAMI` might not be permitted. Do not request admin privileges just to find out the server version if the problem can be solved by checking commands with the application account.

You also need to confirm that requests reach the intended database/tenant/node and that no proxy is forwarding to a different server. On Redis Cluster, use a cluster-aware client and pay attention to key routing.

### 5.3. Step 2 — Check Whether JSON Commands Are Registered

~~~redis
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
COMMAND INFO JSON.NUMINCRBY
~~~

If `JSON.GET` is registered, `COMMAND INFO JSON.GET` typically returns command metadata (with a structure that depends on the Redis version). If not present, Redis usually returns a corresponding **nil/null** element.

**Interpret with care:**

- Command registered ≠ the connected account has permission to use the command.
- `COMMAND INFO` may be restricted by ACL/proxy; a `NOPERM` error on the probe command is **not enough** to conclude JSON is absent.
- Older Redis versions may differ in metadata and command catalog; therefore, an actual check with `JSON.GET` remains important.
- Having `JSON.GET` does not automatically prove **every `JSON.*` command** the application needs is supported. Check the specific list of commands actually used.

You can use `COMMAND DOCS JSON.GET` if the server supports it to view command documentation, but do not treat it as a capability check applicable to every Redis version.

### 5.4. Step 3 — Inspect Modules/Capabilities

~~~redis
MODULE LIST
~~~

In traditional module loading, `MODULE LIST` can show whether the JSON module is loaded, along with its name/version. A well-known name in RedisJSON deployments is `ReJSON`.

However, do not conclude that the server **definitely lacks JSON** solely because `MODULE LIST` does not show the corresponding module: distributions that integrate features through other mechanisms or block administrative commands may produce results that do not match the older module-loading model.

`MODULE LIST` is also frequently restricted by ACLs in managed environments. If the application user does not have permission to list modules but `JSON.GET` works properly, do not escalate privileges just to run `MODULE LIST`.

**Do not try `MODULE LOAD`, `CONFIG SET`, or restarting production Redis just to probe JSON capabilities.** Enabling features must be managed as a controlled infrastructure change.

### 5.5. Step 4 — Non-Destructive Read Check

If the command is registered, you can test reading a lab key that definitely does not exist:

~~~redis
JSON.GET app:lab:json:probe:absent $
~~~

With RedisJSON and a valid path, the response is usually **nil/null** when the key does not exist. This is still evidence that the command can be invoked by the current account, but it **does not confirm write permission**.

If you receive `ERR unknown command 'JSON.GET'`, it is very likely the target server has not registered that JSON command, or a proxy blocks/does not implement it. If you receive `NOPERM`, the command may exist, but the user lacks command or key permissions; inspect ACLs instead of immediately reinstalling RedisJSON.

With an arbitrary key name, a data-type error may occur if the key actually exists and is not JSON. Therefore, use a lab prefix and a unique name when testing; never guess and read/modify production keys.

### 5.6. Step 5 — Test Writing and Reading in an Authorized Environment

Only perform this on a test Redis instance or a lab namespace where the account has modification rights. In **interactive redis-cli**, for example:

~~~redis
JSON.SET app:lab:json:probe:worker16 $ '{"name":"Lan","points":10,"tags":["redis"]}'
JSON.GET app:lab:json:probe:worker16 $
JSON.GET app:lab:json:probe:worker16 $.name
JSON.NUMINCRBY app:lab:json:probe:worker16 $.points 5
JSON.GET app:lab:json:probe:worker16 $.points
TYPE app:lab:json:probe:worker16
EXPIRE app:lab:json:probe:worker16 60
TTL app:lab:json:probe:worker16
DEL app:lab:json:probe:worker16
~~~

Meaning of each step:

1. `JSON.SET key $ document` stores a valid **JSON document** at the root path `$`.
2. `JSON.GET key $` reads the document from the root JSONPath.
3. `JSON.GET key $.name` reads a specific field.
4. `JSON.NUMINCRBY` increments the numeric field from 10 to 15 (according to supported syntax).
5. `TYPE` confirms the key has the JSON-related data type, not a regular JSON String.
6. `EXPIRE` sets TTL at the **key level**, not per JSON path.
7. `DEL` cleans up only the lab key created in the example.

With `$`-prefixed JSONPath, the `JSON.GET` response is usually **a JSON array containing matches**, even when only one path matches. For example, `JSON.GET ... $.points` may return `[15]` rather than the standalone number `15`. Legacy path syntax like `.points` can produce a different response shape; the client must be consistent in path syntax and expected output.

Some shells, especially when passing commands directly through PowerShell or CMD, have different quoting rules. The examples above are intended for **interactive redis-cli mode** to avoid shell escaping issues. In Java, use the client's JSON API or send properly encoded arguments; do not hand-craft RESP or manually escape JSON.

If a step fails, **do not assume all of RedisJSON is missing**. Check the error layer: missing command, permissions, invalid JSON, wrong path, wrong key type, or unsupported command version.

## 6. How to Decode Common Error Types

| Message / symptom | Possible cause | How to distinguish |
|---|---|---|
| `ERR unknown command 'JSON.GET'` | Server/proxy does not support the command, or connected to core Redis by mistake | Verify endpoint and `COMMAND INFO`; check distribution |
| `NOPERM this user has no permissions...` | ACL disallows the command or target key | Check ACL policy with administrator; do not claim RedisJSON is missing |
| `NOAUTH Authentication required` | Not authenticated | Use the provisioned ACL/TLS mechanism |
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Key is String/Hash/Set instead of a JSON document or vice versa | `TYPE key`, verify key schema and writers |
| JSON parse error / syntax error | Invalid JSON payload, wrong quotes/escaping | Validate UTF-8 JSON, test minimal payload |
| Path error / path does not exist / type mismatch | Invalid JSONPath, missing path, or value type incompatible with command | `JSON.GET key $`, check schema and data types |
| `JSON.GET` returns nil | Key does not exist or no data in that situation | `EXISTS`, `TYPE`, key prefix, TTL, path selection |
| `JSON.GET $.field` returns an array | JSONPath behavior, possibly multiple matches | Parse as JSON and check path syntax |
| `MODULE LIST` does not show RedisJSON | Module not loaded in traditional style or introspection restricted | Check `JSON.GET`/`COMMAND INFO` rather than relying on a single signal |
| Client has `jsonGet()` but server returns unknown command | Java library supports syntax, target server lacks the command | Check server capability, not just the dependency |
| `JSON.SET` succeeds but `GET` reader fails | Reading a JSON document with a core String command | Use `JSON.GET`, separate the two key formats |
| Works in Redis Stack lab, fails in staging | The two environments have different distributions/features/ACLs | Record version, image digest, and feature probe per environment |
| Redis 8 yet `JSON.*` does not run | May be connected to wrong instance, incompatible package/config/provider, or missing permissions | Check the endpoint directly; do not infer from Redis version |

For permission errors, follow the **least privilege** principle: grant only the commands and key patterns the service needs. Do not use an admin user for the entire application just to bypass a `NOPERM` error.

## 7. Does RedisJSON Have to Be Installed From a Module?

The answer depends on the **actual distribution and version**.

### 7.1. Core Redis in Older Generations

In core Redis 6.x/7.x without RedisJSON loaded, `SET` can still store JSON text, but `JSON.GET` will not appear on its own. To use JSON commands in such environments, operators typically must choose a distribution that includes RedisJSON or install/load a compatible module through an authorized process.

Do not assume “Redis 7” always lacks JSON: Redis 7 running inside Redis Stack or with a compatible module loaded can still provide JSON commands.

### 7.2. Redis Stack

Redis Stack is a distribution aimed at providing additional data capabilities, including JSON support. However, a project might have both a `redis:7` Docker container and a Stack container on another port. If the application connects to the core Redis container, having Stack on the same machine **has no effect**.

You must verify the target image/container and port using authorized operational metadata, then run `COMMAND INFO`/`JSON.GET` on **the exact connection**.

### 7.3. Redis 8 and Modern Distributions

Some Redis 8 packages provide built-in JSON capabilities instead of requiring users to load RedisJSON via the earlier module model. However, exact behavior and capability lists can vary by image, build, version, configuration, provider, or endpoint.

**Do not write logic like:**

~~~text
if redisVersion >= 8:
    assumeJsonSupported = true
~~~

This is an incomplete check. A better approach is to check commands and permissions on the actual server, accompanied by a controlled read/write test in an appropriate environment.

### 7.4. Managed Redis, Enterprise, and Redis-Compatible Services

On managed services, you may not be allowed to run `MODULE LIST` or `MODULE LOAD`, or the provider manages the feature set and access permissions. There are also products that are only compatible with a subset of core Redis commands without server-side JSON.

Ask or verify the following in the service's operational documentation:

- Does the database/plan/region/engine provide RedisJSON?
- Is the feature enabled on the endpoint being used?
- Which subset of JSON commands is supported and what limits apply?
- What are the ACL, TLS, backup, replication, and failover rules?
- During upgrades or failovers, is JSON capability consistent across nodes/endpoints?

Do not assume that two services both claiming to be “Redis-compatible” will have the same `JSON.*` command set.

## 8. JSONPath, Data Types, and Client Compatibility

### 8.1. Root Path and Field Paths

RedisJSON generally supports operations using `$`-prefixed JSONPath:

~~~redis
JSON.GET app:lab:json:probe:worker16 $
JSON.GET app:lab:json:probe:worker16 $.points
~~~

Legacy dot-prefixed paths (`.`) may still be supported for compatibility, but **how results are returned** can differ: `$`-style JSONPath targets a list of matches, whereas legacy paths may return a scalar/object in some commands. If choosing `$.field`, parse the JSON response according to the command contract and client version.

Do not write Java code assuming every `JSON.GET key $.field` always returns a standalone integer, because the actual response may be a JSON array, or even multiple matches if the path contains a wildcard.

### 8.2. RedisJSON Supports JSON Documents, Not Arbitrary Java Objects

A document must be valid JSON with basic types such as object, array, string, number, boolean, and null. For Java objects, the serializer must agree clearly on the format:

~~~json
{
  "userId": "u42",
  "name": "Lan",
  "points": 10,
  "tags": ["redis", "java"],
  "enabled": true
}
~~~

Do not pass Java's `toString()` of an object as JSON. For example, `User(id=u42, points=10)` is not valid JSON. String data in JSON needs proper quoting/escaping; binary data needs an appropriate encoding/serializer rather than embedding arbitrary bytes directly into text.

Important fields should have schemas, versions, validators, and conversion rules. RedisJSON can manipulate data by path, but **it does not replace business validation** such as checking `points >= 0` or country code formatting.

### 8.3. RedisJSON Does Not Automatically Mean Query Indexing

For example, `JSON.GET key $.country` reads a path **within a known key**. If the application wants to “find all users with `country == VN`”, a JSON key does not automatically provide a store-wide index by field. Redis Search/Query Engine or another indexing system may be needed, and that capability must be verified separately.

**Verifying that `JSON.SET` works does not prove cross-document search/query functionality exists.** These are two independent capability groups to verify in a deployment.

## 9. Recommendations for Automated Checks in Java Applications

### 9.1. Check Once at Startup Instead of Guessing

An application that strictly depends on RedisJSON should include a **capability check** step at startup or in a readiness test:

1. Connect to Redis using the exact endpoint, username, TLS, and configuration the application will use.
2. Send introspection commands if permitted, e.g., `COMMAND INFO JSON.GET`.
3. If JSON reads are needed, run `JSON.GET` on a lab/nonexistent key to distinguish unknown command from `NOPERM`.
4. If the application needs JSON writes, run a `JSON.SET` + `JSON.GET` integration test in an **authorized test environment or namespace**.
5. Verify the exact JSONPath syntax and response shape that the Java serializer will handle.
6. Alert clearly when a capability is missing, instead of waiting for the first user request to fail.

If the service **strictly requires** RedisJSON, fail fast with a specific message. If business requirements support a String JSON fallback mode, enable the fallback only when the schema and read/write paths were designed to be compatible; do not automatically switch key types in an environment that already holds data.

### 9.2. Java Example Using String JSON Running on Core Redis

Here is a Java/Jedis demonstration of an approach that **does not require RedisJSON**, because the commands are ordinary `SET` and `GET`:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public class PlainJsonStringDemo {
    public static void main(String[] args) {
        String key = "app:lab:json:plain-java";
        String json = "{\"userId\":\"u42\",\"name\":\"Lan\",\"points\":10}";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, json, SetParams.setParams().ex(60));
            String result = jedis.get(key);

            System.out.println(result);
            System.out.println(jedis.type(key)); // "string"

            jedis.del(key);
        }
    }
}
~~~

**Key point to emphasize:** the Java example above does *not* prove RedisJSON is supported; it only proves Redis can store JSON as a String. If you want to call `JSON.GET`/`JSON.SET` via Jedis, use the JSON API provided by your library version and verify the corresponding Redis server. A Java JSON support library **does not install RedisJSON onto the server**.

### 9.3. Pseudocode for a Capability Check

~~~text
connection = connectSameAsApplication()

if cannot_connect:
    fail("Redis connection unavailable")

readCommand = queryCommandInfo("JSON.GET") // if permitted
writeCommand = queryCommandInfo("JSON.SET") // if permitted

if JSON is mandatory:
    try JSON.GET("app:lab:json:capability:absent", "$")
    catch UnknownCommand:
        fail("Server endpoint does not expose RedisJSON")
    catch NoPermission:
        fail("ACL does not allow required JSON access")

if write capability is required:
    run controlled integration probe on an authorized test namespace
    verify expected result and cleanup

start application only if required capabilities are confirmed
~~~

This is **pseudocode**, not compilable Java. The exact command-info and JSON command APIs depend on the Jedis/Lettuce/Spring Data Redis version in use. Clearly distinguish **command does not exist** from **missing permission**, because the remediation is completely different.

Do not run `JSON.SET` automatically against an arbitrary production key inside a readiness probe. A write probe requires a test namespace, short TTL, unique key, and cleanup, or should be separated into CI in a test environment. For read-only production health checks, you may check only permitted read/metadata commands.

## 10. TTL, Schema, and Data Updates with JSON

### 10.1. Key-Level TTL

RedisJSON does not automatically turn each path into a separate Redis key with its own TTL. Standard TTL resides at the **key level**:

~~~redis
JSON.SET app:lab:json:ttl $ '{"name":"Lan","points":10}'
EXPIRE app:lab:json:ttl 60
TTL app:lab:json:ttl
JSON.SET app:lab:json:ttl $.points 15
TTL app:lab:json:ttl
~~~

When a JSON document already has a TTL, modifying an inner path normally does not mean the key is automatically reset to 60 seconds. However, if the key is deleted/expired and recreated, it will not automatically get a TTL unless the application sets it again.

Two separate commands—creating the JSON and setting `EXPIRE`—leave an error window if the client disconnects in between. When “atomic data initialization and TTL” is required, use a transaction/script or coordination mechanism supported by the version/architecture; do not assume pipelining is equivalent to a transaction.

### 10.2. Versioning When Changing Formats

If the legacy application stores:

~~~text
app:profile:{u42}:v1 -> Redis String containing JSON text
~~~

and the new application wants:

~~~text
app:profile:{u42}:v2 -> RedisJSON document
~~~

use **different keys** during the migration period. An old reader calling `GET` on a RedisJSON key may encounter a type mismatch; a new reader calling `JSON.GET` on an old String JSON key may also fail to read it.

Basic migration roadmap:

1. Define the schema version and Redis type for v1/v2.
2. Deploy readers that know how to handle both formats.
3. Confirm all required endpoints/Redis nodes support JSON and ACLs.
4. Backfill from the source of truth, preserving TTL per policy and handling revisions.
5. Switch reads/writes behind a feature flag, monitoring parse errors and fallbacks.
6. Delete v1 only after the rollback window and once no legacy clients remain.

Do not run `JSON.SET` on the same shared String JSON key and hope it automatically converts the type without affecting old readers.

### 10.3. Path Updates Do Not Replace Business Transactions

A `JSON.SET` command by path updates part of a document within the scope of a single server command. But if the business flow is “check points below threshold → increment points → write transaction log outside Redis”, RedisJSON does not automatically create cross-service transactions.

For concurrency, evaluate revisions/CAS, Redis transactions, or an authoritative transaction source. `JSON.NUMINCRBY` is useful for incrementing a numeric field in one command, but retrying after a timeout can **double-increment** without idempotency by event ID.

## 11. Safety, Limits, and Performance When Verifying JSON

| Risk | Why it matters | Mitigation |
|---|---|---|
| Probing on a production key | Can read or alter real data | Use lab keys, limited permissions, and controlled write probes |
| Granting overly broad ACLs | A small feature leads to unnecessary admin rights | Least privilege by command and key prefix |
| Failing to separate the 2 JSON formats | Causes `WRONGTYPE` or wrong schema reads | Clear namespaces/versions |
| Ignoring document size | JSON can consume significant RAM and CPU | Cap payloads, test at realistic sizes |
| Broad JSONPath queries | Can return many matches or large responses | Choose specific paths, limit access scope |
| Using RedisJSON as a search database | No automatic indexing just from storing JSON | Provision a separate search/query engine when needed |
| Missing TLS/ACL | JSON data may contain sensitive information | TLS, ACL, log protection, and access restrictions |
| Testing on only one node | Deploy/failover may route to another environment | Verify topology and rollout procedures |
| Not testing the serializer | Java may send wrong JSON encoding/schema | UTF-8 and integration tests |
| Newly created JSON lacks TTL | Cached data persists longer than policy | Set TTL alongside lifecycle and verify |

Regarding memory: a JSON document is a structure managed by the JSON feature; RAM usage is not necessarily equal to the byte count of the JSON text returned by `GET` or `JSON.GET`. Measure with sample data using server-supported tools and monitor `INFO memory`, p95/p99, CPU, replication, and persistence.

Regarding privacy: do not use real profiles, tokens, or passwords in examples. If the system has data-deletion requirements, manage keys, snapshots, AOF, backups, logs, and source systems, not just `JSON.DEL`.

## 12. Environment Acceptance Checklist

| Check | Expectation |
|---|---|
| Server endpoint | Correct host, port, TLS, user, and environment |
| Version & distribution | Enough information to understand how JSON is provided |
| `COMMAND INFO JSON.GET` | Command recognized, if introspection is allowed |
| `MODULE LIST` | Can assist diagnostics; not used as sole proof |
| `JSON.GET` on nonexistent test key | Command executes, handles null as expected |
| `JSON.SET` on test namespace | Only when permissions and environment allow |
| `JSON.GET key $` and `$.field` | Client handles JSONPath response shape properly |
| ACL | Command and key permissions follow least privilege |
| Schema & key type | String JSON and RedisJSON are not mixed |
| TTL | Data is retained/expired on schedule |
| Java integration | Serializer, encoding, client version, and error handling are correct |
| Redis Cluster | Commands route to the right node/slot, not dependent on an accidental node |
| Failover/upgrade | JSON capabilities remain compatible after infrastructure changes |
| Observability | Logs/metrics distinguish missing command, missing permission, wrong type, and parse error |

If any mandatory condition fails, the application must not arbitrarily create or convert production data. Return a clear configuration error or use a fallback **designed and tested beforehand**.

## 13. Hands-On Exercises

### Exercise 1 — Distinguish Two Ways of Storing JSON

In a lab Redis instance, write `app:lab:json:text` using `SET` with a JSON document and use `TYPE`/`GET` to confirm it is a String. Then, if the server has RedisJSON, write `app:lab:json:doc` using `JSON.SET` and read it using `JSON.GET`.

**Task:** explain why both keys “contain JSON content” yet cannot always use the same read/modify commands.

### Exercise 2 — Capability Probe in the Proper Order

Execute in order:

~~~redis
PING
INFO server
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
MODULE LIST
JSON.GET app:lab:json:probe:absent $
~~~

**Task:** build a result table for your environment. If `MODULE LIST` reports NOPERM while `JSON.GET` works, what would you conclude? If `JSON.GET` reports unknown command, what must be done before changing Java code?

### Exercise 3 — JSONPath and Data Type Checks

Only when RedisJSON is available in the lab:

~~~redis
JSON.SET app:lab:json:exercise $ '{"name":"Mai","points":3,"prefs":{"theme":"dark"}}'
JSON.GET app:lab:json:exercise $
JSON.GET app:lab:json:exercise $.prefs.theme
JSON.NUMINCRBY app:lab:json:exercise $.points 2
JSON.GET app:lab:json:exercise $.points
DEL app:lab:json:exercise
~~~

**Task:** explain the response structure of `$`-style JSONPath and how a client detects no matches. Why shouldn't you always parse the `JSON.GET $.points` response as a raw number?

### Exercise 4 — Missing Permission Scenario

An application has an ACL user allowed only to run `GET` and `SET` on `app:cache:*`. The Redis server has RedisJSON, yet `JSON.GET` returns `NOPERM`.

**Task:** analyze the root cause, propose least-privilege permission grants, explain why installing another module will not solve a permission error, and explain why an admin user should not be used in the application.

### Exercise 5 — Docker/CI Using the Wrong Image

A developer tests locally with Redis Stack, while the CI pipeline uses a core Redis 7.x image. JSON serializer unit tests still PASS, but the `JSON.SET` integration test in CI reports unknown command.

**Task:** identify the root cause and propose how to specify image/tag/digest, capability health checks, integration tests, and fail-fast behavior.

### Exercise 6 — Migrating String JSON to RedisJSON

Service v1 uses `SET profile:<id>:v1` and `GET`; v2 wants path-based `JSON.GET` and numeric increments via `JSON.NUMINCRBY`.

**Task:** design key versioning, fallback reads, JSON capability verification, ACLs, TTL, revision handling, and rollback. Explain why you must not change the type of the v1 key while old readers are still running.

### Exercise 7 — Evaluating a Managed Deployment

A provider advertises “Redis-compatible”, responds to `PING/PONG`, and `INFO server` reports a recent version, but the service documentation does not confirm `JSON.*`.

**Task:** draft a non-destructive verification checklist, distinguish unsupported errors from ACL errors, and choose an interim solution using Redis String/Hash when business requirements allow.

## 14. Self-Check Questions

1. Why can Redis store JSON with `SET` yet not necessarily support `JSON.GET`?
2. Is `redis_version` enough to conclude that RedisJSON is enabled on an endpoint?
3. How do core Redis, Redis Stack, the RedisJSON module, and Redis 8 with built-in JSON differ?
4. Why might `MODULE LIST` not be the sole proof of JSON capability?
5. If `COMMAND INFO JSON.GET` returns command info but `JSON.GET` still reports `NOPERM`, what should you check?
6. If `JSON.GET key $` returns nil for a nonexistent key, does that prove `JSON.SET` permission?
7. Why shouldn't the `TYPE` of a JSON String and a RedisJSON document be treated as the same type?
8. What are `$` and `$.points` used for? Under what circumstances can JSONPath return an array?
9. Does RedisJSON automatically create an index to find all users with the same country?
10. Why can't a Jedis dependency with JSON methods substitute for JSON capability on the Redis server?
11. When migrating String JSON to RedisJSON, why are key versioning and a compatibility plan needed?
12. Does a path-updating `JSON.SET` guarantee a transaction with an external database?
13. Why do `PFCOUNT`, `ZSCORE`, or other core Redis commands not prove RedisJSON is present?
14. With Redis Cluster or managed services, why must you verify the exact endpoint, permissions, and topology?
15. What limits should a production write probe have, and when should you avoid running write probes?
16. If an application supports a String JSON fallback, what conditions must be guaranteed to avoid reading/writing the wrong schema?

**Key takeaway:** “**Redis can store JSON text**” does not mean “**the server supports RedisJSON**”. Actual capability depends on the **distribution, version, how features are provided, endpoint, ACLs, and specific commands**. Verify along the chain: **right connection → right commands → right permissions → right key/path → right behavior**. Do not rely solely on version or `MODULE LIST`; enable JSON features in the application only after verifying them and establishing proper TTL, schema, rollback, and observability strategies.
