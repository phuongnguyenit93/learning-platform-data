# Decision Review

## 1. What is a decision review?

A decision review is the activity of revisiting design, architectural, and language choices that were previously made to determine whether they still fit current goals, constraints, and context. In a DSL (Domain-Specific Language) project, decisions may relate to the grammar, type system, compiler, runtime, execution model, backends, plugin API, security policy, versioning, or release process.

A decision can be sound when a project is small and become unsuitable as user count, workloads, backends, or security requirements grow. For example, a simple interpreter may work well in the early stage; when workloads grow and high throughput is needed, the team needs to revisit the execution model. That does not mean the initial decision was wrong. It means the context has changed and warrants re-evaluation.

A decision review is not just about finding faults. It confirms which decisions still deliver value, uncovers unintended consequences, records new risks, and determines what should be kept, adjusted, or replaced.

## 2. Why is decision review needed?

DSLs have long lifecycles and often expand across multiple phases. An early decision can impact source compatibility, artifact formats, developer tooling, runtime behavior, and operational costs.

Periodic reviews help:

1. Check whether original assumptions still hold.
2. Compare actual results against design goals.
3. Detect performance, security, or usability regressions.
4. Identify accumulating technical debt and maintenance costs.
5. Assess the impact of changes in workloads and users.
6. Identify which decisions need migration or deprecation.
7. Keep architecture and documentation consistent.
8. Avoid maintaining abstractions or dependencies that no longer provide value.
9. Ensure legacy decisions remain compatible with support policies.
10. Provide a transparent basis for investing in or changing the roadmap.

Do not review only when an incident occurs. Waiting until a decision causes a severe problem can make the cost of change very high.

## 3. Distinguishing decision review from code review

Code reviews typically focus on a specific change: logic, style, tests, and bugs in a patch. A decision review examines the rationale and consequences of a choice at a broader scope.

| Activity | Focus |
|---|---|
| Code review | Quality of code changes |
| Design review | Structure and how a problem is solved |
| Architecture review | Boundaries, components, and quality attributes |
| Decision review | Selected decision, assumptions, evidence, and consequences |
| Security review | Threats, policies, and security controls |
| Operational review | Runtime behavior and operability |

A decision can be implemented cleanly according to code review and yet no longer fit current needs. Conversely, an architectural decision can remain sound even if a specific implementation needs refactoring.

## 4. Subjects to review

In a DSL ecosystem, decisions worth reviewing may include:

### 4.1. Language design

- Syntax and grammar.
- Keywords, operators, and precedence.
- Static/dynamic typing.
- Type inference and coercion.
- Scope, visibility, and module system.
- Error semantics.
- Versioning and deprecation.

### 4.2. Compiler and runtime

- Parser generator or hand-written parser.
- AST, IR, and serialized formats.
- Interpreter, bytecode, JIT, or AOT.
- Optimization pipeline.
- Memory model and concurrency.
- Source mapping and debugger.

### 4.3. Integration and backends

- Query engine and database adapters.
- Workflow engine and connectors.
- Plugin API and language server.
- Build tool and package manager.
- Deployment model.
- Schema registry and migration.

### 4.4. Security and operations

- Authentication and authorization.
- Sandbox and capability model.
- Secret management.
- Auditing and observability.
- Timeouts, retries, and resource budgets.
- Artifact integrity and provenance.

Not every decision needs reviewing at the same cadence. Prioritize decisions with high impact, low reversibility, high risk, or signs of missing their goals.

## 5. Information sources for review

Decision reviews should rely on multiple forms of evidence:

- Architecture Decision Records (ADRs).
- Current requirements and use cases.
- Source code and configuration.
- Benchmarks and performance metrics.
- Test results and conformance suites.
- Incidents, defects, and support tickets.
- Security assessments and threat models.
- Cost and capacity reports.
- Developer/user feedback.
- Dependency lifecycles and release notes.
- Migration history.

ADRs explain why a choice was made. Metrics and incidents show actual outcomes. User feedback shows the experience. No single source alone is enough to evaluate the whole decision.

### 5.1. Checking data sources

When using metrics, verify:

- Which workload was measured?
- Over what time range?
- Did traffic or data change?
- Did hardware or runtime change?
- Did sampling or instrumentation change?

If the measurement environment has changed, do not compare directly without adjusting or explaining.

## 6. Defining triggers for review

A decision can be revisited when:

- Workload increases or changes shape.
- New backends or platforms are added.
- The number of users or modules grows.
- Performance targets are no longer met.
- Security requirements change.
- A dependency nears end-of-support.
- An incident occurs related to the decision.
- Operational costs exceed projections.
- The team's skills or size changes.
- A new language version requires compatibility.
- Migrations become too difficult or frequent.

Reviews can be distinguished as:

### 6.1. Scheduled review

Periodic reviews, such as quarterly or per major release. Suitable for foundational decisions, dependencies, and support policies.

### 6.2. Event-driven review

Reviews triggered by events such as incidents, workload shifts, security advisories, or new features.

### 6.3. Release review

Before releasing a major version, revisit decisions affecting public contracts, artifact formats, migration, and compatibility.

### 6.4. Review on owner change

When a decision's owner leaves the team or hands off responsibilities, ensure rationale and operational knowledge are preserved.

## 7. Checking initial assumptions

Every decision typically rests on assumptions. For example:

- A hand-written parser will stay easy enough to maintain.
- Query workloads are predominantly read-heavy.
- Users only need a single backend.
- The runtime can run in a single process.
- Artifacts do not need to be stored long-term.
- Plugins are only developed by internal teams.

Reviews should ask:

1. Which assumptions still hold?
2. Which assumptions have changed?
3. Which assumptions were never verified?
4. What consequences arise when an assumption is false?
5. What data proves it?

Do not keep a decision merely because it was once approved. Nor should you change it merely because a newer technology looks appealing.

### 7.1. Assumption register

You can maintain a list:

| Assumption | Verification method | Owner | Status |
|---|---|---|---|
| 90% of queries are read-only | Query telemetry | Data team | Confirmed |
| One runtime suffices for all tenants | Capacity test | Platform | Needs review |
| Artifact format rarely changes | Release history | Compiler team | Confirmed |

An assumption register helps spot decisions built on unverified assumptions.

## 8. Evaluating outcomes against goals

When a decision was made, the team should have defined goals or success criteria. Reviews compare current results against those criteria.

Example:

~~~text
Decision:
  Use incremental parsing in the language server.

Original target:
  p95 edit-to-diagnostics latency < 200 ms
  for documents up to 20,000 lines.

Observed:
  p95 = 130 ms for common documents
  p95 = 480 ms for deeply nested documents.
~~~

The results show the decision works for common workloads, while one category of cases misses the target. The team can optimize parser recovery or limit nesting rather than replacing the entire architecture.

### 8.1. Leading and lagging indicators

- Leading indicators: early signals such as allocation rate, queue depth, or dependency growth.
- Lagging indicators: realized outcomes such as incidents, downtime, support cost, or migration failures.

Combining both helps detect issues before they affect users.

### 8.2. Do not shift goals to justify results

If the original target is no longer appropriate, record the reason and approve the change. Do not quietly adjust thresholds after failing to meet them.

## 9. Reviewing performance decisions

Performance decisions should be revisited using real workloads and metrics:

- Interpreter or bytecode?
- Is JIT or AOT needed?
- Is the cache hit rate high enough?
- Does incremental compilation reduce build time?
- Does parallelism increase throughput or only contention?
- Does query pushdown reduce I/O?
- Does materialization save overall cost?

Metrics:

- Latency p50/p95/p99.
- Throughput.
- CPU and memory.
- GC pauses.
- Build time.
- Startup time.
- I/O and network volume.
- Cost per successful operation.

### 9.1. Check secondary costs

Caching can lower latency while increasing memory and invalidation complexity. JIT can boost throughput while slowing cold starts. Parallelism can boost throughput while saturating the database.

Reviews must examine the full trade-off, not just the initially optimized metric.

### 9.2. Check workload drift

Workloads can shift as users write longer queries, larger modules, or workflows with more branches. Old benchmarks may no longer be representative.

## 10. Reviewing language design decisions

A decision on syntax or semantics should be evaluated by:

- Do users understand and use it correctly?
- Are there frequent ambiguities or workarounds?
- Do error diagnostics help fix mistakes?
- Do new features interact confusingly with old features?
- Does it affect backward compatibility?
- Does tooling keep up with the grammar?

For example, implicit coercion can make source concise yet produce unpredictable errors. If support tickets show users routinely misunderstand conversions, the team may consider warnings, a stricter mode, or explicit conversions in a new language version.

### 10.1. Feature usage

Telemetry or surveys can show which features are used. However, low usage does not automatically prove a feature is useless; it may be important yet rare or hard to discover.

### 10.2. Language complexity

New features can increase the number of interacting rules. Reviews should consider learning costs, parser, type checker, documentation, and testing.

### 10.3. Semantic ambiguity

If users repeatedly ask the same questions about `null`, evaluation order, or overloading, documentation or semantics may not be clear enough.

## 11. Reviewing compiler and runtime architecture

Questions:

- Do the AST/IR still accurately reflect the language?
- Do compiler passes create bottlenecks?
- Does the runtime have too many abstractions?
- Is source mapping sufficient for debugging?
- Is cache invalidation accurate?
- Can the parser or backend be swapped without modifying the whole system?
- Does the runtime have resource leaks or unintended state retention?

Reviews should distinguish:

- Issues caused by architectural decisions.
- Issues caused by poor implementation.
- Issues caused by changes in workload or environment.

Not every performance regression requires an architectural change. An inefficient implementation can often be fixed within the same architecture.

## 12. Reviewing backend and abstraction decisions

If the DSL supports multiple backends, examine:

- How many queries/operations use the portable core?
- Are backend-specific extensions growing rapidly?
- Do semantics differ across backends?
- Do adapters share the same contract?
- Are there features that cannot be expressed through the current abstraction?
- Is data transfer overhead too high?

If only one backend remains in use, multi-backend abstractions can introduce unnecessary cost. Conversely, adding a third backend may expose limitations in the current abstraction.

### 12.1. Capability drift

Backends can add capabilities or drop APIs. Compatibility matrices and planners must be updated. Do not retain outdated capability declarations if implementations no longer support them.

### 12.2. Lock-in

Review the degree of reliance on proprietary dialects or APIs. Lock-in can be a sound choice if it delivers substantial value, but it should be documented rather than treated as full portability.

## 13. Reviewing security decisions

Security decisions must be revisited when the threat model, data, or environment changes.

Questions:

- Have trust boundaries changed?
- Do new plugins or dependencies have broader permissions?
- Is authorization enforced on every access path?
- Does tenant isolation still hold across joins, caches, and exports?
- Are secrets logged or stored in workflow state?
- Are sandbox limits sufficient?
- Is artifact verification enabled in production?
- Do policy caches reflect revocations?

### 13.1. Security drift

A policy that once fit can become overly broad as new user types or sources are added. Review roles, capabilities, and service identities against least privilege.

### 13.2. Incident-driven review

After an incident, examine which decisions allowed it to happen or let its impact spread. The goal is to improve systems and controls, not just assign individual blame.

## 14. Reviewing versioning and migration decisions

Versioning decisions have multi-year impacts:

- Is the language version pinned in source?
- How many legacy versions does the compiler support?
- Is the artifact format backward-compatible?
- Does the plugin API have a support window?
- Can schema migrations run in multiple phases?
- Which definition do existing workflow instances continue on?

Review:

- Number of currently supported versions.
- Test matrix cost.
- Migration frequency.
- Automated migration success rate.
- Number of cases requiring manual intervention.
- Risk of old artifacts failing to load.

If the support window is too wide, maintenance costs rise. If too short, users lack time to upgrade. Decisions must balance operational needs against support capacity.

## 15. Reviewing developer experience

A DSL can be technically sound yet difficult to use:

- Slow completion.
- Unclear diagnostics.
- Hard-to-find documentation.
- Formatter causing large diffs.
- Error messages without locations.
- Debugger not mapping back to source.
- Complex project setup.

Reviews should combine:

- Task completion time.
- User feedback.
- Support tickets.
- Privacy-compliant editor telemetry.
- Onboarding feedback.
- Common error rates.

If users frequently rely on workarounds, that may signal inadequate abstractions or tooling.

## 16. Reviewing technical debt

Technical debt is the future cost incurred by current technical choices or shortcuts.

In a DSL, debt may include:

- Parser rules that are hard to extend.
- AST carrying redundant metadata.
- Unremoved legacy syntax.
- Adapters depending on internal APIs.
- Unversioned test corpora.
- Documentation out of sync with semantics.
- Manual cache invalidation.
- Non-reproducible build scripts.
- Runtime global state.

### 16.1. Debt register

Record:

- Description of the debt.
- Decision or cause that created it.
- Current impact.
- Cost if left unaddressed.
- Owner.
- Review trigger or timing.

### 16.2. Not all debt must be paid immediately

A shortcut can be reasonable if it validates a use case without incurring large costs yet. Reviews help distinguish acceptable debt from debt that slows development or raises risk.

## 17. Evaluating options: keep, adjust, or replace

After gathering evidence, there are typically three paths:

### 17.1. Keep

Choose when:

- Goals are still met.
- Risks are controlled.
- Maintenance cost is acceptable.
- No alternative provides enough additional value.

### 17.2. Adjust

Choose when the core idea remains sound, but the implementation or configuration needs changes.

Examples:

- Keep the bytecode VM, but improve instruction dispatch.
- Keep the adapter abstraction, but add capability extensions.
- Keep caching, but change the invalidation strategy.
- Keep language syntax, but improve diagnostics.

### 17.3. Replace

Choose when:

- Foundational assumptions no longer hold.
- Risks or costs outweigh benefits.
- New requirements cannot be reasonably met.
- A technology reaches end-of-support or carries security risks.
- A new option offers sufficient benefit even after factoring in migration costs.

Replacement usually requires a migration plan, compatibility window, and rollback strategy.

## 18. Decision review workshop

A review session can follow this sequence:

1. State decision ID and scope.
2. Re-read initial context and rationale.
3. Confirm current goals and constraints.
4. Review metrics, incidents, and feedback.
5. Check assumptions.
6. List unintended consequences.
7. Assess risks and technical debt.
8. Examine keep/adjust/replace options.
9. Record the decision and action items.
10. Set the next review trigger.

### 18.1. Participants

Depending on scope, invite:

- Decision owner.
- Component maintainers.
- Developers using the DSL.
- Domain experts.
- Operators.
- Security/platform representatives.
- Product or architecture owner.

You do not need everyone for every decision. Include enough people who understand context, usage, and impact.

### 18.2. Avoiding opinion-only debates

- Use concrete data and examples.
- Distinguish facts from assumptions.
- Record confidence levels.
- State conditions that would change the conclusion.
- Timebox discussions.
- Lock in owners and actions.

## 19. Updating ADRs after review

If a decision is kept, add a review note:

~~~markdown
## Review — 2026-11

Status: Confirmed

Evidence:
- p95 latency remains within target.
- No compatibility incidents in supported matrix.

Decision:
- Keep current execution model.

Next review trigger:
- Revisit when workflow throughput grows beyond current capacity.
~~~

If the decision changes, create a new ADR and mark the old ADR as `Superseded`. Do not rewrite history as if the new choice had always existed.

## 20. Tracking action items

A decision review should generate actions with owners and completion criteria:

| Action | Owner | Evidence of completion |
|---|---|---|
| Add benchmarks for large queries | Query team | CI benchmark report |
| Update compatibility matrix | Compiler owner | Published matrix |
| Test migration on legacy corpus | Migration owner | Migration test result |
| Reduce plugin permissions | Security owner | Permission test |

Action items without owners or completion criteria are easily forgotten.

## 21. Measuring decision-making process quality

Do not judge the decision process solely by the number of ADRs. You can track:

- Percentage of decisions with rationale and evidence.
- Number of assumptions verified.
- Number of decisions revisited when triggers occur.
- Time from problem detection to decision.
- Number of incidents linked to false assumptions.
- Actual migration cost vs. estimates.
- Number of action items completed on time.

The goal is higher quality and traceability, not heavy paperwork.

## 22. Common mistakes in decision reviews

### Reviewing only after incidents

Quietly accumulating issues go undetected. Use both scheduled and event-driven reviews.

### Not reading original rationale

Teams evaluate decisions in today's context while forgetting the constraints at selection time. Re-read original context and assumptions.

### Using unrepresentative data

Small benchmarks or feedback from one group do not reflect overall workloads. Select evidence matching the scope.

### Confusing implementation bugs with flawed architecture

A bug can often be fixed without changing the architecture. Perform root-cause analysis before deciding.

### Keeping decisions due to sunk cost

Past expenditure is not a sufficient reason to continue if future benefits no longer hold. Compare future costs of alternatives.

### Changing decisions based on trends

Newer technology is not automatically better. Evaluate migration, team expertise, and TCO.

### Not recording review outcomes

Future teams will not know the decision was reviewed or why it was kept. Update the ADR or review note.

### No action owner

Issues are discussed without being resolved. Assign clear owners and completion evidence.

## 23. Decision review process for a DSL project

An applicable process:

1. **Inventory decisions.** Gather ADRs, design notes, and key contracts.
2. **Classify impact level.** Public semantics, runtime, security, performance, operations.
3. **Identify triggers.** Scheduled, incident, release, or workload changes.
4. **Collect evidence.** Metrics, tests, user feedback, costs, and dependency status.
5. **Read rationale.** Confirm initial assumptions and constraints.
6. **Evaluate results.** Compare targets against current behavior.
7. **Analyze residual risk.** Record remaining risks and technical debt.
8. **Choose direction.** Keep, adjust, or replace.
9. **Update ADRs.** Record decision, evidence, and review triggers.
10. **Create action items.** Owner, deadline, and completion criteria.
11. **Track outcomes.** Confirm changes produce the intended effect.
12. **Schedule next review.** Based on risk level and rate of change.

## 24. End-to-end example: reviewing a query backend decision

Suppose a DSL initially supported only a SQL backend. The old ADR states:

~~~text
Decision:
  Use SQL-specific query translation.

Rationale:
  Only one relational database is required.
  Direct SQL translation minimizes implementation effort.
~~~

Two years later, the system needs a document database and an in-memory executor for testing.

### 24.1. Evidence

- Number of backends grew from one to three.
- Query logic is duplicated across each adapter.
- Null and ordering semantics differ across backends.
- Integration tests depend on a real database and are slow.
- Some features cannot run on the in-memory test adapter.

### 24.2. Review

The assumption "only one relational backend" no longer holds. SQL translation remains valuable, but it is no longer suitable as the central model.

### 24.3. Options

| Option | Pros | Trade-offs |
|---|---|---|
| Keep SQL-specific model | No major migration needed | New backends must keep emulating SQL |
| Add parallel adapters | Minimal core changes | Query logic gets duplicated |
| Create logical query IR | Core independent of backend | Migration and planner cost |

### 24.4. Decision

Gradually move to a logical query IR, keep the current SQL adapter, and add document/in-memory adapters by capability. Do not migrate everything in a single release.

### 24.5. Actions

- Define portable semantics for `null`, ordering, and projection.
- Create a conformance suite.
- Migrate a representative set of queries.
- Compare results and performance.
- Keep the SQL fallback path during migration.
- Mark the old ADR as `Superseded` once migration meets criteria.

The example shows that a review does not invalidate the past choice; it identifies which assumptions changed and sets an adaptation roadmap.

## 25. Decision review note template

~~~markdown
# Decision Review: [Decision ID and title]

## Original decision
What was selected and when?

## Original context
Which problem, assumptions and constraints led to it?

## Current context
What has changed in users, workload, platform or requirements?

## Evidence
Metrics, incidents, tests, cost and feedback.

## Assessment
Which goals are met? Which assumptions no longer hold?

## Risks and debt
Current limitations and residual risks.

## Outcome
Keep | Adjust | Replace

## Actions
Owner, target date and completion evidence.

## Next review trigger
What event or metric should reopen the decision?
~~~

## 26. Conclusion

Decision reviews help a DSL project confirm that architectural and language choices remain fit as users, workloads, backends, security requirements, and operational environments evolve. The activity combines initial rationale with current evidence—such as metrics, tests, incidents, feedback, and costs—to decide whether to keep, adjust, or replace.

A sound process does not hunt for someone to blame for past decisions. It tests assumptions, identifies consequences and residual risks, records outcomes in ADRs, and assigns actions with owners and evidence. Hard-to-reverse decisions or those impacting public contracts merit deeper review; small, reversible decisions can be assessed more quickly.

When reviews run both periodically and on triggers, teams avoid maintaining architecture out of habit or sunk cost. The DSL can continue evolving while preserving design rationale, compatibility, and long-term operability.
