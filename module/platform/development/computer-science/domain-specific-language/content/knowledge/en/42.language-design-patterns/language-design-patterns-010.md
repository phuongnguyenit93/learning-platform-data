# Identifying Anti-Patterns

## 1. What Is an Anti-Pattern in DSL Design?

In Domain-Specific Language (DSL) design, an **anti-pattern** is a way of organizing syntax, semantics, the compiler, runtime, or APIs that repeatedly leads to confusion, high maintenance cost, frequent errors, or poor extensibility.

An anti-pattern is not necessarily syntactically invalid code. It may work fine in a small example yet incur heavy costs as the DSL gains users, features, plugins, or integrations.

For example, a workflow DSL might allow users to invoke any Java method by passing class and method names as strings. That seems flexible at first, yet eliminates type checking, makes permission boundaries hard to enforce, couples source to host implementation details, and hides errors until runtime.

Identifying anti-patterns means observing symptoms, understanding root causes, and evaluating consequences in context. The goal is not to label every unconventional design wrong, but to spot choices that degrade quality or obstruct the DSL's goals.

## 2. Why Identify Anti-Patterns Early?

A DSL sits between domain experts and software systems. One design choice can simultaneously affect:

- Authors and readers of DSL programs.
- Compiler and runtime developers.
- Host API integrators.
- Plugin or extension authors.
- Testers and operators.
- Maintainers of versions, migrations, and documentation.

Anti-patterns accumulate gradually. An unclear default causes minor confusion at first; later, many projects depend on it, making semantic fixes painful.

Early identification helps:

1. Reduce hard-to-diagnose errors.
2. Keep syntax and semantics consistent.
3. Reduce coupling between the DSL and the host application.
4. Protect security boundaries.
5. Keep the compiler and runtime testable.
6. Limit breaking changes and migration costs.
7. Let the DSL evolve around domain needs rather than accidental implementation structures.

## 3. How to Identify an Anti-Pattern

Do not rely merely on a hunch that code "looks ugly." Analyze an issue systematically:

~~~text
Observe symptoms
        |
        v
Collect reproducible examples
        |
        v
Identify design root cause
        |
        v
Assess impact and scope
        |
        v
Compare against DSL goals
        |
        v
Choose small verifiable change
        |
        v
Re-measure after refactor
~~~

### 3.1 Finding Recurring Symptoms

A single error may just be a bug. Anti-patterns show up across multiple situations: users repeatedly guessing syntax, the compiler accumulating special-case branches, plugins relying on internal classes, or the same rule implemented in several places.

### 3.2 Considering Context

A choice may be reasonable in a small internal DSL yet unsuitable for a public language with many plugins. Consider:

- Scale and lifecycle of the DSL.
- User skill level.
- Domain stability.
- Data sensitivity and execution impact.
- Performance and security requirements.
- Migration and compatibility costs.

### 3.3 Separating Symptoms from Causes

For instance, frequent parser errors may be a symptom of an ambiguous grammar, or of context-poor diagnostics, or of weak test fixtures. Polishing messages alone will not fix an ambiguous grammar.

### 3.4 Using Evidence

Gather source examples, test failures, compile times, adapter counts, runtime errors, user feedback, and change history. Avoid proposing sweeping refactors based on a single hard-to-read snippet.

## 4. Anti-Pattern: A DSL That Is Merely Another Syntax for a General-Purpose Language

A DSL should express domain concepts using an appropriate model. If the DSL only swaps brackets or keyword names while still forcing users to understand the entire host language, its specialized value is very low.

### Signs

- Users must know many host-language details.
- Syntax is just a thin wrapper around a general-purpose API.
- DSL documentation must explain many non-domain rules.
- Users cannot read a DSL program without opening its implementation.

### Example

~~~text
execute(
  new WorkflowBuilder()
    .withStep(new ValidateOrder())
    .withStep(new ChargePayment())
    .withRetry(3)
)
~~~

If the goal is describing workflows for domain experts, a declarative form may be far more readable:

~~~text
workflow OrderProcessing {
  step ValidateOrder
  step ChargePayment retry 3
}
~~~

### Consequences

The DSL fails to reduce cognitive complexity, is hard to analyze statically, and struggles to emit domain-relevant diagnostics.

### Remedy

Identify core domain concepts, design syntax expressing those concepts directly, and open host-language escape hatches only in controlled ways.

## 5. Anti-Pattern: Overly Complex Grammar

A grammar becomes hard to understand when it accumulates too many equivalent syntaxes, exceptions, and context-sensitive rules.

### Signs

- Multiple ways to write the exact same meaning without clear justification.
- One production with too many special-case branches.
- The parser must inspect global state to decide how to parse.
- Error recovery produces unpredictable diagnostics.
- Small changes introduce ambiguity elsewhere.

### Example

~~~text
when order.total > 100
if order.total > 100
where order.total > 100
condition(order.total > 100)
~~~

If all four share identical semantics, users must learn multiple forms and the compiler must maintain multiple parse paths.

### Consequences

The grammar becomes hard to evolve, documentation bloats, formatters struggle to standardize output, and users do not know which form to pick.

### Remedy

- Choose one canonical form.
- Retain aliases only for clear benefits, such as legacy syntax compatibility.
- Modularize the grammar by construct or module.
- Write tests for precedence, ambiguity, and error recovery.
- Define deprecation rules for old syntax.

Do not simplify a grammar by deleting a construct that actually has distinct semantics merely because it looks similar to another.

## 6. Anti-Pattern: Ambiguous Syntax and Inconsistent Semantics

Ambiguous syntax prevents authors from predicting how the parser or runtime interprets a program.

### Signs

- An expression can be read in multiple ways.
- The same keyword has different semantics in unexplained contexts.
- Operator precedence is unpublished.
- Syntax accepts a construct that the runtime processes differently than users expect.

### Example

~~~text
if a + b * c > limit
  ...
~~~

If multiplication and addition precedence are unclear, users cannot tell how the expression groups.

### Consequences

Users guess, sprinkle parentheses defensively, or hit bugs late at runtime.

### Remedy

- Publish precedence and associativity.
- Use clear AST shapes.
- Avoid making the same token mean different things based on hidden state.
- Emit diagnostics on invalid constructs.
- Use boundary examples to verify semantics.

## 7. Anti-Pattern: Excessive Implicit Conversions

Implicit conversions keep syntax terse, yet too many automatic coercions make semantics unpredictable.

### Signs

- Strings silently convert to numbers, dates, or enums.
- `Null` silently turns into default values.
- Incompatible types still pass through multi-step conversions.
- Two identical expressions yield different results due to conversion context.

### Example

~~~text
let total = "100" + 20
~~~

Users may not know whether the result is the string `"10020"` or the number `120`.

### Consequences

Logic bugs are hard to spot, the type checker grows complex, and changing conversion rules breaks existing programs.

### Remedy

- Define a conversion matrix.
- Permit only safe, predictable implicit conversions.
- Require explicit conversions where data or precision could be lost.
- Distinguish `null`, missing, and default.
- Diagnostics should clearly report actual and expected types.

## 8. Anti-Pattern: Stringly Typed DSL

Stringly typed design represents structured concepts using arbitrary strings.

### Signs

- State names, resource types, and operations are all plain strings.
- The compiler cannot validate function or field names.
- Typos are caught only at runtime.
- Multiple places repeat identical magic strings without a shared definition.

### Example

~~~text
call("approveOrder", "ORD-100", "HIGH")
~~~

A strongly typed interface:

~~~text
orders.approve(
  orderId: OrderId("ORD-100"),
  priority: Priority.HIGH
)
~~~

### Consequences

Autocomplete, static validation, and refactoring suffer; errors surface only at runtime.

### Remedy

Use domain types, enums, or symbol resolution for values with defined meanings. Strings remain appropriate for free text, labels, or uncatalogued data.

## 9. Anti-Pattern: Magic Values and Hidden Defaults

Unpublished default values can alter behavior without users noticing.

### Signs

- Missing fields trigger arbitrary runtime defaults.
- Timeouts, retries, or timezones come from hidden configuration.
- Identical source behaves differently across hosts or environments.
- Users must ask why a rule evaluated differently.

### Example

~~~text
schedule every 1 day
~~~

Whether "one day" means 24 hours or a calendar day in the tenant's timezone must be explicitly specified.

### Consequences

Hard to reproduce, hard to debug, and prone to divergence between development and production.

### Remedy

- Publish defaults.
- Allow explicit configuration at the proper scope.
- Use safe defaults.
- Record applied defaults in execution metadata when needed.
- Emit diagnostics or warnings for error-prone configurations.

## 10. Anti-Pattern: Global Context and Hidden State

Global mutable state makes behavior depend on prior runs or concurrent executions.

### Signs

- DSL functions read environment variables or singletons not passed explicitly.
- One tenant sees another tenant's data.
- Tests pass only when run in a specific order.
- The runtime stores per-process context in a static map.
- One plugin mutating configuration affects other plugins.

### Example

~~~java
static String currentTenant;

static void execute(String tenant, Program program) {
    currentTenant = tenant;
    program.run();
}
~~~

Two concurrent executions can overwrite each other's `currentTenant`.

### Remedy

- Pass execution context explicitly.
- Prefer immutable context.
- Isolate state by request, tenant, or process.
- Define thread-safety and lifecycle rules.
- Write concurrency tests for context isolation.

## 11. Anti-Pattern: Unclear Side Effects

A function that looks like a pure calculation while writing to a database, sending emails, or emitting events causes nasty surprises.

### Signs

- Functions named `calculate` or `lookup` cause side effects.
- Re-evaluating an expression runs commands multiple times.
- Automatic retries trigger duplicate transactions.
- Users cannot tell which operations mutate external state.

### Example

~~~text
let result = customer.balance()
~~~

If `balance()` silently writes an audit entry or calls a billing API, the function name misrepresents behavior.

### Consequences

Hard to reason about, hard to cache, unsafe to retry, and risks duplicate side effects.

### Remedy

- Separate queries from commands.
- Use action-oriented names.
- Define side-effect metadata.
- Require idempotency keys for retriable commands.
- Separate transaction boundaries.
- Clarify replay and cancellation semantics.

## 12. Anti-Pattern: Mixing Compile-Time and Runtime

The compiler and runtime have distinct responsibilities. When their boundary blurs, the system duplicates logic and misses early errors.

### Signs

- Type checking runs only after execution starts.
- The runtime unnecessarily re-parses source repeatedly.
- The compiler calls production services to determine semantics.
- Diagnostics depend on unsnapshotted environment data.

### Consequences

Errors appear late, builds are non-reproducible, and compilation depends on external systems.

### Remedy

- Perform syntax, symbol, and type validation at compile time whenever possible.
- Reserve runtime for evaluation and runtime-only data.
- Explicitly define which parts require dynamic lookup.
- Snapshot configuration or capability versions affecting compilation.
- Avoid side effects during compilation.

Some DSLs are intentionally dynamic. What matters is publishing the boundaries and consequences of dynamic behavior.

## 13. Anti-Pattern: Unrestricted Runtime Reflection

Allowing the DSL to invoke arbitrary host classes, methods, or properties via reflection creates an overly wide escape hatch.

### Signs

- Source contains class or method names as strings.
- The compiler does not know which functions are permitted.
- Plugins can access internal objects.
- Authorization relies solely on whether a method happens to be public.

### Consequences

Loss of static checking, expanded attack surface, tight coupling to host implementation, and versioning pain.

### Remedy

- Use a function registry or capability descriptors.
- Publish signatures and return types.
- Enforce allowlists.
- Verify authorization at runtime.
- Restrict reflection to internal adapters if truly unavoidable.

## 14. Anti-Pattern: Host API Leaking into the DSL

A DSL becomes coupled to host frameworks or internal models when it exposes application objects directly.

### Signs

- The DSL must know about ORM entities, servlet requests, or UI widgets.
- Framework changes force rewriting DSL source.
- The same DSL cannot run in another environment.
- Plugins depend on unsupported internal packages.

### Consequences

Hard to test, hard to swap hosts, hard to upgrade frameworks, and unclear public contracts.

### Remedy

- Design a domain-oriented host API.
- Use DTOs or immutable value objects.
- Use adapters / an anti-corruption layer.
- Publish capabilities and API versions.
- Expose only data needed for the domain.

## 15. Anti-Pattern: One Catch-All Abstraction for Everything

A single oversized interface or object becomes a dumping ground for every function, state, and dependency.

### Signs

- A `HostContext` has hundreds of methods.
- Every module depends on `ApplicationService`.
- Small changes require editing many components.
- Permissions cannot be granted at fine-grained capability levels.

### Consequences

High coupling, hard testing, overly broad permissions, and unclear ownership.

### Remedy

Split interfaces by domain/capability such as `OrderReader`, `PaymentCommands`, `AuditSink`, or `ResourceResolver`. Keep APIs small and focused without fragmenting to the point where every single method has a pointless interface.

## 16. Anti-Pattern: Multiple Sources of Truth

When the same rule or schema is declared in multiple places, they inevitably drift apart.

### Signs

- Grammar and documentation describe different things.
- Built-in functions are registered separately in the compiler, runtime, and editor.
- Type schemas are duplicated across plugins.
- Version compatibility is recorded in multiple unsynchronized files.

### Consequences

One tool accepts syntax that another rejects; autocomplete suggests functions missing at runtime; documentation becomes untrustworthy.

### Remedy

- Establish a single source of truth for grammars, schemas, and function descriptors.
- Generate documentation or registries from shared metadata where appropriate.
- Verify consistency via contract tests.
- Avoid generating code from a source that fails to capture full semantics.

## 17. Anti-Pattern: Generic Error Messages

A diagnostic like `"Invalid DSL"` gives users no clue where the problem is or how to fix it.

### Signs

- All failures collapse into one generic exception.
- Missing source ranges.
- No distinction between syntax, type, permission, and runtime failures.
- Messages leak internal stack traces or lack stable error codes.

### Consequences

Users cannot self-diagnose errors, support burden rises, and tests cannot reliably assert behavior.

### Remedy

- Use stable diagnostic codes.
- Include severity, source range, and related information.
- Distinguish user errors from system errors.
- Suggest fixes where grounded.
- Keep messages safe without leaking secrets or internals.

## 18. Anti-Pattern: Unpredictable Parser Error Recovery

Parsers may try to continue after a syntax error to report multiple issues, yet careless recovery builds distorted ASTs.

### Signs

- One tiny typo triggers dozens of unrelated diagnostics.
- The parser skips too many tokens.
- Partial ASTs lack clear invalid markers.
- Diagnostics point to wrong source locations.

### Consequences

Editors display noisy errors, users edit the wrong lines, and downstream phases receive unreliable structures.

### Remedy

- Define synchronization tokens.
- Mark error or incomplete nodes explicitly.
- Limit cascading diagnostics.
- Skip unsafe semantic rules on invalid nodes.
- Write fixtures for malformed inputs and recovery behavior.

## 19. Anti-Pattern: Grammar and Domain Model Divergence

A DSL may start aligned with a domain model yet gradually accumulate syntax that no longer reflects business concepts.

### Signs

- The same domain concept has multiple names.
- Syntax forces users to know internal identifiers.
- Domain changes do not reflect into the DSL.
- The compiler holds customer-specific special-case mappings.

### Consequences

The DSL loses specialization, documentation gets harder to teach, and every domain shift adds compatibility exceptions.

### Remedy

- Maintain a glossary.
- Collaborate with domain experts.
- Use a consistent ubiquitous language.
- Separate the domain model from the persistence model.
- Evaluate syntax against real use cases.

## 20. Anti-Pattern: Stuffing Every Use Case into One DSL

A single DSL can grow too broad when forced to serve unrelated domains or user groups with conflicting needs.

### Signs

- The grammar contains many constructs used by only one group.
- Users must learn numerous irrelevant concepts.
- Feature flags and modes drastically alter syntax.
- Each domain demands numerous exceptions.

### Consequences

The language becomes hard to learn, hard to test, and hard to keep backward compatible.

### Remedy

- Define bounded contexts.
- Split DSLs or modules by domain where semantics genuinely differ.
- Share foundational types/APIs intentionally.
- Use extension points for clean extensions.
- Avoid building a general-purpose language merely to avoid having multiple small DSLs.

## 21. Anti-Pattern: Overengineering and Premature Abstraction

Designing a generalized framework before understanding real use cases adds needless complexity to the DSL.

### Signs

- Multiple abstractions with only one implementation.
- A plugin system built before any extension need exists.
- Grammar supporting modes with no users.
- Configuration exposing dozens of unused options.

### Consequences

Higher learning, testing, documentation, and maintenance costs.

### Remedy

- Start from real use cases.
- Place extension points only where change is reasonably expected.
- Defer general abstractions until repeated evidence justifies them.
- Monitor usage and retire unneeded APIs per policy.

## 22. Anti-Pattern: Missing Resource Limits

A DSL may allow expressions, loops, recursion, or queries to consume unbounded resources.

### Signs

- The parser accepts infinitely nested inputs.
- The runtime lacks execution deadlines.
- Loops lack quotas or cancellation.
- One function can load an entire dataset.
- One tenant can monopolize the worker pool.

### Consequences

Denial of service, rising operational costs, and cross-tenant interference.

### Remedy

- Limit source size, AST depth, and node counts.
- Enforce execution timeouts and instruction budgets.
- Support cancellation and concurrency quotas.
- Paginate data.
- Isolate workers and tenants.
- Monitor resource consumption.

## 23. Anti-Pattern: Uncontrolled Escape Hatches

Escape hatches let users bypass DSL abstractions to call the host language or arbitrary code.

### Signs

- A script block can access the filesystem or network.
- No policy separation between dev and production environments.
- The compiler cannot inspect escape-block contents.
- Plugins can escalate privileges beyond the capability model.

### Consequences

Loss of portability, static analysis, reproducibility, and security isolation.

### Remedy

- Provide escape hatches only for clear use cases.
- Assign separate permissions and disable by default in untrusted environments.
- Define type boundaries and serialization.
- Audit all usages.
- Plan to replace them with domain APIs once needs stabilize.

## 24. Anti-Pattern: Plugin Coupling and Unstable Extension Contracts

Plugins extend a DSL yet can couple the host to extension implementations.

### Signs

- Plugins access internal classes.
- The host changes lifecycle behavior without versioning.
- Plugins register global listeners without disposing them.
- Dependency conflicts block other plugins from loading.
- No compatibility matrix exists.

### Consequences

Host upgrades break multiple plugins; one plugin failure can crash the entire application.

### Remedy

- Publish a public extension API.
- Version contracts and capabilities.
- Define lifecycle, thread safety, and error isolation.
- Use plugin descriptors and dependency validation.
- Test host/plugin version matrices.

## 25. Anti-Pattern: Neglected Versioning and Migration

DSL source, AST/IR, persisted process state, and plugins can outlive a single release.

### Signs

- New compilers cannot read old source.
- Persisted workflow state lacks a schema version.
- APIs are removed without a deprecation window.
- Users must guess how to fix syntax.

### Consequences

Disruptive upgrades, unreadable data, and heavier support burden.

### Remedy

- Distinguish product version, language version, and API version.
- Maintain compatibility matrices.
- Establish deprecation policies and migration guides.
- Version persisted schemas.
- Use expand-and-contract when changing fields or contracts.
- Test rollbacks against new data.

## 26. Anti-Pattern: Happy-Path-Only Tests

A DSL may pass simple examples yet fail on boundary inputs, errors, or concurrency.

### Signs

- Only a few example tests exist.
- Malformed source goes untested.
- No tests for type mismatches and error recovery.
- Golden baselines are updated without review.
- Tenant isolation or permissions go untested.

### Consequences

Regressions and security flaws easily slip into releases.

### Remedy

- Add boundary and negative cases.
- Use golden tests for structured outputs.
- Use property/fuzz testing for parsers and serializers.
- Test error handling, cancellation, and concurrency.
- Test permissions and resource limits.
- Combine unit, integration, and compatibility tests.

## 27. Anti-Pattern: Documentation Out of Sync with Implementation

Documentation is part of the user interface. Stale docs make even a technically sound DSL hard to use.

### Signs

- Examples fail on the current version.
- Syntax reference omits new constructs.
- Deprecations are undocumented.
- Diagnostic codes lack explanations.
- API reference disagrees with the function registry.

### Consequences

Users learn wrong patterns, write invalid source, and lose trust in the documentation.

### Remedy

- Version documentation.
- Execute examples in tests where appropriate.
- Generate references from authoritative metadata.
- Update migration guides alongside breaking changes.
- Assign owners for each section of documentation.

## 28. Summary Table of Signs and Remedies

| Anti-Pattern | Key Signs | Primary Remedy |
|---|---|---|
| DSL wrapping host language | Users must know host internals | Design domain-oriented syntax |
| Overly complex grammar | Many aliases and exceptions | Standardize constructs |
| Ambiguous semantics | Same source interpreted differently | Publish precedence and behavior |
| Excessive implicit conversions | Unpredictable type coercions | Explicit conversion rules |
| Stringly typed | Names and states are arbitrary strings | Domain types and symbol resolution |
| Magic defaults | Behavior depends on hidden config | Published defaults |
| Global mutable state | Cross-request leakage | Per-execution context |
| Hidden side effects | Query-like functions mutate data | Query/command separation |
| Mixed compile/runtime | Errors appear only at runtime | Bounded static validation |
| Arbitrary reflection | Invoking arbitrary classes/methods | Function registry and allowlists |
| Host API leakage | DSL coupled to frameworks | Adapters and domain APIs |
| God object | One context/service does everything | Capability-scoped interfaces |
| Multiple sources of truth | Grammar, docs, registry diverge | Unified contract metadata |
| Generic errors | Missing codes/ranges | Clear diagnostic model |
| Unpredictable recovery | Diagnostic cascades | Synchronization and invalid nodes |
| Overengineering | Abstractions lacking use cases | Start from real needs |
| Missing resource limits | Unbounded execution | Quotas, timeouts, and isolation |
| Broad escape hatches | Arbitrary code execution | Capabilities and auditing |
| Plugin coupling | Dependence on internal APIs | Stable extension contracts |
| Neglected versioning | Upgrades break source/state | Versioning and migration policies |
| Happy-path-only tests | Missing negative/boundary cases | Risk-based testing |
| Docs drift | Stale examples/references | Docs-as-code and executable examples |

## 29. Assessing Severity

Not every anti-pattern requires an immediate refactor. Evaluate across multiple dimensions:

### 29.1 User Impact

Are users frequently confused, writing workarounds, or unable to predict behavior?

### 29.2 Change Cost

Does a small change require modifying multiple modules or plugins?

### 29.3 Defect Risk

Does the design increase risks of data corruption, wrong business decisions, or regressions?

### 29.4 Security Impact

Could it allow privilege escalation, cross-tenant access, untrusted code execution, or resource exhaustion?

### 29.5 Operational Impact

Is it hard to debug, observe, roll back, or recover?

### 29.6 Frequency

Is the problem isolated or recurring across features and teams?

A simple prioritization scheme:

| Priority | Criteria | Action |
|---|---|---|
| Critical | Active security or data-loss risk | Contain impact immediately |
| High | Widespread bugs or blocks important changes | Schedule near-term fix |
| Medium | Raises costs or causes recurring errors | Refactor within scope |
| Low | Mainly readability or cleanup | Address alongside related changes |

## 30. Refactoring to Eliminate Anti-Patterns

Refactoring should have a clear goal and preserve committed behavior.

### 30.1 Write Tests First

Create fixtures for current and desired behavior. If current behavior is already buggy, explicitly record the specification-compliant expectation.

### 30.2 Identify the Boundary

Choose what must change: grammar, type system, host API, runtime, plugin contract, or documentation. Avoid rewriting the whole system when the issue sits at a small boundary.

### 30.3 Change Incrementally

Example replacing a stringly typed function call:

~~~text
Before:
call("approveOrder", "ORD-100", "HIGH")

After:
orders.approve(
  orderId: OrderId("ORD-100"),
  priority: Priority.HIGH
)
~~~

Roll out in stages:

1. Register typed function descriptors.
2. Add the new syntax.
3. Keep the old alias during a transition period.
4. Emit deprecation diagnostics.
5. Provide a migration tool or guide.
6. Remove the old form per version policy.

### 30.4 Re-Measure

After refactoring, compare:

- Number of special-case branches.
- Grammar complexity.
- Compile/runtime error rates.
- Diagnostic quality.
- Cross-module dependency counts.
- Build/test times.
- Workaround prevalence.

### 30.5 Avoid Cosmetic Refactors

Renaming classes or splitting files does not automatically remove an anti-pattern. Address the root cause making behavior confusing or hard to maintain.

## 31. Distinguishing Anti-Patterns from Intentional Trade-Offs

Some choices resemble anti-patterns yet represent reasonable trade-offs.

For example:

- A small DSL may use simple syntax instead of building a full type system.
- An internal host may expose concrete APIs rather than a generalized plugin framework.
- A runtime may stay dynamic to support frequently changing rules.
- Certain implicit conversions may be kept because the domain has well-established conversion rules.

To distinguish, ask:

1. Does the decision solve a real need?
2. Are costs and risks understood and accepted?
3. Is the behavior documented?
4. Are there ways to bound the impact?
5. When needs evolve, is there a migration path?

An intentional trade-off has clear reasons, scope, and limits. An anti-pattern typically persists out of history or short-term convenience with nobody owning the consequences.

## 32. DSL Design Review Checklist

When reviewing a DSL feature or architecture, use these questions:

1. Does the syntax express domain concepts accurately?
2. Are there unnecessary equivalent ways to write the same thing?
3. Are semantics clear and consistent?
4. Does type checking catch errors early?
5. Are defaults and conversions transparent?
6. Are side effects clearly represented?
7. Can context and state leak across scopes?
8. Does the host API expose too many implementation details?
9. Do any functions or plugins exceed needed capabilities?
10. Do errors have clear codes, source ranges, and recovery behavior?
11. Are resource limits enforced on inputs and execution?
12. Are versioning and migration accounted for?
13. Do tests cover negative, boundary, and compatibility cases?
14. Does documentation reflect the actual contract?

These questions guide design discussion rather than serving as rigid rules to reject every change automatically.

## 33. Comprehensive Example: Identifying Anti-Patterns in a Workflow DSL

Suppose a workflow DSL initially uses:

~~~text
run("validateOrder", input)
run("chargePayment", input)
run("sendEmail", input)
~~~

Over time, several issues emerge:

- Function names are strings, so typos fail only at runtime.
- No type checking for inputs.
- `run()` can call any function registered in the host.
- Unclear which functions produce side effects.
- Workflow retries risk charging payment twice.
- Diagnostics only return `"Execution failed"`.

### 33.1 Identification

This combines a stringly typed API, overly broad reflection/service lookup, unclear side effects, and a weak error contract.

### 33.2 Target Design

~~~text
orders.validate(input.order)
payments.charge(
  payment: input.payment,
  idempotencyKey: execution.id
)
notifications.sendReceipt(input.customer)
~~~

### 33.3 Contract Changes

- Functions carry descriptors and type signatures.
- The compiler resolves symbols and checks inputs.
- The runtime grants capabilities per execution.
- Sensitive commands carry idempotency keys.
- Errors include stable codes and source locations.
- Host APIs enforce authorization.

### 33.4 Migration

Keep `run()` as a compatibility adapter for a transition window, emit warnings for legacy functions, and supply a migration guide. Once consumers migrate, remove it according to the published major-version policy.

### 33.5 Expected Outcome

DSL authors get earlier errors, the runtime enforces tighter permissions, retries become safer, and the host can evolve implementations without coupling DSL source to internal classes.

## 34. Self-Check Questions

1. What is an anti-pattern in DSL design?
2. Why can a working approach still be an anti-pattern?
3. How do you distinguish symptoms from design root causes?
4. When is a DSL merely a wrapper around a host language?
5. What problems does an overly complex grammar cause for parsers and users?
6. How can excessive implicit conversions make semantics unpredictable?
7. How does stringly typed design impair static checking?
8. How can magic defaults cause execution environments to behave differently?
9. Why is global mutable context dangerous in a multi-tenant runtime?
10. How do hidden side effects complicate retries and caching?
11. How should compile-time and runtime divide responsibilities?
12. How does unrestricted reflection expand the attack surface?
13. What coupling does host API leakage introduce?
14. How does a God object hinder fine-grained capability control?
15. How can multiple sources of truth cause the compiler, editor, and docs to diverge?
16. What information should a good diagnostic include?
17. How does poor parser error recovery cause cascades?
18. When should one DSL be split into multiple DSLs by bounded context?
19. Why are resource limits and escape hatch policies important?
20. Which parts of a plugin contract must remain stable?
21. Which risks do versioning and migration prevent?
22. Why do golden tests not replace unit and property tests?
23. How do you distinguish an anti-pattern from an intentional trade-off?
24. What before-and-after evidence does a good refactor require?

Identifying anti-patterns helps teams spot design choices that generate cost or risk for a DSL. By evaluating symptoms, root causes, impact, and domain goals, teams can apply scoped refactors, preserve necessary compatibility, and improve usability, testability, security, and operations.
