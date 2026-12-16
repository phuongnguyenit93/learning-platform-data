# Do Not Equate Every Test over HTTP or a Database with a Fixed Level

## 1. Protocols and Technologies Do Not Automatically Decide Test Levels

An order API development team has three tests:

1. The first sends an HTTP request to the quote creation route. Dependencies are replaced with fakes, data is prepared in memory, and the test checks only the pricing component's response.
2. The second also sends an HTTP request to that route, but uses a real test database to verify transactions, constraints, and persisted data.
3. The third uses a browser to run a journey from login, selecting products, sandbox payment, to viewing orders; behind it lie multiple services and databases.

All three tests may send HTTP requests. Yet they test vastly different scopes: the first focuses on a component with controlled boundaries; the second checks interaction between the application and persistence; the third tests a broader system journey.

Similarly, a test may query a database while checking only a single adapter or component. Another test may check an entire user journey and use a real database as part of the system. Simply seeing keywords like HTTP, SQL, database, REST, or browser is not enough to determine the test level.

**Test level is determined primarily by the target/scope under evaluation, the component boundaries included, the interactions to verify, and the test objective.** HTTP and databases are interfaces, technologies, or execution mechanisms; they do not automatically assign the label unit, component, integration, or system.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing foundations from error, defect, failure through verification, validation, levels, and test types; learn to design test cases, prepare data/environments, choose manual or automated testing, log defects, and evaluate coverage by risk. This lesson belongs to the **Levels and Scope** chapter, focusing on accurately classifying tests when they traverse HTTP or databases.

After this lesson, you can:

- Distinguish test levels from test types, protocols, and execution tools.
- Define the scopes of unit, component, integration, system, and acceptance testing.
- Classify an HTTP or database test based on its actual boundaries and objectives.
- Explain why the same endpoint or SQL query can be tested at multiple levels.
- Design unit, component, integration, and system test examples for the same business rule.
- Select databases, test doubles, HTTP clients, and environments matching the evidence needed.
- Avoid mislabeling tests, misreporting coverage, or missing risks at integration boundaries.

## 2. Distinguishing Test Levels, Types, Techniques, and Mechanisms

These concepts are related yet do not substitute for one another:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Test level** | Which scope/target is being tested? | Unit, component, integration, system, acceptance |
| **Test type** | Which characteristic or risk is being evaluated? | Functional, performance, security, usability, reliability |
| **Test technique** | On which method was the test designed? | Equivalence partitioning, boundary value analysis, decision table, state transition |
| **Interface/protocol** | Through what do components exchange data? | HTTP, REST, GraphQL, gRPC, SQL, message queue |
| **Tool/mechanism** | What is used to execute or observe? | API client, browser automation, test runner, database client |
| **Environment** | Where and with which dependencies does the test run? | In-process, container, test DB, staging, sandbox |

For example, a **performance** test can run at the component level to measure a pricing service, or at the system level to measure all of checkout. A **security** test can check a policy function at unit level, API permissions at integration level, or system journeys at system level. The HTTP protocol does not decide whether a test is functional, security, or performance.

### 2.1. One Test Case Can Carry Multiple Labels

Example:

> Send an HTTP request to the order creation API, use a real test database, send two concurrent requests with the same idempotency key, and verify only one order is created.

This test can be described using multiple attributes:

- Level: integration test if the primary objective is checking interactions between API/service and database under concurrent conditions.
- Type: functional, concurrency, or reliability depending on the primary question.
- Interface: HTTP.
- Dependency: real database in the test environment.
- Technique: concurrency test, state/invariant checking.

Applying multiple labels makes reporting more accurate. There is no need to force every test into a single label, yet **the primary level and primary objective** must be stated clearly to avoid double-counting coverage or causing confusion.

## 3. Common Test Levels

Organizations may use slightly different names and boundaries. A practical distinction:

| Level | Target / Scope | Primary Question | Example |
| --- | --- | --- | --- |
| **Unit testing** | Small unit or logic with clear responsibility | Is local logic accurate for defined inputs/states? | Function checking idempotency keys or calculating fees |
| **Component testing** | A bounded component with collaborating internal parts | Does the component fulfill its contract and behavior? | Pricing component comprising validator, calculator, and mapper |
| **Integration testing** | Communication/interaction between components or systems | Do parts connect and coordinate properly? | API service writes data to a real test database |
| **System testing** | Integrated system as a product | Does the system meet functional and non-functional requirements? | Checkout journey across multiple services |
| **Acceptance testing** | Product/capability against acceptance criteria and user/business goals | Do accepting parties have sufficient evidence to accept? | UAT for ordering and refund workflows |

### 3.1. Unit Testing

Unit testing focuses on a small unit, typically isolating external collaborators to verify local logic and contracts. It is usually fast, repeatable, and clearly indicates fault areas.

Example: `calculate_shipping_fee(tier, net_amount)` accepts membership tier and post-discount total, returning shipping fees. Tests can verify values just below, at, and above thresholds without HTTP or database calls.

Unit tests do not need to be completely devoid of frameworks or other objects. What matters is that logic scope is well-defined and dependencies do not accidentally cause the test to exercise a larger system than intended.

### 3.2. Component Testing

Component testing checks a component composed of collaborating internal units. The component may expose an API, module, or dedicated interface. Internal parts usually run for real; external dependencies can be replaced or controlled.

Example: testing Pricing Component through an internal route or in-process HTTP adapter, with promotion provider stubbed and repository faked. The test verifies validation, membership rules, discounts, shipping fees, and response mapping coordinate properly.

### 3.3. Integration Testing

Integration testing focuses on boundaries between components, where contracts, serialization, transactions, configs, or timing can go wrong.

Example: order creation API calls a real repository, writes transactions to a test PostgreSQL DB, and publishes events to a test message broker. The test verifies schemas, transactions, and cross-component data consistency.

### 3.4. System Testing

System testing checks the integrated product within system scope. It may use HTTP APIs, browsers, databases, and multiple services, yet the objective is whole-system behavior per requirements.

Example: customer logs in, chooses products, enters a voucher, checks out via payment sandbox, receives confirmation, and views order history.

### 3.5. Acceptance Testing

Acceptance testing evaluates the product against user/business/contractual/operational acceptance criteria. It may execute via UI, API, or business workflows. Calling HTTP does not automatically make a test an acceptance test; clear acceptance criteria and objectives are required.

## 4. Why HTTP Does Not Equal Integration Testing

HTTP is a communication protocol. A test sending an HTTP request can verify an in-process handler function, a component, multiple integrated services, or the whole system. Look at what actually lies inside scope.

### 4.1. Different HTTP Scenarios

| Scenario | Components Included | Typical Appropriate Level | Reason |
| --- | --- | --- | --- |
| Directly calling request-handler function with fake dependencies | A small handler/logic | Unit | Does not test real HTTP communication; target is logic |
| Using in-process test client calling route, external dependencies faked | Router, required middleware, and component | Component | Tests component via in-process HTTP interface |
| Calling API service and real test database | API, service, persistence adapter, DB | Integration | Checks app–database boundary and side effects |
| Calling API through gateway, auth service, and multiple backends | Multiple services and real communication | Integration or system depending on scope | If goal is inter-service contract, integration; if evaluating overall product, system |
| Using browser to run user journey across HTTP backends | UI, API, services, database, and possibly sandbox provider | System/E2E | Scope is complete system journey |
| Business users executing acceptance scenarios via UI/API | Workflows and acceptance criteria | Acceptance/UAT | Goal is acceptance decision per needs/criteria |

### 4.2. An In-Process HTTP Test Can Be a Component Test

A framework may provide a test client sending requests to a router without opening sockets or booting a standalone server. Requests still traverse routing, middleware, serialization, and handlers. If these parts together form a bounded component, the test can be classified as a component test.

Pseudocode example:

~~~python
def test_quote_endpoint_returns_pricing_breakdown(test_client):
    response = test_client.post(
        "/quotes",
        json={
            "tier": "Gold",
            "gross_amount_vnd": 410_000,
            "discount_vnd": 10_000,
        },
    )

    assert response.status_code == 200
    assert response.json()["net_amount_vnd"] == 400_000
    assert response.json()["shipping_fee_vnd"] == 0
~~~

This is illustrative. If `test_client` runs the router in-process and external dependencies are faked, the test primarily checks the component through an HTTP adapter. It does not prove a real server, network, gateway, or real database works properly.

### 4.3. An HTTP Test Can Be an Integration Test

If a test starts the API service, uses an HTTP client, and connects to a real database in the test environment, scope crosses multiple boundaries. When the goal is verifying API and persistence coordination, this is a suitable integration test.

~~~python
def test_create_order_persists_order(api_client, test_database):
    response = api_client.post(
        "/orders",
        json={"customer_id": "cust-test-01", "items": [{"sku": "A-01", "qty": 1}]},
    )

    assert response.status_code == 201
    order_id = response.json()["order_id"]
    saved = test_database.fetch_order(order_id)
    assert saved.status == "PENDING_PAYMENT"
~~~

What decides the level is checking the API contract and real database, not the presence of HTTP headers on the request.

### 4.4. An HTTP Test Can Be a System or Acceptance Test

If a test spans multiple services and a user journey, the goal may be system testing. If representative users execute tasks and evaluate acceptance criteria, it may be UAT. The exact same HTTP protocol can appear at multiple levels.

**Classification question:** If you removed HTTP and called the function directly, could the test still check its main goal? If not, the HTTP interface may be a key part of the contract. Still, that alone does not tell the level; examine the range of components and test objective.

## 5. Why Querying a Database Is Not Automatically System Testing

A database stores or manages state. Tests can access a database at multiple levels, from verifying a single repository to checking a whole product journey.

### 5.1. Different Database Scenarios

| Scenario | Objective | Typical Appropriate Level |
| --- | --- | --- |
| Unit testing domain logic using fake repository, no DB access | Check local rules | Unit |
| Testing a repository/DAO against real test DB to verify SQL, mapping, constraints | Check persistence adapter | Component or integration depending on defined boundary |
| Testing service with transactions, repository, and DB | Check service–persistence interaction | Integration |
| Testing migration from old schema to new schema on temp DB | Check migration/schema and compatibility | Component or integration |
| Checking DB during UI checkout journey across multiple services | Evaluate whole system and final data | System/E2E |
| Reconciling data post-workflow against handover criteria | Evaluate acceptable outcomes | Acceptance or system depending on participants and objective |

### 5.2. Unit Tests Do Not Need a Real Database for Every Rule

Suppose a service decides whether an order can be canceled. Unit tests can pass state and timestamps directly:

~~~python
def test_paid_order_can_be_cancelled_before_dispatch():
    policy = CancellationPolicy()
    decision = policy.can_cancel(
        order_status="PAID",
        dispatched=False,
    )
    assert decision.allowed is True
~~~

This test checks a domain rule. It does not need a DB unless the goal is verifying SQL, transactions, or mapping.

### 5.3. SQL or Repository Tests with Real DBs Usually Check the Persistence Boundary

If the goal is verifying SQL queries, indexes, constraints, isolation, or transactions, use a database with suitable semantics. An in-memory fake cannot prove those behaviors.

Example:

~~~python
def test_order_repository_enforces_unique_external_payment_id(test_db):
    repository = OrderRepository(test_db)
    repository.save(order_with_payment_id("pay-001"))

    with raises(UniqueConstraintViolation):
        repository.save(another_order_with_payment_id("pay-001"))
~~~

This is pseudocode. Depending on scope, the test can be called a repository component test or an integration test between repository and database. Record the DB engine/version and boundary under test.

### 5.4. A Real Database Does Not Automatically Make a Test a System Test

A test can spin up a PostgreSQL container yet verify only a single repository. Its scope remains narrower than the whole system. Conversely, a system test may check solely via API without querying the DB directly; that does not disqualify it as a system test if the goal is whole-system behavior.

Crucially, avoid using the database as the sole oracle when requirements specify user behavior. A record can be stored with the right structure while the UI still displays wrong info or the business workflow fails to finish.

## 6. Example Matrix: Same Requirement, Multiple Levels

Consider an illustrative requirement:

> "One idempotency key creates at most one order for the same checkout intent."

| Level | Test Object / Scope | Test | Evidence |
| --- | --- | --- | --- |
| Unit | Key-checking or key-handling domain function | If key already exists, return decision not to create anew | Function output and domain state |
| Component | Checkout component with validator, order builder, and idempotency handler | Call component twice with same key, external dependencies faked | One order in fake repository, consistent response |
| Integration | Checkout service + DB transaction/unique constraint | Send two parallel requests with same key to service and test DB | Record count, transaction outcome, constraint errors |
| System | UI/API and related services | Customer clicks place order, response lost, reloads/retries same key | Journey creates no duplicate order, status queryable |
| Acceptance | Users/business evaluate behavior when checkout outcome is unclear | Run connection-loss scenario and inspect next-step guidance | Task completed, user understands status and acceptance criteria |

Each level yields different evidence. Unit tests prove key logic works, yet not DB unique constraints or transactions. Integration tests verify the DB rejects duplicates, yet not whether users understand messages. Acceptance tests check experience, yet do not replace deep technical concurrency tests.

### 6.1. One Risk Requiring Multiple Levels

~~~mermaid
flowchart TD
    R["Risk: same checkout intent creates multiple orders"]
    R --> U["Unit: idempotency logic"]
    R --> C["Component: checkout component"]
    R --> I["Integration: service + DB + transaction"]
    R --> S["System: UI/API + services"]
    R --> A["Acceptance: customer understands and retries safely"]
    U --> E["Synthesized risk-based evidence"]
    C --> E
    I --> E
    S --> E
    A --> E
~~~

There is no need to write every level for every risk. Pick levels yielding required evidence, balancing severity, probability, detectability, and test cost.

## 7. Classifying Tests by Questions, Not Keywords

When reviewing a test case, answer sequentially:

1. **Objective:** What does the test need to prove?
2. **Test object:** Which component or system is the primary target?
3. **Boundaries:** Which components run for real inside scope?
4. **Interactions:** Does the test verify communication between parts?
5. **Dependencies:** Are database, network, and external services real, fake, stub, or mock?
6. **Oracle:** Does expected result come from requirements, contracts, invariants, or which criteria?
7. **Environment:** Does the test run in-process, container, staging, or production?
8. **Limitations:** What has this test not proven?

### 7.1. Reference Decision Tree

~~~mermaid
flowchart TD
    A["Start: test case to classify"] --> B["Primary goal is logic of a small unit?"]
    B -->|Yes| C["Unit test"]
    B -->|No| D["Goal is behavior of a bounded component?"]
    D -->|Yes| E["Component test"]
    D -->|No| F["Goal is communication between components?"]
    F -->|Yes| G["Integration test"]
    F -->|No| H["Evaluating integrated system as a product?"]
    H -->|Yes| I["System test"]
    H -->|No| J["Evaluating acceptance/user/business criteria?"]
    J -->|Yes| K["Acceptance test"]
    J -->|No| L["Clarify objective and scope before labeling"]
~~~

This is a mental guide, not a rigid taxonomy tree. A test can sit on the component/integration or system/acceptance border depending on objectives and team conventions. If two levels describe it reasonably, record primary label, secondary label, and rationale.

### 7.2. Quick Classification Examples

| Test Description | Do Not Conclude Solely From | Classification to Consider |
| --- | --- | --- |
| Call HTTP route with fake repository | HTTP | Component test if testing router + component; unit if calling logic directly |
| Query DB to verify unique constraint | SQL/DB | Component/repository or integration depending on boundary |
| Call REST API through gateway and two services | REST | Integration if goal is communication; system if goal is whole-system behavior |
| Create order using browser automation | Browser | System/E2E; acceptance if users/acceptance criteria are primary goal |
| Run SQL migration and compare schemas | Database | Component/integration per migration scope and involved parts |
| Call API 1000 times measuring latency | HTTP | Performance test; component or system level depending on load scope |

## 8. Choosing Test Doubles and Dependencies by Level

Test doubles help isolate elements outside the boundary. Yet replacing too many dependencies can prevent the test from checking the very interaction posing risk.

### 8.1. Selection Table

| Dependency | Unit Test | Component Test | Integration Test |
| --- | --- | --- | --- |
| HTTP client/external service | Stub/mock to control responses | Fake/stub if outside component | Can call sandbox or contract-compatible test service |
| Database | Usually fake repository or in-memory state | Can use fake if persistence is outside component | Use suitable test DB to verify SQL/transactions/schemas |
| Clock | Fixed clock or injectable time provider | Fixed clock when reproducing state | Check timezone/clock behavior with suitable integration config |
| Message broker | Fake publisher/consumer | Can use in-memory adapter | Real test broker or container when risk lies in delivery/ordering |
| File system | Fake abstraction or temp file | Temp directory if component processes files | Check real permissions, encoding, storage adapter |

There is no rigid formula. Pick dependencies based on objective. If verifying SQL queries, a fake repository destroys evidence. If verifying only discount rules, connecting a real database adds cost without adding value.

### 8.2. Note Boundaries in Test Names and Metadata

Examples:

~~~text
TC-PRICE-UNIT-01
  Objective: shipping fee threshold logic
  Dependencies: no DB/network; direct inputs

TC-PRICE-COMP-02
  Objective: pricing component and response mapping
  Dependencies: fake customer repository, stub promotion provider

TC-PRICE-INT-03
  Objective: pricing API writes/reads data via PostgreSQL
  Dependencies: API process + real test PostgreSQL

TC-CHECKOUT-SYS-04
  Objective: system-wide checkout journey
  Dependencies: browser + API + services + payment sandbox
~~~

IDs are examples. Metadata should capture boundaries, dependency mode, environment, and oracle so others understand what the test actually proves.

## 9. Selecting Levels by Risk and Cost

Wider tests are not always better. Wide tests usually give more realistic evidence yet setup, runtime, and diagnosis can be costly. Narrow tests are fast and pinpoint causes clearly, yet have interaction limits.

### 9.1. Weighing by Risk Type

| Risk | Often Valuable Levels | Why |
| --- | --- | --- |
| Wrong pricing formula | Unit + component | Quickly check many boundaries and rule coordination |
| API serializes wrong field | Component/API contract + integration | Check adapters, schemas, and compatibility |
| Non-atomic transaction | Integration | Needs suitable DB/transaction semantics |
| Two services out of state sync | Integration + system | Needs checking communication and overall flow |
| User misunderstands order status | Acceptance/UAT + system | Needs observing tasks and messaging |
| Overall checkout latency too high | System performance | Multiple services and dependencies affect outcome |
| Data access authorization | Unit policy + API integration + system/security | Needs testing logic and real protection boundaries |

### 9.2. Use Multiple Levels While Avoiding Pointless Duplication

One important rule can be tested at multiple levels with distinct goals:

- Unit tests cover many data combinations and boundaries.
- Component tests verify internal parts coordinate.
- Integration tests verify real DB, API, or message contracts.
- System tests verify journeys and side effects.
- Acceptance tests verify users/business meet objectives.

Do not copy the exact same scenario identically across every level if it adds no new evidence. Nor skip testing a risky boundary merely because unit tests passed.

### 9.3. Optimizing Feedback Loops

A sensible suite typically runs:

- Fast unit tests and suitable component tests in frequent feedback loops.
- Integration tests on changes and in CI.
- System/E2E and acceptance tests at suitable milestones, or for high-risk journeys.
- Performance, security, resilience tests per schedule and change impact.

This is an organizational suggestion, not a mandatory schedule. Event-driven or multi-database systems may need more integration tests; algorithmic libraries may lean heavily on unit/property-based tests.

## 10. Coverage: Classify Accurately to Avoid Misreporting

If a team calls every HTTP test an integration test, integration test counts get inflated. If every test touching a DB is called a system test, reports no longer show which boundaries were verified.

### 10.1. Coverage by Level and by Risk Are Two Different Dimensions

| Perspective | Question |
| --- | --- |
| Unit coverage | Which logic/units have tests? Which branches and boundaries ran? |
| Component coverage | Which components/contracts were tested? |
| Integration coverage | Which communication boundaries were tested with appropriate dependencies? |
| System coverage | Which journeys or system requirements were tested? |
| Acceptance coverage | Which acceptance/user criteria have evidence? |
| Risk coverage | Which critical risks have matching tests and current results? |

A single risk ID can be protected across multiple levels. Report by risk and describe evidence at each level rather than summing test counts across all levels into a meaningless overall ratio.

### 10.2. Reporting Example

Suppose there are 12 tests:

- 5 unit tests: 5 PASS.
- 3 component tests: 2 PASS, 1 FAIL.
- 2 integration tests: 1 PASS, 1 BLOCKED.
- 1 system test: PASS.
- 1 acceptance test: NOT RUN.

Proper reporting states each group and status. Do not write "11/12 tests passed" because BLOCKED, NOT RUN, and FAIL do not carry the same meaning. Nor conclude the system passed because 8 tests PASSED when critical integration and acceptance checks are missing.

### 10.3. Coverage Is Not the Sole Evidence

A component with 100% line coverage never tested against a real database can still harbor transaction bugs. A PASSing integration test may cover only happy paths without concurrency. A PASSing system test does not prove all roles and boundary data. Coverage must tie to oracles, conditions, builds, environments, and risks.

## 11. Process for Classifying a New or Existing Test

1. **Read test basis:** identify requirements, risks, and behavior to prove.
2. **Identify test object:** function, component, API adapter, service, system, or business workflow.
3. **Draw boundaries:** list real running parts and replaced parts.
4. **Identify interaction goal:** does the test verify contracts between parts?
5. **Record environment and protocols:** HTTP/SQL/message queue, process/container, real/fake DB.
6. **Choose primary level:** based on scope and objective, not keywords.
7. **Attach secondary types/techniques:** functional, security, performance, boundary, concurrency...
8. **Define oracle and evidence:** which outcome proves behavior?
9. **Record limitations:** what has the test not proven?
10. **Review classification:** ensure test name, metadata, and reporting accurately reflect scope.

### 11.1. Test Scope Description Template

~~~text
Test ID: TC-ORDER-INT-07
Objective: Verify order creation API and database maintain consistent state
Primary level: Integration
Type: Functional + concurrency
Test object: Order service and persistence adapter
Real running boundary: HTTP API, service, repository, test PostgreSQL
Replaced dependencies: Payment provider stub
Condition: Two requests with same idempotency key sent concurrently
Oracle: One order created; response matches contract; DB has no duplicate records
Evidence: Request IDs, responses, transaction/query results
Limitations: Real gateway and UI journey not tested
~~~

This template helps reviewers understand what the test does and prevents wrong assumptions from file names or frameworks alone.

## 12. Common Mistakes

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "Tests calling HTTP are always integration tests." | HTTP is a protocol; tests may check just one component via adapter | Look at boundaries and real interactions |
| "Tests querying DB are always system tests." | May verify only one repository or migration | Identify test object and scope |
| "Using a real database always makes tests better." | Real DBs add realism yet are unnecessary for every goal | Use real DBs when persistence semantics need verification |
| "Mocking the database means unit test." | Test may still verify an entire component | Examine internal scope and objective |
| "API tests only need status code assertions." | Status codes do not prove bodies, data, or side effects are right | Check contracts and necessary invariants |
| "Component and integration tests are always cleanly separated." | Boundaries depend on architecture and conventions | Clearly state objectives, components, and dependencies |
| "Browser tests are acceptance tests." | Browser is a tool; tests can be technical system/E2E | Acceptance requires user/business criteria as objective |
| "Every test has one fixed level in all contexts." | A test can check multiple goals or boundaries | Record primary level and secondary labels with rationale |
| "All tests must follow a fixed test pyramid." | Architectures and risks differ | Distribute by value, cost, and feedback |
| "Test PASS means all production integration is fine." | Environments and dependencies can differ | State limits, add contract/production observability |

## 13. Practice Exercises

### Exercise 1 — Classifying an HTTP Test

A test uses an in-process test client to call `POST /quotes`. Database and voucher service are faked. The test verifies validation, fee calculation, and JSON response.

**Question:** Which level is this? What has it not proven?

**Hint:** Usually a component test if route, required middleware, and pricing logic are tested as a component; could be narrower if testing only one handler. Does not prove real DB, network/gateway, voucher provider, or system journey.

### Exercise 2 — Classifying a Database Test

A test spins up a PostgreSQL container, runs a real repository, and checks that a unique constraint prevents two records with the same external payment ID.

**Question:** Can this be called a system test? Why?

**Hint:** Not necessarily. If testing only repository and DB contract, it is usually a repository component or integration test. It has not tested the whole system.

### Exercise 3 — Same Requirement, Multiple Levels

Requirement: "One idempotency key creates only one order."

Design one unit test, one component test, one integration test, and one system test. For each, specify boundaries, dependencies, and oracle.

**Hint:** Unit tests key logic; component tests checkout component with fake repository; integration tests service + DB transaction; system executes retries via UI/API across services. Shared oracle is no duplicate orders/side effects, while evidence differs per level.

### Exercise 4 — Spotting Mislabeled Tests

A team reports "80 integration tests" because all 80 tests use an HTTP client. Upon review, 50 call an in-process router with fake dependencies, 20 use a real test DB, and 10 traverse a gateway and multiple services.

Propose how to reclassify and what info to add.

**Hint:** 50 may be component/API adapter tests; 20 are usually integration if checking service–DB; 10 are integration or system depending on goal. Record test object, boundaries, dependencies, oracle, and primary level.

### Exercise 5 — Choosing Levels by Risk

Risk: "Two staff members confirm the exact same final slot and the system creates two bookings."

**Question:** Are unit tests enough? What other tests are needed?

**Hint:** Unit tests can verify capacity rules, yet cannot verify concurrency/transactions. Integration tests with appropriate database/locking are needed, plus potentially system tests for the staff workflow and displayed status.

### Exercise 6 — Writing a Clear Scope Description

Pick an existing test in your project. Rewrite it using the template in Section 11.1, specifying:

- Test object and primary level.
- Whether HTTP/SQL/message queues are used.
- Which dependencies run for real vs. are replaced.
- Oracle and evidence.
- Unproven limitations.

**Hint:** Writing only "API test" or "DB test" is insufficient. State which contract, boundary, and conclusions the test supports.

## 14. Level and Scope Review Checklist

- [ ] Test objective is clearly written, not just tools or protocols.
- [ ] Test object and component boundaries are defined.
- [ ] Test level is distinguished from type, technique, and mechanism.
- [ ] Real/fake/mock dependencies are documented.
- [ ] HTTP requests are not automatically labeled integration.
- [ ] Database queries are not automatically labeled system.
- [ ] If using a real DB, goal is clarified as query, transaction, schema, or whole system.
- [ ] If using HTTP, scope is clarified as route/component, service integration, or system journey.
- [ ] Oracle has a verified source and strong assertions.
- [ ] Coverage is calculated by level and risk with clear denominators.
- [ ] Results tie to build, environment, and evidence.
- [ ] Test limitations are stated to avoid over-generalizing conclusions.

## 15. Key Takeaways

**HTTP and databases describe how software exchanges or stores data; they do not automatically determine test levels.** An HTTP test can be a component, integration, system, or acceptance test. A database test can be a component/repository test, integration test, or part of a system test. The level depends on test object, boundaries, interactions, and evidence objectives.

When classifying, start from the question to prove, identify what runs for real vs. what is replaced, and only then choose a label. Doing so helps teams design the right tests, read coverage accurately, spot real gaps, and avoid over-interpreting results from a test checking only one piece of the system.
