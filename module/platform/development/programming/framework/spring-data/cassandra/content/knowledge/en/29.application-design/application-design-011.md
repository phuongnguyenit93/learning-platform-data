# Separating Business Calculations from Storage Side Effects

When building applications with **Spring Data Cassandra**, a handler method often has to read data using a repository or `CassandraTemplate`, apply business rules, and write the result back via CQL. When those three concerns are tangled together, a minor change in how Cassandra is accessed can break calculation logic; conversely, testing the calculation requires standing up connections, test data, and Cassandra cluster state.

Good design **passes required inputs into a pure calculation function**, keeping reads, writes, consistency level choices, network error handling, and retries in the orchestration layer or storage adapter. This principle is especially valuable with Apache Cassandra: tables are query-driven, data is distributed across partitions, writes default to upsert semantics, and cross-partition ACID transactions cannot be assumed as in relational databases.

## 1. Identifying the Boundary Between Business Logic and I/O

Consider creating an equipment rental quote: the user picks an item and a date range; the system reads the current rate from Cassandra, calculates rental days, gross amount, discount, and total payable, then saves the quote.

| Task | Which Layer? | Why |
| --- | --- | --- |
| Read rate by `tenant_id` and `sku` | Read side effect | Depends on table layout, network latency, availability, and Cassandra consistency. |
| Compute rental days from start and end dates | Pure calculation | Given the same two dates and calculation rules, the result never changes. |
| Compute price, discount, and rounding | Pure calculation | Needs only inputs and pricing policy; no database needed. |
| Obtain current time or generate random IDs | Side-effect boundary | Depends on clock or randomness; pass values into the calculation if used. |
| Save quote and check `IF NOT EXISTS` | Write side effect | Can succeed, fail, time out, or yield an indeterminate outcome. |
| Log, emit events, call payment APIs | External side effects | Observable actions; must never happen silently inside pricing calculations. |

A clean separation of responsibilities:

```mermaid
flowchart LR
    A[HTTP / Consumer] --> B[Orchestration use case]
    B --> C[RateReader]
    C --> D[(Cassandra: rate_by_tenant_and_sku)]
    C --> B
    B --> E[Pure QuoteCalculator]
    E --> B
    B --> F[QuoteStore]
    F --> G[(Cassandra: quote_by_id)]
    F --> B
    B --> H[Response]
```

Key point: **"pure" does not mean avoiding database data**. A pure function can happily compute over a *snapshot* just read from Cassandra, provided it neither reads, writes, nor mutates external state itself.

## 2. Extracting Pricing Rules into a Pure Function

The example below uses Java 17+, `BigDecimal`, and `startInclusive`/`endExclusive` convention: the start date is counted, the end date is excluded. To keep focus on architecture, the example assumes a currency with **two decimal places**; production systems must specify rounding per currency and business contract.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

record RateSnapshot(
        String version,
        String currency,
        BigDecimal dailyPrice,
        BigDecimal discountRate // From 0 to 1; 0.10 equals 10% off.
) {}

record QuotePrice(
        int rentalDays,
        BigDecimal gross,
        BigDecimal discount,
        BigDecimal total
) {}

public final class QuoteCalculator {
    private QuoteCalculator() {}

    public static QuotePrice calculate(
            LocalDate startInclusive,
            LocalDate endExclusive,
            RateSnapshot rate
    ) {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");
        Objects.requireNonNull(rate, "rate");
        Objects.requireNonNull(rate.dailyPrice(), "dailyPrice");
        Objects.requireNonNull(rate.discountRate(), "discountRate");

        long days = ChronoUnit.DAYS.between(startInclusive, endExclusive);
        if (days < 1 || days > 90) {
            throw new IllegalArgumentException("Rental days must be between 1 and 90");
        }
        if (rate.dailyPrice().signum() < 0
                || rate.discountRate().compareTo(BigDecimal.ZERO) < 0
                || rate.discountRate().compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("Invalid unit price or discount rate");
        }

        BigDecimal gross = rate.dailyPrice()
                .multiply(BigDecimal.valueOf(days))
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal discount = gross.multiply(rate.discountRate())
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal total = gross.subtract(discount);

        return new QuotePrice(Math.toIntExact(days), gross, discount, total);
    }
}
```

For `[2026-12-01, 2026-12-04)`, daily price `100.00`, and discount rate `0.10`, the result is **3 days**, gross **300.00**, discount **30.00**, total **270.00**. Changing HTTP endpoints, the Cassandra driver, repositories, or retry policies never alters `QuoteCalculator`'s output.

Properties to preserve:

- **Explicit inputs:** rental dates, rate snapshot, rate version, and rounding rules must be explicit; never call repositories or fetch dynamic config mid-calculation.
- **Never mutate external objects:** use `record`/immutable values and return a new result rather than mutating an entity shared across steps.
- **No hidden time dependency:** if rules check promotion deadlines, the orchestrator obtains `Instant` from `Clock` and passes it in.
- **Never use `double` for money:** use `BigDecimal`, explicitly defining rounding points, currency units, and edge-case handling.

## 3. The Orchestration Layer Only Wires Steps Together

The use case knows **when** to read and write, while `QuoteCalculator` knows **how** to calculate prices. Two ports hide Cassandra details so business logic does not depend directly on Spring Data or the DataStax Java Driver.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

record QuoteCommand(
        String tenantId,
        UUID requestId, // Stable ID across retries of the same request.
        String sku,
        LocalDate startInclusive,
        LocalDate endExclusive
) {}

record StoredQuote(
        String tenantId,
        UUID requestId,
        String sku,
        LocalDate startInclusive,
        LocalDate endExclusive,
        String rateVersion,
        String currency,
        QuotePrice price,
        Instant createdAt
) {
    boolean matchesRequest(QuoteCommand command) {
        return tenantId.equals(command.tenantId())
                && requestId.equals(command.requestId())
                && sku.equals(command.sku())
                && startInclusive.equals(command.startInclusive())
                && endExclusive.equals(command.endExclusive());
    }
}

interface RateReader {
    RateSnapshot load(String tenantId, String sku);
}

interface QuoteStore {
    Optional<StoredQuote> find(String tenantId, UUID requestId);
    boolean insertIfAbsent(StoredQuote quote);
}

@Service
public final class CreateQuoteService {
    private final RateReader rateReader;
    private final QuoteStore quoteStore;
    private final Clock clock;

    public CreateQuoteService(RateReader rateReader, QuoteStore quoteStore, Clock clock) {
        this.rateReader = rateReader;
        this.quoteStore = quoteStore;
        this.clock = clock;
    }

    public StoredQuote create(QuoteCommand command) {
        // Read first so retried requests preserve the already-stored quote.
        Optional<StoredQuote> existing = quoteStore.find(
                command.tenantId(), command.requestId());
        if (existing.isPresent()) {
            return validateAndReturn(existing.get(), command);
        }

        RateSnapshot rate = rateReader.load(command.tenantId(), command.sku());
        QuotePrice price = QuoteCalculator.calculate(
                command.startInclusive(), command.endExclusive(), rate);

        StoredQuote candidate = new StoredQuote(
                command.tenantId(), command.requestId(), command.sku(),
                command.startInclusive(), command.endExclusive(),
                rate.version(), rate.currency(), price, clock.instant());

        if (quoteStore.insertIfAbsent(candidate)) {
            return candidate;
        }

        // Another concurrent request may have just inserted the same key.
        StoredQuote saved = quoteStore.find(command.tenantId(), command.requestId())
                .orElseThrow(() -> new IllegalStateException(
                        "Existing quote could not be read yet; controlled retry needed"));
        return validateAndReturn(saved, command);
    }

    private static StoredQuote validateAndReturn(
            StoredQuote stored, QuoteCommand command) {
        if (!stored.matchesRequest(command)) {
            throw new IllegalArgumentException("requestId already used for another request");
        }
        return stored;
    }
}
```

This code illustrates the architecture: a real application must enforce authentication/authorization for `tenantId`, validate required `QuoteCommand` fields, configure a `Clock` bean, map exceptions to HTTP/API responses, and implement both ports properly.

**Why read an existing quote before reading the unit rate?** If the same `requestId` is retried after the rate table changes, the system must return the previously created quote instead of silently computing a different price. The initial read optimizes and preserves results; `insertIfAbsent` is the actual barrier stopping two concurrent requests from creating the same key.

## 4. Design Tables by Query, Then Implement the Cassandra Adapter

Before writing a repository, identify the exact queries to serve:

1. `load(tenantId, sku)` — fetch **one** active rate version for the item within the tenant.
2. `find(tenantId, requestId)` — look up a quote by request identifier.
3. `insertIfAbsent(quote)` — create the quote only if that key does not yet exist.

A minimal schema satisfying these three operations:

```sql
CREATE TABLE rate_by_tenant_and_sku (
    tenant_id text,
    sku text,
    version text,
    currency text,
    daily_price decimal,
    discount_rate decimal,
    PRIMARY KEY ((tenant_id, sku))
);

CREATE TABLE quote_by_id (
    tenant_id text,
    request_id uuid,
    sku text,
    start_date date,
    end_date date,
    rate_version text,
    currency text,
    rental_days int,
    gross decimal,
    discount decimal,
    total decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, request_id))
);
```

Here `(tenant_id, request_id)` is the **composite partition key**, so each quote ID creates a small partition looked up with both values. Never use `ALLOW FILTERING` to rescue a query that mismatches keys. If you need to list quotes by customer or time, design an additional query-aligned table with appropriate partitioning and clustering rather than reading all of `quote_by_id` and filtering in Java. The rate table acts as an input snapshot at calculation time; the quote persists both `rate_version` and calculated amounts so results remain explainable later.

In the adapter, `CassandraRepository` or `CassandraTemplate` works well for entity mapping, keyed reads, and well-structured queries. However, **plain `repository.save(...)` is an upsert**, not "save only if absent." To create a single quote per `requestId`, use conditional CQL:

```sql
INSERT INTO quote_by_id (
    tenant_id, request_id, sku, start_date, end_date,
    rate_version, currency, rental_days, gross, discount, total, created_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

This adapter example uses `CqlSession` from DataStax Java Driver 4.x to highlight write side effects clearly. Routine reads can be implemented via repositories/templates or partition-key queries:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Repository;

@Repository
public final class CassandraQuoteStore implements QuoteStore {
    private static final String FIND = """
        SELECT tenant_id, request_id, sku, start_date, end_date,
               rate_version, currency, rental_days, gross, discount,
               total, created_at
        FROM quote_by_id WHERE tenant_id = ? AND request_id = ?
        """;

    private static final String INSERT = """
        INSERT INTO quote_by_id (
            tenant_id, request_id, sku, start_date, end_date,
            rate_version, currency, rental_days, gross, discount,
            total, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        IF NOT EXISTS
        """;

    private final CqlSession session;

    public CassandraQuoteStore(CqlSession session) {
        this.session = session;
    }

    @Override
    public Optional<StoredQuote> find(String tenantId, UUID requestId) {
        Row row = session.execute(
                SimpleStatement.newInstance(FIND, tenantId, requestId)).one();
        if (row == null) {
            return Optional.empty();
        }
        QuotePrice price = new QuotePrice(
                row.getInt("rental_days"), row.getBigDecimal("gross"),
                row.getBigDecimal("discount"), row.getBigDecimal("total"));
        return Optional.of(new StoredQuote(
                row.getString("tenant_id"), row.getUuid("request_id"),
                row.getString("sku"), row.getLocalDate("start_date"),
                row.getLocalDate("end_date"), row.getString("rate_version"),
                row.getString("currency"), price, row.getInstant("created_at")));
    }

    @Override
    public boolean insertIfAbsent(StoredQuote quote) {
        QuotePrice price = quote.price();
        SimpleStatement statement = SimpleStatement.newInstance(INSERT,
                quote.tenantId(), quote.requestId(), quote.sku(),
                quote.startInclusive(), quote.endExclusive(),
                quote.rateVersion(), quote.currency(), price.rentalDays(),
                price.gross(), price.discount(), price.total(), quote.createdAt());

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
```

The snippet uses `SimpleStatement` for readability. In production, prefer prepared statements for frequently executed queries and explicitly configure **consistency level, serial consistency, timeouts, and retry policies** per system requirements instead of relying blindly on driver defaults. Those details live in the adapter/infrastructure configuration, never inside `QuoteCalculator`.

### Why Distinguish Upserts from Conditional Writes?

In Cassandra, a plain `INSERT` can overwrite values under the same key. `IF NOT EXISTS` uses a *lightweight transaction* (LWT) to atomically decide record creation on the checked key; if the key already exists, `wasApplied()` returns `false`. Because LWT carries higher coordination overhead than ordinary writes, reserve it for invariants that genuinely require it (here, one quote per idempotency key).

An LWT on one partition **does not create a transaction across multiple partitions or tables**. If a workflow also updates inventory, writes a booking, and emits an event, never infer those three effects commit or roll back together. Model workflow states, per-step idempotency, or compensating orchestration appropriately.

## 5. Designing Retries, Idempotency, and Consistency Levels

Clear boundaries separate three very different situations:

| Situation | Appropriate Handling |
| --- | --- |
| Invalid rental dates or discount rate | Pure function throws a domain validation error; return input error, do not retry Cassandra. |
| Quote already created and client resends the same `requestId` | Read stored quote, verify request payload matches, and return stored result. |
| Cassandra write times out after sending | Write status may be **indeterminate**; read back by key, or perform controlled retry with the same `requestId` and conditional statement. |
| Two different requests share the same `requestId` | Return idempotency-key conflict error; never return the other request's data as success. |
| Immediate read after LWT misses newly created row | Never assume "does not exist" from a weak read; use matching consistency, bounded retries, and retryable error reporting. |

Because data is distributed, **consistency cannot be ignored**. Visibility depends on read/write consistency levels, replicas, topology, and LWT usage. For conditional writes, consider serial consistency such as `LOCAL_SERIAL` (when appropriate for single-DC scope) and consistency levels for post-write reads. `LOCAL_QUORUM` is often a sensible choice within one datacenter, yet does not automatically resolve cross-table invariants or conflicts.

Practical rules:

- Generate a stable `requestId` at the API boundary; one logical action must reuse that ID on retries. Minting a new ID per attempt creates multiple valid yet semantically duplicate quotes.
- Never catch a timeout and assume the write failed: the coordinator may drop the response after replicas already persisted the write. Maintain a state reconciliation strategy.
- Never call `save()` on a stale entity to "recover" from an error without versioning and contention control; an upsert can overwrite newer changes.
- If setting a TTL on the idempotency-key table, clearly define its validity horizon: after the record expires, the same ID could be reused. Never let TTL accidentally break business guarantees.
- Cap retry attempts, emit metrics, and classify input errors, conflicts, and transient Cassandra errors. Unbounded retries amplify load on an already degraded cluster.

## 6. Testing in the Right Place

Most business rules should be verified with **unit tests that start neither Spring nor Cassandra**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class QuoteCalculatorTest {
    @Test
    void calculatesThreeDaysWithTenPercentDiscount() {
        RateSnapshot rate = new RateSnapshot(
                "v12", "USD", new BigDecimal("100.00"),
                new BigDecimal("0.10"));

        QuotePrice result = QuoteCalculator.calculate(
                LocalDate.of(2026, 12, 1), LocalDate.of(2026, 12, 4), rate);

        assertEquals(3, result.rentalDays());
        assertEquals(new BigDecimal("300.00"), result.gross());
        assertEquals(new BigDecimal("30.00"), result.discount());
        assertEquals(new BigDecimal("270.00"), result.total());
    }
}
```

Next, test the use case with fake/mock `RateReader`, `QuoteStore`, and `Clock.fixed(...)`: when a quote already exists, it is not recalculated; when two requests race, only one record is created; when an ID is reused with different parameters, a conflict is raised. Finally, run **integration tests against real Cassandra** (e.g., via Testcontainers) to verify CQL, `date`/`decimal`/`timestamp` codecs, partition keys, `IF NOT EXISTS` outcomes, and read behavior under configured consistency. Mocks cannot replace testing these distributed characteristics.

Split testing cleanly into three layers:

| Layer | What to Prove | Depends on Cassandra? |
| --- | --- | --- |
| `QuoteCalculator` | Accurate day counts, discounts, rounding rules, edge inputs | No |
| `CreateQuoteService` | Read/calculate/write order, duplicate requests, error handling | No, uses fake/mock ports |
| `CassandraQuoteStore` | Schema-compatible CQL, type mapping, LWT, consistency | Yes, verify with integration tests |

## 7. Warning Signs of Mixed Responsibilities

**Pricing function accepts `CassandraRepository` or `CassandraTemplate`.** When you have to mock Cassandra just to test multiplication, the boundary is in the wrong place. Read the snapshot first, then call a function taking explicit values.

**Calculation loop calls the database for every row.** This is an N+1 I/O anti-pattern: network cost scales linearly with rows and reads can see inconsistent versions. Fetch a bounded dataset with pre-designed queries, then calculate over that snapshot. For large datasets, use Cassandra paging tokens or bounded batching; never load an unbounded partition into memory.

**Recalculating quotes from updated unit rates on user retries.** Results drift even though the logical request did not change. Store the calculated snapshot and applied policy version; retrieve them by stable ID.

**Relying on `@Transactional` expecting records across multiple partitions to roll back together.** Relational transaction guarantees do not map directly onto Cassandra. Model each write step, intermediate state, and recovery path when workflows span partitions.

**Calling `Instant.now()`, random UUIDs, or external APIs inside calculation functions.** Outputs cease to depend solely on arguments. Make timestamps, IDs, and external data explicit inputs; let the use case decide when to access those sources.

## 8. Checklist for Spring Data Cassandra Projects

1. Identify the exact Cassandra queries needed first; design partition/clustering keys from access patterns and bound partition sizes.
2. Create immutable DTOs/snapshots for domain data, keeping them distinct from Cassandra table-mapping entities.
3. Write pure calculation functions free of Spring, drivers, repositories, system clocks, or external APIs.
4. Keep reads/writes inside adapters; let the use case orchestrate sequence, IDs, time, errors, and retries.
5. Distinguish `save`/upserts from conditional `IF NOT EXISTS`; reserve LWT for necessary invariants and account for its overhead.
6. Specify consistency requirements, timeout handling, idempotency, and retention lifetimes; never assume cross-partition transactions.
7. Verify calculation rules with fast unit tests; verify mapping, CQL, and distributed behavior with integration tests.

**Rule to remember:** Cassandra supplies input data and stores outcomes; the use case orchestrates side effects; pure business functions take explicit snapshots and return deterministic results. This separation keeps rules clear, easily testable, and isolates distributed-storage trade-offs at the right architectural boundaries.
