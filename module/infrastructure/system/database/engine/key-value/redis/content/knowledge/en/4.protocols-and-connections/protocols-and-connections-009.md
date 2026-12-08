# Reading Command Specifications with `COMMAND` and Verifying Server Capabilities

## 1. The problem: documentation lists a command, but does the running server support it?

Redis is a key-value database with many command groups: String, Hash, Set, Sorted Set, Streams, TTL, transactions, administration, and module-added commands. When writing a Java application or deploying across different Redis environments, do not infer the capabilities of **the connected server** solely from the client library version or documentation for another Redis release.

For example, an application can run `GET` and `SET` on standard Redis, whereas `JSON.GET` is only available when the server provides the corresponding RedisJSON command. Another server might not yet support a newer syntax option, or the current user might lack permission to invoke a command even though the server recognizes it.

The **`COMMAND`** family is the *command introspection* mechanism provided by Redis directly over the Redis connection. It lets you query the server for the command list, command count, signatures, flags, key positions, and command documentation (depending on version).

After this lesson, learners will be able to:

- Use `COMMAND INFO`, `COMMAND COUNT`, `COMMAND LIST`, and `COMMAND DOCS` to inspect a server's command set.
- Read `arity`, `flags`, key metadata, and extended fields without mixing up Redis versions.
- Use `COMMAND GETKEYS` or `COMMAND GETKEYSANDFLAGS` to extract keys from a specific command invocation.
- Cross-check command availability against ACL permissions, deployment settings, modules, Redis Cluster, and application requirements.

## 2. Key `COMMAND` subcommands

| Syntax | Question answered | Notes |
| --- | --- | --- |
| `COMMAND` | How does the server describe all commands? | Returns a large metadata set; rarely suitable for repeated application calls. |
| `COMMAND COUNT` | How many commands does the server know? | Handy for a quick check; **count does not prove** a specific command is present. |
| `COMMAND INFO GET SET` | Does the server recognize `GET` and `SET`, and what are their properties? | Checks a known list of commands; unrecognized names typically return `nil`/`null` entries. |
| `COMMAND LIST` | Which command names exist, and how can they be filtered? | Available since Redis 7.0; supports filtering by pattern, ACL category, or module per supported syntax. |
| `COMMAND DOCS GET` | How does the server document using `GET`? | Available since Redis 7.0; provides documentation, arguments, and additional attributes. |
| `COMMAND GETKEYS <cmd> <args...>` | In a specific call, which arguments are Redis key names? | Must pass the **full invocation** of the command to inspect; does not execute it. |
| `COMMAND GETKEYSANDFLAGS <cmd> <args...>` | Which keys are accessed, and with what operation flags? | Available since Redis 7.0; more detailed than `GETKEYS`. |

Try on a connection to a test Redis using `redis-cli`:

```redis
PING
INFO server
COMMAND COUNT
COMMAND INFO GET SET MGET
COMMAND INFO JSON.GET
```

In the example, `INFO server` identifies the server/deployment version (if permitted); `COMMAND INFO` fetches metadata directly from that server. `JSON.GET` is just an example for checking an extension command: if unregistered, the lookup yields no valid metadata for that name.

You can inspect the command list or docs on servers supporting Redis 7.0 or newer:

```redis
COMMAND LIST
COMMAND LIST FILTERBY PATTERN "*get*"
COMMAND DOCS GET SET
```

Filtering by pattern shows which command names matching the pattern exist on the server; it does not tell you whether the application's connection has permission to execute them. On older servers, check support before calling `COMMAND LIST`/`COMMAND DOCS`, and rely on `COMMAND INFO` for compatibility.

## 3. How to read `COMMAND INFO` replies

Fetch metadata for three common commands:

```redis
COMMAND INFO GET MGET SET
```

Redis returns one metadata entry per requested name, in order. Depending on Redis version and RESP2/RESP3 reply protocol, how clients render arrays, maps, and nulls can differ. Core fields to understand include:

| Field | Meaning | How to use |
| --- | --- | --- |
| Command name | Name registered by the server, e.g., `get`. | Confirms whether the command is recognized. |
| `arity` | Argument count **including the command name**. Positive means exact count; negative means minimum element count equals absolute value. | Quickly spot fixed vs. variadic argument counts. |
| Command flags | Flag set like `readonly`, `write`, `admin`, `fast`, `blocking`, `movablekeys`... | Categorizes usage and notable traits; not a substitute for behavior docs. |
| `firstkey`, `lastkey`, `keystep` | Simple positional rule for identifying key arguments. | Assists routing and key parsing for structurally simple commands. |
| ACL categories | Permission groups like `@read`, `@write`, or command-specific categories. | Cross-checks ACL policies, though does not prove the user has permission. |
| Tips, key specifications | Extra descriptions and more flexible key-discovery rules in newer versions. | Prefer key specifications when systems must handle complex commands. |
| Subcommands | Metadata for subcommands, when provided by the server. | Inspect exact subcommands rather than just the root command. |

**`arity` examples:**

- `GET key` has `arity = 2`: one command name and one key name.
- `MGET key [key ...]` has `arity = -2`: at least two elements, consisting of the command name and at least one key.
- `SET key value [options...]` has `arity = -3`: at least command name, key, and value.

Thus `arity = -3` **does not** mean the command accepts exactly three arguments; it only specifies the minimum element count. Valid combinations of options such as `NX`, `XX`, `EX`, and `PX` must be verified against command documentation and server version.

With simple key rules, `firstkey = 1`, `lastkey = 1`, `keystep = 1` means the first argument after the command name is a key. For `MGET`, the key list spans from the first key argument through the end of the call. Position indexes in metadata start from **the arguments after the command name**, whereas `arity` **includes the command name**; this discrepancy is a common source of bugs when writing custom parsers.

For certain commands like `EVAL`, key positions and counts depend on argument values in the call. Simple positional fields may be 0 or insufficient to infer keys; do not treat that as proof the command touches no keys.

When a name does not exist, `COMMAND INFO <name>` typically returns an empty/null element at that name's position. Distinguish this result from **`NOPERM`** (the user is not allowed to run the inspection command) and **`ERR unknown command`** when directly invoking an unregistered command.

## 4. Identifying actual keys with `COMMAND GETKEYS`

For calls with multiple arguments, knowing which keys are accessed is vital in Redis Cluster, proxies, query observability tools, and access control.

```redis
COMMAND GETKEYS MGET profile:1 profile:2 profile:3
```

Expected key list:

```text
profile:1
profile:2
profile:3
```

For commands with dynamic key counts:

```redis
COMMAND GETKEYS EVAL "return 1" 1 session:{42}:data
```

The `1` after the Lua snippet is `EVAL`'s `numkeys`; therefore `session:{42}:data` is identified as a key. Redis only parses key positions from the call's structure—**it does not execute the Lua snippet or analyze keys constructed dynamically inside Lua**. For routing and key inspection to work properly, Lua code must pass keys explicitly via `KEYS`, honoring the `EVAL` contract.

On Redis 7.0 and newer, you can also inspect per-key flags:

```redis
COMMAND GETKEYSANDFLAGS MGET profile:1 profile:2
COMMAND GETKEYSANDFLAGS SET profile:1 "Lan"
```

The reply includes each key paired with flags describing access mode, such as read or update involvement. Exact flags can vary by command type and version. Do not assume every key appearing in a command is written or every key is only read.

Key points to remember:

1. Pass the exact structure and full arguments of the **command you want to inspect**; malformed or incomplete calls may return errors.
2. `GETKEYS`/`GETKEYSANDFLAGS` inspect keys without checking whether keys exist or executing the target command.
3. Keyless commands or commands unsuitable for this analysis may return empty results or errors; consult metadata and docs instead of guessing.
4. Key discovery does not replace ACL permission checks or testing command behavior.

## 5. Verifying against actual server version and capabilities

Separate **three independent questions**:

| Question | How to check | Valid conclusion |
| --- | --- | --- |
| Does the server **know this command**? | `COMMAND INFO <name>` or `COMMAND LIST`. | Confirms presence of the command name on that exact connection. |
| Does the server **support the syntax/feature** the app intends to use? | `COMMAND DOCS` if available, version from `INFO server`, release docs, and safe testing in an appropriate environment. | Confirms option compatibility, not merely the base command name. |
| Is the application account **authorized to run it**? | Review ACLs and test with the application identity in an appropriate environment. | Access may be restricted by command, command category, key pattern, and Pub/Sub channel. |

Notable differences across Redis generations:

| Feature group | Redis prior to 7.0 | Redis 7.0 and newer |
| --- | --- | --- |
| `COMMAND INFO`, `COMMAND COUNT`, `COMMAND GETKEYS` | Present on older versions, though metadata may have fewer fields. | Still present; richer metadata. |
| `COMMAND LIST` | Do not assume availability. | Can list/filter command names. |
| `COMMAND DOCS` | Do not assume availability. | Can query command docs from the server. |
| `COMMAND GETKEYSANDFLAGS` | Do not assume availability. | Can parse keys along with access flags. |
| Key specifications and extended metadata | Do not depend on newer formats. | Adds improved key-discovery descriptions. |

Version is only a **clue**: vendor-compatible Redis engines, loaded modules, server configuration, and managed-service policies can all alter the effective command set. Never mistake the version number of `redis-cli` or a Java library for the server version.

Recommended workflow when connecting to a new system:

1. **Identify server and connection context:** `PING`, `INFO server` (if allowed), deployment details independent of the client; if using Redis Cluster, inspect cluster state appropriately.
2. **Verify exact required commands:** query `COMMAND INFO` with the required command list, including module-prefixed commands like `JSON.GET`.
3. **Verify intended syntax:** read `COMMAND DOCS` where supported, or cross-check docs for that exact version; do not infer newer options solely from the root command's presence.
4. **Verify execution capability:** check ACL permissions of the application account, service restrictions, and Cluster-mode constraints.
5. **Choose application behavior:** enable features when criteria are met, configure a controlled fallback, or fail startup clearly if the capability is mandatory.

Example with module commands:

```redis
COMMAND INFO GET SET MGET JSON.GET
```

If `GET`, `SET`, and `MGET` return metadata while `JSON.GET` does not, the application can still perform standard String operations; features relying on RedisJSON should be cleanly disabled or fail startup if required. **Do not** silently swap `JSON.GET` for `GET`: they operate on different data representations.

When permitted, `MODULE LIST` also reveals loaded modules. Still, the module list does not replace `COMMAND INFO`: the command names themselves are what the application actually invokes.

## 6. Separating command support, ACLs, and Redis Cluster constraints

### ACL: metadata present does not guarantee execution permission

`COMMAND INFO GET` may return `GET` metadata, yet the application account can still be blocked when calling `GET private:key` due to missing command permission or restricted key patterns.

```redis
ACL WHOAMI
```

When permitted by administrators and supported by the server, consider `ACL DRYRUN` to test policies for a specific user and invocation without running the target command:

```redis
ACL DRYRUN app_reader GET profile:1
```

`ACL DRYRUN` arrived in Redis 7.0; invoking it also requires permission on the current account. In applications, verify with the **exact identity, key names, and environment**. Receiving `NOPERM` during metadata lookup is not sufficient to conclude a Redis command does not exist.

### Cluster: command available does not make multi-key calls valid

Redis Cluster distributes keys across hash slots. `MGET` may be supported, yet an `MGET` targeting keys in different slots can be rejected with `CROSSSLOT`.

```redis
MGET customer:{42}:name customer:{42}:email
```

Both keys share the `{42}` hash tag, placing them in the same hash slot and making them suited to multi-key Cluster operations. Conversely, two arbitrary keys without matching slots cannot share a single multi-key call. That is a deployment constraint, **not** proof that `MGET` is missing.

To inspect cluster characteristics, consult `CLUSTER INFO` or provider-exposed connection details if your account has permission. Consider key routing, cluster health, and commands restricted in cluster mode.

### Protocol and client-library compatibility

Redis can return metadata in different response structures depending on server generation and RESP2/RESP3 selection. If writing your own parser for `COMMAND INFO` replies, handle `nil`, arrays/maps, and optional fields; avoid assuming fixed Redis 7.x field counts. With Java clients, prefer APIs and metadata decoders compatible with your target server, and verify across every deployment configuration.

## 7. Practice: checking capabilities before enabling a feature

**Scenario:** a Java service uses `GET`, `SET`, and `MGET` for cache reads/writes and has an optional feature querying JSON documents via `JSON.GET`. The service runs in multiple environments, some lacking the JSON module.

**Step 1 — Query the actual server in use**

```redis
INFO server
COMMAND INFO GET SET MGET JSON.GET
```

Record for each command: **metadata present / metadata absent / unable to verify due to permission or connection error**. Do not collapse all three states into a single `false`.

**Step 2 — Carefully verify intended behavior**

```redis
COMMAND DOCS GET SET MGET
COMMAND GETKEYS MGET cache:{customer42}:name cache:{customer42}:tier
```

Run `COMMAND DOCS` only when the server supports it. Cross-check the `SET` options actually used by the project, such as TTL options `EX`/`PX`, against the server version. A command named `SET` existing does not guarantee all newer options are present.

**Step 3 — Make an application decision**

| Check result | Appropriate action |
| --- | --- |
| Missing a mandatory cache command | Fail startup of that dependency or report a configuration error naming the missing command. |
| All cache commands present, no `JSON.GET` | Keep caching enabled; disable the JSON feature or use a separately designed and tested storage fallback. |
| `JSON.GET` present yet account is blocked | Fix ACL configuration to the exact required scope; do not grant broad permissions arbitrarily. |
| Command exists yet multi-key calls hit `CROSSSLOT` | Redesign key grouping/hash tags or split operations by slot. |
| Commands/metadata differ between staging and production | Document actual environments, lock down a compatibility matrix, and add tests before release. |

**Step 4 — Track capabilities with reproducible records**

Record in a technical report: target address/environment name (omit auth secrets), retrieved Redis version, queried command list, metadata status, ACL verification method, and conclusions on enabled features. When upgrading Redis or switching providers, rerun the verification because command sets and permissions can change.

## 8. Common errors and how to handle them

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| Unrecognized subcommand `DOCS` error when running `COMMAND DOCS` | Server is older than the release adding `DOCS`, or service restricts that subcommand. | Try `COMMAND INFO` and check the actual server version. |
| `nil` element inside `COMMAND INFO JSON.GET` | Command is unregistered on the server, usually due to missing module/capability. | Verify target server, module configuration, and application requirements. |
| `NOPERM` when calling `COMMAND` or app commands | ACL policy blocks the current operation. | Review account, command categories, and key patterns via proper admin procedures. |
| Negative `arity` misread as exact argument count | Confusing negative sign with fixed count. | Treat absolute value as minimum element count, including command name. |
| `GETKEYS` returns an error | Missing arguments, invalid structure, or command cannot be parsed as invoked. | Check syntax of the full invocation and command metadata. |
| `MGET` exists yet execution returns `CROSSSLOT` | Keys are in different hash slots in Redis Cluster. | Review key naming, hash tags, and multi-key access strategy. |
| Client parser fails on a different server version | Hardcoding field counts or types in `COMMAND INFO` replies. | Support varying metadata versions, RESP2/RESP3, and optional fields. |

## 9. Knowledge self-check

1. Why is `COMMAND COUNT` insufficient to conclude a server has `JSON.GET`?
2. With `arity = -3`, what is the minimum number of elements a command needs, and does it include the command name?
3. When should you use `COMMAND GETKEYS` instead of inferring keys from `firstkey`/`lastkey`/`keystep`?
4. If `COMMAND INFO GET` succeeds yet `GET secret:key` returns `NOPERM`, which layer must you inspect?
5. Why can a registered command still fail to execute in Redis Cluster?

**Lesson conclusion:** `COMMAND` reveals the *command contract advertised by a Redis server*. To confirm an application can use a feature, combine that metadata with the running version's syntax, the application account's ACLs, modules/configuration, and deployment constraints such as Redis Cluster. This verification workflow is especially valuable when developing Java services meant to run across multiple Redis environments.
