# Designing a User Profile with Hash and Data Versioning

## Exercise Objective

In the **Hands-On Exercises** chapter, you will design a user profile using a Redis Hash, and then add an update protocol so that two clients do not silently overwrite each other's changes.

The required outcome is a data model and an explainable write path:

- Which tenant and user does a profile belong to?
- Which schema does the client understand, and which revision is it editing?
- When a profile is deleted and recreated, should an old request be allowed to update it?
- What result will two requests editing the same revision receive?
- How are wrong-type data, missing metadata, or incompatible schemas handled?

The exercise uses Redis Open Source 7.2 as the baseline, and Java 17 with Spring Data Redis 3.5 for integration. All names, emails, and timestamps in the examples are lab dummy data. Use a dedicated test instance/namespace, with two redis-cli sessions to observe contention.

The exercise treats the Hash as the current profile state of the lab. If in a real system Redis is only a cache for another database, the authoritative version and synchronization process must be designed separately; do not automatically treat a revision in cache as a cross-system transaction.

## 1. Problem Statement and Invariants

Each profile consists of tenant, user ID, display name, and email. The system supports:

1. Creating a new profile when the key does not exist.
2. Reading the profile together with version metadata.
3. Changing display name and email if the client holds the matching version.
4. Returning a clear conflict if another writer has already updated it.
5. Rejecting requests belonging to an old profile lifecycle or an unsupported schema.

Invariants of the reference design:

| Invariant | Meaning |
|---|---|
| One key per profile | Do not split name/email/revision into independent keys |
| Immutable identity | tenant_id and user_id cannot be changed by a patch |
| Declared schema | schema_version describes field structure/semantics |
| Monotonic revision | Each accepted patch increments revision by exactly one |
| Constant generation within a lifecycle | Deleting and recreating must assign a new generation |
| Atomic check and write | Do not split reading revision and writing into two unprotected steps |
| No auto-create on missing key during patch | PATCH on a missing profile returns NOT_FOUND |
| No TTL in this lab model | The key remains until an intentional lifecycle operation |
| Do not mask data errors | Wrong type or missing metadata does not become an empty profile |

Every accepted patch increments the revision, even if the new name/email matches the old content. This is the exercise's policy; if you choose a no-op that does not increment, you must define and test it consistently.

## 2. Three Version Types Solving Three Different Problems

### 2.1. schema_version: Representation Contract

Example:

```text
schema_version = 1
```

It tells readers the field names, number formats, required rules, and data semantics. Changing from name to two fields first_name/last_name or changing a field's unit may require a new schema.

Do not increment schema_version every time a user edits their name. The schema is a contract, not an update counter.

### 2.2. revision: Update Version Within a Lifecycle

```text
revision = 1 -> 2 -> 3
```

A client that read revision 5 sends expectedRevision=5 when editing. If the server is already at revision 6, the request must be rejected or go through an explicit merge workflow.

Merely storing a revision field does not protect the data by itself. All writers must use the protocol that checks revision together with the change in a protected operation.

### 2.3. generation: Distinguishing Delete-and-Recreate

Suppose a profile at revision 1 is deleted, and then a new profile with the same ID is created at revision 1. An old request holding expectedRevision=1 might accidentally match.

Generation is a lifecycle token, for example a UUID generated upon creation:

```text
generation = g-20261129-a
```

The token above is only an easy-to-type example; a real application needs a fresh, hard-to-collide token for each recreation. The update condition is matching generation **and** matching revision.

Generation is not an audit log and does not automatically solve restoring from a backup that has both old generation and old revision. Dataset restoration requires a separate procedure to avoid accepting old requests after reverting to a past state.

## 3. Key and Hash Design

### 3.1. Keys with Explicit Tenant and Identity

```text
lab:profile:{tenant-a:42}:data
```

The part inside the braces is a hash tag if using Redis Cluster. It allows related keys of the same profile to be placed in the same slot when scaling; the current exercise operates on a single key.

Do not use the same fixed tag for all users, as that could concentrate all data into a single slot. Tenant/user IDs in the exercise contain only ASCII letters, digits, hyphens, or underscores to avoid arbitrary delimiter injection. See [Redis Cluster hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

### 3.2. Version 1 Field Contract

| Field | Representation | Rules |
|---|---|---|
| tenant_id | UTF-8 text | Matches the key's tenant; immutable |
| user_id | UTF-8 text | Matches the key's user ID; immutable |
| generation | Text token | Immutable within a lifecycle |
| schema_version | Integer text | Equals 1 in the current protocol |
| revision | Canonical decimal text | From 1 to 9223372036854775807 |
| display_name | UTF-8 text | Non-empty, max 200 bytes in the lab |
| email | UTF-8 text | Non-empty, max 320 bytes in the lab |
| created_at_ms | Unix milliseconds as text | Immutable; valid positive number |
| updated_at_ms | Unix milliseconds as text | Metadata of the latest patch |

Do not use timestamps as revisions. Client clocks can skew or move backward; revision decides the order of accepted updates. Timestamps in the exercise are informational metadata and must not be used to arbitrate writers.

A byte limit is not equivalent to a Unicode character count. Email format validation, normalization, and real business rules belong in the application layer. This exercise does not implement system-wide email uniqueness.

### 3.3. Why Use a Hash?

Hash fits when a profile has small fields that need to be read/edited as a group. One HSET can write multiple fields, and readers can fetch only the fields they need.

Hash does not know the Java schema, does not automatically block unknown fields, does not validate emails, and does not automatically apply optimistic locking. Redis stores bytes; the contract belongs to the application.

HSET returns the number of new fields added, not the number of modified fields and not the revision. HSET returning 0 can still have successfully updated existing fields. See [HSET](https://redis.io/docs/latest/commands/hset/).

## 4. Creating Without Overwriting an Existing Profile

### 4.1. Conditional Seed Write Using WATCH

Open a redis-cli session to the lab Redis. The following lines are commands inside the CLI session:

```text
WATCH lab:profile:{tenant-a:42}:data
EXISTS lab:profile:{tenant-a:42}:data
```

Only proceed to the creation branch if EXISTS returns 0:

```text
MULTI
HSET lab:profile:{tenant-a:42}:data tenant_id tenant-a user_id 42 generation g-20261129-a schema_version 1 revision 1 display_name "An" email "an@example.test" created_at_ms 1795900000000 updated_at_ms 1795900000000
EXEC
```

For an empty key, the HSET result element is typically 9 because nine fields are added. If EXEC returns nil because the key was modified after WATCH, the creation was not accepted; read again and handle it as contention.

If EXISTS initially returns 1, run UNWATCH and handle "already exists"; do not continue to HSET and overwrite the data.

Fixed timestamps make the lab reproducible and do not represent current time. A real application generates timestamps according to a clock policy and a fresh generation for that creation.

### 4.2. Creation Approaches That Are Not Safe Enough

```text
EXISTS key
HSET key ...
```

The two commands above do not protect the gap between check and write. Another writer can create the profile in that gap.

HSETNX on the user_id field alone does not atomically create the whole profile either: some fields might already exist or subsequent steps could fail. Do not use a standalone metadata field as a "profile complete" flag without a protocol.

Redis WATCH/MULTI/EXEC provides a check-and-set foundation, but has no general rollback for runtime errors of individual commands. Reference [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

## 5. Reading Consistently with Metadata

### 5.1. Reading Enough for an Edit Screen

```text
HMGET lab:profile:{tenant-a:42}:data tenant_id user_id generation schema_version revision display_name email created_at_ms updated_at_ms
```

HMGET returns fields in the requested order; missing fields or a missing key can return nil at the corresponding positions. The reader must check required metadata and identity before constructing the object. See [HMGET](https://redis.io/docs/latest/commands/hmget/).

Do not read revision first, then call HGET for each field one by one and assume they all belong to the same state while writers are active.

For a small Hash with a bounded number of fields, HGETALL is also suitable for fetching everything in one command. Do not rely on returned field order; map by field name. See [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

### 5.2. Domain Read Outcomes

The reader should distinguish:

```text
FOUND: all required fields present, supported schema, valid identity
NOT_FOUND: key does not exist per read protocol
CORRUPT: key exists but required metadata/fields are invalid
UNSUPPORTED_SCHEMA: schema exists but the reader does not understand it yet
WRONG_TYPE: key is not a Hash
```

Do not default revision=0 when the field is missing. That can turn data corruption into an accepted update.

An atomic read shows the state at one point in time. It does not guarantee the next request will still have the same revision; that is why patches must check again.

## 6. Reproducing a Lost Update Before Fixing It

Use a scratch key separate from the main profile:

```text
HSET lab:scratch:profile-lost display_name "An" email "old@example.test" revision 1
```

Two clients A and B both read revision 1. B edits the email:

```text
HSET lab:scratch:profile-lost display_name "An" email "new@example.test" revision 2
```

Then A sends the entire old record with a new name but the old email:

```text
HSET lab:scratch:profile-lost display_name "An Nguyen" email "old@example.test" revision 2
```

B's new email is lost. Both set revision 2 without an atomic check, so the version field is merely decorative.

Even if both call HINCRBY for revision, incrementing a standalone counter does not protect the payload check-and-write step. HINCRBY only increments a numeric field; it does not know the request's expected revision or generation. See [HINCRBY](https://redis.io/docs/latest/commands/hincrby/).

Learners are encouraged to draw a timeline and pinpoint the exact gap where another writer can interleave.

## 7. Practicing Optimistic Locking with WATCH

Use another scratch key to observe conflict:

```text
HSET lab:scratch:profile-watch value original revision 1
```

In session A:

```text
WATCH lab:scratch:profile-watch
HMGET lab:scratch:profile-watch value revision
```

In session B:

```text
HSET lab:scratch:profile-watch value from-B revision 2
```

Back in session A:

```text
MULTI
HSET lab:scratch:profile-watch value from-A revision 2
EXEC
```

Expect EXEC to return nil because the key changed. A must not report "saved". A must read again, let the user resolve the conflict, or recompute the change according to policy.

Points to remember:

- WATCH and subsequent steps must stay on the same connection/session.
- WATCH operates at the key level, so changing another field can still cause a conflict.
- A queued HSET command is not proof that it was written.
- When abandoning a branch, call UNWATCH/DISCARD as appropriate; do not return a connection still in transaction state to the pool.
- Retries must be bounded and must reapply the update intent on the new state; do not blindly replay the entire old object.

In the application version, you can use WATCH through the client's session API. The exercise chooses Lua for the reference patch path to bundle data validation and single-key update into one call.

## 8. Reference Patch Path with Lua

### 8.1. Input and Output Contract

The script accepts exactly one key and seven arguments:

```text
KEYS[1] = profile key
ARGV[1] = expected tenant_id
ARGV[2] = expected user_id
ARGV[3] = expected generation
ARGV[4] = expected revision
ARGV[5] = new display_name
ARGV[6] = new email
ARGV[7] = new updated_at_ms
```

This operation replaces the exact two allowed business fields, not an arbitrary field map patch. Do not allow clients to write schema_version, revision, generation, or identity via direct HSET.

The script returns an array of bulk strings. The first element is the code; the second element, if present, is the relevant revision/schema.

### 8.2. Complete Script

In the practice project, save the following snippet to the resource `src/main/resources/redis/profile-patch.lua`. This is a file created by the learner for the lab, not a server configuration:

```lua
local MAX_REVISION = '9223372036854775807'

local function positiveInt64(s)
    if not s or not string.match(s, '^[1-9][0-9]*$') then
        return false
    end
    return #s < 19 or (#s == 19 and s <= MAX_REVISION)
end

local function identifier(s)
    return s and #s >= 1 and #s <= 64
        and string.match(s, '^[A-Za-z0-9_-]+$') ~= nil
end

local function incrementDecimal(s)
    local digits = {}
    local carry = 1
    for i = #s, 1, -1 do
        local digit = string.byte(s, i) - 48 + carry
        if digit == 10 then
            digits[i] = '0'
            carry = 1
        else
            digits[i] = string.char(digit + 48)
            carry = 0
        end
    end
    if carry == 1 then
        table.insert(digits, 1, '1')
    end
    return table.concat(digits)
end

if #KEYS ~= 1 or #ARGV ~= 7 then
    return {'BAD_INPUT'}
end

if not identifier(ARGV[1]) or not identifier(ARGV[2])
    or not identifier(ARGV[3])
    or not positiveInt64(ARGV[4])
    or not positiveInt64(ARGV[7])
    or #ARGV[5] < 1 or #ARGV[5] > 200
    or #ARGV[6] < 1 or #ARGV[6] > 320 then
    return {'BAD_INPUT'}
end

local key = KEYS[1]
local keyType = redis.call('TYPE', key).ok
if keyType == 'none' then
    return {'NOT_FOUND'}
end
if keyType ~= 'hash' then
    return {'WRONG_TYPE'}
end

local meta = redis.call('HMGET', key,
    'tenant_id', 'user_id', 'generation', 'schema_version',
    'revision', 'created_at_ms', 'updated_at_ms')

for i = 1, 7 do
    if not meta[i] then
        return {'CORRUPT_METADATA'}
    end
end

if meta[1] ~= ARGV[1] or meta[2] ~= ARGV[2] then
    return {'IDENTITY_MISMATCH'}
end
if meta[4] ~= '1' then
    return {'SCHEMA_MISMATCH', meta[4]}
end
if not identifier(meta[3])
    or not positiveInt64(meta[5])
    or not positiveInt64(meta[6])
    or not positiveInt64(meta[7]) then
    return {'CORRUPT_METADATA'}
end
if meta[3] ~= ARGV[3] then
    return {'GENERATION_MISMATCH'}
end
if meta[5] ~= ARGV[4] then
    return {'CONFLICT', meta[5]}
end
if meta[5] == MAX_REVISION then
    return {'REVISION_EXHAUSTED'}
end
if redis.call('PTTL', key) ~= -1 then
    return {'TTL_POLICY_MISMATCH'}
end

local nextRevision = incrementDecimal(meta[5])
redis.call('HSET', key,
    'display_name', ARGV[5],
    'email', ARGV[6],
    'revision', nextRevision,
    'updated_at_ms', ARGV[7])

return {'OK', nextRevision}
```

### 8.3. Why Process Revision as a String?

Revision can grow up to the signed 64-bit integer limit. Converting the entire revision to a Lua number and then comparing/adding can hit floating-point precision limits.

The script compares in canonical decimal form, checks the range via length and string ordering, and then adds one digit-by-digit. It does not use tonumber on the entire revision and returns the revision as a bulk string.

The "canonical" rule rejects forms such as 01, +1, 1.0, or scientific notation. Java can hold the revision as a long and pass Long.toString; JavaScript/JSON clients should keep the revision as a string if it can exceed the client's safe integer range.

Reference how Redis maps Lua and RESP types at [Redis Lua API](https://redis.io/docs/latest/develop/programmability/lua-api/).

### 8.4. Why Is There Only One Write Operation?

All expected result branches are validated before HSET. Do not increment revision first and then attempt to write the payload in a separate command. A single final HSET writes the updated fields together with the new revision.

The script executes atomically with respect to interleaving by other clients, but long scripts block the server. This version only reads one small Hash and processes a revision of at most 19 digits, without scanning the keyspace or waiting on external I/O. See [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Atomicity is not a general rollback guarantee after every runtime error. Redis/connection errors outside expected statuses must be handled separately. Do not treat a timeout as proof that the script did not run.

### 8.5. TTL Policy Is Checked, Not Auto-Repaired

The exercise chooses profiles without TTL. If a key accidentally has a TTL, the script returns TTL_POLICY_MISMATCH instead of silently calling PERSIST. Normal HSET preserves key-level expiration, so ignoring this could cause a newly edited profile to still expire. See [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Having no TTL does not protect against eviction or data loss from persistence/failover. If profiles are durable data, proper memory, backup, and recovery policies must be in place; versioning does not replace those mechanisms.

## 9. Calling the Script and Observing Results

After creating the main profile at revision 1, run from the terminal in the lab project:

```text
redis-cli --eval ./src/main/resources/redis/profile-patch.lua "lab:profile:{tenant-a:42}:data" , tenant-a 42 g-20261129-a 1 "An Updated" "an.new@example.test" 1795900001000
```

The comma separates the key list and the argument list for `--eval`. If the lab Redis uses a different host/port/TLS, choose the corresponding connection options; do not put credentials into deliverable documents.

Expected array:

```text
OK
2
```

Read back:

```text
HMGET lab:profile:{tenant-a:42}:data generation schema_version revision display_name email updated_at_ms
```

Expect generation unchanged, schema_version still 1, revision 2, and both name and email updated.

Resend the request with expected revision 1:

```text
CONFLICT
2
```

Data is not modified in this branch. To edit further, you must read the new version and explicitly send expected revision 2 after resolving the conflict.

### 9.1. Interpreting Result Codes

| Code | Handling |
|---|---|
| OK | Take the new revision and return it to the client |
| CONFLICT | Read again and merge/confirm intent; do not force-write |
| GENERATION_MISMATCH | Request belongs to an old lifecycle; do not update |
| NOT_FOUND | Do not auto-create via patch |
| SCHEMA_MISMATCH | Choose compatible reader/writer/migration |
| BAD_INPUT | Fix request contract |
| WRONG_TYPE / CORRUPT_METADATA | Investigate data or misbehaving writer |
| IDENTITY_MISMATCH | Stop writing; check key builder/data |
| REVISION_EXHAUSTED | Lifecycle procedure needed; do not arbitrarily reset counter |
| TTL_POLICY_MISMATCH | Investigate out-of-contract TTL |

Domain codes do not replace exceptions caused by ACL, OOM, connection errors, or script execution failures. The application layer must keep the two groups distinct.

### 9.2. Two-Client Contention Exercise

Two clients both read the current generation and revision. Have both call the script with the same expected revision but different payloads.

Criteria:

- Only one request returns OK for that revision.
- The other request returns CONFLICT.
- Revision increments by exactly one.
- The Hash contains both name and email of the winning request, without mixing the two payloads.
- The losing request does not automatically switch expected revision to the new number and overwrite with the entire old payload.

Use a synchronization barrier in tests instead of merely hoping two threads run concurrently. Verify both outcomes and final state, not just exception counts.

## 10. Java Integration with StringRedisTemplate

This section assumes the project already has a connection factory/StringRedisTemplate configured for the lab Redis. Use the dependency set managed by the project's BOM; the example API references Spring Data Redis 3.5. The Lua resource from the previous section must be on the classpath.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.core.io.ClassPathResource;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.scripting.support.ResourceScriptSource;

public final class ProfilePatcher {
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final StringRedisTemplate redis;
    private final Clock clock;
    private final RedisScript<List> patchScript;

    public ProfilePatcher(StringRedisTemplate redis, Clock clock) {
        this.redis = Objects.requireNonNull(redis);
        this.clock = Objects.requireNonNull(clock);
        this.patchScript = RedisScript.of(
            new ResourceScriptSource(
                new ClassPathResource("redis/profile-patch.lua")),
            List.class);
    }

    public PatchResult patch(
            String tenant, String userId, String generation,
            long expectedRevision, String displayName, String email) {
        requireToken(tenant);
        requireToken(userId);
        requireToken(generation);
        requireText(displayName, 200);
        requireText(email, 320);
        if (expectedRevision < 1) {
            throw new IllegalArgumentException("Invalid revision");
        }

        String key = "lab:profile:{" + tenant + ":" + userId + "}:data";
        List<?> result = redis.execute(
            patchScript,
            List.of(key),
            tenant,
            userId,
            generation,
            Long.toString(expectedRevision),
            displayName,
            email,
            Long.toString(clock.millis()));

        if (result == null || result.isEmpty()
                || !(result.get(0) instanceof String code)) {
            throw new IllegalStateException("Unexpected script result");
        }
        String detail = "";
        if (result.size() > 1) {
            if (!(result.get(1) instanceof String text)) {
                throw new IllegalStateException("Unexpected result detail");
            }
            detail = text;
        }
        return new PatchResult(code, detail);
    }

    private static void requireToken(String value) {
        if (value == null || !TOKEN.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid identity token");
        }
    }

    private static void requireText(String value, int maxBytes) {
        if (value == null || value.isBlank()
                || value.getBytes(StandardCharsets.UTF_8).length > maxBytes) {
            throw new IllegalArgumentException("Invalid profile field");
        }
    }

    public record PatchResult(String code, String detail) {}
}
```

Create the adapter once according to the appropriate bean lifecycle, for example passing `Clock.systemUTC()` and the lab template. Tests can use a fixed Clock. The script still validates data on the server; Java validation does not replace concurrency checks.

StringRedisTemplate uses a text contract for keys/arguments/results in this example. Do not switch one side to a JDK/JSON serializer and expect Lua to compare the same bytes. The revision result is kept as a String, not cast through Double.

Spring Data supports running scripts, serializers, and using the script cache via EVALSHA with EVAL fallback when needed. Reference [Spring Data Redis scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html). This adapter uses normal synchronous execution, without interpreting placeholders from pipelines or transactions.

### 10.1. Mapping at the API Layer

Edit requests must carry the previously read generation/revision; do not let the backend fetch the latest revision itself and pretend an old request did not conflict.

When OK, return the new revision. When CONFLICT, return enough information for the client to read again and decide. Do not return "saved successfully" for every non-empty array.

Map only known codes; unknown codes or malformed result shapes must be treated as protocol errors. You can add an enum and shape validation in the application layer instead of letting domain codes remain arbitrary Strings.

### 10.2. Timeout Does Not Mean Not Written

If the script ran but the response was lost, the client does not know the outcome. Resending with the same expected revision may encounter CONFLICT; that alone is not sufficient proof that the previous request succeeded, because another writer could also have won.

If the business needs to return the same outcome for a repeated request, an idempotency key must be added and the decision stored under an appropriate atomic protocol. Revision handles concurrent updates, not full idempotency semantics.

Do not retry infinitely on conflict. Forcing an update again with the new revision can recreate lost updates at the business layer.

## 11. Evolving Schema Without Mixing It with Revision

Suppose schema 2 adds locale and timezone:

```text
schema_version = 2
locale = vi-VN
timezone = Asia/Ho_Chi_Minh
```

Migrating a profile is also a state change. It must check generation, expected revision, and current schema; if accepted, it updates to the new schema along with incrementing revision by one.

A reference plan:

1. New readers understand both schema 1 and 2, with meaningful defaults for the new fields.
2. Decide whether old writers may continue serving or must be upgraded first.
3. Migration accepts only schema 1 profiles with matching revision/generation.
4. Write the new fields, schema_version=2, and the new revision in a protected operation.
5. Inspect counts of successes/conflicts/errors; retry conflicts using the re-read workflow.
6. Stop old writers or make them reject schema 2, preventing schema downgrades.
7. Clean up old compatibility data only when rollout conditions allow.

The reference script intentionally supports only schema 1 and will return SCHEMA_MISMATCH on schema 2. To complete the extension exercise, write a separate migration protocol or upgrade writers under the chosen contract; do not delete the schema check just to make the command run.

Do not scan and migrate all profiles in a single long Lua script. Process a small scope at a time from the client, keeping each profile's check-and-write atomic. In Cluster, only declared keys fitting slot constraints may be used in a script.

Rolling back code does not automatically roll back data. You must answer whether old code can still read/write schema 2 before allowing a downgrade.

## 12. Limitations That Must Be Explainable

### 12.1. Hash Only Holds Current State

`revision=17` does not mean Redis keeps the 16 prior versions. If audit/history is needed, there must be a separate storage mechanism, retention, and query model.

If adding a Stream of change events, consistency between updating the Hash and writing the event must be solved; two independent commands have a gap. That extension is a separate design problem and must not be assumed to exist inside this single-key script.

### 12.2. All Writers Must Respect the Protocol

A service calling HSET directly can still break every invariant. Redis does not automatically enforce a field named revision as an optimistic lock.

Restrict permissions and keyspace of writers, use a shared repository/API, and audit admin/migration paths. Key-pattern ACLs reduce access scope, but do not automatically enforce the rule "every HSET must increment revision".

### 12.3. Versioning Does Not Replace Persistence and Consistency

An atomic write can still face a data-loss window on crash/failover depending on configuration. Reading a lagging replica can return an old revision, causing a patch against the primary to conflict; this must be anticipated when choosing a read policy.

Restoring a backup can revert generation/revision to an earlier state. To reject stale requests after a restore, you need a recovery procedure, epoch/generation rotation, or an authoritative version source outside the rolled-back snapshot.

Do not use `updated_at_ms` to patch around this by comparing "higher timestamp wins" without a clock contract and authoritative source.

### 12.4. Email, Auth, and Queries Do Not Appear Automatically

The exercise stores email as a profile field; it does not enforce uniqueness, provide email lookup, or make email a credential.

Do not store plaintext passwords in this Hash. A user's permission to edit their own profile must be checked at the access layer; `tenant_id` in the request is not proof of authorization.

If an email -> user index is needed, you must design uniqueness checks, index updates/deletes, and Cluster constraints separately. A Hash keyed by ID does not automatically answer every query.

## 13. Learner Acceptance Criteria

The following cases run on dedicated fixtures; reset via the creation protocol in the lab environment, and do not modify real profiles to test errors:

| Case | Expected Result |
|---|---|
| Create when key does not exist | All 9 fields, revision 1, right generation, PTTL -1 |
| Concurrent create with same ID | Only one create accepted |
| Read profile | Name/email accompanied by generation/schema/revision |
| Patch with matching expected | OK, revision increments by one, identity unchanged |
| Two patches with same revision | One OK, one CONFLICT, no mixed payload |
| Request with old generation | GENERATION_MISMATCH, no write |
| Key does not exist | NOT_FOUND, no partial Hash created |
| String key with same name | WRONG_TYPE, not converted to Hash by blind deletion |
| Missing required metadata | CORRUPT_METADATA, revision not auto-reset |
| Unsupported schema | SCHEMA_MISMATCH, no schema downgrade |
| Revision with leading zero | Rejected per contract |
| Revision near 64-bit limit | Incremented accurately in decimal form, no lost digits |
| Revision at limit | REVISION_EXHAUSTED, does not reset to 1 |
| Positive TTL outside policy | TTL_POLICY_MISMATCH, does not silently PERSIST |
| Unicode input exceeding byte limit | Rejected, no partial write |
| Timeout after dispatch | Treated as indeterminate outcome; not reported as guaranteed failure |
| Delete then create new generation | Old request cannot edit new profile |
| Migration racing with patch | Only one operation wins the current revision |

For large revisions, add a fixture at 9007199254740992 and patch it to 9007199254740993 to catch code paths that accidentally convert through floating-point numbers. Create this fixture with a deliberate lab tool; business writers must still use the protocol.

Check before/after state by field map, not by comparing HGETALL byte output order. Rejected branches must leave data untouched; OK results must correspond exactly to the new revision and payload.

## 14. Submissions and Self-Explanation

Learners must provide:

- Key layout, field table, and the three concepts schema/revision/generation.
- Transcript of creation, reading, and two contending clients.
- Patch Lua script together with the Java adapter wired with the right serializer/resource.
- Results of key cases: conflict, generation, schema, missing metadata, and large revision.
- Migration plan from schema 1 to 2 and rollback.
- Design limitations regarding idempotency, history, TTL/eviction, and recovery.

Comprehension check questions:

1. Why does simply calling HINCRBY on revision not prevent lost updates?
2. Why can a newer timestamp not replace expected revision?
3. If a client only edits the name, should it resend an old email it does not care about?
4. When deleting/recreating the same user ID, what does generation solve?
5. Why does backup restoration still need to handle old requests even with generation?
6. Why not run a script to migrate an entire tenant at once?
7. When another client calls HSET directly, which invariants are broken?
8. If an email index in another key needs updating, what must the design add?

A satisfactory submission does not just store a few fields in a Hash. It must show data, version metadata, and update intent participating together in a clear protocol, with conflicts and errors properly observed and handled.