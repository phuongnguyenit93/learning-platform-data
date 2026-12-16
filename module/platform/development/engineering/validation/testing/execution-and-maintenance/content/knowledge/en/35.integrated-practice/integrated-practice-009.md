# Refactoring Outdated Tests When APIs or Requirements Change

When APIs or business requirements change, an old test suite may continue running without verifying the behavior the product actually needs to deliver. One test may fail because it expects the old contract; another still passes merely because its assertions are too loose; some tests are no longer discovered or are testing a rule that was replaced. If a team merely edits expected values until the pipeline turns green, they can inadvertently erase test objectives or miss new regressions.

Refactoring a test suite must start from the API/requirement changes, identify affected tests, decide which tests to keep, update, replace, or retire, and then prove the new suite covers the current contract and rules. Every decision must link to a requirement, API version, test ID, defect, or pull request so others understand why the tests changed.

This practice uses a scenario where the checkout order creation API migrates from v1 to v2. The team will map impact, classify old tests, rewrite contracts and business tests, check version compatibility, run regression, and update CI.

## 1. Objectives and Deliverables of the Practice

After this practice, practitioners will be able to:

- Detect outdated tests caused by changes in API schema, behavior, or acceptance criteria.
- Trace from requirement/API changes to affected modules, test cases, fixtures, mocks, and CI jobs.
- Classify tests to keep, update, replace, version-split, or retire with justification.
- Update expected behavior without weakening assertions or losing coverage.
- Redesign positive, negative, boundary, contract, integration, and regression tests.
- Verify compatibility between old and new API versions.
- Verify test discovery, results, and reporting after refactoring.
- Record evidence and approval decisions for test suite changes.

Deliverables include a change-impact matrix, requirement-to-test mapping, test disposition list, updated test suite, before/after CI results, and closure decision. Preserving the exact number of tests is not the goal; what must be preserved is full verification of critical risks and behaviors.

## 2. Scenario: Order Creation API Migrates from v1 to v2

Suppose the checkout service has endpoint `POST /api/v1/orders`. The old contract accepts a list of items and an optional coupon code; the response returns `order_id`, `status`, and `total`.

API v2 is updated per new requirements:

1. Clients must send an `Idempotency-Key` header to prevent duplicate orders on retry.
2. Requests must specify `currency` explicitly; the server no longer infers a default currency.
3. Coupons cannot be combined with items already on promotional sale price.
4. Responses switch to an `amount` structure with `value` and `currency`, plus `tax_breakdown`.
5. Validation errors use a unified Problem Details structure; invalid coupon combination errors return status `409` per the new contract.

Example v1 request:

```http
POST /api/v1/orders
Content-Type: application/json

{
  "items": [{"sku": "SKU-BOOK", "quantity": 1}],
  "coupon_code": "SAVE10"
}
```

Example v2 request:

```http
POST /api/v2/orders
Content-Type: application/json
Idempotency-Key: test-run-8421-order-001

{
  "currency": "VND",
  "items": [{"sku": "SKU-BOOK", "quantity": 1}],
  "coupon_code": "SAVE10"
}
```

Illustrative v2 response:

```json
{
  "order_id": "ord-test-001",
  "state": "created",
  "amount": {
    "value": 99000,
    "currency": "VND"
  },
  "tax_breakdown": [
    {"code": "VAT", "amount": 9000}
  ]
}
```

This is a hypothetical contract for the exercise. In real application, use the project's approved API specification and acceptance criteria rather than treating this example as a production standard.

## 3. Identifying Which Changes Affect Tests

Read change requests, API specifications, schema diffs, release notes, and product decisions. Categorize changes so indirectly dependent tests are not overlooked.

| Change Type | Example in Scenario | Potentially Affected Test Areas |
|---|---|---|
| Request schema | `currency` becomes required | API validation, client adapters, fixtures, test data |
| Header/protocol | `Idempotency-Key` required | Retries, duplicate requests, client contracts |
| Business rule | Cannot combine coupon with sale items | Pricing, cart, checkout, negative/boundary tests |
| Response schema | `total` changed to `amount.value/currency` | Assertions, parsers, contract tests, consumer integration |
| Error semantics | Validation conflicts use Problem Details and code 409 | Negative tests, error mapping, client behavior |
| Versioning | v1 may remain supported | Compatibility suite and routing/version tests |

For each change, ask:

- Which behaviors are added, removed, changed, or kept unchanged?
- Does the change apply to all clients or only API v2?
- Is there a transition or deprecation period for v1?
- Does existing data require migration?
- Do retries, concurrency, idempotency, or side effects change?
- Which consumers depend on the old response or error schema?

Do not infer requirements solely from new code. If code and documentation conflict, record the ambiguity and request a decision from the product/API owner before changing test expectations.

## 4. Mapping Requirements to Tests

A traceability matrix links each requirement to the tests proving that behavior. Initial matrix for this scenario:

| Requirement ID | Change | Existing Test | Initial Assessment |
|---|---|---|---|
| ORD-API-01 | `currency` required in v2 | `test_create_order_default_currency` | No longer valid; replace with test rejecting missing currency |
| ORD-API-02 | Idempotency key required | `test_create_order_without_key` | Must split into v1 test and v2 test |
| ORD-BIZ-07 | Coupon cannot combine with sale items | `test_coupon_applies_to_all_items` | Rewrite for new rule and retain regular-item case |
| ORD-API-04 | Response has amount/currency/tax breakdown | `test_response_has_total` | Update contract assertions |
| ORD-ERR-03 | Errors return Problem Details | `test_invalid_coupon_returns_message` | Update error schema and status per contract |
| ORD-COMP-01 | v1 remains supported during transition | `test_v1_create_order` | Keep as compatibility test |

Every requirement needs at least one test or an approved justification if it cannot be automated. One test may cover multiple requirements, but avoid giant tests where a failure leaves unclear which rule was violated.

Traceability must be bidirectional: from a requirement find the tests, and from a test know which requirement it protects. A test with no corresponding requirement is a review candidate; a requirement with no test is a coverage gap to address.

## 5. Classifying Old Tests Before Editing

Not every outdated test should be deleted. Make an intentional disposition decision for each test:

| Disposition | When to Use | Action |
|---|---|---|
| Keep | Behavior remains correct and requirements unchanged | Keep test; update dependencies only if needed |
| Update | Test objective remains valid but contract/expected output changed | Update request, assertions, fixtures, or data |
| Split | One test mixes multiple behaviors or API versions | Split into smaller tests by rule/version |
| Replace | Old testing method no longer measures the right behavior | Create better-suited test, then remove old test after verification |
| Retire | Feature or contract no longer supported and no compatibility required | Delete with link to deprecation/removal decision |
| Preserve as compatibility | Old API still supported during transition | Keep versioned test and run in appropriate job |
| Needs clarification | Requirement or version scope unclear | Do not alter expected yet; escalate question to owner |

For example, `test_create_order_without_key` cannot simply be deleted if API v1 still permits requests without an idempotency key. Separate them clearly: v1 keeps old behavior, v2 must reject requests missing the key. A test unsuitable for v2 may still be essential for v1 compatibility.

## 6. Assessing Risk and Prioritizing Refactoring

Prioritize based on business impact and the likelihood that old tests are emitting misleading signals.

| Priority | Indicator | Action |
|---|---|---|
| Critical | Old tests could accept duplicate transactions, wrong money, or bypass security controls | Fix before using suite as a release gate |
| High | Core contract changed and many consumers/tests are affected | Establish clear change set, owner, and deadline |
| Medium | Assertions or fixtures outdated yet compensating checks exist | Refactor within the same upgrade cycle |
| Low | Duplicate tests, old names, or hard-to-read structure while behavior is still right | Refactor after critical coverage is secured |

Also assess whether old tests risk false positives (failing due to stale expectations) or false negatives (still passing without checking new requirements). False negatives are usually more dangerous because a green pipeline creates a false sense of safety.

## 7. Updating Contract Tests for Requests and Responses

Contract tests must verify request/response structure and semantics for the exact API version. Do not just rename fields in assertions; check required/optional fields, data types, formats, enums, headers, and error schemas.

Example old assertion:

```python
def test_create_order_response(api_v1_client):
    response = api_v1_client.post_order(
        items=[{"sku": "SKU-BOOK", "quantity": 1}],
    )

    assert response.status_code == 201
    assert response.json()["status"] == "created"
    assert response.json()["total"] == 99000
```

The v2 test must verify currency and breakdown, not just the total amount:

```python
def test_create_order_response_v2(api_v2_client):
    response = api_v2_client.post_order(
        headers={"Idempotency-Key": "test-order-001"},
        json={
            "currency": "VND",
            "items": [{"sku": "SKU-BOOK", "quantity": 1}],
        },
    )

    body = response.json()
    assert response.status_code == 201
    assert body["state"] == "created"
    assert body["amount"] == {"value": 99000, "currency": "VND"}
    assert body["tax_breakdown"]
```

This is an illustrative example; real tests must verify the full schema, data types, required fields, rounding, and consistency between amount and tax breakdown. Avoid overly weak assertions like `assert response.status_code < 500`, which can allow contract-violating responses.

## 8. Refactoring Idempotency and Retry Tests

When API v2 requires `Idempotency-Key`, tests must cover both valid and invalid cases:

| Case | Input | Expected Outcome |
|---|---|---|
| Missing key | Request lacks header | Rejected per v2 schema/error contract |
| New key | Unused key | Creates one order |
| Retry same key, same payload | Resend equivalent request | Returns recorded operation result; does not create a second order |
| Same key, different payload | Change items or amount while keeping key | Rejected as conflict per contract |
| Two concurrent requests, same key | Sent in parallel | Only one business operation is executed |
| Different keys | Two independent requests | Two independent orders if business logic allows |

Old tests that only verify one request succeeds will not protect the new behavior. Check order counts, payment transactions, and emitted events, not just status codes. Use sandboxes or controlled test doubles to avoid generating real transactions.

If v1 does not require an idempotency key, keep v1 tests separate and verify version routing. Do not backport v2 expectations onto v1 if the old contract remains in effect.

## 9. Refactoring Tests for New Business Rules

The rule disallowing coupons with sale items needs both allowed and disallowed cases. Do not simply edit old tests to expect 409 for every cart containing a coupon.

| Case | Data | Expected Outcome |
|---|---|---|
| Coupon + regular-priced item | Non-sale product, valid coupon | Apply coupon per current rules |
| Coupon + sale item | Product currently on promotional price | Reject combination per v2 contract |
| Cart with both sale and regular items | Both item groups | Behavior per finalized rule: reject entire cart or exclude sale item |
| Expired coupon | Current date past expiry | Reject with corresponding error code |
| Coupon exceeding limit | Usage counter reached threshold | Do not apply coupon |
| No coupon | Valid cart | Calculate normal pricing |

The "cart with both sale and regular items" case requires an explicit spec before writing assertions. If requirements do not state whether the system rejects the whole cart or simply skips the coupon on sale items, tests must not arbitrarily pick an interpretation.

## 10. Keeping the Right Testing Layers

When an API changes, not every test needs to call the real endpoint. Distribute checks by purpose:

| Layer | What to Verify | Organization |
|---|---|---|
| Unit | Pricing, coupon, rounding, and idempotency decision rules | Fast, focused on pure logic |
| API/contract | Headers, request schema, response schema, status, and error body | Verify contract per version |
| Integration | Database, transactions, payment adapter, and event publication | Use real dependencies in isolated environment |
| End-to-end | Checkout flow from cart to order and payment outcome | Fewer tests covering critical journeys |
| Compatibility | Old consumers and v1 during support window | Run by version or consumer contract |
| Regression | Unchanged behaviors at risk of impact | Select via impact analysis |

If a unit test mocks every dependency, it does not prove the API contract or database transactions are correct. Conversely, do not turn every boundary case into an E2E test, or the suite will become slow and hard to diagnose. Choose the layer fitting the risk being verified.

## 11. Managing API Versions and Transition Periods

If v1 and v2 coexist, organize tests clearly by version:

```text
tests/
  contracts/
    v1/
      test_order_create.py
      test_order_errors.py
    v2/
      test_order_create.py
      test_idempotency.py
      test_order_errors.py
  compatibility/
    test_v1_consumer_contract.py
  business/
    test_coupon_rules.py
    test_pricing.py
```

Directory names are examples; actual structure should follow repository conventions. Keep v1 tests until end of support or an approved deprecation/removal decision. v2 tests verify the new contract. Shared business logic tests must specify whether rules apply identically or differ across versions.

The transition plan should document:

- Start date for v2 support and deprecation date for v1.
- Which consumers have migrated and which still use v1.
- Metrics/logs showing remaining v1 traffic.
- Criteria for removing v1 and compatibility tests.
- Approver for removal.

Do not delete v1 tests merely because v2 code was deployed. Evidence is needed that v1 is out of support scope or actual traffic has migrated per policy.

## 12. Updating Fixtures, Factories, and Test Data for the New Contract

Once you know which tests are kept/updated/replaced, update input data to reflect the new schema and business rules. In the v2 example, the request factory should require currency and can generate a unique idempotency key per test.

```python
from uuid import uuid4

def order_request(items, currency="VND", coupon_code=None):
    payload = {
        "currency": currency,
        "items": items,
    }
    if coupon_code is not None:
        payload["coupon_code"] = coupon_code
    return payload

def idempotency_key(test_name):
    return f"{test_name}-{uuid4().hex}"
```

Factories should produce valid defaults while allowing tests to deliberately construct invalid inputs. Do not automatically inject currency or keys into every test if the goal is to test missing-field requests; negative tests need exact control over which fields are omitted.

If response schemas change, update shared parsers or assertion helpers. Avoid helpers that mask differences between API v1 and v2; use versioned matchers or separate contract models so discrepancies show clearly.

## 13. Avoiding Weakening Tests When Updating Expected Results

A common anti-pattern is replacing specific assertions with overly broad checks so tests pass after changes.

Do not:

- Change `assert status == 201` to `assert status < 500`.
- Delete amount/tax assertions because response field names changed.
- Drop negative tests because API v2 returns a different error schema.
- Add retries to mask idempotency or race bugs.
- Skip old tests without creating replacements.
- Update mocks without verifying they still match the API contract.
- Merge unrelated behaviors into one test with hard-to-read assertions.

Do:

- Write new assertions matching current business meaning and schema.
- Verify status, body, invariants, and side effects.
- Keep boundary and negative cases matching new requirements.
- Link tests to requirement IDs and API versions.
- Verify tests fail when intentionally breaking the protected behavior (e.g., omitting the idempotency header or allowing a rule-violating coupon).

## 14. Step-by-Step Refactoring Workflow

A safe execution workflow:

1. **Intake change:** receive change request, API diff, acceptance criteria, and effective date.
2. **Clarify:** resolve ambiguities around behavior, compatibility, and error semantics.
3. **Impact analysis:** locate affected endpoints, consumers, tests, fixtures, mocks, data, and CI jobs.
4. **Traceability:** build requirement-to-test mapping and identify coverage gaps.
5. **Disposition:** decide Keep, Update, Split, Replace, Retire, or Preserve as compatibility for each test.
6. **Design:** define test layer, data, oracle, positive/negative/boundary cases, and version.
7. **Implement:** update tests, factories, contracts, mocks, and assertions in a linked change set.
8. **Review:** component/API owner and QA review expectations, not just syntax.
9. **Execute:** run test discovery, unit, contract, integration, compatibility, and appropriate regression.
10. **Compare:** compare test IDs, counts, statuses, and coverage before/after.
11. **Resolve:** handle failures, update traceability, and save evidence.
12. **Close:** document decision, missing tests, risks, owner, and follow-up due date.

Working by logical change groups helps isolate bugs. Changing API schema, business rules, runner, and fixtures in one huge batch makes it hard to identify causes when tests fail.

## 15. Complete Change-Impact Matrix Example

| Component | Before Change | After Change | Work Item | Illustrative Owner |
|---|---|---|---|---|
| API v1 create order | Key/currency optional | v1 preserved during transition | Keep v1 contract tests | API team |
| API v2 create order | Did not exist | Key and currency required | Add positive/negative contract tests | API team + QA |
| Idempotency | Not checked | Retry with same key creates no duplicate order | Add integration/concurrency tests | Checkout team |
| Coupon rule | Coupon allowed with sale items | Disallowed | Update decision table and boundary tests | Product + QA |
| Response parser | Reads `total` | Reads `amount.value/currency` | Update client contract tests | Consumer team |
| Error handling | Free-form message | Problem Details | Update error mapping tests | API/Client team |
| CI | Runs v1 suite | Runs v1 compatibility and v2 suite | Update matrix and artifacts | CI owner |

This matrix reveals changes beyond test files alone. API consumers, parsers, fixtures, CI, and data can all be affected.

## 16. Verification After Refactoring

Run layered checks and compare against baseline:

### Test Discovery and Selection

- Were before/after test ID lists reconciled?
- Are new tests discovered and selected by the right jobs?
- Do removed old tests have documented reasons and traceability?
- Are markers, tags, version filters, and CI paths still accurate?

### Execution Results

- Did relevant unit, contract, integration, and E2E tests run?
- Did pass/fail/skip/xfail/xpass/deselected change?
- Were any tests retried or quarantined outside plan?
- Are there tests passing without assertions checking the requirement?

### Coverage and Behavior

- Does every new requirement have linked tests?
- Are old invariants still protected?
- Were negative and boundary cases updated?
- Is v1 compatibility still tested within proper scope?
- Are side effects like orders/payments/events checked?

### Evidence

- Runner reports, CI run ID, commit, API version, and dataset saved.
- Contract diffs and requirement mappings traceable.
- Open defects, exceptions, and risks have owners.

## 17. Refactoring Acceptance Criteria

Do not accept solely because the pipeline is green. Example criteria:

- Every API/requirement change has an impact analysis and reviewer.
- Test dispositions are documented for affected tests.
- Every critical requirement has tests or an approved manual-verification reason.
- API v2 contract is verified for request, response, and error semantics.
- Idempotency, coupon rules, and currency have adequate positive, negative, and boundary coverage.
- API v1 compatibility is maintained if v1 remains within support window.
- No critical test was deleted, skipped, or had assertions weakened unintentionally.
- Test discovery, execution counts, and CI artifacts are complete.
- Open defects are classified with owners and clear release decisions.
- Before/after evidence and traceability to the change request exist.

If requirements are unclear or the contract is unapproved, the appropriate status is Needs clarification/Blocked—do not invent expected results and mark complete.

## 18. Test Refactoring Plan Template

```text
TEST REFACTOR PLAN

Change ID:
Requirement/API version:
Effective date:
API owner / Product owner:
QA lead:

CHANGE SUMMARY
- Added behavior:
- Changed behavior:
- Removed behavior:
- Compatibility/deprecation:

IMPACT
- Endpoints / consumers:
- Test suites / test IDs:
- Fixtures / factories / mocks:
- Test data / migrations:
- CI jobs / gates:

TEST DISPOSITION
- Keep:
- Update:
- Split:
- Replace:
- Retire:
- Preserve for compatibility:
- Needs clarification:

VALIDATION
- Contract tests:
- Positive / negative / boundary:
- Integration / regression:
- Compatibility:
- Discovery and result comparison:

ACCEPTANCE / RISKS
- Acceptance criteria:
- Open defects:
- Exceptions:
- Owner and due date:
- Evidence links:
- Final decision / approver:
```

This template can live in a pull request or change-management ticket. Avoid pasting long logs into the plan; link to artifacts and test reports instead.

## 19. Example Decision Summary for the Checkout Scenario

After impact analysis, the team identified 24 tests related to the order creation API. Classification results:

| Disposition | Test Count | Reason |
|---|---:|---|
| Keep | 8 | Verify unchanged behavior such as inventory and order status |
| Update | 7 | Assertions and request schema must match API v2 |
| Split | 3 | Old tests mixed v1/v2 or multiple business rules |
| Replace | 2 | Tests only checked free-form messages, replaced with Problem Details contract tests |
| Preserve as compatibility | 4 | API v1 remains supported during transition |
| Retire | 0 | No test had sufficient grounds for complete removal |

After updating, the team ran the v1 compatibility suite, v2 contract suite, pricing/coupon unit tests, checkout integration, and E2E regression. A test missing an idempotency key in v2 failed as expected; a coupon sale-item test returned the wrong error type and produced a defect; v1 tests remained passing. The team cannot approve the change until the error mapping defect is fixed and verified.

This decision demonstrates that test refactoring is contract control work. A failing test after a change may indicate an outdated test expectation, yet can also be a real regression in the new implementation. Cross-check against approved requirements before classifying.

## 20. Checklist for Refactoring Outdated Tests

### Understanding the Change

- [ ] Have versioned change request, API specification, and acceptance criteria.
- [ ] Identified added, changed, removed, and preserved behaviors.
- [ ] Clarified API versions, compatibility, and deprecation.
- [ ] Identified affected consumers, data, and side effects.

### Refactoring Tests

- [ ] Have a requirement-to-test traceability matrix.
- [ ] Each affected test has a clear disposition.
- [ ] Assertions verify current business semantics and contract.
- [ ] Appropriate positive, negative, boundary, and idempotency cases exist.
- [ ] Fixtures/mocks/factories updated per new contract without masking negative cases.
- [ ] Old-version tests retained if compatibility is still required.
- [ ] Did not delete tests or weaken assertions merely to turn the pipeline green.

### Verification and Closure

- [ ] Test discovery and test ID lists reconciled.
- [ ] Appropriate unit, contract, integration, compatibility, and regression suites ran.
- [ ] Pass/fail/skip/xfail and not-run tests explained.
- [ ] CI artifacts, commit, API version, and evidence saved.
- [ ] Open defects have owners, severity/priority, and next actions.
- [ ] Results reviewed with a clear approval decision.

## Conclusion

Refactoring tests when APIs or requirements change must flow from contracts and business objectives down to specific test cases. The team must build traceability, classify tests to keep/update/split/replace/retire, update assertions for new behaviors, and maintain compatibility for supported older versions. Afterward, verify discovery, contracts, negative/boundary behavior, integration, regression, and CI with before/after evidence. This approach ensures the test suite continues reflecting current requirements while preserving necessary controls for legacy behavior during transition.
