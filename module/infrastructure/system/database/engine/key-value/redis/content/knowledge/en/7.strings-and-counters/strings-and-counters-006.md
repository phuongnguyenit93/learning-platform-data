# INCRBYFLOAT, Numeric Representation, and Precision Limits in Redis

## 1. Why Understand Floating-Point Numbers When Using Redis?

Redis supports the String type, which can hold a sequence of bytes, a text-encoded integer, or a floating-point number represented as a character string. Beyond `INCR` and `INCRBY` for integer counters, Redis provides `INCRBYFLOAT` to increment or decrement a String by a floating-point amount. This command is useful for cumulative adjustments such as tuning thresholds, sensor readings, and certain statistics.

However, **binary floating-point numbers are not exact decimal numbers**. Familiar values such as `0.1` and `0.2` do not have finite representations in binary. Redis may print a clean-looking text result, yet that provides no mathematical guarantee that every decimal addition is infinitely exact.

This lesson belongs to the **Strings and Counters** chapter of the Redis module, connecting Strings, TTL, key design, atomicity, and Java client operations. After this lesson, you will be able to:

1. Call `INCRBYFLOAT` with valid syntax and predict behavior for missing keys, negative numbers, and invalid types.
2. Distinguish **integers**, **text-encoded decimals**, and **floating-point numbers**.
3. Understand the difference between **command atomicity** and **arithmetic precision** of the result.
4. Recognize rounding errors, cumulative drift, magnitude limits, and pitfalls of Java `double`.
5. Choose **integer-based fixed-point** arithmetic or exact decimal handling when required by business rules.

## 2. Syntax and Basic Behavior

### 2.1. The INCRBYFLOAT Command

Syntax:

~~~redis
INCRBYFLOAT key increment
~~~

Redis parses the String value at `key` as a floating-point number, adds `increment`, stores the result back at the same key, and returns the result as a **numeric string representation**.

If the key **does not exist**, Redis treats its initial value as `0`. `increment` may be positive or negative. Values may be supplied in standard decimal form or accepted scientific notation, such as `1e2`.

Try on a learning Redis instance:

~~~redis
DEL lab:float:score
INCRBYFLOAT lab:float:score 2.5
INCRBYFLOAT lab:float:score 0.75
INCRBYFLOAT lab:float:score -1.25
GET lab:float:score
TYPE lab:float:score
~~~

The expected outputs for the three increments/decrements are `2.5`, `3.25`, and `2`; `GET` reads the current String contents and `TYPE` returns `string`. Whether `DEL` returns 0 or 1 simply reflects whether the test key already existed.

An example with scientific notation:

~~~redis
DEL lab:float:scientific
INCRBYFLOAT lab:float:scientific 1e2
INCRBYFLOAT lab:float:scientific -2.5e1
GET lab:float:scientific
~~~

The mathematically expected value is 75. Redis normalizes formatting when writing the result back: do not expect `GET` to preserve the literal text formatting `1e2` that was passed in. If an application needs to preserve the **original input formatting string**, store that string separately from the computed value.

### 2.2. Comparing Numeric Increment Commands

| Command | Data Updated | Input & Calculation | Typical Use Cases |
|---|---|---|---|
| `INCR key` | String | Adds 1 to signed integer | Page views, counters |
| `DECR key` | String | Subtracts 1 from signed integer | Decrementing counts |
| `INCRBY key n` | String | Adds an integer amount | Batch counts, whole units |
| `DECRBY key n` | String | Subtracts an integer amount | Subtracting whole units |
| `INCRBYFLOAT key x` | String | Adds a floating-point amount | Measurements, fractional updates |
| `HINCRBY hash field n` | One field in a Hash | Increments integer at field | Per-attribute counters within one Hash |
| `HINCRBYFLOAT hash field x` | One field in a Hash | Adds floating-point delta at field | Fractional updates to one attribute |

`INCRBYFLOAT` and `HINCRBYFLOAT` share similar caveats regarding numeric representation and precision, differing in how the data is addressed. You cannot call `INCRBYFLOAT` directly on a Hash; Redis returns a **WRONGTYPE** error.

### 2.3. Which Inputs Are Invalid?

Redis must parse both the existing value and the increment argument as numbers in a syntax accepted by the command. Example:

~~~redis
SET lab:float:bad "hello"
INCRBYFLOAT lab:float:bad 0.5
~~~

The second command fails with an error because the existing String is not a valid floating-point number. If the key holds a List, Hash, Set, or Sorted Set, the error is `WRONGTYPE`. If the operation produces a non-finite result (such as infinity or NaN), Redis rejects it rather than storing an invalid floating-point value.

**Do not rely on Redis coercing arbitrary strings into numbers.** Strings such as `"12 kg"` or `"1,25"` with locale decimal commas are not valid floating-point inputs for this command. At the protocol level, numeric values must follow Redis's expected format, typically using a dot as the decimal separator.

When a call fails due to invalid data or a non-finite result, the application must handle the error and never assume the counter incremented successfully.

## 3. Stored as a String, Yet Not "String Concatenation"

`SET lab:float:score 12.5` stores the contents of a String. When `INCRBYFLOAT ... 0.25` runs, Redis does not append `"0.25"` onto `"12.5"`; Redis **parses both numeric strings**, performs floating-point addition, and stores the formatted string representation back.

~~~mermaid
flowchart LR
  A["Existing String: '12.5'"] --> C["Parse as number"]
  B["increment: '0.25'"] --> C
  C --> D["Floating-point addition"]
  D --> E["Format result as text"]
  E --> F[("Redis String: '12.75'")]
~~~

Points to distinguish:

- **Protocol input/output:** Redis accepts byte/text arguments and returns a string-formatted result.
- **Internal arithmetic:** Redis uses floating-point arithmetic, not an arbitrary-precision decimal engine.
- **Stored value:** after incrementing, the value remains a Redis String readable via `GET`.

Therefore, a Java client can receive the text reply and parse it into `BigDecimal`; that `BigDecimal` only represents **the exact digits returned by Redis** and cannot recover any precision already lost during Redis's internal floating-point arithmetic.

## 4. Why Can Decimals Lose Precision in Computers?

### 4.1. Binary Cannot Represent Every Decimal Fraction Exactly

The fraction 1/2 has a finite representation in binary: `0.1₂`. However, 1/10 has no finite binary representation because its denominator contains a factor of 5. Binary floating-point formats must **round** 1/10 to the nearest representable value.

This is why:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b);        // Typically prints 0.30000000000000004
System.out.println(a + b == 0.3); // false with Java double
~~~

Standard Java `double` follows 64-bit binary floating-point format. **This illustrates Java behavior and is not a promise that Redis returns the exact string `0.30000000000000004`.** Redis can differ in internal precision and output formatting.

Redis uses floating-point arithmetic and converts the result back to a decimal string. Finite precision means you should never treat `INCRBYFLOAT` as **exact decimal addition**, even when small test outputs look clean.

### 4.2. Two Very Different Meanings of "Exact"

Consider a counter calling `INCRBYFLOAT key 0.1` repeatedly:

- **Atomicity:** each command executes in Redis as an isolated value update, preventing lost updates caused by two clients naively reading and overwriting each other.
- **Numerical accuracy:** the stored value can drift slightly from the ideal mathematical decimal sum due to representation and rounding.

Atomicity does not eliminate rounding error. Conversely, exact `BigDecimal` addition in application code does not prevent race conditions if two instances both read and `SET`.

### 4.3. Cumulative Error and Addition Order

Factors affecting the result when summing many floats:

1. **Input rounding:** a decimal value may not be exact in binary representation.
2. **Post-addition rounding:** internal results also have finite precision.
3. **Conversion back to string:** the result is formatted to a finite number of digits for storage.
4. **Re-reading and continuing:** the string is parsed again on the next update.
5. **Addition order:** floating-point addition is not strictly associative under rounding, especially when adding tiny increments to a very large magnitude.

Conceptual example:

~~~text
Case A: ((large value + tiny number) + tiny number) ...
Case B: (large value + (tiny number + tiny number)) ...
~~~

In exact arithmetic, both groupings are identical. Under finite floating-point precision, tiny deltas can be absorbed when added to a sufficiently large value. Consequently, two systems summing the same numbers in different orders can diverge without any network or concurrency bug.

**Do not assume a universal error bound like "always within 0.00000001" for every command.** Error depends on operand magnitudes, operation count, summation order, internal precision, formatting, and platform specifics.

## 5. Magnitude, Significant Digits, and Arithmetic Limits

### 5.1. Precision Differs from Value Range

A floating-point format can approximate very large or very small numbers, yet **cannot retain infinitely many significant digits**. Finite precision widens the gap between consecutive representable values as numbers grow larger.

Java `double`-specific example:

~~~java
double large = 9_007_199_254_740_992d; // 2^53
System.out.println(large + 1 == large); // true
~~~

At that scale, `double` can no longer distinguish consecutive integers. However, **do not treat Java `double`'s `2^53` threshold as a fixed precision boundary for Redis `INCRBYFLOAT`**, because Redis uses its own internal computation whose exact behavior can vary by platform.

When an application needs exact event counts, integer operations like `INCRBY` are a better fit up to the supported integer ceiling. Redis uses **64-bit signed integers** for integer increments; exceeding the range raises an error rather than silently wrapping around.

64-bit signed integer range:

~~~text
Min = -9,223,372,036,854,775,808
Max =  9,223,372,036,854,775,807
~~~

This is the **integer value limit** for commands such as `INCRBY`, not the maximum byte size of a Redis String. A Redis String can hold text much longer than the digit string of a valid integer.

### 5.2. Non-Finite Values and Overflowing Numbers

From the application side, floating-point values can exceed calculation bounds or become non-finite. Redis rejects `INCRBYFLOAT` results that yield NaN or infinity. Just because a string looks like "a number" does not mean Redis can process it cleanly.

In Java, validate inputs before calling Redis, for example:

~~~java
double delta = computeDelta();

if (!Double.isFinite(delta)) {
    throw new IllegalArgumentException("Increment must be finite");
}
~~~

Application-side validation catches bad values early; the server still validates commands too. For user-supplied payloads, also apply business bounds (e.g., a single score adjustment cannot exceed 100) and validate types, units, digit precision, and update authorization.

### 5.3. Do Not Equate String Length with Numeric Precision

~~~redis
SET lab:float:display "000012.5000"
STRLEN lab:float:display
INCRBYFLOAT lab:float:display 0.5
GET lab:float:display
STRLEN lab:float:display
~~~

`STRLEN` measures **bytes of the stored string**, not mathematical precision. Once `INCRBYFLOAT` computes and stores the result, Redis may normalize formatting—such as stripping unnecessary trailing or leading zeros. Therefore, string length can change even for simple arithmetic.

If business output must display `13.00` with exactly two decimal places, store the numeric value using an appropriate model and **format at presentation time**. Never rely on the string returned by `INCRBYFLOAT` as invoice or financial-report formatting.

## 6. TTL and Lifecycle of a Floating-Point Counter

`INCRBYFLOAT` updates an existing String; this increment command **does not automatically set an expiration**. If the key already has a TTL, the key's expiration is preserved on increment. If the key did not exist and is created by the first increment, the new key **has no TTL** until the application explicitly assigns one.

Practice:

~~~redis
SET lab:float:ttl 1.25 EX 120
TTL lab:float:ttl
INCRBYFLOAT lab:float:ttl 0.5
TTL lab:float:ttl
GET lab:float:ttl
~~~

The expected `GET` result is `1.75`; the second `TTL` continues counting down from the original expiration rather than resetting to 120 seconds.

Contrast with a nonexistent key:

~~~redis
DEL lab:float:no-ttl
INCRBYFLOAT lab:float:no-ttl 0.5
TTL lab:float:no-ttl
~~~

`TTL` returns `-1` when a key exists without an expiration and `-2` when the key does not exist. `TTL` reports **seconds**, whereas `PTTL` reports **milliseconds**.

### 6.1. Avoiding the "Counter Should Expire But Lives Forever" Bug

Suppose an app accumulates measurements into a 5-minute window and expects the key to expire automatically. If it executes:

~~~redis
INCRBYFLOAT metrics:temp:window:123 0.1
EXPIRE metrics:temp:window:123 300
~~~

Every call to `EXPIRE` **pushes the window out by another 5 minutes**. Moreover, if the app completes `INCRBYFLOAT` on a new key and disconnects before `EXPIRE`, the key can remain without a TTL. Two separate commands do not form one atomic operation.

How to handle this depends on requirements:

- For a **fixed window**, encode the window identifier in the key name and set expiration relative to the window end or defined retention margin.
- For a **sliding window**, refreshing TTL may be intentional, provided that semantics are documented explicitly.
- When **incrementing and setting TTL must be atomic**, use a short Redis script or an appropriate transaction/CAS design, and test the newly-created-key path.
- When measurements are durable business data, cache TTL never substitutes for an authoritative backing store.

On Redis versions supporting `EXPIRE key 300 NX`, `NX` sets a TTL only when the key has no expiration; however, it remains a separate command after `INCRBYFLOAT`, so it does not by itself eliminate the failure gap if the application crashes between the two commands.

## 7. Atomicity, Concurrency, and Idempotency

### 7.1. Why Prefer Increment Commands Over GET + SET?

Suppose two clients update the same key concurrently:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET counter
    R-->>A: "5"
    B->>R: GET counter
    R-->>B: "5"
    A->>R: SET counter "5.5"
    B->>R: SET counter "5.25"
    Note over R: A's update is overwritten
~~~

This is a **lost update**: both clients read the old value and computed in application code. Replacing it with:

~~~redis
INCRBYFLOAT lab:float:shared 0.5
INCRBYFLOAT lab:float:shared 0.25
~~~

lets Redis execute each command atomically. The two commands may run in either order, with no read–write window inside either command for another client to interleave.

**Limitation:** atomicity here applies to **one command on one key**; it does not establish transactions with external databases, enforce business preconditions, or turn floating-point addition into exact decimal arithmetic.

### 7.2. Retrying After a Timeout Can Add Twice

Suppose `INCRBYFLOAT key 0.5` is sent, Redis executes it successfully, and the reply is lost on the network. The Java client times out and retries. Redis adds **another 0.5** because increment commands are not idempotent.

~~~text
App -> Redis: INCRBYFLOAT key 0.5
Redis: added 0.5
Network: reply lost
App: retries same command
Redis: adds 0.5 again
~~~

For metrics tolerant of occasional duplicate counts, at-least-once delivery may suffice. For events that must apply strictly once, assign a business event ID and implement atomic deduplication (such as a script checking processed IDs before updating) or use an authoritative transactional store.

**Do not confuse "atomic increment" with "exactly-once processing."** Numeric precision and idempotency are independent problems, both requiring deliberate design in counters.

### 7.3. Replication and AOF

To prevent floating-point arithmetic discrepancies across Redis instances, Redis commonly propagates/logs the effect of `INCRBYFLOAT` as a **`SET` with the computed value** in the replication stream and Append Only File. This ensures replicas and AOF replays do not re-execute floating-point additions that might diverge internally.

This mechanism aids replication consistency, yet **does not make the primary's computed float value exact in decimal** and does not guarantee durability against all crash scenarios. Durability depends on RDB/AOF configuration, fsync settings, replication, failover, and reply timing.

## 8. When Is INCRBYFLOAT an Appropriate Choice?

| Use Case | Use INCRBYFLOAT? | Rationale |
|---|---|---|
| Adjusting a threshold or score where tiny error is acceptable | Potentially yes | Needs atomic addition without strict exact-decimal requirements |
| Temporary aggregation of temperature/sensor deltas | Potentially yes | Document error tolerance and verification; recompute from raw data if needed |
| Page view or order count counters | Usually use `INCR` or `INCRBY` | Whole counts are exact and overflow is straightforward to bound |
| Account balances, refunds, revenue splits | Avoid binary floats | Require exact decimals, rounding policies, and audit trails |
| Whole-unit inventory counts | Use `INCRBY` or transactional DB | Avoid fractional inaccuracies |
| Temporary weights or scores | Potentially yes | Define acceptable precision and comparison tolerances |
| Percentages displayed to 2 decimal places | Depends on domain | Clarify whether approximate metrics or exact financial figures |

**Selection rule:** when small floating-point error is tolerable and data represents approximate measurements, `INCRBYFLOAT` can be convenient. Whenever every smallest unit must be preserved exactly, use **integers in the smallest unit** or a proper decimal/transactional system.

## 9. Fixed-Point: Using Integers for Exact Decimals

### 9.1. Core Idea

Instead of storing `12.34` currency units and adding `0.01` with floats, convert values into **minor units**:

~~~text
12.34 units = 1,234 minor units (scale = 100)
Adding 0.01 units = adding 1 minor unit

INCRBY balance:minor 1
~~~

Redis adds only integers. When reading for display:

~~~text
1,235 minor units / 100 = 12.35 units
~~~

As long as integers do not overflow and scaling conventions stay consistent, additions in minor units are **exact**. Scale selection depends on the domain: currencies may require 2 or 3 decimal places depending on currency; loyalty points or weights may require different scales.

### 9.2. Redis CLI Example

~~~redis
DEL lab:money:balance-cents
SET lab:money:balance-cents 1234
INCRBY lab:money:balance-cents 1
INCRBY lab:money:balance-cents -50
GET lab:money:balance-cents
~~~

The final value is `1185` minor units, representing `11.85` units at scale 100. Never embed decimal points in the Redis String; convert only at the agreed presentation or business-logic boundary.

### 9.3. Java `BigDecimal` + Redis `INCRBY`

Java example using Jedis and `BigDecimal` to convert decimal deltas into exact integers:

~~~java
import java.math.BigDecimal;
import redis.clients.jedis.Jedis;

public class FixedPointCounter {
    static long toMinorUnits(String decimalAmount) {
        BigDecimal amount = new BigDecimal(decimalAmount);
        return amount.movePointRight(2).longValueExact();
    }

    public static void main(String[] args) {
        long delta = toMinorUnits("12.34");  // 1_234 minor units

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            long result = jedis.incrBy("lab:money:balance-cents", delta);
            BigDecimal displayed =
                BigDecimal.valueOf(result, 2); // Scale 2, e.g., 12.34
            System.out.println(displayed.toPlainString());
        }
    }
}
~~~

Key highlights:

- Construct `new BigDecimal("12.34")` from a **decimal string**, avoiding Java `double` before exact monetary math.
- `movePointRight(2)` shifts to minor units, and `longValueExact()` rejects residual fractions or `long` overflow.
- `INCRBY` enforces 64-bit signed integer bounds; Redis returns an error on overflow.
- `BigDecimal.valueOf(result, 2)` restores scale 2 from the integer read back for display.
- This demo assumes loopback Redis with write access. Real monetary transactions also require an authoritative source of truth, balance preconditions, transaction logs, deduplication, and concurrency control; a lone Redis counter is not a financial ledger.

### 9.4. Common Fixed-Point Mistakes

1. **Inconsistent scale:** one service writes cents while another assumes whole dollars/dong, creating a 100x error.
2. **Silent input rounding:** converting `"12.345"` to scale 2 without an explicit rounding policy. Decide whether to reject or round under approved rules.
3. **Integer overflow:** huge cumulative totals or quantities × 100/1000 overflowing `long`.
4. **Changing scale without versioning keys:** old and new records interpreted under conflicting units. When migrating from cents to thousandths, version schemas/keys and plan migration.
5. **Integer division on display:** `1235 / 100` evaluates to `12` in integer division, truncating decimals.

A descriptive key like `billing:balance:cents:v1` helps prevent unit confusion; still, key names alone are not a full data contract—document schemas in application code too.

## 10. What If Exact Decimals Are Needed Without Fixed-Point?

Some domains require arbitrary decimal places or per-record scales. Options include:

- **Java `BigDecimal` with decimal Strings:** store normalized decimal strings, parse with `BigDecimal`, compute using explicit `MathContext`/`RoundingMode`. Protect multi-writer updates with optimistic concurrency (`WATCH`/`MULTI`/`EXEC`), a properly designed script, or run arithmetic in a database supporting `DECIMAL`.
- **Store numbers using domain-appropriate integer units:** pick a business scale or separate integer and scale metadata while checking range and complexity.
- **Dedicated transactional datastore:** for ledgers, payments, or ACID-critical records, prefer an RDBMS with `DECIMAL` and transactions, using Redis as a cache or secondary index.

Do not try to "fix" `INCRBYFLOAT` by rounding its reply after **each addition** and writing it back via `SET` if doing so breaks atomicity or introduces drift from inconsistent rounding strategies. Apply rounding strictly according to business rules—per event, per settlement period, or at display—never arbitrarily.

## 11. Using a Java Redis Client for Floating-Point Increments

With Jedis, a simple increment looks like:

~~~java
import redis.clients.jedis.Jedis;

public class FloatMetricExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String key = "lab:metric:temperature-adjustment";

            double result = jedis.incrByFloat(key, 0.25d);
            String stored = jedis.get(key);

            System.out.println("Client value: " + result);
            System.out.println("Redis String: " + stored);
        }
    }
}
~~~

This example uses `0.25` (1/4) because it has an exact finite binary representation, keeping the demo straightforward. Because this library overload returns Java `double`, avoid relying on `double` wherever exact decimal precision rules apply.

When using Spring Data Redis or Lettuce, verify how serializers/codecs encode Numbers, Strings, binary payloads, and command replies. Two apps sharing Redis with incompatible serializers can trigger format errors where `INCRBYFLOAT` rejects existing values.

**Encoding note:** Redis Strings store raw bytes. Numeric increment commands require values to parse as valid numeric representations—not binary-serialized Java objects, JSON objects, or compressed payloads.

## 12. Observing and Diagnosing Floating-Point Values in Redis

### 12.1. Do Not Inspect Displayed Values Alone

When a counter appears "off by a few digits," check:

1. Was the original input a **decimal string**, Java `double`, or minor integer units?
2. Did any conversion, rounding, or formatting happen in the Java client, API gateway, or UI?
3. Was every event applied once, or retried/double-added after a timeout?
4. Are multiple producers adding **different units** to the same key?
5. Do update frequency and value magnitudes make cumulative drift significant?
6. Does the key have an appropriate TTL, or was it unexpectedly deleted, recreated, or reset?

Lab inspection commands:

~~~redis
TYPE lab:float:score
GET lab:float:score
STRLEN lab:float:score
TTL lab:float:score
~~~

`TYPE` reports the Redis type, `GET` returns the stored text, `STRLEN` returns its byte length, and `TTL` reports expiration state. None of these commands by themselves prove mathematical accuracy against the **authoritative source data**.

### 12.2. When Performance Issues Arise

`INCRBYFLOAT` is normally lightweight on a single String, yet Redis still receives the request, parses the numbers, updates the key, and writes the reply. At high throughput or with unusual numeric strings, monitor overall Redis load, p95/p99 latency, and error rates.

Diagnostic commands when authorized:

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
~~~

`INFO commandstats` reports execution time statistics per command family. `SLOWLOG` captures commands exceeding the server-side execution threshold, excluding client pool waits and network latency. For ultra-high-frequency counters, consider sharding or batching if business rules permit, always weighing precision and synchronization trade-offs.

### 12.3. Precision Drift vs. Lost/Duplicated Events?

Two symptoms can look similar yet stem from completely different causes:

| Symptom | Suspect | Investigation Direction |
|---|---|---|
| Total off by tiny fractional digits | Floating-point representation/formatting error | Compare against exact decimal calculation from raw inputs |
| Total off by exact multiples of an increment | Duplicate retries or dropped events | Compare event IDs, logs, consumer acks, and deduplication |
| Total drops back near 0 | Key expired (TTL), deleted, or evicted | Check TTL, eviction stats, and key namespaces |
| Total off by factor of 100 or 1000 | Scale mismatch (cents vs. milli-units) | Verify schema and units between producers and consumers |
| Command returns an error | Non-numeric value, WRONGTYPE, overflow/NaN/Inf | Read exact error message and inspect key type/value |
| Different totals under different addition orders | Floating-point non-associativity | Standardize calculation rules and reconcile against source data |

## 13. Verifiable Practice Exercises

Run on a Redis instance **dedicated to learning**, using the `lab:float:` prefix so application keys are untouched. Run via `redis-cli` using the host and port for your environment.

### Exercise 1 — Create, Increment, Decrement, and Inspect Type

~~~redis
DEL lab:float:practice
INCRBYFLOAT lab:float:practice 1.25
INCRBYFLOAT lab:float:practice 0.5
INCRBYFLOAT lab:float:practice -0.75
GET lab:float:practice
TYPE lab:float:practice
~~~

**Questions:** What is the final value? Why does `TYPE` return `string` despite performing numeric additions? If you change the last `increment` to `-3`, what result do you predict?

### Exercise 2 — Observing String Length and TTL

~~~redis
SET lab:float:practice-ttl 00012.500 EX 120
STRLEN lab:float:practice-ttl
TTL lab:float:practice-ttl
INCRBYFLOAT lab:float:practice-ttl 0.5
GET lab:float:practice-ttl
STRLEN lab:float:practice-ttl
TTL lab:float:practice-ttl
~~~

**Questions:** Why did the String length change? Did the TTL reset to 120 seconds? Explain the distinction between **string representation** and **numeric value**.

### Exercise 3 — Identifying Invalid Data

~~~redis
SET lab:float:practice-error "not-a-number"
INCRBYFLOAT lab:float:practice-error 1.5
GET lab:float:practice-error
~~~

**Questions:** How does the server respond? Why should the application not swallow the error and return a default `0`?

### Exercise 4 — Comparing Decimal vs. Floating-Point in Java

Write Java code adding `0.1` exactly 1,000 times in two ways:

~~~java
import java.math.BigDecimal;

double binarySum = 0.0;
BigDecimal decimalSum = BigDecimal.ZERO;
for (int i = 0; i < 1_000; i++) {
    binarySum += 0.1;
    decimalSum = decimalSum.add(new BigDecimal("0.1"));
}
System.out.println("double: " + binarySum);
System.out.println("BigDecimal: " + decimalSum.toPlainString());
~~~

**Questions:** Which output shows the exact decimal sum `100.0`? Why can't Redis's formatted string output serve as proof that all internal additions were completely exact?

### Exercise 5 — Designing a Minor-Unit Counter

A billing system charges `0.035` units per call. Determine a scale sufficient to store each call exactly, convert the delta to `long`, execute `INCRBY`, and format the output. Describe how to detect overflow, manage scale changes, and decide when a transactional database must replace a Redis counter.

### Exercise 6 — Retries and Idempotency

Suppose a consumer receives event `sensor-123/event-456` with delta `0.25`; the client executes `INCRBYFLOAT` successfully but times out before receiving the reply. Explain the consequence of retrying and design an applied-event marker ensuring the marker and addition are coordinated atomically per system requirements.

## 14. Self-Check Questions

1. If a key does not exist, what value does `INCRBYFLOAT key -1.5` create?
2. What is the structural difference between `INCRBYFLOAT` and `HINCRBYFLOAT` in Redis?
3. Why can `0.1 + 0.2` fail to equal `0.3` in binary floating point?
4. What does the atomicity of `INCRBYFLOAT` guarantee, and what does it not guarantee?
5. After `INCRBYFLOAT`, why does `GET` still return a String? Why doesn't `STRLEN` reflect mathematical precision?
6. When `INCRBYFLOAT` creates a new key, does Redis assign a TTL automatically?
7. Distinguish the symptoms of decimal rounding drift from duplicate retries.
8. Why use `BigDecimal("12.34")` and `INCRBY` in minor units for monetary amounts?
9. What risk does the 64-bit signed integer range pose for large fixed-point scales?
10. Why does propagating `INCRBYFLOAT` results in replication/AOF as computed values not imply exact decimal arithmetic?

**Key takeaway:** `INCRBYFLOAT` enables **atomic floating-point additions** in Redis, yet it does not turn binary floating-point numbers into infinitely exact decimals. Always distinguish **representation, precision, atomicity, idempotency, and TTL**; for money or quantities requiring strict decimal accuracy, prefer scaled integers or a proper decimal/transactional system.
