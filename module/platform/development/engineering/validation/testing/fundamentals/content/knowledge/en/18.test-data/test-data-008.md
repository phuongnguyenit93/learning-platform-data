# Fixed Data, Generated Data, and Reproducibility

A team testing a ticketing service runs payment tests on a tester's machine and gets passing results. When the CI pipeline runs the same tests, some runs fail because the booking already exists, the promo code ran out of uses, or two tests share one account. The team turns on random data generation to avoid collisions, yet when a run exposes a currency-rounding bug, they cannot reproduce it because they did not save the seed or generated values.

This situation illustrates how test data directly affects result reliability. Fixed data keeps critical cases controlled and produces clear expectations. Generated data produces diverse variants, reduces manual prep work, and tests combinations hard to enumerate by hand. However, if data changes uncontrollably or cannot be reproduced, tests turn flaky and defects become hard to investigate.

This lesson belongs to the **Test Data** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It focuses on choosing between fixed and generated data and designing for test reproducibility. Learners will combine fixtures, factories, seeds, generators, synthetic data, resets, and run metadata to craft purposeful, safe, and repeatable data.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the role of test data in relation to test objectives, expected results, and reproducibility.
2. Distinguish fixed data, generated data, random data, and synthetic data.
3. Select a data strategy based on test type, risk, run frequency, and reproducibility needs.
4. Design fixtures and factories to establish consistent business states.
5. Use seeds and metadata to reproduce generated data.
6. Combine typical data, boundary data, edge/unusual data, and high-volume data.
7. Isolate data across tests, support parallel execution, and perform safe cleanup.
8. Protect personal data, secrets, and business data when preparing test environments.
9. Investigate failures by saving inputs, seeds, generator versions, initial states, and environments.
10. Evaluate when to use fixed datasets, when to generate data, and how to combine both approaches.

## 2. Why Does Test Data Matter?

**Test data** consists of values, records, files, events, or states used to set up and execute a test. Data can be direct inputs, reference data, pre-stored system records, or runtime-generated records.

Data determines which branches execute and whether a test can distinguish correct behavior from defective behavior. A test case with a valid expected result whose data fails to trigger the target condition can still pass without providing useful evidence.

For example, suppose the objective is verifying a discount code does not apply to shipping fees. If the shipping fee is 0, both the right formula and a buggy formula yield the same total. That data fails to discriminate between implementations. A positive shipping fee exposes the discrepancy.

### 2.1. Data Must Serve the Test Objective

Before preparing data, answer:

- Which behavior, rule, or risk needs verification?
- What initial state must exist?
- Which values expose the difference between correct and buggy behavior?
- Where is the expected result computed or verified from?
- Must data exist before the test or be created during the test?
- Can data be reused or must it be unique per run?
- Is there sensitive data or risk of unintended side effects?
- After completion, should data be retained, reset, or deleted?

Never create data first and try to fit tests to it afterward. Starting from test conditions and expected results prevents redundant, missing, or non-discriminating data.

### 2.2. Attributes of Good Test Data

| Attribute | Meaning |
|---|---|
| **Relevant** | Triggers the exact condition under test |
| **Valid for purpose** | Meets domain constraints when testing happy paths |
| **Discriminating** | Makes right and wrong behavior yield different results |
| **Reproducible** | Can recreate the same state/data when needed |
| **Isolated** | Unaffected unexpectedly by other tests or users |
| **Safe** | Never triggers real transactions, leaks secrets, or touches out-of-scope data |
| **Traceable** | Clear origin, owning test/run, and creation method |
| **Maintainable** | Updatable alongside schemas and product rules |

Not all data requires every attribute at the same level. Exploratory tests may use flexible data, yet once a defect is found, sufficient data and conditions must be saved for reproduction.

## 3. Distinguishing Data Categories

Terms like "fixed," "generated," "random," and "synthetic" describe different dimensions. One dataset can simultaneously be generated, synthetic, and reproducible via a seed.

| Type | Description | Example |
|---|---|---|
| **Fixed/static test data** | Predefined, version-controlled values or fixtures | `ACTIVE` account, `PENDING` booking, known invoice total |
| **Generated test data** | Data produced via code, factories, generators, or scripts | Create 500 customers with valid addresses and orders |
| **Randomized data** | Data chosen or mutated via randomness | Generate random Unicode strings, amounts, or statuses |
| **Seeded random data** | Random data using a seed for reproducibility | Generator with seed `84721` produces the same input sequence |
| **Synthetic data** | Artificial data not directly representing real personal records | Mock customer with test name, email, and transactions |
| **Masked/anonymized data** | Data derived from real data and transformed per approved methods | Production dataset stripped/masked of identifying info |
| **Production-like data** | Data mirroring production structure/distribution, not necessarily real records | Synthetic dataset matching monthly order distributions |

### 3.1. Fixed Test Data

Fixed data consists of pre-prepared values or fixtures with clear names/IDs reused across controlled runs.

Examples:

- `customer_active_01`: active customer.
- `customer_locked_01`: locked customer.
- `booking_pending_01`: unpaid booking.
- `booking_paid_01`: paid booking.
- `coupon_limit_reached`: exhausted promo code.
- `price_rounding_case_01`: dataset for verifying rounding.

Advantages:

- Expectations are easy to compute and review.
- Results are easy to reproduce.
- Fits critical regression tests.
- Suits boundary scenarios, special states, and historical defects.
- Easy to explain to testers and business analysts.

Limitations:

- Can lack variety when only a few datasets exist.
- Easily shared and mutated across tests.
- Can go stale when schemas or business rules change.
- May not represent real data volumes/distributions.
- Parallel tests may contend over the same record.

### 3.2. Generated Test Data

Generated data is created during preparation or execution via factories, builders, fixtures, scripts, generators, or dedicated tools.

Examples:

- Generate 10,000 bookings with a specific status distribution.
- Create fresh accounts for every test run.
- Generate mock addresses, names, emails, and phone numbers.
- Create multiple line items with varying quantities and prices.
- Generate events in controlled order or timing.

Advantages:

- Generates large volumes and many variants.
- Reduces dependence on shared data.
- Easily crafts data in needed states/relations.
- Creates isolated data per test for parallel runs.
- Covers cases tedious to enumerate manually.

Limitations:

- Generators can produce invalid or unrepresentative data.
- Without saved seeds/inputs, bugs are hard to reproduce.
- Complex factories can obscure preconditions.
- Generated data lacking clear oracles reduces tests to "does not crash" checks.
- Generator outputs may shift when library versions upgrade.

### 3.3. Random Data and Seeded Data

Randomness helps explore diverse combinations, yet each run can produce different inputs. A **seed** initializes the pseudo-random number generator. Given the same algorithm, generator version, and seed, the sequence is typically reproducible.

Example:

~~~python
import random

def generate_amounts(seed: int, count: int) -> list[int]:
    rng = random.Random(seed)
    return [rng.randint(1, 2_000_000) for _ in range(count)]

first = generate_amounts(seed=84721, count=5)
second = generate_amounts(seed=84721, count=5)

assert first == second
~~~

A seed alone fails to reproduce if:

- The generator algorithm or library version changed.
- The call order of random functions changed.
- Multiple workers share one random generator.
- Other random sources (clock, UUIDs, external systems) go uncontrolled.
- Data depends on environment state or processing order.

Thus, when a test fails, save the seed along with code/generator versions, actual inputs, and run metadata.

### 3.4. Synthetic Data and Anonymized Data

**Synthetic data** is created artificially for testing, modeling business structure and distributions without copying real personal records.

**Masked/anonymized data** can originate from transformed real data. Replacing names or emails does not guarantee anonymity: combined fields, IDs, timestamps, and rare values can still identify a person.

Prefer synthetic data whenever possible. When production-sourced data is required, follow organizational policy, access controls, approved transformation procedures, and re-identification risk assessments. Never copy sensitive data into test environments merely for convenience.

## 4. When to Use Fixed Data?

Fixed data fits when verifying stable, meaningful scenarios with predetermined expected results.

### 4.1. Suitable Situations

- Smoke tests and critical regression tests.
- Known boundary values.
- Special business states.
- Calculation rules needing exact expected results.
- Permission checks across defined roles and owners.
- Reproducing past defects.
- Reference/golden datasets.
- Verifying migrations or backward compatibility with legacy data.

### 4.2. Ticket-Booking Fixture Set Example

| Fixture ID | State | Purpose |
|---|---|---|
| `customer_active` | `ACTIVE` | Normal customer flow |
| `customer_locked` | `LOCKED` | Verify access denial |
| `trip_with_seats` | Seats available | Successful booking flow |
| `trip_last_seat` | Exactly one seat left | Verify resource contention |
| `booking_pending` | `PENDING` | Payment or expiration |
| `booking_paid` | `PAID` | Verify cancel/refund per policy |
| `coupon_valid` | Active | Verify discount |
| `coupon_exhausted` | Out of uses | Verify code rejection |

Fixtures need reset mechanisms. If one test turns `trip_last_seat` into sold out, subsequent tests must not assume one seat remains unless restored.

### 4.3. Benefits of Named Fixtures

Names expressing state and purpose improve test readability:

~~~python
def test_locked_customer_cannot_login(api_client, customer_locked):
    response = api_client.login(
        customer_locked.username,
        customer_locked.test_password,
    )

    assert response.status_code == 403
    assert response.access_token is None
~~~

The name `customer_locked` expresses preconditions far better than an opaque ID like `user_4821`. Still, fixtures must verify the `LOCKED` state, and expected status codes must come from the real contract.

### 4.4. Managing Fixture Changes

When rules or schemas change:

1. Identify which tests consume the fixture.
2. Verify the fixture still reflects valid business state.
3. Update fixture and test basis together when needed.
4. Re-run affected tests.
5. Version reference datasets when comparability must be preserved.

Never silently tweak a shared fixture to make one test pass; doing so can break preconditions of many other tests.

## 5. When to Use Generated Data?

Generated data fits when needing many variants, large volumes, unique IDs, or complex states.

### 5.1. Suitable Situations

- Performance/load/volume testing.
- Testing wide input combinations.
- Generating isolated data per test run.
- Property-based testing or controlled fuzzing.
- Generating data for parallel runs.
- Creating large strings, files, or payloads.
- Building many-to-many relations or data graphs.
- Simulating transaction histories and state distributions.

### 5.2. Data Factories

A **factory** is a function or object creating data from a valid default structure while permitting overrides for fields under test.

~~~python
from dataclasses import dataclass
from uuid import uuid4

@dataclass
class Customer:
    customer_id: str
    email: str
    status: str

def customer_factory(**overrides):
    data = {
        "customer_id": f"test-{uuid4()}",
        "email": f"{uuid4()}@example.test",
        "status": "ACTIVE",
    }
    data.update(overrides)
    return Customer(**data)

active_customer = customer_factory()
locked_customer = customer_factory(status="LOCKED")
~~~

Factories reduce setup duplication. Ensure defaults conform to the contract and cause no external side effects. The `example.test` domain here is reserved for testing; real systems must follow appropriate address and email rules.

### 5.3. Builders for Complex States

For objects with multiple relationships, builders express intended state clearly:

~~~python
booking = (
    BookingBuilder()
    .for_customer(customer)
    .for_trip(trip_with_seats)
    .with_status("PENDING")
    .with_total(750_000)
    .build()
)
~~~

This is illustrative pseudocode. Builders should make relationships and invariants explicit. Avoid `create_everything()` helpers that silently spawn extra entities, send emails, or call payment sandboxes behind the test author's back.

### 5.4. High-Volume Data Generators

Performance tests typically demand far more data than manual fixtures provide. Generators must control:

- Record counts.
- State and value distributions.
- Foreign-key relationships.
- Rate of rare/boundary data.
- Payload sizes.
- ID uniqueness.
- Generation speed and cleanup strategy.

A dataset with one million identical-state records can be unrepresentative. Distributions must reflect the workload and performance questions under evaluation.

## 6. Combining Fixed Data and Generated Data

In practice, the most effective strategy is **hybrid**: use fixed fixtures for critical states and expectations, then generate auxiliary values or high volumes under controlled rules.

### 6.1. Hybrid Example

Objective: verify a promo code applies only to merchandise subtotal, excluding shipping fees.

Fixed part:

- Code `SAVE10` with 10% off, capped at 100,000 VND.
- Positive shipping fee.
- Expected result calculated independently.

Generated part:

- Multiple merchandise subtotals.
- Multiple shipping fee amounts.
- Varying line-item counts.
- Values near the discount cap.

This gives the test a crisp oracle while exercising wide combinations.

### 6.2. Hybrid Data Generation Code Example

~~~python
from random import Random

def price_cases(seed: int, count: int):
    rng = Random(seed)
    for _ in range(count):
        item_amount = rng.randint(10_000, 3_000_000)
        shipping_fee = rng.randint(1_000, 100_000)
        yield {
            "item_amount": item_amount,
            "shipping_fee": shipping_fee,
        }

def expected_total(item_amount: int, shipping_fee: int) -> int:
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee
~~~

Values are generated from a seed, while expectations come from an independent formula. In real systems, the formula must match approved rules and exact rounding modes.

### 6.3. Never Derive Expected Results from Actual Output

If a test invokes the application to calculate the total and uses that output as the expected result, it cannot catch calculation defects. Expected results must come from an independent oracle: approved formulas, reference tables, invariants, or a verified reference implementation.

For complex systems lacking simple closed-form expectations, check properties/invariants, cross-result relations, or cross-check against a trusted reference source.

## 7. Seeds and Reproducibility of Random Data

Random data explores many combinations, yet must be engineered so discovered bugs remain reproducible.

### 7.1. What Is a Seed?

A seed initializes a pseudo-random generator. Given the same algorithm and call sequence, a seed reproduces the same result stream.

Example:

~~~python
import random

def generate_test_input(seed: int):
    rng = random.Random(seed)
    return {
        "quantity": rng.randint(1, 99),
        "unit_price": rng.randint(1_000, 500_000),
        "coupon_percent": rng.choice([0, 5, 10, 15]),
    }

print(generate_test_input(84721))
~~~

When a failure surfaces under seed `84721`, re-running with that seed under the same version and config regenerates the same input.

### 7.2. Why Saving Only the Seed Is Sometimes Insufficient

Outputs can change if:

- Random or data-generator libraries are upgraded.
- Random call ordering shifts.
- Parallel tests share a generator.
- Generators add or remove a random call.
- Part of the data reads from clocks or UUIDs.
- Data depends on database state or processing order.

Therefore, when a test fails, save the **actual generated input** alongside the seed. The seed reproduces generation; the input serves as direct evidence of what was executed.

### 7.3. Metadata to Save

| Metadata | Why Needed |
|---|---|
| Test ID and run ID | Identify case and execution |
| Seed | Reproduce random sequence |
| Generator version/commit | Know generation algorithm |
| Input snapshot or artifact reference | Restore exact used values |
| Application build/version | Know system version tested |
| Environment/config | Recreate conditions |
| Dataset/fixture version | Know reference data |
| Clock/timezone | Reproduce time scenarios |
| Dependency/service versions | Identify external variation sources |
| Execution order/concurrency | Reproduce interactions and races |

Never log real passwords, access tokens, private keys, or personal data in metadata. Reference safe secret fixtures instead of actual secret values.

### 7.4. Saving Failing Inputs

When a generator exposes a defect:

1. Save seed and generator version.
2. Save the actual failing input.
3. Record build, environment, config, and test run.
4. Minimize the input if possible while keeping it reproducible.
5. Create a fixed test case from the minimal input.
6. Keep the generator test running to explore further variants.

Converting failing inputs into fixed tests locks discovered bugs into the regression suite while generators keep probing for new ones.

## 8. Property-Based Testing and Rule-Driven Generation

Property-based testing creates many inputs across a defined domain or strategy and asserts universal properties instead of checking single concrete outputs.

### 8.1. Property Examples

For a total calculation feature:

- Total is non-negative when all input components are non-negative.
- Increasing quantity never lowers the total while other conditions stay fixed.
- Discount never exceeds the cap.
- Shipping fee is never discounted if policy excludes shipping from the discount base.

Properties must rest on business or mathematical grounds. A flawed property can misreport valid behavior as a defect.

### 8.2. Example with Hypothesis

~~~python
from hypothesis import given, strategies as st

def discount(item_amount: int) -> int:
    return min(item_amount * 10 // 100, 100_000)

@given(st.integers(min_value=0, max_value=10_000_000))
def test_discount_never_exceeds_cap(item_amount):
    result = discount(item_amount)
    assert 0 <= result <= 100_000
    assert result <= item_amount
~~~

This illustrates two properties: discount is non-negative, within cap, and never exceeds merchandise amount. With real libraries, configure example counts, shrinking strategies, and failing-example persistence per tool version.

### 8.3. Shrinking Failing Inputs

A generator may stumble upon a complex multi-field input. Many frameworks support shrinking: searching for a smaller input that still triggers the failure so root causes become clearer.

For example, a failure might emerge with:

- 17 line items.
- One line having quantity 0.
- A specific promo code.
- A fractional shipping fee.

The framework can shrink this down to the minimal line count and values still failing the property. Compact inputs translate more cleanly into clear test cases.

### 8.4. Property-Based Testing Does Not Replace Fixed Tests

Property-based testing fits wide input domains and invariants. Fixed tests remain essential for:

- Mandatory business rules and key examples.
- Known boundary values.
- Historical defects.
- Scenarios with exact expected outputs.
- Fast, deterministic smoke/regression checks.

Both approaches complement one another.

## 9. Creating Valid, Boundary, and Edge Data

Do not generate only valid random data. A solid strategy spans distinct categories aligned with objectives.

### 9.1. Valid Data

Satisfies schemas and domain rules:

- Emails formatted per contract.
- Quantities within allowed range.
- Bookings with valid customer, trip, and seat.
- Permitted state transitions.
- Existing foreign-key relations.

Valid data verifies happy paths and normal business processing.

### 9.2. Invalid Data

Violates one or more constraints:

- Missing required fields.
- Wrong data types.
- Out-of-range values.
- Non-existent codes.
- Invalid referential relations.
- States disallowing the action.

Expected results must specify rejection handling and confirm no unintended side effects occur.

### 9.3. Boundary Data

Pick values right below, at, and right above limits. If allowed quantity is 1–99:

| Value | Classification | Objective |
|---:|---|---|
| 0 | Below boundary | Verify rejection or contract handling |
| 1 | Lower boundary | Verify minimum valid value |
| 2 | Near lower boundary | Verify adjacent behavior |
| 98 | Near upper boundary | Verify right before limit |
| 99 | Upper boundary | Verify maximum valid value |
| 100 | Above boundary | Verify over-limit handling |

### 9.4. Unusual / Edge Data

- Empty strings, whitespace, and Unicode.
- Extreme large or small values.
- Decimals, negative numbers, and overflows.
- End-of-month dates, leap years, timezones.
- Control characters or unusual file formats.
- Empty, repeated, or duplicate-item lists.
- Missing relational data or circular references.

Not every unusual value must be rejected. The test basis decides whether the system accepts, normalizes, or rejects it.

### 9.5. Stateful Data

Many tests need objects in specific states:

- User `ACTIVE`/`LOCKED`/`DISABLED`.
- Booking `PENDING`/`PAID`/`CANCELLED`.
- Payment `INITIATED`/`FAILED`/`SETTLED`/`REFUNDED`.
- Coupon `ACTIVE`/`EXPIRED`/`EXHAUSTED`.
- Inventory `AVAILABLE`/`HELD`/`SOLD`.

Factories should construct each state and valid relations cleanly. When abnormal states are needed for negative tests, document why and use controlled setup.

## 10. Isolating Data Between Tests

Shared data is a leading cause of tests passing or failing based on execution order or timing.

### 10.1. One Test Mutating Shared Data

For example, `coupon_valid` has a 10-use limit. Test A consumes one use, leaving 9; Test B assumes 10 uses remain. Running individually, both pass; running together, Test B may fail.

Strategies:

- Create a dedicated coupon per test.
- Reset fixtures before every run.
- Use transaction rollback where appropriate.
- Create data namespaces per run ID.
- Run against worker-dedicated databases/schemas.
- Establish intentional ordering only when scenarios truly depend on it.

### 10.2. Isolated Data Per Test Run

One way to generate identifiers:

~~~python
from uuid import uuid4

run_id = uuid4().hex
customer_email = f"customer-{run_id}@example.test"
booking_reference = f"TEST-{run_id[:12]}"
~~~

Unique IDs prevent collisions across runs. However, if IDs appear in expectations or logs, record them in run artifacts for reproduction.

### 10.3. Parallel Execution

To support parallel execution:

- Each worker uses its own namespace or dataset.
- Never share a mutable account across concurrent tests.
- Use locks/leases when resources must be shared.
- Cleanup deletes only data belonging to its own run.
- Avoid depending on sequential IDs or insert order unless guaranteed.
- Tag test data with worker ID and run ID.

A test that runs reliably sequentially is not guaranteed to run safely in parallel. Verify data contention whenever pipelines run multi-worker.

## 11. Setup, Fixtures, Seeds, and Cleanup

### 11.1. Setup

Setup establishes required state:

- Create records via API/fixtures.
- Seed reference data.
- Create accounts and roles.
- Set booking or payment states.
- Configure clock, locale, and feature flags.
- Verify post-setup state before running the main action.

If setup fails, mark the test blocked/setup failure rather than reporting a product assertion failure.

### 11.2. Fixtures

A fixture is pre-prepared or auto-created data/state used by tests. A fixture should specify:

- Name and purpose.
- Schema/relationships.
- Creation method and version.
- Initial state.
- Reset or cleanup method.
- Owner.

### 11.3. Background Seed Data

Seed scripts populate shared data such as catalogs, countries, configurations, or reference codes. Ensure:

- Safe repeatable execution (idempotency) or clear reset triggers.
- No unintended duplicate records.
- Schema version compatibility.
- Post-seed verification of counts and states.
- No secrets committed in repositories.

### 11.4. Cleanup

Cleanup must:

- Delete only data belonging to the test/run.
- Avoid deleting shared baseline data or another worker's data.
- Handle tests aborted mid-flight.
- Log cleanup failures separately.
- Include periodic sweeps for orphan data.

Never issue broad prefix-based deletes if prefixes could overlap other teams' data. Namespaces must be distinct and verify ownership.

## 12. Reproducibility of a Test Run

**Reproducibility** is the ability to repeat a test under controlled conditions and data to observe the same phenomenon or understand differences. The goal is not always byte-identical logs; the goal is recreating relevant conditions and meaningful outcomes.

### 12.1. Factors to Fix or Record

| Factor | Example Metadata |
|---|---|
| Application build | Commit SHA, version, artifact digest |
| Test code | Test suite commit/version |
| Test data | Fixture version, dataset ID, input snapshot |
| Generator | Version, seed, configuration |
| Environment | OS, runtime, browser, database, instance size |
| Configuration | Feature flags, env config version |
| Dependencies | Service/API versions, sandbox contracts |
| Time | Timestamp, timezone, clock mode |
| Execution | Run ID, worker, order, retries |
| External conditions | Network profile, load, dependency responses |

Not every test requires logging every field. Record factors capable of affecting objectives and outcomes; for performance tests, environment/workload matter heavily; for time-sensitive tests, clock/timezone matter heavily.

### 12.2. Clocks and Time

Tests relying on deadlines, dates, or token expiration should control time:

- Use fake clocks or clock abstractions where appropriate.
- Record timezone and timestamps.
- Avoid depending on real wall-clock time unnecessarily.
- Test instants right before, at, and after deadlines.
- Synchronize clocks across services when systems use distributed time.

Never sleep for 10 minutes if clocks or states can be controlled safely. Long sleeps slow suites down and remain prone to flakiness.

### 12.3. UUIDs, Sequences, and Auto-Generated Data

UUIDs or sequences provide uniqueness yet complicate snapshot comparisons. Ways to handle them:

- Save generated values in run artifacts.
- Compare by meaningful relationships/attributes rather than concrete IDs when IDs fall outside expectations.
- Inject mock ID generators in unit tests.
- Avoid normalizing IDs away when the objective tests uniqueness or linking.

### 12.4. Reproducing Failures from Logs

To reproduce a failure from CI:

1. Retrieve test ID, run ID, and build.
2. Retrieve input/fixture or data artifacts.
3. Retrieve seed and generator version if applicable.
4. Retrieve config, dependency versions, and environment.
5. Retrieve execution order, worker, and retry history.
6. Recreate initial state.
7. Re-run test and compare logs/traces.

If the exact production environment cannot be recreated, document differences and build a targeted simulation.

## 13. Handling Failures Discovered by Generated Data

When a generator yields an input that fails a test, do not stop at logging "seed 123 failed." Turn the outcome into evidence and a maintainable test.

### 13.1. Investigation Workflow

1. Preserve actual input, seed, generator version, and run metadata.
2. Identify which assertion/property failed.
3. Re-run with the fixed input if possible.
4. Find the minimal subset triggering the failure.
5. Triage: product defect, generator bug, wrong oracle, environment issue, or flaky test.
6. File a defect report with reproduction steps.
7. After fixing, add a stable regression test.
8. Consider keeping the property-based test running to explore further variants.

### 13.2. Example Random Input Exposing a Bug

~~~json
{
  "item_amount": 999999,
  "shipping_fee": 1,
  "coupon_percent": 10,
  "currency": "VND"
}
~~~

The application miscalculates an over-cap discount by applying the cap after adding the shipping fee. Upon discovery:

- Save the exact input above.
- Save seed, generator version, and build.
- Verify expected formula against business rules.
- Create a fixed test for near-cap cases with positive shipping fees.
- Keep the generator to exercise other amounts.

A fixed test prevents known bugs from regressing; the generator keeps uncovering unknown bugs.

### 13.3. When Generators Produce Unintended Invalid Data

If a test expects valid data yet the generator violates a foreign key or schema:

- Inspect the generator and constraints.
- Verify setup completed properly.
- Classify as a setup/test data issue, not a product defect.
- Fix the generator and add validity checks for generated outputs.

Conversely, if the objective is robustness/fuzzing, invalid data is an intentional input. Distinguish those two objectives clearly.

## 14. Test Data by Test Type

### 14.1. Functional Testing

Prefer readable fixtures, valid/invalid data, and specific expectations. Every test should verify its initial state.

### 14.2. Integration/System Testing

Prepare data spanning multiple components: booking, payment, inventory, notifications, and partner sandboxes. Inspect relationships, final states, and side effects.

### 14.3. Performance Testing

Data needs sufficient scale and realistic distributions:

- Record ratios across states.
- Relationship counts and connectivity depth.
- Hot/cold access frequencies.
- Payload sizes.
- User and transaction volumes.

Small or uniform datasets can yield artificially high cache hit rates and unrepresentative results.

### 14.4. Security Testing

Use dedicated accounts/roles, synthetic data, and distinct resources. Include both authorized and unauthorized principals. Never use real credentials or personal data outside policy.

### 14.5. Compatibility/Localization

Generate data matching supported locales, timezones, currencies, date/time formats, and languages. For example, `01/02/2027` parses differently across locales; tests must know the expected format.

### 14.6. Recovery/Resilience Testing

Prepare snapshots/backups, reconcilable data, pre-failure states, and recovery steps. Post-restore data must be verified for integrity—not merely checking that the restore command exited cleanly.

## 15. Test Data Safety and Governance

Test data can carry personal info, auth secrets, financial records, or internal info. Managing test data must obey minimization and strict controls.

### 15.1. Prefer Synthetic Data

- Generate synthetic identities.
- Use test-reserved domains.
- Use payment sandboxes or mock providers.
- Create transaction data with no real financial value.
- Never send notifications to real customers.

### 15.2. If Production-Sourced Data Is Necessary

- Use only with clear justification and proper approval.
- Apply evaluated masking/anonymization procedures.
- Restrict access permissions and retention windows.
- Protect files, backups, and logs.
- Delete data per policy once finished.
- Evaluate re-identification risk across combined columns.

### 15.3. Secret Management

- Never hardcode passwords, tokens, API keys, or private keys inside test cases.
- Use secret stores or pipeline credential injection.
- Never print secrets to console/logs/artifacts.
- Revoke test credentials when no longer needed.
- Separate test-data read permissions from environment admin rights.

### 15.4. Cleanup and Retention

Define:

- Which data is retained for defect investigation.
- Which data must be deleted after every run.
- Retention window for artifacts and logs.
- Dataset owner.
- Safe deletion and verification method.

Do not immediately wipe data needed to reproduce an active defect investigation. Keep minimal, protected artifacts with explicit expiration dates.

## 16. Choosing a Data Strategy by Objective

No single creation approach fits all test types. The matrix below offers guidance:

| Objective | Commonly Suitable Strategy | Rationale |
|---|---|---|
| Smoke tests | Small, stable fixed fixtures | Fast, easy to diagnose |
| Critical business regression | Fixed fixtures + independent oracle | Reproducible and protects rules |
| Broad input-value coverage | Seeded generators/parameterized data | Expands variants |
| Property-based testing | Strategy-driven generators + properties | Uncovers unenumerated edge cases |
| Performance/volume | Generated datasets with distributions | Produces large volumes, models workloads |
| Security/authorization | Fixed synthetic accounts & resources per role | Clear permission boundaries |
| Defect regression | Fixed minimal input from defect | Guards exact historical bug |
| Exploratory testing | Flexible data, converted into fixtures afterward | Supports learning and exploration |
| Recovery testing | Versioned snapshots/datasets + checksums | Verifies integrity after recovery |

### 16.1. Questions to Choose an Approach

- Does the oracle require a precise, stable expected value?
- Do you need to test a few key cases or many combinations?
- Does the data involve complex relationships and states?
- Is high load or production-like distribution needed?
- Must a specific defect be reproduced?
- Do tests run in parallel?
- Can data be safely reset?
- Can generators produce data valid under schemas and business rules?

### 16.2. Recommended Hybrid Strategy

A mature test suite typically combines:

1. Fixed fixtures for core flows, boundary values, and historical defects.
2. Factories for valid business states and isolated data.
3. Seeded generators for broad variants and property checks.
4. Versioned large datasets for performance/volume.
5. Input snapshots for every critical failure needing reproduction.

What matters most is knowing which strategy each test uses and how to restore data when needed.

## 17. Practical Example: Data for a Ticket-Booking System

Suppose a test must verify a booking system cannot sell the same seat to two customers.

### 17.1. Fixed Data

- Trip `TRIP-TEST-01`.
- Seat `A12`.
- Customer `CUSTOMER-A`.
- Customer `CUSTOMER-B`.
- Initial seat status: `AVAILABLE`.
- Payment/inventory sandbox environment.

Fixed fixtures make preconditions and expected outcomes crystal clear to readers.

### 17.2. Generated Data

To run multiple variants:

- Generate unique customer IDs.
- Generate booking requests targeting the same trip/seat.
- Generate correlation IDs per request.
- Generate small seeded delays to vary arrival ordering.
- Repeat across a defined number of request pairs.

### 17.3. Verification and Reproduction

Save:

- Seed used for delays.
- Request input for each customer.
- Build and configuration.
- Worker count and synchronization mechanism.
- Each request's response.
- Final inventory, booking, and ticket states.

If two bookings both succeed, preserve inputs/run metadata and turn one minimal case into a fixed regression test. Do not save only the seed while discarding responses and final states.

## 18. Test Data Preparation Workflow

A practical workflow can include:

1. **Read test basis:** identify requirements, risks, and states to verify.
2. **Design data:** choose fixtures, factories, generators, or datasets.
3. **Define expected results:** compute independently or reference oracle.
4. **Check constraints:** schemas, relationships, states, and permissions.
5. **Create data:** via seed scripts, APIs, fixtures, or approved tools.
6. **Verify setup:** check actual data before running the main action.
7. **Isolate:** attach namespaces/run IDs, prevent contention.
8. **Execute:** record inputs, seeds, and metadata.
9. **Save evidence:** actuals, logs, traces, and states.
10. **Cleanup/retention:** reset or retain artifacts per policy.
11. **Maintain:** add fixtures or regression cases as defects emerge.

### 18.1. Data Readiness Checklist

Before starting:

- [ ] Data satisfies preconditions.
- [ ] Initial state has been verified.
- [ ] Expected results can be computed/checked independently.
- [ ] Datasets and generators are at the right versions.
- [ ] Seeds/input snapshots are saved if randomness is used.
- [ ] IDs and namespaces do not collide.
- [ ] Data contains no out-of-policy secrets/PII.
- [ ] Cleanup and retention are defined.
- [ ] Metadata suffices to reproduce failures.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using only a few fixed fixtures | Lacks diversity and misses combinations | Add controlled generators |
| Using only random data | Hard to reproduce and weak oracles | Save seeds/inputs, keep regression fixtures |
| Saving only the seed | Fails to reproduce if generator or call order shifts | Save input snapshot and generator version |
| Sharing mutable data | Order dependence and parallel failures | Dedicated namespaces, resets, or transactions |
| Generators skipping constraint checks | Tests fail due to bad setup data | Validate data post-generation |
| Deriving expected from actual | Tests fail to detect defects | Use independent oracles/properties |
| Dataset too small for performance testing | Unrepresentative outcomes | Use properly sized and distributed datasets |
| Arbitrary use of production data | Data leaks and policy violations | Prefer synthetic, govern masking |
| Overly broad cleanup | Deletes data from other tests/teams | Clean up by ownership and run ID |
| Not verifying initial state | Unclear what the test actually checked | Verify preconditions before action |
| Not preserving failing inputs | Defect becomes unreproducible | Save artifacts, seeds, and metadata |
| Using long sleeps to advance time | Slow and flaky suites | Control clocks or states |

## 20. Practice Exercises

### Exercise 1 – Choosing Fixed vs. Generated Data

You need to test an account-lockout rule after repeated failed login attempts. Which data strategy should you use?

**Hint:** Use fixed fixtures for accounts and initial state, parameterize wrong-attempt counts around the threshold; optionally generate separate accounts per run for parallelism. Derive expected results from the approved lockout policy.

### Exercise 2 – Spotting Non-Discriminating Data

The goal is verifying shipping fees are never discounted. Is a shipping fee of 0 suitable?

**Answer:** Insufficient to distinguish correct from buggy formulas. Use a positive shipping fee and compute expectations from business rules.

### Exercise 3 – Reproducing a Random Failure

A property-based test fails with seed `92831`. List the information needed to investigate.

**Hint:** seed, input snapshot, generator/library version, test code version, build, environment/config, clock/timezone, run ID, worker/order, actual outcome, and logs/traces.

### Exercise 4 – Handling Shared Data

Two tests share a usage-limited promo code. The first test consumes a use and the second fails. Propose two fixes.

**Hint:** generate a separate coupon per test/run; or reset fixtures inside an isolated transaction/namespace. Never depend on implicit execution order.

### Exercise 5 – Distinguishing Product Bugs from Data Bugs

A booking test fails because the factory forgot to create the referenced trip record. Should you file a product defect?

**Answer:** Not yet. That is a setup/test-data bug if the factory violated constraints. Fix the factory and re-verify; file a product defect only if the application misbehaves on valid data.

### Exercise 6 – Combining Fixtures and Generators

Design data for testing a 10% discount capped at 100,000 VND where shipping fees are excluded from the discount.

**Hint:** Fixed fixture for the code and rule; seeded generator for merchandise subtotals and shipping fees; cover below/above cap; independent expected calculation; save input on failure.

### Exercise 7 – Protecting Data

A team wants to copy the production database for performance testing. List steps to consider first.

**Hint:** evaluate necessity, approvals, data policy, masking/anonymization, re-identification risks, access controls, storage, retention, and cleanup. Prefer synthetic data with matching distributions if it satisfies objectives.

### Exercise 8 – Designing for Reproducibility

A test depends on a 7-minute seat-hold expiration. Propose how to test before, at, and after the deadline without waiting 7 minutes every run.

**Hint:** use clock abstraction/fake clocks where suitable to create controlled time states; record timezone and clock source; retain system tests exercising real time within necessary scope.

## 21. Checklist for Fixed Data, Generated Data, and Reproducibility

- [ ] Data is chosen from objectives, test conditions, and expected results.
- [ ] Fixed fixtures have clear names, states, owners, and reset methods.
- [ ] Factories/builders produce valid data per schemas and business rules.
- [ ] Generators are seeded and version-managed.
- [ ] Actual inputs are saved whenever critical failures occur.
- [ ] Data covers typical, boundary, unusual, and required state cases.
- [ ] Expected results are computed or referenced independently, never taken from actuals.
- [ ] Test data is isolated per test/run/worker.
- [ ] Setup verifies state prior to executing the primary action.
- [ ] Cleanup affects only data owned by the run.
- [ ] Performance datasets have appropriate volume and distributions.
- [ ] Clocks, timezones, UUIDs, and dependencies are controlled/recorded when relevant.
- [ ] Metadata suffices for reproduction: build, test version, data version, seed, config, and environment.
- [ ] Synthetic/anonymized data is preferred; sensitive data is protected.
- [ ] Generator failures are minimized and promoted to regression tests where suitable.
- [ ] Inconclusive results from setup/data issues are distinguished from product defects.

## 22. Key Takeaways

**Fixed data controls critical cases; generated data expands variants and volume; reproducibility turns a result into investigable evidence.** These three elements should work together according to test objectives and risks.

Start from test conditions and expected results, pick suitable fixtures/factories/generators, use discriminating data that distinguishes right from wrong behavior, isolate data across runs, and protect sensitive info. When using randomness, save seeds alongside actual inputs, generator versions, and environment metadata. When a defect surfaces, keep the failing input, build a fixed regression test, and keep generators running to discover further variants.

A test is trustworthy only when you know which data was used, what initial state held, where expectations came from, and how to recreate failure conditions. Good data does more than make tests run—it makes tests prove what actually needs verification.
