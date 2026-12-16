# Identifying Tests Without Clear Need or Risk Links

A test suite can hold thousands of test cases with a high pass rate and still miss critical concerns. Some tests no longer tie to any requirement; some assert only implementation details; some linger after features changed; meanwhile major risks such as duplicate payments, broken authorization, or data loss remain unprotected.

This issue cannot be solved solely by counting tests or measuring code coverage. You need to know which need, rule, contract, or risk each test exists to protect—and conversely, what test evidence backs each important need or risk.

**Unlinked tests** are tests whose purpose cannot be explained by any relevant requirement, business rule, quality criterion, technical contract, or risk. Tests can also lose links over time when requirements change, get deleted, or get superseded, or when tests are copied without updating traceability.

Within **VALIDATION_TESTING_TEST_DESIGN**, the goal is turning requirements and business rules into test cases with clear inputs, expectations, and traceability. This article explains how to identify orphan, duplicate, or implementation-only tests; reconcile tests against requirements and risks; uncover test gaps; and make evidence-based disposition decisions.

## 1. Why link tests to needs and risks?

Tests exist to provide evidence about something requiring protection. Without knowing what that is, the team struggles to assess:
- Whether the test still fits the current product.
- Whether the test verifies the right rule or condition.
- Whether another test already protects the same objective.
- Which significant risks remain untested.
- Which tests require review when a requirement changes.
- Which users or operations a failing test impacts.

Meaningful links answer both directions:

1. **From test to need/risk:** why must this test exist and what evidence does it provide?
2. **From need/risk to test:** which tests protect this, at what level, and what was the latest result?

~~~text
Requirement / business rule / NFR
                 |
                 v
          Risk and impact
                 |
                 v
       Test condition / test case
                 |
                 v
         Automated or manual test
                 |
                 v
       Execution result and evidence
                 |
                 +------> Risk decision / release decision
~~~

Not every test must tie directly to a user story. A test may protect a security requirement, operational need, architectural invariant, API contract, or technical risk. What matters is identifying the source of purpose and explaining the connection.

## 2. Distinguishing unlinked tests from weakly linked tests

Three situations are commonly confused:

- **Unlinked:** no matching requirement, rule, NFR, contract, or risk can be found.
- **Weakly linked:** the test points to an epic or overly broad document without specifying which condition or criterion is protected.
- **Stale link:** the requirement used to be valid but was superseded, cancelled, or changed while the test remained un-updated.

Examples:

| Test | Current link | Issue |
|---|---|---|
| `test_checkout` | None | Unclear which behavior is verified |
| `test_order_api_returns_200` | Story "Improve orders" | Link too broad; states neither contract nor rule |
| `test_discount_for_member` | Old version of discount requirement | Threshold changed yet test uses old data |
| `test_database_index_exists` | No business story | May still be valuable if linked to a performance NFR or architecture decision |
| `test_payment_is_not_duplicated` | Idempotency requirement and double-charge risk | Link has clear objective and consequence |

Lacking a link in a requirement management tool does not prove a test lacks value. Investigate its actual source of purpose before deleting or ignoring it.

## 3. Signs of an unlinked test

### 3.1. Cannot explain what the test protects

Generic names, empty descriptions, or purposeless assertions are the first warning sign.

Examples:
- `test_01`
- `test_success`
- `test_api`
- `should_work`
- `test_repository_method`

These names omit actor, condition, behavior, or expected outcome. However, simply renaming the test does not create traceability without identifying the underlying requirement or risk.

### 3.2. Test checks only internal details

A test might assert:
- A private method was invoked.
- An internal variable holds a specific value.
- A generated SQL string matches verbatim.
- A specific class was instantiated.
- An internal call sequence not published in any contract.

Such assertions can be valid when testing an adapter or internal protocol with an explicit contract. Without a corresponding technical objective, however, the test may lock down implementation details without protecting any real need.

A helpful review question:

> If the implementation is refactored while preserving external behavior and contracts, should this test still pass?

If the answer is yes yet the test fails due to renamed methods or class structures, reconsider its assertion level and objective.

### 3.3. Test persists after requirement changes

Signs:
- Story or requirement was closed, cancelled, or superseded.
- Business threshold in the test differs from current documentation.
- Test still checks removed fields.
- Test uses obsolete states.
- Test models a legacy workflow no longer supported.
- Test links to a `deprecated` requirement.

Do not delete a test immediately just because an old requirement is closed. The requirement may have been delivered and still need regression protection. Distinguish delivered requirements from cancelled or superseded ones.

### 3.4. Duplicate or unclearly scoped tests

Two differently named tests with identical inputs, actions, oracles, and risks may verify the exact same thing. Conversely, two similar-looking tests might guard different boundaries.

Compare:
- Requirement and rule.
- Preconditions and data.
- Boundary or state transition.
- Oracle and side effects.
- Test level.
- Failure mode detected.

Do not conclude duplication based solely on test names or shared endpoints.

### 3.5. Passing test unable to catch related defects

A test may hold a requirement link while having weak assertions. For example, a requirement states order total must accurately compute discount, tax, and shipping, while the test asserts only HTTP status 200. The link exists, yet the test provides no evidence for that rule.

This is a **cosmetic link**: the test carries metadata without genuinely verifying the linked content.

## 4. Classifying tests with missing links

Classification helps choose the right investigation and disposition action.

| Category | Characteristics | Action to consider |
|---|---|---|
| Orphan test | Lacks requirement or risk origin | Find author, history, and purpose |
| Stale test | Link points to modified or superseded requirement | Update mapping or retire |
| Weakly linked test | Link too broad or fails to pinpoint criterion | Add concrete rule/acceptance criterion |
| Implementation-only test | Checks internals without clear contract or risk | Define technical goal or redesign |
| Duplicate test | Duplicates objective, data, and oracle of another test | Compare evidence then merge if safe |
| Mis-scoped test | At wrong level or overly broad scope | Split test by objective and boundary |
| False-confidence test | Linked yet assertions lack strength | Strengthen oracle and data |
| Uncovered requirement | Requirement lacks adequate tests | Design tests or record risk acceptance decision |
| Uncovered risk | Risk lacks verification evidence or controls | Add tests, monitoring, or appropriate mitigation |

One test can fall into multiple categories—for example, an old test that is both stale and implementation-only. Recording distinct issues avoids overly simplistic fixes.

## 5. Linking requirements, test conditions, and risks

A test needs a traceability path specific enough for reviewers to understand the relationship.

### 5.1. From requirement to test

Decompose requirements into testable conditions:
- Which actor or system initiates.
- Initial state.
- Inputs and reference data.
- Conditions or guards.
- Action.
- Expected response or state.
- Invariants and side effects.
- Exceptions and limits.

Example requirement:

> Active members receive a 10% discount when pre-discount subtotal is 500,000 VND or more.

Can decompose into:
- BR-PRICE-01: membership must be `ACTIVE`.
- BR-PRICE-02: subtotal must be `>= 500,000` VND.
- BR-PRICE-03: discount rate equals 10%.
- BR-PRICE-04: ineligible customers receive no member discount.

From these rules, create tests for active member below threshold, at threshold, above threshold, guest, and expired member. Each test needs assertions verifying discount amount or final total per rounding rules.

### 5.2. From risk to test

Risk describes an unwanted event, its cause, and its consequence. Tests must define which failure mode detects or prevents that risk.

Example:
- Risk: payment request retried after timeout when provider already processed transaction.
- Consequence: customer charged twice.
- Control: idempotency key and outcome lookup capability.
- Test: provider succeeds yet response is lost; retry with same key; verify only one transaction exists.

Not every risk is resolved by testing. Some risks require preventive controls, monitoring, backups, operational procedures, or deliberate risk acceptance. Traceability should then point to those mitigations and matching evidence.

## 6. Building a bidirectional traceability matrix

A traceability matrix exposes purposeless tests and unprotected requirements/risks. Start with these columns:

| Field | Description |
|---|---|
| Requirement ID | ID of requirement, rule, NFR, or contract |
| Risk ID | Related risk ID |
| Test Case ID | Test case identifier |
| Automated Test ID | Test name or framework identifier |
| Test level | Unit, component, API, integration, UI, E2E, etc. |
| Test objective | What the test must prove |
| Oracle | Response, state, invariant, metric, or side effect |
| Priority | Priority level by risk |
| Status | Active, deprecated, blocked, manual, automated, etc. |
| Evidence | Run, report, log, trace, or artifact |

Example:

| Requirement / Risk | Test ID | Objective | Oracle |
|---|---|---|---|
| BR-PRICE-02 | DISC-01 | Active member below threshold receives no discount | Discount = 0 |
| BR-PRICE-02 | DISC-02 | Active member at threshold receives discount | Discount = 10% |
| BR-PRICE-04 | DISC-04 | Guest receives no member discount | Discount = 0 |
| RISK-PAY-01 | PAY-07 | Retry after response loss does not double charge | Single provider transaction |
| RISK-ORDER-03 | ORD-12 | Event not lost after DB commit when broker fails | Outbox replayed |
| NFR-API-01 | PERF-02 | API meets latency under specified load | p95/p99 and error rate |

The matrix must support traversal in both directions:
- Requirements lacking any linked test.
- Tests lacking any linked requirement or risk.
- High risks linked only to weak tests.
- Tests linked yet lacking executions or evidence.
- Requirements tested at one level while critical boundaries remain unverified.

## 7. Detecting orphan tests through review

Proceed step by step, starting from existing test inventories and metadata.

### 7.1. Collecting test inventory

For each test, record:
- Test ID or fully qualified name.
- File and suite.
- Test level.
- Existing description, tags, or requirement links.
- Data and preconditions.
- Key assertions.
- Pass/fail history or latest execution.
- Owner if any.

Do not rely solely on test names. Read setup, actions, and assertions to understand the true objective.

### 7.2. Checking whether links exist and remain valid

Verify:
- Does the Requirement ID exist?
- Was the requirement cancelled, superseded, or deprecated?
- Does the test match current acceptance criteria?
- Does the link point to the right version or revision?
- Does the Risk ID state consequences and related mitigations?

A broken link may stem from an ID rename or moved documentation. Check for replacement sources before concluding a test has lost its purpose.

### 7.3. Reading tests as an independent reviewer

Ask:
- Which actor or system does this test simulate?
- Which condition triggers the branch executed?
- What is the concrete expected result?
- If the rule is violated, which assertion will fail?
- Which failure mode or risk does this test detect?
- At which boundary is the outcome observable?
- Does the test check behavior or merely implementation details?

If unanswerable, flag for investigation rather than assigning a loosely similar requirement.

### 7.4. Checking for duplicate tests

Compare tests by objective, precondition, input class, action, oracle, and risk. Group tests hitting the same endpoint or feature for review, keeping in mind that sharing an endpoint does not imply sharing an objective.

For instance, two tests both call `POST /orders`:
- One verifies a customer cannot place an order for another tenant.
- One verifies duplicate idempotency keys do not create a second order.

These two tests guard distinct risks and must not be merged merely because they share an endpoint.

## 8. Identifying uncovered requirements and risks

Traceability does not only catch redundant tests. It also exposes missing tests.

### 8.1. Untested requirements

A requirement may remain untested if:
- No Test Case ID is linked.
- Only happy-path tests exist while negative paths are missing.
- Boundary or condition-combination tests are absent.
- Tests verify responses without checking state.
- Tests do not cross required dependency boundaries.
- Critical acceptance criteria lack oracles.

### 8.2. Unverified risks

Examples of risks and gaps:

| Risk | Current evidence | Gap to inspect |
|---|---|---|
| Duplicate payment | Unit test with mock provider | Integration test for idempotency across boundary |
| Oversell | Sequential test | Concurrency test with simultaneous requests |
| Lost event | Successful publish test | Fault test after DB commit when broker unavailable |
| Tenant data leak | Normal role test | Cross-tenant and object-ID access tests |
| Job lost on worker restart | Happy-path test | Restart at checkpoint and recovery verification |
| Slow API under high load | Logic unit test | Load test with defined workload and percentiles |

Do not conclude a risk is mitigated simply because a test carries a similar name. Verify the test genuinely creates the risky condition and observes the described consequence.

## 9. Coverage metrics do not replace traceability

Code coverage, requirement coverage, and risk coverage measure different aspects.

| Coverage type | Question answered | Limitation |
|---|---|---|
| Line coverage | Which lines of code executed? | Does not prove assertions are right |
| Branch coverage | Which conditional branches ran? | Does not prove all business rules are protected |
| Function coverage | Which functions were called? | Says nothing about oracle usefulness |
| Requirement coverage | Which requirements/criteria have linked tests? | Links may be weak or tests inadequate |
| Risk coverage | Which risks have test or mitigation evidence? | Evidence quality and residual risk still need review |
| Test result coverage | Which tests have run results in build/release? | Passing does not prove test relevance |

Examples:
- 95% line coverage can still miss authorization rules.
- 100% requirement link coverage can still yield false confidence if every test only asserts status 200.
- 80% risks linked to tests does not mean 80% of total risk is controlled.

### 9.1. Defining clear denominators

When reporting requirement coverage, clarify:
- Which requirements are in measurement scope.
- Whether cancelled or out-of-scope requirements are excluded.
- Whether one requirement requires one or multiple tests to count as covered.
- Whether manual tests count.
- Whether blocked or unrun tests count as linked but lacking evidence.
- Under what conditions one test can guard multiple requirements.

Statuses can include:
- **Unlinked:** no linked test yet.
- **Linked:** mapped to tests.
- **Verified:** test ran and appropriate oracle passed.
- **Failed:** test ran and detected a violation.
- **Blocked:** unable to collect evidence yet.
- **Accepted risk:** lacking full tests/mitigations yet covered by a recorded risk acceptance decision.

Do not combine `Linked` and `Verified` into a single ratio.

## 10. Distinguishing traceability from test coverage

Traceability is the ability to follow relationships across requirements, risks, test cases, automation, and evidence. Coverage is the degree to which scoped elements have been tested or executed under a defined criterion.

A test suite can have strong traceability yet poor coverage because it verifies only one equivalence class. A suite can have high code coverage yet weak traceability because no one knows which rules those code paths protect.

Example:
- Requirement: only the order owner may cancel an order in `PENDING` state.
- Test A: owner cancels `PENDING` order successfully.
- Test B: another user cannot cancel the order.
- Test C: owner cannot cancel a `SHIPPED` order.

With Test A alone, the requirement has a link while permission and state conditions remain uncovered. Link each test condition or test group to its matching criterion.

## 11. Assessing link quality

Not every link carries equal value. Use these review questions:

1. **Specificity:** does the link point to a specific requirement, rule, criterion, or risk?
2. **Relevance:** does the test genuinely verify what is linked?
3. **Completeness:** does the test check critical conditions and expected results?
4. **Independence:** is the oracle sufficiently independent of the logic under test?
5. **Currency:** does the link still reflect the current requirement version?
6. **Evidence:** are run results and artifacts available to support the conclusion?
7. **Ownership:** is a person or team accountable for maintaining the test?

Link quality levels can be tracked:

| Level | Description | Example |
|---|---|---|
| Strong | Test verifies specific criterion with proper oracle | Tests member right at threshold and discount amount |
| Partial | Related yet misses certain conditions or oracles | Checks only that response contains `discount` field |
| Weak | Broad or indirect link, hard to prove | Links only to checkout epic |
| Stale | Requirement or risk changed | Test uses outdated threshold |
| None | No identifiable purpose origin | Test named `test_17` |

This is a customizable internal rubric, not a mandatory standard. What matters is consistent criteria across reviewers.

## 12. Example: analyzing a checkout test suite

Suppose the checkout flow has these needs and risks:

- BR-01: Active members qualify for discount when subtotal meets threshold.
- BR-02: Guests receive no member discount.
- BR-03: Orders are not confirmed unless payment succeeds.
- RISK-01: Retry after timeout may double-charge.
- RISK-02: Concurrent requests may exceed stock.
- RISK-03: `OrderPaid` event may be lost after database commit.

Existing tests:

| Test ID | Current content | Initial observation |
|---|---|---|
| T-01 | `POST order` returns 201 | Weak link if checking status only |
| T-02 | Member subtotal 500,000 receives discount | Could protect BR-01 if rate/amount verified |
| T-03 | Calls `applyDiscount` directly | Possibly implementation-only |
| T-04 | Guest subtotal 500,000 receives no discount | Protects BR-02 if fixture is an authentic guest |
| T-05 | Mock payment returns SUCCESS | Tests mock branch only; does not prove idempotency |
| T-06 | Tests payment timeout, retry same key | Could protect RISK-01 if single provider transaction verified |
| T-07 | Sequential orders with stock 1 | Does not prove concurrent oversell protection |
| T-08 | Broker publish succeeds | Fails to test RISK-03 when broker is unavailable |
| T-09 | `test_helper_returns_value` | Purpose unidentified |

Link matrix:

| Test | Requirement/risk | Link strength | Gap |
|---|---|---|---|
| T-01 | Unidentified | Weak | Needs body, state, and criterion checks |
| T-02 | BR-01 | Strong if oracle right | Check below/above threshold if missing |
| T-03 | Unidentified | None/Weak | Identify internal contract or retire |
| T-04 | BR-02 | Strong if fixture and assertions right | Confirm guest has no membership |
| T-05 | BR-03 | Partial | Needs order state and payment boundary checks |
| T-06 | RISK-01 | Strong if provider reference checked | Also verify response loss after provider commit |
| T-07 | RISK-02 | Partial | Missing concurrent requests |
| T-08 | RISK-03 | Partial | Missing broker failure after DB commit |
| T-09 | Unidentified | None | Investigate history and role |

The review outcome is not deleting T-03 and T-09 immediately. Verify whether they guard any internal contract, invariant, or technical risk. Meanwhile, T-07 and T-08 show tests whose names sound risk-related yet lack the conditions needed to prove the risks are controlled.

## 13. Disposition decisions for unlinked tests

After investigation, each test should receive a clear disposition.

| Decision | When to apply | Required action |
|---|---|---|
| Link | Valid test missing metadata | Add requirement/risk ID and objective description |
| Clarify | Objective seems plausible yet unclear | Consult owner, identify contract or risk |
| Strengthen | Linked yet weak assertions | Add data, oracle, or integration evidence |
| Split | One test checks unrelated objectives | Separate tests so each objective has clear verdicts |
| Merge | Tests genuinely duplicate objective and oracle | Merge after confirming no coverage loss |
| Move | Test sits at wrong test level | Move or add test at appropriate level |
| Retire | Behavior unsupported and no risk remains | Delete per process, update traceability |
| Keep as technical test | Protects technical contract/invariant | Link to architecture, API, operational, or technical risk |
| Manual / exploratory | Oracle needs judgment or unstable to automate | Record test procedure and evidence |

### 13.1. When is retiring appropriate?

Retire only after confirming:
- Requirement was cancelled or superseded.
- Behavior is no longer in product scope.
- Related risk was eliminated or mitigated elsewhere.
- No other tests rely on this test's fixture or side effects.
- Removal causes no critical coverage loss.
- Decision has an owner and recorded history.

Never retire a test simply because it frequently fails, runs slowly, or is hard to maintain. It may be catching a real problem or guarding a major risk.

## 14. Detecting unlinked tests in CI and review workflows

Several issues can be caught automatically using metadata and repository rules:

- Tests lacking tags or requirement IDs.
- Requirement IDs in tags that do not exist.
- Tests linked to deprecated requirements.
- Tests lacking owners or descriptions.
- Newly added tests lacking mappings.
- Merged requirements lacking test conditions or manual testing decisions.
- Tests skipped for excessive periods.
- Tests with identical names or near-duplicate bodies needing review.

CI can generate reports of orphan tests and broken links. However, tooling detects missing metadata or structural hints only; it cannot conclude a test lacks business value. Reviewers must still read objectives, fixtures, and oracles.

### 14.1. Metadata validation rules

A test can declare:

~~~python
@pytest.mark.requirement("BR-PRICE-02")
@pytest.mark.risk("RISK-DISCOUNT-01")
def test_active_member_at_threshold_receives_discount():
    ...
~~~

A CI step can verify:
- Tag matches expected syntax.
- ID exists in the requirement/risk source.
- Link points to a valid status.
- Test is not missing mandatory metadata per policy.

Code above illustrates representation only. Frameworks and requirement systems vary across projects.

## 15. Tracking changes to prevent link decay over time

Traceability is not a one-time task. When requirements, risks, or implementations change, mappings go stale.

Review triggers:
- Requirement acceptance criteria modified.
- Feature renamed, split, or merged.
- API contract changed.
- NFR or SLA changed.
- Threat model or risk register updated.
- Test moved, renamed, or merged.
- Test disabled or quarantined.
- Architecture change removes old boundaries or introduces new ones.

During change review, ask:
- Which tests protect this requirement?
- Do data and oracles remain accurate?
- Did new risks emerge?
- Which tests became purposeless?
- Which evidence must be re-executed?
- Does the requirement need new tests or alternate mitigations?

## 16. Responsible reporting of coverage and orphan tests

A useful report presents more than one percentage. Show:
- Total requirements/criteria in scope.
- Requirements with linked tests.
- Requirements with executed passing tests.
- Requirements with manual tests only.
- Untested requirements.
- High risks lacking strong evidence.
- Orphan tests under investigation.
- Stale or broken links.
- Confirmed duplicate tests.
- Tests retired or re-linked during the period.

Illustrative report:

| Metric | Hypothetical value | Interpretation |
|---|---:|---|
| Requirements in scope | 120 | Report denominator |
| With linked tests | 102 | 85% linked |
| Verified by passing tests | 88 | 73.3% verified |
| Manual tests only | 8 | Review by risk |
| Untested | 10 | Gaps needing decision |
| Orphan tests | 14 | Origin unidentified |
| Stale links | 6 | Mappings need update |
| High risks lacking evidence | 3 | Prioritize handling |

Numbers above are illustrative. Publish definitions and denominators so readers do not confuse linked coverage with verified coverage.

### 16.1. Do not optimize metrics by deleting tests

If a team bulk-retires orphan tests, orphan rate drops yet quality does not necessarily improve. If difficult requirements are removed from the denominator, requirement coverage rises artificially. Reports must store out-of-scope rationale and decision history to prevent metric gaming.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating unlinked tests as useless | May accidentally delete vital technical tests | Check contracts, invariants, and risks |
| Linking only to epic or feature | Unclear which criterion the test guards | Link to specific rule/acceptance criterion |
| Treating linked as covered | Tests may have weak assertions | Review preconditions, actions, and oracles |
| Substituting code coverage for requirement coverage | Missed business needs go unseen | Track coverage types separately |
| Merging all tests hitting the same endpoint | Loses independent branches and risks | Compare objectives, conditions, and oracles |
| Deleting old tests because requirements closed | May lose regression protection | Distinguish completed from obsolete |
| Keeping implementation-only tests forever | Raises maintenance cost | Identify technical contracts or retire |
| Counting only orphan tests | Misses uncovered risks | Report both orphans and uncovered risks |
| Attaching loosely similar requirements to fill metadata | Distorted traceability | Flag for investigation rather than guessing |
| Not reviewing links when requirements change | Stale tests keep passing | Establish change triggers and ownership |
| Treating passing tests as eliminated risk | Overstated evidence | Assess residual risk and mitigations |

## 18. Process for reviewing requirement and risk links

1. **Define scope:** choose feature, service, release, or suite to review.
2. **Inventory tests:** gather test IDs, names, levels, fixtures, assertions, and metadata.
3. **Inventory purpose sources:** requirements, business rules, NFRs, contracts, architectural decisions, and risks.
4. **Validate links:** verify IDs exist, remain active, and are specific.
5. **Read tests:** understand preconditions, inputs, actions, oracles, and failure modes.
6. **Classify:** orphan, stale, weakly linked, duplicate, implementation-only, or false-confidence.
7. **Cross-check reverse direction:** find requirements/risks lacking adequate tests.
8. **Evaluate evidence quality:** identify test level, run outcomes, limits, and residual risk.
9. **Decide disposition:** link, clarify, strengthen, split, merge, move, retire, or retain as technical test.
10. **Update mappings:** record owners, rationale, and new statuses.
11. **Report:** publish linked, verified, uncovered, orphan, and high-risk gaps with clear denominators.
12. **Maintain:** integrate traceability checks into requirement, code, and release reviews.

### 18.1. Checklist per test

- Do the test name and objective express the behavior being protected?
- Is there an appropriate requirement, rule, NFR, contract, or risk ID?
- Is the link specific and current?
- Do preconditions and inputs trigger the exact condition?
- Do assertions verify expected results and invariants?
- Does the test catch the failure mode described by the risk?
- Does the test level match the boundary to be proven?
- Are there tests duplicating objective, inputs, and oracle?
- Is execution evidence recent and traceable?
- Is there an accountable owner for maintenance?
- If unlinked, has its purpose origin been investigated?
- If retired, was it verified no critical protection is lost?

### 18.2. Checklist per requirement or risk

- Does the requirement have concrete test conditions?
- Do key actors, equivalence classes, boundaries, and states have tests?
- Were negative and unauthorized paths examined?
- Does the risk state a clear failure mode and consequence?
- Does the test establish the risky condition needed?
- Does the oracle verify the consequence or invariant?
- Are integration, concurrency, fault injection, or NFR evidence needed?
- Have tests executed in the relevant build/release?
- Do untested gaps have owners and risk acceptance decisions?

## 19. Conclusion

Identifying tests without clear need or risk links means verifying whether every test has an explainable purpose and a valid requirement or risk origin. A test lacking a link may be an orphan, or it may protect an undocumented technical contract or invariant. Therefore, inspect conditions, actions, and oracles before deciding.

Review bidirectionally: from tests back to needs/risks, and from needs/risks forward to test evidence. Separate linked, verified, uncovered, and accepted risk; never substitute code coverage or test counts for traceability. When tests link to specific objectives and requirements and risks carry adequate evidence, teams can prioritize the right gaps, prune redundant tests, and preserve traceability as the product evolves.
