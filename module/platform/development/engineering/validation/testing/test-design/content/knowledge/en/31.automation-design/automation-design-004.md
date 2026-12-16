# Parameterizing Tests While Keeping Names and Results Understandable

Test parameterization (parameterized testing) allows running the same test structure against multiple different datasets. This approach is useful when a business rule needs verification across many values: zero quantity, boundary quantities, valid roles, invalid statuses, error codes, or condition combinations. Instead of copying many nearly identical tests, the team can define data as discrete cases and execute them with a shared test.

However, grouping data into a table does not automatically make tests easy to understand. If the report only prints "test case 17 failed", if the test name is "should work", or if data is described with columns like `a`, `b`, `expected`, readers still have to open the code to understand the scenario. A well-parameterized test suite preserves the link between **the business case, inputs, expected results, test names, and failure evidence**.

The goal of this lesson is to design parameterization that reduces code duplication without losing the meaning of each test case. Each data row needs a reason to exist, a readable name in reports, clear inputs and expectations, and traceability to the source rule. The lesson also covers choosing datasets, avoiding combinatorial explosion, handling abnormal data, and balancing shared tests with dedicated named tests for special behaviors.

## Learning Objectives

After this lesson, learners can:

- Explain when to use parameterized tests and when to write separate tests.
- Design test data structures with names, IDs, purpose, inputs, and expected results.
- Name each case so failure reports are self-explanatory.
- Trace each case to requirements, rules, or risks.
- Use data tables, data providers, or test case objects suited to the framework.
- Choose data representing equivalence classes, boundary values, and business conditions.
- Avoid data duplication, vague assertions, and index-only test names.
- Distinguish independent tests from tests dependent on state or execution order.
- Control combinatorial growth using risk analysis and pairwise testing.
- Organize shared data while preserving the meaning of individual cases.
- Design easily investigable error messages and reports.
- Maintain datasets as contracts or business rules change.

## 1. What Is a Parameterized Test?

A parameterized test is a test defined once but executed multiple times with different parameter sets. Each parameter set represents one test case.

For example, a course fee calculation rule might need checking for:

- A free course.
- A course with a standard fee.
- A discounted course.
- A discount equal to 0.
- A discount equal to the entire original price.
- A discount exceeding the original price.

If all cases call the same function and share a similar assertion structure, parameterized testing avoids repeating setup and execution boilerplate.

### 1.1. Non-Parameterized Example

~~~typescript
it("returns zero for a free course", () => {
  expect(calculatePrice(0, 0)).toBe(0);
});

it("returns the original price without discount", () => {
  expect(calculatePrice(100, 0)).toBe(100);
});

it("subtracts a discount", () => {
  expect(calculatePrice(100, 20)).toBe(80);
});
~~~

These tests are readable, but the function call and assertions are repeated.

### 1.2. The Same Cases as a Table

~~~typescript
it.each([
  { name: "free course", price: 0, discount: 0, expected: 0 },
  { name: "no discount", price: 100, discount: 0, expected: 100 },
  { name: "regular discount", price: 100, discount: 20, expected: 80 }
])("calculates price for $name", ({ price, discount, expected }) => {
  expect(calculatePrice(price, discount)).toBe(expected);
});
~~~

The test is written once yet executes three cases. Each run's name includes the scenario, making reports easier to read.

### 1.3. Each Row Is Still a Test Case

A data row is not merely an auxiliary value for a test. It represents a case that has:

- A goal or rule to verify.
- Preconditions.
- Inputs.
- Action.
- Expected outcome.
- Name or identifier.
- Failure evidence.

If two rows serve different purposes, their names and descriptions must reflect that difference. Never name them `case 1`, `case 2` and force readers to look up the table to understand the intent.

## 2. When Should You Parameterize?

Parameterized tests fit when cases share the exact same behavior under test and differ only in data or outcome.

Consider parameterizing when:

- The same function is tested across many input values.
- Multiple equivalence classes share the same execution structure.
- The same boundary rule needs testing at several points.
- Multiple error codes map under the same rule.
- Multiple roles verify the same access policy.
- Multiple states test the same state transition.
- A standard set of examples runs across multiple versions or implementations.

### 2.1. Signs Not to Parameterize

Write separate tests when:

- Each case requires a very different setup workflow.
- Assertions differ fundamentally in nature.
- One case needs many steps or dedicated dependencies.
- A generic name causes reports to obscure meaning.
- A high-risk case needs its own description, evidence, and diagnostics.
- Test logic begins accumulating branches by case type.

If a shared test looks like:

~~~typescript
if (caseType === "timeout") {
  // setup timeout
} else if (caseType === "permission") {
  // setup user permission
} else if (caseType === "payment") {
  // setup payment provider
}
~~~

and each branch has different assertions, this structure has likely bundled tests with different goals. Split the tests or split parameter groups by behavior.

### 2.2. Do Not Parameterize Just to Reduce Line Count

Fewer lines of code do not equate to higher quality. A standalone test with a clear name is sometimes easier to read and investigate than a large data table. The selection criteria are behavioral consistency and result comprehensibility.

## 3. Structure of a Readable Test Case

A parameterized case should carry enough context for readers to understand what it proves.

| Field | Purpose | Example |
|---|---|---|
| id | Stable identifier | ENR-BOUND-003 |
| name | Short name shown in reports | rejects enrollment when no seats remain |
| requirement | Source rule or requirement | ENR-RULE-04 |
| purpose | Reason for choosing the case | Check zero-seat boundary |
| arrange | Preconditions or background data | Open course, 0 seats remaining |
| input | Action input | Learner learner-17 |
| expected | Expected outcome | Reject with COURSE_FULL |
| assertions | Observations to verify | No enrollment created, no event emitted |
| tags | Classification or filtering | boundary, enrollment |

Not every framework requires all these fields. This is a design model; choose fields useful for reporting, traceability, and maintenance.

### 3.1. IDs and Names Have Different Roles

- IDs remain stable for linking with requirements, reports, defects, or test management.
- Names express the situation for humans.

Do not use names as IDs if names might change editorially. Nor should IDs serve as the sole display name, since codes like `TC-017` do not explain behavior.

### 3.2. Names Should Describe Conditions and Outcomes

A readable naming pattern:

~~~text
<action> when <condition> -> <expected outcome>
~~~

Examples:

- allows enrollment when the course is open and seats remain
- rejects enrollment when the course is full
- rejects inactive learner even when seats remain
- returns validation error when discount exceeds course price

Names do not need to recite every input. Include the condition that makes the case distinct.

### 3.3. Avoid Meaningless Names

The following names are inadequate:

- works correctly
- valid input
- invalid case
- test 1
- scenario A
- should return expected

When a test fails, these names do not reveal which condition caused the error.

## 4. Designing Meaningful Data Tables

A good data table lets readers understand each case without tracking column positions or guessing conventions.

### 4.1. Use Semantic Column Names

Avoid:

~~~typescript
[
  [100, 20, 80],
  [0, 0, 0],
  [100, 100, 0]
]
~~~

Readers have to memorize that the first number is price, the second is discount, and the last is result.

Prefer:

~~~typescript
[
  {
    name: "regular discount",
    originalPrice: 100,
    discountAmount: 20,
    expectedPrice: 80
  },
  {
    name: "free course",
    originalPrice: 0,
    discountAmount: 0,
    expectedPrice: 0
  },
  {
    name: "full discount",
    originalPrice: 100,
    discountAmount: 100,
    expectedPrice: 0
  }
]
~~~

### 4.2. Explicitly Name Special Data

If a value is chosen because it lies right on a boundary, state it clearly:

- exactly at minimum quantity
- one below allowed age
- maximum supported file size
- empty search phrase
- unknown role

These names distinguish intentionally chosen values from arbitrary ones.

### 4.3. Do Not Overload One Column with Multiple Meanings

Avoid input columns holding free-form strings like:

~~~text
user active learner course open 0 seats
~~~

If a test needs distinct attributes, model them as a structured object. Descriptive strings work for `name` or `purpose`, while actual data needs explicit types and fields.

### 4.4. Use Appropriate Data Types

- Use integers for quantities if the domain does not permit fractions.
- Use decimals or the smallest currency unit per contract for money.
- Use timezone-aware types or normalized values for dates/times.
- Use enums or union types for states.
- Distinguish missing, null, and empty values.

Do not use a string `"null"` to represent null, missing field, and empty string alike.

## 5. Dynamic Test Naming

Many frameworks let you generate test names from parameterized data. Names should contain meaningful distinctions without becoming overly long.

### 5.1. Naming Pattern

~~~typescript
it.each(cases)(
  "$id: $name",
  ({ input, expected }) => {
    expect(validate(input)).toEqual(expected);
  }
);
~~~

Reports can display:

~~~text
ENR-BOUND-003: rejects enrollment when no seats remain
ENR-ROLE-002: rejects instructor account from learner enrollment
ENR-STATE-004: rejects enrollment when registration is closed
~~~

### 5.2. Names Must Not Depend on Row Order

If a name is `case 1`, inserting a new row at the top of the table shifts every subsequent number. Historical reports and defect links can become confusing.

Use stable IDs or descriptive names. If the framework appends an index automatically, still include an explicit ID in the display name.

### 5.3. Avoid Overly Long Names or Sensitive Data

Do not put full payloads, real emails, tokens, account numbers, or personal data into test names. Names should describe the situation class, while detailed data lives in fixtures or access-controlled reports.

### 5.4. Avoid Duplicate Names

Two cases sharing the same name make reports ambiguous about which run failed. Each case needs a unique display name within the suite or an accompanying ID.

## 6. Parameterization Example Using Enrollment Rules

Suppose an enrollment service must satisfy:

- Active account.
- Role is learner.
- Course registration is open.
- Course has remaining seats.

Check function:

~~~typescript
type Learner = {
  active: boolean;
  role: "learner" | "instructor" | "admin";
};

type Course = {
  registrationOpen: boolean;
  remainingSeats: number;
};

function canEnroll(user: Learner, course: Course): boolean {
  return user.active
    && user.role === "learner"
    && course.registrationOpen
    && course.remainingSeats > 0;
}
~~~

### 6.1. Test Table

~~~typescript
const enrollmentCases = [
  {
    id: "ENR-001",
    name: "allows active learner when registration is open and seats remain",
    user: { active: true, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: true
  },
  {
    id: "ENR-002",
    name: "rejects inactive learner",
    user: { active: false, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-003",
    name: "rejects instructor account",
    user: { active: true, role: "instructor" },
    course: { registrationOpen: true, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-004",
    name: "rejects when registration is closed",
    user: { active: true, role: "learner" },
    course: { registrationOpen: false, remainingSeats: 1 },
    expected: false
  },
  {
    id: "ENR-005",
    name: "rejects when no seats remain",
    user: { active: true, role: "learner" },
    course: { registrationOpen: true, remainingSeats: 0 },
    expected: false
  }
];
~~~

### 6.2. Executable Test

~~~typescript
it.each(enrollmentCases)(
  "$id: $name",
  ({ user, course, expected }) => {
    expect(canEnroll(user, course)).toBe(expected);
  }
);
~~~

Each case is reported individually. When `ENR-005` fails, the name immediately reveals that the zero-seats rule has an issue.

### 6.3. Do Not Merge Assertions with Different Goals

The function above only returns a Boolean, so a single assertion is appropriate. When testing a real service, different cases may need different checks:

- Do not call `PaymentGateway` when the account is inactive.
- Do not create an `Enrollment` when the course is closed.
- Do not emit `EnrollmentConfirmed` when seats are full.

If those assertions share the same structure, an `expectedEffects` field can be added. If each situation requires a different flow, split tests so names and evidence stay clear.

## 7. Combining Equivalence Partitioning and Boundary Values

Parameterized testing is a data representation mechanism; it does not decide which data should exist. Datasets must come from test design techniques.

### 7.1. Equivalence Partitioning

For remaining seats:

- Valid class: integer greater than 0.
- Full-seats class: equal to 0.
- Invalid class: negative numbers if negatives are disallowed.
- Wrong-type class: strings or null if the contract can receive those values.

Each class needs at least one representative. There is no need to list every positive integer if behavior is identical and introduces no extra risk.

### 7.2. Boundary Values

If remaining capacity must be greater than 0, notable points are:

| Case ID | Value | Reason |
|---|---:|---|
| SEAT-001 | -1 | Below valid range |
| SEAT-002 | 0 | Exactly at out-of-seats boundary |
| SEAT-003 | 1 | Minimum valid value |
| SEAT-004 | 2 | Next valid value |

Test names should reflect the role of each value rather than just writing `remainingSeats=0`.

### 7.3. Meaningful Data Over Data Volume

A table of 100 random numbers is not necessarily better than four purposefully chosen cases. Be able to explain why each row exists:

- Covers a class.
- Tests a boundary.
- Reproduces a known defect.
- Tests a business branch.
- Tests a special value such as null or an unknown enum.

### 7.4. Tagging Case Purpose

Category or tags can be added:

~~~typescript
{
  id: "SEAT-002",
  name: "rejects exactly zero remaining seats",
  category: "boundary",
  requirement: "ENR-RULE-04",
  remainingSeats: 0,
  expected: "COURSE_FULL"
}
~~~

This enables filtering reports by boundary, equivalence, regression, or security.

## 8. Expected Outcomes Must Be Sufficiently Specific

A simple `expected=false` field is sometimes insufficient. If a test only checks a pure function's Boolean return, it may fit. For a service with side effects, expectations need to describe more.

### 8.1. Structured Expectations

~~~typescript
{
  id: "ENR-005",
  name: "rejects enrollment when course is full",
  input: {
    learnerId: "learner-17",
    courseId: "course-10"
  },
  expected: {
    outcome: "rejected",
    errorCode: "COURSE_FULL",
    enrollmentCreated: false,
    paymentRequested: false,
    confirmationEventPublished: false
  }
}
~~~

### 8.2. Corresponding Assertions

~~~typescript
expect(result.outcome).toBe(testCase.expected.outcome);
expect(result.errorCode).toBe(testCase.expected.errorCode);
expect(repository.savedEnrollments).toHaveLength(0);
expect(paymentGateway.chargeCalls).toHaveLength(0);
expect(eventPublisher.events).toHaveLength(0);
~~~

If all cases share the exact same assertions, one shared test works. If some cases are unrelated to payment or events, model expected effects explicitly instead of arbitrarily skipping assertions.

### 8.3. Distinguishing "Not Checked" from "Expected Empty"

Do not use `null` to mean both "no result" and "skip checking this field." Use clear structure:

- `expectedError: null` means no error is expected.
- `expectedEvent: []` means no events are expected.
- `assertEvent: false` means the test does not evaluate events.

Choose a consistent convention and document it. Avoid default values that cause tests to silently skip assertions.

## 9. Data Providers and Fixtures

A data provider creates or supplies parameter sets to tests. A fixture is prepared data reused by tests.

### 9.1. Static Data

Use a static table when:

- The case set is small and stable.
- Every row can be read right inside the test file.
- No external system calls are needed to create data.
- Names and expectations need to be reviewed alongside code.

### 9.2. Dedicated Providers

Extract providers into separate functions or files when:

- Multiple test suites share the same case set.
- Data is lengthy or deeply structured.
- Data generation logic can be tested independently.
- Data needs separation by version or locale.

Example:

~~~typescript
function invalidEnrollmentCases() {
  return [
    {
      id: "ENR-002",
      name: "inactive learner",
      user: { active: false, role: "learner" },
      course: { registrationOpen: true, remainingSeats: 1 },
      expectedError: "LEARNER_INACTIVE"
    },
    {
      id: "ENR-004",
      name: "closed registration",
      user: { active: true, role: "learner" },
      course: { registrationOpen: false, remainingSeats: 1 },
      expectedError: "REGISTRATION_CLOSED"
    }
  ];
}
~~~

### 9.3. Avoid Opaque Implicit Data Generation

Providers should not silently:

- Read undeclared files.
- Call external APIs for volatile data.
- Use current wall-clock time as an input.
- Generate random IDs without recording them.
- Rely on execution order of other tests.

If data is generated dynamically, use deterministic seeds or factories, record IDs, and ensure reproducibility.

### 9.4. Fixtures Must Be Independent

Never share a mutable object across multiple cases if tests can mutate it. Each run should receive fresh data or an appropriate deep copy.

Risk example:

~~~typescript
const sharedUser = { active: true, roles: ["learner"] };

it.each(cases)("...", () => {
  sharedUser.roles.push("admin");
  // Subsequent cases may receive modified state.
});
~~~

Create fresh fixtures per case or use immutable data.

## 10. Keeping Tests Independent and Reproducible

Parameterized tests typically execute each row as an individual test. Each run must be state-independent and order-independent.

### 10.1. Setup and Cleanup

For each case:

1. Create fresh fixtures.
2. Set up isolated database or fake state.
3. Execute exactly one action.
4. Check outcomes and side effects.
5. Clean up data, listeners, timers, and resources.

If tests share a database, use controlled unique namespaces or IDs with reliable cleanup.

### 10.2. No Row-Order Dependence

Running tests in random order or in parallel can expose state dependencies. A data table must not require an earlier row to finish so a later row has data, unless intentionally testing a multi-step workflow.

### 10.3. Do Not Turn Setup Errors into Expected Outcomes

If fixture creation fails, the test must report a setup error. Do not convert every exception into an invalid-input outcome so the case passes anyway.

### 10.4. Clocks and Randomness

If a case depends on time, inject a clock or use fake timers. If a case depends on randomness, pass a seed. Do not rely on uncontrolled system time or global random when they affect expected results.

## 11. Avoiding Combinatorial Explosion

With many parameters, the number of combinations grows rapidly.

For example, an API with:

- 4 roles.
- 3 account statuses.
- 3 course statuses.
- 4 seat tiers.
- 3 payment types.

Total full combinations:

\[
4 \times 3 \times 3 \times 4 \times 3 = 432
\]

Not all combinations are valid or valuable. Running all of them can waste time and dilute report focus.

### 11.1. Risk-Based Selection

Prioritize:

- High-impact conditions.
- Boundary values.
- Interacting pairs of conditions.
- Combinations that previously caused bugs.
- Combinations that could grant privileges or trigger dangerous side effects.
- Combinations explicitly specified by business rules.

### 11.2. Pairwise Testing

Pairwise testing selects a test set such that every pair of values from any two parameters appears at least once. It reduces case count when bugs typically arise from pairwise parameter interactions.

Pairwise does not replace:

- Tests for risky three-way or higher condition combinations.
- State transition tests.
- Invariant tests.
- Security tests.
- Boundary value tests.

If a special rule simultaneously involves role, account status, and ownership, add a dedicated test for that combination.

### 11.3. Group Before Combining

Instead of one giant table, split by goal:

- Account condition table.
- Course condition table.
- Capacity condition table.
- Payment condition table.
- High-risk condition interaction table.

These tables still need clear suite names and traceability to source rules.

### 11.4. Exclude Invalid Combinations with Explanation

If the `guest` role cannot invoke the enrollment API due to lacking a session, `guest + payment declined` may be meaningless at the service layer. Document the exclusion reason or test at the appropriate layer. Do not silently drop combinations without justification.

## 12. Parameterizing Error and Exception Tests

Many tests check the same error-mapping pattern from dependencies to business results.

Example:

~~~typescript
const errorCases = [
  {
    id: "PAY-ERR-01",
    name: "maps provider decline to payment declined",
    providerError: new ProviderDeclined(),
    expectedCode: "PAYMENT_DECLINED"
  },
  {
    id: "PAY-ERR-02",
    name: "maps provider timeout to payment pending",
    providerError: new ProviderTimeout(),
    expectedCode: "PAYMENT_PENDING"
  },
  {
    id: "PAY-ERR-03",
    name: "maps unknown provider failure to payment unavailable",
    providerError: new Error("provider unavailable"),
    expectedCode: "PAYMENT_UNAVAILABLE"
  }
];
~~~

### 12.1. Each Error May Have Different Side Effects

A timeout may leave uncertainty about whether the provider charged; a decline confirms no charge occurred; an authentication error should not retry. If expected side effects differ, include them in the case or split tests by behavior.

### 12.2. Do Not Compare Unstable Error Messages

If messages include timestamps, random IDs, or runtime info, check error codes, error types, and stable contractual fields. Compare exact message text only when that wording is a committed interface.

### 12.3. Do Not Swallow Exceptions

Tests must fail if a function fails to throw when required, or throws the wrong error type. Use framework rejection/exception assertions rather than broad try/catch blocks lacking verification.

## 13. Testing Multiple Implementations or Versions with the Same Data

Parameterized tests can run the same case set across multiple implementations:

- In-memory fake and database adapter.
- Legacy parser and new parser.
- API v1 and API v2.
- Supported configurations or locales.

Example:

~~~typescript
const implementations = [
  { name: "in-memory repository", create: createInMemoryRepository },
  { name: "SQL repository", create: createSqlRepository }
];

for (const implementation of implementations) {
  describe("repository contract: " + implementation.name, () => {
    it.each(repositoryCases)(
      "$id: $name",
      async testCase => {
        const repository = implementation.create();
        await runRepositoryCase(repository, testCase);
      }
    );
  });
}
~~~

Report names must identify both the implementation and the case. If `SQL repository / returns saved enrollment` fails, readers know precisely which adapter is affected.

### 13.1. Do Not Assume Every Implementation Shares the Same Environment

An SQL repository may need transactions and cleanup; a fake runs in memory. The shared case set should cover only the shared contract. Implementation-specific characteristics require separate tests.

## 14. Test Names, IDs, and Traceability

Test names display to readers. IDs link tests to requirements and results. Both should remain stable across edits.

### 14.1. ID Conventions

A format like this can be used:

~~~text
<AREA>-<RULE>-<SEQUENCE>
~~~

Examples:

- `ENR-ROLE-001`
- `ENR-BOUND-002`
- `PAY-RETRY-003`
- `SUB-STATE-004`

Specific conventions depend on the team. What matters is that IDs do not collide within the managed scope and are not reused for other purposes.

### 14.2. Multi-Dimensional Traceability

A test case can link to:

- Requirement ID.
- Business rule ID.
- Risk ID.
- Defect ID if regression.
- API/contract version.
- Automation suite.

Example:

| Test ID | Name | Source | Technique | Tag |
|---|---|---|---|---|
| ENR-001 | allows eligible learner with one seat | ENR-RULE-01 | Equivalence | smoke |
| ENR-005 | rejects when seats are exactly zero | ENR-RULE-04 | Boundary | regression |
| ENR-008 | rejects instructor role | ENR-RULE-02 | Decision table | authorization |

### 14.3. Case IDs Do Not Replace Descriptions

IDs aid traceability but do not explain the scenario. Test names still need to describe conditions and outcomes. Conversely, readable names do not replace requirement codes when coverage reporting is needed.

### 14.4. Preserving IDs Across Data Edits

If only wording in a name changes while the goal and rule stay the same, keep the ID. If a case changes goal, source, or the behavior it proves, consider issuing a new ID and keeping historical links rather than silently changing its meaning.

## 15. Easily Investigable Failure Reports

A useful report answers:

- Which case failed?
- Which rule does it check?
- What were the key inputs?
- Where did expected and actual results diverge?
- Did preconditions set up successfully?
- Are there logs, request IDs, or data aiding investigation?

### 15.1. Weak Report Example

~~~text
FAIL: test case 12
Expected false, received true
~~~

### 15.2. Better Report Example

~~~text
FAIL: ENR-005 - rejects when no seats remain
Requirement: ENR-RULE-04
Input: remainingSeats=0, registrationOpen=true,
       learner.active=true, learner.role=learner
Expected: COURSE_FULL; no enrollment; no confirmation event
Actual: enrollment created and confirmation event published
~~~

This report isolates the failing condition and wrong side effects without immediately opening the entire test codebase.

### 15.3. Keeping Sensitive Data Out of Reports

Do not put passwords, tokens, payment details, or real personal data into test names or failure messages. Use synthetic IDs and sanitized data.

### 15.4. Distinguishing Setup Failures from Assertion Failures

If fixture creation fails, the report must indicate a setup failure. Do not misreport it as `expected course full`. If an assertion fails, record expected and actual. If a test times out, record the awaited condition and final state.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Test name is only an index | Cannot tell which case failed | Use IDs and descriptive names |
| Data columns named a, b, c | Hard to understand inputs | Use semantic names |
| Different behaviors in one test | Assertions and setup filled with branches | Split by goal |
| Data lacks a reason | Large table but low coverage | Record purpose or category |
| Expected outcome is only Boolean | Side effects missed | Check state and effects when needed |
| Using null for multiple meanings | Assertions skipped unintentionally | Distinguish missing, null, empty, and not asserted |
| Provider generates unseeded random data | Hard to reproduce | Use seeds and save failing data |
| Sharing mutable objects | Cases affect each other | Create per-case or immutable fixtures |
| Cases depend on row order | Parallel runs fail | Isolate state |
| Full combinations ignoring risk | Slow and hard-to-maintain suite | Equivalence, boundary, pairwise, and risk |
| Assertions check unstable messages | Flaky across runtimes | Check error codes and stable contracts |
| Arbitrarily changing IDs | Historical links broken | Maintain stable IDs |
| Reporting only total PASS count | Unclear which cases did not run | Report by ID, name, tag, and source |

## 17. Parameterized Test Design Process

1. Identify the rule or behavior to test.
2. Identify equivalence classes, boundary values, and risk conditions.
3. Select cases with clear purposes.
4. Define inputs, preconditions, and expected results for each case.
5. Assign stable IDs and descriptive names.
6. Group cases sharing the same action and assertion structure.
7. Choose a data table, provider, or case object.
8. Design display names from IDs and descriptions.
9. Ensure fixtures are independent and reproducible.
10. Write assertions for results and required side effects.
11. Verify reporting by intentionally forcing one case to fail.
12. Review combination counts and justify exclusions.
13. Link cases to requirements, risks, and regression defects.
14. Update data when contracts or rules change.

## 18. Review Checklist

- [ ] Parameterized cases share the same goal and verification structure.
- [ ] Cases needing distinct flows or assertions have been split appropriately.
- [ ] Each row has a stable ID or name, independent of row order.
- [ ] Test names describe meaningful conditions and outcomes.
- [ ] Column names and data types are clear.
- [ ] Inputs distinguish missing, null, empty, and valid values.
- [ ] Each case has a corresponding rationale or test design technique.
- [ ] Expected results are specific enough for the behavior under verification.
- [ ] Important side effects are verified.
- [ ] Setup failures are distinguished from assertion failures.
- [ ] Fixtures are created per run or immutable across runs.
- [ ] No dependence on execution order or other test data.
- [ ] Randomness and clocks are controlled when they affect outcomes.
- [ ] Parameter combinations are chosen by risk, not sheer volume.
- [ ] Pairwise does not replace critical business combinations.
- [ ] Reports show ID, name, key inputs, and expected/actual.
- [ ] No sensitive data is placed in names or error messages.
- [ ] Cases trace back to requirements, rules, or risks.
- [ ] IDs are preserved across edits that do not change the goal.
- [ ] Providers and fixtures are updated when contracts change.

## Conclusion

Parameterization allows running many cases over the same test structure, but it adds value only when every row retains its meaning. Start from rules and test design techniques, then build cases with clear IDs, descriptive names, inputs, expectations, and purposes. Use data tables or providers for cases sharing the same behavior; split tests when setup and assertions differ fundamentally. Test names should help readers immediately grasp failure conditions, while IDs and source links support traceability. Select datasets via equivalence classes, boundary values, and risk; control combinations, state, and dynamically generated data. A well-parameterized test suite reduces code duplication while preserving readable reports, easily investigable results, and meaningful coverage.
