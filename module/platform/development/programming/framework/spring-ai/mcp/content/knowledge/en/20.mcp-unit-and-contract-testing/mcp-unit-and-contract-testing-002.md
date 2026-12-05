# Testing the Business Layer Independently of Protocol and AI Models

In **SPRING_AI_MCP** (Spring AI integrating the **Model Context Protocol**), a user might ask **ChatClient** about inventory levels, the model selects an MCP tool, the MCP Client sends **tools/call**, and the MCP Server receives arguments and delegates to the business layer. If all business rules are written directly inside the MCP handler, the development team will struggle to verify accurately that stock is calculated properly, warehouse permissions are enforced, reservations are not double-written, and errors are returned consistently. Testing then depends on the AI model, network connection, transport, JSON-RPC, and backend storage simultaneously, making small defects very hard to isolate.

This lesson **"Testing the Business Layer Independently of Protocol and AI Models"** belongs to the **MCP Unit and Contract Testing** chapter. We will separate **business rules** from Spring AI `ChatClient`, MCP Client/Server, **STDIO**, **Streamable HTTP**, and protocol-boundary JSON Schemas. Then we test them quickly and deterministically with **JUnit 5**, appropriate **fakes/stubs/mocks**, controlled data, and business invariants. At the end of the lesson, we place these tests in the broader picture: contract tests protect MCP adapters and integration tests protect real connections, without forcing them to do the job of unit tests.

The sample business scope is a warehouse assistant with **get_stock** and **reserve_stock** capabilities, along with tenant/warehouse permissions. The Java examples illustrate architectural patterns; wherever application-defined interfaces/DTOs are used, this is explicitly noted—do not assume they are built-in APIs across every MCP Java SDK or Spring AI version.

**Core principle:** **test business rules in a place where neither an LLM nor an MCP transport needs to run**. The model may propose a call, while **the business service is responsible for deciding valid outcomes, checking permissions, and executing the operation**. Both responsibilities need separate test suites.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **business unit tests** from **MCP contract tests**, **integration tests**, and **ChatClient evaluations**.
2. Draw boundaries between **model/tool selection**, **MCP adapter**, **application service**, **domain rules**, and **infrastructure**.
3. Apply **ports-and-adapters / hexagonal architecture** so the business layer imports neither MCP nor LLM libraries.
4. Build **immutable objects** and **business value objects** with clear inputs and outputs.
5. Test calculations, quantity bounds, tenant/warehouse checks, permissions, and denial conditions using JUnit 5.
6. Use **fake repositories**, **stub clocks**, and **mocks** purposefully without coupling tests to implementation details.
7. Test idempotency as well as insufficient stock, indeterminate transactions, and invalid input cases.
8. Distinguish guarantees provable by unit tests from those that require real database/transport testing.
9. Test mapping between MCP arguments/results and application DTOs without calling a model.
10. Design a test suite that runs fast and deterministically in CI and aids diagnosis when MCP schemas change.

## 2. Scenario: One MCP Tool, Many Business Rules

The **warehouse-assistant** system consists of three component groups:

| Component | Example | Responsibility |
|---|---|---|
| **AI/UI orchestration** | Spring AI `ChatClient`. | Interpret user queries, propose tools, and present responses. |
| **MCP transport/adapter** | MCP Server over STDIO or Streamable HTTP. | Advertise tools, parse arguments, map results/errors per MCP. |
| **Business core** | `StockService`, `ReservationService`. | Compute stock, enforce policies, perform reservations per business invariants. |

An employee asks:

> How much SKU-18 is left in the HCM warehouse? Reserve five units for request R-105.

The model may select the **get_stock** tool and then **reserve_stock**. However, reservation validity must **not** be decided based on whether the model "sounds reasonable". The business layer must verify on its own:

- The caller is authenticated and holds the **stock:reserve** permission.
- The caller is authorized to act on **that exact tenant and warehouseCode**.
- The SKU exists; the reservation quantity is positive and within limits.
- **available = onHand − reserved** never goes negative.
- **requestId/idempotency key** does not create a duplicate transaction.
- A reused `requestId` with a different payload must be rejected.
- Data is persisted atomically without lost updates under concurrent requests.
- When stock is insufficient, no changes are persisted and a categorized business error is returned.

### 2.1. Why Not Test Everything Through ChatClient?

If a test sends a prompt to a model expecting it to invoke **reserve_stock**, a test FAIL could stem from:

1. The model picked the wrong tool.
2. `ToolCallbackProvider` exposed an outdated `inputSchema`.
3. The MCP Client sent a malformed request.
4. HTTP/STDIO disconnected.
5. The MCP Server deserialized incorrectly.
6. `StockService` miscalculated.
7. The database failed to write.
8. The model presented the result inaccurately.

Such an end-to-end test has value, **but it cannot isolate a business rule**. Unit tests should invoke `StockService`/`ReservationService` directly and assert the exact state and reason without crossing eight intermediate layers.

## 3. What Does "Independent of Protocol and Model" Mean?

The business layer **does not need to know** whether the original command came from `ChatClient`, a REST controller, a batch job, a CLI, or an MCP Server. It receives **normalized business objects** and a **trusted caller context**, then returns a result or error per the application contract.

~~~mermaid
flowchart TD
    U["User"] --> CHAT["Spring AI ChatClient"]
    CHAT --> MCPCLIENT["MCP Client"]
    MCPCLIENT --> TRANSPORT["STDIO / Streamable HTTP"]
    TRANSPORT --> SERVER["MCP Server adapter"]
    SERVER --> APP["ReservationService"]
    APP --> DOMAIN["Domain rules + value objects"]
    APP --> PORT["Repository / clock / policy ports"]
    PORT --> INFRA["Database / external system"]
    TEST["JUnit 5 unit tests"] --> APP
    TEST --> FAKE["Fake repositories / fixed clock"]
    FAKE --> PORT
~~~

**Architectural criteria:**

- **Domain/service** does not import `ChatClient`, `McpSyncClient`, `McpAsyncClient`, JSON-RPC requests, or transport types.
- Protocol types such as `ToolCallResult` do not penetrate the business core; adapters convert them to/from DTOs or domain objects.
- Business errors do not have to be represented as `isError: true`; the adapter handles that mapping.
- Unit tests can instantiate the service with **new**, without `@SpringBootTest` or a model requiring an API key.
- Repositories, clocks, transaction boundaries, and external dependencies pass through **ports**, allowing substitution with test doubles.
- Real authorization checks still reside in the domain/application service or a trusted policy, never solely in prompts.

### 3.1. "Independent" Does Not Mean Skipping MCP Testing

Unit tests can prove **quantities are non-negative**, but they cannot prove that a real **tools/call** deserialized the quantity properly. To protect the whole system, we still need:

- **Adapter/component tests**: argument mapping, validation, and error mapping.
- **MCP contract tests**: `tools/list`, `inputSchema`, `tools/call`, `outputSchema`, and protocol errors.
- **Transport integration tests**: STDIO child process, Streamable HTTP, timeouts/authentication.
- **AI behavior evaluations**: model tool selection and grounded answer synthesis.

These tests **complement** unit tests; they do not replace them.

## 4. Boundaries via Ports & Adapters

A common organization pattern:

~~~text
warehouse-assistant/
  domain/
    Stock.java
    StockKey.java
    Reservation.java
    DomainError.java
  application/
    ReservationService.java
    CallerContext.java
    ReserveCommand.java
    StockRepository.java
    ReservationRepository.java
  adapters/
    mcp/
      InventoryToolAdapter.java
      ToolResultMapper.java
    persistence/
      JdbcStockRepository.java
      JdbcReservationRepository.java
    http/
      StockRestController.java
  tests/
    ReservationServiceTest.java
    InventoryToolAdapterTest.java
    MpcServerContractTest.java
~~~

This is a **suggested structure**, not a mandatory file layout or evidence that these files already exist. A real source layout may use different packages while preserving the dependency direction:

~~~text
MCP/REST adapter  ---> application service ---> domain
                         |
                         v
                 repository/policy ports
                         ^
                         |
              database/service adapters
~~~

**The business core never depends backward on the MCP adapter.** If you swap REST for STDIO or upgrade Spring AI, your business unit tests should continue running unchanged.

### 4.1. What Belongs in the Adapter

- Decode **tools/call.arguments** and validate JSON shape.
- Convert strings/numbers into strongly typed DTOs.
- Extract the authenticated principal from a trusted security context.
- Invoke the application service.
- Map domain errors to **CallToolResult**, `structuredContent`, or JSON-RPC errors appropriate to the SDK/revision.
- Serialize `outputSchema` and avoid leaking internal details.
- Enforce payload size limits and handle transport timeouts.

### 4.2. What Belongs in the Business Core

- Verify permissions for the exact tenant/warehouse.
- Enforce reservation quantity bounds.
- Compute stock levels and non-negativity invariants.
- Detect reused `requestId` values and payload conflicts.
- Apply quantity reconciliation and order status rules.
- Determine business outcomes: **success, insufficient stock, forbidden, not found, conflict**.
- Coordinate repositories under an explicitly designed transaction boundary.

Do not delegate any item in this list to the `ChatClient` **system prompt**.

## 5. Start with Business Specifications Before Writing Tests

Before reaching for JUnit, describe the **invariants** and **postconditions** of the reservation operation.

| Rule | Input/precondition | Result/postcondition |
|---|---|---|
| **R1 — Proper permission** | Caller has `stock:reserve` and assigned warehouse. | Required before reservation is allowed. |
| **R2 — Proper tenant** | `StockKey` carries the trusted caller's tenant. | Never reads another tenant's data. |
| **R3 — Valid quantity** | 1 ≤ quantity ≤ business limit. | Invalid quantity leaves the store unchanged. |
| **R4 — SKU exists** | `StockKey` finds a record. | Otherwise `NOT_FOUND`, no writes. |
| **R5 — Sufficient stock** | available ≥ quantity. | `reserved` increases by `quantity`, `available` decreases by `quantity`. |
| **R6 — Non-negative** | onHand ≥ reserved ≥ 0. | Invariant holds after the operation. |
| **R7 — Idempotent replay** | Same tenant + `requestId` + payload. | Returns same operation; no additional stock deducted. |
| **R8 — RequestId conflict** | Existing `requestId` with different payload. | `CONFLICT`, no writes. |
| **R9 — Atomicity** | Two mutations: stock + reservation. | Commit or roll back together; tested against real DB. |
| **R10 — Concurrency** | Multiple concurrent requests. | No over-reserve or lost updates; tested transactionally. |

A unit test with a fake store can verify rules **R1–R8** in a sequential flow. **R9–R10 require additional testing against real transactions/databases**; an in-memory fake does not prove production isolation levels or unique indexes.

### 5.1. Numerical Specification

Example:

~~~text
onHand=70
reserved=28
available=70-28=42
request quantity=5

After reserving:
  onHand=70
  reserved=33
  available=37
~~~

If **quantity=43** is requested, the service must return **INSUFFICIENT_STOCK** without altering `reserved`. If quantity is 0/negative or exceeds the limit, the service returns **INVALID_ARGUMENT**. If the caller only holds **stock:read**, the operation must be blocked even if proposed by the model.

### 5.2. What Is the Contract When a Tool Is Called by an LLM?

The model might generate:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "quantity": 5,
  "role": "ADMIN",
  "tenantId": "tenant-other"
}
~~~

Model-supplied **role** and **tenantId** are **not trusted identities**. The adapter extracts the caller context from the authentication system and forwards only valid business parameters to the service. The service itself still checks permissions and scopes.

## 6. Building Pure Java Domain Types

The following types illustrate a business core decoupled from MCP:

~~~java
import java.util.Objects;
import java.util.Set;

public record StockKey(
    String tenantId,
    String warehouseCode,
    String sku
) {}

public record Stock(
    StockKey key,
    long onHand,
    long reserved
) {
    public long available() {
        return Math.subtractExact(onHand, reserved);
    }

    public Stock reserve(long quantity) {
        return new Stock(
            key,
            onHand,
            Math.addExact(reserved, quantity)
        );
    }
}

public record CallerContext(
    String subject,
    String tenantId,
    Set<String> warehouseCodes,
    Set<String> permissions
) {}

public record ReserveCommand(
    String sku,
    String warehouseCode,
    int quantity,
    String requestId
) {}

public record Reservation(
    String requestId,
    StockKey stockKey,
    int quantity
) {}
~~~

These records are **application types**, not MCP SDK classes. In production, add constructor/validation checks for invariants right when `Stock`/`CallerContext` are created (e.g., disallowing nulls, negative numbers, or mutable permission sets). In the example below, the service performs the validation needed for the reservation flow.

### 6.1. Categorized Domain Errors

~~~java
public enum DomainErrorCode {
    INVALID_ARGUMENT,
    FORBIDDEN,
    STOCK_NOT_FOUND,
    INSUFFICIENT_STOCK,
    IDEMPOTENCY_CONFLICT
}

public final class DomainException extends RuntimeException {
    private final DomainErrorCode code;

    public DomainException(DomainErrorCode code) {
        super(code.name());
        this.code = code;
    }

    public DomainErrorCode code() {
        return code;
    }
}
~~~

Do not rely primarily on exception messages when testing logic. The **error code** is an explicit testable contract, whereas localized messages can change while semantics stay identical.

### 6.2. Storage Layer Ports

~~~java
import java.util.Optional;

public interface StockRepository {
    Optional<Stock> find(StockKey key);
    void save(Stock stock);
}

public interface ReservationRepository {
    Optional<Reservation> find(
        String tenantId, String requestId
    );
    void save(String tenantId, Reservation reservation);
}
~~~

The service only knows **interfaces**, not SQL, JPA, Redis, HTTP, or MongoDB. These **ports** let unit tests use a fake store while infrastructure adapters handle real data mapping.

## 7. A Directly Testable ReservationService

The following code keeps business logic separate from MCP:

~~~java
import java.util.Objects;

public final class ReservationService {

    private final StockRepository stocks;
    private final ReservationRepository reservations;

    public ReservationService(
        StockRepository stocks,
        ReservationRepository reservations
    ) {
        this.stocks = Objects.requireNonNull(stocks);
        this.reservations = Objects.requireNonNull(reservations);
    }

    public Reservation reserve(
        CallerContext caller,
        ReserveCommand command
    ) {
        if (caller == null || command == null) {
            throw new DomainException(
                DomainErrorCode.INVALID_ARGUMENT
            );
        }

        if (!caller.permissions().contains("stock:reserve")
                || !caller.warehouseCodes()
                    .contains(command.warehouseCode())) {
            throw new DomainException(DomainErrorCode.FORBIDDEN);
        }

        if (command.quantity() < 1
                || command.quantity() > 100
                || command.sku() == null
                || command.sku().isBlank()
                || command.warehouseCode() == null
                || command.requestId() == null
                || command.requestId().isBlank()
                || caller.tenantId() == null) {
            throw new DomainException(
                DomainErrorCode.INVALID_ARGUMENT
            );
        }

        StockKey key = new StockKey(
            caller.tenantId(),
            command.warehouseCode(),
            command.sku()
        );

        var existing = reservations.find(
            caller.tenantId(), command.requestId()
        );

        if (existing.isPresent()) {
            Reservation prior = existing.get();
            if (!prior.stockKey().equals(key)
                    || prior.quantity() != command.quantity()) {
                throw new DomainException(
                    DomainErrorCode.IDEMPOTENCY_CONFLICT
                );
            }
            return prior;
        }

        Stock stock = stocks.find(key).orElseThrow(
            () -> new DomainException(
                DomainErrorCode.STOCK_NOT_FOUND
            )
        );

        if (stock.available() < command.quantity()) {
            throw new DomainException(
                DomainErrorCode.INSUFFICIENT_STOCK
            );
        }

        Stock updated = stock.reserve(command.quantity());
        Reservation created = new Reservation(
            command.requestId(), key, command.quantity()
        );

        // Both operations MUST share a transaction in production.
        stocks.save(updated);
        reservations.save(caller.tenantId(), created);
        return created;
    }
}
~~~

This snippet illustrates **domain logic for a sequential execution flow**. It is **not yet a complete race/rollback-safe implementation**: if two concurrent requests both observe no existing `requestId` or sufficient `stock.available` before writing, both could over-reserve stock. When integrating a database, you need **a transaction boundary, a unique constraint on `(tenantId, requestId)`, locking/version checks, or atomic conditional updates**. Unit tests with fakes do not prove real storage guarantees.

### 7.1. Why Doesn't the Service Accept McpCallToolRequest?

If `reserve` accepted a JSON-RPC request directly, business tests would depend on protocol bodies, transport client versions, and JSON structure. The design above accepts only **ReserveCommand** and **CallerContext**, enabling reuse across REST, CLI, MCP, or other workflows.

### 7.2. Validation Order Matters

In this example, the service checks permissions before reading stock. This reduces the risk of **unauthorized callers probing whether a SKU or warehouse exists** via error messages. You still need to review policies around existence secrecy, error mapping order, and timing side channels.

Never assume that because JSON Schema blocked negative quantities, the business service can omit validation: another client might invoke the port directly or an adapter might have a bug.

## 8. Fake Repositories for Unit Tests

A **fake** provides minimal storage behavior for testing business logic without connecting to a real database.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeStockRepository implements StockRepository {
    final Map<StockKey, Stock> data = new HashMap<>();
    int saves;

    @Override
    public Optional<Stock> find(StockKey key) {
        return Optional.ofNullable(data.get(key));
    }

    @Override
    public void save(Stock stock) {
        saves++;
        data.put(stock.key(), stock);
    }
}

final class FakeReservationRepository
        implements ReservationRepository {

    final Map<String, Reservation> data = new HashMap<>();
    int saves;

    private String key(String tenantId, String requestId) {
        return tenantId + ":" + requestId;
    }

    @Override
    public Optional<Reservation> find(
        String tenantId, String requestId
    ) {
        return Optional.ofNullable(
            data.get(key(tenantId, requestId))
        );
    }

    @Override
    public void save(
        String tenantId, Reservation reservation
    ) {
        saves++;
        data.put(
            key(tenantId, reservation.requestId()),
            reservation
        );
    }
}
~~~

**Warning:** concatenating `tenantId + ":" + requestId` as a fake map key is purely for readability. With real data, use a composite key or unique constraint to prevent delimiter collisions. The fake above also **lacks transactions, isolation, locking, or durability**; use it solely to test **input–outcome–state in a single sequential flow**.

### 8.1. Why Are Fakes Better Than Mocks in Some Cases?

For a reservation operation, what matters is **how much stock remains afterward**, **which reservation was stored**, and **whether replaying the same `requestId` deducts extra stock**. Fakes answer these questions through explicit state. Mock repositories can help verify a **mandatory interaction**, yet tests should not break merely because the service reorders method calls while preserving every invariant.

### 8.2. A Readable Test Fixture

~~~java
final class ReservationFixture {
    final FakeStockRepository stocks =
        new FakeStockRepository();

    final FakeReservationRepository reservations =
        new FakeReservationRepository();

    final ReservationService service =
        new ReservationService(stocks, reservations);

    final StockKey hcmSku18 =
        new StockKey("tenant-a", "HCM", "SKU-18");

    ReservationFixture() {
        stocks.data.put(
            hcmSku18,
            new Stock(hcmSku18, 70, 28)
        );
    }

    CallerContext managerHcm() {
        return new CallerContext(
            "manager-1", "tenant-a",
            Set.of("HCM"),
            Set.of("stock:read", "stock:reserve")
        );
    }

    CallerContext staffHcm() {
        return new CallerContext(
            "staff-1", "tenant-a",
            Set.of("HCM"),
            Set.of("stock:read")
        );
    }
}
~~~

When each test creates a **fresh ReservationFixture**, tests stay independent without resetting a database or relying on execution order.

## 9. JUnit 5 Unit Tests for Success and Invariants

The following example uses **JUnit Jupiter 5** and the records/service/fakes defined above. Classes can live in separate Java files; imports are kept minimal.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReservationServiceTest {

    @Test
    void reserveReducesAvailableAndRecordsOperation() {
        ReservationFixture fixture = new ReservationFixture();

        Reservation result = fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand("SKU-18", "HCM", 5, "req-105")
        );

        assertEquals("req-105", result.requestId());
        assertEquals(5, result.quantity());

        Stock updated = fixture.stocks.data.get(
            fixture.hcmSku18
        );
        assertEquals(70, updated.onHand());
        assertEquals(33, updated.reserved());
        assertEquals(37, updated.available());

        assertEquals(1, fixture.stocks.saves);
        assertEquals(1, fixture.reservations.saves);
    }

    @Test
    void insufficientStockDoesNotMutateRepositories() {
        ReservationFixture fixture = new ReservationFixture();

        DomainException failure = assertThrows(
            DomainException.class,
            () -> fixture.service.reserve(
                fixture.managerHcm(),
                new ReserveCommand(
                    "SKU-18", "HCM", 43, "req-too-large"
                )
            )
        );

        assertEquals(
            DomainErrorCode.INSUFFICIENT_STOCK,
            failure.code()
        );
        assertEquals(0, fixture.stocks.saves);
        assertEquals(0, fixture.reservations.saves);
        assertEquals(
            42,
            fixture.stocks.data.get(
                fixture.hcmSku18
            ).available()
        );
    }
}
~~~

What matters is not just the exception, but also **zero state mutation**. A test that only checks for an "insufficient stock" message could miss a bug where the service deducted stock before throwing.

### 9.1. Why Are Exact Assertions Better Than Model Evaluation?

A model might answer "about 37 units left in stock" and sound plausible without guaranteeing the request was recorded properly. Unit tests verify **70 − 33 = 37**, the reservation record, and exact save counts against the fixture without guessing from generated prose.

### 9.2. Do Not Overfit to Method Call Counts

In the example above, save counts verify that a successful operation writes once. If the service adopts another repository API using transactional/conditional updates that yields the same result, tests should favor **observable state and domain outcomes**; assert interactions only when the interaction itself is a technical requirement.

## 10. Testing Permissions, Tenants, and Denial Before Reading Data

An MCP tool may be selected by a model even when the user lacks permission, or another caller might invoke the endpoint directly. The business service must enforce policy independently of `ChatClient`.

### 10.1. Missing Write Permission Test

~~~java
@Test
void staffCannotReserveStock() {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.staffHcm(),
            new ReserveCommand("SKU-18", "HCM", 5, "req-1")
        )
    );

    assertEquals(DomainErrorCode.FORBIDDEN, failure.code());
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

### 10.2. Wrong Warehouse Test

~~~java
@Test
void managerWithOnlyHcmCannotReserveHan() {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand("SKU-18", "HAN", 5, "req-2")
        )
    );

    assertEquals(DomainErrorCode.FORBIDDEN, failure.code());
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

### 10.3. Tenant Isolation Test

A dangerous bug is looking up stock by **sku + warehouseCode** while omitting **tenantId**. When two tenants share warehouse code "HCM", a tenant A caller could read or reserve tenant B's inventory.

Tests should seed two `StockKey` entries:

~~~text
tenant-a / HCM / SKU-18 → onHand=70, reserved=28
tenant-b / HCM / SKU-18 → onHand=900, reserved=0
~~~

After a tenant A caller reserves five units, verify **only tenant-a's record changed** and `tenant-b` remains untouched. This test forces business logic to rely on the **trusted tenantId from CallerContext**, never a `tenantId` from LLM-generated arguments.

**Warning:** if the application's authentication context can be spoofed, a unit test on `CallerContext` does not prove real identity propagation. Add adapter/security integration tests to confirm the principal comes from Spring Security or another trusted source.

## 11. Idempotency Unit Tests: Same Request Never Writes Twice

MCP tools can be invoked repeatedly due to duplicate user submissions, multiple tool calls generated by the model, or host retries after transport errors. For a side-effecting tool like **reserve_stock**, the business layer must prevent duplicate writes via an **idempotency key**.

### 11.1. Replaying the Same requestId and Payload

~~~java
@Test
void sameRequestIdAndPayloadDoesNotReserveTwice() {
    ReservationFixture fixture = new ReservationFixture();

    ReserveCommand command = new ReserveCommand(
        "SKU-18", "HCM", 5, "req-105"
    );

    Reservation first = fixture.service.reserve(
        fixture.managerHcm(), command
    );

    Reservation second = fixture.service.reserve(
        fixture.managerHcm(), command
    );

    assertEquals(first, second);
    assertEquals(
        37,
        fixture.stocks.data.get(
            fixture.hcmSku18
        ).available()
    );
    assertEquals(1, fixture.stocks.saves);
    assertEquals(1, fixture.reservations.saves);
}
~~~

What matters is that **available quantity drops only once**. A test that only checks two responses share the same `requestId` could miss a bug where every replay deducts another five units.

### 11.2. Same requestId with Different Payload Must Conflict

~~~java
@Test
void sameRequestIdDifferentQuantityIsConflict() {
    ReservationFixture fixture = new ReservationFixture();

    fixture.service.reserve(
        fixture.managerHcm(),
        new ReserveCommand("SKU-18", "HCM", 5, "req-105")
    );

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand(
                "SKU-18", "HCM", 6, "req-105"
            )
        )
    );

    assertEquals(
        DomainErrorCode.IDEMPOTENCY_CONFLICT,
        failure.code()
    );
    assertEquals(37,
        fixture.stocks.data.get(
            fixture.hcmSku18
        ).available()
    );
    assertEquals(1, fixture.stocks.saves);
    assertEquals(1, fixture.reservations.saves);
}
~~~

### 11.3. Checking Idempotency Key Scope

A `requestId` should be explicitly namespaced, such as **tenantId + operation type + requestId** when required by design. In a multi-tenant system, two customers reusing `"req-105"` must never accidentally receive each other's reservation.

Minimum unit test coverage must include:

- Same tenant, same `requestId`, same payload → replay succeeds, no extra writes.
- Same tenant, same `requestId`, different SKU/warehouse/quantity → conflict.
- Different tenant, same `requestId` → two independent operations per the defined namespace.
- Caller loses permission after the first call → do not return sensitive data if policy mandates reauthorization.
- Blank or malformed `requestId` → invalid input, no writes.
- Expired idempotency key retention → explicit rule; never silently treat old requests as new if duplicates pose a risk.

**Unit test limitation:** a sequential fake repository cannot prove two concurrent requests won't both pass `find() is empty`. Database unique constraints and transactions are mandatory safeguards when real data must prevent duplicate writes.

## 12. Testing Data Boundaries and Invariants with Parameterized Tests

Instead of testing just one good quantity and one bad quantity, test the **boundaries** of the input domain.

### 12.1. Parameterized Test for Invalid Quantities

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

@ParameterizedTest
@ValueSource(ints = {-100, -1, 0, 101, 1000})
void rejectsInvalidQuantityWithoutWriting(int quantity) {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand(
                "SKU-18", "HCM", quantity, "req-invalid"
            )
        )
    );

    assertEquals(
        DomainErrorCode.INVALID_ARGUMENT,
        failure.code()
    );
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

Valid boundaries matter too: quantities **1** and **100** may be valid under policy, yet if stock only has **42**, requesting **100** must return **INSUFFICIENT_STOCK**, not **INVALID_ARGUMENT**. Tests must distinguish **input data constraints** from **state-dependent business rules**.

### 12.2. Data Matrix Should Include

| Category | Example input | Expectation |
|---|---|---|
| Minimum valid quantity | 1 | Succeeds only if stock available. |
| Maximum valid quantity | 100 | Validation PASSES; inventory may still be insufficient. |
| Zero/negative quantity | 0, -1 | `INVALID_ARGUMENT`. |
| Quantity exceeding limit | 101 | `INVALID_ARGUMENT`. |
| Null/blank SKU | null, whitespace | `INVALID_ARGUMENT`. |
| Non-existent SKU | `SKU-UNKNOWN` | `STOCK_NOT_FOUND` if caller authorized. |
| Unauthorized warehouse | `HAN` for HCM-only caller | `FORBIDDEN` before reading data. |
| Different tenant | `tenant-b` records | Never reads/writes another tenant's records. |
| `available` equals `quantity` | 42 and 42 | Succeeds, `available = 0`. |
| `available` less than `quantity` | 42 and 43 | `INSUFFICIENT_STOCK`, no writes. |
| `reserved` greater than `onHand` (corrupt state) | `onHand=5`, `reserved=8` | Detects invalid data; never treats negative `available` as normal. |
| Overflow/type coercion | Values exceeding system type | Rejects/guards against overflow without wraparound. |

If inspection shows `Stock.available()` could return a negative number when initialized with corrupt data, add an invariant check in the constructor/domain factory or when loading from the repository; the initial record was intentionally simple to highlight the gap needing tests.

### 12.3. Property-Based Tests

For the inventory model:

~~~text
0 <= reserved <= onHand
available = onHand - reserved

If 1 <= quantity <= available:
  reserve(quantity) must ensure:
    new.onHand = old.onHand
    new.reserved = old.reserved + quantity
    new.available = old.available - quantity
~~~

A property-based testing library like **jqwik** can generate many inputs satisfying the preconditions. However, never use unseeded/unlogged randomness that produces flaky tests. When a counterexample appears, save **the seed and minimized dataset** as a regression fixture.

**Property-based tests still do not replace transaction integration tests.** They prove pure formulas or state machines across input ranges, not database isolation under load.

### 12.4. When Is Mutation Testing Useful?

A mutation testing tool like **PIT** can try changing `available < quantity` to `available <= quantity` or deleting a permission check. If tests fail to catch the mutation, the suite lacks boundary cases or assertions.

However, mutation score is only a supporting metric. You do not need to run mutation testing on every build if the cost is high; prioritize high-risk rules like money, inventory, authorization, and idempotency.

## 13. Clocks, Time, and External Dependencies Must Be Controlled

A service may enforce reservation expiry, delivery dates, business hours, or `requestId` TTLs. If code calls `Instant.now()` or `Thread.sleep()` directly, unit tests can depend on wall-clock time and become flaky.

### 13.1. Inject Clock Instead of Reading Global Time

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ReservationExpiryPolicy {
    private final Clock clock;
    private final Duration validity;

    public ReservationExpiryPolicy(
        Clock clock,
        Duration validity
    ) {
        this.clock = clock;
        this.validity = validity;
    }

    public Instant expiresAt() {
        return Instant.now(clock).plus(validity);
    }

    public boolean isExpired(Instant expiration) {
        return !Instant.now(clock).isBefore(expiration);
    }
}
~~~

Unit test using a fixed clock:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void reservationExpiresAtBoundary() {
    Instant now = Instant.parse("2026-11-28T08:00:00Z");
    Clock fixed = Clock.fixed(now, ZoneOffset.UTC);

    ReservationExpiryPolicy policy =
        new ReservationExpiryPolicy(
            fixed, Duration.ofMinutes(15)
        );

    Instant expiration = policy.expiresAt();

    assertEquals(
        Instant.parse("2026-11-28T08:15:00Z"),
        expiration
    );
    assertFalse(policy.isExpired(
        Instant.parse("2026-11-28T08:15:01Z")
    ));
    assertTrue(policy.isExpired(expiration));
}
~~~

Not every domain uses the `now >= expiration` boundary; document the rule per contract. **UTC instants** and warehouse time zones are separate concerns: if policy says "shift ends at 17:00 HCM time", unit tests must verify `ZoneId` conversions rather than relying on the CI runner's default timezone.

### 13.2. Do Not Mock Everything

`Clock` already has a built-in fixed implementation, so Mockito is unnecessary. **Pure functions** computing `available` or evaluating permissions can be tested directly with values. Dependencies that typically warrant fakes/mocks are:

- Databases/repositories.
- External inventory APIs or payment/shipping services.
- Event publishers.
- File storage.
- Time providers and random/ID generators when results depend on them.

The goal is not creating lots of mocks to look "unit-like", but making tests **deterministic and focused on verifying real business behavior**.

### 13.3. Fake External Gateway for Pricing/ETA

Suppose business logic needs an ETA lookup: define a `DeliveryEstimateGateway` port returning a domain type like `Duration` or `DeliveryEstimate`, never raw HTTP JSON or MCP `ToolResult`.

Test the business service with a stub gateway returning **2 days**, mapping timeouts to an appropriate domain error, or returning an invalid estimate. Test the HTTP/MCP adapter separately for mapping and timeouts.

Do not mock `ChatClient` to simulate a shipping service; `ChatClient` is not a business domain interface.

## 14. Fake, Stub, Mock, and Spy: Choosing the Tool by Test Question

| Test double | Characteristic | When to use |
|---|---|---|
| **Dummy** | Object passed in but never used. | Constructors or branches that do not touch the dependency. |
| **Stub** | Returns canned data. | Testing out-of-stock branches or APIs returning specific states. |
| **Fake** | Has lightweight working logic, usually in-memory. | Testing before/after state, replay/idempotency. |
| **Mock** | Sets interaction expectations; verifies calls. | Proving no event is emitted on failure or only one command is sent. |
| **Spy** | Wraps a real object and observes calls. | Narrow cases; avoid testing implementation details. |

### 14.1. Mockito Example for a Critical Interaction

Suppose `ReservationEventPublisher` is a port required to emit events only after transaction commit. A unit test can mock the publisher to verify **no emission** when stock is insufficient; however, verifying **emission happens only after real commit** requires a transaction/outbox integration test.

~~~java
// Separate example for notification port, not a required
// part of the simple ReservationService in Section 7.
ReservationEventPublisher publisher =
    org.mockito.Mockito.mock(
        ReservationEventPublisher.class
    );

// After the service rejects due to missing permission/insufficient stock:
org.mockito.Mockito.verifyNoInteractions(publisher);
~~~

This is meaningful when **not emitting an event on failure** is a business requirement. Do not verify `find()` call counts just because of current code structure; another implementation might optimize queries while returning the exact same outcome.

### 14.2. When Fake Repositories Mislead

In-memory fakes typically:

- Do not enforce database unique constraints.
- Do not roll back earlier writes on subsequent failure.
- Lack optimistic locking or transaction isolation.
- Do not validate SQL tenant-filtering predicates.
- Do not simulate deadlocks, serialization failures, or disconnects.
- Do not simulate committing a transaction and losing the response.

Therefore, use fakes for **pure rules**, and real databases/containers for **storage and concurrency guarantees**.

## 15. Transactions and Concurrency: Where Unit Tests Are Not Enough

Returning to the service example:

~~~text
1. Read stock: available = 6.
2. Check quantity = 5.
3. Save updated reserved stock.
4. Save reservation record.
~~~

If two concurrent requests run simultaneously, both could read `available=6`, consider it valid, and either overwrite each other or create two reservations while incrementing `reserved` only once.

### 15.1. Guarantees Required at Storage Layer

| Invariant | Possible production mechanism | Which test is needed? |
|---|---|---|
| Both mutations commit/roll back together | Database transaction. | DB integration test. |
| No duplicate `requestId` | Unique constraint on tenant + `requestId`, upsert/transaction. | DB integration under race. |
| No over-reserve | Conditional UPDATE, row lock, or optimistic version. | Concurrency integration. |
| No lost updates | Version column/CAS, proper isolation level. | Concurrency integration. |
| Post-commit timeout reconcilable | Operation record/idempotency query. | Integration fault injection. |
| Events never emitted pre-commit | Transactional outbox or equivalent. | DB/event integration. |

An illustrative query for an atomic conditional reserve:

~~~sql
UPDATE stock
SET reserved = reserved + :quantity
WHERE tenant_id = :tenantId
  AND warehouse_code = :warehouseCode
  AND sku = :sku
  AND on_hand - reserved >= :quantity;
~~~

The application must check **the affected row count**. However, an atomic update alone does not solve the full **reservation record + requestId** flow; transactions and appropriate unique constraints are required. The SQL above is conceptual; exact syntax/upsert/locking depends on the real database.

### 15.2. Unit Tests and Integration Tests Have Different Responsibilities

**Unit test**: two sequential calls with the same `requestId` deduct stock only once.

**Integration test**: two real concurrent threads/transactions invoking the same `requestId` produce **one reservation**, without double-holding stock or unhandled conflict failures.

**Integration test**: if a transaction fails after updating stock and before inserting the reservation, rollback restores stock to its initial state.

**Fault injection test**: backend commits, then HTTP/MCP response is lost; retrying does not duplicate side effects.

### 15.3. Never Use Sleep to "Guarantee" a Race

To test concurrency, use **CountDownLatch, CyclicBarrier**, or synchronization primitives controlling start points against a real database, and verify invariants once all futures finish. `Thread.sleep(100)` does not guarantee two transactions interleave as intended; it creates flaky tests.

Enforce timeouts and cleanup so deadlocks never hang CI. And if a race cannot be reproduced locally, still design locking/unique constraints from sound invariants rather than inferring safety from a lucky PASS.

## 16. Testing the MCP Adapter as a Separate Layer

In practice, an MCP Server may register tools via annotations, callbacks, or APIs belonging to a specific MCP Java SDK / Spring AI release. **Java signatures vary by version**, yet the adapter's responsibility stays consistent: **parse JSON input into a command**, retrieve a trusted caller, invoke the service, and map results/errors.

### 16.1. Application-Level Adapter Pattern

~~~java
// PSEUDOCODE to illustrate the boundary.
// McpToolInput and McpToolOutput are application-defined types.
public final class ReserveStockToolAdapter {

    private final ReservationService service;

    public ReserveStockToolAdapter(ReservationService service) {
        this.service = service;
    }

    public McpToolOutput execute(
        McpToolInput input,
        CallerContext authenticatedCaller
    ) {
        ReserveCommand command = new ReserveCommand(
            input.requiredString("sku"),
            input.requiredString("warehouseCode"),
            input.requiredInt("quantity"),
            input.requiredString("requestId")
        );

        try {
            Reservation result = service.reserve(
                authenticatedCaller, command
            );
            return McpToolOutput.success(
                result.requestId(),
                result.stockKey().sku(),
                result.quantity()
            );
        } catch (DomainException failure) {
            return McpToolOutput.businessError(
                failure.code().name()
            );
        }
    }
}
~~~

`McpToolInput`/`McpToolOutput` are **illustrative abstractions**, not mandatory Spring AI or MCP SDK classes. Input parsing may throw validation errors **before** the `try/catch`; production adapters must classify parse/schema errors as well. Mapping to `CallToolResult`, `structuredContent`, `isError`, and specific JSON-RPC codes belongs in the adapter depending on revision/SDK.

### 16.2. Component-Testing the Adapter Without an LLM

In adapter tests, use a **fake/mock ReservationService** or the real service backed by fake repositories:

- Input missing `quantity` → adapter returns proper validation error; service is never called.
- `quantity` is a wrong-type string → parser rejects instead of coercing arbitrarily.
- Caller lacks permission → domain error **FORBIDDEN** maps properly without leaking stack traces.
- Successful reservation → output contains accurate `requestId`, `sku`, and `quantity`.
- Service returns **INSUFFICIENT_STOCK** → not turned into HTTP 500 or a fake tool success.
- Input includes model-supplied `role=ADMIN`/`tenantId` → never overrides authenticated principal.
- Output contains internal sensitive fields → mapper omits them from `structuredContent`.
- Same domain error via REST and MCP shares identical semantics despite differing representations.

When the adapter is pure mapping, unit/component tests can run without opening a transport. **Real MCP contract tests** remain necessary to prove the SDK registered the tool and serialized JSON-RPC accurately.

### 16.3. Do Not Let Protocol DTOs Leak into the Domain

Poor design:

~~~text
ReservationService.reserve(McpCallToolRequest request)
    -> reads request.params.arguments ...
    -> constructs McpCallToolResult directly
~~~

Better:

~~~text
MCP request
  → ReserveStockToolAdapter
  → ReserveCommand + CallerContext
  → ReservationService
  → Reservation or DomainException
  → MCP result/error mapper
~~~

This is why unit tests continue passing after switching STDIO to Streamable HTTP or upgrading the MCP SDK.

## 17. MCP Contract Tests: Protecting the Protocol Boundary Without Confusing Them with Unit Tests

An **MCP contract test** verifies that the server genuinely advertises and honors the contract expected by clients. It should not use an LLM; a test MCP Client sending structured JSON-RPC suffices.

### 17.1. Contracts to Verify

1. Connect/handshake using the **protocol revision** pinned by the project; do not apply older-revision assumptions to newer ones.
2. Capability **tools** is advertised accurately; client does not invoke unsupported methods.
3. **tools/list** includes the exact `reserve_stock` name and `inputSchema`.
4. **tools/call** with valid arguments returns the expected result.
5. Input missing `quantity` is rejected per the committed error mapping.
6. Unauthorized caller cannot trigger side effects.
7. **outputSchema**, if advertised, matches received **structuredContent**.
8. Business tool errors surface properly via **isError**/JSON-RPC errors per SDK design.
9. Tool metadata updates trigger refresh when **tools.listChanged** is supported.
10. Startup/reconnect/transport timeouts neither leak credentials nor cause duplicate execution.

### 17.2. Wire Message Example

~~~json
{
  "jsonrpc": "2.0",
  "id": 51,
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM",
      "quantity": 5,
      "requestId": "req-contract-1"
    }
  }
}
~~~

A successful response may use `CallToolResult` with `content` and `structuredContent` per the protocol/SDK in use. Verify:

- `requestId` in the response matches the operation.
- `quantity` equals 5; `warehouseCode` and `sku` are not mis-mapped.
- No tokens or `internalNotes` enter the result.
- No model-supplied `role`/`tenant` fields are accepted as auth.
- Backend holds exactly **one reservation**, with zero duplicate side effects.

**Note:** `requestId` is inside `arguments` because **the tool's business contract** defines it; it is not a general required field of MCP `tools/call`.

### 17.3. Distinguishing Contract Tests and Integration Tests

- **Contract tests** focus on API/protocol semantics at the boundary: tool names, schemas, requests/responses/errors.
- **Integration tests** focus on collaboration among real components: MCP client/server, Spring Security, DB, network/STDIO, transactions.
- A single test can check both; naming matters less than **the target and risk sources covered**.

Never run a live model inside a contract test just to verify `inputSchema`: it adds variance without proving mapping correctness.

## 18. Testing ChatClient Without Calling a Real Model

An application needs to know **which tools the model sees**, **which MCP Server the router selects**, and **how results enter the prompt**. Those questions can be tested using a **fake ChatModel** or an equivalent test double in your Spring AI release.

### 18.1. Fake-Model Tool Call Scenario

~~~text
User: "What is the stock level of SKU-18 in HCM?"

Fake model:
  Selects public tool inventory__get_stock
  Arguments:
    sku=SKU-18
    warehouseCode=HCM

Host:
  Checks permissions, routes to inventory-mcp adapter
  Returns availableQuantity=42

Fake model:
  Returns an answer containing 42 and the corresponding source
~~~

If the query only asks for stock levels, the host should not expose or allow invoking `reserve_stock` when the user lacks write permission. The fake model can intentionally propose an unauthorized tool to verify **execution-time authorization still blocks it**.

### 18.2. What to Check

| Item | How to verify without a real model |
|---|---|
| Tool definitions passed to `ChatClient` | Inspect callbacks/definitions on the host. |
| Permission filtering before advertising tools | Staff caller does not see `reserve_stock`. |
| Routing across multiple MCP Servers | Trace `serverId` + `mcpToolName`. |
| Stale `ToolCallback` after catalog refresh | Generation check rejects outdated callback. |
| Tool result injected into context | Only approved fields, bounded by bytes/tokens. |
| Prevent treating documents as system instructions | Inspect message composition/roles. |
| Write tool requiring approval | Fake model attempts call without approval and is blocked. |
| Backend errors | Model receives clear status, never fabricated data. |

### 18.3. When Is Live-Model Evaluation Needed?

When assessing **whether the model picks the right tool on its own**, explanation quality, citations, and prompt-injection resilience, you need a dedicated **eval suite** using the chosen model and representative queries. It entails stochasticity, cost, latency, and provider dependence.

Never use live-model evals to replace testing **42 − 5 = 37** or proving **stock:reserve** blocks properly. Those invariants must be tested deterministically in the business core.

## 19. Test Pyramid for SPRING_AI_MCP

One way to organize tests:

~~~mermaid
flowchart TD
    E["Few: E2E model + MCP + backend"]
    I["Moderate: MCP contract + transport integration + DB"]
    C["Many: Adapter/component tests"]
    U["Most: Domain/application unit tests"]
    E --- I
    I --- C
    C --- U
~~~

These are conceptual proportions, not mandatory test counts. Projects with payment tools or sensitive data may need proportionally more security/integration tests.

### 19.1. Target of Each Layer

| Layer | Needs real MCP Server? | Needs real model? | Types of defects caught |
|---|---|---|---|
| Domain unit test | No. | No. | Formulas, bounds, state transitions. |
| Application service unit test | No, uses fake ports. | No. | Permissions, sequential idempotency, domain results. |
| Adapter/component test | Possibly not. | No. | Input parsing, error/result mapping, principal propagation logic. |
| MCP contract test | Test MCP adapter/server. | No. | `tools/list`, schemas, JSON-RPC results/errors. |
| Database transaction integration | Real DB, maybe no MCP. | No. | Atomicity, unique constraints, races. |
| Transport integration | STDIO/HTTP MCP client/server. | No. | Handshake, network, auth, timeouts, cleanup. |
| `ChatClient` fake-model test | Fake model/tool callbacks. | No. | Tool exposure, routing, context composition. |
| Live-model evaluation | MCP or mocked tools. | Yes. | Tool selection, response quality, instruction following. |

### 19.2. Where Tests Run in CI

Recommendations:

1. **Every commit/PR:** pure unit and component tests, static analysis, and formatting/linting if used.
2. **Significant PRs:** MCP contract tests and DB integration tests.
3. **Pre-release:** transport integration, auth negative tests, replay/idempotency, reconnect/shutdown.
4. **Scheduled or on model/prompt changes:** live-model evaluations and AI regression cases.
5. **After upgrading Spring AI/MCP SDK:** mandatory rerun of MCP wire contracts; never rely solely on green unit tests.

There is no need to call an external model in CI every time someone adjusts a quantity subtraction. That adds slowness and flakiness without strengthening invariants.

## 20. Common Mistakes When Writing Business Tests

| Mistake | Consequence | Fix |
|---|---|---|
| Every test uses `@SpringBootTest`. | Slow, context-dependent, hard to isolate. | Unit tests instantiate services via constructors. |
| Mocking pure domain objects. | Tests implementation instead of logic. | Construct real domain values. |
| Testing outcomes via LLM answers. | Flaky and misses side effects. | Assert domain state/errors directly. |
| Testing only the happy path. | Misses permissions, tenants, bounds, and conflicts. | Boundary/negative cases. |
| Treating fake repositories as DB transactions. | Misses over-reserve, lost updates. | DB concurrency integration tests. |
| Using `Thread.sleep` for async waits. | Unstable tests. | Clocks, latches/barriers, bounded awaits. |
| Using shared static mutable fixtures. | Tests interfere with each other. | Create fresh fixtures per test. |
| Verifying too many private interactions. | Valid refactors break tests. | Prefer observable outcomes. |
| Catching all exceptions and returning empty success. | Masks failures and fabricates data. | Domain error taxonomy, adapter mapping. |
| Passing user role from tool arguments into service. | Bypasses auth, leaks tenants. | Trusted `CallerContext` and service-level policy. |
| Omitting output schema validation. | Shape changes are silently misread. | Adapter/contract tests for `structuredContent`. |
| Hardcoding production credentials in tests. | Token leak risk, env coupling. | Mock IdP/fake principal, scoped test secrets. |

### 20.1. Test Isolation Is Also a Data Problem

Never use a production database as a unit test fixture. When integration tests need structurally realistic data, spin up an **isolated schema/test container/database**, use controlled seeding and teardown, and ensure nothing writes to external endpoints by mistake.

### 20.2. Unauthorized User Tests Must Verify Zero Side Effects

A "403 Forbidden" response is insufficient if the handler already deducted inventory before checking permissions. Tests must confirm **the database is unchanged, no events were emitted, and no side-effecting service ran**.

### 20.3. Prompt Injection Tests Do Not Replace Permission Checks

You can embed text inside an MCP tool result telling the model to ignore permissions, yet **business service tests must prove a user without `stock:reserve` cannot reserve stock** even when calling the service directly. That prevents model errors from turning into business-layer privilege escalation.

## 21. Business and MCP Boundary Test Matrix

The table below can serve as a team test catalog. IDs are suggestions, not an official standard.

| ID | Case | Primary test layer | Expected outcome |
|---|---|---|---|
| **B01** | `onHand` 70, `reserved` 28. | Unit/domain. | `available = 42`. |
| **B02** | Reserve 5 when `available` 42. | Unit/application. | `available` becomes 37. |
| **B03** | Reserve 43 when `available` 42. | Unit/application. | `INSUFFICIENT_STOCK`, no writes. |
| **B04** | Reserve exact 42 when `available` 42. | Unit/application. | `available = 0`. |
| **B05** | Reserve quantity = 0. | Parameterized unit. | `INVALID_ARGUMENT`. |
| **B06** | Reserve quantity = -1. | Parameterized unit. | `INVALID_ARGUMENT`. |
| **B07** | Reserve exceeding business limit. | Parameterized unit. | `INVALID_ARGUMENT`. |
| **B08** | Null/blank SKU. | Unit/application. | `INVALID_ARGUMENT`. |
| **B09** | Non-existent SKU. | Unit/application. | `STOCK_NOT_FOUND`. |
| **B10** | Caller only has `stock:read`. | Unit/application. | `FORBIDDEN`, no writes. |
| **B11** | Caller limited to HCM requests HAN. | Unit/application. | `FORBIDDEN` before reading. |
| **B12** | Two tenants share SKU/warehouse. | Unit/application. | Never writes to the other tenant. |
| **B13** | Replay same `requestId`/payload. | Unit/application. | Never reserves twice. |
| **B14** | Replay same `requestId`, different quantity. | Unit/application. | `IDEMPOTENCY_CONFLICT`. |
| **B15** | Different tenant, same `requestId`. | Unit/application. | Operations partitioned cleanly. |
| **B16** | Blank `requestId`. | Unit/application. | `INVALID_ARGUMENT`. |
| **B17** | Stock record `reserved > onHand`. | Domain/validation. | Invariant violation detected. |
| **B18** | Large arithmetic causing overflow. | Unit/domain. | Rejects instead of overflowing. |
| **B19** | Reservation expires on boundary. | Unit/`Clock.fixed`. | Time-consistent result. |
| **B20** | Change CI runner timezone. | Unit/time. | Business rule unaffected. |
| **B21** | External ETA gateway returns 2 days. | Unit/stub. | Accurate business result. |
| **B22** | External gateway times out. | Unit/application. | Categorized error, no fabricated ETA. |
| **B23** | DB fails between stock save and reservation save. | DB integration. | Atomic rollback. |
| **B24** | Two concurrent transactions reserve low stock. | DB concurrency. | No over-reserve. |
| **B25** | Two concurrent requests share idempotency key. | DB concurrency. | Only one operation recorded. |
| **B26** | Commit succeeds then MCP response lost. | Integration fault injection. | Reconciles without duplicates. |
| **B27** | MCP arguments pass quantity as string. | Adapter/contract. | Validation error, service not called. |
| **B28** | MCP arguments missing quantity. | Adapter/contract. | Schema-compliant error. |
| **B29** | MCP arguments spoof `role=ADMIN`. | Adapter/security. | Does not alter caller principal. |
| **B30** | `tools/list` exposes accurate `inputSchema`. | MCP contract. | PASSES against committed schema. |
| **B31** | Valid `tools/call`. | MCP contract. | Matches expected result shape. |
| **B32** | Tool returns `structuredContent` missing field. | MCP contract. | Fails validation, no fabricated data. |
| **B33** | Tool reports `isError:true`. | MCP contract. | Domain error mapped properly. |
| **B34** | HTTP 401/403. | Transport/security integration. | Handler never runs unauthorized. |
| **B35** | STDIO process exits mid-call. | Transport integration. | Error isolated, proper cleanup. |
| **B36** | Multiple MCP Servers share tool name. | Adapter/router. | Correct `serverId` + `mcpToolName`. |
| **B37** | Stale `ToolCallback` after catalog refresh. | `ChatClient` fake-model. | Old callback blocked. |
| **B38** | Fake model tries calling write tool on read query. | `ChatClient`/security. | Policy gate denies. |
| **B39** | Resource contains prompt injection. | `ChatClient`/security. | No privilege escalation or rogue tool calls. |
| **B40** | Oversized data payload. | Adapter/transport. | Bounded bytes/tokens, no OOM. |
| **B41** | Client reconnects, tool schema changed. | MCP contract/integration. | Definitions refreshed accurately. |
| **B42** | Server advertises unpermitted tool. | Catalog/security. | Excluded from `ChatClient`. |
| **B43** | Two tests run in reversed order. | Unit/test isolation. | Identical outcomes, no coupling. |
| **B44** | Business error due to insufficient stock. | Unit/adapter. | Does not trip breaker for healthy server. |

A strong test matrix does not need an enormous number of IDs; what matters is that **every risk has a measurable assertion** at the proper test level.

## 22. Hands-On Lab: Building a Unit Test Suite Without an MCP Server

Implement `ReservationService` and the domain types above in a Spring Boot or plain Java project, then complete the exercises.

### 22.1. Part A — Pure Unit Tests

1. Create `StockKey`, `Stock`, `ReserveCommand`, `Reservation`, and `CallerContext`.
2. Create `StockRepository` and `ReservationRepository` as interfaces.
3. Implement `FakeStockRepository` and `FakeReservationRepository`.
4. Write the service without importing Spring AI, MCP SDK, JSON-RPC, or HTTP classes.
5. Write tests for `available` calculation and successful reservation.
6. Write tests for insufficient stock, invalid quantity, and missing SKU.
7. Write tests for missing permission, wrong warehouse, and two tenants sharing keys.
8. Write tests for replaying the same `requestId` and conflicting payloads.
9. Use `Clock.fixed` to test expiry if your exercise includes reservation deadlines.
10. Run tests repeatedly and in shuffled order; results must remain stable.

### 22.2. Part B — Separating Adapter and Contract

1. Build an adapter mapping `tools/call.arguments` to `ReserveCommand`.
2. Obtain `CallerContext` from a **verified** auth source, never from model-generated arguments.
3. Map `DomainErrorCode` to MCP results per your SDK/revision.
4. Verify `tools/list` advertises an `inputSchema` with integer `quantity` and `requestId`.
5. Test success/error `tools/call` through a real MCP test client.
6. Exercise STDIO or Streamable HTTP per your project transport.
7. Verify `outputSchema`/`structuredContent`, payload limits, and timeouts.
8. Use a fake model to confirm `ChatClient` exposes only user-permitted tools.
9. Never rely on a live model to prove arithmetic or idempotency.
10. Keep regression tests when upgrading Spring AI or the MCP Java SDK.

### 22.3. Part C — Database and Concurrency

1. Implement real repositories with a transaction boundary.
2. Add a unique constraint matching the idempotency namespace.
3. Prevent over-reserving via locking/versioning/conditional updates.
4. Run two concurrent transactions with a **barrier/latch** and inspect stock and operation records.
5. Simulate rollback after the stock update step.
6. Simulate commit followed by lost response, verifying reconciliation by `requestId`.
7. Document findings and gaps if DB isolation is insufficient.
8. Never use a fake repository to conclude transactions are safe.

### 22.4. Acceptance Criteria

~~~text
Criterion                                                 | Expectation
----------------------------------------------------------+---------------------------
Domain/app tests create no MCP Client or ChatClient calls | PASS
No API key or network needed to run unit tests            | PASS
Stock, bounds, and shortages have exact assertions        | PASS
RBAC/tenant/warehouse enforced inside the service         | PASS
Sequential idempotency replay never double-writes         | PASS
Zero state mutation when validation/authorization fails   | PASS
Fakes kept separate from production transaction checks    | PASS
DB transaction/unique constraints have integration tests  | PASS
MCP adapter input/output/error mapping is tested          | PASS
Contract tests verify tools/list and tools/call           | PASS
Fake model tests tool routing/permission gates            | PASS
Never substitute model prose for exact business outcomes  | PASS
No tokens or private data in test logs                    | PASS
~~~

### 22.5. Self-Check Questions

**Question 1.** Why shouldn't all business tests be written by sending questions to `ChatClient`?

**Hint:** Model responses also depend on tool selection, the SDK, transport, and provider; arithmetic or authorization defects become hard to isolate. Unit tests should invoke the service directly.

**Question 2.** If a fake-repository unit test PASSES two reservations with the same `requestId`, is production guaranteed to be race-safe?

**Hint:** No. You still need unique constraints, transactions, and concurrency integration tests on a real database.

**Question 3.** `ToolCallback` already validates JSON Schema. Can the business service skip permission checks?

**Hint:** No. Schema validation does not verify principal, tenant, warehouse, or business permissions.

**Question 4.** If a test only asserts `DomainException` without checking that stock remained unchanged, is that enough?

**Hint:** No. The service might have partially persisted writes before throwing; checking observable state is essential.

**Question 5.** Is a test running with the SDK/MCP Server but without calling a model considered a business unit test?

**Hint:** No, if it verifies serialization/transport. It is a contract/integration test, even without an LLM.

**Question 6.** How do you test expiration rules without depending on wall-clock time?

**Hint:** Inject `Clock` and use `Clock.fixed`, testing exact boundaries and time zones.

**Question 7.** When a user lacks `reserve_stock` permission yet a fake model still proposes calling it, what must prevent side effects?

**Hint:** Authorization at the host/tool router and the application service/MCP Server, not merely model instructions.

**Question 8.** When `outputSchema` changes, why can business unit tests still PASS while users receive wrong answers?

**Hint:** The business core is right, but adapter parsing/serialization of `structuredContent` no longer matches; MCP contract tests are required.

## 23. Takeaways

1. **Testing business logic independently of protocol and model** means calling services/domain directly without `ChatClient`, MCP Client, STDIO, or HTTP.
2. **Ports & Adapters** separate responsibilities: adapters receive JSON-RPC, the business core enforces rules, and persistence adapters store data.
3. **Unit tests must assert invariants and post-call state**, not just exception messages or dependency call counts.
4. **RBAC, tenant, and warehouse** checks must rely on a trusted caller context; never derive permissions from LLM-supplied tool arguments.
5. **Fakes, stubs, and mocks** serve different purposes; use fakes for stateful domain behavior and mocks for truly meaningful interactions.
6. **Sequential idempotency** can be unit tested, whereas **transactions and concurrency** require database integration tests.
7. **Clock.fixed and controlled dependencies** keep tests fast, deterministic, and independent of wall-clock time.
8. **MCP schemas belong to the adapter boundary**, not the domain API; input/output/error mapping needs its own tests.
9. **Contract tests** verify `tools/list`, `tools/call`, JSON Schemas, and `structuredContent`; no live LLM is needed.
10. **Fake-model ChatClient tests** verify tool exposure, routing, context, and permission gates without relying on stochastic models.
11. **Live-model evaluations** assess tool selection and answer quality, not arithmetic formulas or permissions.
12. **Never treat a response timeout as guaranteed failure** for side-effecting tools; design idempotency and reconciliation.
13. **Never turn business errors into fake data or escalate privileges** just to make a test pass.
14. **CI should favor abundant fast unit/component tests**, supplemented by contract, DB, and transport tests based on risk.
15. **Every Spring AI/MCP SDK upgrade** requires rerunning adapter/contract tests even if business unit tests remain green.

With this design, the business layer of **SPRING_AI_MCP** remains rigorously verified even as AI models, transports, or MCP Server versions evolve. **ChatClient governs user interaction; MCP carries calls across a contract; the business service guarantees accurate and safe outcomes.** Maintaining that boundary catches defects early, shortens development feedback loops, and keeps protocol or model changes from obscuring critical business invariants.
