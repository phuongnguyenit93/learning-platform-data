# Test Doubles, Mocks, Stubs, and the Limits of Simulated Environments

An e-commerce application has an **order placement** feature: reading prices from a catalog, checking inventory, recording transactions in a database, calling a payment gateway, and sending confirmation emails. When testing the order placement function, should we send real emails, charge real money, or connect to the production database on every test run? **No.** We need to control dependencies to exercise different scenarios without causing unwanted side effects.

A common approach is using a **test double**: an object, function, or service that replaces a real dependency within the scope of a test. It can supply predetermined data, store state in memory, record calls, or verify interactions. Yet if tests only talk to fakes built by the development team itself, they can **pass every test while still breaking when connected to real systems**.

That is the central balance of **"Test Doubles, Mocks, Stubs, and the Limits of Simulated Environments"** in the **Testing and Debugging** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**: using test doubles to control input variables and isolate faults, while clearly understanding **what they simulate, what they omit, and what complementary verification is required**.

**After this lesson, you will be able to:**

- Distinguish **dummy, stub, fake, spy, and mock** and explain why naming varies across frameworks.
- Choose between **state-based testing** and **interaction-based testing** according to behavioral contracts.
- Design **seams**, dependency injection, and interfaces to swap dependencies without losing business semantics.
- Write repeatable tests with controlled clocks, random sources, filesystems, APIs, databases, and queues.
- Spot **over-mocking**, tests asserting implementation details, over-stubbed calls, and bugs hidden by simulated environments.
- Explain why fake DBs, network simulators, or HTTP mocks do not guarantee transactions, latency, retries, security, or external system contracts.
- Combine unit tests, integration/contract tests, end-to-end tests, and fault injection to raise confidence without over-relying on any single layer.

**Note:** Code snippets are educational examples with explicit assumptions. Some Python samples can run standalone, but they do not constitute a production payment system. The name "mock" in libraries often refers to a flexible object acting as both stub and spy; distinguish **role in a test** from **class/API name**.

## 1. Why replace dependencies when testing?

A pure function:

```python
def add_tax(subtotal_minor: int, tax_rate_bps: int) -> int:
    return subtotal_minor + subtotal_minor * tax_rate_bps // 10_000


assert add_tax(10_000, 800) == 10_800
```

takes numbers and returns a number, making it easy to test: know the input, compute expected output, and compare. Real-world software, however, usually has **side effects**:

```python
def checkout(order, payment_gateway, database, email_sender):
    # ... read state, invoke payment, persist data, send notifications ...
    ...
```

If every test had to call a live payment gateway, tests could:

- Incur fees or mutate unintended external data.
- Depend on the Internet, API rate limits, secret keys, and third-party availability.
- Run slowly, flake, or fail whenever external services disconnect.
- Struggle to produce scenarios like "payment succeeded on server, but response was lost."
- Be hard to run concurrently and repeat deterministically on developer laptops or CI.

**Test doubles** provide a way to swap a dependency at a substitution point, letting you control inputs and observe how code under test reacts.

### System Under Test

Call the **SUT (System Under Test)** the unit or system being verified. At the unit level, the SUT may be a function/class; at the integration level, the SUT may be an API plus a real DB inside a test container; at the end-to-end level, the SUT may be the entire deployed application.

```mermaid
flowchart LR
    T["Test"] --> S["SUT: OrderService"]
    S --> P["PaymentGateway dependency"]
    S --> D["Repository dependency"]
    S --> E["EmailSender dependency"]
    P -. "Can swap with double" .-> DP["Stub/spy/mock/fake"]
    D -. "Can swap with double" .-> DD["Fake repository"]
    E -. "Can swap with double" .-> DE["Recording sender"]
```

What matters is not **replacing as much as possible**, but **knowing which boundary a test checks and which dependencies remain real** so the test carries genuine value.

## 2. Test double is the umbrella term

In film, a stunt double steps in for a lead actor during specific scenes. In testing, a **test double** steps in for a real collaborator to establish a state or observe behavior.

Classic terminology typically includes:

| Kind | Primary role | Question the test can answer |
| --- | --- | --- |
| **Dummy** | Passed solely to satisfy parameter lists; unused on the tested path | "Does this path avoid touching that collaborator?" |
| **Stub** | Returns canned data/results when called | "How does the SUT behave when the dependency returns X?" |
| **Fake** | Working but simplified implementation, e.g. an in-memory repository | "Does the SUT interact and update state per the fake model?" |
| **Spy** | Records calls and arguments for later inspection | "Which messages did the SUT send?" |
| **Mock** | Configured with interaction expectations and verifies them | "Did the SUT follow the expected interaction protocol?" |

This is a **role-based taxonomy** for discussion. Many libraries call every substitute a `mock`, and a single object can simultaneously **stub results + record calls + verify expectations**.

### An important misconception

Using `unittest.mock.Mock` does not automatically make a test a *mockist test* in the theoretical sense. If you only configure `return_value` and assert the SUT's return value, the object is **acting as a stub**. If you assert `assert_called_once_with`, you are **checking interaction like a spy/mock**.

### Not all fake data is a test double

A string `"user-42"` placed in a test is **test data**. An object `FakeUserRepository` replacing a real repository is a **test double**. A staging copy of production holding anonymized data is a **test environment**, not a mock by itself.

## 3. Dummy: an unused parameter in a scenario

Suppose a function accepts a `logger` parameter, but the tested path returns before logging:

```python
def validate_quantity(quantity: int, logger) -> bool:
    if quantity <= 0:
        return False
    logger.info("valid quantity")
    return True


class FailIfUsed:
    def info(self, message):
        raise AssertionError("Logger must not be used on this branch")


assert validate_quantity(0, FailIfUsed()) is False
```

`FailIfUsed` acts as a **guarding dummy** in this scenario: it is passed in and expected never to be used. If the SUT changes and touches the logger, the test raises an error.

### When to use

- An API requires a parameter irrelevant to the path under test.
- You want to avoid spinning up real infrastructure for an independent branch of logic.
- You want to prove an invalid-input branch **creates no unintended side effects**.

### When not to use

If real code must call the dependency on that path, passing a dummy makes the test fail from broken setup rather than business rules. Whenever a dependency is invoked, use an appropriate **stub, fake, spy, or mock**.

### Avoid dangerous dummies

A "dummy" that silently returns plausible default values if called can hide bugs. When the goal is proving a dependency is never touched, a **raise-on-use** object or strict mock is much clearer.

## 4. Stub: controlling return values

A **stub** supplies fixed or scenario-specific answers to drive branches under test.

Example of a currency rate provider:

```python
from decimal import Decimal


class FixedRateProvider:
    def get_rate(self, base: str, quote: str) -> Decimal:
        if (base, quote) != ("USD", "VND"):
            raise ValueError("Unsupported currency pair in this stub")
        return Decimal("25000")


def convert(amount: Decimal, base: str, quote: str, rates) -> Decimal:
    if amount < 0:
        raise ValueError("Amount must be nonnegative")
    return amount * rates.get_rate(base, quote)


assert convert(Decimal("2"), "USD", "VND", FixedRateProvider()) == Decimal("50000")
```

This test proves **the conversion formula and handling of rate=25,000** inside the SUT. It **does not prove** whether the live rate service returns `Decimal`, supports that pair, or avoids timeouts/schema changes.

### Stubbing multiple scenarios

```python
class RateUnavailable:
    def get_rate(self, base, quote):
        raise ConnectionError("rate provider unavailable")


def convert_or_fallback(amount, base, quote, rates):
    try:
        return convert(amount, base, quote, rates)
    except ConnectionError:
        return None


assert convert_or_fallback(Decimal("2"), "USD", "VND",
                           RateUnavailable()) is None
```

This test deliberately exercises the **dependency-failure branch** to check whether the SUT returns the contract-specified fallback state.

### Limitations of stubs

- May return overly **clean data**, lacking nulls, unexpected fields, or numeric extremes.
- Often respond instantaneously, masking timeouts and race conditions.
- May skip auth checks, quotas, retries, and pagination.
- May be configured based on **wrong assumptions** about the real API.

To keep stubs useful, derive scenarios from **verified contracts** and pair them with integration/contract tests against drift.

## 5. Fake: a simplified working implementation

A **fake** is a working implementation suitable for tests that omits production characteristics. For instance, an in-memory repository:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    id: str
    owner_id: str
    text: str


class InMemoryNoteRepository:
    def __init__(self):
        self._notes: dict[str, Note] = {}

    def save(self, note: Note) -> None:
        self._notes[note.id] = note

    def find(self, note_id: str) -> Note | None:
        return self._notes.get(note_id)


def create_note(repo, note_id: str, owner_id: str, text: str) -> Note:
    if not text.strip():
        raise ValueError("Text must not be blank")
    note = Note(note_id, owner_id, text)
    repo.save(note)
    return note


repo = InMemoryNoteRepository()
created = create_note(repo, "n-1", "u-42", "Learning about test doubles")
assert repo.find("n-1") == created
```

### How does a fake differ from a stub?

`FixedRateProvider` in the prior section returned a canned value per call. `InMemoryNoteRepository` here **stores and reads back state** via a simplified implementation. Fakes support multi-step operations and longer workflows.

### Serious limitations of fake repositories

This in-memory repository **does not** accurately simulate:

- SQL transactions and rollbacks.
- Isolation levels, locks, and races across concurrent transactions.
- Unique constraints, foreign keys, collations, and indexes.
- Crash/restart recovery and durability.
- Network partitions or replication lag.
- Database permissions or row-level security.
- Real SQL query execution and pagination behavior.

Two concurrent requests modifying `_notes` behave differently from a production database. Passing a test with a fake **does not prove** write correctness under real concurrency.

### A fake can be in-memory storage, yet the name does not decide semantics

A real SQLite database running in memory is not identical to a fake MySQL/PostgreSQL database. It is a **different database implementation** with its own SQL, isolation, and type semantics. Depending on goals, it helps partial verification, yet cannot replace integration tests against the production DB engine.

## 6. Spy: recording what was called

A **spy** is a collaborator or wrapper capable of **recording interactions** so the test can inspect them after running the SUT. It may avoid performing real side effects.

Example of a notification gateway:

```python
class RecordingNotifier:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


def notify_confirmation(recipient: str, booking_id: str, notifier) -> None:
    if not booking_id:
        raise ValueError("booking_id cannot be empty")
    notifier.send(recipient, f"Booking {booking_id} has been confirmed")


notifier = RecordingNotifier()
notify_confirmation("u-42", "A-7", notifier)
assert notifier.sent == [
    ("u-42", "Booking A-7 has been confirmed")
]
```

This test verifies that **the SUT requests sending a notification with the expected recipient and message**, without proving a real email/SMS provider delivers it to the user's device.

### Spies do not automatically block side effects

A spy can **wrap a real implementation**, recording calls before forwarding them. Wrapping a real email sender in a test could still send real emails. Therefore, the name "spy" alone **is not enough** to ensure safety; check whether it invokes the underlying method.

### When is verifying calls justified?

- Emitting a domain event with the right payload once qualifying state is reached.
- Recording an audit event per contract.
- Calling a payment gateway **at most once per payment intent** in a scenario.
- Skipping a dependency call completely when inputs are invalid.

Avoid asserting every private helper call when refactoring code organization does not alter external contracts.

## 7. Mock: setting expectations on interactions

In classic terminology, a **mock object** is programmed with **expectations** about calls and verifies that the SUT adhered to an expected interaction protocol.

Example using Python's `unittest.mock`:

```python
from unittest.mock import Mock


def cancel_booking(booking_id: str, repo, audit):
    if not booking_id:
        raise ValueError("booking_id required")
    repo.cancel(booking_id)
    audit.record("booking.cancel_requested", booking_id)


repo = Mock()
audit = Mock()

cancel_booking("A-7", repo, audit)

repo.cancel.assert_called_once_with("A-7")
audit.record.assert_called_once_with("booking.cancel_requested", "A-7")
```

Here `repo` and `audit` come from a library class named `Mock`, and the test checks **call counts and arguments**. We still do not know whether a real repository handles transactions properly or whether the audit pipeline persists durably.

### Role of expectations

Expectations can verify:

- Which method was called.
- How many times it was called.
- Which arguments or payload structure were passed.
- Call order, when ordering is **part of the contract**.
- That a method was **not called** upon rejection.

Example:

```python
gateway = Mock()
gateway.charge.return_value = {"status": "approved", "id": "P-1"}

result = gateway.charge("O-1", 10_000)

assert result["status"] == "approved"
gateway.charge.assert_called_once_with("O-1", 10_000)
```

This object **both stubs a response and verifies calls like a spy/mock**. Do not obsess over rigid boxes: accurate naming follows what the test **supplies and verifies**.

### Mocks can be overly permissive

In Python, `Mock()` creates child mocks dynamically when accessing undeclared attributes:

```python
service = Mock()
service.nonexistent_method("x")  # Might not fail immediately.
```

If a real method is renamed or misspelled, an unconstrained mock can keep tests green. Use **`spec`/`spec_set`/`autospec`** where appropriate to catch interface drift, though they still cannot substitute for integration tests against the real implementation.

## 8. Choosing test doubles by the question under test

There is no rule saying "unit tests must mock everything." Start from **the behavior you need to prove**.

| Goal | Usually suitable choice | What remains unknown |
| --- | --- | --- |
| Test branch when API returns 404 | Stub returning 404 per contract | Does the real API return the same schema/status? |
| Test creating then reading an object in memory | Fake repository | Real SQL constraints and transactions? |
| Test no email sent on invalid input | Spy / strict dummy | Could real environment send emails via another path? |
| Test sending one payment request | Mock / spy at gateway boundary | Does the gateway commit once? |
| Test pure price/tax math | No double needed | Only test data, rounding, and boundaries |
| Test DB migration | Real DB engine in test env | Production data scale and config still differ |
| Test partner JSON contract | Contract test with provider / verified schema | Live SLA and network still differ |
| Test checkout UI end-to-end | E2E on production-like stack | Rare error combinations still uncovered |

### Practical guidelines

1. If a dependency is **cheap, pure, and deterministic**, use the real implementation when reasonable.
2. If a dependency has **side effects or instability**, use a double for fast, safe tests.
3. If a dependency's behavior carries **major technical risk**, include tests against near-real implementations at another layer.
4. If both test and SUT rely on the exact same wrong assumption, a green test proves nothing about that assumption.

### A trap in naming

An "API stub" is sometimes a real HTTP server returning canned responses. It acts as a **stub at the HTTP layer** while serving as a **fake service** at the system level. Labels matter less than stating explicitly:

> "In this test, the mock server supports endpoint X and returns JSON Y, but does not simulate rate limits, asymmetric network faults, or real provider business logic."

## 9. Testing outputs/state or testing interactions?

Two common styles:

- **State-based testing:** feed inputs into the SUT and assert meaningful external **results, state, or outputs**.
- **Interaction-based testing:** verify **how the SUT collaborated with dependencies**.

### Same business goal, two styles

Suppose we must ensure "creating an order records the right total."

**Checking output/state:**

```python
def calculate_order_total(items):
    return sum(price_minor * quantity for price_minor, quantity in items)


assert calculate_order_total([(2500, 2), (1000, 3)]) == 8000
```

**Checking interaction:**

```python
from unittest.mock import Mock


def persist_order(repo, order_id, amount_minor):
    repo.save(order_id, amount_minor)


repo = Mock()
persist_order(repo, "O-7", 8000)
repo.save.assert_called_once_with("O-7", 8000)
```

The pricing test proves a **business result**. The repository test verifies that code **requested saving** that amount. It does not prove data actually persisted if the real DB fails.

### Avoid locking down implementation details twice

If a test forces the SUT to call `repo.find()` then `repo.save()` in exact order, and a better implementation switches to an atomic `repo.update_if_version()`, the test fails even though the contract holds and concurrency safety improved.

**Do not assert call order unless order is part of the contract.** Some orderings truly matter, such as:

- Never charge before verifying order/intent validity.
- Never send completion notifications before the transaction commits.
- Never consume a token before validating it.

When ordering matters, document **why it matters and the observation boundary**, rather than copying the method call structure of the current code.

## 10. Arrange–Act–Assert and test design

A readable test separates:

1. **Arrange:** build inputs, configure fakes/stubs/clocks, define expectations.
2. **Act:** invoke the target SUT behavior.
3. **Assert:** verify outcomes, state, and meaningful interactions.

```python
def reserve_seat(seat_id: str, inventory, notifier) -> bool:
    if not inventory.try_reserve(seat_id):
        return False
    notifier.send("seat.reserved", seat_id)
    return True


class SeatStub:
    def __init__(self, available: bool):
        self.available = available

    def try_reserve(self, seat_id: str) -> bool:
        return self.available


class EventSpy:
    def __init__(self):
        self.events = []

    def send(self, name: str, payload: str) -> None:
        self.events.append((name, payload))


# Arrange
inventory = SeatStub(False)
notifier = EventSpy()

# Act
result = reserve_seat("S-1", inventory, notifier)

# Assert
assert result is False
assert notifier.events == []
```

### What does this test prove?

With **a stub returning False**, the SUT returns False and emits no event. That is useful. However, `SeatStub` neither stores seats nor models transactions; this test cannot serve as proof that **two users competing for the last seat will never double-book**.

### Each test should have a clear failure reason

If a test creates 20 mocks and asserts 40+ calls, a failure obscures **which behavior broke**. Split by business scenario and assert only meaningful commitments to speed up debugging.

## 11. Seams and dependency injection: where to swap dependencies

A **seam** is a place where behavior can be substituted or controlled without rewriting core logic. **Dependency injection (DI)** supplies dependencies from the outside via constructors, function parameters, factories, or framework containers instead of hardcoding them inside.

### Hard-to-test design

```python
def register_customer(email: str):
    # Pseudocode: hardcodes dependency directly inside logic.
    import requests
    response = requests.post(
        "https://external.example.invalid/customers",
        json={"email": email},
        timeout=3,
    )
    response.raise_for_status()
    return response.json()["id"]
```

This function couples directly to URL, HTTP client, and network; testing offline requires patching specific symbols or refactoring.

### Extracting a business-meaningful port

```python
class CustomerRegistrar:
    def __init__(self, customer_gateway):
        self.gateway = customer_gateway

    def register(self, email: str) -> str:
        if "@" not in email:
            raise ValueError("Invalid email")
        return self.gateway.create_customer(email)


class GatewayStub:
    def create_customer(self, email: str) -> str:
        return "customer-007"


service = CustomerRegistrar(GatewayStub())
assert service.register("a@example.invalid") == "customer-007"
```

`CustomerRegistrar` focuses on **application rules**; the real adapter handles HTTP and error mapping. Tests swap the adapter cleanly.

### Ports should not mirror a library too closely

A good port looks like:

```text
PaymentGateway.authorize(order_id, amount_minor, idempotency_key)
```

rather than forcing every use case to call:

```text
HttpClient.post(url, headers, body, timeout)
```

At the domain level, raw HTTP headers do not belong. Conversely, tests for the HTTP adapter itself must verify **serialization, status/error mapping, authentication, and timeouts** against a real transport or well-contracted HTTP simulator.

### DI does not mean every class needs an interface

For a pure arithmetic helper, do not invent a `CalculatorInterface` just to mock it. Place abstractions at **boundaries with real variability or side effects**, avoiding unnecessary complexity.

## 12. Patching where the reference is looked up

In many languages/libraries, monkey patching replaces names at runtime. **Where you patch** decides whether the test actually intercepts the dependency the SUT calls.

Hypothetical Python module structure:

```python
# module a.py
def read_rate():
    return 25_000

# module b.py
from a import read_rate

def quote():
    return 2 * read_rate()
```

Because `b.py` imported `read_rate` into its own namespace, tests must patch **the name `b.quote` looks up**—namely `b.read_rate`—not always `a.read_rate`.

Illustrative test code:

```python
from unittest.mock import patch
import b

with patch("b.read_rate", return_value=26_000) as rate_stub:
    assert b.quote() == 52_000
    rate_stub.assert_called_once_with()
```

### Why patching the wrong target is dangerous

- The test may accidentally call the real network.
- The test may pass due to local caching or environment differences.
- The mock is created yet **never invoked**, rendering assertions meaningless.
- Refactoring imports breaks tests coupled to module internals.

### Guidance

Prefer **explicit DI** at major boundaries. If patching is necessary, target the lookup location, verify meaningful interactions, and cover the adapter with integration tests. Avoid deep patching into third-party libraries just to bypass designing clean ports.

## 13. Strict mocks, specs, and autospecs

Permissive mocks let you write tests quickly, yet easily **accept nonexistent methods** or wrong signatures.

### Specs constrain attribute names

```python
from unittest.mock import Mock, create_autospec


class PaymentPort:
    def authorize(self, order_id: str, amount_minor: int) -> str:
        raise NotImplementedError


payment = create_autospec(PaymentPort, instance=True, spec_set=True)
payment.authorize.return_value = "AUTH-7"

assert payment.authorize("O-7", 10_000) == "AUTH-7"
payment.authorize.assert_called_once_with("O-7", 10_000)
```

`create_autospec` enforces call signatures from the spec object; `spec_set` forbids setting or accessing attributes absent from the specified interface.

### Limits of autospec

Autospec **knows nothing about semantics**:

- Is `amount_minor=0` accepted?
- Do two calls with the same key return the same authorization?
- Can tokens expire?
- On timeout, could the gateway have charged already?
- Which domain error corresponds to HTTP 409?

Tests with matching signatures can still encode **wrong assumptions** about external behavior. Interface shape is part of a contract, not the whole contract.

### When strict mocks make tests brittle

Adding a telemetry call can break tests if mocks reject any unconfigured interaction. When telemetry is not part of the unit's business contract, do not force tests to know about it. Strictness helps when it **protects contracts**, not when it **freezes internal code structure**.

## 14. Over-mocking: testing implementation instead of behavior

**Over-mocking** occurs when a test replaces too many collaborators—including domain logic that ought to be exercised—and asserts granular calls irrelevant to business contracts.

### Example of a test smell

```text
Test "order total is computed accurately" yet:

mock PriceCalculator
mock TaxCalculator
mock DiscountCalculator
mock RoundingStrategy
mock OrderEntity
mock Repository

Each mock is wired to return the expected partial answer.
Finally assert repository.save(10000).
```

Such a test may prove only **that mock wiring agrees with itself**. It never tests the pricing formula, rounding rules, or coupon caps.

### A pragmatic rule of thumb

- **Pure domain logic:** prefer **real objects** with diverse inputs.
- **External boundaries:** substitute doubles to test how domain logic reacts.
- **Adapters/serialization/DB integration:** test separately against real implementations or close equivalents.

### Two opposite failure modes

1. **False positive:** test passes while production breaks because every dependency was programmed to return "happy" data.
2. **False negative / brittle:** test fails because methods ran in a different order even though observable outcomes meet the contract.

A strong suite minimizes both rather than maximizing assertion count.

### Challenging an assertion

For every `assert_called_once_with`, ask:

> "If a different implementation preserved all external behavior without making this call, should the test fail?"

If the answer is **no**, you may be testing implementation details instead of requirements.

## 15. Over-stubbing and the risk of self-confirming wrong assumptions

Hand-written stubs reflect **how the team believes a dependency works**. If that belief is wrong, both SUT and tests fail together.

### External JSON example

Stub:

```json
{
  "amount": 1000,
  "currency": "VND",
  "status": "approved"
}
```

Yet the real provider might return:

```json
{
  "amount_minor": "1000",
  "currency_code": "VND",
  "state": "AUTHORIZED",
  "provider_txn_id": "TX-7"
}
```

If both client and tests are written against the first stub JSON, tests pass while **integration fails**.

### Clean stub data hides bad scenarios

A stub returning:

```text
status = SUCCESS
body = well_formed
latency = 0
errors = never
data = sorted
duplicates = none
```

can hide scenarios like:

- Optional fields absent or `null`.
- Oversized numbers, different encodings, unsorted records.
- Changing pagination cursors.
- Rate limiting, HTTP errors, or `Retry-After` headers.
- Duplicate messages and out-of-order delivery.
- Timeouts occurring **after** server-side side effects committed.

### Improvement strategies

1. Use **versioned contracts** and examples from verified provider documentation.
2. Write **contract tests** comparing consumer expectations with provider behavior.
3. Add stub cases for **boundaries, errors, missing fields, duplicates, and timeouts**.
4. Test **real but safe** connections in staging/sandbox accounts where appropriate.
5. Document explicitly **what stubs do not simulate** instead of interpreting green tests as system-wide guarantees.

The goal is not turning stubs into exact replicas of providers—which is hard and costly—but combining test layers to catch critical mismatches.

## 16. Deterministic tests: same input, same expected outcome

A **deterministic** test produces consistent outcomes under defined conditions without arbitrary dependence on clock time, preceding test order, network flakiness, or leftover state.

### Common sources of nondeterminism

| Source | Bug that can appear | How to control appropriately |
| --- | --- | --- |
| Real wall-clock time | Crossing midnight/token expiry flips pass/fail | Inject clock / fake clock |
| Randomness | Varying IDs or choices | Inject random source or assert invariants instead of literals |
| Network | Latency, timeouts, packet loss | Protocol stubs / fault injection at right layer |
| Filesystem | Stale files, permissions, path separators | Temp directories, isolation/cleanup |
| Database | Different test data, lingering transactions | Independent schema/data fixtures |
| Concurrency | Unstable races/scheduling | Test synchronization, deterministic schedulers where suitable |
| Locale/timezone | Changed formatting and date math | Pin environment and explicit timezones |
| Global state | Running after another test alters outcomes | Reset state, avoid mutable singletons |

### Deterministic tests do not mean everything is verified

A test that always passes because every dependency is stubbed to return success is **deterministic yet potentially useless**. Aim for all three:

- **Repeatability:** repeated runs yield consistent results.
- **Validity:** the test actually verifies the behavior it claims to test.
- **Representativeness:** assumptions/environment reflect essential characteristics of the real system.

### Do not fix flakiness merely by increasing sleep

If a concurrency test flakes because a worker has not finished yet, adding `time.sleep(3)` slows down tests without **eliminating the race**. Use synchronization events, condition polling, clear deadlines, or virtual time/schedulers instead.

## 17. Fake clocks: testing time without sleeping in real time

Rules like "disallow cancellation after 24 hours" depend on time. Tests calling `datetime.now()` directly struggle to hit exact boundaries cleanly.

### Providing clocks via an interface

```python
from datetime import datetime, timedelta, timezone


class FixedClock:
    def __init__(self, now: datetime):
        if now.tzinfo is None:
            raise ValueError("Require timezone-aware datetime")
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


def can_cancel(start_at: datetime, clock, window: timedelta) -> bool:
    if start_at.tzinfo is None:
        raise ValueError("start_at must be timezone-aware")
    return clock.now() <= start_at - window


start = datetime(2026, 12, 10, 9, tzinfo=timezone.utc)
clock = FixedClock(start - timedelta(hours=24))
assert can_cancel(start, clock, timedelta(hours=24))

clock.advance(timedelta(microseconds=1))
assert not can_cancel(start, clock, timedelta(hours=24))
```

The test finishes nearly instantaneously while checking **the exact boundary** without waiting 24 hours.

### What can a "fake clock" mask?

The fake clock above advances monotonically by `advance`. It does not simulate:

- OS wall-clock adjustments jumping forward or backward.
- Leap seconds or differing time representations.
- Timezone rule updates or ambiguous local times.
- Clock skew across multiple nodes.
- Differences between **wall-clock** and **monotonic clocks**.

For distributed deadlines, add tests with **clock skew/uncertainty and message delays**; sharing one fake clock across all services can be overly idealized.

### Do not confuse wall-clock and monotonic time

- **Wall-clock:** calendar timestamps, event times, rules like "before 09:00 UTC."
- **Monotonic clock:** measuring elapsed durations within a single environment.

Never send raw monotonic timestamps from machine A to machine B for direct comparison without a synchronization protocol. A fake clock should clarify **which kind of time** the SUT consumes.

## 18. Testing randomness without locking onto internal details

Many features generate random IDs, sample items, or add backoff jitter. Testing strategies vary by goal.

### Deterministic algorithm with injectable random source

```python
class SequenceRandom:
    def __init__(self, values):
        self.values = iter(values)

    def randint(self, low: int, high: int) -> int:
        value = next(self.values)
        if not low <= value <= high:
            raise ValueError("Test value out of range")
        return value


def choose_delay_ms(rng, max_delay_ms: int) -> int:
    return rng.randint(0, max_delay_ms)


assert choose_delay_ms(SequenceRandom([37]), 100) == 37
```

This tests the calculation/invocation **given a controlled random output**.

### Never replace cryptographic randomness with weak PRNGs in production

When generating session IDs, CSRF tokens, reset tokens, or private keys, randomness must have cryptographic strength. You may inject a test source in isolated logic tests, while separately verifying that the production adapter uses an appropriate **CSPRNG**.

### Assert invariants instead of freezing every byte

For a random ID generator, check:

- Valid format.
- Length and character-set/range bounds.
- Uniqueness across a sample as a smoke check—**which does not prove absolute zero collision probability**.
- Usage of a secure random API at the adapter layer.

Avoid asserting that a production ID must equal `"ABC123"`; that turns randomness into artificial determinism.

## 19. Fake filesystems, temporary directories, and OS permission limits

A program exporting reports to files can be tested using:

1. **Fake filesystem** storing files in memory structures.
2. **Real temporary directory** on the test machine's filesystem.
3. **Integration tests** on an OS/container/config matching production.

Each catches different bugs.

### Example using a real isolated filesystem

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def write_report(folder: Path, name: str, content: str) -> Path:
    if not name.endswith(".txt") or Path(name).name != name:
        raise ValueError("Invalid report filename")
    output = folder / name
    output.write_text(content, encoding="utf-8")
    return output


with TemporaryDirectory() as directory:
    root = Path(directory)
    path = write_report(root, "summary.txt", "Summary")
    assert path.read_text(encoding="utf-8") == "Summary"
```

This test uses a **real filesystem in a temporary directory**, exercising real encoding and basic I/O without faking them. Still, it does not fully cover:

- Windows vs. Linux path differences and case sensitivity.
- Directory permissions and symlink attacks.
- Disk full or permissions revoked mid-write.
- Atomic writes/`fsync` and crash durability.
- Concurrent readers/writers and file locking.

### Beware path traversal

Checking `Path(name).name == name` is a simple guard against path segments, **not a complete file-path defense** across all platforms and threat models. Storing files from untrusted input requires canonicalization, root containment, symlink handling, permissions, and appropriate sandboxing.

### Fake filesystems and in-memory streams

`io.StringIO` or `io.BytesIO` excel at testing serialization/parsing logic, yet do not simulate OS permissions, flush/durability, or filesystem boundary encoding. Test **pure formatting logic with streams**, and filesystem integration in a dedicated layer.

## 20. Fixtures, setup/teardown, and state isolation

A **test fixture** is the data, dependencies, and environment prepared for a test case. Fixtures shorten tests yet can introduce **hidden coupling**.

### Example of a clear fixture

```python
def make_order(order_id="O-1", status="PENDING", amount_minor=10_000):
    return {
        "id": order_id,
        "status": status,
        "amount_minor": amount_minor,
    }


order = make_order(status="PAID")
assert order["status"] == "PAID"
```

A small factory exposes **meaningful fields**, avoiding repeating 50 irrelevant fields in every test.

### Test isolation

If Test A inserts a record into a global fake repository and Test B relies on the initial count, results depend on **execution order**. Each test should prepare its own fixture or reset state per contract. With real DBs, use transaction rollbacks, per-test schemas/databases, or controlled cleanup.

### A choice requiring caution

Rolling back after every test is fast, yet fails to test **real commits**, post-commit triggers, or messages published after commit. Keep some integration tests that **commit transactions for real**, creating and cleaning up scoped test data.

### Shared fakes create hidden dependencies

```text
Test A -> FakeRepository inserts user:42
Test B -> FakeRepository assumes user:42 exists
```

Test B may pass in the full suite while failing when run alone. A great sanity check: run tests **individually, in shuffled order, and in parallel where supported** to uncover state leaks.

### Cleanup must never destroy data out of scope

Fixtures creating emails, files, queues, or test DB records must use **dedicated namespaces/IDs** and safe cleanup rules that cannot delete real data. Never let default environment variables point tests at production resources.

## 21. Fake databases do not prove transaction correctness

Suppose a system transfers 100 currency units from account A to B. A fake repository can decrement `balance_A` and increment `balance_B` via two dictionary assignments. Sequential unit tests verify the total sum stays constant.

Real databases, however, involve:

- Transaction atomicity and rollbacks.
- Isolation levels and concurrent access.
- Unique and foreign-key constraints.
- Locking, deadlocks, and transaction retries.
- Durability and crash recovery.
- Replication/consistency guarantees per configuration.

### Example of a lost-update race

Inventory `stock=1`, two concurrent requests:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT stock => 1
    B->>DB: SELECT stock => 1
    A->>DB: UPDATE stock = 0
    B->>DB: UPDATE stock = 0
    Note over A,B: Both requests may report selling 1 item
```

A sequential fake never reproduces this interleaving. Passing tests for `if stock > 0` **does not prove** the system prevents overselling.

### Protecting invariants at the commit point

Example of a conditional update:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available >= 1;
```

The application must verify **affected row counts** and proper transaction boundaries. If the inventory update hits one DB while the order record hits another system, separate coordination/reconciliation protocols are needed.

### Tests needed against a real database

| Test | Why fakes struggle to substitute |
| --- | --- |
| Conflicting unique keys | Real DB constraints and transaction handling |
| Rollback on mid-sequence failure | Isolation and atomicity |
| Foreign-key constraints | Fakes often omit enforcement |
| Deadlocks and retries | Engine-, isolation-, and workload-dependent |
| Schema migrations | SQL dialect, legacy data, and indexes |
| Concurrent inventory protection | Locks, conditional updates, commit semantics |
| Row-level authorization | DB roles and RLS/session context |

Fake tests remain highly valuable for **business logic**. The solution is not abandoning fakes, but **never attributing real-DB guarantees to them**.

## 22. In-memory SQLite is not identical to PostgreSQL, MySQL, or production storage

Running tests on in-memory SQLite executes real SQL, making it stronger than a dictionary fake in several ways. Still, **never infer it accurately mirrors a production engine**.

Potential differences include:

- Data types and implicit type affinity/coercion.
- Collations, string comparisons, and Unicode sorting.
- Transaction isolation and locking models.
- SQL dialect, JSON operators, and generated columns.
- Triggers, stored procedures, and index behavior.
- Unique constraints with `NULL` and engine-specific semantics.
- Pagination and query plans on large datasets.
- Concurrent connections, connection pooling, and timeouts.

### Example of collation-dependent logic

A username lookup may treat `"Alice"` and `"alice"` as distinct under one configuration yet equal under another. If requirements mandate "case-insensitive usernames," test on **real DB collations/schemas** or explicit normalization instead of trusting a fake dictionary's exact string keys.

### Small datasets hide performance bugs

A fake or in-memory DB with 10 rows will not expose a missing index causing a 50-million-row full table scan in production. Integration and performance tests need **meaningful data sizes and distributions** to evaluate SLOs.

### Separating test goals

- **Unit:** policy math and transformations.
- **DB integration:** queries and transactions on the real engine.
- **Migration:** schema/data upgrades across versions.
- **Performance:** realistic workloads, datasets, concurrency, and measurement environments.

Each layer verifies distinct properties rather than repeating identical assertions.

## 23. HTTP stubs and wire-level integration

An HTTP stub server lets the SUT send real requests over the local network stack while receiving canned responses. It is more informative than a method stub when verifying:

- URL, path, and query parameters.
- Headers and content types.
- JSON serialization/deserialization.
- HTTP status codes.
- Timeouts and certain connection errors.

### JSON contract example

Client sends:

```http
GET /v1/customers/C-7
Accept: application/json
```

Server returns:

```json
{
  "customer_id": "C-7",
  "status": "active",
  "contact": {
    "email": "user@example.invalid"
  }
}
```

A method stub returning a dictionary can miss wrong HTTP verbs, missing headers, or charset parser bugs. An HTTP stub server catches some **on-the-wire** bugs.

### Still not a real provider

A stub server may lack:

- Token expiration and refresh behavior.
- Accurate rate limiting/throttling.
- Idempotency and commit policies.
- Redirects, TLS certificates, DNS, and proxies.
- Network topology and correlated latency.
- Version rollouts and backward compatibility in live environments.

### Never invent responses without an authoritative source

If a team fabricates provider JSON responses by guessing, both client and stub share the wrong assumptions. Use versioned formal schemas/contracts—such as OpenAPI or verified response samples—paired with **provider verification**.

### A layered principle

HTTP stubs test **consumer serialization and error paths** very well. Provider staging/sandboxes test **external contract interactions** better. End-to-end production-like tests examine **cross-service behavior**, yet still cannot reproduce every production failure.

## 24. Contract testing: preventing drift between consumer and provider

A **contract test** verifies that both sides of a communication boundary conform to agreed structural and semantic expectations.

### Two common approaches

1. **Schema/provider contract:** the provider publishes OpenAPI, JSON Schema, AsyncAPI, or similar contracts; both client and provider verify compatibility against the schema and examples.
2. **Consumer-driven contract:** the consumer records the interactions it requires; the provider is verified against those approved expectations.

### Booking contract example

```yaml
operation: GetAppointment
request:
  method: GET
  path_template: /v1/appointments/{appointment_id}
response_success:
  status: 200
  content_type: application/json
  required_fields:
    appointment_id: string
    status: enum[CONFIRMED, CANCELLED, COMPLETED]
    start_at: string # RFC3339-style timestamp per agreed contract
errors:
  not_found: 404
  unauthorized: 401
  forbidden: 403
```

This is an **illustrative schema**, not a valid OpenAPI file. Production tests need a concrete format/validator plus explicit rules for nullable fields, timezones, error bodies, pagination, tokens, and state transitions.

### Contracts include behavior, not just JSON shape

Two APIs can return identical schemas yet have different semantics:

- Provider A returns HTTP 200 after **committing**.
- Provider B returns HTTP 200 after **enqueueing**.

A consumer assuming the response means payment is finalized fails even though the JSON matches. Therefore, **semantic contracts** are essential—covering idempotency, ordering, retries, timeouts, rate limits, consistency, and business states.

### Contract tests do not replace resilience tests

A provider can satisfy a schema while still dropping connections mid-request. Test failure cases separately. Conversely, a simulator returning 503 on demand does not prove the real provider actually emits 503 under that condition or supports `Retry-After`.

### Version management

When a provider modifies an endpoint, verify:

- Which consumers still rely on old fields.
- Whether new fields are optional or required.
- Whether enums add values older consumers fail to handle.
- Whether error codes/semantics changed.
- Whether parallel version support is needed during transition.

Run contract suites in CI on **both sides** where appropriate, instead of testing solely against static stubs for years.

## 25. Asynchronous code and AsyncMock

In asynchronous code, methods are coroutines requiring `await`. Misusing a synchronous mock makes tests diverge noticeably from real runtime execution.

### Python example

```python
import asyncio
from unittest.mock import AsyncMock


async def get_username(api, user_id: str) -> str:
    profile = await api.fetch_profile(user_id)
    return profile["username"]


async def test_async():
    api = AsyncMock()
    api.fetch_profile.return_value = {"username": "lan"}

    username = await get_username(api, "u-42")

    assert username == "lan"
    api.fetch_profile.assert_awaited_once_with("u-42")


asyncio.run(test_async())
```

### Calling a coroutine does not mean awaiting it

An async function can be **called to create a coroutine object** without `await`, leaving intended side effects unexecuted. Thus, tests should assert **awaited**, not merely `called`, when awaiting is part of the contract.

### What AsyncMock does not simulate

- Real schedulers and races between tasks.
- Cancellation during timeouts.
- Backpressure and bounded queues.
- Deadlocks or starvation when multiple tasks wait.
- Connection pool, event loop, and I/O failures.
- Side effects completing after the client timed out.

### Testing cancellation per contract

If the SUT receives `asyncio.CancelledError`, tests must verify cleanup and remaining state per contract. Never assume cancellation automatically **rolls back external effects**; an HTTP request already dispatched may have been executed by the server.

## 26. Simulated networks: timeouts, packet loss, and ambiguous outcomes

A stub raising `TimeoutError` exercises timeout-handling branches. Yet in distributed systems, a timeout usually means only that **the caller did not receive a reply before the deadline**.

### Three scenarios indistinguishable from the client side

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Case 1: Request never reaches server
    C-xS: Request lost
    Note left of C: Timeout
    Note over C,S: Case 2: Server receives but fails before commit
    C->>S: Request
    Note right of S: Reject/rollback, response lost
    Note left of C: Timeout
    Note over C,S: Case 3: Server committed, response lost
    C->>S: Request
    Note right of S: COMMIT succeeds
    S--xC: Response lost
    Note left of C: Timeout
```

A stub like:

```python
class PaymentTimeoutStub:
    def charge(self, order_id: str, amount_minor: int):
        raise TimeoutError("no response")
```

**cannot tell** whether the real server already charged. If code catches the timeout and issues a **second charge with a new key**, the customer can be charged twice.

### Testing proper behavior when outcome is unknown

A reasonable requirement might be:

> When a charge times out or disconnects after sending the request, the application must keep an **UNKNOWN/RECONCILING** state and reuse the idempotency key to query/reconcile instead of assuming the transaction failed.

Stub tests can check the **PENDING→RECONCILING** state transition. Integration tests with provider sandboxes/contracts verify **idempotency, retry, and lookup** semantics.

### Cases needing fault injection

- Connect timeout before sending bytes.
- Read timeout while the server is processing.
- Truncated or schema-invalid response bodies.
- HTTP 429/503 responses and backoff.
- DNS/TLS/connection resets within test scope.
- Server returns success while downstream messages arrive late.
- Retries racing with the original in-flight request.

Never inject such faults against unauthorized resources or production environments outside an approved testing plan.

## 27. Fake message queues can hide duplicates and out-of-order delivery

A simple fake queue:

```python
from collections import deque


class FakeQueue:
    def __init__(self):
        self.pending = deque()

    def publish(self, event):
        self.pending.append(event)

    def consume_one(self):
        return self.pending.popleft() if self.pending else None
```

This model is strictly FIFO and never duplicates events—convenient for in-memory handler tests. Real brokers, however, exhibit:

- At-least-once delivery and **duplicates**.
- Consumer crashes after processing yet before ACK.
- Rebalances/partitions with ordering scoped per partition.
- Retention policies, dead-letter queues, and retry policies.
- Backpressure and delayed processing.
- Transaction boundaries between DB and message broker.

### A green fake-queue test can mask a bug

```python
def apply_payment_event(balance_by_order, event):
    balance_by_order[event["order_id"]] += event["amount_minor"]


balances = {"O-7": 0}
event = {"event_id": "E-1", "order_id": "O-7", "amount_minor": 1000}
apply_payment_event(balances, event)
assert balances["O-7"] == 1000
```

If the broker redelivers `E-1`, addition executes **twice**. To catch this, tests must deliberately replay events and assert business-expected behavior.

### Deduplicating within the right transaction/identity boundary

One approach stores **processed event IDs alongside data changes inside the same transaction**, skipping duplicate IDs. Even then, ID scope, retention, external non-DB side effects, and exactly-once semantics must be explicitly specified.

### Out-of-order versions

```text
Event v8: account.status = SUSPENDED
Event v7: account.status = ACTIVE
```

If a consumer applies snapshot v7 after v8, state regresses. A strictly FIFO fake queue never tests this case when events cross partitions, retries, or parallel workers.

### Combining two layers

1. **Unit/handler:** use a fake queue and explicitly inject duplicate and out-of-order events.
2. **Broker integration:** run the real consumer against a configured test broker with partitions, ACKs, and retries to verify the contract.

## 28. Concurrency testing: interleaving is the real hazard

In concurrent programming, outcomes depend on **the interleaving order of fine-grained steps**. Running a test twice and seeing it pass does not prove all interleavings are safe.

### Example of two workers decrementing inventory

```text
available = 1

Worker A: read available => 1
Worker B: read available => 1
Worker A: approve order A
Worker B: approve order B
Worker A: update available => 0
Worker B: update available => 0

2 orders confirmed despite stock of only 1.
```

A fake repository in a single-threaded, non-contending event loop always passes. Verify the **invariant**:

\[
\forall s:\ \mathrm{confirmed}(s)\le\mathrm{capacity}(s).
\]

### Deterministic interleaving

Tests can use barriers or controlled schedulers to force two tasks to **both read** before either writes, then observe the result. This deterministically reproduces races instead of hoping the OS scheduler happens to pick the bad interleaving.

### Property-based and stress tests

- **Property tests:** generate varied states and operation counts, asserting invariants.
- **Stress tests:** raise concurrency and repeat runs to expose races.
- **Schedule exploration / model checking:** for small models, explore possible execution orders to uncover counterexamples.

No method automatically proves an infinite-state distributed system completely correct after a few runs. Tie tests directly to **defined failure models and invariants**.

### Do not substitute lock mock expectations for real concurrency tests

Asserting `lock.acquire()` was called does not prove **the lock actually protects the critical section under concurrency**. Test at the data/transaction owner and assert postconditions.

## 29. Controlled fault injection

**Fault injection** deliberately creates adverse conditions to test how the system handles them. This is vital when moving beyond stubs that "always succeed."

### Layers where faults can be injected

| Layer | Illustrative faults | Related requirements |
| --- | --- | --- |
| Pure functions | Null, negative, oversized inputs | Validation and invariants |
| HTTP adapters | 429, 500, timeouts, malformed JSON | Retries, fallbacks, error mapping |
| Databases | Transaction rollbacks, dropped connections, deadlocks | Atomicity and recovery |
| Brokers | Duplicate messages, delays, out-of-order events | Idempotency and ordering |
| Filesystems | Permission denied, disk full | Never falsely report saved |
| Time | Clock jumps, expired tokens, DST transitions | Deadlines and sessions |
| Runtime | Process pauses, crashes, restarts | Leases and state persistence |
| Network | Partitions, latency spikes, asymmetric packet loss | Availability and consistency |

### Fault injection is meaningless without an oracle

"Kill the database mid-request" is an injection action, **not a complete test case**. Specify:

- When to inject?
- What state is the SUT in?
- What outcomes are allowed: retry, fail, unknown, rollback?
- How is committed data protected?
- Are side effects lost or duplicated?
- Within what time bound must recovery complete?

### Blast radius and environments

Fault injection can destroy test data or render shared dependencies unavailable. Run inside **authorized, isolated environments with cleanup/restore plans**. Production chaos engineering requires separate approvals and strict blast-radius limits.

## 30. "Realism" is not a single percentage

A simulated environment cannot be rated merely as "90% like production." It can match closely along one dimension while diverging completely on another.

### Fidelity matrix

| Fidelity dimension | Simple fake | Advanced test environment |
| --- | --- | --- |
| Interface/method signatures | May match | Contract/version verified |
| Data shape/types | Canned samples | Schema-compliant and boundary datasets |
| Business semantics | Often absent | Verified against real providers/engines |
| Timing/latency | Usually 0 | Latency distributions and fault injection |
| Concurrency/isolation | Usually sequential | Real DB/broker/workers and race tests |
| Security/auth | Often bypassed | Tokens, roles, policies configured realistically |
| Durability/restarts | In-memory | Includes restarts, crashes, restores |
| Capacity/performance | Tiny datasets | Representative datasets and workloads |
| Failure modes | A few injected errors | Expanded per failure model |

A test environment with a production-like DB engine holding tiny data **cannot be trusted for performance**. An HTTP mock with accurate JSON that skips quotas/latency **cannot be trusted for resilience**.

### Stating scope limits in test documentation

Example:

> "The unit suite uses a fake repository, fixed clock, and fake notification sender. It verifies pricing math, state transitions, and event emission decisions; it does not verify SQL transactions, payment provider semantics, network failures, or real email delivery. Those properties are verified in the corresponding DB integration, contract, and E2E suites."

Transparent statements like this tell readers **what green tests actually prove**.

## 31. Unit, component, integration, contract, and end-to-end tests

No single test type covers every risk. A practical strategy combines multiple layers, each with **its own goal and assumptions**.

| Type | Typical boundary | Core value | Limitations |
| --- | --- | --- | --- |
| **Unit** | Functions/classes/domain logic, dependency doubles | Fast, localizes faults, high boundary coverage | Does not prove real integration |
| **Component/service** | One service/API, possibly with test DB | Verifies wiring, handlers, serialization, policies | External systems still simulated |
| **Integration** | Two or more real components | Verifies protocols, SQL, transactions, configs | Higher cost and lower stability |
| **Contract** | Consumer–provider interface | Catches schema/semantic drift | Does not cover all runtime edge cases |
| **End-to-end** | UI through backend and dependencies | Verifies full user journeys | Slow, hard to isolate faults, thin combinatorial coverage |
| **Performance/resilience** | Defined workloads/failure models | Verifies SLOs, recovery, tail latency | Sensitive to environment, data, and load |

### The test pyramid is a heuristic, not a counting law

The familiar heuristic: many fast unit tests at the base, moderate integration tests, and fewer E2E tests since they are slower and more brittle. Ideal ratios **depend on architecture and risk**.

A pure-computation library needs mostly unit and property tests. A thin orchestration service heavy on SQL, queues, and external protocols needs substantial investment in **integration and contract tests**.

### Complementary evidence diagram

```mermaid
flowchart TD
    U["Unit tests with stubs/fakes/spies"] --> Q["Logic and boundary reactions"]
    I["Real DB/API/broker integration"] --> R["Protocols, transactions, config"]
    C["Contract tests"] --> S["Consumer/provider agreement"]
    E["E2E tests"] --> T["Full-stack user journeys"]
    F["Fault/performance tests"] --> V["SLOs and resilience under measurement"]
    Q --> A["Confidence assessment against requirements"]
    R --> A
    S --> A
    T --> A
    V --> A
```

Aim for **traceability from each requirement → one or more pieces of test evidence**, rather than chasing arbitrary test counts.

## 32. Deciding where to use doubles vs. real implementations

Consider an `OrderService` involving:

- Pricing and discount calculation logic.
- Order repository persistence.
- Payment gateway.
- Email sender.
- Clock for deadlines.

A sensible allocation across test layers:

| Component | Unit tests | Integration/contract | E2E |
| --- | --- | --- | --- |
| Pricing rules | Real implementation | End-to-end spot checks if needed | Real displayed totals match |
| Clock | Fixed/fake clock | Timezone/time abstraction tests | Real deadlines in scenarios |
| Repository | Fake or spy | Real DB engine, transactions, migrations | Order persistence via API |
| Payment port | Success/failure stubs | Provider sandbox/contract, idempotency | Safe sandbox checkout flow |
| Email port | Recording spy | Email test sink / test account | Critical notification journeys only |
| HTTP/API | Direct handler/service calls | Real routing/auth/serialization | Client-to-API flow |

### Not every unit test needs a mock

If `OrderService` instantiates side-effect-free domain objects, using real objects is simpler. Mocking `Money`, `Price`, or `OrderLine` turns tests into scripted expectations that verify zero real arithmetic.

### Not every integration test needs a giant environment

Testing SQL transactions against an isolated database container is faster and more trustworthy than writing thousands of lines of fake DB semantics. Yet you do not need to launch a browser just to test a foreign-key constraint.

### "Testing real" must remain safe

Connecting to real components never means hitting **production**. Use test keys/accounts, synthetic or properly anonymized data, capped side effects, quotas, and budgets. Never let payment tests accidentally move real money.

## 33. Debugging failing tests: distinguishing SUT bugs, double bugs, and environment issues

A failing test can stem from several sources:

1. SUT violates requirements.
2. Test expectations are wrong or outdated.
3. Stub/fake drifted from the contract.
4. Test environment is misconfigured.
5. Races/nondeterminism or state leaked from another test.
6. A real dependency changed schema or behavior.

### Diagnostic workflow

```mermaid
flowchart TD
    A["Test fails"] --> B["Reproduce independently and gather evidence"]
    B --> C{"Deterministic failure?"}
    C -- "No" --> D["Investigate timing, state, concurrency, network"]
    C -- "Yes" --> E["Compare actual vs expected & requirement"]
    D --> E
    E --> F{"Mismatch at which boundary?"}
    F --> G["SUT logic"]
    F --> H["Double / test expectation"]
    F --> I["Adapter / environment / contract"]
    G --> J["Fix actual source; add regression test"]
    H --> J
    I --> J
```

### Reporting useful diagnostics on failure

Instead of:

```text
AssertionError: Expected true, got false
```

provide:

```text
Scenario: cancel booking after deadline
now: 2026-12-01T12:00:00Z
start_at: 2026-12-02T09:00:00Z
policy_window: 24h
expected: DENY
actual: ALLOW
resource_status: CONFIRMED
```

For sensitive data, never print raw tokens, cookies, or PII into CI failure logs. Use reference IDs and proper redaction.

### When mock expectations fail after refactoring

Ask:

- Did **observable behavior** change?
- Is call order/count part of the contract?
- Can assertions shift to **state/output** for better durability?

Never warp the SUT just to satisfy an unnecessary mock expectation; equally, never delete an expectation protecting an important business rule.

## 34. Flaky tests and suite stability

A **flaky test** passes and fails intermittently without meaningful code changes; causes include concurrency, clocks, resources, environments, or external data.

### Common smells

- Passes only in the full suite or only when run alone.
- Uses `sleep(1)` to "wait for event completion."
- Checks exact current timestamps with tiny tolerances without controlling the clock.
- Calls live APIs without sandboxes or rate-limit protection.
- Shares DB/queues/files without per-test namespaces.
- Shuffling test execution order triggers failures in only one ordering.

### Never cure flakiness with blind retries

Auto-retrying in CI reduces false alarms yet can **hide real races or production bugs**. Retries can serve as a temporary diagnostic signal while tracking flake rates, but prioritize fixing the root cause.

### Condition-based waiting

For asynchronous systems, replace arbitrary `sleep` calls with:

```text
deadline = now_monotonic + 5s
poll status until:
    - target condition holds; or
    - deadline expires; or
    - a deterministic failure occurs.
```

Polling needs sensible intervals, timeouts, and cleanup. With a fake clock or virtual scheduler, tests can advance time directly to verify timeouts without real waiting.

### Keep real-environment tests where needed

Do not replace every integration test with unit doubles just to eliminate flakiness. Integration bugs must be caught; **isolate environments, control data, and improve observability** rather than discarding integration coverage.

## 35. Coverage, mutation testing, and "do tests actually catch bugs?"

**Code coverage** measures which lines/branches executed in a suite. It is a useful signal, yet proves nothing about assertion quality.

### 100% coverage can still leave business rules unprotected

Example:

```python
def apply_discount(price_minor: int, discount_percent: int) -> int:
    return price_minor - price_minor * discount_percent // 100


def test_discount_weak():
    apply_discount(10_000, 20)  # Line runs, yet asserts nothing.
```

A test can run the entire function without checking any expected output. Better:

```python
def test_discount_observable():
    assert apply_discount(10_000, 20) == 8_000
    assert apply_discount(0, 20) == 0
```

Of course, input validation and discount-range rules are also needed per actual specification.

### Mutation testing

**Mutation testing** applies systematic small edits to source code (e.g., `>` to `>=`, deleting conditions) and checks whether tests fail on the mutants.

For instance, mutating:

```text
if amount > 0:
```

into:

```text
if amount >= 0:
```

without breaking any test suggests a missing boundary case `amount=0`.

### Limits of mutation scores

A mutant can be **semantically equivalent** within the program scope, or tooling may generate unhelpful mutations. A high mutation score does not prove zero bugs remain—and becomes deeply misleading if mocks stubbed out core SUT logic.

### Questions on assertion quality

- Does the assertion verify a **right/wrong consequence per requirement**?
- If the SUT behaves wrongly, will the test fail?
- If refactored while keeping the contract, will the test keep passing?
- If a double misrepresents real behavior, which test catches it?

These questions matter far more than counting "how many tests we have."

## 36. Mocks and security: fake authentication can hide authorization bugs

In API tests, developers sometimes mock authentication middleware so every request gets a `current_user`. That lets unit tests focus on internal logic, yet relying solely on such tests **misses security boundary flaws**.

### A dangerous scenario

```python
# Illustrative code: incomplete endpoint.
def get_document(document_id, repo, current_user):
    return repo.find(document_id)


class FakeRepo:
    def find(self, document_id):
        return {"id": document_id, "tenant_id": "tenant-B", "secret": "x"}


assert get_document("DOC-7", FakeRepo(), {"id": "u42"})["id"] == "DOC-7"
```

The test passes because the mock principal exists and the fake repository returns a document. Yet the SUT **never checks owner/tenant/permission**, allowing user A to read tenant B's data. Supplying a valid fake user never tests authorization.

### Complementary security test layers

| Layer | Cases |
| --- | --- |
| Policy unit | Allow/Deny across principal, action, resource, tenant |
| API integration | Missing token, wrong audience, insufficient permissions |
| DB integration | Real tenant filters / RLS and DB session context |
| End-to-end | User A cannot view B's data across UI, API, exports |
| Audit | Denials and sensitive actions logged properly without leaking secrets |

### Test doubles can accidentally create "bypass" paths

A fake IdP returning `is_admin=True` for every user skips critical test scenarios. Instead, build **security fixtures with explicit identities, roles, and tenants**, test both allowed and denied actors, and verify real token parsing/validation at an appropriate layer.

### "Mocking authorization" differs from "testing authorization"

Writing:

```python
authz = Mock()
authz.is_allowed.return_value = True
```

only tests **how the SUT behaves when permitted**. It proves nothing about whether `is_allowed` computes permissions right. Test the policy engine and enforcement point separately.

### Testing secret handling

Verify more than success responses. Ensure logs, traces, and errors omit passwords, session cookies, refresh tokens, and sensitive personal data beyond policy scope. Mocking the logger to assert `logger.info` was called does not prove **real logs redact sensitive inputs**.

## 37. Performance and the limits of instantaneous dependencies

Mocks normally respond nearly instantaneously. That speeds up logic tests, yet omits **queueing, network round trips, connection pools, cache misses, DB table scans, and resource caps**.

### Arithmetic example

A real request must:

1. Call inventory API: 80 ms.
2. Call payment API: 150 ms.
3. Write to DB: 40 ms.

If executed sequentially ignoring overhead, latency is roughly:

\[
T_{\mathrm{serial}}\approx80+150+40=270\ \mathrm{ms}.
\]

In unit tests with instantaneous mocks, the request takes under 1 ms, yet **that measurement proves nothing** about meeting a p95 target below 100 ms in production.

### Fan-out and tail latency

If a request fans out across 20 shards in parallel, completion time is typically governed by the slowest shard:

\[
T_{\mathrm{fanout}}\approx\max(T_1,\ldots,T_{20})+T_{\mathrm{merge}}.
\]

A fake returning all 20 shards in exactly 10 ms hides tail-latency distributions, shared-resource contention, timeouts, and retries.

### Load testing with suitable engines and datasets

To verify requirements like:

> "At 1,000 requests/s, API p95 under 200 ms, error rate under 0.1%."

define **workload, dataset, caching, hardware/config, duration, and measurement points**. Benchmarking a method against a 10-row fake database is insufficient.

### Simulated latency still differs from reality

Adding `sleep(100ms)` to a stub creates a uniform delay, whereas real networks have **latency distributions, correlation, disconnects, retries, and queueing**. Distributions can be modeled from empirical measurements, yet simulations still require stated assumptions and validation against real telemetry.

### Performance tests must never harm live environments

Load tests carry cost and availability risks; use authorized environments, controlled traffic ramps, and clear abort/rollback criteria. Stay away from unapproved production load testing.

## 38. A test suite can miss entire classes of bugs

If every test only asserts `status=SUCCESS`, we can miss:

- Data integrity after success.
- Absence of side effects on rejection.
- Deduplication on retries.
- Per-object authorization.
- Durability across crashes/restarts.
- Boundary inputs and edge data.
- Failures when dependencies change schemas.
- Time and resource bounds.

### Condition matrix to review

| Aspect | Happy path | Negative / boundary | Race / failure |
| --- | --- | --- | --- |
| Validation | Valid input | Missing/null/wrong type | Concurrent input mutation |
| Authorization | Permitted user | Cross-tenant / unauthorized | Role revoked mid-operation |
| DB | Commit succeeds | Unique/foreign-key violation | Deadlock, crash before/after commit |
| Network | HTTP 200 | 400/401/403/429/500 | Timeout, reset, lost response |
| Broker | Single event | Invalid/duplicate | Out-of-order/rebalance |
| Clock | Within window | Right at boundary | Clock skew/jump/restart |
| UI | Flow completes | Validation errors | Network drop, reload, double submit |

Do not multiply every cell into millions of tests. Apply **risk-based selection**, equivalence partitioning, boundary values, pairwise testing where suitable, and targeted high-risk combinations.

### Centering on invariants

For orders:

\[
\mathrm{confirmedOrders}(sku)\le\mathrm{availableInventory}(sku)
\]

in a non-overbooking sales model per allocated unit, or:

\[
\mathrm{chargeCount}(idempotencyKey)\le1
\]

per transaction intent if the payment system commits to those semantics.

Invariants anchor tests on **what must never break**, rather than merely verifying call sequences.

## 39. Designing tests capable of catching divergence between doubles and reality

A practical verification cycle:

1. **Define contracts:** interfaces, data types, errors, timing/ordering, and observable invariants.
2. **Use doubles for logic tests:** exercise controlled success and failure scenarios.
3. **Verify real adapters:** test serialization, SQL, auth, exception mapping, and transactions.
4. **Verify consumer/provider contracts:** prevent client and stub from sharing misunderstandings.
5. **Test cross-system interactions:** E2E and resilience in safe environments.
6. **Observe production within policy:** telemetry, error reports, and valid data feed back into new test cases.

### Contract parity tests

If both a fake repository and a real repository must obey operations:

```text
save(note)
find(note_id)
delete(note_id)
```

run **the exact same contract test suite** against both the fake and the real adapter to expose divergence within scope. Still, **passing the same parity suite does not grant the fake real DB concurrency/isolation** if the parity suite omits concurrency tests.

### Do not try to simulate every production byte

The goal is not building a complete fake database. Once tests start simulating MVCC, lock managers, WALs, and query planners, simulation cost and bug risk outweigh benefits. Use **real databases in integration tests** for those properties.

### Always state scope limits on conclusions

A strong test summary states:

> "Verified 25 timeout-handling logic scenarios with a gateway stub; 8 contract cases against provider sandbox; 5 DB concurrency scenarios on the real engine. Cross-region network partitions and peak production load were not tested."

That is far more credible than:

> "All mock tests pass, so the system is definitely safe."

## 40. Case study 1: payment timeout after server commit

### Context

A `CheckoutService` initiates payments via an external provider. A user clicks pay, and the network between client and gateway drops. The system risks **retrying the charge with a fresh transaction key**, causing a double charge.

### Business requirement

> One payment intent carries a stable idempotency key. If a prior call's outcome is unknown, the system must retain a reconciliation-needed status rather than assuming failure or creating a new independent transaction.

### A simple port

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PaymentResult:
    status: str  # APPROVED, DECLINED, UNKNOWN
    provider_id: str | None = None


class CheckoutService:
    def __init__(self, gateway, result_store):
        self.gateway = gateway
        self.results = result_store

    def pay(self, order_id: str, amount_minor: int, key: str) -> PaymentResult:
        previous = self.results.find(key)
        if previous is not None:
            return previous

        try:
            result = self.gateway.charge(order_id, amount_minor, key)
        except TimeoutError:
            result = PaymentResult("UNKNOWN")

        self.results.save(key, result)
        return result


class InMemoryPaymentStore:
    def __init__(self):
        self.items = {}

    def find(self, key):
        return self.items.get(key)

    def save(self, key, result):
        self.items[key] = result


class AlwaysTimeoutGateway:
    def charge(self, order_id, amount_minor, key):
        raise TimeoutError()


store = InMemoryPaymentStore()
service = CheckoutService(AlwaysTimeoutGateway(), store)
first = service.pay("O-1", 5000, "KEY-1")
second = service.pay("O-1", 5000, "KEY-1")
assert first.status == "UNKNOWN"
assert second == first
```

### What does this test prove?

With a **sequential** fake store and a gateway that always times out, the second call with the same key sees the stored record and returns `UNKNOWN`. That helps verify state handling.

### What it does not prove

**Important:** the snippet above is **not a production-safe idempotency implementation**:

- Two concurrent requests can both observe `find(key)=None` and both charge.
- An in-memory store loses state on process restart.
- A timeout alone does not reveal whether the gateway committed.
- Real gateways have specific idempotency, lookup, and result semantics.
- Key reuse with a mismatched payload must be handled per contract.
- Transactions, unique constraints, and `IN_PROGRESS` states may be needed to block races.

### Additional test layers needed

| Layer | Scenario | Expectation |
| --- | --- | --- |
| Unit with stub | Charge times out | Result is `UNKNOWN`/`RECONCILING` |
| Unit with spy | Sequential call with same key | Gateway not called a second time within model scope |
| DB integration | Two concurrent requests with same key | Never creates two side effects per protocol |
| Provider contract | Key reuse and status lookup | Matches real provider semantics |
| Failure injection | Commit then drop response | No double charge on retry |
| E2E | User reloads after timeout | Status shown accurately |

### Lesson

A stub raising `TimeoutError` is great for verifying **the SUT does not falsely declare deterministic failure**. Never treat it as proof of end-to-end exactly-once payment processing.

## 41. Case study 2: booking the last ticket and fake databases

### Context

A ticketing site has one seat left. Unit tests use `InMemorySeatRepository`: the first `reserve("S-1")` returns True, the second returns False. All tests pass.

### Deployment risk

In production, two requests hit two application nodes simultaneously and run:

```text
SELECT available FROM seats WHERE id='S-1';
-- both return available=1

-- both confirm the sale
UPDATE seats SET available=0 WHERE id='S-1';
```

The sequential fake masked the race by mutating in-process memory immediately.

### Functional requirement to protect

> For every seat with capacity=1, at most one confirmed order may hold that seat across valid committed states, even under concurrent requests.

### Interaction testing is not enough

A test like:

```python
from unittest.mock import Mock

repository = Mock()
repository.reserve.return_value = True
assert repository.reserve("S-1")
repository.reserve.assert_called_once_with("S-1")
```

proves only that **the mock was configured to return True and was called**. It tests nothing about overselling.

### Better testing strategy

1. **Unit:** verify state logic after the repository reports success or failure.
2. **DB integration:** run two competing transactions on the real engine and assert `confirmedCount <= capacity`.
3. **Fault test:** worker crashes between reserve and event publish; verify state/compensation.
4. **API integration:** test idempotency keys, status codes, and conflict rejections.
5. **Performance:** peak load preserves invariants despite errors and retries.

### Designing the concurrency test

```text
Arrange:
    Real DB containing seat S-1, capacity=1.
    Create two authorized buyer clients.

Act:
    Use a barrier to launch both requests nearly simultaneously.

Assert:
    CONFIRMED orders holding S-1 <= 1.
    Responses returned to each client match DB commit outcome.
    No double charge or duplicate notification on retry.
```

A barrier raises the chance of hitting the race, yet **does not prove all interleavings were explored**. For high risk, combine transaction design reviews, stress testing, and fault injection.

### Lesson

Fake repositories help test **application flows**, yet cannot substitute for **database concurrency semantics** when protecting transactional invariants.

## 42. Case study 3: mocked authentication hiding tenant authorization bugs

### Context

A SaaS platform stores documents for tenant A and tenant B. In unit tests, authentication middleware always returns:

```json
{
  "user_id": "u-42",
  "authenticated": true,
  "role": "admin"
}
```

Tests only verify the API returns `200` when role is admin. Yet the admin role **is not tenant-scoped**, and the repository fetches documents by global ID.

### Production bug

A user in tenant A guesses or receives a document ID belonging to tenant B. The API sees `is_admin=True` and returns tenant B's document.

### Why didn't the mock catch it?

The mock fabricated a **permitted principal per test assumptions**. Tests never asked the right question:

\[
\operatorname{Allow}(subject,action,resource,tenant,context)?
\]

### Testing policies across multiple cases

| Principal | Resource | Action | Expected |
| --- | --- | --- | --- |
| User A, viewer in A | Shared document A | read | ALLOW |
| User A, viewer in A | Document B | read | DENY |
| Admin A | Document B | delete | DENY unless cross-tenant delegation exists |
| Disabled User A | Document A | read | DENY |
| User A with read | Document A | delete | DENY |

### Testing the real API

Route requests through **real authentication middleware and authorization layers** in the test environment using properly configured tokens/test IdP, and verify:

- Token issuer, audience, and lifetime.
- Tenant membership from a trusted source.
- Resource-level permissions.
- Repository queries never return tenant B data.
- Search, export, and caches enforce the exact same scope.

If a test setup bypasses auth completely, maintain a separate **security integration** suite. Never claim "authentication is tested" when auth was mocked out to test only business logic.

### Testing side effects and auditing

For DENIED requests:

```text
Expected:
  response contains no document content
  no unauthorized updates or deletes occur
  audit records actor/action/resource/outcome per policy
  no tokens or session secrets appear in logs
```

### Lesson

Mocked identities help test business logic in isolated units. They **do not replace** testing auth/token validation and object-level authorization at real boundaries.

## 43. Case study 4: learning platform and offline progress synchronization

### Context

A learning platform lets learners complete lessons offline, then upload progress events to the server. A worker aggregates progress from a queue.

In tests, a fake queue delivers each event once, in order. Real learners switching devices or losing connectivity can cause:

- Replayed events.
- Older-version events arriving late.
- Two devices writing progress concurrently.
- Phone clocks differing from server clocks.
- Workers crashing after DB commit yet before ACK.

### A naive fake

```python
class SimpleProgressConsumer:
    def __init__(self):
        self.completed_count = 0

    def on_event(self, event):
        if event["type"] == "LESSON_COMPLETED":
            self.completed_count += 1


consumer = SimpleProgressConsumer()
consumer.on_event({"type": "LESSON_COMPLETED", "event_id": "E-7"})
assert consumer.completed_count == 1
```

The test passes, yet if `E-7` arrives twice, `completed_count=2`. If the requirement counts unique completed lessons, this is a business defect.

### Define semantics before picking doubles

> "For each learner–lesson pair, completed state can transition false→true per course rules; receiving the same event ID again must neither increase completed count nor award duplicate points."

This requirement differs from "increment counter whenever an event arrives."

### Proposed test suite

1. **Unit:** processing the same event ID twice does not duplicate outcomes.
2. **Unit:** two out-of-order versions; verify merge/version rules.
3. **Contract:** event schema includes `event_id`, `learner_id`, `lesson_id`, `version/epoch`, and explicit semantics.
4. **Broker integration:** consumer crash/retry/ACK testing delivery semantics on the chosen broker.
5. **DB integration:** atomic deduplication record + progress update per policy.
6. **E2E:** complete offline on phone, reconnect, continue on laptop; final displayed state matches contract.

### Illustrative data model

```json
{
  "event_id": "E-7",
  "learner_id": "U-42",
  "lesson_id": "L-11",
  "device_epoch": "boot-3",
  "client_sequence": 127,
  "completed": true
}
```

This sample is not a complete protocol for resolving every conflict. Device/sequence identifiers must be authenticated and uniquely scoped; device timestamps do not establish causal order across two separate devices.

### Simulated environments can be overly idealized

If a fake queue is strictly FIFO, a fake clock uses one shared source, and a fake DB has no transaction races, all three hardest aspects of offline sync vanish. **Deliberately inject duplicates, delays, out-of-order events, concurrent updates, and restarts** so tests reflect real behavior.

### Lesson

A test double must serve **an explicitly stated assumption**, never silently erasing distributed-state and network uncertainty.

## 44. Common misconceptions

### "Mock, stub, fake, and spy are complete synonyms"

Not in classic conceptual classification. **Stubs** return canned answers, **fakes** have simplified working implementations, **spies** record interactions, and **mocks** set/verify expectations. Libraries often name everything `Mock`, and one object can serve multiple roles.

### "Test doubles require a framework"

No. A 10-line Python class storing `sent_messages` is a spy; a dictionary-backed repository is a fake. Avoid pulling in heavy libraries when a small, clear hand-written double suffices.

### "Using an object named Mock means the test is mocking interactions"

Not necessarily. Setting only `return_value` uses the object as a **stub**. What the assertions verify decides its role.

### "More mocks automatically mean better tests"

No. Too many mocks can end up **simulating the very logic under test**, leaving the test proving only the author's wiring setup.

### "Every dependency in a unit test must be mocked"

No. Pure functions, value objects, and cheap deterministic domain logic should run with real implementations whenever sensible.

### "Green mock tests prove code calls real services properly"

No. Mocks miss wrong URLs, headers, TLS, schemas, auth, transactions, rate limits, and network issues.

### "Stubbing status=200 means the real provider returns 200"

No. Stubs only emit configured assumptions. Contract/provider tests verify those assumptions.

### "A fake DB with save/find equals a production database"

No. It normally lacks transactions, rollbacks, isolation, indexes, constraints, durability, and concurrency semantics.

### "In-memory SQLite is always equivalent to PostgreSQL"

No. SQL dialects, locking, type handling, collations, and engine semantics differ.

### "Fake repositories can verify zero overbooking in all cases"

No. Sequential tests miss races across concurrent requests/transactions. Verify invariants at real DB/commit protocols.

### "Asserting repo.save was called means data persisted durably"

No. The real call might fail, roll back, get lost on crash, or remain uncommitted.

### "Spies only observe and cannot trigger side effects"

Not by default. A spy wrapper may forward to a real implementation. Inspect how it is configured.

### "Mocks only check method names, not arguments"

No. Mocks/spies routinely capture arguments, call counts, order, and unexpected calls; assert only what belongs to the contract.

### "Asserting every internal call makes tests stronger"

No. It makes tests **brittle** during valid refactoring, discouraging architectural improvements.

### "Patching a class at its definition file is always enough"

Not always. In Python, patch **the name the SUT looks up** at runtime—such as the namespace containing `from ... import ...`.

### "Mock() catches every misspelled method name"

No. A permissive `Mock` creates child mocks for unknown attributes; specs/autospecs constrain interfaces yet still ignore semantics.

### "Autospec serves as a provider contract test"

No. Autospec checks partial method shapes/signatures, not real provider response schemas, side effects, timeouts, or versioning.

### "Anything can be tested with a dummy"

No. Dummies fit unused parameters. When the SUT needs return values or records interactions, a dummy indicates broken setup.

### "A deterministic test is a correct test"

No. A test returning hardcoded stubbed values repeats flawlessly without catching broken business logic.

### "Adding a long enough sleep fixes flakiness"

No. Long sleeps lower failure probability, slow down runs, and mask races without fixing synchronization.

### "CI passing on retry means there is no bug"

No. Passing on retry signals flakiness or environment dependence; investigate rather than treating it as proof.

### "Fake clocks fully simulate real time"

No. They usually omit wall-clock jumps, drift, timezone shifts, leap seconds, and multi-node clock skew.

### "Monotonic timestamps across two servers can be compared directly"

Not by default. Monotonic clocks on separate hosts lack a shared epoch; cross-host deadlines need explicit protocols.

### "A fixed random seed proves cryptographic security"

No. Fixed seeds enable deterministic tests; production IDs/tokens need **CSPRNGs** whenever security matters.

### "Fake filesystems are realistic enough to verify atomic writes"

No. Permissions, crashes, flush/fsync, locking, and path semantics belong to real OS/storage stacks.

### "Running on a temp directory proves file security is covered"

No. Path traversal, symlinks, races, permissions, and platform quirks still require dedicated checks.

### "Rolling back the DB after every test checks post-commit effects"

No. Without real commits, triggers, event publications, and post-commit workflows may never execute as in production.

### "An HTTP stub server verifies all networking behavior"

No. It tests HTTP serialization yet skips DNS, TLS, proxies, network partitions, and real latency.

### "Contract tests only need matching JSON shapes"

No. Commit timing, retries, idempotency, versioning, and error states matter equally.

### "If provider sandbox passes, production is guaranteed identical"

No. Sandboxes differ in config, load, quotas, data, and edge cases; state coverage boundaries and monitor production.

### "Calling an async function means it was awaited and finished"

No. In Python, calling a coroutine only returns a coroutine object. Use `assert_awaited...` for async interaction contracts.

### "Cancellation or timeout definitely undoes server side effects"

No. The server may have already committed; design `UNKNOWN`/reconciliation/idempotency per contract.

### "Queues are strictly FIFO in every case"

No. Brokers may guarantee ordering only within partitions/producers, while redeliveries, retries, and multiple consumers break global order.

### "At-least-once delivery means no duplicates"

The opposite: at-least-once can deliver **the same event multiple times**. Consumers need idempotency or duplicate-safe semantics.

### "Running a concurrency test once proves there is no race"

No. That explores only one or a few schedules; combine invariants, controlled interleavings, stress/model checking, and sound synchronization.

### "Asserting lock.acquire proves no lost updates"

No. Verify the lock covers the entire critical section, all processes share it, and real DB commits preserve invariants.

### "Mocking auth to return admin proves the API is secure"

No. It only fabricates a principal. Test **real authentication, resource/tenant authorization, and enforcement**.

### "100% coverage means every bug is caught"

No. Lines can execute without assertions; mutation tests and invariants often expose missing checks.

### "High mutation score proves the system is completely bug-free"

No. Mutant scope, equivalent mutants, data/environment limits, and integration boundaries remain.

### "p95 under 100 ms with mocks predicts production p95"

No. Mocks strip away network, queues, DBs, CPU contention, and tail latency.

### "Simulated delay=100 ms matches real networks"

No. Real networks have jitter, packet loss, queueing, correlation, and asymmetry.

### "Only E2E tests are needed; skip unit tests"

No. E2E tests are slow and poor at isolating root causes or covering combinatorial logic edges; layers complement one another.

### "Only unit tests are needed; skip integration"

No. Interface shapes, SQL semantics, configuration, auth, and external contracts must be verified at real boundaries.

### "More tests always mean higher confidence"

Not if tests all repeat a false assumption or assert internal method calls. Confidence requires **evidence at the right layer**.

### "A passing test suite proves all bugs are gone"

No. Tests are evidence within **defined scenarios, data, environments, and assumptions**. Knowing that exact scope is what matters.

## 45. Practice exercises

Try solving before checking answers. In every answer, state **what the SUT is, which dependency is replaced, which assertion serves as evidence, and what the test cannot conclude**.

**Exercise 1 — Concepts.** What is a test double? Distinguish it from test data and test environments.

**Exercise 2 — Dummy.** A function takes `logger`, yet the validation branch returns before logging. Which kind of double proves the logger is untouched?

**Exercise 3 — Stub.** A shipping service needs an API returning a 30,000 VND rate. Which double controls that response so you can test the total-price formula?

**Exercise 4 — Fake.** A repository stores users in a dictionary supporting `save/find/delete`. Which kind is closest? Name two real-DB properties it lacks.

**Exercise 5 — Spy.** You want to verify the SUT requested sending an email to the right user with the right body without sending real emails. What structure fits best?

**Exercise 6 — Mock.** You want a test asserting `audit.record("order.cancel", "O-1")` ran exactly once. Are you testing state or interaction?

**Exercise 7 — Library naming.** You configure Python's `Mock()` with `return_value=5` and make no call assertions. Why is its role actually a stub?

**Exercise 8 — Right choice.** `add_tax` computes from two integers. Should you mock multiplication and division? Explain.

**Exercise 9 — State vs. interaction.** Which test survives refactoring from `repo.find()+repo.save()` to a single conditional update: asserting old calls or asserting right post-state? When is asserting call order still worth keeping?

**Exercise 10 — AAA.** Write Arrange–Act–Assert for out-of-stock inventory: `reserve` returns False and emits no event.

**Exercise 11 — Dependency injection.** Why is `CheckoutService(payment_gateway)` easier to test than `CheckoutService` instantiating its own HTTP client to a hardcoded URL?

**Exercise 12 — Port design.** Compare `PaymentPort.charge(order_id, amount)` with passing raw `HttpClient` into every use case. Which reduces HTTP coupling in domain logic?

**Exercise 13 — Patch location.** In Python, `b.py` uses `from a import read_rate`. When testing `b.quote()`, do you usually patch `a.read_rate` or `b.read_rate`? Why?

**Exercise 14 — Permissive mocks.** A mock lets you call `nonexistent_method()` without error. What tightens interface-shape checking?

**Exercise 15 — Over-mocking.** A tax test mocks all of `TaxCalculator` to return the expected tax. Did the test verify the real tax formula?

**Exercise 16 — Stub drift.** Stub JSON has `status`, yet the provider renamed it to `state`. Which tests should catch this drift?

**Exercise 17 — Determinism.** A test flakes because it compares `datetime.now()` against a boundary deadline. How should time be controlled?

**Exercise 18 — Fake clocks.** Does a single fixed fake clock prove cross-server deadlines under clock skew? Why or why not?

**Exercise 19 — Randomness.** Can production session tokens use a fixed-seed PRNG so tests stay deterministic? What is the right approach?

**Exercise 20 — Filesystem.** A test uses `StringIO` to write a CSV report. Does it prove file paths, permissions, filesystem encoding, and fsync work?

**Exercise 21 — Fixtures.** Test B passes only after Test A runs because A inserts a global user. What bug is this, and how do you fix it?

**Exercise 22 — Fake DBs.** Two requests both read `stock=1` and confirm sales. Why do sequential fakes miss this? State the invariant tests must verify.

**Exercise 23 — DB integration.** Why does in-memory SQLite not substitute for production PostgreSQL on transaction isolation and collations?

**Exercise 24 — HTTP stubs.** A method stub returns the right dictionary, yet real HTTP requests send the wrong `Content-Type`. Which test layer catches this better?

**Exercise 25 — Contract semantics.** Two providers both return HTTP 200 + JSON `success=true`. One returns before commit, the other after commit. Why is JSON schema alone insufficient?

**Exercise 26 — Async.** An `AsyncMock` is called, yet the coroutine is never `await`ed. Which assertion verifies the SUT truly awaited the dependency?

**Exercise 27 — Network timeouts.** A client times out after sending a charge. Can it assume the gateway did not deduct money? How should retry logic behave?

**Exercise 28 — Queue duplicates.** A consumer adds 100 points per `E-7` event. If the broker delivers twice, what happens? Propose a way to avoid duplicate side effects.

**Exercise 29 — Out-of-order.** A consumer receives state snapshot version 8 before version 7, then applies version 7 last. What defect occurs?

**Exercise 30 — Concurrency.** A mock test asserts `lock.acquire()` ran once. Does that prove the last ticket will never oversell? What tests should be added?

**Exercise 31 — Fault injection.** A test kills the database while creating an order. List at least four details required for a clear oracle.

**Exercise 32 — Fidelity.** A test environment runs the real DB engine with 10 rows. Is that enough to prove p99 query latency at 10 million rows? Why?

**Exercise 33 — Test pyramid.** A system has rich pure business rules and one external payment provider. How should test layers be distributed by risk rather than raw count?

**Exercise 34 — Flakiness.** A test runs `time.sleep(1)` then checks an event in a queue; it flakes in CI. How do you improve it?

**Exercise 35 — Coverage.** A test calls a function without asserting anything, raising line coverage. What does that prove, and what does it fail to prove?

**Exercise 36 — Mutation.** Changing `amount > 0` to `amount >= 0` leaves all tests green. Which test case is likely missing?

**Exercise 37 — Auth mocks.** Test middleware always returns an admin in tenant A; the API leaks tenant B's document. Beyond valid tokens, what must be tested?

**Exercise 38 — Performance.** A unit test with a 0 ms payment mock measures p95=1 ms. Can that serve as production API p95?

**Exercise 39 — Case study.** For an ordering service, propose one stub test, one spy test, one real-DB test, and one contract/provider test. State what each guarantees.

**Exercise 40 — Synthesis.** Design a test strategy for an offline learning platform: fake clock, fake queue, repository, versions, duplicate/out-of-order data, tenant security, broker/DB integration, and multi-device E2E. Note limits of at least three doubles and how to supply missing evidence.

## 46. Answers and explanations

### Exercise 1 — Test doubles, test data, and environments

A **test double** is a substituted collaborator/dependency in test scope, like `FakeRepository`. **Test data** is input like `{"quantity": 2}`. A **test environment** is the execution context including OS, DB containers, network, config, fixtures, and services. A test environment may contain test doubles, yet not everything in the environment is a double.

### Exercise 2 — Dummy

Use a **dummy**, ideally a **raise-on-use** object, so validation runs while any unexpected logger call fails the test. This proves no logging side effects happen on that branch.

### Exercise 3 — Stub

Use a **shipping-rate stub** returning 30,000 VND for the chosen scenario. The SUT runs real total math, and the test asserts the total. The stub does not prove the live shipping service matches response format or SLA; test adapters/contracts separately.

### Exercise 4 — Fake

That is a **fake repository** because it has a stateful implementation with save/find/delete. It lacks **SQL transactions/rollbacks, concurrent isolation, durability, constraints, and database permissions**. Never rely solely on fakes to prove concurrency invariants.

### Exercise 5 — Spy

Use a **recording notifier/spy** saving `(recipient, message)` pairs. The SUT calls `send`; the test asserts call history and payloads. Because the spy does not send real emails, deliverability via email providers remains untested here.

### Exercise 6 — Interaction

This is an **interaction-based test**. It checks `audit.record` was called **once with two arguments**, without proving the event persisted durably in an audit store. Add integration tests if durability is required.

### Exercise 7 — Mock class acting as a stub

The class name is `Mock`, yet the test only **controls return values** via `return_value=5`. By role, it is a stub. Adding `assert_called_once_with` gives it an additional spy/mock interaction role.

### Exercise 8 — Pure functions

No. Test the **real implementation** of the formula with normal and boundary inputs such as 0, large integers, and rounding cases. Mocking arithmetic replaces the very behavior under test, producing empty tests.

### Exercise 9 — State and refactoring

**Asserting post-state/outcomes** usually survives implementation changes better when semantics stay unchanged. Call-order assertions belong only where ordering is **a contract or safety invariant**, like "never publish success before commit."

### Exercise 10 — Arrange–Act–Assert

```python
class OutOfStock:
    def try_reserve(self, seat_id):
        return False


class RecordingEvents:
    def __init__(self):
        self.events = []

    def send(self, name, payload):
        self.events.append((name, payload))


def reserve(seat_id, stock, events):
    if not stock.try_reserve(seat_id):
        return False
    events.send("seat.reserved", seat_id)
    return True


# Arrange
stock = OutOfStock()
events = RecordingEvents()
# Act
result = reserve("S-1", stock, events)
# Assert
assert result is False
assert events.events == []
```

What is proved: **given a stock stub returning False**, code emits no event. Real stock concurrency remains unproved.

### Exercise 11 — Dependency injection

Injection lets tests **pass a gateway stub/mock** instead of calling external URLs. It also separates **business rules** from the HTTP adapter, allowing fast error and state tests offline. The real adapter still needs its own tests.

### Exercise 12 — Domain-level ports

`PaymentPort.charge` or `authorize` expresses **business meaning**, shielding domain logic from HTTP headers, URLs, JSON, and retries. Raw `HttpClient` belongs in adapters; threading it through every use case couples tests to protocol details.

### Exercise 13 — Patching namespaces

Typically patch **`b.read_rate`**, because `b.quote` looks up the name imported into `b`'s namespace. Patching `a.read_rate` after `b` imported it may miss the reference the SUT actually calls. Always check how real code imports and looks up symbols.

### Exercise 14 — Spec/autospec

Use `spec`, `spec_set`, or `create_autospec` per library APIs to forbid invalid methods/attributes and enforce signatures. Even so, that **does not verify** business semantics of real implementations.

### Exercise 15 — Over-mocking

**No.** Stubbing `TaxCalculator` to return a canned number tests only that the SUT consumes that number or calls the method. Test the real tax formula on boundary and rounding inputs, plus integration where required.

### Exercise 16 — Contract drift

**Consumer/provider contract tests** and **adapter integration tests** should catch missing `status` or changed semantics. Update stubs from verified contracts rather than blindly editing tests to pass.

### Exercise 17 — Fixed clocks

Inject a **fake/fixed clock** with an explicit timestamp; advance across the boundary by one small unit and assert before/at/after the deadline. Never use `sleep` to wait a full day. Always document timezone and clock type.

### Exercise 18 — Clock skew

**No.** A single shared fake clock hides drift between A and B. For distributed deadlines, give **each node its own clock** with controlled offset/drift plus message delays, paired with protocol-appropriate integration/fault tests.

### Exercise 19 — Cryptographic randomness

**No.** Fixed seeds fit **test doubles for logic**, never production CSPRNGs for session tokens. Production adapters must use cryptographically secure randomness, verified for proper API use and secret lifecycle rules.

### Exercise 20 — StringIO

**No.** `StringIO` verifies in-memory character formatting, not permissions, path resolution, filesystem encoding limits, atomicity, or fsync/durability. Add temp-directory/filesystem integration and OS/storage checks as needed.

### Exercise 21 — Unisolated fixtures

This is **test order dependency / shared mutable state**. Every test must create its own data and clean up or isolate DB fixtures. Verify by running tests standalone, in reversed order, and in parallel where permitted.

### Exercise 22 — Inventory race

Sequential fakes never reproduce **two requests reading the same stock before writing**. Check:

\[
\mathrm{confirmed}(seat)\le\mathrm{capacity}(seat)
\]

at the real DB commit boundary with competing transactions, using conditional updates/proper transaction semantics. Logic-only unit tests cannot suffice.

### Exercise 23 — Different database engines

SQLite and PostgreSQL differ in **SQL dialect, collations, type affinity, locking, and isolation**. Include at least one integration tier running a **production-like engine/config** for critical guarantees. SQLite remains useful for well-scoped checks.

### Exercise 24 — HTTP boundary

An **HTTP integration test with a stub server** or contract test verifies methods, URLs, `Content-Type`, and JSON serialization. Method stubs returning dictionaries bypass HTTP protocol mechanics completely.

### Exercise 25 — Commit semantics

Matching JSON schemas do not clarify whether `success=true` means **accepted, queued, or committed**. Consumers need contracts covering **effective timing, idempotency, retry/lookup, and event ordering**, backed by semantic provider verification.

### Exercise 26 — Async await

Use:

```python
api.fetch_profile.assert_awaited_once_with("u-42")
```

with `AsyncMock`. `assert_called_once_with` only proves the coroutine was created/called, not awaited.

### Exercise 27 — Ambiguous timeouts

**No.** The server may have charged and lost the response. Use a **stable idempotency key**, `UNKNOWN/RECONCILING` status, reconciliation lookup, and matching provider contracts. Never blindly retry with a fresh key.

### Exercise 28 — Duplicate events

Without deduplication, two deliveries award **200 points**. Store processed event IDs alongside business updates **in the same transaction** so replays do not re-apply effects. Also specify retention, ID uniqueness, and non-DB side effects.

### Exercise 29 — Version rollback

Snapshot v7 arriving after v8 can **overwrite newer state with stale data**. Consumers need version/ordering checks and atomic conditional updates rather than trusting arrival order.

### Exercise 30 — Lock mocks

**No.** Calling `lock.acquire` does not prove the lock guards data across all nodes and interleavings. Add **DB integration/concurrency tests** where two requests race for one seat, asserting at most one confirmed order and zero double charges.

### Exercise 31 — Fault injection oracles

At minimum specify:

1. **Exact moment** DB stops (before, during, or after commit).
2. **Initial state** and data to protect.
3. **Permitted outcomes** (rollback, success, unknown).
4. **Post-recovery invariants** (no lost confirmed orders, no duplicates).
5. **Recovery time bounds** and measurement method.
6. **Cleanup/restoration** of the test environment.

Without an oracle, killing the DB is just fault generation, not a decisive test.

### Exercise 32 — Fidelity and data scale

**No.** Even on the real engine, 10 rows misrepresent query plans, index selectivity, data skew, cache misses, and I/O at 10 million rows. Measure p99 under representative workloads/datasets while keeping unit/integration tests for logic.

### Exercise 33 — Risk-based allocation

Write abundant **unit/property tests** for pure rules and edge cases; use stubs for payment API failure branches; run **contract/sandbox tests** for idempotency/status semantics; run **DB integration** for transactions/concurrency; run targeted E2E for real checkout flows. Adjust ratios by risk/cost rather than rigid pyramid quotas.

### Exercise 34 — Flaky sleeps

Wait on an **observable condition** with an explicit deadline, using synchronization signals, reliable test hooks, or virtual schedulers for timeout logic. Isolate queue data, clean up properly, and dump state on failure. Never mask races with retries or long sleeps.

### Exercise 35 — Coverage

It proves only that **lines executed** during the test. It proves neither formula, output, nor postcondition correctness because the test lacks assertions. Add output assertions plus negative and boundary cases.

### Exercise 36 — Mutation

`amount=0` is likely missing. If requirements forbid zero, a boundary test at 0 must kill the `>=` mutant. Check for equivalent mutants when zero is disallowed or already blocked upstream.

### Exercise 37 — Auth and tenants

Verify **object-level authorization**: admin in tenant A must not automatically access tenant B's documents. Test token validation, tenant membership, policy enforcement points, and scoped queries in integration, adding list/export/negative cases. Mocked admin principals do not test security.

### Exercise 38 — Mocked latency

**No.** Timings from mocked unit tests exclude networking, DBs, queues, contention, and tail latency. Production p95 must be measured under **representative workloads, datasets, environments, and measurement points**.

### Exercise 39 — Four layers for orders

Example:

- **Stub:** gateway returns `DECLINED` → SUT keeps order unpaid and emits no success event.
- **Spy:** records notification requests → triggered only after order reaches qualifying state.
- **Real DB:** two concurrent requests sharing an idempotency key → never create two orders/charge instructions within transaction bounds.
- **Provider contract:** verifies error schemas, callback/order statuses, and key-reuse semantics against real gateway contracts/sandboxes.

Each layer contributes distinct evidence; stub tests cannot prove transaction or provider semantics.

### Exercise 40 — Strategy for offline learning platform

One solution:

1. **Unit with fake clock:** test course expiry, sync deadlines, and time boundaries. Limit: omits cross-device drift/UTC offsets.
2. **Unit with fake queue:** inject duplicate and out-of-order events deliberately to test deduplication and merge/version policies. Limit: omits broker ACKs, partitions, and consumer crashes.
3. **Unit with fake repository:** verify state transitions `NOT_STARTED→IN_PROGRESS→COMPLETED`. Limit: omits DB transactions, isolation, and durability.
4. **Security policy tests:** users outside tenant/course cannot view or update progress; test trusted principals and revoked permissions.
5. **DB integration:** store deduplication records + progress atomically with transactions/unique constraints; test concurrency.
6. **Broker integration:** test redelivery, post-processing ACKs, and rebalances/restarts on the real broker.
7. **Contract tests:** event schema with explicit IDs, learner, lesson, version/epoch, and semantics.
8. **Multi-device E2E:** complete offline, reconnect, resolve two-device conflicts, and display final state per contract over flaky networks.

When reporting, document **which test uses which doubles, which assumptions stay unverified, and which layer supplies missing evidence**.

**Exercise summary:** Test doubles enable fast, controlled scenarios, yet **every conclusion has boundaries**. Compare expectations against requirements, verify real boundaries, and deliberately test what simple doubles strip out: concurrency, network faults, uncertain state, authorization, and real data.

## 47. Checklist for choosing test doubles and safeguarding test reliability

A strong test is not one packed with mocks, but one with **the right goal, a clear oracle, and transparent assumptions**.

### A. Questions before introducing a double

1. **What is the SUT?** Function, class, API, service, or whole system?
2. **Which requirement is under test?** Is there an explicit functional/quality requirement or invariant?
3. **Does the dependency have side effects?** Network, DB, email, payment, filesystem?
4. **Is the dependency deterministic and cheap?** If so, why not use the real implementation?
5. **Does the test need to control outputs or observe interactions?** Pick stub/fake/spy/mock per role.
6. **Is a stateful fake really needed?** If one response suffices, a stub is simpler.
7. **Should a dummy never be called?** Should it be raise-on-use?
8. **Is the mock overly permissive?** Are spec/autospec needed?
9. **Are we mocking the domain logic under test?** If yes, the test may prove nothing.
10. **Do assertions check contracts or implementation?** Will valid refactoring break the test?

### B. Architecture and dependency injection

11. **Are there clear seams at side-effect boundaries?**
12. **Do ports express business concepts instead of raw HTTP?**
13. **Are unnecessary classes/interfaces avoided for pure functions?**
14. **Do patches target the exact namespace the SUT looks up?**
15. **Is there any risk a mis-scoped patch hits real networks or payments?**
16. **Are production secrets absent from test fixtures and CI?**
17. **Could a spy wrapper accidentally run real side effects?**
18. **Are async calls/awaits checked with the right assertions?**

### C. Accuracy of stubs and fakes

19. **Do stubbed responses come from verified contracts rather than guesses?**
20. **Are missing fields, nulls, wrong types, large numbers, and unknown enums tested?**
21. **Are realistic error codes and error bodies tested?**
22. **Do stateful fakes reset cleanly between tests?**
23. **Are shared contract tests run against both fakes and real adapters where sensible?**
24. **Are semantics omitted by fakes explicitly documented?**
25. **Do pure unit tests without fakes verify real formulas and invariants?**

### D. Networks, time, concurrency, and data

26. **Are timeouts handled as UNKNOWN when outcomes remain uncertain?**
27. **Is "response lost after server commit" covered?**
28. **Do retries preserve idempotency keys and respect contract budgets?**
29. **Do fake queues get tested with duplicate and out-of-order deliveries?**
30. **Are consumer crashes between DB commit and broker ACK tested?**
31. **Do fake clocks exercise exact time boundaries?**
32. **Are wall-clock timestamps distinguished from monotonic deadlines?**
33. **Is cross-node clock skew included in the failure model?**
34. **Do DB tests run on real engines/transactions/isolation where needed?**
35. **Are concurrency races tested with two writers reading the same initial state?**
36. **Are invariants asserted on post-commit state?**
37. **Are rollbacks, deadlocks, or network partitions tested per risk?**
38. **Do filesystem tests cover permissions, paths, and durability/cleanup within scope?**

### E. Security, performance, and operations

39. **Does mocked auth leave token/audience/expiry checks uncovered?**
40. **Are deny cases tested for subject/action/resource/tenant authorization?**
41. **Are logs tested not to leak tokens, passwords, or sensitive PII?**
42. **Do performance tests use representative workloads and datasets?**
43. **Is unit mock latency kept clearly separate from end-to-end latency?**
44. **Are dependency outages and recovery flows tested?**
45. **Are flake rates measured and investigated rather than hidden by CI retries?**
46. **Is observability/telemetry tested to ensure diagnosability on production failure?**

### F. Reporting and development workflow

47. **Does each test name state the scenario and expected behavior?**
48. **Is Arrange–Act–Assert or an equally clear structure used?**
49. **Are positive, negative, boundary, and failure cases balanced by risk?**
50. **Is there traceability from requirements to unit/integration/contract/E2E tests?**
51. **Will CI catch contract drift when a provider changes?**
52. **During refactoring, do tests preserve contracts instead of freezing method internals?**
53. **Are simulation limits and untested properties documented?**
54. **Are critical boundaries backed by sufficient real-implementation tests?**
55. **Is there a plan to raise fidelity when production incidents or wrong assumptions arise?**
56. **Do test reports avoid overclaiming from a single passing suite?**

### Quick selection table

| Test question | Suitable tool | Complementary evidence needed |
| --- | --- | --- |
| Given rate X from price provider, what does domain compute? | Stub + real domain | Provider contract and data edge cases |
| Are notifications queued for the right user? | Recording spy | Email/SMS adapter integration |
| Does this path call the gateway once? | Mock/spy | Idempotency and concurrent/provider tests |
| Can workflow units save and read objects? | Fake repository | DB transaction/migration tests |
| Do unique constraints hold under contention? | Real DB integration | Failure/stress scenarios |
| Are missing or wrong-audience tokens rejected? | API auth integration | Security policy review/E2E |
| Does p95 hold under peak workload? | Load test on realistic stack | Production monitoring and metrics |
| Are clock deadlines accurate at boundaries? | Fixed/fake clock | Skew/timezone/cross-host tests |
| Are duplicates blocked on broker redelivery? | Fake queue injecting duplicates | Broker + DB integration |
| Are real CSV/files written properly? | Real temp directory | OS/permission/durability tests |

### Template for documenting a test's scope

```text
Test ID:
Requirement / invariant:
SUT:
Replaced dependency:
Double type and configured behavior:
Input / initial state:
Act / trigger:
Expected output / state / interaction:
Injected faults / conditions:
Scope of conclusions:
What is not simulated:
Compensating integration/contract/E2E tests:
```

This template does not require turning every unit test into lengthy paperwork. For **high-stakes or easily misinterpreted tests**, explicitly recording assumptions greatly aids reviews and debugging.

## 48. Glossary, synthesis diagram, and closing principles

### Glossary

| Term | Brief meaning |
| --- | --- |
| **SUT (System Under Test)** | Unit or system currently being verified |
| **Collaborator / dependency** | Component invoked or relied upon by the SUT |
| **Test double** | Substitute replacing a dependency within test scope |
| **Dummy** | Object passed solely to fill parameters; unused in scenario |
| **Stub** | Dependency returning predetermined answers/outcomes |
| **Fake** | Simplified working implementation, such as an in-memory repository |
| **Spy** | Records calls and interaction data for post-execution inspection |
| **Mock** | Object holding interaction expectations and verification logic |
| **State-based test** | Verifies observable outputs and post-execution state |
| **Interaction-based test** | Verifies calls, arguments, order/counts when part of the contract |
| **Seam** | Substitution or control point enabling testing |
| **Dependency injection** | Supplying dependencies externally rather than hardcoding them |
| **Port / adapter** | Business interface vs. infrastructure-connecting implementation |
| **Monkey patch / patch** | Swapping names/attributes at runtime within test scope |
| **Spec / autospec** | Library mechanisms restricting mock shapes and signatures |
| **Fixture** | Setup/teardown data and environment for tests |
| **Deterministic test** | Test producing repeatable results under defined conditions |
| **Flaky test** | Test alternating pass/fail without relevant code changes |
| **Fake clock / virtual time** | Controllable time source inside tests |
| **Contract test** | Verifies consumer/provider compatibility against agreements |
| **Unit / integration / E2E** | Small logic / real component interactions / full-system flows |
| **Test oracle** | Basis deciding pass vs. fail for test outcomes |
| **Fault injection** | Deliberately introducing faults/adverse conditions to test behavior |
| **Idempotency** | Repeating an identical operation/intent causes no extra side effects per contract |
| **TOCTOU / race condition** | State changing between check and use / output depending on execution order |
| **Transaction isolation** | Extent to which concurrent transactions see or affect one another |
| **At-least-once delivery** | Messages delivered >= 1 time under protocol assumptions, allowing duplicates |
| **Out-of-order delivery** | Messages/events arriving or applying outside expected sequence |
| **Fidelity** | Degree to which a test environment reflects specific real-system traits |
| **Coverage** | Share of code/branches or requirements touched by tests under a metric |
| **Mutation testing** | Small code edits testing whether the suite detects discrepancies |
| **False positive test result** | Test passes even though the product violates what was meant to be checked |
| **False negative / brittle test** | Test fails due to non-contract details or broken test conditions |
| **Regression test** | Test guarding confirmed behavior against regressions |

### End-to-end synthesis diagram

```mermaid
flowchart TD
    R["Requirement / invariant"] --> S["Choose SUT and boundary"]
    S --> D{"Needs dependency double?"}
    D -- "Pure/cheap/deterministic" --> REAL["Use real implementation"]
    D -- "Side effects/external/uncontrollable" --> DOUBLE["Use dummy/stub/fake/spy/mock"]
    REAL --> UNIT["Unit / component evidence"]
    DOUBLE --> UNIT
    UNIT --> L["Document scope and assumptions"]
    L --> INT["DB / HTTP / broker integration"]
    INT --> CON["Contract/provider verification"]
    CON --> E2E["E2E + performance + fault injection"]
    E2E --> V["Evaluate requirements under real conditions"]
    V --> F["Feedback to update tests / doubles"]
    F --> R
```

### Five core principles

1. **Pick doubles by the question under test, not class names.** Stubs answer, fakes behave, spies record, mocks assert expectations; one object can play multiple roles.
2. **Exercise real domain logic whenever possible.** Never mock the very algorithm or formula a test is meant to verify.
3. **Keep tests isolated with clear oracles.** Fake clocks, fixtures, and dependency injection make tests deterministic, yet determinism alone never guarantees correctness.
4. **State simulation boundaries explicitly.** Fake DBs do not replace transaction isolation, HTTP stubs do not replace real providers, fake queues do not replace broker delivery, and mocked auth does not test authorization.
5. **Layer evidence to build confidence.** Unit, integration, contract, E2E, concurrency, performance, and fault-injection tests complement each other; bind every claim to the scope actually measured.

### Closing note

Test doubles are powerful tools in **testing and debugging** because they turn hard-to-create edge cases into controllable inputs and speed up fault localization. Yet every substitute strips away real-system traits: latency, network failures, external schemas, permissions, transactions, concurrency, crashes, and distributed state.

A trustworthy test suite never stops at asking "was the mock called right?". It asks further: **"which business behavior was proved, which assumptions did we invent ourselves, and which test layer will catch wrong assumptions?"** Asking those questions connects algorithms, data structures, operating systems, networks, databases, and programming into a verifiable engineering workflow.

Use test doubles to **control scenarios**, use real implementations to **verify critical boundaries**, and report test results alongside **the limits of simulated environments**. That is how a green suite earns **evidence-backed confidence**, rather than a false sense of security.
