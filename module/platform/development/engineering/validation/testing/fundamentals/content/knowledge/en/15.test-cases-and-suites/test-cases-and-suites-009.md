# Grouping Cases by Objective, Scope, or Characteristics

> **Learning Objectives:** After this lesson, learners can (1) explain why test cases need to be organized into groups with clear purposes; (2) distinguish test case, test suite, test set, and test run; (3) choose grouping axes by test objective, functional scope, or case characteristics; (4) design hierarchical suite structures and standardized metadata/tags; (5) define execution order, dependencies, data, and execution conditions; (6) select appropriate test sets for changes, sprints, or releases based on risk; (7) evaluate suite coverage and avoid misleading metrics; and (8) maintain test suites to reduce duplication, flaky tests, and execution cost.

This lesson belongs to the **Test Cases and Suites** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, testing levels, and testing types to designing test cases, preparing data/environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on how to turn a collection of scattered test cases into groups that can be found, selected, executed, and maintained: **grouping by objective, scope, or characteristics so that every run yields the exact evidence needed for the decision at hand.**

## 1. Why Do We Need to Group Test Cases?

A product team may own hundreds or thousands of test cases. If all sit in one long list, the team struggles to answer practical questions:

- Before merging a small change, which tests need to run?
- Before a release, which critical journeys must be checked?
- Which tests specifically verify login functionality?
- Which tests involve personal data or payments?
- Which tests run automatically in CI, and which need special environments?
- Which tests are slow, unstable, or partner-dependent?
- If a test fails, who understands the impact scope and where else to inspect?

Grouping test cases organizes the answers. A good suite states **why the cases are grouped together, when to run them, what conditions are needed, and which decision the results inform**.

For example, an appointment booking system might have test cases for login, searching doctors, viewing time slots, booking appointments, payment, cancellation, and sending notifications. The team can create:
- a smoke suite to confirm core journeys still work after deploy;
- a booking suite to verify all rules of the booking feature;
- a security suite to verify authentication, authorization, and sensitive data;
- a pre-release regression suite to pick cases related to changes and risks;
- a performance suite to measure load and processing time.

One test case can appear in multiple logical groups. A case confirming a user cannot view another user's appointments belongs to the booking scope, belongs to the security group, and can be selected into the regression suite when authorization changes. There is no need to copy the test case content into three separate copies.

### 1.1. Benefits of Proper Grouping

1. **Select the right scope:** run what is needed based on objective and risk.
2. **Reduce feedback time:** smoke or sanity suites can run early before broader regression.
3. **Improve traceability:** link tests to requirements, features, risks, and changes.
4. **Clarify ownership:** each group has an owner, environment, data, and maintenance rules.
5. **Meaningful reporting:** know which areas are tested, untested, or blocked.
6. **Support automation:** select tests by tag, layer, duration, or environment conditions.
7. **Reduce duplication and gaps:** spot overlapping cases or untested risks.

More groups do not automatically mean better organization. If suites are created arbitrarily, poorly named, packed with unrelated cases, or unmaintained, they increase complexity rather than reducing it.

## 2. Distinguishing Test Case, Test Suite, Test Set, and Test Run

Terminology may vary across tools or organizations. Teams should agree on project usage.

| Concept | Meaning | Example |
|---|---|---|
| **Test case** | Describes one condition/behavior to check, including preconditions, data, steps, and expected result | Unauthorized user cannot view another person's appointments |
| **Test suite** | Named group with a clear purpose, holding test cases organized for management or execution | Appointment authorization test suite |
| **Test set** | A specific selection of test cases for a particular scope or goal; can be built from multiple suites | Test set selected for release 2.4 |
| **Test run** | A single execution of a test set/suite on a specific build, environment, and data, producing actual results | Regression run on build 2.4.0-rc3 in staging |

A test case is the unit describing behavior to verify. A suite is how cases are organized and reused. A test set is the selection applied to a task. A test run records what was actually executed under concrete conditions.

For example:
- Suite "Smoke – Web" is a long-lived maintained group.
- Before a deployment, the team selects certain cases from "Smoke – Web", "Payment", and "Authentication" into test set "Pre-deploy 2.4".
- When running the test set on a specific build in staging, outcomes are recorded as a test run.

### 2.1. Do Not Equate a Suite with a Single Run

A suite name does not prove the suite ran. A report must record:
- which suite/test set was selected;
- test case versions;
- tested build or commit;
- environment and data;
- run time;
- which cases passed, failed, were blocked, skipped, or not run;
- related defects and evidence.

If a suite was updated between two runs, you need to know which version produced which result. Otherwise, comparisons across builds can be misleading because the test sets differed.

## 3. Three Primary Grouping Axes: Objective, Scope, and Characteristics

Test cases can be grouped along three viewpoints. They complement one another and do not have to be three separate folder trees.

| Grouping Axis | Question to Answer |
|---|---|
| **Objective** | Run to confirm what, or support which decision? |
| **Scope** | Which feature, component, or journey is being checked? |
| **Characteristics** | What layer, type, risk, data, or execution method do the cases share? |

One test case can be classified across all three axes simultaneously. For example:
- Objective: regression.
- Scope: checkout.
- Characteristics: API integration, high risk, automated, medium duration.

Multi-dimensional grouping allows far more flexible test selection than placing each case in exactly one rigid folder.

## 4. Grouping by Test Objective

The objective axis answers: **what does the team want to prove after running these cases?**

### 4.1. Smoke Suite

A smoke suite quickly verifies essential paths to confirm a build or environment is stable enough for subsequent testing steps.

For example:
- Application starts and health endpoint responds.
- Test user can log in.
- Appointment list loads.
- A test appointment can be created in sandbox.
- Notification service can accept a test request.

A smoke suite should be small, fast, stable, and cover vital points. It does not prove complete functionality or all boundary cases.

### 4.2. Sanity Suite

A sanity suite focuses on quickly confirming that a change or newly fixed area works reasonably before investing in broad regression.

Example after fixing the appointment filter:
- filter by date;
- filter by doctor;
- clear filter;
- results are not falsely empty when data exists.

Smoke usually answers "is the build healthy enough to test further?", whereas sanity answers "does the specific change basically work as expected?". Naming conventions may vary across teams; define them in project guidelines.

### 4.3. Regression Suite

A regression suite holds cases chosen to detect existing behaviors disrupted by new changes.

It can be organized as:
- system-wide regression;
- per-feature regression;
- per-dependency regression;
- risk-based regression;
- minimal regression for every pull request;
- broad pre-release regression.

Do not assume every test case in the repository belongs to the regression suite. Prioritize behaviors likely to be impacted with significant consequences if broken.

### 4.4. Acceptance or Business Validation Suite

This group verifies acceptance criteria and business outcomes stakeholders care about.

For example:
- eligible customer books an appointment;
- appointment cannot be booked in a full slot;
- cancellation fee is calculated accurately per policy;
- payment status reflects provider outcome;
- user receives confirmation with accurate content.

Expected results must be confirmed from an authoritative test basis. Acceptance suites should not merely check HTTP statuses or internal details unrepresentative of business value.

### 4.5. Release Readiness Suite

A release readiness suite supports deciding whether sufficient evidence exists to release. It can combine cases from:
- smoke and critical flows;
- change-based regression;
- security and permissions;
- migration/data integrity;
- performance or reliability by risk;
- backup/restore and operational checks;
- acceptance/UAT.

This is not necessarily a distinct test type. It is a selection drawn from multiple suites and layers to support the release decision.

### 4.6. Exploratory Charters or Session Groups

Some exploratory testing activities are organized by objective or charter rather than fixed step-by-step test cases.

Example charters:
- explore behavior when a user switches timezones mid-booking;
- attempt to create duplicate appointments across multiple tabs;
- explore indeterminate states when the provider responds slowly.

Outcomes can generate new test cases, defects, or additional insights. Do not force every exploratory activity into a linear script if the goal is learning about the product.

## 5. Grouping by Functional Scope or Component

The scope axis answers: **which product area does the test case belong to?**

### 5.1. By Feature or Business Domain

Appointment booking system example:
- Authentication and account.
- Doctor directory.
- Availability/search.
- Booking.
- Payment.
- Cancellation/refund.
- Notification.
- Reporting.

This grouping helps feature owners locate and maintain related cases. It also supports impact analysis when a module changes.

### 5.2. By User Journey

A journey can cross multiple modules:
- log in;
- search doctor;
- pick time slot;
- confirm details;
- pay;
- receive notification.

Grouping by journey verifies cross-component interactions and end-to-end value. A "Book appointment end-to-end" suite can hold happy paths, negative paths, and special states.

Do not rely solely on E2E for every rule. Small logic rules can be verified faster and more stably at unit, component, or API layers.

### 5.3. By Technical Component or Integration Boundary

For example:
- API gateway;
- booking service;
- payment adapter;
- database repository;
- notification worker;
- message broker;
- external provider integration.

This grouping helps developers, testers, and operations isolate a component or contract. Avoid organizing suites around overly granular class/function names if that makes tests hard to maintain across architectural refactors.

### 5.4. By Data or Business Entity

Can group by:
- account and role;
- appointment;
- slot;
- coupon;
- payment/refund;
- tenant;
- profile type or state.

This grouping helps when data has distinct rules. For instance, cases related to the "pending" state can test state transitions, timeouts, retries, and reconciliation.

### 5.5. By Deployment Space or Configuration Scope

For multi-tenant, multi-region, or multi-platform systems, you can group by:
- tenant or data partition;
- region;
- browser/device;
- locale/timezone;
- client/server version;
- integration environment.

Do not create a separate suite for every combination if combinations can be expressed via parameters or tags. Pick meaningful combinations based on the compatibility matrix and risk.

## 6. Grouping by Test Case Characteristics

The characteristics axis answers: **what do cases share regarding method, layer, risk, data, or execution conditions?**

### 6.1. By Test Level

- Unit test.
- Component test.
- Integration test.
- System test.
- Acceptance test.

Grouping by level clarifies dependency scope and execution cost. Unit suites are typically fast and isolated; integration suites require multiple components; system/E2E suites usually require more production-like environments.

Which level a test belongs to depends on the target and boundary under test, not merely the tool used. An API test can be a component test if testing an isolated service, or an integration test if verifying communication across multiple components.

### 6.2. By Test Type or Quality Attribute

For example:
- Functional.
- Security.
- Performance.
- Reliability/recovery.
- Usability/accessibility.
- Compatibility.
- Localization.
- Data integrity.

A security suite may hold API, UI, and integration tests; a performance suite may focus on APIs or full journeys. Do not conflate "test level" with "test type": level describes the target scope, while type describes the objective/attribute evaluated.

### 6.3. By Risk and Priority

You can attach:
- critical/high/medium/low;
- risk area;
- business impact;
- likelihood;
- detectability;
- regulatory/security requirement;
- release blocker.

For example:
- prevent viewing another user's appointment: high;
- formatting of a rarely used secondary label: low;
- prevent duplicate payment transactions: critical.

Risk levels must rest on team and business owner assessments, not solely the test author's opinion. When risks shift, tags and suite selections need review.

### 6.4. By Execution Method

- Automated.
- Manual.
- Exploratory.
- API-driven.
- Browser/UI.
- Device-specific.
- Requires external sandbox.
- Requires human approval.

A manual case does not mean it is less important; usability or exploratory criteria require humans. An automated case does not mean results are always trustworthy; flakiness and test data must be managed.

### 6.5. By Cost and Execution Duration

Groups can be used:
- fast: a few seconds or under a minute;
- medium: a few minutes;
- slow: long duration or environment-dependent;
- expensive: requires infrastructure, large data, or external services.

Duration thresholds should be agreed upon by the team per actual pipeline constraints. Duration tags aid planning but should not serve as an excuse to drop high-risk tests from release readiness.

### 6.6. By Stability Status and Conditions

- Stable.
- Flaky/quarantined.
- Requires seeded data.
- Requires isolated environment.
- Requires external provider.
- Requires feature flag.
- Known limitation.

Do not let flaky status persist indefinitely. Quarantine tags must come with an owner, reason, review date, and risk assessment. If the test can catch critical bugs, provide an alternative check while quarantined.

## 7. Combining Multiple Axes with Metadata and Tags

If a test case can live in only one folder, the team may have to choose among several reasonable organizations. Metadata and tags allow one case to belong to multiple viewpoints without duplicating content.

### 7.1. Suggested Metadata for a Test Case

| Field | Purpose | Example |
|---|---|---|
| ID | Stable identifier | BOOK-AUTH-014 |
| Title | Concise behavior description | User cannot view another account's appointments |
| Objective | Verification goal | Verify ownership-based authorization |
| Feature/scope | Product area | Booking / Appointment detail |
| Test level | Level | API integration |
| Test type | Attribute | Functional, Security |
| Risk | Risk level | High |
| Priority | Priority rank | P1 |
| Automation | Execution method | Automated |
| Duration | Expected cost | Fast |
| Environment | Run condition | Test API environment |
| Data requirement | Needed data | Two accounts, one appointment owned by account B |
| Preconditions | Preconditions | Valid token A, appointment B exists |
| Dependencies | Dependencies | Identity service, booking API |
| Requirement links | Traceability | REQ-AUTH-08 |
| Owner | Maintainer person/team | Booking QA |
| Status | Test status | Active |
| Last reviewed | Latest review | Date/version per tool |

Not every project needs every field. Select enough metadata to find, filter, execute, explain, and maintain tests. Unused fields or fields with no owner updating them become overhead.

### 7.2. Tags Should Use a Controlled Vocabulary

Example tag set:
- purpose: smoke, sanity, regression, acceptance;
- scope: auth, booking, payment, notification;
- level: unit, component, integration, system, acceptance;
- type: functional, security, performance, accessibility;
- risk: critical, high, medium, low;
- execution: automated, manual, exploratory;
- duration: fast, medium, slow;
- environment: api-test, browser, sandbox;
- state: active, quarantine, deprecated.

Tag names must standardize spelling, singular/plural forms, and classification rules. Having two near-identical tags like `payment` and `payments` causes filters to miss cases.

### 7.3. Example of a Multi-Dimensional Case

~~~yaml
id: BOOK-AUTH-014
title: User cannot view another account's appointments
objective:
  - Verify appointment ownership access control
scope:
  - booking
  - appointment-detail
level:
  - integration
type:
  - functional
  - security
risk: high
priority: P1
execution: automated
duration: fast
environment:
  - api-test
data:
  - account-a
  - account-b
  - appointment-owned-by-b
requirements:
  - REQ-AUTH-08
owner: booking-qa
status: active
~~~

This is an illustrative metadata example. Actual structure depends on the team's test management tool or repository. Crucially, the exact same case can be queried into:
- the smoke suite if chosen as a quick check;
- the booking suite by scope;
- the security suite by attribute;
- the regression suite when authorization changes.

### 7.4. Tags Do Not Replace Test Case Descriptions

Tags help filter, yet do not explain enough about:
- why the test exists;
- specific data;
- expected result;
- how to gather evidence;
- why risk is high;
- what conditions require updating the test.

A test case must still be self-explanatory and traceable.

## 8. Designing Hierarchical Suite Structures

A suite structure can have tiers from broad objectives down to specific areas. It does not need to mirror the source code structure literally.

For example:

~~~text
Testing Catalog
├── Pre-merge
│   ├── Smoke
│   ├── Fast regression
│   └── Contract checks
├── Release readiness
│   ├── Critical user journeys
│   ├── High-risk regression
│   ├── Security checks
│   └── Data migration checks
├── Product scope
│   ├── Authentication
│   ├── Booking
│   ├── Payment
│   └── Notification
├── Quality characteristics
│   ├── Performance
│   ├── Reliability
│   ├── Accessibility
│   └── Compatibility
└── Exploratory charters
    ├── Timezone and calendar
    └── Concurrent booking
~~~

The structure above is a catalog view, not a mandate to create that exact folder tree. A tool can store each test case once and build virtual suites via tag queries.

### 8.1. Choose Structure Based on How the Team Uses It

Ask:
- Who searches for suites?
- Do they search by feature, objective, risk, or environment?
- Are suites run automatically or selected manually?
- Is team-based ownership needed?
- Do multiple projects or products share tests?
- Does the structure shift heavily when architecture changes?

If the team frequently picks tests by release goal, keep goal-based suites easily accessible. If feature owners need to manage their own tests, add feature views. Avoid creating too many levels that force users to memorize deep paths.

### 8.2. Static Suites vs. Dynamic Suites

- **Static suite:** fixed, saved list of selected test cases. Suits tightly controlled sets requiring review or audit compliance.
- **Dynamic suite:** set generated from queries/filters, e.g., all cases tagged `risk=high` and `status=active`. Suits large catalogs with multi-dimensional classification.

Dynamic suites require query governance. If tags change, the count of cases in the suite can change without managers noticing. For release gates, save a snapshot of the actual selected test list.

### 8.3. Avoid Overly Deep or Overly Broad Structures

- Suite too broad: unclear objective, hard to isolate failures.
- Suite too small: too many fragmented groups, hard to manage.
- Tree too deep: hard to navigate and overly coupled to folder hierarchy.
- Source-code-mirrored tree: architectural refactors force suite reshuffling even when business goals stay unchanged.
- Duplicate suites: the same case copied into multiple places, with expected results diverging over time.

Pick just enough tiers and let metadata handle cross-cutting dimensions.

## 9. Defining Execution Order and Dependencies

A test suite can run under various strategies. Ordering should reflect objectives and real dependencies, not accidental habit.

### 9.1. Prioritization Principles

A reference sequence:
1. Configuration, build, and environment checks.
2. Fast smoke tests.
3. Fast tests for changed areas.
4. Contract/component/integration tests.
5. Risk-based regression and critical journeys.
6. Slow tests or tests needing special resources.
7. Intentional exploratory, usability, or manual checks.

This order is not rigid. For example, a migration may require backup/restore checks before running tests that alter data; a security test may have to run early per policy.

### 9.2. Independent Tests vs. Dependent Tests

Prioritize designing independent tests:
- create their own needed data;
- do not rely on a prior test to create state;
- clean up or isolate data;
- can run standalone;
- can run in parallel if resources permit.

If test B only runs after test A because A creates an account, A's failure blocks B and obscures results. It is better for B to prepare its own account or use a well-managed fixture.

Some end-to-end workflows intentionally verify a sequence of actions. In that case, dependency is part of the scenario; document it clearly in the test case and prevent other independent tests from relying on the workflow's state.

### 9.3. Managing Dependency Graphs

Relationships can be diagrammed:

~~~mermaid
flowchart TD
  A["Environment ready"] --> B["Authentication smoke"]
  B --> C["Booking API smoke"]
  C --> D["Booking integration"]
  D --> E["Payment journey"]
  D --> F["Cancellation journey"]
  E --> G["Release readiness decision"]
  F --> G
~~~

If a test depends on an environment or external service, record:
- dependency;
- how to verify readiness;
- timeout;
- how to distinguish environment errors from product defects;
- how to handle when blocked.

Do not use execution order to hide data dependencies. Make dependencies explicit or redesign so tests are more independent.

### 9.4. Parallel Execution

Parallel execution shortens runtimes yet can cause:
- data contention;
- locks;
- rate limits;
- resource contention;
- account collisions;
- test cleanup deleting another test's data.

Before parallelizing:
- verify test isolation;
- create dedicated namespaces/datasets;
- cap concurrency;
- avoid sharing mutable accounts or records;
- identify dependencies that cannot parallelize;
- monitor flakiness and environment load.

## 10. Selecting Test Sets for Each Situation

Suites are reusable catalogs. A test set is a specific selection for an objective or change.

### 10.1. For a Small Pull Request

Can select:
- lint/type/build;
- relevant unit/component tests;
- module contract tests;
- quick smoke if changes impact startup or routing;
- file/module and dependency regression;
- security scans per policy.

Do not rely solely on changed filenames. A config or shared library change can have impact far beyond the edited code location.

### 10.2. When Fixing a Defect

Select:
- confirmation test reproducing the old defect;
- regression for related logic branches and journeys;
- negative/boundary tests near failure conditions;
- integration tests if the defect sits at a boundary;
- data/side-effect tests if state changed.

### 10.3. When Upgrading a Dependency or Environment

Select:
- startup/smoke;
- compatibility and contracts;
- tests of modules using the dependency;
- regression per impact map;
- performance/reliability/security when changes can affect those attributes;
- migration and rollback tests if data or schema changes.

### 10.4. Before Release

Select test sets based on:
- release goals;
- integrated changes;
- critical risks;
- mandatory requirements;
- blocked/not-run tests;
- environment and data;
- remaining capacity and time.

If scope must be cut due to time, authorized decision-makers must know exactly which risks lack evidence and accept them transparently.

### 10.5. Test Selection Matrix Example

| Situation | Priority Groups | Supplementary Groups |
|---|---|---|
| UI label change | UI smoke, related accessibility/content checks | Cross-browser if affected area |
| Access permission change | Authorization, negative security, role-based regression | Audit/logging, tenant isolation |
| Fee calculation fix | Confirmation, boundary, calculation regression | Payment integration, data integrity |
| Database driver upgrade | Smoke, CRUD, transactions, targeted regression | Performance, soak, backup/restore |
| Queue worker change | Contract/message, retry, duplicate handling | Load, backlog recovery, long-running |
| Major release | Release readiness, critical journeys, high-risk regression | Security, performance, migration, UAT |

This is an initial selection guide. Teams must adapt based on impact analysis and actual architecture.

## 11. Evaluating Suite Coverage

"Coverage" has many meanings. State explicitly what coverage is being measured.

### 11.1. Requirement Coverage

Percentage of requirements or acceptance criteria with at least one linked test. However, one requirement may need multiple tests for positive, negative, boundary, and role cases.

### 11.2. Feature/Scope Coverage

Whether critical features, modules, or journeys have tests and have been executed. Distinguish:
- has tests;
- executed;
- executed and passed;
- executed but blocked;
- no tests yet.

### 11.3. Risk Coverage

Degree to which risks are verified with appropriate evidence. Each risk can link to:
- test cases;
- suites;
- priority;
- latest result;
- evidence;
- residual risk.

One risk may need multiple test layers; one test can support multiple risks. Do not equate test case count with number of risks covered.

### 11.4. Test Execution Coverage

Cases in a test set can be reported by status:
- pass;
- fail;
- blocked;
- skipped;
- not run.

For example, out of 100 selected cases, 85 pass, 5 fail, 5 are blocked, and 5 are not run. Do not say "85% coverage" without explaining it is the pass rate of the test set, not requirement or risk coverage.

### 11.5. Coverage Does Not Prove Oracle Quality

A requirement may link to a test with a wrong expected result. A test may pass with weak assertions. Therefore, review:
- test basis;
- expected results;
- data and preconditions;
- assertion scope;
- evidence quality;
- untested risks.

## 12. Avoiding Duplication and Managing Shared Test Cases

One case can be placed into multiple suites. There are two implementation options:
- the same test case ID is referenced from multiple suites;
- copying the test case into multiple versions.

Typically, referencing the same ID prevents diverging expected results and lowers maintenance cost. Split into separate cases only when objectives, data, preconditions, or expected results genuinely differ.

### 12.1. Signs of Duplication

- Different titles yet identical steps and expected results.
- Same rule tested in multiple tests without distinct objectives.
- A case copied to put into another suite.
- Copies edited out of sync.
- Multiple tests differing only in data without parameterization.

### 12.2. When to Split Test Cases?

Split when:
- there is an independent objective;
- expected results differ;
- preconditions or permissions differ;
- separate risk-based reporting is needed;
- failures can occur independently and need separate diagnosis.

A single parameterized test case can be kept when logic and step structure are identical and only inputs vary along a clear data table.

### 12.3. Data-Driven Tests

Example testing age threshold:

| Age Input | Expected |
|---:|---|
| 17 | Reject |
| 18 | Accept |
| 19 | Accept |

Can be implemented as one parameterized test case with three datasets if the objective and behavior match. However, if each age triggers a different workflow or needs separate evidence, splitting cases is easier to manage.

### 12.4. Removing Obsolete Tests

A test may no longer be suitable if it:
- points to a removed requirement;
- tests a changed UI;
- depends on an old endpoint;
- has an outdated expected result;
- has not run across multiple releases;
- was superseded by a better test.

Before deleting, verify no traceability or retention policy requires keeping it. You can mark it deprecated, record the reason, approver, and retirement date before removing it from the active catalog.

## 13. Managing Flaky Tests and Low-Reliability Suites

A suite packed with flaky tests makes results hard to use. Users lose trust in the pipeline and may ignore real failures.

### 13.1. Distinguishing Flaky Tests from Product Defects

An unstable pass/fail test may stem from:
- race conditions in the product;
- shared test data;
- improper timing/waits;
- unstable dependencies or sandboxes;
- execution order;
- incomplete cleanup;
- insufficient environment resources.

Do not assume every flaky test is a test bug. Preserve logs, traces, seeds, builds, and environment details to investigate.

### 13.2. Tagging and Quarantine

If temporary quarantine is needed:
- apply a clear tag or status;
- record reason and evidence;
- assign an owner;
- set a review deadline;
- assess lost risk coverage;
- provide alternative tests or manual checks if needed;
- keep the test out of mandatory gate suites if it produces unreliable signals without a handling policy.

Quarantine is not a way to close an issue. It is a time-bounded management state with explicit risk.

### 13.3. Tracking Reliability

You can track:
- flaky rate per test;
- retry counts;
- triage time;
- quarantine duration;
- false alarm rate;
- which suites are frequently blocked by environments.

Do not look only at pass rate. A suite with 99% pass rate achieved via frequent retries can be less trustworthy than a 97% pass suite with reproducible, cleanly diagnosable failures.

## 14. Naming and Documenting Suites

Suite names should be short, clear in objective, and independent of the creator's name.

Good examples:
- Pre-merge / Fast Regression
- Release / Critical Booking Journeys
- Security / Authorization
- Payment / Provider Integration
- Performance / Search Load
- Maintenance / Database Driver Upgrade

Confusing examples:
- New tests
- Final suite 2
- Team A's tests
- Friday run
- All tests latest

### 14.1. Minimum Suite Documentation

A suite should include:
- name and objective;
- in/out scope;
- test selection criteria;
- tags/filters or test ID list;
- owner;
- environment and data;
- dependencies;
- execution method;
- estimated duration;
- pass/exit criteria;
- latest review date/version.

### 14.2. Versioning and Suite Changes

When adding, removing, or changing tests:
- record the reason;
- update traceability;
- review impact on gates;
- notify relevant owners;
- save snapshots for major releases;
- avoid editing a suite mid-run without recording versions.

If a dynamic suite changes automatically by tags, record the actual set of IDs in each run so results remain reproducible.

## 15. End-to-End Example: Organizing Tests for an Appointment Booking System

### 15.1. Test Case Catalog

Suppose the system has these cases:
- TC-001: log in with valid account;
- TC-002: reject wrong password;
- TC-003: search doctors by specialty;
- TC-004: do not display full time slots;
- TC-005: book an available time slot;
- TC-006: two customers cannot book the same slot;
- TC-007: payment succeeds;
- TC-008: provider timeout does not create duplicate transactions;
- TC-009: cancel appointment per policy;
- TC-010: user cannot view another account's appointments;
- TC-011: confirmation notification sent accurately;
- TC-012: search withstands target load.

### 15.2. Grouping by Objective

| Suite | Illustrative Cases | Objective |
|---|---|---|
| Smoke | TC-001, TC-003, TC-005, TC-007 | Confirm core journeys operate |
| Sanity – Booking fix | TC-004, TC-005, TC-006 | Check slot-related changes |
| Regression – Booking | TC-003, TC-004, TC-005, TC-006, TC-009 | Detect side effects in booking |
| Release readiness | TC-001 through TC-011 by risk and scope | Pre-release evidence |
| Performance | TC-012 and matching workload | Evaluate search under load |

### 15.3. Grouping by Scope

| Scope Suite | Cases |
|---|---|
| Authentication | TC-001, TC-002, TC-010 |
| Availability/Search | TC-003, TC-004, TC-012 |
| Booking | TC-004, TC-005, TC-006, TC-009 |
| Payment | TC-007, TC-008 |
| Notification | TC-011 |
| Authorization | TC-010 |

### 15.4. Grouping by Characteristics

| Characteristic | Illustrative Cases |
|---|---|
| Functional | TC-001, TC-003, TC-005, TC-007, TC-009, TC-011 |
| Security | TC-002, TC-010 |
| Concurrency/data integrity | TC-006, TC-008 |
| Integration | TC-007, TC-008, TC-011 |
| Performance | TC-012 |
| High risk | TC-006, TC-008, TC-010 |
| Automated fast | TC-001, TC-002, TC-003, TC-004, TC-005, TC-010 |
| Requires provider sandbox | TC-007, TC-008 |

A case like TC-010 can belong simultaneously to Authentication, Authorization, Security, and Release readiness. The catalog stores only one test case with a stable ID; suites reference that same ID.

### 15.5. Selecting a Test Set When Fixing Slot-Hold Logic

If slot-checking logic changes:
- run confirmation test for TC-006;
- run sanity suite TC-004, TC-005, TC-006;
- run Booking regression including TC-003, TC-004, TC-005, TC-006, TC-009;
- consider TC-010 if authorization or appointment data changed;
- run performance if queries/locking changed;
- record blocked tests if sandbox or concurrency environment is unavailable.

This selection links the change to objective, scope, and risk, rather than running everything or running only the fixed test.

## 16. Process for Creating and Maintaining Test Suites

A reference workflow:

1. **Define objective:** which decision does the suite support?
2. **Define scope:** which features, journeys, components, or dependencies?
3. **Select characteristics:** level, type, risk, automation, duration, environment.
4. **Select test cases:** reference existing IDs; create new cases only when needed behaviors are uncovered.
5. **Verify independence:** data, order, cleanup, and dependencies.
6. **Define run criteria:** environment conditions, data, entry/exit, and statuses.
7. **Review:** owner and stakeholders confirm scope and objective.
8. **Trial run:** measure duration, stability, evidence, and diagnosability.
9. **Integrate into workflow:** CI, release checklists, or test management.
10. **Maintain:** update for requirements, defects, architecture, and risk shifts.

### 16.1. When Must a Suite Be Re-Reviewed?

- Features or APIs change.
- Requirements are revised or removed.
- Production defects reveal missing tests.
- Tests are persistently flaky or blocked.
- Suite is too slow for its objective.
- Tags or metadata are no longer accurate.
- A test is replaced by a better test.
- Release policy or risk profile changes.
- Owner or environment no longer exists.

### 16.2. Suite Evaluation Metrics

You can use:
- execution duration per suite;
- pass/fail/blocked/not-run rates;
- flaky rate;
- defects detected per area;
- risk coverage;
- requirement/feature traceability;
- time from failure to triage;
- duplicate or unused test rate;
- rate of tests with complete owner and metadata.

Do not use test case count as the sole goal. A small suite with strong test oracles and high risk coverage can be worth more than hundreds of redundant cases.

## 17. Common Mistakes When Grouping Test Cases

| Mistake | Consequence | Improvement |
|---|---|---|
| Putting all tests into one suite | Slow runs, unclear objective and scope | Split by objective and risk areas |
| Grouping solely by source code folders | Misses cross-module journeys and quality attributes | Combine scope with tags/metadata |
| Copying tests into multiple suites | Copies easily diverge in expected results | Reference the same test ID |
| Creating too many arbitrary tags | Hard to filter, synonymous tags, missed cases | Govern tag vocabulary |
| Suite with no owner | Nobody fixes outdated tests | Assign owner and review schedule |
| Dynamic suite without snapshots | Unknown which tests actually ran | Save ID list per test run |
| Implicit order-dependent tests | Standalone or parallel runs fail easily | Isolate data and declare dependencies |
| Using only pass rate | Hides blocked, flaky, and untested risks | Report statuses and risk coverage separately |
| Indefinite quarantine | Loses evidence while team forgets risk | Owner, resolution deadline, and alternative checks |
| Calling every suite regression | Objective and scope unclear | Define concrete purpose |
| Not removing obsolete tests | Noisy results, rising costs | Review, deprecate, and archive under control |

## 18. Practice Exercise: Organizing Suites for a Payment Change

### Context

An e-commerce application has these test cases:
- PAY-001: payment with valid card;
- PAY-002: reject expired card;
- PAY-003: provider timeout;
- PAY-004: retry with same idempotency key creates no duplicate transaction;
- PAY-005: full refund;
- PAY-006: refund exceeding paid amount rejected;
- ORD-001: order transitions to Paid upon valid confirmation;
- ORD-002: duplicate callback creates no duplicate side effects;
- AUTH-001: user cannot view another person's transactions;
- OPS-001: reconciliation worker recovers after provider comes back up;
- PERF-001: checkout sustains target load.

A release changes the HTTP client and retry policy. The team has only 30 minutes for quick pre-merge checks and a longer window before release.

### 18.1. Tasks

1. Create suites by objective.
2. Group cases by business scope.
3. Attach characteristics: test level/type, risk, automation, dependencies, and duration.
4. Choose a test set for the 30-minute pre-merge window.
5. Choose a test set for release readiness.
6. Identify which tests need provider sandbox or long-running environments.
7. Determine which tests need to run independently or sequentially.
8. Propose how to report if PAY-003 is blocked.

### 18.2. Suggested Organization

**By objective:**
- Pre-merge fast: PAY-001, PAY-002, PAY-004, ORD-001, AUTH-001 if environment permits.
- Payment retry sanity: PAY-003, PAY-004, ORD-002.
- Regression payment/order: PAY-001 through PAY-006, ORD-001, ORD-002.
- Release readiness: payment/order/auth/ops plus PERF-001 by risk and time.
- Recovery/operations: OPS-001.

**By scope:**
- Payment: PAY-001 through PAY-006.
- Order state: ORD-001, ORD-002.
- Authorization: AUTH-001.
- Operations/reconciliation: OPS-001.
- Performance: PERF-001.

**By characteristics:**
- Functional: PAY-001, PAY-002, PAY-005, PAY-006, ORD-001.
- Reliability/integration: PAY-003, PAY-004, ORD-002, OPS-001.
- Security: AUTH-001.
- Performance: PERF-001.
- High risk: PAY-003, PAY-004, PAY-006, ORD-002.
- External sandbox: PAY-001 through PAY-006, depending on test setup.
- Long-running: OPS-001 if a long recovery window is needed.

**30-minute test set:** select smoke and fast cases directly tied to HTTP client/retry while ensuring the environment can provide reliable signals. Do not assume long sandbox tests can finish within this window.

**Release readiness:** add payment/order regression, authorization, recovery, and performance per criteria. Save snapshot of test IDs, build, environment, data, and statuses.

**PAY-003 blocked:** record BLOCKED, reason (sandbox unavailable), scope lacking evidence, owner, and retest timing. Do not mark pass or skip without stating the risk.

### Self-Check Questions

1. How do a test case and a test suite differ?
2. Where do a test set and a test run differ?
3. What questions do the three grouping axes—objective, scope, and characteristics—answer?
4. Why can one test case belong to multiple suites?
5. How does a smoke suite differ from a sanity suite?
6. Why can a release readiness suite combine multiple test types?
7. Distinguish test level from test type.
8. How do metadata and tags assist in selecting test sets?
9. Why should independent tests be prioritized and dependencies stated explicitly?
10. When should static suites vs. dynamic suites be used?
11. How does requirement coverage differ from test execution pass rate?
12. Why do quarantined tests need an owner and review deadline?
13. When should test cases be split instead of parameterized?
14. If a dynamic suite changes by tags, what must be stored to reproduce a test run?

**Answer guidance:** (1) Test case describes behavior to verify; suite groups cases by objective. (2) Test set is a selection; test run is an execution under concrete conditions. (3) Objective states why run, scope states which area, characteristics state shared layer/type/risk/execution method. (4) Because one case can serve multiple decisions; referencing the same ID avoids duplicates. (5) Smoke checks basic build health; sanity checks a specific change. (6) Release requires evidence across multiple areas and quality attributes. (7) Level describes target scope, type describes objective/attribute. (8) Filter cases by change conditions and risk. (9) Reduces shared-state failures and supports standalone/parallel runs. (10) Static suites for fixed lists/audits; dynamic for metadata filtering. (11) Requirement coverage states requirements have linked tests; pass rate states results of the executed set. (12) To track lost risk and plan reliability restoration. (13) When objectives, expected results, or preconditions differ significantly. (14) Save snapshot of test IDs, versions, build, environment, and data.

## 19. Test Suite Design and Maintenance Checklist

**Objectives and Structure**
- [ ] Does every suite have a clear objective and audience?
- [ ] Is in/out scope described?
- [ ] Are objective, scope, and characteristics distinguished?
- [ ] Is the suite structure balanced, neither too deep nor too broad?
- [ ] Are test cases referenced by stable IDs?

**Metadata and Execution**
- [ ] Do tests have tags/metadata following a unified vocabulary?
- [ ] Are level, type, risk, and execution method distinguished?
- [ ] Are environment, data, and dependencies recorded?
- [ ] Are tests independent or are dependencies explicitly declared?
- [ ] Does parallel execution avoid data collisions?
- [ ] Does the suite have selection criteria, ordering, and exit criteria?

**Coverage and Maintenance**
- [ ] Are requirement, feature, and risk coverage measured separately?
- [ ] Are pass, fail, blocked, skipped, and not-run reported separately?
- [ ] Are duplicate and obsolete tests reviewed?
- [ ] Do flaky/quarantined tests have an owner, reason, and review deadline?
- [ ] Do dynamic suites capture test ID snapshots for critical runs?
- [ ] Are owner, version, and review dates recorded?
- [ ] Are suite changes assessed for impact on release gates?

---

**Key Takeaway:** Effective test case grouping starts with asking **why are we running, which area are we testing, and what characteristics do the cases share**. Objective, scope, and characteristics are complementary classification dimensions; one test case can be reused across multiple suites via IDs and metadata instead of copying. Suites need clear owners, conditions, data, dependencies, execution criteria, and reporting methods. When picking a test set for a change or release, base it on impact and risk, report unexecuted portions transparently, and maintain suites by removing duplicates, addressing flaky tests, and updating traceability.
