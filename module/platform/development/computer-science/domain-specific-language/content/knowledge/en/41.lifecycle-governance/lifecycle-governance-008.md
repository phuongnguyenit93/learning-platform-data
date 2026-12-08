# User Support

In the lifecycle of a product using a Domain-Specific Language (DSL), user support encompasses activities that help users install, learn, adopt, operate, and upgrade the product effectively. Support does not start only when a bug ticket arrives. It begins when users first explore the product, continues through onboarding, model authoring, integration, deployment, and operations, and concludes when the product or a version reaches end-of-support.

A DSL platform can serve diverse user groups: DSL authors, model architects, integration developers, administrators, operations teams, plugin authors, and business users. Each group faces different challenges. DSL authors need syntax and diagnostic explanations; administrators need setup, access control, and backup guidance; operations teams need incident details, logs, and recovery procedures; plugin authors need API contracts and compatibility guides.

**User support** is the system of processes, documentation, tools, communication channels, and responsibilities that help users resolve issues throughout the product lifecycle. A well-run support program shortens root-cause investigation, empowers users to self-serve common issues, routes cases to the right owners, and turns real-world feedback into product improvements.

## 1. Role of support in the product lifecycle

Support must be designed alongside the product rather than bolted on after release.

Key stages:

1. **Discovery:** help users see which needs the product fits.
2. **Evaluation:** provide examples, sandboxes, architecture docs, and trial guides.
3. **Onboarding:** assist with installation, setup, first projects, and syntax learning.
4. **Adoption:** help teams apply the DSL to real workflows.
5. **Integration:** support APIs, databases, plugins, CI/CD, and external systems.
6. **Production operation:** assist with monitoring, diagnostics, incidents, and recovery.
7. **Upgrade/migration:** assist with transitioning versions, schemas, and artifacts.
8. **Renewal/optimization:** gather feedback and optimize usage patterns.
9. **Deprecation/end of life:** announce timelines, aid transitions, and archive data.

Each stage requires distinct support styles and documentation. Beginners need quickstarts and concise examples; operators need runbooks, log formats, backup/restore steps, and escalation paths.

## 2. Identifying user groups and needs

Do not design a single channel or document for every audience.

| Group | Common Needs | Support Formats |
|---|---|---|
| DSL author | Syntax, type errors, examples, formatter | Language reference, IDE help, diagnostics |
| Model architect | Module boundaries, dependencies, versioning | Design guides, architecture reviews |
| Application developer | APIs, generated code, runtime integration | API docs, SDK examples, integration guides |
| Plugin author | Extension APIs, lifecycle, compatibility | Plugin guides, sample plugins, contract tests |
| Administrator | Installation, access, configuration | Admin guides, setup checklists |
| Operator/SRE | Monitoring, incidents, recovery | Runbooks, dashboards, escalation |
| Business user | Workflow meaning and outcomes | User guides, domain glossaries, training |

Identify who opens tickets, who can supply logs, who is permitted to share model source, and who holds production change rights. Role separation prevents support from asking users for details beyond their access or role.

## 3. Multi-tier support model

A common model divides support into multiple tiers:

- **Self-service:** documentation, FAQs, tutorials, examples, knowledge bases, and in-product diagnostics.
- **First-line support:** intake, triage, verifying context, and resolving common issues.
- **Technical support:** analyzing DSL code, configurations, APIs, builds, and runtimes.
- **Engineering escalation:** fixing defects in the compiler, runtime, plugin APIs, or platform.
- **Product/domain escalation:** clarifying semantics, policies, or product design decisions.
- **Incident management:** coordinating outages affecting multiple users or production systems.

~~~mermaid
flowchart TD
    A[User question or issue] --> B[Self-service resources]
    B --> C{Resolved?}
    C -->|Yes| D[Feedback and close]
    C -->|No| E[First-line support]
    E --> F{Known procedure?}
    F -->|Yes| G[Apply runbook]
    F -->|No| H[Technical support]
    H --> I{Product defect or deep issue?}
    I -->|No| J[Configuration or usage guidance]
    I -->|Yes| K[Engineering escalation]
    K --> L[Fix or workaround]
    G --> M[Confirm resolution]
    J --> M
    L --> M
    M --> D
~~~

The first line does not need to solve every problem. Its role is identifying the issue, gathering essential details, providing verified guidance, and escalating accurately when needed.

## 4. Support channels

Common channels include:

- Help center or knowledge base.
- Issue tracker.
- Email support.
- In-app feedback.
- Community forums.
- Chat or live support.
- Office hours and technical workshops.
- Incident status pages.
- Customer success or account channels.
- Internal support portals for operations teams.

Each channel needs a clear purpose and response expectation. For example, community forums suit general questions and shared tips; incident channels suit outage updates; issue trackers suit reproducible bugs.

Avoid forcing users to post the same issue in multiple places. A ticket or case ID should act as the primary reference, with related discussions linked to it.

## 5. Support scope and commitments

A support program should publish:
- Supported products and versions.
- Types of inquiries accepted.
- Channels and operating hours.
- Supported languages.
- Target response times.
- Severity classification rules.
- Required information when opening a case.
- Security and data handling policies.
- Escalation criteria.
- Support policy for third-party plugins or integrations.

Distinguish response time from resolution time. Response time is the delay until the user receives an initial meaningful reply. Resolution time is how long until the problem is fixed or an acceptable workaround is reached. A complex compiler bug may take days to fix even after a fast initial reply.

A Service Level Agreement (SLA) is a formal contractual commitment if offered by the organization. A Service Level Objective (SLO) is an internal operational target. Never label internal targets as SLAs without formal commitments backing them.

## 6. Classifying support requests

A clear taxonomy routes cases accurately and supports trend analysis.

Example categories:
- Getting started/onboarding.
- Syntax and language usage.
- Type checking and diagnostics.
- Model design and architecture.
- Code generation.
- Runtime behavior.
- API and data integration.
- Plugins and extensions.
- Build and deployment.
- Performance and scalability.
- Security and access.
- Versioning and migration.
- Incidents/outages.
- Documentation or feature requests.

Request types can be separated into:
- Question: needs explanation.
- How-to: needs procedural guidance.
- Configuration issue: wrong or missing setup.
- Defect: behavior violating contracts.
- Compatibility issue: version mismatch.
- Incident: service outage or degradation.
- Feature request: demand for new capability.
- Documentation gap: missing or misleading docs.

Keep classification practical. If agents must pick among hundreds of overlapping categories, reporting data becomes inconsistent.

## 7. Severity and priority

Severity describes impact magnitude; priority dictates handling order based on business needs and capacity.

Severity example:

| Level | Description | Example |
|---|---|---|
| Critical | Production down or severe data risk | Runtime fails to process all requests |
| High | Core functionality broken, no reasonable workaround | Compiler emits invalid artifacts for critical module |
| Medium | Subset of features impacted, workaround exists | Plugin fails to load under a specific config |
| Low | Minor impact or usage question | Docs missing example for an option |

Priority can depend on:
- Number of affected users.
- Criticality of the workflow.
- Availability of workarounds.
- Data or security risks.
- Deadlines or customer commitments.
- Recurrence frequency.
- Blast radius of the defect.

Do not classify solely by the tone or phrasing of a ticket. Verify impact, scope, and production status objectively.

## 8. Case intake process

An intake workflow may include:

1. Create a case ID.
2. Confirm reporter and relevant environment.
3. Record product, DSL, runtime, and plugin versions.
4. Classify category and severity.
5. Summarize symptoms in neutral terms.
6. Determine onset time and frequency.
7. Gather reproduction steps or diagnostics.
8. Identify existing workarounds.
9. Assign an owner.
10. Communicate next steps and next update time.

A well-structured ticket lets engineers start immediately without re-asking for basic facts. Still, avoid requiring exhaustive fields for trivial cases—a short snippet and version suffice for simple doc questions.

## 9. Information to gather for DSL issues

When users report a DSL problem, useful context includes:

- DSL language version.
- Compiler or parser version.
- Runtime version.
- IDE/workbench and extension versions.
- OS and architecture if relevant.
- Project/module layout as needed.
- Minimal source snippet reproducing the issue.
- Sanitized input data.
- Diagnostic codes and source locations.
- Expected behavior.
- Actual behavior.
- Exact steps taken.
- Last time it worked properly.
- Most recent changes.
- Build command or execution context.
- Involved plugins and dependencies.

Not every case requires the full repository. Prioritize a minimal reproduction: the smallest source, config, and input that still triggers the bug.

## 10. Diagnostic bundles and self-diagnosis

A DSL workbench can generate a diagnostic bundle for users to share with support.

A bundle may contain:
- Product/version information.
- Environment summary.
- Sanitized configuration.
- Compiler/runtime diagnostics.
- Relevant log excerpts.
- Plugin inventory.
- Dependency resolution summary.
- Build task reports.
- Model statistics.
- Correlation IDs.
- Reproduction commands.

Users must be able to preview bundles before sending so they see exactly what is collected. Never silently attach proprietary source code, secrets, tokens, database URLs with passwords, or personal data.

Good diagnostic bundles include a schema version and timestamp so support tools parse them reliably across versions.

## 11. Privacy and data protection

Support requires technical details, not necessarily live data. Apply data minimization.

Principles:
- Collect the minimum data required to diagnose.
- Redact tokens, passwords, API keys, and private keys.
- Avoid requesting production database dumps unless essential.
- Use synthetic or masked samples.
- Encrypt data in transit and at rest.
- Restrict access to case attachments.
- Set retention and deletion policies.
- Do not repurpose support data without valid grounds and notice.
- Audit access to sensitive case data.

For instance, an error log might hold an `Authorization` header or connection string. Diagnostic exporters should apply redaction rules prior to packaging while still letting users inspect the output.

## 12. Bug reproduction guidance

A reproduction recreates symptoms deterministically. It distinguishes:
- Product defects.
- Misconfigurations.
- Invalid source code.
- Version mismatches.
- External dependency failures.
- Race conditions or unstable data.

A reproduction report should contain:
1. Preconditions.
2. Environment/versions.
3. Input or source fixtures.
4. Exact steps/commands.
5. Expected result.
6. Actual result.
7. Frequency.
8. Relevant logs/diagnostics.

Example:

~~~text
Precondition:
  DSL compiler 3.4
  Runtime 5.2
  Plugin database-postgres 2.1

Steps:
  1. Open fixture order-model.dsl
  2. Run compile target postgres
  3. Load generated artifact
  4. Execute query with a null optional field

Expected:
  Query returns no match.

Actual:
  Runtime throws NullComparisonException.

Frequency:
  100% with the fixture.
~~~

Reproductions should be compact enough to run quickly and stripped of sensitive data.

## 13. Triage and root cause analysis

Triage determines issue category, impact, owner, and resolution path.

A triage flow may:
- Confirm reproducibility.
- Check whether versions appear in the support matrix.
- Compare against documented behavior.
- Check known issues and release notes.
- Isolate the failing layer.
- Evaluate workarounds.
- Escalate to engineering if a defect is suspected.
- Adjust severity as new evidence emerges.

Never dismiss a case as "user error" just because support cannot reproduce it initially. Environments, plugins, or data may differ. Document what was tried and what context is missing.

Root cause analysis (RCA) should separate symptom, trigger, root cause, and contributing factors. For example, the symptom is an endpoint returning 500; the trigger is a request with a null optional field; the root cause is the generator emitting an incorrect validator; the contributing factor is test fixtures omitting null cases.

## 14. Engineering escalation

Escalations need sufficient context for engineering to start investigating promptly.

A solid handoff includes:
- Case ID and severity.
- User impact.
- Affected versions/environments.
- Minimal reproduction.
- Expected vs. actual outcomes.
- Redacted logs/diagnostics.
- Steps already attempted.
- Available workarounds.
- Hypotheses, explicitly marked as hypotheses.
- Support owner and communication owner.

Never escalate a ticket reading merely "it doesn't work." Support should gather evidence, though proving the root cause is unnecessary before escalating critical-impact cases.

Engineering may respond with:
- Confirmed defect.
- Configuration guidance.
- Unsupported scenario.
- Known issue.
- Need more evidence.
- Fix planned.
- Fixed in version X.
- Won't fix with product rationale.

Support translates technical engineering findings back into clear, user-appropriate guidance.

## 15. Workarounds and resolution

Workarounds unblock users while waiting for a permanent fix. Every workaround must:
- Specify applicable versions and conditions.
- Explain trade-offs or limitations.
- Include rollback steps if configuration changes.
- Avoid data loss.
- Never bypass security controls.
- Carry a review deadline if intended as temporary.

Resolutions may take the form of:
- Usage guidance.
- Corrected configuration.
- Executed migration.
- New patch or release.
- Upgraded plugin.
- Restored data.
- External service recovery.
- Feature request added to roadmap.

Cases should close only after user confirmation or per a clear closure policy. If a user stops responding, close after notice and allow reopening per policy.

## 16. Documentation as part of support

Knowledge bases should cover common questions and known defects.

Content types:
- Quickstarts.
- Concept guides.
- Language references.
- API references.
- Tutorials.
- Example projects.
- Troubleshooting guides.
- FAQs.
- Migration guides.
- Release notes.
- Known issues.
- Security advisories.
- Admin/operator guides.
- Plugin developer guides.

Documentation needs:
- Product/version applicability.
- Preconditions.
- Clear steps.
- Expected outcomes.
- Common failure modes.
- Links to related concepts.
- Owner and review date.

An article outdated for the current version can generate more tickets than having no article at all. Version documentation or flag legacy instructions clearly.

## 17. In-product help and diagnostics

Support works best when the product explains errors right where they occur.

Examples:
- Diagnostics with error codes and source spans.
- Hover tooltips explaining types or functions.
- Quick fixes for common imports or syntax errors.
- Links from error codes directly to troubleshooting guides.
- Build reports pinpointing failing tasks and dependencies.
- Plugin managers explaining why a plugin is incompatible.
- Migration tools highlighting unsupported constructs and source locations.
- Runtime traces tagged with rule IDs/versions.

Messages should state:
- What happened.
- Affected location or component.
- Possible causes.
- Next steps the user can take.
- Reference codes for support lookup.

Avoid dumping internal stack traces or implementation details in everyday user messages. Expose deep technical diagnostics in a controlled diagnostic view.

## 18. Onboarding and training

Strong onboarding lowers repeat tickets and accelerates adoption.

A journey may include:
1. Checking environment prerequisites.
2. Installing CLI/IDE/plugins.
3. Scaffolding a sample project.
4. Writing the first DSL file.
5. Parsing, validating, and generating.
6. Running tests or runtime execution.
7. Integrating with a sample app.
8. Setting up a build pipeline.
9. Learning versioning and migrations.
10. Deploying to a test environment.

Provide role-based learning paths:
- DSL author.
- Application developer.
- Administrator.
- Plugin author.
- Operator.

Tutorials need checkpoints and expected outputs so learners verify progress. Sample projects must be verified against the documented versions.

## 19. Integration support

Integration support is often complex because multiple systems interact.

Required documentation:
- API contracts.
- Authentication/authorization.
- Network requirements.
- Database compatibility.
- Plugin APIs.
- Event schemas.
- Build and deployment.
- Timeouts/retries.
- Error mapping.
- Observability.
- Version support matrices.

When integrations fail, isolate the failing boundary:
- Does the DSL source compile?
- Is the generated artifact valid?
- Does the host load the artifact?
- Do network requests reach the service?
- Does authentication succeed?
- Are schemas compatible?
- Do database transactions commit?

A sequence diagram or distributed request trace often proves far more helpful than reading isolated single-service logs.

## 20. Operations support and production incidents

Production support needs runbooks for:
- Service unavailability.
- High latency.
- Rising error rates.
- Queue backlogs.
- Database connection exhaustion.
- Plugin load failures.
- Build cache corruption.
- Generated artifact mismatches.
- Data migration failures.
- Resource exhaustion.

An incident workflow typically follows:
1. Detect and confirm impact.
2. Assign an incident commander or owner.
3. Classify severity.
4. Reduce impact via mitigations.
5. Update users on status.
6. Restore service.
7. Verify data and behavior.
8. Monitor post-recovery.
9. Write a post-incident review.
10. Track action items.

During incidents, communicate clearly on a predictable cadence. If the root cause is not yet confirmed, report verified facts, current impact, and the next update time—never present speculation as fact.

## 21. Status pages and incident notices

Status pages can display health for:
- DSL registry/package repositories.
- License/authentication services.
- Build caches.
- Hosted runtimes.
- Documentation portals.
- Plugin marketplaces.
- Deployment services.

Notices should include:
- Affected components.
- Start time.
- User impact.
- Workarounds if available.
- Current status.
- Next update time.
- Resolution time once restored.

Never expose security vulnerabilities or customer data in status updates. Significant resolved incidents still warrant a thorough postmortem.

## 22. Versioning and migration support

Users may need to upgrade the DSL compiler, runtime, plugins, schemas, or project models. Support requires:
- Support matrices.
- Release notes.
- Breaking change lists.
- Migration guides.
- Compatibility checkers.
- Automated migration tools.
- Backup/restore instructions.
- Known issues and workarounds.
- Rollback plans.
- End-of-support dates.

Before upgrading:
1. Identify current versions.
2. Verify target versions are supported.
3. Back up source, configs, and data.
4. Run compatibility scans.
5. Dry-run migrations on a copy.
6. Execute test suites.
7. Deploy environment by environment.
8. Monitor outputs and errors.
9. Retain rollback options for an appropriate window.

Support must never advise users to ignore migration warnings without understanding the impact. Migrations can alter data or runtime behavior, not just syntax.

## 23. Release notes and known issues

Release notes help users understand:
- New features.
- Behavioral changes.
- Fixed bugs.
- Deprecations.
- Breaking changes.
- Migration requirements.
- Plugin/runtime compatibility.
- Security fixes.
- Known issues.

Known issues should record:
- Symptoms.
- Affected versions.
- Triggering conditions.
- Impact.
- Workarounds.
- Planned fix or public status.

Well-documented known issues empower users to self-diagnose and avoid filing duplicate tickets.

## 24. Deprecation and end of life

Versions cannot be supported indefinitely. End-of-life (EOL) requires clear announcements and migration pathways.

Required details:
- Deprecated versions or features.
- Announcement date.
- End of bug fixes date.
- End of security support date.
- EOL date.
- Replacement version.
- Migration guide.
- Exceptions if any.
- How to access legacy documentation.

Deprecations must lead removals by enough time for transitions. Tooling can warn on deprecated constructs and point to replacements.

Do not immediately delete documentation or artifacts upon EOL if users still need to reproduce historical builds or decisions. Maintain read-only archives per policy.

## 25. Feedback loops and product improvement

Support provides direct telemetry into real-world UX. Tickets can expose:
- Confusing diagnostics.
- Missing API capabilities.
- Broken tutorial steps.
- Migration tools missing common constructs.
- Ergonomic pain in plugin contracts.
- Performance failing real workloads.
- Semantics misaligning with the domain.

Feedback should be aggregated and classified into:
- Defects.
- Documentation gaps.
- UX friction.
- Feature requests.
- Product limitations.
- Training needs.

Never judge quality by raw ticket volume alone. Heavily adopted features naturally accumulate more tickets. Normalize rates by user/usage volume, severity, and version trends.

## 26. Knowledge management

Once a case is resolved, capture reusable insights into:
- FAQs.
- Troubleshooting articles.
- Known issues.
- Runbook updates.
- Example projects.
- Diagnostic improvements.
- Regression tests.
- Release notes.
- Migration notes.

Not every ticket warrants a new article, yet recurring questions and notable workarounds should be documented.

Knowledge bases need owners, review dates, version applicability, and processes to update when behavior changes. Avoid uncontrolled copy-pasting across articles, which creates contradictions.

## 27. Third-party plugin and ecosystem support

A DSL platform may rely on vendor or community plugins. Clarify support boundaries:
- Is the plugin core or third-party?
- Is the version in the support matrix?
- Who owns the plugin code?
- Is the host API compatible?
- Is the plugin signed/verified?
- Is there a plugin-free reproduction isolating the core?

A helpful triage sequence:
1. Record plugin ID/version and host version.
2. Check the compatibility matrix.
3. Reproduce with minimal plugins.
4. Test disabling the plugin to isolate scope.
5. Inspect lifecycle and extension registration logs.
6. Route to the vendor/plugin maintainer if appropriate.
7. Clarify ownership boundaries and workarounds.

Never instruct users to uninstall production plugins without assessing impact and ensuring a safe fallback.

## 28. Accessibility and localization support

Documentation and support channels must remain accessible:
- Structured guides with clear headings.
- Copyable code samples.
- Never rely on color alone to indicate errors.
- Diagnostics with clear text and codes.
- Keyboard and screen-reader friendly UIs.
- Descriptive alt text for images.
- Localizable messages.
- Explicit date/time and number formats.
- Documentation written in language suited to the target audience.

Localization must never alter error codes or identifiers. Codes remain stable for clients and tooling, while messages translate by locale.

## 29. Metrics for support operations

Useful metrics include:

| Metric | Meaning |
|---|---|
| First response time | Time until initial meaningful response |
| Time to resolution | Time until case resolved |
| Reopen rate | Percentage of closed cases reopened |
| Escalation rate | Percentage escalated to engineering |
| Backlog age | Age of unresolved open cases |
| Self-service success | Rate of users resolving issues independently |
| Repeat issue rate | Rate of recurring defects/questions |
| CSAT | Post-support user satisfaction |
| Documentation helpfulness | Perceived usefulness of docs |
| Incident recurrence | Recurring operational incidents |
| Version distribution | Breakdown of users across versions |
| Migration completion | Percentage completing upgrades |

Segment metrics by category, severity, product version, and user group. Never game first-response time by sending automated or generic replies that do not help the user progress.

## 30. Customer communication and expectation management

Each case needs a communication owner. Users need to know:
- Who is handling the case.
- How far the issue has been confirmed.
- What details are missing.
- Whether a workaround exists.
- What the next step is.
- When the next update will arrive.

Even without a final resolution, share investigation progress and checks already completed. Avoid promising fix dates before engineering confirms them. Distinguish target dates, estimates, and committed dates.

When a fix ships, share the version, release note, and required user steps. A fix does not take effect automatically if the user has not upgraded or run migrations.

## 31. Support runbooks

A runbook provides step-by-step operational procedures for an issue type or task. It should include:
- Triggers or symptoms.
- Scope and impact.
- Preconditions/permissions.
- Diagnostic steps.
- Log collection steps.
- Verified workarounds.
- Escalation conditions.
- Recovery/rollback.
- Post-action verification.
- Owner and review date.

Example runbook for a plugin failing to load:

~~~text
Symptom:
  Plugin appears in the catalog but is not active.

Steps:
  1. Record host and plugin versions.
  2. Inspect manifest validation diagnostics.
  3. Check dependency resolution.
  4. Verify package checksum and signature.
  5. Inspect plugin initialization log.
  6. Confirm extension point version.
  7. Disable and re-enable only after preserving logs.
  8. Escalate with sanitized diagnostic bundle if unresolved.
~~~

Runbooks must be tested periodically. Untested instructions often skip steps or contain unsafe commands.

## 32. Supportability by design

A supportable product builds diagnostic capabilities directly into its architecture:

- Stable error codes.
- Correlation IDs.
- Structured logs.
- Version and provenance metadata.
- Diagnostics with source spans.
- Health/readiness endpoints.
- Plugin status and dependency reports.
- Build task outcomes.
- Cross-service tracing.
- Diagnostic bundle exports.
- Safe configuration inspection.
- Clear support matrices.

Every component should return errors carrying enough context to locate boundaries without leaking secrets. Logs require sensible verbosity and retention.

Supportability must also be tested. Verify that error responses include codes, logs contain correlation IDs, and diagnostic bundles omit tokens.

## 33. Supporting users when bugs cannot be reproduced

Some failures appear only in production, on large datasets, or under specific timing. When un-reproducible:
- Record timestamps, versions, and correlation IDs.
- Collect sanitized traces.
- Compare configurations and dependencies.
- Inspect resource/latency metrics.
- Identify changes occurring near onset.
- Check concurrency and ordering assumptions.
- Assess whether a safe synthetic reproduction can be built.
- Add targeted instrumentation if needed.
- Monitor for recurrence.

Never instruct users to enable broad debug logging in production without evaluating storage, performance, and sensitive data risks. Prefer short-lived sampling or targeted diagnostics.

## 34. Scaling support with organizational maturity

A small team can begin with:
- One support channel.
- Issue templates.
- Version/environment fields.
- FAQs and quickstarts.
- Simple severity tiers.
- Clear ownership.
- Release notes.
- Key runbooks.

As the product matures, add:
- Support tiers.
- SLAs/SLOs.
- Formal case management.
- Versioned knowledge bases.
- Incident commander rotations.
- Plugin/vendor escalations.
- Customer health metrics.
- Self-service diagnostics.
- Support analytics.
- Formal EOL policies.

Never impose process heavier than needed. Processes exist to resolve problems, not add empty form fields.

## 35. Example: handling an end-to-end DSL case

A user reports that after upgrading the compiler, a generated API returns HTTP 500 when an optional field is null.

Support workflow:

1. Create a case and record compiler/runtime/plugin versions.
2. Identify the endpoint and obtain a sanitized request sample.
3. Collect the diagnostic code and correlation ID.
4. Check release notes for null semantic changes.
5. Construct a minimal DSL fixture and request.
6. Reproduce on both old and new versions.
7. Identify that the generator emits a new validator with altered behavior.
8. Evaluate impact and workarounds.
9. Escalate to engineering with the reproduction and semantic diff.
10. Engineering supplies a patch or verified workaround.
11. Support shares the fixed version and upgrade instructions.
12. User runs regression tests and confirms resolution.
13. Close the case; update the knowledge base and regression fixtures.

This workflow resolves the immediate case while adding tests so the regression cannot recur.

## 36. Operating a support program

Organize operations around this cycle:

1. **Define support scope:** clarify supported products/versions and user groups.
2. **Publish channels:** advertise channels, hours, and response commitments.
3. **Prepare knowledge:** quickstarts, references, troubleshooting, and migration guides.
4. **Instrument the product:** error codes, logs, traces, and diagnostic bundles.
5. **Receive and classify:** log cases, categories, severities, and owners.
6. **Triage and reproduce:** confirm impact and minimal reproductions.
7. **Resolve or escalate:** apply runbooks, workarounds, or engineering handoffs.
8. **Communicate:** provide status updates and next steps.
9. **Verify:** confirm resolution in the user's environment.
10. **Close and learn:** capture knowledge, regression tests, and product feedback.
11. **Review metrics:** identify repeat issues and support bottlenecks.
12. **Improve lifecycle:** refine documentation, diagnostics, migrations, and release processes.

## 37. Design principles

- **Design support by role:** DSL authors, developers, administrators, and operators have distinct needs.
- **Start with self-service:** docs, examples, and diagnostics must be easy to discover and apply.
- **Publish support scope:** versions, channels, hours, and response expectations must be explicit.
- **Classify severity by impact:** never base it purely on the reporter's wording.
- **Collect minimal reproductions:** gather only the data required to diagnose.
- **Protect privacy:** design redaction, access controls, and retention from the start.
- **Keep every case owned:** users must know who is coordinating and when updates arrive.
- **Escalate with context:** versions, reproductions, expected/actuals, and diagnostics accelerate engineering.
- **Verify runbooks:** operational instructions must be tested and safe.
- **Separate workarounds from fixes:** specify limits and removal plans for temporary measures.
- **Tie docs to versions:** legacy guides must be labeled and provide migration paths.
- **Prepare upgrades thoroughly:** guide users through compatibility scans, backups, tests, and rollbacks.
- **Isolate side effects during diagnosis:** tests and shadow runs must never trigger live external actions.
- **Turn cases into institutional knowledge:** repeat tickets should yield docs, improved diagnostics, or regression tests.
- **Measure quality holistically:** response time, resolution, reopen rates, self-service, and satisfaction all matter.
- **Communicate honestly:** distinguish verified facts, hypotheses, workarounds, and update schedules.
- **Plan EOL early:** give users ample time to migrate and retain access to historical docs.
- **Treat supportability as a feature:** stable diagnostics, provenance, and correlation IDs shorten resolution times.

User support is an integral aspect of DSL product quality throughout its lifecycle. When users have versioned documentation, actionable diagnostics, clear channels, consistent triage and escalation, protected data, and feedback driving improvements, they can adopt and upgrade the system with minimal disruption.
