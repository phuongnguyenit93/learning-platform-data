# Decision Framework

## 1. What Is a Decision Framework in DSL Design?

A decision framework is a structured approach for choosing among multiple design alternatives based on goals, constraints, evidence, and risks. When building a DSL (Domain-Specific Language), teams routinely face choices carrying distinct strengths and costs: parser generator vs. handwritten parser, interpreter vs. compiler, declarative vs. imperative syntax, static vs. dynamic typing, single shared backend vs. specialized adapters.

No single option is universally optimal for every DSL. A design suited to a small configuration DSL can fail on a high-volume query engine or a side-effecting workflow engine. A decision framework helps teams select the option fitting their specific context and explain why that decision was made.

For example, when selecting how to execute a DSL:

| Option | Key benefit | Key cost |
|---|---|---|
| Tree-walking interpreter | Easy to implement and debug | Runtime dispatch can be slow |
| Bytecode VM | Uniform runtime model | Requires an instruction set and VM |
| JIT compiler | Optimizes for live workloads | Warm-up overhead and high complexity |
| AOT compiler | Fast startup, standalone artifacts | Target-specific builds and complex pipelines |

A decision framework guides evaluating workload, latency, startup time, memory, portability, team skills, and maintenance cost before committing.

## 2. Why Do We Need a Decision Framework?

DSL architectural decisions carry long-term consequences. A parser choice affects grammar evolution, IDE tooling, and error recovery. A type-system choice impacts the compiler, runtime, documentation, and migrations. A backend abstraction shapes portability for years.

A decision framework helps:

1. Clarify the real problem to solve.
2. Separate hard requirements from preferences or assumptions.
3. Compare options against a consistent set of criteria.
4. Surface hidden costs and cascading impacts.
5. Avoid picking technology solely because it is trendy or familiar.
6. Validate assumptions using prototypes and benchmarks.
7. Record rationale, evidence, and accepted risks.
8. Help stakeholders understand trade-offs.
9. Establish a basis for future review and revision.
10. Cut down repeated debates when team members or contexts change.

A framework does not replace an architect's judgment. It grounds judgment in evidence and makes reasoning explicit.

## 3. Start From the Problem and Context

Do not begin by asking "which technology should we use?" First describe the problem, users, and environment where the DSL will run.

Key questions:

- Who does the DSL serve: developers, analysts, operators, or business users?
- What kinds of logic must users express?
- Does the DSL run in an editor, server, embedded runtime, or CI?
- How many projects or modules will exist?
- Will source files be stored long-term?
- Are there multiple backends or runtimes?
- How frequently will the grammar and schemas change?
- Does the system have specific latency, throughput, or startup targets?
- Are the data and operations sensitive?
- Who owns operations and maintenance?

Example context:

~~~text
Use case:
  Analysts define reporting queries over business data.

Constraints:
  - Queries must be type checked before execution.
  - Tenant data must remain isolated.
  - The same query model should support SQL and test execution.
  - Query response target is under 500 ms for common reports.
  - The team has limited compiler engineering capacity.
~~~

Context eliminates unsuitable options before detailed comparison begins.

## 4. Identify Stakeholders and Decision Makers

A DSL design affects multiple groups:

- Language designers: grammar, type system, and semantics.
- Compiler/runtime engineers: parser, optimizer, and execution.
- Domain experts: vocabulary and business rules.
- Application developers: integrations and APIs.
- Operators: deployment, monitoring, and recovery.
- Security owners: identity, policy, and data protection.
- End users: learnability and day-to-day usability.

Not every stakeholder decides every issue. Clarify:

- Who proposes options?
- Who supplies requirements or evidence?
- Who reviews?
- Who approves high-impact decisions?
- Who owns implementation and follow-up?

Decisions affecting the language's public contracts require explicit owners and broader review than internal implementation changes.

## 5. Distinguish Drivers, Constraints, and Preferences

Three categories of input are frequently conflated:

### 5.1. Decision drivers

Drivers are key factors steering the choice:

- Compile time.
- Runtime latency.
- Extensibility.
- Type safety.
- Portability.
- Learnability.
- Maintainability.

### 5.2. Constraints

Constraints are non-negotiable requirements:

- Must run on supported JDK versions.
- Must remain compatible with existing artifact formats.
- Must not execute untrusted code outside a sandbox.
- Must stay within device memory budgets.
- Must support committed backends.

Any option violating a constraint should be disqualified regardless of how well it scores elsewhere.

### 5.3. Preferences

Preferences are desirable qualities that can be traded off:

- Using a programming language the team already knows.
- Preferring libraries with large communities.
- Keeping APIs close to existing frameworks.
- Minimizing dependency count.

Preferences help rank viable options after constraint checks pass.

## 6. Define Quality Attributes

Quality attributes describe the system properties the architecture must achieve.

| Group | Attributes |
|---|---|
| Performance | Latency, throughput, startup time, compile time |
| Scalability | Module count, user count, workspace size, concurrency |
| Reliability | Recovery, fault isolation, availability |
| Security | Least privilege, isolation, auditing, integrity |
| Usability | Learnability, readability, diagnostics |
| Maintainability | Modularity, testability, complexity |
| Portability | Backend, platform, and runtime support |
| Evolvability | Grammar evolution, versioning, migration |
| Operability | Monitoring, deployment, debugging |
| Cost | Development, infrastructure, and maintenance costs |

Do not make every attribute a primary criterion. Pick the handful of quality attributes decisive for the use case and treat the rest as guardrails.

## 7. Turn Goals Into Measurable Criteria

Criteria should have concrete evaluation targets rather than vague words like "fast", "easy", or "flexible".

Examples:

| Goal | Measurable criterion or evidence |
|---|---|
| Responsive editor | Completion p95 under 150 ms |
| Large workspace builds | Compile time across a representative corpus |
| Memory-efficient runtime | Peak heap under standard workload |
| Multi-backend support | Count of shared semantics backed by conformance tests |
| Easy to learn | Task completion time in user trials |
| Maintainable | Module coupling count, complexity, and testability |
| Safe | Threat coverage and security test outcomes |

Thresholds must come from real requirements. Avoid inventing arbitrary numbers solely to appear quantitative.

### 7.1. Scenario-based requirements

Describing concrete scenarios is particularly effective:

~~~text
When an analyst edits a query in a workspace with 500 files,
the language server should return completion suggestions
within the agreed latency target under normal load.
~~~

Scenarios tie architecture directly to real user and operational experiences.

### 7.2. Guardrails

Guardrails are limits that must never be crossed:

- Memory must not exceed device capacity.
- Queries must not run unbounded.
- No cross-tenant access is allowed.
- Builds must not rely on uncontrolled network access.
- Public APIs must not break outside version policy.

Guardrails act as pass/fail gates rather than weighted scores.

## 8. Generate Viable Options

Once the problem is clear, formulate at least two viable alternatives. Never invent a straw-man option just to make a favorite look better.

Example parser options:

| Option | Description |
|---|---|
| A: Handwritten parser | Recursive descent and Pratt parser |
| B: Parser generator | Declarative grammar and generated parser |
| C: Incremental parser framework | Parser supporting incremental editor updates |

For each option, document:

- High-level architecture.
- Required dependencies or technologies.
- Strengths.
- Costs and risks.
- Tooling impact.
- Extensibility.
- Validation plan.

### 8.1. Status quo option

Always consider doing nothing or deferring the decision when evidence is insufficient. Retaining the status quo is a legitimate option, not an automatic failure.

### 8.2. Hybrid options

Approaches can be combined—for instance, using a parser generator for outer structure and a handwritten parser for specialized expressions. However, hybrids carry integration costs and dual error-recovery models.

### 8.3. Eliminate unfeasible options

Disqualify early any option that violates constraints, lacks maintainers, or demands unavailable capabilities. Record the reason so it does not resurface later without new facts.

## 9. Weighted Evaluation Matrix

A decision matrix compares options across criteria and weights.

Example for selecting an execution model:

| Criterion | Weight | Interpreter | Bytecode VM | JIT |
|---|---:|---:|---:|---:|
| Startup time | 20% | 5 | 4 | 2 |
| Steady-state speed | 25% | 2 | 4 | 5 |
| Implementation effort | 20% | 5 | 3 | 1 |
| Debuggability | 15% | 5 | 4 | 2 |
| Memory footprint | 10% | 4 | 4 | 2 |
| Portability | 10% | 5 | 5 | 3 |

Scores above are illustrative. Compute totals as:

\[
Score(option) = \sum_i weight_i \times rating_{i,option}
\]

### 9.1. Choosing a rating scale

A 1–5 scale can mean:

- 1: poor fit.
- 2: significant limitations.
- 3: acceptable fit.
- 4: good fit.
- 5: very strong fit.

Each rating needs rationale or evidence. When measurements are absent, mark ratings explicitly as estimates.

### 9.2. Avoid false precision

A score of `4.2` is not meaningfully more accurate than `4`. Do not let tiny score differences dictate decisions mechanically when input data is uncertain.

### 9.3. Sensitivity analysis

Vary weights to test whether the winner changes. If an option wins only when one criterion receives an extreme weight, verify that criterion is genuinely dominant.

### 9.4. Hard constraints

Never use high weighted scores to compensate for violating a security or compatibility constraint. Filter out options failing hard constraints before scoring.

## 10. Trade-Off Analysis and Lifecycle Costs

Design cost extends far beyond initial implementation effort.

Cost categories include:

- Implementation cost.
- Learning cost.
- Build and runtime infrastructure.
- Testing and CI.
- Observability and support.
- Upgrades and migrations.
- Dependency maintenance.
- Training and documentation.
- Operational incident costs.

For instance, a handwritten parser is quick to start for a small grammar, yet demands significant ongoing work for error recovery, incremental parsing, and syntax highlighting. A parser generator carries upfront setup overhead while easing maintenance on large grammars.

### 10.1. Total Cost of Ownership

TCO covers the entire lifecycle:

~~~text
TCO =
  initial development
  + maintenance
  + operations
  + upgrades
  + support
  + migration
~~~

An open-source library being free to license does not mean zero cost of ownership. Without active maintainers or clean upgrade paths, future costs can escalate.

### 10.2. Opportunity cost

Time invested in building a complex optimizer is time not spent on the language server, documentation, or security. Evaluate how choices impact the roadmap and competing objectives.

## 11. Risks and Uncertainty

An option may offer compelling upside while resting on unverified assumptions.

Record:

- Technical assumptions.
- Workload assumptions.
- Dependency or vendor risks.
- Lock-in exposure.
- Team maintainability capacity.
- Failure impact.
- Switching cost.

### 11.1. Risk matrix

Evaluate likelihood against impact:

| Likelihood | Impact | Suggested response |
|---|---|---|
| Low | Low | Monitor |
| Low | High | Prepare contingency |
| High | Low | Lower cost or automate |
| High | High | Prioritize mitigation or drop option |

Record underlying assumptions. Risk ratings are not statistical probabilities unless backed by empirical data.

### 11.2. Reversibility

Easily reversible choices can be tried quickly. Hard-to-reverse choices such as public language syntax, serialized formats, or plugin APIs warrant deeper review.

Categorize choices as:

- Reversible: changing internal implementations.
- Costly to reverse: swapping parser architecture or IR.
- Hard to reverse: publishing public semantics or widely adopted artifact formats.

## 12. Prototypes and Technical Spikes

When evidence is missing, build a small prototype to test assumptions.

Examples:

- Parse a real corpus with two competing parsers.
- Execute a representative query with an interpreter and bytecode.
- Benchmark incremental type checking.
- Test an adapter against a real database.
- Simulate migrating from a legacy schema.

A prototype needs a clear question:

~~~text
Question:
  Can incremental parsing keep editor latency under the target
  for a large document?

Measure:
  p50/p95 edit-to-diagnostics latency

Success condition:
  Meets target without excessive memory growth
~~~

### 12.1. A spike is not production code

Prototypes skip production concerns to test ideas rapidly. Never promote spike code to production without reviewing security, error handling, observability, and maintainability.

### 12.2. Fair benchmarks

Compare options under identical hardware, inputs, versions, and warm-up conditions. Record configurations so results are reproducible.

## 13. Decision Records and Architecture Decision Records

An Architecture Decision Record (ADR) captures an architectural decision and its context.

An ADR typically contains:

- Title and ID.
- Status.
- Context.
- Decision drivers.
- Options considered.
- Decision.
- Consequences.
- Risks.
- Evidence.
- Review triggers.

Example:

~~~markdown
# ADR-012: Use bytecode VM for workflow execution

## Status
Accepted

## Context
Workflow definitions are executed repeatedly and need predictable startup.

## Decision
Compile workflow AST to versioned bytecode and execute it in a VM.

## Consequences
- Runtime dispatch becomes more uniform.
- A bytecode verifier and format version are required.
- Debugging needs source maps.

## Review trigger
Revisit if startup or throughput targets are not met.
~~~

An ADR does not document every implementation detail; it focuses on decisions and long-term consequences.

### 13.1. Status

Common statuses include:

- Proposed.
- Accepted.
- Rejected.
- Superseded.
- Deprecated.

When an ADR is replaced, link the new ADR to the old one to preserve history.

### 13.2. Never delete old decisions

An older ADR may no longer be active yet explains why the system is structured as it is today. Mark it `Superseded` instead of deleting it.

## 14. Lifecycle Impact Analysis Across the DSL

Assess every decision across the full lifecycle:

~~~mermaid
flowchart TD
    A["Authoring"] --> B["Parsing and validation"]
    B --> C["Compilation or planning"]
    C --> D["Packaging"]
    D --> E["Deployment"]
    E --> F["Execution"]
    F --> G["Monitoring and evolution"]
~~~

For instance, choosing dynamic typing may:

- Reduce annotations during authoring.
- Increase runtime type checks.
- Delay diagnostics.
- Limit optimizer effectiveness.
- Increase runtime execution failures.
- Make output types harder to document.

Never evaluate a decision solely at the layer where it is implemented. Trace impacts on authors, compiler, runtime, and operators.

## 15. Decision Framework for Grammar and Syntax

When selecting syntax, evaluate:

- Readability.
- Learnability.
- Ambiguity.
- Parser complexity.
- Error recovery.
- Extensibility.
- Formatting.
- Backward compatibility.

Example comparing block delimiters:

~~~text
if condition {
    action()
}
~~~

versus:

~~~text
IF condition THEN
    action()
END
~~~

One style may resemble mainstream programming languages; the other may read naturally in configuration or business contexts. Test with target users and nested structures rather than a single trivial snippet.

### 15.1. Ambiguity

If a grammar allows multiple parses for the same source, the parser needs precedence or disambiguation rules. Ambiguity can cause the compiler and IDE to interpret code differently.

### 15.2. Error recovery

Easy-to-parse syntax is not automatically easy to recover from when broken. Check whether the editor can keep analyzing incomplete files.

## 16. Decision Framework for Type Systems

Choices include:

- Static typing vs. dynamic typing.
- Explicit annotations vs. type inference.
- Nominal vs. structural typing.
- Nullable types vs. option types.
- Implicit coercion vs. explicit conversion.
- Generics vs. specialized APIs.

Evaluate:

- When are errors caught?
- Can users understand diagnostics?
- How much do compile times and memory increase?
- Are runtime checks still needed?
- Do APIs integrate cleanly?
- How is schema evolution affected?

For example, static typing fits DSLs requiring pre-deployment validation; dynamic typing can suit small scripting or schemaless data. A hybrid model can use type inference locally while requiring explicit annotations at boundaries.

## 17. Decision Framework for Execution Models

Choosing among an interpreter, bytecode VM, JIT, AOT, or transpilation requires evaluating:

- Startup time.
- Steady-state throughput.
- Compile time.
- Artifact size.
- Memory usage.
- Debuggability.
- Platform portability.
- Runtime sandboxing.
- Operational complexity.

Do not pick a JIT solely for fast hot-loop microbenchmarks when real workloads run for a few seconds and exit. Nor keep an interpreter solely because the prototype was easy if production demands high throughput.

## 18. Decision Framework for Backend Abstraction

A DSL may:

- Target one specific backend.
- Offer a portable core with dialect extensions.
- Use an adapter interface.
- Emit target-specific code.
- Push entire queries down to the backend.
- Run part of the logic in an intermediate engine.

Evaluate:

- Are semantics identical?
- Which capabilities are missing?
- What is the data transfer cost?
- How do transactions and consistency behave?
- How do observability and explain plans work?
- What is the vendor lock-in?
- How is conformance tested?

An overly broad abstraction hides backend optimization opportunities. An overly narrow abstraction locks source code to one target. Balance portability against performance.

## 19. Decision Framework for Security and Isolation

Key decisions:

- In-process vs. process isolation.
- Capability allowlist vs. unrestricted host access.
- Static authorization vs. runtime authorization.
- Tenant isolation at application vs. database layer.
- Secret injection via environment vs. secret manager.
- Sandboxed plugins vs. trusted extensions.

Security requirements must be hard constraints whenever sensitive data or untrusted code is involved. Never trade isolation guarantees for raw performance scores.

Threat modeling and risk assessment should feed directly into the decision matrix, backed by test evidence proving enforcement.

## 20. Decision Framework for Versioning and Evolution

Key questions:

- Must multiple language versions coexist simultaneously?
- Must artifact formats remain stable across releases?
- Are migration tools required?
- Does the public API follow SemVer?
- Which compatibility ranges do plugins require?
- Must in-flight workflow instances migrate?

Versioning decisions heavily drive support costs. Consider the lifespan of persisted artifacts and data, not just compiler release cycles.

## 21. Decision Framework for Performance

Before optimizing:

1. Define representative workloads.
2. Select key metrics.
3. Measure the baseline.
4. Identify bottlenecks.
5. Formulate options.
6. Assess impacts on correctness, memory, and complexity.
7. Prototype and benchmark.
8. Verify against regressions.

Example comparing caching:

| Criterion | Without cache | With cache |
|---|---|---|
| Repeated latency | Higher | Lower on cache hits |
| Memory | Lower | Higher |
| Freshness | Reflects current source | Requires invalidation |
| Complexity | Lower | Higher |
| Multi-tenant safety | Lower leakage risk | Keys must include security scope |

If cache hit rates are low or invalidation is error-prone, caching may not pay off.

## 22. Reversible vs. Irreversible Decisions

Prioritize scrutiny by reversibility:

- Reversible decisions: test quickly and measure.
- Costly-to-reverse decisions: build prototypes and write ADRs.
- Hard-to-reverse decisions: review thoroughly, check compatibility, and align stakeholders.

Examples:

| Decision | Reversibility |
|---|---|
| Changing internal visitor implementation | Easy |
| Moving the AST to a new IR | Moderate |
| Changing public artifact formats | Hard |
| Changing operator semantics in a released language version | Very hard |

Do not paralyze hard-to-reverse decisions—back them with stronger evidence and migration plans.

## 23. When to Prototype vs. When to Decide Immediately

Prototypes add value when:

- Technical risks remain unverified.
- Benchmarks could flip the conclusion.
- Backend capabilities are unconfirmed.
- Integration APIs are unstable.
- The team lacks hands-on experience with the technology.

Decide directly when:

- Constraints already eliminate all other options.
- The change is small and reversible.
- Evidence from comparable workloads is strong.
- Experimentation costs exceed the value of new information.

Always timebox prototypes and define success criteria. Otherwise, a spike turns into a parallel project without yielding a decision.

## 24. Post-Implementation Decision Tracking

A decision does not end when code merges. Monitor whether assumptions hold in production.

Signals to watch:

- Performance metrics.
- Error rates.
- Support tickets.
- Developer feedback.
- Incidents.
- Costs.
- Dependency lifecycles.
- Upgrade friction.

Review triggers might include:

- p95 latency exceeding thresholds.
- Growing backend count.
- Team or workload shifts.
- Dependency end-of-life.
- Security advisories.
- New language features invalidating prior assumptions.

When a trigger fires, reopen the ADR or record a superseding decision.

## 25. Common Decision-Making Mistakes

### Picking technology before understanding the problem

Teams chase hype. Write down context and decision drivers first.

### Conflating constraints and preferences

A preference gets treated as mandatory and knocks out strong options. Classify inputs strictly.

### Evaluating only one option

No real comparison happens. Formulate viable alternatives, including keeping the status quo.

### Scoring without evidence

A decision matrix looks objective while resting on guesses. Record confidence levels and data sources.

### Too many criteria

When everything is equally critical, nothing has priority. Select primary drivers and guardrails.

### Ignoring lifecycle costs

Focusing only on initial coding effort hides maintenance, migration, operations, and support inside TCO.

### Optimizing for unrepresentative benchmarks

An option wins a microbenchmark yet loses on real workloads. Use realistic workloads and macrobenchmarks.

### Not recording decisions

Future maintainers cannot tell why choices were made. Write concise ADRs linked to evidence.

### Omitting review triggers

Outdated decisions linger after contexts shift. Record explicit conditions to revisit them.

## 26. Decision Process for a DSL Change

A structured workflow:

1. **Describe the problem.** State users, context, and desired outcomes.
2. **Identify constraints.** Platform, security, compatibility, cost, and deadlines.
3. **Select decision drivers.** Pick the few critical quality attributes.
4. **Set measurable criteria.** Define thresholds or required evidence.
5. **Generate options.** Include status quo and hybrid approaches.
6. **Eliminate unfeasible options.** Document constraint violations.
7. **Analyze trade-offs.** Use comparison tables and risk analysis.
8. **Verify assumptions.** Run timeboxed prototypes, benchmarks, or spikes.
9. **Select an option.** State rationale and accepted trade-offs.
10. **Write an ADR.** Record context, decision, consequences, and owner.
11. **Implement and measure.** Monitor metrics, tests, and user feedback.
12. **Revisit.** Reopen when review triggers occur.

## 27. End-to-End Example: Selecting a Parser for a DSL

Suppose a team needs a parser for a DSL with:

- Grammar featuring nested expressions.
- IDE diagnostics on incomplete source.
- Multi-file projects.
- A team of three compiler engineers.
- Multi-year support for legacy language versions.

### 27.1. Constraints

- Must support error recovery.
- Must preserve accurate source ranges.
- Must not depend on runtimes unsupported on target platforms.

### 27.2. Decision drivers

- Developer feedback latency.
- Grammar maintainability.
- Error recovery quality.
- Incremental updates.
- Team expertise.

### 27.3. Options

| Option | Strengths | Weaknesses |
|---|---|---|
| Handwritten recursive descent | High control, easy to customize | Effort grows as grammar expands |
| Parser generator | Clear grammar, consistent generated parser | Error recovery depends on tool |
| Incremental parser framework | Great for editors and large files | Learning curve and query integration |

### 27.4. Prototype

Using a 100-file representative corpus, measure:

- Cold/warm parse latency.
- Edit-to-diagnostics latency.
- Memory footprint.
- Recovery quality when delimiters are missing.
- Effort to add a new grammar feature.

### 27.5. Decision

If the prototype shows the incremental parser framework meets latency and recovery targets, the team may adopt it for the editor parser while keeping a generated batch parser for compilation—provided both share one grammar specification and semantic model.

### 27.6. Consequences

- Must maintain two integration paths.
- Requires conformance tests ensuring both parsers build identical semantic models.
- Must track framework versions.
- Lowers editor latency on large files.

The ADR records the rationale and review triggers, such as major grammar or framework version changes.

## 28. ADR Template

A concise template:

~~~markdown
# ADR-NNN: Decision title

## Status
Proposed | Accepted | Rejected | Superseded

## Context
What problem and constraints led to this decision?

## Decision drivers
Which quality attributes and constraints matter most?

## Options considered
What alternatives were evaluated?

## Decision
What option was selected and why?

## Consequences
What benefits, costs and risks follow?

## Evidence
Benchmarks, prototypes, tests or references.

## Review triggers
What future conditions should reopen this decision?
~~~

An ADR should be brief enough to read during review while holding enough context for future engineers to understand the choice.

## 29. Conclusion

A decision framework guides teams in making DSL design choices grounded in context, quality goals, constraints, evidence, and risks. Effective processes begin with the real problem, separate hard constraints from preferences, formulate viable alternatives, evaluate trade-offs, and test assumptions via prototypes or benchmarks when needed.

Decision matrices and risk analyses structure comparisons without replacing engineering judgment. Major choices belong in ADRs alongside consequences, owners, and review triggers. After rollout, production metrics and user feedback validate whether assumptions still hold.

An effective decision framework does not hunt for a single universally perfect DSL architecture. It helps pick the design best aligned with specific users, workloads, resources, and lifecycles while preserving the rationale so teams can adapt cleanly when conditions change.
