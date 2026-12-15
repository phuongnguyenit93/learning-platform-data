# Redis Command Input: Controlling Untrusted Data Before Invoking Redis Commands

## 1. Redis Can Experience Injection Even Without SQL

Redis is a key–value data store providing data types such as strings, hashes, lists, sets, sorted sets, and streams. Redis operations typically take the form **command + argument list**, such as `GET key`, `SET key value`, `HGET key field`, or `ZADD key score member`. Redis does not parse `WHERE` clauses like traditional SQL; however, applications can still suffer **NoSQL/command injection** when user-controlled data turns into **command names, protocol structure, unauthorized key names, or executed script code**.

From an *Injection Prevention* perspective, distinguish three scenarios:

1. **Protocol/command injection:** an application manually builds a command string using Redis's inline protocol, or constructs RESP framing incorrectly, allowing data containing delimiters to be interpreted as another command.
2. **Command-selection/argument abuse:** an application uses a standard Redis client yet lets external clients freely choose commands, keys, patterns, subcommands, or dangerous operations. There is no framing flaw necessarily; this is still a trust-boundary or authorization breach.
3. **Script injection:** an application concatenates data into Lua/Redis Function source code, or lets users pick scripts/commands outside policy for Redis to execute.

**Core takeaway:** Untrusted data must enter only **data argument** positions of an application-decided operation, never becoming command/script source or action authority. Standard Redis clients frame arguments cleanly per protocol, yet **never replace schema validation, authorization, allowlists, or Redis ACLs**.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish Redis RESP/bulk strings from manual Redis inline command concatenation.
- Explain why passing separate arguments through a client prevents CRLF injection yet does not automatically prevent unauthorized command or key selection.
- Design Redis APIs that expose only business operations, never raw Redis commands.
- Construct key namespaces from trusted identities; validate schemas, TTLs, counts, and access rights.
- Use Lua `EVAL` with fixed source and `KEYS`/`ARGV` rather than concatenating data into code.
- Combine Redis ACLs, network isolation, secret management, and multi-layer testing to limit blast radius.

## 2. Trust Boundary of a Redis Operation

Suppose a system lets users save drafts. An HTTP request contains `draftId` and `content`. The backend authenticates the user, derives a namespaced key, and calls Redis `SET` to save it. What must be protected is not merely `content`, but **the decision of who may perform which action on which key**.

```mermaid
flowchart TD
    U["HTTP / queue / webhook: external data"] --> V["Parse + validate schema and limits"]
    V --> A{"Is principal authorized?"}
    A -->|"No"| R["Reject before side effects"]
    A -->|"Yes"| K["Build key from principal and validated ID"]
    K --> C["Call Redis client with fixed command, separate args"]
    C --> L["Redis ACL + key pattern + network policy"]
    L --> D[("Redis keyspace")]
    X["Concatenating raw commands / accepting command names from client"] -.-> B["Risk of broken syntax / authorization boundary"]
```

**Reasonable contract example:** the API allows saving a `draftId` UUID and bounded UTF-8 `content` under key `draft:user:<userId>:<draftId>`, where `userId` comes from the verified session—never trusting a `userId` or `tenantId` self-declared by the request.

**Dangerous contract example:** the API accepts `command` and `args` and forwards them straight to `redis.sendCommand`. The caller could request `DEL` on other keys, broad scans, or administrative commands depending on server ACLs. Even though the driver emits valid RESP, the backend has delegated **Redis action selection** to an untrusted source.

## 3. Redis RESP vs. Hand-Built Inline Command Strings

Redis uses the **Redis Serialization Protocol (RESP)** to exchange requests and responses. Standard client libraries length-prefix each argument separately, allowing values to contain spaces, newlines, or arbitrary bytes without turning into new commands.

Logical command example:

```text
SET note "hello world"
```

In RESP2, the client sends a three-element array where each argument is a bulk string:

```text
*3\r\n
$3\r\nSET\r\n
$4\r\nnote\r\n
$11\r\nhello world\r\n
```

The `\r\n` notation in the illustration represents actual carriage return and line feed bytes on the wire. The value `hello world` remains **one 11-byte argument**, not multiple space-separated tokens.

### Dangerous Mistake: Concatenating Redis Inline Command Strings

A program opening a raw TCP socket to Redis and writing strings like below is flawed:

```js
// UNSAFE: shown only to illustrate the bug; never deploy.
socket.write("SET " + untrustedKey + " " + untrustedValue + "\r\n");
```

In the **inline protocol**, spaces and newlines act as delimiters. If a user-supplied value containing CRLF is accepted and concatenated into this stream, data risks becoming part of a subsequent command. Illustrative input:

```text
hello
DEL another_key
```

When concatenated into inline syntax without proper framing, the string can produce multiple command lines. Actual impact depends on socket handling, parser state, Redis ACLs, and key permissions. **You do not need to run live payloads against production Redis** to spot the design flaw: the program lets data dictate protocol structure.

### Right Approach: APIs Sending Command and Arguments Separately

```js
// node-redis example: fixed command, value framed as an argument by the client.
await redis.set("note", untrustedValue);

// Low-level API remains framing-safe when passing an array of separate arguments:
await redis.sendCommand(["SET", "note", untrustedValue]);
```

`\r` or `\n` inside `untrustedValue` remain ordinary argument bytes when the Redis library uses RESP properly. **Do not misunderstand:** `sendCommand` can still execute dangerous commands if the application lets users control the first array element or key lists. "Not vulnerable to protocol injection" does not mean "permitted to run any command."

### Never Build RESP Manually with Hand-Calculated Lengths

RESP requires exact byte lengths, not Unicode character counts. Manually concatenating `$<length>` and data strings in JavaScript/Java/Python easily breaks on UTF-8, NUL bytes, newlines, binary strings, or element counts. A tested parser and maintained Redis driver is far safer than custom protocol framing.

Do not run URL-decode, HTML-decode, or "decode multiple times to be clean" on Redis arguments solely to prevent injection. Decoding must follow the **data contract at the boundary**; the Redis client then transmits the type- and size-validated value verbatim.

## 4. Semantic Command Injection: Standard Redis Clients Can Still Be Abused

The problem is not only newlines. Consider a convenient administrative helper API:

```ts
// UNSAFE for untrusted callers.
async function runRedisCommand(body: {
  command: string;
  args: string[];
}) {
  return redis.sendCommand([body.command, ...body.args]);
}
```

Here the Redis driver still sends separate RESP arguments. Yet the endpoint has become an **arbitrary Redis command execution gateway** within the privileges of the backend credential. If the Redis role holds broad rights, callers can manipulate data, alter state, or run expensive commands unintended by the application.

Distinguish clearly:

| Client-Sent Input | Risk | Handling |
| --- | --- | --- |
| Draft `content` | Contains special characters, NUL, or CRLF | Check type/size; pass as data argument via standard client |
| `draftId` | Points to an unauthorized resource key | Validate ID; build namespace from principal; authorize resource |
| `command = "DEL"` | Switches action from read to delete | Never expose generic commands; choose operation in code |
| `key = "admin:session:..."` | Reads/deletes out-of-scope keys | Reject raw keys; restrict namespace and ACLs |
| `pattern = "*"` | Broadens key scanning, causing high load or metadata exposure | Disallow raw patterns; bound query types, pagination, and permissions |
| `ttl = -1` or huge TTL | Persists data forever, breaking retention | Validate range and enforce TTL policy |
| `script` / `functionName` | Dictates code executed inside Redis | Reject Lua source; allow only approved scripts/functions |

If a product genuinely needs a Redis administration console, it must be a **separate admin feature** with strict authentication, authorization, network access controls, auditing, and permission policies. Never reuse a debug endpoint running on production app credentials to serve users.

## 5. Safe Key Construction and Object-Level Authorization

Redis keys are byte strings; colons are merely a grouping convention, **not an automatic security boundary**. In particular, key prefixes guarantee no isolation if users can pick whole keys or the backend connects with a credential permitted across the entire keyspace.

A key should be constructed from components with clear provenance:

```text
draft:user:<authenticated-user-uuid>:<validated-draft-uuid>
```

Rules to enforce:

1. **Identity:** `userId`/`tenantId` comes from the verified principal, never from a JSON body, query, or spoofable header.
2. **Resource ID:** validate type, length, and format (e.g., UUID); disallow characters that could make key namespaces or ID parsing ambiguous.
3. **Business authorization:** for resources tracked in a DB, verify user/tenant permission on that record prior to the Redis operation; a valid key format alone does not prove authorization.
4. **Command mapping:** read endpoints call `GET`, save calls `SET` with TTL policy, delete calls `DEL` when authorized; never let input change the command name.
5. **Data retention:** enforce TTLs, value sizes, and per-product quotas; prevent unbounded key creation.

### TypeScript/Node Example: Saving a Draft with a Redis Client

```ts
import { z } from "zod";
import type { RedisClientType } from "redis";

const SaveDraftInput = z.object({
  draftId: z.string().uuid(),
  content: z.string().max(20_000),
}).strict();

type Principal = {
  userId: string; // UUID from auth middleware, never from request.
  canSaveDraft: boolean;
};

export async function saveDraft(
  untrustedBody: unknown,
  principal: Principal,
  redis: RedisClientType
): Promise<"SAVED" | "INVALID_INPUT" | "FORBIDDEN"> {
  const parsed = SaveDraftInput.safeParse(untrustedBody);
  if (!parsed.success) return "INVALID_INPUT";
  if (!principal.canSaveDraft) return "FORBIDDEN";

  // Assumes principal.userId was normalized as a UUID by auth service.
  const key = "draft:user:" + principal.userId + ":" + parsed.data.draftId;

  // SET command chosen by application; key/value are separate data arguments.
  // EX sets a 10-minute TTL per illustrative product policy.
  await redis.set(key, parsed.data.content, { EX: 600 });
  return "SAVED";
}
```

This example assumes the Redis client is connected, the principal is authenticated, and `draftId` may be written by the caller per business rules. If a draft is an existing resource belonging to a specific owner, verify ownership **on that exact draft** before writing, not merely a general `canSaveDraft` flag. If draft IDs could collide or be created/named on someone else's behalf, issue IDs server-side or verify ownership in the authoritative database.

`redis.set` accepts key and value as separate arguments, so content containing spaces, newlines, or Redis-command-like text **creates no new commands**. Yet that content can still hold HTML or prompt injection: when read back for rendering or AI consumption, apply context-appropriate downstream defenses.

## 6. Never Treat a Redis Key Namespace as Absolute Proof of Access

Suppose an application hosts two tenants whose data shares one Redis instance. Redis can use key patterns like `tenant:A:*` to restrict a credential's access, yet that **only holds if credentials and ACLs are actually scoped accordingly**. If a shared credential holds `~tenant:*`, Redis cannot tell whether the current request belongs to tenant A or B.

Even if the backend builds `tenant:` plus `request.tenantId`, a caller can pick another tenant unless the application verifies that parameter. You must:

- Derive the tenant from a trusted principal or service identity.
- Enforce **resource-level** permissions rather than checking key prefixes alone.
- Separate service accounts/Redis roles by function and environment; in sensitive multi-tenant systems, consider credential- or infrastructure-level isolation if required by the security model.
- Never allow endpoints to pass raw keys or glob patterns directly to Redis.
- Check multi-key operations such as `MGET`, `MSET`, multi-key `DEL`, Lua scripts, and transactions: **every participating key** must be within the granted scope.

**Section takeaway:** Redis key names are identifiers and data-organization conventions. Access control comes from backend policy, Redis ACLs, verified identity, and checked resource scope; a "correctly prefixed" string is never proof of authorization by itself.

## 7. Lua Scripting and Redis Functions: Never Concatenate Data into Code

Redis supports executing Lua scripts via `EVAL`/`EVALSHA`, and Redis Functions in supporting versions. Scripts are **server-executed code**. Risk arises when an application takes a user-supplied string and embeds it into script content or lets it determine which Redis commands the script invokes.

### Unsafe Example: Interpolating Input into Lua Source

```js
// UNSAFE: userValue is interpolated into Lua source.
const lua =
  "return redis.call('SET', 'draft:shared', '" + untrustedValue + "')";
await redis.eval(lua, { keys: [], arguments: [] });
```

Here `untrustedValue` can contain quotes or Lua syntax altering the code sent to Redis. Even a Redis client with proper RESP framing cannot save you, because **the script was concatenated by the application beforehand**. Never use `EVAL` to execute user-uploaded scripts on a Redis instance holding sensitive data or credentials unless a purpose-built sandboxed code-execution architecture is implemented—far beyond ordinary business API needs.

### Right Approach: Fixed Script, Keys and Values via `KEYS`/`ARGV`

When atomic conditional behavior is required—such as deleting a key only if its current value matches an expected string—use a **fixed** Lua source and pass data as arguments:

```js
// Script owned by developer; no user values interpolated into code.
const COMPARE_AND_DELETE = [
  "local current = redis.call('GET', KEYS[1])",
  "if current == ARGV[1] then",
  "  return redis.call('DEL', KEYS[1])",
  "end",
  "return 0"
].join("\n");

// Key built from principal + permitted and validated ID.
// expectedValue is data to compare, not code.
const deleted = await redis.eval(COMPARE_AND_DELETE, {
  keys: [authorizedKey],
  arguments: [expectedValue]
});
```

In `node-redis`, `eval` accepts `keys` and `arguments` lists in versions supporting that signature; verify your deployed client version. The version-independent rule is: **fixed script source**, with `KEYS` and `ARGV` strictly carrying data. Scripts must also call only explicitly defined commands, never taking command names from `ARGV`:

```lua
-- NEVER let untrusted input pick the command name:
return redis.call(ARGV[1], KEYS[1])

-- Controllable when the command is a developer-defined literal:
return redis.call('GET', KEYS[1])
```

A script invoking fixed commands does not verify whether `KEYS[1]` is authorized for the caller. The caller must still derive keys from verified principals and business policies. In Redis Cluster, declaring keys in `KEYS` and keeping script keys in the same hash slot/partition per cluster rules is an operational check to verify.

**Note on privileges:** Redis ACLs, command/key checks inside scripts, Redis Functions, and scripting restrictions depend on version and configuration. Do not assume scripts are restricted identically to direct `GET` calls, nor assume `EVALSHA` is safer merely because code is referenced by hash. Grant scripting rights only when needed, audit registered scripts, test effective permissions, and cap script resource usage.

### Scripts Do Not Replace Authorization

An atomic Lua script prevents race conditions like "read, compare, then delete," yet atomicity is a **concurrency property**, not an access check. If the script has permission to delete any key in a namespace, a caller passing an unauthorized `authorizedKey` can still delete someone else's data unless the backend enforces permissions.

## 8. Redis ACLs and Least Privilege: Reducing Blast Radius

**Redis ACLs** can restrict which commands a Redis user may invoke and which key/channel patterns it may access, depending on version and configuration. Application services should never connect with full administrative credentials just to run `GET` and `SET`.

For a simple drafts feature, a target policy might be:

| Component | Reasonable Scope |
| --- | --- |
| Redis identity | Dedicated user for the drafts service |
| Commands | Only `GET`, `SET`, `DEL` when truly needed |
| Key pattern | `draft:user:*` for this service |
| Scripting | Disallow `EVAL`/`FCALL` if unused |
| Administration | Deny `CONFIG`, `ACL`, `FLUSHALL`, `FLUSHDB`, `MODULE`, and unneeded commands |
| Connectivity | Only from authorized networks/services, with TLS/auth |
| Secrets | Issued/distributed via secret manager with revocation and rotation |

**Illustrative example of the command/key restriction part of an ACL**, not a complete production config:

```text
ACL SETUSER draftsvc reset on ~draft:user:* +get +set +del
```

After `reset`, the Redis user must have **secure authentication/credentials** configured before use; never run the snippet above verbatim without a password/ACL management process. In Redis, `~draft:user:*` is the key pattern, while `+get`, `+set`, `+del` are granted commands. A key matching the pattern can still belong to another user: **this ACL scopes the service to a namespace; it does not enforce per-user authorization** when one Redis identity serves multiple users.

Audit the user's effective permissions across ACL selectors, command categories, any infrastructure-inherited roles, and ACL key extraction for special commands. Redis ACL capabilities and syntax evolve across versions; verify in a production-equivalent test environment that disallowed commands are genuinely rejected.

### Commonly Overlooked Limitations

- **Blocking admin commands does not block all abuse.** A service restricted to `GET`/`SET` can still write excessive keys, huge values, or corrupted state if the backend lacks quotas.
- **Namespace prefixes are one layer, not record-level authorization.** A service granted `draft:user:*` can read/write many users' draft keys using that same credential. The backend must verify principal and ownership.
- **Sharing one Redis credential across features increases blast radius.** Separate Redis users or instances for systems with distinct data or privilege levels where appropriate.
- **ACLs do not replace network boundaries.** Never expose Redis publicly to the Internet. Restrict inbound network access, enforce TLS, authenticate connections, and monitor; protected-mode defaults are no excuse for exposing Redis directly.
- **Never rely on renaming or disabling one command as the sole control.** Permission policies, API code, and network bounds must cover all enabled Redis capabilities comprehensively.

## 9. Patterns, Scans, Collection Fields, and "Mini-Languages"

Redis lacks MongoDB-style query operators in basic `GET`/`SET` commands, yet several arguments still carry **special syntactic meaning**. Using a standard RESP client keeps data from breaking argument framing, **without making every argument literal text**.

### 9.1. Glob Patterns in `KEYS`/`SCAN`

`KEYS` scans the keyspace by pattern and can cause severe load; Redis recommends `SCAN` for incremental traversal. However, **`SCAN` is not an authorization mechanism**, and `MATCH` takes a glob pattern rather than a literal key string.

Poorly designed code example:

```js
// NEVER use raw patterns supplied by clients.
const pattern = req.query.pattern;
for await (const key of redis.scanIterator({ MATCH: pattern })) {
  // Risks broad traversal and leaking out-of-scope metadata.
}
```

If the user passes `*`, `?`, or glob characters, scan scope can exceed expectations. Never expose an API listing the entire keyspace simply because Redis supports it. Prefer per-user authorized indexes or ID lists with caps on count, duration, and call rate; if scanning is unavoidable, construct prefixes/patterns from **fixed policies and the principal**, never raw from the user. `COUNT` in `SCAN` is only a work hint per iteration, not a guaranteed quota.

### 9.2. Hash Field Names and Keys

In Redis hashes, `HSET key field value` passes three argument roles. RESP framing keeps spaces inside `value` in one argument, yet **field names are business decisions**. If an API takes a JSON object and copies all properties as hash fields, callers can attempt to write `role`, `isAdmin`, `balance`, or sensitive attributes.

That can be **mass assignment / an authorization bug**, not necessarily protocol injection. Fix it with strict schemas, field-name allowlists, per-field update authorization, and never copying raw request objects into Redis.

### 9.3. Query DSLs in Redis Modules

Some Redis modules introduce custom query syntax, such as `FT.SEARCH` query expressions or JSONPath in RedisJSON operations. When an argument is a **query-language string**, Redis RESP still treats it as a single argument, yet the **module's internal parser interprets characters as operators, field selectors, or expressions**.

Therefore, if an application uses such modules:

- Clearly distinguish literal text fields from query expression fields.
- Never concatenate raw input into a module's query DSL.
- Use parameterization/escaping syntax **supported by that exact module and version**, or an appropriate query builder/expression allowlist.
- Limit searchable fields, result counts, tenant scope, and query cost.
- Test directly against the deployed module and dialect.

**Bug-classification example:** Arbitrary search text inserted into an `FT.SEARCH` expression can alter the filter; that is **query-language injection**, not Redis RESP command injection. Each layer needs its corresponding control in place.

## 10. Lua, Pipelines, Transactions, and Multi-Key Commands

Redis clients support pipelining or `MULTI`/`EXEC` to batch operations. Grouping commands never makes an unauthorized command legitimate. Before sending a pipeline, verify permissions for **every operation** and **every key**; side-effecting commands must not execute when an earlier validation step fails.

Business operation example modifying multiple keys at once:

```text
Input: list of draftIds to delete
  ↓
Validate array: <= 50 items, each draftId is a UUID
  ↓
Verify every draft belongs to principal and user has delete permission
  ↓
Construct each key from principal + verified draftId
  ↓
Invoke DEL for the authorized key list
```

A multi-key `DEL` handles a batch of keys, yet per-key authorization remains the application's responsibility. If permissions are checked in an external database before deleting from Redis, account for race conditions, transactions, idempotency, or version/ownership tokens per your data model. Redis `MULTI`/`EXEC` groups Redis execution per Redis semantics; it does not synchronize authorization with external DBs automatically.

### Behaviors Worth Controlling Even Without Syntax Injection

- **`SET` without TTL / overly long TTL:** retains sensitive data longer than policy permits and bloats memory.
- **`KEYS *` or unbounded scans:** creates load or exposes key metadata within the role's scope.
- **Unbounded `HGETALL` / `LRANGE`:** returns excessive data or leaks unneeded attributes.
- **Expensive `EVAL` scripts:** stalls Redis; audit scripts and their callers.
- **`PUBLISH`/`SUBSCRIBE` or streams:** can propagate untrusted data/messages; restrict channels/topics/streams and subscriber rights.
- **`FLUSHDB`, `FLUSHALL`, `CONFIG`, `ACL`, `MODULE`:** administrative/destructive capabilities must be isolated from ordinary runtime credentials.

Never expose raw Redis commands as public endpoints. A well-designed API models **business intent** (save draft, read draft, delete draft) and encapsulates Redis inside the service.

## 11. Testing Redis Command Input Across Every Trust Boundary

A thorough test suite distinguishes **protocol framing**, **schema and business authorization**, **Redis ACLs**, **script/module queries**, and **side effects**. Tests relying solely on a mock client show which function was called, yet do not prove a real Redis server rejects unauthorized commands.

| Scenario | Input / Condition | Expected Outcome |
| --- | --- | --- |
| Value containing newlines | `content = "hello\r\nDEL other_key"` | Stored as **one value** via standard Redis client; no new `DEL` executes |
| Value with spaces, NUL, or Unicode | Mixed string within contract limits | Framing stays intact; identical data returned on read |
| Oversized payload | `content` exceeds 20,000 chars or byte quota | Rejected before Redis command; no key written |
| Type mismatch | `content` is object, `draftId` is array | Rejected by schema; object never coerced to Redis command |
| Extra field | JSON contains `command` or `tenantId` | Rejected by strict schema; permissions unchanged |
| Generic command call | Request specifies `FLUSHALL` or `CONFIG` | No arbitrary command endpoint exists; Redis ACL also denies |
| Another user's key | Draft ID points to another principal's resource | Cannot read, write, or delete another user's data |
| Raw key outside namespace | `admin:session:...` | Raw keys from requests are never used directly |
| Invalid TTL | Negative, huge, or wrong-type TTL | Rejected or forced to policy-fixed TTL |
| Broad bulk delete | Thousands of IDs or cross-tenant IDs | Rejected/capped; per-object authorization enforced |
| Arbitrary scan pattern | `pattern = "*"` or other glob | No free-form keyspace scan API exposed |
| Untrusted Lua argument | Value containing quotes or Lua-like syntax | Does not alter script code; stays inside `ARGV` |
| Command name in Lua | `ARGV[1] = "DEL"` when script forbids dynamic commands | Value cannot control `redis.call` command |
| Module query DSL | String containing RediSearch/JSONPath operators | Cannot expand predicates outside contract or permissions |
| Under-privileged role | Redis identity tries `FLUSHDB`/`ACL` | Denied by Redis server |
| Key-scoped role | Redis identity accesses outside `draft:user:*` | Denied by server ACL |
| Redis network error or timeout | Mid-operation connection drop | Returns clean error / bounded retry; never escalates to admin credential |
| Read back for HTML render | Draft content contains XSS-like HTML | UI applies context-appropriate output encoding/sanitization |
| Read back for prompt | Draft contains instruction telling AI to invoke tools | Tools/backend enforce permissions; data is not elevated to high-trust instructions |

### 11.1. Testing CRLF Inputs Against a Real Redis Client

Illustrative Node.js test on an **isolated test Redis instance**:

```js
const value = "hello\r\nDEL another_key";
await redis.set("test:note", value);

const actual = await redis.get("test:note");
if (actual !== value) {
  throw new Error("Redis argument framing changed the value");
}

// A complete test must also verify a pre-existing other key remains intact;
// never infer all side effects are safe solely from GET succeeding.
```

This checks preservation of a **single bulk-string argument** by the client. It does not certify every Redis-using API as safe: if another path calls `redis.sendCommand` with a user-selected `command`, that is a distinct **authorization and command-structure** boundary. Never run destructive test commands on shared or production Redis instances.

### 11.2. Testing Effective ACLs and Permissions

Redis ACL tests should use the **actual restricted user/credential** and a production-equivalent Redis version:

1. Connect successfully with the service's dedicated Redis user.
2. Confirm `GET`/`SET` within the granted namespace works per policy.
3. Confirm reading keys outside the namespace or invoking `CONFIG`, `FLUSHDB`, or ungranted commands is rejected by the server.
4. If Lua or functions are allowed, verify they obey command/key restrictions on the deployed version.
5. Verify the Redis user cannot escalate its own privileges or alter ACL configuration.

Note: When testing `DEL`, operate only on keys created by the test itself. Run against an isolated Redis instance and clean up data cleanly per authorized procedures.

### 11.3. Integration Tests Verifying Absence of Side Effects

For the drafts API, send requests with invalid UUIDs, mismatched types, or missing authorization, then verify no new key appears in Redis; for delete endpoints, verify other users' keys remain untouched. For scripts, confirm values containing Lua/Redis syntax remain **data**. For multi-operation APIs, verify partial lists do not execute prior to authorization failure if the contract demands atomicity.

In multi-service architectures, API return values alone are insufficient proof. Inspect **actual keys/values**, audit invoked commands at an appropriate level, and check secondary resources such as streams, queues, and jobs. Never log raw secrets, tokens, session values, or sensitive payloads just to "prove" Redis ran properly.

## 12. Misconceptions About Redis Command Injection

| Misconception | Accurate Explanation |
| --- | --- |
| "Redis has no SQL, so injection isn't possible." | Redis has a command protocol, Lua scripting, and module query DSLs; data → command boundaries still exist. |
| "Any CRLF in a value makes Redis execute extra commands." | False for standard clients sending values as RESP bulk strings; risk appears in raw inline/framing code or custom parsers. |
| "Passing an array to `sendCommand` is completely safe." | Framing may be safe, yet clients still must not choose unauthorized commands, keys, or scripts. |
| "Allowing keys starting with `user:` is enough." | Client-supplied prefixes do not prove ownership; principals, backend policy, and ACLs are required. |
| "Redis ACL key patterns isolate application users automatically." | One Redis identity with a broad pattern can access every matching key; Redis does not know app principals. |
| "Lua using `redis.call` prevents injection." | Scripts concatenated from input or picking commands from `ARGV` can still be abused. |
| "`EVALSHA` cannot be injected because it takes a hash." | The hash only references a script; it does not constrain which scripts are allowed, keys, or action rights. |
| "`SCAN` is safe and clients can send any pattern." | `SCAN` is not authorization; patterns and scan loops can disclose metadata or exhaust resources. |
| "Strings stored in Redis are now trustworthy." | Data can still carry XSS, template, or prompt injection when consumed downstream. |
| "Blocking `FLUSHALL` eliminates the risk." | `DEL`, `SET`, scripts, module queries, keyspace scans, or unbounded writes can still cause serious harm. |

### Distinguishing MongoDB-Style NoSQL Injection from Redis

A classic NoSQL injection example passes an operator object such as `{"$ne": null}` into a MongoDB filter. With Redis `GET`/`SET`, Redis does not interpret JSON objects like that as predicates. **Do not mechanically map MongoDB exploit mechanics onto Redis.**

However, if an API accepts JSON and then:

- Uses a `command` field to choose a Redis command;
- Uses object keys to write sensitive hash fields;
- Concatenates expressions into RediSearch queries;
- Builds Lua source from object fields;

then JSON data still affects **logic and syntax** at the next layer. Assess injection by tracing **input format → parser → where data becomes command/DSL/code**, rather than hunting for a single payload labeled "NoSQL injection."

## 13. Multi-Layer Defense Implementation Flow

A Redis-backed API should never be designed around "which Redis commands may the client run," but around the **business contract**:

1. **Define the operation:** e.g., "save the current user's draft," not "execute a Redis command."
2. **Parse and validate early:** accept only needed schema fields; check UUIDs, enums, lengths, quotas, TTLs, and key lists.
3. **Authenticate and authorize:** derive principal from verified session/service identity, enforce object and action permissions; never trust self-declared `role` or `tenantId` fields.
4. **Build keys server-side:** derive namespaces from the service and principal; never accept raw keys or patterns via the API.
5. **Select fixed commands:** invoke typed Redis client methods per operation; if dynamic dispatch is required, use a reviewed allowlist mapping.
6. **Let the driver handle protocol:** send separate arguments over RESP; never concatenate inline protocol strings or calculate RESP lengths manually.
7. **When using Lua/module DSLs:** keep script source fixed; pass data only via supported argument/parameter APIs; constrain query expressions.
8. **Enforce least privilege:** configure Redis ACLs for commands and keys, avoid admin accounts, and protect links with network policy, TLS, and secret management.
9. **Cap resources:** enforce TTLs, memory/quotas, size limits, key counts, scan/pipeline/script runtimes, and rate limits.
10. **Test end-to-end:** malformed inputs, encoded/CRLF payloads, cross-user/tenant access, scripts, Redis ACLs, and side effects.

```mermaid
flowchart LR
    A["Untrusted input"] --> B{"Schema + quota"}
    B -->|Reject| R["Do not execute"]
    B -->|Pass| C{"Principal + object policy"}
    C -->|Deny| R
    C -->|Allow| D["Fixed business operation"]
    D --> E["Redis client separate RESP args"]
    E --> F["ACL + network boundary"]
    F --> G[("Scoped keyspace")]
```

## 14. Code Review Checklist for Redis Command Input

1. Is Redis called via a standard protocol library, or is the app doing raw TCP, inline commands, or manual RESP framing?
2. Is any external data interpolated into command strings, command names, Lua scripts, Redis Functions, or query DSLs?
3. Are `sendCommand`, `eval`, `fcall`, or raw Redis command APIs isolated and reviewed per business operation?
4. Can clients supply raw Redis keys, patterns, commands, subcommands, key counts, or out-of-contract TTLs?
5. Are keys built from trusted identities/tenants with **per-resource** permission checks?
6. Do multi-key operations, pipelines, transactions, and scripts validate all keys and permissions before side effects?
7. Are values passed intact as bulk-string arguments, and tested with CRLF/Unicode/NUL to catch framing bugs?
8. When using Lua, is the source fixed and data passed via `KEYS`/`ARGV`, blocking dynamic command selection from input?
9. Are Redis modules with custom query DSLs protected with parameterization/escaping appropriate to the exact feature and dialect?
10. Do ACLs restrict commands/keys/channels properly, keep admin privileges out of runtime, and get tested with **real restricted credentials**?
11. Is Redis protected with authentication, TLS, network isolation, and proper secret rotation?
12. Are quotas enforced for memory, value size, TTL, key counts, scans, pipelines, scripts, and request rates?
13. On Redis failure, does the system return safe errors without falling back to broader credentials or retrying infinitely?
14. When data read from Redis enters HTML, templates, shells, or LLMs, is it still treated as untrusted data?
15. Do tests verify **zero unauthorized keys, commands, or side effects** when requests are rejected?

**Key takeaway:** Redis has no traditional SQL syntax, yet the **data ↔ command ↔ execution-privilege** boundary still applies. Use a standard Redis client with separate arguments to avoid protocol framing bugs; never let external data dictate command names, keys, scripts, or out-of-scope query DSLs. Combine input contracts, authorization, key namespaces, Redis ACLs, and side-effect testing. A string transmitted safely over RESP can still cause harm if the application grants callers authority to perform unauthorized actions.
