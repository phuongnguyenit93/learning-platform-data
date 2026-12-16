# Modeling Business Policies as Data and a Rule Evaluator

## Exercise Objectives

In applications, business policies often appear as many `if`, `switch`, or repeated condition branches across services. When policies change frequently, this style makes reviewing, testing, and tracing decisions difficult. We can represent policies as structured data, then use a rule evaluator to interpret that data into decisions.

This exercise uses a shipping fee policy to build an end-to-end flow: defining facts, modeling conditions, storing rules, evaluating with deterministic semantics, explaining outcomes, and applying decisions through an orchestration layer.

After this lesson, you will be able to:

- Separate facts, conditions, rules, and decision outcomes into explicitly typed concepts.
- Convert policies embedded in control-flow code into schema-governed, versioned data documents.
- Build a deterministic, ordered, testable rule evaluator.
- Handle cases where multiple rules match, no rule matches, or facts are incomplete.
- Keep side effects in the execution layer and record the rationale for every decision.

## 1. The Problem: Shipping Fee Policy Embedded in Code

Suppose a store has the following policy:

- GOLD-tier customers with orders of 500,000 VND or more receive free shipping.
- Orders of 300,000 VND or more have a 5,000 VND shipping fee.
- Orders of 100,000 VND or more have a 10,000 VND shipping fee.
- Remaining orders have a 30,000 VND shipping fee.

An initial implementation might be written directly:

```java
ShippingDecision calculateShipping(Customer customer, Order order) {
    if (customer.tier() == CustomerTier.GOLD
            && order.subtotal().compareTo(new BigDecimal("500000")) >= 0) {
        return new ShippingDecision(BigDecimal.ZERO, "GOLD_FREE");
    }

    if (order.subtotal().compareTo(new BigDecimal("300000")) >= 0) {
        return new ShippingDecision(new BigDecimal("5000"), "LARGE_ORDER");
    }

    if (order.subtotal().compareTo(new BigDecimal("100000")) >= 0) {
        return new ShippingDecision(new BigDecimal("10000"), "REGULAR_ORDER");
    }

    return new ShippingDecision(new BigDecimal("30000"), "DEFAULT");
}
```

The code is short and may be adequate when the policy is very stable. However, if each sales channel has its own set of thresholds, or if business staff need to propose policy changes without modifying application code, conditional branches quickly become hard to manage. Auditing a decision also requires readers to trace the source code and identify the exact version that ran.

We will turn the conditions and outcomes into data. The evaluator only reads facts and rules to return a decision; the orchestration service remains responsible for saving the order and performing external operations.

## 2. Defining the Policy Data Model

Before choosing YAML, JSON, or a database table, define the business concepts. A minimal model typically includes:

| Concept | Meaning | Example |
|---|---|---|
| Policy | A policy with scope and version | `SHIPPING_FEE`, version 3 |
| Fact | Input data at evaluation time | Customer tier, order subtotal |
| Condition | Predicate evaluated on facts | `tier = GOLD`, `subtotal >= 500000` |
| Rule | Set of conditions and outcome when matched | Free shipping rule for GOLD customers |
| Priority | Precedence order when multiple rules match | 100 is evaluated before 80 |
| Decision | Computed business outcome | Shipping fee equals 0 |
| Reason code | Concise explanation code for the outcome | `GOLD_FREE` |

Distinguish **decision** from **action**. A decision is an evaluation outcome, such as a computed shipping fee of 0 VND. An action is an operation that mutates the system, such as saving the fee on the order, publishing an event, or sending a notification. Policy documents should produce decisions; only an authorized execution layer decides which actions are permitted to run.

### 2.1. Representing Rules in YAML

The example below describes the same policy. `FIRST_MATCH` means evaluating rules in descending priority order and using the outcome of the first matching rule:

```yaml
policy:
  id: SHIPPING_FEE
  version: 3
  currency: VND
  effectiveFrom: "2026-12-01T00:00:00Z"
  combination: FIRST_MATCH

  rules:
    - id: GOLD_FREE
      priority: 100
      when:
        all:
          - fact: customer.tier
            operator: EQ
            value: GOLD
          - fact: order.subtotal
            operator: GTE
            value: 500000
      then:
        shippingFee: 0
        reasonCode: GOLD_FREE

    - id: LARGE_ORDER
      priority: 80
      when:
        all:
          - fact: order.subtotal
            operator: GTE
            value: 300000
      then:
        shippingFee: 5000
        reasonCode: LARGE_ORDER

    - id: REGULAR_ORDER
      priority: 50
      when:
        all:
          - fact: order.subtotal
            operator: GTE
            value: 100000
      then:
        shippingFee: 10000
        reasonCode: REGULAR_ORDER

  default:
    shippingFee: 30000
    reasonCode: DEFAULT
```

This document contains data and condition structure. Symbols such as `EQ`, `GTE`, and `GOLD_FREE` belong to a finite set defined by the application. They are not class names or Java code snippets loaded and executed arbitrarily.

### 2.2. Checking Outcomes Against Sample Cases

With the policy above, we can build a scenario table before writing the evaluator:

| Customer tier | Order subtotal | Selected rule | Shipping fee |
|---|---:|---|---:|
| GOLD | 550,000 VND | `GOLD_FREE` | 0 VND |
| STANDARD | 350,000 VND | `LARGE_ORDER` | 5,000 VND |
| GOLD | 150,000 VND | `REGULAR_ORDER` | 10,000 VND |
| STANDARD | 80,000 VND | `DEFAULT` | 30,000 VND |

This table serves as both a business example and an initial test suite. It helps catch threshold, ordering, and fallback mistakes early.

## 3. Building Typed Facts and Conditions

Do not pass an arbitrary `Map<String, Object>` to the evaluator and guess data types on the fly. Define the input contract first. Example in Java 17:

```java
enum CustomerTier {
    STANDARD, GOLD
}

record OrderFacts(
    String orderId,
    CustomerTier customerTier,
    BigDecimal subtotal,
    String currency
) {}
```

`OrderFacts` is an immutable snapshot of facts captured at a defined point in time. Before evaluation, the service must verify that the order and customer belong to the same scope, the currency is supported, the subtotal is non-negative, and required fields are populated. Do not let the evaluator query the database or call APIs to fetch missing facts, because doing so makes results depend on timing and external state.

We can represent conditions using a closed data type:

```java
sealed interface Condition
    permits TierIs, SubtotalAtLeast {}

record TierIs(CustomerTier expected) implements Condition {}

record SubtotalAtLeast(BigDecimal threshold) implements Condition {}
```

Each condition type carries its own typed value. The policy loader converts validated YAML documents into these objects. If YAML contains `GTE` for a date field or `GOLD` for a numeric field, the policy must be rejected during semantic validation.

A function to evaluate a single condition can be written as:

```java
final class ConditionMatcher {
    static boolean matches(Condition condition, OrderFacts facts) {
        if (condition instanceof TierIs tierIs) {
            return facts.customerTier() == tierIs.expected();
        }

        if (condition instanceof SubtotalAtLeast amount) {
            return facts.subtotal().compareTo(amount.threshold()) >= 0;
        }

        throw new IllegalArgumentException("Unsupported condition type");
    }
}
```

For currency, use `BigDecimal` and `compareTo` instead of `double` to avoid binary floating-point inaccuracies when comparing monetary amounts. Currency units must also be validated before comparing; a VND threshold cannot be applied directly to a USD order.

## 4. Building Rules and the Evaluator

A rule combines a list of conditions, a priority, and a decision. In this example, all conditions in `all` must hold:

```java
record ShippingDecision(BigDecimal fee, String reasonCode) {}

record Rule(
    String id,
    int priority,
    List<Condition> all,
    ShippingDecision decision
) {
    Rule {
        all = List.copyOf(all);
    }

    boolean matches(OrderFacts facts) {
        return all.stream()
            .allMatch(condition -> ConditionMatcher.matches(condition, facts));
    }
}
```

The policy holds the sorted list of rules and the default decision:

```java
record Policy(
    String id,
    int version,
    List<Rule> rules,
    ShippingDecision fallback
) {
    Policy {
        rules = rules.stream()
            .sorted(Comparator.comparingInt(Rule::priority).reversed())
            .toList();
    }
}

record DecisionResult(
    String policyId,
    int policyVersion,
    String matchedRuleId,
    ShippingDecision decision
) {}
```

During policy loading, reject duplicate rule `id`s or duplicate `priority` values if the `FIRST_MATCH` strategy requires unique priorities. Sorting happens once when loading the policy, rather than repeating on every evaluation.

The evaluator selects the first matching rule and returns traceability metadata:

```java
DecisionResult evaluate(Policy policy, OrderFacts facts) {
    for (Rule rule : policy.rules()) {
        if (rule.matches(facts)) {
            return new DecisionResult(
                policy.id(),
                policy.version(),
                rule.id(),
                rule.decision()
            );
        }
    }

    return new DecisionResult(
        policy.id(),
        policy.version(),
        "DEFAULT",
        policy.fallback()
    );
}
```

This code focuses solely on evaluation. It does not update orders, send messages, or write logs to external systems. The same policy and the same snapshot of facts will yield the same decision, provided evaluator semantics do not depend on external state or wall-clock time.

## 5. Specifying Evaluator Semantics Explicitly

A rule engine is only useful when everyone shares a consistent understanding of how it handles different situations. At a minimum, specify the following points clearly.

### 5.1. Combining Conditions

- `all`: every child condition must be true (AND).
- `any`: at least one child condition must be true (OR).
- `not`: the child condition must not be true (NOT).

If nested structures are supported, limit depth and node count to prevent overly large policies or abnormal resource consumption. Define explicitly how empty groups are handled; for instance, an empty `all` can be rejected during policy validation instead of silently evaluating to true.

### 5.2. Multiple Matching Rules

Several common strategies exist:

| Strategy | Handling | Appropriate when |
|---|---|---|
| `FIRST_MATCH` | Pick the first rule in priority order | Rules have a clear priority ordering |
| `UNIQUE_MATCH` | Require exactly one rule to match; more than one is a configuration error | Conditions are meant to be mutually exclusive |
| `COLLECT` | Collect all matching results and apply an aggregation rule | Rules contribute independent, composable parts |

Never implicitly rely on a strategy just because the current loop happens to return the desired result. The strategy must be part of the policy schema and contract. If using `COLLECT`, specify how to sum, take the maximum, resolve conflicting outcomes, and bound the number of results.

### 5.3. No Matching Rule and Incomplete Facts

A policy needs a default decision or an explicit rule stating that no match is a business error. Do not automatically treat missing facts as `false` in all cases. For example, not knowing a customer's tier because the profile service failed is different from the customer having tier STANDARD.

Distinguish three states: condition true, condition false, and unable to evaluate. When mandatory facts are missing, the application can reject evaluation and request complete data. For optional facts, the schema can define default values or null-checking operators. Handling must be consistent and tested.

### 5.4. Time and Determinism

If a policy depends on an effective date, local hour, or order timestamp, pass that timestamp in the facts instead of calling `now()` inside a condition. Use a single normalized timestamp with an explicit timezone. Specify whether policy selection is based on order creation time, payment time, or re-evaluation time.

## 6. Integrating the Evaluator into Application Flow

A production flow can be divided into the following steps:

1. Receive the shipping fee calculation request.
2. Load the order and customer data, verifying permissions and tenant scope.
3. Construct an immutable `OrderFacts` snapshot from validated data.
4. Select the appropriate policy by market, sales channel, and effective time.
5. Evaluate the policy and obtain a `DecisionResult`.
6. Persist the decision along with policy ID, version, and matched rule.
7. Apply the result via a service or adapter authorized to update the order.

```mermaid
flowchart TD
    A[Fee calculation request] --> B[Verify permissions and facts]
    B --> C[Create facts snapshot]
    C --> D[Select validated policy]
    D --> E[Rule evaluator]
    E --> F[Decision and matched rule]
    F --> G[Save decision and audit]
    G --> H[Execution service]
    H --> I[Update order or publish event]
```

If both a database update and event publication are needed, write the change together with an outbox record inside a single transaction. A separate process publishes messages after the transaction commits. This handles crashes occurring after saving the decision but before sending the message. Replays need a stable identifier so consumers can handle them idempotently.

For example, the `GOLD_FREE` outcome can be saved as `shippingFee = 0` alongside `policyId`, `policyVersion`, and `matchedRuleId`. An adapter updates the order based on that decision. Policies contain no SQL statements, URLs, class names, or code calling payment gateways.

## 7. Validating and Guarding Policies Before Activation

Never push an arbitrary YAML file straight to production. Build a validation pipeline before a policy is evaluated:

| Validation layer | What to verify | Error example |
|---|---|---|
| Syntax | Well-formed document, no duplicate keys or malformed structure | Missing `:` or `rules` field is not a list |
| Schema | Required fields, data types, enums, and valid schema version | `priority` is an arbitrary string |
| Semantics | Fact, operator, and value type compatibility | Comparing `order.subtotal` against a date |
| Business | Thresholds, value domains, and decisions within allowed bounds | Negative shipping fee |
| Conflicts | Detect duplicate rules, duplicate priorities, or suspicious overlapping conditions | Two rules with identical priority could yield different outcomes |
| Scope | Policy belongs to the right tenant, market, and effective window | Policy for market A applied to market B |
| Approval | Author, reviewer, and version recorded | Unapproved policy activated |

The schema should define allowed facts and operators. For instance, `customer.tier` only accepts `EQ` with a `CustomerTier` value; `order.subtotal` may accept `GTE`, `GT`, `LTE`, `LT` with a non-negative amount. Whenever a new fact or operator is added, update the schema, evaluator, and corresponding tests.

For policies supplied by users or external systems, treat their content as untrusted data. Never use `eval`, arbitrary reflection, class names in YAML, or free-form scripts to execute policies. Allowed actions and decisions must be constrained by application-managed enums or schemas. Bound rule count, condition count, nesting depth, and evaluation time to prevent excessive resource consumption.

## 8. Testing the Evaluator and Policies

Separate tests into layers so you know whether a failure originates from data, the evaluator, or execution.

### 8.1. Testing Individual Conditions

For `SubtotalAtLeast(300000)`, check:

- 299,999 VND: does not match.
- 300,000 VND: matches because the operator is `>=`.
- 300,001 VND: matches.
- Negative or null values: rejected during fact validation.

For `TierIs(GOLD)`, test GOLD, STANDARD, and invalid tier data. These tests confirm operator semantics and data types.

### 8.2. Testing the Full Decision Table

Create tests matching the scenarios in Section 2.2. Each test verifies both the shipping fee and `matchedRuleId`. Checking only the fee amount is insufficient because two different rules could coincidentally return the same amount while carrying different business meanings and lifetimes.

### 8.3. Testing Priority and Conflicts

Create facts matching multiple rules, such as a GOLD customer with a 550,000 VND subtotal. The outcome must be `GOLD_FREE` under `FIRST_MATCH`. Attempt to load a policy with two rules sharing a priority to confirm the validator rejects it. For `UNIQUE_MATCH`, test zero matches, single match, and multiple matches.

### 8.4. Testing Determinism and Boundary Facts

Evaluating repeatedly with the same policy version and facts must return identical results. Test timestamps immediately before, exactly at, and immediately after the policy's effective time. Test mismatched currencies, missing facts, fallback rule, and boundary values.

### 8.5. Testing the Adapter Separately

The evaluator can be right while the application still fails if the adapter saves the wrong fee or publishes duplicate events. Test transactions, outbox, idempotency keys, and recovery when the process crashes mid-flight. Do not put these operations inside unit tests for `matches`; they belong in integration tests of the execution layer.

## 9. Tracking Decisions and Managing Versions

Every decision should retain enough information to explain and reconstruct it within data retention policy limits:

- `policyId` and `policyVersion` used.
- `matchedRuleId` or `DEFAULT`.
- Decision outcome and reason code.
- Evaluation timestamp, evaluator version, and request correlation ID.
- Reference to the facts snapshot or a snapshot hash if reconciliation is required.

Do not dump personal or sensitive data indiscriminately into logs. Store only facts strictly required for auditing, enforce retention periods, and apply appropriate access controls. If decisions must be reconstructed later, ensure old policy versions and their corresponding evaluator semantics remain retrievable.

Published policies should be managed as immutable versions. When changing the threshold from 500,000 to 600,000 VND, create a new version, run validation and tests, approve it, and then activate it. Never silently mutate a version already used by historical decisions.

Before shifting all traffic to a new policy, you can run shadow evaluation: evaluate the new policy in parallel with the active policy, while only using the active policy's decision for execution. Compare matched rules and decisions to spot discrepancies. After understanding the differences, roll out gradually by percentage and monitor mismatch rates, evaluation latency, rule trigger counts, and error rates.

## 10. When to Use a Decision Table or Rule Engine?

Not every policy requires a dedicated rule engine platform.

| Approach | Use when | Considerations |
|---|---|---|
| Pure function in code | Policy rarely changes, has few branches, and is managed solely by developers | Changes usually require an application release |
| Decision table or schema-driven config | Simple conditions and outcomes; business staff need to inspect or propose data | Needs validator, versioning, edit permissions, and clear precedence rules |
| Dedicated rule engine | Many interacting rules needing inference, agenda management, or complex conflict resolution | Learning curve, operational overhead, observability, and testing engine semantics |
| Controlled DSL | Domain-specific language with richer expressions or structures is needed | Needs parser, type checker, capability limits, and grammar versioning |

For the shipping fee policy in this lesson, a schema-validated data table and a small evaluator suffice. When moving to a credit underwriting problem with hundreds of interdependent rules, explainability, inference, and conflict management may make a dedicated rule engine more suitable. Tool selection should be driven by actual complexity and operational requirements.

## 11. Practical Workflow to Migrate an Existing Policy

Apply the following workflow to a policy in your application:

1. **Collect examples:** record current inputs and outcomes, including boundary cases and exceptions.
2. **Extract facts:** identify which facts drive decisions, their data sources, and snapshot capture timing.
3. **Name rules:** turn each business branch into a rule with an explicit ID, conditions, and decision.
4. **Define semantics:** specify `all`, `any`, priority order, multi-match strategy, and default fallback.
5. **Define schema:** declare fact types, operators, value types, scope, and policy versioning.
6. **Write a pure evaluator:** convert the policy into typed models, evaluate, and return the decision with the matched rule.
7. **Separate execution:** persist decisions and call adapters via services; manage transactions, outbox, and idempotency here.
8. **Compare behavior:** run a shared test suite against legacy code and the new evaluator; explain all differences before shifting traffic.
9. **Controlled rollout:** approve the new version, run shadow evaluation or gradual rollout, and monitor metrics.

## 12. Applied Exercise

A refund review system currently has many conditional branches inside a service. The proposed policy states:

- Orders still within the refund window and not previously refunded are eligible.
- Orders valued at 2,000,000 VND or more require manual review.
- Orders below that threshold may be auto-approved if the product belongs to a refundable category.
- If delivery status facts are missing, the system must request additional data instead of auto-rejecting.

Design a data-driven policy and describe the evaluator for this scenario. Your solution should address:

1. Required facts, data types, and source of each fact.
2. Rules, priorities, decisions, and reason codes.
3. How `false` is distinguished from unknown or unloaded facts.
4. Strategy when multiple rules match and when no rule matches.
5. Which operations belong in the evaluator and which belong in the service/adapter.
6. A test suite covering window boundaries, previously refunded orders, the 2,000,000 VND threshold, non-refundable products, and missing delivery facts.
7. How policy versions are stored and how decisions are explained during disputes.

A sound design lets readers identify which policy produced a decision, which rule matched, and which facts were used. The evaluator keeps semantics stable; the execution layer applies decisions safely and traceably.
