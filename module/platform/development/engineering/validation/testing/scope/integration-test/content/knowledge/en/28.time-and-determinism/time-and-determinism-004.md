# Controlling Seeds and Random Data for Reproducibility

An integration test randomly generates 100 accounts and 300 orders, sends them through an API, writes to PostgreSQL, and publishes Kafka events. On a developer machine it passes, yet CI fails when a customer name contains special characters or two orders accidentally share the same business key. The team clicks **rerun** and the test turns green because the new run generated a completely different dataset. Without the seed, data generation algorithm, test case identity, and environment state, that failure is hard to reproduce.

**Controlling seeds and random data for reproducibility** means turning pseudorandom data into **re-generatable inputs** while preserving diversity to uncover edge cases. The goal is not to eliminate randomness, but to separate **exploring many cases** from **replaying an exact failing case**. A seed solves only part of the problem: a test can still be non-deterministic due to wall-clock time, thread scheduling, unspecified SQL ordering, networks, database sequences, background consumers, or shared resources.

This lesson belongs to the **Time and Determinism** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module covers integration testing real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation in CI. Examples use Java/Spring Boot/PostgreSQL and distinguish what a **seeded PRNG** proves from what still requires testing against real infrastructure.

**After this lesson, learners will be able to:**

- Distinguish randomness, pseudorandomness, deterministic generation, reproducibility, flakiness, and non-deterministic scheduling.
- Deliberately choose master seeds, test seeds, case seeds, and worker seeds.
- Use `Random`/`SplittableRandom` or a pinned PRNG algorithm to generate fixtures and replay inputs.
- Derive independent sub-seeds per scenario/domain/record without depending on execution order.
- Separate business data needing replay from resource namespaces to avoid collisions across CI workers.
- Generate valid/invalid/edge-case fixtures obeying business constraints rather than relying on chance.
- Record seeds, generator revisions, fixture fingerprints, test IDs, and environment details in failure reports.
- Test through Spring, PostgreSQL Testcontainers, HTTP, and Kafka without letting random IDs break control over transactions and side effects.
- Identify what cannot be reproduced from a seed alone: clocks, thread interleavings, SQL row ordering, async delivery, libraries, and platforms.
- Design property-based/fuzz tests with shrinking/replay artifacts and CI isolation.

## 1. Real Problem: A Bug Appears Only on One Data Sample

Suppose an endpoint accepts batches of invoices:

```text
POST /api/v1/invoices/batch

Fixture generator:
  20–100 invoices / test invocation
  customer names, currency, item totals,
  Unicode notes, coupon codes, timestamps, UUIDs

CI failure:
  API accepted but committed total != sum of line items.
  A rare rounding combination triggered the bug.

Rerun:
  New seed -> new invoices -> no failure.
```

That does not prove the service fixed the bug; the test simply changed **the input**. If the generator retains a persistable seed, the report can include:

```text
Test ID: InvoiceBatchIT.totalMatchesCommittedLines
Case seed (hex): 6a09e667f3bcc909
Generator revision: invoice-fixture-v3
Case index: 37
Environment: Java 21, PostgreSQL 16, UTC
```

These values are **illustrative**; real reports must record the actual seed that ran. A seed does not replace saving the minimal input if the generator, schema, or environment later changes.

### 1.1. Two Modes: Exploration and Reproduction

```mermaid
flowchart TD
    A["Choose master seed"] --> B["Derive seed by test/case"]
    B --> C["Generate deterministic fixture"]
    C --> D["Run API/service/database/messaging"]
    D --> E{"Invariant holds?"}
    E -- Yes --> F["Continue cases"]
    E -- No --> G["Save seed, input, generator version"]
    G --> H["Shrink/minimize counterexample"]
    H --> I["Replay input"]
    I --> J["Fix + regression test"]
```

**Exploration:** seeds may rotate across CI runs to broaden tested data coverage.

**Reproduction:** reuse the exact case seed, algorithm, generation call order, fixtures/snapshot, and relevant environment conditions.

## 2. Terms to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Randomness | Unpredictable values from an entropy source | `SecureRandom` for real tokens |
| PRNG | Random-looking sequence from state/seed | `new Random(1234L)` |
| Seed | Initial state value for a PRNG | `0x6A09E667F3BCC909` |
| Deterministic generation | Same seed/config/algorithm -> same input | Same amount list |
| Reproducibility | Ability to recreate a failure under matching conditions | Seed + snapshot + environment |
| Repeatability | Repeating in one environment produces the same behavior | 20 reruns yield identical failure |
| Randomized testing | Generating many inputs with a PRNG | 1,000 invoices |
| Property-based testing | Checking invariants across many inputs | Total = sum of lines |
| Fuzz testing | Exploring malformed inputs too | Broken JSON/multipart |
| Shrinking | Minimizing a failing input | 100 invoices -> 2 invoices |
| Flaky test | Outcome depends on uncontrolled factors | CI thread timing differs |
| Isolation | No state collision with other tests | Separate tenant/schema/test IDs |
| Replay artifact | Data saved to rerun a failure | Seed, case, serialized input |
| Oracle/invariant | Condition defining pass vs. fail | No invoice has mismatched total |

**Same seed does not guarantee identical outcomes.** If code reads `Instant.now()`, relies on `HashMap` iteration order, depends on thread scheduling, or receives Kafka events at different times, outputs can still vary.

### 2.1. Different Levels of Reproduction

1. **Input-level:** recreate the exact fields and bytes before the API call.
2. **Operation-level:** recreate the logical sequence of operations in exact order.
3. **Boundary-level:** recreate database/broker/external stub state before each operation.
4. **Execution-level:** recreate interleaving/concurrency/timing, requiring dedicated hooks/clocks/schedulers.
5. **Deployment-level:** recreate versions/configuration/resource limits/provider behavior.

Never label a test "deterministic" solely because it uses a seed if it still depends on changing external data.

## 3. What Is a PRNG Seed and How Does It Work?

Conceptually:

```text
initialState = initialize(seed, algorithm)
(value1, state1) = next(initialState)
(value2, state2) = next(state1)
...
```

The same seed, algorithm, version, and **sequence of calls in exact order** typically yield the same results.

| Java API | Characteristics | Testing Note |
|---|---|---|
| `java.util.Random` | Traditional PRNG, seedable | Use test-owned instance |
| `SplittableRandom` | Split streams, high throughput | Do not share instances across threads |
| `RandomGenerator`/factory | Algorithm selection by name in newer Java | Pin algorithm/JDK |
| `ThreadLocalRandom` | Convenient in concurrent code | Not easily seeded per case |
| `SecureRandom` | Cryptographic, provider-specific | Do not use for replayable fixtures |
| Faker library | Rich names/addresses/text | Pin locale/seed/version |

### 3.1. Seeded `java.util.Random`

```java
long seed = 123456789L;

Random first = new Random(seed);
Random second = new Random(seed);

List<Integer> a = IntStream.range(0, 10)
    .map(i -> first.nextInt(1_000))
    .boxed()
    .toList();

List<Integer> b = IntStream.range(0, 10)
    .map(i -> second.nextInt(1_000))
    .boxed()
    .toList();

assertThat(a).isEqualTo(b);
```

This illustrates the concept: two instances with the same seed and identical calls produce identical sequences. In integration tests, the goal must still be verifying **business invariants** when sending those values through APIs and databases, not merely comparing two PRNGs.

### 3.2. `SplittableRandom` for Fixtures

```java
long caseSeed = 0x6A09E667F3BCC909L;
SplittableRandom random = new SplittableRandom(caseSeed);

int numberOfInvoices = random.nextInt(1, 101);
long amountMinor = random.nextLong(1L, 1_000_001L);
boolean hasCoupon = random.nextBoolean();
```

`bound` is exclusive. `nextInt(1,101)` produces 1–100; `nextLong(1,1_000_001)` produces 1–1,000,000. Tests must pick domain/DB-valid ranges; avoid unnecessary modulo arithmetic when unbiased distribution is desired.

### 3.3. Never Use Unseeded Randomness for Replayable Fixtures

```java
// Seed not captured -> hard to replay:
Random random = new Random();

// Explicit seed:
Random random = new Random(caseSeed);
```

`UUID.randomUUID()`, `Math.random()`, `ThreadLocalRandom.current()`, unseeded Faker, and external APIs returning random IDs all introduce randomness **outside the master seed**. When you cannot control them, log actual values or swap in a test-owned adapter/generator.

## 4. Seeds Have Multiple Scopes: Master, Test, Case, and Worker

```text
CI invocation
    masterSeed
       ├── Test A seed
       │     ├── Case A/0 seed
       │     ├── Case A/1 seed
       │     └── ...
       ├── Test B seed
       │     ├── Case B/0 seed
       │     └── ...
       └── Test C seed
```

Each case should generate from a seed **derived from its logical identity** (test ID + case index + domain), rather than having all tests consume one global PRNG in execution order. When JUnit reorders tests or runs in parallel, case A keeps A's seed.

### 4.1. Seed Strategies

| Strategy | Value | Weakness |
|---|---|---|
| Single default fixed seed | Easy to replay, stable | Explores only one region |
| Fresh seed per CI run, logged | Broadens coverage across builds | Must persist seed |
| Seed derived from test ID + master | Independent of test order | Renaming test shifts samples |
| Seed derived from case index | Easy single-case replay | Case indexing must remain stable |
| Seed from worker index | Partitions search space | CI sharding changes data |
| Fresh seed without logging | Should not be used | Failures hard to reproduce |
| Seed + serialized counterexample | Replays across generator upgrades | Protect artifacts if PII present |

### 4.2. Default Seed and CLI Override

```java
final class TestSeeds {

    private static final long DEFAULT =
        0x6A09E667F3BCC909L;

    static long masterSeed() {
        String hex = System.getProperty("it.seed");
        if (hex == null || hex.isBlank()) {
            return DEFAULT;
        }
        return Long.parseUnsignedLong(hex, 16);
    }

    static String format(long seed) {
        return String.format("%016x", seed);
    }
}
```

Example contract: `-Dit.seed` is hex **without the `0x` prefix**. `Long.parseUnsignedLong` can return a negative signed `long` for high-bit patterns, yet the PRNG still receives the same 64-bit seed. If the CLI needs to accept decimal or prefixes, normalize the parser and test it separately.

### 4.3. Gradle Must Forward Properties to the Test JVM

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    val configured = System.getProperty("it.seed")
        ?: "6a09e667f3bcc909"
    systemProperty("it.seed", configured)
}
```

```text
./gradlew test -Dit.seed=6a09e667f3bcc909
```

Never assume `-D` on the Gradle daemon automatically reaches the forked test JVM; explicit `systemProperty` makes forwarding certain. If CI uses environment variables, read/forward consistently and prevent multiple seed sources from silently overriding one another.

## 5. Generators Must Produce Business-Valid Data

```java
record InvoiceLine(
    String sku,
    int quantity,
    long unitPriceMinor
) {
    long totalMinor() {
        return Math.multiplyExact(
            quantity, unitPriceMinor
        );
    }
}

record InvoiceFixture(
    String externalId,
    String currency,
    List<InvoiceLine> lines,
    long totalMinor
) {}

final class InvoiceFactory {
    InvoiceFixture create(
            SplittableRandom random,
            String externalId) {

        int count = random.nextInt(1, 6);
        List<InvoiceLine> lines = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            int quantity = random.nextInt(1, 11);
            long price = random.nextLong(1, 50_001);

            lines.add(new InvoiceLine(
                "SKU-" + i, quantity, price
            ));
        }

        long total = lines.stream()
            .mapToLong(InvoiceLine::totalMinor)
            .reduce(0L, Math::addExact);

        return new InvoiceFixture(
            externalId, "VND", List.copyOf(lines), total
        );
    }
}
```

Monetary amounts use **integer minor units** to avoid `double` rounding; the meaning of "minor units" must follow the actual currency/contract. `Math.multiplyExact`/`addExact` help the generator catch overflows instead of silently producing broken fixtures.

### 5.1. Oracles Must Not Copy Production Bugs

If a generator computes `totalMinor` using the **exact same** buggy production logic, tests hide correlated bugs. Instead of merely asserting a generator-computed field, compute an independent expected value with a simple reference formula or cross-check the sum of committed line-item rows against header totals.

### 5.2. Separate Input, Expected Result, and Side Effects

- Input: line quantities, unit prices, and currency sent to the API.
- Expected result: rounding/validation per contract.
- Side effects: invoice/ledger rows, outbox/events.
- Replay metadata: seed, generator revision, locale/timezone, source snapshot.

## 6. Valid, Boundary, and Invalid Inputs Must Be Designed Separately

| Category | Data | Objective |
|---|---|---|
| Valid typical | Simple name, quantity 1–5 | Happy path |
| Lower/upper boundary | 0/1/max | Inclusive/exclusive limits |
| One beyond limit | Max+1 | Reject path |
| Empty/missing | Null, blank, missing field | Binding/validation |
| Unicode | Vietnamese, emoji, NFC/NFD | Encoding/normalization |
| Delimiters | `%`, `&`, quotes, CR/LF | Escaping/headers/CSV |
| Time edges | DST gap/overlap, leap day | Time contract |
| Precision | Rounding ties, tiny amounts | Numeric correctness |
| Duplicate key | Two records with same external ID | Uniqueness/idempotency |
| Invalid reference | Non-existent foreign ID | FK/error mapping |
| Large input | Size/record-count boundary | Resource limits |
| Ordering | Identical timestamps, sparse IDs | Keyset/pagination |
| Invalid bytes | Corrupt/truncated UTF-8 | Parser/reject path |

### 6.1. Randomness Does Not Guarantee Hitting Edge Cases

If a special input occurs with probability 1/10,000, 100 random cases will usually miss it. **Add deterministic example tests** for critical boundaries, and use seeded randomness to explore combinations of field values. Property-based testing also needs well-distributed generators and does not replace mandatory boundary tests.

### 6.2. Weighted Sampling and Generator Revision

You might distribute 70% typical, 20% boundary, and 10% malformed cases depending on the goal; this is an example, not a universal rule. Whenever distribution or field-generation logic changes, bump the generator revision if long-term replay is needed.

## 7. PRNG Call Order Is Part of the Input

```java
SplittableRandom r = new SplittableRandom(seed);

String name = randomName(r);
long amount = r.nextLong(1, 10_001);
String note = randomNote(r);
```

If `randomName` is refactored to consume one more `nextInt()`, subsequent `amount` and `note` values shift even though the seed stays identical.

### 7.1. Split Streams by Domain

```text
testId + caseIndex + "customer"
testId + caseIndex + "amounts"
testId + caseIndex + "timestamps"
testId + caseIndex + "optional-fields"
```

When name generation changes, amounts stay stable. Domain seeds must be derived via canonical encoding rather than ambiguous string concatenation with delimiters that might appear inside fields.

### 7.2. `split()` Also Depends on Call Order

`SplittableRandom.split()` derives a child generator from the parent's state. If threads race to call `split()` on a shared parent, assignment order is non-deterministic, and `SplittableRandom` itself is not designed for concurrent shared state. **Derive seeds by logical worker/record ID before submitting tasks.**

## 8. Deriving Stable Sub-Seeds with Canonically Encoded Hashing

Avoid deriving sub-seeds via sequential `masterRandom.nextLong()` calls in each test, because adding or reordering one test shifts the entire sequence. Better: hash **master seed + stable labels** deterministically, then extract 64 bits as the child seed.

### 8.1. Illustrative Derivation Function Using SHA-256

```java
final class SeedDerivation {

    private SeedDerivation() {}

    static long derive(long masterSeed, String... labels) {
        try {
            MessageDigest md =
                MessageDigest.getInstance("SHA-256");

            md.update(
                ByteBuffer.allocate(Long.BYTES)
                    .putLong(masterSeed)
                    .array()
            );

            for (String label : labels) {
                byte[] bytes = Objects.requireNonNull(label)
                    .getBytes(StandardCharsets.UTF_8);

                // Length prefix avoids ambiguous concatenation.
                md.update(
                    ByteBuffer.allocate(Integer.BYTES)
                        .putInt(bytes.length)
                        .array()
                );
                md.update(bytes);
            }

            byte[] digest = md.digest();
            return ByteBuffer.wrap(digest).getLong();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 is required", e
            );
        }
    }
}
```

Given a master seed, identical labels in exact order produce the same sub-seed. Length prefixing distinguishes `["ab","c"]` from `["a","bc"]`. If labels contain Unicode, agree on normalization and stable encoding; the code encodes the raw UTF-8 bytes without normalizing automatically.

This is a **fixture seed derivation helper**, not a cryptographic key management protocol. For secrets needing cryptographic key derivation, use a proper KDF/HMAC with security-grade entropy; never use public fixture seeds as keys.

### 8.2. Deriving by Test, Case, and Domain

```java
long master = TestSeeds.masterSeed();

long seed = SeedDerivation.derive(
    master,
    "InvoiceBatchIT",
    "committedTotalMatchesLines",
    "case-37",
    "amounts",
    "generator-v3"
);

SplittableRandom amountRandom =
    new SplittableRandom(seed);
```

One case's `customer`, `amounts`, and `notes` can each have independent PRNGs. Adding a call in the name generator will not shift the amount sequence. Record label names and generator revisions whenever replay is needed.

### 8.3. Never Rely on Java `String.hashCode()` as a Unique Seed Namespace

`String.hashCode()` is deterministic per the Java specification, yet it is only 32 bits and collides easily. `Objects.hash(...)` also collides and cannot substitute for a cryptographic hash when separating many domain/record labels. Even a 64-bit `long` sub-seed from SHA-256 still has a non-zero collision probability; do not treat it as a database uniqueness guarantee. Where uniqueness matters, enforce DB constraints and scoped identifiers.

## 9. Generate Data Per Record So Changing Counts Does Not Shift Older Samples

If a generator builds 100 invoices from one shared `Random`, adding a field to invoice 1 alters the values of the remaining 99. Derive a seed per record instead:

```java
List<InvoiceFixture> fixtures = new ArrayList<>();

for (int index = 0; index < 100; index++) {
    long itemSeed = SeedDerivation.derive(
        masterSeed,
        "InvoiceBatchIT",
        "case-37",
        "invoice",
        Integer.toString(index),
        "generator-v3"
    );

    String externalId = "test-invoice-" + index;

    fixtures.add(
        factory.create(
            new SplittableRandom(itemSeed),
            externalId
        )
    );
}
```

Adding a call inside invoice 0's generator no longer shifts invoice 1 onward. If you need `amount` to change while keeping `customerName` fixed, derive one level deeper by field/domain.

### 9.1. Never Let Iteration Order Dictate Seed Assignment

```java
// Risky if sourceMap iteration order is undefined:
for (String key : sourceMap.keySet()) {
    records.add(generator.make(random.nextLong(), key));
}
```

Even with a seeded `random`, the data assigned to each key shifts if `HashMap` iteration order, input population, or concurrent access changes. Derive by `key` or sort keys first:

```java
List<String> sortedKeys = sourceMap.keySet()
    .stream()
    .sorted()
    .toList();

for (String key : sortedKeys) {
    long recordSeed = SeedDerivation.derive(
        masterSeed, "source", key, "record-v1"
    );
    records.add(generator.make(recordSeed, key));
}
```

When business ordering matters, use a contract comparator (not always alphabetical) and document the canonical sort rule. Never depend on implicit SQL `ORDER BY` or unspecified Java iteration order.

## 10. A Seed Does Not Mean Database IDs Must Stay Fixed

In integration tests, rows often receive database-assigned IDs via `BIGSERIAL`/sequences/identity columns. PostgreSQL sequences generally do not roll back with transactions: after a failed insert, the next ID can skip ahead. Therefore:

- Do not assert `order_id == 42` just because the generator used seed 42.
- Tag test ownership with unique `tenant_id`/`external_id`/`run_id`.
- Capture DB-generated IDs via `INSERT ... RETURNING` or repository save and store them in the fixture map.
- Use the returned IDs when asserting foreign keys, joins, and outbox rows.
- Assert **relationships and record sets** rather than engine-assigned integer IDs.
- For replay, log business keys and payloads; do not expect identical sequence counters across runs.

### 10.1. Deterministic UUIDs for Logical Data

```java
static UUID fixtureUuid(
        String testId, String logicalKey) {

    String name = "fixture:"
        + testId + ":" + logicalKey;

    return UUID.nameUUIDFromBytes(
        name.getBytes(StandardCharsets.UTF_8)
    );
}
```

Java's `UUID.nameUUIDFromBytes` generates a deterministic **name-based version 3 UUID**, not a random v4 UUID. It is helpful when the same logical record needs the same ID inside an **isolated environment**; do not rely on it for uniqueness across CI workers where `testId` and `logicalKey` may repeat.

If an API contract mandates UUID version 4, a v3 fixture UUID is unsuitable for validation checks; use a generator that sets proper version/variant bits or test with captured real v4 UUIDs. Never label a name-based UUID as "random v4" in documentation.

### 10.2. Testing Unique Business Keys Is What Matters

Even long UUIDs do not replace the unique constraint on `(tenantId, externalOrderId)`. Seeded randomness can produce duplicate test inputs to verify idempotency; tests must distinguish **intentional** duplicates from accidental collisions between two CI workers.

## 11. Separating Reproducibility Seeds from Resource Namespaces

Two goals can conflict:

1. **Replay:** identical seed/case produces identical payloads.
2. **Isolation:** two CI shards running the same test must not overwrite each other's rows, topics, or keys.

If every worker uses the same seed to derive `tenantId`, `orderId`, and Redis keys, they can hit **the exact same resources**. Then the very same seed causes flakiness due to cross-worker state contention.

### 11.1. Two-Layer Model

```text
Logical fixture:
    masterSeed + testId + caseIndex + generatorVersion
          -> business payload / expected invariant

Physical resource identity:
    CI invocation + shard + test attempt + scenario UUID
          -> tenant ID, schema, topic, bucket prefix, cache key

Binding:
    map logical fixtures to test-owned physical resources
    store mapping in failure report when needed.
```

For example, invoice amounts/quantities derive from the fixed seed while `tenantId` is freshly allocated per invocation. During replay, the **business input stays identical**, while physical IDs may differ. Assertions compare mapped business facts rather than comparing whole JSON blobs containing random namespace fields outside the invariant.

### 11.2. Scoped Storage Keys

```text
it/<ci-run>/<shard>/<scenario-id>/invoices/<logical-index>
it/<ci-run>/<shard>/<scenario-id>/outbox/<event-id>
it/<ci-run>/<shard>/<scenario-id>/cache/<key>
```

In production object stores, raw paths/prefixes are not authorization. In tests, prefixes provide one layer of ownership; still enforce tenant/service authorization, unique IDs, and owner-scoped cleanup.

### 11.3. When Bit-for-Bit Request Replay Is Required

If a bug depends on a specific ID (e.g., hash partition routing, UUID parsing, or string length), you cannot strip physical IDs from replay. Capture the **exact serialized request/response** with sensitive fields protected, or include the resource namespace inside the seed/replay artifact and run inside an isolated container/bucket. The rule is to **identify which property needs replay**: logical payload or exact wire bytes.

## 12. Generating UUIDs via Seeded PRNG Requires Attention to Version/Variant

`new UUID(random.nextLong(), random.nextLong())` builds a UUID from 128 pseudorandom bits, yet the version and variant bits **are not guaranteed** to be valid version 4. If an API validates UUID v4, the generator must set the proper bits or capture real v4 UUIDs.

You can write a test-only helper:

```java
static UUID seededV4Uuid(SplittableRandom random) {
    long msb = random.nextLong();
    long lsb = random.nextLong();

    msb = (msb & 0xffffffffffff0fffL)
        | 0x0000000000004000L;

    lsb = (lsb & 0x3fffffffffffffffL)
        | 0x8000000000000000L;

    return new UUID(msb, lsb);
}
```

The helper sets version bits to 4 and the RFC 4122/Leach-Salz variant (top two bits of LSB set to `10`). These UUIDs are **predictable given the seed**; use them only for test identities, never for tokens, API keys, session IDs, or security purposes. Across Java/Spring versions, verify `uuid.version() == 4` and variant if the domain enforces them.

### 12.1. Duplicate Seeded UUIDs Across Tests

Two tests using `seed=123` on their first `seededV4Uuid` call will generate the same UUID. Proper UUID formatting alone does not provide isolation. Derive seeds from test+case+record or add run/tenant namespaces; keep uniqueness constraints enabled to catch collisions rather than disabling constraints in tests.

## 13. Random Time and `Clock` Are Two Distinct Sources of Non-Determinism

A generator may derive `createdAt` from a seed, yet the service calls `Instant.now()` during processing and compares against expiry. Running the test at a different wall-clock time can change the outcome for identical inputs.

### 13.1. Inject `Clock` into Time-Sensitive Code

```java
@Service
final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
```

Test bean:

```java
@TestConfiguration
class FixedTimeConfig {

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T00:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

`@Primary` is only needed when the context already defines another `Clock` bean and the test selects the fixed one; ensure the test configuration is imported/activated cleanly without leaking into integration tests expecting real time.

### 13.2. A Fixed Clock in the JVM Does Not Change PostgreSQL `now()`

If SQL uses `now()`/`CURRENT_TIMESTAMP` from the database, a `Clock.fixed` in the Spring service **does not** alter DB time. To test expiry consistently, either pass explicit timestamps into SQL, compare against the DB clock per contract, or use a controlled DB environment. Never assert that app clock and DB clock match when you do not control both.

### 13.3. DST and Time Zones Are Domain Inputs

`Instant` is a point on the timeline; `LocalDateTime` has no time zone; `ZonedDateTime` carries zone rules. A test in `America/New_York` during a DST overlap has two instants for one local time. Generate random timestamps intentionally under an explicit zone/contract; never depend on the CI machine's `ZoneId.systemDefault()`.

## 14. Randomness and Concurrency Are Independent Sources

The same seed does not guarantee the same interleaving:

```java
SplittableRandom shared = new SplittableRandom(seed);

// Unsuitable: sharing instance state across threads.
pool.submit(() -> buildFixture(shared));
pool.submit(() -> buildFixture(shared));
```

`SplittableRandom` is not thread-safe for concurrent shared mutation. Even with `Random` using synchronized/thread-safe calls in some implementations, **which thread gets which value** still varies. Seed each logical worker instead:

```java
List<Callable<Result>> tasks = new ArrayList<>();

for (int workerId = 0; workerId < 4; workerId++) {
    int stableWorkerId = workerId;

    long workerSeed = SeedDerivation.derive(
        masterSeed,
        "ParallelTransfersIT",
        "case-12",
        "logical-worker",
        Integer.toString(stableWorkerId)
    );

    tasks.add(() -> {
        SplittableRandom local =
            new SplittableRandom(workerSeed);

        return performTransferScenario(
            stableWorkerId, local
        );
    });
}
```

Each worker's inputs stay stable regardless of thread scheduling. However, **commit order, lock waits, rollback victims, and message delivery** can still differ. When a bug depends on a specific interleaving, use barriers/latches, fault injection, or a deterministic scheduler harness, and log execution traces at boundaries.

### 14.1. Thread ID Is Not a Logical Worker ID

`Thread.currentThread().getId()`, thread names, and executor scheduling are not guaranteed to match across runs. Deriving seeds from thread IDs makes replay unstable. Assign logical IDs when constructing test tasks instead of relying on OS/JVM runtime thread identity.

## 15. Randomizing Test Order Does Not Alter Business Ordering

Some frameworks can randomize test method execution order using a seed. This helps uncover hidden dependencies between tests, yet suite correctness must never rely on a fixed execution order.

- Every test must seed and clean up the state it owns.
- If a test only passes when run after another test, that is usually a fixture lifecycle bug.
- When test order is randomized, save the order seed/algorithm and test ID list for replay.
- Parallel JUnit scheduling introduces interleavings beyond order; a sort seed does not enforce exact runtime execution order.
- When tests genuinely must run sequentially due to a shared non-isolatable resource, use a justified resource lock or serialized suite, not `sleep`.

### 15.1. Order-Independent Tests

Run `TestA` and `TestB` in both `AB` and `BA` orders with identical business seeds/fixtures and distinct physical namespaces. Both orders must uphold the same logical invariants. If one order fails, inspect shared static RNGs, global DB cleanups, context caches, topic offsets, Redis keys, and racing background workers.

## 16. Faker, Locale, Normalization, and Unicode Data

A seeded faker can generate realistic-looking data, but you must pin the **library version, locale, provider configuration, and seed**. Changing the Faker version or name list can produce different names for the same seed.

### 16.1. Unicode Needs Explicit Cases

```java
List<String> names = List.of(
    "Nguyễn Thị Ánh",
    "Đặng Quốc Bảo",
    "Cafe\u0301",
    "Café",
    "Tên có dấu \"ngoặc kép\"",
    "Hàng một\nHàng hai",
    "100% hoàn tất",
    "A&B",
    "🙂"
);
```

`"Cafe\u0301"` and `"Café"` can be Unicode-normalized to the same NFC form; in source code `\u0301` must be written accurately as the desired Java Unicode escape/combining sequence. Never assume two strings are equal via `String.equals` before normalization.

```java
String canonical = Normalizer.normalize(
    input, Normalizer.Form.NFC
);
```

User-facing encoding tests should include fixed cases for NFC/NFD, UTF-8, HTML escaping, filename/header safety, and overlong strings. Use random generators to combine Unicode cases with other metadata rather than replacing explicit edge cases.

### 16.2. The CI Machine's Default Language Is Not a Fixture Contract

`Locale.getDefault()`, `Charset.defaultCharset()`, and `ZoneId.systemDefault()` vary across environments. When testing currency formatting or CSV exports, pass explicit `Locale.forLanguageTag("vi-VN")`, `StandardCharsets.UTF_8`, and the business `ZoneId`. Log locale/zone in failure reports whenever outputs depend on them.

## 17. Property-Based Testing: Seeds Enable Exploration Then Replay

For example, instead of manually listing every amount combination, a property test generates many `quantity`/`price` pairs and checks the rule:

```text
Property:
  For any valid invoice lines,
  committed invoice total must equal the sum of committed lines
  under the defined rounding/discount policy.
```

A property-based framework like jqwik provides generators, sampling, shrinking, and typically reports the seed on property failure. Illustrative API example:

```java
@Provide
Arbitrary<Long> positivePrices() {
    return Arbitraries.longs()
        .between(1L, 1_000_000L);
}

@Property(tries = 200)
void singleLineTotalMatchesCalculation(
        @ForAll("positivePrices") long price,
        @ForAll @IntRange(min = 1, max = 100)
        int quantity) {

    long expected = Math.multiplyExact(
        price, quantity
    );

    long actual = pricingService.calculate(
        quantity, price
    );

    assertThat(actual).isEqualTo(expected);
}
```

This is a framework-level example requiring jqwik dependencies/imports; it is not built into JUnit Jupiter. For integration tests, each sample needs transaction/fixture ownership and reasonable runtime; avoid spinning up 200 `@SpringBootTest` contexts—reuse the context and create per-sample data carefully.

### 17.1. Replay Capabilities Depend on the Framework

Each framework captures seeds, configurations, and cases differently. With jqwik, when a property fails, the report may provide replay info and a shrinking trace depending on version. Never assume **every** framework or version uses the exact same CLI flag. The key is preserving:

- Property/test ID and engine/library version.
- The actual seed used by the engine.
- Tries count, size/distribution settings, and generator revision.
- The serialized counterexample, especially the shrunk one.
- Database/external state required for reconstruction.

### 17.2. Framework Seed Differs from Suite Master Seed

If a test uses `SplittableRandom` manually while jqwik also seeds its own engine, there are **two sources of randomness**. A global `-Dit.seed` does not automatically control jqwik's engine unless an adapter wires it in. Document clearly which seed drives the fixture builder and which drives the test engine.

## 18. Shrinking and Counterexamples Are More Valuable Than a Lone Seed

Suppose a failure occurs across 100 invoices with 3,200 fields. After shrinking, a counterexample might look like:

```json
{
  "currency": "USD",
  "lines": [
    {"quantity": 1, "unitPriceMinor": 1},
    {"quantity": 1, "unitPriceMinor": 1}
  ],
  "discountMinor": 1
}
```

**This example illustrates structure only**, and does not imply an arithmetic bug on those specific numbers. A real shrinker must preserve business constraints (no negative quantities or missing required fields unless intentional). A minimal counterexample is easy to debug and becomes a permanent regression test.

### 18.1. Minimize Inputs While Preserving Preconditions

If a bug triggers only when:

- Two items share the same external ID and one undergoes retry.
- Item B's timestamp equals item A's, while ID B > ID A.
- Total after discount hits a rounding boundary.

The shrinker must preserve those relationships. Shrinking fields independently without domain awareness can produce invalid inputs that fail with 400 validation errors instead of triggering the original bug.

### 18.2. Replay Priority Order

1. **Exact serialized failing input** (fastest if the payload was safely saved).
2. **Minimized counterexample** promoted into the regression suite.
3. **Case seed + generator revision** to regenerate the sample.
4. **Master seed + test ID/caseIndex** to replay an entire campaign.

If the generator has changed, a captured replay input file is usually more reliable than hoping the same seed reproduces the identical sample.

## 19. Randomized Tests and Fuzz Tests Do Not Share the Same Oracle

**Randomized valid input test:** generates valid payloads and asserts business invariants such as totals, ordering, idempotency, and database state.

**Fuzz/robustness test:** may generate malformed JSON, invalid UTF-8, unexpected fields, partial multiparts, or oversized nested data; asserts the service does not crash, leak secrets, or commit partial state, and returns errors matching the contract. Not every invalid payload maps to the same status code; framework parsers may return 400/413/415/422 depending on endpoint and configuration.

### 19.1. Separate Generators by Input Type

```text
ValidInvoiceGenerator(seed, constraints)
InvalidInvoiceMutator(seed, validFixture)
TransportPayloadFuzzer(seed, HTTP framing policy)
```

A mutation might change just one thing: invalid currency, missing field, shuffled array order, duplicate key, or invalid JSON encoding. Record the mutation label for replay; avoid fuzzing random bytes against shared external providers that might suffer outages or receive sensitive data.

### 19.2. Seeds Do Not Replace Resource Budgets

Fuzzing 1 GB payloads, ZIP bombs, or unbounded recursion can crash CI. Enforce limits on input bytes, record counts, expanded sizes, recursion depth, timeouts, memory/CPU budgets, and container ownership. Parser-error tests must be reproducible without causing real resource exhaustion.

## 20. PostgreSQL Fixtures: Generated from Seed Yet Committed for Real

An integration test using Spring + PostgreSQL should:

1. Derive fixture data from master/test/case seed.
2. Pick tenant/run IDs from a test-owned namespace.
3. Insert rows via JDBC/JPA/migrations matching production schema.
4. **Commit the seed transaction before invoking the API or background worker**.
5. Send requests/commands carrying test-owned keys.
6. Wait for asynchronous effects using bounded observable conditions.
7. Query committed DB state via an independent transaction.
8. Assert invariants and the exact set of rows belonging to the scenario.
9. Clean up test-owned data after background workers have stopped.

### 20.1. Migrations and Constraints Do Not Depend on Seeds

```sql
CREATE TABLE invoice_headers (
    invoice_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    external_id TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    UNIQUE (tenant_id, external_id)
);

CREATE TABLE invoice_lines (
    invoice_id UUID NOT NULL
        REFERENCES invoice_headers(invoice_id),
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL
        CHECK (unit_price_minor >= 0),
    PRIMARY KEY (invoice_id, line_no)
);
```

Example schema only—missing outbox, precision/currency policy, tenant authorization, and lifecycle columns. Generating 100 invoices with random external IDs under a **shared tenant** can cause accidental duplicates; the unique constraint catches collisions, but the test must distinguish deliberate duplicate cases from fixture isolation bugs.

### 20.2. SQL `ORDER BY` Must Be Defined

```sql
-- Row order is not guaranteed:
SELECT invoice_id, total_minor
FROM invoice_headers
WHERE tenant_id = :tenant_id;
```

The same seed does not force PostgreSQL to return rows in the same order. When order matters, add `ORDER BY external_id, invoice_id` or the appropriate business key. When order does not matter, assert using normalized sets/maps instead of `containsExactly(...)` relying on implicit ordering.

### 20.3. DB-Generated Timestamps Can Differ Across Runs

`DEFAULT now()` and generated identity/sequence values are not controlled by the PRNG seed. Never compare exact JSON snapshots containing `created_at`/`BIGSERIAL` when the contract only cares about business values. When verifying time fields, inject time at the proper boundary or assert defined ranges/constraints.

## 21. Spring TestContext and Random Seeds: Bean Lifecycle Matters

A `@SpringBootTest` can cache `ApplicationContext` across multiple test classes. If you define a singleton fixture generator:

```java
@Bean
SplittableRandom sharedRandom() {
    return new SplittableRandom(123L);
}
```

each test consumes subsequent values from the same singleton, so **test order and parallel execution dictate the fixtures**. `SplittableRandom` itself is not thread-safe; sharing an instance in concurrent tests also breaks thread safety.

**Better:** instantiate the generator at invocation/test-method scope:

```java
@Test
void acceptsSeededInvoice(TestInfo info) {
    long caseSeed = SeedDerivation.derive(
        TestSeeds.masterSeed(),
        info.getTestClass().orElseThrow().getName(),
        info.getTestMethod().orElseThrow().getName(),
        "case-0"
    );

    SplittableRandom rng = new SplittableRandom(caseSeed);
    InvoiceFixture invoice = new InvoiceFactory()
        .create(rng, "it-case-0");

    // Invoke application and assert business invariant.
}
```

`TestInfo` and JUnit display names can change if tests are renamed or parameterized; use explicit stable test IDs if replay must survive refactoring. For `@ParameterizedTest`, include the invocation case index or argument identity instead of giving every invocation the same seed.

### 21.1. `@DirtiesContext` Does Not Fix Leaked Data

`@DirtiesContext` affects the Spring context cache; it does not roll back committed rows, purge Kafka messages, or free external objects. A seeded test must manage its own ownership and cleanup rather than "resetting the context" and assuming the environment is clean.

### 21.2. Test-Managed Transactions with Worker Threads

`@Transactional` on a test method is bound to the test thread and does not automatically apply to `@Async`/`ExecutorService` worker threads. If fixtures are inserted inside an uncommitted test transaction and a worker queries the repository, the worker may miss the data or block. Seed fixtures in a committed transaction before starting async work. After the worker completes, query committed state rather than relying on test-end rollback to clean up writes from other threads.

## 22. PostgreSQL Testcontainers: Reproduces the Engine, Not Automatically the State

Illustrative test configuration:

```java
@Testcontainers
@SpringBootTest(
    classes = InvoicingApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class RandomInvoiceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("invoice_it");

    @DynamicPropertySource
    static void dbProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Migrations/fixtures/app endpoints must exist.
}
```

`InvoicingApplication`, endpoints, schemas, and mappers are application collaborators. The PostgreSQL container provides the real engine with production constraints, transaction isolation, and SQL semantics, yet replay still requires:

- Identical logical input rows, application version, and schema migration state.
- Identical seed/generator config and HTTP request serialization rules.
- Data ownership/cleanup; containers may be reused or contexts cached.
- Matching configuration for timezone, locale, DB extensions, and collation where relevant.
- Control over async consumers and external dependencies.
- Assertions over business invariants rather than DB row order or unstable generated IDs.

### 22.1. Testcontainers Mapped Ports Are Not Logical Inputs

Mapped host ports are typically assigned dynamically; the same seed will not yield the same port. When a failure involves connection pools or networking, log the endpoint/config without secrets. Never hardcode `localhost:5432` in shared CI; use `postgres.getJdbcUrl()`/`@DynamicPropertySource`.

### 22.2. Context Cache and Container Lifecycle

A static `@Container` tied to a JUnit class can stop while Spring's cache still holds a reused `ApplicationContext`, leaving its datasource pointing at a dead port. The same seed cannot fix `Connection refused`. Align container/context lifecycles or avoid reusing a context whose backend has stopped.

## 23. Testing APIs with Seeded Payloads and Independent Assertions

A test can generate an invoice from a seed, submit a multipart/JSON request via MockMvc, and then query the DB:

```java
@Test
void storesInvoiceLinesWithCorrectSum() throws Exception {
    long caseSeed = SeedDerivation.derive(
        TestSeeds.masterSeed(),
        "RandomInvoiceIT",
        "storesInvoiceLinesWithCorrectSum",
        "case-0", "v3"
    );

    UUID tenantId = UUID.randomUUID(); // Physical isolation.
    String externalId = "case-" + UUID.randomUUID();

    InvoiceFixture invoice = new InvoiceFactory().create(
        new SplittableRandom(caseSeed),
        externalId
    );

    try {
        mvc.perform(post("/api/v1/invoices")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsBytes(invoice))
                .with(jwt().jwt(token -> token
                    .claim("tenant_id", tenantId.toString())
                ))
            )
            .andExpect(status().isCreated());

        long dbTotal = queryCommittedInvoiceTotal(
            tenantId, externalId
        );

        long expected = invoice.lines().stream()
            .mapToLong(InvoiceLine::totalMinor)
            .reduce(0L, Math::addExact);

        assertThat(dbTotal)
            .as("caseSeed=%016x, externalId=%s",
                caseSeed, externalId)
            .isEqualTo(expected);
    } finally {
        cleanupInvoiceScenario(tenantId);
    }
}
```

**Skeleton:** the domain API may expect a DTO distinct from `InvoiceFixture`; `jwt()` is Spring Security test support and does not verify token signatures. `queryCommittedInvoiceTotal` and `cleanupInvoiceScenario` are helpers you implement, and cleanup must drain outbox/background effects before deleting. `UUID.randomUUID` is used here **for physical isolation**; the randomized business payload from `caseSeed` is replayable, while `externalId` must be captured if a bug depends on the exact identifier.

### 23.1. Be Careful Cleaning Up After Failed Requests

If a request returns 500 after creating outbox/DB rows, `finally` must delete **only** rows owned by this tenant/case and wait for async workers to become quiescent. Never execute `DELETE FROM invoice_headers` without a `WHERE` clause in a shared database. When failures require evidence, log/capture sanitized inputs prior to cleanup.

### 23.2. Do Not Let API Serializers Generate Extra Random Data

If a Jackson DTO mapper injects timestamps or random IDs itself, wire bytes can diverge from `InvoiceFixture` despite identical seeds. Capture serialized request bytes or separate server-generated fields clearly; use canonical JSON comparison when field order is not part of the contract.

## 24. Messaging: Seeding Payloads Does Not Control Delivery Order

An event fixture might look like:

```json
{
  "eventId": "5a574e08-893e-42df-a99c-281c3566a13b",
  "aggregateId": "order-logical-17",
  "sequence": 3,
  "type": "OrderConfirmed",
  "amountMinor": 12500
}
```

This is an illustrative payload, not an event generated from a specific seed. If a Kafka producer uses random partition routing or the broker assigns different offsets, **identical payloads and seeds** still yield different delivery orders, offsets, and timestamps. Tests must distinguish:

- **Input randomness:** event IDs, amounts, and sequences from the generator.
- **Protocol semantics:** partition keys, retries, acks, duplicate deliveries.
- **Worker scheduling:** consumer threads, rebalances, retries.
- **Database effects:** idempotency ledgers, aggregates, outbox.

### 24.1. Test Event Ordering Deliberately

To test handling `sequence=3` arriving before `sequence=2`, do not hope random scheduling creates that order. Send the two events in an orchestrated sequence (or invoke handlers with controlled gates) and wait for terminal processing evidence. Assert version-gap and reordering behavior for the same aggregate ID. With real Kafka, log topic/partition/key/offset and verify partition guarantees; JVM barriers do not control multi-process brokers.

### 24.2. Event IDs Must Be Both Replayable and Isolated

If two CI workers emit the same event ID into a **shared consumer inbox**, worker B's event may be deduplicated as A's. Use test-run/tenant namespaces or broker isolation, and log event ID mappings. When replaying in an isolated environment requiring the exact old `eventId`, include that ID in the artifact.

## 25. External HTTP Dependencies: Seeds Do Not Freeze Remote Data

A test sending a seeded address to a public geocoding API can still get different answers when the provider updates its database or enforces rate limits. For deterministic business integration checks:

- Stub HTTP services with clear request/response contracts and pinned fixture responses.
- Derive request payloads from seeds while fixing external responses per scenario/mock.
- For timeout/rate-limit cases, drive response sequences with stateful stubs or test hooks.
- Record request ID, stub endpoint version, and response scenario in the replay artifact.
- Run only a small set of smoke tests against real provider sandboxes, accepting documented variance.

An HTTP stub returning dynamic random responses must also be seeded/captured if failures depend on them. When a provider generates server IDs or timestamps, log results or assert per contract instead of hardcoding exact outputs.

### 25.1. Do Not Re-Randomize Idempotency Keys on Retries

If `POST payment` times out, retrying the same logical operation must reuse the **same idempotency key**, never calling `UUID.randomUUID()` again. Derive keys from stable operation identities, scope to the tenant, and test unknown-outcome reconciliation. Seeds can help build the logical operation's key, while isolation/ownership against provider sandboxes must still be maintained.

## 26. `SecureRandom` and Production Randomness Must Not Be Used to Replay Fixtures

A security token and a test user name have opposite requirements:

- **Test fixture names/amounts:** require reproducibility; use a PRNG with a logged seed.
- **API keys, password reset tokens, CSRF secrets, session identifiers:** require unpredictability in production; never derive from a public seed.
- **UUIDs used as business IDs:** never treat unpredictability as authorization; use a deterministic PRNG in tests only when type/schema semantics permit.
- **Encryption/signatures:** require proper entropy and key management; tests use dedicated test keys or cryptographic test doubles depending on scope.

### 26.1. Never "Fix Flakiness" with a Fixed Seed in Production Security Code

```java
// DO NOT do this for real tokens:
static final Random TOKENS = new Random(12345L);

String generateResetToken() {
    return Long.toHexString(TOKENS.nextLong());
}
```

Once a seed is guessed, the entire sequence becomes predictable. For production tokens, use `SecureRandom` or an approved token facility; never force deterministic outputs merely so tests can assert exact strings.

### 26.2. Testing Security Randomness by Property

For production code using `SecureRandom`:

- Assert token format, length, and entropy budget per contract.
- Assert no token is reused across a policy-defined sample size, without mistaking a small statistical sample for cryptographic proof.
- Assert expiration, rotation, and authorization behavior work properly.
- Inject a test-only token generator when a workflow test needs a **known** token, without altering the production bean outside tests.
- Never log or embed raw real security tokens in replay artifacts.

`SecureRandom.setSeed(...)` may supplement entropy or affect providers in ways that do not guarantee identical replay across platforms; do not rely on it as a portable API for exact seeded test fixtures.

## 27. Canonicalization and Fixture Fingerprints

Recording `caseSeed` in a failure report is helpful, yet to verify you are replaying **the exact payload**, include a fingerprint of the transmitted data.

### 27.1. Hashing the Actual HTTP Request Bytes

```java
static String sha256Hex(byte[] bytes) {
    try {
        MessageDigest md =
            MessageDigest.getInstance("SHA-256");

        return HexFormat.of()
            .formatHex(md.digest(bytes));
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
            "SHA-256 unavailable", e
        );
    }
}

byte[] requestBytes =
    objectMapper.writeValueAsBytes(request);

String requestSha256 = sha256Hex(requestBytes);
```

`HexFormat` requires Java 17+. This digest hashes the **exact serialized bytes**; it does not prove the server received those bytes if the test sends a different body, nor does it establish semantic JSON equivalence. When saving replay artifacts, store request bytes or the fingerprint alongside serializer version and settings.

### 27.2. JSON Can Share Semantics While Differing Byte-for-Byte

Two JSON objects with identical key/value semantics can differ in field ordering, whitespace, Unicode escapes, or number formatting:

```json
{"a":1,"b":2}
```

```json
{"b":2,"a":1}
```

SHA-256 over the raw UTF-8 bytes of these two snippets differs. If the invariant only concerns JSON semantics, parse into a model and compare via a defined canonical form or field by field; if exact wire replay is needed, persist the **raw bytes** sent. Do not assume enabling map-key sorting in Jackson solves every JSON canonicalization rule (numbers, Unicode, duplicate keys, arrays).

### 27.3. Never Hash Unnormalized Data and Compare Post-Normalization

If an application normalizes user names from NFD to NFC, the raw input hash differs from the canonical stored representation; state clearly which boundary each digest covers:

- `requestSha256`: bytes before API submission.
- `normalizedPayloadSha256`: canonical model after validation.
- `storedRowFingerprint`: database state of business fields.
- `eventPayloadSha256`: payload bytes emitted to the broker.

Do not lump them all under "fixture checksum", which triggers false mismatches whenever representations are intentionally transformed.

## 28. Replay Artifacts: What Must Be Saved When CI Fails

An example record:

```json
{
  "testId": "InvoiceBatchIT.randomizedAmounts",
  "masterSeedHex": "6a09e667f3bcc909",
  "caseIndex": 37,
  "caseSeedHex": "9a7d14e37f820105",
  "generatorId": "invoice-fixture-v3",
  "generatorLibrary": "in-repo",
  "javaVersion": "21",
  "applicationRevision": "git-revision-placeholder",
  "schemaRevision": "migration-version-placeholder",
  "dbEngine": "PostgreSQL 16",
  "timeZone": "UTC",
  "locale": "vi-VN",
  "requestSha256": "sha256-hex-placeholder",
  "resourceNamespace": "ci-run/shard/scenario",
  "failureCategory": "TOTAL_MISMATCH",
  "caseArtifact": "sanitized-invoice-case-37.json"
}
```

The digests, revisions, and artifact values here are **illustrative placeholders**, not real hashes. Real runs must record computed values. Never put raw PII, access tokens, DB passwords, presigned URLs, or sensitive financial payloads into logs; store synthetic or redacted data in artifact storage protected by ACLs and retention policies.

### 28.1. Seed, Generator Version, and Schema Are the Minimum Set

Replaying a failure backed by PostgreSQL data requires more than the input PRNG seed: schema migrations, initial datasets, container image versions, application revisions, and relevant configuration. If a reproducer fails in a new environment, inspect the **input fingerprint** before concluding the bug disappeared.

### 28.2. Never Expose a Seed If It Touches a Security Boundary

Fixture PRNG seeds can normally be logged. However, if a seed is misused to generate real tokens or secrets, publishing the seed leaks the secret; the fix is separating generators cleanly, not hiding test seeds while keeping weak tokens.

### 28.3. Distinguish Test Invocation from Logical Case

`ciRunId`, `shard`, and `attempt` can change on replay; `testId`, `caseIndex`, `generator revision`, and logical payload seed should remain unchanged. When failures depend on cross-test contention, also record physical namespaces, interleavings, and resource ownership because logical inputs alone are insufficient.

## 29. A Loop Capable of Replaying **an Exact Case Index**

If CI runs 100 random cases and case 37 fails, developers should not have to rerun all 100 cases hoping side-effect ordering repeats. With per-case derivation, you can execute only case 37.

```java
@Test
void randomizedInvoicesAreConsistent() throws Exception {
    long masterSeed = TestSeeds.masterSeed();
    int selectedCase = Integer.parseInt(
        System.getProperty("it.case", "-1")
    );

    for (int index = 0; index < 100; index++) {
        if (selectedCase >= 0 && selectedCase != index) {
            continue;
        }

        long caseSeed = SeedDerivation.derive(
            masterSeed,
            "InvoiceBatchIT",
            "randomizedInvoicesAreConsistent",
            Integer.toString(index),
            "generator-v3"
        );

        InvoiceFixture fixture = new InvoiceFactory()
            .create(
                new SplittableRandom(caseSeed),
                "logical-invoice-" + index
            );

        long actual = executeAndReadCommittedTotal(
            fixture, index
        );

        assertThat(actual)
            .as(
                "case=%d master=%016x caseSeed=%016x",
                index, masterSeed, caseSeed
            )
            .isEqualTo(fixture.totalMinor());
    }
}
```

**Important:** `executeAndReadCommittedTotal` must allocate per-case tenant/external operation IDs, clean up owned rows properly, and assert header/line side effects; this is only a skeleton. If `selectedCase` falls outside 0–99, the loop runs zero cases and gives a **false green**. Production-quality harnesses must validate `selectedCase == -1` or within range and fail otherwise.

### 29.1. Passing Case Selection to the Test JVM

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    systemProperty(
        "it.seed",
        System.getProperty(
            "it.seed", "6a09e667f3bcc909"
        )
    )

    systemProperty(
        "it.case",
        System.getProperty("it.case", "-1")
    )
}
```

Example:

```text
./gradlew test \
  --tests "example.InvoiceBatchIT.randomizedInvoicesAreConsistent" \
  -Dit.seed=6a09e667f3bcc909 \
  -Dit.case=37
```

This command example uses POSIX shell line continuations; on Windows PowerShell, put it on one line or use PowerShell's continuation character. The `--tests` filter may vary with actual package names and Gradle/plugin versions. For a Markdown-only task, this is reference guidance, not an executed command.

### 29.2. Define Oracles Independently of the Generator

If `fixture.totalMinor()` is computed by the generator using the same buggy business algorithm, the assertion loses strength. For simple domains, compute expected values via an independent reference path or query `SUM(quantity * price)` over committed line rows and compare against the header. Properties independent of sample selection retain long-term value.

## 30. Verifying the Generator Is **Truly** Deterministic

Write tests for the fixture generator itself:

```java
@Test
void sameCaseSeedProducesSameInvoice() {
    InvoiceFactory factory = new InvoiceFactory();
    long seed = 0x2B992DDFA23249D6L;

    InvoiceFixture first = factory.create(
        new SplittableRandom(seed),
        "invoice-1"
    );

    InvoiceFixture second = factory.create(
        new SplittableRandom(seed),
        "invoice-1"
    );

    assertThat(second).isEqualTo(first);
}
```

Java `record` types and immutable lists simplify structural equality checks. If a fixture pulls in `Instant.now()` or a global random UUID, this test catches the out-of-seed dependency immediately.

### 30.1. Verify Domain Isolation

If amounts derive from the `amounts` domain and names from `names`, adding a random call in the name generator must not alter the amount list; write tests comparing sub-seed outputs. If test reordering changes fixtures, hunt down global state or singleton PRNGs.

### 30.2. Do Not Require Two Different Seeds to Yield Different Payloads

Two different seeds **can** yield identical payloads with positive probability, especially over small domains (booleans, small enums). Never assert `fixture(seedA) != fixture(seedB)` on a single sample as a hard guarantee; to verify generator diversity, check distributions statistically across many seeds with explicit tolerances, or design deterministic coverage buckets.

### 30.3. Golden Fixture Snapshots Need Explicit Versioning

A snapshot test checking exact generated JSON bytes catches unintended generator changes, yet when a library or serializer version is deliberately upgraded, the snapshot must be reviewed and updated. Never ignore mismatches by auto-updating snapshots in CI and reporting pass; distinguish generator changes from production business regressions.

## 31. Tests Still Flaky Despite Fixed Seeds: Look Elsewhere

A test with the same seed failing 1 out of 100 runs can stem from:

- An async consumer not yet finished when assertions run.
- The test thread managing a different DB transaction than the worker thread.
- Two concurrent requests executing in a different order.
- A SQL query missing `ORDER BY`.
- Shared H2/Testcontainers/Redis/Kafka state across tests.
- Clock/timezone/DST differences across environments.
- External HTTP provider timeouts or rate limits.
- Global static state or a singleton faker/random persisting across methods.
- Thread/connection pool starvation, deadlocks, or partial retries.
- Testcontainers restarts leaving a cached Spring context pointing at an old endpoint.
- Test assertions checking `COUNT(*)` too early.
- Production code calling `Math.random()`, `UUID.randomUUID()`, or uninjected clocks.
- Input generator and test engine using two separate seeds.

### 31.1. Triage Before Changing the Seed

1. Compare the captured request fingerprint of the green run and red run.
2. If they differ: suspect generator, seed, serialization, call order, or locale.
3. If identical: compare initial committed DB fixture snapshots and schema/config.
4. If initial state matches: compare operation traces, commits, outbox rows, Kafka offsets, and thread interleavings.
5. If failures occur only in CI: inspect pool sizes, CPU/cgroup quotas, timeouts, and container lifecycles.
6. Fix the underlying race, observation, or cleanup bug; never merely "pin the seed" and call it done.

## 32. Stress Campaigns and Regression Replay Are Distinct Suites

**Regression tests:** execute fixed inputs from past bugs; must be fast, stable, and diagnostic.

**Exploratory seeded campaigns:** sweep many seeds to uncover unknown combinations; save failing seeds/cases; enforce time and CPU caps.

**High-contention stress tests:** run concurrent workers and retries; seeds fix inputs while thread scheduling stays non-deterministic; failures require operation traces or fault hooks to preserve concurrency counterexamples.

### 32.1. Organizing CI by Cadence

| Group | Data | Timing |
|---|---|---|
| Fast commit tests | Golden fixtures, fixed seeds, edge cases | Every push |
| PostgreSQL integration | Fixed/replayable seeded scenarios | Every push/PR |
| Property-based core | Bounded tries, known seeds + captured errors | PR/nightly per budget |
| Rotating seed campaign | Master seed per CI run, always logged | Nightly/periodic |
| Contention stress | Seeds + concurrent threads + traces | Nightly/targeted |
| Provider sandbox smoke | Few test-owned requests, no destructive fuzzing | Per release/deployment |

A slow PR suite adds little quality if failures cannot be replayed. Prefer **fewer cases with strong oracles and clear metadata** over millions of meaningless values.

## 33. Parallel CI: Independent Shards with a Replay Contract

Suppose a build has four shards:

```text
CI_RUN_ID=123456
SHARD_INDEX=0,1,2,3
MASTER_SEED=6a09e667f3bcc909

Case seed:
  derive(masterSeed, testId, caseIndex, generatorRev)

Physical namespace:
  ciRunId + shardIndex + scenarioInvocationId
```

**Do not include `shardIndex` in the case seed** if case 37 should generate the same logical payload regardless of which shard CI assigns it to. Include it in the seed only when deliberately partitioning a search space across shards; in that case, log the shard identity for replay, noting that re-sharding alters data.

### 33.1. Ownership-Based Cleanup

- PostgreSQL: per-scenario tenant/testRun ID, committed cleanup after workers stop.
- Kafka: scoped topic/group namespaces or IDs; never reset offsets on shared groups.
- Redis: test-owned key prefixes; never `FLUSHDB` a shared instance.
- Object store: per-run bucket/prefix/versions; never delete another worker's buckets.
- HTTP stubs: isolated sessions/correlations, reset after terminal callbacks.
- Executors: cancel/join before deleting DB fixtures.
- Test hooks: keyed by scenario ID, no global singleton flags.

### 33.2. Same Seed on Two Shards Can Be Valid

Two CI shards can execute the same regression inputs to check repeatability as long as their physical namespaces do not collide. What to avoid is two shards inserting `externalOrderId=logical-37` into the **same tenant** of a shared database where a uniqueness constraint blocks one shard. Never "fix" this by dropping the unique constraint—separate the tenant/scope instead.

## 34. Matrix for Testing Seeds, Fixtures, and Reproducibility

The following scenarios separate **deterministic inputs**, **environment isolation**, **concurrency**, and **failure replay**. Not all of them require HTTP + Kafka + PostgreSQL; pick the narrowest layer able to catch the defect, adding full-stack tests for critical boundaries.

| ID | Scenario | Core Assertion |
|---|---|---|
| D01 | Two `Random` instances, same seed/calls | Identical sequence |
| D02 | Two `SplittableRandom` instances, same seed/calls | Identical sequence under pinned runtime |
| D03 | Different seeds, small domain | Do not assert every single sample must differ |
| D04 | Unseeded default random | Review/test flags out-of-seed source |
| D05 | Master seed from CLI | Test JVM receives exact seed |
| D06 | Hex seed with high bit set | 64-bit parsing/formatting accurate |
| D07 | Malformed seed syntax | Fail fast, never fall back silently to default |
| D08 | Same master+testId+caseIndex | Identical derived case seed |
| D09 | Reorder JUnit methods | Case fixtures unchanged |
| D10 | Add a new test | Existing tests' seeds unchanged |
| D11 | Add a record field | Other records' seeds stay stable |
| D12 | Change generator algorithm | Revision bumps, replay artifacts preserved |
| D13 | Ambiguous concatenated hash labels | Length prefixing prevents aliasing |
| D14 | Unicode NFC/NFD labels | Explicit normalization policy |
| D15 | Singleton RNG state | Independent of test order |
| D16 | Two threads sharing `SplittableRandom` | Replaced with per-worker derived seeds |
| D17 | Two logical workers with swapped scheduling | Each worker receives identical inputs |
| D18 | Same seed, different thread interleaving | Do not claim deterministic races |
| D19 | Name-based UUID fixture | Version=3 properly recognized |
| D20 | Seeded UUID v4 helper | Version/variant bits valid |
| D21 | Two CI shards with same seed | Physical IDs do not collide |
| D22 | Database sequence ID gaps | Tests do not hardcode generated IDs |
| D23 | SQL without `ORDER BY` | Tests do not rely on row order |
| D24 | `HashMap`/`Set` iteration changes | Sorted or derived by logical key |
| D25 | Fixed `Clock` in JVM | Application time stable |
| D26 | PostgreSQL `now()` differs from Clock | Never assume both clocks shift together |
| D27 | UTC vs. local timezone | Explicit locale/timezone |
| D28 | DST gap/overlap | Deterministic edge cases covered |
| D29 | Faker version/locale change | Generator revision / captured input |
| D30 | Unicode accents and combining forms | Explicit NFD/NFC tests |
| D31 | Random valid invoice | Totals/committed lines valid |
| D32 | One beyond max input | Validation rejects per contract |
| D33 | Duplicate external ID | Unique/idempotency semantics hold |
| D34 | Accidental generator duplicate | Distinguished from deliberate collision |
| D35 | Differing JSON key order | Semantic vs. byte fingerprint clear |
| D36 | Exact request bytes replayed | Request SHA-256 matches |
| D37 | Shrink produces invalid input | Domain preconditions preserved |
| D38 | jqwik engine seed vs. fixture seed | Both captured when needed |
| D39 | Single replay `caseIndex=37` | Input matches campaign case 37 |
| D40 | Invalid `caseIndex` | Fails instead of false green |
| D41 | Case 37 alone differs from full run | Per-case isolation/cleanup fixed |
| D42 | `@Transactional` test with async worker | Seed data committed beforehand |
| D43 | Dynamic PostgreSQL Testcontainer port | `DynamicPropertySource` accurate |
| D44 | Spring cached context hits stopped port | Container/context lifecycles aligned |
| D45 | Same-seed Kafka event on shared group | Isolated namespace/eventId |
| D46 | Duplicate event delivery | Completed deliveries and idempotency verified |
| D47 | HTTP timeout with provider-assigned external ID | Unknown outcome captured/reconciled |
| D48 | Red test turns green on same-seed rerun | Inspect state/clock/interleaving |
| D49 | Nightly rotating seed failure | Seed + minimized case persisted |
| D50 | Four CI workers in parallel | No cross-worker DB/cache leaks |
| D51 | Seed reused for reset token | Security violation; separate generators |
| D52 | Same byte fingerprint, different DB state | Inspect initial state/migrations |
| D53 | Same body and DB, different Kafka order | Trace partition/offset/delivery |
| D54 | Random campaign exceeds timeout/memory | Bounded cases/resources |
| D55 | Outbox job still running during cleanup | Stop/join before deleting |

### 34.1. Grouping Tests by Purpose

**Generator-level (D01–D20):** fast, no Spring context; verifies domain seeds, UUIDs, Unicode, and independent streams.

**Repository/API integration (D21–D43):** requires real PostgreSQL, controllers, services, transactions, and business invariants.

**Async/CI replay (D44–D55):** checks container lifecycles, broker/HTTP boundaries, namespace ownership, failure artifacts, and parallel execution limits.

Never replace unit-level seed tests with hundreds of DB calls; equally, never claim deterministic fixtures mean PostgreSQL or event processing is deterministic.

## 35. Diagnosing Tests That Remain Flaky Despite Seeds

| Symptom | Suspect | Check |
|---|---|---|
| Same seed, different JSON request | PRNG call order/serializer/locale | Compare request SHA, generator version |
| Same seed, different amounts after refactor | Generator consumes extra random call | Domain-level derived seeds |
| Test A passes alone, fails after B | Singleton random / shared static cache | Per-test generator, ownership |
| Replaying case 37 alone does not fail | Cases 0–36 created shared DB state | Per-case seeding/cleanup |
| Input IDs differ on CI rerun | `UUID.randomUUID` / DB sequence | Map physical vs. logical IDs |
| Same business seed, key collision in CI | Shared tenant/topic/cache namespace | Unique per-invocation namespace |
| Test total wrong only in another locale | Number formatting/currency defaults | Explicit locale/rounding policy |
| Timestamp varies per run | `Instant.now` / DB `now()` | Inject Clock / explicit DB time |
| PostgreSQL returns rows in different order | Missing `ORDER BY` | Order by stable keys or compare sets |
| HTTP JSON byte hash differs, semantics match | Key order/whitespace/encoding | Define canonical form vs. raw bytes |
| Kafka offset differs under same seed | Broker partition/consumer state | Assert event content and IDs |
| Kafka inbox duplicate on shard B | Shared event IDs/consumer group | Isolation, per-worker IDs |
| Error occurs 1/100 times with same seed | Thread scheduling/async timing | Latches/probes/await committed state |
| `TimeoutException` under heavy CI load | Pool starvation/dependency latency | Thread/DB pool diagnostics |
| PostgreSQL `Connection refused` mid-suite | Context cache points to stopped container | Lifecycle alignment |
| Bug vanishes when seed changes | Input-driven bug or state reset | Replay captured payload and DB state |
| Shrinker fails to reproduce | Generator changed / precondition lost | Persist minimized example |
| Fuzzer blows RAM | Unbounded payload/expanded data | Size/count/time caps |
| Fixed seed stays green while new bugs slip | Frozen coverage | Rotating seed campaigns |
| CI logs leak sensitive payloads | Uncontrolled artifact logging | Sanitization, ACLs, retention |
| Case 100 has corrupted data | Shared PRNG state / aliased mutable objects | Independent immutable fixtures |
| Same seed, different expected value | Oracle reads clock/random/global state | Independent reference calculation |
| Job/consumer runs after cleanup | Background worker not quiescent | Stop/join before deleting |
| Deterministic `eventId` collides with real user | Unscoped test IDs in shared environment | Separate sandbox/namespace |
| CI rerun turns green after red run | Rerun generates brand-new inputs | Preserve failing seed/counterexample |

### 35.1. Five-Layer Investigation Process

1. **Input:** master/case seed, generator revision, serialized request bytes, and input SHA.
2. **State:** committed DB fixtures, schema migrations, cache/topic contents, external stub state.
3. **Operation:** service calls, transaction commits/rollbacks, HTTP responses/errors, outbox actions.
4. **Scheduling:** threads/barriers, consumer delivery, retries, clocks/timeouts, pool pressure.
5. **Environment:** JDK, locale/zone, container images, Testcontainers/SDK/Spring versions, CI resources.

If layer 1 differs, fix/capture the generator first. If layer 1 matches but layer 2 differs, inspect fixture cleanup/isolation. If layers 1–2 match yet outcomes differ, hunt down non-deterministic execution or dependency behavior—never just change the seed.

## 36. Practice Exercise: Invoice API with Random Fixtures and Failure Replay

**Context:** the `invoicing` service handles `POST /api/v1/invoices` via Spring MVC. Requests have 1–5 lines, quantity 1–10, and bounded `unitPriceMinor`; the server writes `invoice_headers`/`invoice_lines` to PostgreSQL and creates an outbox event. CI runs scenarios with a rotating master seed; one day, the total calculation fails on case 37 under a specific discount/rounding combination.

### 36.1. Generator Design

```text
masterSeed         = system property it.seed
testId             = InvoiceBatchIT.randomizedInvoicesAreConsistent
caseIndex          = 0..99
generatorRevision  = invoice-fixture-v3

Derived caseSeed   = SHA-256(masterSeed,testId,caseIndex,revision)[0:64bit]
Derived domains:
  customerSeed     = derive(caseSeed, customer)
  amountsSeed      = derive(caseSeed, amounts)
  discountSeed     = derive(caseSeed, discount)
  noteSeed         = derive(caseSeed, note)

Physical resource:
  tenantId         = new UUID per test invocation
  externalId       = business logical ID mapped to that tenant
  outbox eventId   = test-owned operation ID
```

The generator must produce valid payloads; critical edge cases like 0/maximum amounts and duplicate external IDs belong in explicit scenarios. Log the hex seed, case index, and generator revision on test failure.

### 36.2. Given–When–Then

```text
Given:
  PostgreSQL Testcontainer with real migrations.
  Tenant T and invoice logical key K owned by test invocation.
  Case 37 generated from masterSeed M + generator v3.
  Input JSON bytes B, digest H=SHA-256(B).
  DB contains no invoice for K.

When:
  POST /api/v1/invoices with B and auth tenant T.
  Service validates, persists header/lines/outbox, and commits.
  Test reads DB state via separate committed transaction.

Then:
  One header for (T,K), exact N lines.
  Header total equals sum per rounding/discount contract.
  Outbox event payload matches invoice/business version.
  No rows leak into other tenants.
  Test failure message includes M, caseIndex, caseSeed, and H.
```

### 36.3. Local Failure Replay

Sequence:

1. Retrieve master seed, case index, generator revision, and artifact hash from CI.
2. Run the exact JUnit method with `-Dit.seed` and `-Dit.case` if the build forwards properties.
3. Verify the request bytes' SHA-256 against the old artifact.
4. If the hash differs, check generator revision, JDK/locale/serializer settings, and refactored seed labels.
5. Once the hash matches, recreate database migrations/fixture state and external stubs per recorded env.
6. If the bug does not trigger despite matching inputs/state, check thread order, worker completion, time/clock, and side effects.
7. Shrink the failing invoice payload while preserving validation preconditions.
8. Add the minimized invoice as a fixed regression test while keeping the randomized campaign to uncover other bugs.

### 36.4. Note on Case Isolation

If cases 0–36 left outbox rows inside the same tenant and case 37 runs in an **uncleaned** database, replaying case 37 alone may differ from the campaign. Two options:

- Allocate a tenant/run ID and clean up **per case** before the next case; each case is independent.
- Or treat the campaign as a stateful scenario and persist the **full sequence of inputs and committed effects** from 0 through 37, not merely case 37's seed.

For most integration tests, the first approach is simpler. A good property test keeps samples independent unless the goal is explicitly stateful model-based testing.

### 36.5. Testing Async Outbox at the Right Boundary

Asserting that an outbox row committed does not mean the Kafka consumer received the event. If the test needs terminal consumer effects, use Awaitility on an event-specific processed marker—never `Thread.sleep(1000)`. Log offset/partition/delivery attempts only when relevant to failure. During cleanup, stop the test consumer/relay before deleting invoice rows to prevent late writes after the test.

## 37. Extended Labs: Fixed Inputs That Still Uncover Bugs

### 37.1. Lab A — Implementing `SeedDerivation` and Testing Domain Isolation

**Task:** from master seed M, generate 10 case seeds for `InvoiceIT` with two domains `name` and `amount` per case. Prove:

- Same M/testId/case/domain -> same seed/data.
- Reversing case execution order does not alter case 3's values.
- Adding a `random.nextInt()` call in the `name` generator does not alter `amount`.
- Case labels containing `:` or `/` do not collide due to string concatenation.
- Generated data still satisfies the invoice contract.

**Deliverables:** generator unit tests, table of hashes/seeds per case, label-encoding and generator-revision documentation.

### 37.2. Lab B — Seeded Unicode Fixtures

**Task:** generate 20 customer names/notes from a seed, deliberately mixing Vietnamese text, NFC/NFD, quotes/CRLF, emojis, and upper length boundaries. Submit via HTTP JSON, read committed PostgreSQL rows, and serialize responses.

**Criteria:** exact Unicode round-trip per normalization contract; invalid control characters rejected/escaped properly; no errors from platform default encoding. Mandatory edge cases must not rely on random probability to appear.

### 37.3. Lab C — Two CI Shards, One Business Seed

**Task:** two JUnit test invocations share the same master seed and testId/caseIndex; they generate the same logical invoice payload yet distinct physical tenant IDs. Run both concurrently against a shared PostgreSQL container.

**Criteria:** logical field hashes match; keys/tenants/resources do not collide; unique constraints remain active; both commit cleanly; cleanup A does not delete B's rows; both pass standalone and in parallel.

### 37.4. Lab D — A Failure Appearing Only When Case 37 Runs After Prior Cases

**Task:** intentionally introduce a shared mutable singleton state or DB outbox leak across samples 0–36; observe that case 37 passes alone despite using the same seed. Redesign per-case transactions/namespaces and drain async writers.

**Criteria:** each case runs independently; exact request SHA matches standalone and in-campaign; CI has no test-order dependence.

### 37.5. Lab E — Property-Based Shrinking

**Task:** use jqwik/QuickTheories/equivalent engine to generate invoice lines and check the property `header total = sum of committed lines`. Deliberately inject a rounding bug in a test-only implementation and capture the minimal counterexample.

**Criteria:** failure report includes engine seed, generator version, and minimized input; the bug replays via a fixed regression case without rerunning random search. The shrinker never turns a valid invoice into a malformed input that triggers an unrelated error.

### 37.6. Lab F — Time and Seeds

**Task:** fixtures generate `expiresAt` from a seed; the service checks `Instant.now(clock)`. Run the same input with two `Clock.fixed` values before and after the expiry boundary.

**Criteria:** outcome changes only when the clock input changes; no `Thread.sleep`; verify DB-generated `now()` is not mistaken for the controlled Java clock.

### 37.7. Lab G — Messaging Replay

**Task:** generate a deterministic event payload and a consistent logical event ID within an isolated Kafka group. Deliver twice intentionally, verifying consumer idempotency and committed effects. Rerun with the same seed under different consumer scheduling/offsets.

**Criteria:** business effects remain accurate despite differing broker offsets; await terminal completion of both deliveries instead of checking row existence right after the first event.

### 37.8. Lab H — Failure Artifacts and Data Protection

**Task:** write a test-only logger saving seed/testId/case/generator revision/request SHA, sanitized payload, and environment summary on assertion failure.

**Criteria:** artifact allows input replay; excludes tokens/passwords/PII; enforces retention/ACLs; if generator version changes, hash mismatches are detected and guide the user to the exact input.

## 38. Self-Assessment Questions

1. What is a seed, and why is a PRNG different from a cryptographic random source?
2. Do two `new Random(seed)` instances always produce the same sequence when called with the same methods and order?
3. Why can adding a single call to a generator shift subsequent fields?
4. Why should a test suite avoid sharing one `SplittableRandom` singleton?
5. How do a global seed and a per-case seed differ in replayability?
6. Why should a case's seed be derived from a stable test ID and case index?
7. Does using Java `String.hashCode()` as the sole namespace across millions of records guarantee collision avoidance?
8. What ambiguity does length-prefixing labels in a derivation function prevent?
9. Is `SplittableRandom.split()` on a shared parent across threads safe and deterministic in assignment?
10. Why are thread IDs a poor seed source across runs?
11. Which UUID version does `UUID.nameUUIDFromBytes` produce?
12. Why does `new UUID(nextLong(),nextLong())` not guarantee a valid UUID v4?
13. Should a UUID generated from a seeded PRNG be used as a password reset token?
14. How can the same seed across two CI shards cause a unique constraint violation?
15. How should business fixture seeds and physical resource namespaces be separated?
16. If a failure depends on the exact UUID string in the request, what must be saved for replay?
17. Does PostgreSQL `BIGSERIAL` guarantee identical IDs after rollbacks or reruns?
18. Why can a SQL `SELECT` without `ORDER BY` make a test unreproducible despite identical inputs?
19. If input comes from a `HashMap`, should iteration order decide which item gets which random value?
20. Does `Clock.fixed` change PostgreSQL `now()`?
21. Why can a seeded input timestamp yield different outcomes when a service calls `Instant.now()`?
22. Is `ZoneId.systemDefault()` suitable for tests that must remain stable across multi-region CI?
23. If the generator locale or Faker version changes, is the old seed enough to replay?
24. How do Unicode NFC and NFD differ in exact-byte assertions?
25. Why do boundary examples require fixed tests instead of relying on random sampling?
26. Why can computing expected values in a generator using the same logic as production hide bugs?
27. How does property-based testing differ from randomized example tests?
28. What does shrinking provide, and why must a shrinker preserve domain preconditions?
29. When a generator library upgrades versions, what value does an exact serialized counterexample hold?
30. Are jqwik's engine seed and the fixture's `it.seed` necessarily the same value?
31. Why must you never assert that every pair of distinct seeds produces distinct payloads?
32. How does SHA-256 over raw JSON bytes differ from semantic JSON equivalence?
33. Which fields besides the seed must a replay artifact record?
34. Why must logging a seed never include raw access tokens or PII?
35. What design is needed to replay only case 37 out of a 100-case test?
36. When case 37 fails only after cases 0–36, what state issue does that suggest?
37. Does `@Transactional` on a test method automatically propagate to worker threads?
38. How can Spring TestContext cache cause connections to a stopped Testcontainer?
39. Do identical event payloads and seeds guarantee identical Kafka offsets and consumer execution order?
40. Why wait for the duplicate consumer invocation to reach a terminal state before asserting inbox row count?
41. If a test with the same seed fails intermittently 1/100 times, what should you inspect first?
42. How do rotating-seed campaigns differ in purpose from fixed regression seeds?
43. When changing CI sharding, should business case seeds depend on shard ID?
44. If a real HTTP provider updates its data hourly, does seeding fixtures control the provider's response?
45. When retrying a timed-out payment, why must you keep the same idempotency key?
46. If a test fixture generates invalid JSON without recording the mutation label, why is it hard to replay?
47. What is the trade-off between storing full request bytes versus only SHA-256?
48. When testing wire bytes, can you keep only semantic payloads and drop headers/IDs?
49. If a test uses no randomness yet remains flaky, can a seed fix the root cause?
50. How do you distinguish "failed to reproduce input" from "identical input, different environment/operation"?

## 39. Checklist for Controlling Seeds and Random Data in Integration Tests

- [ ] Every randomized test has a stable logical test ID and case index.
- [ ] Master seed has a clear default, can be overridden locally/in CI, and is logged.
- [ ] CLI seed parser has a format contract and tests invalid values and 64-bit edges.
- [ ] Gradle/Surefire/test runners forward the seed property to the test JVM properly.
- [ ] Each case derives its own seed without requiring prior cases to run to reproduce input.
- [ ] Seed derivation uses canonical field encoding and explicit domain labels.
- [ ] Generator revision/algorithm/JDK dependencies are pinned or recorded in artifacts.
- [ ] PRNGs do not use shared mutable singletons across tests or threads.
- [ ] `SplittableRandom` instances are owned by a single thread/invocation when used.
- [ ] Logical worker/record IDs determine sub-seeds, not OS thread IDs.
- [ ] Adding a field/record does not accidentally shift random sequences in other domains.
- [ ] Random data satisfies domain constraints when testing valid paths.
- [ ] Invalid data generators/mutators are separated and emit mutation labels.
- [ ] Critical boundary cases have fixed tests rather than waiting on random chance.
- [ ] Fixture generators do not copy production oracle/business-logic bugs.
- [ ] Monetary calculations have explicit numeric types and rounding policies.
- [ ] Fixture UUIDs use valid version/variant bits when validated by APIs.
- [ ] Seeded UUIDs are never used for real secrets or tokens.
- [ ] Production `SecureRandom` is never replaced with a fixed PRNG just to pass tests.
- [ ] Logical test payloads and physical resource IDs are kept separate.
- [ ] CI workers sharing a seed still get isolated tenant/schema/topic/cache/object namespaces.
- [ ] Shared DB sequences/Redis/Kafka state are never reset to force identical random IDs.
- [ ] Database-generated IDs are read from return values, never hardcoded.
- [ ] SQL queries assert ordering only with an explicit `ORDER BY`.
- [ ] Unordered collections are normalized/sorted before exact comparisons if needed.
- [ ] Clock/timezone/locale/charset are injected and logged per contract.
- [ ] Java `Clock.fixed` is never mistaken for controlling SQL `now()`.
- [ ] Faker/provider library versions, locales, and seed configs are saved when used.
- [ ] Mandatory Unicode/encoding edge cases have dedicated fixtures.
- [ ] Spring test seed data is committed before async workers read it.
- [ ] Test-thread rollback is not relied upon to clean up committed worker effects.
- [ ] PostgreSQL Testcontainers run real engine/schema migrations when appropriate.
- [ ] Spring context cache and container lifecycles never point to stale mapped ports.
- [ ] API assertions check committed DB state and side effects, not just HTTP status.
- [ ] Raw JSON bytes vs. semantic comparison are kept distinct in digests/assertions.
- [ ] Messaging tests do not infer Kafka ordering/offsets from PRNG seeds.
- [ ] External provider responses are stubbed/pinned for deterministic contract tests.
- [ ] Idempotency keys stay constant across retries of the same logical operation.
- [ ] Property-based tests capture engine seed, tries, distribution, and counterexample.
- [ ] Shrinking preserves valid domain preconditions and the original defect.
- [ ] Tests support replaying a single case index and reject invalid selected indices.
- [ ] Single-case replay does not depend on state left by preceding cases.
- [ ] Failure artifacts capture seed, case, generator revision, input fingerprint, and environment.
- [ ] Exact sanitized requests/counterexamples are retained when long-term replay is needed.
- [ ] Tokens/passwords/PII or shared sandbox secrets are never logged.
- [ ] Replay first checks the input SHA before comparing business outcomes.
- [ ] If inputs match yet results differ, inspect state, clock, scheduling, network, and containers.
- [ ] Asynchronous assertions use bounded waits backed by business completion evidence.
- [ ] Background writers/consumers are stopped before deleting test-owned fixtures.
- [ ] Cleanup deletes only the test's tenant/scenario/run, never truncating shared tables or flushing shared Redis.
- [ ] Fixed regression seeds run fast on PRs; rotating-seed campaigns are budgeted for nightly runs.
- [ ] Stress concurrency reports do not claim determinism solely from seeds.
- [ ] Tests pass standalone, reordered, in the full suite, and in parallel CI without coupling.
- [ ] Reports document the verified boundaries and what seeds do not control.

## Conclusion

**Seeds are valuable when turning random data into regeneratable data, yet seeds must never substitute for state and concurrency management.** The same seed produces the same input only when the algorithm, call sequence, labels, generator revision, and data-generation environment align. A test can still flake due to real clocks, unordered SQL, threads, brokers, or shared fixtures.

A durable design flows from **master seed -> test/case/domain/record seeds**, uses domain-constrained generators, separates logical payloads from resource namespaces, and records seeds + minimized counterexamples + request fingerprints in artifacts. Fixed regression cases lock in past bugs; rotating-seed campaigns probe new combinations; and deterministic edge cases protect boundaries that random chance rarely hits.

In **integration tests**, use **JUnit, Spring TestContext, and PostgreSQL Testcontainers** to exercise seeded inputs across APIs, services, committed databases, and messaging while strictly enforcing per-worker data ownership. When reproducing failures, examine input bytes, source snapshots, external stub states, clocks, executor/consumer behavior, and configuration together. That separation turns a failing CI run into **a reproducible, diagnosable counterexample preserved as a regression test**, rather than a bug that vanishes on rerun.
