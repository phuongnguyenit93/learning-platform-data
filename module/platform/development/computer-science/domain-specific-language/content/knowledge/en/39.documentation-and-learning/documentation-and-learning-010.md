# Onboarding Roadmap

## 1. What Is Onboarding in a DSL Project?

**Onboarding** is the process of helping a newcomer understand the goals, architecture, tooling, workflows, and contribution practices of a project. For a Domain-Specific Language (DSL), onboarding combines language knowledge, compiler engineering, runtime behavior, application integration, testing, and domain business rules.

A newcomer may already know how to program yet still not understand:

- What problem the DSL was created to solve.
- Who writes DSL programs and who operates them.
- How source flows through the lexer, parser, semantic analysis, compiler, and runtime.
- How to add syntax, types, functions, or host integrations.
- How to run tests and detect regressions.
- How changes are reviewed, released, and supported for users.
- Which data and capabilities must be protected.

A good onboarding roadmap moves newcomers from understanding context to making a small change, and eventually owning a well-scoped task independently. The roadmap needs clear goals, documentation, hands-on exercises, mentors, and completion criteria.

Onboarding is not merely reading documentation or installing tools. Learners must produce verifiable results in the project environment.

## 2. Target Outcomes

By the end of basic onboarding, a team member should be able to:

1. Explain which users and business domains the DSL serves.
2. Run the project and core development commands.
3. Locate definitions for the grammar, AST, semantic model, and runtime.
4. Trace a DSL source file through the processing pipeline.
5. Write or update a test for a small behavior.
6. Read diagnostics, logs, and failure outputs.
7. Deliver a small change following the team's review process.
8. Identify security boundaries and host API permissions.
9. Find documentation, ask the right people, and report blockers with sufficient context.
10. Understand how a change progresses from local development to release.

These goals are observable capabilities. For example, instead of merely saying a learner understands the parser, ask them to locate the parser entry point, run a parser test, and explain the AST produced from a fixture.

## 3. Identifying Audiences and Tailoring Paths

Not everyone joining the project needs to learn every area at the same depth.

| Role | Onboarding Focus |
|---|---|
| DSL author / domain expert | Syntax, semantics, examples, validation, and reading diagnostics |
| Application developer | Host APIs, data contracts, integration, and error handling |
| Compiler engineer | Lexer, parser, AST, type checking, IR, and code generation |
| Runtime engineer | Evaluation, execution context, state, scheduling, and isolation |
| Plugin developer | Extension APIs, lifecycles, capabilities, and compatibility |
| QA / test engineer | Test strategies, fixtures, golden tests, regressions, and reproducibility |
| DevOps / platform engineer | Builds, CI/CD, artifacts, observability, and incident response |
| Technical writer / trainer | Learning objectives, examples, glossary, and documentation workflows |

### 3.1 Common Core

Every role should understand the DSL's purpose, how to access source and documentation, how to run the required environment, how to report bugs, how to find owners, and basic security rules.

### 3.2 Role-Specific Depth

After the common core, learners dive deeper into modules relevant to their work. A domain expert does not need to modify the parser to use the DSL well; a compiler engineer needs deeper knowledge of grammar and ASTs than a policy author.

### 3.3 Do Not Assume Identical Backgrounds

Before starting, assess existing familiarity with programming languages, Git, build tools, testing, business domains, and distributed systems. Use that to select supplemental lessons rather than skipping essential hands-on verification steps.

## 4. Phased Onboarding Roadmap

A reference roadmap can be divided into six phases:

~~~text
1. Orientation
      |
      v
2. Environment setup
      |
      v
3. Understand the DSL
      |
      v
4. Explore the implementation
      |
      v
5. Make a first contribution
      |
      v
6. Independent ownership
~~~

| Phase | Goal | Evidence of Completion |
|---|---|---|
| Orientation | Understand goals, users, and workflows | Can explain use cases and locate owners |
| Environment | Install and run the project | Runs a basic command or test |
| DSL fundamentals | Read and write DSL programs | Completes small exercises |
| Architecture | Understand pipeline and modules | Traces a feature across layers |
| First contribution | Fix a narrowly scoped issue | Pull request reviewed |
| Ownership | Handle routine tasks independently | Completes tasks with appropriate support |

Actual duration depends on DSL complexity, repository size, learner background, and mentor availability.

## 5. Phase 1: Orientation and Business Context

Before reading source code, newcomers need to understand why the DSL exists.

### 5.1 Understand the Problem

Answer:

- Which domain does the DSL model?
- What problem makes a DSL better suited than plain configuration or general-purpose code?
- Who are the primary users?
- Who authors, reviews, deploys, and operates DSL programs?
- Where do DSL programs execute and what effects do they have?
- Which use cases are supported and which are out of scope?

### 5.2 Learn Domain Terminology

Collect a glossary covering entity names, relationships, states, commands, events, rules, and business terms. For example, an order DSL might include Order, LineItem, Payment, Shipment, Refund, and OrderStatus.

Business terms must be used consistently across documentation, grammar, APIs, and diagnostics.

### 5.3 Read Realistic Examples

Start with one valid DSL program and one invalid program. Learners should identify:

- Main structure.
- Inputs and outputs.
- Rules or steps.
- Applied validations.
- Expected results.
- How users discover errors.

### 5.4 Understand Limits and Risks

Identify sensitive data, operations causing side effects, who is authorized to run programs, and what happens when programs fail.

**Milestone:** the learner can explain one use case end-to-end from business need to DSL execution outcome.

## 6. Phase 2: Setting Up the Development Environment

The goal is to fetch source, build, run tests, and observe results.

### 6.1 Check Prerequisites

Depending on the project, prerequisites may include:

- Git and repository access.
- Matching JDK or runtime.
- Build tools and wrappers.
- Necessary IDE/editor and extensions.
- Local databases or services if required by integration tests.
- Container runtime or auxiliary dev tools.
- Access to package registries and artifact repositories.

Use exact project-supported versions. Never upgrade toolchains independently without understanding impacts on builds and generated output.

### 6.2 Fetch Source Code

Newcomers must know the main repository, branching strategy, how to update branches, and how to inspect the working tree.

~~~bash
git clone <repository>
cd <project>
git status
git branch --show-current
~~~

These commands illustrate the flow; retrieve actual URLs and branches from official project guides.

### 6.3 First Build

Run the documented build wrapper or command. Record:

- Command executed.
- Tool versions.
- Outcome and duration.
- Dependencies downloaded.
- Fixes for common environment errors.

There is no need to run the entire release pipeline just to confirm the local environment works.

### 6.4 Run Basic Tests

Start with a small test or single module. Learners must know how to run an isolated test, read failure output, and locate test reports.

### 6.5 Local Configuration

Distinguish sample configurations from real secrets. Never commit tokens, passwords, or credential files. Use synthetic data and provisioned dev accounts for local services.

### 6.6 Environment Troubleshooting

Common issues:

- Wrong JDK version.
- Build wrapper lacks execute permission.
- Dependency registry unreachable.
- Local port already in use.
- Missing environment variables.
- Local database or service not started.
- IDE using a different JDK than the terminal.

Record the exact command, error message, and environment before asking for help.

**Milestone:** the learner builds relevant modules and runs at least one test successfully.

## 7. Phase 3: Learning to Use the DSL

Before reading compiler implementation code, newcomers should use the DSL as a user.

### 7.1 Fundamental Syntax

Learn:

- Identifiers, literals, and types.
- Expressions and operators.
- Declarations and blocks.
- Functions or rules.
- Scopes and references.
- Imports/modules if present.
- Comments and formatting.

### 7.2 Semantics

Understand what written syntax means. For instance, two expressions might parse into valid ASTs yet mean different things due to precedence, type conversion, or scope.

### 7.3 Diagnostics

Intentionally trigger several errors:

- Missing delimiter.
- Undeclared identifier.
- Type mismatch.
- Missing required field.
- Disallowed function call.

Observe diagnostic codes, messages, severities, and source locations.

### 7.4 Progressive Exercises

1. Read an existing example and describe each part.
2. Modify literals or identifiers.
3. Add a simple rule.
4. Create invalid input and inspect diagnostics.
5. Run the program and compare results with expectations.

### 7.5 Reading Reference Documentation

Know where to locate the grammar reference, built-in functions, type reference, examples, migration guides, and troubleshooting. Tutorials help you start; references serve as lookup dictionaries when writing real programs.

**Milestone:** the learner can write a small program, execute it, and explain the output.

## 8. Phase 4: Understanding DSL Architecture

After using the DSL, newcomers explore how it is implemented.

### 8.1 Architecture Map

A common pipeline:

~~~text
Source text
    |
    v
Lexer
    |
    v
Token stream
    |
    v
Parser
    |
    v
AST
    |
    v
Semantic analysis
    |
    v
Typed AST / IR
    |
    +----> Code generation
    |
    +----> Runtime execution
    |
    v
Diagnostics and result
~~~

Not every DSL has all components or follows this exact order. Use the repository's actual diagram as the primary map.

### 8.2 Lexer

Locate where tokens, keywords, literals, comments, and source positions are defined. Trace a token from source text into the token stream.

### 8.3 Parser

Locate the grammar, parser entry point, and AST nodes. Learn how a production rule builds a node or emits a diagnostic.

### 8.4 Semantic Analysis

Locate the symbol table, scope resolution, type checking, validation, and diagnostic model. Understand that parser success does not guarantee business validity.

### 8.5 Intermediate Representation

If IR exists, see how the compiler lowers AST to IR, how dependencies are represented, and what transformation passes run.

### 8.6 Generator or Runtime

If the DSL generates code, inspect templates, backends, and artifact writers. If the DSL is interpreted, inspect evaluators, execution contexts, host function registries, and error boundaries.

### 8.7 Editor Integration

If a Language Server exists, examine document lifecycles, diagnostics, completions, hover, navigation, and how source ranges map to editor protocols.

### 8.8 Tracing One Feature

Pick a small syntax construct, such as a declaration or function call, and trace:

1. Tokens produced by the lexer.
2. Production matched by the parser.
3. AST node constructed.
4. Symbol and type resolved by the semantic analyzer.
5. Node handled by the generator/runtime.
6. Diagnostics or results returned.

**Milestone:** the learner can locate core modules and explain how a feature flows through the pipeline.

## 9. Phase 5: Reading the Repository and Project Conventions

Do not start by reading every file. Understand the structure and locate the right entry points.

### 9.1 Directory Map

Take brief notes for:

- Compiler module.
- Runtime module.
- API/model module.
- Plugins or extensions.
- Editor/Language Server.
- Tests and fixtures.
- Documentation.
- Build and deployment configuration.

Actual module names depend on the repository.

### 9.2 Key Entry Points

Locate:

- Application entry point.
- Compiler facade.
- Parser entry point.
- Runtime bootstrap.
- Host API registry.
- Test suite entry point.
- Configuration loader.

### 9.3 Repository Guidelines

Read contributing guides, coding conventions, branch policies, pull request templates, and issue workflows. Where directory-level guides exist, follow instructions applicable to the code being edited.

### 9.4 Change History

Use Git history to understand why an abstraction was introduced or why behavior changed. History adds context, while current code and docs remain authoritative for running behavior.

### 9.5 Consulting Owners

Ask module owners about supported extension points, stable APIs, appropriate tests, and areas under active change. Never assume a public class in the repository is a guaranteed extension contract.

**Milestone:** the learner knows where to make edits for a given task type and who reviews that area.

## 10. Phase 6: Practicing Testing

Tests provide a safe way to learn current behavior and validate changes.

### 10.1 Test Layers

| Test Type | DSL Example |
|---|---|
| Unit test | Lexer tokenization, type rule |
| Parser test | AST for a grammar case |
| Semantic test | Scope resolution, type mismatch |
| Golden test | AST dumps, diagnostics, generated code |
| Integration test | Compiler combined with host APIs |
| Runtime test | Execution results and side effects |
| Property test | Formatter idempotence, parser invariants |
| Fuzz test | Unusual inputs for parser/runtime |

### 10.2 Run Existing Tests Before Editing

A baseline test run separates pre-existing failures from newly introduced bugs. Record commands and outcomes. If tests fail due to environment issues, report the blocker rather than assuming the code is broken.

### 10.3 Golden Tests

Golden tests compare actual output against approved baselines. When diffs appear, determine whether they are regressions or intentional changes before updating expected files.

### 10.4 Regression Fixtures

When fixing a bug, add a test reproducing the scenario and keep it in the suite to prevent regressions.

### 10.5 Test Quality

A good test has clear inputs, a focused assertion goal, justified expected outputs, and failure messages that help isolate issues.

**Milestone:** the learner can add a test for a small behavior and explain what the test protects.

## 11. Making the First Contribution

The first task should be narrowly scoped, produce observable outcomes, and touch few modules.

### 11.1 Selecting a Suitable Task

Examples:

- Improve an unclear diagnostic message.
- Add a parser fixture.
- Update documentation for a function.
- Add a validation test case.
- Fix an edge case in the formatter.
- Add a test for a known bug.

Avoid assigning major grammar changes, API migrations, or cross-module refactors to newcomers right away.

### 11.2 Understanding Acceptance Criteria

Before editing, clarify:

- What is current behavior?
- What is desired behavior?
- Which input reproduces the issue?
- Which module owns the behavior?
- Which tests prove completion?
- Are there compatibility or security impacts?

### 11.3 Creating a Branch and Small Changes

~~~bash
git switch -c fix/clear-diagnostic
~~~

Keep changes focused on a single goal. Do not mix repository-wide formatting or unrelated refactors into an onboarding task.

### 11.4 Writing Tests Before or Alongside Changes

Create a fixture reproducing the behavior. After updating the implementation, run relevant tests and verify diffs.

### 11.5 Reviewing the Diff

Check:

- Only necessary files were modified.
- No secrets or unintended generated build files are included.
- Tests demonstrate acceptance criteria.
- Diagnostics and documentation are aligned.
- No unintended public contract changes occurred.

### 11.6 Pull Request

Describe the problem, before/after behavior, verification steps, and any remaining limitations. Request reviewers appropriate for the module.

### 11.7 Responding to Review

Respond to reviews by clarifying intent, applying valid suggestions, and re-running checks after edits. Do not treat code review as personal criticism.

**Milestone:** a small change is reviewed and merged through the team's workflow.

## 12. Learning to Debug

Newcomers must learn how to move from symptoms to the faulty layer.

### 12.1 Start from a Reproduction

Create the smallest input reproducing the issue. Record commands, versions, configuration, and actual results.

### 12.2 Identify the Phase

Distinguish lexer, parser, semantic analysis, code generation, runtime, or host integration errors. Diagnostics and stack traces usually help narrow this down.

### 12.3 Using a Debugger

Set breakpoints at appropriate entry points, inspect inputs/outputs, and trace call stacks. Avoid sprinkling random breakpoints everywhere before understanding the processing flow.

### 12.4 Reading Structured Logs

Look for execution IDs, source URIs, function IDs, correlation IDs, and error codes. Never log secrets when adding temporary instrumentation.

### 12.5 Minimizing Inputs

Strip unrelated source until only a minimal case remains. Minimal inputs clarify grammar interactions and make better regression tests.

### 12.6 Separating Code Bugs from Environment Issues

Verify versions, paths, environment variables, dependencies, and local services. Reports must include evidence so helpers do not have to reproduce from scratch.

## 13. Working with Technical Documentation

Documentation is part of the DSL product.

### 13.1 Essential Documentation Types

- Getting started.
- Language tutorials.
- Syntax/grammar references.
- Type and function references.
- Architecture overviews.
- API/extension references.
- Configuration guides.
- Testing guides.
- Troubleshooting.
- Security guidance.
- Release notes and migration guides.

### 13.2 Purposeful Reading

When writing a rule, read tutorials and syntax references. When adding a host function, read API contracts and extension guides. When investigating production issues, read operations and incident playbooks.

### 13.3 Reusable Notes

Record file paths, commands, module owners, related tests, and newly learned concepts. Never store credentials, customer data, or sensitive internal details in unprotected personal notes.

### 13.4 Updating Docs Alongside Code

When modifying user-visible syntax, APIs, or behavior, update tutorials, references, and examples. Outdated docs cause misuse even when code is right.

## 14. Seeking Help and Team Communication

Effective onboarding relies on clear support channels.

### 14.1 Mentors

Mentors help newcomers:

- Understand context and architecture.
- Pick a first task.
- Locate tests and module owners.
- Interpret diffs and diagnostics.
- Understand review standards.
- Recognize when to escalate.

### 14.2 Asking Useful Questions

A technical question should include:

1. Goal being pursued.
2. Steps already tried.
3. Commands or inputs used.
4. Actual outcome.
5. Expected outcome.
6. Error messages or logs stripped of sensitive data.
7. Hypotheses already tested.

### 14.3 When to Report Blockers

Escalate early when missing permissions, missing dependencies, unable to reproduce, acceptance criteria are ambiguous, or changes risk affecting data/production.

### 14.4 Be Transparent About Uncertainty

Distinguish verified facts, hypotheses, and items needing confirmation from others. This helps the team make better decisions.

## 15. Security in Onboarding

Newcomers must understand safety rules before receiving permissions to run or ship DSL code.

### 15.1 Untrusted Source

DSL source may come from users or tenants. Never assume source is valid or harmless merely because the parser accepts it.

### 15.2 Host API Capabilities

Grant only needed functions and resources. The runtime must enforce authorization at execution time, even if the compiler checked earlier.

### 15.3 Secrets

Never commit secrets, print tokens to logs, or embed credentials in DSL source. Use secret managers or organization-approved credential injection.

### 15.4 Tenant Isolation

Understand how tenant context flows across the compiler, runtime, workers, and host services. Never store tenant data in global mutable state.

### 15.5 Dependencies and Plugins

Use dependencies from verified sources and verify versions and signatures per policy. Never install arbitrary plugins in environments holding real data.

### 15.6 Production Access

Production permissions must be role-based and time-bound. Newcomers should start in local/test environments and receive only permissions required for their duties.

### 15.7 Incident Reporting

Know the reporting channel if exposed secrets, unauthorized access, suspicious plugins, or corrupted data are discovered. Never delete evidence.

## 16. Releases and Operations

Even compiler-focused contributors need to understand how changes ship and operate.

### 16.1 Build Artifacts

Know which artifacts are shipped: compiler libraries, CLI, runtime, plugins, language server, containers, or packages.

### 16.2 Versioning

Understand versioning across public APIs, schemas, plugin contracts, and DSL language versions. Breaking changes require migration guides and support policies.

### 16.3 CI/CD

Understand build, test, packaging, signing, and deployment pipelines. Know where to view results and who approves releases.

### 16.4 Observability

Understand logs, metrics, traces, diagnostics, and audits. Know how to correlate a DSL execution with host API calls via execution/correlation IDs.

### 16.5 Rollback

Rolling back binaries does not necessarily undo migrated data or already-triggered side effects. Schema and workflow changes need dedicated recovery plans.

### 16.6 Incident Response

Know how to halt executions, disable capabilities/plugins, revoke credentials, and report incidents per playbook. Never perform unauthorized production interventions.

## 17. Weekly Roadmap: 30-Day Example

An illustrative 30-day plan breaks onboarding into small milestones. This is not a rigid deadline; mentors and learners can adapt it to the role.

| Timeframe | Focus | Activities | Outcome |
|---|---|---|---|
| Days 1–3 | Orientation | Learn domain, users, glossary, workflows | Can describe use cases |
| Days 4–5 | Environment | Clone, build, run tests, local config | Working environment |
| Days 6–10 | DSL basics | Read/write programs, trigger diagnostics | Complete DSL exercises |
| Days 11–15 | Architecture | Trace lexer, parser, AST, and runtime | Feature flow diagram |
| Days 16–20 | Testing/debugging | Run fixtures, golden tests, reproduce bug | Add a regression test |
| Days 21–25 | First contribution | Pick small task, fix, test, open PR | PR reviewed |
| Days 26–30 | Ownership | Handle scoped task, present results | Complete with tapering support |

### 17.1 Weekly Checkpoints

At the end of each week, mentor and learner review:

- What was completed?
- Which concepts remain unclear?
- Which blockers recurred?
- Which tasks can be handled more independently?
- What docs or environment setup need improvement?

### 17.2 Adjusting Pacing

People experienced with compilers can move quickly through basic lexer/parser topics and spend more time on domain semantics or host integration. Newcomers unfamiliar with Git or build tools may need extra time on environment setup.

## 18. Onboarding Completion Checklist

Checklists help both learners and mentors see concrete evidence.

### Context

- [ ] Can explain what problem the DSL solves.
- [ ] Knows user groups and module owners.
- [ ] Understands basic domain terminology.

### Environment

- [ ] Cloned source from the main repository.
- [ ] Built relevant modules.
- [ ] Executed basic tests.
- [ ] Knows where to view logs and test reports.

### Language

- [ ] Wrote a small DSL program.
- [ ] Read diagnostics and source locations.
- [ ] Understands basic syntax and semantics.

### Architecture

- [ ] Located lexer/parser entry points.
- [ ] Located AST and semantic model.
- [ ] Knows runtime or generator entry points.
- [ ] Traced a feature through the pipeline.

### Contributions

- [ ] Created a branch following conventions.
- [ ] Added or updated appropriate tests.
- [ ] Read and explained a diff.
- [ ] Opened a pull request with description and validation.
- [ ] Addressed review feedback.

### Security and Operations

- [ ] Knows secret handling rules.
- [ ] Understands capabilities and tenant boundaries.
- [ ] Knows incident reporting channels.
- [ ] Knows release/rollback processes relevant to the role.

Do not check off items solely because documentation was read. Each item needs appropriate evidence.

## 19. Assessing Readiness Without Turning Onboarding into an Exam

Assessment should guide what support is needed next.

### 19.1 Observation Through Tasks

Observe the learner performing a real, small-scoped task. Note their ability to locate modules, choose tests, explain diffs, and communicate blockers.

### 19.2 Support Levels

Levels can be described as:

- **Guided:** needs step-by-step mentor guidance.
- **Supported:** works mostly independently, consults on key decisions.
- **Independent:** handles routine tasks autonomously and reports clearly.
- **Owner:** can guide others or own a subsystem.

These describe support levels, not personal worth judgments.

### 19.3 Do Not Evaluate on Speed Alone

Someone finishing quickly while skipping tests, security, or reviews is not ready for independent work. Explanation quality, reproducibility, and judgment matter as much as speed.

### 19.4 Two-Way Feedback

Learners should also evaluate documentation, setup, and task clarity. Onboarding is an organizational process requiring continuous improvement.

## 20. Role of Mentors and the Team

Mentors do more than answer questions; they connect newcomers to the right knowledge at the right time.

### 20.1 Before Day One

- Provision repository and tool access.
- Curate starter documentation.
- Select a small starter task.
- Assign a mentor and support channel.
- Verify dev environment instructions.

### 20.2 During Week One

- Introduce domain and architecture.
- Assist with first build/test run.
- Run a DSL example together.
- Explain Git and review workflows.
- Help resolve environment blockers.

### 20.3 In Subsequent Weeks

- Transition from demos to real tasks.
- Review changes early.
- Explain the reasoning behind review feedback.
- Taper support as confidence grows.
- Document missing knowledge gaps.

### 20.4 Avoid Single-Person Bottlenecks

Documentation and ownership must be clear enough that learners can get help from multiple teammates. Never let essential knowledge live only in one mentor's head.

## 21. Customizing Roadmaps by Role

### 21.1 Domain Expert or DSL Author

Priorities:

1. Domain glossary and business rules.
2. Syntax tutorials and language reference.
3. Writing, running, and debugging DSL programs.
4. Validation and diagnostics.
5. Reviewing rule changes and migrations.
6. Security boundaries of permitted functions.

A good exercise is writing a business rule, creating an invalid case, and explaining the diagnostic output.

### 21.2 Compiler Engineer

Priorities:

1. Grammar and token model.
2. Parser and AST.
3. Scopes, symbols, and type system.
4. IR and compiler passes.
5. Diagnostics and source mapping.
6. Golden/regression tests.
7. Generators or backends.

A good exercise is adding a parser/semantic test for an existing syntax or type rule.

### 21.3 Runtime/Application Developer

Priorities:

1. Execution model.
2. Host APIs and function registry.
3. Context, permissions, and tenant isolation.
4. Transactions, retries, and idempotency.
5. Async, cancellation, and timeouts.
6. Observability and incident response.

A good exercise is integrating a read-only host function with clear contracts and tests.

### 21.4 Plugin Developer

Priorities:

1. Extension descriptors.
2. Plugin APIs and versions.
3. Registration and lifecycles.
4. Capabilities and permissions.
5. Class loading/dependencies.
6. Compatibility testing.

A good exercise is building a small plugin that registers a safe capability and disposes properly.

### 21.5 QA/Test Engineer

Priorities:

1. Language behavior and acceptance criteria.
2. Fixture organization.
3. Golden tests and approval flows.
4. Property/fuzz tests.
5. Integration and runtime tests.
6. CI failure triage.

A good exercise is adding a fixture for an edge case and explaining why the expected baseline is right.

## 22. Common Onboarding Blockers

### Not Knowing Where to Start

**Solution:** provide a repository map, a runnable DSL example, and a first task with clear acceptance criteria.

### Build Fails to Run

**Solution:** check JDK, build wrapper, dependency access, and environment variables; collect full command output.

### Not Understanding Diagnostics

**Solution:** map diagnostic codes to grammar/type rules and show the learner a minimal reproducing input.

### Tests Fail Without Knowing Which Phase Failed

**Solution:** run module-level tests, inspect actual output, and trace along the pipeline.

### Unclear Which APIs Are Supported

**Solution:** ask module owners, consult public contracts and extension docs; never rely on unguaranteed internal details.

### Missing Permissions

**Solution:** request access through official channels, stating resources and purpose. Never share someone else's credentials.

### Task Is Too Large

**Solution:** break into investigation, reproduction, tests, implementation, and review. The mentor adjusts scope.

### Documentation Does Not Match Code

**Solution:** record versions and broken examples, confirm with owners, and update documentation per workflow.

## 23. Maintaining and Improving Onboarding

Onboarding should be treated as part of the engineering product.

### 23.1 Measurements

Track:

- Time to first successful build/test.
- Time to first reviewed contribution.
- Recurring environment blockers.
- Learning milestone completion rates.
- Rework caused by missing instructions.
- Documentation helpfulness feedback.

Never use metrics to create pressure or compare individuals out of context.

### 23.2 Update When Architecture Changes

Whenever the compiler, runtime, APIs, or build processes change, update onboarding diagrams, commands, and examples.

### 23.3 Turn Real Bugs into Lessons

Resolved bugs can become regression or troubleshooting exercises once sensitive data is stripped.

### 23.4 Keep Examples Runnable

DSL examples and code snippets must be checked against matching versions. Outdated code wastes newcomers' time.

### 23.5 Collect Feedback

After each onboarding cohort, ask what was confusing, where steps blocked, what documentation was missing, and whether the starter task fit. Turn feedback into owned action items.

## 24. Personal Onboarding Plan Template

A concise plan may look like:

~~~text
Learner:
Role:
Start date:
Mentor:
Primary module:

Learning goals:
1.
2.
3.

Environment:
- Repository access:
- Toolchain:
- Build command:
- Test command:

Practice tasks:
1. Run an existing DSL example.
2. Trace one feature through the compiler/runtime.
3. Add one focused test.
4. Complete one small contribution.

Support:
- Team channel:
- Module owner:
- Escalation contact:

Milestones:
- Environment ready:
- DSL exercise complete:
- Architecture walkthrough:
- First review:
- Independent task:

Open questions / blockers:
Next check-in:
~~~

This template is meant for mentors and learners to fill out together. Avoid creating extra administrative paperwork if the team already uses dedicated onboarding tools.

## 25. Comprehensive Example: Onboarding a Developer to a DSL Project

Suppose a new developer joins a team building a DSL for order approval workflows.

### Day 1: Understanding the Problem

The mentor explains that users write policies, the runtime evaluates them when orders are submitted, and host APIs supply order data plus approval actions. The developer reads one valid example and one example with a type error.

### Days 2–3: Setting Up the Environment

The developer clones the repository, installs the toolchain per instructions, builds the compiler module, and runs a parser test. If the build fails, they record commands and errors for mentor assistance.

### Days 4–7: Using the DSL

The developer writes a policy checking order value, adds a condition, and introduces a reference to a nonexistent field. They read the diagnostic and inspect the source range.

### Week 2: Tracing Architecture

The developer locates keyword tokens, parser rules, AST nodes, semantic validation, and the runtime evaluator. They draw a short diagram for a function call.

### Week 3: First Contribution

A diagnostic has an unclear message. The developer creates a fixture, confirms current output, improves the message or mapping, updates golden files if diagnostic text is contractual, and opens a pull request.

### Week 4: Independent Task

The developer takes a small validation task, clarifies acceptance criteria, adds tests, updates the implementation, summarizes results, and addresses review feedback.

### Outcome

The developer can locate modules, run tests, build reproductions, ship small changes, and know when to consult owners. The mentor continues advising on advanced topics such as host APIs or releases as needed.

## 26. Self-Check Questions

1. What observable outcomes should onboarding in a DSL project achieve?
2. Why is understanding the domain necessary before reading compiler source?
3. How do common-core and role-specific learning differ?
4. Which components does a DSL development environment require?
5. In what order should newcomers learn syntax and semantics?
6. How do you trace a feature from source to runtime?
7. Which modules belong in a repository map?
8. Why run existing tests before editing code?
9. How do golden tests help newcomers recognize regressions?
10. What characteristics make a good starter task?
11. How do acceptance criteria bound task scope?
12. What information should a helpful blocker report include?
13. Why must DSL source be treated as untrusted input?
14. How do host API capabilities and tenant isolation relate to onboarding?
15. How should mentors support week one and gradually taper assistance?
16. How does a compiler engineer's roadmap differ from a domain expert's?
17. What should be observed before assigning an independent task?
18. Why must onboarding be updated when architecture changes?
19. Which metrics improve onboarding without creating misaligned pressure?
20. Which milestones should a personal onboarding plan record?

An onboarding roadmap guides newcomers from understanding context to using the DSL, exploring architecture, testing, and contributing to the project. With clear goals, reproducible environments, role-tailored progressive tasks, mentors, and documentation, new members become autonomous with a solid grasp of quality, security, and release practices.
