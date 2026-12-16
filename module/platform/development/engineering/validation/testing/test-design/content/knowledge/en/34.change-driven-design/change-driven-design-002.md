# Identifying Tests to Add, Modify, Keep, or Remove

Every change in a product can alter the testing scope. A new requirement may create untested behavioral branches; a bug fix needs a regression test; an API change can affect multiple consumers; a refactoring may preserve behavior while still touching critical paths. Rerunning the entire test suite without analysis can waste time and obscure what truly needs verification. Running only tests adjacent to the modified lines can miss impacts propagating through modules, data, or integration contracts.

**Change-driven test design** is the practice of analyzing a change and deciding which tests to add, modify, keep, or remove. Decisions must be grounded in requirements, behaviors, dependencies, risks, and coverage evidence. The goal is to select a test set strong enough to verify new behaviors and protect existing ones while keeping the test suite valuable, stable, and traceable.

In the **VALIDATION_TESTING_TEST_DESIGN** module, test cases must specify inputs, expected results, and clear links to requirements or business rules. Therefore, when the product changes, the team does not merely update scripts. The team must determine which rules changed, which rules must remain valid, which gaps emerged, and which tests no longer represent supported behavior.

## 1. Why Design Tests Around Changes?

A change often impacts more than the directly edited code. For example, changing how discounts are calculated can affect:

- Order totals.
- Taxes and shipping fees.
- Coupon usage limits.
- Refunds and order cancellations.
- Revenue reports.
- Order detail API responses.
- Events sent to inventory or payment systems.

A test checking only the discount calculation function can verify the local rule, yet remain insufficient to prove that the checkout workflow and downstream consumers still work properly.

Conversely, not every change requires running every test in the repository. If a change affects only an internal parser with a clear dependency graph, the team can run relevant unit, component, and targeted integration tests first; broader regression suites can run at other stages per CI policy.

Change-driven design helps answer four questions:

1. Which behaviors are newly introduced or modified?
2. Which behaviors must continue working as before?
3. Which existing tests remain valid, which need updates, and which have lost their purpose?
4. What additional evidence is needed to mitigate the risk of the change?

## 2. Four Decisions for Tests

Each test related to a change should be categorized into one of four actions.

| Action | When to Choose | Expected Outcome |
|---|---|---|
| **Add** | New behavior, new branch, unprotected bug, or new risk lacking adequate test coverage | Create a new test with inputs, expected result, and traceability |
| **Modify** | Rule, contract, data, setup, or expected result changed intentionally | Update the test to reflect the new requirement while preserving valid invariants |
| **Keep** | Test still protects an unchanged behavior or valid invariant | Retain the test and confirm it runs within the appropriate scope |
| **Remove** | Behavior was removed from the product, test has no purpose, or a replacement test covers it equivalently with clear evidence | Remove the test in a controlled way and update traceability |

These four actions should not be viewed as mandatory sequential steps. A single change may lead the team to add new tests, modify several tests, keep most of the suite, and remove an obsolete test.

### 2.1. Add Does Not Mean Adding One Test per Line of Code

New tests should protect an uncovered behavior or risk. A new code branch might already be exercised by existing API or integration tests. Before adding, check whether existing tests already traverse that behavior with a sufficiently strong oracle.

Conversely, code coverage can rise while meaningful testing is still missing if tests merely execute branches without verifying outcomes. The decision to add must stem from behavioral gaps, not purely coverage percentages.

### 2.2. Modify Does Not Mean Editing Until the Test Turns Green

When a test fails after a change, first determine:

- Is the product behaving incorrectly?
- Was the requirement change approved?
- Is the test using an outdated expected result or faulty oracle?
- Are the setup or data still valid?
- Did the test fail due to environment errors or flakiness?

Only update expected results when the new behavior is intentional and confirmed by requirements. If the product violates an invariant, keep the test failing and report the defect instead of weakening assertions.

### 2.3. Keep Is an Intentional Decision

Keeping a test does not mean ignoring it. You need to know which requirement and risk the test protects, and why the current change does not invalidate it.

A test might not touch the modified code directly yet still protect a module's contract or consumer behavior. If the dependency graph shows an affected path, the test should be run or included in the appropriate regression set.

### 2.4. Remove Requires Evidence

Do not delete a test simply because:

- The test is failing.
- The test runs slowly.
- The test is hard to fix.
- The test is not near the changed code.
- The test has not caught a bug recently.

Before removing a test, verify that the requirement has expired, the behavior is no longer supported, or the test has been replaced by another test with equivalent or stronger oracle and coverage scope.

## 3. Starting by Understanding the Change

Test analysis starts from the change description and business intent, not from the list of modified files.

Information to gather:

- Related requirements or issues.
- Objective and rationale for the change.
- Before and after behaviors.
- Affected APIs, events, schemas, or UIs.
- Involved modules and dependencies.
- Data being read, written, or transformed.
- Access permissions and involved roles.
- Error cases and intermediate states.
- Known risks and deployment conditions.

### 3.1. Writing a Before/After Description

A short description helps pinpoint exactly what changed.

Example:

~~~text
Before:
A coupon can be applied multiple times for the same customer
within a single day.

After:
Each customer can apply the coupon only once per day.

Invariants to preserve:
- Total applications per customer and coupon per day <= 1.
- Retrying the same operation request does not consume a second use.
- Other customers can still use the coupon within the global quota.
~~~

This description highlights the need to test the new behavior, retries, customer scoping, and quotas. Simply modifying the happy-path "apply coupon succeeds" test is not enough.

### 3.2. Distinguishing Intentional Changes From Side Effects

A change can intentionally alter certain outcomes while leaving other behaviors intact.

Example of changing shipping fee rules:

- Intentional: free shipping threshold increases from 300,000 to 400,000.
- Unintentional: tax gets charged twice on the shipping fee.
- Unintentional: already paid orders recalculate shipping fee when opening the details page.

Tests must verify both the changed behavior and unchanged invariants.

## 4. Analyzing the Scope of Impact

Change impact analysis identifies components, behaviors, and tests likely affected by a change.

Dimensions to consider:

1. Requirements and business rules.
2. Modules, packages, and services.
3. APIs, events, and schemas.
4. Data and migrations.
5. Access permissions and tenant scopes.
6. State transitions and workflows.
7. External dependencies.
8. Infrastructure, configuration, and feature flags.
9. Operational observability such as logs, metrics, and alerts.

### 4.1. Direct Impact

Direct impact covers behaviors or components explicitly modified.

Examples:

- Shipping fee calculation function.
- Order creation endpoint.
- Coupon usage counter field.
- Order confirmation event.
- Invoice read permission rule.

Direct tests are usually the first group to review.

### 4.2. Indirect Impact

Indirect impact occurs in consumers, data, or workflows that depend on the changed component.

Examples:

- Changing an API response field can affect mobile apps and integration partners.
- A migration changing a data type can affect reports and background jobs.
- Changing an order status can affect emails, inventory, and refunds.
- Changing a cache key can affect invalidation and tenant isolation.

Indirect impact is typically where regressions slip through if only tests in the modified module are run.

### 4.3. Dependency Mapping

A simple diagram:

~~~text
Checkout API
    |
    v
Pricing Service -----> Coupon Store
    |
    v
Order Database
    |
    +-----> OrderConfirmed event
                 |
                 +-----> Inventory Consumer
                 |
                 +-----> Notification Consumer
                 |
                 +-----> Analytics Pipeline
~~~

If `Pricing Service` changes, examine tests for checkout, coupon store, and downstream flows depending on pricing results. Not every consumer must run if the contract is unrelated, but skipping one requires justification.

### 4.4. Static and Dynamic Dependency Graphs

You can use:

- Static dependencies: imports, call graphs, package dependencies, and schema references.
- Runtime dependencies: traces, service maps, message subscriptions, and telemetry.
- Requirement dependencies: links between business rules, features, and tests.
- Data dependencies: tables, views, event fields, and migrations.

No single source is completely sufficient. Static graphs may miss dynamic dispatch or configuration-driven dependencies; runtime traces may miss rarely used paths; requirement maps may be outdated. Combining sources reduces blind spots.

## 5. Assessing the Risk of a Change

Not all relevant tests share the same priority. Rank them by consequence, likelihood, and scope of impact.

Commonly evaluated factors:

- Impact: consequence if behavior is wrong.
- Likelihood: probability that the change introduces a defect.
- Blast radius: number of modules, users, or transactions affected.
- Change complexity: intricacy and number of dependencies.
- Data criticality: importance of the data.
- Detectability: ability to catch defects before production.
- Reversibility: ability to rollback or recover.
- Usage frequency: how often the behavior occurs.

A simple scoring approach:

\[
\text{Risk score} = \text{Impact} \times \text{Likelihood}
\]

A 1–5 scale can be used for each factor. This is a prioritization tool, not a statistical probability unless the team has calibrated historical data.

### 5.1. Risk Classification Examples

| Change | Impact | Likelihood | Suggested Priority |
|---|---:|---:|---|
| Fix typo on help page | 1 | 1 | Low |
| Add optional field to API response | 3 | 2 | Medium |
| Change total price calculation | 5 | 3 | High |
| Change tenant authorization logic | 5 | 4 | Very High |
| Migration changing business key of large dataset | 5 | 4 | Very High |

Scores should be interpreted in context. A high-impact, low-likelihood change may still warrant deep testing due to severe consequences.

### 5.2. Prioritizing Critical Paths

When time is constrained, prioritize tests protecting:

- Financial data or irreproducible data.
- Authorization and tenant boundaries.
- Transactions and consistency.
- Revenue workflows or core business operations.
- API contracts for external consumers.
- Error recovery capabilities.
- Areas where defects previously occurred.

Do not prioritize solely based on lines of code changed.

## 6. Selecting Tests Based on Change Impact

Multiple sources can guide test selection:

- Tests directly linked to changed requirements.
- Tests linked to modified components or modules.
- Tests of related consumers and dependencies.
- Tests protecting shared invariants.
- Boundary and negative case tests for new rules.
- Regression tests for fixed bugs.
- Integration tests for data flows or side effects.
- Non-functional tests if latency, throughput, security, or reliability could be impacted.

### 6.1. Requirement-Based Selection

Find tests linked to changed requirements or business rules. This works well when traceability is maintained properly.

Limitation: requirement maps can be incomplete or outdated. Cross-check against code, API contracts, and runtime dependencies.

### 6.2. Code-Based Selection

Use modified files, functions, branches, or modules to locate tests traversing that code.

Limitations:

- Tests may execute the code without checking critical expected results.
- Code changes may affect unmapped consumers.
- Schema or configuration changes may not appear fully in code diffs.

### 6.3. Dependency-Based Selection

Select tests for callers, callees, or components sharing data with the changed area, using call graphs, service maps, event consumers, and data dependencies.

Limitation: dynamic or rarely executed dependencies may not show up in observed telemetry.

### 6.4. Risk-Based Selection

Select tests by consequence and failure likelihood even when code did not change directly. For instance, upgrading a database driver can impact every transactional flow using the connection pool.

### 6.5. Combining Multiple Approaches

Reliable selection usually combines requirement, code, dependency, and risk. If a test is selected by multiple sources, its priority increases; if no test exists for an important risk, that signals a need to create a new test.

## 7. When to Add Tests?

Choose Add when the change creates behaviors lacking sufficiently strong test coverage.

Common scenarios:

- Adding a new feature or business rule.
- Adding a new conditional branch or state.
- Fixing a bug that lacks a regression test.
- Adding a data constraint.
- Changing access permissions or scopes.
- Adding a dependency or side effect.
- Adding a new payload type or format.
- Changing retry, timeout, or recovery behavior.
- Discovering gaps in boundaries, negative paths, or concurrency.

### 7.1. Tests for New Requirements

For a new requirement, identify at minimum:

- Happy path.
- Validation and negative paths.
- Relevant boundaries or equivalence classes.
- State transitions if stateful.
- Permissions and tenant boundaries if protected data is involved.
- Side effects and persistence.
- Retries or duplicates if operations can be re-sent.
- Consumer integration if contracts changed.

Not every requirement needs every category. Choose based on rule nature and risk.

### 7.2. Tests for Bug Fixes

A bug fix should have a regression test that reproduces the defect before the fix and verifies correct behavior afterward.

The test should:

1. Use the data and conditions that triggered the bug.
2. Reproduce the failure on the buggy version if possible.
3. Verify the expected result after the fix.
4. Check nearby variants to avoid an overly narrow fix.
5. Link to the issue or defect ID.

If unable to reproduce on the old version due to environment or dependencies, record the evidence and explain why.

### 7.3. Tests for New Risks

A change can introduce risks not explicitly stated as requirements. For example, switching from synchronous to asynchronous processing introduces risks of duplicate messages, out-of-order delivery, or growing backlogs.

Teams should add tests for:

- Duplicate delivery.
- Out-of-order events.
- Retries and dead-letter handling.
- Timeouts and cancellations.
- Consistency between accepted state and completed state.
- Queue lag and resource saturation if performance is impacted.

## 8. When to Modify Tests?

Choose Modify when an existing test remains purposeful, but part of its conditions or expected results changed.

Reasons include:

- Business rule changed.
- API schema or status code changed intentionally.
- State transitions added or removed.
- Setup data became invalid.
- Oracle needs to verify a new invariant.
- Test must traverse a new dependency or configuration.
- Test needs splitting into smaller tests to make failures easier to diagnose.

### 8.1. Modifying Inputs and Fixtures

If a product adds a required field, old fixtures may become invalid. Update test data without losing important variants.

Example:

~~~json
{"customerId":"C-01","amount":100000}
~~~

After the change:

~~~json
{
  "customerId":"C-01",
  "amount":100000,
  "currency":"VND"
}
~~~

If `currency` is required, add tests for missing currency, unsupported currency, and valid currency. Simply adding a default currency to every fixture can turn the suite green while missing the new validation.

### 8.2. Modifying Expected Results

Expected results should only change when the new requirement is confirmed. Record:

- Requirement or decision ID.
- Before and after values.
- Reason for change.
- Affected tests.
- Invariants that must still hold.

If an expected result changes without a traceable requirement or decision, treat it as an unresolved open question.

### 8.3. Splitting Tests When Objectives Are Mixed

An old test might verify multiple rules. When a change impacts only part of it, splitting the test can help:

- Failures pinpoint the exact violated rule.
- Fixtures become simpler.
- Tests can run at a lower test level.
- Traceability becomes more accurate.

However, do not split solely to inflate test counts. Each new test must have its own objective and oracle.

## 9. When to Keep Tests?

Choose Keep when a test still protects a valid behavior or invariant and the change does not eliminate that objective.

Examples:

- Internal refactoring where the API contract is unchanged.
- Adding an optional field where authorization behavior remains unchanged.
- Optimizing a query where filtering and pagination rules are unchanged.
- Changing the UI framework while pricing rules remain unchanged.
- Adding a notification type while order statuses retain old semantics.

### 9.1. Keeping Tests That Protect Invariants

Invariants may reside outside the directly modified code:

- Inability to access another tenant's data.
- Non-negative totals.
- Each operation ID creates only one transaction.
- An order has at most one active payment.
- Cancelled states cannot revert to confirmed if prohibited by contract.

These tests should continue running whenever a change could impact the invariant, even if the test file is not directly related.

### 9.2. Keeping Tests to Catch Unintended Impacts

Regression tests are valuable because they check behaviors the team might overlook during a change. Do not skip tests simply because developers believe a refactor did not alter behavior. Existing tests provide independent evidence for that claim.

## 10. When Can Tests Be Removed?

Choose Remove when a test no longer represents a supported requirement or risk, or when evidence shows another test protects the same behavior with equal or better quality.

Valid reasons may include:

- The feature was removed and is no longer supported.
- The old rule was completely superseded.
- The test is redundant and adds no new data, path, or oracle.
- The test depends on a removed implementation detail while the contract is protected at a more suitable level.
- A large test was split into smaller tests covering all old objectives.
- The test cannot run because the environment or product was sunset, and the risk is handled via other methods.

### 10.1. Do Not Confuse Duplicate Tests With Similar Tests

Two tests with similar names or inputs may still protect different conditions:

- One runs as a regular user, the other as an admin.
- One checks the current tenant, the other checks cross-tenant isolation.
- One verifies the response, the other verifies side effects.
- One checks pre-commit state, the other checks post-commit state.

Before removing, compare objectives, preconditions, execution paths, oracles, risks, and requirement mappings.

### 10.2. Replace Before Deleting

If an old test must be replaced by a new one:

1. Create the replacement test.
2. Verify the new test covers old objectives and preserved risks.
3. Run the new test in the appropriate environment.
4. Update traceability.
5. Only then remove the old test.

Leave no coverage gap during the transition.

### 10.3. Flaky Tests Are Not Automatically Useless

A flaky test may be protecting a real risk while suffering from unstable synchronization or fixtures. Before deleting:

- Identify the root cause of flakiness.
- Check if the test caught real defects previously.
- Separate the oracle from fragile setup if possible.
- Fix non-deterministic conditions or move the test to a more appropriate level.
- Document the risk if temporary disabling is required.

If quarantined, assign an owner and review deadline. Prolonged quarantine must not count as active coverage.

## 11. Change Categories and Tests Typically Reviewed

| Change Type | Tests to Consider |
|---|---|
| Add business rule | Add tests for rule, boundaries, negative paths, and state transitions |
| Bug fix | Add regression test; keep related tests; possibly fix fixtures |
| Internal refactor | Keep contract and behavior tests; select related component/integration tests |
| API contract | Modify contract tests; Add compatibility and consumer tests |
| Database schema/migration | Add migration, data integrity, and rollback/recovery tests |
| Permission change | Add/modify positive, negative, and cross-tenant tests |
| Async/message change | Add duplicate, ordering, retry, failure, and consumer tests |
| Configuration change | Add profile/configuration tests and verify deployment environments |
| Dependency/library upgrade | Keep behavior tests; Add compatibility, integration, and security checks per risk |
| Performance change | Add suitable workloads or benchmarks; Keep functional invariants |
| Feature removal | Modify workflow and contract tests; Remove tests protecting only the retired feature |

This list is a guide. Always inspect actual impacts and requirements rather than applying it mechanically.

## 12. Test Impact Analysis

Test Impact Analysis (TIA) is the process of selecting the subset of tests likely affected by a change. Its goal is to shorten feedback time while maintaining adequate protection.

Data sources may include:

- Mapping of tests to files, functions, or modules.
- Code coverage from previous runs.
- Dependency graphs.
- Requirement-to-test traceability.
- Runtime traces and service maps.
- Ownership and defect history.
- Risk classification.

### 12.1. Code Coverage-Based TIA

If test A previously executed module X and module X changes, test A may be selected.

Advantages:

- Can be collected automatically.
- Supports selecting tests by code region.
- Can shrink the test set for localized changes.

Limitations:

- Historical coverage may not represent new data.
- A test traversing code might not have strong enough assertions.
- Schema, config, or external dependency changes may not be fully reflected.
- Dynamic behaviors can be difficult to map.

### 12.2. Dependency-Based TIA

Select tests of the modified module and related consumers/dependencies. Useful for services, APIs, events, and database schemas.

Limitation: graphs may be incomplete or fail to capture runtime conditions. Combine with architectural review.

### 12.3. Requirement-Based TIA

Select tests linked to modified requirements or business rules. This clarifies why tests must run and makes business coverage reporting easier.

Limitation: traceability must be kept up to date. Outdated mappings can miss tests or produce false links.

### 12.4. Risk-Based TIA

Even when a test is not picked by code diffs or coverage, it may need to run if the change impacts a severe risk. For example, changing token validation may require running the entire related security regression suite.

### 12.5. Safe Selection

A filtered test selection must be evaluated for risk of omission. If unsure whether the dependency graph or coverage is complete, expand the selection or run a broader suite.

Do not optimize speed by dropping critical tests simply because tooling could not find a link.

## 13. Stratifying Tests After a Change

The selected test set should span multiple layers based on risk:

| Layer | Question After Change |
|---|---|
| Unit | Are new rules or calculations correct? |
| Component/service | Does the component handle inputs, states, and dependencies properly? |
| API/contract | Are schemas, statuses, auth, and semantics accurate? |
| Integration | Do database, queue, cache, and providers coordinate properly? |
| End-to-end | Do critical workflows still complete? |
| Non-functional | Are latency, throughput, resources, or reliability affected? |
| Exploratory/manual | Are there unexpected behaviors, UX issues, or unmodeled contexts? |

Not every layer needs to run for every change. However, for multi-component or high-risk changes, running only unit tests is usually insufficient.

## 14. Example: Changing the Free Shipping Threshold

Suppose orders from 300,000 VND previously received free shipping. A new requirement raises the threshold to 400,000 VND.

### 14.1. Behavior Description

Before:

- Item subtotal >= 300,000: shipping fee is 0.

After:

- Item subtotal >= 400,000: shipping fee is 0.
- Under 400,000: apply regional fee table.

Invariants to preserve:

- Payment total equals item total minus discounts plus taxes and fees.
- Shipping fee is never charged twice.
- Refunds use the exact stored price components per contract.
- API and checkout page display the same total.

### 14.2. Test Decisions

| Existing Test or Need | Action | Reason |
|---|---|---|
| Test 250,000 order has fee | Keep or re-verify expected | Still below new threshold |
| Test 300,000 order gets free shipping | Modify | Expected changes per new rule |
| Test 400,000 order | Add if missing | Verify exact new boundary |
| Test 400,001 order | Add if missing | Verify above boundary |
| Test regional fee | Keep | Regional rule remains active below threshold |
| Test checkout total | Keep and run | Protects total calculation invariant |
| Test refund | Keep and evaluate impact | Ensure stored values are used accurately |
| Old UI snapshot test | Modify if displayed copy/threshold changes | Intentional content update |
| Old rule test exclusively checking 300,000 | Remove after replacement | No longer represents requirement |

### 14.3. Boundary Test Set

| Test ID | Input | Expected |
|---|---:|---|
| SHIP-001 | 299,999 VND | Regional fee applied |
| SHIP-002 | 300,000 VND | Regional fee applied |
| SHIP-003 | 399,999 VND | Regional fee applied |
| SHIP-004 | 400,000 VND | Free shipping |
| SHIP-005 | 400,001 VND | Free shipping |

Detailed expectations must account for discounts, taxes, and the contract's definition of "item subtotal." Do not infer thresholds based on payment total if the requirement specifies subtotal.

## 15. Example: Changing an API Response

Suppose the order details API changes the `customerName` field from required to nullable because legacy orders may lack customer info.

### 15.1. Scope of Impact

- API schema.
- Backend serialization.
- Web client.
- Mobile client.
- CSV export.
- Notification consumer if using customer name.
- Reports or partner integrations.

### 15.2. Test Decisions

| Test | Action | Expected |
|---|---|---|
| Schema test requiring `customerName` always be string | Modify | Allow null per new contract |
| Test order with `customerName` | Keep | Old behavior remains valid |
| Test order without `customerName` | Add | Null response or fallback per contract |
| Test mobile displaying null | Add/modify | Does not crash and renders fallback cleanly |
| Test CSV export | Add if consumer affected | No error when field is null |
| Authorization test | Keep | Field change does not expose unauthorized orders |
| Unrelated event payload test | Keep if contract unchanged | Protects downstream behavior |

### 15.3. Do Not Over-Weaken the Contract

If only `customerName` is allowed to be null, do not turn the entire object optional or allow every field to be null. Schema tests must verify the exact scope of the change.

## 16. Example: Behavior-Preserving Refactoring

Suppose the team splits a large service into two modules while keeping the public contract unchanged.

Typical decisions:

- Keep API contract tests.
- Keep business rule and invariant tests.
- Run unit/component tests for the new modules.
- Run integration tests across the new module boundary.
- Run E2E smoke tests for core workflows.
- Add tests if refactoring introduces a new boundary or failure mode.
- Do not change expected results simply because the implementation was reorganized.
- Remove implementation-specific tests only after confirming they do not protect a unique contract.

Refactoring is an opportunity to review the test suite. However, if an internal test protects an important invariant not yet covered at a higher layer, do not delete it merely because class or method names changed.

## 17. Example: Fixing a Retry Bug Creating Duplicate Transactions

Suppose when a payment provider times out after processing a transaction, the client retries and the system creates a second debit.

### 17.1. Mandatory Regression Test

The test should:

- Create a payment request with an operation ID or idempotency key.
- Simulate the provider committing while the response is lost.
- Resend the same operation.
- Verify only one payment and one debit exist.
- Verify the response or lookup status reflects the committed result.

### 17.2. Related Tests to Keep or Add

| Test | Action | Reason |
|---|---|---|
| Normal payment success | Keep | Protects happy path |
| Provider declines before commit | Keep | Protects terminal failure |
| Timeout before provider receives request | Keep or modify | Distinguishes unprocessed state |
| Timeout after provider commit | Add | Reproduces the bug |
| Retry with same key and payload | Add | Verifies idempotency |
| Same key with different payload | Add if missing | Prevents improper key reuse |
| Two concurrent requests with same key | Add if missing | Checks race conditions |
| Refund after payment | Keep and run | Protects downstream workflow |

Do not merely add one generic mock provider timeout test. Simulate exact timeout points before vs. after commit because expected results differ.

## 18. Schema and Migration Changes

Database schema changes can impact existing data, running applications, and other consumers.

Questions to ask:

- Does the migration preserve data?
- Are there default values or backfills?
- Can it run while the old application is still active?
- Is it compatible with versions before and after deployment?
- Is rollback safe?
- Could new indexes or constraints fail due to duplicate data?
- Do query plans or storage usage change significantly?

### 18.1. Tests to Consider

- Migration on an empty database.
- Migration on a dataset with representative data.
- Null values and legacy records.
- Duplicate business keys before adding a unique constraint.
- Backfill and correctness of converted data.
- Old application reading new schema during rolling deployment.
- New application reading migrated data.
- Rollback or forward-fix per deployment strategy.
- Query performance after index or column changes.

### 18.2. Do Not Drop Legacy Data Tests Too Early

Migration tests must retain fixtures representing historical data. Testing a new schema solely on an empty database can miss backfill or constraint failures when real data exists.

## 19. Feature Flag and Configuration Changes

Feature flags introduce multiple configuration states:

- Flag off.
- Flag on for everyone.
- Flag on per tenant or user group.
- Percentage-based rollout.
- Flag changing during an active session.
- Flag failing to load or falling back to default.

When a flag changes, tests must determine:

- Which tests protect old behavior.
- Which tests verify new behavior.
- Which tests check flag state transitions.
- Which tests check fallback when config is missing or faulty.
- Which tests verify compatibility between two versions during rollout.

Once a feature is fully enabled and old code is deleted, tests dedicated to the old flag branch can be removed after confirming no deployment or tenant still depends on it.

## 20. Dependency or Library Changes

Upgrading a library can change semantics, performance, serialization, TLS, retries, or exception handling.

Select tests based on:

- Dependency APIs being used.
- Internal wrappers or adapters.
- Contracts with external systems.
- Configuration and initialization behavior.
- New failure modes.
- Security advisories or behavioral changes.

Example of upgrading an HTTP client:

- Keep the service's API contract tests.
- Add/modify timeout and cancellation tests.
- Test connection pooling and TLS if in scope.
- Test retries without duplicating side effects.
- Run integration tests against a mock server or sandbox.
- Run performance profiles if connection or serialization behavior changed.

There is no need to run all tests unrelated to the dependency if impact analysis justifies it, but preserve regressions for workflows using that client.

## 21. Maintaining Traceability During Changes

Traceability connects requirements, risks, components, and tests. During a change, this mapping helps locate tests to review and spot requirements lacking tests.

A traceability graph might look like:

~~~text
REQ-SHIP-THRESHOLD-02
       |
       v
BR-SHIP-FREE-DELIVERY
       |
       v
Pricing Service
       |
       +----> TC-SHIP-BOUNDARY-001
       +----> TC-SHIP-BOUNDARY-002
       +----> TC-CHECKOUT-TOTAL-004
       |
       v
Checkout API
       |
       +----> TC-API-ORDER-DETAIL-003
       +----> TC-E2E-CHECKOUT-001
~~~

### 21.1. Bidirectional Traceability

From a requirement, locate tests protecting it. From a test, locate the requirement or risk explaining why the test exists.

When a requirement is removed:

- Locate tests protecting only that requirement.
- Check whether those tests protect other invariants.
- Determine which tests to modify or remove.

When a test is removed:

- Check where the requirement remains protected.
- Verify replacement tests.
- Update coverage reports.

### 21.2. Avoid Overly Broad Mappings

Linking a test to an entire module helps with searching but is insufficient for deciding Add/Modify/Keep/Remove. Link tests to specific behaviors, rules, or risks whenever possible.

## 22. Managing the Regression Suite Over Time

A regression suite is a set of tests maintained to catch change-induced defects. It requires regular review because the product, architecture, and risks evolve.

Categories may include:

- Smoke: verifies minimal operational health.
- Critical path: key business workflows.
- Targeted regression: tests related to the change set.
- Full regression: broader scope run on a schedule or pre-release.
- Contract regression: API and event compatibility.
- Security regression: permissions, tenants, and sensitive data.
- Non-functional regression: performance, reliability, and resources.

### 22.1. Staged Execution

Example pipeline:

| Stage | Test Set | Goal |
|---|---|---|
| Commit/PR | Unit, static checks, and directly impacted tests | Fast feedback |
| Pre-merge | Component, API, and targeted integration | Verify related dependencies |
| Post-merge | Broader regression | Catch interactions outside direct scope |
| Nightly | Full regression, soak, or suitable workloads | Verify stability and long-term impact |
| Pre-release | Critical path, security, integration, and risk-based suite | Evidence for release decisions |

This is a reference structure. Organizations must tailor it to pipeline duration, risk levels, and environment capacity.

### 22.2. Do Not Arbitrarily Shrink Full Regression Into Targeted Regression

Tests chosen for a PR must be based on impact analysis. Picking too few can miss consumers; picking too many slows feedback and causes teams to ignore results.

Document the selection rationale and areas not executed so reviewers understand the boundaries of evidence.

## 23. Evaluating Test Selection Quality

A sound change-driven process should track:

- Percentage of changes with impact analysis.
- Percentage of requirements with linked tests.
- Number of tests added due to bug regressions.
- Percentage of tests modified due to requirement changes.
- Number of removed tests with replacement evidence.
- Execution time of targeted suites.
- Escaped defect rate due to missed impact analysis.
- Flaky rate.
- Maintenance cost.
- Percentage of tests lacking owners or requirement mappings.

Do not treat the number of added or removed tests as a standalone KPI. The objective is risk mitigation at reasonable cost.

### 23.1. Measuring Selection Quality

After each escaped defect, review:

- Was the change analyzed?
- Which tests ran?
- Which tests should have run?
- Which dependency or requirement mapping was missing?
- Which oracle was too weak?
- Should new tests be added or the impact analysis process fixed?

Not every production bug could have been prevented by a single test. Yet post-incident analysis improves test selection based on evidence.

## 24. Change Impact Record Template

The following template can be used in pull requests or change reviews:

~~~text
Change ID:
Requirement / Issue:
Change objective:
Behavior before:
Behavior after:

Directly changed components:
Indirect dependencies:
Data / schema / event impact:
Security / permission impact:
Operational / performance impact:

Risks:
  - Risk ID:
    Impact:
    Likelihood:
    Mitigation:

Test decisions:
  - Test ID:
    Action: ADD / MODIFY / KEEP / REMOVE
    Reason:
    Expected result:
    Evidence:

Tests selected for this change:
Tests not run and rationale:
Open questions:
Reviewer / owner:
~~~

This template helps reviewers understand test scope and selection rationale without inferring it from a list of changed files.

## 25. Per-Test Decision Template

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Requirement ID | Protected requirement or rule |
| Risk ID | Related risk |
| Component | Module or service |
| Change relation | Direct, indirect, or unaffected |
| Current behavior | What the test currently verifies |
| Decision | Add, Modify, Keep, or Remove |
| Rationale | Reason for the decision |
| Expected result | Outcome after the change |
| Test layer | Unit, API, integration, E2E, or manual |
| Evidence | Results, traces, reports, or replacement test |
| Owner | Responsible person |

## 26. Common Mistakes

- **Running only tests in modified files:** misses indirect consumers and dependencies.
- **Running the full suite for every change without analysis:** slows feedback and obscures high-risk areas.
- **Relying solely on code coverage:** misses contracts, schemas, configs, and business impacts.
- **Editing expected results just to turn tests green:** can legitimize regressions.
- **Not adding regression tests for bugs:** defects may resurface.
- **Deleting flaky tests immediately:** removes a layer of protection before understanding the root cause.
- **Keeping obsolete tests:** suite accumulates assertions no longer reflecting the product.
- **Deleting duplicate tests by name:** two tests may protect different invariants.
- **Failing to update traceability:** requirements and tests drift apart.
- **Not testing data migrations:** testing on empty databases creates a false sense of security.
- **Ignoring feature flags:** specific user groups or tenants may execute different behaviors.
- **Ignoring side effects:** main API succeeds while events or consumers fail.
- **Not recording skipped tests:** reviewers misunderstand evidence boundaries.
- **Counting tests instead of protected risks:** produces bloated suites with low value.

## 27. Change Review Checklist

| Category | Question |
|---|---|
| Requirement | Are before/after behaviors clear? |
| Scope | Which components, APIs, data, and workflows changed? |
| Dependency | Have indirect consumers and dependencies been reviewed? |
| Risk | Have consequences and failure likelihoods been assessed? |
| Add | Are there new behaviors or test gaps requiring new tests? |
| Modify | Which expected results, fixtures, or contracts changed intentionally? |
| Keep | Which invariants must continue to be protected? |
| Remove | Is there evidence that removed tests lost purpose or were replaced? |
| Oracle | Do tests verify the right behaviors and side effects? |
| Data | Have setup, migrations, and historical data been considered? |
| Security | Are permissions and tenant boundaries impacted? |
| Integration | Do APIs, events, queues, and providers require testing? |
| Non-functional | Could latency, throughput, or reliability change? |
| Selection | Is the chosen test set sufficiently safe? |
| Skipped tests | Do unrun tests have documented reasons and risks? |
| Traceability | Are requirements, risks, tests, and change IDs linked? |
| Ownership | Who reviews and maintains the tests after the change? |

## 28. Practical Workflow

When deciding which tests to add, modify, keep, or remove:

1. Read the change request and clarify the business objective.
2. Document before/after behaviors and invariants to preserve.
3. Identify directly changed components.
4. Build a dependency map for related APIs, events, data, and consumers.
5. Assess impact, likelihood, blast radius, and complexity.
6. Locate existing tests via requirements, code coverage, dependencies, and risk mapping.
7. Evaluate the oracle and scope of each located test.
8. Classify each test as Add, Modify, Keep, or Remove.
9. Add regressions for bugs and newly exposed uncovered branches/risks.
10. Update fixtures or expected results only when justified by requirement changes.
11. Keep tests protecting still-valid invariants.
12. Remove tests only with evidence that they lost purpose or were replaced.
13. Select targeted and broader suites based on risk level.
14. Document tests run, tests not run, and rationale.
15. Update traceability and ownership.
16. After release, use defects and telemetry to refine impact analysis.

Change-driven test design allows the test suite to evolve alongside the product. Add protects new behaviors and fixed bugs; Modify keeps tests aligned with new requirements; Keep protects enduring invariants; Remove eliminates obsolete checks once replacement evidence exists. When decisions rely on impact analysis, risk, and traceability, teams can pick the right tests for every change while sustaining a reliable regression suite.
