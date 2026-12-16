# Separating Business Calculations from I/O and External Resources

> **Chapter: Testability** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A business rule often becomes hard to test when it simultaneously performs calculations, reads a database, calls APIs, reads system time, generates random numbers, or writes files. Tests must then prepare many resources, depend on the environment, and struggle to pinpoint the cause when they fail. An effective design separates business decision logic from communication with the outside world. The calculation part receives explicit data and returns results that can be verified independently; the I/O part is responsible for fetching data, calling services, and persisting impacts. This lesson explains how to split responsibilities, use dependency injection and ports/adapters, test pure logic, test orchestration, and verify integration without creating unnecessary abstractions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why I/O and external resources make tests hard to reproduce, slow, and flaky.
2. Distinguish business logic, orchestration, and adapters that perform I/O.
3. Identify dependencies such as databases, networks, filesystems, clocks, randomness, environment variables, and message brokers.
4. Extract calculations and business decisions into functions/components that accept explicit inputs and return deterministic results.
5. Use dependency injection or ports/adapters to control dependencies in tests.
6. Write unit tests for pure logic and test orchestration with fakes/mocks at appropriate boundaries.
7. Add integration tests to verify real databases, APIs, filesystems, or brokers.
8. Avoid over-abstraction, mocking implementation details, and shifting I/O into another class while keeping hidden dependencies.
9. Evaluate the testability of a design through determinism, observability, isolation, and setup cost.

## 2. Why Does I/O Reduce Testability?

**I/O (Input/Output)** is the activity of exchanging data with a resource or system outside the current computation scope. Examples:

- Reading/writing a database.
- Calling an HTTP API or RPC.
- Reading/writing files and object storage.
- Sending emails, SMS, or push notifications.
- Sending/receiving messages from a queue or event broker.
- Reading environment variables and system configuration.
- Reading current time or random numbers from a global source.
- Accessing caches, processes, devices, or the operating system.

These activities can depend on:

- Network, DNS, firewall, TLS, and service availability.
- Credentials, access permissions, and secrets.
- Existing data in a database or file.
- Time, timezones, and schedules.
- System load, concurrency, timeouts, and retries.
- Dependency versions and environment configuration.

When business logic invokes these resources directly, tests often have to set up many preconditions before checking a small calculation. Failures can stem from logic, database, network, data, credentials, or environment; diagnosis becomes harder.

### 2.1. Example of Mixed Responsibilities

Suppose we need to calculate a shipping fee based on order total and region:

```python
import requests


def calculate_shipping_fee(order_id):
    response = requests.get(
        "https://shipping.example.test/orders/" + order_id
    )
    response.raise_for_status()
    order = response.json()

    if order["region"] == "LOCAL":
        return 0 if order["total"] >= 500_000 else 30_000
    return 50_000
```

The function above simultaneously:

- Calls an HTTP API.
- Converts the response into data.
- Reads fields from the payload.
- Decides the fee calculation rule.

To test the 500,000 VND threshold rule, a test must control the HTTP response or call a real API. A network error can fail the test even if the calculation is right. At the same time, if the test only mocks the response without checking the contract, data-mapping bugs can slip through.

### 2.2. Goal of Separation

Separate responsibilities so that:

- Business rules are verified via explicit inputs/outputs.
- I/O can be replaced with fakes/stubs when testing logic.
- Real adapters are tested separately via integration/contract tests.
- Failures have clear scope: logic, orchestration, or integration.
- Tests run faster and more reliably.
- Database/API changes rarely force changes to business-rule tests.

Separation does not mean eliminating all I/O or mocking everything. The goal is to place I/O at observable and controllable boundaries.

## 3. Distinguishing Business Logic, Orchestration, and Adapters

A useful division consists of three parts:

### 3.1. Business Logic

This part decides what must happen according to rules:

- Calculating order totals, taxes, fees, or discounts.
- Determining whether an account is eligible.
- Choosing the next workflow state.
- Checking limits, invariants, and validity conditions.
- Determining refund policies or order classification.

Logic should receive required data via parameters or input objects. Given the same inputs and rules, results should be deterministic, independent of network, database, or real clocks.

### 3.2. Orchestration

The orchestration layer calls components in the required sequence:

- Read an order from the repository.
- Invoke calculation logic.
- Request stock reservation.
- Persist state.
- Emit events or call the payment gateway.

Orchestration may have side effects, but should depend on clear interfaces/ports so dependencies can be swapped in tests.

### 3.3. Adapter

Adapters implement communication with concrete technologies:

- SQL repository.
- HTTP client.
- Filesystem storage.
- Message broker publisher.
- System clock.
- Random generator.
- Email provider.

Adapters are responsible for translating data between the application's model and external protocols/technologies.

### 3.4. Separation Diagram

```mermaid
flowchart LR
    A["HTTP / CLI / Job"] --> B["Application service"]
    B --> C["Business rules"]
    B --> D["Ports / Interfaces"]
    D --> E["Database adapter"]
    D --> F["HTTP/API adapter"]
    D --> G["Clock / File / Queue adapter"]
    E --> H[("Database")]
    F --> I["External service"]
    G --> J["System resources"]
```

Business rules do not need to know whether PostgreSQL, REST, or a fake repository is used. The application service connects rules with ports; adapters perform concrete communication.

## 4. Functional Core and Imperative Shell

A commonly used design pattern is **functional core, imperative shell**:

- **Functional core:** calculation/decision logic that takes data and returns results, minimizing side effects.
- **Imperative shell:** I/O orchestration that fetches data, invokes dependencies, and applies results.

This is a way of organizing responsibilities, not a requirement to use a functional programming language.

### 4.1. Example: Calculating Shipping Fees

Hypothetical rules:

- Standard delivery in `LOCAL` region is free when the post-discount total is 500,000 VND or higher.
- Below that threshold, the fee is 30,000 VND.
- `OTHER` region has a fee of 50,000 VND.

The core:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ShippingInput:
    region: str
    total_after_discount: int
    delivery_type: str


def calculate_shipping_fee(data: ShippingInput) -> int:
    if data.delivery_type != "STANDARD":
        raise ValueError("Unsupported delivery type")

    if data.region == "LOCAL":
        return 0 if data.total_after_discount >= 500_000 else 30_000

    return 50_000
```

This part does not read a database, call APIs, or read system time. Tests can directly check data equivalence classes and thresholds.

### 4.2. The Shell Reads Data and Orchestrates

```python
class CheckoutService:
    def __init__(self, order_repository):
        self.order_repository = order_repository

    def quote_shipping(self, order_id):
        order = self.order_repository.get(order_id)
        if order is None:
            raise LookupError("Order not found")

        data = ShippingInput(
            region=order.region,
            total_after_discount=order.total_after_discount,
            delivery_type=order.delivery_type,
        )
        fee = calculate_shipping_fee(data)

        self.order_repository.update_shipping_fee(order_id, fee)
        return fee
```

This service:

1. Fetches data through the repository.
2. Maps data into the business rule's input.
3. Calls the pure calculation.
4. Saves the result via the repository.

Testing the logic does not require setting up a repository. Testing the service needs a fake repository to verify orchestration and persistence requests. The real SQL adapter needs a separate integration test.

## 5. Writing Unit Tests for Pure Logic

Pure logic suits unit tests because:

- No network or database is needed.
- Inputs are declared directly.
- Outputs can be compared with expected results.
- Many cases can be tested quickly.
- Failures usually point directly to which rule is wrong.

### 5.1. Testing Equivalence Classes

```python
import pytest


@pytest.mark.parametrize(
    ("region", "total", "delivery_type", "expected"),
    [
        ("LOCAL", 499_999, "STANDARD", 30_000),
        ("LOCAL", 500_000, "STANDARD", 0),
        ("LOCAL", 500_001, "STANDARD", 0),
        ("OTHER", 100_000, "STANDARD", 50_000),
    ],
)
def test_shipping_fee_by_region_and_threshold(
    region, total, delivery_type, expected
):
    data = ShippingInput(
        region=region,
        total_after_discount=total,
        delivery_type=delivery_type,
    )

    assert calculate_shipping_fee(data) == expected
```

The test covers below, at, and above the threshold, plus another region. Expected results must come from approved policies; the numbers above are illustrative only.

### 5.2. Testing Invalid Data

```python
def test_shipping_fee_rejects_unsupported_delivery_type():
    data = ShippingInput(
        region="LOCAL",
        total_after_discount=600_000,
        delivery_type="EXPRESS",
    )

    with pytest.raises(ValueError, match="Unsupported"):
        calculate_shipping_fee(data)
```

If `EXPRESS` is a valid delivery type in the real product, do not use this expected result. Update the rule to match requirements instead of keeping illustrative examples.

### 5.3. Testing Invariants and Properties

Beyond concrete examples, properties can be checked:

- Fees are non-negative.
- Increasing post-discount total across the threshold does not increase the fee if policy mandates monotonicity.
- Identical inputs always yield identical outputs.
- Every valid region/delivery type yields a deterministic result.

Property-based testing can generate many inputs to check invariants. Write properties based on real rules; a wrong property can still pass thousands of cases without adding value.

## 6. Separating Clocks and System Time

Fetching current time directly inside logic makes results depend on the machine clock:

```python
from datetime import datetime, timezone


def is_coupon_valid(coupon):
    now = datetime.now(timezone.utc)
    return coupon.starts_at <= now < coupon.expires_at
```

Tests can flake around start/expiry timestamps and struggle to simulate dates in the past or future.

### 6.1. Passing Time In as Data

```python
def is_coupon_valid_at(coupon, now):
    return coupon.starts_at <= now < coupon.expires_at
```

Current time becomes an explicit input. Tests can check:

- Before the start time.
- Exactly at the start time.
- Within the valid window.
- Exactly at the expiration time.
- After the expiration time.

### 6.2. Using a Clock Abstraction in Orchestration

When an application service needs to fetch time, a clock can be injected:

```python
from datetime import datetime, timezone


class SystemClock:
    def now(self):
        return datetime.now(timezone.utc)


class CouponService:
    def __init__(self, coupon_repository, clock):
        self.coupon_repository = coupon_repository
        self.clock = clock

    def validate(self, coupon_id):
        coupon = self.coupon_repository.get(coupon_id)
        if coupon is None:
            return False
        return is_coupon_valid_at(coupon, self.clock.now())
```

In unit tests, use a fake clock with a fixed timestamp. Integration tests need to verify the clock adapter if there is specialized timezone or time-sync logic.

## 7. Separating Randomness and Nondeterministic Sources

Randomness may be needed for:

- Identifiers.
- Experiment assignment.
- Sampling.
- Backoff jitter.
- Generating test data.

If business logic calls global randomness, tests are hard to reproduce. Pass in a generator or externally generated value:

```python
def assign_bucket(random_value, bucket_count):
    if bucket_count <= 0:
        raise ValueError("bucket_count must be positive")
    if not 0 <= random_value < 1:
        raise ValueError("random_value must be in [0, 1)")
    return int(random_value * bucket_count)
```

The shell can pull a random number from an injected generator and pass it into the core. Core tests verify `0`, near `1`, and boundary values; adapter/generator tests verify special requirements if any.

Do not mock `random` everywhere when an explicit input can be passed. An explicit parameter is usually clearer and more stable than a global patch.

## 8. Separating Filesystem and File Operations

### 8.1. Do Not Mix File Reading with Business Decisions

Poor example:

```python
import json


def is_customer_eligible(file_path):
    with open(file_path, encoding="utf-8") as file:
        customer = json.load(file)
    return customer["age"] >= 18 and customer["status"] == "ACTIVE"
```

This function both reads a file and decides eligibility. Logic tests must create files, check encodings, and handle filesystem errors even when the goal is only to test the rule.

### 8.2. Separating Parser and Business Rule

```python
def parse_customer(payload):
    return {
        "age": int(payload["age"]),
        "status": str(payload["status"]),
    }


def is_customer_eligible(customer):
    return customer["age"] >= 18 and customer["status"] == "ACTIVE"
```

The adapter reads the file and parses contents; the business rule receives a normalized object. You can test separately:

- Parser: missing fields, wrong types, encoding, and format.
- Business rule: age, status, and boundary conditions.
- Adapter: reading the right path, permissions, and filesystem errors.

Separating the parser does not mean skipping format testing. Real data boundaries must still be tested to verify mapping accuracy.

## 9. Separating Network and External Services

Business logic should not instantiate HTTP clients or select production URLs on its own. Define a port representing the needed capability:

```python
class TaxCalculator:
    def calculate(self, region, taxable_amount):
        raise NotImplementedError


class CheckoutService:
    def __init__(self, tax_calculator):
        self.tax_calculator = tax_calculator

    def quote(self, region, subtotal):
        tax = self.tax_calculator.calculate(region, subtotal)
        return {
            "subtotal": subtotal,
            "tax": tax,
            "total": subtotal + tax,
        }
```

`TaxCalculator` is an application-level port. An HTTP adapter can call the real tax service; a fake or stub can provide deterministic values for unit tests.

### 9.1. Testing Logic and Orchestration

Testing quote logic:

```python
def test_quote_adds_tax_to_subtotal():
    calculator = FixedTaxCalculator()
    service = TaxQuoteService(calculator)
    result = service.quote("LOCAL", 100_000)

    assert result["total"] == result["subtotal"] + result["tax"]
    assert result == {
        "subtotal": 100_000,
        "tax": 8_000,
        "total": 108_000,
    }
```

In a real project, call `CheckoutService` with a fake `TaxCalculator` and check the output. This test verifies how the service combines results per contract.

### 9.2. Testing Adapters Separately

HTTP adapters need tests for:

- URL/path and method.
- Headers, authentication, and payload.
- Mapping responses into application models.
- HTTP errors, timeouts, and malformed responses.
- Retries/backoff per policy.
- TLS/certificates and endpoint configuration in appropriate environments.

Use a mock HTTP client to check mapping at the unit/component level; use a sandbox or contract/integration tests to verify real communication. Never treat an HTTP mock as proof that the provider works.

## 10. Dependency Injection and Ports/Adapters

**Dependency injection (DI)** is providing dependencies from outside rather than letting a component create and manage all concrete dependencies itself.

Example:

```python
class InvoiceService:
    def __init__(self, repository, clock, id_generator):
        self.repository = repository
        self.clock = clock
        self.id_generator = id_generator

    def create(self, customer_id, amount):
        invoice = {
            "id": self.id_generator.new_id(),
            "customer_id": customer_id,
            "amount": amount,
            "created_at": self.clock.now(),
        }
        self.repository.save(invoice)
        return invoice
```

Production composition can supply a real SQL repository, system clock, and ID generator. Tests can supply a fake repository, fixed clock, and deterministic ID generator.

### 10.1. Constructor Injection

Dependencies passed via constructor:

- Easy to see what the component needs.
- Easy to build test fixtures.
- No global patching needed.
- Missing dependencies can be caught right at instantiation.

This is usually the clearest option when dependencies are required.

### 10.2. Function Parameter Injection

For small functions, required data or functions can be passed directly:

```python
def create_expiry(now, lifetime):
    return now + lifetime
```

No need to create an interface/class just to pass a single value if a simple parameter suffices.

### 10.3. Ports and Adapters

In ports/adapters architecture:

- Ports describe capabilities the application needs.
- Adapters implement ports using concrete technologies.
- The core depends on abstractions/contracts, not database or HTTP library details.

Example:

```mermaid
flowchart TB
    A["Application / domain core"] --> B["OrderRepository port"]
    A --> C["PaymentGateway port"]
    A --> D["Clock port"]
    B --> E["SQL adapter"]
    C --> F["HTTP payment adapter"]
    D --> G["System clock adapter"]
    B -. test .-> H["Fake repository"]
    C -. test .-> I["Stub / mock gateway"]
    D -. test .-> J["Fixed clock"]
```

The goal is creating replaceable boundaries. No need to build a complex dependency injection framework for a small application.

## 11. Testing Orchestration with Fakes and Mocks

Once logic is separated, the application service still needs testing because it orchestrates the steps.

### 11.1. Fake Repositories

A fake repository can hold data in memory to test:

- The service reads the right entity.
- The service invokes business rules with appropriate data.
- Results are sent to the repository to be saved.
- Entity-not-found cases are handled properly.

Limitation: fakes do not prove real database SQL, transactions, constraints, or concurrency.

### 11.2. Mocking Collaborators When Interaction Is Contract

Mocks are appropriate when verifying:

- The payment gateway receives the exact amount/currency.
- The email service is not called if validation fails.
- The publisher receives events with the right identifiers.
- The repository is asked to save results per contract.

Do not mock every method just to test call structure. Prefer state verification when outcomes sufficiently prove behavior.

### 11.3. Service Example with Fake Dependencies

```python
class FakeOrderRepository:
    def __init__(self, orders=None):
        self.orders = dict(orders or {})
        self.updated_fees = {}

    def get(self, order_id):
        return self.orders.get(order_id)

    def update_shipping_fee(self, order_id, fee):
        self.updated_fees[order_id] = fee


class FixedTaxCalculator:
    def calculate(self, region, taxable_amount):
        return 8_000


class TaxQuoteService:
    def __init__(self, tax_calculator):
        self.tax_calculator = tax_calculator

    def quote(self, region, subtotal):
        tax = self.tax_calculator.calculate(region, subtotal)
        return {
            "subtotal": subtotal,
            "tax": tax,
            "total": subtotal + tax,
        }


def test_checkout_service_persists_calculated_fee():
    order = {
        "region": "LOCAL",
        "total_after_discount": 500_000,
        "delivery_type": "STANDARD",
    }
    repository = FakeOrderRepository({"ORD-200": order})
    service = CheckoutService(repository)

    fee = service.quote_shipping("ORD-200")

    assert fee == 0
    assert repository.updated_fees["ORD-200"] == 0
```

This illustrative example assumes `CheckoutService` only needs a repository for this operation. In real code, do not pass unused dependencies; constructor signatures should accurately reflect responsibilities.

## 12. Integration Tests Remain Necessary

Separating logic from I/O makes unit testing easier, but does not eliminate the need to test real adapters and integrations.

### 12.1. Risks Unit Tests Do Not Prove

- Wrong SQL queries or ORM mappings.
- Missing migrations or incompatible schemas.
- Transactions failing to roll back/commit as expected.
- Wrong HTTP serialization or authentication.
- Misconfigured TLS, DNS, network, and timeouts.
- Broker failing to receive messages or consumer failing to process them.
- Filesystem permissions or encodings differing across environments.

### 12.2. Distributing Evidence

| Test Type | What Runs Real | What Can Be Substituted | Objective |
| --- | --- | --- | --- |
| Unit | Business logic | No I/O needed | Rules and boundaries |
| Component | Application service | Fake/mock ports | Orchestration and interactions |
| Adapter integration | Adapter + test dependency | Out-of-scope external infrastructure | Mapping, queries, protocols, and config |
| System integration | Multiple services | Sandboxes for external providers | Contracts and integration flows |
| System/acceptance | Representative application flows | Simulators only where control is needed | End-to-end behavior |

Place tests at the lowest level capable of reliably proving the claim, while adding integration tests for risks at boundaries.

## 13. Design Signs of Low Testability

A component may be hard to test if:

- Business functions open database connections or HTTP clients themselves.
- Constructors create many concrete dependencies internally.
- Functions read global clocks or randomness in many places.
- Logic depends on environment variables without explicit configuration.
- One function parses, validates, calculates, writes files, and emits events.
- Side effects lack boundaries or observation points.
- Tests must boot the entire system just to test one small rule.
- Tests must patch multiple modules or singletons to control inputs.
- Data/state that caused a failure cannot be reproduced.

### 13.1. Testability Review Questions

- Can the logic be called with in-memory data without a network?
- Do identical inputs yield identical results?
- Can clocks, randomness, and ID generators be controlled?
- Are dependencies visible via constructors/parameters?
- Can adapters be swapped for fakes in component tests?
- Can side effects be observed and verified at a clear boundary?
- Do integration tests exist for real adapters?

## 14. Avoiding Over-Abstraction

Separating responsibilities does not mean creating an interface for every class or a wrapper for every calculation.

### 14.1. When Abstraction Helps

- The dependency is an external resource or varies by environment.
- Fakes/stubs are needed to control behavior in tests.
- Multiple valid implementations exist.
- The boundary needs contract testing.
- Substitution isolates side effects and improves diagnosability.

### 14.2. When Abstraction Is Unnecessary

- A pure function takes inputs and returns a simple output.
- A value can be passed directly as a parameter.
- A wrapper adds no contract or substitutability.
- An interface has only one implementation and creates no meaningful boundary.
- Tests mock an internal class solely to check how it calls another internal class.

Prefer small, understandable designs. Add ports/interfaces only when they create boundaries that genuinely help architecture, dependency substitution, or testing.

## 15. Combined Example: Invoice Creation

Illustrative requirements:

- Invoices have unique codes.
- Creation dates use UTC time.
- Amounts must be greater than 0.
- Invoices are saved before returning results.

### 15.1. Separating Business Rules

```python
def validate_invoice_amount(amount):
    if amount <= 0:
        raise ValueError("Invoice amount must be positive")


def build_invoice(invoice_id, customer_id, amount, created_at):
    validate_invoice_amount(amount)
    return {
        "id": invoice_id,
        "customer_id": customer_id,
        "amount": amount,
        "created_at": created_at,
        "status": "DRAFT",
    }
```

### 15.2. Orchestrating Dependencies

```python
class InvoiceApplicationService:
    def __init__(self, repository, clock, id_generator):
        self.repository = repository
        self.clock = clock
        self.id_generator = id_generator

    def create(self, customer_id, amount):
        invoice = build_invoice(
            invoice_id=self.id_generator.new_id(),
            customer_id=customer_id,
            amount=amount,
            created_at=self.clock.now(),
        )
        self.repository.save(invoice)
        return invoice
```

### 15.3. Testing Logic

```python
def test_build_invoice_creates_draft_with_expected_values():
    created_at = "2026-12-01T10:00:00Z"

    invoice = build_invoice(
        invoice_id="INV-001",
        customer_id="CUS-001",
        amount=250_000,
        created_at=created_at,
    )

    assert invoice == {
        "id": "INV-001",
        "customer_id": "CUS-001",
        "amount": 250_000,
        "created_at": created_at,
        "status": "DRAFT",
    }
```

### 15.4. Testing Orchestration

Fake repository, fixed clock, and deterministic ID generator can verify:

- The service fetches the ID from the generator.
- The service fetches time from the clock.
- The service saves the invoice exactly once per contract.
- The returned result matches the created invoice.

### 15.5. Integration Testing

With a real SQL repository, verify:

- Field mappings and data types.
- Constraints/unique IDs.
- Transaction commits.
- Read-back queries.
- Corresponding migrations.

Thus, each test level has its own objective; there is no need to boot a real database for every calculation check.

## 16. Process for Improving a Hard-to-Test Component

1. **Identify behavior:** write down business rules and required side effects clearly.
2. **List I/O:** databases, networks, files, clocks, randomness, queues, environment, and providers.
3. **Find pure logic:** identify calculations/decisions that can take explicit inputs and return outputs.
4. **Separate boundaries:** move I/O to adapters or an application shell.
5. **Make dependencies explicit:** pass via constructors, parameters, or appropriate ports.
6. **Write unit tests:** test logic, boundaries, negative cases, and invariants.
7. **Write component tests:** use fakes/mocks to verify orchestration and meaningful interactions.
8. **Write integration tests:** verify real adapters, protocols, persistence, and transactions.
9. **Evaluate complexity:** remove abstractions that add no value; keep useful boundaries.
10. **Monitor:** check whether tests are fast, stable, diagnosable, and maintainable.

## 17. Common Mistakes

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Business function queries database directly | Unit tests need a database or complex patching | Pass data via input/repository ports |
| Reading real clock inside logic | Tests depend on execution time and timezone | Pass timestamp or inject clock |
| Calling global randomness | Failures hard to reproduce | Inject generator/seed or pass values |
| Function parses, calculates, and writes files | Multiple failure types mixed together | Separate parser, core rules, and adapter |
| Mocking every dependency | Stops verifying needed integration | Choose fakes/mocks by goal, add integration tests |
| Missing integration tests | Adapters fail while unit tests pass | Verify real DB/API/broker at boundaries |
| Creating an interface for every function | Unnecessary complexity | Abstract only at meaningful boundaries |
| Moving I/O into a wrapper while keeping global dependencies | Tests remain hard to isolate | Make dependencies explicit and control lifecycles |
| Tests only check repository calls | Do not know if final data/rules are right | Assert appropriate state/post-conditions |
| Using fakes instead of databases and claiming transactions work | Evidence overreaches scope | Integration tests with real database/transactions |

## 18. Applied Exercises and Reference Answers

### Exercise 1 — Identifying I/O

A payment-deadline calculation function reads an invoice from the DB, fetches current time, computes days remaining, and sends a reminder email.

**Question:** What responsibilities exist? How should they be separated?

**Suggested answer:** Extract a repository to read invoices, a clock to supply timestamps, a pure function to compute deadlines/remaining days, an application service to decide whether to send a reminder, and a notification adapter to send emails. Logic tests verify time boundaries; component tests verify orchestration; integration tests verify DB/provider when needed.

### Exercise 2 — Separating Fee Calculation Logic

A service calls a shipping API to fetch orders, then calculates fees by region and total.

**Question:** Which part is core, and which part is adapter/orchestration?

**Suggested answer:** The API client is an adapter; the service reading data and converting it into inputs is orchestration; the fee rules are core functions. Core tests use direct inputs; adapter tests verify HTTP mapping; service tests use fake repositories/clients.

### Exercise 3 — Clock

A coupon-expiration test at midnight produces different results depending on which CI machine runs it.

**Question:** What is a durable fix?

**Suggested answer:** Use UTC and pass the timestamp into the check function, or inject a clock. Write tests before/at/after expiration according to boundary rules. Never use `sleep` to wait until the real timestamp.

### Exercise 4 — Database

Unit tests for summing totals must start a database and seed 100 records.

**Question:** What is wrong with the design?

**Suggested answer:** Summation logic unnecessarily depends on persistence data. Read data via a repository at the application layer and pass line items into a pure function. Keep separate integration tests to verify queries and mappings.

### Exercise 5 — Dependency Injection

A class instantiates an HTTP client and reads a URL from environment variables inside its constructor.

**Question:** Why is it hard to test? How can it be changed?

**Suggested answer:** The class is coupled to concrete networking/config and hard to swap dependencies. Create the HTTP adapter at the composition root, pass the port/client through the constructor; test logic with fakes and the adapter separately with HTTP tests/sandboxes.

### Exercise 6 — Over-Abstraction

A function adding two numbers is wrapped behind four interfaces solely for mocking.

**Question:** Should that structure be kept?

**Suggested answer:** No, if there is no real boundary or need for substitution. Keep pure functions simple and test them directly. Abstractions should only appear when there are dependencies or contracts worth managing.

### Exercise 7 — Side Effects

A unit test uses a mock repository and verifies `save` was called, yet no test reads data back from the database.

**Question:** What evidence is missing?

**Suggested answer:** SQL adapter mapping, constraints, transactions, and queries are not yet proven to work. Add integration tests with an appropriate database; do not convert the entire unit suite to use a real DB.

### Exercise 8 — Splitting Test Levels

An invoice-creation feature needs a unique code, UTC timestamp, DB persistence, and event emission.

**Question:** How should testing be distributed?

**Suggested answer:**

- Unit: validate amount and build invoice from ID/time inputs.
- Component: orchestration using fake repository, fixed clock, and ID generator; verify publish requests.
- Integration: SQL repository, transactions, and outbox.
- System integration: broker/consumer receives events per contract.
- Acceptance: user creates and views invoices in the workflow.

## 19. Testability Assessment Checklist

### Business Logic

- [ ] Rules can be invoked with explicit inputs.
- [ ] Identical inputs/rules yield deterministic results.
- [ ] Does not access databases, networks, or filesystems directly.
- [ ] Does not implicitly read clocks/randomness/global state.
- [ ] Boundaries, negative cases, and invariants can be tested directly.

### I/O Boundaries

- [ ] Dependencies are visible via parameters, constructors, or ports.
- [ ] Adapters handle protocols and mappings.
- [ ] Side effects have clear observation points.
- [ ] Dependencies can be replaced by fakes/stubs in component tests.
- [ ] Real adapters have appropriate integration/contract tests.

### Test Quality

- [ ] Unit tests focus on business rules.
- [ ] Component tests verify orchestration and meaningful interactions.
- [ ] Integration tests verify persistence/protocols/transactions.
- [ ] Test data and clocks are controllable and reproducible.
- [ ] Failures can be classified by logic, orchestration, adapter, or environment.

### Design Simplicity

- [ ] No interfaces/wrappers created solely for mocking without clear benefit.
- [ ] No mocking of internal details outside the contract.
- [ ] No business logic placed inside adapters.
- [ ] Fake tests are not interpreted as proof of real integration.

---

## Key Takeaways

Separating business calculations from I/O makes rules deterministic, observable, and easy to test. Business logic should receive explicit data and return results; application services orchestrate; adapters handle databases, networks, files, queues, clocks, and concrete resources. Dependency injection and ports/adapters create boundaries to replace dependencies with fakes or stubs in tests. Unit tests verify logic and boundaries; component tests verify orchestration; integration tests verify real adapters and resources. Do not mock everything or create unnecessary abstractions: keep designs small, make dependencies explicit, and place evidence at the right level. **A testable design allows rules to be verified without spinning up the entire outside world, while still maintaining dedicated tests for real I/O boundaries.**
