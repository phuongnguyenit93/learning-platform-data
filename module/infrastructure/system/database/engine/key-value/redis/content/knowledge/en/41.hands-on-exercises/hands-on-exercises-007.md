# Building an Atomic Rate Limiter and Measuring Under Concurrent Load

A rate limiter must decide whether to allow or deny when many requests arrive concurrently from multiple instances. If the application reads a counter, compares it itself, and writes back with separate commands, two requests can share the last remaining slot. Sequential testing usually does not expose this bug.

This hands-on exercise builds a fixed-window limiter, enforces decisions in Lua, and measures it with a multi-worker Java program. The goal has two independent parts: proving the quota is respected per contract, and then measuring latency and throughput of the test configuration. High throughput does not replace correctness verification.

The lab uses Redis 7.0 or higher, redis-cli, Java 17, and Maven. Redis at 127.0.0.1:6379 is a dedicated test environment; do not run this load against a shared service without an appropriate load scope.

## 1. Finalize the Contract Before Choosing an Algorithm

In the exercise, each subject has a limit of L **admitted** requests per window of W milliseconds. A subject can represent a user and an API group identified by the service.

~~~text
windowId = floor(serverNowMs / W)
window   = [windowId × W, (windowId + 1) × W)
~~~

This is a window tied to server time, not restarted from the first request.

| Rule | Lab Contract |
| --- | --- |
| Decision point | Server time and script execution order at Redis |
| Counter | Counts admitted requests, not every attempt |
| Request while quota remains | allowed = 1, counter increments by one |
| Request when quota exhausted | allowed = 0, counter unchanged |
| Entering a new window | Starts the new window's counter |
| Request near boundary | Belongs to the window returned by Redis |
| Redis error/timeout | Indeterminate decision; distinct from quota denial |
| Retry after timeout | Not automatically treated as the same already-decided check |

For example, L = 37, W = 1000. Within one window ID, at most 37 allowed decisions occur. If a measurement run spans two windows, total allowed can exceed 37 and still be valid.

Redis serves as shared quota storage so instances do not maintain separate counters. Lua can combine the read-decide-update cycle into an atomic operation. See [Redis rate limiter](https://redis.io/docs/latest/develop/use-cases/rate-limiter/).

### Inherent Limitation of Fixed Window

A fixed window can admit nearly L requests at the end of one window and nearly L requests at the start of the next window. Over a short interval straddling the boundary, the total can approach 2L.

Therefore, "at most L per window ID" differs from "at most L in any sliding interval of length W". If the product requires the latter or wants to smooth bursts, another algorithm such as sliding window or token bucket is needed.

## 2. Why Can Simple Implementations Fail?

### 2.1. GET Then SET Loses Updates

Suppose the limit is 1 and the key does not exist yet:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant B as Request B
    A->>R: GET counter
    R-->>A: 0
    B->>R: GET counter
    R-->>B: 0
    A->>R: SET counter = 1
    B->>R: SET counter = 1
    Note over A,B: Both allow, yet final counter equals only 1
~~~

If a test only checks `final counter <= limit`, it can still falsely pass. You must count the actual allow decisions returned, not just read the final value.

### 2.2. Atomic INCR Alone Does Not Solve Every Step

INCR is an atomic command, starting from 0 if the key does not exist. However, INCR followed by setting expiration in another round trip still leaves a gap if the client stops midway. See [INCR and rate limiter patterns](https://redis.io/docs/latest/commands/incr/).

Also distinguish two designs:

- INCR every request and allow when value <= L: the counter can exceed L while the allowed count remains right.
- Increment the counter only when admitted: the counter never exceeds L, but the condition and increment must be in the same atomic unit.

The exercise chooses the second design. Do not declare a limiter broken merely because its counter exceeds L if its contract is to count every attempt.

## 3. Key and State Design

One subject uses one Hash:

~~~text
rl:{login_user42}:fixed:v1
~~~

Fields:

| Field | Content |
| --- | --- |
| windowId | Currently stored window ID |
| used | Number of admitted requests in that window |
| limit | Limit used for this state |
| windowMs | Window length used |

In measurements, keys carry a unique run ID to avoid state from previous runs. TTL ends at windowEndMs, not "W milliseconds from the last request".

The hash tag in the example clarifies namespacing if extending to multiple related keys. Currently the script uses one key, so multi-slot coordination is not needed. Do not put all subjects under one shared tag like `{global}` unless you intend to concentrate all load onto one slot.

Subject must be derived from trusted identity at the application layer. If users can change keys via arbitrary headers, an atomically sound limiter can still be bypassed by inventing new identities.

Keep the same policy for a key within a window. If another instance calls the same key with a different limit or windowMs, the script returns POLICY_MISMATCH rather than silently altering the quota.

## 4. Lua Script Executing the Atomic Decision

Create `limiter.lua` in the lab directory:

~~~lua
-- KEYS[1] = subject Hash key
-- ARGV[1] = limit
-- ARGV[2] = windowMs
--
-- Returns:
-- [allowed, limit, remaining, retryAfterMs,
--  windowId, serverNowMs, used, windowEndMs]

if #KEYS ~= 1 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

if not string.match(ARGV[1], '^%d+$')
   or not string.match(ARGV[2], '^%d+$') then
    return redis.error_reply('BAD_POLICY')
end

local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])

if not limit or limit < 1 or limit > 1000000
   or limit ~= math.floor(limit) then
    return redis.error_reply('BAD_LIMIT')
end

if not windowMs or windowMs < 100 or windowMs > 86400000
   or windowMs ~= math.floor(windowMs) then
    return redis.error_reply('BAD_WINDOW')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'hash' then
    return redis.error_reply('BAD_STATE_TYPE')
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)
local windowId = math.floor(now / windowMs)
local windowEnd = (windowId + 1) * windowMs
local used = 0

if keyType == 'hash' then
    local state = redis.call('HMGET', KEYS[1],
        'windowId', 'used', 'limit', 'windowMs')

    local storedWindow = tonumber(state[1])
    local storedUsed = tonumber(state[2])
    local storedLimit = tonumber(state[3])
    local storedWindowMs = tonumber(state[4])

    if not storedWindow or not storedUsed
       or not storedLimit or not storedWindowMs
       or storedWindow ~= math.floor(storedWindow)
       or storedUsed ~= math.floor(storedUsed)
       or storedUsed < 0 or storedUsed > storedLimit then
        return redis.error_reply('BAD_STATE')
    end

    if storedLimit ~= limit or storedWindowMs ~= windowMs then
        return redis.error_reply('POLICY_MISMATCH')
    end

    if redis.call('PTTL', KEYS[1]) < 0 then
        return redis.error_reply('STATE_TTL_MISSING')
    end

    if storedWindow > windowId then
        return redis.error_reply('CLOCK_MOVED_BACKWARD')
    end

    if storedWindow == windowId then
        used = storedUsed
    end
end

if used >= limit then
    return {0, limit, 0, math.max(1, windowEnd - now),
            windowId, now, used, windowEnd}
end

used = used + 1

redis.call('HSET', KEYS[1],
    'windowId', string.format('%.0f', windowId),
    'used', used,
    'limit', limit,
    'windowMs', windowMs)
redis.call('PEXPIREAT', KEYS[1], windowEnd)

return {1, limit, limit - used, 0,
        windowId, now, used, windowEnd}
~~~

### Points to Understand in the Script

TIME uses Redis time so Java instances do not partition windows by differing clocks. It returns seconds and microseconds; the script converts this to milliseconds. See [TIME](https://redis.io/docs/latest/commands/time/).

PEXPIREAT uses a Unix millisecond timestamp. Setting the same windowEnd again does not extend the window per request; denied requests do not rewrite TTL. See [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

Lua executes without other commands interleaving, so two requests cannot both consume the last slot. However, the script still blocks other operations while running, so do not put sleeps, keyspace scans, or unbounded work inside it. See [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Expected checks happen before writing. Atomicity does not mean automatic rollback of already-executed commands if a runtime error occurs; resource errors must still be distinguished from quota decisions.

## 5. Sequential Verification Before Load Measurement

In PowerShell:

~~~powershell
$limiterSha = (Get-Content -LiteralPath .\limiter.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()

if ($limiterSha -notmatch '^[0-9a-f]{40}$') {
    throw 'Could not load script; check connection and permissions.'
}

$probeKey = 'rl:{manual-' + [guid]::NewGuid().ToString() + '}:fixed:v1'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 HGETALL $probeKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $probeKey
~~~

If all four calls fall within the same window ID, the first three have allowed = 1 and the fourth has allowed = 0. If you accidentally cross a minute boundary, inspect the window ID and explain the outcome instead of altering expectations to match.

PTTL should count down toward the end of the window; -1 means no TTL, -2 means key no longer exists. The key expiring after the window is expected behavior. See [PTTL](https://redis.io/docs/latest/commands/pttl/).

Try the same key with a different limit while the key still exists: you must receive POLICY_MISMATCH. Try limit 0, negative window, or wrong-type key in a separate fixture namespace: you must receive errors, not treat them as allowed/denied decisions.

## 6. Creating the Concurrent Measurement Java Program

Directory structure:

~~~text
rate-limit-lab/
  pom.xml
  limiter.lua
  src/main/java/RateLimitLoad.java
~~~

pom.xml:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.redis</groupId>
  <artifactId>rate-limit-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>io.lettuce</groupId>
      <artifactId>lettuce-core</artifactId>
      <version>7.6.0.RELEASE</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

These are the lab's dependency versions, not a requirement to use the same versions in every project. Script APIs belong to Lettuce; release information is at [Lettuce releases](https://github.com/redis/lettuce/releases).

### RateLimitLoad.java Code

The program uses multiple workers yet shares one regular Lettuce connection. It does not use blocking commands, transactions, or mutate connection state across workers.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class RateLimitLoad {
    record Sample(long windowId, long allowed,
                  long used, long latencyNs) {}

    static long number(Object value) {
        return ((Number) value).longValue();
    }

    static double percentileMs(long[] sorted, double p) {
        if (sorted.length == 0) return Double.NaN;
        int index = Math.max(0,
                (int) Math.ceil(p * sorted.length) - 1);
        return sorted[index] / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        Path scriptPath = Path.of(
                args.length > 0 ? args[0] : "limiter.lua");
        int requests = args.length > 1
                ? Integer.parseInt(args[1]) : 5000;
        int concurrency = args.length > 2
                ? Integer.parseInt(args[2]) : 32;
        long limit = args.length > 3
                ? Long.parseLong(args[3]) : 37;
        long windowMs = args.length > 4
                ? Long.parseLong(args[4]) : 1000;

        if (requests < 1 || requests > 100_000
                || concurrency < 1 || concurrency > 256
                || limit < 1 || limit > 1_000_000
                || windowMs < 100 || windowMs > 86_400_000) {
            throw new IllegalArgumentException("Invalid lab settings");
        }

        String runId = UUID.randomUUID().toString();
        boolean exclusiveKey = args.length <= 5;
        String key = exclusiveKey
                ? "rl:{lab-" + runId + "}:fixed:v1"
                : args[5];
        if (!key.matches("[A-Za-z0-9_{}:-]{1,200}")) {
            throw new IllegalArgumentException("Invalid lab key");
        }

        String lua = Files.readString(scriptPath);
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
                .withTimeout(Duration.ofSeconds(5))
                .build();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            String sha = commands.scriptLoad(lua);

            // Warm-up uses another key so it does not consume measurement quota.
            String warmKey = "rl:{warm-" + runId + "}:fixed:v1";
            for (int i = 0; i < 50; i++) {
                commands.evalsha(sha, ScriptOutputType.MULTI,
                        new String[]{warmKey},
                        Long.toString(limit), Long.toString(windowMs));
            }

            int workers = Math.min(concurrency, requests);
            ExecutorService pool = Executors.newFixedThreadPool(workers);
            CountDownLatch ready = new CountDownLatch(workers);
            CountDownLatch start = new CountDownLatch(1);
            AtomicBoolean stop = new AtomicBoolean(false);
            AtomicInteger attempted = new AtomicInteger();
            AtomicInteger errors = new AtomicInteger();
            AtomicReference<String> firstError = new AtomicReference<>();
            List<Future<List<Sample>>> futures = new ArrayList<>();

            try {
                for (int w = 0; w < workers; w++) {
                    final int worker = w;
                    futures.add(pool.submit(() -> {
                        List<Sample> local = new ArrayList<>();
                        ready.countDown();
                        start.await();

                        for (int i = worker;
                             i < requests && !stop.get();
                             i += workers) {
                            attempted.incrementAndGet();
                            long before = System.nanoTime();

                            try {
                                List<Object> reply = commands.evalsha(
                                        sha, ScriptOutputType.MULTI,
                                        new String[]{key},
                                        Long.toString(limit),
                                        Long.toString(windowMs));

                                long elapsed = System.nanoTime() - before;
                                if (reply.size() != 8) {
                                    throw new IllegalStateException(
                                            "Unexpected reply shape");
                                }

                                long allowed = number(reply.get(0));
                                long returnedLimit = number(reply.get(1));
                                long used = number(reply.get(6));
                                if ((allowed != 0 && allowed != 1)
                                        || returnedLimit != limit
                                        || used < 0 || used > limit) {
                                    throw new IllegalStateException(
                                            "Invalid decision");
                                }

                                local.add(new Sample(
                                        number(reply.get(4)),
                                        allowed, used, elapsed));
                            } catch (RuntimeException e) {
                                errors.incrementAndGet();
                                firstError.compareAndSet(null,
                                        e.getClass().getSimpleName());
                                // Stop issuing new requests after the first error.
                                // In-flight requests may still complete.
                                stop.set(true);
                            }
                        }
                        return local;
                    }));
                }

                ready.await();
                long began = System.nanoTime();
                start.countDown();

                List<Sample> samples = new ArrayList<>();
                for (Future<List<Sample>> future : futures) {
                    samples.addAll(future.get());
                }
                double seconds =
                        (System.nanoTime() - began) / 1_000_000_000.0;

                Map<Long, List<Sample>> windows = new TreeMap<>();
                long allowedTotal = 0;
                for (Sample sample : samples) {
                    windows.computeIfAbsent(sample.windowId(),
                            ignored -> new ArrayList<>()).add(sample);
                    allowedTotal += sample.allowed();
                }

                boolean violation = false;
                for (Map.Entry<Long, List<Sample>> entry
                        : windows.entrySet()) {
                    long decisions = entry.getValue().size();
                    long admitted = entry.getValue().stream()
                            .mapToLong(Sample::allowed).sum();
                    long expected = Math.min(limit, decisions);

                    boolean ok = admitted <= limit
                            && (!exclusiveKey || admitted == expected);
                    violation |= !ok;

                    System.out.printf(
                            "window=%d decisions=%d allowed=%d expected=%s ok=%s%n",
                            entry.getKey(), decisions, admitted,
                            exclusiveKey ? Long.toString(expected) : "MERGE",
                            ok);
                }

                long[] latencies = samples.stream()
                        .mapToLong(Sample::latencyNs).toArray();
                Arrays.sort(latencies);

                System.out.printf(
                        "requested=%d attempted=%d decisions=%d errors=%d allowed=%d denied=%d%n",
                        requests, attempted.get(), samples.size(),
                        errors.get(), allowedTotal,
                        samples.size() - allowedTotal);
                System.out.printf(
                        "seconds=%.3f attemptedPerSec=%.1f decisionsPerSec=%.1f admittedPerSec=%.1f%n",
                        seconds, attempted.get() / seconds,
                        samples.size() / seconds, allowedTotal / seconds);
                System.out.printf(
                        "decisionLatencyMs p50=%.3f p95=%.3f p99=%.3f%n",
                        percentileMs(latencies, 0.50),
                        percentileMs(latencies, 0.95),
                        percentileMs(latencies, 0.99));

                StringBuilder csv = new StringBuilder(
                        "runId,key,windowId,allowed,used,latencyNs\n");
                for (Sample sample : samples) {
                    csv.append(runId).append(',').append(key).append(',')
                            .append(sample.windowId()).append(',')
                            .append(sample.allowed()).append(',')
                            .append(sample.used()).append(',')
                            .append(sample.latencyNs()).append('\n');
                }
                Path csvPath = Path.of("samples-" + runId + ".csv");
                Files.writeString(csvPath, csv);

                boolean complete = errors.get() == 0
                        && attempted.get() == requests
                        && samples.size() == requests;
                String status = !complete ? "INCONCLUSIVE"
                        : violation ? "FAIL"
                        : exclusiveKey ? "PASS" : "NEEDS_MERGE";

                System.out.println("key=" + key);
                System.out.println("csv=" + csvPath.toAbsolutePath());
                System.out.println("status=" + status);
                if (firstError.get() != null) {
                    System.out.println("firstError=" + firstError.get());
                }

                if (!complete || violation) {
                    throw new IllegalStateException(
                            "Run did not prove the invariant: " + status);
                }
            } finally {
                pool.shutdownNow();
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

The program does not auto-retry on errors and stops issuing new requests after the first error. A timeout can leave an executed decision unrecorded in the CSV; that run must be INCONCLUSIVE, never reported as quota-correct merely because the observed allowed count is low.

## 7. Running and Reading the Report

From the project directory in PowerShell:

~~~powershell
mvn compile exec:java "-Dexec.mainClass=RateLimitLoad" "-Dexec.args=limiter.lua 5000 32 37 1000"
~~~

The arguments are respectively the Lua path, attempt count, worker count, limit, and windowMs. The default run generates a unique key.

Example of a hypothetical report:

~~~text
window=...101 decisions=2400 allowed=37 expected=37 ok=true
window=...102 decisions=2600 allowed=37 expected=37 ok=true
requested=5000 attempted=5000 decisions=5000 errors=0 allowed=74 denied=4926
status=PASS
~~~

This is illustrative data, not benchmark results measured on your machine. Two window IDs explain why total allowed is 74. Total allowed exceeding 37 is not an error when quota is defined per window.

### PASS Condition for a Standalone Run

With an exclusive key, zero errors, and no requests missing from the sample:

~~~text
For each window w:
  0 <= allowed(w) <= L
  allowed(w) = min(L, decisions(w))
~~~

The second condition catches false denials before quota is exhausted. If the key is also used by another process, the decision count in one CSV does not represent the whole window, so do not use that formula in isolation.

Do not use the final `used` value as sole evidence. A GET/SET bug can let many requests in while keeping the final counter small.

### Three Different Rates

| Metric | Meaning |
| --- | --- |
| attemptedPerSec | Attempts from the harness divided by run duration |
| decisionsPerSec | Decisions received and validly parsed per second |
| admittedPerSec | Admitted requests per second |

429/denied is a business outcome of the limiter, not an infrastructure error. A benchmark with thousands of denials can still be operating correctly. Conversely, ignoring timeouts and calling them denied corrupts both statistics and safety conclusions.

Percentiles in the code measure client-side call latency of successful decisions using the monotonic clock `System.nanoTime`. It is not pure Redis-side Lua execution time and does not include all waiting time of a real HTTP request.

## 8. Designing a Load Matrix with Clear Questions

Keep request count and policy identical while varying concurrency across lab-appropriate levels, for example 1, 8, 32, and 64.

| Run | Requests | Workers | Limit/W | Question |
| --- | --- | --- | --- | --- |
| A | 5000 | 1 | 37/1000 ms | Sequential baseline of the client path |
| B | 5000 | 8 | 37/1000 ms | Does the invariant still hold under contention? |
| C | 5000 | 32 | 37/1000 ms | How do p95/p99 and decision rate change? |
| D | 5000 | 64 | 37/1000 ms | Do more workers still raise throughput or only increase waiting? |

Record Redis/JDK/Lettuce versions, load generator and Redis hosts, CPU quotas, network path, TLS, and connection count. Do not compare two runs from different environments and attribute all differences to Lua.

The code uses a single shared connection, so it reflects client, connection, and network limits. It does not automatically measure Redis's maximum capacity. To compare multiple connections, change configuration deliberately and record the connection count; do not create a new connection per request.

### Closed-Loop Model of the Harness

Each worker waits for a response before issuing the next request. When the system slows down, the send rate drops automatically. Thus this is a closed-loop test, not an arrival stream at a fixed rate.

To evaluate latency under independent arrival rates, you need a scheduled-rate harness that also measures schedule lag. Do not use p99 from this exercise to claim SLAs at arbitrary real-world RPS levels.

Warm-up uses a different key and sits outside the measurement window, yet still record that the environment was warmed up. Run multiple independent trials to observe variance; do not cherry-pick only the cleanest run.

## 9. Measuring Multiple Processes Sharing One Subject

The goal of a Redis limiter is sharing quota across instances. To test this, run two processes with the same key in two terminals, with the same limit and windowMs:

~~~powershell
mvn compile exec:java "-Dexec.mainClass=RateLimitLoad" "-Dexec.args=limiter.lua 5000 16 37 1000 rl:{shared-run-001}:fixed:v1"
~~~

Each process must print NEEDS_MERGE when there are no errors. This is not a global PASS. Collect both CSVs, confirm neither run had errors and both have the expected sample counts, then merge by **key + windowId**.

PowerShell example after substituting the exact two CSV filenames:

~~~powershell
$rows = @(Import-Csv -LiteralPath @('.\samples-run-a.csv', '.\samples-run-b.csv'))
$expectedRows = 10000
$labLimit = 37

if ($rows.Count -ne $expectedRows) {
    throw 'Missing samples; cannot conclude.'
}

$rows | Group-Object -Property key, windowId | ForEach-Object {
    $decisionCount = $_.Group.Count
    $admittedCount = @($_.Group | Where-Object { $_.allowed -eq '1' }).Count
    $expectedAllowed = [Math]::Min($labLimit, $decisionCount)

    [pscustomobject]@{
        Group = $_.Name
        Decisions = $decisionCount
        Allowed = $admittedCount
        Expected = $expectedAllowed
        Pass = ($admittedCount -eq $expectedAllowed)
    }

    if ($admittedCount -ne $expectedAllowed) {
        throw 'Global invariant failed or sample set incomplete.'
    }
}
~~~

Use a new shared key for each batch. If a third process or probe hits the same key without being included in the CSVs, the exact expected conclusion is no longer valid.

Do not multiply quota by the number of application instances. Two processes sharing a subject still share L, not L per process.

## 10. Window Boundaries and TTL Are Two Separate Checks

### 10.1. Crossing Boundaries

Use a small limit, such as 3, and a 1000 ms window. Send enough requests in one window, continue into the next window, and group by the server-returned ID.

Do not just sleep for an exact 1000 ms on the client and assume you have definitely entered a specific window. Latency, start times, and thread scheduling can shift; the window ID in the response is the evidence of the decision.

### 10.2. Do Not Extend TTL on Denial

After exhausting quota, read PTTL at several points and send more requests that get denied. TTL must trend toward the same windowEnd, not repeatedly jump back to W.

If the key expires right before a PTTL read and returns -2, check against windowEnd instead of treating it as a bug. Expiration is state cleanup; the window ID formula and script checks define the logical window.

### 10.3. Boundary Does Not Satisfy Sliding-Window Semantics

Set up an experiment admitting L calls near the end of a window, then L calls at the start of the next window. If both groups are admitted and neither window exceeds L, the algorithm is obeying the fixed-window contract.

That outcome may fail to match the product goal. The report must document both contractual correctness and whether the contract protects downstream as intended.

## 11. Mapping to APIs and Error Handling

When allowed = 0 due to quota, HTTP 429 is an appropriate status code; the response can include Retry-After. RFC 6585 defines the meaning of 429 and sending Retry-After. See [RFC 6585, section 429](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Example computing wait seconds from the script's milliseconds:

~~~java
long retryAfterSeconds = Math.max(
        1L, (retryAfterMs + 999L) / 1000L);
~~~

This is the wait until the next window at decision time, not a guarantee that a subsequent request will definitely be admitted since other subjects/requests may consume quota first.

The API layer must distinguish:

| Outcome | Behavior to Decide |
| --- | --- |
| allowed | Continue business request |
| denied due to quota | Reject explicitly, do not execute business side effect |
| Redis timeout or connection failure | Follow unavailable-dependency policy; do not fake exhausted quota |
| POLICY_MISMATCH/BAD_STATE | Alert on configuration/data, do not retry infinitely |
| NOSCRIPT | Reload via client mechanism and handle within deadline |

Choose fail-open or fail-closed based on functional goals and impact, and measure degraded behavior separately. If allowing through when Redis fails, global quota is no longer enforced during that period. If rejecting when the dependency fails, the status code should reflect service state rather than conflating every failure with 429.

The limiter only counts admission decisions. If a later business step fails, this exercise does not refund quota. Quota refunds need a separate contract because they can be abused or race with new requests.

## 12. Limitations to Include in Lab Results

### State Loss or Eviction

If a key is deleted/evicted within the same window, the limiter can restart its quota. Proper TTL does not protect against every kind of data loss. Redis used for critical quotas needs appropriate memory, eviction, and persistence policies.

### Failover and Retries

Replication/persistence and failover can affect remaining counters. Lua atomicity on the executing node is not by itself an absolute quota guarantee across all infrastructure failures.

A timeout can occur after the script has already admitted a slot. A retry becomes a new check in this design and may consume additional quota. This exercise does not provide a per-request-ID deduplication receipt; if needed, storage boundaries and explicit semantics must be added.

### Server Time

TIME reduces clock skew across clients yet still relies on server time. Clock jumps or failover to a node with a different clock can affect windows.

The script detects one case where storedWindow exceeds the current window while state still exists, but cannot detect every time jump after keys have expired. Time synchronization and failure modeling remain operational prerequisites.

### Policy Changes During Rollouts

Calling the same key with two policies is rejected to expose inconsistent configuration. Changing a version suffix in the key name creates a new quota and may grant extra slots during transition. A policy rollout plan is needed, not merely adding a v2 suffix to silence errors.

### Multiple Quotas Simultaneously

A user quota and a tenant quota do not automatically form one atomic decision if they reside on different keys/slots. Passing the user check and then failing the tenant check also raises the question of whether to refund the user slot.

That is a separate extension design problem. Do not combine multiple independent limiters and claim they form a global transaction.

## 13. Common Lab Mistakes

| Symptom | What to Check |
| --- | --- |
| Total allowed exceeds L | Are there multiple window IDs or did one window actually exceed L? |
| Final counter small yet many requests admitted | Was GET/SET used causing lost updates? |
| TTL always resets near W | Is it extending per request instead of windowEnd? |
| High throughput yet many timeouts | Are errors being dropped from samples or timeouts called denied? |
| 32 workers no faster than 8 | Have client/connection/network become the bottleneck? |
| Two instances each "pass" | Were decisions merged by same key and window? |
| All requests fail after restart | Check script cache/NOSCRIPT, connection config, and state |
| New config hits POLICY_MISMATCH | Are instances calling the same key with different policies? |
| Different results across boundaries | Are fixed-window contract and grouping consistent? |

Do not alter the invariant just to make the benchmark pass. First check whether the sample set is complete, the key is exclusive, and the window definition is accurate.

## 14. Required Deliverables

The lab report must include:

1. Quota contract, subject, window, counting rules, and dependency-failure policy.
2. Script and explanation of the atomic decision point.
3. Results for sequential run, TTL, policy mismatch, and invalid inputs.
4. Load matrix with versions, topology, and connection counts.
5. Counts of requested/attempted/decisions/errors/allowed/denied.
6. Per-window-ID results and CSVs from runs.
7. p50/p95/p99 with an exact description of latency scope.
8. A multi-process measurement merged globally.
9. Explanation of boundary bursts and limits on state loss/failover.
10. Separate conclusions on correctness and performance of the tested configuration.

Answer for yourself:

- Why is `counter <= L` insufficient to prove a rate limiter is right?
- Why can total allowed in one run be 2L without any violation?
- Are denied requests counted in this exercise's counter?
- Why does a timeout make a run inconclusive even when observed allowed is low?
- How is a key expiring between two requests handled?
- How does one connection with many workers differ from multiple connections when interpreting throughput?
- What can a closed-loop model hide when the system slows down?
- How can changing the policy version in the key temporarily increase quota?

A trustworthy limiter needs a testable contract, an atomic decision, and measurement that does not hide errors or time boundaries. Only when these three align do you have a sound basis to judge whether the algorithm fits the load and feature it protects.