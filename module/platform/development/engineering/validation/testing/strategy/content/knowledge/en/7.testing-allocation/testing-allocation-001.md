# Distinguishing Test Levels, Test Types, and Test Design Techniques

When building a test strategy, the team needs to answer three different questions: at what scope to test, which quality attribute or objective to test, and how to design test cases. These three questions correspond to **test level**, **test type**, and **test technique**.

These three concepts are often confused because a single test case can simultaneously belong to a test level, serve one or more test types, and be designed using a specific technique. Distinguishing them properly helps the team allocate responsibilities, choose environments, avoid unnecessary duplication, and ensure important risks have evidence in the appropriate place.

For example, verifying coupon application rules can be performed at the component level, belonging to functional testing, and designed using decision tables. Checking the entire checkout journey in a near-production environment can belong to the system level while encompassing both functional and performance testing; test cases can be designed from usage flows and boundary value analysis.

## 1. Three Questions to Separate

| Concept | Core question | What it determines | Examples |
| --- | --- | --- | --- |
| Test level | Where and at what scope to test? | Scope of the test object, level of integration, and stage objective | Pricing component testing; integration testing between ordering and payment; full system testing |
| Test type | Which attribute or objective is being evaluated? | Quality aspect or purpose of change to verify | Functional, performance, security, usability, regression testing |
| Test design technique | Which data and cases should be selected to test? | How to analyze the test basis to derive test conditions, data, and cases | Equivalence partitioning, boundary value analysis, decision table, state transition, branch coverage |

There is no one-to-one relationship among these three concepts. One level can contain multiple test types; one test type can be executed at multiple levels; one technique can be used to design cases for multiple different test types.

For example, security testing can be performed at the component level to check authorization functions, at the integration level to verify tokens and permissions between services, or at the system level to test access flows from the user interface. Decision tables can be used to design functional tests for discount rules or role-based access control tests.

## 2. Test Levels: Defining Scope and Boundaries

A test level describes the scope of the object under test and the degree of combination among components. Each level answers a different group of questions and typically has its own test basis, environment, participants, and target defect types.

### Component Testing

Component testing focuses on an individual unit or component, such as a function, class, module, or small service. The component is tested under controllable conditions, and collaborators can be replaced with mocks, stubs, or fakes if the goal is to isolate behavior.

Typical objectives include:

- Verifying internal logic and business rules within the component.
- Testing valid, invalid, boundary inputs, and error states.
- Verifying invariants, return values, and expected side effects.
- Detecting defects early with fast feedback and easy fault localization.

Example: verifying whether an order total calculation function properly handles product prices, shipping fees, coupon codes, and rounding rules. Test cases can run quickly without calling a real payment gateway.

Unit testing is often considered the smallest part of component testing. In practice, the boundary of a "unit" may vary by language and architecture; what matters is clearly describing the object and collaborators within scope.

### Component Integration Testing

Component integration testing focuses on interactions between components or modules. The goal is to find defects in interfaces and collaboration: data passing, call ordering, error handling, transactions, events, and assumptions between both sides.

Example: testing how `CheckoutService` works with `OrderRepository` and `PaymentAdapter`; verifying that order data is saved properly and payment status is updated according to the response.

Integration can be done incrementally or in groups of components. If mocks are used for some dependencies, it must be clearly documented which interactions were tested with real components and which were only simulated.

### System Testing

System testing evaluates the behavior of a complete system within a defined scope. Necessary components are typically deployed together in an integrated environment. The objective is to verify that the system meets functional and non-functional requirements from an end-to-end perspective.

Example: executing a user journey of selecting products, applying a coupon, paying, receiving an order confirmation, and viewing order status. Beyond the happy path, scenarios such as payment rejection, slow dependent services, or page reloads should also be considered.

System testing can encompass multiple test types: functional, performance, security, usability, compatibility, and reliability. System testing should not be understood merely as running a few end-to-end scenarios.

### System Integration Testing

System integration testing focuses on communication between the system under test and external systems or other systems in the operational environment. The objective is to verify inter-system boundaries such as APIs, messages, authentication, data formats, error handling, and interaction rules.

Example: an online store communicating with a payment gateway, shipping service, identity provider, and notification system. Each API might work individually, yet the combined flow still fails due to misconfiguration, version mismatches, timeouts, or inconsistent data semantics.

Contract testing can provide evidence of interface compatibility; integration testing in a sandbox or test environment helps verify part of the real behavior. The scope and limitations of each approach need to be clearly stated.

### Acceptance Testing

Acceptance testing evaluates whether the system meets the needs, acceptance criteria, and conditions of use set by stakeholders. The focus is on fitness for use and readiness for deployment or handover.

Example: business representatives verifying that orders can be created, paid, canceled per policy, and reconciled properly. Acceptance testing may include user acceptance testing (UAT), operational acceptance testing, or contractual acceptance testing, depending on the context.

Users or business representatives typically participate in defining criteria and evaluating results. The testing team may assist with design, data, and environments, but acceptance criteria must reflect the needs and authority of the accountable party.

### Comparison Table of Levels

| Level | Primary object | Common questions | Examples of easily detected defects |
| --- | --- | --- | --- |
| Component | A function, class, module, or small service | Is the isolated logic correct? | Incorrect discount calculation at boundaries |
| Component integration | Interactions between modules within the application scope | Do components collaborate properly? | Incorrect status mapping or improper data persistence |
| System | Complete system | Does the system meet overall requirements? | Order flow fails to complete due to inconsistent state across parts |
| System integration | Communication with other systems | Do systems exchange data properly and handle error scenarios appropriately? | Provider API changes schema or timeouts are unhandled |
| Acceptance | User/business needs and criteria | Is the product fit for use or handover? | Refund workflow does not satisfy business policy |

Not every project needs a separate phase for each level or must use the exact names above. A small team may combine activities, while still clearly specifying the scope, objective, and evidence of each activity.

## 3. Test Types: Defining Attributes or Objectives to Evaluate

A test type describes the quality aspect or purpose the team wants to evaluate. The same level can execute multiple test types depending on risks and requirements.

### Functional Testing

Functional testing evaluates whether the system or component performs what has been specified. The test basis can be requirements, business rules, user stories, acceptance criteria, API contracts, or behavioral models.

Examples:

- Order price is calculated correctly when multiple products and promotions are present.
- Users without administrator privileges cannot access administrative functions.
- An order transitions from `Pending` to `Paid` upon receiving a valid payment confirmation.

Functional testing can appear at every level: checking a pricing function at the component level, state exchanges at the integration level, purchase flows at the system level, and business processes at the acceptance level.

### Non-Functional Testing

Non-functional testing evaluates how the system operates and the quality of the user experience or operations. Attributes may include performance, security, usability, accessibility, reliability, compatibility, installability, and recoverability.

Some examples:

- **Performance:** response time, throughput, resource utilization, and behavior under load.
- **Security:** authentication, authorization, data protection, input handling, and resistance to exploitation within the evaluation scope.
- **Usability:** whether users can complete tasks easily and understand feedback.
- **Reliability and recoverability:** how the system handles failures, restarts, recovers, or continues operating.
- **Compatibility:** behavior across supported browsers, devices, operating systems, or versions.

Non-functional testing is not performed only at the system level. For example, checking the latency of a function or memory usage of a component can be done at the component level; evaluating full-system load typically requires an environment and configuration close to real operations.

### Structural Testing

Structural testing uses the internal structure of code or models to design and evaluate tests. For example, the team can measure statement, branch, condition, or path coverage in code.

Structural testing helps uncover unexecuted logic and guides adding test cases. However, executing a statement or branch does not guarantee that business results are properly verified. Coverage metrics must be read alongside assertion quality, data, and risk.

### Change-Related Testing

This test type focuses on confirming that a change has been handled properly and has not caused unintended impacts.

- **Confirmation testing:** re-running cases related to a fixed defect to verify that the specific defect no longer occurs under the reproduction conditions.
- **Regression testing:** checking areas that may be affected by a change to detect new defects or broken existing behavior.

Example: after fixing a price rounding rule, confirmation testing re-runs the previously failing case; regression testing further checks order totals, coupon codes, invoices, and reports that use the same rule.

### Static Testing and Dynamic Testing

This is another distinction based on whether the test object is executed:

- **Static testing:** evaluating documents, requirements, designs, or code without executing the program. Examples: requirements reviews, code reviews, static analysis.
- **Dynamic testing:** executing the software or component with defined data and conditions to observe behavior.

Static testing can be applied early across many levels of documentation and code, helping detect ambiguities or defects before execution. Dynamic testing provides evidence of behavior at runtime. The two approaches complement each other.

## 4. Test Design Techniques: Choosing How to Create Cases

Test design techniques are methods for analyzing the test basis to identify conditions, data, and cases to test. Technique selection depends on requirement types, system structure, risk, available data, and desired evidence.

Three common groups of techniques are black-box, white-box, and experience-based techniques.

### Black-Box Techniques

Black-box techniques design tests from external behavior, requirements, or business models without relying on internal code structure.

**Equivalence partitioning**

Divides the data domain into groups where values in the same group are expected to be processed similarly. Selecting one or more representatives from each group reduces the number of cases while still covering important behavior groups.

For example, a product quantity field only accepts integers from 1 to 99. It can be partitioned into groups: less than 1, from 1 to 99, greater than 99, and non-integer data. Select representatives such as 0, 5, 100, and 2.5 to test.

**Boundary value analysis**

Defects often appear at the boundaries of valid domains. This technique selects values at the boundary, just below the boundary, and just above the boundary. For the domain 1 to 99, notable values are 0, 1, 2, 98, 99, and 100.

Equivalence partitioning helps identify data groups; boundary value analysis focuses on transition points between valid and invalid groups. The two techniques are often combined.

**Decision table testing**

Uses a table to represent combinations of conditions and corresponding actions or outcomes. Suitable for business rules with multiple interacting conditions.

For example, a coupon code is only applied when the code is valid, the order meets the minimum threshold, and the user belongs to an eligible group:

| Rule | Code valid | Meets minimum threshold | User eligible | Outcome |
| --- | --- | --- | --- | --- |
| 1 | Yes | Yes | Yes | Apply discount |
| 2 | No | Yes | Yes | Reject code |
| 3 | Yes | No | Yes | Reject due to order below minimum |
| 4 | Yes | Yes | No | Reject due to ineligibility |

In systems with many conditions, the team may need additional combinations for full coverage or use risk analysis to select key combinations. Conditions should not be ignored just because the table already has a few illustrative rows.

**State transition testing**

Uses state and event models to identify valid transitions, invalid transitions, and history-dependent behavior.

For example, an order can transition from `Created` to `PendingPayment`, then `Paid` or `PaymentFailed`. An order already `Paid` must not transition back to `PendingPayment` simply because the user resubmits a payment request. Testing should include initial states, events, post-transition states, and forbidden transitions.

**Use-case testing**

Designs cases from interaction flows between actors and the system to achieve a goal. Main flows, alternative flows, and exception flows need to be considered.

For example, the "Place Order" use case has a main flow of selecting products, entering an address, choosing shipping, and paying; alternative flows include using a coupon code; exception flows include out of stock, payment declined, or shipping service unresponsive.

### White-Box Techniques

White-box techniques use the internal structure of code or control flow to design tests. These techniques are useful when evaluating critical statements, branches, conditions, or paths.

**Statement coverage**

Measures the percentage of executable statements executed by the test suite. If there are 100 executable statements and 80 are executed, statement coverage is 80%. It is important to understand how the tool defines executable statements and excluded code.

**Branch coverage**

Measures the percentage of decision branch outcomes executed, such as both the true and false branches of an `if` condition. Branch coverage often reveals cases where a statement has been executed but one decision direction has never been tested.

Example:

```java
if (amount >= minimum && couponIsValid) {
    applyDiscount();
} else {
    rejectCoupon();
}
```

The team needs to create data to test both the apply branch and the reject branch. For expressions with multiple conditions, condition coverage or multiple condition coverage may be needed depending on the required assurance level.

Statement or branch coverage does not prove that all inputs are correct, all condition combinations have been tested, or business requirements have been understood correctly. It is a metric of execution structure and must be combined with black-box techniques and result verification.

### Experience-Based Techniques

These techniques leverage domain knowledge, defect experience, and the tester's exploratory skill.

- **Error guessing:** relying on experience to anticipate where defects are likely, such as entering very long strings, submitting forms multiple times, using special characters, changing time zones, or losing connectivity mid-action.
- **Exploratory testing:** simultaneously learning the system, designing and executing tests, and adjusting exploration direction based on observed results. Session goals, data, steps, and findings should be recorded for review or reproduction.
- **Checklist-based testing:** using a list of questions or conditions accumulated from prior experience and lessons learned. Checklists must be updated so they do not turn into mechanical steps.

Experience-based techniques are especially useful when requirements are incomplete or when seeking unexpected behavior. They do not replace requirements and risk analysis; testing methods and obtained evidence should be documented.

## 5. How to Combine Levels, Types, and Techniques

To design a strategy, the team can follow this sequence:

1. **Identify risks and requirements:** what can go wrong, what are the consequences, and what criteria must be verified?
2. **Select the level:** at which boundary can defects be detected earliest and clearest? Component, integration, system, system integration, or acceptance?
3. **Select the test type:** do we need to evaluate functional correctness, performance, security, usability, structure, or impact of change?
4. **Select the technique:** is the test basis suited for equivalence partitioning, boundary values, decision tables, state transitions, structural coverage, or exploration?
5. **Define evidence and conditions:** data, environment, tools, real or simulated collaborators, pass criteria, and how results are stored.
6. **Assess uncovered areas:** which risks lack evidence, which tests overlap, and where additions are needed?

For example, for the risk "an order may be charged twice when a user resubmits a request," the team can:

- At the component level, directly test idempotency handling logic and state transitions using functional testing, applying decision tables or state transitions to design cases.
- At the component integration level, test how `CheckoutService` and `PaymentAdapter` collaborate when receiving timeouts or slow responses; use mocks to create deterministic error conditions.
- At the system integration level, verify contracts and retry behavior against the payment gateway sandbox, including request identifiers and status query mechanisms.
- At the system or acceptance level, test the user journey and reconcile final outcomes to confirm no duplicate orders or transactions occur within the scenario scope.

Thus, the same risk may require multiple levels and techniques. Each activity should add a specific type of evidence, avoiding running the same scenario repeatedly without increasing confidence.

## 6. Example Test Allocation for an Ordering Feature

Suppose the system has rules: the user selects products, enters a quantity from 1 to 99, applies a coupon when the order qualifies, and then pays via an external provider.

| Level | Test type | Suitable design technique | Example cases and evidence |
| --- | --- | --- | --- |
| Component | Functional | Equivalence partitioning, boundary value analysis | Test quantities 0, 1, 2, 98, 99, 100; verify validation and total calculation results |
| Component | Functional | Decision table | Combine valid code, order threshold, and user group; verify promotion application decision |
| Component | Structural | Statement and branch coverage | Check fee calculation, promotion application, and invalid data rejection branches |
| Component integration | Functional and error handling | State transition, error guessing | Check order state when inventory is out of stock, payment times out, or response is declined |
| System integration | Functional and compatibility | API contract, data partitioning | Verify schema, response codes, currency units, idempotency keys, and API versions |
| System | Functional and non-functional | Use case, load testing, exploratory | Execute order journey; measure response time under load; test connection loss at critical steps |
| Acceptance | Functional and usability | Use case, business checklist | Business representatives verify ordering, cancellation, refund, and status notification workflows |

The allocation above is an example. If security risk is high, the team can add authorization tests at the component level, authentication integration tests, and system tests for access flows. If the product supports multiple browsers or devices, compatibility testing needs to be allocated within an appropriate scope.

## 7. Choosing Levels and Techniques Based on Risk

Not every feature needs the same number of tests at each level. Prioritization should follow impact, likelihood, complexity, and cost of defect detection.

- **Stable, pure logic with many boundary values:** usually suits many fast component tests using equivalence partitioning, boundary values, and decision tables.
- **Multiple collaborating components or shared state:** requires integration testing to catch interface, transaction, ordering, and error-handling defects.
- **External dependencies or version changes:** requires contract verification, adapter testing, and representative integration flows.
- **Risks that only emerge in a complete usage context:** requires selective system or end-to-end testing, such as payment and recovery journeys.
- **Business needs or acceptance regulations:** requires participation of users or authorized representatives at the acceptance level.

Low-level tests are typically fast, stable, and aid fault localization. High-level tests verify multiple components in a near-real context, but are usually slower, more environment-dependent, and harder to diagnose. Therefore, defects should be caught early where controllable, while maintaining sufficient integration and system tests for cross-boundary risks.

There is no fixed ratio among unit, integration, and end-to-end tests that fits every product. Allocation must be based on architecture, risk, feedback speed, environment stability, and maintenance cost.

## 8. Avoiding Confusion and Unnecessary Duplication

Common mistakes when building a test plan:

- **Calling all automated tests unit tests:** automation describes how execution happens, not the level. An automated API test can be an integration or system test.
- **Treating functional as a level:** functional is a test type; it can be evaluated at the component, integration, system, or acceptance level.
- **Treating boundary value as a test type:** it is a data and case design technique that can be used across many test types.
- **Assuming system testing only checks happy paths:** errors, performance, security, compatibility, and related attributes must also be considered.
- **Using mocks to conclude real integration works:** mocks help control collaborators but do not provide sufficient evidence about external systems.
- **Chasing coverage while ignoring outcomes:** executed statements do not mean behavior is verified or risk is controlled.
- **Repeating the exact same scenario at every level:** increases time and cost without adding meaningful evidence. Each level should have a distinct objective.
- **Failing to specify test conditions:** results lacking version, environment, data, and dependencies are hard to reproduce and compare.

To reduce duplication, the team should link each case to a requirement or risk, level, test type, technique, and evidence goal. When a case appears at multiple levels, explain the difference: for example, testing logic with mocks at the component level and verifying real transactions at the integration level.

## 9. Test Allocation Matrix Template

The following matrix can be used during planning. Cells do not need to be filled with test case counts; record the objective or reference the corresponding test suite.

| Risk / requirement | Level | Test type | Technique | Required evidence |
| --- | --- | --- | --- | --- |
| Incorrect order total at boundaries | Component | Functional | Boundary value analysis, equivalence partitioning | Total calculation results for boundary values and data groups |
| Incorrect promotion applied when multiple conditions combine | Component | Functional | Decision table | Results for each key condition combination |
| Order transitions to wrong state on payment failure | Component integration | Functional, error handling | State transition, error guessing | State and data after each response |
| Payment API schema changes | System integration | Functional, compatibility | Contract testing | Consumer/provider or sandbox verification results |
| Order journey is slow under load | System | Performance | Use case, load testing | p95/p99, throughput, error rate at specified load |
| Order workflow complies with policy | Acceptance | Functional, usability | Use case, checklist | Business representative confirmation against acceptance criteria |

The matrix needs to be updated when requirements, architecture, or risk levels change. A cell containing a test name should not be treated as passing evidence; it must reference execution results and specific versions.

## 10. Key Takeaways

- Test levels define the scope and boundaries of the object under test.
- Test types define the quality attribute or objective to be evaluated.
- Test design techniques define how to select test conditions, data, and test cases.
- One level can contain multiple test types; one test type and one technique can appear at multiple levels.
- Test allocation must stem from requirements and risks, while clearly documenting environments, collaborators, and evidence limitations.
- Low-level tests provide fast feedback; integration, system, and acceptance tests provide evidence of interactions and usage context.
- Do not use automation or coverage as the sole proxy for quality; each case must have an objective and verified outcome.

## Self-Check Questions

1. Explain the difference among test level, test type, and test design technique using an example.
2. At which levels can performance testing be conducted? Give examples and explain the scope of each case.
3. For a quantity rule from 1 to 99, apply equivalence partitioning and boundary value analysis to select test data.
4. Why can component testing using mocks not completely replace integration testing with real services?
5. Choose a risk in your business flow and build a matrix containing level, test type, technique, and required evidence.
6. After fixing a pricing calculation defect, distinguish the confirmation test case from the regression test cases that need to be executed.
