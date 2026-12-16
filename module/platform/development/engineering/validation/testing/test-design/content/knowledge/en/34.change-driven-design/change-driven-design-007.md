# TDD and the Role of Designing Behavior Before Implementation

TDD (Test-Driven Development) is a development approach in which the team writes a test describing desired behavior before writing the corresponding implementation. The first test typically fails because the behavior does not yet exist; the developer then writes the minimal code required to make the test pass, and finally refactors to improve structure while preserving verified behavior.

The core value of TDD lies in forcing the team to clarify **what the system must do before deciding how to build it**. By designing behavior upfront, requirements, inputs, outputs, boundary rules, and errors can be discussed through concrete examples. Tests become an executable specification, guiding API design, separation of responsibilities, and early detection of false assumptions.

Within **VALIDATION_TESTING_TEST_DESIGN**, TDD connects directly to translating requirements and business rules into test cases with inputs, expected results, and traceability. This lesson covers the Red–Green–Refactor cycle, choosing which behavior to test first, designing tests across levels, a walkthrough of building a money transfer flow, handling test doubles, refactoring, TDD with legacy systems, and common mistakes. TDD is a development and design technique; its effectiveness still depends on requirement quality, test oracles, and how the team assesses risk.

## 1. What Is TDD?

TDD is a short feedback loop:
1. Write a test expressing the next required behavior.
2. Run the test and confirm it fails because the behavior is not yet implemented.
3. Write the minimal code needed to make the test pass.
4. Rerun all related tests.
5. Refactor code and tests to improve structure without changing behavior.
6. Repeat with the next example.

The cycle is commonly called **Red–Green–Refactor**:
- **Red:** the new test fails.
- **Green:** implementation satisfies the test.
- **Refactor:** improve structure while keeping tests passing.

~~~mermaid
flowchart LR
    A["RED<br/>Write test and confirm failure"] --> B["GREEN<br/>Minimal implementation to pass"]
    B --> C["REFACTOR<br/>Improve structure, preserve behavior"]
    C --> A
~~~

TDD is not just writing tests early to hit coverage targets. Tests must express behavior meaningful to callers or the component's contract. A test asserting private methods or internal variable names can fail during refactoring even when external behavior stays unchanged.

### 1.1. How TDD Differs From Post-Implementation Testing

In a test-after workflow, developers usually:
- Read requirements.
- Write code.
- Afterward figure out how to test what was written.

In TDD:
- Turn requirements into behavioral examples first.
- Treat tests as a client of the intended design.
- Watch where tests are hard to write to spot awkward APIs or responsibilities.
- Add implementation only when driven by a concrete example to satisfy.

Test-after remains valuable and necessary in many situations. The difference is that TDD uses upfront tests as a tool to explore and shape design during development.

### 1.2. TDD Is Not Synonymous With Test-First at Every Level

Test-first is a broader principle: creating checks before implementation. TDD specifically emphasizes tight loops, automated tests, and continuous refactoring at the unit or component level. Acceptance tests can be written before a feature or functional slice, though they need not run on a few-minute cadence like unit-level TDD.

## 2. The Role of Designing Behavior Before Implementation

Designing behavior upfront helps teams answer crucial questions when the cost of change is still low:
- Who invokes the feature and in what context?
- What are valid inputs?
- What results must the system return?
- Which states are allowed to change?
- Which side effects must happen or be prevented?
- What are boundary conditions and error cases?
- Which behaviors belong to the component being designed?

### 2.1. Turning Requirements Into Concrete Examples

A requirement like "transfer money safely" is too broad to test directly. It can be decomposed into rules confirmed by business owners:

- Transfer amount must be greater than 0.
- Source and target accounts must be different.
- Both accounts must be active.
- Source account must have sufficient available balance.
- On successful transfer, source balance decreases and target balance increases by the same amount.
- If the transaction fails before commit, neither account is modified.
- A retried request with the same operation identity must not create duplicate transactions.

Each rule can become one or more test cases. Writing examples exposes ambiguities around fees, limits, currencies, rounding, and balance locking timing.

### 2.2. Behavioral Design Upfront Uncovers Ambiguous Requirements

If the team has not agreed on:
- Is available balance or ledger balance checked?
- Is transferring the entire balance allowed?
- What if an account is locked between checking and commit?
- How is a retry handled if it uses the same operation ID with a different payload?

then reliable expected results cannot be written yet. Log open questions and confirm rules before turning them into assertions. Tests must not turn unapproved assumptions into contracts.

### 2.3. Tests as a Design Lens

Testing a feature via its public API forces you to view the design like a consumer. If writing a test requires setting up excessive internal state or calling private methods, it may indicate:
- The component holds too many responsibilities.
- The API does not clearly express behavior.
- Dependencies are not separated at sensible boundaries.
- State transitions are unmodeled.
- The test is coupled to implementation details.

Friction when writing a test is a signal to examine the design, not automatic proof that code is wrong.

## 3. The Red–Green–Refactor Cycle

### 3.1. Red: Write a Small Test and See It Fail

The new test must fail for the right reason:
- Behavior is not yet implemented.
- Expected result is not yet satisfied.
- Specific rule is missing.

If a test fails because the environment cannot boot, fixtures are broken, or syntax is wrong, that is not a useful Red signal. Fix execution prerequisites so the test proves missing behavior.

A good Red test:
- Has a behavior-descriptive name.
- Has clear inputs.
- Has specific expected outcomes.
- Fails at the relevant assertion.
- Runs fast and reproducibly.

### 3.2. Green: Minimal Implementation

The goal is making the test pass with the smallest amount of code needed for the current example. Avoid over-designing for every future possibility or building generic frameworks before demand exists.

However, "minimal" does not mean writing cheats hardcoded to pass one fixture. Code must satisfy the defined rule and preserve basic invariants. After each step, run both the new test and prior related tests.

### 3.3. Refactor: Improve Structure Without Changing Behavior

Once tests pass, you can:
- Rename for domain clarity.
- Split responsibilities.
- Eliminate duplication.
- Move logic into appropriate domain objects or services.
- Clarify dependencies.
- Improve error handling.
- Simplify test setups.

After refactoring, rerun tests to confirm behavior did not change. Never sneak new business changes into the refactor step, or it becomes unclear what tests are protecting.

### 3.4. Short Loops

Keeping loops small makes failure causes obvious. Writing many tests at once and then implementing a large block of code makes it hard to tell which change broke what. One new test or a tightly related group of examples suffices to guide the next step.

## 4. Choosing the First Behavior to Test

Do not start with a random test. Pick a high-value behavior that is easy to observe and lays a foundation for subsequent steps.

You can prioritize:
- Core business rules.
- The smallest happy-path behavior.
- A critical invariant.
- An error-prone boundary condition.
- A high-consequence failure mode.
- A contract depended upon by many components.

### 4.1. Starting With a Simple Example

For money transfer, start with:
- Source account has 1,000,000 VND.
- Target account has 200,000 VND.
- Transfer 100,000 VND.
- Outcome succeeds.
- Source balance becomes 900,000 VND.
- Target balance becomes 300,000 VND.

Once this example passes, add invalid amounts, insufficient funds, locked accounts, and error handling. Ordering can shift by risk; there is no rule requiring the happy path to always go first.

### 4.2. Selecting Tests by Risk

If a feature carries heavy authorization risk, start with a deny test. If past incidents centered on duplicate transactions, start with idempotency. TDD is a development loop, not a mandate to start with the easiest case.

### 4.3. Do Not Start With an Oversized Test

An end-to-end test helps express the overall flow, yet is rarely ideal as the first Red–Green loop when it requires multiple services and complex fixtures. Start at a small, observable boundary, then add acceptance/integration tests for integrated flows.

## 5. From Requirement to the First Test

Before writing test code, draft a brief specification:

| Component | Transfer Example |
|---|---|
| Requirement | Transfer money between two active accounts |
| Actor | Authenticated account holder |
| Input | Source, destination, amount, operation ID |
| Preconditions | Both accounts exist and are active |
| Expected response | Transaction outcome per contract |
| Expected state | Source balance decreases, target increases |
| Invariant | Total funds conserved when there are no fees |
| Forbidden effect | Never record debit if credit cannot complete |
| Risk | Half-completed transfer, duplicate transfer, overdraft |
| Test condition | Valid transfer, insufficient balance, retry same key |

This brief bridges requirements and tests. It helps reviewers check expectations before implementation creates a de facto interpretation.

### 5.1. Naming Tests After Behavior

Good names typically follow:
- Action + condition + outcome.
- Given/When/Then.
- `transfer_whenSourceHasEnoughBalance_debitsAndCreditsBothAccounts`.

Names should describe observable behavior, not implementation details like `callsRepositoryMethodThreeTimes`.

### 5.2. Separating Arrange, Act, Assert

- **Arrange:** set up initial state.
- **Act:** invoke the behavior under test.
- **Assert:** verify outcomes and side effects.

Keep these boundaries clear so readers see exactly what the test proves.

## 6. TDD Walkthrough: Building Money Transfer Behavior

The example below assumes business approved these rules:
- Amount must be positive.
- Source and destination must differ.
- Both accounts must be active.
- Source has enough available balance.
- Successful transfer debits and credits within one transaction.
- If validation or business rules fail, balances remain unchanged.
- Operation ID identifies retried requests.

This example does not depict a full banking system. It illustrates behavioral incremental development and requires transaction controls, concurrency, audit, and security per real contracts.

### 6.1. First Test: Successful Transfer

Write the test before implementing:

~~~java
@Test
void transfer_whenSourceHasEnoughBalance_updatesBothBalances() {
    Account source = account("A-01", 1_000_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 100_000, "OP-01");

    assertEquals(TransferStatus.COMPLETED, result.status());
    assertEquals(900_000, accountRepository.balanceOf(source.id()));
    assertEquals(300_000, accountRepository.balanceOf(target.id()));
}
~~~

This test defines:
- Inputs.
- Initial state.
- Business outcome.
- Changes across both accounts.

If the service does not exist yet, the test won't compile. After creating skeletons, run the test to confirm it fails because behavior is unimplemented, not due to environment issues.

### 6.2. Green: Minimal Behavioral Implementation

Start with a service using repositories and an appropriate transaction boundary:

~~~java
TransferResult transfer(
    AccountId sourceId,
    AccountId targetId,
    Money amount,
    OperationId operationId
) {
    validatePositive(amount);
    validateDifferentAccounts(sourceId, targetId);

    return transaction.execute(() -> {
        Account source = accounts.lockForUpdate(sourceId);
        Account target = accounts.lockForUpdate(targetId);

        requireActive(source);
        requireActive(target);
        requireSufficientFunds(source, amount);

        source.debit(amount);
        target.credit(amount);
        transfers.record(sourceId, targetId, amount, operationId);

        return TransferResult.completed(operationId);
    });
}
~~~

This is structural pseudocode, not a production-complete implementation. Locking, isolation, idempotency, and transactions must match actual databases and architecture.

### 6.3. Next Test: Zero Amount

Add a boundary test:

~~~java
@Test
void transfer_whenAmountIsZero_rejectsWithoutChangingBalances() {
    Account source = account("A-01", 1_000_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 0, "OP-02");

    assertEquals(TransferStatus.REJECTED, result.status());
    assertEquals(1_000_000, accountRepository.balanceOf(source.id()));
    assertEquals(200_000, accountRepository.balanceOf(target.id()));
}
~~~

If the contract specifies invalid requests throw validation errors instead of `TransferResult.REJECTED`, expected outcomes must match that response/error model. What matters is verifying zero balance changes.

Follow with negative amounts and smallest allowed amounts if currencies have specific precision. Never assume all currencies have two decimal places.

### 6.4. Insufficient Balance Test

~~~java
@Test
void transfer_whenBalanceIsInsufficient_rejectsWithoutDebitOrCredit() {
    Account source = account("A-01", 50_000);
    Account target = account("B-01", 200_000);

    TransferResult result =
        transferService.transfer(source.id(), target.id(), 80_000, "OP-03");

    assertEquals(TransferStatus.INSUFFICIENT_FUNDS, result.status());
    assertEquals(50_000, accountRepository.balanceOf(source.id()));
    assertEquals(200_000, accountRepository.balanceOf(target.id()));
}
~~~

This test proves both rejection and the data-preservation invariant. Asserting only status is inadequate since code might debit first and then error.

### 6.5. Inactive Account Test

Create fixtures with locked source or target accounts, then verify:
- Transaction rejected per contract.
- No debit or credit.
- No successful transfer record created.
- Rejection audit or event recorded if policy requires.

Separate inactive source vs. inactive target if they carry distinct error codes or handling rules.

### 6.6. Refactoring After Multiple Examples

Once tests cover success, invalid amounts, insufficient funds, and inactive accounts, refactor:
- Extract validation from orchestration if responsibilities clarify.
- Use `Money` instead of primitive numbers.
- Extract `Account` domain behavior.
- Wrap operation identity in a dedicated type.
- Place transaction boundaries at the application service.
- Standardize rejection results.

After each refactor, run all related tests. If tests break solely because a private method was renamed, examine whether tests are coupled to implementation details.

## 7. Designing Tests for Rules and Boundary Values

TDD can leverage standard test design techniques to pick subsequent examples.

### 7.1. Equivalence Partitioning

Partition the input domain into classes with shared expected behavior. For `amount`:
- Valid class: greater than 0 and within limits.
- Zero class.
- Negative class.
- Above-limit class.
- Invalid precision/format class if the API accepts strings.

Write one representative per class first, expanding further as risks or logic require.

### 7.2. Boundary Value Analysis

For minimum amount equal to 1 smallest unit:
- 0.
- 1.
- 2.

For daily limit $L$:
- $L - 1$.
- $L$.
- $L + 1$.

Expected outcomes must follow confirmed rules on inclusive vs. exclusive boundaries. TDD surfaces these questions before code is written.

### 7.3. Decision Tables

When transfer depends on multiple conditions:

| Source active | Target active | Funds sufficient | Amount valid | Expected |
|---|---|---|---|---|
| Yes | Yes | Yes | Yes | Allow |
| No | Yes | Yes | Yes | Deny |
| Yes | No | Yes | Yes | Deny |
| Yes | Yes | No | Yes | Deny |
| Yes | Yes | Yes | No | Deny |

Not all combinations are needed if some are impossible or covered by the same rule. Document risk-based case selection.

### 7.4. State Transitions

For a transfer:
- `CREATED` → `VALIDATED`.
- `VALIDATED` → `PROCESSING`.
- `PROCESSING` → `COMPLETED`.
- `PROCESSING` → `FAILED`.
- `PROCESSING` → `UNKNOWN`/`RECONCILIATION_REQUIRED` if dependency outcome is unclear.

Test-first can define valid states and transitions before designing persistence or orchestration.

## 8. Designing Failure Behaviors and Side Effects

Writing tests first clarifies what the system must not do when a step fails.

Examples:
- Insufficient balance: no debit, no credit.
- Locked source: no transfer created.
- Ledger write failure inside transaction: rollback all changes in that transaction.
- Timeout after provider processed request: do not create duplicate transactions.
- Retry with same operation ID: return known result or resume safely.
- Event publish failure: outbox state must allow recovery.

### 8.1. Asserting Both Results and Invariants

For successful transactions:
- Source balance drops by exact amount.
- Target balance rises by exact amount.
- One transfer record exists.
- Ledger entries balance per accounting rules.
- Success event emits only after completion conditions hold.
- Operation ID is linked.

For failed transactions:
- No half-completed debit/credit.
- No successful ledger entry.
- No success event.
- State transitions per failure contract.
- Retries create no duplicate side effects.

### 8.2. Do Not Write Tests Assuming Transaction Implementation

Behavior tests should verify atomicity and observable states. Avoid asserting exact SQL statement counts or transaction manager class names unless a specialized technical test requires it.

## 9. TDD and API Design

Writing a test first forces you to consume the API like a client. This exposes:
- Confusing operation names.
- Unnecessary parameters.
- Insufficient information in results.
- Inconsistent error models.
- Hard-to-observe side effects.
- Internal dependencies leaking to callers.
- Missing retry identification.

### 9.1. Intention-Revealing APIs

Tests should invoke behavior at the level of intent:
~~~java
transferService.transfer(sourceId, targetId, amount, operationId);
~~~

Rather than orchestrating internal setters:
~~~java
transfer.setSource(source);
transfer.setTarget(target);
transfer.setAmount(amount);
transfer.setStatus("READY");
transferRepository.save(transfer);
~~~

The latter may be valid internally in some models, yet if callers must manually enforce transfer invariants, responsibilities are likely misplaced.

### 9.2. Clear Enough Results to Verify

An operation may return:
- Transfer ID.
- Status.
- Structured error code.
- Operation ID.
- Continuation/lookup info if processed asynchronously.

Never expose sensitive data or unnecessary internals simply to make testing easier.

### 9.3. Testability Is a Design Property

A testable component usually exhibits:
- Clear inputs and outputs.
- Replaceable dependencies at boundaries.
- Side effects concentrated in explicit places.
- Controllable clocks and randomness when needed.
- Rule-governed state transitions.
- Structured error representations.

Do not add test-only hooks or public methods that obscure production APIs. Prefer dependency injection, boundary interfaces, or appropriate test fixtures.

## 10. TDD Across Test Levels

TDD can operate at multiple levels with differing loops and goals.

| Level | Test-First Typically Verifies | Feedback |
|---|---|---|
| Unit | Rules, calculations, invariants | Very fast |
| Component | Service with fake or local dependencies | Fast |
| Integration | Database, broker, external contracts | Slower |
| Acceptance/API | User behavior and contracts | Per feature |
| End-to-end | Critical journeys across components | Slow, fewer tests |

### 10.1. Unit-Level TDD

Suited for:
- Domain rules.
- Calculations.
- Validations.
- Pure state transitions.
- Policy decisions.

Tests should verify public outcomes of objects or functions. Avoid creating one test per line of code if lines do not correspond to independent behaviors.

### 10.2. Component-Level TDD

Verifies a component with controlled dependencies. For instance, `transferService` can use a fake repository or in-memory adapter to check orchestration, provided the fake preserves required contract semantics.

### 10.3. Integration Tests

Use when needing to prove:
- Transactions actually rollback/commit.
- Unique constraints enforce uniqueness.
- Query scopes are accurate.
- Outbox and broker integrate properly.
- Serialization or database behavior works.

Database transaction correctness cannot be concluded solely from unit tests with mocks.

### 10.4. Acceptance Tests

Acceptance tests express behavior in business terms. They can be co-authored with business analysts, product owners, and testers prior to implementation. Acceptance tests align everyone on outcomes, while unit TDD drives internal logic.

## 11. Outside-In and Inside-Out TDD

Two common approaches:

### 11.1. Outside-In

Start from behavior at the outer boundary:
1. Write an acceptance/API test for the use case.
2. Test fails because workflow does not exist.
3. Design application service and dependency boundaries.
4. Write smaller tests for domain rules or adapters.
5. Implement pieces until the outer scenario passes.

Suited when letting user behavior guide architecture and responsibility partitioning.

### 11.2. Inside-Out

Start from domain objects or core logic:
1. Write tests for a small rule.
2. Implement domain behavior.
3. Compose objects into services.
4. Add integration/acceptance tests to verify wiring.

Suited when core logic is clear and can evolve independently of infrastructure.

### 11.3. Choosing Based on Risk

Outside-in avoids building components disconnected from use cases. Inside-out supports building crisp domain logic. Both can be combined; no single approach is mandatory for every feature.

## 12. Test Doubles in TDD

Test doubles replace real dependencies in tests. Common types:

| Type | Role |
|---|---|
| Dummy | Passed in but never used |
| Stub | Returns predefined responses |
| Fake | Simple working implementation with real behavior |
| Spy | Records interactions |
| Mock | Verifies expected interactions |

### 12.1. Using Doubles at Appropriate Boundaries

Suitable replacements:
- Payment providers.
- Email gateways.
- Message brokers.
- Clocks.
- Random generators.
- External APIs.

Avoid mocking every internal object. Tests needing deep mocks likely verify collaboration internals rather than behavior.

### 12.2. Avoiding Over-Mocking

A test like:
~~~java
verify(repository).findById(id);
verify(mapper).toDto(entity);
verify(logger).info(anyString());
~~~

can pass even when user behavior is wrong. Prefer asserting meaningful results and side effects. Assert interactions only when the call itself is a vital contract element—such as never sending a payment request when validation fails.

### 12.3. Fakes Must Uphold Contracts

Fake repositories must mimic critical semantics such as uniqueness, transactions, or ordering if tests rely on them. If a fake ignores constraints, tests may pass while real integration fails. Use contract tests to keep fakes aligned with real adapters on shared semantics.

## 13. Refactoring in TDD

Refactoring is a deliberate step, not an optional afterthought once code runs.

### 13.1. When to Refactor?

- Duplicated logic appears.
- Names fail to express domain concepts.
- A method holds too many responsibilities.
- Dependencies are hard to swap.
- Test setups repeat or grow overly complex.
- Error handling is inconsistent.
- Domain invariants are scattered.

### 13.2. Refactoring Code and Tests

You may refactor:
- Production code.
- Test helpers.
- Fixture builders.
- Assertion helpers.
- Test names.
- Module boundaries.

Never alter expected behavior during this step. To change business behavior, write a new test or update tests per confirmed requirements first.

### 13.3. Keeping Tests Independent of Implementation

Tests should verify:
- Return values.
- Public state.
- Contracted events or side effects.
- Invariants.
- Error behaviors.

Avoid checking:
- Private methods.
- Counts of internal helper calls with no business meaning.
- Variable names or class structures.
- Internal method call ordering unless contracted.

### 13.4. Do Not Refactor While Red

While tests are failing, large structural changes obscure root causes. First clarify whether the test fails due to missing behavior or test error. Refactoring once relevant suites are Green reduces risk.

## 14. TDD With Test Data and Fixtures

Fixtures should be small, clear, and tailored to the example's conditions. TDD builds fixtures incrementally per test instead of pre-constructing huge graphs.

### 14.1. Targeted Data Creation

For an insufficient-funds test, you only need:
- Source account.
- Target account.
- Source balance lower than amount.
- A fresh operation ID.

No need to build transaction histories or customer profiles if they do not affect the tested behavior.

### 14.2. Builders Improve Readability

~~~java
Account source = accountFixture()
    .withBalance(Money.of(50_000, VND))
    .active()
    .create();
~~~

Builders should highlight key conditions. Defaults must never silently introduce state that skews expected outcomes.

### 14.3. Isolation and Cleanup

Tests must:
- Create their own fixtures.
- Never depend on prior tests.
- Use isolated IDs/namespaces when running concurrently.
- Clean up resources per ownership.
- Capture evidence before cleanup when diagnostics are needed.

If a test checks transaction rollback, pick a cleanup mechanism that does not mask commit/rollback behavior under test.

## 15. TDD for Errors and Boundary Conditions

Happy paths are never enough. TDD can progress across behavioral categories:
- Invalid inputs.
- Boundaries.
- Permission denied.
- State conflicts.
- Dependency failures.
- Timeouts/unknown outcomes.
- Retries/idempotency.
- Concurrency.
- Recovery.

### 15.1. Writing Failure-Behavior Tests

Example: payment provider timeout:
- If the provider has not processed it, the system may retry per policy.
- If the provider committed while response was lost, the system must query or retry safely via operation identity.
- Never create duplicate payment intents or captures.
- Transfer/order status must reflect unknown outcome when proof is absent.

Tests must explicitly model provider state; a mock returning timeout without tracking whether commit happened cannot verify unknown-outcome scenarios.

### 15.2. Invariant Tests

Useful invariants:
- Total money conserved when zero fees apply.
- No account holds a negative balance if disallowed by policy.
- One operation ID produces at most one transaction.
- Debit and credit both succeed or neither changes.
- Inactive accounts never participate in transactions.
- Success events never emit prior to commit.

### 15.3. Concurrency Tests

Use barriers/latches or concurrency controls to create reproducible races:
- Two requests with the same operation ID.
- Two transfers drawing from the same balance.
- Lock timeouts.
- Retries while the first request is still processing.

Avoid arbitrary sleeps to induce races. Concurrency tests usually require integration tests against real databases or dependencies.

## 16. TDD and Non-Functional Requirements

Not every NFR fits a unit-level TDD loop. Still, test-first helps define observability and acceptance criteria.

| NFR | Test-First Example |
|---|---|
| Performance | Define workload, percentiles, and thresholds before optimizing |
| Security | Write allow/deny cases for principal, action, and resource |
| Reliability | Define state after timeout/restart |
| Accessibility | Define keyboard/focus/semantic behavior |
| Compatibility | Define browser/OS matrix |
| Observability | Define correlation fields and secret redaction |
| Data integrity | Define invariants and reconciliation behavior |

### 16.1. Performance Test-First

Define:
- Dataset and workload.
- Concurrency.
- P95/P99 or target thresholds.
- Error rate.
- Environment.
- Warm/cold state.

Then implement and optimize. Do not write a workload-free benchmark and treat elapsed runtime as a requirement.

### 16.2. Security Test-First

Examples:
- User A reads own resource: allow.
- User A reads User B's resource: deny.
- Tenant A sends B's `tenantId`: still restricted by identity.
- Denied response leaks no data.
- No side effects on deny.

These tests shape API authorization boundaries before endpoints are finalized.

### 16.3. Do Not Force NFRs Into Fake Assertions

A unit test completing under one millisecond does not prove production SLA compliance. Pick test levels and environments capable of providing real evidence.

## 17. TDD With API Contracts and Specification by Example

Specification by Example uses concrete examples to clarify rules and align business, development, and testing.

### 17.1. Given–When–Then

~~~gherkin
Feature: Transfer between active accounts

  Scenario: Transfer succeeds when source has sufficient funds
    Given source account has balance 1000000 VND
    And target account has balance 200000 VND
    And both accounts are active
    When 100000 VND is transferred with operation ID "OP-01"
    Then the transfer status is "COMPLETED"
    And source balance is 900000 VND
    And target balance is 300000 VND
~~~

This example states behavior in business terms. It can serve as an acceptance test or translate into unit/component tests depending on scope.

### 17.2. Scenario Outline

When cases share structure with varying data:

~~~gherkin
Scenario Outline: Invalid amount is rejected
  Given source account has balance 1000000 VND
  When a transfer is requested with amount <amount>
  Then the request is rejected with <reason>
  And both balances remain unchanged

Examples:
  | amount | reason |
  | 0      | AMOUNT_MUST_BE_POSITIVE |
  | -1     | AMOUNT_MUST_BE_POSITIVE |
~~~

Each row still needs an ID or link to conditions when individual traceability is required.

### 17.3. Contract Before Implementation

Writing consumer-facing tests or contract examples upfront clarifies:
- Request schemas.
- Response schemas.
- Status/error codes.
- Idempotency behaviors.
- Versioning.
- Backward compatibility.

Contract tests do not replace integration tests proving the service runs properly in a real environment.

## 18. TDD With Legacy Systems

TDD in greenfield code is relatively straightforward because the team controls initial design. In legacy systems, current behavior may be undocumented, tests hard to run, or dependencies hard to swap.

### 18.1. Characterization Tests

Characterization tests record current system behavior so the team can make changes safely. They do not automatically assert that current behavior is business-correct.

Process:
1. Pick a well-scoped flow.
2. Prepare representative data.
3. Record current outputs, states, and side effects.
4. Cross-check against requirements or business owners.
5. Classify behaviors to keep, fix, or clarify.
6. Write tests for confirmed behaviors.
7. Refactor or modify incrementally.

### 18.2. Seams for Introducing Tests

Seams can be introduced at:
- Clocks.
- File systems.
- Network clients.
- Database access.
- Message publishers.
- External providers.
- Random generators.

A seam is a boundary allowing you to control or replace dependencies in tests. You do not need to rewrite the entire legacy system before testing; open a small seam around the behavior changing now.

### 18.3. Test-First for Bug Fixes

When a defect is found:
1. Reproduce the bug with a test.
2. Confirm the test fails on the buggy version.
3. Fix the code.
4. Confirm the test passes.
5. Run related regressions.
6. Link the test to defect, requirement, and condition.

Bug reproduction tests should be kept if they protect an important behavior prone to recurrence.

## 19. TDD in Teams and Review Workflows

TDD is not merely an individual technique. Teams must align on reviewing tests and behaviors.

### 19.1. Pair Programming

One person focuses on tests and behavior; the other questions requirements, edge cases, and design. Roles can rotate:
- Driver writes tests.
- Navigator reviews expected outcomes and proposes next examples.
- Once tests pass, both refactor together.

### 19.2. Reviewing Tests Before Code

Reviewers should check:
- Does the test stem from a requirement/risk?
- Are inputs and preconditions clear?
- Are expected results approved?
- Are critical side effects asserted?
- Does the test depend on implementation details?
- Are fixtures minimal and independent?
- Do failures provide enough diagnostics?

Reviewing tests prior to implementation catches business misunderstandings early.

### 19.3. Definition of Done for a TDD Cycle

Sample checklist:
- New test failed because behavior was absent.
- Expected results were confirmed.
- Minimal implementation turned the test green.
- Related tests all pass.
- Refactoring is complete.
- Fixtures and cleanup are stable.
- Traceability is updated.
- No tests were disabled to make the pipeline green.

## 20. TDD and Evaluation Metrics

Never evaluate TDD solely by test counts or coverage percentages.

Track instead:
- Percentage of requirements/conditions covered by tests.
- Defects caught before merge.
- Escaped defects post-release.
- Feedback turnaround time.
- Test runtime.
- Flaky rate.
- Investigation effort.
- Maintenance hours.
- Frequency of refactors needlessly breaking tests.
- Defect reproducibility.

### 20.1. Coverage Does Not Prove Good Tests

100% line coverage can still miss:
- Boundaries.
- Negative paths.
- Authorization.
- Side effects.
- Error handling.
- State transitions.

TDD creates tests first, yet does not guarantee expected values are accurate. Review test design and traceability.

### 20.2. Do Not Turn Metrics Into Wrong Incentives

If teams are judged by test count, they create trivial, low-value tests. If judged purely by coverage, they write weak assertions just to execute lines. Evaluate by risk reduction, expected-result quality, defect escape, and investigation cost.

## 21. When Does TDD Fit Well and When Should It Be Adapted?

TDD shines when:
- Business rules are clear or can be clarified via examples.
- Logic has observable inputs/outputs and expected results.
- Components can be tested quickly.
- The team needs to shape APIs or domain models.
- Refactoring occurs frequently.
- Defects can be reproduced via tests.

Adjust when:
- Exploring unfamiliar technology or unclear UIs.
- Requirements are still shifting without stable oracles.
- Hardware or environments are hard to automate.
- Short-lived learning prototypes.
- Current test setups are too expensive for fast loops.

When automated tests cannot yet be written, start with examples, acceptance criteria, exploratory charters, or contracts. Once understanding and seams stabilize, convert stable behaviors into automated tests.

### 21.1. Spikes and Prototypes

Spikes reduce technical uncertainty. Short experiments can be discarded or rebuilt properly. Never treat untested, uncontrolled prototypes as production-ready implementations.

### 21.2. UI and Visual Behavior

For aesthetic or layout behaviors, test-first can still establish acceptance examples, screenshot baselines, accessibility requirements, and interactions. Combine with human review because pixel assertions are poor oracles for every user experience aspect.

### 21.3. Systems Depending on External Providers

Start with contracts/stubs to shape internal behavior, then add sandbox integration tests to verify real protocols and side effects. Never rely solely on mocks as proof for payments, emails, or brokers.

## 22. Anti-Patterns in TDD

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Writing tests after code and calling it TDD | Loses upfront design loop | Write behavioral tests before implementation |
| Tests failing due to environment | Red signal is meaningless | Verify tests run and fail on the right assertion |
| Writing too many tests at once | Hard to pinpoint causes | Keep loops small |
| Coding too much in Green | Over-engineering | Implement only enough for the chosen example |
| Skipping Refactor | Duplication accumulates in tests and code | Dedicate a step to improve structure |
| Testing private methods | Couples to implementation | Assert public behavior |
| Mocking every dependency | Tests verify fake interactions only | Use doubles at boundaries |
| Overly weak assertions | Tests pass despite wrong behavior | Assert state, output, and invariants |
| Oversized fixtures | Slow and hard to understand | Minimal fixtures |
| Ignoring failure paths | Buggy side effects go undetected | Write negative/recovery tests |
| Editing expected results to pass | Hides defects | Cross-check requirements before editing |
| Retrying flaky tests endlessly | Masks bugs and bloats runtime | Investigate root cause, cap retries |
| Chasing coverage targets | Increases weak test count | Measure condition/risk and assertion strength |
| Refactoring while Red | Hard to isolate errors | Return to Green before refactoring |

## 23. Sample Test Cases for the TDD Workflow

| Test ID | Action | Expected |
|---|---|---|
| TDD-01 | Write test for unimplemented behavior | Test fails on the right assertion |
| TDD-02 | Test fails due to environment | Classified as setup issue, not counted as Red |
| TDD-03 | Add minimal implementation | Test turns Green |
| TDD-04 | Run all related tests | No regressions |
| TDD-05 | Refactor after Green | Behavior unchanged, suite stays passing |
| TDD-06 | Change private implementation | Behavioral tests still pass |
| TDD-07 | Requirement changes | Expected results and traceability reviewed |
| TDD-08 | Add boundary case | Boundary behavior matches contract |
| TDD-09 | Add negative case | No forbidden side effects occur |
| TDD-10 | Test dependency timeout | Status and retries follow policy |
| TDD-11 | Test same operation ID | No duplicate side effects created |
| TDD-12 | Run tests independently | No order dependence |
| TDD-13 | Run tests in parallel | Fixtures and cleanup do not conflict |
| TDD-14 | Test against real database | Transactions/constraints behave properly |
| TDD-15 | Test provider contract | Adapter complies with contract |
| TDD-16 | Legacy characterization test | Current behavior clearly captured |
| TDD-17 | Bug fix with regression test | Fails before fix, passes after fix |
| TDD-18 | Review test | Clear requirement/risk, inputs, and expected results |

### 23.1. Process Pass Criteria

Do not verify only that the final test passes. You can retain evidence of:
- Initial test revision and Red result.
- Implementation commit/patch.
- Green result.
- Refactoring changes.
- Regression outcomes.
- Requirement/condition links.

Not every project needs to archive every step of every cycle. For critical changes or audited workflows, commit history and CI logs can provide this evidence.

## 24. Applying TDD to a New Requirement

1. Read the requirement and identify actors, inputs, outputs, states, and side effects.
2. Clarify acceptance criteria, boundaries, and open questions.
3. Identify risks and invariants.
4. Select the appropriate test level for the first behavior.
5. Write a test with preconditions, action, and expected outcome.
6. Run the test to confirm Red for the right reason.
7. Implement minimal code to turn Green.
8. Run the new test and related regressions.
9. Refactor code, tests, and dependency boundaries.
10. Rerun the suite after refactoring.
11. Add subsequent conditions driven by risks and coverage gaps.
12. Update Requirement ID, Risk ID, Condition ID, and Test Case ID links.
13. Collect evidence and update test execution records.
14. Review residual risks and tests needed at integration levels.

### 24.1. Questions After Every Cycle

- Which rule does this test prove?
- Which requirement sourced the expected result?
- Did the test fail for the right reason?
- Did the implementation add unnecessary logic?
- Can the API or dependencies be simplified?
- Are any invariants or side effects unasserted?
- Is the test independent and easy to diagnose?
- Does the next condition carry higher risk?

## 25. TDD and Behavioral Design Review Checklist

**Before Implementation**
- Are requirements and acceptance criteria clear?
- Are actors, inputs, outputs, and states defined?
- Have key boundaries and negative paths been considered?
- Are risks and invariants recorded?
- Do expected results have confirmed sources?
- Does the first test target a small, observable behavior?

**Red**
- Does the test execute cleanly in the environment?
- Does it fail because behavior is missing?
- Is the failure at the relevant assertion?
- Are fixtures and dependencies reproducible?

**Green**
- Does the implementation address only needed behavior?
- Are there no shortcuts hardcoded to a single fixture?
- Do both new and old tests pass?
- Are side effects and invariants verified?

**Refactor**
- Were duplication and coupling reduced?
- Are domain behaviors and dependencies clearly separated?
- Do tests still verify public behavior?
- Does the related suite stay passing?
- Were business behaviors kept unchanged during refactoring?

**Test Quality and Traceability**
- Does the test have proper Requirement/Risk/Condition IDs?
- Are inputs, preconditions, actions, and expected results complete?
- Are boundaries, errors, and state transitions covered per risk?
- Are fixtures minimal and cleanup clear?
- Do tests provide enough diagnostics for investigation?
- Is integration/contract evidence added where needed?
- Are coverage percentages avoided as sole proof?

## 26. Conclusion

TDD embeds upfront behavioral design into an observable loop: write a test, confirm it fails for the right reason, implement minimally, and refactor once tests pass. This discipline forces early clarity around inputs, expected results, invariants, and side effects while letting tests act as consumers to evaluate APIs, domain models, and dependency boundaries.

TDD delivers value only when tests represent confirmed requirements and verify meaningful behaviors. Pick examples by risk, expand deliberately with equivalence partitioning, boundary analysis, decision tables, and state transitions, and add integration or acceptance tests when real-boundary proof is required. When tests link to requirements, risks, and conditions—backed by independent fixtures, clear expectations, and rich diagnostics—TDD enables small changes, safe refactoring, and sustained meaningful coverage across the product lifecycle.
