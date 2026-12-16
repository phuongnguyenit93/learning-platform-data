# Contract Testing for Adapters and Integration Layers

A Java application may house a business core written with pure functions, immutable records, and clear data types. Even so, it still must **read databases, make HTTP calls, consume messages, emit events, or work with external libraries**. At those boundaries, data representations and error rules often differ from the business core's conventions. We need **adapters** to bridge both sides.

When a working adapter is replaced with another—for example, from in-memory to PostgreSQL, from an older HTTP client to a new one, or from a stubbed environment to a live service—how do we know it still **keeps every promise callers are entitled to expect**?

That is the goal of **contract testing**: verifying an implementation fulfills the agreed **observable behavior** at the boundary, rather than merely checking which technology the implementation uses or whether certain mock calls fired.

In the **FUNCTIONAL_PROGRAMMING** module, we have learned to view programs as data transformations via functions, keep data immutable, compose higher-order functions, and isolate side effects. Those principles help directly when testing adapters: **pure mapping logic** can be tested like any pure function, while **I/O and environmental errors** are tested across their integration boundaries.

This lesson belongs to the **Testing** chapter, covering **"Contract Testing for Adapters and Integration Layers."** Examples use **Java 17** and JDK APIs. References to JUnit 5, Testcontainers, WireMock, or consumer-driven contract tools represent options you can adopt in a project rather than mandatory dependencies to understand the concepts. Each snippet's scope is explained; only examples explicitly labeled as standalone programs should be copied into separate files to run directly.

## 1. Objectives and Scope

After this lesson, you should be able to:

- Explain **port**, **adapter**, **consumer**, **provider**, and **contract** in *ports and adapters / hexagonal architecture*.
- Distinguish contract testing of **in-JVM interfaces** from **inter-process HTTP/message/schema** contracts.
- Turn a vague requirement like "the adapter works" into a table of **inputs, outputs, errors, invariants, and side effects**.
- Write a **reusable contract test suite** across multiple implementations of the same port.
- Test the difference between **not found**, **invalid data**, **unauthorized**, **timeout**, and **infrastructure failure**.
- Extract DTO ↔ domain mapping into easily testable pure functions, never masking mapping errors with `Optional.empty()`.
- Use fakes, mocks, and stubs purposefully without **confusing fake tests with tests touching real infrastructure**.
- Design isolated fixtures and test ordering, transactions, retries, idempotency, concurrency, and observation timing of effects.
- Understand versioning and compatibility when consumers and providers deploy independently.
- Build a balanced strategy combining unit, contract, integration, and end-to-end tests for trustworthy evidence.

The focus is not test count. **A contract test has value when its failure points to a broken promise at a boundary.**

## 2. What Is a Contract? What Is Observable?

A contract is the set of **public rules** callers of a port or service can rely on.

For instance, a customer-lookup port might promise:

1. Given a valid existing ID, return the matching customer's info.
2. Given a valid non-existent ID, return a **not found** state.
3. Given a `null` ID, reject under a published policy.
4. Infrastructure failures **must not be turned into "not found."**
5. Returned results never contain required fields as `null`.
6. Lookups trigger no unintended write operations.

Not part of the contract unless published:

- Whether storage uses a `HashMap` or a database.
- How many private methods a lookup invokes.
- How many intermediate objects are allocated.
- Which thread executes callbacks.
- How internal caches are structured.

### Two Contract Levels

| Level | Example | What Tests Observe |
| --- | --- | --- |
| **Port contract (in-process)** | `CustomerPort.findById(id)` returns `Optional<Customer>` | Return type, values, errors, invariants, effects |
| **Protocol contract (out-of-process)** | `GET /customers/{id}` returns HTTP 200/404/503 | URL, method, status, headers, payload, schema, network errors |

An HTTP adapter can **satisfy the port contract** while **sending the wrong `Authorization` header** to a server. Conversely, a server might return schema-valid JSON while the Java mapper drops an important field. Know **which boundary you are testing**.

### Write Contracts Around Behavior, Not Implementation

~~~text
Good:
  "Valid ID with no data → Optional.empty()"
  "HTTP 503 → recognizable infrastructure error"

Insufficient:
  "repository.find was called once"
  "used HttpClient"
  "private method parse ran"
~~~

Sometimes **call count** is part of the contract—for example, "do not re-send payment charge once a success response arrives." Even then, state it explicitly as an **effect requirement**, rather than treating a mock verifying one call as proof of overall correctness.

## 3. Where Do Adapters Sit in the Architecture?

A simple diagram:

~~~text
                         DOMAIN / FUNCTIONAL CORE
                      ┌──────────────────────────┐
                      │ Business calculation svc │
                      │ Domain records/types     │
                      │ Interface CustomerPort   │
                      └────────────┬─────────────┘
                                   │ depends on abstraction
                                   ▼
                           CustomerPort
                          /      |       \
                         /       |        \
                        ▼        ▼         ▼
                 InMemory    JDBCAdapter  HttpAdapter
                   │           │            │
                   ▼           ▼            ▼
                  Map        Database      REST API
~~~

The **Port** is the business-facing contract. The **Adapter** is a concrete implementation wiring the port to external technology. Tests can swap adapters without changing callers if every implementation honors the same contract.

This architecture aligns closely with **functional core, imperative shell**:

~~~text
External data ──► parse/validate/map (pure) ──► domain values
                                                      │
                                                      ▼
                                            pure business rules
                                                      │
                                                      ▼
                                           commands / return values
                                                      │
                                                      ▼
                                                 I/O adapter
~~~

Not every adapter is pure. Adapters typically **own side effects**: connections, timeouts, transactions, retries, and operational logging. What we keep pure are the **transformations and decisions** expressible without I/O.

## 4. A Sample Contract: Looking Up a Customer by ID

To keep examples concrete, we use a small port. Domain types use Java 17 records enforcing core invariants:

~~~java
import java.util.Objects;
import java.util.Optional;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("blank id");
        }
    }
}

record Customer(CustomerId id, String displayName) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");
        if (displayName.isBlank()) {
            throw new IllegalArgumentException("blank displayName");
        }
    }
}

@FunctionalInterface
interface CustomerPort {
    Optional<Customer> findById(CustomerId id);
}
~~~

This is a **read port**. Additional verbal contract rules:

- `id` cannot be null; passing null → `NullPointerException`.
- If found, return `Optional.of(Customer)` and the customer's ID must match the queried ID.
- If absent, return `Optional.empty()`.
- Malformed data from an external source must report a **data error**.
- Unavailable infrastructure must report an **infrastructure error**, never converted to empty.
- The port is **read-only**; it never writes or updates source data.

**Note:** Java expresses only part of a contract in signatures. `Optional<Customer>` alone does not state how null IDs are rejected, how infrastructure failures map, or whether lookups have side effects. Document those rules and reflect them in tests.

### Why Use Records?

`CustomerId` and `Customer` provide **value-based equality**, convenient for comparing adapter outputs, and make data naming explicit. Yet records do not guarantee *deep immutability* if components contain mutable collections or objects; when present, apply defensive copying and document ownership.

## 5. Write a Contract Table Before Writing Tests

| Scenario | Expected Outcome | Must Never Happen |
| --- | --- | --- |
| Valid ID present in fixture | `Optional.of(Customer)` with matching ID and name | Returning a different customer |
| Valid ID absent | `Optional.empty()` | Throwing fake infrastructure error or fabricating data |
| Null ID | `NullPointerException` per chosen policy | Silently returning empty |
| External payload missing required name | Recognizable data error | Turning into a fake valid customer |
| HTTP/DB unavailable | Recognizable infrastructure error | Returning empty like "no record" |
| Repeated calls on static fixture | Identical value results | Mutating source during read |
| Two independent instances | No unintended shared fixture state | One test polluting another |

This table is the **test oracle**: from the contract, we know concrete expectations before running any implementation. If expectations are computed by reading results from the adapter under test itself, tests risk **validating a bug**.

Example of what not to do:

~~~java
// Bad idea: expected depends on the implementation under test.
Customer expected = port.findById(id).orElseThrow();
Customer actual = port.findById(id).orElseThrow();
assertEquals(expected, actual);
~~~

Two calls returning the same wrong value still pass. Maintain **independent input fixtures and expectations**, or check against a pre-defined invariant or law.

## 6. How Unit, Contract, Integration, and End-to-End Tests Differ in Scope

| Test Type | What It Verifies | Example |
| --- | --- | --- |
| **Unit** | A small function/class with controlled dependencies | Mapping `CustomerRow → Customer` |
| **Contract (port)** | Multiple implementations honor the same public behavior | In-memory and JDBC both return empty on missing ID |
| **Contract (wire/consumer-provider)** | Two parties agree on exchange protocol | GET 404 means not found; JSON has `id` field |
| **Integration** | Real adapter interacting with real infrastructure | JDBC against test DB; HTTP client against test server |
| **End-to-end** | Flow from entry point to external outcome | API request creates order, commits, and responds |

**These labels are not mutually exclusive.** A contract test running on the real JDBC adapter against a database container is also an integration test. "Contract" emphasizes **shared behavioral expectations**, while "integration" emphasizes **wiring real components together**.

### Do Not Equate Mocks with Contract Tests

~~~text
Mock returning Customer("c-1", "An") → proves caller handles that output.
JDBC adapter querying real DB        → proves SQL/mapping paths work.
Shared contract suite                → proves adapters honor identical expectations.
HTTP protocol verification           → proves inter-process protocol aligns.
~~~

Mocks are useful when testing **application core logic using a port**. They **do not prove** the HTTP adapter sends right requests or the JDBC adapter maps rows properly.

## 7. In-Memory Adapter to Illustrate an Implementation

We build a simple `Map`-backed adapter whose internal state cannot be mutated after creation:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryCustomerAdapter implements CustomerPort {
    private final Map<CustomerId, Customer> customers;

    InMemoryCustomerAdapter(
        Map<CustomerId, Customer> customers
    ) {
        this.customers = Map.copyOf(
            Objects.requireNonNull(customers, "customers")
        );
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");
        return Optional.ofNullable(customers.get(id));
    }
}
~~~

Usage:

~~~java
import java.util.Map;

CustomerId anId = new CustomerId("c-1");
Customer an = new Customer(anId, "An");

CustomerPort adapter = new InMemoryCustomerAdapter(
    Map.of(anId, an)
);

System.out.println(
    adapter.findById(anId).orElseThrow().displayName()
); // An

System.out.println(
    adapter.findById(new CustomerId("missing")).isEmpty()
); // true
~~~

`Map.copyOf` gives the adapter a map-structure snapshot isolated from source-map mutations while rejecting null keys/values. Here `Customer` holds only immutable records and `String`s, so no mutable internal state leaks by reference.

**Never treat an in-memory adapter as proof that SQL or HTTP works.** It merely gives an easy-to-follow implementation to verify our shared contract suite and act as a test double for callers.

## 8. A Reusable Contract Test Suite for Any Implementation

The idea is writing **a behavior-checking function** accepting a factory that constructs an adapter seeded with **known fixture data**. Whenever storage technology changes, rerun **the exact same expectations**.

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.function.Supplier;

final class CustomerPortContract {
    private CustomerPortContract() {}

    static void check(
        Supplier<? extends CustomerPort> makeSeededPort
    ) {
        Objects.requireNonNull(makeSeededPort, "makeSeededPort");
        CustomerPort port = makeSeededPort.get();

        CustomerId anId = new CustomerId("c-1");
        Customer expected = new Customer(anId, "An");

        Optional<Customer> found = port.findById(anId);
        if (!found.equals(Optional.of(expected))) {
            throw new AssertionError(
                "found value violates CustomerPort contract"
            );
        }

        Optional<Customer> missing =
            port.findById(new CustomerId("missing"));
        if (!missing.isEmpty()) {
            throw new AssertionError("missing id must be empty");
        }

        if (!port.findById(anId).equals(found)) {
            throw new AssertionError(
                "read must be stable in a fixed fixture"
            );
        }

        boolean rejectedNull = false;
        try {
            port.findById(null);
        } catch (NullPointerException expectedException) {
            rejectedNull = true;
        }

        if (!rejectedNull) {
            throw new AssertionError("null id must be rejected");
        }
    }
}
~~~

Running the suite on the in-memory implementation:

~~~java
import java.util.Map;

CustomerPortContract.check(() -> {
    CustomerId key = new CustomerId("c-1");
    return new InMemoryCustomerAdapter(
        Map.of(key, new Customer(key, "An"))
    );
});
~~~

This example **needs no JUnit**: it uses `AssertionError` to demonstrate the mechanism. With JUnit 5, convert checks to `assertEquals`, `assertTrue`, and `assertThrows`, and use parameterized tests or abstract test classes across adapters.

### Reusing the Same Contract Does Not Mean Sharing Fixture Setup

- For **Map**, the fixture can be `Map.of(...)`.
- For **JDBC**, the fixture creates schema/tables, inserts rows, and cleans up.
- For **HTTP**, the fixture can be a mock HTTP server for protocol tests or a resettable test provider environment.

`check` only asserts **common behavioral expectations**. The factory must establish the **corresponding initial state**. If an adapter owns connections or closable resources, wrap the fixture as `AutoCloseable` and clean up in `finally`/`try-with-resources`; a bare `Supplier<CustomerPort>` does not express resource-closing responsibility.

## 9. Contract Tests Need Data Control and Isolation

A contract suite running against real adapters can produce **false failures** without fixture isolation.

For example: Test A inserts `c-1`, Test B deletes `c-1`, Test C expects `c-1` to exist. Running concurrently on a shared database makes outcomes depend on execution order rather than adapter correctness.

### Make Fixture Policies Explicit

| Fixture Rule | Purpose |
| --- | --- |
| Create deterministic data via code/test seeds | Expectations do not depend on unexpected randomness |
| Give each test unique IDs/namespaces or separate DB | Prevent contention across tests |
| Clean up data even when tests fail | Avoid polluting subsequent runs |
| Freeze clocks or inject `Clock` | Eliminate dependence on real wall-clock time |
| Never point at production endpoints | Prevent dangerous external side effects |
| Never share mutable transactions across threads | Avoid data corruption and visibility bugs |
| Set reasonable timeouts on integration tests | Prevent infinite hangs |

When time data is involved, inject a clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

Instant at = Instant.now(fixed);
System.out.println(at); // 2026-01-01T00:00:00Z
~~~

Calling `Instant.now()` directly may work in production yet makes validity windows hard to test. Injecting `Clock` turns **time dependency** into an explicit input, aligned with **functional core** thinking.

## 10. What Counts as Valid Substitutability Between Two Adapters?

Let `P` be a port's contract, and `A`/`B` two implementations. We require:

\[
\forall x\in D_{\text{valid}},
\quad
\operatorname{observe}(A(x))
\simeq_P
\operatorname{observe}(B(x))
\]

where `≃_P` denotes **equivalence under what contract P specifies**, without requiring identical internal details.

For instance, a port may **not promise `Map` iteration order**; two adapters returning maps with differing iteration orders remain contractually equivalent. Yet if the port promises **a list sorted ascending by ID**, an adapter returning the same elements in reverse order is wrong.

### When Should You Avoid Demanding Exact Identity?

- Database-generated timestamps can vary unless the contract fixes how time is supplied/captured.
- Random IDs can vary if the contract only requires **format/uniqueness**, not fixed values.
- Unordered `Map`/`Set` types can iterate differently.
- Human-readable error messages may change if the API stabilizes only **error codes**.
- `double` results from parallel aggregations can differ slightly within specified tolerances.

**Contract tests must be strict enough to catch regressions without locking down non-contract details.**

## 11. Defining a Typed Error Policy

`Optional.empty()` expresses **no customer found**, not every failure mode. Name distinct exceptions for infrastructure and external data errors:

~~~java
final class ExternalDataException extends RuntimeException {
    ExternalDataException(String message) {
        super(message);
    }
}

final class DirectoryUnavailableException
    extends RuntimeException {

    DirectoryUnavailableException(String message) {
        super(message);
    }

    DirectoryUnavailableException(
        String message,
        Throwable cause
    ) {
        super(message, cause);
    }
}

final class DirectoryAccessDeniedException
    extends RuntimeException {

    DirectoryAccessDeniedException(String message) {
        super(message);
    }
}
~~~

This is **one example policy**. A system could equally use `Result<Customer, CustomerLookupError>` or a sealed interface to represent expected failures as **typed data** instead of exceptions. What matters is agreeing on **boundaries and meanings**.

### Never Swallow Infrastructure Errors into "Not Found"

~~~java
// Error-prone pattern:
Optional<Customer> findById(CustomerId id) {
    try {
        return callRemote(id);
    } catch (RuntimeException ex) {
        return Optional.empty(); // Swallows both network and data errors.
    }
}
~~~

The snippet above is solely an anti-example with a hypothetical `callRemote`, not a shared implementation body. If the database times out, callers will think the customer **does not exist** and make wrong business decisions.

A proper adapter distinguishes **absence** from **failure**, even when both prevent the next step from using data.

## 12. Separate Pure Mapping from I/O to Test Data Boundaries

External data does not always match domain types:

~~~java
// DTO or row from external source:
record CustomerRow(
    String id,
    String displayName
) {}

final class CustomerMapper {
    private CustomerMapper() {}

    static Customer fromRow(CustomerRow row) {
        if (row == null ||
            row.id() == null ||
            row.id().isBlank() ||
            row.displayName() == null ||
            row.displayName().isBlank()) {
            throw new ExternalDataException(
                "customer row is invalid"
            );
        }

        return new Customer(
            new CustomerId(row.id()),
            row.displayName()
        );
    }
}
~~~

`CustomerMapper.fromRow` **touches no database, network, or clock**. Given a fixed input, it returns the same value or throws the same error type, making it directly testable:

~~~java
Customer actual = CustomerMapper.fromRow(
    new CustomerRow("c-1", "An")
);

if (!actual.equals(
        new Customer(new CustomerId("c-1"), "An")
)) {
    throw new AssertionError("mapping changed customer fields");
}

boolean rejected = false;
try {
    CustomerMapper.fromRow(new CustomerRow("c-2", ""));
} catch (ExternalDataException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("blank name must be rejected");
}
~~~

### Which Data Groups Should Mapping Contract Tests Cover?

- **Required fields:** `null`, empty string, whitespace.
- **Formats:** IDs, emails, enums, unrecognized external statuses.
- **Bounds:** huge integers, invalid negatives, overflow.
- **Units:** cents vs. major currency units, milliseconds vs. seconds.
- **Time:** time zones, epochs, ISO-8601, offsets, precision.
- **Unicode:** multi-byte chars, Vietnamese diacritics, normalization if required.
- **Compatibility:** added/removed external fields or renamed properties.

**Do not assume data normalization is harmless.** If the contract says display names preserve valid spaces, adapters must not arbitrarily call `trim()` just because names look "cleaner." If canonicalization is wanted, put it explicitly in the contract.

## 13. JDBC Adapter: Same Port, Different I/O Boundary

A JDBC implementation can uphold the exact same `CustomerPort` contract:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

final class JdbcCustomerAdapter implements CustomerPort {
    private final DataSource dataSource;

    JdbcCustomerAdapter(DataSource dataSource) {
        this.dataSource =
            Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");

        String sql = """
            SELECT customer_id, display_name
              FROM customers
             WHERE customer_id = ?
            """;

        try (
            Connection connection = dataSource.getConnection();
            PreparedStatement statement =
                connection.prepareStatement(sql)
        ) {
            statement.setString(1, id.value());

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }

                CustomerRow row = new CustomerRow(
                    rows.getString("customer_id"),
                    rows.getString("display_name")
                );

                Customer customer = CustomerMapper.fromRow(row);

                if (!customer.id().equals(id)) {
                    throw new ExternalDataException(
                        "row id differs from requested id"
                    );
                }

                if (rows.next()) {
                    throw new ExternalDataException(
                        "duplicate customer id in query result"
                    );
                }

                return Optional.of(customer);
            }
        } catch (SQLException ex) {
            throw new DirectoryUnavailableException(
                "customer database operation failed", ex
            );
        }
    }
}
~~~

Commitments worth testing:

1. **Row present:** maps via `CustomerMapper`, returning matching ID and name.
2. **No row:** returns `Optional.empty()`.
3. **SQL/connection error:** translates to `DirectoryUnavailableException`, **never empty**.
4. **Malformed row:** throws `ExternalDataException` instead of fabricating domain data.
5. **Multiple rows for one ID:** reports constraint violation per sample policy.
6. **JDBC resources:** `Connection`, `PreparedStatement`, and `ResultSet` closed via `try-with-resources`.
7. **Input safety:** uses parameter binding `setString`, never concatenating IDs into SQL.

The example intentionally checks `rows.next()` a second time. Even with a unique constraint in the schema, this serves as an extra policy check—**never a substitute for enforcing uniqueness in the database itself**.

### What Pure Mapper Unit Tests Cannot Prove

Unit testing `CustomerMapper.fromRow(...)` cannot tell you:

- Whether SQL column names are right.
- Whether the JDBC driver returns unexpected nulls.
- Whether tables exist and column types match.
- Whether connection timeouts, permissions, and transactions are configured properly.
- Whether resources close cleanly on real I/O errors.

Hence alongside pure mapping tests, run **integration contract tests** exercising `JdbcCustomerAdapter` against a compatible test database.

## 14. Testing the JDBC Adapter Against a Real Test Database

A harness can provision a temporary database, run migrations, seed fixture rows, and run `CustomerPortContract.check(...)`:

~~~text
Initialize test DB environment
       │
       ▼
Run required schema/migrations
       │
       ▼
Seed fixture:
  customer_id = "c-1", display_name = "An"
       │
       ▼
Create JdbcCustomerAdapter(DataSource)
       │
       ▼
Run CustomerPortContract.check(...)
       │
       ▼
Clean up data / close DB / reset environment
~~~

A JUnit 5 test skeleton (structural illustration, not standalone code):

~~~java
// @Test
// void jdbcAdapterRespectsPortContract() {
//     try (CustomerDbFixture fixture = startIsolatedDatabase()) {
//         fixture.seed("c-1", "An");
//         CustomerPortContract.check(
//             () -> new JdbcCustomerAdapter(fixture.dataSource())
//         );
//     }
// }
~~~

`CustomerDbFixture` and `startIsolatedDatabase()` represent test abstractions implemented by the project. Tools like Testcontainers can spin up real database containers, or you can use a compatible ephemeral database. Never assume a different in-memory database engine shares identical **data types, isolation levels, and SQL behavior** with production.

### Do Test Rollbacks and Cleanups Actually Cover Every Connection?

If a test opens a transaction on **Connection A**, while the adapter fetches **Connection B** from `DataSource`, rolling back Connection A may not undo writes committed on B. Test framework `@Transactional` annotations also have limits when code executes on separate threads or connections.

Therefore, base isolation on **real connection and transaction boundaries**:

- Use dedicated test databases, schemas, or containers.
- Seed and clean up using isolated keys.
- Share transactions explicitly only where architecture supports it.
- Never run parallel tests writing to the same un-namespaced fixture.

**A test passing because leftover data remained from an earlier run is untrustworthy.** Verify clean environments and repeatability.

## 15. HTTP Adapter: Separating Transport, Decoding, and Mapping

An HTTP client carries at least three responsibilities:

1. **Transport:** sends requests and receives status, headers, and body.
2. **Decoding:** turns response bytes/body into a structured DTO.
3. **Mapping:** turns the DTO into domain values.

Model the boundary with simple types:

~~~java
record RemoteReply(int status, String body) {}

@FunctionalInterface
interface RemoteCustomerClient {
    RemoteReply fetch(CustomerId id);
}

@FunctionalInterface
interface CustomerPayloadDecoder {
    CustomerRow decode(String body);
}
~~~

Adapter implementing the port:

~~~java
import java.util.Objects;
import java.util.Optional;

final class HttpCustomerAdapter implements CustomerPort {
    private final RemoteCustomerClient client;
    private final CustomerPayloadDecoder decoder;

    HttpCustomerAdapter(
        RemoteCustomerClient client,
        CustomerPayloadDecoder decoder
    ) {
        this.client = Objects.requireNonNull(client);
        this.decoder = Objects.requireNonNull(decoder);
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");
        RemoteReply reply = Objects.requireNonNull(
            client.fetch(id), "remote reply"
        );

        return switch (reply.status()) {
            case 200 -> {
                CustomerRow row = decoder.decode(reply.body());
                Customer customer = CustomerMapper.fromRow(row);

                if (!customer.id().equals(id)) {
                    throw new ExternalDataException(
                        "remote customer id mismatch"
                    );
                }
                yield Optional.of(customer);
            }
            case 404 -> Optional.empty();
            case 401, 403 -> throw new DirectoryAccessDeniedException(
                "customer API access denied"
            );
            default -> throw new DirectoryUnavailableException(
                "unexpected customer API status: " +
                reply.status()
            );
        };
    }
}
~~~

`switch` expressions and `yield` are supported in Java 17. Switching on **status** makes the error policy explicit:

| HTTP Response | Example Port Outcome |
| --- | --- |
| 200 + valid payload | `Optional.of(Customer)` |
| 200 + invalid payload | `ExternalDataException` or equivalent typed decoder error |
| 404 | `Optional.empty()` |
| 401/403 | `DirectoryAccessDeniedException` |
| 429/500/503 or undefined status | `DirectoryUnavailableException` under this simple policy |

In real systems, **429** might require a dedicated *rate limited* error carrying `Retry-After`; 400/409/422 can carry business meanings depending on the API. This table is an **illustrative example contract**, not a universal rule for all HTTP services.

### The Decoder Is a Separately Testable Dependency

~~~java
CustomerPayloadDecoder decoder = body -> {
    // Test double: accepts only one fixture payload.
    if ("fixture:c-1:An".equals(body)) {
        return new CustomerRow("c-1", "An");
    }
    throw new ExternalDataException("invalid test payload");
};
~~~

The function above is **not a JSON parser**. It is merely a test double isolating the adapter's status-routing and mapping logic. Real integration tests must run the **actual JSON/Protobuf/Avro decoder** and verify fields, encoding, and schema against the protocol.

If a test mocks both transport and decoder to return canned DTOs, it proves nothing about the production JSON parser. Name tests clearly to state whether they verify **adapter orchestration** or **real wire protocol**.

## 16. Testing the HTTP Adapter's Status Rules

We can inject a scripted transport returning canned replies:

~~~java
import java.util.Optional;

class HttpAdapterContractChecks {
    static CustomerPayloadDecoder decoder() {
        return body -> {
            if (!"fixture:c-1:An".equals(body)) {
                throw new ExternalDataException("bad payload");
            }
            return new CustomerRow("c-1", "An");
        };
    }

    static void run() {
        CustomerId id = new CustomerId("c-1");

        CustomerPort ok = new HttpCustomerAdapter(
            ignored -> new RemoteReply(
                200, "fixture:c-1:An"
            ),
            decoder()
        );

        if (!ok.findById(id).equals(
                Optional.of(new Customer(id, "An"))
        )) {
            throw new AssertionError("HTTP 200 mapping wrong");
        }

        CustomerPort missing = new HttpCustomerAdapter(
            ignored -> new RemoteReply(404, ""),
            decoder()
        );

        if (!missing.findById(id).isEmpty()) {
            throw new AssertionError("HTTP 404 must be empty");
        }

        CustomerPort unavailable = new HttpCustomerAdapter(
            ignored -> new RemoteReply(503, ""),
            decoder()
        );

        boolean failed = false;
        try {
            unavailable.findById(id);
        } catch (DirectoryUnavailableException expected) {
            failed = true;
        }

        if (!failed) {
            throw new AssertionError("HTTP 503 must fail");
        }
    }
}
~~~

**What this test proves:** `HttpCustomerAdapter` routes statuses appropriately across three scenarios. **What it does not prove:** that the HTTP client hits the right URL, sends right headers, honors timeouts, parses real JSON, or that the real server returns those promised statuses.

### Test a Crucial Counterexample

~~~java
CustomerPort corrupt = new HttpCustomerAdapter(
    ignored -> new RemoteReply(200, "invalid"),
    HttpAdapterContractChecks.decoder()
);

// corrupt.findById(new CustomerId("c-1"))
// must fail because external data is invalid.
// Never convert it to Optional.empty().
~~~

**200 with a corrupt payload** is a different contract case from **a valid 404**. If an implementation catches every decoder error and returns empty, contract tests must fail it.

## 17. Testing Real HTTP at the Protocol Boundary

An adapter can pass all tests with a fake `RemoteCustomerClient` yet still send broken HTTP requests. At the transport layer, the contract might specify:

~~~http
GET /customers/c-1 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
~~~

Expected success response:

~~~json
{
  "id": "c-1",
  "displayName": "An"
}
~~~

Points to verify against a **real local test HTTP server over loopback sockets** or protocol-compliant HTTP mock server:

- Actual method is `GET`, with exact path and path-segment encoding.
- Query string and base URL join cleanly.
- `Accept`, `Authorization`, or trace headers are sent per contract.
- Status codes 200/404/401/503 are handled properly.
- `Content-Type` and character encoding match.
- Real JSON decoder reads all fields and rejects missing/wrong-typed data per policy.
- Timeouts, connection resets, and malformed bodies produce the expected error types.

### Example Building a Request with JDK `HttpClient`

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

URI endpoint = URI.create(
    "https://example.org/customers/c-1"
);

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(endpoint)
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

The snippet above only **constructs an HTTP client and request** without sending traffic to the Internet. `example.org` is an illustrative URL, not an authorized test endpoint. For dynamic IDs, **URL-encode each path segment properly** rather than concatenating raw strings containing special characters.

To test end-to-end transport, point it at an **isolated test HTTP server**, assert what the server received, and return scripted responses. Never use production credentials or write live data solely to run contract tests.

### Transport Stub vs. HTTP Mock Server

| Test Level | Real HTTP Protocol? | What Bugs It Catches |
| --- | --- | --- |
| Injected `RemoteCustomerClient` lambda | No | Adapter status routing and DTO mapping logic |
| Loopback HTTP mock server | Yes | URL, headers, method, status, encoding, JSON decoder |
| Provider test environment | Yes | Compatibility with real server/API and configuration |
| End-to-end | Yes, across services | Full business flow and infrastructure wiring |

A test suite can use multiple fixture layers, yet **never label every fake test an "integration test"** and assume it catches real network bugs.

## 18. Two-Way Contracts: Consumer and Provider

For out-of-process services, at least two parties participate:

- **Consumer:** code calling the API.
- **Provider:** service serving the API.

A contract suite answers two questions:

1. **Does the consumer send the right requests and interpret responses properly?**
2. **Can the provider actually return responses meeting everything the consumer relies upon?**

This is the basis of **consumer-driven contract testing**: consumers specify the interactions and minimal data they require; providers verify they fulfill that contract. Tools like Pact help publish contracts and verify versions, though the compatibility model itself does not depend on any single tool.

~~~text
Consumer tests
   │
   ├── specify request GET /customers/{id}
   ├── specify response 200 and required fields
   └── produce/publish contract
                    │
                    ▼
              Contract artifact
                    │
                    ▼
Provider verification
   │
   ├── set provider state: customer "c-1" exists
   ├── replay request from interaction
   └── check response against contract
~~~

### Contract Artifacts Are Not End-to-End Proof

Provider verification proves defined interactions **can be satisfied** under test configuration. It does not prove every production consumer version is wired cleanly, all network routes work, or multi-service workflows keep transactional consistency.

Conversely, one passing end-to-end smoke test does not prove an API satisfies **all expectations of every consumer**. Different test types reinforce each other.

### Provider States Must Be Reproducible

If a contract assumes "customer `c-1` exists," the provider test environment must **establish that state deterministically**. Never rely on a pre-existing staging customer that another test might delete. Interactions for "not found," "unauthorized," and "temporary outage" also require dedicated provider states or fixtures.

## 19. Compatibility as APIs Evolve Across Versions

Suppose the provider previously returned:

~~~json
{
  "id": "c-1",
  "displayName": "An"
}
~~~

Later the provider adds:

~~~json
{
  "id": "c-1",
  "displayName": "An",
  "preferredLocale": "vi-VN"
}
~~~

If the consumer needs only `id` and `displayName` and its decoder **ignores extra fields that do not alter existing field meanings**, this change can be **backward-compatible**. Yet if the consumer uses a "strict decoder rejecting any unknown field," adding a field breaks the consumer.

Conversely, renaming `displayName` to `name` or changing `id` from string to number breaks existing consumers.

### Change-Impact Matrix to Check Against Real Contracts

| Change | Risk | What to Verify |
| --- | --- | --- |
| Add optional field | Potentially compatible | Does consumer decoder ignore unneeded fields? |
| Remove required field | Usually breaking | Do any consumers depend on it? |
| Rename or change field type | Usually breaking | Do mappings and schemas preserve prior contract? |
| Add enum value | Can break exhaustive switches | How do consumers handle unknown values? |
| Change 404 to 200 + null body | Changes absence semantics | Does port adapter still distinguish absence? |
| Change timestamp format/units | Can corrupt values while parsing cleanly | Are epoch/time-zone/unit tests present? |
| Add sensitive-data field | Security/privacy risk | Do consumers log or store excess fields? |
| Change auth requirements | Can break requests | Are credentials/scopes/headers still compatible? |

**There is no universal rule that "adding fields is always safe" across all wire formats.** Compatibility depends on schemas, decoders, unknown-field policies, and commitments on both sides.

## 20. Contract Tests for Schemas, Nulls, and Untrusted External Data

Integration boundaries must assume **external data can deviate from expectations**:

~~~json
{
  "id": "c-1",
  "displayName": null
}
~~~

With our `Customer` domain model, `displayName` cannot be null. The adapter should:

1. Reject malformed data with an identifiable error.
2. Or apply a recovery rule **explicitly published in the contract**, such as an agreed fallback.

Never silently fabricate `Customer(c-1, "UNKNOWN")` merely because a parser returned `null` when business logic needs to know the source is corrupt. Inventing default values pushes bad data deep into pipelines and triggers wrong decisions.

### Parser/Mapping Edge-Case Matrix

| Data Type | Test Inputs | Contract-Dependent Expectation |
| --- | --- | --- |
| String | `null`, empty, whitespace, Unicode | Accept/normalize/reject per explicit rule |
| Number | Beyond `long`, negative, decimals | Check overflow, scale, bounds |
| Date/time | `Z`, `+07:00` offset, zoneless local time | Convert to `Instant` or clearly typed value |
| Enum | Unknown new value | Reject with typed error or map to defined `UNKNOWN` |
| Collection | `null`, empty, null elements, duplicates, reversed | Keep/drop/error per contract |
| Object | Missing fields, wrong types, unknown fields | Enforce required/optional and unknown-field policy |
| Identifier | Spaces, `/`, Unicode, URL-encoded chars | Proper validation and encoding at boundary |

Specifically, **serialization/deserialization can be lossy**. Contract tests should include **round-trip** checks when required:

\[
\operatorname{decode}(\operatorname{encode}(x)) \simeq x
\]

`≃` allows documented differences like JSON key order or canonical formatting, while forbidding losing IDs or altering monetary amounts.

## 21. Contracts for Write Operations: Beyond Checking Return Values

Read-only `findById` is relatively simple. For writes like **saving orders, reserving inventory, or creating payments**, contracts must include **side effects and consistency**.

Suppose:

~~~java
record ReservationRequest(
    String requestKey,
    String sku,
    int quantity
) {
    ReservationRequest {
        java.util.Objects.requireNonNull(requestKey);
        java.util.Objects.requireNonNull(sku);
        if (requestKey.isBlank() || sku.isBlank() ||
            quantity <= 0) {
            throw new IllegalArgumentException(
                "invalid reservation"
            );
        }
    }
}

record ReservationReceipt(
    String reservationId,
    String requestKey
) {}

@FunctionalInterface
interface ReservationPort {
    ReservationReceipt reserve(ReservationRequest request);
}
~~~

Contract guarantees might specify:

- On a valid request, create one reservation or return the existing one per policy.
- Resending **the same `requestKey` with identical content** does not create a second reservation.
- Resending **the same `requestKey` with different content** reports a conflict error.
- No successful reservation persists when validation fails.
- Transient failures never report "reserved" without proof of commit.

**Idempotency** does not arise automatically from `Supplier`, `Stream`, or `Optional`. It is a contract across caller, adapter, and storage/provider, usually relying on persisted keys, unique constraints, or transactions.

### Verifying Call Counts Does Not Replace Checking Final State

~~~text
assert repository.reserve(...) called 1 time
                    ≠
assert system created exactly 1 reservation
~~~

A call can time out after the server already committed; a retry can duplicate records without idempotency. To verify write contracts, **query final state through an independent observation path**, or inspect event/transaction logs per policy.

## 22. Contract Tests for Transactions and Atomicity

Suppose a persistence step must:

1. Create a reservation.
2. Write a ledger event.
3. Report success only when both are durable.

If both writes share **one DB transaction**, the contract requires:

\[
\text{commit both}
\quad\lor\quad
\text{commit neither}
\]

To test this:

~~~text
Fixture: clean DB
  │
  ▼
Configure ledger step to fail intentionally
  │
  ▼
Invoke application service / adapter
  │
  ├── observe expected error
  │
  ▼
Query DB via independent connection
  ├── reservation absent
  └── ledger event absent
~~~

If the system writes to **two separate systems** (e.g., DB and message broker), a single JDBC transaction generally **cannot guarantee cross-system atomicity**. Architectures then use **transactional outbox, sagas, or compensating actions**. Contract tests must test **the real guarantee of the design**, never demanding atomicity the system does not provide.

### Check State Instead of Verifying Method Order Alone

A mock test:

~~~java
// verify(repository).save(...);
// verify(eventPublisher).publish(...);
~~~

proves only that code attempted both calls in one run. It does not prove the database committed or the broker accepted the message. Integration evidence must observe **persisted state, rollback, or actual delivered messages** at the boundary.

### Never Let Tests Touch Production

Write, delete, publish, or payment tests must run strictly on **isolated test resources with scoped credentials**. Never insert "test data" into production DBs hoping cleanup removes it.

## 23. Contracts for Message Adapters and Redelivery

A message consumer adapter may operate under **at-least-once delivery**, meaning the same message can arrive multiple times. Even if the handler's computation is pure before writing to a DB, correctness depends on **decode → validate → decide → persist → acknowledge**.

~~~text
Broker message
    │
    ▼
Decode payload
    │
    ▼
Validate schema, messageId, version
    │
    ▼
Pure decision
    │
    ▼
Idempotent persistence / transaction
    │
    ▼
Ack or retry depending on outcome
~~~

Contract tests should establish:

- Topic/queue names and routing keys.
- Schema version, correlation ID, and tenant/context headers if needed.
- Data types, encoding, and required fields.
- Duplicate `messageId` handling under the idempotency policy.
- Bounded retries for transient errors; reject/dead-letter policies for permanent payload errors.
- Timing of acknowledgment relative to transaction commit.
- Ordering guarantees per partition/key, if any.

A fake queue delivering every message exactly once **cannot verify** duplicate/redelivery handling. Build fixtures intentionally delivering **the same message twice**, reordering messages, or injecting failures at each stage.

### "Exactly Once" Must Be Defined at the Observable Boundary

A broker or framework may provide delivery/transaction semantics, yet cannot by itself guarantee an external email or API call **causes an effect only once**. Contracts should specify what is guaranteed—such as **one persisted record, one valid charge, or idempotent processing per event ID**—instead of leaning on vague "exactly-once" labels.

## 24. Timeouts, Retries, and Cancellation Are Part of the Contract

An adapter contract covers not just happy paths. When external dependencies stall or drop connections, callers must know:

1. When is a call considered timed out?
2. Which exception or typed error variant does the adapter return?
3. Does it retry automatically, and up to how many attempts?
4. Are retries safe for **write operations**?
5. When the caller cancels, does in-flight work stop or release resources?

Example deadline contract:

~~~text
findById(id)
  ├── result before deadline   → Customer
  ├── 404 before deadline      → Empty
  ├── HTTP 500 / conn reset    → Unavailable
  └── exceeds deadline         → Classified Timeout/Unavailable
~~~

Never equate "each HTTP attempt has a 5-second timeout" with "the whole service has a 5-second deadline." Connection pooling, retries, and queueing can push total latency higher.

### Retries Must Match Operation Semantics

| Operation | Retry Suitable? | Key Considerations |
| --- | --- | --- |
| Idempotent read | Usually yes, on transient errors | Cap attempts, honor deadline and backoff |
| Write with idempotency key | Yes if server enforces contract | Test duplicate requests and payload conflicts |
| Email send without deduplication | Risks duplicate emails | Avoid blind retries when receipt is unknown |
| Payment charge | Only with explicit protocol/idempotency | Timeout may occur after remote commit |
| Message acknowledgment | Depends on delivery semantics | Account for redelivery and ack timing |

### Testing Without Waiting on Real Networks

Tests can supply a **fake transport** failing transiently in sequence:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

RemoteCustomerClient flaky = id -> {
    if (attempts.incrementAndGet() < 3) {
        throw new DirectoryUnavailableException(
            "temporary outage"
        );
    }
    return new RemoteReply(200, "fixture:c-1:An");
};
~~~

This is a **fixture for retry policy**, not evidence that `HttpCustomerAdapter` retries on its own. If an orchestrating service allows up to three attempts, tests verify it stops after succeeding on attempt three and never makes a fourth attempt. To test **delay/backoff** without sleeping, inject a controllable scheduler/clock or delay abstraction.

### Cancellation Tests Must Not Assume All I/O Honors Interruption

`Future.cancel(true)` requests thread interruption, yet JDBC/HTTP clients or native I/O may need separate cancellation hooks. With `CompletableFuture.cancel(true)`, never assume running callbacks observe an interrupt.

Contracts should state **what callers observe** upon cancellation (cancelled future, no further success responses emitted, cleanup triggered), backed by integration tests for real resources when required.

## 25. Inject Controlled Failures Instead of Hoping for Random Outages

A test verifying "when the repository fails, the adapter reports an infrastructure error" should never hope CI's network happens to drop.

Instead, you can:

- Use a fake repository throwing explicit exceptions for **unit tests** of error mapping.
- Use a mock HTTP server returning 500, 429, corrupt bodies, or closing sockets to test transport.
- Use a test database missing a table or lacking user privileges to test SQL failures.
- Delay test server responses beyond client limits to test timeouts.
- Inject duplicate and out-of-order messages in broker tests.
- Inject a failure **right after Step A commits** to verify recovery or compensation.

### Never Use Sleep as Proof of Ordering

~~~java
// Unreliable when depending on scheduler timing:
Thread.sleep(100);
assertTrue(backgroundTaskHasRun);
~~~

OS scheduling, GC pauses, busy CI runners, and network jitter make sleep-based tests flaky. Inside the JVM, use `CountDownLatch`, `Phaser`, `CompletableFuture`, and bounded timeouts to **coordinate observable states**.

Example coordinating a task cleanly:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch started = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

try {
    Future<String> task = executor.submit(() -> {
        started.countDown();
        release.await();
        return "DONE";
    });

    if (!started.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("task did not start");
    }

    if (task.isDone()) {
        throw new AssertionError("task finished too early");
    }

    release.countDown();

    String result = task.get(2, TimeUnit.SECONDS);
    if (!"DONE".equals(result)) {
        throw new AssertionError("unexpected result");
    }
} finally {
    release.countDown();
    executor.shutdownNow();
}
~~~

This snippet illustrates **code placed inside a method declaring or handling checked exceptions**, not top-level Java file statements. It shows deterministic control over start and finish conditions. For network integration tests, fake servers also need explicit readiness signals rather than sleeping briefly and hoping the socket is listening.

## 26. Eventual Consistency: Do Not Confuse Propagation Delay with Contract Failure

Not every system makes writes immediately visible to all readers. Caches, search indexes, and read replicas may provide **eventual consistency**.

Contracts must distinguish:

- **Strong read-after-write:** reading after commit immediately observes the change on the specified path.
- **Eventual visibility:** updates become visible after some published bound or condition.
- **No fixed latency guarantee:** tests must set realistic expectations rather than inventing arbitrary tight deadlines and calling them functional bugs.

If a contract promises "new data becomes visible within 3 seconds in test environments," use deadline-bounded polling:

~~~java
import java.time.Duration;
import java.time.Instant;

static void awaitVisible(
    CustomerPort port,
    CustomerId id,
    Duration budget
) throws InterruptedException {

    Instant deadline = Instant.now().plus(budget);

    while (Instant.now().isBefore(deadline)) {
        if (port.findById(id).isPresent()) {
            return;
        }
        Thread.sleep(25);
    }

    throw new AssertionError(
        "customer not visible before deadline"
    );
}
~~~

This is an **illustrative integration-test helper**, not production polling logic. It uses wall-clock time and short sleeps, so scheduler noise still exists; in unit tests, inject controllable clocks/schedulers. Also ensure `port.findById` itself has **its own timeout** if it can block indefinitely, otherwise the `while` loop's deadline cannot guarantee termination.

Crucially: **never use eventual-consistency polling to hide mapping bugs**. If data returns the wrong ID or missing fields, retrying more times will not fix the data.

## 27. Testing Concurrency and Ordering at Adapters

An immutable lookup port can be called concurrently when its implementation is thread-safe, yet **the interface does not automatically create thread safety**. `InMemoryCustomerAdapter` wraps an immutable `Map` copy and immutable records, making concurrent reads safe; a JDBC adapter acquires a connection per call, yet `DataSource` and transaction policies must still be verified under real configuration.

### Which Concurrency Contracts Need Testing?

- Two concurrent requests for the same ID read consistent valid data.
- Caches/memoization never expose partially initialized objects.
- Concurrent updates to one entity avoid lost updates if the contract promises optimistic locking/versioning.
- Writes using the same idempotency key never create duplicate rows under contention.
- At most `N` concurrent calls hit a provider if the adapter enforces a bulkhead limit.
- Cancellation/timeout of one request never closes a connection used by another request.

**Never slap a parallel test onto every port just for coverage.** If a port makes no ordering guarantees across two concurrent writes, tests must not assert an arbitrary winning order.

### Avoid Unsynchronized Counters in Concurrency Tests

~~~java
// Do not use an unsynchronized shared int++ to count tasks:
int[] unsafeCount = {0};
// callbacks.parallelStream().forEach(x -> unsafeCount[0]++);
~~~

When counting invocations concurrently, use `AtomicInteger` or a thread-safe test double—knowing that atomic counters **do not make other business logic thread-safe**.

### Test Contention Using Concurrency Barriers

For race-prone updates, a fixture can use a `CountDownLatch` so two workers start simultaneously, then inspect database state afterward. Never use `Thread.sleep` to "raise race odds" and treat one passing run as proof.

Some concurrency tests need **multiple runs/configurations**; if tests remain nondeterministic, reinforce storage invariants (unique constraints, optimistic locks) and test those mechanisms directly.

## 28. Testing Authentication, Authorization, and Data Protection

An adapter can return right values while breaking security contracts:

- Omitting required credentials.
- Putting credentials in URLs/query strings instead of headers.
- Logging full access tokens or sensitive payloads.
- Ignoring `tenantId`, returning Tenant A's data to Tenant B.
- Turning 403 into 404 against the agreed policy.
- Letting unauthorized users read another user's records.

Contract tests must reflect what the API **explicitly commits**:

~~~text
Authorized request            → valid result
Missing credentials           → authentication error
Invalid credentials           → authentication error
Insufficient permissions      → authorization error
Cross-tenant request          → rejected or hidden per policy
~~~

Never print real tokens in test logs. Use fake test tokens, test certificates, or isolated auth services; verify logs assert **secrets are redacted**.

### Interaction Between Error Contracts and Privacy

A system may deliberately return 404 for unauthorized resources to avoid leaking existence. In that case, do not blindly enforce "403 always means access denied" from the example above across every API. **The provider's actual security contract governs**, and the adapter must model it faithfully in the port's error/result types.

## 29. Running Contract Tests in CI/CD

A sensible test pipeline organizes layers cleanly:

~~~text
Code change
   │
   ▼
Unit tests
   ├── mapper / pure functions / validation
   └── service with fake ports
   │
   ▼
Shared port contract suite
   ├── in-memory adapter
   └── deployed application adapters
   │
   ▼
Integration contract tests
   ├── JDBC + test database
   ├── HTTP client + real mock server
   └── message adapter + test broker
   │
   ▼
Consumer-provider verification
   ├── contracts used by active consumers
   └── reproducible provider states
   │
   ▼
Appropriate smoke / end-to-end tests
   │
   ▼
Approve release when required gates pass
~~~

Not every project needs every layer on every commit. Yet tests **critical for compatibility** must run before a breaking release reaches production, not after an outage occurs.

### Tie Contracts to Versioning

When multiple consumers deploy independently:

- Know **which consumer versions are active against the provider**.
- Verify new provider builds against all still-active contracts.
- Never remove fields or endpoints while active consumers still depend on them.
- Distinguish **compatible** changes from changes requiring coordinated migration.
- Tag contract artifacts with version, branch, or build IDs.

Obsolete contracts from retired consumers create noise; conversely, verifying only the latest consumer risks breaking older deployed consumers. Verification must match **the actual deployed version matrix**.

### Never Turn Skipped Environment Tests into Green Builds

If a test database or provider state is unavailable, do not replace integration tests with mocks and report everything passed. Instead:

1. Clearly separate suites that could not run due to missing infrastructure.
2. Mark status as **not executed / infrastructure unavailable**, never conflating with pass.
3. Define which suites are mandatory release gates.
4. Restore environments or block releases for contract-sensitive changes.

**Pipeline observability is part of reliability.**

## 30. When to Use Mocks, Fakes, Stubs, or Real Services?

Terminology varies across frameworks, yet a practical classification is:

| Test Double / Environment | Role | What It Does Not Prove |
| --- | --- | --- |
| **Stub** | Returns canned outputs for calls | Whether wire requests are formatted properly |
| **Mock** | Records/verifies specific interactions | Whether real DB committed or real HTTP server accepted |
| **Fake** | Working lightweight implementation (e.g., `Map`) | Whether SQL, drivers, schemas, and network work |
| **Mock HTTP server** | Speaks real HTTP with scripted responses | Whether the real production provider matches |
| **Test database** | Tests JDBC + SQL + schema + transactions | Whether all production infra matches identically |
| **Provider test instance** | Verifies real provider API satisfies contracts | Whether every end-to-end flow works |
| **Staging / E2E** | Exercises multiple integrated components | Whether all boundary/edge cases are covered |

### Principle: Choose the Lowest Fidelity Level That Catches the Target Bug

**Run tests at the lowest layer capable of catching the class of bugs you care about.**

To test mapping `CustomerRow("c-1","An")` into `Customer`, you do not need a database. To catch wrong SQL column names, **you must go through JDBC/DB**. To verify HTTP headers, **you must go through HTTP transport**. To ensure the provider honors the protocol, **verify against the provider**.

Adding another mock never compensates for testing at the wrong boundary.

## 31. Contract-Testing Strategy for a New Adapter

When adding an adapter, follow this sequence:

1. **Lock down the port contract:** valid inputs, not-found states, errors, invariants, ordering, and side effects.
2. **Name domain types:** records, sealed results, or typed exceptions; keep ambiguous nulls out of the core.
3. **Extract pure converters:** DTO/row ↔ domain, testing edge cases first.
4. **Write a shared contract suite:** reuse public behavioral assertions for the port.
5. **Build implementation fixtures:** reproducible, resettable, self-cleaning test sources.
6. **Run the suite on in-memory/fake:** sanity-check that the suite's own expectations make sense.
7. **Run the suite on real adapters:** JDBC/HTTP/message integration exercising real infrastructure paths.
8. **Test protocol specifics:** paths, schemas, headers, error codes, versions.
9. **Test effects and failures:** retries, timeouts, partial failures, idempotency/transactions.
10. **Test compatibility:** active consumers, new providers, and relevant schema versions.
11. **Wire into CI:** never silently skip required boundary suites.
12. **Observe production:** safe metrics/logs to catch environmental cases tests missed.

### Where to Separate Responsibilities

~~~text
CustomerPort interface      ← business contract
CustomerMapper              ← pure conversion
JdbcCustomerAdapter         ← SQL + connection + mapping
HttpCustomerAdapter         ← status policy + decoding + mapping
CustomerPortContract        ← shared port behavior assertions
HttpProtocolContract        ← wire schema/request/response assertions
InfrastructureFixture       ← DB/HTTP/broker test setup + cleanup
~~~

You do not strictly need a separate Java class for every box above. This represents **separation of concerns**, ensuring any failing test points clearly to one specific contract layer.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only fakes and assuming JDBC works | Misses SQL/connection bugs | Run the same contract suite on a test DB |
| Only verifying mock method calls | Misses real persisted state or effects | Assert final state/outcomes appropriately |
| Computing `expected` from the SUT adapter | Both can share the same bug and pass | Use independent fixtures and expectations |
| Collapsing 404 and timeout into `Optional.empty()` | Callers misinterpret missing data | Separate absence from failure |
| Inventing defaults on corrupt payloads | Hides broken external data | Define explicit mapping/validation errors |
| Failing to reset fixtures between tests | Order-dependent, flaky tests | Isolate test data and environments |
| Assuming test transaction rollback covers adapter | Adapter may open separate connections | Manage real transaction boundaries |
| Mocking both decoder and transport for JSON confidence | Leaves real parser untested | Test wire/schema with the real decoder |
| Verifying provider against only newest consumer | Can break older active consumers | Verify against active version matrix |
| Using strict schema yet assuming adding fields is safe | Consumers reject unknown fields | Verify unknown-field policies |
| Testing only the 200 happy path | Untested 401/404/503 paths | Test error matrix and edge cases |
| Using `Thread.sleep` for async waits | Flaky CI runs | Latches, bounded polling, controllable fixtures |
| Omitting timeouts on blocking I/O | Tests hang despite outer polling loop | Set timeouts on both transport and harness |
| Retrying blindly on malformed data errors | Unrecoverable waste of resources | Distinguish permanent vs. transient errors |
| Treating timeouts as "not committed" | Retries create duplicate writes | Enforce idempotency and verify final state |
| Verifying publish once and claiming exactly-once | Brokers/providers can redeliver | Test duplicate/redelivery and final state |
| Using production DBs for test fixtures | Data-loss and security risks | Use isolated test databases/resources |
| Logging secrets in failure assertions | Leaks sensitive credentials | Use fake credentials, test log redaction |
| Asserting unguaranteed `Map`/`Set` iteration order | Couples tests to implementation | Assert only contractually promised ordering |
| Treating passing functional tests as performance proof | Ignores latency, contention, load | Run dedicated load/benchmark metrics |
| Reporting skipped infra tests as PASS | Misstates verification coverage | Track skipped/not-executed states, gate releases |
| Confusing "port contract" with "protocol contract" | One layer passes while wire format breaks | Test both boundaries explicitly |

The common thread: **a test proves only what its environment and assertions actually observe**. Contract testing's trustworthiness comes from naming that scope accurately.

## 33. Property-Based and Metamorphic Testing for Contracts

Testing one fixture `c-1 → An` is necessary yet insufficient. When input spaces are large, **property-based testing** generates many inputs and verifies **general invariants** rather than hand-checking every value.

For example, for `CustomerMapper.fromRow`, a property states:

\[
\forall\ id,name\ \text{valid}:
\quad
\operatorname{fromRow}(id,name).id.value = id
\]

\[
\operatorname{fromRow}(id,name).displayName = name
\]

A simplified JDK-only check:

~~~java
import java.util.List;

class MapperProperties {
    static void run() {
        List<String> ids = List.of(
            "c-1", "USER_20", "customer-03"
        );
        List<String> names = List.of(
            "An", "Bình", "Accented Name"
        );

        for (String id : ids) {
            for (String name : names) {
                Customer customer = CustomerMapper.fromRow(
                    new CustomerRow(id, name)
                );

                if (!customer.id().value().equals(id)) {
                    throw new AssertionError("id changed");
                }
                if (!customer.displayName().equals(name)) {
                    throw new AssertionError("name changed");
                }
            }
        }
    }
}
~~~

This snippet is **enumeration over a small set**, not a full property-based framework. Tools like jqwik or QuickTheories expand input spaces and shrink counterexamples, while the author remains responsible for designing valid laws.

### Metamorphic Relations: Checking Relationships Across Executions

When full results are hard to predict upfront, test **required relations**:

- Querying the same ID twice on a read-only fixture returns **identical values**.
- Reordering input rows when contracts are order-independent **leaves the result set unchanged**.
- Adding an unrelated customer to a fixture does not alter lookups of existing IDs if lookups have no cross-record side effects.
- Encoding then decoding a valid value recovers **the same domain meaning** per contract.
- Repeating a write request with the same idempotency key and payload does not increase reservation counts.

Watch premises carefully: a **ranked** search API, a TTL-based cache, or a "latest timestamp" endpoint may **not** be order- or time-invariant. Test laws must come from the contract, not wishful assumptions.

### Mutation Testing Evaluates Contract Suite Strength

To audit your suite, deliberately break one rule at a time:

- Change HTTP 404 mapping from `Optional.empty()` to an exception.
- Remove the ID-mismatch check.
- Swap `id` and `displayName` fields in mapping.
- Swallow `SQLException` into empty.

If the suite **still passes**, assertions are missing coverage at those points. Automated mutation tools help, and manual counterexample injection during review already exposes shallow tests.

## 34. Practice Exercises

Exercises use **Java 17**. State **inputs, outputs, errors, effects, and observation boundaries** clearly before coding. For HTTP/DB/broker tests, use isolated test resources; no live Internet or production connections are needed for analysis.

### Exercise 1 — Write a Contract for a Lookup Port

Define `ProductPort.findBySku(ProductSku)` returning `Optional<Product>`. Build a table covering: existing SKU, missing SKU, null input, external record missing price, and database timeout. Classify each as **absence** or **failure**.

### Exercise 2 — Shared Contract Suite

Write `verify(Supplier<? extends ProductPort> fixture)` running identical assertions against two implementations: `InMemoryProductAdapter` and another implementation. Seed each fixture with one existing SKU and one missing SKU; define expectations **independently of SUT outputs**.

### Exercise 3 — What Does Testing Only Fakes Miss?

Suppose Exercise 2 passes with `InMemoryProductAdapter`. List **at least five** defects it cannot catch in `JdbcProductAdapter` (hints: schema, SQL, transactions, connections, null mapping). Propose a test environment to catch them.

### Exercise 4 — Pure Mapper

Given `ProductRow(String sku,String name,long priceCents)`, write `ProductMapper.fromRow` enforcing invariants: non-blank SKU/name, non-negative price. Test valid cases, negative price, `null`, and Unicode/Vietnamese characters. Discuss why adapters **should not silently convert cents to whole units** unless specified by contract.

### Exercise 5 — JDBC Error Contract

Sketch `JdbcProductAdapter` using `PreparedStatement` and `try-with-resources`. Specify expectations for zero rows, multiple rows for one SKU, lost connection, and malformed row data. Never concatenate SKU directly into SQL strings.

### Exercise 6 — Contracts at Two Levels

For `GET /products/{sku}`, design two test suites:

1. Port contract for `Optional<Product> findBySku(ProductSku)`.
2. HTTP protocol contract for method, path, headers, status, JSON body.

Give one bug the port contract misses and one bug the wire test misses.

### Exercise 7 — 404 and 503 Statuses

Build a fake `RemoteClient` returning HTTP 200, 404, 401, 503. Test that the adapter picks values or exceptions per published contract. Add a 200-with-corrupt-payload case; assert decoder errors **never turn into empty**.

### Exercise 8 — Additional JSON Fields

Provider adds `preferredLocale` to responses. Legacy consumer uses only `id` and `displayName`. Write two cases: lenient decoder ignoring unknown fields, and strict decoder rejecting unknown fields. Explain why you cannot claim "adding fields is always compatible."

### Exercise 9 — Consumer-Driven Contracts

Describe a consumer calling the product-lookup endpoint. Write three interactions: product exists, missing, unauthorized. Specify how provider states are set up. If the provider renames `priceCents` to `price`, which consumers must be verified before deploy?

### Exercise 10 — Fixtures and Transactions

A JUnit test seeds rows on Connection A inside a transaction, yet the adapter pulls Connection B from `DataSource`. Explain why rolling back A **fails to remove** commits made by B. Propose order-independent isolation and cleanup.

### Exercise 11 — Write Atomicity

An app saves an order and a ledger record. In a test environment, force the ledger write to fail. Query the DB afterward: if the contract promises atomic transactions, neither order nor ledger may exist. If the design uses a transactional outbox, adjust expectations accordingly.

### Exercise 12 — Idempotency Under Retries

Design `ReservationPort.reserve(request)` with `requestKey`. Send two identical requests with the same key and assert only one reservation exists. Then resend the same key with a different quantity and assert a conflict error. Explain why verifying a mock was called once **does not prove** provider idempotency.

### Exercise 13 — Message Redelivery

A consumer receives the same `messageId` twice due to broker redelivery. Write the contract for decoding, validation, state persistence, and acknowledgment. Define **when** ack is allowed and how duplicate persistence is prevented.

### Exercise 14 — Timeouts and Failure Classification

Build a fake transport failing transiently on attempts 1 and 2 and succeeding on attempt 3. Write a bounded retry service; verify attempt counts and no retries on corrupt-data errors. Add a deadline and explain why `CompletableFuture` timeouts do not automatically abort underlying HTTP/DB I/O.

### Exercise 15 — Fixed Clock and Expiring Data

Design an adapter looking up tokens with `expiresAt`. Inject `Clock.fixed(...)` and test valid, exact-expiration, and expired tokens. Define the `expiresAt == now` boundary without sleeping across time boundaries.

### Exercise 16 — Eventual Consistency

Suppose a provider promises updates become visible within a defined deadline. Write a bounded polling test. Distinguish **temporarily not visible** from **visible with mis-mapped values**. Why can retries never fix a broken converter?

### Exercise 17 — Concurrency Testing

Two workers concurrently send requests sharing an idempotency key. Use `CountDownLatch` to synchronize their start, then inspect final storage state. Why does counting callbacks with `AtomicInteger` fail to prove unique constraints or transaction correctness?

### Exercise 18 — Security Contracts

Design tests for an endpoint requiring authentication and tenant-scoped authorization. Include valid, missing, invalid, and cross-tenant cases. Explain how to test **without leaking credentials**, and why an API may intentionally return 404 instead of 403 per security policy.

### Exercise 19 — Auditing Suite Strength

A suite passes on the current adapter. Inject four mutants: wrong 404 handling, wrong ID mapping, swallowed `SQLException`, and mutable cache return. Identify which test catches each mutant; add assertions along **observable contracts** for any gaps.

### Exercise 20 — CI Planning

A team maintains in-memory, JDBC, HTTP, and message adapters, with an independently deployed HTTP provider. Plan test layers for PR, nightly, and pre-release stages. Define mandatory release gates, handling of **tests unrun due to missing infra**, and verifying providers against all active consumer versions.

## 35. Checklist Before Accepting an Adapter

1. **What does the port promise?** Inputs, outputs, errors, ordering, effects, and consistency documented?
2. **Who are the consumers?** Multiple consumer versions or services sharing the contract?
3. **Is it only a Java interface or also a wire schema?** Are all relevant boundaries tested?
4. **Is mapping isolated from I/O?** Pure unit tests for DTO/row/domain conversion?
5. **Are null/empty/error clearly separated?** Infrastructure failures never swallowed into not-found?
6. **Do external inputs enforce domain invariants?** IDs, required fields, prices, timestamps, enums protected?
7. **Is there a shared contract suite?** Do all implementations satisfy public expectations?
8. **Are expectations independent of the SUT?** Never querying the SUT to create its own oracle?
9. **Are real adapters tested?** JDBC with DB, HTTP over real sockets/schemas, broker with real messages per scope?
10. **Do test doubles stay in their lane?** Never treating fakes/mocks as proof of real networking/schemas?
11. **Are fixtures reproducible and self-cleaning?** No test-order or stale-data dependencies?
12. **Are error cases tested?** 404, 401/403, 429/503, timeouts, corrupt payloads, DB failures?
13. **Are test timeouts bounded?** No infinite waits or arbitrary sleeps?
14. **Do write operations have explicit guarantees?** Transactions, rollbacks, idempotency, duplicate keys?
15. **Can messages redeliver?** Tested redelivery, ack timing, retries, and dead-lettering?
16. **Are time-consistency expectations stated?** Strong reads, eventual visibility, TTLs, clocks, deadlines?
17. **Are concurrency and resource ownership safe?** No unsafe shared fixtures or connections?
18. **Is compatibility policy covered?** Unknown fields, new enums, versions, schema migrations?
19. **Are security contracts tested?** AuthN, authZ, multi-tenancy, log redaction?
20. **When do tests run in CI?** Mandatory suites never silently skipped; active contract versions verified?
21. **Do pass reports reflect exact scope?** Distinguish unit, fake, integration, provider, and E2E?
22. **Is production observed?** Safe metrics, traces, and mapping/timeout alerts catching unsimulated edge cases?

## 36. Key Takeaways

**Contract testing protects observable behavior at boundaries, rather than locking down internal implementation details.** A JDBC, HTTP, or in-memory adapter can use completely different mechanisms while fulfilling the exact same `CustomerPort`: returning valid values when present, empty when absent, and clearly distinguishing data errors from infrastructure failures.

In **ports and adapters** architecture, a shared contract suite verifies **substitutability across implementations**. Yet fake tests never prove SQL works, transport mocks never prove URLs/headers/schemas are right, and consumer HTTP contract tests never prove the real provider complies. Verify **the exact boundary** with appropriate environments and understand what each test type can—and cannot—observe.

For write operations or asynchronous communication, contracts extend to **transactions, retries, idempotency, timeouts, message redelivery, and temporal consistency**. Those promises never emerge automatically from a Java interface or lambda; they demand infrastructure mechanisms, reliable fixtures, and assertions on **final durable state**.

**FUNCTIONAL_PROGRAMMING** thinking clarifies all of this: **separate pure mapping and validation from I/O, use named types to model errors and absence, keep dependencies explicit, and verify effects at coordinated boundaries**. When contracts are written clearly and verified across layers, swapping integration technologies preserves business semantics reliably across the rest of the application.
