# Converting Value Objects at API and Persistence Boundaries Without Leaking Domain Details

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Value Objects (VOs)** from data sent over APIs, use case DTOs, and database representations.
2. Explain why **mapping at boundaries/adapters** is necessary instead of passing HTTP, ORM, or database objects directly into the domain.
3. Design bidirectional conversion between JSON, `Money`/Value Objects, and storage records while preserving immutability, units, and business meaning.
4. Identify responsibilities for structural validation, invariant enforcement, authorization, normalization, and error representation at each layer.
5. Propose round-trip tests, boundary tests, invalid-storage-data tests, and Dependency Rule tests to keep the core framework-independent.

## 1. The Problem: One Value, Many Representations

In a personal budgeting application, users can update their **monthly spending limit**. An amount of 2,500,000 VND may pass through the system in several forms:

- **API JSON:** an object with two fields `amount` and `currency`.
- **Use case input:** a `BudgetId` alongside an application-owned `Money`.
- **Domain Value Object:** an immutable `Money` representing only valid amounts per domain rules.
- **Storage data:** a `limit_vnd` column of type `BIGINT` in the `budgets` table.
- **Outgoing JSON:** a stable structure governed by the API contract.

If a single class is used for all these roles, the domain may end up holding JSON annotations, ORM types, column names, or client-dictated formatting rules. Every time the protocol, database, or framework changes, domain classes risk having to change.

**Clean Architecture solves this with conversion boundaries:** the outside understands technical formats; the inside understands only business-meaningful values. Adapters convert before calling the use case and after receiving its result.

This is a direct application of the **Dependency Rule**: source code dependencies point from interface adapters and infrastructure inward to application/domain. The domain needs no imports for HTTP requests, JSON parsers, JDBC `ResultSet`, or JPA entities.

## 2. Value Objects and Models on Both Sides of the Boundary

A **Value Object** is identified by **its value and semantics**, not by an independent identity like an entity. It is usually immutable, enforces validity rules from creation, and exposes operations in domain language.

| Model Kind | Who Owns It? | Purpose | Examples |
| --- | --- | --- | --- |
| **Domain VO** | Domain | Represents values, invariants, business operations | `Money`, `EmailAddress`, `DateRange` |
| **Entity** | Domain | Holds identity and lifecycle; may contain VOs | `Budget` with `BudgetId` and `Money` |
| **Input/output model** | Application | Contract of a specific use case | `ChangeBudgetLimit.Input`, `ChangeBudgetLimit.Output` |
| **Transport DTO** | Inbound/outbound adapter | REST, GraphQL, message, or CLI contract | `MoneyJson`, `BudgetLimitRequest` |
| **Persistence record/entity** | Persistence adapter | Schema, ORM, or driver contract | `BudgetRow`, `limit_vnd BIGINT` column |

**Models may carry overlapping information, yet they change for different reasons.** Domain `Money` changes when the business adds currencies or rounding rules; `MoneyJson` changes if the API must maintain backward compatibility with older clients; `BudgetRow` changes when a schema migration occurs.

You do not always need to create every single kind of DTO. Boundaries add value when data crosses parties that evolve independently or where a framework might leak dependencies. Avoid creating classes merely to pass identical data through multiple layers without protecting any contract.

### Three Kinds of “Leaks” to Distinguish

1. **Dependency leaks:** the domain imports `ResponseEntity`, `JsonNode`, `ResultSet`, `JpaRepository`, or framework annotations.
2. **Structural leaks:** the API serializes entities/VOs directly, turning internal property names and aggregate relationships into a public contract.
3. **Information leaks:** APIs/logs return internal fields, sensitive data, exception messages, or unnecessary database details.

An immutable VO can still cause leaks (2) or (3) if serialized directly. Just because a VO is “safe to read” does not mean all of its fields should be exposed to every client.

## 3. Running Example: Updating a Spending Limit Using Money

Assume the system currently supports only **whole VND**, with no fractional currency and no foreign exchange. Hypothetical policy: the monthly spending limit must be between **10,000 VND and 100,000,000 VND**, inclusive at both ends.

The external API receives:

~~~http
PUT /v1/budgets/B-42/limit
Content-Type: application/json

{
  "limit": {
    "amount": "2500000",
    "currency": "VND"
  }
}
~~~

On success, the API returns:

~~~json
{
  "budgetId": "B-42",
  "limit": {
    "amount": "2500000",
    "currency": "VND"
  }
}
~~~

The `amount` field is represented as an **unsigned decimal digit string**, because JSON numbers and some client runtimes (especially JavaScript `Number`) have integer precision limits. Accepting strings also makes explicit that the API rejects scientific notation or thousands separators. This contract is **an API choice**; the domain does not have to store monetary amounts as `String`.

This is a hypothetical policy to illustrate architecture; in a real project, confirm currency units, limits, rounding rules, contract versioning, and how clients handle data.

### Data Flow and Dependency Direction

~~~mermaid
flowchart TB
    CLIENT["Client: JSON amount + currency"]
    HTTP["HTTP controller and MoneyJsonMapper"]
    UC["ChangeBudgetLimit use case"]
    DOMAIN["Money VO and Budget entity"]
    PORT["BudgetRepository port"]
    DBADAPTER["JDBC/JPA adapter and BudgetRow mapper"]
    DB[("budgets: limit_vnd BIGINT")]

    CLIENT --> HTTP
    HTTP -->|"BudgetId + Money"| UC
    UC --> DOMAIN
    UC --> PORT
    DBADAPTER -->|"implements"| PORT
    DBADAPTER --> DB
    HTTP -->|"JSON response"| CLIENT
~~~

Request arrows show **execution flow**. In terms of **source code dependencies**, the HTTP adapter imports application/domain types; the database adapter implements `BudgetRepository` owned by the application. Use cases, entities, and VOs do not import adapters. The composition root wires the controller, use case, and concrete repository together.

## 4. Domain: Money Is a Value, Not JSON or a Database Row

In the VND-only example, `Money` represents a non-negative VND amount. Minimum/maximum limits are a policy of `Budget`, not a constraint on every `Money`; for instance, a 0 VND fee or 0 VND balance is valid in another context.

~~~java
// domain/Money.java — Java 17+
package domain;

import java.util.Objects;

public record Money(long amountVnd) {
    public Money {
        if (amountVnd < 0) {
            throw new IllegalArgumentException("NEGATIVE_AMOUNT");
        }
    }

    public static Money vnd(long amount) {
        return new Money(amount);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        try {
            return new Money(Math.addExact(amountVnd, other.amountVnd()));
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW", ex);
        }
    }
}
~~~

Key properties of `Money`:

- **Immutable:** no setters. The record stores an immutable `long`; `plus` returns a new object.
- **Value equality:** two `Money` instances with the same `amountVnd` are equal via the record's `equals`/`hashCode`.
- **Valid at creation:** no negative `Money` can exist through a valid constructor.
- **Explicit unit:** in this design, `Money` only represents VND, so `amountVnd` clarifies semantics.
- **No technical dependencies:** no imports from Spring, Jackson, JPA, SQL, or API DTOs.

If expanding to multiple currencies, design `Money` to hold a `Currency` and minor-unit integer, or use decimals with explicit scale/rounding rules. Never add 100 USD to 100 VND or assume every currency has two decimal places. Adding multi-currency support is a **domain scope change**, not merely changing a column type.

### The Entity Owns the Limit Constraint

~~~java
// domain/BudgetId.java
package domain;

public record BudgetId(String value) {
    public BudgetId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_BUDGET_ID");
        }
    }
}
~~~

~~~java
// domain/Budget.java
package domain;

import java.util.Objects;

public final class Budget {
    private static final long MIN_LIMIT_VND = 10_000;
    private static final long MAX_LIMIT_VND = 100_000_000;

    private final BudgetId id;
    private Money limit;

    public Budget(BudgetId id, Money initialLimit) {
        this.id = Objects.requireNonNull(id, "id");
        changeLimit(initialLimit);
    }

    public BudgetId id() {
        return id;
    }

    public Money limit() {
        return limit;
    }

    public void changeLimit(Money proposed) {
        Objects.requireNonNull(proposed, "proposed");
        long value = proposed.amountVnd();
        if (value < MIN_LIMIT_VND || value > MAX_LIMIT_VND) {
            throw new LimitOutOfRange();
        }
        limit = proposed;
    }

    public static final class LimitOutOfRange
            extends RuntimeException {}
}
~~~

`Budget` updates the limit through the **`changeLimit`** behavior. Controllers have no `setLimitVnd` to assign arbitrary values; the domain enforces the value range. `Money` is used inside the entity as part of the business model, unmixed with JSON or table structures.

**Consideration when reconstituting legacy data:** the constructor checks current bounds. If a historical record was valid under an older policy yet now falls outside this range, loading may fail. The team must decide on a historical/migration policy instead of quietly skipping validation or opening setters to force invalid data in.

## 5. Application: Use Cases and Ports Know Nothing About HTTP or SQL

Use cases accept types meaningful to the application. Input/output models may use domain VOs because the application layer is allowed to depend on the domain.

~~~java
// application/BudgetRepository.java
package application;

import domain.Budget;
import domain.BudgetId;
import java.util.Optional;

public interface BudgetRepository {
    Optional<Budget> findById(BudgetId id);
    void save(Budget budget);
}
~~~

~~~java
// application/ChangeBudgetLimit.java
package application;

import domain.Budget;
import domain.BudgetId;
import domain.Money;
import java.util.Objects;

public final class ChangeBudgetLimit {
    private final BudgetRepository repository;

    public ChangeBudgetLimit(BudgetRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public record Input(BudgetId budgetId, Money newLimit) {}
    public record Output(BudgetId budgetId, Money limit) {}

    public static final class NotFound extends RuntimeException {}

    public Output execute(Input input) {
        Objects.requireNonNull(input, "input");
        Budget budget = repository.findById(input.budgetId())
            .orElseThrow(NotFound::new);

        budget.changeLimit(input.newLimit());
        repository.save(budget);

        return new Output(budget.id(), budget.limit());
    }
}
~~~

The repository port states **the application needs to find and save a `Budget`**; it does not take `JdbcConnection`, `EntityManager`, `Pageable`, or `BudgetRow`. The use case knows `Money` and `changeLimit`, but does not know whether the API receives `amount` as a `String` or the database stores a `BIGINT`.

This abbreviated example assumes update authorization is handled at the application scope. In a real product, the use case must verify that the user has permission to modify that specific `Budget`, potentially through an ownership-lookup port; the HTTP adapter only supplies the authenticated identity. Persistence must also guard against concurrent updates, discussed later.

## 6. API Adapter: DTOs Are the Communication Contract, Mappers Are the Conversion Gate

HTTP controllers should not accept domain `Money` directly via automatic deserialization and let Jackson decide construction, errors, and property names. Use DTOs that express the external contract explicitly:

~~~java
// adapters/http/MoneyJson.java
package adapters.http;

public record MoneyJson(String amount, String currency) {}
~~~

~~~java
// adapters/http/ChangeLimitRequest.java
package adapters.http;

public record ChangeLimitRequest(MoneyJson limit) {}
~~~

~~~java
// adapters/http/ChangeLimitResponse.java
package adapters.http;

public record ChangeLimitResponse(
    String budgetId,
    MoneyJson limit
) {}
~~~

These DTOs live inside the HTTP adapter. The domain knows nothing about JSON field names `amount`, `currency`, or API versions. If future clients need an added `formattedAmount` or a different representation, the team can adjust DTOs/mappers while keeping `Money` intact as long as the monetary semantics stay the same.

### Input/Output Mapper for VND

~~~java
// adapters/http/MoneyJsonMapper.java
package adapters.http;

import domain.Money;

public final class MoneyJsonMapper {
    public static final class InvalidMoneyPayload
            extends RuntimeException {}

    public Money toDomain(MoneyJson source) {
        if (source == null
                || !"VND".equals(source.currency())
                || source.amount() == null
                || !source.amount().matches("0|[1-9][0-9]*")) {
            throw new InvalidMoneyPayload();
        }

        final long parsed;
        try {
            parsed = Long.parseLong(source.amount());
        } catch (NumberFormatException ex) {
            throw new InvalidMoneyPayload();
        }
        return Money.vnd(parsed);
    }

    public MoneyJson toJson(Money money) {
        return new MoneyJson(
            Long.toString(money.amountVnd()), "VND"
        );
    }
}
~~~

Note the adapter-level decisions:

- `"2500000"` is valid; `"2,500,000"`, `"2500000.00"`, `"2.5e6"`, and `"02500000"` are rejected per the chosen contract.
- Numbers exceeding `long` bounds are rejected during parsing; no overflow or silent rounding occurs.
- Currency must match **VND**, with no guessing when the field is missing.
- The mapper converts **syntactic** data into `Money`; `Budget` then enforces the **business rule** of 10,000 to 100,000,000 VND.
- On the way out, it intentionally selects JSON fields instead of serializing the whole domain object.

Rejecting leading zeros is **an API choice**, not an invariant of `Money`: `Money.vnd(2500000)` only cares about the numeric value. To be more lenient toward other clients, you can relax the format in the mapper without touching entities or use cases.

### Controller Connecting DTOs to the Use Case

~~~java
// adapters/http/ChangeLimitHandler.java
package adapters.http;

import application.ChangeBudgetLimit;
import domain.BudgetId;
import domain.Money;

public final class ChangeLimitHandler {
    private final ChangeBudgetLimit useCase;
    private final MoneyJsonMapper mapper;

    public ChangeLimitHandler(
            ChangeBudgetLimit useCase, MoneyJsonMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    // A specific framework can call this method from a route.
    public ChangeLimitResponse handle(
            String budgetId, ChangeLimitRequest request) {
        if (request == null) {
            throw new MoneyJsonMapper.InvalidMoneyPayload();
        }
        BudgetId id = new BudgetId(budgetId);
        Money money = mapper.toDomain(request.limit());

        ChangeBudgetLimit.Output result = useCase.execute(
            new ChangeBudgetLimit.Input(id, money)
        );
        return new ChangeLimitResponse(
            result.budgetId().value(),
            mapper.toJson(result.limit())
        );
    }
}
~~~

The handler only needs types from application/domain and the HTTP adapter's DTOs. A concrete Spring controller or Express handler can live in the outer ring to bind routes, parse bodies, extract identities, and map exceptions to HTTP responses. **Do not place framework annotations on `ChangeBudgetLimit` or `Money`.**

### Error Boundaries Must Be Clear

| Situation | Where Detected | Appropriate HTTP Representation |
| --- | --- | --- |
| Unparseable JSON; missing `limit` | HTTP adapter / validation | 400 Bad Request |
| Malformed `amount`, exceeds `long` range, or unsupported currency | `MoneyJsonMapper` | 400 Bad Request |
| Well-formed `amount` outside allowed limit range | `Budget.changeLimit` | 422 Unprocessable Content (or agreed 4xx code) |
| `Budget` does not exist | `ChangeBudgetLimit` | 404 Not Found |
| Unauthorized to edit budget | Application policy, based on authenticated identity | 403 or a defined response avoiding resource existence disclosure |
| Corrupted DB record, lost connection | Persistence adapter | Server error / retryable failure; do not leak SQL/stack traces |

An example public error response could be:

~~~json
{
  "code": "LIMIT_OUT_OF_RANGE",
  "message": "Limit must be within the allowed range."
}
~~~

Do not automatically send class names, stack traces, SQL, column names, or all domain fields over the API. **External error codes** are a versionable contract and do not have to match internal domain exception names verbatim.

## 7. Persistence Adapter: Converting VOs to Data Rows and Back

Suppose a simple schema:

~~~sql
CREATE TABLE budgets (
    id VARCHAR(64) PRIMARY KEY,
    limit_vnd BIGINT NOT NULL
);
~~~

A storage record can be represented in the adapter as:

~~~java
// adapters/persistence/BudgetRow.java
package adapters.persistence;

record BudgetRow(String id, long limitVnd) {}
~~~

Data mapper owned by the adapter:

~~~java
// adapters/persistence/BudgetRowMapper.java
package adapters.persistence;

import domain.Budget;
import domain.BudgetId;
import domain.Money;

final class BudgetRowMapper {
    Budget toDomain(BudgetRow row) {
        return new Budget(
            new BudgetId(row.id()),
            Money.vnd(row.limitVnd())
        );
    }

    BudgetRow toRow(Budget budget) {
        return new BudgetRow(
            budget.id().value(),
            budget.limit().amountVnd()
        );
    }
}
~~~

This example demonstrates both directions:

1. **Read:** `row.id` and `row.limitVnd` → `BudgetId`, `Money` → `Budget` with valid invariants.
2. **Write:** `BudgetId` and `Money` → ID string and integer → driver persistence command.

The application layer never sees `BudgetRow` or the `limit_vnd` column. The repository adapter can use JDBC, JPA, jOOQ, or another library as long as it fulfills `BudgetRepository`. If `BIGINT` is changed to `NUMERIC`, reading/writing via `BigDecimal` and performing exact conversion stay inside the adapter; domain `Money` can still keep `long` if the whole-VND business requirement has not changed.

### Be Careful When Reading Data from Drivers

When reading a potentially nullable `BIGINT` from a `ResultSet`, `getLong` may return `0`; you must check `wasNull()` or fetch a nullable object before constructing the VO. Even when the schema specifies `NOT NULL`, legacy data, views, or other queries must be evaluated against the actual contract. **Never silently turn `NULL` into `0`** when `0` carries a different business meaning.

Similarly, if using `NUMERIC`:

~~~java
// In the persistence adapter, when reading a NUMERIC value:
java.math.BigDecimal fromDb = resultSet.getBigDecimal("limit_vnd");
if (fromDb == null) {
    throw new IllegalStateException("MISSING_LIMIT");
}
long exactVnd = fromDb.longValueExact();
Money amount = Money.vnd(exactVnd);
~~~

`longValueExact` avoids silent rounding when the database holds fractional values or values beyond `long` range. The adapter must classify corrupted data, schema mismatches, or conversion failures as observable storage failures, **not turn them into user-facing 400 input errors**.

### Database Constraints Do Not Replace Domain Invariants

You can add `CHECK (limit_vnd >= 0)` to guard stored data against negative numbers. Nevertheless, **the 10,000–100,000,000 VND limit policy remains expressed in `Budget`**. If both bounds are duplicated in the database to defend against multiple writers, policy changes must update both in sync through controlled migrations.

Do not rely on triggers or stored procedures as the sole home of business rules unknown to the application. If multiple writers exist, define how the same invariants are enforced across all flows.

### ORM Entities Are Storage Representations

With JPA, you can use a dedicated `BudgetJpaEntity` containing `@Entity`/`@Table`, `id`, and `limitVnd`, then map it to `Budget` via `BudgetRowMapper` or an equivalent mapper. Annotations and proxy/lazy-loading concerns belong in the persistence adapter. There is no need to put `@Entity` on `Money` or make `Money` extend an ORM base class.

A JPA `AttributeConverter` can convert `Money ↔ Long` in the persistence layer. It is an **adapter utility**, not a reason for the domain to import `AttributeConverter`. Evaluate whether that mapping holds uniformly everywhere `Money` appears, especially if currencies and storage rules vary.

## 8. Preserving Semantics During Conversion

A proper conversion preserves what the business actually cares about: **value, unit, precision, validity, and the meaning of missing data**.

| Aspect | Conversion Risk | How to Protect |
| --- | --- | --- |
| **Currency** | Client sends USD while backend assumes VND | Explicit currency field, validate, never convert implicitly |
| **Precision** | Using `double` causes precision loss during addition/storage | Integer minor units or decimal with explicit scale rules |
| **Overflow** | Large strings get truncated or approximated | Exact parsing, overflow checks |
| **Null / missing field** | `NULL` is treated as `0` or “keep existing” | Distinguish absent, `null`, and valid values clearly |
| **Normalization** | Changing case or whitespace alters value identity | Pick normalization policy per domain and data type |
| **Rounding** | Adapter silently rounds `99.5` to `100` | Use business-confirmed rounding rules |
| **Data lifecycle** | Historical rows fail newer policy rules | Migration/versioning, report data errors, do not silently relax invariants |
| **Information exposure** | JSON serializes internal fields, logs print `EmailAddress` | Minimal DTOs, filter sensitive fields, safe logging |

### Do Not Apply One Formula to Every VO

**EmailAddress:** the API may receive an email string, the domain normalizes/validates per confirmed rules, and the database stores the canonical form. Do not automatically lowercase every part of an email unless confirmed appropriate; when displaying in UI, watch for PII and avoid letting default logs print full addresses.

**DateRange:** the API may receive ISO 8601 dates; the domain ensures `start ≤ end`; the database may store `DATE` or `TIMESTAMP`. Clarify whether the range represents local calendar dates or timeline instants. Converting `Date` to `Timestamp` without an explicit time zone can corrupt policies.

**Percentage:** the API may receive `"12.5"`, the domain stores a rate with an explicit precision policy; the database may use `DECIMAL`. Do not confuse 12.5% with 0.125 or divide by 100 in multiple places.

**PostalAddress:** the domain object may contain validated parts and normalized region codes; display APIs may shorten addresses depending on caller role. Response DTOs need not expose every internal detail.

Mapping mechanics look similar, yet **semantics and valid conversions belong to each domain concept**. Never write a generic “convert everything to `String`” mapper that ignores these distinctions.

## 9. Partial Updates, API Changes, and Versioning

Suppose the API supports `PATCH` on the limit. You must clearly distinguish:

- `limit` field **absent**: keep the existing limit or return an error?
- `limit` field present as **`null`**: clear the value or return an error?
- `limit` field with `amount` `"0"`: a valid zero for `Money`, yet **invalid** for `Budget`'s rules.
- `currency` omitted: ask the client to resend or default to VND?

**Do not equate absent/null/zero** when translating requests into the domain. If the use case has no “clear limit” behavior, do not fabricate a null `Money` or use `0` to mean deletion. Adapters must translate *business intent* into explicit commands.

While evolving an API from:

~~~json
{ "limitVnd": 2500000 }
~~~

to:

~~~json
{ "limit": { "amount": "2500000", "currency": "VND" } }
~~~

two DTOs/mappers on two endpoint versions can both call `ChangeBudgetLimit`. Domain `Money` and `Budget` do not have to change. Any change to units or business bounds must still be handled in the domain as required, independently of JSON versioning.

The same applies to database migrations: an adapter can temporarily read both schemas and write under a controlled migration strategy. Compatibility belongs to boundary/infrastructure; never let entities know old and new column names.

## 10. Testing at Every Boundary

To verify that conversions do not distort business meaning, use distinct groups of tests.

### 10.1. Unit Tests for Value Objects and Entities

~~~java
// JUnit 5 test illustration, no Spring or database needed.
import domain.Budget;
import domain.BudgetId;
import domain.Money;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BudgetDomainTest {
    @Test
    void moneyUsesValueEquality() {
        assertEquals(Money.vnd(120_000), Money.vnd(120_000));
        assertNotEquals(Money.vnd(120_000), Money.vnd(130_000));
    }

    @Test
    void rejectedLimitDoesNotChangeBudget() {
        Budget budget = new Budget(
            new BudgetId("B-42"), Money.vnd(500_000)
        );

        assertThrows(
            Budget.LimitOutOfRange.class,
            () -> budget.changeLimit(Money.vnd(9_999))
        );
        assertEquals(Money.vnd(500_000), budget.limit());
    }

    @Test
    void limitsIncludeBothBoundaries() {
        Budget budget = new Budget(
            new BudgetId("B-42"), Money.vnd(10_000)
        );
        budget.changeLimit(Money.vnd(100_000_000));
        assertEquals(Money.vnd(100_000_000), budget.limit());
    }
}
~~~

These tests care nothing about JSON or column types. They verify invariants, equality, and limit bounds. Additional tests can cover `Money.plus` on overflow, negative `Money`, and nulls passed to entities.

### 10.2. Unit Tests for API Mappers

~~~java
// MoneyJsonMapper test illustration at the HTTP adapter.
import adapters.http.MoneyJson;
import adapters.http.MoneyJsonMapper;
import domain.Money;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyJsonMapperTest {
    private final MoneyJsonMapper mapper = new MoneyJsonMapper();

    @Test
    void mapsDecimalTextToMoneyAndBack() {
        Money money = mapper.toDomain(
            new MoneyJson("2500000", "VND")
        );
        assertEquals(Money.vnd(2_500_000), money);
        assertEquals(
            new MoneyJson("2500000", "VND"),
            mapper.toJson(money)
        );
    }

    @Test
    void rejectsUnsupportedCurrencyAndFormat() {
        assertThrows(
            MoneyJsonMapper.InvalidMoneyPayload.class,
            () -> mapper.toDomain(new MoneyJson("1000", "USD"))
        );
        assertThrows(
            MoneyJsonMapper.InvalidMoneyPayload.class,
            () -> mapper.toDomain(new MoneyJson("1e3", "VND"))
        );
    }
}
~~~

Other cases to cover: empty amount, null, minus sign, decimals, plus sign, leading zeros, strings exceeding `Long.MAX_VALUE`, missing or differently cased currency. Separate controller tests should ensure domain errors do not leak raw stack traces.

### 10.3. Integration Tests for Persistence Adapters

Against a test database, verify at least these scenarios:

1. Save a `Budget` with a 2,500,000 VND limit, read it back via the repository, and verify an equivalent `Money`.
2. Update to a valid limit, read it back, and verify the exact value.
3. Load records with `limit_vnd` NULL, negative, or out of range (when legacy data exists / constraints are absent) and confirm clear data-error handling.
4. If using `NUMERIC`, verify that fractional values or numbers exceeding `long` range are caught rather than silently rounded.
5. Under concurrent update requests, verify versioning/locking or transactions meet consistency requirements.

In-memory mapping tests do not replace driver/ORM integration tests, because bugs like precision loss, `NULL` handling, column mapping, and transactions only surface against real storage.

### 10.4. The Round-Trip Property and Its Limits

For any valid `Money` within the domain supported by an adapter, we expect:

~~~text
Money -> MoneyJson -> Money == original Money
Money -> BudgetRow -> Money == original Money
~~~

Equality here is **value** equality, not same object reference. Property-based tests can generate many non-negative values in the allowed range and check round-tripping.

However, **not every representation must round-trip losslessly**: if an API returns a masked email or a truncated address, the output intentionally lacks enough data to reconstruct the original VO. In those cases, tests must verify the security/display contract rather than forcing round-trip fidelity on redacted data.

### 10.5. Dependency Rule Tests

Use ArchUnit or build/module dependency checks to ensure `domain`/`application` packages do not import:

- HTTP types, JSON parsers, or adapter annotations.
- JDBC/JPA/ORM entities, repository implementations, or SQL drivers.
- Classes in `adapters`, `infrastructure`, or `bootstrap` packages.

Example rule with ArchUnit:

~~~java
// Assumes ArchUnit and importedClasses are configured in the test.
noClasses()
    .that().resideInAnyPackage("..domain..", "..application..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "..adapters..",
        "org.springframework..",
        "jakarta.persistence..",
        "java.sql.."
    )
    .check(importedClasses);
~~~

Patterns should match actual package names. Automated checks catch annotations or generic types sneaking into core contracts later, even when business unit tests still pass.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning domain `Money` directly from controllers and relying on default serialization | API accidentally couples to internal field names | Map to `MoneyJson`/response DTO |
| Letting use cases accept `HttpServletRequest` or `JsonNode` | Application depends on framework and protocol | Adapter parses/validates first, passes input model |
| Having repository ports return `BudgetJpaEntity` | Core knows ORM; changing database impacts use cases | Ports use domain entities/VOs |
| Storing `Money` as `double` or silently rounding casts | Precision loss or wrong units | Use exact representation, check overflow/scale |
| Putting column names and SQL inside `Money` | Schema changes force domain edits | Keep mapping/SQL in persistence adapter |
| Treating JSON regexes as `Money` invariants | Protocol rules distort the domain model | Keep regex in adapter; domain validates values |
| Ignoring `NULL`, corrupted data, or historical rows | Produces invalid VOs or hard-to-diagnose errors | Validate on reconstitution, plan migration/monitoring |
| Returning internal exceptions verbatim over the API | Leaks technical details, unstable error contract | Map to public errors in the adapter |
| Treating mapper tests as sufficient | Misses real DB bugs, transactions, and concurrency | Add integration and contract tests |

### Trade-Offs of Adding Mappers

Mappers and DTOs add extra classes and conversion code. In return, they let API contracts, the domain model, and schemas evolve independently. For very small applications, a simple mapper may suffice; there is no need for heavy mapping frameworks or redundant DTOs across every layer. **Base choices on real boundaries of change**, not on maximizing abstraction counts.

## 12. Process for Designing Value Object Conversions

1. **Define domain semantics:** what does the VO represent, what are its units, equality, and invariants, and when may it be absent?
2. **Lock down external contracts:** what shape, format, version, and error codes does the API accept/return; what data may be exposed?
3. **Define independent VOs and use cases:** use domain/application types, keeping JSON names, database names, and framework annotations out of signatures.
4. **Write input mappers:** check structure/format, perform exact conversions, construct VOs; separate parse errors from business errors.
5. **Write output mappers:** explicitly pick fields and formats, redact sensitive data, avoid default serialization of domain objects.
6. **Write persistence mappers:** convert VO ↔ row/entity, handle `NULL`, overflow, corrupted data, and migration policy.
7. **Wire at the composition root:** controllers/handlers invoke use cases, persistence adapters implement output ports, domain remains infrastructure-free.
8. **Test per layer:** domain invariants, API contracts, round-trips, persistence integration, concurrency, and Dependency Rule.
9. **Test change scenarios:** mentally swap REST for CLI, `BIGINT` for `NUMERIC`, Spring for another framework; if the domain must change solely over formatting, revisit the boundary.

## 13. Practice Exercise: EmailAddress in Account Registration

A system has a registration API:

~~~json
{
  "fullName": "Nguyễn An",
  "email": "An@example.com"
}
~~~

The application wants to use an **`EmailAddress` Value Object**. The database currently stores a `VARCHAR` column `email_address`; another API version needs to return a masked email for viewers lacking permission to view personal information.

Complete the following:

1. Classify the JSON email, `EmailAddress`, `RegisterAccount` input, and database record by owner.
2. State invariants and normalization policies to confirm before building `EmailAddress`. Should the entire email be lowercased automatically?
3. Design an inbound mapper from `String` to `EmailAddress` and a persistence mapper from `EmailAddress` to the `email_address` column.
4. Propose two outbound DTOs: one for the account owner and a masked version for viewers with restricted permissions.
5. Provide at least five tests: missing email, invalid format, normalized round-trip, corrupted stored data, and ensuring the full email is not exposed in restricted responses.
6. Explain why Jackson/JPA annotations or viewer-role masking logic should not be placed inside `EmailAddress`.

### Reference Answer Guide

`EmailAddress` is designed in the domain, with validity and value-comparison policies clarified with business stakeholders. The API adapter receives a `String`, validates the payload, and builds `EmailAddress`; the persistence adapter reads/writes the canonical value via the database column. Do not automatically lowercase the entire email without confirming local-part handling, Unicode rules, and compatibility needs; normalization must be consistent where semantics are owned.

The application can return account details suited to the use case, while the **adapter/presenter** chooses formatting and masking according to defined access policies. Response DTOs do not have to look identical; the HTTP adapter must not serialize an entire entity containing `EmailAddress` by default. Logs and error messages must likewise avoid leaking sensitive values.

## Key Takeaways

**A Value Object is a contract about the meaning and invariants of domain data, not a JSON or database structure.** The inner core defines `Money`, `EmailAddress`, and the behaviors using them; the application expresses use cases/ports; adapters map HTTP and storage data into those types and map results outward per public contracts. When conversions preserve units, precision, nulls, error boundaries, and permitted disclosure scope, the system maintains business correctness while obeying the **Dependency Rule**, allowing APIs, databases, or frameworks to change without forcing changes to domain policies.
