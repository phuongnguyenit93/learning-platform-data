# Identifying Missing Evidence When Tests Use Test Doubles

Test doubles help test a component without calling every real dependent system. A mock can confirm a service sent the right command; a stub can return a predetermined payment error; a fake repository can store data in memory so tests run fast and reliably. These techniques are very useful, yet they only supply evidence for the subset of behavior the test double simulates or observes.

If a test calls a mock payment gateway and receives a success outcome, that does not prove the real payment gateway collected funds. If a fake repository accepts a record, that does not prove the real database has matching constraints, transactions, or data types. If a partner service stub returns the expected JSON, that does not prove the two systems are genuinely compatible when integrated.

Therefore, when reading test results that use test doubles, testers must ask: **what evidence did the test produce, what scope does that evidence cover, and what evidence is still missing before we can trust real-system behavior?**

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating coverage by risk. This lesson focuses on evaluating evidence limits when using mocks, stubs, fakes, or other test doubles, and identifying the complementary testing layers needed.

After this lesson, learners will be able to:

- Explain test doubles and distinguish dummy, stub, fake, spy, and mock.
- Pinpoint which behavior is actually tested and which behavior is simulated.
- Distinguish evidence about the logic of the component under test from evidence about integration, infrastructure, and external systems.
- Recognize the risk of false confidence when test doubles are too simplistic or diverge from real contracts.
- Build a claim–evidence matrix to expose evidence gaps.
- Choose contract tests, integration tests, component tests, or end-to-end tests to supply missing evidence.
- Design test doubles with clear boundaries, avoiding over-mocking and checking unstable implementation details.
- Document test-run limitations in quality reports and release risk assessments.

## 1. What Is a Test Double?

A **test double** is a replacement object or component used in testing to play the role of a dependency. A dependency can be a database, external API, message broker, email system, clock, file system, payment service, or another module.

Test doubles help control test conditions. Testers can make a dependency return deterministic results, produce repeatable errors, record calls, or stand in for an expensive service. As a result, tests stay focused on the logic of the component under test.

For example, an ordering service needs to call a payment gateway. In unit tests, the team can replace the gateway with a test double to simulate:

- Successful payment.
- Card declined.
- Request timeout.
- Gateway returning an invalid response.
- User resending the same request.

These scenarios can be tested quickly without creating live transactions. However, test doubles do not prove the real gateway responds as simulated or that the system can reach the gateway in the deployed environment.

### 1.1. Why use test doubles?

Common reasons:

- **Speed:** avoid calling slow network services or databases in every unit test.
- **Stability:** eliminate reliance on networks, shared data, or external systems.
- **Controllability:** trigger rare errors, timeouts, or hard-to-reproduce states.
- **Isolation:** pinpoint whether a failure stems from the component under test or a dependency.
- **Cost:** avoid creating transactions, sending notifications, or consuming real resources.
- **Security and data safety:** avoid sending test data to live systems unnecessarily.

These are benefits for organizing testing. They do not automatically increase evidence regarding the correctness of the replaced dependency.

### 1.2. Component under test and dependencies

Suppose Order Service calls Payment Gateway and Order Repository:

~~~text
Client
  |
  v
Order Service  <--- component under test
  |       |
  v       v
Payment   Order Repository
Gateway   / Database
~~~

In unit tests, Payment Gateway and Order Repository can be replaced with test doubles. Tests focus on verifying Order Service makes right decisions upon receiving predetermined dependency outcomes.

In that case, evidence primarily applies to:

- Rules inside Order Service.
- How Order Service reacts to simulated dependency outcomes.
- Calls observed by the tests.

Evidence does not automatically apply to:

- Connectivity to the real Payment Gateway.
- Actual request/response structure of the gateway.
- Transactions and constraints of the real database.
- Networking, authentication, timeouts, and retries between systems.
- End-to-end behavior of the complete ordering flow.

## 2. Types of Test Doubles and the Evidence They Provide

Terms can vary slightly across books, frameworks, and engineering teams. What matters is understanding each double's role in a specific test.

| Type | Primary Role | Evidence Typically Obtained |
| --- | --- | --- |
| **Dummy** | Passed in to satisfy an interface yet unused in the test. | Component can be instantiated or invoked under test config; dummy usually supplies no meaningful behavioral evidence. |
| **Stub** | Returns predefined data or errors. | Component under test reacts properly to simulated dependency outcomes. |
| **Fake** | Has a simple implementation that works within a bounded scope. | Logic can interact with a replacement model, such as an in-memory repository. |
| **Spy** | Records calls, arguments, or interaction counts. | Component performed the observed interaction under test conditions. |
| **Mock** | Defines interaction expectations and fails the test if unmet. | Component called the dependency per the interaction contract configured by the test. |

### 2.1. Dummy

A dummy is a placeholder value passed in that does not participate in the behavior the test verifies. For instance, if a constructor requires a Logger object yet the test does not check logging, a dummy logger can be passed.

A dummy does not prove logging works. If logging is an important requirement, another test must check logging configuration and output.

### 2.2. Stub

A stub returns predefined outcomes when called. For instance, a Payment Gateway stub always returns **APPROVED** status.

The test can prove Order Service handles the **APPROVED** outcome properly per written rules. It does not prove the real gateway will approve transactions, that responses match real schemas, or that requests succeed over the network.

### 2.3. Fake

A fake is a simple implementation capable of executing part of a real dependency's behavior. For instance, an in-memory repository stores objects in a map instead of a relational database.

A fake can be useful for testing retrieval logic or application workflows. However, it may omit simulating:

- Transactions and isolation levels.
- Constraints, indexes, and collation.
- SQL queries and how the ORM translates expressions.
- Locking, deadlocks, and concurrent update contention.
- Data types, null semantics, and migrations.
- Performance under large data volumes.

### 2.4. Spy

A spy records what occurred, such as call counts, arguments, ordering, or sent data. Spies are useful when verifying an interaction without imposing too many upfront expectations.

For instance, a spy can record that the service sent an **OrderConfirmed** event with the right order ID. That proves the event was sent to the spy in the test. It does not prove the real broker received, durably persisted, or delivered the event to consumers.

### 2.5. Mock

Mocks normally define specific expectations: which method must be called, with what arguments, how many times, and in what order.

A mock can prove the component under test conforms to the interaction contract configured in the test. If expectations are written inaccurately or merely mirror the current implementation, tests can still pass while business behavior is wrong.

For instance, a test requires the email mock to be called once after an order is confirmed. That does not prove the email reached the recipient's inbox, renders properly across all clients, or avoided the spam folder.

## 3. Test Evidence and the Scope of a Conclusion

A testing conclusion must tie back to concrete evidence. Never generalize from "tests passed" to "the entire system works properly."

### 3.1. Claim – what is being asserted

A claim is a statement about behavior the team wants evidence for. Examples:

- Order Service does not confirm orders if payment is declined.
- Requests sent to Payment Gateway have the right amount and currency.
- The database prevents two duplicate enrollments for the same student and course.
- Events are durably persisted before workers process them.
- Users cannot read other users' orders.

A good claim has an explicit scope: which component, which conditions, which environment, and which behavior.

### 3.2. Evidence – observable proof

Evidence can be:

- Unit test assertion outcomes.
- Captured requests and responses.
- Database state after operations.
- Events read from a broker or outbox.
- Logs, traces, and correlation IDs.
- Contract test results.
- Integration test results with real dependencies or compatible environments.
- End-to-end execution proof on a deployed system.

Evidence must be strong enough to back the claim. A UI screenshot may prove a message appeared, yet does not prove data was properly committed in the database.

### 3.3. Scope – coverage boundary of evidence

Scope shows what the test genuinely covered. Example:

> Unit test of Order Service with a stub Payment Gateway confirms that when the stub returns DECLINED, the service keeps the order in PAYMENT_FAILED state and does not emit OrderConfirmed.

This is a valid conclusion within unit-test scope. It cannot be restated as:

> Real payments always decline properly and no funds are ever collected.

The second conclusion demands evidence regarding the real gateway, integration, transaction state, and asynchronous paths.

### 3.4. Separating layers of evidence

A business flow often needs multiple layers of evidence:

| Layer | Question Answered | Example |
| --- | --- | --- |
| Unit | Is one component's logic right under controlled dependencies? | Order Service handles DECLINED responses. |
| Component | Does the component work properly with in-scope adapters and config? | Order API uses real serializer, validation, and adapter within component boundary. |
| Contract | Do both sides agree on communication structure and semantics? | Payment Gateway requests/responses follow agreed schemas and rules. |
| Integration | Do real components coordinate properly? | Order Service writes orders to the database and sends events via a test broker. |
| System / End-to-end | Does the business flow across components yield expected outcomes? | Customer places order, pays in sandbox, receives confirmation, and views history. |

Not every claim needs all layers. Pick layers proportional to risk and required confidence.

## 4. What Is an Evidence Gap?

An **evidence gap** is the portion of a claim unverified by existing tests. Gaps appear when tests replace a dependency yet the conclusion relies on that dependency's behavior or integration path.

For example, a unit test mocks the repository and confirms **save** was called. Gaps might include:

- Is data actually persisted durably?
- Are unique constraints enforced?
- Does the transaction roll back when a later step fails?
- Do real queries return accurate data?
- Are migrations on the deployed database compatible?

### 4.1. Signs of an evidence gap

- Tests only verify a mock was called without testing the real adapter.
- A fake has noticeably simpler behavior than the real dependency.
- Stub responses were handcrafted without basing them on real schemas or examples.
- No contract tests exist between consumer and provider.
- No integration tests exist for transactions, serialization, or message delivery.
- Tests omit authentication, authorization, timeouts, retries, or network failures despite those being dependency risks.
- Reports use phrases like "integration verified" while all dependencies were replaced.

### 4.2. Not every test double creates a gap needing immediate filling

A unit test aiming to verify internal logic does not need to re-prove databases or external services inside the same test. A gap becomes an issue only when claims, risks, or release criteria demand broader evidence.

For example, testing a fee-calculation function with fixed inputs can use a dummy logger without testing logging. Yet if the claim is "every captured transaction produces an audit log," a dummy logger supplies zero evidence for that claim.

The task is distinguishing **intentional boundaries** from **missing evidence relative to requirements**.

## 5. The Risk of False Confidence

**False confidence** arises when test results create greater confidence than the evidence genuinely supports.

Test doubles raise this risk if teams:

- Mock most dependencies without corresponding integration tests.
- Write stubs tailored exactly to the responses current code expects.
- Fakes omit critical rules of real dependencies.
- Check only function calls rather than business outcomes.
- Use overly detailed mocks so tests check how code is written rather than required behavior.
- Report large unit test counts as sufficient proof of end-to-end readiness.

### 5.1. Example: payment mock

A test sets up a mock Payment Gateway:

~~~text
given: mock gateway returns APPROVED
when: Order Service processes payment request
then: Order Service calls gateway with amount = 500000
      and updates order to PAID
~~~

This test can prove:

- Service creates a request with the amount checked by the assertion.
- Service handles the APPROVED response.
- State-update logic runs within test scope.

This test does not prove:

- The real gateway accepts that request schema.
- Signatures or auth tokens are generated properly.
- Currency and monetary units match on both sides.
- The real gateway returns responses shaped like the stub.
- Callbacks or webhooks are authenticated and processed properly.
- Transactions reconcile or refund properly.

If the product relies on those behaviors, complementary contract and integration tests are required.

### 5.2. Example: fake repository

An in-memory fake repository can return a just-saved object. Unit tests pass when calling **save** then **findById**.

That does not prove:

- ORM maps fields and data types accurately.
- Database constraints are enforced.
- Transactions protect multiple operations.
- Pagination or filter queries work accurately.
- Data survives process restarts.

A repository integration test against a database of the same type or compatible environment provides stronger evidence for those claims.

## 6. Evaluating Test Double Fidelity

Test doubles do not need to simulate every detail of real dependencies. They must simulate aspects relevant to the test's claim. Fidelity must be assessed by scope.

### 6.1. Aspects to compare

- **Interface:** names, types, parameters, return values, and errors.
- **Schema:** required fields, types, enums, nullability, and nested structures.
- **Semantics:** business meaning of statuses and result codes.
- **Timing:** latency, timeouts, ordering, and callback timing.
- **Failure modes:** network failures, auth errors, rate limits, retries, and partial failures.
- **State:** whether data persists across multiple calls.
- **Concurrency:** locks, contention, uniqueness, and processing order.
- **Security:** authentication, authorization, data masking, and secret management.
- **Operational behavior:** capacity limits, connections, retries, and resilience.

A fake may be faithful enough to test search logic yet insufficient for testing concurrency. A stub may suffice to exercise error-handling branches yet fail to prove communication contracts.

### 6.2. Questions to evaluate a fake or stub

- Which behaviors are simulated and which are skipped?
- Are there rules of the real dependency that the double omits?
- Where were sample data and responses sourced from?
- When contracts change, who updates the double?
- Is there any test verifying the double still aligns with the current contract?
- Could the double accidentally accept data the real dependency would reject?
- Could the double produce outcomes impossible in the real system?

### 6.3. A fake is not a complete replica

An in-memory fake database is usually far more minimal than a real database. Do not try turning a fake into a full-scale replica of the real system if cost is high and error-prone. Instead:

1. Use fakes for logic requiring speed and isolation.
2. Use integration tests to check behavior tied to real databases.
3. Explicitly record what the fake does not simulate.
4. Add complementary evidence based on risk.

## 7. Claim–Evidence–Gap Matrix

A matrix turns the question "what evidence is missing?" into concrete work. For each claim, record existing tests, what is proven, what remains unproven, and how to fill the gap.

### 7.1. Matrix structure

| Claim | Existing Test | Evidence Obtained | Gap | Complementary Evidence |
| --- | --- | --- | --- | --- |
| Service does not confirm order when payment is declined | Unit test with stub | DECLINED handling logic | Real gateway and callbacks | Contract tests, sandbox integration tests |
| Order is saved properly | Unit test with fake repository | Logic calling save and handling objects | Mapping, constraints, transactions | Repository integration tests |
| Event is sent after commit | Unit test with mock publisher | Call ordering per mock | Broker, outbox, delivery | Integration tests with broker |
| Confirmation email has right content | Unit test with spy mailer | Template data passed to mailer | Actual rendering and delivery | Template tests, provider sandbox tests |
| Users only view their own orders | Unit test with fake authorization | Authorization branch logic | Real tokens, policies, query filters | API security integration tests |

### 7.2. How to populate the matrix

1. Write each claim as a verifiable statement.
2. Identify involved components and dependencies.
3. Record existing tests and the test double types used.
4. Record exact assertions or observed evidence.
5. List replaced or untested behaviors.
6. Assess consequences if that part fails.
7. Pick complementary test types and pass criteria.
8. Record environments, data, and limits of new evidence.

### 7.3. Do not treat test count as a proxy for evidence

A hundred unit tests using the same fake repository still may not prove the real database works properly. Conversely, one well-designed integration test can supply crucial evidence about transactions or constraints.

Evaluations should rest on claims and risks, not solely test counts or code-coverage percentages.

## 8. Choosing Complementary Tests to Fill Gaps

Not every gap needs an end-to-end test. Choose the smallest test capable of supplying credible evidence for the claim.

### 8.1. Contract tests

Contract tests verify communicating parties adhere to an agreed contract. A contract can describe:

- Endpoints, methods, and headers.
- Request/response schemas.
- Required fields, types, and enums.
- Error codes and status meanings.
- Idempotency rules.
- Event structures and versions.
- Semantic conditions both sides rely on.

Contract tests help when unit tests use stubs yet the team needs proof that consumer and provider understand the same interface. However, contract tests do not by themselves prove all infrastructure or end-to-end production flows work.

### 8.2. Integration tests

Integration tests verify real components coordinating across their boundaries. Examples:

- Real repository connecting to a test database.
- Service sending messages to a test broker.
- Adapter calling a sandbox service.
- Serializer producing and reading payloads under real configurations.

Integration tests catch mapping, configuration, transaction, serialization, authentication, and communication bugs that mocked unit tests can miss.

### 8.3. Component tests

Component tests examine one component via its public interface, potentially using real dependencies within a boundary or controlled replacement dependencies. State boundaries explicitly so readers understand what is included.

For instance, testing Order API alongside a test database and simulated broker can verify many internal component behaviors, yet does not prove the real Payment Provider.

### 8.4. End-to-end tests

End-to-end tests traverse a larger business flow, typically spanning multiple components and interfaces. They can prove a concrete scenario works within the chosen environment.

E2E tests are usually slow, costly, and environment-sensitive. Do not use E2E for every combination. Keep representative high-risk scenarios, while checking most logic branches in unit, component, contract, or integration tests.

### 8.5. Choosing by the unanswered question

| Missing Question | Usually Suitable Evidence Type |
| --- | --- |
| Does service react properly to known responses? | Unit test with stub |
| Does consumer send the right request per contract? | Unit test verifying requests and contract test |
| Does provider accept the schema and semantics? | Provider contract test or sandbox integration |
| Does database enforce constraints and transactions? | Repository/database integration test |
| Does broker receive and deliver events properly? | Messaging integration test |
| Do business steps coordinate properly in a near-real environment? | Component or end-to-end test |
| Does the system handle timeouts, retries, and partial failures? | Integration/resilience test with controlled fault injection |

## 9. Example: From Payment Unit Tests to Integration Evidence

Suppose Checkout Service executes a workflow:

1. Receive payment request.
2. Call Payment Gateway.
3. Update order state.
4. Record transaction.
5. Emit event for shipping system processing.

### 9.1. Evidence from unit tests

Unit tests can use a stub gateway and mock event publisher to check:

- When gateway returns **APPROVED**, service moves the order to paid state.
- When gateway returns **DECLINED**, service does not emit shipping event.
- When gateway times out, service keeps pending state or marks indeterminate outcome per policy.
- Requests carry the right amount, currency, and order ID per logic.

This is valuable evidence regarding Checkout Service logic.

### 9.2. Gaps to examine

| Area | Question |
| --- | --- |
| Request | Does the adapter serialize amount and currency in the exact format the provider requires? |
| Authentication | Are tokens, signatures, or credentials sent properly? |
| Response | What schemas and status codes does the real provider return? |
| Timeout | Can client timeout happen after the provider already captured payment? |
| Idempotency | Do retries create duplicate transactions? |
| Persistence | Are order state and transaction committed consistently? |
| Events | Are events emitted only after necessary transactions commit? |
| Webhooks | Do callbacks verify signatures and prevent duplicate processing? |

### 9.3. Complementary test suite

- Contract tests verifying requests/responses per provider contract.
- Adapter integration tests with sandbox verifying config, auth, and serialization.
- Database integration tests verifying transactions, constraints, and transaction queries.
- Messaging integration tests verifying events are recorded or delivered as designed.
- Webhook integration tests verifying signatures, retries, and duplicate events.
- One representative E2E test verifying the checkout flow in an integrated environment.

There is no need for an E2E test for every provider error code. Logic branches can continue to be verified quickly via unit tests; integration layers focus on risky boundaries.

## 10. Example: Fake Repository and Database Evidence

A course-enrollment service uses a repository to save enrollments. Unit tests with a fake repository can verify:

- Service checks prerequisites.
- Service does not create an enrollment if the student is ineligible.
- Service requests saving the right student ID and course ID.
- Service reacts when the fake reports an existing enrollment.

Yet if the requirement is "each student may have at most one active enrollment per course," extra evidence regarding uniqueness under concurrent requests is required.

### 10.1. What a fake can miss

- Unique constraints in the database.
- Two concurrent transactions both reading that no record exists.
- Isolation levels and locking.
- Races between check and insert operations.
- Rollbacks when a step after insert fails.
- How the database handles nulls in composite keys.

### 10.2. Appropriate integration test

1. Prepare a test database of the same type or compatible with the deployed database.
2. Create a valid student and course.
3. Send two enrollment requests for the same combination near-simultaneously.
4. Wait for transactions to complete.
5. Query the database and verify only one active enrollment exists.
6. Verify the other request received outcomes per contract.
7. Verify no duplicate reservations or events exist.

This test provides stronger evidence for constraints and concurrency in the test environment's real database. It still does not prove every production load or database config matches identically; reports must state the environment.

## 11. Over-Mocking and Verifying Implementation Details

Over-mocking happens when tests replace too many components or verify too strictly how code interacts internally. This can make tests brittle during refactoring without catching behavioral bugs.

### 11.1. Signs of over-mocking

- Tests have many expectations about unrequired internal call order.
- One refactor breaks many tests despite unchanged public behavior.
- Tests verify every getter, helper, or private call through mocks.
- Mocks replace real dependencies even when integration tests are needed and cheap.
- Tests pass even when final business outcomes are unchecked.

### 11.2. Verify behavior instead of implementation details

Prefer verifying:

- Final business state.
- Data persisted or not persisted.
- Results returned to callers.
- Events or side effects per contract.
- Invariants that must hold.

Verify specific calls only when the interaction is part of the contract or a risk needing control—such as never sending two charge requests.

### 11.3. When are mocks still appropriate?

Mocks fit when verifying critical interactions, such as:

- Not calling the charging service when order data is invalid.
- Sending the right idempotency key.
- Not emitting confirmation events when transactions roll back.
- Not calling external services when the user lacks permission.

Expectations must reflect meaningful behavior, not merely current code structure.

## 12. Managing Contracts and Keeping Test Doubles Synchronized

Test doubles can go stale when APIs or providers change. If a stub keeps returning an old schema, unit tests can continue passing even after real integration breaks.

### 12.1. Authoritative sources for sample responses

Sample responses should come from:

- Version-controlled OpenAPI or schemas.
- Contracts agreed between consumer and provider.
- Request/response examples confirmed by the provider.
- Fixtures verified by integration tests.

Do not copy arbitrary responses from logs and treat them as official contracts.

### 12.2. Detecting drift

Drift is divergence between test doubles and real dependencies. Risk can be reduced by:

- Running contract tests in consumer and provider CI.
- Versioning fixtures and schemas.
- Reviewing impactful API/event changes.
- Using contract verification to inspect real responses in provider environments.
- Running periodic integration tests against sandboxes or compatible environments.
- Removing obsolete fixtures.

### 12.3. When a provider has no sandbox

If no sandbox or test environment exists:

- Use contract/schema tests to verify checkable structures and rules.
- Use test doubles for branch-handling logic.
- Test adapters against a simulated HTTP server to check serialization and protocol under controlled conditions.
- Gather operational evidence or confirmations from the provider per approved procedures.
- Explicitly document what cannot be verified directly and remaining risks.

Never describe a simulated HTTP server as the real provider. It checks the client adapter under scripted scenarios without proving actual provider behavior.

## 13. Process for Identifying Missing Evidence

Use the following workflow when reviewing a test suite that uses test doubles.

### Step 1: Read the test's claim

Identify what the test tries to prove. If a test is named "payment integration works" yet the gateway is mocked, the claim may exceed the evidence.

### Step 2: Map substitution boundaries

Note explicitly which components are real, which are replaced by doubles, and which double types are used.

~~~text
Checkout Service (real)
  |
  +-- Payment Adapter (real)
  |      |
  |      +-- Payment Provider (stubbed)
  |
  +-- Order Repository (fake)
  |
  +-- Event Publisher (mock)
~~~

### Step 3: List replaced behaviors

For each dependency, record behaviors the test double simulates and behaviors it omits. For instance, a provider stub may simulate approved/declined statuses yet omit signature verification, latency, retries, or callbacks.

### Step 4: Compare against claims and risks

Ask whether the replaced part sits on the critical path of the claim. If the dependency can alter business outcomes, security, money, or data, consider complementary evidence.

### Step 5: Pick the smallest test that fills the gap

Pick contract, adapter integration, database integration, messaging integration, or E2E depending on the question. Avoid using E2E for pure logic rules verifiable in unit tests.

### Step 6: Record limitations

Document the environment, real vs. sandbox dependencies, simulated parts, unverified parts, and residual risks.

## 14. Evidence Evaluation Matrix Template

Use the following template in test plan reviews or readiness assessments:

| Component/Claim | Test Double | Existing Evidence | Gap to Evaluate | Follow-Up Step |
| --- | --- | --- | --- | --- |
| Payment handling logic | Stub gateway | approved/declined/timeout branches | Real requests, auth, provider semantics | Contract + adapter integration |
| Order persistence | Fake repository | Service calls save with right data | Mapping, transactions, constraints | Database integration |
| Event emission | Mock publisher | Event payload constructed properly | Commit ordering, broker delivery, duplicates | Outbox/messaging integration |
| Email dispatch | Spy mailer | Template data and recipient passed | Rendering, provider delivery, bounces | Template + provider sandbox |
| Authorization | Fake authorization | Access decision branches | Real tokens, policies, query filters | API security integration |

Gap statuses can be recorded as:

- **Covered:** evidence appropriate for the claim exists.
- **Partially covered:** evidence covers part, while conditions or environments remain untested.
- **Not covered:** no appropriate test or evidence yet exists.
- **Not applicable:** claim does not apply to the defined scope, with rationale.
- **Blocked:** evidence cannot yet be collected due to dependency, environment, or access rights.

Do not mark **Covered** merely because a mocked unit test passed. Examine claim scope and actual evidence type.

## 15. Reporting Results and Limitations

A good test report helps readers see what was verified and what remains unverified.

### 15.1. Information to record

- Claim or requirement tested.
- Test level and test case IDs.
- Real dependencies and replaced dependencies.
- Test double types and configured behaviors.
- Environment, build, schema, or contract version.
- Assertions and observed evidence.
- Remaining gaps.
- Complementary tests executed or unexecuted.
- Residual risks and acceptance rationale if any.

### 15.2. Examples of accurate reporting statements

**Appropriate phrasing:**

> Unit tests confirm Checkout Service does not emit OrderConfirmed when the stub Payment Gateway returns DECLINED. No evidence yet covers callbacks or signature verification of the real provider; this requires adapter integration tests with a sandbox.

**Overbroad phrasing:**

> Payment integration is fully tested because all unit tests passed.

### 15.3. Do not mask limits behind percentages

High code coverage or high test counts do not prove real dependencies were tested. Reports should state test level, replaced dependencies, and supported claims clearly.

## 16. Common Mistakes

- **Treating mocks as real dependencies:** inferring external systems work properly from scripted responses.
- **Using fakes as database proof:** omitting constraints, transactions, queries, and concurrency.
- **Checking only calls:** failing to verify business state or outcomes.
- **Stubbing to match current implementation:** test double and code share the same wrong assumptions about the contract.
- **Ignoring contract drift:** provider API changes while fixtures stay outdated.
- **Over-mocking:** tests depend on internal details and break easily when refactoring.
- **Lacking integration tests:** critical boundaries remain unverified.
- **Using E2E for everything:** tests become slow, hard to diagnose, and costly.
- **Reporting claims broader than scope:** creates false confidence for release decisions.
- **Not documenting replaced dependencies:** readers cannot tell which components tests actually ran against.
- **Failing to record environment evidence:** impossible to know which schema, build, or configuration tests used.
- **Omitting residual risk evaluation:** untested parts get overlooked in release decisions.

## 17. Checklist for Reviewing Tests Using Test Doubles

### Scope and claims

- [ ] Test claims are clearly written and verifiable.
- [ ] Component under test and dependencies are identified.
- [ ] Boundaries between real and replacement components are documented.
- [ ] Test doubles are classified with simulated behaviors described.

### Evidence quality

- [ ] Assertions check appropriate business outcomes.
- [ ] Mock calls are verified only when meaningful per contract.
- [ ] Fakes/stubs have fidelity suited to the claim.
- [ ] Schemas and fixtures come from authoritative, versioned sources.
- [ ] Omitted behaviors are listed.

### Gaps and complementary tests

- [ ] Contracts, authentication, serialization, and protocols assessed.
- [ ] Persistence, transactions, and constraints assessed.
- [ ] Timeouts, retries, concurrency, and duplicates assessed where relevant.
- [ ] Contract/integration/component/E2E chosen by risk.
- [ ] Passing unit tests are not used to claim real integration is verified.

### Reporting

- [ ] Test level, build, environment, and real/simulated dependencies recorded.
- [ ] Evidence linked to specific claims.
- [ ] Remaining gaps have statuses and tracking owners/teams.
- [ ] Residual risks stated in quality decisions.

## Conclusion

Test doubles help control dependencies and test logic quickly, yet their evidence has bounded scope. Stubs prove reactions to predefined outcomes; fakes prove behavior within a replacement model; spies and mocks prove interactions observed or expected inside tests. They do not by themselves prove external systems, databases, brokers, or real integration paths work properly. To identify what is missing, write claims explicitly, mark substitution boundaries, list unsimulated behaviors, assess risks, and choose appropriate contract, integration, component, or end-to-end tests. Reports must state accurately what tests proved and which limits remain, so passing results never foster confidence exceeding the evidence.
