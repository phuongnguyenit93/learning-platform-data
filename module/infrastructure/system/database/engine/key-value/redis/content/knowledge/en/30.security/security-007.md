# Protecting CONFIG, MODULE, DEBUG, and Administrative Operations in Redis

## 1. Opening scenario: one application account can alter all of Redis

In an online learning system, Redis stores lecture caches, String/Hash learning progress, temporary permission Sets, Sorted Set rankings, event Streams, and keys with TTLs. Java services usually only need to read and write permitted business keys. However, if that service's account can also execute **Redis administrative commands**, a programming bug, leaked credential, or accidental operation can impact the entire cluster instead of a single lecture.

For example, the following capabilities carry vastly different risk scopes:

- `GET cache:course:42`: reads one value within granted scope.
- `HSET progress:student:42 completed 1`: modifies one business object.
- `CONFIG SET ...`: alters Redis runtime configuration.
- `CONFIG REWRITE`: persists running configuration back to the config file when supported.
- `MODULE LOAD ...`: loads a native module, potentially running arbitrary code inside the Redis process.
- `DEBUG ...`: accesses internal diagnostic surfaces, including subcommands that can block or crash Redis.
- `FLUSHALL`, `REPLICAOF`, `ACL SETUSER`, `CLUSTER FAILOVER`: wipes data, switches roles, edits permissions, or alters topology.

Crucially, **successful authentication does not mean the user is authorized for administration**. Application accounts should hold only privileges needed for business flows, while operational tasks are restricted to dedicated identities and workflows.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Within the module, learners study Redis as a key-value data system with String, Hash, Set, Sorted Set, Streams, TTL, persistence, caching, transactions, replication, clustering, Java clients, and performance diagnostics. The direct topic here is **"Protecting CONFIG, MODULE, DEBUG, and administrative operations."** There is no additional SPECIAL_NOTE.

### After this lesson, you will be able to

1. Identify Redis command groups capable of altering configs, running extension code, causing disruptions, or changing system state.
2. Understand Redis ACL: users, command categories, key patterns, Pub/Sub channel patterns, and limits of allowlists/denylists.
3. Separate privileges cleanly across applications, monitoring, operators, automation, and break-glass accounts.
4. Understand the roles of `enable-protected-configs`, `enable-module-command`, and `enable-debug-command` on supporting Redis versions.
5. Combine ACL, TLS, network isolation, filesystem permissions, and config management instead of relying on a single layer.
6. Use `ACL DRYRUN`, `ACL GETUSER`, and `ACL LOG` to verify without executing dangerous commands.
7. Design admin change workflows, rollbacks, auditing, and incident response for credential/privilege abuse.
8. Apply these controls to Java clients, Sentinel, Redis Cluster, and managed Redis services.

## 2. Threat model and trust boundaries

Consider a minimal architecture:

```text
                 Business requests
                        |
                  Java API service
                  (app Redis user)
                        |
          +-------------v--------------+
          | Redis data-plane commands  |
          | GET, SET, HGET, ZADD, XADD  |
          +-------------+--------------+
                        |
                  Redis server
                 /     |      \
         config/runtime  modules  replication
                ^
                |
      Operator / automation identity
        (privileged, audited, gated)

Monitoring identity ---> limited telemetry
Break-glass identity -> exceptional recovery only
```

### 2.1. Actors and capabilities

| Actor | Legitimate goal | Risk if over-privileged |
|---|---|---|
| Java application | Run Redis commands on business keys | Bugs or credential leaks lead to config edits or full data wipe |
| Monitoring exporter | Collect metrics/system health | Accidental sensitive data reads or server mutations |
| Operator | Diagnose and safely update config | Human error, altered topology, locking users out |
| Deployment automation | Roll out version/config/module changes per plan | Secret leaks, widespread bad rollouts |
| Break-glass administrator | Recover during extraordinary incidents | Overbroad privileges lingering too long without audit |
| Redis/Sentinel/Cluster peers | Replication, gossip, failover | Misconfigured network/trust boundaries |

You must account for **legitimate users making mistakes**, not only external attackers. A maintenance script hitting production by mistake can cause damage equal to a leaked credential.

### 2.2. Four layers of protection

1. **Network:** Redis must never be exposed to the Internet; only authorized workloads and hosts may connect.
2. **Identity:** each role uses its own identity, password/ACL, or mTLS as appropriate.
3. **Authorization:** commands, key patterns, channels, and administrative functions are restricted to actual needs.
4. **Operational safeguards:** file protection, change approvals, auditing, backups, rollback, monitoring, and negative testing.

Setting `protected-mode yes` while giving all apps a `+@all` account still leaves the system exposed once authenticated. Setting ACLs while exposing Redis over an unencrypted network still lets credentials and data be captured in transit.

## 3. Classifying commands by risk rather than name

One approach groups commands by **blast radius**:

| Group | Examples | What can be impacted |
|---|---|---|
| Business read/write | `GET`, `SET`, `HGET`, `HSET`, `ZRANGE`, `ZADD`, `XADD` | Authorized keys |
| System configuration | `CONFIG GET`/`SET`/`REWRITE`/`RESETSTAT` | Runtime behavior, configuration data, and stats |
| Native modules | `MODULE LOAD`/`LOADEX`/`UNLOAD`/`LIST` | Code extension surface, process, and data |
| Internal diagnostics | `DEBUG` and its subcommands | Internal state; can block or crash |
| ACL/security | `ACL SETUSER`/`DELUSER`/`LOAD`/`SAVE`/`LOG` | Users, privileges, auditing |
| Client control | `CLIENT KILL`/`PAUSE`/`UNBLOCK`, `MONITOR` | Connections, availability, observed data |
| Broad data operations | `FLUSHDB`/`FLUSHALL`, `SWAPDB`, `MIGRATE`, `RESTORE REPLACE` | Many keys or entire datasets |
| Topology/HA | `REPLICAOF`, `FAILOVER`, `CLUSTER FAILOVER`/`RESET` | Primary/replica roles, slot ownership |
| Persistence | `SAVE`, `BGSAVE`, `BGREWRITEAOF`, `SHUTDOWN` | Disk I/O, downtime, recovery |
| Scripting/functions | `EVAL`/`EVALSHA`, `FUNCTION LOAD`/`DELETE`/`FLUSH` | Code execution inside Redis, key mutations |

**Do not treat every command other than GET as admin**: an app may legitimately need `SET`, `EXPIRE`, `ZADD`, `XADD`, and `EVALSHA` for business workflows. The key is granting the exact key/command scope paired with proper code-change and testing policies.

### 3.1. Risk by impact scope

```text
One key        -> SET, HSET, DEL (when in scope)
Multiple keys  -> EVAL, SORT STORE, RESTORE, MIGRATE
One database   -> FLUSHDB
Entire server  -> FLUSHALL, CONFIG, DEBUG, MODULE, SHUTDOWN
Topology       -> REPLICAOF, FAILOVER, CLUSTER ...
Identity plane -> ACL SETUSER, ACL DELUSER, ACL LOAD
```

This is a classification of **potential impact**, not an exhaustive list of Redis's internal ACL categories. When writing rules, cross-check command metadata for your **actual Redis version**.

### 3.2. ACL category @dangerous is only one layer

Redis groups commands into ACL categories such as `@read`, `@write`, `@admin`, `@dangerous`, `@scripting`, and others. Exact commands in each category vary by version and modules.

To inspect on an admin-authorized Redis instance:

```redis
ACL CAT
ACL CAT dangerous
COMMAND INFO CONFIG MODULE DEBUG
```

`ACL CAT dangerous` lists commands in `@dangerous` for that version. While useful when building denylists, it **cannot replace key-pattern analysis and business privilege design**: an account with `+SET ~*` can still overwrite every business key even with `CONFIG` blocked.

## 4. CONFIG: why runtime modification is a sensitive privilege

Redis provides the configuration command family:

```text
CONFIG GET <pattern>
CONFIG SET <parameter> <value> [<parameter> <value> ...]
CONFIG REWRITE
CONFIG RESETSTAT
```

Supported subcommands and parameters depend on Redis version and managed offering; not every parameter can change at runtime.

### 4.1. CONFIG GET does not equal harmless

`CONFIG GET` is read-only, yet can reveal **operational details** such as network bindings, persistence, paths, TLS, and feature flags. Some sensitive values may be masked or omitted by Redis depending on version; never assume all secrets always appear. Still, the **configuration layout** itself can benefit unauthorized parties.

Grant `CONFIG` read access only to monitors/operators that genuinely require it. Monitoring mostly needs only `INFO`/`PING` or a proper exporter endpoint.

### 4.2. CONFIG SET can alter behavior immediately

Parameter groups requiring special caution:

- Memory/eviction: `maxmemory` and eviction policies can spike write errors or drop cache/data if misconfigured.
- Persistence: altering snapshot/AOF/fsync settings impacts cost and recoverability.
- Network/security: runtime-editable parameters can shift connectivity/authentication boundaries.
- Replication/Cluster: changing timeouts/guards impacts availability.
- Latency/logging: changing thresholds/retention can blind diagnostics.

A parameter being runtime-modifiable does not mean **changing it is safe**. Before executing, establish a baseline, change window, rollback, and client/replica compatibility checks.

### 4.3. CONFIG REWRITE has on-disk consequences

`CONFIG SET` usually affects the running configuration; whether changes survive restart depends on startup method, config management, and whether `CONFIG REWRITE` runs.

`CONFIG REWRITE` attempts to rewrite Redis's active config file to match runtime values, provided Redis has a writable file. In managed/container setups, behavior may be restricted or overwritten by orchestrators on restart.

**Never run `CONFIG REWRITE` out of habit after experiments**: it can turn temporary tweaks into persistent configuration that drifts from your config repository.

### 4.4. CONFIG RESETSTAT impacts monitoring

`CONFIG RESETSTAT` resets numerous statistics counters. It does not delete dataset keys, yet can break dashboard continuity or distort delta calculations from `INFO`.

Only operators following an explicit procedure should run it, annotating the reset time so monitoring does not interpret drops as negative traffic or missing metrics.

### 4.5. Do not rely on "nobody calls the command"

An app granted `+@all` can invoke `CONFIG` even if no current code calls `CONFIG` today; a library/plugin, bug, or exploited code path could emit that command tomorrow. **Authorization must be enforced on the Redis server**, not just in coding guidelines.

## 5. MODULE: native code-loading privileges do not belong to business services

Redis modules extend commands, data types, and features via native libraries. In supporting versions, the `MODULE` family includes:

```text
MODULE LIST
MODULE LOAD ...
MODULE LOADEX ...
MODULE UNLOAD ...
```

Not every version or managed platform supports all subcommands; many managed services lock down arbitrary code loading entirely.

### 5.1. Why is MODULE LOAD sensitive?

A module runs inside the Redis process, registering commands/hooks and accessing resources with process privileges. Loading unvetted code can:

- Corrupt data or crash the server.
- Consume unbounded CPU/RAM outside app quotas.
- Alter command behaviors and surfaces requiring re-evaluation of existing ACLs.
- Introduce memory-safety or supply-chain vulnerabilities into the service.
- Create incompatibilities across primary, replicas, or restarts/failovers.

**Blocking `MODULE LOAD` via ACL is still insufficient** if someone can alter startup commands, container images, or the filesystem to load modules at boot. Combine runtime blocks with controls over deployment, images, file permissions, and artifact provenance.

### 5.2. MODULE LIST should also have separate permission

`MODULE LIST` inspects loaded modules and version/metadata. Although far lower risk than `LOAD`/`UNLOAD`, it still exposes inventory. Grant it specifically to monitoring/security audits if needed rather than granting the entire `MODULE` family.

### 5.3. MODULE UNLOAD impacts availability

If a module provides commands or data types the application actively uses, unloading it during peak traffic breaks requests and complicates data/module lifecycles depending on the module. Unloading/upgrading requires:

1. Checking module/Redis/persistence compatibility.
2. Assessing impacts on clients, replicas, cluster sharding, and restore.
3. Rehearsed backups and rollbacks.
4. Change approval, never via a business API.

### 5.4. Module supply-chain policy

| Control area | Measure |
|---|---|
| Module source | Official/approved artifacts only, version-pinned |
| Integrity | Verify checksums/signatures per internal process |
| Build | Reproducible/scanned builds where feasible |
| Filesystem | Module artifacts non-writable by application users |
| Startup | Deployment config controls `loadmodule` directives |
| Runtime | Block `MODULE LOAD`/`LOADEX`/`UNLOAD` for applications |
| HA | Test replication, restarts, failover/restore with modules |
| Audit | Record approver, version, timestamp, rollback plan |

## 6. DEBUG: an internal tool, not a general operational API

`DEBUG` contains subcommands meant for internal investigation/testing, never designed as an application API surface. Several subcommands can block, crash, or alter server state.

### 6.1. Protect first with the rule: if unnecessary, never grant

```text
Java API user      -> NO DEBUG
Metrics exporter   -> NO DEBUG
Daily operator     -> NO DEBUG by default
Break-glass admin  -> only when policy/version permits,
                      under strict controlled procedures
```

There is no valid reason an HTTP endpoint like `/api/courses/42` should pass arbitrary strings to Redis `DEBUG`. If a library/framework demands `DEBUG` for a routine task, revisit the design or security policy.

### 6.2. Distinguish from SLOWLOG and LATENCY

Redis provides safer observability tools:

- `INFO`: operational statistics.
- `SLOWLOG GET`: commands exceeding execution thresholds.
- `LATENCY LATEST`, `LATENCY DOCTOR`: internal latency event tracking.
- `MEMORY STATS`: memory allocation breakdown.
- `ROLE` or `CLUSTER INFO`: topology status.

Even so, **reading logs/metrics can expose keys, command arguments, or topology**. Maintain ACL scoping, log redaction, and recipient restrictions.

### 6.3. Never use DEBUG to check if production is healthy

A runbook saying "Redis is slow → send a `DEBUG` command to see if it crashes" is counterproductive. To investigate safely:

1. Gather `INFO`/latency/slowlog and application metrics.
2. Separate CPU, network, persistence, hot keys, and eviction.
3. If sensitive `DEBUG` actions are genuinely required, reproduce in staging or follow vendor guidance with change approval.
4. Never put `DEBUG` inside health checks or startup tasks.

## 7. Other administrative operations must also be blocked by role

Locking down only `CONFIG`/`MODULE`/`DEBUG` is not a complete least-privilege plan. A user can still cause downtime or sweeping data changes via other commands.

### 7.1. Bulk deletion/migration

- `FLUSHALL` wipes the server-wide keyspace (evaluating Cluster topology where applicable).
- `FLUSHDB` wipes the current logical database.
- `SWAPDB` swaps logical databases where supported.
- `MIGRATE` transfers data to another Redis instance.
- `RESTORE ... REPLACE` can overwrite target keys.

Allowing an app `DEL ~app:*` differs vastly from granting `FLUSHALL`: key patterns restrict only **commands that check key arguments**, not necessarily key-less administrative commands.

### 7.2. Connection and availability control

- `CLIENT KILL` disconnects clients.
- `CLIENT PAUSE` pauses traffic processing.
- `SHUTDOWN` terminates the Redis process.
- `SAVE` can block the server depending on context.
- `BGSAVE` and `BGREWRITEAOF` can incur heavy resource usage.

Even commands without destructive intent can trigger p99 spikes if run at the wrong moment. Privilege design must account for **availability impact**.

### 7.3. Identity, topology, and scripting

- `ACL SETUSER` / `ACL DELUSER` / `ACL LOAD` / `ACL SAVE` modify access rights.
- `REPLICAOF` and `FAILOVER` alter replication roles.
- `CLUSTER FAILOVER` / `CLUSTER RESET` alter Redis Cluster topology.
- `FUNCTION LOAD` / `FUNCTION DELETE` / `FUNCTION FLUSH` modify shared server code.
- `EVAL` / `EVALSHA` are legitimate business scripting APIs, yet require bounded commands/keys/logic and security testing.

Do not grant `+@scripting` to every app simply instead of issuing a few straightforward Redis operations. When business logic needs scripts, review scripts, key arguments, ACL execution context, and timeout/CPU behavior for your exact Redis version.

## 8. Redis ACL: protecting with allowlists instead of allowing all then trying to remember denials

Redis 6+ supports **ACL users**: defining identities, passwords, command lists, key patterns, and Pub/Sub channel patterns. A reasonably tight rule should answer:

1. Who uses it? (user/role)
2. Which commands may it run?
3. Which keys may it touch?
4. If using Pub/Sub, which channels may it access?
5. Are special privileges genuinely required?

### 8.1. Separating accounts

| Conceptual account | Goal | Privileges to avoid |
|---|---|---|
| `course-api` | `GET`/`SET`/`HGET`/`HSET`/`EXPIRE` on service keys | `CONFIG`, `MODULE`, `DEBUG`, ACL admin, `FLUSHALL` |
| `event-worker` | `XADD`/`XREADGROUP`/`XACK` on allowed Streams | `MODULE`, `CLUSTER RESET`, all unrelated keys |
| `redis-observer` | Minimal `PING`/`INFO`/`ROLE`/metrics | `CONFIG SET`, user data, `DEBUG` |
| `redis-operator` | Inspect topology and config per procedure | Implicit `MODULE LOAD` or `DEBUG` at all times |
| `break-glass-admin` | Exceptional recovery with approval | Routine daily use, storing secrets in code |

Never share one full-privilege `default` account across applications, monitoring, and CI/CD. Separating identities enables clear auditing of **which service issued an operation**, while allowing scoped secret rotation/revocation.

### 8.2. Example restricted ACL for a course API

In an **isolated Redis lab** from a Redis administrator session, conceptual config:

```redis
ACL SETUSER course-api reset on >REPLACE_WITH_GENERATED_SECRET ~course:* +ping +get +set +hget +hset +expire +ttl
```

This illustrates ACL syntax; **`REPLACE_WITH_GENERATED_SECRET` is only a placeholder**, never a real password. In labs, use a randomly generated secret and pass credentials without exposing them in shell history, logs, or chat. Clients may need extra handshake/connection privileges depending on Redis version and library; test against real clients.

Explanation:

- `reset` puts the user into a restricted default set before building the new allowlist.
- `on` enables login.
- `>...` configures the credential via ACL syntax.
- `~course:*` restricts key patterns checked by commands.
- `+get +set +hget +hset +expire +ttl +ping` opens strictly required commands.
- **No `+@all`, `+@admin`, `+config`, `+module`, or `+debug` granted.**

This is an example for *one* service. If `HINCRBY` or `ZADD` is needed, add that exact command after reviewing the business contract. Never open `+@write` just because one operation hit `NOPERM`.

### 8.3. Pattern ~course:* is a namespace, not end-user authorization

An API can access `course:*` across requests; ACL does not know which student may view `course:42`. **Per-user/tenant authorization must still be enforced in the application or data model layer.**

When multiple tenants share Redis, separate Redis users/key prefixes per service/tenant where appropriate, yet never treat prefix strings as a substitute for validating HTTP caller identity.

### 8.4. Channel permissions must be declared separately

Redis ACL provides channel patterns formatted as `&pattern` (and related Pub/Sub rules per version). For services **not using Pub/Sub**, grant no channel permissions. For services needing notifications:

```text
allow commands: business-appropriate SUBSCRIBE/PUBLISH
allow channels: &course-events:*
deny other channels
```

Never grant `&*` to every service just to avoid subscription errors; internal channels frequently carry sensitive events and metadata.

## 9. ACL command categories and subcommands: reading and testing accurately

### 9.1. Why is +@all -@dangerous still insufficient?

A rule like:

```text
+@all -@dangerous
```

reduces part of the dangerous command surface, yet **does not equal least privilege**. The user retains many unneeded commands, broad write commands across wide key scopes, or newer module commands. Categories also shift across versions.

**Prefer `reset`, tight key patterns, and explicit `+command` grants.** Broad categories belong only where effective command lists have been verified and business logic genuinely requires them.

### 9.2. Subcommand authorization for multi-branch commands

On versions supporting subcommand control, you can restrict to a specific branch like:

```text
+config|get
```

instead of `+config`, which grants the entire `CONFIG` family. This suits observers needing to read configs without `SET`/`REWRITE`.

However, **`+config|get` grants `CONFIG GET` in general**, without restricting which parameter patterns can be read. If policy demands hiding sensitive config metadata strictly, use an intermediary exporter/metrics agent or monitoring view returning sanitized data.

Before relying on subcommand syntax, verify your deployment's Redis version and ACL rules; support and command/module classification can differ.

### 9.3. Side-effect-free testing with ACL DRYRUN

Redis 7.0+ provides `ACL DRYRUN` to **simulate the authorization check** of a command under a given identity without executing it:

```redis
ACL DRYRUN course-api GET course:42
ACL DRYRUN course-api SET course:42 published
ACL DRYRUN course-api GET other-service:secret
ACL DRYRUN course-api CONFIG GET maxmemory
ACL DRYRUN course-api CONFIG SET maxmemory 1gb
ACL DRYRUN course-api MODULE LIST
ACL DRYRUN course-api DEBUG HELP
ACL DRYRUN course-api FLUSHALL
```

**This is the ideal way to test negative authorization**: dangerous arguments live inside *simulated input* without Redis executing `CONFIG SET`, `MODULE`, `DEBUG`, or `FLUSHALL`.

Expected outcomes:

| Case | Per rule in 8.2 |
|---|---|
| `GET`/`SET` key `course:42` | Allowed |
| `GET` key `other-service:secret` | Denied by key pattern |
| `CONFIG GET`/`SET` | Denied |
| `MODULE LIST` | Denied |
| `DEBUG HELP` | Denied |
| `FLUSHALL` | Denied |

**Note:** `ACL DRYRUN` itself requires appropriate privileges on the admin account performing the check. Exact `NOPERM` replies/formats change across Redis versions; do not hardcode exact error-string parsing as a permanent contract.

### 9.4. Inspecting configured privileges

On a controlled admin connection:

```redis
ACL GETUSER course-api
ACL CAT dangerous
COMMAND INFO CONFIG MODULE DEBUG
```

`ACL GETUSER` reports flags, command rules, keys/channels, and password hashes in the running Redis format. **Never share raw output containing account metadata in public channels.**

### 9.5. Testing effective access with the real account

`ACL DRYRUN` tests ACL authorization, yet does not replace integration tests:

1. App connects with real credentials.
2. App executes permitted commands and verifies real outcomes on lab keys.
3. App is rejected when attempting **a non-destructive operation** outside its namespace.
4. Test reconnect, failover, and role changes.
5. Verify no fallback exists from the restricted user to a full-privilege user.

Never run an actual `FLUSHALL` to prove `FLUSHALL` is blocked; use `DRYRUN` or static/ACL inspection first.

## 10. Redis 7+: protected configuration, module, and debug switches

Beyond ACLs, modern Redis versions include **server-level switches** restricting special command surfaces. Well-known options include:

```conf
enable-protected-configs no
enable-debug-command no
enable-module-command no
```

On Redis 7.x, these options control **protected CONFIG parameters**, **DEBUG**, and **runtime module commands** using modes like `no`, `local`, or `yes`. Check your Redis server version, distribution, and docs because exact semantics and affected subcommands can differ.

### 10.1. ACL and server-level guards differ

| Mechanism | Question answered | Does not replace |
|---|---|---|
| ACL user | May this user run this command/key/channel? | Network/TLS, file permissions |
| `enable-debug-command` | Is the `DEBUG` surface enabled server-wide? | ACL for other commands |
| `enable-module-command` | Is the runtime module command surface open? | Image/signature, startup module controls |
| `enable-protected-configs` | Are protected config changes allowed? | ACL `CONFIG SET` and change review |
| File/container policy | Which artifacts may Redis read/write? | Network user ACLs |

An app blocked by ACL from `CONFIG` is safer when the server also disables unneeded debug/module capabilities. Conversely, if a server switch permits them, ACL must still block inappropriate users.

### 10.2. Caution with local mode

`local` mode, where supported, allows operations per the Redis version's definition of local connections. That **does not mean every local process is trusted**: a compromised service on the same host or container can abuse the local surface.

Prefer disabling unneeded capabilities completely; enable only in labs or specific vendor/runbook scenarios, paired with ACL and host isolation.

### 10.3. "Runtime MODULE disabled" can still have startup modules

Never conclude `enable-module-command no` guarantees zero modules exist: operators can configure modules loaded at startup, or providers may include built-in/module features. Controlling module inventory requires auditing **deployed artifacts and startup configuration**, not relying solely on one runtime flag.

### 10.4. Commands must be verified per version

Modern Redis evolves ACL categories, protected configs, module operations, and `CONFIG` structures. Before pushing a policy to production:

1. Record exact Redis major/minor version and build flavor.
2. Check `COMMAND INFO` / `ACL CAT` on that exact version.
3. Verify the server accepts the `enable-...` directives.
4. Run `ACL DRYRUN` in a lab and confirm expected allow/deny outcomes.
5. Restart a lab instance to verify the policy persists properly.

Never take command flags from an old blog post and apply them blindly to a different Redis version.

## 11. Network, ACL, TLS, and protected mode: applying defense in depth

### 11.1. Redis should never be directly exposed to the Internet

```text
Public internet
     |
     X  No direct Redis data port
     |
Private VPC / controlled networks
     |
App services ---- TLS/auth/ACL ---- Redis primary/replica
Monitor --------- limited ACL ----- Redis metrics
Operator -------- restricted path - Redis admin
```

Firewalls/security groups/network policies must restrict clients reaching Redis data ports; Redis Cluster also uses the **cluster bus** between nodes, and Sentinel has dedicated control-plane endpoints. Simply "setting a password" does not replace network boundaries.

### 11.2. bind and protected-mode as defense in depth

Example standalone Redis **lab on the same host**:

```conf
bind 127.0.0.1
protected-mode yes
```

Binding loopback only suits local labs; production inside a VPC must listen on the right interface, guarded by firewall/TLS/ACL. Protected mode is a **conditional default safety guard**, not a rule permitting all traffic inside an internal network.

Never set `bind 0.0.0.0` and disable protected mode just "so the app connects" and leave the server public.

### 11.3. TLS protects credentials and data in transit

In Redis builds supporting TLS, deployments configure TLS ports, certificates, and auth as appropriate. Directives may include `tls-port`, `tls-cert-file`, `tls-key-file`, `tls-ca-cert-file`, plus replica/cluster TLS settings.

Never copy certificates/private keys into Markdown or source code. TLS must verify **CA/hostname**, and clients must connect only to approved endpoints. In Cluster, addresses announced via `MOVED` or `CLUSTER SHARDS` must be reachable and match certs; TLS on one seed does not guarantee all redirects are secure.

### 11.4. requirepass and the default user

Older Redis commonly configured `requirepass`; on ACL-enabled Redis, understand how compatibility settings interact with `default`. Depending on deployment config, `default` may carry broad privileges for compatibility.

Never rely solely on `requirepass` as fine-grained authorization. Migrate to **named ACL users** and restrict/disable `default` on a plan:

1. Create and verify admin accounts without lockout.
2. Create/test accounts for apps and monitoring.
3. Migrate clients to new credentials with monitoring.
4. Once zero dependencies remain, consider `ACL SETUSER default off` per runbook.
5. Test failover/reconnect, restarts, secret rotation, and backup access.

**Never blindly disable `default`** without a verified admin path: it is very easy to lock out operators' own Redis access.

### 11.5. Rename-command should not be a primary control

Traditional Redis setups sometimes hid/disabled commands using `rename-command`. This is not flexible authorization and can break tooling, upgrades, or module compatibility. On Redis supporting ACLs/protected switches, **prefer ACL allowlists and server-level guards**, verifying policies per version rather than relying on renaming commands as a primary control.

## 12. Configuration must be managed as infrastructure code

Runtime authorization fails if someone can edit `redis.conf`, mounted secrets, container startup args, or module shared-library paths and restart Redis.

### 12.1. Distinguish declared state and runtime state

```text
Desired configuration (Git / IaC / managed config)
                  |
              Review / CI
                  |
           Deployment / restart
                  |
        Redis effective runtime config
                  |
            CONFIG SET (if permitted)
                  |
            CONFIG REWRITE (if permitted)
```

If an operator modifies runtime without updating IaC, the next deploy overwrites the change. Conversely, if an unapproved change is written back to the runtime config file, it can persist unexpectedly across restarts.

### 12.2. Artifacts requiring protection

| Artifact | Risk if overly writable | Measure |
|---|---|---|
| `redis.conf` or ConfigMap | Alters ports, ACLs, persistence | Git review, deployment-account write only |
| ACL file | Adds superusers or wipes privileges | Restricted ownership, audit, secret handling |
| TLS private key | Loss of confidentiality/identity | Secret store, proper file modes, rotation |
| Module `.so`/`.dll` | Loads unapproved native code | Immutable images/artifact verification |
| RDB/AOF/backups | Unauthorized data reads or broken restores | Encryption/access controls/backup retention |
| Cluster `nodes.conf` | Corrupt identity/epoch/slots if hand-edited | Redis-owned file, never hand-edit |
| Sentinel config | Broken discovery/failover on arbitrary edits | Writable by Sentinel, protected from apps |

Scope filesystem permissions to the **Redis process identity**, never letting application users write to Redis config, executable, or module paths.

### 12.3. Config secrets never belong in Git/console logs

Redis passwords, ACL user hashes, private keys, and sensitive endpoints must be managed by a secret manager per org policy. With ACL config files, lock down read access and keep contents out of CI build logs. Never emit password-bearing connection URIs into HTTP error logs.

### 12.4. Managed Redis has distinct boundaries

Some managed Redis services disable `CONFIG SET`, `MODULE LOAD`, `DEBUG`, or require edits via the provider's control plane/API. **Do not treat this as a flaw to work around.** The legitimate admin path is parameter groups/managed consoles/IaC and provider RBAC.

Protection policies must include **cloud account privileges** governing Redis instances, security groups, snapshots, and credential rotation, because Redis ACL cannot block admin actions performed outside the server through infrastructure APIs.

## 13. Safe workflow for config or module changes

Classify `CONFIG`/`MODULE`/`DEBUG`/admin changes into:

- **Read-only diagnosis:** operators/monitors may read approved subsets.
- **Routine controlled change:** low-risk config edits with diffs and rollback.
- **High-impact change:** module load/unload, admin ACL changes, restores, failovers, reboots, network/security parameters.
- **Emergency break-glass:** handling active incidents with short-lived access and strict auditing.

### 13.1. Six-step change checklist

1. **Scope:** exact node/cluster/shard, Redis version, current and target values.
2. **Impact:** RPO/RTO, Redis writes, replication, persistence, Java connections, and external dependencies.
3. **Approval:** right role, approver, change window, and rollback criteria.
4. **Preflight:** backup/restore verified, healthy monitoring, replica readiness, and admin locks.
5. **Execution:** via logged automation/runbooks; avoid ad-hoc commands in production.
6. **Verification:** config/ACL/role state, errors, latency, backups, client reconnects, and security posture post-change.

### 13.2. Process-level example of changing maxmemory

```text
Request: increase maxmemory for Redis cache shard A
Before: read current config, used_memory, RSS, eviction rate
Plan: account for node RAM, copy-on-write, replica sync buffers
Change: execute via approved management workflow
Verify: config effective, no OOM, p99, miss/eviction trend
Rollback: revert desired config or runtime value per runbook
Audit: who/when/why/expected/result
```

The concern is not merely valid `CONFIG SET` syntax, but that **memory changes can cause OOMs or eviction shifts** and demand before/after evidence.

### 13.3. Emergency credentials must never be "forever admin"

Break-glass accounts need an owner, activation criteria, temporary elevation if supported by infrastructure, event logging, and post-incident rotation/revocation. Never save break-glass passwords in Java apps or periodic CI jobs "for convenience."

## 14. Difference between read-only admin commands and side-effect commands

Names like "GET," "INFO," or "LIST" do not automatically mean insensitive, nor does "SET" automatically mean administrative.

### 14.1. Practical capability matrix

| Command/branch | Need group | Notes |
|---|---|---|
| `PING` | Basic health | Does not verify business role/ACL |
| `INFO stats` | Monitoring | Can reveal topology/counters; restrict access |
| `CONFIG GET` | Config diagnostics | Reads config; can expose metadata |
| `CONFIG SET` | Change control | Alters runtime; dedicated admin needed |
| `CONFIG REWRITE` | Config persistence | Modifies config file when permitted |
| `MODULE LIST` | Inventory | Lists loaded modules |
| `MODULE LOAD`/`UNLOAD` | Code lifecycle | High privilege, approval required |
| `DEBUG HELP` | Internal debug surface | Never grant to apps/monitors by default |
| `SLOWLOG GET` | Troubleshooting | Can expose keys/arguments; needs redaction |
| `CLIENT LIST` | Connection diagnostics | Can expose client names/addresses |
| `MONITOR` | Command stream | Significant overhead and data exposure |
| `ACL LOG` | Security audit | Account/command metadata; security/operators only |
| `ACL SETUSER` | Identity management | Modifies privileges; never for apps |
| `FLUSHALL` | Destructive operation | Never in ordinary applications |

### 14.2. Prefer dedicated monitoring APIs

If observability only needs memory and OPS, collect metrics via a least-privilege exporter/agent or filtered monitoring interface—**never** grant a monitoring user `+@all` to read everything directly.

### 14.3. Do not confuse Redis read limits with cloud control privileges

Someone barred from `CONFIG SET` inside Redis who still holds rights to swap StatefulSet images, cloud parameter groups, or Kubernetes Secrets can still alter system behavior. Security reviews must cover **control-plane RBAC**, not just Redis ACL files.

## 15. Monitoring denied behavior: ACL LOG and auditing limits

A sound ACL policy needs evidence that admin commands are not invoked by application identities. Redis provides `ACL LOG` to inspect certain **authentication or authorization failure** events.

### 15.1. Reading denied events

From an appropriately privileged security/operator account:

```redis
ACL LOG 20
```

Entries help answer:

- Which user was denied?
- Which command or key/channel pattern was involved?
- Was the error authentication, command privilege, or key access?
- Anything notable about client address, timestamp, or repeat count?

Exact fields and aggregation behavior depend on Redis version. **Never treat `ACL LOG` as a durable audit ledger.** It has bounded retention/entry count, resets on process restart, and generally does not record **successful** admin commands.

### 15.2. Never reset logs casually

`ACL LOG RESET` clears the server's ACL log history. This is an incident-sensitive admin action; never let monitoring exporters reset it just to keep dashboards "clean."

Before clearing/changing retention in production, export required data per security policy with an external audit trail.

### 15.3. Distinguishing ACL LOG, SLOWLOG, MONITOR, and audit records

| Source | What it shows | Must not be mistaken for |
|---|---|---|
| `ACL LOG` | Authentication/authorization denials | Complete record of all successful commands |
| `SLOWLOG` | Commands exceeding server duration threshold | Full access log; may hold sensitive args |
| `MONITOR` | Live command stream while actively watching | Zero-overhead or immutable standard audit log |
| Redis server log | Operational events, startup, failures, warnings | Full business transaction audit |
| Deployment/IaC audit | Who approved/edited files, modules, configs | Record of every Redis socket command |
| Managed cloud audit log | Who called provider APIs, per service | Proof of every key/Redis command change |

To track who altered privileged configs/modules, **control the execution point** (automation gateways/change tools), maintain signed/immutable logs, and detect post-deploy drift—never run `MONITOR` continuously in production.

### 15.4. Designing alerts for ACL signals

Signals to consider:

- User `course-api` repeatedly denied `CONFIG`/`MODULE`/`DEBUG`.
- Spikes in `NOAUTH`/`WRONGPASS` post-deploy.
- New users appearing outside approved lists.
- `+@all` or `~*` rules added outside change windows.
- Managed policies switching from disabled to enabled for modules/debug.
- Config drift in `enable-...`, `bind`, ACL, TLS, or snapshot settings.

**A single `NOPERM` can be a deploy bug or an approved test**; correlate with releases, actors, and source addresses before declaring an attack. Never ignore persistent errors assuming they are harmless warnings.

## 16. Authorizing Java applications and managing credentials

A typical Java service should use a **named Redis ACL account**, never default admin. Illustrative Spring Boot 3.x config (verify against your version):

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      username: ${REDIS_APP_USER}
      password: ${REDIS_APP_PASSWORD}
      ssl:
        enabled: true
```

In real deployments, `REDIS_APP_USER`/`REDIS_APP_PASSWORD` resolve from the environment/secret provider at runtime; never commit literal secrets to repositories. Server/network TLS must genuinely be configured on Redis, not merely toggled on the client.

### 16.1. Each service holds only permissions matching its data model

| Java component | Example commands needed | Example key namespace |
|---|---|---|
| Course catalog API | `GET`, `SET`, `EXPIRE`, `TTL` | `cache:course:*` |
| Student progress service | `HGET`, `HSET`, `HINCRBY`, `EXPIRE` | `progress:*` |
| Ranking service | `ZADD`, `ZRANGE`, `ZSCORE` | `leaderboard:*` |
| Event publisher | `XADD`, `XLEN` | `stream:course:*` |
| Stream worker | `XREADGROUP`, `XACK`, `XAUTOCLAIM` (when needed) | `stream:course:*` |
| Monitoring agent | `PING`, `INFO`, and suitable read-only admin checks | Needs no general data-key access |

Each component may also need foundational commands like `HELLO`, `CLIENT SETNAME`, `SELECT` (DB selection differs in Cluster), or `COMMAND` depending on library. **Never open all of `@admin`** if connection bootstrap hits `NOPERM`: inspect logs, `ACL DRYRUN`, and client docs to grant the exact subcommand/behavior.

### 16.2. The Java client is not automatically a security boundary

```text
Java Repository API: only GET/SET
                 |
         redisCommands (powerful user)
                 |
       Redis server: +@all ~*
```

A Java interface exposing only `GET`/`SET` does not restrict the credential's server-side privileges. If a library is abused or a new code path appears, Redis still allows admin commands beyond the interface. Enforce ACLs **on Redis**.

### 16.3. Secret rotation without breaking availability

A rotation runbook needs:

1. Issue new credentials via secret manager/ACL per policy.
2. Confirm the server accepts the new credential.
3. Roll out Java instances in batches, verifying reconnects.
4. Confirm zero clients still use the old credential.
5. Revoke the old secret and watch for `AUTH` failures.
6. Verify failover replicas/new primaries also hold matching ACL configs.

Never swap passwords and bounce all Java instances simultaneously without checking pools/reconnects, which can cause downtime or reconnection stampedes.

### 16.4. Never pass secrets into logs or exceptions

In Java, avoid logging full Redis URLs containing passwords; never print env vars/secret values in test reports. Protect TLS client certificate private keys and rotate them like separate credentials. Logs may also carry student/tenant key names; apply redaction and retention limits.

## 17. Sentinel, Redis Cluster, and ACL/ADMIN scope

### 17.1. Standalone and replication

In standalone primary–replica setups, apply named ACL users properly for apps/monitors across relevant nodes. Replication can propagate certain security/ACL states depending on Redis version config, yet **never assume all ACL files or secrets across all hosts have converged safely**. Test primary and replica across restarts/failovers.

If an admin mistakenly grants `CONFIG` to a replica-reading client, that replica can suffer local changes or OS drift even though it is not the current primary. Replica role does not remove dangerous admin surfaces on that Redis process.

### 17.2. Sentinel is a separate control plane

Sentinel runs on its own port with `SENTINEL ...` commands, discovery, and failover. With ACL/passwords, separate:

- Java's Redis data user.
- Sentinel discovery user if needed, scoped to topology queries.
- Sentinel-to-Redis credentials for monitoring/replication/failover.
- Operator identity to alter Sentinel config.

Never reuse one full-privilege app credential across both Sentinel and Redis data nodes just to reduce secret count. An account permitted to run `SENTINEL FAILOVER` must never belong to an HTTP API.

### 17.3. Redis Cluster has multiple primaries requiring uniform ACL policies

Redis Cluster shards by slot. ACL key patterns are enforced on **every node executing commands**; an account scoped to keys on node A does not imply consistency on B/C. When clients follow `MOVED` to another primary, they authenticate with proper credentials on the new node.

Verify:

1. Bootstrapping from multiple Cluster seed nodes.
2. Confirming identical allow/deny policies on every primary/replica candidate.
3. Ensuring promoted replicas preserve expected app policies post-failover.
4. Confirming CLI/clients never fall back to default admin on `MOVED`/reconnect.
5. Ensuring all nodes use compatible TLS/ACL/announce settings.

**One weakly configured node exposes every shard/key it owns**, regardless of strong ACLs elsewhere. Automation should audit compliance **per node**, never sampling one node for the entire cluster.

### 17.4. Managed Redis: RBAC on the control plane

In managed Redis, Redis users may govern only data commands, while configs/modules/diagnostics are locked behind the provider's control plane. Audit both layers:

- Who can alter network exposure/TLS/ACL in the cloud console?
- Who can create/restore snapshots or edit parameter groups?
- Who can upload modules/plugins if supported?
- Who can modify topology, restart instances, or trigger manual failovers?

**A Redis ACL user cannot constrain a full-privilege cloud IAM user.** Separate roles across both layers.

## 18. Safe negative authorization testing in a lab

The goal is confirming application users **lack administrative privileges** without disrupting services. Never use production or environments containing others' data.

### 18.1. Preparing a local Redis lab

Learners can start an appropriate Redis version **on an isolated non-production port**, listening only on localhost with a dedicated data directory. Ensure a lab admin account exists before editing users. Example:

```bash
mkdir -p /tmp/redis-security-lab
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-security-lab --save "" --appendonly no
```

**Prerequisites:** Linux/macOS/WSL lab host with Redis binary and port 16379 free. Commands are learner instructions only; this STEP 4 lesson **does not execute** Redis or create files outside assigned lesson deliverables. Never disable persistence in production.

### 18.2. Configuring the user strictly in the lab

Enter `redis-cli -p 16379` via an admin session in the isolated environment:

```redis
ACL SETUSER course-api reset on >REPLACE_WITH_LONG_RANDOM_SECRET ~course:* +ping +get +set +hget +hset +ttl +expire
ACL GETUSER course-api
```

Use only secrets generated by a proper lab secret tool. Using the literal placeholder as a real password is an anti-pattern. Never paste lines with real secrets into tickets, screenshots, or Git. In production, ACL edits follow config/change processes.

### 18.3. Verifying permissions with ACL DRYRUN

From the admin connection, run:

```redis
ACL DRYRUN course-api GET course:42
ACL DRYRUN course-api SET course:42 published
ACL DRYRUN course-api GET another:secret
ACL DRYRUN course-api CONFIG GET maxmemory
ACL DRYRUN course-api CONFIG REWRITE
ACL DRYRUN course-api MODULE LIST
ACL DRYRUN course-api DEBUG HELP
ACL DRYRUN course-api FLUSHALL
ACL DRYRUN course-api ACL SETUSER intruder on
```

**Important:** this is `ACL DRYRUN`, not executing `CONFIG REWRITE`, `FLUSHALL`, or modifying real ACL users. Run negative tests on Redis 7+ supporting `DRYRUN`; on older versions lacking it, inspect ACL rules via config readback or test only **an ungranted read command** on a test user—never destructive admin commands.

### 18.4. Testing the positive flow

Log in as the app user on a separate connection and verify:

```redis
SET course:42 published
GET course:42
TTL course:42
```

Confirm commands within the permitted namespace succeed. You can run `ACL WHOAMI` to verify the active user **if the account holds permission for it**; otherwise verify via connection credentials and logs. Never grant full privileges just to call `WHOAMI`.

### 18.5. Keep separate from the admin session

A frequent lab mistake is running `ACL DRYRUN` as admin and forgetting to actually connect as `course-api`, concluding the app is restricted because "`GET course:42` succeeded." Maintain **two independent connections**: one for policy setup/readback and one for positive tests as the restricted user.

### 18.6. Cleaning up the lab

Stop only the Redis process/terminal you created. If cleaning test keys/users, verify the lab endpoint first; never run `FLUSHALL` on machines with work data, and never copy secret files into practice reports.

## 19. Designing multi-layer tests for CONFIG/MODULE/DEBUG

### 19.1. Role-based permission test matrix

| Action | App | Monitor | Regular operator | Break-glass |
|---|---|---|---|---|
| `GET`/`SET` on app keys | Permitted within namespace | Not needed | Task-dependent, usually no | Possible under approval |
| `INFO stats` | Only if app needs | Limited permission | Permitted | Permitted |
| `CONFIG GET` | No | Policy-dependent, usually no | Read-only possible | Per runbook |
| `CONFIG SET` | No | No | Via change process, separate account possible | Only when approved |
| `CONFIG REWRITE` | No | No | High privilege | When needed with rollback |
| `MODULE LIST` | No | Read-only inventory possible | Audit-dependent | Possible |
| `MODULE LOAD`/`UNLOAD` | No | No | Approved deployment service | Very restricted emergency |
| `DEBUG` | No | No | Never by default | Exceptional cases, server switch enabled |
| `ACL SETUSER`/`LOAD` | No | No | Security IAM automation | Audited emergency |
| `FLUSHALL`/`SHUTDOWN` | No | No | Never in daily ops | Runbook only |

**"Possible" is an organizational decision**, not a mandatory grant. Break-glass privileges, if designed, must also constrain duration, endpoints, and auditing.

### 19.2. Testing side effects in an isolated environment

For genuinely needed changes like enabling AOF or upgrading a module, test in staging first:

1. Redis/module versions match production.
2. Keyspace/payloads/hot keys match or use documented scale factors.
3. Primary–replica/Cluster topology matches.
4. Snapshots/restore and rollback verified.
5. Measure connection errors, p95/p99, memory, and persistence status.
6. Verify ACL state survives restart/failover.

Never "run `DEBUG SEGFAULT` to prove ACL blocks it" when `DRYRUN` verifies it safely. Negative tests should avoid side effects.

### 19.3. Policy drift detector

A periodic check can compare **expected policy** against **observed policy**:

```text
Expected:
  course-api: GET/SET/HGET/HSET/EXPIRE/TTL on course:*
  Redis module runtime loading disabled
  Redis debug command disabled

Observed:
  ACL GETUSER course-api
  approved Redis config snapshot
  deployment manifest / image digest

If changed:
  alert --> security review --> explain drift --> rollback if unauthorized
```

Never log raw secrets or user password hashes. Config/audit readers must also run with least-privilege identities, reasonable intervals, and version-comparable output formats.

## 20. Runbook when signs of administrative privilege abuse appear

### 20.1. Incident signals

- `ACL LOG` records repeated `CONFIG`/`MODULE`/`DEBUG` denials for an app user.
- Unexpected new ACL users or overly broad permissions appear.
- Redis config drift occurs outside deployment windows.
- An unapproved module/version appears in inventory.
- Redis restarts/crashes or persistence/replication changes without tickets.
- A Java deployment leaks secrets or logs contain credentials.

### 20.2. Ordered defensive workflow

1. **Confirm scope:** identify nodes/clusters, time window, accounts, and command categories involved.
2. **Limit damage:** isolate suspected access paths via firewall/RBAC/credential revocation per incident plan; assess service impact before locking users.
3. **Preserve evidence:** collect server logs, current `ACL LOG`, config/IaC history, cloud audit logs, and metrics; do not reset logs immediately.
4. **Inspect state:** compare ACL users, command categories, protected flags, module inventory, topology, and persistence against approved baselines.
5. **Recover:** roll back unapproved changes via automation/runbook; if image/process compromise is suspected, rebuild from trusted artifacts and restore verified data.
6. **Rotate credentials:** app/admin/replication/TLS in a service-preserving sequence, removing old accounts.
7. **Assess data:** check modified/deleted keys, module impact, backup integrity, replica convergence, and business reconciliation.
8. **Postmortem:** root cause, ACL scope, missing controls, alert gaps, timeline, and preventive actions.

### 20.3. Do not react with destructive commands before understanding the system

Running `FLUSHALL`, `DEBUG`, `CLUSTER RESET`, arbitrarily swapping roles, or resetting all credentials at once can destroy evidence and worsen outages. **Prioritize isolating access and collecting read-only evidence** before touching topology/persistence per plan.

### 20.4. Risks from over-privileged monitoring accounts

If a monitoring exporter mistakenly uses a root/admin account and leaks its token, an abuser gains `CONFIG`/`MODULE`/`DEBUG` even though the exporter only calls `INFO`. Remediation goes beyond adding a firewall:

- Separate a read-only monitor identity.
- Remove admin credentials from exporter config.
- Restrict network paths.
- Rotate secrets and verify with `ACL DRYRUN`.
- Add alerts for admin command attempts.

### 20.5. Continuous hygiene

Periodically audit unused accounts, expired secrets, host/network exposure, module inventory, ACL policy drift, and backup restores. Legitimate yet undocumented changes represent **configuration drift** to resolve before they become incidents.

## 21. Practice exercises and scenarios with guided answers

All exercises use **hypothetical scenarios or isolated Redis labs**. When example commands appear inside `ACL DRYRUN`, they test permissions only—never extract dangerous arguments to run directly in production. Real ACL/runtime changes require approval.

### Exercise 1 — Classify commands by blast radius

Given: `GET`, `HSET`, `CONFIG REWRITE`, `MODULE LOAD`, `DEBUG HELP`, `FLUSHALL`, `ROLE`, `ACL SETUSER`.

**Task:** group into business, diagnostics/observation, and high-risk administration.

**Answer:** `GET`/`HSET` are business operations still needing key patterns; `ROLE` reads topology; `CONFIG REWRITE`, `MODULE LOAD`, `DEBUG`, `FLUSHALL`, and `ACL SETUSER` expose administrative surfaces or high risk. `DEBUG HELP` itself may not crash Redis, yet granting the `DEBUG` family opens dangerous branches.

### Exercise 2 — Why does GET need a key namespace limit?

An app user has `+get ~*` and no `CONFIG`/`MODULE`/`DEBUG`.

**Task:** does this policy sufficiently protect student data?

**Answer:** not yet. The app can `GET` sensitive keys of other services/tenants. Apply an allowlist of key prefixes like `~cache:course:*` and enforce business authorization in Java.

### Exercise 3 — Does CONFIG SET survive restart?

An operator changes a Redis setting via `CONFIG SET` in staging, yet the next deploy uses the old config file.

**Task:** what outcomes can happen?

**Answer:** runtime changes immediately, yet upon restart may revert to desired config; if `CONFIG REWRITE` ran and was permitted, the file may have updated. Compare desired vs. effective config and execute via change management.

### Exercise 4 — Does CONFIG RESETSTAT destroy data?

An exporter holds `CONFIG RESETSTAT` and runs it periodically.

**Task:** what is the primary risk?

**Answer:** it resets stats, skewing dashboards/deltas and breaking continuity during incident analysis; never grant it to an exporter needing only `INFO`.

### Exercise 5 — MODULE LOAD and startup modules

Redis sets `enable-module-command no`, yet the production image loads a module at startup.

**Task:** can you conclude no native modules are running?

**Answer:** no. The runtime switch does not override deployment images/startup configs. Control module artifacts, configs, filesystems, versions, and inventory.

### Exercise 6 — DEBUG is not for health checks

An operations team wants probes to run `DEBUG` periodically to verify Redis health.

**Task:** propose an alternative.

**Answer:** use `PING`/`INFO`/`ROLE` and latency/slowlog under a minimal read ACL, paired with a data-path probe in a test namespace. Keep `DEBUG` out of probes.

### Exercise 7 — Granting READ-only access to CONFIG

An observer needs memory config without write ability. Someone suggests granting `+config`.

**Answer:** risky because it opens the entire `CONFIG` family; on versions supporting subcommand ACLs, consider `+config|get`, though it still reads broad config. Better yet, use an exporter filtering only needed metrics.

### Exercise 8 — DRYRUN for destructive commands

```redis
ACL DRYRUN course-api FLUSHALL
ACL DRYRUN course-api CONFIG SET maxmemory 1gb
```

**Task:** does this delete data or alter `maxmemory`? Expected result for a least-privilege app?

**Answer:** simulated commands do not execute. The app rules in Section 8 deny both. Only an admin account holding `ACL DRYRUN` rights performs this check.

### Exercise 9 — Blocking MODULE without blocking FLUSHALL

A policy sets `-module -debug -config +@all` in server-parsed rule order.

**Task:** is this acceptable because the three prominent groups are blocked?

**Answer:** no. You must evaluate `FLUSHALL`/`SHUTDOWN`/`ACL`/`CLUSTER` and key writes too. ACL rules are order-sensitive, so verify the effective state with `ACL GETUSER`/`ACL DRYRUN`. Prefer building allowlists from `reset`.

### Exercise 10 — Why is MONITOR not a safe audit log?

A team plans to run `MONITOR` 24/7 to log all Redis commands centrally.

**Answer:** overhead risks, data exposure, leaking keys/arguments, and lack of immutable full-audit guarantees. Prefer change-gateway/IaC auditing, `ACL LOG` for denials, and filtered telemetry.

### Exercise 11 — App loses access after rotation

A Java secret rotates, yet several pods retain old credentials; Redis logs many `AUTH` failures.

**Task:** propose a safer sequence.

**Answer:** overlapping credentials window, batched rollout, verifying reconnects and old-secret client count before revoking, followed by auditing. Never reset everything simultaneously.

### Exercise 12 — Never share default across services

Course, progress, and events services all share an account with `+@all ~*`.

**Answer:** one service leaking credentials compromises both data and the admin plane. Separate accounts by service, key patterns, and commands; give monitors/operators separate identities and disable `default` per runbook post-migration.

### Exercise 13 — Observer needing INFO

A monitoring agent only collects memory, CPU, commandstats, and replica status.

**Task:** does it need `CONFIG SET`, `MODULE LOAD`, `DEBUG`, or `FLUSHALL`?

**Answer:** no. Grant minimal metrics-reading privileges, configure the exporter to limit output fields, and check for metadata leakage.

### Exercise 14 — Privilege drift after failover

Java can `SET` on Redis primary A, yet after failover promotes replica B, clients receive `NOPERM`.

**Task:** what could the root cause be?

**Answer:** B's policy/credentials differ from A, ACL persistence failed, secret management/replication drifted, or client fallback occurred. Check ACL policies across every node/HA candidate and startup state; never open `+@all` as a quick fix.

### Exercise 15 — Cluster with three primaries and one weak node

Redis Cluster nodes A/B/C: A has a least-privilege app user; B/C retain a full-privilege `default` user.

**Answer:** the Cluster lacks a uniform security posture. Clients redirecting to B/C can exercise broad rights, creating a weak link. Deploy and test policies uniformly per node.

### Exercise 16 — Does a module update require downtime?

A feature depending on a native module needs a version upgrade.

**Task:** what must be verified before `MODULE UNLOAD`/`LOAD`?

**Answer:** Redis/module version compatibility, persistence/restore, data types/commands, replication/failover, clients, artifact provenance, backups, and rollback. If managed service forbids it, use the provider's control plane.

### Exercise 17 — Enabling enable-debug-command just to diagnose?

An operator wants to enable `DEBUG` in production for a p99 spike before collecting `SLOWLOG`/`INFO` and traces.

**Answer:** insufficient justification. Collect safe observability first; reproduce in staging; enable `DEBUG` only under a runbook/vendor guidance, approval, ACL, and tight time window.

### Exercise 18 — Is a CONFIG-read account completely safe?

An account has only `+config|get`.

**Task:** can this credential be shared with all developers?

**Answer:** no. Config metadata can reveal network/persistence/security posture; restrict access and do not treat `GET` subcommands as risk-free.

### Exercise 19 — Does an empty ACL LOG mean nobody ran CONFIG?

An operator legitimately changed config via procedure, yet `ACL LOG` shows no entry.

**Answer:** `ACL LOG` primarily logs denied events, not a complete audit of successful commands. Cross-check change logs, IaC history, console/API audits, and effective config.

### Exercise 20 — Responding to an anomalous user

Alerts show `course-api` denied `CONFIG` repeatedly, while a new user appeared in `ACL LIST` outside any change window.

**Task:** write a 6-step runbook without destroying evidence.

**Guided answer:** identify source/actor/timeline; restrict suspected credential access; preserve `ACL LOG`/server logs/config snapshots/cloud audits; diff expected vs. observed ACLs/modules/configs; restore via approved automation and rotate secrets; verify data/replication and write an incident report. Never run `FLUSHALL` or clear `ACL LOG` to "clean up."

## 22. Self-check questions

1. Why should an application's Redis account not share the same identity as an operator?
2. Do Redis `CONFIG GET` and `CONFIG SET` carry the same side effects and disclosure risks?
3. Does `CONFIG SET` always survive restarts? Which factors govern this?
4. How does `CONFIG REWRITE` differ from a runtime-only change?
5. Why can `CONFIG RESETSTAT` impair incident analysis despite deleting no business data?
6. Does protecting `CONFIG SET` in Redis ACL prevent a cloud IAM admin from changing parameter groups?
7. Why is `MODULE LOAD` far more sensitive than `GET` on a key?
8. What information-disclosure risk does `MODULE LIST` carry?
9. Why verify module signatures/checksums and provenance?
10. Does `enable-module-command no` replace all startup module controls?
11. If a module loads cleanly on primary A, why still check replicas, persistence, and restore?
12. Why never grant `DEBUG` to a monitoring exporter?
13. What does Redis `SLOWLOG` measure? Does it replace `DEBUG` for all diagnostics?
14. Why do read commands like `INFO`/`CLIENT LIST` still require authorization and redaction?
15. In Redis ACL, what separates command allowlists from key patterns?
16. Does rule `~course:*` verify which student may read which course?
17. Why is `+@all -@dangerous` not least privilege?
18. Must ACL categories be verified per Redis/module version?
19. On supporting versions, how does `+config|get` differ from `+config`?
20. Why can `+config|get` remain metadata-sensitive?
21. What are `ACL CAT dangerous` and `COMMAND INFO` used for?
22. How does Redis 7+ `ACL DRYRUN` test dangerous commands without side effects?
23. Who should have permission to run `ACL DRYRUN` in admin environments?
24. Should application `NOPERM` be tested with the real user or only by reading config files?
25. Why can running `ACL SETUSER default off` in the wrong order cause a lockout?
26. Does Redis `requirepass` satisfy per-service/command/key authorization?
27. Which protection layer do `enable-protected-configs`, `enable-debug-command`, and `enable-module-command` belong to?
28. Why must Redis protected switch options be verified per version?
29. Does protected mode replace firewalls, TLS, or ACLs?
30. If Redis listens only on a private IP, are least-privilege users still required?
31. What consequences can follow leaking credentials via Redis URLs in logs?
32. Should Pub/Sub accounts receive `&*` by default or narrow patterns?
33. What is the danger surface of `CLIENT PAUSE` and `CLIENT KILL`?
34. Why must `FLUSHALL` still be blocked even when `CONFIG`/`MODULE`/`DEBUG` are blocked?
35. Why must `EVAL` or `FUNCTION LOAD` be evaluated differently from `GET`/`SET`?
36. Why should monitoring exporters not run `MONITOR` continuously in production?
37. Does `ACL LOG` record every successful administrative command?
38. Which other audit sources are needed when investigating config/module edits?
39. Can Redis ACL stop a developer permitted to swap container images containing a module?
40. Why must every Redis Cluster node enforce consistent security policies?
41. When a Redis replica is promoted, which ACL/credential elements must be verified?
42. Must the Redis Sentinel control plane share identical ACL/credentials with the Redis data plane?
43. Why should you not open `+@all` when a Java client reports `NOPERM` during `HELLO`/`CLIENT SETNAME`?
44. When rotating secrets, what sequence avoids lockouts and mass disconnects?
45. Which negative authorization tests can use `ACL DRYRUN` instead of live execution?
46. If `ACL LOG` shows many `CONFIG NOPERM`s without business errors yet, should you ignore them?
47. Why must module artifacts never be writable by untrusted process users?
48. What should be verified after an automated Redis config change?
49. When admin command abuse is discovered, why must you never run `FLUSHALL` or `RESET` logs to "clean up"?
50. What three minimum control layers must exist alongside Redis ACL to protect `CONFIG`, `MODULE`, and `DEBUG`?

## 23. Checklist for protecting Redis in development and operations

### 23.1. Before deploying a Java service to production

| Area | What to confirm |
|---|---|
| **Users** | Separate accounts for apps, monitors, operators, automation, and break-glass |
| **Default account** | Do not share a full-privilege default user across services |
| **Commands** | Apps hold only an allowlist of commands needed for business logic |
| **Keys** | Restricted to exact namespaces; tenant logic handled in app layer |
| **Channels** | Pub/Sub channels scoped; never grant `&*` casually |
| **CONFIG** | Apps have no `CONFIG GET`/`SET`/`REWRITE`/`RESETSTAT` absent approved need |
| **MODULE** | Apps cannot load/unload modules; inventory audited |
| **DEBUG** | Disabled/restricted at server and ACL per version |
| **Additional admin** | ACL management, `FLUSHALL`, `SHUTDOWN`, `REPLICAOF`/`CLUSTER` commands controlled |
| **Protected switches** | `enable-...` aligned with policy and Redis version |
| **Network** | Redis port open only within permitted networks; never exposed to Internet |
| **TLS** | Encrypted traffic and certificate verification where required |
| **Secrets** | Absent from Git, shell history, HTTP logs; rotation in place |
| **Config** | Write access controlled on Redis/IaC/ACL/module artifacts |
| **Filesystem** | Apps cannot write to Redis configs, module paths, or snapshots |
| **Monitoring** | Read-only identity, redacted `ACL LOG`/metrics |
| **HA** | Consistent ACLs across replicas/Cluster nodes post-failover |
| **Audit** | Change approvals, config diffs, and cloud control-plane logs |
| **Backups** | Snapshots/restores tested and stored securely |

### 23.2. Checklist before a privileged change

```text
[ ] Identified node, instance, cluster, Redis version, and data criticality
[ ] Verified command/parameter support on the running Redis version
[ ] Classified impact: config / code module / debug / topology / identity
[ ] Secured approval, accountable owner, and change window
[ ] Saved approved baseline and rollback plan
[ ] Tested in matching staging/lab environment
[ ] Confirmed backups and restore paths
[ ] Checked primary/replica/Cluster health pre-change
[ ] Protected credentials and artifacts
[ ] Active health/SLO/error alerts throughout the change
[ ] Defined stop criteria, rollback authority, and incident escalation
```

### 23.3. Post-change checklist

```text
[ ] Redis effective config matches desired config or approved diff
[ ] App ACL still blocks CONFIG, MODULE, DEBUG, and other admin commands
[ ] ACL DRYRUN positive/negative checks PASS
[ ] Module inventory/version/signature matches approved artifacts
[ ] Redis server, replica/Cluster/Sentinel topology healthy
[ ] Java clients reconnect cleanly after restart/failover when needed
[ ] P95/P99, errors, memory, persistence, and replication within bounds
[ ] No unapproved ACL users/permissions present
[ ] Audit records/change ticket record timestamp, actor, outcome
[ ] Secret rotation/revocation tracked
[ ] No credentials leaked in logs/artifacts outside approved scope
```

### 23.4. Signals that must trigger alerts

| Signal | Suggested priority | Investigation direction |
|---|---|---|
| App user holds `CONFIG`/`MODULE`/`DEBUG` allow rule | High | Compare expected ACL, roll back grant |
| Unusual spike in `CONFIG`/`MODULE`/`DEBUG` `NOPERM` | High | Source client, release, credential compromise |
| `ACL SETUSER`/`LOAD` outside change window | High | Operator activity, admin compromise |
| Uninventoried new module appears | High | Image, filesystem, deployment/host access |
| Protected switches changed outside change window | High | Config drift, cloud audit |
| Default user enabled with full rights unexpectedly | High | ACL/config state |
| Redis data port exposed to Internet | Critical | Firewall/bind/security group |
| `MONITOR`/`SLOWLOG` output sent to public logs | High | Data exposure, log redaction |
| Redis primary and replica hold mismatched ACL policies | High | Failover readiness |
| App `NOPERM` due to missing legitimate command | Medium | Client behavior, allowlist change review |

### 23.5. Quick decision table for on-call operators

| You see | **Do not do** | Do |
|---|---|---|
| Java `NOPERM` `GET`/`HSET` | Grant `+@all` | Check `ACL LOG` + `DRYRUN`, add exact command/key rule |
| Java reports `NOPERM CONFIG` | Give app `+config` | Identify why app calls `CONFIG`; remove dependency |
| Module needs update | Run `MODULE UNLOAD` immediately | Review compatibility, artifact, backup, change window |
| Redis is slow | Enable `DEBUG` casually | `INFO`/`SLOWLOG`/`LATENCY`/traces, lab reproduction |
| `ACL LOG` shows suspicious `NOPERM` | Reset `ACL LOG` | Collect evidence, inspect source/actor |
| App fails auth post-failover | Make `default` admin | Compare policies/secrets on promoted node |
| Want quick config fix | `CONFIG SET` and forget | Sync IaC, approval, runtime verification |
| Module command absent in managed service | Try bypassing policy | Use approved provider control plane |
| Admin account compromised | Wipe all data | Contain, revoke/rotate, preserve evidence, reconcile |

## 24. Summary of sound design and references

### 24.1. Principles to remember

**`CONFIG`, `MODULE`, and `DEBUG` are administrative surfaces with far wider scope than business data reads/writes.** Evaluate them by their impact on configuration, code running inside the Redis process, data, security posture, and availability.

In ACL-enabled Redis, a Java application should receive **explicit permission only for required commands/keys/channels**, never `+@all` by default. Administrators need separate accounts and control-plane channels; observers should read only required metadata. Redis 7+ protected switches add server-level guardrails, yet do not replace ACLs, firewalls, TLS, startup config protection, or cloud IAM.

When verifying policies, use **`ACL DRYRUN` and `ACL GETUSER`** in authorized environments instead of running destructive test commands. When threats emerge, preserve evidence, tighten privileges, audit config drift, and recover via approved procedures. Protecting a Redis server includes protecting **everyone capable of modifying Redis from outside Redis**, such as Kubernetes, cloud, and CI/CD accounts.

### 24.2. "Need → appropriate privilege" mapping

| Need | Authorization direction |
|---|---|
| Course-reading API | `GET`/`HGET` in app namespace |
| Progress-writing API | `HSET`/`HINCRBY`/`EXPIRE` in namespace |
| Background worker processing Streams | `XREADGROUP`/`XACK`/`XAUTOCLAIM` as needed plus key scope |
| Exporter monitoring Redis | `PING`/`INFO` and needed read-only diagnostics |
| Inspect config for diagnosis | `CONFIG GET`/read subcommand if version/policy permits |
| Change config | Approved, audited operator/automation with rollback |
| Check module inventory | Read-only `MODULE LIST` if policy permits |
| Load/unload modules | Deployment/security admin with artifact verification |
| Internal debugging | Exceptional cases, staging/vendor runbooks |
| ACL policy changes | Identity/security automation |
| Redis Cluster/Sentinel failover | HA control plane/runbook, never an HTTP app |
| Test blocked commands | `ACL DRYRUN`/non-destructive negative tests |

### 24.3. Official Redis documentation

- [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/) — networking, authentication, ACLs, and defense layers.
- [Redis Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) — ACL users, categories, key/channel patterns.
- [ACL SETUSER](https://redis.io/docs/latest/commands/acl-setuser/) — creating and updating Redis ACL user privileges.
- [ACL GETUSER](https://redis.io/docs/latest/commands/acl-getuser/) — inspecting effective user rules.
- [ACL DRYRUN](https://redis.io/docs/latest/commands/acl-dryrun/) — simulating authorization without executing commands.
- [ACL CAT](https://redis.io/docs/latest/commands/acl-cat/) — listing ACL command categories.
- [ACL LOG](https://redis.io/docs/latest/commands/acl-log/) — denied authentication/authorization events.
- [Redis CONFIG](https://redis.io/docs/latest/commands/config/) — `CONFIG` command family.
- [CONFIG SET](https://redis.io/docs/latest/commands/config-set/), [CONFIG GET](https://redis.io/docs/latest/commands/config-get/), and [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/) — runtime configuration and persistence.
- [Redis MODULE](https://redis.io/docs/latest/commands/module/) and [MODULE LIST](https://redis.io/docs/latest/commands/module-list/) — module management.
- [Redis DEBUG](https://redis.io/docs/latest/commands/debug/) — debug command surface and security limits.
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) and [INFO](https://redis.io/docs/latest/commands/info/) — safer performance and status observation.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — protecting discovery/failover control planes.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — topology, slots, cluster bus, and failover.

**Final takeaway:** Never let a Redis account used for `GET`/`SET` in a learning platform become an account capable of editing `CONFIG`, loading `MODULE`s, invoking `DEBUG`, or altering ACLs/topology. A reliable security posture must be enforced **uniformly across all nodes, verified with safe negative tests, audited, and preserved across restarts, failovers, and deployments**. That is how you bound blast radius when code has bugs, credentials leak, or operational mistakes happen.
