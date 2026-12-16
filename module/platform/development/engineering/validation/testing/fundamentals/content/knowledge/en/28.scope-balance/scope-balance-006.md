# Combining Scopes to Catch Bugs and Localize Root Causes

> **Chapter: Scope Balance** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A defect can appear across multiple layers of a system: business rules, how components collaborate, database adapters, inter-service communication, or end-to-end user flows. Using only one test type risks missing defects outside that scope or spending excessive time finding root causes when tests fail. Combining unit, component, integration, system, and acceptance tests creates complementary observation angles: small tests verify rules rapidly, boundary tests verify contracts, and cross-system tests prove components collaborate in realistic workflows. This lesson guides balancing scopes, triangulating evidence across multiple observation points, managing shared fixtures, and narrowing fault locations through a reproducible process.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the scope of unit, component, integration, system, and acceptance tests.
2. Select multiple complementary test scopes for the same risk without pointless duplication.
3. Determine which tests prove rules, which prove contracts, and which prove workflows.
4. Combine response, state, event, log, trace, and UI evidence to verify a behavior.
5. Design boundary contract tests for APIs, repositories, events, and external dependencies.
6. Share immutable fixtures safely, isolate mutable fixtures, and manage resource lifecycles.
7. Use pass/fail patterns across layers to narrow down likely defect locations.
8. Follow a debugging workflow driven by hypotheses, evidence, and the smallest possible reproducing test.
9. Avoid over-inferring from a single test double, log line, or end-to-end failure.
10. Present a test scope strategy balanced by risk, feedback speed, and maintenance cost.

## 2. What Is Test Scope?

Test scope describes which parts of a system and which boundaries are included in a verification run. Scope can be a function, a component, an adapter with a database, a group of services, or an application-wide user journey.

Common scopes:

| Scope | Primary target | Typical question |
| --- | --- | --- |
| Unit | Function, class, or small logic unit | Does this rule yield the right result for specified inputs? |
| Component | One component/service within its boundary | How does the component coordinate logic and dependencies per contract? |
| Integration | Two or more components connected together | Are mapping, protocol, persistence, and communication compatible? |
| System | System or flow spanning multiple components | Do services collaborate to complete the workflow? |
| Acceptance | User task/business goal to satisfy | Does the system meet agreed acceptance criteria and needs? |

Naming and layering conventions vary across organizations. What matters is explicitly recording:

- What runs for real?
- What is replaced with fakes, stubs, or mocks?
- Which boundaries are exercised?
- What evidence is observed?
- Which claims are proven and what limitations remain?

### 2.1. Narrow Scopes and Broad Scopes Complement Each Other

Unit tests can verify shipping fee calculation right at a threshold. They do not prove the API maps the total field accurately or that the database stores the right result. Integration tests can verify those boundaries, yet do not necessarily prove users can complete the workflow in the UI. Acceptance tests observe user workflows, but tend to be slower and ill-suited to covering every logic combination.

No single level proves everything. Choose scope based on where risks live and what evidence is needed.

### 2.2. Scope Does Not Equal Test Size

A multi-step test is not necessarily a system test; a test running inside a container is not necessarily an integration test. Scope is defined by the real boundaries and dependencies included, not by lines of code, step counts, or framework names.

## 3. Roles of Each Test Layer

### 3.1. Unit Tests: Verifying Rules and Boundary Conditions

Unit tests are well suited for checking:

- Calculations and business rules.
- State transitions.
- Validation and invariants.
- Boundary values and null/empty/wrong-type data.
- Pure error-handling branches.

Characteristics:

- Run fast.
- Inputs and expected results are easy to control.
- Failures typically localize to a single logic unit.
- Can use direct test data without I/O.

Limitations:

- Do not prove real SQL, networking, serialization, or configuration.
- Overly deep mocks can cause tests to confirm only internal call sequences.
- A passing unit test does not prove the component is integrated properly.

Example checking fee rules:

```python
def shipping_fee(region, total_after_discount):
    if region == "LOCAL":
        return 0 if total_after_discount >= 500_000 else 30_000
    return 50_000


def test_local_order_at_free_shipping_threshold():
    assert shipping_fee("LOCAL", 500_000) == 0


def test_local_order_below_threshold():
    assert shipping_fee("LOCAL", 499_999) == 30_000
```

Values are illustrative; expected results must match the active policy.

### 3.2. Component Tests: Verifying Behavior Within Component Boundaries

Component tests verify a service/component as an independently deployable or operable unit. Fake repositories, stub gateways, or in-memory brokers can be used to control dependencies.

Well suited for verifying:

- Orchestration across steps.
- Request validation and model mapping.
- Meaningful interactions with ports/interfaces.
- Dependency error handling.
- State and side effects within the component's scope.

Limitations:

- Fake repositories do not prove SQL queries or real transactions.
- Mock gateways do not prove the provider receives requests.
- In-memory brokers do not prove serialization or broker configuration.

### 3.3. Integration Tests: Verifying Boundaries and Contracts

Integration tests bring target components together in the same test:

- Repository with a real database / test container.
- HTTP client with a mock server or sandbox.
- Producer and broker.
- Consumer with real schemas/events.
- Service and cache.
- Adapter with filesystem/object storage.

Well suited for detecting:

- Field mapping or data type mismatches.
- Incompatible queries/schemas/migrations.
- Serialization/deserialization errors.
- Wrong headers, authentication, URLs, or protocols.
- Unexpected transaction/rollback behavior.
- Event schema and consumer contract mismatches.

Integration tests may use real dependencies in controlled environments or mock servers governed by explicit contracts. Reports must state accurately which dependencies are real.

### 3.4. System Tests: Verifying Cross-System Flows

System tests verify multiple collaborating components:

- Creating an order, reserving stock, processing payment, and emitting events.
- Logging in, authorizing, and accessing resources.
- Generating invoices, storing them, and sending notifications.
- Synchronizing data across services.

System tests catch configuration, communication, and cross-service state bugs. However, when they fail, multiple participating components can make root-cause localization harder.

### 3.5. Acceptance Tests: Verifying Business Objectives

Acceptance tests verify acceptance criteria or user tasks:

- Users can complete operations per the workflow.
- Displayed outcomes match expectations.
- Business rules satisfy agreed conditions.
- Operational or quality constraints are met acceptably.

Acceptance can be executed manually, automatically via UI/API, or both. Not every acceptance test needs to run through the UI if the objective can be verified directly at an appropriate boundary.

## 4. Combining Scopes for Complementary Evidence

A balanced strategy does not repeat the same assertion across every layer. Each layer should contribute distinct evidence toward the same claim or risk.

### 4.1. Example: Order Checkout

Illustrative requirements:

- Domestic standard-shipping orders qualify for free shipping when the post-discount total is at least 500,000 VND.
- Upon confirming a valid order, the system persists the order, reserves inventory, and records an `OrderConfirmed` event.
- Payment service receives the request with the exact total amount.

Evidence can be allocated as follows:

| Layer | Test focus | Evidence |
| --- | --- | --- |
| Unit | Fee rules below/at/above threshold | Function outputs and boundary assertions |
| Component | Checkout orchestration | Fake repository, call recorders for inventory/payment/event ports |
| Integration | DB, outbox, broker, and API mapping | Read-back records, transactions, schemas, and messages |
| System | Checkout workflow across services | Responses, cross-service state, correlation traces |
| Acceptance | User confirms order and sees accurate outcome | UI/workflow evidence and business criteria |

Unit tests quickly catch calculation errors. Integration tests catch mapping or persistence errors. System tests catch configuration or service-coordination defects. Acceptance tests confirm the workflow makes sense for users.

### 4.2. Diagram of Layers and Evidence Flow

```mermaid
flowchart TD
    A["Acceptance: user completes checkout"] --> B["System: workflow across multiple services"]
    B --> C["Integration: API, DB, broker, gateway"]
    C --> D["Component: orchestration inside service"]
    D --> E["Unit: rules and boundary conditions"]
    E --> F["Concrete evidence for each claim"]
    F --> G["Synthesize by risk and traceability"]
```

The diagram does not mandate running tests strictly top-down. Layers can execute in separate pipelines; the goal is ensuring each risk has evidence at the proper boundary.

### 4.3. One Defect May Need Multiple Layers to Isolate

Suppose fee unit tests pass, yet checkout API returns the wrong fee:

- Unit pass indicates the fee function may be right for its given inputs.
- Component tests may uncover that the service passed the pre-discount total by mistake.
- Integration tests may uncover a mis-mapped JSON field.
- System tests may uncover another service overwriting the fee after checkout.

Do not stop investigating because unit tests passed. Inspect the boundaries through which the data flows.

## 5. Evidence Triangulation: Cross-Checking Multiple Sources

**Evidence triangulation** is cross-checking independent or complementary observation points to verify the same claim. The goal is avoiding conclusions based on a single signal that might be incomplete or misleading.

### 5.1. Evidence Sources

| Source | What it can verify | Limitations |
| --- | --- | --- |
| API response | Response contract and returned data | May not prove commit or background processing |
| Database / read model | State persisted and readable | Requires awareness of transactions, replica lag, and data source |
| Event / outbox / broker | Event recorded or message received at a milestone | Does not prove all consumers processed it |
| Logs | Recorded events and errors | May be missing, delayed, sampled, or inaccurately logged |
| Distributed traces | Call flows across services and latency | Spans may be incomplete or fail to reflect business semantics |
| UI | Content and state visible to users | Does not by itself prove backend state |
| External provider reference | Provider accepted request/transaction within sandbox | Does not always prove production behavior or final settlement |

### 5.2. Correlating by a Common Identifier

Whenever possible, link sources using:

- Test run ID.
- Request/correlation ID.
- Order ID or transaction reference.
- Event/message ID.
- Trace ID.
- Timestamp and timezone.

Never stitch two log entries together solely because they occurred close in time. Require an identifier or solid causal link.

### 5.3. Example: Triangulation for Checkout

Claim: the order was confirmed and the event was recorded properly.

Evidence:

1. API response returns order ID and published status.
2. Read-back from order repository shows the order in `CONFIRMED` status.
3. Outbox contains exactly one `OrderConfirmed` event for that order ID.
4. Trace shows the request traversed Checkout Service and Order Repository.

These sources complement one another. If the API returns `200` yet the database has no order, the response alone is insufficient to conclude persistence succeeded. If the outbox has an event while the order rolled back, examine transaction boundaries.

### 5.4. Do Not Count the Same Signal Multiple Times as Independent Evidence

Three log lines emitted from the exact same state variable are not three independent pieces of evidence. A screenshot displaying data from that same API response does not independently verify persistence. Distinguish:

- **Independent evidence:** sources with different observation mechanisms capable of catching different faults.
- **Corroborating evidence:** sources adding context or confirming the same event.
- **Derived evidence:** data generated from another source, which must not be treated as independent verification.

Triangulation raises confidence when sources genuinely complement one another; it does not mean collecting as many logs as possible.

## 6. Boundary Contracts: Testing at the Seams

A boundary contract is an agreement on data and behavior between two components. It can be an API schema, event schema, repository interface, protocol, or interaction rule.

### 6.1. Elements of a Contract

A contract may specify:

- Field names and types.
- Required, nullable, or optional fields.
- Enums and valid values.
- Units and rounding rules.
- Authentication/authorization.
- Error codes and error handling.
- Idempotency keys and retry semantics.
- Event types, schema versions, and ordering guarantees.
- Timeouts, SLAs, or consistency guarantees.

### 6.2. Example API Contract

Suppose Checkout Service calls Inventory Service:

```json
{
  "order_id": "ORD-204",
  "items": [
    {
      "product_id": "P-10",
      "quantity": 2
    }
  ],
  "reservation_key": "ORD-204"
}
```

The contract may require:

- `order_id` is non-empty.
- `quantity` is a positive integer.
- `reservation_key` is stable for the same logical operation.
- Response contains reservation ID and status.
- Repeated requests with the same key do not create duplicate logical reservations.

Boundary tests must verify that actual payloads serialize properly and responses map accurately. Unit tests passing in-memory objects across an interface do not prove the JSON/HTTP contract.

### 6.3. Consumer–Provider Contract Tests

- Consumer-side contracts specify what the provider must satisfy for the consumer to work.
- Provider verification checks that the provider implementation satisfies the contract.
- Schema compatibility tests verify that field/version changes do not break consumers.

Contract tests detect incompatibility early, but do not replace system tests for full workflows or non-functional tests.

### 6.4. Test Doubles Must Honor Contracts

Fakes/mocks must follow the exact contract of the real dependency. If a mock returns a response impossible for the real provider, component tests pass in a fictional world.

Best practices:

- Reuse shared schema/contract fixtures.
- Run provider verification or contract tests.
- Check error mapping and boundary values.
- Keep mocks minimal, simulating only necessary behavior.
- Never copy provider implementation internals into fakes.

## 7. Shared Fixtures: What to Share and What to Isolate?

Fixtures prepare data, dependencies, and environments. Sharing fixtures cuts setup time, yet shared mutable state easily introduces ordering dependencies and hampers fault localization.

### 7.1. Classifying Fixtures

| Fixture type | Examples | Sharing approach |
| --- | --- | --- |
| Immutable reference data | Currency list, schema version, read-only config | Safe to share if genuinely immutable |
| Expensive infrastructure | Containerized test database, mock server | Can share process/container if each test has separate data/schema/transaction |
| Mutable business entity | Cart, order, user session | Create fresh per test or per scenario |
| External sandbox resource | Merchant, mailbox, subscription | Separate namespace/ID or locked by owner |
| Clock / random generator | Fake clock, seeded generator | Separate instance/seed per test or scenario |

### 7.2. Broad Fixture Scope Does Not Imply State Safety

A session-scoped database container can be safe if each test uses its own transaction, schema, or records. Conversely, a tiny module-scoped dictionary can pollute state immediately.

Evaluate by mutability and ownership rather than resource size alone.

### 7.3. Example of Immutable Shared vs. Isolated Mutable Fixtures

```python
import pytest


@pytest.fixture(scope="session")
def currency_rules():
    # Read-only data across the entire test run
    return {
        "VND": {"minor_unit": 0},
        "USD": {"minor_unit": 2},
    }


@pytest.fixture
def cart():
    # Fresh mutable state for each test
    return {"items": [], "status": "OPEN"}


def test_cart_starts_empty(cart, currency_rules):
    assert cart["items"] == []
    assert currency_rules["VND"]["minor_unit"] == 0


def test_adding_item_changes_only_this_cart(cart):
    cart["items"].append({"product_id": "P-10", "quantity": 1})
    assert len(cart["items"]) == 1
```

Illustrative example. If `currency_rules` holds mutable nested objects, ensure no test mutates them; use immutable structures or return read-only copies.

### 7.4. Cleanup and Ownership

- Each test is responsible for cleaning up resources it created.
- Cleanup deletes only by ID/namespace owned by that test.
- Teardown must run even when assertions fail or tests time out.
- Never wipe an entire shared database, cache, or queue.
- Log cleanup failures because they can contaminate subsequent tests.

### 7.5. Sharing Fixtures Within a Workflow

An acceptance scenario may share a user/order across steps within that scenario because the steps are business-linked. However, another independent test must never silently reuse that order. Distinguish scenario-scoped fixtures from suite-wide fixtures.

## 8. Allocating Tests by Risk and Cost

Do not duplicate identical tests at every layer. Place evidence where defects can be caught at appropriate cost and speed.

| Risk | Primary evidence | Supplementary when needed |
| --- | --- | --- |
| Calculation / threshold error | Unit test with boundary values | Component test verifying data passed accurately |
| Request/response mapping error | Adapter/component test | Contract/integration test with mock server/provider |
| SQL, constraint, or transaction error | Database integration test | System test for multi-service workflows |
| Incompatible event schema | Contract/schema test | Broker/consumer integration test |
| Service coordination error | System integration test | Unit/component tests to narrow down each service |
| Workflow fails user needs | Acceptance test | Unit/integration for specific rules |
| Race condition | Concurrency/integration test | Unit tests for invariants and state transitions |
| System performance | Performance/load test | Component benchmarks to pinpoint bottlenecks |

### 8.1. The Test Pyramid Strategy Is a Guide, Not a Rigid Law

Typically there are many fast unit tests, fewer component/integration tests, and selective system/acceptance tests. Yet exact proportions depend on architecture and risk:

- Protocol-heavy systems need substantial contract/integration evidence.
- Complex domain logic needs extensive unit/property tests.
- Crucial user workflows need acceptance coverage.
- Distributed systems must test retries, consistency, and failure modes.

Never chase a pyramid shape while ignoring real risks.

### 8.2. Avoiding Redundant Assertions

If unit tests already thoroughly verify 20 boundary values, there is no need to run all 20 cases through the UI. Pick representative smoke/acceptance cases verifying data flows end-to-end. Broad tests should check what unit tests cannot prove.

## 9. Localizing Root Causes Using Cross-Layer Results

When a system test fails, do not jump to blaming a specific service. Use smaller test results and boundary evidence to narrow the suspect area.

### 9.1. Pass/Fail Matrix Across Layers

| Unit | Component | Integration | System | Investigation hint |
| --- | --- | --- | --- | --- |
| Fail | Not yet interpreted | Not yet interpreted | May fail | Start with the smallest logic/condition |
| Pass | Fail | May fail | May fail | Orchestration or interactions inside component |
| Pass | Pass | Fail | May fail | Adapter, schema, DB, protocol, or boundary contract |
| Pass | Pass | Pass | Fail | Config, multi-service coordination, cross-system data, async, or environment |
| Pass | Pass | Pass | Pass yet acceptance fails | UX, requirement interpretation, realistic data, or acceptance criteria |

This matrix is a localization aid, not absolute proof. Unit tests may miss a case; integration tests may not use production config; system tests may have harness defects.

### 9.2. Start from the Narrowest Scope Failure

When a system test fails:

1. Confirm test setup and actual result.
2. Find the smallest test able to reproduce the same claim.
3. Check unit logic with the exact recorded inputs.
4. Check component orchestration and collaborator calls.
5. Check requests/responses at boundaries.
6. Read persistence state and events by the same correlation ID.
7. Expand to cross-service traces and environment checks.

If unit tests lack the corresponding case, a green unit suite supplies no evidence for that input.

### 9.3. Using Evidence to Pinpoint the Exact Diverging Boundary

Suppose the API returns total 530,000 VND, yet the inventory service receives a request with total 500,000 VND:

- The fault may lie in mapping between checkout API and application service.
- If the application service receives 530,000 yet the domain function receives 500,000, the bug sits between orchestration and core logic.
- If the domain function receives 530,000 yet returns the wrong value, focus on the business rule.
- If domain output is right yet DB read-back is wrong, check repository mapping/transactions.

Tracking values across boundaries pinpoints the exact conversion step where data diverges.

## 10. Systematic Debugging Workflow

```mermaid
flowchart TD
    A["System / acceptance failure"] --> B["Confirm build, input, expected, and actual"]
    B --> C["Attach correlation ID and build timeline"]
    C --> D["Inspect state and evidence at boundaries"]
    D --> E["Create small test reproducing the same claim"]
    E --> F{"Unit logic fails?"}
    F -->|Yes| G["Isolate business rule / input"]
    F -->|No| H{"Component fails?"}
    H -->|Yes| I["Isolate orchestration / interaction"]
    H -->|No| J{"Integration / contract fails?"}
    J -->|Yes| K["Isolate adapter / schema / DB / protocol"]
    J -->|No| L["Check service coordination, config, async, and environment"]
    G --> M["Fix root cause and add regression test at the right layer"]
    I --> M
    K --> M
    L --> M
    M --> N["Rerun small, integration, and related workflow tests"]
```

### 10.1. Step 1 — Confirm the Failure

Record:

- Build/commit and environment.
- Test ID, run ID, and test data.
- Expected result and oracle version.
- Actual result and observation point.
- Request/correlation/transaction ID.
- Frequency and reproduction conditions.

Verify the failure is not caused by faulty test setup or evidence attached from the wrong run.

### 10.2. Step 2 — Build a Timeline

Order events sharing the same request/correlation ID:

1. Request enters API.
2. Application service begins.
3. Domain calculation completes.
4. Repository writes data.
5. Event/outbox entry is created.
6. Publisher emits message.
7. Consumer processes it.
8. UI/read model displays status.

A timeline reveals whether failure occurred before or after a boundary. If service clocks skew, rely on trace/span relationships and sequence metadata instead of raw timestamps.

### 10.3. Step 3 — Inspect Inputs/Outputs at Boundaries

For each boundary, compare:

- Actual input.
- Contract/schema.
- Output or acknowledgment.
- Mapping into internal models.
- Error handling and retries.

Find the earliest point where data or state diverges from expected. That is usually the highest-value area to investigate.

### 10.4. Step 4 — Create a Small Reproducing Test

Distill the system failure down to minimal inputs and required preconditions:

- Same boundary value.
- Same entity state.
- Same role/tenant.
- Same request sequence.
- Same dependency response if needed.

Do not copy the entire workflow if a single component exposes a mapping bug. At the same time, do not strip away essential failure triggers such as concurrency or transactions.

### 10.5. Step 5 — Distinguish Root Cause from Symptom Location

Where a failure is detected can differ from where the defect lives:

- UI shows wrong number due to bad API mapping.
- API response is wrong due to bad domain input.
- Database state is wrong due to transaction boundaries.
- Consumer fails because producer emitted an incompatible schema.

Record separately:

- **Detection point:** where the test observed divergence.
- **Fault location:** the exact code/config containing the defect.
- **Root cause:** why the defect was introduced.
- **Impact scope:** affected flows and subjects.

### 10.6. Step 6 — Add Regression Tests at Suitable Scopes

After fixing:

- Unit test protecting the smallest rule or mapping.
- Component test protecting relevant orchestration.
- Integration/contract test protecting the broken boundary.
- System/acceptance test protecting critical workflows.

Do not add the exact same assertion to every layer. Place evidence at layers capable of catching recurrences at reasonable cost.

## 11. Guided Debugging Example: Order Confirmed but Missing Event

### 11.1. Symptom

Checkout API returns HTTP `201` with an order ID. The user sees the order in `CONFIRMED` status, yet downstream fulfillment never receives an `OrderConfirmed` event.

### 11.2. Claims and Expected Results

Illustrative requirements:

- Valid orders are persisted in `CONFIRMED` status.
- `OrderConfirmed` event is written to the outbox in the same transaction as the state change.
- Publisher delivers events to the broker with retries.

These claims are distinct. Determine whether you are investigating:

- Did the order commit?
- Did the outbox record commit?
- Did the publisher send the message?
- Did the broker receive it?
- Did the consumer process it?

### 11.3. Initial Evidence

| Observation point | Outcome |
| --- | --- |
| Checkout API | HTTP 201, order ID `ORD-204` |
| Order read API | Order `ORD-204` has status `CONFIRMED` |
| Outbox query | No `OrderConfirmed` found for `ORD-204` |
| Broker | No message with matching correlation ID |
| UI | User sees confirmed order |

Do not blame the broker when the outbox lacks a record. The earliest divergence may sit in outbox transaction handling or event emission conditions.

### 11.4. Narrowing Down by Layer

**Unit tests**

- Check transition from `PENDING_CONFIRMATION` to `CONFIRMED`.
- Check domain event creation for valid transitions.
- If unit tests fail, examine business rules or event generation.

**Component tests**

- Use fake repository / outbox recorder.
- Verify application service saves state and records events per contract.
- If unit passes yet component fails, inspect orchestration and port invocation conditions.

**Integration tests**

- Use real database / test container.
- Execute the order-creation and outbox transaction.
- Read back both order and outbox after commit.
- Verify rollbacks leave no partial state.
- If component passes yet integration fails, focus on transactions, mapping, or schemas.

**System integration tests**

- Run publisher with test broker.
- Trace correlation ID from outbox to broker.
- Check acknowledgments, retries, and consumer offsets.
- If DB integration passes yet system fails, inspect publisher config, broker credentials, routing keys, and retries.

**Acceptance tests**

- Verify user can place an order.
- Verify downstream fulfillment receives and handles the event if required by business criteria.
- Check final state observable through the workflow.

### 11.5. Worked Debugging Path

1. Confirm build and correlation ID for `ORD-204`.
2. Read order state and outbox within the same database/transaction context.
3. Build a small integration test calling the same application operation with equivalent data.
4. Test shows order commits while outbox record never appears.
5. Domain event unit tests pass; component recorder tests also pass.
6. Inspect integration configuration and discover the outbox adapter uses a different transaction manager.
7. Confirm hypothesis with commit/rollback tests: order transaction commits while outbox write rolls back separately.
8. Fix transaction boundaries so order and outbox commit atomically.
9. Add an integration test guarding atomicity.
10. Run system tests to verify publisher/broker/consumer and acceptance workflow.

This is an illustrative scenario. Root-cause conclusions are valid only after actual tests and configuration confirm them; never infer separate transaction managers merely from a missing message.

## 12. Second Worked Debugging Path: API and UI Display Different Values

### 12.1. Symptom

API returns an order total of 530,000 VND while the UI displays 500,000 VND.

### 12.2. Narrowing the Zone

| Checkpoint | Hypothetical result | Interpretation |
| --- | --- | --- |
| Unit: total calculation | 530,000 | Core calculation likely right for input |
| Component: checkout response model | 530,000 | Orchestration builds right output |
| API response | 530,000 | Server contract right at this boundary |
| Browser network response | 530,000 | Data reaching client is accurate |
| UI view model | 500,000 | Divergence occurs in client mapping/state |
| DOM / rendered text | 500,000 | User sees wrong value |

### 12.3. Workflow

1. Use the same order ID and correlation ID to verify API response.
2. Compare JSON fields against the UI view model.
3. Inspect selectors/mappings between `total_before_discount` and `total_after_discount`.
4. Add a component test for client mapping.
5. Add a UI acceptance regression test for total display.

Passing backend unit tests do not prove UI mapping works. Conversely, fixing only UI assertions without checking the API risks overlooking server-side data errors.

## 13. Sharing Fixtures Across Scopes

A multi-layered workflow may share logical data definitions, but should not share the same mutable object or database record across tests.

### 13.1. Fixture Factories and Canonical Data

Create parameterized entity factories:

```python
def make_order(
    order_id,
    region="LOCAL",
    total_after_discount=500_000,
    status="PENDING_CONFIRMATION",
):
    return {
        "order_id": order_id,
        "region": region,
        "total_after_discount": total_after_discount,
        "status": status,
    }


def test_order_factory_allows_boundary_case():
    order = make_order(
        order_id="ORD-TEST-001",
        total_after_discount=499_999,
    )
    assert order["total_after_discount"] == 499_999
```

Factories produce consistently structured data, while each test retains its own ID and state.

### 13.2. Sharing Immutable Fixtures

Safe to share:

- Schema versions.
- Read-only currency rules.
- Versioned static reference data.
- Test container/database server when each test has an isolated namespace/transaction.

Do not share directly:

- Mutable carts/orders/sessions.
- Mocks whose call histories are mutated by other tests.
- Fake clocks advanced by other tests.
- Consumer offsets or queue states.

### 13.3. Sharing Test Data Across Layers?

You can use the same logical dataset to ensure layers verify the same scenario, provided you distinguish:

- Shared fixture definitions.
- Separate resource instances per test.
- State transitions recreated per scope.
- Separate IDs/correlation IDs per run.

Never take output from a unit test and treat it as pre-existing state for an integration test; integration tests should set up preconditions appropriate to their own boundaries.

### 13.4. Cleanup and Test Ownership

- Unit: release objects/patches/clocks within test scope.
- Component: reset fakes/spies or instantiate fresh ones.
- Integration: transaction rollbacks, separate schemas, or record namespaces.
- System: create separate tenants/accounts/orders, clean up via allowed APIs or workflows.
- Acceptance: use managed test accounts and data; avoid deleting another scenario's data.

If cleanup fails, record and remediate orphaned resources; never let subsequent tests silently reuse stale state.

## 14. Designing a Test Matrix to Balance Scope

A test matrix links risks/claims to test layers and evidence.

| Claim / Risk | Unit | Component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- | --- |
| Shipping fee at threshold | Primary | Passes right input | Config/rule mapping if any | Representative checkout flow | Key user journeys |
| Atomic order + outbox save | Invariant/event creation | Orchestration | Primary | Order confirmation workflow | If part of business criteria |
| Payment request carries exact amount | Mapping rule | Call contract | Gateway contract/sandbox | Payment workflow | Payment journey |
| UI displays right total | Not directly suitable | Client view model | API contract | Browser/service flow | Primary |
| Race reserving last stock | Basic invariant | Request coordination | DB locking/transactions | Primary | User flow when needed |

The matrix does not require every cell to hold a test. Mark `N/A` where a scope is unsuitable; mark `gap` where a risk needs evidence that does not yet exist.

### 14.1. Selecting Supplementary Tests by Evidence Gaps

Examples:

- Unit passes, integration missing: add adapter/contract tests.
- Integration passes, system fails: add traces and cross-service orchestration tests.
- System passes, acceptance fails: check usability, user criteria, and realistic data.
- Acceptance passes yet security risk untested: add dedicated security tests.

Never add tests just to fill matrix columns. Every test must prove a claim or reduce a concrete risk.

## 15. Anti-Patterns When Combining Scopes

| Anti-pattern | Consequence | How to improve |
| --- | --- | --- |
| End-to-end tests only | Slow, hard-to-localize failures | Add unit/component/integration at boundaries |
| Unit tests only | Misses mapping, config, and protocols | Add contract/integration/system evidence |
| Repeating identical assertions at every layer | Slow, redundant suite | Have each layer verify a distinct part of the claim |
| Mocking all dependencies | Real integration goes untested | Use selective test doubles plus adapter tests |
| Drawing conclusions from a single log line | Logs can be incomplete or non-authoritative | Triangulate state, responses, events, and traces |
| Sharing mutable fixtures across tests | Order dependency and flakiness | Per-test factories/instances; immutable shared data |
| Reusing the same resource ID everywhere | State collisions and cleanup conflicts | Per-test/run IDs and namespaces |
| Assuming unit pass implies system pass | Ignores boundaries and configuration | Verify data across every boundary |
| Assuming system failure proves the last service is buggy | Detection point differs from fault location | Build timelines and narrow down via small tests |
| Adding system tests without correlation IDs | Hard to correlate evidence | Propagate correlation/test-run IDs across workflows |
| Serializing suites to mask shared state | Slows execution and hides races | Isolate resources; lock only with good reason |
| Ignoring test cleanup failures | Pollutes state for later runs | Track cleanup as an actionable outcome |

## 16. Practice Exercises and Reference Answers

### Exercise 1 — Choosing Scope

A tax function returns the wrong value when taxable amount equals the exact threshold. Both API integration and UI tests fail.

**Question:** Which scope should you start with, and which scopes should supplement it?

**Suggested Answer:** Start with unit tests using boundary inputs to verify the rule. Follow with component tests checking the application service passes the right amount; integration tests if data/config comes from DB/API; keep a representative system/acceptance case to prove the workflow.

### Exercise 2 — Evidence Triangulation

API returns HTTP `201`, database contains the order, yet downstream receives no event.

**Question:** Which points should be checked in order?

**Suggested Answer:** Read order state and outbox with the same correlation/transaction ID; verify event type/schema; then check publisher, broker acknowledgment, routing, and consumer. Do not blame the broker before checking whether the outbox contains the event.

### Exercise 3 — Boundary Contract

Consumer expects field `quantity` as a positive integer; provider sends string `"2"`.

**Question:** Which unit test could pass while integration still fails? What evidence is needed?

**Suggested Answer:** Domain unit tests passing integers directly will pass. Contract/integration tests must verify JSON serialization/deserialization, schemas, and validation at the boundary. Record the request payload and provider response.

### Exercise 4 — Shared Fixtures

A session-scoped fixture creates a mutable order. Unit, component, and integration tests all mutate that object's status.

**Question:** What is the risk and how should it be reorganized?

**Suggested Answer:** Tests contaminate state and become order-dependent. Share only factories or immutable reference data; create separate order instances per test/scope. Integration tests should seed their own DB records rather than reusing objects mutated by unit tests.

### Exercise 5 — Fault Localization

Unit and component tests pass. Database integration test fails because reading the order back lacks `shipping_fee`. System tests also fail.

**Question:** What is the first suspect area?

**Suggested Answer:** Inspect repository mapping, schema/migrations, column mapping, transaction commit, and read models. Compare the object sent to the repository against the row written and row read back. Do not start at the UI because integration already reproduced divergence at the persistence boundary.

### Exercise 6 — System Tests Fail While Small Layers Pass

Unit, component, and contract tests pass; system tests fail only on staging.

**Question:** What needs checking?

**Suggested Answer:** Deployment/config/feature flags, service discovery, credentials, routing, async timing, data state, environment drift, and topology. Use correlation traces with identical test inputs; verify contract tests actually target the same versions/configs as staging.

### Exercise 7 — Distinguishing Detection Point from Root Cause

UI displays the wrong total. Network response is accurate; client view model is wrong.

**Question:** What are the detection point, fault location, and regression scope?

**Suggested Answer:** Detection point is the UI rendered value; fault location is likely client mapping/view model after receiving the response; confirm via trace/debug. Add a unit/component test for mapping and an acceptance regression test for total display.

### Exercise 8 — Building a Test Matrix

An invoice creation workflow validates amount, generates ID, retrieves timestamp, saves to DB, and emits an event.

**Question:** How should evidence be distributed across layers?

**Suggested Answer:**

- Unit: amount validation and invoice state given injected ID/time.
- Component: application orchestration, repository/event ports.
- Integration: SQL mapping, transactions, outbox schema.
- System integration: publisher, broker, and consumer.
- Acceptance: user creates and views the invoice per workflow.

### Exercise 9 — Is One Log Line Enough?

Logs read `"OrderConfirmed published"`, yet the consumer sees no message.

**Question:** What evidence should be triangulated?

**Suggested Answer:** Determine whether the log was written before or after broker acknowledgment; inspect outbox, publish attempts, broker ack, routing key/topic, consumer group/offset, correlation ID, and retry/dead-letter queue. A single log line does not prove the broker received the message.

## 17. Checklist for Building a Scope Strategy

### Risks and Claims

- [ ] Every test maps to a specific requirement/risk or claim.
- [ ] Oracles and expected results have documented sources/versions.
- [ ] Boundaries where defects may appear are identified.
- [ ] Areas lacking evidence are recorded.

### Layer Allocation

- [ ] Unit tests cover logic, invariants, and boundary values.
- [ ] Component tests cover orchestration and meaningful interactions.
- [ ] Integration tests verify adapters, schemas, protocols, persistence, and transactions.
- [ ] System tests verify service collaboration and workflows.
- [ ] Acceptance tests verify critical business/user criteria.
- [ ] Broad assertions are not repeated across every layer without adding new evidence.

### Evidence Triangulation

- [ ] Responses, state, events, logs/traces, and UI are selected according to claims.
- [ ] Sources are correlated using appropriate IDs/correlation IDs.
- [ ] Independent, corroborating, and derived evidence are distinguished.
- [ ] Inferences do not overreach the observation point.

### Fixtures and Isolation

- [ ] Shared fixtures are genuinely immutable or have clear ownership.
- [ ] Mutable state is created separately per test/scenario.
- [ ] Resource IDs/namespaces do not collide.
- [ ] Cleanup respects ownership and handles failures.
- [ ] Integration/system tests have representative data and environments.

### Debugging and Maintenance

- [ ] Failures can be narrowed from system down to boundary/component/unit.
- [ ] Small tests exist to reproduce the same claim.
- [ ] Detection point is distinguished from fault location/root cause.
- [ ] Regression tests sit at layers capable of catching recurrences.
- [ ] Test matrices are updated when risks/contracts change.

---

## Key Takeaways

Combining test scopes produces complementary evidence: unit tests verify rules, component tests verify orchestration, integration tests verify boundary contracts and persistence, system tests verify service coordination, and acceptance tests verify business objectives. Triangulate responses, state, events, logs, traces, and UI using shared identifiers to avoid concluding from a single signal. Share immutable fixtures when safe, isolate mutable state, and clean up by ownership. When failures occur, start from claims and evidence, build a timeline, inspect boundaries, create a small test, and narrow down the fault zone; the detection point is not automatically the root cause. **A strong strategy does not run every test at every layer—it places the right evidence at the right boundary to both detect defects and localize root causes at reasonable cost.**
