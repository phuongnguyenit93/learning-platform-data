# ACL: Users, Command Categories, Key Patterns, and Channel Patterns in Redis

## 1. Why does Redis need ACLs even behind a firewall?

In an online learning platform, the Java API may use Redis to read lessons, write caches, increment view counts, maintain sessions, process Redis Streams, or send Pub/Sub notifications. All of them connect to a single Redis server, yet **not every process should be allowed to run every command and access every key**.

Suppose these services exist:

| Component | Legitimate need | Privileges it must not have |
|---|---|---|
| Lesson-reading API | `GET` lesson cache | `FLUSHALL`, modifying sessions, deleting Streams |
| Cache-updating worker | `GET`/`SET` in one cache namespace | Reading tokens, altering ACLs |
| Certificate worker | Read/ACK business Stream | `CONFIG SET` or deleting all keys |
| Notification publisher | `PUBLISH` within allowed channel namespace | Publishing to other internal channels |
| Notification subscriber | `SUBSCRIBE` to permitted channels | Reading any Redis key, subscribing to any channel |
| Admin tooling | Investigate ACLs per procedure | Never granted to all application pods |

A shared Redis password with `+@all` and `~*` means leaking a credential from one service can impact the entire server. Redis **Access Control Lists (ACL)** allow setting privileges for **each Redis user**, including:

1. **User and authentication:** user enabled/disabled, passwords, access status.
2. **Command permissions:** commands or command categories permitted to run.
3. **Key patterns:** which keys commands may read/write.
4. **Channel patterns:** which Pub/Sub channels the user may publish/subscribe to.

ACL is an important **authorization** layer, but does not replace TLS, firewalls, network segmentation, secret management, proper data encryption, auditing, or application-level data controls.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` service. The content connects to String/Hash/Set/Sorted Set, Streams, TTL, transactions, Lua/Functions, Redis Cluster, Sentinel, Java clients, and secure Redis operations.

### Learning outcomes

After this lesson, you can:

- Explain the ACL user model and the difference between authentication and authorization.
- Distinguish command permission `+get`, category `+@read`, key pattern `~...`, and channel pattern `&...`.
- Design **least privilege** profiles for a cache reader, cache writer, Pub/Sub publisher, and subscriber.
- Read `ACL GETUSER`, `ACL CAT`, `ACL WHOAMI`; use `ACL DRYRUN` when supported by your version.
- Understand rule ordering, `reset`, `resetpass`, `resetkeys`, `resetchannels`, and `+`/`-` prefixes.
- Know separate key read/write options `%R~`, `%W~`, and `%RW~` on supported Redis versions.
- Distinguish Redis Pub/Sub channels from Redis Stream keys; understand limitations regarding key fields and multi-tenancy.
- Configure Java/Jedis applications to use ACL and TLS properly without hardcoding passwords.
- Plan rotation, persist ACL configuration, monitor `NOPERM`, and handle incidents safely.

## 2. Four authorization questions in a Redis connection

When a client sends a command, you can reason in layers:

~~~mermaid
flowchart TD
    A["Client opens Redis connection"] --> B{"AUTH/HELLO: valid user?"}
    B -- "No" --> C["NOAUTH/WRONGPASS or rejected"]
    B -- "Yes" --> D{"Command permitted?"}
    D -- "No" --> E["NOPERM: missing command permission"]
    D -- "Yes" --> F{"Key arguments match pattern/access rights?"}
    F -- "No" --> G["NOPERM: key permission"]
    F -- "Yes" --> H{"Pub/Sub channel matches pattern?"}
    H -- "No" --> I["NOPERM: channel permission"]
    H -- "Yes or N/A" --> J["Redis executes command per semantics"]
~~~

This is a conceptual model: not every command involves both keys and channels, and Redis may perform checks in a different internal order. A command permitted by ACL **can still** fail due to `WRONGTYPE`, `CROSSSLOT`, `OOM`, missing data, or other errors.

### 2.1. Authentication differs from authorization

- **Authentication:** identifies the connecting/logging-in user, e.g., `AUTH username password`.
- **Authorization:** once the user is identified, restricts which commands, keys, and channels the user may use.

Valid credentials do not mean the user is allowed to run `CONFIG SET`, `FLUSHALL`, or read another tenant's keys.

### 2.2. A Redis user is not an application user

A Redis ACL user typically represents a **service account**, such as `svc_lesson_reader`, `svc_cache_writer`, or `svc_notification_pub`. It is unnecessary to create one Redis user per student or per HTTP session.

Layered separation of responsibilities:

~~~text
User logs into platform
  ↓
API authentication + business authorization (tenant, role, course)
  ↓
Java service uses the service's Redis credentials
  ↓
Redis ACL checks commands/keys/channels per service identity
~~~

If the application puts the wrong tenant into the key name, Redis ACL only prevents crossing namespaces **if** the pattern restricts to that namespace. ACL does not understand "instructor," "student," permission to view a lesson, or Hash field contents.

### 2.3. Redis ACL does not have user/role groups like some RDBMSs

`+@read`, `+@write`, and `+@admin` are **command categories**, not user membership groups. Redis ACL manages users with rule sets directly; it does not automatically provide SQL-style role inheritance.

If multiple applications must share the same permission profile, manage rules via configuration management or vetted templates. Avoid using a shared superuser simply because role configuration feels tedious.

## 3. Users, state, passwords, and the default user

### 3.1. A user can be enabled or disabled

In `ACL SETUSER` syntax:

| Rule | Meaning |
|---|---|
| `on` | Allows the user to be used for authentication under conditions |
| `off` | Disables the user |
| `>password` | Adds a password in Redis ACL syntax |
| `<password` | Removes a configured password (per corresponding mechanism) |
| `resetpass` | Clears configured passwords and related state |
| `nopass` | Requires no password per Redis user semantics |
| `reset` | Resets user rules to a restricted default state, requiring re-adding privileges and `on` |

**Never set `nopass` on production service accounts** just to simplify the Java client. An enabled passwordless user can create a severe vulnerability if the endpoint is exposed.

### 3.2. Default user and connections not specifying a username

Redis has a user named `default`. Initial behavior and privileges depend on the Redis version, configuration, distribution, and legacy `requirepass` setting if present. Some sample installs have a very broad default user like `on nopass ~* &* +@all`, suitable for an isolated lab but **not a safe production configuration**.

Inspect using appropriate admin privileges:

~~~redis
ACL WHOAMI
ACL GETUSER default
~~~

Do not assume simply because Redis has ACLs that `default` is automatically restricted. To disable the `default` user, first **set up and test an alternative account** with admin/recovery privileges, and verify all clients using implicit connections.

### 3.3. Logging in with username and password

On an interactive connection in a test environment:

~~~redis
AUTH svc_lesson_reader REPLACE_WITH_ACTUAL_SECRET
ACL WHOAMI
~~~

`REPLACE_WITH_ACTUAL_SECRET` is only a placeholder, **not a real password**. Do not type secrets into terminals with history/screen recording or session logs unless authorized.

In `redis-cli`, options like `--user` and `--askpass` exist depending on version to avoid placing passwords directly on the command line:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --user svc_lesson_reader --askpass
~~~

Do not put passwords into URLs, shell command history, source code, or logs. In real deployments, use a secret manager/env injection per organizational policy, TLS where needed, and rotation.

### 3.4. NOPERM, NOAUTH, and WRONGPASS

Common error categories:

| Error category | Common cause | Where to check |
|---|---|---|
| `NOAUTH` | Client has not authenticated; server requires auth | Client startup/auth flow |
| `WRONGPASS` | Invalid credential/user or disabled user | Secret store, account state, rotation |
| `NOPERM` | User authenticated but lacks command/key/channel permission | `ACL GETUSER`, `ACL DRYRUN`, `ACL LOG` |
| `WRONGTYPE` | Command targets wrong data type | Schema/key type; not ACL |
| `CROSSSLOT` | Multi-key command violates slot constraint | Cluster key design; not ACL |
| `OOM` | Out of memory budget for writes | `maxmemory`/capacity; not ACL |

Do not fix `NOPERM` by adding `+@all`. Find the **exact command, key, or channel** being rejected.

## 4. ACL SETUSER syntax and principles for writing rules

### 4.1. General syntax

~~~text
ACL SETUSER <username> [rule ...]
~~~

Redis processes rules **in order**, so `reset`, `-@all`, `+get`, `~pattern`, and subsequent rules can alter the final outcome.

Example to run only on a **dedicated Redis lab** using an admin account:

~~~redis
ACL SETUSER svc_lesson_reader reset on >CHOOSE_UNIQUE_SECRET ~cache:lesson:* +get +mget +exists +ttl +pttl +type +ping
~~~

Concept:

- `reset` puts the user into a basic restricted state, keeping no permissions/passwords from prior configurations.
- `on` enables the user.
- `>CHOOSE_UNIQUE_SECRET` adds an **illustrative** password, which must be replaced by a sufficiently strong secret per process.
- `~cache:lesson:*` specifies permitted keys.
- `+get`, `+mget`, `+exists`, `+ttl`, `+pttl`, `+type`, `+ping` grant the exact command set.

**Never use the literal string `CHOOSE_UNIQUE_SECRET` outside a lab.** In a shell, `>` means output redirection; `ACL SETUSER` lines here assume entry inside interactive Redis CLI or a secret-safe config channel, **never pasted directly into a shell**.

### 4.2. reset, resetkeys, and resetchannels

| Rule | Purpose |
|---|---|
| `reset` | Resets all user rule state per ACL syntax |
| `resetpass` | Clears passwords |
| `resetkeys` | Clears key pattern list/key access rights |
| `resetchannels` | Clears channel patterns where supported by Redis version |
| `-@all` | Removes all command permissions in the current set |
| `+get` | Allows a specific command |
| `-get` | Revokes a specific command |
| `~pattern` | Allows access to keys matching pattern |
| `&pattern` | Allows Pub/Sub channels matching pattern |

Be careful with ordering. For example:

~~~redis
ACL SETUSER svc_demo reset on >CHOOSE_UNIQUE_SECRET ~cache:* +get
ACL SETUSER svc_demo -@all +get
~~~

In this two-command example, the second command resets command permissions to `GET` only, **not necessarily resetting key patterns**. To verify the final outcome, run `ACL GETUSER svc_demo`.

### 4.3. Additive permissions and avoiding excessive rules

Calling:

~~~redis
ACL SETUSER svc_demo +get
~~~

typically **appends** permission to the existing state rather than erasing old privileges. If the user already has `+@all`, adding `+get` does not make the user more restricted.

When building a permission profile from scratch, use a planned reset and a minimal allowlist, then verify. In production, running `reset` directly on a user actively used by many clients can break requests; use rollout/canary and rotation procedures.

### 4.4. Recoverability if configuration is overly restrictive

If you revoke all admin privileges or alter `default` before an operational admin account exists, you can lock yourself out. Before editing production ACLs, ensure:

1. A protected backup admin account.
2. Authorized console/managed Redis access channel.
3. Persisted ACL config with a secure backup copy.
4. Testing `ACL WHOAMI` and essential commands on a **new connection**.
5. Rollback/recovery per policy.
6. Auditing of privilege changes.

Never run `reset` on an active admin user without a verified recovery path.

## 5. Command categories: +command and +@category

### 5.1. Grant only the commands actually needed

Explicit per-command grants:

~~~text
+get +mget +exists +ttl +pttl +type
~~~

are usually less risky than:

~~~text
+@read
~~~

because `@read` may include other read commands beyond `GET` depending on the Redis version, and some read commands carry heavy CPU/network costs.

### 5.2. Common command categories

| Common category | Example purpose | Risk if granted broadly |
|---|---|---|
| `@read` | Data read commands | Unintended reads, very large responses |
| `@write` | Data-modifying commands | Writing/deleting keys within permitted scope |
| `@string` | String commands | Does not mean read-only |
| `@hash` | Hash commands | Includes both read and write operations |
| `@set` | Set commands | May include membership mutations |
| `@sortedset` | Sorted Set commands | Can change scores and delete members |
| `@stream` | Redis Streams | Includes consumer-group operations |
| `@pubsub` | Publish/Subscribe | Can send/receive on permitted channels |
| `@connection` | Connection-related commands | Must check actual scope |
| `@admin` | Administrative commands | Can alter server state |
| `@dangerous` | High-impact/high-risk commands | Never grant to ordinary applications |
| `@slow` | Commands with potentially high cost | Unsuitable for unrestricted use |
| `@scripting` | Lua/Functions-related | Must test key restrictions and deployed code |

This table is a guide; **category membership varies by Redis version, modules, and distribution**. Do not assume every command in the same category shares the same safety level.

### 5.3. Look up categories instead of guessing

On Redis with appropriate privileges:

~~~redis
ACL CAT
ACL CAT read
ACL CAT write
ACL CAT pubsub
ACL CAT dangerous
COMMAND INFO GET
COMMAND INFO SET
~~~

`ACL CAT` lists command categories; `ACL CAT read` returns commands in the `read` category for the current version. `COMMAND INFO` provides command metadata. For modules like RedisJSON, Search, or Functions, verify privileges for the **actual installed commands** rather than guessing from Redis core.

### 5.4. +@all and -@dangerous do not replace an allowlist

A configuration like:

~~~text
+@all -@dangerous
~~~

can still permit many unnecessary commands or new commands added in later versions. If a workload only needs `GET`, `EXISTS`, and `TTL`, granting individual commands is easier to audit and carries a smaller risk surface.

An admin user may need broad privileges, but its usage location must be restricted, monitored, and its secret protected. **Never use a `+@all` user in a Java backend just to avoid `NOPERM`.**

### 5.5. ACL is not a resource-cost limiter

A user with only `+get` and `~cache:*` can still read a huge String, generating heavy network traffic. A user with `+smembers` can return an entire massive Set despite key pattern restrictions.

ACL **does not automatically enforce quotas** on QPS, CPU, bandwidth, payload size, or memory per user. Complement it with application rate limiting, data modeling, timeouts, and observability.

## 6. Key patterns: ~pattern is a key boundary, not total privilege

### 6.1. What does ~pattern mean?

The rule:

~~~text
~cache:lesson:*
~~~

permits keys whose names match the glob pattern used by Redis ACL, for example:

~~~text
cache:lesson:101
cache:lesson:chapter:42
cache:lesson:
~~~

and does **not** match:

~~~text
session:user:42
cache:search:query1
progress:course:42
~~~

This is a Redis-level key restriction example, not a regular expression (*regex*), and it does not apply to command names, Pub/Sub channels, or field names inside a Hash.

### 6.2. Key pattern does not grant GET execution

Adding only:

~~~text
~cache:lesson:*
~~~

without `+get` or the corresponding command category will still prevent running `GET`. Conversely, having `+get` without a matching key pattern will still cause `GET` on that key to be denied.

Remember it as an intersection:

\[
\text{Allowed} =
\text{Command permitted}
\land
\text{Key scope permitted}
\land
\text{Channel scope permitted (if applicable)}.
\]

A Redis command may also inspect multiple keys, separate read/write keys, or channels; evaluate **all resources** the command actually accesses.

### 6.3. Permissions for multi-key MGET

Suppose a user only has:

~~~text
~cache:lesson:* +get +mget
~~~

Testing:

~~~redis
MGET cache:lesson:101 cache:lesson:102
~~~

May be permitted because both keys match. In contrast:

~~~redis
MGET cache:lesson:101 session:user:42
~~~

must be rejected because the command includes an out-of-scope key. Redis does not return the valid first key's value as a "partial authorization success."

In Redis Cluster, multi-key commands must also satisfy the **same hash slot** requirement if the command demands it; ACL allowing both keys does **not** eliminate `CROSSSLOT` errors.

### 6.4. A user can have multiple key patterns

For example:

~~~text
~cache:lesson:* ~cache:category:*
~~~

Patterns act as alternatives matching key scope; they do not require a key to reside in two namespaces simultaneously.

Do not use `~*` to fix key-denial errors if the user only needs two specific namespaces.

### 6.5. Glob patterns are not regex and involve special characters

ACL key/channel patterns typically use glob syntax such as `*` (character sequence), `?` (single character), and certain character-class forms depending on implementation, not full regex.

For example, `~app:tenant:42:*` only protects that exact prefix string. If the application constructs keys from an uncontrolled tenant ID containing `:` or wildcards, key naming can escape its intended scope. Normalize IDs into internal identifiers and test key names containing special characters.

### 6.6. Redis does not check Hash field permissions via key patterns

Suppose:

~~~text
Key: user:42:profile
Fields: name, email, privateNote, isAdmin
~~~

ACL `~user:42:profile` applies to the **key**; it does not restrict a user to `HGET name` while blocking `HGET privateNote` if `HGET` is allowed on that key.

To separate permissions by field, redesign the schema into separate keys/Redis instances or enforce authorization in the application. Never treat ACL key patterns as field-level data protection.

## 7. Distinguishing read and write permissions on keys

### 7.1. Why ~pattern may not be enough

A service needs to read all lessons, yet only modify draft caches. If you grant:

~~~text
~cache:lesson:* +get +set
~~~

then `+set` can write **any key matching the pattern**, including published lessons. That exceeds the required privilege.

### 7.2. %R~, %W~, %RW~ on supported Redis versions

Redis 7.0 and later provide key pattern rules distinguishing access direction in ACL, per version capability:

| Rule | Meaning |
|---|---|
| `%R~pattern` | Allows reading keys matching pattern |
| `%W~pattern` | Allows writing keys matching pattern |
| `%RW~pattern` | Allows both reading and writing, equivalent in concept to `~pattern` |
| `~pattern` | Standard read/write key pattern |

Lab example **with Redis supporting read/write key patterns**:

~~~redis
ACL SETUSER svc_lesson_editor reset on >CHOOSE_UNIQUE_SECRET %R~cache:lesson:* %W~cache:lesson:draft:* +get +mget +set +ping
~~~

Intent:

- `GET cache:lesson:101` can be permitted.
- `GET cache:lesson:draft:101` can be permitted.
- `SET cache:lesson:draft:101 value` can be permitted.
- `SET cache:lesson:published:101 value` must be denied because it falls outside the write pattern.

This conditions **keys and access types**; the `+set` command must still be granted, and ACL is only effective when the server classifies key arguments properly.

### 7.3. Version compatibility warning

Redis 6.2 has ACL key patterns, but **does not support all Redis 7.0-style read/write key permission features**. On older Redis versions where one service needs broad reads and narrow writes, do not copy `%R~`/`%W~` expecting the server to understand them.

Alternatives:

- Split service identities or endpoints.
- Enforce tested application authorization alongside ACL.
- Separate Redis deployment namespaces.
- Upgrade version with a compatibility and testing plan.
- Grant only a minimal command set and minimize sensitive data within the allowed scope.

### 7.4. One command can both read and write keys

For example, `RENAME source destination`, `COPY source destination`, certain value-moving commands, or scripts can access keys in different directions. Redis checks key permissions per the command's semantics, rather than naively classifying the whole command as read or write by name.

When using R/W key restrictions, **test complex commands** like `COPY`, `RENAME`, `SORT ... STORE`, or Lua on the actual Redis version; never grant broad permissions simply because a command name "looks safe."

### 7.5. Key patterns do not distinguish all multi-tenant data cases

If all tenants are stored inside one shared Hash:

~~~text
HSET all_users 42:email ... 43:email ...
~~~

ACL `~all_users` cannot protect tenant 42 from reading tenant 43's field if the user has `HGET` and the application passes the wrong field.

To let Redis ACL assist tenant separation, split key namespaces or separate deployments per isolation requirements; however, application-level authorization remains necessary.

## 8. Pub/Sub channel patterns: &pattern

### 8.1. Channels are not Redis keys

Redis Pub/Sub uses **channel** names independent of the keyspace:

~~~redis
PUBLISH course:events:42 "lesson-completed"
SUBSCRIBE course:events:42
~~~

In the ACL model, the rule:

~~~text
&course:events:*
~~~

restricts which channels can be published/subscribed to. The rule `~course:events:*` is a **key pattern**, not a channel pattern, and does not replace `&course:events:*`.

### 8.2. Publishers only need send permissions

Lab profile example for a notification-sending service:

~~~redis
ACL SETUSER svc_event_publisher reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +publish +ping
~~~

Intent:

- Has `PUBLISH` permission.
- Publishes only to channels matching `course:events:*`.
- Has no `GET`, `SET`, or other unnecessary commands.
- Needs no `~*` to send Pub/Sub messages.

Check (using an account with test permissions):

~~~redis
ACL DRYRUN svc_event_publisher PUBLISH course:events:42 hello
ACL DRYRUN svc_event_publisher PUBLISH internal:ops:secret hello
~~~

The first line is expected to be permitted; the second is expected to be denied. `ACL DRYRUN` exists in supported Redis versions; if unavailable, test with a lab user and non-sensitive data.

### 8.3. Subscribers only need allowed channels

Example:

~~~redis
ACL SETUSER svc_event_subscriber reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +subscribe +unsubscribe +ping
~~~

After authenticating as this user:

~~~redis
SUBSCRIBE course:events:42
~~~

matches the intent. Conversely, `SUBSCRIBE internal:ops:secret` must be denied by the channel pattern.

When using pattern subscriptions (`PSUBSCRIBE`) or sharded Pub/Sub (`SPUBLISH`/`SSUBSCRIBE`) in Redis Cluster, add the exact command permissions and **test how your Redis version enforces channel ACLs**. Do not assume `+subscribe` automatically grants all other Pub/Sub commands.

### 8.4. &* is very broad

Rule `&*` permits all Pub/Sub channels per ACL semantics. Convenient for demos, yet dangerous for multi-tenant events, audit channels, or internal notifications.

Limit to a specific scope, e.g.:

~~~text
&course:events:*
&notifications:tenant42:*
~~~

and avoid `&*` unless the function genuinely requires global channel access with proper controls.

### 8.5. resetchannels and version defaults

Initial channel permission behavior—especially for `default` or Redis 6.x vs. 7.x—differs across versions and user definitions. Therefore, for every Pub/Sub profile:

1. Initialize cleanly with `reset`/`resetchannels` where supported.
2. Grant `&pattern` explicitly.
3. Verify with `ACL GETUSER` and `ACL DRYRUN`.
4. Test subscribing/publishing to both permitted **and** forbidden channels in a Redis lab.
5. Never assume a user without `&...` always defaults to "allowed all channels."

### 8.6. Pub/Sub is not a durable queue

ACL only restricts who may publish/subscribe to channels. Redis Pub/Sub does not store history for offline subscribers to replay messages by default. If certificate events must be guaranteed processed, consider Redis Streams or a suitable durable message broker.

**A service cannot achieve durability guarantees merely by setting accurate channel ACLs.**

## 9. Redis Streams are keys, not Pub/Sub channels

### 9.1. Difference at the ACL layer

Redis Streams use **Redis keys**:

~~~redis
XADD stream:course-events * course 42 event completed
XREAD COUNT 10 STREAMS stream:course-events 0
~~~

For `XADD`/`XREAD`/`XREADGROUP`/`XACK`, the primary data object is a Stream key, so **key patterns** (`~stream:...` or R/W patterns on supporting versions) are critical. Never use `&stream:course-events` to restrict a Redis Stream expecting Redis to treat it as a channel.

### 9.2. Consumer groups have writable state

A Stream consumer uses `XREADGROUP` to read, `XACK` to acknowledge, and may use `XAUTOCLAIM` or `XGROUP` to manage state. These commands can mutate consumer-group state or metadata.

Example profile illustrating requirements only:

~~~text
Key scope: ~stream:course-events
Commands: +xreadgroup +xack +xpending +ping
Additional commands: add only if the consumer genuinely needs them
~~~

Do not claim all Redis Streams operations are "read-only" just because an API is named `XREADGROUP`: consumer groups and pending entries maintain state. When using `%R~`/`%W~`, test how commands are classified in the actual version.

### 9.3. Be cautious granting XGROUP, XDEL, and XTRIM

An ordinary consumer typically does not need:

- `XGROUP DESTROY` — modifies/deletes groups.
- `XDEL` — deletes entries.
- `XTRIM` — trims the Stream.
- `DEL` on a Stream key — deletes the entire Stream.

These are operational privileges impacting retention and event processing. Grant individual commands per actual responsibility; do not grant `+@stream` to every consumer merely because it needs to read a Stream.

### 9.4. Cluster slots and ACL are two independent conditions

If a Stream key lives in Redis Cluster, the client must also route by hash slot. Having `~stream:course-events` does not ensure the client sends commands to the right primary; `MOVED`/`ASK` or same-slot requirements for multi-key operations can still occur.

Never fix Cluster errors by granting `+@all`.

## 10. Testing ACLs with an allow/deny matrix

### 10.1. A policy must be verified with negative tests

Running a successful `GET` on an allowed key is insufficient. A minimal test suite should include:

| User | Operation | Expected |
|---|---|---|
| svc_lesson_reader | `GET cache:lesson:101` | ALLOW |
| svc_lesson_reader | `GET session:user:42` | DENY |
| svc_lesson_reader | `SET cache:lesson:101 x` | DENY |
| svc_lesson_reader | `FLUSHALL` | DENY |
| svc_event_publisher | `PUBLISH course:events:42 x` | ALLOW |
| svc_event_publisher | `PUBLISH internal:ops x` | DENY |
| svc_event_publisher | `GET cache:lesson:101` | DENY |
| svc_event_subscriber | `SUBSCRIBE course:events:42` | ALLOW |
| svc_event_subscriber | `SUBSCRIBE internal:ops` | DENY |
| svc_lesson_editor | `GET cache:lesson:101` | ALLOW |
| svc_lesson_editor | `SET cache:lesson:draft:101 x` | ALLOW |
| svc_lesson_editor | `SET cache:lesson:published:101 x` | DENY |

These expectations assume profiles were created **matching the example objectives** and supported by the Redis version. Never infer outcomes solely from usernames; inspect the actual configuration.

### 10.2. ACL DRYRUN does not execute the command

On supported Redis versions with admin privileges:

~~~redis
ACL DRYRUN svc_lesson_reader GET cache:lesson:101
ACL DRYRUN svc_lesson_reader GET session:user:42
ACL DRYRUN svc_lesson_reader SET cache:lesson:101 x
ACL DRYRUN svc_lesson_reader FLUSHALL
~~~

`ACL DRYRUN username command [args...]` checks whether a user is **permitted by ACL to execute the command** without running it. It is helpful for safe negative tests, though:

- It does not prove the command succeeds with respect to type/data/Cluster/TTL.
- It does not prove end-to-end TLS, authentication, connection pooling, or performance.
- It must use the exact user, command args, and Redis version.
- Exact output varies by version; check success/denial semantics rather than parsing fixed text.
- Do not use it to assert complex scripts will never touch out-of-scope keys without further testing.

### 10.3. ACL GETUSER to inspect the final profile

~~~redis
ACL GETUSER svc_lesson_reader
ACL GETUSER svc_event_publisher
ACL GETUSER svc_event_subscriber
~~~

Inspect flags, commands, keys, channels, and other metadata returned by your Redis version. Specifically check:

- Is the user `on`?
- Does it have valid password/credentials?
- Was `+@all` accidentally included?
- Are key patterns overly broad?
- Are channel patterns unnecessarily using `&*`?
- Are unintended delete/admin commands present?
- Do selectors or extra rules broaden privileges?

### 10.4. ACL LIST and ACL USERS

~~~redis
ACL USERS
ACL LIST
~~~

`ACL USERS` lists ACL usernames. `ACL LIST` can output user definitions, command/key/channel rules, and **password hashes or sensitive configuration info**. Never paste the full output into public tickets/chats, as even without plaintext passwords it exposes policies and sensitive metadata.

### 10.5. Test workflow must never damage production

- Never run `FLUSHALL`, `DEL`, or `PUBLISH` into production channels to "test privileges."
- Use `ACL DRYRUN` for destructive commands if supported by your version.
- When runtime execution tests are needed, use a dedicated Redis lab with test datasets and test credentials.
- Record test evidence by ID and redacted.
- Never save real secrets into test fixtures or command logs.

## 11. Auditing and handling NOPERM errors

### 11.1. NOPERM can occur in three different scopes

An authenticated client can be rejected due to:

- **Command permission:** missing `+set`, `+publish`, or another command.
- **Key permission:** command is allowed, yet a key argument falls outside `~pattern`.
- **Channel permission:** Pub/Sub channel does not match `&pattern`.

Distinguish these from `WRONGPASS` or `NOAUTH` (authentication failures), `WRONGTYPE` (wrong data type), and `CROSSSLOT` (Redis Cluster constraint).

### 11.2. Reading ACL LOG under control

~~~redis
ACL LOG 10
~~~

`ACL LOG` displays authentication/authorization failure events per Redis version, including user, failure reason, command or key/channel, and client metadata. Logs can contain sensitive resource names or endpoints, so share only redacted results.

`ACL LOG` is not a permanent audit store; buffer capacity/lifecycle is bounded and resettable. For long-term auditing, implement an appropriate event-collection pipeline.

### 11.3. Do not wipe evidence just to test

~~~redis
ACL LOG RESET
~~~

This operation **clears ACL log state**; it is not a read command. Never run it during an incident investigation or in production without an evidence-retention workflow and approval. Use a lab to test `NOPERM` scenarios without touching production logs.

### 11.4. Runbook when Java reports NOPERM

1. Identify the Redis endpoint and actual user used by the client.
2. Record the command type and redacted key namespace/channel name.
3. Inspect `ACL GETUSER username` and `ACL LOG 10` using an admin account.
4. Use `ACL DRYRUN` with the exact user/command/arguments to confirm the cause.
5. Check whether the application recently changed key naming, added commands, changed Pub/Sub channels, or deployed a new client version.
6. Check whether a Redis Cluster/Sentinel failover moved the client to another node with different ACLs.
7. Add only the minimal required privilege.
8. Test that **denied paths** remain denied; do not test only the happy path.
9. Roll out via canary, monitoring `NOPERM` rate and business errors.
10. Persist config/sync across nodes per runbook, and record the change ticket.

### 11.5. Related metrics

**Suggested** application/observability-layer metric names:

~~~text
redis_acl_auth_failures_total
redis_acl_command_denied_total{service="lesson"}
redis_acl_key_denied_total{service="lesson"}
redis_acl_channel_denied_total{service="notifications"}
redis_acl_policy_drift_total
redis_acl_changes_total
~~~

These are not default Redis metrics exported under these exact names. Never attach raw passwords, real keys, access tokens, or PII as labels. Use user/service roles at controlled cardinality.

## 12. Persisting ACL configuration, ACL SAVE, and ACL LOAD

### 12.1. ACLs can be declared through multiple management methods

Redis can load users via:

- `user ...` lines inside an organization-managed Redis config; or
- A dedicated ACL file when Redis configures `aclfile`; or
- A managed Redis provider/automation mechanism.

Never rely on runtime changes remaining present after restart without knowing which configuration source is **saved and reapplied**.

### 12.2. ACL SAVE and ACL LOAD

~~~redis
ACL SAVE
ACL LOAD
~~~

When Redis has a compatible `aclfile`, `ACL SAVE` writes current ACL state to the file. `ACL LOAD` reloads from the file, potentially changing many users/rules at once. Without `aclfile`, `ACL SAVE` may not work.

**ACL LOAD is not a read-only command.** Loading a stale file can revoke current credentials or unexpectedly broaden privileges. Execute it only within a guarded change workflow with verified backups and a rollback path.

### 12.3. Configuration via Redis config and CONFIG REWRITE

Some deployments manage Redis ACLs inside Redis configuration and persist changes through build/platform-supported methods, which may involve `CONFIG REWRITE` under suitable conditions.

Do not treat `CONFIG REWRITE` as a universal substitute for `ACL SAVE`: behavior depends on config source/ACL file, filesystem permissions, Redis version, and orchestration. On Kubernetes, ConfigMaps/volumes may overwrite files on pod restart; managed services may manage credentials via separate APIs.

### 12.4. The ACL file is still sensitive data

An ACL file can contain usernames, command/key/channel rules, and password hashes. Hashes are not plaintext, yet remain information requiring control:

- Restrict file permissions, ownership, and backups.
- Never commit to public repositories.
- Encrypt/restrict access to config backup copies.
- Audit changes and maintain an admin account with a recovery path.
- Verify the Redis process reads/writes the exact file upon restart.
- Never reset production admin ACLs without a break-glass path.

### 12.5. High availability requires policy synchronization

Do not assume creating a user on Redis primary A gives every Redis Cluster/Sentinel/replica node the same ACL state. When clients route to node B after `MOVED` or failover, each endpoint needs the right account and rules.

A `NOPERM` error occurring only after resharding may indicate **policy drift** across nodes, not a slot-routing or network bug. Test along the Java client's actual connection path.

## 13. Credential rotation and secret management principles

### 13.1. Never embed secrets in source code

**Insecure** example:

~~~java
// NEVER hardcode production passwords.
String password = "hard-coded-secret";
~~~

Use a secret manager, runtime injection, or an organization-approved credential delivery mechanism. TLS, endpoint validation, and rotation are complementary requirements; hiding a password in an environment variable does not solve all security issues on its own.

### 13.2. Zero-downtime rotation workflow

A Redis ACL user can have multiple accepted passwords depending on your Redis version's features. General workflow:

1. Generate a new secret via a trusted system.
2. Add the new secret in Redis through a protected admin channel.
3. Deploy updated clients using the new secret, keeping a rollback path.
4. Observe authentication from **new connections** and pool health.
5. Once no client uses the old secret, revoke the old password.
6. Test that connections using the old credential are rejected on new connections.
7. Persist ACL via the exact applicable mechanism and audit the outcome.

### 13.3. Password rule syntax to understand without using sample secrets

Example **only in a Redis CLI lab**:

~~~text
ACL SETUSER svc_lesson_reader >NEW_SECRET_EXAMPLE
ACL SETUSER svc_lesson_reader <OLD_SECRET_EXAMPLE
~~~

In ACL syntax, `>...` adds a password and `<...` removes a password per Redis rules. **Never copy directly into a shell with history**: `>`/`<` also act as shell I/O redirection. The strings above are placeholders only.

### 13.4. Do not use resetpass instead of staged rotation

`resetpass` can wipe all configured passwords before applications switch to the new secret. `off` disables the account for new connections. In multi-node Redis Cluster/Sentinel setups, unsynchronized updates also cause intermittent failures when routing across endpoints.

Use canaries, a secret rotation plan, and authentication failure metrics; never rotate by deleting all credentials directly in production without rollback.

### 13.5. ACL GENPASS and password hashing

Redis offers `ACL GENPASS` in supporting versions to generate random secrets, and ACL supports password hash representations per corresponding syntax.

- Random secrets are sensitive; never record them in tickets/logs.
- The hash in an ACL file is not the credential the Java client sends during AUTH.
- Do not guess hash formats; verify your Redis version.
- Managed Redis may provide dedicated rotation/password APIs.
- Keep secret history and ACL change records secured per policy.

### 13.6. Open connections vs. new connections

Runtime ACL/password changes can affect both authenticated sessions and new connection attempts depending on specific rules. Do not assume an active connection pool proves **restart/failover will still authenticate**.

Test a new connection with the new secret, rotation under load, and rollback capability; avoid leaking passwords in Java exceptions or connection-string logs.

## 14. Java/Jedis: using proper ACLs instead of a superuser

### 14.1. Configuring username and password

Modern Jedis versions support configuring username, password, TLS, and connection options. Example illustrating a common API:

~~~java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisClientConfig;
import redis.clients.jedis.JedisPooled;

public final class RedisAclReaderDemo {
    public static void main(String[] args) {
        String username = System.getenv("REDIS_USERNAME");
        String password = System.getenv("REDIS_PASSWORD");

        if (username == null || username.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalStateException("Redis credential not configured");
        }

        JedisClientConfig clientConfig =
            DefaultJedisClientConfig.builder()
                .user(username)
                .password(password)
                .ssl(true)
                .build();

        // Host/TLS port are illustrative; requires certificate verification
        // and truststore per actual policy.
        try (JedisPooled redis = new JedisPooled(
                new HostAndPort("redis.example.internal", 6380),
                clientConfig)) {
            String cached = redis.get("cache:lesson:101");
            System.out.println(cached == null ? "MISS" : "HIT");
        }
    }
}
~~~

This example assumes a Jedis version containing those classes/constructors. Before production use, check dependency version, SSL context/certificate/truststore setup, timeouts, pooling, and actual class APIs. Port 6380 is illustrative, not a mandatory Redis TLS port.

### 14.2. Never log credentials or payloads

Do not do this:

~~~java
// INSECURE:
System.out.println("Redis password=" + password);
~~~

Instead, emit redacted role/namespace-level telemetry like `redis_request_failed{reason="noperm"}` or a correlation ID. Avoid using raw key names containing user IDs/PII as high-cardinality metric labels.

### 14.3. Separating credentials by responsibility

A Java application may hold multiple logical Redis clients with distinct permissions:

~~~mermaid
flowchart LR
    A["Lesson API"] --> B["Redis reader identity"]
    A --> C["Event publisher identity"]
    B --> D[("Redis")]
    C --> D
~~~

- Reader: only `GET`/`MGET`/`TTL` on `cache:lesson:*`.
- Publisher: `PUBLISH` on `course:events:*`.
- Background worker: `XREADGROUP`/`XACK` set on a required Stream key.

Separating service identities shrinks blast radius when one credential leaks and aids `NOPERM` analysis. Sharing one user across services creates an excessively broad combined privilege set.

### 14.4. A Java client may require extra initialization commands

Client libraries may send `PING`, `HELLO`, `CLIENT SETINFO`, or discovery/metadata commands depending on version and RESP mode. A profile with only `+get` may hit `NOPERM` **before `GET` is even called** if the driver needs initialization commands.

Resolution workflow:

1. Read exceptions/logs to identify the exact command.
2. Verify whether the library/version genuinely requires that command.
3. Add only the minimal appropriate command.
4. Re-run negative tests; never add `+@all` to let everything pass.
5. Re-check after upgrading client libraries.

### 14.5. Already-authenticated connections do not prove rotation is finished

A pool can hold old authenticated connections. After restart/failover, new connections may receive `WRONGPASS` if the new password was not synced to the target Redis node.

Test cold start, rolling restart, reconnect, and failover with the new username/password before revoking old credentials.

### 14.6. Redis ACL and Java business authorization

Redis ACL cannot automatically determine:

- Which user may view a private lesson.
- Whether a user belongs to the current tenant.
- Whether a Hash field holds sensitive data.
- Whether a payment request was submitted twice.

These rules must still be handled in the application and authoritative database. ACL is **defense in depth**, not a replacement for business authorization or transaction logic.

## 15. ACLs with Redis Cluster, Sentinel, and multi-node setups

### 15.1. Cluster: clients can route to multiple endpoints

A Cluster-aware client may bootstrap from seed A and subsequently route commands by hash slot to B/C. If A has `svc_lesson_reader` while B does not, a redirected command can fail with `WRONGPASS` or `NOPERM`.

~~~text
Client bootstraps from A: AUTH succeeds
  → computes hash slot for cache:lesson:101
  → B is owner or MOVED target
  → B lacks corresponding user/rules
  → operation fails authentication/authorization
~~~

Therefore, every Redis endpoint serving the workload must maintain consistent ACL state managed as part of the topology.

### 15.2. Do not assume ACLs replicate like application data

Redis replication, cluster gossip, and Sentinel serve distinct purposes. Never assume running `ACL SETUSER` on one node deploys the desired account/rules across all nodes/replicas/Sentinels automatically.

Use fleet/provider configuration management and verify on **every node clients can reach**, especially after promotion or resharding.

### 15.3. Sentinel control plane requires dedicated permissions

Sentinel monitors and coordinates primary/replica failover. Permissions needed for Sentinel tasks differ completely from a cache-reading API.

In supporting Redis versions, directives like `sentinel auth-user` and `sentinel auth-pass` configure credentials for Sentinel to connect to Redis data nodes. Consult Sentinel ACL requirements for your exact version: never copy a cache reader's `+get` profile expecting failover to work.

### 15.4. Per-component permission matrix

| Component | Minimal target privileges | Avoid |
|---|---|---|
| Cache reader | Read commands + cache key patterns | `+@all`, `~*` |
| Cache writer | Cache write commands + key namespace | Config, ACL mutation, unrelated keys |
| Pub/Sub publisher | `+publish` + `&channel-pattern` | Publishing to all channels |
| Pub/Sub subscriber | `+subscribe`/`+unsubscribe` + channel pattern | Uncontrolled wildcard subscriptions |
| Stream consumer | Required commands and Stream key | Deleting Streams, unconditional group resets |
| Monitoring exporter | Required health/metrics read commands | Modifying configs |
| Sentinel | Version-appropriate monitoring/failover commands | Reusing Java API credentials |
| Admin break-glass | Special admin rights, restricted network | Sharing credentials across all services |

### 15.5. ACL and Redis Cluster routing are two independent requirements

Even when ACL permits reading two keys, an `MGET` spanning two hash slots will still fail with `CROSSSLOT`. Conversely, sending to the right slot owner does not resolve `NOPERM`.

In Redis Cluster, ACL scope can use hash tags in key names:

~~~text
~cache:{tenant42}:lesson:*
~~~

This is a **glob key pattern**, not a Redis Cluster slot routing rule; curly braces are just literal key characters from ACL's viewpoint, whereas Redis Cluster applies hash-tag semantics when computing slots. Verify both authorization and routing.

### 15.6. HA and security do not replace durability

A valid `+set` privilege and successful Redis failover do not prove a write was replicated/durably stored across all replicas. Protecting critical Redis state still requires persistence/backups, RPO/RTO, data reconciliation, and idempotency.

## 16. Lua, Functions, modules, and isolation limits

### 16.1. Do not grant EVAL to an application merely for using Redis

Lua scripting/Functions enable multi-command logic on same-slot keys, but expand attack surface and CPU-blocking risks if granted too broadly.

If a service only runs `GET` and `SET`, there is no default reason to grant `+eval`, `+fcall`, or `+@scripting`. If a service requires Lua:

- Grant only the required commands.
- Restrict key namespaces and test with actual scripts.
- Never build dynamic key names from untrusted user input.
- Review CPU/time limits and failover behavior.
- Manage script/function sources and deployment versions.

### 16.2. Testing ACL key checks inside scripts/Functions requires live tests

A script can read `KEYS` and `ARGV` and execute internal Redis commands. Do not assume `+eval` bypasses ACL for accesses inside the script. Equally, do not run `ACL DRYRUN user EVAL ...` alone and assume it covers every key a script generates dynamically.

Run runtime tests on a lab dataset with permitted and forbidden keys under your exact Redis version and ACL function/script semantics.

### 16.3. Redis modules expand the command surface

RedisJSON, Search, or other modules introduce their own commands, which may have categories and key-argument conventions differing from core Redis. After enabling modules or upgrading Redis:

1. Inventory commands and keyspaces used by modules.
2. Check `ACL CAT` and command metadata if supported by the build.
3. Grant only the module commands actually needed.
4. Test positive/negative cases per module docs.
5. Monitor `NOPERM` and regressions on deployment.

Never assume `+@read` always covers required JSON/Search commands or that every module command is guarded the way its name suggests.

### 16.4. ACL selectors are an advanced feature

Recent Redis releases support **ACL selectors** to express multiple independent command/key permission sets within a single user, beyond the primary rule set. They have specific syntax/semantics, including how command and key conditions combine.

Exercise extreme care: adding a selector can **broaden** a user's privileges beyond the primary rule if it allows a new command/key combination. Use selectors only when:

- Supported by your Redis version.
- Every selector's exact scope is understood.
- Policy review has been conducted.
- `ACL DRYRUN`/runtime tests cover out-of-scope keys.

Never add selectors by guesswork assuming they always narrow permissions.

### 16.5. ACL is not a complete data sandbox

Key patterns constrain key access per Redis command semantics, yet do not natively provide:

- Field-level access control inside a Hash.
- Per-value/element access control in Sets/Sorted Sets.
- Business authorization per student/tenant.
- Per-Redis-user rate limiting or bandwidth quotas.
- Strict CPU/RAM isolation between workloads.
- Security guarantees if the client can run non-key-bound admin commands.

Carefully examine metadata/key-listing commands, module commands, and scripting capabilities when building multi-tenant models. Under strict isolation requirements, separating Redis deployments/credentials/network scopes may be better than relying solely on ACL patterns.

## 17. Protecting ACL with defense in depth

### 17.1. Never expose Redis directly to the Internet

A Redis instance with solid ACLs yet an open public port still risks brute-forcing, abuse, or misconfiguration. Combine firewall/private networking, TLS, dedicated ACL credentials, logging/auditing, and version patching.

`protected-mode` and `bind` help within their scope, but **do not replace** network policies, ACLs, or TLS. Managed Redis may rely on its own VPC/firewall controls.

### 17.2. Least privilege must pair with secret lifecycle

| Layer | Measures |
|---|---|
| Network | Allow only authorized services/subnets to connect |
| Transport | TLS with proper certificate validation |
| Authentication | Dedicated user/service credentials, strong passwords |
| Authorization | Command allowlist + key/channel patterns |
| Application | Tenant/business authorization and input validation |
| Observability | ACL failures, config drift, redacted logs |
| Operations | Rotation, ACL backups, break-glass, restore tests |
| Data | Encryption/retention/RPO per business needs |

### 17.3. Beware administrative commands without key arguments

Commands like config mutation, database flushing, or ACL mutation **do not rely on a normal Redis key** to limit impact. Setting `~cache:*` while leaving admin commands granted still yields vast privileges.

Thus, the command allowlist is the first line of defense; key/channel restrictions are the next. Never rely on key patterns to protect against a granted `FLUSHALL`.

### 17.4. Negative testing must be mandatory in CI/CD

An authorization test suite should verify:

- App reader reads only the cache namespace.
- App reader cannot write/delete or invoke admin commands.
- Publisher publishes only to permitted channels.
- Subscriber cannot subscribe to out-of-scope channels.
- Stream worker cannot delete the Stream or reset groups.
- Old secrets are rejected after rotation.
- Every Cluster node matches the same profile.
- After Redis/Jedis upgrades, initialization commands still work without over-granting rights.

### 17.5. Do not rely solely on ACL to protect sensitive data

If one Redis key stores both public and private fields, ACL key patterns cannot enforce per-field access. When strict per-tenant protection is required, consider splitting keys/instances, appropriate encryption, API-level authorization, and matching RPO/retention decisions.

## 18. Practicing ACL: from minimal profiles to negative testing

**Safety:** practice only on an authorized Redis lab or staging instance with test accounts and test data. Never run `ACL LOAD`, `ACL LOG RESET`, `FLUSHALL`, or modify `default` or admin accounts in production to test permissions. Strings like `>CHOOSE_UNIQUE_SECRET` are placeholders: **never use them as real passwords** and never paste them into shell commands with history or redirection.

### Exercise 1 — Exploring users and categories

~~~redis
ACL WHOAMI
ACL USERS
ACL CAT
ACL CAT read
ACL CAT pubsub
~~~

**Task:** distinguish current user, user list, and command categories. Explain why `+@read` is not equivalent to `+get` alone.

### Exercise 2 — Creating a key-restricted reader

~~~redis
ACL SETUSER svc_lesson_reader reset on >CHOOSE_UNIQUE_SECRET ~cache:lesson:* +get +mget +exists +ttl +pttl +type +ping
ACL GETUSER svc_lesson_reader
~~~

**Task:** explain each rule and how to verify the user truly reads only the `cache:lesson:*` namespace.

### Exercise 3 — Side-effect-free positive and negative tests

~~~redis
ACL DRYRUN svc_lesson_reader GET cache:lesson:101
ACL DRYRUN svc_lesson_reader GET session:user:42
ACL DRYRUN svc_lesson_reader SET cache:lesson:101 x
ACL DRYRUN svc_lesson_reader FLUSHALL
~~~

**Task:** build an ALLOW/DENY table; distinguish command vs. key permission denials. `ACL DRYRUN` does not execute `FLUSHALL`.

### Exercise 4 — MGET with an out-of-scope key

~~~redis
ACL DRYRUN svc_lesson_reader MGET cache:lesson:101 cache:lesson:102
ACL DRYRUN svc_lesson_reader MGET cache:lesson:101 session:user:42
~~~

**Task:** why does a single non-matching key cause the whole command to be denied? What extra constraint applies in Redis Cluster beyond ACL?

### Exercise 5 — Separating read-only and write scope on Redis 7+

On Redis supporting `%R~` and `%W~` permissions:

~~~redis
ACL SETUSER svc_lesson_editor reset on >CHOOSE_UNIQUE_SECRET %R~cache:lesson:* %W~cache:lesson:draft:* +get +mget +set +ping
ACL DRYRUN svc_lesson_editor GET cache:lesson:published:101
ACL DRYRUN svc_lesson_editor SET cache:lesson:draft:101 value
ACL DRYRUN svc_lesson_editor SET cache:lesson:published:101 value
~~~

**Task:** state expected outcomes and how to design an alternative on older Redis versions lacking this feature.

### Exercise 6 — Publisher restricted to one channel namespace

~~~redis
ACL SETUSER svc_event_publisher reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +publish +ping
ACL DRYRUN svc_event_publisher PUBLISH course:events:42 hello
ACL DRYRUN svc_event_publisher PUBLISH internal:ops hello
~~~

**Task:** explain why `~course:events:*` does not protect Pub/Sub channels and why `&*` is too broad for this service.

### Exercise 7 — Subscriber and pattern subscriptions

Design a user with only `+subscribe +unsubscribe` and `&course:events:*`.

**Task:** test valid subscriptions and forbidden channels in a Redis lab. If `PSUBSCRIBE` is needed, additionally verify command permissions, wildcard channel pattern semantics, and restrictions against subscribing to all channels.

### Exercise 8 — Redis Streams are keys

A consumer needs `XREADGROUP` and `XACK` on key `stream:course-events`.

**Task:** select `~stream:course-events` and an appropriate command allowlist; explain why not to use `&stream:course-events` or grant `XTRIM`/`XDEL` to a consumer not responsible for retention.

### Exercise 9 — Reset and ACL rule ordering

~~~redis
ACL SETUSER svc_demo reset on >CHOOSE_UNIQUE_SECRET ~cache:* +get +set
ACL GETUSER svc_demo
ACL SETUSER svc_demo -@all +get
ACL GETUSER svc_demo
~~~

**Task:** explain which privileges are removed, which remain, and why you should not assume `ACL SETUSER +get` automatically resets old permissions.

### Exercise 10 — Key patterns do not filter Hash fields

Suppose key `user:42:profile` contains fields `name`, `email`, and `privateNote`.

**Task:** demonstrate that `~user:42:profile` does not restrict `HGET privateNote`. Propose schema/key splitting or Java authorization.

### Exercise 11 — Evidence-based NOPERM investigation

In a lab, trigger one denied command and inspect:

~~~redis
ACL LOG 10
ACL GETUSER svc_lesson_reader
~~~

**Task:** classify command/key/channel denial, record redacted logs, and do not wipe real environment logs with `ACL LOG RESET`.

### Exercise 12 — Zero-downtime secret rotation

Rehearse adding a new secret, switching a Java client to the new secret, verifying a new connection, revoking the old password, and confirming the old secret fails on new connections.

**Task:** include timeline and rollback, explaining why running `resetpass` too early can cause an outage.

### Exercise 13 — ACL persistence

On a Redis lab configured with the proper ACL file/config mechanism, change a valid rule and save/restart per runbook.

**Task:** do the user/rules survive restart? When can `ACL SAVE` fail? Why is `ACL LOAD` not a read command?

### Exercise 14 — ACL policy drift on Redis Cluster failover

A client has a valid user on primary A, but lacks it on primary B after `MOVED` or failover.

**Task:** design login/command/namespace checks across nodes and a credential sync workflow that never logs secrets.

### Exercise 15 — Jedis integration over TLS

Use the `RedisAclReaderDemo` example with a cache-reader account.

**Task:** verify cold start, TLS endpoint, `GET` permissions, `NOPERM` on `SET`, reconnect, and secret rotation handling. Never widen permissions to `+@all` for a bootstrap command.

### Exercise 16 — Multi-tenant and module review

A Java service uses keys `tenant:{tenantId}:profile` and ACL `~tenant:* +@read`, while planning to add RedisJSON.

**Task:** identify risks of overly broad key patterns, unvalidated tenant IDs, missing field-level isolation, module commands, and shared resource contention. Design negative tests before and after upgrade.

### Exercise 17 — Break-glass before disabling default user

The organization wants to disable `default` and all passwordless users.

**Task:** draft a checklist covering an alternative admin account, console recovery, permissions, config persistence, new connection testing, approval, auditing, and rollback. **Do not execute the change in production as an exercise.**

## 19. Common mistakes and self-check questions

### 19.1. Table for resolving ACL misconceptions

| Misconception | Why it is wrong | Approach |
|---|---|---|
| "Redis has a password so every service is safe" | A single credential might carry `+@all` | Dedicated least-privilege user per service |
| "+@read only permits GET" | Category can be broad and change across versions | `ACL CAT read`, specific allowlist |
| "~cache:* restricts Pub/Sub" | `~` is a key pattern | Use `&channel-pattern` |
| "&stream:* protects Redis Streams" | Streams are keys, not channels | Key pattern for Streams |
| "Key pattern filters Hash fields" | Permission applies to keys, not individual fields | Split schema + app authorization |
| "ACL SETUSER replaces all old rules" | Rules can append/accumulate | Intentional `reset`, `ACL GETUSER` |
| "ACL DRYRUN ALLOW means the command succeeds" | DRYRUN does not execute or check business logic | Runtime lab tests |
| "+@all ~cache:* is already safe" | Admin commands may not be constrained by key patterns | Command allowlist |
| "ACL acts as a rate limiter" | Does not set per-user QPS/CPU quotas | Rate limiting and resource isolation |
| "Setting an account on one Cluster node is enough" | Clients route/failover to other nodes | Fleet-wide synchronized policies |
| "Rotate password immediately using resetpass" | Older clients cannot open new connections | Staged overlapping rotation |
| "ACL SAVE always works" | May require `aclfile` configuration | Check deployment persistence |
| "ACL LOG contains no sensitive data" | May hold client/key/channel metadata | Redaction and restricted viewing |
| "Redis ACL replaces TLS" | ACL does not encrypt network traffic | TLS + ACL + firewall |
| "Redis privileges protect all tenants" | Business/field-level checks remain essential | App authz, schema/isolation |
| "NOPERM errors only come from app code" | Can result from ACL drift across Redis nodes | Audit topology/configs |

### 19.2. Self-check questions

1. Which components does Redis ACL manage across users, commands, keys, and channels?
2. Why is a Redis user not synonymous with a learning-platform login user?
3. Is `+@read` a command category or a user group?
4. How does authentication differ from authorization?
5. Why can an unrestricted `default` user be dangerous?
6. What effects do `on`, `off`, and `nopass` have?
7. Which command verifies the username of the current connection?
8. How does `ACL GETUSER` differ from `ACL USERS` and `ACL LIST`?
9. How does `+get` differ in breadth from `+@read`?
10. How do `-@all` and `reset` differ in rule scope?
11. Why does rule order in `ACL SETUSER` matter?
12. Is key pattern `~cache:lesson:*` a regex?
13. Can a user read keys with only a key pattern and no command permission?
14. What happens if `MGET` passes two keys and only one matches the pattern?
15. Can Redis ACL restrict `HGET` by individual field?
16. What are `%R~`, `%W~`, and `%RW~` used for?
17. Which Redis version requirement applies before using read/write key scope separation?
18. How does `&course:events:*` differ from `~course:events:*`?
19. Why is `&*` unsuitable for a publisher emitting only one namespace?
20. What command and channel permissions do `PUBLISH` and `SUBSCRIBE` require?
21. If using `PSUBSCRIBE` with wildcards, what must be tested?
22. Why do Redis Streams need `~stream:...` instead of channel permissions?
23. Does a Stream consumer need `XTRIM` and `XDEL`?
24. What permissions can `ACL DRYRUN` test without executing commands?
25. Does `ACL DRYRUN` returning ALLOW prove a Redis Cluster slot is valid?
26. How do `NOAUTH`, `WRONGPASS`, and `NOPERM` differ?
27. What sensitive data can `ACL LOG` expose if pasted into tickets?
28. Why must `ACL LOG RESET` never be run casually?
29. When are `ACL SAVE`/`ACL LOAD` used, and what is the risk of `LOAD`?
30. Do runtime ACL changes always survive restarts or pod recreations?
31. Should secret rotation add a new credential first or delete all old passwords first?
32. Which extra initialization commands might a Java client send besides `GET`?
33. What deployment flaw is suggested by `WRONGPASS`/`NOPERM` after failover/reshard?
34. Why does Sentinel need a different service account from a Java cache reader?
35. How do Redis Lua/Functions/modules change ACL reviews?
36. Does ACL replace per-tenant authorization, firewalls, or TLS?
37. Why does Redis ACL not automatically enforce per-user memory/QPS quotas?
38. When must Redis deployments be separated instead of just adding key patterns?
39. Why must an alternative admin account and rollback exist before disabling `default`?
40. Outline a least-privilege design/testing workflow from API command inventory to production canary.

## 20. Summary and Redis ACL operational checklist

### 20.1. Selection matrix

| Need | Suitable rule/tool | Notes |
|---|---|---|
| Reader service reading cache | `+get +mget +exists ~cache:lesson:*` | Grant no unneeded commands |
| Writer service writing cache | `+set` and writer key pattern | Write access only where authorized |
| Broad reads, narrow writes | `%R~...`, `%W~...` | Requires supporting Redis version |
| Publisher emitting one event type | `+publish &course:events:*` | Avoid `&*` unless required |
| Subscriber receiving events | `+subscribe +unsubscribe &...` | Test `PSUBSCRIBE` separately |
| Redis Streams consumer | `~stream:...` + needed command set | Streams are Redis keys |
| Inspect users/rules | `ACL GETUSER`, `ACL CAT` | Requires appropriate read privilege |
| Check ALLOW/DENY | `ACL DRYRUN` | Does not replace runtime tests |
| Investigate NOPERM | `ACL LOG`/GETUSER/DRYRUN | Redact sensitive info |
| Rotate credentials | Add new → roll out → revoke old | Test new connections |
| Persist ACL config | ACL file/config-managed workflow | Never assume runtime persists automatically |
| Redis Cluster/Sentinel | Dedicated users + synced deployment | Test failover and routing |
| Multi-tenant needing strong isolation | Multi-layer authz + split namespaces/deployments | ACL is not field-level |
| Admin/break-glass | Dedicated user, network-restricted | Has recovery and auditing |

### 20.2. ACL deployment checklist

- [ ] Inventoried actual commands of every Java service, Redis Stream worker, and publisher/subscriber.
- [ ] Every service has a dedicated Redis user or a documented justification for sharing.
- [ ] No ordinary service uses `+@all`, `~*`, or `&*` unnecessarily.
- [ ] Production users do not use `nopass`, and credentials are generated securely.
- [ ] Redis is protected by network policies/firewalls and proper TLS/certificate verification.
- [ ] Command permissions use the smallest viable allowlist.
- [ ] `ACL CAT`/command metadata verified against the actual Redis version/modules.
- [ ] Key patterns strictly bound namespaces without mixing tenants accidentally.
- [ ] Channel patterns use `&pattern`, never substituted with key patterns.
- [ ] Redis Streams protected by key scope and required consumer-group commands.
- [ ] If using `%R~`/`%W~`, Redis version supports it and runtime tests passed.
- [ ] Negative tests cover dangerous commands, out-of-namespace keys, and out-of-scope channels.
- [ ] `ACL DRYRUN` used where supported; no destructive tests run in production.
- [ ] ACL events/logs have restricted viewing and redaction.
- [ ] Admin/break-glass access verified before narrowing the `default` user.
- [ ] ACL config properly persisted and tested across Redis restarts.
- [ ] All traffic-serving Redis nodes have ACLs synchronized by role.
- [ ] Java client cold start/reconnect/failover/secret rotation tested in lab.
- [ ] Lua/Functions/module commands tested against the specific Redis version.
- [ ] No assumption that Redis ACL replaces application authorization, TLS, backups, or RPO.
- [ ] Canary rollout, `NOPERM`/`WRONGPASS` alerts, rollback, and accountable owner in place.

**Key takeaways:** Redis ACL must combine **user authentication**, **command allowlists**, **key patterns**, and **channel patterns**. `+@read` is a command category; `~cache:lesson:*` restricts keys; `&course:events:*` restricts Pub/Sub channels. They govern distinct dimensions. On supported Redis versions, `%R~` and `%W~` separate read/write key scopes, yet do not enforce field, tenant, or CPU/RAM permissions. A reliable workflow is **build rules from actual needs → test ALLOW and DENY → persist/sync configuration → canary deploy → monitor failures and rotation → keep rollback ready**. This is one defense-in-depth layer alongside TLS, private networking, secret management, business authorization, and safe data design.
