# DSL Ownership

A Domain-Specific Language (DSL) may start as a small set of syntax created by a development team to solve a specific need. When the DSL is used by multiple teams and has a compiler, runtime, plugins, documentation, libraries, and dependent products, that language becomes a technical asset requiring long-term governance. At that point, the critical question is not just who writes the parser or who fixes a rule, but **who is responsible for the language, who has the authority to decide how the language changes, and who ensures it continues to be maintained**.

**Language ownership** is the definition of the organization, teams, and individuals responsible for the direction, specification, quality, compatibility, security, and lifecycle of the DSL. Ownership does not necessarily mean a single individual controls every decision. It is a clear model of responsibility and decision rights that helps users know where to propose changes, helps development teams know who approves them, and helps the organization know who maintains the language when teams or platforms change.

A DSL without a clear owner easily evolves in inconsistent directions: the compiler adds syntax before documentation is updated, plugins define their own semantics, multiple teams use the same name with different meanings, or no one takes responsibility for addressing vulnerabilities and breaking changes. Ownership governance ensures the language has a stable direction, a transparent change process, and clear accountability from inception through end-of-life.

## 1. The concept of language ownership

### 1.1. What is language ownership?

Language ownership is the overall responsibility for a DSL as a shared product or platform. The scope typically includes:
- Vision and goals of the language.
- Business domain scope that the DSL addresses.
- Official grammar and semantics.
- Type system, built-in functions, and standard library.
- Reference compiler, interpreter, runtime, and toolchain.
- Extension APIs, plugins, and integrations.
- Documentation, examples, and migration guides.
- Versioning and compatibility rules.
- Security, support, and release lifecycle.
- Deprecation and end-of-life decisions.

### 1.2. Ownership vs. authorship

An author is someone who writes a piece of content or code. An owner is the person or group ultimately responsible for the state and decisions regarding the asset. A developer may write a feature, but the language owner must ensure the feature aligns with the direction, specification, and compatibility policy.

### 1.3. Ownership vs. maintenance

Maintenance typically focuses on fixing bugs and updating the implementation. Ownership also encompasses deciding what the DSL should become, which use cases it should support, which changes are accepted, and when a feature should be removed.

### 1.4. Ownership does not equal legal ownership

Within an organization, the language owner may hold technical responsibility, while intellectual property rights may belong to the company, customers, community, or authors under contracts and licenses. The two concepts must be distinguished and clearly documented.

### 1.5. Why identify an owner?

When there is no owner:
- No one resolves debates about semantics.
- Features are added without a shared set of principles.
- Breaking changes appear unexpectedly.
- Documentation and implementation can diverge.
- Vulnerabilities or faulty dependencies have no one to handle them.
- Knowledge concentrates in a single individual and is easily lost when that person leaves the team.
- Users do not know where to submit requests or report bugs.

### 1.6. Ownership is an ongoing responsibility

A language needs governance after release. The owner continues to monitor adoption, defects, performance, security advisories, user needs, and compatibility across subsequent versions.

## 2. Which assets fall under ownership scope?

### 2.1. Language specification

The official specification describes:
- Syntax and lexical grammar.
- Statement and expression structure.
- Type system and type inference.
- Evaluation order.
- Null and error semantics.
- Scope and name resolution.
- Module/import rules.
- Built-in functions and operators.
- Serialization or interchange rules, if applicable.

### 2.2. Implementation

Ownership may include the compiler, parser, lexer, interpreter, runtime, optimizer, code generator, debugger, and language server. If there are multiple implementations, it is necessary to distinguish which implementation is the reference or which implementations are officially supported.

### 2.3. Standard library

Domain types, built-in functions, operators, connectors, and utilities are considered part of the language or platform. The owner must manage their names, semantics, versions, and deprecation.

### 2.4. Extension ecosystem

Plugin APIs, extension points, package registries, SDKs, and plugin templates are also assets requiring governance. An extension API without an owner can change arbitrarily and break third-party plugins.

### 2.5. Tooling

Editors, formatters, linters, debuggers, language servers, test harnesses, and build plugins directly affect the user experience. It is necessary to define which tools are core, which are optional, and who maintains them.

### 2.6. Documentation

Grammar references, tutorials, migration guides, release notes, and security guidance need an owner. Outdated documentation can cause bugs just like a faulty implementation.

### 2.7. Artifacts and release infrastructure

Repositories, package registries, build pipelines, signing keys, release automation, documentation sites, and issue trackers need governance permissions and backup plans.

### 2.8. Intellectual property

Language names, logos, source code, grammar, documentation, test corpora, and generated artifacts may be subject to different intellectual property terms. Technical owners need to understand the relevant constraints and coordinate with the legal department.

## 3. Ownership organizational models

### 3.1. Centralized ownership

A central team controls the specification, compiler, and change decisions.

Advantages:
- Consistent semantics and roadmap.
- Easy to enforce shared policies.
- A single point of contact for support and releases.

Limitations:
- The central team can become a bottleneck.
- Domain teams have to wait for approval.
- The owner may lack deep understanding of each usage domain.

### 3.2. Federated ownership

A core team maintains the grammar, type system, and runtime contracts; domain teams manage their own extensions or profiles within published boundaries.

Advantages:
- Shared responsibility.
- Domain teams can respond quickly.
- The core still maintains shared semantics.

Limitations:
- Requires clear rules separating core and extensions.
- Risk of fragmentation if extensions turn into incompatible dialects.
- Requires coordination and conflict resolution mechanisms.

### 3.3. Community governance

In open projects, the community can propose and review changes via a public repository, RFCs, and a steering group. Merge rights, release rights, and trademarks must be defined separately.

### 3.4. Vendor-owned language

A vendor may own a commercial DSL. Customers use it under license and can propose features, though they do not necessarily have authority over the roadmap. Contracts must clarify usage rights, export capabilities, and support.

### 3.5. Internal platform language

An organization may own an internal DSL. Ownership typically sits within platform engineering or an architecture group, with domain teams participating in defining semantics.

### 3.6. Choosing a model by scale and goals

The model should fit:
- Number of consuming teams.
- Criticality of the DSL.
- Rate of business change.
- Openness of the project.
- Compliance requirements.
- Maintenance resources.
- Number of implementations and plugin ecosystem size.

You should not create a large committee if the DSL only serves a small team. Conversely, a single individual should not be the sole decision point for a platform with dozens of dependent teams.

## 4. Roles and responsibilities

### 4.1. Language Owner

The Language Owner holds overall responsibility:
- Maintain vision and scope.
- Approve the roadmap.
- Decide on changes affecting semantics or compatibility.
- Ensure personnel are assigned to implementation and documentation.
- Coordinate releases and deprecations.
- Report risks and lifecycle status.

### 4.2. Language Architect

The Language Architect guides architecture:
- Grammar and semantics.
- Type system.
- AST/IR.
- Evaluation model.
- Extension API.
- Backend and runtime architecture.
- Compatibility strategy.

### 4.3. Specification Maintainer

The Specification Maintainer maintains the specification text:
- Update the grammar.
- Describe semantics.
- Manage normative and informative text.
- Track issues and ambiguities.
- Ensure specification changes have versions and history.

### 4.4. Compiler/Runtime Maintainer

The implementation team:
- Maintain the lexer, parser, and compiler.
- Maintain the runtime and backends.
- Fix bugs and performance issues.
- Ensure the implementation conforms to the spec.
- Provide tests and release artifacts.

### 4.5. Domain Expert

The Domain Expert validates:
- Business terminology.
- Invariants.
- Decision semantics.
- Edge cases.
- Suitability of the DSL for the domain.

### 4.6. Documentation Owner

The Documentation Owner ensures tutorials, references, examples, and migration guides stay updated with each release.

### 4.7. Security Owner

The Security Owner coordinates threat modeling, security reviews, vulnerability response, dependency policies, and release advisories.

### 4.8. Release Manager

The Release Manager manages versions, release schedules, artifacts, signing, changelogs, promotion, and rollback plans.

### 4.9. Consumer Team

Teams using the DSL are responsible for:
- Providing feedback and use cases.
- Reporting bugs with reproductions.
- Testing release candidates.
- Migrating according to policy.
- Not relying on undocumented behavior if long-term support is desired.

### 4.10. RACI

RACI distinguishes:
- Responsible: the person who directly performs the work.
- Accountable: the person who bears ultimate accountability.
- Consulted: people who need to be consulted.
- Informed: people who need to be informed.

Example:

| Activity | Language Owner | Architect | Maintainer | Domain Expert | Security |
|---|---|---|---|---|---|
| Roadmap | A | R | C | C | C |
| Grammar change | A | R | R | C | C |
| Runtime implementation | I | A | R | C | C |
| Domain semantics | A | C | R | R | C |
| Security policy | A | C | R | C | R |
| Release | A | C | R | I | C |
| Deprecation | A | R | C | C | C |

The matrix should be tailored to the organization. Each critical activity should have exactly one Accountable role to avoid diffused responsibility.

## 5. Language charter

### 5.1. Purpose

A language charter is a concise document describing why the DSL exists, who uses it, and its foundational governance principles.

### 5.2. Contents

A charter may define:
- DSL name and purpose.
- Domains and use cases in scope.
- Out-of-scope use cases.
- User groups.
- Language owner and maintainers.
- Design principles.
- Change process.
- Compatibility policy.
- Release schedule.
- Support window.
- Security contact.
- License and usage rights.

### 5.3. Design principles

Principles may include:
- Syntax prioritizes clarity and readability.
- Consistent semantics across backends.
- Type safety and clear diagnostics.
- Minimize implicit side effects.
- Extension via public APIs.
- Testability and reproducibility.
- Secure by default.
- No silent semantic changes.

### 5.4. Scope boundary

The charter must state which problems the DSL solves and which problems should be delegated to another language or platform. If the scope is unclear, the DSL easily turns into a second general-purpose language with high maintenance costs.

### 5.5. The charter can evolve

The charter is a governance document, not an immutable law. Charter changes must be reviewed and have their rationale, impact, and approver recorded.

## 6. Decision rights and governance

### 6.1. Decision rights

It is necessary to clarify who has authority to:
- Propose syntax or semantic changes.
- Approve an RFC.
- Change public APIs.
- Add built-in functions.
- Change plugin contracts.
- Release a major version.
- Mark a feature as deprecated.
- End support for a version.
- Change license or trademark policy.

### 6.2. Decisions by impact level

Not every change requires the same level of approval:
- Documentation typo fixes can be approved by the documentation maintainer.
- Bug fixes that do not alter semantics can follow standard code review.
- Adding syntax may require the architect and language owner.
- Breaking changes require impact analysis and formal approval.
- License or ownership changes require legal review.

### 6.3. Decision log

Each significant decision should record:
- ID.
- Date.
- Context.
- Options considered.
- Decision.
- Rationale.
- Consequences.
- Approver.
- Version where it takes effect.

### 6.4. Architecture Decision Record

An ADR records architectural decisions such as choosing an AST representation, plugin isolation mechanism, or versioning model. ADRs help new teams understand why the current design exists.

### 6.5. Escalation

When teams disagree, the charter must specify how to escalate the issue to the architect or steering group, response timelines, and how the final decision is recorded.

### 6.6. Avoid decisions through private discussions

Decisions affecting users should be recorded in a searchable, reviewable place. If a decision only exists in private chat or email, other teams will struggle to know the official semantics.

## 7. Language change proposal process

### 7.1. Change proposal

A proposal must state:
- Current problem.
- Use cases and examples.
- Desired behavior.
- Proposed syntax or API.
- Impact on semantics.
- Compatibility impact.
- Impact on compiler, runtime, and tooling.
- Security/performance impact.
- Alternatives considered.

### 7.2. RFC

An RFC (Request for Comments) is a proposal document for discussion by the community or relevant teams. An RFC should have statuses such as Draft, In Review, Accepted, Rejected, or Withdrawn.

### 7.3. Review

Reviews may cover:
- Language design.
- Domain correctness.
- Implementation feasibility.
- Security.
- Performance.
- Documentation.
- Migration impact.

### 7.4. Prototype

For major changes, a prototype can prove syntax and semantics before committing them to the spec. A prototype does not automatically become the standard.

### 7.5. Decision

Decision makers explicitly record acceptance, rejection, or required revisions. If accepted, the target version and next steps must be documented.

### 7.6. Implementation and spec alignment

The specification, compiler, runtime, tests, and documentation must be updated under the same change proposal. Do not release an implementation with undocumented semantics.

### 7.7. Post-release feedback

After release, monitor issues and usage to see whether the change achieved its goal or caused side effects. If adjustments are needed, create a new proposal rather than making silent changes.

## 8. Specification and semantics governance

### 8.1. Single source of truth

Identify which document serves as the normative specification. Tutorials and blogs can explain concepts, but they must not contradict the official specification.

### 8.2. Normative vs. informative

Normative text defines behaviors that implementations must follow. Informative text explains, provides examples, or offers suggestions. Distinguishing the two prevents examples from being mistaken for mandatory requirements.

### 8.3. Grammar version

The grammar must be versioned. Changes to lexical tokens, precedence, or parsing rules can affect existing source code.

### 8.4. Semantic specification

Clearly describe:
- Evaluation order.
- Short-circuit behavior.
- Numeric precision and overflow.
- Null semantics.
- Error propagation.
- Side effects.
- Scope and name resolution.
- Concurrency, if applicable.
- Serialization semantics.

### 8.5. Undefined behavior

Important behavior should not be left undefined. If a case is not yet specified, decide whether to reject it, warn on it, or define its semantics before multiple implementations interpret it differently.

### 8.6. Reference examples

Official examples should have expected outputs or tests to prevent documentation and implementation from drifting apart.

### 8.7. Conformance suite

A standard test suite can determine which implementations conform to the spec. If there are multiple compilers or runtimes, a conformance suite helps verify consistent semantics.

## 9. Implementation and multi-backend governance

### 9.1. Reference implementation

A reference implementation serves as a baseline for explaining and verifying the spec. It does not necessarily have to be the fastest or only implementation.

### 9.2. Multiple implementations

If there are multiple compilers or runtimes, the owner must define:
- Which implementations are supported.
- Which versions conform to the spec.
- Which features remain experimental.
- Whether behavioral differences are permitted.
- Who handles discrepancy bugs.

### 9.3. Conformance levels

These can be categorized as:
- Core conformance.
- Optional capability.
- Experimental extension.
- Deprecated feature.

### 9.4. Backend equivalence

The same DSL program should yield equivalent results across officially supported backends, except for differences explicitly permitted by the spec.

### 9.5. Toolchain support

The compiler, formatter, linter, debugger, and language server need a compatibility matrix. Do not allow each tool to support an undisclosed grammar version.

### 9.6. Test corpus

The owner maintains a test corpus containing valid sources, invalid sources, expected diagnostics, and expected runtime results. The corpus should be versioned alongside the spec.

## 10. Versioning and compatibility policy

### 10.1. Language version

The language version identifies the grammar and semantics. It may differ from the product version or compiler version.

### 10.2. Semantic versioning

If using SemVer:
- MAJOR: incompatible changes.
- MINOR: backward-compatible feature additions.
- PATCH: bug fixes that do not alter the public contract.

You must define specifically what compatibility means in the DSL; fixing a bug can change the output of source code that relied on old behavior.

### 10.3. Source compatibility

Source compatibility determines whether older programs still parse and compile on a newer version.

### 10.4. Behavioral compatibility

Behavioral compatibility determines whether programs still produce the same results and side effects as before. Being able to parse source code does not guarantee its behavior remains unchanged.

### 10.5. Binary and runtime compatibility

Compiled artifacts may depend on IR format, bytecode, runtime APIs, and plugin APIs. Separate policies are needed for each layer.

### 10.6. Compatibility matrix

| Component | Question |
|---|---|
| DSL Source | Does the new version parse old source? |
| Compiler | Does the new compiler preserve semantics? |
| IR/bytecode | Does the new runtime read old artifacts? |
| Plugin API | Do old plugins still run? |
| Schema | Are old payloads/models still valid? |
| Tooling | Do the formatter and language server support the grammar? |

### 10.7. Compatibility promise

Owners must publish support durations, compatibility levels, and exceptions. Do not promise indefinite backward compatibility if the organization lacks the resources to maintain it.

## 11. Roadmap and priority management

### 11.1. Roadmap

The roadmap describes phased development direction:
- Core capabilities.
- Tooling improvements.
- Plugin ecosystem.
- Runtime and backends.
- Security and compliance.
- Migration and deprecation.

### 11.2. Prioritization

Proposals can be evaluated based on:
- User value.
- Number of affected teams.
- Risk level.
- Implementation cost.
- Compatibility impact.
- Scope alignment.
- Long-term maintainability.

### 11.3. Do not chase every feature request

A DSL can become hard to learn and maintain if every request is added. The owner must evaluate whether a request belongs to the target domain or should be solved via a library, plugin, or external API.

### 11.4. Public roadmap

For open projects or shared platforms, a public roadmap helps consumers prepare and contribute. The roadmap should distinguish between committed, planned, and exploratory items.

### 11.5. Capacity planning

The roadmap must allocate capacity for bug fixing, security, support, and documentation—not just new features.

## 12. Release management

### 12.1. Release train

A release train defines the release cadence, such as quarterly or by milestone. A steady cadence helps consumers plan upgrades.

### 12.2. Release candidate

An RC allows teams to test before a stable release. Feedback from RCs can uncover compatibility or migration issues.

### 12.3. Release notes

Release notes must cover:
- New features.
- Bug fixes.
- Semantic changes.
- Breaking changes.
- Deprecated features.
- Security fixes.
- Migration actions.
- Known issues.

### 12.4. Artifact provenance

Releases must record source revision, compiler/build version, dependencies, and pipeline identity. Released artifacts should be immutable.

### 12.5. Signing and distribution

Packages need checksums and signatures according to policy. Publishing permissions and signing keys must be protected.

### 12.6. Rollback

Define how to revert to a previous release, especially when a new release changes schemas, IR, or persisted state.

### 12.7. Support matrix

Publish which versions are active, in maintenance, security-only, and end-of-life. Consumers need to know which versions still receive bug fixes and security updates.

## 13. Deprecation and migration

### 13.1. What is deprecation?

Deprecation announces that a syntax, API, or feature is no longer recommended and is scheduled for future removal. It gives consumers time to transition.

### 13.2. Deprecation process

A process may include:
1. Identify the rationale.
2. Analyze usage.
3. Propose a replacement.
4. Announce in advance.
5. Add warnings or diagnostics.
6. Provide a migration guide.
7. Monitor adoption.
8. Remove according to published policy.

### 13.3. Do not deprecate silently

Consumers need to know the version where warnings begin, the target removal version, and the support deadline. Release notes and diagnostics must be consistent.

### 13.4. Migration tooling

Codemods or migration tools can be provided to convert old source to new syntax. Tools should support dry-run, diff, and backup.

### 13.5. Automated migration tests

Test migrations against a real-world source corpus, verifying that the new syntax parses and semantics remain intact within the promised scope.

### 13.6. Sunset policy

A sunset policy defines the minimum duration between deprecation and removal. For a DSL embedded in customer products, this period may need to be longer than for an internal library.

## 14. Security ownership

### 14.1. Who is responsible?

Designate a security contact or team responsible for:
- Receiving vulnerability reports.
- Assessing severity.
- Coordinating with maintainers.
- Preparing patches.
- Publishing advisories.
- Monitoring dependencies and runtime.

### 14.2. Threat model

The threat model must consider:
- Untrusted DSL source.
- Plugins.
- Expression evaluation.
- Data access.
- File and network access.
- Deserialization.
- Resource exhaustion.
- Tenant isolation.

### 14.3. Security response

The vulnerability handling process must define severity levels, response timelines, coordinated disclosure procedures, and patch release methods.

### 14.4. Security support window

End-of-support versions may no longer receive security fixes. Owners must state this clearly and recommend upgrades.

### 14.5. Dependency policy

Compilers and runtimes depend on parser generators, database drivers, template engines, or plugin frameworks. Monitor vulnerabilities and maintain an update process.

### 14.6. Security decision log

Decisions to disable a feature, change defaults, or restrict capabilities should be logged along with their rationale and impact.

## 15. Documentation and developer experience ownership

### 15.1. Documentation is part of the product

A DSL is hard to use if the grammar is accurate but the documentation does not explain how to use it. The documentation owner must update docs alongside releases.

### 15.2. Types of documentation

- Getting started.
- Language reference.
- Type system guide.
- Standard library reference.
- API/plugin guide.
- Security guide.
- Migration guide.
- Troubleshooting.
- Release notes.

### 15.3. Executable examples

Examples should be executed automatically in CI or documentation builds. This prevents outdated examples from failing to compile.

### 15.4. Feedback loop

Issue trackers, forums, internal support channels, and user interviews help owners understand where users struggle.

### 15.5. Support boundary

Publish which parts are officially supported, which are community/experimental, and how to report bugs.

### 15.6. Accessibility and localization

If the DSL has an editor or workbench, owners should consider accessibility, keyboard navigation, and multilingual documentation as needed.

## 16. Intellectual property and licensing

### 16.1. Rights over source and specification

Clarify who owns:
- Source code.
- Grammar and specification.
- Documentation.
- Test corpus.
- Logo and name.
- Community-contributed plugins.
- Generated artifacts.

### 16.2. Copyright

Copyright defines the rights to copy, modify, and distribute works. Contributors must understand the terms applicable to code and documentation.

### 16.3. License

A license governs usage rights, distribution, and accompanying obligations. It may be an open source license, commercial license, or internal license.

### 16.4. Contribution agreement

Projects may use a Contributor License Agreement (CLA) or Developer Certificate of Origin (DCO) to clarify contribution rights. The choice must align with organizational policy.

### 16.5. Trademark

The DSL name and logo may be protected as trademarks. Rights to use the name are not necessarily identical to rights to use the source code.

### 16.6. Third-party components

Compilers or runtimes may include third-party parser generators, libraries, and plugins. Check license compatibility and retain notices as required.

### 16.7. Customer extensions

Contracts must define rights to DSL models, plugins, and extensions created by customers. Do not assume the company owns all content written by customers.

### 16.8. Legal review

License changes, repository transfers, or binary distribution may require legal review. The language owner coordinates but does not replace legal counsel.

## 17. Community and contributions

### 17.1. Contribution guide

Explain how to open issues, create proposals, submit pull requests, run tests, and adhere to code style.

### 17.2. Code of conduct

Community projects need a code of conduct and an enforcement process to maintain a safe collaborative environment.

### 17.3. Review policy

Define who has approve and merge rights, review requirements for spec changes, and how to resolve reviewer disagreements.

### 17.4. Maintainer succession

Do not let a single individual hold all release rights or knowledge. Maintain backup maintainers and a permission handover process.

### 17.5. Community feedback

Monitor issues, discussions, adoption, and the plugin ecosystem. Distinguish sheer request volume from needs with long-term value.

### 17.6. Governance transparency

Record decisions, roadmaps, and release plans where stakeholders can access them per policy.

## 18. Managing key-person dependency risk

### 18.1. Bus factor

The bus factor is low when only one or two people know how to build, release, or explain critical semantics. If they leave the team, DSL development may stall.

### 18.2. Documentation of operations

Clearly document how to:
- Build the compiler.
- Create a release.
- Sign packages.
- Update registries.
- Recover failed builds.
- Handle security reports.
- Perform migrations.

### 18.3. Shared ownership

Have at least two maintainers who understand each critical component. Reviews and pair work help distribute knowledge.

### 18.4. Succession plan

Designate a successor person or team if an owner steps down. Repository permissions, registries, signing keys, and domain knowledge must have a handover path.

### 18.5. Access recovery

Service accounts, signing keys, and registry access should be managed organizationally rather than tied to a single personal account.

## 19. Lifecycle and end-of-life

### 19.1. Lifecycle stages

A DSL may progress through:
1. Incubation: experimenting with ideas.
2. Experimental: has users, though APIs still change.
3. Stable: semantics and support are committed.
4. Maintenance: primarily bug fixes and security patches.
5. Deprecated: migration recommended.
6. End-of-life: support ended.

### 19.2. Stage transition criteria

Based on:
- Stability level.
- Number of consumers.
- Tests and documentation.
- Support capacity.
- Security posture.
- Roadmap.
- Availability of replacements.

### 19.3. End-of-life

An EOL notice must state:
- Affected versions.
- End-of-support date.
- Final security update, if known.
- Upgrade path.
- Export or migration options.
- Where artifacts and documentation are archived.

### 19.4. Archival

When development ceases, preserve source, specs, build instructions, release artifacts, and decision history. The repository may be switched to read-only.

### 19.5. Abandonment

If resources are no longer available, the organization must decide whether to transfer ownership, fork, migrate to another project, or discontinue use. A product should never be left with no accountable party while still considered supported.

### 19.6. Data and model continuity

If the DSL stores critical models or data, EOL must include an export format and transition window so consumers do not lose the ability to read legacy assets.

## 20. Measuring governance effectiveness

### 20.1. Adoption

Track the number of projects, teams, models, plugins, or executions using the DSL. Counts should be interpreted alongside scope and activity levels.

### 20.2. Change lead time

Measure the time from proposal to decision and from decision to release. Excessive lead times may indicate a governance bottleneck.

### 20.3. Compatibility incidents

Track defects caused by breaking changes, failed migrations, or compiler/runtime mismatches.

### 20.4. Support health

Measure issue response time, issue backlog, bug fix turnaround time, and vulnerability remediation time.

### 20.5. Release health

Monitor release frequency, rollbacks, hotfixes, and release candidate usage.

### 20.6. Documentation health

Track broken examples, unversioned documentation, and repeated support questions.

### 20.7. Ownership health

Monitor maintainer count, bus factor, backup access rights, and succession plan status.

### 20.8. Metrics are not goals in themselves

Do not optimize release counts or closed issues if doing so lowers decision quality. Metrics should help surface problems and inform discussions, not replace judgment.

## 21. Example: ownership model for an internal policy DSL

Suppose an organization uses a shared DSL to describe order, payment, and approval policies.

### 21.1. Role structure

- Platform Language Team maintains the grammar, compiler, runtime, and plugin API.
- Domain Council represents commerce, payments, and risk teams.
- Security Owner manages threat models and vulnerability response.
- Documentation Maintainer maintains references and migration guides.
- Release Manager releases the compiler/runtime and packages.

### 21.2. Decision rights

Spelling or typo fixes in documentation are handled by the maintainer. Adding a built-in function requires an RFC and domain review. Changing evaluation order requires approval from the architect, owner, and domain council because it can affect existing results.

### 21.3. Release policy

The DSL increments its major version on incompatible semantic changes. Minor versions add new features without breaking existing source. Patch versions fix bugs. The runtime and plugin API have separate versions, accompanied by a published compatibility matrix.

### 21.4. Deprecation

If an old built-in function is no longer suitable:
1. Announce the replacement.
2. Add a warning starting in a specific version.
3. Provide migration examples or a codemod.
4. Track usage.
5. Remove it in a major version per support policy.

### 21.5. Succession

At least two maintainers hold release permissions. Build pipelines, signing keys, and registry access are organization-managed. Decision logs and the conformance suite are stored in the repository.

This model allows domain teams to contribute knowledge while maintaining a unified set of semantics.

## 22. Common pitfalls

### 22.1. Failing to designate an owner

When no one is accountable, decisions stall or each team improvises differently. Record both an owner and a backup.

### 22.2. One person controls everything

A single individual can become a bottleneck and a single point of failure. Delegate authority by area and share knowledge.

### 22.3. Confusing implementation with specification

Current compiler behavior is not necessarily the official semantics. Maintain a normative specification and conformance tests.

### 22.4. Changes without RFCs or decision records

Significant changes made via isolated commits leave consumers unaware of rationale and impact. Use a process proportionate to the risk level.

### 22.5. Failing to manage compatibility

Adding syntax or changing semantics can alter results for existing source code. Maintain a compatibility matrix, deprecation process, and migration policy.

### 22.6. No security owner

Vulnerabilities in the parser, runtime, or plugins may go unaddressed within acceptable timeframes. Establish a security contact and response process.

### 22.7. Not maintaining documentation

Outdated documentation leads users to rely on unsupported behavior. Documentation must be released alongside the implementation.

### 22.8. No succession plan

If only one person knows how to release or explain semantics, the DSL can stall when that person leaves the organization.

### 22.9. Unclear intellectual property rights

Code, specs, and plugins may be subject to different licenses. Failing to clarify contribution and distribution rights creates legal risk.

### 22.10. Not announcing EOL

Users may continue deploying versions that no longer receive security updates. EOL must be announced early with a clear migration path.

## 23. Process for establishing language ownership

An implementation process may include:
1. **Inventory assets:** spec, source, compiler, runtime, plugins, tooling, docs, and registry.
2. **Define goals and scope:** which domain the DSL serves, which user groups, and what is out of scope.
3. **Assign an accountable owner:** establish ultimate accountability and a backup.
4. **Assign maintainer roles:** architect, spec, implementation, security, documentation, and release.
5. **Write a language charter:** goals, design principles, compatibility, and support policy.
6. **Establish governance:** RFCs, reviews, decision rights, ADRs, and escalation.
7. **Manage the specification:** normative spec, grammar versioning, and conformance suite.
8. **Establish release policy:** versioning, release train, RCs, artifact signing, and rollback.
9. **Establish security process:** vulnerability reporting, response, and dependency policy.
10. **Establish contribution/IP policy:** license, CLA/DCO, and rights over extensions.
11. **Manage deprecation/EOL:** notice periods, migration tooling, and archival.
12. **Mitigate key-person risk:** multiple maintainers, runbooks, and access recovery.
13. **Track metrics:** adoption, compatibility, support, release, and ownership health.
14. **Review governance periodically:** adjust roles as the scale or criticality of the DSL evolves.

## 24. Self-assessment questions

1. How does language ownership differ from authorship and maintenance?
2. Which assets fall within the ownership scope of a DSL?
3. How do centralized, federated, and community governance differ?
4. What are the responsibilities of the Language Owner, Architect, and Specification Maintainer?
5. What contents should a language charter describe?
6. What problems do clear decision rights help prevent?
7. In what scenarios are RFCs and ADRs used?
8. Why is it important to distinguish a normative specification from a tutorial?
9. How do a reference implementation and a conformance suite support governance?
10. How does source compatibility differ from behavioral compatibility?
11. What steps should a deprecation process include?
12. Who is responsible for security response?
13. What issues do CLAs, DCOs, and licenses address?
14. What risks does a low bus factor pose to a DSL?
15. What must be announced and preserved upon end-of-life?
16. Which metrics help evaluate governance health?

## Conclusion

Language ownership is an accountability model covering the entire DSL lifecycle: from goals, specification, implementation, and tooling to compatibility, security, support, and end-of-life. The language owner needs clear decision authority, while execution is shared with architects, maintainers, domain experts, security owners, documentation owners, and release managers.

A sustainable ownership model includes a language charter, an official specification source, an RFC and decision record process, a versioning policy, a conformance suite, a release process, a security response workflow, and a succession plan. Deprecation and EOL must be announced with adequate transition windows. When responsibilities, decision rights, and change history are transparent, a DSL can evolve with user needs while keeping semantics consistent, reducing key-person risk, and delivering long-term value to the organization.
