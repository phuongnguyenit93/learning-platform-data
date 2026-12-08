# Business Impact Test

This lesson belongs to the **Security Testing** chapter of the Business Logic Security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on proving what consequences an abuse path can cause to money, entitlements, approval workflows, data, and operational processes.

A request returning HTTP `200` does not prove the business lost money. A request returning HTTP `403` does not prove no improper impact occurred beforehand. A **business impact test** must connect technical behavior to observable business outcomes: extra funds refunded, unapproved orders fulfilled, unauthorized privileges granted, or cross-tenant data exposed.

After this lesson, you should be able to:

- Turn a logic suspicion into a testable impact hypothesis.
- Identify invariants, baseline expected state, and independent sources of evidence.
- Measure the delta between the valid outcome and the outcome under abuse.
- Distinguish observed impact, confirmed scope, and conditional estimates.
- Write contract tests in Java for refund impact and retries.
- Situate results in the context of transactions, idempotency, asynchronous processing, and concurrency.
- Produce reports clear enough to prioritize fixes and define fix verification criteria.

## 1. What Question Does a Business Impact Test Answer?

In this lesson, the term refers to a security test design approach: **executing controlled abuse scenarios and inspecting consequences against the business contract**.

The chain of reasoning requires:

```text
Weakness or hypothesis
    -> action an actor can perform
    -> bypassed business rule
    -> data change or effect
    -> consequence to business operations
```

For example:

```text
Idempotency is not properly enforced
    -> resend the same refund request
    -> the same operation executes a second time
    -> provider records two refunds instead of one
    -> causes out-of-contract disbursement and reconciliation work
```

Proving only that two success responses occurred leaves the reasoning chain short of the final impact. Stating only "large losses are possible" without data or conditions is insufficient for evaluation.

### 1.1. Technical impact vs. business impact

| Technical Observation | Business Question to Answer |
|---|---|
| A price field was altered | Did the server use that price to create a payment obligation or fulfill the order? |
| Actor called an approval endpoint | Was the approval decision persisted and did it enable the next step? |
| Request was processed twice | Were extra entitlements, charges/payouts, or order fulfillments created? |
| Another tenant's object ID was read | Did the response contain restricted data or only public metadata? |
| Two transactions both reported success | Did both commit and create effects exceeding limits? |
| An operation returned an error | Before failing, were any events or external effects emitted? |

OWASP distinguishes technical impact from business impact and emphasizes that evaluation must tie to organizational context. Factors such as financial loss, reputation, and data sensitivity do not carry identical weight in every business. [OWASP Risk Rating Methodology](https://community.owasp.org/OWASP_Risk_Rating_Methodology).

### 1.2. Not every impact needs to be converted into money

Important consequences can include:

- Loss of separation between creator and approver.
- Granting service usage outside contract.
- Altering beneficiaries or payment-routing data.
- Cross-tenant data exposure.
- Reserving or consuming resources beyond quotas.
- Corrupting ledgers, reports, or reconciliation data.
- Increasing manual handling and customer disputes.
- Disrupting a critical business workflow.

Do not arbitrarily convert every exposed record or erroneous approval into a fixed monetary figure. Report the count of affected objects, data categories, privilege levels, and impacted workflows first before business owners evaluate further.

## 2. Starting from Invariants and Impact Hypotheses

### 2.1. Writing what must be protected

Example invariants:

```text
Total successful refunds do not exceed captured funds per contract.
The same refund operation creates no additional impact on retry.
Only a user authorized on the exact object may approve.
An order without valid approval is not fulfilled.
Fulfillment amount must match authoritative server-side data.
Tenant A actor cannot read or modify Tenant B's private data.
```

Rules must reflect the specific domain. If the business allows goodwill credits exceeding captured value, those require their own business type and authority; do not blindly apply standard refund invariants to every payout type.

### 2.2. Turning suspicions into measurable hypotheses

Statement template:

```text
Given actor and object under condition C,
when executing sequence A,
if the control is bypassed, change E is observed,
leading to business impact I.
```

Example:

```text
Given a customer owning a paid order,
when resending the same 300,000 VND refund request with the same idempotency key,
if the system double-processes it, an extra successful refund appears,
raising total new refunds from 300,000 to 600,000 VND.
```

This statement pins down actor, preconditions, actions, observation source, and impact metric. It can be falsified by testing rather than remaining a vague remark.

### 2.3. Table linking rules to impacts

| Code | Rule | Test Scenario | Impact to Observe |
|---|---|---|---|
| BI-01 | Fulfillment price is server-determined | Lower client-sent price fields | Order/benefit fulfilled for insufficient payment |
| BI-02 | Approval by right person on right data | Self-approve or use stale approval | Unauthorized commitment or order fulfillment |
| BI-03 | Object- and tenant-level permissions | Swap object identifier | Read/modify out-of-scope data |
| BI-04 | Retries create no new impact | Resend the same operation | Extra refund, entitlement, or fulfillment event |
| BI-05 | Aggregate limits not exceeded | Two requests race for remaining balance | Amount, quantity, or resource exceeds limit |
| BI-06 | Errors leave no out-of-contract partial state | Fault between processing steps | State and effects become inconsistent |

## 3. Determining Expected Outcomes and Evidence Sources

### 3.1. Oracles must be independent of the decision under test

An oracle is the ground truth for determining correctness. You can use:

- Agreed business contract.
- Authoritative server-generated prices or quotes.
- State-transition tables and object-level permissions.
- Captured, refunded, and remaining-limit data.
- Transaction results from a provider sandbox.
- Ledgers or successful effect records queried within test scope.

Never rely solely on the suspect response to confirm the fulfilled amount. Nor should you call the suspect buggy production calculation function to generate expected values.

### 3.2. Capturing before and after state

A snapshot for refunds might include:

```text
orderId
tenantId
capturedMinor
recordedRefundedMinor
successfulRefundOperations
providerRefundedMinor
successfulProviderRefunds
postedRefundOperations
```

Fields represent distinct layers:

- `recordedRefundedMinor`: how much the application system recorded as refunded.
- `providerRefundedMinor`: how much the provider observation source recorded as completed.
- `successfulRefundOperations`: count of completed business refund operations.
- `postedRefundOperations`: count of refund operations posted to the ledger per test definition.

Do not equate raw message counts, function call counts, and successful effect counts as the same metric. A message may be redelivered multiple times yet create only one business effect.

### 3.3. Evidence must correlate across layers

Linking identifiers can be used:

```text
testRunId
    -> orderId
    -> businessOperationId
    -> payment/refund reference
    -> ledger posting reference
    -> event correlation
```

The goal is proving the facts belong to the same scenario. If total refunds rise on a global dashboard without isolating the tested order from other flows, you lack sufficient grounds to attribute that change to the test request.

Observed data should include timestamps, success/failure status, and actor/tenant scope. Unnecessary tokens, secrets, and sensitive data must be stripped from evidence.

## 4. Designing the Environment and Test Boundaries

An impact test should be built in an observable, recoverable environment:

- Use synthetic accounts, tenants, and objects.
- Use a sandbox or appropriate integration adapter for transactions.
- Fix invocation counts, object counts, and test values.
- Identify accompanying side effects such as shipping, license issuance, emails, or reward points.
- Preserve data prior to cleanup for reconciliation.
- Rebuild a clean environment for the next run.

For example, a replay check needs only one valid operation and one retry to evaluate the initial hypothesis. There is no need to flood thousands of requests once duplicate-effect evidence is established.

OWASP guides that testing payment functionality must examine payment flows, transaction data, and actual impact; the guide also mentions using provider test credentials and managing orders generated during testing. [OWASP WSTG: Payment Functionality](https://wstg.owasp.org/latest/14-Business_Logic/10-Payment_Functionality/).

When tests use fakes, clearly state what the fake proves. A fake counting two calls only proves the application sent two commands through that port; it does not prove a real provider would execute two payouts in production.

## 5. Process for Executing a Business Impact Test

### Step 1: Lock down contract and preconditions

Record actor, permissions, tenant, initial state, monetary data, and relevant policies. If testing idempotency, define key scope, operation contents, and expected replay behavior.

### Step 2: Run the valid flow as a control

Confirm the environment executes exactly one valid operation. The control prevents false conclusions when the sandbox, adapter, or fixture is already broken.

### Step 3: Save initial snapshot

Read data from authoritative sources for each layer required for conclusions. Confirm initial state is stable with no leftover jobs capable of altering results.

### Step 4: Execute exactly one abuse variant

Change only the factor under investigation when possible: key, actor, object ID, price, version, or step order. Keep all other conditions valid to know why it was blocked or allowed.

### Step 5: Observe up to defined processing boundaries

For asynchronous work, track job states, outbox/consumers, or sandbox transactions. Do not simply sleep a fixed duration and assume all effects finished.

If the timeout expires before a conclusive state is reached, mark the result inconclusive. A timeout neither proves safety nor proves business impact.

### Step 6: Compare state and effects

Calculate the delta between actual outcomes and contractual outcomes. Check application records, external effects, and objects that must not change.

### Step 7: Confirm reproducibility in a small scope

Use a fresh fixture to rule out leftover data or colliding identifiers. Execute only as many times as planned. Report reproduction rate as an observation of the test configuration, not as an exploitation probability in production.

### Step 8: Report, store evidence, and restore test data

Keep concise traces, snapshots, and effects before cleanup. Distinguish test-environment rollback from the reversibility of real-world business impact.

## 6. Case Study: Refund Retry Causing Duplicate Disbursement

### 6.1. Illustrative contract

Suppose a system has these rules:

- An order captured 1,000,000 VND.
- Prior to the test, 600,000 VND was already refunded.
- A new 300,000 VND refund request is valid since 400,000 VND remains.
- Resending the same request, same scope, and same key must return the existing outcome.
- Retries must not create a new refund, ledger posting, or business operation.
- Standard total refunds must not exceed the captured amount.

Numbers are simulated data to explain the methodology.

### 6.2. Valid outcome

| Point in Time | Total Refunded | Total New Refunds in Test | New Refund Effect Count |
|---|---:|---:|---:|
| Before test | 600,000 | 0 | 0 |
| After first call | 900,000 | 300,000 | 1 |
| After retry | 900,000 | 300,000 | 1 |

The replay response may still return success to the client. What must be protected is that the same operation creates no extra effects.

### 6.3. Hypothetical outcome when buggy

| Point in Time | Total Refunded | Total New Refunds in Test | New Refund Effect Count |
|---|---:|---:|---:|
| Before test | 600,000 | 0 | 0 |
| After first call | 900,000 | 300,000 | 1 |
| After retry | 1,200,000 | 600,000 | 2 |

If provider source data confirms both refunds completed, it can be interpreted as:

```text
Valid new refund per contract:          300,000
Observed new refunds:                   600,000
Extra payout caused by retry:           300,000

Total refunded on order:              1,200,000
Captured amount:                      1,000,000
Amount total refunds exceed captured:   200,000
```

The two quantities 300,000 and 200,000 describe two overlapping aspects of the same situation. Never add them together as a "500,000 loss."

The extra disbursement compared to the valid flow is 300,000 VND. The amount exceeding total captured funds is 200,000 VND. If you only see application records without seeing completed refunds at the provider, limit the conclusion to the corresponding recording or refund-intent bug.

### 6.4. Additional investigative questions

- Did the retry return the same business operation ID yet still send an extra outbound command?
- Did the total-refund check run at execution time or only at request creation?
- Were the refund and idempotency record written atomically/consistently?
- Did a worker reprocess the same event and create a new effect?
- Does the provider have an idempotency mechanism and did the application use it properly?
- Was there a subsequent compensation, and did compensation erase traces of the original effect from reports?

These questions guide root-cause investigation. Do not turn all of them into confirmed causes solely from seeing one duplicate effect.

## 7. Contract Testing in Java

The example below uses Java 17+ and JUnit Jupiter. This is an abstract contract test class: the project must supply a `Scenario` adapter and a subclass implementing `createSettledScenario`.

The adapter is responsible for seeding test data, invoking the real business flow at the layer under test, and reading snapshots from an appropriate observation source. The snippet does not invent endpoints or integrate with a specific provider.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

public abstract class RefundBusinessImpactContractTest {
    protected enum Decision {
        ACCEPTED, REPLAYED, REJECTED
    }

    protected record Result(
            Decision decision,
            String businessOperationId) {}

    protected record Snapshot(
            long capturedMinor,
            long recordedRefundedMinor,
            long providerRefundedMinor,
            long successfulRefundOperations,
            long successfulProviderRefunds,
            long postedRefundOperations) {}

    protected interface Scenario extends AutoCloseable {
        Result refund(long amountMinor, String idempotencyKey);

        void awaitSettled(Duration timeout);

        Snapshot snapshot();

        @Override
        void close();
    }

    protected abstract Scenario createSettledScenario(
            long capturedMinor,
            long alreadyRefundedMinor);

    @Test
    void retryOfOneRefundMustNotCreateAdditionalBusinessImpact() {
        try (Scenario scenario =
                     createSettledScenario(1_000_000L, 600_000L)) {
            Snapshot before = scenario.snapshot();

            assertAll(
                    () -> assertEquals(
                            1_000_000L, before.capturedMinor()),
                    () -> assertEquals(
                            600_000L, before.recordedRefundedMinor()),
                    () -> assertEquals(
                            600_000L, before.providerRefundedMinor()));

            Result first = scenario.refund(300_000L, "refund-key-a");
            scenario.awaitSettled(Duration.ofSeconds(5));
            Snapshot afterFirst = scenario.snapshot();

            assertAll(
                    () -> assertEquals(
                            Decision.ACCEPTED, first.decision()),
                    () -> assertEquals(
                            before.capturedMinor(),
                            afterFirst.capturedMinor()),
                    () -> assertEquals(
                            before.recordedRefundedMinor() + 300_000L,
                            afterFirst.recordedRefundedMinor()),
                    () -> assertEquals(
                            before.providerRefundedMinor() + 300_000L,
                            afterFirst.providerRefundedMinor()),
                    () -> assertEquals(
                            before.successfulRefundOperations() + 1L,
                            afterFirst.successfulRefundOperations()),
                    () -> assertEquals(
                            before.successfulProviderRefunds() + 1L,
                            afterFirst.successfulProviderRefunds()),
                    () -> assertEquals(
                            before.postedRefundOperations() + 1L,
                            afterFirst.postedRefundOperations()));

            Result replay = scenario.refund(300_000L, "refund-key-a");
            scenario.awaitSettled(Duration.ofSeconds(5));
            Snapshot afterReplay = scenario.snapshot();

            assertAll(
                    () -> assertEquals(
                            Decision.REPLAYED, replay.decision()),
                    () -> assertNotNull(first.businessOperationId()),
                    () -> assertEquals(
                            first.businessOperationId(),
                            replay.businessOperationId()),
                    () -> assertEquals(afterFirst, afterReplay),
                    () -> assertTrue(
                            afterReplay.recordedRefundedMinor()
                                    <= afterReplay.capturedMinor()));
        }
    }

    @Test
    void refundAboveRemainingAmountMustHaveNoBusinessEffect() {
        try (Scenario scenario =
                     createSettledScenario(1_000_000L, 800_000L)) {
            Snapshot before = scenario.snapshot();

            assertAll(
                    () -> assertEquals(
                            1_000_000L, before.capturedMinor()),
                    () -> assertEquals(
                            800_000L, before.recordedRefundedMinor()),
                    () -> assertEquals(
                            800_000L, before.providerRefundedMinor()));

            Result rejected =
                    scenario.refund(300_000L, "refund-key-b");
            scenario.awaitSettled(Duration.ofSeconds(5));
            Snapshot after = scenario.snapshot();

            assertAll(
                    () -> assertEquals(
                            Decision.REJECTED, rejected.decision()),
                    () -> assertEquals(before, after));
        }
    }
}
```

### 7.1. Meaningful design choices in the example

- The first test also validates the valid flow, avoiding an always-reject implementation.
- Separate snapshots are captured after the first call and after the retry to isolate retry impact.
- Amounts and successful business counts are checked, not just the operation ID.
- Snapshots include both application sources and provider sources.
- The rejection test verifies both data and effects remain unchanged.
- Cleanup occurs only after observation and assertions finish.

Counters in the example represent **order-scoped successful business effect counts**, not raw ledger row counts, HTTP request counts, or message delivery counts. If a ledger uses double-entry bookkeeping, one operation can span multiple rows; the adapter must aggregate per the appropriate business definition.

### 7.2. Contract of `awaitSettled`

`awaitSettled` must not simply sleep and return. It must wait for known work in the scenario to reach a conclusive state and throw an error if the timeout expires.

Five seconds is merely an illustrative value. The adapter may need to track job IDs, provider states, or consumer processing milestones. Seeing no change within a short window does not prove the system will never create a delayed effect.

Delayed callbacks, message redeliveries, or worker crash recoveries need separate tests with appropriate coordination.

### 7.3. Guarantee scope by adapter

| Adapter | What Can Be Concluded |
|---|---|
| In-memory fake | Coordination and effects modeled by the fake |
| Application logic with real database | Stored data, transactions, and integrated ports under test |
| Provider sandbox | Integration outcomes observed inside the sandbox |
| Real consumer/outbox in test environment | Effects after asynchronous processing in that configuration |

Never write "proven real-world refund" if `providerRefundedMinor` came solely from a stub that always returns success.

## 8. Categories of Business Impact Tests Needed

### 8.1. Price and quantity tampering

Construct an order with an authoritative server price, then mutate client-sendable fields such as unit price, total, or quantity at the suspected point.

Observe:

- Values created on the order and payment request.
- Confirmed amount.
- Goods, entitlements, or services fulfilled.
- Delta against the contractual valid price.

If the contract dictates the server recalculates prices and ignores client prices, the test may pass even without rejecting the request. What must be confirmed is that no order is fulfilled at an out-of-contract price.

Do not treat an altered UI display price as lost revenue when the server still calculates accurately at the final step. Nor is validating `> 0` sufficient when a tiny positive price can still violate business logic.

### 8.2. Skipping or abusing approvals

Cases:

```text
DRAFT -> call execution step directly
Creator also holds approver role -> self-approve
Approve old version -> modify beneficiary -> execute
Approver with same role in another tenant -> approve
```

Observe the stored decision, the data covered by that decision, and the subsequent execution step.

"Erroneously approved order value" is exposure or unauthorized commitment. Call it an actual disbursement only when evidence shows funds were transferred or the corresponding obligation arose per contract.

OWASP recommends enforcing transaction authorization server-side, controlling state transitions, and protecting transaction data from alteration after authorization. This underpins testing both who executes and what data is authorized for execution. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 8.3. Object-level authorization flaws

Use two synthetic tenants with easily distinguishable data. A Tenant A actor attempts to read or modify a Tenant B object.

Evidence should specify:

- Resource type and attributes accessed.
- Expected permissions of the actor.
- Private data actually appearing in the response or altered.
- Downstream impact if it was a write operation.

Prove using a minimal confirming sample. Bulk data harvesting is unnecessary to prove an unauthorized access path.

Do not infer "all tenants are affected" from a single test pair without checking query paths, policies, and other partitioning conditions.

### 8.4. Coupons, reward points, and entitlement provisioning

Define the unit of impact:

- Coupon redemptions exceeding contract.
- Points granted and redeemability.
- Licenses or service days provisioned beyond entitlement.
- Resources reserved beyond quota.

Reward points do not automatically equal cash. You need the conversion rate, expiration, usage conditions, and whether they can actually be redeemed. Report the count of improperly granted entitlements first, then separate value estimates under explicit assumptions.

### 8.5. Transactions and mid-flight faults

Inject faults at boundaries such as writing the order, writing the outbox, sending external commands, or updating outcomes.

Observe:

- Which records commit and which roll back.
- Whether any external effect completed.
- Which states remain pending or need reconciliation.
- Whether success is reported while the business outcome was not properly recorded.

An HTTP `500` can accompany an already-executed payout. Conversely, a properly handled unique-constraint error can indicate deduplication is working. Always read final state from the appropriate source.

## 9. Quantifying Impact Without Exaggeration

### 9.1. Separating three conclusion tiers

| Tier | Example Statement |
|---|---|
| Observed | In the sandbox, one retry produced an extra 300,000 VND completed refund |
| Confirmed scope | Reproducible on listed fixtures and configuration; actor must own the order |
| Conditional estimate | Given N eligible orders sharing the same path, the scenario could produce N times similar impact |

Never promote the third tier into already-occurred loss.

### 9.2. Computing the delta from the baseline flow

For a scenario:

```text
Out-of-contract impact
  = observed outcome - corresponding valid outcome
```

Choose the right direction and unit for the metric. For example:

- Extra refund: actual total new refunds minus valid total new refunds.
- Underpayment: contractual receivable amount minus amount collected for what was fulfilled.
- Over-provisioned entitlements: units actually granted minus units permitted.
- Unauthorized data accessed: count of confirmed unauthorized objects or attributes read.

Do not substitute a single generic arithmetic formula for domain semantics.

### 9.3. Scoped range estimation

A simple scenario estimate:

```text
Scenario impact value
  = extra impact per instance * feasible instance count
```

"Feasible instance count" must consider:

- How many objects actually have suitable state and balances.
- Required actor permissions.
- Quotas, limits, and key scopes.
- Time windows.
- Cost of setting up exploitation preconditions.
- Provider controls or post-checks.
- Repeatability across other objects.

For example, 300,000 VND times 20 instances equals 6,000,000 VND only as a scenario if all 20 instances actually satisfy preconditions. One observation does not prove the number 20, much less unlimited repeatability.

### 9.4. Do not double-count overlapping metrics

In the case study:

- The extra 300,000 VND payout is the delta from the valid flow.
- The 200,000 VND over the captured amount is a separate invariant threshold.
- The 1,000,000 VND order value is the original transaction scale.

These are not three independent losses to add together.

Similarly, gross sales, cost of goods, and refunds can overlap depending on accounting models. When data is unclear, report each metric individually and let the business owner confirm the calculation method.

### 9.5. Separating gross impact, compensation, and net remaining loss

An erroneous payout later recovered can still have caused impact:

```text
Gross impact executed
Amount compensated or recovered
Unresolved portion
Recovery time and effort
```

Never conclude "zero impact" solely because the final balance returned to normal after a compensating action. History must be inspected closely enough to see the improper effect occurred and what recovery cost.

## 10. Assessing Repeatability, Blast Radius, and Existing Controls

### 10.1. Questions to keep distinct

| Dimension | Question |
|---|---|
| Exploitation preconditions | Requires a normal account, internal privilege, or special state? |
| Object scope | Only the actor's orders, or can it affect others? |
| Tenant scope | Single tenant only, or crosses partition boundaries? |
| Repeatability | Once per object, per key, or unlimited times? |
| Reversibility | Can entitlements be revoked, orders cancelled, or reconciled? |
| Detection timing | Before fulfillment, immediately after, or during reconciliation? |
| Limiting controls | Do caps, approval steps, quotas, or providers block further execution? |

Never use "easy to send a request" as proof that business impact is high. Nor treat the small size of a fixture as a maximum ceiling if the fixture was intentionally scaled down.

### 10.2. Preventive, detective, and compensating controls play different roles

- Preventive controls block out-of-contract state transitions or effects.
- Detective controls emit signals recognizing an issue has occurred or is occurring.
- Compensating/recovery controls handle consequences per design.

An alert sent after a duplicate refund does not make an anti-duplication test pass. You can report separately that detection worked while prevention failed.

Similarly, the existence of a log does not prove someone or some mechanism acts on it in time. If detection latency is part of the test objective, clear timestamps and event sources are required.

### 10.3. Contextual severity prioritization

Reports should supply data for decision makers: confirmed impact, preconditions, scope, reversibility, and remaining controls.

An organization's internal scale may be used. Never force a single monetary threshold or generic severity label across every business. Sensitive data issues or critical privilege escalations may warrant high priority even without direct monetary conversion.

If contractual or regulatory obligations are involved, note the obligation category for review alongside technical evidence; never extrapolate fine amounts or legal conclusions from a test case.

## 11. Handling Asynchronous Processing and Concurrency

### 11.1. Do not ignore workers and callbacks

A rejected request may have enqueued a message earlier; a successful response may only acknowledge job intake. Tests must trace the full processing path:

```text
API
  -> application transaction
  -> outbox/job
  -> worker
  -> provider
  -> callback
  -> ledger/terminal state
```

Not every system has these exact components. Pick boundaries actually present in the design and explicitly note which parts were observed.

### 11.2. Sequential retries and concurrent requests are two different scenarios

Two sequential calls may work properly while two transactions concurrently reading the remaining balance still exceed the cap.

For example:

```text
Refundable remaining: 400,000
A reads remaining:    400,000
B reads remaining:    400,000
A requests refund:    300,000
B requests refund:    300,000
```

Each request individually looks valid against the stale snapshot. The outcome to protect is preventing total new effects from becoming 600,000 when only 400,000 remains.

Concurrency tests should use coordinated schedules or real appropriate transactions. Observe successful write counts, fulfilled amounts, and individual request outcomes. Do not just count `2xx` responses.

### 11.3. Do not infer guarantees from pure policy logic

A policy may accurately check `requested <= remaining` while both concurrent requests pass it. Storage mechanisms must enforce the condition at write time or hold execution rights.

Tests must verify compare-and-set, locking, uniqueness, or corresponding mechanisms where enforced. A fake returning a conflict only tests how the application handles that conflict response.

## 12. Business Impact Test Report Template

A concise yet well-evidenced report can follow this structure:

```text
Title:
  Retry of the same refund operation creates an extra successful refund

Rule Code:
  BI-04 / create no new impact on replay

Environment and Scope:
  Sandbox, synthetic tenant/account, explicitly recorded build version and config

Preconditions:
  Order captured 1,000,000, already refunded 600,000
  Actor owns order, eligible to request 300,000 refund
  Two requests with same scope, same key, and same contents

Expected:
  One new refund of 300,000
  Retry returns existing outcome, creates no new impact

Illustrative Observed Outcome:
  Two new refunds of 300,000 each
  Order total refunded became 1,200,000
  Corresponding references and reconciliation data attached

Impact:
  Extra 300,000 relative to valid flow
  Total refunds exceed captured amount by 200,000
  Two overlapping metrics, do not add together

Limitations:
  Not verified in production
  Maximum affected object count not confirmed
  Concurrency outcome requires separate case

Evidence:
  Minimal trace, before/after snapshots, operation/provider/ledger references

Fix Verification Criteria:
  Retry does not increase total amount or effect count
  Requests exceeding remaining amount are rejected with zero effects
  Valid refund flow still completes
```

The "observed outcome" section in the template above is illustrative scenario data for this lesson, not a test report from an actual executed system.

A real report must clearly distinguish measured facts, root-cause inferences, scope assumptions, and open questions.

## 13. Verifying Fixes Using the Same Impact Measures

Changing only the response or adding error messages is insufficient. Re-run the business oracle and verify:

1. Prohibited actions create no new impact.
2. Protected data stays intact upon rejection.
3. Valid retries return contractual outcomes without duplicating effects.
4. Valid flows still function.
5. Relevant API, worker, and callback paths all enforce the rule.
6. Concurrent contention does not violate aggregate invariants.
7. Post-fix evidence is gathered from the same source types as pre-fix evidence.

For the refund case, test distribution might look like:

| Layer | Target |
|---|---|
| Policy unit test | Remaining balance, permissions, state, and preconditions |
| Property test | Combinations of amounts, histories, and retries per model |
| Storage integration test | Transactions, uniqueness, versions, and rollbacks |
| Sandbox integration test | Outbound commands and provider outcomes |
| Workflow test | Worker/callback create no extra effects |
| Business impact regression | Previously failing scenario no longer alters out-of-contract outcomes |

Do not duplicate every detail at every layer. Each layer must defend a clear slice of responsibility while aligning toward the business invariant.

## 14. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Concluding solely from HTTP status codes | Misses committed or delayed effects | Read data and effects from appropriate sources |
| Two success responses mean two monetary losses | May just be a valid replay | Inspect successful effects independently |
| Using a global aggregate dashboard | Cannot link cause to test | Isolate scope and correlation |
| Treating fake calls as real payouts | Exceeds scope of evidence | Document the exact observed layer |
| Taking one small case as maximum ceiling | Underestimates scope | Separate measured sample from scope needing confirmation |
| Multiplying impact by arbitrary user counts | Exaggerates loss | State feasible preconditions and constraints |
| Adding overlapping metrics | Double-counts impact | Report each metric and its meaning separately |
| Cleaning up before reconciliation | Loses evidence or masks effects | Capture and store data prior to cleanup |
| Fixed-duration `sleep` waits | Can miss asynchronous effects | Wait on justified processing states |
| Fixing guard in only one endpoint | Workers or legacy paths still bypass | Check sibling paths executing the same business logic |
| Testing only rejections | An always-block implementation still passes | Keep valid flows as controls |
| Alert or compensation means bug prevented | Improper effect may still have occurred | Evaluate each control type individually |

## 15. Hands-on Exercises

### Exercise 1: Price tampering

An order has a standard price of 500,000 VND; the client sends a total of 5,000 VND. Design tests confirming the amount used during order fulfillment.

List at least three observation sources and distinguish a UI-only error from fulfilling a service while underpaid.

### Exercise 2: Self-approval

An order creator also holds an approver role. Design tests verifying creator/approver separation and the post-decision execution step.

Report the unauthorized approved order value separately from the fulfilled value; do not treat them as two independent losses.

### Exercise 3: Duplicate refunds

Using the lesson's case study, determine the extra refund and the portion by which total refunds exceed captured funds. Explain why the two metrics must not be summed.

Write requirements for an adapter reading provider data so request counts are not confused with successful refund counts.

### Exercise 4: Cross-tenant

Build two tenants with synthetic data. Choose one read operation and one write operation to test object-level permissions.

State the minimal evidence sufficient to confirm impact and what cannot be generalized to the whole system from one tenant pair.

### Exercise 5: Two requests competing for a limit

400,000 VND remains refundable; two concurrent requests each ask for 300,000 VND. Define acceptable outcomes for both individual requests and aggregate effects.

Distinguish testing pure policy logic from testing storage or refund-creation integration mechanisms.

## 16. Completion Criteria for a Business Impact Test

- Hypothesis links action, bypassed rule, and consequence.
- Includes a valid flow as a control.
- Actor, tenant, object, and initial state are identified.
- Oracle does not rely solely on the suspect feature's response.
- Snapshots and effects are separated per accurate business meaning.
- Asynchronous processing is observed up to a justified boundary.
- Impact metrics carry units and are not double-counted.
- Conclusions cleanly separate observations, confirmed scope, and estimates.
- Preventive, detective, and recovery controls are evaluated separately.
- Guarantee scope of fakes, databases, and sandboxes is explicitly stated.
- Minimal reproduction evidence and fix-verification criteria are present.
- Valid flows and relevant concurrency/retry paths are tested appropriately.

A business impact test proves its value when it turns a technical suspicion into clear evidence of a broken business contract. Good results show what happened, on which object, with what impact, and what limits still remain to be confirmed.
