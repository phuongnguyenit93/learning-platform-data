# Incremental Remediation and Avoiding New Debt While Fixing

A Java system running for years can contain methods that simultaneously calculate prices, call the database, and send notifications; multiple APIs already have active consumers; some business rules still lack tests. The development team knows improvements are needed yet cannot halt all features to rewrite the entire system. Rushing to change everything at once risks massive regressions. Only patching quickly to ship new features causes the software to accumulate even more hard-to-understand, hard-to-change structures.

In the **Technical Debt** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson focuses on a practical strategy: **paying down technical debt in small, verifiable changes**, while **preventing new debt** during the fix itself. The ultimate goal is not shrinking line counts, but making source code **more reliable, understandable, and easy to change** while preserving the value of working software.

> Do not treat debt remediation as a one-time "clean sweep" and call it finished. Reduce risk slice by slice, protect active contracts, and hold new code to clear quality standards.

## 1. What Is Technical Debt and When Should It Be Paid?

**Technical debt** is a metaphor for technical decisions that make future development, bug fixing, or operations costlier than a better-suited design. Some debt is accepted intentionally to hit a schedule milestone, while other debt forms from limited understanding, shifting requirements, outdated dependencies, or uncleaned temporary workarounds.

Examples:

- Pricing rules are copied across multiple places, forcing every policy change to edit multiple files simultaneously.
- A service stores per-request data in a mutable field, making testing and concurrency harder.
- An API already has consumers yet lacks clear error contracts, timeouts, or versioning.
- An SQL query concatenates input strings instead of using parameters.
- A DB table holds two columns expressing the same fact and requires manual synchronization to stay consistent.
- Multiple modules lack tests at error-prone business thresholds.
- CI tooling has quality rules yet excludes critical modules.

Not all old code or unfamiliar styles are debt worth paying immediately. A rarely changed utility with zero bugs and a clear contract may have a **fix cost higher than its benefit**. Tie debt to **real impact**.

### 1.1. Principal, "Interest," and Risk

| Concept | Meaning When Applied to Software | Example |
| --- | --- | --- |
| **Debt item** | Decision or structure lowering quality | Fee calculation logic inside controller and batch |
| **Paydown cost** | Effort needed to improve, including verification and deployment | Extract rule, add tests, migrate callers |
| **Cost incurred over time** | Repeated work required by current structure | Every fee change edits three places |
| **Risk** | Likelihood and consequence of bugs or outages | Wrong fees cause financial loss or disputes |
| **Paydown value** | Ability to cut cost/risk or speed up innovation | Change one policy in one place, with boundary tests |

"Interest" is a **metaphor**, not an exact financial rate derivable from lines of code. When prioritizing, use observable data: bug counts, change duration, area edit frequency, rollback counts, root-cause diagnosis time, or unresolved warning status.

### 1.2. Pay Debt for Concrete Goals, Not Appearances

A change deserves priority when it removes a real obstacle, such as:

- Making an upcoming feature safer to add.
- Reducing duplicate edits of the same rule.
- Cutting bugs discovered in production.
- Narrowing blast radius when changes occur.
- Unblocking a stalled Java or library upgrade.
- Creating test seams for currently unobservable behavior.

**There is no rule saying "the more refactoring, the better."** Paying down debt also spends engineering budget and can introduce new risks if scoped too widely.

## 2. Why Remediate Incrementally?

**Incremental remediation** breaks a large problem into small changes with clear outputs that can be reviewed, tested, and deployed separately. Each step must preserve key system invariants and move the structure closer to the target.

### 2.1. "Big-Bang" Changes Create Multiple Risks at Once

Suppose a request seeks to improve the quoting workflow:

~~~text
Controller
  -> calculate price
  -> fetch customer data
  -> persist order
  -> call payment
  -> send notification
~~~

If a single pull request simultaneously alters:

1. DTO names and JSON schemas.
2. Shipping fee calculation logic.
3. Database storage format.
4. Payment gateway invocation mechanism.
5. Notification dispatch path.
6. Error handling and retry behavior.

then when tests fail, it is very hard to tell **which change broke behavior**. Rollback capability also drops because data is already written under the new schema, external APIs changed, and many steps are hard to undo.

### 2.2. A Good Slice Can Be Verified Independently

Example smaller improvement sequence:

~~~text
Current state + contract identification
       |
       v
Add characterization tests
       |
       v
Extract shipping fee policy as pure function
       |
       v
Migrate one caller group via adapter
       |
       v
Verify outputs, observe production
       |
       v
Migrate remaining caller groups
       |
       v
Delete legacy logic and temporary rules
~~~

Each step meets its own criteria without forcing all later steps to finish simultaneously. A slice need not be architecturally "sealed off," yet it should leave the system in a **state that can be understood and operated safely**.

### 2.3. When Must a Change Be Atomic?

Never arbitrarily split operations that **must stay consistent**. For example, moving a value between two tables may need a transaction or an intentional compatibility phase; splitting into two deploy commits without compatible read paths can break the system.

Principles:

- **Split along safely deployable units**.
- **Keep atomicity** wherever business rules or data demand it.
- If two components must change together, build a **compatibility layer** to split the transition into safe steps.
- Never call a change "small" just because the diff is short; one line changing API semantics can have a huge blast radius.

## 3. Select Debt to Address by Value and Risk

Before refactoring, know what the debt is blocking. A **debt register** or evidence-backed work list beats a backlog reading only "clean up code."

| Code Area | Observed Issue | Impact | Reasonable Priority |
| --- | --- | --- | --- |
| Duplicated pricing policy | Every threshold edit touches multiple sites | Wrong money if missed | High if policy changes frequently |
| Long controller | Hard to read yet stable, tested | Longer review time | Medium; improve when editing nearby |
| Bug ignoring thread interrupts | Tasks do not stop, hold resources | Operational impact | High if causing incidents |
| Inconsistent package naming | Mainly cosmetic impact | Low impact | Low if renaming causes huge diffs |
| Dependency with vulnerability matching deploy env | Real security risk | Potentially severe impact | Prioritize by impact severity |
| Missing tests for payment retry | Risk of duplicate side effects | Severe consequence | High even if code rarely changes |

### 3.1. Evaluation Prompts Before Taking On Work

Assess using these questions:

1. **Impact:** if a bug occurs, what do users and the system suffer?
2. **Change frequency:** is this area edited often or running steadily?
3. **Edit risk:** how many callers, protocols, and states exist?
4. **Sliceability:** can it be protected with tests and migrated gradually?
5. **Upcoming value:** do new features need this code area?
6. **Maintenance cost:** how long does it take to understand, edit, review, and troubleshoot?

If the team uses scores to order the backlog, clarify that they are **relative estimates**, not objective measurements of safety or exact saved hours.

### 3.2. Define Change Boundaries Before Writing Code

A good goal:

> "Extract shipping fee calculation from the controller, keep returned amounts and current JSON intact, add tests below/at/above both thresholds, leave payment protocol unchanged."

A vague goal:

> "Rewrite all of checkout for clean code."

A good goal states **boundaries**, **contracts to preserve**, and **success evidence**. It lets reviewers distinguish structural improvements from functional changes.

## 4. Start by Understanding and Protecting Current Behavior

Before editing debt-heavy code, determine **actual usage paths** and **results callers depend on**.

### 4.1. Characterization Tests: Recording What the System Currently Does

**Characterization tests** record existing code behavior, even when that behavior is messy or wrong relative to new expectations. They build a safety net when documentation is incomplete.

For example, a legacy API handles:

~~~java
public long legacyShippingFee(long subtotalVnd) {
    return subtotalVnd > 500_000L ? 0L : 30_000L;
}
~~~

If current business rules actually require **"from 500,000 VND and above,"** the **>** expression is a bug. A characterization test may record that the old system charges **30,000 VND** at exactly 500,000. Yet **never turn a known wrong result into a permanent rule**.

Separate two layers of evidence:

- **Current behavior:** what callers and data currently experience.
- **Target behavior:** what the business contract requires.

If the two differ, plan an **intentional bug fix**, with tests matching the new contract, impact analysis, and notices if needed. Strictly speaking, refactoring **preserves observable behavior**, whereas a bug fix is an authorized behavior change. They can ship closely, provided **the boundary is clearly marked**.

### 4.2. Write Tests Around Likely Change Points

For the shipping fee policy, useful cases include:

| Input | Purpose | Oracle per Example Contract |
| --- | --- | --- |
| Standard customer 499,999 VND | Below threshold | Fee 30,000 |
| Standard customer 500,000 VND | Exact threshold | Fee 0 |
| Standard customer 500,001 VND | Above threshold | Fee 0 |
| VIP 299,999 VND | Below VIP threshold | Fee 30,000 |
| VIP 300,000 VND | Exact VIP threshold | Fee 0 |
| Negative subtotal | Invalid input | Reject |
| Very large valid subtotal | No overflow from auxiliary logic | Result per defined rule |

Oracles must come from **verified business conditions**, not merely copying the old implementation's formula. If the contract is unclear, clarify with the business owner rather than assuming old code is truth.

### 4.3. Additional Boundaries to Watch

For code with I/O or side effects, watch:

- Types, order, and payloads of API responses.
- When errors are thrown, and whether they are wrapped or mapped to error codes.
- Does order commit happen before or after calling the payment gateway?
- Is there an idempotency key on retries?
- How many messages are emitted when one step fails?
- Does the DB hold legacy data incompatible with a new schema?
- Are clients or scheduled jobs still hitting a legacy entry point?

Tests cover only selected cases; for complex flows, combine **contract reviews**, **safely designed logging/metrics**, and **rollback plans**.

## 5. Java Example: Separating Calculation Rules from Orchestration

Suppose a sales service must calculate shipping fees before saving an order. Initially both responsibilities sit inside the same method.

### 5.1. Before Improvement: Logic Mixed with Side Effects

~~~java
public final class LegacyCheckoutService {
    private final OrderRepository orders;

    public LegacyCheckoutService(OrderRepository orders) {
        this.orders = orders;
    }

    public long createOrder(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long shippingFeeVnd = 30_000L;
        if ((vip && subtotalVnd >= 300_000L)
                || subtotalVnd >= 500_000L) {
            shippingFeeVnd = 0L;
        }

        long payableVnd =
                Math.addExact(subtotalVnd, shippingFeeVnd);
        orders.save(payableVnd);
        return payableVnd;
    }
}
~~~

**OrderRepository** is an assumed interface with **save(long)**; this snippet illustrates part of a service without detailing persistence contracts. If a batch job shares the same formula, the rule is easily duplicated. On every policy update, developers must understand both calculations and preserve DB write behavior.

### 5.2. First Slice: Extract Pure Functions, Keep Legacy API

File **ShippingPolicy.java**:

~~~java
public final class ShippingPolicy {
    private static final long VIP_FREE_FROM_VND = 300_000L;
    private static final long ALL_FREE_FROM_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private ShippingPolicy() {}

    public static long feeVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        boolean freeShipping =
                (vip && subtotalVnd >= VIP_FREE_FROM_VND)
                || subtotalVnd >= ALL_FREE_FROM_VND;
        return freeShipping ? 0L : STANDARD_FEE_VND;
    }

    public static long payableVnd(long subtotalVnd, boolean vip) {
        return Math.addExact(
                subtotalVnd, feeVnd(subtotalVnd, vip));
    }
}
~~~

The service keeps the **createOrder signature**, delegating the calculation:

~~~java
public final class CheckoutService {
    private final OrderRepository orders;

    public CheckoutService(OrderRepository orders) {
        this.orders = orders;
    }

    public long createOrder(long subtotalVnd, boolean vip) {
        long payableVnd =
                ShippingPolicy.payableVnd(subtotalVnd, vip);
        orders.save(payableVnd);
        return payableVnd;
    }
}
~~~

**Intentional changes in this slice**:

- Free-shipping formula moves to a **single owner**.
- Service preserves repository call path and return values under the stated rules.
- Rules can be tested independently without a DB.
- DTOs, DB tables, payment protocols, and public APIs remain untouched.

Even **structural** changes must guard behavior: if the old service actually differed from the target **ShippingPolicy**, handle the difference as an explicit **bug fix or business migration**. Never silently assume two versions are equivalent just because they look similar.

### 5.3. Second Slice: Migrate Other Callers to the Same Policy

Suppose a batch job calculates totals without saving orders yet. Instead of copying the formula, it can call:

~~~java
long previewPayableVnd =
        ShippingPolicy.payableVnd(subtotalVnd, vip);
~~~

Share **only policies that are genuinely identical**. If the batch processes orders under historical policies active when the order was placed, never blindly apply today's policy; use policy versioning or snapshotted contract data instead.

Do not merge two rules merely because both currently charge **30,000 VND**. Building a wrong abstraction can **create new debt** even as duplicated lines shrink.

### 5.4. Third Slice: Remove Legacy Code When Conditions Are Met

Before deleting legacy logic or APIs:

1. Have all scoped callers migrated to the new policy?
2. Are threshold behaviors and error paths tested?
3. Are external clients or scheduled jobs still calling the old API?
4. Does historical data require interpretation under old policy versions?
5. Can we roll back safely without restoring deleted structures?

If external callers cannot migrate yet, keep a **compatibility adapter** under the old name temporarily; add deprecation annotations and a clear removal schedule. An intentional, tracked adapter **differs** from a temporary class nobody owns cleaning up.

## 6. Test Every Slice, Not Only the Final Target

JUnit 5 example using the extracted **ShippingPolicy**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "true, 299999, 30000",
        "true, 300000, 0",
        "true, 300001, 0",
        "false, 499999, 30000",
        "false, 500000, 0",
        "false, 500001, 0"
    })
    void calculatesFeeAtBoundaries(
            boolean vip, long subtotalVnd,
            long expectedFeeVnd) {
        assertEquals(
                expectedFeeVnd,
                ShippingPolicy.feeVnd(subtotalVnd, vip));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ShippingPolicy.feeVnd(-1L, false));
    }

    @Test
    void handlesMaxSubtotalWithoutOverflowWhenShippingIsFree() {
        // Large order above free threshold: sum does not overflow.
        assertEquals(
                Long.MAX_VALUE,
                ShippingPolicy.payableVnd(Long.MAX_VALUE, false));
    }
}
~~~

The final test demonstrates **a very large valid input along the zero-fee branch**. The name **handlesMaxSubtotalWithoutOverflowWhenShippingIsFree** accurately describes what is verified; never name a test "detects overflow" if it only asserts a valid output.

A test genuinely proving overflow detection needs inputs whose sum cannot fit in a **long**. Under this policy, with non-negative subtotals and fees of only 0 or 30,000, the 30,000 fee applies only below 500,000, so **no valid input can overflow when adding the fee**. Never invent a fake "overflow case" just to tick a checklist.

**JUnit 5 and Jupiter Params** are not built into the JDK; declare appropriate dependencies in a real project. This example supplies test evidence for the **calculation policy**, without proving the service persists orders transactionally.

## 7. Database Transitions via Expand–Migrate–Contract

A common debt is an old DB schema with ambiguous column names, missing constraints, or outdated structure. Altering the schema directly can break older application versions if running nodes, scheduled jobs, or rollbacks still exist.

**Expand–migrate–contract** splits a schema change into phases able to operate side by side during transition:

1. **Expand:** add the new structure while keeping the old structure working.
2. **Migrate:** gradually transition data and readers/writers to the new structure.
3. **Contract:** delete the old structure only when zero users remain and safety evidence is sufficient.

### 7.1. Example: Renaming a Column

Suppose table **orders** has column **total** lacking units, and the new design wants **total_vnd**. Assuming all existing values are integer VND by contract, plan as follows:

| Phase | Schema | Application | Exit Criteria |
| --- | --- | --- | --- |
| Current state | **total** | Reads/writes total | Snapshot of data and active clients exists |
| Expand | Add nullable **total_vnd** during transition | Old app still uses total | Schema extension does not break old app |
| Migrate data | Both columns exist | Backfill from total to total_vnd | Data reconciled with zero omissions |
| Switch writes | Both columns exist | Compatible write mechanism keeping data consistent per plan | No divergence from co-running app versions |
| Switch reads | Both columns exist | New app prefers verified data in new column | Reads stay accurate during rolling deploys |
| Contract | Drop total when safe | Reads/writes only total_vnd | Zero versions or jobs depend on old column |

**Never treat this table as copy-paste SQL**: every DBMS has distinct DDL locking, replication, migration transactions, and deployment mechanics. Verify real statements against your actual schema and DB version.

### 7.2. Backfill Must Not Lose Concurrent Updates

If backfill runs while the app writes, an update may arrive right after a row was backfilled. Simply copying once and flipping reads can leave **total_vnd** stale.

Therefore, design a consistency mechanism, such as:

- Compatible dual writes to both columns **within the same DB transaction** when applicable.
- Controlled triggers or data-layer transformation where architecture allows.
- Idempotent repeatable backfill paired with reconciliation and update tracking.
- Migrating all writers before treating the new column as the single source of truth.

**Dual write** is not automatically safe: writing to two separate systems can succeed on one and fail on the other. In that case, factor in outbox, idempotency, retries, and business reconciliation. Never "split" into non-atomic writes and assume consistency holds.

### 7.3. Timing Column Removal Is a Risk Decision

Drop **total** only after confirming:

- No older application versions still read/write that column.
- Scheduled jobs, reports, scripts, and integrations have migrated.
- Backfill and data reconciliation passed criteria.
- A recovery plan exists if deployment fails, even post-schema change.
- New constraints are verified against all existing data.

A migration finished in code yet keeping the old column forever turns a **temporary compatibility layer into new debt**. Record an owner and cleanup conditions.

## 8. Evolving APIs Gradually Instead of Breaking Contracts

Technical debt also lives in **legacy APIs that poorly express meaning**, such as returning **null** instead of clear result types or method names omitting units. Yet changing a public API abruptly breaks existing callers.

### 8.1. Add New APIs, Keep Adapters Intentionally

Suppose replacing **getShipFee** with **shippingFeeVnd**. If the fee contract stays unchanged:

~~~java
public final class ShippingFacade {
    public long shippingFeeVnd(
            long subtotalVnd, boolean vip) {
        return ShippingPolicy.feeVnd(subtotalVnd, vip);
    }

    /**
     * Kept temporarily for clients of the legacy API.
     * New callers should use shippingFeeVnd.
     */
    @Deprecated(since = "2.0", forRemoval = false)
    public long getShipFee(long subtotalVnd, boolean vip) {
        return shippingFeeVnd(subtotalVnd, vip);
    }
}
~~~

This illustrates a **naming adapter**. If the old API had a different rule, never forward like this to silently alter old behavior without versioning, data, and compatibility plans.

Gradual transition steps:

1. Publish the new method and clear contract.
2. Keep the old entry point as an adapter.
3. Migrate internal callers; add contract tests for both entry points.
4. Observe external callers using appropriate telemetry without collecting sensitive data.
5. Announce deprecation timeline or continued support per versioning policy.
6. Remove the adapter only when compatibility conditions truly allow.

**Never name an adapter "temporary" with no exit plan.** It is a real transition mechanism only with an owner, completion criteria, and usage checks.

### 8.2. Incremental Change with the Strangler Pattern

For a large module, place an orchestration or adapter layer at the boundary to route **one group of capabilities** to the new implementation:

~~~text
Client
  |
  v
Stable API / routing boundary
  |                      |
  +--> Legacy checkout   +--> New checkout component
          |                       |
          +---- shared contracts -+
~~~

This is commonly called the **strangler pattern**: new code gradually replaces pieces of old responsibilities. Data contracts, errors, idempotency, and side effects must be defined at the boundary. **Do not route only new flows to new code while forgetting historical data or client rollbacks.**

A sensible path often migrates **read-only capabilities** or **pure calculation rules** first, since they are easier to observe and revert than multi-system write workflows. Migrate side-effecting steps once evidence holds.

### 8.3. Feature Flags Aid Rollout, Yet Become Debt If Left Uncleaned

A **feature flag** can select between old and new implementations:

~~~java
public final class QuoteRouter {
    private final QuoteEngine legacy;
    private final QuoteEngine replacement;
    private final boolean useReplacement;

    public QuoteRouter(
            QuoteEngine legacy,
            QuoteEngine replacement,
            boolean useReplacement) {
        this.legacy = legacy;
        this.replacement = replacement;
        this.useReplacement = useReplacement;
    }

    public Quote calculate(QuoteRequest request) {
        return useReplacement
                ? replacement.calculate(request)
                : legacy.calculate(request);
    }
}
~~~

Here, **QuoteEngine**, **Quote**, and **QuoteRequest** are hypothetical domain types; the goal is showing the routing point. The flag is captured when constructing the router, so this snippet **does not** support dynamic runtime toggling on its own.

Flags enable cohort rollouts and traffic rollback **if both branches are compatible**. Still, clarify:

- **Who owns the flag** and who may toggle it?
- When enabled, can newly written data be read by the legacy path?
- Are errors, latency, and business diffs monitored per branch?
- When are the flag and legacy code deleted?
- How many flag combinations with other features need testing?

**Flipping a flag off does not undo written data or external side effects.** For charging, emails, or DB writes, never confuse flag rollback with transactional rollback.

### 8.4. Shadow Comparison Must Avoid Duplicate Side Effects

To compare two algorithms, run both on identical inputs **if they are pure calculations or safely designed read-only paths**, then compare outputs:

~~~java
long oldFee = legacyFeePolicy.feeVnd(subtotalVnd, vip);
long newFee = ShippingPolicy.feeVnd(subtotalVnd, vip);

if (oldFee != newFee) {
    recordDifferenceWithoutSensitiveData();
}
~~~

**legacyFeePolicy** and **recordDifferenceWithoutSensitiveData** are illustrative components. Mismatches may be bugs in the new version, or intentional approved business updates.

**Never** shadow-execute operations that **write DBs, charge money, or send notifications** across both branches to compare: that causes side effects twice. For write paths, design side-effect-free shadow modes or use isolated test data and environments.

## 9. Preventing New Debt While Fixing: "Stop the Bleed"

A team can pay old debt nonstop while total debt still climbs if new changes keep copying logic, adding coupling, or inserting hard-to-reverse shortcuts. Thus, debt remediation must include **controlling new debt**.

### 9.1. Definition of Done for Touched Areas

Sample completion standards scaled to risk:

- New code has clear **naming, ownership scope, and contracts**.
- Do not add **another copy of a business rule** where a suitable owner already exists.
- Include **boundary and error tests** for new or modified behavior.
- Never take shortcuts **skipping input validation, authorization, or parameterized SQL**.
- Never store **per-request state** in shared services without explicit reason and concurrency safety.
- Address **timeout, retry, cancellation, and cleanup** paths whenever I/O exists.
- Resolve key CI warnings or document exceptions with rationale.
- When introducing flags, adapters, or temporary structures, assign **removal criteria and an owner**.
- API/schema edits include **compatibility plans** and rollout observability.

These are quality criteria for the **relevant code**, not a demand to clear every legacy warning in the entire repo before merging a small fix.

### 9.2. "No New Debt" Does Not Mean Forbidding All Trade-Offs

Sometimes a team must accept a temporary workaround during a severe outage. What matters is making the **decision visible and accountable**:

~~~text
Decision: Keep legacy adapter for one more release.
Reason: External clients have not finished migrating.
Risk: Both entry points must stay consistent in outputs.
Mitigation: Contract tests + deprecation warnings.
Owner: API maintaining team.
Removal condition: Legacy clients migrated per support schedule.
~~~

This note is a decision template, not a real work log. A **TODO lacking context, owner, or completion criteria** easily gets forgotten and becomes unmanaged new debt.

### 9.3. The "Leave Touched Code Better" Principle

When editing an area for a new feature, take small opportunities to:

- Rename an unclear variable.
- Extract a small, tested rule.
- Add a test for a newly spotted edge case.
- Remove a dead path confirmed to have zero callers.
- Turn an intermediate field into a local variable if behavior stays identical.

Never turn **every business PR into an architectural overhaul**. Cleanup should relate directly to the change and stay clear to reviewers. Larger improvements belong in separate slices or dedicated tasks.

### 9.4. Scoped Quality Gates and Transparent Baselines

In codebases with many legacy warnings, use a baseline and apply stricter rules to **new code**. Still:

- **"Zero new warnings"** does not mean zero old warnings remain.
- Scanners must inspect the right **modules, source sets, and artifacts**; never "pass" by excluding problem paths.
- Suppressions need **rationale, narrow scope, and review conditions**.
- Coverage rates or warning counts do not replace test oracles and contract reviews.
- A green quality gate does not prove feature flags, migrations, or runtime behavior are safe.

The gate's purpose is **preventing recurring risks from slipping through**, not polishing dashboards by turning off rules.

## 10. Incremental Verification, Deployment, and Feedback

Each slice only helps if it answers **"what improved and did anything break?"** Local testing is necessary yet insufficient for changes touching integrations and deployments.

### 10.1. Complementary Evidence Layers

| Evidence Layer | Question | Limitations |
| --- | --- | --- |
| Characterization test | Is legacy behavior captured on representative cases? | May also capture old bugs |
| Contract-based unit test | Do new rules pass normal/boundary/error cases? | Does not prove real I/O |
| Contract test | Do old/new APIs honor caller protocols? | Does not cover every client |
| Integration test | Do DB, messaging, transactions, and rollbacks interact properly? | Test environments may differ from production |
| Migration verification | Are old/new data reconciled without loss? | Needs ongoing monitoring during rolling deploys |
| Canary / observed rollout | Are error rates, latency, and side effects stable in pilot cohort? | Early cohorts may not represent full traffic |
| Review and static analysis | Any structural flaws, security risks, or missed scopes? | Does not substitute for runtime behavior |

Pick evidence by **change type**. For pure functions, unit tests and review may suffice for a small slice. For schemas, permissions, or payments, include integration, ops checks, and incident plans.

### 10.2. Risk-Based Rollout

A possible rollout path:

~~~text
Add tests + new structure
        |
        v
Merge and run CI
        |
        v
Deploy without shifting traffic
        |
        v
Enable for suitable small cohort
        |
        v
Monitor and compare
        |
        +---- Errors exceed threshold ---> halt rollout, investigate,
        |                                  roll back if safe
        |
        v
Expand traffic
        |
        v
Stabilize, clean up old flags/adapters
~~~

Not every application has canary or feature-flag infrastructure. This flow is **one option**, not a mandatory technical requirement.

### 10.3. Tie Metrics to the Goal

If the goal is cutting shipping fee bugs, relevant metrics include:

- Confirmed fee calculation bugs per release version.
- Mismatches between old and new policies across reconciled valid inputs.
- Remaining formula copies and unmigrated callers.
- Time to implement the next policy change.
- Rollback or hotfix rates in that code area.

If the goal is lowering schema risk, different metrics fit:

- Unbackfilled or unreconciled record counts.
- Active legacy writers/readers remaining.
- Data conflicts or reprocessed events.
- Migration duration and DB load impact.

**Never fabricate improvement numbers.** Record baseline data before changing if available; afterward you have grounds for comparison. A shorter PR does not prove lower maintenance time by itself.

### 10.4. Rollback Must Account for Data and Side Effects

A code revert button is not a complete recovery plan if:

- The new schema already dropped columns old code requires.
- Data was written in a format old code cannot read.
- APIs already sent messages or charged money externally.
- New software created records under different business rules.

Therefore, **verify backward compatibility during transitions**, prepare data recovery plans if appropriate, and establish reconciliation for irreversible side effects. For steps unsafe to revert, prefer **controlled fix-forward** rather than claiming rollback is always possible.

## 11. Ways of "Paying Debt" That Easily Create More Debt

### 11.1. Full Rewrites Because Old Code Looks Ugly

A complete rewrite risks losing undocumented behaviors: historical data rules, error ordering, compatibility constraints, or incident workarounds. Without boundaries, roadmaps, and evidence, "wiping out old debt" can yield **a new system that is even less tested and harder to deploy**.

**Better approach:** pinpoint what truly blocks work, slice by deployability, keep boundary adapters, and cross-check behavior. A major rewrite can still be right for reasons like EOL platforms, yet manage it as a **risky replacement project**, not routine refactoring.

### 11.2. Merging All Duplicate Code into One Helper

Two similar formulas do not always belong to one rule. If retail and partner policies have **independent reasons to change**, merging them solely to delete three repeated lines creates unwanted coupling.

**Better approach:** identify the **business source of truth**. Share only when parties truly obey one contract; otherwise keep two clearly named rules with separate tests.

### 11.3. Adding Abstractions Without Migrating Anyone

A shiny `NewCheckoutService` with zero real call paths, missing transition tests, and no plan to delete old code only adds concepts maintainers must understand.

**Better approach:** every slice should deliver a concrete result—migrating one caller, adding an oracle, or consolidating part of a rule. Avoid leaving two implementations coexisting indefinitely.

### 11.4. Hiding Debt Behind Suppressions or Permanent Flags

Module-wide warning suppressions or unremoved feature flags make reports greener while raising reasoning costs because:

- Readers cannot tell which rule remains active.
- Every edit must check multiple active branches.
- Legacy code stays bundled and turns into poorly tested paths.
- Test matrices explode across config combinations.

**Better approach:** scope suppressions narrowly where justified, record owners and removal triggers, and clean up once rollouts stabilize.

### 11.5. Refactoring and Changing Business Logic Together Without Separating

Extracting `ShippingPolicy` while simultaneously altering thresholds means a red test could stem from a refactor bug or the new rule. Reviewers struggle to tell what must stay identical vs. change.

**Better approach:** split into two commits or two PRs when possible:

1. **Behavior-preserving** restructuring backed by characterization/contract tests.
2. Rule update per new requirement with updated test oracles.

When physical splitting is impractical, highlight an **approved behavior-diff table**, data needing migration, and rationale.

### 11.6. "Quick Fixes" with No End Date

A workaround may be right during an outage, yet becomes unmanaged debt without an owner, replacement conditions, or decision log.

**Better approach:** allow bounded trade-offs, recording **why needed, residual risks, mitigations, who watches, and when to review**. Do not judge quality by TODO counts; what matters is managing backlog items by impact.

## 12. Sample Sliced Plan for Fixing a Debt Item

Suppose a quoting service shows three symptoms:

- Fee formula is copied across controller and batch.
- One version uses **> 500,000** while the confirmed contract specifies **>= 500,000**.
- Service writes to DB before validating all inputs.

Do not lump all three into one "shipping fee refactor" task. Plan as:

| Slice | Contents | Completion Evidence | Intentionally Deferred |
| --- | --- | --- | --- |
| **A — Clarify contracts** | Confirm thresholds, units, error data, and call paths | Test-case table and consumer list | No logic or schema edits yet |
| **B — Protect current state** | Add tests recording legacy behavior, including known mismatches | Clearly labeled characterization tests | Not declaring legacy code business-correct |
| **C — Extract policy** | Create ShippingPolicy, keep API and side-effect ordering | Unit + contract tests on call paths | Threshold unchanged in this step |
| **D — Fix threshold** | Switch **>** to **>=** per business decision | Tests at 499,999, 500,000, 500,001 | Not rewriting all of checkout |
| **E — Migrate callers** | Controller and batch adopt fitting policy | Integration/contract tests; historical data check | Keep old API while consumers remain |
| **F — Clean temporary structures** | Delete duplicates, expired adapters/flags | Zero remaining consumers; rollback assessed | Do not expand into other modules' overhaul |

If a slice is too big to understand or verify alone, split further by **call path**, **sub-policy**, or **compatibility phase**, never breaking atomicity on data writes.

### 12.1. Acceptance Criteria Should Be Measurable

A strong slice states criteria like:

~~~text
Slice: Extract ShippingPolicy

Keep unchanged:
  - createOrder API signature.
  - VND units and parameter semantics.
  - Current confirmed fee rules.
  - DB write ordering and error responses.

Change:
  - Single owner for fee calculation formula.

Verify:
  - Unit tests for both thresholds and negative subtotals.
  - Service test ensuring repository is called once on success.
  - Repository never called if validation or calculation fails pre-save.

Out of scope:
  - JSON API, DB schema, and payment protocol changes.

Exit criteria:
  - Consumers inventoried with migration schedule.
~~~

This is a **work design template**, not results from a specific project run. In real changes, anchor criteria in actual contracts and testability.

### 12.2. Balancing Feature Velocity and Debt Paydown

No fixed time split fits every team. Organize via:

- Folding small cleanups into items already modifying that code area.
- Allocating explicit work for high-risk debt hard to tie to features.
- Fixing structural hurdles ahead of extending an error-prone path.
- Tracking known deferred debt with clear priority rationale and ownership.

What matters is **never letting preventive improvements stay permanently pushed off the schedule**, while avoiding halting user value for low-impact cosmetic tweaks.

## 13. Review Checklist: Paying Down Debt or Moving It Elsewhere?

When reviewing a pull request pitched as "technical debt reduction," verify:

1. **Is the problem stated concretely?** Is there evidence of cost, bugs, or risk beyond "bad code"?
2. **Are preserved contracts clear?** APIs, schemas, exceptions, side effects, and execution order documented?
3. **Is the slice safely deployable?** If work stops here, does the system still honor its contracts?
4. **Is there a data transition path?** Backfills, old/new writers, and rollback readiness considered?
5. **Does refactoring alter behavior?** Which diffs are approved bug fixes vs. regressions?
6. **Are tests aligned with risks?** Boundaries, errors, compatibility, integration, and concurrency covered appropriately?
7. **Were unowned abstractions added?** Does new logic sit in the right responsible place?
8. **Any new temporary debt?** Do flags, adapters, dual writes, suppressions, or TODOs have owners and removal criteria?
9. **Does the pipeline scan new code?** Quality gates passed genuinely, not via exclusions or disabled rules.
10. **Is the change observable?** Can rollout outcomes, stops, and incidents be inspected?
11. **Are docs updated?** Contracts, examples, migration plans, and transition status remain accurate?
12. **Where did debt actually drop?** Did a dependency, edit count, invalid state, diagnosis time, or material risk decrease?

**Summary question:** "If someone else modifies this area next month, will they understand fewer exceptions, edit fewer places, or be less likely to cause bugs?" If the answer is unclear, re-check whether the PR merely **relocated complexity**.

## 14. Practice Scenario

An ordering system has these characteristics:

~~~text
CheckoutController
  - calculates discounts and shipping fees itself
  - calls PaymentGateway
  - updates order status

OrderBatch
  - copies fee formula but with a different threshold

Database
  - total column omits units
  - needs rename to total_vnd

API
  - many legacy clients call createOrder(...)

CI
  - has unit tests for controller
  - lacks payment retry and migration tests
~~~

The team proposes one huge PR: change the API, alter the schema, rewrite the controller, make payments async, delete the old batch, and update the fee formula. They argue doing it together will "clear all debt at once."

### 14.1. Questions

1. Name at least **four categories of risk** if shipping the whole proposal in one PR.
2. Which behaviors and paths need **characterization or contract tests** before changing?
3. If the batch threshold differs from the controller, how do you tell a **logic-duplication bug** from **two independent policies**?
4. Sequence policy extraction, caller migration, schema expansion, backfill, read/write cutover, and cleanup into safe slices.
5. If the payment gateway succeeds while the server loses the response, what protections are needed before adding retries?
6. How can feature flags help rollout, and why must you avoid parallel-running two charge commands just to compare?
7. After launching in production, which **metrics** show debt paydown truly reduced risk?
8. For every temporary class/flag/column created during transition, what **removal criteria** should be recorded?

### 14.2. Reference Hints

- Risks include **breaking APIs**, **data loss or skew during migration**, **unnoticed business behavior shifts**, **duplicate payment side effects**, **hard rollbacks**, and **hard root-cause isolation**.
- Confirm contracts for shipping fees, discounts, currencies, state update order, and error behavior beforehand.
- Differing thresholds are a bug only if **business requires one shared policy**. Never erase unexplained differences by forcing both onto one shared helper.
- Extract and test policies first, migrate controller/batch incrementally per contract, then execute **expand–migrate–contract** for the DB with consistency and reconciliation controls.
- Payment retries require **idempotency** contracts, indeterminate-result handling, and reconciliation. Never invoke two side-effecting branches concurrently just for comparison.
- Identify legacy consumers before dropping APIs/columns, and monitor error rates, latency, data discrepancies, migration progress, and anomalies during rollout.
- Flags, adapters, legacy columns, and comparison logic need **owners, cleanup triggers, and removal evidence**, preventing transition plans from leaving layered new debt.

## 15. Takeaways

- **Incremental technical debt paydown** splits work into small slices with clear contracts and evidence, rather than splitting one big PR arbitrarily.
- **Characterization tests** capture current behavior; **contract tests** verify target behavior. Never accidentally lock in old bugs or call business changes behavior-preserving refactors.
- In Java code, prioritize separating **pure rules** from orchestration and side effects, migrating callers gradually via adapters or stable boundaries.
- For data and APIs, apply proper **compatibility, migration, rollout, and rollback/fix-forward** strategies; never delete legacy structures while dependents remain.
- To **prevent new debt**, govern flags, adapters, suppressions, workarounds, and compatibility layers with explicit scope, owners, and exit conditions.
- Paydown value shows up in **lower risk, fewer edit sites, and safer changeability**, not merely line counts, warning counts, or the feeling of "clean code."
