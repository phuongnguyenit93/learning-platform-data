# Detecting Documentation That No Longer Matches Behavior

A user guide states "orders from 500,000 VND get free shipping", yet Java code only waives shipping when the order total is **strictly greater than** 500,000 VND. Javadoc promises a method mutates no data, yet the implementation updates state. API documentation describes a `404` error, while the deployed release returns `200` with empty data. The documentation still reads smoothly, yet users following it receive outcomes different from what was promised.

In the **Documentation** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on identifying, verifying, and resolving **documentation drift**. This supports the module's goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. Accurate documentation lets API callers, maintainers, and operators predict program behavior. Wrong documentation creates an "imaginary contract" that makes future changes far more dangerous.

## Learning Objectives

After this lesson, you will be able to:

1. Identify forms of drift among documentation, code, tests, configuration, and runtime behavior.
2. Distinguish **intended requirements**, **implemented behavior**, and **observed behavior**, avoiding treating any single source as unconditionally right.
3. Turn a promise in documentation into verifiable scenarios and assertions.
4. Use Javadoc, JUnit 5, contract tests, and CI doc checks to catch drift early.
5. Judge which discrepancies require updating docs, which are code bugs, and when a coordinated contract change is needed.
6. Design a documentation maintenance workflow tied to deployed versions, owners, and verification evidence.

## 1. Documentation and Behavior Are Related Yet Not Identical

In a system, readers may encounter multiple kinds of "truth":

- **Intended requirement / contract:** how the business or API committed to behaving.
- **Published documentation:** READMEs, guides, Javadoc, API docs, request/response samples, or runbooks.
- **Code and configuration:** implemented branches, conditions, feature flags, defaults, and dependencies.
- **Tests:** selected scenarios and asserted expectations.
- **Observed behavior:** outcomes when running a specific build in an environment with defined data and config.

These layers may align, or align only partially. For example, old tests and old docs both expect behavior A, yet a code edit accidentally shifts behavior to B; that may be a **code bug**. Conversely, the business approved changing from A to B, and code and tests updated while guides still say A; then **documentation likely needs updating**.

Core point: **do not conclude "docs are wrong" solely because code differs from docs**. Check applicable versions, approved contracts, and change intent. Sometimes code must be fixed to uphold the old commitment.

### The Verification Triangle

```mermaid
flowchart TD
    R["Approved requirement / contract"] --> D["Published documentation"]
    R --> C["Code + configuration"]
    C --> O["Observed behavior in environment"]
    D -. "Compare scenarios, examples" .-> O
    T["Tests and evidence"] --> C
    T -. "Verify promises" .-> D
```

The diagram shows **relationships to verify**, not implying every change follows one rigid workflow. In particular, observed behavior can differ between development and production due to versions, feature flags, data, or external services.

## 2. Common Forms of Drift

Documentation is not merely text explaining algorithms. Properties affecting consumers are also part of the behavior that must be described accurately.

| Aspect | Documentation Says | Program Might Actually Do | Risk |
| --- | --- | --- | --- |
| **Inputs** | Quantity 0 is allowed. | Validation demands positive quantity. | Client payloads get rejected. |
| **Boundaries** | Free when total is **from** threshold upward. | Uses `>` instead of `>=`. | Wrong business rule right at the threshold. |
| **Return value** | Returns `Optional.empty()` when missing. | Throws an exception. | Callers handle the wrong branch. |
| **Side effects** | Method only computes. | Writes DB or sends notifications. | Retries cause duplicate writes/sends. |
| **Error codes** | HTTP `404` when resource absent. | Returns `200` with `null`. | Clients misinterpret contract. |
| **Data units** | Price in whole VND. | Price in minor units or pre-multiplied. | Wrong billing even with valid JSON types. |
| **Ordering / consistency** | Events appear immediately after write. | Processed asynchronously with lag and redelivery. | Callers misjudge completion timing. |
| **Configuration** | Environment variable is optional. | Missing variable prevents startup. | Deployment fails. |
| **Compatibility** | JSON field is optional. | New version requires the field. | Existing consumers break. |
| **Performance / limits** | Docs claim 1,000 requests/sec. | Unmeasured on matching workload, or measured under different setup. | Misjudged system capacity. |

Distinguish **contractually wrong docs** from **docs omitting non-mandatory details**. When a method's private implementation changes without altering inputs, outputs, side effects, or promised conditions, user documentation may not need updates.

### Signs Documentation Is at Risk of Staleness

- Conditions phrased with **"always", "only", "never", "from", "at most"** without matching boundary tests.
- Javadoc says a method "has no side effects", while dependency names suggest `save`, `send`, `publish`, or `delete` calls.
- README examples use renamed parameters, endpoints, or response formats.
- Configuration guides state different defaults than code or deployment manifests.
- The same concept appears across pages with conflicting values.
- Docs state "latest version" without naming a release or applicability scope.
- A PR alters API signatures, error states, or feature flags without touching docs or contract tests.

These are **signals to investigate**, not final verdicts. For example, a page clearly marked "applies to API v1" is not wrong just because v2 behaves differently.

## 3. End-to-End Example: Free Shipping Threshold

Suppose a shipping-fee service has an agreed contract:

1. `basketMinor` is the cart total, using whole integers in the smallest currency unit for this example.
2. Total must be **non-negative**; negatives are rejected.
3. If `basketMinor >= 500_000`, shipping fee is `0`.
4. If `0 <= basketMinor < 500_000`, fee is `30_000`.
5. Fee calculation is pure computation; it does not save orders or charge payments.

These figures are **hypothetical learning rules**, not a real company's tariff.

### 3.1. Docs and Code Drift Apart

Javadoc accurately describes the contract:

```java
/**
 * Calculates shipping fee from cart subtotal.
 *
 * <p>Carts from 500_000 currency units upward receive free shipping.
 * Function does not mutate order state.</p>
 *
 * @param basketMinor cart subtotal, must be >= 0
 * @return 0 if basketMinor >= 500_000; otherwise 30_000
 * @throws IllegalArgumentException if basketMinor is negative
 */
```

Yet the actual implementation might be:

```java
// INTENTIONALLY WRONG: does not waive fee right at 500_000.
long shippingFeeMinor(long basketMinor) {
    if (basketMinor < 0) {
        throw new IllegalArgumentException("Negative basket amount");
    }
    return basketMinor > 500_000 ? 0 : 30_000;
}
```

The discrepancy is **a single character**: `>` vs. `>=`. Cases 400,000 and 600,000 both match the docs; only the exact 500,000 case exposes the bug.

### 3.2. Turning Prose Into a Verification Table

| `basketMinor` | Contract Expectation | Why Test? |
| ---: | ---: | --- |
| -1 | Throws `IllegalArgumentException`. | Out-of-domain input. |
| 0 | 30,000. | Lowest valid value. |
| 499,999 | 30,000. | Immediately below threshold. |
| 500,000 | 0. | **Exact threshold**, distinguishes `>` from `>=`. |
| 500,001 | 0. | Immediately above threshold. |
| `Long.MAX_VALUE` | 0. | Large valid value under illustrative rules. |

Wording like "**from** 500,000" specifies that 500,000 **is included**. Boundary-defining words should be turned into boundary tests rather than left for readers to guess.

### 3.3. Test Before Deciding Where to Fix

The JUnit 5 test below derives expectations from the hypothetical contract above:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void includesExactlyTheFreeShippingThreshold() {
        assertEquals(0L, policy.shippingFeeMinor(500_000L));
    }

    @Test
    void chargesImmediatelyBelowTheThreshold() {
        assertEquals(30_000L, policy.shippingFeeMinor(499_999L));
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.shippingFeeMinor(-1L));
    }
}
```

If `ShippingFeePolicy` holds the buggy implementation from 3.1, the first test fails. That is **reproducible evidence** that code fails the test's expectation. To confirm the right expectation, cross-check the approved business decision/spec: if policy changed to "free only when strictly greater than 500,000", then tests and docs are what need updating.

### 3.4. Implementation Matching the Contract

```java
/**
 * Illustrative shipping fee policy.
 * Free shipping from 500_000 currency units upward.
 */
public final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    /**
     * Calculates fee without mutating external state.
     *
     * @param basketMinor non-negative cart subtotal
     * @return 0 if threshold met; otherwise standard fee
     * @throws IllegalArgumentException if basketMinor is negative
     */
    public long shippingFeeMinor(long basketMinor) {
        if (basketMinor < 0) {
            throw new IllegalArgumentException(
                    "Basket amount must be non-negative");
        }
        return basketMinor >= FREE_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

After the fix, boundary tests pass and Javadoc aligns with code. Yet **passing tests still prove only executed cases**; if taxes, promo codes, or regional rules are added, add tests and update docs to reflect the new behavior.

## 4. From a Documentation Claim to Test Evidence

A clear practice is turning each key statement into a chain:

```text
Claim → Input conditions → Observed outcome
      → Verification method → Version / environment → Conclusion
```

Example with `shippingFeeMinor`:

- **Claim:** "Totals meeting the threshold get free shipping."
- **Conditions:** `basketMinor = 500_000`, newly created policy, no threshold-override config.
- **Observation:** returns `0`; method does not call repository or payment gateway.
- **Verification:** boundary unit test; dependency review if confirming purity.
- **Version:** commit or release the test applies to.
- **Conclusion:** matches, mismatches, or insufficient evidence.

### Claim – Measurement – Verification Source Matrix

| Claim to Verify | Suitable Test / Observation | Source to Cross-Check |
| --- | --- | --- |
| "Rejects negative quantities." | Unit test passing -1, checking exception. | Validation contract. |
| "Mutates no data." | Fake repository counting write calls; integration test when needed. | Promised side-effect scope. |
| "Returns `404` when not found." | API integration/contract test checking status and body. | Matching version HTTP contract. |
| "Event emitted once per intent." | Retry/idempotency and duplicate-event tests; observe DB/outbox. | Business semantics and delivery guarantees. |
| "Default timeout 2 seconds." | Config-loading test; observe client in target environment. | Deployment config precedence rules. |
| "Meets p95 under 100 ms." | Workload-based load test measuring p95 latency and error rate. | Defined conditions and SLO. |

**Avoid writing assertions that merely echo the implementation.** If tests are derived from buggy code rather than the contract, both tests and code can agree on broken behavior. Valuable contract tests derive expectations from independent sources: business rules, approved designs, or active consumer requirements.

## 5. Reading Javadoc to Spot Easily Drifting Promises

Javadoc sits beside public APIs, yet that does not ensure it is updated when implementations change. Inspect carefully:

### 5.1. Inputs, Outputs, and Exceptions

```java
/**
 * Finds a customer by ID.
 *
 * @param id non-blank customer ID
 * @return the customer; null if not found
 */
Customer findCustomer(String id);
```

If the method later switches to `Optional<Customer>`, Javadoc describes the wrong type and missing-case handling. If the signature still returns `Customer` yet the implementation starts throwing `NoSuchElementException`, the drift is harder to spot via compilation and needs behavioral tests.

Questions to ask:

- Is `null` allowed in parameters or results?
- Does documentation list **contracted** exceptions rather than accidental library throws?
- Are boundary values and units accurate?
- Does the function return a fresh list, a view, or a mutable reference?
- Does the result remain valid after external state changes?

Do not add every internal exception to Javadoc. A good contract describes cases callers **need and can** handle; technical fault details can map to stable error categories.

### 5.2. Side Effects and Action Order

Javadoc might say "only checks whether the order is valid" yet execution calls `inventory.reserve()` or `mail.send()`. This is worse than poor wording: callers may use the method inside conditions, retries, or call it twice assuming zero side effects.

Compare method names, Javadoc, and call flows:

```java
// Misleading name if implementation writes data.
boolean isReadyForPayment(Order order);

// Name signals the action may mutate state.
PaymentReservation reservePayment(Order order);
```

These signatures only illustrate naming intent; safety must be verified via implementation and matching tests. Docs must specify which side effects are **already performed** when the method returns, whether re-calling is safe, and what state mid-way failures leave behind.

### 5.3. Synchronous, Asynchronous, and Completion Timing

```java
CompletableFuture<Receipt> submitInvoice(Invoice invoice);
```

If a guide says "after calling `submitInvoice`, the invoice is definitely sent", that promise can be false: receiving a `CompletableFuture` does not mean async work succeeded. Docs should define when work is **accepted**, **completed**, or **failed**, whether retries or callbacks exist, and how callers await or reconcile.

Conversely, seeing `CompletableFuture` alone does not tell when work starts; check the implementation contract. Specs must express observable states rather than guessing from type names.

## 6. API Docs: Checking Both Structure and Semantics

For HTTP APIs, documentation can span OpenAPI, guides, request/response samples, and error docs. These sources can drift from one another or from the running app.

Suppose the fee API is:

```http
GET /api/v1/shipping-fee?basketMinor=500000 HTTP/1.1
Accept: application/json
```

Under the illustrative contract, a valid response is:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "feeMinor": 0,
  "currency": "VND"
}
```

Negative input can map to an error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
```

```json
{
  "code": "INVALID_BASKET_AMOUNT",
  "message": "Invalid cart subtotal."
}
```

These HTTP codes and JSON shapes are **conventions of the example API**, not automatic mappings from `IllegalArgumentException` across all Java frameworks.

### What Can Be Automatically Verified

- Routes and HTTP methods still exist.
- Required query/path/header parameters match names, types, and limits.
- Responses have matching statuses and Content-Type.
- JSON fields match spec types, requiredness, and nullability.
- Committed error cases produce stable bodies/error codes.
- Schema changes do or do not break supported consumers.

However, **valid schema does not mean valid behavior**. A response `feeMinor: 30000` is still a non-negative integer satisfying the JSON schema, yet violates the free-shipping rule at `basketMinor=500000`. Value and business-rule tests are needed alongside schema validation.

### Consumer Contracts and Provider Verification

A consumer can publish interactions the provider must satisfy:

```text
Given cart subtotal is 500000
When  GET /api/v1/shipping-fee?basketMinor=500000
Then  status = 200
And   body.feeMinor = 0
And   body.currency = "VND"
```

The provider runs checks against the soon-to-be-deployed build to verify this interaction. If the provider alters the condition to `> 500000`, the contract test fails before customers see errors. Contract-testing tools help, yet tests only add value when they reflect agreed expectations and proper provider states.

**Distinguish two drift directions:** an OpenAPI file can be wrong relative to code, or code can violate a published OpenAPI spec. Both need fixing, yet deciding which side to change depends on version compatibility commitments.

## 7. Documentation Examples Must Also Be Verified

Docs can break in very practical ways: code snippets use old constructors, wrong imports, or `curl` calls to renamed endpoints. These bugs are easily missed because Markdown still renders cleanly.

### Runnable Java Examples Instead of Decorative Snippets

If a guide teaches `ShippingFeePolicy`, examples should reflect the current API:

```java
public final class ShippingExample {
    public static void main(String[] args) {
        ShippingFeePolicy policy = new ShippingFeePolicy();
        long fee = policy.shippingFeeMinor(500_000L);
        System.out.println(fee); // 0
    }
}
```

This example can be maintained as a real source file checked by build/tests, then excerpted or linked into documentation pages. If examples are manually copy-pasted across many places, every API change requires hunting down all copies.

**Not every snippet must run standalone.** Algorithmic sketches, pseudocode, or short excerpts should be clearly labeled. Danger arises when something is presented as a **copy-and-run example** that has actually never compiled.

### Three Layers of Automated Checks

| Layer | Catches Which Errors? | What It Misses |
| --- | --- | --- |
| **Markdown/link lint** | Broken links, Markdown syntax, missing headings or anchors. | Whether business formulas in prose are right. |
| **Compile/run code samples** | Imports, API signatures, data types, asserted sample outputs. | Behaviors outside the sample. |
| **Contract/integration tests** | Real responses, error codes, observed service/adapter data. | All combinations of production load, config, and versions. |

A healthy doc pipeline uses layers **proportional to risk**. Not every explanatory sentence needs a test, yet examples on key usage paths deserve regularly checked evidence.

## 8. Configuration and Operations: Accurate on Which Machine?

A doc saying "default timeout 2 seconds" may only hold locally. In deployment, environment overrides, profiles, Helm charts, or system properties can override values. Operators need to know **which config source wins** and which level actually takes effect.

Hypothetical example:

```yaml
shipping:
  timeout-ms: 2000
  cache-enabled: false
```

A production environment might set:

```text
SHIPPING_TIMEOUT_MS=5000
SHIPPING_CACHE_ENABLED=true
```

These are sample values; the framework or app must have specific config-binding rules for them to take effect. **Never infer solely from an environment variable's name that the software actually reads it.**

When verifying config documentation, distinguish:

1. **Code defaults** when no external config is set.
2. **Values defined in environment files**.
3. **Precedence order** among files, env vars, CLI flags, secret managers, or central config services.
4. **Effective value** after loading and resolution.
5. **Activation timing:** at startup, on config refresh, or after restart.

If docs say "changing timeout takes effect immediately" while the app reads it only at startup, that is behavioral drift. For sensitive data, **never print the entire effective config** just to verify: use selective observability, secret masking, and access control.

### Feature-Flag-Dependent Behavior

When `newShippingPolicy` is enabled, thresholds may differ from the legacy path. The same build can return two results by tenant or rollout cohort. A "stale docs" report must record:

- Running build/version.
- Environment and relevant configuration.
- Feature flag states at check time.
- Inputs and user/tenant context if permitted.
- Observed response/result with sensitive data redacted.

Without context, teams risk changing a doc that was accurate for v1 into one that is wrong for both v1 and v2.

## 9. Designing Early Detection Mechanisms When Code Changes

No tool fully parses natural language and proves every sentence accurate. Good systems **combine automated checks with accountable reviews**.

### Change-Signal Matrix

| Code Change | Documentation to Review | Detection Method |
| --- | --- | --- |
| Public method signature or return type. | Javadoc, usage examples, migration guide. | API diff, snippet compilation, PR review. |
| Boundary conditions, validation. | Input contracts, value tables, errors. | Unit/boundary tests, property tests. |
| HTTP path/status/schema. | OpenAPI, request/response samples, SDK guides. | Contract/schema diff, provider verification. |
| Added side effects or changed call order. | Side-effect descriptions, retry/idempotency. | Dependency review, integration tests. |
| Renamed/default/precedence config. | Deployment guides, runbooks. | Config tests, key linting, deployment checks. |
| Sync to async switch. | Completion, error, and consistency contracts. | API tests, event tests, doc review. |
| Changed performance thresholds or limits. | SLA/SLO, benchmark conditions, quotas. | Load tests and environment checks. |
| Removed features / version bump. | Changelog, deprecation/migration guides. | Compatibility checks, version matrix. |

### CI Pipeline Workflow

```mermaid
flowchart TD
    A["Pull request changes behavior"] --> B["Check API/config scope"]
    B --> C["Lint docs and check links"]
    C --> D["Compile / run key examples"]
    D --> E["Unit, boundary, contract tests"]
    E --> F{"Any drift or unclear conditions?"}
    F -->|No| G["Review contract and release"]
    F -->|Yes| H["Identify authoritative commitment"]
    H --> I["Fix code or docs/tests per decision"]
    I --> C
```

Depending on scale, steps can run in parallel with separate fast/slow suites. The goal is not infinite tests, but ensuring **every user-impacting change has a detection point and an accountable reviewer**.

### "Docs-as-Code" Helps Yet Does Not Guarantee Accuracy

Keeping docs near code, reviewing in the same PR, linting Markdown, checking links, and generating API descriptions from annotations reduce forgotten docs. Even so:

- Docs **generated from code** reflect code structure even when code violates committed requirements.
- Tests **written to match the implementation** can pass alongside wrong business descriptions.
- A comment placed beside a method can still go stale if nobody checks it when behavior shifts.

Thus, pair automated checks with independent expectation sources and semantic promise reviews.

## 10. Versions and Compatibility: Do Not Verify Against the Wrong Target

One service may serve API v1 and v2 concurrently. A Java library may keep an LTS branch with legacy behavior while newer versions evolved. Documentation written for v2 is not wrong just because you tested API v1.

When logging a discrepancy, include at minimum:

- App/module name and traceable **commit/build or version**.
- Doc path and doc version.
- Specific endpoint or class/method.
- Inputs, environment conditions, permissions, feature flags, and related data.
- Expectation from an authoritative contract source.
- Observed result, timestamp, and sanitized test/log evidence.

### Compatibility Changes Are Not Just "Tests Compile"

Renaming parameters in some APIs, changing return types, throwing new exceptions, or changing HTTP statuses can break consumers even when the provider runs fine. Semantic edits like "`> 500_000` instead of `>= 500_000`" leave every signature intact while breaking user contracts.

Conversely, adding an optional JSON field may be compatible with lenient consumers yet break strict clients configured to reject unknown fields. When changing APIs, check **supported consumers** and plan releases/migrations accordingly.

**Accurate documentation must state clear scope:** which version, which feature flags, and which behavior it was last updated to reflect. Avoid saying "currently" if readers cannot tell which build "currently" refers to.

## 11. Assessing Drift Severity

Not every wrong sentence shares the same priority. Evaluate:

| Factor | Assessment Question |
| --- | --- |
| **Business impact** | Does the drift cause wrong billing, permissions, data, or states? |
| **Likelihood** | Do users hit this branch often or only in rare edge events? |
| **User reach** | How many consumers or ops teams follow this documentation? |
| **Detectability** | Does drift fail loudly or return type-valid yet semantically wrong values? |
| **Transition cost** | Would fixing behavior break supported versions? |
| **Safety/security risk** | Could docs lead users to leak secrets, skip auth checks, or retry unsafely? |

A heading typo ranks lower than docs giving wrong auth guidance or mislabeling a transaction-creating `POST` as freely retryable. Yet a tiny wording slip can carry massive impact if it sits on a comparison operator, currency unit, or error code consumers rely on.

### Triage Process When Finding a "Mismatch"

1. **Reproduce:** capture exact inputs, versions, configs, and observed output.
2. **Confirm the promise:** which doc, which version, who owns the contract?
3. **Isolate cause:** stale docs, buggy implementation, different config, or provider/consumer version mismatch?
4. **Assess impact:** security, money, data, existing callers, and rollback feasibility.
5. **Decide action:** fix code, fix docs, add compatibility window, or adjust rollout steps.
6. **Turn evidence into tests:** add reproducible boundary/contract tests to prevent regression.
7. **Update linked artifacts:** Javadoc, examples, schemas, changelogs, runbooks, and consumer notices.

If docs **committed to behavior A** while new code returns B, do not blindly switch docs to B and close the issue. First establish whether changing to B is approved and releasable compatibly.

## 12. Avoid Turning Tests Into "False Evidence"

A test can pass without proving what its name claims. Example:

```java
@Test
void alwaysReturnsFreeShippingAboveThreshold() {
    assertEquals(0L, policy.shippingFeeMinor(600_000L));
}
```

The test name says "always", yet checks only one value. It misses bugs right at the threshold or at huge values if overflow occurs. Name tests accurately for observed scope and add boundary cases:

```java
@Test
void freeShippingIncludesTheThreshold() {
    assertEquals(0L, policy.shippingFeeMinor(500_000L));
}
```

For interval rules, **property-based testing** can check across valid domains:

```text
For all amount >= 500000:
    shippingFeeMinor(amount) == 0
For all 0 <= amount < 500000:
    shippingFeeMinor(amount) == 30000
```

Still, a property test sampling finitely many inputs is not a formal proof over all `long` values. It is only as strong as the correctness of the specified rule. Keep meaningful boundary cases as fixed tests; use property tests as an extra evidence layer.

### Watch Data and State When Verifying

A doc stating "reservations never exceed stock" cannot be proven solely by unit tests of a calculation helper. Check DB transactions and concurrent requests. Docs on retry/idempotency must test post-commit timeouts and resent requests, not just normal HTTP flows.

**Verification must happen at the right execution layer**: unit tests for pure rules, integration tests for transactions/integrations, contract tests for API boundaries, and load tests for performance guarantees. Never rely on one test type to substitute for all.

## 13. Common Mistakes

**"Whatever the code does is what docs must say."** Not necessarily. Code may violate approved requirements. Confirm the contract before changing promises.

**"Having Javadoc is enough."** Javadoc can still go stale; many drifts hide in side effects, error rules, and config, which compilers never verify against prose.

**"Green tests mean docs are right."** Tests can miss boundaries or be derived from buggy code. Link assertions to independent expectations and matching versions.

**"Generating OpenAPI from annotations eliminates review."** Auto-generation curbs structural drift, yet can faithfully document behavior that violates requirements or lacks business semantics.

**"README code examples don't need to run."** Examples presented as directly usable should compile/run when feasible; if pseudocode, label them clearly.

**"Production differs from local so docs are wrong."** Versions, profiles, flags, data, or config sources may differ. Specify which environment docs apply to.

**"More detail is always better."** Docs packed with implementation details rot quickly and mislead readers about what to rely on. Prioritize **public behavior and constraints consumers need**.

**"Only one page needs updating."** An API change can ripple across code samples, SDKs, schemas, migration guides, and runbooks. Know where the same contract is expressed.

**"Every drift is a breaking change."** Some drifts are merely stale examples while behavior stayed compatible; tiny shifts in types, units, or boundaries can break an entire business flow. Assess by consumer impact.

## 14. Checklist for Pull Requests Changing Behavior

Before approving a PR, walk through:

1. **Describe before/after behavior.** Which inputs, outputs, errors, side effects, or operational conditions changed?
2. **Identify affected parties.** Which public APIs, internal classes, runbooks, or specific consumers rely on that guarantee?
3. **Locate the expectation source.** Which approved requirement, contract, compatibility rule, or product decision authorizes the change?
4. **Review Javadoc and API docs.** Are parameters, results, exceptions, units, states, and examples still right?
5. **Review deployment guides.** Did config keys, defaults, flags, permissions, or startup prerequisites change?
6. **Add boundary and contract tests.** Verify new behavior, still-supported legacy cases, outputs, and side effects.
7. **Run/compile key examples.** Avoid copy-pasted snippets that no longer run.
8. **Check versioning and migration.** If breaking compatibility, plan deprecation, changelogs, or a new API version per policy.
9. **Verify in an appropriate environment.** Record config, data, feature flags, and provider versions when reporting results.
10. **Attach owners and evidence.** Note who verified docs and which tests/paths prove key promises.

Not every PR needs heavy steps like load tests. What matters is that **affected parts are verified proportionally to risk**, and behavior changes have someone accountable for matching docs.

## 15. Self-Check Questions

**Question 1.** Javadoc says free shipping from 500,000, code uses `basketMinor > 500_000`. What should be done first?

*Hint:* Reproduce at 500,000 and confirm the approved business rule. If 500,000 is inclusive, fix code and add tests; if policy changed, update docs/tests alongside a compatibility plan.

**Question 2.** A unit test uses mock responses matching the docs and passes. Does it prove the live HTTP provider satisfies the docs?

*Hint:* Not yet. Mocks only reflect consumer-side expectations. Adapter tests and provider contract verification or matching integration tests are needed.

**Question 3.** An API adds an optional JSON field `priceVersion` that does not affect existing consumers, yet a raw JSON-string snapshot test fails. Is this definitely a breaking change?

*Hint:* No. Check whether the contract allows additive fields and consumer parsers tolerate them. Overly strict snapshots can raise false alarms.

**Question 4.** README states a 2-second timeout, while production observes 5 seconds. Which sources must be checked before blaming the docs?

*Hint:* Code defaults, config files, env vars, flags, precedence order, and deployed version; also check whether the measurement actually measured the configured timeout.

**Question 5.** Why can flipping one boolean from `>=` to `>` matter more than a hundred-line refactor?

*Hint:* Boundary condition changes can break business commitments, whereas a refactor can preserve every observable behavior. Contract impact outweighs diff line count.

**Question 6.** A method previously only computed totals and now also calls `repository.save()`. Which docs and tests may need updates?

*Hint:* Side-effect docs, idempotency, transaction errors, API usage guides, and tests verifying writes; also decide whether this change is permissible under the existing contract.

**Question 7.** Why can't generating docs from code replace business review?

*Hint:* Tools can accurately reflect signatures and metadata, yet cannot verify approved money rules, completion timing, permissions, or compatibility constraints.

## Takeaways

- **Documentation drift** is the divergence between what docs promise and applied behavior/contracts; never assume code or docs are always right.
- Detect effectively by **turning prose into observable scenarios**, especially around boundaries, errors, data units, and side effects.
- **Javadoc, READMEs, API schemas, examples, configs, and runbooks** can all drift. Verification must sit at the right layer and version.
- **Docs-as-code, runnable tests, contract verification, and CI** reduce drift yet do not replace requirement confirmation and semantic promise reviews.
- When mismatches appear, **reproduce, confirm the contract, assess impact, fix the right source, and add regression tests**.

**Maintenance question:** "If a newcomer follows this documentation faithfully on a supported version, will they receive the exact outcomes, side effects, and error handling promised to them?"
