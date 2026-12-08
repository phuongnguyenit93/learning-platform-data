# Writing ADRs, weighing alternatives, and defining revisit triggers

*Chapter: Architecture Selection and Evolution*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aiming at **Learning to organize software with layered architecture**. During design, teams frequently have to choose among multiple workable options: organizing the application into layers within one process, splitting modules by domain, deploying as multiple services, choosing persistence mechanisms, or deciding dependency directions. If only the final structure is recorded without the reasoning behind it, future maintainers struggle to tell which requirements drove the decision, which alternatives were considered, and what conditions might invalidate the choice.

An **Architecture Decision Record (ADR)** is a concise record of a significant architectural decision. An ADR captures context, driving factors, considered options, the chosen decision, and expected consequences. A good ADR does not try to prove a choice is right forever. It helps readers understand why the choice made sense in the context of that time and know when it should be re-evaluated.

## 1. What problem does an ADR solve?

Architectural decisions typically have impact beyond a single class or feature. For example:

- Choosing layered architecture for a Spring Boot application.
- Deciding to keep the application as a modular monolith or split parts into independent services.
- Choosing JPA or JDBC for a set of queries.
- Governing which business modules are allowed to depend on which modules.
- Choosing how to manage transactions and publish events after commit.
- Deciding whether a public API uses URL versioning or content negotiation.

If decisions live only in a meeting or a chat thread, knowledge is easily lost when team members change. If documentation only describes the current structure, it fails to explain rejected options and the cost paid for the chosen option.

ADRs record that rationale. They are especially valuable when:

- A decision affects multiple modules, teams, or integrated systems.
- Reversing the decision carries substantial cost.
- Multiple options exist with distinct trade-offs.
- An important assumption or constraint may change over time.
- Newcomers need to understand why the codebase is organized as it is.

Not every code change needs an ADR. Renaming a variable or fixing a local bug rarely constitutes an architectural decision. Write an ADR when a decision introduces a constraint, convention, or long-term consequence that others need to understand and potentially revisit.

## 2. An ADR records a decision, not just an outcome

An ADR should help readers answer six questions:

1. **Context:** What problem needs solving? What state is the system currently in?
2. **Decision drivers:** Which requirements, constraints, and criteria matter most?
3. **Options:** Which viable alternatives were considered?
4. **Decision:** Which option did the team choose, and what is its scope?
5. **Consequences:** What are the benefits, costs, risks, and follow-up work?
6. **Revisit triggers:** What evidence or events indicate the decision may no longer fit?

An ADR stating only "We use layered architecture because it is easy to maintain" is not enough. It must clarify what problem the system is solving, why layering fits better than the considered alternatives, and what becomes the cost of that choice.

An ADR is also not a detailed implementation guide. It does not need to describe every package or every method. Those details belong in design docs, module diagrams, or code. An ADR focuses on the rationale and constraints of the decision.

## 3. Common structure of an ADR

There is no single mandatory ADR template for every organization. A concise structure can include:

| Field | Content |
|---|---|
| ID and title | Unique identifier and the decision being described |
| Status | Proposed, Accepted, Rejected, Deprecated, or Superseded per team convention |
| Date and owners | When recorded and the person/team making the decision |
| Context | Problem, system scope, and reason a decision is needed |
| Decision drivers | Key criteria, requirements, and constraints |
| Considered options | Alternatives, pros/cons, and reasons for rejection |
| Decision | Selected option and scope of application |
| Consequences | Benefits, costs, risks, limitations, and mitigations |
| Revisit triggers | Triggers, signals, or timing for re-evaluation |
| References | Related documents, prototypes, metrics, or ADRs |

Status is a team convention. Other values can be used as long as meanings are clear. Commonly:

- **Proposed:** under discussion, not yet accepted.
- **Accepted:** accepted and currently in effect.
- **Rejected:** evaluated but not chosen.
- **Deprecated:** no longer recommended for new decisions.
- **Superseded:** replaced by another decision.

An accepted ADR should not be silently rewritten when context changes. Keep the old record to preserve history and create a new ADR linking to the previous one when superseding it. This preserves the rationale behind the earlier decision and shows how the architecture evolved.

## 4. Define context and criteria before comparing

Before listing options, describe the problem with facts. Context should be concrete enough for readers to know which part of the system the decision applies to, who uses it, and what current constraints exist.

For example, instead of writing:

> The application needs a scalable architecture.

Be more specific:

- The application is an internal order management system, currently developed by one team.
- Most capabilities are released together as a single Spring Boot application.
- Ordering, payment, and reporting areas have some distinct rules yet share the same deployment process.
- The team needs to separate responsibilities for easier testing and change.
- Currently there is no clear requirement for independent deployment per business area.

Decision drivers can include:

- **Correctness:** does it protect required invariants and transaction boundaries?
- **Modifiability:** does a business change ripple across multiple modules?
- **Testability:** can rules be tested independently?
- **Performance:** are network calls, queries, memory, and latency acceptable?
- **Operations:** can the team deploy, monitor, and recover the system?
- **Team structure:** who owns which modules, and who is on-call?
- **Cost:** what are development time, infrastructure, and long-term complexity costs?
- **Reversibility:** if the choice proves unsuitable, at what cost can it be changed?

Not all criteria carry equal weight. A system handling sensitive data may prioritize security and auditing. A service with highly variable traffic may prioritize scalability. An ADR should highlight the drivers that matter in that specific context rather than using a generic list to create an illusion of completeness.

## 5. Weigh alternatives fairly

A credible decision requires comparing genuinely viable alternatives. Do not describe the chosen option using only advantages and rejected options using extreme disadvantages.

For each option, describe:

- How it solves the problem.
- Preconditions required for the option to work.
- Key benefits.
- Costs and risks.
- Which current requirements it meets or fails to meet.
- Reversal cost if changes are needed later.

A comparison table can help:

| Criterion | Option A | Option B | Option C |
|---|---|---|---|
| Meets current requirements | Fit level and evidence | Fit level and evidence | Fit level and evidence |
| Initial complexity | Work required | Work required | Work required |
| Operations | Components to manage | Components to manage | Components to manage |
| Modifiability | Which changes are localized | Which changes are localized | Which changes are localized |
| Risks | Risks and mitigations | Risks and mitigations | Risks and mitigations |

If using numerical scores, explain the scale, weights, and evidence. Numbers do not replace reasoning; a 4.5/5 table without clear criteria can create false precision. For many decisions, qualitative descriptions with explicit trade-offs are sufficient.

You do not need to list every passing idea ever mentioned. Record options that were serious candidates and common alternatives readers might wonder why you did not choose.

## 6. Example: choosing a modular monolith with layered architecture

Suppose a team is building an order management system in Java/Spring. The system includes ordering, payment, and reporting capabilities. The team wants clear boundaries between presentation, application orchestration, business logic, and data access. Currently, one team releases the application together; there is no requirement for each business area to deploy independently.

Three options are considered:

| Option | Pros | Costs or limitations |
|---|---|---|
| A. Modular monolith, layered inside each module | Simple internal calls, manageable database transactions, centralized deployment and debugging | Requires clear module and dependency rules; one process may have to scale together |
| B. Microservices by business domain | Independent deployment and scaling; clear operational boundaries once ownership matures | Adds network communication, distributed data management, tracing, versioning, and operating multiple services |
| C. Monolith with minimal boundaries, features calling repositories directly | Fast start, minimal structure | Rules and data access easily tangle; hard to isolate changes as the system grows |

The team selects Option A: a modular monolith where each module organizes responsibilities appropriately and uses explicit contracts. For instance, the order module has controllers, application use cases, a domain model, and persistence adapters. The payment module can provide a contract that the order module calls; modules are prevented from arbitrarily accessing each other's internal tables.

This decision does not claim modular monoliths are always superior to microservices. It fits the current team count, release model, and requirements. If a domain later needs independent deployment or separate scaling and fault isolation requirements, the team can consider extracting it under a new decision.

## 7. Complete ADR example

Below is an illustrative ADR. System names, drivers, and revisit triggers should be replaced with facts from the actual project.

~~~markdown
# ADR-004: Organize the order system as a layered modular monolith

- **Status:** Accepted
- **Date:** 2026-11-25
- **Decision owners:** Order System Development Team

## Context

The order system is built with Java and Spring Boot.
A single team is responsible for developing and releasing the application.
Ordering, payment, and reporting features require clear responsibility
boundaries, yet there is currently no requirement for independent
deployment per domain.

## Decision drivers

- Protect business rules and order states.
- Test use cases and adapters independently.
- Keep deployment and operations aligned with current capacity.
- Limit cross-dependencies between modules.
- Allow controlled changes to persistence technology.

## Considered options

1. Modular monolith with layered architecture inside modules.
   - Pros: simple internal calls, local transactions,
     centralized deployment and observability.
   - Costs: requires enforcing module dependencies and ownership.

2. Microservices by business domain.
   - Pros: independent deployment, scaling, and ownership.
   - Costs: requires handling network calls, distributed data,
     versioning, tracing, and operating multiple services.

3. Monolith without clear module boundaries.
   - Pros: minimal upfront structure.
   - Costs: prone to cross-dependencies and hard to localize changes.

## Decision

Choose a modular monolith. Each module organizes presentation,
application, domain, and data access responsibilities as needed.
Modules communicate through deliberately published contracts.
Modules must not directly access internal tables of other modules.

## Consequences

- The team can deploy the application as a single operational unit.
- Local transactions and integration testing are simpler than
  workflows spanning multiple services.
- Module dependencies must be checked during reviews.
- A single module cannot scale independently of the shared process.
- When service extraction becomes necessary, network contracts,
  data ownership, and distributed error handling must be designed.

## Revisit triggers

Revisit this decision when:
- A domain requires an independent release cadence from the shared release.
- Scaling demand of one domain diverges significantly and is measured.
- A dedicated team assumes independent ownership and operational capability.
- Cross-module dependencies impede changes despite applied controls.
- Fault isolation or security requirements demand separate deployment boundaries.

## References

- Current module diagram.
- Deployment and operational requirements document.
~~~

This example shows an ADR can be brief yet useful when context, options, consequences, and revisit triggers are specific enough. Do not copy the date, ADR number, or decision from an example into a project without verifying actual project facts.

## 8. Write honest consequences, including downsides

The consequences section is often written superficially because teams only want to list benefits of the chosen option. Yet architectural decisions always involve trade-offs. Documenting downsides helps maintainers understand limits and avoid repeating old debates without context.

Consequences can be categorized into:

- **Positive:** reduced coupling, improved testability, local transactions preserved, or simplified operations.
- **Negative:** additional mappers, more modules, dependency rules to follow, or inability to scale individual modules independently.
- **Risks:** teams might bypass boundaries, a shared query might create data coupling, or an external service might become a bottleneck.
- **Follow-up work:** writing contract tests, adding monitoring, documenting APIs, or setting up dependency checks.
- **Reversal cost:** migrating data, splitting deployments, changing contracts, or updating callers.

Consequences should distinguish between what will definitely happen and what might happen. For instance, "a modular monolith cannot scale individual modules independently by process" is a consequence of the chosen deployment model; "we will definitely have to split into microservices later" is an unsupported prediction.

When mitigations exist, state who will perform them or where they are tracked. A stated risk with no way to observe or address it helps little with future decisions.

## 9. Define conditions to revisit the decision

An ADR should not end with "will revisit when needed." That phrase fails to say when it is needed or who will recognize the signal. Define **revisit triggers**: events, trends, or evidence concrete enough to reopen the decision.

Triggers can be categorized:

| Trigger type | Example |
|---|---|
| Product demand | A domain needs an independent release cycle |
| Scale and load | A module has distinctly different load, measured via CPU, latency, or throughput |
| Operations | Incidents in one feature regularly impact the entire application |
| Organization | A dedicated team has independent ownership and on-call capacity |
| Dependencies | Changing one module routinely forces edits across multiple other modules despite clear contracts |
| Cost | Operational or maintenance costs of the current choice exceed its benefits |
| External requirements | New security, data residency, or integration rules require different boundaries |

Triggers should tie to observable signals. For example, rather than "when performance is poor," write "when production metrics show the reporting module consumes most resources and scaling the shared app incurs significant cost, the team will evaluate separating read workloads." Do not invent arbitrary numeric thresholds without a baseline; you can state that the team will establish thresholds from operational metrics.

Periodic review dates can also be set for high-risk decisions or those resting on volatile assumptions. A review date is a reminder to evaluate, not an automatic expiration date. An ADR may still hold after review; if so, record the outcome and next review date per team convention.

## 10. Re-evaluate with evidence, not trends

When a trigger occurs, do not assume the architecture must change. Verify the root cause and re-compare alternatives in the new context.

For example, a slow endpoint does not automatically prove you need microservices. The cause may be N+1 queries, missing indexes, fetching excessive data, long-running transactions, or an unsuitable algorithm. Optimizing queries or separating read workloads can resolve the issue at lower cost.

Similarly, forming a new team does not automatically mean a module needs a separate service deployment. Check whether the team has real ownership, sufficiently stable contracts, independently manageable data, and operational capacity.

A review process can include:

1. Confirm the trigger has occurred with supporting data.
2. Check whether initial assumptions still hold or have changed.
3. Identify the real bottleneck or issue in the current architecture.
4. Update criteria and viable options.
5. Compare migration cost against expected benefits.
6. Choose to keep as-is, adjust locally, or supersede the decision.
7. Write a new ADR if the decision changes; link it to the previous ADR.
8. Plan the transition and verify after rollout.

Not every trigger leads to change. Recording "reviewed, kept as-is because evidence is insufficient" is also valuable.

## 11. Managing the ADR lifecycle

ADRs have value when the team can find, read, and link them to related code or documentation. Useful practices include:

- Store ADRs in the repository or a documentation space with version history and clear access.
- Use searchable IDs and titles, such as `0004-modular-monolith.md`.
- Focus each ADR on one closely related decision; avoid bundling multiple independent decisions into one long document.
- Keep content short enough to review yet detailed enough to explain trade-offs.
- Link ADRs to relevant pull requests, issues, diagrams, or deployment docs.
- When a decision is replaced, update the old ADR's status to Superseded per convention and link to the new ADR.
- Do not delete old ADRs just because the option is no longer used; decision history explains how the system evolved.

An ADR can be proposed in a pull request, discussed in an architecture review, and accepted by the person or group with decision authority. The organization should agree on who approves system-wide decisions and which decisions a module team can make on its own.

ADRs do not replace code reviews, threat modeling, performance testing, or operational documentation. They supplement them by explaining why the team picked a direction and what conditions will trigger revisiting it.

## 12. Common mistakes when writing ADRs

| Mistake | Why it causes trouble | How to improve |
|---|---|---|
| Recording only the chosen option | Readers cannot tell whether alternatives were weighed | Document viable options and reasons for rejection |
| Vague context | Impossible to judge if the decision still fits | Record specific facts, scope, and constraints |
| Listing only pros | Hides long-term costs and risks | Record negative consequences and mitigations too |
| Criteria unrelated to goals | Comparison looks thorough yet does not aid choice | Prioritize drivers that truly govern the decision |
| Unsubstantiated scores | Creates a false sense of precision | State weights and evidence, or use qualitative comparison |
| Vague triggers | Nobody knows when to revisit | Use observable events or metrics |
| Editing old ADRs as if nothing changed | Loses history and evolutionary rationale | Write a new ADR and mark the old one superseded |
| Recording every minor change | Creates too many docs to maintain | Record only decisions with significant architectural impact |

An overly long ADR can also become hard to read. Move implementation details into appropriate design documents and keep the ADR focused on the decision. Conversely, an ADR with just a few slogans is not enough for readers to understand trade-offs.

## 13. Checklist before accepting an ADR

Before marking an ADR as Accepted, verify:

- [ ] The problem and decision scope are clearly described.
- [ ] Context is grounded in facts, with assumptions stated clearly.
- [ ] Decision drivers reflect real system needs.
- [ ] Viable options are described fairly.
- [ ] Reasons for selecting and rejecting options are verifiable.
- [ ] Positive consequences, negative consequences, and risks are recorded.
- [ ] Mitigations or follow-up work are included where needed.
- [ ] Revisit triggers are concrete enough to observe.
- [ ] Decision owners or approving group are identified.
- [ ] The ADR links to supporting evidence and related documents.
- [ ] There is a convention to mark old ADRs when superseded.

This checklist is not bureaucracy for extra paperwork. It ensures important decisions can be understood, executed, and re-evaluated by people who were not in the initial discussion.

## 14. Principles for keeping architectural decisions evolvable

ADRs record the reasoning behind decisions; they do not freeze the architecture. A useful record describes the context at the time of choice, key drivers, options seriously considered, the selected decision, consequences, and conditions to revisit.

When selecting layered architecture, a team can start with a simple single deployment while clearly documenting logical boundaries and trade-offs. As scale, load, team structure, or operational demands change, revisit triggers provide signals to re-evaluate with evidence. You can keep the earlier decision, adjust the organization, or create a new superseding ADR.

A good decision process does not require predicting every future need accurately. It helps the team understand why they are where they are, recognize which assumptions are shifting, and choose the next evolutionary step with costs and risks clearly visible.
