# Incremental Migration from Existing Code to Contract-Backed Specifications

A running system typically already contains numerous business rules in loops, `if/else` statements, dynamically concatenated SQL, callbacks, background jobs, and scattered configuration. When migrating toward declarative programming, a team may want to consolidate those rules into queries, predicates, constraints, DSLs, or desired state. Replacing everything at once is usually risky: legacy behavior may not be fully understood, real-world data contains edge cases, and other systems often depend on details that were never documented in a contract.

A safe path starts by clarifying current behavior, identifying replaceable boundaries, writing contracts for inputs and outputs, and migrating one small slice at a time. Each new piece is verified on the same data as the legacy part, observed in a real environment, and promoted to primary authority only after meeting cutover criteria. The legacy path is retained as a fallback for a defined window, then retired once evidence confirms no consumers still depend on it.

This article explains how to migrate incrementally from existing code to contract-backed specifications. We move from characterization tests and invariants, through separating pure logic from side effects, building adapters and anti-corruption layers, running shadow comparisons, shifting traffic by cohort, managing contract versions, handling schemas and rollbacks, and bringing the process into operational governance. The examples connect SQL, Java Stream, logic/constraints, DSLs, and desired-state configuration within a single evolutionary methodology.

## 1. Why Not Replace Everything at Once?

Legacy code often embeds undocumented business knowledge. A conditional branch may exist to handle historical data; the call order of services may guarantee a side effect; a SQL query may rely on database collation or triggers. Rewriting declaratively without uncovering those details can yield a simpler-looking system that produces different behavior.

Incremental migration helps to:

- limit the blast radius of each change;
- verify each contract against real data;
- keep the ability to revert to a known version;
- pinpoint the exact step that introduces a discrepancy;
- divide the migration into reviewable, measurable increments;
- allow operations teams to learn how to observe the new engine before increasing load.

### 1.1. The Goal Is to Change Representation While Preserving the Contract

Sequential code describes steps to execute. A declarative specification describes conditions, results, or desired state. When changing the representation, what must be preserved is the system's observable public behavior: outputs, errors, access permissions, data effects, guaranteed ordering, and effective timing.

### 1.2. Not All Legacy Code Needs to Become a DSL

A sequential routine may remain a better fit if it coordinates side effects, manages transactions, or performs order-dependent operations. You can keep that orchestration and migrate only the pure rules into predicates, queries, or constraints. Choosing the right boundary matters more than forcing everything into a declarative language.

## 2. Contracts Are the Starting Point of Migration

A contract describes what consumers are permitted to send, what providers commit to return, and which invariants must always hold.

An order-processing contract might include:

| Component | Questions |
|---|---|
| Input contract | Which fields are required? What are the types, units, value domains, and nullability? |
| Precondition | What must hold true before evaluation? |
| Postcondition | What results are guaranteed upon successful processing? |
| Invariant | What must always remain true before and after processing? |
| Error contract | How are invalid inputs, dependency failures, or missing data represented? |
| Effect contract | Are database writes, event emissions, or service calls performed? |
| Compatibility | Which consumer versions can use this contract? |

### 2.1. Precondition

For example: `orderId` is non-empty, `currency` is supported, and `total` is non-negative. If a precondition fails, the system must reject in a defined way rather than silently fixing data.

### 2.2. Postcondition

For example: if the decision is `APPROVED`, all mandatory approval conditions are satisfied; if `REJECTED`, the result includes an appropriate reason code.

### 2.3. Invariant

For example: an `orderId` has at most one active decision for a given policy version; total amounts in a given currency cannot be negative; emitted events must reference a committed decision.

### 2.4. A Contract Is More Than a Function Signature

Java types or JSON schemas describe data shape but are insufficient to describe semantics. Two fields of type `BigDecimal` can carry different units. A timestamp can be event time or processing time. Contracts must record distinctions with business meaning.

## 3. Surveying Legacy Behavior Before Rewriting

Before replacing an implementation, capture the behavior currently in use. Do not rely solely on what the original authors recall intending.

### 3.1. Find Entry Points and Consumers

Identify:

- APIs, jobs, message handlers, or UIs invoking the logic;
- which modules construct inputs;
- which systems read outputs;
- where data is written or events are emitted;
- existing retries, timeouts, and fallbacks;
- configuration flags that alter execution branches.

The goal is to map the behavior's boundary, not to re-read the entire codebase.

### 3.2. Record Observable Behavior

For each scenario, capture inputs, outputs, errors, side effects, and critical ordering. Pay special attention to cases handled via workarounds or historical data fixes.

### 3.3. Characterization Tests

Characterization tests document what the current system actually does. They are valuable when it is not yet certain whether legacy behavior is business-correct.

~~~java
@Test
void recordsCurrentDecisionForBoundaryOrder() {
    Order order = new Order(
            "O-1042",
            new BigDecimal("100000.00"),
            Status.READY
    );

    Decision actual = legacyApprovalService.decide(order);

    assertEquals(Decision.APPROVED, actual);
}
~~~

This is an illustrative example: initial expected values should be derived from observed outputs and confirmed with the owner before being treated as an official contract.

### 3.4. Distinguishing Characterization from Approval Tests

Characterization tests freeze current behavior. Approval tests or contract tests confirm desired behavior. If legacy behavior is buggy, do not immortalize it simply because the test passes. Document which cases are kept for compatibility and which are intentional bug fixes.

## 4. Selecting a Small Slice with Clear Boundaries

Do not scope migration by lines of code. Choose a rule or capability that has:

- well-defined inputs;
- verifiable outputs;
- identifiable consumers;
- isolatable side effects;
- a data scope small enough to compare;
- a realistic rollback path.

For example, you can migrate the rule determining order eligibility into a separate specification before migrating state writes and event emission.

### 4.1. Start Where Dependencies Are Minimal

A pure calculation or report filter is usually easier to extract than a payment flow with multiple transactions and side effects. Success on the first slice validates adapter architecture, logging, and contract tests before tackling higher-risk parts.

### 4.2. Do Not Pick a Slice Just Because It Looks Clean

A rule spanning multiple modules may be hard to migrate even if its expression is short. Prioritize boundaries that are controllable and have clear owners.

## 5. Separating Decisions from Side Effects

A key step is separating the part that answers "what should be done?" from the part that executes the action.

Legacy code example:

~~~java
void approve(Order order) {
    if (order.total().compareTo(MIN_TOTAL) >= 0
            && order.status() == Status.READY) {
        repository.updateStatus(order.id(), Status.APPROVED);
        eventBus.publish(new OrderApproved(order.id()));
    }
}
~~~

This can be split into two parts:

~~~java
Decision decide(ApprovalPolicy policy, ApprovalFacts facts) {
    boolean eligible =
            facts.total().compareTo(policy.minimumTotal()) >= 0
            && policy.eligibleStatuses().contains(facts.status());

    return eligible ? Decision.APPROVED : Decision.REJECTED;
}
~~~

~~~java
void applyDecision(Order order, Decision decision) {
    if (decision == Decision.APPROVED) {
        repository.updateStatus(order.id(), Status.APPROVED);
        eventBus.publish(new OrderApproved(order.id()));
    }
}
~~~

The first part is a pure decision if `ApprovalFacts` is immutable and performs no I/O. The second part orchestrates side effects. You can replace the implementation of `decide` with a declarative specification without altering the commit mechanism.

### 5.1. Why Is This Boundary Useful?

- Rules can be tested without a database or message broker.
- Old and new decisions can run on the same snapshot.
- Policies can be reviewed separately from transactions.
- A single place remains responsible for executing side effects.

### 5.2. Do Not Turn Mutable Data into Implicit Input

If an evaluator reads directly from an entity undergoing concurrent updates, the same specification may observe different values between two reads. Create immutable or transactionally consistent facts/snapshots so decisions rest on a deterministic context.

## 6. Creating Named, Versioned Specifications

A specification should clearly express the rule, required data, and policy version.

~~~java
record ApprovalFacts(
        String orderId,
        BigDecimal total,
        Status status,
        String currency) {
}

record ApprovalPolicy(
        String version,
        BigDecimal minimumTotal,
        Set<Status> eligibleStatuses) {
}

record ApprovalResult(
        Decision decision,
        String policyVersion,
        String reasonCode) {
}
~~~

An evaluator can accept policy and facts:

~~~java
ApprovalResult evaluate(
        ApprovalPolicy policy,
        ApprovalFacts facts) {

    if (!policy.eligibleStatuses().contains(facts.status())) {
        return new ApprovalResult(
                Decision.REJECTED,
                policy.version(),
                "STATUS_NOT_ELIGIBLE"
        );
    }

    if (facts.total().compareTo(policy.minimumTotal()) < 0) {
        return new ApprovalResult(
                Decision.REJECTED,
                policy.version(),
                "BELOW_MINIMUM"
        );
    }

    return new ApprovalResult(
            Decision.APPROVED,
            policy.version(),
            "ELIGIBLE"
    );
}
~~~

This is still a sequential evaluator implementation; the policy has been extracted into structured data. The next step can express the same policy using a DSL, rule engine, or query without changing the consumer contract.

### 6.1. Naming Policies

Policy names should reflect business intent, such as `OrderApprovalPolicy`, rather than technical labels like `RuleSet2`. Names and versions help logs, audits, and incident reports identify which rule produced a decision.

### 6.2. Distinguishing Policy from Facts

Facts describe the object being evaluated. Policy describes the rules applied. Mixing the two hampers reuse, auditing, and replaying historical decisions.

## 7. Translating Each Type of Logic to an Appropriate Representation

There is no single declarative representation for all problems. Choose based on the shape of the rule and the semantics that must be preserved.

| Existing Logic | Suitable Representation | Migration Considerations |
|---|---|---|
| Data filtering and aggregation | SQL/query specification | `NULL`, duplicates, ordering, transaction isolation |
| Collection transformation | Java Stream or functional pipeline | Encounter order, laziness, parallelism, side effects |
| Inference rules | Logic/rule engine | Priority, conflict resolution, termination |
| Satisfaction problems | Constraint model | Domain, objective, timeout, selected solution |
| Business-configured conditions | DSL with grammar and type checking | Version, validation, error locations, permissions |
| Infrastructure or workflow state | Desired-state specification | Reconcile, drift, idempotency, eventual convergence |

### 7.1. SQL: Bringing Queries Under a Data Contract

When moving filtering loops into SQL, explicitly define:

- source tables and fields;
- join keys;
- nullability;
- bag/set semantics;
- `ORDER BY` if order must be guaranteed;
- transaction and isolation level;
- parameter binding;
- access permissions.

Do not replace a loop with a query merely because the query is shorter. Check the execution plan and semantics on the real database.

### 7.2. Java Stream: Declaring Transformations

A sequence of loops can become `map`/`filter`/grouping if lambdas do not hide I/O or mutation. Compare results on both duplicates and ordering guaranteed by the API.

### 7.3. Logic and Constraints: Declaring Relations

Separate variable domains, constraints, and objectives from search procedures. Verify the solution set or selected solution against the contract. Do not rely on constraint order if the solver may use different heuristics.

### 7.4. DSL: Building a Bounded Language

Include only the necessary operators, fields, and functions in the DSL. Ensure the parser, semantic validation, and evaluator share one contract; do not allow the DSL to invoke arbitrary host code.

### 7.5. Desired State: Describing Target State

A controller can receive desired state and reconcile it against actual state. The contract must clarify ownership, drift policy, convergence time, permissions, and behavior when dependencies are not yet ready.

## 8. Keeping Legacy Code Behind an Adapter

An adapter allows existing consumers to call a stable interface while the implementation behind it changes.

~~~java
interface ApprovalDecider {
    ApprovalResult decide(ApprovalFacts facts);
}

final class LegacyApprovalAdapter implements ApprovalDecider {
    private final LegacyApprovalService legacy;

    @Override
    public ApprovalResult decide(ApprovalFacts facts) {
        Decision decision = legacy.decide(toLegacyOrder(facts));
        return mapLegacyResult(decision);
    }
}
~~~

Later, a `DeclarativeApprovalAdapter` implementing the same interface can be added. Consumers do not need to know whether decisions come from legacy code or the new evaluator.

### 8.1. Anti-Corruption Layer

An anti-corruption layer translates between old and new models so legacy terminology, nullability, or lifecycles do not leak into the new domain. For example, integer status codes in an old database can be mapped to an enum in the new domain.

### 8.2. Adapters Should Not Swallow Mapping Errors

If a legacy value cannot be mapped, return an explicit error or route to quarantine according to the contract. Never map unknown values to a default enum, as that turns a data error into a falsely valid decision.

### 8.3. Keep Adapters Thin

If an adapter accumulates business rules, the team ends up with two decision points. Keep adapters focused on data translation and communication; policies should have a single owner.

## 9. Using the Strangler Pattern to Replace Piece by Piece

The strangler pattern places a routing boundary in front of the old and new implementations. Traffic shifts gradually by capability, tenant, transaction type, or data cohort.

~~~mermaid
flowchart TD
    C["Existing consumers"] --> F["Stable facade / router"]
    F -->|"legacy cohort"| L["Legacy implementation"]
    F -->|"migrated cohort"| N["Declarative implementation"]
    L --> O["Shared contract output"]
    N --> O
    O --> S["Existing downstream systems"]
~~~

### 9.1. Migrating by Capability

For example, migrate eligibility evaluation first, then pricing, then orchestration. Each capability has its own contract and rollout.

### 9.2. Migrating by Cohort

You can start with an internal tenant, non-sensitive data, or a small traffic percentage. Cohort assignment must be deterministic so the same entity does not flip back and forth between two policies within a single workflow.

### 9.3. Routing Must Be Audited

Log the routing decision, policy version, implementation version, and cohort. When a mismatch occurs, you must know which path the request took.

### 9.4. Avoid Dual Ownership of the Same Rule

During transition, old and new may coexist, but there must be a single source of truth for authoritative decisions. Allowing both to mutate state easily causes races and nondeterministic results.

## 10. Running in Shadow Mode to Compare Before Shifting Authority

Shadow mode runs the new implementation on the same inputs as the old implementation, while allowing only one side to produce official side effects.

~~~mermaid
flowchart LR
    I["Same immutable input"] --> L["Legacy evaluator"]
    I --> N["New declarative evaluator"]
    L --> C["Compare decisions"]
    N --> C
    L --> E["Authoritative result"]
    C --> M["Mismatch metrics and samples"]
~~~

### 10.1. Shadow Mode Must Use the Same Snapshot

Both evaluators need identical facts, policy context, clock, and schema version. If one evaluator queries the database a second time after data mutates, mismatches no longer reflect implementation differences.

### 10.2. Shadow Mode Must Not Duplicate Side Effects

Do not let both implementations send emails, charge money, write state, or emit real events. The new evaluator only computes results and sends comparison outputs to a safe observation sink.

### 10.3. Comparing by Contract

Compare decisions, reason codes, output fields, errors, and guaranteed effects. If reason text is not part of the stable contract, compare reason codes rather than message strings.

### 10.4. Classifying Mismatches

Each mismatch should be tagged with a preliminary cause:

- differing specification or mapping;
- differing input data/context;
- differing SQL/Java/DSL semantics;
- engine or adapter bug;
- undocumented assumption not captured in the contract.

Do not ignore mismatches simply because their percentage is small. A rare case may involve money, access control, or compliance data.

## 11. Using Contract Tests and Differential Tests

Contract tests verify that an implementation satisfies its contract. Differential tests run old and new implementations on the same inputs and compare outputs.

### 11.1. Contract Tests for Inputs and Outputs

Verify:

- required fields and nullability;
- types, units, and value domains;
- reason codes;
- error codes;
- invariants;
- policy versions;
- serialization/deserialization.

### 11.2. Differential Tests

~~~java
for (ApprovalFacts facts : fixtures) {
    ApprovalResult oldResult = legacyAdapter.decide(facts);
    ApprovalResult newResult = declarativeAdapter.decide(facts);

    assertEquals(oldResult.decision(), newResult.decision());
}
~~~

Compare only the fields the contract requires to stay identical. If the migration intentionally fixes a bug, that fixture needs an owner-approved expected result rather than forcing new to always match old.

### 11.3. Property-Based Tests

Generate inputs across the data domain, including boundaries, `NULL`s, duplicates, and out-of-range values. Verify policy invariants and compare old/new on inputs where legacy behavior is well-defined.

### 11.4. Metamorphic Tests

Check relationships such as adding a tautological condition does not change the result, or reordering two pure predicates does not change the result. Apply only laws valid for the actual semantics and context.

### 11.5. Maintaining a Regression Corpus

Every confirmed mismatch should become a small, reproducible fixture. Record source, schema, policy version, input, expected output, and engine version.

## 12. Data and Schema Compatibility During Transition

A new policy may require fields or data types missing from the legacy schema. Do not change producers and consumers simultaneously if they deploy independently.

### 12.1. Expand-Contract Migration

A common sequence:

1. **Expand:** add new fields or schemas in a compatible manner.
2. **Dual-read or backfill:** read old and new data, check parity.
3. **Switch:** move consumers to the new fields.
4. **Observe:** monitor errors and completeness.
5. **Contract:** remove old fields once confirmed no consumers remain.

### 12.2. Backfills Must Be Safely Repeatable

Backfills need checkpoints, batch sizes, idempotency, and error resumption. Specify a clear snapshot or cutoff so records created during the backfill are not missed.

### 12.3. Schema Evolution

Adding optional fields can stay compatible with old consumers if serializers and schema registries support it. Changing types, unit meanings, or enums usually requires a new version and controlled migration.

### 12.4. Do Not Use Defaults to Mask Missing Data

If a new field is absent in legacy data, a default is only valid when the business confirms that meaning. Arbitrary defaults can cause the new policy to make wrong decisions silently without reporting errors.

## 13. Versioning Specifications and Policies

A specification is an artifact with a lifecycle. When policies change, you must know which version produced which decision.

### 13.1. Separating Schema Version from Policy Version

Schema version describes data shape. Policy version describes business rules. The two versions can evolve independently.

Example:

~~~json
{
  "policy_id": "order-approval",
  "policy_version": "2.1",
  "schema_version": "3",
  "effective_from": "2026-12-01T00:00:00Z"
}
~~~

### 13.2. Historical Decisions Must Retain Provenance

Store the policy version, input snapshot/reference, evaluation timestamp, and implementation version as required for auditing. Storing only `APPROVED` makes it difficult later to explain why that decision was reached.

### 13.3. Do Not Mutate Published Policy Versions in Place

If a policy version has already been used for real decisions, changing its content while keeping the same version number destroys reproducibility. Create a new version and define its effective time.

### 13.4. Backward and Forward Compatibility

Test old consumers reading new schemas, new consumers reading old data, and how new policies handle missing fields. Compatibility must be tested via a version matrix, not merely assumed because the serializer throws no exceptions.

## 14. Cutover: Shifting Decision Authority

Once shadow and contract tests pass, gradually promote the new implementation to the primary path.

A cutover plan should define:

- entry criteria;
- cohorts or traffic percentages;
- monitored metrics;
- mismatch/error/latency thresholds;
- who has authority to halt the rollout;
- rollback procedure;
- handling of in-flight requests;
- how data consistency is maintained.

### 14.1. Ramp Traffic in Stages

For example, roll out at 1%, 5%, 25%, 50%, then 100%. These percentages are illustrative; choose steps based on blast radius and enough data volume to detect issues.

### 14.2. Do Not Advance Based Solely on Aggregate Metrics

Track mismatches by policy version, cohort, data type, and reason code. A low overall rate can hide a customer segment or transaction type failing 100% of the time.

### 14.3. Wait Through Enough Business Cycles

A rule running monthly or depending on rare events requires a longer observation window than a continuously hit endpoint. Set rollout durations according to data and business cycles.

## 15. Rollback and Handling Already-Created Data

Rolling back code does not automatically undo side effects that already occurred.

### 15.1. Distinguishing Implementation Rollback from Data Rollback

- Implementation rollback: switch the router back to the legacy adapter.
- Data rollback: restore or compensate incorrectly written data.
- Policy rollback: re-select the active policy version.

These three require separate plans.

### 15.2. Do Not Delete Outputs Just Because Implementations Changed

If the new decision already emitted events or triggered downstream workflows, determine how far consumers have processed them. Compensating actions or correction events may be needed instead of direct deletion.

### 15.3. Idempotency and Deduplication

Each critical side effect should have an idempotency key or business key so retries/cutovers do not duplicate transactions. Deduplication must have a defined retention window and scope.

### 15.4. Outbox for Database and Events

When state commits and event emissions must stay consistent, a transactional outbox can persist events in the same transaction as business data. A publisher sends events after commit; consumers must be idempotent because delivery may repeat.

## 16. Dual Writes and Common Risks

Dual writing writes the same change to two places or models during migration. It risks diverging states if one write succeeds and the other fails.

### 16.1. Do Not Treat Two Consecutive Writes as One Transaction

~~~java
legacyRepository.save(oldModel);
newRepository.save(newModel);
~~~

If the second call fails, the two models become out of sync. If two systems do not share a transaction, you need an outbox, CDC, idempotent retries, or a single clear source of truth.

### 16.2. Prefer One Sync Direction Per Phase

In each phase, designate one place as the primary data source; update the other via replication or projection. Avoid letting both sides edit the same fields.

### 16.3. Monitor Reconciliation Lag

Measure pending sync record counts, oldest pending record age, retry counts, and per-key mismatches. Establish alert thresholds and reproducible drift-repair procedures.

### 16.4. Define an End Date for Dual Writes

Dual writes should not become a permanent state. Set a target end date, parity criteria, and an owner responsible for removing the legacy write path.

## 17. Integrating SQL, Stream, DSL, and Desired State with Existing Systems

A system may use multiple declarative forms within the same architecture. Contracts at the boundaries between them must align.

~~~mermaid
flowchart TD
    A["Legacy application"] --> B["Stable domain contract"]
    B --> C["Specification registry"]
    C --> D["SQL query adapter"]
    C --> E["Java Stream evaluator"]
    C --> F["DSL / rule evaluator"]
    C --> G["Desired-state controller"]
    D --> H["Data store"]
    E --> I["In-memory / event pipeline"]
    F --> J["Decision result"]
    G --> K["Managed resources"]
~~~

### 17.1. Use Backend-Neutral Contracts

The domain contract should define types, units, nullability, error codes, and semantics. Adapters handle translation to SQL, Java, DSLs, or controller APIs.

### 17.2. Do Not Assume Backends Are Naturally Equivalent

SQL has `UNKNOWN` for `NULL`; Java `Boolean` only has `true`/`false`; a DSL may define custom null semantics; a desired-state engine converges asynchronously. Specify explicit mappings and test parity.

### 17.3. Separate Read Paths and Write Paths

Read/query paths can often migrate first because they are easy to shadow and compare. Write paths additionally require transactions, idempotency, auditing, and rollback; migrating them after read contracts stabilize reduces risk.

### 17.4. Adapters Are Critical Boundaries

Adapters translate models and semantics at the boundary. They are also where permissions, timeouts, retries, parameter binding, and error mapping are enforced. Do not let backend details leak into the domain contract.

## 18. Observing and Measuring Migration

Migration needs dedicated dashboards so the team knows how the new implementation is behaving.

Useful metrics:

- traffic split across legacy/new and policy versions;
- decision mismatch count/rate;
- input validation failures;
- unknown fields or schema versions;
- p50/p95/p99 latency;
- timeouts and dependency errors;
- duplicate effects or idempotency hits;
- outbox lag and reconciliation lag;
- rollback count;
- remaining consumers calling the legacy path.

### 18.1. Log Decisions with Provenance

Each decision should log decision ID, policy ID/version, implementation version, correlation ID, reason code, and timestamp. Avoid logging full sensitive payloads if pseudonymized keys suffice for investigation.

### 18.2. Track Meaningful Mismatches

Each mismatch needs enough sample data to reproduce: policy version, input snapshot/reference, old result, new result, and reason code. Restrict access and retention for these samples.

### 18.3. Track Legacy Consumers

Before deleting the old adapter, measure request counts and caller identities. Legacy code may still be invoked by batch jobs, operational scripts, or infrequent consumers.

## 19. Security and Permissions During Transition

Declarative specifications can make rules easier to edit, while also changing who has permission to alter behavior.

### 19.1. Permission to Edit Policy Does Not Equal Permission to Deploy Code

If business users can edit a DSL, enforce permissions per policy, field, operator, and environment. Never allow a new policy to access data or functions outside an allowlist.

### 19.2. Validate Before Publishing

A new policy must pass parsing, type checking, semantic validation, contract tests, and appropriate approvals before taking effect.

### 19.3. Audit Changes

Record who changed what, why, previous/next versions, approvers, and effective timestamps. Policies affecting finances or access control require stricter review workflows.

### 19.4. Separate Environments

Allow testing policies against fixtures or anonymized data before deploying to production. Do not use shadow mode as an excuse to copy sensitive data into unauthorized environments.

## 20. Ownership Governance and Specification Lifecycles

Each specification needs a technical owner and a business owner.

The business owner is responsible for confirming semantics and effective dates. The technical owner is responsible for parsers/evaluators, compatibility, performance, security, and operations.

A lifecycle might include:

1. Draft;
2. Review;
3. Validated;
4. Approved;
5. Scheduled;
6. Active;
7. Deprecated;
8. Retired.

### 20.1. Review Content, Not Just Syntax

A DSL that parses cleanly can still express the wrong rule. Reviews require input/output examples, boundaries, `NULL`s, permissions, and downstream impacts.

### 20.2. Prevent Silent Mutation of Production Policies

Active policies should be immutable per version. Changes create a new version with an audit trail.

### 20.3. Deprecation with Notice and Deadlines

Notify consumers of the deprecated version, migration milestones, and how to detect remaining callers. Delete only once evidence shows zero traffic and owners have signed off.

## 21. Phased Migration Plan

A general plan:

| Phase | Activities | Exit Criteria |
|---|---|---|
| 1. Discover | Identify consumers, data flows, side effects, and current behavior | Boundary diagram and owners established |
| 2. Characterize | Record fixtures, expected/actual outputs, and edge cases | Characterization suite exists |
| 3. Contract | Define inputs, outputs, errors, invariants, and versions | Contract approved by owners |
| 4. Extract | Separate pure decisions from effects and introduce adapters | Legacy path still runs; independent tests pass |
| 5. Implement | Build new evaluator/specification | Contract tests pass |
| 6. Shadow | Run comparisons on identical inputs | Mismatches explained and within approved thresholds |
| 7. Canary | Shift a small cohort | Metrics stable across a business cycle |
| 8. Cutover | Ramp traffic and transfer ownership | New path is authoritative |
| 9. Retire | Decommission legacy consumers, remove adapters, and clean up | Zero dependencies remain; rollback window closed |

### 21.1. Define Exit Criteria Before Starting

Each phase needs measurable criteria. For example, shadow mode is not complete simply because it ran for seven days; define sample counts, cohorts, mismatch classes, error rates, and transaction types that must be covered.

### 21.2. Do Not Equate 100% Parity with Business Correctness

If the legacy implementation has a confirmed bug, the new path may intentionally differ. That mismatch needs a new expected result, owner approval, and a migration note. Parity is only the target for behavior that must be preserved.

### 21.3. Retirement Is Planned Work

Removing legacy code requires checking callers, dashboards, alerts, documentation, runbooks, permissions, and stored data. Simply stopping routing without removing dependencies leaves the system carrying the operational cost of both approaches.

## 22. End-to-End Example: Migrating an Order Approval Rule

Suppose a legacy system uses a Java service to approve orders, persist status, and emit events.

### Step 1: Capture Current Behavior

Create fixtures covering `READY`/`PENDING` statuses, totals below/at/above the threshold, different currencies, missing fields, and duplicate requests. Confirm expected outcomes with the business owner.

### Step 2: Define the Contract

Input is immutable `ApprovalFacts`; output is `ApprovalResult` containing decision, reason code, and policy version. Data errors are distinguished from dependency failures.

### Step 3: Separate Decisions from Effects

The legacy service continues writing to the database and publishing events, but delegates evaluation to `ApprovalDecider`. This provides the seam to swap evaluators.

### Step 4: Build the New Policy

The policy declares `minimumTotal`, `allowedStatuses`, and currency rules. A validator checks types, domains, and completeness before the policy is published.

### Step 5: Run Differential/Shadow Evaluation

Given the same `ApprovalFacts`, run both the legacy decision and the declarative evaluator. Only the legacy result commits; the new result is used to measure mismatches.

### Step 6: Analyze Mismatches

If the new path rejects an order whose total equals the threshold, check greater-than vs. greater-than-or-equal operators. If mismatches only occur on different currencies, check units and conversions. If they only occur on `NULL` fields, check the nullability contract.

### Step 7: Canary and Cutover

Route a small cohort to the new evaluator. The router records policy version and implementation path. Monitor mismatches, latency, error rates, and downstream events.

### Step 8: Retire the Legacy Rule

After all cohorts have migrated, legacy callers have zero traffic, and the rollback window closes, remove the old rule. Retain policy history and audit records to reproduce historical decisions.

## 23. Common Migration Mistakes

- **Rewriting before understanding behavior:** misses historical exceptions or implicit contracts.
- **Treating legacy output as absolute truth:** preserves known bugs.
- **Migrating decisions and side effects simultaneously:** makes mismatch attribution and rollback difficult.
- **Skipping adapters:** forces all consumers to change at once.
- **Dual writes without a source of truth:** causes diverging data and race conditions.
- **Shadow mode with side effects:** sends emails or writes data twice.
- **Comparing across two different snapshots:** mismatches do not reflect implementation differences.
- **Unversioned policies:** makes historical decisions unexplainable.
- **Breaking schema changes for old consumers:** requires synchronized deployments across services.
- **Using defaults to mask missing fields:** turns data errors into falsely valid decisions.
- **Shifting 100% traffic too early:** enlarges blast radius before sufficient observation.
- **No data rollback plan:** code reverts while bad data remains.
- **Letting adapters hold business rules:** creates a second competing implementation.
- **Never retiring the legacy path:** forces the system to maintain two execution paths indefinitely.

## 24. Self-Check Exercises

### Exercise 1: Choosing a Migration Slice

A service has 12 business branches and 4 side effects. Pick the first part to migrate into a specification, state its input/output contract, and justify your choice.

### Exercise 2: Characterization Tests

Design fixtures for an approval rule involving monetary thresholds, status, and currency. Which cases capture legacy behavior, and which require owner confirmation for new expected results?

### Exercise 3: Separating Decisions and Effects

Refactor a method that simultaneously validates conditions, writes to a database, and publishes an event. Identify the pure core, the effect boundary, and how transactions are preserved.

### Exercise 4: Shadow Execution

A new evaluator differs from the legacy evaluator on 0.2% of requests. Classify potential mismatch causes, determine which samples to store, and explain why a small percentage cannot be automatically ignored.

### Exercise 5: Schema Migration

A new policy requires a `riskScore` field missing from historical data. Design the expand, backfill, dual-read, switch, and contract steps; specify which defaults are permitted.

### Exercise 6: Dual Writes

Two repositories do not share a transaction. A legacy write succeeds while the new-model write fails. Propose the source of truth, retries, outbox/CDC, and reconciliation strategy.

### Exercise 7: Versioning

A policy changes its threshold from 100,000 to 120,000. How do you determine which policy applies to decisions before and after the effective time?

### Exercise 8: Rollback

The new path already emitted events downstream before a bug was discovered. Explain the differences between code rollback, correction events, and data repair.

### Exercise 9: Exit Criteria

Define measurable exit criteria for shadow, canary, cutover, and retirement of a new query engine.

## 25. Key Takeaways

Migrating from existing code to contract-backed specifications is a controlled evolutionary process. Start by understanding and capturing behavior, defining inputs/outputs/invariants, selecting a small slice, separating pure decisions from side effects, and placing adapters at boundaries. Then run contract tests, differential tests, and shadow execution on identical snapshots before shifting traffic.

Every specification needs an owner, version, effective time, and provenance. Schema migration, dual writes, rollback, and cleanup require separate plans; rolling back code does not automatically undo already-written data or emitted events. Shift one cohort at a time, observe mismatches and metrics, and retire the legacy implementation only after no consumers remain and the rollback window has closed. SQL, Java Stream, logic/constraints, DSLs, and desired state can coexist cleanly when they share clear contracts and adapters preserve semantics at every boundary.
