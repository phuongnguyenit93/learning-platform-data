# Opening a Session with AUTH, HELLO, and SELECT

## 1. How does a Redis session start?

Redis is a key-value data system typically accessed over a TCP connection or Unix domain socket. An application can use Redis to read/write Strings, Hashes, Sets, Sorted Sets, and Streams, set TTLs, execute transactions, or interact with replication and clustering mechanisms. Before sending those business commands, the application needs to understand how **a session on a Redis connection** is established.

Three key commands during the initialization phase are:

| Command | Purpose | Affects |
|---|---|---|
| `AUTH` | Authenticates a user or ACL account with Redis | Identity and permissions applied to the connection |
| `HELLO` | Negotiates the RESP protocol version; can simultaneously authenticate and set a client name | Protocol version along with session information of the connection |
| `SELECT` | Selects a logical database by index number | Key lookup context on the current connection |

The three commands serve **three distinct needs**: identity, communication format, and logical keyspace. None of these commands sets up TLS on its own or turns multiple Redis commands into an atomic transaction.

### Distinguishing the layers

~~~text
Java Application / redis-cli
           |
           |  TCP or Unix socket
           v
  [Connection to Redis server]
           |
           |  TLS if configured on client and server
           v
  [AUTH or HELLO ... AUTH]
           |  ACL identity, command/key permissions
           v
  [HELLO 2 / HELLO 3]
           |  RESP2 or RESP3
           v
  [SELECT <db-index>]           (only when deployment supports it)
           |  Active logical DB
           v
  [GET / SET / HGET / XADD ...]
~~~

The diagram illustrates the **concepts** and does not require strictly separate sequential steps: `HELLO 3 AUTH user password` can perform protocol negotiation and authentication in a single command. TLS, if used, is negotiated at the transport layer **before** Redis commands.

By the end of this lesson, you should be able to open a session with `redis-cli`, distinguish ACL accounts from logical databases, choose RESP2/RESP3, understand how Java clients reconnect, and explain why `SELECT` is unsuitable as a security boundary.

## 2. Network connection does not mean ready for operations

A Redis client typically goes through these steps:

1. **Locate the target:** hostname, port, Unix socket, or address provided by service discovery.
2. **Establish transport:** TCP; if TLS is enabled, perform the TLS handshake and verify certificates according to configuration.
3. **Authenticate:** the connection may require `AUTH` or `HELLO ... AUTH`, depending on Redis and client configuration.
4. **Negotiate protocol:** choose RESP2 or RESP3 if the client needs it, typically via `HELLO`.
5. **Select logical database:** `SELECT` if using Redis standalone/Sentinel and needing a DB other than `0`.
6. **Send commands:** operate on data or inspect the session; replies are decoded according to the selected RESP version.

Not every instance requires a password. A local Redis with default settings suitable for a lab may accept commands immediately after connecting. Conversely, a Redis instance configured with ACLs may return:

~~~text
(error) NOAUTH Authentication required.
~~~

This indicates that Redis accepted the connection but does not yet allow operations requiring authentication. A successful TCP connection only proves the network target is reachable; it **does not prove** the user has permission to run `GET`, `SET`, or `SELECT`.

### Quick check with redis-cli

Example on a machine running Redis on loopback:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

In the interactive prompt:

~~~redis
PING
# PONG if the session is permitted to run PING
~~~

If the server requires authentication, log in using the appropriate method shown later. Do not use a `PONG` reply to infer that the connection is encrypted or has access to all keys.

## 3. AUTH: authenticating identity on a connection

Redis supports authentication via ACLs (*Access Control Lists*) since Redis 6. ACLs allow defining users, passwords, and permissions for command groups, keys, and supported resources. The `AUTH` command has two common forms:

~~~redis
AUTH <password>
AUTH <username> <password>
~~~

**This syntax uses placeholders**: replace `<username>` and `<password>` with credentials from your test environment; do not enter angle brackets as part of the password.

- `AUTH <password>` authenticates against the `default` account, suited to certain configurations using a traditional password.
- `AUTH <username> <password>` authenticates a specific ACL account, which is the right choice when services use dedicated identities and permissions.
- On success, Redis returns `OK`. If the username/password is wrong, you may receive a `WRONGPASS` error or an equivalent authentication error depending on the situation.

In Redis 6+, `requirepass` is a configuration compatible with traditional authentication through the `default` user; an explicit ACL model is generally better suited when restricting permissions per application.

### AUTH and authorization are two logical steps

Proper authentication answers **"Who are you?"**, but does not automatically answer **"What are you allowed to do?"**.

For example, the `analytics_reader` account may be allowed to read `metrics:*` keys but not modify them. After `AUTH` succeeds:

~~~redis
GET metrics:requests
# Can return the value if granted read permission for this key

SET metrics:requests 10
# Can return NOPERM if the user is not granted write permission
~~~

`NOPERM` is an **insufficient permissions** error, different from `NOAUTH`, which means unauthenticated. Permissions are enforced according to the user's ACL, not solely based on the database index selected by the connection.

### Avoiding password exposure when logging in

If you pass a password directly on the command line, in URLs containing credentials, or in commands typed into a terminal, the secret can be saved in shell history, exposed via process arguments, screen-recording tools, or operational logs. With `redis-cli`, you can have the program prompt for the password:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --user app_rw --askpass
~~~

The command above assumes Redis already has an ACL user named `app_rw`. The client will prompt for the password and authenticate using the provided credentials. You do not need to type an `AUTH` command containing the actual password into the interactive session history.

In real systems, fetch credentials from a secret manager or environment-based secret provisioning mechanism; avoid committing passwords into source code or public configuration files. Password authentication over TCP **does not automatically encrypt** traffic in transit; use TLS or a trusted transport channel per your deployment architecture.

## 4. HELLO: choosing RESP2 or RESP3 and retrieving connection info

RESP (*Redis Serialization Protocol*) is the message format between a Redis server and client. RESP2 has been used by many applications for years; RESP3 adds richer reply data types such as maps, sets, booleans, and explicit nulls.

Since Redis 6, `HELLO` enables negotiating the RESP version:

~~~redis
HELLO 2
HELLO 3
~~~

After `HELLO 3` succeeds, the client must **decode replies in RESP3** for subsequent commands on the same connection. For example, map/set replies can differ from their RESP2 representation. Some commands still yield semantically equivalent results, but the client library must handle the protocol-level data types properly.

`HELLO` also returns server and session identification details such as server name, version, selected protocol, client ID, deployment mode, and node role. Here is an illustrative example of the **data fields**, without guaranteeing every version has the exact same display format:

~~~text
server: redis
version: <redis-version>
proto: 3
id: <client-id>
mode: standalone
role: master
modules: ...
~~~

When `HELLO` switches the protocol, reply contents may be displayed differently between `redis-cli` and a Java library because tools present RESP types in their own ways.

### HELLO combined with AUTH and SETNAME

Common full syntax:

~~~redis
HELLO 3 AUTH <username> <password> SETNAME <client-name>
~~~

Such a command can:

1. Authenticate with an ACL username/password.
2. Switch the connection to RESP3.
3. Set a name for the connection to make observing clients easier.

`SETNAME` inside `HELLO` is equivalent in purpose to setting the client name explicitly, for example:

~~~redis
CLIENT SETNAME order-service-01
CLIENT GETNAME
~~~

The client name is diagnostic information, **not an ACL user**, and grants no permissions. Permission to call client inspection/naming commands depends on the active ACL configuration.

If you need compatibility with a client that does not yet support RESP3, choose RESP2 or use the protocol version supported by your client library. Do not enable RESP3 just to "improve performance" without verifying the reply formats your client handles.

## 5. Three ways to start a valid session

Depending on the environment and library, you may encounter the following initialization patterns.

### Pattern A: Lab server without authentication enabled

~~~redis
HELLO 3
PING
~~~

Assumes the server permits unauthenticated connections. `HELLO` switches the protocol; `PING` confirms communication works. `SELECT` is only needed when you want to use a logical database other than DB `0` on a supporting deployment.

### Pattern B: AUTH first, HELLO second

~~~redis
AUTH app_rw <PASSWORD>
HELLO 3
SELECT 1
PING
~~~

This is a command-sequence example with a placeholder password and the following conditions:

- User `app_rw` has been configured by an administrator and has permission for the relevant commands.
- The server accepts RESP3.
- Redis is standalone/Sentinel and has logical database `1`.

This order makes the authentication, protocol negotiation, and database selection steps individually visible.

### Pattern C: HELLO combined with authentication

~~~redis
HELLO 3 AUTH app_rw <PASSWORD> SETNAME inventory-worker-1
SELECT 1
PING
~~~

In this pattern, `AUTH` is an argument to `HELLO`, so a separate `AUTH` command is unnecessary. Many modern client libraries perform an equivalent handshake internally while the application simply configures the username/password, protocol, and database.

**Do not assume** that an example command sequence always runs on every Redis deployment: ACL configuration, server version, client protocol, and Redis Cluster restrictions may differ.

## 6. SELECT: selecting a logical database in Redis

Standalone Redis supports **logical databases** numbered as integers starting from `0`. New connections typically start on DB `0`. The number of available DBs depends on the `databases` setting; many default installations have `16` databases, i.e., indexes `0` through `15`, though you should check the actual environment.

~~~redis
SELECT 0
SET lab:greeting "from-db0"

SELECT 1
GET lab:greeting
# (nil), if DB 1 does not yet have this key
SET lab:greeting "from-db1"

SELECT 0
GET lab:greeting
# "from-db0"

SELECT 1
GET lab:greeting
# "from-db1"
~~~

In the example, the same key name `lab:greeting` exists independently in DB `0` and DB `1`. Data **is not moved** from one DB to another when calling `SELECT`; the command only switches the connection's context so subsequent commands operate on a different database.

### SELECT is connection state, not a parameter to GET/SET

~~~text
Connection A: SELECT 1 -> SET item A -> GET item
Connection B: SELECT 0 -> SET item B -> GET item
~~~

Two connections can select different DBs at the same time. `SELECT 1` on connection A **does not change** the active database of connection B.

The `SELECT` command returns `OK` on success. Subsequent commands on **that same connection** use the selected DB until the connection selects another DB or is closed. When creating a new connection, the application must reinitialize the desired DB or have the client library do so.

### How to check the active DB

After selecting a DB, you can check the key count using:

~~~redis
DBSIZE
~~~

`DBSIZE` returns the number of keys in the **currently selected database**, not the total number of keys across the entire Redis server. With appropriate permissions, `CLIENT INFO` or fields in `CLIENT LIST` can display a connection's database index. Do not use `KEYS *` on large datasets just to confirm the DB.

## 7. Important limitation: SELECT is not used in Redis Cluster

Redis Cluster distributes data by **hash slots** across shards and only supports logical database `0`. `SELECT` cannot be used to switch to DB `1`, `2`, or another DB in Redis Cluster; clients must follow cluster slot routing rules.

If an application running on standalone issues:

~~~redis
SELECT 1
~~~

it may succeed; however, the same request on Redis Cluster typically returns an error like:

~~~text
(error) ERR SELECT is not allowed in cluster mode
~~~

This is an architectural difference, **not a password error**. If a system needs to separate keys across multiple services when using Redis Cluster, use clear key naming conventions (for example `orders:...`, `sessions:...`), apply appropriate ACL policies, and separate deployments if true isolation is required.

Specifically for Java clients:

- Configuring `database=1` may work with standalone Redis but not with Redis Cluster.
- Do not rely on connection URLs containing a DB index other than `0` when migrating from standalone to cluster.
- Multi-key operations in cluster mode are also subject to hash slot constraints; logical DBs do not solve cross-shard transaction needs.

Redis Sentinel monitors and fails over a primary–replica topology; it **does not automatically turn** standalone Redis into Redis Cluster, so distinguish between these two architectures when discussing `SELECT`.

## 8. Logical databases are not a security boundary

A common misconception is thinking:

> "DB 0 is for app A, DB 1 is for app B, so the two apps are safely isolated."

That is incorrect if relying solely on `SELECT`. Logical DBs are primarily a way to organize keyspaces, **not a mechanism for creating accounts, enforcing resource quotas, or isolating performance**.

| Problem | Does SELECT solve it? | Appropriate solution |
|---|---|---|
| Two DBs have the same key names with separate data | Yes, on standalone supporting multiple DBs | `SELECT` when genuinely needed |
| Account A must not modify keys belonging to B | Not with SELECT alone | ACL command/key restrictions; separate instances if needed |
| Separate RAM and CPU quotas per application | No | Separate deployments/instances, quotas, and monitoring |
| Separate persistence and failover per DB | No | Design infrastructure and backups around data boundaries |
| Data across shards in Redis Cluster | No | Hash slots, cluster routing, and key design |
| Tenants requiring strict security isolation | No | Service/deployment boundaries and access control |

ACLs typically use **key patterns**, not logical DB numbers, as authorization boundaries. A user with permissions on the `app:*` pattern can access keys matching that pattern in whichever logical DB the user selects, subject to command permissions and deployment configuration. Using prefixes helps organize data, **not replace** isolation for tenants with high security requirements.

## 9. How do AUTH, HELLO, and SELECT interact within a connection?

A connection's state can be described using three properties:

~~~text
Connection {
    authenticatedUser: "app_rw"
    respProtocol: 3
    selectedDatabase: 1
}
~~~

This is a **conceptual model**, not a data structure that applications can read directly from the server.

| Operation | What changes? | What does not automatically change? |
|---|---|---|
| `AUTH app_rw ...` | Identity/authentication on the connection | Does not switch DB or enable TLS |
| `HELLO 3` | RESP protocol of the connection | Does not select another DB or expand ACL permissions |
| `HELLO 3 AUTH ... SETNAME ...` | Protocol, authentication, client name | Does not change selected DB without `SELECT` |
| `SELECT 1` | Logical database of the connection | Does not change ACL user or RESP protocol |
| Closing and reconnecting | Creates a new connection session | Manual state must not be assumed to persist |

When a client drops its network connection and reconnects automatically, state from the old connection cannot be assumed to remain intact automatically. Suitable Redis libraries typically have mechanisms to re-apply **AUTH/HELLO/SELECT** from configuration upon reconnect; applications must check the behavior and version of the library in use.

### Caution when using connection pools or multiplexing

If a Java application shares a connection across multiple tasks:

~~~text
Request A: SELECT 1
Request B: GET user:42
~~~

Request B may read from **DB 1**, even though task B expected DB 0. This is not an atomicity bug in `GET`, but rather **state leakage on a shared connection**.

Best practice is to bind the database in the connection or connection pool configuration when creating connections, rather than arbitrarily changing databases via `SELECT` inside individual HTTP requests. Similarly, do not switch identities via `AUTH` or protocols via `HELLO` between tasks sharing the same connection.

## 10. Error replies to recognize

| Reply / symptom | Common cause | How to handle |
|---|---|---|
| `NOAUTH Authentication required` | Sent a command requiring permissions before authenticating | Provide valid ACL credentials or use `HELLO ... AUTH` |
| `WRONGPASS ...` | Invalid username/password or user is disabled | Verify secret, username, and ACL config; avoid printing secrets |
| `NOPERM ...` | Authenticated, but missing permission for command/key/channel | Check ACL against permitted operations; do not arbitrarily grant `+@all` |
| `ERR DB index is out of range` | `SELECT`ed an index not present in configuration | Choose a valid DB or update design/config in a controlled way |
| `ERR SELECT is not allowed in cluster mode` | Connected to Redis Cluster | Use DB 0 and key naming/cluster routing |
| `NOPROTO ...` or protocol version error | Server/client does not support requested RESP version | Check Redis/client versions and pick a compatible RESP version |
| Same key, but `GET` returns nil on another connection | Connection has a different DB selected, key expired, or connected to a different instance | Verify exact host, DB, prefix, TTL, and topology |
| Reads work but writes fail | ACL allows read-only or specific command is blocked | Check user permissions and inspect `NOPERM` |
| Commands fail on reconnect | Client reconnected without completing handshake, expired credentials, or misconfiguration | Check handshake logs and how the client restores AUTH/HELLO/SELECT |

**Do not handle every error by re-running `AUTH`.** `NOPERM` errors require adjusting permissions appropriately for the business need; `SELECT` errors in cluster mode require a design change; connection/TLS errors require checking the transport layer.

## 11. Controlled practice with redis-cli

The examples below use `lab:` keys and are intended for a test Redis instance. If Redis requires authentication, open the CLI using `--user ... --askpass` as shown earlier. Commands only work if the session's ACL permits them.

### Lab A: Testing RESP2 and RESP3

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

In the CLI session:

~~~redis
HELLO 2
PING
HELLO 3
PING
HELLO 2
~~~

**Observation:** `HELLO` returns server/client info, and `PING` still means "the server is responding." Replies from other commands may be encoded in different RESP types when switching versions. Display tools may convert data types before printing to the screen.

Instead of sending `HELLO` manually, you can ask the CLI to start in RESP3:

~~~bash
redis-cli -3 -h 127.0.0.1 -p 6379
~~~

Depending on installation, `redis-cli` option names and features depend on the tool version; use a Redis CLI matching the server.

### Lab B: Testing logical DBs

Perform only on a standalone Redis with at least two logical databases:

~~~redis
SELECT 0
SET lab:dbtest "value-from-0"
SELECT 1
GET lab:dbtest
SET lab:dbtest "value-from-1"
SELECT 0
GET lab:dbtest
SELECT 1
GET lab:dbtest
~~~

**Expected:** the read on DB 1 before writing returns nil; the read on DB 0 returns `value-from-0`; the final read on DB 1 returns `value-from-1`. To clean up, delete the exact lab key in both DBs:

~~~redis
SELECT 0
DEL lab:dbtest
SELECT 1
DEL lab:dbtest
SELECT 0
~~~

Do not use `FLUSHALL` for this exercise: that command wipes data from all databases and is inappropriate on a potentially shared lab.

### Lab C: Comparing the state of two connections

Open two Redis CLI terminals both connected to **the same standalone Redis**:

~~~text
Terminal A: SELECT 1
Terminal B: SELECT 0
Terminal A: SET lab:state A
Terminal B: GET lab:state      # nil if DB 0 does not have the key
Terminal A: GET lab:state      # "A"
~~~

**Explanation:** Redis manages the selected database per connection. Terminal B does not automatically switch to DB 1 when terminal A runs `SELECT 1`.

### Lab D: Observing authentication and ACL permissions

If the lab administrator provided a user that can read `lab:*` keys:

~~~bash
redis-cli --user lab_reader --askpass -h 127.0.0.1 -p 6379
~~~

Try:

~~~redis
PING
GET lab:sample
SET lab:sample "new-value"
~~~

**Observation:** the session can authenticate successfully and read keys, yet be denied writes with `NOPERM`, depending on the ACL. Do not alter production users or expose passwords just to reproduce an error.

### Lab E: Error prediction exercise

Given an application configured with:

~~~text
Redis Cluster
User: order_reader
Protocol: RESP3
Database index: 2
Key: orders:1001
~~~

Questions:

1. If the username/password are valid, which step can still fail?
2. If `GET orders:1001` returns `NOPERM`, can we conclude the login failed?
3. If we switch to DB `0`, are all problems solved?

**Answers:** (1) Selecting DB `2` is incompatible with Redis Cluster. (2) Not necessarily: authentication may have succeeded, but the user lacks permission to read the key/command. (3) No: you still need to verify ACL permissions, client RESP3 support, connecting to the right node/topology, and security policies.

## 12. Java example with Lettuce: configuring the session at connection creation

In Java, libraries like Lettuce usually handle the handshake automatically during initialization/reconnection. Applications should pass the username, secret, and logical DB into client configuration instead of scattering `AUTH` and `SELECT` commands throughout business methods.

Example for **standalone Redis** using Lettuce with an ACL user and DB `1`:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisSessionExample {
    public static void main(String[] args) {
        String password = System.getenv("REDIS_PASSWORD");
        if (password == null || password.isEmpty()) {
            throw new IllegalStateException("REDIS_PASSWORD must be configured");
        }

        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withAuthentication("app_rw", password.toCharArray())
            .withDatabase(1)
            .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            String result = commands.set("lab:java:session", "ready");
            System.out.println("SET result: " + result);
            System.out.println("GET result: " + commands.get("lab:java:session"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This is an educational example for a Redis instance where user `app_rw` and DB `1` are valid. With Redis Cluster, do not configure database `1`; use a cluster client and design keys around hash slots.

Some versions of Lettuce support choosing RESP3 through client options, for example:

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.protocol.ProtocolVersion;

// Apply to RedisClient before creating connections:
client.setOptions(ClientOptions.builder()
    .protocolVersion(ProtocolVersion.RESP3)
    .build());
~~~

This is an **additional configuration snippet**, not a standalone Java program. Verify the Lettuce/Redis versions and existing options in your application, as replacing `ClientOptions` wholesale can discard other configured settings. The library takes responsibility for protocol handshakes, authentication, and DB selection according to its connection mechanism.

Do not share one connection and call `SELECT` per request. A Redis connection is stateful; when multiple threads share it, changing the DB can affect other commands on that connection. If an application genuinely needs multiple logical DBs, organize clients/connections with fixed DB configurations and manage closing connections properly.

## 13. Security when opening a Redis session

A proper connection process is not just receiving `OK` from `AUTH`. Essential practices include:

- **Network restriction:** expose Redis only to required applications, networks, or sockets; avoid exposing Redis ports to the public Internet.
- **Transport protection:** if connecting over untrusted networks, use TLS with certificate verification when supported by the Redis deployment. TLS is established before Redis commands, not via `AUTH`.
- **Role-based ACLs:** applications should only have permissions for needed commands, keys, and channels; separate users for read-only and read-write applications where appropriate.
- **Keep secrets safe:** pull passwords from secret management environments; consider credential rotation and revocation.
- **Observe connections:** assign identifiable client names, monitor connections and authentication errors without logging passwords.
- **Reconnection:** ensure the client re-runs authentication, protocol negotiation, and DB selection after opening a new connection.

Example with Redis CLI using TLS (assuming the server is configured for TLS, a valid CA, and an authorized ACL user):

~~~bash
redis-cli --tls --cacert /path/to/ca.crt \
  --user app_rw --askpass \
  -h redis.internal.example -p 6379
~~~

This is an **illustrative syntax**: the TLS port and certificate path must come from your actual deployment. Do not assume every server uses port `6379` for TLS, and do not skip CA/certificate checks just to make a connection succeed.

## 14. Understanding HELLO replies and connection state during diagnostics

Session info returned by Redis helps identify specific issues:

| Field / check | Information you can gather | Limitations to remember |
|---|---|---|
| `proto` in `HELLO` | Client is using RESP2/RESP3 | Does not tell whether TLS is enabled or disabled |
| `mode` | Server reports standalone/sentinel/cluster depending on context | Does not replace verifying actual topology |
| `role` | Role of the connected Redis node | Role may change after failover |
| `id` | ID of the client connection on the server | ID changes when a new connection is created |
| `ACL WHOAMI` | Current ACL user if allowed to call | Does not list all granted permissions |
| `CLIENT GETNAME` | Current client name | Name is for observability only, not an authenticated identity |
| `DBSIZE` | Number of keys in the currently selected logical DB | Not the total across all DBs on the entire server |
| `PING` | Command responded to by the server | Does not prove persistence, write permission, or durability |

When an application reports "connected but cannot find the key," check **host/port, topology, ACL user, logical DB, key name, and TTL**. A different logical DB or a different server often makes data seem to "disappear" from the client's perspective even though the record exists elsewhere.

In a replication setup, opening a session on a replica and reading data may yield different results from the primary due to replication lag. `AUTH`, `HELLO`, or `SELECT` do not automatically guarantee data is synchronized across nodes.

## 15. Mistakes to avoid

**"TCP connection succeeded means Redis login succeeded."** Incorrect. The server may accept transport yet return `NOAUTH` for commands if unauthenticated.

**"AUTH protects the password in transit."** Incorrect. `AUTH` authenticates at the Redis protocol layer; TLS or a protected transport environment is required for security in transit.

**"HELLO 3 means Redis is running version 3."** Incorrect. The number `3` is the **RESP protocol version**, not the Redis server version.

**"SELECT 1 creates a new database."** Incorrect. It selects a logical database with a valid index; it does not create a new instance, allocate separate CPU/RAM, or isolate permissions.

**"Every GET must send AUTH and SELECT beforehand."** Incorrect. Both states normally persist on the current connection; clients should establish them on connect/reconnect rather than sending them repeatedly without reason.

**"Changing SELECT on a shared connection is safe for all requests."** Incorrect. `SELECT` changes the context of the connection itself and can cause other requests to read/write the wrong DB.

**"Redis Cluster supports multiple logical DBs like standalone."** Incorrect. Cluster only supports DB `0`, with data distributed by hash slots.

**"A correct password grants full permissions."** Incorrect. ACLs can restrict a user to a specific subset of commands or key patterns; `NOPERM` is not equivalent to `WRONGPASS`.

## 16. Summary of session design rules

When deploying Redis in a Java application or operating with `redis-cli`, determine **before sending data commands**:

1. **Where to connect?** Which host/port/socket, TLS settings, and node/topology.
2. **Who to authenticate as?** ACL user, credential source, and least-privilege permissions.
3. **Which protocol to use?** RESP2/RESP3 supported by both server and client; `HELLO` only negotiates the protocol.
4. **Which logical DB is active?** Default is usually `0`; `SELECT` is only for deployments supporting multiple DBs and is not for authorization.
5. **What happens on reconnect?** The client must re-establish necessary state for the new connection.
6. **Is the connection shared?** Avoid switching user/DB/protocol between tasks sharing a single connection.

Understanding `AUTH`, `HELLO`, and `SELECT` properly helps reduce `NOAUTH`/`NOPERM` errors, avoid reading the wrong logical DB, and build stable connections when working with TTLs, Strings, Hashes, Sorted Sets, Streams, caches, and transactions. This also serves as the foundation for scaling into Redis replication, Sentinel, Cluster, and Java clients in subsequent lessons.
