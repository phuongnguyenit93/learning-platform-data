# Building a Seasonal Leaderboard with Sorted Sets

In this hands-on exercise, you build a cumulative-score leaderboard for a seasonal game. Players earn points through events, the UI reads the top N or a player's rank, and the system must stop accepting new events when the season ends.

Sorted Sets fit because each member has a score and Redis maintains ordering. However, a complete product also needs tie-breaking rules, retries, season close timing, and data retention. Using only ZINCRBY and ZRANGE does not solve those rules.

The exercise includes a warm-up step with commands, followed by a season model with Lua scripts to check conditions and update without other commands interleaving. Examples run on Redis 7.0 or higher; use a dedicated lab Redis and redis-cli. Java snippets are integration code with Lettuce, requiring no framework.

## 1. Contract to Implement

Choose the following rules for the lab:

| Rule | Exercise Value |
| --- | --- |
| Score | Positive integer accumulated per event |
| Player | ASCII ID of letters, digits, underscores, or hyphens |
| Event ID | Unique within a season; retries must keep the same ID and content |
| Ranking | Higher score ranks first |
| Tie-breaking | Reverse lexicographical member order used by Redis when reading REV |
| Redis index | 0-based |
| Display rank | Redis index + 1 |
| Season close | Reject new events when CLOSED or when closeAtMs is reached |
| Retry of applied event | Return the old result while the receipt remains, even if the season just closed |
| Retention | Until fixed expiresAtMs; do not extend on each new score |

A player's total score is capped at 1,000,000,000,000; each event adds from 1 to 1,000,000 points. These are limits chosen by the exercise for easy control, not mandatory Redis business limits.

Do not accept self-reported scores from the game client as trustworthy. In production, a trusted service must verify the event and determine the season. The lab assumes that step has already been performed.

### Final Deliverables

You need to demonstrate:

- Accurate top N, scores, and ranks, including tie-breaking cases.
- Duplicate events do not add points twice; reusing an ID with different content is rejected.
- Old and new seasons do not share scores.
- Season closing and score updates are arbitrated on Redis in execution order.
- TTL has a fixed end timestamp, not turning into a lifetime recalculated from the last event.
- Understanding of limitations when data loss, eviction, or mid-operation errors occur.

## 2. Environment Setup and Running Commands

Use the lab Redis at 127.0.0.1:6379 in the examples. If the address differs, replace connection parameters consistently. For TLS/ACL, add environment-appropriate options and supply secrets via the provided mechanism; do not put passwords into exercise files.

In PowerShell:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 PING
~~~

The expected result is PONG. If the environment uses Cluster, use a Cluster-aware client/CLI and keep related keys in the same slot. The exercise does not require creating or modifying Cluster topology.

Prepare a lab directory to save the three Lua snippets below under these names:

~~~text
init-season.lua
add-score.lua
close-season.lua
~~~

These files are lab application code; Redis will receive their contents via SCRIPT LOAD. There is no need to copy files onto the Redis host. Data commands only use the exercise namespace; do not use FLUSHDB or FLUSHALL.

Use a new season ID when rerunning, for example season-lab-001 then season-lab-002. Do not reuse the ID of an ended season to avoid mixing history.

## 3. Warm-Up Step: Sorted Set Representing a Leaderboard

Only in this warm-up section, use an isolated key:

~~~text
lab:leaderboard:basics
~~~

Run in redis-cli:

~~~text
ZADD lab:leaderboard:basics 120 p01 180 p02 180 p03 90 p04
ZINCRBY lab:leaderboard:basics 80 p01
ZRANGE lab:leaderboard:basics 0 2 REV WITHSCORES
ZREVRANK lab:leaderboard:basics p03
ZSCORE lab:leaderboard:basics p01
ZCARD lab:leaderboard:basics
EXPIRE lab:leaderboard:basics 900
~~~

Logical results:

| Display Rank | Member | Score |
| --- | --- | --- |
| 1 | p01 | 200 |
| 2 | p03 | 180 |
| 3 | p02 | 180 |
| 4 | p04 | 90 |

ZADD creates/updates a member's score; one member does not appear as two rows in the same Sorted Set. ZINCRBY adds to the score and can create a member that does not yet exist. See [ZADD](https://redis.io/docs/latest/commands/zadd/) and [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/).

ZRANGE with REV reads in descending order; stop is inclusive in the result, so 0 to 2 returns at most three members. When scores are tied, member order is also reversed; with the IDs in the example, p03 comes before p02. See [ZRANGE](https://redis.io/docs/latest/commands/zrange/).

ZREVRANK p03 returns 1, not 2. It returns the 0-based position in descending order; if the member is absent, it returns nil. See [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/).

In the rest of the exercise, do not write directly to the season board with the commands above. All season updates must go through the shared validation gate.

## 4. Key Design and Season Lifecycle

Use the following keys:

~~~text
leaderboard:{season-lab-001}:meta
leaderboard:{season-lab-001}:scores
leaderboard:{season-lab-001}:event:e001
leaderboard:{season-lab-001}:event:e002
~~~

| Key | Type | Content |
| --- | --- | --- |
| meta | Hash | state, closeAtMs, expiresAtMs |
| scores | Sorted Set | member = playerId, score = total score |
| event:eventId | String | receipt containing playerId, delta, and score after applying the event |

The part inside the braces is a hash tag. Keys of one season share the same slot, supporting multi-key scripts when using Cluster. Do not place a single shared tag across all seasons, as that can concentrate all load onto one slot.

A receipt is proof that an event has been applied within the lab retention window. It also allows detecting the same event ID with different content. One key per event is easy to read and has an independent TTL, but consumes memory proportional to the number of events rather than just the number of players.

### Two Different Timestamps

~~~mermaid
flowchart LR
    A[Initialize season] --> B[OPEN accepts new events]
    B --> C[closeAtMs or manual close]
    C --> D[Read-only and recognize old retries]
    D --> E[expiresAtMs retention expires]
~~~

In the lab:

~~~text
closeAtMs   = Redis time at initialization + 15 minutes
expiresAtMs = closeAtMs + 1 hour
~~~

TTL serves data cleanup, not as the sole mechanism to block writes. If scores expire naturally but a service still calls ZINCRBY directly, the key can be recreated. The script must check meta and the scoring deadline first.

TIME returns server time consisting of seconds and a microseconds part. The script converts this to milliseconds to use with the deadlines. See [TIME](https://redis.io/docs/latest/commands/time/).

## 5. Initializing a Season with a Fixed Expiration

Save the following as init-season.lua:

~~~lua
-- KEYS[1] = meta
-- KEYS[2] = scores
-- ARGV[1] = durationMs
-- ARGV[2] = retentionMs

if #KEYS ~= 2 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

local duration = tonumber(ARGV[1])
local retention = tonumber(ARGV[2])

if not duration or duration ~= math.floor(duration)
   or duration < 1000 or duration > 31536000000 then
    return redis.error_reply('BAD_DURATION')
end

if not retention or retention ~= math.floor(retention)
   or retention < 1000 or retention > 31536000000 then
    return redis.error_reply('BAD_RETENTION')
end

if redis.call('EXISTS', KEYS[1]) ~= 0 then
    return redis.error_reply('SEASON_EXISTS')
end

if redis.call('EXISTS', KEYS[2]) ~= 0 then
    return redis.error_reply('SCORES_ALREADY_EXIST')
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)
local closeAt = now + duration
local expiresAt = closeAt + retention

redis.call('HSET', KEYS[1],
    'state', 'OPEN',
    'closeAtMs', string.format('%.0f', closeAt),
    'expiresAtMs', string.format('%.0f', expiresAt))
redis.call('PEXPIREAT', KEYS[1], expiresAt)

return {
    'CREATED',
    string.format('%.0f', closeAt),
    string.format('%.0f', expiresAt)
}
~~~

An empty season not yet having a scores key is normal. Do not create a dummy player just so the key exists. The first update script will create the Sorted Set and set the same expiresAtMs.

PEXPIREAT sets an absolute expiration time as a Unix timestamp in milliseconds. Using the same deadline for meta, scores, and receipts prevents new events from extending the season's retention period. See [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

The code disallows re-initializing when meta or scores already exist. In the lab, the season ID must be new; in production, a durable season catalog is needed so IDs are not reused after all Redis keys of an old season have expired.

## 6. Updating Score and Receipt in One Script

### Why Not Split into Three Calls in Java?

The following flow can double-count:

~~~text
GET receipt       -> does not exist
ZINCRBY scores    -> points added
SET receipt       -> did not run because client disconnected
retry event       -> still sees no receipt
~~~

In addition, checking state and adding points in two separate calls can be interleaved by a close-season operation. Validation and update must be placed into an execution unit that cannot be interleaved by other commands.

Redis executes Lua scripts atomically with respect to other commands, but scripts must be short and have bounded work. This is not a transaction with rollback for all errors. See [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

### Script add-score.lua

~~~lua
-- KEYS[1] = meta
-- KEYS[2] = scores
-- KEYS[3] = receipt of eventId
-- ARGV[1] = playerId
-- ARGV[2] = delta, positive integer string

if #KEYS ~= 3 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

local player = ARGV[1]
local deltaText = ARGV[2]

if #player < 1 or #player > 64
   or not string.match(player, '^[A-Za-z0-9_-]+$') then
    return redis.error_reply('BAD_PLAYER')
end

if not string.match(deltaText, '^%d+$') then
    return redis.error_reply('BAD_DELTA')
end

local delta = tonumber(deltaText)
if not delta or delta < 1 or delta > 1000000
   or delta ~= math.floor(delta) then
    return redis.error_reply('BAD_DELTA')
end

local metaType = redis.call('TYPE', KEYS[1]).ok
local scoreType = redis.call('TYPE', KEYS[2]).ok
local receiptType = redis.call('TYPE', KEYS[3]).ok

if metaType == 'none' then
    return redis.error_reply('UNKNOWN_OR_EXPIRED_SEASON')
end
if metaType ~= 'hash' then
    return redis.error_reply('BAD_META_TYPE')
end
if scoreType ~= 'none' and scoreType ~= 'zset' then
    return redis.error_reply('BAD_SCORES_TYPE')
end
if receiptType ~= 'none' and receiptType ~= 'string' then
    return redis.error_reply('BAD_RECEIPT_TYPE')
end

local meta = redis.call('HMGET', KEYS[1],
    'state', 'closeAtMs', 'expiresAtMs')
local state = meta[1]
local closeAt = tonumber(meta[2])
local expiresAt = tonumber(meta[3])

if not closeAt or not expiresAt
   or closeAt ~= math.floor(closeAt)
   or expiresAt ~= math.floor(expiresAt)
   or expiresAt <= closeAt then
    return redis.error_reply('BAD_META')
end

local deltaCanonical = string.format('%.0f', delta)
local prefix = player .. '|' .. deltaCanonical .. '|'
local receipt = redis.call('GET', KEYS[3])

-- Check retry before rejecting a closed season.
if receipt then
    if string.sub(receipt, 1, #prefix) ~= prefix then
        return redis.error_reply('EVENT_CONFLICT')
    end
    local originalScore = string.sub(receipt, #prefix + 1)
    return {'DUPLICATE', originalScore}
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)

if state ~= 'OPEN' or now >= closeAt then
    return redis.error_reply('SEASON_CLOSED')
end

local currentText = redis.call('ZSCORE', KEYS[2], player)
local current = 0
if currentText then
    current = tonumber(currentText)
    if not current or current < 0
       or current ~= math.floor(current)
       or current > 1000000000000 then
        return redis.error_reply('BAD_EXISTING_SCORE')
    end
end

local nextScore = current + delta
if nextScore > 1000000000000 then
    return redis.error_reply('SCORE_LIMIT')
end

-- Expected data checks complete before the first write command.
redis.call('ZINCRBY', KEYS[2], delta, player)
local scoreCanonical = string.format('%.0f', nextScore)

redis.call('SET', KEYS[3],
    prefix .. scoreCanonical, 'PXAT', expiresAt)
redis.call('PEXPIREAT', KEYS[2], expiresAt)

return {'APPLIED', scoreCanonical}
~~~

The receipt holds the score after that event, not the player's current score. If e001 brings p01 to 120 and then e005 brings it to 200, retrying e001 returns DUPLICATE and 120, while the current ZSCORE remains 200.

Keys and player/event IDs must be constructed by the service according to the contract. Event IDs should also be validated for length and character set at the service, for example using the same ASCII rules as player IDs. Do not accept an arbitrary receipt path from the user.

### Limitations to Document in the Design

The script prevents applying the same receipt twice under normal execution conditions, when the receipt is intact and all write paths follow the script. It does not prove exactly-once across all infrastructure failures.

A runtime error after a write command does not automatically roll back what already ran. That is why the code validates types and data before writing; you still must monitor resource errors and store events in a durable source if reconciliation is needed after crashes/failovers. Redis also does not provide relational-style rollback for a group of failing commands. See [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

If a receipt is evicted or deleted while scores remain, a retry can add points again. Production needs an appropriate retention policy for deduplication data, sufficient persistence/replication, and a reconcilable event source. Do not market this lab as a monetary-reward system with absolute guarantees.

## 7. Closing a Season Without Losing TTL

Save close-season.lua:

~~~lua
-- KEYS[1] = meta

if #KEYS ~= 1 or #ARGV ~= 0 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

if redis.call('TYPE', KEYS[1]).ok ~= 'hash' then
    return redis.error_reply('UNKNOWN_OR_INVALID_SEASON')
end

local state = redis.call('HGET', KEYS[1], 'state')
if state == 'CLOSED' then
    return {'ALREADY_CLOSED'}
end
if state ~= 'OPEN' then
    return redis.error_reply('BAD_STATE')
end

redis.call('HSET', KEYS[1], 'state', 'CLOSED')
return {'CLOSED'}
~~~

HSET changes the state field of the existing Hash, preserving the key's expiration. Do not use SET to replace the entire meta with a String; doing so both uses the wrong type and can alter TTL in unintended ways.

If add-score runs before the close operation and satisfies the time condition, the event is accepted. If the close operation runs first, the new event is rejected. The deciding point here is execution order and the time Redis observes, not when the client started the HTTP request.

Deadline and state are two validation layers. Even if an administrative task has not yet changed state to CLOSED, new events are still rejected when now reaches closeAtMs.

## 8. Loading Scripts and Creating the Lab Season

In PowerShell, in the directory containing the three Lua files:

~~~powershell
$initSha = (Get-Content -LiteralPath .\init-season.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()
$addSha = (Get-Content -LiteralPath .\add-score.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()
$closeSha = (Get-Content -LiteralPath .\close-season.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()

if ($initSha -notmatch '^[0-9a-f]{40}$' -or $addSha -notmatch '^[0-9a-f]{40}$' -or $closeSha -notmatch '^[0-9a-f]{40}$') {
    throw 'Did not receive valid script SHAs; check connection and permissions.'
}

$seasonId = 'season-lab-001'
$metaKey = 'leaderboard:{' + $seasonId + '}:meta'
$scoreKey = 'leaderboard:{' + $seasonId + '}:scores'
$eventPrefix = 'leaderboard:{' + $seasonId + '}:event:'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $initSha 2 $metaKey $scoreKey 900000 3600000
~~~

The result contains CREATED, closeAtMs, and expiresAtMs. Read back metadata:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 HGETALL $metaKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $metaKey
redis-cli -h 127.0.0.1 -p 6379 EXISTS $scoreKey
~~~

EXISTS scores is 0 because there are no players yet. This is not an initialization error.

SCRIPT LOAD/EVALSHA involves the server's script cache. The cache may be gone after resource changes or failover; the application needs to handle NOSCRIPT by reloading/re-running the content via the client mechanism. A SHA existing on one node does not prove all other nodes already have the script.

## 9. Applying the Standard Event Set

Run before 15 minutes elapse; if expired, create a new season ID instead of editing the old season's deadline.

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 120
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e002') p02 180
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e003') p03 180
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e004') p04 90
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e005') p01 80
~~~

Each first call returns APPLIED along with the score after the event. Final scores:

~~~text
p01 = 200
p02 = 180
p03 = 180
p04 = 90
~~~

Verify:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 ZRANGE $scoreKey 0 -1 REV WITHSCORES
redis-cli -h 127.0.0.1 -p 6379 ZCARD $scoreKey
redis-cli -h 127.0.0.1 -p 6379 ZREVRANK $scoreKey p03
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
~~~

Expect four players, p03 at index 1, and p01 with 200 points.

### Testing Retries and ID Conflicts

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 120
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e001') p01 121
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p01
~~~

The retry returns DUPLICATE, 120; the current score remains 200. The call with a modified delta returns EVENT_CONFLICT; the score remains 200. Event ID is not an optional key that can be regenerated on each retry.

## 10. Top N, Pagination, and Neighborhood Around a Player

### 10.1. Top N

~~~text
ZRANGE leaderboard:{season-lab-001}:scores 0 2 REV WITHSCORES
~~~

For K elements, stop is K - 1. The API must validate that K is positive and enforce a maximum cap, for example the lab allows only 1 to 100. Do not let users request millions of top members in one response.

### 10.2. Rank-Based Pagination

~~~text
Page 1, size 2: ZRANGE scores 0 1 REV WITHSCORES
Page 2, size 2: ZRANGE scores 2 3 REV WITHSCORES
~~~

The lines above are shorthand; replace scores with the full key. Offset is calculated as pageIndex multiplied by pageSize, with 0-based pageIndex. Validate against integer overflow and enforce size limits at the API layer.

When scores change between two requests, players can shift positions, causing duplicates or skipped entries in results. Index-based pagination on a mutating board does not provide cross-request snapshots. With a closed season board and no other write paths, results are more stable.

### 10.3. Position and Neighborhood

First get the player's ZREVRANK. With index r and radius d:

~~~text
start = max(0, r - d)
stop  = r + d
ZRANGE scores start stop REV WITHSCORES
~~~

This yields at most 2d + 1 players, fewer near the top/bottom. If ZREVRANK returns nil, return a "no score in this season yet" state; do not turn nil into rank 1.

If rank and range are fetched across two separate calls, data can change in between. When a response needs single-read consistency, put both operations into a short read script or explicitly accept the weak snapshot of a live UI.

### 10.4. Competition-Style Shared Tie Rank Is a Different Requirement

The lab uses unique ordinal positions. If the product wants two players with 180 points to share rank 2, you can compute:

~~~text
competitionRank = 1 + number of players with a score greater than the current score
~~~

For example, with score 180, using an open lower bound:

~~~text
ZCOUNT leaderboard:{season-lab-001}:scores (180 +inf
~~~

The result is 1, so the competition rank is 2. However, list ordering still needs a tie-breaking rule. Do not use the same rank field to mean unique ordinal position at some times and competition rank at others.

If you want "whoever reached the score first ranks higher", the current data is not enough. You need a tie-break timestamp and a separate ordering design; do not arbitrarily add a fractional decimal part to the score and ignore precision.

## 11. Closing the Season, Reading Results, and Creating the Next Season

Close the current season early:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $closeSha 1 $metaKey
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $addSha 3 $metaKey $scoreKey ($eventPrefix + 'e006') p04 1000
redis-cli -h 127.0.0.1 -p 6379 ZSCORE $scoreKey p04
~~~

New event e006 is rejected with SEASON_CLOSED; p04 remains 90. Retrying e001 with the exact same content can still return DUPLICATE while the receipt TTL remains.

Calling the close script a second time returns ALREADY_CLOSED. Closing the season does not delete the leaderboard and does not push expiresAtMs further out.

Create a new season with a different ID:

~~~powershell
$nextSeasonId = 'season-lab-002'
$nextMetaKey = 'leaderboard:{' + $nextSeasonId + '}:meta'
$nextScoreKey = 'leaderboard:{' + $nextSeasonId + '}:scores'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $initSha 2 $nextMetaKey $nextScoreKey 900000 3600000
redis-cli -h 127.0.0.1 -p 6379 ZCARD $nextScoreKey
redis-cli -h 127.0.0.1 -p 6379 ZCARD $scoreKey
~~~

The new season has 0 players; the old season still has 4 players. Do not rename the old key to the new season key to "reset", because that carries over data and blurs history.

The active season catalog, reward results, and long-term history can live in another durable system. The live board's TTL is not a permanent results archive.

## 12. Verifying TTL and Separate Deadlines

Read the absolute deadline and TTLs:

~~~powershell
redis-cli -h 127.0.0.1 -p 6379 HGET $metaKey expiresAtMs
redis-cli -h 127.0.0.1 -p 6379 PTTL $metaKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $scoreKey
redis-cli -h 127.0.0.1 -p 6379 PTTL ($eventPrefix + 'e001')
~~~

The TTLs do not need to match to the exact millisecond because the commands run at different times. They must all point to the same retention deadline within the observation time margin. A retry must not push TTL back to "one hour from now".

To test the deadline quickly, create a new season ID with duration 3000 ms and retention 60000 ms. Apply one event before the deadline, wait past closeAtMs, and then try a new event. Do not alter the clock or edit closeAtMs of a live season to simulate this.

Required outcomes:

- After closeAtMs, new events are rejected even though the state field may still be OPEN.
- Within retention, existing results can still be read.
- After expiresAtMs, the season is no longer treated as an open empty season; update operations return UNKNOWN_OR_EXPIRED_SEASON.
- Reading a non-existent scores key is not enough to distinguish an empty season from an invalid season; the API must consult meta or the season catalog.

## 13. Java Integration with Lettuce

The important part is that the service constructs keys, keeps event IDs stable, and passes all keys in KEYS. Do not assemble arbitrary keys in Lua from user data.

Example script invocation, assuming RedisCommands was created according to the application lifecycle:

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

public final class SeasonalLeaderboard {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final RedisCommands<String, String> commands;
    private final String addScoreLua;

    public SeasonalLeaderboard(
            RedisCommands<String, String> commands,
            String addScoreLua) {
        this.commands = Objects.requireNonNull(commands);
        this.addScoreLua = Objects.requireNonNull(addScoreLua);
    }

    public record ApplyResult(String status, long scoreAfterEvent) {}

    public ApplyResult add(String seasonId, String eventId,
                           String playerId, long delta) {
        requireId(seasonId);
        requireId(eventId);
        requireId(playerId);

        if (delta < 1 || delta > 1_000_000) {
            throw new IllegalArgumentException("Invalid delta");
        }

        String prefix = "leaderboard:{" + seasonId + "}:";

        List<Object> result = commands.eval(
                addScoreLua,
                ScriptOutputType.MULTI,
                new String[] {
                        prefix + "meta",
                        prefix + "scores",
                        prefix + "event:" + eventId
                },
                playerId,
                Long.toString(delta));

        String status = result.get(0).toString();
        long score = Long.parseLong(result.get(1).toString());
        return new ApplyResult(status, score);
    }

    private static void requireId(String value) {
        if (value == null || !ID.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid ID");
        }
    }
}
~~~

The example uses EVAL with the script body to keep the lab simple. In a real service, you can use the client's script caching mechanism or EVALSHA with NOSCRIPT handling; do not ignore script loading errors.

Use RedisClient for standalone endpoints or RedisClusterClient when the environment is Cluster. With Cluster, the connection/commands API types must match; key and script logic must still stay in the same slot. Do not merely change the hostname and keep using the wrong client type.

### Retries at the Application Boundary

If a timeout occurs after sending the script, the result may already have been applied. Retries must use the same seasonId, eventId, playerId, and delta. Do not generate a new eventId inside the catch block.

EVENT_CONFLICT and SEASON_CLOSED are business/configuration outcomes that must be handled explicitly, not retried infinitely. Connection errors can be retried within a bounded deadline and retry count, subject to the receipt-preservation limits noted above.

Do not create a new client inside each add call. Shut down connections/clients according to the application lifecycle; secrets/TLS and timeouts must be configured per environment. Do not give Redis credentials to the game client so it can call ZINCRBY bypassing the season gate.

## 14. Concurrency Verification and Negative Cases

Run on a new OPEN season not yet near its deadline. For each test, use distinct event IDs and record both status and final score.

| Test | Expected Result Under Lab Conditions |
| --- | --- |
| 100 events with different IDs, each +1 for p05 | p05 score equals 100 |
| 100 calls with the same event +1 for p06 | One APPLIED, remaining DUPLICATE; score equals 1 |
| Same event ID, changed player or delta | EVENT_CONFLICT, score unchanged |
| delta 0, negative, decimal, or over limit | Rejected before write |
| Player ID with braces or out-of-contract characters | Rejected |
| Missing meta | UNKNOWN_OR_EXPIRED_SEASON, scores not created |
| Wrong-type scores key in a separate fixture season | BAD_SCORES_TYPE, receipt not created |
| Closing season concurrently with new event | Event accepted before close point or rejected; no new events accepted after close gate |
| Retry of accepted event after close | DUPLICATE with score after the old event |
| Second season | Does not inherit first season's scores |

When testing concurrency, use a bounded worker executor and await all Futures. Do not spin up thousands of connections to simulate thousands of events. Distinguish concurrent requests from number of clients/connections.

For wrong-type tests, create keys only in a new fixture season. Do not corrupt the main season's scores key and forget to restore it. Error testing is meant to prove pre-write checks, not to claim the script rolls back arbitrary unexpected errors.

A good verification checks final data, not just counting APPLIED responses. If a client times out, the response may be missing while the score already changed; read the receipt and reconcile against the event source before concluding.

## 15. Precision, Performance, and Scale

### Integers in Double Scores

Sorted Sets use double-precision floating-point scores. Integers within IEEE 754's exact integer range must be respected; do not pack a large timestamp together with points using arbitrary multiplication and assume every number remains distinguishable. The exercise sets a total cap of 10^12 to stay well below the 2^53 exact integer limit. The [ZADD documentation on scores](https://redis.io/docs/latest/commands/zadd/) describes the relevant exact range.

If fractional points are needed, choose an integer unit such as hundredths of a point and define the scale in the API. Conversions must be consistent; do not parse strings by locale and produce different scores across services.

### Read and Write Work

ZINCRBY and rank lookups have cost logarithmic in the number of members; range reads also depend on the number of returned elements. Top/page caps help bound output. Do not read the entire board on every request and re-sort it in Java.

Receipts can be the largest memory consumer if event count greatly exceeds player count. Estimate memory based on event count in the retention window, key/value size, and overhead, not just member count in scores.

A season resides in a single hash slot for multi-key atomic updates. Therefore, an extremely hot season can become a bottleneck even when Cluster has many shards. Splitting boards by region/tier is a product change that requires defining aggregation rules, not a transparent optimization for a single global board.

### Rewards and Final Snapshot

Closing the write gate stabilizes the board if there are no other write paths. Reading the top and calling a reward system are still two systems, not a single transaction just because the leaderboard lives in Redis.

Save final results and the reward-batch ID in a durable source; issue rewards with proper deduplication and reconciliation. Do not delete the board or receipts right when reward distribution begins.

## 16. Lab Cleanup and Required Deliverables

Let keys expire naturally by TTL if early cleanup is not needed. If cleaning up manually, use only the exact list of fixture season keys you created; do not scan/delete an entire shared Redis and do not use FLUSHDB.

The basics section has its own 900-second TTL. The Lua files and lab report are study artifacts; keep them to reproduce results.

Exercise deliverables:

1. Key diagram and explanation of per-season hash tags.
2. Three scripts with their input/output contracts.
3. Final top table of the standard event set.
4. Evidence of retry, conflict, season close, and new season isolation.
5. TTL verification results with absolute deadlines.
6. Concurrency test and negative case results.
7. A clear paragraph describing data limitations when receipts are lost or failover drops a write.
8. Design if changing tie-breaking to "who reached the score first wins".

Self-check questions:

- Why is using ZADD with total score different from using ZINCRBY with delta?
- p02 and p03 both have 180 points, so why do their display ranks differ in the lab?
- Why must receipts be checked before rejecting a closed season?
- Is a receipt returning score 120 while ZSCORE is currently 200 an error?
- Why does setting a 1-hour EXPIRE after each event fail to meet fixed season retention?
- When the scores key does not exist yet, how do you distinguish an empty season from an expired season?
- How does Lua atomicity differ from rollback and exactly-once across infrastructure failures?
- Why does adding more shards not automatically split load for a season sharing one hash tag?

A complete leaderboard combines Sorted Sets with an explicit update contract. Only when scores, ordering, retries, deadlines, and retention are verified together can results be used consistently across multiple seasons.