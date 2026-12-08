# Quality Checklist

## 1. Purpose of a DSL quality checklist

A DSL (*Domain-Specific Language*) can start from a few simple declarations and grow into a language with a grammar, type system, compiler, runtime, plugins, APIs, documentation, and a tooling ecosystem. As scale increases, quality no longer depends solely on whether the parser can read the source.

A **quality checklist** is a set of questions and criteria that helps a team evaluate a DSL across its design, implementation, usage, and operational lifecycle. The checklist creates a shared view of what needs to be defined, verified, and backed by evidence.

This checklist is used to:
- Guide the design of a new DSL.
- Review grammar or semantic changes.
- Evaluate the compiler and runtime.
- Check the experience of DSL authors.
- Review security, reliability, and performance.
- Confirm interoperability with other systems.
- Evaluate documentation and developer tooling.
- Prepare for release and production operations.
- Track risks and technical debt.

This document guides how to organize a quality checklist. Applying the checklist to a specific project requires evidence from that project's source code, tests, runtime, and processes.

## 2. How to use the checklist

A checklist is valuable when each item is tied to a scope, an accountable person, and evidence.

### 2.1. Item statuses

The following statuses can be used:

| Status | Meaning |
|---|---|
| Not assessed | Not yet reviewed |
| Pass | Evidence shows requirement is met |
| Fail | Evidence shows requirement is not met |
| Blocked | Cannot be assessed due to a dependency or access |
| Not applicable | Does not apply, with justification |
| Planned | Has a plan and an owner |
| Accepted risk | Risk accepted by an authorized party |

Do not use `Not applicable` simply to skip a hard item. Record the reason and applicable scope.

### 2.2. Evidence

Evidence can include:
- Architecture decision records.
- Language specifications.
- Grammar source and parser tests.
- Compiler diagnostics.
- Unit/integration/property tests.
- Benchmark and load test reports.
- Threat models and security reviews.
- API/schema compatibility reports.
- Documentation examples.
- Release notes.
- Operational dashboards and runbooks.

A checkbox marked `Pass` should have a corresponding link, file, test result, or verifier.

### 2.3. Owner and timing

Each item should have:
- An accountable owner.
- A reviewer if needed.
- A milestone or release.
- An evidence location.
- Risk/impact if incomplete.
- A re-evaluation date if it can change over time.

### 2.4. Critical gates and improvements

Not every item carries the same weight.

A **release blocker** is typically:
- The parser or runtime can execute wrong semantics.
- There is an authorization bypass path.
- There is potential for data loss or corruption.
- Untrusted input can exhaust resources without limits.
- A breaking change lacks a migration or proper notice.
- A release artifact is not reproducible or lacks provenance.

An **improvement** can be:
- Optimizing autocomplete.
- Adding syntax diagrams.
- Improving search.
- Reducing compile latency in a non-critical workload.
- Adding more examples for rarely used constructs.

Classification must be based on the project's risk profile and release policy.

## 3. Product goals and DSL scope

Before technical evaluation, confirm the language solves the right problem.

- [ ] The primary goal of the DSL is described through concrete use cases.
- [ ] Target users are identified: domain experts, developers, operators, or multiple groups.
- [ ] Core tasks the DSL must support are listed.
- [ ] What the DSL is not intended to solve is explicitly stated.
- [ ] Benefits compared to configuration files, APIs, or general-purpose languages are explained.
- [ ] Domain concepts have unified definitions.
- [ ] Scope of the first version is bounded and prioritized.
- [ ] Non-goals are not turned into default unplanned features.
- [ ] Success criteria are measurable.
- [ ] End-to-end examples represent realistic workloads.
- [ ] Feedback has been collected from target users.
- [ ] There is an owner responsible for product direction and language governance.

### 3.1. Review questions

- Can users accomplish primary tasks with fewer steps and less configuration?
- Does the DSL vocabulary stay close to the domain without hiding important concepts?
- Can users understand the source without knowing internal implementation details?
- Are common use cases prioritized over rare edge cases?
- Is there a clear rationale for each major abstraction?

## 4. Language design and consistency

The language needs a consistent conceptual model so users do not have to learn many exceptions.

- [ ] Each construct has a clear purpose.
- [ ] Keyword, declaration, and type names are consistent.
- [ ] Syntax distinguishes declarations, expressions, and statements.
- [ ] Scope and visibility rules are defined.
- [ ] Mutability and side effects are defined.
- [ ] Default values have clear semantics.
- [ ] Null, absent, optional, and default are distinguished.
- [ ] Evaluation order is defined.
- [ ] Error propagation is defined.
- [ ] Similar constructs have similar behavior or explanations for differences.
- [ ] There are not two different syntaxes expressing the same behavior without good reason.
- [ ] Syntactic sugar has a clear mapping to the core model.
- [ ] Reserved words and contextual keywords are managed.
- [ ] Naming conventions are documented.
- [ ] Explicit overrides have clear rules.
- [ ] Convention-derived values can be explained in tooling.
- [ ] Major language decisions have rationale and an owner.

### 4.1. Cognitive load

- [ ] Beginners can read a sample program without understanding all language internals.
- [ ] Frequently used constructs have concise, memorable syntax.
- [ ] Dangerous or rare constructs are not hidden behind obscure shorthand.
- [ ] Abstractions do not require users to memorize too many implicit rules.
- [ ] Examples demonstrate both how to read and how to write.
- [ ] Error messages use terminology close to the source language.

## 5. Grammar and lexical rules

The parser must accurately recognize the published language.

- [ ] Grammar source is managed in version control.
- [ ] The root production defines the structure of the whole program.
- [ ] Lexer rules and parser rules are distinguished.
- [ ] Terminals and nonterminals are clearly defined.
- [ ] Identifier start/continue rules are published.
- [ ] Case sensitivity is defined.
- [ ] Reserved and contextual keywords are listed.
- [ ] String literal and escape rules are documented.
- [ ] Numeric literal formats are documented.
- [ ] Boolean/null/special literals are defined.
- [ ] Comment syntax and nesting behavior are defined.
- [ ] Whitespace and newline semantics are defined.
- [ ] Unicode support and normalization policy are defined.
- [ ] Encoding and BOM behavior are defined.
- [ ] The operator list is complete.
- [ ] Precedence and associativity have an official table.
- [ ] Parentheses and grouping behavior are clear.
- [ ] Ambiguous grammar rules are resolved or have precedence rules.
- [ ] The parser requires end-of-input at the proper entry point.
- [ ] Grammar changes have a changelog and compatibility impact.

### 5.1. Parser behavior

- [ ] Syntax errors have accurate source ranges.
- [ ] Lexer errors and parser errors can be distinguished.
- [ ] Parser recovery does not produce a model that gets executed by mistake.
- [ ] Error recovery is bounded and does not hang the parser.
- [ ] Diagnostics are not excessively duplicated.
- [ ] The parser handles empty and malformed inputs.
- [ ] The parser enforces nesting and input size limits.
- [ ] Parser behavior is deterministic across runs on the same version.
- [ ] Parser tests cover valid, invalid, and boundary cases.

## 6. Semantics and type system

Source that parses does not mean the program is valid or behaves correctly.

- [ ] Name resolution and namespace rules are defined.
- [ ] Duplicate declaration behavior is clear.
- [ ] Scope lookup order is clear.
- [ ] The type model is defined.
- [ ] Type inference rules are documented if present.
- [ ] Assignment compatibility is defined.
- [ ] Numeric conversion and overflow behavior are clear.
- [ ] Generic constraints are checked.
- [ ] Nullability and optionality have defined semantics.
- [ ] Function parameter and return rules are defined.
- [ ] Operator semantics match precedence.
- [ ] Short-circuit behavior is documented if supported.
- [ ] Pattern matching has exhaustiveness rules where applicable.
- [ ] Domain constraints are distinguished from syntax constraints.
- [ ] Static semantics are checked before runtime whenever possible.
- [ ] Dynamic semantics have a clear execution order.
- [ ] Side effects are classified.
- [ ] Determinism requirements are defined.
- [ ] Undefined or implementation-defined behavior is minimized and published.

### 6.1. Semantic tests

- [ ] Tests exist for type compatibility.
- [ ] Tests exist for invalid references.
- [ ] Tests exist for overload resolution.
- [ ] Tests exist for precedence and associativity.
- [ ] Tests exist for null/absent/default.
- [ ] Tests exist for scope shadowing.
- [ ] Tests exist for evaluation order.
- [ ] Tests exist for side effects and error propagation.
- [ ] Regression tests exist for previously encountered semantic bugs.

## 7. Compiler and build pipeline

The compiler needs to produce deterministic results, helpful diagnostics, and reproducible artifacts.

- [ ] Parse, resolve, type-check, optimize, and generate phases are defined.
- [ ] Intermediate representation has a clear schema and ownership.
- [ ] Each phase has appropriate diagnostics and error boundaries.
- [ ] The compiler does not perform unauthorized side effects during the compile phase.
- [ ] Generated artifacts have provenance.
- [ ] Source mapping is preserved through transformations.
- [ ] Build output is stable for the same inputs.
- [ ] Compiler version and language version are recorded.
- [ ] Dependency resolution has version pinning or a lock mechanism.
- [ ] Incremental compilation properly invalidates dependencies.
- [ ] Cache keys include all relevant inputs.
- [ ] Caches have size limits and eviction.
- [ ] Build failures do not leave half-written artifacts treated as valid.
- [ ] The compiler has timeouts and resource limits.
- [ ] Build logs do not contain secrets.
- [ ] The compiler supports cancellation if a build is aborted.
- [ ] Generated code can be traced back to DSL source.
- [ ] Compiler upgrades include migration notes when behavior changes.

### 7.1. Reproducibility

- [ ] Same source, dependencies, compiler, and options produce equivalent artifacts.
- [ ] Builds do not depend on current directory outside the designated project root.
- [ ] File enumeration order does not alter output.
- [ ] Timestamps/random IDs do not introduce unnecessary diffs.
- [ ] Locale and timezone inputs are fixed or declared.
- [ ] Environment-dependent inputs are recorded.
- [ ] Released artifacts can be reproduced.

## 8. Runtime and execution model

The runtime needs to execute semantics accurately and manage resources under all conditions.

- [ ] Execution lifecycle is defined.
- [ ] Runtime state transitions have a clear model.
- [ ] Evaluation order is preserved.
- [ ] Transaction boundaries are defined.
- [ ] Concurrency semantics are described.
- [ ] Cancellation is supported at necessary points.
- [ ] Deadlines are propagated to child operations.
- [ ] Errors are classified and propagated.
- [ ] Retry policies have maximum attempts and total budgets.
- [ ] Idempotency is defined for side-effecting operations.
- [ ] Background jobs preserve appropriate actor/authorization context.
- [ ] Resource cleanup occurs on success, failure, timeout, and cancellation.
- [ ] Runtime does not execute unbound or unauthorized operations.
- [ ] Runtime logs include execution ID and correlation context.
- [ ] Runtime exposes health/readiness signals.
- [ ] Execution history is tagged with language/runtime/profile version.
- [ ] Replay semantics are defined if replay is supported.

### 8.1. Runtime error handling

- [ ] Error codes are stable.
- [ ] Messages do not leak secrets or internal stack traces.
- [ ] Retryable and permanent errors are distinguishable.
- [ ] Partial results are clearly marked.
- [ ] Timeouts are distinct from cancellations if semantics require distinguishing them.
- [ ] Failures include source location or operation ID where possible.
- [ ] Errors carry a correlation ID for investigation.

## 9. Resource limits and scalability

A safe DSL requires bounds on inputs and execution cost.

- [ ] Source size has a hard limit.
- [ ] Token/AST node counts have limits.
- [ ] Nesting depth has a limit.
- [ ] Module/dependency graph size has a limit.
- [ ] Compilation time and memory have budgets.
- [ ] Runtime wall-clock and CPU time have budgets.
- [ ] Instruction/fuel counts have limits where applicable.
- [ ] Recursion and loop iterations are bounded.
- [ ] Collection, payload, and result sizes are bounded.
- [ ] Concurrency and fan-out are bounded.
- [ ] External calls have timeouts, count limits, and concurrency caps.
- [ ] Database queries and transactions have limits.
- [ ] Queues have bounded capacity.
- [ ] Backpressure is propagated.
- [ ] Admission control has a policy.
- [ ] Tenant quotas and fairness are defined.
- [ ] Budgets are propagated to child tasks.
- [ ] Cancellation releases workers and connections.
- [ ] Limit errors indicate the dimension and scope.
- [ ] Capacity planning includes headroom.

### 9.1. Performance evidence

- [ ] Benchmarks exist for representative workloads.
- [ ] Benchmarks exist for large inputs.
- [ ] Load tests and stress tests exist.
- [ ] Soak tests exist for memory/queue/cache growth.
- [ ] p50, p95, and p99 are tracked where appropriate.
- [ ] Compile and runtime costs are measured separately.
- [ ] Regression thresholds are defined.
- [ ] Performance claims state environment and test conditions.

## 10. Security and trust boundaries

Security must be designed from the parser to the runtime, connectors, and deployment.

- [ ] Threat model identifies assets, actors, and trust boundaries.
- [ ] Authentication and authorization are distinguished.
- [ ] Authorization is enforced at every entry point.
- [ ] Default deny is applied when policy does not permit.
- [ ] Missing/invalid context never grants permission.
- [ ] Tenant isolation is enforced at the data layer.
- [ ] Field/resource-level access is controlled if needed.
- [ ] DSL built-in operations have capability requirements.
- [ ] Plugin identity and permissions are verified.
- [ ] Sandbox restricts filesystem, network, process, and native access.
- [ ] Untrusted inputs are validated and bounded.
- [ ] Path traversal and symlink boundaries are handled.
- [ ] Policy expressions do not allow arbitrary code execution.
- [ ] Secrets are excluded from source, generated docs, or logs.
- [ ] Sensitive fields are redacted.
- [ ] Dependency and plugin supply chains are managed.
- [ ] Audit events have integrity and retention policies.
- [ ] Delegation and impersonation preserve the actor chain.
- [ ] Emergency access has expiry and auditing.
- [ ] Security-sensitive defaults require explicit review.

### 10.1. Security testing

- [ ] Negative authorization tests exist.
- [ ] Tenant boundary tests exist.
- [ ] Direct-handler/bypass tests exist.
- [ ] Malicious input tests exist.
- [ ] Parser resource-exhaustion tests exist.
- [ ] Plugin boundary tests exist.
- [ ] Secret leakage checks exist.
- [ ] Dependency vulnerability reviews exist.
- [ ] Security regression tests exist for known incidents.

## 11. Usability and developer experience

A good DSL helps users write, understand, and fix programs.

- [ ] Common syntax is easy to read.
- [ ] Naming conventions are consistent.
- [ ] Defaults are discoverable.
- [ ] Effective configuration can be inspected.
- [ ] Ambiguities are clearly reported.
- [ ] Error messages indicate location and how to fix.
- [ ] Autocomplete is context-aware.
- [ ] Hover displays types and metadata.
- [ ] Go to Definition works for resolved symbols.
- [ ] Find References and Rename preserve semantics.
- [ ] Formatter does not alter behavior.
- [ ] Linter distinguishes errors, warnings, and hints.
- [ ] Refactoring provides a preview when changing multiple generated symbols.
- [ ] Large project navigation has adequate performance.
- [ ] Keyboard accessibility is supported.
- [ ] Editor does not freeze on parse errors or large files.
- [ ] Users can disable or override conventions appropriately.

## 12. Documentation and learning materials

Documentation must stay synchronized with language/compiler versions and audiences.

- [ ] A getting-started tutorial exists.
- [ ] A language overview exists.
- [ ] A syntax/grammar reference exists.
- [ ] Semantics and type-system explanations exist.
- [ ] End-to-end examples exist.
- [ ] An error/diagnostic guide exists.
- [ ] An API/operation reference exists if the DSL exposes interfaces.
- [ ] Security guidance exists.
- [ ] Performance/resource-limit guidance exists.
- [ ] An interoperability guide exists.
- [ ] A migration guide exists.
- [ ] Versioned documentation exists.
- [ ] Examples are marked as executable or illustrative.
- [ ] Executable examples are verified with the matching compiler.
- [ ] Code blocks are copyable.
- [ ] Syntax diagrams have text alternatives.
- [ ] Cross-references and anchors are stable.
- [ ] Search indexes keywords, symbols, and error codes.
- [ ] A glossary standardizes terminology.
- [ ] No secrets or production data appear in examples.
- [ ] Documentation has an owner and release cadence.

## 13. Interoperability and integration

The DSL must exchange data and semantics accurately with other systems.

- [ ] Source of truth is defined.
- [ ] Canonical model boundaries are clear.
- [ ] Import/export formats are listed.
- [ ] Type mappings are specified.
- [ ] Nullability and presence semantics are preserved.
- [ ] Identity and reference mappings are stable.
- [ ] Unsupported constructs produce loss reports.
- [ ] Round-trip fidelity is documented.
- [ ] API contracts are versioned.
- [ ] Event schemas have compatibility policies.
- [ ] Protocol adapters have timeout/retry/cancellation.
- [ ] Authentication and authorization contexts are propagated properly.
- [ ] Correlation IDs and trace contexts are preserved.
- [ ] Adapters prevent vendor-specific types from leaking into the domain model.
- [ ] Contract ownership and deprecation processes are clear.
- [ ] Consumer/provider tests run in the pipeline.
- [ ] Compatibility matrix is tested.

## 14. Testing strategy

A DSL needs multiple test types because parser tests cannot prove runtime or integration correctness.

- [ ] Lexer tests.
- [ ] Parser tests.
- [ ] AST/model tests.
- [ ] Name resolution tests.
- [ ] Type-checking tests.
- [ ] Semantic evaluation tests.
- [ ] Runtime lifecycle tests.
- [ ] Error/diagnostic tests.
- [ ] Security/authorization tests.
- [ ] Resource-limit tests.
- [ ] Concurrency/cancellation tests.
- [ ] Adapter/contract tests.
- [ ] Code generation tests.
- [ ] Documentation example tests.
- [ ] Compatibility tests.
- [ ] Property-based tests.
- [ ] Fuzz tests for parsers/importers where appropriate.
- [ ] Regression corpus is maintained.
- [ ] Golden outputs are versioned and reviewed on updates.
- [ ] Tests run in CI according to release policy.

### 14.1. Test coverage by construct

For each public construct, you can track:
- Valid minimal example.
- Valid complex example.
- Invalid syntax example.
- Semantic failure example.
- Boundary case.
- Version-specific behavior.
- Runtime behavior if the construct has execution semantics.

Every internal parser rule does not need the exact same number of tests. Prioritize public behavior and real risks.

## 15. Observability and operability

The DSL runtime must provide enough information to operate and investigate.

- [ ] Logs have stable execution/request IDs.
- [ ] Metrics measure compile duration and runtime duration.
- [ ] Error rates are categorized.
- [ ] Resource usage is measured.
- [ ] Queue depth and queue age are tracked.
- [ ] Limit events carry scope and reason codes.
- [ ] Distributed traces are propagated.
- [ ] Logs/metrics do not contain secrets.
- [ ] Metric label cardinality is controlled.
- [ ] Dashboards reflect service objectives.
- [ ] Alerts have owners and actions.
- [ ] Runbooks describe common failures.
- [ ] Incident response procedures exist.
- [ ] Audit logs have retention and access controls.
- [ ] Runtime version and policy version are attached to execution records.

## 16. Configuration, conventions, and extensibility

Defaults and extension points need to be understandable and controlled.

- [ ] Conventions are documented.
- [ ] Precedence across platform/project/module/declaration/default is clear.
- [ ] Effective values can be inspected.
- [ ] Explicit overrides are validated.
- [ ] Ambiguous convention resolution produces diagnostics.
- [ ] Generated names are stable.
- [ ] Convention profiles are versioned.
- [ ] Plugin API has a compatibility contract.
- [ ] Extensions do not automatically grant broad permissions.
- [ ] Extension discovery has a trust boundary.
- [ ] Plugins have timeouts and resource limits.
- [ ] Plugin failures do not crash the shared runtime if avoidable.
- [ ] Extensions have lifecycle and deprecation policies.
- [ ] Public API surface has an owner.

## 17. Versioning, compatibility, and migration

The language, compiler, runtime, and external contracts can evolve independently.

- [ ] DSL language version is defined.
- [ ] Compiler version is recorded.
- [ ] Runtime version is recorded.
- [ ] Convention profile version is recorded.
- [ ] Schema/API/event versions are managed.
- [ ] Breaking changes are categorized.
- [ ] Deprecations have replacements and timelines.
- [ ] Migration guides include before/after examples.
- [ ] Compatibility matrix is maintained.
- [ ] Old source has deterministic behavior when compiled by a new version.
- [ ] Generated artifacts have provenance.
- [ ] Rollback strategy is defined.
- [ ] Migrations can be tested before application.
- [ ] Changelogs reflect syntax, semantics, and runtime changes.

## 18. Release readiness

Before releasing a DSL/compiler/runtime version, confirm artifacts and responsibilities.

- [ ] Release scope is locked.
- [ ] Language/compiler/runtime versions are compatible.
- [ ] Build artifacts have checksums or provenance.
- [ ] Dependencies are pinned and verified.
- [ ] Required tests have passed per release policy.
- [ ] Security blockers are resolved or risk acceptances are recorded.
- [ ] Breaking changes have migration notes.
- [ ] Documentation matches the release.
- [ ] Generated code/schemas have been verified.
- [ ] Compatibility matrix is updated.
- [ ] Rollback procedure is prepared.
- [ ] Release owner and approver are identified.
- [ ] Known limitations are published.
- [ ] Support window is defined.
- [ ] Release notes link to artifacts and migration guidance.

## 19. Production readiness

A DSL can build cleanly and still not be ready for production.

- [ ] Capacity and quotas are configured.
- [ ] Admission control and backpressure are enabled where needed.
- [ ] Runtime isolation matches the trust model.
- [ ] Secrets and credentials are managed securely.
- [ ] Tenant isolation is verified.
- [ ] Monitoring and alerts are active.
- [ ] Runbooks and escalation paths are ready.
- [ ] Backup/restore strategy is clear if persistent state exists.
- [ ] Data retention and deletion policies are clear.
- [ ] Disaster recovery objectives are defined.
- [ ] Dependency outage behavior is tested.
- [ ] Graceful shutdown and deployment strategy are defined.
- [ ] Rollbacks have been rehearsed where appropriate.
- [ ] On-call owner and service owner are identified.
- [ ] Usage/cost reporting is observable.

## 20. Risk register and quality decisions

A checklist should not hide incomplete items. Risks must be recorded and tracked.

A risk record can include:

~~~text
Risk ID: DSL-042
Area: Runtime resource limits
Description: A plugin operation may ignore cancellation.
Impact: Worker exhaustion during downstream outage.
Likelihood: Medium
Mitigation: Isolate plugin execution and enforce process deadline.
Owner: Runtime team
Due date: Release milestone
Status: Planned
Evidence: Link to design and cancellation tests
~~~

### 20.1. Risk assessment

You can evaluate:
- Impact: severity of effect on data, security, availability, or users.
- Likelihood: probability of occurrence.
- Detectability: ability to detect before impact.
- Exposure: scope of affected users or tenants.
- Mitigation: measures to reduce risk.

Do not mechanically add scores without an agreed-upon risk model.

### 20.2. Accepted risk

A risk is only considered accepted when it has:
- A concrete description.
- Impact and likelihood.
- An owner.
- Approval from an authorized person.
- An expiration date or review trigger.
- Mitigation or contingency where needed.

### 20.3. Decision log

Decisions such as grammar notation, type mapping, default security, execution model, and compatibility policy should be recorded so future reviewers understand the rationale.

## 21. Checklist record template

Each item can be tracked using this template:

| Field | Content |
|---|---|
| ID | Stable item identifier |
| Area | Quality category |
| Requirement | Question or criterion |
| Applicability | Applicable / not applicable |
| Status | Pass / Fail / Blocked / Planned |
| Evidence | Link to test, doc, or artifact |
| Owner | Accountable person |
| Risk | Impact if unmet |
| Target release | Target milestone |
| Reviewed at | Review timestamp |

A record does not need to contain the entire proof; it should point to concrete artifacts so reviewers can re-verify.

## 22. Interpreting results

Do not use a simple checkbox percentage as the sole conclusion about quality.

A project may pass 95% of minor items yet still have a critical flaw in authorization or data integrity. Conversely, a small internal DSL may not need certain enterprise items such as a public schema registry.

Report by:
- Critical blockers.
- High risks.
- Passed requirements.
- Planned improvements.
- Not-applicable items with justification.
- Evidence coverage.
- Owners and target dates.

### 22.1. Release gates

Release gates should be defined upfront:
- Which items must be `Pass`.
- Which items can be `Accepted risk`.
- Who has authority to accept risk.
- What evidence is acceptable.
- Which conditions force stopping a release.

### 22.2. Continuous quality

DSL quality changes over time. Re-run the checklist when:
- Adding constructs or changing grammar.
- Changing the type system or evaluation semantics.
- Adding runtime operations/plugins.
- Changing security policies.
- Changing external contracts.
- Upgrading the compiler/runtime.
- Changing deployment topology.
- New incidents or vulnerabilities arise.

## 23. Common mistakes when using checklists

1. **Marking Pass without evidence:** the status cannot be verified.
2. **Using one checklist for every DSL:** ignores domain and risk differences.
3. **Only checking the parser:** misses semantics, runtime, and security.
4. **Counting checkboxes instead of assessing risk:** a critical blocker gets masked by many small items.
5. **Leaving Not applicable without justification:** audit scope becomes vague.
6. **No owner:** findings do not turn into action.
7. **Checklist too long without grouping:** reviewers skip content.
8. **Not updating after incidents:** the same bugs recur.
9. **Not separating release gates from improvements:** releases get blocked on non-critical items or real risks get missed.
10. **Using the checklist only at the end of the project:** architectural issues have become expensive to fix.
11. **Not versioning the checklist:** unclear which checklist applies to which release.
12. **Not reviewing accepted risks:** temporary risks become permanent.

## 24. Process for applying the quality checklist

A practical process:

1. **Define assessment scope:** language design, compiler, runtime, tooling, or full platform.
2. **Tailor the checklist:** drop irrelevant items while recording the justification.
3. **Assign owners/reviewers:** every item has an accountable person.
4. **Collect evidence:** source, tests, reports, architecture records, and operational data.
5. **Assess status:** Pass, Fail, Blocked, Planned, or Not applicable.
6. **Classify risk:** impact, likelihood, exposure, and detectability.
7. **Identify release blockers:** based on policy and risk model.
8. **Record action items:** owner, due date, and mitigation.
9. **Review accepted risks:** with approver and expiration.
10. **Update decision log:** capture rationale for major choices.
11. **Track remediation:** update evidence when fixes complete.
12. **Re-assess after changes:** grammar, runtime, dependencies, security, or deployment.
13. **Summarize findings:** blockers, risks, passes, planned work, and evidence coverage.
14. **Archive checklist by release:** preserve traceability at release time.

## 25. Conclusion

A quality checklist helps teams evaluate a DSL across its entire lifecycle, from product goals and language design to grammar, semantics, compiler, runtime, security, performance, tooling, documentation, interoperability, and production operations. A checklist needs clear criteria, consistent statuses, owners, and verifiable evidence.

Do not treat the number of checked items as the sole metric. Risks to correctness, security, data integrity, and availability must be prioritized by impact; experience improvements can be scheduled across releases. When maintained alongside a risk register, decision log, test evidence, and release policy, a checklist becomes a continuous quality governance tool rather than a box-checking exercise at the end of a project.
