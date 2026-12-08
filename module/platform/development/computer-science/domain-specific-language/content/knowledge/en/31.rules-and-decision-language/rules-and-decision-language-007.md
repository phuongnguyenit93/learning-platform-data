# Scenario Simulation

## 1. Scenario Simulation in Rules and Decision DSLs

A Domain-Specific Language (DSL) for rules and decisions typically describes conditions, events, states, actions, and outcomes of a business process. When a decision has many inputs or many rule branches, designers need to understand what will happen in different situations before applying the rules to a live system.

**Scenario simulation** is the process of running a rule or decision model over controlled sets of input assumptions, initial states, and event sequences to observe possible outcomes. Simulation helps answer questions such as:

- If an input variable changes, does the decision change?
- If multiple rules match simultaneously, which rule activates?
- If events arrive in a different order, does the final state differ?
- If demand increases, does the system exceed resource limits?
- If a risk condition appears, which branch will the process take?
- If a new policy is deployed, where do its outcomes differ from the current policy?

Example of an order-review DSL:

~~~text
decision "order-review" {
    input amount: Decimal
    input customer_risk: RiskLevel
    input verified: Boolean

    rule "manual-review" when
        amount > 5000 or customer_risk == HIGH
    then
        outcome MANUAL_REVIEW

    rule "auto-approve" when
        verified and amount <= 5000 and customer_risk == LOW
    then
        outcome APPROVE

    otherwise
        outcome REJECT
}
~~~

Designers can simulate multiple datasets: small orders from low-risk customers, large verified orders, or orders with incomplete information. Simulation results reveal which outcome is selected and which rules were evaluated.

Scenario simulation is not live business execution. It uses models and hypothetical data or controlled copies to explore behavior, compare alternatives, and assess risks before putting decisions into production.

## 2. Distinguishing Simulation, Testing, and Execution

These three activities are related, yet serve different goals.

| Activity | Goal | Input | Output |
|---|---|---|---|
| Execution | Apply rules to process real work | Real data and state | Decisions or real side effects |
| Testing | Verify behavior meets defined expectations | Fixtures and assertions | Pass/fail, errors, or coverage |
| Simulation | Explore behavior under assumptions and variations | Scenarios, assumptions, sample data, or distributions | Outcomes, traces, statistics, and comparisons |

### 2.1. Live Execution

A decision engine may receive a review request and update an order's status. If actions such as submitting a payment or rejecting a transaction are carried out, those are real side effects.

### 2.2. Rule Testing

A test case may assert that an amount above a threshold yields `MANUAL_REVIEW`. Tests have specific expected results and fail if the outcome differs.

### 2.3. Simulation

A scenario can vary `amount` from 1,000 to 10,000, vary risk levels, and observe the boundary where the outcome shifts from `APPROVE` to `MANUAL_REVIEW`. Simulation can run many variations without needing to assert a single outcome beforehand.

### 2.4. Engines Can Be Shared

Test runners and simulators can share the same rule evaluator to ensure identical semantics. However, a simulator needs layers for managing scenarios, assumptions, iteration, random seeds, statistics, and result comparisons.

### 2.5. Do Not Simulate by Calling Production Systems

If simulation mode still calls real APIs, sends emails, or updates databases, it can cause unintended side effects. Separate effect adapters, use fake services or sandboxes, and reject unauthorized actions in simulation.

## 3. Conceptual Model of a Scenario

A scenario typically includes the following components:

- **Scenario identity:** name and identifier.
- **Initial state:** starting state of the model.
- **Inputs:** input values.
- **Assumptions:** assumptions used during the run.
- **Events:** events and their order of occurrence.
- **Parameters:** variables varied across runs.
- **Ruleset version:** version of rules being simulated.
- **Environment profile:** simulated configuration or environment.
- **Execution policy:** how conflicts, ordering, and time are handled.
- **Expected invariants:** conditions that must always hold.
- **Observations:** outcomes, traces, and metrics collected.

Example declarative scenario:

~~~text
scenario "high-value-order" {
    ruleset = "order-review@3.2"

    initial {
        customer.risk = LOW
        customer.verified = true
        order.amount = 7200
        order.status = NEW
    }

    run decision "order-review"

    observe outcome
    observe matched_rules
    observe state_changes
}
~~~

This is illustrative syntax. A real DSL must clearly specify variable scope, data types, how rulesets are loaded, and how observations are recorded.

## 4. Types of Scenario Simulation

Not every scenario uses the same input-generation approach or time model.

### 4.1. Deterministic Scenario

Every run using the same inputs, state, and rules must produce identical observable outcomes. This fits exploring rule branches, checking boundaries, and comparing versions.

### 4.2. What-If Simulation

Changes one or more assumptions to see how outcomes change. For instance, raising review thresholds, changing fee rates, or altering an eligibility condition.

### 4.3. Parameter Sweep

Runs a range of values for one or more parameters. For example, sweeping `amount` from 0 to 20,000 in steps of 500 to find outcome transition regions.

### 4.4. Scenario Matrix

Combines discrete condition groups, such as risk level `LOW`/`MEDIUM`/`HIGH`, `verified` `true`/`false`, and amount `SMALL`/`LARGE`. The matrix shows the outcome for each combination.

### 4.5. Discrete-Event Simulation

Simulates a system by processing events at discrete points in time. Simulation time jumps from one event to the next rather than updating every unit of time.

### 4.6. Time-Stepped Simulation

The model updates at fixed time steps, such as every minute or every day. Suitable when state must be recomputed periodically.

### 4.7. Monte Carlo Simulation

Runs many iterations with random inputs generated from declared distributions to estimate outcome distributions, probabilities, and risks.

### 4.8. Agent-Based Simulation

Simulates multiple agents with individual states and behaviors interacting through events or a shared environment. Can model customers, markets, devices, or distributed components.

### 4.9. Hybrid Simulation

Combines multiple simulation approaches, such as discrete events for workflows and Monte Carlo for input demand.

## 5. Describing Scenarios with a DSL

A simulation DSL should help users describe assumptions and observations in domain terms.

### 5.1. Declaring Scenarios

~~~text
scenario "holiday-traffic" {
    description = "Simulate traffic during holiday"
    duration = 24h
    time_step = 1m
}
~~~

A scenario can declare run duration, scope, and a description so others understand its purpose.

### 5.2. Declaring Inputs

~~~text
inputs {
    arrival_rate = 120 per_minute
    average_order_value = 850
    available_workers = 12
}
~~~

Inputs need types, units, and valid value domains. Explicit units prevent comparing or adding incompatible quantities.

### 5.3. Declaring Assumptions

~~~text
assumptions {
    payment_provider_available = true
    network_latency = 80ms
    retry_policy = "standard"
}
~~~

Assumptions are conditions held fixed within the scenario. Results are meaningful only within the bounds of those assumptions.

### 5.4. Pinning the Ruleset

~~~text
ruleset "credit-policy" version "2026.3"
~~~

Pinning the ruleset makes outcomes reproducible. If an alias like `latest` is used, record the actual resolved version.

### 5.5. Declaring Events

~~~text
events {
    at 0s: customer_arrives(count = 20)
    at 5m: provider_latency_changes(to = 300ms)
    at 10m: worker_pool_changes(to = 6)
}
~~~

Events have timestamps or trigger conditions. The DSL must specify how simultaneous events are ordered.

### 5.6. Declaring Observations

~~~text
observe {
    decision.outcome
    rule.activation_count
    queue.length
    service.completed_requests
    service.error_rate
}
~~~

Observations specify which quantities to collect. Recording too much data can consume memory and make results hard to read.

## 6. Initial State and State Transitions

Simulations usually start from an initial state and apply rules or events to transition to subsequent states.

### 6.1. State

State is the set of values describing the model at a point in time. Example:

~~~text
account {
    balance = 1000
    status = ACTIVE
    failed_attempts = 0
}
~~~

### 6.2. Transitions

A transition is a state change caused by an event or rule:

~~~text
on withdrawal(amount) {
    if account.balance >= amount {
        account.balance = account.balance - amount
    } else {
        account.status = REVIEW
    }
}
~~~

### 6.3. State Snapshots

Snapshots save state at a checkpoint for comparison or simulation recovery. Snapshots should include the model version and scenario run ID to avoid confusion across runs.

### 6.4. State Isolation

Each scenario run needs its own isolated state. If multiple runs share mutable state, outcomes can depend on execution order and contaminate data across scenarios.

### 6.5. Reset

After each run, the simulator must restore the initial state or create a fresh instance. Resetting must cover queues, timers, random generators, counters, and agent states.

## 7. Rule Evaluation in Decision Simulation

Rule and decision DSLs can use simulators to understand how rules interact.

### 7.1. Rule Matching

Each rule has a condition. The simulator records which rules were evaluated, which matched, and which did not match.

~~~text
rule "large-order" when amount > 5000
    then outcome REVIEW
~~~

### 7.2. Rule Priority

If multiple rules match simultaneously, the engine may use priority or an agenda strategy. Scenarios should observe activation order as well, not just the final outcome.

### 7.3. First-Match and All-Match

- First-match: picks the first rule according to specified order or priority.
- All-match: executes all satisfied rules per engine semantics.

The simulator must use exact production policy. Simulating with different semantics fails to reflect real behavior.

### 7.4. Conflict Resolution

Two rules may propose conflicting actions. The engine must specify how to resolve them: priority, specificity, salience, explicit ordering, or reporting a conflict.

### 7.5. Rule Traces

A trace can record:

- Rule ID.
- Evaluated conditions.
- True/false results.
- Priority.
- Selected action.
- Before and after states.
- Timestamp or triggering event.

Do not record sensitive data in traces unless necessary.

## 8. Stateful Rules and Event Sequences

A single decision inspects only one input snapshot. Many business processes depend on event history.

### 8.1. Event Sequences

~~~text
events {
    at 0m: application_submitted()
    at 2m: document_uploaded()
    at 5m: risk_score_received(score = 72)
    at 8m: reviewer_assigned()
}
~~~

The simulator processes events in order and updates state.

### 8.2. Event Ordering

If two events share the same timestamp, specify a tie-breaker: sequence number, source priority, or declaration order. Do not let outcomes depend on random collection iteration order.

### 8.3. Late Events

An event may arrive late relative to its logical timestamp. The model must specify whether to accept late events, replay from a snapshot, or drop them.

### 8.4. Duplicate Events

Resent events can trigger transitions twice. Use event IDs or idempotency keys to detect duplicates when semantics require it.

### 8.5. Event Sourcing

In an event-sourced model, state is built from a sequence of events. The simulator can replay event logs to test new rules or compare behavior between two ruleset versions.

## 9. Simulating Time

Time is an important factor in workflows, policies, and deadline-driven decisions.

### 9.1. Simulation Clock

The simulator should have a separate clock decoupled from the host machine's wall-clock. This allows simulating a full day in a few real seconds or testing historical timestamps.

### 9.2. Discrete-Event Clocks

In discrete-event simulation, the clock jumps to the timestamp of the next event. There is no need to process every millisecond if no state changes occur between events.

### 9.3. Time Steps

Time-stepped models update at fixed intervals. Steps that are too large can miss rapid fluctuations; steps that are too small increase computation counts.

### 9.4. Timers and Deadlines

Rules can trigger upon expiration:

~~~text
rule "escalate-overdue" when
    case.status == OPEN and now >= case.deadline
then
    case.status = ESCALATED
~~~

### 9.5. Timezones and Calendars

If rules depend on business days, holidays, or timezones, scenarios must specify calendars and timezones. Do not rely on the host machine's default timezone.

### 9.6. Temporal Boundaries

Testing right before, exactly at, and right after deadlines catches greater-than vs. greater-than-or-equal bugs, inclusive/exclusive intervals, and rounding errors.

## 10. What-If Analysis

What-if analysis varies assumptions to see the impact on outcomes or metrics.

### 10.1. Varying a Single Variable

~~~text
what_if "approval-threshold" {
    vary decision.approval_limit from 1000 to 10000 step 500
    observe approval_rate
}
~~~

Results can show how approval rates shift with the threshold.

### 10.2. Varying Multiple Variables

Arrival rates and worker counts can be varied together to observe throughput. However, when multiple variables change simultaneously, it is harder to isolate which variable caused the impact.

### 10.3. Baseline

The baseline is the reference scenario used for comparison. Store the baseline alongside ruleset version, assumptions, and input dataset.

### 10.4. Delta

The delta is the difference between a scenario and the baseline:

~~~text
delta approval_rate = scenario.approval_rate - baseline.approval_rate
~~~

### 10.5. Threshold Discovery

Parameter sweeps can find values where outcomes flip or invariants begin failing. For instance, finding the minimum worker count so queues do not grow unbounded under a given traffic assumption.

### 10.6. Causal Caution

When multiple parameters change at once, correlation in outputs does not prove causation. Change one factor at a time or use controlled experimental designs.

## 11. Scenario Matrices and Combinatorial Testing

A multi-valued input set can produce a huge number of combinations.

### 11.1. Cartesian Product

Suppose:

- Risk: `LOW`, `MEDIUM`, `HIGH`.
- Verified: `true`, `false`.
- Amount: `SMALL`, `LARGE`.
- Channel: `WEB`, `MOBILE`, `BRANCH`.

Total combinations are 3 × 2 × 2 × 3 = 36 scenarios.

### 11.2. Full Factorial

Full factorial runs all combinations. Useful when dimensions are small or full interaction exploration is required.

### 11.3. Pairwise Testing

Pairwise testing picks a set of scenarios such that every pair of values between any two parameters appears at least once. It reduces run counts, though it does not guarantee finding bugs that emerge only from three-way or higher interactions.

### 11.4. Boundary Values

For threshold `amount > 5000`, values `4999.99`, `5000`, and `5000.01` are more informative than many random values. Simulators should support generating values around boundaries.

### 11.5. Constraint-Aware Generation

Some combinations are invalid, such as `payment_method = BANK_TRANSFER` where a country does not support it. Scenario generators need constraints to avoid producing nonsensical data.

### 11.6. Coverage

Can measure:

- Input value coverage.
- Rule coverage.
- Decision outcome coverage.
- Branch coverage.
- Pairwise combination coverage.
- State transition coverage.
- Event ordering coverage.

High coverage does not prove the model is correct, but it helps identify unexplored regions.

## 12. Monte Carlo Simulation

Monte Carlo runs many iterations with random values generated according to specified distributions.

### 12.1. Declaring Distributions

~~~text
random_inputs {
    arrival_rate ~ Poisson(mean = 100 per_minute)
    service_time ~ Normal(mean = 200ms, stddev = 40ms)
    failure_probability ~ Uniform(0.001, 0.02)
}
~~~

Distributions in examples are hypothetical. Validate against real data and model fit before using results for decisions.

### 12.2. Run Count

~~~text
monte_carlo "capacity-risk" {
    runs = 10000
    seed = 48291
    scenario = "peak-traffic"
}
~~~

Larger run counts reduce sampling error while increasing runtime and cost. Monitor convergence rather than picking an arbitrary run count.

### 12.3. Random Seeds

Seeds allow reproducing the random number sequence of a specific implementation. Full reproducibility requires recording the PRNG algorithm, seed, simulator version, sampling order, and configuration.

### 12.4. Output Distributions

Instead of a single result, Monte Carlo produces distributions:

- Mean.
- Median.
- Percentiles.
- Variance and standard deviation.
- Threshold exceedance probability.
- Confidence intervals.

### 12.5. Law of Large Numbers

As run counts grow, sample means tend toward the distribution's expected value if statistical assumptions hold. This does not fix a flawed input model or missing key variables.

### 12.6. Correlated Inputs

Do not assume all variables are independent. For instance, order volume and processing time may correlate. Modeling correlation improperly can underestimate tail risk.

### 12.7. Rare Events

Rare events may not appear in ordinary run counts. Consider importance sampling, stress scenarios, or worst-case analysis when appropriate.

## 13. Sensitivity Analysis

Sensitivity analysis measures how much outcomes change when one or more parameters change.

### 13.1. One-at-a-Time

Varies one parameter while holding others constant. Easy to interpret, though it may miss variable interactions.

### 13.2. Local Sensitivity

Measures output changes near a specific operating point. Finite differences or derivatives can be used if the model is continuous.

### 13.3. Global Sensitivity

Explores the entire parameter domain to identify which variables contribute most to output variance. This method may require many runs.

### 13.4. Tornado Charts

Tornado charts rank variables from largest to smallest impact. They help identify which variables are worth measuring or controlling more tightly.

### 13.5. Sensitivity and Uncertainty

Sensitivity indicates which variables outputs are sensitive to. Uncertainty describes how uncertain a variable or model is. The two concepts should be presented separately.

## 14. Constraints and Invariants in Simulation

Scenarios can declare conditions that must always remain true.

### 14.1. Invariants

Example:

~~~text
invariant "balance-never-negative" {
    always account.balance >= 0
}
~~~

The simulator checks invariants after each transition or at defined checkpoints.

### 14.2. Safety Properties

A safety property states that a bad state must never occur, such as an unauthenticated transaction never being marked `SETTLED`.

### 14.3. Liveness Properties

A liveness property states that an expected progress milestone eventually occurs, such as every accepted request eventually completing or being explicitly rejected.

### 14.4. Resource Constraints

~~~text
constraint {
    active_workers <= 20
    queue_length <= 500
}
~~~

### 14.5. Violation Reports

When an invariant fails, the report should contain:

- Invariant name.
- Scenario run ID.
- Violating event or transition.
- Before and after states.
- Simulation timestamp.
- Relevant trace.

Do not report merely "constraint failed" if users need to diagnose root causes.

## 15. Simulating Rule Conflicts and Priority

In a rule DSL, multiple rules may satisfy a state simultaneously.

### 15.1. Overlap Detection

Scenario generators can search for inputs causing two rules to match simultaneously. This uncovers unintended overlaps.

### 15.2. Rule Shadowing

A rule may never activate because a higher-priority rule always captures it first. Simulators can measure activation counts and detect shadowed rules.

### 15.3. Conflict Reports

When two rules propose incompatible actions, the simulator can report a conflict rather than silently picking one outcome if policy requires clarity.

### 15.4. Salience and Agenda

If the engine uses salience or an agenda, the simulator should display activation order and reasons, not just the final outcome.

### 15.5. Termination

A rule set can activate repeatedly without stopping. Enforce firing limits, detect repeated states, or require termination conditions.

## 16. Simulating Workflows and Event Systems

With workflow DSLs, scenarios can simulate task flows and failures.

### 16.1. Task Graphs

Workflows are represented as graphs of tasks and dependencies. Simulators can use mock schedulers to run tasks subject to durations and resource constraints.

### 16.2. Failure Injection

~~~text
faults {
    at 5m: fail service "payment-api"
    probability task "send-receipt" = 0.02
}
~~~

Fault injection tests retries, timeouts, fallbacks, and compensation. Faults must be explicitly enabled in scenarios so they are not confused with production configuration.

### 16.3. Retry Behavior

Observe retry counts, backoff, completion times, and potential duplicate side effects.

### 16.4. Queues and Backpressure

Simulate producers faster than consumers to observe queue depth, rejections, dropped events, and latency.

### 16.5. Resource Contention

Set connection, worker, or quota limits to observe which tasks wait and how wait times change.

### 16.6. Compensation

For sagas or multi-step workflows, simulate failures after a side effect to verify compensation triggers properly and final state is recorded.

## 17. Results and Presentation

A simulation run should return readable and comparable results.

### 17.1. Summary

A summary may include:

- Scenario name.
- Run ID.
- Ruleset version.
- Input profile.
- Run count.
- Simulation duration.
- Outcome distribution.
- Number of invariant violations.
- Completion status.

### 17.2. Decision Traces

Traces explain each decision:

1. Inputs and state read.
2. Rules evaluated.
3. Rules matched or not matched.
4. Conflict resolution.
5. Selected outcome.
6. Simulated state transitions or actions.

### 17.3. Timelines

Timelines show events, tasks, and transitions over time. Especially helpful when ordering or delays affect outcomes.

### 17.4. Tables

Scenario tables are suitable for comparing inputs and outcomes:

| Scenario | Amount | Risk | Verified | Outcome |
|---|---:|---|---|---|
| A | 1200 | LOW | true | APPROVE |
| B | 7200 | LOW | true | MANUAL_REVIEW |
| C | 900 | HIGH | true | MANUAL_REVIEW |
| D | 900 | LOW | false | REJECT |

This is illustrative data for the stated rules, not output from a specific engine.

### 17.5. Charts

Charts can display:

- Outcome rates.
- Queue length over time.
- Latency percentiles.
- Resource utilization.
- Rule activation counts.
- Output sensitivity to inputs.

### 17.6. Uncertainty Bands

With Monte Carlo, display medians alongside percentiles or confidence intervals. Do not show only a mean line when tail risk matters.

## 18. Comparing Multiple Scenarios and Rule Versions

Comparison is one of simulation's greatest values.

### 18.1. Baseline and Candidate

Baseline is the policy currently in use; candidate is the proposed policy. Both should run over the same input set and assumptions for fair comparison.

### 18.2. Paired Simulation

In stochastic simulations, using the same random seed or identical input samples for both versions reduces sampling variance. Note that engines may consume random numbers in a different order when logic changes.

### 18.3. Outcome Diffs

Can classify:

- Outcome unchanged.
- Outcome changed from approve to review.
- Outcome changed from reject to approve.
- One version produced no decision.
- Invariant failed in only one version.

### 18.4. Rule Diffs

Compare activation counts and decision traces to identify which rule caused differences.

### 18.5. Impact Analysis

Estimate the number of records or percentage of transactions affected by the candidate. With real data, use authorized data and protect personal information.

### 18.6. Rollout Scenarios

Simulate rollouts by user cohort, tenant, or traffic percentage to evaluate transition risks.

## 19. Reproducibility and Provenance

Simulation results are valuable long-term only if we know which conditions produced them.

### 19.1. Run Manifests

A run manifest can record:

- Scenario definition version.
- Ruleset version or digest.
- Simulator version.
- Input dataset ID or digest.
- Assumptions.
- Random seed and PRNG.
- Timezone and simulation clock policy.
- Runtime/backend version.
- Configuration flags.

### 19.2. Immutable Inputs

If a dataset or ruleset changes after a run, do not reuse the same version name. Use content digests or immutable version IDs.

### 19.3. Deterministic Replay

For deterministic simulation, identical manifests and inputs must produce equivalent results. For stochastic simulation, record full seeds and sampling methods.

### 19.4. External Dependencies

Do not call uncontrolled production APIs during simulation. If external data is needed, store snapshots or use versioned fixtures for reproducibility.

### 19.5. Result Provenance

Every chart or report should link to a run ID and manifest. If users alter assumptions, create a new run instead of overwriting old results.

## 20. Controlling Side Effects and Data

Simulations may use production-like data and production-like logic, so impact must be bounded.

### 20.1. Effect Isolation

Operations that send emails, transfer funds, write to databases, or call APIs must be replaced by mock adapters or sandboxes.

### 20.2. Dry-Run Semantics

A `dry_run` flag is insufficient if code still calls external services. The runtime must ensure every effect is intercepted or denied per policy.

### 20.3. Synthetic Data

Synthetic data avoids bringing personal data into simulation environments. Generators should preserve necessary statistical properties without copying real identifiers.

### 20.4. Data Minimization

Load only fields needed by the scenario. There is no need for full customer records if rules only check risk bands and verification status.

### 20.5. Access Control

Scenarios, input datasets, traces, and reports can contain sensitive information. Separate read, execute, share, and export permissions.

### 20.6. Retention

Run outputs can grow rapidly, especially with Monte Carlo. Set appropriate retention, archival, and deletion policies.

## 21. Performance and Simulation Resource Management

Simulations may run thousands or millions of iterations.

### 21.1. Parallel Runs

Independent scenarios can run in parallel. Each run must have isolated state, random stream, and outputs.

### 21.2. Deterministic Parallelism

If results must be reproducible, split random streams by run or stable partition. Do not use a single shared mutable generator where draw order depends on thread scheduling.

### 21.3. Bounded Concurrency

Limit concurrent runs to avoid exhausting memory, CPU, or quotas.

### 21.4. Sampling

For large input spaces, sampling can be used instead of running all combinations. Document the sampling method to properly interpret coverage and uncertainty.

### 21.5. Early Stopping

Some Monte Carlo runs can stop when confidence intervals narrow sufficiently or convergence criteria are met. Stopping conditions must be transparent and results must not be interpreted as if a fixed run count completed.

### 21.6. Checkpoints

Long runs can save checkpoints to resume after failures. Checkpoints must include state, event queue, random generator state, and appropriate run manifest.

### 21.7. Cost Budgets

Limits can be placed on duration, run counts, memory, or event volumes. When exceeded, the simulator returns an `incomplete` or `budget_exceeded` status rather than reporting success with partial data.

## 22. Implementing Simulation in Java

A Java simulator can separate scenario definitions, engine, and collectors.

### 22.1. Scenario Model

~~~java
import java.util.Map;

public record Scenario(
        String id,
        String rulesetVersion,
        Map<String, Object> inputs,
        long seed
) {
}
~~~

`Map` in this example simplifies data. A typed implementation should use an explicit schema or value model rather than leaving every value as `Object`.

### 22.2. Simulation Result

~~~java
import java.util.List;
import java.util.Map;

public record SimulationResult(
        String runId,
        String outcome,
        List<String> matchedRules,
        Map<String, Object> observations,
        List<String> violations
) {
}
~~~

Results should retain the run ID and provenance so outcomes trace back to the scenario and ruleset.

### 22.3. Engine Interface

~~~java
public interface SimulationEngine {
    SimulationResult run(Scenario scenario);
}
~~~

The engine can share the production rule evaluator while requiring a separate effect adapter for simulation.

### 22.4. Event Queue

~~~java
import java.time.Duration;

public record SimulationEvent(
        Duration at,
        long sequence,
        String type,
        Object payload
) {
}
~~~

The comparator should sort by simulation time and then sequence to preserve stable ordering when events share timestamps. Payloads must be type-checked and contain no out-of-scope data.

### 22.5. Random Generator

~~~java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

RandomGenerator random =
    RandomGeneratorFactory.of("L64X128MixRandom").create(48291L);
~~~

The `RandomGenerator` API is available since Java 17. For cross-environment reproducibility, pin the specific algorithm and runtime version; saving the seed alone is insufficient if the implementation changes.

### 22.6. Isolated State

~~~java
final class SimulationContext {
    private final String runId;
    private final java.util.Map<String, Object> state;
    private final RandomGenerator random;

    SimulationContext(
            String runId,
            java.util.Map<String, Object> initialState,
            RandomGenerator random
    ) {
        this.runId = runId;
        this.state = new java.util.HashMap<>(initialState);
        this.random = random;
    }

    String runId() {
        return runId;
    }

    java.util.Map<String, Object> state() {
        return state;
    }

    RandomGenerator random() {
        return random;
    }
}
~~~

This is an illustrative example. State may require deep copies or immutable values; a shallow `HashMap` copy does not isolate nested mutable objects.

### 22.7. Effect Adapter

~~~java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}

final class SimulatedPaymentGateway implements PaymentGateway {
    @Override
    public PaymentResult authorize(PaymentRequest request) {
        return PaymentResult.approved("SIMULATED");
    }
}
~~~

The simulator injects a mock adapter to avoid real payments. In production, the real adapter is configured separately and must never be accidentally loaded into a simulation profile.

## 23. Integrating Simulation with DSL Editors and Workbenches

A workbench can let users declare, run, and explore scenarios right alongside source files.

### 23.1. Scenario Editor

Editors can support completion for inputs, events, assumptions, rule versions, and observations.

### 23.2. Validation

Language servers check types, units, variable names, and references. For instance, `amount` requires `Decimal`, `duration` requires time units, and `ruleset version` must exist.

### 23.3. Run Commands

A command can run the open scenario or selected scenarios. Clearly indicate the active profile is `simulation` and the environment has no production side effects.

### 23.4. Result Viewer

Workbenches can display decision traces, event timelines, charts, tables, and invariant violations.

### 23.5. Source Navigation

Selecting a rule in a trace can open the corresponding DSL snippet. Selecting an event can jump to the event declaration or generating input.

### 23.6. Scenario Versioning

Scenarios are artifacts that can be reviewed and managed in Git. Store assumptions, ruleset versions, and dataset references so others can re-run them.

## 24. Testing and Validating Simulators

Simulators are software too and must be tested.

### 24.1. Semantic Equivalence

Given identical deterministic inputs, the simulation evaluator must match the production evaluator when no external effects occur. Shared tests can verify rule semantics.

### 24.2. Determinism Tests

Re-run the same scenario manifest and verify identical outputs within guaranteed bounds. If floating-point arithmetic or non-deterministic concurrency exists, specify tolerances and comparison criteria.

### 24.3. Event Ordering Tests

Supply multiple events with identical timestamps and verify tie-break policies.

### 24.4. Isolation Tests

Run multiple scenarios in parallel and verify state, event queues, and random streams are not inadvertently shared.

### 24.5. Side-Effect Tests

Replace production adapters with adapters that detect external calls. Verify simulation neither sends real requests nor writes real data.

### 24.6. Boundary Tests

Verify thresholds, deadlines, retry counts, quotas, and resource limits.

### 24.7. Statistical Validation

For Monte Carlo, verify generators exhibit expected properties, run counts achieve desired precision, and results are not unusually sensitive to seeds.

### 24.8. Model Validation

Compare model behavior against observed data or domain experts. A simulator can run bug-free code yet produce wrong predictions if assumptions fail to reflect reality.

## 25. Interpreting Results and Limitations

Simulation outputs are not prophecies. They are outcomes of the chosen model, data, and assumptions.

### 25.1. Model Risk

Models may omit key variables, assume incorrect relationships, or oversimplify real behavior.

### 25.2. Input Uncertainty

Inputs may be inaccurate or distributions unstable. Present data sources and confidence levels.

### 25.3. Parameter Uncertainty

Parameters like arrival rates or failure probabilities may only be estimates. Run sensitivity analyses and multiple plausible assumptions.

### 25.4. Structural Uncertainty

Multiple ways to model the same process may exist. Explicitly note when outcomes are sensitive to model structure.

### 25.5. Correlation and Causality

Correlation between two variables in data does not prove one causes the other. Scenarios intervening on a variable need causal models or clearly explained assumptions.

### 25.6. Do Not Extrapolate Arbitrarily

Results over 100 to 200 requests/minute do not guarantee behavior at 10,000 requests/minute. Validate the model across the intended operating range.

### 25.7. Decision Support

Simulation supports decision-makers with evidence and trade-offs. Final decisions must still weigh policy, legal, ethical, and unmodeled factors.

## 26. Common Mistakes

### 26.1. Confusing Simulation with Production Dry-Run

A mode merely labeled dry-run that still calls real APIs can cause side effects. Intercept or deny effects at runtime.

### 26.2. Not Pinning Ruleset Versions

Changing rulesets makes results hard to reproduce. Record rule versions or digests in run manifests.

### 26.3. Using Unrepresentative Input Data

Overly simple scenarios or biased datasets fail to reflect operations. Choose inputs aligned with goals and document sources.

### 26.4. Not Saving Assumptions

Storing only outputs without assumptions prevents others from understanding the conditions behind results.

### 26.5. Using a Random Seed Without Pinning the PRNG

The same seed with a different algorithm or sampling order generates a different sequence. Save both the generator and configuration.

### 26.6. Not Isolating State Between Runs

Scenarios can interfere via mutable state, caches, or queues. Create isolated contexts and perform full resets.

### 26.7. Ignoring Event Ordering

Simultaneous events or late arrivals can alter outcomes. Define tie-breaking and late-event policies.

### 26.8. Looking Only at Final Outcomes

Outcomes do not explain why rules were chosen. Capture rule traces, state transitions, and event timelines.

### 26.9. Running Too Few Monte Carlo Iterations

Estimates from small samples fluctuate widely, especially for rare events. Evaluate confidence intervals and convergence.

### 26.10. Assuming Variables Are Independent

Input variables may be correlated. Improper independence assumptions can underestimate tail risk.

### 26.11. Reading Charts Without Viewing Uncertainty

Mean curves can hide bad percentiles or threshold exceedance probabilities. Display distributions when tail risk matters.

### 26.12. Not Validating the Model Against Reality

The simulator can execute accurately while the model is wrong. Compare predictions against observations and update assumptions.

### 26.13. Using Production Secrets or Unnecessary Personal Data

Simulations should use synthetic data or authorized snapshots, with restricted access and retention.

### 26.14. Setting No Budget

Parameter sweeps or Monte Carlo can spawn millions of runs. Set resource bounds and report `incomplete` when stopped early.

## 27. Workflow for Building Scenario Simulations

An implementation workflow may include:

1. **Define the question.** Clarify whether exploring decisions, risks, performance, or policy changes.
2. **Choose model scope.** Identify rulesets, states, events, and dependencies to simulate.
3. **Define data.** Select inputs, datasets, distributions, and anonymization levels.
4. **Record assumptions.** Define fixed conditions, bounds, and parameter sources.
5. **Design scenario DSL.** Declare initial state, inputs, events, faults, and observations.
6. **Select simulation model.** Deterministic, discrete-event, time-stepped, Monte Carlo, or agent-based.
7. **Isolate side effects.** Use mock adapters or sandboxes for all external operations.
8. **Pin versions and seeds.** Record ruleset, simulator, dataset, PRNG, and configuration.
9. **Run baseline.** Produce reference results and store the manifest.
10. **Run variations.** What-if, parameter sweeps, scenario matrices, or random sampling.
11. **Collect traces and metrics.** Record outcomes, rule activations, state changes, and invariants.
12. **Compare and analyze.** Compute deltas, sensitivity, uncertainty, and confidence intervals.
13. **Validate the model.** Cross-check with observed data or domain experts.
14. **Store and share results.** Attach run IDs, provenance, access controls, and retention.
15. **Make conditional decisions.** Document model limitations and assumptions to monitor upon deployment.

## 28. Self-Check Questions

1. What is scenario simulation and how does it support rules and decision DSLs?
2. Distinguish live execution, rule testing, and simulation.
3. Which components does a scenario need to be reproducible?
4. Distinguish deterministic, what-if, discrete-event, time-stepped, Monte Carlo, and agent-based simulation.
5. Why should the compiler keep ruleset semantics consistent between simulation and production?
6. What roles do initial state, transitions, and snapshots play?
7. How do event ordering, duplicate events, and late events affect simulation?
8. How does a simulation clock differ from a wall-clock?
9. How do what-if analysis, parameter sweeps, and scenario matrices differ?
10. What trade-offs exist between full factorial and pairwise testing?
11. Why does Monte Carlo use random seeds and input distributions?
12. Why must correlations between input variables be considered?
13. What does sensitivity analysis tell us, and how does it differ from uncertainty analysis?
14. How do invariants, safety properties, and liveness properties differ?
15. How can a simulator detect rule overlap, conflict, and shadowing?
16. Why must state and effect adapters be isolated across scenario runs?
17. What information must a run manifest store to support reproducibility?
18. Describe how to compare a current ruleset and a candidate ruleset over the same set of scenarios.
19. Which metrics help evaluate Monte Carlo results and model reliability?
20. Design a scenario simulating workflow load with retries, timeouts, queues, and service failures; state assumptions, observations, and invariants.
