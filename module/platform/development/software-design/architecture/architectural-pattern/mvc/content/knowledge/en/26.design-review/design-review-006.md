# Reviewing Behavior Coverage Through Testing

## Objective

A test suite can achieve high line coverage and still miss critical behaviors that users and systems depend on. For example, tests might execute through a Controller and an application service while checking only the success response; cases involving missing permissions, invalid inputs, invalid states, or duplicated side effects remain unverified.

Reviewing behavior coverage starts from what the system must do and what scenarios can occur, then maps those against existing tests. This approach evaluates the test suite by business and HTTP contracts rather than solely by lines of code executed.

In a Model–View–Controller application, behaviors requiring coverage span from requests, Controllers, application services, and domain models to persistence, Views, or response bodies. This lesson covers building a behavior catalog, creating a traceability matrix, selecting test cases, measuring coverage, and identifying gaps.

After this lesson, learners can:

- Distinguish behavior coverage from line coverage, branch coverage, and requirement coverage.
- Translate requirements and business rules into observable test scenarios.
- Build an actor–action–state–result matrix and link tests to behaviors.
- Select tests using equivalence partitioning, boundary values, decision tables, and state transitions.
- Evaluate coverage across Controller, service, domain, persistence, View, and security.
- Apply unit tests, MVC tests, integration tests, and end-to-end tests at the right layers.
- Spot tests that merely execute code without verifying results or side effects.
- Use coverage reports and mutation testing as supporting signals.
- Propose review criteria and risk-appropriate quality gates.

## 1. What is behavior coverage?

Behavior coverage is the degree to which a test suite verifies the defined behaviors of a system. A behavior describes how the application reacts to a specific scenario, consisting of an actor, preconditions, an action, and an expected outcome.

For example, for an order cancellation feature:

- The order owner can cancel a pending order.
- Other users cannot cancel the order.
- A shipped order cannot be cancelled.
- A nonexistent order returns an appropriate error result.
- A rejected request does not mutate data.
- A successful cancellation records an audit log or event per contract.

A test that merely calls cancel() and gets no exception does not prove these behaviors are protected. Tests must assert order state, access permissions, responses, and side effects per scenario.

### Behaviors must be observable

A good behavior for the catalog must have a verifiable outcome. Outcomes can be:

- HTTP status, headers, and response body.
- Selected View and attributes placed in the Spring Model.
- Domain state before and after the operation.
- Records created, updated, or left unchanged.
- Events, messages, or audit records emitted.
- Rejected actions.
- Errors translated into safe responses.
- Interactions across requests or between multiple users.

Behavior coverage is not a single standard number calculated automatically by every tool. It is a systematic way to assess how thoroughly important behaviors are verified. A team can define its own metric, but must specify which behaviors make up the denominator.

## 2. Distinguishing coverage types

Different coverage metrics answer different questions and complement one another.

| Coverage type | Question | Example |
|---|---|---|
| Line coverage | Which lines of code executed? | The line calling repository ran |
| Statement coverage | Which statements executed? | State update statement ran |
| Branch coverage | Which conditional branches were taken? | Owner and non-owner branches |
| Condition coverage | Did individual Boolean conditions evaluate to true/false? | isOwner and isAdmin |
| Method coverage | Which methods were called? | Controller detail method was called |
| Requirement coverage | Which requirements have linked tests? | Cancel-order requirement has tests |
| Behavior coverage | Which scenarios and business outcomes are verified? | Owner can cancel; non-owner is rejected |
| Mutation testing | Do tests catch intentional bugs introduced into code? | Removing owner check causes a test to fail |

### Why can high line coverage still miss bugs?

Suppose the code is:

    if (order.isPending() && accessPolicy.isOwner(actor, order)) {
        order.cancel();
    }

A test using only a pending order and the owner may execute every line. However, it has not proven:

- Shipped orders are rejected.
- Non-owners are rejected.
- When one condition is false, state does not change.
- Both conditions combine properly across cases.

A test suite can reach 100% line coverage while missing important condition combinations or behaviors. Conversely, some lines may stay unexecuted in tests while belonging to boilerplate or unreachable cases. Therefore, never treat a single percentage as a proxy for quality.

### Coverage does not equal test quality

Tests need strong assertions. A test calling an endpoint and asserting only status 200 can miss missing response fields, wrong owners, or wrong persisted states. Coverage reports show what code ran; assertions and test design determine what was actually verified.

## 3. Defining units of behavior

Before writing tests, break a feature down into clearly scoped behaviors. You can use the template:

    Actor + Preconditions + Action + Expected outcome

Example:

| Element | Value |
|---|---|
| Actor | Alice, order owner |
| Preconditions | Order is in PENDING status |
| Action | Submit cancel-order request |
| Expected outcome | Order transitions to CANCELLED; success response; audit event recorded |

Another scenario:

| Element | Value |
|---|---|
| Actor | Bob, not the order owner |
| Preconditions | Alice's order is PENDING |
| Action | Bob submits cancel request |
| Expected outcome | Request rejected; order state and business audit log unchanged |

Each behavior should clarify:

- Who performs it?
- Which resource is affected?
- What is the initial state?
- Which preconditions must hold?
- What action is requested?
- What is the success or failure outcome?
- Which side effects are permitted?
- Is the outcome observed at HTTP, domain, or persistence?

### Distinguishing primary and secondary behaviors

Primary behaviors are the outcomes committed by the use case. Secondary behaviors may include logs, metrics, audits, or notifications. Not every internal detail needs its own test; verify side effects when they affect correctness, security, traceability, or integration contracts.

## 4. Building a behavior catalog

A behavior catalog is the set of scenarios requiring tests for a feature or module. Sources include:

- User stories and acceptance criteria.
- Use cases and business rules.
- API contracts or form contracts.
- State machines and domain invariants.
- Security policies.
- Error handling policies.
- Event and integration contracts.
- Past incidents.
- Recent changes or high-risk code areas.

Do not read only Controllers to build the list. One endpoint can invoke multiple use cases; the same use case can be invoked from APIs, forms, jobs, or message handlers.

### Example catalog for order cancellation

| ID | Behavior | Risk level |
|---|---|---|
| ORD-CAN-01 | Owner cancels PENDING order successfully | High |
| ORD-CAN-02 | Non-owner cannot cancel order | Critical |
| ORD-CAN-03 | SHIPPED order cannot be cancelled | High |
| ORD-CAN-04 | Nonexistent ID returns appropriate error | Medium |
| ORD-CAN-05 | Request missing CSRF token under session auth | High |
| ORD-CAN-06 | Rejected request does not update data | Critical |
| ORD-CAN-07 | Successful cancellation records audit/event with right semantics | High |
| ORD-CAN-08 | Retried request does not duplicate side effects | High |

The catalog should be reviewed with domain experts and security owners. An unrecorded behavior is easily omitted from the test suite.

## 5. Requirement–behavior–test traceability matrix

A traceability matrix links requirements to behaviors and executable tests. It helps answer two questions:

1. Does every important requirement have tests?
2. Which behavior or risk does each test protect?

Example:

| Requirement | Behavior ID | Test | Layer |
|---|---|---|---|
| Owner can cancel when PENDING | ORD-CAN-01 | cancelPendingOrderByOwner | Application |
| Non-owners cannot cancel | ORD-CAN-02 | rejectsCancellationByNonOwner | Policy + MVC |
| Cannot cancel shipped orders | ORD-CAN-03 | rejectsCancellationAfterShipment | Domain |
| Nonexistent order returns 404 | ORD-CAN-04 | missingOrderReturnsNotFound | MVC |
| CSRF required | ORD-CAN-05 | postWithoutCsrfIsRejected | Security MVC |
| Rejected request writes no data | ORD-CAN-06 | deniedCancelDoesNotPersist | Persistence integration |
| Audit event recorded | ORD-CAN-07 | successfulCancelPublishesAudit | Application integration |
| Retry does not repeat side effects | ORD-CAN-08 | repeatedCancelIsIdempotent | Integration |

A single behavior may require tests across multiple layers. For example, a policy test confirms non-owners are denied; an MVC test confirms the error maps to the right status; a persistence test confirms data stays unchanged.

### Do not turn the matrix into a method list

A test method can assert multiple conditions, yet a method name alone does not prove a behavior was verified. Document preconditions and outcomes explicitly. One behavior might require parameterized tests or state-transition tests.

### Traceability statuses

You can use these statuses:

- Covered: test runs with sufficient assertions to verify the behavior.
- Partial: test exists but misses an important branch, actor, or outcome.
- Missing: no test yet.
- Deferred: postponed with documented rationale and an assigned owner.
- Not applicable: does not apply, with rationale.

Never mark Covered merely because a test shares the requirement's name.

## 6. Selecting tests via equivalence partitioning

Equivalence partitioning divides inputs into groups expected to be handled by the same rule. Instead of trying every value, choose a representative from each partition.

For example, a book-copy count field must be a non-negative integer:

| Partition | Example | Outcome |
|---|---:|---|
| Negative integer | -1 | Rejected |
| Zero | 0 | Accepted |
| Valid positive integer | 4 | Accepted |
| Exceeds business limit | 1000000 | Rejected if limit exists |
| Not an integer | abc | Binding/conversion error |
| Missing value | Field omitted | Binding/validation error |

One representative test per partition catches distinct classes of bugs. If rules vary by actor type or resource state, partition along those dimensions as well.

### Do not merge partitions just because they all fail

Negative numbers, malformed values, and out-of-range values may all be rejected, yet the handling layer and response can differ. If the contract requires field-level validation errors, tests must distinguish the exact error type.

## 7. Selecting tests via boundary values

Defects frequently appear at the boundary between valid and invalid. For a range from 0 to 100, values worth testing include:

- -1: just below lower bound.
- 0: lower bound.
- 1: just above lower bound.
- 99: just below upper bound.
- 100: upper bound.
- 101: just above upper bound.

For date, time, file size, or retry-count rules, test just before, exactly at, and just after the boundary.

### Example with a cancellation window

Suppose users may cancel an order within 15 minutes of placing it:

| Timestamp | Outcome under assumed policy |
|---|---|
| 14 minutes 59 seconds | Allowed to cancel |
| Exactly 15 minutes | Clarify inclusive/exclusive policy |
| 15 minutes 1 second | Rejected |

Never guess boundary operators. Acceptance criteria must define which side exact 15 minutes falls on, and tests must pin down that exact semantics.

## 8. Using decision tables for multiple conditions

When outcomes depend on multiple Boolean conditions, decision tables enumerate meaningful combinations.

Example order cancellation policy:

- A: actor is owner or has admin permission.
- B: order is in PENDING status.
- C: request satisfies time-window condition.

| A | B | C | Outcome |
|---|---|---|---|
| True | True | True | Allow cancellation |
| False | True | True | Reject for permission |
| True | False | True | Reject for status |
| True | True | False | Reject for time window |
| False | False | True | Reject per defined policy |
| False | True | False | Reject for permission/time window |
| True | False | False | Reject for status/time window |
| False | False | False | Reject |

The table illustrates combinations; precedence when multiple conditions fail simultaneously must follow security policy and the error contract. Tests do not strictly need every combination if certain combinations are impossible, though exclusions must be explained.

### MC/DC and condition coverage

For safety-critical or high-stakes decision logic, Modified Condition/Decision Coverage (MC/DC) proves each Boolean condition can independently affect the decision outcome. It is stronger than branch coverage in some contexts, though it does not replace full business behavior testing.

## 9. Using state transitions to test business lifecycles

Many domain objects have states and allow only specific transitions. Tests must verify both permitted and forbidden transitions.

Order example:

    PENDING -> CONFIRMED -> SHIPPED -> DELIVERED
        |
        +----> CANCELLED

A transition table can look like:

| Current state | Action | Next state | Outcome |
|---|---|---|---|
| PENDING | Confirm | CONFIRMED | Valid |
| PENDING | Cancel | CANCELLED | Valid if actor has permission |
| CONFIRMED | Ship | SHIPPED | Valid |
| SHIPPED | Deliver | DELIVERED | Valid |
| SHIPPED | Cancel | Unchanged | Rejected |
| DELIVERED | Cancel | Unchanged | Rejected |
| CANCELLED | Ship | Unchanged | Rejected |

State transition tests should assert:

- The new state is correct.
- The prior state stays unchanged when a transition fails.
- Events emit only when transitions succeed.
- Invalid transitions return the right error.
- Repeated or concurrent requests do not regress state.

## 10. Applying behavior coverage to each MVC layer

Each layer has distinct behaviors, and not everything should be tested via Controller tests.

### Controller and HTTP boundary

Cover:

- URLs and HTTP methods.
- Path variables, query parameters, headers, and bodies.
- Binding and validation.
- Authentication and authorization at the web boundary.
- Statuses, redirects, response bodies, and content types.
- View names and model attributes.
- Error mapping.

### Application service

Cover:

- Successful use case execution.
- Rejection conditions.
- Domain/repository coordination sequence.
- Transactions and side effects.
- Idempotency rules.
- Failures from dependencies.

### Domain model

Cover:

- Invariants.
- Valid state transitions.
- Forbidden state transitions.
- Boundaries and decision rules.
- Calculation results.

### Persistence

Cover:

- Accurate saving and loading of state.
- Owner/tenant-scoped queries.
- Constraints and uniqueness.
- Transaction rollback on errors.
- Optimistic locking or concurrency behavior where applicable.

### View

Cover:

- Required data is rendered.
- Empty, loading, or error states where present.
- Validation messages display properly.
- Actions appear only when matching permissions.
- Untrusted content is escaped.
- Forms submit required fields and tokens.

Hiding buttons in the View does not replace server-side authorization. Add tests calling endpoints directly with unauthorized actors.

## 11. Building a behavior matrix for an MVC endpoint

Example endpoint POST /orders/{id}/cancel:

| Category | Scenario | Outcome to verify |
|---|---|---|
| Success | Order owner, PENDING | Redirect or success response; state CANCELLED |
| Authentication | Anonymous | Login redirect or 401 by client type |
| Authorization | Another user | 403/404 per policy; data unchanged |
| State | SHIPPED | Conflict; data unchanged |
| Resource | Nonexistent ID | 404 per contract |
| Input | Malformed ID | Appropriate binding/conversion error |
| CSRF | Missing token under session auth | Rejected by security filter |
| Persistence | Error while saving | Transaction rolled back |
| Side effect | Successful cancellation | Audit/event per contract |
| Retry | Request resubmitted | No duplicate side effects beyond semantics |

From this matrix, the team decides which layer hosts each test. An end-to-end test is not needed for every combination; many rules belong in fast domain or application tests, while representative flows run end-to-end across MVC.

## 12. Choosing the right testing layer

A sound strategy spans multiple layers:

| Layer | Scope | Suitable behaviors |
|---|---|---|
| Unit test | Method/domain/policy | Rules, boundaries, transitions, decisions |
| Application test | Use case and fake/mock dependencies | Orchestration, permissions, side effects |
| MVC slice test | Controller and Spring MVC infrastructure | Mapping, binding, validation, responses |
| Security integration test | Filter chain and security config | Authentication, authorization, CSRF |
| Persistence integration test | ORM and database | Queries, constraints, transactions |
| End-to-end test | Browser/API to full system | Critical user journeys |

### Avoid dumping all behavior coverage into E2E

End-to-end tests are expensive, slower, and more prone to flakiness. If a domain rule can be verified with a unit test, verify it there. E2E should confirm representative journeys and critical integrations.

### Do not rely solely on unit tests

Unit tests do not prove routes map properly, templates render properly, security filters are configured, or database transactions work. Test at the boundaries where behaviors are exposed.

## 13. Example unit test for domain behavior

Suppose Order can cancel only when PENDING:

    public class Order {
        private final UUID id;
        private OrderStatus status;

        public Order(UUID id, OrderStatus status) {
            this.id = id;
            this.status = status;
        }

        public void cancel() {
            if (status != OrderStatus.PENDING) {
                throw new IllegalStateException(
                        "Only pending orders can be cancelled");
            }

            status = OrderStatus.CANCELLED;
        }

        public OrderStatus status() {
            return status;
        }
    }

Testing valid behavior:

    @Test
    void pendingOrderCanBeCancelled() {
        Order order = new Order(
                UUID.randomUUID(),
                OrderStatus.PENDING);

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

Testing forbidden behavior:

    @Test
    void shippedOrderCannotBeCancelled() {
        Order order = new Order(
                UUID.randomUUID(),
                OrderStatus.SHIPPED);

        assertThrows(
                IllegalStateException.class,
                order::cancel);

        assertEquals(OrderStatus.SHIPPED, order.status());
    }

The second test asserts not only that an exception is thrown, but also that state remains unchanged. That is an essential behavioral assertion.

## 14. Example application service test

The use case loads the order, checks permissions, and asks the domain to cancel. When permission is denied, the repository must not save and events must not publish.

    @Test
    void nonOwnerCannotCancelOrder() {
        Order order = pendingOrderOwnedBy("alice");

        when(repository.findById(order.id()))
                .thenReturn(Optional.of(order));

        doThrow(new AccessDeniedException("Denied"))
                .when(accessPolicy)
                .checkCanCancel("bob", order);

        assertThrows(
                AccessDeniedException.class,
                () -> cancelOrder.execute(
                        new CancelOrderCommand("bob", order.id())));

        verify(repository, never()).save(any());
        verify(eventPublisher, never()).publish(any());
        assertEquals(OrderStatus.PENDING, order.status());
    }

This test covers one application behavior: unauthorized actors are rejected before persistence writes or event publication. It does not replace access-policy tests; the policy needs dedicated tests across owner, admin, tenant, and action combinations.

## 15. Example MVC test with MockMvc

MockMvc verifies HTTP contracts and Spring MVC mappings without booting a full server per test.

    @WebMvcTest(OrderController.class)
    class OrderControllerTest {

        @Autowired
        MockMvc mockMvc;

        @MockBean
        CancelOrder cancelOrder;

        @Test
        @WithMockUser(username = "alice", roles = "USER")
        void successfulCancellationRedirectsToOrder() throws Exception {
            UUID orderId = UUID.randomUUID();

            mockMvc.perform(post("/orders/" + orderId + "/cancel")
                            .with(csrf()))
                    .andExpect(status().is3xxRedirection())
                    .andExpect(redirectedUrl("/orders/" + orderId));
        }
    }

This assumes the Controller uses form login and Post/Redirect/Get. For REST APIs, responses might be 200, 202, or 204 per contract. When tests use `@WithMockUser`, they inject a mock security context and do not test real login/session flows.

### Testing rejected requests

Test anonymous and unauthorized users:

    @Test
    void anonymousRequestIsNotAllowed() throws Exception {
        mockMvc.perform(post("/orders/42/cancel")
                        .with(csrf()))
                .andExpect(status().is3xxRedirection());
    }

    @Test
    @WithMockUser(username = "viewer", roles = "VIEWER")
    void viewerCannotCancelOrder() throws Exception {
        mockMvc.perform(post("/orders/42/cancel")
                        .with(csrf()))
                .andExpect(status().isForbidden());
    }

Specific statuses depend on AuthenticationEntryPoint and AccessDeniedHandler configuration. Verify against the application's actual contract.

### Testing CSRF separately

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void missingCsrfTokenIsRejected() throws Exception {
        mockMvc.perform(post("/orders/42/cancel"))
                .andExpect(status().isForbidden());
    }

This test confirms the security filter chain rejects requests missing a token. It does not verify object-level authorization; that is a separate behavior requiring its own test.

## 16. Testing response and View behavior

In server-rendered MVC, status 200 is not enough. Verify the exact View and Model attributes:

    mockMvc.perform(get("/orders/42"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/detail"))
            .andExpect(model().attributeExists("order"))
            .andExpect(model().attribute("canCancel", true));

Template integration tests can additionally verify:

- Order name and status render properly.
- The cancel button appears when canCancel is true.
- The button does not appear when canCancel is false.
- Validation errors render next to fields.
- User-entered content is escaped.

When using Thymeleaf, test rendering real templates to catch expression or fragment errors. Controller slice tests verify models and view names, but may miss final HTML rendering bugs.

## 17. Testing persistence and transaction behavior

Database-related behaviors require tests with an appropriate repository or database.

Examples:

- Successful order cancellation is persisted.
- Rejected requests write no data.
- Exceptions inside a transaction trigger rollback.
- Unique constraints are enforced.
- Queries never return another tenant's data.
- Optimistic locks detect concurrent updates.
- Retries do not create duplicate audit records or events.

A unit test mocking a repository only verifies whether code asked to call save or not. It does not prove SQL, mappings, transactions, or constraints work. Use integration tests with a real database or Testcontainers for those behaviors.

### Testing rollback

You can intentionally fail a dependency after a write within the same transaction, then re-read the database to confirm rollback. The test must execute through the Spring transaction proxy; instantiating the service directly with `new` will not test transaction annotations.

## 18. Testing security behaviors

Security behaviors carry high risk and belong explicitly in the catalog.

Cover:

- Anonymous vs. authenticated users.
- Sufficient vs. insufficient roles/authorities.
- Owner vs. non-owner.
- Correct tenant vs. other tenant.
- Read permission distinct from edit/delete permission.
- Sensitive fields immune to mass assignment.
- Valid vs. missing CSRF tokens.
- Session logout and timeout.
- No data leaks on 403/404 responses.
- Rejected requests produce zero side effects.

An actor–resource–action matrix helps avoid testing only roles. For example, two users both hold role USER, yet only the owner may modify the resource.

### Tests must not rely on the UI

Hiding a button does not secure an endpoint. Call endpoints directly using MockMvc or API tests with unauthorized actors. Also verify data stays unchanged after rejected requests.

## 19. Measuring coverage automatically with JaCoCo

JaCoCo generates coverage reports for Java code. In Maven, add the JaCoCo plugin to collect execution data and produce reports.

Condensed configuration example:

    <plugin>
        <groupId>org.jacoco</groupId>
        <artifactId>jacoco-maven-plugin</artifactId>
        <version>0.8.12</version>
        <executions>
            <execution>
                <goals>
                    <goal>prepare-agent</goal>
                </goals>
            </execution>
            <execution>
                <id>report</id>
                <phase>verify</phase>
                <goals>
                    <goal>report</goal>
                </goals>
            </execution>
        </executions>
    </plugin>

Run:

    mvn clean verify

HTML reports typically appear under target/site/jacoco/index.html. Paths may vary by module or build setup.

JaCoCo reports instruction, line, branch, complexity, and unexecuted classes/methods. It cannot tell whether an acceptance criterion or business behavior has been verified.

### Using coverage as a signal

Thresholds for branch or line coverage can be set on critical modules, though thresholds should not be picked merely for a flattering number. Evaluate:

- Does critical business code have tests?
- Are rejection branches verified?
- Do new changes decrease coverage?
- Are assertions strong enough?
- Are uncovered sections low-risk with clear rationale?

Never delete tests or write meaningless tests just to satisfy a threshold.

## 20. Mutation testing to evaluate test strength

Mutation testing introduces small intentional faults into code, called mutants. Examples:

- Changing greater-than to greater-than-or-equal.
- Changing AND to OR.
- Removing an owner check.
- Changing plus 1 to plus 2 on a quantity.
- Removing an event publish call.
- Altering a status code or error branch.

If tests fail when a mutant is introduced, the mutant is killed. If tests still pass, the mutant survived and may signal a gap in the test suite or a change with no behavioral impact.

Mutation score is typically calculated as:

    mutation score =
        killed mutants / (valid mutants - excluded mutants) * 100%

Exclude equivalent mutants and analyze timed-out or unrun mutants. A high mutation score does not prove all behaviors are covered, yet it gauges whether tests detect meaningful small defects.

### Example

Code:

    if (quantity > 0 && quantity <= stock) {
        reserve(quantity);
    }

A mutant may change quantity greater than 0 to quantity greater than or equal to 0. If tests only pass quantity 1, the mutant survives. Adding a test with quantity 0 catches the boundary discrepancy.

Focus mutation testing on domain rules, authorization, and high-risk logic before applying it broadly across an entire repository.

## 21. Detecting gaps in the test suite

A practical review walks from behavior to test and back from test to behavior.

### From behavior to test

For each row in the behavior catalog, ask:

- Is there a concrete test?
- Which layer does the test run at?
- Are preconditions set accurately?
- Do assertions verify the exact outcome?
- Are state changes or side effects verified?
- Would the test fail if the behavior broke?

### From test to behavior

For each test, ask:

- Which requirement does it protect?
- Does it duplicate another test?
- Does it test implementation details or observable behavior?
- Does it have meaningful assertions?
- Could the test be removed without losing any proof?

A test that cannot be traced to any behavior or risk may be redundant, though review carefully before deleting since it might guard an important technical contract.

### Signs of weak tests

- Asserting only that response is non-null.
- Asserting only status 200 across all cases.
- Not checking post-operation state.
- Not checking side effects or the absence of side effects.
- Using the same actor for both positive and negative paths.
- No boundary-state data.
- Mocking every dependency and skipping necessary integration checks.
- Tests depending on execution order or unreset shared data.
- Assertions unable to distinguish valid outcomes from some invalid ones.

## 22. Prioritizing coverage by risk

Not every behavior carries equal importance. When time is limited, prioritize by impact and likelihood.

Consider:

- Impact: If broken, what is the consequence?
- Likelihood: How probable is a bug?
- Exposure: Is the feature heavily used or externally exposed?
- Change frequency: Does the code change often?
- Complexity: Are there many conditions, states, or integrations?
- Detectability: Would failures be caught easily before causing damage?

Example:

| Behavior | Risk | Test priority |
|---|---|---|
| Authorization on private resources | Critical | Mandatory |
| Calculating totals or stock | Critical | Mandatory |
| Transactions and rollback | High | High |
| Basic form validation | Medium–high | High |
| Empty state on content page | Low–medium | By usage |
| Alignment of a decorative label | Low | Selective visual test |

Never use risk scores to skip legal, security, or mandatory acceptance criteria. Risk-based testing prioritizes depth rather than eliminating testing responsibility.

## 23. Coverage in changes and code reviews

Every pull request can specify:

- Which behaviors were added or changed?
- Which Behavior IDs or acceptance criteria are involved?
- Which layer do new tests belong to?
- Are both positive and negative paths tested?
- Did HTTP, View, or event contracts change?
- Are security, transactions, or data migrations affected?
- Did coverage drop in critical code areas?
- Are any gaps accepted, and who owns them?

Reviewers should check whether tests can catch real bugs rather than merely counting test methods or looking at aggregate coverage percentages.

### When behavior changes

If product behavior changes intentionally, update:

1. Acceptance criteria or the behavior catalog.
2. The traceability matrix.
3. Tests expecting the old behavior.
4. New tests for the new behavior.
5. Related API/View docs or runbooks.

Never edit expected results just to make tests pass without confirming the change aligns with requirements.

## 24. Keeping tests stable and repeatable

A behavior test suite is useful only when it runs reliably.

- Each test prepares its own needed data.
- No dependence on test execution order.
- Reset repositories or databases between tests.
- Use fake clocks for time-based rules.
- Avoid fixed sleeps to wait for async work; use Awaitility or bounded synchronization.
- Never call real production services in tests.
- Use fixtures showing actor, resource, and state clearly.
- Test race conditions with synchronized concurrency tests.
- Document reasons whenever a test is disabled or flaky.

For time-based rules, injecting a Clock makes boundary timestamps deterministic. For random IDs, capture IDs in variables for clear assertions and tracing.

## 25. Behavior coverage review workflow

You can follow this workflow during design review:

1. Select the use case or change to evaluate.
2. Read acceptance criteria, business rules, and API/View contracts.
3. List actors, resources, states, and actions.
4. Identify positive, negative, boundary, and error scenarios.
5. Add security, persistence, and side-effect behaviors.
6. Assign IDs and risk levels to each behavior.
7. Link each behavior to existing tests or tests to write.
8. Determine the appropriate test layer per behavior.
9. Read assertions to ensure tests actually prove outcomes.
10. Check line/branch coverage to spot unexecuted code.
11. Apply mutation testing on critical logic where appropriate.
12. Explicitly mark missing, partial, or deferred behaviors.
13. Request additional tests before approving high-risk changes.
14. Update the matrix when contracts or business rules change.

## 26. Comprehensive review example

A pull request adds book-quantity updates to an MVC app. The reviewer should not check only whether the Controller has GET and POST tests.

A behavior catalog might be:

| ID | Behavior | Appropriate test |
|---|---|---|
| BOOK-QTY-01 | Valid quantity is updated | Application + MVC |
| BOOK-QTY-02 | Zero quantity is accepted | Boundary unit + MVC |
| BOOK-QTY-03 | Negative quantity is rejected | Validation + domain |
| BOOK-QTY-04 | Nonexistent ID returns 404 | MVC |
| BOOK-QTY-05 | Unauthorized user cannot update | Security + application |
| BOOK-QTY-06 | Data stays unchanged on validation failure | Persistence integration |
| BOOK-QTY-07 | Both Views display the new quantity | MVC/template integration |
| BOOK-QTY-08 | Concurrent update requests lose no data per policy | Concurrency integration |

The reviewer checks that the BOOK-QTY-07 test loads both Views after updating and verifies content reflects the same data source. Simply asserting both endpoints return 200 does not prove that requirement.

If code branches on negative vs. positive quantities while tests only send positive values, branch reports can spot the uncovered branch. Still, the behavior catalog explains why testing negative quantities and unchanged persistence state matters.

## 27. Behavior coverage assessment checklist

### Catalog and traceability

- Critical requirements and business rules have been translated into concrete behaviors.
- Each behavior has an actor, preconditions, action, and expected outcome.
- Behaviors have stable IDs or references.
- Each behavior is linked to tests and test layers.
- Missing/partial/deferred items have rationale and owners.

### Test design

- Positive and negative paths exist.
- Equivalence partitioning and boundary values are covered.
- Decision tables or state transitions are used when multiple conditions/states exist.
- Security, error, and side-effect behaviors are covered.
- Assertions verify post-operation results and state.
- Tests verify more than code execution.

### MVC layers

- Controller mapping, binding, validation, and responses are tested.
- Application use cases and domain invariants are tested.
- Persistence, transactions, and concurrency are tested where relevant.
- View rendering and form contracts are tested.
- Authentication, authorization, and CSRF are tested.
- Integration and E2E cover representative journeys.

### Test suite quality

- Tests are independent, stable, and repeatable.
- Coverage reports are used to find unexecuted code.
- Mutation testing is considered for high-risk logic.
- 100% coverage is not chased with weak assertions.
- Pull requests clearly state behavior coverage and remaining gaps.

## Conclusion

Reviewing behavior coverage begins with asking how the system must react in each scenario. A behavior catalog and traceability matrix connect requirements to tests; equivalence partitioning, boundary values, decision tables, and state transitions select meaningful cases. In MVC, testing must span from the HTTP boundary to application/domain, persistence, and View, placing each behavior at the appropriate test layer.

Line and branch coverage reveal how much code executed; mutation testing reveals whether tests catch certain injected faults. These signals supplement reviewing assertions and traceability. A test suite with strong behavior coverage proves success paths, rejection paths, post-operation state, and key side effects, establishing a more trustworthy basis for design reviews and system changes.
