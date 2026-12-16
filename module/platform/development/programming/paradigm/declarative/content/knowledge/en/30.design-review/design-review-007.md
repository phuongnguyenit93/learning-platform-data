# Identifying Complex Configuration, Overreaching DSLs, and Hidden Dependencies

A long configuration is not automatically a bad design, and a DSL with many operators is not automatically overreaching. Problems arise when readers can no longer describe the goal using domain concepts, have to trace multiple control branches to guess outcomes, or need knowledge of undeclared environment state to understand what the program will do.

Declarative design reviews must spot three risk categories:

1. **Complex configuration:** configuration data begins accumulating branches, expressions, cross-references, and precedence rules; operators struggle to know the effective value.
2. **Overreaching DSLs:** a domain language evolves into a general-purpose programming language with loops, mutable state, service calls, and unpredictable control flow.
3. **Hidden dependencies:** results depend on clocks, locales, environment variables, registration order, runtime schemas, feature flags, caches, or external services that are absent from the input contract.

These three categories often appear together. An overly broad DSL can introduce hidden dependencies; overly flexible configuration can turn into an untestable control program. The review goal is clarifying boundaries: what is data, what is rules, what is execution mechanism, and which contexts can alter outcomes.

## 1. When Does Declarative Configuration Become Complex?

Good configuration describes state, options, or parameters needed by the system. Example:

~~~yaml
shipping:
  freeThreshold:
    amount: 500000
    currency: VND
  supportedMethods:
    - HOME
    - STORE_PICKUP
~~~

Readers immediately understand the free-shipping threshold and supported methods.

Configuration starts looking like a program when it embeds decision expressions:

~~~yaml
shipping:
  freeThreshold:
    default: 500000
    byRegion:
      VN-NORTH:
        byCustomerTier:
          GOLD:
            expression: "subtotal - couponValue >= 300000"
          STANDARD:
            expression: "subtotal >= 700000 && isHoliday == false"
      VN-SOUTH:
        fallback: "global"
  rules:
    - when: "customer.age >= 18 && payment.status != null"
      then: "shipping.cost = calculateCost(order, warehouse, businessClock)"
~~~

This example mixes data, conditions, expressions, fallbacks, and function calls. To determine the final threshold, a reviewer must understand precedence rules, how `subtotal` is computed, the clock source, the definition of `calculateCost`, and missing-region behavior.

### Length Is Not the Sole Criterion

A list of 200 country codes may simply be data. A short expression like `useCurrentWarehouse()` may conceal network calls, access permissions, and mutable state.

When evaluating configuration, check:

- How many configuration sources affect a single value?
- How many branches or exceptions exist?
- Are there cross-references between sections?
- Are there expressions or function calls?
- Does it depend on declaration order?
- Are there defaults or fallbacks with unclear origins?
- Can the resolved effective values be inspected before running?
- Can it be validated without booting the entire application?

A long yet linear file with a clear schema can be easier to review than a short file packed with dynamic expressions.

## 2. Distinguishing Configuration Data, Policies, and Workflows

These three kinds of content are often colocated in YAML/JSON, yet carry distinct responsibilities.

| Kind | Purpose | Example |
|---|---|---|
| Configuration data | Choose system values and capabilities | Timeouts, endpoint IDs, supported methods |
| Policy/rule | Describe business conditions and outcomes | Which orders qualify for free shipping |
| Workflow/procedure | Describe steps, ordering, and error handling | Call inventory, reserve stock, charge payment, send confirmation |

If configuration only holds parameters, keep it as data with schemas and validation.

If non-coders need to read business rules, a narrow DSL may fit.

If you need to orchestrate multi-step side effects, retries, timeouts, compensation, and progress state, use a workflow engine or application service with an explicit contract. Stuffing an entire workflow into DSL expressions usually obscures semantics.

### Quick Classification Questions

- Can this value change without changing execution logic? If yes, it is usually configuration data.
- Does this describe business conditions and desired outcomes? If yes, it may be a policy.
- Does this prescribe which step to call first, how to handle errors, and where to resume? If yes, it is a workflow/procedure.

The boundaries are not absolute. What matters is that the designer explicitly states each part's responsibility and which engine executes it.

## 3. Signs Configuration Is Turning into a Programming Language

The following signs are not automatic bugs, yet merit close review when several appear together:

- Deeply nested `if/else` layers.
- Expressions with complex arithmetic, boolean, and string operators.
- Ad-hoc function calls lacking clear contracts.
- References spanning multiple files or dynamic keys.
- Variables assigned and reused elsewhere.
- Loops or recursion.
- Shared state mutated across rules.
- Rule order affecting outcomes.
- Exception handling or retry logic inside configuration.
- Direct API calls, database queries, or file reads from expressions.
- Template generation or code injection.
- One field changing how another field is interpreted.

A few simple logical operators can make a DSL useful. However, when readers must learn scoping, mutation, control flow, exceptions, and I/O, the DSL may have outgrown its original purpose.

### Example of Configuration Containing Control Logic

~~~yaml
rules:
  - id: rule-a
    when: "order.total > 500000"
    set:
      discount: 50000
  - id: rule-b
    when: "discount > 0"
    set:
      shippingFree: true
  - id: rule-c
    when: "shippingFree == true"
    set:
      auditTag: "special"
~~~

If the rule engine runs sequentially and each rule sees state mutated by prior rules, ordering becomes part of semantics. Reordering rules or running in parallel can yield different results.

The review must ask:

- Are rules independent?
- Does each rule produce a conclusion, or does it mutate a shared context?
- Can rules fire repeatedly?
- Does the engine guarantee order?
- If two rules write the same field, which wins?
- If a rule fails mid-chain, is prior state retained?

If ordering and mutation are core requirements, a workflow or state machine model may express them more clearly.

## 4. Overreaching DSLs: Identifying Them by Language Responsibility

A good DSL has a vocabulary tied to a specific domain. For instance, a shipping policy might say:

~~~text
order is paid
customer belongs to GOLD tier
destination is in region VN-SOUTH
shipping method is HOME
~~~

Business readers understand these concepts without thinking about internal data structures.

A DSL begins overreaching when it tries to solve every problem like a general-purpose language:

- Arbitrary variable creation and mutation.
- Nested function definitions.
- Iterating over collections with varied control flow.
- Accessing the filesystem or network.
- Spawning threads or futures.
- Managing transactions.
- Throwing and catching arbitrary exceptions.
- Importing arbitrary modules.
- Dynamic object instantiation or reflection.
- Executing user-supplied code.

These features may belong in a real programming language, yet add severe security, debugging, compatibility, performance, and semantic burdens.

### A DSL Should Answer a Bounded Set of Questions

Example pricing DSL:

- Under what conditions does a price apply?
- By what rules do price tiers combine?
- If two policies match, how is the winner chosen?
- How are currency and rounding handled?
- When data is missing, is the result false, unknown, or an error?

If users need to write arbitrary algorithms, they may be using the wrong tool. A DSL should focus on the business domain concepts to express and leave the rest to controlled implementations.

## 5. Bounding DSL Capabilities

A DSL should have a small, documented, testable capability surface.

### Vocabulary

Expose only necessary domain concepts. Avoid letting rules directly reference internal fields or database table names.

### Types

Explicitly define types such as `Money`, `Percentage`, `Duration`, `Date`, `Instant`, `Region`, and `CustomerTier`. Do not rely on undocumented implicit coercions.

### Operators

Provide only the comparison, logical, and set operators needed for the domain. Define `NULL`, missing, and type-error behavior.

### Composition

Allow predictable rule composition. If rules are independent, the engine should preserve independence; if priorities exist, declare tie-breakers.

### Effects

Expressions should be pure by default. If the DSL supports effects, declare effect types, required permissions, retry/idempotency rules, and transaction boundaries. A function named `calculateEligibility` should never silently send requests or modify a database.

### Extensibility

Extensions should be registered via interfaces with explicit versions and capabilities. Avoid letting plugins arbitrarily add operators that alter precedence or legacy syntax interpretation.

## 6. What Is a Hidden Dependency?

A dependency is hidden when it can alter the result yet does not appear in the input contract or an execution context observable by operators.

Example:

~~~java
boolean eligible(Order order) {
    return order.total().compareTo(
        currentThresholdFromRemoteConfig()
    ) >= 0
        && LocalDate.now().isBefore(campaignEndDate());
}
~~~

The function takes an `Order`, yet its result also depends on:

- Remote configuration at invocation time.
- The system clock and default timezone.
- Campaign end date.
- Networking and caching of remote config.

Two calls with the same `Order` can return different results. If these contexts are not recorded, bugs become very hard to reproduce.

### Explicit Dependencies

This can be made explicit by passing context:

~~~java
boolean eligible(
    Order order,
    EligibilityPolicy policy,
    EvaluationContext context
) {
    return order.total().compareTo(policy.threshold()) >= 0
        && context.businessDate().isBefore(policy.endDate());
}
~~~

`EvaluationContext` can hold the business date, timezone, currency rules, feature snapshot, and schema version. When context is pinned, calculations are easier to test and audit.

## 7. Common Categories of Hidden Dependencies

### Environment and Deployment

- Environment variables.
- System properties.
- Active profiles.
- Mounted configuration files.
- Secret/config servers.
- Classpath and auto-configuration.
- Instance region or zone.

Two instances running the same code version can behave differently due to differing config sources or profiles.

### Time

- System clock.
- Default timezone.
- Locale and calendar.
- Event time vs. processing time.
- DST and holidays.
- Timers or timeouts.

Never call `now()` directly inside reproducible logic. Pass a `Clock` or timestamp context into the computation.

### Data and Schemas

- Database snapshots.
- Views or stored procedures.
- Schema registries.
- Database-applied defaults.
- Collations and character sets.
- Reference data updated independently.
- Data quality and missing fields.

An identical declarative query can yield different results when source data or schemas change. Execution records must identify the relevant snapshot or version.

### Runtime and Dependency Injection

- Beans selected via `Primary` or `Qualifier`.
- Profiles/conditions.
- Proxies, decorators, and interceptors.
- Dynamically loaded plugins/providers.
- `ServiceLoader` or classpath ordering.
- Caches and singleton state.

An interface name in code does not prove which implementation actually runs.

### Ordering and Concurrency

- Non-guaranteed collection ordering.
- Hash iteration order.
- Parallel streams.
- Race conditions.
- Shared mutable state.
- Retries and duplicate delivery.
- Schedulers and thread timing.

If outcomes depend on order, ordering must be part of the contract. Otherwise, implementations must ensure order-insensitivity.

### Feature Flags and Rollouts

- Per-tenant flags.
- Percentage-rollout flags.
- Flags refreshed mid-request.
- Customer-pinned policy versions.
- Capability- or error-based fallbacks.

Record the flag/version snapshot used for each execution if it affects results.

### External Side Effects

- HTTP calls.
- Database writes.
- Message publishing.
- File access.
- Emails or notifications.
- Payment or inventory reservations.

If expressions invoke these actions, retries, timeouts, and partial failures become part of semantics. Separating decision calculation from effect execution usually yields a cleaner design.

## 8. Mapping Dependencies for a Specification

Before evaluating a configuration or DSL, map everything that can alter the result.

Example:

~~~text
ShippingPolicy
  |
  +--> Order schema version
  |
  +--> Customer tier mapping
  |
  +--> Business date + timezone
  |
  +--> Feature flag snapshot
  |
  +--> Currency/rounding rules
  |
  +--> DSL semantic profile
  |
  v
Policy evaluator
  |
  +--> Rule processor selection
  |
  +--> Execution engine/backend
  |
  v
Eligibility decision
  |
  v
Shipping action service
~~~

The diagram separates decisions from actions. The evaluator computes eligibility; the action service executes changes. Each dependency needs an owner, version, or observation mechanism.

### Dependency Register

| Dependency | Source | When Can It Change? | How to Pin / Observe |
|---|---|---|---|
| Order schema | Schema registry | On schema deploy | Schema ID/version |
| Business date | Clock service | Daily or by timezone | Injected clock + timezone |
| Currency rules | Reference data | On exchange/rule updates | Ruleset version |
| Feature flags | Flag provider | Runtime refresh | Flag snapshot/version |
| Engine | Provider registry | Deploy or capability change | Engine/version/plan ID |

If a dependency lacks a clean version, record the resolved value or an appropriate snapshot identifier. Storing entire source datasets is not necessarily required.

## 9. Determinism and Reproducibility

A declarative computation is easy to test when the same specification, input, and evaluation context yield the same result.

This can be expressed as:

~~~text
result = evaluate(
    specification,
    inputSnapshot,
    evaluationContext,
    semanticProfile
)
~~~

The evaluation context should hold factors affecting outcomes outside the main payload, such as:

- Business timestamp.
- Timezone.
- Locale if rules use locale.
- Schema ID/version.
- Policy revision.
- Feature flag snapshot.
- Currency/rounding ruleset.
- Engine capability profile if selection affects semantics.

If randomness or external lookups are involved, pass the seed or snapshotted lookup result. If pinning is impossible, explicitly document that the computation is nondeterministic and restrict where it may be used.

### Reproducibility Record

~~~yaml
execution:
  specificationId: free-shipping
  specificationRevision: 12
  semanticProfileVersion: 1
  inputSnapshotId: order-snapshot-481
  context:
    businessDate: 2026-12-01
    timezone: Asia/Ho_Chi_Minh
    currencyRulesVersion: 4
    featureSnapshot: flags-2026-12-01-17
  engine:
    name: policy-engine
    version: 3.8
    planId: plan-71
~~~

This is example metadata. Store only information genuinely needed for replay and auditing; avoid logging sensitive payloads or secrets.

## 10. Distinguishing Explicit vs. Hidden Dependencies

| Explicit | Hidden |
|---|---|
| Function accepts `Clock` | Calls `LocalDate.now()` internally |
| Policy accepts `FeatureSnapshot` | Reads global flag provider |
| Query accepts schema version | Uses schema registry `latest` |
| Engine is selected and recorded | Provider picked implicitly via classpath |
| Currency passed in `Money` | Inferred from machine locale |
| Input snapshot is pinned | Reads live mutating table |
| Processor order is declared | Depends on bean registration order |
| Action follows decision | Rule calls API and mutates state |

Not every dependency must become an individual function parameter. They can be grouped into a context object with a clear schema. What matters is creating the context at the boundary, versioning it, and recording it.

## 11. Reviewing Configuration Layer by Layer

Do not just read a YAML file top to bottom. Check it across these layers.

### Shape and Validation

- Is there a schema?
- Which fields are required?
- Are unknown fields rejected, ignored, or preserved?
- Are enums and ranges validated?
- Where are defaults applied?
- Can it be validated offline?

### Resolution

- Do multiple files or sources declare the same key?
- What is the config source precedence order?
- Where are placeholders resolved?
- Which values do profiles or environments override?
- Can the redacted effective configuration be exported?

### Logic

- Are there expressions or function calls?
- Are there nested branches or circular references?
- Can one rule override another?
- Do results depend on order?
- Can logic be extracted into named, independently tested policies?

### Runtime

- Which component reads the configuration?
- Which bean/processor/engine is selected?
- Is there caching or refresh?
- Are there fallbacks?
- Are there side effects?

### Operations

- When configuration is invalid, do errors surface at startup or request time?
- Is there pre-rollout validation?
- Are rollback or prior revisions available?
- Is there an audit trail of who changed what?
- Are there metrics for invalid config, fallbacks, and selection?

## 12. Reviewing a DSL Layer by Layer

### Domain Fit

- Does every construct map to a domain concept?
- Can target users understand it?
- Must authors know internal classes, tables, or APIs to write rules?
- Are expressions solving problems outside the DSL's scope?

### Language Surface

- Is the grammar consistent?
- Is precedence clear?
- Does the type system avoid ambiguous coercions?
- Do errors report source spans?
- Are there versioning and deprecation policies?

### Execution Model

- How is AST/IR processed?
- Which engines can execute it?
- What is the optimizer allowed to transform?
- Is evaluation order guaranteed?
- Are time, memory, and depth bounded?

### Effects and Security

- Which functions may expressions call?
- Are functions pure?
- Where are permissions checked?
- Can it be sandboxed?
- Can retries repeat side effects?
- Are resources bounded?

### Compatibility

- Do legacy specs preserve semantics on new engines?
- Can new plugins add operators that break grammar?
- Is there a conformance suite?
- Can semantic profiles and engine capabilities be pinned?

## 13. Using Examples to Spot Overreaching DSLs

### Example A: Policy-Describing DSL

~~~text
policy free-shipping:
  when:
    order.paymentStatus is PAID
    AND customer.tier in [GOLD, PLATINUM]
    AND order.total >= 500000 VND
  decision:
    shippingEligible = true
~~~

This DSL has domain vocabulary, pure expressions, and a clear decision output. The engine can parse, type-check, evaluate, and return a decision.

### Example B: DSL Orchestrating a Workflow

~~~text
policy free-shipping:
  let customer = callCustomerApi(order.customerId)
  if customer.tier == GOLD:
    reserveInventory(order.items)
    if reserveInventory.success:
      chargePayment(order.payment)
      sendEmail(order.customerId)
  else:
    retry:
      wait(2 seconds)
      reserveInventory(order.items)
~~~

Example B includes remote I/O, mutation, nested control flow, retries, delays, and multiple side effects. Reviewers must understand workflow states, transactions, compensation, and idempotency just to evaluate outcomes.

It can be split into:

1. Customer lookup adapter fetching a customer snapshot.
2. Policy DSL computing pure eligibility.
3. Workflow engine coordinating reserve, charge, and notifications.
4. Action service managing idempotency and compensation.

Separating these establishes clean boundaries between decisions and actions.

## 14. Evaluating Complexity Using Signals

Do not just count lines or rules. Use qualitative signals:

| Signal | Easy to Review | Needs Attention |
|---|---|---|
| Logic branches | Independent, shallow conditions | Deeply nested, hard-to-read precedence |
| References | Schema-backed domain fields | Dynamic keys, multi-source lookups |
| Mutation | Immutable decision output | Rules mutating shared state |
| Functions | Pure, typed functions | I/O or undeclared side effects |
| Ordering | Order-independent results | Rule or registration order decides outcome |
| Context | Pinned inputs and context | Global clocks, flags, locales, or configs |
| Errors | Early validation errors | Silent fallbacks or mid-execution failures |
| Versioning | Explicit schemas and semantics | Implicit `latest` or hidden defaults |
| Security | Restricted capabilities | Broad DSL access permissions |

A red signal does not automatically mandate a rewrite. It identifies where clear rationale, tests, and ownership are needed.

### Suggested Review Scale

Evaluate each group on three levels:

- **0 — Clear:** contracts, owners, and behavior are explicit.
- **1 — Conditional:** understandable, yet needs additional docs, tests, or observability.
- **2 — Unclear:** results can change unnoticed, cannot be reproduced, or lack clear accountability.

Do not sum scores to automate architectural decisions. Use the scale to prioritize discussion and request evidence.

## 15. Moving Complex Logic to Where It Belongs

When configuration or a DSL grows overly complex, you do not always need to replace everything with imperative code. You can redistribute responsibilities.

### Separate Constants and Reference Data

Region codes, fee tiers, and threshold tables belong in schema-validated, versioned data. Do not encode them as sprawling expression branches.

### Separate Policies

Independent rules can become named policies with their own revisions, owners, and tests. Large policies can be composed from clear rule groups.

### Separate Adapters

Customer lookups, currency conversion, and feature-flag reads belong in adapters with explicit contracts. Policies receive normalized data.

### Separate Workflows

Retries, waits, compensation, transactions, and external actions should be coordinated by workflow/application services.

### Keep the Engine Small

The DSL engine should focus on parsing, validation, type-checking, planning, and evaluation. Do not let the engine turn into a general service locator or run arbitrary application tasks.

## 16. Testing Dependencies

### Unit Tests for Pure Policies

Pass fixed inputs and context to the evaluator:

~~~java
EvaluationContext context = new EvaluationContext(
    LocalDate.of(2026, 12, 1),
    ZoneId.of("Asia/Ho_Chi_Minh"),
    featureSnapshot,
    currencyRulesV4
);

Decision decision = evaluator.evaluate(
    policyRevision12,
    orderSnapshot,
    context
);

assertEquals(Decision.ALLOW, decision);
~~~

This test makes no direct calls to databases or feature providers.

### Contract Tests for Adapters

Verify adapters return accurate types, nullability, versions, and error semantics. For example, a customer adapter must distinguish a missing customer from a network error.

### Architecture Tests

Verify constraints such as:

- Policy packages do not depend on web controllers.
- Evaluators do not call repositories directly.
- The DSL function registry exposes only approved functions.
- The workflow layer is the sole caller of the action gateway.
- No circular dependencies exist between policy modules and adapters.

### Deterministic Replay

Save an allowed input/context snapshot from a bug, then run the new evaluator on that exact snapshot. Replay distinguishes logic bugs from data or environment changes.

### Ordering and Concurrency Tests

If results are contracted to be order-independent, shuffle inputs and run in parallel to verify invariants. If order is part of the contract, test that ordering explicitly.

## 17. Static Checks and Pre-Deployment Validation

A CI pipeline can perform:

1. Parse all configuration files.
2. Validate schemas and unknown fields.
3. Resolve references and detect cycles.
4. Type-check the DSL.
5. Check function/capability allowlists.
6. Detect effectful functions inside pure expressions.
7. Check version compatibility.
8. Run conformance and policy tests.
9. Compare effective configuration against approved baselines.
10. Generate readable diffs before publishing.

Validation should not require production secrets or trigger side effects. When engine capabilities are needed, use verified manifests or registry snapshots.

### Detecting Dead Configuration and Overrides

Static analysis can uncover:

- Keys read by no component.
- Keys declared multiple times across sources with unclear precedence.
- Unresolved placeholders.
- Nonexistent references.
- Unreachable rules.
- Conflicting rules.
- Deprecated/unsupported functions.
- Versions past their compatibility window.

Not all dead config is statically detectable; dynamic lookups and plugins may require runtime telemetry.

## 18. Observing Runtime to Find Undeclared Dependencies

Runtime observability can expose gaps between design and reality.

Record controlled metadata:

- Config revision and source.
- Policy ID/revision.
- Semantic profile.
- Input schema version.
- Evaluation context version.
- Selected processor/engine.
- Fallback reasons.
- Execution duration and outcome.
- External dependency IDs or versions.

Watch for signals:

- Identical policy revisions yielding divergent results across instances.
- Increasing fallback rates after a rollout.
- A processor running only under one profile.
- Cache hits returning stale values after config refresh.
- Engine selection varying per request.
- Validation failing in only one region.

Never put raw payloads or high-cardinality IDs into metric labels. Controlled traces/logs with appropriate sampling and retention fit per-execution identifiers better.

## 19. A Complete Review Example

Suppose a team has the policy:

~~~yaml
shipping:
  threshold: 500000
  region: REGION_VALUE
  customerTier:
    source: customer-service
  expression: "order.total >= threshold && isHoliday() == false"
  fallback: "useDefaultWarehouse()"
~~~

### Questions Reviewers Must Ask

**On configuration:** Which environment supplies `REGION_VALUE`? Is it overridden per deployment? Does `threshold` carry a currency? By what criterion is the default warehouse selected?

**On the DSL:** Which timezone and holiday calendar version does `isHoliday()` read? Is it pure or a service call? Are expressions type-checked before deployment?

**On dependencies:** Does `customer-service` use a snapshot/version? On timeout, does the policy error or use cached data? Does `useDefaultWarehouse()` query a database or mutate state?

**On execution:** Which processor/engine runs it? Are there fallbacks? If two instances hold different configs, can outcomes be explained?

### A Clearer Design

~~~yaml
policy:
  id: shipping-free-threshold
  revision: 12
  semanticProfileVersion: 1
  threshold:
    amount: 500000
    currency: VND
  supportedRegions:
    - VN-NORTH
    - VN-SOUTH
  customerTierSource: customer-snapshot-v3
  holidayCalendar: vn-holidays-2026
  warehousePolicy: default-warehouse-v2
~~~

The policy DSL can reference resolved values:

~~~text
order.total >= policy.threshold
AND customer.tier in policy.eligibleTiers
AND NOT calendar.isHoliday(context.businessDate)
~~~

The application boundary constructs a versioned context:

~~~text
EvaluationContext:
  businessDate = 2026-12-01
  timezone = Asia/Ho_Chi_Minh
  customerSnapshot = customer-snapshot-v3
  holidayCalendar = vn-holidays-2026
  warehousePolicy = default-warehouse-v2
~~~

The evaluator produces only a `Decision`. The workflow afterward selects the warehouse, reserves inventory, and sends notifications.

This design does not remove all complexity. It gives each piece its own schema, owner, version, and testing strategy.

## 20. When Is Keeping Complex Configuration or a Rich DSL Reasonable?

Not all complexity must be split apart. An expressive DSL is justified when:

- Domain users genuinely need to author policies themselves.
- The language has a stable grammar and type system.
- Sandboxing and resource limits exist.
- Versioning and compatibility contracts exist.
- Explain/debug tooling exists.
- A conformance suite exists.
- Functions/plugins have clear owners.
- Executions are reproducible.

A large configuration file can also be reasonable when it is structured data, auto-generated, schema-backed, diff-reviewed, and thoroughly validated.

What is unreasonable is letting complexity exist without ownership, contracts, or explainability.

## 21. Common Invalid Rebuttals During Reviews

### "YAML is declarative, so it's safe"

YAML is merely a serialization format. Any field can hold expressions, templates, scripts, or function calls. Declarativeness depends on consumer semantics, not file extensions.

### "The DSL is just configuration"

Once a DSL has a grammar, type system, evaluation semantics, and engine, it is a language. Version, security, and compatibility must be managed like a language runtime.

### "Just put everything into a context object"

A context object can turn into a giant dependency bag. Include only relevant dependencies with clear types, owners, and versions. Split contexts by domain if needed.

### "Every DSL function must be pure"

Some DSLs legitimately need effects. In that case, declare effect capabilities, permissions, transactions, and retry semantics. Pure-by-default is a helpful constraint, not an absolute rule for every system.

### "Unit tests are enough"

Unit tests do not verify config resolution, bean selection, schema registries, external adapters, or concurrency. Combine unit, contract, integration, architecture, and replay tests.

### "If two instances run the same binary, results are identical"

Config sources, feature flags, locales, clocks, data snapshots, caches, and provider selections can all differ. Inspect the actual execution context.

## 22. End-to-End Review Process

1. Identify the domain goal described by the configuration/DSL.
2. Classify what is configuration data, policy, and workflow.
3. List expressions, functions, references, and control branches.
4. Identify which state is read or written.
5. Build a dependency map covering environment, time, data, runtime, ordering, flags, and external effects.
6. Verify schemas, defaults, types, unknown fields, and versioning policies.
7. Identify the executing engine/processor/backend.
8. Check purity, determinism, resource limits, and side-effect boundaries.
9. Check validation, explainability, tracing, and replayability.
10. Recommend extracting adapters, policies, or workflows where boundaries are mixed.
11. Write tests locking down semantics and dependency contracts.
12. Evaluate rollout, rollback, and operational readiness.

### What Should the Review Output Record?

A useful design review documents:

- Purpose and scope of the DSL/configuration.
- Components belonging to data, policy, and workflow.
- Dependencies that influence outcomes.
- Unversioned or unobservable dependencies.
- Risks around semantics, security, performance, and compatibility.
- Decisions to keep, split, or restrict capabilities.
- Owners and next actions.
- Required tests or evidence before rollout.

## 23. Checklist for Spotting Complex Config, Overreaching DSLs, and Hidden Dependencies

### Configuration

- Are schemas and validation present?
- Do multiple sources override the same key?
- Can effective values be inspected and audited?
- Are defaults and fallbacks explicit?
- Are there expressions or circular references?
- Does declaration order change results?

### DSL

- Is vocabulary tied to the business domain?
- Are grammar, types, and precedence clear?
- Is there unnecessary control flow or mutable state?
- Does the function registry have allowlists and owners?
- Are effects declared and bounded?
- Are semantic profiles and conformance suites in place?

### Dependencies

- Are clock, timezone, and locale explicit?
- Do inputs carry snapshot/schema versions?
- Are feature flags and config revisions recorded?
- Are bean, processor, and engine selections observable?
- Are collection ordering and concurrency specified?
- Do external lookups and side effects have clear boundaries?

### Operations

- Can an execution be replayed?
- Can you explain why a rule matched or was excluded?
- Does validation run before publishing/deploying?
- Are there metrics for fallbacks, errors, and selections?
- Are rollback and compatibility windows defined?
- Is there an accountable owner for every policy, adapter, and extension?

## Conclusion

Reviewing configuration and DSLs requires looking at responsibilities and execution paths, not just syntax or line counts. Configuration turns complex when it accumulates logic, cross-references, and hard-to-explain precedence rules. A DSL overreaches when it drifts toward a general-purpose language with unbounded mutation, workflows, and I/O. Hidden dependencies arise when clocks, environments, schemas, feature flags, ordering, caches, or external services alter outcomes outside the execution context. The remedy is separating configuration data, policies, and workflows; bounding DSL capabilities; passing versioned contexts; separating pure decisions from side effects; and adding validation, tracing, replay, and contract tests. When every dependency has an owner and runtime evidence, reviewers can evaluate designs by real semantics and predict the impact of change.
