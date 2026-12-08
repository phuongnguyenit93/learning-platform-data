# ACL LOG, Security Logging, and Handling Access Denials in Redis

A normally functioning Java application suddenly reports `NOPERM` after rotating Redis accounts. A Redis Streams worker fails `XREADGROUP` even though `PING` succeeds. Another service hits `WRONGPASS` immediately after a secret rotation. Operations needs quick answers: **did the connection authenticate, and was access denied on the command, the key, or the Pub/Sub channel?** Simply escalating privileges to `+@all ~*` just to "get it working again" turns a configuration issue into a security vulnerability.

Redis 6+ provides **Access Control Lists (ACL)** per user. In Redis Open Source, **`ACL LOG`** lets administrators inspect recent security events caused by failed authentication or ACL authorization checks. This lesson covers reading every field of `ACL LOG`, classifying denials, correlating with Java errors, collecting logs safely, and adjusting privileges under the **principle of least privilege**.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Examples apply to Redis used as caches, sessions, counters, Streams, replication, and Redis Cluster/Sentinel in Java architectures. Content focuses on **monitoring and handling access privileges**, not scanning third-party Redis servers.

**Key principle:** `ACL LOG` is an **in-memory buffer of recent denial events in Redis**, not an immutable audit log, does not record successful operations, and **does not replace** server logs, application logs, network logs, SIEM, backups, or security policies.

## 1. Which problem does ACL LOG solve?

Redis ACL uses rules to decide which user can execute which commands and touch which keys or channels. When an operation is denied, the client typically gets a clear error; Redis can also append an event to `ACL LOG` for operator analysis.

```mermaid
flowchart TD
    A["Java / redis-cli sends command"] --> B{"Connection authenticated?"}
    B -->|"Bad AUTH/HELLO"| C["WRONGPASS / auth failure"]
    B -->|"Valid"| D{"Command permitted by ACL?"}
    D -->|"No"| E["NOPERM: command"]
    D -->|"Yes"| F{"Key or channel valid?"}
    F -->|"No"| G["NOPERM: key / channel"]
    F -->|"Yes"| H["Command reaches execution"]
    C --> L["ACL LOG: reason=auth"]
    E --> M["ACL LOG: reason=command"]
    G --> N["ACL LOG: reason=key/channel"]
```

The diagram only illustrates ACL check points. Exact ordering and messages vary by command, Redis version, and context (`MULTI`, Lua, modules); **do not infer from the diagram that every Redis error enters `ACL LOG`**.

| Operational question | Where to find evidence |
| --- | --- |
| Wrong username/password? | `WRONGPASS` reply, `reason=auth` event |
| User lacks command privilege? | `NOPERM`, `reason=command`, `ACL GETUSER` |
| User may run `GET` yet not read this key? | `reason=key`, key patterns and read/write permissions |
| Worker disallowed from `SUBSCRIBE` on a channel? | `reason=channel`, ACL Pub/Sub patterns |
| Client cannot reach Redis? | DNS/TCP/firewall/TLS/server logs; **may not appear in `ACL LOG`** |
| Permitted script fails with data error? | Command/application error; **not necessarily an ACL denial** |
| Who successfully read data yesterday? | **Cannot be proven from `ACL LOG` alone** |

## 2. Syntax, versions, and administrative privilege scope

Redis Open Source commands:

```redis
ACL LOG
ACL LOG 20
ACL LOG RESET
```

- `ACL LOG` without arguments returns up to the **10 most recent entries**.
- `ACL LOG 20` fetches up to **20 entries**, newest first.
- `ACL LOG RESET` **deletes existing entries from the ACL log**. This is an **evidence-modifying operation**, not a status-inspection command.
- Read complexity is **O(N)** where N is the number of entries returned; avoid polling thousands of entries unrestrained every second.

`ACL LOG` has existed since **Redis Open Source 6.0.0**. Fields such as `entry-id` and timestamps were added in **Redis 7.2**; the lab uses Redis 7.4 so those fields can be observed.

**Distinguish Redis OSS from managed services:** Redis compatibility documentation notes `ACL LOG` **is not directly supported** in Redis Software and Redis Cloud for the listed product scope. For Amazon ElastiCache, MemoryDB, or other Redis-compatible services, check **actual product/engine version documentation** for support/permissions and audit mechanisms rather than inferring from the name "Redis." When unavailable, use the logging/auditing tools provided by that service; **never try bypassing admin restrictions**.

### Who may call ACL LOG?

The command belongs to administrative and sensitive categories (`@admin`, `@slow`, `@dangerous` in Redis OSS). **Never grant `+acl` or `+@admin` to all Java services** just so applications can read logs themselves. Use approved operator/collector accounts with network limits and separate auditing.

## 3. Four reason types: auth, command, key, and channel

The `reason` field typically holds one of four values:

| `reason` | What Redis denied | Typical scenario | Remediation direction |
| --- | --- | --- | --- |
| `auth` | Authentication via `AUTH`/`HELLO` failed | Password just rotated, wrong username | Verify secret, username, and auth mechanism |
| `command` | User not allowed to run command | Cache reader calls `SET`, worker calls ungranted `XGROUP` | Review command and granted privileges |
| `key` | User may run command yet cannot touch key per ACL | `GET private:session:1` outside allowed prefix | Check patterns, tenant scope, R/W ACL |
| `channel` | User may not use Pub/Sub channel | `SUBSCRIBE private:alerts` outside allowlist | Check channel patterns and subscribe rights |

**Do not equate every `NOPERM` with a password error.** Reaching command/key/channel checks means the connection has an identity, yet its **effective privileges do not match**.

### Education application example

A service that only reads course cache:

```text
User: course_cache_reader
Permitted commands: PING, GET, MGET
Permitted keys: edu:cache:course:*

GET edu:cache:course:42      -> may succeed
SET edu:cache:course:42 x    -> command denied
GET edu:session:user:9       -> key denied
```

If the app genuinely needs `SET` for a cache-aside strategy, design the right user/role and test it—**never open `+@all ~*`** to solve one specific command.

## 4. Structure of an ACL LOG entry

On recent Redis OSS, an entry can contain the following fields:

| Field | Meaning | How to use |
| --- | --- | --- |
| `count` | Number of similar events collapsed within roughly a **60-second** window | Do not treat one entry as always one denial |
| `reason` | `auth`, `command`, `key`, `channel` | Classify the error |
| `context` | `toplevel`, `multi`, `lua`, or `module` | Identify where the command was denied |
| `object` | Denied command or associated resource | Isolate the missing policy |
| `username` | Associated user, including supplied username on bad auth | Map to service/account; never assume username was authenticated |
| `age-seconds` | Age of the event relative to query time | Tell fresh events from stale ones |
| `client-info` | Connection details triggering the event (ID, address, etc.) | Trace source; may hold sensitive data |
| `entry-id` | Monotonic ID within the Redis process; since 7.2 | Detect new entries and gaps |
| `timestamp-created` | Unix timestamp in ms when entry was created; since 7.2 | Build timelines |
| `timestamp-last-updated` | Unix timestamp in ms when entry was updated; since 7.2 | Track aggregated events |

**Illustrative example output**, not an actual lab run:

```text
1) "count"                   4
   "reason"                  "key"
   "context"                 "toplevel"
   "object"                  "edu:private:profile:17"
   "username"                "course_cache_reader"
   "age-seconds"             "3.5"
   "client-info"             "id=... addr=10.20.0.5:... cmd=get ..."
   "entry-id"                42
   "timestamp-created"       1730000000000
   "timestamp-last-updated"  1730000040000
```

Values above are **hypothetical**, not simulating RESP2/RESP3 byte-for-byte. When integrating, **parse by field names** rather than relying on line order or assuming a fixed field count.

### Easy-to-miss details

- `object` can be a **key name**, command, or context-related detail; avoid exposing it verbatim on public dashboards.
- `username` in `reason=auth` reflects the **attempted username**, not proof the caller is that user.
- `client-info` shows the IP/port seen by Redis, which may be a NAT/proxy IP rather than the end device's IP.
- `entry-id` is meaningful only per **process lifetime and identity**; detect new epochs after restarts.
- On Redis OSS before 7.2, **do not rely on `entry-id` or timestamp fields**, as they may not be emitted.

## 5. Count, event collapsing, and storage limits

`ACL LOG` does not necessarily create **one entry per denied command**. Redis can **collapse similar events within about 60 seconds**, incrementing the entry's `count`. Hence these two alerts differ:

```text
5 ACL LOG entries
≠ 5 denials

Entry A: count=15, reason=command
Entry B: count=3,  reason=auth
=> just these two entries represent 18 events per collapsing rules.
```

### In-memory ACL LOG ring buffer

Redis keeps `ACL LOG` in memory with the setting:

```redis
CONFIG GET acllog-max-len
```

In Redis OSS, default sample configs commonly use:

```conf
acllog-max-len 128
```

**128 is a common example/default**, never assume it is the actual value without `CONFIG GET`. When logs exceed the cap, **older entries are evicted**. A large auth-failure burst can push investigative events out of the buffer rapidly.

### Not a durable log

| Action/situation | Consequence |
| --- | --- |
| Redis process restart | In-memory `ACL LOG` does not persist reliably across restarts |
| `ACL LOG RESET` | Wipes existing entries |
| Exceeding `acllog-max-len` | Old entries get pushed out |
| Collector temporarily offline | Can miss events, especially at high rates |
| Existing entry updates `count` | Does not mint a new `entry-id` per denial |
| Multi-process Replica/Sentinel/Cluster | Each process maintains its own local log view |

For long-term evidence retention, **poll periodically into a centralized log system with independent access controls, retention, and protection policies**.

## 6. ACL LOG vs. server logs, audit trails, SLOWLOG, and MONITOR

| Source | What it records | Suited for | Limitations |
| --- | --- | --- | --- |
| `ACL LOG` | Recent auth failures and ACL denials | Analyzing privilege denials | Does not log successful commands; bounded ring buffer |
| Redis server log | Startup, connection/replication, loglevel warnings | Operations, process errors, topology | Not a full command audit; depends on config |
| Java application log | Request ID, service, exceptions, timestamps, logic | Assessing business impact | Sees only what app logs; must avoid secrets |
| Firewall/SG/NetworkPolicy logs | Network flows allowed/dropped | Network-layer denials | Unaware of Redis ACL commands |
| TLS/proxy/load balancer logs | Connections, certificates/handshakes | Transport diagnostics | Blind to inner Redis privileges |
| `SLOWLOG` | Commands exceeding execution threshold | Performance | Not a security log |
| `MONITOR` | Near-real-time command stream | Narrowly authorized debugging | High overhead, privacy risk, non-durable |
| SIEM/audit platform | Aggregated events, retention, correlation | Long-term investigations, compliance | Quality depends on sources and ingest policy |

**Never treat `ACL LOG` as a guaranteed record of every key read by a user.** A permitted `GET` does not generate an `ACL LOG` entry. For business-level access auditing of successful reads, instrument at the API/service layer or use managed service audit features.

## 7. Classifying Redis errors on the client side

Typical scenarios:

| Client receives | Primary possibility | Guaranteed in ACL LOG? | Where to investigate |
| --- | --- | --- | --- |
| `WRONGPASS` | Bad username/password, user `off`, or invalid credentials | `auth` events are what `ACL LOG` records | Secret/rotation, username |
| `NOAUTH` | Unauthenticated | Not necessarily an `auth` ACL-denial like bad `AUTH` | When does client send `AUTH`? |
| `NOPERM` command | Authenticated yet missing command | `reason=command` | `ACL GETUSER` / `ACL DRYRUN` |
| `NOPERM` key | Key outside ACL scope | `reason=key` | Key builder/patterns, R/W ACL |
| `NOPERM` Pub/Sub | Channel outside allowlist | `reason=channel` | Channel ACL, subscription path |
| `DENIED ... protected mode` | Redis protected mode blocked | **Do not assume `ACL LOG` auth failure** | Protected mode/bind/network |
| `Connection refused` | No matching TCP listener | No, connection never reached ACL | Bind, port, service state |
| `Connection timed out` | Firewall/routing/timeout | Not necessarily | SG/NetworkPolicy/routing |
| TLS handshake error | Protocol/cert/CA/client-auth mismatch | Not necessarily | TLS endpoint/certificate |
| `READONLY` | Writing to a replica | Not an ACL deny | Sentinel/Cluster routing |
| `OOM` | Maxmemory/noeviction | Not an ACL deny | Memory, eviction, quotas |
| `CROSSSLOT` | Keys in different Cluster hash slots | Not an ACL deny | Key design and hash tags |

**An exception string is not the root cause.** Record error code, endpoint, user role, command template, and request ID; correlate with `ACL LOG` by exact node and timestamp.

## 8. Inspecting users and effective permissions

Admin/inspection commands:

```redis
ACL WHOAMI
ACL USERS
ACL GETUSER course_cache_reader
ACL LIST
ACL CAT
```

| Command | Meaning |
| --- | --- |
| `ACL WHOAMI` | User bound to current connection |
| `ACL USERS` | List of usernames |
| `ACL GETUSER username` | Effective rules for that user |
| `ACL LIST` | All rules in ACL configuration format |
| `ACL CAT` | Command categories |

**Security warning:** `ACL LIST`/`ACL GETUSER` can expose password hashes or privilege metadata; never paste raw output into public tickets or weakly protected logs. Restrict read access to ACL inspection as well.

### A proper inspection workflow

1. Identify **which user the app actually uses**; never guess from secret names.
2. Run `ACL WHOAMI` on a representative connection when safe.
3. Administrators read `ACL GETUSER`, comparing commands and key/channel patterns.
4. Use `ACL DRYRUN` on Redis OSS 7+ to **check permissions without executing test commands**.
5. Modify privileges only with a map of required operations, reviewers, and negative/positive tests.

Never set a user to `+@all ~* &*` to "see if it's a permissions error" in production: that removes all command, key, and channel boundaries.

## 9. ACL DRYRUN: testing before loosening privileges

Redis Open Source 7+ supports:

```redis
ACL DRYRUN course_cache_reader GET edu:cache:course:42
ACL DRYRUN course_cache_reader SET edu:cache:course:42 "new-value"
ACL DRYRUN course_cache_reader GET edu:private:session:1
```

`ACL DRYRUN` simulates permission checks for a user against a command and arguments **without executing side effects**. It returns `OK` if ACL permits it or describes the denial reason; this **differs from confirming a business command succeeded**.

**Never use `ACL DRYRUN` to prove Redis updated a key or that permissions match across all Cluster processes.** It checks ACL only on the queried node, on versions supporting the command. If a managed service lacks the command, use the provider's IAM/RBAC/ACL testing mechanisms.

### Why is DRYRUN helpful during investigations?

```text
App gets NOPERM on XADD edu:events:course:42 ...
Admin checks ACL GETUSER -> missing XADD or missing key pattern.
Admin runs ACL DRYRUN ... XADD ... -> confirms rule mismatch.
Adjust exact needed privilege, then test in staging.
```

This avoids granting `+@write` for all keys or running live write commands on serving data.

## 10. Designing ACLs per least privilege

A service reading course cache and a worker processing Streams require **two distinct identities**:

| Identity | Duty | Suggested privileges | Must not be granted |
| --- | --- | --- | --- |
| `course_reader` | Read cache metadata | `+get +mget +ping`, key prefix `edu:cache:course:*` | `+set`, `+flushall`, `+config` |
| `course_cache_writer` | Populate/invalidate cache | `+get +set +del +ping` in approved prefix | Admin commands, keys outside prefix |
| `stream_worker` | Read, ACK, update processing state | Only `XREADGROUP`/`XACK` and genuinely used commands/keys | Full Redis access |
| `redis_operator` | Observe/operate Redis | Approved admin commands | Embedding credentials in apps |
| `security_collector` | Collect authorized events | Only log-reading rights per supported policy | Key writes, unnecessary ACL edits |

Example Redis ACL rule format:

```text
user course_reader on >REPLACE_WITH_STRONG_SECRET resetkeys ~edu:cache:course:* +ping +get +mget
```

This is an **illustrative config**, not a production-usable password. Real rules should start from deny-by-default and manage secrets separately.

### Distinguishing command permissions from key permissions

`+get` permits the **`GET` command**, yet keys must still match granted patterns; conversely, `~edu:cache:*` does not permit every command. **Both privilege types are required simultaneously.**

Redis 7+ supports read/write-separated patterns like `%R~pattern`, `%W~pattern`, or `%RW~pattern` in suitable configs. Never copy syntax from newer versions onto Redis 6 without checking.

## 11. Auth failures: handling WRONGPASS with evidence

When `reason=auth` appears:

1. Identify the **attempted username** (never assume it was authenticated).
2. Inspect `client-info.addr` and NAT/proxy mappings to find the real source.
3. Correlate timestamps across Redis, deploys, and secret rotation schedules.
4. Verify user `on/off` state, auth mode (`AUTH`/`HELLO`), and client username/password.
5. Check whether errors hit **one service** or multiple services.
6. If secret leakage or abnormal credential stuffing is suspected, trigger incident procedures and network controls.

### Unsynchronized rotation

```text
T0: Secret manager issues new secret to Redis.
T1: Some Java pods still hold the old secret.
T2: Connection pool opens new connection -> WRONGPASS.
T3: ACL LOG records auth failures for user on old secret.
```

**The right fix** is restoring a two-phase rotation, updating secret delivery/reconnects, checking users, and recycling connection pools. Never disable authentication or revert Redis to `nopass` to mask errors.

### Avoid leaking credentials during investigation

Never place passwords in:

- Command-line arguments visible in process lists.
- Uncontrolled screenshots/tickets/logs.
- Connection URIs showing `user:password` on monitoring dashboards.
- Client debug output printing full configurations.

Prefer secret managers, SDK-supported credential delivery, and policy-compliant redaction tools.

## 12. Command denials: missing command or missing category?

A read-only cache Java service calls:

```redis
SET edu:cache:course:42 "updated"
```

Without `+set`, Redis may return:

```text
NOPERM User course_reader has no permissions to run the 'set' command
```

`ACL LOG` identifies `reason=command` and the corresponding `object`. Yet **do not automatically grant the command**. Instead:

1. Verify whether that behavior is legitimate for the service.
2. Check if a live code path diverges from docs (cache-aside writer vs. reader).
3. Check for new commands introduced by a Redis client/library upgrade.
4. If genuinely required, grant **strictly the right command** for the key-scoped user.
5. Test with `ACL DRYRUN` and staging functional tests.

### Command categories are convenient yet risky

`+@read` or `+@write` encompasses far more than a couple of specific commands. Some admin subcommands have dedicated permissions like `+config|get` or `+config|rewrite` depending on version. Read `ACL CAT` and effective permissions before granting broad categories.

**Never grant `+@admin` or `+@dangerous` to an application user just to make one command pass.**

## 13. Key denials: wrong key pattern or data boundary?

Suppose a user has:

```text
~edu:cache:course:*
+get
```

The application sends:

```redis
GET edu:cache:course:42
GET edu:session:user:42
```

The first `GET` is permitted; the second is denied because the key falls outside the pattern. Verify:

- What key name does the **actual key builder** emit—did a version/tenant prefix change?
- Does a pattern accidentally span all tenants or namespaces?
- Is the API accessing keys outside the service's boundary?
- For multi-key commands, are all keys within permitted scope?
- Redis Cluster hash tags/slots do not change **ACL key-pattern semantics**.
- Does your Redis version support the read/write selectors being used?

### Never open unbounded wildcards to fix one key

Use `~edu:cache:course:*` or an appropriately narrow scope instead of `~*`, **avoiding accidentally letting the user read sensitive session/counter keys**. When migrating keys from `edu:v1:*` to `edu:v2:*`, plan a time-bounded transition grant rather than opening the whole system.

## 14. Pub/Sub channel denials vs. Streams (different mechanisms)

Redis Pub/Sub uses channels. Since Redis 6.2, ACL controls channel patterns such as:

```text
resetchannels
&edu:events:public:*
```

A user with `+subscribe` yet only `&edu:events:public:*` cannot subscribe to `edu:events:private:student`. `ACL LOG` may record `reason=channel`.

**Redis Streams differ from Pub/Sub:**

- Streams use **keys** and commands like `XADD`, `XREADGROUP`, `XACK`.
- Pub/Sub uses **channels** and `SUBSCRIBE`/`PUBLISH`.
- `reason=channel` relates to Pub/Sub channel ACLs, **not** Stream key names.
- A worker getting `NOPERM` on `XREADGROUP` must inspect **command and key permissions**, not `&channel`.

For Pub/Sub, also check `PSUBSCRIBE` patterns; wildcard ACLs must follow least privilege rather than arbitrary naming conventions.

## 15. Context: toplevel, multi, lua, and module

The `context` field tells **where** Redis detected the ACL violation:

| Context | General meaning | Investigation example |
| --- | --- | --- |
| `toplevel` | Direct command on connection | Java sends `GET`/`SET`/`ACL` |
| `multi` | Command inside `MULTI`/`EXEC` transaction | User may run `MULTI`, yet a queued/executed command violates ACL |
| `lua` | Internal command inside Lua script | `EVAL`/Function runs a command needing matching rights |
| `module` | Module/command context | Check permissions for the module in use |

**Never assume a script rolled back** when a command is denied. Redis scripts/transactions lack RDBMS full-rollback semantics; an error after an earlier side effect can leave mutated data behind.

### Commands inside MULTI/EXEC

```text
MULTI
GET edu:cache:course:42
SET edu:cache:course:42 x
EXEC
```

Depending on user permissions and timing, a transaction may abort at queue time or return per-command errors at execution. `ACL LOG` `context=multi` pinpoints where the denial occurred, yet inspect **`EXEC` replies** and app state before concluding which commands had side effects.

### Lua/Functions

When a script invokes Redis commands needing ACL rights, verify **the executing user's privileges**, version, and commands/keys touched by the script. Never open `+@all` to accommodate a Lua script with poorly bounded data access.

## 16. Triage workflow when new ACL LOG entries appear

An operational playbook can follow this order:

```mermaid
flowchart TD
    A["Java error / ACL LOG alert"] --> B["Record timestamp, endpoint, node, request ID"]
    B --> C["Admin runs ACL LOG 20 and checks reason/context"]
    C --> D{"reason?"}
    D -->|"auth"| E["Check secret rotation, user on/off"]
    D -->|"command"| F["Check command ACL and code path"]
    D -->|"key"| G["Check key builder and prefix pattern"]
    D -->|"channel"| H["Check Pub/Sub allowlist"]
    E --> I["Run DRYRUN / appropriate staging tests"]
    F --> I
    G --> I
    H --> I
    I --> J["Fix exact privilege layer, preserve evidence"]
    J --> K["Monitor errors and audit post-deploy"]
```

### Six mandatory steps

1. **Do not reset logs immediately:** collect evidence and determine access scope.
2. Confirm which Redis node actually received the failed command; do not check `ACL LOG` on another node and assume zero events occurred.
3. Inspect `reason`, `context`, `object`, `username`, `client-info`, and timestamps.
4. Correlate with Java logs/traces via request ID, deployments, and secret rotations.
5. Confirm with `ACL GETUSER`/`ACL DRYRUN` under admin rights.
6. Adjust only scoped rights; run both **positive tests** (valid commands succeed) and **negative tests** (forbidden commands/keys stay denied).

If signs point to credential stuffing, logins from unfamiliar sources, or repeated attempts against admin users, treat it as a **security incident**, not a routine app bug.

## 17. Collecting ACL LOG to centralized logging

Because `ACL LOG` is bounded and non-durable, an appropriately authorized collector can **poll periodically**:

```text
Redis OSS ACL LOG N
       |
       v
Collector: parse entry-id / timestamp / count / reason
       |
       v
Redact usernames/keys/client IPs if needed
       |
       v
Log store / SIEM with retention, RBAC, encryption
       |
       v
Dashboard / alerts / incident evidence
```

### Common ingestion bugs

- Counting **each entry as one event** even when `count` > 1.
- Re-adding an already-seen entry's `count` on every scrape → **double-counting**.
- Filtering strictly by new `entry-id`s and missing **existing entries whose `count` grew**.
- Missing Redis process restarts and mistaking low `entry-id`s for old events.
- Converting `age-seconds` using an unsynchronized local clock.
- Polling `ACL LOG 10` too infrequently, losing entries under high rates.
- Exporting raw sensitive `object`/`client-info` values as metric labels.

### Context-aware dedup and delta approach

On Redis OSS **7.2+**, construct an identifier key:

```text
Redis node/process identity + process epoch + entry-id
```

and store `lastCount` plus `timestamp-last-updated` of observed entries:

```text
First poll: entry 42, count=3
Next poll:  entry 42, count=8

Delta for that entry = 8 - 3 = 5 newly collapsed events
(assuming trusted collector state and no reset).
```

This is a **collector design pattern**, not a formula to reconstruct lost events. If Redis restarts or entries age out of the ring buffer between polls, flag data gaps and alert on potential log loss.

**Never grant a collector `ACL SETUSER`, `ACL LOG RESET`, or full admin** just to read logs if your platform supports narrower command/subcommand limits; verify exact ACL grammar/version.

## 18. Designing metrics, alerts, and dashboards

A Redis security dashboard should show more than total `ACL LOG` entries:

| Panel | Signal | Action on anomaly |
| --- | --- | --- |
| Denials by reason | `auth`/`command`/`key`/`channel` per window | Distinguish rotation, bugs, misuse |
| Denials by user/service | Aggregated event counts and client sources | Investigate privilege shifts, unknown sources |
| Admin user alerts | `auth`/`NOPERM` on privileged accounts | Prioritize checking secret exposure |
| Log coverage | Last poll age, restarts, `entry-id` gaps | Investigate monitoring loss |
| App error rate | `WRONGPASS`/`NOAUTH`/`NOPERM` from Jedis/Lettuce | Measure service impact |
| Network/TLS | Connection refused/timeouts, TLS handshake errors | Isolate non-ACL issues |
| Policy drift | ACL file/secret/role changes | Verify change approvals |

### Illustrative alert ideas

- **Warning:** user `course_reader` suddenly triggers many `reason=command` right after deploy.
- **Warning:** `reason=key` rises on one service; suspect wrong key prefix/version.
- **Critical:** multiple `reason=auth` from non-allowlisted sources, especially against broad-privilege accounts.
- **Critical:** collector stops scraping, risking buffer overwrites while denial rates rise.
- **Warning:** spike in `reason=channel` after changing Pub/Sub channel naming.

**Alerts need context:** during deliberate integration tests, negative tests intentionally produce `NOPERM` as expected; suppress matching production alerts for lab-tagged environments. Conversely, even a handful of auth failures from unfamiliar sources warrants investigation.

## 19. Never turn security events into a data-leak source

An `ACL LOG` entry can reveal key names/usernames, client IPs, source ports, connection IDs, and timestamps. These can inadvertently expose:

- Student/user IDs if keys embed PII.
- Tenant layout, service names, and data namespaces.
- Internal addresses, topology, and connection patterns.
- Business paths or emitted event types.

Best practices:

1. Use **key naming without embedded personal data** wherever possible.
2. Filter/redact `object` when shipping to SIEM; emit key templates rather than raw keys in metrics.
3. Never paste full `client-info` into public tickets/chats.
4. Encrypt logs in transit/at rest, enforce RBAC, and limit retention.
5. Keep raw evidence in a restricted vault when incidents need investigation, with access auditing.
6. Attach source/timestamp/Redis version/role, never passwords/secrets.
7. Restrict log access by operational role and need-to-know.

**Never leave `MONITOR` on continuously for a "complete audit"**: it adds overhead and leaks command payloads, making it unsuitable as a durable evidence store.

## 20. Redis Cluster, Sentinel, and multi-node ACL LOG

A Redis Cluster runs multiple Redis data-node processes. **`ACL LOG` is local to the queried process**, not a centralized log automatically synced across primaries and replicas.

```mermaid
flowchart LR
    J["Java Cluster client"] --> P1["Primary A: separate ACL LOG"]
    J --> P2["Primary B: separate ACL LOG"]
    J --> P3["Primary C: separate ACL LOG"]
    P1 --> R1["Replica A: separate ACL LOG"]
    P2 --> R2["Replica B: separate ACL LOG"]
    P3 --> R3["Replica C: separate ACL LOG"]
```

Implications:

- Java gets `NOPERM` from primary B: querying `ACL LOG` on A may show **nothing**.
- Instrument **every endpoint/process** tagged with node identity and role.
- Failovers swap roles and endpoints; collectors must handle process restarts and node promotions.
- Never assume an ACL user configured on one node automatically propagates identically across all nodes **just via data replication**. ACL/config sync depends on topology and management tooling.
- Redis Cluster bus and Sentinel ports also need firewalls/ACLs/TLS; `ACL LOG` does not replace network-layer monitoring.

### Sentinel separately

Sentinel is a Redis process running in Sentinel mode with its own security config and ACLs. If Java fails querying Sentinel, inspect the **Sentinel endpoint/credentials/role**; if writes fail on a primary after discovery, inspect the **corresponding Redis data node**. Never lump all events into one source and guess the root cause.

## 21. Java Jedis: classifying exceptions and logging safely

A Java service should separate **authentication**, **ACL authorization**, **transport**, and **business command errors**. The snippet below illustrates error handling against an endpoint configured via secrets/env, omitting full production pooling/TLS setup:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public class RedisAclClientExample {
    public static void main(String[] args) {
        String host = System.getenv().getOrDefault("REDIS_HOST", "127.0.0.1");
        int port = Integer.parseInt(
            System.getenv().getOrDefault("REDIS_PORT", "6379"));
        String user = System.getenv("REDIS_USER");
        String password = System.getenv("REDIS_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException("Redis credentials not configured");
        }

        try (Jedis jedis = new Jedis(host, port)) {
            jedis.auth(user, password);
            // Business key is illustrative; must match ACL user's namespace.
            String result = jedis.get("edu:cache:course:42");
            System.out.println(result == null ? "CACHE_MISS" : "CACHE_HIT");
        } catch (JedisDataException ex) {
            // Classify error codes per actual driver/version API.
            // Never log raw command arguments or passwords.
            System.err.println("REDIS_COMMAND_OR_AUTH_ERROR");
        } catch (JedisConnectionException ex) {
            System.err.println("REDIS_CONNECTIVITY_ERROR");
        }
    }
}
```

**Version note:** constructors, `auth(username, password)`, TLS, and exception APIs vary across Jedis versions. Production should use client config/connection pools and a secret manager, **never embedding passwords in source or logs**. From exceptions, log only error category, service, request ID, timestamp, and normalized endpoint; avoid printing raw Redis error strings if they contain sensitive key names.

### Why retries do not fix NOPERM

If ACL policy denies `SET`, retrying `SET` 10 times will not conjure permissions—it only amplifies errors and log noise. On persistent **`NOPERM`**, **fail fast or curtail retries** and raise a config alert. Likewise, on `WRONGPASS` after secret rotation, never retry other credentials endlessly.

If a connection times out right during a Redis role switch, handle it separately; **never mistake timeouts for ACL denials**.

## 22. Safe lab: Redis OSS 7.4 listening only on loopback

This lab lets learners generate **controlled denial events** and inspect `ACL LOG` **on a Redis instance they own**. Never use production Redis, brute-force passwords, or test third-party users.

### Step A — Start a Redis container without publishing ports

On a machine with Docker and a POSIX/Bash shell:

```bash
docker pull redis:7.4
docker run --name redis-acl-security-lab --rm -d \
  --memory 256m \
  redis:7.4 redis-server \
  --bind 127.0.0.1 --protected-mode yes \
  --appendonly no --save ""

docker exec redis-acl-security-lab redis-cli PING
docker exec redis-acl-security-lab redis-cli INFO server
```

The container **has no `-p` flag** and Redis binds only to **loopback inside the container**, exposing nothing to the host network. `--appendonly no --save ""` disables persistence **solely for this lab**; never use that for data requiring preservation.

**Warning:** if a container named `redis-acl-security-lab` already exists and was not created by you, do not stop or alter it; pick a different lab name per admin procedure.

### Step B — Open an admin console inside the container

```bash
docker exec -it redis-acl-security-lab redis-cli
```

Inside the Redis console:

```redis
ACL WHOAMI
ACL LOG 5
CONFIG GET acllog-max-len
SET lab:acl:read:course42 "course metadata"
```

The default lab Redis image typically starts `default` as `on nopass`, allowing admin access from **container loopback**. That is why the lab must stay isolated with no published ports. **Never run `default nopass` in production.**

### Step C — Create a restricted user

In the open **Redis admin console**, create the lab user:

```redis
ACL SETUSER lab_reader reset on >Lab-Only-Demo-Secret-9d42A resetchannels &lab:acl:public:* ~lab:acl:read:* +ping +get +subscribe
ACL GETUSER lab_reader
ACL DRYRUN lab_reader GET lab:acl:read:course42
ACL DRYRUN lab_reader SET lab:acl:read:course42 x
ACL DRYRUN lab_reader GET lab:acl:private:item
```

The string after `>` is a **static password strictly for this temporary lab**, **not a safe reusable secret**. Entering it inside an interactive `redis-cli` inside the container avoids putting the password in `docker exec` args or host shell history; still avoid screenshots or saving transcripts holding secrets. In production, use randomly generated secrets from a secret manager distributed per policy.

User `lab_reader` has:

- `PING`, `GET`, and `SUBSCRIBE` rights.
- Key pattern `lab:acl:read:*`.
- Channel pattern `lab:acl:public:*`.
- No `SET`, `FLUSHALL`, `CONFIG`, or `ACL LOG`.

`ACL DRYRUN` **modifies no data** and helps verify before direct testing; because it is only a simulation, **do not expect it to generate a real `NOPERM` event** in `ACL LOG`.

## 23. Lab: generating four denial reasons and reading ACL LOG

### Step D — Open a second console simulating the client

From another terminal on the **same Docker machine**:

```bash
docker exec -it redis-acl-security-lab redis-cli
```

In the second console (**new connection**):

```redis
AUTH lab_reader Lab-Only-Demo-Secret-9d42A
ACL WHOAMI
PING
GET lab:acl:read:course42
```

**Note:** `ACL WHOAMI` is an admin/introspection command and `lab_reader` lacks `+acl|whoami`, so that command itself **may be denied**. To confirm identity, check the `AUTH OK` reply on the client and inspect `CLIENT LIST`/`ACL LOG` from the admin console. For a positive identity test, grant `+acl|whoami` alone in the lab after checking your version, never granting all of `+acl`.

`PING` and `GET lab:acl:read:course42` are **permitted**. The commands below intentionally trigger `NOPERM`:

```redis
SET lab:acl:read:course42 "unauthorized change"
GET lab:acl:private:item
SUBSCRIBE lab:acl:private:alerts
```

Expected:

| Operation | ACL reason | Client typically sees |
| --- | --- | --- |
| `SET lab:acl:read:course42 ...` | `reason=command` | `NOPERM` missing `SET` right |
| `GET lab:acl:private:item` | `reason=key` | `NOPERM` key outside pattern |
| `SUBSCRIBE lab:acl:private:alerts` | `reason=channel` | `NOPERM` channel outside allowlist |

If `SUBSCRIBE` switches the client into Pub/Sub mode due to unexpected config, open a fresh connection to continue rather than mixing tests in the same console. Under the lab ACL above, subscribing to the forbidden channel is expected to fail.

### Step E — Trigger a single auth failure without brute forcing

Open a **third Redis console** via `docker exec -it ... redis-cli` and enter exactly **one** wrong-password test:

```redis
AUTH lab_reader incorrect-demo-password
```

Expect `WRONGPASS` and an `ACL LOG` entry with `reason=auth`, subject to collapsing and version. **Never test multiple passwords or run guessing loops**; this is strictly a negative test against the lab user you created.

### Step F — Read ACL LOG from the admin console

Return to the **first admin console**:

```redis
ACL LOG 20
ACL GETUSER lab_reader
CONFIG GET acllog-max-len
```

Inspect each entry:

| Field | What to verify |
| --- | --- |
| `reason` | Includes `command`, `key`, `channel`, `auth` per negative tests |
| `username` | Tied to `lab_reader` |
| `object` | Denied command, key, or channel |
| `context` | Typically `toplevel` for these direct lab commands |
| `count` | May be 1 or higher if events collapsed |
| `client-info` | Connection on lab loopback/container |
| `entry-id`, timestamps | Present on Redis 7.4 per format/version |

Do not expect a fixed entry count: `ACL WHOAMI` from the lab user may add an extra **command denial**, events may collapse, and output varies by timing. **The goal is distinguishing exact `reason` and missing permissions**, not guessing an exact count of four entries.

### Step G — RESET only after capturing evidence, then clean up

`ACL LOG RESET` **deletes logs**, so demonstrate it **only after saving your lab results**, never in production:

```redis
ACL LOG RESET
ACL LOG 10
```

Expect `ACL LOG` no longer shows the old pre-reset entries. Note that reset **does not fix ACL rules**, delete keys, or resolve `lab_reader`'s missing privileges.

Exit all consoles and clean up the lab container:

```bash
docker stop redis-acl-security-lab
```

The container uses `--rm`, with no published ports or mounted volumes. **Stop only the container you created**; never run `FLUSHALL` or edit ACL users on Redis instances belonging to other systems.

## 24. Real-world scenarios and decision making

### Scenario A — New deploy causes Java NOPERM SET

A cache library upgraded and began writing cache instead of only reading. `ACL LOG` shows `reason=command`, `object=SET`, user `course_reader`.

**Action:** review the service's code path/contract. If it truly is a reader, fix code or route to a writer account; if architecture permits writes, grant `+set` on the exact prefix after review. Never grant `+@all`.

### Scenario B — Auth failures spike after secret rotation

`reason=auth` spikes from a few older pods in a pool while new pods work cleanly.

**Action:** check the secret manager, pod rollout, connection pool lifecycle, and rotation policy. If unfamiliar non-allowlisted sources appear, treat as a security incident rather than assuming lagging pods.

### Scenario C — A key prefix changes

Before deploy, the service read `edu:v1:course:*`; post-deploy, it switched to `edu:v2:course:*` while ACL remained `~edu:v1:course:*`. `GET` is permitted, yet `ACL LOG` logs `reason=key`.

**Action:** add a time-bounded migration policy for the proper namespace and test both valid and forbidden sensitive keys. Never grant `~*` to bypass schema issues.

### Scenario D — Pub/Sub worker hits wrong channel

A service shifted from `edu:events:public:*` to `edu:events:internal:*`. `SUBSCRIBE` is granted, yet the channel falls outside the pattern, yielding `reason=channel`.

**Action:** verify channel naming and policy; do not confuse with `XREADGROUP` failures on Redis Streams.

### Scenario E — Collector reports zero denials while app still gets NOPERM

The collector polls only one primary while requests route via Redis Cluster to another primary.

**Action:** collect from the exact target process/shard, matching endpoint, role, and timestamp. Never assume other servers lack events just because one `ACL LOG` is empty.

### Scenario F — SIEM counts skyrocket endlessly

The collector reads the same `count=20` entry every 5 seconds and adds 20 to a counter each time. Dashboards report thousands of errors when Redis only collapsed 20 events.

**Action:** deduplicate by entry identity, compute delta counts when entries update, and handle restarts and gaps.

### Scenario G — Evidence needed urgently, yet logs were reset

An operator ran `ACL LOG RESET` upon seeing login failures. In-memory entries vanished before the collector scraped them.

**Action:** gather remaining server/app/network logs; document the missing evidence window and restrict reset rights in operational procedures.

## 25. Troubleshooting by symptom

| Symptom | Hypothesis | Safe check |
| --- | --- | --- |
| `ACL LOG` returns `NOPERM` | Collector account lacks rights | Use authorized operator account; never give apps full admin |
| `ACL LOG` missing/unsupported | Redis version or managed service differs from OSS | Verify engine/version and provider audit tools |
| Client `WRONGPASS`, absent from log | Wrong node queried, evicted/reset/restarted, collector lag | Node/time/process identity, retention |
| Client `NOAUTH` with no `reason=auth` | Failed `AUTH` never occurred | Inspect client auth lifecycle |
| Client `NOPERM SET` | Missing command permission | `ACL GETUSER`, `ACL DRYRUN` |
| Client `NOPERM GET key` | Wrong key pattern/permission | Key builder and user pattern |
| Client `NOPERM SUBSCRIBE` | Wrong channel pattern | `resetchannels`, `&pattern` |
| Log `context=lua` | Script invokes ungranted command | Inspect script, commands/keys, and side effects |
| Log `context=multi` | Transaction holds denied operation | Inspect `MULTI`/`EXEC` replies and rights |
| Entry `count` grows without new entries | Redis collapsing similar events | Compute `count` delta, check `timestamp-last-updated` |
| `entry-id` jumps | Older entries evicted from ring buffer | Check poll interval, `max-len`, restarts |
| Log suddenly empty | `RESET`/restart, zero denials, or wrong node | Server uptime, change logs, source |
| Source IP matches gateway/proxy | NAT/LB hides original IP | Proxy logs, network mappings |
| Java TLS error with empty `ACL LOG` | Handshake failed before ACL checks | TLS cert/CA/SNI, endpoint |
| Redis `DENIED protected mode` | Network/protected mode layer | Bind, firewall, config; never disable blindly |
| Java still fails after granting rights | Wrong node/role updated, wrong user, or stale pool | Test new connection, `GETUSER`, endpoint |
| Logs expose sensitive keys/usernames | Collector exported raw metadata improperly | Redaction, RBAC, retention |

Never "fix" ACLs by "granting everything to see if the error disappears" in production. Modify only the **proven missing rule**, backed by regression tests and rollback.

## 26. Coordinated security incident response runbook

### When anomalous denials are detected

1. **Record timestamps** and identify environment, Redis node, role, and client request ID.
2. **Collect `ACL LOG N`** with an authorized admin user before any reset/restart.
3. **Classify `reason`/`context`**, correlating with code deploys and secret rollouts.
4. **Verify network/TLS** before assuming ACL bugs if clients cannot reach Redis.
5. **Assess abuse risk:** non-allowlisted sources, auth failure rate, privileged usernames targeted.
6. **Contain impact** via network controls, account disablement/credential rotation per incident approval; avoid unscheduled outages.
7. **Fix root cause:** command/key/channel policy, app key builder, auth flow, or secret management.
8. **Re-verify:** positive tests, negative tests, and Redis/app metrics.
9. **Reconcile evidence:** local logs, collector gaps, versions, restarts, timelines.
10. **Postmortem:** standardize least privilege, tests, alerts, SIEM retention, and change controls.

### When a broad-privilege user is suspected exposed

This is far more severe than missing `+get`. Consider isolating endpoints, disabling/rotating credentials, auditing admin commands, impacted data/sessions, backups, and incident notifications per policy. **`ACL LOG` cannot prove zero successful reads/writes occurred**; consult other evidence sources.

## 27. Operational and regression testing checklist

1. Know whether your Redis OSS/version or managed service supports `ACL LOG`.
2. Every service has its own Redis user with minimal command, key, and channel rights.
3. Admins/collectors read `ACL LOG` with approved privileges; ordinary apps cannot reset logs.
4. Use `ACL LOG N` instead of default 10 during incident investigations.
5. Capture `count`, `reason`, `context`, `username`, `object`, and connection source.
6. On Redis 7.2+, collect `entry-id` and timestamps while still handling restarts/gaps.
7. Recognize `acllog-max-len` bounds recent entries only, providing no durability guarantee.
8. Run a periodic collector into a protected log store; never rely on Redis memory post-incident.
9. Never double-count `count` across polls and never miss updated entries.
10. On Redis Cluster/Sentinel, scrape **every node/process** tagged with node/role labels.
11. Never lump `NOAUTH`, TLS errors, protected mode, `OOM`, or `READONLY` into one ACL failure bucket.
12. Verify privileges with `ACL GETUSER` and `ACL DRYRUN` before editing.
13. Never grant `+@all ~*`, disable auth, or downgrade security to cure a `NOPERM`.
14. Configure Java clients with secret managers, TLS, auth, and version-appropriate timeouts.
15. Keep only approved error categories and request metadata in app logs; redact keys/usernames if needed.
16. Alert by reason/user/node/time window and detect collector data loss.
17. Run positive/negative tests in staging and labs; never test credentials against third-party Redis.
18. Never run `ACL LOG RESET` before preserving evidence; reset labs only after recording output.
19. Audit firewall/bind/TLS policies alongside ACL commands.
20. Periodically test secret rotation, account disablement, failover, and log collection.

## 28. Self-check questions

1. How does `ACL LOG` differ from server logs and full audit trails?
2. Why can `ACL LOG` not prove every successful `GET` by a user?
3. How many entries does `ACL LOG` return by default without arguments?
4. How does `ACL LOG 20` differ in impact from `ACL LOG RESET`?
5. What are the four `reason` values? Give one scenario for each.
6. Why does `reason=auth` not prove `username` was authenticated?
7. What do `context=multi` and `context=lua` help diagnose?
8. Is one entry with `count=12` equivalent to 12 separate entries?
9. Why must a collector not re-add `count` on every poll of the same entry?
10. What does `acllog-max-len` cap? Does it preserve logs across Redis restarts?
11. In which Redis OSS version did `entry-id` and timestamp fields appear?
12. When `entry-id` skips a gap, what may have occurred?
13. Why must `NOAUTH` and `WRONGPASS` be handled differently?
14. When a user has `+get` yet hits `NOPERM key`, what should you check?
15. When `SUBSCRIBE` is denied, how do channel ACLs differ from Redis Stream key ACLs?
16. How do `ACL GETUSER` and `ACL DRYRUN` answer different questions?
17. Why is granting `+@admin` to all backends dangerous?
18. Can Redis Cluster ACLs be fully verified from a single node?
19. If Java hits `NOPERM` while node A's `ACL LOG` is empty, what is the next step?
20. How do you avoid leaking PII via `object` and `client-info` when forwarding to SIEM?
21. During secret rotation, what clues distinguish pods holding stale secrets from suspicious sources?
22. Why does `ACL LOG RESET` not "fix" denied permissions?
23. Can Redis Cloud/Redis Software be assumed to support `ACL LOG` identically to OSS?
24. Why might TLS handshake errors or protected mode `DENIED` leave no `ACL LOG` entry?
25. Which commands in the lab generate `reason=command` and `reason=key`?
26. Does `ACL DRYRUN` returning `OK` guarantee a write operation succeeded?
27. When should a `NOPERM` incident escalate into a security incident rather than just a change request?
28. Design a dashboard with four panels and three alerts for an ACL monitoring program.

**Key takeaways:** Redis OSS `ACL LOG` records **failed authentications and ACL denials for commands, keys, or Pub/Sub channels**. An entry carries `reason`, `context`, `object`, `username`, `client-info`, and `count`; Redis 7.2+ adds `entry-id` and timestamps. The log lives **in memory, has bounded length, and collapses similar events**, so it is not a complete audit trail. On `WRONGPASS`/`NOPERM`, inspect the exact node/process, verify rights with `ACL GETUSER`/`ACL DRYRUN`, grant **strictly the least privilege required**, and preserve evidence before resetting. Combine Java logs, network/TLS logs, and centralized logging to diagnose incidents without widening the attack surface.

### Official references

- [Redis ACL LOG — syntax, reason, context, count, and log fields](https://redis.io/docs/latest/commands/acl-log/).
- [Redis ACL DRYRUN — side-effect-free permission simulation](https://redis.io/docs/latest/commands/acl-dryrun/).
- [Redis ACL management — user, command, key, and channel rules](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).
- [Redis NOPERM error — distinguishing command/key denials](https://redis.io/docs/latest/develop/reference/errors/common/noperm/).
- [ACL GETUSER — inspecting user privileges](https://redis.io/docs/latest/commands/acl-getuser/).
- [ACL WHOAMI — current user](https://redis.io/docs/latest/commands/acl-whoami/).
- [Redis security — Redis protection principles](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).
- [Redis Cluster specification — node addressing, topology, and failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
