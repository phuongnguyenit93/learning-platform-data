# AUTH, the Default Account, and Least Privilege in Redis

## 1. Lesson goals and context

Redis is used for caches, sessions, rate limiters, queues/Streams, real-time data, and String, Hash, Set, and Sorted Set structures. Each Java component using Redis typically needs only **a very small set of commands and keys**, yet in practice many systems connect using the `default` account with access to everything.

If a cache service accidentally or through exploitation runs `FLUSHALL`, `CONFIG SET`, `EVAL`, or reads another service's session keys, the impact can spread across the entire Redis server. **Authentication** only answers "who is this client?", whereas **authorization** must answer "what can this identity do, and on which data?"

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The goal is to properly understand `AUTH`, the `default` user, Redis Access Control Lists (ACL), the **least privilege** principle, and secure deployment workflows for standalone Redis, Sentinel, Cluster, and Java applications.

After this lesson, you can:

1. Distinguish `AUTH` authentication from Redis ACL privilege limits, TLS, network isolation, and application security.
2. Describe the two forms `AUTH password` and `AUTH username password`, along with the role of `HELLO ... AUTH`.
3. Explain the meaning of `default on nopass ~* &* +@all` in default Redis OSS configuration and its risks.
4. Understand `requirepass` as a compatibility mechanism tied to the `default` user, not a least-privilege solution.
5. Read/design a Redis ACL including `on/off`, `reset`, password rules, key patterns, channel patterns, and command permissions.
6. Create users with **appropriate read/write permissions**, prefix limits, and avoid `+@all` for applications.
7. Use `ACL GETUSER`, `ACL WHOAMI`, `ACL CAT`, `ACL DRYRUN`, and `ACL LOG` to verify/investigate without running destructive operations.
8. Know ACL limitations for multi-key commands, Lua/Functions, module commands, Pub/Sub, and client libraries.
9. Plan disabling `default` privileges and **rotating secrets** without causing lockouts.
10. Write Java/Jedis code connecting with named users, TLS, and externalized secret configuration.
11. Distinguish `NOAUTH`, `WRONGPASS`, `NOPERM`, `READONLY`, and network errors.
12. Design privilege tests, monitoring, and recovery runbooks following least privilege.

> **Operational boundary:** all ACL-modifying commands in this lesson are strictly for an **isolated Redis lab with admin rights**. Never run `ACL SETUSER default off`, `ACL LOAD`, `ACL DELUSER`, or change `requirepass` in production without preparing an alternative admin account, testing clients/replicas/Sentinels, and having a rollback plan. Secrets written as `LAB_ONLY_...` must never be used in real environments.

## 2. The landscape of Redis protection layers

Authentication, authorization, and encryption protect **different aspects**:

```text
                     Java application
                            |
                  Secret from secret store
                            |
                 TLS + server verification
                            |
                     Network controls
                            |
                 AUTH / HELLO ... AUTH
                            |
                   Redis ACL username
                            |
          +-----------------+-----------------+
          |                 |                 |
       Commands          Key patterns      Pub/Sub channels
          |                 |                 |
        GET/SET        cache:catalog:*      events:catalog:*
          |                 |                 |
          +-----------------+-----------------+
                            |
                    Redis data server
```

No single layer replaces the others:

- **Firewall/private network** limits who can connect to Redis, but does not know which keys an app should read.
- **TLS** protects data/credentials in transit and can authenticate the server via certificates; it does not grant or limit command permissions.
- **AUTH** authenticates a Redis connection.
- **ACL** binds command, key, and Pub/Sub channel permissions to the connection's identity.
- **Secret management** prevents hardcoded passwords and enables rotation/revocation.
- **Auditing, monitoring, and backups** detect unauthorized access, support investigation, and enable incident recovery.

### 2.1. Redis should not be exposed directly to the Internet

Redis has numerous commands capable of modifying all data and configurations. Never use a password to justify opening Redis ports to all IPs. Production Redis should sit inside a managed private network, allowing only required workloads and admin endpoints to connect.

Redis **protected mode** is a safety guard for certain insecure configurations, **not a substitute** for ACL, TLS, or firewalls.

### 2.2. Authentication and authorization are different

| Question | Redis mechanism | Example |
|---|---|---|
| "Who is the client?" | `AUTH`, `HELLO ... AUTH` | `AUTH svc_catalog ...` |
| "Which commands may the client run?" | ACL command permissions | `+get +mget`, not `+set` |
| "Which keys may the client touch?" | ACL key patterns | `~cache:catalog:*` |
| "Which channels may the client publish/subscribe?" | ACL channel patterns | `&events:catalog:*` |
| "Who may change configuration?" | Dedicated admin account, limited `ACL`/`CONFIG` | Never granted to web apps |
| "Is transmitted data eavesdropped?" | TLS/transport security | TLS Redis endpoint |
| "Where are passwords stored?" | Secret manager / runtime config | Never hardcoded in Git |

**Classic mistake:** treating a successful `AUTH` as proof a service is "securely authorized." If the authenticated user has `+@all ~* &*`, the service still holds nearly full privileges.

## 3. Generations of Redis authentication to distinguish

Redis prior to 6.0 primarily used a password for a single default identity via `requirepass`. Redis 6.0 introduced **ACLs with named users**, supporting per-service permission management.

| Redis version / mode | Capabilities |
|---|---|
| Redis OSS prior to 6.0 | Legacy `AUTH password`, no Redis 6-style named ACL users |
| Redis OSS 6.0+ | `AUTH username password`, `ACL SETUSER`, and command/key permissions |
| Redis OSS 6.2+ | ACL Pub/Sub channel patterns `&...`; default behaviors vary by version |
| Redis OSS 7.0+ | `ACL DRYRUN`, ACL read/write key patterns `%R~...`/`%W~...` |
| Redis Cluster | Each Redis node enforces its own ACL configuration; deployments and credentials must stay synced |
| Redis Sentinel | Sentinel is a **separate control plane** with its own authentication/configuration |
| Redis Cloud/Software or managed services | May require managing users/roles via console/API; many `ACL SETUSER` commands blocked |

Exercises use ACL-enabled Redis OSS; do not assume all managed Redis services grant admin privileges or identical syntax for all features.

### 3.1. Check the version before using newer commands

In an appropriately privileged Redis lab:

```redis
INFO server
COMMAND INFO AUTH
COMMAND INFO ACL
```

`INFO server` identifies `redis_version`. Extended ACL commands exist only in newer releases; running them against older Redis returns unknown command errors. On managed services, a command existing does not guarantee the user is permitted to call it.

### 3.2. Redis ACL is not equivalent to a full enterprise role model

ACL defines **users** and rules directly per user; there is no generic role hierarchy like cloud IAM. If multiple services need the same permissions, define permission templates in Infrastructure as Code and apply them separately to each user—avoid sharing one credential across services.

## 4. AUTH: single-argument and two-argument syntax

`AUTH` authenticates the **current connection**:

```redis
AUTH password
AUTH username password
```

- **One argument:** defaults username to `default`.
- **Two arguments:** specifies a named ACL user.
- If credentials are valid and the user is `on`, Redis usually returns `OK`.
- If invalid, Redis may return `WRONGPASS`; causes include wrong username, wrong password, or user `off`.
- `AUTH` grants no privileges beyond the authenticated user's ACL.

### 4.1. Lab example with a named user

After an administrator creates the user in a Redis lab:

```redis
AUTH svc_catalog LAB_ONLY_REPLACE_WITH_RANDOM_SECRET
ACL WHOAMI
```

Expect `AUTH` to return `OK` and `ACL WHOAMI` to return `svc_catalog` **if** the user is allowed to run `ACL WHOAMI` per applicable policy and version. Not every app should be allowed introspection commands; if `ACL WHOAMI` gets `NOPERM`, verify authentication via the `AUTH` result and testing permitted commands.

> **Never type real passwords in transcripts, tickets, command-line arguments, or shared screens.** Lab commands illustrate syntax; they do not endorse typing production credentials into Redis CLI/history.

### 4.2. AUTH does not enable encryption

If a Redis connection lacks TLS and the network is unprotected, authentication data or Redis payloads can traverse an unencrypted channel. `AUTH` only checks credentials; it **does not upgrade a TCP connection to TLS**.

Production apps should use TLS with hostname/certificate verification whenever supported by infrastructure; never disable certificate verification just to "connect."

### 4.3. Authentication is per connection

When a connection pool opens a new connection, it must authenticate per client config. After reconnect/failover, do not assume the `AUTH` state of an old socket carries over to a new socket.

Standard Redis clients handle `AUTH`/`HELLO` automatically during handshake; do not manually attach `AUTH` to every HTTP request.

### 4.4. HELLO ... AUTH

For clients supporting RESP3:

```redis
HELLO 3 AUTH svc_catalog LAB_ONLY_REPLACE_WITH_RANDOM_SECRET
```

`HELLO` negotiates the RESP version and authenticates the connection in one step. Java clients generally manage this protocol automatically; you do not need to manually add `HELLO 3` everywhere.

## 5. The default user: why default settings must be clearly understood

In an unprotected default ACL configuration of Redis OSS, typical `ACL LIST` output looks like:

```text
user default on nopass ~* &* +@all
```

Breakdown:

| Component | Meaning |
|---|---|
| `default` | Special built-in user created when Redis initializes |
| `on` | User is enabled |
| `nopass` | User requires no password per ACL; any password tried against this user is accepted per `nopass` semantics |
| `~*` | Permits access to all keys per key pattern |
| `&*` | Permits all Pub/Sub channels per channel pattern (when supported) |
| `+@all` | Permits all Redis commands, including module-provided commands |

**This is not a safe configuration to expose to untrusted clients.** New connections can default to `default` without calling `AUTH` when `default` is `on nopass`.

### 5.1. Default user is not simply an "unnamed user"

`default` is a real ACL user with its own state and permissions. Redis preserves compatibility with legacy clients by letting `AUTH password` implicitly log in as `default`.

Consequently, two services connecting without a username may share **the exact same identity**, making accountability and privilege separation difficult.

### 5.2. Why is nopass dangerous?

`nopass` **does not mean an empty password that still gets protected**. It represents **no password required**. Combined with `+@all ~*`, any client able to connect receives massive privileges.

Do not confuse this with:
- A user with a strong password permitted only `+get`.
- An `off` user unable to open new logins.
- An `on` user with neither a password nor `nopass`, unable to log in via normal credentials.

### 5.3. Never assume production is configured as above

A production Redis instance may already have:
- A password set on `default`.
- `default` disabled.
- `default` commands/keys restricted.
- `aclfile` or inline configuration.
- Managed Redis RBAC.

Therefore, **read the effective configuration with authorized privileges**, rather than guessing from docs or version that `default` currently holds top privileges.

### 5.4. When should default be disabled?

In a system where all applications have migrated to named users, a dedicated admin/break-glass user exists, and operational access paths are verified, an organization may choose:

```redis
ACL SETUSER default off
```

**This is solely an administrative operation example**, not a casual exercise command. Done prematurely, apps/monitoring/replicas still relying on `default` will fail to reconnect; administrators can lock themselves out.

Furthermore, disabling a user does not necessarily sever every **already-authenticated connection** using that user immediately. Plan how to handle existing connections and test new connections, rather than treating "set off so nobody can use it" as complete proof.

## 6. What is requirepass and what are its limits?

A legacy-style configuration:

```conf
requirepass LAB_ONLY_NOT_A_REAL_SECRET
```

In Redis 6+, `requirepass` is a compatibility directive attaching a password requirement to the **default user**. Older clients can call:

```redis
AUTH LAB_ONLY_NOT_A_REAL_SECRET
```

Yet from a least-privilege standpoint, "all services sharing one global password" has drawbacks:

1. Hard to tell which service executed a command.
2. Hard to revoke one service's credential without impacting others.
3. If `default` has `+@all ~*`, a password does not block over-privileged commands.
4. Rotation requires coordinating many clients simultaneously.
5. One service leaking the password exposes all of Redis.
6. Cannot isolate key namespaces/channels per tenant.

**Preferred direction:** use **named users with ACL**, one identity per real service/role, with permissions granted per contract.

### 6.1. requirepass and aclfile

Specific Redis versions/deployments enforce particular rules when combining `requirepass` with ACL users/`aclfile`. Do not run two competing configuration sources as a way to "double authenticate." Check how your actual Redis instance loads ACLs and which IaC source manages it.

### 6.2. Migrating off requirepass requires client compatibility

If a legacy Java service only sends a password without username support, it continues logging in as `default`. To switch to `svc_catalog`, the client must support `username + password`, and the driver/pool must pass both values properly.

## 7. Which permission dimensions does Redis ACL define?

An ACL user comprises:

```text
user <name>
    on|off
    password(s)
    command rules
    key patterns
    channel patterns
    optional selectors / advanced rules
```

Conceptual example:

```text
user svc_catalog
    on
    password: supplied by secret manager
    commands: GET, MGET, EXISTS, TTL
    keys: cache:catalog:*
    channels: none
```

This is a **permission model**, not single-command syntax. Subsequent sections translate it into actual ACL rules.

### 7.1. on/off status

- `on`: user is allowed to authenticate with matching credentials.
- `off`: user cannot perform new `AUTH` logins.
- A disabled user can retain preconfigured permissions for later re-enabling.
- Changing user state must account for **existing connections** and revocation plans.

### 7.2. Password rules

- `>password`: adds an accepted password for the user.
- `<password`: removes an existing password.
- `resetpass`: clears the password list and removes `nopass` status accordingly.
- `nopass`: requires no password; also clears configured passwords.
- `#hash` and `!hash` manage passwords as SHA-256 hashes per Redis ACL syntax (use only with an appropriate secret-management pipeline).

`ACL SETUSER` puts passwords into command arguments. In a shell, `>`/`<` also act as redirection operators. **Never paste real passwords into shell terminals/scripts or public logs.** Examples only illustrate syntax for a Redis CLI lab; production must go through a secret manager and protected workflows.

### 7.3. reset is not resetpass

- `resetpass`: affects passwords only.
- `resetkeys`: clears permitted key patterns.
- `resetchannels`: clears permitted channel patterns.
- `-@all` or `nocommands`: removes command permissions.
- `reset`: comprehensively resets the rule set per Redis user semantics, placing the user into a restricted state for deliberate reconfiguration.

Using `reset` when building an ACL from scratch in lab/automation reduces the risk of leftover rules from prior setups, but **never apply it to an active production user without a phased transition**.

## 8. Granting command permissions: precise allowlists over broad categories

ACL uses plus or minus signs:

```text
+get          Allow GET
+set          Allow SET
-mget         Deny MGET
+@read        Allow read category
+@write       Allow write category
-@all         Remove all commands
+@all         Allow all commands
```

View categories with:

```redis
ACL CAT
ACL CAT read
ACL CAT write
ACL CAT dangerous
```

### 8.1. Grant individual commands when possible

A catalog-reading service typically needs:

```text
+get +mget +exists +ttl +pttl
```

If only those five commands are needed, do not grant `+@all` or `+@read` first and subtract randomly, because categories can include many commands the service does not need.

### 8.2. Why is +@all -@dangerous still too broad?

Granting:

```text
+@all -@dangerous
```

can still allow many unintended read/write operations and module commands, since `+@all` includes module commands. Category contents also vary across versions and modules.

**Rule:** prefer an explicit command allowlist over broad grants plus denylists. `-@dangerous` does not replace key authorization or admin separation.

### 8.3. Command categories do not automatically grant module commands

Redis modules (e.g., Redis Search/JSON in relevant distributions) define separate commands; categories like `+@read` do not inherently cover all module commands. Check the version's command/module table and grant exact module command names when required.

Never use `+@all` to "quick-fix" `NOPERM` from a module.

### 8.4. Advanced subcommand permissions

Some commands have sensitive subcommands, such as config management. Supporting Redis ACL versions allow subcommand grants like `+config|get`, though you must test on the exact server version and ACL management tooling.

Even when `CONFIG GET` can be granted separately, never grant `CONFIG SET`/`CONFIG REWRITE` to regular services. Consider whether the app genuinely needs config introspection at all.

## 9. Restricting keys with patterns

ACL uses the syntax:

```text
~cache:catalog:*
~session:web:*
~app:tenant42:*
```

`~pattern` allows commands accessing keys matching a glob-style pattern. `~*` means all keys—typically far too broad for a service responsible for a single namespace.

### 9.1. Example: reader accessing catalog only

```text
commands: +get +mget +exists
keys: ~cache:catalog:*
```

Once authenticated:
- `GET cache:catalog:product:100` → permitted on command and key.
- `GET session:web:abc` → `NOPERM` because key is outside prefix.
- `SET cache:catalog:product:100 ...` → `NOPERM` because `+set` is absent.

**Both layers must pass:** command permitted **and** key matched. Granting `+get` alone does not allow all keys without a key pattern.

### 9.2. Multi-key commands

For:

```redis
MGET cache:catalog:product:1 cache:catalog:product:2
```

both keys must satisfy ACL, and `+mget` must be permitted.

If one key lies in `session:web:*`, the command typically fails with `NOPERM`. Never assume ACL pattern checks only the first key and skips subsequent ones.

### 9.3. ACL patterns are not a complete tenant-isolation mechanism

A prefix ACL helps, yet cannot isolate tenants across all data structures:
- A single Hash storing both tenant A and tenant B inside **the same key** cannot separate per-field access using standard `~prefix:*`.
- Redis modules/search may use separate queries/indexes requiring command/key semantics evaluation and tenant filtering.
- Lua/Functions can touch multiple keys in ways requiring code review.
- Never grant a broad key pattern if key names include user-controlled variables.

Key naming and data partitioning must accompany ACL; never treat prefixes as the sole barrier for sensitive data.

### 9.4. Read and write key patterns on Redis 7.0+

Redis ACL supports access-type patterns:

```text
%R~cache:catalog:*
%W~cache:catalog:*
%RW~cache:catalog:*
```

Meaning:
- `%R~...`: permits data-reading operations per Redis ACL semantics.
- `%W~...`: permits writing operations.
- `%RW~...`: equivalent to normal read/write `~...` permission.

Note that how Redis classifies "read" has nuances: some metadata or existence-check commands are not classified identically to `GET`. Thus, **test actual commands with `ACL DRYRUN`** on the target version rather than guessing permissions from command names.

## 10. Pub/Sub channel patterns and send/receive boundaries

Since Redis 6.2, ACL can restrict channels:

```text
&events:catalog:*
&notifications:order:*
```

A user utilizing Pub/Sub needs **both command permissions** and **matching channels**:

```text
+publish +subscribe
&events:catalog:*
```

### 10.1. Do not forget resetchannels

A user reading keys only and **not using Pub/Sub** should have no channel permissions. Explicitly in ACL config:

```text
resetchannels
```

Removes previously granted channel permissions. If a user needs Pub/Sub, use `resetchannels` first and then grant only permitted channels.

### 10.2. Default differences across versions

Redis 6.2 had compatibility behavior with Redis 6.0 regarding channel permissions of **new users**; Redis 7.0 changed `acl-pubsub-default` toward restricting new channels.

**Never rely on default behavior for security.** Explicitly configure `resetchannels`, grant `&pattern` per user, inspect `ACL GETUSER`, and run real tests.

### 10.3. PSUBSCRIBE needs separate verification

In ACL, `PSUBSCRIBE` follows channel-pattern matching rules that differ slightly from `SUBSCRIBE`/`PUBLISH`. A pattern subscription may require a **literal match against the granted pattern**, not merely channel-set overlap.

Therefore:
- Test `SUBSCRIBE events:catalog:changed`.
- Test `PUBLISH events:catalog:changed ...`.
- Test `PSUBSCRIBE events:catalog:*` against the ACL pattern.
- Never grant `&*` just to avoid errors for a worker listening to a few channels.

## 11. Creating a new user: restricted by default and cumulative ACL SETUSER

A nonexistent user created via `ACL SETUSER` normally starts in a restricted state: no command/key permissions and unable to authenticate until enabled and given suitable credentials.

Lab example:

```redis
ACL SETUSER svc_new
ACL GETUSER svc_new
```

The new user may appear `off` with no operational permissions.

### 11.1. ACL SETUSER applies incrementally

Two commands:

```redis
ACL SETUSER svc_new +get
ACL SETUSER svc_new +set
```

generally produce **both** `+get` and `+set` permissions on the user—the second command does not overwrite the first.

Similarly, adding `~session:*` after `~cache:*` may allow both prefixes. This is a common bug when automation "updates ACLs" without resetting prior privileges.

### 11.2. Reset to create a deterministic contract

When working on an allowed lab/dedicated user:

```redis
ACL SETUSER svc_new reset
```

Then configure the user to the full contract. In production, ACL changes must follow a **migration with rollback**, as `reset` can immediately strip active clients' privileges.

### 11.3. Never modify another user just to test

Even on a shared Redis lab, never alter users managed by another team/class. Create your own lab username and demo keys, and clean up strictly within your authorized scope after the lesson.

## 12. Lab A — Read-only user for the catalog namespace

**Prerequisites:** Redis OSS 7+ running in an isolated lab with a dedicated admin account holding ACL management rights. Passwords below are **learning placeholders**, never real secrets. Run only in an **interactive `redis-cli` over a secure connection**; when using a shell, handle `>` characters and shell security policies appropriately.

### 12.1. Define the contract before granting privileges

The `catalog-reader` application needs to:

- Read `cache:catalog:*` keys.
- Read single or multiple keys via `GET`/`MGET`.
- Check existence or TTL.
- Execute `PING` for health checks if designed to do so.
- Must not run `SET`, `DEL`, or `FLUSHDB`.
- Must not read `session:*`, `payment:*`.
- Does not use Pub/Sub.
- Must not alter ACLs, configs, or topology.

Build the ACL from the contract; never start from `+@all`.

### 12.2. Command to create the user in the Redis lab

In a **dedicated admin session**:

```redis
ACL SETUSER svc_catalog_reader reset on >LAB_ONLY_CHANGE_ME_TO_RANDOM_SECRET ~cache:catalog:* resetchannels +ping +get +mget +exists +ttl +pttl
```

Meaning of rule order:
- `reset` removes old privileges to avoid accidental accumulation.
- `on` enables the user.
- `>...` sets a placeholder password to be replaced by a random secret in an actual lab.
- `~cache:catalog:*` permits only matching keys.
- `resetchannels` removes channel permissions.
- `+ping +get ...` grants strictly the listed commands.

**Never run this command to modify a user currently serving production traffic.** `reset` strips permissions immediately, and placing passwords in command strings risks exposure in command histories/monitors without safeguards.

### 12.3. Checking permissions with ACL DRYRUN

In the **admin session** (Redis 7.0+):

```redis
ACL DRYRUN svc_catalog_reader GET cache:catalog:product:42
ACL DRYRUN svc_catalog_reader MGET cache:catalog:product:42 cache:catalog:product:43
ACL DRYRUN svc_catalog_reader GET session:web:token42
ACL DRYRUN svc_catalog_reader SET cache:catalog:product:42 changed
ACL DRYRUN svc_catalog_reader FLUSHALL
```

Expected **privilege** outcomes, independent of key existence:

| Simulated command | Expected privilege | Why |
| --- | --- | --- |
| `GET cache:catalog:product:42` | Allow | Has `+get` and matches pattern |
| `MGET` two catalog keys | Allow | Has `+mget` and all keys match pattern |
| `GET session:web:token42` | Deny | Key outside prefix |
| `SET cache:catalog:product:42 ...` | Deny | Missing `+set` |
| `FLUSHALL` | Deny | Missing command permission |

`ACL DRYRUN` simulates permissions and **does not execute** `SET` or `FLUSHALL`. This is a safer way to run negative tests than executing dangerous commands on an account with live data.

### 12.4. Testing as the reader user in a new connection

On a **separate lab connection**, authenticate:

```redis
AUTH svc_catalog_reader LAB_ONLY_CHANGE_ME_TO_RANDOM_SECRET
PING
GET cache:catalog:product:42
```

If the key does not exist yet, `GET` may return `(nil)`, which is a **valid read command result**, distinct from `NOPERM`.

When using this connection to verify, avoid invoking intentionally ungranted commands unless running controlled negative tests. Never use the same admin connection to draw conclusions about reader privileges.

### 12.5. Key principle to remember

**A user with `+get` but without `~prefix:*` cannot read that key; a user with `~prefix:*` without `+get` cannot read it either.** Least privilege is the intersection of multiple privilege layers.

## 13. Lab B — Cache writer restricted to modifying its namespace

A cache writer may need:
- `GET` to read current state.
- `SET` to create and update cache entries.
- `DEL` to invalidate cache entries.
- `EXPIRE`/`TTL` to manage lifecycle.
- No privileges extending into `session:*` or altering Redis config.

### 13.1. Creating a dedicated writer user

In the Redis lab:

```redis
ACL SETUSER svc_catalog_writer reset on >LAB_ONLY_WRITER_RANDOM_SECRET ~cache:catalog:* resetchannels +ping +get +set +del +expire +ttl
```

This command permits `DEL` on keys under the cache prefix. Therefore, maintain clear **namespace ownership** and never place irrecoverable primary data under the same prefix if the service is untrusted.

### 13.2. Testing allowed commands

```redis
ACL DRYRUN svc_catalog_writer SET cache:catalog:product:42 value
ACL DRYRUN svc_catalog_writer GET cache:catalog:product:42
ACL DRYRUN svc_catalog_writer EXPIRE cache:catalog:product:42 600
ACL DRYRUN svc_catalog_writer DEL cache:catalog:product:42
```

These simulated commands are permitted if the user is configured properly.

### 13.3. Testing disallowed commands

```redis
ACL DRYRUN svc_catalog_writer GET payment:order:42
ACL DRYRUN svc_catalog_writer SET session:web:42 token
ACL DRYRUN svc_catalog_writer CONFIG SET maxmemory 1048576
ACL DRYRUN svc_catalog_writer FLUSHDB
ACL DRYRUN svc_catalog_writer ACL SETUSER default on
```

Expect all of them to be denied because commands and/or keys fall outside the contract.

**Never run real `CONFIG SET`/`FLUSHDB` to test this user.** `ACL DRYRUN` is a safety requirement of this lab.

### 13.4. Why not reuse the reader user for writing?

Adding `+set` to `svc_catalog_reader` lets any leaked reader credential mutate the catalog cache. Separating the two users ensures:
- Read-only services genuinely cannot write.
- Independent rotation/revocation by function.
- Clear username attribution in logs.
- More flexible connection and network restriction policies.
- Avoidance of gradual privilege creep over time.

## 14. Lab C — Rate limiter privileges do not equal admin privileges

A rate limiter typically uses a windowed key:

```text
rate:login:{user42}:2026-11-29T10:00
```

In a simple variant:
- `INCR` counts.
- `EXPIRE` sets expiry.
- `GET` or `TTL` checks state.

A lab ACL:

```redis
ACL SETUSER svc_rate_limiter reset on >LAB_ONLY_RATE_RANDOM_SECRET ~rate:login:* resetchannels +ping +incr +expire +get +ttl
```

### 14.1. Watch out for flow atomicity

A production rate limiter may require Lua scripts or transactions to coordinate `INCR` and `EXPIRE` cleanly, yet **that does not mean `+eval` should be granted broadly** to every application.

When using Lua or Redis Functions:
1. Identify the exact commands invoked by the script.
2. Check how ACL validates scripts/functions in your Redis version.
3. Restrict key namespaces and access scope within the script.
4. Test forbidden keys/commands.
5. Consider deploying dedicated components/functions with clear security contracts.

### 14.2. Never use `KEYS *` to count user requests

`KEYS *` scans the keyspace and can block large datasets; production rate limiters do not need this privilege. Never grant `+keys`/`+scan` to a request-handling user just for a quick debug session.

### 14.3. When data requires durability

Rate limits can be rebuilt, whereas duplicate-payment markers or token revocations carry different risks. Classify data before allowing eviction/TTL or sharing namespaces. ACL limits access; **it does not turn Redis into storage with absolute durability**.

## 15. Lab D — Pub/Sub users scoped strictly to required channels

Suppose one service sends catalog notifications and one worker only receives them:

```text
events:catalog:changed
events:catalog:deleted
```

We can separate publisher and subscriber.

### 15.1. Publisher permitted only to send

```redis
ACL SETUSER svc_catalog_pub reset on >LAB_ONLY_PUB_RANDOM_SECRET resetchannels &events:catalog:* +ping +publish
```

### 15.2. Subscriber permitted only to subscribe

```redis
ACL SETUSER svc_catalog_sub reset on >LAB_ONLY_SUB_RANDOM_SECRET resetchannels &events:catalog:* +ping +subscribe +unsubscribe
```

Neither user **needs key patterns** because the example only uses Pub/Sub without `GET`/`SET`. If the worker also needs to read keys, add only the exact commands and namespace rather than granting `~*`.

### 15.3. Checking channels

```redis
ACL DRYRUN svc_catalog_pub PUBLISH events:catalog:changed "lab-event"
ACL DRYRUN svc_catalog_pub PUBLISH events:payments:paid "lab-event"
ACL DRYRUN svc_catalog_sub SUBSCRIBE events:catalog:changed
ACL DRYRUN svc_catalog_sub PUBLISH events:catalog:changed "lab-event"
```

Expect the publisher cannot send to the payments channel, and the subscriber cannot publish. Tests for `PSUBSCRIBE` must verify the exact literal pattern permitted, as covered in the channel ACL section.

### 15.4. Pub/Sub does not provide durability

Even with proper ACLs, Pub/Sub delivers messages without a durable queue's backlog/ACK/replay. For events requiring guaranteed processing, use Streams/brokers/transactional outbox with appropriate durability guarantees, and assign dedicated ACLs to that data flow.

## 16. Separating admin and observability permissions from applications

There are at least three operational roles (plus break-glass):

| Role | Duties | Target privileges |
| --- | --- | --- |
| **Service runtime** | `GET`/`SET`/`XADD`/`ZADD` per business logic | Key prefixes and commands matching needs |
| **Metrics collector** | `INFO`/`CLIENT INFO` as needed | Read-only observability commands, no key/config edits |
| **Redis operator** | Manage ACLs, backups, failover, settings | Dedicated admin account, restricted network, audited |
| **Break-glass** | Recovery when admin/auth fails | Independent credential, strictly protected, dual-control when needed |

### 16.1. Metrics account needs no key-modification rights

Conceptual example:

```redis
ACL SETUSER svc_redis_metrics reset on >LAB_ONLY_METRICS_RANDOM_SECRET resetchannels +ping +info
```

`INFO` can expose metadata/infrastructure details, so grant it only to trusted collectors. Some exporters also require `CLIENT LIST`, `CONFIG GET`, `CLUSTER INFO`, or `SLOWLOG`; **do not grant them broadly by default**. List the exact commands the exporter calls, verifying against version and policy.

### 16.2. Admins do not share users with APIs

An app account holding `+acl`, `+config`, `+flushall`, `+replicaof`, or `+cluster` admin rights can turn a coding bug into a Redis-wide outage.

Use separate identities for admin tasks, audit them, and restrict network access. For every sensitive privilege, track who requested it, scope, time, approval, and rollback method.

### 16.3. Never turn a test user into a temporary admin

When encountering `NOPERM`, never do:

```text
ACL SETUSER svc_catalog_reader +@all ~*
```

to "investigate the error." Instead:
1. Identify the denied command/key/channel.
2. Check if it belongs to the service's legitimate function.
3. If legitimate, propose the corresponding minimal rule.
4. Run `ACL DRYRUN` and integration tests.
5. Apply via reviewed config/IaC.

## 17. ACL GETUSER, ACL LIST, ACL USERS, and WHOAMI

Common inspection commands:

```redis
ACL USERS
ACL GETUSER svc_catalog_reader
ACL LIST
ACL WHOAMI
```

### 17.1. ACL USERS

Lists usernames. It **does not show** which permissions each user has or which credentials are active.

### 17.2. ACL GETUSER

Returns a user's rule set: state, password hashes, command permissions, key patterns, and channel patterns.

**Never output verbatim to public dashboards** because the output reveals security layout, usernames, key namespaces, or password hash metadata; hashes are not plaintext, yet remain controlled metadata.

### 17.3. ACL LIST

Lists ACL users in rule format. Used when auditing user count, broad grants like `+@all`/`~*`/`&*`, `nopass` users, or `off` state.

An audit record can store only:
- Protected role/name or ID.
- Whether `nopass` is present.
- Whether `+@all` is present.
- Count of permitted commands/patterns.
- Review date and owner.

There is no need to write all key patterns or password hashes into application logs.

### 17.4. ACL WHOAMI

Returns the user bound to the connection, if the caller is permitted to run that introspection command. Useful in a Redis lab to confirm the connection authenticated as the intended user.

If `ACL WHOAMI` is disallowed, `NOPERM` does not mean `AUTH` failed; the service can still operate `GET` per contract.

### 17.5. Do not grant introspection to every runtime

A service performing only `GET`/`SET` rarely needs `ACL LIST`/`GETUSER`/`USERS`. Keep ACL inspection inside admin/CI pipelines rather than exposing user/permission details via public endpoints.

## 18. ACL DRYRUN: testing permissions without side effects

`ACL DRYRUN username command [arg ...]` (Redis 7.0+) simulates a user executing a command. It is a vital tool to **verify both positive and negative permissions**.

### 18.1. Example permission matrix

```redis
ACL DRYRUN svc_catalog_reader GET cache:catalog:product:1
ACL DRYRUN svc_catalog_reader MGET cache:catalog:product:1 cache:catalog:product:2
ACL DRYRUN svc_catalog_reader GET payment:order:1
ACL DRYRUN svc_catalog_reader SET cache:catalog:product:1 value
ACL DRYRUN svc_catalog_reader CONFIG REWRITE
ACL DRYRUN svc_catalog_writer SET cache:catalog:product:1 value
ACL DRYRUN svc_catalog_writer SET session:web:1 token
ACL DRYRUN svc_catalog_sub SUBSCRIBE events:catalog:changed
```

### 18.2. DRYRUN is not a performance or business test

`ACL DRYRUN` verifies only **whether it is permitted**. It does not:
- Execute `GET` to check if a key exists.
- Write `SET` data.
- Test business idempotency.
- Accurately simulate side effects of scripts/modules along every execution path.
- Prove TLS or secret rotation is configured properly.
- Guarantee permissions on other Redis Cluster nodes match.

After `DRYRUN`, positive integration tests with a **real client** in a controlled environment remain necessary.

### 18.3. Building automated tests from the contract

A test manifest (not an extra file added to the module) can be expressed as a table:

| User | Command | Key/channel | Expected |
| --- | --- | --- | --- |
| `svc_catalog_reader` | GET | `cache:catalog:x` | Allow |
| `svc_catalog_reader` | GET | `session:web:x` | Deny |
| `svc_catalog_reader` | SET | `cache:catalog:x` | Deny |
| `svc_catalog_writer` | SET | `cache:catalog:x` | Allow |
| `svc_catalog_writer` | FLUSHALL | No key needed | Deny |
| `svc_catalog_pub` | PUBLISH | `events:catalog:changed` | Allow |
| `svc_catalog_pub` | PUBLISH | `events:payments:paid` | Deny |

When upgrading Redis/Jedis/module versions, re-run tests. A change in ACL configuration or command behavior can block legitimate functionality or over-grant privileges.

## 19. ACL LOG: detecting authentication errors and permission denials

Redis provides:

```redis
ACL LOG
ACL LOG 10
```

This command helps investigate denied events such as authentication failures or unpermitted commands/keys/channels.

### 19.1. What is ACL LOG used for?

An entry can contain fields such as:
- Reason: `auth`/`key`/`command`/`channel` or related reason categories.
- User or attempted auth identity.
- Related command.
- Client address and client name.
- Timestamp/repeat count.

Exact fields depend on the Redis version. `ACL LOG` is an **in-Redis audit buffer**, not a long-term immutable log-retention solution.

### 19.2. Never record secrets or sensitive keys

Log metadata can include client addresses, usernames, and commands/keys/channels. Never paste raw `ACL LOG` output into public tickets, shared app log files, or metrics systems with per-key labels.

To keep history, forward events to an appropriately protected audit system, truncate/redact sensitive fields, and enforce retention limits.

### 19.3. How to handle a post-deploy NOPERM spike

Suppose a new service uses `svc_catalog_reader` and hits `NOPERM` on `MGET`:
1. Verify whether the service truly needs `MGET` or can use `GET`.
2. If valid, review current ACL and key patterns.
3. Reproduce with `ACL DRYRUN`.
4. Apply the exact reviewed allowlist.
5. Re-check `ACL LOG` and application metrics after rollout.

Never immediately escalate the user to `+@all`.

### 19.4. ACL LOG RESET mutates state

`ACL LOG RESET` clears the event buffer. **Do not run it during an active incident investigation** or before evidence is collected per procedure. Collectors generally only need read access, not log-reset rights.

## 20. Authentication/authorization errors and how to identify them

| Error | Common meaning | What to check |
| --- | --- | --- |
| `NOAUTH Authentication required.` | Connection unauthenticated where auth is required | Does client send AUTH/HELLO, is `default` user protected |
| `WRONGPASS invalid username-password pair or user is disabled.` | Wrong user/password or user is `off` | Secret/version, username, state, rotation window |
| `NOPERM this user has no permissions to run ...` | Authenticated user blocked from running command | Command allowlist, ACL categories |
| `NOPERM ... keys ...` | Command allowed, yet key violates pattern | Key naming, hash tag, ACL key rules |
| `NOPERM ... channels ...` | Pub/Sub channel not granted | `&pattern`/`resetchannels` and command |
| `READONLY You can't write ...` | Write sent to replica or endpoint changed role | Replication/Sentinel/Cluster routing |
| `MISCONF` | Redis blocks writes due to persistence/config like RDB/AOF | `INFO persistence`, logs, `stop-writes-on-bgsave-error` |
| `NOREPLICAS` | Primary lacks enough healthy replicas per policy | Replication links, `min-replicas` config |
| `CLUSTERDOWN` | Node treats Cluster as failed | `CLUSTER INFO`, slot coverage, majority |
| TLS handshake error | Invalid transport/cert/hostname/port | CA, TLS policy, endpoint, server cert |
| Connection refused/timeout | Network or process not ready | DNS, firewall, port, Redis health |

### 20.1. Wrong AUTH differs from NOPERM

`WRONGPASS` happens during authentication. `NOPERM` happens **after identity is established**, when a command/key/channel is disallowed.

In Java, distinguish:
- `AuthenticationError` → credential/config/rotation.
- `PermissionError` → ACL contract or application exceeding scope.
- `TransportError` → network/TLS.
- `RedisCluster`/`Sentinel` error → topology/role.
- Timeout after a write command → outcome may be unknown; never blindly retry non-idempotent commands.

### 20.2. "Has password" yet still gets NOAUTH

A service may have the right secret, yet:
- Sends the password to the wrong host/port.
- Fails to send `AUTH` during a new connection's handshake.
- Client supports only single-argument auth while the server moved to named ACL users.
- Credentials are changing mid-rolling-restart.
- Sentinel connection is mistaken for the Redis data endpoint.

Do not conclude the server "forgot the password" from one error.

### 20.3. Keep secrets out of error logs

Never log full URIs `redis://username:password@host` or raw `AUTH` commands when handling exceptions. Some client exceptions embed endpoints and connection settings; apply secret redaction before emitting telemetry.

## 21. Plan for migrating from default to named users

A safe migration must support **rollout without mass connection drops** and provide a fallback if the system uses previously unnoticed commands.

### Phase 1. Map all clients

List (via inventory and authorized observation):
- Java APIs/backends.
- Batch/worker/cron jobs.
- Cache warmers and Stream consumers.
- Redis exporters/monitoring.
- Admin automation/backups.
- Replication and Sentinel credentials.
- Redis Cluster nodes/clients.
- Third-party services connecting directly.

For each component record:
- Owner.
- Redis address and topology.
- Current username (`default` or another user).
- Exact commands and keys/channels used.
- Secret delivery/rotation mechanism.
- SLO and rollback plan.

### Phase 2. Design named users

Do not create one generic `app` user for all. Separate:
- `svc_catalog_reader`.
- `svc_catalog_writer`.
- `svc_session`.
- `svc_rate_limiter`.
- `svc_redis_metrics`.
- `redis_operator`.
- Separate accounts for replication/Sentinel if topology requires them.

### Phase 3. Create and test new users

In a test environment:
1. Define ACL rules starting from a restricted state.
2. Supply long/random secrets via secret manager.
3. Inspect `ACL GETUSER` (limiting metadata exposure).
4. Run positive/negative `ACL DRYRUN`.
5. Test all workflows with a real Java client.
6. Check modules, multi-key operations, Lua, and Pub/Sub if used.
7. Test new connections, reconnects, and failover.

### Phase 4. Roll out applications

- Deploy new usernames/secrets service by service.
- Keep the old account during a controlled compatibility window.
- Monitor auth success, `WRONGPASS`, `NOPERM`, and latency.
- Confirm no new/running services depend on `default`.
- Test connections during restart/failover, not just open connections.

### Phase 5. Restrict and then disable default

Only after all clients have migrated:
- Verify admin and break-glass accounts via **new connections**.
- Verify Secret Manager/IaC/ACL persistence.
- Confirm a concrete rollback plan.
- Close `default` privileges on an approved schedule.
- Check/close old connections still authenticated as `default` if security requires.
- Monitor `NOPERM`/`WRONGPASS` and production impact.

**Never do the reverse:** disable `default` first and then ask which services were using it.

## 22. Zero-downtime password rotation

Redis ACL allows **multiple valid passwords for the same user** during a brief window, enabling overlapping secret rotation.

### 22.1. Two-password workflow (conceptual)

Suppose `svc_catalog_reader` uses an old secret and needs rotation:

1. Generate a new high-entropy secret in the secret manager.
2. Add the new secret to the user, **temporarily keeping the old secret**.
3. Verify the client can `AUTH` with the new secret over a new connection.
4. Deploy/configure all clients to switch to the new secret.
5. Wait for old connection pools to recycle; verify across all services/regions.
6. Remove the old secret only after confirming no client still needs it.
7. Monitor `WRONGPASS`, `NOPERM`, and reconnects; maintain a rollback plan.

Illustrative Redis ACL syntax **in a Redis CLI lab**:

```redis
ACL SETUSER svc_catalog_reader >LAB_ONLY_NEW_RANDOM_SECRET
ACL SETUSER svc_catalog_reader <LAB_ONLY_OLD_RANDOM_SECRET
```

Note: these represent **two different points in time** during rotation, not two commands run back-to-back in a live system. Use placeholders to learn rules; never use secrets printed in documentation.

### 22.2. Why not use resetpass immediately in step one?

`resetpass` removes the old password, causing new connections from un-rolled-out apps to fail. If an organization forbids overlap, use a dedicated simultaneous-cutover and rollback workflow.

### 22.3. Password rotation does not immediately revoke live sessions

When removing the old password, Redis may still hold previously authenticated connections. If the goal is **emergency revocation** (credential compromise), evaluate closing that user's connections.

Admin command `CLIENT KILL USER ...` can sever connections, though this is disruptive and may require re-auth; run it only per an approved incident runbook.

### 22.4. Post-rotation verification

- All services open new connections using the new credential.
- No abnormal `WRONGPASS` spikes.
- The user retains exact command/key/channel ACLs.
- Old secrets are revoked in both Redis and the secret store.
- Login/reconnect works across Redis Cluster/Sentinel.
- No secret copies remain in logs, config dumps, or repos.

## 23. Revoking user access: off, DELUSER, and live connections

There are multiple levels of revocation:

| Mechanism | Impact | Notes |
| --- | --- | --- |
| Remove command permission | User can still AUTH, yet gets `NOPERM` on command | Can affect current connections immediately |
| `ACL SETUSER name off` | Prevents new AUTH logins for that user | Does not inherently close existing connections |
| Remove password via `<old` | Old password no longer works for new AUTH | Existing connections may stay active |
| `ACL DELUSER name` | Deletes named user; can disconnect user's connections | Never use on `default` |
| `CLIENT KILL USER name` | Actively disconnects the user's connections | Can cause timeouts/unknown write outcomes |

### 23.1. Common incident-handling mistake

Suspecting `svc_catalog_writer` credentials leaked, an operator runs:

```redis
ACL SETUSER svc_catalog_writer off
```

and assumes no connections retain write access. Redis may keep connections authenticated before the user was turned off. For emergency isolation, **inspect active clients and revoke connections** per the runbook.

### 23.2. Never try to delete the default user

`default` is a special user; Redis forbids deleting it like ordinary named users. To eliminate unauthenticated access, **configure `default`'s permissions/status properly**, never treating `ACL DELUSER default` as a standard operation.

### 23.3. Every revocation decision impacts business flows

If a service sent `INCR`/`XADD` and the connection is killed before receiving the reply, the outcome can be **unknown**. Upon recovery:
- Never automatically retry non-idempotent commands.
- Log the request ID and uncertain status.
- Reconcile against authoritative data sources.
- Establish new connections with verified credentials.
- Never use an admin account to bypass application errors.

## 24. Persisting ACLs: redis.conf, aclfile, and restarts

`ACL SETUSER` modifies **running** ACLs. Without syncing the configuration source, a restart can revert permissions to the old config. Redis OSS has two primary models:

- Defining `user name ... rules ...` lines in `redis.conf`. `CONFIG REWRITE` can save current configuration if deployment and write permissions permit.
- Using an external file via `aclfile /etc/redis/users.acl`. `ACL SAVE` writes current ACLs to the configured file; `ACL LOAD` reloads from the file.

Do not use both as competing ACL user sources on the same server.

### 24.1. Example configuration line

```conf
user svc_catalog_reader on >LAB_ONLY_REPLACE_ME ~cache:catalog:* resetchannels +ping +get +mget +exists +ttl
```

Syntax illustration only; **never write real production passwords into Git or unprotected manifests**. Files containing password hashes also require restricted read permissions.

### 24.2. Do not confuse ACL SAVE with CONFIG REWRITE

```redis
ACL SAVE
ACL LOAD
```

- `ACL SAVE` saves only when Redis is configured with an **`aclfile`**; if absent or unwritable, the command can fail.
- `CONFIG REWRITE` **does not automatically invoke `ACL SAVE`** in `aclfile` mode.
- `ACL LOAD` can change many users' permissions immediately; never run it as a harmless test in production.
- On Kubernetes, config sources may be ConfigMaps/Secrets/Helm; editing inside a container does not survive pod recreation.
- Redis Cloud/Redis Software may disallow these mutation commands, requiring control-plane management.

### 24.3. Verify persistence before rollout

1. An admin/break-glass user logs in successfully on a **new connection**.
2. ACLs match managed files/IaC/control plane.
3. Replicas, Sentinel, and Cluster nodes hold proper credentials.
4. Restart/reconnect tested in staging.
5. Config backup and rollback plan exist.
6. No passwords/hashes/sensitive keys printed in CI logs.

## 25. Secret management and TLS

Redis can generate random passwords via:

```redis
ACL GENPASS 256
```

The returned value is a **real secret**. Run only in a protected admin session and store output in a secret store; never share in public tickets/chats.

### 25.1. Risks to address

| Practice | Risk | Alternative |
| --- | --- | --- |
| Hardcoding passwords in Java | Leaks via source, JARs, build logs | Secret manager/runtime config |
| Sharing URIs with passwords | Leaks in application logs | Separate fields and redaction |
| Typing `redis-cli -a realpassword` on shared shells | Process args/shell history | Secure prompt/secret injection workflow |
| Sharing one secret across all services | Wide blast radius | Named users, dedicated secrets |
| Omitting TLS on untrusted networks | Exposes `AUTH`/payloads | TLS with CA and hostname verification |
| Skipping certificate verification | MITM/wrong-endpoint risk | Proper truststore |
| Deleting old password before rollout completes | Mass `WRONGPASS` | Overlapping rotation, test new connections |

### 25.2. TLS does not replace ACL

TLS secures **transport/server identity**; ACL governs **commands/keys/channels**. Never substitute one layer for the other.

### 25.3. Environment variables are an example, not an absolute security model

Environment variables can leak via debugging/process introspection in some environments. For production, prefer secret stores and harden host/container access. Never log `REDIS_PASSWORD` or emit raw Redis URIs into telemetry.

## 26. Java/Jedis: connecting with a named user

The example below uses Jedis APIs with `DefaultJedisClientConfig` and constructor `Jedis(host, port, clientConfig)`; verify your dependency version before applying. The Redis endpoint is assumed to **have TLS enabled**.

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisClientConfig;

public final class LeastPrivilegeRedisReader {
    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing config: " + key);
        }
        return value;
    }

    public static void main(String[] args) {
        String host = required("REDIS_HOST");
        int port = Integer.parseInt(required("REDIS_PORT"));
        String username = required("REDIS_USER");
        String password = required("REDIS_PASSWORD");

        JedisClientConfig config = DefaultJedisClientConfig
            .builder()
            .user(username)
            .password(password)
            .ssl(true)
            .connectionTimeoutMillis(2000)
            .socketTimeoutMillis(2000)
            .build();

        // Production: CA/truststore and certificate/hostname verification.
        try (Jedis jedis = new Jedis(host, port, config)) {
            String result = jedis.get("cache:catalog:product:42");
            System.out.println(result == null ? "cache miss" : "cache hit");
        }
    }
}
```

### 26.1. Do not call AUTH on every request

When configured with username/password, the driver performs authentication/handshake on **new connections**. Do not issue raw `AUTH` on every HTTP request.

### 26.2. TLS API depends on Jedis version

Newer Jedis versions recommend `SslOptions` over `ssl(true)`; the code here illustrates a common API. Use an appropriate truststore/CA, and **never disable hostname/certificate verification** to fix TLS errors.

### 26.3. Connection initialization commands also have ACL requirements

The driver may invoke `HELLO`, `PING`, `CLIENT SETNAME`/`CLIENT SETINFO` depending on version and config. If connection startup fails with `NOPERM`, inspect which command is genuinely needed and grant a narrow subcommand like `+client|setname` when appropriate; never open `+@all`.

### 26.4. Never auto-escalate privileges on error

When receiving `WRONGPASS` or `NOPERM`:
- Fail closed and trigger the runbook.
- Never fall back to `default` admin.
- Never log credentials or URIs containing secrets.
- Never retry non-idempotent `INCR`/`XADD` after timeout without reconciliation.

## 27. Transactions, Lua, Functions, and module commands

### 27.1. MULTI/EXEC still checks privileges

```redis
MULTI
SET cache:catalog:product:42 "value"
EXPIRE cache:catalog:product:42 600
EXEC
```

A user running transactions may need `+multi +exec +discard` along with `+set +expire` and appropriate key patterns. `MULTI` does not let inner commands bypass ACL.

### 27.2. EVAL and scripts require review

Do not grant `+eval`/`+evalsha` to a service that only `GET`s cache unless truly needed. For Lua:
- Identify every command the script executes.
- Check keys passed via `KEYS`/`ARGV`.
- Apply Redis ACL policy per server version.
- Test denied cases.
- Limit CPU/runtime to avoid script blocking and DoS.

### 27.3. Functions and modules are code-deployment privileges

`FUNCTION LOAD`, `MODULE LOAD`, `CONFIG SET`, and server-control commands belong strictly to operational accounts. If an app only needs `FCALL`/`FCALL_RO` or a Redis Search/JSON command, allow the exact command and key/data contract; never use `+@all` to dodge `NOPERM`.

### 27.4. Key patterns do not isolate fields in a shared Hash

A single Hash `tenant:all:profiles` holding fields for many tenants cannot be isolated per field via a key ACL pattern. Design the key model, tenant separation, and access controls at the proper layer.

## 28. Replication, Sentinel, and Cluster have separate credentials

### 28.1. Replica → primary

A Redis replica authenticates to the primary to synchronize. Configuration may use `masteruser`/`masterauth` with a dedicated user granted replication commands, such as `+psync +replconf +ping` on supporting Redis versions. Never reuse the catalog service credential for replication.

### 28.2. Sentinel → Redis data nodes

Sentinel can configure:

```conf
sentinel auth-user mymaster sentinel-redis-user
sentinel auth-pass mymaster LAB_ONLY_SENTINEL_SECRET
```

This credential lets Sentinel monitor/coordinate Redis nodes—**distinct from** the credential clients use to query Sentinel and the credential apps use to connect to data Redis. Drivers and Sentinel must each be configured properly.

### 28.3. Protecting Sentinel's internal channel

Sentinel uses the channel:

```text
__sentinel__:hello
```

to exchange discovery/topology data. Application users **must never publish or subscribe** to this channel; broad privileges could allow forged Sentinel messages and redirect/disruption risks.

A Sentinel user receives narrow channel access:

```text
resetchannels &__sentinel__:hello
```

Sentinel's command list may include `+ping`, `+info`, `+role`, `+multi`, `+exec`, `+subscribe`, `+publish`, plus specific required `CLIENT`/`CONFIG`/`SCRIPT`/`REPLICAOF` subcommands. Take the exact list from Redis Sentinel docs for your version; never grant `+@all`.

### 28.4. Java → Sentinel and Java → Redis are two auth paths

A Sentinel-aware Java client may need username/password/TLS **for Sentinel endpoints** and a separate set **for Redis data nodes**. Do not mix both endpoint types or assume an app user should have Sentinel admin rights.

### 28.5. Redis Cluster must sync ACLs across every node

If a user exists only on primary A, after `MOVED`/reshard/failover the client may connect to primary B and receive `WRONGPASS` or `NOPERM`.

- Provision matching usernames/secrets/rules on every node that can receive connections.
- Test primary/replica and reconnect/reshard.
- Watch for ACL drift during rolling updates.
- Protect the cluster bus/private network separately: client ACLs do not replace node-to-node security.

## 29. Managed Redis: RBAC and the control plane

Redis Cloud/Redis Software may disallow running `ACL SETUSER`, `ACL SAVE`, `ACL LOAD`, or `ACL LOG` directly as in Redis OSS. Creating users/roles must go through the provider's management console/API; transaction/module permissions may also differ.

Proper workflow:
1. Identify the actual product/server version.
2. Read the official RBAC/API docs.
3. Create users via the supported control plane.
4. Grant only required commands/keys/channels where features allow.
5. Verify permissions with a real Java client.
6. Never hand super-admin credentials to an app merely because direct ACL commands are restricted.

## 30. Comprehensive lab — testing AUTH and least privilege

Practice only on an **isolated Redis OSS 7+ lab** with a separate admin account and no real data. Never alter `default` in shared environments.

### 30.1. Inspecting current configuration

From an administrator connection:

```redis
ACL USERS
ACL GETUSER default
ACL CAT read
ACL CAT write
```

Note whether `default` is `on/off`, has `nopass`, or has `+@all`/`~*`/`&*`. Never take screenshots exposing password hashes or sensitive key patterns.

### 30.2. Creating a read-only lab user

```redis
ACL SETUSER svc_acl_lab reset on >LAB_ONLY_READER_SECRET ~demo:acl:catalog:* resetchannels +ping +get +mget +exists +ttl
```

The password is a lab placeholder; never use that literal string to protect real data.

### 30.3. Side-effect-free positive and negative tests

```redis
ACL DRYRUN svc_acl_lab GET demo:acl:catalog:42
ACL DRYRUN svc_acl_lab MGET demo:acl:catalog:42 demo:acl:catalog:43
ACL DRYRUN svc_acl_lab GET demo:acl:session:42
ACL DRYRUN svc_acl_lab SET demo:acl:catalog:42 wrong
ACL DRYRUN svc_acl_lab FLUSHALL
ACL DRYRUN svc_acl_lab CONFIG SET maxmemory 1048576
```

The first two are allowed; the latter four must be rejected per contract. `ACL DRYRUN` **does not execute** `SET`, `FLUSHALL`, or `CONFIG SET`.

### 30.4. Testing over a separate connection

Admin creates a test key with TTL:

```redis
SET demo:acl:catalog:42 "lab-value" EX 120
```

New lab client:

```redis
AUTH svc_acl_lab LAB_ONLY_READER_SECRET
GET demo:acl:catalog:42
```

If the key expires between commands, `GET` may return nil; **a cache miss differs from `NOPERM`**. Never test against keys containing production sessions/tokens.

### 30.5. Reading ACL LOG and cleaning up properly

Admin can inspect:

```redis
ACL LOG 10
```

When cleaning up, remove only **the demo keys and lab users you created**. Never run `FLUSHALL`/`FLUSHDB`, never try `ACL DELUSER default`, and never modify another group's ACL users.

## 31. Case study — three Java services sharing Redis

One Redis serves:
- **Catalog API:** cache `cache:catalog:*`.
- **Identity API:** sessions `session:web:*`.
- **Order Worker:** Stream `jobs:order:*`.
- **Metrics:** observing Redis health.

### 31.1. Bad design

All use `default` with a shared password and `+@all ~* &*`. A leaked catalog credential enables reading sessions, deleting Streams, or altering Redis configuration.

### 31.2. Contract-based permissions

| Component | User | Scope | Expected commands |
| --- | --- | --- | --- |
| Catalog | `svc_catalog` | `cache:catalog:*` | `GET`, `MGET`, `SET`, `DEL`, `EXPIRE` |
| Identity | `svc_identity` | `session:web:*` | `GET`, `SET`, `DEL`, `EXPIRE` |
| Order Worker | `svc_order_worker` | `jobs:order:*` | `XADD`, `XREADGROUP`, `XACK`, `XGROUP`, and `XPENDING` if needed |
| Metrics | `svc_metrics` | No keys needed if INFO only | `PING`, `INFO`, and exact commands exporter uses |
| Operator | `redis_operator` | Per admin rights | Only via admin endpoint/workflow |

This list is an **initial proposal** to verify against code. `XREADGROUP`/`XACK` mutate consumer-group state; do not treat them like plain `GET` commands.

### 31.3. Mandatory tests

- Catalog cannot read `session:web:*`.
- Identity cannot delete `jobs:order:*`.
- Worker cannot edit ACL/config.
- Metrics cannot write data.
- No service can publish to `__sentinel__:hello`.
- Revoking catalog's user does not strip identity's access.
- Restart/failover does not revert server to `default nopass +@all`.
- Redis Cluster slot migration causes no user/secret drift.

## 32. Runbook — WRONGPASS/NOAUTH after deploy

1. Collect service name, Redis endpoint/node ID, timestamp, Redis/Jedis version, and TLS config; **never put plaintext passwords** in tickets.
2. Distinguish `NOAUTH` (unauthenticated connection), `WRONGPASS` (bad credentials/user off), and TLS handshake errors.
3. Verify secret version mapping and username in the deployment.
4. Check Redis ACL user `on/off` state in a separate admin session.
5. Check whether the service sends a username or still sends only a password to `default`.
6. Test a **new connection**, not just a pool authenticated before rotation.
7. For Sentinel, verify auth details for both Sentinel and Redis data nodes.
8. For Cluster, verify ACL/secrets on the redirect target node.
9. If a rollout failed midway, restore secret mapping safely; never fall back to an admin user.
10. Monitor auth error rates post-fix and reconcile timed-out writes with uncertain outcomes.

## 33. Runbook — NOPERM after deploy

1. Identify user, command, key namespace/channel, and Redis node. Redact sensitive data.
2. Read `ACL GETUSER` and `ACL LOG` from a protected admin endpoint.
3. Use `ACL DRYRUN username command args` in Redis 7+ to reproduce.
4. If code calls an out-of-contract command, **fix the code**, do not widen privileges.
5. If legitimate functionality lacks a command, add it cleanly to the allowlist via review/IaC.
6. If a key falls outside namespace, check key naming, hash tags, or mis-authorized services.
7. In Cluster, compare rules across all relevant primaries/replicas.
8. Run both positive and negative tests after fixing.
9. Never grant `+@all`, `~*`, or `&*` to an app just for speed.
10. Record an audit entry with the reason and review deadline.

## 34. Runbook — suspected credential exposure

A leaked password may have been used to **read** data, not merely trigger login failures.

### 34.1. Containment

- Identify the user, timeframe, access sources, and ACL scope.
- Determine whether the user had `+@all`, `~*`, or `&*`.
- Preserve `ACL LOG`, application logs, and audit logs per policy.
- Identify data types/namespaces holding personal or business data.

### 34.2. Cut ongoing access

- Revoke the old secret and issue a new secret via the secret store.
- Disable the user and disconnect authenticated connections if incident policy dictates; this may disrupt requests.
- Block unauthorized network sources.
- Check whether other named users shared similar secrets.
- Never just run `ACL SETUSER user off` assuming all old connections vanished.

### 34.3. Integrity check and recovery

If the user held write/delete permissions, reconcile keys/state against sources of truth and backups/AOF/RDB as appropriate. If tokens/sessions could have been read, consider revoking/rotating tokens per policy. Rotating a Redis password **does not recall data already read**.

### 34.4. Post-incident

- Audit `default` user privileges.
- Shrink blast radius with dedicated users and command allowlists.
- Harden TLS/secret storage.
- Verify ACLs across all Cluster/Sentinel nodes.
- Add negative tests, metrics, and alerts.
- Reconcile uncertain request outcomes if connections were killed after writes.

## 35. Anti-patterns to avoid

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Every service uses `default` | One leaked secret impacts many services | Dedicated named users |
| `default on nopass ~* &* +@all` on broad network | Unauthenticated access with massive rights | Network isolation, auth, ACL |
| Using only `requirepass` for authorization | Shared password, unseparated rights | ACL commands/keys/channels |
| Granting `+@all -@dangerous` | Many commands/modules remain enabled | Explicit allowlist |
| Granting `~*` to a cache service | Can read sessions/payments | Specific prefix pattern |
| Granting `&*` to non-Pub/Sub service | Unneeded channel privileges | `resetchannels` |
| Letting apps publish `__sentinel__:hello` | Topology spoofing risk | Dedicated Sentinel channel |
| Assuming `ACL SETUSER` replaces all rules | Permissions accumulate | Planned reset/review |
| Disabling `default` prematurely | Lockouts/reconnect failures | Phased migration |
| Rotating passwords immediately with `resetpass` | Older apps lose connectivity | Overlap + rollout |
| Leaving compromised connections alive | Old connections stay active | Controlled incident revocation |
| Putting passwords in Git/URI logs | Credential exposure | Secret manager/redaction |
| Disabling TLS hostname validation | MITM/wrong endpoint | Proper CA/truststore |
| Auto-fallback to admin on `NOPERM` | Privilege escalation | Fail closed |
| Setting ACL on only one Cluster node | `WRONGPASS` after `MOVED` | Per-node ACL sync |
| Treating `ACL LOG` as immutable audit | Logs lost on buffer overwrite | Centralized protected audit |
| One shared Hash for multiple tenants | Key patterns cannot isolate fields | Appropriate data model |
| Running `FLUSHALL` to test denials | Data loss risk | `ACL DRYRUN` |
| Not persisting ACLs after changes | Restarts restore wrong privileges | `aclfile`/`redis.conf`/IaC |

## 36. Production checklist for AUTH and least privilege

1. Identify Redis OSS/Cloud/Software and server version.
2. Protect Redis networking with private access/firewalls.
3. Enable TLS where needed, verifying certificates and hostnames.
4. Each service/role has its own named user.
5. Review `default`: `nopass`, `on/off`, `+@all`, `~*`, `&*`.
6. Never use `nopass` in production runtime without an approved exception.
7. Avoid `+@all` for application users.
8. Key patterns are no broader than the required namespace.
9. Separate read-only and writer users where appropriate.
10. Use `resetchannels` for users not using Pub/Sub.
11. Never grant `__sentinel__:hello` to applications.
12. Metrics/admin/replication/Sentinel use separate identities.
13. Use a secret manager; never hardcode or log secrets.
14. Passwords have high entropy and a rotation plan.
15. Know how to sever old connections during emergency credential revocation.
16. Have admin/break-glass access verified on a new connection.
17. ACLs persisted properly in `redis.conf`/`aclfile`/managed control plane.
18. Synchronize ACLs across all Redis Cluster nodes.
19. Test reconnect/reshard/failover with named users.
20. Verify permissions for transactions, Lua/Functions, and module commands.
21. Automate positive/negative `ACL DRYRUN` tests if Redis supports it.
22. Monitor `NOAUTH`/`WRONGPASS`/`NOPERM` and distinguish `READONLY`.
23. Protect `ACL LOG` and audit logs against metadata exposure.
24. Never fall back to superuser when permissions are missing.
25. Have runbooks for credential compromise, rollback, and write-timeout reconciliation.
26. Review user permissions whenever adding Redis commands/modules.
27. Never leave temporary debug privileges active post-incident.
28. Never modify `default` in production without a plan.
29. Test privileges separately for Sentinel/replica/Cluster.
30. Assign an owner and periodic review cycle for every user/ACL rule.

## 37. Self-assessment questions

1. How do `AUTH` and ACL differ?
2. Which default username does `AUTH password` use?
3. What risks does `default on nopass ~* &* +@all` pose?
4. Does `requirepass` replace named users?
5. Why are both TLS and ACL needed?
6. How do `on/off`, `nopass`, and `resetpass` differ?
7. Why can multiple `ACL SETUSER` calls accumulate privileges?
8. What does `reset` mean when building a fresh contract?
9. Is `+get` sufficient to read any key?
10. What does `~cache:catalog:*` restrict?
11. What does Redis 7+ support via `%R~` and `%W~`?
12. Why is `+@all -@dangerous` still broad?
13. Do Redis module commands always belong to `+@read`?
14. How does `resetchannels` differ from `&events:*`?
15. What pattern consideration applies to `PSUBSCRIBE`?
16. How do you test `DENY FLUSHALL` using `ACL DRYRUN`?
17. At which stage does `WRONGPASS` differ from `NOPERM`?
18. Why should `default` not be disabled before migrating clients?
19. Why does password rotation use a two-password overlap window?
20. Does `ACL SETUSER user off` immediately sever all old connections?
21. How does `ACL SAVE` differ from `CONFIG REWRITE` when using `aclfile`?
22. How does Java/Jedis configure username/password instead of calling `AUTH` on every request?
23. Why must Redis Cluster sync ACLs across every node?
24. Which internal channel does Sentinel use and why must it be restricted?
25. Must managed Redis support `ACL SETUSER`?
26. Why do key prefixes not protect fields inside a shared Hash?
27. When a writer user is compromised, what else must be done besides rotation?
28. If Redis returns `READONLY`, should you grant `+set`?
29. Why are Lua/Functions evaluated differently from `GET`/`SET`?
30. How do you verify least privilege remains intact after restart/failover?

## 38. Official references

- Redis — [AUTH](https://redis.io/docs/latest/commands/auth/): password-only and named authentication.
- Redis — [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): default user, command/key/channel privileges, account security, and `aclfile`.
- Redis — [ACL SETUSER](https://redis.io/docs/latest/commands/acl-setuser/): rule semantics, reset, passwords.
- Redis — [ACL GETUSER](https://redis.io/docs/latest/commands/acl-getuser/), [ACL WHOAMI](https://redis.io/docs/latest/commands/acl-whoami/), [ACL USERS](https://redis.io/docs/latest/commands/acl-users/): introspection.
- Redis — [ACL CAT](https://redis.io/docs/latest/commands/acl-cat/): command categories.
- Redis — [ACL DRYRUN](https://redis.io/docs/latest/commands/acl-dryrun/): simulating permissions without executing commands.
- Redis — [ACL LOG](https://redis.io/docs/latest/commands/acl-log/): denied commands and authentication failures.
- Redis — [ACL SAVE](https://redis.io/docs/latest/commands/acl-save/), [ACL LOAD](https://redis.io/docs/latest/commands/acl-load/): managing external ACL files.
- Redis — [ACL GENPASS](https://redis.io/docs/latest/commands/acl-genpass/): generating random secrets.
- Redis — [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/): network, TLS, and ACL.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): auth and `__sentinel__:hello`.
- Redis — [Jedis connect](https://redis.io/docs/latest/develop/clients/jedis/connect/): Java username/password/TLS.
- Redis — [Redis Cloud RBAC](https://redis.io/docs/latest/operate/rc/security/access-control/data-access-control/role-based-access-control/): permissions via managed service control plane.

**Conclusion:** `AUTH` authenticates connection identity; **Redis ACL** defines which commands that identity may run and which keys or Pub/Sub channels it may touch. The `default` user with `nopass ~* &* +@all` provides legacy compatibility, yet is far too broad for production applications. Redis/Java deployments should use **dedicated named users, command allowlists, explicit key/channel patterns, TLS, secret managers, and verified rotation**. During migrations or incidents, protect admin/break-glass access, handle existing connections, persist ACLs, verify Sentinel/replica/Cluster credentials, and reconcile data when needed. Least privilege is a **continuously tested and maintained contract**, not merely setting one shared password.
