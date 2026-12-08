# Semantic Compatibility

Over the lifecycle of a DSL, its grammar, type system, schemas, runtime, and business rules can all change. A new version may still parse old source, still generate valid artifacts, and still preserve field names, yet execution results may differ. For instance, integer division may change rounding rules, `null` values may be handled differently, rule application order may shift, or a new default may cause old requests to yield different decisions.

**Semantic compatibility** is the ability to preserve the meaning and behavior that consumers rely upon when components or versions change. It examines the observable outcomes of a DSL program rather than merely syntactic structure or API signatures. Two versions can be syntactically compatible while semantically incompatible; conversely, some syntactic changes can be automatically migrated while preserving meaning.

In versioning and migration management, you must identify which behaviors are part of the contract, which changes alter meaning, which consumers are affected, how differences are detected, and how to transition safely. This is especially important when a DSL is used to generate APIs, queries, workflows, rules, schemas, code, or business decisions requiring reproducibility.

## 1. What Is Semantic Compatibility?

A change is semantically compatible when every behavior consumers are permitted to observe and depend on remains within the promised contract, or when changes are explicitly announced and do not break consumers within the supported scope.

For example, a DSL defines:

~~~text
rule "discount" {
    when customer.isMember
    then discount = 0.10
}
~~~

If a new version still parses the same source yet changes boolean `null` semantics from "no match" to "match", decisions may change. Syntax is unchanged, but semantics changed.

Another example:

~~~text
price = 10 / 3
~~~

If the old version uses integer division and returns `3`, whereas the new version automatically promotes to decimal and returns `3.333...`, the program remains valid while the result changes.

Semantic compatibility must be evaluated by context:
- DSL source authors.
- API consumers.
- Runtime applications.
- Plugins or extensions.
- Data/schema consumers.
- Build/generator pipelines.
- End users receiving business outcomes.

A change may be compatible for one group while incompatible for another. Therefore, consumers and contracts must be clearly identified before classifying a change.

## 2. Distinguishing Syntax, Structure, and Semantics

Three compatibility layers are commonly confused:

| Layer | Question | Example |
|---|---|---|
| Syntax compatibility | Does the source parse? | New grammar still accepts legacy syntax |
| Structural compatibility | Are shape, types, and interfaces preserved? | Fields, methods, schemas still exist |
| Semantic compatibility | Are behavior and meaning preserved? | Results, errors, and side effects stay within contract |

For example, an API still has `amount: Decimal`, yet the new version interprets `amount` as pre-tax price instead of tax-inclusive price. The shape did not change; semantics changed.

Similarly, a schema keeps `status: String`, yet the enum value `PENDING` now means "submitted for processing" rather than "awaiting user confirmation". Structural compatibility does not guarantee semantic compatibility.

A complete version evaluation must examine all three layers. Successful parsing proves only syntactic acceptance, not identical results.

## 3. Observable Contracts

Not every implementation detail is part of the contract. Consumers typically observe:

- Return values.
- States or decisions.
- Element ordering.
- Errors and error codes.
- Side effects.
- Persisted data.
- Effective timestamps.
- Numeric precision.
- Null/default behavior.
- Response times within SLA limits.
- Determinism or idempotency.
- Published metadata and provenance.

For instance, an API returning a list of orders might not guarantee ordering when no sort is specified. Consumers should not rely on incidental ordering. However, if the contract specifies sorting ascending by `createdAt`, changing to descending is a breaking semantic change.

Explicitly document what is guaranteed, what is an implementation detail, and which behaviors have no guarantees.

## 4. Behavioral Contracts of a DSL

A behavioral contract describes the behavior that source or consumers can rely on. For a DSL, the contract may cover:

- Operator semantics.
- Type conversions.
- Null propagation.
- Evaluation order.
- Scope and name resolution.
- Function behavior.
- Rule priority.
- Error handling.
- Transaction behavior.
- Time and timezones.
- Serialization.
- Query ordering.
- Default values.
- Side effects and retry behavior.

Example function contract:

~~~text
function normalizeEmail(value: String): String
    deterministic
    pure
    preservesLocalPartCase
    normalizesDomainCase
~~~

If a new version starts lowercasing the entire email address, behavior changed even though the signature remained identical.

A solid function contract describes input domains, outputs, errors, side effects, determinism, and compatibility expectations.

## 5. Compatibility Scopes

Compatibility can be evaluated across several dimensions:

- **Source compatibility:** old source continues to be accepted.
- **Binary compatibility:** compiled artifacts still link with the new runtime.
- **Schema compatibility:** old and new data can be read/written per contract.
- **API compatibility:** old clients continue calling the API successfully.
- **Behavioral compatibility:** observable behavior does not change outside the contract.
- **Data compatibility:** previously stored data can still be read and interpreted accurately.
- **Operational compatibility:** deployments, builds, and runtimes operate under supported configurations.
- **Plugin compatibility:** old extensions continue working with the new host API.

A release may preserve source compatibility while breaking binary compatibility. A schema may read old data while interpreting units differently. Clearly state which forms of compatibility are guaranteed.

## 6. Backward, Forward, and Semantic Compatibility

- **Backward compatibility:** a new version continues supporting artifacts, source, or data created by an older version within the published scope.
- **Forward compatibility:** older consumers or runtimes can partially handle data/extensions from a newer version according to contract.
- **Semantic compatibility:** meaning and behavior relied upon by consumers are preserved or transitioned under controlled migration.

For example, a new server accepting requests from old clients demonstrates backward API compatibility. Old clients ignoring a new optional field demonstrates forward tolerance. However, if the server default changes and old requests omitting that field receive different outcomes, behavioral compatibility may be broken.

Do not assume adding an optional field is always safe. A client may deserialize strictly or apply a different default. Compatibility must evaluate real consumers and field semantics.

## 7. Syntax Changes That Preserve Semantics

A grammar change may alter only surface notation:

Old syntax:

~~~text
rule "active-customer" {
    if customer.active then allow()
}
~~~

New syntax:

~~~text
rule "active-customer" {
    when customer.active
    then allow()
}
~~~

If both translate to the same canonical AST and runtime semantics are unchanged, this can be a compatible syntax migration.

Verification method:
1. Parse old source with the old parser.
2. Parse new source after migration.
3. Lower both to a canonical semantic representation.
4. Compare semantics.
5. Run identical inputs on the runtime and compare observable results.
6. Preserve source mappings and required diagnostics.

A large text diff can occur even when semantics are unchanged. Conversely, a single-character edit can alter behavior dramatically.

## 8. Structural Changes That Can Alter Semantics

A schema can change shape yet still admit a meaning-preserving migration. For example, a field:

~~~text
address: String
~~~

is split into:

~~~text
address: Address {
    line1: String
    city: String
    postalCode: String
}
~~~

If migration maps old data accurately and consumers are updated, meaning can be preserved. However, if the system previously used the whole `address` as a single display string, the new structure may alter formatting, search, or matching.

Structural migrations must check:
- How old data maps to new fields.
- How missing fields are handled.
- Whether defaults alter outcomes.
- Which consumers read old fields.
- Serialization and database mappings.
- Query/filter semantics.
- Generated APIs and clients.

## 9. Operator and Expression Changes

Operators often carry subtle semantics:
- Integer division versus decimal division.
- Overflow.
- Equality across different types.
- Null comparisons.
- Short-circuit evaluation.
- Operator precedence.
- String concatenation.
- Date arithmetic.
- Floating-point comparisons.
- Collection membership.

Example:

~~~text
result = 5 / 2
flag = optionalValue == null
allowed = user.active and account.open
~~~

If a DSL switches division from integer to decimal, changes `null` comparison, or drops short-circuiting, existing programs may produce different outputs or new errors.

To prevent ambiguity, the language specification should explicitly define:
- Operand types.
- Result types.
- Conversion rules.
- Evaluation order.
- Error conditions.
- Null behavior.
- Overflow and precision policies.

## 10. Null Semantics and Optional Values

`null` is one of the most common sources of semantic drift. A DSL may use:
- Two-valued logic: true/false.
- Three-valued logic: true/false/unknown.
- Optional types: Some/None.
- Null propagation.
- Null coalescing.
- Default-on-missing.

Example:

~~~text
when customer.age >= 18
then allow()
~~~

If `age` is `null`, the old version might return `unknown` and skip the rule. The new version might throw an exception or treat `null` as `false`. All three behaviors differ for consumers.

Distinguish among:
- An omitted field.
- A field with value `null`.
- A field with a default value.
- An optional wrapper holding no value.

Migrations must not automatically replace `null` with `0` or an empty string if those values carry distinct business meaning.

## 11. Type Conversion and Numeric Precision

The type system may change conversion rules:
- Implicit widening/narrowing.
- Decimal scale.
- Rounding modes.
- Integer overflow.
- Float/Double promotion.
- String-to-number coercion.
- Date/time conversions.

For example, converting a `Decimal` of scale 3 to scale 2 could:
- Reject.
- Round `HALF_UP`.
- Round `HALF_EVEN`.
- Truncate.
- Preserve dynamic scale.

Each choice can affect money, taxes, or metrics. Semantics must be explicitly defined and tested at boundary values.

For financial calculations, consider decimal arithmetic and currency units. Do not switch from exact decimal to binary floating point without evaluating rounding error and compatibility.

## 12. Time, Timezones, and Business Calendars

Time is part of semantics, not merely formatting. Distinguish:
- `LocalDate`.
- `LocalDateTime`.
- `Instant`.
- `ZonedDateTime`.
- `Duration`.
- `Period`.
- Business calendars.

For example, "30 days later" could mean a duration of 30 × 24 hours or a calendar date 30 days later in a given timezone. The two differ across daylight saving transitions.

If a new runtime switches the default timezone from local host to UTC, an effective-date rule may trigger at a different instant. Inject timezone and clock explicitly rather than relying on machine settings.

Time migrations must test boundaries:
- Before effective time.
- Exactly at effective time.
- Immediately after effective time.
- DST transition dates.
- End of month/year.
- Leap days.
- Overlapping validity intervals.

## 13. Evaluation Order and Side Effects

A DSL rule or workflow may contain multiple steps. Execution order can be part of the contract when steps produce side effects or depend on state.

Example:

~~~text
workflow "checkout" {
    validateInventory()
    reserveItems()
    chargePayment()
    createShipment()
}
~~~

If a new version charges payment before reserving inventory, the failure path could leave a payment transaction open without reserved stock.

Specify:
- Whether steps are pure or have side effects.
- Whether ordering is guaranteed.
- Whether transaction boundaries exist.
- Compensation when later steps fail.
- Retries and idempotency.
- Whether events are emitted before or after commit.
- Cancellation semantics.

Changing scheduling or parallelism can also alter behavior if actions are not independent.

## 14. Rule Priority and Conflict Resolution

In a rule engine, multiple rules may match simultaneously. Semantics depend on:
- Priority/salience.
- Declaration order.
- First-match versus all-match.
- Rule firing strategy.
- Conflict resolution.
- Whether results overwrite one another.
- Whether evaluation iterates to a fixed point.

Example:

~~~text
rule "vip-discount" priority 20 {
    when customer.vip
    then discount = 0.15
}

rule "campaign-discount" priority 10 {
    when campaign.active
    then discount = 0.10
}
~~~

If a new runtime changes tie-breaking or firing order, outcomes can differ even when source and rule priorities are unchanged.

A compatibility test must construct inputs matching multiple rules simultaneously and verify results, traces, and side effects. Testing each rule in isolation misses conflict semantics.

## 15. Query Semantics and Result Ordering

Query DSLs may alter:
- Null ordering.
- Collation.
- Case sensitivity.
- Join cardinality.
- Duplicate elimination.
- Grouping equality.
- Empty-set aggregate behavior.
- Pagination stability.
- Time-window boundaries.

For example, a query without `ORDER BY` usually does not guarantee ordering. If consumers rely on incidental order, that is a dependency on unpromised behavior. However, if the DSL publishes a default sort order, changing that default sort is a semantic change.

For pagination, unstable tie-breaking can duplicate or omit records across pages. Define stable ordering wherever the contract requires it.

## 16. Default Values and Normalization

Defaults and normalization can alter semantics even when source or requests remain unchanged.

Examples:
- Default timezone changes.
- Default page size changes.
- Missing boolean used to be `false`, now `true`.
- Strings are trimmed before comparison.
- Identifiers are lowercased.
- Default currency changes.

A new default can affect legacy clients that omit the field. A new normalization rule can merge two values that were previously distinct.

Version defaults and normalization rules, and test legacy inputs. If old behavior must be preserved for older client versions, use API versions or compatibility adapters.

## 17. Error Semantics and Failure Behavior

Consumers may depend on error types, error codes, or retryability. Changing a validation error into a server error, a synchronous exception into an async failure, or a `409` into a `400` can break contracts.

Examine:
- Error codes.
- HTTP status codes or event outcomes.
- Retryable vs. non-retryable classification.
- Error paths/source locations.
- Partial side effects prior to failure.
- Transaction rollbacks.
- Timeouts and cancellations.
- Whether error messages are stable.

Message text should generally not serve as a machine-readable contract. Stable error codes and structured details are better suited. Even so, changing error codes can break clients dispatching on codes.

## 18. Data Semantics and Schema Evolution

A schema may retain types while changing field meaning. Examples:
- `amount` switches from gross to net.
- `status` changes the meaning of an enum value.
- `createdAt` changes timezone representation.
- `duration` switches from milliseconds to seconds.
- `weight` switches units from grams to kilograms.

These changes are particularly dangerous because data still parses and persists cleanly. Remediation may require:
- Renaming fields to clarify semantics.
- Introducing new fields.
- Encoding units in types.
- Versioning schemas.
- Data migration.
- Time-bounded dual-read/dual-write.
- Backfill and reconciliation.
- Consumer contract tests.

Never change units in place without migrating data and consumers.

## 19. Behavioral Equivalence

Two versions are behaviorally equivalent within a scope if, given identical inputs, contexts, and external facts, they produce identical observable outputs and side effects per contract.

Conceptually:

~~~text
For all supported inputs x and contexts c:

observe(run(oldVersion, x, c))
    ==
observe(run(newVersion, x, c))
~~~

In practice, exhaustive input checking is impossible. Use:
- Golden tests.
- Regression fixtures.
- Property-based tests.
- Differential testing.
- Model-based testing.
- Production shadow evaluation.
- Formal reasoning for small subsets.

Define what observation includes: outputs, database state, events, errors, ordering, audit traces, or latency classes. Comparing only response bodies while ignoring side effects misses critical changes.

## 20. Differential Testing

Differential testing runs identical inputs on two versions and compares the results.

Process:
1. Select fixtures and sanitized production-like samples.
2. Resolve identical external facts or snapshots.
3. Run the old version.
4. Run the new version.
5. Normalize unstable elements.
6. Compare outputs, errors, side effects, and traces.
7. Classify differences.
8. Confirm intended differences or fix regressions.

Example report:

| Scenario | Version A | Version B | Classification |
|---|---|---|---|
| Amount below threshold | APPROVE | APPROVE | Unchanged |
| Amount at boundary | REVIEW | APPROVE | Changed |
| Missing income | REJECT | REVIEW | Changed |
| Null customer tier | No match | Error | Potential regression |

Differential testing does not automatically know whether a difference is right or wrong. It provides evidence for reviewers to check against migration goals.

## 21. Metamorphic and Property-Based Testing

When expected outputs are unavailable for every input, test invariants that must always hold.

Example properties:
- Increasing quantity while holding everything else constant never decreases total.
- Normalizing twice under the same policy yields the same result as normalizing once.
- Parse/serialize round-trips preserve the semantic model.
- Adding comments does not alter evaluation results.
- Renaming local variables does not change outputs.
- Reordering independent declarations preserves semantics if the DSL does not commit to order.
- Running the same input and context on the same version produces deterministic results.

Metamorphic testing is especially valuable when migrating compilers or optimizers because equivalent source variations can be compared.

Avoid assuming properties not guaranteed by the contract. For instance, reordering declarations preserves semantics only if the DSL defines declarations as order-independent.

## 22. Canonical Intermediate Representation

One way to support semantic compatibility is translating source from multiple versions into a canonical intermediate representation (IR).

~~~mermaid
flowchart TD
    A[DSL v1 source] --> B[Parser v1]
    C[DSL v2 source] --> D[Parser v2]
    B --> E[Canonical IR]
    D --> E
    E --> F[Semantic analysis]
    F --> G[Runtime or generator]
~~~

A canonical IR can normalize:
- Name resolution.
- Type identity.
- Default values.
- Operator representation.
- Source mapping.
- Nullability.
- Dependency references.
- Explicit evaluation policies.

If two syntax versions produce the same canonical IR, that is strong evidence the difference is purely representational. However, the IR must retain sufficient semantics; dropping timezones, units, or evaluation order can invalidate comparisons.

The canonical IR itself must also be versioned. Changes to the IR schema can affect plugins, caches, and artifact consumers.

## 23. Semantic Diff

A text diff shows which characters changed. A semantic diff describes how meaning changed.

Example:

~~~diff
- when score > 70
+ when score >= 70
~~~

A semantic diff can report:
- The rule now matches the boundary value `70`.
- The accepted score domain widened at the boundary.
- Decisions for `score == 70` may change.

A semantic diff can detect:
- Field type or nullability changes.
- Default value changes.
- Operator semantics changes.
- Rule priority changes.
- Added or removed API response fields.
- Unit changes.
- Dependency version changes.
- Timezone/effective date changes.
- Error behavior changes.

Semantic diffs do not replace human review. They help reviewers focus on affected behavior instead of reading all generated text.

## 24. Compatibility Classification

Changes can be classified by impact severity:

| Change type | Example | Initial assessment |
|---|---|---|
| Editorial | Comments, formatting | Usually preserves semantics |
| Additive syntax | Adding non-conflicting construct | Potentially compatible |
| Additive schema | Adding optional field | Requires consumer check |
| Restrictive | Raising min or lowering max | Potentially breaking |
| Type change | Integer to Decimal | Requires migration |
| Default change | Missing field gets new default | Potential semantic break |
| Behavior change | Null or operator semantics change | Breaking if consumers rely on old behavior |
| Removal | Deleting function/field/rule | Usually breaking |
| Unit change | Milliseconds to seconds | Breaking and requires data migration |
| Runtime change | Different evaluation order | Can alter outputs/side effects |

This is an initial classification, not an absolute ruling. A restrictive change may be safe if domain invariants already forbade those inputs; an additive field can break strict-schema consumers.

## 25. Semantics-Preserving Migration

Migration moves source, schemas, data, or artifacts to a new version. A migration preserves semantics when meaning stays intact within the target scope.

A workflow:
1. Identify source version and target version.
2. Parse using the source grammar.
3. Lower to an AST/IR with complete information.
4. Apply rule-based transformations.
5. Emit new source or artifacts.
6. Run syntax/type validation.
7. Compare semantic representations.
8. Run differential and regression tests.
9. Review cases that cannot be converted automatically.
10. Record migration provenance.

Example converting an old function to a new operator:

~~~text
old:
  isBefore(dateA, dateB)

new:
  dateA < dateB
~~~

The conversion is safe only if `<` shares the exact null, timezone, and ordering semantics of `isBefore`. Otherwise, the migration must retain a function adapter or ask the user to decide.

## 26. Automated Migration vs. Migration Requiring Review

Migration can be automated when:
- The AST transformation is deterministic.
- Clear equivalence rules exist.
- No information is lost.
- Observable behavior does not change.
- Test coverage adequately covers the construct.

Manual review is required when:
- Ambiguous constructs exist.
- Defaults or units change.
- Rule conflict semantics are non-equivalent.
- External functions lack adapters.
- Data is insufficient to infer new values.
- Side effects or transaction behaviors change.

Migration tools should emit warnings with source locations instead of picking an unsubstantiated interpretation.

## 27. Adapters and Compatibility Layers

A compatibility adapter lets legacy consumers use an old contract while the core moves to a new API.

Examples:
- API adapters mapping old fields to the new model.
- Runtime adapters translating old IR to current IR.
- Plugin adapters wrapping legacy extension interfaces.
- Schema adapters converting units or enums.
- DSL compatibility modules preserving old built-ins.

Adapters should:
- Have versions and lifecycles.
- Have equivalence tests.
- Clearly document deprecated status.
- Emit telemetry to identify remaining consumers.
- Have a removal plan.
- Never silently alter semantics.

Long-lived adapters create branching behavior and increase maintenance costs. Establish migration windows and sunset policies.

## 28. Dual-Read, Dual-Write, and Data Migration

When schemas change, a transition phase may be needed:
- **Dual-read:** read the new field; if absent, fall back to the old field.
- **Dual-write:** write both old and new fields during migration.
- **Backfill:** convert historical records to the new structure.
- **Reconciliation:** compare the two representations.
- **Cutover:** switch consumers exclusively to the new field.
- **Retirement:** remove the old field once zero usage is confirmed.

For example, when changing duration units from milliseconds to seconds, do not simply rename the field and divide at runtime if old data is already persisted. Perform verifiable data migration to avoid double-dividing or double-multiplying.

Dual-write creates the risk of the two copies diverging. Define the source of truth, transaction boundaries, and repair procedures if one write fails.

## 29. Rollout and Compatibility Windows

A semantic change can be deployed in stages:

1. Release a runtime that understands both old and new versions.
2. Deploy adapters or schema support.
3. Run migration and compatibility tests.
4. Shadow-evaluate the new version.
5. Canary to a subset of consumers.
6. Monitor outputs and errors.
7. Expand rollout.
8. Switch the default/active version.
9. Deprecate the old version.
10. Remove after the compatibility window closes.

Do not activate new semantics immediately on code deployment if instances or consumers are still un-upgraded. Version resolvers or feature flags can pin behavior per tenant, API version, or workflow.

## 30. Shadow Evaluation and Production Comparison

Shadow evaluation runs the new version with identical inputs/contexts without letting the new outcome trigger official side effects. This measures real-world impact safely.

Requirements:
- Pin the input snapshot.
- Use identical external facts.
- Suppress side effects in the shadow run.
- Attach versions and correlation IDs.
- Compare decisions/outputs.
- Classify discrepancies.
- Protect sensitive data.
- Bound extra system load.

Shadow results are not complete proof if the environment differs from production or lacks real dependencies, yet they expose rare edge cases missed by fixtures.

## 31. Version Pinning and Reproducibility

To reproduce a result, pin:
- DSL language version.
- Compiler/generator version.
- Runtime version.
- Ruleset/schema version.
- Plugin/extension versions.
- Dependency artifacts.
- Configuration.
- External facts or reference data snapshots.
- Evaluation time/timezone.

Storing only DSL source while running against a newer runtime can yield different results due to semantic changes. A manifest or lockfile pins the full version combination.

Decision records should store the actual resolved versions rather than mutable aliases like `latest`. Build artifacts should also embed provenance indicating which compiler and plugins created them.

## 32. Semantic Compatibility in a Plugin Ecosystem

Plugins can preserve binary interfaces while altering behavior. For instance, an old generator sorted fields alphabetically; a new plugin preserves declaration order. Consumers might rely on output ordering or golden files.

Extension compatibility contracts should specify:
- Input model semantics.
- Output artifact semantics.
- Ordering.
- Error behavior.
- Thread safety.
- Side effects.
- Determinism.
- Lifecycle.
- Runtime dependencies.

Having the plugin manager check version ranges alone is insufficient. Contract tests running plugins against the host API and representative fixture models may be required.

When an extension point changes semantics, the host can provide an adapter or bump the extension point version independently of the plugin package version.

## 33. Semantic Compatibility in Queries and Databases

Query DSLs may generate SQL or execute across multiple backends. Backends can differ semantically on:
- Null comparisons.
- String collation.
- Case sensitivity.
- Decimal arithmetic.
- Date/time functions.
- JSON extraction.
- Empty aggregates.
- Limit/offset ordering.
- Transaction isolation.

A query migrated from PostgreSQL to SQL Server may parse and run yet return different results due to collation or null ordering.

You should:
- Define a common semantic subset.
- Document backend-specific features.
- Test identical fixtures across every supported backend.
- Avoid assuming SQL dialects are equivalent.
- Maintain a provider conformance suite.
- Report unsupported features explicitly rather than emulating them inaccurately.

## 34. Semantic Compatibility of Generated APIs and Clients

Generated APIs may keep endpoints and fields while changing:
- Status codes.
- Error mappings.
- Defaults.
- Pagination.
- Sorting.
- Validation timing.
- Idempotency.
- Null serialization.
- Date/time formats.

A generated client may deserialize the new response cleanly while the application misinterprets field meaning. Contract tests and semantic documentation are required, especially when enums, units, or defaults change.

A client generator should emit code with explicit version metadata. API schemas should express representable constraints; domain rules that cannot be encoded completely must be documented separately.

## 35. Observability for Semantic Changes

During a new version rollout, monitor:
- Rate of changed decisions.
- Error code distribution.
- Validation failure rates.
- Latency and timeouts.
- Database constraint violations.
- Retry and dead-letter counts.
- Output artifact differences.
- Plugin initialization failures.
- Cache hits/misses.
- Consumer version distribution.

Metrics must carry version IDs for accurate comparison. Without knowing which ruleset served a request, explaining outcome shifts is difficult.

Do not log full sensitive inputs for comparison. Use synthetic samples, hashes, aggregate statistics, or redacted traces per policy.

## 36. Example: Changing Pricing Calculation Semantics

Suppose an old DSL version calculates post-tax price as:

~~~text
total = subtotal * (1 + taxRate)
~~~

The new version applies currency rounding per line item rather than rounding only the grand total.

The two formulas can differ by a few minor currency units across multi-line orders. Syntax and types remain unchanged, yet rounding semantics changed.

Migration workflow:
1. Document rounding mode and rounding boundaries explicitly.
2. Build fixtures covering single-line, multi-line, and boundary inputs.
3. Run both old and new versions on identical inputs.
4. Analyze discrepancies.
5. Confirm the change against business policy.
6. Version the rule or DSL behavior.
7. Run shadow evaluation on sanitized samples.
8. Roll out by cohort.
9. Store the applied version in invoice/decision records.
10. Do not recalculate historical invoices using new semantics unless policy mandates it.

This example demonstrates that compatibility cannot be deduced from function signatures or schemas.

## 37. Java Example: Comparing Outcomes Across Two Versions

A conceptual harness can execute the same scenario against two runtimes:

~~~java
record ObservedResult(
    Object value,
    String errorCode,
    List<DomainEvent> events
) {}

ObservedResult runScenario(
        RuleRuntime runtime,
        TestInput input) {

    TestEventCollector events = new TestEventCollector();

    try {
        Object value = runtime.evaluate(input, events);
        return new ObservedResult(value, null, events.events());
    } catch (RuleException ex) {
        return new ObservedResult(
            null,
            ex.code(),
            events.events()
        );
    }
}
~~~

Test:

~~~java
@Test
void newRuntimePreservesSupportedDecisionBehavior() {
    ObservedResult oldResult =
        runScenario(oldRuntime, fixtureInput());

    ObservedResult newResult =
        runScenario(newRuntime, fixtureInput());

    assertEquals(oldResult.value(), newResult.value());
    assertEquals(oldResult.errorCode(), newResult.errorCode());
    assertEquals(oldResult.events(), newResult.events());
}
~~~

In real systems, normalize unstable values such as generated IDs or timestamps when they are outside the contract. Never suppress a difference merely to make tests pass; normalize only when the contract defines those values as observationally irrelevant.

## 38. Process for Managing Semantic Compatibility

Apply the following process:

1. **Identify consumers:** who uses source, schemas, runtimes, or artifacts.
2. **Document behavioral contracts:** outputs, errors, ordering, time, side effects, and guarantees.
3. **Classify changes:** syntax, structure, types, defaults, behavior, data, or runtime.
4. **Generate semantic diffs:** highlight behaviors that may change.
5. **Determine compatibility scope:** backward, forward, source, binary, schema, or behavioral.
6. **Design migrations:** AST transforms, adapters, data backfills, or API versions.
7. **Write regression/equivalence tests:** using fixtures and properties.
8. **Run differential testing:** identical inputs across old/new.
9. **Check external dependencies:** plugins, databases, backends, and consumers.
10. **Shadow/canary rollout:** measure differences on a bounded scope.
11. **Monitor observability:** attach versions to metrics and traces.
12. **Pin provenance:** persist actual versions on artifacts and decisions.
13. **Deprecate with timelines:** notify and track legacy consumers.
14. **Remove after migration:** only once the compatibility window ends.

## 39. Common Mistakes

- Checking only that source parses and concluding compatibility.
- Assuming unchanged field names imply unchanged semantics.
- Changing defaults without considering legacy clients.
- Changing units without migrating persisted data.
- Leaving `null` and missing semantics undefined.
- Allowing timezones to depend on host settings.
- Changing ordering or priority without testing multi-rule matches.
- Comparing text outputs while ignoring side effects.
- Using mocks that fail to reflect real serialization or protocols.
- Replaying decisions on a new runtime without pinning external facts.
- Caching artifacts without compiler/plugin versions in the key.
- Allowing shadow evaluations to emit side effects.
- Rolling back code without handling data written under new semantics.
- Keeping adapters indefinitely without a sunset plan.
- Failing to store resolved versions in audit/decision records.

## 40. Design Principles

- **Treat behavior as contract:** syntax and type signatures alone do not define compatibility.
- **Specify semantics explicitly:** define null, defaults, units, time, ordering, errors, and side effects.
- **Distinguish compatibility types:** source, binary, schema, data, API, operational, and behavioral.
- **Use a canonical IR when appropriate:** compare semantics after normalizing source.
- **Produce semantic diffs:** explain behavioral shifts rather than showing only text diffs.
- **Test both versions on identical inputs:** differential and regression tests expose divergences.
- **Use property/metamorphic tests:** verify invariants when expected outputs are unavailable.
- **Ground migrations in evidence:** never guess when conversions are non-equivalent.
- **Time-box adapters:** support legacy consumers through compatibility windows, then remove cleanly.
- **Pin every critical dependency:** compiler, runtime, plugins, schemas, rulesets, and external facts.
- **Deploy in stages:** shadow, canary, and observed rollouts.
- **Never replay side effects:** decision replay must separate computation from external actions.
- **Preserve provenance:** every artifact and decision must record the exact versions used.
- **Test real backends:** queries, databases, and protocols can differ semantically.
- **Account for data in rollbacks:** reverting code does not revert already written data.
- **Monitor behavior post-rollout:** tag metrics and traces with versions to catch drift.

Semantic compatibility allows a DSL system to evolve while upholding the guarantees relied upon by source authors, API consumers, and runtimes. When behavioral contracts are defined, changes classified via semantic diffs, migrations verified through differential and regression tests, versions pinned, and rollouts observed, a system can evolve syntax, schemas, or implementations while maintaining control over program and data meaning across generations of versions.
