# Choosing the Necessary Number of End-to-End Cases for Critical Business Journeys

## 1. The goal of end-to-end testing

A learning platform might let learners enroll in a course via the web, collect tuition via a payment gateway, persist an `Enrollment` in the database, and send a confirmation through a notification service. Unit tests can prove each rule is right; integration tests can prove repositories work with the database; yet only an end-to-end (E2E) journey shows that components are wired together and produce the outcome users actually observe.

An E2E test goes through the application's real entry point—such as the web UI or API—and verifies the final outcome via the external UI or contract. Its scope may span multiple adapters, persistence, and integrated services. A good E2E test answers the question: **does a critical business action complete properly when real boundaries collaborate?**

The goal is not to turn every rule into an E2E test. E2E tests are slower, heavier on test data, and harder to diagnose than unit/integration tests. You need to select a small, high-value set focused on journeys with high risk and high impact.

### Learning outcomes

After this lesson, learners can:

- Distinguish E2E tests from unit, integration, and contract tests.
- Identify critical business journeys and risks that require cross-system verification.
- Select high-value success, failure, and recovery cases.
- Avoid multiplying E2E counts across every combination of roles, data, browsers, and states.
- Design stable E2E tests with isolated data and assertions on observable outcomes.
- Split the test suite into a smoke suite and a fuller risk-based suite.

## 2. Where do E2E tests sit in the testing strategy?

| Test type | Scope | Primary question | Example |
| --- | --- | --- | --- |
| Unit | A function, entity, or Use Case with fake dependencies | Are the rules and decisions right? | A learner cannot enroll when the course is closed |
| Integration | Two or more real components integrated | Do adapters, databases, or transactions work properly? | Repository saves `Enrollment` and handles unique constraint |
| Contract | Contract between two components/services | Are schemas and semantics compatible? | Consumer accepts `EnrollmentRegisteredV1` |
| End-to-end | Journey from entry point to external outcome | Does boundary collaboration produce the right result? | Learner enrolls, pays, and sees `Enrollment` confirmed |

In Clean Architecture, E2E tests do not replace tests in individual rings. They verify wiring, configuration, mapping, and cross-adapter interactions. When an E2E test fails, narrower unit/integration tests help locate the exact layer at fault.

~~~mermaid
flowchart TB
  E2E["E2E: User journey"]
  INT["Integration: Adapters and persistence"]
  UNIT["Unit: Domain and Use Cases"]
  CONTRACT["Contract: Inter-service schema"]
  E2E --> INT
  E2E --> CONTRACT
  INT --> UNIT
~~~

This diagram illustrates scope relationships, not a rule that E2E tests must directly invoke every test underneath. A balanced suite has many unit tests, a focused set of integration/contract tests, and a risk-selected number of E2E tests.

## 3. Start from business journeys, not from screens

A journey describes a goal an actor wants to achieve and the outcome the system commits to. For example:

| Journey | Actor | Expected outcome |
| --- | --- | --- |
| Enroll in a course | Learner | `Enrollment` is confirmed or enters a clear pending state |
| Cancel enrollment | Learner | `Enrollment` is cancelled if policy permits |
| Handle payment failure | Learner and system | No erroneous charge retained; seat is released per policy |
| Instructor views class roster | Instructor | Sees only `Enrollment` records belonging to assigned classes |
| Support staff handles request | Support staff | Action obeys permissions and leaves an audit trail |

One journey can span multiple screens; one screen can serve multiple journeys. Counting pages or endpoints does not tell you how many E2E tests you need.

### 3.1. Define start and end points

For each journey, specify:

1. Actor and entry point: UI, public API, CLI, or message entry point.
2. Preconditions: accounts, tenant, data, and initial state.
3. Key boundaries: controllers, Use Cases, repositories, payment adapters, message adapters.
4. External outcomes: displayed state, response contract, readable data, or side effects to verify.
5. End conditions: completed, rejected, processing, or requiring intervention.

Do not assert implementation details such as how many times a private method ran. Assert the commitment observed by the actor or integrated systems.

## 4. Select cases by risk and evidence value

There is no single E2E count that fits every product. The number of cases depends on how many critical journeys exist, how many distinct boundaries are crossed, and the consequences of misintegration.

Evaluate each journey with these questions:

- **Impact:** if it fails, does it lose money, corrupt data, leak data, or block core operations?
- **Likelihood:** is the flow heavily used, stateful, or dependent on unreliable services?
- **Boundary complexity:** does it cross multiple services, queues, transactions, or authentication layers?
- **Detectability:** would the bug already be caught reliably by unit/integration tests, or only surface when the system is wired together?
- **Recoverability:** can duplicate requests, timeouts, or retries cause duplicate side effects?

You can score Impact, Likelihood, and Integration Uncertainty on a low/medium/high scale to prioritize. There is no need to invent a pseudo-exact scoring formula; the goal is to force the team to justify why a journey needs an E2E test.

### 4.1. Illustrative selection matrix

| Journey/branch | Impact | Integration risk | E2E priority |
| --- | --- | --- | --- |
| Enroll and confirm successfully | High | Multiple boundaries | Yes |
| Payment declined and seat released | High | Payment + reservation | Yes |
| Resubmit the same enrollment request | High | Idempotency + persistence | Yes if duplicates can cause double charge/Enrollment |
| Display secondary status label | Low | Single presenter | Usually unit/presenter test is enough |
| Every color and screen-size combination | Low to medium | UI rendering | Choose visual/component tests; do not multiply E2E |
| Every repository error code | Case-by-case | Persistence | Prefer integration tests; E2E only when impacting a critical journey |

## 5. A small E2E set for the course enrollment journey

For the example system, a starter set might include:

| ID | Scenario | Required evidence |
| --- | --- | --- |
| E2E-01 | Learner enrolls in an open course and payment succeeds | UI/API returns appropriate status; `Enrollment` exists and is confirmed |
| E2E-02 | Payment is declined | User sees appropriate message; `Enrollment` is not confirmed; reservation is released |
| E2E-03 | Duplicate submission of the same enrollment intent | Does not create two `Enrollment` records or capture twice; returns consistent result |
| E2E-04 | User from another tenant attempts to access `Enrollment` | Rejected; no data leaked and no side effects created |
| E2E-05 | Payment provider times out after receiving request | Workflow shows processing/reconciling; retry does not create a duplicate charge |

This is an example selection, not a quota. If idempotency is already thoroughly proven by integration tests and the payment sandbox cannot reliably simulate timeouts, E2E-05 can be replaced by tests at the appropriate boundary. If payment is not part of your product journey, do not keep payment cases just because the table lists them.

### 5.1. Do not multiply tests across every combination

Suppose there are 3 roles, 4 `Enrollment` states, 3 payment methods, and 2 browsers. Running every combination produces 72 E2E cases before even accounting for tenants, locales, and networks. Most combinations can be tested far more effectively with unit, integration, authorization matrix, or component tests.

Only add an E2E case when that combination introduces a new integration path or risk. For example:

- Learners and support staff go through different adapters, which may justify one case per critical capability.
- Two browsers create no difference in server behavior, so running the entire E2E suite on both is rarely necessary.
- State-transition rules should be thoroughly covered by unit tests; E2E only selects states that carry wiring risk across boundaries.

## 6. E2E example with Playwright

Tests should run in a test environment with isolated data and a controlled payment sandbox or test double. Never rely on production payment services or real user data.

Example fixture creating a dedicated tenant, learner, and course for the test:

~~~ts
// tests/e2e/fixtures.ts
import { test as base, expect } from "@playwright/test";

type EnrollmentFixture = {
  learner: { email: string; password: string };
  courseId: string;
};

export const test = base.extend<{
  enrollmentFixture: EnrollmentFixture;
}>({
  enrollmentFixture: async ({ request }, use) => {
    const response = await request.post("/__test__/fixtures/enrollment", {
      data: {
        courseCapacity: 2,
        paymentMode: "APPROVE",
      },
    });
    expect(response.ok()).toBeTruthy();
    const fixture = await response.json();

    await use({
      learner: fixture.learner,
      courseId: fixture.courseId,
    });

    await request.delete("/__test__/fixtures/" + fixture.fixtureId);
  },
});

export { expect };
~~~

Fixture endpoints must be enabled only in test environments, protected, and never deployed publicly. Another option is seeding data through a dedicated test support service or private administrative API.

Successful enrollment case:

~~~ts
// tests/e2e/registration.spec.ts
import { test, expect } from "./fixtures";

test("learner enrolls and sees confirmed Enrollment", async ({
  page,
  enrollmentFixture,
}) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(enrollmentFixture.learner.email);
  await page.getByLabel("Password").fill(enrollmentFixture.learner.password);
  await page.getByRole("button", { name: "Sign in" }).click();

  await page.goto("/courses/" + enrollmentFixture.courseId);
  await page.getByRole("button", { name: "Enroll in course" }).click();
  await page.getByRole("button", { name: "Confirm payment" }).click();

  await expect(
    page.getByRole("status"),
  ).toContainText("Enrollment successful");
  await expect(
    page.getByText("Confirmed", { exact: true }),
  ).toBeVisible();
});
~~~

Role/label locators reflect the user interface and are more resilient than CSS selectors tied to DOM structure. Tests wait on state-based assertions; never insert fixed sleeps hoping the system has finished processing.

### 6.1. Verifying critical side effects

Seeing a success banner alone does not guarantee payment or `Enrollment` was persisted properly. For journeys involving money or critical data, verify using a read-only test support API:

~~~ts
const stateResponse = await request.get(
  "/__test__/enrollments/by-course/" + enrollmentFixture.courseId,
);
expect(stateResponse.ok()).toBeTruthy();

const state = await stateResponse.json();
expect(state.enrollments).toHaveLength(1);
expect(state.enrollments[0].status).toBe("CONFIRMED");
expect(state.payment.captureCount).toBe(1);
~~~

Verification endpoints must read the application's real state, never replacing or mocking the very behavior the E2E test is meant to prove. If a test only needs to verify an external contract, there is no need to query the database directly from the test.

## 7. Keeping E2E tests stable and diagnosable

E2E tests easily become flaky due to networking, timing, shared data, and external services. These practices reduce random failures:

1. **Isolated data:** each test gets its own learner, tenant, course, and idempotency key.
2. **Order independence:** tests can run alone or in parallel without sharing state.
3. **Wait for conditions, not time:** use auto-wait and state-based assertions.
4. **Control dependencies:** use sandboxes or test services with deterministic scenarios for payments, email, and external providers.
5. **Safe data cleanup:** clean up by fixture/test ID; never wipe shared data.
6. **Keep evidence:** save traces, screenshots, network logs, and correlation IDs on failure.
7. **Do not mask failures with retries:** retry tests only to measure flake rate; never treat a passing second run as `PASS` while ignoring the first failure.

Do not mock every adapter in E2E tests. Replacing repositories, controllers, or payment adapters with mocks can leave the test verifying a fake flow. However, do not depend on uncontrolled third-party systems either; choose a sandbox/test environment for the exact boundary being verified.

## 8. Splitting E2E suites by execution cadence

| Suite | Contents | Cadence |
| --- | --- | --- |
| Smoke | A few highest-priority journeys, fast and stable | Every pull request/deploy |
| Critical journey | Core success paths and high-impact failure paths | Main CI or pre-release |
| Extended | Browsers/devices, rare variants, long async workflows | Nightly or scheduled |
| Production synthetic | Safe journeys with controlled accounts/data | Post-deploy or scheduled |

The smoke suite does not replace the full suite. It only detects severe regressions on core paths early. The extended suite can be slower, but it must have an owner and run frequently enough not to become an abandoned test suite.

## 9. When does a branch need its own E2E?

Create a separate E2E case when there is at least one meaningful difference:

- A different entry point or authentication path.
- A different boundary/service with distinct integration risk.
- An irreversible side effect or major consequence.
- A failure mode that can leave data or money inconsistent.
- An access permission with risk of leaking data across users/tenants.
- An asynchronous workflow with intermediate states and dedicated recovery.

If cases only differ in input data while traversing the same integration path, parameterize one test or cover them with unit tests instead of creating nearly identical E2E tests.

## 10. Reading E2E results and locating bugs in the right layer

When an E2E test fails, triage before fixing:

| Symptom | Where to check next |
| --- | --- |
| Cannot sign in | Authentication adapter, session/cookies, test identity |
| UI sends wrong input | Controller/form mapping and client validation |
| HTTP response is wrong while Use Case unit tests pass | Inbound adapter, presenter, or error mapper |
| Data is not saved | Repository adapter, transaction, and database |
| Payment called wrongly or multiple times | Gateway adapter, idempotency, and workflow |
| Event never reaches consumer | Outbox dispatcher, broker contract, and consumer |
| Test fails only when running in parallel | Fixture isolation, shared state, and cleanup |

An E2E test tells you a journey is broken; it does not always point directly to the root cause. Use existing unit/integration tests to narrow it down. If a bug can only be reproduced across boundaries, add a narrower test in the integration layer once the root cause is understood.

## 11. Common design mistakes

- **One E2E per combination:** the suite becomes too slow with many duplicate tests.
- **Testing only happy paths:** fails to catch lost money, duplicate side effects, or broken permissions.
- **Using E2E to test every business rule:** hard to diagnose; move most combinations to unit tests.
- **Mocking all dependencies:** no longer proves real integration.
- **Calling production services:** non-deterministic tests that can trigger real transactions.
- **Using shared data:** tests depend on ordering and become flaky.
- **Fixed sleeps:** slow yet still vulnerable to race conditions.
- **Asserting only HTTP 200:** fails to prove business state or side effects are right.
- **Retrying tests until green:** hides instability.
- **No trace/correlation ID:** hard to locate bugs across multiple services.

## 12. Checklist for selecting and reviewing E2E count

- [ ] Critical business journeys are listed by actor and outcome.
- [ ] Every E2E test has a clear rationale around impact/integration risk.
- [ ] Success paths exist for core journeys.
- [ ] Failure/recovery cases exist for side effects with major consequences.
- [ ] Unit/integration/contract tests are prioritized for lower-risk combinations.
- [ ] Separate E2Es are not created for every field, state, or role when the execution path does not differ.
- [ ] Tests pass through real entry points and adapters under verification.
- [ ] External dependencies run in controlled sandbox/test environments.
- [ ] Data and tenants are isolated; tests run independently and safely in parallel.
- [ ] Assertions verify external outcomes and critical side effects.
- [ ] A smoke suite and an extended suite schedule are established.
- [ ] Failures capture traces, screenshots/logs, and correlation IDs.
- [ ] Flaky tests are fixed at the root rather than masked with retries.

## 13. Practice exercise

A platform has journeys for course enrollment, enrollment cancellation, viewing grades, and exporting class rosters. The team currently has 80 E2E tests, many differing only in minor data or state; CI takes 40 minutes and is frequently flaky.

**Tasks:**

1. Rank the four journeys by impact, likelihood, and boundary risk.
2. Select one happy path for each truly critical journey.
3. Select failure/recovery paths with major consequences, such as payment timeout, duplicate submit, or cross-tenant access.
4. Move pure business-rule combinations to unit tests; move persistence/provider mappings to integration/contract tests.
5. Merge data-only E2E variants into parameterized tests if they share the same contract.
6. Design a smoke suite to run on pull requests and an extended suite to run periodically.
7. Write a Playwright test using an isolated fixture, role-based locators, and state-based assertions.
8. Define the evidence to collect when an E2E fails and how to triage errors by boundary.

**Self-assessment hint:** each E2E test must prove a specific cross-boundary risk. Reducing test count is not an end in itself; the goal is removing duplication while preserving evidence for high-consequence journeys.

## 14. Summary

The right number of E2E cases is determined by **critical business journeys and integration risks**, not by screen counts, endpoint counts, or a fixed ratio. Reserve E2E for core success paths and high-consequence failure/recovery paths; use unit, integration, and contract tests to thoroughly cover remaining rules and combinations.

A small E2E suite is valuable when it goes through real entry points, checks user-observable outcomes, verifies critical side effects, and uses isolated data. Combining smoke/extended suites, traces, and boundary-based triage helps teams keep CI fast while maintaining reliable evidence for essential journeys in Clean Architecture.
