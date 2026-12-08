# Overflow Modes in BITFIELD

Redis can treat a String as a bit array and read, write, increment, or decrement **fixed-width integers** inside that String. The `BITFIELD` command is useful when packing many small counters, device statuses, or component metrics into few bytes. However, a 4-bit counter cannot hold endlessly growing values: once it hits its representable limit, addition triggers **overflow** or **underflow**.

Redis lets you control that behavior with `OVERFLOW WRAP`, `OVERFLOW SAT`, and `OVERFLOW FAIL`. Picking the wrong mode can cause a counter to wrap back to 0, turn unexpectedly negative, or reject an update silently if the application misses it. This lesson belongs to the **Bitmaps and Bitfields** chapter of the Redis module, focusing on command semantics, boundary math, practical examples, and concurrent Java application design.

## 1. Learning Objectives

After this lesson, you will be able to:

- Determine the value ranges of signed `iN` and unsigned `uN` fields.
- Explain `WRAP`, `SAT`, and `FAIL` modes when a result exceeds the representable range.
- Predict exact outcomes of `BITFIELD ... INCRBY` with positive, negative, and zero increments.
- Distinguish return values of `GET`, `SET`, and `INCRBY`; handle `nil` at the right positions in multi-operation replies.
- Understand the scope of `OVERFLOW` inside a command with multiple subcommands.
- Select the right mode for cyclic counters, clamped gauges, and states requiring explicit rejection.
- Identify constraints around concurrency, retries, TTL, bit widths, memory, and testing when using `BITFIELD`.

## 2. A Bitfield Is an Integer Stored Inside Part of a String

`BITFIELD` does not introduce a new Redis key type. Data still resides in a **Redis String**, while the application interprets slices of bits as one or more integer fields.

For example, an 8-bit byte can be read as one unsigned `u8` field or split into two `u4` fields:

```text
Redis key: demo:bitfield:flags      Redis type: string

One byte:
Bit index:      0 1 2 3   4 5 6 7
              ┌─────────┬─────────┐
Bit pattern:  │  1 1 1 1 │ 0 0 1 0 │
              └─────────┴─────────┘
Field u4 #0:       15
Field u4 #1:                 2

Same 8 bits read as one u8: 242
```

Redis numbers bits starting from **the most significant bit of the first byte** as offset `0`. Consequently, bit layout matters whenever fields of different widths and offsets are mixed. Schema designers must explicitly specify width, signedness, and offset for every field; Redis stores no field schema metadata.

### 2.1. Basic Syntax

```redis
BITFIELD key GET encoding offset
BITFIELD key SET encoding offset value
BITFIELD key INCRBY encoding offset increment
```

| Subcommand | Function | Return value of subcommand |
| --- | --- | --- |
| `GET` | Read integer at the specified bit range | Current value |
| `SET` | Write integer into the bit range | **Value prior to the write** |
| `INCRBY` | Add signed integer to the field | **New value after addition**, if applied |
| `OVERFLOW` | Set overflow policy for subsequent `SET`/`INCRBY` | **Produces no separate reply element** |

A single `BITFIELD` call can contain multiple subcommands, executed sequentially by Redis within that command. The response is typically **an array**, with one element per `GET`, `SET`, or `INCRBY` in order of appearance.

Example:

```redis
DEL demo:bitfield:basic
BITFIELD demo:bitfield:basic SET u8 0 12 GET u8 0 INCRBY u8 0 3
```

Expected output:

```text
1) (integer) 0     # SET returns old value, initially 0
2) (integer) 12    # GET returns value after SET
3) (integer) 15    # INCRBY returns new value
```

If the key does not exist yet, unwritten bits evaluate to `0` on read. When `SET` or `INCRBY` touches bits past the current String length, Redis extends the String and pads intermediate bits with `0`.

### 2.2. `uN` and `iN`

- `uN`: **unsigned** integer of `N` bits.
- `iN`: **signed** integer of `N` bits using **two's complement**.

Common encodings include `u1`, `u4`, `u8`, `u16`, `u32`, `i8`, `i16`, `i32`, and `i64`. `BITFIELD` supports signed widths from 1 to 64 bits and unsigned widths from 1 to **63 bits**; `u64` is not supported in the command's integer reply protocol.

A `u8` field and an `i8` field span the same number of bits but interpret the highest bit differently:

```text
Bit pattern: 11111111

GET u8 0  → 255
GET i8 0  → -1
```

When picking an overflow mode, consider **both bit width and signedness**, not just the numeric value prior to update.

### 2.3. Bit Offsets vs. Field-Index Offsets

```redis
BITFIELD demo:offset SET u4 0 7 SET u4 4 2
BITFIELD demo:offset GET u4 #0 GET u4 #1
```

Offsets `0` and `4` in the first command are absolute bit positions. Meanwhile, `#0` and `#1` in the second command resolve to `0 × 4 = 0` and `1 × 4 = 4` because the field width is 4 bits.

**`#n` is not bit position n:** it is a field index multiplied by the encoding width. Changing `u4` to `u8` while keeping `#1` shifts the target from bit 4 to bit 8, reading or overwriting the wrong region.

## 3. When Do Overflow and Underflow Occur?

A fixed-width field can represent only a finite numeric interval.

For `N` bits:

\[
\operatorname{uN}: 0 \le x \le 2^N-1
\]

\[
\operatorname{iN}: -2^{N-1} \le x \le 2^{N-1}-1
\]

| Encoding | Bit count | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `u2` | 2 | 0 | 3 |
| `u4` | 4 | 0 | 15 |
| `u8` | 8 | 0 | 255 |
| `i4` | 4 | -8 | 7 |
| `i8` | 8 | -128 | 127 |
| `i16` | 16 | -32768 | 32767 |

**Overflow** occurs when the mathematical result exceeds the maximum value. **Underflow** occurs when the mathematical result falls below the minimum value.

Examples:

- `u4: 15 + 1 = 16`: overflow, because `16` is outside `[0, 15]`.
- `u4: 0 - 1 = -1`: underflow, because unsigned fields cannot hold negative numbers.
- `i8: 127 + 1 = 128`: overflow, because the upper bound is `127`.
- `i8: -128 - 1 = -129`: underflow, because the lower bound is `-128`.
- `i8: -10 + 20 = 10`: **no overflow**, because the result stays within `[-128,127]`.

This check applies to the **mathematical result** before deciding what value to store. The `OVERFLOW` policy defines what happens when that result falls outside the domain.

## 4. Overview of the Three Overflow Modes

```redis
BITFIELD key OVERFLOW WRAP INCRBY u8 0 1
BITFIELD key OVERFLOW SAT INCRBY u8 0 1
BITFIELD key OVERFLOW FAIL INCRBY u8 0 1
```

Suppose a `u8` field starts at `255`. The three commands above represent **three alternative scenarios**, requiring the initial data to be reset before testing each one:

| Mode | Adding `255 + 1` to `u8` | `INCRBY` reply | Stored value |
| --- | --- | --- | --- |
| `WRAP` | Wraps around to start of range | `0` | `0` |
| `SAT` | Clamps at maximum bound | `255` | `255` |
| `FAIL` | Rejects the overflowing update | `nil` | Remains `255` |

For signed `i8` starting at `127` and adding `1`:

| Mode | New value / reply |
| --- | --- |
| `WRAP` | `-128` |
| `SAT` | `127` |
| `FAIL` | `nil`, value remains `127` |

**`WRAP` is the default** whenever no `OVERFLOW` precedes a subcommand inside that `BITFIELD` call. The selected mode is not a permanent setting on the Redis key: it belongs strictly to **that command invocation** and the position of subcommands inside it.

## 5. WRAP: Wrapping Around When Crossing Bounds

`WRAP` retains the lowest `N` bits of the result, corresponding to arithmetic **modulo `2^N`**. For unsigned fields, the result always lies in `[0,2^N-1]`. For signed fields, the same bit pattern is interpreted within the signed range.

### 5.1. WRAP on Unsigned Fields

Consider `u4` with 16 bit patterns representing `0` through `15`:

```text
          +1        +1                 +1
... → 13  →  14  →  15  ─────────────→   0  →  1 ...
                              WRAP
```

Practice:

```redis
DEL demo:wrap:u4
BITFIELD demo:wrap:u4 SET u4 #0 15
BITFIELD demo:wrap:u4 INCRBY u4 #0 1
BITFIELD demo:wrap:u4 GET u4 #0
```

Outputs of the three `BITFIELD` calls respectively:

```text
SET:       [0]   # old value
INCRBY:    [0]   # 15 + 1 wraps to 0
GET:       [0]
```

You do not have to write `OVERFLOW WRAP` since it is the default; however, in tutorials or complex multi-subcommand calls, writing it explicitly avoids confusion:

```redis
BITFIELD demo:wrap:u4 OVERFLOW WRAP INCRBY u4 #0 1
```

Starting again at `0` and subtracting `1`:

```redis
BITFIELD demo:wrap:u4 SET u4 #0 0
BITFIELD demo:wrap:u4 OVERFLOW WRAP INCRBY u4 #0 -1
```

`INCRBY` returns `15`, showing that underflow wraps around to the opposite end too.

Mathematically, for `uN`:

\[
\operatorname{WRAP}_{uN}(x) = x \bmod 2^N
\]

This notation uses the **non-negative remainder** in `[0,2^N-1]`. For `u4`: `16 mod 16 = 0` and `(-1) mod 16 = 15`. **The modulus must be `2^N`, not `2^N-1`.**

### 5.2. WRAP on Signed Fields

For `i8`, the range is `[-128,127]`:

```redis
DEL demo:wrap:i8
BITFIELD demo:wrap:i8 SET i8 #0 127
BITFIELD demo:wrap:i8 OVERFLOW WRAP INCRBY i8 #0 1
BITFIELD demo:wrap:i8 GET i8 #0
```

Both `INCRBY` and `GET` return `-128`. Adding 1 to the 8-bit pattern for `127` (`01111111`) produces `10000000`, which under signed two's complement represents `-128`.

Underflow case:

```redis
BITFIELD demo:wrap:i8 SET i8 #0 -128
BITFIELD demo:wrap:i8 OVERFLOW WRAP INCRBY i8 #0 -1
```

The result is `127`. Thus:

```text
i8: ... 125, 126, 127, -128, -127, ...
i8: ... -126, -127, -128, 127, 126, ...
```

`WRAP` makes sense for **cyclic counters** where wrap-around is intended by design, such as sequence numbers in a fixed-size ring. However, it is dangerous for balances, remaining quotas, capacity metrics, or business counters that must never jump abruptly.

### 5.3. WRAP with Large Increments

`WRAP` does not apply only when stepping past a boundary by 1. For `u4`:

```text
Old value: 14
Increment: 20
Mathematical result: 34
34 mod 16 = 2
New value under WRAP: 2
```

Do not compute addition in Java, cast to `byte`, and treat that as a general guarantee: Redis field widths can be 3, 5, 12, or 63 bits, whereas Java primitives follow their own fixed widths and casting rules.

## 6. SAT: Clamping at Minimum or Maximum Bounds

`SAT` stands for *saturation*. When a result exceeds the range, Redis **stores the nearest boundary value**:

\[
\operatorname{SAT}(x) =
\min(\max(x,\mathrm{min}),\mathrm{max})
\]

### 6.1. Unsigned Upper Bound

```redis
DEL demo:sat:u8
BITFIELD demo:sat:u8 SET u8 #0 250
BITFIELD demo:sat:u8 OVERFLOW SAT INCRBY u8 #0 20
BITFIELD demo:sat:u8 GET u8 #0
```

Results:

```text
SET:       [0]
INCRBY:    [255]
GET:       [255]
```

Because `250 + 20 = 270` exceeds the maximum `255`, Redis clamps the value at `255`. Incrementing by `1` again under `SAT` still yields `255`; there is no wrap-around to `0`.

### 6.2. Unsigned Underflow

```redis
BITFIELD demo:sat:u8 SET u8 #0 3
BITFIELD demo:sat:u8 OVERFLOW SAT INCRBY u8 #0 -10
BITFIELD demo:sat:u8 GET u8 #0
```

`INCRBY` returns `0` and the subsequent `GET` returns `0`. Redis clamps at `u8`'s lower bound instead of wrapping to `249` as `WRAP` would.

### 6.3. SAT on Signed Fields

```redis
DEL demo:sat:i8
BITFIELD demo:sat:i8 SET i8 #0 120
BITFIELD demo:sat:i8 OVERFLOW SAT INCRBY i8 #0 20
BITFIELD demo:sat:i8 GET i8 #0
```

`120 + 20 = 140` exceeds `127`, so the result is `127`.

```redis
BITFIELD demo:sat:i8 SET i8 #0 -120
BITFIELD demo:sat:i8 OVERFLOW SAT INCRBY i8 #0 -20
BITFIELD demo:sat:i8 GET i8 #0
```

`-120 - 20 = -140` falls below `-128`, so the result is `-128`.

### 6.4. When Should SAT Be Used?

`SAT` is appropriate when a value represents a quantity with **valid floor/ceiling bounds** and clamping aligns with business rules:

- Screen brightness from `0` to `255`.
- Alert severity level from `0` to `7`.
- A "max 15" counter when you only need to know the threshold was reached.

However, `SAT` **does not separately signal that clamping occurred**. If a `u8` field is already `255` and `INCRBY ... 1` returns `255`, the caller observing `255` cannot tell whether the increment was clamped or the value was already at the ceiling. If the business must detect every attempt to exceed the cap, `FAIL` with explicit reply handling or separate conditional logic is usually better.

## 7. FAIL: Skipping Overflowing Updates and Returning nil

Under `OVERFLOW FAIL`, a `SET` or `INCRBY` whose result falls outside the valid range **does not modify the field**, and its corresponding reply element is `nil` (or `null` in RESP3).

### 7.1. FAIL Example on Unsigned

```redis
DEL demo:fail:u4
BITFIELD demo:fail:u4 SET u4 #0 15
BITFIELD demo:fail:u4 OVERFLOW FAIL INCRBY u4 #0 1
BITFIELD demo:fail:u4 GET u4 #0
```

Results:

```text
SET:       [0]
INCRBY:    [(nil)]
GET:       [15]
```

`FAIL` neither wraps `15` to `0` nor clamps and returns `15` like `SAT`: it **rejects the overflowing subcommand individually**, leaves the field unchanged, and returns `nil` in the reply array.

### 7.2. FAIL Example on Signed

```redis
DEL demo:fail:i8
BITFIELD demo:fail:i8 SET i8 #0 -128
BITFIELD demo:fail:i8 OVERFLOW FAIL INCRBY i8 #0 -1
BITFIELD demo:fail:i8 GET i8 #0
```

`INCRBY` returns `nil`; `GET` still returns `-128`.

### 7.3. Valid Additions Still Execute

`FAIL` **does not reject all increments**:

```redis
BITFIELD demo:fail:u4 OVERFLOW FAIL INCRBY u4 #0 -2
BITFIELD demo:fail:u4 GET u4 #0
```

Assuming the value was still `15`, subtracting `2` stays in bounds, so it returns `13` and stores `13`. `FAIL` only differs from `WRAP`/`SAT` when a result genuinely falls outside the representable range.

### 7.4. A nil Element Does Not Fail the Whole Command

Consider a call containing three subcommands:

```redis
DEL demo:fail:batch
BITFIELD demo:fail:batch SET u4 #0 15 SET u4 #1 3
BITFIELD demo:fail:batch OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0 INCRBY u4 #1 2
```

Reply **of the second BITFIELD call**:

```text
1) (nil)          # #0: 15 + 1 exceeds ceiling, not written
2) (integer) 15   # GET #0: still 15
3) (integer) 5    # #1: 3 + 2 is valid, written
```

Two lessons follow:

1. `OVERFLOW FAIL` **does not abort the entire command** when one subcommand overflows. Remaining subcommands still run and can write data.
2. Callers must inspect **every element position in the returned array**; merely checking "Redis threw no exception" does not guarantee all updates succeeded.

If business rules mandate "either both counters increment or neither increments", the call above **does not enforce that invariant**. Validate all preconditions before performing any write—for example inside a carefully written Lua script or Redis Function.

## 8. What Is the Scope of OVERFLOW?

One `BITFIELD` command can contain multiple `OVERFLOW` clauses. Each `OVERFLOW` affects only **the `SET` and `INCRBY` subcommands that follow it**, up to the next `OVERFLOW` in **the same command call**. It does not affect `GET`, and it is not saved as a "key default mode" for future calls.

### 8.1. Changing Modes Mid-Command

Prepare two 4-bit fields:

```redis
DEL demo:mixed
BITFIELD demo:mixed SET u4 #0 15 SET u4 #1 0
```

Then run:

```redis
BITFIELD demo:mixed OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0 OVERFLOW SAT INCRBY u4 #1 -3 GET u4 #1 OVERFLOW WRAP INCRBY u4 #0 1 GET u4 #0
```

Expected result:

```text
1) (nil)          # FAIL: #0 stays 15
2) (integer) 15   # GET #0
3) (integer) 0    # SAT: #1 was 0, minus 3 clamps at 0
4) (integer) 0    # GET #1
5) (integer) 0    # WRAP: #0 goes from 15 + 1 back to 0
6) (integer) 0    # GET #0 after WRAP
```

Notice **there are no reply elements** for the three `OVERFLOW` keywords themselves.

### 8.2. Mode Does Not Persist Across Calls

```redis
DEL demo:mode-scope
BITFIELD demo:mode-scope SET u4 #0 15
BITFIELD demo:mode-scope OVERFLOW SAT INCRBY u4 #0 1
BITFIELD demo:mode-scope INCRBY u4 #0 1
```

The increment with `SAT` returns `15`. However, **the last call specifies no `OVERFLOW`**, so it reverts to the default `WRAP`: `15 + 1` returns `0`.

In client implementations, never assume an overflow setting persists per connection, pool, or Redis key. Always include the desired policy in **every command call** containing overflow-sensitive operations.

## 9. OVERFLOW Also Applies to SET

An easily overlooked detail: `OVERFLOW` does not apply solely to `INCRBY`. It also governs `SET` whenever the supplied value falls outside the encoding's range.

Suppose a `u4` field only stores `0` through `15`, and we try to write `20`:

| Mode | Value stored in field | `SET` reply |
| --- | --- | --- |
| `WRAP` | `4`, because `20 mod 16 = 4` | **Old value** |
| `SAT` | `15` | **Old value** |
| `FAIL` | Not written; field unchanged | `nil` |

### 9.1. SET with WRAP

```redis
DEL demo:set:wrap
BITFIELD demo:set:wrap OVERFLOW WRAP SET u4 #0 20 GET u4 #0
```

Reply:

```text
1) (integer) 0    # was 0 before SET
2) (integer) 4    # after WRAP, stored value is 4
```

### 9.2. SET with SAT

```redis
DEL demo:set:sat
BITFIELD demo:set:sat OVERFLOW SAT SET u4 #0 20 GET u4 #0
```

Reply:

```text
1) (integer) 0
2) (integer) 15
```

### 9.3. SET with FAIL

```redis
DEL demo:set:fail
BITFIELD demo:set:fail SET u4 #0 3
BITFIELD demo:set:fail OVERFLOW FAIL SET u4 #0 20 GET u4 #0
```

Reply to the second call:

```text
1) (nil)          # write of 20 rejected
2) (integer) 3    # field keeps its old value
```

**Specifically for `SET`, the return value upon success is the old value**, so you cannot verify "wrote 15" simply by checking whether `SET` returned `15`. If you need the post-write value, append a `GET` in the same `BITFIELD` or compute it from the chosen overflow rule.

## 10. Concurrency, Atomicity, and Retry Effects

### 10.1. Multiple Clients Incrementing One Field

When multiple clients send `BITFIELD ... INCRBY u8 #0 1` to **the same Redis primary**, each call executes sequentially on the server. You do not need to fetch "GET old score then SET new score":

```text
Initial state: counter = 10

Client A: BITFIELD key INCRBY u8 #0 1 → 11
Client B: BITFIELD key INCRBY u8 #0 1 → 12

Final result: 12 if both increments ran once,
no other command modified the field, and no write was lost in an outage.
```

`INCRBY` inside `BITFIELD` prevents *lost updates* caused by two clients reading the same old value and overwriting each other. Yet if starting at `255`, concurrent behavior still depends on the overflow policy:

- `WRAP`: wraps around; some increments may return `0`.
- `SAT`: clamps at `255`; multiple increments keep returning `255`.
- `FAIL`: overflowing increments return `nil` and leave the field untouched.

### 10.2. A Single BITFIELD Call with Multiple Subcommands

Redis executes all subcommands of a single `BITFIELD` consecutively with no interleaving from other clients. Thus a call containing `GET`, `INCRBY`, and `GET` observes consistent pre- and post-increment states within that command.

However, if `OVERFLOW FAIL` rejects one subcommand, other subcommands can still take effect. That is why **execution-order atomicity does not equate to full-command rollback on semantic failure**.

### 10.3. Timeouts and Duplicate Execution Risk

Suppose one valid event makes the application increment a counter:

```redis
BITFIELD metrics:counts OVERFLOW FAIL INCRBY u8 #0 1
```

Redis may execute and increment `10 → 11`, while the reply is lost. If the client retries the same command, Redis increments again `11 → 12`. None of `WRAP`, `SAT`, or `FAIL` guarantees **one addition per business event**.

Specifically:

- `WRAP` can wrap around repeatedly.
- `SAT` can mask duplicate counting of the same event once at the cap.
- `FAIL` only prevents **numeric domain overflow**; it does not detect previously processed event IDs.

When exact counts are required, carry a **stable request/event ID** across retries and perform deduplication alongside the write—using a Lua script, Redis Function, or durable source store. Reading the bitfield back after a timeout cannot prove whether your specific increment ran if other clients also update the same field.

## 11. Choosing a Mode by Business Semantics

| Scenario | Mode to consider | Reason |
| --- | --- | --- |
| Cyclic 0–15 counter wrapping back to 0 after 15 | `WRAP` | Wrapping is the intended behavior |
| Screen brightness 0–255 | `SAT` | Never leaves valid range |
| Alert severity index 0–7 | `SAT` or `FAIL` | `SAT` clamps bounds; `FAIL` lets caller detect exceedances |
| Remaining quota that must never go negative | `FAIL`, plus business checks | Avoids `0 - 1` wrapping to `255` |
| Active users in a finite-capacity resource | `FAIL` or atomic check | Needs explicit handling when full |
| Account balances, financial loyalty points | Usually should not rely solely on bitfields | Requires ledger, idempotency, auditing, durability |
| Counter for approximate statistics | Depends on cap meaning and loss tolerance | Define acceptable error and overflow behavior |

`SAT` means "clamp", whereas `FAIL` means "signal that the update was not applied". In many systems enforcing business quotas, **detecting limit breaches** is just as important as keeping values in range.

## 12. Designing Result Checking in Java

Depending on whether you use Jedis, Lettuce, or Spring Data Redis, `BITFIELD` builder methods and reply types vary. At the Redis protocol level, however, the reply remains an ordered list matching `GET`/`SET`/`INCRBY`; under `OVERFLOW FAIL`, **a slot may be null**.

The example below models the Redis client boundary behind a small interface to focus on **null handling**, without tying to an unverified library-specific builder signature:

```java
import java.util.List;
import java.util.Objects;

public final class BoundedCounterService {
    // Concrete adapter sends:
    // BITFIELD key OVERFLOW FAIL INCRBY u8 #0 1
    // and decodes each reply item into Long or null.
    public interface BitfieldGateway {
        List<Long> executeIncrementU8Fail(String key, int fieldIndex, long delta);
    }

    private final BitfieldGateway gateway;

    public BoundedCounterService(BitfieldGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public long incrementOrReject(String key, int fieldIndex) {
        if (fieldIndex < 0) {
            throw new IllegalArgumentException("fieldIndex must be >= 0");
        }

        List<Long> values = gateway.executeIncrementU8Fail(key, fieldIndex, 1);
        if (values == null || values.size() != 1) {
            throw new IllegalStateException("Unexpected BITFIELD response");
        }

        Long updatedValue = values.get(0);
        if (updatedValue == null) {
            throw new IllegalStateException("Counter overflow: update rejected");
        }
        return updatedValue;
    }
}
```

This snippet illustrates the application boundary; to run it, implement the gateway converting `fieldIndex` into `#n`, issuing the Redis command, and mapping replies according to your client version.

Implementation notes:

1. **Never coerce `nil` to `0`.** `0` can be a legitimate field value; `nil` signals an overflowing update was rejected.
2. A reply array may have multiple `nil` positions in a multi-operation call. Preserve indices and order; never filter out nulls before indexing.
3. Never treat `SET`'s return value as the newly written value.
4. Network/timeout exceptions differ from `OVERFLOW FAIL` `nil`; timeouts leave outcome uncertain and require idempotent retry handling.
5. Java `int` and `long` have their own bounds; do not rely on default casts as substitutes for Redis `uN`/`iN` rules.

### 12.1. When Multiple Counters Must Be Checked Together

Suppose you want to increment two fields, but only if **both still have room**. Two `INCRBY` subcommands under `OVERFLOW FAIL` do not enforce "all-or-nothing":

```redis
BITFIELD counters OVERFLOW FAIL INCRBY u4 #0 1 INCRBY u4 #1 1
```

If field `#0` is `15` and `#1` is `10`, the reply is `[nil,11]`: the second field still incremented. To preserve cross-field invariants, check preconditions on both fields **before** writing either within a single server-side execution—for instance, a carefully written Lua script / Redis Function or a more suitable data model.

## 13. TTL, Memory, and Representation Limits

### 13.1. A BITFIELD Key Is Still a String

```redis
BITFIELD demo:ttl:bitfield SET u8 #0 250
EXPIRE demo:ttl:bitfield 600
BITFIELD demo:ttl:bitfield OVERFLOW SAT INCRBY u8 #0 20
TTL demo:ttl:bitfield
TYPE demo:ttl:bitfield
```

Because bitfield data lives in a Redis String, TTL normally applies at **the key level**. Modifying part of a String with `BITFIELD` typically preserves the key's existing TTL; it does not create independent TTLs per integer field. `TYPE` returns `string`.

When the key expires, all bitfields vanish; the next `INCRBY` may create a fresh String treating absent bits as `0`. For historical or business-critical counters, factor TTL, eviction, restarts, and replication into your design.

### 13.2. Large Offsets Can Bloat the String

`BITFIELD` addresses by bit. Calling `SET`/`INCRBY` far past the end of a String forces Redis to allocate memory for the entire gap, padded with `0` bits.

Example illustrating the risk:

```text
BITFIELD key SET u8 #0 1         → needs about 1 byte
BITFIELD key SET u8 #1000000 1   → distant position, may need ~1 MB String
```

This is why arbitrary user IDs must not be used directly as offsets without bounding the domain. For distributed or sparse IDs, consider Hashes, Sorted Sets, sharded keys, or another pattern.

### 13.3. Mixing Encodings Corrupts Interpretation

If the same bit range is written as `u8` and read as `i8`, the numeric value can differ even though the bits stay identical. Changing width from `u4` to `u8` while keeping `#1` also shifts the bit position. **Maintain clear versioning and schemas** for fields inside a String; Redis does not guard against mismatched encodings.

`BITFIELD_RO` (Redis 6.0+) is the read-only variant for `GET`, suited for read-only queries and replica reads. Overflow modes do not apply to `BITFIELD_RO` since it permits neither `SET` nor `INCRBY`.

## 14. Testing the Three Modes Deterministically

Tests should use **separate keys per scenario** or clear/reset initial values to avoid state leaking from earlier cases.

### 14.1. Boundary Matrix for u4

| Old value | Increment | WRAP | SAT | FAIL |
| ---: | ---: | ---: | ---: | --- |
| 14 | 1 | 15 | 15 | 15 |
| 15 | 1 | 0 | 15 | `nil`, stays 15 |
| 0 | -1 | 15 | 0 | `nil`, stays 0 |
| 3 | -2 | 1 | 1 | 1 |
| 14 | 20 | 2 | 15 | `nil`, stays 14 |

`WRAP` values above are computed modulo `16`. `nil` entries show the reply of the overflowing subcommand; to verify stored state stayed unchanged, follow with `GET`.

### 14.2. Boundary Matrix for i8

| Old value | Increment | WRAP | SAT | FAIL |
| ---: | ---: | ---: | ---: | --- |
| 126 | 1 | 127 | 127 | 127 |
| 127 | 1 | -128 | 127 | `nil`, stays 127 |
| -128 | -1 | 127 | -128 | `nil`, stays -128 |
| -120 | -20 | 116 | -128 | `nil`, stays -120 |
| -10 | 20 | 10 | 10 | 10 |

For instance, `-120 - 20 = -140`; under `WRAP` in `i8`, the value becomes `116`.

### 14.3. Testing Workflow in redis-cli

Testing `FAIL` on overflow:

```redis
DEL test:bf:fail
BITFIELD test:bf:fail SET u4 0 15
BITFIELD test:bf:fail OVERFLOW FAIL INCRBY u4 0 1
BITFIELD test:bf:fail GET u4 0
```

Expected respectively: `[0]`, `[nil]`, and `[15]`. Seeing no command-level exception on `OVERFLOW FAIL` is normal; rejection is signaled by **the `nil` element**.

Testing `SAT`:

```redis
DEL test:bf:sat
BITFIELD test:bf:sat SET i8 0 127
BITFIELD test:bf:sat OVERFLOW SAT INCRBY i8 0 1
BITFIELD test:bf:sat GET i8 0
```

Expected: `[0]`, `[127]`, `[127]`.

Testing `WRAP`:

```redis
DEL test:bf:wrap
BITFIELD test:bf:wrap SET i8 0 127
BITFIELD test:bf:wrap OVERFLOW WRAP INCRBY i8 0 1
BITFIELD test:bf:wrap GET i8 0
```

Expected: `[0]`, `[-128]`, `[-128]`.

### 14.4. Concurrency and Retry Testing

To verify two distinct aspects:

1. **Increment atomicity:** have multiple workers issue independent `INCRBY` calls within non-overflowing bounds and verify the final value equals the total *executed* increments; avoid emulating increments via `GET` then `SET`.
2. **Boundary enforcement:** start near min/max, send potentially overflowing increments, and confirm `WRAP`/`SAT`/`FAIL` produce the exact table outcomes.
3. **Deduplication:** simulate Redis executing while the response drops and the client retries. Verify your separate idempotency mechanism, since `FAIL` does not prevent duplicates while within range.
4. **Partially overflowing batch:** test `[nil, succeeded value]` replies to confirm your Java adapter does not misclassify the whole batch as fully failed or fully succeeded.

Run these tests against dedicated keys in an isolated environment; never alter system clocks or delete production data.

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Thinking `u8` holds 256 | Overflows when mathematical value equals 256 | Remember range `0..255` |
| Using modulo `2^N-1` for WRAP | Wrong wrap-around calculation | Use modulo `2^N` |
| Thinking `i8` spans `-127..127` | Wrong negative bound | Correct range is `-128..127` |
| Expecting WRAP to stay non-negative | Signed fields can wrap into negatives | Check `iN` vs. `uN` encoding |
| Assuming SAT throws an error at ceiling | Misses that value was clamped | `SAT` returns boundary value; use `FAIL` or extra logic to detect breaches |
| Assuming FAIL throws an exception for the whole BITFIELD | Misses `nil` in reply array | Inspect each element |
| Believing FAIL rolls back the entire batch | Other fields still update | Check all conditions before writing if all-or-nothing is required |
| Assuming `SET` returns the post-write value | Application reads stale data | `SET` returns **old** value; `INCRBY` returns **new** value |
| Assuming OVERFLOW persists on the connection | Next call reverts to default `WRAP` | Specify explicitly in every call |
| Treating `#1` as bit offset 1 | Writes to wrong bit range | `#1` = `encoding width × 1` |
| Retrying `INCRBY` unconditionally after timeout | One event may be counted multiple times | Use request IDs and deduplication |
| Using BITFIELD with very sparse offsets | String bloats | Control offsets and choose appropriate data structures |

## 16. Self-Check Exercises

**Exercise 1 — Representable ranges.** Which integers can `u5` and `i5` store?

**Answer:** `u5` stores `0` through `31`; `i5` stores `-16` through `15`.

**Exercise 2 — WRAP.** A `u3` field is `7`. Running `BITFIELD key OVERFLOW WRAP INCRBY u3 #0 2` returns what?

**Answer:** `1`, because `7+2=9` and `9 mod 8 = 1`.

**Exercise 3 — SAT.** An `i4` field is `-7`. Run `INCRBY i4 #0 -5` under `SAT`.

**Answer:** `-8`, because the `i4` range is `[-8,7]`.

**Exercise 4 — FAIL.** A `u4` field is `15`. Run `OVERFLOW FAIL INCRBY u4 #0 1 GET u4 #0`. What is the returned array?

**Answer:** `[nil,15]`. The increment is rejected; the subsequent `GET` still sees `15`.

**Exercise 5 — SET with SAT.** A `u4` field is `5`. Run `OVERFLOW SAT SET u4 #0 20 GET u4 #0`.

**Answer:** `[5,15]`. `SET` returns old value `5`, while `GET` returns clamped value `15`.

**Exercise 6 — Scope of OVERFLOW.** The first call uses `OVERFLOW FAIL` and gets `nil`. The second call sends only `INCRBY u4 #0 1` while the value is still `15`. Which policy does the second call use?

**Answer:** Default `WRAP`, so the result is `0`. Modes are not preserved between calls.

**Exercise 7 — Two-field batch.** Field `#0` is `15` and field `#1` is `8` (both `u4`). Running `OVERFLOW FAIL INCRBY u4 #0 1 INCRBY u4 #1 1` produces what?

**Answer:** Reply `[nil,9]`; the first field remains `15` while the second increments to `9`. `FAIL` does not roll back the whole batch.

**Exercise 8 — Retry.** The application receives one unique event and sends `INCRBY u8 #0 1` when the field is `10`. Redis executes it, but the reply is lost. The app retries. If both calls run, what is the result, and can `FAIL` prevent it?

**Answer:** `12`. `FAIL` does not help because both increments stay inside the `u8` range. Deduplication by event/request ID is required.

**Exercise 9 — Choosing a mode.** Which mode suits a 4-bit counter that must return to 0 after 15? Which mode suits a safety limit that must reject exceeding 15?

**Answer:** Cyclic counter uses `WRAP`; safety limit requiring rejection uses `FAIL` with `nil` reply checking. If clamping without explicit rejection notice is acceptable, `SAT` may fit.

## 17. Pre-Production Checklist for BITFIELD

- [ ] Clearly defined for every field: `uN`/`iN` encoding, width, offset, unit, and business range.
- [ ] Accounted for `BITFIELD` limits: up to 64-bit signed and 63-bit unsigned.
- [ ] Explicitly selected `WRAP`, `SAT`, or `FAIL` for every boundary-sensitive update.
- [ ] Checked both overflow and underflow, including negative increments.
- [ ] Distinguished `SET` returning old value from `INCRBY` returning new value.
- [ ] When using `FAIL`, verified adapter handles `nil`/`null` at **exact positions** in the reply array.
- [ ] When batching subcommands, traced which policy applies where and avoided assuming full-batch rollback.
- [ ] Avoided assuming `OVERFLOW` mode persists across separate calls.
- [ ] Distinguished command execution atomicity from business-event idempotency.
- [ ] Evaluated String expansion by offset, memory cost, TTL, eviction, and failover.
- [ ] Tested values near min/max, out-of-range `SET` values, and multi-subcommand calls.
- [ ] Chosen a durable/auditable source store if counters have financial or critical business impact.

**Key takeaway:** `WRAP` wraps around within `N` bits, `SAT` clamps at bounds, and `FAIL` leaves an overflowing field untouched and returns `nil` for that operation. `OVERFLOW` only governs subsequent `SET`/`INCRBY` operations inside **the same `BITFIELD` call**. Understanding numeric bounds, reply element positions, and atomicity boundaries lets you use compact bitfields while avoiding subtle bugs in Redis applications.

## References

- [Redis — BITFIELD: syntax, encodings, and overflow](https://redis.io/docs/latest/commands/bitfield/)
- [Redis — Bitfields: operational examples](https://redis.io/docs/latest/develop/data-types/strings/bitfields/)
- [Redis — BITFIELD_RO: read-only variant](https://redis.io/docs/latest/commands/bitfield_ro/)
