# Evaluating a Specific Change Request to Identify Impacted Components

An architecture review prior to a change must answer three questions: which business rules does the requirement impact, which components participate in that flow, and what testing scope is sufficient to catch regressions. Counting modified files or classes does not fully capture the impact. A change might touch only one policy yet alter persisted data, the amount sent to a payment gateway, API responses, and events consumed by other systems.

In Clean Architecture, trace the flow from the inbound adapter through the input port and use case, into the domain, and then out through output ports to adapters. The Dependency Rule tells you dependency direction; the execution flow tells you which components are affected when behavior changes.

## 1. Turn the Requirement into Verifiable Conditions

Do not begin by asking "which class do we edit?" First, rewrite the requirement into behaviors and acceptance criteria. For example:

> Free shipping applies to orders with merchandise value of 1,000,000 VND or more, excluding areas on the remote-zone list. The shipping fee is included in the payment total and saved with the order.

Criteria to clarify:

- Is the 1,000,000 VND threshold calculated on the subtotal before shipping and discounts, or after discounts?
- Is the condition `>= 1,000,000` or `> 1,000,000`?
- Which zone codes define remote zones, and who manages the list?
- Do orders created before the release keep their finalized fee?
- In which responses, invoices, and events is the fee displayed?
- If a payment request fails, is the fee recalculated on retry?

These questions prevent reviewing the wrong scope. If subtotal calculation or the source of remote-zone data is undefined, that is an ambiguity in the requirement—not something to guess during implementation.

## 2. Trace the Execution Flow and Dependency Graph

Map the path of a concrete request. For example, checkout might traverse the following components:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Checkout Input Port]
    B --> C[Checkout Use Case]
    C --> D[ShippingFeePolicy]
    C --> E[Order Aggregate]
    C --> F[Payment Port]
    C --> G[Order Repository Port]
    F --> H[Payment Adapter]
    G --> I[Persistence Adapter]
    C --> J[Output Presenter / Outbox]
```

Two perspectives should be combined:

- **Dependency graph:** which classes or modules reference contracts of which components? This helps detect reverse dependencies, shared modules, and fan-out.
- **Runtime flow:** which components does a request actually invoke, what side effects does it create, and which consumers receive emitted data? This helps uncover adapters, event handlers, and external systems that may not appear in a static dependency graph.

Reading only the modified classes often misses event consumers, persistence mappers, serializers, background jobs, or dashboards relying on older metrics. Inspect callers of the use case, implementations of the ports, and consumers of related outputs.

## 3. Categorize Components by Impact Type

Do not collapse all impacts into a single number. Use these categories:

| Category | Meaning | Example in Shipping Fee Change |
| --- | --- | --- |
| Direct | Where the rule or logic to change resides | `ShippingFeePolicy` |
| Orchestration | Where the policy is invoked and combined in the use case | `CheckoutUseCase`, `Order` |
| Data | Where finalized values are saved, read, and mapped | Repository adapter, database mapping |
| Integration | Where values are sent or received across boundaries | Payment adapter, outbox/event consumer |
| Interface | Where outcomes are presented to actors | Response DTO, presenter, invoice |
| Operations | Where behavior is monitored or configured | Feature flag, zone config, metrics, alerts |

A component may need regression testing without requiring code edits. Track two separate columns—**code modified** and **behavior verification required**—to avoid underestimating scope.

## 4. Example Impact Matrix

Suppose the existing system already has `shippingFee`, `grandTotal`, a payment port, an order repository, and the fee field in the response. The new requirement changes only how the fee is determined. Under that assumption, the review can build this matrix:

| Component | Impact | Code Change? | Required Evidence |
| --- | --- | --- | --- |
| `ShippingFeePolicy` | Free-shipping rule by threshold and excluded zones | Yes | Unit tests below threshold, at threshold, and in remote zones |
| `CheckoutUseCase` | Uses new fee when computing payment total | Yes if currently computing fee inline | Test verifying payment port receives exact total |
| `Order` aggregate | Stores snapshot of the applied fee | Yes if snapshot is not stored yet | Test confirming fee stays unchanged after policy updates |
| Persistence adapter | Reads/writes finalized fee | Yes if mapping or column is missing | Round-trip integration test after flush/clear |
| Payment adapter | Receives total including fee | Usually no interface change | Contract test verifying sent amount and currency |
| Presenter/API response | Displays fee and total amount | No if response already includes the field | API test verifying value and formatting |
| Outbox/event consumer | Fee data in events and downstream reports | Yes if event lacks the field; otherwise compatibility test | Event contract test and consumer check |

In this example there are **7 components to review**. Depending on current state, only 2–4 components may require code edits; the remaining components still need testing because observable values changed. The final count must be based on the actual codebase and callers, never taken from an example table as a default.

## 5. Use Tests to Prove the Impact Scope

Domain tests focus on the new rule. Simplified policy example using `BigDecimal` and zone codes:

```java
import java.math.BigDecimal;
import java.util.Set;

final class ShippingFeePolicy {
    private final BigDecimal freeShippingThreshold;
    private final BigDecimal standardFee;
    private final Set<String> remoteZones;

    ShippingFeePolicy(BigDecimal freeShippingThreshold,
                      BigDecimal standardFee, Set<String> remoteZones) {
        this.freeShippingThreshold = freeShippingThreshold;
        this.standardFee = standardFee;
        this.remoteZones = Set.copyOf(remoteZones);
    }

    BigDecimal feeFor(BigDecimal merchandiseSubtotal, String zoneCode) {
        if (merchandiseSubtotal.compareTo(freeShippingThreshold) >= 0
                && !remoteZones.contains(zoneCode)) {
            return BigDecimal.ZERO;
        }
        return standardFee;
    }
}
```

Boundary tests confirm exact thresholds and exceptions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy(
        new BigDecimal("1000000"), new BigDecimal("30000"), Set.of("REMOTE-01")
    );

    @Test
    void charges_standard_fee_below_threshold() {
        assertEquals(new BigDecimal("30000"),
            policy.feeFor(new BigDecimal("999999"), "CITY-01"));
    }

    @Test
    void waives_fee_at_threshold_for_regular_zone() {
        assertEquals(new BigDecimal("0"),
            policy.feeFor(new BigDecimal("1000000"), "CITY-01"));
    }

    @Test
    void keeps_fee_for_remote_zone_even_above_threshold() {
        assertEquals(new BigDecimal("30000"),
            policy.feeFor(new BigDecimal("1500000"), "REMOTE-01"));
    }
}
```

Use-case tests verify that the policy affects the payment port and repository accurately:

```java
@Test
void payment_receives_total_after_shipping_fee_is_applied() {
    var policy = new ShippingFeePolicy(
        new BigDecimal("1000000"), new BigDecimal("30000"), Set.of("REMOTE-01")
    );
    var payments = new FakePaymentPort();
    var orders = new FakeOrderRepository();
    var useCase = new CheckoutUseCase(policy, payments, orders);

    useCase.checkout(orderWithSubtotal("900000"), "CITY-01");

    assertEquals(new BigDecimal("930000"), payments.lastAmount());
    assertEquals(new BigDecimal("30000"), orders.savedOrder().shippingFee());
}
```

`FakePaymentPort`, `FakeOrderRepository`, `CheckoutUseCase`, and the `orderWithSubtotal` fixture represent the ports/use cases of the example; they must match the project's actual API. This test proves orchestration. Separate integration tests must confirm persistence mapping, transactions, and that the real payment adapter sends the right amount. Never use fakes to conclude that the database or provider works correctly.

## 6. Evaluate Impact on Contracts and Data

For each boundary, inspect:

- **Input contract:** are there new fields, new validation rules, or changes to the meaning of existing fields?
- **Output contract:** do responses, events, reports, or invoices change values or schemas?
- **Persistence:** does the new value require migrations, backfills, or point-in-time snapshots?
- **Compatibility:** can older consumers still read new events/responses? Are versioning or default values required?
- **Idempotency:** will retries reuse the finalized value or recalculate under the new policy?
- **Security:** does the change expose additional data, permissions, or sensitive configuration?

In particular, a finalized fee on an existing order should not retroactively change when future policy configurations change. Store a snapshot of the fee along with the facts needed to explain the decision (such as zone code, policy version, or exemption reason) if the business requires auditing. You do not necessarily need to store the entire configuration; store only the data required to explain the outcome later.

## 7. Estimate Risk, Not Just Component Counts

Two changes impacting seven components each can carry vastly different risk levels. Evaluate further:

- **Fan-out:** how many consumers or dependent modules does a change affect?
- **Criticality:** how closely does the component involve money, access control, irrecoverable data, or core workflows?
- **Consistency:** are there cross-adapter transactions, asynchronous events, or retries?
- **Uncertainty:** are there dynamic dependencies, missing documentation, or external consumers outside the team?
- **Reversibility:** can code/config be rolled back easily, or have irreversible side effects already occurred?

You can use a low/medium/high scale per dimension to align the review. If fan-out, criticality, or uncertainty is high, expand contract tests, integration tests, and rollout plans. Do not replace concrete risk discussions with a single composite score.

## 8. Document the Review Findings

A short record in a pull request or ADR should include:

1. Agreed requirements and acceptance criteria.
2. Before/after flow diagrams and the list of direct and indirect components.
3. Components requiring code edits versus components requiring verification only.
4. Changes to contracts, schemas, events, configuration, or permissions.
5. Tests to run across domain, use-case, adapter, contract, and end-to-end layers.
6. Remaining risks, rollout, observability, and recovery steps.

Example review summary: "Change impacts 7 components in checkout; expected code edits in policy, use case, and order snapshot. Payment adapter, presenter, persistence mapping, and event consumer need regression/contract tests. No API schema changes; finalized fees remain unchanged. Primary risks are remote-zone configuration and checkout retries." This summary tells reviewers the scope and evidence to inspect.

## 9. Pre-Approval Checklist

- Requirements have been translated into clear acceptance criteria, including boundary values and exceptions.
- Callers, use cases, domain, output ports, adapters, event consumers, and data have all been traced.
- The impact matrix distinguishes components with code changes from components needing testing.
- Components are counted by module/runtime boundary rather than file count.
- Contracts, persistence, retries, idempotency, and backward compatibility have been reviewed.
- Unit tests exist for rules, use-case tests for orchestration, and integration/contract tests for adapters.
- Fan-out, criticality, uncertainty, and rollback capability risks are documented.

A thorough architecture review yields an evidence-backed impact map. Combining the dependency graph with runtime flows, an impact matrix, and boundary-specific tests lets the team estimate the true scope of a change, spot overlooked consumers, and select appropriate test coverage before implementation.
