# Creating UUIDv7 with UUID.ofEpochMillis

Java 26 adds **UUID.ofEpochMillis(long)** to create version 7 UUIDs (UUIDv7) per RFC 9562. The leading portion of the UUID contains the Unix Epoch timestamp in milliseconds; the remaining portion contains random bits. By placing the timestamp in the most significant bits, UUIDv7 sorts roughly by creation time and often exhibits better locality than random UUIDs when used as keys in storage systems.

This API belongs to **java.util.UUID** in module **java.base**, is marked **Since: 26**, and is a stable Java SE API. No preview flag or extra module is required. JDK 27 continues to provide this method. This lesson belongs to module **JAVA_VERSION_JAVA26** and focuses on how to create UUIDv7 values, inspect their structure, read back the timestamp, and accurately understand the limits regarding ordering, system clocks, and uniqueness.

## 1. What Is UUIDv7?

A UUID is a 128-bit identifier. RFC 9562 standardizes UUIDv7 as a UUID format with a Unix Epoch timestamp at the start and random data in the remainder.

UUIDv7 layout:

| Field | Bits | Meaning |
|---|---:|---|
| Unix timestamp | 48 | Milliseconds since 1970-01-01T00:00:00Z, excluding leap seconds |
| Version | 4 | Fixed value 7 |
| rand_a | 12 | Random data |
| Variant | 2 | IETF variant bits, binary value `10` |
| rand_b | 62 | Random data |

The total is 128 bits. After reserving 4 bits for version and 2 bits for variant, **74 random bits** remain. In Java 26, `UUID.ofEpochMillis` obtains this portion from a cryptographically strong pseudo-random number generator.

Example UUIDv7 string format:

    019a....-....-7...-8...-............

- The first 12 hex digits represent the 48-bit timestamp.
- The first hex digit of the third group is version `7`.
- The fourth group begins with a digit representing the IETF variant (typically `8`, `9`, `a`, or `b`).
- The remaining bits contain random data.

UUIDv7 does not store date/time in a local time zone. The timestamp is UTC Unix Epoch in milliseconds. Displaying it in Vietnam time or another time zone is a conversion step at the application layer.

## 2. Creating UUIDv7 with the Java 26 API

Basic usage:

    import java.time.Instant;
    import java.util.UUID;

    public class UuidV7Example {
        public static void main(String[] args) {
            long epochMillis = Instant.now().toEpochMilli();

            UUID id = UUID.ofEpochMillis(epochMillis);

            System.out.println("UUID: " + id);
            System.out.println("Version: " + id.version());
            System.out.println("Variant: " + id.variant());
        }
    }

Output takes the form:

    UUID: 019...-....-7...-8...-............
    Version: 7
    Variant: 2

The random part changes on each call, so the specific UUID string is not fixed. `version()` must be 7 and `variant()` must be 2 for an RFC 9562 UUIDv7.

It can be written more concisely:

    UUID orderId = UUID.ofEpochMillis(System.currentTimeMillis());

However, using `Instant.now().toEpochMilli()` makes the time source explicit and is convenient when the application already uses `java.time`. The `ofEpochMillis` method only accepts a `long` value; it does not read the current time itself.

## 3. How Is the Timestamp Encoded?

The argument passed in is the number of milliseconds since the Unix Epoch:

    long timestamp = Instant.parse(
            "2026-11-27T10:30:00Z"
    ).toEpochMilli();

    UUID id = UUID.ofEpochMillis(timestamp);

Do not pass `Instant.getEpochSecond()` directly, because that is in seconds whereas the API expects milliseconds. Also do not pass `System.nanoTime()`: that value is a monotonic clock for measuring intervals, not a Unix Epoch timestamp.

Distinguishing examples:

| Expression | Unit / Meaning | Use for ofEpochMillis? |
|---|---|---|
| `Instant.now().toEpochMilli()` | Milliseconds since Unix Epoch | Yes |
| `System.currentTimeMillis()` | Milliseconds since Unix Epoch | Yes |
| `Instant.now().getEpochSecond()` | Seconds since Unix Epoch | No, wrong unit |
| `System.nanoTime()` | Monotonic counter for measuring durations | No, not Unix Epoch |
| `LocalDateTime.now().toEpochSecond(...)` | Seconds via conversion requiring zone/offset | No unless converted to milliseconds |

If using a fixed point in time in tests, convert via `Instant`:

    Instant fixed = Instant.parse("2026-11-27T10:30:00Z");
    UUID id = UUID.ofEpochMillis(fixed.toEpochMilli());

This makes the timestamp portion reproducible across runs; the random portion of the UUID still differs.

## 4. Validating UUIDv7 and Reading Back the Time

After creating or receiving a UUID from an API, message queue, or database, you can verify its version and variant:

    static void requireUuidV7(UUID id) {
        if (id.version() != 7 || id.variant() != 2) {
            throw new IllegalArgumentException(
                    "Expected an RFC 9562 UUIDv7"
            );
        }
    }

Java 26 does not define `UUID.timestamp()` to return the Unix milliseconds timestamp for UUIDv7. The existing `timestamp()` method is defined for UUID version 1 and throws `UnsupportedOperationException` if the UUID is not version 1. Do not call it to read a UUIDv7 timestamp.

For a valid UUIDv7, the 48 timestamp bits reside in the highest 48 bits of `getMostSignificantBits()`. You can extract the timestamp using a 16-bit unsigned right shift:

    import java.time.Instant;
    import java.util.UUID;

    static Instant creationTime(UUID id) {
        requireUuidV7(id);

        long epochMillis =
                id.getMostSignificantBits() >>> 16;

        return Instant.ofEpochMilli(epochMillis);
    }

The `>>>` shift preserves unsigned bit interpretation. Do not use `>>` because a signed right shift would sign-extend if the highest bit were 1 in UUIDs with timestamps in the very distant future.

Full example:

    UUID id = UUID.ofEpochMillis(Instant.now().toEpochMilli());

    Instant embeddedTime = creationTime(id);

    System.out.println("ID: " + id);
    System.out.println("Embedded time: " + embeddedTime);

The extracted timestamp is the point in time encoded when the UUID was created, not when the UUID was read from the database. If the generating machine's clock is wrong, the UUID stores a correspondingly wrong timestamp.

## 5. Timestamp Bounds and Input Errors

UUIDv7 allocates 48 bits for the timestamp. Therefore, `UUID.ofEpochMillis` only accepts values in the range:

    0 <= timestamp <= (1L << 48) - 1

The lower bound is the Unix Epoch, i.e., 1970-01-01T00:00:00Z. Negative timestamps are rejected. Values exceeding 48 bits are also rejected with `IllegalArgumentException`.

Boundary check:

    long maxTimestamp = (1L << 48) - 1;

    UUID atEpoch = UUID.ofEpochMillis(0);
    UUID atMax = UUID.ofEpochMillis(maxTimestamp);

    // Both calls above are valid.

The following calls are invalid:

    UUID.ofEpochMillis(-1);
    UUID.ofEpochMillis(maxTimestamp + 1);

In practice, a 48-bit millisecond timestamp suffices until roughly the year 10889 under RFC 9562 calculations. Modern applications are far from this limit, but validation should not be skipped when receiving timestamps from external data.

When converting an `Instant` far in the future to milliseconds, `Instant.toEpochMilli()` can also throw `ArithmeticException` due to `long` overflow before the UUID call is even made. Validate the business time range before generating IDs.

## 6. Time Ordering and Monotonicity

UUIDv7 is designed to be roughly time-ordered. Because the timestamp sits at the front, two UUIDs with different millisecond timestamps generally sort chronologically when comparing their canonical representation from left to right.

However, **UUID.ofEpochMillis does not automatically guarantee that consecutively created UUIDs strictly increase**.

This method uses the timestamp passed by the caller and fills the remaining 74 bits with random data. Therefore:

- If a later timestamp is greater than an earlier timestamp, the UUID with the newer timestamp will come after the group of UUIDs with the older timestamp in lexicographical order of canonical representations.
- If two UUIDs are created within the same millisecond, the random bits decide the order between them; the second UUID is not necessarily greater than the first.
- If the system clock moves backward, the passed timestamp can be smaller than the previous call, and chronological ordering moves backward too.
- If multiple machines generate UUIDs with skewed clocks, there is no global ordering guarantee across machines.

The API documentation requires the caller to ensure monotonic timestamps if monotonic UUIDv7s are needed. Do not mistake that for thinking `Instant.now()` alone provides strict ordering.

### When Is Strict Ordering Needed?

If the goal is merely creating IDs that group and sort roughly by millisecond, the JDK's standard UUIDv7 usually suffices. If business rules require every subsequent ID to be strictly greater than the previous one, even when generating thousands of IDs in the same millisecond, a generation mechanism with a counter or monotonic logic per RFC 9562 Section 6.2 is required.

That guarantee cannot be achieved merely by repeatedly calling `UUID.ofEpochMillis(System.currentTimeMillis())`, because the timestamp can repeat and the rest is random. Choose a UUIDv7 implementation supporting counters/monotonicity, or design a synchronized generator that handles clock rollback and undergoes multi-threaded contention testing. If implementing it yourself, comply with RFC 9562 bit layout and requirements; do not arbitrarily alter bits.

A single-process monotonic generator still does not automatically produce a global ordering across multiple machines. Distributed systems must agree on the requirement: approximate wall-clock ordering, per-node ordering, or absolute ordering from a sequence issuer.

## 7. The System Clock Can Change

`Instant.now()` and `System.currentTimeMillis()` read time from the system clock. This clock can be adjusted by NTP, administrative actions, VM synchronization, or OS configuration. Thus, a UUIDv7 timestamp can:

- Repeat across multiple calls if the clock has not ticked to the next millisecond.
- Jump backward to an earlier value after a backward clock adjustment.
- Differ from real time if the machine has clock skew.
- Differ from another node's time in the same cluster.

`System.nanoTime()` is a monotonic clock suited for measuring elapsed time, but cannot replace the Unix Epoch timestamp in UUIDv7. If monotonic ordering is required, use `nanoTime()` as an internal signal for pacing intervals or use a counter, while keeping the UUIDv7 timestamp field in Unix milliseconds format.

Do not use a UUID's timestamp as a legal time source or sole audit data. If business rules require exact creation time, store a separate `created_at` column as `Instant`/UTC from a managed time source. A UUID is an identifier with embedded time information, not a replacement for business timestamp fields.

## 8. Comparing UUIDv7 with UUIDv4

Java already provides `UUID.randomUUID()` to generate version 4 UUIDs. UUIDv4 uses random data for almost all bits, whereas UUIDv7 places a timestamp in the first 48 bits.

| Criterion | UUIDv4 | UUIDv7 |
|---|---|---|
| Version | 4 | 7 |
| Embedded timestamp | No | Yes, Unix milliseconds |
| Roughly time-ordered | No | Yes, by timestamp |
| Random data | 122 bits after version/variant | 74 bits after timestamp/version/variant |
| Exposes creation time | Not directly | Yes, to millisecond resolution |
| Factory API in JDK 26 | `UUID.randomUUID()` | `UUID.ofEpochMillis(long)` |
| Strict order within same millisecond | No | Not guaranteed by default factory |

UUIDv7 is useful when time-ordered IDs are desired for sorting or improving index locality. UUIDv4 fits when timestamps in IDs are unnecessary and exposing creation time should be avoided.

74 random bits from a cryptographically strong generator make collision probability very low, but do not turn a UUID into a secret or guarantee zero collisions. When used as a database primary key, still define a unique constraint and handle uniqueness violations per system design.

## 9. Security and Privacy Notes

UUIDv7 does not encrypt the timestamp. Anyone holding the UUID can read its approximate creation time by extracting the first 48 bits. This can reveal when orders, accounts, sessions, or events occurred.

The random portion is generated by a cryptographically strong pseudo-random number generator, yet UUIDv7 should not be used as an access token, password reset token, or secret capability. Those tokens require dedicated entropy, expiration, storage, and revocation policies; use a dedicated random token of appropriate length.

Practical considerations:

- Do not place personal data, user IDs, or confidential information into UUID bits.
- Do not treat a UUID as an authorization mechanism; always check resource access permissions on the server.
- Do not use the embedded timestamp to prove who created an event or the exact time without a signature or trusted time source.
- Place a unique constraint in the database on the ID column.
- Consider UUIDv4 or a separate random token if public IDs are needed without revealing creation time.
- When logging UUIDs, consider whether timestamps reveal system activity cadence or traffic volume.

## 10. Using UUIDv7 as Database Keys

UUIDv7 is often useful for primary keys or event IDs because the timestamp is in the leading bits. When a database sorts UUIDs in byte order or corresponding canonical string order, IDs created close in time tend to cluster closer together than random UUIDv4s.

Potential benefits include:

- Reduced index write scatter compared to purely random IDs in some database engines.
- Support for sorting and range queries on IDs close to creation time.
- Allowing ID generation in the application prior to insert, avoiding a database round trip for a sequence.

However, there is no guarantee every database stores or compares UUID types identically. Check the native UUID type, binary representation, byte order, collation, and index implementation of the database/driver. If stored as `CHAR(36)`, use canonical representation and consistent collation; if stored as 16-byte binary, preserve RFC 9562 byte order. Do not swap bytes manually like some legacy UUIDv1 storage schemes.

Do not replace a business timestamp column with UUIDv7. The UUID timestamp only has millisecond resolution and depends on the node's clock. If querying by business time is needed, still keep a separate timestamp column and index it appropriately.

## 11. Compiling and Running on JDK 26

`UUID.ofEpochMillis` is a stable Java SE API starting in Java 26, not preview or incubator.

Check JDK:

    java --version
    javac --version

Compile:

    javac --release 26 -encoding UTF-8 -d out src/UuidV7Example.java

Run:

    java -cp out UuidV7Example

`--enable-preview`, `--add-modules`, or external dependencies are not required for basic UUIDv7 generation. `java.util.UUID` belongs to module `java.base`, always present in standard Java runtimes.

JDK 25 and earlier lack `UUID.ofEpochMillis`. If a project must run on those releases, use a reputable UUIDv7 library and verify its implementation complies with RFC 9562; do not hand-roll UUIDs by assembling bits without thorough verification. When upgrading to JDK 26 or 27, you can switch to the JDK's standard factory and drop external dependencies used solely for UUIDv7 generation.

## 12. Implementation Checklist

1. Confirm runtime and compiler are JDK 26 or later.
2. Obtain the timestamp in Unix Epoch milliseconds using `Instant.now().toEpochMilli()` or `System.currentTimeMillis()`.
3. Do not pass epoch seconds, `nanoTime`, or negative timestamps.
4. Validate the 48-bit range if the timestamp comes from external data.
5. Generate IDs with `UUID.ofEpochMillis(timestamp)`.
6. Verify `version() == 7` and `variant() == 2` when receiving UUIDs from untrusted sources.
7. Do not call `UUID.timestamp()` on UUIDv7; extract the timestamp via `getMostSignificantBits() >>> 16` after checking version.
8. Do not assume UUIDs generated in the same millisecond strictly increase.
9. If monotonicity is required within a batch or across nodes, choose a counter/sequence mechanism and handle clock rollback explicitly.
10. Do not use UUIDv7 as a secret token or sole audit timestamp source.
11. Check how the database stores and sorts UUIDs before expecting index locality.
12. Keep unique constraints and handle collisions per application workflow.

## Official Documentation

- [Java SE 26 API — UUID](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html): contract for `ofEpochMillis`, timestamp limits, version, variant, and `timestamp()` behavior.
- [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms `UUID.ofEpochMillis(long)` added in JDK 26 to generate version 7 UUIDs.
- [Java SE 27 API — UUID](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/UUID.html): confirms the API continues in JDK 27.
- [RFC 9562 — Universally Unique IDentifiers (UUIDs), Section 5.7](https://www.rfc-editor.org/rfc/rfc9562.html#section-5.7): UUIDv7 layout and Unix millisecond timestamp.
- [RFC 9562 — Section 6.1 and 6.2](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.1): timestamp source considerations, clock rollback, monotonicity, and counters.
- [RFC 9562 — Section 6.9](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.9): uniqueness requirements and random data.

UUIDv7 via `UUID.ofEpochMillis` is a stable API from JDK 26. It produces identifiers with a UTC timestamp at the front and strong random data in the remainder. Key implementation points to remember: the timestamp only has millisecond resolution, the factory does not automatically guarantee strict order within the same millisecond, and UUIDv7 exposes approximate creation time.
